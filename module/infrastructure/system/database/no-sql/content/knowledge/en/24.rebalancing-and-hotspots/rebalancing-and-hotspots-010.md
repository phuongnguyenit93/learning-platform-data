# Throttling Data Movement to Protect Business Workloads

When scaling a NoSQL cluster, we frequently have to **move data**: shifting partitions from a full shard to a new shard, rebalancing token ranges, migrating Redis hash slots, bootstrapping new replicas, relocating storage tiers, or resharding. Modern systems attempt to do this **while applications continue reading and writing**.

Yet moving hundreds of GiB is never a "background task that cannot affect users." It competes directly with business requests for **network bandwidth, CPU, caches, disk, IOPS, compaction, locks, replica logs, connections, and response time**. Copying as fast as possible can spike API p99 from tens of milliseconds to seconds, trigger timeouts, or even halt writes by filling disks.

Conversely, **throttling too aggressively is also dangerous**: the target may fail to catch up on incoming mutations, replay logs may expire before transfer finishes, prolonged migration leaves the cluster in degraded fault tolerance, or an active hotspot keeps overloading the source shard.

Therefore, the true objective is:

> **Move fast enough to finish safely, while consuming only the resource headroom the system can spare without breaching foreground business SLOs.**

This lesson belongs to the **Rebalancing and Hotspots** chapter in **Database NoSQL**. It focuses on setting **migration resource budgets**, bounding transfer rates and concurrency, adapting dynamically to application health, tracking both progress and cost, and managing trade-offs when rebalancing shards/partitions under live load.

---

## 1. What Operations Fall Under "Data Movement"?

In distributed NoSQL, a movement task can take many names and happen at multiple layers.

| Operation | Data moved | Purpose | Notable risks |
| --- | --- | --- | --- |
| **Shard/chunk migration** | Key range slice or chunk | Balance storage and load | I/O contention, routing shifts |
| **Partition reassignment** | Partitions of a node or replica group | Spread load, shift ownership | Hot partitions, brief pause on role change |
| **Replica bootstrap** | Data snapshot and subsequent mutations | Restore redundancy, add nodes | Overloaded donor, log retention |
| **Node replacement** | Ranges/replicas of a failed node | Fault recovery | Cluster running with degraded quorum |
| **Resharding** | Data under a new shard key | Fix distribution design | Backfills, dual routing, cutover |
| **Redis slot migration** | Keys belonging to a hash slot | Move slot to another node | Higher command latency and client redirects |
| **Tier migration** | Data between hot/cold tiers | Optimize cost and speed | Reads hitting data mid-transfer |
| **Cross-region relocation** | Data over WAN links | Residency or DR | WAN latency, egress fees, log lag |
| **Index backfill** | Document scan and index build | Serve new queries | Scans/CPU/IO impacting foreground |

Not every task exposes a direct byte-rate throttle knob. Some engines tune streaming bandwidth, some cap concurrency, some only schedule/pause; managed services may regulate internal rates themselves.

The shared principle is that **movement tasks must be governed as lower-priority workloads than foreground requests**, unless recovery itself is critical for service survival.

### 1.1. Do Not Confuse Movement With Adding Replicas

Transferring ownership of a partition from A to B differs from adding **another replica** on B. Adding a replica may leave the shard key unchanged; resharding may overhaul routing altogether. Each carries **different safety checkpoints and rollback paths**.

### 1.2. Do Not Use "Bytes Copied" as the Sole Definition of Progress

A task may copy 99% of a snapshot while a huge change-log backlog remains un-replayed, indexes are unready, or routing has not cut over. Thus **percentage of bytes copied does not equal business completion of a migration**.

---

## 2. Foreground vs. Background: Who Is Competing for Resources?

**Foreground workload** comprises active user-facing or business-critical requests: reading details, creating orders, updating inventory, checking permissions, processing payments.

**Background workload** includes compaction, replication, backups, repairs, index builds, and data movement.

```text
                   +------------------+
Frontend requests ->|                  |
Orders / payments ->| Shard A (donor)  |--- Snapshot transfer ---> Shard B
Business reads ---->|                  |------ Deltas/log -------> Shard B
                   +------------------+                             |
                        ^    ^                                      v
                        |    +---------- Compaction / index -------+
                        |
                CPU, RAM, disk IOPS, network
                 (finite shared resources)
```

A migration can degrade applications in multiple ways:

1. **Disk read contention:** donor reads baseline data concurrently with index-scan queries.
2. **Disk write contention:** target applies data, flushes, and builds indexes while serving writes.
3. **Cache churn:** huge scans evict hot working sets from caches.
4. **Network saturation:** snapshot streams saturate NICs or cross-AZ links.
5. **CPU contention:** compression, checksums, hashing, merging, and metadata handling.
6. **Compaction amplification:** bulk ingest triggers extra compaction or write stalls.
7. **Replication pressure:** logs and new deltas must be retained longer.
8. **Coordinator/metadata pressure:** excessive ownership shifts churn routing metadata.
9. **Lock/transaction contention:** cutover phases may require synchronization steps.
10. **Noisy neighbor:** migrating one large tenant slows unrelated tenants sharing the shard.

### 2.1. Why Is p99 Usually More Sensitive Than p50?

If migration causes periodic I/O spikes, most requests stay fast while a few stall behind queues. Median p50 looks normal while p99 surges.

A cluster-wide "only 60% CPU" metric also does not rule out saturation: disk queues, a single-threaded coordinator, a hot partition, or a specific network link may already be pegged.

### 2.2. Load Balancing Should Not Break SLOs

If you move data to relieve Shard A yet copying overloads Shard A even worse during transfer, a "copy as fast as possible" policy backfires. Enforce **foreground thresholds** as hard constraints throughout the move.

---

## 3. Write Goals and SLOs Before Choosing Transfer Speed

A plan lacking SLOs devolves into arbitrary debates like "is 40 MiB/s or 200 MiB/s better?" without evidence.

Define a contract:

| Group | Illustrative requirement | Meaning |
| --- | --- | --- |
| Order read API | p99 below product-accepted threshold | Foreground reads take priority |
| Inventory hold API | Zero lost updates, zero oversells | Business invariants remain intact |
| Order write API | Timeout/error rate under operational cap | Migration does not choke writes |
| Write concern/quorum | No spike in ack failures beyond threshold | Cluster retains commit capability |
| Replication lag | Within safe bounds | No unbounded un-drainable backlog |
| Donor disk | Preserve IOPS/throughput headroom | Foreground and compaction keep headroom |
| Migration | Complete within operational deadline | Avoid indefinite degraded state |
| Recovery | Safe pause/reroute possible | Zero data loss on failures |

Concrete thresholds must come from real SLOs and measurements. Never treat a sample MiB/s or latency figure as a "standard threshold" for every NoSQL engine.

### 3.1. Distinguish Hard Guardrails from Soft Targets

- **Hard guardrail:** never lose quorum or break invariants; never drop below the chosen minimum free disk floor.
- **Soft target:** aim to finish migration within a 4-hour window; keep p95 under target.

When two goals conflict, establish an **agreed priority order upfront**—never let a controller optimize "fast copy" at the expense of correctness.

### 3.2. Account for Ongoing Recovery and Backups

A migration that runs fine on a quiet cluster can breach SLOs when coinciding with:

- Full-scan backups.
- Heavy compaction.
- Secondary index rebuilds.
- End-of-day analytics jobs.
- Replica re-bootstrapping after a node failure.

An admission policy must know **what other background jobs consume the budget**.

---

## 4. Resource Budgeting for Migration

Throttling copy speed is not just limiting **network bandwidth**. Every byte moved can trigger multiple physical I/O bytes.

A budgeting formula:

\[
C_{\mathrm{migration}} \le C_{\mathrm{safe}} -
C_{\mathrm{foreground}} -
C_{\mathrm{other\ background}} -
C_{\mathrm{headroom}}.
\]

Where $C$ represents a specific resource: disk throughput, IOPS, NIC bandwidth, CPU, or queue capacity.

This formula is a **planning model**; different workloads incur different cost per byte. Measure actual amplification factors rather than assuming 1 MiB over the wire always equals 1 MiB of disk read.

### 4.1. Donor Budget

The donor may be constrained by:

- Disk read bandwidth.
- Random read IOPS.
- Page cache and memory bandwidth.
- Compression/checksum CPU.
- NIC egress.
- Transaction logs/compaction already generating I/O.

### 4.2. Target Budget

The target may be constrained by:

- Disk write bandwidth and IOPS.
- WAL/commit log.
- Index creation, SSTable flushes, and compaction.
- Decompression/validation CPU.
- NIC ingress.
- Memory for applying deltas and queues.

### 4.3. Network Path Budget

When donor and target span AZs or regions, factor in:

