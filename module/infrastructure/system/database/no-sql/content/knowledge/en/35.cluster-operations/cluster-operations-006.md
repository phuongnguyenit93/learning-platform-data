# Managing Background Synchronization, Rebalancing, and Data Cleanup Tasks

A NoSQL cluster does far more than handle `GET`, `INSERT`, `UPDATE`, or `DELETE` requests from a Java application. Even with zero direct user requests, nodes may still need to **sync replicas**, **catch up write logs**, **repair replica divergence**, **move partitions between nodes**, **compact storage files**, **purge expired data**, **rebuild indexes**, **take backups**, and **recover derived read models**. This work runs in the background while sharing the **exact same CPU, RAM, disk IOPS, network, and free disk space** as business queries.

Without proper coordination, a "maintenance" job can cause a worse outage than the problem it tried to fix:

- Adding a node while streaming data too fast pushes API p99 from 80 ms to 2 seconds.
- Running repair simultaneously on every replica saturates disk I/O and the network.
- TTL creates massive tombstones, compaction falls behind, and queries scan dead records.
- Reindexing an entire collection overloads the NoSQL source and leaves CDC lagging.
- Moving shards right after a cluster failover consumes the headroom needed for recovery.
- Deleting source data before all replicas and consumers receive the delete event causes old data to reappear.

This lesson belongs to the **Cluster Operations** chapter of the **Database No SQL** module, covering **Managing Background Synchronization, Rebalancing, and Data Cleanup Tasks**.

Learning objectives:

1. Classify background tasks by **nature, priority, risk, and resource demand**.
2. Budget **CPU, disk, network, concurrency, and free space** so foreground traffic stays within SLO.
3. Design jobs with **checkpoints, retries, idempotency, leases/fencing, and pause/resume controls**.
4. Understand the phases of **replica catch-up, repair, rebalance, compaction, TTL cleanup, and index backfills**.
5. Recognize differences across MongoDB, Cassandra, Redis Cluster, OpenSearch, and DynamoDB.
6. Build dashboards, alerts, runbooks, and failure/overload tests for background tasks.

> **Principle:** A background task only "succeeds" when it finishes with **accurate data, accurate ownership, and proper safety**, without starving user-facing traffic of its capacity. A job reporting `COMPLETED` while breaking API SLOs or introducing replica drift is still an operational failure.

---

## 1. Foreground Work vs Background Work

**Foreground work** is triggered by requests where a user or application is waiting for a result:

```text
Client -> API -> NoSQL -> Result
```

**Background work** is triggered by schedulers, cluster controllers, changelogs, or operational commands:

```text
Scheduler / cluster controller / CDC
               |
               v
  Repair / compaction / rebalance / TTL / backfill
               |
               v
           Storage/replicas
```

The distinction is about **who triggers it and who waits**, not importance. Background replica recovery or legally mandated data deletion can be **more urgent** than a low-priority analytics query.

### 1.1. Shared Resources

Both streams compete for:

- Disk IOPS and bandwidth.
- CPU for compression/decompression, hashing, and serialization.
- RAM for buffers, page cache, and compaction.
- Network across nodes, AZs, and regions.
- Connection pools, threads, and file descriptors.
- Free disk space for temporary files, snapshots, and recovery.
- Access to transaction, log, and metadata locks.

### 1.2. The Goal Is Not "Turn Off All Background Work"

Blocking compaction increases read amplification. Deferring repair too long lets replicas drift, making node loss dangerous. Halting cleanup fills disks. The goal is **throttling aligned with SLOs and deadlines**, not indefinite postponement.

---

## 2. Map of Background Task Groups

| Group | Purpose | Examples | Risks when overloaded or delayed |
| --- | --- | --- | --- |
| **Replica catch-up** | Sync a new or returning node | Log replay, snapshot transfer | High network/disk load; lagging replicas |
| **Anti-entropy/repair** | Detect and fix replica divergence | Digest/range comparison, streaming | High I/O; delaying risks persistent divergence |
| **Rebalance/resharding** | Move partition ownership or data | Chunk migration, slot migration | Dual traffic, temp capacity, routing shifts |
| **Compaction/merge** | Optimize storage layers and safely purge obsolete data | LSM SSTables, index segments | CPU/I/O/temp disk spike; backlog causes read amplification |
| **TTL/garbage cleanup** | Purge expired data and orphan records | Tombstones, expire, purge | Disk growth; deletion lag |
| **Index/backfill** | Build new read paths or schemas | Secondary index builds, search reindex | Source scans, sink writes, catch-up lag |
| **CDC/materialization** | Propagate source changes to derived tables/caches/indexes | CDC consumers, read projections | Backlog, stale reads, out-of-order events |
| **Backup/snapshot** | Create recovery points | Incremental/full backups | Storage/network/cost; stale backups |
| **Restore/recovery** | Recover from faults | Snapshot restore + log replay | Impact on RTO/RPO, ownership, consistency |
| **Integrity/audit cleanup** | Reconcile and purge excess data | Reconciliation, orphan removal | Accidental deletes or lingering drift |

### 2.1. Same Name, Different Semantics Across Engines

`repair` in Cassandra, replica synchronization in MongoDB, and shard recovery in OpenSearch are not the same API. Never copy commands, timelines, or completion criteria across engines.

---

## 3. Distinguishing Synchronization, Balancing, and Cleanup

**Synchronization** brings replicas or read models up to date with the source per contract.

**Balancing** shifts data placement or work distribution to improve capacity, placement, and availability.

**Cleanup** removes expired data or optimizes storage representation, only once retention and deletion safety rules are met.

### 3.1. Example of Three Chained Tasks

A new node joins:

```text
Allocate node
    |
    v
Rebalance/assign ranges
    |
    v
Copy initial data
    |
    v
Replay changes / catch up
    |
    v
Verify data and ownership
    |
    v
Remove obsolete copies / compact cleanup
```

Steps may overlap depending on engine. **Never** jump straight from "snapshot copied" to "delete old source copies."

### 3.2. "Data Cleanup" Happens in Stages

A record marked deleted may not disappear from disk right away. An expired TTL cache key may only vanish on access or during background expiration sweeps. A deleted search document can linger in old segments until merged. Distinguish these stages clearly.

---

## 4. What Must Be True Before Running

Background jobs need **preconditions**, such as:

- The cluster is not suffering an unplanned quorum or availability outage.
- Sufficient free disk headroom exists for temp files, streams, and rollback.
- Network bandwidth and budgets are accounted for.
- Permissions and source identities are valid.
- No conflicting job is running on the same shard/range if unsupported by the engine.
- Snapshot, oplog, changelog, or broker retention covers catch-up duration.
- A checkpoint, rollback, and resume strategy exists.
- Owner, change record, and stop criteria are defined.
- Readiness/health signals are trustworthy.
- A throttling plan exists if foreground p99 degrades.

### 4.1. "Healthy" Is Not One Single Boolean

A cluster can report green health while CDC lag climbs, backups fail, or one node nears disk full. Admission rules must inspect **metrics relevant to that specific job**.

---

## 5. Lifecycle of a Background Job

A general model:

```mermaid
flowchart TD
    A[CREATED] --> B[VALIDATING]
    B -->|OK| C[QUEUED]
    B -->|Invalid| F[REJECTED]
    C --> D[RUNNING]
    D -->|Checkpoint| D
    D -->|Resource budget exceeded| E[PAUSED]
    E -->|Budget available| C
    D -->|Retryable error| G[RETRY_WAIT]
    G --> C
    D -->|Fatal error| H[FAILED]
    D -->|Data verified| I[VERIFYING]
    I -->|Pass| J[COMPLETED]
    I -->|Mismatch| H
```

### 5.1. Do Not Equate `PAUSED` with `FAILED`

Controlled pausing because foreground p99 crossed SLO can be expected protective behavior. `FAILED` means the job needs intervention or cannot finish under protocol rules.

### 5.2. State Must Survive Restarts

If the scheduler restarts and forgets checkpoints, it can repeat hours of scanning/copying. Persist job records and progress in durable storage.

### 5.3. Completion Has Multiple Levels

- **Work accepted:** scheduler accepted the job.
- **Work executed:** steps ran.
- **Data applied:** changes reached the target.
- **Verified:** state and ownership validated.
- **Safe to retire source:** all preconditions for purging old copies hold.

Never collapse all five into one `success=true`.

---

# Part I — Resource Budgeting and Scheduling

## 6. Put Foreground SLOs Ahead of "Run Jobs at Max Speed"

Metrics to watch while a job runs:

```text
API p50/p95/p99 latency
Errors/timeouts/retries/throttling
Node CPU and heap/GC
Disk throughput, IOPS, queue latency
Network bandwidth and cross-AZ egress
Replication lag and CDC lag
Free disk + temporary space
Compaction/rebuild backlog
```

Policy sketch:

```text
IF foreground p99 > SLO:
    reduce background concurrency/rate
IF disk free < safety threshold:
    pause jobs creating temporary files
IF replica lag exceeds catch-up policy:
    prioritize recovery, postpone optional reindex
```

Derive thresholds from **capacity testing and engine semantics**, never hard-code numbers copied from another system.

### 6.1. Never Throttle a Background Job That Is Actually Rescuing the System

If disk is filling because of a compaction backlog, pausing all compaction can fill the disk faster. Schedulers must weigh the **impact and risk of delaying a job**, not p99 alone.

---

## 7. Calculating Bandwidth Budgets: A Numeric Example

Suppose a node sustains 400 MiB/s of disk read bandwidth in production. Peak foreground traffic uses 240 MiB/s. We want at least 20% capacity reserved as headroom.

\[
B_{\mathrm{headroom}} = 400 \times 0.20 = 80\ \mathrm{MiB/s}.
\]

Remaining theoretical budget for background disk reads:

\[
B_{\mathrm{bg}}
\leq 400 - 240 - 80 = 80\ \mathrm{MiB/s}.
\]

However, the node also handles writes, compaction write amplification, and network traffic. Never grant a job the full 80 MiB/s read rate if **disk write IOPS or CPU is already saturated**.

### 7.1. Check the Network Too

Suppose sustainable inter-node network is 300 MiB/s, foreground uses 210 MiB/s, and we reserve 15% headroom:

\[
B_{\mathrm{network,bg}}
\leq 300-210-45=45\ \mathrm{MiB/s}.
\]

If a streaming job consumes disk and network concurrently, the tighter of the two bounds caps it at **roughly 45 MiB/s** before overhead and write amplification.

### 7.2. Always Keep a Margin

