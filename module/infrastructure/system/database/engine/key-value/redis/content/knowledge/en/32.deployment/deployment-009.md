# Resource Limits, Scaling Plans, and Load Testing for Redis

## 1. Deployment Problem: How Fast Is Fast Enough for Redis?

An e-commerce system uses Redis for product information caching, Hashes for sessions, Sorted Sets for rankings, Sets for access flags, and Streams for passing events between workers. Average load is 12,000 commands/second, rising to 35,000 commands/second during promotional hours. When the dataset was small, GET p99 was 2 ms; after a few months, p99 climbed to 25 ms, with occasional write errors whenever the system created an RDB snapshot.

This cannot be solved merely by adding CPUs or raising `maxmemory`. Redis has interacting limits: memory for the dataset, buffers, and copy-on-write; commands processed by CPU; network bandwidth; persistence files; client connections; and key distribution. You must determine **which resource is saturating**, **what future load must be supported**, and **a scaling plan verified by testing**.

Lesson objectives:

1. Identify RAM, CPU, disk, network, file descriptor, connection, and command-profile limits in Redis.
2. Estimate capacity by key count, real sizes of String/Hash/Set/Sorted Set/Streams, TTLs, growth, and non-dataset memory.
3. Choose among key optimization, scaling up machine resources, read replicas, and Redis Cluster; understand each choice's consistency and operational costs.
4. Design load tests reflecting command distributions, data sizes, concurrency, pipelining, persistence, failover, and Java applications.
5. Interpret throughput, p95/p99 latency, errors/evictions, and replica lag to set operational thresholds and scaling triggers.

The scope covers open-source Redis in standalone, Sentinel, or Cluster mode; with managed services, quotas, persistence settings, and scaling APIs must be checked against the provider. Numbers in this lesson are **illustrative assumptions**, not official benchmarks or universal defaults.

## 2. Resource Bottleneck Model

```mermaid
flowchart LR
    A[Java app, API, workers] -->|GET/SET/HGET/XADD...| B[Client connections]
    B --> C[Network + TLS + buffers]
    C --> D[Redis command processing]
    D --> E[In-RAM dataset]
    D --> F[AOF and RDB]
    D --> G[Replication]
    G --> H[Replica]
    E --> I[Eviction, TTL, fragmentation]
    F --> J[Disk I/O + fork/COW]
    D --> K[Latency and throughput]
    C --> K
    I --> K
    J --> K
```

| Resource | Limit symptoms | Metrics to measure | Typical responses |
| --- | --- | --- | --- |
| RAM | Rising evictions, OOM write errors, process `OOMKilled` | `used_memory`, `used_memory_rss`, `used_memory_peak`, `mem_not_counted_for_evict`, RSS/container limit | Reduce data volume, tune TTL/policy, add RAM, or shard |
| CPU | Throughput plateaus as clients increase, high p99 on heavy commands | **Per-process/core** CPU, `INFO commandstats`, `SLOWLOG`, latency | Optimize commands and key designs; split load across primaries |
| Network | Bandwidth saturated, latency grows with large responses or replication | Bytes/s in/out, network drops/retransmits, client-side p99 | Shrink payloads, consider compression carefully, co-locate clients, add bandwidth |
| Disk/persistence | Slow `fsync`, AOF rewrite/RDB fails, disk full | `INFO persistence`, disk throughput, latency, free space, fork/COW | Change persistence design, add disk and headroom, schedule rewrites |
| Connections/FD | Rejecting new clients, timeouts, growing output buffers | `connected_clients`, `rejected_connections`, `blocked_clients`, FD limit | Reuse/pool connections, set `maxclients` within FD limits, fix slow consumers |
| Key distribution | One node/shard overloaded while peers sit idle; hot key bottleneck | Per-node CPU, slot/key traffic, sampled top keys, app metrics | Change partitioning, distribute hot keys, use controlled local caching |
| Systems outside Redis | App is slow while Redis executes quickly | Client end-to-end latency, JVM GC, DNS, pool wait, network RTT | Optimize client/network path before adding Redis nodes |

A Redis instance executes commands primarily on its main processing thread; modern versions can use I/O or background threads, yet **adding CPU cores to one instance does not automatically parallelize a single command or hot key across cores**. O(N) commands, slow Lua scripts, huge responses, or operations on abnormally large keys still block other clients.

## 3. Collecting a Baseline Before Designing Limits

In a test environment or authorized observable system, gather metrics across normal days, peak hours, and windows with `BGSAVE`, AOF rewrite, and replica resync. Read-only commands:

```bash
# Replace host/port/ACL and authentication channel to match your environment.
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO memory
redis-cli -h 127.0.0.1 -p 6379 MEMORY STATS
redis-cli -h 127.0.0.1 -p 6379 INFO stats
redis-cli -h 127.0.0.1 -p 6379 INFO commandstats
redis-cli -h 127.0.0.1 -p 6379 INFO clients
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 INFO keyspace
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory-policy
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxclients
```

