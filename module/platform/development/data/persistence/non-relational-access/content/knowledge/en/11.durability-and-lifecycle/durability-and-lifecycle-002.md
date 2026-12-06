# Write Logs, Snapshots, and Recovery Mechanisms at a Conceptual Level

## 1. Why Understand the Path of a Write?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications read and write across NoSQL systems: **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column), and **Neo4j** (graph). Drivers can report operation success very quickly, yet data must subsequently survive various incidents: abrupt process termination, power loss, disk failure, administrator mistakes, accidental data deletion, or loss of an entire deployment region.

**Durability** is the ability of data accepted under a given write contract to survive the class of failures covered by that contract. Do not naively assume "the driver returned success so data cannot be lost under any circumstances." Guarantees depend on the engine, journal/flush configuration, replication mechanism, write acknowledgment level, hardware, and failure scope.

Consider an application recording an order event:

```text
POST /orders
  -> Java service
  -> MongoDB writes order
  -> Service returns HTTP 201
  -> A few milliseconds later: server crashes
```

To answer "does the order still exist?", you need to know **which stage the write reached**, under what policy it was acknowledged, and what recovery copies exist. The answer cannot be deduced solely from HTTP 201.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Explain the differences between **write-ahead log/journal**, **checkpoint**, **snapshot**, **backup**, **replication**, and **restore/recovery**.
2. Describe typical write and recovery flows of MongoDB, Redis, Cassandra, and Neo4j without conflating their internal mechanisms.
3. Analyze **RPO** (acceptable data loss) and **RTO** (target recovery time) for a Java service.
4. Select write, backup, and recovery-testing policies based on the business value of data.
5. Recognize pitfalls: replication is not backup, a snapshot is not automatically a consistent cross-store copy, logs are not infinite, and a timeout does not prove a write failed.

## 2. Concepts That Must Not Be Equated

| Mechanism | Primary role | What it does **not** guarantee by itself |
|---|---|---|
| **Write-ahead log (WAL)/journal** | Records changes early enough to recover state after a crash per engine design | Surviving total loss of the device holding the log; keeping infinite history |
| **Checkpoint** | Establishes a consistent state milestone per engine design, reducing how much log must be replayed on startup | An independent backup portable to other infrastructure |
| **Snapshot** | Captures data state at a point in time or logical milestone | Cross-store consistency or application correctness if files are copied arbitrarily |
| **Backup** | An independent copy usable for restoration when primary data is lost, corrupted, or accidentally deleted | Successful recovery if restore has never been tested |
| **Replication** | Maintains copies for availability and certain durability/read guarantees | Protection against accidental deletion: deletes can propagate to all replicas |
| **Restore** | Returns saved data to a usable state | Avoiding loss of data written after the backup timestamp |
| **Point-in-time recovery (PITR)** | Recovers to a valid point in time using a backup plus the required log chain | Availability on every product or needing only an isolated snapshot |

These names are often used interchangeably. Distinguish **engine-internal snapshots** from **operationally managed, restorable backups**. For example, an engine may checkpoint periodically for fast restarts, yet the business still needs backups to protect against disk failure or accidental deletion.

### 2.1. How a Write-Ahead Log Works Conceptually

A common storage-engine design writes **change information** to a sufficiently durable log before treating main data-page updates as complete under its contract:

```mermaid
flowchart LR
    A[Java driver sends write] --> B[Engine validates conditions]
    B --> C[Append change to journal / log]
    C --> D[Flush/sync per store policy]
    D --> E[ACK per store configuration]
    B --> F[Update in-memory state]
    F --> G[Data pages / storage structures]
    G --> H[Checkpoint or flush]
    C -. startup after crash .-> I[Replay required log portion]
    H -. baseline .-> I
```

This is a **conceptual diagram**, not the exact order of every operation across every datastore. Some systems write the log before updating memory, while others apply different concurrency/optimization mechanisms. Some stores also have multiple log layers: e.g., a journal for the storage engine and a replication log for replicas.

Key point: **writing to memory, writing to the OS buffer, syncing to the device, and being acknowledged by other replicas are distinct milestones**. Each store defines when it returns an ACK and its post-crash behavior according to its configuration.

### 2.2. Journal vs. Replication Log

A storage journal/WAL primarily serves recovery of **a single storage copy** after a crash. A replication log or change stream may serve **propagating, applying, and ordering operations across replicas**. The two logs may be related, yet do not share the same purpose or retention window.

For example, MongoDB has the **WiredTiger journal** for storage recovery and the **oplog** for replication. Cassandra has the **commit log** for recovering writes in memtables. Redis has **AOF** to maintain recoverability from write operations. Neo4j has the **transaction log** for transaction recovery and related operational mechanisms. Do not look at a read of one log type and conclude it replaces all backups.

## 3. Timeline: Crash, Checkpoint, and Recovery

Suppose after a checkpoint at time T0, the system receives three changes:

```text
T0   Checkpoint C0: balance = 100
T1   Journal writes transaction G1: -10
T2   Journal writes transaction G2: +5
T3   Main data pages contain partial changes
T4   Process crash
T5   Restart: open checkpoint and replay required valid logs
T6   Recovered state after engine completes recovery
```

In a WAL-capable engine, valid logs after the checkpoint can bring data to a state matching transactions the engine considers committed/durable. However, **never assume every operation at T1 and T2 is guaranteed to recover**: you must consider whether the log was synced, whether the transaction committed, and the failure type. A corrupted log file or total loss of the log volume differs from merely killing the process.

### 3.1. What Does a Checkpoint Provide?

A checkpoint bounds the amount of log that must be inspected, controls the size of unpersisted state not yet flushed to data files, and helps restart times. It is usually **part of the storage lifecycle**, not equivalent to the engine creating a backup on independent infrastructure.

