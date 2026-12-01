# Data Transfer Cost, Temporary Storage, and Background Load During Rebalancing

## 1. Why Does "Adding Nodes to Reduce Load" Sometimes Slow the System Down?

A 6-node NoSQL cluster sees storage utilization climbing fast. Operators add 2 nodes to lower average disk usage and offload hot partitions. Yet during rebalancing, dashboards show:

- Network traffic on source nodes spikes sharply.
- Destination nodes write to disk continuously while free space drops rapidly.
- User query p99 latency climbs even while average CPU stays low.
- Compaction and replication lag grow.
- Cache hit rates drop on recently moved partitions.
- Some write requests time out or get throttled.
- Data transfer continues long after the console reports "node added."

This is not a contradiction. **Rebalancing is a heavy workload running on top of a live user-serving system.** It must read data from the old location, ship it over the network, write it to the new location, catch up on ongoing mutations, update routing metadata, and clean up old copies. With multiple replicas, indexes, logs, and fault tolerance, total work can far exceed the logical bytes moved.

Example:

~~~text
Logical data planned to move: 400 GiB
Source continues taking 8,000 writes/s during transfer.
Destination must rebuild certain indexes/caches.
Storage is running compaction and backups.
Source and target sit in different availability zones.
~~~

You cannot divide `400 GiB / nominal NIC speed` to promise a transfer duration or cloud bill. You must account for **effective bandwidth, read/write I/O, write amplification, temporary storage, background tasks, and ownership-handoff risks**.

### Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **rebalance, reshard, bootstrap, replica relocation, and hotspot mitigation**.
2. Map the phases and bytes read/written during a migration.
3. Estimate network, I/O, temporary-storage, CPU, and post-move operational costs.
4. Explain why replication factor, CDC/WAL, compaction, and indexes make cost exceed logical data size.
5. Calculate minimum duration, feasible duration, and bandwidth budgets with explicit units.
6. Design throttling/backpressure to preserve user SLOs during rebalancing.
7. Recognize when storage is balanced yet **load remains skewed** due to hot keys or hot partitions.
8. Define safe cutover criteria, rollback, recovery, and observability.
9. Understand differences across MongoDB, Cassandra, Elasticsearch/OpenSearch, Redis Cluster, and managed NoSQL services.
10. Plan operations and test rebalancing safely in controlled environments.

---

## 2. Rebalancing What, at What Unit?

Do not lump every operation under "move data."

| Operation | Purpose | Typical unit involved | Work generated |
|---|---|---|---|
| **Rebalance** | Redistribute data/load across nodes | Shard, chunk, tablet, token range | Copy/streaming, placement updates |
| **Reshard / repartition** | Change how keys map to partitions | Shard-key range or partition | Read and rewrite data, change routing |
| **Replica relocation** | Move one replica copy to a new node | Replica of a shard/partition | Full copy + catch-up |
| **Bootstrap** | Add a node to store data | Token ranges / partitions | Streaming from multiple sources |
| **Decommission** | Retire a node from the cluster | Portions owned by that node | Transfer data to remaining nodes |
| **Repair / anti-entropy** | Restore replica convergence | Range, partition, SSTables | Compare and stream missing state |
| **Compaction** | Sort and merge storage files | SSTables/segments | Read and rewrite large byte volumes |
| **Hotspot mitigation** | Relieve CPU/IOPS/QPS hotspots | Key, tenant, range, shard | Split/redistribute or change load model |

One operation can trigger several kinds of work. For example, adding a node triggers rebalancing, data streams to the new node, compaction runs afterward, and caches gradually warm up.

### 2.1. Distinguishing Shard and Replica

Suppose a logical shard has replication factor $RF=3$:

~~~text
Logical shard S42:
  Replica S42-A on node A
  Replica S42-B on node B
  Replica S42-C on node C
~~~

Moving one replica from C to D may copy roughly **the size of one replica**, not all three replicas.

Changing the shard key and rewriting a broad dataset may require processing **most logical data** and rebuilding multiple replicas per protocol. Always specify the **actual unit moved** before multiplying by RF.

### 2.2. Logical Size Differs from Physical Stored Size

A dataset may report:

~~~text
Uncompressed logical data: 600 GiB
Compressed stored data:    270 GiB
Index and metadata:         90 GiB
WAL/commit log:             18 GiB
Snapshot/temporary files:   60 GiB
~~~

Never add or subtract reported figures arbitrarily. Depending on the engine, "data size" may or may not include indexes, tombstones, replication, and compression. **Record the metric source and unit alongside every number.**

---

## 3. Lifecycle of a Data Transfer

A safe rebalancing plan typically spans multiple logical phases:

~~~mermaid
flowchart TD
    A["Select shard/range to move"] --> B["Verify capacity and failure domains"]
    B --> C["Prepare target and snapshot/checkpoint"]
    C --> D["Background data copy/stream"]
    D --> E["Catch up on new writes"]
    E --> F["Check state and ownership handoff preconditions"]
    F --> G["Cut over routing/ownership"]
    G --> H["Monitor stability and cache warm-up"]
    H --> I["Clean up old copies and temporary files"]
~~~

Phase names are not universal APIs across DBMSs. Different engines use streaming, snapshots, log replay, or dedicated dual-read/dual-write mechanics. **Never implement cutover solely from this diagram.**

### 3.1. Prepare and Placement

The system selects source, target, existing replicas, and failure domains so replicas of the same shard do not accidentally land in the same fault zone.

Costs: metadata updates, placement checks, capacity reservation, partition/segment initialization, connection setup, and potential routing overhead.

### 3.2. Initial Copy

The source reads data at a checkpoint or engine-defined stream; the target writes the initial copy.

Costs: source disk reads, network egress/ingress, destination disk writes, compression/encryption/checksum CPU, and buffers.

### 3.3. Catch-Up

During transfer, foreground requests keep creating new writes. The target must receive post-snapshot changes per the system's protocol.

Costs: log/CDC/replication traffic, WAL, backlogs, memory, disk, and latency. If the write rate exceeds catch-up speed, the move may never converge.

### 3.4. Validate and Cutover

A strict rule must verify the target is ready to serve without dropping or duplicating writes during ownership/routing transfer.

Costs: synchronization, quorum/metadata updates, brief barriers on some operations, or extra round-trips in certain designs.

### 3.5. Cleanup

The old source may retain redundant copies briefly to protect recovery/rollback before the engine reclaims space. Logical deletion does not guarantee immediate disk reclamation due to snapshots, compaction, retention, or segment lifecycles.

**"Routing has switched" does not mean all background costs are over.**

---

## 4. End-to-End Data and Resource Flow

~~~mermaid
flowchart LR
    C["Foreground clients"] --> S["Source node"]
    C --> T["Target node"]
    S -->|"Snapshot / stream"| N["Network"]
    N -->|"Copy"| T
    S -->|"Changes after snapshot"| L["Replication / change log"]
    L --> T
    S --> D1["Source disk reads"]
    T --> D2["Destination writes"]
    T --> C2["Compaction / index / cache"]
    M["Cluster metadata"] --> S
    M --> T
~~~

Even when data merely "moves from S to T," all of these resources bear load:

- **Source:** disk read bandwidth, decompression/checksum CPU, outgoing network, cache eviction.
- **Destination:** incoming network, disk write IOPS/throughput, WAL, index builds, compaction, and cache warming.
- **Coordinator/control plane:** routing metadata, migration coordination, lease/epoch state.
- **Other replicas:** synchronization per placement/replication rules, repairs, or backfills.
- **Applications:** reconnects, redirects, retries, elevated tail latency during route shifts.
- **Infrastructure:** cross-zone networking, volume snapshots, object storage, logging, monitoring.

### 4.1. Resource Contention Can Be Asymmetric

A source node may have slow disk reads while the target has fast disk writes. Upgrading network bandwidth will not speed up transfer because the bottleneck is **source read**.

Conversely, a target running heavy compaction can drive up write queues and `fsync` latency; the source sits idle while migration crawls.

### 4.2. Data Moving Across Different Fault Domains

Cross-AZ or cross-region transfers face:

- Higher RTT.
- Different effective throughput.
- Provider-specific data-transfer billing.
- Packet loss and retry impact.
- Encryption and compliance requirements.

Verify **current provider pricing and real topology** before forecasting bills; never apply one flat egress rate across all clouds.

---

## 5. First Cost: Actual Bytes Transferred

Let:

- $B_{\text{logical}}$: logical data bytes in the slice being moved.
- $B_{\text{copy}}$: bytes actually sent during initial copy.
- $B_{\text{delta}}$: mutation bytes sent during catch-up.
- $B_{\text{retry}}$: bytes resent due to retries/restarts/verification.
- $B_{\text{aux}}$: metadata, indexes, checksums, or other auxiliary network traffic.

