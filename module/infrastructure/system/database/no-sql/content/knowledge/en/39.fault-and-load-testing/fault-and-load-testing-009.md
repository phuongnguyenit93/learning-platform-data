# Measuring Load During Rebalance, Index Builds, or Topology Changes

A six-node NoSQL cluster serves 18,000 requests/second with read p99 under 80 ms and write p99 under 120 ms. The operations team adds two nodes to prepare for a major campaign while simultaneously kicking off a new index build. As data streams from existing nodes to new nodes, read p99 jumps to 700 ms, several partitions experience throttling, CDC consumers fall behind, and free disk space on source nodes drops rapidly due to compaction. Meanwhile, the overall dashboard still displays average CPU at 45% and throughput near normal. Looking only at CPU and successful request counts, the team might declare the change "zero user impact," even as a slice of users time out and the data recovery window risks expiring.

**Measuring load during topology changes** differs from running a CRUD benchmark on a steady cluster. The system must serve business traffic **concurrently** with heavy background work: streaming shards/replicas, building indexes, merging segments, writing SSTables, migrating hash slots, electing leaders, catching up sync, or updating routing metadata. All of these compete for CPU, RAM, network bandwidth, IOPS, caches, transaction capacity, and the headroom required to survive an extra fault.

In the **Fault and Load Testing** chapter of the **NoSQL Database** module, this lesson shows how to build tests that answer four questions:

1. **Impact:** During a rebalance, index build, or topology change, how much do p95/p99, throughput, errors, and business correctness shift?
2. **Safety:** Can the cluster still tolerate an extra node/zone failure while preserving acknowledged writes, replication/CDC windows, and disk headroom?
3. **Speed:** How long do data movement/index builds take to finish, and how long until the system returns to normal steady state?
4. **Operational decisions:** At what load should you proceed, throttle down, pause, or roll back/roll forward a change?

> **Principle:** Never judge a change solely by "the new node came up" or "the index finished building." Tests must keep a representative workload running across **baseline → transition → catch-up → settled state**, observing tail latency, errors, background lag, per-node/per-tenant skew, resource cost, and result correctness.

## 1. Three Types of Changes to Distinguish

| Activity | Typical Background Work | Primary Risks Under Load |
|---|---|---|
| **Rebalance** | Moving shards/partitions/replicas, streaming data, updating routing | I/O and network contention, new hotspots, shrinking headroom |
| **Index build** | Scanning source, sorting/mapping keys, writing index segments, catching up writes | Higher CPU/IO/disk use, write amplification, query-plan shifts |
| **Topology change** | Adding/removing nodes, replica-set reconfiguration, failover, zone/region shifts | Leader elections, quorum/availability dips, stale routes, replica lag |
| **Reshard/repartition** | Migrating data to a new shard key or partition layout | Backfill/CDC lag, version conflicts, scatter-gather queries |
| **Rolling-restart upgrade** | Restarting nodes one by one and catching up replicas | N−1 capacity, cold caches, mixed-version behavior |
| **Managed NoSQL scaling** | Provider splits/moves partitions or adjusts throughput | Throttling, quotas, transient routing shifts |

### 1.1. Rebalancing Moves Placement, Not Necessarily Keys

A shard may move from node A to node B while logical keys stay untouched. Changing a shard key or bucketing scheme is a broader migration; tests must cover access patterns and correctness as well.

### 1.2. Index Builds Run in the Background Yet Still Impact Foreground Traffic

An index build labeled "online" does not mean **zero resource consumption, zero locks at every phase, or zero tail-latency impact**. Exact semantics depend on product, version, and topology.

### 1.3. Topology Changes Can Cause Brief Yet Critical Disruptions

A leader or route switch may last only a few seconds, yet p99/p99.9 and timeout rates expose it sharply. Five-minute average charts smooth the spike right out.

### 1.4. One Change Can Trigger Others

Adding a node can trigger rebalancing, replica bootstrapping, cache warm-up, and index catch-up. Record the exact **timeline of each event** to explain observed metrics.

## 2. Steady-State Benchmarks Differ from Load Tests During Changes

Standard CRUD benchmarks measure speed while data placement, caches, indexes, and leaders stay relatively static. Load testing during topology changes introduces finite-duration background work whose resource profile evolves over time.

~~~mermaid
flowchart LR
    PRE["Steady baseline"] --> START["Start change"]
    START --> MOVE["Data/index movement"]
    MOVE --> CATCH["Replication/CDC catch-up"]
    CATCH --> SETTLE["Compaction/cache settling"]
    SETTLE --> POST["Post-change steady state"]
~~~

### 2.1. Never Compare Only Before and After Snapshots

If baseline p99=70 ms and post-rebalance p99=60 ms, that says nothing about the 40 minutes in between when p99 hit 900 ms. Measure the entire transition window.

### 2.2. Do Not Measure Migration Duration Alone

A rebalance finishing in 12 minutes with 10% foreground timeouts can be far worse than a 25-minute rebalance holding steady latency. Migration duration and user impact are two distinct objectives.

### 2.3. Include a Post-Change Settling Phase

The orchestration tool may report migration complete while compaction, cache misses, index catch-up, or replication lag stay elevated. Define post-change steady state via metrics, not just job exit status.

### 2.4. Keep Comparison Conditions Identical

If one day's test holds 50 GB and another holds 1 TB—or read/write ratios shift—you cannot attribute differences solely to the topology change.

## 3. Start by Defining SLOs and Targets

Example for an Orders API:

~~~text
At representative peak workload:
    GET /orders/{id}    p99 <= 150 ms
    POST /orders        p99 <= 250 ms
    Error rate          <= 0.5%
    Critical write availability >= agreed SLO

During topology operation:
    No lost acknowledged writes
    No cross-tenant data exposure
    No unbounded CDC lag
    No node below safe disk reserve
    Finish within approved maintenance budget
~~~

These numbers are **illustrative**, not universal defaults for every NoSQL engine.

### 3.1. Business API SLOs Outweigh Raw DB Ops/s

One API request may execute multiple queries, index lookups, or transactions. Measure client-visible end-to-end latency and business success while capturing DB command latency in parallel to isolate bottlenecks.

### 3.2. Pick Percentiles Matching Sensitivity

Use p50 for typical behavior, p95/p99 for the tail, and p99.9 when sample sizes suffice and the service requires it. If a small cohort of tenants suffers errors, global percentiles can mask them.

### 3.3. Correctness Constraints

If you boost throughput by weakening write concern/quorum or skipping transaction checks, the comparison no longer tests the same durability contract. Load tests must never silently change result semantics.

### 3.4. Set Abort Criteria Before Starting

For instance, if write errors breach a window threshold, free disk bytes drop below compaction reserve, or CDC lag approaches history retention, throttle or pause background work. Thresholds must be owner-approved and fit the topology.

## 4. Core Quantities to Measure

| Group | Typical Metrics | Questions |
|---|---|---|
| Foreground throughput | Accepted/attempted/succeeded requests/s | Is real load being served? |
| Latency | p50/p95/p99/p99.9 per API/operation | Who is affected? |
| Errors | Timeouts, 429s, 5xx, version conflicts, unavailable | Which error classes occur? |
| Queues | Pending requests, thread pools, SDK pool wait | Are queues hiding backlogs? |
| CPU/RAM | Per-node usage, GC, heap, page cache | Is there contention? |
| Disk | IOPS, bandwidth, latency, queue depth, free bytes | Are scans/indexes/compaction choking I/O? |
| Network | Inter-node throughput, retransmits, link saturation | Is streaming starving client traffic? |
| Replication | Replica lag, sync state, quorum health | Is availability or history at risk? |
| CDC | Oldest unprocessed age, available history horizon | Can consumers still catch up? |
| Migration | Bytes/tasks moved, remaining, retries, elapsed | What progress has been made? |
| Index | Build phase, pending data, index lag, size | Is the index usable yet? |
| Data correctness | Lost ACKed writes, stale reads, duplicate IDs | Is business state accurate? |
| Topology | Owner map, leaders, shards/node, zone placement | Are routing and balance sound? |
| Cost | RU/RCU/WCU, node-hours, egress/storage | Is the change worth the cost? |

### 4.1. Never Rely Solely on Cluster Averages

45% average CPU can hide one node at 98% and others at 35%. That hot node dictates p99 for every user whose shard lives there.

### 4.2. Measure per Tenant, Shard, and Operation

Add bounded dimensions without exploding metric cardinality. A whale tenant may suffer throttling exclusively while its partition is migrating.

