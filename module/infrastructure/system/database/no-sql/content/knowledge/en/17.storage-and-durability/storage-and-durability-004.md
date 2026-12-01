# Write Buffers, Memtables, and Durable Data on Storage Devices

When an application writes a document to a NoSQL database and receives a "success" response, the critical question is: **where does the data live, and what happens if the server loses power immediately afterward?**

Many storage systems optimize write speed by **buffering operations in memory**. Instead of immediately updating scattered disk locations, they append sequentially to a **write-ahead log (WAL)** or **commit log**, update a **memtable**, and later move data into long-term storage files in the background. Some engines use an **LSM-tree** (*Log-Structured Merge-tree*) architecture; others use B-trees, journals, checkpoints, and caches differently.

Distinguish three concepts:

1. **Write visibility on read:** does a query return the new value?
2. **Write acknowledgment:** has the database met the criteria to reply to the client?
3. **Write durability:** after a modeled failure, can the data be recovered?

These three are related, yet **they are not the same concept**. For example, a value can sit in the memtable and be visible to queries, yet if the corresponding log record has not been synced to stable storage, a power outage can make that value disappear.

This lesson traces the write path from application to storage device, explaining write buffers, WAL, memtables, SSTables, flushes, compaction, and checkpoints, then connects these ideas to Cassandra, RocksDB, Redis, and MongoDB WiredTiger.

## 1. Why Don't Databases Write Every Change Directly to the Main Data File?

Suppose a system ingests 30,000 device events per second. If every event had to immediately update a structure scattered across disk, the work could involve:

- Locating the target record or page to modify.
- Reading/writing data pages and index pages.
- Writing recovery metadata to avoid corruption on mid-operation failure.
- Syncing changes to satisfy durability requirements.
- Handling many concurrent writers.
- Managing space allocation, compression, and fragmentation.

Random updates (*random writes*) can be costlier than sequential writes, especially under unfavorable storage, filesystem, and workload conditions. Therefore, many systems follow a pattern:

**Sequential log write → in-RAM structure update → batched, organized background file writes.**

This idea does not mean every NoSQL database has a memtable. It is especially characteristic of **LSM-based** engines such as Cassandra and RocksDB. For MongoDB WiredTiger, you must speak in terms of **cache, journal, and checkpoints** per its own architecture rather than calling every buffer a memtable.

### Goals of Write Buffering

| Goal | How buffering helps | Trade-off |
| --- | --- | --- |
| Reduce random writes | Batches many changes into blocks/files | Must handle RAM filling up |
| Increase throughput | Reduces per-operation overhead | Must manage write pressure |
| Lower latency | Some writes can be ACKed before main data files update | Durability depends on logs and sync policy |
| Reduce disk reads for recent data | Recent data sits in RAM | Consumes RAM, needs index structures |
| Support recovery | WAL records changes not yet in durable files | Log must be protected and replayed accurately |

**High speed does not create durability by itself.** A larger buffer without proper log guarantees can increase the amount of data lost during a failure.

## 2. What Is a Write Buffer?

**Write buffer** is a broad term for a memory region or mechanism used to accumulate write work before passing it to the next tier. In a data system, it can appear at many layers:

~~~text
Application
    |
    | client-side batch/queue
    v
Driver and network
    |
    | request reaches database
    v
Storage engine
    |                         |
    +--> WAL/commit log       +--> Memtable / cache / write buffer
    |                         |
    v                         v
Operating system: page cache, I/O buffers
    |
    v
Filesystem / block layer
    |
    v
SSD / HDD / storage device
    |
    v
Durable data per device and system guarantees
~~~

Do not call all of these layers a **memtable**.

- **Client-side batching** may simply be a list of unsent requests.
- **Network buffers** may hold bytes sent but not yet acknowledged by the server.
- **Storage engine write buffers** manage state, sorting, or accumulation of mutations.
- **OS page cache** may hold file data written via system calls but not yet flushed to the device.
- **SSD internal caches** may have volatile/non-volatile behavior and must honor flush commands.

Knowing only that "data reached RAM" does **not tell you** whether it survives a process crash, OS crash, or power loss.

### Process Crash, OS Crash, and Device Loss Differ

| Failure | Example | Where can data still reside? |
| --- | --- | --- |
| **Process crash** | Database process dies, OS keeps running | OS cache and already-written bytes may survive |
| **OS crash** | Kernel panic or abnormal reboot | Unpersisted RAM/OS cache contents can be lost |
| **Power loss** | Server loses electrical power | Volatile OS/device caches can be lost |
| **Device loss** | SSD fails and becomes unreadable | Data on that device may be lost even after `fsync` |
| **Node/zone loss** | Host or data center becomes unreachable | Requires replication and broader recovery strategy |

**Durability must always be tied to a failure model.** A successful `fsync` protects against certain crashes when the storage stack honors its contract, yet cannot preserve data if the entire physical device is destroyed.

## 3. What Is a Memtable?

A **memtable** (*memory table*) is an in-RAM data structure storing recent updates, typically organized by key to support efficient reads and lookups before updates move into storage files.

In an LSM system, a memtable typically:

1. Receives new writes after or alongside logging, per engine flow.
2. Maintains a key-based lookup structure, usually sorted, representing versions/tombstones as needed.
3. Serves read queries for recent data not yet in SSTables.
4. Transitions to **immutable** state once it reaches a threshold or policy trigger.
5. Gets **flushed** into one or more data files on the storage device.
6. After flush and metadata updates complete safely, allows reclaiming WAL portions no longer needed for recovery.

Simple diagram:

