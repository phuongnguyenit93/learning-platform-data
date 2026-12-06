# Read Quorums, Write Quorums, and Limits of Reasoning from Replica-Count Formulas

## 1. Problem Statement: With Multiple Replicas, How Do We Read Trustworthy Data?

Suppose a Java application writes order status <code>PAID</code> to a three-replica storage cluster. The write receives success from two replicas; afterward, another request reads the data and likewise receives replies from two replicas. Can we assert that the read request will always see <code>PAID</code>?

The answer depends on **the quorum model, the actual replica sets, operation timing, version reconciliation mechanisms, and acknowledgment semantics**. The arithmetic <code>2 + 2 &gt; 3</code> is an important part of the argument, yet it is insufficient to conclude the system exhibits linearizability in all cases.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access document, key-value, wide-column, and graph NoSQL models via MongoDB, Redis, Cassandra, and Neo4j. This topic in the **Distributed Consistency** chapter focuses on:

1. The meaning of **replication factor**, **read quorum**, **write quorum**, and quorum intersection conditions.
2. How to prove and apply the formula <code>R + W &gt; N</code>.
3. What the formula **does not automatically guarantee**: reading the latest version, linearizability, transactions, crash durability, cross-region consistency, and concurrent write handling.
4. How to select and configure Cassandra consistency levels in Java, while comparing alternative mechanisms in MongoDB, Redis, and Neo4j.
5. How to test, observe, and handle timeouts when write outcomes are uncertain.

**Learning objective:** learners can explain accurately what a statement such as “write quorum succeeded” actually means and know what additional evidence is required before promising “every subsequent read sees the latest value”.

## 2. Defining N, R, W and the Scope of a Replica Group

In a simple replication model, consider **one data key**, **one fixed replica group**, and an interval during which membership does not change:

- <code>N</code> is the number of replicas in the group responsible for storing that key.
- <code>W</code> is the minimum number of replicas that must acknowledge a write operation for the writer to consider it complete under the chosen policy.
- <code>R</code> is the minimum number of replicas that must participate in a read operation for the reader to produce an answer.
- <code>A</code> is the set of replicas acknowledging a successful write; its minimum size is <code>W</code>.
- <code>B</code> is the set of replicas from which a read gathers information; its minimum size is <code>R</code>.

With <code>N = 3</code>, the group has three replicas <code>A</code>, <code>B</code>, <code>C</code>. If <code>W = 2</code>, each successful write requires at least two acknowledgments under system semantics. If <code>R = 2</code>, each read gathers information from at least two replicas.

~~~text
Replicas of the same key:
  A       B       C

Write W=2: A ----- B             (A and B acknowledge)
Read  R=2:         B ----- C     (B and C participate)

Overlap: B
~~~

Thanks to an overlapping replica, the read **has an opportunity to observe information from the previously acknowledged write**, provided the read protocol actually uses and reconciles information at that overlapping replica as designed.

Avoid three common confusions:

1. <code>N</code> is typically the replication factor of the **key/partition**, not the total number of nodes in the cluster.
2. <code>W</code> specifies **the acknowledgments the client waits for**; whether data is flushed to disk or replicated across every region may require separate configuration.
3. <code>R</code> is part of the **read protocol**, not necessarily the number of TCP connections or rows returned to the Java driver.

## 3. Proving the Formula R + W > N

Let two sets <code>A</code> and <code>B</code> belong to the same group of <code>N</code> replicas, with <code>|A| ≥ W</code> and <code>|B| ≥ R</code>. By the inclusion–exclusion principle:

\[
|A \cap B| = |A| + |B| - |A \cup B|
\]

Since <code>|A ∪ B| ≤ N</code>, it follows that:

\[
|A \cap B| \ge R + W - N
\]

Therefore, if:

\[
\boxed{R + W > N}
\]

then <code>|A ∩ B| ≥ 1</code>: **every write acknowledgment set of size at least W and every read participation set of size at least R within the same N replicas must overlap on at least one replica**.

### 3.1. Illustration with N = 3

~~~mermaid
flowchart LR
    subgraph Replicas["Replica group N = 3"]
      A["Replica A"]
      B["Replica B"]
      C["Replica C"]
    end
    W["Write W = 2"] --> A
    W --> B
    R["Read R = 2"] --> B
    R --> C
~~~

In the example, <code>B</code> lies in both sets. Yet an overlapping replica **does not automatically force** the read protocol to return the expected version; you must also know what data sits on that replica, how the protocol selects versions, and whether operations overlapped concurrently.

### 3.2. What About When R + W = N?

With <code>N = 3</code>, <code>W = 2</code>, and <code>R = 1</code>:

~~~text
Write: A, B
Read:  C

R + W = 3 = N
No common replica.
~~~

The condition <code>R + W ≤ N</code> **does not mean every read is stale**. It states that counting **does not force the two sets to overlap**; a read set disjoint from the write set can be chosen. Under specific network and synchronization conditions, data may still be fresh because replica C already received the update, yet that cannot be proven from the formula alone.

### 3.3. Illustrative Configuration Table