A budget model:

\[
B_{\text{network,total}}
\approx
B_{\text{copy}}+B_{\text{delta}}+B_{\text{retry}}+B_{\text{aux}}.
\]

Never assume:

\[
B_{\text{network,total}}=B_{\text{logical}}.
\]

### 5.1. Compression

If 1 TiB of logical data compresses to 420 GiB on disk, transferred bytes may stay close to compressed size or differ depending on the streaming protocol. Some engines stream compressed SSTables/segments directly; others decode and re-encode.

Therefore, clarify **whether engine metrics report compressed on-disk bytes or uncompressed logical bytes**.

### 5.2. Replication Factor

Suppose a 200 GiB logical shard with $RF=3$ has three replicas. **Relocating one replica** to another node may transfer roughly one 200 GiB copy before overhead.

Never blindly multiply $200\times3$ if the plan creates only **one** new replica. Conversely, a full rebuild/repartition creating multiple copies properly sums across actual new copies created:

\[
B_{\text{baseline}}
=\sum_{\text{new copies }j} B_j.
\]

### 5.3. Retries and Restarts

If a job fails at 70%, the engine may resume from checkpoints or resend portions depending on protocol.

Thus `retry overhead = 0` is overly optimistic for capacity planning, though you should not assume every retry restarts from byte zero either.

### 5.4. Checksums and Metadata

Hashing/checksums add CPU and minor network traffic. Some systems compare digests before shipping payloads, saving bandwidth while still spending disk reads and CPU to compute digests.

### 5.5. Write Deltas

If the moving slice keeps receiving 50 MiB/s of logical mutations, catch-up must ship or replay them. The ratio between logical write rate and log/replication bytes depends on amplification and encoding.

For a 30-minute copy:

\[
B_{\text{changed,logical}}
=50\text{ MiB/s}\times1800\text{ s}
=90,000\text{ MiB}\approx87.9\text{ GiB}.
\]

This is **illustrative logical change volume**, not exact log bytes over the wire.

---

## 6. Second Cost: Transfer Duration Governed by the True Bottleneck

To transfer $B$ bytes at effective rate $v$ bytes/second:

\[
T_{\min}\ge\frac{B}{v}.
\]

Yet $v$ is bounded by the slowest resource:

\[
v_{\text{effective}}
\le
\min(
v_{\text{source-read}},
v_{\text{network}},
v_{\text{destination-write}},
v_{\text{throttle}},
v_{\text{CPU-path}}
).
\]

All quantities must use consistent units, with CPU-path speed expressed in bytes processable per second.

### 6.1. 600 GiB Example

Suppose you must stream **600 GiB** of physical data on a single stream with 150 MiB/s effective bandwidth:

\[
B=600\times1024=614,400\text{ MiB}.
\]

\[
T_{\min}=\frac{614400}{150}
=4096\text{ s}
\approx68.3\text{ minutes}.
\]

This is a **lower bound for the copy phase assuming continuous streaming**; it excludes catch-up, compaction, checkpoints, retries, and cutover.

### 6.2. Do Not Treat 10 Gbps as Default Copy Speed

Nominal 10 Gbps equals roughly:

\[
10^{10}\text{ bit/s}/8
=1.25\times10^9\text{ byte/s}.
\]

Yet TCP/TLS overhead, shared links, CPU, storage, throttling, and foreground traffic leave far less bandwidth dedicated to migration.

Also distinguish `GB` (decimal) from `GiB` (binary):

\[
1\text{ GiB}=2^{30}\text{ bytes},\qquad
1\text{ GB}=10^9\text{ bytes}.
\]

### 6.3. Parallel Jobs

Running 4 jobs each capped at 150 MiB/s **does not prove aggregate throughput reaches 600 MiB/s**. They may share one NIC, one disk, or one storage controller.

Check limits **per node, per link, per volume, and per cluster**. Pushing concurrency past saturation causes queueing and makes total duration **longer**.

### 6.4. Delta Rate and Convergence Condition

Let:

- $r$: rate of new changes requiring catch-up (actual encoded MiB/s).
- $c$: sustainable catch-up apply rate (MiB/s).

If $c\le r$, backlog never drains to zero under steady workload unless writes pause, policies change, capacity increases, or the protocol uses another cutover barrier.

With initial backlog $D$ and steady $c>r$:

\[
T_{\text{catchup}}\approx\frac{D}{c-r}.
\]

Example: $D=60,000$ MiB, $c=140$ MiB/s, $r=80$ MiB/s:

\[
T_{\text{catchup}}\approx\frac{60000}{60}
=1000\text{ s}\approx16.7\text{ minutes}.
\]

This simple estimate assumes constant rates and no churn/compaction altering backlog.

---

## 7. Third Cost: Network Bandwidth and Transfer Billing

A financial estimate can group traffic into:

~~~text
A. Same host/zone
B. Cross-zone, same region
C. Cross-region
D. Via object storage or intermediary network
E. Normal replication traffic
F. Incremental traffic caused by migration
~~~

Not every byte is billed identically. Some services waive one direction or apply special rules; rates vary by region, service type, and contract.

### 7.1. Cost Formula

If a transfer tier costs $p$ currency/GiB over $B$ billable GiB:

\[
C_{\text{network}}=B\times p.
\]

Across multiple tiers:

\[
C_{\text{network,total}}
=\sum_i B_i p_i.
\]

Include when applicable:

- Object storage request/read fees.
- Snapshot export/import fees.
- Extended compute runtime.
- Temporary storage volumes.
- Egress through load balancers/NAT or related networking services.
- Backup/replication growth during rebalancing.

### 7.2. Illustrative Unit Example Without Vendor Pricing

Suppose 700 GiB of billable cross-boundary traffic at an assumed **$0.02/GiB**:

\[
C=700\times0.02=14\text{ USD}.
\]

This is merely unit arithmetic, **not a current cloud price quote**.

### 7.3. Opportunity Cost Matters More Than the Bill

Even when intra-AZ traffic is monetarily free, it consumes network bandwidth that slows foreground requests. Operational costs include **latency, error budgets, throttling, degraded UX, and operator time**.

---

## 8. Fourth Cost: Temporary Storage on Target and Source Nodes

Safe moves usually cannot delete the source copy immediately upon starting. During overlap:

~~~text
Source retains the old copy.
Target accumulates the partial new copy.
Logs of new mutations continue growing.
Snapshots or temporary segments remain pinned.
~~~

Therefore, you need **free disk space well above the final resting data size**.

### 8.1. Disk Headroom Model

For the target node:

- $D_0$: space used before migration.
- $B_{\text{incoming}}$: bytes written to the node.
- $B_{\text{temp}}$: temporary/checkpoint/log/snapshot files generated.
- $B_{\text{compaction}}$: peak space required during compaction/rewrites.
- $G$: expected foreground growth during migration.
- $H$: operational safety reserve required by policy.

Planning condition:

\[
D_{\text{capacity}}
\ge D_0+B_{\text{incoming}}+B_{\text{temp}}
+B_{\text{compaction}}+G+H.
\]

**Avoid double-counting the same bytes** if real metrics already bundle an item. The goal is enumerating concurrent peak contributors, not treating the formula as an engine-specific constant.

### 8.2. 2 TiB Node Example

~~~text
Volume capacity:                    2048 GiB
Used before migration:              1150 GiB
New data to store on node:           420 GiB
Temporary/log/checkpoint peak:       100 GiB
Compaction headroom peak:            180 GiB
Expected foreground growth:           30 GiB
Chosen operational safety reserve:   160 GiB
~~~

Hypothetical total demand:

\[
1150+420+100+180+30+160=2040\text{ GiB}.
\]

This leaves only an **8 GiB margin** under those assumptions. That is dangerously fragile: slightly higher logs/backfill/compaction can fill the volume. Even though it barely fits 2 TiB on paper, operators should **revisit the plan**, add capacity, or reduce concurrent jobs.

### 8.3. The Source Also Has Temporary Storage Costs

The source node may retain:

- Old data until cutover is confirmed.
- WAL or changelogs needed for replay.
- Referenced snapshot/backup files.
- Un-GC'd tombstones or segments.
- Compaction files generated as data continues mutating.

Never check free disk solely on the target.

### 8.4. Deleted Space Does Not Reclaim Instantly

After logical ownership moves, the storage engine may reclaim space via compaction/cleanup later. With snapshots or copy-on-write filesystems, "deleted" files can remain pinned. Disk usage metrics may not drop immediately.

---

## 9. Compaction and Write Amplification

Many NoSQL engines use LSM trees or log-structured storage. New data appends to logs/memtables and flushes to SSTables; compaction merges or rewrites SSTables to optimize reads, purge tombstones, or cap file counts.

