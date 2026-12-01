# Crash Recovery and the Limits of Each Durability Mode in NoSQL

## 1. Is a Successful Write Guaranteed to Survive a Crash?

An order service receives a payment request and writes:

```json
{
  "_id": "PAY-1001",
  "orderId": "ORD-1001",
  "amountVnd": 520000,
  "status": "CONFIRMED",
  "version": 1
}
```

The database returns **write succeeded**. Immediately afterward, the database process terminates abruptly, the host loses power, or the primary node becomes unreachable. Once the system comes back, does `PAY-1001` still exist?

You cannot answer merely by saying "NoSQL has high durability" or "the data was written to the database." The outcome depends on at least four factors:

1. **Acknowledgment mechanism:** at what point did the database return success?
2. **Durability mode:** did the data sit only in memory, in a write log, or synced to durable storage?
3. **Replica count and placement:** do other replicas hold the record, and did they persist it durably?
4. **Failure class:** was it only a process crash, an OS crash, a drive failure, a node loss, or an entire region outage?

This lesson focuses on **crash recovery** and **the limits of each durability mode** in NoSQL storage—from WAL/commit logs, `fsync`, snapshots, and replication to backups and disaster recovery. Examples illustrate Redis, MongoDB, Cassandra, DynamoDB, Elasticsearch/OpenSearch, Neo4j, and RocksDB.

### An Opening Scenario

```text
10:00:00.000  Client sends create payment PAY-1001
10:00:00.015  Database receives and applies change in memory
10:00:00.020  Database returns ACK success
10:00:00.021  Host OS loses power
10:00:07.000  Machine reboots
10:00:08.000  Application queries PAY-1001
```

If ACK only confirmed **presence in memory**, a crash can wipe the record. If ACK waited for the **journal/WAL to sync to durable storage**, recovery after a host crash has far better protection. If the node's disk dies completely, persisting on that single node is insufficient; you must examine replication or backups.

**Core point:** durability is not a binary "yes/no" label divorced from failure types. It is **a commitment under a specific failure model**.

## 2. Distinguishing Acknowledgment, Visibility, Durability, and Recoverability

The terms below are related yet not synonymous.

| Concept | Question | Example |
|---|---|---|
| **Acknowledgment (ACK)** | What did the server report to the client? | Write command returns success |
| **Visibility** | Does a read observe the new value? | Search query finds the new order |
| **Durability** | Does the data survive the guaranteed crash class? | Journal was `fsync`ed and replayed |
| **Replication** | Are copies held on other nodes/zones? | Three replicas received the record |
| **Recoverability** | Can data/service be restored to required state? | Restore backup + replay logs |
| **Consistency** | Do replicas and reads/writes observe state per contract? | Does read-after-write see the new version? |
| **Atomicity** | Does an operation/transaction happen all-or-nothing? | No half-applied transaction visible |

Three examples:

- A record can be **visible** via cache without being `fsync`ed. Reading it back **does not prove** it survives power loss.
- A record can be durably persisted on the primary yet absent from a search index due to asynchronous refresh. **Not showing up in search does not mean the record was lost.**
- A record can replicate to two replicas whose journaling policies have not persisted it yet. **Replication and persistence are two independent axes.**

### ACID Must Not Be Misread as "Immune to All Disasters"

In ACID, **D (Durability)** describes the persistence of committed changes under the system's contract. It **does not automatically promise** survival when all disks fail simultaneously, a whole region goes down, an administrator deletes data by mistake, or an app bug writes bad updates.

A transaction can be atomic without desired cross-node replication. An eventually consistent system can still durably persist individual writes. Read **write concern, journaling, replication, and recovery settings** rather than relying on technology labels.

## 3. Classifying Failures Before Discussing Durability

| Failure | What becomes untrustworthy? | Protection typically needed |
|---|---|---|
| **Process crash** | Process memory, uncommitted work | WAL/transaction log, persisted data, restart/replay |
| **OS/kernel crash** | OS memory and page cache may vanish | Syncing data/logs to durable storage |
| **Host power loss** | RAM, battery-unprotected caches, partial writes | `fsync` on reliable storage, checksums/recovery |
| **Disk/node failure** | Node-local storage unusable | Independent replicas, backup/restore |
| **Primary failover** | Active writer changes; un-replicated writes can roll back | Appropriate write concern/quorum and leader election |
| **Availability Zone loss** | A group of nodes and local infra down | Cross-AZ replica placement |
| **Region loss** | Multiple AZs and services in region unavailable | Cross-region replication/backups and DR plan |
| **Corruption/bug/accidental delete** | Bad state replicates rapidly | Independent backups, PITR, audit, integrity checks |
| **Lost ACK response** | Client doesn't know if write committed | Idempotency keys, verification queries, safe retries |

**Never collapse "crash" into one single event.** Restarting a process may still read data sitting in the OS page cache, whereas a reboot or power outage wipes that page cache. Passing a `kill` process test **does not prove** power-loss safety.

### Layered Durability Model

```text
                     Multi-region, independent backups
                               ▲
                               │ survives site/region loss
                   Replicas across nodes/AZs
                               ▲
                               │ survives single node/disk loss
                 fsync journal on one node
                               ▲
                               │ survives OS crash/power loss
                     Append log to page cache
                               ▲
                               │ often survives process crash
                     State in process RAM
                               ▲
                               │ easily lost on process crash
                          Request received
```

This diagram is an **intuitive model**, not the exact order of every write path. Some systems write to replicas concurrently or persist differently. Moving higher protects against broader failure classes, still bounded by replication protocols, leader failover, and hardware reliability.

## 4. From Memory to WAL: What Happens Before ACK?

A typical write path for a system with a write-ahead log (WAL) or commit log:

```text
Client sends WRITE
        |
        v
Check conditions / transaction
        |
        v
Create record in WAL / commit log
        |
        +------> Sync log to device? (fsync)
        |
        +------> Ship to replicas?   (replication)
        |
        v
Apply state to internal memtable/cache/index
        |
        v
ACK per configured policy
        |
        v
Flush/compaction/checkpoint/snapshot later
```

**Step ordering varies by engine** and depends on write concern, transactions, and replication. Some engines ACK before `fsync`; some require durable logs across multiple nodes; some replicate in parallel. Never infer concrete guarantees from this diagram without checking the DBMS's actual configuration.

### What Does a WAL Protect?

**Write-Ahead Logging** persists enough information to reconstruct accepted changes after a crash. Conceptually, the system persists the corresponding log entries before claiming the promised durability level for an operation.

On process restart:

```text
Load latest snapshot/checkpoint
               |
               v
Read valid WAL/commit log entries
               |
               v
Replay required operations
               |
               v
Restore consistent state
               |
               v
Open queries/writes per policy
```

