# Tracking Progress of Repair, Rebalance, Compaction, or Equivalent Tasks

## 1. Why Is Background Task Progress Part of NoSQL Health?

A NoSQL cluster can still return `GET` and `PUT` successfully while a critical background task is stuck:

- A replica that lost contact is being **repaired** but has not finished syncing data.
- After adding nodes, data is **rebalancing** onto the new nodes.
- An LSM storage engine has thousands of pending **compaction tasks**, inflating write amplification.
- Elasticsearch is **relocating shards**, yet one shard keeps failing recovery repeatedly.
- A new index is **backfilling/building**, while APIs relying on it cannot use it properly yet.
- A managed NoSQL service is running a **restore/import/partition split** where the application only sees partial progress.

If operators only watch CPU, RAM, or HTTP 200s, they may miss that redundancy has degraded, free disk space is draining, read latency is about to spike, or a maintenance operation will never finish.

This lesson covers how to **identify work, track state, measure real progress, detect stalls, evaluate user impact, and intervene safely**. In NoSQL, repair, rebalance, and compaction **are not the same operation**; terminology also varies by product. Therefore we establish a shared observability model and then map it onto each system.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish repair, rebalance, compaction, rebuild, recovery, restore, and index backfill.
2. Select appropriate metrics: total/processed units, bytes, ranges, shards, pending tasks, rate, age, retries.
3. Explain why `% progress` and ETAs are sometimes meaningless.
4. Monitor maintenance impact on latency, throughput, disk, network, replication, and data safety.
5. Build dashboards and alerts reflecting **true forward progress and safety**, not just a percentage bar.
6. Apply observability tools across Cassandra, Elasticsearch, MongoDB, Redis, and other systems.
7. Design Java instrumentation, task logging, runbooks, and recovery verification tests.

## 2. Three Core Concepts Differ in Purpose

| Task | Goal | Usually Operates On | Example |
|---|---|---|---|
| **Repair** | Restore consistency across replicas or fix missing data | Ranges, partitions, Merkle trees, replicas | Cassandra anti-entropy repair |
| **Rebalance** | Redistribute data or ownership when topology/load changes | Tokens, shards, vBuckets, slots, ranges | Elasticsearch shard relocation, Redis Cluster resharding |
| **Compaction** | Merge/reorganize storage files to lower read cost and reclaim deletions | SSTables, segments, tombstones, files | Cassandra/HBase/RocksDB LSM compaction |
| Recovery/initial sync | Rebuild a replica after adding or losing a node | Snapshots, log replay, shard copy | MongoDB replica initial sync |
| Index build/backfill | Populate an index from existing data | Documents, index entries, partitions | MongoDB index build, DynamoDB GSI backfill |
| Restore/import | Load state from backup/export | Chunks, objects, metadata | Managed database point-in-time restore |

### 2.1. "Repair" Does Not Always Mean Corruption

In eventual-consistency / anti-entropy systems, repair can be a routine scheduled task to converge replicas, even when zero corruption errors have been reported.

### 2.2. "Rebalance" Is Not Just Copying Bytes

A system may update metadata ownership, copy data, catch up on concurrent writes, shift traffic, and then clean up old copies. Finishing the byte copy does not mean every safety step is done.

### 2.3. "Compaction" Is Not a Backup

Compaction merges files and purges tombstones per policy, but it **never replaces backups, repair, replication, or data verification**. It also consumes I/O and can temporarily require extra disk space.

## 3. Lifecycle Model of a Background Task

A generalized model:

```text
PLANNED
   |
   v
QUEUED ------> WAITING_FOR_RESOURCE
   |                    |
   +--------------------+
   |
   v
RUNNING (phase 1 -> phase 2 -> phase 3)
   |   \
   |    +----> RETRYING / BACKOFF
   |                 |
   |                 v
   +-------------- RUNNING
   |
   +----> PAUSED / BLOCKED
   |                 |
   |                 v
   +-------------- RUNNING
   |
   +----> FAILED
   |
   +----> CANCELED
   |
   v
VERIFYING
   |
   v
SUCCEEDED
```

**This is a reference state machine, not a universal status API across all NoSQL engines.** A system may not support pausing; a failed task may spawn a new attempt task; continuous automatic compaction may have no single "entire backlog complete" point.

### 3.1. Do Not Rely Only on `isRunning`

`isRunning=false` can mean:

- Work completed.
- Work has not been scheduled yet.
- The worker crashed.
- The task failed or was canceled.
- The monitoring API lost connectivity.
- One attempt ended and another attempt was spawned.

You need **terminal status, reason, last update, expected work, and verification**.

### 3.2. Naming and Identity

Record `taskType`, `taskId`, `attemptId`, `clusterId`, `scope`, `owner`, `phase`, `startedAt`, `lastProgressAt`, `state`, and `parentTaskId` when applicable.

### 3.3. One Job Comprises Many Subtasks

Rebalancing a cluster can involve hundreds of shard moves. A parent `REBALANCE` may stay `RUNNING` while many children are `SUCCEEDED` and one child is `FAILED`. Never mark the parent succeeded merely because "all currently active children finished."

## 4. Distinguishing State, Progress, and Correct Outcomes

A dashboard must answer three independent questions:

1. **Alive:** is the worker/coordinator still sending heartbeats and running?
2. **Progressing:** is useful work advancing and remaining work shrinking?
3. **Correct:** does the final state satisfy data, topology, and availability requirements?

Example:

```text
Repair task:
  status             RUNNING
  heartbeat age      2 s
  bytes transferred  80 GiB
  remaining ranges   unchanged for 45 minutes
  retries            continuously increasing
```

The worker is alive and the network is busy, yet the repair **is not converging**. Showing only `RUNNING / 80 GiB` is insufficient.

### 4.1. Post-Completion Verification

- Repair: required replicas/ranges processed and job succeeded; freshness/consistency health matches expectations.
- Rebalance: ownership/placement matches target, no shard/slot/range stuck, reads/writes stay accurate.
- Compaction: backlog returns to steady bounds, disk pressure and read/write latency drop as expected.
- Index build: index is usable, query plans/coverage and returned data are correct.
- Restore: target serves traffic cleanly and data/snapshot consistency is verified.

**A 100% progress bar does not replace acceptance verification.**

## 5. Progress Units: Task Counts, Bytes, Ranges, or Partitions?

Dashboards often break by mixing incompatible units:

| Task | Typically Useful Units | Caveat |
|---|---|---|
| Repair | Token ranges, tables, sessions, repaired/unrepaired bytes, streamed bytes | One range may hold far more data than another |
| Rebalance | Shards/slots/vBuckets/ranges moved, bytes, owner assignments | 1 shard does not equal 1 GiB |
| Compaction | Pending tasks, bytes input/output, SSTables/segments, compaction time | Total task count can keep growing under writes |
| Index build | Scanned docs, indexed records, phase, index state | Estimated total may drift during concurrent writes |
| Restore | Bytes/chunks/objects restored, replay lag, phase | File copy finishing does not mean log replay caught up |
| CDC catch-up | Source position, committed sink position, oldest event age | Per-shard offsets do not form a simple global percentage |

### 5.1. Always State "How Much of What"

`processed=5_000` leaves unclear whether it means 5,000 documents, 5,000 key ranges, 5,000 MiB, or 5,000 RPCs.

### 5.2. The Denominator Can Grow

Compaction is continuously generated by foreground writes; total pending tasks is not fixed. `"5/10 done"` can turn into `"6/14"` even while the engine is processing normally.

### 5.3. Never Equate Metrics Directly Across Products

`pending compactions=100` in one engine is not equivalent to `100 relocating shards` in a search engine. Anchor to each system's own SLOs and safe backlog bounds.

## 6. When Is `% Complete` Valid?

Only when a valid denominator exists:

\[
\text{progress\%}=
\frac{\text{completed work units}}
{\text{total work units}} \times 100
\]

Minimum requirements:

- A defined, bounded scope of work.
- Meaningful work units.
- A reliable way to count the total.
- Clarity on whether splits, merges, or retries alter the denominator.
- Single phase or properly weighted across phases.

### 6.1. Valid Example

Restoring a snapshot with 200 total files where 150 files have copied successfully: 75% **by file count**, which does not mean 75% **by bytes** and does not yet include log replay.

### 6.2. Invalid Example

An LSM cluster constantly generating compactions, where a dashboard infers `"80% complete"` from the instantaneous pending queue without knowing future incoming tasks.

### 6.3. Percentages Can Go Backward

If a failed shard relocation must restart its copy or the cluster adds new shards, progress can drop from 90% back to 70%. Never force monotonic progress with `max(previous, current)` and hide rework.

### 6.4. Better Alternative Display

```text
Phase: STREAMING
Bytes copied: 240 GiB
Current rate: 75 MiB/s
Pending shards: 12
Oldest pending age: 18 min
Retries: 2
```

This is far more actionable than a fabricated ETA.

## 7. ETAs and Processing Rates

When total work and rate are stable enough to estimate:

\[
\text{ETA}\approx
\frac{\text{work remaining}}{\text{effective processing rate}}
\]

Example:

```text
Remaining bytes: 120 GiB
Measured useful copy rate: 60 MiB/s
```

\[
\text{ETA}\approx\frac{120\times1024}{60}
=2048\ \text{s}\approx34.1\ \text{minutes}
\]

This is the ETA **for the copy phase only**, excluding verification, catch-up, handoff, or cleanup.

### 7.1. Effective Rate Differs from Raw Network Rate

A 200 MiB/s NIC might be carrying application traffic plus retries. ETAs require **useful bytes committed toward the goal**, not total NIC bandwidth.

### 7.2. Use Rate Windows

Comparing 5-minute vs. 30-minute rates reveals whether throughput is decaying. Never project an ETA from an instantaneous rate right after a job restarts.

### 7.3. `ETA: unknown` Is Often the Honest Answer

When new backlog keeps arriving, the denominator is unknown, rates swing wildly, or the task is blocked, display `ETA: unknown` along with the reason. Never promise `"10 minutes left"` off an unreliable bar.

### 7.4. Bound Precision

Even when math yields 34 minutes, communicate `"roughly 30–45 minutes assuming steady rate"` if an estimate is requested, and state the assumptions. Never make hard SLA commitments from a few seconds of samples.