To leave room for replication, retries, and bursts, start jobs lower—say 20–30 MiB/s—and ramp gradually based on p99 and I/O metrics. This is a **strategy example**, not a mandatory config.

### 7.3. Calculations Carry Assumptions

Figures like 400, 240, and 300 MiB/s are illustrative only. Measure real capacity under representative payloads, compaction, RAID/cloud volume limits, caching, and node failures.

---

## 8. Multi-Resource Budgets

Different background jobs stress resources in different ratios.

| Job | CPU | Disk read | Disk write | Network | Temporary storage |
| --- | --- | --- | --- | --- | --- |
| Replica catch-up | Medium | High | High | High | Medium |
| Anti-entropy repair | High | High | Potentially high | High | Varies |
| LSM compaction | High | High | High | Usually low intra-node | Potentially high |
| Search reindex | High | High at source | High at target | High | High |
| TTL cleanup | Low–high | Varies | Varies | Usually low | Varies |
| Backup upload | Medium | High | Low at source | High | Snapshot metadata |
| Restore | Medium–high | High | High | High | High |
| CDC catch-up | Medium | Stream-bound | Sink-bound | High | Queues/checkpoints |

These are **general tendencies**, not rigid resource profiles.

### 8.1. Never Stack Heavy Jobs on the Same Node Simultaneously

A heavy compaction and a full backup scan running together can starve foreground traffic. Schedule across **nodes, shards, racks/AZs, and resource classes**.

### 8.2. Headroom Must Include Failure Modes

If one replica fails, surviving nodes take on extra queries and catch-up streaming. Healthy-state background budgets must not consume the capacity reserved for N-1 recovery.

---

## 9. Priority Is Not Just a FIFO Queue

An illustrative priority hierarchy:

1. **Protecting correctness and safe recovery:** data nearing replication-window expiry, security deletions, urgent node replacements.
2. **Preventing imminent outages:** low disk headroom, compaction backlogs risking write stalls, expiring retention windows.
3. **Meeting operational deadlines:** backups before RPO, periodic repairs, CDC catch-up for freshness SLOs.
4. **Improving capacity balance:** rebalancing, shard redistribution.
5. **Non-urgent optimizations:** optional reindexes, non-urgent archiving/cleanup.

### 9.1. Rules Are Never Absolute

An overly heavy full repair during peak hours can break availability; slice and throttle it. A compliance-bound backup may outrank routine rebalancing.

### 9.2. Starvation

If low-priority jobs are deferred indefinitely, garbage data and drift accumulate. Schedulers need a **maximum deferral time**, deadline alerts, and periodic maintenance budgets.

---

## 10. Coordinating via Admission Control

**Admission control** decides whether a job may start **right now**.

Example policy:

```yaml
taskClass: reindex
scope: catalog-v2
constraints:
  maxClusterConcurrentJobs: 2
  maxPerSourceShardConcurrentReads: 1
  maxPerTargetShardConcurrentWrites: 1
  pauseIf:
    foregroundP99OverSlo: true
    freeDiskBelowSafetyBudget: true
    recoveryInProgress: true
  require:
    checkpointing: true
    idempotentSink: true
    rollbackPlan: true
```

This is a **conceptual schema**, not a default MongoDB or Kubernetes configuration.

### 10.1. Max Concurrency Alone Is Insufficient

Two jobs each pulling 500 MiB/s can still overload a cluster even with `maxConcurrentJobs=2`. Enforce **resource-based throughput caps**.

### 10.2. Limit Scopes

- Cluster-wide.
- Per node/shard.
- Per failure domain.
- Per tenant.
- Per job class.
- Per source/sink dependency.

A cluster-wide cap alone does not stop two jobs from piling onto the same shard.

---

## 11. Token Buckets and Adaptive Throttling

A token bucket issues tokens representing allowed bytes or work units per second.

```text
Job needs 8 MiB read
      |
      v
Request 8 MiB worth of tokens
      |
      +-- tokens available --> do one bounded batch
      |
      +-- no tokens --------> wait / pause
```

### 11.1. Byte-Based Limits Beat Page/Row-Only Limits

A single page or document can be 1 KiB or several MiB. Limiting solely to `100 pages/s` yields erratic throughput whenever payload sizes vary.

### 11.2. Adaptive Control

A controller can throttle down when p99, disk queues, or throttling spike, and ramp back up slowly when headroom returns:

```text
If latency/IO pressure high:
  newRate = max(minRate, oldRate * 0.7)
Else if healthy across several windows:
  newRate = min(maxRate, oldRate + smallStep)
```

This is a **heuristic** requiring hysteresis to avoid rapid rate oscillation.

### 11.3. Never Act on Stale Metrics

If dashboards refresh every 5 minutes, adjusting rates every second will oscillate blindly. Verify metric freshness and define safe fallbacks when telemetry drops.

---

## 12. Maintenance Windows and Time-of-Day Scheduling

Jobs may trigger:

- On a recurring schedule.
- When disk or lag crosses a threshold.
- After deployments or migrations.
- When nodes join or leave the cluster.
- When change streams require a rebuild.
- During DR or recovery drills.

### 12.1. "Nighttime" Is Not Always Low Load

Multi-timezone systems shift peaks. Batch analytics, backups, and customer jobs often run after business hours. Measure actual traffic before picking maintenance windows.

### 12.2. Quiet Hours Still Need Deadlines

Repairs or deletions with hard deadlines must not be pushed back forever because other jobs run daily. Pair calendars with SLOs and safety conditions.

### 12.3. Change Freezes

During major traffic events, pause optional resharding/reindexing while still permitting essential recovery and cleanup. Explicitly define which job classes can bypass freezes.

---

## 13. Splitting Tasks into Stoppable Work Units

A job saying "scan 500 million documents" is unmanageable unless partitioned.

Split it:

```text
Reindex catalog
  - segment 00: hash range A-B
  - segment 01: hash range B-C
  - segment 02: hash range C-D
  ...
```

Or:

```text
Archive event table
  - tenant tier small / month 2024-01
  - tenant tier small / month 2024-02
  - ...
```

### 13.1. Desired Properties of a Work Unit

- Stable ID.
- Bounded scope/range.
- Checkpointable progress.
- Estimated bytes/records.
- Retryable and verifiable.
- Independent of a single in-memory cursor.
- Zero duplicate side effects on rerun.

### 13.2. Avoid Unstable Offset Pagination

On a mutating dataset, `skip/offset` pagination skips or duplicates records. Use keyset cursors, snapshots/log positions, or engine-guaranteed scan mechanisms.

---

## 14. Checkpoints and Restarts

A checkpoint records **how far** a job has safely progressed, for example:

```json
{
  "jobId": "reindex-products-v2",
  "segmentId": "segment-03",
  "cursor": "product-00004569",
  "sourceRevisionWatermark": 8841032,
  "lastAppliedAt": "2026-11-14T08:00:00Z",
  "status": "RUNNING"
}
```

Values are illustrative only.

### 14.1. Safe Ordering

```text
Read batch
    |
    v
Apply idempotently at target
    |
    v
Confirm durable apply
    |
    v
Persist checkpoint
```

If you checkpoint before writing the target and the worker crashes, that batch can be skipped permanently.

### 14.2. Post-Write Checkpoints Can Still Replay Duplicates

A worker can commit to the target and crash before saving the checkpoint. Upon restart, the batch reruns. Therefore, the sink must be idempotent or enforce version guards.

### 14.3. Checkpointing Does Not Guarantee Snapshot Consistency

Saving a cursor does not ensure mutations occurring behind or ahead of the scan cursor are captured. Combine snapshots with log-based stream catch-up.

---

## 15. Idempotency Is a First-Class Requirement

An **idempotent** operation can execute multiple times and yield the same intended state.

Good reindex example:

```text
Upsert search document ID=product-42
SourceRevision=128
Payload=...
```

If the sink accepts only newer revisions, replays never regress state.

### 15.1. Not Every Operation Is Naturally Idempotent

```text
totalSales = totalSales + 100000
```

Running this twice doubles the total. You need a contribution/event ID ledger or deduplicating transaction.

### 15.2. Deletes Also Suffer Replay Races

If delete v14 removed a record from the index, a late-arriving upsert v13 must not recreate it. Enforce tombstones, high-water marks, or version guards.

### 15.3. Idempotency Depends on Scope

A `PUT` with the same document ID may be payload-idempotent yet fire duplicate audit events or emails. Separate side effects and guard each sink independently.

---

## 16. Leases, Locks, and Fencing

When two workers spot an unfinished job, you need an ownership/claim mechanism.

Model:

```text
Job state in durable store:
  status=RUNNING
  owner=worker-7
  leaseUntil=...
  fencingToken=193
```

The worker must renew its lease. If renewal fails, it stops accepting new work immediately.

### 16.1. Why Simple Lock TTLs Are Not Enough

```text
T0: Worker A acquires lock.
T1: A pauses (GC/network), lock expires.
T2: Worker B acquires lock and starts writing.
T3: A wakes up and resumes writing to target.
```

Both workers overlap. If target writes are non-idempotent, data corrupts.

### 16.2. Fencing Tokens

Each new lease issues a monotonically increasing token. The sink or storage authority must **reject writes carrying stale tokens** whenever single-active-writer semantics are needed. Checking the token only in worker memory will not stop A at T3.

### 16.3. Do Not Confuse Fencing Tokens with Source Revisions

A fencing token tracks **worker execution generation**, whereas source revision tracks **data state ordering**. A job may require both.

---

## 17. Retries, Backoff, and Dead-Letter Queues

Classify failures properly:

| Error | Handling strategy |
| --- | --- |
| Sink throttled (429/503) | Bounded exponential backoff + jitter |
| Network timeout | Check outcome; retry idempotently |
| Source snapshot gap | Halt; acquire fresh snapshot/checkpoint |
| Schema mismatch | Quarantine / fix code; never retry endlessly |
| Target quota/disk full | Pause; resolve capacity |
| Lease lost | Worker halts; scheduler reclaims per protocol |
| Data checksum mismatch | Verify/repair; never mark completed |
| Permission/auth failure | Alert and fix identity/secrets; never bypass |
| Deleted source record | Apply tombstone or protocol delete |
| Conflict/invariant violation | Investigate; never overwrite blindly |

### 17.1. Background Retry Storms

If hundreds of tasks time out and retry every second simultaneously, they hammer an already struggling node. Enforce retry budgets at the **job scheduler layer**, not just per HTTP client.

### 17.2. DLQ Is Not "Done"

A quarantined segment remains unverified debt requiring repair, replay, or explicit policy write-off—never count it toward verified completion.