Depending on the engine, checkpoints may run periodically, at data thresholds, or via an explicit command. In multi-node systems, each node maintains its own checkpoints and logs; they do not automatically create a **logically simultaneous** snapshot across the entire cluster.

### 3.2. A Good Snapshot Must Answer Four Questions

1. **What is captured?** Data files, logical documents, table SSTables, transaction state, or ID/read-model sets?
2. **At what point is it taken?** From an application-consistent state, a storage snapshot, or an engine checkpoint?
3. **Which logs accompany it?** For PITR, are there complete log chains and metadata to recover past the snapshot?
4. **Where is the copy stored?** On the same disk/zone as primary data or stored independently, with verified integrity and access controls?

For example, copying raw data files of a running database without following a supported backup procedure can produce an **inconsistent** file set. Copying only a few journal files or copying a snapshot without required schemas/metadata can also cause restore to fail.

## 4. Defining Durability Using RPO and RTO

Two metrics turn "don't lose data" into evaluable criteria:

- **Recovery Point Objective (RPO):** the maximum acceptable amount of recent data lost prior to an incident, usually expressed in time.
- **Recovery Time Objective (RTO):** the target duration to restore appropriate service availability after an incident.

For example, if the latest backup is at 10:00 and an incident occurs at 10:12, having only the 10:00 backup risks losing about 12 minutes of changes (absent logs, replicas, or other copies allowing later recovery). A target RPO of 5 minutes **is not met** solely by running backups every 15 minutes.

| Data group | Illustrative RPO | Illustrative RTO | Design implications |
|---|---|---|---|
| Rebuildable Redis cache | Entire cache can be lost | A few minutes | Accept warmup and cache misses; no need to restore all keys |
| Telemetry events | 5 minutes | 1 hour | Design replication/backup/log archiving aligned with event source replayability |
| Product catalog | 1 minute | 30 minutes | Tested backups and restore procedures; bound unpersisted changes |
| Confirmed orders | Near 0 under specific requirements | A few to tens of minutes | Choose datastore, write acknowledgment, topology, and DR meeting the commitment |

The numbers in the table **only illustrate how to frame requirements**, not default SLAs for each store type. "RPO equal to 0" for all disasters is a very strong requirement that carries trade-offs in latency, availability, cost, and topology. You must define **the failure class under consideration** (a process, a node, an AZ, a full region, or accidental deletion) and verify against it.

### 4.1. Why RPO and RTO Must Be Measured via Real Restores

You can have hourly backups, yet restore may take a full day due to data volume, slow network, index rebuilds, or lack of deployment automation. In that case **RPO may be met while RTO still fails**. Conversely, failing over to a replica can resume service rapidly yet fail to protect against an accidental delete already replicated to other nodes.

RTO should include incident detection time, decision time, infrastructure provisioning, restore, data verification, client reconfiguration, and returning traffic—not merely timing the extraction of a backup archive.

## 5. Classifying Incidents to Select Recovery Mechanisms

| Incident | Typically useful mechanisms | Notes |
|---|---|---|
| Process killed while disk remains intact | Journal/commit-log replay, checkpoint | Still depends on ACK and durability policy |
| Single node loses its disk | Other replicas, node rebuild, or backup | Replicas do not eliminate the need for independent backups |
| Loss of an entire node group or region | Backup in another fault domain, DR replication | Requires topology recovery scripts and data verification |
| Accidental delete that was replicated | Backup/PITR prior to the delete timestamp | Standard failover does not undo a delete command |
| Write ACKed but client timed out | Read back outcome or idempotency mechanism | Do not infer the write definitely did not happen |
| Log full, corrupted, or on a lost device | Separate backup and recovery mechanism | A journal cannot save data if all log copies are lost |
| Backup corrupted or unreadable | Alternative backup and restore drills | Having a backup file does not equal recoverability |
| Data expired via TTL per policy | Not a storage failure | Restoring an old backup can resurrect data meant to expire |

**Rule:** Choose mechanisms by **objective and fault model**, not by product name. One datastore type may be used for low-durability caching or for strictly recoverable data; the business role determines operational configuration.

## 6. MongoDB: WiredTiger Journal, Checkpoints, and Oplog

MongoDB typically uses **WiredTiger** as its storage engine. With WiredTiger, the **journal** supports crash recovery; **checkpoints** mark a data state the engine can use as a recovery starting point. In a replica set, the **oplog** records a sequence of replication operations so secondaries catch up to the primary and supports certain backup/recovery mechanisms.

```mermaid
flowchart TB
    A[Java MongoDB driver] --> B[MongoDB primary]
    B --> C[WiredTiger cache + journal]
    C --> D[Checkpoint / data files]
    B --> E[Replication oplog]
    E --> F[Secondary replica]
    C -. crash recovery .-> G[Recover journal from checkpoint]
    D -. baseline .-> G
```

**Journal and oplog do not replace each other.** The journal belongs to storage durability, while the oplog describes operation ordering for replication. The oplog has a finite retention window; when a secondary falls behind beyond that window, resyncing via an appropriate procedure may be needed. Do not treat the oplog as an infinite backup allowing rollback to any arbitrary point in time.

### 6.1. Under Which Policy Is a Write ACKed?

MongoDB allows configuring **write concern**, such as:

- `w: 1`: requests ACK from the primary per write concern semantics. The write is not necessarily acknowledged by secondaries yet.
- `w: "majority"`: requests acknowledgment from a majority of voting members per write concern semantics; post-failover guarantees differ from `w:1`.
- `j: true`: requests acknowledgment behavior tied to the journal per deployment capabilities and configuration.
- `wtimeout`: limits wait time for the requested write concern; a timeout **does not prove the write definitely failed**.

