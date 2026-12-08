# Capacity Planning and Hotspot Control for Data Services on Alibaba Cloud

## 1. Context: The Database Has Free Capacity Yet the System Is Still Slow

An online learning platform runs a **Spring Boot API**, relational data in **ApsaraDB RDS**, caching in **Tair (Redis OSS-compatible)**, event/progress tables in **Tablestore** or **Lindorm**, and optionally **ApsaraDB for MongoDB** for flexible documents. Right before an exam starts, tens of thousands of learners simultaneously view a single announcement or submit exam status updates together.

The operations team checks the dashboard and sees low aggregate database CPU, plenty of total memory, and only half the storage consumed. Yet some requests suffer high p99 latency, Redis timeouts, rejected cache commands, or Tablestore out-of-capacity-unit errors. The culprit may be a **hotspot**: traffic concentrated onto **a single key, shard, partition, or row** instead of spreading evenly.

**Capacity planning** is not just buying more GiB. It involves forecasting:

- Actual data footprint after accounting for TTLs, encoding, key metadata, and replicas.
- **OPS/QPS/TPS**, read/write ratios, request/response payload sizes, and bandwidth usage.
- CPU, memory, disk IOPS/throughput, network limits, connections, and p95/p99 latency.
- How **keys, partitions, and shards** determine data and request distribution.
- Consistency, availability, failover, backup, retention, and recovery requirements.
- Monthly cost, peak-hour headroom, and account/region quotas.

This lesson belongs to the **Caching and NoSQL Databases** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It connects directly to building secure Alibaba Cloud applications across VPC/ECS/ACK/SAE using RAM, RDS, OSS, caches/NoSQL, monitoring, and cost governance.

### 1.1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **hot keys, big keys, hot rows, hot partitions, hot shards**, cache stampedes, and data skew.
2. Build a **capacity model** driven by request rate, payload size, TTL, working set, growth, and HA.
3. Read Tair dashboards by **data node/shard**, not merely instance-wide averages.
4. Detect hot and large keys using safe Tair tools, avoiding `KEYS *` or prolonged `MONITOR` in production.
5. Apply TTL jitter, negative caching, request coalescing, L1/L2 caching, salting, and throttling appropriately.
6. Choose Tablestore partition keys, Lindorm row keys, and MongoDB shard keys that minimize skewed distributions.
7. Calculate **Tablestore read/write CUs** and understand why raising total reserved CUs cannot cure a single-key hotspot.
8. Design Java/Spring Boot services with Redis cache-aside, bounded retries, idempotency, and circuit breakers.
9. Select scaling approaches for Tair/Tablestore/Lindorm/MongoDB without sacrificing consistency or causing unplanned downtime.
10. Execute benchmarks, hot-key/partition inspections, cost evaluations, security controls, and incident runbooks.

## 2. Service Classification and the Nature of Hotspots

### 2.1. Tair and Redis OSS-Compatible

**Tair (Redis OSS-compatible)** offers standard, cluster, and read/write splitting architectures depending on edition and instance family. A Redis key is hashed to **one shard**; a single key never splits across two shards. When one key receives heavy reads or writes, adding more shards rarely relieves load on the shard owning that key.

A **big key** holds a large value or excessive collection members; a **hot key** receives very high access frequency. These two concepts differ: a 100-byte String can serve 50,000 GET/s and be extremely hot, while a 2 GiB Hash is huge even if rarely read. When a big key is also hot, CPU, network, and memory pressures compound rapidly.

### 2.2. Tablestore

**Tablestore** is a managed NoSQL service supporting a wide-table model and other data models. In a wide table, the **first** primary key column is the partition key; Tablestore splits data into partitions by **range** on that key.

Using a monotonically increasing timestamp as the partition key forces all new writes into the **last partition**. Even when Tablestore automatically splits large partitions, new writes keep landing at the upper edge of the key range, creating a **tail hotspot**.

Tablestore meters billing and throughput in **read/write Capacity Units (CUs)**—distinct from SAE CUs or vCPUs. Each row read or written up to 4 KiB maps to one unit under specific size and operation rules.

### 2.3. Lindorm

**Lindorm wide table engine** splits data by row-key ranges into **regions** distributed across nodes. It can automatically split or migrate regions when a region grows large or becomes hot. However, **a single row key** is always served by one node; a hotspot hitting one row or a narrow key range cannot be solved purely by adding nodes.

For example, leading row keys with a global sequence `20261129000001`, `20261129000002`, ... funnels writes into whichever region holds the highest keys while other regions sit idle.

### 2.4. MongoDB

An **ApsaraDB for MongoDB sharded cluster** distributes collections using shard keys and a balancer. Choosing a low-cardinality shard key, one skewed heavily toward a single tenant, or a monotonic key creates hot shards/chunks. Hashed sharding spreads writes evenly across high-cardinality fields, at the expense of potentially scanning multiple shards for range queries.

### 2.5. Concept Matrix

| Aspect | Tair/Redis | Tablestore | Lindorm | MongoDB |
| --- | --- | --- | --- | --- |
| Typical hotspot unit | Key / hash slot / shard | Partition key value / range | Row / region range | Shard key / chunk / shard |
| Data routing | Hash of Redis key | Range of first primary key column | Range of row key | Range / hashed / compound shard key |
| Symptoms | QPS, CPU, bandwidth spike on one shard | Skewed CU/throttling on a partition | Region/node latency, write skew | Shard utilization / chunk skew |
| Root fix | Redesign keys; L1/L2 cache; spread reads | Redesign partition key, hash/buckets | Redesign row key / salting / pre-split | Choose/reshard shard key |
| Does adding nodes fix it? | No if one key remains hot | No if one key/range stays concentrated | No for single-row/tail hotspots | No with a poor shard key |
| Consistency risks | Key replicas / TTL / invalidation | Fan-out reads and key ordering | Range queries / atomic updates | Cross-shard queries/transactions |

## 3. Capacity Planning: From Business Demand to Infrastructure

### 3.1. Start With a Workload Profile

Questions to answer before provisioning instances:

- How many **concurrent active users** exist at peak?
- How many **requests/second** does each user generate, and how many Redis/NoSQL operations per API request?
- What is the **GET vs. SET** and read vs. write breakdown?
- What are the **p50/p95/p99** key/value sizes, maximum size, and collection member counts?
- What are the cache **hit/miss rates**, TTLs, refresh frequencies, and active key count?
- Does traffic concentrate on the **top 1% of keys** or spread evenly?
- What are the data node, proxy, network bandwidth, and connection limits?
- Do batch jobs, imports, leaderboards, or exam starts overlap with peak hours?
- What are retention, backup, HA replica, cross-region DR, and budget requirements?

Never ask only “how many GB are stored?”; many small caches saturate first on **single-shard QPS**.

### 3.2. Deriving OPS/QPS From API Traffic

Suppose a learning API handles:

~~~text
Peak incoming HTTP requests        = 15.000 req/s
Cache reads per HTTP request        = 1,4 GET
Cache writes per HTTP request       = 0,1 SET
NoSQL writes per HTTP request       = 0,3
Cache hits observed                 = 92%

Estimated Redis read commands/s     = 15.000 × 1,4 = 21.000 GET/s
Estimated Redis write commands/s    = 15.000 × 0,1 =  1.500 SET/s
Estimated NoSQL write operations/s  = 15.000 × 0,3 =  4.500 writes/s

Estimated Redis miss reads/s        = 21.000 × 8% = 1.680 misses/s
~~~

This is an **illustrative model** excluding pipelining, retries, batches, invalidations, `MGET`/`MSET`, multiple connections, query fan-out, or request coalescing. In Tair, **QPS measures command rate**, and one API call can trigger multiple commands; multipliers must be verified through tracing and monitoring.

### 3.3. Calculating Bandwidth From Payloads and Protocol Overhead

Assuming 21,000 GET/s with an average value of 1 KiB:

~~~text
Raw reply payload      = 21.000 × 1.024 B/s
                       = 21.504.000 B/s
                       ≈ 20,5 MiB/s
                       ≈ 172 Mbps decimal bandwidth

If value p99 = 32 KiB and many GETs fetch large values concurrently,
instantaneous bandwidth can be vastly higher than the average.
~~~

You must also add **Redis protocol headers, request bytes, replication traffic, TLS/proxy overhead, and other commands**. Convert `bytes/s × 8` for bits/s, mindful of Mb vs. MiB units.

Near network limits, latency rises even when CPU sits below 50%. Never substitute instance-wide average bandwidth for **per-shard peak**.

### 3.4. Estimating Working Set Memory for Redis

Initial model:

~~~text
N = 8.000.000 active keys
Average Redis key + value payload = 280 bytes
Base data payload = 8.000.000 × 280
                  = 2.240.000.000 bytes ≈ 2,09 GiB

Assumed per-key metadata overhead = 100 bytes/key (illustrative)
Metadata = 800.000.000 bytes ≈ 0,75 GiB

Estimated used memory = ≈ 2,84 GiB
Reserve for allocator fragmentation, buffers and growth = 40%
Target memory budget ≈ 2,84 / 0,60 ≈ 4,73 GiB
~~~

**100 bytes/key and 40% headroom are teaching assumptions only.** Actual memory varies by Redis version, encodings, key lengths, hash/list structures, allocator behavior, TTL metadata, replicas, and persistence buffers. Calibrate with **`INFO memory`**, Top Key Statistics, and representative datasets.

Never double primary memory and count it as usable cache capacity: **replicas store duplicate copies for availability/reads**, not extra independent keyspace. In cluster mode, each individual data shard's memory governs how many keys hashed to it can fit.

### 3.5. Calculating Live Keys From TTL

With 50,000 unique new cache entries/second at a 60s TTL, no overwrites, and no evictions:

~~~text
Steady-state live keys ≈ creation_rate × TTL
                       ≈ 50.000 × 60 = 3.000.000 keys
~~~

Multiply by average entry size plus overhead to estimate memory. However, **frequently overwritten keys** do not raise key count, and non-uniform arrivals or skewed TTLs change live key totals.

If 90% of keys use a 1-minute TTL and 10% use a 24-hour TTL, those **long-tail entries** can dominate total memory. Model by TTL/size distribution rather than a single mean.

### 3.6. Headroom Must Be Checked Per Shard, Not Just Cluster-Wide

Suppose there are 4 data shards, each with a 4 GiB usable limit:

~~~text
Data shard A: 3,8 GiB used  (95%)  ← OOM/eviction risk
Data shard B: 1,2 GiB used  (30%)
Data shard C: 1,0 GiB used  (25%)
Data shard D: 1,0 GiB used  (25%)

Cluster total used = 7 GiB / 16 GiB = 43,75%
~~~

**43.75% cluster total** looks comfortable, yet shard A is near exhaustion. Tair documentation highlights that alerts can fire on **individual data-node metrics** even when instance averages look low. If misconfigured hash tags or one giant key sit on shard A, adding shards without fixing key placement will not relieve shard A.

### 3.7. Multi-Dimensional Sizing Checks

A valid capacity plan must pass every constraint simultaneously:

~~~text
Required capacity must pass all checks:
  memory_per_shard     <= maxmemory with safe headroom
  peak_qps_per_shard   <= tested sustainable QPS
  bytes_per_second     <= shard/proxy/network throughput
  connections         <= instance/proxy/client limits
  write/read CU        <= NoSQL table/partition throughput
  disk IOPS/storage    <= storage service limits
  recovery time/RPO    <= business requirements
  monthly cost         <= approved budget
~~~

**“Reference QPS” figures** in Tair/Redis catalogs reflect vendor benchmark workloads, not guaranteed throughput under your p99 SLO. Always benchmark with realistic key distributions, value sizes, command mixes, and TLS enabled.

## 4. Tair/Redis: Key Distribution Model and Hot-Key Limits

### 4.1. Key → Hash Slot → Shard

Redis Cluster defines **16,384 hash slots**. Every key maps to one slot, and each slot belongs to one data shard. Slots can be rebalanced across shards during resharding.

~~~mermaid
flowchart TB
    API["Spring Boot + Redis client"] --> ROUTER["Proxy or cluster-aware client"]
    ROUTER --> SLOT["Key hash → slot"]
    SLOT --> A["Shard A"]
    SLOT --> B["Shard B"]
    SLOT --> C["Shard C"]
    SLOT --> D["Shard D"]
    A --> R1["Replica A (HA)"]
    B --> R2["Replica B (HA)"]
    C --> R3["Replica C (HA)"]
    D --> R4["Replica D (HA)"]
    HOT["hot key: course:123:summary"] -. "Single slot" .-> A
~~~

**A single key is never split across multiple shards.** If `course:123:summary` receives 30,000 GET/s, all 30,000 hit the single shard owning its hash slot, even if 16 other shards sit idle.

Hash tags inside braces (such as `{course:123}`) force keys sharing that tag into the same hash slot to enable multi-key operations. While useful, **overly broad tags induce severe skew**: `{all-courses}:123` and `{all-courses}:456` collapse into the exact same slot.

### 4.2. Standard, Cluster, Proxy, and Direct Modes