---

## 18. Fairness Across Tenants and Job Classes

One massive tenant can monopolize reindex, compaction, or backup budgets.

Mechanisms:

- Per-tenant concurrency budgets.
- Weighted fair queueing.
- Resource classes: recovery, routine, low priority.
- Max time slices per segment.
- Scheduling across shards/regions to avoid localized hotspots.
- Per-tenant bulk operation quotas.

### 18.1. Do Not Starve Large Tenants Either

Assign higher weights per SLA if needed, while enforcing deadlines and tracking low-priority job age.

### 18.2. Multi-Tenant Correctness

Cleanup jobs must strictly scope by tenant. A prefix/range bug deleting across tenant boundaries is far worse than running a few hours slower.

---

# Part II — Data Synchronization and Replica Repair

## 19. Replica Synchronization Is More Than "Copy All Files"

A new replica typically must:

1. Receive a snapshot or baseline state.
2. Load existing data.
3. Capture mutations occurring during the copy.
4. Replay logs or apply deltas.
5. Verify catch-up against source per consistency/role policy.
6. Transition to eligible read/write serving.
7. Resume steady-state replication.

```mermaid
sequenceDiagram
    participant Source
    participant NewReplica
    participant Router
    Source->>NewReplica: Initial snapshot / data transfer
    Source->>Source: Serve concurrent writes
    Source->>NewReplica: Log / delta catch-up
    NewReplica->>NewReplica: Apply and verify
    NewReplica-->>Router: Eligible under service policy
    Router->>NewReplica: Route approved requests
```

### 19.1. Having Data Does Not Mean Ready

Finishing a snapshot transfer does not mean the replica has applied all trailing deltas or can safely serve reads at the required consistency level.

### 19.2. Catch-Up Window

If the source retains logs for 2 hours while initial copy takes 6 hours, the replica cannot catch up from the initial position unless supported by special protocols or extended retention.

---

## 20. Full Sync vs Incremental Sync

**Full sync** rebuilds a dataset from a baseline snapshot/state.

**Incremental sync** pulls only changes since a known checkpoint, provided logs/history remain and the protocol supports it.

| Factor | Full sync | Incremental sync |
| --- | --- | --- |
| Network | Usually large | Proportional to change volume |
| Disk pressure | Potentially high | Usually lower |
| History requirement | Snapshot/base consistency | Log position / retention |
| Resumability | Engine-dependent | Cursor/offset-based |
| Failure cost | Recopy if uncheckpointed | Replay from checkpoint |
| Risks | Overload, insufficient disk | Log gaps, version conflicts |

### 20.1. Incremental Is Not Always Cheaper

After long downtime where changes touch most of the dataset, incremental replay can cause random I/O storms that cost more than a sequential full sync.

### 20.2. Anchor Checkpoints on an Authoritative Source

Never rely on client-generated `updatedAt` timestamps assuming every mutation was captured. Checkpoints must come from engine-guaranteed snapshots or log positions.

---

## 21. Anti-Entropy: Detecting Divergent Replicas

**Anti-entropy** covers techniques that compare replica contents to detect and heal divergence. Depending on engine, this uses:

- Partition/range digests.
- Merkle trees or hash hierarchies.
- Per-row versions/timestamps.
- Read repair or scheduled repair.
- Replica reconciliation protocols.

### 21.1. Anti-Entropy Differs from Continuous Replication

Continuous replication ships writes on the write path. Anti-entropy catches drift left behind by downtime, dropped messages, lag, or past bugs.

### 21.2. Do Not Assume Every NoSQL System Needs Manual Merkle Repairs

Some managed or consensus-based engines handle consistency/recovery through internal protocols. Verify whether repair applies and how it behaves for your exact engine, version, and topology.

### 21.3. Never Look Only at Root Checksums

A range checksum mismatch requires drilling down to distinguish valid live data, tombstones, schema/version shifts, and snapshot timing. Never "fix" divergence by blindly copying one replica over all others.

---

## 22. How Can Repair Be Risky?

A repair job can:

- Read massive datasets across multiple replicas.
- Burn CPU hashing/digesting.
- Generate heavy streaming traffic.
- Increase disk writes and compaction.
- Queue foreground traffic.
- Hit oversized partitions.
- Restart repeatedly on transient network drops.

### 22.1. Operational Practices

- Split by token ranges or partitions where supported.
- Limit concurrent ranges, sessions, and bandwidth.
- Avoid overlapping with heavy backups, bootstraps, and major compactions.
- Watch pending compactions and replica health.
- Reserve maintenance windows and recovery headroom.
- Align repair schedules with deletion/tombstone retention policies.
- Checkpoint/log repair runs and alert on un-repaired ranges.

### 22.2. Never Pick the "Oldest" or "Newest" Replica by Intuition

Consistency rules, tombstones, and conflict resolution follow engine semantics. A stale-looking replica might carry crucial delete markers, whereas a "more complete" replica might actually hold stale deleted records.

---

## 23. Repair and Tombstone Safety

In several LSM-based NoSQL engines, deletes and TTLs write tombstones before physical removal. Markers inform replicas that a record was deleted.

Dangerous example:

```text
Replica A: key K deleted (tombstone)
Replica B: offline, still holds old K
A purges tombstone too early
B returns with old data
```

Without deletion evidence remaining in the conflict protocol, **deleted data can resurrect**.

### 23.1. Cassandra Specifics

Cassandra ties tombstone retention and repair to `gc_grace_seconds`, with nuances depending on version, config, and repair mechanics. Never lower grace periods carelessly just to cut disk/tombstone scan overhead; first verify all replicas receive deletes, maximum outage bounds, and repair schedules.

### 23.2. Do Not Apply `gc_grace_seconds` to Every Engine

MongoDB, Redis, and DynamoDB use completely different cleanup and replication semantics. Never treat a Cassandra concept as universal across NoSQL.

### 23.3. Legal or Security Deletions

When privacy rules demand immediate deletion, never wait on eventual physical GC while leaving reads serving stale data. Enforce access suppression, tombstone semantics, hard expiry, and purge procedures across copies, indexes, and backups per policy.

---

## 24. Replica Lag: Measure Multiple Stages

A node progresses through distinct positions:

```text
Source commit position
       |
       v
Captured log position
       |
       v
Transferred position
       |
       v
Applied position
       |
       v
Eligible read / visible position
```

Track separately:

- Time lag (seconds).
- Bytes/operations/offset lag.
- Apply backlog.
- Read visibility delay.
- Remaining source log retention.
- Whether current apply speed is catching up.

### 24.1. ETA Is Not Simply `bytesLeft / bandwidth`

During catch-up, the source keeps writing. If apply runs at 1,000 changes/s while the source emits 1,200 changes/s, **backlog grows** even with workers running at 100%.

### 24.2. Ensure Catch-Up Rate > Incoming Change Rate

To shrink backlogs during recovery, effective apply throughput must exceed incoming mutation rate—or write load must be throttled per business contract.

### 24.3. Log Retention Is a Hard Deadline

When backlog approaches source log retention limits, escalate catch-up priority or trigger a fresh snapshot. Never wait overnight if retention will expire first.

---

# Part III — Rebalancing and Data Movement

## 25. When Is Rebalancing Needed?

Indicators:

- Node A sits at 88% disk while peers sit at 45%.
- A subset of shards takes most read/write QPS.
- A newly added node still holds minimal data.
- One AZ concentrates too many primaries or hot shards.
- One tenant grew rapidly, skewing placement.
- Resharding for a new access pattern.
- Preparing for node maintenance or decommission.
- Ownership and capacity became imbalanced post-failover.

### 25.1. Balanced Disk Space Does Not Guarantee Balanced Traffic

A 5 GiB shard serving a hot key at 60,000 GET/s can be far hotter than a rarely touched 300 GiB shard.

### 25.2. Rebalancing Does Not Fix a Single Hot Key

If all requests for logical key `K` route to one owner, moving `K` to another node only **relocates the hotspot**, without splitting load. You may need read caching, repartitioning, or write-model changes.

---

## 26. A Data Migration Has Multiple Safe Phases

```mermaid
flowchart TD
    A[Plan target placement] --> B[Validate capacity and safety]
    B --> C[Copy snapshot/base range]
    C --> D[Apply deltas while writes continue]
    D --> E[Validate data and checkpoints]
    E --> F[Cut over routing / ownership]
    F --> G[Observe new owner]
    G --> H[Retire old copies when safe]
    H --> I[Cleanup and verify]
```

**Exact phases depend on the engine**; use this mental model to spot risks.

### 26.1. Copy Is Not Cutover

While data copies to the destination, live writes still hit the source. Never flip routing before the destination catches up and passes protocol readiness.

### 26.2. Cutover Is Not Safe Deletion

After ownership shifts, clients may hold cached routing metadata, retries, or in-flight requests. Delete old copies only when permitted by the engine's migration/ownership protocol.

### 26.3. Data Validation Is Not Just Counting Records

Check revisions, semantic checksums/hashes, tombstones, TTLs, index correctness, and visibility. Two shards with identical record counts can hold divergent data.

---

## 27. Splitting Rebalances into Controlled Units

A migration plan might move:

```text
Range A: Node-1 -> Node-4, estimated 12 GiB
Range B: Node-2 -> Node-5, estimated 8 GiB
Range C: Node-1 -> Node-6, estimated 16 GiB
```

Values are illustrative.

### 27.1. Why Not Move Everything at Once?

If both Range A and Range C stream from Node-1, Node-1 bears 28 GiB of streaming reads on top of foreground traffic. Schedule per source and per destination node to avoid overload.

### 27.2. Budget by Bytes Instead of Partition Count Alone

One 30 GiB partition is not equivalent to thirty 1 KiB partitions. Estimate work by byte volume and heat.

### 27.3. Preserve Failure Domains

Never consolidate all replicas of a shard into one AZ just to save cross-AZ transfer costs. Placement constraints (rack/AZ/region) must stay intact.

---

## 28. Data Balance Differs from Request Traffic Balance

You may need two distinct plans:

**Data balance:**

```text
Node A: 800 GiB
Node B: 300 GiB
Node C: 350 GiB
```

**Traffic balance:**

```text
Node A: 8,000 GET/s
Node B: 38,000 GET/s
Node C: 7,500 GET/s
```

A disk-byte rebalancer might offload Node A while leaving Node B's GET hotspot untouched.

### 28.1. Never Move Too Many Hot Shards Simultaneously

Migrating hot shards spikes network load and replication lag right onto busy target nodes. Plan moves by both **size and heat**.

