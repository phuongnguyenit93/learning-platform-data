# Write Acknowledgments, Disk Sync, and Potential Data-Loss Windows

## 1. Why "Write Succeeded" Is Not Enough to Say Data Is Safe

A Java application sends an order-creation request to a NoSQL database. The server responds with success:

~~~json
{
  "orderId": "order-9001",
  "status": "CREATED"
}
~~~

The buyer sees the order created and proceeds to payment. A few milliseconds later, a database node loses power, suffers a drive failure, or is replaced during failover. Does `order-9001` still exist?

You cannot answer solely from seeing HTTP 200. You must determine **after which step the write acknowledgment was sent**:

1. Server received the request from the network.
2. DBMS applied the change in memory.
3. Operation was written to the journal/commit log.
4. Journal/commit log was synced to the storage device.
5. One or more replicas received and acknowledged the change.
6. Change reached commit criteria under the cluster protocol.
7. API returned the result to the client.

Not every NoSQL DBMS executes these exact steps in this exact order. Some use a WAL or commit log, some store primarily in memory with optional persistence, and some are managed services where you do not control per-node `fsync`. ACK rules also vary by system and configuration.

**Lesson goal:** understand each milestone and answer: **against which failure modes is acknowledged data durable, what data can still be lost, and how must clients handle timeouts?**

### 1.1. Typical Use Cases

- A **cache** can tolerate losing data and regenerate it from the source.
- A **login session** might tolerate loss by asking users to sign in again.
- A **telemetry event** might be lost permanently if devices cannot resend it.
- An **order** confirmed to a user carries serious business consequences if it vanishes.
- A **payment** or **audit record** may carry strict retention and reconciliation obligations.

The same NoSQL technology can serve multiple data classes, yet you should not apply **one single durability level** blindly to all of them.

### 1.2. Learning Outcomes

After this lesson, you should be able to:

- Distinguish **memory write, buffered write, flush, `fsync`, and journal commit**.
- Interpret **write concern, consistency level, and replica acknowledgment**.
- Distinguish **durability, consistency, availability, atomicity, and backups**.
- Analyze failure modes: process crash, OS crash, power loss, drive loss, node loss, zone loss, and region loss.
- Understand write-acknowledgment principles in MongoDB, Cassandra, DynamoDB, and Redis.
- Approximate **the data-loss risk window** under explicit assumptions.
- Design idempotent retries when requests time out even though the operation may have committed.
- Design monitoring, backups, recovery, and safe drills in test environments.

---

## 2. Four Distinct Guarantees Often Confused

| Term | Practical question | What does it NOT guarantee by itself? |
|---|---|---|
| **Acknowledgment** | Which conditions must be met before the server reports success? | Every replica holds durable data |
| **Durability** | After a defined failure model, can data be recovered? | Every client immediately sees the data |
| **Consistency** | Under what rules do reads/writes observe state? | Data was `fsync`ed or backed up |
| **Atomicity** | Do changes in one transaction commit/roll back together? | The system survives region loss |

**Availability** is a fifth axis: whether the service keeps processing requests when some components are down. Waiting for more replicas or journal sync strengthens durability against certain failures, while potentially increasing latency or rejecting writes when insufficient nodes are reachable.

### 2.1. Durability Must Be Bound to a Failure Model

A system may preserve data across a process crash yet lose everything on total node failure if only one copy exists.

Failure classes:

| Failure class | Example | What can be affected? |
|---|---|---|
| Process crash | DBMS killed or crashes internally | Process memory, in-flight operations |
| OS crash | Kernel panic, abrupt reboot | Unsynced OS page cache |
| Power loss | Host loses electrical power | Unprotected RAM and storage caches |
| Drive failure | Unrecoverable SSD/HDD failure | Any data stored solely on that drive |
| Node loss | Machine and volume become unusable | Data copies on that node |
| Zone loss | Loss of an infrastructure fault domain | All nodes inside that zone |
| Region loss | Loss of an entire geographic region | Data confined to that region |
| Logical error | Accidental delete, bad migration | Can propagate to all replicas |
| Security incident | Unauthorized delete/modification | Unprotected source, replicas, backups |

An **`fsync`** can protect against an OS crash when the storage device honors its durability contract, yet cannot save a physically destroyed drive. **Replication** helps survive single-node loss, yet if an accidental delete replicates to every node, replication cannot bring back old data.

### 2.2. Reading Back the New Value Does Not Prove `fsync`

Example:

~~~text
WRITE order-9001
ACK
READ order-9001 -> found
~~~

If the record sits in RAM or on a replica without physical sync, a read can still return the new value. That proves **visibility** along the read path used—it does not prove **durability** across power loss.

Conversely, a record may be durable on the primary while a lagging secondary read does not return it yet. That is **read consistency / replication lag**, not necessarily data loss.

## 3. How Does a Write Travel from Client to Disk?

A journal/commit-log system can be pictured as:

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant S as DBMS node
    participant M as Memory / memtable
    participant L as Journal / commit log
    participant OS as OS page cache
    participant D as Storage device
    participant R as Replica

    C->>S: Write order-9001
    S->>L: Append log record
    S->>M: Apply in-memory state
    L->>OS: Buffered write
    OS->>D: Sync per policy
    S->>R: Replicate write
    R-->>S: Replica ACK
    S-->>C: ACK per config
~~~

**This is a conceptual model.** Exact paths, ordering, and ACK criteria differ across DBMSs; never treat this diagram as an exact physical specification for every engine.

