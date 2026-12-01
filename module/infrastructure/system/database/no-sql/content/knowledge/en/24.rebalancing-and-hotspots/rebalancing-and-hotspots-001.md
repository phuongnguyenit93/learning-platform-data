# Distinguishing Storage Skew, Traffic Skew, and Query-Cost Skew

## 1. Why Does a "Hot" Shard Not Tell You the Root Cause?

In a distributed NoSQL system, data is distributed across **nodes**, **shards**, **partitions**, or an equivalent unit depending on the product. Ideally, no single component bears more resource load than it can serve while other components still have spare capacity.

However, three causes of imbalance are often conflated:

1. **Storage/data-size skew:** some nodes/shards store more bytes, documents, or physical data than the rest.
2. **Traffic/request-rate skew:** some nodes/shards/keys receive more read/write requests than the rest, even if their data size is small.
3. **Query-work/cost skew:** the request count may be low, yet a few queries, index accesses, or mutations consume massive amounts of CPU, I/O, memory, network, or internal work.

These are **three distinct axes**. A shard storing a lot of data does not necessarily receive many accesses. A hot key of just a few bytes can receive tens of thousands of requests per second. A query running once per minute can still cause a bottleneck if it scans a huge amount of data and performs a complex aggregation.

### 1.1. An Initial Picture

Suppose four shards run on nodes with the same capacity of 16 CPU cores:

| Shard | Data on disk | Requests/second | Average CPU/request | Equivalent CPU cores |
|---|---:|---:|---:|---:|
| S1 | 450 GiB | 100 | 4 ms | 0.4 |
| S2 | 150 GiB | 5,000 | 2.8 ms | 14 |
| S3 | 100 GiB | 25 | 450 ms | 11.25 |
| S4 | 100 GiB | 800 | 3 ms | 2.4 |

The numbers are illustrative only, treating CPU time/request as the shard's CPU work without accounting for background processes and other resources.

There are three completely different conclusions:

- **S1** has the most bytes, but is currently not the busiest node on CPU: leans toward **storage skew**.
- **S2** has the highest QPS, with cheap individual requests but high total work: leans toward **traffic skew**.
- **S3** has very low QPS, with overly expensive individual requests: leans toward **query-cost skew**.
- **S4** has moderate load.

If you only look at "which shard has the most GB" and move S1, you may **fail to resolve the CPU saturation on S2/S3**. If you only look at request rate, you miss S3.

**Rule:** until you know which resource is constrained and how much each request consumes, you cannot conclude why a shard is hot.

## 2. Definition of Storage Skew

**Storage skew** is the uneven distribution of stored data across the units being compared.

It can be measured by:

- Logical data size per partition/shard;
- Physical data bytes on disk;
- Bytes of indexes, SSTables/segments, metadata;
- Number of documents/rows/items;
- Size of WAL/commit log/tombstones;
- Replica size per node;
- Disk utilization ratio after subtracting required headroom.

Example:

~~~text
Cluster with four equal-capacity shards:

S1 ████████████████████  500 GiB
S2 ████                  100 GiB
S3 ████                  100 GiB
S4 ████                  100 GiB
~~~

S1 holds more data, but there is no evidence yet that it receives more requests.

### 2.1. Common Consequences

When a shard becomes too large:

- Disk usage and disk-full risk increase.
- Compaction, snapshot, backup, restore, or shard movement can take longer.
- Rebalancing must transfer many bytes, creating network/disk I/O.
- Index footprint can exceed memory/cache.
- Recovery after a node failure takes a long time.
- Full-shard scan duration can increase for certain access patterns.
- It becomes easier to hit product hard limits on partition/document/shard size, if any.

A 500 GiB shard that is rarely read may not have hit a CPU limit yet. Therefore, **capacity risk** must be separated from **request bottleneck**.

### 2.2. Logical Size Differs from Physical Size

A business item with a 1 KiB payload does not necessarily consume only 1 KiB on disk:

- There is metadata;
- Secondary indexes;
- SSTable/segment overhead;
- Tombstones and old versions;
- Replication;
- Compression;
- Temporary files during compaction;
- Write-ahead logging;
- Snapshots or backups retaining blocks.

When comparing, you must use **the same byte definition** and explicitly state whether replicas are included.

### 2.3. More Records Do Not Guarantee More Bytes

A shard with 10 million small documents can use fewer bytes than a shard with 100 thousand large documents. Looking only at `documentCount` easily leads to misdiagnosis.

### 2.4. Storage Skew Can Be Silent

A shard storing historical data grows every day while read QPS remains low. Current request P99 still looks good, yet when the disk nears full, the system urgently needs rebalancing or extra capacity. This is why capacity planning must be tracked independently of latency.

## 3. Definition of Traffic Skew

**Traffic skew** is the unevenness in **request rate** or the volume of accessed bytes/operations across the resources being compared.

Example:

~~~text
S1  100 req/s
S2  100 req/s
S3  9,000 req/s  <-- hotspot
S4  100 req/s
~~~

S3's data size may be small. If the partition key of a "viral product" always routes to S3, a single key or a single logical partition can make the entire shard hot.

### 3.1. Do Not Measure Only Total Requests/Second

You need to separate:

- Read requests/second;
- Write requests/second;
- Conditional writes/CAS/transaction attempts;
- Bytes read and bytes written/second;
- Request retries/second;
- Fan-out subrequests/second;
- Number of active connections;
- Cache hit/miss ratio;
- Request rate by key, tenant, logical partition, physical shard.

A system handling 1,000 mutations/second experiences very different load from 1,000 cache-hit reads/second.

### 3.2. Hot Key and Hot Partition

**Hot key:** a single key accessed disproportionately often.

~~~text
key product:P100 -> 9,000 req/s
all other keys   -> 100 req/s
~~~

**Hot logical partition:** multiple items sharing a partition key collectively attract heavy request volume; for example, all data of a large tenant routed by `tenantId=T1`.

**Hot physical shard:** the storage/coordination unit receiving high aggregate work from multiple logical partitions or from one overly hot logical partition.

These three concepts are related but not strictly equivalent.

### 3.3. Traffic Skew Can Be Time-Dependent

Examples:

- A promo code opens at 20:00;
- A livestream event drives everyone to read the same product;
- An ETL job scans data right at midnight;
- All IoT devices write to the "current minute" bucket;
- A tenant submits a large import for 15 minutes.

If you only look at a 24-hour average, a 5-minute spike can be completely masked.

### 3.4. Read Hotspot Differs from Write Hotspot

A read-hot key can be offloaded with caching or appropriate read scaling.

A write-hot key, especially one requiring strict ordering or conditional updates, is **harder to split**: all mutations may need to coordinate on the same authority/version. Naively replicating writable copies can break invariants.

## 4. Definition of Query-Cost Skew

**Query-cost skew** occurs when certain queries/operations consume disproportionately high resources relative to their request count.

Consider two requests:

~~~text
GET document by primary key:
  1 index/key lookup, returns 1 KB

SEARCH entire collection:
  scan 20 million documents
  filter, sort, aggregate
  return 20 result rows
~~~

Both count as **one request** on a QPS dashboard, yet their amount of work differs drastically.

### 4.1. Cost Has Multiple Components

An "expensive query" can consume:

- CPU time;
- Disk I/O or read amplification;
- Bytes of data scanned;
- Memory for sort/hash aggregation;
- Network bytes;
- Number of shards requiring fan-out;
- Number of index postings/rows/cells traversed;
- Deserialization/serialization cost;
- Lock/transaction contention;
- Number of round-trips to replicas;
- Compaction/write amplification caused by mutations;
- Consumption of billing/capacity units such as RU/RCU/WCU depending on the product.

**There is no single unified "query cost" metric across all NoSQL databases.** You must directly measure the bottlenecked resource and the metrics of the engine in use.

### 4.2. Few Requests, Yet Very Expensive

~~~text
Shard S1:
  10,000 point reads/s * 0.2 ms CPU ≈ 2 CPU cores

Shard S2:
  20 aggregations/s * 400 ms CPU ≈ 8 CPU cores
~~~

S2 receives **500x fewer** requests yet consumes **4x more** CPU in this example.

If you only compare QPS, S2 looks "very idle" even though its CPU is overloaded.

### 4.3. Query Cost Can Vary by Input

With the same endpoint `GET /customer/{id}/orders`:

- A small customer has 10 orders;
- A large customer has 5 million orders.

If the query lacks proper pagination/indexing, the same API route exhibits a highly skewed cost distribution by **tenant/customer cardinality**.

### 4.4. A Query That Is Cheap on Small Data Can Become Expensive Over Time

In the first month, a collection has 10,000 documents, so a full scan goes unnoticed. Two years later with 200 million documents, the same query can become a bottleneck. This links **growing storage** with **growing query cost**, yet they remain two distinct causes that must be measured separately.