Do not write an absolute rule claiming `w:majority` always equals simultaneous fsync across every deployment. Behavior tied to journaling, replication config, and how majority write concern is implemented depends on version and system. When an application needs very high durability, specify **the exact write concern, journaling, and fault model** alongside documentation for the running version.

Java driver example configuring write concern for a business-critical operation:

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

MongoCollection<Document> durableOrders =
    database.getCollection("orders").withWriteConcern(
        WriteConcern.MAJORITY
            .withJournal(true)
            .withWTimeout(5, TimeUnit.SECONDS)
    );

durableOrders.insertOne(
    new Document("_id", orderId)
        .append("status", "CREATED")
        .append("requestId", requestId)
);
```

This is a **MongoDB Sync Java Driver** example where `database`, `orderId`, and `requestId` come from the application. It does not automatically guarantee cross-store transactions, idempotency, or RPO equal to 0. On timeout, the client must inspect state by `requestId`/ID and follow a safe retry procedure. Design an appropriate unique constraint so one request cannot create two orders.

### 6.2. Crash Recovery Differs from Backup Restore

When a MongoDB process crashes while valid data/journal files remain on disk, MongoDB can recover WiredTiger state automatically via startup recovery. Operators should normally not edit journal files to "replay manually."

For **disk loss**, **accidental collection drops**, **data corruption**, or **loss of an entire replica set**, a different strategy is needed:

- Logical backups can use tools like `mongodump`/`mongorestore` when suited to scale and consistency requirements.
- Storage-level backups or managed services can create consistent snapshots combined with oplogs/change logs to support PITR, where tools and versions support it.
- A standard logical backup **is not automatically a transactionally consistent snapshot of ongoing writes across multiple collections**; verify specific snapshot capabilities and conditions.
- Restoration may require indexes, users/roles, schema validation, collection options, and auxiliary metadata; plans must specify backup scope explicitly.

For example: if a script accidentally drops a collection at 14:05 and all replicas receive the drop command, failing over to another primary will still show the collection missing. Returning to 14:04 requires **a backup from before the incident**, and reaching a point closer than the base backup requires a supported PITR mechanism and complete log chain.

### 6.3. A Replica Set Does Not Make Every Java Application Read the Same Data

Read preference, read concern, and sessions affect the data a client observes. A write ACKed under a chosen write concern does not mean every secondary immediately holds the same result; reading from a secondary may encounter replica lag. Likewise, do not merge **read-your-writes** guarantees with **disk-loss recovery** guarantees into a single concept.

Test all scenarios: ACKed writes, process crashes, primary failover, client retries after timeouts, and a delete replicated across replicas. They measure different properties.

## 7. Redis: RDB Snapshots, AOF, and the Cache Role

Redis generally keeps working state primarily in memory. Depending on deployment configuration, Redis can persist data across restarts via:

1. **RDB (Redis Database snapshot):** creates point-in-time images of the dataset.
2. **AOF (Append Only File):** records data-mutating operations in a format suitable for recovery.
3. Combining RDB and AOF, or **disabling persistence** when Redis acts purely as a rebuildable cache.

Both mechanisms serve different purposes, and the choice depends on the workload's RPO/RTO.

### 7.1. RDB: Discrete Snapshots

Suppose an RDB snapshot finishes at 10:00, Redis receives 200 additional keys from 10:00 to 10:04, and then the process crashes. If only the 10:00 snapshot is usable, updates between 10:00 and the crash may not be recovered.

RDB's advantage: snapshots are typically compact and convenient for backups or restarts in some workloads. Trade-off: **changes after the most recent snapshot risk being lost** if no AOF or other durable mechanism exists. Creating snapshots also incurs CPU, I/O, and memory costs and interacts with write load.

Rules such as `save 900 1` in Redis config express triggers based on elapsed seconds and number of changes; **do not interpret that as a guaranteed RPO of exactly 900 seconds**. Snapshot start and completion times, file write errors, load, config policies, and actual failures all affect outcomes.

### 7.2. AOF: Appending Write Commands and Policy-Driven Syncing

AOF stores information used to reconstruct the dataset on Redis startup. Common sync policies:

| AOF policy | Idea | Trade-offs |
|---|---|---|
| `appendfsync always` | Requests frequent sync per write operation | Higher I/O and latency overhead; requires real-world testing |
| `appendfsync everysec` | Syncs periodically roughly once per second | Can lose a recent window of updates on crash or power loss |
| `appendfsync no` | Lets the operating system decide when to flush | Less control over the unsynced data window |

Do not promise "`everysec` definitely loses at most one second" for every fault model. Durability also depends on the filesystem, hardware, sync timing, background rewrites, I/O errors, and deployment configuration.

AOF can be **rewritten** to produce a more compact representation of current state. In modern Redis versions, AOF may use multiple files and a manifest, with base and incremental AOF files. Consequently, **AOF must not be treated as a business event log for unlimited auditing or replay**: rewrites can discard intermediate operation history while preserving final state.

### 7.3. Redis Restart and Data Recovery

When valid persistence files exist, Redis loads data from the configured persistence source on startup. When both AOF and RDB are enabled, selecting the recovery source follows Redis version/AOF rules. Never copy or manually edit AOF/RDB files from a running process and call it a consistent backup.

Distinguish:

- **Restart on the same disk:** reload intact persistence files.
- **Node/disk loss:** use replicas or an independent backup; replication alone does not solve accidental deletion.
- **Redis as cache only:** can start empty and repopulate from MongoDB or an authoritative store, if cache stampedes and warmup time are acceptable.
- **Redis holding primary-value data:** requires much stricter backups, persistence, access controls, and restore testing than a pure cache.

### 7.4. TTL, Eviction, and Restored Data

Redis has two distinct mechanisms:

- **Expiration/TTL:** keys expire according to business policy.
- **Eviction:** keys are removed per policy when memory reaches thresholds, depending on config.

A key having existed in RDB/AOF does not mean it should be restored forever: expiration metadata must be respected. In particular, restoring from an older backup can cause the application to see stale or invalidated data; check restore rules and purge/rebuild procedures.

For example, sessions, one-time tokens, or authorization caches **must not be treated as valid simply because they appear in an old restore**. You may need to reference expiration timestamps, permission versions, and authoritative auth sources.

### 7.5. Redis Replication and Sentinel/Cluster

Redis replication copies data and supports availability. However, under standard asynchronous replication, a command acknowledged by the primary may not yet have reached replicas at the moment of failover. Similarly, Sentinel manages failover while Redis Cluster distributes keys across slots; neither turns a replica into **a backup against user error**.

Do not conflate these concepts:

```text
Availability = a replacement node exists to serve traffic.
Durability   = ACKed data survives under the defined fault model.
Backup       = an independent copy exists to recover from data loss, deletion, or corruption.
```

In a Java system, Redis remaining available after failover does not prove every update on the old primary exists on the new primary.

## 8. Cassandra: Commit Log, Memtable, SSTables, and Snapshots

Cassandra typically follows a **commit log + memtable** write path, then **flushes** in-memory data into immutable **SSTables**. Those SSTables undergo compaction under specific policies.

```mermaid
flowchart LR
    A[Java CQL Driver] --> B[Cassandra replica]
    B --> C[Commit log]
    B --> D[In-memory Memtable]
    D --> E[Flush]
    E --> F[SSTables on disk]
    F --> G[Compaction]
    C -. restart after crash .-> H[Replay required logs]
    F -. flushed data .-> H