### 9.1. Why Does Migration Trigger Extra Compaction?

The target receives a huge influx of new data:

~~~text
Stream 400 GiB SSTable/data
  -> write to storage
  -> must adjust levels/segments
  -> compaction or indexing work
  -> re-read and rewrite portions of data
~~~

Data **transferred once over the wire** can still be **read and rewritten multiple times** on storage before settling.

### 9.2. Write Amplification

One model:

\[
WA=\frac{\text{physical bytes written}}{\text{logical bytes newly accepted}}.
\]

If a workload accepts 100 GiB of logical writes while the engine writes 400 GiB physically in that period, $WA=4$. Actual measurement must specify whether WAL, compaction, replication, and snapshots are included.

During rebalancing, never take a steady-state average WA and treat it as a fixed constant across engines. **SSTable streaming, bulk file ingest, index rebuilds, and compaction follow different paths.**

### 9.3. Read Amplification

Compaction can force reads across extra files/levels while metadata/caches remain unsettled. Source nodes also lose page cache while scanning data to stream.

Thus read latency can rise even when logical QPS stays constant.

### 9.4. IOPS vs. Throughput

- Large file copies skew toward **sequential throughput**.
- Index rebuilds can trigger **random I/O**.
- Journal syncs/foreground writes are sensitive to **`fsync` latency**.
- Compaction simultaneously reads and writes heavy byte volumes.

A volume capable of 1 GiB/s sequential throughput can still choke on random IOPS or write `fsync` deadlines. Measure both **throughput and latency**, not just MB/s.

---

## 10. CPU, Memory, and Cache Are Also Migration Costs

### 10.1. CPU

Migration can consume CPU for:

- Compression/decompression.
- Encryption/TLS.
- Checksums/hashing.
- Serialization and validation.
- Rebuilding indexes or query structures.
- Routing metadata, merges, and bookkeeping.

When CPU already serves foreground queries, adding this work raises queueing delay even before cluster-average CPU hits 100%.

### 10.2. Memory

Source and target need buffers for streaming, chunk tracking, replication backlogs, index builds, and compaction.

Increasing concurrent jobs can:

- Raise heap/off-heap usage.
- Increase GC pressure in JVM-based engines.
- Shrink useful OS page cache.
- Trigger OOMs or sudden backpressure if buffers are undersized.

### 10.3. Cache Pollution on the Source

A full scan on the source reads cold blocks rarely touched by the app, evicting hot blocks from OS page cache or DBMS cache.

Effect:

~~~text
Before migration:
  high cache hit rate, low read p99.

During migration:
  streaming reads cold files, evictions spike.

After migration:
  foreground reads hit disk more often while re-warming.
~~~

### 10.4. Cold Cache on the Target

The target holds data on disk yet its cache starts cold. Cutting over a hot tenant immediately can spike read p99 even when the node has spare CPU.

Some systems support prewarming, gradual routing, cache retention, or pacing strategies; pick what suits the engine without overloading it with reckless "warm-up" scans.

### 10.5. Average Utilization Is Not Enough

To gauge impact, monitor:

- CPU saturation and runnable queues.
- Disk read/write latency.
- Disk queue depth.
- GC pauses or memory pressure.
- Cache hit rate and eviction rate.
- Network retransmits.
- Read/write p95/p99.
- Foreground timeout/retry rates.

---

## 11. Background Load Overlapping During Rebalancing

Not all background tasks originate from migration itself, yet running **concurrently** creates bottlenecks.

| Background task | Role | Typical resources | Risk alongside rebalancing |
|---|---|---|---|
| Compaction | Merge and clean data files | Disk read/write, CPU, temp space | Saturation, disk full |
| Repair / anti-entropy | Sync divergent replicas | Network, disk scans, CPU | Bandwidth contention |
| Backup / snapshot | Protect data | Disk/network/object storage | I/O contention, pinned files |
| Index build | Serve queries | CPU, disk, memory | Loss of headroom |
| CDC / change stream | Propagate changes downstream | Logs, network, queues | Lag and growing retention |
| TTL cleanup / GC | Purge expired data | Compaction, metadata | Delayed reclamation |
| Replica catch-up | Stay current with source | Network/disk/logs | Migration fails to converge |
| Rebuild materialized view | Sync read models | CPU, writes, network | Higher amplification |
| Data validation | Checksums, comparisons | CPU and disk reads | Foreground cache eviction |

### 11.1. Never Disable All Background Tasks

Arbitrarily disabling repair/compaction/backups elevates risk:

- Tombstones or garbage files bloat.
- Replicas drift for long periods.
- Backup RPO breaches targets.
- Log retention grows until disk fills.
- Future read performance degrades severely.

Use **informed scheduling and throttling**, not a blanket "disable background" switch.

### 11.2. Resource Budgets Are Finite

If a node has 1,000 MiB/s of usable disk throughput in benchmarks and foreground uses 500 MiB/s, never blindly hand the remaining 500 MiB/s to migration. Reserve headroom for bursts, compaction, journals, and variance.

One model:

\[
v_{\text{migration,budget}}
\le
v_{\text{safe-capacity}}
-
v_{\text{foreground,peak}}
-
v_{\text{mandatory-background}}
-
v_{\text{reserve}}.
\]

All rates must share the same unit and resource. Because latency turns non-linear near saturation, still verify throughput budgets via p99 and queue depth.

### 11.3. Prioritize Foreground While Still Making Progress

Giving foreground 100% absolute priority can starve migration forever under high traffic. Over-prioritizing migration breaks user SLOs.

Establish goal-driven fairness:

- Keep foreground under latency/error thresholds.
- Grant a minimum migration floor when safe.
- Throttle migration down automatically when p99 or compaction backlogs rise.
- Enforce maintenance windows or deadlines for high-risk shards before saturation hits.

---

## 12. Backfill, WAL/CDC, and "Chasing a Moving Target"

A shard keeps taking writes while moving. The initial snapshot captures one instant; bringing the target up to date requires applying deltas.

~~~mermaid
sequenceDiagram
    participant Client
    participant Src as Source
    participant Log as WAL / change stream
    participant Dst as Destination

    Src->>Dst: Initial data copy at checkpoint K
    Client->>Src: Write event K+1
    Src->>Log: Record K+1
    Client->>Src: Write event K+2
    Src->>Log: Record K+2
    Log->>Dst: Replay K+1, K+2
    Dst-->>Src: Caught up to required point
    Src->>Dst: Cutover via engine protocol
~~~

This diagram illustrates one design family. Some engines use replication streams, CDC, or snapshot streaming with their own protocols rather than literal WAL replay.

### 12.1. Ordering of Delta Application

If a key sees:

~~~text
K+1: status = PENDING
K+2: status = PAID
~~~

the destination must never apply `K+2` followed by `K+1` and end up at `PENDING` when the source committed `PAID`, unless version/conflict rules explicitly guard against it. Engine protocols must preserve order or version/causality within scope.

### 12.2. Catch-Up Backlog

If write rates spike during a promo, backlog can grow even after initial copy completes.

Useful metrics:

~~~text
oldestUnappliedChangeAge
changeLogBytesPending
lastAppliedSequence
sourceCommitPoint
catchupBytesPerSecond
~~~

Actual metric names depend on the engine. **Never treat "percent data copied = 100%" as proof of safe cutover.**

### 12.3. Changelog Retention

If the destination falls too far behind, logs needed for replay may expire under retention policies, forcing a full rebuild/re-copy. When planning windows, check:

\[
T_{\text{copy}}+T_{\text{catchup}}
<
T_{\text{safe log retention}}
\]

under your assumptions. Not every engine has a simple fixed log retention time, yet the principle holds: **logs must outlive catch-up**.

### 12.4. Dual-Write Does Not Solve It Automatically

Some application migrations dual-write to source and target. That introduces failure modes:

- Source succeeds, target fails.
- Target succeeds, source times out.
- Two writes to the same key arrive out of order.
- Retries create duplicate side effects.
- Reads switch too early.
- Rollback does not know which store is fresher.

Dual-writing demands idempotency, versioning/ordering, recovery, and cutover contracts; two consecutive API calls are not a transaction.

---

## 13. Cutover: Transferring Ownership Is Not Flipping a Boolean

This is the easiest stage to introduce correctness bugs if managing sharding yourself.

~~~text
Source owner: node A
Destination candidate: node D

Before cutover: A owns authoritative writes.
After cutover:  D owns authoritative writes.
~~~

If both A and D believe they own writes concurrently, the same key can diverge without valid ordering or merging.

### 13.1. Ownership Epoch or Generation

A design can use monotonically increasing epochs:

~~~text
epoch 51: A is owner
epoch 52: D is owner
~~~