With Redis Cluster, collect **across every primary and replica**, alongside `CLUSTER INFO` and `CLUSTER NODES` (or provider-permitted topology APIs). `INFO` from one node does not represent the entire cluster. Sample counters periodically and compute rates by dividing deltas over elapsed seconds; for example:

\[
QPS_{\text{actual}} \approx
\frac{\Delta\text{total\_commands\_processed}}{\Delta t}
\]

Similarly, `total_net_input_bytes` and `total_net_output_bytes` estimate network traffic. `instantaneous_ops_per_sec` helps quick inspection yet is an instantaneous gauge, not a substitute for load percentiles or time-series metrics. **Some metrics exist only in specific versions or configs**; if absent, note that rather than filling in zero.

Also build an application table: requests/second per API, Redis commands/request, GET/HGET/ZRANGE/XADD/SET mix, key/value sizes, cache hit ratio, TTLs, connection counts, pool wait times, end-to-end p50/p95/p99, timeouts, and retries. **Retries** can multiply real Redis load: 20,000 requests/second averaging 1.5 Redis commands/request equals 30,000 ops/second, before counting retries or Stream consumers.

## 4. Memory Planning: `maxmemory` Is Not the RSS Limit

### 4.1. Multiple Layers of RAM Consumption

Frequently confused concepts:

- `used_memory`: memory Redis allocated via its allocator for data structures and internals; not equal to total physical RAM held by the process.
- `used_memory_dataset`: estimated dataset memory, useful for tracking real data growth apart from fixed overhead.
- `used_memory_rss`: resident set size reported by the OS; can exceed `used_memory` due to fragmentation, allocator behavior, and related regions.
- `mem_not_counted_for_evict`: memory excluded from Redis's eviction threshold check, notably persistence/replication buffers; it **still consumes real RAM**.
- `maxmemory`: threshold triggering Redis's configured over-memory policy; **not a hard cgroup/RSS cap**, and does not cover extra memory allocated during fork or network buffering.
- **Copy-on-write (COW):** when `BGSAVE` or rewrite spawns a child process, memory pages start shared; as the main process mutates data, modified pages are copied, raising peak RAM. Growth depends on write patterns and fork/rewrite duration.
- Client, replication, AOF, networking, allocator, module, OS, and application-host JVM buffers are separate budgets to account for.

`mem_fragmentation_ratio` is a reference hint, insufficient on its own to diagnose leaks when the dataset is tiny. Inspect `allocator_frag_ratio`, `allocator_rss_ratio`, `rss_overhead_ratio` (if provided by your version), and OS/container memory stats.

### 4.2. Choose Eviction Policy Based on Data Semantics

| Policy | Behavior at limit | Suitable when |
| --- | --- | --- |
| `noeviction` | Commands needing memory allocation fail while many reads keep serving | Data must not be dropped automatically via eviction; app handles errors and has capacity plans |
| `allkeys-lru`, `allkeys-lfu` | May evict any key via approximate recency/frequency heuristics | Cache is reconstructible and tolerates cache misses |
| `allkeys-random` | Evicts random keys | Specialized workloads gaining little from LRU/LFU |
| `volatile-lru`, `volatile-lfu`, `volatile-ttl`, `volatile-random` | Selects only among keys with expiry | Want to protect non-TTL keys while accepting write errors if no evictable keys remain |

Sample config **strictly for a reconstructible cache instance**, with container RAM significantly larger than the Redis budget:

```conf
# redis.conf — illustrative values, must be verified via load testing
maxmemory 3gb
maxmemory-policy allkeys-lfu
maxclients 5000
appendonly yes
appendfsync everysec
```

Sample Kubernetes container limits (excerpt of `resources` for one container, not a full manifest):

```yaml
resources:
  requests:
    cpu: "2"
    memory: "6Gi"
  limits:
    cpu: "4"
    memory: "8Gi"
```

`3gb` in `redis.conf`, live RSS, and the `8Gi` container limit are distinct quantities. Measure peak COW, allocator overhead, replication buffers, and AOF/RDB cost before deploying. CPU limits can cause throttling, and `maxclients 5000` remains bounded by the process/OS file descriptor limit.

**Never use cache eviction policies for non-reconstructible business data.** If a Stream holds unique events or a Sorted Set stores unbacked scores, `allkeys-lru` can drop valid state. Separating workloads with different loss tolerances onto appropriate instances/clusters enforces cleaner policies.

TTLs curb unbounded growth, yet millions of keys expiring in the same second can spike CPU or trigger an application cache stampede. For caches, consider adding reasonable jitter to TTLs, bounding collection sizes, and throttling refreshes without violating mandatory business expiration rules.

### 4.3. RAM Sizing Calculation Example

Suppose a system projects:

- 4,000,000 active keys; **measured on representative data**, averaging 420 bytes/key via `MEMORY USAGE` sampling for keys and values combined.
- 25% key count growth over the planning horizon.
- 35% extra overhead budget for global structures, sampling error, and growth cost (an **assumption to re-measure**, not a fixed Redis constant).
- Reserves of 0.4 GB for buffers, 1.2 GB for COW under heavy writes, and 0.7 GB for fragmentation/misc.

\[
\begin{aligned}
M_{\text{sample}} &= 4{,}000{,}000 \times 420\ \mathrm{B}
=1.68\ \mathrm{GB}\\
M_{\text{growth}}&=1.68\times1.25=2.10\ \mathrm{GB}\\
M_{\text{projected with overhead}}&=2.10\times1.35=2.835\ \mathrm{GB}\\
M_{\text{total before headroom}}&=2.835+0.4+1.2+0.7=5.135\ \mathrm{GB}
\end{aligned}
\]

Targeting no more than 75% of RAM limit under projected peak conditions:

\[
M_{\text{limit}}\ \ge\frac{5.135}{0.75}\approx6.85\ \mathrm{GB}.
\]

An ~8 GiB RAM limit is a reasonable **starting point for testing**, while `maxmemory` must sit well below RSS/container limits to leave room for buffers, COW, and uncounted overhead. Never plug 6.85 GB straight in as `maxmemory`. Measure RSS during `BGSAVE`, replica duplication, and allocator behavior in actual tests.

In Kubernetes, set `resources.requests.memory` and `resources.limits.memory` from measured data and watch for `OOMKilled` events. Kernel OOM kills can happen **before** eviction protects auxiliary memory allocations.

## 5. Cutting Per-Key Cost Before Adding Hardware

### Measure Real Data Properly

Run `MEMORY USAGE` on sample keys across size tiers and formats:

```bash
redis-cli -p 6379 MEMORY USAGE product:123
redis-cli -p 6379 MEMORY USAGE session:123 SAMPLES 5
redis-cli -p 6379 TYPE session:123
redis-cli -p 6379 TTL session:123
redis-cli -p 6379 INFO keyspace
```

`MEMORY USAGE` on nested structures uses sampling and may miss outliers; sample across real distributions: small/large keys, short/long TTLs, Hashes with varying field counts, large Sets/ZSets, long Streams. Never scan everything with `KEYS *` in production to measure sizes. Use sampling or rate-limited `SCAN` when surveying; even `SCAN` consumes CPU if run too frequently.

### Design Appropriate Structures

| Workload | Structure and controls | Risks if neglected |
| --- | --- | --- |
| Small object cache | String or Hash, bounded TTL, sensible `MGET`/pipelining | Too many keys add overhead; oversized values inflate network |
| User sessions | Hash, explicit expiry and renewal policy | Sessions retained forever, exhausting projected RAM |
| Membership/flag lists | Set or Bitmap if data model fits | Unbounded Sets, `SMEMBERS` returning millions of items |
| Rankings | Sorted Set, query only needed windows; trim proactively where allowed | Overly broad `ZRANGE`, expensive writes and payloads |
| Streams | `XADD ... MAXLEN ~` or retention limits mindful of consumers and reliability | Unbounded Streams/pending entries, or trimming unconsumed events |
| Large-value keys | Split by business domain; `UNLINK` for async deletion where suitable | `DEL` on giant keys or O(N) ops stalling latency |

Compact encodings like listpack depend on element sizes and Redis configuration; small Hashes and million-field Hashes carry vastly different overheads. Test with real data rather than picking types by name alone. For heavily read hot keys, one instance can bottleneck even with low total RAM. Consider client-side caching, tiered caching, or read distribution via replicas with matching consistency policies.

## 6. CPU Limits, Latency, and Command Cost

**Commands/second (ops/s) does not equal transactions/second.** One API endpoint might issue 8 Redis commands, one `EVAL` might execute dozens of ops, and one `HGETALL` can return thousands of times more bytes than a `GET`.

Categories needing caution:

- Full scans of large collections (`KEYS`, `HGETALL`, `SMEMBERS`, wide `LRANGE`, wide `ZRANGE`) block the main thread and consume bandwidth. Use bounded queries, pagination, or secondary indexing.
- Lua scripts and Redis Functions execute atomically inside Redis, yet long scripts block all other commands; never iterate the entire keyspace inside hot-path scripts.
- Pipelining reduces client–server RTTs and boosts throughput; overly deep pipelines bloat buffers, queuing latency, and burst risk. Compare at least `P=1` against the app's actual pipeline depth.
- Heavy write rates increase dirty pages during fork, amplifying COW and persistence I/O and raising p99 even before CPU saturates.
- Container CPU quotas/throttling can cause latency spikes even when host average CPU looks idle. Measure actual CPU throttling and process limits, not just advertised core counts.

Diagnostics:

```bash
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 SLOWLOG GET 20
redis-cli -p 6379 LATENCY DOCTOR
redis-cli -p 6379 INFO cpu
```

`SLOWLOG` measures **server-side command execution time**, excluding network transfer and external queuing; `LATENCY DOCTOR` helps when the latency monitor is enabled and populated. When app p99 spikes while slowlog stays empty, inspect networking, client pools, retries, JVM GC, and buffers instead of assuming nothing is wrong.

## 7. Connections, Networking, Persistence, and Replication

### 7.1. Connections and File Descriptors

`maxclients` caps client connections yet is practically bounded by `ulimit -n`, OS limits, and file descriptors Redis reserves internally. Opening/closing connections per HTTP request adds auth/TLS overhead and short-lived sockets; Java apps should **reuse clients/connections appropriately per library**, bound timeouts, and cap queues.

Slow-reading clients swell output buffers; Pub/Sub subscribers, large-response readers, and replicas each have distinct buffer behaviors. Monitor `connected_clients`, `blocked_clients`, `rejected_connections`, and large output buffers using proper tools; never raise `maxclients` blindly without sufficient RAM and FDs. With blocking Stream commands like `XREADGROUP ... BLOCK`, distinguish valid blocking listeners from unintended stalls.

### 7.2. Network Is Part of Capacity

A system issuing 30,000 commands/second, 85% GETs returning 512-byte payloads, generates **at least**:

\[
30{,}000\times 0.85\times512\approx13.1\ \mathrm{MB/s}
\]

before RESP framing, key names, TCP/TLS headers, other commands, and replica traffic. When applications sit in a different region, RTT can dominate p99 even when Redis executes commands in microseconds. Measure packet loss, internal bandwidth, RTT, retransmit rates, TLS overhead, replication traffic, and backup traffic together.

### 7.3. Disk and Persistence Workflows

RDB and AOF may share RAM yet produce very different I/O and COW profiles. `appendfsync always` maximizes disk sync frequency; `everysec` is a typical latency/durability compromise; `no` leaves flushing to the OS. Choose by acceptable data loss, not benchmark throughput scores alone.

During `BGSAVE`, AOF rewrites, or full replication syncs, disk needs space for both temporary files and live datasets; sizing only for final file size will fail. Growing memory also increases fork times, full-resync transfer duration, backup upload time, and restore duration. Tests must measure **peak disk usage**, `latest_fork_usec`, `rdb_*`/`aof_*` statuses, and write latency during persistence.

### 7.4. Replication Does Not Increase Primary Write Capacity

Replicas can offload some reads if apps accept stale data, yet the primary still receives and streams every mutation to replicas. Each replica consumes RAM, network, and CPU; initial syncs add heavy overhead. Adding replicas never scales **write** throughput for the same key. Monitor replica lag, full resyncs, and failover, and account for stale read-after-write behavior in applications.

## 8. Scaling Decisions: Fix Workload, Scale Up, or Shard?

| Scaling approach | Solves well | Conditions and limitations |
| --- | --- | --- |
| Shrink data/TTLs, compact keys, split large collections, fix commands | RAM, CPU, huge responses, hot keys | Requires domain understanding while preserving semantics |
| Add RAM and node resources (*scale up*) | Large datasets, memory pressure, disk/IOPS | Adding RAM does not fix a saturated command thread |
| Add read replicas | Heavy reads; read offloading | Accepts replication lag, adds RAM, replication traffic, failover concerns |
| Add Redis primaries/shards (*scale out*) | Total dataset size, write throughput distributed across keys | Needs Redis Cluster or app sharding; multi-key limits, hash-slot balance, ops overhead |
| App-level / near caching, split hot keys | Extreme read hotspots | Requires invalidation, TTLs, stale-data tolerance |
| Split workloads into separate Redis deployments | Cache, sessions, Streams with differing SLOs/policies | Adds management, monitoring, backup, and deployment cost |

### How Does Redis Cluster Behave When Adding Nodes?

Cluster distributes keys across **16,384 hash slots**; each primary owns a subset. Adding a primary adds CPU and RAM **only after** slots and data are rebalanced. During resharding, data migration consumes CPU and network and can raise latency; measure under realistic traffic.

```mermaid
flowchart LR
    A[Before: Primary A 50% slots] --> C[Migrate subset of slots]
    B[Before: Primary B 50% slots] --> C
    C --> D[After: A 33% slots]
    C --> E[After: B 33% slots]
    C --> F[After: C 34% slots]
```

Percentages are illustrative; effective resource balance depends on **key counts, sizes, and hotness**, not slot counts alone. One slot containing a hot key can stay overloaded even after migrating many other slots.

In Redis Cluster, multi-key commands/transactions/Lua scripts touching multiple keys usually require keys in the same slot. Hash tags group co-operated keys into one slot, e.g., `cart:{u42}:items` and `cart:{u42}:total`. However, putting **one** hash tag across the whole system (such as `{global}`) funnels everything onto one primary, defeating sharding. Scope tags to the smallest consistency boundary needed, like user or order, and check distribution skew.

