# Write-Ahead Log / Commit Log and Crash Recovery

A NoSQL database can answer a query in a few milliseconds, yet speed alone is not enough to guarantee that data survives a killed process, power loss, or sudden node crash. Suppose a client sends a balance update, the server returns success, and then the disk or process fails before the main data structures are written to durable storage. Upon restart, where does the system retrieve the acknowledged state?

That is one of the core problems that a **write-ahead log (WAL)** or **commit log** helps solve. Instead of only modifying in-RAM data structures or rewriting entire data files on every change, the system appends a **recoverable record** to a log in a defined order. When durability settings require it, the log must reach the required durable threshold before the system is allowed to consider the transaction or write committed.

However, claiming "having a WAL means you can never lose data" is false. Actual durability also depends on **write ordering, fsync, ACK policy, disk hardware, replication, checkpoints, compaction, backups, and recovery procedures**. Nor is a WAL automatically a distributed transaction log, a backup, or a guarantee that external side effects execute only once.

This lesson moves from fundamentals to NoSQL implementations, detailing durability milestones, crash replay, common pitfalls, and practical fault-testing procedures.

## 1. The Problem a WAL Solves

Consider a node holding these records:

~~~text
Order O-100:
  status = PENDING
  version = 7

Client:
  confirmOrder(O-100)

Server:
  updates status = CONFIRMED in RAM
  returns ACK
  loses power before writing data files
~~~

If RAM is the only place holding the new state, after the node restarts the file on disk may still contain `PENDING`. The client received success, yet the data was lost. In many systems, this violates the operation's **durability** guarantee.

One solution is to persist enough information to **replay** that change:

~~~text
Log record:
  orderId = O-100
  operation = setStatus(CONFIRMED)
  expectedVersion = 7
  newVersion = 8
~~~

In a proper WAL design, this record is written and reaches the required durability level before the server ACKs under its published durability policy. After a crash, the system reads the log, identifies which changes must be applied or replayed, and reconstructs state.

### 1.1. Common Purposes of a WAL

- **Crash recovery:** restores accepted changes that have not yet reached stable data files.
- **Reducing random writes:** appending log records is generally more favorable than synchronously updating many scattered data pages.
- **Preserving change ordering:** log sequence/order supports replay, checkpoints, and certain replication mechanisms.
- **Protecting atomicity:** in transactional engines, the log can record begin/update/commit/abort markers to handle incomplete operations.
- **Supporting point-in-time recovery:** when paired with log archiving and consistent snapshots, continuous logs can help recover to a target timestamp or sequence number.

Not every NoSQL system uses a WAL for the exact same purpose or in the exact same format. Understand **the invariants the storage engine must protect**, rather than merely looking for a setting named `commitlog`.

## 2. Components: RAM, Logs, and Primary Data Structures

In an LSM-tree-style engine, the write path typically involves:

~~~mermaid
flowchart TD
    CLIENT["Client write"] --> ENGINE["Storage engine"]
    ENGINE --> WAL[("WAL / commit log on storage")]
    ENGINE --> MEM["Memtable in RAM"]
    MEM --> FLUSH["Flush"]
    FLUSH --> SST[("Immutable SSTable")]
    SST --> COMP["Compaction"]
    COMP --> SST2[("New SSTable")]
    WAL --> REPLAY["Crash recovery / replay"]
    REPLAY --> MEM
~~~

The components:

| Component | Role | Survives a crash? |
|---|---|---|
| **Client request** | Carries write intent | Client may not know outcome on timeout |
| **WAL/commit log buffer** | Buffers log records prior to flush | RAM contents can be lost |
| **WAL file/segment** | Stores change history for recovery | Depends on write mode and device durability |
| **Memtable** | Fast read/write structure in RAM | Typically lost when process dies |
| **SSTable/data file** | Flushed data in durable structure | Typically preserved after crash if write completed |
| **Manifest/metadata** | Tracks which files/segments form valid state | Must be written and recovered safely |
| **Replica** | Copy on another node | Depends on replication and ACK |
| **Backup/archive** | Independent copy for recovery | Has different retention and goals from live WAL |

The memtable accelerates writes; the WAL allows recovering updates that have not yet become durable SSTables or primary data files. Once a memtable flushes successfully and metadata confirms the new data is durable, the corresponding WAL portion may no longer be needed for replay.

### 2.1. WAL Does Not Have to Share the Data File Format

A WAL typically favors **sequential appends**, while data files and indexes are structured for queries. A log record may contain keys, values, mutations, transaction IDs, or redo/undo records. Do not assume a WAL is a full JSON dump of the entire collection.

### 2.2. WAL Does Not Always Precede Every RAM Modification

The core "write-ahead" rule typically requires **recovery information to be persisted durably before the data page containing that change is persisted**, and before ACK if the durability contract requires it. Some engines modify the RAM memtable before or in parallel with buffering/appending the log, while managing ordering, visibility, and commit timing safely. Do not interpret the name WAL as "every RAM byte is always modified after every log byte" for every engine.

## 3. The Write-Ahead Principle

General rule:

**Before a version of a data page is considered durable, the system must have a durable log record sufficient to reconstruct or handle the change contained in that page.**

In transactional engines, there is also a commit rule: before reporting a transaction committed at the required durability level, all required log records and commit information must reach the appropriate durable milestone.

A conceptual sequence:

~~~text
T0: Receive update K from V0 -> V1.
T1: Create log record LSN=105 describing the update.
T2: Append LSN=105 to log buffer/file.
T3: Sync log to committed durable storage level.
T4: Mark operation committed and ACK per policy.
T5: Data in memtable/pages is flushed later.
T6: Checkpoint marks the boundary beyond which older logs need not be replayed.
~~~

The ordering of T3/T4 is the critical distinction. If ACK happens at T2 while the new data is only in the **OS page cache**, the system accepts losing some writes on power loss or kernel crash, depending on durability policy.

### 3.1. A Diagram Showing the ACK Boundary

~~~mermaid
sequenceDiagram
    participant C as Client
    participant DB as NoSQL Engine
    participant L as Log/Storage
    participant M as Memtable
    participant F as SSTable
    C->>DB: Write K=V1
    DB->>L: Append WAL record
    DB->>L: Flush/sync per durability policy
    L-->>DB: Durable to required level
    DB->>M: Apply mutation in RAM
    DB-->>C: ACK
    Note over DB,F: Later, memtable flush
    M->>F: Create stable data file
~~~

This is an **illustrative model**, not the exact sequence of every engine. A product may update the memtable before log sync, or ACK under a weaker policy; what you must verify in the documentation is **how far ACK actually guarantees**.

### 3.2. What Does the Write-Ahead Rule Solve?

If RAM is lost while the log is durable, recovery can replay the update. If a data page was written out to storage for an uncommitted transaction, a transactional engine needs a way to **undo/rollback** or recognize that the page does not belong to a valid committed state. Handling varies by engine model.

## 4. Distinguishing Append, Flush, Sync, Commit, and ACK

Many design bugs happen because these terms are treated as synonyms.

