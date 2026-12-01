# Warm-Up Phases, Warm/Cold Caches, and Background Task States

A team benchmarks a product-read API built with Java, Redis, and MongoDB. During the first three minutes, p99 is around **650 ms**; ten minutes later, the exact same program drops to **45 ms**. The team uses the 45 ms figure to prove the system is fast enough. Yet in production, multiple instances start simultaneously, Redis lacks data, the database begins compaction/backup, and p99 blows past the target again.

Both numbers above can be accurate. They describe **two different states of the same system**. The mistake is publishing a single number without stating whether caches were warm, whether the client and query engine had warmed up, which background tasks were running, and whether the result represents normal steady operation or post-incident recovery.

When benchmarking NoSQL systems, at minimum distinguish:

1. **Warm-up phase:** the initial minutes or cycles while code, connections, query metadata, and caches are still settling into steady state.
2. **Warm/cold caches:** how much of the working set resides in fast memory tiers, from application L1 through Redis down to database buffer caches and the OS page cache.
3. **Background task state:** how flush, compaction, checkpoints, TTL cleanup, backups, repairs, replication catch-up, reindexing, or sync jobs compete for resources.

This lesson belongs to the **Performance and Benchmarking** chapter of **NoSQL Databases**. Its goal is designing reproducible benchmarks, spotting factors that make numbers look artificially good, distinguishing cold-start performance from steady-state throughput, measuring sustained capacity under background maintenance, and feeding results into capacity plans, SLOs, and production runbooks. Numbers in examples are **illustrative hypotheticals**, not real vendor benchmarks.

## 1. A Benchmark Number Is Only True in Context

Saying “the database achieves 80,000 req/s at 20 ms p99” is not enough for decisions without knowing:

- Is the workload point GET, range query, aggregation, or INSERT/UPDATE/DELETE?
- How many records, what sizes, indexes, and retention does the dataset have?
- How many distinct keys are actually accessed during the measurement window?
- What are the read/write mix and hot-key/tenant skew?
- Are the JVM, driver connection pool, and query plans already warm?
- How much data resides in Redis/L1 and database buffer/OS page caches?
- Are flush, compaction, backup, repair, or shard migration active?
- How many requests did the client send, complete, and time out?
- Was latency measured at the client or only as database processing time?
- How are durability, consistency, replication, and topology configured?

**A good benchmark must include a description of the measured conditions, not just the prettiest p99 chart.**

## 2. Three-Dimensional State Matrix to Label

| Dimension | States | What to Check |
|---|---|---|
| Warm-up | Starting, warming, steady, recovering | Are code paths/connections/buffers still changing sharply? |
| Cache | Cold, partially warm, warm, thrashing | How do cache hit rate and working set relate? |
| Background tasks | Idle, normal, elevated, maintenance, recovery | Are jobs consuming CPU, memory, disk, or network? |

Two scenarios:

~~~yaml
scenario: steady-baseline
warmup: steady
applicationCache: warm
redisCache: warm
databaseCache: warm
background:
  compaction: normal
  backup: inactive
~~~

~~~yaml
scenario: post-failover
warmup: recovering
applicationCache: partially-warm
redisCache: cold
databaseCache: cold
background:
  compaction: elevated
  replicationCatchup: active
~~~

They cannot represent each other merely because they share the same HTTP endpoint and load-generator worker count.

## 3. Multiple Fast Memory Tiers Along One Read Path

~~~mermaid
flowchart TD
    U["Load generator"] --> A["Java API and driver pool"]
    A --> L1["L1 application cache"]
    A --> R["Redis shared cache"]
    A --> D["NoSQL database"]
    D --> Q["Query plan / metadata"]
    D --> B["DB buffer or block cache"]
    B --> OS["OS page cache"]
    OS --> SSD["Physical disk"]
    D --> BG["Flush / compaction / backup / repair"]
    BG --> SSD
~~~

A GET hitting L1 generates no query to Redis or the database. A Redis miss hitting the database buffer cache is cheaper than an SSD read. A large index-scan query still burns CPU even when all pages are warm. Thus **API throughput, Redis throughput, and database throughput are different measurements**.

## 4. What Is Warm-Up?

Warm-up is the transition from newly started, newly deployed, or newly loaded state to a relatively stable state.

Things that can happen:

~~~text
Initialize classes and serializers.
JVM JIT compiles hot methods.
Driver sets up DNS/TLS/authentication.
Pool opens additional connections.
Query engine loads schema/index metadata.
Query planner builds or reuses execution plans.
Application/Redis/database populates hot keys/pages.
OS page cache populates file blocks.
Background recovery or flush completes initial phases.
~~~

**There is no fixed warm-up duration valid for every workload.** A small dataset may stabilize in tens of seconds; a dataset larger than cache may permanently maintain a noticeable miss ratio yet still be in steady state.

## 5. Cold-Start and Steady-State Are Different Questions

**Steady-state benchmark** asks:

> Once the application is running normally, how many requests/second can the system handle with latency and error rates within SLO?

You can run a warm-up before the main measurement window, but you must state the warm-up exit criteria.

**Cold-start/recovery benchmark** asks:

> After a restart, deploy, or failover, how long does it take to return to SLO, and how many requests are slow or fail?

Here you must not discard the first few minutes, because those are the exact data you need to measure.

Production systems must be understood in **both states**, not only with warm caches.

## 6. Separate Cold Application from Cold Database

**Restarting only the Java API:**

~~~text
JVM/JIT: cold
Application L1 cache: cold
Connection pool: cold
Redis: warm
Database cache: warm
OS page cache on database host: warm
~~~

