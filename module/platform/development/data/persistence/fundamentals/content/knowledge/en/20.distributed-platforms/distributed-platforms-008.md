# Quorum Reads and Writes and the Limits That Must Be Verified

In the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a foundational question is: **when data is replicated across multiple nodes, how many nodes must acknowledge a write and how many must participate in a read for the system to meet consistency requirements?**

Some systems let applications choose acknowledgment thresholds based on **quorum**: an operation completes once valid responses arrive from a sufficiently large subset of replicas. The `N`, `R`, `W` model is very helpful for explaining trade-offs among latency, availability, and visibility of fresh data. However, **quorum set intersection is not an independent guarantee that read data is always the latest or that every write is atomic**. Outcomes also depend on how the replica group is defined, version ordering, concurrent write handling, timeouts, failover, whether the system uses consensus, and the specific product's policies.

For the Java persistence layer, understanding quorum helps choose suitable consistency levels for reads and writes, evaluate retries after indeterminate errors, bound the use of read caches/replicas, and build fault-simulation tests. This lesson first introduces **Dynamo-style tunable quorums**, then contrasts them with **majority quorums in consensus protocols** such as Raft. Numeric examples are conceptual models; in implementation, always verify against the actual database and driver contract.

## 1. What Does Having Multiple Replicas Mean?

Suppose the system stores order status for `order-101` on three nodes:

```text
            Key: order-101
       ┌─────────────────────┐
       │ Replica A: PENDING  │
       │ Replica B: PENDING  │
       │ Replica C: PENDING  │
       └─────────────────────┘
```

A request wants to change the order status to `CONFIRMED`. If the coordinator only needs node A to accept the record, the response may be quick, yet B and C may not yet have the update when a client reads right after. If the coordinator waits for more replicas, the chance a subsequent read hits the written copy improves, yet operations can slow down or fail when required replicas do not respond.

First determine **which replicas validly own the key**. In partitioned systems, each key can belong to a different replica group; the three machines in the diagram represent the group for **one key**, not necessarily a three-node limit for the whole cluster.

### 1.1. Core Terminology

| Term | Meaning | What not to equate it with |
| --- | --- | --- |
| **Replication factor `N`** | Number of replicas configured to hold copies of a key or partition | Total machines in the cluster |
| **Read quorum `R`** | Number of valid replica responses required to complete a read per policy | Merely the number of read requests sent |
| **Write quorum `W`** | Number of replicas that must acknowledge a write per policy before returning success | Number of copies permanently persisted on every replica |
| **Coordinator** | Node or component routing requests across replicas | Always a consensus-elected leader |
| **Consistency level** | Policy governing read/write acknowledgment conditions | Automatically linearizable consistency |
| **Replica lag** | Delay of a replica behind source-confirmed changes | Something unique to SQL read replicas |
| **Quorum intersection** | Two sufficiently large replica subsets sharing at least one common member | Guarantee that the returned copy is necessarily the right version |

In real systems, read "ACK" carefully: confirming receipt in memory, durable log append, state-machine application, or consensus commit **are not the same promise**.

## 2. The Mathematics of Read and Write Quorums

For a key with **the same fixed and valid set of `N` replicas**, if a write gathers confirmations from a set of `W` replicas and a read gathers responses from a set of `R` replicas, then:

\[
R + W > N
\]

guarantees **the two sets share at least one common member**, by set-size addition. This is an intersection property independent of which specific replicas respond fastest.

### 2.1. Why Does This Set Condition Hold?

Let \(S_W\) be the replica set acknowledging the write and \(S_R\) be the replica set answering the read, both subsets of \(S\) where \(|S| = N\). Then:

\[
|S_W \cap S_R| \geq |S_W| + |S_R| - N = W + R - N.
\]

If \(W + R > N\), the right side is at least 1, so two completely disjoint sets cannot be chosen. If \(W + R \leq N\), they still **can** overlap, yet intersection is not guaranteed by set size alone.

Example `N=3`, `W=2`, `R=2`:

```text
Replica:       A      B      C
Write ACK:     ✓      ✓      -
Read ACK:      -      ✓      ✓
Intersection:         B
```

Read and write share at least replica B **if both use the same A/B/C group** and responses correspond to the relevant data generations.

```mermaid
flowchart LR
    W["Write quorum W={A,B}"] --> I["Intersection B"]
    R["Read quorum R={B,C}"] --> I
    I --> V["Opportunity to observe info from the write"]
    V --> C["Still requires version-selection / conflict rules"]
```

### 2.2. What About `W + W > N`?

When wanting **any two write quorums to intersect**, the matching condition is:

\[
2W > N.
\]

With `N=3, W=2`, any two two-member write sets cannot be disjoint. However, write intersection **does not automatically turn two concurrent updates into an atomic read-modify-write**. To prevent lost updates or control conflicts, the system still needs serial ordering, compare-and-set, proper locking, or consensus protocols depending on data needs.

### 2.3. Sample Configurations

| `N` | `R` | `W` | `R+W>N`? | Key characteristics |
| ---: | ---: | ---: | :---: | --- |
| 3 | 1 | 1 | No | Read/write wait on few replicas; risk of returning stale copies without extra guarantees |
| 3 | 2 | 2 | Yes | Read/write sets intersect; often called a balanced quorum |
| 3 | 3 | 1 | Yes | Writes complete more easily; reads require all replicas |
| 3 | 1 | 3 | Yes | Reads can be faster; writes require all replicas |
| 5 | 3 | 3 | Yes | Size-3 quorums intersect within a 5-node group |
| 5 | 2 | 3 | No | Two sets may be disjoint |
| 5 | 4 | 2 | Yes | Reads require more responses; writes require fewer |

These rows describe set conditions **under a fixed replica set**. They do not directly predict p99 latency, failover behavior, power-loss durability, or a specific database's behavior.

## 3. What Quorum Can Guarantee, and What It Cannot Guarantee Alone

Suppose a write `x = 20` is reported successful by the coordinator after `W` replicas confirm. A read across `R` replicas starts **after** that point. When `R+W>N`, one replica participated in both. This provides a basis for the read mechanism to **observe or deduce** the latest written record.

To turn intersection into a correct result, at least these assumptions must hold:

1. **Same meaningful replica set for the key:** no membership change causes the two quorums to draw from disjoint groups.
2. **Write ACK corresponds to a valid version:** replicas saved/retained required data without confirming before the durability level the application expects.
3. **Read coordinator retrieves and resolves version metadata properly:** does not discard the newer version merely because a stale replica answered faster.
4. **Concurrent writes have clear arbitration rules:** the system may preserve conflicting versions, use timestamps, or ask clients to resolve; simply picking "largest version" fails if version definition is flawed.
5. **No unprotected out-of-model faults:** e.g., disks ignoring flush, untrusted clocks, partitions, or uncoordinated reconfiguration events.
6. **Consistency scope is well defined:** single key, multi-key, transaction, or conditional operation; never extrapolate single-key guarantees to cluster-wide atomicity.

**Safe statement:** `R+W>N` is a **useful intersection condition**. It is not complete proof of **linearizability**, **serializability**, **read-your-writes**, or **exactly-once** unless the system proves mechanisms enforcing those guarantees.

### 3.1. Intersecting Yet Reading the Wrong Version

Suppose two writers update the same key nearly concurrently:

```text
Writer A: x = 10
Writer B: x = 20
```

If conflict resolution uses *last-write-wins* (LWW) with sender machine timestamps, clock skew can make the **business-older** write carry a larger timestamp and win. Even though the read quorum hits a replica holding both candidates, LWW still loses an intended business update.

If the system uses vector clocks/version vectors and returns **siblings**, the client must merge or flag conflicts per domain semantics. If it picks one by an unsuitable order, "intersecting" does not guarantee "reading the client's intended final write."

### 3.2. Intersecting Without Multi-Key Transactions

`orders:101` may live on a different replica set than `inventory:101`. Even if both keys use `R=2/W=2/N=3`, a reader can still observe the new order status alongside old inventory unless updates sit inside an appropriate multi-key transaction protocol.

**Per-key quorums do not automatically provide multi-key ACID transactions.** To commit or roll back together, verify which multi-record/cross-partition transactions and isolation levels the DB supports, at what cost, and where coordination boundaries lie.

## 4. Strict Quorum vs. Sloppy Quorum: Same Numbers, Different Guarantees

In Section 2's mathematical argument, `N` is a **designated replica set** for the key. A **strict quorum** counts confirmations only from valid members of that set. Some Dynamo-family systems also permit a **sloppy quorum** to raise write availability when intended replicas are unreachable: the coordinator temporarily writes to another node outside the preferred owner group, sometimes paired with **hinted handoff** to forward the copy when the home node recovers.

These two models must never be conflated.

### 4.1. Counterexample: Intersection Broken by Substitute Replicas

Suppose home replicas for a key are `A`, `B`, `C`, with `N=3`, `W=2`, `R=2`.

```text
Home replicas:       A     B     C
Fallback replica:                      D

At write time:       A     -     -     D
                     ✓                 ✓

At read time:        -     B     C     -
                           ✓     ✓
```

If the system counts D toward the two write ACKs while a subsequent read hits only B and C, **write set W={A,D} and read set R={B,C} do not intersect**, even though arithmetically `R+W=4>3`. The proof failed because its assumption broke: the set used for W **is no longer a subset of the same three home replicas**.

```mermaid
flowchart TB
    K["Key K: home replicas A, B, C"] --> WA["Writes to A + D"]
    K --> RB["Reads from B + C"]
    WA --> P["Sloppy quorum counts D outside home set"]
    RB --> P
    P --> X["No guaranteed W and R intersection"]
    X --> H["Hinted handoff / read repair may converge later"]
```

Not every system configured with "QUORUM" uses sloppy quorums, and not every system with hinted handoff counts hinted replicas the same way. Read the exact contract: **which replicas count toward ACK**, whether substitutes are allowed when nodes are down, and whether reads consult those substitutes.

### 4.2. Hinted Handoff Is a Recovery Mechanism, Not Consistency Magic

A **hint** typically records an update missed by a temporarily down replica to replay later. It helps convergence once the node returns, yet verify:

- Are hints persisted durably, for how long, and on which nodes?
- When the replica recovers, are hints replayed in order with error/duplicate detection?
- If the hint-holding node dies before handoff, what other mechanism repairs data?
- Does the system run **anti-entropy repair** or read repair to catch long-lived divergence?
- If a replica stays down past hint/tombstone retention, how is it rebuilt?

A system that merely "periodically re-syncs" does not offer the same guarantees as one with fully specified **durability, recovery, and convergence**.

### 4.3. Membership Changes Also Require Intersection Over Time

Even without sloppy quorums, shard moves, replication-factor edits, adding/removing nodes, or failovers can shift the replica group. For example, at write time the key belonged to `{A,B,C}`, yet at read time configuration shifted to `{D,E,F}`. Without proper data migration and membership coordination, `R+W>N` within each group cannot guarantee data moved to the new group.

**Crucially:** intersection must be evaluated **across consecutive configurations**, not just within a static one. Consensus systems have dedicated membership change protocols (such as joint consensus or configuration-transition quorum rules); Dynamo-style systems use different migration/repair strategies. Never assume they behave alike.

## 5. How Must Quorum Reads Pick Versions?

Suppose `R=2` and the reader receives:

```text
Replica A: value=PENDING, version=v7
Replica B: value=CONFIRMED, version=v8
```

If `v8` is newer **under a DB-guaranteed ordering mechanism**, the reader can return `v8` and schedule repair for replica A. Yet "pick the higher version" holds only when the **version** definition is proven:

| Versioning approach | What it achieves | Limits |
| --- | --- | --- |
| Leader-incremented sequence / shared log | Establishes order on a leader-coordinated stream | Must handle leader changes, terms, and commit indexes per protocol |
| Conditional incrementing version per key | Detects write conflicts against stale versions per contract | Without writer coordination, concurrent writers may pick colliding versions |
| Lamport timestamp | Provides logical order respecting tracked causality | Does not automatically establish real-time "last write" total order outside the model |
| Vector clock / version vector | Detects **concurrent** versions lacking causal ancestry | Requires merge/sibling resolution policy; metadata grows with actor count |
| Physical clock timestamp, LWW | Simple for overwrite-tolerant data | Clock skew, concurrent updates, and lost write intents |
| CRDT with valid merge | Certain data types converge regardless of arrival order | Valid only for structures/operations with CRDT properties; never apply arbitrarily to money transfers |

### 5.1. LWW Can Lose Valid Updates

Suppose host A's clock runs one minute ahead of host B's:

```text
Real time T1: A writes status PENDING with timestamp 10:01
Real time T2: B (after T1) writes CONFIRMED with timestamp 10:00
```

If the system picks the highest host-supplied timestamp, `PENDING` from T1 beats `CONFIRMED` from T2, reversing reality. Some databases use coordinator timestamps, logical clocks, or other protocols to curb risk; always inspect **which order** is truly guaranteed.

