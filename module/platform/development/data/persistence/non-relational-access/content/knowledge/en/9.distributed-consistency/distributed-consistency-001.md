# Strong Consistency, Eventual Consistency, and Guarantees That Must Be Read Carefully

## 1. Why Is It Necessary to Understand the Word “Consistency” Accurately?

Java applications accessing MongoDB, Redis, Cassandra, and Neo4j can read the same data at multiple points in time or across multiple replicas. When the network is slow, a node has just failed, a replica has not caught up yet, or an update message between stores has not yet been processed, two valid read calls can return **two different values**.

For example, product `P-101` has a price of 100,000 VND. An administrator changes the price to 120,000 VND and receives a “saved” response, yet another customer still sees the old price from the Redis cache or an un-updated replica. The engineering question is:

> What has a successful write response actually guaranteed? Within what scope, through which endpoint, and under which failure conditions must the next read observe the new value?

In the **Distributed Consistency** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, we learn how to properly read promises such as *strong consistency*, *linearizability*, *eventual consistency*, *read-your-writes*, *quorum*, and *transaction*. The goal is to design NoSQL access in Java with clear requirements for indexes, transactions, error handling, scaling, and latency; without inferring semantics merely from the label “NoSQL”.

After this lesson, learners can:

1. Distinguish **observable consistency**, **atomicity**, **durability**, **availability**, and **data freshness**.
2. Compare linearizability, serializability, causal/session consistency, and eventual consistency.
3. Correctly interpret MongoDB read/write concern options, Redis replication, Cassandra consistency levels, and Neo4j transactions/bookmarks.
4. Explain why a single driver configuration cannot guarantee consistency across multiple stores.
5. Design read/write contracts and test scenarios for replica lag, timeouts, failover, duplicate writes, or out-of-order events.

## 2. Distinguishing Consistency from Other Properties

In a distributed system, the following terms are related but not synonymous:

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Consistency / read-write consistency** | Which version is a read allowed to observe relative to writes? | After A receives a successful write, must B see the new data? |
| **Atomicity** | Which changes are applied together or not applied at all? | Writing the price and the change log inside one MongoDB transaction |
| **Isolation** | How are concurrent transactions allowed to observe each other's effects? | Do two quantity updates suffer a lost update? |
| **Durability** | Once the system reports a successful write, what kinds of failures can the data survive? | Has the write been journaled, replicated, or is it still in memory? |
| **Availability** | When a component fails, can the system still respond to requests? | Are reads from replicas allowed when the primary is unavailable? |
| **Latency** | To satisfy the conditions above, how long must the user wait? | Waiting for additional replicas to acknowledge can increase write time |
| **Staleness** | By how many versions or how much time does a read value lag behind the source? | Cache returns version 7 when the source is already at version 9 |

An **atomic** write does not by default become **consistently readable at the latest version** across all replicas. A write response under a specific acknowledgment level also does not mean the data has **absolute durability** in every disk failure, software bug, or operational incident.

### 2.1. ACID Transactions Do Not Mean “Always Read the Latest Value”

ACID consists of atomicity, consistency (in the sense of data invariant constraints), isolation, and durability. The **C in ACID** refers to a transaction preserving the system's invariants/validity rules, not automatically having the same meaning as a **consistency model across replicas**.

A database that supports ACID transactions can still serve queries from a lagging replica, depending on read configuration, topology, and system guarantees.

### 2.2. The Scope of a Guarantee Is Mandatory

When reading product documentation or evaluating a driver, always ask:

- Does the guarantee apply to **a single key**, **a document**, **a partition**, **a transaction**, **a client session**, **a database**, or **multiple data systems**?
- Does it apply when reading from the **primary/leader** or also from **secondary/follower** nodes?
- Which **write acknowledgment level** and **read level** does it require?
- What happens during network partitions, leader transitions, or client timeouts?
- Does the guarantee apply to **successfully completed commands** or also to in-flight commands?
- Does it depend on a session, bookmark, version token, or a special middleware?

A phrase such as “strong consistency reads” without answering these questions is insufficient to build a correct API.

## 3. Strong Consistency: Linearizability and Real-Time Ordering

### 3.1. What Is Linearizability?

**Linearizability** is a model in which each individual operation can be thought of as occurring at **a single point in time** between its invocation and completion, while preserving the **real-time order** of non-overlapping operations.

Suppose the write `x = 2` has been confirmed complete. A read of `x` that begins **after** that confirmation point, on the same object protected by a linearizable contract, must observe `2` or the value of a newer write; it cannot return an older version simply because a replica has not caught up.

```mermaid
sequenceDiagram
    participant A as Client A
    participant DB as Consistent store
    participant B as Client B
    A->>DB: write(x = 2)
    DB-->>A: success
    Note over A,B: write completes before read begins
    B->>DB: read(x)
    DB-->>B: x = 2 or newer version
```

Linearizability for a single key **does not imply** that a transaction spanning multiple keys is also atomic or isolated at the desired level.

### 3.2. “Strong Consistency” Is Usually an Insufficiently Specific Label

Product documentation may use the word *strong* for different guarantees: reading from the leader, quorum reads, serializable transactions, or linearizable operations. When designing a use case, replace the vague statement “must be strong” with a verifiable specification:

> “When the order-status update API returns success, every subsequent read of that status starting afterward through the official endpoint must observe that status or a newer one, under the operating conditions published in the contract.”

Then verify that the database actually provides the required guarantee under the topology and configuration in use.

### 3.3. Serializability Is Not the Same as Linearizability

**Serializability** is a transaction isolation level: the outcome of concurrent transactions must be equivalent to **some serial execution order**. That serial order does not necessarily preserve real-time ordering between non-overlapping transactions. **Strict serializability** is stronger in that it combines transaction serializability with the real-time constraint.

| Guarantee | Focus | What Should Not Be Inferred |
| --- | --- | --- |
| Linearizability | Real-time ordering of operations on an object | That multi-key transactions exist |
| Serializability | Transaction outcomes equivalent to serial execution | That this order must preserve real-time |
| Strict serializability | Serialized transactions that preserve real-time order | That it comes automatically just because a system says “ACID” |
| Snapshot isolation | Transactions read a consistent snapshot per the system's mechanism | That it always prevents every type of *write skew* |
| Read committed | Does not read certain uncommitted states per the store's model | That non-repeatable reads or phantoms cannot occur |

Do not equate `readConcern: "majority"`, consistency level `QUORUM`, ACID transactions, and strict serializability.

## 4. Eventual Consistency: Convergence When Updates Stop

**Eventual consistency** states that if **no new updates continue** and the system can exchange/synchronize again under the model's assumed conditions, replicas will eventually converge to a consistent state.

What it **does not promise** without additional mechanisms:

- It does not require a read immediately after a write to see the new version.
- It does not by default prevent a client from seeing new data and then seeing older data on the next read.
- It has no fixed deadline such as “always updated within 2 seconds”.
- It does not by itself prescribe how concurrent writes/conflicts are resolved.
- It does not by default guarantee that the final version reflects the right business intent if the conflict-resolution rule is wrong.

Example with two replicas of the same record:

```text
T0: Replica A = v1 ; Replica B = v1
T1: A receives write v2 and returns ACK per the configured level
T2: B has not received v2 yet; a read from B returns v1
T3: After synchronization/repair, B receives v2
T4: A and B both return v2 (if there are no new writes/conflicts)
```

In a system with **cached queries** or **asynchronous projections**, eventual consistency can arise from the **application architecture**, even when the source store has strong guarantees within its own scope. For example, MongoDB is the authoritative source of the latest product data, while Redis/Neo4j still displays an older version until the consumer processes the event.

### 4.1. Eventual Does Not Mean Bounded Staleness

**Bounded staleness** adds a constraint: staleness does not exceed a specific bound in versions or time under defined conditions.

An SLO like “99% of changes are reflected on the recommendation page within 5 seconds” is a **system measurement target**, not something that automatically turns the eventual consistency model of components into a strict guarantee under all failure cases.

If the business requires a hard bound, you must verify whether the system can actually support, test, and maintain it during network partitions or when consumers stop for several minutes.

## 5. Intermediate Guarantees: Session Reads and Causal Relationships

Not every use case needs global linearizability. Some important user experiences only require **client/session-scoped guarantees** or **causal ordering**.

| Guarantee | Practical Meaning | Example |
| --- | --- | --- |
| **Read-your-writes** | When a client reads again, it sees the results of its own prior writes within the defined session/read conditions | A user who edits their profile sees the new name upon returning to the page |
| **Monotonic reads** | A client does not observe a version older than a version it has already read previously | Page A just showed state 8; page B does not revert to 6 |
| **Monotonic writes** | Writes from one client are applied in the expected order | Writes for “approved” then “shipped” are not reordered |
| **Writes-follow-reads** | A write performed after reading a version is ordered causally after that version | Posting a reply comment to a post just read |
| **Causal consistency** | If event B causally depends on A, anyone observing B must also observe A before or at the same time per contract | Receiving a reply notification must show the original comment |

Causal consistency preserves the **“happens-before” relationship** between operations, whereas independent operations do not necessarily have a single global order. Session-scoped guarantees may require a token, bookmark, or shared context; when switching to a new device or starting a new session without transferring that context, do not assume the guarantee still holds.

### 5.1. Two Read Calls to the Same Endpoint Are Not Necessarily the Same Session

Suppose a user sends a POST update and then a GET routed through a load balancer to a different node/replica. Without a mechanism to guarantee read-your-writes, the GET may see an old version. A design can:

1. Read from a source that provides the necessary guarantee rather than an arbitrary replica/cache.
2. Use a causally consistent session or bookmark/token when the technology supports it.
3. Return `version` after the write; the subsequent read requires a version with `version >= expectedVersion` or waits within a bounded deadline.
4. Display a “syncing” state for projections that do not affect business decisions.

**A version token does not by itself make replicas update faster**; it helps detect stale versions, wait/fallback, or return a meaningful error.

## 6. Read/Write Anomalies You Need to Know