```

The **commit log** protects unflushed changes when a node crashes according to Cassandra's sync policy. **SSTables** are on-disk data structures serving queries and compaction. A **Cassandra snapshot** typically relies on SSTable files and required metadata; snapshots differ from the commit log and do not automatically include every write still sitting in memtables unless the snapshot procedure ensures they are flushed/coordinated properly.

### 8.1. Write ACKs and Commit Log Sync

Cassandra configures commit log synchronization by mode and version, such as periodic/batch/group modes with varying trade-offs in latency and potential loss of unsynced data. Check:

- Under what policy is the commit log synced to disk?
- How many replicas must satisfy the requested **consistency level** before a write is acknowledged?
- Are replication factor, datacenters, and fault model aligned?
- When a timeout occurs, does the client know how many replicas applied the write, and are retries idempotent?

Choosing `QUORUM` or `LOCAL_QUORUM` controls the replica acknowledgment level but **does not replace** backups, snapshots, or guarantee that all replicas flushed data. On the other hand, a commit log on one node cannot rescue data if all replicas holding that update are lost.

### 8.2. Snapshots and Backups in Cassandra

Cassandra provides an operational snapshot mechanism (e.g., via `nodetool snapshot`, depending on version). A snapshot typically holds references to SSTables at the appropriate point—often via hard links on the same filesystem—along with required supporting files. Therefore:

- Local snapshots **are not automatically independent backups**: losing the disk holding SSTables and hard links can lose the snapshot too.
- Snapshot data along with required schemas/metadata must be shipped to independent storage using a supported procedure.
- When restoring a distributed cluster, consider token ranges, partitioning, topology, replication factor, tables/keyspaces, and SSTable restore/import tools.
- Never arbitrarily combine SSTable files from multiple nodes and treat them as a simultaneous cluster-wide snapshot.

Cassandra can also support **incremental backups** of newly flushed SSTables and commit-log archiving mechanisms in certain configurations. **PITR** is feasible only if the backup chain, logs, tools, recovery points, and product/version limits have been designed and verified; a standalone snapshot is not enough to "rewind to any second."

### 8.3. Compaction, Tombstones, and Deleted Data

Compaction reorganizes SSTables to maintain performance and data lifecycle. Cassandra uses **tombstones** for deletes and TTLs in many scenarios. Parameters related to tombstone retention duration, repair, and compaction affect the risk of **deleted data reappearing** if an old replica misses deletes for too long or a restore procedure is executed improperly.

For example, restoring a very old SSTable containing a deleted row does not mean it can be arbitrarily loaded back into a running cluster. You need a plan consistent with tombstones, retention windows, repairs, and the restore/refresh rules of the version in use.

**Do not change parameters such as `gc_grace_seconds` solely to save disk space** without evaluating replica downtime, repair cadence, and data resurrection risks. TTL/tombstones are not backup mechanisms or business history stores.

### 8.4. Recovery Speed at Large Data Volumes

Although Cassandra is designed for horizontal scaling, restoring a large cluster can consume significant time copying SSTables, loading data, rebuilding/streaming, and repairing/validating. Measure RTO on realistic data, including periods when a node has restored yet is not fully serving or faces heavy load.

Rebuilding one node from other replicas is a **repair/rebuild** procedure, different from restoring data accidentally deleted across the entire cluster. A valid replicated `DELETE` is not undone by adding a new node.

## 9. Neo4j: Transaction Log, Checkpoints, and Graph Backups

Neo4j stores **nodes, relationships, properties, and indexes** in graph data structures. Changes are managed within transaction boundaries. The **transaction log** supports transaction recovery and related operational features; **checkpoints** define baselines to reduce the log portion that must be applied on startup after a crash.

```mermaid
flowchart LR
    A[Java Neo4j Driver] --> B[Cypher transaction]
    B --> C[Transaction log]
    B --> D[Graph store and indexes]
    D --> E[Checkpoint]
    C -. crash recovery .-> F[Replay required logs]
    E -. baseline .-> F