~~~text
                        NEW WRITE
                          |
                          v
                   WAL / COMMIT LOG
                          |
                          v
                  Mutable memtable
                          |
             Reaches threshold / flush trigger
                          |
                          v
                 Immutable memtable
                          |
                    Background flush
                          |
                          v
                    New SSTable
                          |
                 Background compaction
                          |
                          v
                 Merged SSTables
~~~

A memtable is **not an in-memory SQL table**. It is an internal storage engine structure. Depending on the product, a memtable may be implemented using a skip list, tree, hash structure, or another design.

### What Does a Memtable Typically Hold?

Suppose a key–value store receives:

~~~text
PUT user:01 -> "ACTIVE"
PUT user:02 -> "PENDING"
PUT user:01 -> "SUSPENDED"
DELETE user:02
~~~

A logical representation to understand the memtable:

~~~text
user:01 -> SUSPENDED, sequence=3
user:02 -> TOMBSTONE, sequence=4
~~~

Actual entries may retain multiple versions for MVCC/snapshot purposes rather than only the final value. A **tombstone** represents logical deletion so older values in uncompacted files **do not resurface**.

The memtable serves **live reads and writes**; the WAL serves **recovery when RAM is lost**. Those are two distinct roles, even though they work together.

## 4. WAL / Commit Log: Writing Ahead for Recoverability

A **Write-Ahead Log (WAL)** is a log recording required changes **before data is considered durably applied under contract**. In many LSM engines, an update is appended to the WAL and applied to the memtable; when the process or host restarts after a crash, the log is replayed to reconstruct unflushed changes.

Visualizing a write:

~~~text
PUT key=order:17, value=PAID

1. Receive request
2. Validate syntax/constraints
3. Write record to WAL
4. Update memtable
5. Sync log to storage device if policy requires
6. Acknowledge client once conditions are met
7. In background: flush memtable to SSTable
~~~

**Exact step ordering and acknowledgment timing depend on engine, configuration, batching, and concurrency.** This diagram only illustrates logical components, not a fixed protocol across all NoSQL systems.

### 4.1. Writing to the Log Is Not Automatically Durable

There are distinct levels:

- **Appended to process buffer:** data still sits in application memory.
- **System `write()` accepted by OS:** bytes may only be in the **OS page cache**, vulnerable to OS crash/power loss.
- **`fsync`/`fdatasync` (or equivalent) requested and returned:** the platform was asked to push relevant contents to durable storage per contract.
- **Device confirms persistence:** still depends on firmware, caches, and hardware honoring flush commands.

Therefore, these two statements are **not synonymous**:

> "The WAL was written with a `write` call."

> "The WAL is confirmed durable under this configuration's power-loss failure model."

When assessing durability, check the exact **log sync mode** and when the database returns acknowledgment.

### 4.2. Logs Usually Store Extra Metadata

A conceptual entry:

~~~json
{
  "sequenceNumber": 1042,
  "operation": "PUT",
  "key": "order:17",
  "value": "PAID",
  "checksum": "illustrative-checksum"
}
~~~

This is a pedagogical representation, not the wire format of RocksDB or Cassandra.

Real systems use sequence numbers, checksums, record lengths, batch/transaction markers, and other metadata to:

- Detect truncated or corrupted records.
- Identify operation/batch boundaries.
- Replay in proper order.
- Avoid double-applying updates already in durable files.
- Determine which logs can be reclaimed.

**A log containing raw SQL strings or plain key/value text is not enough** for safe crash recovery.

## 5. Write Path of an LSM-Based Store

A simplified model:

~~~mermaid
flowchart TD
    A[Client PUT] --> B[Validate / assign sequence]
    B --> C[Append WAL]
    C --> D[Update memtable]
    D --> E{Durability policy}
    E -->|Sync required| F[Wait for durable log sync]
    E -->|Async policy| G[May acknowledge earlier]
    F --> H[Acknowledge]
    G --> H
    D --> I[Memtable reaches flush threshold]
    I --> J[Freeze immutable memtable]
    J --> K[Flush to SSTable]
    K --> L[Publish file metadata safely]
    L --> M[Retire obsolete WAL segments]
    K --> N[Compaction later]
~~~

The branches explain mechanics and do not imply every product uses the same algorithm, lock ordering, or acknowledgment behavior.

### 5.1. When Does the Client Receive "Success"?

There is no single universal point across all NoSQL systems. A system may reply when:

- The write is in the memtable and log buffer under async mode.
- The WAL has been synced under sync mode.
- A set of replicas or a quorum has acknowledged per consistency/write concern.
- A transaction has committed under chosen rules.

**Flushing the memtable to an SSTable is not required before acknowledging every write** in typical LSM engines. Waiting for a flush on every write would sacrifice much of the memtable's batching benefit.

At the same time, **acknowledging before the log is fsynced** may fit workloads that accept losing very recent writes, while failing workloads requiring immediate durable commits.

### 5.2. How Is Recent Data Read?

A query `GET order:17` may check:

1. The active mutable memtable.
2. Immutable memtables not yet finished flushing.
3. SSTables across storage levels, using appropriate indexes/filters.
4. Versions/tombstones to resolve current state.

The database must preserve **version semantics and consistency** even when the same key appears in RAM and multiple SSTables.

Never assume "unflushed data cannot be read." The memtable itself is a primary read source in many LSM engines.

## 6. Flush: Turning a Memtable into Durable Files

**Memtable flush** is the process of writing the contents of a memtable—typically after freezing it as immutable—into storage files such as **SSTables** (*Sorted String Tables*).

An SSTable is usually written in key-sorted order and is not modified in place on every `PUT`. It may include indexes, filters, metadata, and checksums to serve queries.

