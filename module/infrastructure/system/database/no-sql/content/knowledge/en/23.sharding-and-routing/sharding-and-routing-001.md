# Data Sharding Goals and Differences from Replication

A NoSQL database initially often runs well on a single machine: the data volume is small, the request count is low, and the entire dataset can be accessed through one node. As the product grows, limits begin to appear: disk space and RAM are no longer sufficient, CPU becomes saturated, a single machine cannot keep up with write volume, or a few tenants generate excessive load. At this stage, two commonly discussed techniques are **sharding** (*sharding/partitioning*) and **replication**.

Both techniques use multiple nodes, but they solve **two different classes of problems**:

- **Sharding:** Splits a logical dataset into different parts and places them on different nodes or node groups. The primary goal is to **distribute storage capacity, compute load, and traffic**, enabling the system to scale horizontally.
- **Replication:** Maintains multiple copies of the **same piece of data**, usually on different nodes or failure domains. The primary goal is **fault tolerance, availability when a node fails, recoverability**, and sometimes increasing read capacity depending on the consistency policy.

Sharding **does not automatically provide redundancy** for data; replication **does not inherently split the dataset to reduce the size of each copy**. A production system can, and often needs to, use **both**: each shard manages a subset of the data, and that subset is replicated into multiple replicas.

This lesson clarifies the goals, architecture, query routing, shard-key design, operational costs, and how these concepts appear in popular NoSQL systems. The numbers in examples are used to illustrate calculations, not actual benchmarks.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **shard/partition** and **replica** using the same data example.
2. Distinguish scaling storage/writes/CPU via sharding from increasing redundancy or read capacity via replication.
3. Diagram a cluster that has both multiple shards and multiple replicas per shard.
4. Understand **logical partition**, **physical node**, **replica**, **routing**, and why you must not assume “one partition equals one server”.
5. Compare shard keys by **range**, **hash**, **tenant**, **directory**, and hybrid approaches.
6. Explain how a **targeted query** differs from **scatter–gather** and the cost of cross-shard queries.
7. Detect **data skew**, **hot key/hot shard**, **monotonic key**, and the limits of a multi-machine cluster.
8. Describe the main steps of **rebalancing/resharding**, as well as the risks when moving data while writes are occurring.
9. Recognize how these concepts appear in MongoDB, Cassandra/ScyllaDB, DynamoDB, Elasticsearch/OpenSearch, and Redis Cluster.
10. Propose a design for a multi-tenant problem while maintaining consistency, transaction, backup, and latency requirements.

## 2. Running Example: Growing Order Data

Suppose a commerce application stores the following documents:

~~~json
{
  "tenantId": "merchant-a",
  "orderId": "O900",
  "shopId": "shop-12",
  "status": "PAID",
  "createdAt": "2026-11-14T09:30:00Z",
  "totalVnd": 1250000
}
~~~

Initially, all Orders reside on a single database node:

~~~text
Client / API
     |
     v
+------------------------------+
| Node A                       |
| 12,000,000 Orders            |
| Indexes, RAM, CPU, disk, I/O |
+------------------------------+
~~~

As the system scales, different objectives may arise:

| Problem | Design Question | Technical Direction to Consider |
| --- | --- | --- |
| One node lacks storage capacity | How to split the Order set so each machine holds only a part? | **Sharding** |
| One node lacks write throughput | How to distribute writes across multiple owners? | **Sharding**, if the workload can be distributed |
| A node failure causes loss of access | Is there another node holding the same data to continue? | **Replication/failover** |
| Disk failure may cause data loss | Are there reliable replicas and backups? | **Replication + backup/durability** |
| Many clients only read the catalog | Can reads be served from multiple replicas consistent with policy? | **Read replicas/cache**, possibly combined with sharding |
| One large tenant causes a bottleneck | Is there a way to spread that tenant's load across multiple owners? | **Shard-key design/bucketing** |
| Users across multiple geographic regions | Can round trips be reduced and data placed closer to users? | **Placement + routing + replication/sharding**, depending on contract |

**One goal does not mean a single configuration.** Before adding servers, identify whether the bottleneck is storage, writes, reads, network latency, or fault tolerance.

## 3. What Is Data Sharding?

**Horizontal partitioning/sharding** divides **records or documents** in a logical dataset into non-overlapping groups according to a distribution rule.

For example, 12 million Orders are divided into four parts:

~~~text
                 Orders (logical collection)
                         12,000,000
                              |
              +---------------+---------------+
              |               |               |
           Shard 0         Shard 1         Shard 2       Shard 3
          3 million       3 million       3 million     3 million
              |               |               |             |
           Node A          Node B          Node C        Node D
~~~

This is an **ideal distribution for illustration**. In practice, the record count, storage size, and load on each shard can vary significantly.

Each Order has **one logical owning shard** according to the sharding policy; this does not mean it exists on only one physical node, because that shard may be **replicated**.

### 3.1. Goals of Sharding

Sharding typically aims to:

- **Scale out storage capacity:** The dataset is larger than the reasonable capacity of a single machine.
- **Scale out write capacity:** Requests targeting different shards can be processed across multiple independent resource groups.
- **Distribute CPU/I/O/RAM:** A single node does not have to process all data and queries.
- **Partially isolate load:** Depending on the design, reduce interference between tenant groups or workloads.
- **Support placement:** Place shards close to access regions or satisfy data residency requirements.
- **Scale with growth:** Add resources and migrate a portion of data instead of replacing the entire system with a larger machine.

### 3.2. What Sharding Does Not Automatically Guarantee

Adding shards **does not automatically**:

- Make every query faster by a factor of the shard count.
- Allow a single hot key to sustain unlimited concurrent writes.
- Protect data when a node hosting a shard dies.
- Provide linearizability, cross-shard transactions, or global uniqueness.
- Eliminate routing, network, and result-merging overhead.
- Fix queries that omit the shard key.

A query that must fan out to all shards can be **slower** than a query running on a single node if the dataset is still small and network/coordination overhead is high.

## 4. What Is Replication?

**Replication** stores multiple copies of the **same unit of data** across multiple nodes/failure domains.

For example, all 12 million Orders are unsharded, but have three copies:

~~~text
                   Orders (logical dataset)
                        12 million
                           |
            +--------------+---------------+
            |              |               |
         Replica A      Replica B       Replica C
         12 million     12 million      12 million
          Node A         Node B          Node C
~~~

A replica can be used to:

- Continue serving when another node fails, via **election/failover/quorum** protocols.
- Increase durability when data is stored across different failure domains.
- Serve additional reads when reading from replicas aligns with required consistency and freshness.
- Reduce some round trips with replicas near access regions, with synchronization trade-offs.
- Supply data to replace a node or rebuild a copy after an incident.

### 4.1. Replication Does Not Equal Write Scale-Out

If a system has **a single leader** for a dataset:

~~~text
Client writes -> Leader
                 | \
                 v  v
              Replica B, C
~~~

All logical writes still must go through the leader/authority or consensus protocol for the same data. Adding replicas can **increase write overhead** because each mutation must be replicated, rather than tripling write throughput for a hot key.

Some systems accept writes in multiple places, but that introduces **concurrent writes, reconciliation, consistency, and conflict resolution**. You must not assume multi-writer replication removes all limits.

### 4.2. Replication Does Not Replace Backup

An accidental Order deletion can be **faithfully replicated** to every replica. An application bug, logical corruption, or ransomware can also affect multiple live replicas.

Therefore:

> **Replicas exist to serve and recover operations after hardware or node failures; backups/snapshots with independent retention policies exist to restore data to a required point in time.**