This is a common pattern, while exact log format, replay order, uncommitted-transaction handling, and index recovery are engine-specific details.

### What Role Do Checkpoints and Snapshots Play?

Replaying the entire log from day one on every startup would take forever. **Checkpoints/snapshots** record a state milestone to bound how much log must be replayed. They speed up recovery, yet an old snapshot **lacks** later changes if accompanying logs are missing.

A system might use:

```text
Snapshot at 10:00
  + WAL from 10:00 to 10:05
  -> restores state up to 10:05
```

If WAL from 10:03 to 10:05 was not durably synced and vanished, only the 10:00 snapshot and surviving logs replay. The ACK policy defines **which writes should have survived** the crash.

## 5. `write()` Differs from `fsync()`: Understanding Storage Boundaries

In many operating systems, writing to a file places bytes into the **page cache** and returns; writing those bytes down to physical media happens later. Sync calls like `fsync` or equivalents ask the stack to push data and required metadata down to durable storage.

Example:

```text
Application    OS page cache          Storage device
    |                |                       |
    | write(log)     |                       |
    +--------------->|                       |
    | write returns  |                       |
    |                |---- flush later ----->|
    | fsync(log)     |                       |
    +--------------->|---- sync ----------->|
    | fsync returns  |                       |
```

### Limits to Remember

- A successful `write()` **does not always mean** data survives an OS crash.
- `fsync()` protects per the OS/filesystem/storage contract, yet bad hardware, buggy firmware, unprotected controller caches, or virtualization layers can weaken real-world guarantees.
- When transactions touch multiple files or metadata, **consistent crash recovery** also depends on log ordering, checkpoints, atomic renames, checksums, and directory syncs.
- Syncing a WAL on one node **does not** protect against unrecoverable node/disk loss.
- Calling operations across separate systems with per-system `fsync` does not create a **cross-system atomic transaction**.

Hence "flushed to disk" must always be scoped to a concrete **device and failure model**, never a promise that copies everywhere are indestructible.

## 6. Group Commit: Durability and Performance Are Not Mutually Exclusive

Calling `fsync` per individual write increases latency and I/O. Many engines use **group commit**: batching multiple operations to share one log sync.

```text
WRITE A ----+
WRITE B ----+--> single log sync --> ACK eligible writes
WRITE C ----+
```

This improves throughput and amortizes per-operation `fsync` cost, while sync scheduling shapes latency and jitter. When an engine uses **periodic sync**, it can acknowledge writes ahead of the next `fsync` tick, leaving a risk window under certain crashes.

**Never interpret "fsync every second" as a mathematical guarantee of losing at most exactly one second of data.** Syncs can stall, load can queue, hardware can misbehave, and apps observe ACKs asynchronously. Measure and test the specific mode.

## 7. Replication and Quorum: Having Replicas Does Not Equal Durable Commit

Suppose there are three nodes:

```text
                    WRITE
                      |
                      v
                Primary / Leader
                   /      \
                  v        v
               Replica B  Replica C
```

An ACK policy might require:

- Only the leader confirms.
- A subset of replicas responds.
- A majority of replicas confirms.
- All live replicas confirm under consistency rules.

When the primary dies, whether a write survives depends on:

1. **Which replicas received the write before ACK?**
2. **In memory only, or durably persisted?**
3. **Which state does the leader election/failover protocol treat as authoritative?**
4. **Can writes not yet quorum-committed roll back?**
5. **Are replicas placed in independent failure domains?**

Example:

```text
T0: Leader A writes v7, ACKs alone
T1: A dies before B or C receives v7
T2: B is elected leader
T3: New cluster state lacks v7
```

In systems with failover and rollbacks, a write ACKed under a weak policy can disappear after electing a new leader.

### Quorum Does Not Eliminate All Risk

Quorum protects better against single-node loss or network partitions, yet does not protect against:

- Simultaneous loss of enough nodes to lose all copies of the write.
- Corruption propagating across replicas.
- Accidental deletes or buggy writes replicated cleanly.
- Lagging replication to another region.
- Replicas ACKing **before syncing to disk** if persistence settings allow it.

**Quorum governs how many/which copies participate in a decision; durability adds the depth question of whether each copy persisted durably.**

## 8. MongoDB: Write Concern, Journal, and Rollbacks

In MongoDB, key controls are **write concern** and journaling—for instance, in a replica set with a primary and secondaries.

### 8.1. Distinguishing `w` and `j`

- `w: 1`: client requests confirmation from the primary per configured write concern. Does not require majority confirmation.
- `w: "majority"`: waits for confirmation from a majority of voting data-bearing members per MongoDB rules.
- `j: true`: requires journal persistence before ACK per write concern and system configuration.
- `wtimeout`: time limit for waiting on write concern; a timeout **does not prove the write rolled back or never applied**.

Conceptual reasoning table:

| Setting | What is awaited before ACK (high level)? | Critical limits |
|---|---|---|
| `{w:1}`, journal not requested | Primary acknowledges write | Can be lost on crash or rolled back on failover depending on timing/config |
| `{w:1,j:true}` | Primary also satisfies journal requirement | Does not survive total primary disk loss or insufficient-replication rollbacks |
| `{w:"majority"}` | Majority condition satisfied | Journal behavior depends on journaling settings/version; does not survive whole-cluster loss |
| `{w:"majority",j:true}` | Majority plus journal per contract | Stronger in a standard replica set, still not a backup or whole-region protection |

**Table caveat:** exact majority-journaling behavior depends on MongoDB version and settings (e.g., `writeConcernMajorityJournalDefault` where supported). Verify your exact topology and version before promising RPO. Never assume defaults are identical across all MongoDB deployments.

### 8.2. Example MongoDB Command with Explicit Write Concern

In `mongosh` on a **test database**:

```javascript
db.runCommand({
  insert: "payments_demo",
  documents: [
    {
      _id: "PAY-1001",
      orderId: "ORD-1001",
      amountVnd: 520000,
      status: "CONFIRMED"
    }
  ],
  writeConcern: {
    w: "majority",
    j: true,
    wtimeout: 5000
  }
});
```

Before using in production, verify the replica set has enough members to satisfy `majority` and journaling is configured appropriately. Never write code that swallows write concern errors and assumes success merely because no other layer threw.

### 8.3. Can `w:1,j:true` Lose Writes on Failover?

Suppose A is primary and B/C are secondaries:

```text
A: writes PAY-1001 to journal, returns ACK (w:1, j:true)
B: has not yet received PAY-1001
C: has not yet received PAY-1001
A: suffers total node loss
B: elected new primary
```

