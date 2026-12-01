# Read/Write Quorums, Participating Replicas, and Fault Tolerance

In a distributed NoSQL system, a key's data can reside across multiple nodes. When a client writes data, the database may wait for one or more replicas to acknowledge. When a client reads, the database may consult one or more replicas to return a result. **How many replicas participate and how they coordinate** directly affect latency, consistency, and fault tolerance.

Suppose a product has inventory 10 across three replicas. An update to 9 has been acknowledged by two replicas, while the third replica still holds 10. If a GET queries only the stale replica, the app may show wrong inventory. If the GET uses a quorum intersecting the set that received the write, it has the basis to detect the newer state — **provided the read protocol actually reconciles versions properly**.

This lesson belongs to the **Replication and Quorums** chapter of **NoSQL Databases**. We examine N/R/W, intersection conditions, calculating tolerable node failures, majority quorums, and real-world limits: network partitions, lagging replicas, leader elections, conflict resolution, sloppy quorums, durability, and multi-region setups.

**Core message:** Quorum is not just "at least half the machines." It is a **participation/acknowledgment threshold within a specific protocol**. Set-level quorum intersection is a useful mathematical property, yet does not by itself prove all reads are linearizable or all operations are safe.

## 1. Why Does Data Need Multiple Copies?

Keeping a single copy creates a single point of failure. When that node or drive breaks, the app can lose availability or lose data.

Replication helps:

- Survive certain node, rack, or zone failures per topology.
- Keep serving when some replicas stop responding.
- Scale read throughput in certain architectures.
- Support failover, backup/rebuild, and distributed operations.
- Reduce reliance on a single piece of hardware.

~~~mermaid
flowchart TD
    Client["Application"] --> Coord["Coordinator"]
    Coord --> A["Replica A"]
    Coord --> B["Replica B"]
    Coord --> C["Replica C"]
~~~

However, replication may be asynchronous. A write acknowledged in one place may not yet be applied elsewhere. Quorums model **when a read/write qualifies as complete**.

## 2. What Do N, W, and R Mean?

| Symbol | General Meaning |
|---|---|
| `N` | Target number of copies for a key/data unit |
| `W` | Number of replicas required to acknowledge a write per policy |
| `R` | Number of replicas required to participate validly for a read to complete per policy |

Example:

~~~text
N = 3
W = 2
R = 2
~~~

In a three-replica model, a write requires two acknowledgments and a read relies on two valid responses.

Clarify before applying these numbers:

- Is N the keyspace replication factor or the number of voting members?
- Does W count ACKs for receiving the request, writing a log, or durable disk sync?
- Does R count copies returning full data/digests sufficient for reconciliation?
- Is the quorum scoped cluster-wide, per partition, or per datacenter?
- Are temporary fallback nodes counted?
- Is a replica truly unavailable or just slow to respond?
- How does the read protocol reconcile differing versions?

Not every product lets you tune R, W, and N directly; many expose preset **consistency levels** or quorums used for election/commit.

## 3. How Does a Write Quorum Work?

Suppose `N=3, W=2`:

~~~text
                 Coordinator
                 /    |    \
                v     v     v
              A       B       C
             ACK     ACK     slow
                 |
           2 ACKs met: success
~~~

A sequence:

1. Client sends write `stock=9`.
2. Coordinator forwards the write to replicas per protocol.
3. A acknowledges; B acknowledges.
4. C has not acknowledged yet.
5. Under policy W=2 and two valid ACKs, the coordinator can return success.

Benefit: no need to wait for the slowest replica.

Yet **an ACK does not always equal durability**. Depending on the engine, an ACK may reflect memory, WAL/journal, commit log, or durable flush. If surviving power loss or crashes is a goal, understand the product's exact acknowledgment and durability mechanics.

## 4. How Does a Read Quorum Work?

Suppose `N=3, R=2`:

~~~text
              Read coordinator
                  /       \
                 v         v
              Node A     Node C
               v11        v10
                 \       /
                  Reconcile
                      |
                 Read result
~~~

Reads may fetch versions/timestamps or digests from enough replicas and return results per engine consistency rules.

Crucial point: **waiting for two replies and returning whichever arrived first is not automatically a safe quorum read**. When two replicas differ, the protocol must detect, compare, and pick the valid state, even under concurrent writes.

Some products use read repair, digests, speculative requests, or coordinator optimizations rather than pulling full documents from every replica.

## 5. Intersection Between Read and Write Quorums

Within a **fixed set of N replicas**, let:

- `Q_W` be the set of replicas acknowledging a write, with at least W members.
- `Q_R` be the set of replicas consulted validly by a read, with at least R members.

If:

\[
R+W>N
\]

then every such pair **must intersect**:

\[
Q_R \cap Q_W \neq \varnothing
\]

### Example N=3, W=2, R=2

Write quorum:

~~~text
{A, B}
~~~

Possible read quorums:

~~~text
{A, B}
{A, C}
{B, C}
~~~

Every two-node read set contains at least one node that ACKed the write in `{A,B}`.

**Proof intuition:** If two sets were disjoint, they would require at least R+W distinct slots. When R+W>N, there are not enough N nodes to hold both without overlapping.

This intersection condition is a **property of sets**, insufficient on its own to prove all reads always observe the newest write.

## 6. When R + W Is Not Greater Than N

Example `N=3, W=1, R=1`:

~~~text
Write v11 acknowledged by A
Read queries only C
C still holds v10
~~~

The two sets can be completely disjoint:

~~~text
Write set: {A}
Read set:  {C}
~~~

With `N=4, W=2, R=2`, the two sets can also be disjoint:

~~~text
Write set: {A, B}
Read set:  {C, D}
~~~

Because `2+2=4`, equal to N rather than exceeding N, intersection is not guaranteed.

Hence the requirement is **R+W strictly greater than N**, not greater than or equal to N.

## 7. Is Quorum Intersection Enough to Guarantee Latest Data?

**Not automatically.** Intersection only guarantees at least one shared node. For reads to reflect valid writes, you also need:

- ACKing replicas to store/apply writes per required semantics.
- Reads to use state/metadata from the shared replica rather than ignoring it.
- The engine to know which version wins.
- Clear ordering or conflict resolution for concurrent writes.
- Proper handling of incomplete writes, rollbacks, and retries.
- Consistent membership, replica placement, and leader epochs.
- No fallback nodes altering the effective quorum set outside the assumed N.

**`R+W>N` is not a linearizability certificate** for every engine.

For example, timestamp-based last-write-wins suffers from clock skew. Picking the largest timestamp across replicas may not reflect real-time ordering as users expect unless timestamps carry those semantics.

## 8. When Must Two Write Quorums Intersect?

Unlike **read-write** intersection, any two write quorums intersect if:

\[
2W>N
\]

Equivalently:

\[
W>\frac N2
\]

With N=3, W=2, any two write quorums always overlap.

With N=4, W=2:

~~~text
Write 1: {A, B}
Write 2: {C, D}
~~~

The two sets can be disjoint.

Write-write overlap can matter for consensus and contention, yet **even when 2W>N, protocols for ordering, terms/ballots, or conflict handling are still needed** to ensure a valid final state.

## 9. Computing Fault Tolerance in the Simple Model

Assumptions:

1. A key has exactly N fixed replicas.
2. F replicas fail completely; the remaining N-F are healthy and reachable.
3. No other quorum restrictions apply by region, leader, or placement.
4. Operations succeed if W or R valid responses arrive.

For writes:

\[
N-F\ge W
\]

Thus the maximum failures writes can tolerate:

\[
F_W^{\max}=N-W
\]

For reads:

\[
N-F\ge R
\]

Thus:

\[
F_R^{\max}=N-R
\]

For **both reads and writes** to continue:

\[
F_{\text{both}}^{\max}=\min(N-W,N-R)
\]

This is merely a node-counting model. It **does not describe** network partitions, leader failures, per-datacenter quorums, disk durability, or living nodes running too slowly and timing out.

## 10. Configuration Table for N=3

| N | R | W | R+W>N? | Max Failures (Read) | Max Failures (Write) | Max Failures (Both) |
|---:|---:|---:|---|---:|---:|---:|
| 3 | 1 | 1 | No | 2 | 2 | 2 |
| 3 | 1 | 2 | No | 2 | 1 | 1 |
| 3 | 2 | 1 | No | 1 | 2 | 1 |
| 3 | 2 | 2 | Yes | 1 | 1 | 1 |
| 3 | 1 | 3 | Yes | 2 | 0 | 0 |
| 3 | 3 | 1 | Yes | 0 | 2 | 0 |
| 3 | 2 | 3 | Yes | 1 | 0 | 0 |
| 3 | 3 | 2 | Yes | 0 | 1 | 0 |
| 3 | 3 | 3 | Yes | 0 | 0 | 0 |

Reading the table:

- `R=1, W=1` meets thresholds easily yet **does not guarantee quorum intersection**.
- `R=2, W=2` balances single-failure read/write tolerance in the model.
- `R=1, W=3` offers light reads while writes cannot survive losing one replica.
- `R=3, W=1` offers light writes while reads cannot survive losing one replica.
- `R+W=N` is insufficient to guarantee read/write quorum intersection.

"Max failures" here is the count of nodes completely out of service while survivors stay reachable — not a promise that operations still meet latency SLOs.

## 11. Three Commonly Compared Choices

### N=3, R=1, W=1

Advantages:

- Can reduce tail latency for individual reads/writes.
- Can complete operations despite multiple unresponsive replicas in the counting model.
- Fits workloads tolerating stale reads, when supported by the engine.

Limitations:

- No guaranteed read-write quorum overlap.
- Stale reads possible.
- Single-ACK writes carry durability/failover risks depending on the engine.

### N=3, R=2, W=2

Advantages:

- Read-write overlap within a fixed replica set.
- Tolerates one unresponsive replica for both reads and writes.
- Forms a basis for balanced consistency configs.

Limitations:

- Must wait for two replies.
- Two lost replicas break the threshold.
- Intersection does not guarantee linearizability without extra protocol/topology support.

### N=3, R=1, W=3

Advantages:

- Writes wait for all three replicas under chosen semantics.
- Reads need only one replica per policy.
- Suits read-light-latency workloads with rare writes accepting poor write availability.

Limitations:

- One unresponsive replica blocks writes.
- Write latency tracks the slowest node.
- ACKs from all three do not automatically mean snapshots/backups or durable disk across all three.

## 12. Quorum with N=5

With five replicas, a majority configuration is:

~~~text
N = 5
R = 3
W = 3
~~~

We have:

\[
R+W=6>5
\]

And:

\[
F_W^{\max}=5-3=2,\quad
F_R^{\max}=5-3=2
\]

In an ideal model, losing two replicas leaves three to serve reads/writes. Losing three leaves two, short of the three-node quorum.

However, increasing N is not free:

- Higher storage and replication traffic.
- Higher repair/compaction, metadata, and monitoring overhead.
- More slow/flaky network links.
- Cross-zone/cross-region transfer costs.
- Harder placement and recovery.

There is no default reason to pick N=7 over N=3 if the fault model does not demand it, as latency and cost rise noticeably.

## 13. Majority Quorum

With N members in one voting set:

\[
Q_{\text{majority}}=\left\lfloor\frac N2\right\rfloor+1
\]

| N | Majority Size |
|---:|---:|
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 6 | 4 |
| 7 | 4 |

Any two majority quorums of **the same membership** always intersect.

Majority quorums appear in consensus protocols like Raft/Paxos, yet a consensus protocol also needs terms, log ordering, leader election, and commit rules. Waiting for majority ACKs alone does not build a consensus protocol without those pieces.

Distinguish majorities of:

- Replicas storing a key.
- Voting members in a replica set.
- A shard or partition.
- A datacenter or region.
- Membership configurations before/after reconfiguration.

These sets are not always identical.

## 14. Leader-Based Quorums vs. Leaderless Quorums

### Primary–Secondary / Leader-Based Systems

A leader orders writes while followers apply logs. W describes the acknowledgment/commit threshold per policy. Quorums may also drive elections.

