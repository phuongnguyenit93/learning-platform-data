# Detecting Replication Lag, Memory Pressure, or Hot Partitions

A Java application connecting to NoSQL may still answer most requests quickly even while a replica lags tens of seconds behind, a node is actively evicting data from cache, or a small group of keys receives tens of times more traffic than the rest. Looking only at average latency and cluster-wide CPU easily misses these problems until timeouts, stale reads, or peak-hour outages strike.

This lesson belongs to the **Operational Observability** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Within the scope of Java NoSQL data access, we learn how to collect, interpret, and correlate three signal groups: **replication lag**, **memory pressure**, and **hot partitions/hot keys**. Examples use MongoDB, Redis, Cassandra, and Neo4j; each system has distinct replication architectures, memory management, and load distribution, so a single universal threshold cannot be applied across all of them.

## 1. Three Distinct Symptoms That Can Interact

| Situation | Operational Definition | Symptoms Visible from Java | First Signals to Check |
| --- | --- | --- | --- |
| **Slow replica** | A replica has not yet received or applied changes compared to its source/peers, per the specific replication mechanism | Reads from replicas may return stale data; failover/read consistency may slow down; write acknowledgment time may rise | Replication/apply progress, backlog, replica connection state, read staleness |
| **Memory pressure** | Working set, heap, page cache, buffers, or process/container memory is no longer sufficient for current load | Rising p95/p99, GC pauses, cache misses, evictions, OOM, queries spilling to disk I/O | Memory usage vs. limits, RSS/heap, GC, cache evictions/misses, disk I/O |
| **Hot partition/hot key** | A key, partition, shard, or graph region concentrates a disproportionate share of traffic/resources | Some operations are slow even though cluster-wide latency looks fine; retries/timeouts cluster on one request group | Load per node/shard/partition, key distribution, queues, CPU, locks/contended resources |

The three conditions can form a causal chain:

~~~text
Hot partition / hot key
          |
          v
One node handles more work than the rest
          |
          +--> High CPU, I/O, queues --> p99 rises --> retries --> load increases further
          |
          +--> Cache/heap contention --> evictions, GC, disk reads
          |
          +--> Slow writes and change application --> some replicas fall behind
                                                            |
                                                            v
                                                   Stale reads / slow acknowledgments
~~~

This diagram is **one possibility**, not proof that replication lag is always caused by a hot partition. Insufficient network bandwidth, disconnections, maintenance, replica misconfiguration, or background jobs can produce the same symptom. Investigation must begin with measurements and hypothesis testing.

## 2. Collecting Metrics Within Exact Boundaries

Before configuring alerts, document the system map and read/write paths:

1. **Application:** Java/driver versions, operation types, pool settings, retry policies, read/write timeouts, read routing, and consistency levels.
2. **Database:** engine version, node count, roles, primary/leader/coordinator (if applicable), replicas, shards/token ranges/slots, or database distribution.
3. **Data:** record counts, sizes, working set, indexes, TTLs, key distribution, write rate, and read/write ratio.
4. **Load conditions:** offered and completed requests/s, concurrency, batch/background job schedules, peak hours, rejected request volume.
5. **Quality requirements:** SLOs for latency, error rates, data freshness, or write acknowledgment time; identify which operations truly require the latest read.

A baseline metric set should include:

| Layer | Recommended Metrics and Classification | Purpose |
| --- | --- | --- |
| HTTP/business | offered/completed requests/s, p50/p95/p99, timeouts/errors per endpoint | Measure user impact |
| Java driver | command duration, pool wait, in-flight requests, retries, timeouts, read route | Distinguish app waiting from slow DB execution |
| Replication | receive/apply progress, offset/lag, backlog, connection state, node role | Identify lagging replicas and growing backlogs |
| Memory | heap/RSS, container memory/limit, GC, native/off-heap, cache usage/evictions/misses | Detect memory and cache exhaustion |
| Load distribution | ops/s, CPU, I/O, queues per node/shard; skew/top key groups via aggregation | Spot an overloaded part of the cluster despite low cluster averages |

**Wherever a metric is measured, state that scope explicitly.** Time-based lag, byte-based lag, and transaction-version lag are three different measures and cannot be converted directly into one another. `used_memory` in Redis differs from JVM `heap used` and Neo4j page cache. A Cassandra `partition` is not the same as a MongoDB `shard`.

### Choosing Metric Labels and Measurement Windows