| Architecture / Connection | Meaning | Scaling Considerations |
| --- | --- | --- |
| Standard instance | One logical data node (plus HA per SKU) | Single-node CPU/bandwidth ceiling; cannot split hot keys |
| Cluster proxy mode | Proxy routes to data shards; client connects like standalone | Proxies also carry bandwidth/connection quotas |
| Cluster direct mode | Client handles Redis Cluster slot redirects directly | Java driver must be cluster-aware |
| Read/write splitting | Routes reads to replicas where supported | Reads may observe replication lag |
| Tair memory-optimized vs. disk/persistent families | Performance, eviction, storage, and pricing differ | Do not apply one family's eviction/defaults to every SKU |

According to 2026 Tair documentation, **cloud-native clusters do not support in-place switching between proxy ↔ direct mode** on a running instance; changing modes requires provisioning/restoring/migrating to a new instance and updating client endpoints/drivers. Always verify **cloud-native vs. classic cluster**, edition, and connection mode before scaling.

### 4.3. Adding Shards Does Not Cure Every Hotspot

Tair supports scaling shard counts on eligible clusters. Keep in mind:

- **Cloud-native:** adding shards happens online with automatic rebalancing, though latency may fluctuate during resharding.
- **Classic cluster:** may migrate behind the scenes to a new instance, causing brief transient disconnections or short read-only states.
- Adding shards increases aggregate capacity, yet **cannot split a single hot key**.
- Removing shards migrates slots/data, risks connection drops, and raises utilization on remaining shards.
- Costs and shard limits vary by SKU.

Always inspect **CPU, QPS, bandwidth, and used memory of the hottest shard** before and after scaling—never look solely at total shard count.

### 4.4. How Big Keys and Hot Keys Differ

| Characteristic | Big Key | Hot Key |
| --- | --- | --- |
| Practical definition | Large in bytes or member count | High QPS / traffic volume |
| Example | A Hash holding 2 million learners | A 1 KiB String serving 20,000 GET/s |
| Primary risk | Memory skew, blocking commands, network bytes | CPU/network/connection saturation, latency spikes |
| Typical detection | Top Key Statistics (large keys), offline key analysis | Top Key Statistics (hot keys), app telemetry |
| Root remediation | Split keys, shard collection members, offload to OSS | L1 cache / read-only copies / split business key |
| Can they happen together? | Yes | Yes |

A big key accessed frequently creates severe traffic; a tiny hot key can generate tens of thousands of network round trips while occupying minimal RAM.

## 5. Safely Detecting Hot Keys, Big Keys, and Shard Skew

### 5.1. Start With Tair CloudDBA

Documentation for **Top Key Statistics** (updated **August 25, 2026**) describes console diagnostics:

1. Open **Tair (Redis OSS-Compatible) Console → Instances**.
2. Select the target region and instance.
3. Navigate to **CloudDBA → Top Key Statistics / Real-time Key Statistics**.
4. Review **hot keys by QPS** and large keys by member count/memory.
5. Check which **node/shard** serves the key and its history within supported windows.
6. Cross-check **Performance Monitoring → Data Node** against proxy/instance metrics.

Hot-key statistics support varies by Tair/Redis version. 2026 docs note that some newer versions flag hot keys above **5,000 QPS** by default (tunable via `hotkey-threshold`), while older versions use different thresholds. That is simply a **monitoring threshold**, not a universal promise that 4,999 QPS is always safe.

### 5.2. Scope Differences Between Real-Time Console and Offline Key Analysis

- **Real-time Top Key:** captures keys actively receiving requests; it does not scan the entire keyspace.
- **Offline Full Key Analysis:** parses RDB backups to uncover sizes, TTLs, and distributions; it does not measure live QPS.
- Certain features do not apply across all **Tair editions, Redis versions, or disk-backed instances**.
- After an instance restart or HA switchover, top-key counters reset; always record when the dashboard was inspected.

**Never cite an “empty Top 10 hot keys list” as proof that no hotspot exists** if metrics reset recently or the instance type does not support collection.

### 5.3. Low-Risk Diagnostic Redis CLI Commands

Run only against **test instances or approved production instances**, over private VPC endpoints with policy-compliant TLS/credentials:

~~~bash
# Retrieve endpoints and credentials from a secret store; never expose passwords in shell history.
# INFO may be restricted depending on edition/ACL.
redis-cli -h "<tair-private-host>" -p 6379 INFO stats
redis-cli -h "<tair-private-host>" -p 6379 INFO memory
redis-cli -h "<tair-private-host>" -p 6379 INFO commandstats

# Inspect a specific known key rather than scanning the entire keyspace.
redis-cli -h "<tair-private-host>" -p 6379 TYPE "course:123:summary"
redis-cli -h "<tair-private-host>" -p 6379 STRLEN "course:123:summary"
redis-cli -h "<tair-private-host>" -p 6379 TTL "course:123:summary"
~~~

These examples are illustrative: ACLs, endpoints, and TLS vary, and not all commands work across all Tair architectures. Avoid passing raw passwords via `-a password` to prevent leakage in shell history and process lists; use security-approved credential or tunnel mechanisms.

Reference metrics:

| Metric | Interpretation |
| --- | --- |
| `keyspace_hits / keyspace_misses` | Hit effectiveness across Redis lookups |
| `evicted_keys` | Keys evicted due to memory pressure and eviction policy |
| `expired_keys` | Keys expired and reclaimed |
| `used_memory` | Engine-reported memory usage |
| `instantaneous_ops_per_sec` | Current engine throughput |
| `connected_clients` | Client TCP connections (not equivalent to SQL concurrency) |
| `total_net_input_bytes/output_bytes` | Cumulative network traffic over time |
| Commandstats / slow logs | Command mix and slow execution outliers |

### 5.4. Commands That Can Cause Outages

**Never run these casually in production:**

- `KEYS *`: scans the entire keyspace, blocking the event loop.
- `HGETALL` on massive Hashes or `LRANGE 0 -1` on huge Lists: transfers massive payloads.
- Long-running `MONITOR`: adds heavy CPU/network overhead and exposes keys/commands.
- Unchecked `DEBUG OBJECT` or `MEMORY USAGE`: can add load depending on object size/implementation.
- `FLUSHALL`/`FLUSHDB`: destructive data wipe.
- `DEL` on a giant key can block the thread; use `UNLINK` when supported and evaluated for impact.

`redis-cli --bigkeys`/`--memkeys`/`--hotkeys` iterate across keys and add load; run them only off-peak after verifying dataset/edition safety. Prefer the management console operationally.

### 5.5. Investigating Per-Shard Skew

Hypothetical telemetry:

~~~text
Shard A  CPU 92%  Memory 94%  QPS 38k  Bandwidth 95%
Shard B  CPU 17%  Memory 31%  QPS  6k  Bandwidth 15%
Shard C  CPU 12%  Memory 29%  QPS  5k  Bandwidth 13%
Shard D  CPU 10%  Memory 26%  QPS  5k  Bandwidth 12%

Instance average CPU: 32,75%
Instance average memory: 45%
~~~

Diagnosis: the danger lies entirely on **Shard A**, not aggregate capacity. Inspect hot keys, big keys, hash tags, and upstream callers. Buying more shards while traffic remains pinned to A leaves p99 unchanged.

### 5.6. Slow Logs Do Not Prove a Key Is Not Hot

A key serving 30,000 GET/s at 200 microseconds each will never show up in slow logs configured with a millisecond threshold. **Tair slow logs record only slow commands exceeding a duration threshold**; high QPS and slow per-command latency are separate dimensions.

Always combine **Top Key Statistics, data-node CPU/QPS, network metrics, and application telemetry** instead of inspecting SlowLog alone.

## 6. Classifying Hotspots and Choosing Remediations

~~~mermaid
flowchart TD
    A["High p99 / throttling / OOM"] --> B{"Load skewed across shards/partitions?"}
    B -->|"No"| C["True capacity exhaustion or SQL/client/network bottleneck"]
    B -->|"Yes"| D{"Single key/row with extreme QPS?"}
    D -->|"Yes, mostly GET"| E["L1 cache / coalescing / replicated hot reads"]
    D -->|"Yes, mostly WRITE"| F["Atomic updates / sharded counters / idempotency"]
    D -->|"No, narrow key range"| G["Partition key redesign / salting / hashing"]
    D -->|"Big key"| H["Split member sets / offload blobs / UNLINK"]
    C --> I["Tune workload, scale instance, benchmark"]
    E --> J["Measure consistency, p99, node skew"]
    F --> J
    G --> J
    H --> J
    I --> J
~~~

**Diagnose by access pattern before acting.** Replicating a hot read key helps immutable data, yet causes severe correctness bugs if applied to rapidly updating inventory, scores, or exam states.

## 7. Mitigating Read-Heavy Hot Keys on Tair

### 7.1. Decoupling Business Popularity From a Single Database Key

Suppose popular course `course:123` is queried by 80% of learners. If every request executes:

~~~text
GET course:123:summary → one Redis slot → one shard
~~~

then scaling **application instances** from 10 to 100 can actually **make Redis hotter** as more instances hit the same key.

Preferred mitigations:

1. Cache small, infrequently changing payloads in **per-process L1 cache**.
2. Reduce redundant Redis calls via intra-instance **request coalescing**.
3. Use **stale-while-revalidate** when brief staleness is acceptable.
4. Consider **read/write splitting** if supported and consistency allows.
5. Where necessary, **replicate read-only hot keys** across keys mapped to different shards with verified distribution.
6. Apply throttling and backpressure to protect backend tiers.

Never replicate consistency-sensitive data without synchronized updates and versioning.

### 7.2. L1 Caffeine + L2 Tair + Data Source

~~~mermaid
flowchart TD
    CLIENT["Client"] --> APP["Spring Boot service"]
    APP --> L1{"L1 Cache Caffeine<br/>per process"}
    L1 -->|"Hit"| RESP["Return response"]
    L1 -->|"Miss"| L2{"L2 Tair"}
    L2 -->|"Hit"| FILL["Populate L1 with short TTL"]
    FILL --> RESP
    L2 -->|"Miss"| LOAD["Coalesce + load from RDS/NoSQL"]
    LOAD --> PUT["Populate L2 with TTL + jitter"]
    PUT --> FILL
~~~

L1 cuts latency and Tair QPS/egress, though it lacks cross-instance consistency by default. When course data updates:

- Trigger **cache invalidation** via reliable events.
- Include a **version** in the key (`course:123:v42`) if callers/writers know the latest version.
- Keep L1 TTL very short for stale-tolerant content.
- Never serve unchecked stale L1 values for security permissions, prices, or exam grades.

Suppose 50 app instances each receive 1,000 requests/s for the same hot key, with a 98% L1 hit rate:

~~~text
Without L1:  50 × 1.000 = 50.000 Redis GET/s
With L1:     50 × 1.000 × (1 - 0,98) = 1.000 Redis GET/s
Reduction:   98% Redis GET volume for this workload
~~~

This represents an expected steady-state reduction; always measure warm-up, churn, TTL bounds, and key distributions. Unmanaged distributed L1 caches still risk business bugs from stale data.

### 7.3. Single-Flight / Request Coalescing

When 500 concurrent requests hit a cache miss simultaneously, only one loader should query the origin rather than firing 500 DB reads.

**Within one JVM**, Caffeine `Cache.get(key, mappingFunction)` or `AsyncLoadingCache` coalesces per-key loads according to library semantics, preventing local thundering herds.

**Across multiple JVMs/Pods**, local coalescing is insufficient; combine distributed locks, bounded waits, stale fallbacks, or queues. Distributed locks require TTL/leases, owner tokens, timeouts, failure paths, and idempotency—never issue bare `SETNX` and forget release logic.

### 7.4. Spreading Hot Reads via Replicated Copies

If `course:123:description` is nearly immutable, you can create N copies:

~~~text
course:123:desc:copy:0
course:123:desc:copy:1
course:123:desc:copy:2
course:123:desc:copy:3
~~~

Clients select a copy via a stable hash of user or request ID to spread GETs across hash slots. **However**, 4 distinct key names do not automatically land on 4 distinct shards—verify slot placement and per-node traffic. Never include a shared hash tag like `{course:123}` across copies, or all copies stay on the same slot.

**Risks:**

- Every update must update or invalidate all N copies.
- During propagation windows, clients may observe inconsistent versions.
- Increases memory consumption and billing.
- Concurrent expiration across N copies can trigger an origin DB burst.
- Tenant isolation and authorization rules must remain intact on every copy.

Tair docs recommend replicated hot keys as an **emergency consistency-trading measure**, not a default pattern for arbitrary keys. For write-heavy workloads, redesign the data model instead.

### 7.5. Read Replicas and Consistency

**Read/write splitting** boosts read-heavy throughput when the architecture supports it. Because primary-to-replica replication lags, workflows needing immediate read-after-write (such as updated learner grades) must use a **strong-read path** or authoritative store.

Distinguish clearly:

- **Read-only cache keys:** tolerate seconds or minutes of staleness.
- **Inventory/scores/payment state:** require strict correctness; never read unconfirmed replicas.
- **Rate limits/quotas:** enforce atomically at the control point rather than reading stale quota replicas.

### 7.6. Verifying Effectiveness

Measure before and after changes:

| Metric | Target |
| --- | --- |
| Hot-key GET/s on Tair | Decreases rather than shifting onto another shard |
| Max node CPU/bandwidth | Drops on previous hot shard without creating a new one |
| L1 hit rate | Increases as expected with tracked staleness |
| RDS fallback QPS | Remains flat without stampede spikes |
| API p95/p99 | Improves under peak load |
| Business freshness | Stays inside staleness tolerance |
| Memory per shard | Stays within budget despite key copies |
| Cost/request | Net favorable across App L1 + Tair + DB |

## 8. Mitigating Write Hotspots: Atomicity and Sharded Counters

### 8.1. Why Write Hotspots Are Harder Than Read Hotspots

If 20,000 learners simultaneously increment a view counter:

~~~text
INCR course:123:views
~~~

Redis executes the increment atomically on one shard, yet **every write still hits the same key and slot**. L1 caches cannot absorb genuine state mutations without breaking accuracy, and randomly writing to replicated keys breaks counter semantics unless properly aggregated.

### 8.2. Sharded Counters for Eventually Aggregated Data

Split the counter across N buckets:

~~~text
course:123:views:bucket:00
course:123:views:bucket:01
...
course:123:views:bucket:15
~~~

Pick the bucket using a stable hash of `eventId` or `requesterId` so writes distribute evenly. For exact event counting, require **unique event IDs and idempotency** so retries never double-count.

~~~text
Write path:
  bucket = hash(eventId) mod 16
  INCR course:123:views:bucket:<bucket>

Read path:
  SUM(GET 16 buckets)  -> approximate/live aggregate view
  or background aggregate into durable datastore periodically
~~~

**Trade-off:** reading requires fanning out across all buckets and no longer offers a single-key atomic total read. If reads require an instantaneous exact global total, use another transactional/linearized mechanism with corresponding latency and cost. Never use deferred-sum sharded counters to enforce **inventory limits, monetary debits, or strict exam seat caps**.

### 8.3. Splitting by Business Granularity

Suppose a course leaderboard uses a huge Sorted Set `rank:global`. Rather than funneling all writes into one key:

- Partition leaderboards by `courseId`, `semesterId`, or cohort if product rules permit.
- If a global ranking is still needed, run batch aggregations or use an appropriate analytics engine.
- Avoid `ZRANGE` over millions of members; paginate top-N subsets and bound set sizes.
- Inspect `ZCARD`/`HLEN`/top-key statistics before altering keys.
- Store large blobs in OSS instead of stuffing multi-MB videos/PDFs into Redis strings.

### 8.4. Hot Rows From Multi-Worker Status Updates

If 100,000 events update the single row `exam:2026-11-29:active-count` in Tablestore, Lindorm, or MongoDB, that row becomes a hotspot regardless of other keys.

Switching to **append-only events with a distributed partition key** and periodic windowed aggregation helps, provided you handle:

- Idempotent event ingestion.
- At-least-once queue delivery semantics.
- Event ordering and late arrivals.
- Aggregation checkpoints.
- Recovery correctness.
- Per-tenant backpressure and throttling.

**Never replace a strict global atomic compare-and-set invariant with an eventually aggregated sharded counter.**

## 9. Cache Avalanche, Penetration, and Stampede

### 9.1. Distinguishing Five Common Failure Modes

| Scenario | Description | Consequence |
| --- | --- | --- |
| **Cache penetration** | Flood of requests for nonexistent keys always misses | Useless queries hitting RDS/NoSQL |
| **Cache breakdown / stampede** | One hot key expires and concurrent requests reload it simultaneously | DB spike targeting the same object |
| **Cache avalanche** | Many keys expire together or Redis becomes unavailable | Mass cache misses overloading the backend |
| **Hot key without misses** | A key stays in cache (100% hit), yet GET/s is extreme | One Redis shard or proxy saturates |
| **Big key** | Oversized value or huge collection | Latency spikes, bandwidth and memory strain |

### 9.2. TTL Jitter to Spread Expirations

If 1 million keys load at 12:00 with a fixed 300s TTL, all 1 million can expire together at 12:05.

Instead of uniform `TTL = 300`, apply:

~~~text
TTL = baseTTL + uniformRandom(0, jitter)
baseTTL = 300 seconds
jitter  = 0..90 seconds

Expiration spread over ~90 seconds instead of a single instant.
~~~

**Caveat:** maximum staleness tolerance must allow up to 390 seconds. If content must never exceed 5 minutes of staleness, subtract jitter downward or shorten `baseTTL`—never let “random TTL” violate business freshness SLAs.

### 9.3. Negative Caching and Bloom Filters

When callers query nonexistent course IDs, cache a **not-found sentinel** with a short TTL (e.g., 10–30 seconds):

~~~text
GET course:999999 → cache miss
RDS SELECT ... → 0 rows
SET course:999999:summary "<missing>" EX 15
Subsequent GETs → return 404 without hitting RDS
~~~

A **Bloom filter** can quickly reject keys guaranteed not to exist when datasets and update flows allow. Remember that Bloom filters have **false positives** (no false negatives when properly maintained) and need updates when new records appear.

Never cache 404s for long periods when new entities can be created immediately, and never allow negative caching to leak cross-tenant record existence. Enforce authorization checks before serving private keys or cached responses.

### 9.4. Stale-While-Revalidate and Soft TTL

Maintain two expiration thresholds:

~~~text
hard TTL = 10 minutes  (Redis key expiry)
soft TTL = 2 minutes   (metadata inside cached value)

Before soft TTL: return cached value.
After soft TTL, before hard TTL:
  return stale only if business allows,
  one loader refreshes in background.
After hard TTL: cache miss, bounded refresh / fallback.
~~~

Required safeguards:

- **Never serve stale values** for grades, credits, or permissions needing strict consistency.
- Cap stale serving windows if the backend stays unreachable.
- Track last successful refresh timestamps and metrics.
- Pair with event-driven invalidation for critical mutations.
- Version serialization payloads to avoid schema mismatches across deployments.

### 9.5. Request Coalescing and Distributed Locks

Pattern to limit DB stampedes on Redis misses:

~~~text
Request A: cache miss → acquire lock key:load:course:123
Request B: cache miss → lock busy → wait briefly / use stale
Request C: cache miss → lock busy → wait briefly / use stale
Request A: load DB, put Redis, release own lock
B and C: read refreshed cache
~~~

**Locks must include a TTL and unique owner token** so a crashed holder does not deadlock the key and cannot release another worker's lock. Provide bounded fallbacks if the holder crashes rather than letting waiting requests stampede DB:

~~~text
SET lock:course:123 <unique-token> NX PX 5000
~~~

Release locks via atomic token verification rather than bare `DEL lock:course:123`:

~~~lua
-- Illustrative EVAL script; review thoroughly before any production use.
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
~~~

**This is a lightweight anti-stampede cache lock**, not a consensus/transactional lock for critical state mutations. If a slow loader outlives the TTL and a second loader acquires the lock, overlapping writes can occur; add version checks, fencing, or stale-write rejection based on your threat model.

### 9.6. Rate Limiting and Circuit Breakers

When Tair or NoSQL backends saturate:

- Rate-limit at API gateway, SAE, or ACK ingress layers.
- Enforce concurrency caps and backpressure to stop retry storms.
- Serve bounded stale payloads only where business policy permits.
- **Throttle RDS fallback**: a Tair outage must never unleash 50,000 QPS onto a 500-QPS RDS primary.
- Trip circuit breakers to shield downstreams and return `429`/`503` with `Retry-After`.
- Apply **per-tenant quotas** so one noisy class or tenant cannot starve everyone else.

**Rate limiting is damage control, not capacity expansion.** Fix underlying key skew or upgrade capacity afterward.

## 10. Spring Boot: Cache-Aside Example With TTL Jitter

### 10.1. Java Architecture

The service uses **Spring Data Redis** (`StringRedisTemplate`) and RDS (`JdbcTemplate`), keeping large learner files out of cache.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as Spring Boot
    participant C as Tair Redis
    participant DB as RDS
    U->>API: GET /courses/123/summary
    API->>C: GET course:123:summary
    alt Cache hit
       C-->>API: JSON/text summary
       API-->>U: 200 summary
    else Cache miss
       API->>DB: SELECT summary WHERE id=123
       DB-->>API: row or none
       API->>C: SET summary with TTL jitter
       API-->>U: 200 / 404
    end
~~~

### 10.2. Integratable Java Example

Assumes Java 17+, Spring Boot 3.x, Spring Data Redis, and Spring JDBC paired with a lab RDS `course(id, summary)` table:

~~~java
package com.example.learning.cache;

import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class CourseSummaryCacheService {
    // Lab only. In production, use a versioned typed envelope to avoid sentinel collision.
    private static final String NOT_FOUND = "<cache:not-found>";

    private final StringRedisTemplate redis;
    private final JdbcTemplate jdbc;

    public CourseSummaryCacheService(StringRedisTemplate redis, JdbcTemplate jdbc) {
        this.redis = redis;
        this.jdbc = jdbc;
    }

    public Optional<String> getSummary(long courseId) {
        String key = "course:" + courseId + ":summary";
        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            return NOT_FOUND.equals(cached)
                ? Optional.empty()
                : Optional.of(cached);
        }

        String value = jdbc.query(
            "SELECT summary FROM course WHERE id = ?",
            ps -> ps.setLong(1, courseId),
            rs -> rs.next() ? rs.getString(1) : null
        );

        if (value == null) {
            redis.opsForValue().set(
                key, NOT_FOUND, Duration.ofSeconds(15)
            );
            return Optional.empty();
        }

        long ttlSeconds = 300 + ThreadLocalRandom.current().nextLong(91);
        redis.opsForValue().set(
            key, value, Duration.ofSeconds(ttlSeconds)
        );
        return Optional.of(value);
    }
}
~~~

**Purpose:** demonstrates cache-aside, 15s negative caching, and 0–90s TTL jitter. **Intentional limitations of this lab example:**

- No authentication or tenant scoping; intended strictly for public lab data.
- No **single-flight/distributed lock**; concurrent requests during hot-key expiry still query RDS simultaneously.
- No **fallback/circuit breaker** on Tair timeouts; production must choose between bounded fail-open to DB or controlled errors.
- Sentinel `NOT_FOUND` risks collision with real text; production should wrap values in a **typed envelope** with schema version or status metadata.
- No invalidation hook when summaries update; setting TTL longer than allowed staleness breaks business rules.
- Returning a plain `String` does not distinguish “row missing” from “row exists with `NULL` summary” if `summary` is nullable.
- Connect over private VPC/TLS endpoints and never hardcode secrets.

### 10.3. Layering an L1 Local Cache

You can place Caffeine `Cache<String, CachedEnvelope>` in front of Tair with a short TTL and `maximumSize`/`maximumWeight` sized to JVM heap budgets.

~~~text
Request:
  L1 Caffeine (short TTL, e.g. 1–5s)
  → L2 Tair (TTL 5–6.5 minutes)
  → RDS data source
~~~

**1–5 seconds is solely an illustration for stale-tolerant course summaries**—never apply it to authorization checks or exam scores requiring strong consistency. Monitor **L1 hit ratio, Redis misses, RDS fallback QPS, and stale age** to verify real hot-key relief.

### 10.4. Spring Data Redis Cluster Connectivity

For Tair clusters:

- **Proxy mode:** endpoints/drivers behave similarly to standalone connections, subject to Tair configuration guidance.
- **Direct mode:** use cluster-aware drivers (e.g., Lettuce/Jedis cluster support) capable of handling slot redirects.
- Never assume connection modes can swap in place.
- Configure Redis passwords/ACLs and TLS versions per security policy.
- Size connection pools across `(SAE/ACK app instances) × (connections per instance)`; never open a fresh TCP connection per HTTP call.

### 10.5. Behavior When Tair Is Unavailable

~~~text
GET cache throws timeout
  → circuit breaker / rate limit evaluates fallback
  → if fallback permitted, query RDS with bounded concurrency
  → else return graceful degraded response / 503
  → do not retry Redis 20 times per HTTP request
~~~

Never swallow cache failures and unconditionally blast RDS with unbounded concurrency. A Redis outage can overwhelm RDS and turn a partial cache disruption into a total platform outage.

## 11. Tablestore: Capacity Units and Partition Key Design

### 11.1. Range Partitioning and the First Primary Key Column

A Tablestore wide table uses its **first primary key column as the partition key**. The service splits rows by partition-key ranges, meaning rows sharing the exact same partition key value **cannot spread horizontally across later key columns**.

Submission event example:

~~~text
BAD first primary key:
  timestamp = 2026-11-29T10:01:00Z
  student_id = 1001
  assignment_id = 31

NEXT:
  timestamp = 2026-11-29T10:01:01Z
  student_id = 1002
  assignment_id = 31

All writes at current time → upper end of sorted key range.
~~~

Tablestore **Table design best practices** (updated **June 22, 2026**) advises against leading with monotonically increasing timestamps for continuous write workloads; favor higher-spread fields such as user, device, or order IDs, or apply hash prefixes/bucketing.

### 11.2. Aligning Keys With Access Patterns

Common query: “fetch all submissions for student 1001 within a term.”

