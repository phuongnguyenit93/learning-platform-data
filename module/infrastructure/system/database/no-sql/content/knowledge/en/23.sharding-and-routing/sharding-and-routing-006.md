# Consistent Hashing, Token Ranges, and Virtual Nodes in Systems That Use Them

In distributed NoSQL databases, data is often too large or traffic too high for a single machine to handle. The system must decide: **which node owns a data key, where does data move when nodes join or leave, and which node must a client contact to read or write?** These problems belong to **partitioning and routing**.

**Consistent hashing** is a technique that maps both keys and node representatives onto the same hash space, commonly pictured as a **token ring**. Its defining property is that when membership changes, only **a portion** of the keyspace changes owners, rather than most keys shifting locations as in naive modulo division.

Three concepts branch out from this technique and must be kept distinct:

- **Consistent hashing:** a family of algorithms mapping keys to nodes/points in a hash space such that topology changes cause relatively little churn.
- **Token range:** a segment of the hash space that a node or replica set is responsible for serving.
- **Virtual node (vnode):** a physical node owning **multiple non-contiguous tokens or token ranges** instead of a single contiguous segment, helping balance load and parallelize data distribution/movement.

These concepts are especially helpful when studying Apache Cassandra and Dynamo-style designs. However, **not every NoSQL database uses the same consistent hashing ring**: Redis Cluster organizes keys into 16,384 hash slots; MongoDB hashed sharding splits a hashed shard key into chunks; and a managed service may hide its placement algorithm entirely.

This lesson moves from simple hashing, hand-calculating a token ring, and explaining vnodes and replica placement, to connecting with Cassandra, Redis, MongoDB, operations, and Java exercises.

## 1. The Problem: From Partition Key to Data-Hosting Node

Suppose an orders table has keys:

~~~text
tenant_id = "T17"
order_id  = "O801"
~~~

At scale, the application wants to store orders across multiple nodes:

~~~text
                            Clients
                               |
                          API / Driver
                               |
                        Partition key
                               |
                      Routing / placement
                         /     |     \
                        v      v      v
                      Node A Node B Node C
~~~

The **partition key** is the input determining logical placement. Some systems hash the partition key, some use value ranges, and some combine strategies.

An ideal mapping function should be:

1. **Deterministic:** the same key and same topology yield the same result.
2. **Well-dispersed:** given suitable input data, keys do not cluster on a few nodes due to a poor hash.
3. **Routable:** clients/coordinators can find the responsible node or replicas.
4. **Resilient to topology changes:** adding, removing, or replacing a node does not force moving every key.
5. **Failure-domain aware:** replicated data avoids placing replicas in the same rack/AZ per policy.

Consistent hashing primarily solves **mapping and stability under membership changes**. It does not automatically solve replication, quorums, hotspots, authorization, or query performance.

## 2. Hashing the Key: First Step of Partitioning

Given a hash function:

\[
h(k)\longrightarrow t
\]

where:

- `k`: partition key of a record or group of records.
- `h`: a deterministic hash function.
- `t`: token, a value in the token space.

Illustrative example:

~~~text
Key                  Token (simulated)
-----------------------------------
"customer:C01"       12
"customer:C02"       67
"customer:C03"       38
"customer:C04"       91
~~~

These tokens are **simulated numbers** for hand calculation, not Murmur3 outputs or any specific DBMS's actual algorithm.

### Do Not Confuse Hashing with Encryption

Hashing for sharding **is not a data security mechanism**. For instance, MurmurHash3 used for distribution is a non-cryptographic hash; tokens must never be treated as secret IDs, signatures, or proof of access rights.

### A Good Hash Does Not Fix a Bad Partition Key

If the system uses:

~~~text
partition_key = "tenant:VERY_LARGE_TENANT"
~~~

for every event of a massive tenant, all that data can still form a **hot partition** even if the hash spreads other tenants nicely. A hash function disperses **many keys**; it does not split **a single overly hot key**.

## 3. Simple Modulo Partitioning

An intuitive design:

\[
\operatorname{node}(k)=h(k)\bmod N
\]

where `N` is the node count.

Suppose `N=4` and key hashes are:

| Key Hash | `h mod 4` | Node |
| ---: | ---: | --- |
| 12 | 0 | Node 0 |
| 13 | 1 | Node 1 |
| 14 | 2 | Node 2 |
| 15 | 3 | Node 3 |
| 16 | 0 | Node 0 |

This is simple, yet when adding one node:

\[
\operatorname{node}'(k)=h(k)\bmod 5
\]

many keys switch nodes even though the old nodes are healthy:

| Hash | `mod 4` | `mod 5` | Owner Changed? |
| ---: | ---: | ---: | --- |
| 12 | 0 | 2 | Yes |
| 13 | 1 | 3 | Yes |
| 14 | 2 | 4 | Yes |
| 15 | 3 | 0 | Yes |
| 16 | 0 | 1 | Yes |
| 20 | 0 | 0 | No |

Consequences:

- Large amounts of data must be moved or re-read.
- Distributed caches suffer mass invalidation.
- Routing shifts across most of the keyspace.
- Adding a node triggers heavy network and disk load.

**The issue is not that modulo is always wrong.** With a fixed count of logical partitions and a separate `partition → node` mapping table, you can avoid massive remapping. The mistake is **tying a changing node count directly into `hash % N` per key**.

## 4. The Idea Behind Consistent Hashing

Instead of dividing directly by the current node count, we:

1. Pick an ordered hash space.
2. Treat the end and start of the space as connected in a **ring**.
3. Place representative points for nodes onto the ring.
4. Hash each partition key into a **token**.
5. Select the first node encountered moving in a chosen direction (e.g., **ascending token order**).

Illustration with tokens 0 to 99:

~~~text
                  Token 0 / 99
                       |
             A@10      |       B@35
                 \     |      /
                  \    |     /
                   [  RING  ]
                  /         \
             D@85           C@60

Node tokens sorted: 10, 35, 60, 85.
After 99 wraps back to 0.
~~~

We adopt the rule:

> **A key token belongs to the node with the first node token greater than or equal to the key token moving in ascending order, wrapping around to the start if needed.**

Some implementations define boundary details differently; in this lesson, we standardize on ownership intervals **`(previous_token, current_token]`**.

## 5. Hand-Calculating Token Ranges on the Ring

Suppose:

~~~text
Node A at token 10
Node B at token 35
Node C at token 60
Node D at token 85

Token universe: 0..99 (illustrative)
~~~

Ranges owned by each node:

| Node | Node Token | Ownership Interval | Matching Integer Tokens |
| --- | ---: | --- | --- |
| A | 10 | `(85, 10]` — wraps 99→0 | 86..99 and 0..10 |
| B | 35 | `(10, 35]` | 11..35 |
| C | 60 | `(35, 60]` | 36..60 |
| D | 85 | `(60, 85]` | 61..85 |

These intervals are **non-overlapping and cover the entire token space `0..99`**. Every token has exactly one owner in a **single-copy** model.

Routing examples:

~~~text
hash(key-1) =  7  → Node A
hash(key-2) = 24  → Node B
hash(key-3) = 50  → Node C
hash(key-4) = 80  → Node D
hash(key-5) = 96  → Node A
~~~

### Mind Open and Closed Boundaries

Under **`(previous, current]`**:

- Token 35 belongs to B, not C.
- Token 36 belongs to C.
- Token 85 belongs to D.
- Token 86 belongs to A.
- Token 10 belongs to A.
- Token 11 belongs to B.

If a problem switches to **`[previous, current)`**, update owner selection accordingly. One `=` sign difference breaks boundary routing.

## 6. Wrap-Around: Spanning from the End of the Ring to the Start

In the `0..99` model, Node A owns:

~~~text
(85, 10] =
  86, 87, ..., 99, 0, 1, ..., 10
~~~

This interval is called a **wrap-around range** because it crosses the top of the space back to zero.

A range check in the illustrative model:

~~~java
static boolean belongsToRange(
        int token, int previous, int current) {
    if (previous < current) {
        return token > previous && token <= current;
    }
    if (previous > current) {
        // Wrap-around.
        return token > previous || token <= current;
    }
    // previous == current needs an explicit convention, e.g.,
    // a single node owning the entire ring.
    throw new IllegalArgumentException(
            "Ambiguous full-ring range");
}
~~~

Never write the naive condition:

~~~text
token > previous AND token <= current
~~~

