# Acknowledged Writes Differ from Configured Durable Data

## 1. What Does a "Write Succeeded" Response Actually Mean?

A Java application sends a write command to MongoDB, Redis, Cassandra, or Neo4j. The driver returns a success result, and the system sends HTTP `200 OK` or `201 Created` to the user. Users often assume that their data "has been saved and cannot be lost." However, an **acknowledged write** and a **durable write** are not the same concept.

Depending on the product, command, configuration, and deployment architecture, a success response may arrive after one or more steps:

- The server receives and processes the request in memory.
- The change is written to a data region or write log (write-ahead log / append-only log).
- The log is requested to be synced to durable storage.
- A number of other replicas acknowledge having received or applied the change.
- A transaction is committed within a supported atomic boundary.
- A backup or recovery replica in another region can restore the change.

**You cannot infer all of the steps above solely from "the driver did not throw an exception."** Some steps may occur asynchronously; several steps are not part of the contract of the command being used. Even data synced to disk on a single node can be lost if that entire device or storage volume is destroyed and there is no independent copy.

In the **Durability and Lifecycle** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, this lesson examines the meaning of write milestones across MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). The goal is to help you choose drivers and design Java read/write paths with durability guarantees appropriate to your business data, and to verify replication mechanisms, transactions, backups, and error handling.

After this lesson, you should be able to answer:

1. When the `save` method returns success, what exactly has been acknowledged?
2. If the database process stops immediately, power is lost, a node is lost, or an entire storage zone is lost, is the data preserved or lost?
3. Does "having three replicas" guarantee that a newly acknowledged write will survive failover?
4. How do persistence settings, consistency levels, write concerns, transactions, and TTL change the guarantee?
5. When the client times out, how do you know whether to retry without causing duplicate business side effects?

## 2. State Chain from Write Request to Recovery

Consider a write: `shipment S-101 transitions to DELIVERED`.

```mermaid
sequenceDiagram
    participant Java as Java application
    participant P as Database node P
    participant R as Replica node R
    participant D as Durable storage
    Java->>P: Write shipment S-101 = DELIVERED
    P->>P: Validate and stage/modify state
    P->>D: Append journal / commit log
    opt Policy requires durable sync
        P->>D: Flush/sync under configured guarantees
    end
    opt Policy requires replica acknowledgments
        P->>R: Replicate operation
        R-->>P: Replica acknowledgment
    end
    P-->>Java: Success acknowledgment
    Note over Java,D: Timing and order vary by database and configuration
```

The diagram illustrates only **the milestones that must be distinguished**, not the exact sequence of every product. For example, a system may replicate in parallel with writing to the journal; the level of disk synchronization or the number of acknowledging replicas is configured separately.

### 2.1. Terms That Must Be Kept Separate

| Concept | Question it answers | What it does **not** guarantee by itself |
| --- | --- | --- |
| **Client sent** | Has Java sent the request yet? | That the server received or processed it |
| **Server acknowledged** | Did the server respond with success under the requested policy? | That all replicas synced to disk or that a backup exists |
| **Commit/atomicity** | Was the change part of a transaction committed within the store's boundary? | Protection against every type of device loss or disaster |
| **Journal / commit-log append** | Has the change entered the recovery log? | That the log has been synced to durable storage |
| **Durable sync** | Has the storage layer acknowledged sync according to configuration? | That an independent copy exists if the storage device is lost |
| **Replication acknowledgment** | Have one or more replicas responded? | That those replicas flushed to disk, unless a policy requires it |
| **Failover survival** | Is the change still visible after role changes? | That it can be recovered after losing the entire cluster or accidental deletion |
| **Backup + restore** | Is there a path to restore data after a disaster? | That the backup contains the latest transaction or restores instantaneously |

For example: Redis may acknowledge `SET` once data changes in memory; the AOF configuration determines how durable writes are performed. Cassandra may acknowledge according to the consistency level when enough replicas respond, while commit log syncing on each replica is governed by its own configuration. MongoDB can wait for primary, majority, and journaling according to `writeConcern`. Neo4j returns committed transaction results according to its transaction log mechanism and cluster configuration. These differences determine **at what point the application is allowed to call data "durably saved."**

### 2.2. Receiving an ACK Does Not Mean Data Lives Forever

A write that is durable under its commitment can still **legitimately disappear** because of:

- Configured TTL or expiration policies.
- Retention policies deleting aged-out data.
- Authorized users or jobs deleting data.
- Compaction/trim/eviction policies removing data according to its lifecycle.
- Subsequent transactions updating, overwriting, or deleting the object.
- The system restoring to an older snapshot under an accepted data-loss recovery procedure.

Therefore, **durability against failures** (*durability*) must be separated from **existence lifecycle** (*data lifecycle*) and **recoverability** (*recoverability*).

## 3. Turning "Data Must Be Durable" into Testable Requirements

Do not just write "the database must be durable" in architecture documentation. Classify data by the consequences of losing an application-acknowledged write.

| Data category | Examples | Guarantees to evaluate |
| --- | --- | --- |
| Core transactions | Payments, orders, inventory reservations | Losing an acknowledged write may be unacceptable; requires appropriate acknowledgment, reconciliation, and recovery mechanisms |
| Critical business logs | Delivery events, state transitions | Need to know if events can be lost, replay ordering, and auditability |
| User profiles | Addresses, account preferences | Define data-loss thresholds, recoverability, and impact on user experience |
| Short-lived session data | Session / temporary cart | Partial loss may be acceptable if the business contract allows it |
| Rebuildable cache | Cached product prices, recommendation lists | Entire cache can be lost as long as the authoritative source remains intact and rebuilds work |
| Projections / analytics | Relationship graphs, reporting tables | Can be regenerated from sources/events if pipelines and source data remain complete |

