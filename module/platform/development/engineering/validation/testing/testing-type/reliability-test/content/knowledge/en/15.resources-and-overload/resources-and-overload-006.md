# Resource Limits Causing Partial System Degradation

## Objective

A system may continue serving requests while part of its functionality degrades due to constrained resources. For example, CPU quota causes workers to slow down, a connection pool exhausts and stalls certain APIs, low disk IOPS increases write latency, or one tenant exhausts its quota and impacts other tenants if resources are unisolated. The service might not crash, yet goodput drops, queue backlog grows, and business completion times exceed deadlines.

Resource limits exist to protect systems against contention and overload. However, if limits do not fit the workload or components share resources without isolation, a localized limit can trigger degradation spreading elsewhere. Reliability testing must prove the system responds properly when CPU, memory, threads, connections, disk, network, queues, or quotas reach their thresholds.

This lesson belongs to the **Resources and Overload** chapter of module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. It covers how to identify resource budgets and saturation, distinguish throttling from exhaustion, pinpoint bottlenecks and blast radius, design per-function/per-tenant limits, apply bulkheads, admission control, backpressure, and load shedding, and test under resource pressure. The goal is to verify that critical functions keep operating within defined capacity, non-essential features degrade controlledly, and the system recovers without cascading backlogs or failures.

## 1. What Are Resource Limits and Partial Degradation?

A resource limit caps the amount of a resource a process, container, service, tenant, or workload is allowed to consume. Limits may be enforced by the runtime, operating system, orchestrator, database, broker, API provider, or the application itself.

Partial degradation occurs when certain functions, tenants, partitions, or request classes stop meeting quality targets while other parts keep working. For example:
- A search API slows due to CPU quota throttling, while an order-read API keeps working.
- A full worker pool delays reporting tasks, while payment requests on a separate pool continue processing.
- One tenant exceeds its rate quota and is rejected, while other tenants retain capacity.
- Limited disk IOPS slows batch jobs, while cache-backed read paths remain responsive.
- A connection pool for one dependency exhausts, degrading operations that rely on it.

Not every degradation is a defect. A system may intentionally reject low-priority functions to protect core functions. What must be evaluated is whether behavior remains within contract, SLOs, and safety bounds.

### Three States to Distinguish

| State | Meaning | Example |
|---|---|---|
| Healthy | Sufficient resources; latency and goodput on target | Workers process faster than incoming message rate |
| Saturated | Resources near or at capacity; queues/latency start rising | Connection pool stays full and wait time climbs |
| Exhausted/throttled | New requests rejected, throttled, or unable to acquire more resources | Container OOM-killed or API returns 429 |

Saturation can appear prior to exhaustion. Relying solely on crash alerts or 5xx errors can detect issues too late. Monitor pressure, wait times, queue age, and goodput.

## 2. Mapping Resources Along User Journeys

Start from user journeys and dependencies, then record the resources consumed at each step. A request typically traverses multiple layers and may hold resources at each one.

For example:

~~~text
Client
  |
  v
API Gateway
  |-- connection slots
  |-- request concurrency
  |
  v
Application Service
  |-- CPU / memory
  |-- thread or event-loop slots
  |-- outbound connection pool
  |
  +------> Database
  |          |-- connection limit
  |          |-- CPU / memory
  |          |-- IOPS / storage
  |
  +------> Message Broker
  |          |-- quota / partition throughput
  |          |-- disk / network
  |
  +------> External API
             |-- rate quota
             |-- concurrent request limit
~~~

One function may depend on shared resources. For instance, an order-read API and a search API might share a thread pool or database connection pool. If slow search requests hold connections long, they can starve the order-read API of resources.

### What to Document in a Resource Map

- Resource name and unit of measurement.
- Resource owner and where the limit is enforced.
- Hard limit, soft limit, request/reservation, and current usage.
- Workloads or tenants consuming the resource.
- Dependent functions.
- Shared pools/partitions/queues.
- Allocation and release duration.
- Saturation, wait, and rejection metrics.
- Behavior when reaching the threshold.
- Recovery and cleanup procedures.