A domain rule like `PENDING → CONFIRMED → SHIPPED` may disallow backward transitions. Quorum reads picking the highest timestamp are insufficient; you need **conditional updates/CAS or conflict-controlled state machines**, depending on the database API.

### 5.2. Read Repair and Anti-Entropy Do Not Mean Reads Are Always Fresh

A system can detect A holding `v7` while B holds `v8` and repair A during or after the read. Verify:

- Does read repair run synchronously before responding or asynchronously afterward?
- Does a read touch only `R` replicas, or also run background checks on others?
- If a newer version sits on a replica outside `R`, can the algorithm discover it?
- Does repair preserve tombstones/deletes, handle conflicts, and maintain versions?
- If repair repeatedly fails, is there periodic anti-entropy and a backlog metric?

**A successful quorum read** may only mean enough replicas answered per policy; it does not prove all `N` replicas converged before the client received the value.

### 5.3. Deletes Require Tombstones and Garbage-Collection Rules

In asynchronously replicated systems, deleting a key on one replica and erasing all traces immediately is dangerous: an offline replica returning with the old value can **resurrect deleted data**.

Many designs use **tombstones**: versioned/timestamped deletion markers propagated and retained long enough for lagging replicas to learn of the delete. Key questions:

- How are tombstones quorum-written, read, and merged?
- Is tombstone retention longer than the maximum allowed replica offline window?
- What repair must complete before purging tombstones?
- Is there a rebuild/reset mechanism for replicas offline too long?

Never shorten tombstone/GC retention merely because storage grows without understanding **deleted-data resurrection** risk.

## 6. Changing `R` and `W` Affects Latency, Availability, and Load

A quorum operation waits for enough policy-compliant responses, so latency is typically governed by the **slowest among the fastest R/W responses required**, network paths, and replica storage performance.

Raising `W` can increase write cost/latency and make writes fail more readily when replicas lag. Raising `R` can raise read latency and read work, especially when merging versions. Do not assume a simple linear relationship: coordinators may fan out in parallel, return early upon enough ACKs, use speculative reads, or apply other optimizations.

### 6.1. What Happens When a Replica Dies?

Under **strict quorum** on the same `N=3` home replicas:

| Configuration | If 1 replica is unavailable | If only 1 replica remains |
| --- | --- | --- |
| `R=1`, `W=1` | Reads and writes can succeed on remaining replicas per DB rules | ACK counts can succeed; freshness/durability must be assessed |
| `R=2`, `W=2` | Still completes across the 2 remaining replicas | Neither read nor write quorum met |
| `R=3`, `W=1` | Writes can succeed; reads need 3 replicas and fail | Only writes meet ACK count |
| `R=1`, `W=3` | Reads can succeed; writes miss 3 ACKs | Only reads meet ACK count |

This evaluates **response-count sufficiency**, not a guarantee every request succeeds: requests may still fail from leader/metadata unavailability, timeouts, locks, load limits, or lost consensus quorum.

### 6.2. Network Partitions

Suppose a 3-replica cluster splits into `{A,B}` and `{C}`:

```mermaid
flowchart LR
    subgraph P1["Side with 2 replicas"]
        A["A"]
        B["B"]
    end
    subgraph P2["Side with 1 replica"]
        C["C"]
    end
    A <--> B
```

With strict `R=2/W=2`, `{A,B}` can gather enough responses for both reads and writes, whereas `{C}` cannot. With `R=1/W=1`, both sides can accept operations **if the system allows independent operation**, creating conflicts to reconcile once the network heals.

Never claim "picking a quorum solves CAP." Under a network partition, the system must decide **which operations block/reject**, whether isolated writes are allowed, whether leaders/consensus fence old writers, and how data converges.

### 6.3. Choosing Quorums by Failure Domain

If two replicas sit on the same rack or zone, receiving `W=2` may not survive losing that entire zone. Verify:

- Across which **failure domains** replicas are placed: node, rack, zone, region.
- Whether ACKs from distinct zones are enforced by **explicit policy**.
- Whether `LOCAL_QUORUM` writes suffice for recovery when **an entire region is lost**.
- Whether read/write policies auto-failover to another region and the latency trade-off.

**Confirmations from multiple replicas are part of durability**, yet confirmations from nodes sharing power or network links do not equal confirmations across independent failure domains.

## 7. Consensus Majority Quorums Differ from Dynamo-Style `R/W`

The word "quorum" also appears in consensus protocols like **Paxos** or **Raft**, yet `R+W>N` logic from a key-value model cannot be copied verbatim to every consensus database.

### 7.1. Raft: Quorums Decide Log Order

Conceptually, a **Raft group** has a leader, followers, and an ordered log of numbered entries. The leader accepts write proposals and replicates entries across members; under Raft rules, an entry from the current term is committed once it reaches the appropriate majority, which by protocol rule also commits preceding entries. Leaders must obey **terms, log matching, election restrictions, and commit rules**; merely counting ACKs without enforcing these rules is insufficient.

```mermaid
sequenceDiagram
    participant Client as Java Client
    participant Leader as Raft Leader A
    participant B as Follower B
    participant C as Follower C
    Client->>Leader: Propose update x=20
    Leader->>B: AppendEntries(index=42, term=t)
    Leader->>C: AppendEntries(index=42, term=t)
    B-->>Leader: ACK append
    Note over Leader,B: A and B form 2/3 majority
    Leader->>Leader: Entry meets Raft commit rule
    Leader-->>Client: Commit acknowledged
    Note over C: C can catch up later
```

This is simplified: `ACK append` does not equal `commit` without Raft's **term/commit index** rules. Durability promises also depend on how the implementation persists and syncs logs, not just replication counts.

With a three-member Raft group, **majority = 2**. Any two majorities intersect, helping protect leader election and log ordering invariants across leader transitions provided the full protocol is obeyed. That intersection participates in **a complete consensus rule set**, not just "read 2 nodes, write 2 nodes, pick the newest value."

### 7.2. Linearizable Reads from a Consensus System

A write committed by majority **does not automatically make every follower return the latest result**. Followers can lag in applying logs or learning the new commit index.

To provide **linearizable reads**, implementations typically verify the leader is still valid and knows all committed writes affecting the read, such as:

- The leader confirming leadership via quorum/read-index and reading once its state machine applies up to the commit index.
- A leader lease proven safe under timing/clock assumptions the system genuinely satisfies.
- Read barriers or database-specific consensus read protocols.

Reading directly from a follower without freshness checks can yield **stale reads**, even though prior writers got majority success. Never infer that "Raft uses quorum so every node linearizes reads."