| Milestone | Typical meaning | Does it mean "survives power loss"? |
|---|---|---|
| **Enqueue log entry** | Mutation placed in a RAM queue | No |
| **Write/append syscall** | Bytes may have entered OS page cache | Not necessarily |
| **Flush user-space buffer** | Bytes sent from app buffer to lower layer | Not necessarily |
| **fsync/fdatasync or equivalent** | Requests OS/storage to sync data per supported semantics | Stronger, yet still depends on device and stack |
| **Database commit** | Engine confirms internal commit conditions | Must inspect durability/replication config |
| **Client ACK** | Response returned to caller | Only as strong as actual policy and ACK milestone |
| **Replica ACK** | A replica acknowledges per system protocol | Could mean RAM receipt, log write, or durable sync per protocol |

### 4.1. OS Page Cache Is Not Durable Disk

A successful `write()` syscall often only copies bytes into the page cache. If the process is killed while the kernel keeps running, the kernel may still flush them. However, a power loss or kernel crash can lose unsynced bytes. Therefore, you cannot prove power-loss durability merely by killing a process.

### 4.2. Understanding `fsync` Requires Understanding the Storage Stack

What a completed sync call actually guarantees depends on the OS, filesystem, device type, cache controller, virtualization layer, and whether storage honors flush/barrier commands. Devices with unprotected volatile write caches or misconfigurations can weaken guarantees.

When renaming log/manifest files via atomic rename, on some filesystems you also need **directory synchronization** to ensure metadata changes survive crashes. Never inspect file data sync alone while ignoring file rename and manifest update ordering.

### 4.3. Commit Does Not Automatically Mean Replicas Have It

One system may ACK once the leader writes to its local log, while another waits for a quorum or waits for replicas to reach a specific milestone. Both configurations might be called "commit" in documentation, yet their fault tolerance differs. Always tie the word commit to a **specific write concern/consistency/durability setting**.

## 5. Structure of a WAL Record

A WAL needs enough information to establish ordering, detect corrupted records, and recover accurately.

**Conceptual** format example:

~~~json
{
  "recordType": "UPDATE",
  "logSequenceNumber": 105,
  "transactionId": "tx-290",
  "collectionId": "orders",
  "key": ["T-10", "O-100"],
  "previousVersion": 7,
  "newVersion": 8,
  "mutation": {
    "status": "CONFIRMED"
  },
  "schemaVersion": 3,
  "checksum": "<checksum of serialized record>"
}
~~~

This is not the literal format of a specific engine. Many engines use **binary framing** with length, type, sequence, and checksum instead of JSON. A transactional WAL may contain redo/undo records; an LSM commit log usually records mutations to replay.

### 5.1. Log Sequence Number (LSN)

An **LSN** or sequence number identifies relative position/order within the log. It may be a byte offset, an incrementing integer, or a segment-plus-offset coordinate.

~~~text
segment-0042:
  LSN 100 -> PUT K1=V1
  LSN 101 -> DELETE K2
  LSN 102 -> PUT K3=V2
  LSN 103 -> COMMIT tx-290
~~~

LSNs help:

- Identify checkpoint milestones.
- Detect which records have already been applied.
- Preserve replay order.
- Link primary data with committed changes.
- Track replication/backup logs.

**A node-local LSN does not automatically establish a global order across all nodes/partitions.** When a distributed system has multiple leaders/partitions, verify the sequence scope.

### 5.2. Segments and Offsets

Instead of one infinitely growing WAL file, engines typically split logs into **segments**:

~~~text
wal-000018.log
wal-000019.log
wal-000020.log
~~~

Segments facilitate rotation, checkpointing, archiving, and deleting old logs once safe. Never delete a segment simply because it "looks old"; first verify all required changes have been flushed/replicated/backed up per policy.

### 5.3. Length and Checksum

Binary WALs typically require framing (record length) and checksums to distinguish:

- A complete, valid record.
- A partially written tail record caused by power loss.
- Corrupted bytes from storage faults.
- Data not matching the expected log format or version.

If replay encounters a bad record **at the tail of the log**, some engines safely discard the uncommitted tail under their recovery protocol. If a checksum fails **in the middle of a log region already considered durable**, the situation is far more serious: never silently skip it and declare recovery successful if ACKed mutations would be lost.

## 6. Types of Information Recorded in Logs

Not all WALs log the same kind of data:

| Type | Idea | When suited |
|---|---|---|
| **Physical redo** | Logs page/offset/bytes to restore | Page-oriented engines |
| **Logical redo** | Logs mutations such as put/delete or deterministic operations | Key–value/LSM engines or replication logs |
| **Undo information** | Allows reversing uncommitted changes | Engines with transactions and dirty pages |
| **Commit/abort marker** | Distinguishes completed vs. aborted transactions | Transactional logs |
| **Checkpoint/manifest record** | Ties log state to stable data files | Recovery and log cleanup |

### 6.1. Redo and Undo Differ

**Redo:** reapplies a committed change not yet fully present in data files.  
**Undo:** reverses changes from an uncommitted transaction that already affected stored data.

In ARIES-style engines, recovery may run analysis, redo, and undo phases using page LSNs and transaction log records. Do not blindly apply the ARIES model to every NoSQL database; an LSM engine logging mutations to a WAL and flushing memtables containing valid state may primarily rely on **replaying accepted mutations** rather than RDBMS-style page undo.

### 6.2. A Mutation Log Does Not Replace Domain Transactions

A commit log may contain mutations for many keys, yet that does not prove those mutations belong to the same **atomic transaction**. If an API only guarantees single-item operations, maintain business invariants within that scope or use a dedicated transaction/workflow mechanism.

## 7. LSM-Tree Write Path: WAL, Memtable, SSTable

For many wide-column or key–value NoSQL engines using LSM-trees, the conceptual write path is:

1. Receive mutation.
2. Record recovery information in the WAL/commit log.
3. Update the memtable in RAM.
4. ACK once configured durability/consistency is reached.
5. When the memtable is full or reaches a threshold, freeze and flush it to an SSTable.
6. Update metadata/manifest to recognize the new SSTable.
7. Once required mutations are durably stored in SSTables, mark corresponding WAL segments eligible for reuse or deletion.
8. Compaction merges SSTables per storage engine rules.

~~~mermaid
flowchart TD
    W["PUT K=V"] --> LOG[("Append WAL")]
    W --> MT["Memtable"]
    LOG --> ACK["Durability boundary / ACK"]
    MT --> IMM["Immutable memtable"]
    IMM --> SST[("SSTable on disk")]
    SST --> MAN["Manifest/checkpoint updated"]
    MAN --> SAFE["Old WAL eligible for cleanup"]
    SST --> COMPACT["Compaction"]
~~~

The diagram does not prescribe a mandatory byte-level ordering across every branch, as engines buffer and flush differently. What is mandatory is that the persistence sequence **never leaves a window where both data files and WAL lack an ACKed mutation**.

### 7.1. Memtable Is Lost on Restart

Because the memtable lives in RAM, it cannot serve as durability proof on its own. If a node dies before flushing, the relevant WAL is replayed to reconstruct state not yet in SSTables.

### 7.2. Flush Differs from Compaction

