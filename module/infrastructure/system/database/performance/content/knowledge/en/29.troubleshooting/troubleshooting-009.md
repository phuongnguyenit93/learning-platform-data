# Slow Read Replicas and Fallback Rerouting Overloading the Primary

## Why Can a Slow Replica Overload the Primary?

Many database architectures use read replicas to distribute read queries, offload the primary, and serve reporting workloads. The primary accepts writes, generates transaction logs or WAL, and streams changes to replicas. Each replica receives the logs, applies the changes, and serves reads against its own state.

If a replica applies logs slowly, its data falls behind the primary. A query router or application layer may mark the replica unhealthy, stop sending reads to it, and fail those reads back to the primary. While this preserves read availability in some scenarios, it can ignite a dangerous feedback loop:

1. The replica lags due to read load, log apply load, I/O, or network issues.
2. The router throttles or halts read traffic to the replica.
3. Read queries surge onto the primary.
4. The primary must now serve extra reads on top of all writes.
5. CPU, I/O, cache pressure, connections, and lock contention rise on the primary.
6. Writes slow down and log generation or checkpointing degrades; the replica falls even further behind.
7. The router keeps excluding the replica and pinning traffic onto the primary.

The outcome can degrade both the primary and the replica. This is a **fallback/rerouting overload incident**, not merely an isolated replication lag issue.

In database performance optimization, you must observe replication, read/write load, routing policies, and primary headroom together. Never assume replicas can offload 100% of read traffic permanently under all conditions. The primary always needs reserve capacity for writes, critical transactions, replica recovery, and administrative tasks.

This lesson explains how to separate transport lag from apply lag, diagnose slow replicas, understand stale-read impacts, design bounded routing/fallback policies, shed load when the primary nears saturation, and bring replicas back into rotation safely.

## Primary and Read Replica Model

### Data Change Flow

In a typical replication setup:
- Applications send `INSERT`, `UPDATE`, `DELETE`, or write transactions to the primary.
- The primary generates transaction logs / WAL / binlogs or an equivalent change stream.
- Logs travel across the network to the replica.
- The replica receives and stages the logs.
- A replication receiver/I/O thread or equivalent component persists incoming logs.
- A replication applier/redo thread applies changes to the replica's data state.
- Read queries on the replica see data according to how far logs have been applied and engine consistency rules.

Process names and internals depend on the DBMS. PostgreSQL physical streaming replication uses WAL sender/receiver and the startup/recovery process; MySQL replication uses receiver and applier workers; SQL Server Availability Groups use log transport and redo. Distributed systems may replicate per partition or via consensus.

### Transport Lag vs. Apply Lag

Separate at least two stages:

- **Transport/send lag:** logs generated on the primary have not yet been sent to or fully received by the replica. Causes typically involve network bottlenecks, sender queues, receiver stalls, bandwidth caps, or slow incoming log writes.
- **Apply/replay lag:** logs have reached the replica, yet the replica has not applied them into readable state fast enough. Causes include CPU, I/O, redo/applier throughput, huge transactions, locks, or contention with read workloads.

A replica can receive logs almost instantaneously while replaying them slowly. Increasing network bandwidth will not fix that bottleneck. Conversely, if logs are stuck before reaching the replica, tuning read queries on the replica will not fix the primary cause.

### Flow and Feedback Loop Diagram

~~~mermaid
flowchart TD
    A[Application writes] --> P[Primary]
    P --> L[Transaction log / WAL]
    L --> T[Transfer log over network]
    T --> R[Replica receives log]
    R --> AP[Replica applies log]
    AP --> Q[Replica serves read queries]
    Q --> U[Application reads]

    AP --> H{Replica fresh and healthy enough?}
    H -->|Yes| Q
    H -->|No| RT[Router reduces or stops traffic]
    RT --> F[Fallback reads to primary]
    F --> P
    F --> O[Primary increases CPU, I/O, cache, and connections]
    O --> W[Writes and log processing slow down]
    W --> L