Do not record only aggregate cluster CPU or memory. Know which resources are shared and which are capped individually.

## 3. Resource Types Commonly Causing Degradation

### CPU and CPU Quota

CPU can be limited by cores, quotas, or scheduler shares. When workload exceeds allocated capacity:
- Processes get throttled.
- Event loops handle callbacks slower.
- Heartbeats or health probes get delayed.
- Requests hold connections longer.
- Queue processing rate drops.
- Tail latency rises even though host total CPU has not hit 100%.

Distinguish low CPU utilization from CPU throttling. A container can be quota-throttled while the host still has idle CPU.

### Memory and Memory Limits

Memory pressure can trigger:
- Frequent garbage collection.
- Allocation failures.
- Cache evictions.
- Swap or paging.
- OOM kills.
- Process restarts and re-warm-ups.
- Slow state restoration after restarts.

High memory usage does not automatically mean a leak. Distinguish retained heap, bounded caches, committed memory, RSS, page cache, and memory held by native allocations.

### Threads, Workers, and Event Loops

Thread pools or worker concurrency can exhaust when:
- Slow dependencies block threads.
- Tasks hold slots for long durations.
- An unbounded queue builds up.
- Callbacks run synchronously for too long.
- Threads encounter deadlocks or starvation.

A blocked event loop can degrade unrelated functions simultaneously even when CPU is low.

### Connections and File Descriptors

Connection pools, sockets, file descriptors, and ephemeral ports all have limits. When exhausted:
- Requests wait for connections.
- Connection acquisition timeouts rise.
- Socket creation fails.
- File opens fail.
- A slow dependency holds connections too long.
- Connection leaks gradually shrink capacity.

### Disk, Storage, and IOPS

Disks can be constrained by:
- Capacity and free space.
- IOPS.
- Throughput.
- Latency.
- Inode count.
- Queue depth.
- Snapshot/backup bandwidth.

A disk with plenty of free space yet saturated IOPS can still slow databases or log writers. Exhausted inodes can cause file creation to fail despite remaining byte capacity.

### Network and Conntrack

Network resources include bandwidth, packet rate, socket buffers, connection tracking tables, and concurrent connections. Under overload:
- Packet loss/retransmissions increase.
- Tail latency climbs.
- Connection establishment slows.
- NAT/conntrack tables fill.
- Services in a specific zone or tenant suffer disproportionately.

### Queues, Brokers, and External Quotas

Queue capacity, partition throughput, broker disk, and provider quotas impose distinct limits. When producers outpace consumers for extended periods, backlog grows until hitting retention or storage limits.

## 4. Hard Limits, Soft Limits, Requests, and Reservations

Platforms use several limit types:
- Hard limit: cannot be exceeded; new requests are rejected or processes are terminated/throttled.
- Soft limit: warning threshold or priority level, temporarily exceedable per policy.
- Request: resource amount the scheduler uses for placement or reservation.
- Reservation: capacity dedicated to a workload.
- Quota: consumption cap per tenant, namespace, service, or account.
- Budget: amount of resource/attempts allowed within a window.

Do not assume orchestrator field names share identical semantics. For example, CPU request and CPU limit play different roles; exceeding memory limit often triggers OOM kills. Read the actual runtime and deployment platform contract.

### Questions to Answer

- Is the limit enforced at process, container, node, cluster, or provider level?
- Is overcommit enabled?
- Does the scheduler enforce reservations or only use requests for placement?
- When limits are exceeded, does the system throttle, queue, reject, or kill?
- Can limits change dynamically?
- Is there a burst allowance?
- Are resource quotas per-tenant or service-wide?
- Do limits remain consistent across failovers/scaling?

Test reports must document effective enforced limits, not merely desired configurations.

## 5. Saturation and Queueing