Critical systems usually need **replication, backups, restore testing, and access protection** simultaneously.

## 5. Comparison Table: Sharding vs. Replication

| Aspect | **Sharding** | **Replication** |
| --- | --- | --- |
| Distribution method | **Different** logical subsets of data | Multiple copies of the **same subset of data** |
| Primary goal | Scale out storage/load/writes | Fault tolerance, failover, durability; sometimes read scaling |
| Data on a node | Usually only a subset | Can be the same subset as other replicas |
| When adding nodes | Can place/move shards to new nodes | Can create additional replicas, depending on replica policy |
| Storage impact | Spreads logical data across machines | Increases total stored bytes due to copies |
| Write impact | Can distribute writes across multiple owners | May incur extra replication work |
| Read impact | Targeted queries scan less data | Read replicas can share load if policy allows |
| Node failure | If a shard has no replica, that data subset may become unavailable | Another replica can take over according to system mechanisms |
| Main risks | Shard skew, hot key, fan-out, rebalancing | Lag, failover, split-brain, conflicts, cost |
| Routing problem | Determine the **shard owner** by key/map | Choose which **replica** can serve the read/write |
| Transactions | May span multiple shards | May require quorum/leader for the same shard |
| Intuitive analogy | Splitting a book across shelves, each holding different chapters | Printing extra copies of each chapter |

**Rule of thumb:** Sharding answers **“where does which data live?”**; replication answers **“how many copies of that data exist and who is allowed to serve them?”**

## 6. Combined Diagram: Four Shards, Three Replicas Each

A common architecture is to **replicate each shard**:

~~~text
                 Logical Orders dataset
                           |
           +---------------+---------------+---------------+
           |               |               |               |
         Shard 0         Shard 1         Shard 2         Shard 3
         Orders A        Orders B        Orders C        Orders D
           |               |               |               |
       +---+---+       +---+---+       +---+---+       +---+---+
       |   |   |       |   |   |       |   |   |       |   |   |
       P   R   R       P   R   R       P   R   R       P   R   R

       P = primary/owner for the shard, if the engine uses a leader.
       R = replica of the same shard.
~~~

Not every engine uses a primary/follower model like the diagram; some use **peer replication and quorum**. The general idea remains: **four distinct logical subsets of data, each with three physical copies**.

### 6.1. Counting Shards and Replicas Correctly

Example:

~~~text
Logical shards = 4
Replication factor (RF) = 3
Replica placements = 4 × 3 = 12
~~~

**12 replica placements do not necessarily require 12 machines.** A single physical node can host multiple replicas of different shards, depending on the product and placement strategy. However, avoid placing **multiple copies of the same shard in the same failure domain** if the goal is surviving node/AZ failures.

### 6.2. Two Steps of a Request

When the application reads `Order O900`:

1. **Determine the shard owner** based on the shard key or directory.
2. **Select a replica** in that shard's group according to consistency/read preference/health.

When writing:

1. Determine the shard owning the Order.
2. Send the mutation to the appropriate authority/quorum.
3. Confirm success according to the promised ack/write concern.
4. Replication/catch-up proceeds according to the protocol.

A system may have dedicated routing, a proxy/gateway, or a client driver handling several of these steps. There is no universal rule forcing the application to compute every shard manually.

## 7. Capacity: Calculating by Logical Data and Replica Count

Suppose:

~~~text
Number of Orders                 = 12,000,000
Average size / Order             = 2 KB (decimal, assumed)
Total document data              = 24 GB (decimal)
Estimated index size             = 50% of document data
Total logical data + index       = 36 GB
Number of shards                 = 4
Replica factor                   = 3
~~~

If distributed **evenly by bytes**:

\[
\text{Logical storage per shard} = \frac{36}{4}=9\ \text{GB}
\]

If each shard has three full physical copies:

\[
\text{Total replica storage} \approx 36\times 3=108\ \text{GB}
\]

Each shard group holds approximately:

~~~text
Primary/logical data+index per shard = 9 GB
Total copies of that shard at RF=3 = 27 GB
All four shards with replicas      = 108 GB
~~~

These figures **exclude** WAL/journal, compaction, metadata, snapshots, tombstones, growth headroom, and other overhead; they also do not account for replicas potentially using different encodings/compression.

### 7.1. Comparing Three Architectures

| Architecture | Data Distribution | Estimated Total Storage | Storage per Copy |
| --- | --- | ---: | ---: |
| Single node, single copy | Entire dataset on one machine | 36 GB | 36 GB |
| Single shard, RF=3 | Three copies of the entire dataset | 108 GB | 36 GB |
| Four shards, RF=1 | Four subsets, no replicas | 36 GB | ~9 GB/shard |
| Four shards, RF=3 | Four subsets, three copies each | 108 GB | ~9 GB/replica-shard |

Thus, **sharding shrinks the dataset each replica-shard must manage**; **replication increases the number of stored copies for fault tolerance**. If RF stays constant, increasing the shard count **does not inherently change total logical data or the replication multiplier**, though it can change practical overhead.

### 7.2. Do Not Confuse Document Count with Bytes or Throughput

Four shards with three million documents each does not mean balanced resources:

- One tenant has documents containing large attachments.
- One shard has different indexes due to workload.
- One subset of Orders is updated continuously.
- One shard receives many queries with heavy sorts/aggregations.

**Balancing record count does not mean balancing bytes, CPU, I/O, or QPS.**

## 8. Throughput: When Does Sharding Increase Write Capacity?

If one node handles at most `W` writes/s for a measured workload, four shards can serve more writes when requests are evenly distributed and the shards have sufficiently independent resources.

However:

\[
\text{Cluster write throughput} \neq
\text{Number of shards}\times \text{Single-shard throughput}
\]

under all conditions.

Remaining bottlenecks can include:

- All requests concentrate on **one shard**.
- Writes must pass through a coordinator, uniqueness service, network, or a shared log.
- Secondary indexes, transactions, and replication add overhead.
- Application servers/connection pools do not scale proportionally.
- Cross-shard transactions or global aggregations become the bottleneck.
- Disk/network is shared among multiple shards on the same node.

### 8.1. Evenly Distributed Workload Example

~~~text
Shard 0: 2,500 writes/s
Shard 1: 2,500 writes/s
Shard 2: 2,500 writes/s
Shard 3: 2,500 writes/s

Total: 10,000 writes/s under illustrative conditions.
~~~

If the workload is even and each shard can sustain this rate, the cluster has a good chance of scaling out well.

### 8.2. One Hot Shard Example

~~~text
Shard 0: 8,500 writes/s
Shard 1:   500 writes/s
Shard 2:   500 writes/s
Shard 3:   500 writes/s
~~~

If Shard 0 can only sustain 3,000 writes/s, the remaining idle shards **will not automatically help Shard 0 handle 8,500 writes/s**. You need to change the key/bucket/ownership or apply load-shedding/throttling, not merely add servers.

### 8.3. Replication Can Increase Read Throughput — Conditionally

If each shard has multiple replicas, distributing some reads to secondaries/followers can increase total read capacity. However:

- Reads from replicas may be stale.
- Some strong reads require the leader/quorum and cannot be split evenly in a simple way.
- Every replica consumes storage, CPU, and network.
- Failover and replication lag must be monitored.

You must not infer from RF=3 that **write** capacity automatically triples.

## 9. Logical Partition, Shard, Physical Node, and Replica

These terms are often used interchangeably despite belonging to different abstraction layers.

