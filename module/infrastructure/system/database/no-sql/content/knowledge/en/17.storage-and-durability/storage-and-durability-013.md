# Verifying Actual Storage Mechanics Before Inferring Behavior

## 1. Introduction: Both Are NoSQL, Yet Data Survives Crashes Differently

A team deploys two systems:

- **System A:** stores session state and cache in Redis.
- **System B:** stores orders in a document database with journaling, replication, and a backup policy.

Both are broadly called **NoSQL**. Applications can send writes to either and get success responses. Yet if a server loses power right after the response, will the newly written data survive?

The answer **cannot be inferred from the "NoSQL" label**. It depends on the specific DBMS, storage engine, persistence configuration, write acknowledgment semantics, replication mechanism, topology, failure class, and operational commitments.

Even with the exact same product, two clusters configured differently can offer completely different guarantees. For example, Redis running purely as an in-memory cache differs from Redis with AOF or snapshots enabled; a database with replicas does not automatically protect all writes across a full region outage; and a search index returning fast results is not automatically a durable source of truth.

**Lesson goal:** learn how to **verify actual storage mechanisms and live configuration** before drawing conclusions about write speed, read visibility, durability, data-loss risk, deletion/TTL, recovery, and operational limits.

## 2. Three Layers to Separate Before Analyzing

### 2.1. Data Model Is Not Storage Engine

**Data model** answers how data is represented and queried:

- Key–value: key points to value.
- Document: documents and nested fields.
- Wide-column: partitions and clustering columns.
- Graph: nodes, relationships, and properties.
- Search: searchable documents and inverted indexes.

**Storage engine** answers how bytes, pages, files, logs, and indexes are organized in memory and on storage media.

Two systems both supporting documents can use very different on-disk structures, caches, logs, and checkpoints. Conversely, an LSM-style storage library can power products with completely different APIs and logical data models.

### 2.2. API Success Is Not Proof of Durability

An application calls:

~~~text
PUT key=value
-> success
~~~

Follow up with:

- Does success mean **the server received the request**, **updated RAM**, **wrote a log**, **synced to storage**, or **confirmed with a quorum**?
- Which server acknowledged? Primary/leader, nearest replica, or multiple replicas?
- If the client times out, did the write fail, or did it commit while the response got lost?
- Can data roll back during failover?
- Did replicas receive the value without durably persisting it yet?

Durability is meaningful only when paired with **an explicit acknowledgment level and failure model**.

### 2.3. Deployed Systems Differ from Documentation Diagrams

An architecture doc saying "has WAL and replication" is insufficient if:

- The WAL was disabled or sync settings differ from expectations.
- Actual replication factor is lower than designed.
- Replicas sit in the same failure domain.
- Disks are ephemeral volumes or snapshots are turned off.
- The database is a managed service whose internal storage layout is unpublished.
- Deployed version differs from the documented version.

**Always verify the running product, version, configuration, and topology** before reasoning.

## 3. Terms You Must Distinguish

| Term | Core meaning | Do not equate with |
|---|---|---|
| **Durability** | Committed writes survive a defined scope of failures | Availability, backups |
| **Availability** | Service continues handling requests across faults | Zero write loss guarantee |
| **Consistency** | Reads/writes observe state per a consistency contract | Durability |
| **Atomicity** | Operation/transaction takes effect all-or-nothing within scope | Replication |
| **WAL / redo log** | Logs changes for state recovery | Long-term backup |
| **Journal / commit log** | Write log with engine-specific semantics | `fsync`ed guarantee in every config |
| **Page cache** | OS/buffer memory caching storage pages | Sole authoritative memory |
| **Memtable** | In-RAM structure buffering writes before flush | Data already safely inside SSTables |
| **SSTable** | Sorted immutable file common in LSM engines | Fully compacted data |
| **Checkpoint / flush** | Moves state from memory/logs into another durable form | Backup restorable to any point in time |
| **Compaction** | Merges/reorganizes storage files or segments | Transaction commit |
| **Replication** | Maintains multiple live copies | Independent backup against operator error |
| **Backup** | Recovery copy governed by retention and restore points | Always-ready failover replica |
| **RPO** | Maximum acceptable data loss measured in time | Request latency |
| **RTO** | Target time to restore service | Zero data loss guarantee |

A system can be **durable yet temporarily unavailable**. A replica can be **available yet serve stale reads**. A cluster can be **replicated yet delete data everywhere on an accidental delete**, still requiring backups or point-in-time recovery.

## 4. Tracing the Write Path: Which Layers Does Data Traverse?

Conceptual diagram of a system with logs and on-disk storage structures:

~~~mermaid
flowchart TD
    A["Client write"] --> B["API / leader / coordinator"]
    B --> C["Validation + concurrency control"]
    C --> D["Write-ahead / commit log"]
    C --> E["Memory structures / cache"]
    D --> F[("Persistent storage")]
    E --> G["Flush / checkpoint"]
    G --> H[("Data pages or SSTables")]
    B --> R["Replication pipeline"]
    R --> S[("Other replicas")]
    B --> ACK["ACK per write policy"]
    H --> I["Compaction / cleanup"]
~~~

This diagram is a **reasoning model** only. Exact ordering of logging, memory updates, replication, and ACK varies by engine and configuration. Never assume every database traverses every node or writes the WAL before touching memory in the same way.

### 4.1. Write Milestones Differ Widely

Suppose:

~~~text
t0: request arrives at leader
t1: applied in server memory
t2: appended to process log / OS buffer
t3: OS requested to sync log to storage
t4: peer replicas acknowledge per protocol
t5: data flushed to data files
t6: checkpoint / compaction occurs
~~~

Applications receive ACK at a milestone governed by **write concern / durability policy**. There is no rule saying ACK always waits until t6; many engines ACK long before compaction runs.

### 4.2. RAM Writes, OS Page Cache Writes, and Durable Writes Differ

Calling `write()` may only copy bytes into OS buffers. Calling `fsync`/`fdatasync` requests synchronization per filesystem semantics, yet actual durability still depends on:

- Filesystem, block device, and storage controller.
- Device caches, flush/barrier honoring, and power-loss protection.
- Local, networked, or managed volume types.
- Virtualization layers, RAID, and live configuration.

**"Has `fsync`" does not mean data is indestructible against every failure.** It is one link in a durability contract when lower layers uphold their published guarantees.

### 4.3. Durable Data Does Not Immediately Appear on Every Read Path

A write can be durable at the source while:

- Read replicas lag behind.
- Search indexes have not refreshed yet.
- Caches still serve stale entries.
- Analytics/read models have not consumed the event yet.

Source durability and projection sync lag are two separate axes. Never use "missing in search" to claim "the database lost it," and never use "database committed" to promise "every UI screen updates instantaneously."

## 5. B-Tree or B+Tree Storage Families