Requests carrying an old epoch are rejected/redirected per protocol; metadata updates require consensus/consistency to avoid split-brain.

### 13.2. Fencing

An old owner can pause (e.g., GC/VM stall) and wake up after its lease/epoch expired. **Fencing tokens** let the target detect and reject stale operations.

Never assume a lock TTL guarantees the old process actually stopped.

### 13.3. Stale Routers

Client/route caches may still hold old placement. Verify how the DBMS handles:

- Redirects.
- Controlled retries.
- Metadata refreshes.
- Blocking reads/writes on deposed owners.
- In-flight requests at cutover.

Never hard-code node addresses in applications when the database provides a supported routing layer.

### 13.4. Rollback

If you must revert to the old source post-cutover, plan how **new writes committed on the destination** move back without loss or inversion.

Rolling back an ownership-transferred migration is never just flipping routing back to Node A once A has fallen behind D.

### 13.5. Completeness and Verification

Depending on the engine, verify counts, versions/checksums, log positions, or validation markers before/after cutover.

Yet a checksum at snapshot K does not prove the target holds writes after K. **Data validation must bind to a specific consistency point/epoch.**

---

## 14. Hotspots: Balanced Storage Does Not Mean Balanced Load

A four-shard cluster where each shard holds 250 GiB:

~~~text
Shard A: 250 GiB,    500 QPS
Shard B: 250 GiB,    600 QPS
Shard C: 250 GiB,    700 QPS
Shard D: 250 GiB, 35,000 QPS
~~~

By storage, the cluster is **perfectly balanced**. By workload, Shard D is a severe hotspot.

### 14.1. Data Skew vs. Workload Skew

- **Data skew:** uneven bytes/partition counts.
- **Read skew:** one key group receives heavy reads.
- **Write skew:** one key/range receives heavy writes.
- **CPU skew:** concentrated expensive queries/indexes/compaction.
- **Network skew:** one node transmits/receives disproportionate traffic.
- **Storage I/O skew:** high IOPS/latency despite modest byte footprint.

Rebalancing driven solely by disk utilization may move data evenly **without balancing load**.

### 14.2. Hot Keys Cannot Be Solved by Adding Nodes Alone

If 80% of writes hit one key, hash partitioning still maps it to one owner/consensus group. Adding nodes cannot split writes to the same key without changing concurrency or partitioning models.

Options to consider:

- Cache staleness-tolerant reads.
- Sharded counters/escrow quotas when invariants permit.
- Sub-key/bucket partitioning with merge logic.
- Coalescing/batching writes.
- Offloading analytical workloads.
- Changing access patterns/indexes.
- Admission control/rate limiting.

Each trades off complexity and consistency. For instance, sharded counters boost throughput yet require exact summing or allocation bounds.

### 14.3. Moving a Hot Shard May Just Relocate the Heat

Moving Shard D from Node 4 to Node 5 can immediately overheat Node 5. Rebalancing succeeded in placement yet **did not reduce the shard's load**.

### 14.4. Account for Load Over Time

A shard hot during peak hours and cool at night can trigger back-and-forth rebalancing if algorithms are overly twitchy.

Use:

- Smoothing windows.
- Hysteresis/thresholds.
- Post-migration cooldowns.
- Separating sustained load from brief spikes.
- Comparing migration cost against expected gain.

---

## 15. Picking the Target: More Than "Lowest Disk Usage"

A sound placement algorithm weighs multiple dimensions:

| Criterion | Question |
|---|---|
| Free disk | Does target have enough space after temp/compaction peaks? |
| CPU/Memory | Is headroom sufficient for caches, indexes, and foreground? |
| Network | Does the source–target link have spare bandwidth? |
| Disk IOPS | Can target sustain writes + compaction? |
| Hot workload | Will placing this shard there create a new hotspot? |
| Failure domain | Could sibling replicas land in the same zone/rack? |
| Tenant isolation | Does it violate workload/placement policies? |
| Data residency | Is cross-region/country transfer permitted? |
| Maintenance | Is target scheduled for restart/upgrade soon? |
| Routing locality | Where are users located; will RTT shift? |
| Recovery | If the transfer fails, does a safe copy remain? |
| Cost | Are added network/storage/compute costs acceptable? |

### 15.1. Replication Factor Does Not Replace Topology

$RF=3$ with all three copies in one failure domain offers weak protection when that domain fails. Rebalancing must preserve engine placement constraints.

### 15.2. An "Empty" Target May Be Unhealthy

A freshly booted node has little data yet cold caches, active index rebuilds, or anomalous disk latency. Flooding it with too many shards at once can worsen an incident.

### 15.3. Prioritize Risk

Moving data to rescue a nearly full node is urgent; rebalancing from 60% to 55% disk usage is cosmetic. Weigh migration risk/impact against **the risk of not moving**.

---

## 16. Throttling and QoS: Protecting SLOs During Rebalancing

A migration policy is not merely "max MB/s." Combine **transfer rate, concurrency, foreground load, and storage state**.

### 16.1. Common Control Knobs

- Per-node bytes/s cap.
- Max concurrent shard/range migrations.
- Max streaming threads/connections.
- Nighttime or off-peak scheduling windows.
- Pause when free disk drops below floor.
- Pause when foreground p99 breaches SLO.
- Throttle down when compaction backlogs/replication lag climb.
- Adjust batch or chunk sizes as supported by the engine.
- Prioritize urgent migrations (full nodes) over cosmetic rebalancing.

### 16.2. Conceptual Controller

~~~text
Every control interval:
  Observe foreground p99, error rate,
          destination free disk, CPU, IOPS,
          compaction backlog, replica lag.

  If emergency disk risk or correctness risk:
      stop admitting new migrations.

  Else if foreground p99 > SLO or errors increase:
      reduce migration concurrency/bandwidth.

  Else if backlog stable and sufficient headroom:
      increase migration budget gradually.

  Enforce minimum hold period before changing rate.
~~~

This is **policy pseudocode**, not a production-ready closed-loop controller. Tune thresholds in staging accounting for feedback delay to prevent oscillation.

### 16.3. Hysteresis

If p99 hovers near 200 ms, adjusting migration speed every second causes oscillation. Use:

- Separate raise and lower thresholds.
- Multi-sample observation windows.
- Cooldowns.
- Step-size limits.
- Separating migration-induced degradation from normal traffic spikes.

### 16.4. Budget Foreground First

An illustrative policy:

~~~text
Foreground p99 target:    200 ms
Error rate budget:          < 0.2%
Disk free floor:            >= 20%
Network migration cap:     150 MiB/s/node
Concurrent incoming jobs:  1 per destination
~~~

These are **hypothetical discussion numbers**, not fixed recommended defaults. Actual SLOs, data sizes, and IOPS dictate real settings.

### 16.5. SLOs May Force Changing the Plan

If a source node sits at 95% disk usage, throttling too low risks running out of disk before finishing. Choose a safer alternative:

- Expand storage first.
- Add capacity or trim retention per policy.
- Defer non-urgent workloads.
- Evacuate the highest-impact shards first.
- Enter scheduled maintenance with clear user notice if needed.

Never treat "zero user impact" as an absolute rule when the cluster itself faces imminent failure; balance competing risks.

---

## 17. Forecasting Peak Temporary Space Across Concurrent Jobs

Suppose a target node receives three migrations, each requiring:

~~~text
Shard A: 180 GiB
Shard B: 240 GiB
Shard C: 200 GiB
~~~

Running concurrently can raise peak temporary space above sequential execution, though peak is **not necessarily** the sum of all individual peaks if phases do not overlap; model the schedule.

### 17.1. Schedule Model

Let $x_j(t)$ be temporary+incoming space migration $j$ occupies on the target at time $t$.

\[
D_{\text{used}}(t)
=
D_{\text{base}}(t)+\sum_j x_j(t)+D_{\text{other-temp}}(t).
\]

Safety condition:

\[
\max_t D_{\text{used}}(t)
\le D_{\text{capacity}}-H.
\]

This is why you must plan for **time-varying peak usage**, not just final resting bytes.

### 17.2. Sequential vs. Parallel Copy

**Sequential:**

- Lower peak network and disk pressure.
- Easier fault diagnosis.
- Longer total wall-clock batch time.

**Parallel:**

- Utilizes multiple independent sources/targets.
- Finishes faster when spare resources exist.
- Raises peak I/O, memory, temporary space, and coordination complexity.

### 17.3. Batching by Failure Domain

Moving multiple replicas of the same shard or multiple critical shards in one zone concurrently shrinks fault tolerance during that window.

Schedulers must respect **replica safety constraints** and cap concurrent moves per failure domain—not just disk capacity.

---

## 18. Capacity Math When Adding Nodes

