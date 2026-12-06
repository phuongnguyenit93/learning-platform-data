# Data Replication, Synchronization Lag, and Stale Read Risk

When a Java application sends a write command to a distributed database and receives a successful response, that **does not automatically mean every replica is up to date**. An immediate subsequent read may hit another node that has not yet received or applied the new record, returning an older state. This phenomenon is called a **stale read**. It can occur in systems using asynchronous replicas, reading from replicas, event-driven read models, or consistency levels misaligned with business requirements.

This lesson belongs to the **Distributed Consistency** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Within the context of Java applications accessing NoSQL stores, we explain how replication works, where synchronization lag comes from, why certain reads observe stale data, and how to choose appropriate read/write policies. Examples are compared across four models: **MongoDB** (document), **Redis** (key–value), **Cassandra** (wide-column), and **Neo4j** (graph), along with related indexing, transaction, scaling, and error-handling concerns.

## 1. Distinguishing Data Partitioning from Data Replication

**Partitioning (sharding)** splits a dataset into parts to distribute storage and processing. **Replication** keeps multiple copies of a piece of data in different locations to improve fault tolerance, serve reads, or meet availability policies. Both techniques can coexist while solving two distinct problems.

```mermaid
flowchart LR
    App[Java Application] --> Route[Router / driver]
    Route --> P1[Partition A]
    Route --> P2[Partition B]
    P1 --> A1[Replica A1]
    P1 --> A2[Replica A2]
    P1 --> A3[Replica A3]
    P2 --> B1[Replica B1]
    P2 --> B2[Replica B2]
    P2 --> B3[Replica B3]
```

The diagram shows a partition having three replicas; exact physical placement and routing depend on the technology. For instance, a sharded MongoDB collection can have multiple shards, each being a replica set; Cassandra routes partitions by token and places replicas across nodes; Redis Cluster distributes hash slots and can replicate as primary/replica; Neo4j uses cluster members and transaction synchronization mechanisms, rather than applying Cassandra's shard-key model uniformly to every case.

Replication is essential for fault tolerance, yet it raises the question: **when is a replica fresh enough to answer a query?** Having multiple available replicas does not guarantee every copy holds the same version at a given instant.

## 2. An Acknowledged Write and a Read Seeing the New Value Are Two Separate Milestones

Suppose user `u42`'s lesson progress is currently `IN_PROGRESS`, version `7`. Java updates it to `COMPLETED`, version `8`. An asynchronous replication system can behave as follows:

```mermaid
sequenceDiagram
    participant J as Java API
    participant P as Write-accepting node
    participant R as Read replica
    J->>P: Write state=COMPLETED, version=8
    P-->>J: Acknowledge per write policy
    Note over P,R: Replica is lagging, still holds version=7
    J->>R: Read progress right after write
    R-->>J: IN_PROGRESS, version=7
    P-->>R: Propagate update version=8
    R->>R: Apply new record
    J->>R: Next read
    R-->>J: COMPLETED, version=8
```

The arrows and ordering here are an **illustrative scenario**, not a literal description of every product's replication protocol. What matters is:

- **The write was acknowledged** under a specific policy. You must know how many nodes/replicas that policy requires to respond or what durability milestone it reaches.
- **Replica lag** is the gap between the state at the update source and the state applied at a replica; it can be expressed in time or log/offset position.
- **Stale reads occur** when a query reads a record from a replica that has not caught up or a read model that has not finished synchronizing.
- **Connection recovery** does not mean the replica has caught up. A node may answer `PING` while still lagging behind in applying data.

If the API returns “Lesson completed” and then displays `IN_PROGRESS`, the user might retry and emit duplicate events. If the domain involves balances or authorization, consequences can be more severe. Hence, you must design a **minimum freshness level** per flow rather than only checking whether the datastore is “up”.

## 3. Where Does Synchronization Lag Come From?

Multiple sources of lag can accumulate:

| Source of Lag | What Happens | Observed Example |
| --- | --- | --- |
| Network between nodes | Packets delayed, dropped and retransmitted, or network partitioned | Replica in a distant geographic region receives writes late |
| Replication queue/log | Write node accepts updates faster than replicas can keep up | Replica offset falls far behind |
| I/O, CPU, memory | Replica lacks resources to apply logs or flush to disk | Lag spikes under heavy load |
| Pauses or failover | Node stops, restarts, switches roles, then catches up on history | Catch-up phase after an incident |
| Conflict/reconciliation | Replicas hold differing states requiring reconciliation rules | Cassandra applies appropriate value/timestamp rules |
| Asynchronous read models | Events are written to the canonical source but consumers have not processed them yet | Redis cache, graph projection, or reports lag behind |

Not every “lag” measured is database **replication lag**. If MongoDB has already replicated sufficiently while the worker updating Redis is stuck, the issue is **application synchronization lag**, not MongoDB replica set lag. Distinguish the two to configure metrics and remediation accurately.

### 3.1. Freshness, Durability, and Availability Are Not One Quantity

Three goals must be evaluated separately:

- **Freshness:** which updates does a read reflect, and how far behind the source is it?
- **Durability:** how well is a written record protected against process crashes, node failures, and failover?
- **Availability:** can the system continue accepting and serving read/write requests as required?

A fast-returning command does not prove the data was durably replicated; the freshest read is not automatically protected against every form of data loss. Conversely, requiring acknowledgments from more replicas can improve durability or data visibility as supported, yet it often increases latency and the chance of rejecting operations when the cluster lacks nodes.

## 4. Read Guarantees an Application Might Require

“Strong consistency” and “eventual consistency” are overly broad descriptions unless conditions are specified. Start from product behavior instead.

| Guarantee / Expectation | Practical Meaning | Scenarios to Consider |
| --- | --- | --- |
| **Read-your-writes** | A flow/session reading after its own write does not revert to the pre-write value | After completing a lesson, the UI shows `COMPLETED` |
| **Monotonic reads** | A flow/session that observed a newer version is not returned an older version on a later read | Refreshing a page does not make status jump backward |
| **Causal consistency** | Causally related operations are observed in an appropriate order | Reading a post after seeing a notification that the post was created |
| **Eventual consistency** | When no new updates occur and recovery conditions hold, replicas can eventually converge | Leaderboards, view counts, recommendation data |
| **Linearizable read/write** | Operations appear to take effect at a single point between start and finish; real-time ordered reads see prior completed writes | Certain strict state-checking decisions |
| **Bounded staleness** | Data is allowed to lag by at most a defined bound | Dashboards tolerating at most 5 seconds of lag |

**Note:** This table describes **design requirements**, not a claim that all database engines ship these levels out of the box or configure them with a single flag. “Tolerating data up to 5 seconds old” becomes a guarantee only if the application has a way to measure/enforce the bound—such as checking watermarks/versions and rejecting overly stale data. A 5-second cache TTL by itself does not guarantee replicas are at most 5 seconds behind.

### 4.1. Three Questions Before Every Read

1. **Where to read from?** Primary, secondary, a subset of replicas, cache, or an event-updated read model?
2. **Up to what marker?** The user's session, a version/offset/bookmark, or simply any available replica?
3. **What to do if the read is too stale?** Bounded wait, re-read the canonical source, return a syncing status, or return an error?

For a learning platform, a study-buddy recommendation page can tolerate lag, whereas after saving exam results or granting access permissions, confirmation reads typically need to observe the exact change just written.

## 5. MongoDB: Replica Sets, Read Preferences, and Read/Write Concerns

MongoDB typically uses a **replica set** with a primary receiving writes and secondaries replicating via the oplog. Secondaries may lag behind the primary for some time. Where a query is sent and which guarantee it requires must be decided separately.

### 5.1. `readPreference` Chooses Where to Read, Not the Consistency Level

| Setting / Option | Behavior to Understand |
| --- | --- |
| `primary` (default for many standard paths) | Targets the primary; generally avoids stale reads from a lagging secondary, yet does not by itself create linearizable guarantees in all cases |
| `secondary` | Reads only from secondaries; may return data lagging behind the primary |
| `secondaryPreferred` | Prefers secondaries, may fall back to primary depending on availability; results may vary across reads |
| `nearest` | Selects a member based on driver latency criteria; “nearest” does not mean “freshest data” |