- Link bandwidth and congestion.
- Cross-zone/region transfer fees.
- Packet loss/retransmissions.
- Replication streams sharing the same link.
- Latency affecting commits/write concerns.

### 4.4. Cluster-Wide Budget, Not Just Per Node Pair

If five donor–target pairs simultaneously transfer 80 MiB/s each, a shared network link can carry more aggregate load than it can handle. **Per-task** rate limits do not replace a **cluster-wide budget**.

A strategy must simultaneously bound:

1. Total cluster migration bandwidth.
2. Total bandwidth per AZ/link.
3. Tasks sharing the same donor.
4. Tasks sharing the same target.
5. Contention with replication/foreground traffic.

---

## 5. Calculating Safe Maximum Speed from Measurements

Suppose measurements on a donor show:

- Sustainable disk read throughput under current workload: 350 MiB/s.
- Foreground and compaction currently use ~190 MiB/s.
- Reserve at least 60 MiB/s for spikes.

Approximate donor disk-read budget:

\[
B_{\mathrm{donor}} = 350 - 190 - 60 = 100\ \mathrm{MiB/s}.
\]

Yet if spare network bandwidth is only 75 MiB/s and the target can ingest at most 90 MiB/s, the initial ceiling is:

\[
B_{\mathrm{migration}} \le
\min(100,75,90)=75\ \mathrm{MiB/s}.
\]

**This is an illustrative calculation**, excluding amplification and non-linear limits. In practice, watch p99, queue depth, load peaks, multiple streams, and time-varying foreground traffic.

### 5.1. Ceiling Differs from Actual Speed

A 75 MiB/s cap **does not promise** the task will always transfer at 75 MiB/s. It may run slower due to checksums, indexes, disk seeks, compaction, retries, or low parallelism.

### 5.2. Never Consume 100% of "Idle" Resources for Background Work

Production traffic varies. Consuming the entire measured headroom at one calm instant lets a tiny burst push foreground requests into long queues.

Reserve headroom based on **load distribution and SLOs**, not just average utilization.

---

## 6. Copy Duration and Mutation Backlog Model

Let:

- $D$: baseline data to copy.
- $b$: effective copy rate.
- $\lambda$: rate of new mutations generated during copy.
- $\mu$: rate at which target replays post-snapshot changes.

In a simple model, baseline copy time is:

\[
T_{\mathrm{copy}} \approx \frac{D}{b}.
\]

Copying 720 GiB at 80 MiB/s:

\[
T_{\mathrm{copy}}
\approx
\frac{720\times 1024\ \mathrm{MiB}}{80\ \mathrm{MiB/s}}
=9,216\ \mathrm{s}
\approx 2.56\ \mathrm{hours}.
\]

That covers **snapshot copy** alone, excluding catch-up and cutover.

### 6.1. Snapshot + Delta Mechanics

During copying, the source keeps writing:

```text
Snapshot at point S ----> Copy baseline data ----> Install
           |                                          |
           +-- New writes / updates / deletes --------+
                         |
                         v
               Change log / oplog / CDC
                         |
                         v
                      Replay
```

Once the snapshot lands, the target must replay changes since point S preserving engine-supported **ordering and transaction semantics**.

### 6.2. Backlog Can Grow if Throttled Too Hard

Given initial backlog $L_0$, mutation arrival rate $\lambda$, and replay rate $\mu$:

\[
L(t) \approx \max\{0, L_0 + (\lambda-\mu)t\}.
\]

If $\mu \le \lambda$, backlog never drains to zero in steady state. Over-throttling migration can prevent the target from ever catching up.

### 6.3. Log Retention Is a Hard Constraint

If replay from point S requires logs that get purged before the target finishes reading them, the migration may have to restart.

Planning condition:

\[
T_{\mathrm{copy}}+
T_{\mathrm{catchup}}+
T_{\mathrm{safety\ margin}}
<
T_{\mathrm{retention}}.
\]

You cannot simply add `sleep` to spare foreground traffic while ignoring oplog/changelog/tombstone retention limits.

### 6.4. You Need Both a Minimum Speed and a Maximum Speed

A real operational window requires:

\[
b_{\min} \le b \le b_{\max}.
\]

- $b_{\max}$ is set by SLOs and resource budgets.
- $b_{\min}$ is set by completion deadlines, log retention, or tolerated degraded-state duration.

If $b_{\min}>b_{\max}$, **no valid transfer rate exists** in the current setup. You must add capacity, safely extend retention, switch donors, split the plan, or shrink migration scope—no "clever" rate number can solve an infeasible inequality.

---

## 7. Static Throttling: Setting an Easy-to-Understand Ceiling

The simplest control sets a **fixed transfer rate limit** or concurrency cap.

Example policy:

```yaml
# Pseudoconfiguration, not a standard config file for any specific DB.
migration:
  max_cluster_mib_per_sec: 240
  max_per_donor_mib_per_sec: 80
  max_per_destination_mib_per_sec: 80
  max_concurrent_moves: 3
  max_moves_per_shard: 1
```

Critically, **every cap needs an explicit scope and unit**. "80 MB/s" differs from "80 MiB/s"; a setting may apply per node, per stream, per datacenter, or cluster-wide depending on engine.

### 7.1. Pros

- Predictable and easy to explain.
- Prevents sudden bursts from saturating links.
- Fits relatively steady load windows.
- Easy to put into runbooks and audits.

### 7.2. Cons

- Too high during unexpected production bursts.
- Too slow when the cluster sits idle.
- A hot node may need a lower cap than peers.
- A network cap does not directly throttle compaction or random I/O.

### 7.3. Concurrency Limits Sometimes Matter More Than Byte Rates

A migration can generate thousands of random IOPS even at only a few MiB/s. Lowering stream or concurrent-migration counts often protects disk queues better than lowering network bandwidth alone.

**Choose the throttle knob matching the bottlenecked resource.**

---

## 8. Token Buckets: Allowing Small Bursts While Keeping Safe Averages

A **token bucket** is a standard rate limiter controlling throughput.

- The bucket holds up to $C$ tokens.
- Tokens refill at rate $r$ tokens/second.
- Each byte or block consumes tokens before transferring.
- When tokens run out, the stream waits or paces itself.

Conceptual diagram:

```text
Tokens refill at r
         |
         v
     +---------+
     | Bucket  | capacity C
     +---------+
         |
         v
Migration blocks consume tokens
         |
         v
Send / copy
```

### 8.1. Why Allow Burst Capacity?

Enforcing a rigid 40 MiB/s pacing can needlessly stall packets/blocks batched together. A token bucket allows **brief bursts** using accumulated tokens while keeping the long-term average within $r$.

Setting $C$ too large lets bursts cause I/O spikes that break SLOs. Size $C$ to the system's burst tolerance.

### 8.2. Pseudocode

```python
class TokenBucket:
    def __init__(self, refill_rate_bytes_per_sec, capacity_bytes):
        self.rate = refill_rate_bytes_per_sec
        self.capacity = capacity_bytes
        self.tokens = capacity_bytes
        self.last_check = monotonic_time()

    def allowed_bytes(self, wanted):
        now = monotonic_time()
        elapsed = max(0, now - self.last_check)
        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * self.rate
        )
        self.last_check = now
        granted = min(wanted, int(self.tokens))
        self.tokens -= granted
        return granted
```

This is **pseudocode**: `monotonic_time()` is left abstract. Production implementations also need waiting/blocking on empty tokens, thread safety, cancellation, accurate accounting on each link, and multi-tier buckets.

### 8.3. Hierarchical Limiters

```text
Cluster global limiter
   |
   +-- AZ-A link limiter
   |      +-- Donor A limiter
   |             +-- Task 1
   |             +-- Task 2
   |
   +-- AZ-B link limiter
          +-- Donor B limiter
                 +-- Task 3
```

With per-task limiters alone, multiple tasks can sum past shared bandwidth. Hierarchical limiters govern aggregate resources, though they must account for fairness and coordinator overhead.

---

## 9. Weighted Fair Sharing: Preventing One Migration from Starving Others

Suppose a cluster has a 200 MiB/s migration budget across three tasks:

- Task A: restoring a replica for a shard barely holding quorum.
- Task B: routine shard rebalancing.
- Task C: moving cold data to an archival tier.

Relative priorities can be assigned:

| Task | Objective | Illustrative weight |
| --- | --- | ---: |
| A | Restore fault tolerance | 5 |
| B | Reduce skew | 3 |
| C | Optimize storage | 1 |

Under simple weighted sharing, A receives a larger share than B and C whenever all compete for bandwidth. **Weights are illustrative policy choices**, not fixed tuning advice for any specific database.

### 9.1. Prevent Starvation

Low-priority tasks could starve forever if urgent tasks keep arriving. Reserve a **minimum share** or dedicated maintenance window for them as long as SLOs hold.

### 9.2. Never Let High Priority Bypass Safety Guardrails