**Replacing one database node:**

~~~text
JVM/JIT: warm
Redis: warm or partial
Database buffer cache on new node: cold
OS page cache on new node: cold or partially warm
Replication catch-up/recovery: may be active
~~~

Restarting the app does not empty Redis; restarting a database process does not necessarily clear the OS page cache. **The word “cold” must specify which layer is controlled.**

## 7. Java and JVM Warm-Up

Factors commonly involved:

- Class loading/initialization.
- Tiered JIT compilation, optimization, and deoptimization.
- JSON/driver codec initialization.
- Thread pools and networking event loops.
- Heap allocation profile and garbage collection.
- Reflection/framework metadata.
- Security/TLS provider initialization.

The first GET may include:

~~~text
Initialize classes.
Create client connection.
Authenticate.
Serialize query.
Send database request.
Deserialize response.
~~~

Subsequent GETs only execute steady-state work. If benchmarking the API end-to-end, cold JVM overhead is a cost users may hit. If comparing query engines, measure client latency and database execution time separately so JIT cost is not blamed on the engine.

## 8. Java Microbenchmarks Cannot Replace Full-System Load Tests

Microbenchmarks measure things like:

~~~text
Serialize Product object.
Parse a key.
Look up an in-memory map.
~~~

Frameworks like JMH help avoid JIT/microbenchmark traps. However, they do not automatically measure:

~~~text
HTTP -> auth -> Java service -> Redis
     -> MongoDB -> network -> JSON response.
~~~

| Measurement Tier | Purpose |
|---|---|
| Microbenchmark | Cost of one function/codec |
| Component | Driver + query or cache command |
| Service | API with business logic/caches |
| End-to-end | Request experience across the full pipeline |

Do not extrapolate production NoSQL throughput from a microbenchmark lacking networking, data distribution, and background work.

## 9. Connection Pools Also Need Warm-Up

Suppose a pool ramps up gradually:

~~~text
00:00  2 connections, many requests waiting on pool.
00:10  20 connections, TLS handshakes rising.
00:20  60 connections, queue shrinking.
00:30  Pool relatively stable.
~~~

Track **active/idle/pending connections, acquire timeouts, connection creation latency, TLS/auth failures, and in-flight requests**.

Raising minimum pool size can cut cold latency, yet creates startup bursts and consumes more database resources. Never assume more connections is always better.

## 10. Query Plan Cache Differs from Data Cache

Along a query path:

~~~text
Parse query.
Choose execution plan.
Locate index structures.
Read data pages.
Apply filters/sort.
Build response.
~~~

An engine/driver may cache prepared statements, metadata, or query plans per its semantics. Data caches hold pages/blocks. The OS cache may also hold file blocks even when the database cache misses.

When a query is slow the first time, measure **planning time, query plan, physical reads, and driver overhead** before concluding.

**A warm plan cache does not mean all data pages are already in RAM.**

## 11. Cold, Partially Warm, Warm, and Thrashing

| State | Description | Indicators |
|---|---|---|
| Cold | Most of working set is absent from target cache | High misses/physical reads |
| Partially warm | Some keys/pages populated | Hit ratio rising |
| Warm | Workload and cache reach relative equilibrium | Relatively stable miss rate |
| Thrashing | Working set too large or continuous churn | Sustained high evictions/misses |

A cache can be warm for key GETs yet cold for a new range query. A 30% steady-state miss rate can still be normal if the working set exceeds cache size; **warm does not mean 100% hit ratio**.

## 12. Working Set Determines Cache Benefit

Suppose:

~~~text
Database: 100 million products.
80% requests: target 100,000 hot products.
20% requests: spread across the rest.
~~~

A cache large enough to hold the hot products saves many source reads.

The same request rate using **uniform random** over all 100 million records yields a very different hit ratio. Using **100 repeated keys** makes the cache unrealistically hot when production hits far more keys.

Workload manifests should specify:

- Number of distinct keys and popularity distribution.
- Hot-key/tenant skew and temporal locality.
- Object sizes and index cardinality.
- Query shapes/selectivity.
- Read/write mix and update churn.

**A benchmark without a key distribution hardly represents production cache behavior.**

## 13. Repeated-Key Benchmarks Often Measure Only the Cache

~~~text
Create 100 product documents.
Repeat GET on the same 100 keys for 20 minutes.
API result: 100,000 req/s.
~~~

If L1/Redis hits near 100%, the source DB may see only a few operations/second.

When evaluating an engine:

1. Ensure requests actually reach the engine.
2. Count actual database operations.
3. Pick a representative dataset/working set.
4. Document which caches are enabled and which are bypassed.
5. Report results strictly within scope.

An API-cache-hit result still has value, but never relabel it “database handles 100,000 GET/s”.

## 14. Database Buffer and OS Page Cache Are Two Separate Layers

~~~text
Database query
  -> DB buffer / block cache
     -> OS page cache
        -> SSD / physical storage
~~~

A DB cache miss may hit the OS page cache rather than physical I/O. Restarting a database process does not necessarily clear the OS cache; restarting a container does not guarantee the host page cache is cleared either.

Metrics to inspect:

- DB cache hit/miss, pages loaded/evicted.
- Disk read bytes, IOPS, latency.
- Memory pressure/page faults.
- File-system cache indicators if available.
- Query execution time.

**Do not look only at DB cache miss ratio and assume every miss hits physical disk.**

## 15. Do Not Flush Production Caches Just to Measure Cold State

Clearing caches or restarting production data nodes solely to take measurements can:

- Slow down unrelated applications simultaneously.
- Trigger a disk read storm.
- Cause cache miss surges, timeouts, and retries.
- Breach SLOs for real users.

Use an **isolated environment**, a dedicated test cache namespace, a fresh dataset, or an appropriate benchmark node/volume.

Note that a fresh dataset may simultaneously change disk layout, index state, and fragmentation; do not treat it as a single-variable control unless proven.

## 16. Cache Warmth Differs from Correctness and Freshness

Example:

~~~text
Redis cache hit ratio: 99%.
Cached price version: 18.
Authoritative price version: 20.
~~~

The cache is very warm yet serves stale data.

- **Warmth:** how much data sits on fast memory paths?
- **Freshness:** how up-to-date is the cached copy relative to source changes?
- **Correctness:** is it valid for business decisions?

When benchmarking endpoints involving pricing, inventory, or access control, collect **version/freshness/invariant metrics**, not just cache hit ratio and p99.

## 17. When Does Warm-Up End?

There is no universal “run exactly 5 minutes” rule. Use observable criteria:

- Completed throughput is no longer climbing due to startup.
- p95/p99 are no longer trending sharply downward from cache fill.
- Hit/miss ratio is relatively steady.
- Driver pool has reached normal steady behavior.
- Physical reads are no longer dropping sharply.
- JVM JIT/class-loading startup spikes have subsided.
- Background recovery has cleared phases you do not want mixed into steady state.
- Error rate and load generator rate are fully instrumented.

**Stability on this workload** does not mean the engine will never run compaction or GC again.

## 18. Example Warm-Up Timeline

Hypothetical numbers:

| Minute | Completed req/s | p99 | Redis hit | Assessment |
|---|---:|---:|---:|---|
| 1 | 3,200 | 650 ms | 12% | Cold |
| 2 | 5,100 | 420 ms | 34% | Warming |
| 3 | 6,400 | 230 ms | 58% | Warming |
| 4 | 7,100 | 120 ms | 75% | Partially warm |
| 5 | 7,400 | 70 ms | 86% | Near steady |
| 6 | 7,430 | 63 ms | 88% | Near steady |
| 7 | 7,420 | 64 ms | 88% | Near steady |

Taking only minutes 6–7 omits cold startup. Merging all seven minutes into one overall p99 loses **how long the system violated SLO**.

Store windowed histograms and time series, not just a single percentile at the end.

## 19. Prewarming Can Trigger a Query Storm

~~~text
100 new API instances.
Each instance prefetches 10,000 hot keys.
Total can hit 1,000,000 near-simultaneous source reads.
~~~

Aggressive prefetching can slow down the NoSQL source right when it needs to serve live traffic.

Solutions:

- Staggered startup / rolling deployments.
- Throttled prewarming.
- Prioritizing the true hot subset.
- Bounded concurrency.
- Singleflight / request coalescing.
- Traffic ramping after readiness.
- Source load protection and load shedding.

Prewarming **must reduce cold-start impact, not create a new cold-start storm**.

## 20. Liveness Is Not Readiness

~~~text
Process running: yes.
Connection pool: opening.
Critical dependency: not ready.
Index metadata: loading.
Hot cache subset: not yet populated.
~~~

Liveness checks whether the process is alive. Readiness checks whether it is ready to serve traffic within defined bounds.

Do not demand 100% warm caches if impractical; instead maintain capacity headroom and ramp traffic gradually. Never configure liveness probes to repeatedly restart an instance performing legitimate warm-up.

## 21. NoSQL Background Tasks

| Task | Purpose | Resources |
|---|---|---|
| Memtable flush | Persist memory writes to files | Disk, CPU |
| Compaction | Merge/rewrite old versions/files | Disk read/write, CPU |
| Checkpoint | Persist durable engine state | Disk I/O |
| Index build/reindex | Build access structures | CPU, RAM, disk |
| TTL expiration/cleanup | Process expired data | CPU, disk/memory |
| Replication catch-up | Sync lagging replica | Network, disk |
| Repair/anti-entropy | Reconcile replicas | Network, disk, CPU |
| Backup/snapshot | Create recovery copy | Disk read, network |
| Shard movement | Relocate partition/shard | Network, disk |
| CDC/outbox relay | Emit change stream | CPU, network, source reads |
| Cache warming | Populate hot data | Source QPS, memory |

If a benchmark runs without the background tasks production routinely executes, it measures **best-case** rather than normal operating conditions.

## 22. Flush and Compaction in LSM Engines

Many NoSQL/storage engines use LSM trees or variants:

~~~text
Write -> WAL + memtable.
Memtable flush -> SSTable files.
Compaction -> merge/rewrite files.
~~~

Compaction consumes CPU, reads/writes substantial bytes, temporarily increases disk occupancy, and competes for I/O with foreground queries.

When compaction falls behind the write rate, backlogs grow and write stalls/backpressure can appear.

**A very fast five-minute write burst does not prove sustained write capacity** if the real storage work has not finished yet.

## 23. Compaction Debt

Hypothetical timeline:

~~~text
0–5 min: fast writes into buffers.
5–15 min: flushes create many files.
15–30 min: pending compactions grow.
30–45 min: disk saturates, write stalls occur.
~~~

Watch:

- Pending compaction tasks/bytes.
- Flush queue / memtable pressure.
- SSTable or L0 file counts depending on engine.
- Disk throughput/utilization/latency.
- Write stalls, throttles, rejections.
- Free disk space and temporary headroom.

**Sustainable throughput** is the rate maintainable without unbounded backlog growth while meeting SLOs—unlike a short-term peak.