For each write flow, document at least:

- **RPO (Recovery Point Objective):** for a defined failure, the maximum acceptable amount of data loss measured in time or events, for example `RPO = 0` for acknowledged writes under a stated failure class.
- **RTO (Recovery Time Objective):** the maximum expected time to restore functionality after an incident.
- **Failure model:** process termination, kernel crash, power loss, single-disk loss, single-node loss, network partition, zone loss, or accidental deletion.
- **Acknowledgment boundary:** at which milestone the system returns "success" to the client.
- **Recovery procedure:** automatic failover, restart/journal replay, backup restore, projection rebuild, or event reconciliation.
- **Evidence:** controlled fault-injection experiments proving data can be read back and invariants still hold.

`RPO = 0` must be tied to **a specific failure set, data scope, and configuration conditions**; it is not an absolute promise for every imaginable catastrophe. Nor does a daily backup by itself prove an RPO of 0.

### 3.1. Do Not Confuse Atomicity, Consistency, Isolation, and Durability

In ACID:

- **Atomicity:** a transaction must not expose partially completed state outside its guaranteed scope.
- **Consistency:** data invariants are preserved when a transaction executes properly along with its defined constraints.
- **Isolation:** concurrent transactions observe/affect each other according to the isolation level.
- **Durability:** the effects of a committed transaction survive across the classes of failures promised.

An operation can be **atomic yet not durable across power loss** under a configuration that does not flush sufficiently; a write can be durably saved on one node yet **not atomic across three different stores**. Distinguish each property when choosing technology.

## 4. Timeline: Four Types of Interruptions for the Same Write

Suppose a client writes `order-101 = paid` and receives a response. Afterwards, one of four incidents occurs:

| Incident | What to check | Why an ACK may not be enough |
| --- | --- | --- |
| **Process crash** | After restart and log replay, does the state remain? | If ACK occurred before durable storage, data only in RAM can be lost |
| **Power loss / OS crash** | Was the journal/commit log actually flushed as configured? | Kernel page cache or non-durable storage controller buffers |
| **Node/disk loss** | Does another replica have sufficiently recent data and get elected during failover? | Local fsync does not protect when the device holding the data is destroyed |
| **Site/cluster loss / accidental delete** | How far back can backup/PITR restore and reconciliation recover? | Replication may propagate deletes as well; backups may lag behind in time |

Two distinct trade-off groups:

1. **Single-node durability:** WAL/AOF/commit log, fsync, disk type, volume persistence, flush group settings.
2. **Survival across node/site loss:** replication, quorum acknowledgments, independent fault domains, failover, backups, and tested recovery.

A large replica count does not replace fsync; fsync on a single node does not replace replicas or backups.

## 5. MongoDB: Write Concern Defines the Acknowledgment Threshold

MongoDB provides **write concern** to specify the acknowledgment level required for a write operation. When working with a replica set, common options are:

- `w: 1`: requires the primary to acknowledge that it has processed the write under the system's semantics; does not wait for majority replica acknowledgment.
- `w: "majority"`: waits for the write to be acknowledged by a majority of eligible voting members under the deployment's majority mechanism.
- `j: true`: requests journaling acknowledgment under supported mechanisms, meaningful for crash durability within the corresponding scope.
- `wtimeout`: limits the wait time for the write concern level; a timeout does not necessarily mean the operation **was never applied**.

The exact behavior of `majority` with respect to journaling depends on the configuration and MongoDB version, including options such as `writeConcernMajorityJournalDefault` in supported deployments. **Do not assume majority acknowledgment automatically equals all replicas having durably flushed to disk in every configuration.** You must verify actual parameters, inherited write concern, and storage configuration.

### 5.1. Java Example Specifying Write Concern

With the synchronous MongoDB Java driver:

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

final class MongoShipmentWriter {
    private final MongoCollection<Document> collection;

    MongoShipmentWriter(MongoClient client) {
        WriteConcern concern = WriteConcern.MAJORITY
            .withJournal(true)
            .withWTimeout(5, TimeUnit.SECONDS);

        this.collection = client.getDatabase("shipping")
            .getCollection("shipments")
            .withWriteConcern(concern);
    }