### 7.3. Comparison Table

| Aspect | Dynamo-style read/write quorum (tunable model) | Majority quorum in Raft/Paxos |
| --- | --- | --- |
| Primary coordination unit | Replicas of a key/partition, per architecture | A group of members executing a consensus protocol |
| Typical goal | Tune read/write ACKs, availability, and convergence | Agree on one ordered log/decision across members |
| Intersection reasoning | `R+W>N` on the same replica set | Vote/accept/commit quorums must intersect per protocol rules |
| Concurrent writes | May keep siblings, LWW, merges, CRDTs, or separate CAS | Log/ballot/term and state machine decide group order |
| Latest reads | Depends on versions, coordinator, topology, read repair, API | Depends on linearizable read / read-index / lease implementation |
| Membership changes | Replica migration, repair, version coordination | Reconfiguration protocol enforcing intersection across configs |
| Multi-key guarantees | Not built in | One ordered log within a group; **cross-shard** transactions still need extra protocols |

Not every system falls cleanly into one column. Some databases combine quorum replication with **lightweight transactions / Paxos** for conditional operations; others layer distributed transactions over multiple Raft groups. Identify **which API uses which mechanism** before claiming consistency properties.

### 7.4. `R+W>N` Does Not Replace CAS

Suppose balance is 100. Two writers concurrently read 100, each computes "new balance 70" for a 30 deduction. Both write `70` and receive quorum ACKs, yet the right result of **two independent 30 deductions** is 40. Replica intersection does not fix business races:

```text
Client A: READ balance=100 → WRITE balance=70
Client B: READ balance=100 → WRITE balance=70
Result: 70, one deduction was lost
```

To prevent this, use a **conditional/atomic update** at the authoritative data source:

```sql
-- SQL example in a DB with suitable transactions/atomic updates:
UPDATE accounts
   SET balance = balance - 30
 WHERE id = 101
   AND balance >= 30;
```

For distributed key-value databases without SQL like this, inspect their **compare-and-set / conditional write / transaction** APIs and accompanying consistency guarantees. Never substitute raising consistency level from `ONE` to `QUORUM` for concurrency control.

## 8. Read Session Guarantees to State Explicitly

Different consistency terms are frequently lumped into "strong consistency," leading learners to think picking a quorum finishes the job.

### 8.1. Linearizability

**Linearizability** requires every operation to appear to occur atomically at one point between its start and end, respecting **real-time order**: if write A completed before read B started, B cannot return a pre-A result in a valid sequential history for that object.

This is a property of **operation histories and protocols**, not just response set sizes. `R+W>N` can be a building block in a sufficiently strict linearizable design, yet does not magically make an LWW/sloppy-quorum store linearizable.

### 8.2. Read-Your-Writes

After a client receives confirmation of writing `order.status=CONFIRMED`, subsequent reads by that same client must not revert to `PENDING` if the product promises **read-your-writes**. Some systems provide session tokens, monotonic versions, or replica catch-up waits; others require reading from leader/primary.

Even with mathematically intersecting quorums, read-your-writes can fail if:

- The write actually used a sloppy quorum outside the reading replicas.
- Failover/reconfiguration routed requests to an unconverged group.
- Reads used a lower consistency level or local caches/replicas outside the guarantee.
- The resolver picked an older version due to timestamp/conflict semantics.

### 8.3. Monotonic Reads

If a client saw version `v8` at T1, it should not see `v7` at T2 in a session **requiring monotonic reads**. This does not hold automatically when a load balancer alternates across nodes with varying replication lag.

One technique is having the client carry a **minimum observed version** and requiring subsequent reads to satisfy at least that floor; if a replica lags, wait, switch to a qualified source, or fail cleanly—**never silently return `v7`**.

### 8.4. Consistent Prefix, Causal Consistency, and Eventual Consistency

- **Consistent prefix:** never observe an event sequence that omits required predecessors in a defined order.
- **Causal consistency:** if operation B causally depends on A, observers cannot see B without A under the contract.
- **Eventual consistency:** once updates stop and synchronization runs per system assumptions, copies eventually converge; no fixed upper time bound follows from the definition alone.

`R/W` are **acknowledgment parameters**, while the terms above are **behavioral contracts**. Never assume picking `LOCAL_QUORUM` in one region implies cross-region read-your-writes, or that eventual consistency excuses permanently missing data in a steady cluster.

### 8.5. Distinguishing Consistency from Durability

A write can be ACKed by multiple replicas and still be lost if ACKs only confirmed RAM writes and all replicas lost power before durable flushing. Conversely, data may be durable on one replica while readers on another cannot see it yet.

| Property | Specific question to verify |
| --- | --- |
| **Durability** | After promised failure modes, can acknowledged writes still be recovered? |
| **Visibility** | When can reads on other nodes/regions observe the write? |
| **Ordering** | How are concurrent reads and writes ordered? |
| **Atomicity** | How many keys/tables/resources commit or roll back together? |
| **Session guarantees** | Does a client see its own writes without going backward? |
| **Availability** | Under which failure types does the system keep answering which operations? |

These properties are related yet require **separate** tests and documentation.

## 9. Quorum Reads and Writes Across Multiple Data Regions

In multi-datacenter/multi-region systems, a consistency level may require quorum only **within the current region**, while cross-region replication proceeds **asynchronously**.

Example model:

```text
Region A: A1 A2 A3        Region B: B1 B2 B3
          local quorum              local quorum

Client A WRITE LOCAL_QUORUM in Region A → A1, A2 confirmed
Replication to Region B not yet complete
Client B READ LOCAL_QUORUM in Region B → may see stale version
```

For **cross-region** visibility guarantees, understand cluster/region-wide consistency levels, WAN network costs, and conflict coordination. Choosing "quorum" per **individual** region does not force an intersection between a quorum in Region A and a quorum in Region B.

### 9.1. Product Boundaries to Verify

Names like `ONE`, `QUORUM`, `LOCAL_QUORUM`, `ALL`, and `LINEARIZABLE` are not a standardized API across all databases. A system may:

- Expose separate consistency levels for reads and writes.
- Allow selection only per operation/table/transaction, or fix them globally.
- Scope quorums to replicas within one region rather than the entire cluster.
- Use bounded-staleness follower reads or require read timestamps.
- Commit via consensus leader without exposing Dynamo-style R/W knobs to clients.

**Never take a configuration string from one product and assume identical guarantees in another.** In this curriculum, `N/R/W` math helps learners ask the right questions; the implementation's contract remains decisive.

## 10. Designing Java Persistence Boundaries: Clear Policies Without Leaking Driver Details

