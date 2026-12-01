# Leader–Follower, Multi-Leader, and Leaderless Models

Suppose a ticketing application keeps three replicas of seat **A12** across three servers. Client A sends a request to hold the seat and receives a **success** response, yet Client B reads from another replica and still sees the seat as **AVAILABLE**. If two people book simultaneously, who truly owns the seat? If the server that just accepted the write crashes, does the acknowledged data survive? And when two regions update the seat concurrently, which outcome must the system choose?

To answer these questions, you must understand **replication topology**, not just count replicas. In distributed NoSQL systems, there are three major design families:

1. **Leader–follower:** one leader has authority to accept or coordinate writes for a data range; followers receive changes propagated from the leader.
2. **Multi-leader:** two or more leaders can accept writes for the same logical object before synchronizing with each other, introducing the possibility of conflicts.
3. **Leaderless:** any coordinator node can send operations to replicas; replicas coordinate via a read/write policy, often explained using **N, R, W** parameters in Dynamo-style designs.

A model's name describes **how write authority and data propagation are organized**, not the entirety of **consistency, atomicity, isolation, durability, latency, or availability**. A system can have per-shard leaders, use quorums to acknowledge writes, use consensus for certain transactions, and allow eventual reads from replicas. Therefore, in NoSQL, you must specify guarantees **per API, per key/partition, and per read–write mode**.

This lesson aims to analyze write/read flows, ACK timing, replication lag, failover, split-brain, multi-leader conflicts, leaderless quorums, hinted handoff, read repair, tombstones, multi-region synchronization, architecture selection, and real-world failure testing.

## 1. What Problem Does Data Replication Solve?

**Replication** means maintaining multiple copies of data across different nodes or failure domains.

Common goals:

- **Fault tolerance:** a single node or drive failure does not destroy the entire dataset.
- **Scaling read throughput:** if the read mode permits, followers/replicas can share read load.
- **Reducing geographic latency:** placing data close to users in different regions.
- **Supporting maintenance:** replacing or upgrading nodes without necessarily taking the service down.
- **Recovery:** new nodes can bootstrap data from healthy replicas.

Replication also introduces new questions:

~~~text
Who accepts writes?
Who is authorized to ACK?
Do we ACK after writing to one node or multiple nodes?
Must reads on other replicas observe a newly ACKed write?
If two nodes lose contact, which side has write authority?
If two replicas hold different versions, which one is right?
If a DELETE happened in one place, can an old value elsewhere resurrect?
~~~

**Replication does not replace backups.** When an erroneous delete is replicated across the cluster, every replica can lose the data together. Backups with separate retention and tested restores remain essential.

## 2. Distinguishing Shard, Replica, Leader, and Coordinator

| Term | Meaning | Do Not Confuse With |
|---|---|---|
| **Shard/partition** | A subset of data split by key or key range | A specific replica |
| **Replica** | One copy of a shard/data subset | An independent shard |
| **Replication factor (RF)** | Target number of copies for a piece of data | Total nodes in the whole cluster |
| **Leader/primary** | Node with write/decision authority for a scope during a term | Always a single node for the entire cluster |
| **Follower/secondary** | Node that learns and applies changes from the leader | Automatically reading the latest value |
| **Coordinator** | Node receiving a request and communicating with replicas | Always the leader |
| **Quorum** | Set/count of nodes required to respond per the protocol | Any majority guaranteeing strong consistency |
| **Epoch/term** | Version of leadership authority or election round | Wall-clock timestamp of data |
| **Replication lag** | How far behind a copy is from reference data/logs | A complete measure of correctness on its own |

For example, a cluster has 12 nodes, data is split into 20 shards, and each shard is replicated three times:

~~~text
Shard S03:
  Replica S03-A
  Replica S03-B
  Replica S03-C

Replication factor of S03 = 3.
Total cluster nodes may be 12.
~~~

If S03 has one leader and S04 has another leader, the system has **multiple leaders cluster-wide**, yet it is still **single-leader per shard**, not multi-leader accepting concurrent writes for the same key.

## 3. Three Models by Request Path

~~~mermaid
flowchart LR
    subgraph ONE["Leader–follower"]
        C1["Client"] --> L["Leader"]
        L --> F1["Follower A"]
        L --> F2["Follower B"]
    end
    subgraph MANY["Multi-leader"]
        CA["Region A Client"] --> LA["Leader A"]
        CB["Region B Client"] --> LB["Leader B"]
        LA <-->|"Replicate / resolve"| LB
    end
    subgraph NONE["Leaderless"]
        C2["Client"] --> CO["Coordinator"]
        CO --> RA["Replica A"]
        CO --> RB["Replica B"]
        CO --> RC["Replica C"]
    end
~~~

In the diagram:

- Leader–follower puts the **primary write path** through the leader, while reads may use followers.
- Multi-leader has **multiple places accepting writes for the same data**, so delayed synchronization can uncover conflicting versions.
- Leaderless assigns no replica as the **long-lived write owner**; the coordinator may vary per request, while quorums and resolvers determine how results are returned.

These three model families do not cover every real-world variant. A system may combine multiple techniques by data tier or operation.

## 4. Leader–Follower: A Single Authoritative Write Path

Suppose order-1001 has status PENDING. A simple write flow:

~~~text
Client
  |
  | update status=PENDING -> RESERVED
  v
Leader of orders shard
  |
  +-- write log/apply mutation
  +-- stream delta/log to Follower 1
  +-- stream delta/log to Follower 2
  |
  +-- return ACK per policy
~~~

Typical steps:

1. The router/driver sends the request to the leader authorized to write for that key or shard.
2. The leader checks write conditions and places the operation into the engine-recognized order.
3. Followers receive mutations or replication logs.
4. Each follower applies the data via the product's mechanism.
5. The client receives an ACK once write acknowledgment conditions are met.

The benefit of one leader per data scope is establishing a **consistent write order**:

~~~text
log position 501: status=PENDING
log position 502: status=RESERVED
log position 503: status=PAID
~~~

Yet that ordering does not replace **business conditions**. If two unconditional requests write PAID and then CANCELLED back-to-back, a leader can apply both in order while still breaking business invariants. You need **conditional updates, version/CAS, or appropriate transactions**.

