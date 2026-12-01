# Distinguishing Resource Exhaustion from Configuration or Data-Model Errors

A Java service backed by a NoSQL database starts slowing down during peak hours. The dashboard shows **p99 latency climbing from 80 ms to 2 seconds**, request timeouts appear, and an operator proposes doubling the cluster's CPU and RAM. Yet cluster-wide CPU sits at only 45%. Someone else blames "connection pool exhaustion," while developers suspect a newly added query is missing the right index.

All three hypotheses can be valid under different conditions:

- **Resource exhaustion (saturation):** a component's capacity cannot keep up with load; CPU, memory, I/O, network, connection slots, partition throughput, or quotas hit their ceiling.
- **Configuration mismatch:** pool too small, ill-fitted timeouts, unbounded retries, undeployed index, suboptimal read preference, misconfigured cache TTL, or provisioned throughput mismatched to expected load.
- **Data-model / access-pattern mismatch:** partition keys producing hot keys, queries forced to scan, unbounded document growth, heavy update contention on one aggregate, cross-partition fan-out, dense tombstones, or storage layouts misaligned with access paths.

Sometimes **all three happen together**. A bad access pattern reads far too much data; that pushes I/O to 100%; scaling I/O merely moves the bottleneck without fixing the query. An undersized pool queues requests right inside the JVM while the database sits idle; adding NoSQL nodes will not cut pool wait. A hot tenant saturates **a single partition** even though cluster-average CPU looks low.

This lesson belongs to the **Observability and Diagnosis** chapter of the **NoSQL Database** module. It teaches how to form hypotheses, cross-check traces, metrics, logs, and query plans, locate the exact saturated resource scope, run safe controlled experiments, and pick root-cause fixes instead of reacting to one isolated chart.

> **Principle:** "Slow" is a symptom, "high CPU" is an observation, and "insufficient CPU" is a **causal hypothesis**. Conclude only after knowing which requests slowed down, which step stalled, which resource saturated at which scope, and why work per request changed.

## 1. Separating Symptoms, Indicators, and Causes

Consider an incident:

~~~text
Symptom:
    GET /orders p99 = 2,000 ms.

Observed indicators:
    DB scanned documents/request increased 100x.
    Disk read bytes/s rose.
    Database CPU jumped on two shards.
    Application queues grew.

Possible root cause:
    The new query lost index selectivity after filter/sort changes.
~~~

Looking only at high CPU invites buying more CPU. Yet the **direct driver of the extra work** may be a broken access path.

### 1.1. User-Facing Symptoms

- Elevated API p95/p99, timeouts, or error rates.
- Requests returning success yet showing stale or missing data.
- High checkout retry/conflict rates failing to complete workflows.
- Fast dashboard reads producing incorrect final totals.
- One tenant or region degraded while peers stay healthy.

### 1.2. Measurable Indicators

CPU saturation, disk read latency, pool wait time, RU/RCU/WCU throttling, queue age, compaction backlog, examined documents, partition skew, and replication lag are all **partial evidence**.

### 1.3. Root Causes

Poor index structure, flawed routing keys, client retry storms, overly tight quotas, pod RAM limits, or schema changes bloating records can all be the root cause.

### 1.4. Distinguishing "Resource Bottleneck" from "Resource Root Cause"

A disk can genuinely saturate, yet what saturated it was a pointless full scan. Both "I/O bottleneck" and "broken query/model" are true statements, yet **remediation decisions** must target whatever created the unnecessary I/O.

### 1.5. Testing with Counterfactual Questions

If we doubled CPU without changing the query shape, would saturation return as traffic grows? If adding an index on staging drops examined documents from 1 million to 50, was RAM scarcity truly the root problem? Counterfactual checks prevent tunnel vision.

## 2. Three Root-Cause Categories and Typical Signals

| Category | Supporting Signals | Insufficient Proof Alone | Right Kind of Fix |
|---|---|---|---|
| CPU exhaustion | High CPU / CPU throttling on bottleneck instance, rising run queue, higher service time | High cluster-average CPU | Scale/tune CPU or reduce work per request |
| RAM / cache exhaustion | Memory pressure, evictions, page faults/GC, read amplification | High RSS alone | Shrink working set, bound caches, add RAM |
| I/O exhaustion | IOPS/throughput hitting ceiling, rising I/O latency and queues | 100% disk util alone | Optimize access paths, scale I/O, tune compaction |
| Network constraint | Bandwidth/retransmits/RTT, connection resets | Slow API alone | Fix placement, payload size, fan-out |
| Quota / throttling | 429s / throttled reads/writes, consumed capacity/RU near cap | Low CPU | Raise quota/capacity or cut cost/query |
| Misconfigured pool | High wait-for-connection while DB stays unsaturated | Connections at max | Tune bounded pool and concurrency |
| Misconfigured timeout/retry | Deadline mismatch, high attempts/request, retry-amplified load | High timeout rate | Align timeouts, retry budget, backoff |
| Missing/wrong index or query | High scan/examined count, fan-out, in-memory sorts | Some index already exists | Align query/index with access pattern |
| Wrong partition key | One hot key/shard while rest of cluster sits idle | Low cluster CPU | Redesign partitioning/aggregates |
| Document/schema flaw | Oversized values, unbounded arrays, costly whole-doc updates | Low document count | Split/bound aggregates, fix schema |

Never turn this table into rigid automation; identical metric readings can arise from different causes.

## 3. Tracing a Request All the Way to Disk

~~~mermaid
flowchart LR
    USER["Client / Load generator"] --> GATE["Gateway / Rate limiter"]
    GATE --> APP["Java service"]
    APP --> POOL["Client pool / SDK"]
    POOL --> NET["Network / TLS / DNS"]
    NET --> ROUTE["Router / coordinator"]
    ROUTE --> PART["Partition / shard"]
    PART --> IDX["Index / query execution"]
    IDX --> STOR["Cache / disk / log"]
    PART --> REPL["Replication / commit"]
    PART --> CDC["CDC / outbox"]
~~~

A request can queue at every arrow. Simply logging `GET /orders took 1.2s` hides whether 1.1s went into:

- waiting for a connection inside the JVM,
- server-side quota/throttling waits,
- multi-shard scatter-gather,
- disk I/O queues,
- network retries,
- or replication commit waits.

### 3.1. End-to-End Duration vs. Component Durations

Illustrative trace:

~~~text
End-to-end = 1,220 ms
  gateway wait            10 ms
  auth and mapping        20 ms
  SDK pool wait          900 ms
  wire + DB execution    260 ms
  response serialization  30 ms
~~~

Here, 900 ms occurred **before the DB even began executing**. Upgrading DB CPUs before inspecting client pooling may change nothing.

### 3.2. Sum of Span Durations Does Not Always Equal End-to-End Time

Parallel fan-out or nested spans mean summing child durations can exceed wall-clock latency. Analyze the critical path and parent-child timing rather than blindly summing spans.

### 3.3. Traces Map Hypotheses

Having queue wait, server execution, attempt counts, query plans, connection acquisition, and retries shows *where* latency grew **before** guessing *why*.

### 3.4. Multi-Layer Observability

Metrics show trends and saturation; traces expose request paths; logs capture errors and decisions; query plans and profilers reveal access paths; dataset inspection uncovers hot keys and bloat.

## 4. RED and USE: Two Complementary Lenses

### 4.1. RED for Requests

**Rate**, **Errors**, and **Duration** capture user-facing impact:

| RED | Question |
|---|---|
| Rate | How many requests/transactions per second? |
| Errors | How many timeouts, 5xxs, throttles, rejections? |
| Duration | What are p50/p95/p99 and the latency distribution? |

### 4.2. USE for Resources

**Utilization**, **Saturation**, and **Errors** diagnose resource health:

| USE | Examples |
|---|---|
| Utilization | CPU busy, disk throughput, connection occupancy |
| Saturation | CPU run queue, I/O queue depth, pool waiters, pending operations |
| Errors | OOMs, disk errors, network retransmits, connection exhaustion |

### 4.3. Start with RED, Narrow Down with USE

Bad API p99 tells you **who is hurting**. USE across JVM, DB, and shards shows **where saturation sits**. Always scope saturation accurately: cluster-average CPU cannot substitute for a primary shard's CPU.

### 4.4. RED Does Not Guarantee Correctness

Fast HTTP 200s returning stale reads or duplicate orders are still failures. Pair RED with invariant checks, CDC lag, idempotency conflict rates, and reconciliation metrics.

### 4.5. USE Does Not Explain Why Work Exists

100% disk I/O could stem from valid organic traffic, under-provisioned storage, a broken collection scan, or compaction backlog. Always tie USE back to **work per operation**.

## 5. Read Metrics at the Right Scope—Never Let Averages Mask Outliers

A four-shard cluster has CPU:

~~~text
shard-A = 98%
shard-B = 27%
shard-C = 24%
shard-D = 26%

Average = 43.75%
~~~

If 60% of writes target `shard-A`, users slow down because **`shard-A` is saturated**, even though the 44% average suggests headroom.

### 5.1. Scopes Worth Tracking

Request route, endpoint, operation name, tenant tier, collection/table, logical partition, shard/replica, region/AZ, index/query shape, client instance, and time window.

### 5.2. Never Put Unbounded IDs in Metric Labels

Putting `orderId`, `userId`, or raw `tenantId` in labels creates cardinality explosions and leaks PII. Use bounded groupings like `tenant_tier`, `route`, `operation`, and `region`; investigate hot keys via sampled traces or access-controlled logs.

### 5.3. Separate Reads from Writes

