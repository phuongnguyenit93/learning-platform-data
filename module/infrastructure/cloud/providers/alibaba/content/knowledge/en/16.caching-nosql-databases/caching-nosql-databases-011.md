# Comparing Consistency, Latency, and Scalability of NoSQL

In an e-commerce system, a product listing screen can display prices cached a few seconds ago and still be acceptable. However, an operation to **deduct inventory**, **record a payment**, or **confirm an order status** cannot rely on a stale copy of data if doing so leads to overselling or double charging. The same application may require **ultra-fast reads**, **high consistency**, and **the ability to handle millions of requests**, yet these three requirements often create trade-offs in latency, availability, cost, and complexity.

**NoSQL** is not a single database or a single consistency level. On **Alibaba Cloud**, services such as **Tair (Redis OSS-compatible)**, **Tablestore**, **ApsaraDB for MongoDB**, **Lindorm**, and search/indexing engines have different architectures and read/write contracts. Even **within the same service**, reading from a primary, a secondary, an asynchronous index, or a cross-region replica can return different results immediately after a successful write.

This lesson belongs to the **Caching and NoSQL Databases** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module guides the design and operation of Alibaba Cloud applications across RAM, VPC, ECS, OSS, databases, ACK, serverless, and events, with requirements for security, scalability, observability, and cost control. The running examples are **product catalog**, **inventory reservation**, **cart/session**, **order status**, **search index**, and **multi-region user profile**.

> **Documentation baseline: November 29, 2026.** Product naming, editions, read/write modes, quotas, and replica mechanisms may change. Latency examples are **synthetic values for instructional purposes**, not committed Alibaba Cloud benchmarks. A feature may only be called “strong” within the exact **scope guaranteed by documentation**: object/row, primary, secondary index, transaction, shard, or cross-region replication. Do not infer system-wide guarantees from a single feature.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **linearizability**, **read-your-writes**, **monotonic reads**, **causal consistency**, **eventual consistency**, **bounded staleness**, **transaction isolation**, and **durability**.
2. Accurately explain **CAP** under a network partition and the meaning of **PACELC** regarding latency/consistency during normal operation.
3. Interpret p50/p95/p99 latency and analyze **network + queueing + data access + replication/index visibility**, avoiding reliance on averages alone.
4. Compare the consistency paths of **Tair Redis primary/replica**, **MongoDB read/write concern**, **Tablestore local/global index**, **Lindorm cross-zone**, and **Tablestore Global Table**.
5. Design primary keys, shard/partition keys, and routing to avoid **hot keys**, **hot partitions**, **large keys**, and fan-out queries.
6. Select solutions for **cache-aside**, TTL/invalidation, read-after-write routing, optimistic concurrency, idempotency, and outbox/CDC.
7. Calculate load capacity using **RPS, concurrency, miss rate, shard utilization, replication lag**, and p99.
8. Design load/consistency tests that distinguish **freshness**, **correctness**, **availability**, and **recovery**.
9. Compare TCO across instance/shard capacity, read/write units, storage/index, cross-region replication, monitoring, and operational costs.
10. Propose sound NoSQL/RDS architectures for each business domain **without compromising core data correctness**.

## 2. Consistency, Latency, and Scalability Are Three Distinct Axes

| Axis | Technical Question | Example |
|---|---|---|
| **Consistency** | After a write, which version does a subsequent read observe? | After a user updates their email, does reading from a replica still return the old email? |
| **Latency** | How long does it take from when a client sends a request until it receives a response? | p99 GET cart must be under 80 ms |
| **Scalability** | If load or storage grows 10x, does the architecture need to change? | 50,000 RPS, 4 TiB data, 5,000 writes/s |
| **Availability** | When a node/zone/region fails, can requests still succeed? | Primary failover, temporary 5xx |
| **Durability** | Is acknowledged data preserved for recovery after a crash? | Async replica had not received writes before failover |
| **Isolation/atomicity** | How do concurrent transactions affect each other? | Two checkouts decrementing inventory simultaneously |
| **Freshness** | How far behind the latest record is the result? | Catalog search index lags by 2 seconds |
| **Cost** | Which resources pay for the chosen consistency and RPS level? | Read replicas, shards, cross-region traffic |

There is no universal rule that “strong consistency is always slow” or “eventual is always fast” across all workloads: accessing a primary within the same VPC can sometimes be both fast and guarantee read-after-write, whereas an eventual query that fans out across many shards can still be slow. You must measure **the actual data path and failure conditions**.

### Layers That Produce Stale Results

~~~mermaid
flowchart LR
  U["Client"] --> C["Application cache / Tair"]
  C --> P["Primary data model"]
  P -. "Async replication" .-> R["Read replica / remote region"]
  P -. "Async indexing" .-> I["Search / global secondary index"]
  U -. "Read path" .-> R
  U -. "Search path" .-> I
~~~

Result freshness depends on where the query hits:

- **Cache** may hold an old version until TTL expiration or invalidation.
- **Read replica** may receive data late when replication is asynchronous.
- **Secondary/search index** may update asynchronously even after the base table write finishes.
- **Cross-region replica** incurs additional replication delay and conflict resolution.
- **Application** may use stale in-process state or response caches even when the primary database already has the new version.

**Identifying the read path** is the first step when analyzing an intermittent “sometimes right, sometimes wrong” data bug.

## 3. From Strong to Eventual: Defining the Exact Scope

### 3.1. Linearizability — Real-Time Consistency

An object or record is **linearizable** if every operation appears to take effect atomically at a single point in time between its request and response, and the ordering of operations **never contradicts real-time order**.

For example: write `x=20` **succeeds and returns an ACK** at T1; if client B **starts a read after T1**, the read must observe `20` or a newer value from another write—it cannot validly return `x=10` just because it read a stale replica.

**Scope note:** linearizable reads/writes on a **single key** do not imply **multi-key serializable transactions**. Transferring funds between two accounts requires atomicity and isolation at the transaction level; this cannot be inferred from single-key GET/SET operations.

### 3.2. Strong Consistency in Product Documentation

The term “strong” may refer to:

- Read-after-write directly on **a primary partition**.
- Synchronous updates between a **base table and a local secondary index**.
- Consensus replication on a table/partition.
- `linearizable` read concern on a MongoDB primary under applicable conditions.

Do not assume every query type, index, read preference, and region shares the same guarantee. Always check what documentation explicitly answers: **strong with respect to what, when reading where, after which type of write ACK, and under what failover behavior?**

### 3.3. Eventual Consistency

After a write, replicas may temporarily diverge. If no new writes occur and the system continues synchronizing successfully, they **eventually converge**. Eventual consistency **does not guarantee a maximum staleness bound** unless an additional SLA exists.

~~~mermaid
sequenceDiagram
  participant Client
  participant Primary
  participant Replica
  Client->>Primary: SET profile.email = new@example.test
  Primary-->>Client: OK
  Client->>Replica: GET profile.email
  Replica-->>Client: old@example.test (replication lag)
  Primary-->>Replica: Async replication
  Client->>Replica: GET profile.email
  Replica-->>Client: new@example.test
~~~

**Eventual does not mean data must be wrong for X milliseconds**; under normal conditions it can be very fast. Nor does it mean convergence happens immediately during prolonged network partitions.

### 3.4. Client-Centric Guarantees

| Model | Meaning | Use Case |
|---|---|---|
| **Read-your-writes** | Once a client writes, subsequent reads by that same client must see the new write or newer | After updating a shipping address |
| **Monotonic reads** | Once a client observes version 8, it never sees version 7 afterward | App reading across multiple replicas |
| **Monotonic writes** | Writes from a single client are applied in order | Sequential status updates |
| **Causal consistency** | Cause-and-effect relationships (A leads to B) are preserved | A comment must see the original post |
| **Bounded staleness** | Allows staleness up to a defined time/version bound | Dashboard tolerating up to 5 seconds of lag |
| **Eventual consistency** | Converges eventually under healthy synchronization | Search index, multi-region replica |
| **Linearizable** | Follows real-time ordering within the guaranteed scope | Correct inventory read-modify-write |

An **eventually consistent** system can separately implement read-your-writes using **session tokens, version fencing, or pinning reads to primary**. However, that is an **application-level protocol**, not something automatically present across every cache or replica.

### 3.5. Consistency Is Not Durability or Transaction Isolation

A **Write ACK** may only mean the primary received the write, not that every replica persisted it. **ReadConcern majority** in MongoDB does not equate to linearizable for every read; **WriteConcern majority** strengthens replication before ACK, yet it does not automatically solve multi-document atomicity or business invariant correctness.

Distinguish clearly:

- **Durability:** data is not lost after a failure within the guaranteed scope.
- **Atomicity:** changes inside a transaction succeed together or fail together.
- **Isolation:** the degree to which concurrent transactions observe each other.
- **Consistency (distributed):** the ordering and freshness with which clients/replicas observe writes.

Do not use the labels “ACID” or “CAP” as substitutes for describing actual API and transaction behavior.

## 4. CAP and PACELC: Understanding Trade-offs, Not Picking “2 of 3”

### 4.1. CAP Under a Network Partition

During a **network partition**, a distributed system cannot simultaneously guarantee that every request succeeds (**availability as defined by CAP**) and guarantee linearizable reads/writes (**consistency as defined by CAP**):

- **Choosing data correctness:** some requests are rejected or blocked when quorum or primary connectivity is unavailable.
- **Choosing continued service on both sides:** stale data may be returned, or writes accepted on both sides require later conflict resolution.