| Phenomenon | Description | Business Risk |
| --- | --- | --- |
| **Stale read** | Reading a value older than a write already acknowledged elsewhere | Displaying outdated, inaccurate information |
| **Non-repeatable read** | Reading the same value twice within the same transaction/flow yields different results | Computation logic built on the assumption that data did not change |
| **Lost update** | Two concurrent updates cause one side's change to be lost | Inventory quantity or configuration gets overwritten |
| **Write skew** | Two transactions read from the same snapshot and modify different records, violating a shared invariant | Two admins both cancel the last remaining on-call shift |
| **Fractured read** | Reading a set of records reflecting versions from inconsistent points in time | Seeing the new order total with old line items |
| **Read going backward** | A client reads v8 and then reads v7 | Status UI jumps backward |
| **Concurrent write conflict** | Two writes without a clear causal order requiring resolution | One update is lost during reconciliation |

Example of a *lost update*:

```text
T0: stock = 10
A: read stock = 10
B: read stock = 10
A: write stock = 9
B: write stock = 9
Result: 9 (should be 8 if both A and B sold one unit)
```

Simply raising the “read level” does not solve this. The business logic needs an atomic conditional update, version/CAS, an appropriate transaction, or a different processing model. Data freshness and correctness of concurrent updates are two related but distinct problems.

## 7. CAP: Speaking Accurately About the Trade-off

The CAP theorem examines a **network partition** scenario in a specific distributed system model: it is impossible to simultaneously guarantee full **linearizable consistency** and **availability** for every request when some nodes cannot communicate.

- **C:** generally understood as a model equivalent to single-copy linearizability in the CAP formulation, not every kind of “consistency”.
- **A:** every request reaching a non-failing node must receive a meaningful response under the model, not a business uptime SLA percentage.
- **P:** a network partition occurs that prevents groups of nodes from exchanging messages.

When there is no partition, there is still a trade-off around latency and synchronization cost, yet the slogan “pick two out of three” does not fully capture real-world design. Most systems cannot prevent network partitions by toggling configuration, so they must decide **behavior during a partition** and which properties to preserve before recovery.

A service can **reject critical writes** to protect correctness while **allowing stale cache reads** for non-critical features. Therefore, labeling an entire system “CP/AP” does not describe the behavior of each individual operation.

### 7.1. What to Ask Instead of “Is This DB CP or AP?”

- When the leader cannot reach a quorum, are write operations **rejected** or accepted locally?
- Are reads served from replicas that may not be sufficiently up to date?
- Does a timeout response indicate a read error, a network error, or an indeterminate write outcome?
- When the network recovers, by what rules are competing writes reconciled?
- Are there repair/replay steps and metrics to monitor stale data?

These are questions verifiable through product version documentation and fault-injection testing.

## 8. Quorums and Why the Simple Formula Is Not Enough

Suppose a record is replicated across `N = 3` replicas. An example configuration requires **`W = 2` replicas to acknowledge a write** and **`R = 2` replicas to respond to a read**. We have:

\[
R + W = 4 > N = 3
\]

In a simple quorum model, the read set and write set must **overlap on at least one replica**. This can help reduce the risk of reading stale data, but it is **not sufficient to automatically claim linearizability** in a real implementation.

Why?

1. Concurrent writes can conflict; proper ordering and version-selection rules are needed.
2. Replicas may rely on client/server-assigned timestamps; clock skew or last-write-wins mechanisms affect the outcome.
3. Reads/quorums can differ across datacenters, topologies, live nodes, and routing policies.
4. Repair, hints, tombstones, failover, and conditional operations have their own semantics.
5. Per-key quorums do not create multi-key consistent snapshots or cross-store transactions.
6. When a request times out, the client may not know how many replicas actually applied the command.

**Quorum is an acknowledgment/consensus mechanism within a specific scope, not a universal synonym for “strong consistency”.**

## 9. MongoDB: Read Concern, Write Concern, and Read Preference Are Three Different Knobs

MongoDB is a document database, yet it provides options that control **what data is read**, **how writes are acknowledged**, and **which node is read from**.

### 9.1. Distinguishing the Three Configurations Precisely

| Configuration | Question It Answers | Common Options |
| --- | --- | --- |
| **Read concern** | What commitment level must the returned data satisfy? | `local`, `majority`, `snapshot`, `linearizable` per supported conditions |
| **Write concern** | What acknowledgment/durability level does the write require? | `w:1`, `w:"majority"`, journal/timeout options |
| **Read preference** | Which replica set member is the read routed to? | `primary`, `secondary`, and other preference options |

A `majority` read concern indicates that the read data has been acknowledged by a majority under MongoDB's semantics; it **does not by itself promise that it is the latest version in real time**. If reading from secondaries is allowed, replica lag can still affect freshness.

### 9.2. Java: Configuring Read/Write Concern Per Collection

MongoDB Java Sync Driver example (imports omitted; `mongoClient` is managed in the application lifecycle):

```java
MongoCollection<Document> products = mongoClient
    .getDatabase("shop")
    .getCollection("products")
    .withReadConcern(ReadConcern.MAJORITY)
    .withWriteConcern(WriteConcern.MAJORITY)
    .withReadPreference(ReadPreference.primary());

products.updateOne(
    Filters.eq("_id", productId),
    Updates.set("name", newName)
);

Document current = products.find(
    Filters.eq("_id", productId)
).first();
```