### 4.3. Measure Read and Write Performance Separately

An index build often raises write/IO load while accelerating reads afterward; averaging reads and writes hides the tradeoff.

### 4.4. Measure Expected Business Rejections Properly

An expected CAS conflict differs from a timeout, quorum loss, or duplicate order. Never lump every non-200 status into "DB failure."

## 5. Standardizing a Representative Workload

A realistic workload is never 100% get-by-ID:

~~~text
60% point reads:
    get order by tenant + orderId
20% bounded range queries:
    list latest orders by tenant
15% writes:
    create/update order, conditional version
 5% transactions / counter / outbox:
    reserve inventory or confirm booking
~~~

### 5.1. Data Distribution Comes First

10 million uniformly distributed IDs versus 10 million IDs with Zipf/hot-tenant skew yield completely different profiles. Model tenant size skew, hot keys, cold keys, and large documents.

### 5.2. Payload Sizes

Mirror document size distributions: small 1–4 KB summaries, large nested documents, batch writes, and multi-row query results. Larger payloads stress network and disk.

### 5.3. Hot and Cold Caches

Benchmarks hitting only a tiny key working set stay entirely in RAM, hiding disk and index-build pressure. Choose a working set with production-like hot/cold ratios.

### 5.4. Conditional Writes

Generate realistic contention on shared entities if production uses optimistic concurrency. Insert-only tests on random IDs never expose version conflicts or hotspots.

### 5.5. Application Background Batches

Beyond API traffic, include CDC consumers, scheduled TTL scans, reporting queries, or backup uploads if they typically overlap maintenance windows.

## 6. Initial Data Volume Must Be Meaningful

### 6.1. Datasets That Are Too Small

Building an index over 10,000 records finishes in seconds and misses disk spills, cross-shard streaming, cache evictions, and merge backlogs that emerge at 1 billion records.

### 6.2. Match Both Scale and Shape

Model partition counts, documents/partition, existing indexes, tombstones, TTLs, array lengths, and hot-tenant distributions—not just raw gigabytes.

### 6.3. Realistic Schema and Existing Indexes

Testing a new index on a table stripped of existing indexes or with different compression settings misestimates write amplification.

### 6.4. Sensitive Data

Never copy raw production PII into lightly controlled load environments. Use policy-compliant synthetic or anonymized datasets preserving key statistical shapes.

### 6.5. Reproducible Restore Baseline

Before running destructive topology faults in test environments, ensure you can reset dataset and topology cleanly so runs remain comparable.

## 7. Open-Loop vs. Closed-Loop Load Generation

The two pacing models change how p99 looks under slowdown.

### 7.1. Closed-Loop

Each virtual user sends one request, waits for the response, then sends the next. When the server slows down, request rate drops naturally, showing lower throughput yet making p99 look "less bad."

### 7.2. Open-Loop

Arrivals follow a target schedule/rate independent of response times (within generator capacity). When the server overloads, queues and latency grow visibly.

### 7.3. Coordinated Omission

If a generator pauses sending while waiting on a slow response, requests that should have arrived during that pause disappear from measurements, underestimating tail latency. Pick an arrival model and measurement strategy intentionally.

### 7.4. Saturation of the Load Generator Itself

If the generator exhausts CPU or network, observed RPS diverges from intended RPS. Track scheduled vs. attempted vs. succeeded rates, generator resources, and client-side queues.

### 7.5. Test Both When Useful

Closed-loop models interactive users with think time; open-loop exposes overload and queue buildup. Define comparison conditions explicitly.

## 8. Phased Test Methodology

~~~mermaid
flowchart TD
    SET["Setup: same data/config"] --> WARM["Warmup"]
    WARM --> BASE["Baseline load"]
    BASE --> TRIG["Trigger index/rebalance/topology event"]
    TRIG --> DUR["Measure while change is running"]
    DUR --> CATCH["Catch-up and settling"]
    CATCH --> POST["Post-change steady load"]
    POST --> VERIFY["Correctness, SLO, cost review"]
~~~

### 8.1. Warm-Up

Warm JITs, connection pools, and caches under defined rules. Do not warm up so long that a small dataset sits 100% in memory if production does not.

### 8.2. Baseline

Run long enough to capture reliable p99 distributions and natural background activity. Record cluster config, dataset, code version, and timestamps.

### 8.3. Timestamped Trigger

Record the start timestamp of the index build or rebalance, API request/command ID, topology state, and job version. Annotate the event on latency time-series charts.

### 8.4. During

Sample at short intervals (e.g., 5–15 seconds for aggregated counters—not necessarily scraping everything every second), tracking progress and the worst tail windows.

### 8.5. Catch-Up

Transition to "settled" only after replication/CDC lag, index status, compaction backlog, cache hit rate, and error rates return inside guardrails—not merely when the job reports finished.

### 8.6. Post-Change

Re-run at the exact same arrival rate, query mix, and data distribution to weigh gains vs. costs. Run a separate higher-load test if the expanded cluster adds capacity.

## 9. Designing the Experiment Matrix

| Run | Traffic | Background Activity | Failure Mode | Objective |
|---|---|---|---|---|
| B0 | Normal peak | None | None | Baseline |
| B1 | 1.5× peak | None | None | Baseline headroom |
| R1 | Normal peak | Add node + rebalance | None | Normal impact |
| R2 | 1.5× peak | Rebalance | None | Peak contention |
| R3 | Normal peak | Rebalance | Node lag/retries | Resilience under fault |
| I1 | Normal peak | Create index | None | Build impact |
| I2 | Mixed heavy writes | Create index | Throttle | Index catch-up |
| T1 | Normal peak | Rolling node restart | Election | Availability |
| T2 | Normal peak | Node removal | N−1 capacity | Quorum/headroom |
| C1 | Normal peak | Rebalance + index build | None | Realistic schedule overlap |

### 9.1. Change One Variable at a Time

To isolate the impact of rebalancing versus an index build, never launch both in the first run. Test overlap later if production schedules may collide.

### 9.2. Repeat Runs

Single runs suffer noise from cloud neighbors, cache state, or GC. Repeat under matching conditions and compare distributions and deltas.

### 9.3. Counterbalance Run Order When Relevant

If whichever test runs second enjoys a warmer cache, results suffer order bias. Reset deterministically or counterbalance order across runs.

### 9.4. Never Reuse a Mutated Cluster as the Old Baseline

After an index build or topology change, cluster state differs. Snapshot/restore/reset cleanly between configurations, or document differences explicitly.

## 10. Defining Timelines and Milestones

A rebalance test should log:

~~~text
T0: baseline steady
T1: node added / rebalance requested
T2: first data movement begins
T3: maximum source/target IO
T4: last shard moved
T5: replica/CDC lag returns within target
T6: compaction and cache stabilize
T7: post-change SLO observed
~~~

### 10.1. Completion Time Has Multiple Meanings

`T4-T1` is orchestration/movement time, while `T7-T1` is time to full operational recovery. Both matter.

### 10.2. Quantify "Fewer Errors"

Instead of saying "a few timeouts happened," report counts per window, percentage of attempted traffic, affected tenants/operations, and total SLO violation duration.

### 10.3. Annotate Events Carefully

Without markers for index build phases or routing shifts, it is hard to tell a compaction-driven p99 spike from an unrelated app burst.

## 11. Throughput, Latency, and Queueing

A system has service capacity rate \(\mu\) and arrival rate \(\lambda\). When arrival rate exceeds available capacity over a sustained period, backlogs grow:

\[
\Delta Q / \Delta t \approx \lambda-\mu,\quad\text{when }\lambda>\mu.
\]

### 11.1. Example

Before rebalance, the cluster serves 15,000 requests/s; during rebalance, sustainable capacity drops to 12,000 requests/s. If arrivals stay at 15,000/s, the idealized backlog grows by 3,000 requests per second unless rejected or shed.

### 11.2. Little's Law in Steady State

\[
L \approx \lambda W
\]

where \(L\) is mean requests in the system, \(\lambda\) is balanced completion/arrival throughput, and \(W\) is mean latency. Never apply it mechanically while queues grow unboundedly or the system is unstable.

### 11.3. Background Work Eats Into Foreground Capacity

Migration lowers \(\mu\) via I/O contention, not because clients increased \(\lambda\). Hold arrival rate constant when comparing.

### 11.4. Throttling Is a Protective Mechanism

429/overload rejections can keep tail latency flat for admitted requests while reducing success rate. Measure both rejected requests and retry load—not just latency of successes.