~~~text
PartitionKey: student_id = 1001
Sort/second key: submission_time = 2026-11-29T10:01:00Z
Third key: assignment_id = 31
~~~

Strength: each student's data is co-located, making per-student time scans fast. Risk: an unusually active student or synthetic test tenant can create a hot partition-key value. Track **cardinality, access frequency, and bytes per partition key value** rather than picking tidy field names blindly.

### 11.3. Keep Single Partition-Key Values Below ~10 GB

Tablestore recommends keeping data for **any single partition-key value under 10 GB**, because rows sharing the same value may not split as expected. This is a **best-practice guideline**, not a universal hard cap.

If one school tenant accumulates 200 GB of records, avoid pinning all rows to `schoolId=abc`:

~~~text
BAD:
  partition_key = school_abc

BETTER:
  partition_key = school_abc#bucket_00
  ...
  partition_key = school_abc#bucket_15
~~~

**Buckets must genuinely spread writes.** Appending a static per-school suffix keeps everything in one bucket; hash on `studentId`, `eventId`, or another high-cardinality attribute. School-wide queries will then read across all buckets and merge results.

### 11.4. Hash Prefixes, Bucketing, and Range-Query Trade-Offs

~~~text
Original:
  partitionKey = timestamp (monotonically increasing)

Candidate:
  partitionKey = hash(eventId) % 16
  sortKey      = timestamp + eventId
~~~

The bucketed design distributes writes across 16 partitions, but “read all events between 10:00 and 10:05” must **fan out across 16 partitions** and merge/sort—or leverage a Search Index or timeseries feature. Measure both **write throughput** and **read amplification** rather than optimizing writes in isolation.

If per-student timelines are needed, `studentId + time` can serve as a compound key or parallel index, while avoiding unnecessary secondary indexes that amplify write and storage costs.

### 11.5. Read/Write CUs

Per 2026 Tablestore **Basic concepts** and **Reserved read/write throughput** documentation:

- **1 read CU** corresponds to reading a row up to **4 KiB** in the base calculation model; larger rows round up.
- **1 write CU** corresponds to writing a row up to 4 KiB, rounded similarly.
- Exact CU consumption depends on operation type, consistency settings, and features; verify via SDK/console metrics.
- **Reserved CUs** (on eligible high-performance instances) guarantee per-second throughput and **are billed continuously even when unused** if >0.
- **On-demand CUs** cover usage exceeding reserved levels with distinct pricing and limits.

Hypothetical example:

~~~text
Incoming rows written per second = 2.000
Serialized row size = 6 KiB
Rounded write CU/row = ceil(6 / 4) = 2 CU

Estimated write throughput = 2.000 × 2 = 4.000 write CU/s.

Peak 3× = 12.000 write CU/s before retry/index/overhead.
~~~

This is a **simplified estimate** ignoring operation-specific formulas, row versions, secondary indexes, and retry amplification. Never use it as an exact billing forecast.

### 11.6. Reserved CUs Do Not Fix Hot Partitions

On a high-performance instance:

~~~text
Table provisioned reserved write = 20.000 CU/s
Total observed write = 6.000 CU/s

But a single partition key suddenly receives 11.000 CU/s.
=> May see throttling/error although table total is below 20.000 CU/s.
~~~

Tablestore documentation notes that **a single partition key exceeding 10,000 CU/s** can trigger `OTSCapacityUnitExhausted` under on-demand rules. **That figure is neither a safe target for arbitrary operations** nor a guarantee that every table receives 10,000 CU/s per key.

When throttling occurs:

1. Inspect request rates and skew by partition key.
2. Audit top tenants/events and key design.
3. Smooth bursts/retries with jittered exponential backoff.
4. Apply bucketing/salting that genuinely distributes writes.
5. Increase reserved CUs if aggregate table throughput is also short.
6. Benchmark read fan-out and cost after redesigning keys.

### 11.7. New Table Warm-Up Note

Per Tablestore documentation, **a new table starts with a single partition** and splits only as data grows and split criteria are met. Immediately bulk-loading massive data into a brand-new table can trigger hotspots before splits occur. Plan partition keys and warm-up/import pacing from the start.

### 11.8. Retention, Secondary Indexes, and Cost

A complete Tablestore capacity model includes:

- Base table storage × version retention count.
- Secondary index and Search Index storage footprints.
- Read/write CUs consumed by operations and index updates.
- On-demand bursts alongside reserved throughput charges.
- Data transfer, logging, and backup costs.
- Read amplification from scanning/merging N buckets.

Never equate Tablestore reserved CUs with RAM capacity or RDS compute units—they represent entirely different metering models.

## 12. Lindorm Wide Table: Region Planning and Avoiding Tail Hotspots

### 12.1. Range Regions and Split Mechanics

According to **Lindorm wide table design best practices** (updated 2026), data is partitioned into **regions** covering contiguous row-key ranges distributed across nodes. When a region reaches a size threshold (commonly **~8 GB** default reference) or triggers hotspot policies, the system can **split the region** and migrate a half to another node.

~~~mermaid
flowchart TB
    WRITES["Incoming wide-table writes"] --> ROUTE["Row-key range lookup"]
    ROUTE --> RA["Region A: 0000..3fff"]
    ROUTE --> RB["Region B: 4000..7fff"]
    ROUTE --> RC["Region C: 8000..bfff"]
    ROUTE --> RD["Region D: c000..ffff"]
    RA --> N1["Lindorm Node 1"]
    RB --> N2["Lindorm Node 2"]
    RC --> N3["Lindorm Node 3"]
    RD --> N4["Lindorm Node 4"]
    HOT["Sequential timestamps increasing"] -. "tail range" .-> RD
~~~

**Automatic splitting does not fix every hotspot**: if every write generates a strictly larger key, subsequent writes keep hitting the **highest-range tail region** even after splits. Poor key design leaves one node handling nearly all writes while others stay mostly idle.

### 12.2. Single-Row, Range, and Incremental Hotspots

| Type | Example | Why It Is Dangerous | Design Fix |
| --- | --- | --- | --- |
| **Single-row** | One row `global:activeUsers` updated 30,000 times/s | A single row cannot split across regions | Sharded counters / event logs + aggregation |
| **Range** | All writes fall under `tenantA#dateToday` | Concentrates onto one or adjacent regions | Add distributed prefixes/buckets |
| **Incremental tail** | Leading `timestamp` or auto-increment ID | All writes hit the end of the keyspace | Prepend hash, user, or device prefix before time |
| **Large single partition** | One customer has billions of events in one range | Memory, disk, and load skew | Composite row keys and planned partitioning |
| **Hot scan** | Continuously scanning newest rows | High read QPS hits one region | Read caches, indexes, query partitioning |

### 12.3. Aligning Row Keys With Query Patterns

Online learning telemetry example:

~~~text
BAD:
  rowKey = timestampMillis + "#" + deviceId

GOOD for per-device timeline:
  rowKey = hashPrefix(deviceId) + "#" + deviceId + "#" + timestampMillis
~~~

The second layout spreads devices evenly while keeping each device's events chronologically ordered under its prefix. **An extraordinarily chatty single device can still saturate its range**, requiring further splitting by `eventId` or time-bucket plus fan-out reads.

**Rule:** keys must balance **write distribution** and **primary query patterns**, rather than hashing arbitrarily and forcing every query into a full cluster scan.

### 12.4. Pre-Splitting and Bulk Imports

When creating a table for immediate multi-hundred-GiB ingestion, reactive splitting may lag behind. Lindorm documentation suggests:

- Starting SQL/HBase pre-split counts around **nodes × 4** as a baseline reference.
- For bulk loads, estimating pre-splits roughly as **data GiB / 8**.
- **More regions are not always better**: excessive region counts increase metadata and scheduling overhead.
- Split boundaries must match the **actual key distribution**; 64 empty splits at the wrong end do not relieve a tail hotspot.
- Monitor region counts, per-node load, and balancing activity post-import.

These formulas are **documented starting heuristics for specific workflows**; adapt them to your engine version, data skew, and lab tests rather than treating them as product SLAs.

### 12.5. Changing Row Keys Requires Migration

Never assume you can click “edit primary key” on a billion-row Lindorm table cleanly in place:

1. Define the new key layout and verify all supported queries.
2. Provision the new table/indexes under an approved schema.
3. Backfill old→new with **rate limiting**, row counts, and checksum checks.
4. Apply CDC, dual-writes, or outbox syncing to meet consistency needs.
5. Shadow-compare readers during migration and track replication lag.
6. Cut over readers first, then writers, preserving a rollback window.
7. Decommission the old table only after retention and backup checks pass.

Unthrottled migrations themselves can trigger **new ingestion hotspots**, IOPS spikes, and network saturation.

## 13. MongoDB: Shard Key Design Governs Scalability

### 13.1. How Shard Keys Drive Distribution

**ApsaraDB for MongoDB** provides replica sets and sharded clusters. In sharded clusters, collections split by shard key/chunks across shards. Alibaba Cloud's **Configure sharding to maximize the performance of shards** (**August 4, 2026**) recommends shard keys with:

- **High cardinality:** many distinct values.
- **Low frequency:** no single value dominates request volume.
- **Non-monotonic behavior:** avoid steadily rising keys that hammer the tail chunk/shard.
- **Reasonable query locality:** most queries filter on the shard key to avoid scatter-gather.

### 13.2. Range Sharding vs. Hashed Sharding

| Pattern | Benefit | Risk |
| --- | --- | --- |
| Range shard key | Targeted shard routing for key-range queries | Monotonic keys create insert hotspots |
| Hashed shard key | Evenly spreads rising/falling key writes | Range queries trigger scatter-gather |
| Compound shard key | Captures tenant/user/time dimensions | Field order and cardinality dictate skew |
| Low-cardinality key | Simple initial design | Hot values/chunks cannot be split effectively |

A monotonic `createdAt` shard key performs poorly under continuous inserts using range sharding. `studentId` offers higher cardinality, yet if one “global service account” owns 80% of documents, it still causes a hot shard.

### 13.3. Document Schema and Key Distribution Example

~~~json
{
  "_id": "evt_20261129_0001234",
  "schoolId": "school_42",
  "studentId": "student_1001",
  "eventTime": "2026-11-29T09:00:00Z",
  "kind": "COURSE_OPENED"
}
~~~

Candidate shard keys:

- `{ eventTime: 1 }`: hotspots on the newest time range.
- `{ studentId: "hashed" }`: evenly distributes per-student reads/writes; historical cross-student range scans require checking query plans.
- `{ schoolId: 1, studentId: 1 }`: groups by school, though huge schools must be evaluated for skew.
- Hashing by event ID spreads writes evenly while school/time queries risk scatter-gather.

**The exact same document schema can scale well or fail badly depending on query workload.** Evaluate common queries, multi-tenant skew, document sizes, indexes, sharding limits, and cost together.

### 13.4. Jumbo Chunks and Unsplittable Keys

ApsaraDB for MongoDB shard-scaling docs warn that **jumbo chunks** become unsplittable when too many documents share the exact same shard key value. Adding shards cannot split or move an indivisible chunk away.

Correct remediation steps:

1. Inspect chunk distribution, balancer logs, and shard utilization.
2. Identify splittable vs. unsplittable chunks.
3. Improve the shard key by appending suffix fields via **`refineCollectionShardKey`** (where version-supported) or planning **`reshardCollection`** where supported.
4. Execute during low-traffic windows; chunk migrations consume CPU, network, and disk IOPS.
5. Maintain backups, watch query latency/lag, and prepare rollback steps.

Upstream **MongoDB 4.4+** supports shard key refinement and **5.0+** introduces `reshardCollection`, though feature support on your exact **Alibaba Cloud edition and major version** must be checked first. Never initiate resharding on production solely because an upstream command exists.

### 13.5. The Balancer Does Not Fix Bad Key Models

The MongoDB balancer evens out chunk counts and data size across shards—it **does not balance QPS** when one chunk absorbs most queries or a shard key value cannot split. When one shard hits 95% CPU while peers sit at 20%, profile hot collections, key frequencies, and query predicates before adding nodes.

## 14. Combining Caches and Multiple NoSQL Stores in One Architecture

### 14.1. Separating Authoritative Sources and Cache Layers

~~~mermaid
flowchart TD
    USER["Learners / instructors"] --> API["Spring Boot API on ACK/SAE"]
    API --> L1["L1 Cache Caffeine"]
    L1 --> TAIR["Tair Redis OSS-compatible"]
    TAIR --> RDS[("RDS authoritative courses/grades")]
    API --> TS[("Tablestore learner events")]
    API --> LIND[("Lindorm time-series/wide table")]
    API --> MONGO[("MongoDB flexible documents")]
    API --> OSS[("OSS files/video blobs")]
    EVENTS["EventBridge / RocketMQ / MNS"] --> WORK["Async workers"]
    WORK --> TS
    WORK --> LIND
    WORK --> OSS
~~~

This diagram illustrates options—**not every project needs Tablestore, Lindorm, and MongoDB simultaneously**. Extra stores increase operational and consistency complexity; adopt each service only when data characteristics justify it.

### 14.2. Matching Stores to Access Patterns

