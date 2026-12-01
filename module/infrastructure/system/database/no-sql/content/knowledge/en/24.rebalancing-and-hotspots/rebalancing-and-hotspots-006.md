# Scaling Out Nodes and Determining Conditions for Throughput Gains

## 1. Adding Nodes Yet the System Stays Slow: Where Is the Real Problem?

An oft-cited advantage of NoSQL databases is **horizontal scaling (scale-out)**: instead of only upgrading a single server, we can add more nodes to distribute data and process more requests.

However, the claim "adding nodes increases throughput" **holds only when specific conditions are met**. If 80% of requests still write to a single hot key, if every write waits on one coordinator, if a secondary index saturates, or if inter-replica networking is congested, adding data nodes may barely change processing speed.

Suppose a system handles 12,000 writes/second on four nodes. After scaling to eight nodes, you measure 13,000 writes/second, yet p99 latency climbs from 80 ms to 300 ms. In machine count, the cluster doubled; in outcomes, that is **not a successful scale-out**.

This lesson belongs to **Database NoSQL — Rebalancing and Hotspots**, focusing on the question:

> **Under what conditions does adding nodes genuinely increase useful throughput, and how do we prove it through load modeling, measurement, and testing rather than looking only at a node-count chart?**

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **throughput**, **latency**, **concurrency**, **capacity**, and **offered load**.
2. Compute speedup and scaling efficiency when increasing node counts.
3. Explain the limits imposed by Amdahl's law, contention, and distributed coordination overhead.
4. Distinguish **adding shards** from **adding replicas**, and **adding nodes** from **increasing independently processable partitions**.
5. Identify hot keys, hot partitions, hot ranges, tenant skew, and secondary-index hotspots.
6. Formulate throughput-scaling conditions across key distribution, CPU, memory, disk, network, quorum, and query fan-out.
7. Understand why replication, cross-shard transactions, and rebalancing erode scale-out gains.
8. Plan node additions, measure before/after, verify correctness, and plan rollback.
9. Compare differences across Cassandra, MongoDB, DynamoDB, Redis Cluster, Bigtable, and consensus systems.
10. Design benchmarks with sufficient offered load, measuring completed operations and steady-state p99 latency.

## 2. What Components Make Up a Multi-Node System?

A NoSQL cluster may include:

```mermaid
flowchart TB
    C["Clients / Load generators"] --> GW["API / Gateway"]
    GW --> ROUTER["Coordinator / Router"]
    ROUTER --> S1["Shard A"]
    ROUTER --> S2["Shard B"]
    ROUTER --> S3["Shard C"]
    S1 --> R1["Replicas A1, A2"]
    S2 --> R2["Replicas B1, B2"]
    S3 --> R3["Replicas C1, C2"]
    ROUTER --> INDEX["Secondary-index / Search path"]
```

This diagram is illustrative only. Some systems embed coordinators inside database nodes themselves, some hide topology, and some partition by token rings or ranges instead of a separate router.

A **request execution path** may include:

1. Client sends request to API.
2. API validates input, authenticates, and routes.
3. Database locates the responsible shard/partition.
4. Node performs reads/writes against cache, memory, log, or storage.
5. Replicas exchange data per consistency/write concern.
6. Indexes or materialized views update.
7. Server acknowledges success per contract.
8. Response returns to client.

Adding nodes helps only if a substantial portion of this path **can spread load** across the new nodes instead of continuing to funnel into a shared bottleneck.

### 2.1. Distinguishing Shard and Replica

- **Shard:** a logical slice of the dataset partitioned by key/range so it can be processed across multiple storage units.
- **Replica:** a copy of data for durability, availability, or read serving in certain models.
- **Node:** a process/machine participating in the cluster; it may hold one or many shards/replicas.
- **Coordinator/router:** the orchestrating component, which may be one or multiple nodes; not necessarily where data lives.

Example:

```text
Shard 1: replicas on Nodes A, B, C
Shard 2: replicas on Nodes B, C, D
Shard 3: replicas on Nodes C, D, E
```

Adding replicas of **the same shard** does not create parallel write capacity the way adding **independent shards** does. If writes still pass through a single leader/partition owner, more replicas can actually make each write **spend more replication work**.

### 2.2. Do Not Use Node Count as a Proxy for Parallelism

Suppose a cluster has 16 nodes yet only 4 very hot logical routing units. The system may be unable to spread writes across all 16 nodes, or only 4 write targets can progress independently under that workload.

A minimalist model:

\[
Parallelism_{\text{usable}}
\leq
\min(
N_{\text{physical capacity}},
N_{\text{active independent partitions}}
)
\]

This is purely intuitive; in real systems, an engine may split partitions, one node may serve many partitions, and transactions/replication impose extra constraints.

## 3. Throughput Differs from Latency and In-Flight Requests

### 3.1. What Is Throughput?

Throughput $X$ is typically **valid completed operations per unit of time**:

\[
X = \frac{\text{completed operations}}{\text{measurement duration}}
\]

For example, in 60 seconds the system confirms 600,000 valid write operations:

\[
X = \frac{600,000}{60}=10,000\ \text{writes/s}
\]

Define what "completed" means:

- Written to memory on one node?
- Persisted to local disk?
- Achieved required write concern/quorum?
- Committed transaction?
- Updated business state?
- Merely enqueued?
- Published to a message broker?

**Never compare two configurations by "writes/s" if they acknowledge at different durability guarantees.**

### 3.2. Offered Load

**Offered load** is the request rate clients attempt to send. For example, load generators emit 20,000 requests/s, yet the server completes only 12,000/s.

Never claim system throughput is 20,000/s merely because clients sent 20,000 requests. The remainder may be:

- Sitting in queues.
- Timing out.
- Getting throttled.
- Retrying.
- Uncommitted.
- Accepted only into an asynchronous buffer.

### 3.3. Latency

**Latency** is the time a request takes to receive a result per contract. Typically measured as p50, p95, p99, and timeout rate.

Example:

```text
Load:           12,000 requests/s
Completed:      12,000 requests/s
Latency p50:    20 ms
Latency p99:   450 ms
```

Throughput matches offered load, yet p99 is very high; some users suffer poor experience. Adding nodes can reduce p99 even when measured throughput does not rise, because **the workload did not generate enough demand to hit capacity**.

### 3.4. Concurrency

Concurrency is the number of in-flight requests. Many waiting requests **do not mean** high throughput.

In steady state, Little's Law states:

\[
L = \lambda W
\]

with:

- $L$: average work items in the system;
- $\lambda$: average completion rate;
- $W$: average time spent in the system.

Example:

\[
\lambda = 6,000/\text{s},\quad W=0.2\text{s}
\]

gives:

\[
L=6,000\times0.2=1,200\ \text{requests in flight}
\]

If throughput stays flat while latency climbs, in-flight counts grow—a sign of queue buildup, **not healthy scale-out**.

### 3.5. Capacity

Capacity is the maximum load a system can sustain **while meeting SLAs and preserving correctness**.

Never define capacity simply as the highest 1-second RPS burst ever observed. A valid capacity test must sustain:

- p95/p99 latency below target.
- Error/timeout rates within bounds.
- Zero business invariant violations.
- Replication/compaction/backlogs not growing unboundedly.
- Acceptable resource utilization and cost.
- Not relying solely on a cache warmed only seconds earlier.

## 4. Ideal Scaling and How to Measure Scale-Out Efficiency

Suppose one node achieves $X(1)$ throughput at the target SLA. With $N$ nodes, throughput is $X(N)$.

### 4.1. Speedup

\[
S(N)=\frac{X(N)}{X(1)}
\]

If:

```text
1 node:  5,000 writes/s
4 nodes: 16,000 writes/s
```

then:

\[
S(4)=\frac{16,000}{5,000}=3.2
\]

The system is 3.2x faster, not 4x.

### 4.2. Scaling Efficiency

\[
E(N)=\frac{S(N)}{N}
\]

With $N=4$:

\[
E(4)=\frac{3.2}{4}=0.8=80\%
\]

80% efficiency typically means new nodes contribute while overhead/imbalance remains; it is not an automatic measure of financial ROI.

### 4.3. Scaling Out Relative to a Multi-Node Baseline

If a system already runs 4 nodes and scales to 8, compute:

\[
S(8\mid4)=\frac{X(8)}{X(4)}
\]

and **marginal doubling efficiency**:

\[
E(8\mid4)=\frac{X(8)/X(4)}{8/4}
\]

Example:

```text
4 nodes:  16,000/s
8 nodes:  24,000/s
```

\[
S(8\mid4)=1.5,\qquad E(8\mid4)=75\%
\]

Measuring against the current production baseline is usually more meaningful than comparing to a single node when topology involves replicas and quorums.

### 4.4. Illustrative Table

| Nodes | Throughput at same SLA | Speedup vs. 1 node | Efficiency |
|---:|---:|---:|---:|
| 1 | 5,000/s | 1.0x | 100% |
| 2 | 9,000/s | 1.8x | 90% |
| 4 | 16,000/s | 3.2x | 80% |
| 8 | 24,000/s | 4.8x | 60% |
| 16 | 28,000/s | 5.6x | 35% |

Numbers are purely **hypothetical**. The table illustrates diminishing marginal returns; scaling from 8 to 16 nodes adds only 4,000 operations/s despite doubling node count.

## 5. Prerequisites for Throughput to Increase

A quick checklist:

1. **Is there enough new demand?** Clients must offer more requests than old capacity.
2. **Is the workload divisible?** Many genuinely independent keys/partitions exist.
3. **Are keys well distributed?** Avoid hot keys, hot ranges, and tenant skew.
4. **Do new nodes receive data and traffic?** Rebalancing/routing has completed.
5. **Are physical resources sufficient?** CPU, RAM, disk IOPS, network, and storage.
6. **Is there a shared bottleneck?** Router, coordinator, index, transaction log, external service.
7. **Do replication/quorums still have headroom?** Every write generates extra replication work.
8. **Are read/write access patterns targeted?** Scatter-gather amplifies overhead.
9. **Is correctness preserved?** Do not weaken write concern to manufacture fake RPS.
10. **Are measurements taken in steady state?** Never confuse transient bursts with sustainable capacity.

If any critical prerequisite fails, scaling out may yield tiny or even negative gains.

## 6. Amdahl's Law: Non-Parallelizable Work Caps Speedup

Amdahl's law gives a simple intuition for speedup limits when adding parallel execution capacity.

Suppose:

- $f$: fraction of work that is **non-parallelizable**.
- $1-f$: fraction that can be parallelized.
- $N$: number of parallel processing units.

Ignoring other overheads:

\[
S(N)\leq\frac{1}{f+\frac{1-f}{N}}
\]

### 6.1. Example With 10% Serial Work

If $f=0.1$, $N=8$:

\[
S(8)\leq\frac{1}{0.1+\frac{0.9}{8}}
\approx 4.71
\]

Even with 8x parallel capacity, theoretical max speedup is only ~4.71x.

As $N\to\infty$:

\[
S_{\max}\leq\frac{1}{f}=\frac{1}{0.1}=10
\]

Just 10% serial work bounds long-term maximum speedup to 10x.

### 6.2. What Can the "Serial Portion" Be in a NoSQL Cluster?

- A global counter/guard updated sequentially.
- A shard owning a hot key.
- One coordinator handling all requests.
- A global lock guarding too many operations.
- A single sequence allocator.
- A transaction touching a fixed set of shards.
- A hot index update path.
- A downstream payment/service rate limit.
- A single queue partition receiving all events.
- Lock contention on catalog/metadata.

### 6.3. Do Not Apply Amdahl Mechanically to Distributed Systems

Amdahl assumes an idealized model of work splitting; distributed databases also face:

- Traffic skew.
- Network latency.
- Replication.
- Consensus/transaction coordination.
- Cache locality.
- Rebalancing.
- Resource contention.
- Access-pattern shifts as data grows.

Amdahl is a **mental framework for limits**, not a formula predicting exact production RPS.

## 7. Contention and Communication Cause Speedup to Slow Down

Another empirical model often used is the **Universal Scalability Law (USL)**:

\[
C(N)=\frac{N}{1+\alpha(N-1)+\beta N(N-1)}
\]

Where:

- $C(N)$ is the normalized capacity factor.
- $\alpha$ represents contention.
- $\beta$ represents coherency/coordination overhead.

This model is typically used to **fit benchmark data**; never treat $\alpha$ and $\beta$ as universal physical constants across databases.

### 7.1. Why Can Adding Nodes Reduce Throughput?

As $N$ grows, the following can surge:

- Heartbeat/gossip/metadata traffic.
- Cross-shard requests.
- Coordinator aggregation.
- Network bytes from replication.
- Transaction coordination and retries.
- Cache misses while data migrates.
- Rebalancing and repair.
- Lock contention.

Beyond some point, overhead outweighs added capacity. Then **scaling out further degrades performance**.

### 7.2. Key Takeaway

There is no "each node adds 5,000 RPS" rule valid across all cluster sizes. Measure **marginal throughput gain** at each node tier and stop when marginal returns no longer justify cost/SLAs.

## 8. Nature of a Hotspot: One Overloaded Node in an Idle Cluster

Suppose there are 4 shards, each sustaining at most 10,000 writes/s at p99 SLA.

If evenly distributed:

```text
Shard A:  8,000/s
Shard B:  8,000/s
Shard C:  8,000/s
Shard D:  8,000/s
Total:   32,000/s
```

Every shard retains headroom.

Yet if 70% of writes belong to one shard key:

```text
Shard A: 22,400/s   HOT!
Shard B:  3,200/s
Shard C:  3,200/s
Shard D:  3,200/s
Total:   32,000/s offered
```

Shard A exceeds capacity; the cluster cannot sustain 32,000/s at SLA even though three other shards sit mostly idle.

### 8.1. Hot-Key Throughput Ceiling Model

Let:

- $C_h$: maximum throughput of the hot logical key/path.
- $p_h$: fraction of workload hitting that key/path.

For total throughput $X$ to complete cleanly:

\[
p_h X \leq C_h
\]

hence:

\[
X\leq\frac{C_h}{p_h}
\]

For example, $C_h=10,000/\text{s}$, $p_h=0.7$:

\[
X\leq\frac{10,000}{0.7}\approx14,286/\text{s}
\]

This is a **theoretical ceiling due to the hot-key bottleneck**, before considering other limits. Scaling from 4 shards to 8 while the hot key keeps a single write path leaves this ceiling **unchanged**.

### 8.2. A Key Can Have High Cardinality Yet Still Run Hot

A system has 1 million tenant IDs, yet one tenant drives 70% of traffic. High dataset-wide cardinality does not guarantee balanced **effective active-key distribution**.

Measure top 1/10/100 keys by QPS and bytes, not just distinct key counts.

### 8.3. Hot Ranges from Ascending Keys

With range sharding on `createdAt` or an ascending sequence, new inserts continually pile into the tail range. Adding nodes to hold older ranges does not necessarily relieve the range actively receiving writes.

To scale, you may need hashed placement, composite keys, dispersal prefixes, or striping. Yet these trade off range-query locality.

## 9. Hash Partitioning Needs Enough Active Keys

Suppose a router uses:

\[
shard = H(partitionKey)\bmod N
\]

If `partitionKey=status` has only 3 values (`PENDING`, `PAID`, `CANCELLED`), even with $N=32$, the router has at most 3 hash targets from those values—potentially fewer on hash collisions.

**Hashing does not increase the cardinality of the input.**

### 9.1. When Adding Nodes Helps

Adding nodes can spread writes if:

- Many distinct active routing keys exist.
- Key frequencies are reasonably dispersed.
- The router can assign/move keys/ranges onto new nodes.
- Data and traffic actually migrate.
- No shared index/coordinator becomes the bottleneck.

### 9.2. When Adding Nodes Does Not Help

- All writes share `PK=tenantMega`.
- One counter updates a single item.
- New data writes only into one range frontier.
- An index uses a low-cardinality partition key.
- Requests pass through a service with a fixed worker pool.
- Many partitions exist, yet only a few receive writes.

### 9.3. Salting/Striping and Its Cost

A hot tenant stream can use:

```text
PK=TENANT#mega#DAY#2026-11-14#STRIPE#00
PK=TENANT#mega#DAY#2026-11-14#STRIPE#01
...
PK=TENANT#mega#DAY#2026-11-14#STRIPE#15
```

Stripe chosen deterministically from event ID:

\[
stripe=H(eventId)\bmod16
\]

When events of the same tenant have distinct IDs, writes spread across distinct routing keys. However, querying all events for that tenant/day must **fan out across 16 stripes**, merge, and paginate.

Never re-randomize the salt on retries, because the same logical event can create a duplicate record in another stripe.

## 10. Balance Must Be Measured

Each shard receives throughput $x_i$ across $N$ shards.

\[
X=\sum_{i=1}^{N} x_i
\]

\[
\bar{x}=\frac{X}{N}
\]

A simple metric:

\[
SkewRatio=\frac{\max(x_i)}{\bar{x}}
\]

If 8 shards see writes/s:

```text
[4k, 5k, 6k, 4k, 5k, 5k, 5k, 46k]
```

then:

\[
X=80,000/\text{s},\quad \bar{x}=10,000/\text{s}
\]

\[
SkewRatio=\frac{46,000}{10,000}=4.6
\]

Peak shard load is 4.6x the average.

### 10.1. Coefficient of Variation

\[
CV=\frac{\sigma(x_i)}{\bar{x}}
\]

Low CV indicates similar load across shards; high CV signals skew. Yet **CV does not identify the cause**: inspect placement, indexes, workload mix, and per-node capacity.

### 10.2. Balanced Bytes Do Not Mean Balanced QPS

Every shard may store 100 GiB while one shard receives 60% of reads. If popular data sits on that shard, even storage does not produce even CPU/read throughput.

Measure separately:

- Bytes/rows per shard.
- Read and write RPS per shard.
- CPU, IOPS, network.
- p95/p99 latency.
- Top partition keys.
- Cache hit/miss.
- Replication/compaction lag.
- Throttling.

## 11. How Does Adding Replicas Differ from Adding Shards?

### 11.1. Adding Replicas Can Boost Read Throughput

In leader–follower topologies, if the application may read from followers and accepts staleness or uses a sufficiently strong follower-read protocol, adding read replicas can split read load.

Example:

```text
Leader handles writes + 100% reads.
Add 2 read replicas.
Reader routes 60% eligible reads to replicas.
Leader CPU drops.
```

Gains depend on actual routing and replication apply load. A follower serving heavy scans can lag and force freshness-sensitive reads to fall back.

### 11.2. Adding Replicas May Not Boost Write Throughput