A Java repository should express **the use case's consistency intent** rather than forcing business layers to guess what a driver's consistency enum means. Different read APIs have different requirements:

```text
GET /catalog/items:
    tolerates stale data within a clear SLA

GET /orders/{id}/status after status-change POST:
    needs at least the just-acknowledged written version

POST /accounts/{id}/withdraw:
    needs conditional write and balance invariants;
    must never decide solely from cache or quorum read
```

Illustrative adapter design using internal domain types:

```java
import java.util.Optional;
import java.util.UUID;

public interface ReplicatedOrderStore {
    enum ReadMode {
        EVENTUAL,
        QUORUM,
        VERIFIED_FRESH
    }

    enum WriteOutcome {
        APPLIED,
        VERSION_CONFLICT,
        UNKNOWN
    }

    record OrderSnapshot(
        UUID orderId,
        String status,
        long version
    ) {}

    record ChangeOrderCommand(
        UUID requestId,
        UUID orderId,
        long expectedVersion,
        String newStatus
    ) {}

    record WriteResult(
        WriteOutcome outcome,
        Optional<Long> version
    ) {}

    OrderSnapshot read(UUID orderId, ReadMode mode);

    WriteResult compareAndSet(ChangeOrderCommand command);

    Optional<WriteResult> findResultByRequestId(UUID requestId);
}
```

This is an **illustrative application contract**, not a built-in JDBC/NoSQL driver API. The adapter must clarify:

- Which backend mechanism `QUORUM` maps to; is it supported across all topologies?
- Does `VERIFIED_FRESH` actually verify freshness on a leader/primary or via a contractual token/version? **Never silently map it to a `ONE` read.**
- Is `compareAndSet` genuinely atomic at the authoritative store, or just a separate `READ` followed by `WRITE`?
- `UNKNOWN` is returned when the client cannot determine the outcome and **must never be treated as a rollback**.
- Is `findResultByRequestId` backed by a **durable idempotency record** created atomically with the change? If the backend lacks this, design a workflow with documented guarantees.

### 10.1. Reads Must Not Regress After a Write

If a service receives version `v17` from an acknowledged write, it can require subsequent reads to meet at least that floor:

```java
public final class OrderQueries {
    private final ReplicatedOrderStore store;

    public OrderQueries(ReplicatedOrderStore store) {
        this.store = store;
    }

    public ReplicatedOrderStore.OrderSnapshot readAtLeast(
            UUID orderId, long minVersion) {
        var snapshot = store.read(
            orderId,
            ReplicatedOrderStore.ReadMode.QUORUM
        );
        if (snapshot.version() >= minVersion) {
            return snapshot;
        }

        var fresh = store.read(
            orderId,
            ReplicatedOrderStore.ReadMode.VERIFIED_FRESH
        );
        if (fresh.version() < minVersion) {
            throw new IllegalStateException(
                "Minimum committed version is not visible"
            );
        }
        return fresh;
    }
}
```

This code assumes `version` **increases monotonically with commits on the same order**, and the backend **truly provides a `VERIFIED_FRESH` path**. Otherwise the adapter must fail explicitly or throw a transient error; **never silently return stale data to chase availability at all costs** when read-your-writes is required.

This model does not replace authorization/tenant isolation. A record at the right version belonging to another tenant must still be denied. If a cache sits in front of the adapter, the cache must honor `minVersion` and preserve freshness guarantees.

### 10.2. Conditional Writes Need More Than an Optional `QUORUM`

To transition an order from `PENDING` to `CONFIRMED`, business logic can:

1. Read the current record from a source reliable enough for the action.
2. Validate transition conditions.
3. Send a **conditional write** with `expectedVersion` or status predicate.
4. Handle `APPLIED`, `VERSION_CONFLICT`, or `UNKNOWN` per contract.
5. On conflict, reload and decide per domain; on unknown, **reconcile by request ID** before retrying.

If the backend lacks atomic CAS, wrapping two `READ`/`WRITE` calls inside a Java method named `compareAndSet` **does not create CAS**. Only implement this API with concrete proof from the database or coordinator guarantees.

### 10.3. `@Transactional` Does Not Merge Multiple Quorum Writes into One Transaction

In Spring/JDBC, `@Transactional` governs resources coordinated by a transaction manager. It does not turn:

```java
@Transactional
public void placeOrder() {
    orderNoSqlGateway.writeOrder(...);
    inventoryOtherClusterGateway.reserve(...);
}
```

into an atomic transaction spanning two clusters or storage engines. Each gateway acknowledges its own quorum and fails independently. For cross-system atomicity, use a genuinely supported distributed transaction mechanism or a workflow/saga with compensation and idempotency. Never invoke `R+W>N` to argue two separate systems commit atomically.

### 10.4. Timeouts Are Part of the API Contract

Instead of letting adapters retry infinitely, specify:

| Bound | Question to answer |
| --- | --- |
| Connect timeout | How long to wait to establish a connection before giving up? |
| Per-attempt timeout | What is the limit for each attempt to a replica/coordinator? |
| Overall deadline | How fast must the entire use case respond? |
| Retry budget | How many attempts, with what backoff/jitter? |
| Hedge/speculative reads | Do they amplify load or hit stale replicas? |
| Quorum unavailability | Return transient error, fail over regions, or allow consistency downgrade? |

Dropping consistency from `QUORUM` to `ONE` just to "return in time" **alters the business contract**, not merely a timeout tweak. Only allow it on endpoints whose contract explicitly permits that staleness.

## 11. Timeouts and Lost ACKs: A Write May Not Have Failed

Suppose the Java application sends an order status update through a coordinator:

```mermaid
sequenceDiagram
    participant Client as Java Client
    participant Coord as Coordinator
    participant A as Replica A
    participant B as Replica B
    Client->>Coord: WRITE order=CONFIRMED
    Coord->>A: Replicate update
    Coord->>B: Replicate update
    A-->>Coord: ACK
    B-->>Coord: ACK
    Note over Coord: Reached W=2 per policy
    Coord--xClient: ACK response lost
    Note over Client: Timeout; outcome uncertain
```

The client sees a timeout, yet the coordinator may have met quorum and confirmed the write per policy before the connection broke. Conversely, the coordinator may never have reached quorum. Therefore:

> **A timeout is not proof the write did not happen.** State must be verified via an authoritative mechanism and durable operation ID, not inferred from exception type alone.

### 11.1. Why Can Retries Execute an Operation Twice?

For a pure `PUT key=value`, resending can be idempotent **for the primary value**, yet not necessarily for all side effects (versions, events, timestamps, audits, TTLs).