Some storage engines organize data pages and indexes around balanced trees such as B-trees/B+trees, combined with caches, journals/WALs, and checkpoints.

Simple model:

~~~text
              [Root page]
               /      \
       [Internal]    [Internal]
         /   \          /   \
      leaf  leaf      leaf  leaf
~~~

Key lookups traverse the tree to a leaf page holding the record or pointer. Pages are typically cached to cut I/O.

### 5.1. Which Performance Inferences Are Valid?

- Key lookups and range scans can be efficient with **matching indexes**.
- Page locality benefits certain ordered scan patterns.
- Updates dirty pages, trigger splits, and create write amplification or checkpoint I/O.
- Cache hit ratios and index design heavily influence read latency.

Yet you cannot conclude:

> B-trees always read faster than LSM, or B-trees have zero write amplification.

Real performance depends on page size, caches, key distribution, index count, selectivity, disk hardware, concurrency, and how the engine logs and checkpoints.

### 5.2. A Cached Page Is Not Automatically Durable

When updates modify in-memory pages, recovery still depends on configured logs and checkpoints. After a crash, the engine may **replay logs** or recover from a checkpoint.

Never assume "the tree updated in memory" means storage media already holds the final durable state.

## 6. LSM-Tree Family: Memtables, WAL, SSTables, and Compaction

Many write-optimized stores use a **Log-Structured Merge-tree (LSM-tree)** or similar layout.

A conceptual write/read path:

~~~mermaid
flowchart TD
    W["Incoming writes"] --> M["Memtable in RAM"]
    W --> L["WAL / Commit log"]
    M --> F["Flush"]
    F --> S0[("Initial level / tier SSTables")]
    S0 --> C["Compaction"]
    C --> S1[("Deeper level / tier SSTables")]
    Q["Reads"] --> M
    Q --> S0
    Q --> S1
~~~

In some engines, WAL appends and memtable updates coordinate in order for recovery; when ACK returns depends on implementation and configuration.

### 6.1. Memtable Is a Write Buffer

Memtables buffer recent writes in RAM for fast updates. Upon thresholds or engine triggers, contents flush to sorted, immutable files.

Knowing only "the write is in the memtable" proves nothing about durability. Check whether **the WAL/commit log is persisted and synced under the ACK policy**.

### 6.2. SSTables Are Not Modified in Place

SSTables are typically immutable files sorted by key. On key updates, the engine writes the newer version to the memtable/new SSTable while old copies await compaction.

Thus:

~~~text
KEY K written 1st time -> old file holds K=v1
KEY K written 2nd time -> new file holds K=v2
Read K -> picks valid newest value per engine semantics
Compaction -> merges/sorts and drops obsolete versions
~~~

Users can read `v2` before compaction completes. **Compaction is not the business commit confirmation step.**

### 6.3. Compaction Is Background Work with Real Cost

Compaction can:

- Read multiple files and write new output files.
- Reduce file counts or organize data across levels/tiers.
- Reclaim old versions and tombstones once safe.
- Consume disk I/O, CPU, and temporary disk headroom.

**Write amplification:** the same logical byte can be written multiple times across logs, flushes, and compaction.

**Read amplification:** reading one key may check multiple structures/files if caches, Bloom filters, or compaction lag behind.

**Space amplification:** multiple versions, temporary files, and pending deletions can coexist.

No compaction strategy is universally optimal. Heavy-write, range-scan, TTL-heavy, and read-hot workloads make different trade-offs.

### 6.4. Bloom Filters Do Not Guarantee Finding a Record

Some LSM engines use **Bloom filters** to test whether a key may exist in a file.

- A Bloom filter can answer **"possibly present,"** prompting a file lookup.
- When built and used properly, **"definitely not present"** skips irrelevant files safely.
- **False positives** can occur, while false negatives must not under normal operation.

Bloom filters reduce read I/O on non-existent key lookups, yet cannot fix arbitrary range scans, table scans, or missing indexes.

### 6.5. Tombstones and TTL in LSM

When deleting a key, an engine may write a **tombstone** instead of immediately erasing old bytes. Reads respect tombstones; compaction cleans up later under engine safety rules.

~~~text
Old SSTable: K -> "A"
New SSTable: K -> TOMBSTONE
Read K: does not return "A"
Later compaction: purges old version when safe
~~~

This illustrates the logic. In distributed systems, tombstone retention must account for lagging replicas and repairs; purging tombstones too early can cause **deleted data to reappear**.

**"No longer visible on delete"** and **"bytes physically reclaimed"** do not happen simultaneously.

## 7. Comparing LSM and B-Tree Without Stereotypes

| Aspect | B-tree / page-oriented family | LSM family |
|---|---|---|
| Core layout | Tree pages and indexes updated in place or copy-on-write per engine | Memtables + sorted files and compaction |
| Writes | Logical page/index updates and logging per engine | Write buffering and flush/compaction per engine |
| Key reads | Tree traversal and caches | Combines memtables, multiple files/levels, filters/caches |
| Range scans | Leverages key order in indexes | Merges multiple sorted runs/files |
| Cleanup | Checkpoints, vacuum/rewrites per engine | Compaction and tombstone cleanup |
| Background cost | Dirty-page flushes, page splits, checkpoints | Flushes, compaction, Bloom/filter maintenance |
| Trade-offs | Locality, caching, fragmentation, WAL | Read/write/space amplification, compaction debt |

This is a **conceptual table**, not a speed ranking. Two products using the same engine family can behave very differently due to:

- Compaction strategies, caches, and compression.
- Transaction models and secondary indexes.
- Log sync policies.
- Replication, topology, and storage hardware.
- Partition/shard models, workloads, and data shapes.

**You cannot deduce a deployment's behavior merely from the words "LSM" or "B-tree."**

## 8. Concrete Example: Cassandra Is More Than "Very Fast Writes"

Cassandra is typically described via **commit logs, memtables, SSTables, and compaction**. Writes flow through a coordinator to replicas based on partition key and consistency level.

~~~mermaid
flowchart LR
    C["Client write"] --> O["Coordinator"]
    O --> R1["Replica 1"]
    O --> R2["Replica 2"]
    O --> R3["Replica 3"]
    R1 --> L1["Commit log + memtable"]
    R2 --> L2["Commit log + memtable"]
    R3 --> L3["Commit log + memtable"]
    L1 --> S1[("SSTables")]
    L2 --> S2[("SSTables")]
    L3 --> S3[("SSTables")]
~~~

### 8.1. Write Acknowledgment Depends on Consistency Level

With replication factor 3 in a suitable topology:

- **`ONE`:** coordinator acknowledges once one replica meets write rules.
- **`QUORUM`:** requires a quorum of replicas per model.
- **`LOCAL_QUORUM`:** scoped to the local data center.

These describe **how many/which replicas must respond** under the protocol. They **do not automatically prove** all replicas `fsync`ed commit logs before the client received ACK.