| Need | Common Candidate | Poor Fit If |
| --- | --- | --- |
| Low-latency key lookup / short TTL | Tair/Redis | Used as the sole store for critical learner state without persistence/backup |
| High-scale wide table with read/write CUs | Tablestore | Primary key focuses writes onto one hot value |
| High-ingest wide table / time-series | Lindorm | Writing all records sequentially to a single row-key tail |
| Flexible schemas, nested documents | MongoDB | Low-cardinality shard key or monotonic write hotspots |
| Transactional grades / payments | RDS / transactional engine | Relying on eventual/stale cache as authoritative ledger |
| Videos / PDFs / large blobs | OSS | Cramming multi-MB payloads into Redis strings |

**Never swap databases merely because of a hot key** if the root cause is cache key design or a client retry storm.

### 14.3. Cache-Aside and Invalidation Flow

When Spring Boot updates a course summary in RDS:

~~~text
1. Begin/commit RDS transaction.
2. Publish domain event with courseId/version through reliable outbox.
3. Consumer invalidates or updates Tair key.
4. L1 caches expire quickly or receive invalidation/version event.
5. Clients that need strong consistency read writer/authoritative source.
~~~

**An RDS commit and a Redis `DEL` are not a distributed atomic transaction.** Failed invalidations leave stale data in cache; mitigate with outbox retries, bounded TTLs, and monitoring. For strictly consistent state, do not rely on eventual invalidation to protect grades or policies.

### 14.4. Multi-Tenancy and Hotspot Fairness

One large school tenant with 100,000 users can drive 80% of platform load. Keys keyed solely on `schoolId` can turn an entire partition hot.

Implement:

- **Per-tenant** rate limits and concurrency budgets.
- Student/event-level partitioning where business rules allow.
- Monitoring of top tenants while scrubbing raw PII from logs.
- Tenant-scoped cache keys for authorization-bound data.
- Dedicated pools or isolated instances for giant tenants if shared SLOs suffer.
- Never place a global hotspot lock across all tenants.

### 14.5. Event Ingestion and Queues

For clickstream and telemetry ingestion:

- Brokers absorb bursts, yet producer backlogs must still remain bounded.
- Align worker concurrency with downstream datastore write CUs/partitions.
- Carry idempotency keys so at-least-once delivery does not duplicate data.
- Avoid pinning order keys or partition keys to a constant `'global'`.
- Monitor queue lag, retries, dead-letter queues, and data freshness.

Queues **smooth traffic spikes and pace downstream writes**—they cannot raise the sustained write throughput of an unsplit hot partition.

## 15. Capacity Testing and Simulating Skewed Distributions

### 15.1. Three Load Distributions to Test

**Uniform:** every key receives similar traffic, establishing balanced upper-bound baselines.

**Zipf-like / skewed:** top keys attract most traffic, modeling viral courses, exam announcements, or livestreams.

**Temporal burst:** sharp surges when exams open or batch jobs trigger, potentially amplified by synchronized TTL expirations.

~~~text
Total cache GET = 20.000 QPS

Uniform:
  10.000 keys, ~2 GET/s each

Skewed:
  hot key       = 12.000 GET/s (60%)
  other keys    =  8.000 GET/s (40%)

Even with the same total QPS, shard CPU/p99 can differ greatly.
~~~

### 15.2. Controlled Test Scenarios

| Test | Purpose | Key Metrics |
| --- | --- | --- |
| Uniform GET | Measure balanced aggregate throughput | Per-node QPS/CPU/latency spread |
| Single hot GET | Expose hot-shard bottleneck | Max shard CPU, p99, timeouts |
| Big key read | Measure byte/network and large-payload cost | Bandwidth, response bytes, memory |
| Synchronized TTL expiry | Simulate cache avalanche | Miss QPS, RDS fallback, 5xx |
| Jittered TTL | Verify smoothed miss curves | Miss distribution, lower DB peak |
| L1 Caffeine on/off | Quantify Redis QPS offload | L1 hit rate, hot-key GET/s on Redis |
| Hot counter writes | Measure single-key write limits | Command latency, shard skew |
| Tablestore sequential timestamp | Induce tail hotspot | Partition throttling / `OTSCapacityUnitExhausted` |
| Tablestore hash-bucket keys | Verify spread vs. read fan-out | Write CUs, read CUs, p99 |
| MongoDB shard key skew | Evaluate `mongos` and balancer behavior | Per-shard CPU, chunks, migrations |
| Simulated instance restart | Validate cold-cache / DB fallback safety | DB spike, warm-up, recovery duration |

**Never inject synthetic load into production without an approved plan and quota.** Run tests on isolated lab instances with synthetic datasets, RPS caps, and automatic abort triggers on budget or error thresholds.

### 15.3. Never Judge by Average Latency

In a healthy-looking cache:

~~~text
p50 = 1 ms
p95 = 4 ms
p99 = 100 ms
mean = 5 ms
~~~

A 5 ms mean masks 1% of users hitting severe stalls. Define SLOs around **p95/p99**, error rate, freshness, and max shard utilization, keeping in mind CloudMonitor metric aggregation intervals.

### 15.4. Multi-Dimensional Capacity Envelopes

Suppose a Tair SKU lists 100k reference QPS. Do not plan to push 100k QPS when serving big keys or hot keys; establish a **measured sustainable envelope**:

~~~text
At p99 <= 10ms and timeout <= 0.1%:
  uniform 1KiB GET      : 70k QPS
  80%-one-key 1KiB GET : 18k QPS
  10KiB GET             : 16k QPS
  writes + persistence  : 22k OPS

All measurements are synthetic examples, NOT Alibaba Cloud guarantees.
~~~

Every workload shape yields a different ceiling. Size infrastructure for **realistic worst-case skew**, never brochure headlines.

### 15.5. Verifying Data Correctness After Load Tests

Performance numbers alone are incomplete—also verify:

- Did cache stale age remain within tolerance?
- Did retries drop or duplicate any writes?
- Did sharded counters reconcile accurately?
- Did Tablestore bucketed queries retrieve all expected buckets?
- Did MongoDB scatter queries degrade p99?
- Did clients reconnect cleanly after failovers?
- Did PII and tenant boundaries remain intact?
- Did actual spending stay inside the test budget?

## 16. Topology Scaling and Migration Risks

### 16.1. Tair: Scale the Right Bottleneck

When shard memory or node QPS hits limits:

1. Verify **cloud-native vs. classic cluster**.
2. Diagnose **hot keys/big keys** before adding shards.
3. For uniform memory pressure, scaling instance/shard memory may be needed.
4. For stale-tolerant reads, read/write splitting can offload primaries.
5. For bandwidth bottlenecks, examine **proxy bandwidth, data-node bandwidth, and payload size** together.
6. When adding shards, monitor **resharding duration, latency jitter, and failover behavior**.
7. Check connection-mode compatibility and cost.

Documentation for **Change the shard count of a cluster instance** (July 21, 2026) highlights:

- **Cloud-native:** adds shards in place and auto-rebalances; brief latency fluctuations may occur.
- **Classic:** migrates to a new underlying instance and switches over, potentially causing brief disconnections or read-only windows.
- **Deleting shards:** lowers capacity, risks brief drops, and reduces per-shard headroom.

Never trigger scaling blindly during peak traffic—migrations themselves consume CPU and network bandwidth.

### 16.2. Tablestore: Capacity CUs and Key Migration

Raising reserved read/write CUs helps when table-wide throughput is exhausted, yet **cannot split a single hot partition-key value**. When a key redesign is required:

1. Design the new schema and matching indexes.
2. Choose bucket count N and a deterministic mapping.
3. Backfill under rate limits to avoid throttling.
4. Run idempotent dual-writes or event replay per consistency rules.
5. Validate row counts, checksums, and query parity.
6. Switch reads to the new table.
7. Stop legacy writes and clean up only after retention checks.

Avoid unbounded full-table scans when querying across buckets without pagination and concurrency budgets.

### 16.3. Lindorm: Pre-Splitting and Region Balancing

- Adding nodes helps when load spans evenly across regions.
- For tail hotspots, redesigning **row-key ordering/prefixes** is paramount.
- Avoid mass manual region splits/moves during peak hours.
- Monitor per-region/node p99, disk usage, compactions, and network throughput.
- Keep migrations reversible with verified consistency.

### 16.4. MongoDB: Balancing Shards

Adding shards boosts aggregate storage and throughput for well-sharded collections. For monotonic ranges or single-tenant keys, balancing alone may fail to relieve the hot shard.

Before scaling shard counts:

1. Check shard key cardinality and frequency distribution.
2. Inspect per-shard CPU, I/O, connections, and chunk counts.
3. Identify jumbo or unsplittable chunks.
4. Review balancer schedules and migration network impact.
5. Prepare backups/recovery plans and test resharding in advance.
6. Never treat cluster topology changes as zero-impact operations.

### 16.5. HA Replicas Do Not Add Unique Storage Capacity

For a primary+replica Tair Redis cluster:

~~~text
4 primary shards × 8 GiB logical maxmemory = ~32 GiB distributed key space
4 replicas × 8 GiB copy memory             = ~32 GiB HA replica memory

Total deployed memory may be much higher, but
logical unique-data capacity remains about 32 GiB before headroom.
~~~

Exact usable space depends on instance family, memory overhead, and headroom. Replicas deliver HA and supported read scaling—they **do not double unique logical storage**. Likewise, MongoDB replica sets and Lindorm replicas serve HA/durability and count toward cost and RPO.

## 17. Monitoring, SLOs, and Shard/Partition Alerting

### 17.1. Tair Monitoring

Per **Tair View performance monitoring data** (updated **July 21, 2026**), dashboards expose CPU, memory, average latency, and QPS alongside per-data-node views that uncover skew.

Recommended metrics:

| Metric | Scope | Alert Condition |
| --- | --- | --- |
| CPU utilization | Per data node/shard | Sustained climb toward benchmarked saturation |
| Memory used / `maxmemory` | Per shard | Approaching eviction/headroom limit |
| Bandwidth ingress/egress | Per shard + proxy | Approaching network caps on big-key workloads |
| QPS by node | Per shard | Hot node running multiples above peers |
| Top hot-key QPS | Per key | Single key dominates shard throughput |
| Top big-key size/members | Per key | Payload/member size breaches policy |
| Cache hit ratio | App + Redis | Sustained drop accompanied by rising DB fallback |
| Evicted/expired keys rate | Per instance/node | Unexpected evictions or TTL avalanche |
| Connection count | Client, proxy, node | Near `maxclients` or proxy limits |
| Slow commands / blocked ops | Per node | High-complexity commands or big-key stalls |
| App p95/p99/timeouts | API/RPC | End-user SLO breached |

Thresholds like 70%, 80%, or 90% are **starting heuristics**, not fixed SLAs. Use Tair troubleshooting guides for high CPU and data-node memory to calibrate alerts against real benchmarks and instance specs.

### 17.2. Tablestore Monitoring

Tablestore integrates with **CloudMonitor** across instances, tables, indexes, and timeseries metrics. Docs updated **September 4, 2026** warn that **monitoring-window averages can hide sub-second microbursts**.

Monitor:

- Consumed vs. reserved read/write CUs.
- Throttling errors (`OTSCapacityUnitExhausted`, `OTSFlowControl`) and timeouts.
- Per-table/partition request concentration via tracing/instrumentation.
- Top partition keys instrumented in app telemetry (without logging raw PII).
- Query p95/p99, retries, backoff counts, and cache hits.
- Search/secondary index storage and CU billing.
- Data freshness age on critical query paths.

### 17.3. Lindorm and MongoDB

- Lindorm: region counts, splits/compactions, per-node CPU/IOPS, network traffic, hot rows/ranges, slow queries.
- MongoDB: per-shard CPU/disk/network, chunk distribution, balancer migrations, shard-key skew, slow scans, targeted vs. scatter queries.
- Across all stores: **p99, error rates, and data correctness/freshness** govern sign-off.

### 17.4. Illustrative Learning Platform SLOs

~~~text
Public course summary endpoint:
  p99 < 100 ms
  5xx < 0,2% over 15 minutes
  stale course metadata < 5 minutes

Student exam submission:
  No duplicate submission for same idempotency key
  authoritative write confirmed before HTTP success
  cache cannot override authoritative status

Tablestore learner-event ingestion:
  accepted events durable / retriable by eventId
  429/403 throttle rate below agreed alert threshold

Tair per-shard:
  max shard utilization below tested safe envelope
  no unplanned evictions for critical data
~~~

These are **illustrative teaching targets**, not Alibaba Cloud SLAs. Real applications should define p99 end-to-end across frontend, API, cache, and database, prioritizing correctness over cache hit rate.

### 17.5. Aligning Dashboards on a Shared Timeline

An outage often cascades from synchronized TTL expiry → dropping Tair hit ratio → surging RDS QPS → Spring Boot timeouts → API retries compounding Tair and RDS overload.

Plot metrics on a unified timeline:

~~~text
12:00:00 Cache TTL expiry spike
12:00:03 Cache miss ratio increases
12:00:06 RDS QPS and pool wait increase
12:00:08 Spring Boot p99 exceeds SLO
12:00:11 API retries amplify backend traffic
~~~