Read p99 can spike from missing indexes or replica lag while writes remain fast. Folding everything into one histogram obscures the cause.

### 5.4. p99 Over Time Windows

A 24-hour rolling histogram hides a sharp 3-minute outage. Inspect shorter windows matched to traffic rates, and avoid trusting percentiles built from tiny sample counts.

### 5.5. SLOs Govern Impact

If your SLO is `p99 <= 200ms` at 99.9% success, raising throughput while pushing p99 past 500 ms is not a valid improvement.

## 6. Correlating Changes Around Incident Onset

Incidents often have a clear starting inflection:

~~~text
10:00 deploy app v12
10:02 query scans surge
10:03 origin read bytes/s jump
10:04 disk queues climb
10:05 API p99 spikes sharply
~~~

This sequence supports the hypothesis that **a query change** triggered I/O saturation—though proof still awaits comparing query plans, code diffs, and controlled validation.

### 6.1. Changes Worth Checking

- Code releases, SDK/driver bumps, pool/timeout/retry edits.
- Schema/index creation or drops, materialized views, partition-key changes.
- Data cardinality shifts, large tenant onboarding, flash sales, traffic mix changes.
- Autoscaling, node replacements, shard splits, leader elections/failovers.
- TLS/DNS/network routing, cross-region failover traffic.
- Cache expiry/invalidation storms, TTL jobs, backfills, and CDC consumer deploys.

### 6.2. Correlation Never Proves Causation Alone

Two events coinciding can share an external trigger, such as a marketing surge driving both cache misses and heavier compaction. Check underlying work-per-request metrics too.

### 6.3. The Often-Forgotten Change: Data Itself

Zero deployments can still produce slowdowns when one document balloons to 100 MB, a tenant grows 20x, tombstones accumulate, or the working set exceeds RAM.

### 6.4. Establish Baselines

Compare identical query shapes and traffic cohorts across matching seasonal cycles (e.g., last week at matching RPS and tenant mix), not an arbitrary quiet hour.

## 7. CPU: Insufficient Capacity or Wasted Work?

Rising CPU shows **work is burning cycles**, not that hardware is undersized.

### 7.1. Genuine CPU Saturation

CPU utilization and run queues climb on bottleneck nodes, thread execution/GC/serialization dominate, and p99 scales poorly as offered load grows. Adding CPU helps when the underlying work is necessary and parallelizable.

### 7.2. CPU Burned by Scans or Excessive Decoding

An endpoint needs 50 Orders, yet the DB scans 2 million documents and discards most in-memory. High CPU is an access-path symptom; an index or query rewrite cuts far more CPU than hardware scaling.

### 7.3. Container CPU Throttling

A pod with tight CPU quotas can get CFS-throttled even while the host VM has plenty of idle cores. Inspect container throttling metrics alongside node CPU.

### 7.4. Client CPU Can Also Bottleneck

A Java service burning cycles on JSON serialization, compression, signature checks, or heavy GC stalls even while DB CPU sits low. Adding DB shards will never speed up JVM serialization.

### 7.5. Separate User CPU, System CPU, and GC

High GC CPU points toward oversized caches or heavy DTO/response allocations; high system/kernel CPU points toward I/O or socket churn. Profile safely with low-overhead sampling.

## 8. Memory: OOM, GC, Cache Misses, and Fragmentation

### 8.1. Working Set Exceeds RAM

When hot working sets outgrow memory caches, evictions and miss ratios climb, triggering disk reads and latency spikes. Remediation can involve more RAM, leaner documents, or adjusted access patterns.

### 8.2. High RSS Is Not Always Bad

Databases leverage page caches and memory allocators intentionally for I/O speed; high RSS alone proves neither leaks nor pressure. Look at page faults, swap, eviction rates, GC pauses, OOM kills, and free headroom.

### 8.3. Java Heap vs. Native Memory

Stable JVM heap with climbing RSS often indicates Netty direct buffers, mmap files, thread stacks, or native allocations. Diagnose memory regions before blaming the database for a JVM `OutOfMemoryError`.

### 8.4. Cache Eviction: Symptom or Cause?

Redis or Caffeine evicts keys under memory limits, pushing miss traffic onto the origin DB. Origin slowdowns trigger retries and amplification. Yet overly short configured TTLs can create the exact same miss storm **with plenty of free RAM**.

### 8.5. Oversized Documents

An unbounded history array inside a document drives massive heap allocation, serialization, and network traffic. Extra RAM briefly cushions GC, yet **fixing the aggregate boundary** is the real cure.

## 9. Disk I/O and LSM Compaction

NoSQL engines use LSM trees, append logs/segments, B-trees, or specialized storage layers. Disk latency reflects foreground reads/writes, page faults, or background compaction, flushes, and backups.

### 9.1. Three Distinct Quantities

- **Throughput:** bytes/s.
- **IOPS:** I/O operations/s.
- **Service latency / queue depth:** wait + service per I/O.

A volume hitting peak sequential MB/s behaves very differently under small random read/write IOPS.

### 9.2. When Is High I/O Truly Capacity Exhaustion?

If access patterns are already optimal and I/O latency/queues spike at device or provisioned IOPS limits, scaling I/O makes sense—provided queries are not scanning gigabytes unnecessarily due to bad predicates.

### 9.3. Compaction Debt

Write-heavy loads often pass quick smoke tests cleanly, only to slow down hours later as compaction debt, read/write amplification, and p99 climb. Five-minute benchmarks miss this; run sustained load tests monitoring compaction and flush metrics.

### 9.4. TTLs and Tombstones

Logical deletions and TTL expirations do not immediately shrink physical files. Queries scanning across dense tombstones slow down even when returning few live rows. Access paths must account for retention, tombstone lifecycles, and compaction.

### 9.5. Full Disks Are Not CPU Bottlenecks

Near-full volumes block compaction, snapshots, and new writes. Adding CPU does nothing for storage, WAL, or repair headroom.

## 10. Network and Request Paths

### 10.1. RTT and Geography

An app in Southeast Asia calling a DB primary in a distant region pays high baseline RTT. A 5 ms server execution wrapped in 180 ms WAN latency cannot be cured with faster DB CPUs.

### 10.2. Network Saturation

Huge payloads, cross-region replication, or wide fan-out can saturate links. Measure NIC throughput, TCP retransmits, resets, TLS handshake costs, and per-hop RTT.

### 10.3. DNS, TLS, and Connection Churn

Opening new connections per request burns TLS handshakes and exhausts ephemeral ports. Reusing SDK pools properly beats adding database nodes.

### 10.4. Remote Retries

Retries triggered by packet drops or throttling multiply one logical request into repeated network trips, worsening congestion. Watch attempts per logical operation.

### 10.5. Follower/Replica Routing

Read preferences routing queries to distant or lagging replicas raise latency and staleness even when leaders are healthy. Inspect routing rules and topology consistency.

## 11. Quotas and Throttling: Logical Capacity vs. Physical CPU

On managed NoSQL services, the bottleneck is frequently **provisioned throughput, RU/s, per-partition caps, account quotas, or rate limiters** even while physical CPU graphs stay modest or hidden.

### 11.1. Spotting Throttling

Track 429/throttled rates, `Retry-After` intervals, consumed capacity near provisioned budgets, SDK retry metrics, and queues. Separate `THROTTLED` cleanly from `NOT_FOUND`.

### 11.2. Table-Wide Capacity Hides Per-Partition Limits

A table with unused aggregate capacity still throttles when one hot partition key absorbs most requests. Track hot keys, logical partitions, and shards where APIs expose them.

### 11.3. When Raising Quota Is Right

When queries are well-indexed, data models are balanced, and legitimate business volume outgrows provisioned limits, scaling capacity or autoscale ceilings is justified.

### 11.4. When Raising Quota Just Hides Bugs

An unindexed scan chewing through millions of items burns vast RU/RCUs; buying more RU inflates bills with every scan without curing the access path.

### 11.5. Backoff and Retry Budgets

Throttling demands bounded exponential backoff with jitter or honoring server-supplied backoff hints. Immediate tight retries cause **retry storms** that escalate throttling.

## 12. Connection Pools, Thread Pools, and Concurrency Caps

Suppose a Java SDK configures a max pool of 32 connections while the service receives 2,000 concurrent requests. Whenever operations hold connections long, requests queue inside the JVM.

### 12.1. Pool Occupancy vs. Pool Wait

Seeing 32/32 connections busy **does not automatically prove the pool is misconfigured**; it may reflect slow DB execution, heavy fan-out, or an undersized pool. Examine acquisition wait times, active/idle/waiting counts, and in-flight DB work.

### 12.2. Pool Too Small

If the backend has plenty of capacity yet connection acquisition wait climbs, carefully raising the pool size can raise throughput—while remembering uncapped pools can overload the backend.

### 12.3. Pool Too Large

Hundreds of pods × hundreds of connections spawn excessive sockets, context switches, memory pressure, and hit server connection limits. Size pools summing across total pod counts.

### 12.4. Thread Blocking on Async SDKs

Calling `.get()` or `.join()` on an async driver's event-loop threads induces severe starvation. The DB sits idle while API p99 soars. Check JVM thread dumps and traces, not only DB charts.

### 12.5. Pool Wait as a Downstream Consequence

If DB query time jumps from 10 ms to 1,000 ms, connections stay checked out 100x longer and pool waits explode. Raising pool size rarely fixes that; trace the critical path.

## 13. Timeouts and Retries: Config Errors That Manufacture Load

### 13.1. Layered Deadline Budgets