~~~text
Mutable memtable
  key a -> v3
  key b -> v1
  key c -> tombstone
        |
        | freeze
        v
Immutable memtable
        |
        | flush
        v
SSTable-001.sst  (sorted by key)
  a : v3
  b : v1
  c : tombstone
~~~

### 6.1. Flushing Is More Than Calling One File-Write Function

To be **recovery-safe**, the storage system must manage:

- The new data file and its contents.
- Syncing file contents per durability policy.
- Metadata specifying which files belong to the valid dataset.
- Ordering of metadata publication, rename/manifest updates, and directory syncs where needed.
- Handling incomplete or orphan files after a crash.
- The relationship between the new file and still-needed WAL segments.

Therefore, "wrote an SSTable" and "the SSTable is safely attached to post-crash database state" are two separate conceptual steps.

**Recovery must never trust an unpublished file** simply because it exists in a directory.

### 6.2. Why Use Immutable Memtables?

When a memtable reaches its threshold:

~~~text
Memtable A (immutable) -> flushing
Memtable B (mutable)   -> continues accepting new writes
~~~

This lets the system keep ingesting writes while older memory drains to storage. However, if flushing lags behind write rate, pending immutable memtables or write buffers accumulate, causing **write stalls** or memory pressure.

Do not assume RAM can grow infinitely to mask a slow storage device.

## 7. Compaction: Reorganizing Files, Not "First-Time Persistence"

Over time, flushes produce many SSTables. One key may have multiple versions:

~~~text
Newer SSTable:
  user:01 -> SUSPENDED
  user:03 -> ACTIVE

Older SSTable:
  user:01 -> ACTIVE
  user:02 -> PENDING
~~~

**Compaction** reads eligible files, merges them per engine policy, drops or retains versions/tombstones by rule, and writes better-organized files.

~~~text
SSTable A ----+
              +--> Compaction --> SSTable C
SSTable B ----+
~~~

Compaction helps:

- Reduce the number of files consulted during reads.
- Remove duplicate old versions when allowed.
- Organize data into target levels/groups.
- Process tombstones and history safely.
- Balance read, write, and space costs.

**Compaction is not a step awaited before acknowledging every PUT.** Data may already be durable in the WAL or earlier SSTables.

### 7.1. Write Amplification and Compaction

A single logical record may be written:

1. To the WAL.
2. To an SSTable on flush.
3. To other SSTables during compaction.
4. To replicas in a distributed system.

Total physical bytes written can be **much larger** than new application data—a phenomenon called **write amplification**. Its magnitude depends on compaction strategy, level count, update distribution, key/value sizes, and workload.

That is why **sequential writes are typically fast**, yet an LSM system can still consume substantial disk bandwidth, I/O, and CPU due to background compaction.

## 8. How Do Flush, `fsync`, and Checkpoint Differ?

| Term | Question it answers | Not synonymous with |
| --- | --- | --- |
| **Flush memtable** | Moves in-RAM data into SSTable/storage files | Not necessarily tied to per-write acknowledgment |
| **Flush I/O buffer** | Pushes bytes from one buffer layer to the next | Not automatically durable if volatile caches remain |
| **`fsync`/`fdatasync`** | Requests file sync to storage per OS/storage contract | Does not protect against total device destruction |
| **Checkpoint** | Marks a recoverable consistent state, bounding WAL replay | Not always the same as an LSM memtable flush |
| **Compaction** | Merges/reorganizes SSTables, cleans versions/tombstones | Not the initial WAL write |
| **Snapshot** | Logical/physical point-in-time capture per product mechanics | Does not guarantee independent backup or cross-system sync |
| **Replication** | Keeps data on multiple nodes/copies | Does not replace log sync if replicas can also lose data |

In particular, the word `flush` in different APIs can carry **different semantics**. A RocksDB flush API and a filesystem cache flush do not guarantee the same conditions.

## 9. What Happens When a Failure Strikes at Each Point?

Suppose we issue:

~~~text
PUT k = "v2"
~~~

In an LSM model with a WAL, examine these conceptual failure points:

| Failure point | What exists? | Recoverability under appropriate assumptions |
| --- | --- | --- |
| **Before WAL receives write** | No valid log record yet | No evidence to recover `v2` |
| **After append to OS cache, before sync** | WAL may still reside only in OS RAM | Process crash may preserve it; OS/power crash may lose it |
| **After WAL sync and memtable update** | Log is durable per configuration | Can replay `v2` after crash even without SSTable flush |
| **During memtable flush** | Incomplete or unpublished SSTable may exist | Recovery must use valid WAL/metadata, ignoring partial files |
| **After SSTable is durably published** | `v2` is recoverable from data files | Old WAL may be retired under safety rules |
| **During compaction** | New and old files are in transition | Engine must preserve consistent state across crash |
| **After total device failure** | Files on that device are lost | Requires replicas/backups outside device failure domain |

This table assumes the system handles logs/metadata properly and hardware honors sync contracts. **There are no absolute guarantees** against all hardware or operational failures.

### 9.1. "Client Receives Success" Must Map to This Table

If the engine enforces **WAL sync before acknowledgment**, the ack boundary aligns with durable log persistence. If the engine uses **async WAL**, clients can receive success when data still lives only in RAM/OS cache.

In operations, verify:

- Default sync mode.
- Which operations can override it.
- When acknowledgment returns.
- Which replicas must confirm.
- Whether transactions or group commit are used.
- The failure model promised by product documentation.

The same engine under different settings can provide **different durability contracts**.

## 10. Recovery: Replaying the WAL After Startup

A scenario:

~~~text
Disk:
  SSTable-001 has order:01 = PENDING
  WAL has PUT order:01 = PAID (durable)