Task A is urgent, yet it must never consume 100% of the donor's disk and stall the donor—which is currently the node keeping quorum alive. "Urgent" can raise budget priority, **never authorize breaking correctness**.

### 9.3. Allocate by Cost, Not Bytes Alone

Migrating tiny documents or heavily indexed collections can cost far more CPU/IOPS per byte than streaming large sequential blocks. Use measured weighted cost units instead of raw MiB/s where needed.

---

## 10. Admission Control: Deciding When a Migration May Start

Sometimes the best protection for foreground traffic is **not starting another migration yet**.

An admission gate can verify:

1. Are quorum and replication health intact?
2. Is another migration already using the same donor or target?
3. Is free disk sufficient for snapshot + logs + compaction + growth?
4. Is foreground p99 within safe bounds?
5. Does the network link have spare bandwidth?
6. Are maintenance, backups, or repairs currently running?
7. Is log retention long enough for estimated copy time?
8. Does a rollback plan exist if the task fails?
9. Is this task actually needed to relieve an incident-causing hotspot?
10. Do legal/data-residency rules permit the destination?

### 10.1. One-Donor, One-Major-Migration Rule

A pragmatic policy caps **one major data migration at a time per donor**, at least until headroom is proven. A database may allow many parallel streams, yet using all of them hurts latency-sensitive foreground load.

### 10.2. Never Evacuate Two Nodes Simultaneously in a Degraded Fault Domain

If a cluster is down to two of three data-bearing replicas, loading both surviving donors with copy traffic raises the risk of losing quorum. Admission must factor in **current fault tolerance**, not just idle CPU.

### 10.3. Time-of-Day Schedules Alone Are Insufficient

A "after 23:00" window may collide with ETL, backups, and compaction. Gate migrations on **time windows plus live metric checks**, not cron schedules alone.

---

## 11. Adapting Speed to Live Load: From Static to Adaptive

Static caps struggle across shifting traffic states. An adaptive controller speeds up when headroom opens and slows down when foreground degrades.

Let:

- $r_t$: current rate limit.
- $L_t$: foreground p99 latency over the observation window.
- $L_{\mathrm{target}}$: allowed latency threshold.
- $E_t$: error rate.
- $Q_t$: disk/network queue pressure.
- $H_t$: remaining headroom.

A simple policy:

```text
If quorum lost, data error, or dangerous disk space:
    PAUSE migration, handle incident
Else if p99 breaches threshold or errors climb:
    DECREASE rate rapidly
Else if metrics steady and backlog/retention safe:
    INCREASE rate slowly
Else:
    HOLD rate
```

### 11.1. AIMD: Additive Increase, Multiplicative Decrease

A widely used pattern:

\[
r_{t+1}=
\begin{cases}
\max(r_{\min}, \beta r_t), & \text{under pressure};\\
\min(r_{\max}, r_t+\alpha), & \text{when healthy and steady}.
\end{cases}
\]

With additive step $\alpha>0$ and multiplicative backoff $0<\beta<1$. This is an **algorithmic model**, not standard MongoDB/Cassandra parameters.

Advantage: reacts quickly when foreground hurts, while ramping up cautiously to avoid overshooting ceilings.

### 11.2. Hysteresis to Prevent Oscillation

If p99 hovers near a single threshold, toggling speed up and down causes thrashing.

Use dual thresholds:

- Decrease when p99 exceeds the **high threshold** for long enough.
- Increase only when p99 stays below the **low threshold** for multiple consecutive windows.

Pair with a cooldown period after each rate adjustment.

### 11.3. Never Optimize on a Single Metric Alone

High p99 might reflect one low-traffic endpoint or an issue unrelated to migration. Combine:

- p99 of critical reads and writes.
- Error/timeout rates.
- Queue depth / disk `await`.
- Replica lag / write concern failures.
- Donor/target CPU and disk.
- Migration backlog / log retention margin.
- Per-tenant / hot-partition load.

Enforce **hard safety guardrails** before letting any adaptive controller optimize throughput.

---

## 12. Noise Filtering and Controller Feedback Lag

A controller reacting to p99 can misbehave due to delayed telemetry, overly short windows, or low sample counts.

### 12.1. Overly Short Windows

With only 10 requests in a second, "1-second p99" is basically the single slowest request—highly noisy. Require minimum sample counts or longer aggregation windows while keeping separate fast alerts for critical errors.

### 12.2. Overly Long Windows

A 30-minute window makes the controller react far too slowly to bursts. Separate:

- **Fast guardrails:** quorum errors, free disk floor, sharp error spikes.
- **Slow tuning:** latency percentiles, throughput, sustained utilization.

### 12.3. Controlled Smoothing

For example, Exponentially Weighted Moving Average:

\[
m_t = \gamma x_t + (1-\gamma)m_{t-1}
\]

with $0<\gamma\le1$. Smoothing dampens jitter yet adds lag. Never use smoothing to **mask a data/quorum failure requiring an immediate stop**.

### 12.4. Adjustments Take Time to Show Effect

After lowering bandwidth, already-triggered compaction or cache churn can keep elevating latency briefly. Do not keep slashing rates every few seconds without waiting for the system to settle; that causes overcorrection.

---

## 13. Priority Order When Foreground and Migration Compete

A tiered policy:

| Priority | Work class | Examples |
| --- | --- | --- |
| **P0 — Safety** | Preserve data and write authority | Quorum, WAL durability, authorization |
| **P1 — Foreground** | User requests within SLO | Inventory holds, payments, order reads |
| **P2 — Critical recovery** | Restore redundancy/quorum | Replacing missing replicas |
| **P3 — Hotspot mitigation** | Moves relieving active overload | Moving splittable hot ranges |
| **P4 — Routine rebalance** | Balance data distribution | Capacity chunk moves |
| **P5 — Optimization** | Non-urgent placement/cost tuning | Tiering, scheduled moves |

This ordering is an **orchestration example**, not dogma. If foreground already fails due to lost replicas with zero remaining fault margin, recovery may take top operational priority—still obeying safety invariants.

### 13.1. Hotspot Migration Must Check Post-Move Load

If a hot partition drives 60% of total QPS and cannot be split, moving it to another shard merely **relocates the hotspot**. Migration drags out and the cluster stays unbalanced.

Determine:

- Is the hotspot caused by many keys on one shard or one ultra-hot key?
- Can it split into multiple partitions/chunks?
- Can caching/read replicas help?
- Can bucketing/salting reduce write contention?
- Is temporary vertical scale-up needed?

Do not burn I/O on a migration when the target cannot improve the bottleneck.

---

## 14. Distinguishing Storage Moves from Load Moves

A rebalancer optimizing solely for **bytes stored** can produce byte-even shards with wildly skewed QPS.

Example:

| Shard | Storage | Foreground QPS |
| --- | ---: | ---: |
| A | 500 GiB | 40,000 |
| B | 500 GiB | 4,000 |
| C | 500 GiB | 5,000 |

Storage is equal, yet A is burning hot.

### 14.1. Moving Cold Data Barely Lowers A's Load

Moving 100 GiB of cold data off A shrinks A's disk usage while QPS stays high. Migration may even add I/O and hurt p99.

### 14.2. Multi-Criteria Candidate Selection

For each partition/chunk, evaluate:

- Bytes and record count.
- Read/write QPS.
- CPU/IOPS cost.
- Hot-key distribution.
- Co-query locality with other partitions?
- SLO sensitivity to cross-shard hops?
- Mutation rate during copy.
- Sufficient target headroom?
- Splittability vs. need for re-keying?

### 14.3. Move Order Can Matter

Moving small cold partitions first validates the pipeline with low risk. Yet when a hotspot causes an active incident, prioritize candidates offering **higher load relief per unit of copy cost**, once feasibility is verified.

---

## 15. Net Benefit of a Migration

Good orchestration does not just ask "how many GiB moved?", it asks "what did that move improve net of its costs?"

An evaluation framework:

\[
\text{NetBenefit}
=
\text{LoadReductionAfterMove}
-
\text{MigrationCost}
-
\text{NewRoutingCost}
-
\text{RiskPremium}.
\]

These terms lack a single universal unit; normalize by business cost/value or enforce separate per-dimension thresholds.

### 15.1. Costs That Linger After Copy Completes

- Target's cache for the newly moved partition starts cold.
- Index/cache warm-up elevates read latency.
- Compaction continues after streaming finishes.
- Replica lag may rise right after ingesting bulk data.
- Routers/clients hold stale metadata and hit redirects/retries.

### 15.2. Do Not Forget Derived Data

If canonical data moves while downstream read models/caches remain uncoordinated, applications face stale reads, higher misses, or longer cross-shard paths.

---

## 16. Copy Plans Must Align With Consistency Checkpoints

An online migration typically comprises logical phases:

```mermaid
flowchart LR
    A[Prepare] --> B[Consistent snapshot]
    B --> C[Copy bulk data]
    C --> D[Replay deltas]
    D --> E{Fresh and safe enough?}
    E -->|Yes| F[Cutover routing/ownership]
    E -->|No| D
    F --> G[Verify and cleanup]
```

**Phase names are conceptual**, not a universal state machine for every engine.

### 16.1. Phase 1 — Snapshot / Copy

Usually the easiest phase to bandwidth-throttle. Capping copy speed protects donor disk/network.

### 16.2. Phase 2 — Replay / Catch-Up

Often needs higher priority so log backlog drains toward the commit point. Over-throttling here can prevent the migration from ever qualifying for cutover.

### 16.3. Phase 3 — Cutover

Transferring ownership, routing, or write authority has a short timeout-sensitive window. Do not constrain it with the exact same byte-rate limit as bulk snapshot copying.

Enforce **latency, write-authority, and idempotency guardrails**, while avoiding simultaneous cutovers.

### 16.4. Phase 4 — Cleanup

Deleting old copies, compacting tombstones, or reclaiming storage generates significant I/O. Never assume migration has "zero production impact" the moment routers flip.

### 16.5. Phase-Specific Throttling

| Phase | Primary limits | Risk if throttled too low |
| --- | --- | --- |
| Snapshot copy | Byte rate, IOPS, stream concurrency | Log retention exceeded, migration drags on |
| Delta replay | Apply rate, backlog, ordering constraints | Fails to catch up to source |
| Cutover | Concurrent cutovers, timeouts, readiness | Prolonged ownership transition |
| Cleanup | Compaction/delete rate, disk headroom | Disk full, stale data pins space |
| Verify | Scan concurrency and checksum overhead | Verification misses SLA window |

---

## 17. Two-Stage Control Policy: Copy Gently, Catch Up on Time

A common design-level strategy:

1. Copy the snapshot at a safe steady rate.
2. As snapshot nears completion, check **remaining backlog and log retention**.
3. If catch-up closes fast, maintain rate and proceed to cutover.
4. If it cannot catch up, change the plan—add resources/retention, shed source load, reschedule—never force an incomplete cutover.

### 17.1. Measuring "Enough Time" via Watermarks

Suppose the source retains logs from $L_{\min}$ to $L_{\max}$, and the target needs to replay from $L_{\mathrm{required}}$. Safety depends on $L_{\mathrm{required}}$ **staying inside available history** and replay speed catching up.

Never rely solely on a "5-minute lag" metric if different components measure timestamps differently or suffer clock skew.

### 17.2. A Decision Example

- Target has 30 GiB of backlog left.
- Effective replay rate is 120 MiB/s.
- Source generates 100 MiB/s.
- Net drain rate is ~20 MiB/s.

Approximate catch-up duration:

\[
\frac{30\times1024}{20}\approx1536\ \mathrm{s}
\approx25.6\ \mathrm{minutes}.
\]

If only 10 minutes of usable log retention remain, this plan is **unsafe under this model**, even though the target replays at "120 MiB/s."

### 17.3. Never Assume Every Migration Exposes a Linear Changelog

Some systems use streaming/repair protocols without exposing a global linear changelog. Inspect the progress/retention metrics exposed by your exact engine rather than assuming literal snapshot+oplog mechanics.

---

## 18. Copy-on-Demand and Query-Priority Migration

You do not have to move every partition in ID or size order.

### 18.1. Cold Data

Cold ranges can move slowly during off-peak hours, prioritizing safety and low cost.

### 18.2. Hot Data

Hot ranges may need moving sooner to relieve poor p99, yet copying itself adds load to the donor. Consider caching, range splitting, or temporary capacity boosts.

### 18.3. Critical Prefixes/Tenants

A tenant with strict SLAs may require protection from unrelated tenants' migrations. Schedulers can isolate resources and time windows per tier.

### 18.4. Ordering Related Data Moves

If requests routinely read several partitions together, moving one subset without checking locality increases cross-shard hops.

Evaluate **post-migration fan-out and network hops**, not just disk distribution.

---

## 19. Per-Tenant Fairness and Noisy Neighbors

In multi-tenant clusters, one large tenant may trigger migration while small tenants sharing the donor still feel the pain.

### 19.1. Contract Protecting All Tenants

Suppose Tenant A uses 70% of storage while Tenants B/C use 30% yet have tight write SLOs. If migrating A saturates the disk, B/C slow down despite having nothing to do with the move.

### 19.2. Per-Tenant Quotas

Combine:

- Per-tenant migration caps.
- Per-shard bandwidth caps.
- Admission gated on aggregate foreground SLOs.
- Watching p99 of critical tenants.
- Dedicated donors/replicas or dedicated windows for giant tenants.

### 19.3. Do Not Rely Only on Cluster-Wide p99

If a small tenant sends few requests yet its latency jumps from 20 ms to 2 s, cluster-wide percentiles hide it. Track **per-endpoint/tenant/tier** metrics with minimum sample thresholds and PII protection in telemetry.

---

## 20. Disk IOPS and Compaction Are Often the Real Limit

A common operational mistake is throttling only network bandwidth while write latency keeps climbing.

### 20.1. LSM-Based Storage

In LSM engines, streaming data in triggers:

- Memtable flushes.
- SSTable ingestion and level overlap.
- Compaction reading and rewriting data.
- Tombstone processing.
- Temporary write amplification and disk growth.

If 1 GiB copied triggers multiple GiB of compaction I/O, a 50 MiB/s network cap **does not limit disk load to 50 MiB/s**.

### 20.2. B-Tree / Cache-Oriented Storage

Snapshot scans cause cache churn. Business reads must fault hot pages back from disk, raising latency even below peak disk bandwidth.

### 20.3. Measure IOPS and Latency, Not Just MB/s

Two 100 MiB/s workloads behave very differently:

- Sequential I/O with large blocks.
- Random I/O with many small operations.

Equal byte rates with higher random IOPS/queue depth yield starkly different latencies.

### 20.4. Coordinate Compaction Concurrency

Where the engine allows tuning compaction or streaming concurrency, coordinate them together. Never disable compaction indefinitely and let disk pressure grow unboundedly—that causes write stalls or data hazards.

---

## 21. Cross-AZ/Region Bandwidth and Data Transfer Cost

Cross-AZ/region migrations can hit link limits and raise operating bills.

### 21.1. Simple Link Model

Let usable link bandwidth be $B_{\mathrm{link}}$, normal replication use $B_{\mathrm{replication}}$, and foreground traffic use $B_{\mathrm{foreground}}$.

Initial migration budget:

\[
B_{\mathrm{move}} \le
B_{\mathrm{link}}-
B_{\mathrm{replication}}-
B_{\mathrm{foreground}}-
B_{\mathrm{safety}}.
\]

Account for **same-direction** link traffic, network QoS, and unrelated apps sharing the pipe.

### 21.2. WANs Have Higher Latency

Bulk transfer streams can pipeline heavily, yet control messages, TLS handshakes, retries, and small-block transfers remain sensitive to WAN RTT.

Never crank parallelism endlessly to "fill the pipe"; excessive streams cause congestion, packet loss, and higher tail latency for business traffic.

### 21.3. Pick the Right Path and Donor

If a replica already exists in the target AZ/region, streaming from a closer replica cuts egress and WAN load. However, **the donor must be sufficiently fresh and engine-permitted**—never copy from an arbitrary stale replica.

### 21.4. Regional Data Residency

Some data carries residency constraints. Never migrate across regions merely for spare bandwidth or lower cost unless compliant with contracts, laws, and policies. Throttling speed cannot fix a **wrong destination choice**.

---

## 22. Migration Observability Must Pair With Foreground Metrics

A dashboard showing only a "bytes moved" chart is insufficient.

| Category | Metrics | Question |
| --- | --- | --- |
| **Foreground** | Per-endpoint p50/p95/p99 | Are users experiencing slowdowns? |
| **Foreground** | Error/timeout rates | Are requests failing? |
| **Foreground** | Successful throughput | Is business work still completing? |
| **Storage** | Disk usage, queue depth, await | Is I/O saturated? |
| **Storage** | Compaction backlog/write stalls | Is ingest stalling storage? |
| **CPU/Memory** | CPU saturation/cache misses | Is migration stealing foreground resources? |
| **Network** | Tx/Rx, retransmits, AZ link utilization | Is the network pipe saturated? |
| **Replication** | Lag and log retention margin | Can target still catch up? |
| **Quorum** | Write concern/quorum errors | Are commits meeting guarantees? |
| **Migration** | Bytes moved and effective throughput | Real copy progress? |
| **Migration** | Active tasks/concurrency | Too many parallel moves? |
| **Migration** | Delta backlog and apply rate | Is target keeping up? |
| **Migration** | Current owner/routing version | Did cutover finish safely? |
| **Placement** | Hot shard load/skew ratio | Did the move actually reduce skew? |
| **Cost** | Cross-zone/region egress and storage | Within budget? |