A secondary can easily return a very fast response containing stale values. Selecting nodes by network latency must therefore be paired with the API's freshness requirements.

### 5.2. `writeConcern` and `readConcern` Answer Different Questions

- **Write concern** describes the write acknowledgment level requested by the client. With `w: "majority"`, writes are acknowledged by a majority of eligible voting members per replica set rules and configuration. This reduces the risk of an acknowledged write rolling back during primary failover compared to weaker levels, though it should not be interpreted as recovery protection against every kind of failure.
- **Read concern `local`** may return data applied locally on the reading node, even if it has not reached majority commitment.
- **Read concern `majority`** aims to return majority-acknowledged data under MongoDB's guarantees; **it does not always mean the latest update** if reading a secondary or if operations occurred after the chosen snapshot point.
- **Read concern `linearizable`** has specific primary-read use cases when real-time observation is needed, subject to MongoDB's support conditions and constraints; always set timeouts because operations can block when a majority of nodes is lost.

**Common misconception:** “Setting `readConcern: majority` ensures the UI immediately sees my write on every secondary.” A majority policy does not automatically guarantee cross-session read-your-writes without proper causal linkage.

### 5.3. Using Causal Sessions for Write-Then-Read Sequences

In MongoDB, a **causally consistent session** can support read-your-writes when the application runs operations sequentially within the same session under compatible read/write conditions. One way to structure this with the **MongoDB Java Sync Driver**:

```java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

// mongoClient is a long-lived client configured for the replica set.
MongoCollection<Document> progress = mongoClient
    .getDatabase("learning")
    .getCollection("progress")
    .withWriteConcern(WriteConcern.MAJORITY)
    .withReadConcern(ReadConcern.MAJORITY)
    .withReadPreference(ReadPreference.secondaryPreferred());

ClientSessionOptions options = ClientSessionOptions.builder()
    .causallyConsistent(true)
    .build();

try (ClientSession session = mongoClient.startSession(options)) {
    progress.updateOne(
        session,
        Filters.eq("_id", "u42:lesson17"),
        Updates.set("state", "COMPLETED")
    );

    // After a majority-acknowledged write, a read with the same session
    // and majority read concern can wait for the replica to reach the causal point.
    Document visible = progress
        .find(session, Filters.eq("_id", "u42:lesson17"))
        .first();
}
```

**Limits of the example:** Ensure the write actually succeeded and met the chosen write concern; bound timeouts in case the secondary does not catch up; never share one `ClientSession` concurrently across threads. The driver/session provides causal mechanics for sequential operations—it does not mean all secondaries across the cluster instantly hold identical data. If an update may be resent after a timeout, idempotency or version conditions remain necessary for business correctness.

Across two independent HTTP requests that may hit different instances, you must explicitly pass or attach a **version/read-session marker** in the contract, or read from a path satisfying the guarantee; do not assume the second request automatically reuses the first request's `ClientSession`.

### 5.4. When Failover Happens

A write acknowledged at a weak level risks not being sufficiently replicated before the old primary fails. When a new primary is elected, certain changes from the old branch may be rolled back per MongoDB's mechanism. This is a **durability and write-ordering** issue, distinct from temporary stale reads on secondaries.

After failover, do not merely check that connections are back up. Check:

- Did the write receive the expected acknowledgment level?
- Might a timed-out request have actually succeeded?
- Does the read-after-write chain preserve causal markers or target an appropriate source?
- If using change streams, did the consumer resume from a valid resume token and catch up?

Multi-document transactions are also affected by write/read concerns and topology; do not treat transactions as an automatic fix for replication lag.

## 6. Redis: Primary, Replicas, and Limits of Asynchronous Synchronization

Redis typically serves key-based operations, yet **replication from primary to replicas is usually asynchronous**. A client receiving `OK` from the primary after `SET` does not mean every replica has applied the new value.

Example with two different endpoints in a primary-replica deployment:

```text
T0: primary  GET progress:u42:l17 -> "IN_PROGRESS"
T1: client   SET progress:u42:l17 "COMPLETED" -> OK
T2: replica  GET progress:u42:l17 -> "IN_PROGRESS"  (not caught up)
T3: replica  GET progress:u42:l17 -> "COMPLETED"    (synchronized)
```

This occurs **when client configuration permits reading from replicas**. Many Redis setups read from the primary by default, so not every Redis `GET` suffers from replica lag. Nevertheless, application caches or other read models can still be stale due to TTLs, update mechanisms, or lagging consumers.

### 6.1. `WAIT` Reports How Many Replicas Acknowledged, Not Absolute Synchronous Transactions

A client can send:

```redis
SET progress:u42:l17 "COMPLETED"
WAIT 1 1000
```

`WAIT 1 1000` waits up to roughly 1,000 ms for at least one replica to acknowledge receiving prior writes **on the same client connection**; the result is the count of replicas that acknowledged within the timeout. Always check the returned count, because timing out does not necessarily cause `WAIT` to throw an error.

What `WAIT` **does not guarantee**:

- It does not automatically guarantee the write was durably fsynced to disk on all nodes.
- It does not turn replication into a strongly consistent model or eliminate all write-loss windows during failover.
- It does not guarantee an application reading an arbitrary other replica will always immediately see the new value.
- It does not replace idempotency and ordering controls when multiple clients write the same key.

Persistence options and disk-sync guarantees depend on deployment and version. If using Redis as a canonical data store for high-durability workflows, thoroughly design and test recovery mechanisms; a single `WAIT` command is not enough.

### 6.2. Redis Cluster, Cache, and Read Models

In Redis Cluster, keys map to hash slots; the slot's primary handles writes, while replicas support failover and certain read paths when configured/supported by the client. Drivers such as Lettuce have topology refresh mechanisms and can select read sources per configuration. When reading replicas, weigh potential lag and role changes after failover.

When Redis is purely a **cache** for canonical data in MongoDB or Cassandra, there are at least two distinct lags: (1) synchronization among Redis nodes, if reading replicas; (2) lag between **the canonical source and the cache**. You can reduce divergence using post-write invalidation, versioned updates, TTLs, and event consumers, yet those mechanisms also have failure modes that must be handled.

```text
MongoDB (canonical source): version 12
       |
       | version=12 event not yet processed by worker
       v
Redis cache:                version 11
       |
       v
GET dashboard returns stale state even though Redis PING succeeds
```

Do not rely on Redis cache as the basis for financial decisions, authorization, or completion verification if the business contract demands fresh state and no corresponding freshness mechanism is in place.

## 7. Cassandra: Replicas, Read/Write Consistency Levels, and Value Versioning

Cassandra distributes each partition across multiple replicas according to its **replication factor (RF)**. There is no single mandatory write primary for standard operations; a coordinator forwards requests to eligible replicas. The client chooses a **consistency level (CL)** per operation, determining how many replicas must respond per topology.

### 7.1. Example with RF = 3, Different Read and Write Requirements

Suppose RF = 3 in one datacenter. A write can be sent to replicas `R1`, `R2`, and `R3`:

```text
R1: new version applied
R2: new version applied
R3: still at old version (received update late)

Write LOCAL_QUORUM: coordinator requires successful responses from a majority of replicas
in the relevant datacenter, i.e., 2/3 if effective RF in that DC is 3.

Read LOCAL_ONE: reads from one eligible replica;
if it happens to read R3 before convergence, it can observe stale data.

Read LOCAL_QUORUM: requires responses from 2/3 replicas;
provides a basis to compare and reconcile versions per Cassandra's mechanism.
```

Visual summary table:

| Illustrative CL Pair (Single DC, RF=3) | Replicas Required per CL | Key Takeaway |
| --- | --- | --- |
| Write `LOCAL_ONE`, read `LOCAL_ONE` | 1 write / 1 read | May contact disjoint replicas and observe stale data |
| Write `LOCAL_QUORUM`, read `LOCAL_ONE` | 2 write / 1 read | Reading a lagging replica can still observe stale data |
| Write `LOCAL_QUORUM`, read `LOCAL_QUORUM` | 2 write / 2 read | Replica sets overlap under suitable conditions; improves visibility of written data |
| Write `ALL`, read `LOCAL_ONE` | All required replicas / 1 read | Demands many replicas to answer writes, reducing availability if nodes are down |