**Partition tolerance is not an optional checkbox you can turn off** in a system spanning multiple nodes or zones: networks can partition. CAP **is not a rule saying “a DB picks any two of C/A/P”** in all operating states.

### 4.2. PACELC Addresses Normal Operation

PACELC adds the second question: when there is **no** partition (Else), does the system prioritize **Latency (L)** or **Consistency (C)**? For example, reading from a secondary close to the client can reduce network distance at the cost of staleness; reading from the primary or quorum can add network round trips and quorum wait time.

However, **do not stamp rigid CP/AP/PACELC labels** onto each Alibaba Cloud product: read preference, read/write concern, region, replication mode, and transactions can all alter runtime behavior. Analyze the **operation path** rather than the product logo.

### 4.3. Failover Is the Moment You Must Verify

A write ACK returned before a replica receives the update can be lost if the primary crashes without sufficient replication guarantees. Conversely, a system waiting for quorum may reject writes when a majority is unavailable. Your design must verify:

1. After **how many replicas** is a write ACK returned, and is it persisted to disk/WAL?
2. During failover, can clients read **stale state**?
3. Can a **write rollback** occur after an election?
4. Do SDK/client retries cause **duplicate writes**?
5. What rules govern **conflict resolution** when rejoining after a partition?

## 5. Latency: Measure p50/p95/p99, Not Just Averages

### 5.1. Response Time Spans Multiple Layers

\[
L_{\mathrm{end-to-end}} =
L_{\mathrm{network}}+
L_{\mathrm{queue}}+
L_{\mathrm{processing}}+
L_{\mathrm{replication/quorum}}+
L_{\mathrm{serialization}}+
L_{\mathrm{client}}
\]

This is an approximate additive model; components may overlap depending on the implementation. For NoSQL:

- **Network RTT:** cross-zone/region hops, TLS, proxy, NAT, network path.
- **Server queue:** excessive QPS, single hot shard, request fan-out.
- **Processing:** query scans, index lookups, large documents/keys, serialization.
- **Consistency path:** primary routing, synchronous index/quorum waits, read concern.
- **Client:** undersized/oversized connection pools, JVM GC, retries, DNS.
- **Storage:** disk IOPS, write amplification, compaction, cache misses.

### 5.2. Percentile Definitions

| Metric | Interpretation |
|---|---|
| **p50** | 50% of operations complete at or faster than this threshold |
| **p95** | 95% complete at or below this threshold; 5% are slower |
| **p99** | 99% complete at or below this threshold; 1% are slower |
| **p99.9** | 99.9% complete at or below this threshold |

**Synthetic example:** across 100,000 GET catalog requests, p50=3 ms, p95=14 ms, p99=85 ms. The mean might be only 6 ms, yet **1,000 requests** in the slowest 1% may experience latency **around 85 ms or higher**. In multi-step checkouts, those tail requests can directly impact SLOs.

### 5.3. Tail Amplification in Request Fan-Out

If an API calls **10 independent shards/services** and each component has a 1% probability of exceeding its own p99 threshold, the probability that **at least one** component exceeds the threshold is approximately:

\[
P(\text{at least one slow})=1-0.99^{10}\approx 9.56\%
\]

This calculation is an **illustrative example assuming independence and identical thresholds**, not an exact formula for composite request p99 when component latencies add or overlap differently. Practical takeaway: **fanning out across many shards can sharply increase tail latency** even when each individual shard is relatively fast.

### 5.4. Queueing and Saturation

Given arrival rate `λ` and average service time `W`:

\[
C \approx \lambda W
\]

At steady workload, 8,000 requests/s × 0.004 s = **32 concurrent requests** on average. However, if one hot shard handles 90% of the load, the overall cluster might show 50% idle CPU while that single shard is saturated.

**Low cluster-wide CPU does not prove there is no bottleneck.** Measure **per-shard QPS, per-node CPU, p99, connection count, memory, compaction, partition splits, and queue depth**.

## 6. Scalability: Scale-Up, Scale-Out, and Partition Keys

### 6.1. Scale-Up

Increasing CPU/RAM/disk/bandwidth of a **single node/instance**. It is straightforward to deploy and can help hot sets and single-key throughput, but hits hardware limits. A **single shard** does not become distributed merely by adding memory.

### 6.2. Scale-Out

Adding shards/partitions/nodes to split data and load. It increases total storage and aggregate QPS **if keys are evenly distributed** and requests can route directly to the target shard. Costs include:

- Rebalance/migration overhead and elevated latency during data movement.
- Additional network/proxy/metadata hops.
- Cross-shard queries/transactions and fan-out overhead.
- Uneven key distributions where a hot shard remains slow.
- Resource consumption from replication or index fan-out.

### 6.3. Choosing the Right Partition/Shard Key

| Key | Typical Outcome | Assessment |
|---|---|---|
| Monotonically increasing `created_at` | New writes land on the same range/shard | Prone to creating a **write hotspot** |
| `tenant_id` with a “mega-tenant” | One tenant dominates total load | Skewed data and traffic |
| High-cardinality `hash(user_id)` | Evenly distributes point reads/writes | Unfavorable for time-range queries |
| `tenant_id + bucket/hash` | Mitigates hot tenants when queries include buckets | Increases fan-out for aggregations |
| Random/ULID `order_id` with verified spread | Effective for ID lookups | Queries by user require a secondary index |
| `product_id` for flash-sale inventory | One extremely hot key, hard to scale horizontally | Needs business-layer serialization or partitioned reservations |

**Hashing does not eliminate a hot key**: millions of requests targeting **the exact same key** still route to the same shard. That must be handled via caching architecture, aggregation, admission control, or safe logical key splitting.

### 6.4. Read Replicas Are Not Shards

- **Shard:** partitions the **dataset** and distributes workload; expands storage capacity and handleable keyspace.
- **Read replica:** holds a copy of data and serves reads when supported by the architecture; does not increase primary write capacity.
- **HA standby replica:** exists only for failover and **does not necessarily serve reads**.

Never conflate these three concepts and claim “adding 3 replicas = 4x faster writes.”

## 7. Tair (Redis OSS-Compatible): Fast Cache and Consistency Boundaries

### 7.1. Tair Architectures

According to 2026 Tair documentation, the service provides **standard**, **cluster**, and **read/write splitting** topologies depending on edition/mode:

| Architecture | Data Path | Goal | Risks to Manage |
|---|---|---|---|
| **Standard master-replica** | Primary serves reads/writes; HA replica is standby | General caching/sessions, HA failover | Single-shard limit, async replica lag |
| **Cluster** | Keys distributed across multiple shards, each with master/replica | Scale capacity and aggregate QPS | Hot keys, cross-slot multi-key ops, rebalance |
| **Read/write splitting** | Primary receives writes; read replicas can serve reads | Read-heavy workloads | Stale replica reads, proxy/routing overhead, lag |
| **Proxy mode** | Clients route to shards via proxies | Simpler client config, proxy features | Extra hop/overhead, proxy capacity limits |
| **Direct connection** | Cluster-aware client connects directly to shards | Fewer proxy hops | Client must handle topology/MOVED/ASK |

**Practical distinction:** in default standard HA or cluster HA deployments, **the replica exists solely for failover** and does not serve reads automatically. Only when **read/write splitting** is enabled and supported by the edition/mode do read replicas handle read traffic. Never guess behavior just from the word “replica.”

### 7.2. Tair Replication Is Asynchronous by Default

Alibaba Cloud documentation (**March 30, 2026**) notes that the primary **acknowledges writes first** and then replicates to secondaries **asynchronously**. Secondaries can lag behind and are eventually consistent. If failover happens before replication completes, writes already ACKed on the primary **may be missing on the newly promoted replica** depending on lag and state.

~~~mermaid
sequenceDiagram
  participant App
  participant Primary as Tair primary
  participant Replica as Tair replica
  App->>Primary: SET cart:u1 = version8
  Primary-->>App: OK
  Note over Primary,Replica: Async replication not yet complete
  App->>Replica: GET cart:u1 (when read splitting is enabled)
  Replica-->>App: version7 (stale)
  Primary-->>Replica: Replicate version8
  App->>Replica: GET cart:u1
  Replica-->>App: version8
~~~

Never rely on a Tair HA replica **as if it provided synchronous quorum commit** to guarantee correctness for **monetary balances or inventory counts**. When business decisions cannot be wrong, place the **authoritative source of truth** in a store with appropriate transactions or conditional writes (such as RDS or Tablestore within its documented scope), and use Tair as a cache/hot-read layer.

### 7.3. Hot Keys and Big Keys

- **Hot key:** a flash-sale item key `stock:sku-999` receives tens of thousands of GET/DECR calls per second.
- **Big key:** a single hash/list holding millions of fields/items, causing **blocking, serialization spikes, network saturation, or eviction**.
- **Cache breakdown:** a hot key expires, causing concurrent misses to hit RDS simultaneously.
- **Cache penetration:** repeated queries for nonexistent keys bypass the cache.
- **Cache avalanche:** many keys expire simultaneously or an instance fails, causing mass misses.

Remediation: proper key design, TTL jitter, request coalescing/single-flight, small local caches, prewarming, sensible negative caching, circuit breakers, rate limiting, and distributed admission control. **Do not blindly add more shards** if a single key carries the entire load.

### 7.4. Tair Is Not a Default Replacement for Transactional Databases

Redis offers single-node/shard atomic primitives such as `INCR`, `SET NX`, and Lua scripts within Redis Cluster constraints. However:

1. In-memory atomicity on a single primary does not automatically mean **durable across failover**.
2. Lua and multi-key operations are restricted to the **same hash slot** in cluster mode.
3. Redis-based distributed locks can expire while an old worker is still running; **fencing tokens** are needed for downstream correctness.
4. Do not treat TTL as a business data retention guarantee.
5. Memory/replica cost and eviction behavior must be actively monitored.

### 7.5. Safe Tair/Redis Observation Commands

~~~bash
# Use LAB/private endpoints only; LAB_REDIS_HOST must be configured beforehand.
# For example, load REDISCLI_AUTH securely from a secret provider when auth is required.
# Never embed passwords on the command line or in public documentation.
redis-cli -h "$LAB_REDIS_HOST" -p "${LAB_REDIS_PORT:-6379}" --tls PING
redis-cli -h "$LAB_REDIS_HOST" -p "${LAB_REDIS_PORT:-6379}" --tls INFO replication
redis-cli -h "$LAB_REDIS_HOST" -p "${LAB_REDIS_PORT:-6379}" --tls INFO stats
redis-cli -h "$LAB_REDIS_HOST" -p "${LAB_REDIS_PORT:-6379}" --tls INFO memory

# INFO inspects counters, role, and replication; it is not a chaos test.
# Run only when TLS/ACL policies allow. Never run FLUSHALL or KEYS *.
~~~

Exact Tair/Redis endpoints, TLS, auth, permitted `INFO` commands, and CLI versions depend on the product configuration; in **production, use read-only Console views** if operational policy restricts CLI access.

## 8. ApsaraDB for MongoDB: Consistency Is a Per-Operation Choice

A MongoDB replica set has a **primary**, **secondaries**, **write concern**, **read concern**, **read preference**, and **sessions**. These concepts interact closely, yet each controls a different aspect.

### 8.1. Read Preference

| Mode | Read Route | Trade-off |
|---|---|---|
| `primary` | Primary (default) | Fresher data, primary carries read load |
| `primaryPreferred` | Primary, falling back to secondary | During failover, reads may return stale data |
| `secondary` | Secondaries only | Scales reads, may be stale and fail if no secondary is available |
| `secondaryPreferred` | Secondary, falling back to primary | Lower local latency/load offloading, but stale |
| `nearest` | Lowest network-latency node | Lower RTT, does not guarantee latest writes |

**Read preference** chooses where to read; **read concern** defines consistency and durability visibility. Switching read preference to `primary` alone **is not enough** to guarantee linearizable reads across all concerns and failovers.

### 8.2. Read Concern

| Read Concern | Key Semantics |
|---|---|
| `local` | Returns the node's local data; may return uncommitted/unreplicated data subject to later rollback |
| `available` | Prioritizes availability in certain topologies; may return orphaned documents |
| `majority` | Returns only data acknowledged by a majority; protects against rollback, though not automatically linearizable |
| `linearizable` | Strongest real-time read on the **primary**; enforces quorum checks and adds latency |
| `snapshot` | Point-in-time consistent snapshot within supported transactions/operations |

Alibaba Cloud recommends pairing **linearizable with an appropriate `maxTimeMS`** to prevent reads from hanging if quorum is lost.

### 8.3. Write Concern

| Write Concern | When Does It ACK? | Trade-off |
|---|---|---|
| `w:1` | Primary ACKs after write per semantics | Low latency, risk of rollback on primary failover |
| `w:"majority"` | Waits for majority acknowledgments | Reduces risk of losing ACKed writes, higher latency |
| `j:true` | Waits for journal commit per conditions | Increases durability with write overhead |
| `wtimeoutMS` | Time limit waiting for the requested ACK level | Timeout **does not prove the write failed to commit** |

Java drivers/CLIs should configure `readConcern`, `readPreference`, and `writeConcern` per business operation; **do not apply one setting uniformly to every collection** when the system mixes logging and payments.

### 8.4. Combining Settings for Read-Your-Writes

When a flow must observe data just written:

1. Write to the primary using the chosen **writeConcern**.
2. Use a **causally consistent session** or read from **primary** under documented conditions.
3. Choose **readConcern majority** with causal sessions and majority writes to preserve causal guarantees per documentation.
4. When strict real-time primary reads are required, use **linearizable readConcern** with a bounded deadline.
5. Never read with `secondaryPreferred`, observe an old email, and conclude MongoDB “lost” the write.

### 8.5. Read-Only MongoDB Query Example

~~~javascript
// Run against a LAB database, read-only. Avoid printing credentials or PII.
db.runCommand({ hello: 1 });
db.orders.find({ customerId: "demo-u1" }).limit(5);

// Illustrates queries after client readPreference/Concern configuration.
// Do not run rs.reconfig(), stepDown(), or drop() in this exercise.
~~~

### 8.6. Sharded Cluster

An ApsaraDB for MongoDB **sharded cluster** consists of **mongos routers**, **config servers**, and **shards** (each shard is typically a replica set). Adding shards expands storage and aggregate throughput, while `mongos` routes queries using the shard key.

| Shard Key | Advantage | Drawback |
|---|---|---|
| **Range** | Efficient range queries on the key | Write hotspot if key is monotonic |
| **Hashed** | More uniform write distribution | Range queries may fan out |
| **Compound** | Balances multiple query dimensions and spread | More complex schema and indexing |

Poor shard key design causes scatter-gather queries, chunk migrations, and elevated tail latency. **Sharding does not grant free distributed transactions**; cross-shard transactions require engine support and incur corresponding overhead.

## 9. Tablestore: One Table, Different Consistency by Read Path

**Tablestore** is a managed NoSQL service on Alibaba Cloud for **wide tables, time-series, and large-scale metadata**. Across a data table and its secondary/search indexes:

| Query Path | Synchronization | Documented Consistency | Typical Use |
|---|---|---|---|
| **Data table primary-key lookup** | Direct row read by primary key | Refer to operation/table guarantees; avoid confusing with index paths | ID/metadata lookup |
| **Local secondary index (LSI)** | Updated **synchronously** with the data table | **Strong consistency** | Attribute queries sharing the same first partition key |
| **Global secondary index (GSI)** | Synchronized **asynchronously** | **Eventual consistency** | Flexible queries on alternate keys, scalable indexes |
| **Search index** | Asynchronous indexing | **Eventual consistency**, visibility lag applies | Full-text, geo, aggregations, complex filters |
| **Global Table cross-region** | Async replication | **Eventual consistency** with LWW conflict resolution | Low-latency multi-region reads/writes |

### 9.1. Local and Global Secondary Indexes

According to 2026 Tablestore documentation:

- **LSI:** the index's first primary key column **must match the data table's first primary key column**. Table and index writes are synchronous, so index reads provide strong consistency within this scope.
- **GSI:** the index's first primary key column may be a different attribute, but updates propagate asynchronously. Right after writing to the data table, a GSI query **may not yet reflect the update**.
- **Search index:** supports full-text, geo, aggregations, and arbitrary queries, but is **eventual**—never use it to verify a just-committed transaction.
- Secondary indexes add **storage/write amplification** and query cost; strong local indexes carry strict partition key constraints.

~~~mermaid
flowchart LR
  W["PUT order row"] --> BASE["Tablestore data table"]
  BASE -->|"Synchronous"| LSI["Local secondary index: strong"]
  BASE -. "Asynchronous" .-> GSI["Global secondary index: eventual"]
  BASE -. "Index refresh" .-> SEARCH["Search index: eventual"]
  R["Immediate read"] --> BASE
  R --> LSI
  R -. "May not be visible yet" .-> GSI
~~~

### 9.2. Order Index Design Example

Base table: primary key `tenant_id, order_id`. Querying all orders for one tenant sorted by `created_at` can use an **LSI** because the first column remains `tenant_id`. Querying across an entire region by `status` or buyer email may require a **GSI or search index**, accepting freshness lag or routing back to the base table.

**Never require a GSI to reflect a write immediately after ACK** when instant consistency is mandatory. After creating an order, the API can return the **order ID** so the detail view queries the **base table directly by primary key**, rather than relying on an unrefreshed search index.

### 9.3. SQL Mapping Consistency

Tablestore supports SQL mapping with a consistency setting. According to 2026 documentation, setting `strong` prevents the SQL engine from **selecting search indexes** because search indexes are eventual. That can alter execution plans, raise latency, or preclude certain query shapes.

**Enabling `strong` is not a free toggle for all queries.** You must evaluate **index availability, query patterns, and cost**.

## 10. Lindorm: Configuring Tables for Strong or Eventual Consistency

**Lindorm** is a managed multi-model NoSQL database suited for **wide tables, time-series, search, and large-scale data**. In a **multi-zone** Lindorm wide-table deployment, 2026 documentation distinguishes:

- **Strong consistency:** reads and writes go through the **primary partition**; replicas synchronize via consensus. Provides read-after-write within its documented guarantees; primary failover incurs promotion time.
- **Eventual consistency:** reads and writes may hit primary/secondary partitions; cross-zone synchronization is asynchronous, so data can lag briefly. Enables serving reads from a closer zone to lower latency and improve availability.
- Consistency settings are defined in **table attributes** and must be verified against the exact engine, version, and multi-zone mode.

Documentation notes that **new tables default to eventual** in the described cross-zone scenario, but do not assume every Lindorm single-zone setup, table, or secondary index behaves identically. Certain secondary indexes, `Increment`/`CheckAndPut` operations, or index mutations **require strong mode**.

### 10.1. Read Routing Illustration

~~~mermaid
flowchart TD
  CL["App in Zone B"] --> RULE{"Table consistency?"}
  RULE -->|"Strong"| PRI["Route to primary partition in Zone A"]
  RULE -->|"Eventual"| LOC["Read nearest local partition in Zone B"]
  PRI --> ACK["Read latest committed per guarantee"]
  LOC --> STALE["Temporarily stale possible due to async replication"]
  PRI -. "Consensus sync" .-> LOC