| N | R | W | R + W > N? | Guaranteed Read–Write Overlap? | Notes |
|---:|---:|---:|---|---|---|
| 3 | 1 | 1 | No | No | Waits for few acknowledgments, but risks reading a lagging replica |
| 3 | 1 | 2 | No | No | Writing to two replicas and reading one can miss the overlap |
| 3 | 2 | 2 | Yes | Yes | Common quorum choice for a three-replica group |
| 3 | 3 | 1 | Yes | Yes | Reads must wait for all three; low availability when one replica fails |
| 3 | 1 | 3 | Yes | Yes | Writes must wait for all three; fails easily when one replica is unavailable |
| 5 | 3 | 3 | Yes | Yes | At least one overlapping replica |
| 5 | 2 | 3 | No | No | Disjoint sets can be selected |
| 5 | 2 | 4 | Yes | Yes | Reading two and writing four always shares at least one replica |
| 6 | 3 | 4 | Yes | Yes | Both sides do not need to be majorities to achieve read–write overlap |

This table evaluates **only set-intersection algebra**. From the final column, never immediately infer “linearizable”, “zero data loss”, or “survives exactly k node failures”.

## 4. Two Other Intersection Conditions: Read–Read and Write–Write

The formula <code>R + W &gt; N</code> proves **intersection between one read set and one write set**.

If a protocol requires **every two write quorums to intersect**, the condition is:

\[
2W > N
\]

If it requires **every two read quorums to intersect**, the corresponding condition is:

\[
2R > N
\]

These conditions are useful when analyzing quorum algorithms, yet **intersection does not by itself create locking, version comparison, or conflict detection**. Two concurrent writers can submit commands simultaneously; if the datastore applies last-write-wins or another reconciliation rule, intersecting write quorums are still insufficient to claim the system rejects a conflicting operation.

Protocols can use different quorum structures (majority, weighted quorum, flexible quorum). In some consensus algorithms, intersection requirements across quorum types must also account for **the roles of prepare and accept phases**, rather than substituting three generic numbers <code>R, W, N</code> for all cases.

## 5. What Does the Formula Prove, and What Assumptions Are Required?

You can use <code>R + W &gt; N</code> as **one step in proving visibility of acknowledged writes** when these assumptions hold:

1. **Same replica set:** both quorums are chosen from the exact same group of <code>N</code> replicas responsible for the key or partition under consideration.
2. **Stable or properly managed membership:** when replica membership changes topology, the algorithm ensures valid quorums across membership epochs still intersect.
3. **Write truly accepted under system semantics:** acknowledgments belong to the write in question, with appropriate identity and version.
4. **Read uses the required responses:** it does not immediately return a stale copy while ignoring information from the overlapping replica when the policy requires reconciliation.
5. **Correct version reconciliation:** older and newer data are distinguished and selected using meaningful rules (versions, causal order, or consensus protocol) rather than untrusted timestamps alone.
6. **Defined real-time operation order:** if requiring “read-after-write”, the write must finish before the read begins. For overlapping writes and reads, outcomes can follow other rules.
7. **Failures and recovery match the contract:** crashes, unflushed data, hinted handoff, tombstones, deletes, and replica repair must all be accounted for in the implementation.

If any assumption fails, set counting remains valid on **abstract sets**, yet is no longer enough for strong conclusions about returned data.

### 5.1. Intersection Does Not Mean “Reads Always See the Latest”

Imagine write <code>W1</code> writes <code>PAID</code> and is acknowledged. Then a concurrent write <code>W2</code> arrives from another client. If the two writes are ordered by source clocks with skew, or the datastore uses timestamps or specialized reconciliation rules, a replica might return a version inconsistent with “the later write on the user's clock always wins”.

To promise linearizability, the system must guarantee a **single total order compatible with the real-time order of non-overlapping operations**. Counting replicas does not establish that total order.

### 5.2. Choosing Read and Write Quorums Over the Same N

A common pitfall is reading in datacenter A while writing in datacenter B. If the two locations use **disjoint** local replica sets, both sides configuring <code>LOCAL_QUORUM</code> does not mean those two sets intersect. You must apply the arithmetic within **the same replication scope**.

### 5.3. An Overlapping Replica Might No Longer Hold the Old Value

A replica in the intersection might have received a newer write, a tombstone, or been repaired after an outage. The read protocol must decide which version is valid. Thus, “the read reached at least one replica that once acknowledged W1” is a weaker statement than “the read returns W1 itself”, and even weaker than “the read returns a value consistent with a linearizable history of all operations”.

## 6. Quorums Do Not Mean Linearizability, Serializability, or Durability

Frequently conflated concepts:

| Concept | Question It Answers | Does Quorum Provide It Automatically? |
|---|---|---|
| **Quorum intersection** | Do two replica sets share a member? | Can be inferred from set counting |
| **Read-your-writes** | Does a client reading after its own write see its change? | Must check read path, session, cache, and actual policy |
| **Monotonic reads** | Does a client avoid reading an older version than one just seen? | Requires session/version mechanisms |
| **Linearizability** | Can each operation be viewed as occurring atomically in real-time order? | Not from the formula alone |
| **Serializability** | Can multiple concurrent transactions be reduced to an equivalent serial order? | No; this is a transaction guarantee |
| **Durability** | Do acknowledged writes survive crashes/power loss per criteria? | No; depends on write path, persistence, and replication |
| **Eventual consistency** | If writes stop, do replicas converge to shared data? | Depends on synchronization/reconciliation mechanisms |
| **Atomic conditional write / CAS** | Can two writers with the same precondition both succeed? | Requires conditional/consensus protocol, not just R+W>N |