### 28.2. Balance by p99 and Headroom

An under-utilized new node should not absorb all traffic from another node overnight. Verify sustainable capacity and topology.

---

## 29. Rebalancing During an Incident

When a node fails, the cluster may automatically redistribute or rebuild replicas. Capacity is already reduced, so optional migrations compete directly with recovery.

### 29.1. Priority Rules

- Protect quorum and availability first.
- Throttle optional background tasks.
- Verify source and target disk/bandwidth headroom.
- Monitor replication/catch-up and error budgets.
- Avoid cluster-wide major compactions or reindexes unless critical.
- Resume optional rebalancing only after recovery stabilizes.

### 29.2. Never Pause All Movement Indefinitely

If placement violates fault-domain redundancy, delaying recovery too long is also dangerous. Sequence and rate-limit recovery to satisfy safety goals.

---

# Part IV — Background Data Cleanup and Storage Maintenance

## 30. TTL Expiration, Logical Deletes, and Physical Reclamation

Three timestamps usually differ:

```text
T0: Application marks record deleted / TTL expires
T1: Read path stops returning record
T2: Storage physically reclaims bytes
```

### 30.1. Delay Between T1 and T2 Is Normal in Many Engines

- TTL cleanup may run asynchronously in the background.
- LSM tombstones await safe compaction.
- Search index deletes await segment merges.
- Redis combines lazy expiration with periodic active sweeps.
- Object storage and backups follow separate retention lifecycles.

### 30.2. Never Use Immediate Disk Shrinkage as the Only Gate

A successful delete API call hides the record from queries before disk usage drops. If you promise users "erased from all copies," define explicit policies across sources, caches, indexes, and backup retention.

---

## 31. Compaction in LSM-Based NoSQL

Many NoSQL engines use LSM trees for fast writes:

```text
Write -> WAL/commit log -> Memtable
                    |
                    v
                 SSTables
             /      |      \
           S1       S2      S3
             \      |      /
             Background compaction
                    |
                    v
              Fewer/rewritten SSTables
```

Compaction can:

- Merge record versions.
- Reduce the number of SSTables touched per read.
- Safely purge tombstones once eligible.
- Improve data locality and compression.
- Reclaim space held by obsolete versions when safe.

### 31.1. Compaction Helps Yet Competes for I/O

It reads and rewrites data, consuming disk bandwidth and CPU. Prolonged compaction backlogs raise read amplification and trigger write stalls. Running compaction unthrottled during peak hours also degrades API latency.

### 31.2. Compaction Is Not Repair

Compaction reorganizes local storage per engine rules. Repair aligns data across replicas per protocol. Running compaction never substitutes for anti-entropy repair.

---

## 32. Compaction Strategies and Trade-Offs

Some LSM engines let you choose strategies (names and semantics vary by product):

- Size-tiered: groups files of similar size.
- Leveled: organizes data into levels/ranges, trading off read vs write amplification.
- Time-window: groups data by time buckets, often fitting TTL/time-series workloads when modeled well.
- Universal or other vendor-specific strategies.

### 32.1. No Single Strategy Fits Every Workload

- Read-heavy workloads favor fewer SSTables per read.
- Write-heavy workloads favor higher ingest throughput and lower compaction cost.
- TTL-heavy/time-series workloads need designs aligned with expiry and retention.
- Large partitions and hot keys create distinct pressures.

### 32.2. Switching Strategies Can Trigger a Compaction Storm

Changing strategies may rewrite large portions of stored data, consuming disk space and I/O bandwidth. Never switch compaction policies in production without benchmarks and headroom.

### 32.3. Major / Forced Compactions

Full-dataset compaction can temporarily spike disk usage, I/O, and duration. Run only per engine docs and runbooks—never treat it as a "make queries faster now" button.

---

## 33. Tombstones and Expired Data

Delete markers help replicas agree a record was removed. Cleanup must check:

- Have all replicas learned of the delete?
- Has the grace/retention window elapsed?
- Has any node been offline too long?
- Can snapshots, log replays, or backups bring old records back?
- Do bulk TTL expirations create delete bursts?
- Is a compaction backlog blocking physical reclamation?

### 33.1. Never Lower Retention Arbitrarily

Cutting TTL or grace windows aggressively can break protocol guarantees or spawn "zombie" data in tombstone-replicated architectures. Know your exact engine and version.

### 33.2. TTL Storms

If 100 million rows expire simultaneously at 00:00, cleanup and compaction can spike I/O and p99. Consider time-bucketing, jittered expiry, retention policies, and workload-aware scheduling.

### 33.3. Logical Expiry Differs from Physical Space Reclamation

Queries hiding expired rows do not mean disk space was freed. Dashboards should track **logically expired data, cleanup lag, and physical storage trends** where telemetry exists.

---

## 34. Purging Orphan Records and Derived Read Models

A read model or search index can retain records deleted at the source or lag behind new writes.

Example:

```text
Canonical Products DB: product X deleted at rev51
Search Index: product X still exists at rev50
Redis Cache: product X still exists
```

A reconciliation job can:

1. Read source state within the target scope.
2. Compare source revisions/keys against the target.
3. Identify missing, stale, or orphan records.
4. Emit idempotent repair or invalidation events.
5. Checkpoint progress and verify visible results.
6. Report mismatch rates and ages.

### 34.1. Never Delete Orphans Using Unauthoritative Heuristics

If a target key "wasn't seen at the source" because of a partial snapshot or transient source error, deleting it immediately destroys valid data. Enforce snapshot consistency and negative-lookup policies.

### 34.2. Replaying Old Events Can Resurrect Orphans

After a delete, a delayed old update event can recreate the target entry if tombstones or version ledgers were lost. Design cleanup alongside retention and replay windows.

---

## 35. Index Builds, Reindexes, and Backfills Are Background Data Jobs

Adding an index or read table typically requires:

```text
Create new target
    |
    v
Snapshot scan source
    |
    v
Bulk write target
    |
    v
Catch up source changes
    |
    v
Verify coverage & freshness
    |
    v
Switch read routing/alias
```

### 35.1. Snapshot + Stream Handoff

If you start CDC **after** the scan finishes, writes during the scan are lost. Use native snapshot+log protocols or start streaming before the scan with checkpoints and version guards.

### 35.2. Throttle Both Source and Sink

The source can overload on scans while the sink throttles on bulk indexing. Rate-limiting only one end is insufficient.

### 35.3. Never Cut Over Just Because Progress Hits 100%

`ScannedRecords=100%` does not prove post-scan mutations have applied. Verify **catch-up watermarks, target visibility, checksums/coverage, and error state**.

---

## 36. Cleanup and Index Lifecycle

Search engines commonly use:

- Rollover to fresh indices.
- Time-based retention policies.
- Background segment merges.
- Delete-by-query (often resource-intensive).
- Reindex and alias cutover.
- Snapshots and deleting old generations after rollback windows.

### 36.1. Delete-by-Query Does Not Free Bytes Immediately

Documents are marked deleted and reclaimed only when segments merge per engine policy. Forcing merges to speed cleanup consumes heavy disk I/O.

### 36.2. Never Delete the Old Index Before Rollback Safety Ends

In blue/green migrations, the old index serves as rollback safety—yet keeping old indices forever fills disks. Assign explicit retention and owners to old generations.

### 36.3. Privacy Deletions Prioritize Access Suppression

When access must be blocked immediately, never wait for background segment merges; ensure read paths and ACLs suppress deleted items right away.

---

# Part V — Engine-Specific Operational Nuances

## 37. MongoDB: Replication Catch-Up and Initial Sync

MongoDB replica sets have primary and secondary members governed by topology and election semantics. Secondaries tail and apply durably committed operations per the product's replication mechanics.

Operational points:

- Initial sync and recovery consume heavy network and disk I/O.
- Secondaries can lag behind the primary.
- Oplog/history windows bound catch-up viability.
- Data and indexes must stay consistent per initial-sync protocol.
- Elections/failovers shift where writes land.
- Certain admin actions directly impact replica-set health.

### 37.1. Illustrative Diagnostic Commands

In `mongosh` with appropriate privileges:

```javascript
rs.status();
db.serverStatus();
```

In sharded clusters, also inspect routers, config metadata, and each shard replica set. Never manually run `rs.reconfig()` or force a resync in production just because a secondary shows lag.

### 37.2. Never Use Replication Lag as the Sole Metric

A replica can apply slowly due to disk I/O, index builds, network bottlenecks, or write surges. Measure throughput across stages alongside oplog retention.

---

## 38. MongoDB: Chunk/Range Migrations and the Balancer

In sharded clusters, data distribution relies on shard-key ranges/chunks and the balancer depending on version.

Example inspection command in an authorized environment:

```javascript
sh.status();
```

Combine cluster metrics, migration logs, per-shard disk/QPS, and active operations supported by your version.

### 38.1. Rebalancing Has Copy and Cutover Phases

Range migrations copy baseline data, catch up trailing writes, and transfer ownership—generating network/disk load and engine-managed consistency bounds.

### 38.2. Never Manually Delete Data on the Old Shard

Post-migration cleanup of old range copies must be handled by the engine protocol. Never run `deleteMany()` scripts to "clean up" chunks by guesswork.

### 38.3. Four Questions

- Is the balancer running as configured?
- Are there migration backlogs or failures?
- Are zone placement constraints active?
- Are we balancing storage bytes or trying to cure a traffic hotspot?

The balancer cannot always cure a hot shard.

---

## 39. MongoDB: TTL Monitor and Collection Cleanup

MongoDB supports TTL indexes in applicable scenarios. Expired documents are purged by a background monitor thread rather than guaranteed to vanish at the exact expiration second.

Illustrative schema for documents with a Date field `expiresAt` in a dedicated collection:

```javascript
db.tempSessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
```

### 39.1. TTL Is Eventual Cleanup

An expired document can remain readable briefly before the background TTL sweep deletes it. Applications must check `expiresAt` explicitly if business logic requires instant invalidation.

### 39.2. TTL Deletes Are Write Load Too

Deleting millions of expired documents creates write I/O, replication traffic, and index maintenance. Account for expiration bursts, storage pressure, and foreground load.

### 39.3. Do Not Expect Data Files to Shrink Immediately

WiredTiger space reclamation and file block reuse behave differently from logical row deletion. Check storage metrics and compaction/reuse behavior before expecting disk files to shrink right away.

---

## 40. Cassandra: Repair and Anti-Entropy

In Cassandra, scheduled repair is central to consistency and tombstone safety, depending on topology, version, and configuration.