```

Consider a transaction creating an `Order` node and a relationship to `Customer`. If the transaction commits successfully under Neo4j's contract, recovery must not merely restore a single node's property—it must return all modifications **within that graph transaction** to a valid state. However, a retried Java callback or a Neo4j transaction does not span commands sent to Redis or MongoDB.

### 9.1. Commits, Bookmarks, and Failover

In a cluster, Neo4j provides routing, replication/consensus, and read-your-writes mechanisms according to the version and deployment capabilities. **Bookmarks** used by the Neo4j driver help maintain causal ordering across sessions within supported bounds. A bookmark **is not a backup**, does not provide a copy of data, and does not create cross-datastore transactions.

Do not assume Neo4j provides identical guarantees for replication, checkpoints, or committed data across all versions and editions. Design around the specific deployment type in use and check driver handling of transaction retries and commit timeouts.

### 9.2. Backup and Restore Must Match Edition and Version

Neo4j provides backup/restore tools and specific recovery capabilities **depending on version, edition, and configuration**. Some environments perform online backups; others require offline mode or a corresponding managed service. When writing a runbook, confirm:

- Can data be captured while the database serves traffic, or must it be paused?
- Does the backup include the graph store, required transaction logs, indexes, metadata, and associated databases/schemas?
- Does the restore tool require stopping the database, allow overwriting the target database, or require updating cluster configuration?
- When is PITR possible, and how long must transaction log sets be retained?
- After recovery, do constraints, users/roles, applications, and projections outside Neo4j still align?

**Do not randomly copy files from a running Neo4j instance** and call it a valid backup. A graph with multiple node/relationship/index structures must be captured using consistent tools or procedures provided by the engine or service.

### 9.3. Recovering Graph Logic and Derived Data

If Neo4j is the **authoritative source** for follow relationships, graph backups are critical. If Neo4j is only a **read model** built from events in another datastore, consider rebuilding the graph from source events/snapshots rather than restoring the whole graph. In that case, RTO includes replay time, index rebuilds, and verifying node/relationship counts.

In particular, verify that event replay is **idempotent**: running the same `FOLLOW` event twice must not create two unintended relationships. Use constraints, business keys, or properly scoped `MERGE` logic while also handling out-of-order events and managed transaction callback retry behavior.

## 10. Comparison Table Across Four Stores: Logs, Snapshots, Replicas, and Recovery

| Topic | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Typical write path | Document update; WiredTiger journal and checkpoints | Commands on in-memory structures; optional RDB/AOF | Commit log + memtable -> flush SSTables | Graph transaction -> transaction log and store |
| Recovery on process crash | Recovery from checkpoint/journal when storage is intact | Load RDB/AOF or start empty cache per config | Replay unflushed commit log and read SSTables | Transaction log recovery from suitable checkpoint |
| Replication / distribution | Replica set and oplog | Replica/Sentinel/Cluster per topology | Partition replication and consistency levels | Cluster replication/routing per edition/version |
| Snapshots / backups | Logical backups, snapshots/managed backups, PITR if supported | RDB, independent AOF/RDB backups | SSTable snapshots, incremental backups, log archiving when designed | Backup/restore tools per edition/version |
| Factors determining data loss | Write concern, journal, replica state, backup timing | RDB/AOF sync, replication lag, persistence policy | Commit log sync, consistency level, replicas, and backup health | Transaction commit/replication, tx log, checkpoints, and backups |
| Common misconceptions | Oplog is a journal or infinite backup | Replicas/AOF mean data can never be lost | CL QUORUM equals PITR or cluster-wide snapshot | Bookmark is a backup or transactions span Redis |
| Recovering accidental deletes | Backup/PITR prior to delete | Backup prior to delete or rebuild from source | Suitable backup/snapshot, very careful with tombstones/repair | Backup/restore or replay events from source |

This table is a **conceptual map**, not a substitute for runbooks tailored to your version, edition, tools, and topology. The same store can be deployed as a managed service, self-hosted single node, or cluster with differing backup/DR capabilities.

### 10.1. Do Not Infer Durability Solely from "Has a Journal"

To evaluate a write request, connect four layers:

```text
1. Which ACK type does the Java application/driver request?
2. What did the server write/sync before sending the ACK?
3. How many qualifying copies exist outside the failing fault domain?
4. When all those copies are lost, where are backups/logs and to what point do they restore?
```

A system with a great journal stored on a single disk can still lose data when that disk fails completely. A system with three replicas that automatically replicates an accidental delete still needs historical backups. A system with complete backups but no recovery procedure will struggle to meet RTO.

### 10.2. Backup Frequency Must Align with Churn

Time between snapshots is only part of RPO. With hourly snapshots and continuous log archiving backed by a supported recovery mechanism, RPO can be under one hour. Conversely, if logs are missing or non-durable or backup jobs fail regularly, actual RPO can exceed targets.

Track **the most recent successfully restorable backup point**, not merely "when did the backup job run." A `SUCCESS` status on a file-upload workflow also does not substitute for verifying completeness of schemas, metadata, log chains, and data loadability.

## 11. Recovery Runbook: From Incident to Service Restoration

A good operational document describes concrete steps, checkpoints, and accountable roles. Consider a scenario where products in MongoDB are accidentally deleted while the Redis cache, Cassandra events, and Neo4j graph still exist.

```mermaid
flowchart TD
    A[Detect incident and determine scope] --> B[Prevent further corruption: restrict writers as needed]
    B --> C[Identify authoritative source and recovery point]
    C --> D[Select valid backup/snapshot and log chain]
    D --> E[Restore in an isolated environment]
    E --> F[Verify schema, counts, and business invariants]
    F --> G{Meets criteria?}
    G -->|No| H[Pick another point or analyze data]
    H --> D
    G -->|Yes| I[Switch traffic / update endpoints in a controlled manner]
    I --> J[Rebuild caches, projections, and run reconciliation]
    J --> K[Monitor, verify RPO/RTO, close incident]