However:

- Leader reads may still need leadership verification.
- Follower reads can be stale.
- Weakly ACKed records may still roll back under weak policies.
- Commit index/term/epoch matter beyond raw ACK counts.

### Leaderless / Quorum-Style Systems

A coordinator contacts multiple replicas and reads/writes per consistency level. Reads may compare versions and repair.

However:

- Concurrent writes need conflict resolution.
- Timestamps, version vectors, or last-write-wins carry distinct semantics.
- Temporary fallback nodes can weaken overlap.
- Read repair and anti-entropy assist convergence.

The same "quorum=2/3" number can produce **very different guarantees** across the two architectures.

## 15. Consensus Is More Than Counting ACKs

**Quorum** is a size/set-intersection condition.

**Consensus** is a protocol enabling nodes to agree on an accepted order and state despite delays and failures.

A consensus protocol also requires:

- Leaders/ballots/terms or an equivalent authority mechanism.
- Proposal/log ordering.
- Commit and rollback rules.
- Safe membership reconfiguration.
- Mechanisms preventing two conflicting leaders from committing simultaneously.
- Crash recovery.

Therefore, you cannot build an HTTP service that "sends writes to three nodes, commits after two ACKs" and call it Raft or Paxos.

## 16. Network Partitions: Living Nodes Without Quorum

Suppose N=5, majority=3, and the network splits:

~~~text
Partition A: {A, B, C}
Partition B: {D, E}
~~~

Group A can reach majority; Group B has only two nodes and lacks majority. In a sound consensus protocol, the minority side must not commit new writes as if it were a valid leader.

Notes:

- All five processes may still be running; the failure is **unreachability**.
- The quorum-less group may return errors or stale reads if permitted by the API.
- Elections/failovers incur delay, never instant.
- Quorums also depend on membership and placement.
- If both groups diverged, recovery needs safe convergence mechanisms.

**Quorum availability means enough eligible and reachable nodes**, not just powered-on nodes.

## 17. Node Loss Differs from Zone Loss

A cluster has three replicas:

~~~text
Zone A: Replica A
Zone B: Replica B
Zone C: Replica C
~~~

With `W=2, R=2`, assuming independent zones, losing one zone leaves two replicas to serve reads and writes.

Yet if all three replicas reside in Zone A:

~~~text
Zone A: Replicas A, B, C
Zone B: no replicas
Zone C: no replicas
~~~

losing Zone A can wipe out all three. `N=3` is still 3, yet **zone fault tolerance is 0** in this scenario.

Hence topology analysis must cover at least:

- Node/host.
- Rack.
- Availability zone.
- Region.
- Network segment.
- Administrative accounts/permissions where risks correlate.
- Placement of leaders/voting members.
- Replica placement **per partition/key**, not just cluster node totals.

A 10-node cluster where one partition's two replicas share one fault domain remains vulnerable for that partition.

## 18. Lagging Replicas and Stale Reads

Suppose write v11 is acknowledged by A and B:

~~~text
A: version 11
B: version 11
C: version 10
~~~

With `R=1`, a read hitting C can return v10.

With `R=2`, a read querying B and C hits at least B from the write quorum. Yet **it still depends on how the protocol handles responses**:

- Does it fetch and compare versions or digests?
- Does it perform read repair?
- Could an uncommitted/un-ACKed copy take precedence?
- Is version comparison based on timestamps, version vectors, or log indexes?
- Are there concurrent writes on the same key?

If the coordinator returns C immediately just because it replied fastest, having queried B provides none of the freshness promised by R=2.

### Reading Does Not Mean All Replicas Synced

A read may discover the newest copy among replies without waiting to repair every other replica before responding. Read repair may run in the background depending on the product.

Never conclude from one successful quorum read that replication lag across all nodes has dropped to 0.

## 19. Timeouts and Ambiguous Write Outcomes

A client sends a write:

~~~text
Client -> Coordinator -> A, B, C
A: ACK
B: wrote data but response was lost
C: timeout
Client: timeout
~~~

Possible realities:

- The system reached W, yet the client lost the response.
- W was not reached, yet one replica persisted the data.
- The operation keeps retrying after the client gave up.
- Another write raced while this write was incomplete.

**Timeouts do not prove a write failed**, and blind retries can duplicate side effects.

For counter increments or orders, applications should use **operation IDs/idempotency keys** and reconciliation per write contract. For state updates, CAS/versions or conditional transactions guard against stale overwrites.

Distinguish network request outcomes from engine commit status.

## 20. Quorums Do Not Replace Atomic Check-and-Write

Example with 1 unit of inventory left:

~~~text
Client A: read available=1
Client B: read available=1
Client A: write available=0
Client B: write available=0
~~~

Even if reads and writes both use strong consistency levels, two reads at different times can both observe `available=1` and make the wrong decision.

The condition must be enforced **on the write itself**:

~~~javascript
db.inventory.updateOne(
  {
    _id: "shop-17#sku-A",
    available: { $gte: 1 }
  },
  {
    $inc: {
      available: -1
    }
  }
);
~~~

This MongoDB pattern demonstrates an atomic conditional update within a single document. If the business action must both create an Order and decrement inventory across separate documents, proper transactions/workflows are needed.

**Quorums handle replication/consistency; business invariants must be enforced at the data source with the right atomic scope.**

## 21. Sloppy Quorums Can Break Fixed-Replica-Set Assumptions

Some Dynamo-inspired systems accept writes on fallback nodes when home replicas fail. This is typically called **sloppy quorum**, paired with **hinted handoff**.

Suppose key X's home replicas are:

~~~text
{A, B, C}
~~~

A is unreachable. A write may be accepted by:

~~~text
{B, D}
~~~

where D holds temporary data to forward back to A.

If a later read only queries sets within `{A,B,C}`, the intersection formula assuming fixed N=3 **no longer describes** the write's actual ACK set.

Risks to understand:

- ACKs can come from non-home replicas.
- Reads can query a set lacking the newly written copy.
- Handoff waits until A recovers.
- Hints have retention/storage limits and can be lost under the fault model.
- Repair/anti-entropy is needed for convergence.