~~~

Fallback preserves read availability when a replica fails policy checks, yet unbounded fallback triggers a feedback loop that overloads the primary. Routing policies must account for primary headroom—not just replica up/down status.

## Types of Lag and How to Measure Them

### Log-Position Lag

One measurement compares the log position produced on the primary against the position received or applied by the replica. In PostgreSQL, inspect WAL LSNs across write, flush, and replay positions. In MySQL, compare source log coordinates or GTID sets against replica state. In SQL Server, monitor log send queues and redo queues.

Log distance reflects remaining bytes/work to transfer or apply, rather than directly equaling seconds of delay. The same volume of log bytes may take a couple seconds to apply under light load yet much longer when the replica is busy or transactions carry heavy redo cost.

### Time-Based Lag

Some systems report estimated delay in seconds:
- MySQL exposes `Seconds_Behind_Source` or version/topology-specific equivalents.
- PostgreSQL can estimate replay delay via timestamps or WAL position comparisons, though interpretation depends on workload and write activity.
- SQL Server exposes queue sizes and send/redo timing metrics via DMVs.

Never rely on a single seconds-behind field as your sole metric. If the primary receives no new writes, timestamps may look stale even when the replica is completely caught up. Large transactions or bursty writes can also skew time-based estimates so they do not reflect row-level staleness accurately.

### Measure Send, Receive, Flush, and Apply Separately

Depending on the engine, track timestamps/positions for:
- Log generated on primary.
- Log sent over network.
- Log received by replica.
- Log durably flushed on replica.
- Log replayed/redone and visible to readers.
- Replica acknowledgment if synchronous mode requires it.

Separating these milestones reveals whether logs stall in the network, replica log writes, or replay. In synchronous topologies, specific milestones also govern when the primary may acknowledge commits.

### Metrics to Monitor

| Category | Metric | Diagnostic question |
|---|---|---|
| Replication | Send queue / receive queue | Are logs backing up before reaching the replica? |
| Replication | Replay/redo/apply queue | Is the replica receiving logs yet applying them slowly? |
| Replication | LSN/GTID/log position gap | Is the log gap widening or shrinking? |
| Replication | Apply throughput, bytes/sec | How much log per second is the replica applying? |
| Replica | CPU, I/O latency, queue depth | Which resource limits apply speed? |
| Replica | Active queries, lock waits | Are read queries contending with appliers? |
| Primary | CPU, I/O, log generation, sessions | Does the primary have headroom for fallback? |
| Router | Traffic per node, retries, fallback count | How much load is shifting to the primary? |
| Application | Read latency, timeouts, stale-read rate | What is the user-facing impact? |
| Network | Throughput, RTT, retransmissions | Is the network throttling replication? |

Watch current values, rates of change, and trends over time windows. A large queue that is shrinking signals recovery; a small queue growing rapidly warns of impending runaway lag.

## Why Do Replicas Fall Behind?

### Read Load Contending with Replication Apply

A replica serves read queries while applying changes. Heavy scans, sorts, hash joins, or aggregations consume CPU, memory, and I/O, starving the applier. Depending on engine and replication mode, long read queries can also pin snapshots or conflict with old-version cleanup.

For instance, a multi-month scan report on a replica can build I/O queues. The applier stalls on I/O, replay lag climbs, and the router ejects the replica. Both reporting and OLTP reads then pile onto the primary.

Distinguish whether:
- The replica slowed down because read queries starved resources.
- The replica slowed down because log apply itself demands heavy CPU/I/O.
- A single huge transaction or DDL blocked apply.
- Query snapshots conflicted with recovery/appliers.

Remedies include capping report concurrency, separating OLAP replicas from OLTP replicas, trimming scan queries, scaling replica hardware, or applying resource-priority controls where supported.

### Large Transactions and Write Bursts