When a resource hits capacity, new work must wait, be rejected, or be processed slower than arrival rate.

Given arrival rate \(\lambda\) and service rate \(\mu\):
- When \(\lambda < \mu\), the system can run stably if headroom remains.
- When \(\lambda\) approaches \(\mu\), queue wait and tail latency can surge.
- When \(\lambda > \mu\) persistently, backlog grows over time.

With initial queue \(Q_0\), if arrival and processing rates stay relatively steady, backlog grows approximately as:

\[
Q(t) = Q_0 + (\lambda - \mu)t
\]

When dependency or resource recovery changes \(\mu\), use time-series data instead of assuming a constant rate.

### Why High Utilization Alone Is Inconclusive

90% CPU can represent efficient utilization if latency and goodput meet targets. 40% CPU can still hide a bottleneck from a hot core, lock contention, or an exhausted thread pool. Combine:
- Utilization.
- Saturation/queue depth.
- Wait time.
- Throttling/rejections.
- Verified goodput.
- SLIs and tail latency.

## 6. Shared Resources and Blast Radius

A localized limit can have broad impact if multiple functions share a resource.

Example:
1. Search requests call a slow dependency.
2. Search holds connections for long durations.
3. The shared connection pool exhausts.
4. Order lookup cannot acquire connections.
5. Request timeouts and retries rise.
6. Retries hold even more resources.
7. Multiple user journeys degrade together.

### Scope Classification

- Instance-level: a single process/container is limited.
- Pool-level: a connection/thread pool exhausts.
- Partition-level: a partition or shard becomes hot.
- Tenant-level: a tenant consumes its entire quota.
- Node-level: multiple workloads on the same node are impacted.
- Cluster-level: shared control plane, storage, or network saturates.
- Region-level: failure domain or spare capacity is insufficient.

Identify shared resources and upstream dependencies. A service may not call the database directly yet still suffer if the database starves a shared pool at the gateway tier.

## 7. Setting Resource Budgets by Function and Priority

A service should define budgets across request types or workloads instead of letting all functions compete unboundedly.

Examples:
- Reserved concurrency for checkout.
- Separate limits for search.
- Dedicated worker pool for reports.
- Dedicated queue capacity for notifications.
- Tenant quotas for batch exports.
- Per-dependency connection caps.
- Capacity reserve for health/recovery operations.

### Essential Elements of a Resource Budget

- Total observable capacity.
- Capacity reserved for P0/P1 functions.
- Maximum capacity for P2/P3/background work.
- Headroom for bursts and recovery.
- Per-tenant limits.
- Maximum queue wait.
- Admission/rejection policies.
- Alerts and actions when budgets near exhaustion.

Do not set total reservations higher than backend capacity. Reserved capacity usage must also be measured to avoid waste or starvation.

## 8. Bulkheads: Isolating Pools and Failure Domains

Bulkheads partition resources into independent pools so one request group cannot consume another group's entire capacity.

Isolation can be organized by:
- Dependency.
- Request class.
- Business journey.
- Tenant or tier.
- Priority.
- Region/zone.
- Background vs. interactive workloads.

For instance, search uses at most 20 concurrent outbound calls; checkout has a dedicated pool of 40 slots; background exports get a pool of 10 slots. Numbers must come from capacity measurements and testing, not blind copying.

### Benefits and Costs

Benefits:
- Contains blast radius.
- Protects capacity for core functions.
- Simplifies per-path timeouts and concurrency settings.
- Makes identifying the saturated pool easier.

Costs:
- Capacity can sit idle in one pool while another is full.
- Multiple pools raise total connection counts unless globally capped.
- Configuration becomes more complex.
- Poorly chosen reservations can cause starvation.

Bulkheads require both local limits and global caps so aggregate load on backends stays within capacity.

## 9. Admission Control and Load Shedding

Admission control decides which incoming requests enter the system based on remaining capacity, queue age, priority, or quotas. Load shedding proactively rejects or defers work when the system cannot serve it safely.