Even though the write persisted on A's disk, the surviving cluster may lack it. If A rejoins, uncommitted-majority history not matching the elected timeline can roll back. Therefore **journaling on one node does not substitute for failover-safe write concern**.

### 8.4. Majority Does Not Mean Every Replica Shows It Immediately

Reading from a lagging secondary can observe stale state depending on read preference and read concern. That is **read freshness**, distinct from whether the write is durable under write concern.

If the UI requires *read-your-writes*, configure read preference, read concern, or causal sessions properly. Never use a stale secondary read to conclude a majority write was lost.

### 8.5. Transactions and Journals

MongoDB supports multi-document transactions on suitable topologies. Transaction atomicity and commit durability still depend on write concern, journaling, and commit acknowledgment.

Important scenario:

```text
Client sends commitTransaction
Database commits successfully
Network drops before client receives response
Client observes timeout
```

The client cannot assume the transaction failed merely because it timed out. Drivers handle certain commit retries or label unknown commit outcomes; applications still need domain-level **idempotency** and verification queries rather than re-running payment creation with a new ID.

### 8.6. Recovery and Replica Rollbacks

After a crash or restart, MongoDB uses its journal and recovery mechanisms to reach a consistent state. During replica set failovers, monitor **new primary elections, replication lag, non-majority writes, and potential rollbacks**.

**What a single test cannot prove:** seeing a record survive a process restart does not prove survival across disk loss, loss of all replicas, restoring an old backup, or operator errors.

## 9. Redis: RDB, AOF, and Replicas Do Not Share One Durability Guarantee

Redis commonly serves as a cache, session store, counter, or high-speed data store. When using Redis as **data that cannot be lost**, understand persistence configuration thoroughly.

### 9.1. No Persistence

Without RDB snapshots or AOF enabled, in-memory data vanishes when the Redis process or node restarts. Fine for a **regenerable cache**, unsuitable as the sole home for financial transactions.

### 9.2. RDB Snapshots

RDB creates **point-in-time state dumps**. Conceptual config example:

```text
# Common Redis-style save triggers:
save 900 1
save 300 10
save 60 10000
```

These rules trigger snapshots based on key changes within time intervals—**they do not guarantee a snapshot runs every 60 seconds**. Default configs and implementation details vary by version.

If a crash strikes at 10:05 and the latest snapshot reflects 10:00, changes since 10:00 **risk not being recovered from RDB** unless another log/copy exists.

RDB is handy for snapshots/restores yet **does not provide per-ACK write durability**.

### 9.3. AOF — Append Only File

AOF logs state-mutating operations in a replayable format. Commonly cited sync modes:

| `appendfsync` | Idea | Trade-off |
|---|---|---|
| `always` | Syncs AOF very frequently, tied to writes | Stronger local host-crash protection, higher latency/throughput cost |
| `everysec` | Typically syncs roughly every second | Common balance; leaves an ACKed-but-unsynced window |
| `no` | Lets OS schedule flushes per OS mechanics | Lower overhead, higher crash data-loss risk |

Example snippet:

```text
appendonly yes
appendfsync everysec
```

**Never treat `everysec` as an absolute guarantee of at most one second lost** across every crash. `fsync` stalls, system load, I/O faults, AOF rewrites, and hardware behavior complicate real outcomes.

### 9.4. AOF Rewrites and Crash State

To prevent unbounded AOF growth, Redis rewrites the log from current state. Modern versions may manage AOF across multiple files and manifest metadata. On a crash mid-rewrite, the engine uses valid files and metadata to restart.

Operators should never manually delete AOF files that "look old" or splice logs by hand without knowing the **exact version's format and recovery rules**. A smaller rewritten file does not automatically mean recent ACKed writes were synced more strongly.

### 9.5. Redis Replication and `WAIT`

Standard Redis replication is **asynchronous**. A primary can ACK and crash before replicas receive the write.

The command:

```redis
WAIT 1 1000
```

blocks until at least one replica acknowledges processing prior writes from the client connection within an illustrative 1,000 ms timeout. It returns the count of confirming replicas; applications must **inspect the actual return count** rather than treating calling `WAIT` as unconditional success.

**Critical limitation:** `WAIT` **does not mean** writes were durably `fsync`ed on replicas, nor does it turn Redis into a strongly consistent quorum transaction engine. Failovers still follow replica selection rules and risk data loss. Some versions add dedicated persistence-wait options; check your version's exact contract rather than inferring it from `WAIT`.

### 9.6. Redis Can Lose Data Even After App Success

Typical scenarios:

- No RDB snapshot ran since the latest writes.
- AOF `everysec` had not synced the final batch.
- AOF `no` relied on delayed OS flushes.
- Primary ACKed before replicas caught up prior to failover.
- Disk failed despite local AOF sync.
- Key evicted or expired via TTL with no crash at all: **storage policy, not crash data loss**.

If Redis is a cache, **rebuild from the source of truth** on restart. If Redis is an authoritative store, analyze RPO, persistence, replicas, backups, and recovery rigorously.

## 10. Cassandra and ScyllaDB: Commit Log, Memtables, and Consistency Levels

Cassandra and many wide-column stores follow an LSM-like architecture:

```text
WRITE arrives at replica
      |
      +--> commit log
      |
      +--> memtable in RAM
                 |
                 v
              flush
                 |
                 v
              SSTables
                 |
                 v
             compaction
```

**In-RAM memtables are not the sole protection.** The commit log recovers writes not yet flushed to SSTables. On post-crash restart, the engine replays the commit log to rebuild state.

### 10.1. `durable_writes` and the Commit Log

In Cassandra, keyspaces include a `durable_writes` property. **Pedagogical configuration** example:

```sql
CREATE KEYSPACE shop_demo
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
}
AND durable_writes = true;
```

`dc1` is just an illustrative datacenter name; real execution requires actual DC names and topology. Where disabling `durable_writes` is supported, writes may bypass the commit log, **drastically changing post-crash recoverability**. Never disable it solely for lower latency on non-regenerable data.

### 10.2. `commitlog_sync`: Batch vs. Periodic

Two common modes:

- **`batch`:** waits for commit-log sync before replica write acknowledgment per engine mechanics, narrowing the crash-loss window at higher latency.
- **`periodic`:** syncs logs on a configured interval, allowing ACKs before that batch is `fsync`ed and leaving a **data-loss risk window** on OS/power crash.

Exact option names and units differ across Cassandra/ScyllaDB versions; check your live cluster config rather than copying snippets blindly.

### 10.3. Consistency Level Does Not Equal Disk Durability