Suppose a 6-node cluster averages 1.2 TiB of physical data per node. Ignoring skew and overhead for illustration:

\[
D_{\text{physical,total}}
=6\times1.2=7.2\text{ TiB}.
\]

Adding 2 nodes, if evenly spread across 8 nodes:

\[
D_{\text{target,node}}
=\frac{7.2}{8}=0.9\text{ TiB}.
\]

The two new nodes receive roughly:

\[
2\times0.9=1.8\text{ TiB}
\]

**of physical data**, assuming topology and placement allow even spread and total replica count stays unchanged.

### 18.1. Do Not Multiply by RF Again

If 7.2 TiB is already **cluster-wide physical stored bytes**, replicas are already included in that measurement. Multiplying by $RF=3$ again double-counts.

If the input is **unique logical bytes**, include replica counts and storage overhead when budgeting physical space.

### 18.2. Source Reads and Destination Writes

To relocate 1.8 TiB of physical stored bytes:

- Roughly 1.8 TiB must land on targets.
- Sources may read comparable or different amounts depending on protocol/indexes/checksums.
- Network carries comparable, higher, or lower bytes depending on compression, copy sources, retries, and deltas.
- Old nodes may not reclaim space immediately.

### 18.3. Duration Depends on Placement

If total incoming is 1.8 TiB yet both target nodes share one 200 MiB/s network uplink, the lower bound differs completely from each node having an independent 200 MiB/s link.

Estimates must identify **shared bottlenecks**, not blindly divide by new node count.

### 18.4. Changing RF Changes the Problem

Adding nodes while also raising RF from 2 to 3 increases total physical stored bytes sharply—you cannot model it as "simply spreading existing data." Separate **new replica creation** from **relocating existing replicas**.

---

## 19. A Rebalancing Estimation Worksheet

A plan can track:

| Parameter | Symbol | Example | Measurement source |
|---|---|---|---|
| Physical bytes to copy | $B$ | 600 GiB | Engine/shard metrics |
| Effective throttle | $v_t$ | 150 MiB/s | Config/benchmarks |
| Source read sustainable | $v_s$ | 250 MiB/s | Storage telemetry |
| Destination write sustainable | $v_d$ | 210 MiB/s | Storage telemetry |
| Network sustainable | $v_n$ | 190 MiB/s | Network telemetry |
| Change generation rate | $r$ | 50 MiB/s | WAL/CDC metrics |
| Catch-up processing | $c$ | 130 MiB/s | Staging test |
| Peak temp headroom | $H_t$ | 160 GiB | Engine/filesystem |
| Concurrent jobs | $J$ | 2 | Scheduler |
| Foreground p99 target | $L$ | 200 ms | Product SLO |
| Source/dest AZ | — | AZ-A → AZ-B | Placement |
| Cross-AZ billable bytes | — | Must measure | Cloud cost data |

### 19.1. Minimum Copy Time

With four limits:

\[
v_{\text{effective}}
\le \min(150,250,210,190)=150\text{ MiB/s}.
\]

\[
T_{\text{copy,min}}
\ge\frac{600\times1024}{150}
=4096\text{ s}.
\]

Do not promise a completion time yet because catch-up, disk/CPU contention, retries, and cutover are excluded.

### 19.2. Catch-Up

If post-copy backlog is 45 GiB:

\[
D=45\times1024=46080\text{ MiB},
\]

\[
T_{\text{catchup}}
\approx\frac{46080}{130-50}
=576\text{ s}\approx9.6\text{ minutes}.
\]

Thus ideal duration for those two phases is already ~**77.9 minutes**, before verification/cutover/cleanup and rate variance. This is a modeling example only.

### 19.3. Total Budget

Track three figures separately:

1. **Network bytes**: copy + delta + retries + overhead.
2. **Disk temporary peak**: overlap state on source and target.
3. **Calendar time / SLO risk**: how long background work contends with foreground traffic.

Never derive one figure from the other two using a generic rule-of-thumb multiplier.

---

## 20. Java Example: Lower-Bound Estimator Tool

Since this module is in the Java track, we can package the basic formulas into a planning helper.

~~~java
public final class RebalanceEstimate {

    private RebalanceEstimate() {
    }

    public record Inputs(
        double gibToCopy,
        double sourceReadMibPerSec,
        double networkMibPerSec,
        double destinationWriteMibPerSec,
        double migrationCapMibPerSec
    ) {
    }

    public static double effectiveMibPerSec(Inputs in) {
        if (in.gibToCopy() < 0
                || in.sourceReadMibPerSec() <= 0
                || in.networkMibPerSec() <= 0
                || in.destinationWriteMibPerSec() <= 0
                || in.migrationCapMibPerSec() <= 0) {
            throw new IllegalArgumentException("Invalid estimate inputs");
        }

        return Math.min(
            Math.min(
                in.sourceReadMibPerSec(),
                in.networkMibPerSec()
            ),
            Math.min(
                in.destinationWriteMibPerSec(),
                in.migrationCapMibPerSec()
            )
        );
    }

    public static double copyLowerBoundSeconds(Inputs in) {
        double mib = in.gibToCopy() * 1024.0;
        return mib / effectiveMibPerSec(in);
    }

    public static double catchupSeconds(
        double pendingMib,
        double catchupMibPerSec,
        double newChangesMibPerSec
    ) {
        if (pendingMib < 0
                || catchupMibPerSec <= newChangesMibPerSec
                || newChangesMibPerSec < 0) {
            throw new IllegalArgumentException(
                "Catch-up cannot converge under supplied rates"
            );
        }
        return pendingMib /
            (catchupMibPerSec - newChangesMibPerSec);
    }

    public static void main(String[] args) {
        Inputs in = new Inputs(
            600.0, 250.0, 190.0, 210.0, 150.0
        );

        double copySeconds = copyLowerBoundSeconds(in);
        double catchupSeconds = catchupSeconds(
            45.0 * 1024.0, 130.0, 50.0
        );

        System.out.printf(
            "Copy lower bound: %.1f minutes%n",
            copySeconds / 60.0
        );

        System.out.printf(
            "Catch-up estimate: %.1f minutes%n",
            catchupSeconds / 60.0
        );
    }
}
~~~

### 20.1. Tool Limitations

- Uses `double` for planning illustration, not exact decimal financial calculations.
- Assumes constant rates.
- Does not model retries/compaction/cache/metadata.
- `copyLowerBoundSeconds` is not a p95/p99 forecast or production ETA.
- Does not schedule multiple jobs sharing disks/NICs.
- Does not replace real DBMS metrics/benchmarks.

### 20.2. Avoid Misleading Method Names

Never name the method `guaranteedFinishSeconds()` because the model gives no duration guarantee. `copyLowerBoundSeconds()` is accurate: **minimum under stated assumptions**.

---

## 21. MongoDB: Chunk/Range Balancing and Workload Impact

In a MongoDB sharded cluster, data distributes by shard key and ranges/chunks; the balancer and migrations relocate ranges to meet placement goals.

### 21.1. What to Monitor

- Chunk/range counts or byte volume to move.
- Data/load skew across shards.
- Source/target nodes and disk headroom.
- Migration speed and catch-up duration.
- Query routing during placement transitions.
- Index/working set and cache behavior.
- Read/write latency on involved shards.
- Balancer activity and migration errors.

MongoDB operational mechanics and options **evolve across versions**; never assume parameter names or migration algorithms from an older release match your current release.

### 21.2. Logical Data vs. Bytes Transferred

A range holding 100 GiB of logical documents does not mean exactly 100 GiB over the wire. Storage compression, indexes, oplog catch-up, verification, retries, and engine copy mechanics alter actual traffic.

### 21.3. Moving a Hot Range

On high-traffic ranges, initial copy may finish while catch-up stays heavy. The target also lacks the source's warm cache.

**Rebalancing does not lower a hot key's QPS** if the key stays in one single-owner range. Spreading load may require shard-key/bucketing redesigns aligned with the workload.

### 21.4. Queries During Migration

Routers maintain placement metadata and interact with cluster protocols during ownership transitions. Never build a direct-to-shard router that bypasses MongoDB's metadata epochs and migration handling.

### 21.5. Safe Plan

Consult version-specific monitoring and docs to bound migration speed/limits. Canary with a small range, watching p99, disk, network, and errors before scaling out moves.

---

## 22. Cassandra: Bootstrap, Streaming, Repair, and Compaction

Cassandra distributes partitions by token and replication strategy; adding or removing nodes triggers bootstrap/decommission streaming of ranges/SSTables.

### 22.1. Bootstrapping a New Node

A new node streams data from existing replicas to assume its assigned token ranges. Capacity-wise:

~~~text
Source node:
  disk read + stream out

New node:
  stream in + disk write

Cluster:
  placement/ownership update + replication safety
