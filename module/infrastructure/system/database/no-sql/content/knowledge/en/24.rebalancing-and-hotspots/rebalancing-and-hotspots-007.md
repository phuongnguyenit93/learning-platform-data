# Rebalancing, Splitting, Merging, and Moving Data Regions Across Systems

In a distributed NoSQL system, data does not stay forever on the machines where it first landed. After months of operation, new nodes join, a major customer generates unusual traffic, data grows unevenly across key ranges, a rack fails, or operators scale down nodes to save costs. The system must then **adjust where data regions are stored and processed** while preserving read/write availability.

Four terms frequently mentioned together are **rebalance**, **split**, **merge**, and **move/relocation**:

- **Rebalance:** bring the distribution of data, traffic, or managed regions closer to a target goal. This is a **goal/process**, not necessarily a single storage primitive.
- **Split:** divide a logical partition unit or key/token range into smaller units so they can be managed or relocated independently.
- **Merge:** combine suitable small units into a larger one to cut overhead when too many tiny regions exist or load drops.
- **Move/relocation:** transfer ownership or physical data of a unit from one node/shard to another while protecting in-flight reads/writes during the transfer.

These concepts are implemented **differently across DBMSs**. MongoDB manages shard-key intervals called *chunks* and moves them across shards; Apache HBase manages *regions* that can split/merge/move; Redis Cluster distributes **hash slots**; Cassandra redistributes **token ranges and replicas** via topology/streaming; DynamoDB largely manages physical partition splitting and placement itself; Elasticsearch has **shards** and relocation workflows, while index split/shrink carry separate constraints.

This lesson belongs to the **Rebalancing and Hotspots** chapter of the **Database NoSQL** module. Its goal is understanding **when each operation helps, what data actually moves, the risks of writing during movement, and each product's boundaries**.

> **Safety scope:** administrative command examples in this lesson are for conceptual understanding and lab practice. APIs, preconditions, syntax, automation, and balancing algorithms vary across DBMS versions. Never execute split, merge, reshard, move, decommission, or topology changes in production based solely on illustrative snippets.

## 1. The Four Operations Are Not Synonymous

Imagine three nodes serving six data regions:

~~~text
Node A: [R1] [R2] [R3] [R4]
Node B: [R5]
Node C: [R6]
~~~

If R1–R6 carry comparable load, Node A holds more regions. A **rebalance** operation can do:

~~~text
Node A: [R1] [R2]
Node B: [R3] [R5]
Node C: [R4] [R6]
~~~

Here, only **moving R3 and R4** is needed—neither split nor merge is required.

Yet if R1 is far larger/hotter than all other regions:

~~~text
Node A: [Very large R1] [R2]
Node B: [R3]
Node C: [R4]
~~~

we may want:

~~~text
SPLIT R1 → R1a + R1b

Node A: [R1a] [R2]
Node B: [R1b] [R3]
Node C: [R4]
~~~

Here, **splitting creates smaller schedulable units**, and then **moving** R1b actually distributes data onto another node.

If previously too many tiny regions existed:

~~~text
Node C: [R10 tiny] [R11 tiny] [R12 tiny] [R13 tiny]
~~~

the system can consider **merging adjacent eligible regions** to reduce metadata, background tasks, and management overhead.

### Comparison Table

| Operation | Changes logical region count? | Changes physical location? | Typical goal |
| --- | --- | --- | --- |
| Rebalance | Maybe or maybe not | Usually yes | Even out data/load |
| Split | Increases region count | Not immediately required | Break up an oversized/hot unit |
| Merge | Decreases region count | Maybe or maybe not | Reduce tiny-region overhead |
| Move/relocation | Usually no | Yes | Shift data/serving ownership |

**Critically:** a split **does not automatically move data to another machine**. A merge **does not shrink total logical data**, and a rebalance balanced by bytes **does not prove QPS is balanced**.

## 2. Distinguishing Logical Partition, Physical Region, and Replica

DBMSs have multiple mapping layers:

~~~text
Business key / access pattern
             |
             v
Logical partition key
             |
             v
Hash token or ordered shard key
             |
             v
Token range / chunk / slot / region
             |
             v
Physical node or shard
             |
             v
Replica placement, if applicable
~~~

A **partition key** may define **a logical partition that should not be split arbitrarily**, while a physical node holds many partitions or token ranges.

Cassandra example:

~~~text
Partition key = (tenant_id="T1", customer_id="C42")
      |
      v
Hash → single token t
      |
      v
Replicas responsible for token t
~~~

If the cluster adds nodes and reassigns token ranges, **customer C42's entire partition** still has one token. A new node may take ownership of storing that partition, yet the system **does not automatically split partition key `C42` in half into two partitions**.

Conversely, in HBase, a table's keyspace splits into **two regions** along a row-key boundary; rows below/above the boundary become two groups servable by different RegionServers.

**Always identify "what is being split?" before expecting benefits.**

## 3. Two Forms of Hotspots: Hot Node and Hot Key

Not every slowdown needs the same remedy.

### 3.1. Hot Node from Holding Too Many Regions

~~~text
Node A: 70% of all data bytes and many partitions.
Node B: 15%.
Node C: 15%.
~~~

If Node A holds many **independent** regions, rebalancing/moving some regions lowers disk I/O and network pressure.

### 3.2. Hot Range from One Oversized Region

~~~text
Node A:
  Range R1 = 2 TiB, 40,000 requests/s

Node B:
  R2 = 100 GiB
~~~

If the system supports splitting R1 at a sensible boundary, we can form R1a/R1b and move one half. Yet this helps only if the workload actually spans both halves after the split.

### 3.3. Hot Key — One Single Identifier Overheating

~~~text
Key: inventory:FLASH-SALE-2026
QPS: 100,000 updates/s
~~~

If you split a range while **all 100,000 updates still target that exact single key**, that key still falls inside **one** post-split range. A single record/key does not split itself into multiple keys.

This situation requires:

- Sharded counters/bucketing if the operation permits.
- Pre-allocated quotas or distributed update rights.
- Caching/read replicas for suitable read-heavy workloads.
- Queues serializing writes per aggregate.
- Changing the data model or business rules.

**Range splitting is not a throughput multiplier for an indivisible hot key.**

## 4. Three Balancing Goals to Measure Separately

A cluster can be balanced in bytes yet unbalanced in QPS, or balanced in QPS while one node hits CPU saturation.

| Metric | What to monitor | Skew example |
| --- | --- | --- |
| **Storage balance** | Bytes/node, disk utilization, compaction overhead | One node at 92% disk, another at 35% |
| **Read balance** | Reads/s, p95/p99, cache hits, scan size | One trending product range receives most GETs |
| **Write balance** | Writes/s, WAL/commit-log throughput, SSTable pressure | Current time bucket absorbs most events |
| **CPU/memory balance** | CPU, GC/heap, cache pressure | Heavy aggregation queries concentrated |
| **Network balance** | In/out, cross-AZ/DC transfers | Streaming saturates bandwidth |
| **Replica/failure-domain balance** | Replica counts by rack/AZ, quorum resilience | Replicas stacked in the same rack |

Therefore, claiming "the cluster has rebalanced" must specify **by which metric, over what window, and under what workload**.

## 5. Range Definitions and Split/Merge Conditions

With ordered range partitioning, a region can be denoted:

\[
R=[a,b)
\]

meaning it contains all keys `k` satisfying:

\[
a\le k<b
\]

Suppose:

~~~text
R = [0,100)
~~~

Split at `s=40`:

~~~text
Before:
  R = [0,100)

After:
  R_left  = [0,40)
  R_right = [40,100)
~~~

Must satisfy:

\[
[0,40)\cup[40,100)=[0,100)
\]

with both intervals disjoint.

### Merging Two Adjacent Regions

~~~text
R1 = [0,40)
R2 = [40,100)

MERGE → R = [0,100)
~~~

Never merge:

~~~text
R1 = [0,40)
R2 = [60,100)
~~~

into `[0,100)` without handling the gap `[40,60)`, as that accidentally claims ownership over data belonging to neither old region.

**Boundary conventions vary by DBMS.** When writing algorithms or inspecting metadata, always use the exact min/max inclusive/exclusive semantics of the target system.

## 6. Range-Based vs. Hash-Based Splitting Differ

With **range sharding** on `created_at`:

~~~text
2026-01-01 ────────── 2026-07-01 ─────────── 2027-01-01
       Region A                 Region B
~~~

You can split at time boundaries to spread historical intervals. Yet **the newest writes still funnel to the end of the timeline**, creating a right-edge hotspot unless the write strategy changes.