### 22.1. Watch Both Source and Target

Donors see high read I/O; targets see high write I/O, compaction, and cache pressure. Watching only the donor misses a target choking on log replay.

### 22.2. Partition/Shard-Level Visibility

Cluster averages can look fine while one hot shard and one key tenant suffer. Know **which task affects which shard/tenant**.

### 22.3. Annotate Rate Changes on Dashboards

Log timestamps whenever the controller raises/lowers limits, starts/stops tasks, and subsequent SLO shifts. Without annotations, correlation and causation blur.

---

## 23. SLO Guardrail Metrics: A Testable Policy Example

Illustrative policy table:

| State | Illustrative condition | Action |
| --- | --- | --- |
| **Healthy** | Stable p99, spare disk/network headroom | Increase rate in small steps |
| **Caution** | Rising p99 or high I/O queue over several windows | Hold or reduce 20–30% |
| **Unhealthy** | Significant jump in timeouts/write-concern errors | Cut sharply; admit no new tasks |
| **Critical** | Lost quorum, dangerous free disk, checksum error | Pause/abort per runbook |
| **Stalled** | Backlog not shrinking, log window expiring | Change sync/capacity/retention plan |

Percentages are illustrative only. Real states should also consider **absolute thresholds, baselines, sample counts, and error context**.

### 23.1. When to Pause Instead of Reduce?

If p99 ticks up slightly, lowering rate may suffice.

If missing replay logs or checksum mismatches occur, lowering rate does not fix correctness. Stop transitions, diagnose the cause, and rebuild snapshots if required.

### 23.2. When Is Raising Rate Justified?

When foreground is healthy, donor/target hold headroom, and log retention faces pressure, speeding up may be necessary to finish migration cleanly. Still **verify the real bottleneck**—never raise caps blindly into a compaction stall.

### 23.3. Bound Reconfiguration Frequency

Controllers need `min_rate`, `max_rate`, `min_interval`, and manual operator overrides. Avoid issuing reconfig commands too rapidly, which loads metadata or races across controllers.

---

## 24. Illustrative Controller in Pseudocode

This example is database-API agnostic. It illustrates governance logic only.

```python
class MigrationController:
    def __init__(self, min_rate, max_rate):
        self.min_rate = min_rate
        self.max_rate = max_rate
        self.rate = min_rate

    def decide(self, metrics):
        if metrics.quorum_lost or metrics.integrity_error:
            return {"action": "PAUSE", "rate": 0}

        if metrics.disk_free_below_floor:
            return {"action": "PAUSE", "rate": 0}

        if metrics.high_foreground_errors:
            self.rate = max(
                self.min_rate, self.rate * 0.5
            )
            return {"action": "THROTTLE", "rate": self.rate}

        if metrics.p99_above_high and metrics.enough_samples:
            self.rate = max(
                self.min_rate, self.rate * 0.7
            )
            return {"action": "THROTTLE", "rate": self.rate}

        if metrics.p99_below_low_for_several_windows:
            self.rate = min(
                self.max_rate, self.rate + metrics.safe_step
            )
            return {"action": "INCREASE", "rate": self.rate}

        return {"action": "HOLD", "rate": self.rate}
```

A real implementation also needs:

- Reliable telemetry ingestion.
- Handling missing/stale metrics.
- Concurrency and controller leader ownership.
- Cooldown/hysteresis mechanics.
- Comparisons against retention/backlog bounds.
- Separating cluster-wide vs. per-node rates.
- Manual override controls.
- Audit logging for every decision.
- Engine-supported APIs for updating limits.

**Never run this pseudocode directly to control production.**

---

## 25. Avoiding "Fighting Controllers" Across Autoscalers and Balancers

A cluster may run simultaneously:

- An autoscaler adding/removing nodes.
- A rebalancer moving data.
- A migration controller adjusting rates.
- A storage tiering controller.
- A replica repair manager.
- An automated rolling-restart deployer.

Uncoordinated controllers can enter destructive loops:

```text
A hot -> autoscaler adds B
Balancer moves data to B
B CPU spikes from compaction
Autoscaler sees B short on capacity -> adds C
Balancer keeps moving data
Network saturates -> migration controller cuts rate
Backlog grows -> repair manager boosts streaming
...
```

### 25.1. Establish a Single Plan Owner

An orchestration layer should know **which operation is currently altering topology**. Sub-controllers can specialize yet must share admission/budgets and target state.

### 25.2. Prevent Ping-Pong Oscillations

A hot partition may move from A to B, overheat B, and bounce back to A. Enforce **cooldowns**, minimum-benefit thresholds, and rules against reversing migrations over transient fluctuations.

### 25.3. Never Let Retries Spawn Duplicate Tasks

If a scheduler times out starting a migration, never resubmit under a brand-new task ID causing competing moves of the same chunk. Use idempotent operation IDs and inspect in-flight migration state.

---

## 26. MongoDB: Balancer/Chunk Migration and Practical Limits

MongoDB sharded clusters use routing metadata and balancer mechanics to distribute data across shards. During migration, the engine copies documents and catches up ongoing mutations per version protocols.

### 26.1. What to Observe

In an appropriate test sharded cluster:

```javascript
// Observe topology and shard/collection distribution.
sh.status();

// Observe currently running operations per granted permissions.
db.currentOp();
```

Alongside `mongod` and `mongos` metrics, inspect:

- Active migrations/chunk ranges in flight.
- Copied bytes and execution duration.
- Affected shards.
- `mongos` routing/metadata refreshes.
- Read/write p95/p99 and error rates.
- Disk, network, and cache pressure on source and target.
- Replica lag and write concern outcomes.
- Whether the balancer actually reduced skew.

Do not expect every version to expose identical `currentOp` fields or metric names.

### 26.2. Controlling the Balancer Schedule

MongoDB provides version-specific balancer admin helpers; in a lab environment, these may include:

```javascript
sh.stopBalancer();   // Pause balancer activity per supported semantics.
sh.startBalancer();  // Re-enable balancer activity.
```

However, **`stopBalancer` is not an instant safe abort for arbitrary in-flight migrations**, and restarting requires checking cluster/migration state. In production, rely on version-accurate docs, permissions, and change-approval runbooks.

### 26.3. Never Invent Generic Bandwidth Flags

Not every MongoDB release exposes a simple per-chunk "copy rate MiB/s" flag. Practical throttling relies on scheduling windows, migration concurrency, I/O environments, and version-supported settings.

**Never put unverified flags into a runbook**, such as inventing `--balancer-rate-limit=...` and assuming MongoDB supports it.

### 26.4. When the Shard Key Creates a Hot Key

Moving an overloaded chunk may just shift the hot shard from A to B. If it cannot split because many records share one shard-key value, revisit shard keys, data models, bucketing/salting, or resharding.

The balancer **cannot manufacture parallelism for a single hot logical key** merely by changing addresses.

### 26.5. Measure Before and After

Before migration:

- How much QPS/IOPS is Shard A taking?
- How much headroom does Shard B have?
- Are queries scatter-gathering?
- Which chunks were picked and why?

After migration:

- Did skew actually decrease?
- Did foreground p99 improve or worsen?
- Did cross-shard hops increase?
- Do cache warm-up and compaction still cause spikes?

---

## 27. Cassandra: Streaming/Repair and Protecting Foreground Traffic

Cassandra streams data between nodes during bootstrap, replace, decommission, or repair; data distributes by partition/token ranges.

### 27.1. What to Observe

In a Cassandra environment with proper access:

```text
nodetool status
nodetool netstats
nodetool compactionstats
nodetool tpstats
```

These commands show topology, streaming, compaction, and thread-pool activity per version.

Monitor:

- Active stream sessions and progress.
- Network bytes/sec between source and target.
- Read/write p99 on serving replicas.
- Pending compactions and disk headroom.
- Tombstone/repair states and node downtime duration.
- Read/write consistency levels and timeouts.

### 27.2. Streaming Throughput Controls

Cassandra exposes streaming throughput configuration by version and link type (intra-DC vs. inter-DC). Verify **exact option names, units, inter-DC scope, and online mutability** for your version.

Never copy commands verbatim from old tutorials when newer releases changed units or defaults.

### 27.3. Repairs Can Compete With Bootstrapping

A newly added node may require repair/anti-entropy per policy. Running heavy streaming and heavy repairs concurrently multiplies I/O.

Coordinate **concurrent repair/stream sessions** and watch compaction—not just network throttles.

### 27.4. When Another Replica Is Already Down

With `RF=3` and quorum reads/writes, the cluster may have only two surviving replicas. Saturating those two donors with bootstrap traffic can cause business timeouts or failed ACKs.