Reasonable labels include: **engine, cluster, database/keyspace, node, role, region/DC, operation, outcome**. Keep the value set of each label bounded. Never include raw document IDs, Redis keys, Cassandra partition keys, Neo4j node IDs, query text, or user information in standard metrics because cardinality explodes and data can leak.

Use two windows:

- **Short (e.g., 1–5 minutes):** spot sudden spikes, timeouts, reconnects, or single-node saturation.
- **Long (e.g., 15–60 minutes):** distinguish transient noise from persistent backlogs, memory leaks, or steady load imbalance.

These intervals are illustrative only. Collect using consistent timestamps, time zones, and deployment metadata; when comparing before/after, verify identical units and windows. For counter-based rates, compute deltas/rates rather than comparing cumulative counts directly.

## 3. Detecting Replication Lag

### 3.1. Understanding What It Means for a Replica to "Fall Behind"

In a primary–replica system, new writes are typically accepted on the primary and then replicated to replicas; **receiving**, **durably persisting**, and **applying** data can be distinct checkpoints. A replica that has received logs but not yet applied them can still serve stale data. Some systems report lag as time relative to the latest operation timestamp; others measure log offsets, transaction IDs, or progress gaps.

Signals to observe:

| Measure | Interpretation | Pitfalls |
| --- | --- | --- |
| **Time-based apply lag** | How far behind the applied timestamp is relative to the source | During idle write periods, the last update timestamp can look old even when the replica is caught up |
| **Log/byte/operation lag** | Distance in log position/offset or unapplied events | Does not map to a fixed number of seconds; depends on write rate and operation size |
| **Backlog / pending apply** | Queue of received data waiting to be applied | A persistently growing queue indicates apply speed is below receive rate |
| **Replication connection health** | Whether the replica is connected, syncing, or reconnecting | An "up" connection does not prove data is fresh enough |
| **Application staleness** | Observed data version is lower than the minimum version the application expected | Depends on application semantics and read path; does not replace all DB metrics |

In primary–replica setups, the concept can be expressed as **lag = latest update position on source − applied update position on replica**. This subtraction is meaningful only when both positions use the same scale (e.g., the same log offset); if comparing timestamps across hosts, control clock synchronization and timestamp semantics. Never naively compute "now minus last write timestamp" to claim replica lag when the source has zero writes.

### 3.2. Observing Per NoSQL System

| System | Signal Sources to Inspect | Interpretation |
| --- | --- | --- |
| **MongoDB replica set** | Replica/member state, optime/apply timestamps, corresponding replication lag, replication buffer, health, and network | Compare primary progress with each secondary; check whether reads hit secondaries, write concern, and election status |
| **Redis replication** | Role, master–replica link, master/replica replication offsets, backlog, time since last communication | Increasing offset difference reflects unapplied byte stream; time since last I/O is a heartbeat/link signal, not data lag |
| **Cassandra** | Node/DC status, read/write latency per replica/coordinator, pending hints, dropped messages, repair/streaming backlog, consistency failures | Cassandra replicates across peers rather than a single primary–secondary chain; there is no cluster-wide primary-vs-secondary lag number for all partitions |
| **Neo4j cluster** | Leader/primary and secondary states, log/transaction apply progress, catch-up or bookmark/causal-read outcomes per version/edition | Know your topology and edition: metric names and how replicas catch up to the leader vary |

**MongoDB.** A quick check with appropriate privileges in `mongosh`:

~~~javascript
// Reflects replica set state at execution time.
const status = rs.status();
status.members.map(m => ({
  name: m.name,
  state: m.stateStr,
  optimeDate: m.optimeDate,
  health: m.health
}));
~~~

Track each secondary against the primary using metrics provided by your MongoDB version/monitoring exporter. If secondaries lag during heavy primary writes, inspect oplog sizing, I/O, replication network, and per-node CPU. If the application reads from secondaries, correlate staleness with request routing and read concern. If write concern waits for multiple replicas, slow replicas can also increase write acknowledgment time.

**Redis.** Inspect the following reports on the appropriate node:

~~~bash
redis-cli INFO replication
redis-cli INFO memory
redis-cli INFO stats
~~~

On the primary, check the master replication offset and reported offsets of connected replicas; on a replica, inspect upstream link status and processed offset. A growing offset gap indicates an unapplied byte backlog. When writes stop, a static byte gap may stay constant; evaluate alongside write rate and link health. In Redis Cluster, measure **per primary–replica pair/slot owner**, not just a single random node.