## 8. Signals That a Task May Have Stalled

Do not inspect `status=RUNNING` alone. Check together:

- `lastHeartbeatAt`: is the worker alive?
- `lastProgressAt`: when did useful work last advance?
- `bytesCompleted`/`workUnitsCompleted`: still rising?
- `remaining`/`backlog`: shrinking, flat, or growing?
- `retryCount`: looping infinitely on the same step?
- `phaseEnteredAt`: stuck in one phase?
- `errorCode`: lease, auth, disk, network, checksum, lock?
- `source/sink bandwidth`: actively transferring or waiting?
- `node CPU/disk/network`: saturated or suspiciously idle?
- `cluster state`: blocked by lost quorum or placement rules?
- `downstream lag`: tasks finishing while projections fail to catch up?

### 8.1. Stall Thresholds Must Be Phase-Aware

A backup verification phase may keep `copiedBytes` flat while reading checksums. A recovery waiting on an index build may show zero network transfer. Know the phase before paging on a stall.

### 8.2. Idle Is Not Always Broken

A compaction queue of 0 is usually healthy, not `"compaction service dead."` Scheduled repairs sitting `IDLE` after completion are also normal.

### 8.3. Never Declare a Stall from One Scrape

Metrics can lag or skip; require sustained observation across multiple scrapes or an adequate window, corroborated with job logs.

## 9. Four Observability Layers for Any Maintenance Task

```text
                       User impact
                  p95/p99, errors, SLO
                           |
                           v
                    Service capacity
            CPU / RAM / disk / network / queues
                           |
                           v
                       Task process
             state / phase / progress / retries
                           |
                           v
                    Data correctness
             coverage / ownership / replicas
```

### 9.1. Task State

Answers: "which step is it on, how much remains, and has it failed?"

### 9.2. Resources

Answers: "is the job contending for CPU, disk, or network with live traffic?" and "is enough headroom left to finish?"

### 9.3. Service Level

Answers: "is the API still meeting SLOs/availability?" Maintenance must not cause an unplanned outage.

### 9.4. Data Safety

Answers: "are replicas, ownership, consistency, and recoverability intact?" A fast job can still compromise safety if misused.

## 10. Repair: Anti-Entropy Nature and Measurement Scope

In distributed systems such as Cassandra, replicas can diverge due to network partitions, node downtime, or missed writes. **Anti-entropy repair** compares summaries and streams differences so replicas converge.

High-level flow:

```text
Coordinator
    |
    +--> Identify token ranges / replicas
    |
    +--> Compare data summaries / Merkle trees
    |
    +--> Detect differences
    |
    +--> Stream missing/divergent data
    |
    +--> Mark ranges/sessions completed
```

### 10.1. Distinguish Scheduled Repair from Read Repair

- Background repair: scheduled/proactive synchronization across ranges.
- Read repair: some systems/versions opportunistically heal mismatches on read paths with specific semantics.
- Hinted handoff: stores and replays recently missed writes; does not replace periodic anti-entropy repair.
- Replication recovery/initial sync: rebuilds a replica or newly joined node.

Do not conflate these mechanisms.

### 10.2. Metrics to Collect

- Repair sessions/ranges/tables completed, failed, and pending.
- Bytes read/hashed/compared/streamed.
- Time spent in validation vs. streaming.
- Unreachable peers/replicas.
- Retry counts, timeouts, and checksum mismatches.
- Oldest unrepaired age or per-range repair history.
- Network/disk utilization and API p99 during repair.
- Free disk headroom for streaming and temporary files.
- Tombstone/repair cadence relative to deletion retention policy.

### 10.3. Repair "Success" Requires Explicit Coverage

Running repair on a single keyspace/table/range does not prove the whole cluster is repaired. Record **requested scope, processed scope, and remaining uncovered scope**.

## 11. Cassandra: Core Observability Tools

Apache Cassandra exposes `nodetool`, JMX, metrics, and diagnostic logs. **Read-only inspection** examples for compatible clusters/versions:

```bash
nodetool status
nodetool netstats
nodetool compactionstats
nodetool tpstats
nodetool tablestats
```

General meaning:

| Tool | Primary Information | What It Does Not Prove Alone |
|---|---|---|
| `nodetool status` | Node state, datacenter, ownership/tokens per version | Every replica is repaired |
| `nodetool netstats` | Streaming sessions/progress and network transfer | Every repair subtask succeeded |
| `nodetool compactionstats` | Active compactions, pending counts/bytes per version | Exact ETA for the whole backlog |
| `nodetool tpstats` | Thread pools, pending/blocked tasks, dropped messages | Sole cause of all latency |
| `nodetool tablestats` | Per-table storage/read/write metrics | Repair covered all required ranges |

**Note:** Exact flags and fields vary by Cassandra version and distribution. Verify in your target environment with proper authentication and JMX permissions; consult version-specific output docs rather than assuming identical fields everywhere.

### 11.1. Tracking a Repair Job

Record the invoked command, keyspace/table, repair type (full/incremental per version support), datacenter/hosts, start time, job ID / command output, and coordinator logs.

### 11.2. Observing Streaming

`netstats` shows data flowing between peers. Rising streamed bytes does not mean the whole job is nearly done, because validation, anti-compaction, finalization, or retries may remain.

### 11.3. Incremental Repair

Repair can rely on version-specific tracking and anti-compaction mechanics. Do not treat a `"repaired SSTables"` stat as proof every range is healthy without understanding the underlying metadata.

### 11.4. Never Run `nodetool repair` Just to Inspect

`repair` is a **state-changing, resource-intensive operation**, not a read-only check. Before triggering it, establish a plan, authorization, and impact guardrails.

## 12. Cassandra: Runbook When Repair Appears Stuck

Scenario:

```text
repair session RUNNING 90 min
bytes transferred: 80 GiB
last useful progress: 40 min ago
network retries: increasing
API p99: 4x normal
```

Safe approach:

1. Verify repair job identity, version, keyspace/table/ranges, and source/target replicas.
2. Read coordinator logs and diagnostic events to identify the active phase.
3. Compare `netstats`, `compactionstats`, and `tpstats` over time rather than from one snapshot.
4. Check free disk, disk latency, network errors, peer reachability, and pending compactions.
5. Check whether any node is bootstrapping/decommissioning/moving or if overlapping repairs touch the same ranges.
6. Compare foreground read/write p95/p99 against SLOs.
7. Pinpoint the cause: blocked peer, rate-limited streaming, full disk, network issue, long validation, retry loop.
8. Consult version-specific runbooks/support before throttling, pausing, or aborting the job.
9. If the job failed, ensure subsequent repair schedules/coverage do not leave the missed ranges uncovered.
10. Verify job outcome and data-health signals afterward.

### 12.1. What to Avoid

- Blindly auto-restarting repair every 5 minutes when progress pauses.
- Running multiple full repairs concurrently and saturating disk/network.
- Arbitrarily lowering `gc_grace_seconds` or deleting tombstones to "clear backlog."
- Assuming repair succeeded simply because the CLI process exited.

## 13. Cassandra Rebalance: Bootstrap, Token Ownership, and Streaming

Adding, removing, or moving nodes in Cassandra reorganizes data/ownership by token ranges and replica placement.

```text
Before:
  Node A owns ranges X,Y
  Node B owns ranges Z

After adding Node C:
  Some ownership moves to C
  Source nodes stream relevant data
  C catches up and becomes serving member
```

### 13.1. Do Not Watch Node Count Alone

A new node appearing in `nodetool status` does not prove all streaming finished or token ownership reached the intended balance. Inspect bootstrap state and logs.

### 13.2. Track Both Source and Destination

- Source streamed bytes and sessions.
- Destination received bytes and disk usage.
- Token/range ownership.
- Bootstrap/decommission phase and errors.
- Replica availability and consistency failure rates.
- API p99, throughput, and dropped messages.
- Post-redistribution skew.

### 13.3. VNodes

Virtual nodes split ownership into many ranges and affect task/stream counts. Counting ranges moved without checking bytes and load can mislead.

### 13.4. Data Skew

Balancing bytes does not automatically balance QPS. One hot partition can still saturate a node even when disk usage is uniform.

## 14. Cassandra Compaction: Backlog and I/O Are Central

In LSM stores, writes hit memtables and flush to SSTables; compaction later merges files, purges expired/deleted data per policy, and lowers read amplification.

```text
Client writes
   |
   v
Memtable -> Flush -> SSTable L0/L1/...
                       |
                       v
                Compaction queue
                       |
                       v
                 Merge/Rewrite
```

### 14.1. Metrics to Track

- Pending compaction tasks per table/node.
- Active compactions and phase.
- Input/output bytes and read/write throughput.
- SSTable count and size distribution.
- Compaction debt/backlog where exposed by the engine.
- Disk utilization and free space.
- Tombstone count and scan pressure.
- Flush queue and memory/memtable pressure.
- Foreground read/write p99 and dropped requests.
- Compaction errors/retries.

### 14.2. No "All Compaction Done Forever" Under Continuous Writes

Foreground writes keep generating new SSTables. A growing backlog can signal `write ingress > compaction capacity`, not a single stuck task.

### 14.3. Aggressive Compaction Is Not Always Better

Raising compaction concurrency can shrink backlog while starving foreground traffic for disk/CPU, worsening p99, or exhausting temporary disk space.

### 14.4. Tombstone Safety

Tombstone eviction must respect replication, repair, and grace-period semantics. Never force compaction to purge tombstones before replicas have had the chance to converge.

## 15. Elasticsearch/OpenSearch: Shard Relocation and Recovery

Elasticsearch/OpenSearch expose equivalent maintenance operations:

- Shard allocation/reallocation/relocation.
- Primary/replica shard recovery.
- Snapshot restore.
- Segment merging and index maintenance.
- Reindexing or index creation.
- Cluster state updates and pending tasks.

Read-only `GET` inspection APIs (varying by product/version):

```http
GET /_cluster/health
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_cat/pending_tasks?v
GET /_nodes/stats/indices/merges
GET /_cluster/allocation/explain
```

`/_cluster/allocation/explain` may take parameters depending on the case; it is commonly invoked as a `GET` with a body for a specific shard. Never assume these read-only inspection queries modify shard placement.

### 15.1. Recovery Stages

