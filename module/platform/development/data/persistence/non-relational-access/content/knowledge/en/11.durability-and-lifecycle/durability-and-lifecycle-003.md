# Single-Node Durability Differs from Multi-Node Failure Survival

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — accessing NoSQL data from Java across MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), along with trade-offs in indexing, consistency, transactions, scaling, and error handling.  
> **Chapter:** Durability and Lifecycle. This lesson distinguishes **a single node having durably written data to storage** from **the entire system retaining data when one or more nodes are lost**, while clarifying write acknowledgment timing, replication, failover, backups, and recovery.

Suppose a Java API creates order `ord-104` and receives a "write succeeded" notification. A few seconds later, the data server loses power. Does the order still exist? What if that entire machine's disk fails? What if two machines in a three-node cluster vanish simultaneously? What if the entire deployment region goes down? The answer **cannot be deduced merely from `insertOne`, `SET`, or `CREATE` returning success**: it depends on the disk-write mechanism, the acknowledged replication scope, cluster topology, and the type of failure.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **local durability**, **replica-backed durability**, **failover availability**, **backups**, and **disaster recovery**.
2. Explain the milestones of a write operation: receiving the request, buffering in memory, writing logs, `fsync`, replicating, quorum acknowledgment, and responding to the application.
3. Read accurately the meaning of MongoDB `writeConcern`/journal, Redis AOF/RDB/`WAIT`, Cassandra commit log/replication factor/consistency level, and Neo4j transaction log/cluster.
4. Avoid equating ACKs, consistency, isolation, replication, backups, and active node counts; state explicitly **which failures a guarantee actually withstands**.
5. Design a Java client that handles post-write timeouts, retries/idempotency, cache updates, and recovery without duplicating business effects.
6. Build a matrix covering single-node loss, multi-node loss, zone loss, disk corruption, and logic errors; measure RPO/RTO and test restoring from backups.

## 2. Five Distinct Questions About Data "Surviving"

| Question | Concept | Example |
| --- | --- | --- |
| **After a server process crashes, does an ACKed write survive?** | Single-node durability, transaction/append logs, and flush rules | Data durable on disk can be replayed after restart |
| **If an entire machine or disk is lost, where else does the data exist?** | Replication / failure domain | At least one other replica stored the required record |
| **If multiple machines are lost simultaneously, can data recover sufficiently?** | Replica count, quorum, and replica placement | A three-node cluster where two nodes hold the write may not survive losing an arbitrary pair of nodes |
| **Data survives, yet can the system serve requests immediately?** | Availability, leader election, routing | Data survives on one replica, yet leader-election quorum is lost |
| **What if accidental deletion or ransomware corrupts all replicas?** | Backups, versioning, point-in-time recovery | Restoring from an independent, verified copy |

**Durability** and **availability** are not synonymous. A cluster may temporarily stop accepting writes for lack of quorum while committed data remains safe. Conversely, a system continuing to serve requests after failover does not prove every recently ACKed write survived.

### 2.1. Define the Failure Model Before Making Promises

A pledge like "zero data loss" lacks scope. At minimum, specify:

- **Failure type:** process restart, power loss, kernel panic, disk failure, VM deletion, simultaneous multi-node loss, availability zone loss, region loss, operator error, or accidental deletion.
- **Failure timing:** before, during, or after ACK; between replication phases or leader election.
- **Concurrent failure count:** any single node, any two nodes, or an entire failure domain.
- **Acknowledgment level:** written to RAM, OS page cache, journal/AOF, replica memory, replica disk, or protocol quorum commit?
- **Dataset to preserve:** confirmed orders, rebuildable caches, event logs, backups, and expired-retention data.
- **Time bounds:** RPO/RTO and the requirement that the application can read data back once the cluster recovers.

## 3. A Write Command Passes Through Distinct Milestones

```mermaid
sequenceDiagram
    participant J as Java application
    participant P as Primary/Coordinator
    participant D as Local disk
    participant R as Replica node
    J->>P: WRITE operationId=R42
    P->>P: Validate and update state/buffer
    P->>D: Append log; flush per config
    P->>R: Replicate or coordinate write
    R-->>P: ACK per replica mechanism
    P-->>J: ACK per write concern/CL
    Note over J,R: ACK, fsync, and replica ACK order may vary by engine
```

This is a **conceptual model**, not a mandatory order across all four engines. Some systems acknowledge after multiple replicas; others return before a distant replica receives data; some operations also wait for transaction log flushes. What you must check in configuration is **which milestone causes the client to receive an ACK**.