CQL supports consistency levels such as `ONE`, `QUORUM`, `LOCAL_QUORUM`, and `ALL`, controlling how many replicas must respond per RF and topology. Choosing a level governs **how many replicas participate in ACK**, without changing each replica's `fsync` mode.

Example:

```text
RF = 3 replicas in one datacenter
CL = QUORUM -> requires majority replica responses per rules
commitlog_sync = periodic -> replicas may ACK before syncing log
```

Thus **`QUORUM` does not automatically mean "at least two copies `fsync`ed to disk."** Assessing durability requires checking **consistency level, commit-log sync mode, disk reliability, and repair health** together.

### 10.4. Hinted Handoff and Repair

When a replica is temporarily unreachable, hints or repair help converge state later. However:

- Hints are not complete backups.
- Hints have bounded retention/config limits and cannot replace anti-entropy repair.
- Certain losses require restoring from healthy peers or backups.
- If multiple replicas simultaneously lose writes ACKed prior to `fsync`, repair across peers cannot recreate data that exists nowhere.

Never treat "a three-node cluster" as sufficient by itself to prevent all write loss.

### 10.5. CQL Batches Are Not General ACID Transactions

Cassandra offers `BEGIN BATCH ... APPLY BATCH`, yet **a CQL batch is not a general relational ACID transaction** with arbitrary isolation and rollback across partitions/services. Batches have specific semantics, and wide multi-partition batches add heavy overhead.

Never pick batches hoping "everything survives any crash atomically." Define business invariants, partitions, and consistency levels explicitly, and use appropriate coordination across entities.

### 10.6. Tombstones, SSTables, and Recovery

After deletes or TTLs, tombstones must persist until compaction and GC safety rules allow purging. Purging tombstones too early when lagging replicas exist can resurrect old data.

**Crash recovery** and **compaction/GC** are distinct processes: log replay restores post-crash state; compaction optimizes file layout and prunes old versions/tombstones. Never claim crash recovery failed just because SSTables haven't shrunk yet.

## 11. DynamoDB: Managed Durability, Yet Applications Still Need RPO/DR

DynamoDB is a managed NoSQL service providing replication and regional persistence under its service contract. Users do not configure `fsync` directly as in self-hosted systems.

### 11.1. When `PutItem` Returns Success

A successful `PutItem` carries DynamoDB's regional durability guarantees. Apps do not manage WALs or AOF directly.

Still, **a successful ACK does not solve**:

- Client timeouts leaving commit status unknown.
- Duplicate writes caused by retries.
- Validly accepted and replicated buggy updates.
- Accidental deletion of many items.
- GSI queries lagging behind base-table updates due to eventual consistency.
- Cross-region replication lag in global tables.
- Rolling back an entire table to before a logical incident.

### 11.2. Strong vs. Eventual Reads Are Not Durability Modes

DynamoDB exposes read consistency choices on supported paths. Strongly consistent reads reduce stale reads within feature boundaries, while GSIs are eventually consistent.

However:

> Not seeing a newly written record in a GSI query is not proof the write vanished in a crash.

That reflects **index propagation lag**. Distinguish base-table write durability from index/replica visibility.

### 11.3. Global Tables and Cross-Region Replication

With global tables, data replicates across regions per service mechanics, with replication and conflict-resolution rules depending on version/mode. An ACK in one region **must not be misread** as instant visibility across all regions.

When planning RPO for region loss, measure replication lag, failover behavior, and conflict resolution. Never call multi-region replication "RPO = 0" for all failures.

### 11.4. Backups and Point-in-Time Recovery

DynamoDB offers backups and **Point-in-Time Recovery (PITR)** on supported configurations. When enabled, PITR restores a table to a chosen point within its retention window per current service specs.

This is a separate layer from replication:

- **Replication** keeps serving when nodes or components become unavailable.
- **Backups/PITR** restore historical state after logical bugs, accidental deletes, or milestone rollbacks.

Restoring an earlier timestamp drops valid later transactions unless you have replay and reconciliation procedures. PITR does not automatically replay post-restore changes for you.

### 11.5. Conditional Writes and Idempotency

Transaction creation can use a stable ID and a non-existence condition:

```text
PutItem:
  Key = PAYMENT#PAY-1001
  ConditionExpression = attribute_not_exists(pk)
```

This is **conceptual pseudocode**, not a full SDK call. If a client retries after a timeout, the condition prevents creating the item twice. For multi-item workflows, use appropriate transaction APIs, idempotency tokens, and business-level condition checks.

Never call something "exactly-once" just because transport retries are capped: **business effects need duplicate-prevention guards at the authoritative source**.

## 12. Elasticsearch/OpenSearch: Refresh, Translog, and Flush Are Three Different Things

In Elasticsearch/OpenSearch, search data lives in shards backed by Lucene segments and a transaction log (*translog*).

An indexing request can return ACK before the document shows up in `_search` results because search uses **near-real-time refresh**.

### 12.1. Three Easily Confused Milestones

| Milestone | Purpose | What does it NOT prove? |
|---|---|---|
| **Index request ACK** | Operation accepted per write policy | Does not prove search refreshed or all replicas persisted identically |
| **Refresh** | Makes recent changes searchable | Not a backup or durable commit replacing the translog |
| **Flush / Lucene commit** | Creates commit point / reduces translog replay | Does not replace replicas, backups, or DR |

### 12.2. Translog Durability Modes

Elasticsearch exposes settings such as:

```json
{
  "index": {
    "translog.durability": "request"
  }
}
```

This is an illustrative settings snippet, **not a complete HTTP request**. Under `request`, translog syncing aligns closely with request ACKs. Under `async`, syncing occurs periodically, leaving a crash data-loss window per engine contract.

Parameters like `index.translog.sync_interval` and exact replication/ack details vary by Elasticsearch/OpenSearch version. Verify effective settings and semantics before modifying production.

### 12.3. `refresh=wait_for` Does Not Mean `fsync`

Clients can send indexing requests with refresh options to wait until the document becomes searchable. That solves **visibility**, not translog `fsync` policy.

```text
Index ACK ------> durable per translog/replica policy
         \
          \----> refresh later --> _search finds document
```

In architectures with MongoDB/DynamoDB as source and Elasticsearch as read model, **source durability** and **search projection freshness** are two separate contracts. Losing a derived shard/index can be recovered by rebuilding from the source if pipelines and source data remain intact.

### 12.4. Shard Replicas and Waiting for Active Shards

Options such as `wait_for_active_shards` specify how many shard copies must be active before proceeding with a write. **Never treat a shard-availability option as proof every copy finished `fsync` and cannot lose data.** Evaluate replication, translog durability, shard-failure handling, actual replica counts, and backups.

## 13. Neo4j: Transaction Logs, Commits, and Graph Recovery