## 5. All Three Forms of Skew Can Coexist

Do not treat the three types as mutually exclusive categories.

For example, a large tenant T1:

1. T1's data accounts for 60% of bytes → **size skew**.
2. T1 sends 50% of requests → **traffic skew**.
3. T1 also runs reports scanning large datasets → **query-work skew**.

You must identify which type is causing the primary **resource saturation** and which are merely contributing conditions.

### 5.1. Causal Chain

~~~text
Large tenant
   |
   +--> large data volume -------------> disk skew
   |
   +--> many users --------------------> traffic skew
   |
   +--> unindexed queries -------------> query-cost skew
                                              |
                                              v
                                    CPU / I/O overload
                                              |
                                              v
                                    p99 latency spikes
~~~

Changing the shard key can spread data and requests, yet **an unindexed query remains expensive**. Adding an index can reduce per-request cost, yet a hot key still concentrates tens of thousands of writes onto one partition.

### 5.2. Write Multi-Layered Conclusions

Instead of writing:

> "S3 is hot due to shard imbalance."

write:

> "S3 holds 12% of data and receives 3% of requests, yet consumes 47% of read CPU; mostly driven by the `customerSummary` aggregation scanning an average of 2.1 million documents/request."

The second conclusion leads to a concrete action whose effect can be measured.

## 6. Units of Observation: Node, Shard, Partition, Key, and Tenant

A major problem is dashboards aggregating at the wrong level.

### 6.1. Node

A node has physical CPU, RAM, disk, network, and connection pools. Multiple shards on the same node share these resources.

~~~text
Node A:
  Shard 1
  Shard 2
  Shard 3
~~~

High node CPU does not prove that all three shards are hot.

### 6.2. Physical Shard/Partition

The internal distribution and processing unit. One physical partition can contain many logical partitions. One node can host multiple shards on the same disk.

### 6.3. Logical Partition

In DynamoDB or Cosmos DB, the **partition key** represents a logical group of data; mapping to physical partitions changes with the service and over time. In Cassandra, the partition key determines token/replica placement; a partition can hold many clustering rows.

### 6.4. Business Key

A specific product, customer, room, wallet, order, or account can be a hot key.

### 6.5. Tenant

A large enterprise customer can consume resources across many keys and many shards. A "noisy neighbor" can exist even without a single standout key.

### 6.6. Query Pattern

The same query template can execute across many shards and slow down all nodes. If you only inspect a hot shard, you can easily miss a cluster-wide query generating heavy fan-out.

### 6.7. Mapping Table

| Observation | Next level to investigate | Example |
|---|---|---|
| One node has high CPU | Shards, query templates, background tasks on the node | Node A hosts a hot shard |
| One shard has high QPS | Partition/key/tenant distribution | Viral product P100 |
| One shard has high storage | Partition sizes and skew placement | Overly large historical partition |
| One endpoint has high p99 | Query plan, input size, fan-out | Per-tenant report |
| All nodes have high network | Scatter-gather queries, replication, rebalancing | Search across all shards |
| High disk usage but low QPS | Data, tombstones, compaction, indexes | Historical partition |
| Many tenants slowed by one tenant | Resource budget, rate limit, admission control | Bulk import |

**Investigate from node-level symptoms down to the key/query level; never jump from aggregate metrics to a root cause without separating layers.**

## 7. Formulas for Measuring Storage Skew

Suppose a cluster has $N$ equal-capacity shards. For shard $i$, denote:

\[
D_i = \text{physical or logical data bytes of shard }i
\]

Total bytes:

\[
D_{\text{total}} = \sum_{i=1}^{N} D_i
\]

Average:

\[
\overline{D} = \frac{D_{\text{total}}}{N}
\]

An intuitive index:

\[
S_D = \frac{\max_i D_i}{\overline{D}}
\]

If four shards have 450, 150, 100, 100 GiB:

\[
\overline{D}=200\ \text{GiB},\quad S_D=\frac{450}{200}=2.25
\]

The largest shard stores 2.25 times the average data volume.

### 7.1. Limitations of Max/Average

This ratio can be misleading when:

- Nodes have different disk capacities;
- Shard replicas are uneven;
- A node is rebuilding;
- Data has differing compression/index overhead;
- Newly created shards have not received data yet;
- Observing a snapshot mid-rebalance.

For heterogeneous nodes, compare **usage/available capacity** and headroom rather than absolute bytes.

### 7.2. Growth Matters as Much as Current State

Track:

\[
growth_i = \frac{\Delta D_i}{\Delta t}
\]

A 200 GiB shard growing at 25 GiB/day can be more dangerous than a stable 350 GiB shard if the node has little free disk space left.

### 7.3. Measure Storage Across Multiple Layers

Example:

| Metric | Explanation |
|---|---|
| Logical payload bytes | Application data |
| Stored data/index bytes | Internal data and indexes |
| On-disk allocated bytes | Actual file sizes |
| Replicated bytes | Total size after replication |
| Temporary/compaction headroom | Space required for maintenance |
| Backup/snapshot retention | Space held by retention policy |
| Disk free % | Actual free space |

You cannot use logical size for disk capacity planning if index/compaction overhead is large.

## 8. Formulas for Measuring Traffic Skew

Define:

\[
Q_i=\frac{\text{number of requests to shard }i}{\Delta t}
\]

Example:

~~~text
S1 = 100 req/s
S2 = 5000 req/s
S3 = 25 req/s
S4 = 800 req/s
~~~

Average:

\[
\overline{Q}=\frac{100+5000+25+800}{4}=1481.25
\]

Skew by max/average:

\[
S_Q=\frac{5000}{1481.25}\approx3.38
\]

Yet this is still a measure of **request count**, not reflecting the work per request.

### 8.1. Which Requests Are Counted?

One HTTP request can trigger multiple database requests. One scatter-gather query can hit 20 shards. A failed CAS can still consume reads/work. Retries are also new requests in terms of load.

You must define Q:

- External API RPS;
- Database operations per second;
- Replica messages/s;
- Query executions/s;
- Retry attempts/s;
- Scan pages/s;
- Index probes/s.

If dashboard A shows HTTP RPS and dashboard B shows database RPC/s, do not compare them directly.

### 8.2. Read/Write Split

\[
Q_i = Q_{i,\text{read}} + Q_{i,\text{write}}
\]

However, do not sum both types and assume equal cost. Display them separately and also measure read/write bytes.

### 8.3. Byte Rate

A shard receiving 100 req/s where each request reads 5 MiB has roughly 500 MiB/s of logical read volume. Another shard receiving 5,000 req/s where each request reads 1 KiB has only about 4.9 MiB/s. Request count reverses the ordering of read volume.

### 8.4. By Time Window

A hot key that bursts for only 30 seconds can disappear in a 30-minute average. Use both short and long windows:

- 10–60 seconds for spikes;
- 5–15 minutes for capacity/autoscaling;
- Hours/days for load cycles;
- Weeks/months for growth trends.

## 9. Formulas for Measuring Work Instead of Counting Requests Alone

For a shard, group operations into categories `j`, with:

- $\lambda_{ij}$: number of operations of type `j` on shard `i` per second;
- $c_{ij}$: average CPU-seconds per operation;
- $W_i$: CPU work per second.

\[
W_i=\sum_j \lambda_{ij}\times c_{ij}
\]

Example:

~~~text
Shard S2:
  5,000 point reads/s
  0.0028 CPU-s / read

W2 = 5000 * 0.0028 = 14 CPU-s/s
~~~

If the node has 16 logical cores usable for that workload, a rough estimate for utilization is:

\[
U_{\text{CPU}}\approx \frac{14}{16}=87.5\%
\]

This calculation is a **simplified model**. CPU scheduling, parallelism, GC, background work, and other bottlenecks can make actual performance non-linear.

### 9.1. Low-Request, Heavy-Work Shard

~~~text
Shard S3:
  25 queries/s
  0.45 CPU-s / query

W3 = 25 * 0.45 = 11.25 CPU-s/s
~~~

S3 has only 25 QPS yet needs roughly 11.25 equivalent CPU cores. Looking only at QPS can cause operators to misjudge how hot it is.

### 9.2. Work by Resource

You can define separate metrics:

\[
W^{CPU}_i,\ W^{IO}_i,\ W^{MEM}_i,\ W^{NET}_i
\]

Do not force everything into a single composite score before knowing which resource constrains throughput.

A query using little CPU yet holding 12 GiB of RAM to sort can cause an OOM even if `W^{CPU}` is small.

### 9.3. Per-Request Resource Usage Must Track Percentiles

Do not compute only average cost. For example:

- 99% of requests: 2 ms CPU;
- 1% of requests: 2 seconds CPU.