### 3.1. Request Reached the Server

Sending bytes over TCP does not mean the DBMS processed the write. The host can crash after receiving packets but before committing to the engine.

### 3.2. In-Memory Modification

The engine updates a memtable, buffer pool, or another memory structure. This keeps latency low, though RAM-only state vanishes on power loss.

### 3.3. Append Journal or Commit Log

Many storage engines sequentially append a **log with enough detail to replay** upon restart. This recovers updates not yet flushed to main data files.

Yet merely calling a log file write **does not guarantee contents have been synced out of volatile cache layers**.

### 3.4. Sync to Storage Device

The engine may ask the OS for `fsync`/`fdatasync` or an equivalent sync. That is a distinct milestone from "log appended."

### 3.5. Replication

The node may forward the write to replicas, which acknowledge at their own level. A replica ACK does not automatically mean "fsynced."

### 3.6. Returning ACK

The DBMS returns success once **the request's acknowledgment policy** is satisfied. Hence the first question when debugging durability is: *what policy applies to this exact operation?*

---

## 4. Write, Flush, `fsync`, and Buffers

### 4.1. Application Buffers

A write in Java may sit inside a library buffer without even reaching the OS.

Example:

~~~java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

try (FileOutputStream file = new FileOutputStream("demo.log");
     BufferedOutputStream stream = new BufferedOutputStream(file)) {

    stream.write("order-9001".getBytes(StandardCharsets.UTF_8));
    stream.flush();

    // BufferedOutputStream.flush() does not automatically mean
    // all bytes have been fsynced to the storage device.
}
~~~

This snippet illustrates differences across buffer layers; **never use it as a production WAL mechanism**.

### 4.2. OS Page Cache

The OS can accept writes into memory pages, mark them dirty, and flush later:

~~~text
Application write()
   |
   v
OS page cache (dirty pages)
   |
   v
Storage device at flush/sync time
~~~

If the DBMS process crashes while the OS stays alive, OS cache data may survive. If the OS crashes or power fails, unsynced pages can be lost.

### 4.3. `fsync` and `fdatasync`

POSIX systems expose calls like `fsync()` and `fdatasync()` to request syncing contents and required metadata per OS/filesystem/storage contracts.

Notes:

- A library `flush()` may only move bytes from user-space buffers to the kernel.
- `fsync()` governs local durability under OS/storage contracts, not independent copies.
- Creating or renaming files involves directory metadata details affecting crash consistency.
- Drives or controllers with unprotected write-back caches are a risk during power loss.
- SSDs with **power-loss protection**, storage configs, and cloud providers differ in guarantees.

Never build a custom WAL algorithm solely by calling a sync function without understanding recovery, metadata, write ordering, and hardware behavior.

### 4.4. Distinct Meanings of Milestones

| Milestone | What you generally know | What you must NOT infer |
|---|---|---|
| Server accepted request | Request reached processing layer | Committed |
| Applied in memory | New state exists in RAM | Survives OS crash |
| Log appended | Write entered log I/O path | Log physically synced |
| Local `fsync` completed | Storage confirmed sync per contract | Durable replica exists elsewhere |
| Replica acknowledged | A replica met its response condition | That condition is always `fsync` |
| Quorum acknowledged | Enough replicas responded per policy | Survives every failure model |
| API HTTP 200 | Application returned success | Events, emails, caches, backups all updated |

**Conclusion:** "written" must always name a concrete milestone.

## 5. Write-Ahead Log and Crash Recovery

A **write-ahead log (WAL)**, journal, or commit log lets a DBMS replay required operations if main data structures had not flushed yet.

~~~mermaid
flowchart TD
    A["Write request"] --> B["Append log"]
    A --> C["Update in-memory state"]
    B --> D{"Log synced per policy?"}
    D -->|"No"| E["Risk window on crash"]
    D -->|"Yes"| F["Can replay log after restart"]
    C --> G["Flush data / memtable"]
    G --> H["Data files / SSTables"]
    F --> I["Crash recovery"]
~~~

### 5.1. Why Not `fsync` All Main Data Files Every Time?

Indexes and documents live at scattered locations. Appending sequentially to a log cuts random I/O and batches writes. Main data files catch up later during flushes or compaction.

Thus, a write may **not yet reside in an SSTable** while still being recoverable from a durable commit log.

### 5.2. Appending to the Log Is Insufficient Without Sync

If a write sits only in the OS cache of the log with no other durable copy, power loss wipes both RAM and the log.

### 5.3. Log Rotation and Recovery

The engine must manage:

- Which log segments still require replay.
- Which snapshot/checkpoint proves main data files are safe.
- Log ordering and checksums.
- Handling corrupted or truncated tail segments.
- Conditions for pruning old logs after flushes/compaction.

Hence "has a WAL" is not enough to establish durability; **you must know when the WAL becomes durable and how recovery works**.

## 6. Replication and How Many ACKs Are Awaited

Suppose a cluster has three copies:

~~~text
Replica A (leader/coordinator)
Replica B
Replica C
~~~

ACK policy may require:

- Only A responds.
- A responds after journal sync.
- Two of three replicas respond.
- Two replicas meet a specific durability condition.
- All replicas respond.

Distinguish **the number of acknowledgments** from **what each acknowledgment guarantees**.

### 6.1. Quorum

With replication factor 3:

\[
Q=\left\lfloor\frac{3}{2}\right\rfloor+1=2.
\]