| Term | Practical Meaning |
| --- | --- |
| **Logical partition** | A group of records clustered by a key rule or domain |
| **Shard** | Unit of data distribution/routing at the system layer; exact meaning depends on the engine |
| **Chunk/range/tablet/virtual partition** | Smaller unit that the system automatically moves or maps |
| **Physical node** | Machine/instance/process hosting parts of the data |
| **Replica** | One data copy of a shard/partition range |
| **Shard key/partition key** | Attribute used to determine data placement or grouping |
| **Routing metadata** | Map from key/range/token/partition to the current owner |
| **Coordinator/router** | Component that directs requests and merges responses |

### 9.1. “Partition” Has at Least Three Different Meanings

- **Data partition:** A group of data split by key.
- **Physical partition/storage partition:** An engine's unit of resource allocation.
- **Network partition:** A network failure preventing nodes from exchanging messages, appearing in the context of CAP.

**Data sharding is not a network partition.** A system with thousands of data partitions can operate on a healthy network. A system that does not split data at all and only replicates it can still experience a network partition.

### 9.2. Do Not Assume One Partition Equals One Server

Cassandra example:

~~~text
partition key -> token
token/range -> replica set per ring/membership
physical node -> holds many token ranges and many logical partitions
~~~

DynamoDB example:

~~~text
Partition key -> hash -> internal physical partitions
~~~

The application chooses the partition key but does not directly see or control a physical partition per key value.

Elasticsearch example:

~~~text
Index -> a number of primary shards -> replicas
Each primary shard is the unit of distribution in the search engine.
~~~

**Identical terminology does not guarantee identical mapping.**

## 10. Horizontal Sharding vs. Vertical Partitioning

### 10.1. Horizontal Sharding

Nodes hold **different records** of the same data shape:

~~~text
Orders:
  Shard 0: Order A..F
  Shard 1: Order G..L
  Shard 2: Order M..R
  Shard 3: Order S..Z
~~~

This is the sharding usually meant when discussing scaling out a NoSQL collection/table.

### 10.2. Vertical Partitioning

Splitting by **attributes or data groups**:

~~~text
User core: userId, name, email
User preferences: userId, theme, locale
User history: userId, events
~~~

Vertical partitioning can reduce the record size read by each workload and isolate domains, but it is not synonymous with horizontal sharding. If a `UserCore` table grows large, it may still require horizontal sharding.

### 10.3. Splitting Services by Domain Is Not Exactly Sharding Either

Separating `OrdersService`, `InventoryService`, and `PaymentsService` divides **business responsibilities and data**. Each service may use its own database and shard independently. That is a domain/service-boundary architectural choice, not just a shard key on the same logical collection.

## 11. Shard Key: Deciding Where Data Lives

A **shard key** is the information the system uses to map a record or request to a shard. A good key design must consider simultaneously:

- **Data and write distribution:** Avoid funneling all traffic to a single owner.
- **Query locality:** Common queries should be able to pinpoint a shard without fanning out.
- **Cardinality and skew:** Are there enough key values, and do large tenants dominate?
- **Growth capability:** When adding shards, will too much data need to move?
- **Key stability:** If the shard key changes frequently, migration/routing becomes complex.
- **Transaction and uniqueness scope:** Are entities that must be checked together in the same shard/aggregate?
- **Security:** `tenantId` from the authenticated context must be used consistently; never trust unauthorized input.

### 11.1. A Question Checklist Table

| Important Query | Available Attributes | Shard-Key Implications |
| --- | --- | --- |
| `GET /orders/{orderId}` | tenantId, orderId? | Can target if routing knows the key |
| `GET /shops/{shopId}/orders` | tenantId, shopId | Consider locality by shop |
| `GET /customers/{id}/orders` | tenantId, customerId | May need another read model/index |
| All-tenant daily report | date range | Usually requires fan-out/OLAP |
| Update an Order's status | orderId, tenantId | Should target the right owner |
| Deduct stock of a hot SKU | tenantId, sku | A single hot key can be a bottleneck |

**There is no perfect shard key for every query.** Teams typically optimize for dominant queries and build secondary indexes, read models, or analytical pipelines for other queries.

## 12. Strategy 1: Range-Based Sharding

Range partitioning places records by value intervals:

~~~text
Shard 0: createdAt < 2025-01-01
Shard 1: 2025-01-01 <= createdAt < 2025-07-01
Shard 2: 2025-07-01 <= createdAt < 2026-01-01
Shard 3: createdAt >= 2026-01-01
~~~

### 12.1. Pros

- Queries with matching range predicates may touch only a few shards.
- Keys close in value can be colocated, useful for range scans and certain sorts.
- The system can split large ranges according to policy.

### 12.2. Cons

With monotonically increasing `createdAt`:

~~~text
Every new Order -> newest range -> Shard 3
~~~

Shard 3 becomes a **write hotspot**, while historical shards mostly serve reads.

Cases where ranges contain large tenants or skewed values also cause byte imbalance.

### 12.3. When Is It Suitable?

Range sharding can make sense if the workload mostly reads **specific time windows**, write rates are distributed across multiple ranges/buckets, and the system has sound split/placement mechanisms. Do not pick `createdAt` as the sole shard key and expect monotonically increasing writes to spread out automatically.

## 13. Strategy 2: Hash-Based Sharding

An illustrative formula:

\[
\text{shardId}=\operatorname{hash}(\text{key})\bmod N
\]

With `N=4`, different Order IDs can be distributed more evenly if the hash is appropriate.

~~~text
hash(O901) -> Shard 0
hash(O902) -> Shard 2
hash(O903) -> Shard 1
hash(O904) -> Shard 3
~~~

These shard IDs are illustrative only, not outputs of a specific hash function.

### 13.1. Pros

- Spreads nearby key values across multiple shards.
- Reduces the risk of all writes for **monotonically increasing** keys hitting the latest range.
- Point lookups with the full shard key are typically routable.

### 13.2. Cons

- Range queries on the hashed field may need to hit many shards.
- Orders for the same shop may be scattered if hashed by `orderId`.
- When the physical shard count changes from 4 to 5, a simple modulo formula can **remap a huge number of keys**.

In real products, systems may use token ranges, consistent hashing, virtual nodes, buckets, or routing metadata to reduce remapping cost. **Do not assume every database literally uses `hash % server_count`.**

### 13.3. Hashing Does Not Eliminate Hot Keys

Hashing disperses **many distinct keys**; it does not split **a single very hot key**. If all writes target `inventory:SKU-7`, the hash of that key still points to the same logical owner. To scale, you must change the model (for example, allocating escrow stock per warehouse), not just add shards.

## 14. Strategy 3: Tenant-Based Sharding

For multi-tenant SaaS, you can use:

~~~text
shard = route(tenantId)
~~~

A tenant's Orders are placed on the same shard:

~~~text
Tenant A, B, C -> Shard 0
Tenant D, E    -> Shard 1
Tenant F, G, H -> Shard 2
Tenant I, J    -> Shard 3
~~~

### 14.1. Strengths

- Queries that always include `tenantId` can target a single shard.
- Operations within a tenant enjoy better locality.
- Large tenants can be allocated to dedicated infrastructure.
- Supports per-tenant placement/data residency policies.

### 14.2. Limitations

Suppose:

~~~text
Tenant A: 8,000,000 Orders
Tenant B:    10,000 Orders
Tenant C:    15,000 Orders
~~~

If `tenantId` is an **indivisible** sharding unit, Tenant A can overload one shard while the shards holding B and C still have spare resources.

Potential solutions include:

- Splitting large tenants into **buckets** with deterministic routing.
- Using `tenantId + shopId` or `tenantId + bucket` as the placement unit.
- Moving special tenants onto a dedicated cluster if isolation/routing fits.
- Maintaining a directory allowing a tenant's or bucket's owner to change.