```text
Shard assigned
      |
      v
File copy / peer recovery
      |
      v
Transaction log / sequence catch-up
      |
      v
Verification / finalization
      |
      v
Shard STARTED
```

Exact stage details vary by engine/version/mode. Do not equate 100% file recovery with the shard already serving search traffic in `STARTED` state.

### 15.2. Cluster Health

- `green`: all primaries and replicas are allocated per cluster rules.
- `yellow`: typically primaries are allocated, while some replica shards remain unassigned.
- `red`: one or more primary shards are unassigned.

These colors do not promise fast or error-free queries; applications can still suffer elevated latency during shard relocation or heavy segment merges.

### 15.3. Tracking Relocation

- Relocating/initializing/unassigned shard counts.
- Recovery stage, bytes/files recovered, source/target nodes.
- Recovery speed and phase ETA.
- Allocation failures/retries and allocation deciders.
- Disk watermarks and node storage utilization.
- Network utilization and indexing/search p99.
- Cluster pending tasks and master/cluster-manager stability.

### 15.4. Caution with Merges and `forcemerge`

Segment merging runs continuously in the background; `forcemerge` is a heavy, intrusive operation—never run it just because `segments count` looks high without a concrete plan. Monitor merge time, throttling, disk space, and indexing/search latency.

## 16. Elasticsearch: When Relocation Stops Advancing

Dashboard view:

```text
Cluster health: yellow
Relocating shards: 2
Unassigned replicas: 1
Recovery bytes: no increase for 25 minutes
One node: disk 92%
Indexing p99: +120%
```

How to read it:

1. Identify which shard is moving and between which nodes.
2. Run allocation explain to see why the replica remains unassigned.
3. Check disk watermarks, network, node health, and recovery throttling.
4. Check recovery `stage` and byte deltas across a time window.
5. Assess index merge/recovery pressure against foreground SLOs.
6. Evaluate remaining replica redundancy and risk if another node fails.
7. Consider capacity expansion or orchestration steps **per versioned runbook**; avoid toggling allocation settings blindly.
8. Verify shards reach `STARTED` and cluster health recovers afterward.

### 16.1. Do Not Automatically Treat `yellow` as an Outage

A single-node cluster cannot place replicas on the same node, so it stays `yellow` even while primaries serve normally—though HA requirements are unmet.

### 16.2. Never Delete Indexes Simply to Free Disk

Deleting an index destroys data and may be irreversible. Investigate disk usage, snapshots/retention, and data ownership before any destructive action.

## 17. MongoDB: Chunk/Range Migration Differs from Cassandra Repair

MongoDB sharded clusters rebalance **chunks/ranges** across shards. MongoDB replica sets handle **replication, initial sync, and rollbacks**, while WiredTiger handles checkpoints and storage housekeeping. Do not call all of these "repair" in the Cassandra anti-entropy sense.

### 17.1. Migration Milestones

Generalized flow:

```text
Choose range/chunk to migrate
           |
           v
Copy data to destination
           |
           v
Catch up concurrent changes
           |
           v
Commit routing/ownership metadata
           |
           v
Range deletion/cleanup at source
```

Exact stage names and mechanics vary by MongoDB version.

### 17.2. What to Observe

- Balancer/range migration status.
- `sh.status()` or balancer metrics exposed by your `mongosh`/server version.
- `currentOp`/admin operation diagnostics where authorized.
- Shard distribution: bytes/chunks/collections and jumbo/hot ranges.
- Migration errors/retries and balancer windows/pauses.
- Range deletion/cleanup backlog.
- Replication lag and primary elections.
- API query latency and lock/resource contention.

Read-only **status inspection** examples in `mongosh` for compatible versions:

```javascript
sh.status()
db.currentOp()
```

These commands may require monitoring/admin privileges and return sensitive topology metadata. Do not assume `currentOp()` exposes every migration phase or uses identical fields across releases.

### 17.3. "Copied" Differs from "Cleaned Up"

The source shard may retain orphaned/range data temporarily after ownership transfers, depending on cleanup mechanics. Disk usage does not necessarily drop the instant a migration commits.

### 17.4. Replica Initial Sync

For replica sets, track initial sync progress and replication catch-up rather than applying sharded balancer "chunks moved" metrics.

## 18. MongoDB: Index Builds and Storage Maintenance

An important equivalent task to monitor is an **index build**:

- Collection size and records scanned.
- Build phase/status and operation log.
- Foreground write/read p99 while building.
- Disk, I/O, and index storage growth.
- Scan/build/commit duration.
- Whether the index becomes usable upon completion.
- Build failures, restarts, and replica coordination.

### 18.1. Do Not Equate 100% Scanned with Index Usable

Engines may need to drain concurrent side writes, validate constraints, or commit metadata before the query planner starts using the index.

### 18.2. WiredTiger Is Not LSM Compaction

MongoDB WiredTiger performs checkpoints, cache eviction, and engine-specific storage maintenance. Do not force it onto a Cassandra-style pending SSTable compaction chart.

### 18.3. Rebuild/Compact Operations Carry Cost

Never run database `compact` reflexively just because files look large; maintenance commands carry version-specific constraints, locking/resource costs, and reclamation behavior.

### 18.4. Replica Lag

After an index build or sync, secondaries can lag. Under secondary read preferences, stale reads and failover exposure can matter more than a build percentage bar.

## 19. Redis Cluster: Resharding, Slot Migration, and Persistence Tasks

Redis Cluster divides the logical keyspace into **16,384 hash slots**. Resharding transfers slot ownership and keys between nodes.

```text
Source node
  hash slots 1000..1200
       |
       | MIGRATING / key transfer
       v
Destination node
  IMPORTING / receiving keys
       |
       v
Slot ownership switched
```

### 19.1. Observation Commands (Non-Mutating)

```text
CLUSTER INFO
CLUSTER NODES
CLUSTER SLOTS
INFO stats
INFO persistence
INFO replication
```

`CLUSTER SHARDS` is available on compatible versions. Separate these **read** commands from `CLUSTER SETSLOT`, `MIGRATE`, and `redis-cli --cluster reshard`, which alter topology.

### 19.2. What to Monitor

- Hash slots transferred, currently migrating/importing, and remaining.
- Actual keys and bytes needing migration.
- Source/destination memory, fragmentation, and network.
- `MOVED`/`ASK` redirects and client retries.
- `cluster_state` and slot coverage.
- Replication lag/health and failovers.
- Redis command latency, CPU, and evictions.

### 19.3. One Slot Does Not Equal Another in Size

`"8,000 / 16,384 slots balanced"` does not guarantee 50% of bytes or 50% of traffic are balanced. A single hot key can still create a hotspot.

### 19.4. Persistence Is a Separate Task

RDB snapshots, AOF rewrites, and loading/catch-up expose their own flags and progress; `INFO persistence` may report fields like `rdb_bgsave_in_progress` or `aof_rewrite_in_progress` per version/config. These are **not** rebalance progress.

## 20. Couchbase: Rebalance and vBucket Ownership

Couchbase models **rebalance**, vBuckets, and service-specific data movement. A rebalance may migrate active/replica vBuckets while coordinating DCP and index/query services.

Monitor:

- Rebalance task state and per-phase status.
- vBuckets planned/moved/remaining.
- Bytes moved and transfer rate.
- Node/service capacity and disk utilization.
- Index build/rebalance backlog.
- DCP replication lag.
- Bucket readiness and active/replica placement.
- KV latency, failover/availability, and query p99.

### 20.1. UI/API Progress Is One Input, Not the Whole Picture

Couchbase Console/REST/APIs show task progress, yet a percentage bar alone does not tell you whether traffic is throttled or replica placement remains degraded.

### 20.2. Rebalance Retries

A node leaving the cluster or an index service running low on disk can pause or stall a rebalance. Record failure reasons, attempt counts, and affected scopes.

### 20.3. Do Not Equate Moved vBuckets with Balanced Capacity

Key-popularity skew and index workloads can still cause hotspots.

## 21. HBase: Region Movement, Splits, and Compaction

Apache HBase involves:

- Region assignment/movement and balancing.
- Region splits, increasing region counts.
- MemStore flushes.
- Minor and major compaction.
- WAL replication and recovered edits.

Diagram:

```text
HBase RegionServer
   |
   +--> Regions / StoreFiles
   |         |
   |       flush
   |         |
   |         v
   |      compaction queue
   |
   +--> region assignment / balance
```

### 21.1. Key Metrics

- Regions assigned/unassigned/RIT (regions in transition).
- Balancer activity and region count/size skew.
- Compaction queue length and compaction progress.
- StoreFile count and read/write amplification.
- WAL replication lag.
- RegionServer CPU/memory/GC/disk.
- Client RPC p95/p99 and blocked calls.

### 21.2. Minor vs. Major Compaction

Merging StoreFiles differs from splitting or assigning regions. Do not collapse both under one counter.

### 21.3. HBase Shell

Status inspection commands such as `status` alongside version-compatible tooling/JMX support observation. Never run `balance_switch`, manual `major_compact`, or region moves as a "check."

## 22. DynamoDB: Managed Operations Instead of Manual Repair

Amazon DynamoDB is a managed service and does not expose a customer-managed `nodetool repair` or `LSM compaction queue` in the Cassandra style.

Observable equivalents include:

- GSI creation/backfill status.
- Table creation/restore/import status.
- Capacity scaling and partition throttling.
- Global Tables replication health/latency per mode.
- TTL and Streams consumer lag.
- PITR/export/backup operations.

### 22.1. GSIs

`DescribeTable` in the AWS API can return `IndexStatus` and `Backfilling` for GSIs under applicable conditions. **Never assume an exact backfill percentage is always provided**.

### 22.2. External Metrics

CloudWatch metrics such as consumed capacity, read/write throttles, and service/client latency help assess foreground workload impact. Check exact metric names and support per operation/capacity mode in current documentation when implementing.

### 22.3. Read Status vs. Intervention

Describe calls are for observation; updating provisioned throughput, deleting/rebuilding indexes, or restoring tables carry cost and risk—never trigger them automatically just because progress looks slow.

### 22.4. When Backend Progress Is Not Exposed

Display clearly **"service-managed, no internal percentage exposed"** and watch status APIs alongside latency and throttling. Do not invent a percentage from elapsed hours.

## 23. Azure Cosmos DB for NoSQL: Partition Splits and Change Feed