    boolean updateStatus(String id, String status) {
        UpdateResult result = collection.updateOne(
            eq("_id", id),
            set("status", status)
        );
        return result.getMatchedCount() == 1;
    }
}
```

This snippet illustrates how to **attach durability intent to the adapter's collection**. It assumes data has an `_id` of the right type and the operation modifies only one document. In a real application, you should also check state transition conditions, version/optimistic concurrency, access permissions, and idempotency.

Distinguish the following:

- A call not throwing an exception may indicate the driver received an ACK under the **applied** `writeConcern`.
- `matchedCount = 0` means no document matched the filter, **not** a successful write that took effect.
- `modifiedCount = 0` can appear when the new value equals the old value; you cannot look solely at the modified count to conclude the command failed.
- If the driver receives a write concern timeout, the change may already have been applied in part of the system; **do not blindly retry non-idempotent business operations**.
- Waiting for majority can increase latency or return an error when the cluster lacks enough qualifying members, unlike an early ACK such as `w:1`.

### 5.2. If the Primary Stops Operating Immediately After ACK

Consider `w:1` when the primary returns an ACK before secondaries receive the write. If the primary fails before the write is protected by election/replication mechanisms, an ACKed write may not appear on the new primary or may be rolled back under applicable conditions.

Choosing `w: "majority"` is typically aimed at reducing the risk of an acknowledged write being lost when some members leave the cluster; it does not replace durable storage, recovery, and configuration conditions. If stronger on-disk durability guarantees are needed, journaling must be considered alongside the appropriate acknowledgment level.

For multi-document operations, if atomicity across related documents is required, you must evaluate **transactions** according to MongoDB's capabilities. A series of individual `updateOne` commands using majority does not automatically form a transaction.

### 5.3. Do Not Treat retryWrites as a Business "Exactly Once" Guarantee

`retryWrites` assists certain eligible driver operations on retryable errors under corresponding deployment conditions. It does not guarantee that an entire workflow `record order -> send notification -> call payment gateway` produces only a single effect.

You should have a `requestId` or `idempotencyKey` and a unique constraint or a method to query the result from the authoritative source. Especially on a timeout after a write, the client does not yet know whether the command committed: the right response may be **outcome unknown**, not simply "failed."

## 6. Redis: SET's OK Response and Memory Durability Are Two Different Things

Redis typically prioritizes in-memory data for low latency. A command like:

```redis
SET shipment:101 delivered
```

can be processed by the server and respond `OK` once the change is in Redis's working state. However, the risk of data loss after a restart depends on how **RDB snapshots, AOF (Append Only File), replication, storage durability**, and operational policies are configured.

### 6.1. RDB: Periodic Snapshots

RDB saves point-in-time snapshots of data according to a snapshot policy. If the process or host loses data before the next snapshot, recent changes may **not be in the last snapshot**. Thus RDB may suit data that tolerates a bounded data-loss window or backup purposes, but it is not proof that every ACKed command is immediately durable.

You must know the most recent successful snapshot time, RDB file location, storage volume, and restore capability. Simply enabling `save` settings is insufficient if snapshots fail due to disk space or write permissions without monitoring.

### 6.2. AOF and fsync Policies

When AOF is enabled, Redis records mutating operations to a log that can be used to reconstruct state. The `appendfsync` setting determines sync requirements:

| Mode | Idea | Typical trade-offs |
| --- | --- | --- |
| `always` | Requests frequent sync on every write per Redis's supported mechanism | Reduces data-loss window on crash, increases I/O and latency cost |
| `everysec` | Requests periodic sync roughly every second during normal operation | Balances performance and durability; has a window of recent unsynced changes |
| `no` | Leaves flush/sync timing to the OS and environment | Harder to bound the data-loss window |

These descriptions are **expected behavior under normal conditions**, not an absolute guarantee on the exact bytes surviving every crash, hardware failure, or misconfiguration.

You must also check disk durability, AOF files, AOF rewrite capability, free space, persistence failure alerts, and restart/replay time. Do not store non-reconstructible transactional data in memory-only Redis simply because `SET` returns `OK`.

### 6.3. Replication and WAIT Are Not fsync Across All Replicas

Redis replication is typically asynchronous. The `WAIT` command can wait for a number of replicas to acknowledge receiving/applying prior writes on the connection per Redis semantics, but **replication ACK does not prove data has been fsynced to disk on the replicas**.

Some Redis versions provide `WAITAOF` to wait for AOF write conditions on local/replicas where supported; syntax and availability must be verified against the actual version and deployment. Even with AOF acknowledgments, you still need failover design, failure-domain scoping, and backups; a single command must not be advertised as a durable transaction across all failures.

Example distinguishing the logic:

```text
SET cart:101 ...       -> Redis accepts write and returns command result
WAIT ...               -> can wait for replicas per command semantics
WAITAOF ...            -> if supported/configured, waits for AOF conditions
Backup/restore test    -> proves recoverability of the whole system
```

These are distinct milestones. Do not write code that treats "received SET OK -> declared backed up."

### 6.4. Redis as a Cache or Authoritative Data Source?

If Redis only caches `shipment status` fetched from MongoDB, losing all keys after a restart may be an availability or performance incident, **not a loss of source state**, provided the cache can be rebuilt. If Redis stores the sole copy of an order with no other source, the exact same incident can be **business data loss**.

Therefore, there is no single persistence configuration for every Redis deployment:

- Rebuildable cache: prioritize cache hit rate, TTL, eviction, memory limits, and rebuild strategy.
- Critical sessions: decide whether users can tolerate being logged out after failover/restart.
- State with business effects: choose an authoritative source, AOF/replication/failover policy, idempotency, and backups based on RPO.
- Data with TTL: if durably stored and restored, it can still expire immediately after restore according to its configured expiration timestamp.

**Persistence does not make a TTL value live forever.**

## 7. Cassandra: Consistency Level Is Not the Same Setting as Commit Log

A Cassandra write typically involves a coordinator and the replicas owning the partition. Each replica uses structures such as **commit log** and **memtable**; data is written to SSTables via flush/compaction over the storage lifecycle.

Two important policies must be distinguished:

1. **Statement consistency level:** how many replicas must acknowledge for the client to receive a success result.
2. **Commit-log durability configuration:** how each replica writes and syncs its log, such as `batch` or `periodic` modes of `commitlog_sync` in the respective Cassandra deployments.

Also check `durable_writes` at the keyspace level; for business data requiring durability, do not arbitrarily disable durable writes. Do not equate a `LOCAL_QUORUM` ACK with both replicas having flushed their commit logs to disk under every configuration.

### 7.1. Example: RF=3, LOCAL_QUORUM

Suppose data is replicated with `RF=3` in one data center and the application uses `LOCAL_QUORUM`. When two replicas satisfy the acknowledgment condition, the coordinator can return success under the operation's consistency level.

```text
Replica A: received write and returned ACK
Replica B: received write and returned ACK
Replica C: has not received or finished processing