Five-minute CPU averages blur second-scale causality; use fine-grained metrics and traces to trace root cause accurately.

## 18. FinOps: Capacity and Real-World Costs

### 18.1. Cost Drivers Vary Across Products

| Service | Pricing Drivers | Key Note |
| --- | --- | --- |
| Tair/Redis | Architecture, memory/compute class, shard/replica counts, bandwidth, billing plan | Total GB memory alone does not dictate configuration cost |
| Tablestore | Reserved/on-demand read/write CUs, data/index storage, feature usage | Reserved CUs > 0 incur charges even when idle |
| Lindorm | Compute nodes, storage, engine/indexes, capacity tier | Excessive regions or indexes inflate costs |
| MongoDB | Shard/replica nodes, storage, backups, network | Extra shards/replicas multiply infrastructure cost |
| Spring Boot + Caffeine L1 | App instance RAM/CPU and tuning effort | Cuts Redis network QPS while raising JVM RSS |
| RDS/OSS downstream | DB queries, storage/requests/egress | Cache miss amplification can spike downstream bills fast |
| CloudMonitor/SLS/ARMS | Metrics/logs/traces ingestion and retention | Manage sampling, PII redaction, retention periods |

Never confuse **SAE Cost Units (CUs)** with **Tablestore Capacity Units (CUs)**—same abbreviation, completely unrelated definitions and billing models.

### 18.2. Tablestore Reserved vs. On-Demand

For a high-performance table:

~~~text
Reserved write throughput = 3.000 write CU/s
Actual usage typical      = 2.000 write CU/s
Peak actual usage         = 8.000 write CU/s for 10 minutes

Reserved CUs are billable even during 0 write usage.
On-demand usage above reserved incurs additional usage-based charges.
~~~

This illustrates the **conceptual model**, not exact billing math. Consult console pricing for your exact region and instance type. Setting reserved capacity too low drives high on-demand costs; setting it too high wastes budget during idle hours. Single-key limits still apply regardless of high aggregate reserved CUs.

### 18.3. Comparing a Tair Cluster With vs. Without L1 Caching

Assuming **50 Spring Boot instances**:

~~~text
Peak GET before L1:       40.000 Redis GET/s
Average response payload: 2 KiB
Raw response traffic:     ~78 MiB/s

After L1 deployed:
  L1 hit rate = 80%
  Redis GET/s = 40.000 × (1 - 0.80) = 8.000
  Raw response traffic ~15,6 MiB/s
  Delta ~62,4 MiB/s from cache → applications
~~~

This covers **raw payload traffic only**, excluding metadata, network/proxy framing, compression, TLS, and warm-up bursts. Evaluate net value against JVM L1 RAM across 50 pods, GC overhead, staleness bounds, and reduced RDS fallback.

### 18.4. Phased Sizing Instead of Blind Overprovisioning

1. Benchmark in a test environment using representative data and key skew.
2. Provision for peak load plus **measured headroom**.
3. Configure alerts on *max shard* as well as instance totals.
4. Scale when real demand or verified growth forecasts require it.
5. Maintain buffers for resharding, failover, and node replacement.
6. Compare costs of key-model fixes vs. adding instances.
7. Maintain budget owners, approvals, and resource cleanup plans.

**Fixing a root-cause hot key often outperforms doubling shard counts**, provided before/after p99 and shard skew metrics confirm it.

## 19. Security, Sensitive Data, and Resilience

### 19.1. VPCs, Endpoints, and TLS

- Place Tair, Tablestore, Lindorm, MongoDB, and compute inside **VPCs/private networks** using approved endpoints.
- Restrict security groups and whitelists strictly to authorized sources.
- Enforce TLS/SSL and hostname verification where supported.
- Scope IAM/RAM permissions by service, instance, and action instead of granting full admin.
- Never benchmark over public Internet endpoints unnecessarily.
- Never log credentials, Redis auth tokens, MongoDB connection URIs with passwords, or PII.

### 19.2. Separating RAM Governance From Data-Plane Access

**RAM** governs cloud control-plane APIs (provisioning, metrics, config changes). **Redis ACLs/passwords, MongoDB database roles, and Tablestore data policies** govern data operations within each service. Permission to view an instance in the console **should not automatically imply permission to read all learner records**.

For Java services on ECS/ACK/SAE:

- Use temporary credentials and instance/workload RAM roles suited to the runtime.
- Restrict read/write permissions to specific buckets, tables, or tenant instances.
- Support credential rotation, revocation, and audit trails.
- Never bake AccessKeys or DB passwords into container images or JARs.
- Namespace cache keys by environment, tenant, and schema version as needed.
- Never treat cached records as the sole proof of user identity or authorization.

### 19.3. Preventing PII Leaks in Hot-Key Telemetry

Key names like `student:email@example.com:grade` can show up in Top Key Statistics and diagnostic logs. Use opaque IDs and keep emails/tokens out of Redis key strings. For multi-tenant datasets, verify app-level authorization **before serving cache hits**.

Restrict production top-key inspection to authorized personnel, and scrub identifiers before forwarding diagnostics to SLS or public tickets.

### 19.4. Persistence, HA, and Backups

- Tair may use HA replicas and AOF/RDB persistence depending on SKU, yet **cache replicas are not backups against accidental deletion**.
- On cache loss, ensure applications perform **warm-up and rate-limited fallback** without flooding RDS.
- Tablestore, Lindorm, and MongoDB holding durable state require automated backups, retention policies, recovery plans, and periodic restore drills.
- Redis eviction policies can drop keys **before TTL expiry** under memory pressure.
- Never use caches as authoritative ledgers for payments or exam grades without proper durability and consistency guarantees.
- Cross-region replication carries explicit RPO/RTO bounds; factor data-loss windows into DR plans.

### 19.5. Eviction Policies Differ Across Instance Families

Per 2026 Tair docs, **DRAM/Redis OSS-compatible memory-based** families default to `volatile-lru` on certain editions, whereas **persistent memory-optimized** instances may default to `noeviction`; **SSD/ESSD-backed** variants exhibit different behaviors.

Do not transfer self-hosted Redis `maxmemory-policy` assumptions onto managed Tair without verifying edition constraints. Under `noeviction`, full memory rejects writes; under active eviction, critical keys may disappear early and spike DB fallback QPS.

**For data that must persist**, use a proper database or storage engine instead of treating eviction behavior as retention control.

## 20. Lab A: Detecting a Tair Hot Key

### 20.1. Objective

Using an authorized **Tair/Redis OSS-compatible test instance**:

1. Create a synthetic “course summary” key.
2. Generate controlled uniform and skewed traffic at **equal total OPS**.
3. Observe QPS, CPU, network traffic, and top keys per shard.
4. Apply an L1 cache or client-side read reduction.
5. Compare p95/p99, timeouts, and estimated cost.
6. Clean up demo keys without touching production data.

### 20.2. Safety Conditions and Guardrails

- Use a private VPC lab instance with minimal ACL permissions.
- Document architecture, edition, connection mode, and data shard count.
- Verify Top Key Statistics support; otherwise instrument client telemetry.
- Define budget, rate caps, and maximum test duration beforehand.
- Never run `KEYS *`, `MONITOR`, or `FLUSHALL`.
- Ensure tests never impact shared services.
- Record TTLs, retention, and key ownership.
- Verify that your load generator explicitly supports **fixed keys / skewed distributions** rather than assuming defaults generate hotspots.

### 20.3. Step A1 — Create Demo Keys

~~~bash
# CLI example; use approved test endpoints and auth/TLS mechanisms.
redis-cli -h "<tair-lab-private-endpoint>" -p 6379 \
  SET "lab:course:123:summary" "public-course-summary" EX 300

redis-cli -h "<tair-lab-private-endpoint>" -p 6379 \
  GET "lab:course:123:summary"

redis-cli -h "<tair-lab-private-endpoint>" -p 6379 \
  TTL "lab:course:123:summary"
~~~

**Run only with compliant ACLs/TLS**, never passing passwords inline. Demo keys must never contain PII.

### 20.4. Step A2 — Uniform Load

Populate **1,000 synthetic keys** from a script inside your **learner lab environment**; distribute 2,000–5,000 GET OPS/s evenly **within instance quotas**. Log total OPS, p95/p99, per-node CPU/bandwidth, and errors.

Do not run unapproved scripts generating hundreds of thousands of keys; the aim is **measuring distribution**, not crashing the instance.

### 20.5. Step A3 — Skewed Load

Maintain the same total OPS as Step A2 while directing 70–80% of GETs to `lab:course:123:summary`. Observe:

- Which node owns the hot key.
- Hot-key QPS reported by CloudDBA (if supported).
- Max shard CPU and network bandwidth.
- Client p99, timeouts, and error rate.
- RDS fallback QPS if routed through Spring Boot.

**Keep total QPS, payload size, client concurrency, and network paths constant**, or skewed comparisons become inconclusive.

### 20.6. Step A4 — Hot-Key Mitigation

Enable short-TTL L1 caching and single-flight in the Spring Boot lab, or simulate cutting repeat Redis GETs on the same key by 90%:

~~~text
Before mitigation:
  Total GET = 5.000/s, hot-key share = 80%
  Hot-key GET = 4.000/s

After mitigation:
  L1 hit 90% for hot-key requests
  Redis GET for hot-key ≈ 4.000 × 10% = 400/s
~~~

These figures are **theoretical estimates**; measure actual hit rates, JVM heap usage, and stale age directly.

### 20.7. Step A5 — Record Results

| Metric | Uniform | Skewed | Skewed + L1 |
| --- | ---: | ---: | ---: |
| Total application requests/s | Measure | Measure | Measure |
| Redis GET/s | Measure | Measure | Measure |
| Hottest key GET/s | Measure | Measure | Measure |
| Max node CPU | Measure | Measure | Measure |
| Max node bandwidth | Measure | Measure | Measure |
| App p99 | Measure | Measure | Measure |
| 5xx/timeouts | Measure | Measure | Measure |
| Stale age | N/A/measure | N/A/measure | Measure |
| Redis memory | Measure | Measure | Measure |

**Never pre-fill “PASS” while writing course notes.** This table is a template for capturing real lab measurements.

## 21. Lab B: Redesigning a Tablestore Partition Key

### 21.1. Scenario

An application ingests 10,000 events/s, mostly timestamped at the current time. Initial schema:

~~~text
partitionKey = eventTime (monotonically increasing)
sortKey = studentId
~~~

Goal: compare monotonic keys against hash-bucketed keys across write CUs, throttling error rates, and read query overhead.

### 21.2. Two-Table Design Worksheet

~~~yaml
# Design worksheet—NOT a Tablestore API/SDK payload.
tableA:
  name: learner_events_monotonic
  primaryKey:
    - eventTime
    - studentId

tableB:
  name: learner_events_bucketed
  primaryKey:
    - bucket
    - eventTime
    - eventId
  bucketRule: "hash(eventId) mod 16"
  totalBuckets: 16
  reads: "query 16 buckets and merge, or use Search Index"
~~~

**Hash by `eventId`**, not `hash(studentId)`, if a write burst can originate from a single student or tenant. Note that if the primary read pattern is “events for one student,” bucketing by event increases query overhead and may require a secondary index.

### 21.3. Deterministic Java Bucketing Helper

~~~java
package com.example.learning.storage;

// Simple hash utility for synthetic lab data; never use as a security primitive.
public final class EventBucket {
    private EventBucket() { }

    public static int bucketFor(String eventId, int buckets) {
        if (buckets <= 0) {
            throw new IllegalArgumentException("buckets must be positive");
        }
        return Math.floorMod(eventId.hashCode(), buckets);
    }
}
~~~

Migration caveats:

- Java `String.hashCode()` is deterministic across Java runtimes for the same string, yet another service language hashing differently will mismatch buckets.
- Increasing N from 16 to 32 **changes key mappings**; track key versions or routing metadata for older records.
- Bucketing does not deduplicate **duplicate events**; `eventId` still requires uniqueness checks.
- Verify hash spread against real datasets.
- 16-bucket read fan-out can raise read CUs and latency.

### 21.4. Test Procedure

1. Create a lab Tablestore instance and tables via official console/APIs.
2. Generate synthetic events with random `eventId` values and increasing timestamps.
3. On Table A, run controlled small-to-moderate writes and log throttling/skew.
4. On Table B, repeat with 16 buckets and identical payload volume.
5. Enforce rate limits and jittered exponential backoff for retryable errors.
6. Log `OTSCapacityUnitExhausted` and `OTSFlowControl` occurrences without trying to force past product quotas.
7. Execute time-range queries and compare how many partitions/buckets each table reads.
8. Measure write CUs, read CUs, p99 latency, and any reserved throughput spend.
9. Clean up lab data **only after approval** under retention/cost guidelines.

### 21.5. CU and Fan-Out Exercise

Assume:

~~~text
2.500 writes/s × 7 KiB/row
= 2 CU/write rounded in simplified model
≈ 5.000 write CU/s before index overhead

A time-window query over all 16 buckets:
  up to 16 partition/range requests and merge
  (do not equate exactly 16 requests to exactly 16 CU;
   CU depends on rows/bytes/operation)
~~~

Do not declare victory on reduced write throttling alone—verify query patterns and budget fit as well.