This snippet illustrates how to set policies; **it does not prove that all concurrent reads across all clients are linearizable**. To achieve a guarantee, specific conditions of read/write concern, read preference, session, and topology must be satisfied. Setting `ReadPreference.primary()` generally eliminates one source of stale reads from secondaries, but it must not be treated as a sufficient guarantee across all failover and concurrency scenarios.

### 9.3. Causal Consistency with `ClientSession`

A causally consistent session can provide operation-ordering guarantees, including read-your-writes, **when appropriate concern levels and operation sequencing are used**. MongoDB requires coordinating majority read concern and majority write concern for certain causal guarantees; you must check the conditions for your version and session usage.

```java
ClientSessionOptions sessionOptions =
    ClientSessionOptions.builder()
        .causallyConsistent(true)
        .build();

try (ClientSession session =
        mongoClient.startSession(sessionOptions)) {
    products.updateOne(
        session,
        Filters.eq("_id", productId),
        Updates.set("name", newName)
    );

    Document afterWrite = products.find(
        session, Filters.eq("_id", productId)
    ).first();
}
```

Here `products` is configured with majority concerns as in the previous example. A session is intended for **one logical thread of work** and must not be used concurrently by multiple threads. Causal consistency does not automatically allow reading a multi-collection snapshot as in a transaction; that is a different requirement.

### 9.4. When to Consider `linearizable` or `snapshot`?

- The `linearizable` read concern applies to certain primary read operations with specific conditions and costs; to preserve the expected semantics, MongoDB requires pairing it with majority write concern and execution time limits (such as `maxTimeMS`) during partitions.
- `snapshot` serves reads of a dataset from a consistent snapshot per deployment capabilities, commonly used in transaction design; it answers a different question than “read the latest value of one key”.
- MongoDB multi-document transactions can guarantee atomicity within MongoDB, but they do not become a shared transaction with Redis, Cassandra, or Neo4j.

**Always read the exact MongoDB documentation for your version and topology** before choosing specialized concerns, because condition details and costs can vary.

## 10. Redis: Atomic Commands on Primary, Potentially Asynchronous Replication

Redis typically provides very fast key-based access, yet you must distinguish **atomicity of a single command** from **consistency across Redis replicas**.

### 10.1. Commands on a Single Redis Instance

Single commands such as `SET`, `GET`, and `INCR` are executed by Redis with per-command atomic semantics on the handling instance. For instance, two clients concurrently calling `INCR` on one key do not lose an increment as a racing `GET + SET` would.

```java
RedisCommands<String, String> redis = connection.sync();

redis.set("inventory:sku-7", "10");
Long remaining = redis.decr("inventory:sku-7");
// A DECR command has atomic semantics on the Redis instance handling it.
```

However, if the business rule requires “only decrement when stock is at least 1”, a standalone `DECR` does not by itself enforce a non-negative invariant. You may need a Lua script, an appropriate command, or a different data model to check and update atomically **within what Redis supports**.

### 10.2. Replication, Failover, and Stale Data

Common Redis replication is **asynchronous**: the primary can acknowledge a write before every replica receives the update. If the primary fails and a lagging replica is promoted, some writes already acknowledged by the primary may no longer exist on the new primary, depending on failure conditions and configuration.

The `WAIT` command can wait for a number of replicas to **acknowledge receipt** of preceding writes from the connection within a timeout; however, **it does not turn Redis into a strongly synchronous system or guarantee absolute durability**. Persistence settings such as RDB/AOF carry their own risks and trade-offs and must not be substituted with counting replication acknowledgments.

### 10.3. Cache Is a Different Consistency Tier

Even when MongoDB holds a write with an appropriate concern, a Redis read-by-key cache can still:

- Hold an old price until its TTL expires.
- Have not yet received the invalidation event after source commit.
- Be overwritten by a stale read request after a newer write request deleted the cache key.

For checkout pricing, cache should not be used as the final source if a strict price commitment is required. For recommendation lists, tolerating stale cache within a controlled window can be a reasonable choice.

### 10.4. Redis Cluster and Multiple Keys

Command/transaction atomicity must be evaluated within the supported **slot/instance scope**. Multiple keys spread across slots do not automatically participate in cross-cluster transactions. Choosing keys, hash tags, and access paths must account for this requirement, and one must never infer “Redis is fast, therefore multiple keys form a transaction”.

## 11. Cassandra: Tunable Consistency Is Configured Per Operation

Cassandra is a wide-column system that typically uses replication and allows choosing read/write acknowledgment levels. Thus, two operations on the same table can choose different **consistency levels**.

### 11.1. Levels to Recognize

| Consistency Level | General Meaning | Points to Note |
| --- | --- | --- |
| `ONE` | Responds based on one eligible replica | Lower latency in many situations, may read stale data |
| `LOCAL_QUORUM` | Quorum within the local datacenter | Requires proper DC/RF setup and understanding local scope |
| `QUORUM` | Quorum over the replica scope defined by the driver/system | Not the same as “always linearizable” |
| `ALL` | Requires all eligible replicas to acknowledge | Availability drops when any replica is unavailable |
| `SERIAL`, `LOCAL_SERIAL` | Separate levels for the consensus phase of conditional operations / LWT | Do not replace a normal write consistency level |