For example, a system with <code>R=2</code>, <code>W=2</code>, <code>N=3</code> without compare-and-set: two threads read the same <code>version=7</code> and overwrite each other under last-write-wins; quorum intersection does not prevent lost updates at the business level.

If the invariant is “never charge twice”, you need an idempotency key, unique constraint, or transactions/compare-and-set per datastore capabilities. Merely changing consistency levels does not enforce that invariant.

## 7. Cassandra: Where R, W, N Closest Maps to Java Configuration

Apache Cassandra is a practical example where consistency level can be selected **per operation**. Cassandra organizes data by partition and replication factor, while the Java driver chooses consistency levels on reads and writes.

### 7.1. Example Keyspace with Replication Factor Three in One Datacenter

~~~sql
CREATE KEYSPACE IF NOT EXISTS shop
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE IF NOT EXISTS shop.order_state (
  order_id text PRIMARY KEY,
  status text,
  version bigint
);
~~~

Here <code>N=3</code> for a partition in datacenter <code>dc1</code>, **provided** the topology and replication strategy actually have three available replicas as designed. With multi-datacenter keyspaces, do not assume all replicas belong to one shared group from which two local quorums pick.

### 7.2. Common Consistency Levels

| Consistency Level | Scoped Interpretation | Points to Watch |
|---|---|---|
| <code>ONE</code> | Waits for one replica to respond | Faster and more available in many situations, yet can read stale data |
| <code>TWO</code>, <code>THREE</code> | Waits for the respective number of replicas | Must verify against actual replica count and topology |
| <code>QUORUM</code> | Quorum over the keyspace's replication factor across relevant DCs | May require cross-region responses and raise latency |
| <code>LOCAL_QUORUM</code> | Quorum in the coordinator's local datacenter | Suits many intra-region workloads; does not guarantee fresh reads when accessing another DC |
| <code>ALL</code> | Waits for all replicas per policy | Write/read availability can drop sharply if a replica fails |
| <code>EACH_QUORUM</code> | Quorum in every datacenter (applicable primarily to writes) | Costlier across regions; do not treat as a universal default |
| <code>SERIAL</code>, <code>LOCAL_SERIAL</code> | Consistency used for the serial/Paxos phase of lightweight transactions | A distinct mechanism from regular read/write consistency levels |

With replication factor <code>N</code> in an appropriate quorum scope, the required count for a basic quorum is:

\[
Q = \lfloor N/2 \rfloor + 1
\]

If <code>N=3</code>, <code>Q=2</code>. If <code>N=5</code>, <code>Q=3</code>. When both reads and writes use corresponding quorums in the same group, <code>R + W &gt; N</code> holds for intersection.

### 7.3. Writing and Reading with LOCAL_QUORUM in Java Driver 4.x

Example using <code>Apache Cassandra Java Driver</code> with an application-managed <code>CqlSession</code>. Assume the session is properly configured for local datacenter <code>dc1</code> and keyspace <code>shop</code>.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

final class CassandraOrderState {
    private final CqlSession session;
    private final PreparedStatement write;
    private final PreparedStatement read;

    CassandraOrderState(CqlSession session) {
        this.session = session;
        this.write = session.prepare(
            "INSERT INTO order_state (order_id, status, version) " +
            "VALUES (?, ?, ?)");
        this.read = session.prepare(
            "SELECT status, version FROM order_state WHERE order_id = ?");
    }

    void save(String orderId, String status, long version) {
        BoundStatement statement = write
                .bind(orderId, status, version)
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }

    String loadStatus(String orderId) {
        BoundStatement statement = read
                .bind(orderId)
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(statement).one();
        return row == null ? null : row.getString("status");
    }
}
~~~

The code above shows how to **request a consistency level** per operation. It does not prove lost updates cannot happen when multiple writers contend: <code>INSERT</code> with the same key can overwrite under Cassandra's conflict rules. The <code>version</code> field is merely data unless checked by an atomic condition.

Also verify how many replicas a successful statement actually waits on under your topology, and handle timeouts/unavailable errors. Ignoring exceptions or retrying without a strategy can mislead the application about data state.

### 7.4. Local Quorum Differs from Cluster-Wide Quorum

Suppose a keyspace replicates across two datacenters:

~~~sql
CREATE KEYSPACE IF NOT EXISTS shop_multi_dc
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc_east': 3,
  'dc_west': 3
};
~~~

A <code>LOCAL_QUORUM</code> write in <code>dc_east</code> can be acknowledged by two of the three eastern replicas. A <code>LOCAL_QUORUM</code> read in <code>dc_west</code> can gather responses from two western replicas. **These two sets share no common member**, even though each is a local quorum.

~~~text
dc_east: E1 E2 E3          dc_west: W1 W2 W3

Write LOCAL_QUORUM: E1 E2
Read  LOCAL_QUORUM:                    W1 W2

No direct intersection.
Record visibility depends on cross-region replication and synchronization state.
~~~

Hence, never cite <code>R=2</code>, <code>W=2</code>, <code>N=3</code> and promise read-your-writes when a client writes in one DC and immediately reads in another DC. Contracts must clarify which region handles reads/writes, failover across regions, and acceptable lag.

### 7.5. Conditional Writes: Lightweight Transactions

If the requirement is “only transition CREATED → PAID when version is still 7”, you need compare-and-set. Cassandra supports **lightweight transactions (LWT)** via <code>IF</code> clauses and the Paxos protocol.