## 24. Cassandra: Cache, Tombstones, Repair

Cassandra requires watching:

- Memtables, flushes, SSTables, compaction strategies.
- Key cache / row cache depending on config.
- OS page cache.
- TTL/tombstones and entries scanned.
- Repair, streaming, and bootstrap.
- Replica consistency and node load distribution.

A partition with 100,000 expired events and a few live events can still cause heavy query scan overhead even when pages are cached.

Track **per-query SSTables/tombstones, per-node latency, compaction/repair backlogs, disk I/O, and partition sizes**.

Never shorten tombstone GC safety windows or disable repair just to make benchmarks look prettier.

## 25. RocksDB and LSM Storage Engines

Common components:

~~~text
Memtable.
WAL.
SSTables.
Block cache.
Bloom filters/index blocks.
Background flush.
Compaction queue.
Write stall.
~~~

A GET may hit the memtable/block cache or read SSTables. A warm cache may not help if many SSTables accumulate or compaction saturates disk.

Measure **block cache hit/miss, pending flush/compaction, write stalls, and disk reads/writes** using your version's metrics.

## 26. MongoDB and WiredTiger

For MongoDB deployments using WiredTiger:

- The engine manages its own cache and eviction behavior.
- Data/index pages load according to access patterns.
- OS filesystem cache can add caching effects.
- Dirty pages/checkpoints generate background I/O.
- Index builds, replication, and backups can contend for resources.

When p99 rises, inspect together:

~~~text
WiredTiger cache occupancy/eviction.
Physical reads and disk latency.
Query execution plan/keys examined.
Checkpoint/index activity.
Replica state/lag.
Driver pool pending.
~~~

Do not conclude “MongoDB is cold” from a slow query if a plan just changed or an index build is running.

## 27. Cold Redis in Cache-Aside

Redis is an in-memory data system. In cache-aside, cold usually means hot keys have not been populated yet:

~~~text
Redis miss -> Java API queries MongoDB.
MongoDB read -> cache fill -> next request hits Redis.
~~~

Key variables:

- Redis persistence/restart mode.
- Key population and TTL/eviction.
- Memory pressure.
- Hot keys.
- TLS/connection pool/client CPU.
- Replica sync/failover.

A Redis restart may reload data depending on configured persistence, so **not every restart yields an empty cache**.

Distinguish a Redis GET-hit benchmark from a full-path API cache-miss benchmark.

## 28. Cache Stampede

~~~text
10:00 Redis empty after restart.
10:01 20,000 requests/s concurrently query hot products.
10:01 Massive misses -> MongoDB suffers read surge.
10:01 Queues/timeouts/retries spike.
~~~

Mitigations:

- Singleflight / request coalescing.
- Throttled prewarming.
- TTL jitter.
- Bounded fallback / rate limiting.
- Circuit breakers and load shedding.
- Stale-while-revalidate if business permits.

Never use a 99% warm cache hit ratio as proof the source can survive a cold miss surge.

## 29. TTL Cleanup and Logical Expiration

| System | Characteristics |
|---|---|
| Redis | Active/lazy key expiration, separate eviction |
| MongoDB | TTL index cleanup via background mechanism |
| DynamoDB | Asynchronous service-managed TTL deletion |
| Cassandra | TTL/tombstones, physical cleanup tied to compaction |

A wave of records expiring together can give a very different resource profile than insertion. Logical TTL expiration does not guarantee bytes are freed immediately.

**Do not confuse data cleanup work with cache warming**, and do not assume all TTL engines delete at the same time.

## 30. Backup, Reindex, Repair, and Replication Catch-Up

A snapshot reads many bytes and transfers them over the network. Reindexing scans the source, builds new indexes, merges segments, and catches up with live events. Repair streams across replicas.

They contend for:

- Disk I/O / IOPS / latency.
- Network bandwidth.
- CPU, memory.
- Cache locality.
- Background task queues.

Benchmarks should include a **maintenance overlap** state to verify whether the system holds SLOs when real maintenance runs.

Not every task degrades performance equally; measure against your actual topology and engine.

## 31. Tail Latency Is Often Sensitive to Background Work

Hypothetical data:

| State | Mean | p95 | p99 |
|---|---:|---:|---:|
| Warm, background normal | 12 ms | 25 ms | 45 ms |
| Warm, compaction elevated | 18 ms | 55 ms | 220 ms |

Mean increased 50%, yet p99 jumped nearly fivefold. This can stem from brief I/O queue/stall bursts.

Measure p95/p99/p99.9 relative to SLO and sample count, plotted alongside disk latency/background job markers. A single observed max from a small sample does not accurately represent the tail distribution.

## 32. Offered QPS Differs from Completed Throughput

~~~text
Load generator sends: 50,000 req/s.
Server completes successfully: 35,000 req/s.
Remainder: errors, timeouts, or pending.
~~~

Never report that the server “achieved 50,000 requests/second”.

Record separately:

- Actual offered arrival rate.
- Completed successful QPS.
- Errors, timeouts, status codes.
- In-flight, queue size/wait.
- Client scheduling delay.
- Latencies of both success and failed outcomes.

A system with an unboundedly growing backlog has not reached sustained capacity even if errors have not appeared yet.

## 33. Closed-Loop vs Open-Loop Load Models

**Closed-loop:**

~~~text
Send request.
Wait for response.
Send next request.
~~~

When the server slows down, the client automatically slows down sending. This suits certain interaction models yet masks overload when the goal is fixed external arrivals.

**Open-loop:**