~~~

### 22.2. Vnodes and Range Counts

Virtual nodes split ownership into many token ranges, meaning one node can interact with many ranges and multiple streaming sources. Vnode/token layout shapes scheduling and management cost.

Never equate "adding one node" with a single linear stream from one source.

### 22.3. Compaction

Cassandra uses SSTables and compaction strategies. After streaming/flushes, compaction continues consuming disk/CPU and needs headroom.

Beyond streamed bytes, monitor:

- Pending compactions.
- Disk read/write utilization.
- Memtable flushes/backpressure.
- Commit log pressure.
- Partition size distribution.
- Read/write p99.
- Streaming sessions and failures.

### 22.4. Repair Differs from Bootstrap

Repair/anti-entropy verifies and restores replica convergence; it generates extra disk/network load and is distinct from bootstrapping. Schedule repair and migrations per cluster policy—never disable repair indefinitely.

### 22.5. Locality and Cross-DC

Per-datacenter replication factors and consistency levels shape placement and traffic. Streaming across cross-DC links carries very different cost and RTT from intra-DC transfers.

### 22.6. Hot Partitions

Cassandra's partition key dictates routing. If one partition is huge/hot, rebalancing token ownership moves the hotspot to another node without subdividing that partition. Revisit data modeling/bucketing when required by workload.

---

## 23. Elasticsearch/OpenSearch: Shard Relocation and Cold Caches

Elasticsearch/OpenSearch store data in primary/replica shards. Rebalancing or relocation moves shard copies between nodes.

### 23.1. Work Generated

- Copying relevant index segments/files.
- Recovery and replaying new operations per protocol.
- Verifying shard readiness.
- Updating shard allocation/routing.
- Warming query caches/OS page cache on the new node.
- Ongoing segment merges post-move.

### 23.2. Recovery Throttling and Concurrency

Search engines provide settings limiting recovery speed/concurrency or concurrent shard moves, though exact setting names and semantics vary by version.

Too low: rebalancing drags on.

Too high: search/indexing latency spikes, disk/network saturate, and target nodes overload.

### 23.3. Search Fan-Out Amplifies Tail Latency Risk

A search hits multiple shard groups; if one recovering shard responds slowly, overall search slows down depending on execution and timeout policies.

### 23.4. Cache Warm-Up

A newly moved shard holds the full index on disk yet lacks the old shard's warm caches. Post-relocation, p99 gradually settles as foreground queries warm page/query caches. Never stop watching right at "relocation finished."

### 23.5. Too Many Small Shards Also Cost

Indices with excessive tiny shards incur high metadata, recovery concurrency, and heap overhead. Conversely, oversized shards suffer slow recovery and hotspots. Size shard counts from workload, retention, and recovery goals—not an arbitrary industry number.

---

## 24. Redis Cluster: Moving Slots and Keys

Redis Cluster distributes keys across hash slots. Resharding transfers slot ownership and the keys within those slots from one node to another.

### 24.1. Routing During Slot Migration

Redis Cluster-compliant clients handle protocol redirects like `MOVED` and `ASK` when placement shifts.

Never hard-code `slot → hostname` mappings permanently inside applications.

### 24.2. Big Keys

A huge key or large data structure makes migrating even one key consume substantial time, CPU, network, and memory.

"Moving just one slot" does not imply small bytes when key/value sizes are skewed.

### 24.3. Hash Tags and Hotspots

Keys sharing a hash tag co-locate in one slot to enable multi-key operations. That provides locality yet can overheat one slot and hinder workload splitting.

### 24.4. Persistence and Failover

Redis primary/replica setups and persistence (RDB/AOF) have distinct semantics. Successful slot movement does not by itself prove every write survives a node crash.

Understand key transfer states, client retries, and multi-key atomic operation limits in Redis Cluster.

### 24.5. Do Not Confuse Self-Managed Commands With Managed Services

When Redis runs via a managed service, balancer/resharding controls differ from self-hosted clusters. Check the exact environment's limits and tools.

---

## 25. DynamoDB and Managed Services: You Cannot Always Move Partitions Manually

DynamoDB manages physical partition splitting and storage/capacity distribution at the service layer. Applications have no universal "move shard X from node A to node B" API like self-managed engines.

### 25.1. Hotspots Still Matter

Skewed partition-key design concentrates traffic. Key indicators:

- Throttled requests.
- Partition-key distribution or Contributor Insights if enabled.
- Read/write capacity consumption.
- Latency.
- Hot keys/ranges.
- GSI write/query workload.

### 25.2. Trade-Offs at the Data-Model Layer

If one partition key attracts too much traffic, the application may need:

- Write sharding with synthetic suffixes.
- Time buckets.
- Caching.
- Separate access patterns/indexes.
- Pre-aggregation.
- Idempotent cross-bucket read/merges.

These carry **backfill, temporary storage, index write amplification, and dual-read/dual-write costs** even when the engine manages physical partitions.

### 25.3. Managed Does Not Mean Zero Cost or Zero Lag

Adding indexes, exporting data, rebuilding read models, migrating tables, or changing key schemas still incurs:

- Read/write capacity consumption.
- Temporary storage growth.
- CDC/stream traffic.
- Object storage costs.
- Backfill duration.
- Eventual consistency lag.

Do not expect to observe or manually steer internal physical shard movements.

### 25.4. Costing

Use published pricing, quotas, capacity modes, and features **for your exact service and region**—never extrapolate directly from self-managed node costs.

---

## 26. Rebalancing and Secondary Indexes / Read Models

One NoSQL schema often feeds multiple read models across access patterns:

~~~text
Order source collection
  -> GSI / materialized view
  -> Search index
  -> Analytics pipeline
  -> Cache
~~~

### 26.1. Backfills Load the Source

Rebuilding an index or read model often scans huge source volumes. Running it alongside rebalancing hits the source with both streaming **and** backfill scans.

### 26.2. Change-Stream Lag

During backfill, the source keeps mutating. Read models must consume from a checkpoint, deduplicate, preserve ordering within business scope, and catch up.

### 26.3. Temporary Storage on Downstream Targets

Search/analytics systems may hold both old and new indexes during rebuilds or blue/green swaps. Temporary storage costs can arise **outside the source database**.

### 26.4. Balancing the Source Does Not Automatically Balance Read Models

A cleanly resharded source DB does not mean GSIs or search shards are balanced. Each system has its own placement and hotspots.

### 26.5. Verify Freshness

Never treat "source rebalance completed" as proof that search/indexes are fresh. Monitor each read model's own watermarks/lag.

---

## 27. Operational Risks and Responses

| Incident | Symptom | Risk | Response direction |
|---|---|---|---|
| Network saturation | High egress, retransmits, p99 spikes | Foreground timeouts | Lower concurrency/rate, check topology |
| Low target disk | Free space plunging | Disk full, write failures | Pause admission, add space, check temp |
| Overloaded source disk reads | High read latency/queues | Slow API reads | Throttle streaming, halt other scans |
| Compaction backlog | High pending compactions | Read/write amplification | Pace migration, plan capacity |
| Growing CDC/replica lag | Lag breaches SLO | Stale read models, slow catch-up | Throttle source load, boost catch-up |
| Cutover fails to converge | Delta backlog not shrinking | Cannot safely hand off owner | Check $c>r$, protocol, throttling |
| Cache hit rate drops | Misses surge post-relocation | High p99 after cutover | Gradual warm-up/traffic ramp |
| Hot shard moved | High QPS shifts to target | Hotspot unsolved | Revisit partitioning model |
| Retry storm | Request/stream retries surge | Amplified load | Backoff/jitter, budgets, fix root cause |
| Stale routing metadata | Redirects/errors climb | Wrong-owner reads/writes if protocol weak | Refresh router metadata |
| Delayed backups | Backup age climbs | RPO breaches target | Reschedule background tasks, protect backups |
| Blocked repairs | Anti-entropy backlog grows | Replica divergence | Ensure sufficient scheduling and quotas |
| Single-zone overplacement | Replicas packed in one zone | Weakened fault tolerance | Check placement/failure domains |
| Cost spike | Network/storage bills surge | Budget overrun | Update traffic estimates, schedule wisely |

### 27.1. Prioritize Data Safety

If you suspect two owners are accepting authoritative writes or catch-up applied out of order, never crank up transfer speed just to "finish fast." Enforce safe protocols, use official tooling, and pause migration if necessary.

### 27.2. Disk-Full Failures Cascade

Running out of disk breaks journals/compaction/replication and complicates recovery. Therefore, **disk headroom is a pre-flight gate**, not a metric checked only afterward.

### 27.3. Never Break Production Just to Test

Destructive fault injection—dropping networks, killing processes, or filling disks—belongs in authorized staging/test environments or approved production game days with clear rollback plans.