The intuitive rule `R + W > RF` explains **quorum overlap** within a replica group. However, **it must not be used to claim every Cassandra query is linearizable**: there are still concurrent writes, timestamp reconciliation, topology/datacenters, incomplete failures, deletes/tombstones, and repair mechanisms. For consensus or uniqueness conditions, Cassandra provides **lightweight transactions (LWT)** with `IF NOT EXISTS` / `IF column = ...` and serial consistency; that is a separate mechanism, not an automatic consequence of choosing `QUORUM` for regular writes.

### 7.2. Reading with Java Driver 4.x

Suppose table `progress_by_user` has partition key `(tenant_id, user_id)` and clustering key `lesson_id`:

```sql
CREATE TABLE progress_by_user (
    tenant_id text,
    user_id text,
    lesson_id text,
    state text,
    version bigint,
    PRIMARY KEY ((tenant_id, user_id), lesson_id)
);
```

A full-key read with the required consistency level:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement query = cqlSession.prepare("""
    SELECT state, version
    FROM progress_by_user
    WHERE tenant_id = ?
      AND user_id = ?
      AND lesson_id = ?
    """);

BoundStatement statement = query.bind("t1", "u42", "lesson17")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

Row row = cqlSession.execute(statement).one();
// null if no row exists; never treat a timeout as "no row".
```

`LOCAL_QUORUM` derives its meaning from replication configuration in the local datacenter and replica availability. Choosing a read CL must coordinate with the write level, acceptable latency, and business needs; avoid automatically downgrading to `LOCAL_ONE` when `LOCAL_QUORUM` fails if doing so breaks freshness requirements.

### 7.3. Convergence, Repair, and Tombstones

Cassandra provides mechanisms to maintain and converge replicas such as **hinted handoff, read repair, and anti-entropy repair**, yet they are not a clock guaranteeing all replicas converge in a fixed number of seconds. The system also requires running repairs appropriate to the topology and workload characteristics.

Deletions create **tombstones**; a replica absent for too long or improper maintenance can cause issues when some replicas never observed the delete. For critical data, review TTL design, tombstone retention periods, backup/repair, and recovery conditions rather than simply setting a CL and assuming everything is handled.

## 8. Neo4j: Transaction Replication, Routing, and Causal Bookmarks

Neo4j uses nodes/relationships and transactions. In clustered deployments, members may need to **apply committed transactions** to catch up; read paths routed to lagging members may need to wait or return results per configured guarantees. Graph data freshness is separate from the cost of locating nodes via indexes or traversing relationships.

For example, learner `u42` just created the relationship `(:User)-[:COMPLETED]->(:Lesson)`. A recommendation or statistics query on another member may be affected by synchronization order. When subsequent reads must observe confirmed changes, **bookmarks** let clients pass causal progress markers across transactions/sessions as supported by the Neo4j Driver.

### 8.1. Using the Same Session for a Write-Then-Read Sequence

Example with Neo4j Java Driver, assuming `neo4jDriver` is created and configured with routing to the appropriate cluster:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

try (Session session = neo4jDriver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWrite(tx -> {
        tx.run("""
            MATCH (u:User {id: $userId}), (l:Lesson {id: $lessonId})
            MERGE (u)-[:COMPLETED]->(l)
            """, Map.of("userId", "u42", "lessonId", "lesson17")
        ).consume();
        return null;
    });

    boolean completed = session.executeRead(tx -> tx.run("""
        MATCH (u:User {id: $userId})-[:COMPLETED]->(l:Lesson {id: $lessonId})
        RETURN count(l) > 0 AS completed
        """, Map.of("userId", "u42", "lessonId", "lesson17")
    ).single().get("completed").asBoolean());
}
```