~~~text
Issue requests on a defined arrival schedule.
Do not slow arrivals merely because responses are slow,
within tool and resource limits.
~~~

Open-loop requires sufficient load-generator capacity and tracking actual offered QPS, in-flight counts, and queues. Neither model is universally right: **choose based on the measurement question**.

## 34. Coordinated Omission

The server pauses 2 seconds due to I/O. A closed-loop client waits on one response and sends no more requests during the pause. Yet real new users might keep arriving.

If the histogram only records sent requests, it misses the latency experienced by arrivals that should have occurred. This is a form of **coordinated omission**.

How to reduce bias:

- Use a representative arrival model.
- Measure scheduled arrival, actual send, and response time when applicable.
- Use histograms/tools supporting correction aligned with the target semantics.
- Never invent “imaginary” latencies arbitrarily.

Always state whether measurements include request scheduling/queue delay.

## 35. Defining Client-Side Latency

Three timestamps:

~~~text
t_scheduledArrival
t_actualSend
t_responseReceived
~~~

In a user-arrival model:

\[
L_{\mathrm{observed}}
=t_{\mathrm{response}}-t_{\mathrm{scheduledArrival}}
\]

If measuring only from send time:

\[
L_{\mathrm{inFlight}}
=t_{\mathrm{response}}-t_{\mathrm{actualSend}}
\]

The two measurements answer different questions. They can diverge widely when the load generator or queue overloads.

## 36. Little's Law as a Sanity Check

In steady state, with consistent boundaries:

\[
L=\lambda W
\]

Where \(L\) is average requests in the system, \(\lambda\) is average throughput, and \(W\) is average time in the system.

If:

~~~text
Throughput = 2,000 req/s.
Mean latency = 0.05 s.
~~~

then:

\[
L\approx 2,000\times0.05=100
\]

Meaning roughly 100 average in-flight requests within the model's boundary. If telemetry reports only 2, check scopes, time windows, and collection logic.

Little's Law checks consistency; **it does not by itself prove SLOs or database performance**.

## 37. SLO-Compliant Capacity Instead of Peak QPS

An example:

| Offered QPS | Completed success QPS | p99 | Error rate |
|---|---:|---:|---:|
| 3,000 | 3,000 | 60 ms | 0% |
| 5,000 | 4,995 | 110 ms | 0.1% |
| 7,000 | 6,930 | 290 ms | 1% |
| 9,000 | 7,200 | 1,100 ms | 20% |

If the SLO requires p99 at most 200 ms and a low error threshold, **peak completed 7,200 req/s is not an allowed design capacity**.

Find the highest load level simultaneously satisfying latency, error, durability/correctness, and related constraints.

## 38. Percentiles and Time Windows

Verify:

- Which samples feed p99, and are there enough?
- Do histograms have sufficient resolution?
- How are errors/timeouts accounted for?
- Are distinct endpoints and payload sizes mixed?
- Were tests repeated to check variability?

Never average per-minute p99s and call it the run's overall p99. To compute a combined percentile, merge raw samples or compatible histograms with proper weights.

A 30-minute overall p99 can also hide **a one-minute spike**; preserve per-window plots and markers.

## 39. Mixed Workloads Matter

Production may run:

~~~text
80% point GET.
10% range queries.
10% writes.
~~~

Writes can:

- Invalidate caches.
- Generate WAL/flush/compaction.
- Mutate index pages.
- Cause replication lag.
- Create tombstones/TTL cleanup.

A GET-only warm benchmark can be far too optimistic compared to a workload with writes and maintenance. If hourly batch writes occur, test overlap with reads.

## 40. Hot Partitions Cannot Be Fixed by Warm Caches

If 70% of writes hit one tenant/partition, the bottleneck may be the shard leader/coordinator, transaction contention, or conditional-update retries.

Even with high Redis hit ratios on reads, writes still hit the authoritative source.

Measure **per-node/per-partition QPS, CPU, queues, latency, and retry/conflict rates** rather than watching only cluster averages.

## 41. Load Generators Can Also Be Cold or Overloaded

Load generators may:

- Start up JVM/threads.
- Initialize drivers, TLS, connections.
- Load key distributions/test fixtures.
- Hit CPU/network bottlenecks.
- Fall behind schedule.

Record **planned offered QPS, actual attempted QPS, completed QPS, generator CPU/network, and scheduling lag**. If the generator is saturated, never blame the throughput ceiling on the NoSQL server.

## 42. Benchmark Datasets Must Be Representative

A 100,000-record dataset of uniform 1 KB items differs vastly from production with 20 million records, 20 KB p99 size, multiple tenants, and hot keys.

Use synthetic/anonymized data preserving:

- Object sizes and distribution.
- Index cardinality/selectivity.
- Tenant/partition skew.
- Query shapes and pagination.
- TTL/delete churn.
- Read/write mix.

Never copy production PII into test environments without proper security controls.

## 43. Memory Pressure and Cache Thrashing

Test at minimum:

~~~text
Working set smaller than cache.
Working set roughly equal to cache.
Working set larger than cache.
~~~

As memory pressure rises, evictions, OS page cache shrinkage, increased GC, OOM/throttling, and starved compaction buffers can occur.

An already-warm cache with an oversized working set will still suffer high miss/eviction rates.

## 44. Scenario Matrix

| Code | App/JVM | Cache | Background | Purpose |
|---|---|---|---|---|
| S1 | Warm | Warm | Normal | Everyday baseline |
| S2 | Cold | Warm | Normal | Rolling API restart |
| S3 | Warm | Cold Redis | Normal | Cache loss |
| S4 | Warm | Warm | Elevated compaction | Sustained writes |
| S5 | Cold | Cold | Recovery | Grounded worst-case failover |
| S6 | Warm | Warm | Backup/reindex | Maintenance overlap |