Inspect:

- `commitlog_sync` setting (`batch` vs. `periodic`) and Cassandra version.
- Coordinator role, timeouts, hinted handoff, and topology.
- Replication factor and rack/region placement.
- Read and write consistency levels alongside repair schedules.
- Failure semantics when the coordinator forwarded writes yet the client timed out.

### 8.2. ACKed Writes Need Not Have Flushed to SSTables

A write can be acknowledged once memtable/commit-log steps succeed, even before any new SSTable exists. After a crash, the commit log recovers unflushed state.

Therefore:

> "Not yet in an SSTable" does not prove data loss; "already in an SSTable" does not prove cluster-wide replica consistency or recoverability.

### 8.3. Compaction Strategy Shapes Workload Behavior

Strategies like **Size-Tiered**, **Leveled**, or **Time-Window** suit different data shapes:

- Frequent updates.
- Random point lookups.
- Time-series data with TTL.
- In-partition range scans.

Time-window compaction fits time-ordered data arriving mostly in order, whereas late updates, mixed TTLs, or multi-file tombstones create distinct operational behavior.

Never infer from a strategy name alone that tombstones vanish on the exact second of TTL expiration.

### 8.4. Tombstones, Repair, and Deleted Data

When a replica misses a delete during an outage, surviving replicas must retain deletion markers long enough for repair/sync to block stale values from returning. Tune settings like `gc_grace_seconds` and repair schedules per your exact version and operational policy.

Lowering tombstone retention purely to save disk risks resurrecting deleted data if repair assumptions fail. Check your cluster contract rather than picking an arbitrary TTL number.

## 9. MongoDB: Storage Engine, Journaling, Checkpoints, and Write Concern

MongoDB presents a **document model** at the API layer; in common deployments, **WiredTiger** acts as the storage engine managing caches, journaling, and checkpoints. Do not conflate the BSON document model with on-disk page layouts, caches, and recovery.

### 9.1. Physical and Logical Layers Differ

At the API layer:

~~~javascript
db.orders.insertOne({
  orderId: "O1001",
  status: "PENDING",
  totalVnd: 450000
});
~~~

At the storage layer, the engine manages pages, caches, journals/checkpoints, and indexes. An `insertOne` call **does not tell you** when data pages flush to files or whether a backup captured it.

### 9.2. Write Concern Is Part of the Contract

Conceptual write concern example:

~~~javascript
db.orders.insertOne(
  {
    orderId: "O1002",
    status: "PENDING",
    totalVnd: 320000
  },
  {
    writeConcern: {
      w: "majority",
      j: true,
      wtimeout: 5000
    }
  }
);
~~~

Distinguish:

- **`w`:** node/replica confirmation requirement per topology.
- **`j`:** journaling acknowledgment requirement per supported semantics.
- **`wtimeout`:** time limit waiting for write concern acknowledgment; timing out does not prove the write rolled back.

Exact behavior of **`majority`**, journaling, and defaults depends on version and configuration. Check documentation for your deployed version before making data-loss guarantees.

### 9.3. Read Concern and Write Concern Are Two Separate Questions

A write acknowledged by a majority of replicas does not mean:

- Every secondary has already caught up.
- Reading from any secondary immediately returns the data.
- Search/analytics systems have updated.

Write concern governs **write** acknowledgment. Read concern, read preference, and session semantics govern **read** visibility. Never use the single word "majority" to cover both indiscriminately.

### 9.4. Transaction Commits, Checkpoints, and Backups

A MongoDB transaction committing per contract does not mean a new checkpoint or backup just finished. Journals/recovery and checkpoints are internal engine mechanisms; backups/PITR are separate protection and recovery paths that must be configured and tested independently.

### 9.5. Live Configuration Matters More Than Generic Descriptions

A MongoDB audit must check:

- Server version, storage engine, and deployment type.
- Replica set / sharding topology.
- Default and per-operation write concern / read concern.
- Journaling and underlying storage/volume behavior.
- Backup/PITR windows and retention.
- Cache pressure, checkpoint behavior, and disk headroom.

An application can silently write with weaker write concern than cluster defaults if specific calls or drivers override it. Inspect **each use case's actual write path**, not just cluster-level dashboards.

## 10. Redis: From In-Memory Store to Conditional Persistence

Redis keeps active datasets in RAM and offers persistence modes depending on version and deployment:

- **RDB snapshots:** point-in-time dumps per schedule or admin command.
- **AOF (Append Only File):** logs mutating commands for recovery.
- **Combined mode:** some deployments enable both AOF and RDB.
- **No persistence:** fine for regenerable caches, unsuitable when business logic expects survival across restarts.

### 10.1. RDB Snapshots and Data-Loss Windows

~~~text
10:00 Snapshot created
10:01 Important key written
10:02 Host loses volatile memory
~~~

With only the 10:00 snapshot and no other durable log, post-snapshot changes are lost on recovery. The loss window depends on snapshot schedules and real incident timing, not the "Redis" label.

### 10.2. AOF and `fsync` Policies

In AOF-enabled Redis setups, `appendfsync` typically offers:

- **`always`:** syncs far more frequently, at higher cost.
- **`everysec`:** periodic sync roughly every second; never treat as an absolute "at most exactly 1 second lost" guarantee.
- **`no`:** delegates sync timing to the operating system.

Account for Redis version, AOF rewrites, disk health, and replication. Never conclude "AOF enabled = zero data loss" across all failure modes.

### 10.3. Replication and Persistence Are Two Axes

A primary can stream changes to a replica's RAM before the replica persists them durably. A command waiting for replica receipt **is not proof every copy `fsync`ed**.

Failover changes which node serves reads/writes, while whether the latest writes survive depends on replica acknowledgment, lag, durability, and failure timing.

### 10.4. Eviction Is Not Business Deletion

If Redis runs as a cache with an eviction policy:

~~~text
maxmemory reached
    -> eviction per policy
    -> key vanishes from cache
~~~

A key disappearing via eviction or TTL does not prove a user deleted the source record. If Redis serves as a **source of truth**, allowing memory-pressure eviction breaks business state.

Distinguish:

- Cache key loss regenerates from an authoritative source.
- Session key loss may force re-login if product rules allow.
- Balances, orders, or unique business keys must never vanish randomly due to RAM pressure.

### 10.5. Quick Redis Configuration Inspection

In environments with proper privileges, commands like:

~~~redis
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET save
CONFIG GET maxmemory-policy
~~~

reveal persistence and eviction state. Managed services may restrict `CONFIG` in favor of control-plane parameter groups; never treat a restricted command as proof persistence is disabled.

## 11. RocksDB and Embedded Storage Engines: Libraries Differ from Database Services

RocksDB is an **embedded LSM key–value storage engine** integrated into apps or database servers. Being a library, its behavior depends on:

- RocksDB options when opening the database.
- Whether WAL is enabled and synced writes are requested.
- Memtables, block caches, and write buffers.
- Compaction style and compression.
- How the host app opens/closes the DB, handles crashes, and checkpoints.
- Underlying storage devices holding database files.

### 11.1. Conceptual Write Configuration Snippet

~~~java
// Pseudocode illustrating embedded engine write semantics.
WriteOptions options = new WriteOptions()
    .setSync(true)
    .setDisableWAL(false);

database.put(options, keyBytes, valueBytes);
~~~

This illustrates **sync** and **WAL** concepts, not runnable code with imports, opening, or resource cleanup. Check exact APIs and native resource management in your library version.

Disabling the WAL or skipping sync changes crash-loss exposure compared to synced WAL writes. Even with sync enabled, it does not replace backups, replication, drive-failure handling, or recovery testing.

### 11.2. Embedded Databases Have No Built-In Replication

Used directly as an embedded engine, RocksDB stores data in one process/machine. Replication, leader election, failover, or distributed transactions must come from **an enclosing system layer** or application design.

Never assume "this engine uses RocksDB" means the system automatically has quorums or multi-region replication.

## 12. DynamoDB and Managed NoSQL: Avoid Guessing Closed Internals

A managed service like DynamoDB publishes its **API, partition/index model, consistency, durability, and backup contracts** at the service level. Users lack visibility to claim which exact internal file layout, compaction schedule, or hardware blocks run under each deployment.

Rely on:

- **`PutItem`, `UpdateItem`, `TransactWriteItems`**, and conditional write contracts.
- Supported **eventual / strongly consistent read** semantics.
- **Global Secondary Index** behavior and propagation lag.
- Retries, throttling, timeouts, and idempotency.
- Backups/PITR, exports/restores, and multi-region replication if used.
- Service quotas, item size limits, hot partitions, and capacity modes.

Avoid stating without authoritative vendor evidence:

> Every DynamoDB write passes through memtable type X, SSTable type Y, and compacts at time Z.

That is an unnecessary implementation assumption for application design. **Prioritize service contracts and measurements** over guessing unpublished storage internals.

### 12.1. GSIs Are Not Strongly Consistent for Critical Decisions

A write acknowledged on the base table does not mean a GSI immediately reflects the new state. GSIs update asynchronously under eventual consistency.

For uniqueness or inventory checks, never do:

~~~text
Query GSI: item not found
-> conclude safe to allocate unique resource
~~~

instead of conditional writes or transactions at the authoritative base table.

### 12.2. Multi-Region Does Not Automatically Give Global Total Order

With multi-region multi-writer data, inspect **conflict resolution**, replication lag, and exact consistency semantics for your product/version. Never assume adding regions gives global linearizability or eliminates conflicts.

## 13. Search Indexes: Refresh, Transaction Logs, and Derived Nature

Elasticsearch/OpenSearch stores searchable state in Lucene segments with refresh, translog, and flush mechanics depending on version and config.

Conceptual flow:

~~~text
Index request
    -> engine records change
    -> refresh builds searchable view
    -> segments / transaction logs flush and merge per rules
~~~

### 13.1. ACKed Does Not Mean Immediately Searchable

A write to a search index can acknowledge before the document appears in search results. If an app tests:

~~~text
POST /articles/_doc/A123 -> success
GET /articles/_search?q=... -> A123 not yet visible
~~~

do not immediately conclude indexing was lost. Distinguish **write acknowledgment**, **search refresh**, and **replica visibility**.

### 13.2. Search May Not Be the Authoritative Source

When a search index is built from a source database, you can **reindex** if source data and event logs remain intact. Still verify:

- Complete source data.
- Compatible mappings, analyzers, and schema versions.
- Replaying post-snapshot updates and deletes.
- Guards against resurrecting deleted documents.

If only the search index survives after losing the source database, fields, consistency, and business relationships may be insufficient to rebuild the system.

### 13.3. Compaction / Segment Merging Is Not Instant Erasure

A deleted document vanishes from search queries before old bytes inside segments are reclaimed. Backups and snapshots have separate lifecycles too. Never infer from an empty query that bytes vanished physically everywhere.

## 14. Quick Verification Matrix: What Do You Know vs. Assume?

| System or class | Mechanisms to verify | Do not assume from product name |
|---|---|---|
| MongoDB | Storage engine, journaling, checkpoints, write/read concern, replica topology | Every successful write is already visible on every secondary |
| Cassandra | Commit-log sync, memtable/SSTables, compaction, RF/CL, repair/tombstones | `QUORUM` equals `fsync` on all replicas and zero data loss |
| Redis | RDB/AOF, `appendfsync`, replication, maxmemory eviction, TTL | Using Redis gives both in-memory speed and transactional durability |
| Embedded RocksDB | WAL/sync options, memtables, SSTables/compaction, file placement | Library automatically handles replication and failover |
| DynamoDB | Service API contract, strong/eventual reads, GSIs, PITR, global tables | Exact unpublished internal SSTable/compaction implementation |
| Elasticsearch/OpenSearch | Translog, refresh, flush, segment merges, snapshots, replicas | Index ACK means immediately searchable or physically purged |
| Neo4j / graph DBs | Transaction log/checkpoints, page cache, indexes, version-specific clustering | "Graph" implies identical storage or durability mechanics |

This table is a **verification checklist**, not a replacement for version-specific docs. Real deployments may also add proxies, tiered storage, object stores, service caches, or plugins that alter the data path.

## 15. Investigation Flowchart for Any Write Operation

~~~mermaid
flowchart TD
    A["App receives write ACK"] --> B{"ACK under which contract?"}
    B --> C["Check write policy, version, driver"]
    C --> D{"When are logs/journals written & synced?"}
    D --> E["Check storage config and failure domains"]
    E --> F{"How many replica ACKs required?"}
    F --> G["Verify topology and replication status"]
    G --> H{"Which failure scenarios must it survive?"}
    H --> I["Process / host / AZ / region / accidental delete"]
    I --> J["Recovery plan + backups + failover"]
    J --> K["Test in controlled environment"]
~~~

Never jump straight from:

> "This database uses a WAL."

to:

> "Every ACKed write survives losing an entire region."

A WAL protects within a single node; multi-region durability also depends on replication, failure domains, and tested recovery.

## 16. Failure Classification: Durability Always Binds to a Failure Model

| Scenario | Questions to verify |
|---|---|
| Client app crash | Did the server commit? Can the client retry safely? |
| Database process crash | What state do WAL/journal/recovery restore? |
| Host restart | Is the data volume persistent? Which caches vanished? |
| Power loss / drive failure | Was it synced per contract? How are disk failure and replicas handled? |
| Single node loss | Are replica quorum and leader failover sufficient? |
| Availability zone loss | Are replicas in another AZ and allowed to fail over? |
| Region loss | Are cross-region data and replication policies in place? |
| Network partition | Does the system favor availability or write consistency per operation? |
| Operator accidental delete | Do backups/PITR and audits allow restoring pre-delete state? |
| Bug writing bad data | Did replicas copy the mistake? Are history, audit, and rollback ready? |
| Ransomware / compromised creds | Are backups permission-isolated with immutable retention? |