These levels apply per operation subject to topology, replication factor, routing, and CQL statement type. **`LOCAL_QUORUM` does not imply a replication factor of 3**; actual configurations may differ.

### 11.2. Java: Choosing Consistency on a Statement

Cassandra Java Driver 4.x example with an existing `CqlSession` and schema:

```java
SimpleStatement write = SimpleStatement.builder(
        "INSERT INTO product_status_by_id " +
        "(product_id, status) VALUES (?, ?)")
    .addPositionalValues(productId, "ACTIVE")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

session.execute(write);

SimpleStatement read = SimpleStatement.builder(
        "SELECT status FROM product_status_by_id " +
        "WHERE product_id = ?")
    .addPositionalValue(productId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

Row row = session.execute(read).one();
```

Using `LOCAL_QUORUM` in code merely illustrates configuration; you must choose according to business characteristics, replica count, datacenters, and desired availability. In practice, prepare reusable statements and pass consistency configurations through a controlled policy rather than changing them arbitrarily in every method.

### 11.3. Quorums Do Not Fix Every Conflict

Cassandra uses timestamp-based version resolution for standard mutations. Two competing writes with timestamps that do not align with the intended business order can trigger *last-write-wins* differently from “the last command the client sent wins”. Writing at quorum and reading at quorum **does not automatically protect** an invariant such as “only allow status transition when version is still 7”.

When compare-and-set on an eligible partition is required, consider a **Lightweight Transaction (LWT)** with an `IF` condition. For example:

```sql
UPDATE product_status_by_id
SET status = 'ARCHIVED', version = 8
WHERE product_id = 'P-101'
IF version = 7;
```

LWT uses a consensus mechanism with its own cost and separate consistency/serial consistency settings. The returned result contains an `[applied]` flag; the adapter must inspect this flag to distinguish success from an **unsatisfied condition**. It does not automatically provide atomic multi-partition transactions or span across MongoDB.

### 11.4. Repair, Tombstones, and Eventual Convergence

When a replica temporarily misses writes, you need to understand hints, repair/anti-entropy, and consistency under deployment capabilities. TTLs and DELETEs create **tombstones**; misconfigured GC/repair can cause issues such as deleted data reappearing in certain scenarios. Never treat eventual consistency as “leave it alone and the system will fix all divergence forever”.

For critical data, design backup/repair, timestamp policies, consistency levels, and specific monitoring according to the Cassandra version and topology in use.

## 12. Neo4j: ACID Transactions and Bookmarks for Causal Relationships

Neo4j excels at graph queries, yet you also need to distinguish guarantees **within a transaction** from **reads across cluster members**.

### 12.1. In-Database Transactions

Creating a relationship and updating properties can be placed inside the same Neo4j transaction. When the transaction commits successfully, changes within the transaction scope are applied under the database's ACID semantics.

Java Driver example:

```java
try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run(
            "MATCH (u:User {id: $userId}) " +
            "MATCH (p:Product {id: $productId}) " +
            "MERGE (u)-[:FOLLOWS]->(p)",
            Map.of(
                "userId", userId,
                "productId", productId
            )
        ).consume();
        return null;
    });
}
```

A `Session` is a short-lived context; `Driver` is shared. A managed transaction function can be retried by the driver on certain retryable errors; the callback should not perform side effects outside Neo4j.

### 12.2. Bookmarks Across Sessions

In a Neo4j cluster, a **bookmark** represents transactional dependency, letting a subsequent read session wait until the required updates have been applied before proceeding, under the driver's causal consistency mechanism.

Conceptual model:

```text
Write session:
  executeWrite(...) succeeds
  -> obtain bookmark b

Another read session:
  create session with bookmark b
  -> read data dependent on the prior transaction
```

In Java applications, you can use `SessionConfig` with bookmarks or a bookmark manager depending on the Neo4j Java Driver version. Bookmarks **do not automatically propagate across every request or device**; the application must pass or manage the appropriate context when cross-session read-your-writes is required.

Do not treat a bookmark as a cross-store transaction across MongoDB/Redis, nor infer that an arbitrary follower query without a bookmark will always see a just-completed write.

### 12.3. Graph Projections Are Usually Eventually Consistent with the Source

If MongoDB owns product data while Neo4j only builds a recommendation graph from events, Neo4j's ACID transactions only guarantee **the projection write inside Neo4j**. They do not make Neo4j receive events faster or guarantee that the graph immediately reflects MongoDB updates.

## 13. Putting the Systems on One Decision Table