### 3.1. Common Write Layers

| Layer | What happened | If an incident occurs |
| --- | --- | --- |
| Application memory / client queue | Request has not reached the server or is unacknowledged | Cannot be called "written" |
| RAM / buffer on server | Server has the update yet may not have written it durably | Process/machine power loss can lose it without a durable log |
| OS page cache / unsynced append log | Data awaits flushing, yet is not proven durable on hardware | Power loss can lose anything not yet `fsync`ed |
| Log synced per device contract | Replayable after local crash if disk remains intact | **Does not** protect against losing or destroying the disk itself |
| One or more replicas received the write | Multiple logical copies exist | Replica ACK may only mean buffered in memory or unsynced log depending on the system |
| Protocol quorum commit | A sufficiently large set approved the write | Protects against certain failures and helps leader election; does not equal backups or full region survival |
| Independent backup stored a version | Recovery path exists outside the online cluster | Backup can lag, fail, expire under retention, or fail to restore |

**One node writing durably to disk** is a property of crash recovery on **that node**. It does not answer complete loss of the node or disk. **Multiple copies** raise resilience against hardware failure, yet are safe only in scenarios where at least one consistent copy of the committed write survives and a proper mechanism exists to use it.

## 4. Local Durability: Journal, Commit Log, AOF, Checkpoint

### 4.1. Why Write-Ahead / Append-Only Logs Are Needed

Many engines update in-memory structures or data pages while sequentially writing a **log** to replay upon server restart. They do not necessarily rewrite entire data files on every request.

```text
WRITE -> append log -> ACK per config -> flush/checkpoint data
                            |
                          crash
                            |
              restart -> replay log -> recover
```

Different names across systems:

- MongoDB uses storage-engine mechanisms and journaling per deployment configuration.
- Redis has **AOF** (Append Only File) and/or **RDB** snapshots; behavior depends on persistence mode.
- Cassandra writes to a **commit log** and memtable before flushing to SSTables.
- Neo4j uses **transaction logs** and checkpoint/store files to recover transaction state.

**A log existing on disk does not mean a record is durable**: distinguish appending to OS cache from flushing/syncing to the device; the system also depends on disk/volume and storage-controller reliability.

### 4.2. Key Terms to Understand

- **`fsync`/flush:** Requests syncing written data to the device under OS, filesystem, and hardware semantics; does not replace verifying storage-layer quality.
- **Checkpoint/snapshot:** Establishes a baseline to shorten replay or recovery; periodic snapshots can miss changes occurring after capture.
- **Write-ahead log (WAL):** A log written by rule before primary data is durably updated; aimed at recovery and/or replication.
- **Replication:** Copying state or logs to other nodes. A replica receiving data **does not necessarily mean it has fsynced**.
- **Acknowledgement:** Notification to the client per configured guarantee level, **not** a universal standard across all drivers.
- **Failover:** Switching roles or routing to another node; successful failover does not say enough about which prior writes were durable.

## 5. Replication, Quorum, and Multi-Node Loss

Suppose there are three replicas `A`, `B`, and `C`, each on a separate machine:

```text
RF = 3
Write X was acknowledged on A and B
C has not received X
```

Outcomes by scenario:

| Incident after ACK | Possible state | Correct conclusion |
| --- | --- | --- |
| Only A is lost, B and C remain | B has X | X still has a copy to recover if protocol and reachability permit |
| Only C is lost, A and B remain | A, B have X | X is not lost; C lacking X does not matter |
| Both A and B are lost simultaneously | Only C remains, lacking X | **Cannot assert X survives** solely from "two replicas ACKed" |
| Any two nodes lost | Possibly only one copy survives depending on choice | Survival across *any pair of failures* requires stronger assumptions about durable copies |
| A and B share an AZ, that AZ is lost | C lacks X | Three-machine distribution fails to protect X if failure domains are placed wrong |
| Nodes survive yet network partitions | Data may exist on multiple sides | System may reject writes or reads to avoid consistency violations |

A **2/3 quorum** guarantees intersecting quorum sets, which is crucial for coordination and consensus protocols. However, **do not turn quorum arithmetic into a promise of surviving loss of any arbitrary two nodes** when only two nodes recorded the write or when ACKs do not imply durable disk storage.

### 5.1. Distinguish Quorums of Two Architectural Styles

- In **leader-based consensus** systems (e.g., certain Neo4j cluster configurations), a log entry commits according to log quorum rules. Continued ability to accept writes still depends on having enough voting members to maintain or elect a leader.
- In **replicated storage with tunable consistency levels** (e.g., Cassandra), the application chooses how many replicas must reply on reads/writes. Quorum here differs in meaning from Raft leader election; it does not grant atomic multi-partition transactions.