LOCAL_QUORUM in this DC: 2/3 ACKs satisfied
```

However, the question **"what if the entire system loses power before the next commit log sync?"** is different from **"have two replicas ACKed?"** The answer depends on the commit log policy, storage hardware, failure type, and restart behavior.

If only `LOCAL_ONE` is used, one replica acknowledging can suffice for the application to continue, yet losing that exact replica before other copies catch up increases the risk for the newly ACKed write. Conversely, a higher quorum increases the number of required acknowledgments but can reduce availability and increase latency under failures.

### 7.2. Java Code: Setting Consistency Level on Write

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

final class CassandraShipmentEventWriter {
    private final CqlSession session;

    CassandraShipmentEventWriter(CqlSession session) {
        this.session = session;
    }

    void append(
        String shipmentId,
        java.time.Instant occurredAt,
        java.util.UUID eventId,
        String eventType
    ) {
        SimpleStatement statement = SimpleStatement.newInstance(
                "INSERT INTO shipment_events "
                + "(shipment_id, occurred_at, event_id, event_type) "
                + "VALUES (?, ?, ?, ?)",
                shipmentId, occurredAt, eventId, eventType)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }
}
```

This example assumes the table has the listed columns and a partition/clustering key suited to the access pattern. It only illustrates selecting the **replica acknowledgment level**. Calling `setConsistencyLevel` in the Java driver does not change `commitlog_sync` settings across nodes.

When using Cassandra, also consider:

- Which node is chosen as coordinator and whether the local DC is configured properly.
- Hints can help complete replication when a node returns, but **hinted handoff is not a backup or a guarantee against data loss**.
- Repair/anti-entropy addresses replica divergence via specific mechanisms; it does not replace log durability and backup policies.
- TTL, tombstones, compaction, and gc grace can affect data lifecycle/deletion; avoid confusing "no longer readable" with "physically deleted from disk immediately."
- Choosing an appropriate consistency level does not turn multiple separate INSERTs into a linearizable multi-partition transaction.

### 7.3. Beware of Timeouts and Partially Executed Mutations

If a `LOCAL_QUORUM` write times out, one replica may have received the write, or two may have received it while the response to Java was lost. Do not conclude "not written" and emit a new event with a different ID. Use a stable `eventId`, appropriate key-based upsert, or business-level deduplication; then reconcile by querying at the chosen consistency level.

LWT operations (if used to guard write conditions) have their own semantics and costs and cannot be replaced by raising the consistency level of a regular `INSERT`.

## 8. Neo4j: Successful Commit, Transaction Log, and Cluster Durability

Neo4j is designed for transactions, with a transaction log and corresponding recovery mechanisms. When using the Neo4j Java Driver, a **managed write transaction** can commit successfully according to the database's mode; that is a stronger guarantee than merely sending a Cypher statement over a socket without checking the outcome.

However, you must distinguish:

- **Commit acknowledgment:** the transaction committed under the database and deployment configuration.
- **Local durability:** the transaction log and storage engine maintain recoverability across supported failures.
- **Durability across node/cluster changes:** depends on topology, leader/writer mechanisms, replication, and cluster membership state.
- **Disaster recovery:** still requires backups, transaction log retention, and tested restore procedures according to product capabilities.
- **Projections outside Neo4j:** if the graph is updated from MongoDB/Cassandra events, a successful commit in Neo4j does not prove the authoritative source event was durably produced or recovered.