Sloppy quorums typically trade consistency for availability via engine-specific mechanics. Never apply `R+W>N` mechanically when the effective replica set diverges from the assumption.

## 22. Hinted Handoff and Read Repair

### Hinted Handoff

A coordinator may store write hints destined for an unavailable replica. When the target returns online, the system replays the hints.

Check:

- How durably are hints stored?
- How long are they retained?
- Which node stores the hints?
- What if the hint-storing node also fails?
- Is replay throughput throttled?
- Are ordering/concurrency semantics preserved?

Hints aid convergence, **not proof that every copy was updated when the write returned success**.

### Read Repair

In some systems, reading multiple replicas detects divergence and repairs lagging copies or schedules sync.

Read repair can:

- Increase latency when blocking.
- Consume disk/network I/O.
- Miss divergence on cold keys rarely read.
- Be blocking or background depending on product/version.
- Never replace comprehensive repair/anti-entropy.

A successful read does not guarantee all replicas have converged.

## 23. Anti-Entropy, Repair, and Tombstones

In many distributed systems, repair/anti-entropy compares replica states and synchronizes missing or divergent data.

For deletes, databases may write **tombstones** marking a record deleted. If a tombstone expires and is compacted away before an offline replica receives it, an old value can resurrect under the engine's failure scenarios.

Therefore design:

- Appropriate repair intervals.
- Maximum allowed replica offline durations.
- Tombstone retention and compaction policies.
- Backups for recovering historical states.
- Monitoring for lagging/broken replicas.

**Repair is not undo.** Once a syntactically valid yet business-erroneous DELETE reaches replicas, repair converges them to the deleted state; restoring prior state requires backups/PITR or historical sources.

## 24. Concurrent Writes and Conflict Resolution

Two clients write concurrently:

~~~text
Client A: Order status = CONFIRMED
Client B: Order status = CANCELLED
~~~

Writes can overlap in time, especially in multi-writer setups.

Engines need rules to decide:

- Leader serialization and commit logs.
- Consensus/ballots.
- Timestamp-based last-write-wins.
- Version vectors/causal metadata.
- Application-level merges.
- CRDTs for suitable data models.

**Quorum intersection does not automatically define which value wins.**

For instance, timestamp-based last-write-wins suffers from clock skew. The write occurring later in real time does not always carry the largest timestamp.

For business state machines, use conditional writes, versions/CAS, or transactions per source guarantees. Avoid relying purely on "highest timestamp wins" when protecting critical invariants.

## 25. Cassandra: Replication Factor and Consistency Levels

Apache Cassandra lets you choose replication factors per keyspace/datacenter and consistency levels per operation within version/driver support.

Concepts:

| Config / Concept | Meaning |
|---|---|
| Replication factor (RF) | Number of data replicas placed per replication strategy |
| `ONE` | Minimum acknowledgments equivalent to one replica |
| `TWO`, `THREE` | Corresponding replica acknowledgment count |
| `QUORUM` | Majority quorum over the replica set per CL semantics |
| `LOCAL_QUORUM` | Quorum within the local datacenter |
| `EACH_QUORUM` | On supported write paths, requires quorum in every datacenter |
| `ALL` | Requires all replicas per policy |
| `ANY` | Special write level that may involve hinted handoff |
| `SERIAL`, `LOCAL_SERIAL` | Serial consistency levels scoped for LWT |

Not every consistency level is valid for both reads and writes. For instance, `ANY` is a **write** level, not a regular read mode. `SERIAL` belongs to conditional/LWT protocols and should not be treated as just R=2.

### Example RF=3

Assume one datacenter with RF=3:

~~~text
RF = 3
Write CL = QUORUM
Read CL = QUORUM
~~~

Typically quorum size is 2 of 3 replicas in scope. When one replica stops responding, the remaining two can satisfy the threshold.

Do not conclude:

- All concurrent mutations are linearizable.
- Any quorum read forms a multi-row transactional snapshot.
- Repair is unnecessary.
- An accidental delete can be rolled back via quorum.
- Every CL behaves identically across all topologies/versions.

Cassandra resolves conflicts via mutation timestamps and its leaderless design; carefully analyze concurrent write scenarios.

## 26. Cassandra: Combining Read/Write CL

With RF=3 in a single datacenter, we can illustrate:

| Write CL | Read CL | Intuition | Trade-off |
|---|---|---|---|
| ONE | ONE | Wait for few replicas | Stale reads possible; favors latency/availability |
| QUORUM | QUORUM | 2/3 for both | Model quorum intersection; tolerates one ideal failure |
| ALL | ONE | Strict write, light read | Writes cannot survive replica outages |
| ONE | ALL | Light write, strict read | Reads cannot survive replica outages |
| ALL | ALL | Every replica participates | Low availability when any node fails |

This table shows **threshold trade-offs**, not a claim that Cassandra delivers full linearizability from those pairs alone.

### Why Not Use ALL Everywhere?

In multi-replica clusters, one slow node or network blip blocks CL=ALL. If the business requires surviving a zone outage, requiring all nodes contradicts the availability goal.

Choose levels by operation type, latency SLA, and fault model, rather than picking the highest setting blindly.

## 27. Multi-Datacenter Cassandra: LOCAL_QUORUM Differs from QUORUM

Suppose the replication strategy is:

~~~text
Datacenter A: RF=3
Datacenter B: RF=3
~~~

`LOCAL_QUORUM` computes quorum inside the local datacenter: two of three local replicas in this model.

`EACH_QUORUM` on supported write paths requires quorum in **every** datacenter — two of three in A and two of three in B here.

Global `QUORUM` evaluates quorum across the total replication factor per Cassandra/config semantics. Verify exact consistency behavior and datacenter policies.

### What If Region/Datacenter B Fails?

- Clients in A using `LOCAL_QUORUM` can continue operating if two A replicas stay available on supported read/write paths.
- Writes requiring `EACH_QUORUM` fail because datacenter B cannot form a quorum.
- If clients fail over regions, local quorum shifts to the coordinator/driver's new local datacenter.
- Multi-DC placement, WAN latency, and network partitions can spike tail latency.