A huge transaction generates massive logs and heavy redo work. A write burst on the primary can emit logs faster than the replica can transfer or apply them.

Common culprits:
- Bulk updates or batch imports.
- Index rebuilds or DDL affecting replication.
- Massive deletes.
- Updating huge row counts in a single transaction.
- Traffic spikes in events or orders.
- Schema changes forcing costly replica work.

Compare log generation rate against send and apply rates. If generation persistently exceeds apply speed, lag grows even with zero reads on the replica. Sizing batches, splitting transactions, rate-limiting writes, or scheduling maintenance smooths bursts while respecting atomicity and business rules.

### Replica CPU or I/O Bottlenecks

If apply throughput is low and replica CPU is saturated, check applier worker counts, redo parallelism, CPU quotas, context switching, and active read queries. If I/O latency is high, inspect data files, log files, temp storage, queue depth, and volume limits.

Adding more applier workers does not always speed up replay. Dependent transactions or updates hitting the same hot rows serialize anyway; extra workers can raise contention. Measure before/after and check real parallelization limits in your engine.

### Network or Replication Configuration

Transport lag can stem from:
- Insufficient network bandwidth.
- High RTT or packet retransmissions.
- Primary sender limited by CPU or I/O.
- Replica receiver writing incoming logs slowly.
- TLS or proxy overhead.
- Replication slots or log retention creating storage pressure.
- Suboptimal sync/async settings or compression overhead.

Inspect log send rates, receive rates, network throughput, RTT, and connection errors. Never switch replication modes or disable durability to mask lag without evaluating data-loss exposure and RPO.

### Long Read Queries and Recovery Conflicts

Some engines cancel queries on standbys/replicas if queries pin snapshots too long and conflict with applying changes or vacuuming dead rows. PostgreSQL hot standbys report recovery conflicts; SQL Server readable secondaries and other engines follow their own rules.

Extending grace periods or delaying recovery reduces query cancellations at the cost of higher replication lag. This is a direct trade-off between freshness and long-query completion. Enforce strict limits and isolate heavy workloads appropriately.

## Why Does Fallback Overload the Primary?

### Loss of Reserve Read Capacity

Suppose a topology has one primary and two read replicas. Normally each replica serves 35% of reads while the primary handles 30% of reads plus all writes. If one replica drops out, its reads shift to the surviving replica and primary. If both drop out, 100% of reads land on the primary.

The primary already carries:
- Write transactions and log generation.
- Index maintenance and constraint enforcement.
- Checkpoints, vacuum/cleanup, and background tasks.
- Critical reads that cannot go to replicas.
- Replication senders and admin tasks.

Therefore, primary capacity cannot simply absorb total replica read capacity by default.

### Queuing and Non-Linear Latency Growth

As resource utilization nears 100%, wait times shoot up non-linearly. A primary at 70% CPU may look comfortable, yet adding fallback reads, cache misses, I/O, and lock contention pushes utilization out of the safe zone. Queues build, latency jumps, and connections stay checked out longer—filling application pools, sparking retries, and piling even more load onto the primary.

Do not check CPU alone. The primary can saturate on:
- IOPS or storage throughput.
- Log flush latency.
- Buffer/cache and memory bandwidth.
- Connection/session limits.
- Lock/latch contention.
- Temp storage.
- Network egress.
- Replication senders.

### Retry Storms and Flapping Reroutes

If the router marks a replica unhealthy from a single failed probe or an overly tight lag threshold, it flaps the replica in and out of service. Failed or timed-out requests retry onto the primary, multiplying query counts. Long queries still running on the replica continue burning resources while the app retries them on the primary unless cancellation propagates cleanly.

You need:
- Hysteresis: distinct eject and rejoin thresholds.
- Sustained observation windows before flipping state.
- Bounded retries with jittered backoff.
- Query cancellation or deadlines to prevent duplicate execution.
- Capped fallback prioritized by request class.
- Circuit breakers to stop uncontrolled rerouting.