A node may still hold data yet lack quorum to commit new writes. That is **loss of write availability**, not necessarily **data loss**.

### 5.2. Correlated Failures Devalue Replica Counts

Three replicas on the same physical host, same network storage volume, or same availability zone are not equivalent to three replicas across three independent fault domains. Evaluate:

1. Are physical hosts/nodes and disks independent?
2. Which racks/AZs/regions hold replicas, and what is their correlated failure risk?
3. Can the cluster route to surviving nodes? Do DNS and drivers learn the new topology?
4. When one AZ is lost, does **serving quorum** remain, or only enough data to recover?
5. If multiple replicas are wiped by a bad admin command, which backup version is needed to restore?

"RF=3" does not automatically mean "survives any two nodes without write loss or service outage."

## 6. MongoDB: Journal, Write Concern, and Replica Sets

### 6.1. State Clearly Which Write Concern Defines "Write Succeeded"

MongoDB provides `writeConcern` to request a write acknowledgment level; key parameters include:

| Setting | Approximate meaning | What must not be inferred |
| --- | --- | --- |
| `w: 1` | Primary acknowledges the write under its mechanism | Secondaries received it or write survives every primary failover |
| `j: true` | Requests journal-related acknowledgment on members per write concern semantics | Record was copied to multiple machines or survives primary disk failure |
| `w: "majority"` | Waits for acknowledgment from a majority of voting members storing data per replica set/deployment semantics | All replicas hold the write; all multi-node failures are safe |
| `w: "majority", j: true` | Combines majority and appropriate journal condition to strengthen crash commitments | That this is an independent backup or distributed transaction across Redis/Cassandra |
| `wtimeout` | Wait timeout for write concern | Timeout proves the write did not occur; actual outcome may be uncertain |

When `writeConcernMajorityJournalDefault` is enabled, majority acknowledgment ties to the journal per corresponding semantics; you should still **check actual version, storage engine, topology, and configuration**. `j:true` does not turn a `w:1` write into a majority write.

In a replica set with a primary and secondaries, writes received only by the primary can be rolled back in certain failover scenarios if not majority-committed. Designs requiring retention of confirmed orders typically pick stronger write concern conditions while accounting for latency and availability costs.

### 6.2. Java Sync Driver: Expressing Guarantees on Write

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.InsertOneResult;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

MongoCollection<Document> orders = database
    .getCollection("orders")
    .withWriteConcern(
        WriteConcern.MAJORITY
            .withJournal(true)
            .withWTimeout(5, TimeUnit.SECONDS)
    );

Document order = new Document("_id", orderId)
    .append("status", "CONFIRMED")
    .append("amountMinor", amountMinor)
    .append("requestId", requestId);