**Flush** creates an SSTable from a memtable. **Compaction** merges/reorganizes SSTables and may reclaim tombstones or old versions when safe. The WAL must be retained until data resides in an appropriate durable structure; it does not necessarily have to wait for every compaction to finish.

### 7.3. Manifest Matters Just as Much as Data

If a new SSTable has been written while metadata still points to old SSTables, the engine must know whether the new file belongs to a valid committed state. Engines use MANIFEST files, CURRENT pointers, atomic renames, and sync ordering to establish crash-recoverable state.

If metadata claims a new SSTable exists before the file itself is durably persisted, recovery can fail. Therefore, **write ordering between data files and metadata** is part of durability, not just logging data.

### 7.4. Deleting WAL Segments Must Account for Multiple Memtables/Column Families

A single WAL segment can carry mutations for multiple tables or column families. If one table has flushed while another has not, the segment may still be needed to recover the remaining table. Log reclamation conditions must depend on the **durable watermark across all data sources covered by the log**, not merely segment age or a single checkpoint.

## 8. Checkpoints: Shortening Recovery Time

If every restart had to replay the entire WAL from database creation, startup times would grow without bound. A **checkpoint** records a durable state milestone so recovery need not replay logs already fully covered.

~~~text
WAL:
  LSN 100 -> ...
  LSN 101 -> ...
  LSN 102 -> ...
  LSN 103 -> ...
  LSN 104 -> ...
  LSN 105 -> ...

Checkpoint indicates data <= LSN 103 is safe.

Recovery may need to replay logs after the relevant milestone,
per engine-specific semantics.
~~~

### 8.1. Checkpoints Do Not Necessarily Block All Writes

Some engines use consistent checkpoints that briefly pause certain operations; others support **fuzzy checkpoints** while writes continue. A checkpoint is meaningful only if both its metadata and the data it references are persisted under a recoverable protocol.

### 8.2. WAL Cleanup Ordering

A conceptual sequence:

~~~text
1. Select eligible data/memtables for flush.
2. Write data files and verify durable persistence.
3. Commit metadata/manifest pointing to new files.
4. Update recovery watermark/checkpoint.
5. Determine which WAL segments are no longer needed.
6. Only then rotate/recycle/delete segments per policy.
~~~

Never invert the order by deleting logs before data files are confirmed. If a crash happens between steps 2 and 3, the system must handle orphan files or replay safely without losing mutations.

### 8.3. Checkpoints and Recovery Time

Checkpointing too rarely can leave long WALs to replay, increasing restart time. Checkpointing/flushing too frequently can increase I/O, write amplification, and compaction pressure. This is a trade-off between **runtime throughput** and **recovery time**.

## 9. Crash Recovery: From Fault Detection to Resuming Service

A conceptual recovery flow:

~~~mermaid
flowchart TD
    START["Node restart"] --> META["Read manifest/checkpoint"]
    META --> FILES["Identify valid data files"]
    FILES --> LOGS["Open WAL segments needed for replay"]
    LOGS --> VALID{"Valid record within replay range?"}
    VALID -->|Yes| REPLAY["Replay per order/transaction semantics"]
    REPLAY --> VALID
    VALID -->|No or done| CHECK["Verify tail boundary and consistency"]
    CHECK --> READY["Restore service in valid state"]
~~~

This diagram is simplified. An engine may perform recovery analysis, redo, undo, rebuild indexes/memtables, repair metadata, and coordinate replicas before opening reads/writes.

### 9.1. Identifying the Latest Durable State

Recovery does not simply start from the very first log. It typically needs to:

- Identify valid data files from manifest/snapshot/checkpoint.
- Verify remaining needed log segments and their order.
- Detect newly written files not yet committed in metadata.
- Determine which transactions/mutations committed.
- Handle a partially written tail record without losing committed records.

### 9.2. Replay Must Preserve Order and Be Safe to Repeat

For order-dependent mutations:

~~~text
LSN 105: SET K=10
LSN 106: SET K=11
LSN 107: DELETE K
~~~

Replaying out of order could resurrect a deleted record. Engines typically use sequence numbers/LSNs and metadata to guarantee the correct outcome for their model.

A replay may encounter a record that was already partially applied before the crash. Hence, recovery is typically designed to be **idempotent or sequence-checked**, rather than blindly re-executing arbitrary side effects.

### 9.3. Redoing "Increment by 1" Requires Care

If a log contains `INCREMENT balance by 1` and recovery applies it twice without knowing whether it was already applied, the result is wrong. Recovery relies on LSNs, versions, page LSNs, or idempotent replay protocols. In some designs, the log records the **new resultant value** rather than an arbitrary relative increment to reduce this risk.

### 9.4. Distinguish Storage Replay from Re-Executing Requests

WAL replay reconstructs **internal storage state**. It does not mean the system should:

- Re-send confirmation emails on every restart.
- Re-call a payment gateway without idempotency.
- Emit uncontrolled duplicate business events.
- Deduct inventory a second time.

External side effects require workflows/outboxes, command IDs, consumer idempotency, and independent reconciliation.

## 10. Common Crash Scenarios

| Crash point | Possible state | What is needed for correct recovery |
|---|---|---|
| Before creating log record | No mutation recorded | Do not falsely ACK as committed |
| After appending to RAM buffer | Log not durable; may be lost | Matches chosen durability level; do not promise stronger |
| After write to OS cache, before sync | Bytes can be lost on power failure | ACK must match durability policy |
| After log sync, before memtable update | Log durable, RAM does not reflect it | Replay or continue applying |
| After memtable update, before SSTable flush | RAM lost on crash | Replay needed logs |
| Mid-write of SSTable | File may be incomplete | Checksum/manifest and orphan-file handling |
| After SSTable sync, before manifest commit | Orphan SSTable may exist | Old manifest + WAL suffice to recover |
| After manifest commit, before WAL cleanup | Both data file and log have mutation | Replay avoids double-apply; clean up safely later |
| Mid-rotation of log segment | Incomplete tail or metadata | Framing, checksums, recovery ordering |
| After ACK, before replica receipt | Local durability stronger than replication | Recovery/failover per actual write concern |

### 10.1. Process Crash Differs from Host Crash

Killing a process can leave the kernel and OS page cache alive; a forced reboot or power outage tests a different layer. When running chaos tests, name the fault type explicitly, because "survived process kill" does not prove "survived sudden power loss."

### 10.2. Torn Writes and Truncated Records

A log write can stop halfway through, leaving a valid prefix and missing tail. Length framing and checksums detect and handle this per protocol. Never just parse as far as possible and declare all ACKed data recovered.

### 10.3. Mid-File Log Corruption

A checksum mismatch in the middle of a log segment already considered durable may indicate storage corruption. This is not merely an "incomplete tail record." Alert severely, recover from healthy replicas or backups if available, and avoid silently skipping a range of committed mutations.

## 11. WAL, Durability, and Consistency Are Not Synonymous

A node having a durable WAL does not mean replicas have received the new state. Conversely, a write may be sent to multiple nodes yet reside only in their RAM, leaving risk if those nodes lose power simultaneously.

### 11.1. Three Separate Questions