### 16.1. Process Crash Differs from Full Host Loss

A process crash can leave the OS page cache and storage intact; host power loss tests sync and write-cache behavior. A test that only restarts the database process **does not prove** survival under sudden power failure.

### 16.2. Replicas Do Not Replace Backups

If an app accidentally drops a collection and replication succeeds, both primary and replicas lose the logical data. Replication improves availability across node failures, yet **does not protect against valid-but-wrong commands**.

### 16.3. Timeouts Do Not Reveal Commit Status

~~~text
Client -> DB: CreateOrder(id=O1001)
DB commits successfully
Network drops before ACK reaches client
Client sees timeout
~~~

Retrying with a fresh ID risks creating two orders. You need **idempotency keys / conditional writes** and the ability to query committed state.

Never assume a timed-out request did not write; and remember a successful request is durable only within its configured write policy.

## 17. Consistency and Durability Are Two Separate Axes

### 17.1. Reads Can Be Stale While New Data Is Already Durable

Suppose:

~~~text
Primary: version 42 committed per write concern
Replica: version 41 lagging
Search:  version 40 not yet refreshed
~~~

A user reading stale data from a replica or search index does not prove version 42 was lost. It can simply be **replication or index lag**.

### 17.2. Reads Can Be Fresh Without Matching Durability

An in-RAM cache immediately serves newly written values. That proves the reader observed current RAM state—not that the write survives host power loss.

### 17.3. Strong Reads Do Not Replace Backups

A linearizable system returns the exact latest state right up until an admin accidentally wipes everything. Strong consistency never creates a restore point from yesterday.

### 17.4. Quorum Is Not Magic

In some replica models, read/write quorum overlap is written:

\[
R + W > N
\]

where $N$ is replica count and $R, W$ are required read/write responses. That expresses **quorum intersection**, which is insufficient alone to conclude all reads are linearizable or all ACKs synced to disk.

Verify version, replica placement, sloppy quorums if any, version-resolution protocols, and ACK semantics. Never substitute an inequality for the product contract.

## 18. Partitions, Shards, Caches, and Read Paths Can Mislead Diagnosis

Two `GET` queries can take completely different paths:

~~~text
GET /orders/O1001
    -> API cache
    -> primary read

GET /orders/search
    -> search index
    -> async projection
~~~

If an API cache holds stale state, seeing old data does not prove the storage engine failed to persist. During shard migrations, query timeouts may stem from routing or load rather than deleted records. If an index misses an entry, the source record may still exist intact.

**Before blaming durability, map the actual read path:**

1. Which endpoint did the client call?
2. Did the API read a cache or the source?
3. Which shard, partition, or index served the query?
4. Which read preference or consistency level was used?
5. Is there an async projection or CDN involved?
6. Did retries or fallbacks produce differing observations?

A test reading solely through a cache cannot prove what resides inside the source's journal or SSTables.

## 19. Checkpoints, Compaction, TTL, and Deletes: Don't Confuse Physical Milestones

### 19.1. Checkpoints

Checkpoints bound WAL replay and establish engine recovery points. Yet checkpoints:

- Are not automatically independent backups.
- Do not prove every replica shares the same checkpoint.
- Do not mean ACKed writes become durable only after checkpointing.
- Can run periodically or under cache pressure, shifting I/O patterns.

### 19.2. Compaction

Compaction reorganizes stored data and prunes obsolete records/versions. Never treat **compaction completion** as a business transaction milestone; engines serve fresh state from unmerged files too.

### 19.3. TTL

TTL is a logical expiration rule, not necessarily a millisecond-exact byte eraser.

~~~text
expiresAt = 10:00
10:00:01 Query stops returning value per TTL
10:05    Cleanup/compaction job may still be running
~~~

Exact behavior differs across Redis, Cassandra, MongoDB TTL indexes, DynamoDB TTL, and search indexes. Never assume identical semantics across all of them.

### 19.4. Deleting and Resurrecting Deleted Data

A tombstone prevents reading an old value while another file or replica still holds it. If tombstones purge before a lagging replica is repaired, deleted data can risk "coming back to life" depending on the algorithm.

Evaluate **retention, repair, compaction, replication, and restores** together. Seeing `DELETE` return success is not proof all copies and backups are wiped.

## 20. Backups, Snapshots, and Point-in-Time Recovery

Database durability and recoverability are related yet distinct requirements.

### 20.1. Snapshots

A snapshot captures state at a point per product/storage mechanics. Verify:

- Is the snapshot consistent at table, cluster, or transaction level?
- Does it include journals/logs required to restore?
- Does filesystem snapshotting coordinate properly with the database?
- How long does creation, shipping, and restoration take?
- Can integrity be verified?

Randomly copying mutable live database files **is not a consistent backup**.

### 20.2. Point-in-Time Recovery (PITR)

PITR pairs snapshots with continuous logs/changes to recover to a target timestamp within a supported window.

~~~text
00:00     Base backup
00:00–12:00  Retained logs/changes
10:35     Operator accidental delete
10:34:59  Target restore point
~~~

PITR works only when properly configured, logs are unbroken, retention has not lapsed, and restore workflows have been tested.

### 20.3. RPO and RTO

**Recovery Point Objective (RPO):** maximum acceptable data loss on recovery.

**Recovery Time Objective (RTO):** target time within which service must resume.

Illustrative hypothetical targets:

~~~text
Official orders:
  RPO = near 0 within defined failure scope
  RTO = 30 minutes

Recommendation cache:
  RPO = full regeneration acceptable
  RTO = a few hours or degraded fallback
~~~

Numbers are illustrative only. With 24-hour snapshots and no supplemental logs, claiming a 5-minute RPO across all failures is indefensible.

### 20.4. Testing Restores Is Part of Verifying Durability

"Backup job success" only proves the backup job reported completion under its contract. **Test restores** to verify:

- Can files be read cleanly?
- Are decryption keys and access permissions available?
- Are engine and schema versions compatible?
- Does recovery meet RTO?
- Do indexes and materialized views rebuild properly?
- Are post-snapshot deletes replayed where needed?

Do not measure only backup size; measure **ability to restore a working, serving system**.

## 21. Verifying Live Configuration: A Concrete Investigation Checklist

### 21.1. Identify the Deployment

Record:

~~~text
Product:
Version/build:
Managed or self-hosted:
Published storage engine (if disclosed):
Driver/SDK version:
Cluster topology:
Region/AZ/rack placement:
Data volume type:
Runtime read/write configuration:
Backup/PITR status:
~~~