~~~

### 10.2. Prechecks Before Changing Consistency

Lindorm SQL exposes attributes such as `CONSISTENCY` or `CONSISTENCY_TYPE` depending on the engine and API. Before changing it:

1. Verify the exact **LindormTable version/SQL dialect** and multi-zone mode.
2. Inventory existing secondary indexes, constraints, and mutation features.
3. Review **supported state transitions**; once indexes exist, certain transitions (such as reverting from strong back to eventual) may be unsupported.
4. Evaluate latency impacts from primary/quorum routing, p99 changes, and zone-failure availability.
5. Test on staging; never run `ALTER TABLE` on production solely to experiment with consistency.

Reading `strong`/`eventual` in Lindorm documentation **cannot be equated one-to-one** with MongoDB `readConcern` or Tair read replicas; they use distinct protocols and guarantees.

## 11. Multi-Region: Closer to Clients, With Conflict Resolution Required

According to the **Tablestore Global Table** guide (**October 9, 2026**), data tables can replicate across supported regions. Regional replicas use **asynchronous replication** and **eventual consistency**. Modes:

| Mode | Where Writes Happen | Use Case |
|---|---|---|
| **Active-passive** | Single primary region; secondaries read-only except on switchover | Disaster recovery (DR) and read scaling |
| **Active-active** | Multiple regions accept writes | Geo-local writes, requiring a conflict policy |

Documentation states that concurrent writes are resolved via **Last Write Wins (LWW)** based on system version/timestamp semantics, meaning one write can overwrite another. **LWW is not business-level merging** and cannot automatically preserve monetary balances, inventory counters, or cross-row constraints.

~~~mermaid
sequenceDiagram
  participant A as Region A
  participant B as Region B
  participant R as Global Table replicator
  A->>A: Write profile.v = 10
  B->>B: Write profile.v = 11 concurrently
  A->>R: Async replicate 10
  B->>R: Async replicate 11
  R-->>A: Conflict resolution LWW
  R-->>B: Conflict resolution LWW
  Note over A,B: Converges, but one update may be lost
~~~

### 11.1. Designing to Avoid Lost Updates

- Use a **single writer per business entity** (user/tenant/order) whenever strict correctness is needed.
- If multi-writer is genuinely necessary, apply **merge rules/CRDTs/operation logs** where supported by business logic.
- Use **version/ETag/optimistic concurrency** to detect conflicts rather than letting “last writer” silently erase prior updates.
- Clearly indicate potentially stale state in the UI.
- Configure **RPO/RTO and replication lag alerts**; never claim “Global Table always syncs under X ms” when documentation makes no such SLA guarantee.
- Verify **regional availability and data residency**: Global Table supports only listed regions and does not automatically enable arbitrary cross-border replication.

### 11.2. Geographic Read Routing

Sending requests to the region nearest the client reduces **network RTT**, but increases **staleness** if that region is an unsynchronized replica. For checkout flows, route to the **authoritative writer** or build proper reconciliation. For user profiles or catalogs, a few seconds of staleness may be acceptable if clearly handled in the UI and business rules.

## 12. Search/Index Is a Read Model, Not the Source of Truth

A **search index** supporting full-text and complex filters is typically built from source data via an asynchronous pipeline. Consequently:

- A successful PUT on the object/row **does not guarantee immediate visibility in search queries**.
- Search may omit a newly created item, still return a deleted item, or display an outdated version.
- When a user clicks a search result, fetch details from the **primary data store** if correctness or authorization depends on current state.
- Never use **search result counts** as authoritative accounting or checkout numbers.
- Verify permissions against the **authoritative source** whenever accessing sensitive data; a stale search index may retain records whose access permissions were already revoked.

**Materialized views and search indexes differ from transactional records.** Separate the **command model** (authoritative writes) from the **query model** (fast eventual reads) using events, outbox, or CDC with monitoring.

## 13. Product Comparison Table by *Read/Write Path*

| Alibaba Cloud Product/Path | Key Consistency Behavior | Latency Profile | Primary Scale Mechanism | Key Limitations |
|---|---|---|---|---|
| **Tair standard primary** | Primary read/write, async HA replica | In-memory low latency, per-node bound | Scale up, switch to cluster when needed | Single shard, hot keys, failover |
| **Tair read replicas** | Eventual relative to master | Read scaling, reduces primary pressure | Add read replicas | Replication lag, stale reads |
| **Tair cluster** | Primary per shard, async HA | High aggregate QPS when keys are balanced | Add shards | Cross-slot ops, proxy/direct routing, hot shards |
| **MongoDB primary + majority** | Tunable read/write concerns; linearizable primary reads | Depends on quorum and query | Replica set + indexes | `majority` is not automatically `linearizable` |
| **MongoDB secondary read** | Potentially stale | Read distribution / geographic proximity | Read replicas | Ordering nuances, replication lag |
| **MongoDB sharded** | Per operation + shard concerns | Targeted queries faster than scatter-gather | Add shards / `mongos` | Shard key design and cross-shard overhead |
| **Tablestore local index** | **Strong** with synchronous index updates | Low-latency indexed key reads | Partitions / capacity | First PK column must match base partition key |
| **Tablestore global index** | **Eventual**, async index updates | Queries across alternate dimensions | Index storage / partitions | Visibility lag |
| **Tablestore search index** | **Eventual** | Full-text / geo / aggregations | Index shards / capacity | Updates lag behind base table |
| **Tablestore Global Table** | **Eventual cross-region**, LWW | Geo-local reads/writes | Regional replicas | Lost update risk, region restrictions |
| **Lindorm strong table** | Primary route + consensus | Read-after-write within mode scope | Partitions / compute nodes | Primary routing, failover transition delay |
| **Lindorm eventual table** | Near replica, async cross-zone | Potentially lower RTT | Cross-zone reads/writes | Staleness and index/mutation restrictions |

This is a **reference guide**, not a benchmark or edition SLA contract. Relational services such as **RDS MySQL/PolarDB** remain strong candidates for the **transactional source of truth** when unique constraints, foreign keys, or serializable semantics exceed NoSQL primitives.

## 14. Case Study: Fast Product Catalog vs. Accurate Inventory

An e-commerce platform has two seemingly similar needs:

1. The catalog page displays **reference prices, images, and descriptions** at 25,000 GET/s during peak hours.
2. The checkout flow must check and **reserve one unit of inventory** during a flash sale, potentially handling 5,000 checkout attempts/s on a single SKU.

These two flows have fundamentally different correctness contracts:

| Workload | Acceptable Staleness | Recommended Read/Write Store |
|---|---|---|
| **Catalog listing** | A few seconds if disclosed | Tair cache, search index, query model |
| **Product detail** | Brief, with version/TTL | Cache-aside; fallback to RDS/Tablestore detail as needed |
| **Inventory reservation** | **Zero oversell allowed** | Conditional write or transaction on authoritative store |
| **Order confirmation** | Read-your-writes for the newly created order | Read primary or authoritative row by key |
| **Product search** | Index lag within SLO bounds | Eventual search index, validate details at source |
| **User session** | Session loss tolerance per policy | Tair with appropriate expiration/backup |
| **Financial balance** | Zero staleness for charging decisions | Ledger/transactional DB; never use cache as ledger |

**Lightweight Command–Query Segregation (CQRS) architecture:**

~~~mermaid
flowchart LR
  SHOP["User web / mobile"] --> API["ECS/SAE/ACK API"]
  API -->|"Fast GET catalog"| TAIR["Tair cached products"]
  API -->|"Stock reservation / orders"| RDS["RDS/PolarDB authoritative"]
  API -->|"Read order detail"| BASE["Tablestore base row, or RDS"]
  RDS -. "Outbox / CDC" .-> EV["EventBridge / Message Queue"]
  EV --> UP["Cache invalidation/update projection"]
  UP --> TAIR
  EV --> IDX["Tablestore search index / search service"]
  SHOP -->|"Search/list"| IDX
  RDS --> PAY["Payment/outbox reconciler"]
~~~

**Core decision:** product lists may be slightly stale; **inventory reservations and payments** must execute against a store offering suitable atomicity/conditional consistency. Caches and search indexes exist to speed up reads—never to make final “in-stock” guarantees.

### 14.1. Authoritative SQL Example to Prevent Overselling

On **RDS MySQL** (or an equivalent transactional RDBMS), inside a controlled transaction:

~~~sql
-- Use only in a writable test environment.
-- Check affected_rows; if 0, the item is out of stock or SKU does not exist.
UPDATE inventory
SET available = available - 1
WHERE sku_id = 'sku-lab-001'
  AND available >= 1;
~~~

A conditional `UPDATE` executes atomically within an RDBMS transaction, preventing two concurrent checkouts from driving inventory negative. However, **complete order placement** also requires `order_id` idempotency, unique constraints, and payment reconciliation. Do not deploy this statement directly to production without analyzing lock contention, timeouts, and payment flows.

### 14.2. MongoDB Single-Document Atomic Update

MongoDB provides atomicity for operations on a **single document** under supported models. **Reference snippet only—do not run blindly in production**:

~~~javascript
// LAB sample; requires appropriate shard key and unique semantics.
const reservation = db.inventory.findOneAndUpdate(
  { sku: "sku-lab-001", available: { $gte: 1 } },
  { $inc: { available: -1 } },
  {
    returnDocument: "after",
    writeConcern: { w: "majority", wtimeout: 5000 }
  }
);
// If no document matched, handle OutOfStock.
// Idempotency and order fulfillment logic must live at the application layer.
~~~

