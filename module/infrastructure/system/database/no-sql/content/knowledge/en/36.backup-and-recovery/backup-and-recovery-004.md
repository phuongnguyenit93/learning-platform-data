# Per-Node Snapshots vs. Dataset-Consistent Snapshots

## 1. Opening Scenario: All Three Snapshot Files Exist, Yet Correctness Is Lost

A Java application stores accounts and transactions in a sharded NoSQL cluster. Account A resides on shard S1; account B resides on shard S2. Transferring 100 units from A to B must update both balances according to transaction protocol.

While the application continues writing data, the system takes separate snapshots on each node:

```text
10:00:00  Snapshot S1 starts
10:00:01  Snapshot S1 completes
10:00:02  Transfer T100 starts
10:00:03  Debit A: -100
10:00:04  Credit B: +100
10:00:05  Snapshot S2 starts
10:00:06  Snapshot S2 completes
```

If S1's snapshot holds the balance **before** the transaction while S2's holds the balance **after** the transaction, restoring both snapshots together produces a state as if money were credited to B without being debited from A. Both snapshot files may pass checksum checks and load cleanly on restore; **together they do not necessarily form a consistent recovery point**.

The problem is not missing copied files. The problem is that **capture points across multiple nodes do not jointly represent a global state permitted by the application protocol**.

The lesson *NoSQL Database -> Backup and Recovery -> Per-Node Snapshots vs. Dataset-Consistent Snapshots* explains how to distinguish local snapshots from dataset-consistent snapshots, what guarantees can genuinely be achieved, and how to test recovery rather than blindly trusting a `BACKUP SUCCESS` status.

---

## 2. Learning Objectives

After this lesson, you can:

1. Explain snapshots at the disk, database process, node, replica, shard, and cluster levels.
2. Distinguish **crash-consistent**, **transaction-consistent**, **application-consistent**, and **causally consistent global cuts**.
3. Identify cases where a set of per-node snapshots contains a state that cannot be safely restored.
4. Understand causal ordering (*happens-before*), in-flight messages, and the role of logs in distributed snapshots.
5. Describe coordination mechanisms such as quiescence, MVCC timestamps, commit watermarks, consistent snapshot protocols, and log replay.
6. Explain why snapshots taken "at the same time" are not necessarily logically consistent.
7. Select backup strategies for MongoDB, Cassandra, Elasticsearch/OpenSearch, Redis, DynamoDB, and multi-store architectures.
8. Distinguish replica redundancy from recovery points and durable backups.
9. Design manifests containing locations, log positions, checksums, schema versions, and recovery metadata.
10. Design restore drills, business invariant reconciliation, RPO/RTO tracking, access controls, and operational runbooks.
11. Identify failure modes involving committing transactions, shard migrations, node loss, long-running backups, and premature log truncation.
12. Analyze real tests without inferring guarantees beyond what the tooling and engine provide.

## 3. First: A Snapshot Is Not Automatically a Backup

A **snapshot** is a representation of state at a point or logical milestone via a specific mechanism. It can be:

- A block-level snapshot of a volume.
- A retained set of SSTable/segment files.
- A logical dump of documents/items.
- A database-native checkpoint.
- A managed snapshot in a cloud service.
- A starting point for log replay/PITR.

A **backup** is a collection of artifacts and metadata sufficient to support a recovery procedure aligned with targets. A backup may include snapshots, transaction logs, catalogs, schemas, separately managed credentials/keys, manifests, and restore procedures.

A snapshot residing on the same disk can be lost with the node and is not automatically disaster-safe. Even a fully uploaded backup is not guaranteed **restorable** if WALs, decryption keys, shard mappings, or manifests are missing.

### 3.1. Three Crucial Questions

1. **What is captured?** Node-local files, one shard, one keyspace, or the entire business dataset?
2. **When is it captured?** Wall-clock time, MVCC timestamp, committed log position, or a synchronization point?
3. **How is it restored?** Snapshot files alone, log replay, multi-shard restore via manifest, or rebuilding read models?

Without knowing these three answers, you cannot evaluate a snapshot's consistency.

## 4. Data Scope Layers

```text
Business application
  ├── Source database (source of truth)
  │    ├── Shard S1: Replica A, Replica B, Replica C
  │    ├── Shard S2: Replica D, Replica E, Replica F
  │    └── Cluster metadata/configuration
  ├── Outbox / change stream / message broker
  ├── Redis cache
  └── Search / analytics projection
```

Snapshotting **Replica A** captures only one copy of **Shard S1**, not all of S1 or the entire database. Snapshotting the primaries of S1 and S2 may yield enough files for **data scope** without achieving a **consistent cut**.

Even a snapshot of the entire source database is not automatically consistent with Kafka, Redis, and Search. That is a broader scope requiring an additional recovery protocol.

### 4.1. Defining the Copy's Population

When saying "all data was captured," specify:

- How many shards/ranges/tokens/partitions?
- How many replicas per unit?
- Are metadata/schemas/indexes/roles included?
- Is any data actively migrating across shards?
- Are corresponding WAL/commitlog/oplog/change streams included?
- Must dependent services be rebuilt?

## 5. Crash-Consistent vs. Application-Consistent

| Level | Conceptual Guarantee | Not Automatically Guaranteed |
| --- | --- | --- |
| Ordinary file copy | Files were copied | Active files being written may be invalid |
| Block/volume crash-consistent | Matches storage after sudden power loss at capture instant | Does not guarantee cross-volume or business transactions |
| Database recoverable checkpoint | Engine can apply recovery logs to reach valid state within its scope | Does not align multiple shards/systems to one cut |
| Transaction-consistent | Transactions within guarantee scope are never half-visible | Not automatically aligned with event brokers or external side effects |
| Application-consistent | Business invariants preserved per defined protocol | Does not necessarily reflect external systems without coordination |

**Crash-consistent does not mean corrupted data:** a database with a WAL and recovery protocol can recover cleanly from power loss. However, you must have the exact required files/logs and consistency across them.

### 5.1. One Volume Is Not Every Volume

If data files and WAL reside on different volumes, an atomic snapshot of a single volume may be insufficient. You need volume-group consistency or a product-documented database quiesce/checkpoint procedure.

### 5.2. "Application Paused Writes" Also Needs Definition

Pausing incoming HTTP writes does not mean:

- No in-flight transactions remain.
- No CDC/outbox consumers are writing.
- No schedulers/backfills are running.
- No replica replay is active.
- No shard migration is occurring.

A truly quiet capture point must control all **relevant mutation sources**, or use an online snapshot protocol designed to handle them.

## 6. What Is a Per-Node Snapshot?

A **per-node** snapshot typically captures local state at the moment the tool records it:

```text
Node N1 -> snapshot_N1@t1
Node N2 -> snapshot_N2@t2
Node N3 -> snapshot_N3@t3
```

It is useful for:

- Recovering local files on a single node.
- Creating a cold copy or warm standby via a supported method.
- Preserving SSTable/segment checkpoints for incremental backups.
- Reducing copy overhead via filesystem copy-on-write.
- Supporting engine-specific repair/rebuild.

Yet these three snapshots **do not automatically form** a global transaction boundary.

### 6.1. When Per-Node Snapshots Can Suffice

They can be acceptable when:

- Recovery scope is only an independent single node.
- Data across nodes carries no cross-node invariants.
- The system has a restore/replay protocol resolving skew across snapshots.
- Nodes were quiesced at a verified checkpoint.
- Per-node snapshots serve as **building blocks** of a cluster-level backup solution with a coordinator and consistent manifest.

Do not equate "per-node snapshots" with "unusable for cluster backup"; the issue is **uncoordinated assembly**.

## 7. What Is a Dataset-Consistent Snapshot?

A **consistent global snapshot** represents a **consistent cut** of distributed state under a defined model. It must satisfy causal relationships and protocol rules, rather than merely consisting of files taken around the same hour.

Example components:

```text
S1 local state at logical cut C
S2 local state at logical cut C
S3 local state at logical cut C
in-flight messages / commit logs if protocol requires
metadata and topology view appropriate to C
```

### 7.1. Distinguish Two Types of "Consistency"

A **causally consistent cut** does not automatically mean business balances can be summed directly from local state without processing in-flight messages. An **application-consistent recovery point** must also resolve transaction boundaries, pending operations, and external effects.

### 7.2. Defining "Entire" Always Carries a Scope

- "Entire replica set" differs from "entire sharded cluster."
- "Entire Cassandra keyspace" differs from "entire Order + Ledger + Search system."
- "All data on the volume" differs from "all ACKed writes."

## 8. Causal Ordering: Send and Receive

In distributed systems, event \(a\) *happens-before* \(b\), written \(a \rightarrow b\), if:

1. They belong to the same process and `a` occurs before `b`.
2. `a` sends a message that `b` receives.
3. The relation follows transitively.

Example:

```text
Shard S1                       Shard S2
-----------                    -----------
a: Debit 100
b: Send "credit 100" ------->
                               c: Receive "credit 100"
                               d: Apply credit
```

We have:

\[
a\rightarrow b\rightarrow c\rightarrow d
\]

A cut containing event `d` without `b` is **causally inconsistent** under this model: it shows the effect of the message without its origin.

### 8.1. Consistent Cut Condition

A cut \(C\) is consistent if:

\[
b \in C \land (a\rightarrow b)
\Rightarrow a \in C
\]

That is, the cut is closed under causality: **if it contains an event, it must contain its causal predecessors**.

### 8.2. Why Not Use Wall-Clock Timestamps?

Clocks across hosts can drift. Even with well-synchronized NTP, wall-clock timestamps do not determine cross-shard commit ordering or causal cuts. Logical ordering or engine commit/snapshot coordination is required.

## 9. Two Easily Confused Cuts

Consider a transfer with a credit message:

```text
S1                              S2
debit
send credit ------------------->
                                receive credit
                                apply credit
```

**Cut A:** S1 after `send`, S2 before `receive`.

- Can be a **causally consistent** cut.
- Yet the `credit` message is **in-flight**.
- Simply summing balances in the two local snapshots while omitting the message leaves the total temporarily off.

**Cut B:** S1 before `send`, S2 after `receive`.

- This cut is **causally inconsistent**.
- It shows a receive without a send.
- You cannot fix it by saying "the two snapshots were only 10 ms apart."

### 9.1. Lessons from the Example

A true protocol-level consistent global snapshot may need to record **channel state / in-flight messages**, or rely on a transaction protocol ensuring no unrecoverable half-states exist.

In transactional databases, commit/log/recovery mechanisms typically handle this at the engine level. Never grab node states and assume the theoretical snapshot protocol was implemented.

## 10. Diagram Comparing Both Capture Approaches

```mermaid
flowchart LR
    subgraph P["Uncoordinated per-node snapshots"]
        A1["S1 @ t1"] --> B1["Artifact S1"]
        A2["S2 @ t2"] --> B2["Artifact S2"]
        A3["S3 @ t3"] --> B3["Artifact S3"]
    end

    subgraph G["Coordinated global backup"]
        C["Coordinated cut C / commit watermark"] --> D1["S1 at C or logs replay to C"]
        C --> D2["S2 at C or logs replay to C"]
        C --> D3["S3 at C or logs replay to C"]
        D1 --> M["Manifest + log dependencies"]
        D2 --> M
        D3 --> M
    end
```

This is a conceptual diagram. In real engines, a consistent snapshot may be built via storage snapshots, MVCC, oplog/commitlog, a coordinator, or a dedicated recovery protocol; a literal "pause all shards" command is not mandatory.

## 11. Why Firing Snapshots in the Same Second Is Still Insufficient

A script can issue three commands within 100 ms:

```text
snapshot node A
snapshot node B
snapshot node C
```

Yet:

- API calls to different nodes experience network latency.
- A snapshot may begin at one point and finalize metadata at another.
- Cross-node transactions are committing concurrently.
- Replicas carry varying lag.
- Filesystem snapshots across volumes are not atomic.
- Shard migrations alter ownership.
- Some services process backups asynchronously.
- Wall clocks and `createdAt` are not commit watermarks.

### 11.1. "Same Timestamp" Needs Definition

If an engine supports a **global stable timestamp** and guarantees reading every shard at the same logical point, that is far stronger than nodes reporting similar UTC times. Still verify support conditions, retention, and the engine's snapshot consistency contract.

## 12. Are Replicas Copies "At the Exact Same Time"?

Not necessarily.

```text
Primary: committed through log position 1050
Replica A: applied through 1049
Replica B: applied through 1035
```

Snapshots of A and B taken at the exact same wall-clock time hold **different states**.

A `w:1`/single-replica ACK carries a different durability contract than a majority/quorum ACK. Replica lag is why "every node finished copying" does not imply every application-acknowledged write is in the backup.

### 12.1. Snapshotting Multiple Replicas Does Not Replace Quorum

Having snapshots of multiple replicas reduces single-artifact loss risk without creating a single logical cut. Choosing a replica requires knowing its log position/stable commit state and which data is authoritative.

### 12.2. Do Not Arbitrarily Restore an Old Replica Into a New Group

A replica separated from the cluster with stale history may require resync per product procedures. Copying old files directly into a live topology risks reintroducing incompatible state.

## 13. Transactional Consistency Across Multiple Shards

A transaction spanning S1/S2 might proceed through:

```text
BEGIN
  prepare S1
  prepare S2
  decide COMMIT
  finalize S1
  finalize S2
ACK
```

Exact mechanics vary by engine, but the risk is **per-node snapshots recording different phases**.

| S1 Local Snapshot | S2 Local Snapshot | Question on Restore |
| --- | --- | --- |
| Before transaction | Before transaction | Likely pre-transaction state |
| After commit | After commit | Likely post-transaction state |
| Prepared | Before transaction | Is a coordinator/log available to resolve? |
| After commit | Prepared | Can protocol replay/reconcile? |
| After commit | Before transaction | Is there evidence of a compatible global cut? |

### 13.1. Do Not "Finish" Transactions by Guessing

If a local snapshot contains prepared state, recovery must follow the **transaction log/coordinator decision** or product-supported protocol. Never simply pick the side with "newer data" to overwrite the other.

### 13.2. ACKs and Recovery Points

Restoring to a point before an ACK may intentionally lose some writes per RPO. However, if policy promises **zero loss of acknowledged writes up to point C**, the manifest must prove the recovery target and commit history satisfy it. Do not conflate RPO with transactional consistency.

## 14. Four Strategies for Achieving a Global Capture Point

| Strategy | Core Mechanism | Trade-Off |
| --- | --- | --- |
| **Stop writes / quiescence** | Halt mutations, drain in-flight work, capture everything | Easy to reason about; causes downtime or degraded writes |
| **Coordinated snapshots** | Snapshot coordinator, log positions, metadata | Requires engine/tooling support |
| **MVCC/common timestamp** | Read/capture state at one consistent timestamp | Requires history retention and proper semantics |
| **Snapshot + continuous logs** | Capture checkpoints, then replay to a valid target | Complex log gaps, ordering, pruning, and metadata |

A production deployment may combine several mechanisms.

### 14.1. Do Not Improvise a Protocol by Tarring Files

Copying raw database files while the engine writes can yield an unrecoverable file set. Use only supported snapshot/backup mechanisms or vendor-documented checkpoint/quiescence procedures.

## 15. Quiescence: Stopping Writers Within the Right Scope

A procedure may:

1. Block **requests that issue new mutations**.
2. Pause scheduled jobs, backfills, and imports.
3. Wait for in-flight transactions to finish or abort per policy.
4. Wait for replica/commit state to reach the required threshold.
5. Record a logical recovery marker/metadata.
6. Trigger supported database/volume snapshots.
7. Verify artifacts, then resume write traffic.
8. Monitor backlogs and recovery.

### 15.1. Gating the API Is Insufficient When Multiple Writers Exist

A Kafka consumer or admin batch job can keep writing after HTTP endpoints lock. Quiescence must inventory every producer capable of mutating data.

### 15.2. Downtime vs. Consistency

Pausing writes simplifies the model compared to online snapshots, though business requirements may forbid it. When high availability is mandatory, use online tools with documented consistency guarantees.

### 15.3. Never Halt a Cluster with Uncontrolled Commands

Any freeze/stop/failover is a high-risk administrative operation. Execute only within approved environments/maintenance windows with current backups and rollback plans.

## 16. Distributed Snapshot Algorithm: The Chandy–Lamport Idea

In a theoretical model with distributed processes and reliable FIFO channels, Chandy–Lamport uses **marker messages** to record:

- Each process's local state.
- Messages in-flight across channels.
- A causally consistent cut without halting the entire application.

Concept:

```text
Process P records local state
P sends marker on outgoing channels
Q receives first marker, records local state
Q records incoming messages on channels not yet marked
...
```

### 16.1. Critical Limits Against Overgeneralization

- The algorithm assumes specific channel and message-ordering properties.
- It is **not** a backup command for MongoDB, Cassandra, or Redis.
- Recording a service's state is not equivalent to capturing physical database files.
- Backing up financial applications still requires verifying transaction side effects, external systems, and recovery protocols.

### 16.2. Why Still Learn It?

It builds intuition for **causality and in-flight state**: why global snapshots require far more than picking a point on a wall clock.

## 17. MVCC and Logical Snapshot Points

**Multi-Version Concurrency Control (MVCC)** lets a system store or read multiple data versions via a time/versioning mechanism.