for every interval, because for wrap-around `previous=85` and `current=10`, that condition is always false.

### Real Token Spaces Are Not `0..99`

Small numbers simplify hand math. Cassandra uses partitioners with vast token spaces; under the common `Murmur3Partitioner`, tokens span signed 64-bit integers. Implementations must use the **DBMS's exact token-ring logic**, never manually taking modulo 100 or altering tokens during routing.

## 7. Adding a Node to the Ring: Only One Segment Changes Owners

Initial ring:

~~~text
A@10, B@35, C@60, D@85
~~~

Add Node E at token 48:

~~~text
Before: (35, 60] belonged to Node C.
After:  (35, 48] belongs to Node E.
        (48, 60] belongs to Node C.
~~~

Example table:

| Key Token | Previous Owner | New Owner | Changed? |
| ---: | --- | --- | --- |
| 12 | B | B | No |
| 38 | C | E | Yes |
| 46 | C | E | Yes |
| 48 | C | E | Yes |
| 49 | C | C | No |
| 73 | D | D | No |
| 96 | A | A | No |

**Only keys in `(35, 48]`** change owners in the single-copy ring model.

This is the key contrast with `hash % N`: membership changes while most keys keep their owners.

### Adding a Node Does Not Materialize Data on It Automatically

Placement metadata may declare that E owns `(35, 48]`, yet **existing data in that range still must transfer** from appropriate sources to E via bootstrap/streaming, depending on the system.

Distinguish three stages:

~~~text
1. New owner map is computed.
2. Actual data has transferred to E.
3. E is eligible to serve per consistency/repair policy.
~~~

Never mark step 1 as “migration complete”.

## 8. Removing or Losing a Node: Which Range Changes Owners?

Continuing with the ring after adding E:

~~~text
A@10, B@35, E@48, C@60, D@85
~~~

If Node C is removed from the ring:

~~~text
Before: (48, 60] belonged to C.
After:  (48, 85] belongs to D.
~~~

D becomes the primary owner of C's former range in the single-copy model. Other ranges need not change.

### Planned Removal Differs from Sudden Node Failure

- **Planned decommission:** the DBMS streams data, updates topology, and waits for safety checkpoints.
- **Node crash:** metadata/replica sets may not shift immediately; other nodes can **serve replicas** depending on RF and consistency level, or wait for node replacement.
- **Node replacement:** replicas must be rebuilt via streaming/repair to restore redundancy.

Do not take “removing C gives its range to D” as a complete picture of production Cassandra. With `RF > 1`, **multiple nodes hold replicas**, and fault-tolerance strategies create richer placement shifts.

## 9. How Much Remapping Does Consistent Hashing Avoid?

In a balanced hash model with randomly and uniformly placed node tokens, adding the `(N+1)`-th node assigns the new node an expected fraction of the keyspace of roughly:

\[
\frac{1}{N+1}
\]

For example, adding a 5th node to a uniform 4-node cluster:

\[
\mathbb E[\text{share of new node}]\approx \frac{1}{5}=20\%
\]

**This is an expectation under a uniform random model, not a law that every added node takes exactly 20% of keys.** If a node's token lands close to the previous token, it claims a tiny slice; if it lands after a wide gap, it claims a huge slice.

### Multiple Replicas Complicate Data Movement

When `RF=3`, changing the ring can shift:

- The primary/preferred owner of a token range.
- The three-replica set per replication strategy.
- Data needing streaming so new replicas hold complete copies.
- Request routing, coordinator preferences, and repair coverage.

Hence **the fraction of keys changing primary owners** does not always equal **the fraction of bytes transferred over the network** during real bootstrap operations.

## 10. Weakness of One Token per Node

If four nodes have tokens:

~~~text
A@10, B@35, C@60, D@85
~~~

then segment lengths are:

~~~text
A: 25 tokens (86..99 and 0..10)
B: 25 tokens
C: 25 tokens
D: 25 tokens
~~~

This ring looks balanced because tokens were deliberately spaced evenly.

Now try:

~~~text
A@10, B@12, C@70, D@85
~~~

Then:

~~~text
A: (85, 10] → 25 tokens
B: (10, 12] →  2 tokens
C: (12, 70] → 58 tokens
D: (70, 85] → 15 tokens
~~~

C owns most of the hash space while B owns almost none. **One random token per node yields high load variance** when node counts are small or token spacing is uneven.

If each node gets one manually spaced token, adding/removing nodes requires careful token math and heavy rebalancing steps.

**Virtual nodes** distribute smaller ranges across physical nodes.

## 11. What Is a Virtual Node (vnode)?

A **vnode** is a logical token/range ownership unit; one physical node can be assigned multiple distinct tokens on the ring.

Example:

~~~text
Physical Node A has tokens: 10, 50
Physical Node B has tokens: 25, 65
Physical Node C has tokens: 40, 80
~~~

Token order:

~~~text
10(A) → 25(B) → 40(C) → 50(A) → 65(B) → 80(C) → wrap 10(A)
~~~

Ownership:

| Current Vnode/Token | Owned Token Range | Physical Node |
| --- | --- | --- |
| A@10 | `(80, 10]` | A |
| B@25 | `(10, 25]` | B |
| C@40 | `(25, 40]` | C |
| A@50 | `(40, 50]` | A |
| B@65 | `(50, 65]` | B |
| C@80 | `(65, 80]` | C |

Notice **A does not hold just one contiguous interval**:

~~~text
Node A: (80, 10] and (40, 50]
Node B: (10, 25] and (50, 65]
Node C: (25, 40] and (65, 80]
~~~

Vnodes give nodes multiple segments scattered across the hash space, achieving **better average balance** than one random token per node.

### A Vnode Is Not a Virtual Machine

The name “virtual node” is misleading:

- **Physical node / VM:** a running DBMS instance.
- **Vnode:** a token point or logical range-ownership unit in the placement algorithm.

One machine can own many vnodes, yet they **are not independent against host failure**: if the host dies, every vnode on that host goes down simultaneously.

## 12. How Do Vnodes Improve Balance?

Suppose three physical nodes each receive many well-dispersed tokens.

~~~text
One token/node:
  Node A holds one huge segment.
  Node B holds one tiny segment.
  Node C holds the rest.

Many tokens/node:
  A holds segments A1, A2, A3, ...
  B holds segments B1, B2, B3, ...
  C holds segments C1, C2, C3, ...
~~~

When each node receives many slices from across the ring, total owned range length per node exhibits much lower variance.

### Balancing Token Space Does Not Guarantee Balanced Disk Bytes

Evenly splitting hash space helps only if **keys/partitions and data sizes** roughly fit the assumption:

~~~text
Range X: 10 million small records
Range Y: 1 gigantic partition
~~~

Two ranges of equal ring length can differ wildly in disk usage. Likewise, equal bytes do not guarantee equal requests/sec.

Vnodes improve **ownership granularity**, but do not automatically fix:

- Partition-size skew.
- Hot tenants or hot products.
- Overheated newest time-series partitions.
- Single keys updated concurrently by many clients.
- Queries with wide fan-out across many partitions.

Fixing hotspots requires **partition-key design, bucketing, sharded counters, caches, pre-aggregation, or access-pattern changes**, not simply adding vnodes.

## 13. Vnodes When Adding a Node: Parallel Streaming from Many Sources

A new node in a one-token-per-node system may have to pull most of its data from **one successor node**.

With vnodes:

~~~text
Old nodes: A, B, C
New node:  D

D receives new tokens:
  D1 inside an old range of A
  D2 inside an old range of B
  D3 inside an old range of C
~~~

D can stream slices from **multiple source nodes**. This distributes streaming sources and avoids hammering just one machine.

### Trade-Offs

Many ranges also mean:

- More ownership metadata.
- More token-range tasks for streaming, rebuilding, and repairs.
- More connections and coordination points in certain operations.
- Harder verification of exact placement.

Therefore **more vnodes is not always better**. Choose tokens/node based on DBMS version, operational tooling, balance goals, and deployment documentation.

## 14. Weighted Placement and Heterogeneous Nodes

A cluster might contain:

~~~text
Node A: 8 TB usable
Node B: 8 TB usable
Node C: 16 TB usable
~~~

If data splits equally **per node**, C may be underutilized. One idea is **weighted/target ownership** so beefier nodes take more token ranges.

Desired split:

~~~text
A: 25% ownership
B: 25% ownership
C: 50% ownership
~~~