InsertOneResult result = orders.insertOne(order);
if (!result.wasAcknowledged()) {
    throw new IllegalStateException("Write not acknowledged");
}
```

`database` is a reused `MongoDatabase`; `orderId` and `requestId` are normalized from the domain. Requiring `w=majority` and journaling is **a business-contract choice**, not the optimal setting for every collection. Costs differ for temporary/cache data; for multi-document transactions, configure `TransactionOptions` and verify commit behavior separately.

**Important:** `insertOne` can throw `MongoWriteConcernException` or time out even when the operation already applied on the primary; retrying with a new `orderId` can create a duplicate order. Keep business IDs stable, apply unique constraints, and read state to classify uncertain outcomes.

### 6.3. Losing One Node, Two Nodes, or an AZ

Consider a replica set of three data-bearing voting members in independent fault domains: **majority is two**. After a write receives a majority ACK, losing one member typically leaves a path to maintain majority (provided the two survivors can communicate). Losing two members prevents the remaining member from forming a majority to elect a primary or continue writes; even though data remains, availability drops.

Actual write recoverability still depends on which replicas hold the record, journal/disk condition, and how former members rejoin. If the hardware of **every replica that received the write** is lost before the record reaches elsewhere, you cannot deduce that writeConcern will rescue that data. Do not use surviving node count as a simplistic RPO formula.

In a sharded cluster, examine each shard's scope alongside config and routing components. Majority on the shard handling a write is not a guarantee that "the entire cluster has copies in every zone."

## 7. Redis: AOF/RDB Differ from Replication and Failover

Redis is commonly used as a cache, yet sometimes serves as a source of important state. Persistence policies should be chosen by **permissible data loss**, rather than picking Redis solely for speed.

### 7.1. Persistence Modes

| Mechanism | Characteristics | Data-loss window to consider |
| --- | --- | --- |
| No persistence | Data lives only in instance RAM | Restart or node loss can wipe everything unless an adequate replica exists |
| RDB snapshot | Creates snapshots per schedule/rules | Writes after the last snapshot may be lost if no other mechanism exists |
| AOF `appendfsync everysec` | Command log, typically synced roughly every second | Has a window of unsynced data; not an absolute "at most 1 second" promise under all faults |
| AOF `appendfsync always` | Requires more frequent fsyncs, improving local durability at latency/throughput cost | Does not protect if the disk or all replicas are lost; hardware still has failure modes |
| RDB + AOF | Combines snapshot/replay mechanisms per config | Recovery depends on intact files, config, and tested restores |

`appendfsync` is a server setting; Java cannot turn an RDB-only Redis cache into a durable write store simply by calling `SET`. Beyond persistence, eviction policies and TTL also apply: keys can vanish **by design**, not due to a durability failure.

### 7.2. Redis Replication Is Usually Asynchronous

In common Redis primary/replica setups, the primary may return an ACK before replicas receive the data. If the primary fails right after the ACK and a lagging replica is promoted to primary, some updates may be missing from the new primary.

Commands:

```redis
SET order:104:status CONFIRMED
WAIT 1 1000
```

`WAIT 1 1000` waits until at least one replica acknowledges receiving prior writes on **the same client connection**, with a millisecond timeout. It returns the number of replicas that satisfied the wait; the application **must read and check** the return value rather than assuming waiting guarantees enough replicas.

**WAIT does not mean fsyncing to replica disks, nor does it turn Redis into a consensus commit protocol protecting every failover.** Newer Redis versions add mechanisms like `WAITAOF` to wait for AOF state where configured, yet you must verify version support, topology, semantics, and real failover scenarios before putting it in a contract.

### 7.3. Java Lettuce: Command ACK and Application-Side Checks

```java
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;

String key = "cache:order:104";
String payload = "CONFIRMED";

// connection is a reused StatefulRedisConnection<String, String>.
String reply = connection.sync().setex(key, 300, payload);

if (!"OK".equals(reply)) {
    throw new IllegalStateException("Redis command failed");
}

// Never infer SETEX has fsynced onto another replica.
// If using WAIT, execute it over the same connection immediately after writing,
// inspect the ACKed replica count, and retain durability/failover caveats.
```

This example shows **cached data with a 300-second TTL**, so losing the key after 300 seconds is the expected behavior. If recording payment balances, the business contract must be far stronger, likely requiring **an authoritative source of truth in another store** from which Redis is rebuilt upon cache loss.

### 7.4. Sentinel, Cluster, and Fault Tolerance

- **Sentinel** assists primary discovery and failover in appropriate topologies, yet switching roles does not guarantee the last asynchronous write exists on the new primary.
- **Redis Cluster** distributes hash slots; to survive losing a primary, slots need capable replicas and appropriate quorum/topology conditions. Do not assume all slots remain available if a subset of nodes or zones fails.
- Losing multiple nodes holding copies of a slot can lose data or availability for that slot; check replica placement and cluster policies.
- When Redis serves as a cache, the rebuild strategy and load throttling against the source database after cache loss are also part of the recovery plan.

## 8. Cassandra: Commit Log, Replication Factor, and Consistency Level

Cassandra writes mutations through the **commit log** and memtable, then flushes them to SSTables. Write acknowledgment depends on replication factor, consistency level, responding replicas, and durable-writes / commit-log sync configuration.

### 8.1. Distinguish the Layers

- **`durable_writes` in keyspace:** Indicates whether mutations use the commit log per keyspace config; not the replica count.
- **`commitlog_sync`** and its sync/batch/periodic mode: affects log sync points to disk and crash recovery windows. A replica ACK does not always equate to `fsync` for that individual mutation across all settings.
- **Replication factor (RF):** Logical replica count placed according to replication strategy; with `NetworkTopologyStrategy`, specify RF **per datacenter**.
- **Consistency level (CL):** How many replica responses the coordinator requires before reporting success; e.g., `ONE`, `LOCAL_QUORUM`, `EACH_QUORUM` impact latency and availability differently.
- **Hinted handoff/repair:** Mechanisms helping lagging or downed replicas catch up operationally; **do not** replace durable replicas, backups, repair planning, or full failure recovery mechanisms.

Example creating a keyspace in a test environment (RF must be designed for real needs):

```sql
CREATE KEYSPACE commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
```

With `RF=3` in `dc1`, `LOCAL_QUORUM` typically requires two replicas in that datacenter to respond. This improves acknowledgment guarantees compared to `LOCAL_ONE`, yet **does not guarantee all replicas fsynced** and does not protect against losing the entire datacenter. If data must survive losing a DC, configure replication **to another DC** with appropriate write, repair, and DR policies.

### 8.2. Java Driver 4: Consistency for a Write Operation

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import java.util.UUID;

PreparedStatement ps = session.prepare(
    "INSERT INTO events_by_account " +
    "(account_id, event_id, payload) VALUES (?, ?, ?)"
);

BoundStatement write = ps.bind(accountId, eventId, payload)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(write);
```