**Cassandra.** Consistency depends on consistency level, responding replicas, and asynchronous repair mechanisms. Low-consistency writes can succeed even if one replica misses an update; hinted handoff, read repair, and anti-entropy repair play distinct roles. Helpful diagnostic commands:

~~~bash
nodetool status
nodetool tpstats
nodetool netstats
nodetool compactionstats
~~~

These commands report node/queue/streaming states and background tasks; they do **not** automatically yield a single cluster-wide `"replication lag = N seconds"` metric. To verify freshness, use reads with explicit consistency or versioned canary writes/reads combined with hints/repair metrics and consistency errors. Never conclude data has converged simply because every node shows `UP/NORMAL`.

**Neo4j.** Identify cluster member roles, transaction log receive/apply progress (where metrics are exposed by the version), catch-up state, and read-path query latency. Use bookmarks/causal consistency properly in sessions when operations must observe prior writes. Distinguish reads hitting primary vs. secondary; do not assume every Neo4j database shards by graph partition.

### 3.3. Investigating and Confirming Replication Lag

1. **Isolate:** which replica, which time window, which data is stale? Does it affect only secondary reads or also write confirmation?
2. **Compare progress:** measure receive and apply positions, queues/backlogs, and trends over time; correlate with source write rate.
3. **Check catch-up capacity:** CPU, disk writes/flushes, memory pressure, network, reconnects, compaction/GC, and maintenance jobs on the replica.
4. **Inspect read routing and consistency:** which node is the Java driver selecting; did retries/failover change the read path; what is the freshness SLA?
5. **Verify with a canary:** using test data or controlled canary records, write a versioned value and measure when each read path observes that version.

Example: a Redis replica trails the primary by a 35 MB offset while the recent write rate is 10 MB/s. You cannot conclude the data is "exactly 3.5 seconds behind" simply by dividing, because apply speed, command types, fluctuating write rates, and stream state all vary. Track the rate of change in the offset gap over multiple intervals alongside canary read results.

## 4. Detecting Memory Pressure

### 4.1. "High Memory Usage" Does Not Automatically Mean "Out of Memory"

Caches intentionally utilize RAM to improve performance; high utilization can be completely normal. Memory pressure occurs when the system must **contend for, reclaim, or fail to allocate** memory needed by the workload. Multiple concurrent symptoms are far more convincing than a single metric:

- Longer GC pauses, higher GC frequency, or application stalls.
- Rising evictions/reclaims, falling cache hit ratio, increasing disk/page faults.
- RSS approaching container/host memory limits; OOMs or restarts; swapping (if enabled) spiking latency.
- Backend query/command p95–p99 rising while completed throughput falls and queues/in-flight grow.
- The engine spilling/sorting to disk, or running out of memory to execute operations.

Do not confuse **JVM heap**, **native/off-heap memory**, **database page cache**, **OS page cache**, and **Redis `used_memory`**. A Java process with free heap can still hit a container OOM from direct buffers, thread stacks, or native allocations; the database side can exhaust its cache independently of the application.

### 4.2. Engine-Specific Signals

| System | Metric Groups to Inspect | Key Pressure Indicators |
| --- | --- | --- |
| **MongoDB** | WiredTiger cache usage/dirty bytes/evictions, resident memory, OS cache, disk reads/writes, page faults, query latency | Working set exceeds cache, rising disk reads, evictions or checkpoints causing slowdowns |
| **Redis** | `used_memory`, `used_memory_rss`, `maxmemory`, allocator fragmentation, `evicted_keys`, keyspace hits/misses, latency, OOM errors | Hitting `maxmemory` policy, evictions or OOMs; rising RSS/fragmentation without payload growth |
| **Cassandra** | Heap/GC, memtables, off-heap, key/row caches, bloom filters, pending compactions, disk I/O | Long GC pauses, memtable/compaction backlog, cache churn, tombstone-heavy reads |
| **Neo4j** | JVM heap, page cache hits/misses, page faults, query/transaction memory, GC, disk spills/I/O | Graph working set exceeds page cache, strained transaction/query memory, rising GC or page faults |

**MongoDB:** inspect server metrics and WiredTiger cache stats according to your deployment version. Rising cache evictions are not automatically an error; compare against page-read I/O and latency. When a secondary lags and cache misses climb simultaneously, check whether the replica is running compaction, snapshots, or disk bottlenecks before resizing the cache.