~~~text
Client total deadline      = 2,000 ms
Gateway request deadline   = 1,800 ms
Service DB operation budget=   800 ms
DB attempt timeout         =   250 ms
Retries with backoff       = within remaining budget
~~~

Numbers are illustrative. Budgets must match SLOs and downstream steps; there is no universal preset for every app.

### 13.2. Retries Outliving Caller Deadlines

If each SDK attempt waits 1 second with 5 retries under a 2-second HTTP timeout, retries keep running after the caller gave up—wasting load unless bounded by cancellation and deadline budgets.

### 13.3. Retry Amplification

\[
A_{\mathrm{retry}} =
\frac{\text{actual attempts}}
     {\text{logical operations}}.
\]

10,000 logical operations yielding 25,000 attempts means \(A_{\mathrm{retry}}=2.5\). Higher attempts can both **stem from** throttling and **amplify** it further.

### 13.4. Never Retry Every Error Equally

Invalid schemas, unauthorized tenants, unsupported queries, and business conditional conflicts need distinct handling. Blind retries either fail repeatedly or cause duplicate business side effects.

### 13.5. Unknown Commit Outcomes

A write timeout does not prove the write rolled back; retrying with a brand-new `commandId` risks duplicates. Enforce idempotency and authoritative reconciliation, especially for payments, inventory, and orders.

## 14. Consistency, Write Concern, and "Slow by Configuration"

Reading an eventual replica can be fast yet stale; reading leader or quorum pays higher RTT/coordination latency for stronger guarantees.

### 14.1. Never Silently Weaken Contracts to Tune p99

If inventory deduction requires authoritative atomic conditionals, flipping reads to eventual replicas purely to lower p99 breaks business invariants. Optimizations must preserve correctness contracts.

### 14.2. Write Concern and Durability

An ACK after local memory write differs completely from an ACK after majority/durable quorum commit. Benchmarking two settings only makes sense when stating exact durability guarantees and failure models.

### 14.3. Read Routing

A config change sending reads to a distant secondary or triggering retries due to lag raises latency. Inspect routing telemetry to distinguish that from DB CPU saturation.

### 14.4. Cross-Region Consensus

Transactions spanning distant regions pay an irreducible speed-of-light and commit-protocol floor. Adding vCPUs to one node cannot eliminate WAN RTT.

### 14.5. Bug or Intentional Trade-Off?

If strong consistency is a hard requirement, higher baseline latency is a valid cost; improve topology or data placement rather than mislabeling a contract guarantee as a config bug.

## 15. Hot Partitions: Model Flaws When Cluster Capacity Sits Idle

A 16-partition store sends 70% of writes to `partitionKey=tenant-big`:

~~~text
Partition P7 (tenant-big): at capacity, throttled.
Other 15 partitions: mostly idle.
Cluster-wide average CPU: 30%.
API for tenant-big p99: very high.
~~~

### 15.1. Signs

Hot keys, per-partition throttling, queue age growth, skewed CPU, conflicts, and low cluster-average utilization.

### 15.2. Choosing Partitioning Dimensions

If business atomicity is per-Order, partitioning solely by `tenantId` funnels massive tenants onto single shards; `(tenantId, orderId)` spreads load better, subject to query requirements.

### 15.3. Random Suffix Sharding Has Trade-Offs

Adding random shard suffixes to counters or aggregates spreads write throughput yet breaks single-key atomic reads/updates. You then need scatter-merge, escrow, transactions, or eventual aggregation.

### 15.4. Hot Item vs. Hot Partition

Even with uniform hashing, thousands of updates hitting **one logical Inventory item** contend on locks or CAS versions. Adding partitions cannot bypass contention inside a single logical aggregate when strict single-item invariants apply.

### 15.5. Changing a Partition Key Is a Migration

Changing partition keys touches indexes, backfills, routing, transaction scopes, CDC, and replays. Design a controlled expand–migrate–contract transition with verified dual-read/dual-write rather than editing one field casually.

## 16. Query Plans and Indexes: Inspect "Work Done per Result"

An API returns 50 Orders:

~~~text
Before:
    examined = 72 records
    returned = 50 records

After deployment:
    examined = 2,000,000 records
    returned = 50 records
~~~

The `examined/returned` ratio jumped nearly 28,000x. The access path is driving massive unnecessary work, even if disk and CPU subsequently saturate too.

### 16.1. Helpful Measurements

- Keys examined / documents scanned / rows read.
- Rows/documents returned.
- Query plan stages (index seek, scan, filter, sort, fan-out).
- Bytes read/returned, sort memory spills, pages fetched.
- Query retries, timeouts, and consumed RU/capacity.

### 16.2. Post-Scan Filtering Still Pays Full Read Cost

Engines often apply filter predicates *after* fetching records from storage or broad index scans. Separate **server-side post-filtering** from true **access-path pruning**; returning 50 items never proves only 50 were read.

### 16.3. Index Matches Filter Yet Fails Sort

Indexing `tenantId` narrows the tenant, yet still forces sorting all matching orders by `createdAt DESC`. Design compound indexes around cardinality, field order, and query shape.

### 16.4. Indexes Carry Write Costs

New indexes accelerate reads while increasing storage, index maintenance, and write latency. Benchmark the combined read/write mix rather than one hot read query.

### 16.5. An Index Existing Does Not Mean the Planner Picks It

Type mismatches, computed expressions, collations, sort directions, key-prefix rules, stale statistics, or predicate shapes can force scans. Never dismiss index issues with "we already created an index."

## 17. MongoDB Example: Hunting Query Scans

Suppose `orders` stores:

~~~json
{
  "tenantId": "T1",
  "orderId": "O-100",
  "status": "OPEN",
  "createdAt": "2026-11-14T08:00:00Z",
  "totalMinor": 250000
}
~~~

A query requests the 50 newest Orders:

~~~javascript
db.orders.find({
  tenantId: "T1",
  status: "OPEN"
}).sort({createdAt: -1}).limit(50).explain("executionStats");
~~~

### 17.1. Reading the Execution Plan

Check `winningPlan`, `IXSCAN` vs. `COLLSCAN`, `totalDocsExamined`, `totalKeysExamined`, `nReturned`, and execution time inside `explain`. Exact stage names and fields vary by MongoDB version/engine.

### 17.2. Candidate Index

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
});
~~~

Treat this strictly as a candidate for the sample query; evaluate field cardinality, read/write ratio, full predicate shapes, sorts, and actual planner behavior before creating indexes in production.

### 17.3. Controlled Comparison

Compare plans before/after, examined bytes, query p99, and write overhead on a representative dataset without comparing cold-cache runs against warm-cache runs.

### 17.4. Never Treat `explain` as a Load Test

`explain` analyzes a single query execution plan with its own overhead; it does not measure concurrency, GC, backups, write contention, or cluster-wide SLOs.

### 17.5. Bloat from Unbounded Document Growth

If an `Order` embeds a forever-growing history array, fetching and rewriting the document stays expensive even with a pristine index. Fix the aggregate boundary.

## 18. DynamoDB Example: `Query`, `Scan`, and Capacity

An app stores Orders in DynamoDB. Key-based `GetItem` and partition-scoped `Query` behave completely differently from a table-wide `Scan`.

### 18.1. Query the Right Keys

With `PK=TENANT#T1`, `SK=ORDER#<id>` when listing Orders chronologically, ensure sort keys or GSIs support time ordering directly. Never assume `Query` filters arbitrary attributes as cheaply as key conditions.

### 18.2. `Scan` + `FilterExpression`

A `Scan` with `FilterExpression` reads massive item volumes before discarding non-matches, burning high consumed capacity. Small returned page sizes **never** prove read efficiency.

### 18.3. Measure Consumed Capacity

AWS SDKs support returning `ConsumedCapacity`; track throttling, consumed RCUs/WCUs, and partition hot spots. Exact API fields vary by table/index mode and SDK version.

### 18.4. Low Visible CPU Never Rules Out Throttling

Managed tables enforce RU/capacity quotas without always exposing per-partition CPU. 429 throttling and partition-key skew are far stronger signals than average cluster CPU.

### 18.5. Provisioning vs. Data Model

If efficient key queries outgrow quota, scaling capacity makes sense. If every request runs an unindexed `Scan`, adding a GSI or fixing keys/query shape is the structural cure.

## 19. Cassandra/ScyllaDB Example: Partitions and Tombstones

Wide-column models optimize around partition keys and clustering column order. Queries violating the access path trigger scatter-gather or wide scans.

### 19.1. Overly Broad Partition Keys

Packing a giant tenant into one logical partition holding millions of rows skews reads, compaction, and repair even when the cluster has spare nodes.

### 19.2. Over-Sharded Partitions

Aggressive artificial bucketing forces a single query to fan out across thousands of buckets, inflating coordinator load and tail latency. Balance partition locality against hot spots.

### 19.3. Tombstone-Heavy Reads

TTLs and deletes create tombstones per engine semantics. Reads scanning dense tombstones crawl even when returning almost zero live rows. Measure tombstones scanned, compaction/repair debt, and deletion patterns.

### 19.4. CQL `ALLOW FILTERING`

Never rely on `ALLOW FILTERING` as a substitute for sound data modeling; it triggers costly scans/filtering. Fix schema, partition keys, clustering order, and queries.

### 19.5. Separating Disk Saturation from Modeling Flaws

High disk I/O paired with heavy tombstone scans often stems from schema/TTL choices. Adding IOPS mitigates temporarily, whereas bounding partition growth, bucketing, and retention provides a durable fix.

