# Choices During Network Partitions and Understanding the CAP Trade-Off Accurately

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications need to access NoSQL storage systems including document (MongoDB), key-value (Redis), wide-column (Cassandra), and graph (Neo4j). When data is replicated across multiple nodes or network zones, a read or write statement does not depend solely on drivers and schemas: it also depends on **whether nodes can communicate**, **which replica is answering**, and **which consistency contract the application requires**.

A classic design question: *If two groups of servers lose connectivity with each other while customers continue submitting orders, should the system keep accepting orders on both sides or reject some requests to prevent overselling inventory?* The **CAP** theorem explains why under specific conditions we cannot simultaneously guarantee both goals. It **does not** claim every database management system must forever carry a “CP” or “AP” label, nor that a simple system can arbitrarily “pick two out of three letters”.

This lesson helps you accurately understand trade-offs during a *network partition*, read each store's consistency documentation properly, and design Java APIs that return truthful outcomes across successful writes, lagged data, conflicts, or indeterminate results.

## 1. A Network Incident Creates the Trade-Off

Suppose three nodes store replicas of an inventory record `available = 1`. Initially all three communicate normally. A network *partition* splits them into two groups:

~~~text
                   Before the incident

               A ---- B ---- C
                \____________/

                 available = 1

                   After the incident

               A ---- B  X  C
               group 2      group 1
               can reach    isolated
               each other

Customer K1 sends "buy last item" to group A-B.
Customer K2 sends "buy last item" to node C.
~~~

Even though A, B, and C are all still running, node C cannot exchange messages with A and B. Neither side can instantaneously know what orders the other side processed. If **both sides accept the request to buy the last item** based on their `available = 1` copy, two orders for a single unit may exist once connectivity recovers.

There are two approaches:

1. **Prioritize preventing conflicting decisions across sides:** only the side meeting coordination requirements confirms the transaction; the other side must reject, report unavailable, or withhold completion when guarantees are lacking.
2. **Prioritize continuing to serve on both sides:** each side may accept certain requests immediately; the application must accept divergent states and provide detection, merge, or compensation rules once the network recovers.

There is no single choice for every business domain. Reading product descriptions can tolerate delayed updates; **confirming the sale of the last inventory unit** usually cannot safely rely on “merge later” without business risk.

## 2. What Do C, A, and P Actually Mean?

CAP is a statement about **distributed data systems** facing potential loss of communication among non-failed nodes. To interpret it accurately, use the technical meanings of the three letters:

| Letter | Concept | Meaning in CAP | Must Not Be Confused With |
| --- | --- | --- | --- |
| **C** | *Consistency* | **Linearizability**: operations on an object appear to occur atomically at a single point between invocation and response, matching real-time order. | “Schema-valid data”, the `C` in ACID, or all multi-table transactions being serializable. |
| **A** | *Availability* | A request sent to a non-failing node must **eventually receive a valid response**, even when some other nodes are unreachable; CAP's formal definition sets no fixed latency bound. | 99.99% SLA, low p99 latency, or merely returning any HTTP response regardless of error. |
| **P** | *Partition tolerance* | The system must account for messages between node groups being dropped or arbitrarily delayed even while nodes stay alive. | “Can toggle network faults off at will”, or “P is an optional feature unnecessary in the cloud”. |

### 2.1. C Means Linearizability

If a write operation `x = 9` **has completed and been acknowledged**, and a read operation on `x` **starts afterward**, a linearizable system must return a result compatible with the completed write (unless another newer write intervened). Every operation must fit into a sequential history respecting the real-time order of non-overlapping operations.

Example:

~~~text
time --------->

Client A: WRITE x=9  [------ OK]
Client B:                         [READ x ------> 9]

If B reads 8, with no other writes, this history is not linearizable.
~~~

This definition **does not promise** atomicity for a workflow spanning MongoDB, Redis, Cassandra, and Neo4j simultaneously. Linearizability can be defined for **a single register/record/key or a set of operations implemented within an appropriate boundary**. Properties such as transaction *serializability*, foreign-key constraints, monetary validity, or multi-entity relationships are separate issues.

“Reading the latest data” also requires defining **latest with respect to what time relation**. If two writes occur concurrently, linearizability allows either valid ordering. It does not guarantee business ordering based on unsynchronized client clocks.

### 2.2. A Does Not Simply Mean Responding Fast

Under CAP, *availability* requires requests reaching non-failed nodes to eventually receive a response valid under the operation's contract, even during a partition. There is no millisecond cap in the formal definition; hence **CAP-availability is not synonymous with a good latency SLO**.

If `POST /reservations` cannot preserve an inventory invariant and returns `503 Service Unavailable`, returning 503 is honest behavior, yet **the reservation operation is unavailable in the CAP sense** during that interval. You cannot “achieve A” by always returning `200 OK` when you do not actually know whether the order was saved.

Operationally, a system can achieve high uptime even while **deliberately rejecting writes** when quorum is lost; conversely, an “always-answering” system might return stale data or respond too slowly to be usable. Both metrics must be reported separately.