### Signals for Admission Decisions

- Current concurrency.
- Queue depth and oldest age.
- Connection pool waiters.
- CPU throttling.
- Memory pressure.
- Disk latency/queue depth.
- Dependency error rate.
- Retry budget.
- Tenant quota.
- Remaining request deadline.

### Policies

- Reject new requests before queues exceed limits.
- Prioritize P0/P1 requests per contract.
- Pause batch and background jobs.
- Throttle concurrency to overloaded dependencies.
- Return 429/503 with retry guidance.
- Enforce per-tenant quotas so one tenant cannot monopolize capacity.
- Reserve headroom for recovery, health probes, and reconciliation.

Never accept requests into an unbounded queue hoping to catch up later. Queues are finite resources.

### Intentional Rejection

Rejecting a request before the system accepts responsibility can be proper behavior. Responses must distinguish:
- Rejected: not accepted for processing.
- Accepted/pending: accepted yet not finished.
- Committed: change is durable per contract.
- Completed: business workflow reached terminal state.

Never return success for an operation that was merely queued.

## 10. Backpressure and Producer Rate Control

Backpressure propagates signals upstream to slow producers when consumers or dependencies cannot keep pace.

Implementation mechanisms include:
- Pull-based consumption with bounded batches/concurrency.
- Bounded queues.
- Flow control or credits.
- Partition pause/resume.
- Per-producer rate limits.
- `Retry-After` or responses specifying retry timing.
- Dynamic concurrency driven by latency and saturation.
- Reducing batch sizes under resource pressure.

Backpressure works only if producers actually honor the signal. If producers ignore it or retry immediately, backlog keeps growing.

### What to Verify

- How quickly do producers slow down upon receiving signals?
- Are requests held in memory too long?
- Does it starve other tenants?
- Can backpressure deadlock across queues?
- Once capacity recovers, does rate ramp back up gradually?
- Are metrics emitted for throttled, paused, and resumed workloads?

## 11. CPU Quota and Throttling

CPU quotas can slow a service without crashing it. When a process is throttled:
- Request duration rises.
- Scheduler delay rises.
- Heartbeats or polls are delayed.
- Garbage collection stretches out.
- Worker completion rate falls.
- Autoscalers may misreact if watching CPU utilization alone.

### Testing CPU Pressure

- Step down CPU quota in an isolated environment.
- Run steady and burst workloads.
- Track throttled time, run queue, event-loop lag, and goodput.
- Observe request classes that have separate pools.
- Check whether health probes suffer false failures.
- Verify controlled backlog drain once quota is restored.

Do not rely solely on CPU utilization. Include throttling and per-request-class latency metrics.

## 12. Memory Limits and Memory Pressure

Memory limits can trigger degradation prior to OOM:
- Longer GC pauses.
- Heavy cache evictions.
- Higher allocation latency.
- Native memory or direct buffers hitting caps.
- Increased page faults/swapping.
- Process OOM kills.

### Distinguishing Memory Types

- Heap used.
- Heap committed.
- Retained/live heap after GC.
- RSS.
- Native/direct memory.
- Page cache.
- Container memory usage.
- Memory limit and OOM events.

A cache can consume substantial memory while still obeying an eviction policy and not leaking. Leaks typically appear as unrecovered growth in retained objects or resource counts across multiple load-and-cleanup cycles.

### Testing

- Step up workload and payload sizes.
- Constrain memory in the test environment.
- Monitor GC, allocations, cache evictions, and OOMs.
- Verify core functions retain headroom.
- Restart/recover and measure warm-up time.
- Verify queue backlog does not grow memory unboundedly.

## 13. Thread Pools, Worker Concurrency, and Event-Loop Starvation

Thread pool exhaustion can halt progress on part of a service even while the process stays alive.