### 21.2. Capture the Real Write Path

For each critical use case:

~~~text
Operation: CreateOrder
API/SDK method:
Write concern / consistency level:
Transaction boundary:
Idempotency policy:
Number/location of replicas:
Expected ACK meaning:
Accepted failure model:
Recovery mechanism:
~~~

A cluster may have safe defaults while a library or call site overrides them. Inspect **actual SDK and call-site configurations**, not just cluster dashboards.

### 21.3. Observe Background Activity

Useful signals:

- Journal/WAL/commit-log usage and I/O errors.
- Memtable or write-buffer pressure.
- File/level counts, compaction backlogs, or pending tasks.
- Checkpoint durations, dirty pages, and disk utilization.
- Cache hit/miss rates and evictions.
- Replication lag, quorum failures, and repair status.
- Backup age, restore validation, and log retention.

Never jump straight to "high compaction backlog = guaranteed data loss." It is an operational signal affecting latency, disk headroom, and reads/writes that requires context.

## 22. Inspection Command Examples (Not Configuration Changes)

The commands below illustrate **gathering evidence**; they may require admin privileges or be restricted on managed services. Never alter production configs just to test examples from a lesson.

### 22.1. MongoDB

Examples in `mongosh`:

~~~javascript
db.adminCommand({ buildInfo: 1 });
db.adminCommand({ serverStatus: 1 });
db.adminCommand({ getCmdLineOpts: 1 });
~~~

Check depending on configuration:

- Version and build.
- Storage engine, cache, and journal metrics where exposed.
- Replicas, replication status, and actual write concern.
- Startup and runtime parameters.

Not every account can run every admin command; managed services may hide internal stats. `serverStatus` fields also change across versions and engines.

### 22.2. Cassandra

Common operational commands:

~~~text
nodetool status
nodetool tablestats
nodetool compactionstats
~~~

Cross-check with node/cluster settings:

~~~text
commitlog_sync
replication settings
compaction strategy
gc_grace_seconds
repair schedule
~~~

Never treat a single `nodetool` snapshot as proof of cluster-wide durability; inspect error logs, topology, long-term metrics, and app read/write configs too.

### 22.3. Redis

~~~redis
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET save
CONFIG GET maxmemory-policy
~~~

If `CONFIG` is blocked on a managed service, inspect control-plane parameter groups and vendor docs. Always compare live config and data volume rather than assuming defaults.

### 22.4. DynamoDB

Use supported APIs and control-plane views:

~~~text
DescribeTable
DescribeContinuousBackups
ListBackups
CloudWatch metrics per table/index
~~~

These verify published service, backup, index, and capacity state. **Never reverse-engineer** unconfirmed internal on-disk file structures from them.

### 22.5. Elasticsearch/OpenSearch

Example inspection requests:

~~~http
GET /_cluster/health
GET /_nodes/settings
GET /_cat/segments?v
GET /_cat/indices?v
~~~

Read alongside mappings, index lifecycle policies, refresh settings, translog/flush metrics, and snapshot repository status. Cluster health "green" does not mean newly ACKed records are instantly searchable or all snapshots restore cleanly.

### 22.6. Application-Layer Observability

Beyond database configs, track API-layer metrics:

~~~text
Write ACK duration
Write concern timeouts
Retry counts
Idempotency conflict counts
Read-after-write lag
Replica/read-model lag
Restore test outcomes
Data reconciliation mismatches
~~~

Client timeouts or stale caches can look like storage faults if you inspect only API responses. Distributed tracing across app, driver, and database isolates causes far better.

## 23. Testing Storage Hypotheses Safely

Storage-engine theory is useful only when verified against **actual configured behavior**. Yet pulling power plugs, deleting data files, or disabling journals in production is reckless.

### 23.1. Test Environment

Set up an **isolated** deployment matching production product, version, critical settings, and storage volume type. Use synthetic data with realistic shapes and load:

- Small and large documents.
- Continuous update churn.
- TTLs, deletes, and tombstones.
- Concurrent reads and writes.
- Hot partitions and cache pressure.
- Active indexes and backup jobs.

Testbed results do not override vendor guarantees, especially when managed production clouds include layers you cannot fully replicate locally.

### 23.2. Testing ACKs and Crashes

Conceptual procedure:

1. Write a batch of records with unique IDs and record every **ACKed** request externally.
2. Include in-flight writes whose ACK the client may not have received.
3. Inject a process fault in the isolated testbed per approved procedure.
4. Restart the database per runbook.
5. Read authoritative state and reconcile IDs and versions.
6. Classify missing data, ambiguous ACKs, retries, and duplicates.

**Do not call an un-ACKed record that survived an error.** It may have committed before the response dropped. What matters most is verifying guarantees for **ACKed records within the tested failure model**.

### 23.3. Testing Replication and Failover

In the test environment:

- Write under each supported write concern level.
- Fail one node or partition a link cleanly.
- Verify writer-timeout semantics.
- Reconcile ACKed writes after failover.
- Measure replica lag and time to recover service.

Never extrapolate from surviving a single-node test that the system survives losing a region or losing all replicas simultaneously.

### 23.4. Testing Restores

Create a backup, write new data, simulate an accidental delete, and run restore/PITR in an isolated environment. Measure:

- Recovered data timestamp.
- Recovery duration.
- Missing/divergent records or versions.
- App startup and index rebuilds.
- Post-restore changes or deletes needing replay.

This tests far more than checking "backup succeeded" statuses.

### 23.5. Testing Compaction and TTL

Generate heavy updates and deletes while watching compaction, tombstones, and disk headroom. Observe:

- Does data stop appearing per TTL semantics?
- At which stage does disk usage drop?
- How does read latency shift as compaction backlogs grow?
- Do any records resurrect after replica recovery or reindexing?

Never expect "bytes vanish the instant TTL expires" if the engine makes no such promise.

## 24. Backing Claims with Multi-Layer Evidence

A strong engineering claim follows this structure:

> In cluster X, version Y, operation Z uses write policy P. Per the product contract, ACK means A. Current configuration and topology are B. Fault test F in a matching environment observed C. Therefore the system meets target M **within those conditions**; we lack evidence for out-of-scope failures such as full-region loss.

Contrast that with an overly broad claim:

> This database is NoSQL with a WAL, so it guarantees zero data loss ever.

The second ignores write policies, `fsync`, replication, failure domains, and backups.

### 24.1. Evidence Matrix

| What to prove | Appropriate evidence source | What remains unproven |
|---|---|---|
| Engine in use | Deployment runtime metadata/config | That all writes share identical durability |
| WAL/journaling enabled | Config/runtime status | That logs `fsync` on every ACK |
| Quorum ACK | SDK calls + cluster policy + logs | That replicas sit in independent AZs |
| Immediately readable | Read policy + read-after-write test | That data survives power loss |
| Backups exist | Backup catalog/status | That restores meet RTO |
| Low replica lag | Long-term metrics | That operator deletes are recoverable |
| Healthy compaction | Pending tasks, disk I/O, SST count | That all sensitive bytes are physically wiped |
| Restore succeeds | End-to-end restore drill | That every other failure mode is handled |