If every write to a shard still flows through **the same leader** and replicates to RF replicas, raising replica count can increase:

- Replication network traffic.
- Log writes/flushes.
- Coordination/ack overhead depending on quorum.
- Recovery/storage cost.
- Pressure on the leader sending replication streams.

That improves durability/availability, **not necessarily write capacity**.

### 11.3. Adding Shards Splits Writes When Partitioning Permits

If a collection splits into multiple shards holding independent key ranges or hashes, writes for distinct keys proceed concurrently across multiple shard leaders/owners.

Yet if most writes target one logical key or transactions touch every shard, gains remain small.

### 11.4. One Question Before Adding a Node

> Will the new node hold **replicas of existing data**, or take over **an independent share of the write workload**?

If you cannot answer that, you do not have enough basis to predict post-scale-out throughput.

## 12. Replication Factor, Write Concern, and Cost of One Write

One logical write can trigger extensive I/O:

```text
Client -> coordinator/leader -> replicas -> ACK
```

Let:

- $RF$: replication factor.
- $b$: logical write size.
- $a_w$: write amplification from logs/indexes/compaction and storage.
- $q$: number of replicas required to acknowledge per policy.

A rough estimate of cluster-wide bytes touched may relate to:

\[
Bytes_{\text{replica writes}}\approx RF\times b
\]

This is **not** an exact formula for network bytes or disk writes in every engine; compression, batching, repair, index writes, and replication protocols also apply.

### 12.1. Adding Nodes With Fixed RF

If many keys/shards exist and RF stays 3, adding nodes spreads replicas and traffic, reducing per-node load **after rebalancing**.

### 12.2. Raising RF Alongside Node Count

If you add nodes while also raising RF from 3 to 5, one logical write generates more replication work. Throughput may not rise proportionally to machine count; the goal shifts toward availability/durability.

### 12.3. Never Change Consistency Between Measurements

Wrong:

```text
Before scale:  RF=3, write QUORUM
After scale:   RF=3, write ONE
Conclusion: throughput rose due to adding nodes
```

Changing consistency alters the ACK contract, making the two measurements incomparable.

Hold constant:

- Replication factor.
- Write concern/consistency.
- Read concern.
- Transaction/isolation mode.
- Payload and indexes.
- Durability/flush policy.
- Batch settings.
- Retry policy.

If any setting changes, document it explicitly to isolate its effect.

## 13. Bottlenecks Can Lie Outside Database Nodes

A processing pipeline:

```mermaid
flowchart LR
    C["Client load"] --> API["API pool"]
    API --> Q["Message queue"]
    Q --> R["Router / Coordinator"]
    R --> DB["NoSQL shards"]
    DB --> IDX["Index writer"]
    DB --> EV["Event/outbox publisher"]
```

If the API pool serves only 8,000 requests/s, scaling the DB cluster from 4 to 12 nodes cannot push end-to-end throughput past 8,000/s.

### 13.1. Simple Throughput Ceilings

An intuitive model:

\[
X_{\text{end-to-end}}
\leq
\min(
C_{\text{client}},
C_{\text{API}},
C_{\text{router}},
C_{\text{data}},
C_{\text{index}},
C_{\text{downstream}}
)
\]

Each $C$ is that layer's effective capacity **in the same operations/s unit and workload mix**. This is not an exhaustive dependency model, yet it frames the right question: **which layer is hitting its ceiling?**

### 13.2. Example

```text
API capacity:          20,000/s
Router capacity:       12,000/s
Database shards:       40,000/s
Index writer:          15,000/s
External service:      not on the critical path
```

End-to-end request throughput is capped around 12,000/s by the router in this model. Raising database capacity to 80,000/s **does not make the router faster**.

### 13.3. Do Not Overlook Clients/Load Generators

If a k6/JMeter/driver instance emits only 8,000/s due to its own CPU or connection pool, you cannot conclude an 8-node DB tops out at 8,000/s. Measure offered load at the client and add load generators if needed.

## 14. CPU-Bound, Disk-Bound, and Network-Bound Differ

### 14.1. CPU-Bound

Indicators:

- Near-saturated CPU across shards.
- Heavy GC/serialization/compression CPU usage.
- Raising IOPS helps little, whereas adding CPU-bearing nodes can help.
- Heavy query filters/aggregations.

Adding nodes helps if CPU work **can be distributed** and routers/indexes do not block it.

### 14.2. Disk IOPS-Bound

Indicators:

- High disk IOPS/latency.
- Heavy compaction or write amplification.
- Growing I/O queue depth.
- CPU may remain idle.

Adding nodes helps if data/IO redistributes; it does not help if a single hot key stays on one storage path.

### 14.3. Network-Bound

Indicators:

- Network egress/ingress hitting limits.
- Replication and scatter queries transmitting large byte volumes.
- Large cross-zone/cross-region RTT.
- p99 spiking when distant quorums/replicas lag.

Adding nodes adds aggregate NIC bandwidth, yet can also increase coordination traffic. Account for inter-node traffic, not just client-to-router links.

### 14.4. Memory/Cache-Bound

Growing data pushes the working set past RAM; cache hit rates fall and disk reads climb. Adding nodes raises aggregate RAM and cache locality post-rebalance.

However, during rebalancing, caches on new nodes start cold, so p99 can **temporarily degrade** before stabilizing.

### 14.5. Lock/Coordination-Bound

CPU and disk may sit idle while throughput stalls due to:

- Global locks.
- Compare-and-set on a single record.
- Hot inventory counters.
- Transaction conflicts.
- Leader/coordinator serialization.

Adding nodes does not solve a **logical serialization point** without changing the protocol.

## 15. Cross-Shard Transactions Can Erode Scale-Out Gains

A transaction modifying two records across two shards may require:

- Commit coordination.
- Isolation checks.
- Lock/version conflicts.
- Network round trips.
- Transaction log writes.
- Retries when one participant fails.

Example:

```text
TX transfer:
  Debit Account A on Shard 1
  Credit Account B on Shard 7
  Insert Ledger on Shard 3
COMMIT
```

Adding shards spreads independent transfers, yet can also cause transactions to touch **more shards** if the shard key does not align with business ownership.

### 15.1. Transaction Fan-Out

If a request touches $k$ shards, latency and failure probability depend on multiple participants. You cannot sum all shards' capacities and assume linear transaction throughput.

### 15.2. Every Request Querying the Whole Cluster

An aggregate:

```text
SELECT count(*) FROM allEvents WHERE status='PENDING'
```

without an appropriate index/pre-aggregate may scan every shard and merge at the coordinator. Adding shards shrinks per-shard scans, yet the request still hits **all shards** while adding aggregation overhead.

### 15.3. Redesigning Boundaries

If workloads frequently mutate an order and all its items, consider keying aggregates/partitions by `orderId` or `tenantId + orderId` to preserve locality. Watch out for hot tenants or oversized partitions. Choose based on **invariant correctness and query load**, not a single query in isolation.

## 16. Secondary Indexes and Materialized Views Also Consume Capacity

A base table may have evenly distributed keys, while every write also updates a GSI/index on a three-value `status`.

```text
Base table PK = eventId (high cardinality, hashes evenly)
Secondary index PK = status (ACTIVE 95%)
```

Base writes spread across 20 shards, while the index path has a hot key/range. If index updates sit on the critical path or exert backpressure, end-to-end throughput remains constrained.

### 16.1. Indexes to Inventory

- Local secondary indexes.
- Global secondary indexes.
- Search indexes.
- Materialized views.
- Change streams/downstream CDC.
- Counter tables.
- Queue partition keys.
- Idempotency ledgers.
- Synchronously updated secondary read models.

### 16.2. Do Not Watch Base-Table Metrics Alone

Measure:

- Throttling and consumed capacity of indexes.
- GSI/index lag.
- Index write amplification.
- Hot index keys.
- CPU/indexer backlogs.
- Share of writes slowed by index updates.

Adding base-storage nodes does not automatically scale every index if the index has its own logical hotspot.

## 17. Rebalancing: Why New Nodes Do Not Help Immediately

When adding a node, the system usually must **move data and serving ownership**. Example:

```text
Before:
  Node A: 40% data, 40% traffic
  Node B: 35% data, 35% traffic
  Node C: 25% data, 25% traffic

Add Node D:
  New Node D: 0% data, near 0% traffic
```

Until shards/token ranges/partitions migrate or routers update, Node D may not actively serve workload.

### 17.1. Background Cost of Rebalancing

- Streaming hundreds of GB via snapshots.
- Network transfer between old and new nodes.
- Disk writes on the receiving node.
- Cold caches.
- Repairs/checksums.
- Routing metadata updates.
- Replica catch-up.
- Index rebuilds.
- Elevated compaction.
- Contention with foreground user requests.

During rebalancing, throughput **can temporarily drop**. Never take measurements from the first 2 minutes after scaling as the final outcome.

### 17.2. Four Phases to Measure Separately

1. **Before:** steady load on the old topology.
2. **Rebalancing:** data in flight, migration overhead present.
3. **Warm-up:** placement complete, caches/JIT/indexes still warming.
4. **Steady state:** new nodes serving traffic, background backlogs settled.

Each phase has distinct operational meaning; benchmark reports should state them clearly.

### 17.3. Adding Nodes Can Trigger "More Failures"

If a cluster expands too aggressively, streaming, leader elections, or repairs saturate network/storage. Normal requests time out. Throttle migrations and maintain a rollback plan.