## Data Consistency When Reading from Replicas

### Eventual Consistency and Stale Reads

Under asynchronous replication, the primary can acknowledge commits before replicas receive or apply the logs. A read hitting a replica right after commit may miss the newly written data—a stale read.

Example:
1. A user creates an order on the primary.
2. The primary commits and returns success.
3. The app loads the detail page from a replica.
4. The replica has not replayed the transaction yet.
5. The detail page reports "not found" or shows an outdated status.

Retrying the read on the primary fixes the result at the cost of extra load. Pinning every user session to the primary for too long after writes erodes read-scaling benefits.

### Read-After-Write Consistency

Common patterns:
- Route reads needing immediate post-write visibility straight to the primary.
- Pin the session/request to the primary briefly or until the replica reaches the transaction's log position.
- Return the commit position/LSN/GTID and allow replica reads only once the replica replays past that position, if engine and router support it.
- Use synchronous replication where strong guarantees are required, after weighing latency and failure semantics.
- Design UI/APIs to tolerate pending states or eventual consistency where business rules allow.

Never assume replicas provide read-after-write consistency merely by sleeping a fixed interval. Lag fluctuates with load; a 100 ms sleep guarantees nothing.

### Monotonic Reads and Session Consistency

A user might read fresh data from replica A, then hit replica B with higher lag on the next request—making state appear to jump backward in time. This violates monotonic reads.

Session affinity to one replica helps, though affinity alone does not keep a replica caught up. For critical flows, route by consistency requirements or check replication positions. If a replica drops out, fallback must uphold the same consistency contract.

### Classify Queries by Consistency Needs

| Query class | Appropriate read target | Notes |
|---|---|---|
| Immediate read-after-write in the same business flow | Primary, or a replica confirmed replayed past commit position | Guarantees read-after-write |
| Balances, inventory, permissions needing latest state | Primary or strong-consistency mechanism | Avoids business decisions on stale data |
| Dashboards tolerating seconds/minutes of lag | Replica | Expose freshness or watermark timestamp |
| Heavy historical reporting | Dedicated analytical replica or warehouse | Cap concurrency and runtime |
| Slow-changing cache/reference data | Cache or replica | Enforce clear invalidation/freshness rules |
| Audit or reconciliation queries | Defined by explicit consistency spec | Never route purely on lowest latency |

## Design Routing and Fallback Policies

### Health Checks Mean More Than Ping

A replica answering TCP or `SELECT 1` is not necessarily fit to serve queries. Health checks should evaluate:
- Connectivity and replication status.
- Transport/apply lag and trend direction.
- CPU, I/O, memory, and queues.
- Query latency and errors.
- Ability to satisfy consistency requirements.
- Active connection counts and current read load.

Define clear states:
- **Healthy:** meets freshness and latency targets with spare capacity.
- **Degraded:** lag or load rising, yet still usable for lag-tolerant workloads.
- **Read-ineligible:** lacks freshness or headroom for strict query classes.
- **Recovering:** catching up on logs or warming caches; not ready for full traffic.
- **Unavailable:** unreachable or unable to serve.

Never apply one uniform lag threshold to every query. A dashboard may tolerate 30 seconds; order confirmation may require the primary or commit-position verification.

### Ejection and Recovery Thresholds with Hysteresis

Ejecting a replica when lag crosses 2 seconds and immediately re-admitting it at 1.9 seconds causes constant oscillation. Use two distinct thresholds:
- Ejection threshold: lag stays high over a sustained window or queues keep climbing.
- Recovery threshold: lag stays safely below a lower bar for a stable window while resources and query latency look healthy.

Illustrative example:
- Eject from strict-freshness read pools when replay lag stays above 5 seconds for 30 consecutive seconds.
- Re-admit only after lag stays under 1 second for 2 consecutive minutes and replica resources show headroom.