## 22. Lab C: Spring Boot Cache-Aside + TTL Jitter + Fallback

### 22.1. Objective

Using `CourseSummaryCacheService` from Section 10 against **lab** RDS and Tair, verify:

- Cache hit and miss behavior.
- Negative caching for nonexistent courses.
- TTL jitter spreading expiration timestamps.
- Cache outages failing safely without overloading RDS.
- No cross-tenant sharing of authorization-sensitive keys.
- Data updates synchronizing properly after summary edits.
- Bounded fallback p99 and 5xx rates under observation.

### 22.2. Step C1 — Create Test Schema and Data

~~~sql
-- Test database only; never execute on production.
CREATE TABLE course (
  id BIGINT PRIMARY KEY,
  title VARCHAR(255) NOT NULL,
  summary TEXT
);

INSERT INTO course(id,title,summary)
VALUES (123, 'Alibaba Cloud Foundations', 'Demo cloud lesson.');
~~~

### 22.3. Step C2 — Verify Hit/Miss Behavior

1. Start Spring Boot pointing to test RDS and the private Redis endpoint.
2. First `GET` for summary 123: cache miss → RDS query → Redis `SET`.
3. Second `GET`: cache hit → zero RDS queries.
4. `GET` for nonexistent ID: 15-second negative cache entry written.
5. Inspect key TTLs in lab Tair.
6. Check cache hit ratio and RDS query counts via metrics without logging raw learner data.
7. Confirm Redis key prefixes prevent collisions between staging and production.

### 22.4. Step C3 — TTL Avalanche Test

Seed 100–1,000 demo keys with fixed TTLs versus jittered TTLs:

~~~text
Variant A: TTL = 300 seconds for every key
Variant B: TTL = 300 + random(0..90) seconds
~~~

Track misses/second past expiration and RDS fallback QPS. At small lab scales, peak differences may be subtle; repeat tests and inspect peak shape rather than pushing production-scale traffic.

### 22.5. Step C4 — Stale Tolerance and Invalidation

Update `summary` in lab RDS, then query cache:

- If business permits several minutes of lag, document that bound and measure stale age.
- If immediate freshness is required, trigger post-commit invalidation/version events or bypass caching for strict paths.
- Guard failed Redis invalidations with outbox retries and bounded TTLs.
- If Caffeine L1 is enabled, invalidate or bound L1 TTL separately.

Never assume a `200` Redis `GET` means fresh data—the authoritative source may have changed already.

### 22.6. Step C5 — Lab Tair Timeout Fault Injection

During **controlled** fault testing:

1. Repoint the lab app to an unreachable Redis endpoint or use approved fault injection without harming live instances.
2. Inspect app logs and circuit-breaker state transitions.
3. Measure RDS fallback calls and confirm concurrency caps engage.
4. Restore the valid endpoint and verify smooth recovery.
5. Review failed requests, p99 latency, and staleness impacts.
6. Record retry counts and cache warm-up progression.

If RDS load jumps from 100 queries/s to 20,000 queries/s during a cache outage, your fallback lacks safe bounds.

### 22.7. Lab Verification Report

~~~yaml
# Verification worksheet template—NOT an Alibaba Cloud configuration.
experiment:
  environment: "learning-cache-lab"
  dataSource: "RDS test database"
  cache: "Tair lab"
  workload:
    normalReadQps: "<measured>"
    hotReadQps: "<measured>"
  validation:
    cacheHitBehavior: "<pass/fail>"
    negativeCacheBehavior: "<pass/fail>"
    ttlJitterImpact: "<measured>"
    invalidationConsistency: "<pass/fail>"
    outageFallbackBounded: "<pass/fail>"
  metrics:
    maxShardCpuPercent: "<measured>"
    maxShardBandwidth: "<measured>"
    appP99Ms: "<measured>"
    databaseFallbackQps: "<measured>"
  cost:
    testSpend: "<actual-billing>"
  cleanupApproved: false
~~~

Record `PASS` only after capturing actual measurements. Never submit an unfilled placeholder template as proof of production readiness.

## 23. Incident Runbook: Hotspots, Throttling, OOM, and Latency

### 23.1. Start From User Impact

When API latency spikes, **never rush to flush caches or scale clusters blindly**. Determine impact first:

1. Which endpoints show elevated 5xx, timeouts, or p95/p99?
2. Are all tenants affected, or only one course/school?
3. When did it start, and did it coincide with a deploy, batch job, or mass TTL expiry?
4. Is Tair/NoSQL saturated globally, or on a single node/partition?
5. Are affected datasets consistency-critical (no stale reads allowed)?
6. Are application retries multiplying backend traffic?
7. Do fallback RDS/OSS tiers have headroom for extra load?
8. Can non-essential traffic/batches be deferred, or bounded stale data served **if business SLO permits**?

### 23.2. Layered Diagnostic Flowchart

~~~mermaid
flowchart TD
    START["API p99/5xx spikes"] --> API{"Are app retries or traffic surging?"}
    API -->|"Yes"| LIMIT["Backpressure, bound retries, rate limit"]
    API -->|"No"| STORE{"Are per-node Cache/NoSQL metrics skewed?"}
    LIMIT --> STORE
    STORE -->|"No"| GENERAL["Network / TLS / connections / specs / DB bottleneck"]
    STORE -->|"Yes"| HOT{"Hot key, big key, or hot partition?"}
    HOT -->|"Hot GET"| READ["L1, single-flight, read replicas if allowed"]
    HOT -->|"Hot write"| WRITE["Repartition keys, aggregate, idempotency"]
    HOT -->|"Big key"| BIG["Split/offload, safe incremental cleanup"]
    HOT -->|"Partition range"| PART["Redesign partition/shard key, throttle ingest"]
    GENERAL --> VALIDATE["Validate p99, errors, correctness, cost"]
    READ --> VALIDATE
    WRITE --> VALIDATE
    BIG --> VALIDATE
    PART --> VALIDATE
~~~

### 23.3. Symptom-to-Cause Matrix

| Symptom | Likely Cause | Check and Mitigation |
| --- | --- | --- |
| Redis one shard 95% CPU, others 20% | Hot key or `O(N)` command | Tair Top Key, per-node CPU, `commandstats` |
| Memory alarm while instance average is 40% | Single data node near `maxmemory` | Data Node `MemoryUsage`, big keys, hash tags |
| Redis OOM / write rejections | `noeviction` policy or full shard | Instance family/policy, memory skew, split keys |
| High cache hit rate yet high API p99 | Hot GET on one shard / big payload / client network | Top Key QPS, response bytes, TCP/proxy queues |
| Simultaneous cache misses at 12:00 | Synchronized TTL expiry / Redis outage | Expired keys, hit ratio, RDS fallback |
| RDS CPU spike after Tair outage | Cache avalanche + retry storm | App fallback concurrency cap, circuit breaker |
| High Redis bandwidth with moderate CPU | Big payloads or network ceiling | Key sizes, output bytes, per-shard bandwidth |
| `KEYS *` causes timeouts | Blocking keyspace scan | Audit slow logs; remove `KEYS`, use safe tools |
| Tablestore `OTSCapacityUnitExhausted` | Single partition-key CU/s overload or low capacity | Key spread, CU metrics, backoff/buckets |
| Tablestore `OTSFlowControl` | Request rate throttle | Reduce concurrency/rate, check quotas |
| Tablestore avg CU low yet throttled | Sub-second microbursts | App high-res metrics, CloudMonitor interval nuance |
| Lindorm single hot region | Sequential row key, single-row/range writes | Row-key access pattern, region/node metrics |
| MongoDB shard skew | Monotonic or low-cardinality shard key | Chunk spread, hot query predicates |
| MongoDB jumbo chunk stuck migrating | Many docs share one shard key value | Refine/reshard plan, check version support |
| Read replica returns stale data | Async replication lag | Reassess consistency need, route to primary |
| Redis client errors after connection change | Proxy vs. direct driver mismatch | Check mode, endpoint, client config |
| Key replication corrupts data | Copies out of sync | Enforce version/invalidation consistency |
| Sharded counters under/over-count | Non-idempotent retries or partial read fan-out | Enforce `eventId`, uniqueness, query all buckets |
| Bill spikes after hotspot mitigation | Extra replicas, indexes, over-reserved CUs | Review per-service/tenant billing and resize |

### 23.4. Prioritizing Immediate Mitigation vs. Permanent Root Fixes

**In the first minutes**, apply only runbook-approved mitigations:

- Trim client/gateway retries and concurrency caps.
- Pause non-essential batch imports and cache prewarmers.
- Serve bounded stale payloads where SLO permits.
- Temporarily bump instance bandwidth/specs **if truly bottlenecked and budget-approved**.
- Enable Tair-supported QPS throttling if needed to protect node stability.
- Serve immutable hot keys from L1 or precomputed outputs.

**Once stable**, implement long-term root fixes:

- Redesign key distributions, row keys, or shard keys.
- Split big keys or offload blobs to OSS.
- Add request coalescing, negative caching, and TTL jitter.
- Move heavy scans onto batch/async paths.
- Tune retention, secondary indexes, and replica strategies.
- Re-benchmark under skewed loads, failover tests, and cost sign-off.

### 23.5. When Should You Scale Before Fixing Code?

If all data shards approach CPU, bandwidth, or memory limits simultaneously, scaling instances/shards is appropriate. If **only one shard** saturates from a single hot key, adding shards helps little—focus on L1 caching, read-only copies, or data-model fixes.

**Never delay necessary cluster scaling simply “because code should be fixed first”** while the entire cluster hits physical ceilings. Sequence actions by SLO risk and deployment lead time.

### 23.6. Post-Incident Review

Document the incident:

~~~yaml
# Incident report worksheet—NOT an Alibaba Cloud API.
incident:
  service: "learning-api"
  datastore: "Tair/Tablestore/Lindorm/MongoDB"
  startUtc: "<observed>"
  durationMinutes: "<measured>"
  userImpact: "<5xx/p99/tenants>"
  affectedKeyOrPartition: "<redacted-identifier>"
  rootCause: "<evidence>"
  mitigation: "<actions>"
  dataConsistencyChecked: false
  remainingRisk: "<description>"
  preventativeChange: "<owner-and-deadline>"
  costDelta: "<actual>"
~~~

Never record raw credentials, learner PII, or full access tokens inside incident reports.

## 24. Common Mistakes

**“Low cluster-wide memory means zero OOM risk.”** False. One shard can hit OOM while peer shards sit mostly empty.

**“A 16-shard Redis cluster lets one key use the throughput of all 16 shards.”** False. One Redis key maps to one slot/shard unless you actively split or replicate read data.

**“Adding shards automatically cures every hot key.”** False. The hot key remains pinned to a single slot.

**“Big keys and hot keys are the same thing.”** False. A key can be huge yet rarely accessed, or tiny yet hammered with QPS.

**“If Top Key Statistics shows nothing, no hotspot exists.”** False. Check version support, sampling, post-restart resets, and unqueried keys.

**“An empty slow log proves there is no hot key.”** False. Thousands of fast microsecond GETs can still saturate a node without tripping slow-log thresholds.

**“Running `KEYS *` is the cleanest way to audit production Redis.”** False. It blocks the server, spikes CPU, and risks exposing keys.

**“Leaving `MONITOR` running for hours is free.”** False. It adds heavy CPU/network drag and streams sensitive payload data.

**“One `MGET` across 100,000 keys always outperforms single `GET`s.”** No. Huge payloads, cross-slot limits, and blocking execution time can wreck p99.

**“Giving every Spring Boot pod a local cache keeps data automatically synchronized.”** No. You need explicit invalidation, TTL/versioning, and consistency rules.

**“L1 local caches fit strict authorization, tuition, and exam-score data.”** Not by default. Stale L1 state can trigger severe business defects.

**“Redis `SETNX` locks do not need timeouts or owner tokens.”** False. Crashed loaders deadlock keys, and blind `DEL` removes another worker's lock.

**“Replicating hot read keys fixes hot writes too.”** No. Updating multiple copies introduces consistency drift; write hotspots usually require data-model redesign.

**“Bucketed counters return atomic global totals automatically.”** No if reads simply sum independent keys; strict totals require another consistency mechanism.

**“TTL jitter is always harmless.”** False if jitter pushes staleness past business limits.

**“Negative caching carries zero risk.”** False. Long 404 TTLs hide newly created items, and un-scoped keys leak tenant existence.

**“During a Redis outage, sending every request straight to RDS is ideal.”** False if RDS cannot survive the miss storm; enforce rate limits and circuit breakers.

**“Tablestore 50,000 reserved write CU/s lets one partition key absorb 50,000 CU/s.”** False. Per-partition throughput still hits single-partition bottlenecks.

**“1 Tablestore CU equals 1 SAE billing CU.”** False; the two units measure completely different resources.

**“Timestamps always make ideal partition keys for time-series data.”** False under range partitioning with monotonic inserts; they create tail hotspots.

**“Expanding from 16 to 32 buckets leaves legacy keys unaffected.”** False; hash modulo mappings shift, requiring key versioning or migration.

**“Lindorm splits regions automatically, so global auto-increment prefixes work fine.”** False. Tail writes keep hitting the final region.