Causes:
- Blocking I/O on a shared worker pool.
- Overly long dependency timeouts.
- Lock contention.
- Non-terminating tasks.
- Unbounded task queues.
- Thread leaks.
- Long-running synchronous callbacks on the event loop.

### Guardrails

- Pool sizes tailored to workload types.
- Bounded task queues.
- Queue wait timeouts.
- Per-dependency semaphores.
- Task deadlines and cancellation.
- Thread dumps/profiling under saturation.
- Event-loop lag metrics.
- Reserved workers for control/recovery operations.

Do not increase thread counts infinitely to reduce queue waits. More threads can raise context switching, memory usage, and contention.

## 14. Connection Pools and File Descriptor Exhaustion

Connection pools enable connection reuse yet also cap capacity. When dependencies slow down, connections are held longer and pools can exhaust.

Monitor:
- Pool size/max.
- Active/idle connections.
- Waiter count.
- Acquisition wait duration.
- Connection timeouts.
- Connection lifetime.
- Leak detection.
- Backend connection count.
- File descriptor usage and limits.

### Calculating Total Connections

If each instance has max pool size C and there are N instances, potential total connections are:

\[
Connections_{\mathrm{max}} = N \times C
\]

Include background workers, migrations, monitoring, admin, and failover replicas. Autoscaling can push total connections past database capacity even when every instance individually stays within its limit.

### Testing

- Slow queries to hold connections.
- Increase concurrency in a controlled way.
- Observe waiters and acquisition timeouts.
- Verify pools for other functions still operate.
- Verify connections return after cancellation/errors.
- Verify restarts do not leave orphaned sessions/transactions.

## 15. Disk Capacity, IOPS, and Storage Latency

Storage pressure degrades systems in several ways:
- Low free space.
- Exhausted inodes.
- IOPS hitting limits.
- Throttled throughput.
- Rising write latency.
- Filesystem journals or compactions creating bursts.
- Snapshots/backups competing with foreground I/O.
- Log growth consuming space.

### Do Not Check Only Free Space

A volume with 70% free space can still suffer IOPS saturation. A volume with plenty of free bytes yet zero free inodes cannot create new files. A database may stall on fsync latency even with normal CPU and memory.

### Testing Storage

- Generate isolated I/O load in a test environment.
- Lower IOPS/throughput quotas per profile.
- Monitor disk queue depth, await/latency, fsync, and free inodes.
- Measure write/read paths by user journey.
- Verify log rotation and retention.
- Verify backup/restore jobs do not starve foreground capacity.
- Upon restoring quota, measure catch-up and backlog drain.

Never deliberately fill production disks to observe behavior. Use test volumes/namespaces with caps and stop conditions.

## 16. Network Bandwidth, Sockets, and Connection Tracking

Network pressure can impact specific paths by zone or dependency.

Monitor:
- Inbound/outbound throughput.
- Packet drops and retransmissions.
- TCP connect times.
- Socket counts and states.
- Ephemeral port usage.
- Conntrack table occupancy.
- DNS latency/failures.
- Network queue/buffer drops.
- Per-destination connection counts.

A service may have aggregate bandwidth left while one destination or network path saturates. Stratify monitoring by dependency, zone, and endpoint.

### Testing

- Throttle bandwidth or inject latency/loss on one path.
- Increase concurrent connections.
- Check connection reuse and timeouts.
- Verify retries do not worsen socket exhaustion.
- Monitor other dependencies sharing the network.
- Restore the network and watch for reconnect storms.

## 17. Broker, Database, and External Provider Quotas

Some limits are enforced by dependencies:
- Database max connections, transaction rate, or IOPS.
- Broker quotas per producer, consumer, byte rate, or partition.
- API provider request rate/concurrency.
- Object storage request rate or bandwidth.
- Search cluster shard/queue limits.
- Tenant-level storage or compute quotas.

### Behavior Under Quota Limits

- HTTP 429 or broker throttling.
- Queued requests.
- Rejected connections.
- Rejected operations.
- Growing consumer lag.
- Provider returning `Retry-After`.
- Quotas resetting per window.