These values are illustrative, not universal defaults. Tailor them to business rules, write rate, RPO/RTO, query SLOs, and infrastructure capacity.

### Bounded Fallback

When a replica is ejected, the router must not blindly dump 100% of traffic onto the primary. Options:
- Fail back only critical queries requiring fresh data.
- Cap fallback rate or concurrent fallback requests.
- Use bounded queues and return controlled errors once capacity is full.
- Reject or defer non-critical reports.
- Serve cached responses with clear freshness timestamps if business permits.
- Reduce dashboard refresh rates or detail granularity.
- Shift traffic to another replica only if it has headroom and meets consistency rules.
- Enforce admission control by endpoint or workload class.

Fallback limits must fail cleanly rather than building unbounded queues. When the primary nears saturation, returning controlled errors or degraded responses protects critical write transactions far better than accepting every request and timing out everywhere.

### Circuit Breakers and Retries

Circuit breakers halt requests to failing or overloaded endpoints temporarily. However, a circuit breaker on a replica does not create capacity on the primary. Opening the circuit and dumping all traffic onto the primary simply shifts the outage from replica to primary.

Enforce:
- Bounded retries limited to recoverable transient errors.
- Exponential backoff with jitter.
- Zero retries on non-idempotent queries with side effects.
- Canceling in-flight queries on the old node when switching nodes, if driver/protocol supports it.
- Shared end-to-end request deadlines.
- Concurrency caps on fallback traffic.
- Clear separation between connection errors, timeouts, stale reads, and SQL errors.

Even a read-only `SELECT` can burn massive resources. Unbounded `SELECT` retries still cause overloads.

## Protect the Primary While Replicas Lag

### Preserve Capacity for Writes

When fallback reads hit the primary, prioritize write transactions and recovery work:
- Cap concurrent fallback reads.
- Prioritize reads serving critical business transactions.
- Pause or throttle heavy reports, exports, and read batches.
- Trim returned rows and columns.
- Lower polling and refresh frequencies.
- Use TTL caching or stale-while-revalidate where business permits.
- Enforce per-workload rate limits and admission control.
- Maintain separate connection pools or workload groups for writes vs. reads if supported.

Never let long reporting queries exhaust primary connections or memory grants while write transactions carry tight SLOs.

### Reduce Fallback Query Cost

Queries failing back to the primary deserve extra scrutiny because they now compete with writes. Inspect:
- Execution plans and indexes.
- Logical reads and rows returned.
- Sort/hash spills and temp I/O.
- Lock waits and transaction durations.
- Heavy scans or N+1 patterns.
- Parameter distributions and plan regressions.

Restrict reporting windows, paginate, or use summary tables/caches—while preserving required accuracy and freshness.

### Use Caching and Degraded Responses

Caching absorbs load when replicas are stale or the primary nears overload. Options include:
- Short-TTL caching for dashboard outputs.
- Returning the latest known update timestamp.
- Stale-while-revalidate to keep serving slightly aged data within bounds.
- Temporarily hiding non-essential report widgets.
- Slowing polling cadences.
- Coalescing identical concurrent read requests.

Never cache sensitive or strongly consistent data without explicit cache keys, invalidation, authorization checks, and freshness contracts. Never serve stale data for inventory, payment, or authorization decisions unless explicitly permitted.

### Track Load Attribution

Tag workload classes or application names so you can tell which primary traffic comes from fallback. Track separately:
- Normal primary reads.
- Fallback reads rerouted from replicas.
- Write transactions.
- Admin/maintenance traffic.
- Batch/reporting jobs.
- Retries and multi-hop rerouted requests.

If everything shares one generic `application_name`, you cannot tell where added load came from. Trace IDs and routing-reason metadata link requests directly to routing decisions.

## Recover Replicas and Reintroduce Traffic Safely

### Do Not Re-Admit Immediately When Lag Drops