### 2.3. P Is a Condition You Must Endure, Not an Optional Feature

In real networks, fiber cuts, congestion, routing bugs, zone outages, or transient disconnects can prevent node groups from communicating. A distributed system cannot prove a remote node “is dead” rather than “slow/disconnected” solely from a timeout.

Thus, for systems **distributed across network boundaries that can split**, accounting for P is a design requirement. Saying “choose CA and drop P” does not eliminate partition risks; it usually means the architecture **fails to meet requirements during a partition**, or collapsed down to a single node and accepted a single point of failure.

## 3. What Does the CAP Theorem Say, and What Does It Not Say?

The core theorem: in a model with network partitions and corresponding requirements, a distributed data store **cannot simultaneously guarantee both linearizability (C) and availability (A) for all relevant operations across all partition scenarios**.

To see why, consider a value `x = 0` replicated across two disconnected network sides:

~~~text
Left group                         Right group
    L                                  R
  x = 0                              x = 0

1) Client 1 writes x = 1 to L.
2) L returns success before client 2 starts reading.
3) Client 2 reads x from R while L and R still cannot communicate.

R cannot know for sure whether the write at L happened.
~~~

If R **must answer** per condition A, it cannot always guarantee reading `1` in every possible history. If R **waits for info from L or rejects the read** to avoid returning stale data, the read on R no longer satisfies A during the split. If L refuses to confirm the write because it cannot coordinate, L sacrifices write availability to preserve consistency guarantees.

Four key lessons follow:

- **The forced trade-off arises during network partitions**, not all the time. When the network is healthy, a system can both respond and maintain strong consistency.
- **Choose per operation and data scope.** The same system can block quorum-requiring writes while serving reads that tolerate stale data; some APIs can accept a “syncing” outcome.
- **A multi-component system has no single CAP label.** Drivers, consistency levels, replication modes, transactions, topology, caches, and workloads jointly determine behavior.
- **CAP is not a quality ranking.** CP is not “better” than AP in all respects; AP does not mean data is always wrong. They represent different requirements under defined failure conditions.

### 3.1. Distinguishing Fail-Stop from Network Partitions

A **crashed** node can be replaced by another replica when quorum or failover exists. A network partition can leave **healthy nodes running on both sides**, unable to talk to one another. Systems must prevent *split-brain* whenever a single write authority is required, rather than merely checking “is the process alive”.

For example, per-node health checks returning `200` do not prove the cluster can accept a quorum write. Service readiness probes should reflect **operation-specific dependencies**: a cached catalog page may remain ready while checkout must refuse requests lacking safe commit conditions.

## 4. Quorums: What Guarantees Come from a Majority?

One way to organize coordination is requiring a **quorum**: a sufficiently large subset of replicas agrees before an operation completes. With three replicas and a **majority** policy, a group needs at least two replicas.

~~~text
RF = 3, network partition splits 2 + 1

       A -------- B         X         C
         has quorum                  no quorum

Side A-B: can continue certain majority-requiring operations.
Side C:   must reject or block those operations.
~~~

For read/write quorum stores, a common condition for **reasoning about quorum intersection** is:

\[
R + W > N
\]

Here `N` is the number of replicas in the assumed scope, `R` is the replica count required for reads, and `W` is the replica count required for writes. With `N = 3`, choosing `R = 2` and `W = 2` guarantees two-replica sets intersect. In a 2+1 split, only the side with at least two replicas can satisfy both operations.

**Yet intersection does not automatically prove linearizability for every implementation.** You must also account for how versions/values are chosen, delayed messages, concurrent writes, conflicts, clocks, read repair, sessions, consensus protocols, and transaction semantics. In particular, **Cassandra `QUORUM` for regular reads/writes must not be described as a general linearizable guarantee**. For conditional decisions, Cassandra provides lightweight transactions (LWT) with their own scope and overhead.

### 4.1. Risks of Checking Only “Majority of Nodes Alive”

Real quorums are usually computed over **voting members, replicas of a specific key, regions/datacenters, or topology rules**, not simply the count of running containers. For instance:

- One key may have different replica placement than another key.
- A datacenter selected for `LOCAL_QUORUM` may be isolated from clients.
- A node may hold an open TCP connection yet fail to participate in commit protocols.
- A replica may hold stale data or still be recovering after a disconnect.

Always use the exact terminology and monitoring tools of the **deployed product and version** to determine which group can read/write per contract.

### 4.2. Quorums Still Have Latency and Availability Costs

Waiting for multiple replicas can raise latency on slow networks; if too many replicas are lost, operations cannot complete even if one node still answers pings. In exchange, minority groups can be prevented from confirming new writes while the majority processes transactions.

Not every read needs a quorum. A catalog API can read from replicas or caches at a weaker level, whereas placing orders or modifying permissions needs stronger policies. Choices must align with **business invariants and freshness requirements**, not blanket preference for a database.