## 5. ACK, Synchronous, and Asynchronous Replication

**When is a write considered successful?** This is a separate question from whether the leader received the request.

| General ACK Policy | When Is Success Returned? | Benefits | Risks/Trade-offs |
|---|---|---|---|
| Write locally then ACK | Leader meets local threshold | Low latency | Followers may not know the write yet; write loss risk depends on failover/durability |
| Wait for some replicas | Required number of nodes ACK per protocol | Higher durability against certain failures | Must wait on network/replicas; may time out |
| Wait for all target replicas | All replicas in target set ACK | Stronger synchronization condition | One slow replica can block writes |

Terms like **synchronous**, **semi-synchronous**, **asynchronous**, and **majority** do not mean the exact same thing across all engines. When configuring, clarify:

- Did the replica merely **receive** the mutation or **persist it durably**?
- Has the replica **applied** it so reads return the new value, or only logged it?
- Does the ACK protect the write across **leader failover**?
- If a shard is changing leaders, which node set counts toward quorum?
- How is a multi-document/multi-shard transaction ACKed?

**A replica ACK does not mean every reader in every region sees the new data.** A copy may have saved the log yet still not expose that value on its current read path.

## 6. Follower Lag and Stale Reads

Initially x=0 on leader and follower. Client A writes x=1:

~~~text
t1: A write(x,1) to leader.
t2: Leader ACKs per config.
t3: B starts read(x) on follower.
t4: Follower finally receives/applies x=1.
~~~

If B reads at t3 and gets **0**, it observed a stale version.

- If the follower read API advertises **eventual consistency**, the stale read may fall within the contract.
- If the API advertises **linearizability** for the same object, B starting after A's ACK and still seeing 0 (with no write back to 0) violates the real-time guarantee.
- If the read **overlaps the write**, a stale value alone does not prove a linearizability violation.

Common strategies:

1. **Authoritative read:** read via the strong path supported by the engine.
2. **Session token:** track the version/log position just written; accept reads only once at or past that mark.
3. **Session read-your-writes:** driver or application pins read routing/session per contract.
4. **Tolerate staleness:** design UI clearly for in-progress states while basing final decisions on conditional writes.

**Reading from the leader is not an unconditional promise of linearizability**: a leader can lose authority, face a network partition, or change terms; the protocol and API must protect reads under those conditions.

## 7. Example Read Model vs. Source of Truth

A ticketing app may intentionally use two paths:

~~~text
GET /shows/07/seats
  -> cache or follower
  -> allows staleness within display SLO

POST /shows/07/seats/A12/claim
  -> conditional write on authoritative source
  -> only one valid reservation is recognized

GET /reservations/res-9001/authoritative
  -> strong read per product guarantee
~~~

A screen may occasionally still show **AVAILABLE** after a seat has been claimed. That can be an acceptable UX trade-off. But when Client B actually **claims** the seat, the source of truth must re-verify the condition rather than trusting the cached value.

This allows the system to scale read-heavy workloads without trading away **decision correctness**.

## 8. Leader Failover and Log Ownership

When a leader fails, a follower can be elected as the new leader:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Old Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    C->>L: write x=1
    L-->>C: ACK per write concern
    Note over L: Connection lost
    F1->>F2: Election/coordination
    Note over F1,F2: Determine valid term and log
    C->>F1: Retry or read
    F1-->>C: State per new protocol
~~~

The procedure may include:

- Detecting an unresponsive leader via heartbeats/timeouts.
- Holding an election per engine quorum/term rules.
- Choosing a node with suitable state/logs.
- Re-routing clients/drivers.
- Verifying ACKed writes and resolving UNKNOWN operations.
- Catching up or reconciling the old node when it returns.

**Failover is not always instantaneous.** There may be brief write-unavailable windows, routing retry errors, client timeouts, and operations with undetermined outcomes.

## 9. Split-Brain and Fencing

Suppose:

~~~text
Before failure:
  L is leader; F1, F2 are followers.

After network partition:
  Group 1: L isolated.
  Group 2: F1, F2 can reach quorum.
~~~

If **old L** keeps ACKing writes as leader while Group 2 elects a new leader and ACKs conflicting writes on the same key, **split-brain** occurs.

Related safeguards:

- **Term/epoch:** identifies a new leadership term.
- **Quorum election/commit:** prevents an unauthorized minority from committing.
- **Fencing token:** downstream targets reject commands bearing an older ownership version.
- **Log reconciliation:** handles log entries outside the recognized history once connectivity returns.
- **Client routing:** drivers stop sending writes to the old leader.

A timed lease alone does not stop a long-paused worker from waking up and writing to an external system. When writes affect payments or external storage, you need **idempotency or fencing enforced by the target system**.

## 10. Lost Writes After Failover Differ from Stale Reads

Consider this history:

~~~text
L receives write x=1.
L returns ACK at local level.
L dies before followers receive the write.
F1 is elected leader, still holding x=0.
~~~

Here, depending on product policy, a weakly ACKed write can be **rolled back/lost after failover**. This is not merely a lagging follower that will eventually catch up.

| Phenomenon | Symptom | What to Inspect |
|---|---|---|
| **Replication lag** | Replica is stale but can catch up | Oplog/log positions, lag, read mode |
| **Weak ACK then lost write** | Previously announced data vanishes after failover | Durability/write concern, election rules |
| **Unknown outcome** | Client times out after sending write | Operation ID, status verification, retry |
| **Conflicting writes** | Multiple places ACK different versions | Conflict versions and resolver |

A financial transaction cannot rely on "having three nodes" and assume zero write-loss risk. You must pick the proper **durability and recovery contract**.

## 11. MongoDB Replica Set as a Leader–Follower Example

In a MongoDB replica set, the **primary** accepts normal writes and **secondaries** track changes via the oplog. Secondary reads may be enabled via read preference, though freshness and read concern carry distinct guarantees.

Example conditional write on a single document:

~~~javascript
const result = db.orders.updateOne(
  {
    _id: "order-1001",
    tenantId: "shop-a",
    status: "PENDING"
  },
  {
    $set: { status: "RESERVED" }
  },
  {
    writeConcern: { w: "majority" }
  }
);

printjson(result);
~~~

Distinguish between:

- **Atomic updateOne on one document:** one operation transitioning document state conditionally.
- **Write concern majority:** returns ACK upon majority confirmation per replica set mechanics.
- **Read concern majority:** reads data that has reached committed status per product semantics.
- **Read concern linearizable:** guarantees real-time reads within supported scope and conditions; not synonymous with majority.
- **Read preference secondary:** allows reading followers; requires understanding staleness/failover limits.

An authoritative read on a supported deployment/version can be illustrated as:

~~~javascript
db.runCommand({
  find: "orders",
  filter: { _id: "order-1001" },
  readConcern: { level: "linearizable" },
  maxTimeMS: 5000
});
~~~

Do not blindly apply linearizable readConcern to every query, collection, or secondary: verify API scope, topology, write concern, and MongoDB version. Administrative commands like step-down/reconfigure must follow runbooks, never ad-hoc production experiments.

## 12. Redis Primary–Replica Also Carries Stale Read Risk

Redis typically runs a primary accepting writes and replicas following behind. Commands like **SET** and **INCR** execute in the instance's ordering mechanism.

~~~redis
SET order:order-1001 PENDING
SET order:order-1001 RESERVED
GET order:order-1001
~~~

A GET from the primary after the corresponding SETs sees the updated state, whereas a GET from a lagging replica may still see PENDING.

Replication, Redis Sentinel/Cluster, AOF/RDB persistence, and replica ACK wait mechanisms are separate pieces. **An ACK from a replica does not automatically mean data was durably fsynced or that every failover preserves full global linearizability.**

If Redis acts as a cache, handle staleness via cache versions/invalidation and fallback to the source of truth. If used as the sole authority for resource locks, carefully evaluate durability, failover, leases/fencing, and idempotency rather than relying solely on SET NX.

## 13. Multi-Leader: Multiple Places Authorized to Write the Same Data

Region A and Region B may both accept writes:

~~~mermaid
flowchart LR
    UA["Region A Client"] --> LA["Leader A"]
    UB["Region B Client"] --> LB["Leader B"]
    LA <-->|"Exchange changes"| LB
    LA --> RA["Follower A"]
    LB --> RB["Follower B"]
~~~

Example profile starting with theme=light:

~~~text
Region A:
  update theme=dark -> ACK.

Region B:
  has not seen A's update;
  update theme=blue -> ACK.

When WAN recovers:
  A and B exchange both versions.
~~~

The system must decide:

- Pick dark.
- Pick blue.
- Keep both versions for the user to choose.
- Merge if merging has valid semantics.
- Designate one region as owner allowed to edit that field/key.

Unlike a single leader deciding one write log, multi-leader can have **two locally acknowledged intents before any global order exists**. This suits geographic/offline data in some apps, but complicates global invariants.

## 14. Benefits and Costs of Multi-Leader

Benefits:

- Users write to a closer region, reducing WAN latency.
- Regions can keep accepting certain writes during inter-region disconnections.
- Fits offline-first, local-first, or multi-site setups.
- Great local write experience for mergeable fields.

Trade-offs:

- Conflicts on the same logical key can be ACKed in multiple places.
- Cross-region unique constraints are very hard to enforce without coordination.
- Reads in other regions can be stale right after a local ACK.
- Requires conflict policies, version metadata, dedup, repair, and reconciliation.
- Can incur synchronization costs and business error handling.

**Multi-leader does not guarantee every request in every region always succeeds.** A region may still require local quorum, metadata dependencies, or specific policies; resources with strict business invariants may reject writes when conditions are unmet.

## 15. A Business Conflict Example: PAID and CANCELLED

Initial source order:

~~~javascript
{
  _id: "order-1001",
  tenantId: "shop-a",
  status: "PENDING",
  revision: 7
}
~~~

Two regions lose connectivity:

~~~text
Region A:
  PENDING -> PAID
  may have captured funds.

Region B:
  PENDING -> CANCELLED
  may have released stock.
~~~

After syncing, **picking the status with the larger timestamp does not undo all side effects**. If PAID wins, stock may already have been released; if CANCELLED wins, money may already have been collected.

Strategies:

1. **One owner region per order**, so only one place decides state transitions.
2. **Conditional writes/CAS/transactions** against an authoritative source when the system supports coordination.
3. **Pre-allocated quotas or escrow** before writing across regions.
4. **Event ledgers and Sagas** to track real side effects and compensate or refund if needed.
5. **Reconciliation** with payment providers and inventory, not just comparing status strings.

Multi-leader works well for profile preferences, yet **must never blindly apply the same LWW policy to money, inventory, or ownership**.

## 16. Common Conflict Types

| Type | Example | Impact |
|---|---|---|
| **Write–write** | Two regions edit email | One edit is lost |
| **Write–delete** | One region edits, another deletes | Deleted data may resurrect |
| **Create–create** | Both create the same username | Global identifier collision |
| **Concurrent counter** | Both regions add points from same old value | LWW loses one increment |
| **State transition** | CONFIRM vs CANCEL | Side effects may contradict |
| **Schema mismatch** | Region A uses new schema, B uses old | Incompatible consumers/merges |

Conflict policies should be designed **per field and business meaning**. You might allow LWW on displayName while requiring an append-only ledger for loyaltyPoints and authoritative transitions for paymentStatus.

## 17. Last-Write-Wins (LWW) and Lost Update Risk

Initially points=100:

~~~text
Region A reads 100 -> adds 10 -> writes 110.
Region B reads 100 -> adds 20 -> writes 120.

After LWW:
  picks 120 or 110.

Correct business intent if both additions are independent:
  130.
~~~

LWW produces a convergent value, yet **can discard one of the changes**. Clocks on machines A and B can skew, so "last" may merely mean **largest timestamp** rather than the operation that occurred later in real time.

To resolve this, determine:

- Which values can safely be overwritten?
- Which fields should use events/increments instead of overwrites?
- Which timestamp does LWW compare, and how is clock skew bounded?
- Should **siblings** be retained for the application to resolve?
- Are real side effects like payments or inventory being dropped?