**Note:** driver/shell options, transactions, sharding behavior, and write concern must be verified against your **exact MongoDB version and client**. After a request timeout, **never assume the operation did not commit**; query using an idempotency key before retrying.

## 15. Cache-Aside: Fast, Yet Consistency Is Not Automatic

### 15.1. Standard Read Path

~~~mermaid
sequenceDiagram
  participant App
  participant Cache as Tair
  participant DB as RDS authoritative
  App->>Cache: GET catalog:sku123
  alt Hit
    Cache-->>App: JSON value + version
  else Miss
    Cache-->>App: nil
    App->>DB: SELECT product WHERE id=sku123
    DB-->>App: row (version=8)
    App->>Cache: SETEX catalog:sku123 TTL 60 value-v8
  end
  App-->>App: Return catalog
~~~

**Hit rate**:

\[
H=\frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}
\]

If every cache miss triggers one DB read, DB read rate approximates:

\[
Q_{\mathrm{DB,read}} \approx Q_{\mathrm{reads}}\times(1-H)
\]

Example at **20,000 reads/s**:

| Hit Rate | Cache Misses/s | Estimated DB Reads/s |
|---|---:|---:|
| 90% | 2,000 | 2,000 |
| 95% | 1,000 | 1,000 |
| 99% | 200 | 200 |

**Raising hit rate from 95% to 99% cuts backend reads by 80%** in this one-miss-one-read model, but never inflate TTL arbitrarily on data with strict freshness requirements.

### 15.2. Write DB First, Invalidate Afterward

Common pattern:

1. App updates **RDS** inside a transaction.
2. DB commits.
3. App issues **DEL on the cache key** or publishes an **invalidation event**.
4. Subsequent read hits a **cache miss** and fetches fresh DB data.

**Important:** if step 3 fails, cached data remains stale until TTL expires. When guaranteed post-commit event emission is needed, use a **transactional outbox** or CDC with retries and monitoring; never assume DB commit plus cache `DEL` form a single distributed transaction.

### 15.3. Cache-Aside Race Condition

Two concurrent requests can interleave:

~~~mermaid
sequenceDiagram
  participant Reader
  participant DB
  participant Writer
  participant Tair
  Reader->>Tair: GET product (miss)
  Reader->>DB: SELECT version 7
  DB-->>Reader: v7
  Writer->>DB: UPDATE product version 8; COMMIT
  Writer->>Tair: DEL product
  Reader->>Tair: SETEX product = v7
  Note over Tair: Cache ends up storing old version even though DB is v8
~~~

**Deleting cache after commit does not eliminate this race.** Techniques to reduce exposure:

- Short TTL + jitter, allowing bounded staleness within SLA.
- **Versioned cache keys** such as `catalog:sku123:v8` paired with an authoritative version pointer.
- Atomic conditional update/CAS where the store and data model support it.
- Delayed re-invalidation (**only a mitigation**, not an absolute guarantee).
- Route read-after-write directly to the **source of truth** rather than relying on cache.
- Attach a **monotonic version** to invalidation events so older consumers cannot overwrite newer projections.

### 15.4. Cache Stampede and Negative Caching

If a hot key expires while receiving 2,000 requests/s, all callers may hit the DB at once. Mitigations:

- **Single-flight/request coalescing:** allow only one worker to load the source per key over a short interval.
- **Soft TTL + stale-while-revalidate:** serve bounded stale data while refreshing asynchronously.
- **TTL jitter:** prevent synchronized avalanche expirations.
- **Negative caching:** briefly cache “not found” results to block penetration attacks/queries.
- **Rate limits/queues:** shield the origin database from overload.
- **Hot-key prewarming:** populate popular keys before major campaigns.

Never negative-cache newly created entities for long windows, or users creating a new item will fail to find it right away.

## 16. Read-Your-Writes Across Cache, Index, and Replica Layers

A common UI requirement: after updating a shipping address, the user must immediately see the updated value on refresh.

**Option A — Read primary:** after a write returns an authoritative ID/version, route subsequent reads for that session to the primary/base row. Simple, though it increases primary load.

**Option B — Session version token:** API returns `version=42`; reads from replicas/indexes are accepted only if `observedVersion >= 42`, otherwise fall back to primary or wait up to a strict deadline.

**Option C — Optimistic UI:** display the user-submitted value with a “syncing” indicator and reconcile once backend confirms. Suitable only for non-critical data, never for payment confirmation.

**Option D — Causally consistent session:** in MongoDB, use sessions paired with matching read/write concerns to enforce causal order.

~~~text
POST /profiles/u7
  Request:  { "displayName": "Minh", "expectedVersion": 41 }
  Response: { "version": 42, "status": "accepted" }

GET /profiles/u7
  Header: X-Min-Data-Version: 42

  If read replica reports version < 42:
    - retry authoritative read; OR
    - bounded wait then return explicit "not yet synchronized";
    - NEVER silently claim version 41 is current if contract forbids it.
~~~

This illustrates an **application-defined protocol**, not a built-in Tair or Tablestore HTTP feature. To supply genuinely monotonic versions, generate versions **atomically at the origin**—never trust unsynchronized client timestamps that can reorder writes.

## 17. Hot Partitions, Hot Keys, and Fan-Out: Why Adding Shards May Not Speed Up Queries

### 17.1. Data Skew Example

Suppose a MongoDB sharded cluster has **8 shards** handling 40,000 writes/s total. Evenly spread, each shard averages 5,000 writes/s. However, if 70% of traffic belongs to a single `tenant_id` and the shard key is `tenant_id`, that “mega-tenant” shard absorbs **28,000 writes/s** while the other seven share 12,000 writes/s.

**Scaling to 16 shards will not spread out a single tenant key** as long as routing pins that tenant to one shard. You must revisit **shard key cardinality, hash buckets, subpartitioning, data placement**, and transaction scope.

### 17.2. Designing for Hot SKUs

For flash-sale SKUs, 10,000 checkouts/s hitting a single inventory key require explicit concurrency control:

- **Serialize reservations via a per-SKU queue** and commit reservations sequentially.
- **Partitioned quota allocation** (pre-allocated quotas per region/worker) bounded so total allocated stock never exceeds authoritative stock, with reconciliation of unused quotas.
- **Pre-checkout rate limiting** returning an explicit queued state.
- **Atomic decrement/conditional updates** on the authoritative datastore when throughput permits.
- Never use **blind cache decrements** synced asynchronously to DB if overselling is prohibited.

### 17.3. Fan-Out Queries and Index Cost

A MongoDB query supplying the full shard key routes directly; omitting it causes **scatter-gather**. A Tablestore search query may hit multiple index shards. Every fan-out query introduces:

- Higher aggregate I/O.
- Overall p99 bounded by the slowest shard.
- Extra CPU/merge work at the router/proxy layer.
- No cross-shard snapshot guarantee unless supported transactional semantics are used.

Model query patterns before finalizing shard keys and secondary indexes; never add a new index whenever a query slows down without calculating **write/index amplification**.

## 18. Estimating Capacity, Replication Lag, and Cost

### 18.1. Logical Workload Sizing

Assumptions:

- 30,000 catalog reads/s at peak.
- 96% cache hit ratio.
- 3,000 inventory writes/s.
- Average backend primary read takes 3 ms; write takes 5 ms.
- Each write updates an asynchronous GSI or search projection.

Derivation:

\[
Q_{\mathrm{DB,reads}}=30000(1-0.96)=1200\ \mathrm{reads/s}
\]

\[
Q_{\mathrm{DB,writes}}=3000\ \mathrm{writes/s}
\]

Total backend operations equal **at least ~4,200/s** in this simplified model, before retries, secondary indexes, replication, dashboards, checkout DB reads/writes, and multi-row misses. **Index/write amplification** can make physical operations much higher.

If one partition receives 60% of writes, it handles 1,800 writes/s even though an 8-partition average looks like 375 writes/s. Always benchmark **max per-partition QPS** and distribution rather than dividing aggregate capacity evenly for sign-off.

### 18.2. Two Views of Replication Lag

- **Time lag:** milliseconds or seconds between the last committed source update and replica application.
- **Operation lag:** number of log entries or bytes the replica still has left to replay.

A system showing **200 ms** lag under light load might represent just 20 changes, whereas at 50,000 writes/s it represents roughly **10,000 unapplied writes** on the replica (depending on rate and measurement semantics). Conversely, small operation lag still requires checking clock skew and metric definitions.

### 18.3. Bounded Staleness SLOs

An application SLA might state:

- 99.9% of catalog cache reads are no more than **5 seconds stale**.
- 99.99% of post-write order detail reads see the **new version**.
- Inventory reservations allow **zero overselling** across all approved concurrency tests.
- Multi-region profiles display “syncing” if replica lag exceeds **2 seconds**.
- In-region GET catalog p99 latency stays below **100 ms**.

To measure staleness, persist **origin commit timestamps/versions** and compare against returned versions. Never treat unsynchronized client clocks as absolute proof of stale duration.

### 18.4. What Do Stronger Choices Cost?

| Trade-off | Potential Impact |
|---|---|
| Reading primary instead of replica | Higher primary CPU/QPS, potential cross-region traffic |
| Majority/quorum writes | Extra ACK waits, reduced availability/throughput without quorum |
| Strong local index | Writes must sync the index; partition key constraints apply |
| Eventual GSI/search | Query flexibility at the cost of index lag and storage fees |
| Cross-region active-active | Lower local write latency, complex conflict/data reconciliation |
| Additional Tair replicas | Read scaling where supported, higher memory/instance charges |
| Additional MongoDB shards | Larger data/QPS capacity, added router/config/replica costs |
| Additional Lindorm partitions | Higher parallelism, compaction/rebalance and storage overhead |