Cosmos DB is a managed NoSQL service where many background operations stay internal:

- Physical partition splits.
- Autoscale/throughput changes.
- Index transformations per API/mode.
- Restore/backup operations.
- Change Feed Processor leases/checkpoints.
- Cross-region replication.

### 23.1. What Applications Can Observe

- Normalized RU consumption and 429 throttling.
- Request latency p95/p99.
- Partition-key hot spots.
- Storage size/quota via exposed metrics.
- Change Feed lag and feed-range ownership/leases.
- Query/index freshness as required.
- Restore/import operation status where exposed by APIs.

### 23.2. Do Not Confuse 429s with a Failed Repair

A 429 spike may reflect RU demand or hot keys rather than a broken partition split. Correlate service metrics with topology/capacity changes.

### 23.3. Feed Processor Rebalance

When multiple workers process the change feed, leases shift ownership; monitor assigned feed ranges, last processed watermarks, and retries. That is **consumer workload rebalancing**, not physical partition repair.

### 23.4. Service-Managed Progress

If the platform does not expose a task percentage, do not render an estimated progress bar as an official metric.

## 24. Firestore and Neo4j: Equivalent Operations

### 24.1. Firestore

Observable tasks include:

- Index creation/backfill via long-running operations or index status views.
- Export/import operations.
- Backup/restore per service/version capabilities.
- Query errors when required indexes are missing or still building.
- Document read/write latency and quota/limits.

This is not an engine exposing manual SSTable compaction or replica anti-entropy controls to operators.

### 24.2. Neo4j

Neo4j can expose:

- Index population state such as `POPULATING`/`ONLINE` or version-specific states.
- Store copy, replica catch-up, and cluster topology.
- Backup/restore and recovery phases.
- Page cache, checkpoint, and transaction log metrics.
- Query execution latency and pending transactions.

Cypher example to inspect index metadata where supported by version:

```cypher
SHOW INDEXES
```

Do not assume every edition shares a global `repairPercent` or identical index columns across releases.

### 24.3. Core Takeaway

Label "maintenance progress" around the tasks **the product actually exposes**, rather than forcing every NoSQL database into an artificial `repair/rebalance/compaction` enum.

## 25. Cross-System NoSQL Comparison Table

| System | Repair or Equivalent | Rebalance or Equivalent | Compaction or Equivalent |
|---|---|---|---|
| Cassandra | Anti-entropy repair, range/replica coverage | Bootstrap/decommission/token streaming | SSTable compaction, pending tasks |
| Elasticsearch/OpenSearch | Shard recovery/replica sync, snapshot restore | Shard allocation/relocation | Lucene segment merges |
| MongoDB | Replica initial sync/recovery, versioned integrity checks | Chunk/range migration via sharding balancer | WiredTiger housekeeping/checkpoints; not Cassandra-style LSM compaction |
| Redis Cluster | Replica resync/persistence recovery | Hash-slot and key migration | AOF rewrite, memory defrag; no SSTable compaction |
| Couchbase | Replica/recovery/DCP catch-up | vBucket rebalance | Storage-engine-specific compaction |
| HBase | Region recovery/WAL replay | Region balancing/movement | HFile major/minor compaction |
| DynamoDB | Service-managed durability/replication | Service-managed partition placement; GSI backfill | No manual compaction exposed |
| Cosmos DB | Service-managed recovery/replication | Physical splits/throughput; feed lease balancing | Managed index/storage maintenance |
| Firestore | Managed recovery/restore | Managed partitioning, index building | No manual LSM compaction exposed |
| Neo4j | Store copy/cluster catch-up/recovery | Cluster topology / member roles | Engine storage/index/checkpoint maintenance |

This is a **conceptual comparison**, not a claim that these engines share identical tooling, controls, or guarantees.

## 26. Generic Metric Model for Task Progress

A synthesized status event/record produced by an observability pipeline:

```json
{
  "cluster": "orders-prod",
  "taskType": "SHARD_RELOCATION",
  "taskId": "opaque-task-123",
  "attempt": 2,
  "scope": {
    "sourceNode": "node-a",
    "targetNode": "node-b",
    "shard": "orders-3"
  },
  "state": "RUNNING",
  "phase": "FILE_COPY",
  "startedAt": "2026-11-14T10:00:00Z",
  "lastProgressAt": "2026-11-14T10:12:00Z",
  "completedBytes": 21474836480,
  "totalBytesEstimate": 32212254720,
  "retries": 1,
  "errorCode": null
}
```

**This is an illustrative schema**, not a native Elasticsearch payload. A managed backend may omit `totalBytesEstimate` or `lastProgressAt`.

### 26.1. Required vs. Optional Fields

Operating an identifiable job requires identity, scope, state, and `observedAt`. Progress fields like `completedBytes`/`totalBytes` should only be populated from trustworthy sources.

### 26.2. Using Percentages Safely

If `totalBytesEstimate` is an estimate that can shift, label any percentage as **estimated** and note that it may change over time.

### 26.3. Never Log User Payloads

Metrics and operational logs should hold IDs, hashes, sizes, and counts—never raw documents or PII in monitoring systems.

## 27. Counters, Gauges, and Histograms

| Metric Type | Example | How to Interpret |
|---|---|---|
| Counter | `maintenance_processed_bytes_total` | Cumulative useful work since reset/process start |
| Counter | `maintenance_attempts_total` | Total attempts/retries by type/reason |
| Gauge | `maintenance_active_tasks` | Tasks running at scrape time |
| Gauge | `maintenance_pending_tasks` | Waiting work count |
| Gauge | `maintenance_oldest_pending_seconds` | Age of oldest pending item |
| Gauge | `maintenance_disk_free_bytes` | Storage capacity headroom |
| Histogram | `maintenance_phase_duration_seconds` | Duration distribution per phase |
| Histogram | `nosql_foreground_request_seconds` | User-facing latency impact |

### 27.1. Counter Resets

When a process restarts, counters reset to 0. In Prometheus-style queries, use reset-aware functions like `rate`/`increase` rather than subtracting raw samples and reporting negative throughput.

### 27.2. Gauges Rise and Fall

Pending backlog is not "completed work." It can rise under sustained writes, task splits, or retries.

### 27.3. Never Measure Long-Running Tasks Only on Completion

If a Timer only records once a job finishes, a job stuck for 8 hours produces **zero** new duration samples while hung. Combine gauges, long-task timers, and last-progress age.

### 27.4. Separating `taskId` from Metric Labels

`taskId` has high cardinality. Store `taskId` in logs, traces, or a task metadata store; keep metric labels bounded, such as `taskType`, `phase`, `cluster`, `result`, and `reasonClass`.

## 28. Aggregating Subtasks: Never Average Percentages

Suppose:

```text
Shard A: 90% of 100 GiB
Shard B: 10% of 1 GiB
```

Unweighted mean is `(90 + 10) / 2 = 50%`, whereas weighted by bytes:

\[
\frac{0.9\times100+0.1\times1}{100+1}
=\frac{90.1}{101}\approx89.2\%
\]

### 28.1. Weight Appropriately

When measuring bytes, compute `sum(completedBytes) / sum(totalBytes)`; when completion requires verifying every shard, also report `SUCCEEDED / TOTAL` shards.

### 28.2. Guard Against Double Counting

A shard retried from scratch must not add redundant retried bytes into `uniqueCompletedBytes` silently. Track `bytesTransferredTotal` separately from `uniqueBytesVerified`.

### 28.3. Multi-Phase Weights

File copy at 100% with transaction-log catch-up at 0% cannot be called `"100% done."` If you lack real phase weights, report per-phase status rather than inventing arbitrary 70/20/10 weights.

### 28.4. Parent/Child Lineage

When child shards split or re-move, the task graph shifts and total child count fluctuates; preserve lineage and retry counts to explain the change.

## 29. Measuring Rate and Backlog Slope

Example:

```text
Pending work at T0 = 2,000 units
New work arriving  = 300 units/min
Work completed     = 400 units/min
```

Simple modeled backlog rate of change:

\[
\frac{dB}{dt}\approx 300-400=-100\ \text{units/min}
\]

At constant rates, the backlog drains to 0 in about 20 minutes. Yet if arrival rises, completion drops, or tasks split, the ETA shifts.

### 29.1. Useful Throughput

Track `completedSuccessBytes/s` or verified ranges/s, not just `attemptedBytes/s`.

### 29.2. Retry Overhead Ratio

If 1 TiB was processed while 4 TiB crossed the wire due to retries, high raw bandwidth does not mean fast convergence.

### 29.3. Backlog Size vs. Age

`pending = 100` where the oldest item is 20 seconds old differs vastly from `pending = 100` where the oldest item is 3 days old. Track both count and **oldest age**.

### 29.4. Keep Units Distinct

`30 pending tasks` and `200 GiB pending` are separate dimensions; show both when task sizes vary widely.

## 30. Maintenance SLOs and Safety Margins

Example operational SLO templates:

```text
Repair:
  100% required ranges completed within maintenance window
  No range remains unrepaired beyond agreed coverage age

Rebalance:
  Target placement reached before deploy window closes
  No primary/required replica remains unassigned beyond threshold

Compaction:
  Pending debt remains bounded under steady-state writes
  Foreground API p99 stays within SLO

Index build:
  Index ONLINE within rollout window
  No incorrect query result or unsafe cutover
```

These are **templates** for teams to populate, not universal defaults across systems.

### 30.1. Maintenance SLOs Differ from User SLOs

A job can finish on schedule while blowing through the API error budget. Track both task SLOs and foreground SLOs.

### 30.2. Safety Margin

Never allocate 100% of CPU, disk, or network to maintenance while serving live traffic. Headroom depends on topology, peak load, and failover budgets.

### 30.3. "Zero Backlog Always" Is Often Unrealistic

Compaction under continuous writes constantly generates new tasks. Define **bounded backlog/age and steady-state drain capacity** rather than expecting zero pending work every second.

## 31. Minimum Dashboard for a NoSQL Cluster

A dashboard should let an on-call engineer answer in order:

1. Are any tasks active or failed?
2. Which phase is the highest-priority task in?
3. Is it making **useful progress**?
4. How much work remains and how old is the backlog?
5. How is foreground traffic affected?
6. Are there data safety, quorum, or disk risks?
7. Should we intervene, keep watching, or wait until the next checkpoint?