For `INCREMENT balance + 100`, `DECREMENT stock - 1`, money transfers, or event publishing, retries can execute a second time. Check what scope of idempotency tokens, transaction IDs, or conditional writes **durably persisted with the change** the backend supports. Without native support, the application must implement deduplication or state workflows.

```text
Client sends operation_id=op-123: deduct 1 item
Coordinator processes successfully, then ACK drops
Client retries with operation_id=op-123
System checks durable operation_id:
    already processed → return saved result
    unprocessed and eligible → execute once
```

Key requirement: **persisting the processed marker** and **deducting inventory** must share an atomic boundary or duplicate-blocking protocol. Simply generating a UUID on the client does not prevent duplicates if two requests with the same UUID can write concurrently.

### 11.2. How Quorum Timeouts Differ from Commit Uncertainty

A system may define an operation as **acknowledged** only after quorum, yet if the request times out at the coordinator, changes may still have reached some replicas. Later, as coordinators or repairs run, state may continue converging.

In consensus systems, an entry may have reached quorum and committed while the client lost the ACK; or an entry may be accepted though uncommitted and later resolved across failover by log rules. In Dynamo-style systems, some replicas may retain data even when the coordinator reports a write timeout.

**What to verify:** does a write timeout mean "failed to collect required ACKs in time," "rolled back," or "no data written anywhere"? Most distributed storage APIs **do not guarantee rolling back every replica merely because the coordinator timed out**; verify against the specific database's documentation and tests.

### 11.3. Retries Must Not Cause Query Storms

An overloaded DB responds slowly, timing out thousands of clients that immediately retry together. Those retries add load, slowing the DB further:

```text
Slow replicas → timeouts → many concurrent retries
       ↑                         |
       └── increases replica load ┘
```

Mitigations include **total attempt caps**, exponential backoff with jitter, whole-request deadlines, circuit breakers/bulkheads where suitable, and retry-rate monitoring. A gateway and a Java driver both retrying independently can multiply calls; budget **retries across all layers**.

Never auto-retry writes with side effects on unknown outcomes without idempotency/reconciliation. If a read requires freshness and misses quorum, downgrading to `ONE` is valid only when callers **explicitly accept lower consistency**.

## 12. Verifying Quorums with Real Failure Scenarios

The math `R+W>N` can be checked on paper, yet **guarantees of a live system** require tests using the real backend, driver configuration, topology, and assumed fault classes. A test running one write and one read while all nodes are healthy reveals almost none of a quorum's limits.

### 12.1. Define the Contract Before Testing

Before running tests, record:

| Property | Questions to answer |
| --- | --- |
| Key scope | Single key, one partition, multi-key, or cross-shard transaction? |
| Replica set | Which home replicas make up `N`, and does membership change on failover? |
| Policy | Are `R` and `W` fixed counts, majorities, or intra-region `LOCAL_*`? |
| ACK | Where did the replica save data, and what durability is promised on ACK? |
| Reader | Which replicas does the coordinator read from, using what version/merge rule? |
| Freshness | Is the contract eventual, read-your-writes, monotonic, or linearizable? |
| Concurrent writes | Are CAS/LWT, siblings, LWW, or conflict handlers used? |
| Network partition | How is the non-quorum side rejected; are fallbacks/sloppy quorums used? |
| Repair | Do hinted handoff, read repair, and anti-entropy have deadlines or only best-effort? |
| Failover | Can replica membership change; is the old leader fenced before the new leader writes? |
| Timeouts | What errors do read/write timeouts return; can write state be inferred? |

**A specification like "N=3, R=2, W=2" is insufficient to sign an SLA** without answering these questions.

### 12.2. Fault-Injection Matrix

| Scenario | How to inject fault in isolated environment | What to observe |
| --- | --- | --- |
| One replica unresponsive | Disconnect one node from a group of three | Strict `R=2/W=2` keeps running across the remaining two; measure latency |
| Only one replica left | Disconnect two of three nodes | Quorum 2 cannot be reached; cleanly rejected or sloppy/fallback used? |
| 2–1 network split | Block traffic between the two sides | Which sides permit reads and writes; do two competing values arise? |
| Client ACK lost | Drop response after server gathers enough ACKs | Does client inadvertently duplicate writes; can outcome be reconciled? |
| Concurrent writes to one key | Two writers synchronized by a barrier | Are CAS/version conflicts caught, or does LWW lose updates? |
| Slow / stale reader | Delay responses from replicas with new vs. old copies | How does the read coordinator choose versions; does it return early against contract? |
| Sloppy quorum | Disconnect a home replica, allow fallback write | After write success, does a read quorum on home set observe the write? |
| Changing replica set | Migrate shard mid-write | Are version intersections preserved; how do repair/handoffs behave? |
| Leader failover | Kill leader right before/after majority commit | Does the new leader preserve log order and fence the old leader? |
| Region lag | Block cross-region replication after `LOCAL_QUORUM` write | Do clients in other regions hit stale reads; what is convergence lag? |
| Long-offline replica | Stop a replica longer than hint/tombstone TTL | Does deleted data resurrect when the replica rejoins? |
| Storage crash | Crash node uncleanly right after ACK | Do acknowledged values recover per durability contract? |

For every test run, log **start/end timestamps**, operation ID, consistency level, topology, responding nodes, returned version, and final post-recovery state. Passing once can be luck; concurrent schedules must **repeat multiple times**, controlled and logged for history analysis.

### 12.3. Reproducing a Lost Update

A Java integration test can run two independent writers synchronized **after reading and before writing**, then submit updates together:

```text
Initial balance=100, version=7

Writer A: READ balance=100/version=7
Writer B: READ balance=100/version=7
Barrier: release both concurrently

A: wants to deduct 30 → proposes balance=70/expected version 8
B: wants to deduct 30 → proposes balance=70/expected version 8

With atomic CAS:
  one writer succeeds from version 7 to 8
  the other gets a conflict, reloads version 8, and retries
  if funds suffice, final balance after two valid deductions must be 40

Without atomic CAS:
  both operations may overwrite balance=70
  one deduction is lost even though both writes got W ACKs
```

Tests must assert **business outcomes** and persisted write state, not just two "success" responses. If the backend lacks atomic CAS or suitable transactions, the test proves **data design must change**, not just raising quorum counts.

### 12.4. Measuring Linearizability Needs Operation Histories

One way to check single-key linearizability collects:

```text
operation_id, type(READ/WRITE), input,
invoke_time, return_time, result/status,
node/coordinator, consistency_level
```