A snapshot query can read:

```text
Order O1: version committed at snapshot point C
Order O2: version committed at C
```

instead of mixing versions from before and after various transactions.

### 17.1. Conditions for Cluster-Wide Read/Capture

You must know:

- Does the snapshot time have meaning across all shards?
- Is there global transaction ordering or a stable timestamp?
- Do shards retain history long enough?
- Are writes after C properly excluded or replayed?
- Do read concerns/isolation levels share identical semantics across scope?
- Are prepared/in-flight transactions resolved?

### 17.2. MVCC Alone Does Not Create a Backup

A consistent snapshot read can feed a logical export, albeit at high resource cost. You still must upload artifacts, save metadata, restore schemas/indexes/permissions, and validate RPO/RTO.

## 18. Commit Logs, WAL, Oplog, and Log Positions

A recovery protocol may combine:

```text
Full snapshot at checkpoint B
+
log entries from B to C
=
state at recovery point C
```

Distributed:

```text
Shard S1: snapshot B1 + log [B1..C1]
Shard S2: snapshot B2 + log [B2..C2]
Coordinator: commit decisions consistent with C
```

There need not be a single cluster-wide log sequence number; some systems use sets of per-shard positions, epochs, and coordinator metadata.

### 18.1. Continuous Logs Must Have Zero Gaps

If a log segment between the checkpoint and recovery point is lost, you cannot cleanly recover to C under the protocol.

Track:

- Earliest retained position.
- Last durable archived position.
- Gaps and checksums.
- Log ordering/epochs.
- Replay compatibility with schemas.
- Retention long enough for backup duration and restore drills.

### 18.2. Do Not Blindly Replay "To Latest Log"

One shard may have logs reaching further than another. When the target requires a global consistent point, log positions must follow **coordination rules**, rather than letting every shard replay all available logs.

## 19. Snapshot Barriers and Commit Watermarks

A **barrier** or **watermark** acts as a signal distinguishing which operations fall before the logical cut point.

Example:

```yaml
recoveryPoint:
  id: cut-2026-11-14-01
  epoch: 42
  sourceState:
    shardS1:
      snapshot: s1-base-77
      logPosition: LSN-9100
    shardS2:
      snapshot: s2-base-63
      logPosition: LSN-12005
  coordinatorDecisionReference: txn-log-42
  status: SEALED
```

This is purely an **illustrative model**, not a standard product manifest.

### 19.1. Watermarks Must Be Defined by the Protocol

A timestamp like `2026-11-14T10:00Z` written by a script is insufficient to prove all shards committed up to that same point.

### 19.2. Manifests Should Be Sealed

After verifying all artifacts/logs, write an immutable manifest containing content hashes, dependencies, and commit state. Never replace one node's artifact while forgetting to update the global manifest.

## 20. Distinguishing Recovery Point from Backup Completion Time

Example:

```text
10:00  Logical recovery point C is finalized
10:01  Capture/checkpoint S1
10:03  Capture/checkpoint S2
10:07  Upload artifacts to object storage
10:10  Backup job reports SUCCESS
```

If the protocol guarantees restoring to C, **the recovery time is 10:00**, not 10:10.

### 20.1. Impact on RPO

If disaster strikes at 10:20, the latest successful backup finished at 10:10 yet only restores to 10:00. The **data-loss window** can be around 20 minutes, not 10 minutes, unless supplementary logs/PITR exist.

### 20.2. Never Infer Capture Time from File `mtime`

File modification times reflect uploads, copies, or cross-region transfers. Store the **logical capture watermark** separately from artifact creation/transfer timestamps.

## 21. Crash-Consistent Disk Snapshots and Database Recovery

Storage layers may support LVM, EBS, CSI/volume snapshots, or storage-array snapshots.

A block snapshot captures volume state at a point per the service/driver's consistency guarantee; the database may still require:

- Flushes/checkpoints.
- Matching WAL/redo/commit logs.
- Consistency across multiple volumes.
- Filesystem freeze or application hooks if supported.
- Database crash recovery after restore.

### 21.1. An "Atomic" Volume Snapshot Is Not "Cluster-Wide Atomic"

Storage may atomically snapshot **one volume**, whereas a cluster spans multiple volumes across multiple hosts. Consistency groups or database-level coordination are needed.

### 21.2. Filesystem Freezing Carries Risk

`fsfreeze` or equivalents block I/O and spike database latency. Never run arbitrarily in production. Follow vendor guidance, timeouts, watchdogs, cleanup, and prior testing.

### 21.3. Checkpoints and Durability Policies

Different databases use different journaling/WAL mechanisms; never apply one engine's procedure to another. Official backup tools generally know which files and logs to preserve.

## 22. Snapshotting a Replica to Offload Primary: Conditional Trade-Offs

Picking a follower/secondary for backups can reduce disk reads on the leader, yet:

- Secondaries experience replication lag.
- Backups compete for I/O against log replay.
- You need a knowable stable commit point.
- The backed-up replica may fall further behind writes.
- A failover mid-backup can alter roles/topology.
- The chosen copy may lack writes acknowledged under the consistency contract.

### 22.1. Defining "Fresh-Enough Replica"

Do not check only `lagSeconds < 5`. Ensure the replica has applied/persisted through the **permitted recovery watermark** and the engine allows snapshotting at that point.

### 22.2. Prioritizing Availability During Backups Is Non-Trivial

If a backup drags on so long that a secondary falls far behind, redundancy and read capacity shrink. Monitor replica health and support aborting or switching backup sources per policy.

## 23. Shard Migration, Resharding, and Topology Epochs

During a backup:

```text
Range R: owner S1 -> owner S2
```

If S1 is snapshotted before the move and S2 after the move, the artifact set may:

- Contain R in both places.
- Contain R in neither place from the restore reader's perspective.
- Hold differing versions of R.
- Have routing metadata mismatched with data snapshots.

### 23.1. A Consistent Topology View Is Required

A cluster-level manifest should link:

- Shard/range ownership.
- Epoch/generation.
- Snapshot IDs.
- Ongoing shard movement/resharding state.
- How the engine resolves data duplication, movement, and commit points.

### 23.2. Never Assemble Snapshots by Current Node List

The node list **at restore time** can differ from backup time. Data is defined by partitions/shards/tokens and metadata, not just hostnames `node-1`, `node-2`.

## 24. MongoDB Replica Sets: Local Copies and Oplog

MongoDB replica sets use replication/oplog and specific recovery mechanisms.

Some backup tools for **a single replica set** take a logical dump and capture oplog entries during the dump window to restore to a consistent point under supported conditions.

### 24.1. `mongodump --oplog` Has Scope Limits

`mongodump --oplog` is an option tied to recording **replica set** oplog entries during a dump under supported conditions/configs.

**Never assume running `mongodump --oplog` independently on each shard automatically produces a consistent snapshot of an entire sharded cluster.** Backing up sharded deployments requires a cluster-aware coordinator method or MongoDB-documented procedure for the exact version.

### 24.2. Never `copy dbPath` While the Process Writes

Directly copying raw WiredTiger files while the server runs without a supported checkpoint/backup protocol can yield unrecoverable artifacts.

### 24.3. Transactions and Commit Ordering

For multi-document/multi-shard transactions, choose recovery points using a protocol handling commits and recoverability; individual shard file timestamps are insufficient.

## 25. MongoDB Sharded Clusters: Cluster-Level Coordination Required

A sharded deployment may contain:

```text
mongos routers
config server replica set
shard replica sets
chunk/range placement metadata
balancer
```

A cluster-wide backup must account for:

- Documents across all shards.
- Config/metadata aligned with the data's point in time.
- Ongoing shard migrations.
- Multi-shard transactions.
- Write concern/read concern/recovery points.
- Oplog/history retention during long backups.
- Indexes, schema validators, and users/roles within product scope.
- Restore topology and version compatibility.

### 25.1. Independent Per-Shard Snapshots Carry Risk

S1 captured before a multi-shard write and S2 after—without coordinator/log recovery—produces an assembled state lacking transaction atomicity.

### 25.2. Choose Tools with Documented Consistency Guarantees

MongoDB Atlas/managed backups or cluster-coordinating tools must be checked for **deployment type, snapshot scope, PITR semantics, and version**. Never treat the marketing word "snapshot" as proof of multi-shard consistency.

### 25.3. Do Not Confuse a Transaction's Snapshot Read with a Backup

A transaction using `readConcern: "snapshot"` under supported conditions provides a consistent read view, yet that does not mean all cluster data files were copied and can restore to that snapshot.

## 26. MongoDB: Example of Placing Business Markers

To verify co-located data after restore, you can create **test records** with stable transaction IDs in authorized environments.

Example:

```json
{
  "_id": "transfer-T100",
  "tenantId": "T-A",
  "status": "COMMITTED",
  "debitOrderId": "D100",
  "creditOrderId": "C100",
  "businessVersion": 7
}
```

After restore, verify:

- Does a `COMMITTED` transfer have both matching debit and credit?
- Are there `PREPARED/PENDING` transfers requiring recovery protocol resolution?
- Did order/ledger versions roll back contrary to policy?
- Are any writes acknowledged within the recovery point missing?
- Do indexes and unique constraints still protect data?

**Markers do not create consistency**; they only aid verifying a set of invariants.

## 27. Cassandra: `nodetool snapshot` Is a Local Snapshot

Apache Cassandra stores data by token ranges and replication factor. `nodetool snapshot` creates hard links/copies via the SSTable snapshot mechanism on **the invoked node**, scoped to keyspaces/tables per command and version.

Node A's snapshot directory does not naturally contain all token ranges of the cluster.

### 27.1. Why Snapshot All Nodes or Cover All Ranges?

If a range has `RF=3` spread across multiple replicas, recovering the full dataset requires knowing **which recoverable copies exist for each range** and whether they are sufficiently up to date.

A backup workflow can leverage snapshots from all nodes plus token/range metadata, yet a set of independent snapshots still lacks a transactional global cut.

### 27.2. Replication Does Not Mean Identical Snapshots

Two replicas can temporarily differ due to hints, writes at varying consistency levels, repairs, tombstones, and anti-entropy processes. "Snapshotting all three replicas" does not prove they are identical at any instant.

## 28. Cassandra: Commitlog, SSTables, Schemas, and Repair

For restore, consider:

- Snapshotted SSTables.
- Commitlogs/archived logs if recovering writes past the checkpoint.
- Schema/keyspace/table definitions.
- Token topology and replication settings.
- Version/format compatibility.
- Tombstones and TTL semantics.
- Repair/hinted handoff/streaming status.
- Data across denormalized tables.

### 28.1. Cross-Table Consistency

An application may write one Order to `orders_by_id`, `orders_by_tenant_day`, and `orders_by_customer` across separate operations with no spanning transaction. Snapshotting each node at a time does not make those writes atomic.

### 28.2. Restoring SSTables Is Not "Full Recovery"

After loading data, refreshing/importing/streaming, ensuring proper ownership, and running supported repair may be needed. Never drop SSTables directly and serve queries while skipping schema/version/token checks.

### 28.3. Deletes and TTLs

A snapshot holding data later tombstoned can resurrect deleted data if restored to the wrong point or missing tombstones/logs. Reconcile against deletion policies and retention—not just row counts.

## 29. Elasticsearch/OpenSearch: Snapshot Repositories Are a Cluster-Level Protocol

Elasticsearch/OpenSearch snapshots go to a supported repository, typically managing segments and engine-controlled metadata.

This differs from copying each Elasticsearch node's data directory. A snapshot can include indices, shard data, and metadata/feature states per options, version, and product mode.

### 29.1. Do Not Snapshot Raw Node Data Directories for Cluster Backups

Shards relocate, segments merge, and translogs and cluster metadata mutate. Assembling arbitrary node-level files may fail to recover a valid state.

### 29.2. Snapshots Can Run While Writes Continue

The engine has a dedicated protocol handling segment state and writes occurring during the backup window. Understand the snapshot's consistency semantics: do not assume all shard contents reflect the exact same wall-clock instant or form an atomic transaction cut for external application data.

### 29.3. Verify Real Restoration

After restore:

- Check matching indices/aliases/templates.
- Check shard allocation/health.
- Check document counts, representative queries, and source versions.
- Check required field mappings, routing, and security configs.
- Check repository recoverability, retention, and compatibility.

A search index is usually a **read model**; if the source survives, you can rebuild the index from source + CDC instead of treating Search as an authoritative backup.

## 30. Redis: Per-Instance RDB/AOF and Cluster-Wide Limits

Redis RDB snapshots capture an instance's data per persistence config; AOF logs operations for replay per mode/config.

In Redis Cluster:

```text
Master M1 -> slots A
Master M2 -> slots B
Master M3 -> slots C
```

Independent RDB snapshots of M1/M2/M3 do not automatically produce a global transaction-consistent cut.

### 30.1. Caches vs. Primary Data Sources Differ

- If Redis is strictly a **cache**, restoring from a cache snapshot may be unnecessary; refill from the authoritative source and avoid stale keys.
- If Redis stores **primary business data**, explicitly design persistence, failover, replication, key ownership, AOF/RDB, and durability contracts.

### 30.2. RDB Snapshots May Not Contain Every ACK

Writes newer than the snapshot may live only in memory/AOF depending on persistence policy. Never interpret `BGSAVE` as zero data loss.

### 30.3. Do Not Conflate Redis Cluster Slot Movement with File Backups

If slots migrate during backup, coverage/ownership metadata is needed to assemble artifacts. Product/version and specialized backup tooling govern support.

## 31. DynamoDB: Managed Service Has No Customer-Facing "Per-Node Snapshot"

With DynamoDB, users do not manage physical data nodes or create per-node filesystem snapshots.

Data protection mechanisms typically involve:

- On-demand backups.
- Point-in-time recovery (PITR).
- Service export/restore capabilities.
- Global tables/cross-region replication with distinct semantics.

### 31.1. Ask the Right Questions

Do not ask "was DynamoDB node A snapshotted before node B?" when the API exposes no such concept. Ask:

- How does backup/PITR guarantee consistent state at the **table** level?
- What are the permitted recovery points and retention window?
- Are GSIs and which metadata included?
- Does restore create a new table or overwrite the old table?
- What cutover/permission/configuration steps follow restore?
- Is an atomic snapshot guaranteed across **multiple tables** or regions?

### 31.2. Do Not Infer Multi-Table Global Consistency

An application transaction may touch multiple tables or depend on S3/Kafka. Having PITR on both tables does not automatically create a consistent snapshot of the **entire application** at one causal point without coordination.

### 31.3. Managed Metrics Still Require Measurement

The provider protects underlying infrastructure, yet the application team must run restore drills, check data/indexes, verify IAM, test application readiness, and measure real RPO/RTO.

## 32. Couchbase and Neo4j: Know Each Engine's Backup Scope

Other NoSQL engines have their own backup/restore tools:

- Couchbase has distinct services and buckets/scopes/collections; a KV data snapshot does not automatically capture full Search/Analytics/Index state across every configuration.
- Neo4j clustered databases have specific semantics around transactions, database backups, log recovery, and cluster roles; backing up one member does not equate to backing up the entire logical graph across every topology.

**Never use a generic strategy** like "copy each node's data folder" across these products. Identify the exact product, version, backup tool, online/offline mode, cluster scope, logs, and restore protocol.

## 33. Multiple Databases in One Application: No Automatic Global Snapshot Exists

An Order application commonly has:

```text
MongoDB -> authoritative Orders
DynamoDB -> idempotency ledger
Kafka -> OrderEvents
Elasticsearch -> search index
Redis -> cache
Object storage -> invoice PDFs
```

A consistent MongoDB snapshot does **not yet** mean every other service is consistent with it.

### 33.1. Identify the Source of Truth

Classify:

- **Authoritative:** must not be lost beyond RPO, e.g., ledger.
- **Durable event history:** replayable by offset/retention.
- **Derived:** rebuildable, e.g., Search.
- **Ephemeral:** discardable and refillable, e.g., cache.

Restore approaches follow role—not every store needs simultaneous snapshotting.

### 33.2. Cross-System Global Cuts Require a Protocol

A consistent cut between MongoDB and Kafka may need an outbox + source commit marker + broker offset checkpoint, or a rebuild strategy. Sending backup commands to two providers at the same second does not create a "global snapshot transaction."

## 34. Outbox: Bridging Source Transactions and Event Streams

A common pattern:

```text
Source transaction:
  Update Order
  Insert Outbox event in same transaction (if engine supports)
Commit

Outbox relay:
  Publish event to broker
  Mark/track delivery
```

### 34.1. When Restoring Source to Time C

What can happen:

- Outbox records are restored back to pending state.
- Some events were already published before the disaster.
- Consumers still hold offsets past C.
- Replay can cause duplicate deliveries or missing projections if miscoordinated.

### 34.2. Requirements

- Stable event IDs.
- Idempotent consumers.
- Source version/sequence guards.
- Watermark/offset metadata.
- Procedures to reset or rebuild projections.
- Policies for irreversible external side effects.

**Never simply restore the source, attach the latest broker offsets, and hope data aligns automatically.**

## 35. Recovering Search and Caches After a Source Restore

If the source restores to 10:00 while the Search index holds 10:05 state:

```text
Source Order status: DRAFT @10:00
Search Order status: PAID @10:05
```