Two ACKs form a numerical majority, yet **do not automatically prove both replicas ran `fsync`**.

Some systems ACK on durable commits; others ACK upon writing to memory or an unsynced commit log, depending on configuration.

### 6.2. Quorum Reads/Writes

In distributed models, \(R+W>RF\) ensures read and write replica sets overlap:

\[
R+W>RF.
\]

Yet intersection does not automatically yield serializable transactions or linearizability if clocks, concurrent writes, conflict resolution, or protocol nuances intervene. Check the exact DBMS contract.

### 6.3. Independent Failure Domains

Three replicas on three machines in the same rack do not protect well against rack failure. To survive zone or region outages, place replicas across appropriate **failure domains** and test failover/DR procedures.

### 6.4. Replication Does Not Replace Backups

An accidental delete can be acknowledged and replicated to all three nodes. That is a **durably stored yet logically wrong** change. Backups, point-in-time recovery, and auditing address this class of logical risk.

---

## 7. Scope of Potential Data Loss

This table is a general mental model, not a guarantee for a specific product.

| Failure mode | RAM only | Local synced log | Independent durable replica |
|---|---|---|---|
| Process crash | May lose data | Can replay | Another copy exists |
| OS crash | Unsynced buffers may lose | Can recover | Additional recovery copy |
| Power loss | Volatile state lost | Depends on storage contract | Can recover from peer |
| Drive failure | Local copy unusable | `fsync` cannot save dead drive | Replica can recover |
| Node loss | Local copy unavailable | Insufficient if only on that node | Depends on surviving replicas |
| Zone loss | Copies in zone may be lost | Local sync won't survive zone | Requires cross-zone copies |
| Region loss | Copies in region insufficient | Does not survive region outage | Requires multi-region / external backups |
| Replicated accidental delete | Valid data can be lost | Log durably records bad delete | Replicas hold the delete too |

### 7.1. "Can Lose" Does Not Mean "Guaranteed to Lose Every Time"

Even when ACKing before `fsync`, many crashes still recover data if flushes happened in time or another replica held it. However, **durability must never rely on luck**.

### 7.2. Strong ACKs Still Need a Failure Model

A meaningful engineering contract states:

> Writes acknowledged under policy X survive single-node loss provided at least Y durable replicas in independent failure domains remain healthy.

Never simply write "the DB guarantees zero data loss."

## 8. Estimating the Data-Loss Risk Window

Assume a hypothetical config ACKs before log sync with no other durable replica during the unsynced window.

Let:

- \(r\): writes/sec.
- \(\Delta\): duration data remains unprotected.
- \(s\): average payload size.

Writes at risk:

\[
N_{\text{risk}}\approx r\times\Delta.
\]

Logical payload volume at risk:

\[
B_{\text{risk}}\approx N_{\text{risk}}\times s.
\]

### 8.1. Example

~~~text
Rate: 2,000 writes/sec
Assumed unsynced window: 1 second
Payload: 800 bytes/write
~~~

\[
N_{\text{risk}}\approx2000.
\]

\[
B_{\text{risk}}\approx2000\times800
=1\,600\,000\text{ bytes}\approx1.6\text{ MB}.
\]

This is a **hypothetical scenario estimate**, not a maximum loss cap guaranteed by MongoDB, Cassandra, Redis, or any other service. Syncs can lag, write rates spike, and replicas vary in state.

### 8.2. Commit Point Differs from Replica Receipt Point

Example:

~~~text
Latest accepted sequence: 960
Local synced sequence:   950
Replica B received:      940
Replica C received:      935
~~~

You cannot automatically conclude exactly 25 records will be lost. The outcome depends on ACK policy, commit point, recovery capability, and leader election rules.

### 8.3. Never Mix Different Types of Lag

- **Fsync lag:** recent data not yet synced on one node.
- **Replication lag:** another replica has not caught up.
- **Index/search lag:** read models lack recent state.
- **Backup lag:** latest recovery copy predates current writes.

These four metrics answer four different questions.

---

## 9. RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss (in time or state) when recovering from a defined incident.
- **RTO (Recovery Time Objective):** target time to restore service to acceptable operation.

Examples:

| Class | Desired RPO | Recovery requirement |
|---|---|---|
| Regenerable cache | Can lose entire cache | Recover via cache warming |
| Short-term debug logs | Can lose most recent interval | Does not block main path |
| ACKed orders | Must not lose ACKed writes in failure model | Recovery and reconciliation |
| Critical audit | Minimize loss and tampering | Durable evidence and traceability |

### 9.1. RPO Is More Than the `fsync` Interval

Real RPO also depends on replication, backups, log retention, DR topology, message brokers, external data, access controls, and restore mechanics.

Strict local `fsync` does not yield RPO = 0 upon losing an entire volume or region unless copies exist in another failure domain.

### 9.2. RTO Is More Than "Having a Backup"

Having backups that take days to restore tens of TB, rebuild indexes, and reopen APIs may still violate RTO. You must **run restore drills**, not just check that backup files exist.

### 9.3. Node-Loss Protection Differs from Logical-Error Recovery

Replication mitigates losing a physical copy. Backups/PITR recover state prior to a replicated business bug. Important data usually needs both.

---

## 10. MongoDB: Write Concern

MongoDB uses **write concern** to specify write acknowledgment guarantees.

Common fields:

- `w`: acknowledgment count/level, such as `1` or `"majority"`.
- `j`: requests journaling per MongoDB semantics.
- `wtimeout`: time limit for waiting on write concern.