Neo4j uses transactions and transaction logs to protect committed graph changes. After a crash, recovery uses logs to restore the graph to a valid transactional state.

Example graph mutation:

```cypher
MATCH (o:Order {orderId: 'ORD-1001'})
CREATE (p:Payment {
  paymentId: 'PAY-1001',
  amountVnd: 520000,
  status: 'CONFIRMED'
})
CREATE (p)-[:FOR_ORDER]->(o);
```

**This is illustrative syntax only.** Running `CREATE` multiple times creates duplicate logical nodes/edges; production requires stable identifiers, unique constraints, business validation, and idempotent writes (`MERGE`/constraints).

### Graph Recovery Is More Than Recovering Nodes

When a transaction creates nodes and edges, recovery must uphold **transaction boundaries** so half-committed updates never remain. Yet that does not mean:

- A Neo4j transaction atomically commits alongside a Redis write or external payment gateway.
- Every cluster replica holds the exact same version at every instant.
- Disk/cluster loss needs no backups.

For Neo4j clusters, check **the exact version's write and replication rules** to see which writes survive failovers. Newer releases and topologies can change details.

### Backups and Transaction Log Restores

Backups, transaction logs, and point-in-time recovery (where supported by your deployment) require dedicated runbooks. Test graph restores alongside constraints, indexes, and external dependencies—seeing a `Payment` node survive is insufficient if its `FOR_ORDER` relationship and invariants broke.

## 14. RocksDB and Embedded Engines: WAL Still Depends on `sync` Write Options

RocksDB is an embedded key–value storage engine. It uses a WAL and memtables/SSTables, while **the embedding app or host system chooses write policies**.

Conceptual C++ snippet:

```cpp
rocksdb::WriteOptions options;
options.sync = true;
options.disableWAL = false;

rocksdb::Status result = db->Put(
    options,
    "payment:PAY-1001",
    "CONFIRMED"
);
```

This shows only write options, not a full C++ program. `sync=true` requests WAL synchronization per RocksDB semantics with corresponding latency cost. If `disableWAL=true`, writes may live only in the memtable until flush, raising crash-loss risk.

**Embedded engine limitation:** RocksDB does not automatically provide multi-node or multi-region replication. The surrounding system must build disk/node-loss recovery, failover, snapshots, and backups.

This clearly shows why **"uses LSM + WAL" is insufficient to describe durability** without knowing write options and system architecture.

## 15. Comparison Table of Modes and Recovery Mechanisms

| Technology | Key settings / mechanisms | Crash recovery relies mainly on | Risks with weaker settings |
|---|---|---|---|
| MongoDB | `writeConcern w`, `j`, replica set | Journal/recovery, replication, elections | Primary ACK before durable or sufficient replicas; rollbacks |
| Redis | RDB, AOF `appendfsync`, replicas | Snapshot/AOF replay or replicas | Losing writes after snapshot or unsynced AOF; replication lag |
| Cassandra | Commit log sync, `durable_writes`, CL, RF | Commit log replay, SSTables, and replicas/repair | Replica ACK before sync; multi-replica loss or unsynced logs |
| DynamoDB | Managed persistence, regional replication, PITR | Service infrastructure, backups/PITR when needed | Ambiguous timeouts, replicated logic bugs, global-table lag |
| Elasticsearch/OpenSearch | Translog `request/async`, refresh, flush, replicas | Translog recovery, Lucene segments, replicas | Unsynced translog; lost projection data if unrebuildable |
| Neo4j | Transaction log, commit/cluster policy | Transaction log recovery, replicas/backups | No cross-service protection; disk/cluster loss without backups |
| RocksDB | WAL, `WriteOptions.sync`, `disableWAL` | WAL replay, SSTables/checkpoints | Unflushed memtables; no replication unless built above it |

Do not read this table as ranking "which system is most durable." Each technology targets different problems with distinct deployment options, costs, and failure models. Prove durability via **contracts and testing of your real configuration**.

## 16. Uncertain ACK Outcomes: As Dangerous as Data Loss

A client submits order payment:

```text
T0 Client: POST /payments, idempotencyKey=pay-order-1001
T1 Server: writes payment and COMMITs successfully
T2 Server: prepares HTTP 200 response
T3 Connection drops before client receives response
T4 Client: times out, unknown whether committed
T5 Client: retries
```

If every retry creates a new `paymentId` and issues a new debit, **double payment** occurs even though the database lost zero bytes. Database durability **does not automatically guarantee an exactly-once business effect**.

### Idempotency by Business Key

Keep a stable key for the same logical request:

```json
{
  "idempotencyKey": "pay-order-1001",
  "orderId": "ORD-1001",
  "amountVnd": 520000
}
```

At the authoritative source, enforce a unique constraint or conditional insert on that key. On repeated requests:

- If no record exists: process once per business protocol.
- If a matching success exists: return the stored outcome.
- If the same key arrives with a different payload: return conflict; never overwrite with new values.
- If state is in-flight/unknown: run verification or safe continuation.

MongoDB example:

```javascript
db.payment_requests.createIndex(
  { tenantId: 1, idempotencyKey: 1 },
  { unique: true }
);
```

The index prevents **two documents sharing the same key pair**; it does not prevent an external payment processor from seeing two debits if the app calls it before recording intent. With external systems, design idempotency on both sides or orchestrated workflows.

### Retries Are Not Rollbacks

A write concern timeout, unknown transaction commit outcome, or dropped connection **must never be interpreted simply as total failure**. Blind retries duplicate writes; rejecting all retries drops uncommitted work. Verify state at the source, keep request IDs stable, and pick retry policies per error type.

## 17. Writing Across Systems: Durable Source Does Not Mean Updated Projections

Suppose:

```text
Payment source: MongoDB
Search index: Elasticsearch
Cache: Redis
Event broker: message queue
```

A dual-write sequence:

```text
1. Commit payment to MongoDB            OK
2. Publish message to search projector ERROR
3. API process crashes
```

MongoDB is durable, yet search and cache **do not reflect** the transaction. Source data was not lost—**sync intent was lost** without a replay mechanism.

### Transactional Outbox

A common pattern:

```text
               Same source transaction
              +-------------------------+
API request ->| 1. Write payment        |
              | 2. Write outbox event   |
              +-------------------------+
                           |
                           v
                       COMMIT
                           |
                           v
                     Outbox relay
                           |
                        Broker
                       /      \
                      v        v
                Search index   Cache invalidation
```

When payment and outbox records commit **atomically inside a single datastore-supported transaction**, post-crash relays pick up unpublished events and resume delivery. Consumers need idempotency/versioning to handle duplicates and out-of-order delivery.