Suggested layout:

```text
+----------------------------------------------------------+
| Cluster health: DEGRADED  | API p99: 210ms | Error: 0.4% |
+---------------------------+------------------------------+
| Repair active: 2          | Rebalance pending: 7 shards  |
| Compaction pending: 155   | Disk free min: 18%           |
+---------------------------+------------------------------+
| Job table: Task / Phase / Last progress / Retry / Owner   |
+----------------------------------------------------------+
| Useful bytes/s       | Pending work trend | Oldest age    |
+----------------------------------------------------------+
| Node CPU/IO/Network  | Replica health     | Hot partitions|
+----------------------------------------------------------+
| Logs / events / maintenance timeline / runbook links      |
+----------------------------------------------------------+
```

### 31.1. When to Render a Progress Bar

Only when a reliable `total` exists. Label every bar explicitly with **bytes, files, ranges, or jobs**, plus the freshness timestamp.

### 31.2. Never Hide Failures Under One Green Light

A search cluster serving queries cleanly while a replica rebuild failed must still surface degraded redundancy. "Serving traffic" differs from "redundancy restored."

### 31.3. Include Historical Windows

A one-minute snapshot hides that a backlog has climbed steadily for six hours. Display trendlines across 5m, 1h, 24h, or windows matching maintenance cycles.

## 32. Prometheus-Style Queries: Conceptual Examples

Suppose your exporter publishes:

```text
nosql_maintenance_processed_bytes_total
nosql_maintenance_pending_tasks
nosql_maintenance_active_tasks
nosql_maintenance_last_progress_timestamp_seconds
nosql_maintenance_retry_total
nosql_maintenance_oldest_pending_seconds
```

**These names are illustrative conventions defined by a team**, not universal built-in metric names for Cassandra, Elasticsearch, or AWS.

### 32.1. Byte Processing Rate

```promql
sum by (cluster, task_type) (
  rate(nosql_maintenance_processed_bytes_total[5m])
)
```

Requires a cumulative useful-bytes counter with proper reset handling on restarts. If the upstream API only returns per-phase copied bytes (a resetting gauge), do not feed it directly into `rate()` as a monotonic counter.

### 32.2. Backlog

```promql
sum by (cluster, task_type) (
  nosql_maintenance_pending_tasks
)
```

If multiple exporters report the same task, `sum` will double-count. Define clear metric ownership/labels before aggregating.

### 32.3. Oldest Backlog Age

```promql
max by (cluster, task_type) (
  nosql_maintenance_oldest_pending_seconds
)
```

This is only accurate if the exporter knows the true enqueue timestamp rather than using process start time.

### 32.4. Time Since Last Progress

```promql
time() - nosql_maintenance_last_progress_timestamp_seconds
```

Alert only when the task is active in a phase expected to report progress. Inactive or brand-new tasks may lack `last_progress` or set it to zero; handle those states cleanly in alert expressions.

### 32.5. Do Not Mistake Scrape Failure for Zero Backlog

If an exporter goes down, series disappear rather than turning to 0. Maintain separate alerts for target `up`, scrape freshness, and missing series.

## 33. Designing Compound Alerts

A naive rule like `active repair > 0` spams during healthy scheduled repairs.

More meaningful rules:

| Alert Name | Directional Condition | Severity |
|---|---|---|
| `RepairStalled` | `RUNNING` and time since last useful progress exceeds threshold in a progressing phase | Warning/Critical by coverage |
| `RepairFailed` | Terminal `FAILED` + uncovered ranges remain | Critical if safety impacted |
| `RebalanceStalled` | Ownership unmet, retries or age past threshold | Warning/Critical |
| `ShardUnassigned` | Required primary/replica remains unassigned | By availability/redundancy impact |
| `CompactionDebtGrowing` | Pending/debt climbing steadily, insufficient drain capacity | Warning |
| `DiskHeadroomLow` | Free disk below safe margin while job needs temporary space | Critical |
| `MaintenanceHurtingSLO` | Foreground p99/errors breach threshold while job runs | Critical |
| `RetentionRisk` | CDC/repair backlog age approaching safe retention window | Critical |
| `TaskTelemetryMissing` | Active job missing fresh status updates | Warning/Critical |

### 33.1. Use Appropriate `for` Durations

A phase going a few minutes without byte updates can be normal. Never set a universal 30-second threshold for every maintenance job. Tune thresholds by task type, cluster size, and history.

### 33.2. Multi-Signal Alerts Cut False Positives

A stronger rule can combine:

```text
Repair RUNNING
AND last progress > threshold
AND pending work > 0
AND (peer unreachable OR retries rising)
```

Avoid over-constraining conditions to the point where a silently deadlocked job (low CPU, zero retries) slips past undetected.

### 33.3. Alert by Risk, Not Elapsed Time Alone

A slow repair with intact redundancy making steady progress carries lower urgency than a slow repair approaching a tombstone grace or repair-window deadline.

### 33.4. Alert on Terminal Failures

A `FAILED` task needs an owner and remediation path—it must never vanish silently from an active-tasks table.

## 34. Sample Runbook: From Alert to Action

Generic flow:

```text
Alert fired
    |
    v
Verify monitoring freshness
    |
    v
Identify task type, phase, scope, owner
    |
    v
Check source+target progress and data safety
    |
    v
Check user SLO and infrastructure headroom
    |
    +--> Progressing; safety OK
    |         |
    |         v
    |     Continue observe + next check time
    |
    +--> Blocked or failed
              |
              v
       Classify root cause
              |
              +--> capacity
              +--> network/peer
              +--> authorization/config
              +--> data/index integrity
              +--> expected wait/coordination
              |
              v
         Approved intervention
              |
              v
         Verify task + business SLO
              |
              v
         Record incident / follow-up
```

### 34.1. Step 1: Verify Monitoring Freshness

Did the exporter restart? Are timestamps recent? Does control-plane state match data-plane behavior? Is the alert real or stale telemetry?

### 34.2. Step 2: Identify the Job

Record `taskId`, cluster, owner, version, keyspace/index/bucket, source/target nodes, phase, and attempt number. Keep logs from old attempts separate from the current run.

### 34.3. Step 3: Assess Data Safety

Are replicas missing? Is any primary unassigned? Are token ranges uncovered? Is a retention window expiring soon? Prioritize data safety over raw speed.

### 34.4. Step 4: Assess User Impact

Are API p99, error rate, timeouts, throttling, or queuing burning error budget? A maintenance job may need to be throttled down rather than rushed.

### 34.5. Step 5: Approved Intervention

Throttling, resuming, canceling, restarting, node replacement, adding capacity, rerouting rebalance, or rebuilding all carry risk. Follow version-appropriate runbooks and authorization rules—**never react reflexively just because a percentage bar paused**.

### 34.6. Step 6: Acceptance Verification

Verify cluster health, data placement, repair coverage, backlog slope, foreground SLOs, and clean logs.

## 35. Java: Shared Task Status Model

A Java monitoring service can normalize vendor API payloads into a typed model:

```java
import java.time.Instant;
import java.util.OptionalLong;

public record MaintenanceSnapshot(
        String cluster,
        String taskType,
        String taskId,
        String attemptId,
        String phase,
        State state,
        Instant observedAt,
        Instant lastProgressAt,
        long completedWorkUnits,
        OptionalLong estimatedTotalWorkUnits,
        String workUnit,
        long pendingTasks,
        long retryCount,
        String sourceNode,
        String targetNode
) {
    public enum State {
        QUEUED,
        RUNNING,
        PAUSED,
        RETRYING,
        SUCCEEDED,
        FAILED,
        CANCELED,
        UNKNOWN
    }

    public boolean hasKnownTotal() {
        return estimatedTotalWorkUnits.isPresent()
                && estimatedTotalWorkUnits.getAsLong() > 0;
    }
}
```

### 35.1. Why `OptionalLong`?

Some APIs do not report total work. Using `-1` or `0` and rendering 0% misleads operators. `UNKNOWN` carries distinct semantics.

### 35.2. `lastProgressAt` May Be Absent

If the source API lacks a progress timestamp, do not fabricate it from `observedAt`. Leave it optional or track progress deltas across consecutive polls with an explicit confidence caveat.

### 35.3. Never Force Every Task into One Unit

`workUnit` should state `bytes`, `ranges`, `shards`, or `files`. Render `N/A` in the UI instead of dividing `bytes / shards`.

### 35.4. Track Attempt Lineage

A retried task may receive a brand-new ID; without tracking lineage, dashboards make it look as if the old job succeeded and a separate job appeared.

## 36. Java: Read-Only Status Adapter (Never Trigger Repairs)

Adapter design:

```java
import java.util.List;

public interface MaintenanceStatusReader {
    List<MaintenanceSnapshot> readCurrentSnapshots()
            throws MonitoringException;

    class MonitoringException extends RuntimeException {
        public MonitoringException(
                String message,
                Throwable cause
        ) {
            super(message, cause);
        }
    }
}
```

Implementations:

```text
CassandraStatusReader:
  JMX/metrics/nodetool-compatible read endpoint

ElasticsearchStatusReader:
  read-only cluster health/recovery/tasks APIs

RedisStatusReader:
  CLUSTER INFO / INFO persistence / replication

ManagedNoSqlStatusReader:
  vendor Describe/Get operation status API
```

### 36.1. Separate Mutation from Observation

Readers only hold read permissions. They **never invoke** `nodetool repair`, `force-merge`, `CLUSTER SETSLOT`, or cancel/restart commands.

### 36.2. Polling Can Overload Control Planes

Configure reasonable poll intervals, timeouts, exponential backoff, and rate limits. Never hammer heavy admin APIs hundreds of times per second seeking millisecond progress accuracy.

### 36.3. Missing Snapshot Means Unknown

If a status poll times out, never emit `pending=0, succeeded=true`. Preserve last-known state with `observedAt` and flag telemetry as stale.

### 36.4. Synchronizing Multi-Endpoint Snapshots

If endpoints return data sampled at slightly different moments, record collection timestamps/windows. Seeing 90% from a task endpoint alongside 0 pending on another endpoint can simply be sampling skew.

## 37. Java Micrometer: Exporting Dashboard Gauges

A monitoring adapter using `MeterRegistry` and gauges scoped per cluster/task type:

```java
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class MaintenanceTelemetry {

    private final AtomicLong activeTasks = new AtomicLong();
    private final AtomicLong pendingTasks = new AtomicLong();
    private final AtomicLong oldestPendingSeconds =
            new AtomicLong();

    public MaintenanceTelemetry(
            MeterRegistry registry,
            String cluster,
            String taskType
    ) {
        Gauge.builder(
                "nosql.maintenance.active.tasks",
                activeTasks,
                AtomicLong::doubleValue
        ).tag("cluster", cluster)
         .tag("task_type", taskType)
         .register(registry);

        Gauge.builder(
                "nosql.maintenance.pending.tasks",
                pendingTasks,
                AtomicLong::doubleValue
        ).tag("cluster", cluster)
         .tag("task_type", taskType)
         .register(registry);

        Gauge.builder(
                "nosql.maintenance.oldest.pending.seconds",
                oldestPendingSeconds,
                AtomicLong::doubleValue
        ).tag("cluster", cluster)
         .tag("task_type", taskType)
         .register(registry);
    }

    public void update(
            long active,
            long pending,
            long oldestAgeSec
    ) {
        activeTasks.set(active);
        pendingTasks.set(pending);
        oldestPendingSeconds.set(oldestAgeSec);
    }
}
```

### 37.1. Do Not Assume This Is a Native Exporter

This code simply exposes **data fetched by `MaintenanceStatusReader`** as gauges; it does not directly connect to Cassandra/Redis/Elasticsearch. You still need the real adapter, auth, and semantic mapping.

### 37.2. Strong References for `AtomicLong` Gauges

Keep state objects alive for the registry lifecycle so gauges do not vanish on GC. Never register new meters labeled by `taskId` per task and cause unbounded cardinality growth.

### 37.3. Collectors Must Honor Error States

When a poll fails, export `probe_success=0` alongside the last-success timestamp instead of zeroing gauges and tricking dashboards into showing `"backlog cleared."`

### 37.4. Foreground Histograms

Also publish foreground request p50/p95/p99 and error rates via Timers/histograms to correlate maintenance against user impact.

## 38. Java `LongTaskTimer` for Application-Managed Work

If a Java service **runs its own** reindex, backfill, or cleanup jobs, Micrometer's `LongTaskTimer` tracks still-active tasks:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;

public final class RebuildJob {
    private final LongTaskTimer timer;

    public RebuildJob(MeterRegistry registry) {
        this.timer = LongTaskTimer.builder(
                "nosql.application.rebuild.duration"
        ).tag("task_type", "search_backfill")
         .register(registry);
    }

    public void run() {
        LongTaskTimer.Sample sample = timer.start();
        try {
            performRebuild();
        } finally {
            sample.stop();
        }
    }

    private void performRebuild() {
        // Application-specific implementation.
        // Requires checkpoints/recovery if the job must be durable.
    }
}
```

### 38.1. When Is This Useful?

A standard `Timer` records duration **only after completion**; `LongTaskTimer` exposes active task count and current elapsed duration while running.

### 38.2. It Does Not Prove Forward Progress

A job active for 5 hours might be working steadily or deadlocked; you still need completed units, last-progress timestamps, and backlog depth.

### 38.3. Do Not Use It Blindly for Remote Engine Work

If Elasticsearch relocates a shard internally, starting a `LongTaskTimer` in a Java poller does not faithfully mirror engine lifecycle. Read the vendor's task status instead.

## 39. What Logs, Events, and Traces Connect

Metrics provide the big picture; logs and traces diagnose individual jobs.

Illustrative event log:

```json
{
  "time": "2026-11-14T11:30:00Z",
  "level": "WARN",
  "cluster": "orders-prod",
  "taskType": "REBALANCE",
  "taskId": "rb-107",
  "attempt": 3,
  "phase": "STREAMING",
  "sourceNode": "node-a",
  "targetNode": "node-c",
  "progressBytes": 21474836480,
  "reasonCode": "PEER_TIMEOUT",
  "retryAfterSeconds": 30
}
```

### 39.1. Never Log Raw Records

Do not write customer names, credentials, or record payloads into maintenance logs. Node and shard identifiers can also be infrastructure-sensitive; enforce access controls.

### 39.2. Correlation IDs

Use a stable `taskId` to join logs across coordinator, source, target, and downstream components. If retries spawn new IDs, store parent/attempt mappings.

### 39.3. Tracing

Sample trace shape:

```text
RebalanceJob
  |
  +-- PlanRanges
  +-- StreamToNodeC
  |     +-- WaitForNetwork
  |     +-- VerifyChecksum
  +-- CommitOwnership
  +-- CleanupOldRange
```

This is conceptual; some engines do not emit fine-grained spans. Orchestration layers can synthesize phase spans from reliable phase events.

### 39.4. Sampling

A multi-hour repair emits vast event volumes. Log all lifecycle transitions, retries, and errors completely, while sampling per-chunk traces to avoid telemetry overhead slowing the system.

## 40. Controlling Telemetry Scope and Time Granularity

### 40.1. By Node

Repair or compaction on `node-a` may stall while cluster averages look fine. Keep per-node breakdown for bottlenecks.

### 40.2. By Table/Index/Collection

Compaction debt may concentrate in one tombstone-heavy table; index builds may lag on one collection alone.

### 40.3. By Partition/Shard/vBucket

One oversized shard can dictate the entire ETA; cluster totals hide hot spots.

### 40.4. By Phase/Attempt

Never merge multiple restarts into one attempt duration if you need to measure retry cost.

### 40.5. By Time Window

5-minute rates, 1-hour rates, and cumulative totals complement one another—none replaces the rest.

### 40.6. Cardinality

Never push unbounded `taskId`, `keyRange`, or `customerId` values into Prometheus labels. Keep high-cardinality details in logs or a task metadata store while aggregating metrics over bounded dimensions.

## 41. Before Maintenance: Safety Preparation

A solid plan is documented **before clicking run**:

- Objective: which scope needs repair, why rebalance, and is forced compaction truly necessary?
- Scope: clusters, regions, nodes, tables, token ranges, indexes.
- Prerequisites: cluster health, replica redundancy, backups, and tested recovery paths.
- Capacity: free disk and temporary space, network, CPU, IO headroom.
- Schedule: maintenance window and peak traffic avoidance.
- Dependencies: backups, CDC, index builds, concurrent repairs, failovers.
- Foreground load and error budgets.
- Permitted throttling/concurrency settings.
- Pause/abort triggers and procedures per runbook.
- Dashboards, alerts, and logs verified operational.
- Ownership, escalation paths, and stakeholder communication.
- Post-completion data and topology verification steps.
- Mid-flight failure contingency plan.

### 41.1. Not Just "Current Free Disk"

Compaction may require extra temporary space before deleting old files. A replica rebuild may need full dataset size plus logs. Size headroom for peak temporary disk demand per engine.

### 41.2. Backup Success Does Not Prove Restore Readiness

An untested backup or one missing decryption keys/credentials can be useless in an emergency. High-risk maintenance requires a verified recovery path.

### 41.3. Avoid Triggering Competing Heavy Jobs Arbitrarily

Compaction, repair, snapshots, and rebalancing compete for disk and network. Coordinate schedules and I/O budgets.

## 42. Case Study A: Cassandra Repair Progressing While Service Slows

**Context:** 6-node Cassandra cluster with configured replication factor; repair has streamed 400 GiB, yet API read p99 jumped from 30 ms to 250 ms.

Observations:

```text
Repair streams:      progressing
Disk IO utilization: 95%
Compaction pending:  rising
Foreground p99:      250ms
Read timeouts:       increasing
```

### 42.1. Diagnosis

Repair is not stuck. The issue is **resource contention**, likely overlapping with compaction. Speeding up repair further would worsen foreground SLO violations.

### 42.2. Candidate Actions

- Inspect streaming/repair concurrency limits per version.
- Shift remaining work into an off-peak maintenance window.
- Throttle concurrency per runbook.
- Ensure repair coverage still completes within the safety window.
- Check disk IOPS and consider capacity expansion if warranted.

### 42.3. What Must Be Verified

API p99 and errors drop, repair backlog remains on track to finish cleanly, and no ranges are missed—do not just report `"repair running fast at 100 MiB/s."`

## 43. Case Study B: Continuously Growing Compaction Queue

**Context:** A Cassandra/RocksDB-style store taking 30,000 writes/s sees pending compactions rise from 40 to 800 over two hours.

Observations:

```text
Write ingress:          30k ops/s
Compaction bytes/s:     fluctuating
Pending tasks:          40 -> 800
Disk free:              20% -> 12%
Read p99:               30ms -> 140ms
```

### 43.1. Meaning

Compaction capacity is likely falling behind writes, though task sizes, compaction strategy, flushes, skew, tombstones, and disk throughput must all be inspected. `pending count` alone is not diagnostic.

### 43.2. Never Force Pending to Zero Instantly

Uncapping compaction concurrency can saturate disk and cause write stalls. Balance useful drain throughput, I/O headroom, and foreground SLOs.

### 43.3. Distinguish Short Spikes from Structural Debt

A brief burst settles once ingest drops; steady multi-hour growth under flat input signals the need to tune capacity or compaction strategy.

### 43.4. Verification

Backlog stabilizes within bounds, free disk stops shrinking, and foreground p99 returns to target. If growth persists after scaling, check key skew or write amplification.

## 44. Case Study C: Rebalance Stalled on One Large Shard

**Context:** Elasticsearch needs to relocate 30 shards; 29 are `STARTED`, while one 500 GiB shard remains in recovery.

Dashboard:

```text
Shards completed: 29 / 30
Bytes copied:     70% total
Last progress:    18 min ago
Target disk free: 8%
Recovery retries: 4
```

### 44.1. Why 29/30 Does Not Mean 96.7% of Bytes

That final shard holds a disproportionate share of bytes. Always track **bytes** and phase, never unweighted shard ratios.

### 44.2. Risk

Low free disk on the target node can halt relocation or trigger allocation-decider rejections. Traffic may look okay, yet target redundancy remains unmet.

### 44.3. Investigation

Check recovery stage, allocation explain, node disk watermarks, recovery throttling, network errors, and replica health to see why `lastProgress` froze.

### 44.4. Never Override Policies Recklessly

Forcing allocation overrides can place data onto nodes lacking disk space or fault isolation. Follow topology rules and runbooks.

## 45. Case Study D: Redis Cluster Slot Migration with Rising Redirects

A Redis Cluster is migrating many hash slots.

```text
Slots moving:        600
Keys transferred:    increasing
MOVED/ASK redirects: increasing
Client p99:          8ms -> 65ms
Target memory:       91%
```

### 45.1. Explanation

Key transfers and routing updates trigger redirects, extra round trips, and contention. Target memory approaching its cap creates eviction or OOM risk depending on policy.

### 45.2. Do Not Watch Completed Slots Alone

Individual slots can hold huge key counts or hot keys. Track keys/bytes and command latency alongside slot ownership.

### 45.3. Client Compatibility

Cluster-aware clients must handle `MOVED`/`ASK` per protocol. A Java client failing to refresh topology properly can time out even while server migration is healthy.

### 45.4. Post-Migration Checks

Verify full slot coverage, zero lingering importing/migrating states, replica health, memory balance, and p99—not just CLI exit status.

## 46. Case Study E: GSI Backfill in DynamoDB

An application creates a new GSI for a new query pattern:

```text
TABLE Orders
  new GSI CustomerOrders
  state: CREATING/BACKFILLING (vendor semantics)