However, splitting a tenant into multiple buckets means `all orders of tenant` queries must merge across shards and cross-bucket transactions become harder.

### 14.3. Query Design Must Carry the Key

If sharding by `tenantId`, an API like:

~~~http
GET /orders/O900
~~~

might not be routable if **only `orderId` is known without the tenant**. You may require an authenticated context containing `tenantId` or an `orderId -> tenant/bucket` directory.

Never trust an arbitrary client-supplied `tenantId` if it could allow reading another tenant's Orders.

## 15. Directory-Based Sharding

Instead of computing the shard with a fixed hash function, the system can maintain a mapping table:

~~~text
tenant-a -> Shard 0
tenant-b -> Shard 2
tenant-c -> Shard 1
tenant-d -> Shard 3
~~~

A **directory** lets you move a tenant/bucket to a new owner by updating metadata after a migration procedure.

### 15.1. Pros

- Proactively place large tenants on appropriate resources.
- Manage geographic placement or workload-based isolation.
- Limit hash-mapping churn when expanding infrastructure.

### 15.2. Costs

- The directory must have **fast reads, versioning, and appropriate availability**.
- Routing caches can become stale while a tenant is moving shards.
- The cutover procedure must guarantee two owners do not accept unconditional writes simultaneously.
- Routing metadata is a critical component on the request path and must not be treated lightly.

In systems with dedicated proxies/routers, the application may not see the directory directly; it still exists at some layer of the architecture.

## 16. Routing: Targeted Queries and Scatter–Gather

With four shards, a router may handle requests as follows:

~~~mermaid
flowchart LR
    C["API request"] --> R["Router / coordinator"]
    R -->|Targeted query| S2["Shard 2"]
    R -.->|Scatter when shard key missing| S0["Shard 0"]
    R -.->|Scatter| S1["Shard 1"]
    R -.->|Scatter| S3["Shard 3"]
~~~

### 16.1. Targeted Query

If the shard key is `tenantId` and the request has tenant context:

~~~text
GET orders WHERE tenantId='merchant-a' AND orderId='O900'
              |
          Router knows tenantId
              |
          Only Shard 2
~~~

The router sends the request only to the shard holding the tenant, which can then use an index **inside the shard** to locate the Order.

### 16.2. Scatter–Gather

If the query lacks sufficient routing information:

~~~text
GET orders WHERE status='PAID' ORDER BY createdAt DESC LIMIT 20
~~~

The router may have to:

1. Send the query to many or all shards.
2. Have each shard filter/sort a subset.
3. Receive intermediate results.
4. Merge, globally sort, and apply `LIMIT`.

**`LIMIT 20` does not mean each shard avoids reading a lot of data.** Cost also depends on indexes, local sorts, network, and how the engine executes distributed top-k.

### 16.3. Latency Cost

For a query fanning out to four shards, total latency is typically governed by:

~~~text
router overhead
+ shard query latency of the slowest branch
+ network/serialization
+ merge/global sort
~~~

Do not mechanically add the latencies of all four shards if they run in parallel; nor should you average them and ignore the slow shard, because fan-out typically must **wait for the required parts** to return accurate results.

### 16.4. When Is Scatter–Gather Acceptable?

- Infrequent administrative or analytical queries.
- Batch/OLAP jobs with their own latency budgets.
- Results that do not require ultra-low real-time latency.
- Bounded fan-out with appropriate indexes/read models.

If a primary API has a tight p95 SLO and every request scatters across hundreds of shards, revisit the shard key, read model, or dedicated analytical system.

## 17. Sharding and Secondary Indexes

The shard key determines **location**, whereas secondary indexes accelerate access **within a data scope** or through a distributed index model depending on the engine.

Example sharding by tenant:

~~~text
Shard 2:
  tenant merchant-a
  Index (shopId, status, createdAt)
~~~

A query with `tenantId` can go to Shard 2 and use the index on that shard.

If a query only provides `customerEmail`, a local secondary index on each shard **does not necessarily** tell the router which shard to contact. You may need:

- Fan-out across local indexes.
- A **global lookup index/directory**: `email -> tenantId / customerId`.
- A read model sharded by `email` for that access pattern.

### 17.1. A Global Secondary Index Is Another Data System to Operate

A global index distributing keys differently from the base table can serve queries without the base shard key, but introduces:

- Additional write cost.
- Index synchronization with source data.
- Consistency/freshness rules.
- Routing from an index entry to the document.
- Handling deletes or updates to the indexed key.

You cannot simply say “add an index and every query will hit a single shard”.

## 18. Cross-Shard Joins, Transactions, and Uniqueness

Sharding brings distributed resources, but certain constraints become harder.

### 18.1. Joins/Aggregations

If Order and Customer live on different shards, a join query may require:

- Transferring data over the network.
- Remote lookups per row.
- Broadcast/partitioned joins.
- Pre-joined read models or denormalization.

In NoSQL, teams often **model data around access patterns** to avoid cross-shard joins on hot request paths. However, denormalization increases synchronization responsibility when source data changes.

### 18.2. Multi-Shard Transactions

A transaction updating an Order on Shard A and Inventory on Shard B may have to coordinate multiple participants:

~~~text
Transaction coordinator
       /        \
  Shard A      Shard B
  Order        Inventory
~~~

If the engine supports distributed transactions, they generally carry higher coordination, network, failure-handling, and timeout costs than single-owner operations. Not every NoSQL system supports them or offers the same guarantees.

If business logic frequently needs strong invariants, consider:

- Colocating tightly coupled facts in the same aggregate/partition when sensible.
- Using conditional transactions within the scope supported by the engine.
- Splitting workflows with explicit state, idempotency, and compensation when atomic commits are not feasible.

**Colocation does not replace transactions on its own**, but it can reduce the number of participants needing coordination.

### 18.3. Global Uniqueness

Suppose `email` must be unique system-wide. If email is not the shard key and each shard only has a local unique index:

~~~text
Shard 0: email=lan@example.test
Shard 1: email=lan@example.test
~~~

Two shards can accept the same email without a global uniqueness mechanism.

Approaches:

- Use the normalized email itself as the key pointing to a single registration authority.
- Maintain a global reservation/unique-key registry using conditional writes.
- Use the engine's global uniqueness feature if available and **its shard-key/index conditions are met**.

Do not assume a local unique index guarantees uniqueness **across shards**.

### 18.4. Global IDs

An Order ID can be generated using UUID/ULID or an ID-generation service. Even when an ID is globally unique, **the router still needs to know the mapping to a shard**. Unique IDs solve **identity**, while shard keys solve **placement and access**.

## 19. Data Skew: Many Shards, Yet One Is Too Large

Suppose 12 million Orders are sharded by `tenantId`, and in reality:

~~~text
Shard 0: 7,000,000 Orders
Shard 1: 2,000,000 Orders
Shard 2: 2,000,000 Orders
Shard 3: 1,000,000 Orders
~~~

Shard 0 holds most of the dataset while other nodes have free disk space. That is **data skew**.

### 19.1. Different Forms of Skew

| Type | Symptom | Common Causes |
| --- | --- | --- |
| Storage skew | One shard nearly fills disk | Large tenant or varying document sizes |
| Write skew | One shard sees high writes/s | Hot tenant/key, newest time range |
| Read skew | One shard has high p95 | Hot queries or low cache hit rate |
| CPU skew | One owner saturates CPU | Complex aggregations/scans/sorts |
| Network skew | Node transfers far more bytes | Large payloads, fan-out, replica sync |
| Index skew | Skewed index size/cache misses | Different workloads and field distributions |

