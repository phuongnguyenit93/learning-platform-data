# Local vs. Global Quorums and Cross-Region Data

## 1. Opening Problem: One Record, Two Geographic Regions

An ordering application serves customers in two geographic regions. Its NoSQL database is replicated so users in each region can read from machines close to them.

```text
                 WAN
Region A  ----------------------  Region B

A1  A2  A3                        B1  B2  B3
      \                              /
       \--- replicate the same data -/

Order O1001:
  Region A: status CONFIRMED
  Region B: status PENDING (has not received update yet)
```

Much of the time, every node is healthy and reachable. Yet an update acknowledged in Region A **has not necessarily appeared in Region B**, depending on replication mechanics and acknowledgment policies.

Three questions must be separated:

1. **Local quorum:** how many replicas in the serving region must confirm?
2. **Global quorum:** how many replicas across the entire replication set must participate?
3. **Cross-region data:** when do other regions see updates, and can writes continue if one region disconnects?

For example, the same cluster can serve operations in Region A quickly when waiting for only two local replicas, yet slower when forced to await confirmation from Region B. Conversely, confirming only in A may let Region B **read stale data** until replication converges.

**Lesson objective:** understand and compute local/global quorums, analyze cross-region read–write consistency, explain failover and network-partition risks, and choose configurations based on **business guarantees, topology, latency, availability, and recoverability**.

## 2. Foundational Concepts

### 2.1. Replicas and Replication Factor

A **replica** is a copy of data maintained on a node or within a *failure domain*. **Replication factor (RF)** is the configured number of copies for a data scope.

Example:

```text
Data center A:
  A1: holds partition K
  A2: holds partition K
  A3: holds partition K
  RF_A = 3

Data center B:
  B1: holds partition K
  B2: holds partition K
  B3: holds partition K
  RF_B = 3

Total replicas holding K = 6
```

These are **six replicas of the same partition/key**, not six independent databases accidentally holding similar data.

A database may contain thousands of partitions. Not every node holds every partition; a key's quorum is computed over **the replica set owning that key** per protocol, not arbitrary machines across the cluster.

### 2.2. Node, Availability Zone, Data Center, and Region

| Concept | Interpretation | Why It Matters |
| --- | --- | --- |
| Node | A member processing/storing data | Can fail independently or share infrastructure |
| Rack / availability zone | Failure domain smaller than a region, per infrastructure | Prevents losing all replicas in one local outage |
| Data center (DC) | Group of nodes configured in one logical/physical location | Several Cassandra CLs are scoped per DC |
| Region | Geographic area or cloud service region | Typically brings distinct WAN RTT and failure domains |
| Replica set | Set of replicas/voters per product | Has specific ACK, leader election, and membership rules |
| Voting member | Member participating in protocol quorum decisions | Not every replica holds equal voting rights |

**"Local" does not have a fixed meaning like same city or same region.** In Cassandra, `LOCAL_QUORUM` binds to **the data center identified by topology/snitch**. In other products, local may mean the request's region or a policy-defined replica subset.

### 2.3. A Quorum Is an Eligible Confirmation Set of Sufficient Size

A quorum is a set of members large enough and compliant with protocol rules for an operation to achieve confirmation or a decision.

In a simple majority model with `N` members:

\[
Q(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Examples:

| N | Majority Quorum Q |
| ---: | ---: |
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 6 | 4 |
| 7 | 4 |
| 9 | 5 |

A real database's conditions may go beyond simple majority counts: voting members, operation types, membership changes, per-region quorums, and consensus mechanics all matter.

### 2.4. "ACKed" Does Not Mean "Visible in Every Region"

A write receives `success` upon reaching the requested acknowledgment level. If policy does not require waiting on Region B, Region B may not yet have applied that write.

Moreover, ACKs carry different meanings: message received, log appended, fsynced, protocol committed, or transaction finished. **Durability and replica freshness (read visibility) must not be conflated.**

## 3. What Is a Local Quorum?

A **local quorum** requires sufficient confirmations within **a replica subset belonging to the region/DC being served**, rather than across all regions storing the data.

Suppose Region A has three replicas:

```text
A1, A2, A3
RF_A = 3
Local majority = floor(3/2) + 1 = 2
```

A write in A using local quorum can complete once two replicas in A satisfy the engine's condition. It **does not necessarily wait for ACKs from B1, B2, or B3**.

Conceptual diagram:

```mermaid
sequenceDiagram
    participant C as Region A Client
    participant CA as Coordinator A
    participant A1 as Replica A1
    participant A2 as Replica A2
    participant B as Region B Replica
    C->>CA: Write O1001=v2
    CA->>A1: Replicate v2
    CA->>A2: Replicate v2
    CA->>B: Send replication (may be slow)
    A1-->>CA: ACK
    A2-->>CA: ACK
    CA-->>C: Success LOCAL_QUORUM
    Note over B: May not yet have received or applied v2
```

This diagram illustrates **waiting conditions** only, not claiming every engine issues identical RPC counts or ordering.

### 3.1. Why Is Local Quorum Attractive?

- Avoids putting WAN RTT on every write's ACK path.
- Can keep serving local operations if a remote DC is slow or disconnected, provided the local DC retains enough replicas.
- Keeps compute and storage close to users in the same region.
- Reduces dependency on a distant region for operations needing only local guarantees.

### 3.2. Limits of Local Quorum

- Confirming in A **does not confirm B holds the new copy**.
- Reads in B right after a write in A can be stale, depending on B's consistency policy and replication progress.
- If A fails completely before B receives the latest writes, recovery/loss of recent writes depends on durability and cross-region replication semantics.
- Some global invariants, such as globally unique usernames across all regions, **are not protected merely by each region having its own quorum** if both regions accept writes independently.
- Under a network partition, two local quorums can operate simultaneously on **disjoint** groups.

**Local quorum is not "global strong consistency with local latency."**

## 4. What Is a Global Quorum?

In a simple model, a **global quorum** is drawn from the full replica/voter set of a data object spanning multiple regions.

With three replicas in A and three in B:

\[
N_{\text{total}}=3+3=6
\]

\[
Q_{\text{global}}=\left\lfloor 6/2\right\rfloor+1=4
\]

If a write requires four ACKs out of six replicas total, the three replicas in A are insufficient; at least one eligible response from B is required.

```text
Region A: A1  A2  A3       Region B: B1  B2  B3

Write global quorum = 4

Valid ACK set examples:
  A1 + A2 + A3 + B1 = 4

Another example:
  A1 + A2 + B1 + B2 = 4
```

A write may incur the latency of at least one inter-region link. Yet **global quorum does not mean every region achieved a local quorum**.

### 4.1. Global Quorum Is a Majority of Which Set?

Ask immediately:

- Quorum of all **data replicas**?
- Quorum of **voting members**?
- Quorum of **one partition** or the entire cluster?
- Quorum across all DCs or across a **majority of regions**?
- Are there vote-only witnesses/arbiters holding no data?
- Is quorum calculated before or after membership changes?

Example with five voting members:

```text
Region A: A1 A2 A3
Region B: B1
Region C: C1

Majority = 3 out of 5
```

Quorum **A1+A2+A3** can form entirely inside Region A. Hence "quorum of the full replica set" **does not automatically force an ACK from a remote region** if voter placement lets one region hold a majority.

This is a critical design consideration in leader-based consensus and replica sets.

### 4.2. Global Quorum Is Not Confirmation from Every Replica

In the six-replica example, a quorum of four can ACK while two other replicas still lag. If an API reads from one of those two without an appropriate read policy/repair, it can still see stale state.

**Reaching global quorum on writes does not mean every replica has converged.**

## 5. Per-Region Quorum: Different from Global Quorum

A third mechanism requires **a separate quorum in each region/DC**, sometimes named `EACH_QUORUM` in Cassandra for writes on supported versions/paths.

With RF_A=3 and RF_B=3:

\[
Q_A=2,\quad Q_B=2
\]

The "quorum in each region" condition is:

```text
Region A: at least 2 of 3 replicas
Region B: at least 2 of 3 replicas

Minimum total ACKs = 2 + 2 = 4
```

The minimum count **equals** the global quorum of four in this example, yet **the valid ACK sets are not identical**.

| ACK Set | Global Quorum 4/6 | Per-DC Quorum 2+2 |
| --- | --- | --- |
| 3 A replicas + 1 B replica | Met | **Not met in B** |
| 2 A replicas + 2 B replicas | Met | Met |
| 1 A replica + 3 B replicas | Met | **Not met in A** |
| 3 A replicas + 0 B replicas | Not met | Not met |

Therefore **global quorum** and **per-region quorum** are not two names for the same configuration, even when the minimum ACK count matches.

### 5.1. Why Choose Per-Region Quorum?

If a system genuinely needs to know that multiple replicas in each DC participated before ACKing, a per-DC policy expresses that more explicitly than an overall majority.

In exchange:

- Every required DC sits on the critical path.
- One slow or quorum-less DC blocks writes.
- More regions mean more simultaneous conditions to satisfy.
- Does not automatically solve multi-key transactions or concurrent write conflicts.

### 5.2. Do Not Assume Every Product Has EACH_QUORUM

`EACH_QUORUM` is a consistency level name tied to certain products like Cassandra, **not a standard NoSQL API** applicable to MongoDB, DynamoDB, or Redis.

In leader-based consensus systems, quorums apply over voting members of a log/replica group; there may be no "two ACKs per region" option on individual writes.

## 6. General Multi-Region Formulas

Suppose there are `m` regions, and region `i` stores `N_i` replicas of a key.

Total replicas:

\[
N=\sum_{i=1}^{m}N_i
\]

Overall majority quorum:

\[
Q_{\text{global}}=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Local quorum within region `i`:

\[
Q_i=\left\lfloor\frac{N_i}{2}\right\rfloor+1
\]

If the protocol requires majority **in every region**, minimum total ACKs are:

\[
Q_{\text{each}}=\sum_{i=1}^{m}Q_i
\]

These are **conceptual** majority formulas over a known replica set, not automatic specs for every managed service.

### 6.1. Example: Three Regions, Three Replicas Each

```text
Region A: 3
Region B: 3
Region C: 3
```

Then:

\[
N=9,\quad Q_{\text{global}}=5
\]

\[
Q_A=Q_B=Q_C=2
\]

\[
Q_{\text{each}}=2+2+2=6
\]

Differences:

- Local quorum in A needs 2 ACKs in A.
- Global quorum needs any 5 ACKs out of 9.
- Per-region quorum needs 2 ACKs in **each** of A, B, and C, totaling at least 6 ACKs.

A global quorum of 5 can be `3A+2B+0C`. Thus it **does not require C to participate**, even though data is replicated to three regions.

### 6.2. One Region Holding Enough Nodes for Global Quorum

A replica group has three nodes in A, one in B, and one in C:

```text
N = 5
Q_global = 3

A: 3 voters
B: 1 voter
C: 1 voter
```

A global quorum can form entirely inside A. If the goal is **writes must involve a region outside A**, this placement fails that goal.

Never check only how many regions hold replicas; verify **how voting/acknowledging members are distributed**.

## 7. Proving Read and Write Quorum Intersection

A common formula:

\[
R+W>N
\]

where:

- `N`: total replicas of **the same object and membership**.
- `W`: replicas required for writes.
- `R`: replicas required for reads.

If two subsets are chosen from the same set `N`, whenever `R+W>N`, they must share at least one element.

### 7.1. Global Example

With `N=6, W=4, R=4`:

\[
R+W=8>6
\]

Two 4-replica subsets out of 6 intersect in at least:

\[
R+W-N=2
\]

Overlap helps a read protocol discover information about ACKed writes.

### 7.2. Local Within-Region Example

Region A has `N_A=3`, `W_A=2`, `R_A=2`:

\[
R_A+W_A=4>3
\]

Every read quorum and write quorum within **the same Region A** intersects under the simple set model.

### 7.3. Local Write in A and Local Read in B Have No Guaranteed Intersection

A write in A ACKs on A1+A2, while a read in B queries B1+B2:

```text
Write quorum in A: {A1, A2}
Read quorum in B:  {B1, B2}

Intersection: empty
```

Even though **each region** met its local quorum, the two sets share no replicas. Whether B sees A's write depends on **cross-region replication, versions, and read policies**, not the `2+2>3` math within one region.

### 7.4. Why Quorum Intersection Still Does Not Prove Linearizability

Set intersection **does not by itself** handle:

- Concurrent writes, commit ordering, and conflict resolution.
- Which timestamps/versions replicas return.
- Read repair and reconciliation mechanics.
- Membership changes during node joins/leaves/failovers.
- Sloppy quorums or fallback replicas if used by the product.
- ACKing replicas losing unpersisted writes under the target failure type.
- Reads hitting caches or indexes outside the quorum set.
- Multi-record/multi-partition transactions.

**Quorum overlap is a potentially necessary component of a consistency protocol, not a complete proof of correctness.**

## 8. Comparing Three Choices on the Same Topology

Assume a partition has RF_A=3, RF_B=3:

| Aspect | LOCAL_QUORUM in A | Overall QUORUM | EACH_QUORUM across A+B |
| --- | --- | --- | --- |
| Typical ACK condition | 2 of 3 in A | 4 of 6 | 2 in A **and** 2 in B |
| Must wait on B for writes starting in A? | No under local rule | At least one B ACK here | At least two B ACKs |
| WAN latency on ACK path | Avoidable | Usually present here | Present |
| When B is completely lost | A can still serve locally | Cannot reach 4/6 | Cannot reach B quorum |
| When A has 1, B has 3 | Local A insufficient | Can reach 4/6 (1+3) | A insufficient |
| B reads right after A local write | May be stale | Depends on read policy/protocol | Depends on read policy/protocol |
| Guarantees linearizable ops overall? | Do not assume | Do not assume | Do not assume |
| Best fit | Local ops prioritizing regional availability/latency | Quorum over full replica set | Enforcing per-DC ACKs |

**This table explains quorum thresholds**, omitting engine specifics like coordinator choice, serial consistency, durability, membership, or faulty replicas.

## 9. One Region Lost: Differences Become Clear

With three nodes in A and three in B:

```text
A1 A2 A3  |  B1 B2 B3
```

Suppose all of Region B loses connectivity while A operates normally.

### 9.1. Local Quorum in A

A has 3/3 replicas and needs 2 ACKs, so it can continue serving local operations within product support.

However, A **cannot force B to receive new data at that moment**. You need a policy for these new writes if users in B also act or once B recovers.

### 9.2. Global Majority 4/6

A has only three replicas and fails the global majority of four. Operations requiring this quorum cannot complete per policy while B returns zero responses.

This is the price of global intersection: a single regional outage leaves surviving Region A **alive yet unable to acknowledge writes** at that strict level.

### 9.3. Per-Region Quorum 2+2

With zero ACKs from B, this cannot complete either. Even with two or three healthy replicas in A, B's condition fails.

### 9.4. B Is Not Totally Lost, Only Partially Responding

| State | LOCAL A (2/3) | GLOBAL (4/6) | EACH (2A+2B) |
| --- | --- | --- | --- |
| A has 3, B has 3 | Possible | Possible | Possible |
| A has 3, B has 1 | Possible | Possible (3+1) | No |
| A has 2, B has 3 | Possible | Possible | Possible |
| A has 1, B has 3 | No | Possible (1+3) | No |
| A has 3, B has 0 | Possible | No | No |
| A has 1, B has 1 | No | No | No |

"Possible" means **enough responses in the counting model**, not guaranteed success under high latency, disk failures, transaction conflicts, or timeouts.

### 9.5. Losing a Region Differs from Losing a Node

A topology placing three replicas in a single availability zone survives one dead node, yet losing that zone destroys all local copies.

Quorum counts must pair with **failure domains** and placement planning, not just total process counts.

## 10. Still Connected, Yet Very Slow Network

Local/global quorums impose trade-offs even without partitions.

Assume ACK timings (illustrative only):

```text
A1: 4 ms
A2: 6 ms
A3: 8 ms
B1: 115 ms
B2: 130 ms
B3: 180 ms
```

If the coordinator sends requests to all replicas in parallel:

- Local quorum in A (2/3) completes around **6 ms**.
- Global quorum (4/6) needs at least one from B, completing around **115 ms**.
- Per-region quorum (2A+2B) needs two from B, completing around **130 ms**.

These numbers omit client/coordinator RTT, storage, processing, and protocol phases; they are not production Cassandra predictions.

### 10.1. Response Order, Not Just Sum of RTTs

When fanning out in parallel and awaiting `k` valid replies, minimum wait time in a simple model is **the k-th fastest response**, not the sum of all RTTs.

However, leader-based consensus, transactions, or read reconciliation may involve **multiple sequential phases**. Never compute production p99 directly from one ACK latency table.

### 10.2. Tail Latency

A replica normally taking 6 ms can occasionally spike to 200 ms due to GC, queues, or compaction. If needed for quorum, request p99 spikes even when p50 looks great.

Placing replicas far away raises more than averages; it puts extra **failure paths, networks, and nodes** onto the critical path.

### 10.3. Local Quorum Can Shift Cost to Cross-Region Reads

Skipping remote ACKs speeds up local writes, yet if a client moves to Region B and immediately demands the latest value, the API may need to:

- Route the read back to Region A.
- Wait for B to reach a minimum revision.
- Use a product-supported strong read path.
- Or indicate the state is not yet synchronized.

**Cutting a single write's latency does not mean the full cross-region read–write workflow is faster.**

## 11. Asynchronous Inter-Region Replication and Stale Data Windows

A typical timeline:

```mermaid
sequenceDiagram
    participant UA as Region A User
    participant DA as Region A Replicas
    participant WAN as Cross-Region Replication
    participant DB as Region B Replicas
    participant UB as Region B User
    UA->>DA: Write status=CONFIRMED
    DA-->>UA: ACK LOCAL_QUORUM
    DA->>WAN: Replicate update
    UB->>DB: Read order
    DB-->>UB: status=PENDING
    WAN->>DB: Update arrives/applies
    UB->>DB: Read again
    DB-->>UB: status=CONFIRMED
```

This phenomenon is a **stale read** in B, not necessarily a lost update in A.

### 11.1. Milestones to Distinguish

```text
t0: Client A sends write
t1: Quorum A ACKs
t2: Client A receives response
t3: Replication message reaches Region B
t4: B applies write to replicas
t5: B replicas satisfy corresponding read policy
t6: Projections/search/caches in B update
```

An ACK at `t2` applies only to A's write contract. Never assume `t2=t5=t6`.

### 11.2. Eventual Consistency Is Not a Hard Time Bound

Changes may normally reach B within tens of milliseconds, yet during WAN congestion, consumer lag, or replica faults, delays grow much longer.

Saying:

> "99.9% of cross-region replication finishes under 2 seconds."

is a **measured statistical SLO**, not "every stale read is bounded by 2 seconds."

If you need a **bounded staleness guarantee**, use a model/service that explicitly enforces that bound under defined conditions.

### 11.3. Sessions and Minimum Revision

An API may return:

```http
HTTP/1.1 200 OK
ETag: "order-v42"
Content-Type: application/json

{"orderId":"O1001","status":"CONFIRMED","version":42}
```

If the client moves to Region B, it can request at least version 42 via a **custom application-level contract**:

```http
GET /orders/O1001
X-Min-Revision: 42
```

The server must read from an eligible source or wait within deadline for B to catch up. If unmet, report an explicit status rather than returning version 41 labeled "latest."

**The header above is an API design example, not a standard header understood automatically by every NoSQL server.**

## 12. Does Global Quorum Create Cross-Region Strong Consistency?

The accurate answer: **only when the protocol, read/write policies, and required assumptions genuinely guarantee the stated consistency model**.

A majority/quorum is **a confirmation-set condition**. Linearizable reads/writes on an object also require:

- Proper commit/leader ordering or consensus protocols.
- Handling concurrent writes and network delays.
- Membership/reconfiguration preserving intersection.
- Reading through authorized paths, such as verified leader reads or proper quorum/read-index reads.
- Never serving from un-caught-up replicas.
- Handling failover, fencing, and clocks/versions per protocol.

### 12.1. Consensus Majority Differs from Leaderless Quorum

Distinguish two families:

**Leader-based replicated log**, e.g., Raft-like consensus:

- Voters meet quorum to commit log entries.
- Leader election, commit indexes, and read protocols protect ordering.
- Unverified local follower reads can still be stale even after entries majority-commit.

**Leaderless replication**, e.g., quorum-style read/write models:

- Coordinators read/write across multiple replicas.
- Timestamp/version resolution and read repair shape results.
- `R+W>N` does not serialize transactions or handle all concurrent writes automatically.

Never merge both families into one explanation saying "because of majority we always read the latest."

### 12.2. Quorums Do Not Replace Compare-and-Set

Two actors both read `stock=5`, then each writes `available=1`:

```text
A READ -> 5
B READ -> 5
A WRITE available=1 (quorum ACKed)
B WRITE available=1 (quorum ACKed)
```

Even though both writes are globally quorum-acknowledged, the business result can still be a **lost update**.

To keep stock non-negative, use atomic conditional decrements/CAS/transactions, not merely more replica ACKs.

### 12.3. Global Quorum Does Not Turn Into Multi-Key Transactions

A read or write quorum for key K does not make this atomic:

```text
Debit account A
Credit account B
```

when they live on different partitions/shards. You need transactions, ledgers, or workflows matching your consistency model.

## 13. Cassandra: LOCAL_QUORUM, QUORUM, and EACH_QUORUM

Cassandra is a clear example of consistency levels varying by data center and operation.

Suppose a keyspace replicates to two data centers:

```sql
CREATE KEYSPACE commerce
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc_east': 3,
  'dc_west': 3
}
AND durable_writes = true;
```

DC names are illustrative. Configurations must match actual data center names advertised by Cassandra topology/snitch.

A table:

```sql
CREATE TABLE commerce.orders_by_id (
    tenant_id text,
    order_id text,
    status text,
    version int,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id), order_id)
);
```

Partition `(tenant_id)` holds rows ordered by `order_id`; partition-key choice, distribution, and partition size must reflect real access patterns.

### 13.1. LOCAL_QUORUM

With `dc_east` having RF=3:

```text
LOCAL_QUORUM in dc_east = 2 dc_east replicas
```

In Cassandra, this CL defines a quorum condition in the coordinator/operation's local data center. If processed in `dc_east`, it does not wait for replicas in `dc_west` before ACKing under `LOCAL_QUORUM`.

A `LOCAL_QUORUM` read in `dc_west` right after a `LOCAL_QUORUM` write in `dc_east` **can read stale data** if changes have not yet applied in `dc_west`.

### 13.2. QUORUM

Total replication factor:

```text
RF_total = 3 + 3 = 6
QUORUM = floor(6/2) + 1 = 4
```

Four replicas can be satisfied by:

```text
3 east + 1 west
2 east + 2 west
1 east + 3 west
```

In this topology, `QUORUM` requires at least one cross-DC response because each DC holds only three replicas.

Do not assume a read in `dc_west` after a `QUORUM` write is always linearizable in all cases; consider read CL, write protocols, concurrent writes, and Cassandra's conflict-resolution semantics.

### 13.3. EACH_QUORUM

In supported Cassandra versions, `EACH_QUORUM` applies to **write operations**, requiring a quorum in **each DC**.

With 3+3:

```text
EACH_QUORUM write = at least 2 east + at least 2 west
```

This is stricter than global `QUORUM` in cases where one DC gave only one ACK. It fails when one DC loses two replicas, even though global `QUORUM` could still reach 4.

**Never use `EACH_QUORUM` for reads assuming every version/driver supports it**; check valid consistency levels per statement type.

### 13.4. ONE, LOCAL_ONE, ALL

- `ONE`: one eligible replica per protocol.
- `LOCAL_ONE`: one replica in the local DC.
- `ALL`: every replica in operation scope must confirm; sensitive to any unresponsive replica.
- `LOCAL_QUORUM`: majority within local DC.
- `QUORUM`: majority across the key's total replication set.
- `EACH_QUORUM`: majority in each DC for writes where supported.

These describe **acknowledgment thresholds and replica scope**, never implying `ONE` always loses data or `ALL` is automatically a serializable transaction.

### 13.5. Reads and Writes Can Use Different CLs

An API writing `LOCAL_QUORUM` in east and reading `LOCAL_QUORUM` in east can have overlapping quorum sets **within east** in the model. Reading from west uses a disjoint local quorum set.

Another API might write `EACH_QUORUM` and read `LOCAL_QUORUM` in either DC. Writing quorums in both DCs ensures per-DC set intersection in the set model.

Even so, verify Cassandra semantics for concurrent writes, timestamps, repair, and versions. **Never turn a set-intersection argument into an absolute linearizability guarantee.**

### 13.6. Java Driver 4: Per-Statement Configuration

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

// Read within the local data center.
SimpleStatement localRead = SimpleStatement.builder(
        "SELECT status, version FROM commerce.orders_by_id " +
        "WHERE tenant_id = ? AND order_id = ?")
    .addPositionalValues("T01", "O1001")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

// Write requiring quorum across the full replication set.
SimpleStatement globalWrite = SimpleStatement.builder(
        "UPDATE commerce.orders_by_id SET status = ? " +
        "WHERE tenant_id = ? AND order_id = ?")
    .addPositionalValues("CONFIRMED", "T01", "O1001")
    .setConsistencyLevel(DefaultConsistencyLevel.QUORUM)
    .build();
```

This shows setting CL per **statement**. Production code needs session/connection handling, retry policies, timeouts, idempotency, and result inspection. Driver local DC, load balancing, and coordinator placement must align with the designed topology.

### 13.7. CAS/LWT Is a Separate Axis of Consistency

If two regions attempt to transition an Order from PENDING:

```sql
UPDATE commerce.orders_by_id
SET status = 'CONFIRMED', version = 8
WHERE tenant_id = 'T01'
  AND order_id = 'O1001'
IF version = 7;
```

Statements with `IF` use Lightweight Transactions. Inspect `[applied]`, ordinary consistency level, and **serial consistency** per version.

`SERIAL` and `LOCAL_SERIAL` carry different coordination scopes in multi-DC clusters. Never use a local serial condition and assume a globally unique invariant holds across all regions unless product docs commit to it.

### 13.8. Hinted Handoff, Repair, and Tombstones

Cross-DC data may need hinted handoff/repair or sync when replicas miss writes. `LOCAL_QUORUM` **does not replace repair**.

Deletes/TTLs use tombstones; if a distant replica misses a delete and deletion metadata is purged too early by misconfiguration, some architectures risk deleted data reappearing. Align retention, repair cadence, and failure assumptions.

## 14. MongoDB: Majority Does Not Mean Per-Region Quorum

MongoDB replica sets have primary, secondaries, and voting members per topology. **Write concern `majority`** follows replica-set majority rules across eligible members in a specific config, **not "wait for replicas in each region."**

### 14.1. Placement Changes the ACK Path

Suppose a replica set has five voting data-bearing members:

```text
Region A: A1 A2 A3
Region B: B1
Region C: C1
```

A three-member majority can be satisfied entirely inside A under matching configs/write conditions. Thus `w:"majority"` **does not guarantee newly written data reached B or C before ACK**.

Conversely:

```text
Region A: A1 A2
Region B: B1 B2
Region C: C1
```

With majority three, any three-voter subset must span beyond one region because no single region holds three. Voter placement dictates critical paths and failure behavior.

In practice, verify **write-majority calculation rules, voting vs. data-bearing member counts, and arbiters**, rather than replacing your running MongoDB version's documentation with simple counting examples.

### 14.2. Write Concern and Journaling

Write example in `mongosh`:

```javascript
db.runCommand({
  insert: "orders",
  documents: [
    {
      orderId: "O1001",
      status: "PENDING",
      version: 1
    }
  ],
  writeConcern: {
    w: "majority",
    j: true,
    wtimeout: 5000
  }
});
```

Distinguish:

- `w:"majority"`: ACK condition per replica set config.
- `j:true`: journaling acknowledgment per version/engine semantics.
- `wtimeout`: wait limit for write concern, **not a write rollback** upon timeout.

### 14.3. Read Concern and Read Preference

- `primary` reads normally avoid lagging secondaries.
- `secondary` or `nearest` can lower latency/localize routing yet risk staleness depending on read concern.
- `majority` read concern **is not** `linearizable` read concern.
- Causal sessions support specific session guarantees when read/write concerns follow MongoDB rules.

If a user writes in A and opens UI in B via a secondary, a majority write in A **does not make B's read see it immediately** unless B has caught up or the read path enforces appropriate guarantees.

### 14.4. Primary Elections and Geography

Placing a majority of voters in one region lowers coordination latency while that region is healthy, yet prevents remaining regions from electing a primary or keeping majority if that majority region fails.

Quorum placement must balance:

- Preferred region for main writers.
- Tolerance for losing one region.
- WAN RTT.
- Voting vs. non-voting nodes.
- Secondary read needs and data residency rules.

Adding a replica in another region helps little if **election/commit quorums** stay concentrated in one spot.

### 14.5. Sharded MongoDB and Multiple Quorums

Sharded deployments include config servers, per-shard replica sets, and cross-shard transaction coordination. `majority` on a single-shard write **does not mean a multi-shard transaction committed** or all shards share one global snapshot.

When discussing multi-region data, specify **which shard replica set's quorum and which operation**.

## 15. DynamoDB Global Tables: Do Not Mechanically Assign RF and CL

DynamoDB is a managed service. Users work with API contracts, strong/eventual reads, transactions, conditional writes, and published global-table capabilities; **never invent an N/R/W formula from region counts and treat it as internal mechanics**.

### 15.1. Single Region and GSIs

Within service-supported bounds:

- Base tables and Local Secondary Indexes offer strongly consistent reads.
- Global Secondary Indexes support only eventually consistent reads.
- `ConsistentRead=true` does not turn a GSI into a strong read.

An acknowledged base-table write does not mean the GSI already holds the new entry.

### 15.2. Multiple Global Table Modes

DynamoDB Global Tables configurations span multi-region modes with **eventual** and **strong** semantics under specific supported conditions. Never write:

> "All DynamoDB Global Tables are equally eventual."

or:

> "A strong read in any region always creates global linearizability across every config."

Verify accurately:

- Active global table mode and supported regions.
- Whether APIs/operations support desired strong reads and conditional/transaction semantics.
- In which region writes are acknowledged.
- Cross-region replication, conflict resolution, and failover policies.
- Mode/version-specific constraints of the service.
- GSIs/read models retain their own semantics.

### 15.3. Eventual Multi-Region Models May Need Conflict Resolution

If two regions accept writes to the same item under eventual replication, updates can compete:

```text
Region A: balanceLikeCounter = 100
Region B: balanceLikeCounter = 120
```

A winner-picking rule can lose the other actor's intent even when each region ACKed locally.

For balances and reservations, use proper coordination/authoritative arbitrators rather than trusting eventual replication to preserve invariants.

### 15.4. Use API Contracts Instead of Replica-Count Assumptions

AWS SDK v2 Java example performing a strong base-item read where supported:

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;

public void readOrder(DynamoDbClient client, String orderId) {
    GetItemRequest request = GetItemRequest.builder()
        .tableName("Orders")
        .key(Map.of(
            "PK",
            AttributeValue.builder().s("ORDER#" + orderId).build()
        ))
        .consistentRead(true)
        .build();

    var response = client.getItem(request);
    // Process item per application contract.
}
```

Assumes the table uses only partition key `PK`; include sort keys if defined. Do not extrapolate this snippet to GSIs or all regions when modes do not support it.

## 16. Redis: Leader Election Quorums Differ from Data ACKs

Redis features primary–replica replication, Redis Sentinel/Cluster for monitoring/failover, and version-dependent replica-wait commands.

Do not conflate:

1. **Monitoring/failover quorum:** members voting or agreeing a master failed.
2. **Replicas having received data:** via ACK/`WAIT` mechanisms.
3. **Disk durability:** RDB/AOF and fsync policies.
4. **Read freshness:** whether clients read primary or lagging replicas.

### 16.1. WAIT Is Not a Global Commit Quorum

Redis `WAIT` waits for replicas to confirm receipt of writes from that connection per command semantics, yet it **does not turn standard Redis into a consensus database with linearizable multi-region commits and zero data loss**.

If the primary dies before writes are durably retained across failover, risks still apply depending on topology/persistence.

### 16.2. Local Replicas vs. Distant Regions

Reading nearby Redis replicas lowers RTT yet can be stale relative to the primary. Putting the primary far from writers adds WAN RTT to every write even without waiting for replication.

### 16.3. Caches Should Not Arbitrate Global Invariants Without Guarantees

Decrementing stock in Redis caches in two regions does not protect authoritative inventory in another database. Use conditional writes/transactions or reservations enforced at the authoritative source.

## 17. Multi-Region Consensus: Leaders, Voters, and Witnesses

A consensus-replicated log like Raft typically includes:

- A leader receiving/proposing log entries.
- Followers/voters participating in quorum decisions.
- Log entries marked committed per protocol once valid conditions hold.
- Linearizable reads requiring protocol-authorized paths (e.g., leadership-verified leader reads or read-indexes), **not arbitrary follower reads**.

### 17.1. Three Voters, Three Regions

```text
Region A: 1 voter
Region B: 1 voter
Region C: 1 voter

Majority = 2
```

Every majority spans two regions. The system can survive losing one voter/region while the other two can still form a majority, subject to connectivity and leadership rules.

In return, when the leader writes, at least one remote follower must participate to form quorum; WAN sits on the commit path.

### 17.2. Five Voters Distributed 2–2–1

```text
A: 2 voters
B: 2 voters
C: 1 voter

Majority = 3
```

No region holds three voters, so every majority spans multiple regions.

Losing all of A leaves B2+C1 = three voters able to form majority. Losing B leaves A2+C1 = three; losing C leaves A2+B2 = four. This placement favors surviving any single region loss on voting counts, though leader election, data placement, storage, and network topology still matter.

### 17.3. Witnesses/Arbiters Do Not Equal Data Replicas

A witness participates in voting without holding application data like a full replica. It helps structure voting without adding data copies for recovery.

When counting "quorum," clarify whether you mean **leadership/voting quorum** or **durable data write quorum** under the engine's protocol.

### 17.4. Leader Locality and Failover

Placing the leader in A slows writes from B users since requests travel to A and then await quorum. Moving the leader to B speeds up B users while slowing A users.

Good design evaluates writer distribution, read/write ratios, inter-region RTTs, election times, and failure policies.

## 18. Active–Passive vs. Active–Active Multi-Region

### 18.1. Active–Passive

```text
Region A: primary writer
Region B: standby/replica

Writes -> A
Reads -> A or B per policy
```

Advantages:

- Single write-ordering authority for resources in scope.
- Simpler prevention of concurrent conflicting writes.
- Supports disaster recovery when replication and failover are sound.

Trade-offs:

- Writers in B incur WAN latency reaching A.
- Requires failover/fencing mechanisms if A fails.
- B may miss recent writes if replication is asynchronous.
- Must define RPO, RTO, and unknown-outcome handling.

### 18.2. Active–Active

```text
Region A: accepts writes
Region B: accepts writes
A <---- replication ----> B
```

Advantages:

- Shorter write paths closer to users.
- Increases ability to keep accepting operations locally per region.

Trade-offs:

- Concurrent writes can conflict.
- Needs versioning/conflict resolution/CRDTs/quotas or ownership partitioning.
- Never assume inventory, uniqueness, and permissions stay intact purely via eventual convergence.
- Must define behavior when regions become isolated.

### 18.3. Active–Active Can Use Per-Key Ownership

One approach partitions resource ownership:

```text
Tenant T01 -> owner Region A
Tenant T02 -> owner Region B
```

Each key/aggregate has only one region authorized to decide writes, while other regions forward commands to the owner. This reduces conflicts while still incurring WAN costs for tenants far from their owner.

If ownership migrates during failover, proper fencing/epochs or transactional handoffs are needed to prevent **two owners writing concurrently**.

## 19. Read-Your-Writes Across Multiple Regions

A user creates an Order in Region A, and the next GET routes to Region B:

```text
POST /orders -> Region A, local quorum ACK
GET /orders/O1001 -> Region B, stale replica
```

If UX promises "once created, you immediately see the order," design for it:

- Read from the authoritative region.
- Pass session tokens/revisions across requests.
- Wait for local replicas to reach a minimum revision.
- Or pin GET requests to a region holding matching guarantees.

### 19.1. Sticky Region Is Neither Universal Nor Absolute

Pinning clients to Region A simplifies read-your-writes, yet:

- Mobile clients switch networks or load balancers fail over.
- Region A can disconnect.
- Caches inside Region A can still be stale.
- Sessions do not last forever.

Define **scope and lifetime of guarantees**, rather than relying on sticky routing as an implicit assumption.

### 19.2. Monotonic Reads

If a user saw Order version 10 in A, and then API B returns version 9, that is **regressing observed versions**. Session/minimum revisions or authoritative reads prevent this within the promised scope.

### 19.3. Causal Consistency

When comments depend on posts, multi-region reads must consider causal ordering. A Comment event arriving in B before CreatePost can make projections render "a comment on a nonexistent post."

Use event dependencies, per-aggregate ordering, or causal tokens — never treat local quorum alone as cross-service causal consistency.

## 20. Global Unique Constraints: Both Regions Read "Not Found"

Suppose usernames must be globally unique. Both regions receive:

```text
Region A:
  QUERY username="an" -> not found
  CREATE username="an" -> local ACK

Region B:
  QUERY username="an" -> not found
  CREATE username="an" -> local ACK
```

The two local quorums do not overlap; if each region allocates usernames independently, **two owners can be created**.

### 20.1. Never Rely on Read-Before-Insert

Even a strong read followed by an unconditional insert leaves a race window between reading and writing.

You need:

- Atomic unique/conditional writes at a globally scoped authoritative source.
- An identifier allocation service with clear ownership.
- Appropriate transactions/consensus for key reservations.
- Or namespace partitioning by region if business rules allow.

### 20.2. Choose Uniqueness Scope Intentionally

```text
Global username:
  "an" appears only once system-wide

Tenant-local username:
  (tenantId, normalizedUsername) unique
```

Never pay global coordination costs for constraints that only need tenant-local uniqueness. Conversely, never model local uniqueness if the API promises globally unique usernames.

## 21. Inventory and Limited Resources Across Multiple Regions

Total stock is 10. Both regions see 10 prior to replication:

```text
A reserves 7
B reserves 6
```

If each accepts independently, total reservations = 13, exceeding 10, even though each region stays non-negative on its local snapshot.

### 21.1. Single Global Arbitrator

Route all reservations for a given SKU through one authoritative writer/transaction/conditional record. In return, distant writers pay WAN latency or fail when the owner is unreachable.

### 21.2. Quota Escrow / Pre-Allocation

Another option:

```text
Total stock 10
Region A allocated quota 6
Region B allocated quota 4
```

Each region reserves only within its own quota; rebalancing quotas across regions uses a safe transfer protocol. This avoids cross-region coordination on **every** reservation, yet:

- Unused quota in A can leave B locally out of stock despite system-wide inventory.
- Quota transfers must prevent double-allocation.
- Must handle returns, cancellations, and disconnected regions.
- Must audit total quotas plus reservations.

This changes **the resource ownership model**, not merely switching `LOCAL_QUORUM` to `QUORUM`.

## 22. Cross-Region Durability Differs from Read Consistency

A write achieving local quorum in A may **survive losing one node in A**, yet may not survive losing all of Region A if B lacks the update.

Conversely, a write achieving global quorum across A+B exists in both regions, yet if an operator accidentally deletes it and the delete replicates, both regions lose the logical data.

Distinguish:

| Property | Question |
| --- | --- |
| Read consistency | Which versions can readers observe? |
| Write acknowledgment | How many and which replicas must ACK? |
| Local durability | Under which policy did nodes persist logs/data? |
| Regional durability | Does node/AZ/region loss drop ACKed writes? |
| Replication lag | How far behind are other regions? |
| Backup/PITR | Can accidental deletes restore to an earlier time? |
| Availability | When a region fails, which read/write paths stay up? |

**Quorums do not replace backups, snapshots, and point-in-time recovery.**

### 22.1. RPO and RTO

- **RPO:** acceptable data loss on recovery.
- **RTO:** target time to restore service.

Fast local ACKs with slow cross-region replication may miss near-zero RPO on total region loss. Waiting for remote ACKs protects certain failures better, yet does not yield low RTO if manual failover takes a long time.

### 22.2. Backups Are Not Quorum Reads

Backups/PITR restore historical data; they do not make Region B's normal read APIs see fresh writes immediately.

## 23. Network Partition Between Two Regions

Assume all nodes inside A communicate internally, all nodes inside B communicate internally, while the A–B WAN link is severed.

```text
Region A [A1 A2 A3]  X  [B1 B2 B3] Region B
```

### 23.1. Local Quorums Allow Local Decisions

A can meet its own local quorum; B can meet its own local quorum.

If both sides allow writing **the same key** without ownership or consensus rules, the system creates two competing histories. Once connectivity returns, conflict resolution is required.

### 23.2. Global Majority 4/6 Is Unreachable

Each side has only 3/6 replicas, so neither reaches majority four; operations requiring global majority cannot be confirmed.

This is how a system prioritizes avoiding conflicting commits during partitions by reducing availability of quorum-requiring operations.

### 23.3. Not Every Network Failure Is a Complete Partition

RTT spikes past timeouts can make clients see **quorum unmet** even though messages eventually arrive. Failure detectors may suspect dead replicas and trigger failover.

Therefore specs must state:

- Before **what deadline** must quorum be reached?
- When one region slows down, does the coordinator wait or fail?
- Could a write timeout have already committed?
- Does the system ever auto-downgrade CL or fall back to local reads?
- How is data reconciled upon recovery?

## 24. Failover and the Risk of Two Writers Believing They Are Leader

Suppose A owns an aggregate. A loses connectivity and B is promoted as the new owner. When the network recovers, A may still have a worker processing an old request.

```text
T0: A owner epoch=41
T1: severe network delay, system suspects A lost
T2: B owner epoch=42
T3: B writes new version
T4: old worker in A keeps sending writes with epoch=41
```

If the write target **fails to verify epochs/fencing tokens**, the stale writer can corrupt the new state.

### 24.1. Fencing

Systems use monotonically increasing generations/epochs/terms to reject stale writers. Yet tokens only work when **the authoritative resource enforces the check**, not when clients merely log tokens.

### 24.2. Write Timeouts and Unknown Commits

During failover, a client can time out after commit but before ACK. Retrying in the new region with a different operation ID risks duplicate side effects.

Use idempotency keys and operation-status lookups rather than treating timeouts as proof no write happened.

### 24.3. Switching Regions Does Not Mean Having the Latest Data

A lagging standby region may miss recent writes per replication policy. Failover runbooks must define:

- Up to what lag is promotion permitted?
- How are writes stranded in the old region reconciled?
- Can writes be paused briefly to curb split-brain?
- When the old owner returns, how does rejoining/catch-up work?

## 25. Cross-Region Latency and Coordination Cost

A write path may include:

```text
Client -> API
API -> Coordinator
Coordinator -> Local replicas
Coordinator -> Remote replicas
Coordinator waits for policy
Coordinator -> API -> Client
```

Conceptual formula:

\[
T_{\text{write}} \approx
T_{\text{routing}}+T_{\text{coordination}}+
T_{\text{storage}}+T_{\text{response}}
\]

Phases can overlap, and consensus transactions may take multiple round trips. Hence **do not apply one fixed RTT count to all systems**.

### 25.1. Example ACK Timing Model

Assumptions for illustration only:

```text
Client -> Coordinator and response: 10 ms
Local quorum ACKs after:           7 ms
Global quorum ACKs after:        125 ms
Per-region quorum ACKs after:    150 ms
Other processing/storage:          5 ms
```

Summing critical-path phases in a toy model:

| Policy | Illustrative Estimate |
| --- | ---: |
| Local quorum | 10 + 7 + 5 = 22 ms |
| Global quorum | 10 + 125 + 5 = 140 ms |
| Each-region quorum | 10 + 150 + 5 = 165 ms |

These figures **are not measurements of Cassandra/MongoDB/DynamoDB**; they illustrate the cost of awaiting remote-region replies.

### 25.2. When p99 Far Exceeds p50

A WAN replica averaging 120 ms may occasionally take 700 ms due to queuing or packet loss. If policy awaits that reply, **tail latency** degrades even while all nodes stay reachable.

Measure separately:

- p50, p95, p99 write ACK by CL.
- Requests exceeding deadlines.
- Per-replica and per-region latencies.
- Pending RPCs and retries.
- Replica apply lag.
- Queue depth and compaction/I/O pressure.

### 25.3. Little's Law and In-Flight Requests

In a steady-state system:

\[
L=\lambda W
\]

where `λ` is throughput (requests/second), `W` is time in system (seconds), and `L` is average in-flight requests.

At 1,000 requests/s:

- 20 ms latency → ~20 in-flight.
- 200 ms latency → ~200 in-flight.

A cross-region quorum choice adding 180 ms increases pressure on connection pools, memory, retries, and queues — not just single-user responsiveness.

## 26. Operational Costs of Multi-Region Replication

Beyond latency and consistency, assess:

- **Cross-region egress/transfer costs:** every write and repair moves data across regions.
- **Storage costs:** extra copies, snapshots, and log retention.
- **Repair/backfill traffic:** lagging copies or new nodes stream large volumes.
- **Data residency:** corporate/legal rules on where data sits.
- **Network dependencies:** WAN outages, DNS, private links, routing.
- **Operational complexity:** multi-region monitoring and runbooks.
- **Failover drills:** ability to restore safe operation.
- **Security:** encryption, admin access, cross-region key management.

A "wait for every region" write policy raises transfer/sync costs without replacing backups and integrity monitoring.

## 27. Sensitive Data and Cross-Region Authorization

If a customer in A has access revoked while B has not yet received the revocation:

```text
A: permission=REVOKED, version=42
B: permission=ACTIVE, version=41
```

An API in B reading local eventual state and allowing file downloads violates security expectations.

You may need:

- Authoritative permission checks.
- Minimum revocation versions/watermarks.
- Fail-closed behavior when verification fails.
- Stricter permission sync than catalog/suggestion data.
- Appropriate token/permission cache bounds.

**Permission data consistency is part of the threat model**, not merely UI convenience. Never use stale local reads to grant access when business contracts demand immediate revocation.

## 28. Multi-Region Transactions: ACK Counts Do Not Replace Atomic Commits

A money transfer:

```text
Account A in shard/region 1: -100
Account B in shard/region 2: +100
```

Per-record quorums do not prove both updates commit together. Atomic multi-record changes require product-supported transactions or ledgers/workflows with explicit invariants.

### 28.1. Two Phases Cannot Be Reduced to "W=4"

A distributed transaction may go through:

1. Read/validate.
2. Lock/prepare.
3. Commit coordination.
4. Log writes.
5. Final response.

Each phase can involve WAN RTTs, increasing latency even without partitions.

### 28.2. Snapshot Isolation and Write Skew

Two transactions both read two doctors on call, and each takes one off duty by updating **two different rows**. Both can commit and break the "at least one doctor on call" invariant if isolation permits write skew.

Quorum write ACKs do not protect this invariant. Strong enough transaction isolation or a coordinated write point is required.

### 28.3. Sagas and Eventual Workflows

An end-to-end synchronous step may be replaced by:

```text
Reserve locally -> status=PENDING
Replicate/authorize payment
Confirm globally or compensate
```

This shortens the initial response while changing semantics:

- `PENDING` is not `COMPLETED`.
- Compensation actions may be needed.
- Side effects must be idempotent.
- Out-of-order events must be handled.
- Users must know which state is final.

Never return `COMPLETED` simply because a local quorum ACKed when mandatory business steps are still pending.

## 29. Retries and Idempotency in Cross-Region Writes

A request sent to A times out, and the client retries via B:

```text
POST /reservations requestId=R100 -> A
A commits per policy, yet ACK is lost

Client retries -> B
B does not know R100 yet
B creates a second reservation
```

If idempotency records live only locally in A and B has not caught up, both regions can process **the same request** twice.

### 29.1. An Idempotency Key Must Have the Right Scope

Decide:

- Is the idempotency key unique per tenant/operation or globally?
- Which region has authority to record/accept that key?
- On region failover, can B verify whether A already processed the operation?
- Are keys stored durably with sufficient retention?
- Do idempotency state and business effects update atomically?

Simply adding an `Idempotency-Key` header without cross-region verification does not guarantee exactly-once business effects.

### 29.2. Never Record PROCESSED Separately from Business Effects

```text
Write idempotency=PROCESSED
Crash before decrementing stock
```

or:

```text
Decrement stock
Crash before writing idempotency=PROCESSED
```

Both fail. Use transactions, aggregate operation states, or reconciliation.

### 29.3. Retry Budgets

Slow WANs can trigger retry storms. Enforce:

- End-to-end deadlines.
- Exponential backoff/jitter for transient errors.
- Bounded retries.
- Circuit breakers/admission control under overload.
- Distinguishing CAS conflicts, throttling, and unknown commits.
- Never silently falling back from global quorum to local quorum while returning the same success semantics.

## 30. When to Choose Local, Global, or Per-Region?

| Requirement | Candidate Choice | Conditions Never to Ignore |
| --- | --- | --- |
| Recommendation lists tolerating a few seconds of staleness | Local replicas/caches | Lag SLO, invalidation, source of truth |
| High-volume telemetry tolerating bounded loss per policy | Local writes/batches | RPO, retries, replay |
| Orders needing immediate read-back in same region | Local quorum + session/read policy, or strong source per engine | Read-your-writes, failover |
| Orders requiring confirmed remote-region copy before ACK | Appropriate cross-region ACK policy | Placement, disk ACK semantics, deadlines |
| Globally unique usernames | Global owner/conditional ops/consensus | Never two local check-then-inserts |
| Shared finite inventory across two regions | Global owner or safe quota escrow | Total quota, idempotency |
| Multi-region payments/ledgers | Transactions/ledgers with strict invariants and failure models | RPO/RTO, audits, atomicity |
| Search analytics | Async replication/read models | Watermarks, backlogs, convergence |
| Security/revocation access checks | Authoritative/min-version/fail-closed | Never read permissions from stale replicas |
| Regional DR | RPO-aligned replication + restore/failover runbooks | Quorum availability, split-brain |

**Choose per access pattern and invariant**, rather than forcing one fixed CL on every operation just for simple config.

## 31. Consistency Contract Template for Multi-Region Data

An under-specified description:

> "The system uses global quorum, so data across regions is always consistent."

A verifiable specification:

> For `CreateOrder` on the `Order` partition in cluster X version Y, writers reside in Region A and writes require policy W. A write is `COMMITTED` only after an ACK meeting policy W. `GetOrder` in Region A uses read path `R_A`; `GetOrder` in Region B uses `R_B` with session/minimum revision if the API promises read-your-writes. Search and analytics carry separate replication lag SLOs. If Region B is lost, `CreateOrder` returns an error or `pending` rather than downgrading ACK levels. Data loss bounds, recovery, and timeouts are governed by failure model F.

### 31.1. Required Specification Items

| Item | What Must Be Documented |
| --- | --- |
| Product/version | Cassandra, MongoDB, DynamoDB mode, etc. |
| Data partitioning | Partition key/shard, data ownership |
| Topology | Nodes/voters, per-DC/region RF, AZ placement |
| Write CL/concern | LOCAL, global, each-DC, majority, transactions |
| Read CL/concern | Local, global, primary, strong/eventual |
| Quorum membership | N of which set, which nodes count |
| Acknowledgment | Message receipt, log, sync, commit |
| Sessions | Read-your-writes, monotonic reads, min revision |
| Cross-region replication | Sync/async, lag, replay |
| Concurrent writers | Single writer, multi-leader, CAS, conflict rules |
| Failure model | Node/AZ/region/partition, timeouts |
| Durability | WAL/journal, RPO, backups, PITR |
| Read models | Whether caches/GSIs/search/analytics fall under contract |
| SLOs | p95/p99 latency, convergence lag, availability |
| Testing | Failover, delayed WAN, conflicts, restores |
| Exceptions | Which operations are excluded |

### 31.2. Do Not Conflate Three Distinct Claims

- **Engine guarantee:** per product docs under exact topology/mode.
- **Application guarantee:** after accounting for caches, routing, idempotency, sessions, and source of truth.
- **Operational SLO:** measured percentage of requests/replication meeting latency or convergence targets.

An engine guaranteeing local quorum does not turn an edge cache in another region into read-your-writes.

## 32. Observing and Monitoring Multi-Region Data

| Metric | Purpose |
| --- | --- |
| `write_ack_latency_by_cl` | Wait cost of each write policy |
| `read_latency_by_cl` | Read-path and consistency impact |
| `cross_region_rtt_p95_p99` | Track WAN links |
| `replica_apply_lag_by_region` | Which regions fall behind |
| `quorum_timeout_count` | Missing ACKs before deadline |
| `unavailable_replica_count` | Non-participating replicas |
| `leader_change_count` | Elections/failovers |
| `unknown_commit_outcome` | Timed-out requests with unverified commit state |
| `idempotency_duplicate_count` | Duplicate retry handling |
| `session_revision_violation` | Reads returning below minimum revision |
| `repair_backlog` | Replicas missing data needing repair |
| `oldest_unreplicated_change_age` | Tracks stuck/unconverged changes |
| `search_visibility_lag` | Derived index pipeline lag |
| `transaction_abort_conflict_count` | Multi-record/cross-region contention |
| `backup_age_and_restore_test` | Recovery readiness on region loss |
| `data_reconciliation_mismatch` | Source-vs.-replica discrepancies |

### 32.1. Break Down by Region

A global average can hide severe skew:

```text
A -> B: p99 apply lag = 0.3 s
A -> C: p99 apply lag = 8 s
```

If users in Region C read stale data, a cluster-wide average hides it. Track per region/DC, hot partitions, consistency levels, operation types, and read paths.

### 32.2. Do Not Measure Only Successful Events

If monitoring measures lag only on **already applied** events, events stuck in queues vanish from metrics. Track:

- Age of oldest unreplicated change.
- Pending event count.
- Replay failure rates.
- Gaps/missing revisions.
- Read-your-writes failure counts.

## 33. Two-Region Quorum Testing

Choose a **dedicated, authorized, recoverable environment** mirroring critical production components.

### 33.1. Local Write and Remote Read Test

1. Write key K with revision V in A, awaiting `LOCAL_QUORUM` ACK.
2. Immediately read K in A using local read policy.
3. Immediately read K in B using local read policy.
4. Record observed revision and replication lag.
5. Repeat many times across varying load levels.

Purpose: verify observed behavior under real conditions rather than assuming one lucky read proves cross-region sync.

### 33.2. Slow Network Without Partition Test

Delay RPCs between A and B while keeping delivery intact:

- Measure p50/p95/p99 for local/global/each write ACKs.
- Record timeouts and retries.
- Watch in-flight requests and connection pools.
- Check whether the app accidentally downgrades CL on timeout.

### 33.3. Single-Region Loss Test

In the test environment:

- Shut down B in a controlled manner.
- Verify local A writes still succeed.
- Verify global quorum/each quorum reject properly per policy.
- Confirm APIs never return `COMMITTED` when mandatory policies fail.
- Recover B and observe replication/repair.

Results apply only to the tested topology, version, and failure mode; never treat them as proof for every production outage.

### 33.4. Cross-Region Conflict Test

Have two actors write the same key concurrently:

```text
A: set order=CANCELLED, version=7
B: set order=CONFIRMED, version=7
```

Verify:

- Does the system block one write or ACK both?
- If both ACK, how does conflict resolution decide?
- Is either actor's intent silently dropped?
- Do read models expose intermediate states?
- Are any invariants broken?

### 33.5. Unknown Commit and Idempotency Test

Delay/drop responses after the database may have committed, then retry the exact operation ID through the other region. Verify zero duplicate business effects.

### 33.6. Restore and Failback Test

If B is promoted after A fails, bring A back and restore ownership safely. Check revisions/epochs, unreplicated data, backups/PITR, and reconciliation.

**Never inject partitions or delete data in production just to verify lesson concepts.**

## 34. Practical Scenario Analysis Table

| Scenario | Risk | Mitigation Direction |
| --- | --- | --- |
| Local write ACK in A, immediate read in B | B returns stale copy | Minimum version, authoritative read, or bounded wait |
| Cluster-wide quorum needs remote ACKs | WAN latency slows writes | Placement/locality, adjust policy per invariant |
| B lost while A survives | Global quorum unreachable | Fail per contract or controlled ownership/policy shift |
| Multi-leader accepts writes in A and B | Conflicts and lost updates | CAS/consensus/owner/quotas/conflict resolution |
| Global majority concentrated in one region | Losing that region loses quorum | Spread voters across failure domains |
| GSI/search in B not updated yet | Reads miss items | Never treat projections as sole decision authority |
| Client timeout after commit in A | Retry in B duplicates | Cross-region idempotency and operation lookup |
| Long replica lag | Causal/session reads break | Watermarks, min revisions, monitoring |
| One AZ lost | Quorum can fail if placement is poor | Multi-AZ replica/voter placement |
| Delete has not reached B | Old data may resurrect | Engine-appropriate tombstones/repair/retention |
| Old backup restored | Deleted data resurrects | Replay logs/deletes and reconcile |
| Access revoked in A | B grants old permissions | Authoritative authz/fail-closed |
| Hot partition on one leader | Queuing and high p99 | Sharding/ownership/batching without dropping invariants |

## 35. Practice Exercises

### Exercise 1 — Local and Global Quorums

Two regions A and B each hold three replicas of key K.

**Questions:** What is local majority in each region? What is global majority?

**Hint:** Local = 2/3; global = 4/6.

### Exercise 2 — Comparing Global and Each Quorums

With RF_A=RF_B=3, a write gets ACKs from A1+A2+A3+B1.

**Questions:** Are global `QUORUM` and `EACH_QUORUM` satisfied?

**Hint:** Global 4/6 is met; `EACH_QUORUM` is not because B has only one ACK and needs at least two.

### Exercise 3 — Three Regions

A, B, and C each have RF=3.

**Questions:** What is global majority? How many total ACKs minimum does per-region quorum require?

**Hint:** N=9, global Q=5. Each-region 2+2+2=6.

### Exercise 4 — Losing Region B

Two regions 3+3. B is totally lost; A keeps three nodes.

**Questions:** Do `LOCAL_QUORUM` in A, overall `QUORUM`, and `EACH_QUORUM` still meet their counts?

**Hint:** Local A can succeed; global 4/6 and each 2+2 fail.

### Exercise 5 — Quorum Intersection

N=6, W=4, R=4.

**Questions:** How many replicas must the two sets share at minimum? Is that enough to prove all transactions are linearizable?

**Hint:** At least `4+4-6=2`; not enough without protocols and additional assumptions.

### Exercise 6 — Local A to Local B

A writes at `LOCAL_QUORUM` and B reads at `LOCAL_QUORUM` immediately after.

**Questions:** Must the two local quorums intersect?

**Hint:** No, they can be disjoint regional replica sets. B can be stale until replication arrives.

### Exercise 7 — Counting Voting Members

Five voting members placed: A3, B1, C1.

**Questions:** Does replica-set majority force an ACK from outside A?

**Hint:** No; A can form a three-node quorum on its own. Check placement and vote rules.

### Exercise 8 — 2–2–1 Placement

Five voters placed A2, B2, C1.

**Questions:** How many voters does majority need? Can it form entirely inside one region?

**Hint:** Q=3; no single region has three. Quorum must span at least two regions.

### Exercise 9 — Cassandra EACH_QUORUM

Topology east3+west3; west has only one available replica, east has all three.

**Questions:** How do `QUORUM` writes and `EACH_QUORUM` writes behave differently?

**Hint:** Global `QUORUM` 4/6 can succeed with 3+1; `EACH_QUORUM` needs west=2 and fails.

### Exercise 10 — Cross-Region Read-Your-Writes

Client writes version 21 in A, then B returns version 20.

**Questions:** If the API promises read-your-writes, what must happen?

**Hint:** Authoritative read/min revision/session, wait for B to catch up, or return not-ready; never mark version 20 as latest.

### Exercise 11 — MongoDB Majority

A replica set has three voters in A and two outside A.

**Questions:** Does `w:"majority"` prove the remote region ACKed?

**Hint:** No; inspect quorum membership/placement and version ACK rules.

### Exercise 12 — DynamoDB

A global table spans three regions, and a team wants to compute `LOCAL_QUORUM=2` from the three-region count.

**Questions:** Why is that invalid?

**Hint:** DynamoDB does not expose Cassandra-style CL models; rely on service contracts, modes, read/write semantics, and supported operations.

### Exercise 13 — Redis WAIT

Client `WAIT`s for two replicas to receive a write.

**Questions:** Can you conclude linearizable commits and zero regional data loss?

**Hint:** No. `WAIT`/ACK, persistence, failover, and read consistency are distinct mechanisms.

### Exercise 14 — Inventory

Total stock=10. A and B both see 10; A reserves 7 and B reserves 6 via local writes.

**Questions:** Which invariant broke, and how can it be fixed?

**Hint:** Total reservations exceed 10. Use a global owner/conditional write or safely allocated quota escrow.

### Exercise 15 — Unique Usernames

A and B both check local indexes for a username, see nothing, and insert concurrently.

**Questions:** Do local quorums protect global uniqueness?

**Hint:** Not when coordination sets are disjoint; use a globally authoritative allocator/constraint.

### Exercise 16 — Quorums and Latency

A1/A2/A3 reply in 4/6/8 ms; B1/B2/B3 reply in 115/130/180 ms. Parallel requests.

**Questions:** In a simple wait model, roughly how fast do local 2, global 4, and each 2+2 complete?

**Hint:** Local ~6 ms; global ~115 ms; each ~130 ms, excluding other phases.

### Exercise 17 — Timeout After Commit

A write committed in A, yet the client timed out and retried in B before replication.

**Questions:** What mechanism prevents creating two orders?

**Hint:** Cross-region scoped idempotency and operation lookup tied to the authoritative write source.

### Exercise 18 — Failover and Fencing

A was old leader at epoch 41, B was promoted to epoch 42, then A wakes up.

**Questions:** Why is token 41 insufficient if only logged?

**Hint:** The data source must reject stale-epoch writers; fencing must be enforced.

### Exercise 19 — Cross-Region Consistency and Security

User access is revoked in A while B holds an older version.

**Questions:** Should B's API keep granting access from stale caches?

**Hint:** For revocation-sensitive actions, verify authoritatively/minimum revision or fail closed per security contract.

### Exercise 20 — RPO/RTO

A ACKs locally, B lags by 30 seconds, then A fails totally.

**Questions:** Can you claim RPO=0 for region loss based on local quorum alone?

**Hint:** No. Evaluate cross-region durable replication and real recovery contracts.

### Exercise 21 — Building a Failure Matrix

For three regions with differing placements, fill in:

| Failure | Local Quorum in Surviving Region | Global Majority | Per-Region Quorum | Where Is Latest Data? |
| --- | --- | --- | --- | --- |
| One node in A dies | ? | ? | ? | ? |
| Entire Region B dies | ? | ? | ? | ? |
| WAN A–B delayed 500 ms | ? | ? | ? | ? |
| Partition splits two regions | ? | ? | ? | ? |
| Client timeout after ACK | ? | ? | ? | ? |

**Hint:** Specify RF, voter counts, CL, topology, and write policy before concluding. Never fill cells using generic "NoSQL" assumptions.

### Exercise 22 — Writing a Consistency Contract

Design three endpoints:

```text
POST /orders
GET /orders/{id}
GET /orders/search
```

**Questions:** Which endpoint needs authoritative reads, which can be eventual, and what happens if a remote quorum times out?

**Hint:** `CreateOrder` becomes `COMMITTED` only after proper policy; `GetOrder` uses read-your-writes/min revision when needed; `SearchOrders` carries a separate lag SLO. On quorum timeout, handle unknown/pending states without silently weakening guarantees.

## 36. Multi-Region Replication/Quorum Design Workflow

### Step 1 — Identify Authoritative Data

List keyspaces/collections/tables, partition keys, uniqueness/invariant scopes, and source-of-truth types. Never let search/caches decide business state arbitrarily.

### Step 2 — Draw Topology

Record precisely:

```text
Regions / data centers:
AZs/racks:
Replica count per key per DC:
Voting vs data-bearing members:
Leader/primary/coordinator placement:
Cross-region links:
```

### Step 3 — Calculate Quorums per Protocol

Where supported, compute local/global/per-region quorums from replica membership. Distinguish consensus majorities, Cassandra CLs, MongoDB write concerns, and managed services that hide quorum sizes.

### Step 4 — Pick Write Policies by Invariant and RPO

Ask whether data can be lost on node/AZ/region loss; if not, require a product-supported and verified cross-region/durability commitment. Raising write concern alone never replaces resolving concurrent writers.

### Step 5 — Pick Read Policies by Session and UX

After writing, must users see changes immediately? How much staleness is acceptable? Do reads hit leaders, local replicas, GSIs, or caches? Are min revisions/causal tokens needed?

### Step 6 — Simulate Network Failures

Trace single-node loss, single-AZ loss, single-region loss, WAN partitions, and high WAN latency. Document which operations keep running and which must reject.

### Step 7 — Budget Latency

Measure WAN RTTs, coordination phases, local/remote latencies, and tail behavior. Set timeouts, retry budgets, backpressure, and which endpoints may run asynchronously.

### Step 8 — Design Concurrent-Write Handling

Use single owners, CAS, globally scoped uniqueness, quota escrow, transactions, or domain-approved conflict resolution rules.

### Step 9 — Define Backups, Repair, and Failover

Define RPO/RTO, snapshots/PITR, repair cadence, leader fencing, and post-recovery reconciliation. Quorums never replace these mechanisms.

### Step 10 — Test and Publish the Contract

Run cross-region integration tests and controlled failure drills. Docs must specify **product/version, scope, topology, write/read policies, failure model, SLOs, and exceptions**.

## 37. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Quorum is the count of living servers cluster-wide." | Quorum binds to the replica/voter set of an object/operation |
| "`LOCAL_QUORUM` means 2 ACKs in any region." | Local binds to the engine-defined DC/region |
| "`GLOBAL_QUORUM` means all regions hold the data." | Global majority may exclude some regions |
| "`EACH_QUORUM` and global quorum are identical since both need 4 ACKs." | ACK distribution requirements differ |
| "Majority must always touch at least two regions." | A region holding a majority of voters can form quorum alone |
| "`R+W>N` guarantees linearizability." | Protocols, ordering, and further assumptions are needed |
| "Local write in A + local read in B is always fresh." | The two quorums can be disjoint |
| "Majority write ACK means all replicas synced." | Other replicas can still lag |
| "Quorum writes prevent lost updates automatically." | CAS/conditional updates/transactions are needed |
| "`EACH_QUORUM` works for all read types." | Check operation type and engine support |
| "MongoDB majority is a per-region quorum." | It is a replica-set majority per rules, not per-region |
| "DynamoDB with 3 regions means CL=2." | Managed services have distinct contracts, not Cassandra CLs |
| "Redis `WAIT` equals durable consensus." | Replica ACKs differ from commit/persistence/failover |
| "Without partitions, remote regions can be ignored." | WAN latency and replication lag still exist |
| "Active–active has no conflicts." | Concurrent writers produce conflicts |
| "Replicas in two regions replace backups." | Accidental deletes replicate too |
| "Timeout means write failed." | Writes may commit before ACK loss |
| "Fastest option is always best." | Weigh invariants, RPO, UX, and availability |
| "Strong quorum means search is always fresh." | Search/CDC/caches are derived views with separate lag |
| "One failover test proves all failures." | Tests cover only the tested topology/failure model |

## 38. Conclusion

**Local quorums, global quorums, and per-region quorums differ in which replicas must participate in confirmation**, not merely in raw ACK counts. With two regions holding three replicas each, a local quorum may need two ACKs in one region; a global majority needs four ACKs out of six; a per-region quorum needs at least two ACKs **in each region**. Both total four ACKs, yet requiring **any 4/6** versus **mandatory 2+2** are two distinct contracts.

Local quorums cut latency and keep local operations running when distant regions fail, without guaranteeing remote reads see fresh data. Global quorums increase cross-region participation and can lower availability during outages; they also **do not automatically create linearizability or multi-key transactions**. Voter placement, leaders, replicas, read policies, and protocol types govern real behavior.

When designing multi-region NoSQL, **diagram topology, compute quorums over the exact member set, trace write/read paths, enforce invariants, specify RPO/RTO, measure WAN latency, and drill failover scenarios**. A trustworthy guarantee is one with explicit **scope, configuration, failure model, and empirical evidence** — never just a "local" or "global" label.