~~~sql
UPDATE shop.order_state
SET status = 'PAID', version = 8
WHERE order_id = 'ord-17'
IF status = 'CREATED' AND version = 7;
~~~

In Java:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

PreparedStatement cas = session.prepare(
    "UPDATE order_state SET status = ?, version = ? " +
    "WHERE order_id = ? IF status = ? AND version = ?");

ResultSet result = session.execute(
    cas.bind("PAID", 8L, "ord-17", "CREATED", 7L)
       .setConsistencyLevel(
           DefaultConsistencyLevel.LOCAL_QUORUM)
       .setSerialConsistencyLevel(
           DefaultConsistencyLevel.LOCAL_SERIAL));

boolean applied = result.wasApplied();
if (!applied) {
    // Condition was not satisfied. Do not treat as success.
}
~~~

Two settings to distinguish:

- <code>LOCAL_SERIAL</code> (or <code>SERIAL</code> with its corresponding scope) specifies the serial consistency scope for the LWT phase.
- <code>LOCAL_QUORUM</code> specifies regular consistency for the data phase of the operation.

Evaluate consistency scope in multi-datacenter setups; do not assume <code>LOCAL_SERIAL</code> guarantees a global invariant across all DCs. LWT adds extra message exchanges compared to regular writes and fits cases truly requiring CAS, not every write command.

**Caution:** LWT serial consistency is a scoped guarantee; it does not turn operations across an entire keyspace into multi-partition transactions. For especially sensitive read-after-CAS flows, review the read type and serial consistency level used rather than inferring from an arbitrary regular read.

## 8. Cassandra Quorums and Execution Limits

### 8.1. Timestamps, Last-Write-Wins, and Concurrent Writes

Cassandra reconciles versions by timestamps and corresponding conflict rules. When two writers submit values for the same column, the final outcome can depend on timestamps rather than reflecting “which request reached the server last” as a user expects.

Even if both writers use <code>LOCAL_QUORUM</code>, overlapping replica sets do not turn a later write into a CAS. If lost updates are unacceptable, enforce version conditions via LWT or adjust the business model.

### 8.2. Tombstones, TTL, and Replica Repair

Cassandra uses tombstones for deletes and TTLs. When a replica is absent, data repair, read repair per version/config, and compaction all affect convergence. Merely configuring quorum does not allow ignoring anti-entropy repair, tombstone retention, topology changes, or write volume while replicas are down.

A deleted record must not be treated as “never existed” simply because one replica has not seen the tombstone yet. Designs must test delete paths, retries, and recovery of long-absent nodes.

### 8.3. Quorum Timeout Does Not Mean the Write Did Not Happen

For example, a <code>LOCAL_QUORUM</code> write waits for two acknowledgments, yet the client sees only one before the deadline. Some replicas may still have written; another acknowledgment may arrive late or get lost on the network. A Java timeout exception is not proof that data remained unchanged.

Never retry non-idempotent operations unconditionally. Use operation IDs, conditional writes, reconciliation, and retry policies aligned with operation semantics.

### 8.4. Hinted Handoff Does Not Eliminate Consistency Maintenance Costs

When a replica is temporarily unavailable, Cassandra can store hints per configuration to assist later synchronization. This does not guarantee all stale data self-heals under arbitrary failure histories or replace regular repairs. You cannot use <code>R+W>N</code> as an excuse to ignore outage duration limits and tombstone lifecycles.

## 9. MongoDB: Majority Write/Read Concerns Are Not Identical to R+W>N

MongoDB is a document database using replica sets, primaries, and secondaries; the MongoDB driver does not expose numeric <code>R</code> and <code>W</code> knobs for each query to participate arbitrarily in Cassandra-style quorums.

### 9.1. Majority Write Concern

Setting <code>w: "majority"</code> requests write acknowledgment tied to a majority of data-bearing voting members under replica set rules and relevant settings. Distinguish acknowledgment level from journaling configuration, durability, and primary election transitions.

Example with MongoDB Java Driver:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

MongoCollection<Document> orders = database
        .getCollection("orders")
        .withWriteConcern(WriteConcern.MAJORITY);

orders.updateOne(
        Filters.eq("_id", "ord-17"),
        Updates.set("status", "PAID"));
~~~

This example illustrates only the **write acknowledgment level**. Without a version filter, concurrent writers can still overwrite each other. You must also manage <code>database</code>, <code>MongoClient</code>, and topology in the application; never create a new client per request.

### 9.2. Read Concern Majority and Linearizable

MongoDB offers read concerns such as <code>local</code>, <code>majority</code>, <code>snapshot</code>, and <code>linearizable</code>, each with distinct prerequisites and guarantees.

Specifically:

- <code>readConcern: "majority"</code> targets majority-acknowledged data at the document/snapshot scope under MongoDB's mechanism; **it does not by itself promise reads always reflect the latest real-time write**.
- <code>readConcern: "linearizable"</code> is designed for single-document reads via the primary under supported conditions, typically paired with majority writes to achieve per-document linearizability. Set explicit timeouts because it may block when quorum is lost.
- If the application reads secondaries or uses external caches, post-write observation promises must also account for read preference, sessions, and topology.

Majority read concern can be configured via the driver:

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> majorityReads = database
        .getCollection("orders")
        .withReadConcern(ReadConcern.MAJORITY)
        .withReadPreference(ReadPreference.primary());
