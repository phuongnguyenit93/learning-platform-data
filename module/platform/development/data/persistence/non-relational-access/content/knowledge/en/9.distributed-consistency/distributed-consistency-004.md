# Write Acknowledgment Levels Differ from Synchronizing Every Replica

## Learning Objectives

After this lesson, you can:

- Distinguish **write acknowledgement**, **durability**, **replication**, **applied on replica**, and **read visibility**.
- Explain why a client receiving `success` **does not mean** every replica, cache, index, and read model already holds the new version.
- Select and interpret write concern, read concern, or consistency levels in MongoDB, Redis, Cassandra, and Neo4j according to business requirements.
- Design Java read/write paths that handle replica lag, uncertain write outcomes after timeouts, retries, idempotency, and leader failovers.
- Establish criteria for measuring replication lag, testing network failures, and verifying correctness before using data in critical decisions.

## 1. Problem Statement: ACK Received, Why Does a Read Still See Stale Data?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications work with NoSQL across document, key-value, wide-column, and graph models, typically via MongoDB, Redis, Cassandra, or Neo4j. For scalability and high availability, these systems can maintain **multiple data replicas** across different nodes.

An e-commerce application performs two operations:

1. Mark order `o-117` from `NEW` to `PAID`.
2. After the update API returns success, another screen reads the order from a replica and still sees `NEW`.

That is not necessarily a driver bug. It may simply be that **the acknowledgment level requested by the write is weaker than the synchronization level required by the read path**.

~~~mermaid
sequenceDiagram
    participant App as Java API
    participant P as Primary/Leader
    participant R1 as Replica A
    participant R2 as Replica B
    App->>P: Write status = PAID
    P->>P: Apply write locally
    P-->>App: ACK per write policy
    Note over App,R2: This ACK does not prove all replicas caught up
    App->>R2: Read order right after ACK
    R2-->>App: status = NEW (stale copy)
    P-->>R1: Replicate and apply write
    P-->>R2: Replicate and apply write
    App->>R2: Read again after R2 catches up
    R2-->>App: status = PAID
~~~

The diagram illustrates only one configuration that can ACK before all replicas catch up; **it does not literally describe the exact algorithm of all databases**. Another system might wait for a quorum before ACKing, or use a consensus protocol instead of solely shipping changes from primary to secondaries.

The core point is that **the contract of an ACK must be read alongside both the write policy and read policy**, never inferred merely from HTTP `200 OK` or the existence of a replica.

## 2. Five Distinct Milestones in the Data Write Lifecycle

Consider a `status = PAID` write passing through these milestones:

| Milestone | What Happens | What Cannot **Yet** Be Inferred |
| --- | --- | --- |
| **Received** | A node receives the request | Data was saved successfully |
| **Local applied/accepted** | The node processes the change locally | Other nodes received the change |
| **Durability acknowledgement** | Meets the durability condition required by the backend/config | All replicas applied it, or every external copy updated |
| **Replication acknowledgement** | Reaches the required number of replicas or quorum | Remaining replicas have caught up |
| **Read visibility / convergence** | Designated read path observes the new version; may gradually converge further | A single ACK proves every cache, external index, and geographic region is synchronized |

Milestones do not always happen in one strict order: each database has distinct semantics for logging, committing, applying, and responding. An ACK can encompass multiple milestones, but only **within its configured scope**.

### 2.1. Where Is the ACK Issued?

Three intuitive levels:

~~~text
                3 nodes storing replicas: A, B, C

t0  A = NEW          B = NEW          C = NEW
t1  A = PAID         B = NEW          C = NEW
     | A 1-node ACK can return here.

t2  A = PAID         B = PAID         C = NEW
     | A 2/3 quorum ACK can return here.

t3  A = PAID         B = PAID         C = PAID
     | All 3 replicas in the example have caught up.
~~~

At `t2`, a **majority has processed it** while C is still stale. A client reading directly from C without additional constraints can still observe `NEW`. Also distinguish “the replica received the record” from “the replica durably persisted it or exposes that version to reads”: exact details depend on the product and replication mode.

### 2.2. Durability Is Not Read Freshness

**Durability** asks: *If a node or process fails, to what guaranteed extent is the data retained?*

**Consistency/read visibility** asks: *Which version will a read at a specific moment observe?*

A system can:

- Write durably across multiple nodes while a read-serving replica has not yet applied the new record.
- Serve ultra-fast in-memory reads on one node while the write has not yet cleared the durability threshold needed if that node crashes.
- Read from an external cache or projection outside the cluster and observe stale data even though the cluster's write concern succeeded.

Therefore, never say **“synchronized”** without specifying: *synchronized to which nodes, up to receipt or apply stage, within which cluster, over what timeframe, and for which read paths*.

### 2.3. Replication Factor Differs from Acknowledged Replicas

**Replication factor (RF)** indicates how many copies of data the system is designed to maintain within a defined scope. It is not the number of replicas that ACKed **a specific write**.