**Local quorums reduce WAN dependence** without automatically creating a cross-region linearizable transaction. Explicitly design consistency scopes and conflict behavior.

## 28. Cassandra LWT Differs from Regular Read/Write Quorums

A requirement like:

> Create a username only if it does not already exist.

cannot be solved by reading at QUORUM and then issuing a normal insert, because two clients can both read "not found" before both write.

Cassandra provides **Lightweight Transactions** with conditions such as:

~~~sql
INSERT INTO usernames (
    tenant_id, username_key, user_id
)
VALUES (
    'shop-17', 'NOVA', 'user-101'
)
IF NOT EXISTS;
~~~

Within that schema, LWT uses consensus and serial consistency to enforce conditions within supported scope.

Trade-off: extra round trips, higher latency, and contention sensitivity. Use LWT for invariants genuinely needing CAS/insert-if-absent, rather than replacing every normal write with LWT unnecessarily.

## 29. MongoDB: Replica Sets and Majority Write Concern

MongoDB replica sets use a primary–secondary model where eligible members participate in elections per configuration.

Example write concern:

~~~javascript
db.orders.insertOne(
  {
    _id: "order-101",
    tenantId: "shop-17",
    status: "PENDING"
  },
  {
    writeConcern: {
      w: "majority",
      j: true
    }
  }
);
~~~

This illustrates acknowledgment/journaling requests; exact support and semantics depend on MongoDB version, topology, and driver. Do not treat it as proof that every replica already holds the data or that the data is backed up.

### Majority Write Differs from Secondary Reads

A majority-acknowledged write meets the replica set's write policy, yet a secondary can still lag when an application reads from it.

Distinguish:

- `writeConcern: "majority"` governs write acknowledgment.
- `readPreference: "secondary"` chooses which node serves the read.
- `readConcern: "majority"` governs visibility of majority-committed state.
- `readConcern: "linearizable"` carries stricter routing/scope rules for supported primary reads.
- Causal sessions help preserve guarantees like read-your-writes when configured properly.

**Majority reads are not automatically linearizable latest reads**, and majority writes do not update all caches/search projections simultaneously.

## 30. MongoDB Voting Majority Does Not Always Equal Data Copies

In a replica set, primary elections use voting membership. Some topologies include members with differing roles, such as an arbiter participating in elections without storing data copies like a normal secondary.

Therefore:

- Counting total "members" does not always equal counting data copies.
- Election majority and write acknowledgment requirements have separate semantics.
- Placement of data-bearing members matters for durability.
- Replica lag, journaling, write concern, and fault models jointly govern safety.
- Never assume an arbiter adds a backup or a data replica.

When designing fault tolerance, explicitly diagram **voting nodes** vs. **data-bearing nodes**, and verify actual topology majority requirements rather than just dashboard member counts.

## 31. DynamoDB: Not Every NoSQL Engine Lets You Tune R/W Directly

Amazon DynamoDB is a managed service exposing API/consistency modes rather than letting users freely set `N=3, W=2, R=2` per table like a tunable leaderless system.

Example read modes:

- Eventually consistent reads on supported paths.
- Strongly consistent reads on base tables and supported local indexes within scope.
- Global Secondary Indexes update asynchronously without the base table's strong-read option.
- Global Tables replicate across regions with distinct multi-region semantics.

Do not take "DynamoDB stores multiple copies" and deduce exact internal W/R thresholds or global linearizability guarantees not published by the API.

**Product contracts and operation scopes** matter more than guessing internal replication layouts of a managed service.

## 32. DynamoDB Global Tables: Scope of Consistency

An app using Global Tables across regions A and B:

~~~text
Write Order v11 confirmed in A
Replication to B not yet complete
Read in B may still see v10
~~~

Strong reads in one region do not automatically expose all writes from other regions instantaneously across every Global Tables configuration.

Clarify:

- Global table mode and conflict resolution.
- Which regions accept writes.
- Whether clients have session affinity or roam regions.
- Whether stale data is acceptable if a region fails.
- Whether business invariants must hold globally or region-locally.
- Whether side effects like payments/inventory live outside the table.

Adding regions improves tolerance for **certain geographic failures**, without automatically solving global concurrent writes or replicated accidental deletes.

## 33. Redis: Replica ACK Is Not Consensus Commit

Redis provides replication and mechanisms to wait for replica acknowledgments in supported deployments/versions, such as `WAIT`.

However:

- Waiting for replicas to receive writes does not mean all replicas durably fsynced.
- Redis replication/failover has its own semantics, distinct from Raft majority commits by default.
- Writes near failover may still be lost depending on persistence, acknowledgment, and fault models.
- Multi-replica knowledge does not create transactions spanning MongoDB or external payment providers.
- Redis AOF/RDB are persistence mechanisms; independent backups require separate planning.

Never call a Redis `WAIT` against two replicas "linearizable consensus" merely because two ACKs arrived.

## 34. Quorum, Durability, and Backup Are Three Distinct Concepts

| Concept | Question |
|---|---|
| Quorum | How many valid nodes suffice for an operation to meet its threshold? |
| Consistency | Which observable read/write histories are permitted? |
| Durability | Which crashes/failures do acknowledged writes survive? |
| Availability | When nodes/networks fail, can operations still return results? |
| Latency | How long does an operation take? |
| Backup/PITR | If current data is corrupt or lost, which past point can we restore to? |

A mistaken DELETE can be majority-acknowledged, durable, and faithfully replicated. That merely means wrong data was reliably preserved — **not that the system can undo it**.

Quorums and replication do not replace backups with retention, fault-domain isolation, and restore drills.

## 35. Latency Trade-Offs When Raising R or W

In a simple model, if a coordinator sends parallel requests to N replicas and awaits K valid replies, completion time tracks **the K-th fastest valid reply**.

Suppose:

~~~text
Replica A: ACK after 10 ms
Replica B: ACK after 20 ms
Replica C: ACK after 300 ms
~~~

Ignoring other overhead:

- W=1 needs only the fastest ACK.
- W=2 waits for the second ACK.
- W=3 waits for the slowest replica.

This illustrates quorum wait intuition, not an exact latency formula for every engine. Real systems add coordinator overhead, leader elections, WAL/fsync, conflict reconciliation, queuing, compression, and network effects.

### Cross-Region Quorums

If writes must await acknowledgments in another region, WAN latency can dominate:

~~~text
Same-zone ACK: a few ms in example
Cross-region ACK: potentially much higher
~~~

A stronger write consistency level under your fault model can raise p95/p99 latency. Benchmark on real topologies rather than assuming "larger quorum is faster because more copies exist."

## 36. Node-Count Fault Tolerance Differs from Latency-Bounded Tolerance

With `N=3, R=W=2`, the simple formula states one replica failure is tolerated. Yet operations can still time out even with only one node dead:

- A surviving node responds slower than the API deadline.
- The coordinator cannot reach two valid replicas.
- Leader election has not finished.
- Read preference/placement prevents picking a healthy node.
- Local quorum is insufficient in the requested datacenter.
- The system is bootstrapping/reconfiguring and lacks valid copies.
- Disk I/O or journals are saturated.

Distinguish:

1. **Node crash tolerance:** assumed dead node count.
2. **Network availability:** whether surviving nodes can communicate.
3. **Latency SLO:** whether operations finish before deadlines.
4. **Durability:** which failures ACKs survive.
5. **Consistency:** which read/write histories are permitted.

Never treat `N-W` as a full uptime guarantee.

## 37. Quorums During Membership Changes

A key initially has replicas:

~~~text
Old membership: {A, B, C}
New membership: {B, C, D}
~~~

If coordinators disagree on membership, some use the old config while others use the new one. Overlap proofs over **a fixed set** no longer suffice.

Consensus systems typically use safe reconfiguration or joint consensus; other distributed engines use routing metadata, bootstrap/streaming/repair, and coordinated placement.

Rules:

- Use product-supported topology change procedures.
- Never manually edit replica lists arbitrarily.
- Ensure data has finished streaming to new replicas.
- Monitor bootstrap, decommission, rebalance, and repair progress.
- Analyze quorums during transitions, not just steady state.

### Raising RF Does Not Immediately Replicate Old Data

When raising replication factor from 2 to 3, the third node takes time to copy data. Desired config differs from **achieved replica coverage**. Verify streaming/repair and placement finished before relying on the new RF for fault tolerance.

## 38. Single-Key Quorum Does Not Create Multi-Key Snapshots

Suppose two accounts exist:

~~~text
Account A: balance = 100
Account B: balance = 100
~~~

A transfer runs:

~~~text
Step 1: A = 90
Step 2: B = 110
~~~

If a report reads A after step 1 and B before step 2, the sum appears as 190. Both individual reads may have satisfied read quorums, yet **the cross-account view is inconsistent**.

Consistent snapshots require transactions with suitable isolation, snapshot coordinators/checkpoints, or domain reconciliation. Per-key quorums do not automatically turn into multi-document/multi-partition serializable transactions.

## 39. Caches and Search Can Still Be Stale

Even when the source DB uses majority writes and strong reads, caches and read models follow separate lifecycles.

Example:

~~~text
Source Service: INACTIVE, version 11
Search Service: ACTIVE, version 10
Cache Service:  ACTIVE, version 10
~~~

Source quorums do not update Search/Cache instantly. When a user clicks book, the source of truth must verify authoritative state inside the write operation.

Protect:

- Read-your-writes/session tokens right after user edits.
- Versioned event application so projections never regress.
- Clear TTL/invalidation policies.
- Fresh authorization checks on sensitive operations.
- Write-time business conditions rather than trusting cache reads alone.

## 40. Monitoring Quorums and Fault Tolerance

### Replicas and Topology

- Per-shard/partition replica health, not just cluster node totals.
- Unreachable/down, bootstrapping, and decommissioning nodes.
- Placement across racks/AZs/regions.
- Applied checkpoints and replication lag.
- Leader elections and membership changes.
- Read repair/anti-entropy backlogs.
- Tombstone counts and repair health.

### Read/Write Operations

- Actual consistency levels used.
- ACK latency by replica/quorum.
- p50/p95/p99 read/write latencies.
- Insufficient-replicas/unavailable errors.
- Timeouts and unknown write outcomes.
- Coordinator retries/speculative attempts.
- Hot partitions and CPU/disk/network pressure.
- Conflicts, stale reads, and version divergence where applicable.

### Data Correctness

- Read-your-writes/monotonic-read violations.
- Invariant breaches such as overselling.
- Idempotency duplicate hits.
- Out-of-order projection events.
- Replica re-sync/recovery duration.
- Backup/PITR restore drill results.

A clean average latency dashboard does not prove every partition retains quorum. Break metrics down by region, partition, CL, and failure mode.

## 41. Fault Injection to Verify Quorums

| Scenario | Question |
|---|---|
| N=3, R=W=2, kill one node | Do reads/writes still meet thresholds within deadlines? |
| Kill two nodes | Do operations reject properly per policy? |
| 2–1 network partition | Which side continues writing per protocol? |
| One very slow follower | How much does p99 quorum latency increase? |
| Leader dies | How do election, failover, and ACKed writes behave? |
| Replica has not applied write | Is read consistency violated? |
| Concurrent writes | Does conflict resolution match contract? |
| Hinted handoff delayed | How long do stale reads persist? |
| Read repair disabled | Does replica divergence grow? |
| Membership change | Do quorums stay safe during rebalancing? |
| One AZ lost | Does replica placement match the fault model? |
| One region lost | How do `LOCAL_QUORUM` and cross-region semantics behave? |
| Timeout after commit | Do retries duplicate side effects? |

Node/network fault tests must run in authorized environments with rollback plans and blast-radius limits. Never disrupt production outside an approved drill process.

## 42. Quorums as One Layer in a Booking App

A booking system has:

- Booking source of truth in NoSQL.
- Slot availability updated when users book.
- Search index for service discovery.
- Redis cache displaying open slots.
- Three source replicas across three availability zones.