### 10.1. Primary ACK

~~~javascript
db.orders.insertOne(
  {
    _id: "order-9001",
    customerId: "customer-42",
    status: "CREATED"
  },
  {
    writeConcern: { w: 1 }
  }
);
~~~

`w:1` requests primary acknowledgment per contract. It **does not automatically imply majority commit**. Under certain failovers, writes that had not met commit rules can roll back.

### 10.2. Requesting Journal

~~~javascript
db.orders.insertOne(
  {
    _id: "order-9002",
    customerId: "customer-42",
    status: "CREATED"
  },
  {
    writeConcern: {
      w: 1,
      j: true
    }
  }
);
~~~

`j:true` requests journal persistence per MongoDB semantics, helping protect against certain local crashes. Yet local journal sync **does not create another replica** and cannot save a destroyed disk.

### 10.3. Majority and Journal

~~~javascript
db.orders.insertOne(
  {
    _id: "order-9003",
    customerId: "customer-42",
    status: "CREATED"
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

This requests waiting for majority acknowledgment together with journaling and a timeout. Exact interactions among majority, journal, and commit point depend on replica set version and config.

### 10.4. Java Example

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

// Assumes database is already configured.
MongoCollection<Document> orders = database
    .getCollection("orders")
    .withWriteConcern(
        WriteConcern.MAJORITY
            .withJournal(true)
            .withWTimeout(5, TimeUnit.SECONDS)
    );

orders.insertOne(
    new Document("_id", "order-9004")
        .append("customerId", "customer-42")
        .append("status", "CREATED")
);
~~~

This illustrates configuring write concern only. Production write paths must handle exceptions, unknown commit outcomes, stable IDs, and retries.

### 10.5. Timeout Does Not Prove the Write Failed

Timeline:

~~~text
T1: Primary receives and applies write.
T2: Majority ACK not yet reached before wtimeout.
T3: Client receives write concern timeout.
T4: Replicas catch up afterward.
~~~

The write **may already exist** even when the client sees a timeout. Retrying with a new `orderId` risks creating duplicates.

### 10.6. Read Concern Differs from Write Concern

Write concern governs **write** acknowledgment; read concern, read preference, and session semantics govern **reads**.

A lagging secondary may not yet show a new record even after primary/majority ACK. Never conclude a record is not durable from one stale read.

### 10.7. Operational Checks

- Cluster default write concern.
- Which endpoints override `w` or `j`.
- Number of voting/data-bearing members.
- Journal and storage health.
- Replication lag, rollbacks, and write concern timeouts.
- Backups/PITR and recovery from node/zone loss.

## 11. Cassandra: Consistency Level and Commit-Log Sync

Cassandra receives writes via a coordinator and forwards them to replicas responsible for the partition.

### 11.1. Consistency Level

Assuming replication factor 3:

| Level | General meaning |
|---|---|
| `ONE` | One replica acknowledges |
| `QUORUM` | A quorum of replicas acknowledges |
| `ALL` | All involved replicas must respond |
| `LOCAL_QUORUM` | Quorum within the local data center |
| `EACH_QUORUM` | Quorum in each data center per contract |

CL governs **response scope**, and does not force every replica to `fsync` before ACK if commit-log sync mode does not require it.

### 11.2. Commit Log and Memtable

~~~text
Coordinator sends write
   ├── Replica A: commit log + memtable
   ├── Replica B: commit log + memtable
   └── Replica C: commit log + memtable

Coordinator ACKs once required CL is met
~~~

Memtables flush to SSTables later; commit logs serve crash recovery per engine mechanics.

### 11.3. Periodic and Batch Sync

Depending on version and config, Cassandra offers commit-log sync modes such as:

- **Periodic:** syncs on a timer; ACKs can return before the current cycle's `fsync`.
- **Batch:** syncs batches of writes per policy before acknowledging under that mode.

Illustrative configuration snippet:

~~~yaml
commitlog_sync: periodic
commitlog_sync_period: 10000ms
~~~

Verify exact parameter names, units, and supported modes in your Cassandra version. Never copy examples into production unverified.

### 11.4. Quorum Does Not Automatically Mean Two `fsync`s

If A and B ACK at commit-log/memory level before local sync finishes, simultaneous power loss on A and B still opens a risk window. Quorum raises the number of acknowledging replicas, yet **durability still depends on protection on those replicas**.

### 11.5. Hinted Handoff Is Not a Backup

Hints help absent replicas catch up under suitable conditions. They have bounded retention and never replace backups, commit-log syncing, or proper replica distribution.

### 11.6. Do Not Infer SQL Transactions from `QUORUM`

Under certain assumptions, `R+W>RF` overlaps read and write replica sets, yet Cassandra also involves timestamps, conflict resolution, and its own semantics. `QUORUM` does not automatically provide multi-partition serializable transactions.

### 11.7. Monitoring

- Commit-log sync latency and backlog.
- Mutation p95/p99 and timeouts.
- Dropped mutations.
- Memtable flushes and compaction.
- Replica availability and repair health.
- Disk pressure and failure domains.

---

## 12. DynamoDB: Managed-Service Durability

DynamoDB manages storage and replication at the service layer; applications do not configure per-node `fsync` as in self-hosted Cassandra or Redis.

### 12.1. Conditional Writes

AWS SDK for JavaScript v3 example:

~~~javascript
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import {
  DynamoDBDocumentClient,
  PutCommand
} from "@aws-sdk/lib-dynamodb";

const client = DynamoDBDocumentClient.from(
  new DynamoDBClient({})
);

await client.send(new PutCommand({
  TableName: "Orders",
  Item: {
    orderId: "order-9001",
    customerId: "customer-42",
    status: "CREATED"
  },
  ConditionExpression: "attribute_not_exists(orderId)"
}));
~~~

Conditional writes prevent silent key overwrites. If the first response is lost, a retry may hit a conditional check failure because the item already exists; **read and compare payload**, rather than blindly creating a new Order.

### 12.2. In-Region Durability Differs from Multi-Region Propagation

DynamoDB provides redundancy and durability within an AWS Region per service contract. If using global tables, cross-region replication has its own semantics and lag. A successful write in Region A **does not mean Region B already has it immediately**.

Evaluate RPO under whole-region outage against multi-region configs, backups, and real failover behavior.

### 12.3. GSI Lag Is Not Write Loss

DynamoDB GSIs use eventually consistent reads. Right after `PutItem` succeeds, querying the GSI might not show the item yet even though the base table stored it.

~~~text
PutItem on base table -> success
Query GSI by status   -> not yet visible
GetItem base key      -> may be visible with appropriate read
~~~

Never treat an empty GSI result as proof the base-table write failed.

### 12.4. Transactions Do Not Replace DR

DynamoDB transactions provide atomicity across items within service limits, yet do not guarantee instant multi-region replication or logical-error recovery backups. Keep these axes distinct.

## 13. Redis: In-Memory ACK, RDB, and AOF

Redis can run as a cache or a primary store depending on persistence settings.

### 13.1. No Persistence

~~~text
SET cache:product-8 "price=450000"
~~~

If Redis is a cache regenerable from a source, losing keys on crash may be fine. Storing unique orders on non-persistent Redis risks losing ACKed data completely on instance loss.

### 13.2. RDB Snapshots

~~~text
T0: Snapshot created.
T1: Write A.
T2: Write B.
T3: Power loss before next snapshot.
~~~

With only snapshot T0 and no durable log/replica, A and B can be lost. Account for the post-snapshot change window with RDB.

### 13.3. Append Only File

Redis AOF logs write commands for replay. Common `appendfsync` modes:

| Mode | General meaning | Trade-off |
|---|---|---|
| `always` | Syncs AOF very frequently per Redis semantics | Stronger local protection, higher latency/I/O |
| `everysec` | Periodic sync roughly once per second | Balances performance and risk window |
| `no` | Relies mostly on OS sync scheduling | Infrastructure-dependent risk |

`everysec` is not an absolute guarantee of "at most exactly one second lost" under all failures. I/O load, scheduling, and hardware behavior matter.

### 13.4. Replication and `WAIT`

~~~text
SET order:9001 "CREATED"
WAIT 1 1000
~~~

`WAIT` waits for a number of replicas to acknowledge receipt per Redis semantics. It **does not prove replicas `fsync`ed their AOF** and does not turn Redis replication into an unconditionally durable transaction.

If a Redis version adds stricter persistence-wait options, verify exact conditions and configs rather than inferring them from `WAIT`.

### 13.5. Replicas Do Not Replace Backups

An accidental `DEL` replicates and persists to AOF very reliably. Recovering data prior to a bad command requires backups, PITR, or another trusted source.

---

## 14. Summary by DBMS

| System | What to check | Common mistake |
|---|---|---|
| MongoDB | `w`, `j`, `wtimeout`, commit point, replica set | `w:1` automatically equals majority |
| Cassandra | RF, CL, commit-log sync, repair, topology | `QUORUM` automatically means `fsync` everywhere |
| DynamoDB | Service durability, region, GSI consistency, global tables | Item missing in GSI means base write failed |
| Redis | Persistence mode, RDB/AOF, `appendfsync`, `WAIT` | `WAIT` or memory ACK is always durable |
| External read models | CDC/outbox, versions, checkpoints, lag | Source DB ACK means search/cache updated |

Ranking one system as "more durable" without specifying configuration, workload, and failure mode is meaningless.

## 15. Timeouts and Uncertain Outcomes

A client sends create Order and gets a timeout. At least three possibilities exist:

~~~mermaid
flowchart TD
    A["Client sends write"] --> B{"Outcome"}
    B --> C["Request did not reach DB"]
    B --> D["DB committed, response not sent"]
    B --> E["DB committed, ACK lost in network"]
    C --> F["Client sees timeout"]
    D --> F
    E --> F
    F --> G["Cannot infer not-applied from timeout"]
~~~

### 15.1. Never Retry with a New ID

Wrong:

~~~text
First request: order-9001 -> timeout
Retry: order-9002
~~~

If the first request committed, two IDs create two Orders.

Keep them stable:

~~~json
{
  "requestId": "create-order-9001",
  "orderId": "order-9001",
  "customerId": "customer-42",
  "totalVnd": 1050000
}
~~~

### 15.2. A Controlled Retry Flow

1. Keep `requestId` and `orderId` unchanged.
2. Check stored outcome for the prior request.
3. Attempt conditional write if not yet processed.
4. On ACK, record/return a stable outcome.
5. On timeout/unknown, read state using appropriate consistency.
6. If the item exists with identical payload, treat it as completed.
7. If the ID exists with a different payload, return conflict.
8. If still inconclusive, return pending or trigger reconciliation.

**Including `requestId` in a payload does not create idempotency** unless the system checks and stores it safely under concurrency.

### 15.3. Driver Retryable Writes

Some drivers/DBMSs automatically retry eligible commands under their own protocols. That does not replace workflow idempotency across payments, inventory deductions, emails, or event emission.

## 16. Java: What Should Applications Do on Write Concern Timeout?

MongoDB Java driver example:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

public final class OrderWriter {
    private final MongoCollection<Document> orders;

    public OrderWriter(MongoDatabase database) {
        this.orders = database.getCollection("orders")
            .withWriteConcern(
                WriteConcern.MAJORITY
                    .withJournal(true)
                    .withWTimeout(5, TimeUnit.SECONDS)
            );
    }

    public void create(String orderId, String customerId) {
        orders.insertOne(
            new Document("_id", orderId)
                .append("customerId", customerId)
                .append("status", "CREATED")
        );
    }
}
~~~

This illustrates configuration, not a complete production service. When an exception is thrown, never assume every error means nothing was written.

### 16.1. Classifying Outcomes

| Outcome | How the application should reason |
|---|---|
| Full ACK | Write satisfied policy; safe to return success |
| Clear validation failure | Invalid request; do not retry unchanged |
| Duplicate key | Check whether prior request had the same ID/payload |
| Timeout / network error | Outcome may be unknown; inspect/reconcile |
| Write concern failure | Understand write may still have applied |
| Existing item matches payload | Treat idempotent request as succeeded |
| Existing item has different payload | Conflict; never overwrite blindly |

### 16.2. Re-Reading via GSI/Secondary Can Mislead

If a read model or replica lags, an empty query does not prove the source lacks the record. Use an appropriately consistent read path or stored request status.

## 17. Atomic Transactions Do Not Mean All Systems Are Jointly Durable

Suppose a business action produces:

~~~text
Order
OrderItems
InventoryReservation
OrderCreated event
~~~

If tables live in the same DBMS within supported transaction scope, atomicity groups allowed changes. Yet the event bus, email provider, and payment gateway sit **outside that transaction**.

### 17.1. Two Common Failure Windows

~~~text
DB commits Order successfully
Application crashes before publishing OrderCreated
~~~

The Order exists, yet consumers never learn about it.

~~~text
Publish OrderCreated succeeds
DB transaction rolls back
~~~

Consumers act on an Order that does not exist.

### 17.2. Transactional Outbox

~~~mermaid
sequenceDiagram
    participant App as Order service
    participant DB as Database
    participant Relay as Outbox worker
    participant Bus as Broker
    participant Consumer as Downstream

    App->>DB: Atomic Order + OutboxEvent
    DB-->>App: Commit ACK per durability policy
    Relay->>DB: Fetch pending event
    Relay->>Bus: Publish OrderCreated
    Bus-->>Relay: Broker ACK
    Consumer->>Bus: Consume
    Consumer->>Consumer: Idempotent action
~~~

Order and outbox must be written **inside the same true atomic boundary**. If the DBMS lacks matching multi-record transactions, two sequential inserts do not magically become atomic.

The broker also has its own ACK and durability policy. Consumers must tolerate receiving duplicate events.

## 18. Failover and Rollback

Suppose three replicas A, B, C:

~~~text
T0: A is leader.
T1: Client sends write X.
T2: A receives X.
T3: A ACKs X under single-node policy.
T4: A disconnects before X reaches majority commit.
T5: B becomes leader.
T6: A returns and syncs to the accepted history.
~~~

Under corresponding protocols/configs, X can roll back because it never met commit criteria prior to failover. The client got an ACK under a weak policy, yet the write vanishes from canonical history afterward.

### 18.1. Majority Commitment and Elections

Replicated DB protocols include rules protecting majority-committed writes across leader changes. Exact election, journal, and commit-point mechanics are **DBMS-specific**—never infer all guarantees merely from replica counts.

### 18.2. Unknown State

During a leader change, a write may commit while the client times out. Retrying against the new leader must reuse a stable identity. Meanwhile, lagging replicas/read models may temporarily hide the new write from reads.

### 18.3. Observability

If the DBMS exposes applied index, durable index, committed index, or replication points, they aid post-incident forensics. Always interpret these milestones using the product's exact semantics.

---

## 19. Why Are Backups Still Mandatory for Critical Data?

Multiple replicas cannot prevent:

- Propagated accidental deletes.
- Application bugs writing bad values across all nodes.
- Bad schema migrations.
- Compromised admin credentials.
- Silent logical corruption discovered days later.
- Simultaneous outages in a shared failure domain.

A recovery plan typically includes:

- Periodic snapshots.
- Logs/PITR to restore to an exact target time.
- Off-zone or off-region copies.
- Encryption, access controls, and backup-deletion protection.
- Regular restore drills.
- Cross-system reconciliation after recovery.

### 19.1. Having a Snapshot Does Not Mean Restore Will Succeed

Verify:

1. Does the snapshot include complete data, schemas, and metadata?
2. Are encryption keys available and authorized?
3. Can logs replay cleanly to the target point?
4. How long does rebuilding the cluster, indexes, and APIs take?
5. Will restoring an old backup resurrect legitimately erased data?
6. How must payments, event buses, caches, and downstream services reconcile?

### 19.2. Restoring an Entire System Differs from Restoring One DB

If the Order DB rolls back to T0 while the payment system sits at T1, payments may exist without matching Orders. DR plans must reconcile systems together rather than running a single DB restore command.

## 20. Performance and Durability Trade-Offs

| Mechanism | Benefit | Cost / risk |
|---|---|---|
| Frequent journal sync | Shrinks unsynced local window | I/O and write latency |
| Group commit | Batches multiple log records into one sync | May wait briefly for batch |
| Single-node ACK | Fast response in some setups | No durable replica copy yet |
| Quorum ACK | Multiple replicas confirm | Network/replica wait, availability trade-off |
| Synchronous multi-region replication | Reduces some DR loss risks | Cross-region RTT and dependency |
| Asynchronous replication | Fast local writes | Remote replicas can lag |
| Frequent backups | More recovery points | Storage, network, ops cost |
| Journal/WAL | Crash recovery if log survives | Log I/O, storage, and replay |

### 20.1. Group Commit

~~~text
Write A at 10:00:00.001
Write B at 10:00:00.002
Write C at 10:00:00.003
Journal sync at 10:00:00.005
ACK per policy after sync
~~~

Sharing one `fsync` across multiple writes boosts efficiency. As long as ACKs wait for journal durability, group commit does not weaken the durability contract—it reshapes latency distribution.

### 20.2. Measure Under Real Load

A config with fast p50 writes yet terrible p99 during replica lag can still violate SLOs.

Measure:

- Write ACK p50/p95/p99.
- Journal/commit-log sync latency.
- Flush backlogs.
- Replica lag and quorum timeouts.
- Storage IOPS and disk errors.
- Failover duration.
- Reconciliation mismatches.
- Backup age and restore success.

## 21. Choosing Policies by Data Class

| Data | Rebuildable? | Impact of loss | Direction |
|---|---|---|---|
| Product cache | Yes | Slower reads or cache misses | Lower persistence acceptable |
| Sessions | Partially | Users re-authenticate | Weigh UX and security |
| Raw telemetry | Not always | Lost measurements | Set loss tolerance, buffer at edge |
| ACKed orders | Hard | Broken business state | Durability, idempotency, DR |
| Payments | Very sensitive | Financial discrepancies | Auditability, atomicity, reconciliation |
| Search index | Usually rebuildable | Stale search results | Durable source; eventual view acceptable |
| Audit log | May be mandatory | Missing compliance evidence | Integrity, retention, recovery |

The same NoSQL cluster can hold all of the above. Policies must derive from **data value and risk**, not solely from technology choice.

## 22. Testing Durability in a Safe Environment

**Run crash/failover tests only in authorized test environments using synthetic data and recovery plans; never break production to test.**

Illustrative procedure:

1. Record DBMS version, sync settings, replication, and storage configuration.
2. Issue 10,000 writes with unique IDs/sequences.
3. Maintain a client manifest separating `ACKNOWLEDGED`, `UNKNOWN`, and `NOT_APPLIED`.
4. Trigger a controlled failure scenario in the testbed.
5. Let the system recover.
6. Read back from the source using appropriate consistency.
7. Reconcile all ACKed writes.
8. Classify timed-out writes as present or absent.
9. Record recovery duration and relevant logs.
10. Investigate mismatches against the stated failure model.

### 22.1. Manifest

~~~json
{
  "runId": "durability-drill-20261114",
  "writeId": "write-00291",
  "key": "order-00291",
  "clientResult": "ACKNOWLEDGED",
  "writePolicy": "majority-and-journal",
  "clientObservedAt": "2026-11-14T08:15:27Z"
}
~~~

`writePolicy` is meaningful only when it matches the actual tested configuration.

### 22.2. Classifying Test Results

| Client | After recovery | Assessment |
|---|---|---|
| ACK | Matching payload | Passes test criterion |
| ACK | Missing | Investigate against policy and failure model |
| ACK | Different payload | Possible lost update, write race, or recovery bug |
| Timeout | Record exists | Committed before ACK was lost |
| Timeout | Absent | Mid-flight state unknown without further evidence |

Passing one test **does not prove other untested failure scenarios cannot lose data**.

---

## 23. Exercise 1: What Was Actually Confirmed?

A hypothetical system has three replicas:

~~~text
T0: Client sends X.
T1: A applies X in RAM.
T2: A appends journal into OS page cache.
T3: A ACKs X without waiting for fsync.
T4: B receives X in RAM.
T5: A and B lose power before syncing.
T6: C never received X.
~~~

Questions:

1. At T3, what does the client actually know?
2. Can you guarantee X survives T5?
3. If A had `fsync`ed before T3, yet A's drive died completely, what is needed to recover?
4. If B held an independent durable copy before T5, how does the conclusion change?
5. Why do election/commit rules still matter?
6. If the client hit a timeout, which ID must it retry with?

**Hint:** RAM and unsynced caches can be lost; local `fsync` cannot save a dead drive; durable replicas help survive node loss, yet outcomes still depend on protocol rules.

## 24. Exercise 2: Computing Writes at Risk

Suppose a system generates 5,000 events/sec at 600 logical bytes each, with up to a 0.5-second unprotected window in a given failure scenario.

\[
N=5000\times0.5=2500\ \text{events}.
\]

\[
B=2500\times600=1\,500\,000\ \text{bytes}\approx1.5\text{ MB}.
\]

Discuss:

- If ACK waits for local sync, which risks decrease?
- With three replicas, if you wait for only one ACK, what risks remain?
- If two replicas must meet an explicit durable condition, which failures are handled better?
- For full-region loss, what design is required?
- Why is 0.5 seconds not the system's universal RPO?

This is an illustrative calculation, not a DBMS guarantee.

## 25. Exercise 3: Java and Uncertain Outcomes

Design this method:

~~~java
CreateOrderResult createOrder(
    String requestId,
    String orderId,
    String customerId
) {
    // 1. Validate payload and permissions.
    // 2. Keep requestId/orderId stable.
    // 3. Perform conditional write.
    // 4. On ACK, return committed status.
    // 5. On timeout/unknown, read back with appropriate consistency.
    // 6. Item matches existing payload -> idempotent success.
    // 7. Item exists with different payload -> conflict.
    // 8. Indeterminate -> pending or reconciliation.
    // 9. Events/payments/emails require separate idempotency.
    return null; // Placeholder.
}
~~~

Answer:

1. Why must you not generate a new `orderId` on timeout?
2. Why can querying a lagging GSI/secondary lead to wrong conclusions?
3. Why is a duplicate-key error sometimes a sign the earlier request committed?
4. How do you avoid deducting inventory or sending emails twice?

## 26. Exercise 4: Designing RPO/RTO by Data Class

Fill in the table:

| Data class | Rebuildable? | Failure model | ACK policy | Backups/DR |
|---|---|---|---|---|
| Cache | ? | ? | ? | ? |
| Session | ? | ? | ? | ? |
| Order | ? | ? | ? | ? |
| Audit | ? | ? | ? | ? |

Explain why using one identical configuration across all classes is either too expensive or too weak.

## 27. Exercise 5: Failover Drill Report

Write a template report:

~~~markdown
# Durability drill

## Configuration
- DBMS/version:
- Replication topology:
- Journal / commit-log sync:
- Write concern / consistency level:
- Storage contract:

## Workload
- Total requests:
- ACK:
- Timeout/unknown:
- Explicit failures:

## Failure
- Fault type tested:
- Timing:
- Scope:

## Recovery
- Observed RTO:
- Missing ACKed writes:
- Unknown writes found present:
- Replication/commit evidence:

## Conclusion
- Verified failure model:
- Test limitations:
- Proposed changes:
~~~

Never conclude "writes can never be lost" simply because one test run observed zero losses.

## 28. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "HTTP 200 means all data was `fsync`ed." | HTTP reflects app contract; inspect DBMS ACK policy. |
| "Once in RAM, it's durable." | RAM vanishes on power loss. |
| "`flush` and `fsync` are identical." | Library flush may not sync down to storage. |
| "Appended to WAL means journal is durable." | Unsynced WAL can disappear on OS/power crash. |
| "`fsync` prevents any data loss." | Drive/node/region loss and logic bugs remain risks. |
| "Three replicas survive everything." | Depends on topology, quorum, storage, and failure domains. |
| "`QUORUM` means every replica ran `fsync`." | ACK count does not define ACK durability depth. |
| "Timeout proves the command didn't write." | Server may commit and lose the response. |
| "Retrying with a new ID is safe." | Risks creating duplicate records. |
| "Reading the item proves it is on disk." | Reads may serve from RAM or an unsynced replica. |
| "Cassandra `CL=QUORUM` equals SQL transactions." | CL differs from serializable transactions. |
| "Redis `WAIT` proves replicas `fsync`ed AOF." | `WAIT` follows Redis replication semantics. |
| "Missing from GSI means DynamoDB write failed." | GSIs are eventually consistent. |
| "Transactions make data loss impossible." | Atomicity differs from durability. |
| "Replication replaces backups." | Accidental deletes and corrupt writes replicate too. |
| "RPO equals the `fsync` interval." | RPO also depends on replication, backups, DR, and failure class. |
| "DB ACK means emails/events were sent." | External side effects need separate workflows. |
| "Having backups satisfies RTO." | Must drill restores and measure real recovery time. |

## 29. NoSQL Storage Design Checklist

- After which milestone is ACK returned?
- What are each endpoint's write concern, consistency, and persistence settings?
- Is the log synced before ACK?
- Do replicas ACK on receipt, apply, durable log, or commit?
- What are the failure domains of replicas and backups?
- Can an ACKed write roll back after failover?
- Are unknown outcomes logged and retried idempotently?
- Which read path must read-after-write use?
- Do external side effects use outbox/deduplication?
- What are target RPO/RTO and which failure models do they cover?
- Are backups, PITR, and real restore drills in place?
- Are journal/fsync/replication lag metrics and alerts configured?
- During restores, how are dependent external systems reconciled?
- Have latency and throughput under the policy been measured under realistic load?

## 30. Summary

A NoSQL write can pass through many milestones: **request receipt → memory update → log append → storage sync → replica ACK → protocol commit → client response**. There is no single universal sequence or ACK condition across all DBMSs.

Core principles:

1. **An ACK is meaningful only with a known acknowledgment policy and failure model.**
2. **`flush` does not imply `fsync`**, and local `fsync` does not create copies in independent failure domains.
3. **Quorum defines response scope**, which is insufficient to infer per-replica durability without knowing the contract.
4. **Replication does not replace backups**, because it faithfully replicates logical errors too.
5. **Timeouts do not prove a write did not apply**; applications must retry idempotently.
6. **Transaction atomicity and storage durability differ**, just as read consistency differs from durability.
7. **RPO/RTO are verifiable operational targets**, not automatic labels earned by one setting.
8. **Higher durability carries costs** in latency, throughput, availability, and operations.

**A reliable NoSQL architecture must state explicitly at which milestone writes are acknowledged, what loss window remains, which failures it tolerates, and how recovery works.**