| System | Typical Guarantee Scope | Configuration/Mechanisms to Read | Confusion to Avoid |
| --- | --- | --- | --- |
| **MongoDB** | Atomic per document; multi-document transactions in supported environments; read/write concerns | Read concern, write concern, read preference, sessions, and transactions | `majority` means “every read sees the latest” |
| **Redis** | Commands on the handling instance have atomic semantics; replicas are typically updated asynchronously | Replica topology, persistence, `WAIT`, slots, TTL, failover | Successful `SET` means every replica is durable |
| **Cassandra** | Per-operation consistency level, repair/convergence; LWT for conditionals | RF/DC, `ONE`/`QUORUM`, `SERIAL`, timestamps, repair | `R + W > N` automatically guarantees multi-key serializability |
| **Neo4j** | ACID transactions within the database; bookmarks support causal ordering across sessions | Transactions, routing, bookmarks, leader/follower, driver retries | A Neo4j transaction also commits MongoDB |
| **Projection/cache** | Typically converges asynchronously relative to the source | Outbox, broker, event versions, consumer lag, replay | “Strong source” means every cache/view is also strong |

Products change across versions and configurations, so this table is a **technical question framework**, not a substitute for vendor documentation or testing on your deployment topology.

## 14. When Multiple Stores Are Needed: Consistency Is an End-to-End Contract

An application might use MongoDB as authoritative product data, Redis for caching, Cassandra to store view events, and Neo4j to build recommendation relationships.

```mermaid
flowchart LR
    API["Java API"] --> M[("MongoDB\nsource of truth")]
    API --> R[("Redis\ncache")]
    API --> C[("Cassandra\nview events")]
    API --> G[("Neo4j\ngraph projection")]

    M --> O["Transactional outbox"]
    O --> B["Broker"]
    B --> IR["Cache invalidation"]
    B --> IG["Graph projection"]
    IR --> R
    IG --> G
```

Suppose MongoDB confirms a product rename succeeded. Redis may not have received the invalidation yet; Neo4j may not have consumed the event; the Cassandra event stream may be backlogged. **There is no automatic distributed transaction** merely because all adapters are invoked in one Java method.

### 14.1. Transactional Outbox and Its Limits

When updating a product, write the **source document and an outbox event** inside the same MongoDB transaction (if the topology supports it). A publisher then emits the event. This helps avoid the case where the source commits without a **record of intent to publish the event**.

It still does not by default guarantee exactly-once delivery from source to every target:

- The publisher may emit the event and crash before marking it published, causing duplicate delivery.
- A consumer may disconnect after committing the projection but before ACKing the broker.
- Events may arrive late or out of order if there are multiple partitions, retries, and competing sources.
- A projection can lag minutes behind the source if a consumer or broker fails.

### 14.2. Versions and Idempotent Consumers

Example emitted event:

```json
{
  "eventId": "evt-701",
  "aggregateId": "P-101",
  "aggregateVersion": 12,
  "eventType": "ProductRenamed",
  "name": "Navy Shirt"
}
```

The consumer must handle cases like:

```text
Receives version 13: name = "Black Shirt"
Later receives version 12: name = "Navy Shirt"
```

For projections storing **full state**, apply an event only when `event.version > stored.version`, performing both the check and the update inside an appropriate atomic step or transaction. Checking the condition in application code and writing in a separate command is vulnerable to races.

For **delta** events (“add revenue once”), skipping older versions is not as simple as state snapshots: you need event IDs, ordering, a log of applied events, or specially designed aggregation. Do not apply the exact same algorithm to every projection.

### 14.3. Display Reads Differ from Decision Reads

- Recommendation pages can use the Neo4j projection with its published latency.
- Product pages can use Redis cache while tolerating stale reads per TTL/invalidation.
- Final checkout price, order status, and critical access permissions must be verified against the **owning source** under the corresponding transaction/consistency contract.
- Operational dashboards can tolerate Cassandra or lagged asynchronous views if freshness metrics are present.

A good architecture **defines different consistency levels for different business operations**, instead of requiring every read/write path to have the same level.

## 15. Designing Java Application Contracts Around Consistency Requirements

### 15.1. Name Ports to Express Semantics

Do not force every caller to use a single generic `getById` interface if read paths have different boundaries.

```java
public interface AuthoritativeProductReader {
    // Follows the authoritative source read contract, with version and
    // concern specified for critical use cases.
    Optional<VersionedProduct> findCurrent(String productId);
}

public interface CachedProductReader {
    // Best-effort: may be stale per TTL and invalidation policy.
    Optional<VersionedProduct> findForBrowse(String productId);
}

public interface RecommendationReader {
    // Asynchronous projection; results may lag behind the source.
    List<String> relatedProductIds(String productId, int limit);
}

public record VersionedProduct(
    String id, String name, long priceVnd, long version
) {}
```

These are **application-defined ports**, not driver APIs. They help services choose the read path matching business behavior. If reading at least version 12 is required, you can extend the contract with `minVersion` and specify that it must **wait within a deadline, fall back, or report a not-ready state** when the read source has not reached that version.

### 15.2. Use Optimistic Locking for Sensitive Writes

One way to prevent lost updates when editing a product:

```java
UpdateResult result = products.updateOne(
    Filters.and(
        Filters.eq("_id", productId),
        Filters.eq("version", expectedVersion)
    ),
    Updates.combine(
        Updates.set("name", newName),
        Updates.inc("version", 1L)
    )
);

if (result.getMatchedCount() == 0L) {
    // Must distinguish NOT_FOUND from VERSION_CONFLICT
    // using read/reconciliation rules suited to the use case.
}
```