### 8.1. Java Code: Observing Transaction Boundaries

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jShipmentGraphWriter {
    private final Driver driver;

    Neo4jShipmentGraphWriter(Driver driver) {
        this.driver = driver;
    }

    void setStatus(String shipmentId, String status) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            session.executeWrite(tx -> {
                tx.run(
                    "MERGE (s:Shipment {id: $id}) "
                    + "SET s.status = $status",
                    Map.of("id", shipmentId, "status", status)
                ).consume();
                return null;
            });
        }
    }
}
```

The example assumes a uniqueness constraint on `Shipment.id` to avoid duplicate nodes under concurrent writes; using `MERGE` alone does not replace all data constraints. `executeWrite` may re-run the callback on certain retryable errors per the driver mechanism. Therefore:

- Do not send emails or call payment APIs **inside the callback** without appropriate idempotency mechanisms.
- Handle commit/timeout errors as situations where **the outcome may be uncertain**.
- Do not treat a Neo4j commit as an atomic transaction together with a separate Redis/MongoDB/Cassandra write.
- Read-your-writes in a cluster may require bookmarks or causal context depending on the API and deployment; that is a **visibility guarantee**, distinct from write durability.

Neo4j has multiple versions, deployment modes, and clustering mechanisms. When committing to RPO/RTO in production, verify against the documentation matching your exact deployment rather than inferring from the application calling `executeWrite`.

## 9. Comparison Table: Which Settings Determine the ACK Milestone?

| Data store | What a successful Java call usually says | Settings to verify before promising durability |
| --- | --- | --- |
| MongoDB | The operation's write concern was satisfied | `w`, `j`, journaling, replica set, majority settings, timeouts, storage |
| Redis | The command was accepted by Redis per protocol and instance state | RDB/AOF, `appendfsync`, replicas, `WAIT`/`WAITAOF` if supported, eviction/TTL, disk |
| Cassandra | Enough replicas responded per the statement consistency level | RF, local DC, consistency level, `durable_writes`, `commitlog_sync`, storage, repair |
| Neo4j | The transaction finished/committed per driver/database when the callback succeeded | Transaction log, transaction commit, cluster topology, storage, backup, log retention |
| Replicated / projected read model | The pipeline applied part of the data to the read store | Event delivery, offsets, idempotency, replay, watermarks, authoritative source |

You cannot rank "database X is always more durable than database Y" solely from a write call or a node-count diagram. A fair comparison must define **the same data class, the same failure model, and the same acknowledgment threshold**. Options that cannot meet the required RPO should be eliminated before comparing latency or cost.

## 10. Timeouts, Lost ACKs, and the Consequences of Retries

One of the most dangerous business bugs is interpreting a `timeout` as "definitely no write occurred."

Suppose a Java client calls an inventory reservation service:

```text
t0  Client sends requestId=R-101, reserve 2 items
t1  Database writes and acknowledges per configuration
t2  Server updates authoritative source
t3  Network drops the response back to Java
t4  Java receives timeout and does not know request state
```

Two different outcomes are possible from the client's perspective: the request never committed, or the request committed but the ACK was lost. If the application generates a new `requestId=R-102` and retries, it may reserve inventory a second time.

### 10.1. Designing Safe Retries

One approach:

1. Generate an **idempotency key** for the *business intent* before the first attempt.
2. Persist the request state and its effect within an atomic boundary supported by the system.
3. On timeout, query by the **same** idempotency key using a read path with sufficient guarantees.
4. If already completed, return the recorded result; if incomplete or inconclusive, apply bounded retries or reconciliation.
5. Enforce a unique constraint, conditional write, or appropriate transaction so two concurrent requests with the same key cannot produce two effects.

Pseudocode example:

```java
ReservationReceipt reserveSafely(
    String requestId, String sku, int quantity
) {
    // Pseudocode: this operation must be atomic at the authoritative source.
    return reservationStore.createOrLoadByRequestId(
        requestId, sku, quantity
    );
}
```

The method name above **does not prove atomicity**: the adapter must implement it using the store's real capabilities, and it must be tested with two concurrent threads. A conditional `upsert` on the wrong key can still create two records.

### 10.2. Three Error Categories to Separate

| Error | Meaning | Action |
| --- | --- | --- |
| Input rejected before sending | No valid write was sent | Fix data/permissions, do not retry the same error |
| Server confirmed rejection | Clear response about conflict, validation, or failed condition | Apply business rules based on the result |
| Timeout or connection lost after sending | **Unknown** whether the write succeeded | Reconcile / check idempotency before retrying |

Product-specific error codes can give more detail, but never collapse **every exception** into `false` or `Optional.empty()`. Likewise, never use "reading from an arbitrary replica did not show the data" as proof the operation did not commit: the replica may simply be lagging.

## 11. Data Lifecycle: Durable Storage Does Not Mean Kept Forever

Alongside crash durability, a system must specify **how long data lives**, when it is deleted, and what happens to replicas, logs, or backups.

```mermaid
flowchart LR
    W[Write acknowledged] --> A[Active records]
    A -->|Replication| R[Replicas]
    A -->|Backup / snapshots| B[Backup copies]
    A -->|TTL / retention / delete| D[Logically removed]
    D --> C[Compaction / cleanup]
    B --> X[Backup retention expiry]
    C --> P[Physical reclamation varies]
    X --> P
```

This diagram only illustrates management paths; not every store performs compaction, backup, or physical deletion the same way.

### 11.1. TTL, Expiration, and Eviction Are Not Synonymous

| Mechanism | Meaning | Misconception to avoid |
| --- | --- | --- |
| **TTL** | Value expires after a duration or at a timestamp per store rules | Not a guarantee of physical deletion at the exact microsecond of expiry |
| **Retention** | Policy for keeping data for business or regulatory purposes | Does not guarantee replicas and backups are all deleted immediately |
| **Eviction** | Removing data due to memory/storage pressure or cache policy | Should not be treated as proof the data completed its business lifecycle |
| **Logical delete / tombstone** | Marking data deleted for replicas and readers to honor | Does not guarantee bytes have vanished from logs, SSTables, or snapshots |
| **Compaction / garbage collection** | Reclaiming obsolete versions and data per engine policy | Timing does not necessarily align with the delete operation |
| **Backup expiry** | Expiration of backup retention period | Must verify deletion paths, access controls, and recoverability |

For example, Redis has expiration and eviction mechanisms; a key can disappear due to TTL or memory policy, and the two causes should be distinguished in telemetry. MongoDB TTL indexes delete documents via a background job and do not promise deletion at the exact instant the threshold is crossed. Cassandra TTL typically involves tombstones and the SSTable/compaction lifecycle; expired data may physically remain for some time. Neo4j should not be assumed to have Redis-like automatic TTL deletion for properties or nodes unless the application implements an appropriate process.

### 11.2. Can Restored Data Still "Expire"?

Suppose a Redis shopping cart has a 30-minute TTL. A backup is taken at 10:00, the key expires at 10:15, and the system restores at 11:00. Even though the backup stored the key, **expiration rules** may cause the key to expire upon restore; do not design procedures assuming all data present in a backup will revive and persist indefinitely.

For other databases, restoring to a snapshot taken before a delete operation can cause previously deleted data to **reappear** unless deletion/tombstone replay or reconciliation procedures are applied. Recovery procedures must therefore account for both **the backup timestamp** and **changes occurring after the backup**.

### 11.3. Backups and Data Deletion Rights

When handling personal data deletion requests or complying with retention periods:

1. Identify the primary source, replicas, caches, event logs, analytics copies, and related backups.
2. Document deletion/expiration policies for each store type.
3. Determine whether restoring from an older backup would resurrect deleted records.
4. Establish a procedure to reapply deletion requests after a restore when needed.
5. Inspect logs, journals, snapshots, temporary files, and third-party copies per security policy.
6. Do not claim "completely physically deleted" just because a query no longer returns the record.

Durability protects data during failures; retention and deletion are **lifecycle governance** mechanisms. Both must be tested, because keeping data too long can also violate business or legal requirements.

## 12. Replication, Backup, and Point-in-Time Recovery Address Different Risks

### 12.1. Replication Is Not Backup

Replication improves read/write availability or survival when some nodes fail. However, if an accidental delete is successfully replicated to every replica, the system still loses the required data. If a logic bug overwrites state in bulk, replication can replicate the corrupted state as well.

A backup is a **recoverable copy with its own timestamp and retention policy**, designed to protect against incidents like accidental deletion, logical data corruption, multi-node loss, or disasters. Backups can have lag and must be restore-tested to verify usability.

```text
Replica:       continuous serving or node replacement on failure
Journal/WAL:   recovering committed state on the respective node/engine
Backup:        restoring a dataset from a saved point
PITR:          using snapshots + change logs to recover to
               a supported point in time within the retention window