## 20. Cosmos DB Example: RUs and Cross-Partition Queries

Cosmos DB for NoSQL prices operations in Request Units (RUs); request charges depend on query complexity, document/index size, partitioning, and other factors.

### 20.1. 429 Does Not Imply Overloaded Server CPU

A 429 signals exceeded RU budgets or logical/physical partition caps per configuration. Check `Retry-After`, request charge (RU), throttle rates, partition skew, and provisioned/autoscale caps.

### 20.2. Cross-Partition Fan-Out

Queries omitting the partition key fan out across partitions. As dataset partition counts climb, RU cost and p99 climb even while query text stays frozen.

### 20.3. Pick Partition Keys for Your Real Workload

Choose a partition key offering write/transaction locality alongside balanced request rates. Do not pick high-cardinality keys blindly if core queries constantly scatter across partitions.

### 20.4. Indexing Policies

Indexing every path inflates write RUs, whereas omitting needed paths inflates query RUs. Measure actual read/write mixes, RU charges, and accessed paths.

### 20.5. Compare Only Under Matching Consistency Semantics

Never compare query latency/cost across relaxed vs. strong consistency levels as if doing equivalent work; preserve required authority and read guarantees.

## 21. Redis Example: Cache Pressure vs. Hot Commands

Redis may act as a cache or primary store depending on architecture. Slow Redis responses trace to memory eviction, hot keys, blocking commands, networking, TTL waves, or client connection churn.

### 21.1. Common Inspection Commands

~~~text
INFO memory
INFO stats
INFO commandstats
SLOWLOG GET
LATENCY LATEST
MEMORY USAGE <test-key>
~~~

Run in authorized environments; flags, output layouts, and command availability depend on Redis/managed-service versions. Never run blocking full-keyspace commands carelessly in production.

### 21.2. High Evictions

Climbing `evicted_keys` under memory caps drives misses back onto the NoSQL origin. Yet if the root is overly short TTLs or caching one-off scan results, tuning admission/TTLs beats throwing RAM at the cache.

### 21.3. Hot Keys

One ultra-hot key can pin a single shard/thread or connection path. Low cluster-wide Redis CPU never rules out hot-key saturation.

### 21.4. Blocking Commands

Commands operating on massive collections or slow Lua scripts block other commands within the server's execution model. Inspect `SLOWLOG` and `commandstats`, not `maxmemory` alone.

### 21.5. When Redis Holds Authoritative State

If Redis stores non-reconstructible business state, enabling aggressive eviction policies drops critical data. Never trade durability or correctness for performance diagnostics.

## 22. Java Service: Pools, GC, HTTP, and DB Drivers

A trace labeled `"DB call took 800ms"` often wraps connection acquisition, SDK retries, TLS, server execution, and JSON decoding—one span name hides the split.

### 22.1. Instrument Exact Boundaries

~~~text
requestReceivedAt
    -> admittedAt
    -> poolAcquireStart/End
    -> dbOperationStart/End
    -> responseSerializeStart/End
    -> responseSentAt
~~~

### 22.2. Thread Dumps When Suspecting Starvation

When threads sit `BLOCKED` or `WAITING` on pools, latches, or event loops, controlled thread dumps or JFR sampling pinpoint wait sites cleanly without dumping sensitive heap payloads needlessly.

### 22.3. Connection Reuse

Never instantiate a fresh `MongoClient` or HTTP client per request; reuse long-lived SDK clients properly to preserve connection pools and resources.

### 22.4. GC and Allocations

Queries returning hundreds of megabytes trigger heavy heap allocation and GC pauses; DB execution looks fast while serialization crawls. Trimming projections/pagination often beats adding DB nodes.

### 22.5. Reactive vs. Blocking

Using reactive SDKs while blocking inside event-loop threads induces rapid starvation. Never raise thread counts blindly; examine queues, stack traces, and in-flight caps.

## 23. Java Micrometer: Measuring Latency by Operation and Outcome

Illustrative Micrometer instrumentation example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Optional;

public interface ProductSource {
    Optional<ProductView> findById(String tenantId, String productId);
}

public record ProductView(String productId, String name) {}

public final class ProductReadService {
    private final ProductSource source;
    private final MeterRegistry registry;

    public ProductReadService(
            ProductSource source,
            MeterRegistry registry) {
        this.source = source;
        this.registry = registry;
    }

    public Optional<ProductView> get(
            String tenantId,
            String productId) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return source.findById(tenantId, productId);
        } catch (RuntimeException ex) {
            outcome = classify(ex);
            throw ex;
        } finally {
            sample.stop(registry.timer(
                "nosql.client.operation.duration",
                "operation", "product_get_by_id",
                "outcome", outcome
            ));
        }
    }

    private static String classify(RuntimeException ex) {
        // Replace with SDK-specific error taxonomy.
        if (ex instanceof java.util.concurrent.TimeoutException) {
            return "timeout";
        }
        return "error";
    }
}
~~~

This conveys intent, though note `TimeoutException` is a checked exception and **not a direct subtype of `RuntimeException`**. In real code, map against your exact SDK exception hierarchy and taxonomy—for instance by passing `Throwable` into an adapter classifier rather than checking incompatible `instanceof` branches.

### 23.1. Keep Metric Labels Low-Cardinality

Never tag `productId`, raw `tenantId`, raw queries, or exception messages. Stick to bounded dimensions like `operation=product_get_by_id`, `outcome=success|timeout|throttled|other`.

### 23.2. Histograms and Percentiles

Micrometer registries/exporters require explicit configuration to emit SLO histogram buckets. Wrapping code in a `Timer` alone does not guarantee accurate backend quantiles without proper pipeline config.

### 23.3. Instrument Pool Wait Separately

A repository-level timer includes pool wait whenever driver calls block internally. Pair it with SDK pool telemetry instead of assuming the wrapper measures pure "DB server execution."

### 23.4. `Optional.empty()` Is Not Necessarily an Error

When a missing product is a valid business outcome, track it as `not_found` (a subtype of `success`) where helpful rather than lumping misses into 5xx or infrastructure errors.

### 23.5. Keep Raw Data and Secrets Out of Traces

Keep span attributes limited to operation type, backend, collection, vetted request IDs, and tenant tier—never PII, full documents, or credentials.

## 24. Java: Safe Error Classification Across Checked and Unchecked Exceptions

To handle checked and SDK-specific unchecked exceptions uniformly, classify on `Throwable`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class InstrumentedDbCalls {
    @FunctionalInterface
    public interface DbOperation<T> {
        T execute() throws Exception;
    }

    public static <T> T measure(
            MeterRegistry registry,
            String operationName,
            DbOperation<T> action) throws Exception {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return action.execute();
        } catch (Exception e) {
            outcome = classify(e);
            throw e;
        } finally {
            sample.stop(registry.timer(
                "nosql.operation.duration",
                "operation", operationName,
                "outcome", outcome
            ));
        }
    }

    private static String classify(Throwable error) {
        if (error instanceof java.util.concurrent.TimeoutException) {
            return "timeout";
        }
        // Extend with the actual MongoDB/DynamoDB/Cosmos/etc.
        // SDK exception types and stable low-cardinality categories.
        return "error";
    }
}
~~~

### 24.1. Two Timers Measure Different Latencies

A client-side service timer differs from a DB server profiler. When p99 climbs, compare client timing against server execution time to isolate pool, network, and queuing overhead.

### 24.2. Outcome Categories Need Operational Semantics

Timeout, throttled, business conflict, unauthorized, validation error, and unavailable mean completely different things. Never retry all of them identically.

### 24.3. Instrumentation Has Overhead

Logging or tracing huge payloads per request degrades latency itself; apply sensible sampling and bounded labels so observability never creates a regression.

### 24.4. Measure Async Operations Until Completion

If `DbOperation` returns a `CompletableFuture`, stopping the timer when the future returns measures only dispatch, not execution. Record completion inside callbacks, handling cancellation and failures cleanly.

### 24.5. Track Instrumentation Version Changes

Adding heavy tags or sampling agents can add 10% latency right after release. Log agent/instrumentation changes on incident timelines.

## 25. Traces: Separating Client, Server, and Post-Commit Delays

Sample checkout trace:

~~~text
checkout total                    780 ms
  GET cart                         12 ms
  reserve stock                   450 ms
    pool wait                     300 ms
    DB attempt 1                   90 ms (throttled)
    backoff                        40 ms
    DB attempt 2                   20 ms (commit)
  create Order and outbox          90 ms
  serialize response               20 ms
  other orchestration             208 ms
~~~

Illustrative figures—nested or parallel spans need not sum cleanly to wall-clock total.

### 25.1. Find the Critical Path

If `reserve stock` dominates due to pool wait, inspect concurrency and SDK pooling. If individual DB attempts dominate, inspect queries, partitions, and backend resources.

### 25.2. Retry Spans

One logical DB call may wrap three attempts. Without per-attempt spans, a 900 ms logical call gets mistaken for one slow query when it actually suffered throttling retries and backoff.

### 25.3. Correlation IDs

Link HTTP `requestId`, `commandId`, DB request IDs, outbox `eventId`, and async workflow IDs where permitted—remembering not every ID belongs in every span/log.

### 25.4. Tail Sampling

Rare tail slowdowns escape low random head sampling. Use tail-based sampling or slow-op capture where your stack supports it, balancing overhead and privacy.

### 25.5. Async Completion Differs from HTTP ACK

A `POST` may return 202 in 40 ms while downstream event consumers finish 15 minutes later; stitch flows via correlation/event IDs and track `time_to_final_state` plus backlog depth.