1. **Durability:** which failures do ACKed changes survive?
2. **Consistency/visibility:** what data do readers see, and when?
3. **Availability/failover:** which nodes can keep serving if the leader or a zone fails?

WAL primarily targets **storage engine durability and crash recovery**. Replication/consensus protocols additionally address multiple copies and distributed commit ordering.

### 11.2. Write Milestones Can Differ

~~~text
Leader:
  accepted -> appended -> locally durable

Replica:
  received -> appended -> locally durable -> applied

Cluster:
  replicated to quorum -> committed under consensus rule
~~~

A protocol may define commit once a log entry is stored on a quorum, then apply it to the state machine afterward. **Log committed** and **state applied** are distinct milestones in many replicated systems.

### 11.3. Do Not Confuse Local ACK with Quorum ACK

If the leader ACKs as soon as its local log is durable, yet permanently dies before replicating, that data may no longer exist anywhere in the surviving cluster. If the system waits for a quorum to persist the log per protocol, fault tolerance against single-node loss is stronger, trading off latency and availability when quorum is unreachable.

### 11.4. Quorum Is Not Magic

Quorum must be evaluated against the real architecture: replica count, failure domains, commit conditions, durable vs. volatile ACKs, and leader election rules. A majority of votes sharing the same power source or storage domain does not replace independent zone fault tolerance.

## 12. How Does a Consensus Log Differ from an Engine WAL?

In a system using Raft or a similar consensus protocol, the **replicated log** records commands agreed upon in order across nodes. Each node may simultaneously use its own WAL to protect its local storage engine.

~~~mermaid
flowchart TD
    APP["Write request"] --> LEADER["Leader / consensus layer"]
    LEADER --> RLOG["Replicated log entry"]
    RLOG --> Q["Commit per quorum rule"]
    Q --> SM["Apply state machine"]
    SM --> ENGINE["Local storage engine"]
    ENGINE --> WAL[("Local WAL or journal")]
~~~

Not every system has both logs or arranges them in this exact order. Some reuse the same persistence mechanism; some maintain separate replication logs. Distinguish **the log's purpose**:

- **Engine WAL:** protects data-file updates and local crash recovery.
- **Replication/consensus log:** synchronizes change order across nodes and recovers followers.
- **Change Data Capture/event log:** distributes changes to consumers.
- **Audit log:** records activity trails for investigation/compliance.

They may relate to one another, but they are not automatically interchangeable.

### 12.1. Leader Failover and ACKed Writes

When a leader dies, the system must know which entries were committed per protocol, how new replicas catch up, and how uncommitted entries may be rolled back.

If an API ACKs more strongly than actual log/replica persistence warrants, clients can lose writes they believed succeeded. Define clearly when the system is allowed to return success.

### 12.2. Stale Follower Reads

A follower may have received a log entry without applying it to its state machine yet, or may not have received the latest entry. A durable follower WAL does not automatically guarantee **read-your-writes** or linearizable reads. Read paths require their own consistency protocols.

## 13. Commit Logs Across NoSQL Families

Names and mechanisms vary across products:

| Technology family | Common pattern | What to verify |
|---|---|---|
| **Cassandra/ScyllaDB** | Commit log + memtable + SSTables | Sync mode, ACK/consistency, segment lifecycle, replay |
| **RocksDB and LSM-based engines** | WAL + memtable + SSTables/manifest | `WriteOptions` sync, `disableWAL`, flush/recovery, and DB options |
| **MongoDB with WiredTiger** | Journal/transaction log for crash recovery | Journaling, write concern, majority semantics, checkpoints |
| **Redis** | AOF can log mutating commands, alongside RDB snapshots | AOF fsync policy, rewrite, crash durability, replication |
| **Replicated-log systems** | Consensus/replication log plus local persistence | Commit index, applied index, replica durability, election |

This is an **architectural comparison**, not a guarantee that every version or configuration behaves identically. Do not treat the names WAL, journal, commit log, and AOF as completely equivalent.

### 13.1. Cassandra-Style Commit Log

In the Cassandra model, mutations are typically written to a commit log and a memtable. Memtables flush to SSTables; commit log segments no longer needed for recovery can be reclaimed according to corresponding storage boundaries.

Log sync settings and write consistency levels directly affect the ACK point and fault survival. **A consistency level like quorum does not by itself define all local fsync semantics**; check both configuration and guarantees for your deployed version.

### 13.2. RocksDB-Style WAL

RocksDB has a WAL to recover writes not yet flushed to SSTables. Depending on `WriteOptions`, operations can request sync or opt to skip the WAL for certain workloads. Disabling the WAL can boost throughput while opening a risk of losing unflushed changes on a crash.

Evaluate sync, flush, and multiple column family options against the real contract. Never enable `disableWAL` for critical business data while still claiming unchanged durability.

### 13.3. MongoDB Journaling

MongoDB with WiredTiger uses its own journal/recovery mechanisms. Write concern modes and journaling/majority requirements govern ACK behavior. Never assume from a client receiving OK that a write is durable across a quorum unless the application specifies the appropriate write concern and related settings.

### 13.4. Redis AOF

AOF (*append-only file*) can log write commands for recovery; RDB snapshots are a separate mechanism. AOF fsync options trade off throughput versus data-loss windows. AOF rewrites and recovery from truncated files also carry specific semantics.

Do not assume an AOF-enabled system offers identical durable multi-key transactions across all topologies, especially when replication, failover, and external side effects are involved.

## 14. A WAL Does Not Protect an Entire Business Transaction by Itself

Consider checkout:

~~~text
1. Update Order = CONFIRMED.
2. Decrement Inventory.
3. Call Payment gateway.
4. Send confirmation email.
~~~

Database A's WAL can protect the Order write in A. It does not atomically commit Inventory in database B, the Payment gateway call, and the email.

### 14.1. Multi-Item Transactions Only Within Supported Scope

Some NoSQL databases support multi-document/multi-item transactions. When using them, clarify:

- Which items participate in the same transaction?
- Do isolation and atomicity protect the desired invariants?
- How far are logs/replication synced before ACK?
- How are mid-flight timeouts handled?
- What limits apply to transactions spanning multiple partitions/regions?

### 14.2. Transactional Outbox

A common bug: the Order commits, yet the worker crashes before publishing `OrderConfirmed`.

~~~text
Within the source transaction (where supported):
    update Order
    insert OutboxEvent(OrderConfirmed, eventId)
COMMIT

Publisher:
    read committed outbox
    publish events (possible duplicates)

Consumer:
    process events idempotently
~~~

The WAL helps the database protect the transaction containing Order and the outbox within its scope. It does **not** make the publisher deliver messages strictly once, so consumers need idempotency.

### 14.3. Sagas and Recovery

A multi-system workflow can persist durable state (`RESERVING`, `PAYING`, `CANCELING`) and replay commands/events idempotently. After a crash, WAL recovery reconstructs workflow state, and orchestration resumes incomplete steps. Storage recovery and business recovery are **two separate layers that must work together**.

## 15. Idempotency and Correctness During Replay

A client may send the same request twice due to a lost ACK. A node may also replay its WAL after a crash. Distinguish two cases:

1. **Internal storage replay:** applying log records to reconstruct committed state logically once.
2. **External command retry:** the same business request may arrive repeatedly and must be identified via an idempotency key or transaction ID.

### 15.1. A Command with a Stable Identifier

~~~json
{
  "commandId": "reserve-7281",
  "sku": "SKU-A",
  "quantity": 2,
  "orderId": "O-100"
}
~~~

At Inventory, the authoritative source must record the `commandId` outcome alongside the quantity change or use an equivalent transaction/protocol.

~~~text
reserve(commandId, sku, qty):
    if commandId already committed:
        return recordedResult

    atomically if available >= qty:
        decrease available
        record commandId -> RESERVED
        return RESERVED

    return INSUFFICIENT_STOCK
~~~

If recording the reservation result and decrementing stock live in two separate records without atomic protection, a retry after a crash can still cause errors. Having a WAL cannot fix this business-transaction gap.

### 15.2. LSN Does Not Replace `commandId`

An LSN identifies a record in the storage log. A retried command can create **two log records with two different LSNs**. Thus domain-level idempotency is needed whenever two log records represent the same business intent.

### 15.3. Replay Must Not Re-Execute External Side Effects

If the log records `OrderConfirmed`, recovery must not blindly re-invoke the payment gateway to charge again. Use the stored `paymentId` result or query the gateway for reconciliation using an idempotency key.

## 16. WAL Retention, Segment Rotation, and Log Cleanup

The WAL consumes space and cannot grow forever. Engines typically rotate and reclaim segments when conditions allow.

### 16.1. Safe Conditions for Cleanup

Depending on the engine, consider:

- Mutations have been flushed into durable data files.
- Checkpoints/manifests have been properly committed.
- Do open transactions still need older log records?
- Up to which point do backups/PITR require logs?
- Do any replicas still depend on the log to catch up?
- Do change streams/CDC have separate retention requirements?

If a replica stays offline for a long time, the source may not retain logs indefinitely. Once needed logs are pruned, the replica may need a snapshot/repair rather than entry-by-entry catch-up.

### 16.2. Do Not Confuse Data TTL with Log TTL

A business record reaching its TTL does not necessarily trigger immediate deletion of related log entries. Conversely, WAL entries can be reclaimed once data has flushed, even if the business record must be kept for years.

**Log lifecycle** is governed by crash recovery, checkpoints, replication, and backup needs; **data lifecycle** is governed by business and retention rules.

### 16.3. Disk Full and Write Stalls

If the volume holding the WAL fills up, the system must not keep ACKing writes at its durability level when it lacks space to persist them per contract. It may reject writes, apply backpressure, or switch to read-only mode depending on design.

Reasons a WAL cannot be reclaimed:

- Flushes/compaction are lagging.
- Storage throughput is lower than ingest rate.
- Checkpoints are not advancing.
- Replicas or backup jobs are pinning logs.
- Long-running transactions or snapshots pin retention.
- Segment cleanup errors or file permission issues.

When handling a full disk, **never manually delete WAL segments that look old** unless confirmed safe by the engine. Doing so can break recovery.

## 17. WAL, Snapshots, and Point-in-Time Recovery

A live WAL primarily serves **node/engine crash recovery**. Recovering from accidental deletion, corruption, or cluster-wide failure requires **independent backups/snapshots** and often continuous log archiving.

A conceptual PITR strategy:

~~~text
T0: Snapshot consistent with log position S0.
T1: Continuously archive all logs after S0.
T2: Incident / accidental deletion occurs.
T3: Restore snapshot T0.
T4: Replay required logs up to target point T*.
T5: Verify state and reopen service.
~~~

~~~mermaid
flowchart LR
    SNAP["Consistent snapshot @ S0"] --> RESTORE["Restore snapshot"]
    LOG["Archived WAL segments S0..S*"] --> REPLAY["Replay to target point"]
    RESTORE --> REPLAY
    REPLAY --> VERIFY["Verify data and application invariants"]
    VERIFY --> OPEN["Reopen service"]
~~~

### 17.1. Snapshots Must Align with Logs

If a snapshot does not capture the exact log position or transaction boundary, replay can miss mutations or apply them twice. In distributed systems with many partitions, ensure snapshots and log streams have consistent boundaries per product protocol.

### 17.2. There Must Be No Gaps in the Log Chain

To recover from S0 to S*, you need contiguous, properly ordered, valid log segments. If a piece is missing, you cannot simply skip over it and treat the resulting state as accurate.

### 17.3. A Live WAL Is Not a Backup

If the WAL and data files sit on the same failing device, both can be lost. A backup belongs in an appropriate failure domain with encryption, access controls, retention, and tested restores.

### 17.4. Restoring Can Resurrect Legitimately Deleted Data

If a backup predates a deletion request, restoring that older backup can reintroduce deleted records. You need a process to reapply deletion decisions, an appropriate deletion ledger/tombstones, and verification before reopening data to broad access.

## 18. RPO, RTO, and the Durability Contract

**RPO (Recovery Point Objective)** is the maximum acceptable data loss measured in time or state. **RTO (Recovery Time Objective)** is the target time to restore service.

Examples across workloads:

| Case | Goal | Design considerations |
|---|---|---|
| Regenerable session cache | Can lose some state on node death | Lighter durability, TTL, and regeneration |
| ACKed Order/Inventory | Must not lose changes within commitment | Durable log + appropriate write concern/failover |
| Telemetry with device retry | Can tolerate a replay window from source | Log sync and ingest retry per contract |
| Mandatory audit trail | Very tight RPO, recovery and auditability | Durable writes, replication, backups, access controls |

### 18.1. Numbers Are Illustrative Only

Suppose a system syncs logs roughly every 1 second and ACKs before sync. On power loss, operations near the crash within the unsynced window **may** be lost; however, you cannot guarantee "at most 1 second lost" from configuration alone without inspecting the scheduler, backlog, filesystem, and ACK semantics.

If each write must wait for sync/replication to reach the required milestone before ACK, the risk window for those failures shrinks, trading off latency and availability.

### 18.2. Recovery Time Depends on Log Size and Rebuilds

RTO is more than process restart time. It can include:

~~~text
Restart / leader election
  + read checkpoint/manifest
  + replay WAL
  + rebuild required memtables/indexes
  + replica catch-up
  + consistency verification
  + cache warming
  + return traffic
~~~

Long WAL replays or slow disk I/O can significantly inflate RTO. Therefore measure **startup from a real crash state**, not just running the service start command.

## 19. Performance Trade-Offs: Sync, Batching, and Group Commit

Sequential log writes still incur I/O and synchronization costs. Stronger durability guarantees usually mean each write waits longer.

### 19.1. Per-Request Flush

For each request:

~~~text
append log -> sync log -> ACK
~~~

This reduces the unsynced write window, but if every request pays its own sync, throughput is bounded by flush cost.

### 19.2. Group Commit

Instead of syncing each request individually, the engine can batch multiple log records:

~~~text
Request A -> append LSN 100
Request B -> append LSN 101
Request C -> append LSN 102

Sync log through >= LSN 102