**There is no one-way equation saying “higher consistency = higher cost” for every call.** The right metric is **end-to-end TCO** that satisfies correctness and latency requirements for the target workload.

## 19. Testing Consistency: Measure Behavior, Do Not Guess From Docs

### 19.1. Read-After-Write Protocol

Use a **lab instance/data namespace**—never run destructive probes on production. Protocol:

1. Client A writes key `demo:consistency:u42`, recording the version and server timestamp if available.
2. Wait for write ACK and log request ID/response metadata.
3. Client B reads via **primary path**, **secondary path**, **index path**, and **remote region** as applicable.
4. Record observed version, source path, read start/end times, and retry count.
5. Repeat across varied concurrency and keys, including before/during/after index rebuilds.
6. Compute stale rate and p50/p95/p99 latency **broken down per read path**.

**Never lump primary reads and replica reads into one combined histogram** and declare a product “consistent on average.”

### 19.2. Synthetic Observation Example

~~~json
{
  "testId": "consistency-lab-2026-11",
  "key": "demo:consistency:u42",
  "committedVersion": 42,
  "readObservations": [
    {"path": "primary", "version": 42, "latencyMs": 4},
    {"path": "read-replica", "version": 41, "latencyMs": 3},
    {"path": "global-index", "version": 41, "latencyMs": 8},
    {"path": "read-replica", "version": 42, "latencyMs": 4}
  ]
}
~~~

This is **not official output from an Alibaba Cloud API**—it is simply an analysis schema for learners. Observing a stale first read on a replica does not mean the origin write was lost; global-index staleness is expected under asynchronous indexing.

### 19.3. Computing Staleness Ratio

\[
S=\frac{\text{reads returning a version lower than the required committed version}}
{\text{total reads requiring that version}}
\]

For example, 150 stale reads out of 10,000 eligible reads equals **1.5%**. Always segment this metric by **read path, request settings, deadline, and version source**. An intentional historical read returning an older snapshot should not be counted as a staleness error.

### 19.4. Failover Testing Requires Explicit Approval

Scenarios to tabletop first:

- Tair primary ACKs a `SET` before the replica receives it, and failover triggers.
- MongoDB primary loses quorum; `majority`/`linearizable` readConcerns react accordingly.
- Lindorm strong-mode table loses its primary zone; promotion temporarily pauses certain requests.
- Tablestore Global Table active-active receives concurrent writes to the same row in two regions.
- Search index lags behind; a newly created product does not appear immediately after base commit.

**Never execute `FAILOVER`, `CLUSTER FAILOVER`, `rs.stepDown()`, network splits, or replica deletions on shared production.** Real chaos testing requires an isolated lab, backups, approved quota/budget, operational sign-off, and a verified restore plan.

## 20. Benchmarking: Results Depend on Workload, Data Shape, and Topology

### 20.1. Benchmark Matrix

| Dimension | Cases to Measure |
|---|---|
| Client location | Same VPC/zone, cross-zone, cross-region |
| Path | Primary, read replica, LSI, GSI, search index |
| Operation | Point GET, SET/PUT, conditional update, range query, scan |
| Data | Small 1 KiB, medium 16 KiB, large 128 KiB, hot vs. cold |
| Key distribution | Uniform, Zipf/hotspot, monotonic timestamp, single hot tenant |
| Load | 10%, 50%, 80%, 95%, 110% of estimated capacity |
| Consistency | Default vs. majority/strong/linearizable where supported |
| Failure | Node failover, network delay/partition (lab only) |
| Index | No index, LSI/GSI, search index, rebuild/refresh |
| Metrics | p50/p95/p99, errors/retries, throughput, lag, CPU/IO, CU/cost |

### 20.2. RPS and Output Size Alone Are Incomplete

A MongoDB indexed point lookup and a distributed aggregation returning the same 1 KiB payload have vastly different CPU and I/O costs. A 1 KiB Tair `GET` differs drastically from a 10 MB `HGETALL`. A Tablestore `GetRow` differs from a search query over billions of rows. Always record **payload size, selectivity, index shape, key distribution, and concurrency**.

### 20.3. Step-by-Step Benchmark Execution

1. **Warm-up** and verify dataset counts/integrity.
2. **Baseline** at low throughput to measure unloaded latency and network RTT.
3. **Ramp** concurrency while recording throughput, error rate, and p99.
4. **Sustained soak** to expose memory pressure, compaction, GC, or eviction.
5. **Hotspot phase** introducing skewed keys; monitor max per-shard CPU.
6. **Consistency phase** writing tracked versions and verifying each read path.
7. **Recovery phase** in an authorized lab, recording RPO, RTO, and replication lag.
8. **Cost audit** across metered resources to evaluate scaling efficiency.

Never mix benchmark numbers across **different regions, instance classes, or query shapes** without proper normalization.

## 21. Alibaba Cloud Monitoring: Track Freshness Alongside Latency

| Product | Key Metrics & Observability |
|---|---|
| **Tair** | QPS, hit/miss, evictions, expired keys, memory, per-shard CPU, network bandwidth, slow commands, hot/large keys, replication lag where supported |
| **ApsaraDB for MongoDB** | Read/write ops, replication lag, elections, connections, cache usage, storage IOPS, slow queries, per-shard/`mongos` CPU |
| **Tablestore** | Read/write operations, capacity/throughput, per-table errors, throttling, hot partitions, index sync behavior, storage/index fees |
| **Lindorm** | Per-region-server QPS/RT, compaction, WAL, cross-zone replica status/consistency mode, hot partitions |
| **Application** | p95/p99, 429/5xx, stale version ratio, cache hit rate, retry amplification, distributed tracing |
| **Infrastructure** | VPC RTT, packet drops, NAT/proxy queues, EBS/ESSD latency, regional reachability |
| **Cost** | Instances/shards/read replicas, storage/index, cross-zone/region transfer, backups, SLS/ARMS |

Integrate **CloudMonitor**, product consoles, **Simple Log Service (SLS)**, and **Application Real-Time Monitoring Service (ARMS)** according to edition capabilities. When index lag crosses thresholds, alerts should distinguish whether **the primary write succeeded** or **the projection is lagging**—avoid auto-retrying writes in ways that duplicate business actions.

### 21.1. Suggested Alerts

- Cache hit ratio drops below same-hour baseline while DB CPU climbs.
- Tair hot keys/evictions rise; one shard hits saturation ahead of others.
- Mongo replication lag spikes or unexpected elections occur.
- Tablestore GSI/search index updates lag past the freshness SLO.
- Lindorm strong-table read p99 spikes during zone failover.
- Application stale ratio exceeds budget; p99/5xx climbs despite low aggregate DB CPU.
- Cross-region Global Table conflicts rise or replication RPO exceeds targets.
- Shard/index/storage spending grows while effective throughput stays flat.

Set thresholds from your project's **measured baseline and SLOs**, rather than asserting every workload needs p99 < 10 ms or staleness < 100 ms.

## 22. Authorization, Security, and Backup Cannot Be Separated From Consistency

**NoSQL consistency does not enforce access control.** If an asynchronous index still holds a record whose permissions were already revoked, an authorized query against that stale index could surface restricted data. Therefore:

- Place services on **VPC/private endpoints** with tight security groups, restricting public Internet exposure.
- Use **RAM roles/STS**, database ACLs/credentials, and TLS; never hardcode AccessKeys.
- Separate permissions for instance administration, metric viewing, data reads, and scaling changes.
- For Tair, manage Redis ACLs/auth and restrict dangerous commands and key visibility.
- For MongoDB, configure per-DB/collection roles, TLS, and backup encryption.
- For Tablestore/Lindorm, verify policies across tables, indexes, instances, data residency, and retention.
- With eventual indexes, perform **authorization checks against the authoritative source** when serving sensitive reads.
- Enable ActionTrail, CloudMonitor, and SLS within supported API/data event scopes; do not assume every `GetRow` or Redis `GET` is audited automatically.
- Verify backups/PITR, run restore drills, and test RPO/RTO; HA replicas **never replace backups**.

### 22.1. Replication Does Not Protect Against Bad Writes

If an application mistakenly deletes or corrupts a profile, replication propagates that **erroneous change**. Under multi-region LWW, a valid update may be overwritten during conflict resolution. Maintain **backups, audit logs, and version history or immutable event logs** as business risk dictates.

### 22.2. Sensitive Data in Cache

Key expiration via TTL is **not proof of permanent erasure** from backups, logs, replicas, snapshots, or client caches. PII must align with **data retention policies**, including downstream materialized views and storage lifecycles. Never store **plaintext passwords or payment card details** in Tair merely because keys carry a TTL.

## 23. Cost Models and Total Cost of Ownership (TCO)

### 23.1. Service-Specific Billing Components

| Service | Potentially Billable Dimensions |
|---|---|
| **Tair** | Instance type/memory/capacity, shards, HA/read replicas, throughput/bandwidth, backups, cross-region migration |
| **MongoDB** | Replica set/sharded instances, `mongos`/shard/config nodes, storage/IOPS, backups, network |
| **Tablestore** | Data storage, read/write usage or reserved capacity per instance type, indexes, requests, Global Table replication and traffic |
| **Lindorm** | Compute/storage groups, tables/indexes, multi-zone replicas, backups, query resource groups per edition |
| **Search** | Index/shard storage, indexing, queries, replicas, data pipelines |
| **Shared** | VPC routing, cross-region transfer, CloudMonitor/SLS/ARMS, KMS, backup/DR, operations |