### 19.2. Adding Nodes May Not Fix a Hot Key

If a single tenant generates 80% of traffic and all of its data lives on an **unsplittable** shard, adding three new nodes still will not split that hot tenant's load.

Fixing it requires **changing the sharding unit** (bucketing/tenant+shop/different range) or designing parallel ownership/write mechanisms if the domain permits.

## 20. Hot Partitions/Hot Keys and Remediation

### 20.1. Time-Based Hotspot

Monotonically increasing time-based shard keys push new writes to the tail of the range.

Mitigations:

- Hash/bucket part of the key.
- Split writes across multiple logical partitions with clear routing.
- Partition by time bucket while still avoiding an overly hot single bucket.
- If data is append-only, consider an appropriate pipeline/batch ingestion pattern.

### 20.2. Tenant Hotspot

If one merchant has millions of Orders and high traffic, a bare `tenantId` may be too coarse.

An illustrative solution:

~~~text
bucket = stableHash(orderId) % 16
partitionKey = tenantId + "#" + bucket
~~~

With 16 logical buckets, writes can spread across multiple owners **if routing actually distributes the buckets and nodes have independent resources**.

However, the query:

~~~text
List all Orders of the tenant
~~~

now may have to access **16 buckets** and merge by timestamp. You gain potential throughput at the expense of higher read cost.

### 20.3. A Hot Inventory SKU

If an item has 1 unit left in stock, you need a single authority so it is not sold twice. Splitting a single counter across 16 shards without rules will cause overselling.

A domain-correct approach might be **quota/escrow allocation**:

~~~text
Total stock = 100
Warehouse A is granted authority to sell 60
Warehouse B is granted authority to sell 40
~~~

Each location deducts from its allocated quota; transferring quota must be safe. This **changes the invariant model**, rather than merely adding shards.

## 21. Resharding: Redistributing Data as You Grow

After a few months, a shard may fill up or become overloaded. To add nodes, you must decide **which data to move** and update routing.

### 21.1. Conceptual Resharding Flow

~~~mermaid
flowchart TD
    A["Shard overloaded / need to add nodes"] --> B["Select ranges or buckets to move"]
    B --> C["Prepare new owner and metadata"]
    C --> D["Background data copy / snapshot"]
    D --> E["Catch up writes occurring during copy"]
    E --> F["Establish cutover and fencing"]
    F --> G["Update routing epoch / map"]
    G --> H["Verify data, traffic, and invariants"]
    H --> I["Clean up old copy after safety window"]
~~~

This is a **conceptual model**. Real products implement balancers/chunk migrations/token movements/resharding with specific protocols; never roll your own dual-writer setup without understanding the engine's protocol.

### 21.2. Risks During Migration

While copying 100 GB, the application is still writing new Orders:

~~~text
T1: Copy snapshot from owner A.
T2: User updates O900 on A.
T3: Cut over O900 to owner B.
~~~

If B only has the old snapshot, the update at T2 can be **lost**. You need change-stream/log catch-up, write coordination, or a reliable migration mechanism.

### 21.3. Stale Routing Metadata

Client A caches `tenant-a -> Shard 1`, but after cutover the new owner is Shard 3. If the application keeps writing to Shard 1, you could end up with **two sources accepting writes**.

Rules needed:

- Routing version/epoch.
- Redirects/forwarding or metadata refresh.
- Blocking old writers via fencing/ownership checks.
- Idempotency for retries when routes change.
- Observability on stale routes/failed forwards.

### 21.4. Do Not Judge Resharding by Copy Time Alone

Metrics needed:

- Bytes moved, migration throughput.
- Backfill/catch-up lag.
- Write p95/p99 during migration.
- Disk/RAM/network overhead.
- Number of retried/timed-out queries.
- Time-to-cutover and rollback time.
- Correctness checks by key/count/hash/version as appropriate.

**Adding shards** can carry heavy operational cost; maintain enough **headroom** before old sources run out of disk.

## 22. Shard Placement and Fault Domains

A shard with RF=3 where all three replicas sit on the **same physical host** will not survive a host failure. Three replicas on three VMs sharing a single infrastructure failure point may also fail that goal.

Placement must consider:

- Host/instance.
- Rack.
- Availability Zone.
- Datacenter/region.
- Network failure domain.
- Data residency/compliance policies.

### 22.1. Same Data Subset, Multiple Locations

~~~text
Shard 0:
  Replica 0 in AZ-a
  Replica 1 in AZ-b
  Replica 2 in AZ-c
~~~

The goal is to prevent any single failure from taking out all copies of a shard. Yet **placement only enables fault tolerance**; failover, consistency, and recovery protocols still need to be designed.

### 22.2. Sharding and Network Partitions in CAP

When an AZ loses connectivity:

- A shard with enough replicas on the majority side can continue.
- Another shard with an unfavorable placement/quorum may be blocked.
- Weak reads may continue, albeit stale if the API allows.

Sharding determines **data scope and owners**, replication determines **copies and failure domains**, and CAP/consensus analyzes **which operations can be served when replicas lose contact**.

## 23. Do Not Equate Replication with Consistency

Having multiple copies of the same data **does not mean** every read always sees the latest write.

### 23.1. Asynchronous Replication

~~~text
T1: Primary updates Order v11.
T2: Primary returns SUCCESS.
T3: Secondary is still at v10.
T4: Client reads from secondary and sees v10.
T5: Secondary catches up to v11.
~~~

If the read contract only promises **eventual consistency**, the result at T4 may fall within acceptable staleness. If the API promises strong read-after-write, an appropriate read path/session/quorum is required.

### 23.2. Synchronous/Majority Replication

Acknowledging after enough replicas participate can strengthen durability or commit guarantees, but it does not automatically allow **any arbitrary replica** to serve strong reads. The read and write protocols must be compatible; also account for terms, barriers, consistency modes, and elections.

### 23.3. Multi-Replica Shards Do Not Allow Blind Dual Writes

If two replicas of the same shard accept conflicting updates during a partition without coordination, conflicts or lost intents can occur. Replication requires **ownership/commit/conflict-resolution rules**, not just copying bytes.

## 24. MongoDB: Sharded Clusters and Replica Sets

MongoDB is a clear example separating the two layers:

- A **sharded cluster** distributes collections by shard key and metadata.
- Each **shard** in a production deployment is typically a **replica set** for redundancy.
- **`mongos`** routes requests based on the shard key and routing metadata.

Conceptual diagram:

~~~text
Application
    |
  mongos/router
    |
    +---- Shard 0 / Replica Set 0
    |       primary + secondaries
    |
    +---- Shard 1 / Replica Set 1
    |       primary + secondaries
    |
    +---- Shard 2 / Replica Set 2
            primary + secondaries
~~~

### 24.1. Defining a Shard Key

Example `orders` fields:

~~~javascript
{
  tenantId: "merchant-a",
  orderId: "O900",
  shopId: "shop-12",
  createdAt: ISODate("2026-11-14T09:30:00Z")
}
~~~

An illustrative shard key could be:

~~~javascript
{ tenantId: 1, orderId: "hashed" }
~~~

**Note:** MongoDB has specific rules regarding shard-key structure, hashed indexes, and allowed operations depending on the version; the example merely illustrates combining tenant context with a distribution component. Check the exact syntax and support in your target version before applying it.

Another approach is sharding with a `tenantId` prefix when tenant locality is the goal, while analyzing whether large tenants will create hotspots.

### 24.2. Targeted vs. Scatter in MongoDB