## 12. Percentiles Can Be Misinterpreted

Suppose 99% of requests take 20 ms and 1% take 2 seconds. Mean latency looks fine, yet 1% of user requests suffer badly.

### 12.1. Never Average Per-Node p99s

Service-wide p99 is not the arithmetic mean of p99 on nodes A, B, and C. Merge raw latency histograms/distributions with proper weighting.

### 12.2. Inspect Multiple Window Sizes

A 5-minute chart masks a 10-second failover where 80% of requests timed out. Annotate events and keep aggregation windows short enough to see spikes.

### 12.3. Split Errors from Successes

Computing p99 solely across successful requests drops timeouts and makes latency look artificially good. Report error rates, deadline violations, and per-outcome latency.

### 12.4. Percentiles Need Enough Samples

p99.9 over 300 requests is too noisy for strong conclusions. For low-traffic or rare operations, report raw counts, max, confidence intervals, and window sizes.

### 12.5. Elevated p99 After Everything Finishes

Could stem from the query planner ignoring the new index, cold caches, or skewed data placement. Never ignore post-change regressions.

## 13. Quantifying "Degradation"

Example ratio:

\[
D_{p99} = \frac{p99_{\text{during}}}{p99_{\text{baseline}}}.
\]

If normal p99 is 100 ms and climbs to 350 ms during an index build, \(D_{p99}=3.5\). This is a descriptive ratio, not a universal pass/fail cutoff.

### 13.1. Performance Budgets

If the p99 SLO is 250 ms and baseline is 100 ms, headroom is 150 ms. An operation pushing p99 to 220 ms stays within SLO yet consumes nearly all headroom.

### 13.2. Error-Budget Cost

Count requests breaching latency SLOs or failing during the maintenance window. A 2% failure rate over 30 minutes at 10,000 req/s affects a huge number of requests even if per-minute charts look mild.

### 13.3. Duration Matters

A 1-second p99 spike differs hugely from 400 ms p99 lasting 3 hours. Report both severity and duration.

### 13.4. Total Cost of Change

A fast index build consuming 4× RUs/I/O and spiking cloud spend may be suboptimal; evaluate the performance-cost tradeoff.

## 14. Rebalancing: Sources of Background Load

When moving partitions, shards, or replicas:

~~~mermaid
flowchart LR
    SRC["Old owner"] -->|Stream data| DST["New owner"]
    SRC -->|Serve foreground reads/writes| CLIENT["Client"]
    DST -->|Build files/indexes| DATA["Target storage"]
    CTRL["Control plane"] -->|Update route/ownership| SRC
    CTRL --> DST
~~~

### 14.1. Source Reads Compete with User Reads

Streaming terabytes from source nodes consumes disk bandwidth and page cache; point reads suffer cache evictions and I/O queueing.

### 14.2. Destination Writes Compete with Foreground Writes

Targets write incoming data, rebuild indexes, and run compaction while also serving live traffic once ownership transfers. Size disk IOPS and capacity for peak overlap.

### 14.3. Inter-Node Network

Migration streams can saturate NICs and raise replica RTT. Track total bandwidth, packet retransmits, and write-quorum latency.

### 14.4. Metadata/Routing Shifts

Route updates can cause stale-client errors, retries, and scatter queries while routers converge unevenly.

### 14.5. A Few Shards Can Outlast All the Rest

Skew, hot partitions, a slow disk/node, or one oversized shard creates a long tail on background migration itself. Track per-shard progress, not just aggregate percentage.

## 15. Estimating Streaming and Catch-Up Time

A simple lower-bound estimate:

\[
T_{\text{copy}}\approx \frac{\text{bytes to transfer}}{\text{effective transfer bandwidth}}.
\]

Transferring 120 GiB at 80 MiB/s effective bandwidth:

\[
T\approx\frac{120\times1024}{80}=1536\ \text{s}\approx25.6\ \text{minutes}.
\]

This excludes contention, index builds, retries, network handshakes, and compaction.

### 15.1. When the Source Keeps Mutating

After the snapshot, mutations must catch up. If the source produces 25 MiB/s of changes while the destination applies 20 MiB/s, lag grows rather than shrinking, and cutover cannot finish at that rate.

### 15.2. With 60 MiB/s Left After Foreground Reservation

120 GiB divided by 60 MiB/s yields roughly 34 minutes before overhead. Always measure **effective available** bandwidth rather than advertised NIC speed.

### 15.3. Never Promise Linear Models as Guarantees

Transfer speed fluctuates with partition sizes, rate limits, background jobs, and GC. Re-forecast using live measurements.

### 15.4. When to Throttle

When user SLOs/error budgets breach guardrails, replica lag turns dangerous, or disk headroom shrinks, throttle background streams/parallelism if supported by the API.

## 16. Headroom and N−1 Failures During Rebalance

A four-node cluster runs at 70% CPU/IO per node. If one node fails, redistributing its load can push the remaining three nodes past 100% capacity.

### 16.1. Do Not Just Add Capacity Numbers

Adding a node yields zero immediate capacity if shards have not migrated and hotspots stay on old nodes.

### 16.2. Failure Mid-Migration

A node streaming a shard can die; source/target may need to resume, roll back progress, or rebuild. Tests must follow vendor protocols to avoid corrupting replicated data.

### 16.3. Safety Reserve

Rebalance, compaction, and replica rebuilds often write temporary files before deleting old ones. A cluster at 90–95% disk usage may not migrate safely at all.

### 16.4. Rebalance Overlapping Backups

Backup staging or snapshots can pin old segments and inflate disk usage. Test overlap if production schedules can collide, or enforce scheduling policies to prevent overlap.

### 16.5. Size by the Hottest Node

Never look at average free disk percent when one node or volume is nearly full. Monitor physical free bytes, inodes, peak per-node utilization, and shard distribution.

## 17. Index Builds: What Consumes Resources?

An index build may perform:

~~~text
Scan source records
    -> Extract index keys
    -> Sort/buffer/partition
    -> Write index pages/segments
    -> Catch up writes that occurred during build
    -> Validate/commit index metadata
    -> Become queryable
~~~

Actual pipelines vary by engine and index type.

### 17.1. Scan Cost

Scanning a huge collection hammers I/O and evicts the API's hot working set from page cache.

### 17.2. Sort / Temporary Spills

Sorting index keys consumes RAM and spills temporary files; disk queue depth and free headroom matter.

### 17.3. Write Amplification

Once the index exists, every write updates it too; post-build steady-state write latency and throughput can permanently diverge from baseline.

### 17.4. Catch-Up Mutations

During an online build with ongoing writes, the engine must fold concurrent changes into the index; write-heavy workloads stretch build duration.

### 17.5. Commit/Activation Phase

Some engines take brief locks or switch metadata/visibility rules; never assume "online build" implies zero brief stalls.

## 18. Measuring the Benefits and Costs of a New Index

Run two benchmark stages:

1. **During build:** foreground latency/errors and build progress.
2. **After build:** query plans, scanned rows/bytes, read p99, write p99, and storage/index size.

### 18.1. Do Not Benchmark Only the Query Helped by the Index

An index may speed up `findByEmail` while slowing writes on `updateCustomer` and raising compaction pressure. Measure the entire workload mix.

### 18.2. The Planner Might Not Pick the Index

Creating an index does not guarantee queries use it. Inspect execution plans, filter selectivity, docs scanned/returned, and optimizer statistics.

### 18.3. Sparse, Unique, and Multikey Indexes

Nulls, missing fields, arrays, duplicates, and uniqueness rules can fail builds or alter query semantics. Load tests do not replace validation correctness.

### 18.4. Index Lifecycle

Build complete, build verified, index queryable, and index effective are distinct milestones. Time to full benefit may exceed job completion time.

### 18.5. Test Concurrent Mutations During the Build

Run inserts, updates, and deletes throughout the build and verify post-`READY` queries miss or resurrect zero records under the consistency contract.

## 19. Adding Indexes on Skewed Data

A collection holds 100 million documents where 90% have `status="ACTIVE"`. A single-field index on `status` has low selectivity.

### 19.1. Indexes Do Not Automatically Speed Up Queries

Querying `status=ACTIVE` returns 90 million records; using the index still incurs heavy I/O. A composite index, range predicate, or revised data model may fit better.

### 19.2. Build Cost Depends on Cardinality and Array Size

A multikey index over long arrays generates many index entries per record, inflating storage and write amplification.

### 19.3. Unique Indexes Can Fail