**Boundary:** an outbox does not create a single ACID transaction across MongoDB, broker, Redis, and Elasticsearch. It **recovers update intent** so projections eventually converge when relays and consumers run properly.

### Worker Crash Recovery

If the relay publishes an event and crashes before marking the outbox "sent," the event replays. You need:

- Stable event IDs.
- Idempotent consumers.
- Offset/checkpoint tracking.
- Backoff retries and dead-letter queues.
- Reconciliation between read models and source.

A system with durable individual databases lacking these guards still produces **persistent cross-system inconsistency**.

## 18. Recovering Proper State Is More Than "Restarting the Process"

For a single database with a WAL/transaction log, recovery may run automatically on process restart. In distributed systems, operational recovery spans the cluster and application:

```text
Incident detected
        |
        v
Classify: process? OS? disk? node? region? corruption?
        |
        v
Contain blast radius; preserve remaining logs and data
        |
        v
Choose recovery path:
  +-----+---------+------------------+
  |               |                  |
Restart/replay   Replica failover   Backup/PITR restore
  |               |                  |
  +---------------+------------------+
                  |
                  v
         Verify source data
                  |
                  v
     Recover events/projections
                  |
                  v
    Reconcile invariants and reopen traffic
```

### 18.1. Step 1 — Confirm Fault Scope

Gather:

- Did clients see errors or timeouts?
- Which writes did the database ACK prior to the crash?
- Did only the process die, or was storage lost?
- Which replicas survive, and has election stabilized?
- Do logs/journals show checksum or corruption errors?
- Were any configs or deployments changed right before the incident?

Never hastily delete WAL/commit log files "just to get the database booting." They may hold the only copy of un-snapshotted writes.

### 18.2. Step 2 — Preserve Remaining Data

When suspecting corruption or partial replica loss, avoid actions that overwrite evidence. Depending on the system, pause writes, isolate nodes, or snapshot current state for forensics.

**Never force an arbitrary stale replica to become leader** without understanding election/quorum rules: doing so can wipe committed writes held on other replicas.

### 18.3. Step 3 — Pick the Right Recovery Source

- **Restart/log replay:** when storage is intact and journals/logs are valid.
- **Replica failover:** when one node dies while surviving replicas satisfy the contract.
- **Backup/PITR restore:** when multiple copies fail, data is corrupted/deleted, or rolling back before a logic bug.
- **Rebuild projections:** when derived search/cache/indexes are lost while the source of truth remains intact.

The hardest call is identifying **the authoritative state**: the newest clock-time copy is not necessarily the protocol-committed state.

### 18.4. Step 4 — Post-Recovery Reconciliation

Verify within business scope:

- Do all definitively ACKed pre-crash writes exist?
- How are timed-out / unknown requests classified?
- Did retries create duplicate payments or orders?
- Are source versions/sequences consistent?
- Have outbox/CDC streams caught up?
- Do search indexes, caches, and aggregates still hold stale entries?
- Are any orphan records or financial invariants broken?

Recovery reaching "database port open" does not mean the app is safe to accept all writes again.

### 18.5. Step 5 — Document Outcomes

Record outage duration, latest recovered data point, questionable records, root cause, and follow-up risk reductions. Never claim **RPO=0** without proving every write within guaranteed scope survived.

## 19. RPO and RTO: Turning "Durability" into Operational Requirements

Two standard disaster-recovery targets:

- **RPO (Recovery Point Objective):** maximum acceptable time/data loss **tolerated by the organization**.
- **RTO (Recovery Time Objective):** target maximum duration to restore service after an outage.

Illustrative example:

```text
Recovered data point:   10:00
Disaster struck:        10:05
Service restored:       10:30

Observed data gap:      5 minutes
Observed recovery time: 25 minutes
```

Here **actual data loss** was 5 minutes and **actual recovery duration** was 25 minutes under this measurement. **Target RPO/RTO** must be defined upfront—never reverse-engineered from an incident and labeled an objective.

### RPO=0 Is Harder Than It Sounds

To target zero loss of acknowledged writes:

1. Define **which writes count as acknowledged** (which ACK, write concern, and replication level).
2. Define **which failures are in scope** (single node, single AZ, or whole region).
3. Ensure durable persistence across the matching failure domains before ACK.
4. Handle ambiguity on client timeouts.
5. Routinely test failovers/recoveries and verify ACKed writes survive.

RPO=0 for single-node failure **does not become RPO=0 for whole-region loss** if cross-region replication is asynchronous.

### Example Business Grouping

| Data class | Suggested baseline before picking tech | Reason |
|---|---|---|
| Regenerable product page cache | Can lose cache and rebuild | Authoritative source lives elsewhere |
| Recent view-count stats | Can accept minor lag/loss per product decision | Not financial transactions |
| Confirmed orders | Preserve ACKed writes under defined failure scope | Affects money and fulfillment |
| Payment idempotency ledger | Durability matching payment transactions | Losing ledger risks double charging |
| Mandatory audit logs | Explicit retention, backups, and recovery | Evidence and traceability required |
| Search projections | Rebuild from trusted source | Derived data |

These are **design directions**, not universal SLAs for all apps.

## 20. Replication Is Not Backup; Backup Is Not Failover

Different mechanisms defend against different failures:

| Mechanism | Protects well against | Limits |
|---|---|---|
| Same-cluster replicas | Single/few node failures, availability | Accidental deletes/corruption replicate; no historical rollback |
| Cross-AZ replicas | Single-AZ outage per topology | Does not survive whole-region outage |
| Cross-region replication | Region loss depending on lag and failover | Can be asynchronous with conflicts |
| Periodic snapshots | Restoring a historical state | Loses changes after snapshot |
| Backups + logs/PITR | Recovering to any point within retained window | Depends on retention, log chain, and restore procedures |
| Offline/immutable backups | Accidental deletion or shared-account compromise | RTO can be long; still must test restores |

### Backup Restores Must Check Dependent Copies

For instance, MongoDB restores to 10:00 while Redis cache and Elasticsearch still reflect 10:05. Reading across multiple stores can display a state **that never existed simultaneously**.

After a restore:

- Establish the authoritative source at the restore milestone.
- Invalidate/rebuild caches and read models as needed.
- Replay eligible events or issue controlled compensating adjustments.
- Never re-trigger financial transactions already settled externally.
- Reconcile payment providers, inventory, orders, and event logs.

**Restoring data is the start of business recovery, not the finish line.**

### Backup Existence Does Not Equal Recoverability

An untested backup file can lack permissions, metadata, encryption keys, log segments, or compatible software versions. Recovery drills must test **reading data, rebuilding indexes/constraints, running app checks, and measuring RTO**.