With RF = 3:

- ACK level = 1 does not mean only one replica exists permanently.
- ACK level = 2 does not mean the third replica has received the new record.
- RF = 3 does not prove three healthy nodes are always online.
- RF = 3 within one datacenter differs from replicas distributed across multiple datacenters.

Moreover, there may be Redis caches, search indexes, event consumers, or projection tables **that are not replicas of the same database**. An ACK from the source database does not cover those logical copies.

## 3. Write Acknowledgement, Read Consistency, and Ordering Guarantees

### 3.1. Write Side: Requiring Completion Conditions

A **write concern** or **write consistency level** typically expresses: *before returning success, what responses or conditions must the system obtain from the relevant node group?*

Stronger requirements usually increase waiting conditions, raise latency, or reduce availability when nodes lose connectivity. Yet **systems sharing the same term `QUORUM` or `MAJORITY` do not necessarily run the same algorithm**.

### 3.2. Read Side: Selecting Nodes and Allowed Data Visibility

Read paths also have a contract:

- Read from primary/leader or from replica/follower?
- Read by requiring one replica, a quorum, or a dedicated guarantee mechanism?
- Is **read-your-writes** (seeing one's own writes) required?
- Is **monotonic reads** (never seeing an older version after seeing a newer one) required?
- Is a **linearizable read** needed for sensitive decisions?

Two requests may hit **the same database**, yet one reads the primary and the other reads a secondary. In that case, one request observing `PAID` does not guarantee the other immediately sees `PAID`.

### 3.3. Terms Easily Conflated

| Term | Brief Meaning | Must Not Be Interpreted As |
| --- | --- | --- |
| **Eventual consistency** | Once changes stop and convergence conditions hold, replicas can reach the same state | “Guaranteed synced within 1 second” |
| **Read-your-writes** | A session/client has a way to observe its own writes | All clients on all replicas see it immediately |
| **Monotonic reads** | Within a guaranteed read sequence, after observing a newer version, reads do not revert to older ones | Every read everywhere is always fresh |
| **Causal consistency** | Preserves causal order among properly linked operations/observations | Atomic transaction across MongoDB, Redis, and Cassandra |
| **Linearizability** | Operations can be observed as taking effect at a single point between start and finish, matching real-time order | Equivalent merely to “majority ACK” in every system |
| **Durability** | Data survives the failure classes it is designed to protect against | Every replica already serves the new version for reads |

**A strong write level does not automatically create a strong read level.** You must evaluate write settings, read settings, sessions/cursors/bookmarks, node routing, and engine semantics together.

## 4. MongoDB: `w:1`, `w:"majority"`, and Reading Secondaries

A MongoDB replica set clearly illustrates the difference between an ACK and synchronizing all replicas. One primary receives writes; secondaries replicate and apply changes via the replica set mechanism.

### 4.1. Write Concern Levels to Distinguish

| Setting | Practical Interpretation | Consequence |
| --- | --- | --- |
| `w:0` | Does not wait for server write acknowledgment per unacknowledged contract | Client may miss certain write errors; unsuitable for critical invariants |
| `w:1` | Waits for primary acknowledgment per configuration | Secondaries may not have received it yet; certain failover scenarios risk rolling back un-majority-committed writes |
| `w:"majority"` | Waits for acknowledgment conditions on a majority of eligible data-bearing members per replica set semantics | Does not require **all** secondaries to have caught up |
| `j:true` | Requests journal-related acknowledgment per storage mechanism/configuration | Does not mean “synced to all replicas”; must be read together with `w` and configuration limits |

Actual durability of `w:"majority"` combined with journaling depends on the storage engine and configuration (e.g., majority journaling semantics). Do not summarize write concern as “never loses data under any disaster” without failure scope and backup policies.

Example requesting majority ACK:

~~~javascript
db.orders.updateOne(
  { _id: "o-117", tenantId: "shop-a", version: 7 },
  { $set: { status: "PAID" }, $inc: { version: 1 } },
  { writeConcern: { w: "majority", wtimeout: 5000 } }
);
~~~

The intent is to treat the write as successful only when the requested write concern condition is met. If `wtimeout` expires, the operation **may still have been applied on the primary** without reaching the desired acknowledgment; the application must treat the outcome as **uncertain** rather than assuming nothing was written.

`version` in the filter is an optimistic concurrency control measure, independent of write concern. An operation with `w:"majority"` can still execute an invalid business update if state-transition preconditions are not protected.

### 4.2. Reading from Secondaries Can Still Lag

Suppose a write achieves `w:"majority"` on a three-member replica set. A third secondary has not applied the write yet:

~~~text
Primary:      status=PAID, version=8
Secondary A:  status=PAID, version=8
Secondary B:  status=NEW,  version=7  <-- still lagging
~~~

Immediately after ACK, a read with `readPreference: secondary` can land on Secondary B and observe the stale version. **Majority write acknowledgment does not turn every secondary into a real-time latest reader.**

The read path is also governed by **read concern**:

- `local`: reads data available on the serving node under local semantics; does not prove the data is majority-committed.
- `majority`: returns only data satisfying MongoDB's majority-committed condition; **does not mean** reading the real-time latest version from any secondary.
- `linearizable`: special guarantee for certain primary reads when used under supported conditions and proper configuration; carries cost/limits and is not a default for all queries.

**Read concern** and **read preference** are not the same thing. Having `readConcern: "majority"` while routing to a lagging secondary still does not let you infer *read-your-writes*.

### 4.3. Java Sync Driver: Choosing the Write Path ACK Level

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

final class MongoPaymentWriter {
    private final MongoCollection<Document> orders;

    MongoPaymentWriter(MongoCollection<Document> source) {
        this.orders = source.withWriteConcern(
                WriteConcern.MAJORITY.withJournal(true));
    }

    UpdateResult markPaid(
            String tenantId, String orderId, long expectedVersion) {
        return orders.updateOne(
                Filters.and(
                        Filters.eq("_id", orderId),
                        Filters.eq("tenantId", tenantId),
                        Filters.eq("version", expectedVersion)),
                Updates.combine(
                        Updates.set("status", "PAID"),
                        Updates.inc("version", 1L)));
    }
}
~~~

This Java Sync Driver example assumes `_id` is a string, `version` is an integer, and the collection runs on a replica set supporting the write requirement. In production:

1. `matchedCount == 0` may be caused by a missing order, wrong tenant, or changed version; classify per API contract.
2. Only report “written as required” when the call actually succeeds **under the selected write concern**.
3. Timeouts or write concern errors can be an **uncertain outcome**. Never generate a new ID and recreate the order blindly.
4. Never use one collection's write concern to imply Redis cache or other projections have updated.

### 4.4. Read-Your-Writes and Causal Sessions

MongoDB supports **causal consistency** for certain operation sequences with sessions and compatible read/write concerns. A session helps a client maintain causal context between writes and reads. However:

- You must **use the proper session** or pass a valid context, rather than opening unrelated connections.
- Reading via a secondary may **wait for the replica to catch up** to the session's marker, causing latency or timeouts.
- Read sequencing does not automatically cover data written to Redis, Elasticsearch, or Cassandra.
- If stronger read policies are required, also evaluate read preference, read concern, and operation traits.

Application-level logic example:

~~~text
POST /orders/o-117/pay
  -> MongoDB write with majority acknowledgement
  -> API returns orderId + version=8

GET /orders/o-117
  -> read via a path guaranteeing sufficient freshness per contract
     (primary or appropriate causal session)
  -> never read an arbitrary lagging secondary and conclude the write was lost
~~~

## 5. Redis: Primary ACK, Asynchronous Replication, and `WAIT`

Redis is commonly used as a cache, counter store, session store, or high-speed read model. In replicated Redis setups, **replication from primary to replicas is fundamentally asynchronous**. A `SET` command acknowledged by the primary does not prove replicas have received or durably persisted the new data.

### 5.1. What Does `SET` Success Mean?

~~~redis
SET order:shop-a:o-117:status PAID
~~~

When the client receives `OK`, the server has processed the command according to command semantics and connection settings. That **does not mean**:

- Any Redis replica has applied the command.
- Data has been fsynced to disk on all nodes.
- Failover will always pick a replica that received the new command.
- MongoDB, as the source of orders, has changed.

If an application uses Redis as a cache, the source of truth may still reside in MongoDB or another database; a successful `SET` in Redis only confirms cache state under its own contract.

### 5.2. `WAIT` Waits for How Many Replicas Received the Change?

Redis provides the `WAIT` command to wait for a number of replicas to acknowledge processing the replication stream up to the offset of preceding writes on the same connection:

~~~redis
SET order:shop-a:o-117:status PAID
WAIT 1 1000
~~~

In this example, it waits up to roughly **1,000 ms** for **at least one replica** to report receiving the change under the command's semantics. `WAIT` returns the **count of replicas that acknowledged**, which can be smaller than requested on timeout. Commands must execute in the proper connection context so the offset is tracked as expected.

What `WAIT` **does not** guarantee:

- That data was durably fsynced to disk on all nodes.
- That Redis has become a strongly consistent database with consensus transactions.
- That the replica the client reads from afterward is necessarily one of the replicas that ACKed.
- That the system cannot lose an ACKed write under every failover scenario.

Even when `WAIT` meets the requested replica count, **Redis failover and persistence mechanisms must still be evaluated independently**. When high durability is required, review AOF/RDB, fsync policies, replica configuration, and backup/recovery plans; never use `WAIT` alone as a zero-data-loss guarantee.

### 5.3. AOF/RDB and Replication Are Orthogonal Axes

| Mechanism | What It Helps Address | What It Does Not Solve Alone |
| --- | --- | --- |
| AOF | Logs operations for recovery per persistence policy | All replicas updated, immediate reads of latest version |
| RDB snapshot | Point-in-time data snapshots | Writes after the snapshot surviving a crash |
| Replication | Increases read capacity and creates replicas | Turning primary ACKs into cluster-wide consensus commits |
| `WAIT` | Waits for a given replication feedback level | Fsync durability and absolute failover guarantees |
| TTL | Automatically expires cache entries per policy | Ensuring the authoritative business record exists |

On Redis configurations and versions supporting additional persistence-waiting mechanisms, consult exact command contracts and topology before use. Never conflate **replication ACK** with **persistence ACK**.

### 5.4. Cache Must Never Decide Whether a Transaction Completed

E-commerce example:

~~~text
MongoDB: order PAID (authoritative source)
Redis:   order NEW  (cache not yet invalidated)
~~~

For a user's order list page, brief stale data may be acceptable if the contract only promises near-real-time updates. But for an endpoint checking “allow shipment release if paid”, **never rely solely on a cache without freshness guarantees**.

The typical pattern is to write to the canonical source first, emit events via outbox/CDC, use idempotent consumers to invalidate or update caches, and **read the source** when making critical business decisions.

## 6. Cassandra: `ONE`, `QUORUM`, `ALL` Do Not Mean “Everywhere Is Fresh”

Cassandra stores multiple replicas per partition according to its **replication strategy**, and applications choose a **consistency level** per read or write query. This model differs from a MongoDB replica set and clearly illustrates distinctions among ACK levels.

### 6.1. Example with RF = 3 in a Single Datacenter

Suppose a partition has three replicas A, B, and C:

| WRITE Consistency Level | Intuitive Condition with RF=3 | Trade-off |
| --- | --- | --- |
| `ONE` | One replica satisfies the write condition | Generally better latency/availability; fewer replicas acknowledge |
| `QUORUM` | Majority of replicas: 2/3 | Waits for more replicas; not all of them |
| `ALL` | Waits for all 3 involved replicas | Stricter condition; availability drops if one replica is unresponsive |
| `LOCAL_QUORUM` | Quorum within the local datacenter | Depends on RF in that datacenter; says nothing about remote DCs catching up |

In multi-datacenter deployments, evaluate RF **per datacenter**, the replication strategy type, and the differences between `QUORUM`, `LOCAL_QUORUM`, and `EACH_QUORUM`. For example, `LOCAL_QUORUM` does not prove replicas in remote datacenters have applied the record.

**Note:** Counting ACK nodes here is a common intuitive reading of Cassandra consistency levels, not a promise that data is backed up outside the cluster, that projection tables are synced, or that consumers have observed the new value.

### 6.2. Read CL and Write CL Must Be Evaluated Together

With RF = 3, a familiar choice is `W = QUORUM (2)` and `R = QUORUM (2)` to create **overlap between participating replica sets**. The intuitive formula:

\[
R + W > RF
\]

When the replica model and operation preconditions hold, this avoids reads touching only replicas that never participated in the write.

However, **never infer automatically that all operations are linearizable in real time**:

- Cassandra commonly reconciles versions using timestamps and conflict-resolution rules; concurrent writes or skewed timestamps can produce results outside business expectations.
- Replica state, topology, repairs, read reconciliation, timeouts, and operation type all shape actual behavior.
- **Lightweight transactions (LWT)** use a dedicated conditional/consensus protocol, which is not equivalent to merely raising the CL on a regular write.
- Other read tables or data copied outside Cassandra do not share the source partition's quorum invariants.

Thus, an invariant like “never create two orders with the same code” should not rely solely on `QUORUM`. Use appropriate keys/tables, conditional operations, check LWT's `[applied]`, and design idempotency.

### 6.3. Query-Driven CQL

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Write command:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = d2c0f959-d9a6-4307-a44e-aa1396d0501c
IF version = 7;
~~~

`IF version = 7` is a **conditional update (LWT)**, distinct from a regular update carrying `QUORUM`. When LWT returns `[applied] = false`, the condition failed: a newer record may already exist. On timeout, never assume `[applied] = false` because the outcome is uncertain.

### 6.4. Java Driver 4: Choosing CL Per Call

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;

final class CassandraOrderReader {
    private final CqlSession session;
    private final PreparedStatement statement;

    CassandraOrderReader(CqlSession session) {
        this.session = session;
        this.statement = session.prepare("""
            SELECT status, version
            FROM orders_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    Row readWithLocalQuorum(String tenantId, UUID orderId) {
        BoundStatement bound = statement
                .bind(tenantId, orderId)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);
        return session.execute(bound).one();
    }
}
~~~

This example assumes the schema above and compatible RF configuration in the datacenter. In real systems:

- Choose **read consistency** by required freshness, not solely by request cost.
- Configure request deadlines, retry policies, and controlled execution profiles.
- For conditional/LWT writes, also set an appropriate **serial consistency** to govern the LWT condition; do not mechanically rely on regular CL for conditional operations.
- Handle empty results, unavailable/timeout errors, and partial-replica writes.

### 6.5. Why Does Even `ALL` Not Mean Every Application Copy Is Synchronized?

Suppose a Cassandra write achieves `ALL` for partition `orders_by_id`. This does not mean:

- Redis cache has been refreshed.
- Table `orders_by_customer_day` updated by a consumer has caught up.
- Kafka consumers have finished processing the event.
- Neo4j graph has updated related relationships.
- Off-cluster backup snapshots contain the change.

Similarly, a `LOCAL_QUORUM` write does not mean remote datacenters have caught up, even though replication normally continues after the ACK.

## 7. Neo4j: Confirmed Transactions and Bookmarks for Causal Reads

Neo4j's replication, transactions, and routing depend on **version, edition, and topology**. In a cluster, clients can send write transactions to an eligible member and then read through other members.

### 7.1. A Transaction ACK Is Not an ACK from Every Read Location

A transaction writing a relationship:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
MATCH (s:Shipment {tenantId: $tenantId, uid: $shipmentId})
MERGE (o)-[:HAS_SHIPMENT]->(s)
RETURN o.uid AS orderId;
~~~

When the transaction commits successfully, the application receives results under the cluster and deployment guarantees. That does not prove **all read replicas or external consumers** have applied the transaction and can immediately return the new result.

In particular, if the application uses **read routing** to offload the write-serving node, a subsequent read may execute on a lagging member.

### 7.2. Bookmarks Connect Causal Chains Across Sessions

Neo4j Driver supports **bookmarks**, representing committed transaction progress per the driver contract. After a write session succeeds, the application can pass the bookmark to a related read session so the driver/cluster preserves causal ordering or waits for the reading member to catch up.

~~~text
Session A (WRITE)
  -> CREATE/UPDATE relationship
  -> transaction commits
  -> obtain bookmark B

Session B (READ, pass bookmark B)
  -> wait for read location to reach progress B if needed
  -> read relationship after transaction A
~~~

A bookmark **does not synchronize across MongoDB/Redis/Cassandra**, does not guarantee reading all latest concurrent transactions outside the tracked causal chain, and does not replace graph permissions or constraints.

For APIs requiring read-your-writes, applications can use a bookmark manager or pass bookmarks along operation chains per driver version capabilities. Measure potential **latency increases when readers wait to catch up**; wait times must still be bounded.

### 7.3. Constraints and Business Consistency Are Separate Concerns

A Neo4j transaction ACKed at the desired level does not mean business data is valid. If `Order.uid` must be unique, create an appropriate uniqueness constraint. If `HAS_SHIPMENT` must obey order state rules, combine validation with conditional transaction logic. **Durability/replication** is no substitute for **invariant enforcement**.

## 8. Four Systems, Four Kinds of ACK Evidence

| Technology | Typical ACK Form | What Can Still Happen After ACK | Read Factors Requiring Further Thought |
| --- | --- | --- | --- |
| MongoDB | Primary (`w:1`) or majority (`w:"majority"`) acknowledgment | Other secondaries have not applied yet; external caches/projections lag | Read preference, read concern, sessions/causal consistency |
| Redis | Primary processes command; `WAIT` can wait for replicas | Replication/persistence/failover limits; other caches un-updated | Replica reads can be stale; authoritative source may live outside Redis |
| Cassandra | `ONE`, `LOCAL_QUORUM`, `QUORUM`, `ALL` per topology | Out-of-scope/remote replicas or cross-partition read tables un-updated | Read CL, reconciliation, partition keys, LWT for conditionals |
| Neo4j | Transaction commit per cluster/edition contract | Read members lagging, other applications out of sync | Read routing, bookmarks, transaction boundaries |

**Never rank systems solely by the words `MAJORITY`, `QUORUM`, or `ALL`.** The exact contract depends on replication algorithms, operation types, datacenter scope, persistence settings, read paths, and product versions.

### 8.1. Strength Typically Trades Off Against Latency and Availability

Requiring ACKs from more nodes can:

- Reduce the risk of acknowledging prematurely before certain failures.
- Force operations to wait on slow nodes or cross-datacenter networks.
- Return errors/timeouts rather than confirming early when healthy nodes are insufficient.
- Raise p95/p99 tail latency if replicas experience uneven lag.

Do not pick `ALL` merely because the name sounds “safest”. If one replica under maintenance stalls every critical write, availability losses can outweigh the benefit. Base choices on **RPO, RTO, SLOs, failure scope**, and business tolerance for stale data.

## 9. On Timeouts: Write Outcome May Be Unknown

This is one of the biggest risks when Java applications access distributed datastores.

~~~mermaid
sequenceDiagram
    participant Client as Java service
    participant DB as Database
    Client->>DB: UPDATE order status=PAID
    DB->>DB: Apply change
    Note over Client,DB: Network disrupted before ACK reaches client
    DB--xClient: ACK lost
    Note over Client: Client receives timeout, unsure if write happened
~~~

There are at least three possibilities:

1. The command never reached the database: no change occurred.
2. Part of the system applied the command without reaching the required ACK level.
3. The command reached the required ACK/commit level, and only the response was lost.

Clients usually **cannot reliably distinguish** these cases from a timeout exception alone. Therefore:

- **Do not** infer timeout = database did not write.
- **Do not** generate a fresh `orderId` and immediately recreate the order.
- **Do not** blindly retry a counter increment or payment notification indefinitely.
- Query status by stable ID, inspect versions, or look up an idempotency table.

### 9.1. Idempotency Differs from Write Concern

Write concern asks “how much of the system must ACK before returning success”. **Idempotency** asks “does resending the same request produce additional side effects”.

Example:

~~~text
POST /orders/o-117/pay
Idempotency-Key: pay-shop-a-o-117-v7

If the same request is resent:
  - Return the processed result, if already completed.
  - Or return an in-progress status per contract.
  - Never charge a second time.
~~~

Depending on the system, an idempotency key typically needs scoping by tenant, operation type, payload fingerprint, and sufficiently durable result storage. A short-TTL `SET NX` in Redis cache **does not by itself guarantee** durable idempotency for payment workflows.

### 9.2. Versions Prevent Lost Updates

Suppose an order is at `version = 7`. Two requests both want to modify it:

~~~text
Request A: WHERE id=o-117 AND version=7
Request B: WHERE id=o-117 AND version=7
~~~

With an appropriate atomic conditional operation:

- One request can update version to 8.
- The other request must not silently overwrite version 8 using a stale snapshot.
- The application re-reads state and returns a meaningful conflict.

**Version/conflict detection** cannot be replaced by majority ACKs. A write replicated to every replica can still be **a business-incorrect update** if the caller used stale data or skipped conditional checks.

### 9.3. Retries Are Safe Only When Operations Are Safe

| Operation Type | Retry After Timeout | Note |
| --- | --- | --- |
| Read by ID | Usually safe | Overall deadline, backoff, and appropriate read level |
| Write same ID and payload via deterministic overwrite | Safe if invariants/idempotency are properly designed | Must not trigger varying external side effects per attempt |
| MongoDB `$inc` / Redis `INCR` | Not automatically safe | Can increment twice |
| Creating records with a new random ID per retry | Unsafe | Easily duplicates entities |
| Cassandra conditional write | Must check outcome and reconcile | Timeout does not reveal `[applied]` |
| Neo4j retryable transaction callback | Safe within driver rules | Callback must not send emails or write non-idempotent external systems |
| Cache invalidation by key | Usually safe | Avoid repopulating stale data from out-of-order events |

A proper retry policy must have **attempt limits**, **deadlines**, **backoff with jitter**, structured error classification, and in-flight request caps to avoid overloading an already degraded cluster.

## 10. Designing Consistency Contracts in the Java Layer

Do not let every use case call a generic `repository.save()` without knowing its ACK level. A clearer design separates **business intent** from **adapter details**.

### 10.1. Express Requirement Levels Instead of Exposing Driver Config Names

~~~java
import java.util.UUID;

record TenantId(String value) {}
record OrderId(UUID value) {}

enum WriteRequirement {
    LOW_LATENCY,          // Accepts lower ACK level per contract.
    REPLICATED_DURABLE    // Waits for defined replica/durability level.
}

enum ReadRequirement {
    EVENTUAL_OK,          // Can read lagging cache/replica.
    READ_YOUR_WRITES,     // Must preserve prior write context.
    AUTHORITATIVE         // Prefers authoritative source/read path.
}

record WriteReceipt(
        OrderId id,
        long newVersion,
        WriteRequirement requirementSatisfied) {}

interface OrderConsistencyPort {
    WriteReceipt markPaid(
            TenantId tenant, OrderId id,
            long expectedVersion,
            String idempotencyKey,
            WriteRequirement requirement);
}
~~~

`WriteRequirement.REPLICATED_DURABLE` is strictly an **application policy label**. Each adapter must define its exact mapping (e.g., MongoDB majority+journal, or a specific Cassandra consistency level); never attach this label if the backend **cannot provide the defined guarantee**. A Redis cache must not be advertised as offering durability equivalent to a canonical transactional store merely because of `WAIT`.

`requirementSatisfied` in `WriteReceipt` states that the **write call's** condition was met, not that all replicas and external consumers are synchronized. To represent an uncertain write result, use **a distinct outcome type**, never fabricate a `WriteReceipt`.

### 10.2. Representing Success, Conditional Failure, and Uncertain Outcomes

~~~java
sealed interface WriteOutcome
        permits Applied, Conflict, UnknownOutcome {}

record Applied(long version) implements WriteOutcome {}
record Conflict(String reason) implements WriteOutcome {}
record UnknownOutcome(String operationId) implements WriteOutcome {}
~~~

Example:

- **Applied:** driver/adapter confirmed the operation met the requested ACK contract.
- **Conflict:** an update precondition definitely failed, such as optimistic locking mismatch.
- **UnknownOutcome:** timeout/disconnect leaves the application unsure whether the write committed; must reconcile via `operationId` and idempotency key.

Never lump `UnknownOutcome` into `Conflict` or “not found”. For workflows charging money or reserving inventory, that mistake can trigger severe double effects.

### 10.3. Post-Write Read Paths Must Have Contracts

A service can establish policies like:

~~~text
POST /orders/o-117/pay
  - Conditional write to source with appropriate ACK level.
  - Return version=8 and operationId.

GET /orders/o-117?consistency=authoritative
  - Read source under authoritative conditions.
  - Do not read caches/projections not guaranteeing version >= 8.

GET /orders/o-117/summary
  - May read Redis if a few seconds of lag is acceptable.
  - Include metadata/cache age if required by contract.
~~~

Do not let clients request a strong guarantee the backend does not support. If a request requires read-after-write without a way to pass sessions/bookmarks/versions or route reads appropriately, the system must **state the limitation or reject it** rather than returning stale results as if guaranteed.

### 10.4. Choosing ACK Levels Is a Use-Case Decision

| Feature | Write/Read Levels to Consider | Reason |
| --- | --- | --- |
| Checkout, inventory deduction | Conditional writes with clear durability; sufficiently fresh source reads | Must never double-process or decide on stale versions |
| Saving shopping cart | May choose lower latency depending on RPO and cart value | Controlled, deliberate trade-off |
| Caching product display names | Eventual reads from Redis | Short-lived stale data is acceptable |
| Activity timeline | May read lagged projections if disclosed by API | Prioritizes scalability and throughput |
| Access permission management | Rely on sufficiently fresh authoritative source/policy | Stale data can cause security leaks |

This illustrates how to frame questions, **not a default configuration matrix** for all organizations. RPO/RTO, data type, topology, and compliance requirements dictate actual settings.

## 11. Measuring Replication Lag and Testing Network Failures

### 11.1. What Should Be Observed?

| Metric | Purpose |
| --- | --- |
| **Write acknowledgement latency** p50/p95/p99 | Measures the cost of reaching the requested ACK level |
| **Replication/apply lag** per node/group | Shows which replicas are falling behind |
| **Read freshness/observed version** | Verifies clients observe sufficiently fresh copies |
| **Write concern / consistency timeout** | Tracks writes failing to achieve ACK within deadline |
| **Unavailable/quorum errors** | Detects when too few nodes meet conditions |
| **Unknown write outcomes** | Tracks operations requiring reconciliation |
| **Retry count, retry budget** | Detects retry storms |
| **Cache/projection lag** | Distinct from source database replication lag |
| **Failover duration and rollback/reconciliation** | Evaluates behavior during leader/primary transitions |

**Never measure API latency alone and conclude the cluster is synchronized.** A fast API might just wait for the primary; a slow API might be hitting a distant quorum node or retrying. Observe both the **chosen acknowledgment condition** and **actual read-path freshness**.

### 11.2. Disconnect Testing

In an authorized test environment, prepare three operations:

1. A **conditional write** by ID and `version`.
2. A **read via primary/leader or supported strong read level**.
3. A **read via replica/cache/projection** that may lag.

Run these scenarios:

| Scenario | What to Observe | Pass Criteria |
| --- | --- | --- |
| Isolate one replica before write | Which ACK levels still succeed? | Behavior matches configured level; does not claim full sync |
| Throttle one replica | p95/p99 ACK and read freshness | Does not promise latency/freshness outside contract |
| Drop connection after server processes write | Client receives timeout | Surfaces unknown status and performs idempotent reconciliation |
| Switch primary/leader after `w:1` or equivalent | Might record require reconciliation? | Never assumes weak writes are always durable |
| Read from a lagging replica | Can stale version be returned? | Strong read paths avoid violating contract |
| Projection/cache updates slowly | UI data diverges from business data | Critical use cases read the right source |
| Consumer receives duplicate or out-of-order events | Does final state regress? | Uses versioning and idempotent processing |

Never inject faults in production solely for demonstration. With MongoDB/Cassandra/Neo4j, testing must use realistic versions, topologies, and configurations matching the target deployment; mocks cannot prove replication or failover behavior.

### 11.3. Defining Freshness SLOs

A requirement like “data must sync quickly” is hard to verify. Split it into two parts:

~~~text
Acknowledgement SLO:
  99% of writes satisfy the selected ACK condition within a 500 ms budget.

Read freshness SLO:
  99% of reads via projection observe the new version
  within 3 seconds after a successful source ACK.
~~~

These thresholds are **illustrative only**; calibrate them to workload, geography, and the business impact of stale data. Beyond p99, specify behavior when the SLO is breached: fall back to source, return “processing”, block sensitive actions, or alert operations.

## 12. Comprehensive Scenario: Orders, Inventory, and Read Models

An e-commerce system uses:

- **MongoDB:** stores authoritative orders and payment status.
- **Redis:** caches order summaries for fast UI display.
- **Cassandra:** records processing progress events and time-based read tables.
- **Neo4j:** stores relationships among orders, shipments, and delivery routes.

A user just paid order `o-117`. After the Java service writes MongoDB and returns `200 OK`, the list UI reading Redis still shows `NEW`. At the same time, Neo4j lacks the shipment relationship; the Cassandra tracking table has not received the new event yet.

### 12.1. Questions

1. What does MongoDB's `w:"majority"` ACK prove? Does it prove Redis, Cassandra, and Neo4j are synchronized?
2. If using `readPreference: secondary` right after a majority write, can reads still see `NEW`? What must change if the API promises read-your-writes?
3. If Redis `SET` succeeds and `WAIT 1 1000` returns `1`, can we conclude Redis data is durable across every failover?
4. With Cassandra RF=3 in a single DC, how does `ONE` differ from `QUORUM`? Does `LOCAL_QUORUM` guarantee all replicas in other datacenters have updated?
5. If Java receives a write timeout while MongoDB already bumped version from 7 to 8, what should happen before retrying?
6. What does a Neo4j bookmark solve? Why does it not replace idempotent consumers updating the other stores?
7. Design criteria to know a payment is business-complete, decoupled from “every read model has converged”.

### 12.2. Solution Guidance

**Question 1:** `w:"majority"` waits for write acknowledgment conditions inside the MongoDB replica set per policy; it does not wait for all secondaries and does not touch Redis/Cassandra/Neo4j. **A successful write call is successful under the write store's contract**, not a distributed transaction across every component.

**Question 2:** Yes. A lagging secondary can still return stale versions. If the endpoint requires read-your-writes, choose a sufficiently fresh read path (e.g., primary with compatible concern/session) or use a causal session with proper conditions and deadlines; never arbitrarily read stale caches/projections.

**Question 3:** No. `WAIT` waits for replication acknowledgments up to an offset, not fsync across all nodes or immunity to write loss across all failure/failover modes.

**Question 4:** At RF=3, `ONE` waits for one replica while `QUORUM` waits for a majority of two replicas. `LOCAL_QUORUM` covers only the local datacenter and its RF; it does not allow concluding remote replicas caught up. For source data requiring read consistency, evaluate R and W together within the same scope.

**Question 5:** Timeouts yield uncertain outcomes. Using the same `operationId`/idempotency key, re-read the source record by ID and check status/version before acting again. If payment has external gateway side effects, check transaction status through the payment gateway's idempotency contract rather than relying solely on MongoDB version.

**Question 6:** Bookmarks link causal ordering across Neo4j sessions and can make readers wait for required transaction progress. They do not control Redis or Cassandra and do not automatically make redelivered events idempotent.

**Question 7:** First define the **authoritative store protecting payment invariants** and completion criteria (e.g., provider confirmation, recording the result and order status under idempotency/version protection). Once the canonical source satisfies those conditions, return the corresponding business outcome. Redis/Cassandra/Neo4j can update asynchronously via outbox/CDC; monitor `projectionLag` and allow source reads to verify critical transactions. Never revert payment status to “unsuccessful” simply because a cache is stale.

### 12.3. Exercise Extension

Define a verification matrix:

| Query / Command Pattern | Data Source | Required ACK / Freshness Level | Behavior When Replica / Projection Lags |
| --- | --- | --- | --- |
| Pay order | Business source and payment partner | Conditional write, idempotency, and chosen durability | Never infer from cache; reconcile on timeout |
| View details of just-paid order | MongoDB or sufficiently fresh read path | Read-your-writes | Read canonical source / appropriate causal session |
| View order list on home page | Redis projection | Eventual within published SLO | May display old status and update later |
| Hourly event report | Cassandra read table | Tolerates bounded lag | Record lag and watermark |
| View newly assigned delivery route | Neo4j | Causal read via bookmark if needed | Wait for catch-up or report syncing |

Learners should choose SLOs, timeouts, retry budgets, and settings for a **specific hypothetical topology**, then design experiments proving each promise.

## Conclusion

**A write acknowledgment level** only answers whether the operation met the ACK condition requested by the client and backend. It **does not guarantee that every replica, cache, projection, or external system has applied the new data**. MongoDB distinguishes `w:1`/`majority` and read concerns; Redis has asynchronous replication and `WAIT` with explicit limits; Cassandra uses consistency levels tied to RF and topology; Neo4j pairs transactions with bookmarks for causal read chains. When writing Java applications, design **both write paths and read paths**, preserve IDs/versions and idempotency, classify timeouts as potentially unknown outcomes, measure replication lag, and claim only the guarantee levels verified on real configurations.