Driver managed transactions have built-in retries for specific error types; callbacks should not send emails, make external HTTP calls, or publish non-idempotent messages. When crossing to **another session or another service**, use bookmarks/causal chaining per the driver API and architecture if subsequent reads must see the change. Using the same session does not make all replicas instantaneously synchronous; causal mechanisms may wait for the reading member to apply transactions up to the required marker and can time out if the cluster has not caught up.

For recommendation APIs that do not require immediate state, a lagging graph read model may be acceptable. However, never use a lagging graph projection as the source of truth for granting/revoking permissions when the contract demands immediate effect.

## 9. Choosing Read Paths by Business Objective

An important recommendation is to **classify APIs by data requirements** rather than applying one uniform consistency level across the entire system.

| Use Case | Required Freshness | Design to Consider |
| --- | --- | --- |
| Confirming a lesson completion or password change | Must observe the change of the just-acknowledged operation | Read-your-writes via canonical source, causal session/bookmark, or appropriate guaranteed read path |
| Checking whether access permission still holds | Requires strict policy; avoid trusting stale grant data | Read authoritative store at required consistency level; do not depend on stale cache |
| View counts, social leaderboards | Can tolerate measurable lag | Replica/read model/cache with version or update timestamp |
| Social relationship recommendation pages | Often tolerates short lag if product-approved | Neo4j/read model, bounded lag target, and lag monitoring |
| Per-user activity log | Depends on whether the API must show newly emitted events immediately | Cassandra with appropriate partition and CL, or confirmed status from canonical source |
| Processing payments or deducting balances | Must never decide from overly stale figures | Mechanisms protecting business correctness: conditional writes/transactions and canonical data |

The same record can serve two read paths: a **high-guarantee confirmation path** and a **fast display path**. However, if the two paths differ in freshness, the API must make that explicit in its contract and UI. Do not silently switch reads from primary to replica just because a node failed without assessing correctness impact.

### 9.1. Designing Java Ports with Clear Semantics

An interface like `UserProgress findById(String id)` reveals nothing about data freshness. You can separate genuinely distinct contracts:

```java
record ProgressView(String userId, String lessonId, String state,
                    long version) {}

interface ProgressReader {
    // Used for direct post-write confirmation; adapter must meet freshness level.
    ProgressView readConfirmed(String userId, String lessonId);

    // Used for dashboards; may return a slower-synchronized copy.
    ProgressView readForDashboard(String userId, String lessonId);
}
```

This is an architectural example and **does not** by itself prove an adapter returns fresh data. Each implementation must define its read source, concern/CL/bookmark, timeouts, handling when freshness is not met, and corresponding tests. In particular, never turn a timeout into “no data found”.

## 10. Combining MongoDB, Redis, Cassandra, and Neo4j: Application-Layer Sync Lag

An application may write **canonical progress** in MongoDB, cache completed lesson counts in Redis, store activity feeds in Cassandra, and update relationships/metrics in Neo4j. The four stores do not automatically participate in **a single distributed transaction**. Therefore, you must choose the canonical source, update ordering, and recovery mechanisms.

```mermaid
flowchart LR
    API[Java API] --> M[(MongoDB: canonical progress)]
    M --> O[Outbox / durable event source]
    O --> W[Checkpointed consumer]
    W --> R[(Redis: cache)]
    W --> C[(Cassandra: activity feed)]
    W --> N[(Neo4j: read model)]
    R --> UI[Dashboard / suggestion]
    C --> UI
    N --> UI
```

A prerequisite of this diagram is that **writing business data and recording events must share a clear durability boundary**. You can use a transactional outbox inside the same supported MongoDB transaction or a persistence mechanism reliably bound to the change; you cannot simply “write MongoDB then send a message” and assume the message is always emitted if Java crashes in between.

Workers read events and update read models with retries. When receiving duplicate events after timeouts, they must process **idempotently**, e.g., storing applied `eventId`s or comparing versions to discard older ones. When two events for the same object arrive out of order:

```text
MongoDB canonical source: version 12 (COMPLETED)
Event received by Redis:  version 12
Late event arriving next: version 11 (IN_PROGRESS)

If overwritten blindly: Redis reverts to IN_PROGRESS.
If updated conditionally (incomingVersion > storedVersion):
  version 11 event is ignored; cache keeps version 12.
```