Restoring redundancy is urgent, yet transfer rates must respect **the survival of remaining serving nodes**.

---

## 28. Redis Cluster: Resharding and Slot Migration Latency Impacts

Redis Cluster partitions the keyspace into hash slots. When adding nodes or balancing, it transfers slot ownership and associated keys.

### 28.1. Conceptual Slot Move

```text
Before:
  Slot S belongs to Node A

During move:
  Keys in S migrate per protocol
  Clients may receive redirects/route updates

After:
  Slot S belongs to Node B
```

Redis Cluster defines migration states/redirects and multi-key rules during moves; use **official `redis-cli` cluster management or supported APIs** rather than moving keys manually and editing metadata.

### 28.2. Observability

```redis
CLUSTER INFO
CLUSTER NODES
INFO stats
INFO commandstats
```

Check:

- Slot ownership and migration states.
- Command latencies/slowlog.
- Node CPU, network, memory.
- Replica lag and persistence.
- Client redirects/timeouts.
- Key counts and hot slots.

### 28.3. A Hot Slot Does Not Split Automatically

If one hash slot attracts most workload, moving it from A to B merely relocates the hotspot. Adding nodes does not subdivide a single slot into smaller slots.

You may need to redesign keys/hash tags or caching/read paths.

### 28.4. Throttle via Batch Size and Concurrency

Depending on tooling and version, resharding exposes batch-size/concurrency knobs. Never assume `redis-cli` flag names stay fixed across versions; check `--help` and docs in your target environment.

Batches that are too large cause latency spikes; batches that are too small drag migration out with control/redirect overhead.

---

## 29. DynamoDB and Managed NoSQL: Fewer Knobs, Yet SLOs Remain the App's Responsibility

In managed NoSQL, users typically do not choose when or how fast internal physical partitions move. The provider handles physical rebalancing while the customer manages workloads, tables/indexes, capacity, and API-exposed backfills.

### 29.1. Do Not Assume Visibility Into Every Internal Migration

DynamoDB manages physical partition splitting, storage placement, and adaptive capacity internally. Never base capacity plans on "Node A copies to Node B at 100 MiB/s" when the service exposes no such primitive.

### 29.2. User-Controlled Tasks

- Imports/exports/bulk writes/backfills.
- Global secondary index (GSI) creation or data projections.
- Cross-region replica setups per service features.
- Application-driven table-to-table migrations.
- Batch worker quotas or throughput.
- Retries, concurrency, and exponential backoff.

Read documentation for each feature; an **index backfill** consumes resources differently from an application item-copy worker.

### 29.3. Application-Side Rate Limiting

When writing item-migration scripts, use token buckets denominated in **request units / consumed capacity** rather than MiB/s.

A 1 KiB item and a 100 KiB item incur different API costs and service limits. **Counting raw requests/s alone is insufficient** to protect capacity.

### 29.4. Backoff When Throttled

When APIs return throttling/rate-limit errors, workers must lower concurrency, apply exponential backoff with jitter, and preserve idempotency. Never hammer retries and starve foreground traffic.

---

## 30. Rebalance vs. Resharding: Same Limits, Different Correctness Boundaries

**Rebalancing** usually moves ownership/data under the existing shard key. **Resharding** changes the routing key, often requiring a new dataset layout.

### 30.1. Rebalance

Primary risks:

- Background load slowing source/target.
- Moving hot chunks/token ranges inappropriately.
- Routing metadata transitions.
- Clean ownership and log-state cutover.

### 30.2. Resharding

Additional risks:

- Backfilling data under the new key.
- Dual reads/dual writes or CDC between old/new layouts.
- Changing scope of unique constraints.
- Mapping between old and new routing keys.
- Cutover with older client versions.
- Temporary storage doubling while two layouts coexist.

### 30.3. Slowing Down Does Not Replace a Migration Protocol

A slow copy script lacking change capture still drops mutations occurring mid-copy.

Safe speed and **data correctness** are independent requirements:

\[
\text{MigrationSuccess}
=
\text{CorrectTransfer}
\land
\text{AcceptableServiceImpact}
\land
\text{SafeCutover}.
\]

---

## 31. Verifying Consistency During Movement

A migration must ensure the target reflects a valid state. Never use a rate limit as a substitute for correctness mechanisms.

### 31.1. Snapshots and Logs Must Connect Seamlessly

Never do:

```text
Copy data as of T0
Wait several hours
Start reading logs from T1 > T0
```

Updates between T0 and T1 will be missed.

### 31.2. Deletes and Tombstones

If a document is deleted post-snapshot, the target must receive and apply the delete per engine semantics. Otherwise, deleted documents resurrect after cutover.

### 31.3. Transaction Boundaries

When transferring funds or updating multiple documents in engine-supported transactions, migration must never expose a state holding only half of a committed transaction.

### 31.4. Replay Idempotency

If a delta arrives twice after network retries, the receiver must never apply a logical increment twice. Engines enforce log-sequence/transaction identity; application migrations need equivalent idempotency.

### 31.5. Read-Your-Writes Post-Cutover

A client acknowledged on the old owner must still observe that write after routing shifts to the new owner per consistency contract.

Switching routers does not by itself prove every session satisfies minimum read watermarks.

---

## 32. Case Study: Shard A Is Hot, Shard B Has Headroom

Suppose a three-shard cluster starts at:

| Shard | Read+write QPS | Disk busy | Storage |
| --- | ---: | ---: | ---: |
| A | 50,000 | 88% | 800 GiB |
| B | 12,000 | 45% | 450 GiB |
| C | 11,000 | 42% | 500 GiB |

Numbers are **hypothetical problem inputs**.

### 32.1. Goal

Move some partitions from A to B/C to relieve pressure on A **without pushing order-request p99 past SLO**.

### 32.2. Do Not Start With "Move 200 GiB"

Identify which partitions drive the 50,000 QPS. If 200 GiB is cold data, moving it trims disk usage without relieving load.

Per-partition breakdown:

| Partition | Size | QPS | Mutation rate | Notes |
| --- | ---: | ---: | ---: | --- |
| P1 | 40 GiB | 18,000 | High | Hot; check if splittable |
| P2 | 35 GiB | 9,000 | Medium | High load-relief candidate |
| P3 | 150 GiB | 300 | Low | Mainly storage balancing |
| P4 | 20 GiB | 6,000 | High | Hot yet small |

### 32.3. Step 1: Check Whether P1 Can Split

If P1 represents an indivisible hot key, moving P1 simply overheats the new node. You may need salting/bucketing or caching rather than migration alone.

### 32.4. Step 2: Move P2 or P4 Under Control

Suppose P2 delivers strong load relief and targets have headroom. Start one migration on one donor at a conservative rate, stepping up only after measuring p99.

### 32.5. Step 3: Monitor Both Source and Target

During copy:

- Is A's disk busy rising or falling?
- Are B's apply/index compaction paths bottlenecking?
- How much foreground QPS remains on A?
- Is replication lag climbing?
- Does log retention cover catch-up?
- Are timeouts or write-concern errors changing?

### 32.6. Step 4: Measure Post-Cutover

If A drops from 50,000 to 41,000 QPS and B rises from 12,000 to 21,000, the move helped shift load. Still verify **post-warm-up p99, cost, and SLOs** rather than stopping at QPS deltas.

### 32.7. Step 5: Adjust the Plan

If migration spikes A's p99 while draining backlog slowly, throttle down or pause and inspect donor/disk/retention. If P1 remains hot, fix the partitioning model instead of piling on more moves.

---

## 33. An Online Migration Runbook With Guardrails

This runbook is a **template framework**, not direct commands for every NoSQL engine.

### Phase A — Preparation

1. State the exact goal: cut p99, fix disk skew, replace a node, or shift AZs.
2. Identify target shards/partitions and justify why.
3. List donor, destination, and impacted tenants.
4. Capture baseline p95/p99, errors, QPS, disk/network, and replication lag.
5. Verify quorum and replica health.
6. Estimate bytes, mutation rate, copy duration, and log window.
7. Set cluster-wide and per-node/link caps.
8. Define throttle-down, pause, and rollback thresholds.
9. Prepare rollback/recovery runbooks.
10. Verify backup/restore paths and operator permissions.

### Phase B — Canary

1. Pick one small, observable, low-risk migration.
2. Start at a low transfer rate.
3. Cap at one active task on the donor.
4. Observe a window long enough to see cache/I/O/compaction effects.
5. Compare against baseline under similar traffic.
6. Raise concurrency only if guardrails stay green.

### Phase C — Execution

1. Dispatch moves through an admission-gated scheduler.
2. Adjust rates from SLO and resource pressure.
3. Monitor backlog and log retention together.
4. Never assign new tasks onto a hot donor.
5. Throttle down or pause if foreground degrades.
6. Never force cutover before data/metadata readiness passes.