**Redis:** memory policies dictate behavior at the `maxmemory` limit. Under eviction-allowing policies, expired/evicted keys can climb, causing cache misses and shifting load onto the origin database. Under non-evicting policies, write commands may be rejected once the limit is reached. Observe `used_memory`, RSS, `maxmemory`, `evicted_keys`, **and** application errors; do not treat a high `mem_fragmentation_ratio` as the definite root cause when process memory is small or recently shrank.

**Cassandra:** heap is only part of the memory footprint; memtables and off-heap/cache structures count toward resource limits. When compaction falls behind, tombstones and SSTables accumulate, driving up disk I/O and read latency. Evaluate node memory, GC, pending compactions, partition sizes, and load together.

**Neo4j:** page cache should be sized for the frequently accessed graph data and indexes within physical limits. High-fan-out graph traversals can build large result sets or intermediate state that exhaust heap/transaction memory; inspect page cache misses alongside GC and query plans to distinguish the two causes.

### 4.3. Analyzing a Memory Pressure Case

Suppose after product catalog growth:

| Signal | Before Data Growth | After Data Growth |
| --- | ---: | ---: |
| Cache hit ratio | 96% | 72% |
| Read p95 | 32 ms | 180 ms |
| Disk read IOPS | 850 | 4,900 |
| Node CPU | 50% | 62% |
| Memory usage | 78% | 89% |

These numbers are illustrative only. Memory usage rising from 78% to 89% is **not enough** to claim you need more RAM. However, a falling hit ratio combined with rising disk reads and p95 indicates the working set or query pattern may be straining cache. Check further: did indexes change, did queries widen their scan range, did page faults/evictions rise, or did new records grow larger?

Do not treat memory pressure by increasing connection pools or retries. Those can increase queues and memory footprints further. Prioritize reducing data read per request, tuning indexes/queries, batch sizes, memory limits/cache configuration, and node count once supported by evidence.

## 5. Detecting Hot Partitions, Hot Keys, or Hot Graph Regions

### 5.1. Distinguishing Imbalance from Cluster-Wide High Load

A hot partition/hot key concentrates disproportionate access compared to the rest of the keyspace. A cluster at 45% average CPU can still have one node pinned at 95% CPU while other nodes sit idle. The critical signal is **distribution skew**, not just total requests/s.

~~~text
Traffic per node (same measurement window)

Node A:  5,000 ops/s  ██████████████████████████████████████
Node B:    900 ops/s  ███████
Node C:    820 ops/s  ██████
Node D:    880 ops/s  ███████

Cluster-wide CPU may still look moderate,
but Node A's queue, p99, and timeouts are already climbing.
~~~

A rough indicator can be calculated:

~~~text
skew_ratio = max(ops_per_node) / avg(ops_per_active_node)
~~~

For example, four nodes receiving 5,000, 900, 820, and 880 ops/s average 1,900 ops/s, yielding `skew_ratio ≈ 2.63`. This metric is meaningful only when nodes have **equivalent roles and capacity**. A primary naturally handles more writes than a replica, and a node holding a larger shard should not be compared raw against others without normalization. For keys/partitions, compare within the same operation type and use sampling/aggregation to avoid metric cardinality explosions.

### 5.2. "Hot Spots" Differ Across Systems

| System | Unit That Can Run Hot | How to Observe / Check |
| --- | --- | --- |
| **MongoDB** | Shard, shard key range/chunk, collection, or a heavily updated document | Ops/latency per shard, shard key distribution, `mongos` routing, query shapes, lock/contended updates; compare with data size and indexes |
| **Redis** | Single key, group of keys sharing a Redis Cluster hash slot, a primary handling too many commands | Command rate/latency per node, CPU, keyspace hits/misses, sampled key distribution; check slot ownership and hot keys |
| **Cassandra** | Partition key/token range, a coordinator or replica set receiving skewed load | Partition sizes, read/write latency per node, pending tasks, dropped messages, bounded partition/trace analysis |
| **Neo4j** | Frequently accessed/updated node, relationship, high-fan-out traversal, or overloaded server/leader | Query plans, DB hits, lock contention, transaction retries, page cache and latency per query shape |

**MongoDB:** if a collection is sharded with an unevenly distributed or monotonically increasing shard key, new key ranges can funnel writes onto a single shard. Even with balanced shards, a single document updated concurrently by many clients becomes a contention point. Check both data distribution and live traffic distribution. If a collection is unsharded, do not misdiagnose it as a hot shard.