## 26. Symptom: "Cluster-Wide CPU Is Low, Yet p99 Is High"

Never assume "the DB has plenty of headroom." Consider at least eight hypotheses:

1. One shard/partition is hot while others sit idle.
2. Application connection pool slots are exhausted.
3. Cross-region network RTT is high.
4. Request quota / RU throttling is active.
5. Lock/CAS conflicts on a hot aggregate.
6. High disk I/O isolated to a single node.
7. Replica/leader lag or suboptimal read routing.
8. Async client starvation or JVM GC pauses.

### 26.1. Signals of a Hot Partition

Latency, throttling, CPU, or queues localize to one key range or shard. Measure per partition or via controlled hot-key sampling.

### 26.2. Signals of a Pool Bottleneck

DB server request counts look modest while active app connections sit pinned at max, pending acquires climb, and JVM threads block waiting. Bounded pool expansion helps only if the DB still has headroom.

### 26.3. Signals of Network Delays

DB execution stays low while client round-trip times rise alongside RTT, TCP retransmits, or DNS/TLS handshake delays—inspect topology.

### 26.4. Signals of Lock Contention

Burst updates to one entity drive version conflicts, retries, and flat throughput when adding workers. Aggregate boundaries and invariants are the constraint.

### 26.5. Never Pick One Hypothesis Before Checking Data

Examine client/server timings, partition distributions, retry outcomes, capacity limits, and recent changes side by side.

## 27. When CPU Is High Yet Adding CPU Should Not Be Step One

Example:

~~~text
Before:
  GET orders by tenant + status
  examined=100, returned=50

After schema/query change:
  examined=500,000, returned=50
  CPU=95%, disk queue high, p99=1.5s
~~~

### 27.1. "More Work per Request" vs. "More User Demand"

At flat request rates, examined docs jumping 5,000x reflects cost inflation per call. Fix the query or index before permanently scaling hardware.

### 27.2. Temporary CPU Scaling as Mitigation

During a live outage, temporarily adding compute to protect users is valid if safe and within budget—just label it a **mitigation**, not a root-cause fix.

### 27.3. Verify via Work per Result

Compare `docsExamined`, RU, bytes read, and query execution stats before and after on the exact same query shape. Sharp drops in both work done and p99 confirm an index/access-path root cause.

### 27.4. Check Side Effects

Adding indexes raises storage, write cost, and index maintenance. Validate across the full read/write mix rather than one read endpoint.

## 28. When Adding RAM Solves the Issue vs. When It Does Not

### 28.1. When Adding RAM Helps

A healthy working set narrowly exceeds cache size, driving page misses and physical reads; adding RAM restores cache hit ratios cleanly under reasonable access patterns.

### 28.2. When Adding RAM Misses the Root Cause

A query fetches 5 MB unnecessarily instead of 50 KB; documents grow without bound; TTLs are way too short; or one-off full scans lack temporal locality.

### 28.3. Judge by Miss Cost

A 90% cache hit ratio can perform fine when the 10% misses are cheap key lookups; a 99% hit ratio can destroy p99 if the 1% misses run distributed scans. Measure origin QPS and latency directly.

### 28.4. Client Memory Leaks

Unbounded in-process caches trigger JVM GC pauses and eventual OOMs; more RAM merely delays failure. Enforce entry/weight bounds, TTLs, and cleanup of retained references.

### 28.5. Cold vs. Warm Benchmarks

Comparing a cold pre-change cache against a warm post-RAM cache misleads completely. Align dataset size, traffic, and cache warmth in experiments.

## 29. N+1 Queries, Fan-Out, and Pagination

An endpoint fetches 100 Orders and then issues 100 extra DB lookups for Customer/Invoice details:

~~~text
1 query list Orders
100 queries fetch linked details
=> 101 round trips, retries, pool slots.
~~~

### 29.1. Symptoms

DB CPU stays moderate while pool waits and network round trips jump, and API p99 degrades linearly with page size.

### 29.2. Application / Model Causes

Pick right-sized aggregate boundaries, selective denormalization, batch gets, materialized read models, or tighter query shapes—while avoiding cramming unbounded data into single documents.

### 29.3. Fan-Out Tail Amplification

Waiting for the slowest of $N$ parallel reads makes rare per-shard tail spikes happen routinely on wide fan-outs. Track partitions touched per request rather than average CPU alone.

### 29.4. Offset vs. Keyset Pagination

Deep offset pagination scans and discards huge row counts; continuation tokens or keyset queries scale far more cleanly where supported. Avoid arbitrary page-number jumping when engines lack stable offset efficiency.

### 29.5. Result Payload Size

Returning huge nested payloads for simple list views clogs networks and JVM GC. Projecting only required fields cuts load at multiple tiers.

## 30. Tombstones, TTLs, and Data Lifecycle

An events/session table uses short TTLs and heavy writes. After several weeks, historical reads degrade despite modest live row counts.

### 30.1. Why?

Deletion markers/tombstones and pending compaction/cleanup remain physically scanned under storage semantics, forcing every query past huge numbers of dead entries.

### 30.2. Signals

High tombstones scanned, rising compaction debt, elevated disk reads, storage growth, and latency scaling with data age or wide partitions.

### 30.3. Not Just a Disk Shortage

Higher disk IOPS buys temporary relief, yet if write/delete rates keep creating tombstone debt faster than compaction clears it, degradation returns.

### 30.4. Design Options

Use time-bucketed partitions, cap partition width, align retention policies, separate hot/cold tiers, and tune TTL/deletion lifecycles alongside replication/repair constraints.

### 30.5. Expiration Is Not Instant Physical Reclamation

TTL expiration rarely shrinks physical storage bytes immediately. Distinguish logical expiry from physical compaction in telemetry.

## 31. Cache Stampedes Can Masquerade as DB Resource Exhaustion

~~~text
10:00 Redis hot keys expire together.
10:00:01 Thousands API requests miss.
10:00:02 Origin DB requests/s x10.
10:00:03 DB CPU and p99 increase.
10:00:04 Application retries create x2 attempts.
~~~

### 31.1. The Root Can Be TTL Config

The DB really is overloaded, yet synchronized TTL expiration, mass invalidations, or a cache node restart pulled the trigger.

### 31.2. Metrics to Align

Cache hit/miss rates, expired vs. evicted keys, origin QPS, in-flight cache fills, retry amplification, DB saturation metrics, and timeline markers.

### 31.3. Remediation

Add TTL jitter, single-flight request coalescing, bounded origin concurrency, selective prewarming, sensible admission rules, and aligned timeouts. Scaling DB nodes solves only part of the blast.

### 31.4. Cache Lacks Authoritative Truth

A cache miss never proves a record was deleted upstream. Never cache `NOT_FOUND` on origin timeouts/network errors and turn a transient outage into fake data loss.

### 31.5. Freshness vs. Availability

Stale-while-revalidate works well for product catalogs, yet must not serve authorization checks, account balances, or strict reservations unless business rules permit it.

## 32. CDC, Outbox, and Replication: Bottlenecks Downstream of Source

A write API ACKs in 30 ms, yet the search projection lags by 10 minutes.

### 32.1. Where Is the Delay?

Track source commit rates, outbox pending age, CDC reader lag, broker backlogs, consumer apply latency, and index queues—not merely source DB write p99.

### 32.2. Under-Provisioned Consumers

When consumer CPU saturates while batching is sound and partitions are balanced, adding consumer workers helps up to the partition concurrency limit.

### 32.3. Broken Consumer Data Models

When one event causes the consumer to full-scan a collection to update projections, every event carries massive cost. Scaling workers just hammers the sink/origin faster; fix indexing or materialization instead.

### 32.4. Per-Key Ordering Constraints

Consumers cannot freely parallelize events on the same aggregate when reducers rely on strict order. A single hot key creates an architectural ceiling independent of worker count.

### 32.5. Downstream Throttling

When the source is healthy yet the search sink hits throttling, retry storms and backlogs build upstream. Measure every hop instead of calling user-visible staleness `"slow NoSQL source."`

## 33. Error Taxonomy Prevents Wrong Conclusions

| Situation | Meaning | Investigation Direction |
|---|---|---|
| Timeout before send | Pool queue / client deadline | Client concurrency / pooling |
| Timeout after read dispatch | No response within deadline | Network / server / query / retries |
| Throttled / 429 | Quota or admission limit | Partition rates, RU, backoff |
| Connection reset | Network path / connection lifecycle | Pools, network, failover |
| Write conflict / CAS fail | Concurrent update failed predicate | Hot aggregate / invariant, retries |
| Business rejection | Out of stock / invalid transition | Valid domain rejection vs. input bug |
| Not found | Authoritative absence per contract | Key, replica consistency, deletion |
| Out-of-memory | Heap/native/cache/DB OOM | Memory scope, allocations, bounds |
| Unsupported query/schema | Contract, config, or model bug | Do not retry as transient |
| Unknown commit result | ACK lost, commit may have succeeded | Stable `commandId`, reconciliation |

### 33.1. Business Conflicts Are Not Broken Infrastructure

Two concurrent requests reserving the same SKU legitimately produce one commit and one rejection. Never enlarge DB pools endlessly to combat optimistic locking conflicts.

### 33.2. Throttling Differs from 500s

Servers throttle intentionally to stay stable. Clients need bounded backoff and rate limiting—never retry storms labeled `"DB down."`

### 33.3. Unknown Outcomes Do Not Mean Failed Writes

After a write timeout, reconcile the `commandId` or receipt at the source to prevent duplicate application. Telemetry must separate `pending_unknown` from `rolled_back`.