```

### 11.1. Execution Steps at a Conceptual Level

**Step 1 — Identify the incident.** Process crash, node loss, application bug, accidental delete, or corrupted updates? If the bad operation is still being emitted over an event bus, restored data could immediately be deleted again.

**Step 2 — Limit propagation.** Pause appropriate writers/consumers, block the offending job, and preserve audit logs and existing backups. Do not overwrite the live serving database with a restore before assessing valid recent changes that must be preserved.

**Step 3 — Select the recovery point and copy.** Correlate incident time with backup timestamps, log shipping lag, replication lag, and RPO requirements. With PITR, verify a continuous log chain up to the chosen point.

**Step 4 — Restore into an isolated environment.** Restore data, configuration, schemas, roles/permissions, and required components, and measure elapsed time. An isolated environment allows validation before impacting production.

**Step 5 — Verify correctness.** Do not merely check that the process starts: run representative queries, record counts, aggregate totals, unique keys, constraints, last event timestamps, and business invariants.

**Step 6 — Cut service back over.** Define how to switch endpoints/routing, drain old connection pools, update application configuration, handle timed-out requests, and monitor read/write errors.

**Step 7 — Resynchronize replicas/projections.** Invalidate the Redis cache, replay missing events to Cassandra/Neo4j if they are projections, and prevent stale events from overwriting newer data.

**Step 8 — Record outcomes.** Measure **actual RPO** by the recovered event point; measure **actual RTO** from incident occurrence/detection per contract until service restoration; update the runbook.

### 11.2. Recovery Differs from Failover

**Failover** shifts workload to an existing replica/node, primarily to minimize downtime. **Restore** brings back state from backups/archived logs. Both may be needed, yet their goals differ:

- MongoDB primary fails while a qualifying secondary holds data: failover can allow continued service.
- A valid document deletion replicates to all members: failover does not undo the delete; you must restore from independent history.
- Redis cache loses all data: can start empty and warm up without necessarily restoring RDB.
- Neo4j projection is lost while source events remain intact: rebuilding the projection may be safer than restoring a very old graph backup.
- One Cassandra node loses a disk: rebuilding the node from other replicas differs from restoring an old snapshot for an entire accidentally deleted dataset.

### 11.3. Metadata and Compatibility During Restore

Even when backup files are intact, restore can fail due to missing supplementary artifacts:

- Database/driver version differs from the backup; data migrations are incompatible.
- Schemas, indexes, constraints, or keyspace/collection settings were not saved or recreated.
- Required accounts, encryption keys, CAs, keystores, KMS keys, or roles are no longer accessible.
- Cluster name, topology, replication factor, tokens/partitions, or domain names changed.
- AOF/RDB/SSTable/transaction log files are not from the same consistent state or were partially copied.
- TTL and deletion policies render restored data invalid to serve.

**A backup must have a recovery dependency manifest**, not just filenames and timestamps. If backup data is encrypted, losing the decryption key renders that backup unusable.

## 12. Multi-Store Recovery: No Default "Common Snapshot"

A Java system may write an order to MongoDB, update a cache entry in Redis, emit events to Cassandra, and update relationships in Neo4j. Restoring each store to a different point in time can leave the system valid individually yet **invalid in combination**.

Example:

```text
10:00  MongoDB order o-42 = CREATED
10:01  MongoDB order o-42 = PAID, revision = 8
10:02  Event "OrderPaid, revision 8" emitted
10:03  Redis cache and Neo4j projection apply event
10:04  Cassandra stores audit event

Incident at 10:10:
- MongoDB restores from 10:00 snapshot
- Redis retains cache up to 10:09
- Neo4j restores 10:03 backup
- Cassandra still holds events up to 10:04
```

Redis/Neo4j might then show status PAID while the primary source MongoDB only has CREATED. If the application treats any copy as authoritative, the order flow can make wrong decisions.

### 12.1. Using Source of Truth and Replay/Reconciliation

A common strategy:

1. **Designate an authoritative datastore** per aggregate. For example, MongoDB owns `Order`, Cassandra owns telemetry events, Neo4j owns user relationships, and Redis is strictly a cache.
2. **Restore the authoritative source first.** Identify the latest revision/sequence and which operations were acknowledged.
3. **Handle side effects that occurred after the recovery point.** For instance, if a payment succeeded externally, do not simply erase the `PAID` record and pretend money was not collected. Reconcile with the payment provider and audit records.
4. **Fix or rebuild projections.** Invalidate stale caches, rebuild graph/read models from source snapshots and qualifying events; prevent older events from overwriting newer versions.
5. **Record the authoritative baseline** and monitor revision/sequence discrepancies across stores.

If an event bus or outbox serves to rebuild projections, ensure event **retention** exceeds the desired loss/recovery window. Events expired from the broker or purged from the outbox can prevent complete rebuilds unless another baseline snapshot exists.

### 12.2. Outbox Helps Avoid Losing Change Tracks, Yet Needs Backups Too

Within a supporting transaction, storing the business mutation and the outbox event in the same store avoids cases where the database commits without recording the event. A publisher then relays the outbox to a broker and consumers update Redis/Cassandra/Neo4j.

However:

- Source backups must include the outbox or sufficient data to regenerate events if required for DR.
- The publisher may redeliver messages after recovery; consumers must be **idempotent**.
- Out-of-order events must be controlled via revisions/sequences or business-appropriate merge logic.
- A MongoDB backup prior to a transaction does not automatically undo already-sent emails or external payments.

**Internal database durability does not equal cross-system business consistency.** DR procedures must encompass replay, idempotency, and reconciliation.

## 13. Java: Handling Unknown Write Outcomes After Timeouts

When a Java driver sends a command and times out, two possibilities exist:

1. The command **was never executed**, or was rejected.
2. The command **committed/ACKed on the server**, but the response never reached the client.

Therefore you must never write:

```java
// WRONG for non-idempotent operations:
try {
    inventory.decrement(productId);
} catch (Exception error) {
    inventory.decrement(productId); // May decrement twice!
}
```

To recover safely, use an **operation ID** and an explicit outcome-handling flow:

```java
import java.util.Optional;