A simple LWW rule provides neither linearizability nor exactly-once business processing.

## 18. Version Vectors for Detecting Concurrent Updates

Distributed systems can attach version metadata to tell which change builds upon which.

Example two-region vector:

~~~text
Base state:
  {A:2, B:4}

Region A writes:
  {A:3, B:4}

Region B writes independently:
  {A:2, B:5}
~~~

Neither vector is **greater than or equal to the other across all components**. The two versions are considered **concurrent** under an appropriate version vector model.

Meanwhile:

~~~text
{A:3, B:5} >= {A:3, B:4}
~~~

component-wise, so the first vector can dominate the second's history.

**Vector clocks detect causality/concurrency; they do not automatically decide which merge is right.** Nor are they a default capability of every NoSQL engine; storage of version vectors, dotted versions, and writer counts vary by product.

## 19. CRDTs: Merging Data Without Dropping Independent Changes

**Conflict-free Replicated Data Types (CRDTs)** use data structures with merge operations designed so replicas converge upon receiving the same updates, regardless of exchange order.

Example G-counter storing per-replica increments:

~~~text
Initial:
  {A:0, B:0}

Region A increments by 3:
  {A:3, B:0}

Region B increments by 2:
  {A:0, B:2}

Merge takes component-wise max:
  {A:3, B:2}

Total value:
  5
~~~

LWW choosing 3 or 2 would lose part of the updates; the G-counter preserves both increments in this example.

Other CRDT families include PN-counters, grow-only sets, observed-remove sets, and maps with specific semantics. They are not free: they require metadata, merge logic, compatible types, and deletion policies.

**A CRDT counter does not automatically keep stock non-negative** when two regions decrement unallocated inventory simultaneously. You may still need escrow/quotas, per-SKU owners, conditional writes, or transactions. Structurally sound merging does not guarantee every business invariant holds.

## 20. Tombstones and Deletions in Multi-Leader

Region A deletes a profile while offline Region B still holds an old value:

~~~text
Region A:
  profile = DELETED, version 9

Region B:
  profile = old value, version 8
~~~

If A performs a physical delete without keeping proof of deletion, when B reconnects it could push the old value and **resurrect** the profile. Many systems use **tombstones/delete markers** and versions to ensure deletions propagate too.

Consider:

- How long can replicas remain offline?
- Do tombstones survive long enough to reach all replicas?
- Can offline clients hold months-old versions?
- Is there a merge policy for deletes vs. concurrent updates?
- Do backups and read models still retain data that should be erased?

For personal data erasure requirements, **deleting on just one node** is insufficient to claim system-wide erasure is complete.

## 21. Leaderless: Coordinators and Replica Quorums

In **Dynamo-style leaderless replication**, no single replica is designated to receive all writes for a key throughout a term. Any node receiving a request can act as coordinator, forwarding the operation to target replicas.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant CO as Coordinator
    participant A as Replica A
    participant B as Replica B
    participant D as Replica C
    C->>CO: write(K, value)
    par Parallel writes
        CO->>A: write K
        CO->>B: write K
        CO->>D: write K
    end
    A-->>CO: ACK
    B-->>CO: ACK
    Note over CO: Reached W=2 per example policy
    CO-->>C: Success
    D-->>CO: Late ACK or timeout
~~~

Key points:

- The coordinator can change per request.
- Replicas may receive mutations at different times or orders.
- On reads, the coordinator queries a set of replicas and selects/merges versions.
- If replicas diverge, read repair/anti-entropy is required.
- If a replica is unreachable, some systems allow writing temporarily to a fallback node.

**Leaderless does not mean lacking coordinators, metadata, consensus, or conditional writes.** A product may be leaderless for ordinary mutations yet use another protocol like Paxos/LWT for CAS.

## 22. The N, R, W Formula

In a simple quorum model:

\[
N = \text{target replica count for a key/partition}
\]

\[
W = \text{replicas required to ACK a write}
\]

\[
R = \text{replicas required to participate in a read}
\]

For a **fixed set of N replicas**, the inequality:

\[
R + W > N
\]

guarantees that any R-node set and any W-node set chosen from **the same N replicas** must overlap in at least one node.

Example N=3, W=2, R=2:

~~~text
Write quorum = {A,B}
Read quorum  = {B,C}

The two sets intersect at B.
~~~

A read can contact a copy that received the write. Yet **intersection alone does not guarantee the system knows the right version and returns a linearizable result**.

| N | W | R | R+W>N? | Interpretation |
|---:|---:|---:|---|---|
| 3 | 1 | 1 | No | May read from a node that missed the write |
| 3 | 2 | 2 | Yes | Two quorum sets intersect if N is fixed |
| 3 | 3 | 1 | Yes | Writes need all replicas; one failed node can block |
| 5 | 3 | 3 | Yes | Any two subsets of 3 out of 5 overlap |
| 5 | 2 | 2 | No | Two subsets can be disjoint |
| 5 | 4 | 2 | Yes | Writes require more ACKs, reads fewer |

This is **set arithmetic**, not a transaction specification.

## 23. Why R + W > N Is Not Enough for Linearizability

Even with N=3, R=W=2:

1. **Concurrent writes:** two competing writes may reach replicas in different orders; a protocol is needed to establish valid ordering/versions.
2. **Pending writes:** a write reached some replicas before the client timed out; one read may see it while a subsequent read sees the old value unless the protocol protects against this.
3. **Read semantics:** when a read sees multiple versions, it must know which to pick or write back per guarantees.
4. **Sloppy quorum:** write ACKs from fallback nodes outside the home replicas break the intersection assumption.
5. **Topology changes:** the target replica set shifts mid-read/write.
6. **Clock skew:** LWW timestamps do not inherently reflect real-time order.
7. **Durability:** ACKing replicas can lose data depending on storage/failover policy.

Linearizable register algorithms may need **version ordering, read-back/write-back, or extra coordination** to prevent reads from flipping backward after an unresolved write. Putting R+W>N on a slide proves none of these steps.