## 21. Crash Test Scenarios: What to Measure and How to Verify

To validate durability contracts, test in **isolated, synthetic-data, disposable environments**. Never use real customer data or inject power/kill faults in production.

### 21.1. Testing Process Crashes

High-level flow:

1. Generate a stream of writes with **unique, ordered IDs**.
2. Log ACK timestamps and IDs outside the database.
3. Abruptly kill the database process in the testbed.
4. Restart using the engine's standard runbook.
5. Query back every ACKed ID.
6. Record missing, duplicate, or inconsistent IDs.

**Test limitation:** process crashes do not simulate losing the OS page cache, drive failure, or total node loss. Surviving this test does not prove `fsync` protects against power loss.

### 21.2. Testing OS / Power Loss

Run only on properly prepared lab infrastructure using safe fault-injection tooling. Never recommend pulling power on live user-serving hosts.

Goal: measure the **ACKed-but-unsynced window** per persistence mode and compare against RPO assumptions.

### 21.3. Testing Node Loss and Failover

In a test replica set/cluster:

- Write at the target ACK level.
- Cut primary connectivity before secondaries catch up at varying points.
- Observe leader election/failover and rollbacks where applicable.
- Check which `w:1` vs. `majority` ACKed IDs survive.
- Record recovery duration and replica consistency.

Never drop nodes, shrink quorums, or remove replicas in production just to see what happens.

### 21.4. Testing Timeout After Commit

A critical business test:

```text
Client sends payment request with idempotencyKey=K1
Server commits successfully, response drops
Client retries with same K1

Expected:
  One single logical payment
  No second debit
  Response or query status returns prior outcome
```

If retrying creates a second record or side effect, the system has a bug even when WAL and replicas work flawlessly.

### 21.5. Testing Backup Restores

Take a backup, load it into an isolated recovery environment, restore, and check data versions and core invariants. With PITR, practice restoring right before and after a simulated accidental delete and verify how valid post-restore changes are handled.

## 22. Reading Operational Metrics to Spot Durability Risks

API latency alone is insufficient. Monitor signals across persistence and recovery layers:

| Metric group | Signals to watch | Possible issue indicated |
|---|---|---|
| **Write ACK** | p95/p99 write latency, write concern errors, timeouts | Missed SLAs or ambiguous write outcomes |
| **Journal/WAL** | `fsync` latency, sync failures, backlog/unsynced bytes | Unsynced durability window or I/O saturation |
| **Replication** | Replica lag, quorum health, failover/rollback events | Stale replicas, weak-write rollback risk |
| **Storage** | Disk I/O, drive health, checksum/corruption errors, full disks | Unable to persist or reboot cleanly |
| **Redis** | `INFO persistence`, AOF/RDB status, replication lag | Failed snapshots/logs or rewrite backlogs |
| **MongoDB** | Write concern failures, replSet status, journal and op metrics | Majority or journaling falling short |
| **Cassandra** | Commit log, pending compaction, dropped mutations, replica status | Congested write/recovery path |
| **DynamoDB** | Write errors/throttling, global-table lag, backup/PITR status | Retry pressure or DR gaps |
| **Elasticsearch** | Translog status, shard failures, refresh/indexing lag | Divergence between search visibility and durability |
| **Backups** | Backup age, last restore drill age, PITR coverage | Unmet RPO/RTO readiness |
| **Application** | Idempotency conflicts, outbox backlog, consumer lag | Cross-system drift despite intact source |

Exact metric names/endpoints depend on version and provider. **Never build alerts solely from seeing a metric name:** verify what it measures, whether restarts reset it, and whether it is per-node, per-shard, or cluster-wide.

### Measuring "ACKed Yet Lost" Independently

During crash tests, record an independent external ledger:

```text
writeId, requestId, ackedAt, ackMode, server/cluster, result
```

After recovery, diff ACKed IDs against IDs surviving in the source. If the ledger lives inside **the very database being crash-tested**, it can be lost too and skew results.

Keep sensitive payment info and secrets out of test logs; use synthetic IDs in isolated environments.

## 23. Trade-Offs When Increasing Durability

### More Frequent `fsync`

Pros: shrinks the window of ACKed-but-unsynced writes within storage contracts.

Costs: higher write latency and I/O; shaped by group commit and device speed.

### More Replicas / Larger Quorums

Pros: better survival across node outages, failovers, and availability topologies.

Costs: network bandwidth, ACK latency, infrastructure cost, and write unavailability if quorum is lost.

### Cross-Region Replication

Pros: reduces single-region dependency.

Costs: network RTT, replication lag, and conflicts; forces trade-offs between latency/availability and RPO.

### More Frequent Snapshots / PITR

Pros: stronger recovery from accidental deletes and logical corruption.

Costs: storage, data transfer, restore complexity, and backup encryption/retention governance.

### High Durability of Wrong Business Data

If an application writes wrong prices or duplicate payments, the system **durably protects those exact mistakes**. Durability preserves committed mutations—it **does not prove those mutations are valid**. Pair it with validation, transactions, idempotency, audits, reconciliation, and backups.

## 24. Common Misconceptions

| Misconception | Reality to remember |
|---|---|
| "Database returned HTTP 200 so it `fsync`ed" | ACK depends on write concern / persistence mode |
| "Process restart kept data so power loss is safe" | OS page cache can survive process death alone |
| "Having a WAL means no write can ever be lost" | Check whether WAL synced, disk survived, and logs are intact |
| "Three replicas guarantee durable data" | Check which replicas ACKed, sync mode, and failover rules |
| "Write concern `w:1,j:true` survives any failover" | Primary journal may keep it while un-replicated writes roll back |
| "Majority means every replica already updated" | Not every replica; lagging secondary reads can be stale |
| "Redis `WAIT` creates durable replica transactions" | Waiting for replica ACK does not equal `fsync`/quorum durability |
| "Redis AOF `everysec` loses at most 1 second in all failures" | Not an absolute SLA under all I/O and failure conditions |
| "Cassandra `CL=QUORUM` means `fsync` on quorum" | Consistency level and commit-log sync are separate axes |
| "DynamoDB replicates so backups aren't needed" | Accidental deletes and logic bugs replicate too |
| "Search doesn't show document so write was lost" | Refresh or indexing pipeline may simply lag |
| "Elasticsearch refresh equals durable disk flush" | Visibility and durability are separate mechanisms |
| "Neo4j `PROFILE` only explains the plan without writing" | `PROFILE` executes the query; write statements mutate data |
| "MongoDB transaction commits Redis atomically too" | Transactions cover only supported datastore scope |
| "Retrying after timeout is always safe" | Commit may have succeeded; idempotency is required |
| "Replicas are backups" | Replicas propagate deletions and corruption |
| "Having backups means RTO is short" | Only restore drills reveal real recovery times |
| "Data survived recovery so business state is all right" | Must still verify cross-system state, event order, and invariants |