---

## 28. Monitoring: Which Dashboards Are Essential?

A rebalancing dashboard must combine **progress milestones** with **foreground impact**.

| Category | Metrics | Question |
|---|---|---|
| Progress | Bytes moved, remaining, per-job state | How much has moved? |
| Throughput | Effective MiB/s, retry rate | Is it throttled or resending? |
| Network | In/out per node, cross-zone bytes | Which link is saturated? |
| Storage | Used/free/temp bytes, disk read/write | Is headroom sufficient? |
| I/O latency | `fsync` p99, read/write queues | Are foreground ops starved for I/O? |
| Background | Compaction, repair, backup backlogs | Is maintenance piling up? |
| Catch-up | Lag bytes/time, applied sequence | Is target catching up to source? |
| CPU | User/system CPU, throttling | Are compression/checksums too heavy? |
| Memory | Cache hit/miss, GC, buffer usage | Are caches evicting hot data? |
| Foreground | Read/write p95/p99, timeouts, 5xx | Are users impacted? |
| Routing | Redirects, stale metadata, owner epoch | Is cutover safe? |
| Placement | Bytes/QPS per shard, replicas by zone | Is balance actually achieved? |
| Completeness | Validation errors, mismatch counts | Any missing or corrupt data? |
| Cost | Cross-zone egress, snapshot/temp storage | What extra cost is incurred? |
| Recovery | Backup age, restore checkpoints | Is recoverability intact? |

### 28.1. Do Not Look Only at Percent Complete

If a dashboard reports:

~~~text
Copy phase: 100%
Catch-up lag: 95 GiB
Temporary disk free: 5%
Compaction backlog: growing
~~~

the migration is **far from safely complete** despite 100% copy progress.

### 28.2. Break Down by Source and Destination

A 50% cluster-wide CPU average can hide a target node hitting 100% disk utilization.

Drill down by:

- Node.
- Shard/range.
- Tenant where feasible.
- AZ/region.
- Workload class.
- Before/during/after migration timestamps.

### 28.3. Measure Effectiveness Post-Move

Success is not merely "zero pending bytes." Compare:

- Before/after storage skew.
- Before/after QPS/IOPS skew.
- Before/after API p99.
- Disk headroom.
- Repair/compaction backlog.
- Cache warm-up.
- Actual bytes transferred and duration.
- Incurred cost.

---

## 29. Step-by-Step Rebalancing Runbook

### Step 1 — Clarify the Driver

- Node nearing full disk?
- Adding capacity nodes?
- QPS hotspot?
- Placement/failure-domain fix?
- Decommissioning?
- Shard-key change for access patterns?

**Never use one generic data move to treat every hotspot type.**

### Step 2 — Lock Scope

Document:

~~~text
Source:
Destination:
Logical shards/ranges:
Replica copies actually moving:
Physical bytes expected:
Foreground QPS and write rate:
Cross-AZ/region boundaries:
Migration window:
Owner/route cutover protocol:
Rollback/repair approach:
~~~

### Step 3 — Estimate Headroom

Evaluate disk, CPU, memory, network, IOPS, log retention, replica counts, and failure domains on both source and destination.

### Step 4 — Set Safety Guardrails

Example:

~~~yaml
migrationPolicy:
  maxConcurrentIncomingPerNode: 1
  migrationNetworkCapMiBps: 100
  pauseOnForegroundP99Ms: 250
  pauseOnDiskFreeBelowPercent: 20
  stopOnReplicaSafetyViolation: true
  requireRoutingMetadataHealthy: true
~~~

This is an **illustrative internal policy template**, not a config file automatically understood by every NoSQL DBMS. Pick thresholds from real SLO data.

### Step 5 — Run a Canary

Move one small shard/range and watch:

- Actual vs. estimated rate.
- Temporary disk peak.
- Source/target IOPS.
- Foreground p99.
- Catch-up.
- Cleanup.
- Recovery on injected errors.

### Step 6 — Scale Out in Waves

Raise concurrency only when metrics allow—never just because the first job showed no errors. Schedule waves to avoid moving multiple critical replicas concurrently.

### Step 7 — Verify Cutover

Use DBMS-native verification states: ownership, epochs, catch-up, successful migration status, and query correctness. Never delete source copies manually.

### Step 8 — Monitor Post-Move

Observe at least a full workload cycle or cache warm-up/compaction settling period; never stop watching the moment the control plane reports success.

### Step 9 — Clean Up per Protocol

Let the engine reclaim old/temporary data; verify backups and repairs stay on schedule. Avoid touching internal storage files manually.

### Step 10 — Record Actuals

Compare:

~~~text
Estimated bytes vs actual bytes
Estimated hours vs actual hours
Peak temp disk vs plan
User p99 impact
Failures/retries
Cost vs budget
Balance improvement
~~~

Those actuals sharpen your next forecast.

---

## 30. Exercise 1: Calculating Transfer Time With Explicit Units

A migration must transfer **480 GiB** of physical data. Measured rates:

~~~text
Source read:       300 MiB/s
Network usable:    180 MiB/s
Destination write: 220 MiB/s
Migration cap:     120 MiB/s
~~~

Answer:

1. What is the bottleneck in this simple model?
2. What is the copy lower bound?
3. If the cap rises to 200 MiB/s while destination remains 220 MiB/s, what becomes the bottleneck?
4. If two jobs run to the same destination, can you simply sum each job's cap?
5. Which cost components are excluded here?

### Solution Hint

Initially:

\[
v=\min(300,180,220,120)=120\text{ MiB/s}.
\]

\[
T_{\min}=\frac{480\times1024}{120}
=4096\text{ s}\approx68.3\text{ minutes}.
\]

Raising `migration cap` alone to 200 MiB/s makes usable network (180 MiB/s) the bottleneck; you do not reach 200. Two jobs sharing one target must share its resources.

---

## 31. Exercise 2: Disk Headroom

A node has a **2 TiB** volume:

~~~text
Currently used:         1.20 TiB
Incoming replica:        420 GiB
Temp files:              110 GiB
Compaction reserve:      170 GiB
Foreground growth:        40 GiB
Safety reserve policy:   160 GiB
~~~

Tasks:

1. Convert 1.20 TiB to GiB.
2. Sum peak usage assuming all demands overlap concurrently.
3. How many GiB remain (or short) relative to 2 TiB?
4. If usage exceeds capacity, how can you lower concurrency or expand disk?
5. Why might deleting old source copies not immediately free disk space?

Hint:

\[
1.20\text{ TiB}=1228.8\text{ GiB}.
\]

\[
D_{\text{plan}}=1228.8+420+110+170+40+160
=2128.8\text{ GiB}.
\]

Volume capacity is $2\text{ TiB} = 2048\text{ GiB}$, so the plan is **short by ~80.8 GiB** under this model. Do not proceed under these assumptions.

---

## 32. Exercise 3: Write Deltas and Catch-Up

Assumptions:

~~~text
Copy finished with 120 GiB delta backlog remaining.
Source generates new changes: 80 MiB/s.
Target can replay:           160 MiB/s.
~~~

1. What is the net backlog drain rate?
2. What is the ideal catch-up duration?
3. What happens if the source rises to 180 MiB/s while target stays at 160 MiB/s?
4. If log retention is insufficient, what risk arises?
5. Which metrics and guardrails are needed?

### Hint

\[
T\approx\frac{120\times1024}{160-80}
=1536\text{ s}\approx25.6\text{ minutes}.
\]

When change generation (180 MiB/s) exceeds replay capacity (160 MiB/s), backlog **grows** and never converges under constant rates.

---

## 33. Exercise 4: Cross-Zone Transfer Cost

A rebalance transfers:

~~~text
Initial copy:      900 GiB
Catch-up delta:    140 GiB
Retries:            60 GiB
Metadata/network:   10 GiB
~~~

Suppose all 4 items are billed at a **hypothetical** rate of $0.015/GiB.

1. Total assumed billable traffic?
2. Data transfer bill?
3. If 30% of bytes stayed intra-zone and are free under your real contract, how does the formula adjust?
4. What non-network costs also occur?
5. Why must you never use hypothetical unit prices for real cloud budgeting?

### Hint

\[
B=900+140+60+10=1110\text{ GiB}.
\]

\[
C=1110\times0.015=16.65\text{ USD}.
\]

In practice, split traffic by verified price sheets and real topology.

---

## 34. Exercise 5: Data Skew vs. Workload Skew

A four-shard cluster:

| Shard | Stored data | Foreground QPS | CPU |
|---|---:|---:|---:|
| A | 500 GiB | 1,000 | 25% |
| B | 500 GiB | 1,200 | 28% |
| C | 500 GiB | 1,100 | 27% |
| D | 500 GiB | 40,000 | 93% |