The mean may rise while still hiding tail latency and fairness issues. You need p95/p99 and top expensive query templates.

## 10. What Constitutes "High Query Cost"?

### 10.1. Examined/Returned Ratio

In document databases, a useful metric is:

\[
amplification = \frac{documentsExamined}{\max(documentsReturned,1)}
\]

For example, a query returns 20 documents yet must examine 2 million:

\[
\frac{2{,}000{,}000}{20}=100{,}000
\]

This is a strong signal that the access path is unsuitable, though not every large scan is wrong (e.g., batch analytics intentionally scanning the full dataset).

### 10.2. Read Bytes / Response Bytes

If a query returns 10 KiB yet reads 100 GiB from disk, query cost likely lies in scanning/sorting/aggregation.

### 10.3. CPU Time vs. Wall Time

- **CPU time**: amount of processing time on CPU;
- **Wall-clock latency**: time the user waits;
- **I/O wait**: time waiting on disk/network;
- **Queue time**: time waiting for a slot/worker;
- **Lock wait**: time waiting on concurrent resources.

A 20-second latency does not necessarily mean the query spent 20 seconds on CPU. It may have waited in a queue because the shard was overloaded.

### 10.4. Database Billing/Capacity Units

Some NoSQL databases use capacity/billing units such as read/write capacity units or request units. This cost can be useful for comparing requests, though you still need to understand its definition and enabled features.

**One request unit is not one millisecond of CPU.** Do not compare Cosmos DB RUs directly against DynamoDB RCUs or Cassandra CPU time.

## 11. Symptoms: Quick Identification via Metrics

| Symptom | Most likely cause | Needs verification |
|---|---|---|
| One shard uses 70% disk, normal QPS | Storage | Partition sizes, indexes, SSTables, growth |
| One key receives 80% writes, normal disk | Traffic | Write QPS/key, conditional conflicts |
| One endpoint runs rarely yet CPU is high | Query cost | Query profile, scan, sort, aggregation |
| One node has high CPU, all shards equal QPS | Other/background cost | Compaction, GC, index maintenance |
| High disk IOPS on node with many tombstones | Likely query cost and storage overhead | Tombstone scans, compaction |
| All shards spike CPU together during a report | Expensive scatter-gather query | Fan-out, coordinator, query profile |
| Disk grows steadily on one shard, not slow yet | Cumulative storage | Key distribution, retention, compression |
| Node hot after rebalance despite even bytes | Traffic or query cost | Hot keys, query mix, replica routing |
| One tenant increases p99 system-wide | Noisy neighbor | Cost/tenant, fair-share budgets |
| Read throughput spikes on cache misses | Traffic plus query cost | Hit ratio, cache stampede, fan-out |

This table is a **starting heuristic**, not a substitute for profiling or instrumentation.

## 12. Pitfalls of Looking Only at CPU or p99

### 12.1. High CPU Has Many Causes

- High QPS;
- Missing indexes on queries;
- Compaction;
- Index builds;
- Garbage collection;
- Encryption/compression;
- Rebalancing;
- Replication catch-up;
- Background analytics;
- Logging/serialization.

High CPU is only a **symptom**. You must inspect each category of work and its distribution across shards/queries.

### 12.2. High p99 Is Not Always Caused by Expensive Queries

A normally cheap point-lookup query can take 5 seconds because it waits in a queue behind a large report. In this case, measure **service time** and **queue time** instead of futilely optimizing the point lookup.

### 12.3. Non-Linear Queueing Effects

As utilization approaches saturation, tail latency typically rises sharply due to waiting time and load variance.

~~~text
Low load:         requests processed immediately
Medium load:      occasional queueing
Near saturation:  long queues, p99 surges
Overload:         timeouts -> retries -> deeper overload
~~~

Thus, CPU rising from 65% to 90% can impact latency far more than the raw percentage increase in CPU suggests.

### 12.4. One Hot Shard Slows Fan-Out Requests

If a query needs data from 10 shards, the final response may have to wait for the slowest shard. Then the overall query p99 can be dictated by the **straggler shard**, even if the other 9 shards are very fast.

## 13. Measuring Accurately When Data Has Multiple Replicas

Replication makes load attribution harder.

### 13.1. Replicated Storage

If a logical partition is 10 GiB and RF=3, total physical bytes across the cluster can exceed 30 GiB after overhead. Do not take total physical bytes and call that 30 GiB of unique business data.

### 13.2. Read Routing

A system may balance reads across replicas, but:

- Clients have read preferences;
- A replica is excluded from the read path;
- Quorum reads touch multiple replicas;
- Queries require the leader/authority;
- Region locality concentrates reads on nearby nodes.

Therefore, a **read-hot replica** does not necessarily mean a **cluster-wide hot logical key**.

### 13.3. Write Amplification

One logical write can generate:

- Multiple replica writes;
- WAL/commit log writes;
- Index updates;
- Compaction work;
- CDC/outbox events.

If you measure application QPS without accounting for replication/internal I/O, you can miss the real write cost.

### 13.4. Background Work Changes the Picture

A rebuilding replica can consume heavy network/disk even with low external QPS. Separate **foreground traffic** from **maintenance traffic**.

## 14. Skew Caused by the Partition Key

The partition key determines how data and requests are grouped/routed. Poor key design can create all three forms of skew.

### 14.1. Key Using Only `tenantId`

~~~text
PK = tenantId

Tenant T1:  80% of data
Tenant T2:  10% of data
Tenant T3:  10% of data
~~~

T1 can become an oversized or overly hot logical partition depending on the engine.

### 14.2. Monotonically Increasing Time Key

~~~text
PK = yyyy-MM-dd
SK = timestamp
~~~

All writes for the current day can concentrate into one partition/bucket. Yesterday is no longer hot, even though historical data volume is huge.

~~~text
2026-11-11 : 1 TiB, 0 writes/s
2026-11-12 : 1 TiB, 0 writes/s
2026-11-13 : 1 TiB, 0 writes/s
2026-11-14 : 20 GiB, 50,000 writes/s
~~~

Here, the **hot write partition holds the least data**.

### 14.3. Range-Based Distribution and Ascending Keys

If shard placement relies on ranges of a monotonically increasing key, new writes continually land in the last range. Older shards hold large data volumes yet receive almost no writes.

Hash distribution can spread diverse keys evenly, yet **does not split a single hot key** if all requests still target that same key.

### 14.4. Low-Cardinality Keys

For example, a partition key is simply `status` with three values `NEW`, `PAID`, `CANCELLED`. The system has only a few logical groups, and a crowded/hot group can become a hotspot.

### 14.5. High-Cardinality Keys with Skewed Traffic

`customerId` has millions of values, yet one large enterprise customer generates 40% of traffic. Having many total keys does not guarantee an even request distribution.

## 15. Single Partition Size vs. Total Shard Size

A 500 GiB shard may consist of:

- 500 partitions × 1 GiB;
- 5 partitions × 100 GiB;
- 1 partition × 450 GiB plus many small partitions.

These three structures require different remedies.

### 15.1. Many Moderate-Sized Partitions

You can move/reassign logical partitions or rebalance shards if the engine supports it. This is usually easier than splitting a single large key.

### 15.2. One Extremely Large Partition

A logical partition may be an indivisible unit depending on the engine/API. Moving the shard containing it to another node only **relocates the problem**, without shrinking that partition itself.

### 15.3. Bucketing

You can change the key from:

~~~text
PK = tenantId
~~~

to:

~~~text
PK = tenantId + "#" + month
~~~

or:

~~~text
PK = tenantId + "#" + bucketNumber
~~~

The goal is to bound size/load per partition. However, the split must match query patterns: if you frequently read **the tenant's entire history**, queries must fan out across buckets and then merge/sort/paginate.

### 15.4. Do Not Split While Forgetting Invariants

A tenant-wide quota counter previously lived in a single item; splitting it into 16 counters can raise throughput, yet **no longer protects the global quota** using per-bucket conditions alone. You need an allocator/quota reservation or shared authority when invariants are strict.

## 16. Time-Based Traffic Hotspot: IoT Example

A telemetry system:

~~~text
PK = deviceType + "#" + date
SK = eventTimestamp
~~~

If millions of devices all send data into the current-day key, write throughput can pile onto a single partition.

### 16.1. Keying by Device

~~~text
PK = deviceId + "#" + date
~~~

This spreads writes across many device IDs, reducing hot partitions if traffic is sufficiently distributed.

However, if a single device emits hundreds of thousands of events/second, the per-device key still runs hot.

### 16.2. Adding Buckets

~~~text
PK = deviceId + "#" + date + "#" + bucket
bucket = hash(eventId) % 16
~~~

This distributes writes, yet querying one device's history for a day must read 16 buckets and merge by timestamp.

### 16.3. Choosing Bucket Count With Evidence