With HA, each primary usually has a replica; growing from three primaries to six primaries (one replica each) can require **12 Redis processes**. The logical dataset splits across six primaries, while total RAM for replicas and replication grows with the topology. Capacity plans must budget **per role** and cluster-wide.

### Plan for Rolling Out Changes Safely

1. Lock in metrics and scaling triggers: projected load, SLO thresholds, and nearing resource limits.
2. Choose workload optimization, vertical scaling, or adding shards/replicas matching the verified bottleneck.
3. Build an equivalent staging environment, restore a representative dataset, and warm it up before load testing; never compare an empty test box against production holding months of data.
4. For Cluster, confirm Redis client libraries (including Java Lettuce/Jedis) handle redirects/topology and test multi-key, `MOVED`, `ASK`, failover, and resharding.
5. Test during resharding and failover; watch lag, p99, errors, slot migration rate, disk, and COW memory.
6. Open traffic only once data and routing stabilize; roll out gradually with observation checkpoints and a drilled rollback plan.

## 9. Capacity Forecasting: From Business Traffic to Measurable Targets

Suppose the past three months peaked at 30,000 Redis commands/second: 85% reads, 15% writes. Next month's peak is projected to grow 50%:

\[
Q_{\text{peak}}=30{,}000\times1.5=45{,}000\ \text{ops/s}.
\]

Operations decides projected load must stay below 70% of **sustained throughput verified at SLO** (headroom for variance). Required proven capacity:

\[
Q_{\text{required}}\ge\frac{45{,}000}{0.7}
\approx64{,}300\ \text{ops/s}.
\]

This is a testing requirement, **not** a claim that an arbitrary single node handles 64,300 ops/second. Translating API requests into Redis ops must include all commands, pipelines, retries, background workers, and maintenance. If data grows 25%/quarter, forecast RAM and full sync/restore times quarterly alongside QPS.

Example acceptance threshold table (all values illustrative; set per product SLOs):

| Item | Sample target |
| --- | --- |
| Projected peak load | 45,000 ops/s; 85% read, 15% write |
| Capacity to prove | At least 64,300 ops/s at matching workload mix |
| App-observed latency | GET p99 ≤ 10 ms; write p99 ≤ 20 ms |
| Errors | No recurring timeouts; error rate < 0.1% outside intentional fault tests |
| Memory | Zero `OOMKilled`; container headroom ≥ 20% under defined test scenario |
| Cache | Evictions within policy limits; 0 unexpected evictions for non-droppable data |
| Persistence | `BGSAVE`/AOF rewrite completes without errors during peak load |
| HA | Across primary failover, service recovers within SLO and within acceptable data loss |

Calculate headroom **per primary**. Dividing 64,300 ops/s across three primaries averages ~21,433 ops/s/node, yet in practice one primary might handle 40% of traffic. With a 1.2 skew factor over the mean, the hottest primary must sustain over `21,433 × 1.2 ≈ 25,720 ops/s` at the same SLO. Better yet, measure real distribution by slot, key, and endpoint rather than relying solely on uniform averages.

## 10. Designing Realistic Load Tests

### 10.1. Distinguishing Test Types

| Test type | How to run | Question answered |
| --- | --- | --- |
| **Baseline** | Normal traffic, current config, warmed dataset | How stable is the system today? |
| **Load/step** | Ramp in steps 30% → 50% → 70% → 100% → 120% target load | Where do p99/errors breach SLO? |
| **Stress** | Push up to the bottleneck in a controlled manner | What breaks first, and how does the system degrade? |
| **Spike** | Sudden burst followed by return to baseline | How do queues/retries, cache stampede, and client pools react? |
| **Soak/endurance** | Hold near-peak load for hours | Are there memory leaks, fragmentation growth, AOF/disk bloat, or accumulating lag? |
| **Persistence under load** | Trigger `BGSAVE`, rewrite, full sync while writing | How do fork/COW, fsync, and tail latency shift? |
| **Failover/reshard** | Controlled primary cut or slot migration in lab | Do clients self-recover, and what are error rates and outage duration? |

Record context for every test: Redis version, OS/kernel, config, CPU/RAM, cgroup limits, disk, network, primary/replica topology, TLS, ACL, persistence, policy, benchmark tool, command mix, data sizes, key cardinality, TTLs, seed, and run date. Comparing two tests is meaningful only when relevant conditions match.

### 10.2. Test Datasets Must Be Large Enough and Properly Shaped

Use sanitized production-like samples: key count; value sizes from bytes to KB; cache hit/miss ratios; TTLs; Hash field counts; Sorted Set member/score counts; Stream lengths; consumer groups/pending counts; hot keys dominating traffic; and time-varying read/write mixes.