With **hash/token partitioning**:

~~~text
partition key → hash → token
       |
       v
Token ranges [a,b)
~~~

Hashing generally scatters diverse partition keys across the token space, reducing skew from ascending input keys. However, one single partition key still hashes to one single token.

### Split Considerations

| Scenario | How does range splitting help? | Limitation |
| --- | --- | --- |
| A range with many independent keys | Splits data/load into two regions | Picking a good split point |
| Continuously ascending keys | Splits historical data | Hot edge can remain hot |
| Single key receiving all writes | Hardly at all | Must change keys/bucketing |
| Giant tenant with one partition key | Does not split the logical partition | Must redesign the partition key |
| Many overly small ranges | Opposite needed: merge | Must weigh overhead |

## 7. How Should the Split Point Be Chosen?

A naive approach picks the value midpoint:

\[
s=(a+b)/2
\]

Yet the **value** midpoint does not necessarily halve **bytes or QPS**.

Example:

~~~text
Range [0,100)
99% of data sits in keys 80..99
1% sits in keys 0..79
~~~

Splitting at 50 creates two ranges:

~~~text
[0,50)   → tiny data
[50,100) → almost all data
~~~

Balance barely improves.

### Ways to Pick Split Points

- By the **median of the key distribution** when balancing row/byte counts.
- By estimated **byte size** on each side.
- By **histogram/quantiles** of keys or tokens.
- By **QPS/hot range** when splitting traffic load.
- By **business/time boundaries** when aiding retention/queries.

Some DBMSs auto-select split points from metadata/size/heat. Never assume every system lets operators dictate exact split points manually.

## 8. Moving Is More Than Renaming the Owner in Metadata

Suppose region `R=[40,80)` holds 500 GiB of data on Node A:

~~~text
Before:
  Node A: owner(R), data(R)
  Node B: no data(R)
~~~

If you only update the map:

~~~text
Owner(R) = B
~~~

while B has not yet received the 500 GiB, requests routed to B can **read missing data or falsely return `NOT_FOUND`**.

Safe movement requires managing two elements:

1. **Physical copy:** existing data actually reaches B.
2. **Authoritative ownership:** at every instant, the system knows who may accept writes and serve reads under the consistency contract.

During the copy, applications keep writing. The hard part is not just the stale snapshot, but **mutations occurring after the snapshot**.

## 9. Typical Lifecycle of an Online Move

A conceptual model:

~~~text
1. PREPARE
   Verify target node, capacity, topology, permissions
           |
           v
2. COPY SNAPSHOT
   Copy data at an appropriate consistent point
           |
           v
3. CATCH UP
   Apply mutations occurring after the snapshot point
           |
           v
4. FENCE / COMMIT OWNERSHIP
   Transfer write authority via safe protocol
           |
           v
5. REDIRECT / ROUTE UPDATE
   Clients/coordinators transition to the new owner
           |
           v
6. VERIFY
   Check metadata, versions, data, metrics
           |
           v
7. CLEANUP
   Remove obsolete temporary copies once safe
~~~

This is a **general conceptual model**, not asserting that every system runs these exact steps or uses identical terms. For example, Redis Cluster uses `MIGRATING`/`IMPORTING` states and key/slot migration; Cassandra uses streaming and topology transitions; MongoDB has chunk migration protocols; HBase uses RegionServer/Master and its own storage mechanics.

### Snapshot and Delta/Catch-Up

Suppose:

~~~text
T0: snapshot of R taken at version 100
T1: copy snapshot to B
T2: client writes version 101 to A
T3: client writes version 102 to A
T4: snapshot copy finishes
~~~

If routing cuts over to B at T4 without shipping 101/102, B misses data.

A safe move path must **track and apply post-snapshot changes**, or use a storage/replication mechanism ensuring the target reads a consistent state upon cutover.

## 10. Ownership and Fencing Tokens

A major risk is **two nodes both believing they hold final write authority**.

~~~text
Node A: "I still own R"
Node B: "I have taken over R"
~~~

If both accept writes independently without coordination rules, split-brain, lost updates, or inconsistent reads occur.

A design can use **ownership generation/epoch**:

~~~text
R, generation=17, owner=A
          |
      safe handoff
          v
R, generation=18, owner=B
~~~

Operations from generation 17 must be **fenced/rejected** at the authoritative boundary once generation 18 commits, per protocol.

### Version Must Be Enforced in the Right Place

It is not enough if B merely holds:

~~~text
isOwner = true
~~~

while A also still holds `isOwner=true` in RAM. A network-partitioned node may not realize topology changed.

Thus fencing must be enforced by **storage/consensus/coordinators or an authoritative ownership mechanism**—not just boolean flags inside two processes.

### Never Dual-Write in the Application Without a Protocol

Seeing data in motion, a developer might try:

~~~text
write(data) → A
write(data) → B
~~~

Yet two independent calls can half-fail, arrive out of order, retry inconsistently, or break uniqueness constraints. Dual-writing is safe only with a protocol guaranteeing commit/replay/idempotency semantics.

## 11. Cutover: When Do Reads/Writes Switch to the New Location?

During movement, some systems serve reads from the source until the target catches up; some redirect; some use shared storage so transferring region serving does not mean copying every byte.

A conceptual contract:

~~~yaml
range: "[40,80)"
oldOwner: "node-A"
newOwner: "node-B"
generationBefore: 17
generationAfter: 18
copyState: "completed"
deltaCatchup: "reached handoff watermark"
writeAuthority: "new owner after committed handoff"
clientRouting: "refresh metadata or follow redirect"
cleanup: "only after safety checks"
~~~

This is **not** metadata from MongoDB/Cassandra/Redis/HBase. It illustrates what a move protocol must define.

If routers update **too early**, reads may fail. If routers update **too late**, requests still hit the old owner and must be safely handled/redirected. If cleanup happens **too early**, rollback or recovery may lose needed data.

## 12. Splits and Merges Must Also Guard Concurrent Writes

Suppose:

~~~text
R = [0,100), owner=A
~~~

Split at 50:

~~~text
R1 = [0,50)
R2 = [50,100)
~~~

Mid-split, a client writes `key=50`. The system must deterministically assign `key=50` to **R2** under `[start, end)`, avoiding both regions claiming it or both dropping it.

For merges:

~~~text
R1=[0,50), R2=[50,100)
MERGE → R=[0,100)
~~~

If requests to R1 and R2 are in flight, the system must synchronize metadata/ownership so:

- No pending mutations are lost.
- No reads return from an invalid state.
- Two different owner versions never overwrite arbitrarily.
- Retries/redirects work per contract.

**Splits/merges are stateful management operations**, not just editing two metadata rows in a table.

## 13. When Should Rebalancing Run?

Automatic or manual rebalancing may be triggered by:

1. **Storage skew:** wide disparity in disk usage.
2. **Compute skew:** QPS/CPU/IOPS concentrated on few nodes.
3. **Node addition:** offloading data onto new nodes.
4. **Node removal:** evacuating regions owned by an outgoing node.
5. **Node/rack failure:** restoring replica redundancy.
6. **Replication factor/topology changes:** target replica sets shift.
7. **Oversized or overly fragmented regions:** splitting/merging to tune granularity.
8. **Failure-domain misplacement:** moving replicas to avoid correlated faults.

**Do not automatically move data just because one node hits 80% CPU.** High CPU may come from a heavy scan query, compaction, JVM GC, or a transient background job; moving the wrong region only worsens the load with migration overhead.

## 14. Balancing by Bytes Does Not Guarantee Balanced Load

Suppose:

~~~text
Node A: 1 TiB, 5,000 QPS
Node B: 1 TiB, 55,000 QPS
Node C: 1 TiB, 4,000 QPS
~~~

By disk, all three nodes look even. Yet B is a read/write hotspot.

If B holds a hot region with **many independent keys**, splitting and moving a suitable portion helps.

If B holds a **single hot key**, range splitting cannot split the actual traffic. Then you must change access patterns or the data model.

### Weighted Score for Rebalancing

A system may score region `r` using multiple signals:

\[
\operatorname{cost}(r)
=w_1\operatorname{bytes}(r)
+w_2\operatorname{QPS}(r)
+w_3\operatorname{CPU}(r)
\]

This is an **illustrative function**, not an official algorithm of Cassandra/MongoDB/HBase. Choosing weights also requires unit normalization; one heavy QPS does not equal one light QPS.

In practice, also weigh:

- Time-of-day variance.
- Read/write query mix.
- Cache locality.
- Region transfer cost.
- Quorum/failure domains.
- Preventing *thrashing*—moving back and forth repeatedly.

## 15. Hysteresis and Avoiding Continuous Rebalancing

If the system sees Node A at 51% and B at 49% and immediately moves data for a 50/50 split, a tiny workload shift reverses the move:

~~~text
A slightly higher → move R from A to B
B slightly higher → move R from B to A
A slightly higher → ...
~~~

That is *rebalance thrashing*.

A sensible policy uses:

- High start threshold and low stop threshold (**hysteresis**).
- Multi-window observation.
- Caps on concurrent migrations.
- Cooldowns on recently moved regions.
- Awareness of peak hours/maintenance windows.
- Skipping moves whose expected gain is smaller than streaming cost.

**Auto-balancing is a control loop with real cost**, not a command to enforce "exact equality at all times."

## 16. Capacity Planning for Moves and Splits

Suppose a 600 GiB region must move from A to B at an assumed lab effective transfer rate of **80 MiB/s**.

Estimated background copy time alone:

\[
t_{\text{copy}}
\approx\frac{600\times1024\ \text{MiB}}{80\ \text{MiB/s}}
=7680\ \text{s}
\]

Roughly **128 minutes**, excluding:

- Snapshot checks.
- Delta/catch-up for new writes.
- Congestion, compression, encryption.
- Compaction on source/target.
- Throttling to protect online latency.
- Network retry overhead.
- Final handoff/cleanup.

If **write rates are high** during copying and the target applies deltas slower than incoming writes, backlog may **never drain to zero**, stalling cutover.

### Temporary Storage Overhead

In many copy mechanisms:

~~~text
Old owner keeps data.
New owner also receives data.
~~~

Temporarily, both places hold copies. Thus the target needs real disk headroom; sizing purely for **post-rebalance** usage underestimates peak space.

## 17. Estimating Split and Merge Costs

Splits/merges do not carry identical costs across all storage engines.

### Shared-File / LSM-Metadata Systems

A split may primarily create new region metadata and **temporarily reference existing files**, separating physical data gradually during compaction.

### Systems Requiring Physical Data Copies

A split or move can generate substantial read/write I/O, network, and CPU load.

### Merges

Merging two small regions can:

- Reduce metadata records.
- Reduce scheduling and region-management overhead.
- Produce a larger region that may need co-locating first.
- Raise the cost of future moves because the unit is now bigger.

**Never assume split = immediate full data copy and merge = metadata-only edit.** Verify your system's exact storage architecture.

## 18. MongoDB: Shard Keys, Chunks, and the Balancer

In a MongoDB sharded cluster, collection data distributes across **shards** by **shard key**. Metadata defines shard-key ranges and their locations, commonly called **chunks**.

Diagram:

~~~text
                        mongos
                          |
                    Shard-key value
                          |
                     Chunk metadata
                   /       |       \
                  v        v        v
               Shard A  Shard B  Shard C
~~~

### Shard Key Ranges

Illustrative example:

~~~text
Chunk C1: customerId values [A, H) → Shard 1
Chunk C2: customerId values [H, R) → Shard 2
Chunk C3: customerId values [R, +∞) → Shard 3
~~~

With a **hashed shard key**, chunks span **hashed value space**, not necessarily human-readable alphabetical ranges of raw `customerId`.

### Balancer

MongoDB provides a balancer to align chunk/data distribution with target policies, respecting zone/distribution constraints and cluster state.

**Never apply one rigid rule like "auto-splits whenever a chunk exceeds X MiB" to every version.** Auto-splitting mechanics, migration conditions, chunk-size management, and balancing have changed across MongoDB releases. Consult the documentation for your exact version in production.

## 19. MongoDB: How Does Splitting Chunks Differ from Moving Chunks?

A conceptual example:

~~~text
Before:
  Chunk [0,100) on Shard A

SPLIT at 40:
  Chunk [0,40)   on Shard A
  Chunk [40,100) on Shard A

MOVE chunk [40,100):
  Chunk [0,40)   on Shard A
  Chunk [40,100) on Shard B
~~~

First, **splitting** alters metadata boundaries, while both chunks can remain on A. Next, **moving** actually relocates a chunk to B.

### Administrative Operation Illustration

Depending on version and cluster state, the MongoDB shell has offered helpers such as:

~~~javascript
// Reference syntax: requires a sharded collection,
// appropriate shard key and cluster.
sh.splitAt(
  "shop.orders",
  { customerId: "C500" }
);

sh.moveChunk(
  "shop.orders",
  { customerId: "C501" },
  "shardB"
);
~~~

**Do not run this example directly in production.** In practice, manual splits/migrations have limits, helpers vary or are restricted across MongoDB versions, and the automatic balancer is often the standard operational choice.

This snippet illustrates the difference between **changing chunk boundaries** and **changing which shard owns a chunk**.

## 20. MongoDB: Large Chunks or Jumbo Chunks

Suppose a huge chunk holds hard-to-split data:

~~~text
Chunk C: 500 GiB
  - Many documents
  - Yet sharing one huge/indivisible shard-key value
~~~

Without a **valid shard-key boundary to split**, splitting chunks cannot divide load. In certain cases/versions, MongoDB calls this a **jumbo chunk** or imposes migration restrictions on oversized ranges.

### The Root Cause May Be Shard-Key Cardinality

If all documents of a large tenant share one shard key:

~~~text
shardKey = tenantId
tenantId = "VIP"
~~~

they cannot spread across shards simply by adding shards. Evaluate:

- Does the shard key have enough cardinality?
- Is there an oversized indivisible unit?
- Do queries require co-location by tenant?
- Can the collection be resharded/keyed in your version?
- How are uniqueness/transaction constraints affected?

**The balancer cannot magically fix a poor shard-key choice.**

## 21. MongoDB: Chunk Migration Is an Online Protocol Operation

When a chunk moves from Shard A to Shard B, operators should understand conceptually:

~~~text
Source shard A
    |
    | chunk data and required updates
    v
Destination shard B
    |
    v
Placement metadata committed per protocol
    |
    v
Routers learn new owner
~~~

MongoDB coordinates metadata, data transfer, and routing/version handling internally across the cluster. **Never replace it with a script copying documents and poking `mongos` caches.**

### Why Migrations Fail or Stall

- Destination lacks disk/capacity.
- Source/target under heavy load.
- Slow network.
- Balancer windows/zone constraints.
- Indivisible chunk data.
- Competing metadata/DDL activity.
- Heavy concurrent write volume during transfer.

Monitor **migrations, shard sizes, chunk distribution, and query latency** during rebalancing, not just chunk counts.

## 22. MongoDB: Merging Chunks and Resharding Are Not Synonymous

**Merging chunks** (where supported by API/version conditions) combines **adjacent** chunk ranges under placement constraints into one larger metadata unit.

**Resharding** changes **how the entire collection distributes under a new shard key**; it is a far larger operation because every document's shard-key value determines its new mapping.

~~~text
Merge chunks:
  [A,H) + [H,R) → [A,R)
  shard key unchanged.

Reshard collection:
  old shard key: tenantId
  new shard key: (tenantId, orderBucket)
  many documents must be remapped and moved.
~~~

Query contracts, indexes, uniqueness, data locality, and migration duration must all be analyzed when resharding. **Never treat merging as a way to change the shard key.**

## 23. MongoDB: Zone Sharding Constrains Balancing

An organization may require a tenant's data or shard-key range to reside only on **shards in a specific zone** for locality or data residency.

~~~text
Zone VN:
  Shard A, Shard B

Zone EU:
  Shard C, Shard D
~~~

The balancer must obey zone constraints. If Zone VN overheats without extra capacity on VN shards, you cannot simply move a VN chunk to EU without violating policy.

### What to Verify

1. Shard-key ranges and zone assignments.
2. Which shards are permitted to hold zone data.
3. Remaining capacity inside the zone.
4. Impact on read locality.
5. Replica placement for each shard.

**Rebalancing is constrained optimization**, never blindly moving to whichever node has the fewest bytes cluster-wide.

## 24. Cassandra: Token Ranges and Vnodes Instead of Manual Chunk Splits

Apache Cassandra hashes the partition key to a **token**, then assigns token ranges to replica sets per partitioner, topology, and replication strategy.

~~~text
Partition key
   |
   v
Hash → Token
   |
   v
Token range / vnode ownership
   |
   v
Replicas per RF, rack, DC
~~~

One node can own **multiple token ranges** (*virtual nodes / vnodes*). Adding nodes or changing topology requires redistributing token ranges and replica sets.