ACK A, B, C per protocol
~~~

A single sync serves multiple requests, reducing amortized cost. The trade-off involves batch wait time, scheduler behavior, queue depth, and p99. **Group commit does not necessarily weaken durability** if ACKs are sent only after the sync/commit milestone required by policy.

### 19.3. Periodic Sync

Some configurations allow ACKing before sync and syncing on an interval. This can raise throughput while creating a window of ACKed-but-unsynced writes on host/power failure. State the resulting RPO honestly and test it.

### 19.4. Skipping the WAL

Some engines allow disabling the WAL for certain workloads—for instance, regenerable data or ingestion already backed by another replay source. This is a **durability-for-throughput trade-off**, not a "free" optimization.

If business data cannot be regenerated, turning off the WAL while still returning durable-looking ACKs breaks the contract.

### 19.5. Append Speed Depends on More Than Disk MB/s

Factors include:

- Size of each log record.
- Sync/flush frequency.
- Group commit batch size and wait window.
- Number of writers, partitions, and hot keys.
- Checksum and serialization overhead.
- Compression and encryption.
- Replication round-trip latency.
- Flush/compaction backpressure.
- Storage p95/p99 latency and controller caches.

Benchmarks must examine **throughput alongside tail latency and recoverability**, not merely steady-state writes/sec.

## 20. Bad Data and Corruption: A WAL Is Not a Silver Bullet

A WAL protects against certain crash scenarios, not every data error.

### 20.1. Bad Logic Still Gets Durably Logged

If an application writes the wrong price or updates the wrong tenant and commits, the WAL faithfully preserves that mistake. Recovering from a WAL does not automatically fix business logic bugs.

### 20.2. Log and Data File Corruption

When a storage device malfunctions, either the WAL or SSTables can become corrupted. You need checksums, alerting, replicas/backups, and repair procedures. Never treat a WAL as a completely independent copy when it sits on the same device as data files.

### 20.3. Silent Data Corruption

A hardware or software fault can corrupt bytes without crashing immediately. Record/file checksums, scrubbing, backup verification, and replication repair help detect or recover depending on architecture.

### 20.4. Malware/Ransomware and Accidental Deletion

If a process with write permissions corrupts both the WAL and data files, a local WAL is not enough. You need backups in a separate failure domain and permission boundary, retention/versioning policies, and recovery testing.

## 21. Security and Sensitive Data Lifecycle in Logs

A WAL can contain **sensitive data that has already been updated or deleted from the main table**. For example, when changing a user's email from an old address to a new one, the log may still hold mutations referencing the old address for some time.

### 21.1. Encrypting Logs and Backups

Evaluate:

- Encryption at rest for WAL, snapshots, and archives.
- Encryption in transit when shipping logs to replicas/backups.
- Log read access, file permissions, and auditing.
- Key management and rotation.
- Log handling policies upon subject erasure requests.
- Preventing debug logs or crash dumps from leaking sensitive payloads.

Never assume that because data was deleted from the current document, it is gone from WALs, backups, or replicas.

### 21.2. Data TTL Differs from Log Retention

Session data may have a 15-minute TTL while logs or snapshots persist much longer per retention policy. The system must enforce explicit retention limits and protections rather than assuming a record's TTL automatically erases every copy.

### 21.3. WAL and Cryptographic Erasure

In systems encrypted at appropriate granularity, destroying keys can render remaining ciphertext unreadable. However, this is only meaningful when no plaintext or other key copies remain and key management supports it. It does not replace inventorying logs, backups, and derived copies.

## 22. Designing Observability for WAL and Recovery

A WAL-enabled system lacking observability may discover too late that logs are growing without bound or that crash recovery takes hours.

| Category | Metrics to monitor | Meaning |
|---|---|---|
| Log write | WAL append throughput, bytes/s, records/s | Log write load |
| Sync | fsync/fdatasync p50/p95/p99, sync backlog | Durability latency |
| ACK | Write latency and write concern failures | At which milestone clients receive ACK |
| Segments | Segment count, total bytes, oldest needed LSN | Whether logs are growing abnormally |
| Checkpoint | Checkpoint age, durable watermark | How far recovery must replay |
| Flush | Memtable flush duration, pending flushes | Whether primary storage keeps up with ingest |
| Compaction | Backlog, write amplification, disk headroom | Storage pressure |
| Replay | Records replayed, recovery duration, replay failures | Actual recoverability |
| Corruption | Checksum errors, truncated records, disk faults | Risk of correctness loss |
| Replication | Leader/follower log lag, committed vs. applied index | Whether replicas keep up |
| Backup | Archived log gaps, snapshot age, restore drills | Whether PITR is viable |
| Capacity | WAL disk free, write stalls, ENOSPC | Avoiding write outages |

### 22.1. Alert on Trends, Not Just Current Usage

If the WAL generates 100 GB/hour while cleanup only frees 50 GB/hour, disk usage will grow indefinitely even if plenty of space remains today. Monitor **generation rate, reclamation rate, oldest retained segment, and time-to-disk-full forecasts**.

### 22.2. Recovery Time Must Be Measured

Run controlled crash/restore tests to measure:

- Time from restart to ready state.
- Number of log records/bytes replayed.
- Any missing or duplicated ACKed mutations.
- Any orphan files or manifest errors.
- How long replicas take to catch up.
- Whether cache warming spikes latency after recovery.

### 22.3. Do Not Log Secret Data for WAL Debugging

Engine or application logs may touch sensitive keys/values. Metrics typically only need sizes, LSNs, checksum status, and protected aggregate IDs—never dump raw personal payloads or tokens.

## 23. A Java Example of a Durability Contract

To highlight the API rather than writing a production storage engine, we model write outcomes:

~~~java
public record WriteRequest(
    String tenantId,
    String key,
    String value,
    String commandId
) {}

public enum DurabilityLevel {
    MEMORY_ACK,
    LOCAL_DURABLE,
    REPLICATED_DURABLE
}

public record WriteReceipt(
    String commandId,
    long sequence,
    DurabilityLevel achieved
) {}

public interface DurableKeyValueStore {
    WriteReceipt put(
        WriteRequest request,
        DurabilityLevel required
    ) throws StorageUnavailableException;
}

class StorageUnavailableException extends Exception {
    StorageUnavailableException(String message) {
        super(message);
    }
}
~~~

This interface is solely a **model for discussing contracts**, not a claim that existing databases expose these exact three levels or that every cluster can ACK at `REPLICATED_DURABLE`.

### 23.1. Why Return a Receipt?

A response can carry `commandId`, `sequence`, and achieved durability milestone so the application knows what was guaranteed. Still, **a receipt is not absolute proof if the implementation lies**; its trustworthiness depends on the DB protocol and real fault testing.

### 23.2. Pseudocode for a Simple Log Writer

~~~text
write(command):
    validate command and idempotency
    append framed record with sequence and checksum
    request sync according to required durability
    await required durable/replication boundary
    apply/confirm mutation in state machine
    return receipt
~~~

This is a conceptual sketch. A real storage engine must also handle concurrent writers, ordering, group commit, checkpoints, transaction records, crash recovery, checksums, metadata atomicity, full disks, and corruption. **Do not use this pseudocode to build a production WAL.**