You do not need to run every combination if too costly; prioritize high-probability/high-impact production states. Each state must have a setup procedure and verification metrics.

## 45. Benchmark Manifest

~~~yaml
benchmarkId: nosql-read-2026-11
question: "Cold Redis cache effect on product API"
workload:
  pointReadPercent: 80
  rangeReadPercent: 10
  writePercent: 10
  offeredQps: 8000
  keyDistribution: "production-inspired skew"
  distinctKeys: 2000000
dataset:
  records: 20000000
  sampleVersion: "synthetic-v4"
topology:
  appInstances: 8
  redisNodes: 3
  databaseNodes: 3
warmState:
  api: warm
  redis: cold
  database: warm
  osPageCache: not-reset
background:
  compaction: observed-normal
  backup: inactive
measurement:
  warmup: "observed stabilization criteria"
  durationMinutes: 20
  trials: 3
~~~

Fields are illustrative. Include engine/driver versions, replication/consistency, load scripts, metrics, and state-verification methods.

## 46. Creating Controlled Cold/Warm States

**Cold application:** restart the API in a test environment while leaving Redis and the DB untouched.

**Cold Redis:** use an unpopulated cache namespace or isolated cache instance; measure the source miss surge.

**Cold database pages:** use untouched nodes/volumes/datasets in a safe environment; measure physical I/O.

**Warm database:** run a representative workload and track hit/miss, disk reads, and latency until relatively stable.

Do not assume a fresh dataset alters only cache; it can also change fragmentation, index layout, and replica state.

## 47. A/B Ordering Can Bias Results

If A always runs before B, B may benefit from a warmer JVM/cache or suffer compaction debt left by A.

Do:

- Repeat runs multiple times.
- Alternate order or use randomized blocks when practical.
- Keep workload/configs equivalent.
- Label cache/background states.
- Compare distributions and confidence instead of cherry-picking the best run.

If state cannot be fully reset, disclose the difference and bound your conclusions.

## 48. Run Long Enough for Background Cycles

A 30-second test may miss:

- Periodic checkpoints.
- GC/heap aging.
- Flush/compaction debt.
- TTL cleanup.
- Backups/snapshots.
- Repair/rebalancing.

Yet running for an hour also fails if the workload never triggers the jobs you want to measure.

Structure runs into:

1. Correctness smoke test.
2. Cold-start phase.
3. Warm-up until stabilization.
4. Steady-state window.
5. Sustained/soak test.
6. Maintenance/recovery scenario.

Durations should match the engine, workload, and cycles under observation.

## 49. Do Not Crop Bad Phases Out of Reports

~~~text
0–3 min: cold.
3–8 min: warming.
8–28 min: steady.
28–32 min: compaction spike.
32–37 min: recovery.
~~~

You can report steady-state p99 separately for minutes 8–28, but must retain **cold p99, time-to-SLO, background spikes, errors, recovery duration, and complete time series**.

Never treat a post-warmup percentile as a promise for the entire lifecycle.

## 50. Overlay Task Timelines onto Charts

Hypothetical example:

~~~text
12:00  p99=45ms, Redis hit=95%, disk util=35%.
12:05  Cache invalidation, hit=40%.
12:05  Source reads surge, p99=220ms.
12:06  Compaction active, disk util=95%.
12:06  p99=650ms.
12:08  Cache hit=90%, compaction active, p99=180ms.
12:10  Compaction finishes, p99=48ms.
~~~

Synchronize timestamps across generator/API/cache/DB, record task markers, and capture traces. **Correlation alone is not causal proof**; use controlled tests to isolate causes.

## 51. Cold Penalty and Time-to-SLO

\[
\mathrm{ColdPenalty}_{p99}
=\frac{p99_{\mathrm{cold}}}{p99_{\mathrm{warm}}}
\]

If cold p99 is 600 ms and warm p99 is 60 ms, the ratio is **10x** on that workload.

Definition:

\[
\mathrm{TimeToSLO}
=t_{\mathrm{first\ sustained\ compliance}}-t_{\mathrm{start}}
\]

Define “sustained” across multiple windows and error/latency SLOs; a single good second does not prove recovery.

## 52. Failover: HTTP 200 Does Not Mean SLO Recovery

Milestones to record:

~~~text
t_failure
t_detection
t_failover
t_firstSuccessfulRequest
t_SLO_restored
t_replicationCatchup_complete
t_backgroundRecovery_complete
~~~

A new node with cold caches and ongoing catch-up can return some HTTP 200s while p99 remains elevated.

RTO must state which milestone defines recovered; measure startup/recovery latency and business correctness separately.

## 53. Cold Miss Budget in Capacity Planning

Suppose Redis warm hit is 85%, so the source receives 15% of read traffic. If Redis goes down, the source may receive nearly 100%.

Ideal ratio:

\[
\frac{100\%}{15\%}\approx6.67
\]

In practice, retries, coalescing, load shedding, errors, and TTLs alter the multiplier.

Design cold-state capacity:

- Rate-limit source fallback.
- Coalesce hot-key misses.
- Stagger recovery/prewarming.
- Degraded modes.
- Capacity/headroom per failure model.

A warm cache reduces source load, yet **never removes the cache-miss path from the architecture**.

## 54. What Sections Should a Benchmark Report Include?

~~~markdown
## Objective
- Which workload? Which SLO?
- Database, service, or end-to-end scope?