`session` is a `CqlSession` configured with the appropriate keyspace/datacenter; table `events_by_account` has a matching primary key and stable `eventId`. When `session.execute` succeeds, you have `LOCAL_QUORUM` responsiveness per CQL semantics in that datacenter; do not write in product documentation that "two disks in two separate AZs have fsynced" without verifying placement and commit-log configuration.

If the request times out, the coordinator may already have forwarded the mutation to one or more replicas; retrying with the same `eventId` needs clear idempotency semantics, especially when using timestamps, counters, TTLs, or emitting additional events.

### 8.3. Why "RF=3, W=2" Is Not Enough?

Suppose two replicas in `dc1` respond to a write. If both those replicas simultaneously lose their storage devices while the third replica has not received the write, the data cannot necessarily be recovered from the surviving cluster. Even though all replicas eventually sync under normal conditions, **eventual repair** does not imply surviving simultaneous multi-node loss.

Readability also depends on which replica is queried, read CL, synchronization, tombstones, and consistency mechanisms. Inconsistency between replicas, data loss, and temporarily reading stale data are three distinct phenomena.

### 8.4. TTL, Tombstones, and Lifecycle

Cassandra commonly uses TTL and `DELETE` to expire data. Deletion markers/tombstones must propagate and be handled properly across the replica/repair lifecycle; if a node stays down too long or repair runs improperly, deleted data can **reappear**. Settings like `gc_grace_seconds` and repair strategies must align with retention and the failure model—never shorten them arbitrarily merely to reduce tombstones.

**Durability does not mean keeping data forever**: a system may delete intentionally per TTL, GDPR/privacy rules, or retention regulations. Such actions must be distinguished from accidental data loss.

## 9. Neo4j: Transaction Logs and Quorum in a Cluster

Neo4j maintains transaction logs for crash recovery and, in consensus-based cluster deployments, members coordinate and commit according to the version and topology mechanism.

### 9.1. Scopes to Verify

| Scope | Question |
| --- | --- |
| Single DBMS server | Is the transaction log written under durability policy; how are backups/checkpoints configured? |
| Single graph database | Did the transaction commit successfully; how are multiple nodes/relationships in one transaction protected? |
| Quorum cluster | Under what rules are log entries/transactions committed; are there enough voting members to elect a new primary? |
| Multiple graph databases | Is cross-database atomicity needed? Transactions typically bind to a single database |
| Multi-region / DR | Which backups and topologies recover if an entire cluster or region is lost? |

Server count in the cluster, primary voting member count, copy placement, and failover policy determine fault tolerance. A cluster that loses quorum may **stop accepting writes while preserving committed data**. If all nodes holding durable data fail simultaneously, consensus cannot recreate data from nowhere when no copy remains.

### 9.2. Java Neo4j Driver: Writing and Handling Unknown Outcomes

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