```

### 46.1. Important Metrics

- Index status and backfilling state.
- Base table and GSI write capacity/throttling.
- Backfill-related errors exposed by vendor APIs/metrics.
- Base table write p99/throughput during backfill.
- Query readiness on the new index.
- Data/index parity after becoming `ACTIVE`.

### 46.2. Never Invent an ETA Without a Exposed Total

`"GSI has run for 2 hours"` does not mean 50% complete. Show official progress only if exposed.

### 46.3. Safe Rollout

Do not switch production reads onto a GSI before it reaches `ACTIVE` and passes verification; GSIs also have eventual-consistency semantics that must align with application contracts.

### 46.4. Cost Impact

GSI backfills and ongoing index writes increase consumed write capacity and storage. Evaluate query gains against ongoing write cost.

## 47. Case Study F: MongoDB Chunk Rebalance Does Not Shrink Source Disk Usage

**Context:** Control plane reports range migration complete, yet source shard disk usage has barely dropped.

### 47.1. Possible Explanations

- Range deletion/cleanup runs asynchronously after metadata handoff.
- WiredTiger/filesystem allocations retain freed blocks internally rather than returning them immediately to the OS.
- Concurrent new writes landed on the shard.
- Orphaned/cleanup backlog remains on replicas.
- Filesystem usage gauges differ from logical dataset size.

### 47.2. Never Declare Migration Failed from Disk Size Alone

Check ownership, range placement, cleanup status/logs, and logical data size alongside engine/version-specific disk reclamation mechanics.

### 47.3. What Never to Do

Never delete storage-engine files or shard data manually to "reclaim space fast" outside an official runbook—that risks severe corruption.

### 47.4. Acceptance Checks

Verify routing/ownership, confirm queries see complete un-duplicated data, confirm cleanup progression, ensure safe disk headroom, and verify steady p99.

## 48. `SUCCEEDED` Status vs. Actual Data Correctness

A `SUCCEEDED` status from orchestration proves only that **the task manager believes its dispatched steps finished**.

### 48.1. Repair

- Was the full requested scope processed?
- Were any hosts or ranges skipped?
- Did repair history metadata update properly?
- Do stale replicas still need targeted repair?
- Are tombstone/retention risks resolved?

### 48.2. Rebalance

- Is ownership metadata valid?
- Are all required primaries and replicas assigned?
- Are there routing/keyspace gaps?
- Can new nodes sustain real traffic?
- Have client drivers picked up the updated topology?

### 48.3. Compaction

- Did backlog return within steady bounds?
- Did read amplification and tombstone scanning drop?
- Is free disk stable?
- Do query p99 and timeouts meet SLO?
- Are there any corrupted SSTables/segments or unresolved errors?

### 48.4. Restore / Index Build

- Sampled data parity/correctness check.
- Read/write access verified.
- Index query plans confirmed valid.
- Zero remaining replay lag or pending verification.
- Fresh post-change backup taken if policy requires.

**Every terminal state must tie back to observable acceptance criteria.**

## 49. Testing Observability Before Real Incidents Happen

An untested dashboard often fails at the exact moment an incident strikes.

### Test 1 — Long-Running Task

Run a staging task with a long phase; confirm the dashboard displays active elapsed duration, last heartbeat, and progress—not only post-completion duration.

### Test 2 — Unknown Total

Simulate a source returning unknown total; confirm UI displays `N/A/unknown` instead of forcing 0% or 100%.

### Test 3 — Growing Total Work

Increase total from 100 to 150 as new work appears; confirm charts explain the denominator change instead of falsely implying lost progress.

### Test 4 — Retries

Have a worker process the same chunk three times; raw transferred bytes may triple, while unique verified work increments only once.

### Test 5 — Worker Crashes After Reporting Progress

Stop heartbeats so last-progress age climbs while a stale snapshot still says `RUNNING`; verify alerts catch stale telemetry.

### Test 6 — Exporter Down

Stop the exporter so series disappear; confirm the system fires a monitoring-unavailable alert rather than showing `backlog = 0`.

### Test 7 — Network Partition

Block peer connectivity during repair/catch-up; confirm dashboards separate `peer unreachable` from `"0% progress."`

### Test 8 — Disk Full

Block compaction/rebalance due to full disk; confirm alerts tie disk headroom, task state, and foreground errors together.

### Test 9 — Foreground Latency Regression

Task advances steadily while API p99 breaches SLO; confirm user impact and throttling guidance surface clearly.

### Test 10 — Reported Success with Invalid Placement

Task reports `SUCCEEDED` while a required shard stays unassigned; post-check verification must refuse to mark healthy.

### Test 11 — Stale Event

Deliver an out-of-order retry callback from an older attempt after completion; ensure state machines do not regress `SUCCEEDED` back to `RUNNING`.

### Test 12 — High-Cardinality Task IDs

Create thousands of tasks; verify metrics backends do not suffer cardinality explosions from per-UUID labels.

### Test 13 — Clock Skew

Skew source timestamps; verify monitoring tracks timestamp provenance and never treats negative elapsed deltas as progress.

### Test 14 — Opaque Managed Progress

Vendor Describe API only returns `CREATING`/`ACTIVE`; confirm dashboards do not invent synthetic percentages.

### Test 15 — Node Restart

Reset counters on restart; confirm `rate`/`increase` never report negative speed and last-known task ownership refreshes cleanly.

### Test 16 — Source/Target Disagreement

Source reports 100 GiB sent while target shows 80 GiB received; confirm dashboards do not declare completion from the source sent counter alone.

### Test 17 — LSM Background Compaction

Pending count fluctuates continuously; confirm alerts evaluate trend/oldest age instead of demanding zero pending every minute.

### Test 18 — Maintenance Window Ends

Work remains incomplete at window end; ensure clear ownership/escalation and runbook decision to continue or pause cleanly rather than marking complete.

## 50. Common Misconceptions That Cause Incidents

**"The task is `RUNNING`, so it's making progress."** Not necessarily; it may be deadlocked or looping on retries.

**"No task is `RUNNING`, so it must be done."** It may have `FAILED`, been `CANCELED`, or lost telemetry.

**"Repair only fixes corrupted data."** In anti-entropy engines, repair is routine replica synchronization.

**"Rebalance is done once bytes finish copying."** Metadata commit, catch-up, and cleanup still remain.

**"Compaction finished means the database is backed up."** Completely unrelated.

**"Higher compaction concurrency is always better."** It can starve foreground I/O and cause write stalls.

**"`pending=0` after exporter crash means the queue drained."** No; metrics may simply be stale or missing.

**"10 shards equals 10 GiB."** No; shard sizes vary heavily.

**"90% complete guarantees 10% time remaining."** No; phases, retries, and throughput change.

**"High network bytes/s proves repair is converging."** It could just be retransmitting the same ranges.

**"One scrape showing zero delta proves a stall."** No; examine history and current phase.

**"Cassandra `nodetool repair` is a read-only status check."** No; it launches a heavy state-changing job.

**"Elasticsearch `yellow` always means data loss."** Usually replicas are unassigned, though redundancy must be checked.

**"MongoDB WiredTiger works like Cassandra LSM compaction."** No; they use different storage architectures.

**"Redis Cluster moving 50% of slots means 50% of bytes moved."** False.

**"Managed DynamoDB must expose internal compaction %."** False; internal engine mechanics stay opaque.

**"Couchbase rebalance at 100% guarantees uniform QPS."** No; hot keys can still skew load.

**"GSI `ACTIVE` gives strongly consistent reads."** No; respect GSI consistency contracts.

**"Watching cluster-average CPU is enough."** No; one hot shard can bottleneck the workload.

**"Once index build completes, foreground SLO tracking is no longer needed."** Write amplification can stay permanently higher.

**"Putting every task ID in a metric label is harmless."** No; time-series cardinality explodes rapidly.

**"Logs alone replace last-progress metrics."** Raw logs make trend and conditional stall detection harder.

**"One `SUCCEEDED` task guarantees all data is correct."** Scope and post-verification are still required.

**"You can safely force-cancel or restart any stuck job."** Safety depends on engine, version, and phase.

**"Slow maintenance lets us relax durability temporarily."** Not unless business contracts explicitly allow it.

## 51. Practice Exercises

### Exercise 1 — Identifying the Task

A Cassandra node compares ranges and streams divergent data with replicas.

**Question:** Is this repair, rebalance, or compaction?

**Hint:** Anti-entropy repair.

### Exercise 2 — Distinguishing Compaction

Multiple SSTables merge to lower read amplification.

**Question:** Is this a backup?

**Hint:** No; compaction differs from both backups and replica repair.

### Exercise 3 — Rebalance

Elasticsearch is relocating shards onto a new node.

**Question:** What else must you monitor besides bytes copied?

**Hint:** Shard state/ownership, retries, disk/cluster health, and foreground SLOs.

### Exercise 4 — Progress Without a Total

A managed task returns only `RUNNING`.

**Question:** Should you show 50% because half the maintenance window has elapsed?

**Hint:** No; total is unknown.

### Exercise 5 — Computing Percentage

A snapshot copy finished 600 GiB out of 800 GiB total.

**Question:** Progress by bytes?

**Hint:** 75%, excluding verification and log catch-up.

### Exercise 6 — ETA

120 GiB remaining at a useful rate of 60 MiB/s.

**Question:** Approximate ETA for the copy phase?

**Hint:** 2,048 seconds, roughly 34 minutes assuming steady rate.

### Exercise 7 — Wrong Rate

NIC throughput is 200 MiB/s, of which 150 MiB/s is retry traffic.

**Question:** Should you use 200 MiB/s to compute the useful-work ETA?

**Hint:** No; use useful progress rate only.

### Exercise 8 — Averaging Percentages

Shard A is 90% of 100 GiB; Shard B is 10% of 1 GiB.

**Question:** Approximate byte-weighted progress?

**Hint:** About 89.2%, not 50%.

### Exercise 9 — Growing Total Work

Pending compactions climbed from 10 to 15 even though 5 tasks finished.

**Question:** Are workers doing nothing?

**Hint:** No; new work is arriving faster than completion rate.

### Exercise 10 — Stall

Repair is `RUNNING` with a 2-second-old heartbeat, yet verified ranges have not grown in 45 minutes.

**Question:** Can you declare it healthy from heartbeats alone?

**Hint:** No; inspect phase, retries, and blocked peers.

### Exercise 11 — Cassandra Observability

You want to inspect active streaming sessions and compaction backlog.

**Question:** Which read-only commands help?

**Hint:** `nodetool netstats` and `nodetool compactionstats` per version.

### Exercise 12 — Cassandra Safety

An engineer runs `nodetool repair` just to "check progress."

**Question:** What went wrong?

**Hint:** It launches an actual repair job rather than acting as a read-only check.

### Exercise 13 — Cassandra Tombstones

Someone wants to purge tombstones immediately to save disk while replicas remain offline.

**Question:** What is the risk?

**Hint:** Deleted-data resurrection and consistency violations; honor repair and grace semantics.

### Exercise 14 — Elasticsearch Health

The cluster is `yellow` with one unassigned replica.

**Question:** Is a primary definitely lost?

**Hint:** No; `yellow` normally means primaries are assigned while replicas remain unassigned.

### Exercise 15 — Recovery Progress

Elasticsearch file copy hit 100%, yet the shard remains `INITIALIZING`.

**Question:** Is that definitely an error?

**Hint:** Not yet; transaction-log replay or finalization may still be running.

### Exercise 16 — Redis Slots

8,192 of 16,384 slots have migrated.

**Question:** Can you conclude 50% of traffic moved?

**Hint:** No; hot keys and byte sizes vary across slots.

### Exercise 17 — Redis Persistence

`aof_rewrite_in_progress=1`.

**Question:** Does that mean slot rebalancing is underway?

**Hint:** No; AOF rewrite is a separate persistence task.

### Exercise 18 — MongoDB Range Migration

Chunk ownership switched, yet source shard disk usage has not shrunk.

**Question:** Did the migration necessarily fail?

**Hint:** No; asynchronous range cleanup and storage space reclamation can lag.

### Exercise 19 — MongoDB Index Build

100% of documents scanned, yet the index is not usable yet.

**Question:** What step remains?

**Hint:** Commit/finalize/index state transition per engine and version.

### Exercise 20 — DynamoDB GSI

`IndexStatus=CREATING` with no percentage exposed.

**Question:** What should the dashboard display?

**Hint:** Current status, elapsed time, throttling/capacity metrics, and `ETA: unknown`.

### Exercise 21 — Cosmos DB

API p99 spikes alongside 429 errors; the team blames a failed physical partition split.

**Question:** Is there enough evidence?

**Hint:** No; hot partition keys or capacity throttling can produce the same signals.

### Exercise 22 — Couchbase vBuckets

All vBuckets migrated evenly, yet one tenant stays slow.

**Question:** What should you check?

**Hint:** Hot keys/workload skew and index/service resource pressure.

### Exercise 23 — HBase

Region splits increased region counts while the compaction queue remains high.

**Question:** Are those the same type of job?

**Hint:** No; region splitting/balancing is distinct from HFile compaction.

### Exercise 24 — Missing Metrics

The exporter stopped scraping 20 minutes ago; dashboard queries show zero active tasks.

**Question:** Can you conclude maintenance finished?

**Hint:** No; alert on telemetry freshness and target health.

### Exercise 25 — Counter Resets

A task byte counter drops from 100 GiB to 0 after a process restart.

**Question:** Is processing speed negative?

**Hint:** No; counter reset—use reset-aware `rate`/`increase`.

### Exercise 26 — Long Task Timer

A Java rebuild job has been stuck for 4 hours, so the completion `Timer` has zero samples.

**Question:** Which metrics should you use?

**Hint:** `LongTaskTimer`/active duration paired with last-progress and backlog metrics.

### Exercise 27 — Cardinality

Every repair receives a new UUID, and an engineer adds that UUID as a Prometheus label.

**Question:** What is the problem?

**Hint:** Time-series cardinality explosion; keep UUIDs in logs or a task metadata store.

### Exercise 28 — Repair Scope

Repairing one table on one node succeeded.

**Question:** Does that prove the entire keyspace/cluster is repaired?

**Hint:** No; verify full coverage.

### Exercise 29 — Foreground SLO

Compaction backlog dropped sharply while API write p99 jumped 4x.

**Question:** Should you raise compaction concurrency further?

**Hint:** Not purely to shrink backlog; evaluate resource contention and SLO guardrails.

### Exercise 30 — Designing a Unified Dashboard

A platform runs Cassandra for events, Elasticsearch for search, Redis Cluster for cache, and DynamoDB for inventory.

**Requirement:** Design per-system task states, progress units, alerts, foreground SLO panels, read-only monitoring APIs/commands, intervention runbooks, and post-checks.

**Hint:** Cassandra repair/compaction by ranges+bytes, Elasticsearch shard recovery, Redis slot/key migration, DynamoDB GSI/managed operations—without collapsing heterogeneous percentages into one global bar.

### Exercise 31 — After a `SUCCEEDED` Task

Rebalance reports `SUCCEEDED`, yet a required replica remains unassigned.

**Question:** Can the incident be closed?

**Hint:** No; verification and availability targets are unmet.

### Exercise 32 — Never Promising False ETAs

A restore job lacks a known total while throughput swings wildly.

**Question:** What should be displayed?

**Hint:** Current phase, elapsed duration, completed work metrics where valid, and `ETA: unknown` with explanation.

## 52. Operational Checklist

- [ ] Distinguished repair, rebalance, compaction, restore, recovery, and index builds.
- [ ] Verified exact engine/version and supported maintenance telemetry.
- [ ] Captured source/target, scope, parent/subtasks, owner, and attempt ID.
- [ ] Tracked explicit state and phase rather than a single boolean `running`.
- [ ] Recorded `lastHeartbeatAt`, `lastProgressAt`, elapsed duration, and backlog age.
- [ ] Instrumented useful progress counters and backlogs in accurate units.
- [ ] Calculated percentages only when backed by a reliable denominator.
- [ ] Scoped ETAs to specific phases with stated assumptions.
- [ ] Avoided unweighted averaging of child percentages across unequal sizes.
- [ ] Provided per-node, per-table/index, and per-partition/shard breakdowns.
- [ ] Separated copied bytes, verified bytes, and retried bytes.
- [ ] Accounted for tasks whose backlog or denominator shifts dynamically.
- [ ] Distinguished read-only inspection commands from state-mutating commands.
- [ ] Prohibited triggering repair/rebalance/force-merge as a "health check."
- [ ] Tracked CPU, free disk, IOPS, network, and pool/queue saturation.
- [ ] Enforced foreground p95/p99, error rate, and goodput guardrails.
- [ ] Checked quorum, replicas, shards, ownership, and data safety invariants.
- [ ] Never treated missing telemetry as task completion.
- [ ] Alerted on phase-aware stalls sustained across multiple samples.
- [ ] Alerted on failed terminal states with named owners/escalation paths.
- [ ] Alerted on disk headroom and retention deadlines.
- [ ] Maintained repair coverage history and maintenance schedules.
- [ ] Documented runbooks for unreachable peers, network, disk, auth, and throttling.
- [ ] Prepared backup/restore rollback plans before risky operations.
- [ ] Evaluated competing background tasks and shared I/O budgets.
- [ ] Kept metric label cardinality bounded, leaving task IDs in logs.
- [ ] Built engine-specific dashboards instead of forcing one `repairPercent` everywhere.
- [ ] Displayed `unknown` when managed NoSQL engines hide internal progress percentages.
- [ ] Tested retries, restarts, stale metrics, counter resets, and post-verification.
- [ ] Practiced node failover and compaction pressure scenarios in staging.
- [ ] Defined concrete acceptance criteria beyond `SUCCEEDED`.
- [ ] Maintained incident timelines, artifacts, and post-incident lessons.

## 53. Summary

Repair, rebalance, and compaction are all critical background processes, yet they pursue **different goals**:

- **Repair** converges and heals diverged replicas or ranges, classically in Cassandra. Track coverage, validation, streaming, failed ranges, and safety constraints.
- **Rebalance** shifts data or ownership across nodes, shards, slots, or vBuckets. Track sources/targets, phases, bytes or partitions moved, placement integrity, and post-handoff serving health.
- **Compaction** reorganizes storage files, reduces read amplification, and reclaims tombstones per policy. It is typically a continuously fed backlog; monitor pending age, byte rates, disk headroom, and p99 impact rather than chasing `"100% complete."`
- **Equivalent operations** vary by engine—shard recovery, replica initial sync, index backfill, GSI builds, restores, DCP catch-up, or managed partition splits; never force every database onto a single % repair chart.

Reliable observability always joins **state – useful progress – resources – data safety – user impact**. A slow task is not automatically broken, and a clean percentage bar does not prove data is safe. Intervene only after verifying the phase, telemetry source, root cause, and approved runbook.

**Core Principle:** *Do not ask only "what percent complete is repair/rebalance/compaction?" Ask "which units of work have genuinely been verified, what remains or is stuck, what data risks exist, how are foreground SLOs holding up, and what observable conditions prove the task finished safely?"*