## 5. If Both Sides Keep Accepting Requests: How Do We Handle Divergence?

One availability-first approach during a partition lets groups **accept independent operations** first and synchronize once connectivity recovers. The same key can then hold multiple versions or conflicting updates.

Example:

~~~text
Initial: cart = {sku-A}

Left partition:  ADD sku-B    -> {sku-A, sku-B}
Right partition: REMOVE sku-A -> {}

After recovery: should cart be {sku-B}, {sku-A, sku-B}, or {}?
~~~

You cannot safely resolve this merely with “pick the record with the newer timestamp” when clocks differ or users performed semantically distinct actions. You must define **merge semantics**:

| Data / Business Type | Mechanisms to Consider | Notes |
| --- | --- | --- |
| Like/view counters | Convergent counters, CRDTs, or idempotent additive events | Double counting, update permissions, and exactness rules still need handling |
| Shopping cart | Set/CRDT with add/remove rules or event log | Must define how concurrent remove interacts with add |
| User profile | Version/field-level merge or prompt user to resolve conflict | Last-write-wins can drop valid edits |
| Search indexes / recommendations | Accept stale state; rebuild projection from canonical source | Never use lagged projections for payment decisions |
| Inventory and balances | Consensus-backed conditional writes, pre-allocated quotas, or reject writes without quorum | Merging later cannot harmlessly “undo” external side effects |

A **CRDT** (conflict-free replicated data type) enables certain structures and operations to converge when assumptions and semantics hold. It **does not automatically enforce multi-key invariants**, nor turn order placement into a free distributed transaction.

### 5.1. Last-Write-Wins Does Not Mean “Keep the Right Data”

A **last-write-wins (LWW)** strategy picks one version by timestamp or tie-breaker. It helps replicas converge, yet:

- Node clocks can drift; a larger timestamp is not always the business-later operation.
- Concurrent updates to independent fields can overwrite each other if merged as a whole object.
- A write previously reported as successful may vanish after reconciliation if policy allows.
- Per-row LWW does not prevent overselling inventory, double spending, or losing required audit records.

For cumulative data or audit trails, you can store separate events, stable command IDs, and build convergent projections from events. However, **writing and replicating events** still needs appropriate acknowledgment, durability, and deduplication policies.

## 6. Applying to MongoDB: Replica Sets, Majority, and Read Concerns

MongoDB Java Sync Driver connects via the driver to replica sets or sharded clusters. In a replica set, **primary** election and data replication directly shape partition behavior.

Suppose three voting members split 2+1. Under election rules, the side with a majority can retain or elect a primary capable of accepting writes. The minority side cannot validly sustain an independent writable primary once it detects loss of majority. During re-election, writes may fail or experience interruption. Exact behavior depends on topology, voting members, timeouts, and cluster state; never equate raw physical node counts with the full quorum model.

### 6.1. Write Concern and Read Concern Are Not the Same Thing

| Concept | Primary Effect | What Must Not Be Inferred |
| --- | --- | --- |
| `writeConcern: { w: "majority" }` | Write acknowledgment based on a majority of eligible data-bearing members | Does not turn all subsequent reads into linearizable reads |
| `readPreference: primary` | Routes reads to the primary | Does not fully describe write history or transaction boundaries |
| `readPreference: secondary` | Can offload the primary or read in another region per topology | Can read stale data; avoid for invariants needing strong read-after-write |
| `readConcern: "majority"` | Reads data acknowledged under MongoDB's majority guarantee | **Does not mean** all reads are real-time linearizable |
| `readConcern: "linearizable"` | Stronger guarantee for eligible reads when combined with required topology, read preference, and write concern | Has usage constraints and cost; not supported on every query/transaction type |

In MongoDB, `linearizable` reads are documented as supported within specific boundaries (primary reads, typically single-document operations) and should specify **appropriate wait timeouts**. For strong guarantees, verify that related writes also use `majority` write concern and check version/topology support. For multi-document transactions, examine sessions, transactions, and read concerns separately; never assume an option named “linearizable” linearizes every multi-collection workflow.

### 6.2. Java Example of Intentional Read/Write Configuration

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

// baseOrders was obtained from MongoDatabase; shown only to illustrate concern selection.
MongoCollection<Document> ordersForMajorityWrites =
    baseOrders.withWriteConcern(WriteConcern.MAJORITY);

MongoCollection<Document> ordersForMajorityReads =
    baseOrders.withReadPreference(ReadPreference.primary())
              .withReadConcern(ReadConcern.MAJORITY);

// These two configurations DO NOT create a multi-document transaction
// and do not automatically assert linearizable reads.
~~~

When linearizable reads are genuinely required, apply `ReadConcern.LINEARIZABLE` **only on supported operations** per documentation for your MongoDB version, set proper timeouts, and test failover. When this guarantee is unnecessary, lighter read/write settings can reduce latency or improve availability per contract.

### 6.3. Timeouts, Failovers, and Indeterminate Writes