~~~

Do not apply <code>R+W>N</code> to assume <code>majorityReads</code> is automatically linearizable. These are two different systems and protocols.

### 9.3. Session-Based Causal Consistency

If a use case needs “I just wrote the order, then read it back in my flow”, MongoDB sessions with causal consistency and compatible read/write concerns can support guarantees such as read-your-writes per contract. Pass the session properly across related operations, and do not assume independent requests across separate services automatically share one causal history.

If multi-document atomicity is required, evaluate transactions accordingly; having multiple replicas does not turn two independent update calls into a single transaction.

## 10. Redis: WAIT Is Not Cassandra's “W Quorum”

Redis commonly provides asynchronous replication from primary to replicas. Some commands wait for replicas to acknowledge receiving preceding writes on the connection, such as <code>WAIT</code>. However, **replication acknowledgment does not automatically create strong consistency or guarantee survival across failover**.

Redis CLI example:

~~~text
SET order:ord-17:status PAID
WAIT 1 1000
~~~

<code>WAIT 1 1000</code> waits up to a timeout (in milliseconds) for one replica to acknowledge the corresponding replication offset; it returns the count of replicas that acknowledged per command semantics. Returning fewer than requested must be handled by the application.

What **cannot** be inferred from <code>WAIT</code> alone:

- Replicas have fsynced data to disk with the desired durability.
- Any failover will always elect a replica holding that write.
- A client reading from another replica will immediately see the value.
- Two concurrent writers are resolved by a multi-node transaction.
- A fixed set of size <code>N</code> exists satisfying <code>R+W>N</code> as in read/write quorum models.

Redis has its own persistence mechanisms (RDB, AOF, fsync settings) and in some environments commands/configs to wait on AOF; guarantees must be grounded in the actual Redis version, topology, failover setup, and operational needs.

When Redis acts as a cache in front of MongoDB, the **source of truth** is typically MongoDB. Cache hits can be stale, and Redis `WAIT` does not merge two datastores into one shared transaction.

### 10.1. Avoid Conflating Distributed Lock Quorums

Using multiple Redis nodes to hold locks under a specific algorithm is a different problem from “R replicas read and W replicas write”. When designing distributed locks, analyze lock TTL, clock drift, network partitions, fencing tokens, and correctness at the protected resource. Never treat the inequality <code>R+W>N</code> as a substitute proof for a locking protocol.

## 11. Neo4j: Quorums Serve Cluster Consensus, Reads Use Bookmarks

A Neo4j cluster manages leadership, replication, and commits according to deployment mode and version. Write acceptance can depend on a quorum of consensus-participating members. However, the Neo4j Java driver does not let callers arbitrarily set <code>R=2, W=2, N=3</code> per query as in Cassandra.

### 11.1. Transactions, Routing, and Causal Consistency

Neo4j Java Driver uses managed transactions and routing to send writes and reads to appropriate servers. Across flows with multiple sessions or follower/replica reads, **bookmarks** carry completed commit info so a subsequent session proceeds only once data state is fresh enough under causal ordering.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Bookmark;

import java.util.Collection;
import java.util.Map;

final class Neo4jOrderFlow {
    private final Driver driver;

    Neo4jOrderFlow(Driver driver) {
        this.driver = driver;
    }

    boolean writeThenRead(String orderId) {
        Collection<Bookmark> bookmarks;

        try (Session writeSession = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            writeSession.executeWrite(tx -> {
                tx.run(
                    "MERGE (o:Order {id: $id}) " +
                    "SET o.status = 'PAID'",
                    Map.of("id", orderId)).consume();
                return null;
            });
            bookmarks = writeSession.lastBookmarks();
        }

        try (Session readSession = driver.session(
                SessionConfig.builder()
                    .withDatabase("neo4j")
                    .withBookmarks(bookmarks)
                    .build())) {
            return readSession.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (o:Order {id: $id, status: 'PAID'}) " +
                    "RETURN count(o) AS n",
                    Map.of("id", orderId));
                return result.single().get("n").asLong() > 0;
            });
        }
    }
}
~~~

This snippet illustrates passing bookmarks between sessions in Neo4j Java Driver 5.x; verify exact APIs and bookmark scope against your driver version. In real environments, use an appropriate bookmark manager if flows are causally linked across many sessions.

Bookmarks provide **causal ordering**; they do not replace linearizability requirements or cross-database transactions. To enforce graph transaction invariants, use transactions and proper constraints. Cluster quorum intersection cannot replace Cypher correctness checks and write conflict handling.

## 12. Comparison Table: Same Word “Quorum”, Different Semantics

| Aspect | Cassandra | MongoDB | Redis | Neo4j |
|---|---|---|---|---|
| Basic replica organization | Replicas per partition/keyspace | Primary-secondary replica set | Primary/replicas with async replication in common modes | Cluster with leadership/commit per topology |
| Does Java caller pick R/W? | Can pick consistency level per request | Read/write concerns, not direct R/W numbers | WAIT/persistence differs from read/write quorums | Driver routing, transactions, bookmarks |
| Apply <code>R+W>N</code> directly? | Useful within compatible replica scope and CL | Not a default proof for read/write concerns | No | No |
| Conditional write mechanism | LWT, IF, serial consistency | Conditional filter/update, transactions, unique indexes | NX, Lua scripts/transactions within supported scope | Cypher, constraints, transactions |
| Read right after write | Depends on CL, DC, and concurrent writes | Depends on read/write concern, session, and read preference | Replicas/caches can lag | Bookmarks and routing support causal reads |
| Durability | Depends on commit log, replicas, settings, and failures | Write concern/journaling/topology | Persistence/replication/failover | Cluster and storage commit semantics |
| Common pitfalls | Cross-DC local quorum, LWW, timeouts/repairs | Confusing majority with linearizable, stale secondaries | Treating WAIT as durable quorum | Confusing bookmarks/transactions with R/W knobs |