However, **doubling `vnode` count does not automatically yield clean weighted placement across every Cassandra version**. Token assignment, allocation algorithms, and heterogeneous-node recommendations depend on the engine. Production Cassandra clusters operate under specific tooling assumptions and constraints; consult your exact topology/version docs.

If nodes differ sharply in disk, CPU, or network, balance around the **smallest bottleneck**, not storage alone.

## 15. Vnode Count Must Be Chosen Deliberately

Historical Cassandra docs often cite default vnode counts for different eras, yet **never memorize one fixed number and apply it blindly to every Cassandra version or managed Cassandra service**.

Factors when choosing tokens/node:

| Factor | Fewer Vnodes / Token Nodes | Many Vnodes / Token Nodes |
| --- | --- | --- |
| Ownership ranges | Fewer, simpler | Many smaller segments |
| Balance with random tokens | Can skew significantly | Usually lower variance |
| Adding a node | Fewer sources/ranges to move | Streams from many nodes |
| Metadata/range management | Generally lower | Can grow |
| Repair/streaming complexity | Fewer ranges | Many ranges to track |
| Manual token-placement tuning | Feasible in small clusters | Complex with many tokens |

The goal is not “bigger is better”, but **optimizing across balance, streaming, repair, cluster size, version, and tooling**.

## 16. Consistent Hashing Does Not Replace the Replication Factor

So far, ring examples covered **a single-copy owner**. Production systems usually have `RF > 1`.

Suppose:

~~~text
Ring token order:
A@10 → B@35 → C@60 → D@85

RF = 3
~~~

A simplified mental model hashes **the key token**, then picks multiple nodes per replication rules:

~~~text
hash(key)=20
Primary/preferred placement point: B@35
Replica candidates: B, C, D
~~~

Remember this is only a **ring-principle illustration**.

### Replica Placement Also Depends on Topology

In Cassandra with `NetworkTopologyStrategy`, replication considers:

- RF **per datacenter**.
- Rack labels/snitch.
- Node/token ownership.
- Anti-affinity dispersing replicas across racks.
- Which DC the coordinator is operating in.

**Never treat “walk the next RF consecutive nodes on the ring” as the exact rule for every Cassandra cluster**, because rack-aware placement skips candidates in the same rack for anti-affinity.

## 17. Nodes, Racks, and Datacenters Govern Fault Tolerance

Example DC with three racks:

~~~text
dc_hcm
  rack-a: node-a1, node-a2
  rack-b: node-b1, node-b2
  rack-c: node-c1, node-c2

RF=3
~~~

A partition can be placed on:

~~~text
Replica P1: node-a1 / rack-a
Replica P2: node-b2 / rack-b
Replica P3: node-c1 / rack-c
~~~

If one rack fails, two replicas survive. Under a protocol needing majority `2/3`, this topology meets the surviving-node requirement.

If instead P1 and P2 both sit in `rack-a`, losing `rack-a` leaves only one copy. **Vnodes do not turn two replicas in the same rack into independent failure domains.**

### RF and Vnodes Play Different Roles

| Property | Purpose |
| --- | --- |
| **Token placement** | Assigns hash segments to nodes |
| **Virtual nodes** | Splits ownership into many small segments per node |
| **Replication factor** | Sets desired replica count |
| **Rack/DC awareness** | Avoids correlated failures across replicas |
| **Quorum/consistency level** | Sets read/write participation rules |

A sound design combines these mechanisms rather than substituting one for another.

## 18. Cassandra and `Murmur3Partitioner`

In modern Apache Cassandra, **`Murmur3Partitioner`** is the standard partitioner. It hashes the **partition key** into a token, after which ring topology and replication strategy determine replicas.

Under `Murmur3Partitioner`, the token space spans **signed 64-bit integers** per partitioner semantics.

~~~text
partition key
     │
     ▼
Murmur3Partitioner
     │
     ▼
signed 64-bit token
     │
     ▼
Token ring / replica placement
~~~

### Understanding “Hash the Partition Key” Correctly

Suppose schema:

~~~sql
CREATE KEYSPACE shop
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc_hcm': 3
};

CREATE TABLE shop.orders_by_customer (
    tenant_id text,
    customer_id text,
    order_id text,
    placed_at timestamp,
    total_minor bigint,
    PRIMARY KEY ((tenant_id, customer_id), order_id)
);
~~~

The partition key is the **pair `(tenant_id, customer_id)`**, not `order_id`. All rows sharing that key pair follow the **same token/replica placement**, distinguished inside the partition by clustering key `order_id`.

This lets you read one customer's orders from one partition, yet if one customer has millions of orders with heavy reads/writes on that partition, it grows oversized/hot. **The token ring does not split a single partition key across nodes.**

### Hash Exactness

Never concatenate display strings like `tenant_id + ":" + customer_id` and run an arbitrary Murmur3 library to guess Cassandra tokens. CQL type encoding, multi-component partition-key serialization, partitioner, and version must match exactly; **the driver/DBMS computes real tokens**.

## 19. Cassandra: Replication Strategy and Token Ownership

Multi-DC keyspace example:

~~~sql
CREATE KEYSPACE orders_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3,
    'dc_hn': 3
}
AND durable_writes = true;
~~~

Meaning:

~~~text
Each partition:
  3 replicas in dc_hcm
  3 replicas in dc_hn
~~~

**Token ring and RF combine:** tokens decide key ranges, replication strategy picks actual replica nodes in each DC, and Cassandra coordinates reads/writes per consistency level.

### A Partition Is Not Split by Clustering Rows

If:

~~~text
tenant_id=T1, customer_id=C42
  orderId=O1
  orderId=O2
  orderId=O3
~~~

all three rows share the same partition key and token—they are not distributed around the ring by `orderId`. Changing clustering order only affects intra-partition layout/read order, **not token hashing**.

## 20. Cassandra: Vnode Count and Token Configuration

Cassandra provides token-assignment settings/mechanisms, such as single-token or multi-token/vnode modes depending on deployment and version.

Conceptual model:

~~~text
Node A:
  tokens tA1, tA2, tA3, ...

Node B:
  tokens tB1, tB2, tB3, ...
~~~

In Cassandra, bootstrap token assignment and parameters like `num_tokens` govern how many tokens a node owns. **Defaults, recommendations, and token-allocation features change across versions and managed services**; never blindly copy values from docs for another version.

### Why Changing Tokens Is a Major Data Operation

If a node's token assignment changes:

- Owners of many token ranges may change.
- New replicas must stream data.
- Old replicas may need post-migration cleanup.
- Repairs and topology metadata must update.
- Request routing and driver metadata must catch up.

Never edit a live node's token list like a trivial config knob and assume data moves safely on its own.

## 21. Cassandra: Coordinator and Token-Aware Routing

Applications normally do not compute replica nodes from tokens and open raw TCP sockets themselves. The **driver** or **coordinator** handles these steps.

~~~text
Application
     │
     ▼
Cassandra driver
  - partition key routing information
  - token map / replica metadata
  - local DC / load balancing policy
     │
     ▼
Coordinator node
     │
     ├── Replica A
     ├── Replica B
     └── Replica C
~~~

**Token-aware routing** helps the driver pick an appropriate coordinator/prefer a node holding a replica for the accessed partition, cutting unnecessary network hops.

### Not Every Request Is Token-Aware

The driver needs the query's **routing key**. Cases such as:

- Queries omitting part of the partition key.
- Multi-partition batches.
- Analytical/multi-range scans.
- Statements lacking properly typed bound values.

may not route like targeted point lookups.

### Prepared Statements and Binding the Partition Key

CQL example:

~~~sql
SELECT order_id, placed_at, total_minor
FROM shop.orders_by_customer
WHERE tenant_id = ?
  AND customer_id = ?;
~~~

When the driver receives the full partition key and metadata, it can compute the token/routing key where supported.

In Java apps, use prepared/bound statements and configure the driver's local DC accurately so token-aware routing works. Never hardcode “customer C42 always lives on node A”, because rebalancing or failovers move replicas.

## 22. `LOCAL_QUORUM` and Vnodes: Two Orthogonal Dimensions

Suppose a Cassandra keyspace has `RF=3` in `dc_hcm`.

~~~text
Replica set for partition P:
  N1 / rack-a
  N4 / rack-b
  N7 / rack-c
~~~

With `LOCAL_QUORUM`, the arithmetic majority threshold is:

\[
\left\lfloor \frac{3}{2}\right\rfloor+1=2
\]

This does not change whether each node has 1, 16, or more vnodes:

- **RF:** how many replicas a partition needs in the DC.
- **Vnode count:** how many token ranges each node owns overall.
- **`LOCAL_QUORUM`:** how many local-DC replicas must respond for the operation per DBMS semantics.

Never mistake **multiple tokens on one node** for multiple independent ACKs for a partition. **One machine holding 100 vnodes is still one host failure domain**, and cannot substitute for three replicas on three independent nodes.

## 23. Token-Aware Routing Differs from Replicated Data Guarantees

A common fallacy:

> “If the client knows the key's token, it just calls one node and needs no coordinator or quorum.”

Tokens only locate **responsible nodes**. If an operation requires:

- Writing to multiple replicas.
- Read repair or version reconciliation.
- LWT / compare-and-set.
- Transactions or commit conditions.

coordination is still required. Picking a replica at the right location does not automatically make an operation strongly consistent.

### Locality Does Not Mean Freshness

A local node may answer fast while stale, whereas another replica already holds a newer write. When business logic needs fresh reads, choose the right consistency/read concern rather than optimizing network hops alone.

## 24. Cassandra Operations: Bootstrap, Repair, and Ownership

When adding a node, CQL schema and topology metadata assign token ranges to the new node. However, **streaming/repair** is required to move actual data.

Conceptual sequence:

~~~text
1. New node joins via bootstrap procedure.
2. Token/replica metadata map updates.
3. New node streams assigned ranges.
4. Operators monitor throughput, disk, compaction, errors.
5. Verify data/replica health and complete transition.
~~~

Never treat a node showing `UP` as proof that **every token range holds complete data and has been repaired**.

### On Decommission or Replacement

Planned node removal:

- Old range data must stay preserved on nodes matching the new topology.
- Verify capacity and streaming bandwidth.
- Remaining nodes may experience temporary load increases.
- Token-aware drivers must refresh topology.

Sudden node failure:

- Other replicas can serve depending on RF/consistency.
- Redundancy is degraded until replaced/repaired.
- Never delete metadata hastily and assume data is safe.

## 25. Vnodes and Repair: Splitting Ownership Has a Cost

When one node owns many scattered token ranges, anti-entropy repair/streaming must track many intervals:

~~~text
Node A:
  Range A1
  Range A2
  Range A3
  ...
~~~

Pros:

- Multiple data sources can participate in streaming.
- Better ownership balance across many topologies.
- Smaller recovery units per token range.

Potential cons:

- More range metadata and tasks.
- Repairs can be more complex tracking many range/replica-set pairs.
- Too many tiny jobs add overhead.
- In large clusters, topology changes touch many replica sets.

Thus choosing a vnode count is an **operational trade-off**, not one-dimensional maximization.

## 26. Tombstones, TTL, and Offline Replicas

Cassandra uses tombstones for deletes/TTLs per its storage engine. An offline replica can miss a delete:

~~~text
T0: value exists on A, B, C
T1: C goes offline
T2: DELETE replicated to A, B
T3: C returns with old value
~~~

The system needs proper repair/anti-entropy so C learns about the deletion. If tombstones are purged too early before an old replica returns, data **resurrection** risks arise in certain scenarios.

Connection to this lesson:

1. Token ranges decide which data ranges a node owns.
2. RF decides which replicas must stay synchronized.
3. Vnodes increase the number of managed ranges.
4. Repairs must respect topology and retention windows.

**Never lower tombstone grace periods or repair frequency blindly just to save disk** without understanding the running system's semantics.

## 27. Inspecting the Token Ring in Cassandra

Common inspection commands in lab/cluster environments:

~~~bash
nodetool status
nodetool ring
nodetool describecluster
~~~

Purposes:

- Check which nodes are `UP`/`DOWN` and their DCs.
- Inspect token/ownership info reported by tooling.
- Verify topology matches design.
- Spot membership shifts or anomalous distributions.

**Caution:** output can be long with many vnodes; understand how the tool calculates ownership percentages, especially under differing RF/ownership definitions. Never infer from “Node A owns 30% of tokens” that Node A literally holds 30% of bytes or 30% of traffic.

### Metrics to Monitor

| Category | Example Signals |
| --- | --- |
| Token topology | Token ranges, ownership, replica placements |
| Membership | Node `UP`/`DOWN`, bootstrap/decommission status |
| Data distribution | Disk usage/node, table sizes, hot partitions |
| Reads | p95/p99 read latency, timeouts, read inconsistencies |
| Writes | p95/p99 write latency, unavailable writes |
| Streaming | Pending/failed streams, throughput |
| Repair | Last successful repair, mismatched ranges |
| Compaction | Backlog, free disk, write amplification |
| Cross-DC | RTT, lag, inter-DC traffic |

### Never Alter Topology Just Because Output Looks “Ugly”

Changing token ownership/RF in production can move massive data. Follow a capacity plan, backups, change window, and procedures from your exact DBMS version's docs.

## 28. Redis Cluster: Hash Slots, Not a Cassandra Vnode Ring

**Redis Cluster** is a key example of a **different sharding-routing design**.

Redis Cluster organizes the keyspace into **16,384 hash slots** (`0..16383`). Each key maps to a slot via CRC16 and modulo:

\[
\operatorname{slot}(k)
=\operatorname{CRC16}(k)\bmod 16384
\]

(With special rules for **hash tags** in key names.)

~~~text
Key
 │
 ▼
CRC16 / hash tag
 │
 ▼
Hash slot 0..16383
 │
 ▼
Slot ownership map → Redis primary node
 │
 ▼
Optional Redis replicas of primary
~~~

### Similarity to Consistent Hashing

Adding a node **does not recompute `hash(key) % node_count` for every key**. Instead, you **migrate slot ownership** from existing nodes to the new node.

### Differences

- Redis Cluster uses a **fixed-size slot space** and a `slot → node` table.
- Do not describe Redis Cluster as each node owning random vnode tokens on a Cassandra ring.
- Resharding moves **hash slots and their keys**.
- Multi-key operations generally must obey same-slot rules per Redis Cluster constraints.

## 29. Redis Hash Tags: Intentionally Placing Related Keys in One Slot

Redis Cluster supports **hash tags**: a valid curly-braced substring in the key determines the hash slot.

Example:

~~~text
user:{42}:cart
user:{42}:favorites
user:{42}:settings
~~~

Keys sharing hash tag `42` map to the **same hash slot** per Redis Cluster rules.

This helps when running multi-key operations within the scope Redis Cluster supports.

### The Price of Overly Broad Hash Tags

If every key uses:

~~~text
{all-users}:...
~~~

everything collapses into **one slot**, creating a hotspot and defeating distribution.

**Just like partition-key design:** colocation aids joint operations but creates imbalance if the group grows too large or hot.

### Slot Migration and Redirects

When a slot moves from Node A to B, clients can receive routing responses like `MOVED`/`ASK` depending on cluster and migration state. Redis Cluster drivers refresh routing maps per supported rules.

Never hardcode slot owners long-term in application code; resharding or failovers change ownership.

## 30. MongoDB Hashed Sharding: Same Goal, Different Algorithm

**MongoDB** supports **hashed sharding** on shard keys. The key is hashed for distribution; **chunks/ranges** of the hashed shard-key space are assigned to shards with balancing/migration mechanisms.

Illustrative syntax (requires an already configured sharded cluster and matching version/index prerequisites):

~~~javascript
sh.shardCollection(
  "shop.orders",
  { customerId: "hashed" }
);
~~~

Conceptual path:

~~~text
customerId
   |
   v
Hashed shard-key value
   |
   v
Chunk/range metadata
   |
   v
Shard owner
   |
   v
mongos/router (in architectures using mongos)
~~~

### Do Not Call Every Hashed Sharding Design a Consistent Hashing Ring

MongoDB hashed sharding, Redis hash slots, and Cassandra's token ring share the goal of **distributing keys and routing**, yet differ in:

- Ownership units: chunks, slots, token ranges.
- Metadata/placement tables.
- Rebalancing/migration procedures.
- Replication and consistency models.
- How drivers/routers access shards.

Hashing keys does not imply the system uses vnodes on a ring using Cassandra's algorithm.

### Hashed Shard Keys Trade Off Query Shapes