### Phase D — Cutover and Verification

1. Confirm snapshot + deltas applied cleanly.
2. Transfer ownership/routing via engine protocol.
3. Verify read/write correctness and idempotency.
4. Watch errors/redirects/retries as clients refresh routes.
5. Monitor cache warm-up, compaction, and post-move work.
6. Evaluate new shard skew against original goals.

### Phase E — Wrap-Up

1. Clean up old data via engine-safe mechanics.
2. Confirm space reclaimed and index health.
3. Verify replica placement/failure domains.
4. Record rate configs and pause/boost decisions.
5. Measure across a representative post-migration load window.
6. Update topology docs, capacity plans, and operational lessons.

---

## 34. Rollback and Pause on Incidents

Not every migration has a simple "undo" button.

### 34.1. Pausing Leaves Intermediate State

Where supported, pausing relieves load and preserves checkpoints to resume later. Yet replay logs remain bounded by retention, so long pauses are not indefinitely safe.

### 34.2. Aborting May Require Rebuilding

If log watermarks expire or target data corrupts, discard target state and re-initialize via protocol. Never patch missing slices manually without consistency boundaries.

### 34.3. Before Cutover vs. After Cutover Differ

- **Before cutover:** the old source typically remains authoritative; halting copy rarely disrupts routing.
- **After cutover:** the target may hold newly committed writes; reverting to the old source without reverse replay or fencing loses data.

### 34.4. Fencing the Old Owner

Once write authority moves, the old owner must no longer accept valid writes. Use versions/epochs/terms or engine authority enforcement to prevent split brain.

### 34.5. Protecting Unknown Write Outcomes

Clients can time out right at cutover. A write may have committed while its response dropped; retries must carry stable operation IDs and use idempotency/reconciliation to avoid creating duplicate logical orders.

### 34.6. Recover Before Resuming Rebalancing

If migration triggers lost quorum or full disks, prioritize **restoring safety and foreground service**. Stop automation from launching new tasks while an incident remains unresolved.

---

## 35. Performance Tests Must Mirror Production

You cannot determine a "safe migration rate" from a tiny dataset on an idle machine.

### 35.1. Representative Data

- Many small partitions alongside some very large ones.
- Heavy-tailed hot-key distributions.
- Mixed old/new data with updates/deletes/tombstones.
- Realistic indexes and document sizes.
- Tenants with differing activity levels.
- Enough volume to trigger real I/O and compaction.

### 35.2. Concurrent Workload

Mix together:

- Detail reads / latest-order reads.
- Order writes / status updates.
- Conditional inventory updates.
- Multi-document transactions where applicable.
- Quorum/replication traffic.
- Realistic background compaction/backups.

### 35.3. Rate Ladder Experiments

Test stepped caps such as:

| Experiment | Illustrative rate limit | Purpose |
| --- | ---: | --- |
| T1 | 20 MiB/s | Conservative baseline |
| T2 | 40 MiB/s | Conditional increase |
| T3 | 60 MiB/s | Inspect SLO and I/O |
| T4 | 80 MiB/s | Only if headroom remains |
| T5 | Adaptive | Compare control policy |

**Never fabricate latency numbers.** Record p95/p99, error rates, copy duration, backlog, log margins, and donor/target load for every run.

### 35.4. Failure Tests

- Donor dies mid-snapshot.
- Another replica dies mid-migration.
- Leader changes mid-catch-up.
- Packet loss on cross-AZ links.
- Target disk I/O saturates.
- Client times out right at cutover.
- Log retention runs short.
- Controller receives delayed metrics or loses connectivity.

Goal: confirm the system **never violates correctness** and throttles/recovers properly.

---

## 36. Formula for Comparing Options: Time, Impact, and Risk

Never judge a migration strategy solely by hours to finish.

Compare in a table:

| Criterion | Fast migration | Cautious migration | Adaptive migration |
| --- | --- | --- | --- |
| Copy duration | Shorter | Longer | Load-dependent |
| Peak disk/network | Higher | Lower | Dynamically bounded |
| p99 impact | Potentially large | Usually easier to contain | Needs reliable controller |
| Log retention pressure | Short copy, yet replay may choke | Higher due to long window | Must monitor closely |
| Complexity | Low with single cap | Low | Higher |
| Burst responsiveness | Poor | Poor under variable load | Good when well-tuned |
| Starvation risk | Lower | Higher | Needs minimum progress floor |

### 36.1. Conceptual Cost Function

Consider:

\[
J =
w_1 \cdot \text{ForegroundSLOPenalty}
+
w_2 \cdot \text{MigrationTime}
+
w_3 \cdot \text{InfrastructureCost}
+
w_4 \cdot \text{FailureRisk}.
\]

Weights cannot be chosen without product priorities. **Hard invariants**—such as zero lost commits and intact quorum—must never be traded away for a lower composite score; they are hard constraints before minimizing $J$.

---

## 37. Common Mistakes

### 37.1. "It runs in the background so it won't affect requests"

False. Background copying competes with foreground traffic for CPU, disk, caches, and network.

### 37.2. "Limiting network to 100 MiB/s means disk only adds 100 MiB/s"

No. Index builds, WAL, compaction, and random I/O amplify disk cost.

### 37.3. "Only throttle down when CPU hits 100%"

No. Disk queues, a single hot partition, NICs, or write concerns can saturate long before CPU.

### 37.4. "p50 is normal so migration is safe"

No. p99, timeouts, and small tenants' workloads may already be suffering.

### 37.5. "Slower is always safer"

Not always. Prolonged snapshots can exceed log retention or leave fault tolerance degraded too long.

### 37.6. "99% copied means ready for cutover"

No. Delta backlogs, indexes, consistency watermarks, and readiness may still lag.

### 37.7. "Per-task limits are enough"

No. Multiple tasks can jointly saturate a donor or shared link. Enforce global/per-node/per-link budgets.

### 37.8. "More parallel migrations are always faster"

No. Contention, compaction, and retries can drop total throughput and hurt foreground latency.

### 37.9. "Relieve load by moving any hot partition"

If an un-splittable hot key drives it, moving simply shifts which node burns hot. Fix the hot key/data model.

### 37.10. "The balancer automatically moves only cold data first"

Never assume that. Inspect your engine's candidate selection, metrics, and policies.

### 37.11. "Migration completed means impact is over"

No. Cache warm-up, cleanup, compaction, and routing refreshes still cause spikes.

### 37.12. "Watch only migration throughput"

No. Track foreground latency/errors, replica lag, quorum, and disk pressure.

### 37.13. "Enough quorum nodes means requests meet SLO"

No. Node count may satisfy quorum while an overloaded donor causes write-concern timeouts.

### 37.14. "Target is healthy so send all traffic immediately"

Target may still have cold caches/indexes or lag behind consistency/readiness.

### 37.15. "On timeout, retry migration with a new task"

Spawns duplicate moves, metadata conflicts, and extra load. Reuse task IDs and inspect state.

### 37.16. "Roll back post-cutover by flipping the router back"

If the new owner accepted writes, reverting blindly loses data. Use proper failback/replay protocols.

### 37.17. "Set one optimal speed forever"

Foreground load and headroom vary by hour, day, and events. Re-measure, adjust, or use adaptive policies.

### 37.18. "Extending log retention is free"

Larger logs consume extra disk and affect recovery and operations. Plan capacity accordingly.

### 37.19. "Managed cloud services protect all SLOs automatically"

Providers manage physical migrations; apps still own workloads, quotas, write correctness, backfills, and client latency.

### 37.20. "An adaptive controller needs no manual override"

When telemetry drops or odd incidents hit, operators must have controlled pause/override switches.

---

## 38. Practice Exercises

### Exercise 1: Network Budget

A link has 250 MiB/s usable bandwidth. Foreground uses 90 MiB/s, other replication uses 60 MiB/s, and 30 MiB/s must stay reserved. What is the initial migration cap in the simple model?

**Hint:** $250-90-60-30=70$ MiB/s.

### Exercise 2: Donor vs. Target

Donor has 120 MiB/s spare, target can accept 80 MiB/s, and the link has 100 MiB/s spare. Which cap do you pick?

**Hint:** At most 80 MiB/s before factoring amplification and bursts.

### Exercise 3: Copy Time

You must copy 360 GiB at 60 MiB/s effective speed. Estimate snapshot copy duration.

**Hint:** $360\times1024/60$ seconds, excluding delta replay.

### Exercise 4: Growing Backlog

New writes generate 75 MiB/s while target replays 60 MiB/s. How does backlog evolve?

**Hint:** Grows ~15 MiB/s in the simple model; cannot catch up.

### Exercise 5: Retention

A migration estimates 4 hours to copy and 1 hour to catch up, yet logs retain at most 3 hours of history. Is the current copy rate safe?