Suppose majority write acknowledgment is selected per database capabilities. When one node fails, the source can keep writing if quorum remains.

Yet that alone does not solve:

- Two users reading the same open slot and booking simultaneously.
- Cache showing an open slot when the source is already full.
- Request timeouts followed by client booking retries.
- Search index not yet reflecting locked state.
- Booking and slot reservation living in two separate documents.
- An accidental delete propagating to all replicas.
- A regional outage or backups deleted under the same admin credentials.

A sounder workflow:

1. Use cache/search for discovery.
2. Authenticate tenant and permissions.
3. Reserve the slot via conditional write at the source.
4. Use transactions/workflows when Booking and reservation span records.
5. Record idempotency keys for retries.
6. Sync projections with events carrying `sourceVersion`.
7. Re-verify source state when confirming bookings.
8. Maintain backups/PITR and restore drills.
9. Monitor quorum latency, failovers, and business invariants.

**Quorums make the storage layer fault-tolerant**, while business correctness still requires atomic conditions, transactions, idempotency, and observability.

## 43. Common Misconceptions

**"N replicas means surviving N dead nodes."** Copy count does not permit losing every node; read/write thresholds and failure domains set limits.

**"W=2 guarantees two durable copies on disk."** ACKs have distinct semantics; check journals/fsync and durability policies.

**"R=2 means querying two nodes and taking the fastest reply."** Read protocols must reconcile evidence properly.

**"R+W=N suffices for intersection."** Two sets can still be disjoint. `R+W>N` is required.

**"R+W>N means every read is linearizable."** Membership, ACKs, concurrent writes, and conflict resolution still matter.

**"2W>N creates consensus."** Consensus needs ordering, ballots/terms, and commit rules.

**"N-W is always the exact failure tolerance in all situations."** The formula assumes survivors stay reachable, valid, and fast enough for deadlines.

**"Nodes are healthy so quorum is guaranteed."** Network partitions, overload, or read preferences can still fail operations.

**"Just adding replicas lowers latency."** Larger quorums, networking, and tail latency can slow operations down.

**"Quorum reads repair every replica before returning."** Read repair behavior varies by engine.

**"Sloppy quorums still obey fixed-set intersection formulas."** Fallback nodes break fixed-set assumptions.

**"Cassandra QUORUM is a multi-row serializable transaction."** Consistency levels differ from LWT and transaction scope.

**"LOCAL_QUORUM provides global consistency."** Local datacenter scope does not coordinate multi-region concurrency.

**"MongoDB majority reads are always latest."** Majority-committed state and linearizable latest reads differ.

**"A MongoDB arbiter is a data copy."** Arbiters serve voting/election roles, not normal data storage.

**"DynamoDB lets you tune R/W like Cassandra."** Managed services expose API consistency modes rather than raw N/R/W knobs.

**"Redis WAIT is durable majority consensus."** Replication ACKs are not Raft/Paxos commits.

**"Quorums stop two requests from double-booking a slot."** Conditional reservations/CAS, idempotency, and proper transactions/workflows are needed.

**"Raising RF=3 means all records now have three copies."** Rebalancing/streaming/repair may still be in progress.

**"Per-key quorums provide database-wide consistent snapshots."** Multi-key invariants require dedicated isolation/transactions.

**"Quorums replace backups."** Validly issued deletes/bugs replicate accurately; historical recovery is still needed.

## 44. Exercises on N/R/W and Fault Tolerance

### Exercise A — Does It Intersect?

Given `N=5, W=3, R=2`.

**Question:** must every read quorum intersect every write quorum?

**Answer outline:** no. `R+W=5`, equal to N. Write `{A,B,C}` and read `{D,E}` are disjoint.

### Exercise B — When Do Two Write Quorums Intersect?

Given `N=5, W=3`.

**Question:** must any two write quorums intersect?

**Answer outline:** yes, since `2W=6>5` within fixed membership.

### Exercise C — Maximum Failed Nodes

Given `N=5, R=W=3`.

**Question:** how many nodes can be unresponsive at most while reads and writes still meet ideal thresholds?

**Answer outline:** `N-R=N-W=2`. Both tolerate at most two failures assuming survivors remain reachable.

### Exercise D — Light Reads, Strict Writes

Given `N=3, R=1, W=3`.

**Question:** what happens when one node dies?

**Answer outline:** reads still meet the one-node threshold; writes cannot reach three acknowledgments.

### Exercise E — Light Writes, Strict Reads

Given `N=3, R=3, W=1`.

**Question:** what happens when one node dies?

**Answer outline:** writes meet their threshold, while reads fail the all-three requirement. Having data does not mean read APIs stay available under that policy.

### Exercise F — Bad Placement

A partition has RF=3, with all three replicas in the same availability zone.

**Question:** can it survive losing that entire zone?

**Answer outline:** no. Replica placement must span the failure domains the architecture aims to survive.

### Exercise G — Split Network

N=5, majority=3. Cluster splits into groups of three and two nodes.

**Question:** which group holds majority?

**Answer outline:** the group of three, assuming shared membership and internal connectivity; the group of two lacks majority.

### Exercise H — Stale Read

Write v11 is ACKed by A,B. C still holds v10. With `N=3, W=2, R=1`, GET queries only C.

**Question:** can v10 appear?

**Answer outline:** yes. `R+W=3` does not exceed N, so read/write overlap is not guaranteed.

### Exercise I — Intersection Yet Broken Protocol

Write v11 is ACKed by A,B. Read queries B,C yet returns C=v10 immediately, ignoring B=v11.

**Question:** can you cite `R+W>N` to claim the read is correct?

**Answer outline:** no. Intersection helps only if the read protocol actually collects and reconciles evidence across replicas.

### Exercise J — Sloppy Quorum

Home replicas `{A,B,C}`; A unavailable; D temporarily accepts the write alongside B.

**Question:** does the intersection condition computed on `{A,B,C}` still hold?

**Answer outline:** no; a node outside the home set ACKed the write. Evaluate handoff and protocol semantics.

### Exercise K — Two-Datacenter Cassandra