RAM before crash:
  memtable order:01 = PAID

Crash wipes RAM
        |
        v
Restart:
  1. Read valid metadata and SSTables
  2. Identify WAL records still needing replay
  3. Validate records/checksums/sequences
  4. Apply changes not yet reflected in durable state
  5. Restore order:01 = PAID
~~~

The WAL must be replayed **according to engine rules**: handling complete records, batch boundaries, sequences, transactions, and tombstones. A truncated log record must never be arbitrarily treated as a valid operation.

### 10.1. Why Can Old WAL Segments Be Deleted?

Once a subset of data is safely flushed into SSTables and metadata is durably published, WAL segments containing **only operations belonging to that subset** may no longer be needed for recovery.

However, if a WAL segment holds records for **multiple memtables, column families, or tables**, you cannot delete that segment merely because one memtable flushed; you must account for all data the segment still covers.

### 10.2. Recovery Can Take Time

If the log needing replay is very long, post-crash startup can take substantial time. That concerns **Recovery Time Objective (RTO)**, distinct from **Recovery Point Objective (RPO)** regarding acceptable data loss.

- **Tight RPO:** may require frequent durable syncs and appropriate replication.
- **Tight RTO:** may require regular checkpoints/flushes, bounded log lengths, and fast recovery procedures.

A system can recover **without losing committed data** yet still take too long to reopen service.

## 11. Mental Exercise: Three Write Modes in an LSM Engine

Compare three policies for the same key/value write workload:

| Policy | WAL | Sync log before ack? | Strength | Risk |
| --- | --- | --- | --- | --- |
| **A: WAL + sync** | Yes | Yes, per chosen API/policy | Stronger durability contract across crashes | Sync overhead |
| **B: WAL + async** | Yes | Not mandatory per write | Potentially higher throughput / lower latency | Most recent writes can be lost on OS/power crash |
| **C: Disable WAL** | No | No WAL for those writes | Avoids log overhead | Unflushed data can be lost completely on crash |

**Warning:** Policy C is only suitable for regenerable data, fault-tolerant bulk imports, or workloads where losing individual updates is acceptable. Never use it for orders or ledgers just to win a benchmark.

Policy A does not replace backups and replication; it primarily protects data on the **current device** against crashes within the system's scope.

## 12. RocksDB Java Example: `WriteOptions` and WAL

RocksDB is an embedded LSM-based key–value storage engine library. The Java snippet below illustrates **writing with the WAL enabled and sync requested**.

It requires a compatible `org.rocksdb:rocksdbjni` dependency for your runtime and OS. The example does not implement a server application, replication, or distributed transactions.

~~~java
import org.rocksdb.Options;
import org.rocksdb.RocksDB;
import org.rocksdb.RocksDBException;
import org.rocksdb.WriteOptions;

import java.nio.charset.StandardCharsets;

public class RocksDbDurabilityExample {
    static {
        RocksDB.loadLibrary();
    }

    private static byte[] bytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws RocksDBException {
        String path = "./rocksdb-durability-lab";

        try (
            Options options = new Options().setCreateIfMissing(true);
            WriteOptions writeOptions = new WriteOptions()
                .setDisableWAL(false)
                .setSync(true);
            RocksDB db = RocksDB.open(options, path)
        ) {
            if (args.length > 0 && args[0].equals("write")) {
                db.put(
                    writeOptions,
                    bytes("order:01"),
                    bytes("PAID")
                );
                System.out.println("Write returned successfully.");
            } else {
                byte[] value = db.get(bytes("order:01"));
                System.out.println(
                    value == null
                        ? "Not found"
                        : new String(value, StandardCharsets.UTF_8)
                );
            }
        }
    }
}
~~~

Run the program with `write` to create the record, then reopen without arguments to read from the same directory. This shows **the value persists across a clean close and reopen**, yet **does not prove power-loss behavior**, because closing the database cleanly can flush and tidy resources automatically.

### 12.1. Meaning of the Two Key Options

~~~java
new WriteOptions()
    .setDisableWAL(false)
    .setSync(true);
~~~

- `setDisableWAL(false)`: keeps the WAL enabled for writes using this `WriteOptions`.
- `setSync(true)`: requests log synchronization on the write path per RocksDB semantics; suitable for experiments requiring stronger durability verification.

Changing to `setSync(false)` allows acknowledged writes whose logs are not yet durably synced prior to a power/OS crash. Setting `setDisableWAL(true)` allows memtable data not yet flushed to be lost on failure.

Experiments verifying crash durability must run in a **controlled, disposable environment** capable of simulating abrupt termination or power loss at the appropriate layer. **Never intentionally kill or cut power to environments holding real data.**

### 12.2. RocksDB `WriteBatch` Does Not Change Durability by Itself

RocksDB provides `WriteBatch` to group changes and apply them under engine batch semantics. However, **durability still depends on the WAL and `WriteOptions`**. Grouping multiple mutations does not answer "was `fsync` called?"

When multiple records must change together within a single RocksDB instance, read the exact atomic batch guarantees of your RocksDB version. If the application also writes to external systems, local atomic batches do not span those systems.

## 13. Cassandra: Commit Log, Memtable, and SSTable

Cassandra is a prominent example of an **LSM-oriented** design in a distributed database.

### 13.1. Conceptual Write Path

~~~text
Client sends mutation
          |
          v
Coordinator sends to replicas per topology
          |
          v
On each replica:
    +------------------+
    | Commit log       | <- recovery log
    +------------------+
             |
             v
    +------------------+
    | Memtable         | <- in-RAM state
    +------------------+
             |
         background flush
             v
    +------------------+
    | SSTables         | <- durable files
    +------------------+
             |
         background compaction
             v
    +------------------+
    | Merged SSTables  |
    +------------------+