Do not interpret “majority” appearing across multiple product docs as the exact same guarantee. Identical terminology does not mean identical protocols or failure boundaries.

## 13. Quorums and Availability Under Failures

Given a group of <code>N</code> replicas and an operation needing <code>K</code> acknowledgments, at least <code>K</code> replicas must be reachable and satisfy the request within the timeout. If <code>f</code> replicas are unavailable and <code>N-f &lt; K</code>, the operation cannot satisfy the quorum within the simple model.

Example with <code>N=5</code>:

| R / W | Quorums Intersect? | Can Read with 2 Replicas Down? | Can Write with 2 Replicas Down? |
|---|---|---|---|
| R=3, W=3 | Yes | Yes, if the 3 remaining replicas work properly | Yes, if the 3 remaining replicas work properly |
| R=1, W=5 | Yes | Yes | No |
| R=5, W=1 | Yes | No | Yes |
| R=2, W=4 | Yes | Yes | No |

This table illustrates **only replica count sufficiency**; production also involves network partitions, placement, coordinators, timeouts, disk failures, and cluster operations. You cannot treat live replica count as a guarantee that every query will succeed.

### 13.1. Majority Quorums and Network Partitions

With <code>N=5</code> and majority <code>3</code>, a 3–2 partition lets the three-replica side continue serving eligible quorum requests while the two-replica side lacks quorum. This helps avoid two disjoint majority groups both being recognized; however, leadership, terms/epochs, and request handling must still be guaranteed by the protocol.

If a system uses flexible quorums or hinted/sloppy quorums on fallback nodes, the acknowledging set may **no longer** be a subset of the nominal N replicas. In that case, re-evaluate the simple formula against the actual protocol.

### 13.2. Quorums and Tail Latency

Waiting for multiple replicas incurs a cost: operations must wait for enough acknowledgments per policy. If one replica is slow or one datacenter has high RTT, p95/p99 latency can climb. <code>ALL</code> is especially sensitive when one replica degrades; <code>ONE</code> typically has better latency and availability at the expense of observation guarantees.

Never choose a consistency level based solely on p50. Measure p95/p99, timeouts, unavailable errors, repair backlogs, and behavior during node restarts, failovers, packet loss, or region splits.

## 14. Analyzing Scenarios to Test the Formula

### 14.1. After an Acknowledged Write

~~~text
T0: A, B, C hold status=CREATED
T1: Java writes PAID with W=2
T2: A, B acknowledge PAID -> client receives success
T3: Client reads with R=2; B, C respond
~~~

If B holds PAID, C still holds CREATED, and the read protocol selects the valid version, the read has a basis to return PAID. Yet to state the outcome with certainty, you must know the version-selection algorithm, replica failures, overlapping reads, and exact consistency policy.

### 14.2. Read Starting Before Write Completes

~~~text
T0: Java starts writing PAID
T1: A receives PAID
T2: Another Java client starts reading
T3: Read gathers from B, C (both still CREATED)
T4: B receives PAID; write is confirmed successful
~~~

The read at T2 **overlaps** with the write, so the “read after completed write” argument does not apply here. Even a linearizable history can permit reading the old value when two operations overlap in a valid ordering.

### 14.3. Write Times Out Yet Takes Effect

~~~text
T0: Java writes PAID, requiring W=2
T1: A and B apply the write
T2: B's response is lost on the network
T3: Java throws WriteTimeout
T4: Client unconditionally retries a non-idempotent operation
~~~

At T3, you cannot conclude nothing was written. If the command was “increment payment count” instead of “set status with stable ID”, retrying can duplicate the effect.

The proper approach is to treat the outcome as uncertain, reconcile using an operation ID/idempotency key, or use conditional writes. Application correctness comes from both **the access protocol and the business model**, not from W alone.

### 14.4. Reading After Writing in a Different Datacenter

~~~text
T0: dc_east has 3 replicas, dc_west has 3 replicas
T1: LOCAL_QUORUM write in dc_east gets two eastern ACKs
T2: Immediate LOCAL_QUORUM read in dc_west
~~~

There is no direct intersection; you cannot infer the western read sees the write, even though each side achieved a local quorum. You must examine cross-region replication speed/guarantees and system policy.

### 14.5. Concurrent Writes Losing Business Updates

~~~text
T0: order.version = 7
T1: Worker A reads version 7
T2: Worker B reads version 7
T3: A writes status=PAID, version=8 with quorum
T4: B writes status=CANCELLED, version=8 with quorum
~~~

Both writes can be accepted if they are plain upserts. Quorum does not check <code>expectedVersion</code>. You need CAS/LWT or an appropriate transaction/conditional-write mechanism so only one state transition wins.

## 15. Choosing Consistency by Requirements Rather Than Setting Names