Migrating from an unvalidated schema with existing duplicates causes unique index builds to reject. Test against representative data, not just clean synthetic seeds.

### 19.4. Watch Skewed Cohorts

One large tenant with huge nested structures can skew build load. Monitor per-partition/per-tenant progress and latency where metrics support it.

## 20. Topology Changes: Quorum, Leaders, and Routes

### 20.1. Adding Nodes

A newly joined node may not serve traffic immediately; it may require bootstrapping/streaming, data verification, cache warm-up, or consensus membership updates.

### 20.2. Removing Nodes

N−1 capacity, shard relocation, and quorum/replica placement must remain intact. Never remove a node while the cluster lacks full replicas or has unfinished rebuilds.

### 20.3. Leader Elections

Elections create brief write gaps and stale-leader errors; clients must refresh topology and retry per SDK semantics and deadlines.

### 20.4. Zone/Region Placement

Moving replicas across AZs can raise network RTT and egress cost and impact quorum write latency. Never test single-region traffic only.

### 20.5. Rolling Restarts/Upgrades

Every node restart drops caches and creates compaction/repair backlogs and topology churn. Test mixed-version compatibility per vendor docs rather than assuming all versions interoperate.

## 21. Never Trade Consistency or Durability for Fake SLOs

### 21.1. Hold Write Concern / Consistency Level Constant

Baseline and during-change runs must keep identical durability/replication guarantees. Lowering write concern flatters latency while risking acknowledged data loss.

### 21.2. Eventual Reads Differ from Strong Reads

Adding replicas can scale reads without speeding up strong or transactional reads. Benchmark consistency modes separately.

### 21.3. Conditional Writes

During rebalancing, CAS/LWT/transaction conflicts may climb; check expected conflicts and lost-update prevention, not just latency.

### 21.4. Unknown Outcomes

Timeouts right around commits/elections yield ambiguous results; retries require idempotency keys rather than double-creating Orders or double-decrementing inventory.

### 21.5. RPO/RTO Are Separate Obligations

Benchmarks must never break replication recovery windows or backup/PITR chains just to finish faster.

## 22. Verifying Correctness Inside Load Tests

A load run with "zero HTTP errors" can still hide silent data loss.

~~~text
Business operation ReserveSeat:
    Stable reservationId
    Conditional capacity decrement
    Outbox event

Oracle after workload:
    Accepted reservations == authoritative reservation rows
    No duplicate reservationIds
    Remaining seats >= 0
    Confirmed writes survive planned failover
    Outbox events correspond to committed reservations
~~~

### 22.1. Use Stable IDs per Intent

On timeout, retry with the exact same request/idempotency key. A load generator minting a fresh key per retry manufactures "data bugs" via genuine duplicate intents.

### 22.2. Record Invocation and Outcome History

For each command, record start/end time, response, key, expected version, and server receipt ID. Reconcile post-test against authoritative state, especially timeouts and unknown outcomes.

### 22.3. Scoped Linearizability

If the API promises CAS/strong transactions, run a linearizability checker over a targeted key/operation set. Never demand source-grade strength from an eventually consistent read model.

### 22.4. Record Counts Are Not Enough

Source and target with identical row counts can still differ in versions, amounts, or statuses. Compare business invariants by ID and version.

### 22.5. Read After Failover

Verify writes ACKed under the durability contract survive node loss and membership changes within the failure model.

## 23. Background Load and Replication/CDC Lag

### 23.1. Replica Catch-Up

During shard moves or node restarts, new replicas receive a snapshot followed by recent changes. Lag must not grow enough to threaten failover or RPO.

### 23.2. CDC Consumer Backlogs

If data movement or index builds saturate write I/O or network, CDC producers/consumers fall behind. Track oldest unprocessed event age, pending bytes/events, and earliest available position.

### 23.3. History Retention Windows

A consumer lagging 2 hours against a 3-hour oplog/change history is near the cliff. Abort or throttle the change before the consumer loses its resume point.

### 23.4. Do Not Confuse Lag with Data Loss

A projection lagging 5 minutes may still catch up cleanly, provided tests prove zero missed events and bounded eventual convergence.

### 23.5. Queue Drain Time

With a 10-million-event backlog and a net consumer drain rate of 5,000 events/s, draining takes roughly 2,000 seconds under steady rates before accounting for live traffic variance.

## 24. Compaction, Merges, and Disk Amplification

### 24.1. LSM Engines

SSTable compaction writes new files before deleting old ones; rebalancing and index builds add extra writes, temporarily spiking disk usage.

### 24.2. Search Segments

Elasticsearch/OpenSearch segment merges require headroom too; disk watermarks can block shard relocation or writes right when data needs to move.

### 24.3. Snapshot References

Hard-linked or CoW snapshots pin old blocks so disk usage does not drop immediately post-migration. Never delete recovery files with `rm` to save a benchmark.

### 24.4. Monitoring

Track free disk bytes, inodes, write bandwidth, I/O wait/latency, pending compaction bytes, temporary disk usage, index size, and storage errors.

### 24.5. Safety Gates

If free space drops below what compaction, repair, or backups need, pause or expand capacity via supported procedures rather than pushing more load.

## 25. Diagnostic Patterns Specific to These Tests

| Symptom | Likely Causes to Check |
|---|---|
 P99 rises while CPU stays low | Disk/network queues, lock waits, pool exhaustion |
 Throughput drops while p99 stays flat | Closed-loop backpressure, 429s, rejected traffic |
 One shard at 100%, average 50% | Skew, hot keys, placement imbalance |
 Index build "stuck at 99%" | Catch-up writes, compaction, validation phase |
 Cache hit rate drops after adding node | Cold target caches |
 CDC lag grows continuously | Apply throughput trails change rate |
 Disk used rises while live records stay flat | Compaction, temp files, snapshots, indexes |
 New node receives very little traffic | Incomplete rebalance, routing/chunk distribution |
 Write errors right around elections | Quorum/leader transitions, stale topology |
 High success rate with duplicate Orders | Non-idempotent retries, missing oracle |

### 25.1. Generator Errors Differ from Server Errors

If the generator runs out of file descriptors or CPU, requests never leave the client. Track client-local errors separately from server-observed requests.

### 25.2. 429s Are Not Always Database Crashes

`429` may reflect deliberate admission control/throttling protecting the service. Still, it impacts clients and must count toward success/error budgets.

### 25.3. Error Rates by Category

Separate unavailable, timeouts, validation rejections, conditional conflicts, retryable topology errors, and expected business rejections to choose the right action.

## 26. Sample Phased k6 Load Test

This example uses **k6** against a test API. Run only in authorized environments with rate caps and synthetic data. The script does not trigger topology changes itself; an operator triggers changes via a separate controlled channel.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const apiFailure = new Rate('business_failures');
const businessLatency = new Trend('business_latency_ms', true);

export const options = {
  scenarios: {
    orders: {
      executor: 'constant-arrival-rate',
      rate: 200,
      timeUnit: '1s',
      duration: '8m',
      preAllocatedVUs: 100,
      maxVUs: 200,
    },
  },
  thresholds: {
    business_failures: ['rate<0.005'],
    business_latency_ms: ['p(99)<250'],
    http_req_failed: ['rate<0.01'],
    dropped_iterations: ['count<1'],
  },
};

export default function () {
  const base = __ENV.TEST_API_BASE_URL;
  if (!base || !base.startsWith('https://')) {
    throw new Error('A staging HTTPS URL is required');
  }

  const id = `test-${__VU}-${__ITER}`;
  const started = Date.now();
  const res = http.get(`${base}/orders/${id}`, {
    tags: { operation: 'get_order' },
    timeout: '3s',
  });

  const ok = check(res, {
    'status 200 or expected not found': r =>
      r.status === 200 || r.status === 404,
  });
  apiFailure.add(!ok);
  businessLatency.add(Date.now() - started);
}
~~~

### 26.1. Rate Must Be Approved

`200/s` is illustrative, not a rate to run against production. Pick rates fitting sandbox capacity and never run overload tests without owner approval.

### 26.2. IDs and 404 Responses

The example probes synthetic IDs; when measuring latency of "real data reads," seed real records and separate hit/miss ratios. If every request returns 404, the benchmark is unrepresentative.

### 26.3. Tagging Operations

Expand the workload with read/write/transaction scenarios tagged by `operation` and `tenantTier`; never tag by `orderId` due to excessive cardinality.

### 26.4. `dropped_iterations`

This metric detects when the generator fails to sustain the planned arrival rate. If `dropped_iterations` climbs, you cannot claim the run sustained 200 req/s.