Then run a history checker searching for a valid sequential ordering **respecting real-time order** of non-overlapping operations. For example, if `WRITE x=20` finished at T1, any `READ` starting after T1 that returns `x=10` (with no valid intervening write) violates read-after-write/linearizability under that contract.

Validating histories with timed-out/unknown writes is subtler: never assume every timed-out write failed. History analysis must treat operations with uncertain outcomes as **possibly having occurred** to avoid false results.

Distributed systems testing combines fault injection with linearizability checkers, yet never claim "passing one test suite" is a **formal proof** of protocol safety across every schedule or hardware fault.

## 13. Operational Metrics to Watch Alongside Consistency Levels

A system using quorums can return accurate data too slowly, or respond quickly while repair backlogs grow and copies stay diverged longer than expected. Therefore monitor **freshness, durability, latency, availability, and repair health** together.

| Metric group | Signals to observe | Cautious interpretation |
| --- | --- | --- |
| Quorum success/timeouts | R/W ACK rate per key/region | ACK count success alone does not prove linearizability |
| Per-replica latency | Latency distribution per node and coordinator | Tail latency can dominate R/W completion |
| Write outcome unknown | Timeouts after sending operation/commit | Risk of retry duplicates; needs idempotency/reconciliation |
| Replica divergence | Rate of reads observing differing versions | Replicas diverge; may need repair or conflict inspection |
| Read repair / anti-entropy | Backlog, failures, convergence duration | Slow repair extends staleness even while quorum ops succeed |
| Hinted handoff | Hint count, age, expired/failed hints | Shows whether home replicas received all missed updates |
| Membership changes | Shard moves, leader changes, elections | Risk of latency spikes, unavailability, or lost cross-config guarantees |
| Follower/region lag | Oldest applied version/index/position | Reads from slow nodes can be stale per contract |
| CAS conflict rate | Count of rejected conditional writes | Signals high contention or retries from stale snapshots |
| Storage durability errors | Flush/sync failures, log corruption | Replication count never substitutes for hardware protection |
| Tombstone/GC/repair age | Tombstone lifetime, replica offline duration | Avoid purging deletes early and resurrecting data |

Never put high-cardinality user keys or operation IDs into **metric labels**. Group stats by operation/region/consistency level; enforce access control, retention, and sensitive-data masking on detailed logs. Where a vendor exposes only coarse metrics, recognize what **cannot be verified** via telemetry and cover it with scheduled tests.

### 13.1. P99 Latency and Availability Do Not Follow from One Formula Alone

Picking `R=2/W=2` across three replicas may tie completion to the second-fastest response, yet real latency also depends on:

- Does the coordinator send sequentially or in parallel?
- Do replicas flush WAL before ACKing or buffer in memory?
- Do writes span multiple geographic regions or stay in one zone?
- Are compaction, GC, repair, synchronous read-repair, or resource contention running?
- Does the driver issue speculative retries or switch coordinators?
- Are Java connection setup, auth, queuing, and deadlines counted?

Measure under realistic workloads—bursts, hot keys, large payloads, concurrent writes, node faults, and post-recovery convergence. **Never turn a quorum condition into a promise of a specific latency number.**

## 14. Choosing Read/Write Levels by Business Risk

Not every query needs linearizability. The point is **knowing exactly where staleness is acceptable and where it is not**:

| Use case | Common requirement | Options to examine | What must be verified |
| --- | --- | --- | --- |
| Public product catalog | May lag within an SLA window | Eventual/local reads, cache/TTL, repair | Sync latency, maximum acceptable staleness |
| Just-confirmed order status screen | Read-your-writes, no version regression | Leader/verified-fresh read, session token/version | Writer sees exact committed version across all permitted read paths |
| Independent event logging, duplicates tolerated | Durability per RPO, stable event ID | Quorum write + dedup/outbox per backend | Where ACKs are durable; whether retries duplicate |
| Inventory updates | Never oversell allowed quantity | Conditional write/transaction on authoritative source | Atomicity of update, concurrent conflict handling, failover |
| Money transfers | Balance and ledger invariants, idempotent operations | Suitable transaction/consensus + explicit confirmations | Commit uncertainty, account-scoped serializability, audit/reconciliation |
| Authorization data | Revoke privileges within security SLA | Authoritative read path / versioned policy | Never honor stale grants past allowed limit |
| Aggregated reports | May lag, yet never silently miscalculate totals | Eventual projections/read replicas | Snapshot scope, watermarks, out-of-order handling |
| Cross-region sync | Cross-region RPO/RTO and read freshness | Global policy or suitable workflow | Is local quorum enough; behavior if a region fails |

### 14.1. `R=W=majority` Is Not Always Optimal

If a flow only reads a catalog, forcing majority reads on every key raises latency and load without proportional user value. Conversely, for balance updates, **majority reads/writes can still fall short** because the domain requires atomic conditional updates and proper transaction scope.

Base trade-offs on:

1. **Stale-read risk:** slower UI update, or broken invariants/authorization?
2. **Non-durable-write risk:** can acknowledged data be lost under any fault class?
3. **Desired fault tolerance:** survive losing a node, rack, zone, or entire region?
4. **Max latency:** user-facing request or async worker; cross-region RTT involved?
5. **Concurrency contract:** are CAS, single-writer, transactions, or conflict resolution available?
6. **Operations:** are repair, reconfiguration, monitoring, and drilled recovery feasible?

### 14.2. Documenting Decisions in Architecture Specs

A short contract note for a use case can look like:

```text
Use case: order confirmation
Data authority: order service / authoritative order store
Replication: 3 replicas across 3 valid failure domains
Write contract: conditional version update + verified ACK policy
Read contract: read-your-writes by version returned to client
Cross-region: eventual, except endpoints requiring authoritative reads
Commit unknown: query durable request_id before retrying
Conflict: reject stale expectedVersion; do not use LWW
Recovery: monitor lag, repair, and rebuild failed replicas
Evidence: tests for concurrent writes, node loss, region failover, lost ACK
```

This is a **contract template**, not an assertion that a specific product satisfies every line. If the backend lacks a property, document the limitation and adjust the use-case design accordingly.

## 15. Common Misconceptions

### 15.1. "`R + W > N` means reads always return the latest version"

False if stated unconditionally. The formula proves **intersection** over fixed home replicas. It does not prove the read resolver selects the right version, writes are ordered, membership stayed static, or sloppy quorums were unused. For linearizable reads, verify the **protocol and execution history**, not one inequality.

### 15.2. "A successful quorum write means all replicas are synced"