## 18. Preliminary Capacity Estimation Formula

Suppose you want to serve total peak writes $W_{\text{peak}}$, where each node has measured throughput $C_{\text{node}}$ for that workload and you want utilization below factor $u$.

A **preliminary** estimate:

\[
N_{\text{required}}
\gtrsim
\left\lceil
\frac{W_{\text{peak}}}{C_{\text{node}}\times u}
\right\rceil
\]

Example:

- Peak writes $W_{\text{peak}}=60,000/\text{s}$.
- Measured write-serving capacity $C_{\text{node}}=10,000/\text{s}$ under comparable workload.
- Steady-state target utilization $u=0.65$.

\[
N_{\text{required}}
\gtrsim
\left\lceil
\frac{60,000}{10,000\times0.65}
\right\rceil
=
\lceil9.23\rceil=10
\]

**This is not a production-ready machine count.**

Why:

- `C_node` may or may not already include replica costs.
- Physical nodes do not always equal independent write-serving units.
- Key distributions may skew.
- Replication, storage capacity, quorum, and failover headroom need separate budgeting.
- Indexes, coordinators, and networks have their own limits.
- Multi-AZ placement imposes specific rules.
- Surviving a node or availability-zone loss requires additional nodes.

Never **multiply by RF a second time** if the throughput capacity used in the formula was already measured on a fully replicated topology.

### 18.1. Failure Headroom

If you must survive losing a node while keeping SLAs, compute capacity after node loss. Having 10 nodes does not mean losing one leaves 100% capacity at the same utilization.

Verify:

\[
W_{\text{peak}} \leq C_{\text{remaining topology at SLA}}
\]

with the exact placement, RF, quorum, and post-failover overload patterns.

### 18.2. Storage Sizing Differs from Throughput Sizing

A node may have 60% free disk yet saturated CPU. Or idle CPU yet nearly full disk where compaction lacks free space. Plan for all of:

- Current bytes + growth + retention.
- Replication copies.
- Compaction/temporary workspace.
- Index footprint.
- Repair/backfill space.
- Snapshot/backup overhead.
- IOPS/throughput.
- Network bandwidth.
- CPU and RAM.
- Failure headroom.

## 19. Utilization Factor and p99 Latency

As a resource nears saturation, queueing delay typically rises faster than load. A simple M/M/1 queue has mean response time:

\[
W=\frac{1}{\mu-\lambda}
\]

for $\lambda<\mu$, yet **real databases are not pure M/M/1 queues**; they have multiple workers, batching, priorities, caches, and varying request sizes.

Keep in mind:

- Running at 98% utilization long-term often produces awful p99.
- Bursty traffic builds queues even when averages stay below 100%.
- Compaction/GC/repair can seize capacity suddenly.
- Failover pushes load onto surviving nodes.

Hence a 60–70% utilization target in examples is an **illustrative headroom policy**, not a universal standard for every workload.

### 19.1. Verify p99 Under Bursts

A system sustaining 50,000/s over 5 steady minutes may collapse under 100,000/s for 10 seconds if queues, disk, memory, and retry storms are unchecked.

Benchmarks must include sudden bursts, load shedding/backpressure, and recovery time.

## 20. Decision Flowchart: Add Nodes or Fix Distribution?

```mermaid
flowchart TD
    A["Hit SLA / throughput ceiling?"] --> B{"Offered load high enough and benchmark valid?"}
    B -->|No| C["Fix load generator / re-measure"]
    B -->|Yes| D{"Where is the bottleneck?"}
    D -->|Single hot key/range| E["Change partitioning / stripe / isolate hot workload"]
    D -->|Coordinator/API/Index| F["Scale or optimize that exact layer"]
    D -->|Uniform CPU/IO across data nodes| G{"Many independent partitions exist?"}
    G -->|Yes| H["Add nodes + rebalance + measure efficiency"]
    G -->|No| E
    D -->|Transaction/Global lock| I["Narrow invariant scope / concurrency protocol"]
    H --> J["Measure post-steady-state throughput, p99, correctness"]
    E --> J
    F --> J
    I --> J
```

This diagram helps form hypotheses. Never substitute it for metrics or the capacity model of your specific engine.

## 21. Case Study 1 — Rapidly Growing Read Volume

An application has 95% reads and 5% writes. The leader handles 100% of reads and writes.

If the contract allows replica reads:

- Adding read replicas can raise total read-serving capacity.
- Routers must actually shift eligible reads.
- Replication lag must not break read-your-writes if promised by the API.
- Caches/secondary indexes must be evaluated separately.
- Read replicas need enough CPU/IO to both apply writes and serve reads.

### 21.1. Never Silently Relax Freshness

An API confirming payment status right after commit must not route to a stale follower merely to inflate read RPS. Split workloads by policy:

| Endpoint | Read policy |
|---|---|
| Product catalog | Eventual/cached with SLA |
| Public feed | Read replicas / bounded staleness |
| User profile after update | Session-fresh/read-your-writes |
| Payment status | Authoritative/required consistency |
| Permission revocation | Fail closed or strong policy |

Read scale-out works best when **queries are classified** and only staleness-tolerant paths offload to replicas.

## 22. Case Study 2 — Append-Only IoT Events

An IoT platform ingests 100,000 events/s from many devices.

Initially:

```text
PK = tenantId
SK = occurredAt#eventId
```

One tenant generates 70% of traffic, overheating a single logical key.

Steps:

1. Measure top-key QPS and bytes.
2. Refactor part of the design to `tenantId#deviceId#day`.
3. For ultra-hot devices, add `stripe=hash(eventId)%S`.
4. Pin event ID and routing version for idempotency.
5. Benchmark stripe counts.
6. Measure read fan-out for history queries.
7. Add nodes and rebalance once the workload has enough routing units.
8. Verify index and CDC paths.

### 22.1. Time Buckets Do Not Automatically Split Throughput

One device writes 20,000 events/s. Splitting each day into 24 hourly buckets shrinks historical partition sizes, yet **within a single hour, 20,000 events/s still hit the current hour bucket** without an added dispersal dimension.

### 22.2. Stripe Count and Load Splitting

Suppose you want each stripe under 2,500 events/s:

\[
S \geq \lceil20,000/2,500\rceil=8
\]

This is a theoretical lower bound assuming uniform distribution and independent capacity per stripe; if 8 stripes still share the same physical bottleneck, it is insufficient.

### 22.3. Query Fan-Out

Reading 7 days × 16 stripes:

\[
7\times16=112\ \text{partition queries}
\]

Measure latency/cost, Top-K merges, pagination cursors, and bounded concurrency. A separate read model may be needed if history queries are frequent.

## 23. Case Study 3 — A Counter That Cannot Be Split Arbitrarily

A tenant may run at most 100 concurrent jobs:

\[
activeJobs \leq 100
\]

All workers must increment `activeJobs` before starting a job.

If this is a **hard invariant**, splitting the counter into 16 eventual shards and summing can let concurrent workers exceed the quota.

### 23.1. Why Can Adding Nodes Not Rescue It?

Each request requires an authoritative check-and-update point or a valid rights-allocation protocol. If that point has low capacity, it is a serial bottleneck.

### 23.2. Solutions Preserving the Invariant

- Atomic conditional update on a guard record, accepting bounded throughput.
- Batch reservation tokens in finite quantities.
- Escrow/allocated quotas whose sum never exceeds the limit.
- Splitting quotas by region/worker group with an authority guarding transfers.
- Lowering request frequency via valid leases/batching.

An escrow model:

```text
Global quota = 100
Region A allocated = 40
Region B allocated = 35
Region C allocated = 25
Total allocated = 100
```

Each region issues tokens within its allocation as long as the protocol protects grants, releases, and transfers. Never issue extra tokens during a network partition.

### 23.3. Never Trade Correctness for Pretty Benchmarks

If a benchmark ignores `activeJobs <= 100`, higher throughput numbers do not represent an operating mode permitted by the business.

## 24. Cassandra: Adding Nodes, Token Ranges, and RF

Apache Cassandra distributes data across a token ring with replicas governed by the replication strategy. A node can hold multiple token ranges and act as coordinator.

### 24.1. When Adding Nodes Can Increase Throughput

- Partition keys have high cardinality and good distribution.
- Token ranges/ownership are redistributed.
- Data streaming/bootstrapping completes.
- Cluster workload is large enough to utilize added capacity.
- No single hot partition dominates.
- RF and consistency levels are appropriate.
- Network/disk/compaction do not form a new ceiling.

### 24.2. When Adding Nodes Rarely Improves Throughput

- A few partition keys receive most requests.
- Coordinators or client drivers route unevenly.
- Compaction backlogs or repairs are overloaded.
- Disk or network streaming is saturated.
- A table suffers from wide partitions/hot rows.
- RF was raised alongside nodes, inflating total replica work.
- `CL=ALL` or topology/availability constraints impose separate limits.

### 24.3. Partition Keys vs. Clustering Keys

Example:

```sql
CREATE TABLE events_by_device (
    tenant_id text,
    device_id text,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id),
        occurred_at,
        event_id
    )
);
```

Every event for one device shares the same **partition key**. `occurred_at` is a clustering column and does not split the partition across tokens.

One ultra-hot device can remain a bottleneck even after adding dozens of nodes.

### 24.4. Adding Time Buckets/Stripes

```sql
CREATE TABLE events_by_device_bucket (
    tenant_id text,
    device_id text,
    event_day date,
    stripe int,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day, stripe),
        occurred_at,
        event_id
    )
);
```