Never hammer a single existing key. Repeated `SET` on one key creates zero memory growth, while `GET` on nonexistent keys measures **misses** rather than **hits**. If caching expects a 90% hit rate, preload data and script the generator for a 90/10 split.

For Java, test from the service or a harness using the exact Lettuce/Jedis client, timeouts, connection reuse, TLS, retry/backoff, serialization, async/pipelining, and thread pools. Measure **pre-send wait time** (pool/queue) alongside Redis round-trip; JVM GC or thread starvation can be an independent bottleneck.

### 10.3. Define Abort Thresholds and Capture Aligned Telemetry

Before running, agree on stop triggers: `OOMKilled`, throughput collapse, sustained error spikes, data loss, or disk safety thresholds. Isolate impact from shared systems: use dedicated test environments, prepared workloads, and never run `FLUSHALL`, `CONFIG SET`, `DEBUG`, or `redis-benchmark` straight on production without authorization and planning.

Store client and server metrics on **synchronized timestamps** (UTC/NTP). Timelines should include offered load, completed throughput, p50/p95/p99, errors, retries, CPU/quota throttling, memory/RSS/COW, evictions, network, persistence, cluster state, replication lag, and backup/failover events.

## 11. Practicing `redis-benchmark` to Find Baseline Limits

`redis-benchmark` ships with Redis tools and quickly checks raw command throughput and concurrency/pipelining effects. Commands below assume a **test Redis at localhost:6380** whose data may be modified:

```bash
# Case 1: no pipelining, 50 connections, 512-byte values,
# random keys across a 1,000,000-key space.
redis-benchmark -h 127.0.0.1 -p 6380 \
  -t set,get -n 1000000 -c 50 -P 1 -d 512 -r 1000000 --csv

# Case 2: same config with pipeline depth 8;
# compare throughput and latency percentiles.
redis-benchmark -h 127.0.0.1 -p 6380 \
  -t set,get -n 1000000 -c 50 -P 8 -d 512 -r 1000000 --csv
```

Key flags:

- `-n`: total requests **per command test** as run by the tool; not user count or API transactions.
- `-c`: simulated client connections.
- `-P`: pipeline depth; `-P 8` batches 8 in-flight commands per connection.
- `-d`: payload size for `SET`/`GET`.
- `-r`: randomizes keys across a keyspace; does not synthesize a realistic business hit/miss ratio.
- `--csv`: CSV output for easy archiving; retain latency percentiles and time-series monitoring data too.

To measure `GET` at a specific hit rate, **preload** the dataset and run a harness controlling hit/miss ratios. Running `redis-benchmark -t set,get` executes sequential SET and GET phases rather than an 85% read / 15% write mix. Workloads with `HGET`, `ZADD`, `ZREVRANGE`, `XADD`, and `XREADGROUP` should be simulated using scripted tools like `memtier_benchmark`, YCSB, or custom Java harnesses.

Poll server stats during benchmarks:

```bash
redis-cli -p 6380 INFO stats
redis-cli -p 6380 INFO memory
redis-cli -p 6380 INFO clients
redis-cli -p 6380 INFO persistence
redis-cli -p 6380 INFO commandstats
redis-cli -p 6380 SLOWLOG GET 10
```

Sample test log (simulated numbers illustrating how to draw conclusions, **not measured benchmarks**):

| Offered load | Completed throughput | GET p99 | Errors | Conclusion |
| --- | ---: | ---: | ---: | --- |
| 20,000 ops/s | 19,950 ops/s | 3 ms | 0% | Pass |
| 40,000 ops/s | 39,800 ops/s | 6 ms | 0% | Pass |
| 65,000 ops/s | 64,400 ops/s | 9 ms | 0.02% | Needs further soak and persistence tests |
| 80,000 ops/s | 68,000 ops/s | 40 ms | 3% | Past saturation; do not claim 80k capacity |

Typically throughput rises with load and then flattens while p99 and errors spike. **Sustained capacity** is the highest load simultaneously meeting SLOs, error bounds, stability, and headroom across scenarios—never the peak ops/s observed in a brief burst.

## 12. Formulas for Analyzing Latency and Concurrency

A request traversing multiple layers experiences:

\[
T_{\text{client}} =
T_{\text{wait\ pool}}+
T_{\text{network}}+
T_{\text{Redis\ service}}+
T_{\text{response}}+
T_{\text{JVM\ scheduling}}.
\]

`SLOWLOG` excludes most of these components. Under steady load patterns, Little's Law correlates throughput, average latency, and concurrency:

\[
L=\lambda W.
\]

For example, at 40,000 ops/s and **average** round-trip latency of 2 ms from send to receipt, average in-flight or waiting operations equal roughly `40,000 × 0.002 = 80`. Do not equate this to 80 TCP connections: pipelining allows multiple in-flight commands per connection, and connections may idle between bursts. **Never substitute p99 for W** in this formula; W is the mean over the same measurement boundary.

Compare three curves:

1. **Offered load:** how many ops/second the generator attempts to send.
2. **Completed throughput:** how many ops/second succeed.
3. **Latency distributions and errors:** whether operations queue, time out, or retry.

A "closed-loop" harness waiting for each response before sending the next slows its offered load when Redis slows down, masking overload. To detect queuing and tail latency under realistic arrival rates, consider "open-loop" generation with controlled arrival rates and report measurement methods clearly to avoid *coordinated omission*.

## 13. Comparing Scaling Options Using the Same Test Suite

Hold dataset, command mix, and load targets constant while comparing four options:

| Option | Expectation | Mandatory observations |
| --- | --- | --- |
| A. Existing primary, tuned TTLs and keys | Lower RAM, fewer O(N) ops | Data correctness, hit rate, CPU, p99 |
| B. Larger-RAM single primary | Holds more data, fewer evictions | Is CPU still saturating? Do COW and restore times grow? |
| C. Primary + read replicas | Read throughput may rise if stale reads tolerated | Replica lag, read-after-write, full sync, bandwidth |
| D. N primaries + replicas in Cluster | Distributes dataset and writes/reads by slot | Hot slots, cross-slot, resharding, failover, per-node traffic |

Never compare a six-primary cluster's aggregate throughput against one instance while writing to **a single key**. Generate enough keys distributed across slots and measure balance. For multi-key operations, benchmarks must reflect slot constraints rather than assuming cross-shard execution like standalone.

When scaling out, new capacity does not appear immediately upon adding a node. Wait for resharding/migration and verify Java app endpoints handle redirects stably. When using Redis Cluster, ensure Cluster-aware clients and matching topology refresh settings are active.

## 14. Testing Faults and Maintenance Operations

### Persistence Under Load

In the lab, run a continuous write workload with representative TTLs and data structures, record baseline, then trigger one `BGSAVE` or `BGREWRITEAOF`. Compare:

- p95/p99 and timeouts before, during, and after fork and rewrite duration.
- `used_memory_rss`, container peak memory, `rdb_last_cow_size`/`aof_last_cow_size` if supported, and `latest_fork_usec`.
- Disk queue, free space, completion time, persistence error logs, and ability to restore saved artifacts.

If high write rates push COW past RAM limits, lowering `maxmemory` or adding RAM may be necessary; also review write patterns and background schedules. Never disable persistence just to make benchmark numbers look nicer if production runs with AOF enabled.

### Failover and Replica Resynchronization

In a test cluster, make a primary unavailable and measure time from **first client error** until throughput and p99 return within limits. Verify Java connections refresh topology, apply bounded retries, maintain idempotency for unknown write outcomes, and verify Stream consumer ordering/duplicates. Watch memory/disk/network on the newly promoted primary during recovery.

### Resharding and Network Pressure

Migrate a group of slots under load, comparing per-slot/node latency, `MOVED`/`ASK`/retry counts, and `CROSSSLOT` or `TRYAGAIN` errors on multi-key commands. Watch whether a hot key changes owners or remains a bottleneck. Tests must use matching topology and Cluster-aware clients, not standalone clients against Cluster workflows.

### Cache Stampede and Simultaneous TTL Expirations

Expire many popular keys within a tight window and measure traffic slamming the origin database, cache warm-up time, Redis p99, and API p99. If Redis stays healthy while the origin DB collapses, that is still a system-wide capacity failure. Test TTL jitter, request coalescing, stale-while-revalidate (if permitted), and refill concurrency limits.

## 15. Reading Results and Finding the True Bottleneck

| Observation | Priority hypothesis | How to confirm |
| --- | --- | --- |
| Throughput flat, one CPU core near saturation, p99 rising | Command/main thread bottleneck | `INFO commandstats`, `SLOWLOG`, find heavy commands; cut O(N) or shard |
| Low CPU yet high client p99, large network RTT | Client pool, network, TLS, cross-region | Compare server latency vs. end-to-end; test from same AZ/VPC |
| `used_memory` below `maxmemory` yet container OOM | RSS, COW, fragmentation, uncounted buffers | Combine `used_memory_rss`, COW, cgroup peak memory, and child processes |
| `evicted_keys` rising, hit rate falling | Cache exceeds `maxmemory` budget | Track eviction rate and `keyspace_hits`/`misses`, analyze TTL and working set |
| `noeviction` returns OOM on writes, reads still succeed | Dataset at cap without expansion plan | Check memory, growth, write errors, scale capacity cleanly |
| Disk fills during rewrite | Lacks temporary space for persistence | Measure peak usage mid-rewrite, AOF growth, RDB temp files |
| Replica lag grows after adding read replicas | Primary/network/replication buffer overloaded | Compare write rate, replication bytes, full syncs, and lag |
| One primary overloaded while cluster has ample RAM | Hot slot/hot key or skewed distribution | Compare per-primary traffic and CPU; inspect top keys/slots |
| `SLOWLOG` quiet yet many app timeouts | Queue/retry/client/GC | Log pool wait times, GC, RTT, errors, and latency histograms |