try (Session session = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {
    session.executeWrite(tx -> {
        tx.run(
            "MERGE (o:Order {id: $id}) " +
            "SET o.status = $status",
            Map.of(
                "id", orderId,
                "status", "CONFIRMED"
            )
        ).consume();
        return null;
    });
}
```

`neo4jDriver` is a reused Driver; `Order.id` should have a corresponding uniqueness constraint. `executeWrite` can retry the callback on transient errors, so **do not invoke external services inside the callback**. For non-idempotent writes such as incrementing totals or counters, implement request IDs or conditional logic; reusing `orderId` in `MERGE` is only part of the design.

Receiving a successful commit result from the driver must be interpreted according to the deployment's transaction log and cluster mechanics—never converted into a promise of "zero data loss even if two regions fail." Read-your-writes across different servers also involves routing and bookmarks, which differ from physical data-loss recovery.

## 10. Quick Comparison: Single-Node Durability vs. Cluster Survival

| Mechanism or question | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Local crash recovery | Storage engine + journal | AOF/RDB per config | Commit log + SSTable/memtable | Transaction log + store/checkpoint |
| Choosing ACK strength | `writeConcern` and `j` | Command ACK, `WAIT`; server persistence | Write `consistency level` | Transaction commit per DBMS/cluster |
| Data copies | Replica set / shards | Replica / Sentinel / Cluster | RF per datacenter / strategy | Cluster replicas with supported topology |
| Multi-node availability | Depends on majority of members and routing | Depends on slots/primary/replica/failover | Depends on RF, CL, surviving nodes/DCs | Depends on voting quorum/leader and routing |
| Correlated failures | Yes if replicas share a failure domain | Yes if slot replicas share an AZ | Yes if RF lacks cross-DC/AZ spread | Yes if voting/data replicas share a failure domain |
| Logic error / accidental delete | Replication also copies errors | AOF/replicas can record bad commands | Tombstones/deletes also propagate | DELETE also commits/replicates |
| Historical recovery solution | Configured backups/snapshots/PITR | Independent RDB/AOF backup/restore | Snapshots/backups/restore and repair | Backup/restore transaction-log strategy |

Terms like "majority," "quorum," or "ACK" are meaningful only **within a specific product's protocol and configuration**. Do not compare purely by node count while ignoring durable-log state or failure domains.

## 11. Backups and DR: What Replication Cannot Do for You

Replication keeps a running system available across certain failures. It typically **copies user and application errors as well**, such as:

- An engineer accidentally drops a collection or runs `DEL` on critical keys.
- A buggy deployment overwrites 100,000 records with bad values.
- Malware or misconfiguration deletes data across multiple cluster members simultaneously.
- Data is encrypted or altered unauthorizedly using stolen credentials.

Once a logic error has been replicated, "switching to another replica" does not return to the pre-error state. You need independent backups, versioning, or supported point-in-time restore.

### 11.1. RPO and RTO Are Not the Same Number

- **RPO (Recovery Point Objective):** Maximum acceptable data loss measured in time. For instance, `RPO <= 5 minutes` means disaster recovery can return to a state at most 5 minutes prior to the incident within target bounds.
- **RTO (Recovery Time Objective):** Target time to restore service to an acceptable operational state. For instance, `RTO <= 30 minutes`.
- **Target RPO/RTO** are not guaranteed merely by scheduling backups; they must be **measured via recovery drills**, including downloading backups, applying logs, standing up topology, verifying the application, restoring client access, and restoring permissions.

For example, backups every six hours cannot substantiate `RPO 5 minutes` without corresponding continuous log archiving or PITR. Having three online replicas is also insufficient if all three are wiped simultaneously using the same admin credentials.

### 11.2. Backup/Restore Checklist

1. Identify the source of truth, replicas, caches, and rebuildable data.
2. Choose backup schedules, retention, versioning, and storage locations **in a failure domain separate** from production.
3. Protect backups with least-privilege IAM, encryption, deletion controls, and immutable copies where policy requires.
4. Back up schema metadata, keyspaces/indexes, engine/driver versions, configurations, and required decryption keys; never put secrets in learning materials.
5. When snapshot consistency across multiple tables, collections, or services is required, define capture points/logs and cross-store reconciliation plans.
6. Test restores into an isolated environment, executing representative read/write queries, checksums/counts/business invariants, and relevant migrations.
7. Measure actual RPO/RTO during drills; alert when backups fail, archive lag grows, or restores fail.
8. Audit retention and deletion: backups containing data subject to erasure may have separate legal obligations and destruction schedules.

**A successful backup** without ever testing restore **is insufficient proof** of recoverability.

## 12. Error Contracts and Java Handling: ACK, Timeout, Retry

A Java application should classify write outcomes as follows:

| Client outcome | What can be concluded | Appropriate action |
| --- | --- | --- |
| Write ACKed per chosen policy | Store met the corresponding ACK condition | Advance business flow if policy permits |
| Validation error before sending | No write occurred from this operation | Fix request or return error |
| Auth / permission error | Lacks permission to execute | Do not retry indefinitely; check config/roles |
| Timeout / connection lost after sending | **Unknown** how far the command applied or whether ACK was lost | Reconcile using a stable ID before re-running side effects |
| Insufficient quorum / replicas | Cannot satisfy requested ACK condition | Maintain durability requirements; consider availability and unknown write state |
| Replica read returns stale data | Possible replication lag / consistency level effect | Verify read policy and read-your-writes; do not assume write loss |

### 12.1. Idempotent Business Processing Pattern

```java
record CreateOrder(
    String requestId,
    String orderId,
    long amountMinor
) {}

record OrderWriteResult(
    String orderId,
    String state
) {}

// Pseudocode for application logic, independent of any specific NoSQL store.
OrderWriteResult createOrder(CreateOrder request) {
    validate(request);

    try {
        // Persist under a uniqueness condition on requestId/orderId.
        // Use business-appropriate ACK/durability policy.
        return repository.createIfAbsent(request);
    } catch (TransientWriteException uncertain) {
        // Store may have committed while the response was lost.
        return repository.findByRequestId(request.requestId())
            .orElseThrow(() -> uncertain);
    }
}
```

`TransientWriteException`, `repository`, and `validate` are **illustrative concepts**, not standard APIs built into a driver. In practice, the reconciliation query can also time out or hit a lagging replica; in that case, return **PENDING/UNKNOWN** per API contract and allow re-checking via `requestId` rather than treating "not found" as proof the write never happened.

### 12.2. Do Not Silently Downgrade Durability During Outages

When a cluster lacks replicas or quorum, a dangerous "fix" is silently switching from `majority` to `w:1` or from `LOCAL_QUORUM` to `ONE` to keep returning success. Doing so **alters the data contract** without users knowing. If the system must prioritize availability, make an explicit product decision, such as:

- Rejecting order confirmation when durability cannot be met; keeping the request in a retryable state.
- Allowing caches to drop and rebuilding from the source of truth.
- Accepting events into a dedicated durable queue and returning `202 Accepted` meaning "received," **not** "order committed."
- Returning an unknown-outcome response with an operation ID and lookup endpoint rather than fabricating false success.

## 13. Designing Node-Loss Experiments and Data Reconciliation

Destructive tests must only run in **authorized environments** with separate snapshots/backups and recovery plans. Never shut down production nodes arbitrarily. Prepare a dataset with operations tagged by `requestId`, log timestamps on client and store, and compare after cluster recovery.

| Test scenario | Pre-failure | Post-failure checks |
| --- | --- | --- |
| Process restart after ACK | Write with configured persistence policy | Does data remain after restarting node and replaying logs? |
| Simulated power loss before `fsync` | Write under periodic log sync | Is there a write-loss window matching the policy level? |
| Delete/lose a node's entire disk | ACKed under declared replication policy | Which replicas retain data; can it be recovered/read back? |
| Primary loss right after MongoDB `w:1` ACK | Replicas not guaranteed to have received it | Does rollback happen on new primary election? |
| Lose one member after majority ACK | Write with sufficient majority members | Does write quorum remain and are surviving copies sufficient? |
| Lose two of three nodes | Know specifically which replicas received writes | Where does data remain; is there quorum to serve or only to recover? |
| Redis primary crash before replica catch-up | SET just returned success, replica lagging | Does the key survive Sentinel/Cluster failover? |
| Cassandra CL ONE vs. LOCAL_QUORUM | RF=3, test each CL and replica state | Do write ACKs and readability under read CL differ? |
| Neo4j cluster loses quorum | Commit graph transaction before failure | Does data remain in logs; can the system continue writing? |
| Network partition | Split node/quorum groups | Which side can write; is there split-brain or unknown state? |
| Lose an AZ | Replica/voting placement recorded | Is there data loss or availability loss; recovery time? |
| Accidental data deletion | DELETE command replicated | Can independent backups restore the pre-error version? |
| Latest backup corrupted | Test restoring multiple retained backups | Is there a viable recovery path and what are actual RPO/RTO? |
| Post-commit timeout | Block ACK at proxy | Does the app avoid duplicates when retrying with the same request ID? |
| TTL expiry | Write cache/events with expiration | Does data disappear per policy without raising false durability alarms? |

### 13.1. Metrics to Collect

- **Acknowledged writes vs. recovered writes:** How many `requestId`s were ACKed before the fault, and how many remain queryable after recovery?
- **Replication lag:** Secondary/replica lag or log depth; note store-specific measurement and metrics.
- **Commit-log/AOF/journal sync lag:** When was the latest write flushed per config?
- **Quorum availability:** How long can the system not accept writes at the current policy level?
- **Measured RPO/RTO:** Latest recovered data timestamp and API recovery timestamp.
- **Failover latency and read-after-write:** After primary switch, do clients read new data per the consistency contract?
- **Backup/restore health:** Backup age, archive gaps, restore duration, validity checks, and error alerts.

Record the exact topology, versions, settings, and failure injection timeline for each run. A passing test with three nodes on one machine does not justify concluding the system survives losing an entire AZ.

## 14. Design and Critique Exercises

**Context:** A Java system runs four components:

- **MongoDB:** Paid orders; users expect zero loss once the API returns `CONFIRMED`.
- **Redis:** Shopping cart and session cache, partially rebuildable; needs fast serving when one node fails.
- **Cassandra:** Large event log stored for months, deployed across two datacenters.
- **Neo4j:** Customer-order relationship graph for analytical queries; some relationships can be rebuilt from the event log.

### Exercise A — Classify Durability Levels

For each data source, fill in:

```text
dataOwner / sourceOfTruth:
ACK_required:
localPersistence:
replicationFactor_and_placement:
failure_model: process / disk / node / AZ / region
max_acknowledged_data_loss:
availability_during_failover:
RPO / RTO:
backup_and_restore_plan:
test_evidence:
```

Explain why the Redis cache can have a different policy than MongoDB orders, and why cross-region Cassandra events must choose consistency levels for **surviving a DC loss** (not just latency). If the Neo4j graph can be rebuilt from logs, rebuild duration may dominate RTO.

### Exercise B — Three-Node Failure Matrix

Assume `A, B, C` are on independent machines; write `X` exists only on `A` and `B` when ACK returns. Explain the outcome when losing: `A`, `C`, `A+B`, and `B+C`. Separate **"X remains in at least one place"** from **"the cluster retains quorum for further writes."** Next, change the assumption: all three are in one AZ; explain why replica count fails to solve a full-AZ loss.

### Exercise C — Java and Post-Commit Timeouts

Keep the same `requestId` when creating an order. Simulate a successful write in MongoDB where the response to Java is dropped. Design:

1. Unique constraint on `requestId` or `orderId`.
2. `PENDING/CONFIRMED/UNKNOWN` states and a reconciliation endpoint.
3. Retry rules preventing sending payment/email twice.
4. Write acknowledgment level for orders vs. cache.
5. Post-failover test: compare all ACKed `requestId`s against recovered data.

### Exercise D — Backups and Recovery Drills

Set a test target of `RPO 5 minutes, RTO 30 minutes` for a service. Propose a backup/PITR schedule, storage in a separate failure domain, retention policy, decryption key recovery, and measurements. If the actual drill takes 50 minutes, can you report "met 30-minute RTO" just because three replicas exist? Why or why not?

**Grading criteria:** Answers must separate local disk durability, replica acknowledgment, multi-node quorum, service availability, backups, and unknown outcomes. Claims like "RF=3 so data cannot be lost" without placement, ACK policy, and failure model are unacceptable.

## 15. Checklist Before Deploying Durability Settings to Production

- [ ] Classify caches, sources of truth, and historical data; do not apply one policy to every workload.
- [ ] Define ACKs by write concern/consistency level, log sync milestones, and required replica counts.
- [ ] Distinguish single-node `fsync` from full disk/node loss, multi-node loss, and AZ/region loss.
- [ ] Verify replica/voting member placement and shared failure domains.
- [ ] Document the impact of losing quorum: data may remain intact yet writes may stop.
- [ ] Configure Redis AOF/RDB/TTL/eviction and replication to match purpose; never treat caches as durable sources of truth by default.
- [ ] Align MongoDB write concern/journaling with business data and failover behavior.
- [ ] Evaluate Cassandra RF, DC, CL, commit-log sync, and repair/TTL together.
- [ ] Verify Neo4j transaction logs, quorum/leader, database routing, and backups for the topology.
- [ ] Implement `requestId`/idempotency and verification for post-commit timeouts.
- [ ] Maintain independent backups, retention, encryption, and restore drills to prove RPO/RTO.
- [ ] Test process kills, node loss, multi-node loss, network partitions, AZ loss, and accidental deletion in authorized environments.
- [ ] Monitor replication lag, disk sync, write timeouts, quorum availability, failovers, and backup age.
- [ ] Separate TTL/data-deletion and retention policies from unexpected data loss incidents.

**Conclusion:** "Durably written on one node" only answers whether **that node can recover from a crash when local storage remains intact**. "Surviving multi-node loss" requires **enough durable copies across independent failure domains, appropriate acknowledgment/consensus rules, and tested recovery paths**. There is no universal `durable=true` flag solving every failure mode: choosing among MongoDB, Redis, Cassandra, and Neo4j must align with the ACK contract, RPO/RTO, and the specific data requiring protection.