### 24.2. Never Rely on a Single Benchmark

A "1 million writes/sec" benchmark might:

- Fit entirely in RAM.
- Use weak write concern.
- Omit secondary indexes, compression, or replication.
- Report average latency instead of p99.
- Stop before compaction backlogs form.
- Skip post-crash verification.

To extrapolate to production, document **load shape, record sizes, indexes, consistency, durability, concurrency, and run duration**. High speed under an unsafe write policy never proves a durable policy runs equally fast.

## 25. Scenario 1: Product Price Cache vs. Order Source

Architecture:

~~~text
Product DB -> Price cache (Redis) -> Catalog API
                             |
                             v
                         UI display

Checkout API -> Authoritative Product/Order source
~~~

The Redis cache may disable persistence because data is regenerable. If a Redis restart wipes the cache, the system reloads from source. This is sound **provided**:

- Cache misses are handled cleanly.
- The source handles cache-warming spikes.
- Checkout reads authoritative prices from the source rather than billing purely from stale cache.
- Retry caps and cache-stampede protections exist.

**Right conclusion:** "Cache loss does not lose authoritative business data."

**Wrong conclusion:** "Redis isn't durable so the whole ordering platform risks losing orders." Order durability depends on the order source and write flow, not the cache.

## 26. Scenario 2: Inventory Counts and ACK Guarantees

A warehouse has one unit left. Two concurrent requests arrive:

~~~text
Client A: reserve 1
Client B: reserve 1
~~~

If both read cached `available=1` and write to separate places without arbitration, the system oversells even if every write persists durably.

Distinguish:

- **Atomicity/concurrency:** who wins the right to reserve the last unit?
- **Durability:** once reserved, does the record survive required failures?
- **Consistency:** via which read paths do others see the updated state?
- **Recovery:** if the source corrupts or deletes by mistake, how are reservations reconciled?

A fast, durable storage engine does not automatically enforce cross-writer invariants. Use conditional writes, transactions, quota allocations, or proper arbitration.

## 27. Scenario 3: Migrating to a Different Engine

A team migrates from a document store to an LSM-based database assuming:

> LSM optimizes writes, so we can move the whole workload unchanged.

Yet the current application runs:

- Multi-field range queries.
- Large document updates with many secondary indexes.
- Single-record lookups across varied filters.
- Missing-field status queries.
- Multi-document transactions.

The target engine may have **different query capabilities, transaction boundaries, and key layouts**. Even when sequential writes excel, misaligned access patterns inflate read amplification, scans, and compaction pressure.

Before migrating:

1. Inventory every query and invariant.
2. Design target keys and indexes.
3. Verify write acknowledgment and transaction semantics.
4. Simulate workloads with updates, deletes, TTLs, ranges, and hot keys.
5. Plan backfills, dual-reads/reconciliation, and rollbacks.
6. Test restores and failovers on the target.

**Never infer behavior from a physical structure name before verifying the real API and data model.**

## 28. Scenario 4: App Reports "Saved" Yet Restart Loses Data

Sequence:

~~~text
1. App writes key and receives success.
2. App reads key back and sees new value.
3. Host restarts unexpectedly.
4. Key disappears.
~~~

Several distinct hypotheses exist:

- Store kept keys purely in RAM with persistence disabled.
- Persistence was on, yet ACK did not wait for the sync level needed for that failure.
- Data volume was ephemeral and not preserved across restarts/recreates.
- Data lived on an old primary, and failover promoted a lagging node.
- TTL or eviction removed the key.
- App read/wrote the wrong namespace, region, or cluster after restart.
- A cleanup job or migration altered the key.

Never jump straight to "database bug" or "WAL broke." Check **namespaces, storage policies, volume lifecycles, TTL/eviction, replication, audits, and ACK settings** systematically with evidence.

## 29. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "NoSQL has no transactions." | Each product defines its own atomicity/transaction scope; check API/version. |
| "With a WAL, writes can never be lost." | WAL is one component; check sync, failure model, replicas, and backups. |
| "Write succeeded means it's in an SSTable." | ACK can happen before flush/compaction; logs handle crash recovery. |
| "Reads must wait for compaction to finish." | Many LSM engines read memtables and uncompacted SSTables directly. |
| "B-trees always read fast; LSM always writes fast." | Depends on workload, tuning, caches, disks, indexes, and background load. |
| "Replicas equal backups." | Replication propagates accidental deletes and bad writes too. |
| "`QUORUM` equals `fsync` on all replicas." | Quorum governs protocol ACKs; disk sync is a separate question. |
| "Surviving single-node loss means surviving region loss." | Failure domains and replication topologies differ. |
| "Redis always loses all data on restart." | Depends on RDB/AOF, volumes, and failure timing. |
| "Enabling AOF means zero data loss." | Check `appendfsync`, power loss, replication, and failure modes. |
| "Strong reads prove writes are durable." | Read freshness and crash survival are independent. |
| "Expired TTL means bytes are wiped." | Logical expiration/visibility differs from physical reclamation. |
| "Search ACK means queries find it immediately." | Account for refresh intervals and read consistency. |
| "Managed services definitely use engine X internally." | Never guess unpublished internals without evidence. |
| "Backup succeeded means recovery works." | Must test restores, versions/schemas/keys, and RTO. |
| "Client timeout means the write failed." | Commit may have succeeded while ACK dropped; use idempotency. |
| "Fast scans on tiny test data prove production readiness." | Test realistic workloads, consistency, data sizes, and faults. |

## 30. Decision Process for a New NoSQL System

### Step 1 — Identify What Needs Protection

Classify data:

- Regenerable caches.
- Sessions with acceptable loss bounds.
- Telemetry events requiring SLA retention.
- Orders, payments, or ledgers with strict invariants and tight RPO.
- Sensitive records with dedicated deletion and retention rules.

Never apply one system-wide durability number when data classes carry different risks.

### Step 2 — Identify the Exact Product and Storage Engine

Document version/build, managed vs. self-hosted, vendor-published storage engine, replication topology, volume types, and data placement.

### Step 3 — Define Write/Read Semantics

For each critical endpoint, specify:

~~~text
Write policy:
Read policy:
What ACK guarantees:
Transaction/atomic boundary:
Idempotency behavior:
Recovery behavior on timeout:
~~~

### Step 4 — Trace the Write Path

Locate logs/journals, memory buffers, flushes/checkpoints, compaction, and replication. Do not invent unpublished layers for managed services; rely on API contracts and published metrics.

### Step 5 — Build a Failure Matrix