Verify the application recognizes quota errors properly, slows down, and avoids synchronized retries. A quota limit can be an intentional protective policy; the defect is the service failing to obey the contract.

## 18. Per-Tenant Limits and Resource Fairness

Noisy neighbors occur when one tenant or workload consumes resources in a way that degrades other tenants.

Controls include:
- Per-tenant concurrency.
- Rate quotas.
- Weighted fair queues.
- Per-tenant storage budgets.
- Request cost units.
- Priority tiers.
- Isolated pools for large tenants.
- Bounded burst allowances.

### Evaluating Fairness

Do not look solely at aggregate throughput. Measure:
- Goodput per tenant.
- p95/p99 latency per tenant.
- Rejections/throttling per tenant.
- Resource share.
- Queue age.
- Starvation duration.
- Impact when one tenant bursts.

Fairness does not have to mean strictly equal splits. Weighted tier shares are valid, provided policies are transparent and prevent one tenant from breaching budget to harm the entire system.

## 19. Resource Pressure During Failover and Recovery

After failover, workload can concentrate onto fewer nodes. A promoted replica may have different capacity; caches are cold; connection pools must reopen; backup restores and reconciliation compete with foreground traffic.

Verify:
- Spare region/zone capacity.
- Resource budgets after losing a failure domain.
- Database connection counts post-promotion.
- CPU/memory headroom for recovery.
- Replica catch-up bandwidth.
- Queue backlog and consumer concurrency.
- Restore/backup I/O.
- Reconciliation workload.
- Time to reach stable goodput.

A system with enough capacity when all nodes are healthy may fall short after losing one zone. Evaluate N-1 or defined failure modes, not solely normal steady state.

### Related RTO and RPO

Resource limits can lengthen RTO due to:
- IOPS-throttled restores.
- Bandwidth-throttled replica catch-up.
- Slow consumer backlog draining.
- Insufficient connection pools post-failover.

RPO can be impacted indirectly if resource pressure widens replication lag or acknowledgement policies fail durability contracts. Measure actual transactions and reconcile data rather than inferring RPO from utilization.

## 20. Designing Fault Injection for Resource Limits

Each experiment should isolate one resource type first, then combine pressures if evaluating cascading failures.

| Scenario | How to apply pressure | What to verify |
|---|---|---|
| Low CPU quota | Reduce CPU quota | Throttling, latency, goodput, and heartbeats |
| Memory limit | Lower memory budget | GC, eviction, OOM, and recovery |
| Worker pool saturation | Cap workers/concurrency | Bounded queues, critical path retains capacity |
| Connection pool exhaustion | Hold connections via dependency delay | Proper wait/reject, no leaks |
| Disk IOPS limit | Generate competing I/O | Write latency and foreground isolation |
| Disk space/inodes | Use low-quota test volume | Alerts, safe write stop, cleanup |
| Network bandwidth | Shape traffic on one path | Partial degradation and reconnects |
| Broker quota | Enable throttling | Backpressure, lag, and retries |
| Provider 429 | Simulate quota responses | `Retry-After` and budgets |
| Tenant burst | Ramp load on one tenant | Noisy neighbor isolated |
| N-1 capacity | Remove one node/zone | Remaining capacity and SLOs |
| Recovery contention | Run restore/catch-up alongside foreground | Recovery does not re-crash the service |

### Experiment Procedure

1. Identify resource, scope, and effective limit.
2. Record baseline under representative load.
3. Identify essential functions and guardrails.
4. Increase pressure in small steps.
5. Measure saturation, waits, rejections, and goodput.
6. Identify where degradation starts.
7. Verify isolation and load shedding.
8. Stop the experiment if stop conditions trigger.
9. Remove the fault and verify resources are released.
10. Measure recovery, backlog drain, and invariants.
11. Save configs, timelines, and evidence.