Version comparison and value writes must reside inside **an atomic boundary** supported by the datastore if multiple workers can update the same key. In Redis, a Lua script or appropriate compare-and-set mechanism can check and update atomically on a single eligible instance/slot. If versions define per-entity order, ensure the source generates unique, monotonic versions within that scope.

### 10.1. Measuring Freshness from Event Versions or Watermarks

You cannot manage what you do not measure. Useful metrics:

| Signal | What It Tells You | Limitation |
| --- | --- | --- |
| `replicationLagSeconds` or log/offset position | How far behind the source a replica is, when the system exposes this metric | Measured lag does not automatically equal per-API freshness |
| `sourceVersion - projectionVersion` | How many updates of an entity a read model is missing | Version must have meaningful ordering within the comparison scope |
| Age of oldest unprocessed event | How far behind the outbox/consumer backlog is | Also need to track event count and processing throughput |
| `lastUpdatedAt` / watermark | Timestamp up to which the read model has applied updates | Clocks across nodes can skew; timestamp semantics must be clear |
| Sampled stale-read rate | Share of requests returning versions older than canonical source | Continuous checking has overhead; sample judiciously |
| `p50/p95/p99` latency by source and consistency | Cost of waiting for fresher data | Cannot optimize freshness while ignoring timeouts and load |

If a product rule states “dashboards may lag at most 5 seconds”, define **when the 5 seconds start**, which clock or version measures it, and **behavior when the bound is exceeded**: hide the summary, wait, read from canonical source, or return a recoverable error. A 5-second TTL **does not guarantee** the consumer finishes updating within 5 seconds.

## 11. Failures, Retries, and Failover: Three Easily Confused Scenarios

### 11.1. Stale Read Without Any Connection Error

Java receives a successful HTTP/driver response and a valid record, differing only in the expected version. This is a **stale read**, requiring causal markers, an appropriate read path, or stale-rejection policies. Increasing read retries without backoff or without changing the read path may simply add load while returning the same stale copy.

### 11.2. Write Timeout: Outcome May Be Unknown

A conditional update request reached the server, yet the response was lost. Resending an `attemptCount` increment or updating multiple stores can cause duplicate side effects. Distinguish:

- **Definite write rejection:** received a failed-condition response, e.g., version mismatch.
- **Confirmed write:** server returned success under the requested write concern/CL.
- **Unknown write outcome:** timeout or disconnect gives no certainty whether the write was applied.

For critical workflows, use stable `operationId`s, conditional writes/versions, and query outcome from a source with appropriate guarantees. Never rely solely on a potentially stale read to conclude “the write did not succeed” and issue a fresh operation.

### 11.3. Failover When Replicas or Read Models Have Not Caught Up

When nodes change roles, Redis/MongoDB/Neo4j each have distinct routing and change-application behavior; Cassandra coordinates across replicas per topology/CL. Reconnecting does not guarantee every read converges instantaneously. Operational policies must check **write paths, consistency-scoped read paths, replication lag, consumer checkpoints, and reconciliation capability**.

Do not automatically downgrade guarantee levels during prolonged incidents if business rules forbid it. For instance, if an authorization check API requires fresh data, returning `503` while unable to satisfy it can be more correct than reading an overly stale cache and granting access.

## 12. Testing Stale Reads and Synchronization Lag

Testing with a single node and a single connection rarely exposes replica-lag bugs. Integration tests must cover the relevant topology and consistency levels:

| Test Scenario | What to Observe |
| --- | --- |
| Write then read from MongoDB primary and secondary | How freshness varies with read preference, read/write concern, and causal session |
| Throttle MongoDB secondary or pause replication | Is read-your-writes preserved when the session waits for causal markers? How do timeouts behave? |
| Write Redis primary then read configured replica | Is there a stale-read window? How many replicas does `WAIT` report acknowledged? |
| Redis cache receives version 12 before version 11 | Does the read model keep the latest version and avoid regressing? |
| Cassandra RF=3 with one slow replica | What are the results/latencies of `LOCAL_ONE` vs. `LOCAL_QUORUM`; what happens when too few replicas are up? |
| Neo4j writes a transaction then reads via another session/cluster member | Are bookmarks/causal chaining needed to preserve observation order? |
| Graph/cache update worker crashes after write before ACK | Is reprocessing idempotent; do backlog and lag return to target thresholds? |
| Client times out after conditional write | Does reconciliation by operation ID distinguish prior success from a true conflict? |