**Redis:** a single "best-seller" cache key can route all reads to one node even while other Redis Cluster nodes remain idle. With an appropriate LFU policy, hot-key analysis tools can help; otherwise, sample key frequencies in the application or a suitable observability pipeline. Avoid running heavy scanning/blocking commands like `KEYS` or `MONITOR` casually in production, as they can worsen the incident. Never export sensitive raw keys as Prometheus labels.

**Cassandra:** overly large or frequently written partitions force specific replicas to shoulder extra CPU, I/O, compaction, and tombstones. With a concentrated partition key, adding nodes will not automatically relieve the hotspot because one logical partition must still be served by its owning replicas. Re-examine the partition key model, partition size limits, time/group bucketing where appropriate, and query impact.

**Neo4j:** "hot partition" usually translates to a **hot node, relationship, subgraph, or database placement** depending on architecture; Neo4j does not inherently shard a single graph into observable partitions like Cassandra. A supernode with many relationships or heavy concurrent updates causes slow traversals and lock contention. Query profiles and wait/lock metrics help test this hypothesis.

### 5.3. Confirming Hot Keys Without Breaking a Live System

1. Identify the node/shard or query type with the highest p99, timeouts, or queue depth.
2. Break down traffic by operation type; determine whether reads, writes, scans, or traversals create the skew.
3. Sample queries/traces by **query shape, policy-controlled hashed keys, or key groups** inside an access-controlled internal tool. Never push raw IDs into global metrics.
4. Compare distribution before and after bursts, campaigns, batch jobs, or data changes.
5. Test reversible mitigations: adjust partition/shard keys in staging, add application-tier caching, distribute writes across buckets, or limit concurrency; measure p95/p99 and data correctness.

Do not conclude "hot partition" solely because a query is slow. A query missing an index or reading too many rows can be slow across every node even under uniform load. You need both **evidence of traffic/resource concentration** and **correlation with the affected request group**.

## 6. Linking the Three Signal Groups to Java Symptoms

A quick investigation table helps select the next verification step:

| Observed Symptom | Check First | Distinguish From Other Causes |
| --- | --- | --- |
| Reads from secondaries sometimes return stale data | Replica apply progress, read routing, read concern, canary version | Stale app cache, request routed to wrong node, consistency policy allowing stale reads |
| Slow write acknowledgments | Write concern/quorum, replica RTT, pending apply, disk/network | Locks, index write cost, pool wait, client retries |
| p99 rises as memory nears limits | Cache hit/miss, evictions, GC, page faults, I/O, OOM | Query plan regression, large batches, client memory pressure |
| One node shows high CPU while cluster is idle | Ops/s and queues per node/shard, key/token/slot distribution | Primary/coordinator role naturally carrying more load, heterogeneous hardware |
| Timeouts and retries climb after a hot key appears | Aggregated per-key load, in-flight, write contention, pool wait | Self-inflicted retry storm, failover, throttling, network |
| Lag grows after compaction/snapshot | Replica I/O and CPU, memory/page cache, backlog over time | Replica network drop, source write spike, misconfigured replica |

### Data-Driven Correlation Example

A Java application sees rising read timeouts on its Redis cache during a promotional campaign. Dashboards show:

- Total requests/s increased 1.3×, yet one Redis primary receives 4× its normal traffic.
- Command RTT p99 on that primary jumped from 5 ms to 80 ms, while other primaries barely changed.
- Memory evictions climbed, cache hit ratio dropped, and MongoDB reads/s rose due to cache misses.
- A Redis replica paired with that primary shows a steadily widening offset gap during the peak.

Hypothesis: a group of hot keys skewed Redis load, creating CPU/memory contention; cache misses spilled traffic into MongoDB, and replication apply/streaming fell behind. Cross-check with **key distribution, node CPU/event loop, evictions/memory policy, replication link health, and offset rate of change**. If key distribution was actually even while the replica network dropped, the hot-key hypothesis does not hold.

After fixing one cause (e.g., adjusting TTL/cache policy, read distribution, or hot-key mitigation), replay the same traffic pattern. Consider it improved only when **latency/errors, load distribution, evictions, and replication progress** all return within acceptable bounds—verifying data correctness and freshness as well.

## 7. Designing Context-Aware Alerts