### 26.5. Phases

In real runs, run baseline first; have an approved operator trigger the index build or rebalance at a recorded timestamp and keep load running until steady state returns.

## 27. Write Tests with Idempotency Keys

For Order-creation requests, the load generator must distinguish:

~~~text
New business intent:
    idempotencyKey = fresh stable UUID
    payload = random but valid order

Retry of the same intent:
    idempotencyKey = SAME UUID
    payload = EXACT same semantic payload
~~~

### 27.1. On Timeout, Retry the Same ID

Never create a new Order just because a response dropped if testing idempotency/correctness.

### 27.2. Reconcile Effects Post-Test

Count unique intents with successful outcomes against authoritative Orders, outbox messages, and stock reservations. Check for duplicates and missing IDs.

### 27.3. Throttle Retries Independently

A rebalance can spike timeouts and spark a retry storm. Retry budgets and jitter must match production to avoid unrealistic amplification.

### 27.4. Session and Connection Pools

Match production app pool sizes; pure HTTP load tests that ignore driver behavior miss connection refreshes and topology awareness.

## 28. Java: Measuring Client-Side Duration and Outcomes

Measure from send to response/error to capture client-visible latency, not just DB execution time:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public record AttemptResult(
    String operation,
    int statusCode,
    boolean succeeded,
    long durationNanos
) {
    public double durationMillis() {
        return durationNanos / 1_000_000.0;
    }
}

public final class TimedCall {
    private TimedCall() {}

    public static AttemptResult measure(
            String operation,
            java.util.concurrent.Callable<Integer> call) {
        long start = System.nanoTime();
        try {
            int status = call.call();
            long duration = System.nanoTime() - start;
            return new AttemptResult(
                operation, status, status >= 200 && status < 300,
                duration);
        } catch (Exception failure) {
            long duration = System.nanoTime() - start;
            return new AttemptResult(operation, 0, false, duration);
        }
    }
}
~~~

### 28.1. `System.nanoTime()` for Durations

Measure elapsed time with a monotonic timer rather than subtracting wall-clock timestamps vulnerable to NTP jumps.

### 28.2. Avoid Unbounded Result Lists

In real load harnesses, use bounded-memory histograms/metrics libraries, thread-safe counters, and appropriate sampling—never buffer every result on the heap.

### 28.3. Status `0` Means Transport Failure

Using `status=0` illustrates exceptions here, yet real harnesses must separate timeouts, DNS, connection refused, TLS, and server errors; accurate error attribution matters.

### 28.4. Client Timing Includes Multiple Components

Pool acquisition, DNS/TLS, queueing, retries, and network RTT; server-side DB latency pinpoints backend bottlenecks without replacing client timing.

## 29. Java: Guardrail Checks During Orchestration

A test harness may use a guardrail abstraction without directly triggering rebalances:

~~~java
public record TestWindowMetrics(
    double p99ReadMillis,
    double p99WriteMillis,
    double foregroundErrorRate,
    long minDiskFreeBytes,
    long oldestCdcLagSeconds,
    boolean acknowledgedWritesPreserved
) {}

public record ChangeGuardrails(
    double maxP99ReadMillis,
    double maxP99WriteMillis,
    double maxErrorRate,
    long minDiskFreeBytes,
    long maxCdcLagSeconds
) {
    public boolean safeToContinue(TestWindowMetrics m) {
        return m.p99ReadMillis() <= maxP99ReadMillis
            && m.p99WriteMillis() <= maxP99WriteMillis
            && m.foregroundErrorRate() <= maxErrorRate
            && m.minDiskFreeBytes() >= minDiskFreeBytes
            && m.oldestCdcLagSeconds() <= maxCdcLagSeconds
            && m.acknowledgedWritesPreserved();
    }
}
~~~

### 29.1. Illustrative Rule, Not Production Auto-Control

A metric window missing data must never count as "all good." Production needs completeness/freshness checks, hysteresis, minimum sample counts, owner approvals, and vendor-supported pause controls.

### 29.2. Both Latency and Disk Matter

An index build with healthy p99 yet free disk bytes below threshold is still unsafe. Evaluate changes across multiple dimensions.

### 29.3. Hard Correctness Gate

If any lost acknowledged write or data corruption appears, halt and investigate immediately instead of merely deducting a few SLO points.

### 29.4. Recovery Needs Gates Too

Post-change, verify backlog draining, error rates, index/query plans, and replica health—not just `safeToContinue` during execution.

## 30. Illustrative PromQL and Dashboards

Example application throughput query:

~~~promql
sum(rate(http_server_requests_seconds_count{
  service="orders", outcome="success"
}[1m]))
~~~

Exact metric names and labels depend on your instrumentation; treat these as conceptual examples to adapt.

### 30.1. p99 from Histograms

~~~promql
histogram_quantile(
  0.99,
  sum by (le, operation) (
    rate(http_server_requests_seconds_bucket{
      service="orders"
    }[1m])
  )
)
~~~

Buckets must have sufficient resolution around the SLO. Native histograms or other metric systems use different syntax.

### 30.2. Error Rate

~~~promql
sum(rate(http_server_requests_seconds_count{
  service="orders", outcome="error"
}[1m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    service="orders"
  }[1m])),
  0.001
)
~~~

### 30.3. Free Disk

~~~promql
node_filesystem_avail_bytes{mountpoint="/var/lib/nosql"}
~~~

In Kubernetes or managed services, query the matching volume/PVC/provider metric rather than assuming this host mountpoint exists.

### 30.4. Never Merge Histograms Incorrectly

Compute histogram quantiles from summed bucket rates grouped by `le` and `operation`—never average per-instance p99 values.

### 30.5. Annotations

Overlay `T0–T7`, node IDs, index build job IDs, and topology epochs onto dashboards for clean root-cause attribution.

## 31. MongoDB: Resharding, Chunk Movement, and Index Builds

### 31.1. Separate Activities

Balancer/chunk migrations, changing a shard key via supported resharding, building indexes, and adding replica-set members have distinct semantics. Test each individually before overlapping.

### 31.2. Key Metrics

Per-shard operation latency, replication lag, elections, connections, cache evictions, disk I/O, chunk distribution, migration progress, and slow query rates.

### 31.3. Index Builds

Modern MongoDB versions coordinate index builds through distinct commit phases; locking and replica sync depend on version and feature set. Never treat old docs' "background option" as current behavior.

### 31.4. Query Targeting

After resharding, a query lacking a shard-key predicate can scatter across all shards. Post-change load tests must check query plans and shards contacted.

### 31.5. Failover and Write Concern

Test leader elections mid-migration in a sandbox with real write concern; verify ACKed writes, idempotent retries, and availability without relaxing durability to flatter numbers.

## 32. DynamoDB: GSI Builds and Capacity

### 32.1. GSI Backfills

Creating a Global Secondary Index on a populated table triggers backfilling alongside ongoing writes. Monitor index status, capacity/throughput, and throttling via service metrics.

### 32.2. No Host Rebalance Command

DynamoDB is managed; users do not manually move physical shards. Test index changes, capacity scaling, hot-partition access patterns, imports/exports, or partition growth via supported APIs.

### 32.3. Read/Write Cost

GSIs increase write and index storage costs. Benchmark both queries benefiting from the GSI and mutations that do not read it.

### 32.4. Throttle Signals

Monitor throttled requests, consumed vs. provisioned capacity, hot keys, retry counts, and p99. Internal SDK retries inflate application latency during service throttling.

### 32.5. Correctness

GSIs have different read-consistency semantics from base tables; never treat a GSI query as a strong read where unsupported. Verify business rules against authoritative primary data.

## 33. Cosmos DB for NoSQL: Indexing Policies and Repartitioning

### 33.1. Index Transformations

Updating an indexing policy triggers an index transformation per account/service capabilities; monitor progress, RU/latency impact, and storage. Semantics vary by feature/version.

### 33.2. RU Budgets

Queries, writes, and background work compete for RUs and trigger throttling. Test multiple RU settings, partition skew, and application `retry-after` handling.

### 33.3. Physical Partition Splits

Service-managed physical partition splits can affect routing and latency; do not expect manual shell commands like self-hosted clusters.

### 33.4. Logical Partition Keys

Changing a partition key typically requires data migration/container changes via supported tools; load tests must check cross-partition queries, unique constraints, and transactional batch scope.

### 33.5. Diagnostics

Track request charges, 429 rates, normalized RU consumption, end-to-end latency, indexing progress, and application correctness.