**“Adding Lindorm nodes fixes a single-row hotspot.”** Not directly; one row stays served by one node.

**“MongoDB's balancer evenly balances request load automatically.”** No. The balancer balances chunk distribution/size, and hot single shard-key values cannot split.

**“Hashed shard keys are always superior to range keys.”** False. Hashing spreads writes well yet forces range queries into scatter-gather.

**“Adding a Redis replica expands unique key capacity.”** False. Replicas duplicate data; expanding keyspace requires adding shards.

**“Redis eviction only deletes keys when TTL expires.”** False. Memory pressure triggers policy-driven eviction before TTL expiry.

**“A uniform load test proves production peak readiness.”** False. Always test skew, bursts, TTL avalanches, and failovers.

**“Higher capacity and lower p99 mean success even if data duplicates occur.”** False. Correctness and tenant isolation are non-negotiable gates.

## 25. Production Checklists and Review Questions

### 25.1. Capacity Planning Checklist

- [ ] Documented peak API workload profile, Redis OPS, Tablestore CUs, storage/retention, and growth forecast.
- [ ] Measured p50/p95/p99 payload sizes, big keys, active key count, and TTL distribution.
- [ ] Sized **per-shard memory, CPU, QPS, bandwidth, and connections**, not just instance averages.
- [ ] Included headroom buffers for failovers, resharding, cache warm-up, and bursts.
- [ ] Verified Tair client compatibility with proxy vs. direct connection modes.
- [ ] Avoided placing overly broad hash tags on unrelated keys.
- [ ] Verified Top Key / Offline Key Analysis support for the deployed version and sampling limits.
- [ ] Prohibited `KEYS *` and prolonged `MONITOR` in production.
- [ ] Modeled RDS fallback load during Tair outages.
- [ ] Selected NoSQL partition/shard keys based on verified read/write query patterns.
- [ ] Verified Tablestore partition keys have high cardinality rather than raw increasing timestamps.
- [ ] Bucketed large Tablestore key values with awareness of the ~10 GB/key-value guideline.
- [ ] Sized read/write CU/s with headroom and accounted for reserved vs. on-demand billing.
- [ ] Designed Lindorm row keys without single-row or tail hotspots, benchmarking pre-splits.
- [ ] Verified MongoDB shard keys avoid monotonic/hot values and monitored balancer/chunk skew.
- [ ] Scheduled shard/node scaling inside change windows with rollback/reconnect and cost approval.
- [ ] Kept strictly consistent state off unvalidated L1 caches or stale read replicas.

### 25.2. Hotspot Control and Security Checklist

- [ ] Applied L1/L2 caching only where explicit freshness tolerances exist.
- [ ] Added TTL jitter within business staleness bounds to prevent synchronized expirations.
- [ ] Scoped negative caching / Bloom filters with short TTLs and strict tenant access checks.
- [ ] Implemented coalescing / distributed locks using owner tokens, leases, and bounded fallbacks.
- [ ] Configured rate limits, backpressure, and circuit breakers against cache-miss storms.
- [ ] Handled write hotspots with proper atomicity and idempotency rather than ad-hoc multi-copy writes.
- [ ] Included tenant/version namespaces in cache keys and kept PII out of key names.
- [ ] Verified independent backup, retention, and DR plans for RDS, Tablestore, Lindorm, and MongoDB.
- [ ] Enforced least privilege across RAM, Redis ACLs/DB users, VPCs, security groups, TLS, and secrets.
- [ ] Built dashboards covering max per-node load, hot-key QPS, throttling, app p99/5xx, and freshness.
- [ ] Executed uniform, skewed, burst, and cache-outage tests in authorized labs.
- [ ] Enabled billing alarms covering shards, replicas, reserved CUs, indexes, and observability.
- [ ] Maintained a hotspot incident runbook with named owners, rollback paths, user-impact triage, and postmortem templates.

### 25.3. Self-Assessment Questions

1. Why can a Redis instance at 40% average CPU still time out?
2. How do big keys and hot keys differ in metrics and failure modes?
3. Why does a 16-shard Redis cluster not spread a single hot key across 16 shards automatically?
4. When is a Redis hash tag helpful, and when does it cause skew?
5. Why might Top Key Statistics omit an infrequently accessed key?
6. Why can slow logs miss a hot key hammered by ultra-fast `GET`s?
7. What formula estimates Redis command traffic from HTTP RPS and per-request operations?
8. Beyond raw value bytes, what memory overheads must be budgeted in Redis sizing?
9. Why does replica memory not increase unique-data capacity?
10. L1 Caffeine cuts hot Redis QPS—what consistency risk does it introduce?
11. How does intra-JVM single-flight differ from a distributed lock?
12. Why do Redis locks require both an owner token and a TTL?
13. Define cache penetration, cache stampede, and cache avalanche.
14. Which failure mode does TTL jitter address, and what side effect must be checked?
15. How can negative caching introduce business or security defects?
16. What read trade-offs arise when spreading hot counters across sharded buckets?
17. Which column serves as Tablestore's partition key, and how does Tablestore partition it?
18. Why does a monotonically increasing timestamp create a tail hotspot in Tablestore?
19. How do Tablestore read/write CUs differ from CPU cores?
20. Why can a table with remaining reserved CUs still throw `OTSCapacityUnitExhausted`?
21. Why do hash buckets increase work for time-range queries?
22. Does Lindorm automatic region splitting resolve extreme writes to a single row key?
23. Why should large Lindorm tables be pre-split before heavy initial ingestion?
24. What do MongoDB range vs. hashed shard keys trade off?
25. How do unsplittable jumbo chunks relate to shard key selection?
26. How does shard scaling differ between cloud-native and classic Tair clusters?
27. During a Redis outage, how do you prevent RDS fallback overload?
28. When is serving stale summaries acceptable, and when must it be strictly avoided?
29. Why do uniform load tests fail to validate peak readiness?
30. Which metrics prove a hotspot is resolved without breaking correctness?

**Hints:** (1) One shard is saturated. (2) Bytes/members vs. QPS/traffic. (3) Key hashes to a single slot/shard. (4) Co-locating multi-key ops vs. broad tags funneling load. (5) Tool tracks actively accessed keys within version support limits. (6) Fast commands stay under slowlog duration thresholds. (7) HTTP RPS × ops/request adjusted for misses/retries. (8) Keys, metadata, allocator fragmentation, buffers, headroom. (9) Replicas store duplicate copies. (10) Stale data / cross-instance invalidation lag. (11) Single JVM process vs. cross-process coordination. (12) Prevent deadlocks and accidental deletion of another holder's lock. (13) Misses on nonexistent keys / concurrent hot-key misses / mass simultaneous expirations. (14) Synchronized expiry storms; total TTL may exceed stale SLA. (15) Cached 404 hides newly created data or leaks tenant existence. (16) Read fan-out across buckets and no single-key atomic total read. (17) First primary key column, partitioned by key range. (18) New writes land at the upper edge of the key range. (19) Throughput metering unit vs. compute cores. (20) Single-partition capacity cap or microburst spike. (21) Requires scanning and merging across all buckets. (22) Not for a single row. (23) Avoids initial single-region bottleneck. (24) Range scan locality vs. write uniformity. (25) Excessive documents share one shard key value and cannot split. (26) Online in-place rebalance vs. background migration/switchover; verify edition. (27) Bound retries, circuit breakers, rate limits, and bounded stale responses where permitted. (28) Acceptable for non-critical metadata; forbidden for grades, quotas, or payments. (29) Uniform tests lack key skew and temporal bursts. (30) Per-shard CPU/QPS/bandwidth, p99, error rates, freshness, correctness, and cost.

## 26. Official Reference Documentation

**Verify exact product versions, instance families, regions, and documentation updates prior to deployment.** Official technical references (many updated in **2026**):

### 26.1. Tair / Redis OSS-Compatible

- [Tair: Large keys and hot keys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys) — diagnosing and mitigating hot keys and big keys, including key replication and consistency caveats.
- [Tair: Top key statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature) — QPS, big-key member counts, version support, and real-time analytics; updated August 25, 2026.
- [DAS: Real-time key analysis](https://www.alibabacloud.com/help/en/das/user-guide/key-analysis) — hot-key thresholds and version details; updated 2026.
- [Tair: High CPU utilization](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-cpu-utilization-on-an-apsaradb-for-redis-instance) — `O(N)` commands, mass TTL expirations, hot keys, and data-node CPU; updated August 5, 2026.
- [Tair: High memory usage](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance) — OOM/evictions, memory skew, and capacity diagnostics; updated August 26, 2026.
- [Tair: Why instance memory alarms differ](https://www.alibabacloud.com/help/en/redis/support/why-the-redis-memory-alert-is-inconsistent-with-the-monitored-memory-usage) — per-data-node vs. instance average usage.
- [Tair: View monitoring data](https://www.alibabacloud.com/help/en/redis/user-guide/view-monitoring-data) — CPU, memory, QPS, and latency metrics; updated July 21, 2026.
- [Tair: Troubleshoot high traffic](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-traffic-usage-on-an-apsaradb-for-redis-instance) — hot keys, big keys, bandwidth bottlenecks, and QPS throttling.
- [Tair: Change shard count](https://www.alibabacloud.com/help/en/redis/user-guide/adjust-the-number-of-cluster-shards) — scaling impact on cloud-native vs. classic instances; updated July 21, 2026.
- [Tair: Proxy vs direct connection mode](https://www.alibabacloud.com/help/en/redis/support/why-am-i-unable-to-switch-between-the-proxy-mode-and-the-direct-connection-mode-when-i-use-cloud-disk-based-cluster-instances) — migrating to a new instance when switching connection modes.
- [Tair: Eviction policies](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default) — default `volatile-lru` / `noeviction` policies across instance families.

### 26.2. Tablestore

- [Tablestore: Table design best practices](https://www.alibabacloud.com/help/en/tablestore/use-cases/table-design) — partition keys, hash prefixes, tail hotspots, and the 10 GB/key guideline; updated June 22, 2026.
- [Tablestore: Considerations when creating a table](https://www.alibabacloud.com/help/en/tablestore/support/what-do-i-need-to-specify-when-i-create-a-table) — first primary key column, range splitting, and load skew; updated April 29, 2026.
- [Tablestore: Basic concepts and CUs](https://www.alibabacloud.com/help/en/tablestore/table-store-service/product-overview/basic-concepts) — row-size-based read/write CU calculation and throttling.
- [Tablestore: Reserved read/write throughput](https://www.alibabacloud.com/help/en/tablestore/product-overview/what-is-reserved-read-or-write-throughput) — reserved vs. on-demand CUs and billing; updated July 1, 2026.
- [Tablestore: Monitoring and alerts](https://www.alibabacloud.com/help/en/tablestore/monitor-and-alert) — CloudMonitor averages and microbursts; updated September 4, 2026.
- [Tablestore: Error codes](https://www.alibabacloud.com/help/en/tablestore/developer-reference/error-codes) — `OTSCapacityUnitExhausted`, `OTSFlowControl`, and retry rules.

### 26.3. Lindorm and MongoDB

- [Lindorm: Wide table design best practices](https://www.alibabacloud.com/help/en/lindorm/user-guide/wide-table-design-best-practices) — regions, splits, pre-splits, and row/range/tail hotspots; updated 2026.
- [Lindorm: Partition a search index](https://www.alibabacloud.com/help/en/lindorm/user-guide/partition-index) — hash partitioning and multi-level partitioning per version.
- [ApsaraDB for MongoDB: Configure sharding](https://www.alibabacloud.com/help/en/mongodb/use-cases/configure-sharding-to-maximize-the-performance-of-shards) — cardinality, frequency, monotonicity, hashed vs. range keys, and shard-key changes; updated August 4, 2026.
- [ApsaraDB for MongoDB: Shard add/remove progress](https://www.alibabacloud.com/help/en/mongodb/use-cases/confirm-the-progress-of-adding-or-removing-shard-nodes) — balancer behavior and unsplittable jumbo chunks; updated 2026.

### 26.4. Java / Spring Boot

- [Spring Data Redis reference](https://docs.spring.io/spring-data/redis/reference/redis.html) — `RedisTemplate`, connection factories, and serialization.
- [Spring Boot SQL databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — `DataSource`/`JdbcTemplate` and database configuration.
- [Caffeine cache documentation](https://github.com/ben-manes/caffeine/wiki) — local cache eviction, expiration, and loading semantics.

**Conclusion:** Capacity planning for **Caching and NoSQL Databases** on Alibaba Cloud must combine **storage footprint, QPS/CUs, bytes/s, p99 latency, connection limits, per-shard utilization, key distribution, HA, and cost**. Tair/Redis never splits one hot key across shards; Tablestore and Lindorm develop tail hotspots under monotonically increasing partition keys; and MongoDB depends on high-cardinality shard keys with good query locality. L1/L2 caching, TTL jitter, request coalescing, partition bucketing, and rate limiting deliver value only when validated against **data freshness, idempotency, tenant security, and business correctness**. Measuring per shard and partition, rehearsing cache outages, and anchoring durable state in the right datastore allow Spring Boot workloads on ECS, ACK, or SAE to scale reliably under controlled costs.