### 33.4. Parse/Schema Mismatches During Rollouts

Older Java readers encountering a new `schemaVersion` fail regardless of abundant CPU/RAM. Fix schema compatibility and rollout sequencing rather than scaling hardware.

### 33.5. Always Preserve Outcome Breakdown

`errors=1000` hides whether 900 were valid business rejections or 900 were infrastructure timeouts. Clean outcome taxonomy drives sound diagnosis.

## 34. Little's Law and Queuing Near Saturation

Under steady state, Little's Law states:

\[
L = \lambda W,
\]

where \(L\) is average work items in the system, \(\lambda\) is steady-state arrival/completion rate, and \(W\) is average residence time.

At 1,000 requests/second with 0.1 s average end-to-end latency:

\[
L \approx 1{,}000 \times 0.1 = 100
\]

concurrent requests reside in the system.

### 34.1. High Concurrency Can Be a Downstream Effect

Higher latency inflates in-flight concurrency even at flat offered RPS. Thread/pool exhaustion often arrives **after** slow queries appear, rather than causing them.

### 34.2. Idealized Queuing Intuition

In an idealized M/M/1 model, expected response time is \(W=1/(\mu-\lambda)\) for \(\lambda<\mu\). As \(\lambda\) nears service rate \(\mu\), \(W\) climbs nonlinearly. Use this strictly for intuition—**not as an exact predictor for sharded NoSQL clusters with retries and replication**.

### 34.3. Why Can Small Load Increases Spike p99?

Near a bottleneck's ceiling, queuing delay swamps service time. Look for queues at CPU, disk, pools, quotas, or hot partitions rather than assuming +10% RPS yields only +10% latency.

### 34.4. Never Plug p99 Into Little's Law Instead of Mean

Little's Law relates averages over consistent boundaries; multiplying p99 × rate misestimates concurrency.

### 34.5. Overload Controls

Bounded queues, rate limits, backpressure, deadlines, and load shedding keep systems stable. Trying to process every attempt during overload can cause *all* requests to time out.

## 35. Hypothesis-Driven Investigation Workflow

A disciplined sequence:

1. **Quantify impact:** affected endpoints, SLOs, tenants, regions, operations.
2. **Pinpoint timeline:** before/after windows, duration, correlated changes.
3. **Break down outcomes:** succeeded, timed out, throttled, business rejected, conflicted.
4. **Compare offered vs. achieved load:** request rate, attempts, retry amplification.
5. **Inspect traces:** critical path, pool wait, network, server execution, async lag.
6. **Inspect client JVMs:** CPU throttling, heap/GC, thread starvation, pool stats.
7. **Inspect server resources:** CPU/IO/memory/network per node, shard, and partition.
8. **Inspect quotas:** RU/RCU/WCU consumption, throttling, per-partition caps.
9. **Inspect query work:** explain plans, scanned vs. returned, bytes, index usage.
10. **Inspect data shape:** record sizes, hot keys, partition sizes, tombstones, schema versions.
11. **Inspect dependencies:** caches, CDC, outbox, search, replicas, external calls.
12. **Form falsifiable hypotheses:** state what each predicts across metrics.
13. **Mitigate safely:** rate limit, roll back bad configs, add temporary headroom if warranted.
14. **Run controlled tests:** staging/canary, single variable, matched baseline.
15. **Verify correctness:** preserve transactions, consistency, idempotency, invariants.
16. **Measure post-fix:** p99, error rates, resource cost, queue/CDC lag, regressions.
17. **Document conclusions:** root cause, contributing factors, evidence, fix, prevention.

### 35.1. Every Hypothesis Must Yield Testable Predictions

Example: "Pool too small." Prediction: pool wait is high while DB has spare headroom, and raising pool size from 32 to 48 on canary cuts p99 up to backend limits. If pool wait is actually near zero, the hypothesis fails falsification.

### 35.2. Avoid "Single-Screenshot Diagnosis"

One snapshot showing 95% CPU at 10:05 never tells you whether CPU climbed before or after retries surged. Synchronize timelines and request breakdowns.

### 35.3. Prioritize Safety During Active Incidents

Rolling back a new query or shedding load protects users before full diagnosis finishes. Never disable consistency guarantees, delete data, or alter live partition policies rashly.

## 36. Hypothesis and Experiment Matrix

| Hypothesis | Evidence to Look For | Safe Experiment |
|---|---|---|
| CPU exhaustion | High run queue / throttling on bottleneck node, higher service time | Measure utilization, test controlled scaling on canary |
| Undersized pool | High pending acquires while DB shows headroom | Bounded pool bump on staging/canary |
| Retry storm | Rising attempts per logical op, cascading throttles/latency | Tighten retry budgets/jitter, measure origin QPS |
| Missing/wrong index | High examined/returned ratio, scans/sorts | Explain and validate index on representative dataset |
| Hot partition key | Per-key/shard skew, localized conflicts/throttles | Hot-key sandbox test, inspect routing distribution |
| TTL/cache stampede | Expiry/miss surge preceding origin QPS spike | Test TTL jitter, single-flight coalescing, bounded prewarm |
| Compaction debt | Sustained high writes, growing compaction backlog & disk latency | Soak test with realistic retention/schema |
| Quota too low | 429s at capacity caps alongside efficient per-query cost | Controlled capacity bump with cost tracking |
| Remote network | Low server exec time alongside high client RTT | Compare same-region vs. cross-region calls |
| Document bloat | Growing payload bytes/allocations, oversized hot docs | Test bounded projections or schema split |
| Slow CDC consumer | Outbox/feed lag while source writes stay fast | Scale/profile consumer in test |
| Consistency cost | Latency tied directly to strong/quorum paths | Check topology/protocol; never silently weaken guarantees |

### 36.1. Never Change Multiple Variables If You Want Root Clarity

Scaling nodes, adding indexes, tweaking TTLs, and enlarging pools simultaneously may restore SLOs while leaving nobody knowing what actually fixed it. Mitigate decisively during outages, then isolate single-variable validation afterward.

### 36.2. Look for Disconfirming Metrics

If disk shortage is suspected yet disk latency stayed flat while pool wait jumped 500 ms, re-weight your hypotheses immediately.

### 36.3. Negative Results Have High Value

When adding RAM fails to move cache miss ratio or p99, you have cleanly ruled out working-set memory pressure under those conditions—not suffered a "failed test."

## 37. Case Study: Slowdown After Adding a Status Filter

The app ships a new endpoint:

~~~text
GET /orders?tenantId=T1&status=OPEN&sort=createdAtDesc
~~~

Previously queries looked up by `orderId`. Post-deploy, p99 jumps, DB CPU hits 95%, and disk reads spike.

### 37.1. Initial Observations

Request RPS stayed flat, yet CPU per request soared; DB profiling reveals hundreds of thousands of scanned records to return 50.

### 37.2. Hypothesis

Existing indexes cover only the primary key, missing the `tenant + status + createdAt` filter and sort path.

### 37.3. Verification

Inspect explain plans, scanned/returned ratios, query shapes, candidate indexes, and read/write overhead on staging with production-like tenant skew and document sizes.

### 37.4. Intervention

Design a fitting compound index, read model, or partition-key path. If the UI only needs recent Orders, build a bounded projection rather than endlessly buying larger vCPUs.

### 37.5. Lesson

Resource saturation is the **measured downstream effect**; the root cause is the **query / access model**.

## 38. Case Study: Low Cluster CPU While a Large Tenant Throttles

A 12-shard SaaS cluster sends 75% of writes from Tenant A, partitioned strictly by `tenantId`.

### 38.1. Symptoms

Tenant A suffers `p99 > 3s` and heavy throttling while smaller tenants run fine. Cluster-average CPU is 25%.

### 38.2. Analysis

Tenant A pins all writes onto one logical/physical partition or narrow keyspace slice, exhausting local capacity while sibling shards idle.

### 38.3. Short-Term Mitigation

Rate limit or batch per tenant, raise local capacity if supported, curb retry storms, and protect noisy-neighbor isolation.

### 38.4. Long-Term Solution

Partition by `(tenantId, entityId)` or bucketed keys aligned with access paths and invariants, or dedicate isolated resources for giant tenants—evaluating migration and secondary-query impact carefully.

### 38.5. Lesson

**Low global utilization never rules out local saturation.** Every capacity measurement needs explicit partitioning granularity.

## 39. Case Study: Connection Pool Making the DB Look Slow

A Java service handles 3,000 concurrent requests. Pool max is 16 connections; server QPS is modest while pool acquisition p99 hits 900 ms.

### 39.1. Initial Assumption

"The database is slow" because repository calls take 1 second.

### 39.2. Better Evidence

Server execution p99 is only 20 ms while pool wait consumes 900 ms; DB CPU sits low.

### 39.3. Intervention

Raise the pool within bounded limits, eliminate N+1 loops, enforce app concurrency budgets, and check `connections per pod × pod count`.

### 39.4. Risk

Blindly setting pool max to 500 across 100 pods floods server connection caps and CPU. Validate with capacity tests and rate limits.

### 39.5. Lesson

Latency timed around a "DB repository call" is not automatically **DB execution time**.

## 40. Case Study: Compaction and Tombstone Accumulation

An event workload with a 7-day TTL and heavy deletes aces a 5-minute load test yet slows down weeks later.

### 40.1. Indicators

Rising compaction debt, disk read/write bytes, and scanned tombstones; read p99 degrades as partitions age.

### 40.2. Do Not Mistake This for Traffic Spikes