Even if the Search API is blazingly fast, it reflects **a future state relative to the source**.

### 35.1. Strategies

- Wipe/rebuild Search from source and change stream at the right checkpoint.
- Choose a compatible Search snapshot and replay events.
- Use version guards so older events never overwrite newer state.
- Temporarily gate critical search queries until projections converge.
- Flush/refill Redis safely by namespace/version.
- Verify read-your-writes and deleted data suppression.

### 35.2. Do Not Ignore External Events

If a payment email was sent before the database rolled back, you cannot "restore the email." You need ledgers/reconciliation and business compensation—not just data copies.

## 36. Data Correctness: Invariants to Prove After Restore

Examples:

| Domain | Invariant |
| --- | --- |
| Banking | Total funds conserved when accounting for clearing accounts and external flows |
| Ordering | Each operation ID creates at most one Order |
| Inventory | Total reserved does not exceed available per policy |
| Payments | Zero double charges during replay |
| Permissions | Revoked permissions do not resurrect outside recovery contract |
| Booking | No two active reservations occupy the same seat/slot |
| CDC | No events lost after committed source changes per contract |
| Tenants | No cross-tenant data reads or writes |
| Data deletion | Policy-deleted data is not restored |
| Search | Projections can be regenerated matching source versions |

### 36.1. A Snapshot with Clean Checksums Can Still FAIL

Checksums catch artifact corruption; they do not prove correctness of business relationships.

### 36.2. Invariants Relative to the Recovery Point

If recovery point C precedes an Order's creation, that Order's absence after restore may be valid under RPO. Tests must know **what should exist at C**, rather than mechanically comparing against the latest pre-disaster state.

## 37. RPO and RTO: Recoverability Must Be Measured

**RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a time interval.

**RTO (Recovery Time Objective):** maximum target time from incident until the service reaches its defined recovered state.

Example:

```text
RPO target: 5 minutes
RTO target: 30 minutes
```

If a backup completes at 09:55 with a capture watermark of 09:40, and the system fails at 10:00, the recovery point lags the incident by **20 minutes**, not 5 minutes.

### 37.1. RTO Comprises Multiple Steps

\[
RTO_{\text{actual}}
=
t_{\text{service-ready}}-t_{\text{incident-start}}
\]

Components:

```text
Detect incident
Decide recovery point
Provision/restore storage
Replay logs
Rebuild indexes
Validate data
Reconcile event consumers
Warm critical cache
Switch traffic
Pass smoke/correctness checks
```

### 37.2. Fast Backup Does Not Equal Fast Restore

A snapshot created in seconds can take hours of log replay, index builds, or transferring terabytes across network regions.

## 38. Managing Log Retention for Online Backups

Suppose a full backup takes 4 hours. To replay to C, you need unpruned log segments or corresponding consistent recovery markers throughout the entire run.

### 38.1. Pitfalls

- Circular oplog/commitlog wraps before the dump finishes.
- Slow archiver leaves log gaps.
- Restore lacks decryption keys for older logs.
- Snapshot and logs belong to different epochs/topologies.
- Backup source replica lags too far behind.
- 1-hour log retention while the backup runs for 4 hours.

### 38.2. Required Observability

```text
oldest retained log position
last archived durable position
archiver lag
backup start watermark
backup end watermark
log bytes pending
estimated retention headroom
restore replay progress
```

Never declare a backup recoverable based solely on "data file upload succeeded."

## 39. Risks of Long-Running Snapshots

A backup can run for hours on large datasets:

```text
S1 captured at logical point ...
S2 captured hours later ...
S3 still uploading ...
```

Events that can occur:

- Log window exceeds retention.
- Shard ownership changes.
- Schema migration runs.
- Node failover occurs.
- Certificates/credentials rotate.
- Storage snapshots expire.
- In-flight transactions pile up.
- Object store throttles uploads.
- Backup worker restarts.

### 39.1. Backup Jobs Need a State Machine

```text
PLANNED
  -> CAPTURING
  -> ARTIFACTS_UPLOADING
  -> LOGS_SEALED
  -> MANIFEST_VALIDATED
  -> RESTORABLE
```

`CAPTURE_DONE` is not `RESTORABLE`. On partial failure, never record incomplete artifacts as a valid recovery point.

## 40. Backup Manifest: Example Structure

An illustrative manifest:

```yaml
backupId: backup-2026-11-14-001
source:
  engine: illustrative-distributed-nosql
  deploymentId: cluster-prod-like-01
  topologyEpoch: 42
  schemaVersion: 117
  shardCount: 3
capture:
  recoveryPointId: C-105
  consistencyModel: coordinated-logical-cut
  coordinatorDecisionLog: txn-decisions-105
  startedAtUtc: 2026-11-14T09:55:00Z
  completedAtUtc: 2026-11-14T10:05:00Z
artifacts:
  - shardId: S1
    nodeRef: backup-source-A
    snapshotRef: snap-S1-101
    recoverTo: LSN-9100
    sha256: <expected-artifact-hash>
  - shardId: S2
    nodeRef: backup-source-B
    snapshotRef: snap-S2-88
    recoverTo: LSN-12005
    sha256: <expected-artifact-hash>
  - shardId: S3
    nodeRef: backup-source-C
    snapshotRef: snap-S3-97
    recoverTo: LSN-7501
    sha256: <expected-artifact-hash>
dependencyReferences:
  - config-epoch-42
  - schema-version-117
  - encryption-key-version-8
  - archived-log-set-001
validation:
  coverage: PASS
  logContinuity: PASS
  restoreDrillId: drill-2026-11-14-02
  status: RESTORABLE
```

**This is not a standardized format of MongoDB, Cassandra, or Elasticsearch.** Values in the manifest must be generated/verified by an evidence-backed workflow—never hand-typed `PASS` and treated as certification.

### 40.1. Fields to Protect

- Credentials and private keys **do not belong in the manifest**.
- Encryption key references instead of raw keys.
- ACL/IAM on artifacts and manifests.
- Immutable backup IDs.
- Artifact hashes and integrity verification.
- Retention/legal hold duration.
- Source, topology epoch, schema, and compatibility.

## 41. Backup Access Control and Encryption

Backups often contain sensitive data across many tenants. Centralizing artifacts in a bucket must never create weaker authorization boundaries than production.

Check:

- Encryption in transit and at rest.
- KMS key policies and rotation.
- Least-privilege IAM for backup/restore workers.
- Never share ordinary application credentials with backup admins.
- Audit logs for downloads, deletes, and restores.
- Object lock/immutable backups suitable against ransomware.
- Offsite/cross-region copies when disaster models require them.
- Data residency and retention.
- Access revocation when employees or tenants lose authorization.

### 41.1. Immutable Backups Still Need a Delete Policy

Immutable retention and personal data deletion requests can clash. Establish legal/contractual policies and appropriate mechanisms rather than promising "instant deletion from all backups" if unsupported.

### 41.2. Never Store Raw Secrets Alongside Snapshots

Secrets, private keys, and credentials should be managed separately. Missing keys at restore time render data unusable, so DR drills must verify **key grant and decryption capability**, without copying keys into artifacts.

## 42. Restore Drills: Better Evidence Than Job Status

A restore drill can proceed as:

1. Provision an **isolated environment** with sufficient capacity.
2. Select `backupId` and recovery point C.
3. Read/verify manifest, artifact hashes, and log dependencies.
4. Restore required schemas/catalogs/topology per supported tools.
5. Restore snapshots and replay logs per protocol.
6. Resolve prepared transactions/recovery state properly.
7. Restore or rebuild search/cache/read models.
8. Attach/reset CDC offsets and event deduplication.
9. Verify representative records and committed operations.
10. Verify business invariants.
11. Run Java application read/write smoke tests.
12. Measure time to service-ready and record observed RPO/RTO.

### 42.1. Never Overwrite Production Without Approval

A dedicated sandbox or DR environment prevents overwriting live data. If a real cutover is required, enforce change control and procedures for source/quorum/traffic.

### 42.2. Restore Success Has Multiple Levels

```text
ARTIFACTS_READABLE
DATABASE_ENGINE_STARTED
SCHEMA_AND_DATA_AVAILABLE
TRANSACTIONS_RECOVERED
PROJECTIONS_RECONCILED
APPLICATION_READY
BUSINESS_INVARIANTS_VERIFIED
```

`Database started` does not equal `business ready`.

## 43. Recovery and "Future" Data Must Be Handled Intentionally

Suppose the source restores to C=10:00, yet external services recorded operations after C:

```text
10:02  Payment provider already charged
10:04  Invoice email sent
10:10  Source database lost
```

Restoring the database to 10:00 leaves post-C side effects intact.

### 43.1. Do Not Blindly Replay to "Catch Up"