~~~

The commit log recovers mutations not yet safely stored in SSTables. Memtables organize recent writes; SSTables store flushed data. Reads may combine memtables and multiple SSTables, applying timestamps/tombstones and consistency rules.

### 13.2. Commit Log Synchronization

Cassandra exposes commit log sync settings, typically offering approaches such as **periodic** and **batch** depending on version:

- **Periodic:** optimizes throughput with interval syncs; leaves a risk window for recent unsynced writes under corresponding crashes.
- **Batch:** coordinates syncs with batches of writes per supported policy; affects both latency and durability.

Never equate `CONSISTENCY QUORUM` with "every replica fsynced every mutation." Consistency level mainly governs **replica acknowledgment rules under the distributed protocol**, whereas each replica's commit log sync mode is a separate configuration layer.

### 13.3. Flush Is Not the Only Step Governing Acknowledged Writes

A replica can acknowledge a write per configuration before its memtable flushes to SSTables. If the commit log is durable enough per policy, losing RAM can still be recovered from the log.

Conversely, if the log is not yet durable and all involved replicas lose power simultaneously, having the value in a memtable **does not guarantee** survival after restart.

### 13.4. Commit Log Segment Recycling

Once a memtable flushes safely, commit log segments holding no remaining un-flushed mutations needed for recovery can be freed or recycled. For segments spanning multiple tables/memtables, reclamation timing depends on all associated data.

This is why flushing and commit log management are tightly coupled, even though they are **not the same operation**.

## 14. Redis: Memory, AOF, and RDB Are Not an LSM Memtable

Redis typically keeps primary data structures in RAM. When persistence is needed, familiar mechanisms are:

- **RDB snapshots:** point-in-time captures per policy.
- **AOF (Append Only File):** logs mutating commands for reconstruction, with its own sync policy.
- Configurations can combine both mechanisms.

Redis should not be described simply as "memtable flushing to SSTables," because that is **not its storage engine write path**.

### 14.1. Three Persistence Scenarios

| Configuration/concept | Key takeaway |
| --- | --- |
| Redis RAM-only, no persistence | Data can be lost on restart/crash |
| Periodic RDB snapshots | Changes after the last snapshot may not be saved |
| AOF with fsync modes | Potential data loss window depends on sync policy and failure type |

An AOF `everysec` policy trades durability window for higher throughput compared to per-write sync; a **recent data-loss window** still exists on crash. Never interpret `everysec` as an absolute guarantee that under all conditions at most exactly one second can be lost.

### 14.2. A Readable Value Is Not Necessarily in a Snapshot

~~~text
SET order:01 PAID
  -> Redis RAM updates
  -> GET order:01 returns PAID
  -> RDB snapshot has not run yet
  -> server crashes
~~~

Relying only on an older snapshot means the new value can be lost on restart. This clearly shows **visibility differs from durability**.

When Redis serves as a cache reconstructible from a source database, losing part of the cache need not corrupt business state. When Redis serves as a source of truth, design persistence, replication, and RPO/RTO accordingly.

## 15. MongoDB WiredTiger: Cache, Journal, and Checkpoints

MongoDB WiredTiger is an important reminder that **not every NoSQL database uses an LSM memtable**.

WiredTiger is typically described in terms of **B-tree** storage structures, an in-memory cache, journaling, and checkpoints. An update modifies in-memory engine state while being backed by configured journal/logging mechanisms; checkpoints persist a consistent view of data files to a recoverable state.

### 15.1. Architectural Differences

| LSM-oriented storage | B-tree-oriented WiredTiger |
| --- | --- |
| Memtables organize recent writes | Cache manages active data/index pages |
| Flushes memtable to SSTables | Checkpoints and page-update mechanics per B-tree design |
| Multi-SSTable compaction is central background work | Does not use the LSM memtable → SSTable cycle as its default model |
| WAL/commit log recovers recent changes | Journal/checkpoints handle durability and recovery per configuration |

Never assume that just because two products mention a "write buffer," they share the same file format and crash recovery process.

### 15.2. Write Concern and Journaling

In MongoDB, write concern expresses desired acknowledgment guarantees, such as:

- `w: 1`: acknowledgment from the primary per operational rules.
- `w: "majority"`: acknowledgment from a majority of replica set members.
- Journal options such as `j` can control durable journal writes per configuration and version.

**Do not assume `w:1` or `w:"majority"` by itself completely specifies `fsync` state on every replica.** Always verify MongoDB configuration, journaling defaults, replica set topology, and exact write concern semantics.

For sensitive transactions, "written into cache" is insufficient to claim a durable commit under an agreed SLO.

## 16. Replication Does Not Replace Per-Replica Durability

Suppose a system has three replicas:

~~~text
Client writes X
      |
      +--> Replica A: X in RAM, log not yet synced
      +--> Replica B: X in RAM, log not yet synced
      +--> Replica C: has not received X
~~~

If the client gets ACKs from A and B, that may satisfy a protocol-level consistency/acknowledgment rule. Yet if A and B lose power together before their logs are durable, **writes can be lost** despite two acknowledgments.

Conversely:

~~~text
Replica A: X in fsynced WAL
Replica B: X in fsynced WAL
Replica C: has not received X
~~~

Fault tolerance is stronger against certain failures, though you still must account for leader/consensus protocols, quorums, failovers, split-brain, rollbacks, and simultaneous device failures.

**Replication, consistency, journal sync, and backups are complementary layers of protection.**

### 16.1. Why Can't Write Guarantees Be Summed Up in One Universal Sentence?