A design workflow:

1. **Identify invariants:** are duplicate writes acceptable? How stale can reads be? Must a customer always see the state they just saved?
2. **Choose access locality:** do clients write/read in the same DC or roam across regions? Are there multi-primaries, read replicas, or caches?
3. **List operation types:** lookups, simple updates, counter increments, CAS, multi-record transactions, asynchronous projections.
4. **Evaluate real datastore mechanisms:** Cassandra CL/LWT, MongoDB concerns/sessions, Redis replication/persistence, Neo4j transactions/bookmarks.
5. **Set failure targets:** how many unavailable replicas, what latency, and what remaining read/write capability are acceptable?
6. **Write observable contracts:** after API success, what is promised to callers? On timeout, what status is returned?
7. **Test and measure:** replica lag, failovers, concurrent writes, packet loss, timeouts, p95/p99, and data reconciliation.
8. **Document the decision:** why the policy was chosen, what is *not* promised, and how to evolve it later.

### 15.1. Example with Three Data Groups

| Data Group | Requirement | Policy to Evaluate |
|---|---|---|
| Payment status | No double-charge; must have proof after success | Idempotency/CAS/transactions and appropriate write ACKs; quorum alone is insufficient |
| Activity feed | Can appear a few seconds late; prioritize write throughput | Partitioned CL/replication and read model, reconciliation |
| Product page cache | Brief staleness allowed; cache loss recoverable | Redis TTL/invalidation, canonical source, stampede limits |

Across all three, there is no single universal optimal <code>R/W</code> setting. Changing a payment status involves transactional conditions; a staleness-tolerant cache can prioritize latency and availability.

## 16. Testing Quorums and Consistency Against Real Datastores

### 16.1. Testing Intersection Mathematically

First verify counting independently of drivers:

| Case | N | R | W | Expected Result |
|---|---:|---:|---:|---|
| Two majority quorums | 3 | 2 | 2 | Every R-set and W-set intersects |
| Not exceeding N | 3 | 1 | 2 | Disjoint pair of sets exists |
| Asymmetric quorum | 5 | 2 | 4 | Every pair shares at least one member |
| Two separate regional locals | 3+3 | 2 in West | 2 in East | Cannot use N=3 to prove intersection |

You can generate subset combinations in unit tests to verify the intersection theorem. Mathematical tests **do not** prove distributed driver execution.

### 16.2. Integration Tests with Cassandra

Using a Cassandra environment with sufficient replicas (e.g., a three-node test cluster), create a keyspace with an appropriate RF, then:

1. Write a key with <code>ONE</code>, read with <code>ONE</code>; observe potential replica divergence under simulated replica lag.
2. Write <code>LOCAL_QUORUM</code>, read <code>LOCAL_QUORUM</code> in the same DC after write success; compare against expectations and test failure scenarios.
3. Stop one replica and verify quorum remains available if sufficient nodes/network remain. Stop another node and observe timeouts/unavailable errors.
4. Have two writers update a field based on the same version; prove regular upserts do not prevent lost updates.
5. Run LWT with <code>IF version = ?</code> from two writers; verify at most one receives <code>[applied]=true</code> for the same version precondition.
6. Inject a response timeout after write to verify reconciliation; never assume timeout = rollback.
7. If multi-DC tests exist, test <code>LOCAL_QUORUM</code> writes/reads across two regions under replication lag to examine regional reasoning limits.

Never use mock repositories to conclude Cassandra satisfies any consistency level. Mocks only verify how the application classifies exceptions, retries, and return values.

### 16.3. Testing with MongoDB, Redis, Neo4j

- **MongoDB:** test majority writes/reads and lagging secondary access; verify causally consistent sessions when required by use cases. Run two conditional updates to demonstrate OCC rather than calling majority a CAS.
- **Redis:** test write + WAIT followed by failover in tests; inspect outcomes under actual topology/persistence. Observe stale replica reads and cache-vs-source divergence.
- **Neo4j:** write in one session and pass the bookmark to a read session; verify causal reads when routing to another server. Test transactions/constraints under two contending writers.

Tests must record server/driver versions, RF, topology, consistency levels, network faults, initial data, execution timing, and expected outcomes. A test always returning fresh data under zero load does not prove stale reads never happen under real faults.

### 16.4. Criteria for a Fair Evaluation

A good test creates **deliberate divergence** between states (e.g., one replica holds an older version) and verifies the protocol handles it as expected. If all three replicas have already synced before reading, <code>ONE</code> and <code>QUORUM</code> may yield the same output, failing to distinguish stronger guarantees.

Avoid writing tests with fixed sleeps assuming when replicas update. Use observable conditions, fault injection, replication metrics, or controlled test hooks when feasible.

## 17. Observability and Runbook When Stale Reads Are Suspected

### 17.1. Metrics to Collect

| Component | What to Observe | Purpose |
|---|---|---|
| Java service | Operation, consistency level, timeouts, unavailable errors, retries, p95/p99 latency | Know what guarantees callers actually requested |
| Cassandra | Read/write latency, replica failures, hints/repairs, tombstones, per-DC health | Detect imbalance, lagging copies, and quorum errors |
| MongoDB | Read/write concern, replication lag, primary changes, majority commit status | Determine why majority/secondary reads differ from expectations |
| Redis | Replica offset/lag, persistence state, failover, cache hits/misses and evictions | Avoid confusing replica receipt with durability |
| Neo4j | Transaction commits, leader/follower state, routing, bookmark waits, query errors | Identify where causal reads slow down or fail |
| Business application | requestId/idempotency key, orderVersion, event position | Reconcile real effects without relying solely on timestamps |