### 23.3. Conditional Operations Are Still Needed Separately

A WAL does not replace CAS:

~~~text
UPDATE Inventory
IF available >= requestedQty
THEN decrease available
~~~

Even if two writes are durably logged, failing to check the condition atomically still lets the system durably persist an invalid state.

## 24. Case Study: Power Loss Mid-Order Write

Suppose an Order service uses an LSM engine with a WAL. At 10:00:00:

~~~text
Order O-100:
    status = PENDING
    version = 7
~~~

The client sends:

~~~json
{
  "commandId": "confirm-9001",
  "orderId": "O-100",
  "expectedVersion": 7,
  "action": "CONFIRM"
}
~~~

A conceptual timeline:

| Milestone | Event |
|---|---|
| T1 | Engine checks version/status via transaction or conditional write |
| T2 | Append mutation to WAL |
| T3 | WAL reaches required durability milestone |
| T4 | Mutation appears in memtable/state machine |
| T5 | ACK returned with `commandId` and version 8 |
| T6 | Power loss before memtable flushes to SSTable |
| T7 | Restart; recovery replays required logs |
| T8 | Order returns to `CONFIRMED` version 8 |

If the durability model required local sync before ACK, a **process/host crash within the supported fault model** after T5 must leave enough log or state to reconstruct the update. If the system ACKed at the log buffer, the update can be lost on power outage; that is a difference in commitment that cannot be hidden behind "the database has a commit log."

### 24.1. Client Never Receives ACK

If power fails right after T3/T4 but before T5, the client does not know whether the command committed. When retrying the same `commandId`, the Order service needs idempotency or a reconciliation outcome:

~~~text
confirm-9001 already executed:
    return existing confirmation

confirm-9001 not yet executed:
    evaluate state and attempt command safely
~~~

Version 8 alone only shows state changed—it does not inherently prove *which command* performed the change unless the system records `commandId`.

### 24.2. Sagas Still Involve Payment/Inventory

Recovering Order `CONFIRMED` does not mean the Payment gateway completed or Inventory was reserved. Maintain separate workflow state and reconcile each aggregate. The WAL only helps the Order store recover the state it committed.

## 25. Case Study: High-Throughput Telemetry Ingest

A system receives 100,000 events/s. Devices can resend events for 24 hours, and data enters a durable queue before writing to NoSQL.

Two architectural options to evaluate:

1. **NoSQL writes require strong durability before ACK:** lower risk of data loss in the NoSQL tier, though sync/replication may increase latency and limit throughput.
2. **NoSQL writes ACK at a weaker milestone, backed by a durable upstream log:** can raise throughput, yet requires replay protocols, idempotency, and reconciliation so events are not lost across failure windows.

You cannot pick Option 2 merely by saying "upstream already has a queue." You must prove:

- Queue ACKs have durable persistence and adequate retention.
- Consumer checkpoints advance only after an appropriate NoSQL write milestone.
- Replaying the same `eventId` does not create duplicate logical events.
- NoSQL does not falsely ACK when downstream durability is insufficient.
- The pipeline can catch up after the maximum expected downtime.

### 25.1. Consumer Checkpoints Differ from Storage Checkpoints

A message broker consumer offset only tracks ingestion workflow progress. A storage checkpoint/WAL LSN tracks which data files are protected. Both must coordinate by contract; they do not align automatically.

### 25.2. If NoSQL Loses Some ACKed Data

When replaying from a durable queue, you must know which events are missing. Stable `eventId` values, conditional inserts/idempotency, and sequence reconciliation can rebuild state, provided the queue still retains the data and consumer checkpoints have not advanced past safety.

## 26. Fault Testing: Don't Test Only the Happy Path

A durability test suite must state its fault model explicitly. Scenarios:

### 26.1. Process Kill Before and After ACK

1. Write N records with unique `commandId` values.
2. Kill the process at random times before/after ACK.
3. Restart and count recovered records.
4. Verify every operation **ACKed at the target durability level** survives within the supported fault model.
5. Un-ACKed operations may or may not be present; the application must handle unknown outcomes.

### 26.2. Host Reboot / Power Failure

Process kills do not fully test `fsync`. Use a test environment capable of safely simulating forced reboots or power loss within infrastructure limits. Compare outcomes against the contract for each sync policy.

### 26.3. Crash Between Flush and Manifest Update

Inject kills after an SSTable is written but before metadata commits, and vice versa at engine fault-injection points. Recovery must neither lose ACKed mutations nor accept an incomplete file as valid.

### 26.4. Truncated WAL Tail

Simulate an incomplete final record. Recovery must detect it via framing/checksums and handle it per protocol without losing previously committed records.

### 26.5. Mid-Segment Corruption

Simulate a bad checksum in the middle of a log region considered durable. The system must surface an error or recover from healthy replicas/backups if available, rather than silently skipping records.

### 26.6. Disk Full

Fill the WAL volume on a test node. Verify the system stops ACKing writes at its durability level when unable to persist durably, surfaces clear errors, and recovers once space is restored.

### 26.7. Flush/Compaction Backlog

Throttle I/O to slow down memtable flushes. Observe WAL growth, write stalls, and recovery time. Verify the system applies backpressure rather than pruning segments prematurely.

### 26.8. Replica Death and Leader Failover

Have the leader ACK under the chosen write concern, then terminate the node. Verify the new leader retains all operations required under the fault model and followers catch up in order.

### 26.9. PITR with a Missing Archive Log Segment

Restore a snapshot alongside logs missing a segment. The system must not claim exact recovery up to target time when the log chain is broken. Report the RPO gap or pick another snapshot/log range.

### 26.10. Restore After a Deletion Request

Restore a backup taken before a user was legitimately deleted. Verify workflows enforce the deletion ledger/retention policy and prevent deleted data from resurfacing against policy.

## 27. Common Misconceptions

### "WAL is enabled so no write can ever be lost"

Durability depends on ACK milestone, sync mode, storage hardware, replication, and fault model. Writes still sitting in buffers can be lost on crash.

### "`write()` succeeded so it's on disk"

Not necessarily. Bytes may still be in the OS page cache. Understand `fsync` or equivalent mechanisms.

### "Calling `fsync` on one file guarantees all rename metadata is durable"

Not by default on every system; file, directory, and manifest sync ordering must be right.

### "WAL is always written before the RAM memtable changes"

The write-ahead rule governs durable data boundaries and recovery. Some engines buffer or update RAM before log sync while still managing commit/visibility safely.

### "Data flushed to SSTable means all WALs can be deleted immediately"

Not if metadata hasn't committed, other memtables still depend on the segment, or transactions/replicas/backups/checkpoints still need the log.

### "Compaction and flush are the same"

Flush converts a memtable into a data file; compaction merges data files and manages versions/tombstones.

### "WAL is a complete backup"

No. A live WAL may share the same failure domain as data files and does not cover all faults or accidental deletes. PITR needs aligned snapshots and an unbroken log chain.

### "Quorum means every replica has applied the data"

A consensus log can commit before every follower's state machine applies it. Read consistency is a separate decision.