False. With `N=3/W=2`, the third replica might not have received the change, could be offline, or is waiting to replay. **Reaching `W` ACKs** does not mean all `N` replicas persisted/applied the write.

### 15.3. "One fast-responding replica suffices because it has right data"

Untrue when the contract only promises eventual consistency. The fastest responder may be a lagging node. If an endpoint requires freshness, route via a guaranteed API path or enforce a minimum version.

### 15.4. "Using quorum reads and writes on every key yields multi-key ACID transactions"

No. Executing two separate operations across two partitions can result in partial success even when each achieves its own quorum. You need genuine backend-supported multi-key transactions or workflows handling intermediate states.

### 15.5. "LWW resolves all conflicts business-correctly"

LWW helps replicas converge to **one value**, yet can drop valid write intents under clock skew or concurrency. Business states that must not regress need state-transition/CAS rules rather than arbitrarily picking the largest timestamp.

### 15.6. "Having hinted handoff eliminates the need for repair"

Hints have bounded lifetimes and durability; hint-holding nodes can fail too. Systems need anti-entropy/rebuild mechanisms and tombstone retention aligned with the failure model.

### 15.7. "Write timeout means no data was written"

False. Some replicas may hold the value, or the coordinator collected ACKs before the response dropped; reconciliation may be needed. Blind retries are dangerous for counters, payments, inventory, and event creation.

### 15.8. "Raft quorum is the same as taking a majority of values and picking the newest"

No. Raft uses terms, log matching, leader election, and commit rules to agree on log order; linearizable reads also follow specific rules. Counting follower values does not replace protocol rules.

### 15.9. "Cross-region quorum is guaranteed because each region has local quorum"

No. Local quorum in A and local quorum in B can be **completely disjoint sets**. If cross-region replication is async, reading in B right after writing in A can be stale.

### 15.10. "Picking a consistency level is enough, no measurement needed"

No. Verify ACK meanings, which replicas actually count toward quorums, failover, repair, availability under region loss, and latency costs. A setting that looks strong on paper can miss SLAs or leave unassumed faults unprotected.

## 16. Distributed Platform Verification Checklist

When evaluating a new database or reviewing a Java repository using quorum features, answer in order:

1. **What is the replication scope?** Exact `N` per key/partition, across which regions and failure domains?
2. **Who counts toward W and R?** Home replicas only, or fallback/sloppy/hinted nodes?
3. **What does ACK mean?** RAM write, durable WAL, replicated log, state machine applied, or transaction committed?
4. **Do quorums intersect across failover/membership changes?** Is there a reconfiguration protocol or repair guarantee?
5. **How are reads resolved?** LWW timestamps, vector versions, causal metadata, consensus log, or CAS?
6. **Can writes occur concurrently?** Does the backend reject conflicts, merge siblings, or pick a winner? Are lost updates prevented?
7. **How far do post-write reads hold?** Single client, single region, cluster-wide, single key, or multi-key?
8. **Do multi-key operations need transactions?** Is there genuine atomic commit/isolation, or must saga/outbox be used?
9. **When an ACK drops, who knows the outcome?** Are there idempotency keys or reliable status lookups?
10. **When a node/zone/region fails, which reads and writes still succeed?** Is consistency silently downgraded?
11. **How do repair and tombstones work?** Are there backlogs, hint expirations, or deleted-data resurrection risks?
12. **Does latency at required R/W meet SLA?** Including p99, high load, and recovery periods.
13. **Do caches/read replicas violate contracts?** Are there min-version or read-your-writes routes?
14. **Is there fault-injection evidence?** Node down, partitions, clock skew, lost ACKs, reconfiguration, concurrent updates.
15. **Are limits explicitly documented?** Unverified behaviors must be logged as risks, never assumed guaranteed.

## 17. Self-Check Questions

**Question 1.** `N=3`, `W=2`, `R=2`. Why must the two response sets intersect in a strict model with a fixed replica group?

**Hint:** Because \(|W \cap R| \geq W+R-N = 1\). Two subsets summing to size 4 cannot be disjoint inside a 3-element set.

**Question 2.** Why is concluding "`R+W>N` so it is always linearizable" too strong?

**Hint:** Additional conditions are needed for membership, ACK durability, version selection, write concurrency, and actual read/commit mechanisms; sloppy quorums or LWW can break fresh-read expectations.

**Question 3.** With home replicas `{A,B,C}`, a sloppy write gets ACKs `{A,D}` while a read gets `{B,C}`. Why doesn't `2+2>3` save the read?

**Hint:** Both sets are not within the same three home replicas; W used external node D, so the intersection proof does not apply.

**Question 4.** Two clients both read `balance=100` and then both write `balance=70` with quorum. Why does a lost update still happen?

**Hint:** Quorums do not make READ–COMPUTE–WRITE atomic. Use conditional updates/CAS or suitable transactions.

**Question 5.** A write achieves majority in Raft. Can you read any follower and conclude data is always the latest?

**Hint:** No. Followers can lag; linearizable reads require leader/read-index/lease verification and state-machine application through commit index.

**Question 6.** Are `LOCAL_QUORUM` writes in Region A and `LOCAL_QUORUM` reads in Region B guaranteed to intersect?

**Hint:** No. The two regions have distinct replica sets, and cross-region replication may be asynchronous.

**Question 7.** A client hits a write timeout while some replicas accepted records. Should it retry the deduction command with a new operation ID?

**Hint:** Not while the outcome is unknown. Use a stable operation ID, idempotency/conditional writes, and status reconciliation; timeouts do not prove rollback.

**Question 8.** With `N=3/R=3/W=1`, which operation type is prioritized to succeed when one replica is lost?

**Hint:** `W` needs only one ACK, so writes can meet response counts, whereas `R=3` reads fail. Coordinator/leader limits and durability still require verification.

**Question 9.** Two writers send `PENDING` then `CONFIRMED`, yet the second writer's clock runs slow. Can LWW return `PENDING`?

**Hint:** Yes, if the resolver picks the largest physical timestamp and clock skew gave the older write a higher timestamp. Use domain-appropriate versioning/ordering rules.

**Question 10.** Why can aggressively purging all tombstones when DB storage grows be dangerous?

**Hint:** An offline replica holding an old value can return and resurrect deleted data if deletion markers are gone before repair completes.

**Key takeaway:** **`R+W>N` proves set intersection within a fixed replica group, not an independent certificate of linearizability or multi-key transactions.** To choose quorums safely in Java persistence, verify which replicas count toward ACKs, version-arbitration rules, consensus/transaction scope, fault tolerance, and post-write read paths—and finally **verify with operation histories and fault tests**, not consistency-level names alone.