Suppose a client sends a write, the primary processes it, and **the response is lost**. The driver or service sees a timeout, yet cannot conclude the write failed. Immediately creating a new order with a different UUID and retrying can create duplicate orders.

Typical mitigations combine stable **idempotency keys**, unique constraints/business identifiers, retryable writes where supported, and status checks by command ID. Retryable writes **do not replace** end-to-end idempotency across a business workflow spanning database writes, event emission, and external payment calls.

If a write was acknowledged by only one member prior to failover without sufficient durability, it may be rolled back after election. Thus never treat “the driver returned OK” as the sole criterion when designing invariants or confirming critical outcomes: define **write concern levels** aligned with API expectations.

## 7. Applying to Redis: Replication Does Not Create Strong Consistency

Redis provides keys and data structures well suited to caches, sessions, counters, and queues. In common primary–replica deployments, **replication is asynchronous**. A `SET` succeeding on the primary does not guarantee replicas received the change before the primary disconnects or fails over.

### 7.1. Cache vs. Authoritative Data Source

With Redis as a cache:

~~~text
GET product:42 -> data may be stale
                   |
                   v
       If miss/expired -> read canonical source
~~~

The application can tolerate brief cache lag, set TTLs and invalidation, and rebuild cache entries. Here, **availability of reading descriptive data** can take precedence over absolute freshness.

Conversely, using Redis for **authoritative inventory/balances** requires strict design around write boundaries, persistence, failovers, and write-loss consequences. `DECRBY` is atomic on a single Redis instance for one command, yet that **is not equivalent** to a linearizable/durable cross-replica transaction during partitions or failovers.

### 7.2. Redis Cluster During Network Splits

Redis Cluster partitions keys across hash slots and handles failover based on a majority of primary nodes. During partitions, a side lacking failover conditions can **stop serving certain operations** once it detects cluster state; the remaining side serves only slots/tasks meeting cluster rules. Exact behavior depends on cluster state, slot coverage, configuration, and fault-detection progress.

Therefore, labeling “Redis = AP, so both sides can always write” is **incorrect**. Nor does Redis Cluster gain global linearizability; asynchronous replication can still cause **loss of some ACKed writes** during failover under specific conditions.

### 7.3. `WAIT`/`WAITAOF` Help, Yet Are Not Consensus

Redis offers commands such as `WAIT` (waiting for replicas to acknowledge receipt up to a replication offset) and `WAITAOF` in supported versions (pertaining to AOF write acknowledgments). They improve certain operational guarantees, yet **do not turn asynchronous replication into a zero-write-loss consensus system** across all network/failover failures. Verify persistence modes and documentation for your deployed Redis server.

A prudent pattern: serve product descriptions from Redis, while **confirming orders and checking inventory** against an appropriate transactional/consistent source. Redis can hold temporary status tokens or pre-allocated quotas if allocation and reconciliation rules are explicitly designed.

## 8. Applying to Cassandra: Tunable Consistency Levels

Cassandra distributes partitions across replicas; the Java Driver lets you specify a **consistency level** per statement. This clearly illustrates **per-operation** selection, though you cannot flip one level and expect every desired CAP property automatically.

Suppose replication factor `RF = 3` within the target scope:

| Consistency Level | Simplified Meaning | Impact in a 2+1 Split |
| --- | --- | --- |
| `ONE` | One replica satisfies standard operation acknowledgment | Can proceed in many scenarios lacking quorum; stale reads/conflicts must be evaluated |
| `QUORUM` | Must satisfy a majority of replicas within the consistency scope | The 1-replica side cannot meet majority requirements; the 2-replica side can proceed if other conditions hold |
| `LOCAL_QUORUM` | Quorum within the configured local datacenter | Not identical to multi-DC global quorum; must know local DC and replica placement |
| `ALL` | Requires all relevant replicas to respond per operation semantics | Hard to keep available when any required replica is unreachable |

Note that this table describes **regular read/write acknowledgment conditions**, not proof of linearizability. Whether `ONE` reads stale data depends on the chosen replica and sync state; read/write timeouts leave uncertainty over how many replicas applied the write.

### 8.1. CQL and Java Driver: Explicit Consistency Selection

~~~sql
CREATE TABLE inventory_by_sku (
    sku        text PRIMARY KEY,
    available  bigint
);
~~~

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

// session: CqlSession configured with keyspace, DC, and lifecycle.
PreparedStatement readInventory = session.prepare(
    "SELECT available FROM inventory_by_sku WHERE sku = ?"
);

BoundStatement read = readInventory.bind("sku-42")
    .setConsistencyLevel(DefaultConsistencyLevel.QUORUM);

var row = session.execute(read).one();
if (row == null) {
    // No row in valid result.
} else {
    long quantity = row.getLong("available");
    // This result does not prove an inventory deduction decision
    // is linearizable against concurrent writes.
}
~~~

Raising `SELECT` alone to `QUORUM` **is insufficient** if the application still follows this pattern:

~~~text
Client A: reads available = 1
Client B: reads available = 1
Client A: writes available = 0
Client B: writes available = 0
=> two orders confirmed, even though final stored value is 0.
~~~

That is a *read–modify–write race*. You need a **conditional write** mechanism or properly designed resource-allocation rights.

### 8.2. Lightweight Transactions (LWT) Have Clear Scope

Cassandra supports `IF`/`IF NOT EXISTS` conditional operations via lightweight transactions for compare-and-set within supported boundaries:

~~~sql
UPDATE inventory_by_sku
SET available = 0
WHERE sku = 'sku-42'
IF available = 1;
~~~

Two buyers simultaneously try `1 -> 0`: at most one conditional write can apply in valid order if the system satisfies LWT consensus requirements. The other receives “not applied” and must re-read or report out-of-stock. If a partition prevents reaching consensus, the operation must **not be acknowledged as successful**.

In Java Driver 4.x, LWT outcomes are checked via the `[applied]` column; both regular consistency and serial consistency (`SERIAL`/`LOCAL_SERIAL`) must match topology and scope requirements. **LWT does not turn multiple partitions, tables, or Redis/MongoDB/Neo4j stores into one transaction**, and it adds latency, contention, and unavailability when consensus is unreachable.

Inventory accounting and retries must enforce idempotency. If the client loses the response after an LWT, the outcome remains **indeterminate to the client**; never issue a second order just because a retry returns a conflict. Use immutable operation IDs and business decision records to determine whether a reservation was already confirmed.

### 8.3. Timestamps, Convergence, and Stale Reads

Regular Cassandra writes rely on timestamps and storage-engine conflict resolution; data **converging after sync** does not guarantee concurrent writes have linearizable order. Clock skew and out-of-order updates can produce surprising behavior if the system relies on flawed timestamps.

Conditions like `R + W > RF` are tools for reasoning about **quorum overlap**, not a license to claim Cassandra `QUORUM` satisfies every invariant, read-your-writes need, or multi-key transaction. Design around concrete requirements, read and write consistency levels, LWT mechanisms, and partition testing.

## 9. Applying to Neo4j: Consensus Commits and Causal Reads

Neo4j organizes data as graphs; clustered deployments support multiple replicas and transaction coordination depending on version/edition. In cluster architectures with a **leader and consensus among primary/voting members** for commits, during a network split the side without quorum **cannot continue confirming certain writes** as if it held an independent valid leader.

The side retaining quorum can continue when cluster conditions are met; the minority side may still answer some reads from existing data without guaranteeing latest state. When leadership changes, the driver may need to rediscover/reroute and retry transactions per policy.

### 9.1. Bookmarks for Causal Relationships

A common product requirement is: after creating an `Order` node, the next read must **see the result of the user's own write**. This is a *causal consistency / read-your-writes* need, not “every read system-wide is linearizable”.

Neo4j Java Driver supports **bookmarks** to pass causal context across sessions/transactions per your driver version's API. With `neo4j://` routing, the driver targets eligible servers; bookmarks let readers require observing at least the relevant transaction progress, though readers may wait or fail if required replicas lag or the network is partitioned.

Boundary flow example:

~~~text
Create Order (write transaction)
       |
       v
Obtain bookmark / causal context
       |
       v
Read Order in another session, passing causal context
       |
       v
If replica has not caught up: wait / bounded retry / return error;
never silently return "Order does not exist" as a permanent conclusion.
~~~

Do not rely on `ORDER BY` or graph indexes to fix a replica that has not received a transaction. Indexes improve **lookup paths**, whereas bookmarks/transactions/routing govern **visibility guarantees for updates**.

### 9.2. Do Not Conclude “Neo4j Is Always CP on Every API”

Actual behavior depends on standalone vs. cluster, node roles, routing, transaction type, read mode, bookmarks, and Neo4j version. A lagging reader serving recommendation queries may meet product goals, while order writes must follow consensus. Always document **per-operation-path guarantees** rather than applying a single product-wide label.

## 10. Comparing Options from a Java Application Perspective

| Issue | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Primary replication mechanism to inspect | Replica set/sharding, primary election, write/read concerns | Async primary–replica, Sentinel/Cluster and slot failover | Per-partition replicas; consistency levels; LWT | Cluster transactions/leader/quorum, routing, causal bookmarks |
| When can reads be stale? | Secondary/read concern/routing allowing lag | Cache/replica lag, TTL, and invalidation | Un-synced replicas, CL, and topology | Follower/secondary or graph projection lagging |
| Writes when client group lacks coordination conditions | Can fail when no writable primary exists or majority write concern cannot be met | Depends on topology; Cluster may reject operations, async replicas risk write loss | Quorum/ALL CL or LWT may fail; ONE carries different trade-offs | Writes needing leader/consensus may be rejected or wait |
| Stronger guarantees to consider | Majority write concern, suitable readConcern, transactions within supported scope | Different source of truth, quotas/allocations, or external consensus | Quorum for certain goals, LWT for conditional updates within supported scope | Clustered transactions and bookmarks for read-your-writes |
| What not to infer | “Majority read = linearizable for every query” | “Primary ACK = all replicas durable” | “QUORUM is always linearizable for all rows and transactions” | “Bookmark gives global linearizability for all operations” |