Tests must have isolated scope, an owner, a kill switch, and stop thresholds. Never trigger resource exhaustion outside controlled environments.

## 21. Sample Test Case: Secondary Function's Connection Pool Impacting Core Function

**ID:** RESOURCE-BULKHEAD-CONNECTION-01

**Objective:** prove search workload cannot exhaust database connection capacity reserved for order lookup.

**Preconditions:**
- Search and order lookup can be measured separately.
- Connection pools or concurrency limits are observable.
- Synthetic dataset is available.
- Controlled slow queries can be induced in the test environment.
- Baseline SLIs exist for both journeys.
- Stop conditions and a kill switch are in place.

**Execution:**
1. Run baseline for search and order lookup.
2. Record pool size, active connections, wait times, p99, and goodput.
3. Run search workload with controlled slow queries.
4. Step up search concurrency.
5. Observe pool saturation and order lookup behavior.
6. Apply bulkhead/per-function limits per candidate config.
7. Repeat the exact workload and conditions.
8. Verify search is capped or degrades per contract.
9. Verify order lookup retains reserved capacity and meets targets.
10. Remove the fault and confirm connections are returned.
11. Measure backlog/latency returning to baseline.
12. Reconcile data and any generated errors.

**Pass Criteria:**
- Search never exceeds its allocated budget.
- Order lookup maintains its SLO or approved degraded target.
- Pool exhibits no connection leaks.
- Rejections/fallbacks report explicit statuses.
- Order goodput does not collapse under search pressure.
- After fault removal, pools and latency recover within the recovery window.
- Evidence includes config version, workload, pool metrics, and Run ID.

## 22. Measuring Resource Pressure and Partial Degradation

Dashboards must correlate resource pressure with business outcomes.

### Resource Metrics

- CPU utilization and throttled time.
- Memory usage, retained heap, GC pauses, and OOM events.
- Active threads/workers, queue wait, and event-loop lag.
- Connection pool active/idle/waiters/timeouts.
- File descriptor/socket usage.
- Disk free space, inodes, IOPS, throughput, and latency.
- Network throughput, packet loss/retransmissions, and conntrack.
- Broker quotas/throttling and partition lag.
- Provider 429/`Retry-After`.
- Tenant quota usage.

### Saturation and Outcomes

- Queue depth and oldest message age.
- Admission rejections/load shedding.
- Retry-to-initial-request ratio.
- Verified goodput.
- SLI success and tail latency per journey.
- Pending/unresolved operations.
- Error budget burn.
- Recovery duration and backlog drain.
- Data invariant violations.

Do not dump every metric into one aggregate dashboard without stratification. Support drill-downs by service, instance, tenant, dependency, request class, and failure domain.

### Leading and Lagging Indicators

Leading indicators include queue wait, throttling, pool waiters, and resource headroom. Lagging indicators include request failures, missed deadlines, OOM restarts, and SLO violations. Alert on leading indicators before users are impacted.

## 23. Pass/Fail Criteria

| Category | Pass condition | Fail condition |
|---|---|---|
| Resource budget | Limits and reservations defined and observable | Effective limits unclear or exceed backend capacity |
| Isolation | One workload cannot starve another function's resources | Blast radius spills outside expected scope |
| Admission | Requests rejected before queues/resources exhaust | Queues grow unboundedly |
| Backpressure | Producers throttle down per policy | Producers keep pushing load unchecked |
| Correctness | Side effects and invariants stay valid | Duplicates, lost data, or false success |
| Critical path | Essential functions keep defined targets | Secondary functions degrade critical paths |
| Recovery | Resources freed and goodput restored | Persistent leaks, backlogs, or throttling |
| Fairness | Tenants/workloads obey quotas and fairness policies | Noisy neighbor consumes capacity out of budget |
| Failover | N-1 capacity meets recovery objectives | Remaining nodes overload post-failover |
| Observability | Saturation and business impact are traceable | Detected only when service crashes |