Different NoSQL systems use different mechanisms:

- Cassandra combines consistency levels with replication and commit logs.
- MongoDB combines write concern, journaling, and replica sets.
- RocksDB is an embedded library; many deployments are single local instances.
- Redis offers replication and persistence with its own guarantees.

Hence, "quorum means durably saved on disk" **is not a universal rule**. Always read the synchronization protocol and configuration of the actual product.

## 17. Full Buffers: Backpressure and Write Stalls

Memtables and immutable memtables consume RAM. Suppose:

- The application generates data faster than the device can flush.
- Compaction competes with flushing for I/O.
- Many immutable memtables queue up waiting to be written.

Then the system may:

1. Throttle incoming write rates.
2. Increase write request latency.
3. Temporarily block writes once limits are exceeded.
4. Emit write stall/backpressure alerts.
5. In severe cases, exhaust resources or miss SLOs.

~~~text
Client write rate
        |
        v
    Memtable
        |      Flush rate < Write rate
        v
Immutable memtables awaiting flush
        |
        v
Buffer budget exhausted
        |
        v
Write stall / throttling
~~~

**Adding RAM can postpone the bottleneck, but it cannot fix a sustained imbalance between ingest rate and drain rate.**

### 17.1. A Simple Capacity Calculation

Suppose net write rate after overhead is around **10 MiB/s** and buffers can hold 300 MiB before requiring action.

Without flushing, time to fill is roughly:

\[
T \approx \frac{300\ \mathrm{MiB}}{10\ \mathrm{MiB/s}} = 30\ \mathrm{s}
\]

This is only a rough capacity estimate; reality includes structural overhead, multiple memtables, compression, same-key overwrites, index count, and concurrent flushing.

For stable operations, observe **actual ingest rate vs. pipeline drain rate** over extended runs, not just buffer capacity.

## 18. Group Commit and the Latency–Throughput Trade-Off

Calling `fsync` for every single operation carries significant overhead. Many storage engines **batch multiple writes to share a single log sync**, commonly called *group commit* or equivalent.

~~~text
PUT A ----+
PUT B ----+----> WAL append / group sync ----> ACK per policy
PUT C ----+
~~~

Benefits:

- Fewer individual sync calls.
- Maintains durability without naively issuing one `fsync` per logical write.
- Increases throughput under concurrent writers.

Trade-offs:

- May wait briefly to form a batch.
- Requests experience latency tied to batch commit timing.
- Design must strictly preserve commit boundaries and ordering.

**Group commit does not mean "skipping sync to go faster."** It amortizes sync cost across multiple operations while still honoring durability guarantees if implemented properly.

## 19. Read Amplification, Write Amplification, and Space Amplification

An LSM engine achieves fast ingestion by layering data. The trade-offs can be framed via three types of amplification:

| Type | Meaning | Drivers of increase |
| --- | --- | --- |
| **Write amplification** | Physical bytes written exceed logical bytes updated | WAL, flushes, compaction, replication |
| **Read amplification** | A single read inspects multiple locations/files | Many SSTables, versions, tombstones |
| **Space amplification** | Storage used exceeds live data size | Old versions, tombstones, files awaiting compaction |

No single compaction algorithm is strictly optimal for all workloads.

- **Leveled compaction:** generally targets tighter read/space amplification, at the cost of potentially higher write bytes.
- **Size-tiered compaction:** can reduce write costs on some workloads, trading off more files/duplicates at certain times.
- **Time-window compaction:** can suit time-series data with matching TTL policies when configured properly.

These are general tendencies; actual costs depend on engine, version, key distribution, deletes/TTL, and configuration.

### 19.1. Tombstones and Deletions

When `DELETE key=a` is written, an LSM engine does not immediately erase every older copy of `a` across SSTables. Instead, it writes a **tombstone** so reads know the key is currently deleted.

Tombstones can only be purged once **safety conditions are met** under storage, replica, grace-period, and version policies. Dropping a tombstone too early can cause old values in another SSTable or replica to **reappear**.

This explains why logically deleting data does not immediately reduce disk usage.

## 20. Metrics to Watch in Production

When investigating slow writes or durability risks, do not inspect only CPU or requests/sec.

| Metric / metric group | Question |
| --- | --- |
| Write latency p50/p95/p99 | How is end-to-end request-to-ACK time changing? |
| WAL append/sync latency | Is log synchronization becoming a bottleneck? |
| Pending bytes/log records | How much recent data is not yet protected per policy? |
| Memtable size/count | How fast is RAM for recent writes growing? |
| Waiting immutable memtables | Are flushes keeping up with writes? |
| Flush duration/bytes | Can the device sustain the flush rate? |
| Compaction backlog | Are too many files waiting to merge? |
| Write stall count/duration | Are clients being throttled due to storage pressure? |
| SSTable count/levels | Are read and compaction costs climbing? |
| Disk space, IOPS, bandwidth | Is there headroom for flushes and compaction? |
| Replication lag/ack timing | Are replicas keeping up and ACKing within policy? |
| Recovery time and log replay | After a crash, can service reopen fast enough? |

Exact metric names depend on RocksDB, Cassandra, Redis, MongoDB, and your monitoring stack. Never jump to conclusions from one aggregate number; for instance, rising write latency could stem from slow `fsync`, compaction I/O saturation, network delays, hot partitions, or replica lag.

### 20.1. Distinguish Design Estimates from Measured Data

An experimental record table should look like:

| Option | Log policy | p95 latency | Throughput | ACKed writes lost after crash test | Recovery time |
| --- | --- | --- | --- | --- | --- |
| A | WAL + sync | **Measured** | **Measured** | **Observed** | **Measured** |
| B | WAL + async | **Measured** | **Measured** | **Observed** | **Measured** |
| C | WAL disabled | **Measured** | **Measured** | **Observed** | **Measured** |