Questions:

1. Is the cluster unbalanced in storage?
2. Is the cluster unbalanced in workload?
3. Does moving Shard D intact to another node reduce Shard D's QPS?
4. If 90% of D's QPS targets one single key, how much does adding nodes help?
5. How can caching, bucketing, rate limiting, or access-pattern redesign help?
6. How do those changes affect consistency/aggregations?

**Hint:** byte balance does not mean resource-usage balance. Hot keys require data-model/workload fixes, not merely relocation.

---

## 35. Exercise 6: Planning a Node Bootstrap

A Cassandra cluster has:

~~~text
6 existing nodes
RF=3
Each node averages 900 GiB physical data
Adding 3 nodes
Write load rises 15% during migration
Compaction uses 25% of disk throughput
Two new nodes sit in another availability zone
~~~

Prepare a worksheet covering:

- Current total stored physical bytes.
- Average target per node if evenly spread and RF stays fixed.
- Minimum incoming physical bytes to the three new nodes under assumptions.
- Likely streaming sources.
- Network/AZ charges to inspect.
- Sustainable migration rate while compaction runs.
- Per-node temporary disk headroom.
- How repair/backups remain scheduled.
- Risks of bootstrapping multiple nodes simultaneously.
- Key metrics and stop conditions.

Never assume from $RF=3$ that bytes transferred **must equal three times total existing physical data**.

---

## 36. Exercise 7: Designing a Self-Throttling Policy in Java

Create classes:

~~~java
public record RebalanceTelemetry(
    double foregroundP99Millis,
    double errorRatePercent,
    double destinationDiskFreePercent,
    double sourceDiskReadLatencyMillis,
    double replicaLagSeconds,
    double compactionBacklogGiB
) {}

public enum MigrationAction {
    INCREASE_BUDGET,
    HOLD_BUDGET,
    DECREASE_BUDGET,
    PAUSE_ADMISSION
}
~~~

Define rules:

- `PAUSE_ADMISSION` when disk safety floor is breached or correctness anomalies occur.
- `DECREASE_BUDGET` when foreground latency/errors climb.
- `HOLD_BUDGET` when observation windows are incomplete or metrics are missing.
- `INCREASE_BUDGET` only when headroom is sufficient and steady over multiple cycles.
- Include cooldowns/hysteresis and min/max bounds.
- Apply config updates solely via official DBMS tooling.

Explain why a controller without hysteresis oscillates when p99 fluctuates around the threshold.

---

## 37. Exercise 8: Faulty Cutover

Suppose:

~~~text
Epoch 17: node A is authoritative owner.
Node D finishes copying snapshot K.
D catches up changelog through K+100.
Routing metadata switches to epoch 18.
Node A pauses, then wakes back up.
An old client still sends a write to A.
~~~

Answer:

1. May Node A unilaterally ACK the write under epoch 17?
2. How is stale routing metadata detected?
3. How do fencing/epochs help?
4. If D has not yet applied a write ACKed on A, what is the risk?
5. Why is rolling back to A unsafe after D accepts further writes?
6. Which logs/metrics/checkpoints are needed to investigate?
7. If migration reports completed yet D's cache is cold, how do you evaluate performance?

---

## 38. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Once nodes are added, load drops immediately." | Bootstrapping/copying/catch-up can raise load temporarily. |
| "Moving 1 TiB of data means 1 TiB on the network." | Deltas, retries, compression, and replication change wire bytes. |
| "`RF=3` means transferring 3x every time." | Count actual new replicas created/relocated. |
| "A 10 Gbps link copies at 1.25 GB/s." | Effective throughput is bounded by I/O/CPU/throttling. |
| "100% copied means migration is complete." | Catch-up, verification, cutover, and cleanup remain. |
| "The source node needs no free disk." | WALs, snapshots, compaction, and old copies consume space. |
| "Enough space on target for final data is safe." | Temporary/compaction peaks can fill the disk. |
| "Disk usage drops immediately upon deleting logical data." | Segments/snapshots/compaction pin bytes temporarily. |
| "Compaction is unrelated to rebalancing." | Compaction competes for I/O and surges after streaming. |
| "Higher concurrency is always faster." | Hits shared bottlenecks and degrades p99. |
| "Low CPU means migration is safe." | Disk/IOPS/network/GC may be saturated. |
| "Balancing bytes balances QPS." | Hot keys/ranges skew workload. |
| "Moving a hot key removes the heat." | Merely moves the hotspot unless the load model changes. |
| "Disable all background tasks to speed migration." | Repair/backup/compaction backlogs create major risk. |
| "Dual-write is a transaction." | One side can succeed while the other fails. |
| "Metadata cutover is just changing a hostname." | Requires ownership epochs, safety checks, and stale-router handling. |
| "Successful cutover means caches are warm." | Cold caches degrade p99 post-migration. |
| "Managed services have zero rebalancing cost." | Backfills, GSIs, streams, and app-side resharding still cost. |
| "One cross-AZ price applies across all clouds." | Pricing varies by provider, region, service, and direction. |
| "Retrying a stream adds zero traffic." | Portions of data may be re-transmitted. |
| "One failing node affects only that job." | Can trigger retry storms impacting foreground traffic. |
| "When the network is fast, skip measuring source disk." | Disk reads can be the bottleneck. |
| "If one job ran cleanly, running all together is safe." | Peak temp space/concurrency and failure domains differ. |
| "Once rebalancing finishes, backups and read models are caught up." | Each subsystem tracks its own backlog/freshness. |

---

## 39. Final Operational Checklist

Before rebalancing a NoSQL cluster, complete every item:

- [ ] **Goal:** reducing disk skew, relieving hot QPS, fixing placement, or decommissioning?
- [ ] **Scope:** which exact shards/ranges/replicas need moving?
- [ ] **Bytes:** logical, physical/compressed, indexes, deltas, and retries estimated separately?
- [ ] **Network:** source/target links, cross-AZ/region boundaries, and usable bandwidth?
- [ ] **Storage:** disk headroom on both source and target, including temp/compaction?
- [ ] **CPU/Memory:** compression, checksums, cache eviction, JVM GC?
- [ ] **Replication:** RF, replica placement, and failure domains preserved?
- [ ] **Background:** repair, compaction, backups, CDC, and index builds accounted for?
- [ ] **Catch-up:** delta rate, backlog, log retention, convergence guaranteed?
- [ ] **Cutover:** ownership protocol, epochs/leases, stale routers, validation?
- [ ] **Performance:** foreground p95/p99 and retry/error budgets protected?
- [ ] **Throttling:** bytes/s, concurrency, admission control, maintenance windows?
- [ ] **Rollback/recovery:** post-cutover state and safe reversal plan?
- [ ] **Cost:** billable network bytes, temp storage, compute, and opportunity cost?
- [ ] **Observability:** actual bytes/s, disk/IOPS, lag, progress, post-move skew?
- [ ] **Post-check:** cleanup, cache warm-up, compaction backlog, post-move SLOs?
- [ ] **Documentation:** estimates vs. actuals and lessons learned recorded?

This checklist helps manage risk yet **does not replace procedures for your exact DBMS and version**.

---

## 40. Summary

In distributed NoSQL, **rebalancing is never just dividing bytes evenly across nodes with spare disk**. It is a multi-phase operational procedure competing for resources with foreground load and carrying strict correctness obligations.

Core principles:

1. **Separate logical data from bytes actually transferred.** Budget copy, delta, retries, and index/metadata along the real data path.
2. **Bottlenecks govern duration.** A huge nominal NIC helps little when source reads or target writes saturate.
3. **Budget disk for concurrent peaks.** Retaining source copies, temp files, log retention, and compaction pushes peaks above final resting size.
4. **Background load is not free.** Streaming competes for CPU, network, disk, and page cache with repairs, compaction, backups, index builds, and foreground traffic.
5. **Balancing bytes does not mean balancing QPS.** Hot keys/tenants/ranges may require changing access patterns, bucketing, or caching.
6. **Manage catch-up and cutover via engine protocols.** Finishing copy does not make the target eligible as authoritative owner.
7. **Throttle by SLOs and safety**, never cranking up concurrency merely because empty nodes exist.
8. **Preserve replication/failure-domain constraints** throughout the move—never weaken durability for speed.
9. **Measure before, during, and after:** bytes, lag, disk headroom, p99, caches, compaction, skew, and cost.
10. **Know your product's model:** MongoDB range migration, Cassandra streaming, Elasticsearch shard relocation, Redis Cluster slot movement, and control boundaries of managed services.

**A sound rebalancing plan answers not only "how long will the data copy take?", but also proves "while moving, we retain enough bandwidth, temporary disk, and background capacity to keep data correct and serve users within committed SLOs."**