## Environment
- Engine/driver/JVM versions.
- Nodes, CPU, RAM, disks, network.
- Replication, durability, consistency.
- Dataset, indexes, key distribution.
- Cache layers and memory limits.

## Methodology
- Offered QPS, mix, arrival model.
- Warm-up procedure and exit criteria.
- Cold/warm and background states.
- Duration, repetitions, latency histograms.

## Results
- Completed QPS, error/timeout rates.
- p50/p95/p99 across time windows.
- Cache misses/disk I/O/background markers.
- Cold penalty, time-to-SLO, backlogs.

## Limitations
- Untested states.
- Production differences.
- Unobserved internal metrics.
~~~

Never extract a final QPS number detached from its metadata to decide production capacity.

## 55. Runbook: p99 Spikes After Deploy

1. Identify restarted instances and traffic ramp rate.
2. Inspect JVM JIT/class loading, GC, threads.
3. Inspect driver pool pending/connection creation.
4. Inspect L1/Redis hit ratio and evictions.
5. Inspect source QPS surge from misses.
6. Inspect database buffer misses and physical disk reads.
7. Check concurrent compaction, backup, repair, index builds.
8. Check errors, timeouts, retries, queues, and CPU throttling.
9. Apply bounded prewarming, slow down ramp, or shed load if source overloads.
10. Track time-to-SLO and add cold tests before the next rollout.

Do not blindly increase TTL or RAM when the real bottleneck is pool startup or maintenance I/O.

## 56. Runbook: Writes Fast at First, Slow After 30 Minutes

1. Inspect memtable flush queue and WAL pressure.
2. Check pending compactions/SSTables and write stalls.
3. Correlate disk read/write utilization and latency.
4. Check tombstone/TTL churn.
5. Check replication lag/repair/network.
6. Check GC/heap/memory pressure.
7. Compare offered vs completed throughput and queue trend.
8. Determine sustainable write rate.
9. Test throttling, data model/partition changes, or scaling safely.
10. Never disable production compaction/repair to keep benchmark numbers pretty.

## 57. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
|---|---|---|
| Warm-up always takes 5 minutes | Depends on working set and cache tiers | Use stabilization criteria |
| Restarting API makes the database cold | Redis/DB may stay warm | Label per layer |
| Restarting DB clears OS cache | OS page cache may persist | Measure physical reads |
| High cache hit means fresh data | Warmth is not freshness | Check source versions |
| Query plan cache equals data cache | Metadata differs from pages | Measure separately |
| GET 100 keys proves database QPS | Most may hit Redis | Count DB operations |
| Small dataset represents large dataset | Cache/disk/indexes differ | Use representative data |
| Disabling compaction boosts sustained throughput | Debt/stalls hidden short-term | Run soak tests |
| GET-only predicts writes | Writes drive flush/compaction | Run mixed workloads |
| Warm cache accelerates every query | CPU/scans/locks still cost | Analyze queries |
| Backups always slow things equally | Depends on topology and engine | Measure overlap |
| Expired TTL means bytes deleted | Cleanup is asynchronous | Logical vs physical |
| HTTP 200 post-failover means recovered | SLO may still fail | Track time-to-SLO |
| Offered QPS equals completed | Timeouts/errors/queues exist | Track completed QPS |
| Closed-loop always reflects real arrivals | Coordinated omission risk | Explicit arrival model |
| Averaging per-minute p99s gives overall p99 | Statistically invalid | Merge raw histograms |
| One pretty run is enough | State drift and variance | Repeated trials |
| Running B after A is always fair | Caches may be warmer | Alternate order |
| Flushing production cache is how to test cold | Outage risk | Isolated environment |
| Peak throughput is production capacity | May breach p99/error SLO | SLO-compliant capacity |
| Load runner cannot be the bottleneck | Runner CPU/network cap out | Monitor runner telemetry |

## 58. Practice Exercises

### Exercise 1 — Cold and Warm

API p99 is 650 ms in the first minute and 45 ms ten minutes later. List at least eight causes and how to distinguish them using JVM/pool/cache/disk/background metrics.

### Exercise 2 — Which Layer Is Cold?

Only the Java API restarts while Redis and MongoDB stay up. Classify JVM/JIT, L1, pool, Redis, DB buffer, and OS page cache.

### Exercise 3 — Working Set

Database has 100 million records; 80% of requests hit 100,000 keys. Compare skewed vs uniform benchmarks and hit-ratio impact.

### Exercise 4 — Source QPS After Redis Loss

20,000 requests/s with 95% Redis hit rate. Calculate ideal source reads when cache is warm vs when Redis is empty. Explain retry/coalescing effects.

### Exercise 5 — JVM Warm-Up

The first 100 Java repository calls are slower than subsequent calls. Design a measurement separating JIT, TLS, pool, and DB query execution.

### Exercise 6 — Micro vs End-to-End

Why does fast serialization in JMH not prove the API achieves 100,000 req/s? Design complementary measurements.

### Exercise 7 — Connection Pool

Pool scales from 2 to 100 connections. Sketch the p99/connection-wait timeline and propose a readiness gate.

### Exercise 8 — Query Plan and Disk Cache

The first query is slow yet physical I/O barely changes. State hypotheses and telemetry to inspect.

### Exercise 9 — OS Page Cache

Database restarts without rebooting the host. Why might the OS cache remain populated? Propose a safe cold test.

### Exercise 10 — Warm-Up Exit Criteria

From time series of p99, completed QPS, cache hits, and disk I/O, define reproducible steady-state criteria.

### Exercise 11 — Hot-Key Distribution