### Illustrative History Worth Examining

~~~text
W1 starts writing x=1.
One replica receives x=1.
Client W1 times out, outcome UNKNOWN.
R1 reads and observes x=1.
R2 starts after R1, reads x=0 again.
~~~

Without a valid write back to 0 and with linearizability promised for both reads, this history is non-linearizable. A correct algorithm must prevent such outcomes per specification, even for pending writes. **Pure quorum intersection is not the whole solution.**

## 24. Sloppy Quorum and Hinted Handoff

Suppose key K's home replicas are A, B, C, and Replica C goes offline:

~~~text
Home:
  A, B, C

While C is offline:
  A and B receive the write.
  D (fallback node) holds a temporary hint for C.
~~~

In **sloppy quorum**, some systems allow nodes outside the home replica set to accept writes to preserve availability. **Hinted handoff** replays the temporarily held data back to the target replica when it returns.

The benefit is fewer write rejections when home replicas are down. The trade-off is that the nodes actually ACKing may not overlap the N nodes a later read queries, so **R+W>N on the home set no longer guarantees intersection as in the ideal model**.

Runbook questions to answer:

- Where are hints stored and for how long?
- Are hints guaranteed to replay if the fallback node fails?
- When C returns, when does handoff finish?
- Is periodic repair required if hints are lost or expire?
- Which reads are allowed to return stale values before repair completes?

Not every leaderless system implements sloppy quorum/hints identically.

## 25. Read Repair and Anti-Entropy

When a read receives differing versions:

~~~text
Replica A: version 8
Replica B: version 7
Replica C: version 7
~~~

The coordinator can detect divergence, pick the winning result per resolver rules, and update lagging replicas. This is **read repair**, with engine-specific details.

**Anti-entropy** is a background synchronization task that detects and repairs divergent replicas, including cold data rarely read. Systems may use **Merkle trees or hash/digest structures** to compare large datasets more efficiently.

~~~mermaid
flowchart TD
    A["Read/repair task"] --> B["Fetch versions from replicas"]
    B --> C{"All copies identical?"}
    C -->|"Yes"| D["Serve result"]
    C -->|"No"| E["Resolver determines valid copy or conflict"]
    E --> F["Repair/handoff per policy"]
    F --> G["Converge and monitor backlog"]
~~~

**Read repair does not fix a stale response already returned earlier.** If an API promises strong reads, the protocol must ensure correctness within that request itself; background repair afterward is insufficient.

Read repair/compaction/anti-entropy also consume disk I/O, CPU, and network bandwidth, potentially affecting p99 latency.

## 26. Tombstones in Leaderless Replication

When a key is deleted:

~~~text
Replica A: TOMBSTONE
Replica B: TOMBSTONE
Replica C: old value (offline)
~~~

If tombstones are garbage-collected too early, an old replica returning online can re-introduce deleted data into the cluster. Therefore you must:

- Propagate delete markers per engine semantics.
- Define maximum offline duration/repair intervals.
- Reconcile tombstones before purging deletion metadata.
- Understand TTL interactions with tombstones and compaction.
- Ensure old data cannot be interpreted as a valid new update.

In Cassandra/LSM storage engines, tombstones can also force reads to scan many deleted entries, causing **read amplification** and higher compaction overhead.

Do not shorten tombstone retention windows merely to save disk space without proper repair and backup procedures.

## 27. Cassandra: Ordinary Reads/Writes via Coordinator and Replicas

Apache Cassandra is a common example of **leaderless replication on the regular data path**. Any node a client connects to can act as coordinator and contact the partition's replicas per the replication strategy.

Example:

~~~sql
CREATE TABLE order_status_by_id (
    tenant_id text,
    order_id text,
    status text,
    revision bigint,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

In cqlsh:

~~~sql
CONSISTENCY QUORUM;

SELECT status, revision
FROM order_status_by_id
WHERE tenant_id = 'shop-a'
  AND order_id = 'order-1001';
~~~

**CONSISTENCY QUORUM** is a **cqlsh** session command, not a CQL statement used identically across every SDK. In drivers, consistency is normally configured in statement options.

Key points:

- **QUORUM, LOCAL_QUORUM, ONE**, and other levels determine how many/which replicas participate by topology.
- Ordinary QUORUM reads/writes do not turn a **SELECT followed by UPDATE** into an atomic CAS.
- Concurrent writes to the same cell have specific timestamp/conflict rules requiring attention to semantics and clocks.
- Repair, hinted handoff, and tombstones are vital operational concerns.
- LWT/Paxos has different conditional mechanisms and consistency scope from ordinary writes.

### Lightweight Transactions Are a Special Case

~~~sql
UPDATE order_status_by_id
SET status = 'RESERVED', revision = 2
WHERE tenant_id = 'shop-a'
  AND order_id = 'order-1001'
IF status = 'PENDING' AND revision = 1;
~~~

The application must inspect **[applied]** and handle conflicts. LWT enables coordinated conditional updates within engine-supported bounds; **do not claim every Cassandra mutation needs a fixed leader just because Paxos/LWT exists**.

## 28. LOCAL_QUORUM and Multi-Datacenter Writes

Suppose:

~~~text
DC-A: A1, A2, A3 (RF=3)
DC-B: B1, B2, B3 (RF=3)
~~~

A write using **LOCAL_QUORUM** in DC-A can be acknowledged once enough replicas in DC-A respond, while DC-B has not caught up yet. This cuts cross-region latency, but does not mean reads in DC-B immediately see the new value.

When designing, answer:

1. What is the RF of **each datacenter**?
2. How does the driver choose the local DC?
3. **Which replicas** belong to local quorum?
4. Do LWT/transactions require SERIAL or LOCAL_SERIAL?
5. If the WAN splits, how do reads/writes behave in each region?
6. When two regions write the same key concurrently, which updates can the resolver drop?

Never use the word **quorum** without stating its scope. A local quorum is not a global quorum merely because the cluster spans multiple DCs.

## 29. Dynamo-Style Design and Products Named Dynamo Are Not Identical

The classic Dynamo design describes leaderless replication, quorums, versioning, hinted handoff, anti-entropy, and availability trade-offs.

However, **Amazon DynamoDB** is a managed service with its own API and consistency modes, and does not expose raw R/W/N tuning knobs like the academic Dynamo model:

- Base-table reads offer eventual/strong choices within supported limits.
- GSIs have eventual read characteristics.
- Global tables have multi-region replication modes and limits requiring version- and config-specific documentation review.
- Conditional writes and transactions are distinct APIs with their own contracts.

Do not look at a product name and conclude it implements **every mechanism** from the Dynamo paper identically. N/R/W is a **reasoning model**, while production relies on configuring product APIs properly.

## 30. Three Models Side by Side

| Criterion | Leader–Follower | Multi-Leader | Leaderless |
|---|---|---|---|
| **Primary write path** | One leader/shard | Multiple leaders for the same data | Coordinator sends to replicas |
| **Write ordering** | Leader/log can establish order | Concurrent writes possible across leaders | Resolver/protocol handles versions |
| **Local reads** | Followers may be stale | Nearby region reads may be stale | Depends on replica set and R |
| **Failover** | Election/term/leader change | Sync/owner/region policy | Pick remaining replicas meeting ACK |
| **Conflicts** | Fewer on same shard when leader is valid | Core characteristic | Concurrent versions possible |
| **Repair** | Oplog catch-up/resync | Conflict sync/reconciliation | Read repair/anti-entropy/hints |
| **Hotspots** | Hot leader/shard | Contention across regions on one key | Hot replica/partition/coordinator |
| **Protecting invariants** | Conditional write/transaction | Needs owner/coordination/quotas | CAS/LWT/suitable transactions |
| **Operational cost** | Elections, lag, replica health | Merging, multi-region, unique conflicts | Repair, tombstones, quorum configs |

This table is directional guidance, not a performance ranking or universal guarantee across engines.

## 31. Cases Easily Misclassified

~~~text
Shards:
  S1 leader on A.
  S2 leader on B.
  S3 leader on C.
~~~

This is **single-leader per shard**. Do not call it multi-leader simply because the cluster as a whole has multiple leaders.

~~~text
Two regions A and B:
  both allowed to write customer-07.profile.theme
  before seeing each other's changes.
~~~

This is an example of **multi-leader on the same logical object**.

~~~text
Client sends write to node X.
X acts as coordinator forwarding to 3 replicas.
Next request may hit node Y, with no fixed write owner.
~~~

This is **leaderless/coordinator-style**.

A real cluster might use leader–follower replication for data, a separate leader/quorum for metadata, and another transaction protocol for conditional updates.

## 32. CAP Under a Network Partition

When two sides lose communication, a system attempting to provide both **linearizable consistency on the same key** and **write ACKs on every side** faces conflicting demands.

Example:

~~~text
Region A: request claims username "an".
Region B: request claims username "an".
The two regions cannot communicate.
~~~

If both return **"globally unique name reserved"** without ownership partitioning, quotas, or consensus, both can grant the same username, violating uniqueness.

Intentional choices:

- One side rejects or waits until sufficient authority exists.
- Partition ownership/namespaces so each name belongs to one deciding region.
- Pre-allocate disjoint rights/quotas.
- Accept temporary local claims with a conflict resolution process, without claiming final global uniqueness immediately.

**CAP** describes a trade-off between consistency in a specific sense and availability during a partition. Do not reduce it to a slogan like "database X is always CP/AP" for every API and situation: read modes, per-shard quorums, session guarantees, and conditional operations can behave differently.

## 33. Designing Around Data and Invariants

| Workload | What Matters | Candidate Approach |
|---|---|---|
| Unique seat hold | Only one valid claim succeeds | Authoritative source with conditional write/CAS |
| Payment | No double charge; outcome may be UNKNOWN | Idempotency, ledger, provider reconciliation |
| View counts | Delay tolerable, high write volume | Counter/CRDT or sharded aggregation |
| UI preferences | Offline/multi-region local writes | Multi-leader with clear merge policy |
| Sensor events | Append-heavy, time-range, retention | Partition/bucket, appropriate RF and read levels |
| Search index | Querying, can lag behind source | Replicated/rebuildable read model |
| Minute-level reports | Accurate after convergence SLO | Eventual/analytics with reconciliation |

One system can mix replication types as long as every API knows its **authoritative data source** and **staleness bounds**.

## 34. Multi-Region Order Example

Suppose an order follows this state machine:

~~~text
PENDING -> STOCK_HELD -> PAYMENT_AUTHORIZED -> CONFIRMED
                 \-> CANCELLED
~~~

**Leader–follower per order:**

1. Each order is assigned a home shard/region with write authority.
2. Every transition uses a status/version condition.
3. Replicas and read models in other regions stay synchronized.
4. Local UIs may be stale; confirm/claim decisions read and write at the source.
5. Leader failover uses terms/quorums; retries carry stable orderId/checkoutRequestId.

**Multi-leader for order state:**

1. Both A and B can transition the same order.
2. Must resolve PAID/CANCELLED conflicts, not just LWW.
3. If strict guarantees are needed, add ownership or coordination.
4. Applied payment side effects require compensation/reconciliation workflows.

**Ordinary leaderless writes:**

1. Coordinators can write to multiple replicas.
2. Quorums and repair drive convergence per protocol.
3. Insufficient by themselves to protect all state transitions.
4. Use CAS/LWT/transactions where needed to prevent conflicting transitions.

In every approach, the **payment provider** sits outside NoSQL transactions; Sagas, idempotency, and proper UNKNOWN-state handling are required.

## 35. Separating Consistency, Durability, and Business Correctness

Three distinct questions:

**Consistency model:** after a write ACK, must a subsequent read observe that write? How stale can a replica be?

**Durability:** if the node that just ACKed dies, does the write survive recovery/failover as configured?

**Business invariant:** can two customers both claim the same seat? Can stock go negative? Can a payment be captured twice?

For example, **SET stock=1** can execute atomically and be read linearizably, yet two checkouts might both report "reserved 4" if both read the stale count and set unconditionally. The bug lies in the **application's read–modify–write logic**, not necessarily replication.

Conversely, a proper conditional update on the source of truth guarantees **no overselling**, even if a cache still shows an older stock count. Decision correctness and screen freshness are separate contracts.

## 36. Versioning and Clocks

Systems use various metadata types:

- **Wall-clock timestamps:** convenient, yet vulnerable to clock skew.
- **Lamport logical clocks:** preserve one-way happens-before relationships in logical order.
- **Version vectors:** help detect concurrent updates in suitable models.
- **Hybrid Logical Clocks:** combine physical and logical time components.
- **Term/log index:** tied to leader/consensus logs and leadership authority.

No timestamp type automatically creates transactions or linearizability. A **total order over timestamps** does not prove all ACKs/reads respect real-time ordering, especially across failovers, pending writes, and skewed clocks.

Choose versioning based on **the system's protocol and business invariants**, rather than simply adding an updatedAt field and calling it a complete conflict resolver.

## 37. Observing Models in Production

| Metric | Question |
|---|---|
| Replication lag/log position | How caught up are followers? |
| Leader elections/term changes | Are failovers or leadership flips happening repeatedly? |
| Write ACK latency | How does the write policy affect p95/p99? |
| Read freshness/version | Are responses staler than the contract allows? |
| Quorum unavailable/timeouts | How severe are missing replicas or slow nodes? |
| Hints/backlog age | How much temporary data are fallback nodes holding? |
| Repair progress | Is anti-entropy converging? |
| Concurrent conflicts | How many versions need merging/review? |
| Tombstones/compaction | What read cost are deletes and TTLs causing? |
| Hot partitions | Is one key/partition absorbing most traffic? |
| Business invariant violations | Are there double claims, negative stock, or ledger mismatches? |

A **replication lag = 0** metric does not prove multi-key transactions are right or payment side effects were never duplicated. Technical monitoring must pair with business reconciliation.

## 38. A Practical Decision Table

| Question | If the Answer Is "Yes" |
|---|---|
| Does one key need a single authority to protect invariants? | Consider single-writer, CAS, or transactions |
| Are multi-region writes critical and safely mergeable? | Evaluate multi-leader/local-first |
| Can temporary divergence be tolerated with solid repair? | Evaluate leaderless per product |
| Can UI reads lag while decisions must be right immediately? | Use eventual read models + authoritative conditional writes |
| Is global uniqueness mandatory even when WAN is down? | Need ownership/coordination or revised contract |
| Could one node failure lose an ACKed write? | Inspect write concern, replication/persistence, failover |
| Large replica count yet no repair runbook? | Not yet operationally safe |
| Multi-leader system hitting frequent business conflicts? | Split ownership or redesign data model/workflow |

Never chase "the highest replica count" or "the strongest quorum" without weighing p99 latency, availability, capacity, network cost, and business risk.

## 39. Process for Selecting and Operating Replication

~~~mermaid
flowchart TD
    A["List access patterns and invariants"] --> B["Identify keys, shards, read/write regions"]
    B --> C{"Single owner per key?"}
    C -->|"Yes"| D["Leader–follower/single-writer per key"]
    C -->|"No, mergeable"| E["Evaluate multi-leader or leaderless"]
    D --> F["ACK policy, lag, failover, fencing"]
    E --> G["Conflict policy, versions, repair, tombstones"]
    F --> H["Select consistency mode per API"]
    G --> H
    H --> I["Measure latency, quorum, durability, and cost"]
    I --> J["Test failover, partition, conflicts, UNKNOWN"]
    J --> K["Monitoring, backups, runbooks, and reconciliation"]
~~~

Steps:

1. Write down the read, write, CAS, and transactional operations to support.
2. Identify key/partition scope and actual replication factor.
3. Define invariants that must never break.
4. Choose write-authorized regions or conflict resolution models.
5. Define ACK/durability policies and behavior when quorum is lost.
6. Choose read concern/session guarantees or staleness budgets.
7. Design conditional writes and idempotency for retries.
8. Analyze elections, stale leaders, topology changes, and WAN partitions.
9. For multi-leader, define per-field merges and tombstones.
10. For leaderless, define quorums, hints, repair, and TTL/GC.
11. Measure p95/p99, timeouts/conflicts, lag, and business invariants.
12. Write runbooks for offline nodes, repair backlogs, and reconciliation.

## 40. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Understanding |
|---|---|---|
| "Three replicas mean writes are never lost" | ACK/durability/failover differ | Check write concern and recovery |
| "Followers always read the latest value" | Replication lag exists | Choose appropriate read guarantees |
| "Reading primary is always linearizable" | Failover/epoch/read protocol conditions apply | Rely on API/consistency mode |
| "Multiple leaders in a cluster means multi-leader" | Each shard may have one leader | Check per same logical key |
| "Multi-leader merges all updates right automatically" | Business conflicts exist | Per-field policies and invariants |
| "LWW picks the write that arrived later in real time" | Clocks can skew | Define version ordering explicitly |
| "Version vectors resolve conflicts" | Only detect causality | Need merge/resolver logic |
| "CRDT counters prevent negative stock" | Concurrent decrements can exceed quota | Use escrow/conditional writes |
| "Leaderless means no coordinator" | Coordinators still handle requests | Distinguish ephemeral role vs. leader |
| "R+W>N guarantees linearizability" | Quorum overlap alone lacks full protocol | Account for concurrent/pending writes |
| "Quorum means the whole cluster" | RF/node sets are per shard/DC | State quorum scope |
| "Sloppy quorum always overlaps home quorum" | Fallback nodes sit outside home set | Check actual placement/hints |
| "Read repair fixes already-stale responses" | Repair can occur after returning | Put guarantee in read protocol |
| "TTL deletion in one place deletes system-wide" | Offline replicas keep old copies | Tombstones and repair |
| "DynamoDB exposes raw R/W/N knobs per Dynamo paper" | Service API has its own contract | Configure per product API |
| "Replicas replace backups" | Mistakes/deletions replicate too | Backups and restore tests |
| "Timeout means the write was not applied" | Response may be lost after commit | Handle UNKNOWN, verify, use idempotency |
| "Every API of a database has identical consistency" | Read modes, caches, transactions differ | Define per operation |

## 41. Practice Exercises

### Exercise 1 — Identifying the Scope of N

A cluster has 12 nodes, 8 shards, each with RF=3. Explain why N is typically 3 for a shard rather than 12. If each shard has its own leader, is that multi-leader replication for the same key?

### Exercise 2 — Follower Lag Timeline

Client A writes x=1 to the leader and receives OK; follower B still holds x=0 for 2 seconds. Draw a timeline and explain when reading 0 fits eventual consistency and when it violates a linearizable API guarantee.

### Exercise 3 — ACK and Durability

Compare ACKing locally on the leader vs. ACKing after majority under engine guarantees. If the leader dies immediately after ACK, what questions must be asked about follower logs, durability, and failover?

### Exercise 4 — Split-Brain

Leader L loses contact with two followers F1, F2 yet keeps accepting writes; F1/F2 elect a new leader. Propose how terms, quorums, and fencing prevent both sides from recognizing conflicting writes.

### Exercise 5 — MongoDB

Write a conditional `updateOne` transitioning PENDING to RESERVED with majority writeConcern. Distinguish secondary read preference, majority read concern, and linearizable read concern.

### Exercise 6 — Multi-Leader Profile

Region A changes theme=dark, B changes theme=blue before syncing. Design three policies: LWW, keeping siblings for the user to pick, and owner region. What trade-offs does each carry?

### Exercise 7 — Multi-Leader and Money

Region A writes PAID, Region B writes CANCELLED for the same order. Explain why LWW on status cannot automatically refund money or restore inventory, and propose a state machine/compensation design.

### Exercise 8 — Lost Update

Loyalty points start at 100; two independent regions add 10 and 20. Why can LWW yield 110 or 120 instead of 130? Propose an event ledger or CRDT counter.

### Exercise 9 — Version Vectors

Compare {A:3,B:4} and {A:2,B:5}. What causal relationship do the two versions have? What does vector {A:3,B:5} represent in a simple vector clock model?

### Exercise 10 — CRDTs

A increments a G-counter by 3, B increments by 2 from the initial state. Compute the component-wise max merge and explain why a CRDT does not automatically prevent overselling when two regions decrement shared stock.

### Exercise 11 — Quorum Math

N=5, W=3, R=3. Compute R+W and show why quorums overlap. List at least three reasons this alone does not prove linearizability.

### Exercise 12 — Sloppy Quorum

Home replicas A, B, C; C is offline; D accepts a hint. Analyze how a read querying home replicas may miss data D accepted, and the role of hinted handoff.

### Exercise 13 — Read Repair

A has version 8, B has version 7, C has version 6. Describe the resolver and repair flow. If versions 7 and 8 are concurrent rather than causally ordered, why shouldn't you simply pick the higher number?

### Exercise 14 — Tombstones

Two replicas receive DELETE while an offline replica keeps an old value. What can happen if tombstones are purged too early? Why do repair/retention schedules matter?

### Exercise 15 — Cassandra LOCAL_QUORUM

Two DCs, each RF=3. A write in DC-A uses LOCAL_QUORUM. What might an early read in DC-B see, and how should consistency scope be defined?

### Exercise 16 — Cassandra LWT

Two clients want to claim an AVAILABLE seat. Compare reading at QUORUM then doing a regular update vs. `UPDATE ... IF state='AVAILABLE'`. Why does ordinary quorum not turn two statements into one CAS?

### Exercise 17 — Redis

Redis primary ACKs SET x=1, the replica has not received it yet, and the primary dies. Analyze replication/persistence mechanics, write-loss risk, and why an atomic command does not equal durability after failover.

### Exercise 18 — Classifying Topologies

Three shards each with one leader; two regions both writing one profile; and any coordinator fanning out writes to three replicas. Classify each case and explain the differences.

### Exercise 19 — Choosing a Model per Workload

Pick a model for (a) unique seat reservation, (b) view counter, and (c) multi-device offline user settings. For each, describe ACK, read guarantee, conflict policy, and recovery.

### Exercise 20 — Writing an API Contract

Write a contract for `POST /reservations`: authority, key, replication, write ACK, conditional predicate, authoritative read, retry/idempotency, unknown outcome, failover, and metrics.

### Exercise 21 — Network Partition

Split an N=3 cluster into a one-node group and a two-node group. Compare leader–follower majority commit, multi-leader allowing local writes, and leaderless W=2. Which group can ACK, and which requests may time out or create conflicts?

### Exercise 22 — Repair Runbook

A Cassandra replica is offline for several days while other replicas process DELETEs/TTLs. Write a runbook covering offline duration, tombstone retention, anti-entropy/repair, resurrection risk, and escalation triggers.

### Exercise 23 — Benchmark

Design a benchmark comparing p95/p99 read/write latency, error rates, quorum timeouts, replication lag, conflict rates, repair overhead, and business invariant violations between two read/write policies.

### Exercise 24 — Retrying on Timeout

The coordinator finished writing, but the response to the client was lost. The client wants to retry INCR on a counter. Describe the double-application risk and design operationId/idempotency/verification for safe retries.

### Exercise 25 — Global Unique Username

Product wants two regions with a broken WAN to always ACK claims for the same username without coordination while still guaranteeing global uniqueness. Analyze why the requirement conflicts under a partition model, then propose at least two contract revisions: single owner, namespace/quota splitting, waiting for quorum, or accepting provisional claims.

---

**Conclusion:** Leader–follower, multi-leader, and leaderless models differ primarily in **where writes are accepted, how replicas learn of changes, and how divergence is handled**. Leader–follower establishes a single write flow per leader yet must guard **ACKs, replication lag, elections, fencing, and failover**. Multi-leader allows multiple regions to accept local writes yet must solve **conflicts, unique constraints, deletes/tombstones, and business side effects**. Leaderless uses coordinators and replica quorums, yet **R+W>N only proves set intersection under specific assumptions**, not linearizability, durability, or transactions. Choose based on **business invariants and API read/write contracts**, then verify **authority sources, quorum scope, idempotent retries, repair, and recoverability** via operation histories and controlled failure testing.