### How This Differs from MongoDB Chunk Splits

Do not expect Cassandra to support an operation like:

~~~text
SPLIT HOT PARTITION KEY "VIP" INTO TWO HALF-ROWS
~~~

merely because it has vnodes. In Cassandra, a **specific partition key** hashes to one token, so that key's partition still belongs to one replica set determined by topology.

If partition `tenant=VIP` runs too hot, the fix is typically **redesigning the partition key/bucketing** or write model; adding vnodes only subdivides **ownership of multiple token ranges**, never splitting one partition key into multiple keys.

## 25. Cassandra: Adding Nodes Is a Streaming Rebalance

Suppose nodes A/B/C hold token ranges, and node D joins:

~~~text
Before:
  A: ranges A1, A2, A3
  B: ranges B1, B2, B3
  C: ranges C1, C2, C3

Add D:
  D is assigned ranges or replica responsibilities
  per the new token allocation/topology.
~~~

Joining requires **bootstrap/streaming** so D receives its assigned data. Other replicas may stream multiple ranges depending on RF, vnode layout, and version.

### Cassandra Operational Terms

| Concept | Role |
| --- | --- |
| **Bootstrap** | New node receives data/token responsibilities per procedure |
| **Decommission** | Planned node removal transferring data responsibilities |
| **Replace node** | Replacing a dead node via supported procedure |
| **Stream** | Transferring data/ranges between nodes |
| **Repair/anti-entropy** | Synchronizing replicas after divergence |
| **Cleanup** | Removing data no longer owned by a node after ownership shifts |
| **Snitch/DC/rack** | Topology info governing replica placement |

**Never edit token maps via ad-hoc scripts and assume data has moved.** A recalculated token ring does not mean streaming, repair, and replica redundancy are finished.

## 26. Cassandra: Why Does Raising Vnodes Not Necessarily Fix a Hot Node?

Suppose:

~~~text
Node A:
  RF=3 replica data
  16 vnodes
  Disk=85%, QPS=10,000

Node B:
  16 vnodes
  Disk=35%, QPS=3,000
~~~

This could stem from uneven token ownership, yet also from:

- Skewed partition sizes.
- Node A holding replicas of several hot partitions.
- Compaction backlog driving up CPU.
- Weaker hardware on one node.
- Skewed client routing and cache locality.

Increasing vnodes equally on every node **does not guarantee** Node A's load drops. Inspect the actual token/replica map, per-partition workload, and target node capacities.

### One Ultra-Hot Key

If 90% of writes target `(tenantId="VIP", bucket="current")`, that partition key still hashes to one token. Changing vnode ownership only **moves the hotspot to another replica set**, without splitting operations on that key.

## 27. Cassandra: Changing the Partition Key Impacts Data Layout

Suppose events are stored as:

~~~sql
CREATE TABLE events_by_tenant (
    tenant_id text,
    event_time timestamp,
    event_id text,
    payload text,
    PRIMARY KEY ((tenant_id), event_time, event_id)
);
~~~

A large tenant creates an overly hot partition. You can design a new table:

~~~sql
CREATE TABLE events_by_tenant_bucket (
    tenant_id text,
    bucket int,
    event_time timestamp,
    event_id text,
    payload text,
    PRIMARY KEY ((tenant_id, bucket), event_time, event_id)
);
~~~

Pick `bucket` via a deterministic workload-appropriate function, such as from event ID. Then one tenant spans multiple partition keys and can distribute across multiple token ranges.

In return:

- Querying all events of a tenant requires fanning out across buckets.
- Global ordering becomes harder.
- Migrating old table to new requires backfill and handling concurrent writes.
- Bucket counts and scaling policies require versioning.

**This is a business-driven data redesign, not a command to split a token range.**

## 28. Cassandra: Changing RF Is Not Ordinary Rebalancing

Example:

~~~sql
ALTER KEYSPACE ecommerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3,
    'dc_hn': 3
};
~~~

After altering replication metadata, new replicas may **lack historical data**. Running version-appropriate data repair/streaming is required to satisfy the new RF.

Distinguish:

- **Adding nodes:** adds capacity and shifts replica/ownership sets.
- **Changing RF:** changes copies per partition without adding cluster capacity.
- **Changing vnode/token counts:** changes ownership granularity/ranges without raising RF.
- **Repair:** brings replicas into consistency.

In an already hot cluster, stacking multiple topology changes together can push streaming/compaction past surviving nodes' capacity. Sequence changes carefully.

## 29. Redis Cluster: Hash Slots Are the Unit of Movement

Redis Cluster does not use Cassandra's vnode token ring. It divides the keyspace into **16,384 hash slots** (0..16383).

\[
\operatorname{slot}(k)=\operatorname{CRC16}(k)\bmod 16384
\]

(With hash-tag syntax in keys such as `user:{42}:cart`.)

~~~text
Key → hash slot → primary node holding slot

Node A: slots 0..4999
Node B: slots 5000..10999
Node C: slots 11000..16383
~~~

### Resharding Means Transferring Slot Ownership

Adding Node D:

~~~text
Before:
  A: slots 0..4999

After reshard:
  A: slots 0..3499
  D: slots 3500..4999
~~~

This is illustrative; in practice chosen slots may be scattered rather than one contiguous range.

When a slot moves, **the keys in that slot** must also migrate via the resharding mechanism. Never update slot→node mappings while leaving keys behind.

## 30. Redis Cluster: `MIGRATING`, `IMPORTING`, `MOVED`, and `ASK`

Redis Cluster uses **slot migration** states so clients keep serving requests during resharding:

~~~text
Slot s:
  Source A: MIGRATING
  Target D: IMPORTING
~~~

Clients holding stale metadata or hitting the wrong node receive redirects per Redis Cluster rules.

### `MOVED`

`MOVED` informs clients the slot permanently belongs to another node; compliant Redis Cluster clients **update their `slot → node` mapping**.

### `ASK`

`ASK` is a **temporary** redirect during slot migration. Clients follow the redirect with the protocol's required handshake/command mode (`ASKING`); never treat `ASK` as a permanent ownership update.

### Beware Multi-Key Operations

Multi-key commands in Redis Cluster generally require keys to share **the same hash slot**. If keys span slots, never assume a multi-key command behaves like a distributed transaction.

Example:

~~~text
user:{42}:cart
user:{42}:favorites
~~~

share hash tag `42` and land in the same slot per Redis rules. Conversely, an overly broad tag creates a **hot slot** that is hard to subdivide without redesigning keys.

## 31. Redis: Moving a Slot Does Not Split a Hot Key

Suppose:

~~~text
key = global:likes
slot = 8172
QPS = 100,000/s
~~~

Moving slot 8172 from A to B:

~~~text
Node A load drops.
Node B inherits the hotspot.
~~~

The load on **one single key** is not split. Redis Cluster cannot arbitrarily "split one hash slot into two new slots" by adding nodes; the slot space size is fixed.

To split workload, consider:

~~~text
likes:shard:00
likes:shard:01
...
likes:shard:15
~~~

and aggregate on read, while managing:

- Logical shard count.
- Duplicate requests/idempotency.
- Total read consistency.
- Cost of reading multiple keys.
- Policy for scaling/changing shard counts.

This is a data-model change, not mere slot rebalancing.

## 32. Redis: Controlled Resharding Operations

A common tool is `redis-cli --cluster reshard` with appropriate arguments/topology. In production, moving slots triggers:

- Migrating keys per slot.
- Temporary redirects during transfer.
- Ownership mapping updates.
- Latency and network load shifts.

Never write a production script doing:

~~~text
for each key:
  DUMP on source
  RESTORE on target
  DEL on source
~~~

and declare the slot safely moved. Use Redis Cluster's supported resharding mechanics and handle concurrent writes, TTLs, authentication, conflicts, and redirects.

**Never manually edit slot metadata across nodes without understanding the protocol.**

## 33. Apache HBase: Regions Are the Unit of Splitting and Moving

Apache HBase organizes tables by **row-key ranges** into **regions**. Each region is served by a **RegionServer** per HBase mechanics.

~~~text
HBase table: users

Region R1: rows [A, H) → RegionServer 1
Region R2: rows [H, R) → RegionServer 2
Region R3: rows [R, +∞) → RegionServer 3
~~~

This is a system where **split, merge, and move region** are direct operational concepts.

### Region Split

If R2 grows too large:

~~~text
R2: [H,R)
     |
   split at M
     v
R2a: [H,M)
R2b: [M,R)
~~~