Do not write a test that merely asserts code passed `LOCAL_QUORUM` or `ReadConcern.MAJORITY`; verify **API-observable behavior** and failure modes. Java unit tests can verify fallback/retry policies, yet only integration tests against replicated environments with injected network faults reveal real replication characteristics.

For production, monitor recovery times, `p95/p99` lag intervals, freshness-budget breaches, and requests rejected due to insufficient freshness. Increasing probe frequency or using `PROFILE/explain` is unrelated to stale reads; a fast indexed query can still return stale data.

## 13. Applied Exercise: Learner Completes a Lesson and Immediately Reads Progress

A Java learning platform has this scenario:

1. `POST /users/u42/lessons/l17/complete` updates canonical MongoDB from `IN_PROGRESS` version `7` to `COMPLETED` version `8` and returns success.
2. Redis cache `progress:u42:l17` is still at version `7` because the update worker is lagging.
3. A dashboard read API uses Redis, while the completion-confirmation API needs to read the latest data per its published guarantee.
4. A few seconds later, Redis receives event version `8`; afterward, an older message version `7` is redelivered.
5. Other users read the activity feed from Cassandra and recommendations from Neo4j; both read models can lag.

Explain:

1. Which points in the flow illustrate **application synchronization lag**, and which could be **internal database replication lag**?
2. Which source/consistency level should the confirmation API use for read-your-writes? Why is relying solely on Redis TTL insufficient?
3. When Redis receives event version `7` after version `8`, how do you prevent the dashboard from reverting to the old state?
4. In MongoDB, what distinguishes `readPreference: secondaryPreferred`, `readConcern: majority`, and a causally consistent session?
5. With Cassandra RF=3, can a `LOCAL_ONE` read after a `LOCAL_QUORUM` write suffer a stale read? When is `LOCAL_QUORUM` helpful, and why should it not automatically be called linearizable?
6. If the Neo4j read model lags, may its results be used to verify a recently revoked access permission?
7. When a write request times out, why does a stale read not prove the write failed?

**Reference guidance:** MongoDB is the canonical source for progress; Redis lagging due to a worker is read-model lag, even if Redis nodes themselves are fully synchronized. The confirmation API uses a read path satisfying read-your-writes, such as the same causal session with compatible read/write settings or reading the authoritative source per contract; Redis cache should be versioned and enforce applying only newer events. With Cassandra, `LOCAL_ONE` can still hit a lagging replica; quorums make response sets overlap under specific conditions, yet do not replace LWT for consensus-dependent conditions. Recommendation graphs may lag if business rules allow; permission checks need a sufficiently fresh source. On write timeouts, query operation ID/version over a guaranteed read path instead of inferring from stale cache.

## 14. Takeaways When Designing Distributed NoSQL Access

**Replication increases fault tolerance, yet it does not eliminate differences in when each replica sees new data.** An acknowledged write and a sufficiently fresh read are two separate conditions: you must know where writes go, where reads go, the acknowledgment level, the consistency level, and the causal marker or version to observe.

In Java applications, attach a **freshness requirement** to each use case: when immediate read-your-writes is required, use appropriate read paths and causal markers; when lag is permitted, measure lag and define breach policies. For MongoDB, account for replica sets, read preferences, write/read concerns, and causal sessions; for Redis, understand asynchronous replication, limits of `WAIT`, and cache freshness; for Cassandra, coordinate RF and consistency levels, understanding quorums and reconciliation; for Neo4j, use routing/bookmarks for causally linked operations. Across multiple datastores, define the canonical source, versioned read-model updates, event deduplication, and outage recovery procedures.