## 34. Cassandra/ScyllaDB: Bootstrap, Decommission, and Compaction

### 34.1. Node Bootstrap

Adding a node streams token ranges/SSTables from peers, competing for disk/network and shifting placement—it does not instantly spread traffic evenly onto the new node.

### 34.2. Decommission

Removing a node requires safe token-ownership and replica-placement transitions, streaming data within a maintenance window with headroom. Never attempt in production without runbooks, backups, and approvals.

### 34.3. Secondary Indexes or Materialized Views

Capabilities, limits, and build impact vary significantly across engines and versions. Test query selectivity, write overhead, rebuild times, and backlogs instead of treating all index types alike.

### 34.4. Compaction

SSTable compaction and streaming share disk bandwidth and temp space; measure pending compactions, SSTable counts, read/write latencies, and tombstones.

### 34.5. Consistency

Test with the application's actual CL (e.g., `LOCAL_QUORUM` where used) and inspect unavailable errors, read repair, and repair overhead. Never test `CL=ONE` and assume a stronger topology holds.

## 35. Elasticsearch/OpenSearch: Shard Relocation and Index Segments

### 35.1. Rebalancing

Shard allocation/relocation transfers large segments, driving network traffic, disk reads/writes, and cache warm-up. Track relocating/unassigned shards, recovery speed, and disk watermarks.

### 35.2. Segment Merges

Heavy indexing drives merges; overlapping with rebalancing can spike I/O contention and temporary disk usage sharply.

### 35.3. Index Creation vs. Rebuild

Creating an empty index is instant and proves nothing about indexing huge datasets or reindexing millions of documents. Test the real operation.

### 35.4. Search vs. Indexing

Measure query p99, shard-level fetch/query latency, indexing throughput, refresh latency, and rejected threadpool tasks per workload.

### 35.5. Never Disable Disk Watermarks to Pass a Benchmark

Watermarks protect clusters from running out of disk. If blocked, resolve capacity or placement via supported operations—never delete segment files manually.

## 36. Redis Cluster: Resharding and Failover

### 36.1. Hash Slot Migration

Redis Cluster uses 16,384 hash slots; migrating slot owners generates `MOVED`/`ASK` redirects depending on slot state. Verify clients refresh topology cleanly.

### 36.2. Hot Slots

Moving a hot slot to a new node relocates the hotspot rather than splitting work inside the slot. Design key patterns and hash tags around access patterns.

### 36.3. Latency and Redirects

Track p99, redirect attempts, timeouts, retry loops, slot migration progress, and connection pool saturation.

### 36.4. Failover Durability

Replication and persistence settings govern potential write loss on failover. If Redis is a source of truth, validate against its durability contract; if a cache, track hit/miss ratios and refill storms.

### 36.5. Memory and Copy-on-Write

Snapshots and AOF rewrites spike memory/disk peaks; test alongside resharding if schedules can overlap.

## 37. Couchbase: Rebalance and Index Builds

### 37.1. Separate Services

Couchbase can isolate Data, Query, and Index services depending on deployment; monitor resources per service rather than cluster-average CPU.

### 37.2. vBucket Movement

Rebalance transfers vBucket ownership and replicas, driving disk, network, and replication pressure. Track DCP backlogs and rebalance progress via backend metrics.

### 37.3. Index Builds

Building indexes while serving N1QL/SQL++ queries competes for Index service resources, affecting query p99 and mutation processing.

### 37.4. Data and Query Consistency

Post-index-build, verify query/index consistency modes and avoid mistaking index lag for source data loss.

### 37.5. Resource Isolation Tests

With dedicated index nodes, test how index node loss or overload impacts Data service and query availability under your real topology.

## 38. Managed Services and Observability Limits

A managed NoSQL service may hide host-level IOPS, internal shard names, or internal compaction progress.

### 38.1. Use Official Service Metrics

Track RUs/throttles, provisioned capacity, request charges, index transformation progress, backup job state, partition split/topology events, storage size, and service error codes.

### 38.2. Client Metrics Are Mandatory

Even if the provider exposes only a handful of counters, client-visible p99, errors, and correctness still give enough signal to make sound decisions.

### 38.3. Distinguish Uncontrollable Provider Behaviors

If the provider triggers splits/rebalances automatically, you cannot script every event on cue; design workloads to observe controllable changes and document limitations in results.

### 38.4. Never Infer Root Cause from a Single Graph

Rising 429s can come from hot partitions, RU caps, write bursts, or background indexing; correlate metrics and diagnostic metadata.

## 39. Case Study: Adding Nodes Yet p99 Rises

A 4-node cluster adds 2 nodes to absorb peak traffic. During 30 minutes of data streaming, read p99 triples and source disk throughput hits its ceiling.

### 39.1. Observations

API throughput stays near normal due to client retries, while timeouts climb for two tenants on hot partitions. Cluster mean CPU looks modest.

### 39.2. Hypothesis

Source disk I/O and caches are contended, hot shards are migrating, and client routes refresh frequently. Confirm with per-node and per-shard metrics.

### 39.3. Mitigation

With owner approval, throttle concurrent migration streams, prioritize foreground traffic, avoid index/backup overlap, or add capacity properly—never disable replication guarantees.

### 39.4. Verify Completion

Replica lag returns below threshold, shard placement balances out, p99 stabilizes, and the query mix shows zero regressions.

### 39.5. Lesson

"Scale out" does not always deliver instant speedup; the migration window itself is part of change risk.

## 40. Case Study: Building an Index Helps Reads Yet Slows Writes

A 500-million-document collection needs `(tenantId, createdAt DESC)` to speed up a recent-orders listing page.

### 40.1. During the Build

Source reads and index writes push write p99 from 120 ms to 260 ms, disk queues climb, and catch-up drags under heavy write traffic.

### 40.2. After the Build

Read queries scan far fewer records and listing p99 drops, yet every insert now maintains the new index. Measure steady-state write cost.

### 40.3. Right Conclusion

Evaluate net benefit across the whole API workload, not one query; if write SLOs break, adjust index design, scheduling, or capacity.

### 40.4. Correctness

Run inserts, updates, and deletes during the build and verify post-`ACTIVE` index queries miss zero records under the consistency contract.

## 41. Case Study: Topology Failover Mid-Rebalance

While a cluster migrates replicas, an existing node drops connectivity, forcing an election/reconfiguration.

### 41.1. What to Check

Quorum health, confirmed writes, new leader routing, retry behavior, replica catch-up, and whether migration resumes or safely rolls back.

### 41.2. Tail Spikes

A 5-second election causes a wave of timeouts at 20,000 RPS. Never let a 10-minute p99 chart hide the event.

### 41.3. Prevent Split-Brain

Fencing, epochs, and consensus must stop an old owner from accepting authoritative writes once the network heals. Oracles must assert zero lost ACKed writes and zero duplicate business effects.

### 41.4. Restore Plan

If topology shifts leave unverifiable data, stop testing/operations and use recoverable backups and runbooks instead of pushing destructive traffic.

## 42. Case Study: Index Build Pushes CDC Lag Past the Edge

A NoSQL database feeds a search projection via CDC. During an index build, disk I/O contention slows CDC consumer throughput from 40,000 to 25,000 events/s while the source generates 35,000/s.

### 42.1. Backlog

Backlog grows by 10,000 events/s—roughly 12 million queued events after 20 minutes in this simplified model.

### 42.2. Risk

With a 90-minute history retention window, falling further behind risks losing the resume position; a "successful" index build does not excuse breaking the recovery path.

### 42.3. Adjustment

Throttle the build/ingest or scale effective consumer capacity as supported; monitor oldest unprocessed age against earliest available event.

### 42.4. Post-Build

The consumer must catch up; declare the test done only once lag drops within target and projection invariants verify clean.

## 43. Finding Root Causes When Throughput Drops

### 43.1. Separate Generator from Service

Compare scheduled vs. actually sent vs. server-received vs. completed requests. If the generator slows down when the server stalls, check for closed-loop pacing.

### 43.2. Separate Queueing from Execution

High service p99 alongside normal DB query p99 points to thread pools, connection acquisition, app GC, or upstream retries.

### 43.3. Separate I/O from CPU

Idle CPU paired with high disk read/write latency indicates an I/O bottleneck from migration streams or segment merges.

### 43.4. Separate Data Skew from Cluster Shortage

One hot partition/node while peers sit idle is a placement/access-pattern problem; adding cluster-wide CPU may not fix it.