The two daughter regions can be distributed by the server/balancer per HBase rules. **Splitting does not necessarily copy all StoreFiles immediately**; HBase/HDFS mechanics, references, and compaction make physical work differ from self-contained storage services.

### Region Move

A region can be **reassigned** to another RegionServer to balance load. HBase manages region serving ownership; never copy HFiles manually and flip DNS as a "move."

## 34. HBase: Merging Regions and Metadata Overhead

If a table accumulates too many tiny regions:

~~~text
R1 [A,C)
R2 [C,E)
R3 [E,G)
R4 [G,I)
...
~~~

every region carries management, scheduling, and metadata overhead; excessive regions pressure RegionServer memory/resources.

A valid merge:

~~~text
R1 [A,C)
R2 [C,E)
     |
    merge
     v
R [A,E)
~~~

Merge eligibility, adjacency, region states, and tooling/permissions depend on version. HBase exposes admin APIs for split/merge/move, yet **never treat the pseudocode below as production commands**:

~~~text
splitRegion(region, splitKey)
mergeRegions(regionA, regionB)
moveRegion(region, targetServer)
~~~

### Bad Merges Can Worsen Hotspots

If R1 and R2 both carry high load, merging them into one region **concentrates all serving onto one RegionServer**, degrading performance. Merging is meant to trim overhead from small/idle regions, not pack everything together to minimize metadata.

## 35. HBase: Row-Key Design Can Cause Edge Hotspots

A table using ascending timestamps as row keys:

~~~text
2026-11-14T00:00:01
2026-11-14T00:00:02
2026-11-14T00:00:03
...
~~~

New writes continually hit **the tail of the keyspace**, overheating one region while older regions sit idle.

Splitting that region pushes older history to other regions, yet **new writes still concentrate in whichever region owns the newest timestamps**.

Design options include:

- Sufficiently diverse salt/prefixes.
- Bucketing by tenant/device/time.
- Reordering row keys to disperse writes.
- Separate read models for time-ordered queries.

Key changes must weigh range scans, sort order, TTLs, and multi-prefix read cost. **Never apply random salting if it breaks your primary access pattern.**

## 36. DynamoDB: Partition Splitting and Adaptive Capacity Are Managed Behavior

In Amazon DynamoDB, users design the **partition key** and access tables/indexes through service APIs. **Physical partition** splitting, capacity allocation, and placement are largely managed by the service.

### Terms to Distinguish

- **Logical partition key:** the partition key value of an item.
- **Physical partition:** the infrastructure unit the service uses to store/serve a slice of data.
- **Adaptive capacity:** service mechanism reallocating throughput capacity to better match uneven workloads within supported bounds.
- **Split for heat:** internal/documented service behavior under specific conditions splitting physical storage to distribute load—**not a public `SPLIT PARTITION` command users invoke manually**.

### Hot Partition Key

Suppose:

~~~text
PK = "EVENT#GLOBAL"
All writes today share the same partition key.
~~~

Increasing provisioned capacity or switching to on-demand does not grant **a single partition key value** infinite throughput. Limits depend on item sizes, access patterns, sort-key distribution, indexes, and capacity mode; never assume the service automatically splits a single-item hotspot.

### Designing to Distribute Writes

Example:

~~~text
PK = "EVENT#GLOBAL#BUCKET#00"
PK = "EVENT#GLOBAL#BUCKET#01"
...
PK = "EVENT#GLOBAL#BUCKET#15"
~~~

Writers spread across distinct logical partition keys. However, aggregate queries must read/merge multiple buckets, and idempotency remains your responsibility.

**With managed NoSQL, prioritize key design and service-published metrics**, rather than assuming direct control over physical splits/moves like HBase or Cassandra.

## 37. Elasticsearch/OpenSearch: Relocation Differs from Index Split/Shrink

Distributed search engines like Elasticsearch define:

- **Primary shard:** logical unit of an index.
- **Replica shard:** copy serving redundancy/reads per system rules.
- **Shard allocation/rebalancing:** placing or moving shard copies across nodes.
- **Index split/shrink:** operations creating a new index with a changed primary shard count under strict constraints.

Example:

~~~text
Index logs:
  Shard 0 → Node A
  Shard 1 → Node A
  Shard 2 → Node B
  Shard 3 → Node C
~~~

If A overloads, the allocator can move a shard copy to another node per allocation rules.

### Relocation

~~~text
Shard 1: Node A → Node D
~~~

Generally **does not change primary shard count**; it only changes which node stores/serves a shard copy.

### Index Split/Shrink

Increasing/decreasing an index's **primary shard count** imposes strict preconditions on index state, compatible shard factors, read/write state, and storage/version. Never describe this as "splitting one hot shard in place and calling it done."

Workflows often require creating a target index and switching aliases/cutting over via supported APIs; you cannot arbitrarily merge any two shards while ignoring constraints.

**Boundary:** Elasticsearch is a document search/analytics engine, not a generic stand-in for every transaction-oriented NoSQL store. This example clarifies **shard relocation** vs. **changing an index's primary-shard structure**.

## 38. Comparing Systems by Unit of Movement

| System | Primary unit of distribution | What does split/merge mean? | Typical move/rebalance |
| --- | --- | --- | --- |
| **Cassandra** | Token ranges, vnodes, and replica assignments | Changes token-range granularity via topology; does not split a partition key | Bootstrap/decommission/replace, streaming, repair |
| **MongoDB sharded cluster** | Shard-key ranges/chunks on shards | Adjusts chunk boundaries per version/mechanics | Balancer/chunk migration; resharding when changing shard keys |
| **Redis Cluster** | 16,384 hash slots | Cannot arbitrarily split slot count; can move slots | Reshard/slot migration, `MOVED`/`ASK` |
| **HBase** | Ordered row-key regions | Region splits and region merges | Region assignment/move/balancer |
| **DynamoDB** | Logical keys; service-managed physical partitions | Service-managed auto-split/adaptive capacity | Service-managed placement; users redesign keys/models |
| **Elasticsearch** | Index primary/replica shards | Constrained index split/shrink | Shard allocation/relocation |

**This table provides orientation**, not a substitute for release-specific documentation. Many systems offer multiple deployment modes, managed variants, or storage engines that alter details.

## 39. Smaller Units Are Not Always Better

An overly aggressive split strategy can produce:

~~~text
10 regions → 100,000 regions
~~~

This does not automatically boost performance because it inflates:

- Metadata.
- Scheduling.
- Background maintenance.
- Open file handles/memory.
- Repair/compaction bookkeeping.
- Requests to coordinators/metadata services.

Conversely, too few regions leave each unit huge, hard to balance, and carrying a large blast radius when moved.

### Sensible Sizing Goal

Pick management-unit granularity suited to:

- Data size and growth rate.
- QPS/IOPS per region.
- Metadata and memory cost.
- Network bandwidth during relocation.
- Recovery Time Objective.
- DBMS limits/recommendations.

**Granularity is a balance between flexibility and overhead.**

## 40. When Splitting Improves Reads Yet Fails to Improve Writes

Suppose region `R` holds 10 million products, where:

- 90% of reads spread evenly across products.
- 99% of writes update only `productId=FLASH`.

Split R into two regions and move one:

~~~text
Reads: can split across two nodes.
Writes: hot product FLASH remains inside one region.
~~~

Outcome: read latency may improve while hot-key write throughput stays flat.

**Measure read hotspots and write hotspots separately.** Looking only at total QPS can steer rebalancing toward the wrong target.

## 41. Competing Changes During Migration

Consider:

~~~text
T0: source A snapshot balance=100
T1: source A receives +10 → 110
T2: target B copied snapshot 100
T3: client retries +10 after timeout
T4: cutover A→B
~~~

Without delta/catch-up and idempotency, the target may:

- Miss the +10 at T1.
- Double-apply +10 from the retry at T3.
- Apply an older mutation after a newer one.

### Mechanisms to Distinguish

| Mechanism | Problem solved |
| --- | --- |
| Snapshot/copy | Transfers state as of a point in time |
| Change log/CDC/catch-up | Transfers post-snapshot mutations |
| Ownership epoch/fencing | Only the valid owner accepts writes |
| Conditional update/CAS | Detects stale state on write |
| Idempotency key | Retrying an intent never repeats its effect |
| Transaction/atomic handoff | Protects commit boundaries per protocol |
| Reconciliation | Detects post-migration divergence |

**Moving data cleanly does not automatically make every API exactly-once.** Post-timeout retries and event reprocessing still require business-level handling.

## 42. Consistency Models During Rebalancing