A replica that just caught up on logs may still be unready for full traffic:
- Buffer caches are cold.
- Query plans or statistics may need refreshing.
- I/O queues may still be draining.
- Appliers just cleared a backlog and remain fragile.
- Connection pools are cold.
- Returning read load may immediately push it back into lag.

Hold the replica in `recovering` state until multiple resource and latency indicators stabilize—not just a single lag metric.

### Gradual Recovery Workflow

1. Confirm the root cause of lag is resolved: network, I/O, CPU, heavy reads, or write bursts.
2. Verify the replica received and applied logs up to the target position.
3. Confirm apply queues remain flat or shrinking over an observation window.
4. Verify query latency, CPU, I/O, and connection capacity look healthy.
5. Warm connection pools and critical caches carefully.
6. Route a small fraction of freshness-tolerant queries back to the replica.
7. Monitor lag and latency after every traffic step.
8. Ramp traffic gradually as long as replica headroom holds.
9. Pause ramp-up or revert to `recovering` if queues or lag climb past thresholds.
10. Declare full recovery only after sustained stability.

Read-routing failback is a traffic-routing change—not a database failover. Never confuse restoring read traffic to a replica with promoting a primary. If a primary role failover occurred, follow a dedicated topology and consistency verification procedure.

## Diagnostic Case Study: Replica Lag Pulling Load onto the Primary

An e-commerce system runs one primary and two read replicas. Normally the primary handles all writes plus ~25% of reads, while the two replicas split the remaining reads. Early in the morning, a historical scan report starts running on Replica A.

Observed metrics:
- Replica A: CPU 90%, rising I/O latency, steadily climbing apply queue.
- Replica B: low lag, CPU 55%, some headroom—but not enough for all of Replica A's traffic.
- Router: ejects Replica A from the read pool once lag crosses threshold.
- Primary: read traffic nearly doubles, CPU jumps from 65% to 92%, active connections approach limit.
- Primary write p95 climbs; lock waits and timeouts begin appearing.
- Application retries timed-out reads, amplifying read load further.

Fixing Replica A solely by adding applier workers fails because the report is saturating I/O and CPU. Routing all of Replica A's reads to the primary breaks write transactions.

Controlled remediation:
1. Throttle or pause the heavy report on Replica A; capture its query fingerprint and scan scope.
2. Keep Replica A in `recovering`/`read-ineligible` for freshness-sensitive reads.
3. Shift a bounded slice of low-priority reads to Replica B within its capacity headroom.
4. Cap fallback concurrency and rate onto the primary.
5. Prioritize write transactions and critical reads; defer exports/dashboards if needed.
6. Cut retries, enforce jittered backoff, and cancel expired-deadline requests.
7. Watch Replica A's apply queue, primary CPU/I/O, write p95, fallback count, and error rate.
8. Once Replica A catches up and stabilizes, return a small slice of dashboard reads and ramp gradually.

Success is not just Replica A's lag falling. Verify primary write latency returns to SLO, queues drain, Replica B does not overload, and user-facing error rates drop.

## Incident Response Runbook

### Detection and Scoping

- Identify which replica lags and whether lag is transport or apply.
- Measure lag by log position gap and rate of change—not a single seconds-behind field.
- Pinpoint onset time, new workloads, deploys, batches, DDL, or infrastructure events.
- Check traffic routing shares and fallback request volume.
- Measure primary CPU, I/O, log flushes, active sessions, write latency, and connection usage.

### Root-Cause Isolation

- If send/receive queues grow: inspect network, sender, receiver, and log transport.
- If replay/redo queues grow: inspect replica CPU/I/O, applier throughput, read query contention, and large transactions.
- If lag spikes only during reports: throttle or offload reports to an appropriate system.
- If primary overloads after fallback: check fallback rate, retries, query cost, and primary headroom.
- If lag is low yet users see stale data: check routing consistency rules, session affinity, and commit/replay positions.

### Mitigation