### 43.5. Separate Permanent Regression from Warm-Up

Post-rebalance cold caches push p99 up temporarily before settling down. Observe a long enough settling window with production-like warm-up before concluding.

## 44. Reading Experiment Results Properly

Example comparison table:

| Metric | Baseline | During Rebalance | Settled After | Illustrative Target |
|---|---:|---:|---:|---:|
| Successful RPS | 10,000 | 9,500 | 12,000 | ≥9,800 during |
| Read p99 (ms) | 85 | 340 | 70 | ≤200 |
| Write p99 (ms) | 120 | 280 | 110 | ≤250 |
| Error rate | 0.1% | 1.2% | 0.1% | ≤0.5% |
| CDC max lag (s) | 4 | 180 | 5 | ≤120 |
| Min disk free | 28% | 12% | 22% | ≥15% |

These are **synthetic figures illustrating interpretation**, not benchmarks of any product. Under these sample SLOs, the run **fails during-change gates** even though post-change performance improved.

### 44.1. Never Excuse Violations with "It Was Faster Afterward"

You cannot call a rebalance safe when 30 minutes mid-change breached latency, error, CDC, and disk-reserve gates.

### 44.2. Never Let Throughput Excuse Correctness Failures

Any lost ACKed write or duplicate reservation is a hard `FAIL` even if every performance metric looks green.

### 44.3. Record Full Run Context

Node count, replication factor, shard count, dataset, client code, SDK, write concern, traffic mix, warm-up, build phase, and throttles must all accompany results.

### 44.4. Account for Noise

Compare multiple runs, variance/confidence, and paired baselines; note cloud-noise spikes explicitly instead of deleting inconvenient points.

## 45. Stop, Pause, and Rollback/Roll-Forward Criteria

### 45.1. Pause

If foreground latency breaches guardrails, throttle streaming or indexing where supported by the API; never kill processes ad hoc in ways that leave inconsistent state.

### 45.2. Abort

On data corruption, lost acknowledged writes, unauthorized data movement, quorum danger, or severe full-disk risk, prioritize data safety and follow vendor incident procedures.

### 45.3. Roll-Forward

Some topology changes cannot be "undone" by reverting config once ownership has shifted. Fixing placement/capacity and moving forward to a supported stable state is often safer.

### 45.4. Rollback

If the vendor supports canceling an index build or rebalance mid-flight, verify exact guarantees and cleanup steps. Never assume every job rolls back cleanly.

### 45.5. Human Approval

Runbooks must identify owners, change windows, permitted operations, command IDs, and rollback authority; load generators must never autonomously issue cluster teardown commands.

## 46. Safe Test Execution Plan

### Step 1 — Define Objectives

Pick one operation (rebalance/index/topology), workload, latency/error SLOs, invariants, and data/CDC/disk guardrails.

### Step 2 — Prepare the Environment

Use a representative staging/performance environment, test accounts/datasets, restorable backups, and least-privilege permissions for approved actions only.

### Step 3 — Capture Baseline

Record topology, dataset, versions, query mix, arrival rate, p50/p95/p99, errors, disk/network stats, and replica/CDC lag.

### Step 4 — Start the Generator

Warm up, run normal peak arrival rate, verify the generator is unsaturated, and collect sufficient samples.

### Step 5 — Trigger the Change

An operator runs the supported API to start the index/rebalance/topology change, logging timestamp, job ID, options, and expected end state.

### Step 6 — Monitor the Change Window

Track background progress, per-node resources, per-tenant p99, error types, throughput, thread pools, CDC/replica lag, and disk reserves.

### Step 7 — Controlled Fault Testing

In separate runs, inject node failover or network loss within guardrails and backup readiness. Never stack all failure modes in the first run.

### Step 8 — Wait for Recovery

Log change completion, catch-up, and settled milestones; do not stop the generator the moment the UI says finished.

### Step 9 — Verify Correctness

Reconcile acknowledged writes, IDs/versions, counters, outbox/CDC state, missing/duplicate records, and tenant isolation.

### Step 10 — Evaluate and Decide

Compare baseline/during/post, SLO budgets, completion times, headroom, costs, and variance; document runbook tuning or blockers prior to production rollout.

## 47. Experiment Documentation Template

~~~yaml
experiment:
  name: "orders-rebalance-under-load"
  module: "Database No SQL"
  scenario: "add-two-nodes-and-redistribute"
  owner: "<team>"
  environment: "dedicated-staging"
  engineVersion: "<version>"
  sdkVersion: "<version>"

topology:
  beforeNodes: 6
  afterNodes: 8
  replicaPolicy: "<real deployment config>"
  zones: ["<zone-a>", "<zone-b>", "<zone-c>"]

dataset:
  records: "<representative count>"
  bytes: "<representative size>"
  tenantSkew: "<distribution>"
  hotKeys: "<profile>"
  indexSet: "<existing indexes>"

load:
  model: "open-loop"
  peakRequestsPerSecond: "<approved target>"
  readWriteMix: "<percentages>"
  payloadDistribution: "<bytes>"
  clientTimeout: "<duration>"
  retryBudget: "<policy>"

gates:
  maxReadP99Ms: "<SLO>"
  maxWriteP99Ms: "<SLO>"
  maxErrorRate: "<SLO>"
  minFreeBytesPerNode: "<reserve>"
  maxOldestCdcLagSeconds: "<safe horizon>"
  noLostAcknowledgedWrites: true
  noDuplicateBusinessEffects: true
  noCrossTenantLeaks: true

phases:
  - warmup
  - baseline
  - change
  - catchup
  - settled
  - reconciliation

artifacts:
  metricsDashboard: "<link>"
  changeEventTimeline: "<link>"
  correctnessReport: "<link>"
  stopCriteria: "<runbook>"
~~~

### 47.1. Descriptive Template, Not Auto-Executable Config

Fill in real values matching your product, SDK, and owner-approved SLOs. Never assume any vendor tool executes this YAML directly.

### 47.2. Exact Versions Matter

Index builds, resharding, and rebalancing often change behavior across major/minor releases; results from an older version may not hold on a newer one.

### 47.3. Preserve Raw Evidence

Save aggregated dashboards, histogram exports, start/finish timestamps, job progress, generator outputs, and data reconciliation records for replay and audit.

## 48. Checklist for Load Testing During Topology Changes

1. Did you distinguish **rebalancing**, **index builds**, and **topology changes** per engine?
2. Are business SLOs and correctness invariants defined?
3. Is the dataset large enough and shaped like production?
4. Are hot tenants/keys, tombstones, TTLs, and large documents included?
5. Are query mix, read/write ratios, and transactions realistic?
6. Does the generator use open-loop or closed-loop pacing intentionally?
7. Are scheduled vs. actually sent requests tracked?
8. Are coordinated omission and generator saturation checked?
9. Do baselines share identical consistency and write concern?
10. Are timestamps recorded for every change milestone?
11. Are p50/p95/p99 measured per API and tenant tier?
12. Are timeouts, throttling, business conflicts, and retries separated?
13. Are server/driver pool waits and GC tracked?
14. Are per-node CPU/RAM/disk/network metrics captured?
15. Are shard/partition skew and hottest owners tracked?
16. Are free disk bytes/inodes and compaction/index temp usage tracked?
17. Are index build progress, query plans, and freshness checked?
18. Are replication/CDC lag and retention margins monitored?
19. Is N−1 capacity planned if a node fails mid-change?
20. Are supported failovers tested in an isolated environment?
21. Are retries tested with stable idempotency keys?
22. Are acknowledged writes, uniqueness, and domain invariants verified?
23. Are both migration duration and time-to-settled measured?
24. Do you wait for backlogs to drain before stopping the generator?
25. Are post-change query gains and write overheads both measured?
26. Are runs repeated to measure variance?
27. Are cloud/service quotas separated from self-hosted bottlenecks?
28. Are abort/pause criteria, owners, and approvals documented?
29. Are backup/restore and incident plans ready if a test fails?
30. Is a complete experiment record saved to support rollout decisions?

## 49. Common Mistakes

### "The new node turned green, so capacity increased immediately"

False if shards haven't redistributed yet, caches are cold, or traffic still hits the old hot partition.

### "Online index builds never affect writes"

Not guaranteed; background scans, builds, and catch-up still use CPU, I/O, and storage and may coordinate phases.

### "50% average CPU means no overload"

False if one shard/node, disk queue, or network link is saturated.

### "Measuring throughput alone is enough"

No: throughput can stay flat thanks to retries while p99 and errors spike sharply.