Never fill cells with "estimates" and present them as benchmark results. Correctness and crash-test outcomes must state exact test conditions.

## 21. Designing Controlled Durability Experiments

A credible experiment is not simply:

~~~text
Write data
Close database cleanly
Reopen
Read data back
=> Conclude data is always durable
~~~

**A clean shutdown may flush data**, so that test does not simulate a process crash or power outage.

A better procedure in a **dedicated test environment**:

1. Deploy the test database on a known filesystem and storage device configuration.
2. Attach a monotonically increasing sequence/ID to each write.
3. Record which IDs received acknowledgments.
4. Explicitly select WAL sync and replication policies.
5. Apply representative load for a sustained period.
6. At controlled points, simulate the target failure **in a disposable environment**.
7. Restart using the product's normal recovery path.
8. Compare acknowledged IDs against readable data.
9. Measure lost writes, time-to-recovery, and checksum/file errors.
10. Repeat across multiple points and load levels to observe distributions.

Never run destructive tests on production clusters. Never perform real power cuts without safe test environments and procedures.

### 21.1. Distinguish Process Kill from Power Loss

Abruptly killing a process **does not necessarily wipe the OS page cache**. Therefore, it may miss risks when recent logs sit in page cache while the OS stays alive.

To draw conclusions about power loss, simulate failures at the appropriate layer or use test harnesses built for that purpose. Virtual machine results also depend on hypervisor and underlying storage behavior.

**Every durability claim must specify which crash type was tested.**

### 21.2. Post-Recovery Correctness Is More Than "Key Exists"

Beyond checking key counts, verify:

- Is every key's value accurate?
- Did any acknowledged updates revert to an older version?
- Were any unintended duplicate inserts created?
- Do tombstones still prevent older values from resurfacing?
- Are any records truncated or failing checksums?
- Is transaction/batch state consistent with commitments?
- Is data readable after replica failover?

A system that returns the right key count with **wrong values or event order** still violates application durability/consistency requirements.

## 22. Choosing Settings by Data Category

Not all data requires the same RPO, RTO, or write latency.

| Workload | What to prioritize | What to avoid |
| --- | --- | --- |
| Regenerable cache | Throughput, RAM, tolerate cache loss | Treating cache as source of truth |
| Critical event log | WAL sync/replication per SLA, idempotency | Early ACKs without disclosing risk |
| Orders, payments | Durability, business atomicity, auditability | Disabling WAL for fast benchmarks |
| High-frequency telemetry | Batching, tuned write path, explicit loss policy | One-size-fits-all config across tiers |
| Recomputable analytics | Ingest throughput, checkpoints/replay | Having no replay source if batches drop |
| Short-lived sessions | TTL, cache, explicit session-loss policy | Confusing sessions with durable transactions |
| Configuration metadata | Version preservation / recoverability | Casual async writes with no backups |

Configuration choices should derive from:

- **RPO:** are any lost ACKed writes acceptable? How many?
- **RTO:** what is the maximum recovery time?
- **Latency SLO:** how quickly must clients receive responses?
- **Throughput:** bytes/writes per second, including peaks?
- **Fault model:** process crash, power loss, disk failure, or node failure?
- **Cost:** SSDs, replication, backups, compaction CPU, and RAM.
- **Verification:** are matching crash tests and monitoring in place?

Never set `sync=false` or disable WAL for critical data without evaluating **worst-case loss bounds**.

## 23. Common Misconceptions

### 23.1. "Once it's in the memtable, it's on disk"

False. The memtable is **in memory**. The WAL or durable data files provide crash recovery, depending on engine policy.

### 23.2. "Having a WAL means zero data loss"

Insufficient. The WAL may still sit only in OS cache if unsynced; devices can fail; writes might not meet ack conditions. Understand write concerns, `fsync`, and the fault model.

### 23.3. "ACK means SSTables are already flushed"

Not necessarily. Many LSM engines ACK based on the log and memtable before flushing SSTables. That is central to write-path optimization.

### 23.4. "Flushing a memtable is compaction"

They differ. Flushing creates files from memtables; compaction reorganizes/merges existing files.

### 23.5. "Every NoSQL database has a memtable"

False. Cassandra and RocksDB exemplify LSM; Redis and WiredTiger follow different storage paths.

### 23.6. "Quorum ACK means every replica ran fsync"

Cannot be deduced from the word quorum alone. Each system defines its own logging, sync, consistency, and ack rules.

### 23.7. "A clean process restart proves power-loss durability"

Not yet. Clean shutdown flushes; process crashes leave OS caches intact. Test the actual failure mode.

### 23.8. "Increasing write buffers fixes all write stalls"

Not if sustained write rate exceeds flush rate. Larger buffers only delay the stall temporarily.

### 23.9. "Deleting a key removes it immediately from old SSTables"

Many LSM engines write tombstones and wait for safe compaction. Old bytes can remain in physical files for some time.

### 23.10. "`fsync` protects against every failure"

`fsync` does not replace replication, backups, device redundancy, checksums, or recovery drills. It also relies on the storage stack honoring its contract.

### 23.11. "Optimize writes only; reads don't matter"

Compaction and numerous SSTables can degrade read latency, I/O, and disk usage. Always measure read/write/space amplification.

### 23.12. "Durability and consistency are the same thing"

A write can be durable yet unseen by another replica under the consistency model; or readable in RAM yet not durable. Evaluate both axes separately.

## 24. Hands-On Exercises

### Exercise 1: Memtable or WAL?