A DBMS may promise different read levels:

- Linearizable reads/writes within supported scopes.
- Quorum-based operations with specific guarantees.
- Session read-your-writes.
- Eventual reads from replicas/indexes/caches.

Rebalancing must preserve the **promised consistency contract**, not merely avoid losing files.

Example:

~~~text
Client A: write(x=1) → ACK
Migration cutover
Client B: read(x)    → 0
~~~

If B reads after A's ACK with no intervening writes and the read path promises linearizability, this history is broken. If B reads from an eventual read model, stale values may remain within contract. **Never judge correctness from a single GET without knowing the read path and consistency level.**

### Preserve Session Tokens Across Reroutes

If a client already observed version 20, switches nodes during migration, and then sees version 18, **monotonic reads** are violated if promised to the session. Routers/drivers may need version watermarks per protocol.

## 43. Replication Must Not Break During Movement

Suppose RF=3 places three replicas across three racks. A migration moves a replica from rack C to rack D:

~~~text
Before:
  A/rack-a
  B/rack-b
  C/rack-c

After:
  A/rack-a
  B/rack-b
  D/rack-d
~~~

During transfer, never remove C prematurely before D has full data. Verify:

- Active replicas actually holding current data.
- Quorum/commit requirements.
- Topology/rack constraints.
- Rebuild/repair status.
- Freshness of D.

A system may **temporarily retain more physical copies than target RF during migration** under safe protocols. Yet never assume every engine does this automatically; use supported procedures.

## 44. Capacity and Cross-Region Network Cost

Moving a range between two nodes in the same rack costs far less than moving across datacenters over WAN.

~~~text
Intra-node storage:    local I/O
Intra-rack transfer:   local network
Cross-AZ transfer:     may incur cost/different bandwidth
Cross-region transfer: WAN latency, egress, data residency
~~~

When balancing, account for:

1. Total bytes to transfer.
2. Available bandwidth after subtracting foreground traffic.
3. Source read I/O and target write I/O.
4. Compaction or file merges.
5. Encryption/compression CPU.
6. Cloud transfer charges.
7. RTO if another node fails mid-move.

**Low disk usage on a target is not enough.** The target must sit in a valid failure domain and have sufficient CPU/network to serve post-move load.

## 45. Do Not Merge During Rapid Growth

Suppose two regions:

~~~text
R1 size=100 GiB, growing 20 GiB/day
R2 size=100 GiB, growing 20 GiB/day
~~~

If merged:

~~~text
R = 200 GiB, growing 40 GiB/day
~~~

Before long, it will need splitting again. Merging just to shrink region count **for a single day** creates an expensive split–merge cycle.

Before merging, check:

- Data growth forecast.
- Read/write growth.
- Hot-key dispersion.
- Cost of splitting again.
- How long regions have actually been small/idle.
- Expected stability duration.

**Merging suits stably small regions, not regions that were just split.**

## 46. Testing Before Enabling Automatic Rebalancing

A test plan should include:

~~~text
1. Adding an empty node.
2. One node nearly full on disk.
3. A hot range with many independent keys.
4. An indivisible hot key.
5. Source crash mid-copy.
6. Target crash before cutover.
7. Target crash after cutover.
8. Flaky network and request timeouts.
9. Continuous writes during snapshot/catch-up.
10. Clients holding stale routing metadata.
11. Replica offline then recovering.
12. Rack/AZ failure mid-migration.
~~~

### What to Verify

- Zero missing/duplicated business effects.
- Full, non-overlapping range coverage.
- Reads/writes still honor committed consistency.
- No two authoritative owners accept concurrent writes against protocol.
- Backfills/streaming complete cleanly.
- Throttling protects foreground latency.
- Safe resume or rollback works.
- Quorum/replica placement stays intact.

**A clean migration with zero traffic proves nothing about handling concurrent writes.**

## 47. Observability: Measuring Before, During, and After Migration

| Phase | Metrics to record |
| --- | --- |
| **Before** | Bytes/node, hot ranges, QPS, p95/p99, cache locality |
| **Prepare** | Target disk/network capacity, topology/failure domains |
| **Copy** | Bytes copied, transfer rate, source/target I/O |
| **Catch-up** | Mutation backlog, lag, retries, write rate |
| **Cutover** | Ownership generation, redirects, request failures |
| **After** | New QPS/node, latency, data placement, reconciliation |
| **Recovery** | Resume attempts, stale source/target, unfinished cleanup |

Sample tracking table:

~~~text
rangeId | source | target | bytes | phase     | progress | lag
------- | ------ | ------ | ----- | --------- | -------- | ---
R-42    | A      | D      | 120GB | COPYING   | 74%      | 8s
R-43    | B      | E      |  20GB | CATCH_UP  | 99%      | 1s
R-44    | C      | F      |  50GB | CUTOVER   | 100%     | 0s
~~~

This is an **illustrative operations log**, not standard output from any specific DBMS.

### Do Not Measure Bytes Alone

Two nodes with identical byte counts after rebalancing where one node's p99 triples indicate **a rebalance that missed performance goals**. Compare before/after load, latency, skew, and fault resilience together.

## 48. A Java Model for Understanding Split, Move, and Merge

The example below simulates metadata for key intervals **`[start, end)`** over integers 0 to 99. It performs no file copies or networking, purely illustrating **how split/merge/move alter boundaries and owners**.