1. Protect the primary with fallback caps and admission control.
2. Prioritize critical write and read paths.
3. Throttle or stop non-essential analytical workloads.
4. Cut retries and duplicate requests.
5. Serve cached/degraded responses where freshness allows.
6. Shift traffic to another replica only when capacity and consistency checks pass.
7. Never change replication modes or disable durability mid-incident without RPO evaluation and formal approval.

### Recovery and Verification

- Fix the underlying root cause.
- Confirm logs are received and applied cleanly.
- Observe stable queues and lag over a meaningful window.
- Test light read load on the replica before opening full routing.
- Ramp traffic in measured steps.
- Verify primary write latency, replica read latency, lag, fallback rate, and retries.
- Document timeline, trigger thresholds, and decisions to improve runbooks.

## Common Mistakes

- **Checking only whether the replica accepts connections:** a replica can be reachable while severely lagged or out of headroom.
- **Watching only a single lag number:** hides whether logs stalled in transport or replay.
- **Failing 100% of reads back to the primary:** can take down write availability.
- **Treating the primary as free read spare capacity:** the primary already serves writes and needs reserve headroom.
- **Re-admitting a replica the instant lag touches threshold:** cold caches and fresh bursts immediately push it back into lag.
- **Using identical eject and recovery thresholds:** causes routers to flap replicas constantly.
- **Retrying every timed-out query:** sparks retry storms and duplicate execution.
- **Ignoring consistency classes:** stale reads break business correctness even at low latency.
- **Using fixed sleeps to wait for replica catch-up:** lag fluctuates with load; fixed sleeps guarantee nothing.
- **Adding applier workers blindly:** dependent writes serialize anyway and extra workers add contention.
- **Running heavy reports on OLTP replicas:** large scans starve appliers.
- **Leaving fallback traffic unlabeled:** hides why primary load spiked.
- **Confusing read-routing failback with database failover:** completely different operations, risks, and prerequisites.
- **Checking only replica health while ignoring primary health:** recovery is incomplete until the entire topology returns within safe bounds.

## Checklist for Controlling Replica Lag and Fallback

- [ ] Separated send/transport lag from receive/flush/apply lag.
- [ ] Monitored log position gaps, queue depths, apply throughput, and lag trends.
- [ ] Measured CPU, I/O, memory, active queries, and lock waits per replica.
- [ ] Monitored primary CPU, I/O, log generation, write latency, and session counts.
- [ ] Tracked read traffic, fallback rates, retries, and query latency per node.
- [ ] Classified queries by freshness and read-after-write requirements.
- [ ] Defined explicit routing health states: `healthy`, `degraded`, `read-ineligible`, `recovering`.
- [ ] Enforced hysteresis and sustained observation windows to prevent flapping.
- [ ] Capped fallback concurrency/rates with admission control.
- [ ] Protected critical write workloads on the primary.
- [ ] Implemented retry caps, backoff, jitter, deadlines, and cancellation.
- [ ] Used caching/degraded responses only where business rules tolerate stale data.
- [ ] Established a gradual, staged replica re-admission process.
- [ ] Verified lag, primary write SLOs, and replica capacity after recovery.
- [ ] Documented root cause, timeline, impact, and runbook updates.

## Conclusion

Slow read replicas can trigger routers to shift traffic back to the primary, forcing the primary to serve extra reads atop its full write workload. Unbounded fallback, uncontrolled retries, and hair-trigger replica ejection can escalate into primary saturation, rising write latency, and cluster-wide instability.

Measure log transport and apply separately, correlating lag with read load, CPU, I/O, and queues on every node. Classify queries by consistency needs, enforce bounded fallback, and protect headroom for write transactions. As replicas recover, bring them back into read rotation in gradual stages only after verifying logs are applied and resources are stable. Measure success across the whole system: fresh enough data, reads meeting latency targets, primary writes holding SLOs, and no overload rerouting loop.