### "Local durable ACK means failover always preserves writes"

If the leader dies permanently before replicating and the contract only required local durability, surviving nodes may lack the data.

### "It's fine if WAL replay resends emails"

Storage replay must never trigger external side effects on its own. Email and payment actions require idempotency and workflows.

### "The LSN is the business idempotency key"

Retrying a command can generate multiple log entries/LSNs; you need a separate `commandId`.

### "With a 7-day TTL, WAL entries for that record are deleted on day 7"

Log retention serves recovery, replication, and backups—it is not the same as a business record's TTL.

### "No need to test power loss because killing the process is enough"

Killing a process can leave the OS page cache intact. They are two different fault models.

### "Just add nodes to write WAL faster"

A hot partition or a sync/IOPS-bound storage device can remain a bottleneck. Measure tail latency and actual bottlenecks.

### "Successful recovery means all data is correct"

An engine can durably recover a logically wrong business update. You still need validation, constraints, reconciliation, and backups.

## 28. Durability Design Process for a NoSQL Workload

1. **Classify the data:** can it be regenerated? What is the impact of losing one ACKed record?
2. **Define the fault model:** process crash, host power loss, disk failure, permanent node loss, region outage.
3. **Lock down RPO/RTO:** acceptable data-loss window and recovery time.
4. **Choose ACK milestone:** append, local sync, replica ACK, or quorum durable per actual capabilities.
5. **Verify WAL/commit log:** format, sync policy, segment rotation, and transaction scope.
6. **Design data files/checkpoints:** flush, manifest, LSN watermark, and log retention.
7. **Design replication:** consistency, failure domains, leader failover, catch-up, and rollback.
8. **Design idempotency:** `commandId`, duplicate detection, and unknown-outcome handling.
9. **Design backups/PITR:** consistent snapshots, log archiving, restore drills, and retention.
10. **Protect security:** encryption, log access permissions, and sensitive-data retention.
11. **Benchmark:** throughput and p95/p99 across append/sync/write/restore.
12. **Fault injection:** crash tests across ACK/flush/checkpoint boundaries.
13. **Production monitoring:** disk headroom, oldest needed log, checkpoint lag, and recovery metrics.

### 28.1. Decision Record Template

~~~text
Data category: order_events
Owner: Order Service
Source of truth: Order aggregate store
Business invariant: confirmed state cannot be silently lost

Durability:
  requiredAckBoundary = per deployed DB write concern
  supportedFaultModel = process/host crash plus selected node failures
  WAL enabled = yes
  sync/replication policy = explicitly configured and verified

Storage:
  WAL segments rotated by engine
  memtable flush -> SSTable
  manifest/checkpoint updates verified before log deletion

Recovery:
  replay from safe checkpoint
  records checked for corruption/truncation
  commandId used for external retries
  outbox/consumer idempotency for downstream effects

Backup/PITR:
  separate snapshot and archived logs
  periodic restore tests and log-chain verification

Monitoring:
  WAL bytes, oldest LSN needed, fsync p99
  flush backlog, replay duration, replication lag
  disk headroom and unknown-outcome writes
~~~

Do not copy this template mechanically for caches or arbitrary NoSQL systems; RPO/RTO values and ACK milestones must match real requirements and product guarantees.

## 29. Hands-On Exercises

### Exercise 1 — ACK Before Sync

An engine appends to the WAL in the OS page cache and immediately ACKs. It syncs the log roughly every 500 ms.

Requirements:

1. Distinguish a process kill from a power failure.
2. Explain why ACK does not mean durable across power loss.
3. Propose ways to strengthen durability and describe the impact on p99 latency.
4. Explain why you cannot state an exact RPO solely from the sync interval setting.

### Exercise 2 — Crash Before Flush

Order O-100 version 7 is updated to version 8, the WAL reaches the required durable milestone, and the client receives ACK. The node dies before the memtable flushes.

Describe the recovery steps, replay conditions, and expected post-restart outcome.

### Exercise 3 — Flush Succeeded Before Manifest Update

A new SSTable is written to disk, yet the worker dies before the manifest points to it.

Explain why the WAL cannot be deleted early, how to handle the orphan SSTable, and how to establish a safe checkpoint milestone.

### Exercise 4 — WAL Segment Spanning Multiple Column Families

Segment 42 holds mutations for collections A and B. Collection A has flushed completely; B has not.

May segment 42 be deleted? List the conditions to verify and how to track the oldest needed LSN.

### Exercise 5 — Transactions and Replay

A transaction writes two records, then the engine crashes after writing part of the changes to data files and before the commit marker.

Analyze when undo/redo are required, and why an LSM engine may structure recovery differently from a page-oriented engine.

### Exercise 6 — Group Commit

Workload is 1,000 requests/s, each generating a small log record. One setup syncs per request; another group-commits 20 requests before syncing.

Compare average `fsync` cost, batch latency, tail-latency impact, and the conditions required for both to achieve strong durability.

### Exercise 7 — Local Durability vs. Quorum

The leader writes durably to its local log and ACKs before replicating. The leader then suffers permanent hardware failure.

Analyze the possibility of write loss on the remaining cluster. Design an alternative ACK strategy to tolerate single-node loss under an appropriate topology.

### Exercise 8 — Timeout After Commit

A client sends `ReserveStock` with `reservationId` R-1. The database commits and logs to the WAL, but the response times out and the client retries.

Why does the WAL not automatically prevent deducting inventory twice? Design idempotency using `reservationId` and an outcome reconciliation flow.

### Exercise 9 — PITR Missing a Log Segment

You have a snapshot at LSN 1000 and archived logs from 1001 to 1200, but the segment covering 1100–1120 is missing. Explain why exact recovery to 1200 cannot be claimed and propose ways to detect and prevent log gaps.

### Exercise 10 — Mid-WAL Corruption

Recovery encounters a bad checksum in the middle of a segment containing ACKed entries. Why must you not skip the record and continue? When can you recover from replicas/backups, and what status must be reported?

### Exercise 11 — Hotspot and Disk Full

A node generates WAL at 150 MB/s while flushes/cleanup free an average of 90 MB/s.

Identify the capacity trend, metrics to alert on, backpressure measures, and why manually deleting old logs can break recovery.

### Exercise 12 — Sensitive Data

A user requests profile deletion. The main document is deleted, yet archived WALs and old backups may still contain that data.

Build a data inventory of copies, define retention/deletion mechanisms under applicable policy, and explain the limits of soft deletes or cryptographic erasure.

---

**Conclusion:** The write-ahead log / commit log is a foundational mechanism enabling NoSQL databases to **recover accepted changes when primary data files have not yet been durably persisted**. Yet real guarantees do not come from the word "WAL"; they come from **write ordering, sync and ACK milestones, commit rules, checkpoints, replay, log retention, replication, and backup/restore processes**. Sound design distinguishes **in-RAM logs from durable logs, crash recovery from point-in-time recovery, LSNs from idempotency keys, and local durability from distributed commit**, and tests those boundaries under realistic faults. Only when every milestone is explicitly defined and measured can a system make trustworthy durability claims after failures.