Rebuild:       recreating caches/projections from the authoritative source
```

PITR does not exist by default for every NoSQL service or edition. You must verify support, log retention periods, snapshot consistency, and operational procedures for your exact deployment.

### 12.2. A Successful Backup Does Not Prove a Successful Restore

A meaningful backup test must perform a **restore in an isolated environment** and verify:

- Backup files are readable, metadata matches, and restore permissions are valid.
- Schemas, indexes, accounts/access, and versions are compatible.
- Critical data is complete: events, transactions, status codes, and versions.
- Logs can be applied to reach the target recovery point.
- Expired TTL records are handled properly after restore.
- Projections/caches rebuild in the proper order and with proper idempotency.
- Actual elapsed time from incident detection to service restoration meets RTO.
- The restore procedure cannot accidentally overwrite production.

Do not stop at a `backup completed` message in a dashboard. A backup that cannot be safely restored under incident pressure does not meet recovery objectives.

### 12.3. Backups Across Multiple Stores Need Consistency Boundaries

A logistics system might simultaneously use MongoDB as the order source, Cassandra for scan events, Redis as cache, and Neo4j as a graph projection.

If MongoDB is backed up at 12:00 while Cassandra is at 11:55 and Neo4j is at 12:02, the datasets may describe **different** states. Per-store backups taken independently do not automatically form an atomic snapshot of the entire application.

A viable architectural approach is:

- Choose an **authoritative source** and define an event/sequence point for recovery.
- Restore the source first; from retained events and logs, replay/rebuild read models.
- Persist consumer checkpoints to know how far each has applied.
- Require consumers to handle duplicate, out-of-order, and late-arriving events under clear rules.
- Verify application invariants after restore, not just record counts in each database.

If non-rebuildable data exists only in a projection, change the design or back it up as an authoritative store accordingly; do not label a store containing unique information a "cache."

## 13. Writing to Multiple Stores Does Not Mean a Cross-Store Transaction

Suppose a `confirmDelivery` flow performs three actions:

1. Updates order status in MongoDB.
2. Writes history to Cassandra.
3. Updates the relationship graph in Neo4j and invalidates the Redis cache.

Even if **each** call has strong write acknowledgment in its own store, the system can still stop after step 1, before steps 2 and 3. Setting `majority` in MongoDB and `LOCAL_QUORUM` in Cassandra does not create an atomic transaction across all stores.

A feasible design:

```mermaid
flowchart TB
    API[Java confirmDelivery] --> TX[Commit state + outbox atomically]
    TX --> AUTH[(Authoritative database)]
    AUTH --> REL[Outbox relay]
    REL --> EVENT[Durable event transport]
    EVENT --> CS[Cassandra event projection]
    EVENT --> NG[Neo4j graph projection]
    EVENT --> RC[Redis cache invalidation]
    CS --> MON[Consumer offsets / reconciliation]
    NG --> MON
    RC --> MON
```

The critical condition of the **transactional outbox** is that the business change and the outbox record are written within **the same transaction boundary** of a supporting source. The relay may deliver duplicates if it fails after publishing an event but before marking it published. Therefore, consumers must handle retries safely using `eventId`/`operationId` and have a replay plan.

### 13.1. The API's "Write Succeeded" Milestone Must Be Transparent

There are three distinct business response types:

- **Command accepted:** the system accepted the request for processing, e.g., HTTP `202 Accepted`, without claiming the effect has committed.
- **Authoritative committed:** data at the authoritative source has committed under policy; other projections/caches may still lag behind.
- **Fully propagated:** required projections have reached the specified checkpoint; if the business truly needs this milestone, it must track and wait with a timeout.

Do not display "updated across all systems" when only the source has committed. At the same time, HTTP requests do not necessarily have to wait for every projection if the public screen tolerates eventual consistency; describe the promise accurately.

### 13.2. Duplicate Events and Conflicting States

A consumer should consider:

- An `eventId` sufficient to recognize an already-applied event.
- An `aggregateVersion` or sequence ensuring older events do not overwrite newer state.
- Conditional writes or transactions protecting checkpoints together with effects.
- Ensuring replay does not re-trigger notifications, loyalty points, payments, or external side effects.
- Bounded retries/dead-letter handling and operational procedures when an event cannot be deserialized.

Not every projection needs cross-store transactions; however, there must be **eventual convergence and verifiable reconciliation**.

## 14. Java Design: Expressing Durability Expectations by Use Case

A `save(Object)` method does not specify what the application is waiting for. You can separate use cases and adapters by write semantics:

```java
import java.time.Instant;

record ShipmentId(String value) {}
record WriteCommandId(String value) {}

record StateChange(
    ShipmentId shipmentId,
    WriteCommandId requestId,
    String targetStatus,
    long expectedVersion
) {}

record CommitReceipt(
    ShipmentId shipmentId,
    long committedVersion,
    Instant committedAt
) {}