However, querying a device/day must read multiple stripes and merge. If history reads are the primary workload, this cost matters greatly.

### 24.5. Do Not Assume One Throughput/Node Number Across All Clusters

Cassandra performance depends on hardware, replication, tombstones, compaction strategy, row size, concurrency, and LWT usage. Benchmarks must reflect production workloads.

## 25. MongoDB: Adding Shards Differs from Adding Secondaries

A MongoDB sharded cluster splits collection data across shards. Each shard is typically a replica set; routers (`mongos`) route using the shard key.

### 25.1. Adding a Replica Member

Adding a secondary to a replica set can:

- Expand read-serving options under `readPreference`.
- Improve redundancy/failover depending on configuration.
- Add replication/storage overhead.

Yet if the same shard primary receives all writes for a key range, it **does not increase write-sharding parallelism**.

### 25.2. Adding a Shard

Can increase write-serving capacity if:

- The shard key distributes writes evenly.
- Balancer/resharding redistributes data and traffic.
- Each shard has independent resources.
- Routers and indexes do not bottleneck.
- Workloads are not dominated by cross-shard transactions/queries.

### 25.3. Monotonically Increasing Range Shard Keys

For example, a collection range-sharded by `createdAt`. New inserts continually have higher timestamps and pile onto the tail chunk. **Adding shards to hold older chunks rarely relieves the hottest tail range.**

Hashed shard keys with diverse values spread inserts, yet range queries can turn into scatter-gather. Evaluate compound keys and query targeting for your engine/version.

### 25.4. The Shard Key Can Be an Architectural Bottleneck

A schema with a poor shard key is costly to fix after data grows huge. Online resharding, backfills, indexes, and cutovers consume resources; never treat adding shards as a substitute for shard-key design.

## 26. DynamoDB: Capacity Is Managed Yet Keys Still Dictate Load

DynamoDB is a managed NoSQL service; applications do not directly "add DB nodes." Instead, you configure throughput mode, capacity, and data model while the service manages physical partitions within product capabilities.

### 26.1. On-Demand/Provisioned Capacity Does Not Fix Low-Cardinality Keys

If a base table has:

```text
PK = STATUS#PENDING
SK = timestamp#eventId
```

and most writes hit the same logical key, increasing table provisioned capacity does not guarantee linear scaling. You can still hit physical partition, hot-key/range, and adaptive capacity limits.

### 26.2. Adaptive Capacity and Split-for-Heat

DynamoDB includes adaptive capacity and heat-based physical partition splitting under certain conditions. Therefore, never assert dogmatically that "one partition key always maps to one indivisible physical partition."

Still, load splitting depends on **sort-key patterns, access patterns, indexes/LSIs, and service limits**. Measure in practice rather than assuming autoscaling cures every hotspot.

### 26.3. Global Secondary Indexes Can Bottleneck

A base table with `PK=eventId` distributes well, while a GSI has `GSI_PK=status` with few values. The index write path can run hot and trigger throttling/lag.

Measure capacity for **both the base table and all GSIs**, not just raising base-table units.

### 26.4. Application Responsibilities

Even though the service abstracts nodes, developers must still:

- Choose sufficiently diverse partition keys.
- Avoid hot partitions/keys.
- Use conditional updates for invariants.
- Respect item/transaction capacity limits.
- Monitor read/write units and throttling.
- Optimize query fan-out and index schemas.
- Enforce idempotency on retries.
- Track Contributor Insights or equivalent metrics where appropriate.

## 27. Redis Cluster: Node Count and 16,384 Hash Slots

Redis Cluster partitions keys across hash slots assigned to nodes. In the standard model, keys route to one of **16,384 hash slots**.

### 27.1. Adding Masters and Resharding Slots

When adding a master node, hash slots must be migrated so the new node takes data/traffic. Adding a replica to an existing master does not increase write ownership for those slots.

### 27.2. Hash Tags Can Defeat Distribution

Keys:

```text
cart:{tenant17}:001
cart:{tenant17}:002
cart:{tenant17}:003
```

share hash tag `tenant17` and map to the same hash slot despite differing suffixes. One very hot tenant can overload that slot.

### 27.3. One Large Redis Key Does Not Auto-Split Fields

```redis
HSET tenant17:events event1 "..."
HSET tenant17:events event2 "..."
```

All fields reside inside **one single Redis key**. Adding masters does not scatter hash fields across slots.

### 27.4. Multi-Key Commands Have Trade-Offs

Spreading keys across slots improves distribution yet constrains multi-key operations under **cross-slot rules**. Choose between local multi-key atomicity and parallel write distribution.

### 27.5. Persistence and Replication

Redis benchmarks using in-memory ACKs alone differ from tests with AOF/persistence, replication, failover, `WAIT`, and latency guarantees. Never compare differing configurations and credit all gains to node count.

## 28. Bigtable and Sorted Row Keys

In Bigtable, row keys are ordered lexicographically and split into tablets/ranges.

If row keys start with an ascending timestamp:

```text
2026-11-14T10:00:00.001Z#eventA
2026-11-14T10:00:00.002Z#eventB
2026-11-14T10:00:00.003Z#eventC
```

new writes concentrate in one region of the keyspace. Adding nodes while the write frontier stays hot on one range may not deliver expected gains.

### 28.1. Dispersal Prefixes

A key such as:

```text
stripe#07#tenant17#device42#2026-11-14T10:00:00.001Z
```

can spread writes if `stripe` comes from a field varying across events. However, querying by tenant/time requires scanning multiple prefixes.

### 28.2. Conditional Node Scaling

Bigtable allows scaling node counts/cluster capacity per service settings, yet actual throughput depends on key schemas, tablet distribution, node CPU, disk/compaction, and access patterns. Never treat node count as an unconditional capacity multiplier.

## 29. Consensus/Metadata Systems: Adding Members Does Not Necessarily Raise Write Capacity

A cluster using Raft or consensus for **one replicated state machine** relies on a leader and quorum commits.

Increasing members from 3 to 5 in **the same consensus group** does not increase independent state machines; every write still goes through the same log leader and replication protocol.

That may:

- Improve fault tolerance or topology resilience depending on quorum policy.
- Raise replication/coordination overhead.
- Make write latency depend on more members in certain scenarios.
- Fail to scale write throughput linearly.

To scale write throughput across many keys, you typically need **multiple independent consensus groups/shards** rather than enlarging one group. Multiple groups, however, increase routing, balancing, and cross-group transaction complexity.

### 29.1. Do Not Infer "More Nodes = More Writes" for Consensus Leaders

A leader processing 50,000 log entries/s will not automatically hit 100,000/s when increasing followers from 2 to 4. Inspect leader CPU/network/storage and the number of groups served.

### 29.2. Read Scaling Differs from Write Scaling

Follower reads can be supported with read-index/lease/consistency modes, yet if followers must coordinate with the leader/quorum on every read, adding followers may not scale read throughput linearly.

## 30. Separating Write-Heavy and Read-Heavy Workloads

One NoSQL cluster often serves concurrently:

- Transactional point writes.
- Point reads.
- Range scans.
- Full-table analytics.
- Search indexing.
- CDC/backups.
- Background compaction/repair.

If 1% of requests are ultra-expensive scans saturating disks, adding nodes may not help if scans still hit many partitions or the coordinator.

### 30.1. Workload Isolation

Options:

- Dedicated read replicas for analytics when supported by the engine.
- Separate roles for OLTP datastores and OLAP/warehouses.
- Search indexes serving text queries, updated eventually.
- Capped concurrency for background exports.
- Per-tenant rate limiting.
- Prioritizing transactional workloads.
- Incremental aggregation instead of full scans.

### 30.2. Be Careful With Eventual Read Models

An eventual aggregate table may suit dashboards, yet must never serve as the source of truth authorizing withdrawals or exceeding quotas.

Scale-out must preserve **correctness of critical operations**, not merely lower latency.

## 31. Benchmark With Realistic Skewed Distributions, Not Uniform Random Alone

A load test generating uniformly random keys makes hashed partitioning look great. Real production may feature:

- One tenant generating 60% of traffic.
- One viral flash-sale product.
- One status index absorbing 95% of writes.
- One stream with sequential timestamps.
- Replay bursts from offline devices.
- Contended updates on one counter.
- Retries after a network partition.
- One shard rebalancing mid-load.
- Large batch jobs during peak hours.

### 31.1. Three Essential Workloads

**Uniform:** many keys at comparable frequency. Measures the system's upper bound under ideal key distribution.

**Skewed:** e.g., 80% of operations hitting 1% of keys. Exposes hot keys and noisy neighbors.

**Sequential/range-local:** continuously ascending new keys. Exposes hot ranges in range-sharded systems.

Never conclude linear throughput scaling from uniform benchmarks when production is skewed.

### 31.2. Match the Real Operation Mix

Production example:

```text
60% point writes
25% point reads
10% range queries
 5% multi-item transactions
```

A 100% point-read benchmark does not predict write-mixed throughput. The mix must reflect real data sizes, indexes, payloads, RF, consistency, and transaction coverage.

### 31.3. Measure "Successful Business Operations"

If 100,000 requests are sent, 20,000 return `429`, and 10,000 retries fail, successful throughput is **not** 100,000/s. Categorize:

- Sent/attempted.
- Accepted but pending.
- Committed/acknowledged.
- Business condition failed.
- Throttled.
- Timeout/error.
- Duplicate retry.
- Compensated/reconciled.

## 32. Closed-Loop vs. Open-Loop Load Generation

### 32.1. Closed-Loop

A fixed pool of virtual users sends requests, waits for responses, and then sends the next.

When the server slows down, virtual users send fewer requests; offered load drops with latency, easily hiding saturation.

### 32.2. Open-Loop

Clients target a fixed arrival rate, e.g., 10,000 requests/s regardless of slow responses. If the server falls behind, queues and timeouts appear.

Open-loop tests resilience against external traffic rates, yet requires **sufficient load-generator capacity** to avoid artificial dropped iterations.

### 32.3. Coordinated Omission

If a benchmark records latencies only for requests actually sent after prior requests finished, stalls where the server hung are underreported.

Measure end-to-end against expected arrival schedules, queueing, and failed/dropped requests. Never report clean p99 when intended user requests were delayed by a blocked generator.

## 33. k6 Example: Generating Load With a Hot Tenant and Constant Arrival Rate

The example below is an **experimental harness** for an internal HTTP API; it creates no database schema. Replace the endpoint and verify authorization for your test environment; never run high arrival rates against production without approval.

```javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    writes: {
      executor: "constant-arrival-rate",
      rate: 2000,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 200,
      maxVUs: 1000
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(99)<500"]
  }
};

export default function () {
  const isHotTenant = Math.random() < 0.8;
  const tenantId = isHotTenant
    ? "hot-tenant"
    : "tenant-" + Math.floor(Math.random() * 100000);

  const eventId =
    String(__VU) + "-" + String(__ITER) + "-" + tenantId;

  const body = JSON.stringify({
    tenantId,
    eventId,
    occurredAt: new Date().toISOString(),
    payload: { value: 42 }
  });

  const response = http.post(
    "https://example.internal/v1/events",
    body,
    {
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": eventId
      },
      timeout: "3s"
    }
  );

  check(response, {
    "write acknowledged": (r) => r.status === 200 || r.status === 201
  });
}
```

### 33.1. Caveats to Note

- `https://example.internal` is an illustrative placeholder, not a real endpoint.
- `__VU` and `__ITER` only build convenient per-run IDs; multi-generator tests need a globally unique ID policy if required by the workload.
- Measuring `http_req_failed` alone may not distinguish committed vs. queued if the API returns 202.
- `check` does not verify final data correctness; query the operation ledger or business invariants directly.
- Does not isolate retries and dropped iterations, which must be tracked separately.
- Results depend on client/network capacity; verify actual offered load.
- 5 minutes may be too short to hit steady-state compaction/repair; run longer when needed.
- Never ramp request rates abruptly enough to disrupt customer-facing environments.

### 33.2. Test Runs

Execute these scenarios:

1. Uniform 2,000/s.
2. 80% hot tenant at 2,000/s.
3. Sequential range keys at 2,000/s.
4. Step up arrival rate until SLAs break.
5. Repeat at a larger cluster size with **the same schema and consistency**.
6. Also measure query fan-out, index backpressure, p99, retries, and backlogs.

**The goal is not merely the highest RPS**, but explaining why throughput increased or failed to increase as N changed.

## 34. Java 17: Computing Speedup and Efficiency from Benchmark Results

The Java snippet below computes solely over measured **`(node count, throughput)`** pairs at the same SLA. It does not run load tests or verify consistency.

```java
import java.util.List;

public final class ScaleOutSummary {
    record Run(int nodes, double completedOpsPerSecond) {}

    public static void main(String[] args) {
        List<Run> runs = List.of(
            new Run(1, 5_000),
            new Run(2, 9_000),
            new Run(4, 16_000),
            new Run(8, 24_000),
            new Run(16, 28_000)
        );

        double baseline = runs.get(0).completedOpsPerSecond();

        System.out.printf(
            "%5s %14s %12s %12s%n",
            "Nodes", "Ops/s", "Speedup", "Efficiency"
        );

        for (Run run : runs) {
            double speedup = run.completedOpsPerSecond() / baseline;
            double efficiency = speedup / run.nodes();

            System.out.printf(
                "%5d %14.0f %11.2fx %11.1f%%%n",
                run.nodes(),
                run.completedOpsPerSecond(),
                speedup,
                100.0 * efficiency
            );
        }
    }
}
```

Numbers in the program are illustrative examples. If a benchmark includes errors or timeouts, count only **contract-compliant completed operations**. If the baseline is a three-replica cluster, measure consistently by actual nodes or **write-serving shards** without mixing unit types.

### 34.1. Never Report Average Throughput Alone

A production report should include:

- p50/p95/p99 distributions.
- Rates of 2xx/4xx/5xx by semantics.
- Commit rate and aborted transactions.
- Node utilization.
- Shard imbalance.
- Cache hit rate.
- Replication/compaction backlog.
- Rebalance state.
- Data durability/consistency contract.
- Total cost.

## 35. Procedure for Scaling Test from 4 to 8 Nodes

### Step 1 — State a Hypothesis

Example:

> "All 4 nodes exceed 80% CPU at 20,000 writes/s, top-shard write skew is under 1.2, clients can generate over 40,000/s, and routers/network have headroom. Adding 4 nodes and rebalancing will raise throughput at p99 < 150 ms."

A hypothesis must carry **falsifiable numbers**, not merely "add nodes to go faster."

### Step 2 — Lock Workload and Contract

- Same dataset size or documented growth.
- Same data distribution.
- Same schema/indexes.
- Same payload.
- Same RF/write concern/read concern.
- Same retry and timeout policies.
- Same business invariants.
- Same cluster topology/failure zones aside from node count.
- Same load-generation methodology.

### Step 3 — Measure the 4-Node Baseline

Step offered load upward. Find **capacity at SLA**, not a 1-second peak:

```text
10k/s -> p99 50ms, errors 0%
15k/s -> p99 65ms, errors 0%
20k/s -> p99 120ms, errors 0.2%
25k/s -> p99 700ms, timeouts 5%
```

With SLA p99 < 150 ms and errors < 1%, baseline is ~20k/s under these hypothetical numbers, pending steady-state verification.

### Step 4 — Add Nodes Under Control

- Ensure sufficient disk/CPU/network.
- Align availability zones/replica placement.
- Join members in the proper role.
- Monitor rebalancing/streaming.
- Throttle background network/disk load.
- Do not simultaneously change shard keys, RF, or index definitions if isolating the node-count effect.

### Step 5 — Wait for Steady State

Never take the first few minutes with cold caches and streaming as real capacity. Verify:

- New nodes hold ownership/traffic.
- Replication lag has stabilized.
- Compaction backlog is not growing unboundedly.
- Caches are warmed.
- Migration bottlenecks have cleared.
- Clients/routers refreshed routing metadata.

### Step 6 — Re-Run the Exact Same Test

Find the new throughput at SLA. Example:

```text
4 nodes -> 20k/s
8 nodes -> 33k/s
```

\[
S(8\mid4)=33/20=1.65
\]

\[
E(8\mid4)=\frac{1.65}{2}=82.5\%
\]

This is a positive result if p99/errors/correctness all pass and cost fits budget.

### Step 7 — Analyze Whatever Did Not Scale

Why did it not reach 40k/s?

- Did load skew rise?
- Did router CPU hit 100%?
- Index throttling?
- Higher replication traffic?
- More cross-shard queries?
- Tenant hot key?
- Cache misses?
- Background compaction?
- Undersized client load generator?

### Step 8 — Test Failover

An 8-node cluster may sustain 33k/s when healthy, yet drop capacity after losing an availability zone. Verify failure headroom instead of reporting healthy steady-state throughput alone.

## 36. Impact of Autoscaling

Autoscaling adjusts nodes or provisioned capacity from metrics, yet distinguish:

- **Detection delay:** time for metrics to reflect rising load.
- **Provisioning delay:** booting/configuring new nodes.
- **Rebalance delay:** moving data/ownership.
- **Warm-up delay:** cold caches/JIT/indexes.
- **Scale-in risk:** removing nodes during peaks or repairs.

### 36.1. Autoscaling Does Not Fix a Single Hot Key

If one key receives 50,000/s through a serial resource, adding nodes does not split the key. Autoscalers may keep adding nodes while throughput stays flat and bills soar.

### 36.2. Set the Right Triggers

Monitor:

- p95/p99 latency.
- CPU/IO/network saturation.
- Per-shard RPS and max/avg skew.
- Queue backlogs.
- Throttled operations.
- Replication lag.
- Disk utilization and growth rate.
- Time-of-day/burst forecasts.

Scaling only when average CPU > 80% misses one shard pinned at 100% CPU while others sit at 20%.

### 36.3. Scaling In Is Harder Than Scaling Out

Removing nodes must ensure:

- Data migrates safely.
- RF/quorums remain satisfied.
- Surviving nodes have enough disk/IO/CPU.
- Compaction/repair retains headroom.
- No new hot placement is created.
- Route/leader migrations complete cleanly.

Never remove nodes solely due to low average utilization if some shards are near their ceilings.

## 37. Cost and Marginal Efficiency

Adding nodes costs:

- Compute/instances.
- Storage/replicas.
- Cross-replica/cross-zone networking.
- Backups and snapshots.
- Operations/monitoring.
- Index/rebalancing overhead.
- Licensing (product-dependent).
- Tail latency/availability risk as topology grows complex.

A pragmatic metric:

\[
CostPerMillion=
\frac{Cost_{\text{interval}}}
{\text{completed eligible operations}/10^6}
\]

If throughput rises 20% while cost doubles (100%), evaluate whether that scale-out is worthwhile.

### 37.1. Never Quietly Trade Consistency to Cut Cost

Lowering quorum or durability can raise RPS, yet changes the problem entirely. When workloads demand strong guarantees, cost optimization must preserve the contract.

### 37.2. Throughput per Dollar Is Not the Whole Story

Financial/authorization systems may accept lower throughput to safeguard invariants. Analytics platforms may prioritize cost/read throughput. Weight priorities by business SLOs and failure consequences.

## 38. Scalability Under Failures

A scale-out design must keep working when:

- A data node dies.
- A rack/zone is isolated.
- A leader steps down.
- Inter-replica networking slows down.
- Repairs take longer than expected.
- Clients retry in waves.
- One tenant triggers a flash crowd.

### 38.1. Post-Failover Capacity

If a cluster runs at 85% CPU evenly before failure, losing 25% of capacity pushes survivors past 100% load, triggering queues and timeouts.

Budget headroom for the **committed degraded topology**, not just healthy node counts.

### 38.2. Scale-Out Does Not Alter CAP Limits

Adding nodes does not let all sides of a partition commit strong writes. Under quorum rules, a side lacking quorum still rejects or times out.

If the application relaxes consistency to accept minority writes, that is a **guarantee change**, not mere throughput scaling.

### 38.3. Stale Leaders and External Side Effects

A paused worker/old leader can keep issuing writes after ownership moved. For job/coordination workloads, use fencing tokens and target-side guards when invariants require them, not merely extra replicas.

## 39. Testing Correctness Under High Load

A benchmark boasting 100,000 requests/s is meaningless if operations duplicate, drop, or violate invariants.

### 39.1. Idempotency Testing

Clients send the same logical event ID repeatedly on retries.

Expected:

- No duplicate valid effects beyond business semantics.
- Retries follow the same routing policy/partition.
- Operation ledgers or conditional creates work properly.
- Committed operation counts **exclude retries** from looking like new operations.

### 39.2. Invariant Testing Under Hot Keys

Inventory for one product has 1 unit left while thousands of concurrent buyers place orders.

Expected:

\[
confirmedReservations \leq 1
\]

If sharded counters or weaker consistency let two buyers confirm, that is a failure regardless of high RPS.

### 39.3. Data-Loss Testing During Scaling/Rebalancing

While shards move:

- Send writes with stable IDs.
- Record ACKs and versions.
- Inject failover mid-streaming.
- Read back via the authoritative path.
- Check counts/checksums and missing operations.
- Verify zero lost acknowledged writes outside the agreed failure model.

### 39.4. Scan/Fan-Out Testing

One query over 30 days × 32 stripes generates 960 subqueries. With 100 concurrent users, the backend faces 96,000 subqueries.

Enforce bounded fan-out, query budgets, cancellation, and pagination; adding data nodes does not grant unlimited router capacity.

## 40. Metrics Table to Track Before and After Scale-Out

| Metric | Question |
|---|---|
| `completed_ops_per_second` | True successful business throughput? |
| `offered_requests_per_second` | Are clients generating enough load? |
| `failed_requests_per_second` | How many errors/throttles/timeouts? |
| `read_p99_ms` / `write_p99_ms` | Does tail latency still meet SLA? |
| `max_shard_rps / avg_shard_rps` | Is load distributed evenly? |
| `top_key_request_share` | Is there a hot logical key? |
| `node_cpu_p95` | Is CPU hitting a ceiling? |
| `disk_iops/utilization` | Is I/O saturated? |
| `network_egress_bytes` | Are replication/scatter consuming network? |
| `replication_apply_lag` | Are replicas keeping up? |
| `compaction_backlog` | Is background work piling up? |
| `index_throttle_rate` | Are secondary indexes throttling? |
| `cross_shard_transaction_rate` | Is coordination overhead climbing? |
| `transaction_abort_retry_rate` | Are contention/isolation causing retries? |
| `query_fanout_p95` | How many shards does each user request hit? |
| `rebalance_bytes_remaining` | Have new nodes received data/traffic? |
| `client_dropped_arrivals` | Is the load generator dropping requests? |
| `queue_oldest_age` | Are accepted requests backing up? |
| `invariant_violation_count` | Did added capacity preserve correctness? |
| `cost_per_million_commits` | Did economic efficiency improve or degrade? |

### 40.1. Place Charts Side by Side

A good dashboard displays:

- Offered vs. completed RPS.
- p99 latency.
- Error/throttle rates.
- Node count and shard count.
- Top-shard/average imbalance.
- CPU/IO/network.
- Index/replica lag.
- Rebalance phase.
- Cost.

Looking only at throughput and node-count lines easily misleads.

## 41. Signals to Stop Adding Nodes and Fix Architecture

1. Cluster just added nodes, yet one shard stays near 100% CPU.
2. Top key takes a huge share of traffic and remains unsplit.
3. Quorum/transaction coordination saturates before data nodes.
4. Index writes throttle while base tables sit idle.
5. p99 climbs with node count due to fan-out/communication.
6. Rebalancing runs nearly continuously.
7. Replication/compaction backlogs grow in steady state.
8. A single router/coordinator handles all requests.
9. Throughput gain is far smaller than node cost increase.
10. APIs rely on stale read models for hard invariants.
11. Load generators fail to drive enough demand to measure capacity.
12. Replicas increased without adding independent write partitions.
13. All writes hit the same global counter or lock.
14. Adding nodes makes cross-shard transactions more frequent.
15. Every query scans all shards.

When these appear, shift from asking "how many nodes to add?" to **"which processing path cannot scale, and why?"**

## 42. Common Mistakes

| Mistake | Why is it wrong? | Better approach |
|---|---|---|
| "Doubling nodes = doubling RPS" | Contention/coordination/skew exist | Measure speedup/efficiency |
| Adding nodes before clients offer enough load | Throughput stays flat for lack of demand | Check load generators |
| Counting only requests sent | Includes timeouts/queues/retries | Count committed eligible operations |
| Measuring only average latency | p99 can be terrible | Measure percentiles and SLA |
| One hot key yet hashing across more nodes | Hashing the same key routes identically | Stripe/redesign the model properly |
| Ascending range keys | Writes pile onto the frontier | Hashed placement/dispersal prefixes |
| Even byte counts mean even load | Hot reads/writes can skew sharply | Measure per-shard RPS |
| Adding replicas to add write owners | Replicas differ from shards | Add shards/change routing if needed |
| Raising RF at the same time and crediting nodes | Write cost changed | Keep RF fixed in benchmarks |
| Measuring mid-rebalance | New nodes have cold caches/streaming | Separate rebalance/warm-up/steady state |
| Using uniform random keys for all tests | Misses production skew | Test hot tenants/sequential/bursts |
| Ignoring secondary indexes | GSIs/indexes can bottleneck | Measure the entire write path |
| Adding DB nodes when API pools bottleneck | Bottleneck sits in another layer | Profile end-to-end |
| Every write touching every shard | Coordination overhead scales with N | Targeted writes, narrow transactions |
| Increasing stripes infinitely | Read fan-out and cost explode | Find the balance point |
| Changing salt on retries | Creates duplicates and hurts lookups | Stable IDs/routing versions |
| Using eventual sharded counters for quotas | Can exceed quota | Guards/escrow/transactions |
| Weakening consistency during load tests | Alters correctness contract | Keep identical semantics |
| Skipping failover headroom tests | Losing a node in production saturates survivors | Test degraded topologies |
| Unbounded queues/retries | Creates overload amplification | Backpressure and budgets |
| Trusting autoscale to cure hot partitions | New nodes do not split logical keys | Fix partition design |
| Ignoring cost-per-operation | Paying much more for tiny gains | Compute marginal ROI |
| Scaling in based on average CPU | Some nodes stay hot | Monitor max/hot shards |
| Skipping post-rebalance data checks | Gaps/duplicates can slip in | Audit IDs and invariants |

## 43. Practice Exercises

### Exercise 1 — Speedup and Efficiency

A system sustains 6,000 writes/s on 2 nodes, 10,000/s on 4 nodes, and 14,000/s on 8 nodes, all at the same SLA.

**Tasks:**

1. Compute speedup of 4 nodes vs. 2.
2. Compute marginal efficiency of 2→4.
3. Compute speedup and marginal efficiency of 4→8.
4. Explain whether you can conclude 16 nodes will reach 28,000/s.

**Hint:** use $S(N\mid M)=X(N)/X(M)$ and $E(N\mid M)=S(N\mid M)/(N/M)$. Do not extrapolate linearly if bottlenecks shift.

### Exercise 2 — Amdahl

A pipeline has 15% non-parallelizable work and 85% distributable across nodes.

**Task:** compute the speedup upper bound at 8 nodes and as $N\to\infty$.

**Hint:** $\frac{1}{0.15+0.85/8}$, infinite ceiling $1/0.15$.

### Exercise 3 — Hot Key

There are 10 shards, each with target capacity 5,000 writes/s. One key takes 40% of traffic.

**Task:** compute the system throughput ceiling imposed by this key if unsplit; compare against the ideal aggregate capacity of 50,000/s.

**Hint:** $X\leq5,000/0.4=12,500/\text{s}$, before other bottlenecks.