Common diagnostic commands:

```bash
nodetool status
nodetool netstats
nodetool compactionstats
nodetool tablestats app.events_by_customer
```

Use only with authorization and matching Cassandra versions; flags and outputs vary across distributions.

### 40.1. Repair Is Not a Backup

Repair synchronizes replicas, yet provides no historical snapshot to undo accidental mass deletes or corruption replicated across every node.

### 40.2. Repair Scheduling and Scope

Schedule by keyspace, table, and token ranges using incremental or full repair strategies fitting your version. Never run `nodetool repair` simultaneously across every node without concurrency limits, budgets, and coordinated scheduling.

### 40.3. Critical Consideration: Tombstone Grace

A replica offline past the delete safety window can reintroduce stale data. Establish solid repair schedules and safeguards before lowering grace periods.

---

## 41. Cassandra: Bootstrap, Decommission, and Streaming

When adding a node, Cassandra streams token ranges; when removing one, remaining nodes must preserve data replication and ownership per topology.

### 41.1. Key Factors

- Streaming concurrently with live traffic.
- Replication factor and token ownership.
- Network bandwidth across racks and DCs.
- Read/write load on both source and destination.
- Disk headroom and pending compactions.
- Node state and consistency during ownership transitions.
- Version-specific retry/resume support.

### 41.2. Never "Delete Data Then Remove Node" Arbitrarily

`decommission`, `removenode`, and node replacement carry distinct semantics. Use the official runbook and command matching live vs dead status, RF, and topology.

### 41.3. DC Balance

Equal data volume within a DC does not prove placement survives rack or AZ loss. Verify replication placement constraints explicitly.

---

## 42. Cassandra: Compaction and Cleanup

`nodetool compactionstats` shows pending and active compactions per version. Storage maintenance includes post-topology-change cleanup alongside regular compaction strategies.

### 42.1. `cleanup` Does Not Mean Purging Expired TTL Rows

Maintenance commands use `cleanup` to discard data a node no longer owns after a topology change. TTL and tombstone reclamation follow separate compaction and grace rules.

### 42.2. Avoid Manual Major Compactions During Peak Hours

They can spike read/write I/O and double temporary disk needs. Run them only for clear diagnostic reasons under controlled load.

### 42.3. Measure Read Amplification

Track SSTables per read, tombstones scanned, partition sizes, and disk queues to assess compaction health—never rely on a single "pending compactions" counter.

---

## 43. Redis: Replication and Full Resynchronization

Redis replication and Redis Cluster have their own partial vs full resync mechanics governed by replication backlogs and node states.

Observable metric groups:

```redis
INFO replication
INFO persistence
INFO stats
```

### 43.1. Full Syncs Create Resource Pressure

Generating RDB snapshots/base transfers, network streaming, copy-on-write memory overhead, and applying backlogs can spike CPU, RAM, disk, and network depending on persistence and replication settings/versions.

### 43.2. Redis Replicas Do Not Automatically Provide Linearizable Reads

Replica reads can observe stale state. Define explicit freshness policies for replica reads—especially for payment or booking state.

### 43.3. Never Treat a Redis Cache as an Immutable Authority

Redis can serve as a primary store in purpose-built designs, yet when deployed as a cache, inventory or payment checks must rely on the authoritative database with proper transactions or conditional writes.

---

## 44. Redis Cluster: Resharding and Slot Migration

Redis Cluster maps hash slots to primaries. During rebalancing, slots and keys migrate between nodes per cluster protocol.

Common inspection commands:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SLOTS
```

### 44.1. Moving a Slot Moves the Hotspot

If one hot key generates 60% of GET/s in slot `S`, moving slot `S` to another node **relocates** the hotspot rather than splitting it.

### 44.2. Resharding Affects Routing

Cluster-aware clients must handle redirections and slot-map updates per protocol. Test retry budgets, `MOVED`/`ASK` handling, and latency during migrations.

### 44.3. Redis Cluster Bus and Replication Traffic

Slot migration and replication require peer nodes to reach one another on cluster bus ports. Overly strict firewall rules can break migrations and cluster health.

### 44.4. Never Migrate Slots with Unprotocolled Scripts

Use supported tooling with health checks and rollback plans—never manually copy and delete keys while live writes are hitting them.

---

## 45. Redis: Active Expiration, Eviction, and Asynchronous Freeing

Three distinct concepts:

- **Expiration:** key carries a TTL and expires.
- **Eviction:** Redis evicts keys under memory pressure per `maxmemory-policy`.
- **Freeing memory:** returning memory to the allocator, which can incur significant work.

### 45.1. Deleting Large Keys

A `DEL` on a massive collection key can block latency depending on engine behavior; `UNLINK` offloads memory freeing to a background thread in supported setups. Still, `UNLINK` does not eliminate the cost—monitor background freeing backlogs.

### 45.2. Avoid Synchronized Mass TTL Expirations

Millions of keys expiring together cause memory churn, cache-miss stampedes, and origin overload. Use TTL jitter or refresh-ahead while respecting freshness bounds.

### 45.3. AOF Rewrites and Persistence Tasks

Redis persistence and rewrites consume CPU, memory, and disk. Never schedule heavy jobs on the same node while ignoring background RDB/AOF activity.

---

## 46. OpenSearch / Elasticsearch: Shard Recovery and Reallocation

Search clusters run:

- Primary/replica shard recovery.
- Shard relocation/reallocation.
- Segment merges.
- Translog replay.
- Index rollover/deletion.
- Snapshot/restore.
- Reindex or force merge.
- Cache cleanup and index lifecycle tasks.

Illustrative inspection APIs:

```http
GET /_cluster/health
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_nodes/stats
GET /_tasks?detailed=true
```

Match API names and permissions to your exact product and version.

### 46.1. Disk Watermarks Are Safety Limits

Clusters restrict shard allocation or block writes once disks cross configured watermarks. Watch disk thresholds alongside CPU and shard counts.

### 46.2. Reindex vs Shard Recovery

Reindexing builds a new document set/index; shard recovery restores a copy of an existing shard. They differ in goal, cost, and correctness requirements.

### 46.3. Segment Merges

Merges consume disk I/O and temporary storage; force merge is not a cure-all for p99 spikes. Monitor merge time, segment counts, indexing rate, and threadpool rejections.

---

## 47. DynamoDB and Managed NoSQL: The Platform Manages Most Background Work

Managed services typically handle:

- Physical partition placement and capacity.
- Internal replication.
- Storage compaction.
- Adaptive capacity.
- TTL cleanup.
- Online index creation / backfills.
- Backup/PITR and restore workflows.

### 47.1. Applications Normally Lack `compact` or `rebalance` Commands

Never impose Cassandra or MongoDB operations onto DynamoDB. Focus on **API controls, quotas, consumed capacity, throttling, GSI status, TTL lag, and table/index states**.

### 47.2. TTL Is Eventual

DynamoDB TTL deletes expired items asynchronously; applications must still check expiry timestamps when strict real-time invalidation is needed. Never claim a service breached an SLA because eventual TTL cleanup lagged.

### 47.3. GSI Backfills Affect Capacity and Cost

When adding a GSI or building a read model, monitor index status, backfill progress, throttling, and write capacity constraints per current service behavior.

### 47.4. Global Tables and Conflicts

Cross-region replication has explicit consistency and conflict rules. Never assume background replication gives multi-region serializable writes unless explicitly provided by the product mode.

---

## 48. Application Background Tasks: CDC and Materialized Views

Not every background job lives inside the database engine. Applications often build:

```text
Orders source DB
      |
      v
CDC/outbox event stream
      |
      +---> Customer read table
      +---> Search index
      +---> Redis cache
      +---> Daily reporting aggregates
```

### 48.1. Version Guards

Event v15 can arrive after v16; sinks must reject stale writes. A client-side read-before-write check fails under concurrent workers—guards must be atomic or enforced via serialization protocols.

### 48.2. Delete Events and Tombstones

If the read model already deleted v16, replaying an older upsert v15 must not resurrect it. Retain high-water marks or tombstones for the full replay retention window.

### 48.3. Consumer Lag

If processing lags behind incoming events for hours, backlogs build up. Adding more workers blindly can create a hot write key at the sink; measure per-key/per-shard pressure.

---

# Part VI — Designing a Job Coordinator in Java

## 49. Durable, Observable Job Metadata

An illustrative `background_jobs` record:

```json
{
  "jobId": "reindex-catalog-2026-v2",
  "kind": "REINDEX",
  "scope": {
    "source": "products",
    "target": "products_v2",
    "segmentId": "range-10"
  },
  "status": "RUNNING",
  "priority": 3,
  "owner": "worker-7",
  "fencingToken": 193,
  "leaseUntil": "2026-11-14T09:00:00Z",
  "checkpoint": "sku-000012345",
  "processedRecords": 12345,
  "estimatedBytesRemaining": 1800000000,
  "lastErrorClass": null,
  "updatedAt": "2026-11-14T08:59:45Z"
}
```

### 49.1. Key Fields

- `jobId` and `segmentId`: stable identifiers.
- `scope`: target, tenant, and range bounds.
- `status`: lifecycle state.
- `owner` / `leaseUntil` / `fencingToken`: ownership tracking.
- `checkpoint`: restart progress.
- `priority`: scheduler policy.
- `processedRecords` / `estimatedBytesRemaining`: observability.
- `lastErrorClass`: failure classification / repair guidance.

### 49.2. Never Rely on Checkpoints as the Sole Source of Truth

A recovering job must still verify target coverage and revisions rather than trusting a saved cursor blindly.

---

## 50. Java 17: Checkpointed, Batch-Bounded Reindex Worker

The following Java 17 snippet illustrates the **skeleton of a background worker**. Source, target, and repository interfaces must be backed by real NoSQL drivers. This is **not a complete production service**.

```java
import java.util.List;
import java.util.Objects;

public final class ResumableReindexWorker {
    public record Product(
        String id,
        long sourceRevision,
        String searchableText
    ) {}

    public record Page(
        List<Product> items,
        String nextCursor,
        boolean hasMore
    ) {}

    public record Job(
        String id,
        long fencingToken,
        String lastCursor
    ) {}

    public interface Source {
        Page readPageAfter(String cursor, int maxItems);
    }

    public interface Target {
        // Must be durable and idempotent for the source revision.
        void upsertIfNewer(Product product);
    }

    public interface JobStore {
        // Lease ownership checked with an authoritative CAS.
        boolean ownsLease(String jobId, long fencingToken);