Evaluate process crashes, host loss, disk loss, AZ/region outages, network partitions, and accidental deletes. State exactly how far each is tolerated.

### Step 6 — Choose RPO/RTO and Backup Design

Specify recovery targets, snapshot cadence, log retention, backup permission isolation, and restore workflows.

### Step 7 — Benchmark Under the Real Policy

Measure p50/p95/p99 latency, throughput, compaction backlogs, disk pressure, caching, and replication lag under actual write concern/durability. Never compare an unsafe write benchmark against a durable one to declare one engine faster.

### Step 8 — Inject Controlled Faults

In authorized test environments only: process crashes, replica failures, timeouts, restores, and reindexing. Separate ACKed writes, ambiguous writes, and retries carefully.

### Step 9 — Build Observability and Runbooks

Track WAL/journal errors, disk pressure, replica lag, backup freshness, restore drills, query lag, and data reconciliation. Document playbooks for both data loss and stale reads while source data remains intact.

### Step 10 — State Conclusions with Explicit Scope

Tie every claim to **version + configuration + operation + failure model + evidence**, never merely a database name or a single benchmark chart.

## 31. Hands-On Exercises

### Exercise 1: Classifying Claims

Evaluate these statements:

1. "The DB uses SSTables, so every ACKed write is already in an SSTable."
2. "The DB has three replicas, so no backups are needed."
3. "A search read missing a new record may be caused by index lag."
4. "To assess power-loss risk, you must inspect `fsync` policy and storage layers."

**Question:** which claims are well-founded?

**Hint:** (3) and (4) are grounded. (1) ignores WAL/memtable/flush; (2) ignores accidental deletes and correlated failure domains.

### Exercise 2: LSM Write Path

An engine writes to a WAL and memtable, then flushes to SSTables.

**Question:** why can data be read before flushing? Why does not yet being flushed not automatically mean a write is lost on crash?

**Hint:** readers inspect the memtable; the WAL can recover unflushed writes after crashes per configured durability.

### Exercise 3: Distinguishing ACK and Replica Lag

Primary persists version 12 per policy. Secondary sits at version 11 and the search index at version 10.

**Question:** does reading version 11 from the secondary prove version 12 was lost?

**Hint:** no. Separate read-path lag from source write durability and inspect read/write concern settings.

### Exercise 4: Redis and Source Data

An app uses Redis purely as a product cache with infrequent RDB snapshots and no AOF. A Redis restart drops several keys.

**Question:** is restoring every key from a Redis backup mandatory?

**Hint:** not necessarily if the cache regenerates cleanly from an authoritative source with miss handling and warming capacity. If Redis were the sole source, reconsider that policy.

### Exercise 5: Cassandra `QUORUM`

A cluster has RF=3 and writes with `QUORUM`.

**Question:** can you conclude two replicas `fsync`ed data to disk prior to ACK?

**Hint:** no. Check commit-log sync mode, ACK rules, topology, and version. Quorum and local persistence are separate questions.

### Exercise 6: Crash Test with Lost ACK

Client sends `CreateOrder`, times out without a response while the DB committed, and retries with a new `orderId`.

**Question:** what bug occurs, and how do you prevent it?

**Hint:** duplicate orders. Use idempotency keys, unique/conditional writes, and prior-request status checks before retrying.

### Exercise 7: TTL and Physical Bytes

A session TTL expires at 10:00; a query at 10:01 does not return it. Disk usage has not dropped yet.

**Question:** does that prove the engine's delete failed?

**Hint:** no. Logical expiration/visibility and physical reclamation differ in timing; inspect TTL, tombstones, compaction, and eviction mechanics.

### Exercise 8: Backups and RPO

A system snapshots every 12 hours with no log/PITR backups, yet product requires at most 5-minute RPO if the entire data volume is lost.

**Question:** does the setup meet the requirement?

**Hint:** no. Relying solely on 12-hour snapshots risks losing nearly 12 hours of writes; add continuous protection and test restores.

### Exercise 9: Apples-to-Oranges Benchmarks

System A benchmarks single-node ACKs without sync; System B writes to a majority with journal sync. System A achieves double the throughput.

**Question:** does this prove Engine A is better for payments?

**Hint:** no. The benchmarks test unequal durability and consistency contracts. Normalize failure models, write policies, workloads, and tail latencies.

### Exercise 10: Reindexing After Restore

Document A123 was created at 09:00 and deleted at 10:00, yet a 09:30 backup is restored and the search index is rebuilt.

**Question:** what risk arises?

**Hint:** A123 can resurrect unless post-backup deletes replay. Keep delete logs/tombstones, proper restore workflows, and pre-cutover verification.

### Exercise 11: MongoDB Write Concern

An app uses different write concerns between order creation and analytics endpoints. Operations only checked cluster replica-set defaults.

**Question:** why is that insufficient to prove `CreateOrder` durability?

**Hint:** individual operations/drivers can override write concern. Inspect the actual call path, transaction scope, journaling, deployment, and test the exact endpoint.

### Exercise 12: Opaque Managed Services

A team wants to state in architecture docs that DynamoDB definitely uses SSTable format X and therefore has compaction delay Y.

**Question:** should that claim go into architecture documentation?

**Hint:** not if implementation details are unpublished/unverified. Rely on published API contracts, features, and metrics; mark internal hypotheses clearly only when backed by evidence.

### Exercise 13: Building a Failure Matrix

Pick an ordering database and fill in:

| Failure | ACKed write state | Readable? | Recoverable? | Required evidence |
|---|---|---|---|---|
| Database process crash | ? | ? | ? | ? |
| Single replica death | ? | ? | ? | ? |
| Availability zone loss | ? | ? | ? | ? |
| Accidental collection delete | ? | ? | ? | ? |
| Restore from old backup | ? | ? | ? | ? |

**Hint:** never fill cells from "general NoSQL trivia." Ground every answer in your chosen deployment's topology, write policy, storage settings, backup/PITR, and controlled tests.

## 32. Conclusion

**You cannot deduce a NoSQL database's durability, performance, or recovery behavior from its data-model label alone.** Always verify **the actual storage engine, write path, WAL/journal, memory buffering, flushes/checkpoints, compaction, replica topology, write/read policies, storage hardware, and backup/restore capabilities**.

LSM families explain memtables, SSTables, tombstones, and compaction; B-tree families explain pages, caches, and checkpoints. Yet those structures are only **part** of the system. Cassandra, MongoDB, Redis, RocksDB, DynamoDB, and Elasticsearch all differ in APIs, write scope, replication, persistence, and operations; managed services often keep on-disk internals opaque.

Before making any claim like "this write is safe," "the delete is complete," or "this engine is faster," specify **which system and version, which configuration, which operation, which failure model, and what evidence**. Sound engineering goes beyond explaining storage diagrams—it **verifies ACKs, monitors recovery, drills backups/restores, and protects business invariants** under real-world failure models.