A new record appears in the memtable but has not flushed to an SSTable. Which component typically enables an LSM engine to recover that write after a crash?

**Hint:** the WAL/commit log written and synced durably per system policy. The memtable is lost when RAM disappears.

### Exercise 2: Reading Before Flush

A new key is not yet in any SSTable, yet a query returns its value. Is that abnormal?

**Hint:** no. Read paths in many LSM engines combine memtables with SSTables.

### Exercise 3: ACK and Durability

Two systems both return ACK after `PUT`. System A syncs the WAL before ACK; System B does not sync per write. Can you claim both ACKs carry the same durability guarantee?

**Hint:** no; examine sync policies and the fault model.

### Exercise 4: Flush and Compaction

A system has 10 immutable memtables queued to flush and 50 SSTables queued for compaction. What tasks do those two queues represent?

**Hint:** flushing moves RAM data to SSTables; compaction merges/reorganizes existing SSTables.

### Exercise 5: Tracing Crash Recovery

Suppose `PUT user:01 = ACTIVE` flushed to an SSTable. Later `PUT user:01 = SUSPENDED` sits only in the memtable, while the WAL is synced. The OS crashes. What should the state be after recovery?

**Hint:** `SUSPENDED` if WAL recovery succeeds per system guarantees, not reverting to `ACTIVE`.

### Exercise 6: Choosing RocksDB Modes

Data can be re-ingested from a trusted source and high throughput is needed. Why might an application consider disabling the WAL, and what prerequisite is mandatory?

**Hint:** reduces log overhead, but requires the ability to **replay/rebuild** all unflushed writes and accept crash data loss.

### Exercise 7: Buffer Exhaustion

Write rate is 20 MiB/s while sustained average flush rate is only 12 MiB/s. Will adding RAM solve this permanently?

**Hint:** no. A continuous 8 MiB/s deficit causes unbounded backlog growth; throttle ingest or increase flush/compaction capacity.

### Exercise 8: How Does Redis Differ from LSM?

Redis uses AOF and RDB. Why should Redis not be described as "memtables flushing to SSTables"?

**Hint:** its data structures and persistence mechanisms differ; it is not an LSM write path like RocksDB/Cassandra.

### Exercise 9: Replication and `fsync`

A system writes to 2 replicas, both holding the log only in OS cache. On simultaneous power loss, does having 2 ACKs guarantee data survives?

**Hint:** no. Inspect per-replica durability and the exact acknowledgment protocol.

### Exercise 10: Verifying Power Loss

A test writes data, **closes the database normally**, and reads it back upon reopening. Can you conclude the system handles power outages well?

**Hint:** no. Clean shutdown can flush; test the right fault model in a controlled environment.

### Exercise 11: Tombstones

A key is deleted while an older version remains in an SSTable. If the tombstone is removed too early, what can happen?

**Hint:** the old value can reappear during reads, merges, or faulty synchronization.

### Exercise 12: Measurement Table

Design a comparison table benchmarking WAL sync vs. WAL async under the same workload. Which columns are needed?

**Hint:** write latency p95/p99, throughput, ACKed writes lost under the simulated crash type, RTO, WAL sync latency, memtable/flush backlog, and hardware config.

### Exercise 13: Three Concepts

Give one scenario where a value is **readable but not durable**, and one where a value is **durable yet absent on a queried replica**.

**Hint:** first is reading from the memtable while the WAL is unsynced. Second is a durable primary WAL while a replica lags or reads under a consistency model allowing stale results.

### Exercise 14: Matching Operations

Match each description to the right term:

1. Accumulating in-RAM updates ordered by key.
2. Sequential writes for crash recovery.
3. Creating data files from a memtable.
4. Merging already-flushed files.
5. Asking the OS to sync file contents.
6. Amortizing sync cost across multiple writes.

**Answers:** (1) memtable, (2) WAL/commit log, (3) flush, (4) compaction, (5) `fsync`/`fdatasync`, (6) group commit.

## 25. Process for Analyzing a NoSQL Storage Engine

When reading technical documentation for an engine, answer each question in turn:

1. **Where does new data land?** Memtable, cache, append log, or another structure?
2. **What drives crash recovery?** WAL, journal, snapshots/checkpoints, or replicas?
3. **What are the acknowledgment conditions?** Does it wait for log sync or replicas?
4. **What does "flush" mean in this product?** Memtable flush, cache flush, or journal flush?
5. **When are logs reclaimed?** After checkpoints, SSTable flushes, or other conditions?
6. **Is there compaction?** How does it affect write bytes, reads, and disk space?
7. **What do the OS and device guarantee?** `fsync`, storage caches, power loss, and disk failure?
8. **Is there replication?** How do consistency and per-replica durability combine?
9. **Where does high load cause backpressure?** Memtable, WAL, flush, compaction, or replicas?
10. **On crash, how do you measure RPO/RTO accurately?** Which ACKed writes were lost, and how long until reopen?
11. **What representative test data is needed?** Hot keys, large records, TTL/tombstones, concurrent writers, and update ratios?
12. **Is configuration governed by a clear operational contract?** Never tweak `sync`, WAL, or TTL solely for faster benchmarks.

**Conclusion:** Write buffers and memtables allow NoSQL engines to absorb write load in RAM and flush to storage in batches. However, **the memtable is not durable storage**. In LSM systems, the **WAL/commit log and its sync policy** are the backbone for recovering unflushed writes; **SSTables** hold flushed data; **compaction** optimizes file layout over time. To know whether a write is genuinely safe, trace **the data path, ACK boundary, sync level, recovery metadata, replication, and failure model**—never stop at seeing "write successful."