Too few buckets fail to relieve load. Too many buckets increase read fan-out/metadata and cost. Base the decision on:

- Peak writes/s per device;
- Actual item/partition/shard capacity;
- Event size;
- Number of buckets needed for headroom;
- Common queries;
- Fan-out cost;
- Ability to change bucket count over time.

Do not arbitrarily pick `% 16` and treat it as a final solution.

## 17. Read-Hot Key: Caching Helps, With Known Limits

Suppose a product is viewed 50,000 times/second:

~~~text
GET product:P100 -> 50,000 req/s
~~~

If the public content changes infrequently, a cache can reduce reads hitting the source.

### 17.1. Read-Through Cache

~~~text
Client -> Cache
           |
           +-- hit --> return data
           |
           +-- miss -> NoSQL source -> cache result
~~~

A 99% hit ratio can significantly reduce source reads under the right conditions. Yet the cache itself can become a hotspot: a high-QPS Redis key on a single primary still requires adequate cache-tier distribution/capacity.

### 17.2. Cache Stampede

When a hot key's TTL expires, many concurrent requests miss the cache and hit the source.

~~~text
50,000 concurrent requests
           |
           v
       Cache miss
           |
           +--> 50,000 source reads
~~~

Mitigations:

- Request coalescing/single-flight;
- Jittered TTL;
- Stale-while-revalidate for data allowed to be stale;
- Prewarming;
- Local cache with proper invalidation;
- Rate limiting;
- Replicated read-only cache per region/edge.

### 17.3. Data That Cannot Be Arbitrarily Cached Stale

ACLs, balances, final inventory reservations, and checkout prices have different requirements from a public catalog. Caching must not weaken invariants or access control without an appropriate consistency protocol.

### 17.4. Do Not Apply Read Strategies to a Write Hotspot

If a key receives 20,000 writes/s, ordinary caching does not prevent mutation contention at the authority. You need a different design, such as per-key queueing, batching, or sharded counters with aggregation rules.

## 18. Write Hotspot: Choosing Solutions by Invariant

### 18.1. Aggregatable Counters

A view counter can be split:

~~~text
views:P100:bucket:0
views:P100:bucket:1
...
views:P100:bucket:15
~~~

Each request increments one bucket, and total reads compute:

\[
views(P100)=\sum_{b=0}^{15} views_b
\]

Suitable if the business accepts aggregation delay/read cost and does not require a single linearizable count at every instant.

### 18.2. Strict Quota Counters

If every voucher redemption must enforce total `used <= 1000`, splitting into 16 buckets with a local condition `used_b < 1000` **does not protect the global total**.

You may need:

- A quota allocator pre-issuing tokens to buckets;
- An authority holding the global quota;
- Transactions/conditional writes on the aggregate;
- A reservation ledger and reconciliation;
- Another appropriate admission-control model.

### 18.3. Workflows Requiring Ordering

If every update to Order O100 requires state ordering, a single-writer queue per `orderId` can reduce CAS contention, but must handle rebalancing, duplicate delivery, idempotency, and stale consumers.

### 18.4. Reduce Contention Before Adding Shards

A hot lock/unique claim cannot be solved merely by adding nodes if all requests contend on the same key. You need to:

- Reduce attempts/retries;
- Debounce/aggregate at the source;
- Apply valid batching;
- Use fair queueing;
- Use backoff with jitter;
- Split business operations if invariants allow.

## 19. Query-Cost Skew from Missing Indexes

A common cause of slow queries is not shard count, but the **wrong access path**.

### 19.1. MongoDB Example

Collection `orders` has many documents:

~~~json
{
  "_id": "O100",
  "tenantId": "T1",
  "customerId": "U42",
  "createdAt": "2026-11-14T09:00:00Z",
  "status": "PAID",
  "amountMinor": 250000
}
~~~

Query:

~~~javascript
db.orders.find({
  tenantId: "T1",
  customerId: "U42",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(50);
~~~

If only the `_id` index exists, the engine may have to examine many documents and perform a costly sort.

An index tailored to this specific pattern could be:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  customerId: 1,
  status: 1,
  createdAt: -1
});
~~~

This index only **illustrates the design direction**; you must evaluate selectivity, read/write workload, index size, and other queries.

### 19.2. Inspect Explain Instead of Guessing