Logs should include trace IDs and operation names, while avoiding raw tokens, payment details, or customer IDs as high-cardinality metric labels.

### 17.2. Runbook When an API Returns Stale State

1. Identify the actual read path: datastore, cluster, DC/region, cache, read preference, consistency level, and session.
2. Check which policy acknowledged the write and when it completed on the client.
3. Compare the read data's version/idempotency key with the source record; never rely solely on wall-clock timestamps.
4. Check replication lag, node status, read repair/hint/repair backlog if applicable to the datastore.
5. Determine whether the read started before the write finished, came from another DC, or hit a stale cache.
6. For write timeouts, reconcile before retrying non-idempotent business operations.
7. After remediation, re-test the failure condition and verify behavior/metrics against published SLOs.

Do not blindly raise every operation to <code>ALL</code> just because a stale read appeared: that can severely degrade availability while still leaving application conflicts, caches, and cross-datastore workflows unresolved.

## 18. Synthesis Exercise: Reading Order Status Across Two Regions

**Context:** a Java system stores order status. Customer activity uses Cassandra, primary order details live in MongoDB, Redis acts as cache, and Neo4j stores the relationship graph. The application must display order status and prevent invalid state transitions when two requests execute concurrently.

### Part A — Mathematical Proof

For <code>N=5</code>, compute which positive integer pairs <code>R, W</code> satisfy <code>R+W&gt;5</code>. Choose two asymmetric configurations and determine how many replicas may be unavailable before each operation type loses quorum. State the shared-replica-group assumption explicitly.

### Part B — Cassandra Implementation

1. Create a <code>NetworkTopologyStrategy</code> keyspace with RF=3 in a lab DC.
2. Use the Java Driver to set <code>LOCAL_QUORUM</code> for reads and writes; state the intersection expectation.
3. Implement a regular update checking <code>version</code> in code and verify it is **not** OCC.
4. Switch to LWT <code>IF version = ?</code> and inspect <code>wasApplied()</code> across two competing requests.
5. Simulate node failure to observe availability and timeouts; record p95/p99 latency.
6. If two DCs are available, read in another DC after a local quorum write to inspect regional reasoning limits.

### Part C — Contrasting the Remaining Three Datastores

- With MongoDB, use majority write concern and determine the read concern/session needed for the chosen contract. Explain why it differs from Cassandra's formula.
- With Redis, test <code>WAIT</code> and explain why it cannot promise durable quorum/linearizability from its return value.
- With Neo4j, pass bookmarks when reading in a new session; distinguish causal reads from business transactions/CAS.

### Part D — Decision Report

| Item | Required Content |
|---|---|
| Contract | “After API success, what is promised to the caller?” |
| Math | N, R, W, replica scope, intersection verification |
| Operations | Under replica failures, which reads/writes remain available; how latency changes |
| Correctness | Tests for lost updates, CAS, uncertain timeout outcomes |
| Cross-region | Local/global differences; caches/secondaries involved |
| Recovery | Repairs, reconciliation, idempotency, backups/persistence |
| Limitations | Guarantees that cannot be inferred from R+W>N alone |

**Passing criteria:** learners prove quorum intersection without overclaiming; identify availability and tail latency trade-offs; configure Java driver consistency levels properly; verify concurrent writes; and articulate substantive differences among Cassandra, MongoDB, Redis, and Neo4j.

## 19. Self-Assessment Questions

1. Does <code>N</code> in R+W>N typically apply to the whole cluster or to the replica group of a key/partition?
2. Why does R+W=N not guarantee that the two sets intersect?
3. With N=5, R=2, W=4, at least how many replicas lie in the intersection?
4. What kind of intersection does <code>2W>N</code> express?
5. Why is a single overlapping replica insufficient to prove linearizability?
6. When a read begins while a write is still in progress, can the read-after-write argument be applied directly?
7. Does Cassandra LOCAL_QUORUM in two different datacenters guarantee intersection with each other?
8. Why does a plain <code>version</code> column in Cassandra not automatically prevent lost updates?
9. When is LWT needed, and how do <code>LOCAL_SERIAL</code> and <code>LOCAL_QUORUM</code> differ?
10. Is MongoDB majority read concern automatically a linearizable read?
11. What does Redis WAIT confirm, and what does it fail to guarantee regarding persistence/failover?
12. How do Neo4j bookmarks support causal ordering?
13. Can quorums reduce availability as R or W increases? Illustrate with N=5.
14. Why does a write timeout not mean the data was not applied?
15. How do you design a test distinguishing an accidental fresh read at ONE from a stronger quorum guarantee?
16. When a system uses MongoDB as primary source, Redis as cache, and Neo4j as projection, does R+W>N guarantee consistency across all three?

**Expected takeaway:** learners understand that <code>R+W>N</code> is **the quorum intersection theorem within a defined replica group**. It helps explain consistency level choices, yet must be paired with versioning/reconciliation, topology, operation ordering, durability, transactions, and each datastore's specific mechanics. Correct Java application design delivers business-level promises through real configurations, conditional operations, failure testing, and reconciliation rather than relying on a single inequality.