Hashing disperses ascending keys or patterns prone to hot tail shards. However, queries over an **original value range** may no longer map to a contiguous shard band as in range sharding.

When choosing a shard key, weigh:

- Do point lookups carry the full shard key?
- Do tenant, time, or customer queries need multiple shards?
- Could a single high-volume customer become a hot key?
- What unique-constraint/index and migration limits apply in your DBMS version?

## 31. Managed NoSQL: Do Not Guess Internal Algorithms

Services like Amazon DynamoDB manage partitioning, placement, and scaling internally. Users choose partition keys/schemas and capacity settings, yet should never assert:

~~~text
DynamoDB always uses the exact Cassandra ring
or
Physical node A holds 256 vnodes
~~~

unless confirmed by official documentation for that service and timeframe.

Study principles:

1. **Read the public contract:** partition keys, item/throughput limits, consistency, APIs.
2. **Never assume undisclosed algorithms** merely because both share the name “hash partitioning”.
3. **Design keys** to avoid skew/hot partitions even when the service manages placement.
4. **Measure workloads** rather than assuming managed scaling eliminates every hotspot.

## 32. Comparing Four Key-Mapping Approaches

| Strategy | Mapping Unit | When Adding Nodes/Shards | Watch Out For |
| --- | --- | --- | --- |
| Direct `hash(key) % N` | Node index by `N` | Changing `N` remaps most keys | Simple, but dynamic membership is painful |
| Consistent hashing ring | `Token range → node` | Mainly adjacent ranges change owners | Placement, migration, and replica semantics |
| Fixed hash slots | `Key → slot → node` | Move slot ownership; key hash stays fixed | Slot count/granularity, multi-key locality |
| Hashed shard key + chunks | `Hashed key → chunk/range → shard` | Split/move chunks via metadata | Query routing and rebalancing per DBMS |

Other algorithm families also exist:

- **Rendezvous hashing / highest-random-weight hashing:** scores each key against every candidate node and picks the top scorer. Membership changes keep mappings fairly stable, with different compute/implementation costs.
- **Jump consistent hash:** maps keys to bucket indices with minimal remapping as bucket count changes in suitable models; limited on arbitrary IDs, weights, or non-sequential membership.
- **Directory-based sharding:** uses a `partition ID → node` lookup table, allowing targeted movement of individual logical partitions.

**Not every remapping-minimizing algorithm uses a token ring or vnodes.** Choose based on requirements, topology, and DBMS behavior.

## 33. Hot Partitions: Why Hashing and Vnodes Are Not Enough

Suppose an event app has 1 million customers. 999,999 write little, while one large customer writes 50,000 events/sec to:

~~~text
partitionKey = "tenant:VIP"
~~~

`VIP`'s token is still **one token**, owned by one fixed replica set.

~~~text
tenant:VIP
    |
    v
hash → token 42
    |
    v
Replica set of token 42
~~~

Increasing vnodes per node without changing the partition key still sends every event with that key to **the exact same logical partition**. Workload overloads the replicas hosting that key.

### Domain-Level Partitioning Fixes

You can split into buckets:

~~~text
partitionKey = (tenant_id, bucket_id)
bucket_id    = hash(event_id) % 16
~~~

Now one tenant spreads across 16 partition keys, each hashing independently. Trade-offs:

- Querying all events of that tenant must read and merge 16 buckets.
- Preserving tenant-wide chronological order is harder.
- Scaling 16 → 32 buckets requires reading both old and new layouts.
- Tenant-wide quota updates are no longer automatically atomic across buckets.

**Partition-key design is a data-modeling and access-pattern problem**, not merely a token-algorithm problem.

## 34. Choosing Composite Partition Keys by Query

Orders example:

~~~text
Option A:
  partitionKey = tenant_id

Option B:
  partitionKey = (tenant_id, customer_id)

Option C:
  partitionKey = (tenant_id, customer_id, month_bucket)
~~~

| Option | Benefits | Risks / Trade-Offs |
| --- | --- | --- |
| `tenant_id` | Same-tenant data colocated logically | Large tenants create huge/hot partitions |
| `(tenant_id, customer_id)` | Spreads by customer; per-customer queries easy | Tenant-wide queries touch many partitions |
| `(..., month_bucket)` | Caps partition size over time; aids retention | Multi-month queries fan out; current bucket can run hot |

When choosing keys, analyze:

1. Cardinality: how many actual partition keys exist?
2. Size distribution per key.
3. Read/write QPS distribution per key.
4. Maximum partition size.
5. Cross-partition query frequency.
6. Transaction/quota, ordering, and retention needs.

Never pick keys merely believing “hashing spreads everything evenly”.

## 35. Consistent Hashing and Rebalancing Are Two Distinct Steps

**Consistent hashing** calculates who *should* own a token range.

**Rebalancing/migration** actually moves physical bytes to the right place.

~~~text
Membership changed
      |
      v
Token/owner map updated
      |
      v
New node assigned ranges
      |
      v
Streaming / copy / catch-up
      |
      v
Consistency/repair verification
      |
      v
Safe cutover / cleanup
~~~

Updating the owner map without moving bytes causes lookups at the new node to miss existing records.

Moving bytes while routers keep stale metadata sends requests to nodes that are no longer owners.

### Multiple Valid Sources May Exist During Migration

The DBMS may need transitional states:

- Source continues serving while target catches up.
- Some requests redirect.
- New writes are captured/forwarded without loss.
- Snapshots and delta/log catch-ups use tracked checkpoints.
- Cleanup runs only after the target is verified safe.

Application authors must never invent a cutover by just updating a `key → node` table without handling concurrent writes.

## 36. Why Does Vnode Count Affect Streaming Load?

Suppose an old node holds one massive segment:

~~~text
Node A: one range occupying 500 GiB
~~~

Adding a new node can force A to transfer a huge contiguous range to the new node. With vnodes:

~~~text
Node A: many ranges, each holding a fraction of data
Node B: many ranges
Node C: many ranges

New Node D can receive:
  some ranges from A
  some ranges from B
  some ranges from C
~~~

In theory, multiple sources stream in parallel. Yet total network/disk bandwidth can still bottleneck, and concurrent streams can raise production latency.

**Better rebalancing capability does not mean free rebalancing.** Configure streaming throttles, disk headroom, compaction monitoring, and product-specific rollback plans.

## 37. When Changing RF, Verify Placement and Ownership

Cassandra example increasing RF in a DC:

~~~sql
ALTER KEYSPACE shop
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3
};
~~~

After changing metadata, newly responsible replicas may need **repair/streaming** to receive historical data per your exact version's guide.

Distinguish:

- **Increasing RF:** adds replicas per partition; differs from adding partition keys.
- **Adding nodes:** adds physical capacity and may shift token owner maps.
- **Adding vnodes:** changes token-ownership granularity on nodes; does not increase copies per key just because a node has more tokens.
- **Rebuild/repair:** brings replica contents into consistency.

These operations **are not equivalent** and should not be run simultaneously in production without a coordinated plan.

## 38. Capacity Math with RF and Vnodes

Suppose a logical dataset is 12 TiB, `RF=3` in one DC, with 12 homogeneous data-bearing nodes.

Rough estimate:

\[
\text{Replicated bytes}\approx12\text{ TiB}\times3=36\text{ TiB}
\]

Average storage:

\[
\frac{36\text{ TiB}}{12\text{ nodes}}=3\text{ TiB/node}
\]

**Never treat 3 TiB as an exact forecast**, because you still have:

- Metadata, indexes, commit logs.
- Tombstones, SSTable versions, compaction overhead.
- Data skew and hot partitions.
- Snapshots/backups.
- Temporary repair/bootstrap space.
- Node outages forcing rebuilds elsewhere.

Vnodes improve **range-ownership** distribution, yet actual bytes may still skew. **RF drives total capacity multiplication**, while vnode count does not multiply stored bytes.

## 39. Vnodes Are Not Replicas: An Important Counterexample

Node A has 64 vnode tokens:

~~~text
Node A:
  vnode A1
  vnode A2
  ...
  vnode A64
~~~

If Node A dies, **all 64 vnodes on A go down together**.

Compare with:

~~~text
Replica 1: Node A
Replica 2: Node B
Replica 3: Node C
~~~

With `RF=3` across three nodes, losing A leaves B and C. With 64 vnodes but only one physical copy per partition, losing A loses access to every partition A owned.

**Never count virtual nodes as 64 independent replicas.**