enum OperationStatus {
    APPLIED, REJECTED, UNKNOWN
}

interface DurableOrderStore {
    OperationStatus submit(
        String tenantId, String orderId,
        String operationId, long expectedRevision);

    Optional<OperationStatus> findResult(
        String tenantId, String operationId);
}
```

This is an architectural contract, not a complete adapter. Proper implementation requires **recording the operation ID and applying the mutation atomically within the authoritative datastore**. If you store the operation ID only in a Redis cache while orders live in MongoDB, a crash between the two calls can still cause the system to mistake a request as unprocessed or already processed.

### 13.1. Distinguishing Outcomes by ACK Level

| Observed Java signal | How to interpret it |
|---|---|
| Command returns success | Server/driver reported meeting the configured ACK contract |
| CAS mismatch | Write condition failed against checked state; not a network error |
| Unique constraint failure | Duplicate unique key; may be a repeated request or business conflict |
| Timeout / connection reset | Outcome may be **unknown**; read back state / check idempotency |
| Session/transaction retried | Callback code may execute again per driver/framework mechanism |
| Failover immediately after write | How much data survives depends on ACK policy, journal/replication, and topology |

Enabling driver retries, adding `@Transactional`, or switching from sync to reactive APIs **does not make business operations automatically idempotent**. Each layer must handle guarantees within its own scope.

### 13.2. Observability Guidelines Without Logging Sensitive Data

Applications should log permitted metadata: logical datastore name, operation ID, categorized error type, operation kind, write concern/consistency policy (if non-sensitive), timestamp, and trace ID. Never print connection URIs containing passwords, tokens, full documents, Redis payloads, CQL/Cypher bind values, or configuration objects containing secrets.

During recovery, audit logs can be queried by operation ID to determine which requests were confirmed to users yet missing in the restored dataset. Do not rely on business log systems as **the sole backup** unless retention, integrity, and replayability are designed in.

## 14. Protecting Backups and Managing Data Lifecycle

Backups enable data recovery while simultaneously creating **a new copy of sensitive data**. Unauthorized access to that copy can cause greater damage than an API vulnerability because backups typically include fields masked by projections or no longer visible in the application.

### 14.1. Securing Backups

| Control | Goal |
|---|---|
| Encryption in transit and at rest | Reduce exposure risk while transferring or storing backups |
| KMS/secret management and separate decryption permissions | Avoid storing decryption keys alongside backup files accessible to all operators |
| RBAC and dedicated backup accounts | Restrict permissions to create, read, delete, and restore backups |
| Store in an independent fault domain | Avoid losing both data and backups when a disk, zone, or region fails |
| Immutable/versioned backups where appropriate | Protect against unauthorized deletion/modification and ransomware |
| Checksums and periodic restore drills | Detect missing or corrupted backups before emergencies |
| Auditing and policy-driven retention | Track who created, downloaded, or restored copies; avoid keeping data indefinitely |

Do not adopt a blanket policy of "keep backups as long as possible" for every organization. **Retention and data deletion** may be governed by legal obligations, internal policy, user commitments, and cost. Recovery procedures must identify data legitimately deleted after the backup date and avoid silently republishing it just because an old copy exists.

### 14.2. Test Restores, Not Just Backup Jobs

An automated procedure can:

1. Verify backup files and metadata exist in independent storage.
2. Restore on schedule into an isolated environment.
3. Start the database with the matching version and configuration.
4. Run a query suite checking counts, unique constraints, and transaction invariants.
5. Record elapsed time per phase and determine actual RTO/RPO.
6. Clean up test data per procedure and record an audit entry of the restore.

Never test recovery by overwriting production. If backups contain sensitive data, the isolated restore environment must be protected like production or use approved de-identification procedures.

## 15. Failure Testing Matrix and Operational Metrics

For each store, perform at least one **controlled restart**, one node-loss scenario, and one logical data restoration from backup. The most important check is **preserving business invariants**, not merely checking whether a database port opens.

| Test scenario | What must be verified |
|---|---|
| Kill process right after write commands | Which writes were ACKed, and which survived per durability policy? |
| Lose a node with replicas | Can the service fail over? Do client reconnect, retry, and read-your-writes match the contract? |
| Accidentally delete a dataset | Can a pre-incident backup point be selected and restored properly? |
| Lose data disk and journal together | Is there an independent backup or qualifying replica? |
| Redis with RDB-only crashes before next snapshot | Is the data-loss window acceptable? Can the cache warm up? |
| Redis with AOF under various fsync policies | Measure write latency and data-loss window in a test environment |
| Cassandra restores old SSTable snapshot | Are schema/topology errors avoided and tombstones/repairs handled properly? |
| Neo4j graph restore | Are constraints, node/relationship counts, pattern traversals, and transactions accurate? |
| Primary source restored to time T while projection is at T+5 | Does invalidation/reconciliation prevent keeping state conflicting with the source? |
| Replay the same outbox event twice | Consumer produces no duplicate side effects |
| Backup missing decryption key or log chain | Procedure detects and alerts early rather than failing on incident day |
| Data with TTL or deletion requests | Not restored and served in violation of data lifecycle policy |

### 15.1. Metrics to Monitor

- Timestamp of **most recent valid backup** and most recent successful restore drill.
- Backup job duration, file size, upload speed, failure rate, and checksum checks.
- Recovery startup time, data restore time, index rebuild time, and traffic cutover time.
- Replication lag, replica health, failover duration, and timed-out request counts.
- Disk/fsync/journal errors, remaining log capacity, checkpoint/flush/compaction times.
- Redis AOF rewrite failures, RDB snapshot failures, memory pressure, cache hit/miss during warmup.
- Cassandra pending compactions, commit log pressure, backup age, read/write timeouts.
- Neo4j checkpoint/transaction log health, transaction errors, backup success, and projection lag.
- Event/outbox lag, unapplied event count, replay counts, and reconciliation errors.

Do not compare metrics like "journal bytes" across different stores as if they meant the same thing. Use them to verify each store's published durability and recovery contract.

## 16. Common Misconceptions

| Misconception | Why is it wrong? | Correct understanding |
|---|---|---|
| "We have replicas, so we don't need backups" | Accidental deletes or corruption can propagate to replicas | Replication serves availability and some data guarantees; backups serve independent history |
| "The journal is a forever record of all business events" | Journals serve crash recovery, have retention/rewrites, and store engine-specific data | Business audit/event logs are a separate data design |
| "Checkpoint is PITR" | Checkpoints are only engine state baselines | PITR requires backups, log chains, and supporting tools |
| "Driver returned ACK, so data cannot be lost" | ACKs have levels; failures larger than the fault model can still destroy data | Configure and verify write concern/sync/replication |
| "Redis AOF everysec strictly loses at most 1 second" | Flushes, OS, hardware, and fault models are more complex | Treat it as a policy/target with risks and test it |
| "Cassandra QUORUM = multi-node backup" | Replicas share deletes/updates and do not provide independent history | Design separate backups/snapshots |
| "Copying files of a running database is a good snapshot" | Files may not represent a single consistent point | Use official backup tools and procedures |
| "Neo4j bookmark is a restore point" | Bookmarks mainly serve causal ordering for read/write sessions | Backups and transaction logs govern recovery |
| "Restore succeeded means application data is right" | Caches, projections, or external services may be at different revisions | Perform reconciliation and business invariant tests |
| "Fast restore alone meets RPO" | RTO and RPO measure two separate dimensions | Measure data-loss window and recovery duration independently |
| "Timeout means the command didn't write" | Response may have been lost after commit | Use idempotency and query by operation ID |
| "Old backup data can always be served to clients" | TTL, revocations, and deletion requests may have changed | Restore alongside lifecycle policy enforcement |

## 17. Comprehensive Practical Scenario

An e-commerce application has this architecture:

```mermaid
flowchart LR
    J[Java application] --> M[(MongoDB: products and orders)]
    J --> R[(Redis: cache)]
    J --> C[(Cassandra: audit events)]
    J --> N[(Neo4j: recommendation graph)]
    M --> O[Outbox / event publisher]
    O --> R
    O --> C
    O --> N