### Exercise 4 — Add Replicas or Add Shards?

A MongoDB replica set has one primary and two secondaries. Workload is 90% writes and the primary is at 95% CPU.

**Question:** will adding two more secondaries increase write throughput? If moving to multiple shards, what conditions must hold?

**Hint:** secondary replication does not split key write ownership; shard key/capacity/balancing govern gains.

### Exercise 5 — Sequential Range

A MongoDB collection is range-sharded on `createdAt`; 5 shards are added yet new inserts still pile onto one shard.

**Task:** explain why and propose two schema alternatives along with query trade-offs.

**Hint:** hashed event IDs, compound keys/prefixes/time buckets; range scans may fan out.

### Exercise 6 — DynamoDB GSI

Base table `PK=orderId` distributes well; GSI `PK=status` has 95% of orders at `status=PENDING`.

**Task:** why does raising base-table capacity not automatically fix GSI throttling? Propose a read/index design.

**Hint:** indexes have separate partitioning/write paths and low cardinality; use `status#bucket#stripe` or an appropriate read model.

### Exercise 7 — Headroom Calculation

Peak traffic is 36,000 writes/s, measured unit capacity at current RF/consistency is 8,000/s at SLA; target utilization is 60%.

**Task:** compute the lower bound on capacity units and explain why failover/placement must still be factored in.

**Hint:** $\lceil36,000/(8,000\times0.6)\rceil=8$; measured units differ from node count under complex topologies.

### Exercise 8 — Hot Stream

One device sends 24,000 events/s, and each stripe benchmarks at ~3,000/s.

**Task:** choose the theoretical minimum stripe count and describe the read cost for 30 days using 16 stripes/day.

**Hint:** 8 theoretical stripes; $16\times30=480$ partition queries in a uniform layout.

### Exercise 9 — Rebalancing

After adding nodes, throughput drops 15% for 20 minutes and then rises 40% once settled.

**Task:** distinguish the phases and recommend when to measure capacity. Why should you not immediately roll back on seeing the 15% drop?

**Hint:** streaming/cold caches cause temporary overhead—watch safety bounds and progress; rollback depends on SLA and failure risk rather than accepting any arbitrary drop blindly.

### Exercise 10 — Load Generator

A load generator can emit at most 8,000 requests/s; both old and new systems complete 8,000 requests/s with different p99.

**Question:** can you conclude throughput capacity did not increase? What additional test is needed?

**Hint:** offered load never reached capacity; add generators/arrival rate until saturation.

### Exercise 11 — Query Fan-Out

One request queries all 64 shards and aggregates. After scaling to 128 shards, each shard scans less yet p99 rises.

**Task:** list likely causes and ways to reduce it.

**Hint:** coordinator fan-out, network round trips, slowest shard, query caching/preaggregation.

### Exercise 12 — Cross-Shard Transactions

A money-transfer workflow touches three shards. Adding shards raises point-write throughput, while transfer throughput barely moves.

**Task:** list possible bottlenecks and how to verify them.

**Hint:** coordination, lock/abort rates, leader CPU, transaction logs, network RTT, and concurrency conflicts.

### Exercise 13 — Failover Capacity

An 8-node cluster runs at 70% average utilization. If one zone loses 3 nodes without traffic dropping, what risks arise? Can you rely solely on `70% × 8/5` to declare it safe?

**Hint:** average utilization estimates rise, yet partition/replica placement, quorums, and hot shards impose non-linear constraints; run failover tests.

### Exercise 14 — Choosing a Scale-Out Action

A system shows these metrics:

```text
DB node CPU:           35% average
Coordinator CPU:       99%
Top shard / avg RPS:   1.1
Index throttle:        0
Cross-shard queries:   75%
Write throughput:      did not increase after adding nodes
```

**Task:** should you add more data nodes or optimize coordinator/query routing? Name verification metrics.

**Hint:** coordinator and query fan-out are prime suspects; try targeted queries, preaggregation, and adding coordinator capacity if supported.

### Exercise 15 — Designing a Complete Benchmark

Compare a 4-node vs. 8-node Cassandra cluster, `RF=3`, with:

- 60% writes, 30% point reads, 10% range reads.
- 70% of traffic from 5% of tenants.
- p99 latency SLO of 150 ms.
- Errors at most 0.5%.
- Must survive one node failure.

**Task:** design preparation, steady-state tests, failure tests, metrics, and pass/fail criteria.

**Hint:** hold CL/schema/key distribution fixed, let bootstrap/rebalance finish, measure skew, successful commits, and degraded capacity.

## 44. Decision Checklist Before Adding Nodes

### Workload and Targets

- [ ] Defined throughput as **completed operations meeting contract**?
- [ ] Offered load exceeds old capacity so gains can be measured?
- [ ] Locked read/write mix, record sizes, indexes, and dataset size?
- [ ] Defined p95/p99 latency, error rate, and correctness targets?
- [ ] Tested uniform, skewed, sequential, and burst workloads?
- [ ] Separated business conflicts from infrastructure errors?
- [ ] Evaluated query fan-out and cross-shard transactions?

### Data Distribution

- [ ] Are enough active partition keys present?
- [ ] Measured top 1/10/100 hot keys?
- [ ] Does the partition/shard key suffer sequential ranges or low cardinality?
- [ ] Is there an un-splittable ultra-hot tenant or item?
- [ ] Checked physical placement and split/migration mechanics?
- [ ] Do indexes/CDC/queues also distribute properly?
- [ ] If striping, measured read fan-out and routing/idempotency?

### Infrastructure and Coordination

- [ ] Identified whether the main bottleneck is CPU, disk, network, memory, or coordinator?
- [ ] Does adding nodes add **write-serving shards** or only replicas?
- [ ] Are RF, quorum, write concern, and durability held constant when comparing?
- [ ] Is there enough network/IO headroom for rebalancing?
- [ ] Have new nodes actually taken traffic/ownership?
- [ ] Measured p99 during and after warm-up?
- [ ] Monitoring replication/compaction/index lag?
- [ ] Checked services upstream and downstream of the DB?
- [ ] Verified capacity when a node/zone fails?

### Operations and Cost

- [ ] Recorded baseline and speedup/efficiency in consistent units?
- [ ] Computed cost per million eligible operations?
- [ ] Prepared rollout/canary/rollback?
- [ ] Do autoscale triggers look beyond average CPU?
- [ ] Tested failure recovery and retry storms?
- [ ] Have dashboards for hot shards, top keys, p99, and throttles?
- [ ] Have a migration plan if the shard key is poor?
- [ ] Verified data/invariants after rebalancing?
- [ ] Documented the conditions under which adding nodes **stops helping**?

## 45. References

For production decisions, always consult the **exact engine version, deployment topology, capacity mode, consistency guarantees, and benchmarks**:

- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — token ring, replication, partition keys, compaction, and node bootstrap.
- [MongoDB Sharding](https://www.mongodb.com/docs/manual/sharding/) — shard keys, balancer, range/hashed sharding.
- [MongoDB Hashed Sharding](https://www.mongodb.com/docs/manual/core/hashed-sharding/) — key placement.
- [MongoDB Read Preference](https://www.mongodb.com/docs/manual/core/read-preference/) — reading from primaries/secondaries.
- [Amazon DynamoDB Partition Key Design](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html) — throughput distribution.
- [Amazon DynamoDB Write Sharding](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-sharding.html) — suffixes/stripes.
- [Amazon DynamoDB Metrics](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/metrics-dimensions.html) — consumed capacity, throttling, and table/index behavior.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — hash slots, hash tags, and placement.
- [Redis Cluster Tutorial](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — scaling and resharding.
- [Cloud Bigtable Performance](https://cloud.google.com/bigtable/docs/performance) — node resources, workloads, and performance.
- [Cloud Bigtable Schema Design](https://cloud.google.com/bigtable/docs/schema-design) — row-key design and hotspots.
- [Google SRE Book](https://sre.google/sre-book/table-of-contents/) — capacity planning, overload, reliability, and monitoring.
- [k6 Documentation](https://grafana.com/docs/k6/latest/) — load profiles, arrival rates, metrics, and thresholds.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — data partitioning, replication, consistency, and scalability.

All throughput/node, latency, and stripe-count numbers in this lesson are **illustrative examples or calculations**, not vendor SLAs. Real limits must be verified on your service version and workload.

## 46. Conclusion

**Adding nodes increases throughput only when work can be distributed onto new resources without shared bottlenecks holding back the entire pipeline.**

A multi-node cluster does not equate to multiple independent write owners if all writes still funnel into one hot key, one tail range, one leader, one index, or one coordinator. Adding replicas can increase replication overhead; rebalancing can temporarily worsen latency; query fan-out and cross-shard transactions rapidly erode marginal returns.

A grounded scale-out decision must:

1. Define **completed throughput at identical consistency/durability and SLA**.
2. Measure offered load, p99, retries, queues, and invariant violations.
3. Locate bottlenecks across hot keys, ranges, shards, coordinators, indexes, disks, or networks.
4. Confirm enough independent routing units exist and placement can shift.
5. Add nodes in the right role, rebalance, and wait for steady state.
6. Measure speedup/efficiency and cost per successful operation.
7. Verify degraded topologies, data correctness, and recoverability.

The critical question is not **"How many machines do we add to hit 100,000 writes/s?"**, but **"Given our exact workload, key distribution, and consistency boundaries, which layer caps completed operations—and will new nodes actually remove that cap?"**