Do not quote a universal USD per million operations rate across all NoSQL services, because billing varies by **edition, resource class, region, storage mode, and current pricing**. Quote exact costs only after selecting concrete SKUs from official pricing tables.

### 23.2. Comparison Equation

\[
TCO =
C_{\mathrm{compute/shards}}
+C_{\mathrm{memory/storage}}
+C_{\mathrm{reads/writes}}
+C_{\mathrm{indexes}}
+C_{\mathrm{replication/network}}
+C_{\mathrm{backup}}
+C_{\mathrm{observability}}
+C_{\mathrm{operations}}
\]

Alongside the bill, reports must capture **data freshness, p99 latency, and correctness constraints**, because a cheaper option that causes overselling or data leaks carries an **unacceptable risk cost**.

### 23.3. Optimizing Without Weakening Correctness

- Cache catalog data with appropriate TTLs and versioning to reduce read units.
- Create only secondary indexes truly needed by queries, accounting for write amplification.
- Choose balanced shard keys to avoid forcing vertical scale-ups on hot shards.
- Offload **read-heavy** traffic to read replicas where staleness is permitted.
- Apply **strong** guarantees selectively where immediate correctness is required, without degrading money/stock operations to eventual purely for p99.
- Move batch jobs and heavy aggregations off synchronous API paths where feasible.
- Audit cross-region traffic and RPO targets before adding remote replicas.
- Apply budget alerts and tags: `owner`, `environment`, `cost-center`, `data-classification`.

## 24. Lab 1 — Selecting Consistency by Business Requirement

**Goal:** choose read/write paths across six use cases without provisioning live databases.

| Use Case | Freshness Tolerance | Correctness Invariant |
|---|---|---|
| Catalog listing | 5 seconds | Must not expose banned products |
| Shopping cart | 1 second, read-your-writes | Must not lose the user's latest edit |
| Inventory reserve | Zero staleness for reservation decisions | No negative inventory |
| Product search | 10 seconds with sync indicator | Index is never the authoritative price source |
| Session token revocation | Near real-time per security SLO | Revoked token must not regain access |
| Global profile preferences | A few seconds | Avoid lost concurrent updates |

### Part A — Complete the Decision Table

| Use Case | Store/Path | Consistency Mode | Latency Target | Fallback |
|---|---|---|---|---|
| Catalog | Tair + source DB | TTL/invalidation | … | Read source on cache miss/stale |
| Cart | Tair or DB per durability needs | Session version/read-your-writes | … | Read authoritative |
| Stock | RDS/Tablestore conditional/transaction | Strong within mutation scope | … | Queue/serialized reservation |
| Search | Tablestore search index | Eventual | … | Fetch details from base row |
| Token revoke | Auth source + cache invalidation | Strict per policy | … | Deny or authoritative check |
| Profile global | Tablestore Global Table | Eventual cross-region/LWW or single-writer | … | Version conflict resolution |

Explain why you **should not put every workload into Tair read/write splitting** solely because average `GET` latency is a few milliseconds.

### Part B — Latency Exercise

Suppose an API makes 10 independent microservice calls, each having a 1% chance of exceeding its latency threshold. Calculate the probability that at least one of the ten calls is slow:

\[
1 - 0.99^{10} \approx 0.0956 \approx 9.56\%
\]

Explain the independence assumption and how fan-out impacts end-to-end request p99.

### Part C — Cache Miss Amplification

At 20,000 catalog reads/s with a 95% hit rate, backend load is roughly **1,000 reads/s**. If the hit rate drops to 80%, backend load becomes **4,000 reads/s**—a **4x** spike. Discuss DB connection pooling, retry bounds, and circuit breakers during a cache outage.

## 25. Lab 2 — Designing Consistency and Scale Tests (Tabletop)

Suppose your test harness collects the following simulated observations:

~~~json
{
  "scenario": "read-after-write-vs-search-index",
  "namespace": "training-only",
  "writeVersion": 105,
  "reads": [
    {"source": "base-row", "version": 105, "latencyMs": 6},
    {"source": "local-secondary-index", "version": 105, "latencyMs": 7},
    {"source": "global-secondary-index", "version": 104, "latencyMs": 5},
    {"source": "search-index", "version": 103, "latencyMs": 21},
    {"source": "global-secondary-index", "version": 105, "latencyMs": 9}
  ]
}
~~~

This is **synthetic training data**, not output from any Alibaba Cloud API. Answer:

1. Which read paths satisfy read-your-writes immediately after writing version 105?
2. Which paths use eventual consistency and may temporarily return version 104 or 103?
3. Does the global index showing a lower latency than the base row on one call mean the global index is always faster?
4. Why must you confirm “the read started after write ACK” before declaring a **linearizability violation**?
5. If the index still lacks version 105 after 5 seconds, should the application wait, query the base row, or display “updating”?
6. Why should an index query never be used to verify whether a customer has already been charged?

### Part B — Partition/Failover Tabletop

Analyze three scenarios:

- **Tair:** Primary ACKs `cart=v20`, replica has not applied it yet, and failover occurs.
- **MongoDB:** `writeConcern: majority`, `readConcern: linearizable`, and quorum is lost.
- **Tablestore Global Table:** Regions A and B concurrently update `profile.city` under LWW.

For each scenario, document the **application response**, acceptable data-loss envelope, retry/idempotency behavior, and recovery mechanism. Never execute chaos tests in production.

### Part C — Read-Only Checklist When Lab Access Is Provided

- Confirm **account, region, endpoint, edition**, and VPC placement.
- Inspect Tair architecture in Console: standard/cluster/read splitting.
- Inspect MongoDB replica set/shards in Console alongside **client configuration** read/write concerns (not just server defaults).
- Inspect Tablestore local/global/search indexes and sync types in Console.
- Inspect Lindorm table consistency **if your role has read access**.
- Check per-shard QPS and p95/p99 in CloudMonitor where supported.
- Inspect Billing usage across instances, shards, storage, indexes, and network transfer, noting pricing dates.

**Do not run cluster reconfigurations, `ALTER TABLE`, key deletions, or failovers** in a read-only lab.

### Handoff Template

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: So sánh consistency, latency và khả năng mở rộng của NoSQL
Business workload / owner / region:
Correctness invariants:
Freshness SLO per read path:
Authoritative source of truth:
NoSQL products / editions / topology:
Primary / replicas / index / cross-region:
ReadConcern / WriteConcern / consistency attributes:
p50 / p95 / p99 and traffic profile:
Read-your-writes strategy:
Partition key / hot-key analysis:
Cache hit ratio and DB fallback capacity:
Replication/index lag metrics:
Failover RPO/RTO and backup restore plan:
Data protection / access policy / audit:
Cost: instances, shards, index, replication, logs:
Test evidence and limitations:
Decision and rejected alternatives:
Go/No-Go reviewers:
~~~

## 26. Symptom-Based Troubleshooting

| Symptom | Suspected Cause | Safe Verification Steps |
|---|---|---|
| Tair GET returns old price after write | Read splitting replica lag or app-level cache | Trace read route, replica lag, TTL, and response version |
| Tair standard replica serves zero reads | Normal HA standby behavior | Verify architecture; read replicas apply only when supported mode is active |
| One Tair shard at 100% CPU | Hot/large keys or expensive commands | Console hotkey/bigkey analysis, per-shard metrics |
| Tair GET is fast yet API p99 is high | Network, RDS fallback, JVM GC, retries | End-to-end tracing, miss rate, request fan-out |
| MongoDB read observes rollback | `local` readConcern, weak writeConcern, election | Inspect read/write concerns and election timeline |
| New MongoDB query does scatter-gather | Missing shard key in filter predicate | Check query plan, routing, indexes, shard spread |
| Tablestore base row updated, GSI missing it | Asynchronous index propagation | Read base row directly, check index lag and freshness SLO |
| Tablestore strong query is slow | SQL engine avoids eventual search indexes | Review index plan, key design, per-route latency |
| Lindorm eventual reads differ across zones | Async cross-zone replication | Inspect consistency attribute, lag, zone routing |
| Lindorm strong errors briefly on zone failure | Primary promotion / quorum transition | Check instance status, zone health, error budget |
| Global Table two records conflict | Concurrent active-active writes under LWW | Review conflict chronology, versions, business reconciliation |
| Search returns revoked-access records | Index lag / authorization design flaw | Re-check permissions at origin; sync/invalidate index |
| RDS QPS spikes during cache outage | Stampede / avalanche | Check Tair hit rate, DB capacity, single-flight |
| Costs surge after scaling | Added replicas, shards, indexes, regions | Audit billing, tags, provisioned capacity |
| Data remains in backups after TTL expiry | TTL lifecycle vs. backup retention | Review data deletion policy, snapshots, and logs |
| Retries create duplicate orders | Missing idempotency | Enforce business keys, unique constraints, outbox |

### Quick Triage Sequence

1. Identify **which client**, **which endpoint/region**, **which key**, and **which read/write path**.
2. Collect **version/write ACK timestamps**, observed read versions, and request IDs.
3. Measure **replication/index lag** and routing before assuming a write was lost.
4. Inspect **cache TTL/invalidation**, application retries, and connection pools.
5. For latency: inspect **per-shard p99**, hot keys, query plans, network RTT, and downstreams.
6. For availability: check **elections/quorum/failover**, quotas, 429 throttling, and client backoff.
7. For correctness: compare against the **source of truth** and transaction/idempotency logs; **never blindly replay writes**.
8. Only after isolating the root cause propose scaling, reindexing, or data repair under a change ticket.