An alert triggered by a single gauge often creates false alarms. Combine **severity**, **sustained duration**, **trend**, and **user impact**. Thresholds must fit each engine's SLOs, write rates, consistency guarantees, and normal load.

| Risk | Example Alert Condition | Verify Before Acting |
| --- | --- | --- |
| Replica falling behind | Well-defined apply lag exceeds freshness budget for 10 min, alongside rising backlog or canary staleness | Are new writes arriving, read route, replica network and I/O |
| Redis replication backlog | Offset gap widens continuously over multiple windows and replica link shows errors/latency spikes | Byte gap does not map to a fixed number of seconds |
| Memory pressure | Memory approaches limit **and** evictions/GC/page faults/timeouts rise continuously | Normal full cache differs from memory pressure |
| Hot partition | Skew exceeds baseline multiple times **and** node shows rising queues/p99/errors | Node roles, shard layout, and hardware differences |
| Stale data affecting business | Canary stale-read rate missing required version breaches SLO | Read path and consistency level requested by the application |

**Illustrative threshold example:** an application requires reading data within 5 seconds of freshness. An alert may fire when lag measured along the relevant read path exceeds 5 seconds continuously for 10 minutes, accompanied by rising canary staleness. However, this threshold does **not** apply to systems designed to tolerate minutes of staleness or workloads without freshness SLOs.

In Prometheus, metrics can be normalized at the exporter/adapter layer, for instance:

~~~text
nosql_replica_lag_seconds{engine,cluster,node,role}          # Gauge; only where validly measurable
nosql_replica_backlog_bytes{engine,cluster,node}             # Gauge; if exposed by engine
nosql_memory_pressure_events_total{engine,cluster,node,type} # Counter
nosql_hotspot_skew_ratio{engine,cluster,scope}               # Aggregated gauge, no raw keys
nosql_read_stale_total{engine,operation,route}               # Counter from app-level checks
~~~

These are **proposed internal observability metric names**, not default metric names emitted by MongoDB/Redis/Cassandra/Neo4j. In particular, never fabricate a seconds-based replication lag metric for Cassandra via arbitrary guesswork. Keep native metrics with documented semantics across systems that measure differently, normalizing only when meanings truly match.

Example PromQL queries once proposed metrics exist:

~~~promql
# Maximum lag per cluster; only for engines with a valid seconds gauge.
max by (engine, cluster) (
  nosql_replica_lag_seconds
)

# Rate of memory pressure events per node.
sum by (engine, cluster, node, type) (
  rate(nosql_memory_pressure_events_total[5m])
)

# Collector-aggregated distribution skew across nodes/shards/slots.
max by (engine, cluster, scope) (
  nosql_hotspot_skew_ratio
)
~~~

When relying on existing exporters, verify metric names, units, and labels against the running version. For composite alerts, use matching time windows, explicitly define missing-data behavior, and never treat missing metrics as "0 lag".

## 8. Response Runbook and Inspection Order

When an alert fires, follow a repeatable workflow:

1. **Assess impact:** error rate, p95/p99, pending requests, affected customers/endpoints (per authorized dashboards), and staleness vs. SLO. Record incident start time.
2. **Isolate scope:** cluster, node/shard/slot/partition, datacenter, and role; is it cluster-wide or limited to one key group/read path?
3. **Identify primary signal:** replication lag/backlog, memory/evictions/GC, or skew/hot key; inspect the remaining signals for causal links.
4. **Correlate changes:** deployments, pool configs, read/write concern, retries, indexes, TTLs, data volume, batch jobs, node restarts, failovers, backups/compactions.
5. **Take controlled action:** shed load or trim unnecessary retries; fix queries/indexes; adjust data/partition keys; tune memory/cache or scale resources **after** confirming the bottleneck. Check consistency requirements before altering read routing.
6. **Verify:** same workload, same window, same metrics; observe falling queues, catching-up replicas, lower evictions/GC, and recovered p99/error rates.
7. **Record evidence:** run ID, before/after graphs, scrubbed trace/query shapes, configuration, confirmed root cause, and conditions under which it could recur.

Avoid actions that destroy measurement value or raise risk: restarting the entire cluster because one metric spiked; adding connections or retries while the server is already choked; relaxing consistency to make "lag disappear" at the cost of freshness requirements; or running heavy scans or profilers during live production overload.

### Which Tools to Query for Metrics?