## 40. Vnodes and Data Locality: Not Every Query Wants Uniform Dispersion

Some queries benefit when related rows share a partition:

~~~text
GET all orders of one customer
GET latest events in one device/time bucket
UPDATE account aggregate atomically
~~~

If your partition key scatters every row by `order_id` instead of `customer_id`, one customer's data spans many partitions:

- Point lookups by order ID route easily.
- Querying all orders of a customer needs secondary indexes, read models, or fan-out.
- Multi-order transactions face different boundaries.

**Consistent hashing optimizes the mapping of chosen partition keys**; it does not decide which rows belong together in one partition.

That is why NoSQL data modeling works **query-first: pick partition keys, then evaluate hashing/placement**.

## 41. Java: Simulating a Consistent Hashing Ring

The snippet below is an **educational experiment** on a token ring; it does not implement Cassandra's `Murmur3Partitioner` or replication.

To align with our hand calculations, we use token space **`0..99`** and four nodes at tokens `10, 35, 60, 85`. The code uses `CRC32` to turn key strings into non-negative integers modulo 100—merely a **simple lab hash**, never for production DBMS routing.

Create `ConsistentHashRingDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;
import java.util.zip.CRC32;

public final class ConsistentHashRingDemo {

    private static final int TOKEN_SPACE = 100;
    private final NavigableMap<Integer, String> ring =
            new TreeMap<>();

    public void addToken(int token, String nodeId) {
        if (token < 0 || token >= TOKEN_SPACE) {
            throw new IllegalArgumentException("Invalid token");
        }
        if (ring.containsKey(token)) {
            throw new IllegalArgumentException("Token collision");
        }
        ring.put(token, nodeId);
    }

    public static int tokenForKey(String key) {
        CRC32 crc = new CRC32();
        byte[] bytes = key.getBytes(StandardCharsets.UTF_8);
        crc.update(bytes, 0, bytes.length);
        return (int) (crc.getValue() % TOKEN_SPACE);
    }

    public String ownerOfToken(int token) {
        if (ring.isEmpty()) {
            throw new IllegalStateException("Empty ring");
        }
        if (token < 0 || token >= TOKEN_SPACE) {
            throw new IllegalArgumentException("Invalid token");
        }

        // First node token >= key token; wrap to first entry.
        Map.Entry<Integer, String> entry =
                ring.ceilingEntry(token);
        if (entry == null) {
            entry = ring.firstEntry();
        }
        return entry.getValue();
    }

    public String ownerOfKey(String key) {
        return ownerOfToken(tokenForKey(key));
    }

    public static void main(String[] args) {
        ConsistentHashRingDemo ring =
                new ConsistentHashRingDemo();
        ring.addToken(10, "A");
        ring.addToken(35, "B");
        ring.addToken(60, "C");
        ring.addToken(85, "D");

        System.out.println("token=7  owner=" +
                ring.ownerOfToken(7));
        System.out.println("token=38 owner=" +
                ring.ownerOfToken(38));
        System.out.println("token=73 owner=" +
                ring.ownerOfToken(73));
        System.out.println("token=96 owner=" +
                ring.ownerOfToken(96));

        // Snapshot ownership of 1,000 sample keys.
        Map<String, String> before = new TreeMap<>();
        for (int i = 0; i < 1000; i++) {
            String key = "order-" + i;
            before.put(key, ring.ownerOfKey(key));
        }

        // Add new node E between B@35 and C@60.
        ring.addToken(48, "E");

        int moved = 0;
        for (Map.Entry<String, String> item : before.entrySet()) {
            String afterOwner = ring.ownerOfKey(item.getKey());
            if (!item.getValue().equals(afterOwner)) {
                moved++;
                // Only the old C range (35,48] may move to E.
                if (!"C".equals(item.getValue())
                        || !"E".equals(afterOwner)) {
                    throw new AssertionError("Unexpected movement");
                }
            }
        }
        System.out.println("Moved keys after E@48: " + moved);
    }
}
~~~

Run:

~~~bash
javac ConsistentHashRingDemo.java
java ConsistentHashRingDemo
~~~

Expected initial lines:

~~~text
token=7  owner=A
token=38 owner=C
token=73 owner=D
token=96 owner=A
Moved keys after E@48: <a number between 0 and 1000>
~~~

The last line depends on CRC32 outputs across 1,000 sample keys, while the program explicitly asserts that **whenever ownership changes, it moves strictly `C → E`** per the chosen ring rules and token positions.

### Modify the Experiment

1. Change E's token from 48 to 58 and re-run; how does the moved-key count change?
2. Add a new token at 0; which keys can change owners?
3. Remove token `C@60` and compare ownership against the prior ring.
4. Increase token space to 1,000 to observe finer granularity.
5. Add multiple tokens for Nodes A/B/C; compare total ownership length per node.

**Never use `CRC32 mod 100` to shard real data.** A tiny space suffers heavy collisions; the goal here is understanding the algorithm.

## 42. Java: Extending the Model with Virtual Nodes

Keeping the same `TreeMap`, multiple vnodes are simply **multiple token entries pointing to the same physical node**.

Idea:

~~~java
ConsistentHashRingDemo ring =
        new ConsistentHashRingDemo();

ring.addToken(10, "A");
ring.addToken(50, "A");

ring.addToken(25, "B");
ring.addToken(65, "B");

ring.addToken(40, "C");
ring.addToken(80, "C");
~~~

`ownerOfToken` still works unmodified because it locates the first token entry `>=` key token and returns the corresponding `nodeId`.

### Counting Ownership Length on the Illustrative Ring

With tokens `0..99`:

| Node | Intervals | Total Integer Tokens |
| --- | --- | ---: |
| A | `(80, 10]` and `(40, 50]` | `30 + 10 = 40` |
| B | `(10, 25]` and `(50, 65]` | `15 + 15 = 30` |
| C | `(25, 40]` and `(65, 80]` | `15 + 15 = 30` |

Node A owns 40% of the token universe, while B and C own 30% each. This shows **multiple vnodes do not automatically guarantee identical exact shares**; token positions dictate total ownership.

### Token Collisions When Assigning Vnodes

If two vnodes hash to the **exact same token**, you need detection, resolution, or re-selection rules. In `addToken`, we deliberately throw an exception to prevent silently overwriting an owner.

In a 64-bit token space with a good hash, collision probability is vastly lower than in `0..99`, yet never assume collisions are impossible. DBMS token-allocation/metadata mechanisms must handle them cleanly.

## 43. Scenario: Many Physical Nodes, Yet Still Unbalanced

Suppose every node holds the same number of vnodes, yet real traffic looks like:

~~~text
Node A: many small partitions → CPU 20%
Node B: few huge partitions   → disk 85%
Node C: one hot partition     → CPU 95%
~~~

The ring looks balanced by token count or ownership %, yet the cluster bottlenecks.

### What to Measure

- Disk bytes per node and per table.
- QPS/latency per partition key.
- Hot reads/writes.
- SSTable/compaction backlog.
- Network in/out and streaming.
- Cache hit rate and memory pressure.
- Largest partition size.

Remediation depends on root cause:

- **Uneven token ranges:** check vnode/token allocation.
- **Partition-size skew:** redesign partition keys or bucketing.
- **Single hot key:** cache, sharded counters, serialization/coordination, or a different write model.
- **Unequal nodes:** check capacity weighting/tooling per DBMS.
- **Large cross-partition queries:** build read models matching access patterns.

Never reflexively “increase vnodes 10×” before knowing whether the issue is token balance or a hot key.

## 44. When One Node Fails, What Do Other Replicas Handle?

Cassandra `RF=3` example:

~~~text
Partition P replicas:
  A (UP)
  B (UP)
  C (DOWN)
~~~

If reads/writes require `LOCAL_QUORUM` in an `RF=3` DC, the arithmetic threshold is 2. A and B **can** satisfy it while both are reachable and protocol rules hold.

However:

- A and B must never be two vnodes on the same physical host.
- Account for version consistency and write acknowledgments.
- Node C must catch up when it recovers.
- If a new Node D replaces C, data must be streamed/repaired.

**Virtual nodes distribute ownership; they do not replace replica redundancy.**

## 45. Does Adding Nodes Change Client Queries?

At the API contract level, the application still calls:

~~~text
getOrder(tenantId, customerId, orderId)
~~~

while the underlying token map shifts during scaling.

### Right Design

- Drivers/coordinators refresh topology metadata.
- Routing keys still derive from the partition key.
- Queries never hardcode a node address for a customer.
- Routing retries follow driver semantics.
- Business key identity never changes merely because physical ownership shifted.

### Fragile Design

~~~text
customer C42 → always call node-3.company.local
~~~

If `node-3` is decommissioned or `C42`'s keys move to other replicas, static mappings break.

**Shard placement is mutable infrastructure detail**, whereas **business keys must remain stable**.

## 46. Operational Error: Adding a Node Without Streaming Data

Suppose:

~~~text
T0: Node A owns range R
T1: Metadata updates; Node D is assigned range R
T2: Client routes GET key in R to D
T3: D has not streamed that key yet
~~~

In a DIY routing setup without forwarding or cutover guards, clients see false `NOT_FOUND` responses.

In real DBMSs, bootstrap/decommission workflows include safeguards against unsafe states. **Never bypass those procedures by manually editing owner tables and copying files.**

A migration plan requires:

1. Provisioning the new node and capacity.
2. Syncing snapshot/range data.
3. Catching up concurrent writes occurring during copy.
4. Verifying data completeness and topology.
5. Switching routing safely.
6. Cleaning up the source only after cutover succeeds.

This is a conceptual outline, not a universal step order for every Cassandra/Redis/MongoDB version.

## 47. Anti-Pattern: Treating a Token as a Customer's Permanent Home

A customer has:

~~~text
partitionKey = (tenant=T1, customer=C42)
token = t42
~~~

Token `t42` stays stable if partitioner and serialization stay unchanged. Yet **the node responsible for that token can change** when:

- Nodes join or leave.
- Token assignments rebalance.
- Replication strategy changes.
- Rack/DC topology changes.
- Failover/routing policies change.

Never store in an order document:

~~~json
{
  "customerId": "C42",
  "permanentNode": "node-7"
}
~~~

assuming physical location is a permanent customer attribute.

If your app needs a **stable logical shard ID**, manage it as an abstraction and let the `logical shard → physical node` mapping change by design.

## 48. Consistent Hashing vs. Rendezvous Hashing

Both aim to move few keys on membership changes, via different algorithms.

### Consistent Hashing Ring

~~~text
hash(key) → token on ring
           → successor token node
           → owner
~~~

### Rendezvous / Highest-Random-Weight Hashing

~~~text
For each candidate node n:
    score(key, n) = hash(key + nodeIdentity)

Owner = node with highest score
~~~

Key property: with a stable scoring function and selection rule, adding a new node only moves keys where the new node beats existing scores; remaining keys stay put. Removing a node mainly moves keys previously owned by that removed node.

Rendezvous hashing does not require a token ring or vnodes of the same shape, though weighted variants exist.

### Comparing Them

| Aspect | Ring Consistent Hashing | Rendezvous Hashing |
| --- | --- | --- |
| Representation | Token ranges on a ring | Per-key/candidate scores |
| Lookup | Find successor in token map | Compute/rank candidate scores |
| Topology changes | Split/shift ranges | Keys pick new winner by score |
| Weighted variants | Token allocation/weighting | Weighted rendezvous variants |
| Observability | Explicit ownership ranges | Score logic, less range-oriented |

Specialized variants optimize lookups for large node counts; do not compare performance from this simple diagram alone.

## 49. “Consistent Hashing” Is Not “Strong Consistency”

Both terms contain the word *consistent*, yet address **two completely different problems**.

- **Consistent hashing:** stabilizes `key → location` mappings when node counts change.
- **Consistency model:** governs which read/write histories clients may observe, such as linearizability, causal, or eventual consistency.

A system using consistent hashing can still:

- Read from stale replicas.
- Provide eventual consistency.
- Offer scoped transactions.
- Use stronger quorums on selected operations.

**Never infer transaction or read-freshness guarantees from the name of the sharding algorithm.**

## 50. Security and Sensitive Data in Routing

Hashing a partition key for routing does not replace:

- Tenant/user authorization.
- Encryption at rest and in transit.
- Validation of IDs and routing inputs.
- Protecting metadata/topology endpoints.
- Rate limiting against hot-key abuse.

For example, if customer `C42`'s token is easy to guess, that **does not grant a client permission to read `C42`**. Enforce tenant ownership in the security layer, independent of which node hosts the key.

Never use Cassandra Murmur3 tokens as **security tokens** or authentication credentials. They exist for data distribution, not cryptographic secrecy.

## 51. Practice Exercises

### Exercise 1 — Modulo When Adding a Node

Given `h(key)=13, 14, 15, 16, 17, 18`, compute owners under `hash % 4` and `hash % 5`. Count how many keys change owners.

**Hint:** modulo remainders usually change when `N` changes; direct division by `N` remaps many keys.

### Exercise 2 — Basic Token Ring

Token space `0..99` with `A@10, B@35, C@60, D@85`. Find the owner of tokens `0, 10, 11, 35, 36, 60, 61, 85, 86, 99`.

**Hint:** use `(previous, current]` and remember wrap-around.

### Exercise 3 — Ring Boundaries

Node `A@10` has predecessor `D@85`. Write the exact set of integer tokens owned by A and explain why `85` is not in A while `86` and `10` are.

**Hint:** `(85, 10]` contains `86..99` and `0..10`.

### Exercise 4 — Adding a Node

Add `E@48` to ring `A@10, B@35, C@60, D@85`. Which token set changes owners? Which stays unchanged?

**Hint:** only `(35, 48]` moves from C to E in the single-copy model.

### Exercise 5 — Removing a Node

After adding `E@48`, remove `C@60`. Which interval changes owners and who is the new owner?

**Hint:** `(48, 60]` moves from C to `D@85`.

### Exercise 6 — Why Is One Token/Node Skewed?

Given `A@10, B@12, C@70, D@85`, compute range lengths in `0..99`. Which node holds the most tokens?

**Hint:** C owns `(12, 70]`, length 58 tokens.

### Exercise 7 — Vnodes

Three nodes: `A@10, @50`; `B@25, @65`; `C@40, @80`. List all six ownership intervals and total tokens per node.

**Hint:** `A=40, B=30, C=30` in the illustrative 100-token space.

### Exercise 8 — Vnodes vs. Replicas

One node holds 64 vnodes. If the host dies, do 63 other copies of data remain on the host's other vnodes?

**Hint:** vnodes are logical ownership segments; when the host dies, all vnodes on it fail together.

### Exercise 9 — Cassandra Partition Key

Given table:

~~~sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    order_id text,
    total_minor bigint,
    PRIMARY KEY ((tenant_id, customer_id), order_id)
);
~~~

Do two different orders of the same tenant/customer share the same token or get different tokens? Why?

**Hint:** tokens derive from the **partition key** `(tenant_id, customer_id)`; the clustering key does not alter the token.

### Exercise 10 — Hot Partition

One tenant sends 50,000 events/sec with the same partition key. Increasing from 16 to 256 vnodes/node—does that single partition key automatically split into 16 partitions? Propose an alternative.

**Hint:** the partition key stays identical; design bucketing/sharded counters or a matching write model.

### Exercise 11 — Replication and Racks

A DC has three racks, `RF=3`, and `LOCAL_QUORUM=2`. Compare `1–1–1` placement vs. `2–1–0` placement when losing the rack holding two replicas.

**Hint:** 2 surviving vs. 1 surviving; rack-awareness governs quorum survivability.

### Exercise 12 — Adding a Node Without Streaming

A new owner map moves range `R` from A to D, yet D has not received data. If routers send all `GET`s to D, what errors occur?

**Hint:** false `NOT_FOUND` / stale data; migrations need catch-up and safe cutover.

### Exercise 13 — Redis Cluster

Why does Redis Cluster use 16,384 hash slots yet should not be called a Cassandra vnode ring? What operations are typically involved in adding a Redis node?

**Hint:** fixed slot universe, `slot→node` metadata, and resharding/slot migration.

### Exercise 14 — Hash Tags

Do `user:{42}:cart` and `user:{42}:favorites` share a Redis hash slot? If every user used `{all}`, what goes wrong?

**Hint:** both share tag `42`; a system-wide tag creates a hotspot on one slot.

### Exercise 15 — MongoDB Hashed Sharding

Compare hashed shard keys with Cassandra's token ring regarding management units, balancing, and range-query impact.

**Hint:** MongoDB hashed values group into chunks moved via metadata; not identical to vnode tokens.

### Exercise 16 — Consistent Hashing and Linearizability

Why does routing a key consistently to the same token owner in a fixed topology not prove read-after-write always returns the latest value?

**Hint:** replica lag, consistency levels, and commit protocols are separate concerns.

### Exercise 17 — Capacity

Logical dataset 12 TiB, `RF=3`, 12 nodes. Estimate total replicated bytes and average bytes/node before overhead. What factors make actual numbers differ?

**Hint:** 36 TiB total, 3 TiB/node; skew, WAL, compaction, snapshots, repairs.

### Exercise 18 — RF and Vnode Count

A keyspace has `RF=3`. Node A increases from 8 to 32 vnodes. Is each partition now replicated 12 times?

**Hint:** no; RF and vnode count are independent dimensions.

### Exercise 19 — Token Collision

A lab model uses tokens `0..99`. Two vnodes are assigned token `35`. What must happen? Why can't you silently overwrite the `TreeMap` entry?

**Hint:** collisions in node-token metadata must be detected/resolved by rule, otherwise ownership corrupts.

### Exercise 20 — Java Exercise

Run `ConsistentHashRingDemo`. Add `E@48`, then change to `E@58`. Record how many sample keys change owners and verify which node they came from.

**Hint:** in the single-copy model, only a slice of C's range changes owners; count depends on hash distribution.

### Exercise 21 — Adding a DC

A Cassandra keyspace has `RF=3` in `DC-A` and adds `DC-B` with `RF=3`. Is changing metadata alone enough for `DC-B` to serve all historical data?

**Hint:** requires sufficient nodes/topology, streaming/repair/verification, and matching routing/consistency contracts.

### Exercise 22 — Query-Driven Partition Keys

A system needs “100 latest orders of a customer” and “statistics across all orders of a tenant”. Propose partition keys, read models, or aggregations. Why not scatter every `orderId` randomly and full-scan for both queries?

**Hint:** optimize dominant access patterns first; hashing does not make cross-partition scans cheap.

### Exercise 23 — Failure Domains

A cluster has `RF=3` across three VMs, all in the same AZ. Can it survive one VM failure? Can it survive an entire AZ outage? Does increasing vnodes solve AZ failures?

**Hint:** failures have different scopes; vnodes do not create new physical failure domains.

### Exercise 24 — Deployment Case Study

A rental NoSQL system has 10 million listings, needs lookups by `listingId`, filtering by area, and price updates by `listingId`; it must scale from 6 to 12 nodes.

Analyze:

1. Which partition key suits point lookups?
2. Which secondary index/read model suits area lookups?
3. How do hashes/tokens and vnodes help when adding nodes?
4. Will a super-hot listing automatically split across nodes?
5. How must rebalancing handle reads/writes during movement?
6. Which failures do RF, rack placement, quorums, and backups protect against?

**Hint:** no hash function replaces query- and consistency-driven data modeling.

## 52. Consistent Hashing / Token Partitioning Design Checklist

Before deploying or modifying topology, answer:

| Question | What to Document |
| --- | --- |
| Which partition key does data use? | Types, serialization, cardinality |
| What is the hash/partitioner? | Algorithm name and DBMS version |
| Token universe and range bounds? | Token numbers/types, open/closed, wrap-around |
| Where is the ownership map stored? | Driver, coordinator, routing metadata |
| How many vnodes per node? | Config and token-allocation method |
| Are nodes heterogeneous? | Capacity/weighting policy |
| How many replicas per partition? | RF per DC/cluster |
| How are racks/DCs placed? | Snitch labels and real failure domains |
| What read/write consistency is needed? | `QUORUM`, `LOCAL_QUORUM`, strong/session... |
| Which ranges move when adding nodes? | Bootstrap/streaming plan |
| When does routing cut over? | Safe cutover, catch-up, retries |
| Are hot partitions monitored? | QPS, size, latency per key |
| How are repairs and tombstones managed? | Frequency, retention, lag |
| What if a node/rack/DC fails? | Failure matrix, recovery objectives |
| Does the driver use token-aware routing? | Prepared/bound keys, local DC |
| Are backups/restores independent of replication? | DR drills |
| Are there regional/country data policies? | Residency, backup/CDC constraints |

**Never conclude “the system is balanced and fault-tolerant” from RF or vnode count alone.** Inspect replica maps, workloads, and real failure scenarios.

## 53. Common Misconceptions

| Statement | Problem | Accurate Understanding |
| --- | --- | --- |
| “Consistent hashing means data is always consistent.” | Confuses hashing with consistency models | Hashing governs placement/remapping |
| “`hash modulo N` is a consistent hashing ring.” | Changing `N` moves many keys | Rings/fixed slots/directories handle remapping differently |
| “A virtual node is a virtual machine.” | A vnode is a logical position/range | One machine can hold many vnodes |
| “256 vnodes means 256 replicas.” | Vnode count differs from RF | Each key still has an RF-sized replica set |
| “Vnodes automatically split a hot key.” | Same partition key still yields one token | Redesign keys/buckets |
| “Adding a node moves data immediately.” | Metadata is not bytes | Needs streaming/repair/cutover |
| “Cassandra replicas are always the next 3 nodes.” | Rack/DC strategies have constraints | Driven by token map and replication strategy |
| “`LOCAL_QUORUM` counts vnodes on one host.” | Quorum counts participating replicas, not token entries | Requires replicas on distinct eligible nodes |
| “An `UP` node definitely has fresh data.” | May be lagging or repairing | Verify freshness/health |
| “Redis Cluster is a Cassandra vnode ring.” | Redis uses 16,384 slots | Understand slot maps and hash tags |
| “MongoDB hashed sharding is identical to a ring.” | MongoDB uses hashed shard-key chunks | Inspect routing/chunk migration |
| “Every managed NoSQL uses Murmur3.” | Internals differ or are undisclosed | Rely on public APIs/docs |
| “Token hashes are security secrets.” | Distribution hashes are not encryption | Enforce auth/authz separately |
| “Changing RF instantly gives enough copies.” | New replicas may lack historical data | Run repair/streaming/verification |
| “Raising RF increases failure domains.” | Replicas can share a rack/AZ | Enforce anti-affinity on real infrastructure |
| “Balanced token ring means balanced disk/QPS.” | Partition sizes/hotness can skew | Measure data/traffic per key |
| “Consistent hashing guarantees ACID.” | Transactions and isolation are separate | Design invariants/transactions separately |

## 54. Summary

**Consistent hashing, token ranges, and vnodes** form the core conceptual toolkit for understanding how several NoSQL systems distribute data and scale clusters:

1. **Consistent hashing** maps partition keys and node representatives into a circular token space so adding or removing a node changes owners for a relatively small share of keys.
2. **A token range** is a hash-space segment bound to an owner under exact boundary rules. Under `(previous, current]`, you must handle wrap-around at the end of the ring.
3. **Virtual nodes** let one physical node own many non-contiguous token ranges, improving ownership balance and multi-source streaming while adding metadata/repair overhead.
4. **Vnodes differ from replicas.** RF sets replica counts; vnode count sets ownership granularity; rack/DC awareness sets failure domains; quorums set read/write coordination rules.
5. **Cassandra** exemplifies `Murmur3Partitioner`, token ranges, `NetworkTopologyStrategy`, rack-aware replica placement, and token-aware driver routing. Understand partition keys, clustering keys, and topology metadata accurately.
6. **Redis Cluster** uses a fixed 16,384 hash slots with a `slot-to-node` map; **MongoDB hashed sharding** uses hashed shard keys and chunk metadata. Neither should be described as an exact copy of Cassandra's vnode ring.
7. **Consistent hashing does not fix hot partitions.** A hot key still hits the same replica set; design partition keys/bucketing from access patterns.
8. **When adding/removing nodes, real bytes must move** via bootstrap/streaming/repair per protocol; updating metadata does not ensure safe cutover.
9. **Hashing does not mean strong consistency.** Read freshness, transaction isolation, durability, authorization, and idempotency must be engineered in their proper layers.

**Practical rule:** to understand or improve a NoSQL cluster, trace **`partition key → hash token → token range → replica set → node/rack/DC`**, then simulate **adding a node, losing a node, adding vnodes, and losing a rack**. Once you can answer **which keys change owners, which data must stream, and whether enough replicas/quorum remain**, you understand consistent hashing deeply rather than just picturing a “hash circle”.