        // Persist cursor only if lease fencing still valid.
        boolean checkpoint(
            String jobId,
            long fencingToken,
            String cursor
        );

        boolean complete(String jobId, long fencingToken);
    }

    public interface Budget {
        // Throws or blocks until resource budget is granted.
        void acquire(int items) throws InterruptedException;
    }

    private final Source source;
    private final Target target;
    private final JobStore jobs;
    private final Budget budget;
    private final int batchSize;

    public ResumableReindexWorker(
            Source source,
            Target target,
            JobStore jobs,
            Budget budget,
            int batchSize
    ) {
        this.source = Objects.requireNonNull(source);
        this.target = Objects.requireNonNull(target);
        this.jobs = Objects.requireNonNull(jobs);
        this.budget = Objects.requireNonNull(budget);
        if (batchSize < 1 || batchSize > 1000) {
            throw new IllegalArgumentException("invalid batchSize");
        }
        this.batchSize = batchSize;
    }

    public void run(Job job) throws InterruptedException {
        String cursor = job.lastCursor();

        while (true) {
            if (!jobs.ownsLease(job.id(), job.fencingToken())) {
                throw new IllegalStateException("Lease lost");
            }

            // Bounded amount of work, pause-friendly.
            budget.acquire(batchSize);

            Page page = source.readPageAfter(cursor, batchSize);

            for (Product item : page.items()) {
                // Atomic sink-side version guard is required.
                target.upsertIfNewer(item);
            }

            // Only checkpoint after successful durable sink apply.
            if (!jobs.checkpoint(
                    job.id(),
                    job.fencingToken(),
                    page.nextCursor())) {
                throw new IllegalStateException("Stale worker");
            }

            cursor = page.nextCursor();

            if (!page.hasMore()) {
                if (!jobs.complete(job.id(), job.fencingToken())) {
                    throw new IllegalStateException("Job ownership lost");
                }
                return;
            }
        }
    }
}
```

### 50.1. What Does This Worker Protect?

- Bounded batch sizes.
- Resource budgets that can block or pause execution.
- Lease ownership checked before each batch.
- Target upserts designed to be idempotent per source revision.
- Cursors checkpointed only after durable target writes.
- Lost leases halt active work immediately.

### 50.2. What Is Still Missing?

- Lease renewal, claim queues, deadlines, and cancellation.
- Retries/backoff, poison-page handling, and metrics.
- Snapshot+CDC handoff to avoid missing updates on a live mutating source.
- Durable ordered cursor guarantees from the Source.
- Crash-safe external side effects beyond the target.
- Server-side fencing token checks at the target for non-idempotent ops.
- Per-node byte-level rate limits and adaptive throttling.
- Source watermarks, target verification, and cutover readiness.
- Handling empty pages that still advance a cursor.
- Tenant authorization and schema compatibility.

### 50.3. Requirement to Avoid Skipping Records

`readPageAfter(cursor)` must provide **stable, non-skipping pagination** per source protocol; a naive cursor over a mutating collection fails this without snapshot/stream catch-up.

### 50.4. Never Claim Exactly-Once Execution

A worker crashing between target write and checkpoint will replay that batch. The true guarantee is *at-least-once attempts with an idempotent sink*, not that each physical operation runs only once.

---

## 51. Java: Rate Budgets Should Not Rely Solely on Row Counts

In the example, `budget.acquire(batchSize)` throttles only record count. When record sizes vary widely, disk and network usage can still spike unpredictably.

A stronger interface:

```java
public interface ResourceBudget {
    void acquireReadBytes(long expectedBytes)
        throws InterruptedException;

    void acquireWriteBytes(long expectedBytes)
        throws InterruptedException;

    void reportActual(
        long readBytes,
        long writtenBytes,
        long elapsedNanos
    );
}
```

### 51.1. Estimating and Reconciling Tokens

If `expectedBytes` underestimates actual sizes, the job temporarily overshoots its budget. The rate limiter can debit actual usage from subsequent windows or use conservative estimates.

### 51.2. Separate Budgets for Source and Sink

A reindex job may have a MongoDB read budget and an OpenSearch write budget; a single global limiter hides bottlenecks at either end.

### 51.3. Never Let Limiters Create Unbounded Memory Queues

When budget is exhausted, bound pending work, apply upstream backpressure, and enforce cancellation/deadlines—never queue millions of `CompletableFuture` instances waiting for tokens.

---

## 52. Adaptive Scheduling from System Signals

A conceptual controller loop:

```text
Input:
  p99 latency
  error rate
  disk queue depth
  network utilization
  replica/CDC lag
  free disk headroom

Every control interval:
  if critical correctness/recovery condition:
    reserve capacity for mandatory recovery
  if foreground SLO violated or IO pressure high:
    decrease optional background rate
  else if stable for multiple windows:
    increase optional background rate gradually
  enforce per-node/shard/AZ/tenant caps