Shedding or throttling secondary functions can pass if aligned with policy and core functions stay protected. Returning HTTP 200 while queue age exceeds deadlines or invariants break still fails.

## 24. Common Mistakes

**Checking only aggregate CPU and memory.** Bottlenecks can sit on a single core, pool, partition, or tenant. Stratify by resource scope.

**Raising limits to fix every issue.** Can shift overload to databases or dependencies. Identify bottlenecks and global capacity.

**Expanding thread pools infinitely.** Creates context switching, memory pressure, and backend overload. Enforce bounded concurrency.

**Using unbounded queues.** Merely delays outages and exhausts storage. Set capacity, TTL, and admission control.

**Omitting autoscaling from total connection counts.** More instances multiply pool maxes. Calculate a global connection budget.

**Confusing high RSS with a memory leak.** Runtimes may retain allocated memory. Check retained memory and post-GC trends.

**Ignoring inodes/IOPS.** Disks with free bytes can still fail to create files or write fast enough. Monitor all storage dimensions.

**Using one shared pool for all request classes.** Secondary workloads can starve core functions. Apply bulkheads.

**Not testing noisy neighbors.** Aggregate metrics can mask an affected tenant. Measure per tenant and verify fairness.

**Skipping N-1 capacity tests.** A system fine with all nodes healthy may fail post-failover. Test failure domains.

**Measuring only utilization.** High utilization can be healthy; low utilization can hide waits/locks. Measure saturation and goodput.

**Restoring full traffic immediately when limits ease.** Can cause bursts and re-trigger overload. Ramp up according to capacity.

**Not verifying cleanup.** Connections, files, tasks, or queues may remain held post-fault. Measure resource release and recovery.

## 25. Resource Limits and Partial Degradation Checklist

### Design and Limits

- [ ] Resource map tied to user journeys and dependencies.
- [ ] Hard/soft limits, requests, reservations, and quotas distinguished.
- [ ] Effective limits and owners documented.
- [ ] CPU, memory, threads, connections, disk, network, and queues evaluated.
- [ ] Shared resources and blast radius identified.
- [ ] Budgets set per priority class/tenant.
- [ ] Bulkheads have both local and global caps.
- [ ] Admission control, backpressure, and load shedding policies exist.
- [ ] Queues enforce capacity, TTL, and maximum age.
- [ ] N-1 capacity and recovery reserves assessed.

### Testing

- [ ] CPU throttling and memory pressure.
- [ ] Worker/thread/event-loop saturation.
- [ ] Connection pool and file descriptor exhaustion.
- [ ] Disk capacity, inodes, IOPS, and latency.
- [ ] Network bandwidth/socket/conntrack pressure.
- [ ] Broker/provider quotas and throttling.
- [ ] Noisy neighbors and tenant bursts.
- [ ] Shared-pool bulkheads and critical paths.
- [ ] Failover under reduced capacity.
- [ ] Recovery/catch-up under resource contention.

### Evidence and Recovery

- [ ] Resource pressure linked to SLIs/goodput.
- [ ] Waits, queue age, throttling, and rejections recorded.
- [ ] Effective configs and limits logged per Run ID.
- [ ] Essential functions meet acceptance targets.
- [ ] Side effects and invariants reconciled.
- [ ] Resources released after fault removal.
- [ ] Backlog drain and settling window meet targets.
- [ ] RTO/RPO measured if recovery paths are in scope.
- [ ] Stop conditions, kill switches, and owners documented.
- [ ] Residual risks and experiment limitations reported.

Resource limits causing partial system degradation are situations that must be designed and measured proactively. When resource budgets reflect real capacity, functions are isolated, requests are admitted or shed by priority, producers honor backpressure, and experiments track both saturation and business goodput, the team can prove an overloaded workload or dependency does not drag down the whole system. Recovery evidence must demonstrate that resources are released, backlogs clear within deadlines, and invariants hold.