## 25. Hands-On Exercises

### Exercise 1 — Distinguishing Crash Types

A system uses a WAL yet ACKs before `fsync`. Compare write survival when:

1. Only the database process is killed while the OS keeps running.
2. The OS kernel crashes, wiping the page cache.
3. The node's disk dies completely.
4. The primary is isolated and the cluster elects a new leader.

Why does passing test (1) not justify guarantees for (2)–(4)?

### Exercise 2 — MongoDB Write Concern

A MongoDB replica set has three data-bearing members. The client uses `w:1,j:true`. The primary journals and ACKs before secondaries receive the write, then the primary loses its disk.

Is the write guaranteed to remain in the cluster after failover? If changed to `w:"majority",j:true`, what improves and what failure modes still carry risk?

### Exercise 3 — Redis Snapshots and AOF

Latest Redis RDB snapshot ran at 10:00. Many sessions are written between 10:00 and 10:05, then power fails. Compare:

- RDB only.
- AOF with `appendfsync everysec`.
- AOF with `appendfsync always`.

Describe trends in RPO and performance overhead, and explain why you cannot promise an absolute fixed loss cap from mode names alone.

### Exercise 4 — Cassandra Consistency and Commit Log

RF=3, writes at `QUORUM`, replicas configured with `commitlog_sync: periodic`. Can you conclude two replicas `fsync`ed to disk when ACK returns? What happens if both acknowledging replicas lose power before the sync tick?

### Exercise 5 — DynamoDB Timeouts

A client calls `PutItem` with a payment key and hits a timeout. It then retries with a brand-new ID, creating two orders. Design an idempotency key and conditional write to fix this. Why is this not "DynamoDB lost data"?

### Exercise 6 — Elasticsearch Refresh

A document indexed successfully yet `_search` does not show it yet. Distinguish:

- Write ACK.
- Translog durability.
- Refresh.
- Flush.

If `GET` by ID returns the document while `_search` misses it, why should you not conclude data was lost?

### Exercise 7 — Computing RPO/RTO from an Incident

Latest restorable backup is at 14:00, region fails at 14:08, and service resumes at 14:40. Compute **actual point-in-time data loss** and **actual recovery duration**. Then explain why those observations do not automatically become your target RPO/RTO, and what is needed to lower data loss.

### Exercise 8 — Crash Testing with an Independent Ledger

Design a test writing 10,000 records with unique IDs, logging ACKs externally, killing the process in an isolated environment, and restarting. Describe how to detect missing ACKed records. What does this test still fail to prove about power loss and disk failure?

### Exercise 9 — Outbox After Crash

Payment and outbox event commit in one transaction. The relay publishes the event yet crashes before marking it sent. The event replays.

Why is this expected behavior? What properties must consumers have to avoid creating two payment records or double-counting revenue?

### Exercise 10 — Recovering from Accidental Deletion

An accidental delete propagated across the primary and all replicas. The cluster is healthy and no node crashed. Why can't replication fix this? Outline a recovery plan using backups/PITR without overwriting valid transactions created after the restore point.

### Exercise 11 — Choosing Policies by Business Tier

For four data classes—product cache, shopping cart, payment ledger, and mandatory audit log—propose:

- Tolerated faults (process/node/region).
- Target RPO/RTO.
- ACK/persistence/replication levels to evaluate.
- Backup and restore-drill strategy.
- Post-recovery reconciliation plan.

There is no single "best" database; the focus is **writing a risk-driven durability contract**.

## 26. Process for Choosing Durability Modes for a New NoSQL System

A systematic decision workflow:

**Step 1 — Inventory data classes.** Separate authoritative data, caches, search projections, event logs, ledgers, and historical snapshots.

**Step 2 — Define the failure model.** Must it survive process crashes only, or host power loss, disk loss, single AZ loss, whole region loss, and operator mistakes?

**Step 3 — Define ACK semantics.** Which commands can succeed before `fsync`/replication, and which must wait for multiple copies or durable commits?

**Step 4 — Define recovery targets.** Set RPO, RTO, retention, and restore permissions; align backups and DR.

**Step 5 — Pick DBMS mechanisms.** E.g., MongoDB `w/j`, Redis RDB/AOF, Cassandra commit-log sync/CL/RF, DynamoDB PITR/replication, Elasticsearch translog/replicas, Neo4j transaction logs/clusters.

**Step 6 — Design idempotency and event recovery.** Prevent response timeouts from becoming duplicate transactions; protect outboxes, consumers, and read models.

**Step 7 — Test the right failure classes.** Process crashes differ from power loss; node loss differs from region loss; log ACKs independently.

**Step 8 — Measure performance and cost.** Write p95/p99 latency, `fsync` time, replication lag, throughput, backup/restore duration, and stability under load.

**Step 9 — Write operational runbooks.** Who declares the authoritative leader? When do we restore? Which invariants must pass before reopening traffic?

**Step 10 — Drill regularly.** Configurations and data volumes evolve, so last year's passing drill does not guarantee today's setup.

## 27. Conclusion

**Crash recovery** and **NoSQL durability** must be understood boundary by boundary, never boiled down to "the database has logs and replicas."

- **ACK** reflects server confirmation under a policy; verify whether that policy requires memory, journal, `fsync`, or replication.
- **WAL/commit logs, snapshots, and checkpoints** drive process/OS crash recovery, yet protect only writes that reached the corresponding storage layer.
- **Replication and quorums** reduce node-loss risk and support failovers, yet do not mean every replica synced durably or replace backups.
- **Redis RDB/AOF, MongoDB `w/j`, Cassandra commitlog/CL, DynamoDB managed durability, Elasticsearch translog, Neo4j transaction logs, and RocksDB write options** all draw ACK boundaries differently.
- **Backups/PITR and restore drills** handle multi-replica loss, logic bugs, accidental deletes, or region loss within RPO/RTO targets.
- **Idempotency, transactions/outboxes, and reconciliation** preserve correctness when commit outcomes are uncertain or dependent systems lag.

Always answer three questions before choosing a durability mode: **"Which crash classes will an ACKed write survive?", "If a write commits yet the client misses the ACK, how do we retry safely?", and "If the primary store vanishes completely, where do we restore from, how much data can be lost, and how long until we are back online?"**

Only when those answers are backed by verified configuration, explicit RPO/RTO targets, and real recovery drills does **durability** become a measurable operational commitment rather than a vague wish.