### "Closed-loop load sustained 10,000 req/s"

Verify actual arrival and success rates; a slow server throttles closed-loop generators down automatically.

### "Averaging per-node p99 equals system-wide p99"

No: merge distributions with accurate weights and windows.

### "Zero HTTP 500s means zero errors"

No: 429s, timeouts, stale reads, duplicate effects, and missed CDC events still break systems.

### "Index created means queries use it"

No: inspect query plans and selectivity.

### "Rebalance complete means the cluster recovered"

No: replication catch-up, compaction, and cache warm-up may still be running.

### "Moving more shards in parallel is always faster"

Can saturate foreground I/O, drive retries, and lengthen total recovery time.

### "Testing 10,000 records suffices for 1 TB of data"

No: dataset size and skew transform resource behavior.

### "Boosting write capacity by weakening durability"

Such benchmarks no longer measure the same safety contract.

### "Throttled requests don't count as errors"

For user SLOs, rejected requests impact availability; account for them per policy.

### "Comparing only before and after is enough"

No: measure the entire degraded window.

### "One run is enough to conclude"

No: caches, noisy neighbors, GC, and workload jitter skew single runs.

### "Scaling out always improves performance post-change"

Not if query fan-out, index write amplification, cross-zone RTT, and costs outweigh gains.

### "Replicas make node failures during rebalance automatically safe"

Not by default; quorum, placement, streaming state, acknowledged writes, and headroom all matter.

### "Delete commitlogs or snapshots immediately when disk fills"

Dangerous: breaks recovery/backup chains; use supported procedures and capacity planning.

## 50. Hands-On Exercises

### Exercise 1 — Defining a Workload

Design a read/write/transaction mix for an Order API with 70% reads, 25% writes, and 5% conditional reservations. Describe how to generate hot tenants and cold keys.

### Exercise 2 — Baseline

A 6-node cluster shows GET p99 = 80 ms. Before adding two nodes, which metrics and configuration details must you record for a valid comparison?

### Exercise 3 — Defining Success

A rebalance finishes in 20 minutes, yet 2% of requests time out. Define SLOs and change gates so the test evaluates this properly.

### Exercise 4 — Timeline

Diagram `T0–T7` from baseline to settled state. Why does "job done" not equal "test done"?

### Exercise 5 — Open-Loop

Compare closed-loop 100 users vs. open-loop 2,000 arrivals/s while the DB slows down. Which hides queue buildup more easily and why?

### Exercise 6 — Generator Overload

Configured rate is 5,000/s, actual sent is 3,000/s, and `dropped_iterations` is climbing. Can you claim the server handles 5,000/s?

### Exercise 7 — p99

A 15-second failover spike gets flattened in a 5-minute chart. How should you pick windows and histograms to surface it?

### Exercise 8 — Hot Partitions

Cluster average CPU is 40% while one node hits 98%. Design a per-node/per-shard/per-tenant heat map to pinpoint the cause.

### Exercise 9 — Rebalance I/O

While a source streams data, GET p99 rises, cache hits drop, and disk read latency spikes. Form a hypothesis and explain how to verify it.

### Exercise 10 — Streaming Time

Estimate transfer time for 120 GiB at 80 MiB/s; explain why that is only a lower-bound model.

### Exercise 11 — CDC Backlog

Source emits 35k events/s while the consumer applies 25k/s for 20 minutes. Compute backlog growth and assess the retention margin.

### Exercise 12 — Index Build

Add a composite index on 500 million Orders. Design a scan/build/catch-up test measuring read and write p99 before, during, and after.

### Exercise 13 — Index Regression

List API p99 drops 8× after adding an index, while write p99 doubles. Make a decision grounded in workload mix and SLOs.

### Exercise 14 — Index Selectivity

The `status` field is `ACTIVE` for 90% of rows. Why might an index on `status` alone fail to speed up queries?

### Exercise 15 — Unique Indexes

Source data contains duplicates, causing a unique index build to fail. What step should load/migration testing include before rollout?

### Exercise 16 — Disk Budget

A node has 20% free disk left; compaction needs 15% temporary space and rebalancing needs 12%. How do you design stop criteria and a capacity plan?

### Exercise 17 — N−1

A 4-node cluster runs at 70% load per node; one node fails mid-rebalance. Analyze overload risk and pick a mitigation plan.

### Exercise 18 — Failover

Inject a leader election in a sandbox while an index is building. Define the oracle for acknowledged writes and client retries.

### Exercise 19 — Idempotency

A client hits a timeout after commit during a route change. Write a test preserving a stable `commandId` and verifying inventory is not decremented twice.

### Exercise 20 — Prometheus

Write histogram queries for per-operation p99, error rate, and per-node free disk; explain why averaging p99 is invalid.

### Exercise 21 — k6

Adapt the k6 script to 60% `GET`, 30% `POST`, and 10% conditional updates with bounded rate, synthetic data, explicit tags, and thresholds.

### Exercise 22 — Correctness

After rebalancing, Order counts match yet 100 Order versions are wrong. Design key/version reconciliation and checksum verification.

### Exercise 23 — MongoDB

Distinguish chunk migration, resharding, index builds, and elections; pick metrics to track for each.

### Exercise 24 — DynamoDB

Evaluate creating a GSI on a write-heavy table. How do you measure capacity, throttling, build progress, and write amplification?

### Exercise 25 — Cosmos DB

An index transformation drives up RU consumption. Design a test keeping logical partition consistency unchanged while surfacing 429s and query improvements.

### Exercise 26 — Cassandra

Bootstrap a new node while compaction backlogs are high. Select safety gates for disk, streaming, latency, CL, and replica health.

### Exercise 27 — Elasticsearch

Shard relocation and segment merges overlap. Why can disk watermarks block relocation? Propose measurements.

### Exercise 28 — Redis Cluster

Hash-slot migration triggers `MOVED`/`ASK` responses. Design tests for topology refresh, redirect loops, p99, and hot slots.

### Exercise 29 — Couchbase

Test rebalancing vBuckets while Query and Index services carry load. How do you tell whether the Data or Index service is the bottleneck?

### Exercise 30 — Managed Services

The provider does not expose host disk metrics. Design a test using request charges, throttle rates, API latency, index status, and correctness checks.

### Exercise 31 — Retry Storms

Both gateway and SDK retry during node failover. Cap retry budgets and measure amplification relative to offered load.

### Exercise 32 — Cache Warm-Up

A new node serves data with a cold cache. Define settled criteria so an unstable recovery isn't mistakenly marked pass.

### Exercise 33 — Repeating Experiments

Three runs show during-change p99 of 250, 400, and 310 ms. Which hidden variables must you inspect before deciding?

### Exercise 34 — Error Budgets

At 10,000 requests/s over 30 minutes with a 2% error rate, how many failed requests occur? Compare against a 0.5% target.

### Exercise 35 — Pause vs. Abort

p99 rises slightly while CDC lag approaches the history window and free disk drops below reserve. Should the index build continue? Write the decision and owner actions.

### Exercise 36 — SLO vs. Job Completion

One migration finishes fast yet causes 15 minutes of downtime; another takes twice as long with zero SLO breaches. Compare both options.

### Exercise 37 — End-to-End Runbook

Design a staging scenario: six NoSQL nodes, add two nodes, build a new index, peak workload, hot/cold cache, leader failure, and CDC backlog. Write the timeline, metrics, stop conditions, correctness gates, and post-test report.

### Exercise 38 — Interpreting Results

Given a table of baseline/during/after numbers for a cluster (p99, successful RPS, error rate, CDC lag, free disk), identify what failed, list additional evidence to gather, and propose the lowest-risk remediation.

---

**Conclusion:** **Measuring load during rebalancing, index builds, or topology changes** requires testing across the **full timeline of the change**, not a static CRUD benchmark. Use a representative workload with hot keys, reads/writes/transactions, sound pacing, and realistic dataset scale; monitor **offered load, successful throughput, p95/p99, timeouts/throttling, per-node/per-shard resources, disk headroom, replication/CDC lag, background job progress, and cost**. Measure **baseline, degraded window, catch-up, and settled state**—an index reporting `READY` or a shard finishing its move does not prove full recovery. Above all, never let good latency hide **lost acknowledged writes, business duplicates, tenant leaks, or expired recovery windows**. Results are trustworthy only with annotated timelines, safety gates, repeated runs, and authoritative correctness reconciliation. A successful topology change is one that **expands long-term capacity while upholding SLOs, durability, and data safety throughout the transition**.