Create `RangeRebalanceDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class RangeRebalanceDemo {

    static final class Range {
        final int start;
        final int end;          // exclusive
        final String owner;

        Range(int start, int end, String owner) {
            if (start >= end) {
                throw new IllegalArgumentException("Empty range");
            }
            this.start = start;
            this.end = end;
            this.owner = owner;
        }

        boolean contains(int key) {
            return start <= key && key < end;
        }

        @Override
        public String toString() {
            return "[" + start + "," + end + ")@" + owner;
        }
    }

    static List<Range> split(
            List<Range> ranges, int index, int splitPoint) {
        Range old = ranges.get(index);
        if (!(old.start < splitPoint && splitPoint < old.end)) {
            throw new IllegalArgumentException("Split outside range");
        }

        List<Range> next = new ArrayList<>(ranges);
        next.remove(index);
        next.add(new Range(old.start, splitPoint, old.owner));
        next.add(new Range(splitPoint, old.end, old.owner));
        sort(next);
        return next;
    }

    static List<Range> move(
            List<Range> ranges, int index, String newOwner) {
        Range old = ranges.get(index);
        List<Range> next = new ArrayList<>(ranges);
        next.set(index,
                new Range(old.start, old.end, newOwner));
        return next;
    }

    static List<Range> merge(
            List<Range> ranges, int leftIndex) {
        Range left = ranges.get(leftIndex);
        Range right = ranges.get(leftIndex + 1);

        if (left.end != right.start) {
            throw new IllegalArgumentException("Not adjacent");
        }
        if (!left.owner.equals(right.owner)) {
            throw new IllegalArgumentException(
                    "Move to same owner before this toy merge");
        }

        List<Range> next = new ArrayList<>(ranges);
        next.remove(leftIndex + 1);
        next.set(leftIndex,
                new Range(left.start, right.end, left.owner));
        return next;
    }

    static void sort(List<Range> ranges) {
        ranges.sort(Comparator.comparingInt(r -> r.start));
    }

    static void verifyCoverage(
            List<Range> ranges, int min, int maxExclusive) {
        sort(ranges);
        int cursor = min;
        for (Range range : ranges) {
            if (range.start != cursor) {
                throw new IllegalStateException(
                        "Gap or overlap at " + cursor);
            }
            cursor = range.end;
        }
        if (cursor != maxExclusive) {
            throw new IllegalStateException(
                    "Coverage ends at " + cursor);
        }
    }

    static void print(String phase, List<Range> ranges) {
        System.out.println(phase + ":");
        for (Range range : ranges) {
            System.out.println("  " + range);
        }
    }

    public static void main(String[] args) {
        List<Range> ranges = new ArrayList<>();
        ranges.add(new Range(0, 100, "Node-A"));
        verifyCoverage(ranges, 0, 100);
        print("Initial", ranges);

        ranges = split(ranges, 0, 40);
        verifyCoverage(ranges, 0, 100);
        print("After split", ranges);

        // [40,100) is the second range after sorting.
        ranges = move(ranges, 1, "Node-B");
        verifyCoverage(ranges, 0, 100);
        print("After move", ranges);

        // Move back to A to simulate merging with the same owner.
        ranges = move(ranges, 1, "Node-A");
        ranges = merge(ranges, 0);
        verifyCoverage(ranges, 0, 100);
        print("After merge", ranges);
    }
}
~~~

Run:

~~~bash
javac RangeRebalanceDemo.java
java RangeRebalanceDemo
~~~

Expected output:

~~~text
Initial:
  [0,100)@Node-A
After split:
  [0,40)@Node-A
  [40,100)@Node-A
After move:
  [0,40)@Node-A
  [40,100)@Node-B
After merge:
  [0,100)@Node-A
~~~

### What the Program Demonstrates

- Split increases the number of ranges yet initially **does not change owner**.
- Move updates owner in metadata yet **does not copy data bytes**.
- Merge in the simple model requires two adjacent ranges with the same owner.
- Coverage verification detects gaps/overlaps between ranges.

### What the Program Does Not Simulate

- Concurrent writes and versioned ownership.
- Snapshot/catch-up.
- Replication/quorums/transactions.
- Node crashes or network partitions.
- Disk bytes, compaction, and routing caches.

**Never use this program as a production migration algorithm.** It is a learning tool distinguishing **metadata transformations** from **physical data movement**.

## 49. Java Extension: Selecting Regions to Move by Load

Given three nodes:

~~~text
Node A:
  R1 100 GiB,  2,000 QPS
  R2 200 GiB, 40,000 QPS
  R3 150 GiB,  1,000 QPS

Node B:
  R4 200 GiB,  5,000 QPS

Node C:
  R5 150 GiB,  4,000 QPS
~~~

If the goal is cutting **bytes skew**, moving R2 to another node looks sensible by size. If the goal is cutting **hot QPS**, R2 again stands out. Yet if R2 holds **one single hot key** driving 39,000 of those 40,000 QPS, moving R2 only **relocates the hotspot** from A to the new node.

### Self-Implementation Exercise

1. Add `sizeGiB` and `qps` fields to the range model.
2. Sum total bytes and QPS per owner.
3. Choose the region whose move minimizes the gap between highest and lowest loaded nodes.
4. Require the target to have sufficient disk headroom.
5. Disallow moves placing the target in an invalid failure domain relative to other replicas.
6. Add a cooldown preventing a recently moved region from moving again right away.

This is a **multi-constraint optimization problem**; no single criterion fits every workload.

## 50. Analysis Exercises

### Exercise 1 — Distinguish the Four Operations

Given cluster:

~~~text
Node A: R1, R2, R3
Node B: R4
Node C: R5
~~~

To move R3 from A to C, is that a split, merge, or move? If R2 is too large and must be broken into two independent parts, which operation comes before moving?

**Hint:** moving R3 is a move; breaking up R2 is a split before a possible move.

### Exercise 2 — Splitting Does Not Switch Machines

`R=[0,100)` sits on A and splits at 40. Write the mapping right after splitting before any migration. Someone claims "`[40,100)` must now be on B"—where are they wrong?

**Hint:** both new regions can still reside on A.

### Exercise 3 — Merging With a Gap

Given `R1=[0,40)` and `R2=[60,100)`. Can you merge them into `[0,100)` without assigning ownership for `[40,60)`?

**Hint:** no; contiguous merging must account for gaps and metadata preconditions.

### Exercise 4 — Choosing Split Points

In range `[0,100)`, 90% of bytes lie in `[80,100)`. Why does splitting at 50 fail to balance disk? Propose a data-driven split-point method.

**Hint:** byte median or key histograms often work better than the value midpoint.

### Exercise 5 — Hot Key

One key receives 100,000 updates/s. When splitting the range around it into two intervals, does QPS automatically split 50/50?

**Hint:** no; the hot key still sits in one interval, requiring logical sharding or workflow changes.

### Exercise 6 — Snapshot Missing Deltas

Source A snapshots region R at `version=10`. Writes `version=11, 12` occur afterward; target B only received snapshot 10 yet ownership cuts over to B. What risk arises?

**Hint:** target lacks writes made during the copy; catch-up/fencing is needed.

### Exercise 7 — Two Owners Writing Concurrently

Source A and target B both believe they own R after a network partition. Explain the risk and the role of epochs/fencing tokens.

**Hint:** only one write authority may remain valid post-cutover under a guarding protocol.

### Exercise 8 — Bandwidth Calculation

A 600 GiB region transfers over an effective 80 MiB/s network. Compute ideal copy time and name five reasons actual duration takes longer.

**Hint:** 7,680 seconds (~128 minutes); division ignores deltas, compaction, network contention, throttling, and retries.

### Exercise 9 — MongoDB Split vs. Move

Chunk `[A,Z)` of a collection on Shard 1 splits at `M`. Immediately after splitting without migration, where do both chunks live? If the balancer moves `[M,Z)` to Shard 2, what changes?

**Hint:** splitting changes only chunk boundaries; migration changes shard ownership.

### Exercise 10 — Shard-Key Cardinality

A MongoDB collection uses shard key `tenantId`, and one tenant holds most data. Why can the balancer fail to resolve the hotspot even after adding shards?

**Hint:** lacks granular shard-key boundaries; evaluate schema/reshard key.

### Exercise 11 — MongoDB Merge vs. Reshard

Distinguish:

1. Merging two adjacent chunks on the same shard.
2. Changing the shard key from `tenantId` to `(tenantId, bucket)`.

**Hint:** the second alters collection-wide distribution, not just chunk metadata.

### Exercise 12 — Cassandra Vnodes and Hot Partitions

Node A owns many vnodes; one partition key `VIP` receives 50,000 writes/s. Do adding nodes and raising vnodes automatically split partition `VIP` into multiple partition keys?

**Hint:** no; requires bucketing/key design and managing fan-out consequences.

### Exercise 13 — Cassandra Bootstrap

A new node shows UP in the dashboard yet has not finished streaming. Can you declare "rebalance complete and data intact"? Why?

**Hint:** inspect token ownership, replica data, streaming/repairs, and consistency.

### Exercise 14 — RF and Move

RF=3 places replicas in `rack-a`, `rack-b`, `rack-c`. You want to replace the `rack-c` replica with `rack-d`. When can the old copy on `rack-c` be safely cleaned up?

**Hint:** only after the new copy satisfies data/protocol checks and topology is valid.

### Exercise 15 — Redis Cluster

In Redis Cluster, a slot is migrating from A to B. Explain why `ASK` is not synonymous with `MOVED` and what clients must do with routing metadata.

**Hint:** temporary redirect during `IMPORTING`/`MIGRATING` vs. permanently changed ownership mapping.

### Exercise 16 — Redis Hash Tags

Keys `user:{42}:cart` and `user:{42}:favorites` map to the same slot. What is the benefit? If all users share `{all}`, what is the risk?

**Hint:** multi-key co-location, yet overly broad tags create hot slots.

### Exercise 17 — HBase

Region `[A,Z)` splits into `[A,M)` and `[M,Z)`. Post-split, why might you still need a region move to spread load? When merging two regions, what must you check?

**Hint:** splitting creates two units; moving puts them on separate RegionServers; merging cuts overhead yet can pack hotspots together.

### Exercise 18 — HBase Time Series

Row keys are ascending timestamps, so all inserts hit the last region. Does repeatedly splitting that region guarantee eliminating the hotspot?

**Hint:** right-edge hotspot; design appropriate prefixes/salts/buckets.

### Exercise 19 — DynamoDB

A single item is updated continuously. Why should you never assume "adaptive capacity will automatically split that item into two independent records"?

**Hint:** physical partitioning differs from altering a single item's identity/transaction semantics.

### Exercise 20 — Elasticsearch

How does shard relocation differ from index split/shrink? If you only want to relieve overloaded Node A without changing primary shard count, which operation is more relevant to evaluate?

**Hint:** relocation/reallocation, not necessarily index splitting.

### Exercise 21 — Thrashing

A balancer moves R between A and B every hour as node CPUs alternate 51/49%. Propose three rules to prevent rebalance thrashing.

**Hint:** hysteresis, cooldowns, minimum gain thresholds, and multi-window evaluation.

### Exercise 22 — Metrics

After rebalancing, all three nodes hold 1 TiB, yet Node B has 2-second p99 while A/C sit at 100 ms. Can you declare rebalancing successful?

**Hint:** storage balance does not mean compute/read balance.

### Exercise 23 — Target Loss Test

The target node crashes after copying the snapshot yet before cutover. Describe a conceptually safe recovery mechanism.

**Hint:** source remains authoritative or protocol guarantees rollback/retry; never purge source early.

### Exercise 24 — Source Loss Test

The source crashes immediately after ownership cuts over to the target. What must be verified so reads/writes continue correctly?

**Hint:** target caught up, metadata committed, new routes active, and sufficient replicas/quorum.

### Exercise 25 — Stale Routing

A driver caches topology and keeps sending requests to Node A after region R moved to B. What must a safe design handle?

**Hint:** redirects, metadata refresh, fencing/epochs; never falsely return `NOT_FOUND`.

### Exercise 26 — Cross-Region Move

A 500 GiB chunk moves to another datacenter. Beyond bandwidth and latency, list risks around failure domains, data residency, RPO/RTO, and access control.

**Hint:** never pick a target node solely for free disk space.

### Exercise 27 — Query-Driven Data Modeling

A rental platform stores millions of listings, queried by `listingId` and filtered by `city`. One city has 100x more traffic than others. Propose how to separate reads/operations, avoid turning `city` into a hot partition, and explain the role of physical rebalancing.

**Hint:** primary lookup by listing ID alongside a city read model/search index; fan-out/partitioning aligned with access patterns.

### Exercise 28 — Designing a Complete Migration

A 1 TiB region R lives on Node A; Node B has ample disk yet sits in the same AZ as another replica. Write a plan covering:

1. Evaluating split vs. move-only.
2. Picking a valid target by rack/AZ.
3. Calculating headroom and streaming duration.
4. Defining snapshot/catch-up/cutover.
5. Handling retries and stale request routing.
6. Monitoring consistency/latency.
7. Cleanup and rollback drills.

**Hint:** "Node B has free disk" is not a sufficient condition to select it as a replica target.

## 51. Decision Tree for Split, Merge, Move, or Key Redesign

~~~text
Is the cluster unbalanced?
        |
        +-- No: do not alter topology without a reason.
        |
        +-- Yes
             |
             v
       Where is the hotspot?
             |
       +-----+------------------+
       |                        |
       v                        v
  Many regions on          One single key/partition
  one node                 is ultra-hot
       |                        |
       v                        v
  Move/rebalance         Change partition key,
  eligible regions       buckets, sharded state,
       |                 cache, or coordinator
       v
  Is any region oversized?
       |
   +---+---+
   |       |
  Yes      No
   |       |
   v       v
 Split if    Move directly
 DBMS allows if helpful
 and key
 boundary exists
       |
       v
  Too many tiny regions?
       |
   +---+---+
   |       |
  Yes      No
   |       |
   v       v
 Conditional  Keep current
 merge        granularity
~~~

This diagram is a **questioning framework**, not an automated algorithm. After picking a direction, verify DBMS capabilities, replica/failure domains, consistency, migration cost, and monitoring.

## 52. Region Change Document Template

~~~yaml
changeId: "MOVE-RANGE-042"
system: "Specific DBMS and version"
dataset: "orders"
reason: "Storage and QPS imbalance"
logicalUnit:
  type: "chunk / token range / slot / region / shard"
  id: "R-042"
  start: "inclusive lower bound"
  end: "exclusive upper bound"
  currentOwner: "node-A"
  targetOwner: "node-D"
  sizeBytes: "TBD"
  readQps: "TBD"
  writeQps: "TBD"
prerequisites:
  - "Target has sufficient disk/network/CPU"
  - "Replica/failure-domain policy is satisfied"
  - "Metadata is healthy"
  - "Backups and restore procedures are available"
  - "No conflicting schema/topology change"
execution:
  - "Use supported migration protocol"
  - "Track source snapshot and catch-up progress"
  - "Commit ownership cutover safely"
  - "Refresh routing/redirect old clients"
verification:
  - "No missing or duplicate business effects"
  - "Range coverage and ownership are correct"
  - "Quorum/replica placement remains valid"
  - "Read/write consistency guarantees hold"
  - "Latency and balance improve as expected"
rollback:
  beforeCutover: "Abort via supported procedure"
  afterCutover: "Version-specific recovery procedure"
monitoring:
  - "Bytes copied, lag, errors"
  - "Read/write p95 and p99"
  - "Retries and reroutes"
  - "Disk and compaction pressure"
  - "Data reconciliation"
cleanup:
  - "Remove obsolete copies only when safe"
  - "Update operational topology documentation"
~~~

This is a **design document template**, not an executable config. Fill in every `TBD` field before using in a real change request.

## 53. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Rebalance means split." | Rebalance is the goal; a move alone may suffice | Separate goal from operation |
| "Splitting automatically moves half to another node." | Both halves may keep the same owner | Split first, then move if needed |
| "Merging reduces total data bytes." | Merging mainly reduces region/metadata count | Logical data still remains |
| "Updating the owner map finishes the data move." | Bytes and deltas may not be on the target yet | Stream/catch-up/cutover |
| "Range splitting fixes every hot key." | One key still sits inside one range | Redesign partition keys/models |
| "Byte-balanced regions mean load-balanced regions." | QPS and CPU do not scale linearly with bytes | Track multiple metrics |
| "Splitting at the midpoint always balances." | Data can skew heavily toward one end | Split by histogram/size/heat |
| "Adding nodes immediately relieves hotspots." | Topology changes take time and some keys are indivisible | Analyze the hotspot unit |
| "Application dual-write A/B is safe enough." | One side can fail or arrive out of order | Use supported protocols/fencing |
| "Delete source right after cutover." | Target may still lack full data/replicas/quorum | Verify before cleanup |
| "More parallel migrations are always faster." | Easily saturates network, compaction, and source I/O | Bound concurrency |
| "MongoDB's balancer fixes a bad shard key." | Indivisible keys/ranges cannot distribute | Check cardinality/resharding |
| "MongoDB chunk merge equals resharding." | Merging never changes the shard key | Distinguish metadata vs. data mapping |
| "Cassandra vnodes split hot partition keys." | One partition key hashes to one token | Use bucketing/schema design |
| "Cassandra node UP means migration finished." | Streaming/repair may still be running | Monitor phases and consistency |
| "Redis Cluster can increase hash slots arbitrarily." | Slot universe is fixed at 16,384 | Migrate slot ownership |
| "Redis `MOVED` and `ASK` are identical." | Permanent ownership change vs. temporary migration redirect | Drivers must handle protocol properly |
| "HBase split copies all data immediately." | HBase uses files/references/compaction | Understand the storage engine |
| "DynamoDB has a universal admin `SPLIT` command." | Physical splits are largely service-managed | Focus on key design and public metrics |
| "Elasticsearch relocation raises primary shard count." | Relocation moves shard copy locations | Index split/shrink is a separate op |
| "Enough free disk on target is sufficient." | Might violate rack/AZ, quotas, CPU, or network | Check all constraints |
| "Replication replaces backups during migration." | Deletes/corruption replicate too | Maintain independent backup/restore |

## 54. Summary

**Rebalance, split, merge, and move** are related tools with fundamentally different natures:

1. **Rebalance is the goal of redistributing load or data.** It can be achieved by moving alone, or may require splitting/merging and structural changes first.
2. **Split breaks a bounded unit into smaller units.** Splitting increases management granularity, yet does not automatically move regions to new machines or divide a single hot key.
3. **Merge combines eligible regions**, typically to cut overhead; weigh growth, hotspots, and each DBMS's adjacency/placement preconditions.
4. **Move transfers ownership/data across storage locations.** Staying safe online requires handling snapshots, concurrent writes, catch-up, fencing, routing, commits, validation, and cleanup.
5. **Each system has its own migration unit.** MongoDB uses chunks/balancer; Cassandra uses token ranges/vnodes/streaming; Redis Cluster uses 16,384 hash slots; HBase uses regions; DynamoDB manages physical partitions; Elasticsearch uses shard allocation and constrained index split/shrink.
6. **Hot node, hot range, and hot key are three distinct problems.** Acting at the wrong level can simply move the hotspot to another node.
7. **Measure across multiple dimensions:** storage bytes, QPS, CPU, p95/p99, network, replica placement, and repair lag. Byte balance alone never guarantees performance balance.
8. **Metadata updates do not mean data migration is complete.** You need a safe cutover protocol and recovery paths if a node fails mid-flight.
9. **Failure domains and consistency contracts must hold throughout movement.** Never sacrifice replication/quorums or let two owners write concurrently just to rebalance faster.

**Practical rule:** when a NoSQL cluster goes out of balance, ask in order: **"Which unit is hot?", "Can it be subdivided by key?", "Which regions need moving?", "Who owns write authority during transfer?", and "What evidence proves rebalancing is complete?"** Only after answering those should you choose the specific DBMS commands and runbooks.