// Contract: return CommitReceipt only when the source of truth
// has acknowledged the state at the published guarantee level.
// Does not promise other projections have synced.
interface ShipmentCommandStore {
    CommitReceipt commitStatusChange(StateChange command);
}
```

Under this contract, the adapter must explicitly decide:

- How is `expectedVersion` checked **atomically** with the write operation?
- Does `requestId` have a unique constraint and return the recorded result on duplicate submissions?
- Is `committedVersion` generated by the authoritative source or guessed by the client?
- Which MongoDB/Redis/Cassandra/Neo4j configuration satisfies the stated ACK level?
- If a write concern or commit times out, should it return an **outcome unknown** error or a **definite rejection**?
- When the client needs read-your-writes, how does it use versions or causal context to avoid stale reads?
- When the network drops after the database commits, how does a retry receive the same receipt?

A Java interface only structures the promise; adapter configuration, transactions, and tests prove that promise. **Do not** let a use case arbitrarily downgrade write concern or durability to reduce latency while processing payment commands.

### 14.1. Redis Java Example: OK Is Not a Backup

With the Lettuce Java client, an illustrative local example:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

final class RedisAckExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create(
            "redis://localhost:6379"
        );

        try (StatefulRedisConnection<String, String> conn =
                 client.connect()) {
            String result = conn.sync().set(
                "shipment:101", "delivered"
            );

            System.out.println(result); // Usually OK
            // MUST NOT infer from OK that AOF has fsynced,
            // replicas wrote durably, or backups contain the value.
        } finally {
            client.shutdown();
        }
    }
}
```

This snippet only verifies the Redis command result under its current semantics. To make stronger durability claims, you must design and test **server configuration and recoverability**. Do not hardcode Redis passwords in URIs in source code; in real environments, use secret management, TLS, and least-privilege permissions.

### 14.2. What Evidence Should a Write Result Carry?

If an API needs read-your-writes or post-timeout reconciliation, `CommitReceipt` can carry `requestId`, entity version, writer source identifier, and business status. Never invent a property like `isDurableForever=true`: durability promises must live in an explicit contract tied to actual configuration.

For operations accepted for asynchronous processing, return a clear `operationId` and `PENDING` status; when the client polls, the server queries the authoritative source or committed workflow state. Returning HTTP 200 merely because an event was placed in process RAM is insufficient to declare the business operation complete.

## 15. Testing Crashes, Node Loss, and Recovery: Do Not Check Only ACKs

To verify durability, you must inspect **data after a failure**, not just logs showing the server previously returned success. Use an authorized test environment; never intentionally shut down or destroy production resources.

### 15.1. Experiment Matrix

| ID | Scenario | What to measure/verify |
| --- | --- | --- |
| D1 | Write 1,000 records with requestId; ACK then perform controlled process restart | ACKed request count, readable records, versions, and uniqueness |
| D2 | Write continuously then terminate process abruptly in test | Which ACKed writes survive recovery, under which configuration |
| D3 | Simulate power/volume loss in test environment | Difference between journal append, fsync, and disk durability |
| D4 | MongoDB primary stops after `w:1` writes | Under what conditions ACKed writes can roll back or be lost |
| D5 | MongoDB `majority` and journaling per configuration | Survival across failover, latency, write concern timeouts |
| D6 | Redis RDB-only vs. AOF `everysec`/`always` under same load | Potential data-loss window, replay time, p95/p99 impact |
| D7 | Redis replica failover after `SET` / `WAIT` | Whether ACKed replicas hold sufficient data for the expected outcome |
| D8 | Cassandra `LOCAL_ONE` vs. `LOCAL_QUORUM` writes | Number of ACKed replicas, cross-DC state, errors, and recovered data |
| D9 | Cassandra changing `commitlog_sync` in test environment | Differences in sync/latency/durability by configuration |
| D10 | Neo4j writer loses connection during transaction | Which transactions commit, which clients time out, post-failover state |
| D11 | Restore older backup after data was deleted or expired | Whether TTL, tombstones/deletes, and data unexpectedly "resurrect" |
| D12 | Restore source MongoDB and rebuild Redis/Cassandra/Neo4j | Projections converge properly per checkpoints without duplicate side effects |
| D13 | Intentionally delete test data by mistake then restore | Whether independent backups restore replicated deletes |
| D14 | Record ACKs then lose all nodes/storage in a single failure domain | Actual RPO and recovery mechanism, not relying on node counts on diagrams |

You can narrow tests to the technologies actually in use. If you cannot simulate real power loss, clearly document **the limits of the test** rather than claiming power-loss resilience based solely on a process restart.

### 15.2. Maintain a Write Reconciliation Ledger Before Injecting Faults

Each test request should carry a unique ID, for example:

```text
requestId, businessKey, expectedVersion, startTime, responseStatus
R-101, S-101, 11, 2026-11-29T09:00:00Z, ACK
R-102, S-102, 12, 2026-11-29T09:00:01Z, TIMEOUT
R-103, S-103, 13, 2026-11-29T09:00:02Z, ACK
```

After recovery, query at **the designed consistency level** and compare:

- Writes that were **ACKed** yet missing after recovery (violates expectations if within the guaranteed scope).
- Writes that **timed out** yet appear after recovery (proves timeout does not mean "never committed").
- Requests applied twice, with wrong versions, or breaking invariants.
- Which events/outbox records have not yet been applied to projections and how long catch-up takes.
- Latency and error counts in windows before, during, and after failover.

Remember that a record missing after recovery may have **legitimately expired via TTL**. When measuring unintended data loss, separate policy-compliant expiration and deletion.

### 15.3. Choose Metrics Aligned with the Promise Before Optimizing Speed

A useful set of metrics:

- Write ACK rate by write concern/consistency level.
- `p50/p95/p99` end-to-end write latency, including controlled retries.
- Count of `unknown write outcome` events and reconciliation duration.
- Count of ACKed records missing after failure tests within the contract scope.
- Replication lag, AOF/fsync lag, commit log errors, or transaction log metrics as available.
- Last backup timestamp, backup lag, and periodic restore drill results.
- Observed RPO and observed RTO in each test scenario.
- Read-model recovery time, event backlog, and event replay rate.
- Deletions/TTLs lagging behind requirements or data reappearing after restore.

A dashboard showing only `write_latency` does not tell you whether an ACK survives a crash. Conversely, watching only `replication lag` does not prove a backup file can restore.

## 16. Common Misconceptions

| Misconception | Why it is wrong | Correction |
| --- | --- | --- |
| "Driver returned success, so it's definitely on disk" | ACK depends on configuration and product | Specify acknowledgment level, journaling/AOF/commit log |
| "There are 3 replicas so data cannot be lost" | Replication can be async; replicas can share a failure domain | Verify replica ACK, sync, placement, failover, backup |
| "Quorum means all nodes fsynced" | Quorum counts acknowledgments; sync is a separate setting | Separate CL/write concern from per-node storage settings |
| "Redis WAIT guarantees durability on power loss" | Replication ACK does not mean disk flush | Check AOF, `appendfsync`, WAITAOF if available, backups |
| "RDB exists, so every recently ACKed command survives" | Periodic snapshots can lag behind in time | Measure recovery point from actual snapshots |
| "Cassandra wrote to memtable, so commit log isn't needed" | Memtable is an in-memory structure | Check `durable_writes`, commit log, and sync settings |
| "MongoDB majority defaults to j:true everywhere" | Majority journaling depends on configuration/version | Verify specific write concern and storage settings |
| "Neo4j transaction succeeded means Redis is updated too" | There is no automatic cross-store transaction | Use outbox/events and idempotent consumers |
| "Backups replace replicas for availability" | Restore takes time and does not serve online immediately | Separate HA, RTO, and backup/PITR |
| "After delete, zero bytes remain on disk" | Logs, SSTables, snapshots, and backups have separate lifecycles | Retention policy, compaction, key management, verification |
| "Timeout means the server did nothing" | Response can be lost after commit | Use request IDs, lookup, and safe retries |
| "Durable data lives forever" | TTL, retention, eviction, and intentional deletes exist | Distinguish durability from lifecycle |

## 17. Case Study: Confirming Delivery Across Four Stores

Suppose a Java system processes delivery events. Architecture:

- MongoDB stores the final state of shipments and is the **authoritative source**.
- Cassandra stores scan history by device and day.
- Redis holds a 15-minute cache for the tracking screen.
- Neo4j is a projection of the shipment–warehouse link network.
- The application may only report **"Delivered successfully"** after the authoritative state is acknowledged under the published policy; projections may update with lag.

You must design:

1. **Write contract:** when Java returns `CommitReceipt`, MongoDB's `writeConcern`/journal level, and how to handle `matchedCount=0`.
2. **Idempotency:** if POST is sent twice with the same `requestId`, how to prevent awarding loyalty points or issuing refunds twice.
3. **Data propagation:** outbox/events from the authoritative source to Cassandra, Redis, and Neo4j; how consumers handle duplicate and out-of-order events.
4. **Durability by failure level:** process crash, primary failover, disk loss, full region loss — what RPO/RTO values are valid?
5. **Lifecycle:** Redis TTL expiry, Cassandra TTL/tombstones (if any), how long MongoDB order records must be kept, and from which source Neo4j projections can be rebuilt.
6. **Backup/restore:** if restoring MongoDB to a point before a valid delete command, how to reapply the deletion request.
7. **Testing:** create at least six test cases covering ACK, timeout, failover, restore, replay, and data deletion.
8. **Cost/latency decisions:** if waiting for majority+journaling exceeds the SLO, which SLO or design adjustments would you make instead of silently lowering the durability threshold?

**Evaluation tip:** a passing solution must distinguish "source committed" from "projections caught up," explicitly address uncertain timeouts, and never confuse replication with recoverability.

## 18. Checklist Before Claiming a Write Is Durable

For each critical write action, verify:

1. **Meaning of response:** ACK at which level, under which conditions?
2. **Atomicity scope:** single key, document, partition, transaction, or multiple services?
3. **Storage policy:** are journal/WAL/AOF/commit logs synced appropriately for the failure model?
4. **Replication:** how many replicas acknowledge and are copies in independent failure domains?
5. **Failure classes to survive:** process crash, power loss, node/disk/site loss tested individually.
6. **RPO and RTO:** are there concrete targets, evidence from recovery tests, and an accountable owner?
7. **Backup/PITR:** are there independent backups, restore test schedules, and projection rebuild procedures?
8. **Timeout/unknown outcome:** is there an idempotency key and reconciliation against the authoritative source?
9. **Lifecycle:** are TTL, retention, eviction, tombstones, and backup expiry properly defined?
10. **Read-your-writes:** do critical screens have mechanisms to prevent showing stale state violating the promise?
11. **Observability:** are there metrics for persistence failures, replica lag, restore results, data loss, and unknown-status requests?
12. **Acceptance testing:** are ACKed writes verified after failures, not only when the cluster is healthy?

**Conclusion:** an "acknowledged write" result is meaningful only with respect to **the stated acknowledgment level, durability configuration, topology, and failure scope**. A Java application should promise "durably saved" only when it knows that promise is enforced by the system and verifiable after a crash or failover. Even with replication, journaling, and transactions, backup/restore and lifecycle policies are still required so data survives — or is deleted — in accordance with business requirements.