Queries carrying the full shard key or a routing-compatible shard-key prefix can target fewer shards.

~~~javascript
db.orders.find({
  tenantId: "merchant-a",
  orderId: "O900"
});
~~~

If the query does not let the router determine the owner:

~~~javascript
db.orders.find({
  status: "PAID"
}).sort({ createdAt: -1 }).limit(20);
~~~

It may have to be sent to multiple shards and have results merged. A secondary index on each shard does not automatically turn a query lacking the shard key into a single-shard query.

### 24.3. Balancer and Chunks/Ranges

MongoDB manages shard-key ranges, metadata, and data movement depending on the version. When evaluating, check:

- Size and distribution of data chunks/ranges.
- Balancer/resharding load.
- Indexes aligned with the shard key and queries.
- How many shards queries target.
- Replica set health inside each shard.
- Read/write concerns and failover semantics.

Do not treat a single chunk-size number or global shard-key rule as invariant across all MongoDB versions.

### 24.4. Unique Indexes and Transactions

A unique index on a sharded collection has **constraints tied to the shard key** per MongoDB's capabilities. Do not assume globally unique emails if emails span multiple shards without a suitable mechanism.

MongoDB supports certain cross-shard transactions, but with costs and limits depending on version/topology; minimizing participants is beneficial when designing aggregates.

## 25. Cassandra/ScyllaDB: Partition Key, Token, and Replication Factor

In wide-column databases, the **partition key** maps a row to a **logical partition/token**. Tokens/ranges are assigned to nodes according to the placement strategy and **replication factor**.

CQL example:

~~~sql
CREATE TABLE orders_by_shop_day (
    tenant_id text,
    shop_id text,
    day_utc date,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY (
        (tenant_id, shop_id, day_utc),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Here:

~~~text
Partition key: (tenant_id, shop_id, day_utc)
Clustering:    created_at DESC, order_id ASC
~~~

### 25.1. Why Does the Partition Key Dictate Performance?

A query specifying the full partition key:

~~~sql
SELECT created_at, order_id, status
FROM orders_by_shop_day
WHERE tenant_id = 'merchant-a'
  AND shop_id = 'shop-12'
  AND day_utc = '2026-11-14'
LIMIT 20;
~~~

can target the relevant logical partition. If an API must fetch seven days, it needs to read multiple day partitions and merge on the application/coordinator side per the modeled design.

### 25.2. Choosing an Overly Large Partition

If the partition key is just `(tenant_id)` and a merchant has millions of Orders, the logical partition can grow huge, causing:

- Read amplification.
- Tombstone/compaction pressure.
- Hot partition.
- High latency for large partitions.

Bucketing by day/shop reduces partition size and distributes better, though cross-day/shop queries require fan-out.

### 25.3. Replication Factor Is Not Partition Count

Suppose RF=3: each logical partition has copies on replicas according to the replication strategy. This **does not mean the entire table is split into three parts**.

Nodes typically hold **many logical partitions/token ranges**, rather than one partition per node.

Reading/writing at consistency levels like `ONE`, `QUORUM`, or `LOCAL_QUORUM` can require different numbers of replicas, resulting in different read latency, fault tolerance, and availability under network loss. These levels do not automatically guarantee arbitrary transactions or global uniqueness.

## 26. DynamoDB: Partition Keys and Internal Partitions

DynamoDB manages placement and physical partitions on the service side. The application designs the **partition key**, without directly choosing a server for each item.

Table example:

~~~text
PK = TENANT#merchant-a#SHOP#shop-12#DAY#2026-11-14
SK = 2026-11-14T09:30:00Z#O900
~~~

### 26.1. The Partition Key Locates an Item Collection

A `Query` with the full PK can retrieve items belonging to that partition key and utilize the sort key. If all writes hit **one extremely hot PK**, evaluate hot-key/hot-partition limits against actual capacity.

### 26.2. Write Sharding with Buckets

To spread load, you can append a bucket to the PK:

~~~text
PK = TENANT#merchant-a#SHOP#shop-12#DAY#2026-11-14#B0
PK = TENANT#merchant-a#SHOP#shop-12#DAY#2026-11-14#B1
PK = TENANT#merchant-a#SHOP#shop-12#DAY#2026-11-14#B2
PK = TENANT#merchant-a#SHOP#shop-12#DAY#2026-11-14#B3
~~~

The bucket can be computed from the Order ID for distribution. However, the “newest orders of a shop today” API must query **multiple buckets** and merge. Do not increase buckets indefinitely while forgetting read cost.

### 26.3. GSIs and Projections

A Global Secondary Index can support another access pattern using the GSI's own PK/SK, but:

- Adds storage/write cost.
- Has its own consistency/projection rules.
- Can create hotspots on the new key.

Do not treat a GSI as a “full copy of the table where all queries are strongly consistent” if the configuration does not support it.

### 26.4. Service-Managed Replication

DynamoDB manages replication/durability per its service model, while **global tables** provide multi-region replication options with specific semantics. Do not assume a table has an application-selected RF like Cassandra, or that adding a region automatically scales write capacity for **the same item requiring global consensus**.

## 27. Elasticsearch/OpenSearch: Primary Shards and Replica Shards

In search engines, the distinction is very intuitive:

~~~text
Index "orders-search"
      |
      +-- Primary shard 0 ---> Replica shard 0
      +-- Primary shard 1 ---> Replica shard 1
      +-- Primary shard 2 ---> Replica shard 2
~~~

- **Primary shards** divide the index into distinct units of data.
- **Replica shards** are copies of each primary shard.
- Search queries can be processed on appropriate shard copies, and a coordinator aggregates the results.

### 27.1. Increasing Replicas vs. Increasing Primary Shards

If an index has 3 primary shards and 1 replica per primary:

~~~text
Logical primary shards = 3
Total shard copies     = 3 × (1 primary + 1 replica) = 6
~~~

Increasing replica count can help **read/search capacity and fault tolerance**, while also increasing storage and replication/indexing overhead.

Changing the primary shard count affects **how logical data is divided**, potentially requiring split/shrink/reindex operations depending on version and conditions. Do not expect adding replicas to solve an oversized or hot primary shard the way adding independent logical data partitions would.

### 27.2. Search Fan-Out

An index-wide search query can touch multiple primary-shard groups. Query latency is affected by the slowest branch and the top-hits merge step. Too many primary shards increase coordination overhead; too few limit load distribution.

### 27.3. Search Indexes Are Often Read Models

If canonical Orders live in another DB and the search index is updated via events/CDC, measure **indexing lag and consistency contracts**. Fast searching across many shards/replicas does not mean inventory reservation or access-control decisions can rely directly on search results.

## 28. Redis Cluster: Hash Slots Are Not Replicas

Redis Cluster uses **hash slots** to distribute keys across masters/owners according to the cluster mechanism. A common detail is **16,384 hash slots**.

~~~text
Key -> hash slot -> node owner
~~~

Other nodes can hold **replicas** of an owner for failover; a replica **is not an independent hash slot with a different set of keys**.

### 28.1. Distribution Example

~~~text
Master A: subset of hash slots, keys A...
Master B: subset of hash slots, keys B...
Master C: subset of hash slots, keys C...

Replica A': copy of data managed by Master A
Replica B': copy of data managed by Master B
Replica C': copy of data managed by Master C
~~~

Adding a master and migrating hash slots changes **key distribution**. Adding a replica for Master A adds a copy of **Master A's same keyset**. These two actions have different goals.

### 28.2. Multi-Key Operations

Multi-key commands in Redis Cluster require keys to be in the **same hash slot** in corresponding cases. Hash tags can colocate related keys into the same slot:

~~~text
cart:{tenant-a:user-42}:items
cart:{tenant-a:user-42}:metadata
~~~

However, packing too many keys or hot traffic into one slot creates a hotspot. **Colocation for multi-key operations** and **load dispersion** are two competing goals to balance.

### 28.3. Replication and Failover

Redis primary–replica replication can be asynchronous depending on configuration. Failover does not guarantee every write acknowledged to a client will survive every failure schedule; understand acks, persistence, and cluster behavior.

## 29. Monitoring: How Do You Know You Are Truly Scaling Out?

Merely counting “the cluster has 20 nodes” is insufficient. Measure by **shard, node, tenant, query shape, and replica**.

| Metric Group | What to Watch |
| --- | --- |
| Data balance | Logical bytes, document/item count, index size per shard |
| Write distribution | Writes/s per shard, per partition key/tenant |
| Read distribution | Reads/s, targeted vs. scatter queries |
| Hotspot | p95/p99, CPU, disk I/O, network, queue depth per owner |
| Routing | Number of shards contacted, stale metadata, retries |
| Replication | Lag, replica health, quorum availability, elections |
| Migration | Bytes moved, time-to-rebalance, catch-up lag |
| Capacity | Disk headroom, memory working set, compaction |
| Errors | Timeouts, throttling, unavailable, failed routing |
| Correctness | Missing/duplicate rows, stale reads, invariant violations |

### 29.1. Example of Reading a Dashboard

~~~text
Cluster writes: 10,000/s
Shard 0: 8,000/s
Shard 1:   700/s
Shard 2:   650/s
Shard 3:   650/s
~~~

Total throughput is high, yet **Shard 0 is overly hot**. Adding a replica to Shard 0 may help reads/failover, but it will likely not increase the write capacity of logical Shard 0. Inspect the shard key, workload partitioning, and write ownership.

### 29.2. Comparing Before and After Adding Shards

An experiment should keep conditions equivalent:

~~~text
same dataset/query mix
same client concurrency
same read/write consistency
same replication factor
same workload distribution
same cache-state category
~~~

Then record:

~~~text
completed QPS
p50/p95/p99
error/throttle rate
per-shard CPU/bytes/lag
targeted query ratio
cross-shard query/transaction ratio
~~~

Do not claim “linear scaling” just because aggregate CPU across nodes increased, or because a benchmark only used evenly hashed keys while production has a hot tenant.

## 30. Design Scenario: A SaaS with Large and Small Tenants

Suppose the product has:

~~~text
Tenant A: 8 million Orders, high writes.
Tenant B: 80,000 Orders, low writes.
Tenant C: 40,000 Orders, heavy reads.
Tenant D: 20,000 Orders, infrequent access.
~~~

Requirements:

- Every request always carries `tenantId` from the authenticated context.
- `GET /shops/{shopId}/orders` is very popular.
- `GET /orders/{orderId}` must have low p95.
- Cross-tenant reporting runs off the real-time path.
- Tenant A must not slow down Tenants B/C.

### 30.1. Option A: Shard by Tenant

Pros:

- Simple routing by tenant.
- Good locality for per-tenant queries.
- Easy placement management for many small tenants.

Cons:

- A being huge can turn one shard into a hotspot.
- A's queries/transactions struggle to scale out if stuck on one owner.

### 30.2. Option B: Tenant + Bucket

~~~text
partitionKey = tenantId + "#" + stableHash(orderId) % bucketCount
~~~

Pros:

- Can distribute A's Orders across multiple shard owners.
- Point lookups knowing `tenantId` and `orderId` can compute the bucket.

Cons:

- Queries listing a tenant's/shop's Orders must scan multiple buckets and merge.
- Changing `bucketCount` directly complicates routing; requires versioned mapping/migration.
- Some transactions may need to update multiple buckets.

### 30.3. Option C: Query-Driven Read Models

Keep Orders sharded to handle writes, while maintaining:

~~~text
orders_by_shop_day
orders_by_customer
daily_shop_summary
~~~

Each read model has its own partition key tailored to key queries. Trade-offs:

- Write amplification and extra storage.
- Lag/consistency of the update pipeline.
- Handling duplicate events, out-of-order events, and backfills.

### 30.4. Choosing an Approach

Do not decide by gut feeling. Measure:

1. Traffic share by tenant and shop.
2. Order count/bytes by tenant.
3. Concentration of hot keys.
4. Which queries need strong consistency and which tolerate eventual consistency.
5. Fan-out cost when bucketing.
6. Resharding capability and replica distribution across failure domains.
7. SLOs and operational budget.

A hybrid solution can use **tenant placement for small tenants**, while migrating large tenants to **multiple buckets or dedicated infrastructure** with explicit routing metadata.

## 31. Common Pitfalls

| Misconception | Why It Is Wrong | Correction |
| --- | --- | --- |
| “Adding replicas splits the data.” | Replicas store the same data subset | Use shards to split the logical dataset |
| “Creating 4 shards gives 4 redundant copies.” | Each shard might only have one copy | Specify RF and failure domains |
| “4 shards, RF=3 means 12 machines.” | 12 replica placements can sit on fewer/more nodes | Distinguish nodes from replicas |
| “Replication always increases write throughput.” | Writing the same logical key still needs coordination | Distribute writes via sharding or change the model |
| “Sharding always speeds up reads.” | Fan-out/merge/network can be slow | Use targeted queries and design for access patterns |
| “Even document counts mean even load.” | Bytes, CPU, and QPS can still skew | Measure multiple metrics per shard |
| “Hashing eliminates hot keys.” | One key still maps to the same owner | Use bucketing/escrow per semantics |
| “Range on `createdAt` spreads writes naturally.” | New writes pile onto the trailing range | Handle monotonic hotspots |
| “Changing N in `hash % N` adds nodes easily.” | Can remap a massive share of keys | Use virtual buckets/routing metadata |
| “One partition equals one server.” | Engine mappings vary | Separate logical from physical |
| “An indexed query hits only one shard.” | Local indexes do not identify the owner without a shard key | Use a routing key/global lookup/read model |
| “A local unique index guarantees global uniqueness.” | Two shards can accept the same value | Use a global uniqueness authority |
| “Reading any replica gives the latest data.” | Replication lag/consistency | Choose the right read mode |
| “RF=3 replaces backups.” | Accidental deletes are replicated | Maintain backups and test restores |
| “Adding shards has no impact on transactions.” | Cross-shard coordination may be needed | Design aggregates/transactions carefully |
| “Resharding is just copying files.” | Writes happen during copy; stale routing | Use catch-up, fencing, cutover |
| “Many data partitions mean a network partition.” | Two distinct concepts | Separate sharding from CAP |
| “The search index is the canonical Order source.” | It can be a lagging read model | Use the source of truth for critical decisions |
| “Once chosen, a shard key never needs changing.” | Workload/tenant distributions evolve | Monitor and plan for resharding |
| “Cluster healthy means every Order is reachable.” | One shard/replica group can be unhealthy | Track health per shard and operation |

## 32. Practice Exercises

### Exercise 1 — Distinguishing Two Topologies

Topology A has three nodes, each storing **all** 6 million Orders. Topology B has three nodes, each storing **2 million distinct Orders**.

1. Which topology is replication?
2. Which topology is sharding?
3. If one node in B fails without replicas, what is the impact?
4. If one node in A fails, when can the remaining two nodes continue?

### Exercise 2 — Combining Shards and Replicas

A cluster has **5 logical shards**, RF=3:

- How many replica placements exist?
- If each logical shard has 8 GB of data+index, what is the total storage across all copies, excluding overhead?
- Are 15 physical servers strictly required?
- When a node dies, what determines whether a shard remains available?

### Exercise 3 — Capacity Calculation

A dataset has 12 million documents, averaging 2 KB decimal/document, with indexes adding 50% of document data. Split into four shards with RF=3.

1. Total logical data?
2. Total data+index?
3. Average size per shard?
4. Total across copies at RF=3?
5. What types of overhead are excluded?

### Exercise 4 — Range vs. Hash

New Orders have monotonically increasing `createdAt`. Compare:

- Range sharding by `createdAt`.
- Hash sharding by `orderId`.

For each, state the impact on write distribution, querying the last 7 days, point lookups, and resharding.

### Exercise 5 — Tenant Hotspot

Tenant A has 8 million Orders; three other tenants have 50,000 Orders each. The system shards by `tenantId`.

1. Why can imbalance occur?
2. Does adding nodes solve the hot tenant if the tenant cannot be split?
3. Design bucketing by Order ID for A.
4. What extra cost does a query listing all Orders of A incur?

### Exercise 6 — Targeted vs. Scatter–Gather

Sharding by `tenantId`:

~~~text
Q1: tenantId='merchant-a' AND orderId='O900'
Q2: status='PAID' ORDER BY createdAt DESC LIMIT 20
Q3: tenantId='merchant-a' AND shopId='shop-12'
~~~

Which queries are more likely to target one shard? Which may require scatter? Does an index `(shopId, status, createdAt)` automatically replace the routing key for Q2?

### Exercise 7 — Global Uniqueness

Two shards store different Users, each with a local unique index on `email`.

1. Why can the same email still exist on two shards?
2. Propose a global email reservation mechanism.
3. If a request is retried after a timeout, what must idempotency do?
4. During shard migration, how must the registry mapping be updated safely?

### Exercise 8 — Resharding and Writes During Copy

Owner A is migrating a tenant to B:

~~~text
T1: snapshot copy starts
T2: Order O900 is updated on A
T3: B becomes the owner
~~~

1. If B only has the snapshot at T1, what bug occurs?
2. What steps are needed for catch-up and cutover?
3. What risk does a stale routing cache pose?
4. What metrics are needed to verify?

### Exercise 9 — Cassandra Partition Key

Suppose table `orders_by_shop_day` uses partition key `(tenant_id, shop_id, day_utc)`.

- How many logical partitions does a query fetching the 20 newest orders of a single day touch?
- How must a query fetching a week's worth of data be handled?
- If partitioned only by `tenant_id`, what risks do large tenants face?
- Under what placement does RF=3 mean each logical partition has three copies? Which part depends on engine configuration?

### Exercise 10 — DynamoDB Hot Partition

An application writes 10,000 Orders/s to the same partition key `SHOP#12#TODAY`.

1. What is the hot-key risk?
2. Design four buckets based on Order ID.
3. How do point lookups and top-20 newest queries change?
4. Does a GSI solve every hot key?

### Exercise 11 — Elasticsearch Primary vs. Replica

An index has 6 primary shards and 2 replicas per primary.

- How many shard copies exist?
- Does increasing the replica count by one directly affect the logical dataset?
- What goal does increasing the primary shard count serve?
- Why does an index-wide search query still have a merge step?

### Exercise 12 — Redis Cluster

A Redis Cluster has three masters, each owning a subset of hash slots, with one replica per master.

1. What decides which master a key goes to?
2. How does a replica differ from a master?
3. When adding a master, what must be moved?
4. Why do hash tags help colocate multi-key operations yet risk creating hotspots?

### Exercise 13 — Replicas and Backups

Someone accidentally deletes all Orders of Tenant A; the delete mutation is immediately replicated to the replicas.

- Can RF=3 save data that was validly deleted?
- How do PITR/snapshot backups help differently?
- What restore testing is needed, and in which failure domain should backup copies be kept?

### Exercise 14 — Choosing a Design for SaaS

Design a cluster for a SaaS with 1,000 small tenants and 3 massive tenants, requiring:

- Low p95 point lookups.
- Order list by shop over 7 days.
- One tenant cannot slow down the entire cluster.
- Survive a node/AZ failure.
- Ability to grow capacity year over year.

Propose the shard key, replica policy, routing, read models, resharding, and metrics to monitor. Explain the **trade-offs**, rather than just naming a database.

## 33. Decision Process for Sharding and Replication

~~~mermaid
flowchart TD
    A["NoSQL system hits limits or needs fault tolerance"] --> B{"Primary goal?"}
    B -->|Capacity / write scale / placement| C["Analyze sharding"]
    B -->|Node failure / data redundancy / read replicas| D["Analyze replication"]
    C --> E["Choose shard key by queries and distribution"]
    E --> F["Measure skew, hotspots, fan-out"]
    D --> G["Choose RF, failure domains, and consistency"]
    F --> H["Combine sharding with replication if needed"]
    G --> H
    H --> I["Routing, migration, recovery, backup"]
    I --> J["Benchmark + fault tests + invariant checks"]
    J --> K["Monitor and adjust per workload"]
~~~

A pre-deployment checklist:

1. **What is the real bottleneck?** Disk capacity, memory working set, write QPS, read QPS, or network latency?
2. **Which dataset needs sharding?** Collection/table/index/tenant/domain?
3. **Which shard key serves the dominant queries?** Does it have enough cardinality and distribution?
4. **Which queries will fan out?** Do you need a global index or another read model?
5. **Are there unusually large tenants or hot keys?** Do you need bucketing or escrow?
6. **Where are the transaction and uniqueness boundaries?**
7. **How many replicas does each shard need?** Which failure domains do they sit in?
8. **What are the read/write consistency and failover contracts?**
9. **Are there backups/PITR and restore drills?**
10. **When adding nodes, what protocol moves the data?** Are catch-up/cutover/fencing in place?
11. **Can router and client metadata caches go stale?**
12. **What is monitored per shard?** Bytes, QPS, p95, hot keys, replication lag, errors.
13. **Is the total cost reasonable?** Disk × RF, replication network, coordinators, migrations.
14. **Does the design keep working if one shard or one AZ becomes unreachable?**

## Conclusion

**Sharding and replication are not two words for the same technique.**

- **Sharding** splits **distinct logical parts of data** across multiple owners to scale capacity and distribute load. In return, it introduces shard keys, routing, hotspots, scatter–gather, distributed transactions, and resharding.
- **Replication** creates **multiple copies of the same part of data** to support fault tolerance, failover, durability, and certain read workloads. In return, it consumes storage/network, can exhibit replica lag, and requires consistency/authority rules.
- **Combining both** means each shard manages a data subset, and that subset has multiple replicas; for example, four shards with RF=3 yields 12 replica placements, which does not mean 12 logical shards or require 12 machines.
- **More nodes do not guarantee linear scaling**: a hot tenant, a hot key, global queries, or cross-shard transactions can preserve the bottleneck.
- **The right shard key matters more than raw shard count**: design must start from queries, data distribution, transaction boundaries, and growth trajectory.
- **Fault tolerance requires proper replication and placement; recovering accidental deletions also requires backups**, and cannot rely solely on shards.
- **Routing is part of correctness**: know the current owner, choose replicas permitted to serve, and handle mapping changes during resharding.

When scaling a NoSQL system, always separate two questions: **“Which shard should this piece of data live on to spread load?”** and **“How many copies does that shard need, across which failure domains, to uphold the data contract under failure?”**. Answering both properly yields an architecture that both scales and operates safely.