```

### 52.1. Avoid Destructive Feedback Loops

If a controller speeds up a job because backlog grew, slowing down foreground traffic, triggering retries, and growing backlog even faster, the system enters instability. Add hysteresis, step caps, and alerts when catch-up becomes impossible.

### 52.2. Due Dates vs Sustainable Rates

A job due in 2 hours that requires 10 hours under the safe rate budget must be **escalated**: add capacity, change the window, or revise the plan. Never blow up production SLOs to compensate for missing capacity plans.

---

# Part VII — Measurement and Verification

## 53. Minimum Dashboard for Background Tasks

| Metric | Explanation |
| --- | --- |
| `jobs_queued/running/paused/failed` | Backlog state |
| `job_oldest_age_seconds` | Are jobs starving? |
| `job_duration_seconds` p50/p95/p99 | Completion times |
| `job_checkpoint_age_seconds` | Real progress or stalled? |
| `rows_processed` & `bytes_processed` | Throughput |
| `estimated_bytes_remaining` | Remaining work (estimate) |
| `read/write MiB/s per node` | I/O pressure |
| `network egress/inter-node bytes` | Streaming cost |
| `CPU, disk queue, free disk` | Headroom |
| `foreground p95/p99/errors` | User impact |
| `replica lag/CDC lag/oplog window` | Risk of falling out of catch-up window |
| `compaction pending/bytes` | Storage backlog |
| `repair coverage/age` | Ranges overdue for reconciliation |
| `shard placement skew` | Capacity/load imbalance |
| `TTL/deletion lag` | Unreclaimed expired data |
| `verification mismatches` | Data correctness |
| `retry attempts/throttles` | Retry storms or overload |
| `lease steals/fencing rejects` | Worker ownership contention |
| `index coverage/visibility watermark` | Is the reindex ready for cutover? |

### 53.1. Do Not Equate Job Progress with Correctness

`bytesCopied=100%` can still leave trailing deltas pending. `consumerLag=0` does not prove a search index has refreshed and made documents visible.

### 53.2. Scope Metrics Safely

Use bounded-cardinality labels such as `jobClass`, `cluster`, `region`, `nodeTier`, and `scopeBucket`; never attach millions of raw document or partition IDs.

---

## 54. Completion Criteria by Job Type

### 54.1. Replica Catch-Up

- State consistent and eligible per engine policy.
- Applied position and lag meet targets.
- Replication remains healthy across failure scenarios.
- Zero unresolved recovery errors.

### 54.2. Rebalance

- Ownership and routing metadata consistent.
- Placement and failure-domain constraints satisfied.
- Target health, lag, and byte balance within bounds.
- Old copies retired only when permitted by the engine.
- API latency and errors back within SLO.

### 54.3. Compaction / Cleanup

- Job succeeded per engine status.
- Backlog, free space, and read amplification improved.
- Retention and tombstone safety preserved.
- No write stalls or depleted disk headroom.

### 54.4. Reindex / Backfill

- Source coverage verified.
- Snapshot+stream catch-up reached target watermark.
- Schema transforms accurate and target searchable.
- Tenant, ACL, and delete semantics match.
- Cutover and rollback tested.

### 54.5. Backup / Restore

- Snapshot integrity and retention verified.
- Restore drill confirmed application can read restored data.
- RPO/RTO within policy.
- Backup credentials, destinations, and encryption verified.

---

## 55. Estimating Completion Time: Account for Arrival Rate and Overhead

Suppose 720 GiB remains to stream at a sustainable SLO-safe rate of 60 MiB/s.

Using \(1\ \mathrm{GiB}=1024\ \mathrm{MiB}\):

\[
T_{\mathrm{base}}
=
\frac{720 \times 1024}{60}
=12288\ \mathrm{s}
\approx 3.41\ \mathrm{hours}.
\]

This is the **minimum base-transfer time under a simple model**, excluding:

- Deltas generated during the copy.
- Disk writes and verification.
- Retries, compaction, and throttling.
- Source/sink background contention.
- Startup, cutover, and cleanup overhead.
- Protocol bandwidth overhead and topology routing.

### 55.1. Backlog Catch-Up

Suppose changes arrive at 30 MiB/s while the worker applies at an effective 60 MiB/s:

\[
\mathrm{netCatchupRate} = 60 - 30 = 30\ \mathrm{MiB/s}.
\]

A 90 GiB backlog takes at least roughly:

\[
90 \times 1024 / 30 = 3072\ \mathrm{s}
\approx 51.2\ \mathrm{minutes}.
\]

This holds only if arrival and apply rates stay constant and measure the same byte units.

### 55.2. When Rates Are Equal

If apply rate equals arrival rate, backlog **never shrinks**. Running longer accomplishes nothing unless you add capacity or reduce input rate.

---

## 56. Runbook: A Background Job Is Slowing Down the API

### Phase A — Verify

1. Pinpoint when p99/errors rose and which job started then.
2. Correlate timelines with compaction, streaming, backups, and deployments.
3. Measure per-node CPU, disk IOPS, queues, network, and free disk.
4. Identify job class, source/destination shards, concurrency, and rate.
5. Check for retry storms or throttling.
6. Check replica/CDC lag and log retention margins.

### Phase B — Mitigate Impact

7. Lower rate/concurrency of optional jobs.
8. Pause checkpointed jobs safely where possible.
9. Reserve budget for critical recovery and replication.
10. Never blindly kill a migration mid-cutover.
11. Never launch extra compactions or full scans to "fix speed."
12. Protect foreground traffic with connection/thread pools and retry budgets.

### Phase C — Recover

13. Inspect checkpoints and ownership state.
14. Resume at a lower rate.
15. Ramp gradually only while p99 remains steady.
16. Verify data and ownership before advancing stages.
17. Monitor until backlog genuinely drains.
18. Evaluate whether source or sink capacity must scale up.

### Phase D — Prevent

19. Add admission guards and multi-resource budgets.
20. Alert on max node utilization and job age.
21. Schedule heavy classes to avoid overlapping on the same nodes.
22. Test failure, rollback, and cutover paths.
23. Update runbooks and job ownership.

---

## 57. Runbook: Job Stalled or Making Zero Progress

Symptoms:

```text
job=repair-range-07
status=RUNNING
checkpoint age=4h
bytesProcessed/s=0
owner worker=7
```

Steps:

1. Verify whether the worker is alive and its lease is still valid.
2. Verify source/sink reachability, auth, and network paths.
3. Check for full disk, network timeouts, thread deadlocks, or pool saturation.
4. Inspect engine-native task lists to see if work is still active.
5. Check for conflicting jobs on the same range/shard.
6. Verify whether the checkpoint cursor is still valid.
7. Check changelog/oplog retention margins.
8. If the lease expired, let the scheduler reclaim it via fencing.
9. If a source snapshot gap occurred, restart cleanly from a safe point.
10. Replay idempotently and verify—never skip segments.
11. Report accurate completion or failed status.

### 57.1. Never Mark Done Just to Clear the Queue

An unrepaired range or unbuilt index segment must either be resolved or tracked as remaining work with an owner and deadline.

---

## 58. Sample Maintenance Schedule for a Large Cluster

An **illustrative schedule**—adapt to your engine, topology, and SLOs:

| Cadence / trigger | Task | Start precondition | Exit criteria |
| --- | --- | --- | --- |
| Continuous | Replication/CDC catch-up | Always active per protocol | Lag within SLO |
| Continuous | Internal compaction/expiration | Engine-managed | Backlog within budget |
| Scheduled | Anti-entropy/repair if required by engine | Capacity + retention policy | All ranges covered |
| On node add/remove | Streaming/rebalance | Healthy placement/capacity | Ownership & redundancy accurate |
| On schema change | Index backfill/reindex | Snapshot/CDC protocol ready | Coverage + watermark met |
| Per RPO | Backup/snapshot | Headroom + destination/KMS ready | Backup verified / restore tested |
| Periodic | Reconciliation and orphan cleanup | Trustworthy source snapshot | Mismatches repaired/recorded |
| On alert | Remediation under disk/lag pressure | Incident policy | Risk reduced within SLO |
| Per DR plan | Restore drill | Isolated environment | RPO/RTO measured |

### 58.1. Schedules Do Not Override Admission Checks

A cron job firing on schedule while the cluster lacks quorum or has full disks must not run blindly. Schedulers must check live cluster state first.

---

# Part VIII — Common Misconceptions and Exercises

## 59. Common Misconceptions

### 59.1. "Background jobs don't affect live requests"

False. They share disks, CPU, network, heap, connection pools, and compaction headroom.

### 59.2. "Run every background job as fast as possible"

Not if doing so breaks foreground SLOs or compromises retention, quorum, or ownership safety.

### 59.3. "Just add a node and rebalancing finishes right away"

Data movement is bounded by source, destination, network, disk, and log catch-up speeds.

### 59.4. "Repair is a backup"

False. Repair heals replica drift; it provides no historical snapshot against accidental deletes.

### 59.5. "Compaction is repair"

False. Compaction optimizes local storage layout; cross-replica reconciliation is separate.

### 59.6. "If a shard is hot, move it to another node to fix it"

If the root cause is a hot logical key, moving the shard merely relocates the hotspot.

### 59.7. "Data copy hit 100%, so we can cut over immediately"

Not yet. You must still apply writes committed during the copy and verify routing readiness.

### 59.8. "Once cutover finishes, delete old data right away"

Not automatically. Stale client routing, in-flight requests, and engine migration protocols must settle first.

### 59.9. "Once TTL expires, disk usage drops immediately"

Many engines expire asynchronously via background sweeps and compaction; logical expiry and physical reclamation happen at different times.

### 59.10. "Lowering tombstone grace always improves p99 with zero risk"

In tombstone-replicated systems like Cassandra, it can resurrect deleted data if repairs and outages aren't bounded.

### 59.11. "Full compaction cures every slow query"

It increases I/O and disk pressure while queries lacking proper indexes or partition keys stay expensive.

### 59.12. "Just cap the number of background threads"

Even one thread can saturate disk or network; throttle by bytes/work units and SLO signals.

### 59.13. "Autoscaling workers guarantees fast catch-up"

If source log windows, disk, network, hot keys, or sink quotas bottleneck, adding workers fails to speed up catch-up.

### 59.14. "Checkpoint before writing target to prevent duplicates"

Crashing between checkpoint and write permanently loses updates. Checkpoint after durable apply and keep sinks idempotent.

### 59.15. "A lock TTL guarantees only one active worker"

Expired leases allow old and new workers to overlap. You need fencing and idempotent sinks.

### 59.16. "If the worker holds a fencing token, the sink is automatically safe"

Unless the sink itself checks the token (where required), a stale worker can still overwrite state.

### 59.17. "Retries are free"

Retries amplify request pressure and push an overloaded sink deeper into failure.

### 59.18. "An empty DLQ means data is accurate"

Mapping bugs can silently write wrong data without throwing exceptions. Run reconciliation.

### 59.19. "Snapshot scan first, start CDC afterward is safe"

Mutations during the scan fall into the gap. Use proper snapshot+stream handoffs.

### 59.20. "Consumer lag=0 means search already sees all writes"

Applied vs searchable visibility (refresh) are separate milestones.

### 59.21. "Equal QPS per node means balanced work"

Payloads, query costs, storage sizes, and background compaction differ per node.

### 59.22. "All nodes have identical capacity"

Nodes across configs, AZs, storage, and network links vary in sustainable capacity.

### 59.23. "No headroom needed if the cluster is healthy today"

Failover, repair, and catch-up require spare capacity the moment a node or AZ fails.

### 59.24. "Changing compaction strategy has zero transition cost"

It can trigger massive data rewrites requiring substantial temporary disk space.

### 59.25. "`cleanup` means the same thing across all NoSQL engines"

False. Cassandra post-topology-change cleanup differs from TTL purges, compaction, or Redis memory freeing.

### 59.26. "Using `UNLINK` costs zero resources"

It offloads freeing to background threads, still consuming memory/CPU and building backlogs.

### 59.27. "Managed NoSQL exposes the same repair/compact commands as self-hosted"

Providers manage most internals; work through product-specific APIs, metrics, and quotas.

### 59.28. "A successful backup job proves DR works"

Only an actual restore drill proves RPO, RTO, permissions, networking, and data integrity.

### 59.29. "Scheduling all maintenance at 00:00 is optimal"

Starting everything simultaneously creates a thundering herd of I/O and cache misses.

### 59.30. "Job completed means all copies are completely erased"

Tombstones, segment merges, replicas, caches, search indices, and backup retention have independent lifecycles.

### 59.31. "Use the same admin credentials for every background job"

This widens blast radius; give each job class least-privilege identities.

### 59.32. "Delete orphans whenever a single source lookup misses"

The source may be transiently degraded or read inconsistently; require authoritative verification and ownership checks.

### 59.33. "Speed up repair by disabling consistency checks"

Dangerous: results can violate correctness and availability contracts.

### 59.34. "Raising network caps always speeds up compaction"

Compaction is usually disk-write or CPU bound, not network bound.

### 59.35. "Pausing compaction forever has no consequences"

Unbounded backlogs drive up read amplification, write stalls, and disk exhaustion.

---

## 60. Practice Exercises

### Exercise 1 — Identifying Task Groups

A new node joins and begins copying ranges, another worker merges SSTables, and a job sweeps expired cache entries.

**Question:** Classify these three tasks across synchronization, balancing, and cleanup.

**Hint:** Copying ranges relates to placement/recovery; compaction is storage maintenance; TTL cleanup is expiration.

### Exercise 2 — Resource Budget

Sustainable disk bandwidth is 400 MiB/s, foreground uses 240, headroom reserve is 20%. What is the maximum background disk read budget in the simple model?

**Hint:** \(400 - 240 - 80 = 80\) MiB/s, before accounting for other resources.

### Exercise 3 — Network Bottleneck

Network capacity is 300 MiB/s, foreground uses 210, headroom is 15%. Maximum background rate?

**Hint:** 45 MiB/s under the simple model.

### Exercise 4 — Resource Coupling

A job uses disk and network simultaneously, with an 80 MiB/s disk budget and a 45 MiB/s network budget.

**Question:** Can the job run at 80 MiB/s if every byte read from disk is sent over the network?

**Hint:** No; the network budget is tighter.

### Exercise 5 — Replica Catch-Up

A replica applies 600 changes/s while the source generates 900 changes/s.

**Question:** Does the backlog grow or shrink?

**Hint:** Grows by roughly 300 changes/s if rates stay steady.

### Exercise 6 — Log Retention

A replica is offline for 5 hours while log history retains only 2 hours.

**Question:** Can it safely catch up incrementally from its old checkpoint?

**Hint:** Not by default; requires resnapshot/full sync or an engine-supported mechanism.

### Exercise 7 — Repair vs Backup

An operator runs repair after accidentally deleting an entire collection across all replicas.

**Question:** Will repair restore the deleted data?

**Hint:** Repair must never be mistaken for backups/PITR.

### Exercise 8 — Tombstones

Replica B is offline when A processes a delete; later A purges the tombstone before B catches up.

**Question:** What is the risk?

**Hint:** Data resurrection / zombie data in replication designs relying on tombstone retention.

### Exercise 9 — Wide Partitions

A Cassandra partition holds 3 million rows with heavy tombstones, and compaction backlog is high.

**Question:** Should you simply add more nodes?

**Hint:** Inspect partition keys, bucketing, TTL, repair, and storage maintenance.

### Exercise 10 — Compaction Contention

A full backup scan, major compaction, and node bootstrap all demand heavy disk reads.

**Question:** What should the scheduler do?

**Hint:** Apply resource budgets/per-node concurrency, prioritize recovery, and defer optional tasks.

### Exercise 11 — Rebalance Placement

Node A holds 70% of data, Node B holds 10%, and Node C holds 20%.

**Question:** Does balancing bytes alone guarantee balanced QPS?

**Hint:** No; traffic skew and hot keys remain.

### Exercise 12 — Hot Key

One Redis key drives 50% of GET/s. Does moving its slot to another node split that key's load?

**Hint:** No; it usually only moves the hotspot.

### Exercise 13 — Snapshot Race

A reindex scan reads rev7, the source commits rev8 mid-scan, and CDC starts after the scan.

**Question:** What can happen?

**Hint:** Rev8 is lost; requires snapshot+stream handoff.

### Exercise 14 — Stale Backfill Overwrite

CDC applies rev12 before the snapshot worker writes rev10.

**Question:** What must the sink do?

**Hint:** Enforce an atomic source-revision guard.

### Exercise 15 — Worker Crash

A consumer writes to the search index and crashes before checkpointing.

**Question:** What happens upon restart, and what property is required?

**Hint:** Duplicate replay occurs; the sink must be idempotent/versioned.

### Exercise 16 — Expired Lease

Worker A pauses for a long time, its lease transfers to B, and then A wakes up.

**Question:** Why is checking the lock only at job startup insufficient?

**Hint:** Requires ongoing lease/fencing checks at the authority plus an idempotent sink.

### Exercise 17 — Priority

Cluster disk is down to 5% free, compaction backlog is high, and an optional analytics reindex is running.

**Question:** Which priorities apply?

**Hint:** Preserve free space and needed compaction, throttle/pause optional scans—never blindly turn off compaction.

### Exercise 18 — Noisy Tenant

Tenant A holds 80% of data and runs multi-hour archive jobs, starving other tenants of budget.

**Question:** How should scheduling handle this?

**Hint:** Fair queueing, per-tenant time slices, weighted quotas, and deadlines.

### Exercise 19 — Retry Storm

100 jobs retry every 100 ms in lockstep when the sink returns 503.

**Question:** What is the risk and solution?

**Hint:** Amplifies overload; enforce a global retry budget, backoff+jitter, and circuit breakers.

### Exercise 20 — DynamoDB TTL

An item passed its expiry timestamp yet still appears in a query.

**Question:** Can you rely on background TTL deletion for strict access enforcement?

**Hint:** No; verify expiry/authorization on the read/action path.

### Exercise 21 — MongoDB TTL

One million sessions expire at the exact same timestamp.

**Question:** Why can TTL cleanup degrade p99?

**Hint:** Burst of deletes, index updates, and replication traffic.

### Exercise 22 — Redis `UNLINK`

`UNLINK` returns quickly for a huge key.

**Question:** Does that mean the server has zero remaining background work?

**Hint:** No; background memory freeing may still be running.

### Exercise 23 — OpenSearch Reindex

Index v2 reaches 100% scan coverage while CDC lag is 30 minutes.

**Question:** Should you cut over?

**Hint:** Not if freshness SLO is unmet; wait for catch-up and verify visibility.

### Exercise 24 — DR Backups

Backup jobs report success, yet restores fail because the DR region lacks KMS permissions.

**Question:** What step was missing?

**Hint:** Restore drills plus network/IAM/KMS validation.

### Exercise 25 — Metrics

A dashboard displays only `jobs_running=3`.

**Question:** Which metrics must be added to understand impact?

**Hint:** Per-job bytes/s, checkpoints, job age, node I/O, p99, errors, lag, and headroom.

### Exercise 26 — Compaction Backlog

Foreground p99 climbs while pending compactions climb; an operator wants to pause all compaction.

**Question:** Why proceed cautiously?

**Hint:** Compaction maintains storage health; pausing it can worsen long-term degradation.

### Exercise 27 — Per-Shard Resource Caps

The cluster allows two reindex jobs, and both read from Shard A.

**Question:** Can Shard A still overload?

**Hint:** Yes; enforce per-source-shard concurrency and throughput budgets.

### Exercise 28 — Delete Propagation

The source deleted a document and the index deleted it, yet a late replay sends an old upsert.

**Question:** What protection is needed?

**Hint:** Tombstones, high-water marks, or version guards spanning the replay horizon.

### Exercise 29 — ETA

720 GiB remains to stream smoothly at 60 MiB/s. What is the ideal base transfer time?

**Hint:** 12,288 seconds (~3.41 hours), before deltas, retries, and verification.

### Exercise 30 — Comprehensive Scheduler Design

A Java platform runs a MongoDB sharded cluster, Cassandra event store, Redis Cluster, OpenSearch, and a CDC read-model worker. It must add nodes, reindex products, repair divergent replicas, and purge expired data.

Design:

1. List of job classes and owners.
2. Data/replica/management topology and failure domains.
3. Admission preconditions based on cluster state.
4. Priority/deadline policies and calendars.
5. Per-node/shard/tenant resource budgets.
6. Concurrency limits and adaptive throttling.
7. Bounded batch/work unit definitions.
8. Lease/fencing, checkpoints, and idempotency.
9. Snapshot+CDC handoff for reindexing.
10. Replica catch-up and anti-entropy repair schedules.
11. Rebalance copy/cutover/cleanup verification.
12. Tombstone/TTL/grace/retention safety.
13. Native metrics for MongoDB, Cassandra, Redis, and OpenSearch.
14. GSI/TTL/managed service limits where applicable.
15. Dashboards for p99, backlogs, disk, network, and log windows.
16. Pause/resume, retry/DLQ, and incident runbooks.
17. Data correctness, ACL, and delete tests.
18. Failover/DR/restore drills.
19. Canary and rollback plans.
20. Completion criteria for every job class.

**Hint:** Do not answer with a cron expression. Build a **budget-aware, correctness-preserving orchestration design**.

---

## 61. Checklist for Operating Background Tasks

### A. Scope and Priority

1. Classify the job: sync, repair, rebalance, compaction, TTL, backfill, or backup.
2. Assign owner, scope, change record, and deadline.
3. Separate mandatory from optional work.
4. Define admission preconditions from cluster health and redundancy.
5. Know the risks of postponing the job.
6. Prevent conflicting jobs on the same shard/range.

### B. Resource Budgeting

7. Measure foreground p95/p99, error rates, and traffic.
8. Measure CPU, disk IOPS/bandwidth/queues, network, and free disk.
9. Enforce per-node, per-shard, and per-AZ concurrency caps.
10. Enforce read/write/network bytes/s limits.
11. Preserve N-1 failure/recovery headroom.
12. Configure adaptive throttling with hysteresis.
13. Budget rates at both source and sink.
14. Bound pending queues and waiters.

### C. Reliability

15. Persist job state and checkpoints across restarts.
16. Checkpoint only after durable apply.
17. Enforce idempotency and version guards.
18. Use leases/ownership and fencing where required.
19. Enforce retry budgets, backoff, and jitter.
20. Detect unrecoverable log/retention gaps.
21. Assign quarantine/DLQ workflows and owners.
22. Implement safe pause, resume, and cancel semantics.
23. Verify data accuracy—not just completion percentage.
24. Never delete old data before the safe-retire point.

### D. Engine-Specific NoSQL Semantics

25. Monitor MongoDB initial sync, oplog windows, TTL, and balancer state.
26. Operate Cassandra repair, tombstone grace, compaction, and streaming safely.
27. Monitor Redis replication, slot migrations, AOF, and expirations.
28. Verify search shard recovery, reindexes, merges, and visibility watermarks.
29. Respect managed NoSQL TTL, index backfill, and quota APIs.
30. Pair CDC projections with snapshot+stream handoffs and source revisions.
31. Define delete/ACL propagation and backup retention explicitly.
32. Never use stale replicas or caches for critical invariants.

### E. Operations and Continuous Improvement

33. Dashboard backlog age, throughput, checkpoint age, and failed tasks.
34. Alert on foreground p99, disk headroom, and replica/CDC lag.
35. Maintain runbooks for overloaded or stalled jobs.
36. Produce routine reconciliation and repair-coverage reports.
37. Test node failures, maintenance overlaps, and worker restarts.
38. Test backup restores and measure RPO/RTO.
39. Include arrival rates and retry overhead in ETA/capacity models.
40. Enforce change approvals, auditing, and least-privilege job identities.
41. Measure before and after tuning to avoid shifting bottlenecks.
42. Clean up old index generations, temp files, and stale task records.

### Quick Decision Table

| Situation | Prioritize | Never forget |
| --- | --- | --- |
| New replica needs sync | Budgeted initial copy + catch-up | Log retention and read eligibility |
| Replicas diverged | Engine-appropriate anti-entropy/repair | Tombstones, consistency, I/O pressure |
| New node joins cluster | Placement and rebalancing | Copy → catch-up → cutover → safe cleanup |
| One hot shard | Diagnose heat vs byte size | Moving ownership may only move the hotspot |
| Disk near full, high compaction backlog | Safe storage maintenance | Never blindly pause compaction |
| Burst of TTL deletes | Smooth work / rate limits | Logical expiry vs physical reclamation |
| Reindex large collection | Snapshot + stream + throttling | Never drop mutations during scan |
| Old search index ready for deletion | Verified cutover + rollback window | Deletion policy and backups |
| Redis replica full sync | Network/disk/memory monitoring | Read freshness and memory pressure |
| DynamoDB TTL / index creation | Managed APIs, metrics, and quotas | Asynchronous TTL and service limits |
| Worker crashes mid-batch | Idempotent replay + checkpoint | No default exactly-once |
| Worker lease expires | Fencing + stop/reschedule | Old worker may still write |
| Sink returns 429/503 | Backoff+jitter, global retry budget | Avoid retry storms |
| Job stalled at flat checkpoint | Check source/sink/lease/retention | Never fake completion status |
| Foreground p99 climbs during repair | Adaptive throttling, scoped pauses | Repair deadlines and safety |
| Node or AZ loss | Recovery priority + N-1 capacity | Defer optional tasks cleanly |
| Backup reports success | Restore drills + integrity/RPO | DR IAM/KMS/network access |
| Job 100% yet queries miss data | Visibility/watermark checks | Applied differs from searchable |
| Deleted data reappears | Tombstone/replay/repair protocol | Never purge high-water marks early |
| Multiple tenants compete for job budget | Weighted fairness and quotas | Prevent starvation |

**Conclusion:** **Background synchronization, balancing, and cleanup** are indispensable for keeping a NoSQL cluster accurate, fast, and recoverable over time. They are never free: replica catch-up, anti-entropy repair, streaming, compaction, TTL sweeps, reindexes, CDC, and backups all contend with business queries for shared resources. Sound operations require **clear priorities, multi-resource budgets, chunked work units, durable checkpoints, idempotency/fencing, adaptive throttling, latency and backlog observability, and verification of data, ownership, and retention before declaring completion**. Prioritize correctness and recovery, reserve failover headroom, enforce canary/rollback gates, and follow engine-specific runbooks. A well-run cluster is not one with "zero background jobs"—it is one that **knows when background work must run, how fast it can safely go, and proves users still receive accurate data within SLO**.