**No table replaces compatibility matrices and real version documentation.** A Java service might use MongoDB as canonical source, Redis as cache, Cassandra for history reads, and Neo4j for relationships. In that setup **the entire cross-store pipeline** has synchronization lag; you cannot infer from a committed MongoDB transaction that results instantly appear in every projection.

### 10.1. Per-Operation CAP: Choosing via Business Invariants

| Need | Reasonable Behavior During Partition | Risk Accepted or Avoided |
| --- | --- | --- |
| View product description | Read existing cache/replica with freshness policy | Accepts stale data within defined bounds |
| Product recommendations | Return latest projection or fallback | May miss recent events; no monetary impact |
| View order history | May return lagged data with clear notice, or read canonical source if required | Avoids claiming “no order exists” when projection lags |
| Checkout last item | Require conditional decision at authoritative source; reject/wait without sufficient guarantees | Prevents overselling / split-brain |
| Transfers / balance updates | Never confirm if invariant and transaction identity cannot be maintained | Prevents double spending and uncompensable states |
| Telemetry ingestion | May buffer or ingest locally and reconcile later | Accepts lag/duplicates if pipeline handles them |

The key takeaway is that **“availability of a read page” does not imply “availability of every invariant-protected write”**. APIs can offer a *degraded read-only* mode during disconnects while clearly disclosing when results may be stale.

## 11. Designing Java Code When Outcomes Are Indeterminate

A common mistake is catching all exceptions and returning `false` or `Optional.empty()`. In distributed systems, **a write timeout does not prove the command failed to commit**: only the response message may have been lost. Retrying with a new command can execute the side effect twice.

### 11.1. Separating Business Outcomes from Infrastructure Errors

A reservation contract can be expressed clearly:

~~~java
import java.util.UUID;

record ReserveCommand(
    UUID operationId,  // Immutable idempotency key across retries.
    String sku,
    long quantity
) {}

sealed interface ReserveOutcome
    permits ReserveOutcome.Committed,
            ReserveOutcome.Rejected,
            ReserveOutcome.Indeterminate {

    record Committed(UUID operationId) implements ReserveOutcome {}

    record Rejected(String reason) implements ReserveOutcome {}

    // Client could not confirm whether the operation committed.
    record Indeterminate(UUID operationId) implements ReserveOutcome {}
}

interface InventoryGateway {
    // Implementation owns consistency boundaries and deduplication.
    ReserveOutcome reserve(ReserveCommand command);
    ReserveOutcome lookupDecision(UUID operationId);
}
~~~

`Indeterminate` is neither success nor out-of-stock rejection. It signals that the client **does not know the outcome with certainty**. The service can use `operationId` to look up the decision at the authoritative source or ask the caller to retry with **the same operation ID**, provided the backend enforces per-command idempotency.

Note: merely putting a UUID in a request **does not create idempotency**. The write store must record **the operation ID and business effect within an appropriate atomic/consistent boundary**, or use a workflow with explicit recovery and deduplication. If inventory deduction and operation ID persistence happen separately without coordination, “inventory deducted yet command ID missing” can still occur.

### 11.2. Do Not Automatically Retry Every Failure

| Result / Error | Can Retry? | Conditions |
| --- | --- | --- |
| Read timeout on read-only query | Yes, with deadline/backoff | Avoid excessive load amplification and verify consistency of alternate read |
| Write timeout | Only when idempotency is guaranteed or decision lookup exists | Command may already have been applied |
| Conflict from failed conditional write | Usually re-read and handle in business logic | Not an infrastructure error to retry endlessly |
| Insufficient quorum / no leader | Wait or reject per SLO | Continuous retries will not give a minority node quorum |
| Unauthorized / schema error | Do not retry automatically | Must fix permissions, configuration, or input data |
| Projection returns stale data | Fall back to canonical source or show stale per contract | Never report “cancelled”/“not found” solely due to lag |

Set appropriate **timeouts, overall deadlines, circuit breakers, and retry caps**. Retries at both driver and service layers can multiply actual attempts; know which layer owns retries. A failed client request may still be executing server-side after the client's deadline expired.

### 11.3. Fencing Tokens and Leases Alone Do Not Guarantee Exclusivity

In some designs, a Java service uses a Redis lock/lease so only one worker handles a critical job. If worker A holds the lease yet pauses too long, the lease expires and worker B acquires a new lease; A may wake up and **write late**. Thus:

~~~text
Worker A acquires lease #7 ---> pauses
Lease #7 expires
Worker B acquires lease #8 ---> writes new state
Worker A resumes --------------> writes stale state if target store ignores token
~~~