Request RPS stayed flat; work per request grew due to dataset aging and accumulated storage debt.

### 40.3. Fix

Adjust time-bucket partition widths, TTL/delete strategies, vendor-specific compaction settings, and retention—pairing temporary disk IOPS scaling if needed.

### 40.4. Re-Benchmark Properly

Run soak tests against an **aged, fragmented dataset**, not only freshly seeded tables.

### 40.5. Lesson

Short benchmarks on fresh data miss NoSQL storage lifecycles completely.

## 41. Case Study: Redis TTL Wave Overloading the Origin NoSQL Store

Redis is preloaded in bulk with a 5-minute TTL. On minute five, 90% of hot keys expire together.

### 41.1. Symptoms

Redis expired keys/s and misses spike first, followed by a 10x origin QPS jump, DB CPU saturation, and timeouts.

### 41.2. False Hypothesis

"The database lacks CPU—we need 10x compute."

### 41.3. Primary Root Cause

Synchronized TTL expiration triggering a cache stampede, amplified further by Java retries.

### 41.4. Fix

Add TTL jitter, single-flight coalescing, bounded origin concurrency, selective prewarming, policy-approved stale fallbacks, and sensible origin headroom for normal miss bursts.

### 41.5. Lesson

A backend resource can genuinely overload because **an upstream config defect** manufactured artificial load spikes.

## 42. Minimum Diagnostic Dashboard for NoSQL

| Group | Dashboard / Metrics |
|---|---|
| User-facing | RPS, 4xx/5xx, timeouts, p50/p95/p99, business success |
| Client SDK | Pool wait/active, in-flight, retries, connection errors |
| JVM | CPU/throttling, heap/non-heap, GC pauses, executor queues |
| Database nodes | CPU, memory, IOPS, bytes read/write, disk/network latency |
| Partition/shard | Hot keys, requests/partition, per-shard saturation |
| Managed quota | Consumed RU/RCU/WCU, throttles, provisioned/autoscale caps |
| Query | Slow query rate, examined/returned, index usage, fan-out |
| Storage lifecycle | Compaction debt, tombstones, TTL expirations, cache hits/misses |
| Replication | Replica lag, quorum failures, failover events |
| Cache | Evictions, expirations, hit ratio, fill concurrency |
| Async | Outbox backlog, CDC lag, consumer delay, DLQ counts |
| Correctness | Version conflicts, idempotency hits, lost updates, stale reads |
| Cost | RUs, IOPS, storage growth, network egress per successful op |

### 42.1. Link Layers Visually

Show cache misses right beside origin QPS and DB p99; place retries alongside throttling. Fragmenting charts across separate dashboards hides causal timelines.

### 42.2. Keep Units Crystal Clear

Bytes/s differs from requests/s, CPU core-seconds differ from percent, ms differs from µs, and RU/s differs from RUs per query. Bad unit labels produce wrong conclusions.

### 42.3. Histograms and Sample Counts

Percentiles over tiny sample volumes are noisy. Display sample counts alongside bucketed histogram methodology.

### 42.4. Alert on SLO and Saturation Impact

Higher eviction rates alone do not always make an incident. Page when they trigger origin latency, throttling, or data staleness.

### 42.5. Prevent Cardinality Explosions

Never tag `orderId`, `sku`, or raw `tenantId` onto time-series metrics; use traces or authorized sampled logs to pinpoint hot identities.

## 43. Experiments Distinguishing Resource Exhaustion from Model Mismatches

### 43.1. Hold Workload Constant, Vary Resources

Test A: fix dataset and query mix while varying CPU/RAM/I/O capacity. If latency drops proportionally as the bottleneck unblocks, capacity is a real factor.

### 43.2. Hold Resources Constant, Vary Access Path

Test B: fix traffic and hardware while swapping index/query plans; track `examined/returned`, RU/IO, p99, and write overhead. Dramatic work-per-request reductions point to query/model design.

### 43.3. Hold Backend Constant, Vary Pool Settings

Test C: sweep 16/32/64 client connections under bounded app concurrency, watching pool wait, backend CPU, and p99 to find where pooling helps without flooding the server.

### 43.4. Test Skew

Test D: uniform keys vs. 1% hot keys at identical total RPS. Early collapse under skew reveals partition, lock, or single-aggregate bottlenecks.

### 43.5. Run Long Enough

Compaction/TTL debt and autoscaling lag behind bursts. Run step, ramp, and soak tests with realistic datasets; report repeatability, offered vs. achieved throughput, and fault behavior.

## 44. Using Metrics to Separate the Three Categories

Sample experimental readings:

| Case | Bottleneck Shard CPU | Scanned/Returned | Pool Wait | p99 | Likely Interpretation |
|---|---:|---:|---:|---:|---|
| A | 99% | 1.02 | 3 ms | 700 ms | Capacity exhaustion likely |
| B | 97% | 20,000 | 4 ms | 1,500 ms | Query/index causing wasted work |
| C | 35% | 1.01 | 850 ms | 950 ms | Client pool / config constraint |
| D | Cluster 30%, one partition hot | 1.04 | 8 ms | 1,200 ms | Data partition skew |

**Numbers above are illustrative synthetic data**, not real benchmarks from a specific engine.

### 44.1. Confirming True Capacity Exhaustion

When queries are efficient, traffic is high, a specific resource saturates, and scaling restores SLOs under the same consistency contract, capacity expansion is well-founded.

### 44.2. Confirming Configuration Defects

When servers have headroom yet pool waits, timeout ladders, retry policies, or routing introduce delay, tune configuration and confirm the correlation resolves.

### 44.3. Confirming Data-Model Defects

When work per result explodes or hot partitions/aggregates contend, fix keys, indexes, documents, or aggregation flows. Scaling hardware only buys costly time.

### 44.4. Combined Causal Chains Are the Norm

Frequently a bad scan → I/O saturation → timeouts → retries → pool exhaustion. Document the **causal chain** rather than forcing everything under one label.

## 45. Concise Evidence-Backed Incident Report Template

~~~yaml
incident:
  id: "nosql-p99-incident-example"
  scope: "GET /orders by tenant/status"
  start: "2026-11-14T10:00:00Z"
  impactedTenantTier: "shared-high-volume"

impact:
  p99BeforeMs: 100
  p99DuringMs: 1700
  timeoutRate: "8%"
  businessInvariantViolations: 0

observations:
  requestRateChange: "none significant"
  clientPoolWait: "normal"
  databaseCpu: "high on two shards"
  docsExaminedPerResult: "increased dramatically"
  diskReadBytes: "increased"
  latestChange: "new filter/sort query"

hypotheses:
  - "Query not using suitable index"
  - "Insufficient disk IOPS"
  - "Hot tenant partition"

mitigation:
  action: "disable costly query path behind feature flag"
  result: "p99 recovered"

rootCause:
  type: "data-model/access-path mismatch"
  evidence: "execution plan and scanned/returned"

followUp:
  - "evaluate index/read-model design"
  - "test with representative tenant distribution"
  - "add query work-per-result alert"
  - "validate write/index maintenance cost"
~~~

This template is not proof of a real incident. Populate every field with verified logs, traces, and timestamps for real postmortems.

## 46. Common Misconceptions That Cause Bad Fixes

### "CPU is high, so just add CPU"

Insufficient. High CPU frequently reflects scans, retry storms, GC pressure, or indexing overhead.

### "Cluster-average CPU is low, so resources aren't scarce"

False. One partition, primary shard, disk volume, or quota can easily saturate alone.

### "CPU isn't 100%, so the DB isn't saturated"

False. I/O, locks, per-partition quotas, and network links bottle up long before 100% CPU.

### "A full pool proves the pool size is wrong"

No. Slow DB queries pin connections longer, exhausting the pool as a symptom.

### "Bigger pools always make things faster"

No. Oversized pools overload backends and increase timeouts.

### "Retries improve reliability, so keep retrying"

False. Unbounded retries amplify offered load and risk duplicate side effects when outcomes are unknown.

### "429 means the database is fatally broken"

Not necessarily. It signals quota admission control and requires classification, backoff, and capacity/query review.

### "Returning 50 rows means only 50 rows were read"

False. Filter scans can inspect millions of rows before returning 50.

### "Having an index means queries definitely use it"

No. Verify query shapes and actual execution plans.

### "Adding RAM fixes every scan"

No. Scanning massive row counts still burns CPU, networks, RUs, and lock/latch time.

### "NoSQL is schemaless, so you can't have data-model bugs"

False. Partition keys, access patterns, document boundaries, and consistency contracts form your operational schema.

### "High-cardinality partition keys are always safe"

No. Check request-rate skew, hot keys, and query locality.

### "No deployments means no regressions"

No. Data growth, tombstone buildup, tenant mix shifts, and cold caches trigger regressions without deploys.

### "Repository method latency equals DB execution"

No. It wraps pool waits, retries, network RTT, and object mapping.

### "Write timeouts mean the write aborted"

No. Reconcile via stable `commandId` and authoritative state.

### "Stale reads mean poor database performance"

Not necessarily. Consistency models, replica lag, or cache invalidation may explain them.

### "Compaction debt is just a simple disk shortage"

It can stem directly from TTL, delete patterns, and data lifecycle design.

### "Adding shards automatically cures a hot item"

Not when one logical aggregate still takes all writes requiring single-item atomicity.

### "One improved post-fix p99 proves the fix worked"

No. Verify under matched workloads, multiple trials, invariants, and total resource cost.

### "A basic CRUD benchmark tests the whole workflow"