If the API retries payments without idempotency checks, double charges occur. Reconcile via stable operation IDs/provider ledgers and compensation workflows.

### 43.2. Pick the Recovery Point by Business Impact

Newer recovery points reduce data loss, yet if logs are incomplete or a multi-system cut is inconsistent, choosing an untrustworthy newer point can be worse than a slightly older verified one.

## 44. Simulating an Inconsistent Cut in Java

To build intuition for causal ordering, we can model a set of events. Each event records an ID and the ID of its immediate causal predecessor.

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public final class ConsistentCutDemo {
    public record Event(
        String id,
        String process,
        String requiresEventId
    ) {}

    public static boolean isCausallyClosed(
            List<Event> included) {

        Set<String> ids = included.stream()
            .map(Event::id)
            .collect(Collectors.toSet());

        for (Event event : included) {
            String required = event.requiresEventId();

            if (required != null && !ids.contains(required)) {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        Event debit = new Event(
            "debit", "S1", null);
        Event send = new Event(
            "send-credit", "S1", "debit");
        Event receive = new Event(
            "receive-credit", "S2", "send-credit");

        System.out.println(isCausallyClosed(
            List.of(debit, send))); // true

        System.out.println(isCausallyClosed(
            List.of(receive)));    // false
    }
}
```

### 44.1. Limitations of the Simulation

- `requiresEventId` models partial causal ordering, not a full vector clock.
- Real programs have multiple predecessors and intra-process ordering.
- Checking causal closure does not prove transaction atomicity or application consistency.
- Do not use this snippet to pick MongoDB/Cassandra recovery positions.

It merely illustrates why **including an effect without its cause** forms an inconsistent cut.

## 45. Java: Post-Restore Invariant Checks

An application check can start from **logical operations** committed prior to the recovery point.

Domain-oriented pseudo-Java example:

```java
public final class RestoreVerifier {
    public void verifyTransfer(
            String transferId,
            long expectedAmountMinor,
            LedgerReader ledger) {

        var debit = ledger.findDebit(transferId);
        var credit = ledger.findCredit(transferId);

        if (debit == null || credit == null) {
            throw new IllegalStateException(
                "Incomplete committed transfer");
        }

        if (debit.amountMinor() != expectedAmountMinor
                || credit.amountMinor() != expectedAmountMinor) {
            throw new IllegalStateException(
                "Transfer amounts mismatch");
        }

        if (!debit.tenantId().equals(credit.tenantId())) {
            throw new SecurityException(
                "Cross-tenant transfer mismatch");
        }
    }
}
```

`LedgerReader` is an abstraction to implement in your project; this code illustrates the verification pattern. Transfers involving multiple systems, fees, or external transactions need richer invariants. **Never iterate over present transfers and declare completeness if source data might be missing**; you need an authoritative expected set and recovery watermark.

### 45.1. Evaluating Transactions at Cut C

A transaction committed **after C** may legitimately be absent. A transaction `PENDING` at C must be resolved per recovery protocol—never assumed committed.

### 45.2. Separate Verification from Production Privileges

Restore tests use scoped identities, test datasets, or isolated environments. Never trigger real financial side effects just to verify.

## 46. Checklist for Ensuring Full Dataset Coverage

A cluster-level backup should verify against topology:

- [ ] Every shard/token/range is represented at the recovery point.
- [ ] Ownership and topology epoch metadata match the point.
- [ ] No range recently moved during a rebalance is missing.
- [ ] Artifacts for every component are durably stored.
- [ ] Selected replicas meet watermark/durability requirements.
- [ ] No required coordinator transaction decisions are missing.
- [ ] Logs span continuously from snapshots to the recovery target.
- [ ] Log ordering/epochs/gaps have been verified.
- [ ] Schemas and index metadata are compatible.
- [ ] Encryption key references remain resolvable.
- [ ] Corrupted/missing files are caught by checksums.
- [ ] Snapshot provenance and access permissions are preserved.
- [ ] Restore runbook matches the exact product/version.

### 46.1. Coverage Does Not Mean Consistency

Having files for every shard does not prove the shards sit at the same logical cut. Both **coverage** and **consistency** must be verified.

## 47. Post-Recovery Business Checklist

- [ ] Writes acknowledged through the recovery point are present per contract.
- [ ] No "half-committed" multi-shard transactions appear.
- [ ] No duplicate Orders caused by retries/replay.
- [ ] Balance/inventory invariants hold.
- [ ] Policy-deleted data is not resurrected.
- [ ] Tenant isolation and access controls remain intact.
- [ ] Outbox/source changes and events have a reconciliation path.
- [ ] Search/read models carry valid versions relative to the source.
- [ ] Caches do not return data newer than the recovery point.
- [ ] Idempotency ledger aligns with source.
- [ ] Background workflows do not resume from stale checkpoints.
- [ ] RPO/RTO measured through `APPLICATION_READY`.
- [ ] Audit logs and restore evidence are authorized and immutable.
- [ ] Rollback/cutover procedures are documented.

## 48. When to Choose Per-Node Snapshots?

Choose a per-node approach when:

1. The product **officially supports** per-node backups with a documented assembly/restore procedure.
2. You are protecting independent local node state.
3. The goal is restoring SSTables/segments within an engine-supported recovery mechanism.
4. Data can still be reconstructed from an authoritative source.
5. You have a way to retain/coordinate logs, metadata, token ranges, and committed transactions.
6. Risk scope is small enough that snapshots serve purely local recovery.

### 48.1. Do Not Choose It If...

- The business executes cross-shard transactions without coordinator recovery.
- Metadata/range placement changes mid-capture.
- The recovery contract requires a database-wide point unsupported by the tool.
- Log retention and restore compatibility cannot be proven.
- It has never been restore-tested.

## 49. When Do You Need a Dataset-Consistent Snapshot?

Prefer cluster/application-consistent backups when:

- Recovering the **entire data source** after a disaster.
- Multi-shard transactions or cross-partition invariants exist.
- Strict financial, inventory, or booking constraints apply.
- Shard migrations and complex metadata occur.
- You require a verifiable recovery point aligned with RPO.
- Compliance mandates disaster recovery.
- Multiple state-coupled tables/collections must restore together.
- Dependent services require coordinated replay.

### 49.1. "Global Snapshot" Does Not Necessarily Mean Downtime

Specialized solutions can establish consistent recovery points while the system continues accepting writes. The trade-off is coordinator complexity, history/log retention, storage, and restore complexity.

## 50. Comprehensive Comparison

| Dimension | Independent Per-Node Snapshots | Dataset-Consistent Snapshots |
| --- | --- | --- |
| Unit | Node/volume/local files | Logical dataset / cluster scope |
| Capture time | Usually per node | Per consistent point/protocol |
| Cross-shard causal ordering | Not automatically guaranteed | Must be handled |
| In-flight messages/transactions | May be missed/skewed | Must be recorded/resolved |
| Topology metadata | May be missing | Must align with recovery point |
| Single-node restore | Often convenient | May be heavier than needed |
| Full-cluster restore | Needs custom assembly/replay protocol | Designed target |
| Coordination overhead | Low at capture time | Higher depending on solution |
| Online writes | May keep running without global cut | Supported per tooling |
| Correctness verification | Depends on external source | Still must test domain invariants |
| RPO | Depends on snapshot/log age | Clearer logical point if guaranteed |
| RTO | Can be fast for a single node | Depends on shards, logs, rebuilds |
| Reliability | Cannot be inferred from checksums alone | Requires manifest and restore drill |

**Neither column is universally superior for every problem.** Choose based on recovery objectives and product capabilities.

## 51. Backing Up While the Cluster Loses a Node

A data node dies and a backup starts:

```text
RF/replicas may be reduced
Quorum writes may continue or fail
Some ranges lack a replica
Repair/streaming is about to begin
```

Ask:

- Do enough replicas remain holding state for the recovery point?
- Does the tool permit backups in a degraded state?
- Does the backup mark partial/failed if a range is missing?
- Is there a risk of snapshotting a stale secondary?
- Will subsequent replica repair affect log retention?
- Can restores from that artifact be executed safely?

### 51.1. Never Patch a Missing Range with "Whatever Latest Snapshot You Find"

If a range is missing, use the engine's recovery/replication protocol—never arbitrarily copy data from an unchecked replica. A newer copy does not necessarily match the chosen global cut.

## 52. Backing Up During Node Additions or Resharding

During scale-out:

```text
T1: range R belongs to S1
T2: migration to S2 begins
T3: S2 receives data and catches up
T4: metadata switches ownership
T5: S1 cleans up
```

Per-node snapshots taken at different instants may capture images of R mismatched with ownership metadata. A cluster-aware backup must bind snapshots to a topology epoch or track migrations via protocol.

### 52.1. Operational Options

- Use backup tools that support concurrent migrations.
- Or defer rebalancing during maintenance windows if policy/engine requires it.
- Or use global coordination to keep ownership and data consistent.
- Afterward, verify coverage by shard/range.

**Do not prescribe "always disable the balancer" for every product/version**; follow vendor documentation and test specifically.

## 53. How Do Backups Impact Performance?

A snapshot may update copy-on-write metadata quickly, while uploads, checksums, and log retention still consume resources.

Metrics:

```text
backup duration and bytes/s
disk read/write IOPS and latency
CPU compression/encryption
network egress
copy-on-write space usage
free disk / object store capacity
replication lag
write acknowledgement latency
log archive backlog
query p95/p99
throttle/timeout rate
```

### 53.1. Fast Snapshots Are Not Free

Copy-on-write snapshots consume heavy space when post-snapshot writes modify many blocks. Backup sources can also suffer from random reads or WAL retention pressure.

### 53.2. Measure After the Backup Too

Once uploads finish, the database may still face compaction, replica catch-up, or cold caches. Maintain workload and observe the recovery window rather than stopping tests the moment the job ends.

## 54. Runbook: Building a Cluster-Wide Backup Workflow

1. Identify source-of-truth scope and dependencies.
2. Document product, version, topology, shards, replicas, and tokens.
3. Choose the consistency model and recovery-point guarantee.
4. Select backup tooling **that supports that scope**.
5. Verify credentials, encryption, backup target, and retention.
6. Ensure log retention and storage headroom.
7. Define behavior during shard migrations and failovers.
8. Initialize coordinator and snapshot/log markers.
9. Capture components per official protocol.
10. Upload artifacts and dependency logs.
11. Generate/seal the manifest with checksums and watermarks.
12. Verify coverage, metadata, and log continuity.
13. Mark `RESTORABLE` only after appropriate validation.
14. Run a restore rehearsal in an isolated environment.
15. Check business invariants and RPO/RTO.
16. Record audit trails, monitoring, and alerts for missing backups.

### 54.1. Recovery Point Differs from Job Completion

Dashboards should separately display `recoveryPointTime`, `backupCompletedAt`, and `latestRestorablePointAge`.

## 55. Runbook: Full-Cluster Restore After a Disaster

1. Preserve evidence and determine incident scope.
2. Select a trustworthy recovery point C based on RPO and available logs.
3. Verify manifest, checksums, decryption keys, and compatibility.
4. Stand up an isolated cluster with a supported topology.
5. Restore required schemas, catalogs, and metadata.
6. Restore snapshots by shard/range and log dependencies.
7. Replay logs **strictly to C**—never arbitrarily replay each shard to latest.
8. Resolve prepared transactions per database recovery protocol.
9. Verify data consistency/coverage and replica health.
10. Rebuild caches, search, and CDC projections from source.
11. Reconcile external payment, email, and fulfillment effects.
12. Verify authz, tenant isolation, and access controls.
13. Run functional, security, and load smoke tests.
14. Measure application-ready time and confirm RPO/RTO.
15. Cut over using an approved runbook with rollback and audit trails.
16. Do not admit new writes before confirming primary authority and traffic ownership.

## 56. Runbook: Detecting Inconsistent Per-Node Backups

Symptoms:

```text
All snapshot files exist.
Database engine starts.
But cross-shard balance/transaction invariant fails.
```

Investigation sequence:

1. Do not allow writes onto the suspect state.
2. Inspect backup ID and per-node snapshot timestamps/log positions.
3. Check topology epoch, shard movements, and roles.
4. Locate transaction IDs showing mismatched before/after states.
5. Inspect coordinator decision logs and any log gaps.
6. Verify whether logs replayed strictly to one recovery cut.
7. Search for earlier backups with sound manifests/consistency.
8. If supported by the engine, run official recovery protocols.
9. Reconcile against authoritative external ledgers.
10. Document any ACKed operations missing or violating contract.
11. Escalate the incident per data risk severity.
12. Fix the backup workflow—do not just swap in a faster copy script.

### 56.1. Never "Patch" Data by Intuition

A transaction might be pending/in-flight, rolled back, or already charged externally. Never fabricate credits/debits just to force totals to balance.

## 57. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| "Snapshot per node = cluster snapshot" | Lacks consistent cut | Cluster-aware protocol |
| Triggering snapshot commands around the same second | No global ordering guarantee | Commit watermark/log coordination |
| Using file `createdAt` as recovery time | `mtime` is not commit time | Logical recovery point |
| Snapshotting any replica due to low load | May lag or miss writes | Validate stable state/watermark |
| "Healthy quorum means consistent backup" | Quorum does not establish backup cuts | Explicit backup protocol |
| "Multiple replicas mean no backups needed" | Deletes/corruption replicate | Independent restore points |
| Copying raw DB files while writing | File set may be unrecoverable | DB-native backup/checkpoint |
| Snapshotting data volume without WAL volume | Missing recovery dependency | Volume consistency group/logs |
| Single-volume LVM snapshot = cluster snapshot | Different scope | Cross-volume/cluster coordination |
| Separate `mongodump --oplog` per shard = global snapshot | Lacks sharded coordination | Supported sharded backup |
| Cassandra node SSTable snapshot = transaction cut | No shared transaction protocol | Schema/log/recovery strategy |
| Copying Elasticsearch data dirs | Shard metadata/segment inconsistency | Snapshot repository |
| Per-master Redis RDB preserves global cut | Cross-slot writes and ordering | Engine/app restore contract |
| Treating DynamoDB backup like killing a node | Managed service, no such API | Service backup/PITR |
| "Search snapshot = authoritative Order recovery" | Search is derived data in many systems | Restore source and rebuild |
| Snapshots without log retention | Cannot PITR to target | Archive/log continuity |
| Replaying each shard to "latest log" | Can form inconsistent cuts | Coordinated recovery target |
| "Checksum PASS = business PASS" | Integrity differs from semantic correctness | Domain invariants |
| "Job SUCCESS = restorable" | Artifacts may be missing/undecryptable | Restore drill |
| Backup completion time = recovery point | Capture watermark differs | Log both |
| Restoring source while keeping old caches | Future/stale data | Invalidate/rebuild |
| Trusting latest CDC offset after restore | Source rolled back | Offset/version reconciliation |
| Triggering new side effects on replay | Double payments/emails | Idempotency/compensation |
| Testing restores directly over production | Risk of data loss | Isolated restore |
| Omitting schemas/roles from plans | App fails to become READY | Metadata/permission plan |
| Losing backup decryption keys | Artifacts become useless | Key lifecycle DR |
| Storing backup snapshots on same host | Lost in same failure domain | Durable/offsite copies |
| Ignoring shard migrations during capture | Ownership mismatches | Topology epoch coverage |
| Testing only with a few KB of data | Hides log/pruning/IO issues | Production-like load |
| Skipping RPO/RTO validation | Actual SLA unknown | Measure drills |
| Backing up all systems same second = globally consistent | No multi-system protocol | Source+outbox+rebuild |
| Comparing only document counts | Counts can match while relations break | Transaction/referential checks |

## 58. Quick Decision Checklist

Ask in order:

1. **What is the recovery objective?** Recover one node, one table, or the whole app?
2. **Are there cross-shard transactions or invariants?**
3. **Which consistency level does the tool guarantee?**
4. **How is the logical recovery point identified?**
5. **Are concurrent writes supported during snapshotting?**
6. **How are in-flight transactions/messages handled?**
7. **Do shards/tokens have complete coverage per topology epoch?**
8. **Are logs contiguous through the target?**
9. **Are schemas, indexes, catalogs, credentials/keys, and permissions included?**
10. **How do external systems/CDC/caches/Search recover?**
11. **Are checksums/immutable manifests and auditing present?**
12. **Has a full restore been tested in an isolated environment?**
13. **Do business invariants and data residency hold post-restore?**
14. **Do measured RPO/RTO meet the contract?**

If any question lacks evidence, never call the snapshot "guaranteed dataset-consistent recovery."

## 59. Practical Exercises

### Exercise 1 — Scope Identification

A cluster has 4 shards, 3 replicas each. You snapshot the data files of a single replica.

**Question:** Is that a cluster-wide snapshot?

**Hint:** No; it is only one replica of one shard.

### Exercise 2 — Multiple Files

You have snapshots from all 12 nodes.

**Question:** Does that prove global consistency?

**Hint:** No; you need a protocol/cut and metadata/log history.

### Exercise 3 — Causal Cut

A snapshot contains `receive(M)` without `send(M)`.

**Question:** Why is it inconsistent?

**Hint:** Violates happens-before closure.

### Exercise 4 — In-Flight Message

A snapshot contains `send(M)` without `receive(M)`.

**Question:** Can the cut be consistent?

**Hint:** Yes, if channel state is appropriately recorded/recovered; application invariants still need handling.

### Exercise 5 — Money Transfer

S1 was captured before debit; S2 after credit.

**Question:** What is the risk?

**Hint:** Restoring mixes pre/post transaction states and can fabricate money.

### Exercise 6 — Wall-Clock Timestamps

Two servers both record `10:00:00Z` for their snapshots.

**Question:** Is that enough to prove a global cut?

**Hint:** No; timestamps do not establish commit/causal ordering.

### Exercise 7 — Crash-Consistent

An LVM snapshot captures only the data volume while WAL sits on another volume.

**Question:** What must be checked?

**Hint:** Volume consistency and database recovery protocol.

### Exercise 8 — Replica Lag

Primary is at LSN 1200; follower is at 1100.

**Question:** Does the follower snapshot contain all writes ACKed up to 1200?

**Hint:** Cannot be asserted; check ACK/durability rules and log replay.

### Exercise 9 — Quorum

`RF=3`, writes use quorum.

**Question:** Can global backup coordination be skipped?

**Hint:** No; quorum and backup cuts serve different goals.

### Exercise 10 — Quiescence

You block HTTP writes, yet a Kafka consumer keeps writing to the database.

**Question:** Is the entire system quiesced?

**Hint:** No; there is a non-HTTP writer.

### Exercise 11 — MVCC

The engine provides snapshot reads at C across every shard per contract.

**Question:** Does that automatically produce a backup file?

**Hint:** No; you still need export/checkpoints/artifacts/logs/restores.

### Exercise 12 — Log Gap

Snapshot is at LSN 100; logs cover 101–150 and 156–200.

**Question:** Can you cleanly replay to 200?

**Hint:** Cannot be claimed when 151–155 are missing under protocol.

### Exercise 13 — Recovery Point

Backup finishes at 10:10 with watermark 10:00; incident occurs at 10:20.

**Question:** What is the observed RPO without additional PITR?

**Hint:** Roughly 20 minutes back to the recovery point.

### Exercise 14 — Prepared Transaction

One shard's snapshot contains a `PREPARED` state.

**Question:** Can you arbitrarily pick `COMMIT` during restore?

**Hint:** No; follow the coordinator/transaction recovery log.

### Exercise 15 — MongoDB

A team runs `mongodump --oplog` separately on each shard.

**Question:** Can they claim a sharded-cluster-consistent snapshot?

**Hint:** No; a sharded-cluster-aware backup procedure is needed.

### Exercise 16 — Cassandra

One node completes `nodetool snapshot`.

**Question:** Does it contain all token ranges of the keyspace?

**Hint:** No, depending on node ownership/replication.

### Exercise 17 — Cassandra Tombstones

Restoring an old snapshot and ignoring newer deletes/tombstones.

**Question:** What is the risk?

**Hint:** Deleted data may resurrect outside RPO/policy.

### Exercise 18 — Elasticsearch

You `tar` the `data` directory from every node while the cluster writes.

**Question:** Why shouldn't this be called a valid backup?

**Hint:** Does not follow supported snapshot repository/cluster metadata protocols.

### Exercise 19 — Redis

Three Redis Cluster masters have RDBs at different times.

**Question:** Do they achieve an atomic snapshot for cross-slot workflows?

**Hint:** Cannot be inferred from separate RDBs.

### Exercise 20 — DynamoDB

You want to take a filesystem snapshot of a DynamoDB node.

**Question:** Can this be done via customer APIs?

**Hint:** No; choose on-demand backups/PITR/service semantics.

### Exercise 21 — Derived Search

Source MongoDB restores to 10:00; Search still holds Orders from 10:05.

**Question:** What must be done?

**Hint:** Rebuild/roll back/reconcile Search against source and CDC position.

### Exercise 22 — Outbox

Restoring the source resets outbox records to `PENDING` even though events were already published.

**Question:** How do you prevent duplicate side effects?

**Hint:** Stable event IDs, idempotent consumers, and offset reconciliation.

### Exercise 23 — External Payment

Payment was charged at 10:04; database restores to 10:00.

**Question:** Can you charge again to "replay the Order"?

**Hint:** No; reconcile with provider/ledger and stable idempotency keys.

### Exercise 24 — Shard Migration

Range R is moving from S1 to S2 during capture.

**Question:** What does the manifest need?

**Hint:** Topology epoch, ownership, range coverage, and recovery protocol.

### Exercise 25 — Snapshot Metadata

A manifest stores only filename and size.

**Question:** What is missing?

**Hint:** Logical cut/log positions, schema/topology, hashes, encryption refs, provenance.

### Exercise 26 — Backup Security

Artifacts are encrypted, yet the KMS key was deleted.

**Question:** Can the backup be considered recoverable?

**Hint:** No, if it cannot be decrypted per protocol.

### Exercise 27 — Restore Success

The database process starts after restore, yet some multi-shard transfers miss their credits.

**Question:** PASS or FAIL?

**Hint:** FAIL for application-consistent recovery.

### Exercise 28 — Node Down

One shard is missing a replica; the tool reports a partial backup.

**Question:** Should it be marked `RESTORABLE`?

**Hint:** No, if coverage/durability falls short of contract.

### Exercise 29 — RTO

Restoring snapshot files takes 10 minutes; rebuilding indexes 25 minutes; application checks 10 minutes.

**Question:** What is the minimum observed RTO if run sequentially?

**Hint:** 45 minutes excluding detection/cutover.

### Exercise 30 — End-to-End DR Design

A Java Order API uses a sharded MongoDB source, Cassandra event history, Redis cache, OpenSearch projection, Kafka outbox, and object storage. Nightly per-node snapshots exist; SLA requires 5-minute RPO and 45-minute RTO. Frequent shard migrations occur.

**Requirements:**

1. Identify sources of truth and transaction boundaries.
2. Explain why current per-node snapshots are insufficient.
3. Design coordinated recovery points, manifests, and log retention.
4. Plan how to handle shard migrations and failovers during backups.
5. Plan restoring the source to C and rebuilding projections.
6. Handle outbox/offsets/dedup and external side effects.
7. Define Order/Payment/Tenant invariants.
8. Build tests verifying data coverage and real RPO/RTO.
9. Specify backup immutability, encryption keys, and auditing.
10. Compare cost and downtime of quiescence vs. online snapshots.

**Hint:** Start from the recovery contract, not snapshot file counts. Select a supported cluster backup/transaction-log solution, then verify via full restore drills.

## 60. References and Further Reading

When implementing, consult documentation for your **exact version and deployment mode**:

- MongoDB backup overview: https://www.mongodb.com/docs/manual/core/backups/
- MongoDB sharded cluster administration: https://www.mongodb.com/docs/manual/sharding/
- MongoDB `mongodump`: https://www.mongodb.com/docs/database-tools/mongodump/
- Apache Cassandra operations: https://cassandra.apache.org/doc/latest/
- Elasticsearch snapshot and restore: https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-restore.html
- OpenSearch snapshot and restore: https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/snapshots/
- Redis persistence: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- DynamoDB backup/restore: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Backup-and-Restore.html
- DynamoDB PITR: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/PointInTimeRecovery.html
- Couchbase backup: https://docs.couchbase.com/server/current/backup-restore/backup-restore.html
- Neo4j backup and restore: https://neo4j.com/docs/operations-manual/current/backup-restore/
- Chandy, K. M. & Lamport, L., *Distributed Snapshots: Determining Global States of Distributed Systems* (1985).

Product documentation may change URLs, tools, and guarantees. A textbook distributed snapshot algorithm never replaces vendor-supported backup guidance for your actual engine.

## 61. Conclusion

**Per-node snapshots and dataset-consistent snapshots solve two different problems.** Per-node snapshots preserve local state and serve as useful backup components, yet individual artifacts can be captured before/after different transactions, omit in-flight messages, lack logs, or span mismatched topology epochs. Having all files and valid checksums **does not prove** a safe recovery point for the entire cluster.

A trustworthy global snapshot requires an **explicit consistency definition**: causal cuts, transaction-consistent recovery points, and matching business invariants. Engines achieve this through quiescence, MVCC, coordinated snapshots, log replay, or dedicated backup protocols; MongoDB, Cassandra, Redis, Elasticsearch/OpenSearch, and DynamoDB each have distinct scopes, capabilities, and limits.

In operations, identify sources of truth, choose recovery points per RPO, maintain log continuity, capture the right shard/metadata scope, seal manifests, verify permissions and encryption keys, and **rehearse restores in isolated environments while reconciling business outcomes**. When multiple systems participate, recover event streams, projections, caches, and external side effects by version/offset instead of assuming near-simultaneous snapshots suffice. **Backups only hold true value when data can be restored consistently, with proper permissions, within committed deadlines.**