A **monotonically increasing fencing token**, **checked on write by the authoritative store**, prevents a stale lease holder from overwriting newer data. Checking the token only in Redis without forcing the target backend to reject old tokens is insufficient. Design safe token issuance under partition and failover conditions.

## 12. Combining Multiple NoSQL Stores: One Store's CAP Is Not Enough

Suppose a workflow runs:

~~~text
Java Order Service
    |
    +--> MongoDB: create order (authoritative source)
    |
    +--> Redis: cache OrderView
    |
    +--> Cassandra: orders_by_customer (read model)
    |
    +--> Neo4j: (:Customer)-[:PLACED]->(:Order)
~~~

A MongoDB transaction **does not automatically commit simultaneously** in Redis, Cassandra, and Neo4j. Even if each component has strong local guarantees, read state across stores can still diverge. Network partitions or event-pipeline backlogs widen that lag.

A common design uses **one decision source**, emits events reliably (e.g., transactional outbox where appropriate), updates projections via **idempotent consumers**, and supports replaying or rebuilding projections from canonical data.

### 12.1. Rules for User-Visible State

- After `POST /orders` succeeds, return `orderId` and commit decision from the authoritative source; do not require Cassandra/Neo4j to be synced unless the workflow promises it.
- If the history page reading Cassandra does not show the new order yet, display “syncing”, read the canonical source directly, or surface explicit freshness metadata.
- If Redis cache loses connectivity, do not infer MongoDB also lost data; fall back within load capacity and SLOs.
- If event publishing fails, never pretend projections updated; use outbox/retry/dead-letter and monitoring as designed.
- If the workflow has external side effects (payments, shipping), use sagas/compensation where appropriate and idempotency; **compensation** cannot always perfectly reverse external effects that already occurred.

In such systems, replace “pick CP or AP” with a more practical question: **“Which steps hold authority over non-violable invariants, which steps can accept lagged projections, and which steps must return Unknown when connectivity fails?”**

## 13. PACELC: Trade-Offs That Remain When the Network Is Healthy

CAP focuses on what cannot be guaranteed together **during network partitions**. In many systems, even when the network is healthy, there is still a trade-off between **latency** and **consistency**. The **PACELC** mnemonic states:

~~~text
If Partition (P):
    tradeoff Availability (A) vs Consistency (C)
Else (E):
    tradeoff Latency (L) vs Consistency (C)
~~~

For example, reading from a replica near the user lowers RTT yet may not see the latest write; waiting for quorum or reading primary can raise latency while strengthening certain guarantees. Depending on config and workload, **stronger read paths are not universally slower in absolute terms**, and local reads do not always guarantee availability during all outages.

PACELC is a **complementary mental framework**, not an absolute classification label for every product or formal proof of all protocols. Read service-level contracts and benchmark latency and failure modes on your concrete topology.

## 14. Controlled Testing of Network Partition Scenarios

Running unit tests with all nodes on one network is insufficient. To evaluate consistency decisions, run fault injection in a safe test environment with **realistic topologies**: MongoDB replica set, Redis Cluster/Sentinel, multi-replica Cassandra, or Neo4j cluster if the workload uses those features.

Test matrix:

| Scenario | What to Verify | Signs of Broken Design |
| --- | --- | --- |
| Healthy network, immediate write-then-read | Read-your-writes per contract and baseline latency | Returns stale data even though API promises read-after-write |
| Split 3-node cluster into 2+1 | Which side retains write authority; which rejects; detection time | Both sides confirm a write requiring exclusivity |
| Client connected to minority side | Which errors return; deadlines, retries, and failover | Returns `200` or `NotFound` instead of unavailable status |
| Lost response after commit | Retrying with the same `operationId` | Double writes or double charges |
| Concurrent writes to the same inventory unit | Do LWT/conditional writes/transactions block oversell? | Two clients both get “reserved last item” |
| Lagging read replica | MongoDB readConcern, Cassandra CL, Neo4j bookmark, or Redis cache policy | Fails to distinguish stale from non-existent |
| Network heals | Replicas converge, conflict resolution, repair/backfill | Data silently lost or projections permanently out of sync |
| Slow node rather than full outage | P99 latency, retry storms, circuit breakers | System cascades into overload due to chained waits/retries |
| Leader/primary switch after partition | Split-brain, rollbacks, lag, or routing errors | Application keeps sending writes to the old node |
| Cache and primary store separated | Fallbacks, stale thresholds, negative caching | Treats Redis miss as deleted order |

You can use network fault simulators like **Toxiproxy**, firewall rules, or test-environment fault injection. Never run network-cut or quorum-loss experiments in production without proper runbooks and authorization. Tests that only kill processes do not fully simulate nodes that **remain alive yet unreachable**.

### 14.1. What to Record in Tests

Per request, capture:

~~~text
operationId / correlationId
tenant / business type (without leaking sensitive data)
routed node or region
applied consistency/readConcern/writeConcern
startedAt, deadline, completedAt, latency
outcome: Found / Committed / Rejected / Indeterminate / Error
retry count, exception category
cluster state and partition start/end timestamps
~~~