## 27. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “NoSQL is always eventual.” | Depends on product and read/write/index path; strong and linearizable options exist. |
| “CAP means picking 2 of 3 regardless of network state.” | CAP governs trade-offs during network partitions; PACELC covers normal-state latency. |
| “Strong consistency = full ACID transactions across tables.” | Per-key/path strong consistency does not create cross-key serializable transactions. |
| “MongoDB majority read is linearizable.” | `majority` differs from `linearizable`; behavior also depends on primary/read path. |
| “MongoDB `secondaryPreferred` always reads latest data.” | Secondaries can lag and return stale data. |
| “Tair HA replicas automatically load-balance GETs.” | Standby replicas do not serve reads unless read/write splitting is enabled. |
| “Redis `SET OK` guarantees durability across all replicas.” | Tair defaults to asynchronous replication. |
| “Adding Redis shards makes one hot key N times faster.” | A single key stays mapped to a single shard. |
| “Tablestore local and global indexes share identical consistency.” | Local indexes are synchronous/strong; global indexes are asynchronous/eventual. |
| “A newly written row must appear immediately in every index.” | Search indexes and GSIs have visibility lag. |
| “Tablestore Global Table is multi-region serializable.” | Cross-region replication is eventual with LWW conflict resolution. |
| “Lindorm strong and eventual differ only by name.” | Read/write routing, failover behavior, and latency trade-offs all differ. |
| “Scale-out always reduces p99.” | Fan-out, rebalancing, and hotspots can increase p99. |
| “Setting a cache TTL bounds maximum staleness strictly to TTL.” | Races, delayed invalidation, and stale-while-revalidate can alter staleness. |
| “A 99% cache hit rate guarantees the backend can never overload.” | Hot-key expiration stampedes can still trigger severe backend spikes. |
| “Read replicas are backups.” | Replicas replicate accidental deletions too; separate backups/restore are mandatory. |
| “A write timeout proves the write never committed.” | ACKs can be lost or delayed after commit; retries must be idempotent. |
| “LWW always merges two valid updates cleanly.” | LWW overwrites one update and can lose data. |
| “Low average latency proves checkout meets p99.” | You must measure tail latency, retries, and end-to-end paths. |
| “Adding read replicas barely changes the bill.” | Extra replicas, memory/storage, network transfer, and logs add real cost. |

## 28. Self-Assessment Questions

1. How does single-key linearizability differ from a serializable multi-key transaction?
2. Does eventual consistency guarantee a maximum staleness bound?
3. Under CAP, why does a network partition force a choice between linearizable consistency and keeping every request available?
4. What extra dimension does PACELC examine when there is no partition?
5. How do read-your-writes and monotonic reads protect user experience?
6. If a write ACKs before the Tair replica applies it, what risk arises during failover?
7. How does a Tair HA standby differ from a read replica in read/write splitting?
8. When should a Tair cluster use proxy mode versus direct connection mode?
9. Why cannot a hot flash-sale key be resolved simply by adding more shards?
10. How does MongoDB `readPreference: secondary` affect staleness?
11. What does MongoDB `writeConcern: majority` provide, and does it automatically yield linearizable reads?
12. Where is MongoDB `readConcern: linearizable` used, and what latency cost does it incur?
13. How do Tablestore LSI and GSI differ in synchronization and primary-key constraints?
14. Why must a Tablestore search index never be used to verify a just-committed payment?
15. How do Lindorm strong and eventual tables differ in cross-zone read routing and failover?
16. How does Tablestore Global Table active-active resolve concurrent writes, and what lost-update risk exists?
17. With 20,000 reads/s at a 95% cache hit rate, roughly how many reads/s reach the backend?
18. If hit ratio drops from 95% to 80%, by what factor does backend read load multiply?
19. If 10 independent calls each have a 1% risk of being slow, why does the composite request have roughly a 9.56% tail risk?
20. What is a hot partition, and what risk does a monotonic shard key introduce?
21. In cache-aside, why can deleting cache after DB commit still suffer from a stale race condition?
22. How can you guarantee a user sees their updated version immediately after editing a profile?
23. Why can application-to-endpoint latency not be inferred solely from p99 measured inside the DB server?
24. Why does a read replica not replace backups?
25. If an application is sensitive to stale permissions, where must authorization be verified?
26. Why must KPI/cost evaluations for multi-region eventual setups include both RPO and conflict reconciliation?
27. A Tair key expires and triggers a stampede to RDS; name three ways to mitigate the load.
28. How should **stale read ratio** be measured and reported per read path?
29. List six components that belong in NoSQL TCO calculations beyond instance CPU.
30. Is a design proposal stating “MongoDB has low p50 so we should choose it” sufficient to decide? Why or why not?

## 29. Official Alibaba Cloud Documentation

The following links were verified through **late November 2026**. Tables in this lesson correspond to **specific products and read paths**; always verify exact version, edition, cluster mode, and region before making production decisions.

1. [Tair — Why replica data is not strongly consistent](https://www.alibabacloud.com/help/en/redis/support/do-a-replica-node-and-the-corresponding-master-node-receive-data-and-perform-updates-simultaneously): async primary→replica replication, March 30, 2026.
2. [Tair — Standard master-replica instances](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances): HA standby does not serve reads by default.
3. [Tair — Cluster architecture](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances): shards, proxy/direct modes, and read/write splitting.
4. [Tair — Read/write splitting instances](https://www.alibabacloud.com/help/en/redis/product-overview/read-or-write-splitting-instances-1): read replica distribution and limitations.
5. [Tair — Node management](https://www.alibabacloud.com/help/en/redis/user-guide/node-management): adding read replicas, architecture changes, and connection risks.
6. [Tair — Detect hot and large keys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys): hot keys, big keys, and cache breakdown.
7. [ApsaraDB for MongoDB — Transactions and read/write concern](https://www.alibabacloud.com/help/en/mongodb/use-cases/transactions-and-read-write-concern): `readConcern`, `majority`/`linearizable`, and `writeConcern`.
8. [MongoDB — How replica sets work](https://www.alibabacloud.com/help/en/mongodb/use-cases/how-a-replica-set-in-mongodb-works): primary/secondary roles and read preferences.
9. [MongoDB — Sharded cluster architecture](https://www.alibabacloud.com/help/en/mongodb/product-overview/sharded-cluster-instances): `mongos`, shards, and config servers.
10. [MongoDB — Shard key best practices](https://www.alibabacloud.com/help/en/mongodb/use-cases/configure-sharding-to-maximize-the-performance-of-shards): range, hashed, and compound shard keys.
11. [Tablestore — Secondary index overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/overview-of-secondary-index/): synchronous strong LSI vs. async eventual GSI.
12. [Tablestore — Index selection best practices](https://www.alibabacloud.com/help/en/tablestore/use-cases/index-selection-best-practices): eventual search index and query patterns.
13. [Tablestore — Global Table](https://www.alibabacloud.com/help/en/tablestore/table-store-service/global-table): multi-region eventual replication and LWW; October 9, 2026.
14. [Tablestore — Global Table limits](https://www.alibabacloud.com/help/en/tablestore/product-overview/global-table-limits): supported regions, row modes, and index replication limits.
15. [Tablestore — Read data](https://www.alibabacloud.com/help/en/tablestore/table-store-service/read-data): `GetRow`, `BatchGetRow`, `GetRange`, and primary keys.
16. [Tablestore — SQL mapping DDL](https://www.alibabacloud.com/help/en/tablestore/table-store-service/ddl-statements): strong/eventual consistency in SQL mapping.
17. [Lindorm — Cross-zone deployment](https://www.alibabacloud.com/help/en/lindorm/user-guide/cross-zone-deployment): strong vs. eventual routing and failover behavior.
18. [Lindorm — Table change management](https://www.alibabacloud.com/help/en/lindorm/user-guide/table-change-management): consistency attributes and versions.
19. [Lindorm — SQL DDL consistency](https://www.alibabacloud.com/help/en/lindorm/user-guide/ddl): `CONSISTENCY_TYPE` and mutability.
20. [Lindorm — Secondary indexes](https://www.alibabacloud.com/help/en/lindorm/user-guide/high-performance-native-secondary-indexes): index cost/visibility and strong consistency.
21. [Tair — Troubleshoot hot/large keys](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-traffic-usage-on-an-apsaradb-for-redis-instance): per-key traffic and capacity analysis.
22. [ApsaraDB for MongoDB — Connection read preferences](https://www.alibabacloud.com/help/en/mongodb/user-guide/connect-to-a-sharded-cluster-instance): read routing.
23. [Tablestore — Overview of Tablestore](https://www.alibabacloud.com/help/en/aibaba-cloud-storage-services/latest/tablestore): wide tables, metadata, and scale.

**Conclusion:** “NoSQL is fast and scalable” is only accurate when you specify **which read/write path, what consistency contract, and how data is distributed**. On Alibaba Cloud, Tair excels at hot caching while replicas can lag; MongoDB offers configurable read/write concerns and sharding; Tablestore provides **strong LSIs and eventual GSIs/search indexes**; Lindorm lets tables select strong or eventual modes; and multi-region replication introduces latency–freshness–conflict trade-offs. Good architectures anchor **transactional correctness for money, inventory, and orders in a controlled authoritative store**, use caches and indexes for stale-tolerant reads, measure **p99, hot partitions, lag, RPO/RTO, and TCO**, and test failover in a lab before finalizing production decisions.