The `version == expectedVersion` condition is evaluated **within the same update operation** rather than reading and then writing unconditionally. Another operation modifying the version will not match the old version once this operation applies.

If the client times out, do not conclude the write failed: the server may already have executed the command. For operations requiring safe retries, use a `requestId` or an idempotency mechanism that stores business outcomes, while distinguishing unexecuted errors from **indeterminate outcomes**.

### 15.3. Useful Metadata for Results

For APIs needing freshness transparency, metadata can be returned (not necessarily for every API):

```json
{
  "id": "P-101",
  "name": "Navy Shirt",
  "version": 12,
  "source": "canonical",
  "observedAt": "2026-11-29T09:30:00Z"
}
```

`observedAt` is the timestamp when **the application observed it**, not proof of linearizability. A version is useful when issued by a single **authoritative source** with a clear update order; wall-clock timestamps across multiple nodes should not be used as absolute ordering evidence without an appropriate mechanism.

## 16. Timeouts, Network Failures, and Indeterminate Write States

A dangerous scenario:

```text
Client sends write x=2
Server commits x=2
Response is lost due to network failure
Client sees a timeout
```

On the client side, **a timeout does not prove the server has not written**. This holds true across many databases and message brokers. Returning “not updated” and automatically resending a counter increment can increment twice.

| Observed State | What Can Be Concluded | What Must Not Be Concluded |
| --- | --- | --- |
| Validation fails before sending | Operation was not sent | Server wrote the data |
| Server returns success acknowledgment | Published acknowledgment level was met | Every replica/cache is updated or data can never be lost |
| Server returns conflict / CAS not applied | Operation condition was not met per API semantics | Source data was not modified by anyone else |
| Client times out after sending | Outcome may be unknown | Definitely not committed |
| Replica query returns old version | Replica/path is stale per observed data | Source rolled back, without evidence |
| Projection consumer temporarily fails | Projection may lag behind source | Source transaction did not commit |

### 16.1. Retries Must Be Paired with Idempotency

- **Setting a fixed value** may be easier to retry than incrementing a counter, though version and concurrent writes still matter.
- **Placing an order or charging payment** must have a request ID and a durable confirmation source for a business intent.
- **Cassandra LWT** and conditional MongoDB operations can help distinguish key-level contention, yet timeouts and conflicts still need proper handling.
- **Neo4j transaction callbacks** may be retried by the driver; do not send emails or invoke external payments inside non-idempotent callbacks.
- **Redis `INCR`** retried after a timeout can increment twice; a dedicated mechanism is needed if the business requires exactly-once effects.

Limit retry counts, use exponential backoff with jitter, and set an end-to-end deadline. Distinguish retries at the driver, adapter, application service, and gateway layers to avoid unintended load amplification.

## 17. Measuring and Verifying Guarantees on Real Systems

Consistency should not be proven solely by a single “write then read” test on a laptop. Tests need **multiple clients/connections**, multiple nodes/replicas if running distributed, and failure scenarios.

### 17.1. Meaningful Test Matrix

| Scenario | Observations to Record | Question to Answer |
| --- | --- | --- |
| ACKed write then read from another client | ACK timestamp, read start timestamp, returned version | Is the promised real-time guarantee met? |
| Reading from secondary/follower | Version and replica lag | How much staleness is permitted? |
| Writing over a flaky network | Request ID, server outcome, client timeout | Are there UNKNOWN outcomes or duplicate writes? |
| Two clients updating the same version | One or both updates match, final version | Are there lost updates? |
| Stopping outbox consumer for 10 minutes | Backlog, oldest event age, projection version | How does the projection recover and catch up? |
| Event v13 arrives before v12 | Final projection version | Does it roll back? |
| Leader/primary change | Do ACKed writes remain, are reads stale? | What do the concern level and failover guarantee? |
| Different Cassandra read/write CLs | Number of responding replicas, errors/latency | Is the read path using the designed level? |
| Redis failover before replica catches up | Value after failover | Is there a risk of losing ACKed writes? |
| Neo4j read in a new session with bookmark | Observed results | Is the causal relationship preserved? |

For consistency tests, separate **the guarantee level proven from operation history logs** from what was merely observed in a single run. One passing test run cannot prove all future execution histories are safe.

### 17.2. Observing Consistency Lag

Useful metrics to track:

- **Replication lag** per node/replica, when provided by the system.
- **Projection lag** by version difference or age of unapplied events.
- **Outbox backlog** and age of the oldest outbox record.
- **Cache stale rate** via sampling against source versions.
- **Conflict/CAS rejection rate** for conditional updates.
- **Unknown-write rate**: timeouts that likely reached the server with unverified outcomes.
- **P95/P99 latency** of read/write paths per concern level.

Example SLO:

> “99% of product name updates from the source appear in the graph projection within 5 seconds when the broker and consumer are operating normally.”

An SLO should specify **conditions**, **measurement start/end points**, and **behavior when missed**. Do not turn a percentile latency target into a hard promise for all partition scenarios.

## 18. Case Study Exercise: Designing Consistency for an E-Commerce Platform

A Java platform has four components:

- MongoDB: source for products, order status, and checkout pricing.
- Redis: product page cache and login sessions.
- Cassandra: product view history by device/day.
- Neo4j: similar-product relationships for recommendations.

### Scenario A: Price Update Right Before Checkout

A seller changes the price from 100,000 to 120,000 VND; MongoDB reports a successful write, while Redis still holds 100,000. A customer opens the page, still sees 100,000, and clicks checkout.

**Question:** Can the display page and checkout confirmation step share the same read path? If not, where does the consistency boundary lie?

**Answer guidance:** The browsing page can use cache under a display policy and warn about price changes. During checkout confirmation, the service must verify the price and order conditions from the authoritative source using an appropriate transaction/version mechanism; if the price changed, require reconfirmation rather than charging based on stale cache. Cache invalidation reduces display lag but does not replace this confirmation step.

### Scenario B: Cassandra `LOCAL_QUORUM`

A table has replication factor 3 in the local DC. The application chooses `LOCAL_QUORUM` writes and `LOCAL_QUORUM` reads.

**Question:** What does the quorum formula help with? Can we declare every read/write history linearizable?

**Answer guidance:** In the simple model, two quorums of size 2 across three replicas overlap on at least one replica. However, concurrency, timestamp reconciliation, timeouts, topology, repair, and operation types remain; we cannot conclude all histories are linearizable. Conditional update invariants require LWT or dedicated design.

### Scenario C: Neo4j Returning Stale State

A user follows a product and receives a success confirmation in Neo4j. An immediate read request is routed through a different session.

**Question:** How do we maintain read-your-writes across the two sessions?

**Answer guidance:** Obtain the bookmark from the successful transaction and pass it to the read session or use a bookmark manager compatible with the driver; configure routing/transactions properly and do not assume all followers update synchronously.

### Scenario D: Redis Failover

The Redis primary acknowledges a `SET` and fails before a replica receives the write. The system fails over to a replica holding older data.

**Question:** What does this event contradict in the assumption “successful SET = durable data across all replicas”?

**Answer guidance:** Redis replication can be asynchronous; a primary ACK for a command does not prove every replica holds the data. Evaluate persistence/replication, availability requirements, and the authoritative data source. If Redis is purely a cache, the system can rebuild it; if it is an important source, the design must explicitly account for write-loss risk.

### Scenario E: Out-of-Order Events

The Neo4j consumer receives `ProductRenamed(version=15)` followed by `ProductRenamed(version=14)`.

**Question:** Is simply running `SET name` each time safe? Design an event acceptance rule.

**Answer guidance:** No. For events carrying full state, the consumer must compare versions and perform an atomic update only if the incoming version is newer. For delta events, proper ordering/idempotency rules are required. Store `eventId` and measure projection lag to reconcile missing or duplicate events.

## 19. Questions to Ask When Reading NoSQL Documentation

Before choosing a driver's consistency option, you can use this checklist:

1. **What is the exact name of the guarantee?** Linearizability, serializability, causal consistency, read-your-writes, eventual, or merely “read from leader”?
2. **What scope is protected?** Key/document/partition/transaction/database/cluster, or an entire multi-store workflow?
3. **What are the prerequisites?** Replica count, concerns, quorum level, sessions, bookmarks, topology, and routing?
4. **What is actually acknowledged?** Request received, applied, replicated, or persisted durably; is rollback/failover possible?
5. **When can stale versions appear?** Secondary lag, cache TTL, projection backlog, failover, or reading concurrently between operations?
6. **What is the cost?** Latency, throughput, availability under failures, retry overhead, transaction cost, and operations?
7. **What happens when the outcome is unknown?** Idempotency keys, optimistic locking, reconciliation, retries, and replay capability?
8. **How is it verified?** Multi-client tests, network/replica fault injection, version/operation ID logs, staleness metrics, and benchmarks?

## 20. Key Takeaways

- **Linearizability** preserves real-time operation order within a guaranteed scope; **serializability** concerns transaction outcomes equivalent to serial execution. The two concepts are not interchangeable.
- **Eventual consistency** permits reading stale versions during synchronization and speaks to convergence if updates stop under the model's conditions; it does not imply a default time bound.
- **Read-your-writes, monotonic reads, and causal consistency** provide useful session/causal guarantees, though they may require properly propagated sessions, bookmarks, or tokens.
- **MongoDB** provides read concerns, write concerns, read preferences, sessions, and transactions; `majority` does not automatically mean “every read sees the latest”.
- **Redis** has atomic commands within an instance's scope, yet replication is typically asynchronous; caches and failovers can surface stale data.
- **Cassandra** lets you choose consistency levels per operation; quorum is an important mechanism, though it does not automatically guarantee linearizability for all keys or multi-partition transactions. LWT is needed for appropriate conditional contention.
- **Neo4j** provides ACID transactions within the database and bookmarks to maintain causal relationships across sessions; projections from other stores can still lag behind.
- **There is no automatic shared transaction across MongoDB, Redis, Cassandra, and Neo4j.** With multiple stores, you must define the source of truth, outbox, idempotent consumers, versions, replay, and freshness SLOs.
- **A timeout does not prove a write was not applied.** Use operation IDs, idempotency, and evidence-based reconciliation before retrying.