```

Assumptions:

- MongoDB is the authoritative source for orders, requiring **target RPO 1 minute** on node loss and **RTO 30 minutes** when restore is needed.
- Redis cache may be lost completely, yet read performance must recover within a few minutes.
- Cassandra must retain audit events within retention scope; rebuilding depends on source events remaining available.
- Neo4j is a read model rebuildable from source data and events provided replay capability is sufficient.

### 17.1. Policy Design Exercises

1. For each store, distinguish **restart/crash recovery**, **failover**, and **backup restore**.
2. Design a MongoDB backup schedule and required log/snapshot protection to achieve the RPO target. Explicitly state **the need to verify topology/version** rather than merely setting a schedule.
3. Explain when Redis does not need an RDB/AOF restore and how to mitigate cache stampedes on an empty startup.
4. Describe why Cassandra SSTable snapshots on the same disk do not protect against disk loss; what components must be stored off-node?
5. If Neo4j loses its graph while orders remain in MongoDB, what preconditions are required to rebuild the recommendation graph from events?
6. When a MongoDB backup restores to 10:00 while Redis cache reflects changes up to 10:10, what must the read path and reconciliation do?
7. If a payment was confirmed at 10:08 and the order source must restore to 10:00, **what information outside the database** must be reconciled to prevent double-charging?
8. Propose a restore drill that independently measures RPO and RTO, and describe how to report results.

### 17.2. Self-Check Questions

1. How do journals and checkpoints work together to reduce crash recovery time?
2. Why is an engine-internal snapshot not automatically an independent backup?
3. How does MongoDB's oplog differ in purpose from the WiredTiger journal?
4. How do `w:1` and `w:"majority"` express different ACK conditions?
5. How do Redis RDB and AOF differ in how they persist changes and in data-loss risks?
6. Why does AOF rewrite mean per-command audit history is not preserved forever?
7. How do Cassandra commit logs, memtables, SSTables, and compaction differ in role?
8. Why must old SSTable backups and tombstones be handled cautiously?
9. How do Neo4j transaction logs and checkpoints relate to crash recovery? Is a bookmark a backup?
10. How do RPO and RTO differ when backups run hourly yet restores take four hours?
11. Why do replicas fail to "undo" an accidental delete that has been replicated?
12. When a timeout occurs after a write, why can retrying without an operation ID be dangerous?
13. What kind of inconsistency arises when restoring stores to different points in time?
14. Why can an application with TTL/retention rules not restore an old backup and treat all old data as valid?

**Key Takeaway:** **Journals/WALs** primarily help an engine recover from crashes; **checkpoints** reduce the volume of log to process; **snapshots/backups** establish baselines to restore data; **replication** supports availability and certain durability levels, yet does not replace historical backups. MongoDB has the WiredTiger journal plus replication oplog; Redis has RDB/AOF according to persistence policy; Cassandra has commit logs, memtables, SSTables, and snapshots; Neo4j has transaction logs, checkpoints, and corresponding backup tools. Java applications must understand ACK contracts, handle timeouts/idempotency, set RPO/RTO targets, and **test real recoveries**, especially when data is replicated and synchronized across multiple stores.