Test each hypothesis by varying **one main set of variables** and comparing against baseline. Never raise `maxmemory`, replica count, client count, and pipelining simultaneously and guess which change solved the issue.

### Sample Performance Acceptance Report

```yaml
test_id: redis-deployment-load-20261129-a
redis_mode: cluster
redis_version: "exact-value-from-INFO-server"
topology: "3-primary-3-replica"
dataset_keys: 4000000
workload:
  read_percent: 85
  write_percent: 15
  value_bytes_p50: 512
  peak_offered_ops_per_sec: 45000
  pipeline_depth: 4
  java_client: "Lettuce-or-Jedis-and-exact-version"
slos:
  get_p99_ms_max: 10
  write_p99_ms_max: 20
  error_rate_percent_max: 0.1
observations:
  sustained_completed_ops_per_sec: null
  measured_get_p99_ms: null
  measured_write_p99_ms: null
  peak_container_rss_bytes: null
  errors_total: null
  evictions_total: null
  persistence_test: "not-run"
  failover_test: "not-run"
decision: "pending"
```

`null` values mean **not yet measured**; never fill projected estimates in as real results. Attach time-series graphs, error logs, applied config diffs, and reproduction steps to the report.

## 16. Pre-Production Deployment Checklist

- [ ] Application workload metrics collected: Redis ops/API request, peak QPS, command mix, key cardinality, payload sizes, TTLs, hit/miss, hot keys, and growth forecast.
- [ ] Sampled key RAM, `used_memory`, RSS, `mem_not_counted_for_evict`, COW, and container limits measured; `maxmemory-policy` matches data loss tolerance.
- [ ] Budgeted disk persistence, rewrites, full resyncs, networking, and backup/restore; tested overlapping with peak load.
- [ ] Selected scale-up, replicas, or Cluster based on verified bottlenecks; sized primaries/replicas, node counts, and failure domains separately.
- [ ] Multi-key/Lua/transactions, hash tags, and Java clients verified on target topology.
- [ ] Load tests run with realistic data covering baseline/step/spike/soak/persistence; recorded p95/p99, completed throughput, errors, resources, and stop limits.
- [ ] Tested failover/reshard, retry/idempotency, and cache stampede appropriate to service scope.
- [ ] Defined alert thresholds: p99, errors, headroom, evictions, lag, disk, fork/COW, hot shards, and backup age.
- [ ] Sustained capacity exceeds projected peak after headroom factor; evidence proves SLO compliance in chosen worst-case scenarios.
- [ ] Clear owner for scaling decisions, growth review schedule, and drilled rollback/restore runbooks.

## 17. Applied Exercises

**Exercise 1 — Memory capacity calculation.** An instance holds 2.5 million sessions averaging 900 bytes/session via `MEMORY USAGE`, growing 40% in 6 months. Estimate key memory, then add assumptions for overhead, COW, buffers, and headroom. Explain why `maxmemory` must not equal the container memory limit.

**Exercise 2 — Distinguishing read scaling vs. write scaling.** A service runs 90% `GET` and 10% `SET`. Propose using replicas; note cases where reading from replicas fails because the app needs read-after-write. If write throughput is the bottleneck instead, propose key partitioning rather than adding replicas.

**Exercise 3 — Finding true capacity.** Testing shows at 70,000 offered ops/s only 58,000 ops/s complete with GET p99 = 55 ms and 2% timeouts; at 45,000 offered ops/s, 44,900 ops/s complete with GET p99 = 7 ms and zero timeouts. Given SLO p99 ≤ 10 ms, explain why claiming "Redis achieves 70,000 ops/s" is wrong and what load range should be tested next.

**Exercise 4 — Redis Cluster.** Three primaries show CPU at 95%, 40%, and 35% despite roughly equal hash slot counts. Design how to measure hot keys/hot slots, analyze the impact of a `{global}` hash tag, and propose resharding or key-model changes.

**Exercise 5 — Runbook.** Write a one-day pre-upgrade load test plan: dataset creation; warmup; load ramp; running `BGSAVE`; lab failover simulation; metric collection; and pass/fail criteria. Explain how results guide keeping existing nodes, adding RAM, or scaling out Cluster.

## References

- [Redis — Key eviction, `maxmemory`, and memory outside eviction thresholds](https://redis.io/docs/latest/reference/eviction/)
- [Redis — Redis benchmarks, concurrency, pipelining, and benchmarking pitfalls](https://redis.io/docs/latest/management/optimization/benchmarks/)
- [Redis — Scaling Redis Cluster and hash slots](https://redis.io/docs/latest/management/scaling/)
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis — INFO command](https://redis.io/docs/latest/commands/info/)
- [Redis — MEMORY USAGE command](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis — Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