| System | Practical Sources | Notes |
| --- | --- | --- |
| MongoDB | Java driver metrics, replica set status, `serverStatus`, selective `explain`/profiler | Access permissions and profiler overhead; compare primary/secondary, sharded vs. standalone |
| Redis | `INFO replication/memory/stats/commandstats`, latency observations, client metrics, slot mapping | Read on each node; do not scan all keys in production under load |
| Cassandra | Driver metrics, JMX/Prometheus exporter, `nodetool status/tpstats/netstats/compactionstats/tablestats` | Separate coordinator/replica, keyspace/table, DC, and consistency; do not infer "lag seconds" from node UP |
| Neo4j | Driver/connection metrics, query logs, cluster state/transaction apply metrics (if supported), `PROFILE`/`EXPLAIN` | Tool/metric names depend on edition/version; weigh `PROFILE` overhead on large queries |

## 9. Verifiable Hands-On Exercise

**Context:** a Java application uses Redis as a cache and MongoDB for product storage. Read load increases during peak hours; there is a group of popular products and a Redis replica serving some read paths. The goal is to **distinguish hot keys, memory pressure, and replication lag**, and confirm actual API impact.

**Preparation:** an isolated test environment, synthetic dataset, known hot/cold key distribution, dashboards for API/driver/Redis/MongoDB, and version markers on writes to measure read freshness. Document Redis `maxmemory`/eviction policy, replica topology, MongoDB read preference/concern, connection pools, and retry settings.

**Steps:**

1. **Baseline:** apply 15 minutes of steady load; record API p50/p95/p99, errors, cache hits, Redis per-node ops, memory, evictions, replication offsets, and MongoDB reads/s.
2. **Induce a hot spot:** increase read share on one key group while keeping total requests/s nearly constant; verify which node receives skewed traffic and how queues/CPU/p99 react. If no skew appears, revisit assumptions and inspect key routing.
3. **Induce controlled cache pressure:** grow the working set or adjust TTLs in the test environment; track `used_memory`/`maxmemory`, evictions, hits/misses, read I/O, and latency. Prevent the workload from OOMing shared infrastructure.
4. **Measure replication:** perform versioned canary writes; read via configured primary/replica paths; measure when replicas observe each version and compare against offset gaps and link status. Never treat time since last write as lag when no new writes occur.
5. **Synthesize and remediate:** build an observation table across all three signals, choose one evidence-backed bottleneck, test one technical change, and re-measure under the same workload. Document impacts on consistency and data correctness.

Example result report table:

| Run | API p99 | Redis Hot Node ops/s | Evictions/s | Offset Gap | Initial Assessment |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline | 50 ms | 1,000 | 0 | 0 B | No pressure observed |
| Hot key group | 170 ms | 4,500 | 0 | 2 MB | Inspect node skew and CPU |
| Large working set | 290 ms | 4,500 | 500 | 12 MB | Additional memory/cache pressure; check replication |

These numbers **are illustrative examples only** and do not prove causality. A 12 MB offset gap does not imply a fixed time delay; rising evictions/s do not prove OOM. Corroborate with traces/driver latency, cache hits, CPU/I/O, offset progression, and canary freshness.

**Required deliverables:** topology and read/write path diagram, metric table with sources/units/thresholds, time-series charts, per-node load distribution, canary read results, one tested hypothesis, and a before/after report. For Cassandra or Neo4j, adapt tests to the corresponding architecture; do not copy Redis offset logic onto engines with different semantics.

### Self-Check Questions

1. Why can't looking only at "time since last communication from a Redis replica" confirm how many seconds data is lagging?
2. Why does Cassandra require checking consistency, hints/repair, and canary results instead of a single primary–secondary lag metric?
3. When Redis `used_memory` is close to `maxmemory` with zero evictions, zero errors, and stable latency, is there enough evidence to declare memory pressure?
4. Does cluster-wide CPU below 50% rule out a hot shard/partition? Which metrics verify it?
5. Why can adding connection pool size or retries worsen a hot partition?
6. When a Neo4j traversal is slow for one query type, what helps distinguish a hot node/relationship from a query plan missing an index?
7. How can you measure stale reads at the application layer without relying on unsynchronized clocks across machines?

To detect and resolve these three issues, bind each signal to **a measurable definition, a specific target (node/replica/partition), a time window, and an SLO impact**. By properly combining metrics from the Java application, driver, and engine, operations teams can pinpoint bottlenecks, avoid guesswork tuning, and verify fixes across MongoDB, Redis, Cassandra, and Neo4j.