**Hint:** No; change design/capacity/retention/timing—never cut over with missing logs.

### Exercise 6: p99 vs. p50

p50 stays flat, yet payment API p99 jumps from 100 ms to 2 s during migration. Should you raise copy speed?

**Hint:** No. Inspect p99 guardrails, errors, disk queues, and migration impact.

### Exercise 7: Concurrency

Three tasks capped at 90 MiB/s each share a link with only 180 MiB/s allocated to migration. What is the problem?

**Hint:** Aggregate caps reach 270 MiB/s; you need a global limiter or admission gate.

### Exercise 8: Token Bucket

A bucket refills 40 MiB tokens/s with 80 MiB capacity. How does it differ from a strict non-burst limiter?

**Hint:** Allows brief bursts using saved tokens while capping the long-term average.

### Exercise 9: Oscillating Controller

p99 oscillates around 200 ms and the rate jumps up and down constantly. Propose two anti-oscillation mechanisms.

**Hint:** Hysteresis, cooldowns, smoothing, and sufficient sample counts.

### Exercise 10: Overloaded Donor

Migration just started and donor disk queues spike while network sits at 30%. Should you raise the network cap to finish faster?

**Hint:** No. Disk is the bottleneck; lower concurrency/copy rate or change the donor plan.

### Exercise 11: Compaction

Why can an LSM destination hit write stalls even when copy network bandwidth is throttled?

**Hint:** SSTable ingest/flushes/compaction and write amplification.

### Exercise 12: Hot Partition

One partition generates 70% of cluster QPS. The rebalancer moves it from A to B; post-move, does the problem disappear?

**Hint:** The hotspot likely just relocated; you need splits/buckets/salts/caching or dedicated capacity.

### Exercise 13: Storage Skew vs. QPS Skew

Three shards hold nearly equal bytes, yet one shard drives 80% of QPS. Should you select migrations primarily by byte metrics?

**Hint:** No. Measure per-partition QPS/IOPS and expected load-relief benefit.

### Exercise 14: Cutover

Why is a byte-rate limiter never the sole protection during routing cutover?

**Hint:** Cutover requires readiness, fencing, consistency, retry/idempotency, and capping concurrent cutovers.

### Exercise 15: Cleanup

After cutover finishes, disk write latency stays high. What background work may still be running?

**Hint:** Cleanup, compaction, index/cache warm-up, log replay, or repairs.

### Exercise 16: Multi-Tenant

Tenant A triggers migration; Tenant B has low traffic yet strict SLOs. Why can cluster-wide p99 miss Tenant B's degradation?

**Hint:** B's small sample count gets drowned out by A; monitor by tier/tenant/endpoint.

### Exercise 17: MongoDB

A shard runs hot and the balancer moved a large chunk, yet p99 did not improve. Give three hypotheses.

**Hint:** Moved a cold chunk, un-splittable hot key, or target overloaded / cross-shard fan-out increased.

### Exercise 18: Cassandra

A new Cassandra node is streaming data while compaction backlogs rise and read p99 worsens. Which metrics and knobs should you inspect?

**Hint:** `netstats`, `compactionstats`, disk IOPS, version-appropriate stream concurrency/throughput, and foreground latency.

### Exercise 19: Redis Cluster

A hot hash slot is moving between two Redis nodes; client redirects and command latencies climb. How do you throttle it?

**Hint:** Tune batch size, concurrency, check slot states and `CLUSTER INFO`/latency; if the slot stays hot, redesign keys.

### Exercise 20: Managed NoSQL

A worker backfills items into DynamoDB. Why is capping requests/s alone insufficient?

**Hint:** Consumed capacity depends on item size and API; enforce capacity-unit quotas/backoff and retry idempotency.

### Exercise 21: Minimum Rate

A task must keep backlog within log retention, yet speeding up enough breaks foreground SLOs. What should you do?

**Hint:** Conclude no safe rate exists currently; increase capacity/retention, switch donors, reschedule, or change architecture.

### Exercise 22: Donor Dies Mid-Copy

If the donor dies after the target copied 80% of a snapshot, can you arbitrarily pull the remaining 20% from another donor?

**Hint:** No, unless the engine protocol guarantees identical snapshot/log history. Let the engine coordinate resume/restart.

### Exercise 23: Post-Timeout Retries

A client sends a write during cutover, gets no response, and retries with a brand-new business ID. What is the risk?

**Hint:** Duplicate business operation; use stable idempotency keys and reconciliation.

### Exercise 24: Post-Cutover Rollback

After ownership moved to B and B took 100 new writes, can you point routers back to A immediately?

**Hint:** No if A lacks those writes; follow failback/replay/fencing protocols.

### Exercise 25: Designing a Measurement Matrix

Design an experiment matrix comparing static caps of 20, 40, 60, 80 MiB/s against adaptive throttling.

**Hint:** Record p95/p99, error rates, bytes copied, backlog, log margin, source/target I/O, completion time, and correctness outcomes.

### Exercise 26: Designing a Complete Policy

A system has three shards, two AZs, 100,000 requests/s, two critical tenants, and one overheated shard. Specify:

1. SLOs that must not be breached.
2. Which partitions to move first.
3. Donor/destination/link budgets.
4. Max concurrent moves.
5. Throttle-down/pause thresholds.
6. How log retention is tracked.
7. Cutover and rollback criteria.
8. Failover and correctness tests.

**Hint:** Never invent "pretty" numbers without a baseline; state assumptions and matching safe choices.

---

## 39. Checklist Before, During, and After Throttled Data Movement

### Before Migration

1. Clarify the real goal: balance **storage**, **QPS**, **I/O**, or restore **redundancy**.
2. Distinguish shard/partition migration from replica bootstrapping and resharding.
3. Evaluate candidate partitions by hot keys, size, delta rate, and net benefit.
4. Capture baseline workload: read/write p95/p99, errors, QPS, disk/network.
5. Evaluate donor, target, and shared links—not just cluster-wide totals.
6. Verify quorum, replica health, and failure domains.
7. Set hard guardrails for integrity, free disk, and write concern.
8. Set cluster, node, link, and tenant-level rate/concurrency caps.
9. Estimate copy duration, delta backlog, and log retention.
10. Prepare pause/abort/cutover/rollback runbooks and operator overrides.

### During Migration

11. Start with a small canary or conservative rate.
12. Annotate rate changes, tasks, and impacted shards.
13. Monitor foreground p99 and timeouts by endpoint/tenant.
14. Monitor disk queues, IOPS, compaction, caches, and network.
15. Watch snapshot progress **alongside** delta backlog and log windows.
16. Adjust speeds with guardrails, cooldowns, and hysteresis.
17. Admit no new tasks onto overloaded donors/targets.
18. Never raise rates solely because cluster-average CPU looks idle.
19. Never drop tombstones, transaction metadata, or log checkpoints.
20. Never cut over before data/role/routing readiness is met.

### After Migration

21. Verify correct owner/routing and fencing of the old owner.
22. Reconcile data/commits using engine tooling.
23. Verify read-your-writes, retry idempotency, and error rates.
24. Keep monitoring compaction/cache warm-up/cleanup.
25. Measure p99 and skew under representative post-move load.
26. Confirm placement/failure domains did not degrade.
27. Verify physical storage reclaimed and sufficient disk headroom.
28. Weigh balancing gains against migration time, cost, and risk.
29. Update runbooks, SLO guardrails, and capacity plans for next time.

### Quick Decision Table

| Observation | Action to consider |
| --- | --- |
| Foreground healthy, headroom available | Increase rate gradually under control |
| p99 rising, disk/network pressure high | Lower rate or concurrency |
| Write-concern timeouts / quorum errors | Stop admitting new moves; protect correctness |
| Log retention running out | Evaluate adding capacity/rebuilding/changing plan |
| Backlog growing despite copy nearly done | Check $\mu$ vs. $\lambda$; never cut over early |
| Indivisible hot key | Change data model/buckets/salts/cache; don't just move |
| Single surviving donor holding quorum | Throttle aggressively and prioritize serving availability |
| Target overloaded post-copy | Ease routed traffic, wait for compaction/cache readiness |
| Controller oscillating | Add hysteresis, cooldowns, and larger sample windows |
| Migration done yet skew unimproved | Revisit candidate selection metrics and rebalance plan |

**Conclusion:** Throttling data movement is not picking one MiB/s number and walking away. It is a **feedback-driven resource management problem** that keeps business requests within SLO while ensuring migration catches up, finishes, and cuts over safely. Combine **donor/target/link budgets, concurrency caps, token buckets or adaptive throttling, admission control, monitoring p95/p99 alongside backlogs and log retention, and failure runbooks**. Optimal execution is not "copying fastest," but **moving fast enough with acceptable impact while genuinely relieving hotspots or restoring fault tolerance without compromising correctness**.