DC A has RF=3, DC B has RF=3. A write requires `EACH_QUORUM`, yet B has only one active replica.

**Question:** does the write achieve quorum under per-DC majority rules?

**Answer outline:** no; B needs two replicas. `LOCAL_QUORUM` in A could behave differently if A still holds quorum.

### Exercise L — MongoDB Majority

A majority write succeeds; an immediate secondary read returns old state.

**Question:** did the write necessarily fail?

**Answer outline:** no. The secondary may lag; check read preference, read concern, and causal sessions.

### Exercise M — DynamoDB GSI

An item updates on the base table; an immediate GSI query misses it.

**Question:** can you infer "quorum was not reached"?

**Answer outline:** no. GSIs sync asynchronously from the source and carry distinct consistency semantics.

### Exercise N — Inventory and Conditional Writes

A strong GET returns `available=1`. Another client buys before this client submits checkout.

**Question:** do quorums/strong reads prevent overselling if the subsequent write is unconditional?

**Answer outline:** no; a conditional decrement or transaction at the source during the write is needed.

### Exercise O — Timeout After Commit

A client sends a counter increment; commit may have succeeded while the response was lost.

**Question:** is unconditionally retrying `increment` safe?

**Answer outline:** unsafe if each event must be counted once. Use operation IDs/idempotency or reconciliation.

### Exercise P — Adding a Replica

Ops raises RF from 2 to 3 and immediately shuts down one node, assuming all data already has three copies.

**Question:** what step was skipped?

**Answer outline:** verifying streaming/repair/bootstrap finished and placement/coverage is complete before relying on the new RF.

### Exercise Q — N=4 with R=3, W=2

**Question:** are both read-write overlap and write-write overlap guaranteed?

**Answer outline:** `R+W=5>4`, so read-write quorums intersect. Yet `2W=4` equals N, so two write quorums are not forced to intersect. A separate concurrency protocol is needed.

### Exercise R — Partial Outage

`N=3, R=W=2`. One node is dead and one survivor replies after 10 seconds; API timeout is 2 seconds.

**Question:** why can reads/writes time out despite the formula tolerating one failure?

**Answer outline:** node-counting formulas ignore deadlines. Two valid replies may not arrive within 2 seconds.

## 45. Checklist for Choosing a Quorum Configuration

Before changing consistency/replication settings, answer:

1. Is the replication unit **key, partition, shard, or whole replica set**?
2. Does N count **data replicas** or **voting members**?
3. Does the engine expose direct R/W tuning or only preset consistency levels?
4. Do ACKs confirm **memory, WAL, journal, durable commit, or applied state**?
5. Are R/W scoped to **local DC, per DC, or cluster-wide**?
6. Under fixed membership, are `R+W>N` and, if needed, `2W>N` satisfied?
7. Are leaders, consensus, sloppy quorums, or fallback nodes involved?
8. By what rules are concurrent writes ordered and reconciled?
9. What are the read repair, hinted handoff, anti-entropy, and tombstone policies?
10. In the ideal model, what are `N-W` and `N-R`?
11. Does replica placement span target **nodes/racks/AZs/regions**?
12. When quorum is lost, do requests **wait, time out, reject, or return stale**?
13. Does quorum push WAN latency/tail latency past SLOs?
14. Has a new RF been **bootstrapped/repaired** across existing data?
15. Do business invariants need CAS, unique constraints, or transactions?
16. Do caches/search have separate consistency and freshness contracts?
17. Are retries after timeouts idempotent?
18. Do backups/PITR cover accidental drops and corruption?
19. Are dashboards broken down by partition, CL, node, region, and version lag?
20. Have node/zone losses, partitions, failovers, and concurrent writes been drilled?

### Illustrative Architecture Contract

~~~yaml
system: BookingNoSQL
replication:
  targetCopiesPerKey: 3
  placement: threeAvailabilityZones
  membershipChanges: managedByDatabaseProtocol
consistency:
  writePolicy: majorityAcknowledged
  readPolicy: perEndpoint
  ownProfile: readYourWrites
  bookingCommit: conditionalWriteAtSource
failureModel:
  targetUnavailableNodes: 1
  zoneLoss: oneZone
  regionLoss: separateDRPlan
durability:
  acknowledgmentSemantics: verifyWithEngineVersion
  backupPitr: required
correctness:
  idempotencyKey: required
  sourceVersionForProjections: required
  multiDocumentInvariants: transactionOrWorkflow
observability:
  - quorumUnavailableErrors
  - replicaLag
  - readWriteP99Latency
  - repairBacklog
  - failoverDuration
validation:
  - nodeFailureDrill
  - zonePartitionDrill
  - concurrentBookingTest
  - restoreDrill
~~~

YAML is a **design documentation template**, not a configuration automatically enforced by a database. Terms like majority, read/write concern, durability, and replication must be mapped to your real engine's APIs/drivers.

## 46. Conclusion

In the classic read/write quorum model:

- `N` is the target replica count for a key.
- `W` is the required write acknowledgment count.
- `R` is the required valid read response count.
- `R+W>N` guarantees **read and write quorums intersect** within the same fixed replica set.
- `2W>N` guarantees **any two write quorums** within the same fixed set intersect.
- `N-W` and `N-R` are **ideal node-failure limits** for writes/reads to meet thresholds.
- Majority quorum size is `floor(N/2)+1`.

These relationships are valuable for analyzing fault tolerance, yet **do not by themselves guarantee linearizability, durability, multi-document transactions, or business safety**. Correctness also depends on leaders/consensus, conflict resolution, ACK semantics, membership, replica placement, network partitions, and engine-documented capabilities.

> **Enough participating replicas does not guarantee reading the latest state; sufficient quorum does not guarantee all transactions are safe; and multiple replicas do not guarantee recovering accidentally deleted data.**

Choose quorums based on your fault model and real SLOs, protect critical invariants with conditional writes/transactions, verify authority and source data where required, pair with independent backups, and validate through fault injection. That turns N/R/W parameters into an explainable, verifiable, and resilient architectural decision in distributed NoSQL systems.