Compare 90% traffic to 1,000 keys against uniform 100,000 keys. Predict cache hits and hot-partition contention.

### Exercise 12 — Redis Restart

Redis empties during peak hours. Design singleflight, throttled prewarming, jitter, and fallback/rate limiting to protect MongoDB.

### Exercise 13 — Redis Persistence

Contrast restarting Redis with persisted dataset recovery vs a completely empty cache. What metrics verify each?

### Exercise 14 — Cassandra Compaction

Write throughput drops after 45 minutes due to flush/compaction. Select metrics to determine sustained throughput.

### Exercise 15 — Cassandra Tombstones

A partition holds many TTL-expired rows. Why does a warm cache not guarantee fast queries?

### Exercise 16 — MongoDB WiredTiger

Design a dashboard covering DB cache, eviction, disk I/O, query plans, checkpoints, and driver pool to debug cold latency.

### Exercise 17 — Index Build

Why should you not compare performance during an index build vs after completion without recording background/cache state?

### Exercise 18 — Backup Overlap

Design an A/B experiment with and without backups; hold workload/cache states equivalent and measure p99, throughput, and disk/network.

### Exercise 19 — TTL Cleanup

Compare logical TTL expiration and physical cleanup across Redis, MongoDB, and Cassandra. Why can they affect p99?

### Exercise 20 — Failover

Measure `t_failure`, first HTTP 200, `t_SLO_restored`, and replica catch-up. Why do these milestones differ?

### Exercise 21 — Arrival Model

Server pauses 2 seconds; closed-loop client slows arrivals. Explain coordinated omission and how to configure open-loop.

### Exercise 22 — Offered vs Completed

Generator sends 50,000 req/s; 35,000 succeed/s. How would you report capacity, errors, and queues?

### Exercise 23 — Little's Law

Throughput is 2,000 req/s and mean latency is 50 ms. Calculate average in-flight requests in steady state and state limitations.

### Exercise 24 — Percentiles

Two minutes have p99 of 50 ms and 300 ms with different sample counts. Why can you not take 175 ms as the combined p99?

### Exercise 25 — Cold Penalty

Cold p99 is 600 ms, warm p99 is 60 ms. Compute the ratio and define time-to-SLO with stability windows.

### Exercise 26 — Maintenance Matrix

Design six scenarios combining cold/warm app, cold/warm Redis, and compaction/backup/repair; state how each state is verified.

### Exercise 27 — Task Timeline

Backup runs minutes 10–15 and compaction runs minutes 14–20; p99 spikes minutes 14–17. What metrics are needed to pinpoint the cause?

### Exercise 28 — Memory Pressure

Working set fits cache in benchmark, yet doubles in production. Design thrashing tests and capacity headroom.

### Exercise 29 — Load Generator

Generator CPU hits 100%, and attempted QPS falls below planned rate. How do you verify and fix generator limits?

### Exercise 30 — Engine A/B Comparison

A always runs before B; B has 20% lower p99. Plan repeated trials, randomized ordering, and cache/background controls.

### Exercise 31 — Production Runbook

API p99 jumps by 500 ms after a rolling deploy. Write a runbook checking JVM, pools, Redis misses, source I/O, background tasks, and time-to-SLO.

### Exercise 32 — Sustainable Capacity

Engine hits 70,000 writes/s for 30 seconds, yet drops to 20,000 after 45 minutes due to compaction debt. State which capacity fits planning and why.

### Exercise 33 — Comprehensive Benchmark Design

A system combines a Java API, Redis cache-aside, MongoDB for products, Cassandra for events, and a search index; peak 30,000 req/s. Design:

1. Workload, key/tenant distributions, and representative dataset.
2. Cold app, cold Redis, cold database, and warm steady scenarios.
3. Instrumentation for JVM/connection pool/query plan/DB/OS cache.
4. Sustained writes triggering flush/compaction.
5. Backup, repair, reindex, and TTL cleanup overlap.
6. Arrival model, coordinated omission controls, and generator capacity.
7. Completed throughput, p99, errors, and backlogs.
8. Repetitions, manifests, and raw histograms.
9. Recovery, cold penalty, and time-to-SLO.
10. Headroom, readiness, rollout, and runbooks.

### Exercise 34 — Critiquing a Flawed Report

A report states:

~~~text
100,000 GET/s.
Run for 2 minutes with 100 keys.
JVM and Redis pre-warmed.
Database received very few requests.
No writes, compaction, or backups.
Errors/timeouts not tracked.
Captured p99 only for the last 30 seconds.
~~~

Identify each flaw, rewrite an honest conclusion about **what was actually measured**, and propose the missing cold, mixed-workload, soak, and recovery tests.

---

**Conclusion:** NoSQL performance is the product of **workload plus system state**, not the engine or hardware alone. **Warm-up** involves JVM/JIT, connections, query metadata, and cache population; **warm/cold caches** depend on working set, access distribution, and memory pressure; **background work** such as flush, compaction, checkpoints, backups, repair, TTL cleanup, and reindexing can dramatically shift throughput and tail latency. A credible benchmark must **label the state of every tier**, measure both cold start and steady state, test sustained mixed workloads and maintenance overlap, use the right arrival model, report completed throughput alongside errors/p99 over time, and archive a reproducible manifest. **Never discard bad minutes without explanation, never mistake cache hits for fresh correct data, never take an initial burst as sustained capacity, and never treat SLO-violating peak throughput as production capacity.** The goal is establishing **SLO-compliant capacity, time-to-SLO, and safe operational plans** even when caches are cold, services just started, or background tasks are running.