Never put order UUIDs or high-cardinality tenant IDs into unbounded **metric labels**; store them in traces/logs under proper security and retention policies. Key metrics include **failed quorum requests**, election/failover duration, stale read rate, unknown commit outcomes, replica lag, p95/p99 latency, retry rate, conflict rate, and projection backlog.

In particular, measure **fault-detection lag**: before nodes recognize a split, some clients may observe varying response types. Do not draw conclusions solely from one second after enforcing a firewall rule.

## 15. Common Misconceptions About CAP

**“CAP means pick exactly two of three properties.”** For a system that actually faces partitions, you cannot configure away the effects of partitions. The C/A trade-off appears during incidents, per operation and guarantee.

**“C in CAP is the C in ACID.”** CAP's C means linearizability in the relevant model. ACID's C means transactions preserve database consistency constraints; they are not the same definition. A single-node ACID transaction system does not automatically provide linearizability for an entire distributed system.

**“Availability in CAP means always returning HTTP 200 in 50 ms.”** CAP defines no such latency bound; returning 200 on an indeterminate write also breaks the contract. Separate operation availability, operational latency, and outcome truthfulness.

**“All NoSQL is AP, all SQL is CP.”** False. Each product has its own deployment modes, consistency choices, transaction bounds, and failure behavior. MongoDB, Redis, Cassandra, and Neo4j all behave differently depending on topology and operation.

**“Cassandra QUORUM gives linearizability by default.”** Quorum overlap is one factor; it does not replace CAS/LWT and assumptions around concurrent write resolution.

**“Redis has replicas, so ACKed SETs cannot be lost.”** Asynchronous replication and failovers can lose writes in certain scenarios. Understand the true bounds of `WAIT` and persistence options.

**“After a partition heals, just take the latest timestamp.”** LWW can overwrite valid operations, lose data, or break invariants. Conflict resolution must match data/business semantics and projection recovery.

**“A client timeout means the write failed.”** The response may be lost after server commit. Never retry non-idempotent operations with a new ID before resolving outcome.

**“You get strong consistency just by setting a short cache TTL.”** TTL bounds normal cache lifetime without establishing commit/consensus boundaries with the canonical source. Never use caches for invariant decisions without proper coordination.

## 16. Applied Exercise and Self-Check Questions

An e-commerce system has:

- **MongoDB** storing canonical orders and committed order outcomes.
- **Redis** caching product display availability and shopping carts.
- **Cassandra** storing order events for customer history queries.
- **Neo4j** storing product and customer recommendation relationships.

When two datacenters lose connectivity with each other for 90 seconds, the goals are: users can still view product descriptions, inventory is never oversold, users who created an order do not wrongly get 404 if projections lag, and after recovery the system can reconcile all operations.

**Tasks:**

1. Identify the **authoritative source** for inventory and order decisions; which stores are only caches or projections. Explain why both sides cannot independently confirm orders for the last item.
2. Draw a partitioned read/write history demonstrating a linearizability violation if both sides keep returning success.
3. With an RF=3 cluster, compare `R=1, W=1` vs. `R=2, W=2` for availability; explain why this **still does not prove linearizability** for regular Cassandra operations.
4. Choose policies per API: `GET /products/{id}`, `POST /reservations`, `GET /orders/{id}`, `GET /recommendations`. State when to serve stale, when to wait, and when to reject.
5. Write a Java contract with `operationId`, `Committed`/`Rejected`/`Indeterminate` outcomes, and a re-query flow on write timeouts. Identify where the idempotency key lives alongside the business decision.
6. Describe a 2+1 partition experiment; measure write capability on each side, failover duration, indeterminate write counts, duplicates, and post-recovery projection sync lag.
7. Explain how to handle Redis caching `stock=1` after the authoritative source decremented to `0`; explain why confirming orders solely from Redis cache is wrong in this architecture.

A good answer does not blindly pick “every request must be available” or “every request must be strongly consistent”. It **identifies decision authority boundaries**, acceptable behavior during network splits, and how data recovers once the incident ends.

## 17. Principles to Remember

**CAP is not a product label; it is a boundary on guarantees when nodes cannot exchange messages.** For replicated data, clarify which operations demand linearizability/consensus, which accept stale state, and which outcomes must return “indeterminate” when the network fails.

With **MongoDB**, understand elections, majority write concerns, read concerns, and rollbacks; with **Redis**, understand asynchronous replication, caches, Cluster, and replica-ACK limits; with **Cassandra**, separate regular consistency levels from LWT; with **Neo4j**, understand consensus commits alongside bookmarks for causal reads. Finally, the **Java** application must cleanly separate `Committed`, `Rejected`, `NotFound`, `Stale`, and `Indeterminate`, enforce idempotency, and run controlled network-partition tests.

Sound design does not try to wish away network failures by promising “always consistent and always available”. It explicitly states **which invariants must never break, which services may degrade, and how data is verified or reconciled once connectivity returns**.