No. Real checkout includes CAS, outbox, CDC, retries, and downstream projections.

### "Higher throughput alone is always good"

Not if p99, error rates, cost, or correctness degrade.

## 47. Pre-Change Production Diagnostic Checklist

1. Documented **user-facing symptoms** and SLO breaches?
2. Separated **reads, writes, scans, and transactions**?
3. Broken down by **tenant, partition, shard, and region**?
4. Aligned **deploy and data-change timelines**?
5. Compared **offered vs. achieved requests**?
6. Checked **retry amplification** and throttling rates?
7. Captured **pool wait, network, execution, and serialization** in traces?
8. Checked **JVM GC, container CPU throttling, and thread starvation**?
9. Measured resource saturation at the **exact node/key scope**?
10. Inspected query plans for **scan/examined/returned** ratios?
11. Reviewed **index, filter, and sort access paths**?
12. Checked for **hot partitions and aggregate conflicts**?
13. Checked dataset health for **oversized documents, tombstones, and growth**?
14. Checked for **cache expiry or stampede** preceding the spike?
15. Checked **CDC/outbox/replica lag** and async backlogs?
16. Verified **timeout, retry, and deadline** hierarchies make sense?
17. Checked whether **read/write consistency or durability** shifted?
18. Stated a hypothesis with **falsifiable predictions**?
19. Confirmed mitigations preserve **data integrity**?
20. Designed experiments with **matched baselines, single variables, and realistic data**?
21. Verified post-fix **p99, error rates, resource utilization, and cost**?
22. Verified **business outcomes** and zero lost updates?
23. Prepared clean **rollback / roll-forward** plans?
24. Clearly separated **root cause vs. contributing factors**?

## 48. Practice Exercises

### Exercise 1 — Low Cluster-Wide CPU

A four-shard cluster shows CPUs of 98%, 20%, 25%, and 17%, while p99 spikes for Tenant A. Explain why cluster average CPU does not rule out capacity saturation and list metrics to check.

### Exercise 2 — Pool Wait

A Java `getOrder()` call takes 1 second: 900 ms waiting on connection acquisition and 20 ms executing on the DB. State a hypothesis, metrics to gather, and a bounded remediation.

### Exercise 3 — Index Scan

A query returns 100 records after scanning 5 million documents. Explain why an index or read model beats adding CPU, and describe how to verify with `explain`.

### Exercise 4 — Write-Heavy CPU

DB CPU hits 95% and throughput stalls even after throttling ingress slightly. Distinguish true CPU scarcity, compaction debt, and retry storms using time-series metrics.

### Exercise 5 — Memory Pressure

RSS sits at 90% of RAM while cache hits stay high with zero swap or evictions. Is that sufficient proof of RAM exhaustion? List missing observations.

### Exercise 6 — JVM GC

DB nodes stay healthy while API p99 climbs alongside GC pauses and allocations. Outline how to inspect document sizes, serialization, in-process caches, and thread dumps.

### Exercise 7 — Disk at 100%

Disk utilization hits 100% right after deploying a status-filter query where examined/returned jumped 100x. Analyze the root cause vs. mitigation.

### Exercise 8 — LSM Compaction

A workload runs briskly for 10 minutes yet degrades after 4 hours. Design a soak test and list compaction-debt/tombstone metrics to monitor.

### Exercise 9 — Managed RU Throttling

Cosmos DB emits frequent 429s with no server CPU exposed. How should you track request charges, RU budgets, partition skew, and backoff?

### Exercise 10 — DynamoDB `Scan`

A Lambda runs `Scan` + `FilterExpression` returning 10 items while reading huge item volumes. Explain why raising RCUs fails to cure the root flaw.

### Exercise 11 — MongoDB `explain`

Write a query filtering `tenantId, status` sorted by `createdAt DESC`, attach `.explain("executionStats")`, and list the metrics and candidate index to inspect.

### Exercise 12 — Cassandra Tombstones

A heavily TTL-ed session table holds few live rows yet reads crawl. List tombstone, compaction, and schema telemetry to gather.

### Exercise 13 — Partition Key

One tenant drives 70% of writes when partitioned solely by `tenantId`. Analyze the hot partition, key redesign options, and query/transaction trade-offs.

### Exercise 14 — Hot Aggregate

One `InventoryItem` handles thousands of conditional decrements/sec. Why will adding shards fail to resolve it? Propose authority/escrow designs if applicable.

### Exercise 15 — Timeout Ladder

Gateway timeout 2s, service timeout 5s, SDK attempt 3s × 3 retries. Spot the contradiction and design a coherent deadline budget.

### Exercise 16 — Retry Amplification

10,000 logical operations yield 30,000 attempts. Compute the amplification factor and explain why retries intensify throttling.

### Exercise 17 — Unknown Commit

An Order write times out after committing on the server, and the service retries with a fresh `commandId`. Explain duplicate risks and design a reconciliation flow.

### Exercise 18 — Replica Lag

Read replicas return fast, yet users miss their just-committed updates. Is this CPU scarcity or a consistency mismatch? Design a read-your-writes validation test.

### Exercise 19 — Network

DB execution p99 is 10 ms while client p99 hits 250 ms over a cross-region link. Outline measurements for RTT, TLS, retransmits, and topology.

### Exercise 20 — N+1 Queries

Listing 100 Orders generates 101 DB round trips. Propose batching, read models, or projections, and list before/after pool-wait and RTT checks.

### Exercise 21 — Fan-Out

An API fires 32 parallel shard reads and waits for all. Why can tail amplification hurt p99 even when each single shard's p99 looks low?

### Exercise 22 — Cache Stampede

Redis hot keys expire together, origin QPS jumps 10x, and DB CPU spikes. Construct a causal timeline pointing to TTL/caching, plus jitter and coalescing fixes.

### Exercise 23 — Redis Hot Commands

A command touching a massive key lands in `SLOWLOG`. Why won't bumping Redis `maxmemory` necessarily cut latency? Propose key/data-model fixes.

### Exercise 24 — CDC Backlog

Source commits stay fast, outbox oldest age climbs, and the sink consumer hits 100% CPU. Distinguish under-provisioned consumer workers from an unindexed projection query.

### Exercise 25 — Tenant Fairness

A burst from Tenant A degrades Tenant B's p99. Design a noisy-neighbor test and per-tier QoS/throttling metrics.

### Exercise 26 — CPU Throttling

Pod CPU limit is low while the host VM has idle cores. Distinguish pod throttling from DB CPU exhaustion using throttled-period metrics, JVM telemetry, and node utilization.

### Exercise 27 — Java Micrometer

Create a Timer for `getProduct` classifying outcomes (`success`, `timeout`, `throttled`, `other`), pick low-cardinality labels, and explain why `productId` must stay out.

### Exercise 28 — Tracing

Design a trace separating HTTP, pool wait, SDK attempts, DB execution, JSON serialization, and async completion. Why don't nested span durations simply sum to end-to-end latency?

### Exercise 29 — Pool Experiment

Holding workload and backend fixed, test pools of 16, 32, and 64 connections. List metrics confirming whether enlarging the pool helps or overloads the server.

### Exercise 30 — Index Experiment

Holding hardware and traffic fixed, compare query plans before and after adding an index. Measure scanned/returned ratios, read p99, write amplification, and storage cost.

### Exercise 31 — Capacity vs. Query Model

System A shows 99% CPU with `scanned/returned = 1.05`; System B shows 99% CPU with `scanned/returned = 20,000`. Prioritize remediation for each and state how to verify.

### Exercise 32 — Schema Regression

After a rolling deploy, older Java readers crash on a newly added enum value. CPU/RAM look normal while 5xx spikes. Which category is this, and what compatibility strategy fixes it?

### Exercise 33 — NoSQL Write Consistency

A team proposes dropping from durable majority writes to local memory ACKs to lower p99. Explain why this is not an equivalent optimization when durability is required.

### Exercise 34 — Incident Report

Construct a pre/post-release timeline covering rising p99, a broken query plan, growing disk queues, and timeout retries. Write a report separating root cause, contributing factors, mitigation, and long-term fix.

### Exercise 35 — Soak Benchmark

Design a 6-hour soak test for a multi-tenant system with TTLs, CDC, backups, and hot keys—specifying dataset aging, offered rates, telemetry, fault rules, and correctness gates.

### Exercise 36 — Synthesis Scenario

A system shows `GET /orders` p99 = 2s, cluster-average CPU = 35%, one shard CPU = 98%, rising Redis misses, client attempts/request = 3, and `scanned/returned = 10,000`. Construct at least three plausible causal chains, falsifying metrics for each, and a mitigation plan preserving correctness.

---

**Conclusion:** NoSQL diagnosis must go far beyond asking "do we need more CPU or RAM?" **Resource exhaustion** is a measurable capacity deficit in CPU, disk, network, memory, pools, or quotas—yet it is often a **consequence** of retries, table scans, hot partitions, or unaddressed data lifecycles. **Configuration errors** reveal themselves via pool queues, misaligned timeouts/deadlines, routing rules, cache TTLs, quotas, or consistency choices. **Data-model mismatches** surface when partition keys, aggregate boundaries, indexes/query shapes, bloated documents, or TTL/tombstones clash with real access patterns. Start from **user impact and SLOs**, split client/server/async latency, pair RED and USE at the exact bottleneck scope, inspect **work per request** and key skew, formulate **falsifiable hypotheses**, and validate post-change telemetry while upholding **correctness, durability, and business invariants**. The goal is never merely a prettier CPU graph—it is keeping the system accurate, resilient, and cost-controlled.