~~~javascript
db.orders.find({
  tenantId: "T1",
  customerId: "U42",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(50)
  .explain("executionStats");
~~~

Inspect:

- `nReturned`;
- `totalDocsExamined`;
- `totalKeysExamined`;
- Winning plan;
- Scan/sort stages;
- Observed execution time.

Note that plans and metrics can vary across versions, cache/warm state, and test datasets.

### 19.3. Adding Indexes Has Costs

A new index:

- Increases disk footprint;
- Increases RAM/cache pressure;
- Increases write amplification;
- Consumes index build time;
- Can affect peak write throughput;
- Does not help other queries if predicates/sorts do not match.

This is an example where fixing **query-work skew** can worsen **storage skew**. After optimizing, re-measure all three axes.

## 20. Query-Cost Skew from Scans and Filters in DynamoDB

DynamoDB organizes access by keys. An unsuitable design may use `Scan` for queries that should be `Query` by access pattern.

### 20.1. Schema Example

~~~text
Table Orders
PK = tenantId
SK = orderId
~~~

To find the 50 newest PAID orders for a tenant, if the schema only has a random `orderId` sort key, filtering by status and sorting by `createdAt` can lead to reading many items and processing them in the application.

### 20.2. `FilterExpression` Does Not Replace Key Design

In DynamoDB, a `FilterExpression` in Query/Scan is applied **after data has already been read by the operation**, so do not expect a filter discarding 99.9% of results to reduce read capacity proportionally.

An access pattern may need:

- An appropriate composite sort key;
- A GSI for another access path;
- A materialized view table by status/time;
- Appropriate partitioning/bucketing;
- Pagination and result limits.

### 20.3. RCU/WCU and Hot Partitions

Inspect together:

- Consumed read/write capacity;
- Throttled requests;
- Logical partition key popularity;
- Item sizes;
- GSI write amplification;
- Traffic spikes;
- Query/Scan shape.

Service adaptive capacity or split-for-heat mechanisms can help **certain hot patterns**, yet you should **not assume** an infinitely hot single key will automatically be split while preserving an aggregate with conditional invariants.

### 20.4. A GSI Can Create Its Own Hotspot

The base table may be well balanced, while a GSI uses partition key `status="NEW"` with very low cardinality; every new order updates the same index segment. **A balanced base table does not prove secondary indexes are balanced.**

## 21. Cassandra: Wide Partitions, `ALLOW FILTERING`, and Tombstones

### 21.1. Wide Partitions Are a Storage Issue

Example:

~~~sql
CREATE TABLE events_by_tenant (
    tenant_id text,
    event_time timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (tenant_id, event_time, event_id)
);
~~~

A tenant T1 accumulates billions of events in a single partition. That partition can grow too large, and time-range reads become heavy.

### 21.2. Time-Based Bucketing

One option:

~~~sql
CREATE TABLE events_by_tenant_day (
    tenant_id text,
    event_date date,
    event_time timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (tenant_id, event_date),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id ASC
);
~~~

The partition key includes `tenant_id, event_date`. This bounds data per daily partition, fitting workloads that usually query by day or a narrow range. Very large tenants may still need an extra bucket.

### 21.3. Queries Not Matching the Schema

A CQL query filtering on a field outside the access path may have to scan/filter large amounts of data or be rejected by the database if disallowed. Using `ALLOW FILTERING` to force execution does not make the cost disappear.

### 21.4. Tombstone-Heavy Reads

A partition with heavy deletes/expired TTLs can accumulate many tombstones. Queries must traverse them on certain read paths, causing high I/O/CPU cost even when returning few rows.

This differs from a "high request rate" problem. A very rare query traversing many tombstones can be extremely slow.

### 21.5. Compaction Is a Background Cost

When data is continuously written/deleted, compaction can consume internal disk/CPU/network. A hot shard/node is not necessarily caused by a specific query, but by **write amplification and storage lifecycle**.

Do not blindly fix this by adding partitions or lowering `gc_grace_seconds`; examine the deletion model, repair safety, and compaction strategy.

## 22. Elasticsearch/OpenSearch: Shard Skew and Scatter-Gather Queries

Search engines distribute an index across shards. Separate:

- Which shard holds many documents/bytes;
- Which shard receives many search/index operations;
- Which queries have expensive aggregations/sorts/scoring;
- How many shards participate in each search.

### 22.1. Data Skew

An index with heavily skewed shard sizes can be hard to recover/rebalance. Analyze shard placement, routing, and index/segment counts.

### 22.2. Traffic Skew

If the application uses custom routing by tenant and tenant T1 is extremely hot, most queries can hit one corresponding shard even if overall index data is balanced.

### 22.3. Work Skew

An aggregation query on a high-cardinality field, an expensive sort/score script, or deep pagination can consume CPU/heap and degrade latency across the entire shard.

### 22.4. Fan-Out Cost

~~~text
Search request
    |
    +--> Shard 1
    +--> Shard 2
    +--> Shard 3
    +--> ...
    +--> Shard 40
    |
  Coordinator merges results
~~~

A single HTTP request can spawn 40 shard-level search operations. Low API QPS does not mean low total shard work.

### 22.5. Mitigation Directions

- Use proper routing when access patterns allow;
- Limit query complexity;
- Optimize filters, aggregations, and sorts;
- Use appropriate pagination such as `search_after`/PIT as needed;
- Pre-aggregate large metrics;
- Inspect query profiling and slow logs;
- Size shard count/shard size appropriately for the workload;
- Do not scale shard count indefinitely, as each shard carries overhead.

Do not run `force_merge` or change shard counts in production as an emergency quick fix without understanding the cost and risk.

## 23. Redis: Big Key and Hot Key Are Different Problems

### 23.1. Big Key

A key holding a very large list/hash/set can cause:

- Memory cost;
- Blocking or latency during expensive operations;
- Heavy network transfer when returning the full key;
- Difficulty moving/evicting;
- Slow commands whose cost scales with data size.

### 23.2. Hot Key

A small key such as:

~~~text
product:P100:summary -> 600 bytes
~~~

receiving 100,000 GETs/second can still overheat the node owning its slot.

### 23.3. Big + Hot

If a key holds 50 MiB and is also continuously fetched with GET, network and serialization load can become extreme.

### 23.4. Different Diagnostics

- For big keys: inspect value size/encoding, access patterns, partial retrieval, splitting structures, or TTL/lifecycle.
- For hot keys: inspect ops/s per key, cache replicas, local caches, read fan-out, and rate limiting.
- For expensive commands: inspect the Slow Log/latency diagnostics and operation complexity; an $O(N)$ operation on a large collection can be query-work skew.

Redis Cluster distributes keys across hash slots; a hot key is not automatically split across multiple nodes just by adding nodes to the cluster.

## 24. A Graph Example: A Supernode Does Not Necessarily Mean Many Queries

In a graph database, a node with millions of edges (*supernode*) can create massive traversal cost.

~~~text
User U1 --follows--> Celebrity C
User U2 --follows--> Celebrity C
...
Millions of edges
~~~

If a query runs:

~~~text
Find all neighbors of Celebrity C
~~~

it can consume heavy I/O, CPU, and memory even if executed only a few times per hour.

This can simultaneously be:

- Data skew in adjacency lists;
- Query-cost skew due to expanding traversals;
- Traffic skew if the celebrity node is accessed very frequently.

Remedies include depth/fan-out limits, traversal predicates, pagination, precomputed recommendations, or changing the data model depending on the engine. Do not just add graph nodes hoping the supernode disappears on its own.

## 25. Identifying Traffic Skew from Real Workloads

### 25.1. Top Keys Distribution

Do not count only the total:

~~~text
Total: 100,000 RPS
~~~

inspect:

~~~text
Top key product:P100:  40,000 RPS
Top key product:P101:  12,000 RPS
All others:            48,000 RPS
~~~

One key accounting for 40% of traffic is a major signal, especially if it routes to a shard that is hard to split.

### 25.2. Top Tenants

~~~text
T1: 70% RPS
T2: 10%
T3: 5%
Remaining: 15%
~~~

This can be a noisy-neighbor issue even when no individual key of T1 is particularly hot.

### 25.3. Hot Key vs. Hot Range

With range-based placement, a contiguous span of keys (such as timestamps near the present) can be hot rather than a single key. You need a heatmap by ranges/token buckets instead of only top keys.

### 25.4. Skew Metrics Must Avoid Cardinality Explosion

Do not attach `userId` or `orderId` with millions of values directly as labels on every Prometheus metric; that causes time-series explosion.

You can:

- Collect top-k heavy hitters via streaming/sampling;
- Log hashed/truncated keys in controlled diagnostic logs;
- Use histograms and per-shard counters;
- Track top tenants in a bounded way;
- Use distributed tracing with sampling.

Follow security policies and do not dump raw PII into logs merely to diagnose hotspots.

## 26. Three-Dimensional Heatmap: Shard × Time × Load Type

Summary tables can hide the cause. Heatmaps reveal when and where load concentrates.

~~~text
                 Time (each cell = 5 minutes)
             10:00  10:05  10:10  10:15  10:20

Shard S1      low    low    low    low    low
Shard S2      low    HOT    HOT    HOT    low
Shard S3      med    med    med    med    med
Shard S4      low    low    HOT    low    low
~~~

Build separate heatmaps for:

- Disk bytes/capacity;
- Read QPS;
- Write QPS;
- CPU seconds/second;
- Read bytes/second;
- Query examined/returned;
- p99 latency;
- Queue depth;
- Throttling;
- Compaction backlog.

### 26.1. Beware Heatmaps Using Only Absolute Numbers

If nodes have different CPU/disk capacities, inspect **percentage of usable capacity** and normalized saturation, not just raw request counts.

### 26.2. Correlate With Business Events

Annotate timestamps of:

- Marketing campaigns;
- Product launches;
- Tenant imports;
- Scheduled exports;
- Index rebuilds;
- Deployments;
- Rebalancing;
- Cache invalidations;
- Incidents/failovers.

A hotspot occurring right when an ETL job runs may be caused by the scan job, not rising customer traffic.

## 27. Diagnostic Workflow: From Symptom to Root Cause

### Step 1 — Confirm Real Saturation

Measure CPU, disk IOPS/latency, memory, GC, network, connections, request queues, throttling, and latency. Identify which resource hits its ceiling first.

### Step 2 — Pick the Right Comparison Level

Node, shard, logical partition, business key, tenant, or query template? Do not compare a node hosting 8 shards against a node hosting 1 shard without normalizing.

### Step 3 — Separate the Three Axes

Record for each unit:

~~~text
DataBytes
ReadOpsPerSecond
WriteOpsPerSecond
CPUSecondsPerSecond
ReadBytesPerSecond
Scan/ExaminedPerReturned
P95/P99Latency
BackgroundWork
~~~

### Step 4 — Group Queries

Rank top query templates by:

- Total CPU time;
- Total disk reads;
- Total RU/capacity units;
- Request count;
- p99 latency;
- Scan amplification;
- Lock wait;
- Fan-out count.

A query at 0.1% of RPS can consume 50% of CPU.

### Step 5 — Find the Root Cause from Query Plans and Key Distribution

- Wrong/missing index?
- Monotonic/hot partition key?
- Oversized tenant?
- Unbounded query without limit?
- Sort/aggregation spill?
- Scanning through tombstones?
- Hot GSI?
- Cache stampede?
- Retry storm?
- Compaction/repair/rebalance?

### Step 6 — Propose Fixes Matching the Skew Type

Choose an action only after obtaining evidence separating size, traffic, and query cost.

### Step 7 — Verify With a Representative Workload

Measure before/after across all three axes, verifying invariants and tail latency. Do not judge success solely by "more even disk usage" if p99 remains poor.

## 28. Decision Table for Addressing the Right Imbalance Type

| Primary cause | Usually appropriate action | Trade-offs to accept |
|---|---|---|
| One shard holds too many moderate partitions | Rebalance/reshard/move partitions | Network I/O, migration time, headroom |
| One logical partition is too large | Bucketing/splitting by access pattern | Read fan-out, migration, ordering |
| Monotonically increasing key range | Appropriate hashing/salting/time bucketing | More complex range queries |
| One read-hot key | Caching/replicated read path, request coalescing | Staleness, invalidation |
| One write-hot key | Batching, single writer, sharded counters if valid | Ordering, global invariant, read aggregation |
| One tenant sends too many requests | Rate limits, fair-share, tenant isolation | Throughput/latency of the large tenant |
| Query scans too much data | Index/schema redesign, selective queries | Index storage, write amplification |
| Expensive aggregation/sort | Preaggregation, result limits, query controls | Freshness, storage, workflow |
| Cluster-wide scatter-gather | Routing/pruning, query-specific indexes | Schema/index complexity |
| Background compaction overload | Data lifecycle/compaction tuning/capacity | IO budget, tombstone safety |
| Cache-miss burst | Prewarming, coalescing, TTL jitter | Bounded staleness, cache overhead |
| Retry storm | Backoff/jitter, idempotency, admission control | Wait time and throughput during errors |

Do not apply the same fix to every row: **data movement does not fix a bad query plan**, and **adding an index does not automatically split a hot write key**.

## 29. Rebalancing Data: Which Skew Type Does It Fix?

### 29.1. When Is It Useful?

If shard S1 has 500 GiB and S2/S3/S4 each have 100 GiB, and the infrastructure allows splitting and moving data at an appropriate granularity, rebalancing can:

- Reduce disk pressure;
- Increase headroom;
- Shorten recovery for specific units;
- Balance data distribution;
- Reduce node-full risk.

### 29.2. When Is It Not Useful?

If shard S2 receives 50,000 reads/s on a single small key, moving shard S2 to another node only **moves the hotspot**. Adding nodes does not automatically split one key into multiple independent write authorities.

### 29.3. Rebalancing Has Real Costs

- Streaming large data over the network;
- CPU and disk reads;
- Writing data to the target;
- Compaction/reindexing;
- p99 impact;
- Risk of running out of headroom during movement;
- Changes in read/write routing;
- Migration state management and rollback.

Do not trigger massive rebalancing during peak hours without knowing your resource budget.

### 29.4. Adding Nodes Does Not Always Increase Throughput

If the bottleneck is a single-key conditional update or a global lock, adding 20 nodes may yield little throughput gain. You must address the **serialization point**.

## 30. Query Optimization: Fixing Cost Skew Without Breaking the Write Path

### 30.1. Indexes and Projections

A query `orders_by_customer` can be optimized with a purpose-built read table/secondary index instead of scanning all of `orders_by_id`.

However, an asynchronously updated projection needs:

- CDC/outbox;
- Event ordering;
- Idempotency;
- Version guards;
- Backfill/rebuild;
- Freshness SLO;
- Reconciliation.

### 30.2. Preaggregation

Instead of computing revenue every time a dashboard opens:

~~~text
SCAN 100 million orders
GROUP BY tenant, day
~~~

you can maintain `daily_revenue_by_tenant` via events or batches.

Pros: queries are typically fast and cheap. Trade-offs: aggregated data can lag and must be corrected for late events, refunds, or duplicates.

### 30.3. Pagination and Result Limits

Do not allow a synchronous API query to return millions of rows when the user only needs 50. Use appropriate pagination/keyset/continuation tokens.

However, pagination **does not automatically provide a consistent snapshot** across pages; if data is changing, apply snapshot/query consistency as required.

### 30.4. Limiting Query Complexity

You can enforce:

- Maximum lookback;
- Max rows;
- Max aggregation buckets;
- Allowed sort fields;
- Timeouts;
- Memory/cost budgets;
- Admission control for large reports;
- Async exports instead of synchronous requests.

Do not let an arbitrary query from one tenant choke critical operations for other tenants.

### 30.5. Balancing Index and Write Cost

Every index can reduce read query cost while increasing write amplification and storage. Optimization must be based on the **total workload**, not a single query in isolation.

## 31. Query Fan-Out: Cost Multiplied Across Many Shards

Suppose a product search query has filters not tied to the shard key and must be sent to 32 shards:

~~~text
API request: 1
      |
      +--> 32 shard search tasks
      |
      +--> merge/sort 32 result sets
      |
      +--> return 20 products
~~~

API QPS=100 can generate thousands of shard-level operations per second.

### 31.1. When Is Scatter-Gather Expensive?

- High shard fan-out;
- Each shard must scan broadly;
- Coordinator merges/sorts many results;
- One slow shard pulls p99 up;
- Cross-region networking is involved;
- Partial failures/retries generate extra requests.

### 31.2. Ways to Reduce It

- Include tenant/partition routing in the query;
- Partition pruning;
- Indexes matching the filters;
- Top-k pushdown when supported by the engine;
- Precomputed materialized views;
- Move cluster-wide reports to an async/OLAP path;
- Cap concurrency.

Do not blindly hash every key if the system needs range scans across shards; you must trade off read locality.

## 32. Noisy Neighbor: Cost Skew by Tenant

In a multi-tenant system, one large tenant can impact smaller tenants even when data spans multiple shards.

Example:

~~~text
Tenant T1: 20 QPS of very heavy reports
Tenant T2: 500 QPS of point reads
Tenant T3: 300 QPS of point reads
~~~

T1 can consume 80% of CPU despite making up only 2.4% of total QPS.

### 32.1. Budget by Resource Consumed

A rate limit based solely on RPS may be unfair. You may need:

- Cost-based admission control;
- Per-tenant RU/CPU budgets;
- Concurrency limits;
- Query timeouts;
- Batch job isolation;
- Weighted fair queuing;
- Dedicated capacity for large tenants.

### 32.2. Prioritize Isolation With Evidence

Moving T1 to dedicated shards/nodes can help if T1's workload is large enough and isolation cost is justified. However, evaluate replication, data movement, operations, and the chance of creating an internal hot key.

### 32.3. Avoid Measuring Tenants With Unnecessary PII

Use technical tenant identifiers, hashed labels, or appropriate top-k aggregation; avoid logging sensitive keys into telemetry.

## 33. When Does Query Cost Turn Into Traffic Skew?

A slow query causes client timeouts. Clients retry:

~~~text
Expensive query (2s)
      |
   timeout
      |
 client retry x3
      |
query workload x4
      |
 CPU rises, queue grows
      |
  more timeouts
~~~

Initially it was **query-cost skew**, yet the retry storm amplifies **request-rate skew**.

Break the loop:

- Use sensible deadlines;
- Retry only when safe and necessary;
- Exponential backoff with jitter;
- Retry budgets;
- Circuit breakers;
- Query admission control;
- Cancel queries on client disconnect if the engine supports it;
- Idempotency for operations with side effects.

A good fix is not just adding CPU, because an unboundedly retried query can still consume all capacity.

## 34. Scenario A: Large Shard Without High Request Heat

A four-shard cluster:

~~~text
Shard   Stored GiB   Read RPS   Write RPS   CPU
S1         480          50          10       15%
S2         160         900         200       60%
S3         160         850         190       58%
S4         160         920         210       62%
~~~

### 34.1. Diagnosis

S1 has 3x higher storage, yet low traffic and CPU. This is primarily **data-size skew**, likely due to historical data or partition key/range placement.

### 34.2. Actions

- Identify which data makes S1 large;
- Check partition size distribution;
- Review retention/TTL/archiving;
- Evaluate resharding/rebalancing;
- Check disk headroom and recovery time;
- Do not move data solely because of a ratio if the movement itself poses a greater risk.

### 34.3. Actions That Do Not Directly Solve It

Adding a read cache does not address 480 GiB on disk. Creating a new index can **make the storage problem worse**.

## 35. Scenario B: Small-Data Shard With One Hot Key

~~~text
Shard   Stored GiB   Read RPS   Write RPS   CPU
S1         150         100          20       10%
S2         150       25000          30       95%
S3         150         120          25       12%
S4         150         110          22       11%
~~~

Top key on S2: `product:P100` at 23,000 reads/s.

### 35.1. Diagnosis

Storage is even; **read traffic** is heavily skewed. Not data-size skew.

### 35.2. Mitigation Directions

If product P100 is public, rarely changing data:

- Local/edge cache;
- Request coalescing;
- Jittered TTL;
- Appropriate replica-read distribution;
- Prewarming before campaigns;
- Rate limits when clients spam;
- Monitor for cache stampedes.

### 35.3. Important Caveat

If the field being read is available inventory at checkout time, do not serve stale cache instead of an authoritative reservation. Separate the **catalog read path** from the **inventory commit path**.

## 36. Scenario C: Few Requests, Extremely Expensive Queries

~~~text
Shard   Stored GiB   RPS   CPU   Dominant query
S1         200       200   22%  point reads
S2         200       150   25%  point reads
S3         200        15   93%  report aggregation
S4         200       210   24%  point reads
~~~

S3 has 15 QPS, yet certain queries scan 8 million documents/request.

### 36.1. Diagnosis

Storage is even, RPS is low, and per-query cost is huge. This is **query-work skew**.

### 36.2. Actions

- Run explain/profiling;
- Check examined/returned;
- Find an appropriate index;
- Bound the time range;
- Pre-aggregate reports;
- Offload reports to workers/OLAP;
- Cap concurrency and memory;
- Measure scan/CPU before and after.

### 36.3. Common Mistake

Splitting into more shards can make each query scan more places, increasing coordinator/fan-out overhead. Simply adding shards does not guarantee faster queries.

## 37. Scenario D: All Three Appear Together After a Migration

A large tenant is migrated to a partition key consisting solely of `tenantId`. After migration:

- T1's data piles into a huge partition;
- T1 receives 60% of write traffic;
- Query `GET /tenants/T1/events` has no date bound and scans the entire history;
- Compaction backlog grows;
- Both write and read p99 degrade.

### 37.1. Separating the Causes

1. Data bytes/partition → confirms oversize.
2. Write RPS/partition → confirms hot writer.
3. Query plan and bytes scanned/query → confirms overly broad query.
4. Compaction I/O → determine whether it is a consequence or an independent bottleneck.
5. Compare p99 alongside queue time.

### 37.2. New Design

You may need:

~~~text
PK = tenantId + day + bucket
SK = eventTime + eventId
~~~

paired with time-bounded queries reading only a few days/buckets, pagination, and preaggregation.

### 37.3. Beware Full-History Reads

Splitting a tenant into 365×16 buckets forces an "everything" query into massive fan-out. Move full-history queries to **async export/analytics** instead of forcing them into a realtime API.

### 37.4. Do Not Break Invariants

If a single item previously held the tenant-wide quota, separate event data from the quota authority; do not shard the quota while dropping protection of the global limit.

## 38. A Safe Workflow for Adjusting a Shard Key

### 38.1. Identify Access Patterns First

List real queries:

- Point read by ID;
- Read by tenant + time range;
- Latest N events;
- Daily/monthly aggregations;
- Conditional updates;
- Deletes/TTL;
- Cross-tenant analytics.

### 38.2. Pick a Key Serving Both Reads and Writes

A key optimizing only write distribution can increase read fan-out. A key optimizing one range query can concentrate all current-day writes. Choose trade-offs according to SLOs.

### 38.3. Analyze Cardinality and Heavy Hitters

Before migration, check:

- Distinct partition key count;
- Share of requests on top 1/top 10 keys;
- p50/p95/p99 partition sizes;
- Growth rate per key;
- Query cost per key;
- Campaign/seasonality forecasts.

### 38.4. Data Plan

- Checkpointed backfill from source;
- Dual-write if an idempotent protocol exists;
- Version/sequence reconciliation;
- Read comparison;
- Cutover by tenant or traffic percentage;
- Rollback route;
- Remove old structures only after full verification.

Do not turn on dual-write and assume both systems stay in sync; you must handle crashes between writes and event ordering.

### 38.5. Measure After Migration

Before declaring the issue resolved, measure:

- Max/avg size;
- Max/avg read/write QPS;
- Query CPU/IO per request;
- Fan-out;
- p95/p99;
- Cost;
- Replication/rebalance backlog;
- Business invariants.

## 39. Resource Saturation and Effective Serving Capacity

A 32-core node averaging 80% CPU is not necessarily healthy if it suffers sustained 100% spikes. A node at only 30% CPU can still be bottlenecked on disk latency or network.

### 39.1. Common Bottleneck Types

| Bottleneck | Indicators |
|---|---|
| CPU-bound | High CPU, growing run queue, high CPU-time/query |
| Disk I/O-bound | High IOPS/throughput, high await, cache misses |
| Memory-bound | Heap pressure, GC, spills, OOM |
| Network-bound | Throughput near limit, retransmits, cross-region latency |
| Lock/serialization-bound | Conflicts, waits, low CPU yet stalled throughput |
| Coordinator-bound | Fan-out/merge/connection pool saturation |
| Storage-capacity-bound | Low free disk, compaction lacking headroom |
| Throttle/quotas | Throttling even when node CPU is not always full |
| Background-work-bound | Repair/rebalance/compaction consuming resources |

You must know which resource causes latency. Calling something a "hotspot" solely from CPU% can be wrong.

### 39.2. Bottlenecks Can Shift

Adding an index reduces CPU scans yet increases writes/index maintenance. Splitting partitions reduces hot writes yet increases read fan-out. Caching reduces source reads yet increases Redis/edge egress. Rebalancing reduces disk skew yet creates temporary network spikes.

Therefore, the optimization loop is **measure → fix one evidenced cause → re-measure holistically**.

## 40. SLOs and Balance Goals Are Not Just "All Shards Equal"

Shards do not need **identical** byte counts or QPS. More sensible goals are:

- No unit exceeds its resource budget for too long;
- Headroom exists for failover/replication;
- p95/p99 meets SLOs;
- No tenant harms other tenants beyond acceptable limits;
- Query costs are predictable;
- Rebalance/recovery is fast enough;
- Business invariants remain intact;
- Infrastructure cost is appropriate.

A system with 1.5 max/avg data-size skew, ample disk, and stable p99 may not need a costly migration. Conversely, a 1 KiB hot write key causing 40% request failures must be fixed urgently even if storage distribution is perfect.

### 40.1. Illustrative SLOs

- p99 `GET /products/{id}` below product threshold under representative load;
- Throttled request ratio below target per tenant;
- Zero oversells under concurrent reservations;
- Sufficient disk headroom for one failover/rebuild;
- Report queries do not push checkout p99 over threshold;
- After shard movement, resource skew does not exceed operational thresholds long-term.

Specific thresholds must be chosen from real measurements and business requirements rather than copying a sample number as a universal standard.

## 41. Actionable Monitoring and Alerting

### 41.1. Minimum Metric Set

| Category | Metrics | Scope |
|---|---|---|
| Storage | Physical/logical bytes, disk free, growth | Node, shard, partition |
| Distribution | Max/avg size, top partition sizes | Cluster/shard |
| Traffic | Read/write ops/s, bytes/s | Node, shard, key/tenant top-k |
| Throttling | Rejected/throttled operations | Partition, tenant, endpoint |
| Cost | CPU-ms/query, read bytes, scan/returned, RU | Query template, shard |
| Tail latency | p50/p95/p99, queue time | Endpoint, query, node |
| Cache | Hit/miss, stampede, hot keys | Cache tier |
| Background | Compaction, repair, rebalance, GC | Node/shard |
| Query fan-out | Shards queried/request, merge time | Query template |
| Fairness | Cost/RPS per tenant, queued/rejected | Tenant |
| Business | Oversells, duplicate claims, consistency errors | Workflow |

### 41.2. Early Indicators

- High growth in top partitions;
- One key dominating reads/writes;
- Rising query examined/returned ratio;
- Scan bytes/query growing rapidly with data;
- Cache hit ratio dropping during campaigns;
- One tenant's p99 rising ahead of the whole system;
- Per-shard throttled capacity;
- Compaction backlog failing to drain after peak.

### 41.3. Avoid Cardinality Explosion

Overly granular metric labels turn the observability system into another hotspot. Use aggregation/top-k, sampled logs/traces, and policy-compliant data handling.

## 42. Testing Load Distribution With Representative Workloads

### 42.1. Testing Data-Size Skew

- Generate keys with a production-like distribution;
- Include large and small tenants;
- Vary document sizes;
- Track shard mapping and growth;
- Test deletes/TTL/compaction;
- Evaluate move/rebuild times.

### 42.2. Testing Traffic Skew

- Appropriate Zipfian or heavy-hitter distributions;
- 30–60 second bursts;
- Hot read keys;
- Hot write keys;
- Read/write mixes;
- Multi-tenant noisy neighbors;
- Controlled retry storms.

Do not use only uniformly random keys: an artificially uniform workload can make a bad shard key look great.

### 42.3. Testing Query-Work Skew

- Point lookups;
- Range queries;
- Sorts;
- Aggregations;
- Multi-shard scatter-gather;
- Hot-tenant reports;
- Tombstone-heavy reads;
- Under-indexed queries;
- High-input-cardinality queries.

### 42.4. Testing All Three Simultaneously

Production does not run each category in isolation. An ETL scan can coincide with a flash sale driving hot reads and maintenance rebalancing. Combined testing uncovers resource contention.

### 42.5. Observing Results

Measure p95/p99, queue time, CPU/I/O, disk free, throttling, rejected requests, and business correctness. If the target is merely "100,000 RPS", a test might miss that the entire RPS hits a single key.

## 43. Practice Exercises

### Exercise 1 — Classify Three Shards

~~~text
S1: 600 GiB, 100 RPS, CPU 15%
S2: 100 GiB, 9,000 RPS, CPU 92%
S3: 100 GiB, 20 RPS, CPU 88%
~~~

**Question:** What type of skew do S1, S2, and S3 respectively suggest?

**Hint:** S1 storage; S2 traffic; S3 likely per-query cost or background work—profile to confirm.

### Exercise 2 — Calculate Storage Skew

Four shards have 500, 100, 100, 100 GiB.

**Question:** What is `max/average`?

**Hint:** Average 200 GiB; ratio 2.5.

### Exercise 3 — Calculate Traffic Skew

Four shards have 1,000, 1,000, 1,000, 5,000 req/s.

**Question:** What is `max/average`?

**Hint:** Average 2,000; ratio 2.5.

### Exercise 4 — Total CPU Work

Shard A receives 2,000 req/s, each using 2 ms CPU. Shard B receives 20 req/s, each using 300 ms CPU.

**Question:** Which shard uses more CPU-seconds/s?

**Hint:** A: 4 CPU-s/s; B: 6 CPU-s/s. B has fewer requests yet is more expensive.

### Exercise 5 — Do Not Assume Data-Size Skew Causes CPU

One node holds 80% of cluster bytes at 5% CPU, while another holds 10% of bytes at 95% CPU.

**Question:** Should you prioritize moving data off the first node to lower the second node's CPU?

**Hint:** Insufficient evidence. You must identify the requests/query patterns hitting the second node.

### Exercise 6 — Hot Key

A 1 KiB key receives 40,000 reads/s.

**Question:** Is this a big key or a hot key?

**Hint:** Hot key; a small value does not prevent a request hotspot.

### Exercise 7 — Big Key

A 100 MiB Redis key is read only once a day, yet every GET causes a network spike.

**Question:** Is this size skew, traffic skew, or query-operation cost?

**Hint:** Big key and high single-operation cost; traffic by request count is low.

### Exercise 8 — MongoDB Explain

A query returns 50 documents yet `totalDocsExamined=5,000,000`.

**Question:** What is the examined/returned ratio, and what should you check?

**Hint:** 100,000; inspect indexes, predicates, sort, range, and the explain plan.

### Exercise 9 — DynamoDB `FilterExpression`

A Query reads many items and then filters down to 0.1%.

**Question:** Why does the filter not automatically reduce read cost to 0.1%?

**Hint:** The filter is applied after reading items in the operation; an appropriate key condition/index is required.

### Exercise 10 — GSI Skew

The base table is evenly distributed, while the GSI partition key has only three status values.

**Question:** Can the GSI run hot?

**Hint:** Yes. Secondary indexes have their own key distribution and write access patterns.

### Exercise 11 — Cassandra Wide Partition

A tenant has billions of events in a partition keyed by `tenantId`.

**Question:** What does splitting by `tenant + day` solve, and what cost does it introduce?

**Hint:** Reduces per-partition size/traffic concentration, yet increases partition count and read fan-out for long history queries.

### Exercise 12 — Time-Series Hot Partition

PK is the current date, and all IoT devices write to the same day.

**Question:** Why is today's shard hot even though it holds fewer bytes than older days?

**Hint:** Write traffic concentrates in time; storage size and traffic are distinct.

### Exercise 13 — Sharded Counter

A voucher has a quota of 1,000, and you split `used` into 16 counters.

**Question:** Does setting the condition `usedBucket < 1000` protect the total quota?

**Hint:** No. An authority/allocation mechanism is needed to protect the global total.

### Exercise 14 — Search Fan-Out

100 search requests/s, each querying 24 shards.

**Question:** Roughly how many shard-level search tasks/s can this generate in a simple model?

**Hint:** About 2,400 tasks/s before retries and other work.

### Exercise 15 — Cache Stampede

A viral product's TTL expires, and 20,000 clients miss the cache simultaneously.

**Question:** Which mechanisms prevent pushing the entire load to the source?

**Hint:** Single-flight, coalescing, TTL jitter, prewarming, and stale-while-revalidate if stale data is acceptable.

### Exercise 16 — Query Cost vs. CPU Utilization

A query runs only 10 times/minute yet scans 100 GiB of data each time.

**Question:** If node I/O is high, must it be caused by high request traffic?

**Hint:** No; request count is low while work/operation is extremely high.

### Exercise 17 — Rebalancing Does Not Eliminate Hotspots

You move a shard holding a hot key from node A to node B. Node B then hits 98% CPU.

**Question:** Why?

**Hint:** You moved the hotspot instead of splitting the workload; you need read caching, write serialization changes, or partitioning.

### Exercise 18 — Dashboard Design

A dashboard shows only node CPU, disk bytes, and total HTTP RPS.

**Requirement:** Name at least five additional metrics to distinguish the three skew types.

**Hint:** QPS/shard, top keys, bytes/query, CPU-ms/query, query examined/returned, background compaction, queue time, throttling.

### Exercise 19 — New Query Makes Index Larger

After adding an index, reports run faster, yet S1 disk grows 20% and writes slow down.

**Question:** Was this a bad optimization?

**Hint:** Not necessarily; measure the trade-off across read latency, storage headroom, write amplification, and overall SLOs.

### Exercise 20 — Noisy Neighbor

Tenant T1 sends only 5% of requests yet uses 75% of query pool CPU.

**Question:** Is a pure RPS rate limit sufficient?

**Hint:** Probably not. You need cost-based quotas, concurrency isolation, or async reports.

### Exercise 21 — SLO When Cluster-Wide GB Are Balanced

Every shard holds 250 GiB, yet one shard has 30% of its writes throttled.

**Question:** Is the conclusion "already balanced" accurate?

**Hint:** Only storage is balanced; a traffic/cost hotspot still exists.

### Exercise 22 — Historical Report Query

You add daily buckets to distribute writes. An "all-time" report must now read 365 buckets and sort/merge.

**Question:** Which design step was missed?

**Hint:** Query access patterns and fan-out cost; you need preaggregation/async analytics or another access path.

### Exercise 23 — Hot Partition and QUORUM

A partition requires CAS/transactions for a business invariant. The team proposes independent writable replicas to split load.

**Question:** What is the risk?

**Hint:** Violating ordering/uniqueness/quotas without an appropriate authority/coordination protocol.

### Exercise 24 — Changing Observation Windows

A shard sees 30,000 QPS for 30 seconds each hour and 100 QPS the rest of the time.

**Question:** Why can an hourly average hide the problem?

**Hint:** Short spikes drive up queueing/throttling/p99; short windows and percentiles are required.

### Exercise 25 — Final Case Study

A cluster shows these symptoms:

- S1 disk at 90% yet CPU at 20%;
- S2 read QPS at 15x the median;
- S3 at only 1% RPS yet 45% of total CPU from reports;
- On Friday evening, cache hit rate drops sharply and timeouts rise.

**Requirement:** Outline an investigation plan and three independent remediation tracks.

**Hint:** S1 is capacity/data skew; S2 is a traffic hotspot; S3 is query-cost skew; cache stampede or read misses increased source load during the event window. Measure per-shard/key/query before choosing rebalancing, caching, and query optimization.

## 44. Pre-Production Change Checklist

- [ ] Evidence exists showing which resource saturates first.
- [ ] Storage skew, request skew, and query-cost skew have been separated.
- [ ] Measurements were taken at the same node/shard/partition/key/tenant level.
- [ ] Read traffic has been separated from write traffic.
- [ ] External RPS has been distinguished from internal shard operations.
- [ ] Top-k hot keys/ranges and top tenants are known.
- [ ] Query profiles and cost distributions exist, not just average latency.
- [ ] Scan amplification and read/write byte metrics are available.
- [ ] Peak-window data is examined, not just 24h averages.
- [ ] Impact of replication, quorum, and read routing is accounted for.
- [ ] Background compaction, repair, rebalance, and index builds have been ruled out or isolated.
- [ ] If changing the partition key, all access patterns and invariants are listed.
- [ ] If sharding counters, presence/absence of a global quota is verified.
- [ ] If adding indexes, disk/write amplification is budgeted.
- [ ] If caching hot keys, TTL/invalidation/stampede protection is designed.
- [ ] If moving shards, streaming/I/O and rollback are planned.
- [ ] If optimizing aggregations, projection freshness/consistency is measured.
- [ ] Quotas/fairness exist so large tenants cannot harm small ones.
- [ ] Skewed and concurrent workloads are tested, not only uniform-random.
- [ ] Business correctness is verified after migration.
- [ ] Before/after p95/p99, throttling, error rate, and resource headroom are recorded.
- [ ] Never conclude "balanced" merely because GiB across all shards are equal.

## 45. Summary

In NoSQL, **storage skew**, **traffic skew**, and **query-cost skew** are three related yet distinct problems:

- **Storage:** *Where does data live and how much storage capacity does it consume?* Measure bytes, partition sizes, index footprint, disk headroom, and growth. Remedies may include rebalancing, retention, bucketing, or data-model changes.
- **Traffic:** *How many operations hit which key/partition/shard?* Measure read/write QPS, request bytes, top keys, bursts, and throttling. Remedies may include caching, request coalescing, key distribution, batching, single-writer queues, or rate limits.
- **Query cost:** *How much work does each operation actually perform?* Measure CPU-ms, bytes scanned, examined/returned, RUs, sort/aggregation, fan-out, and background work. Remedies include index/query plans, preaggregation, query limits, access-pattern-driven schemas, and isolating heavy workloads.

A shard holding lots of data is not necessarily busy; a hot key can be tiny; a rarely run report can consume nearly all CPU. Adding nodes, moving shards, or creating indexes only works when it **targets the actual root cause** without worsening another form of skew.

**Final rule:** before "rebalancing" a NoSQL cluster, separately measure **how data is distributed, where requests go, and how much work each request consumes**. Then choose the least complex change that still preserves business invariants, latency, and system recoverability.
