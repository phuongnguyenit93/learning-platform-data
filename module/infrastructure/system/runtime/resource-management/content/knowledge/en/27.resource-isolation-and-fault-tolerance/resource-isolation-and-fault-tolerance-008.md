# Priority and Fair Allocation When Multiple Tasks Compete for Resources

Within the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve saturation or leaks. When multiple tenants, requests, or workloads share a service, they compete for finite resources such as worker slots, CPU, heap, direct memory, connection pools, file descriptors, and downstream quotas.

If only one shared queue is used and first-come tasks take all capacity, one tenant can fill the queue or hold most connections. If strict priority alone is used, high-priority tasks can starve lower-priority workloads. The design challenge is balancing three goals: **isolation so one workload does not cause cascading failures, fairness so groups share capacity according to policy, and work conservation so idle resources can still be utilized**.

## 1. What Is Fairness in Resource Management?

Fairness is the allocation of resources according to an explicit, public rule among groups competing for capacity. A group can be a tenant, customer tier, API route, workload class, service, or destination.

Fairness does not necessarily mean every group receives equal amounts. A higher-paying tenant may carry a larger weight; critical requests may hold a reserved share; bulk workloads may be capped at lower concurrency. What matters is that rules are predefined, observable, and prevent any group from seizing resources beyond its quota.

Common goals:

- **Isolation:** bound the blast radius when a tenant or dependency spikes in load.
- **Fair share:** allocate capacity according to committed weights/quotas.
- **Starvation avoidance:** workloads entitled to minimum service do not wait indefinitely.
- **Work conservation:** when one group is not using its allocated share, other groups can utilize idle capacity if policy permits.
- **Predictability:** latency and throughput do not fluctuate wildly with another tenant's traffic.
- **Bounded resource use:** aggregate allocations remain within process and dependency hard limits.

## 2. Fairness Differs from Equality

Dividing capacity equally across all tenants may clash with costs and service contracts:

| Policy | Allocation Approach | When Suitable |
|---|---|---|
| Equal share | Every tenant gets an equal quota | Tenants have similar demand and contracts |
| Weighted share | Quotas proportional to weights | Tiers have different service levels |
| Reserved share | Guarantees minimum capacity for a group | Critical workloads need headroom |
| Max-min fair | Increases share for least-allocated groups first without exceeding demand or caps | Limiting noisy neighbors while utilizing spare capacity |
| Priority scheduling | Picks higher-priority classes first | Clear criticality/SLA distinctions |
| Work-conserving weighted fair | Divides by weight under contention, lends idle capacity to others | Fluctuating loads needing high utilization |

Do not pick an algorithm by name alone. Specify which resource fairness governs, over what time window, and how each operation's cost is measured.

## 3. A Single Request Can Consume Multiple Resource Types

Fairness by request count easily breaks when requests have differing costs. A small GET may use a few KiB and a brief worker slot; a report export may hold hundreds of MiB, a worker for many seconds, and a database connection far longer.

Cost can be represented as a vector:

\[
cost(op) = (cpu, heapBytes, directBytes, workerTime, connectionTime, fdTime, diskBytes)
\]

Examples:

| Workload | CPU | Memory | Connection | Worker Hold Time |
|---|---|---|---|---|
| GET metadata | Low | Small | Short | Short |
| Image decode | High | Large raster | Minimal | Medium/long |
| Report export | High | Large buffers | Long DB lease if poorly designed | Long |
| WebSocket session | Low instantaneously | Accumulated state/buffers | Long-lived socket | Thread need not be held continuously |
| Background refresh | Low/medium | Small | Can burst | Deferrable |

Counting every request as a single permit is unfair when costs vary widely. You can compute weighted cost units or enforce separate budgets per resource.

## 4. Isolating by Tenant and Workload Class

Useful grouping dimensions:

- Tenant/account: protect customers from noisy neighbors.
- Service tier: free, standard, premium, or internal workloads.
- Route/operation: read, write, upload, export, search.
- Workload class: interactive, batch, background, best-effort.
- Destination: database, Redis, HTTP service, broker, or object storage.
- Resource type: CPU, heap, direct memory, connections, FDs, and disk.

Do not create a separate executor or queue for every user when user counts are large. Queues, schedulers, limiters, and metric labels also consume memory and inflate cardinality. Usually, use a shared scheduler/queue with per-tenant accounting or partition into a finite number of groups.

### Tenant Identity Must Be Trustworthy

Quotas must bind to an authenticated and authorized tenant identity, not an unverified self-declared header. For unauthenticated requests, apply lightweight ingress limits by IP/network identity to protect authentication endpoints; apply tenant fairness after authentication. Never let callers choose arbitrary tenant keys to bypass quotas.

## 5. Hierarchical Quotas

Quotas can be structured hierarchically:

```text
Service hard capacity
  |
  +-- Interactive workload budget
  |      +-- Tenant A share
  |      +-- Tenant B share
  |      +-- Tenant C share
  |
  +-- Background workload budget
  |      +-- Tenant A share
  |      +-- Tenant B share
  |
  +-- Control-plane reserved budget
```

Operations must pass all relevant limits: global service cap, workload class cap, tenant cap, and destination cap. Child quotas must not sum above the parent quota if they act as independent hard reservations.

Hierarchical quotas prevent a tenant from exceeding its share within a workload and stop background jobs from stealing interactive capacity. Explicitly define which quota slices are reserved and which are borrowable.

## 6. Hard Quotas, Soft Shares, and Borrowable Capacity

Three concepts should stay distinct:

- **Hard quota:** a maximum ceiling that cannot be exceeded, even when other capacity is idle.
- **Reserved/minimum share:** capacity guaranteed to a group during contention.
- **Soft share/weight:** target ratio when multiple groups have demand; allows using another group's idle capacity.

For example, a service has 100 worker permits: critical reserves 20; interactive has weight 3; batch has weight 1. When both have backlogs, the remaining capacity splits 3:1. If batch has no work, interactive can use the spare capacity as long as it stays under hard caps and does not touch critical's reserve.

Borrowing must never turn into indefinite resource retention. When the owning group reclaims capacity, running tasks may finish, new admissions throttle, or tasks get preempted if semantics allow safely.

## 7. Weighted Fair Sharing

When groups have continuous demand, weighted sharing distributes capacity proportionally by weight. If shared capacity is `C` and groups have weights `w_i`, the approximate target share is:

\[
share_i = C \times \frac{w_i}{\sum_j w_j}
\]

Example with 80 permits and three tenants weighted 5, 3, and 2:

| Tenant | Weight | Target Share |
|---|---:|---:|
| A | 5 | 40 permits |
| B | 3 | 24 permits |
| C | 2 | 16 permits |

These targets apply when all groups have sufficient demand. If tenant C needs only 4 permits, the remaining 12 permits can be borrowed by other groups under a work-conserving policy. Do not leave quota rigidly idle if contracts do not require reserved isolation.

### Weights Are Not Absolute CPU Percentages

Weights in an application scheduler typically govern task selection turns or cost units, not direct OS CPU shares. CPU scheduling also depends on container quotas, runnable threads, native work, GC, and other processes. To enforce CPU isolation, combine with cgroup/container CPU controls or separate worker pools.

## 8. Weighted Fair Queuing and Deficit Round Robin

With variable-cost tasks, task-count round-robin can be unfair. One tenant sending 100 tiny tasks and another sending 100 huge tasks receive equal turns despite vastly different resource times.

**Weighted Fair Queuing (WFQ)** assigns virtual finish times based on cost and weight, then prioritizes tasks with smaller finish times. This is a helpful conceptual model for fair scheduling; real implementations must handle arrival times, active flows, and cost estimates.

**Deficit Round Robin (DRR)** maintains a deficit counter per flow:

1. Each round, add a weight-proportional quantum to active flows.
2. If the head task's cost does not exceed the deficit, pick the task and subtract its cost from the deficit.
3. If the deficit is insufficient, move to the next flow; the deficit carries over to the next round.
4. Repeat while worker capacity remains.

DRR scales well across many flows with uneven costs because it avoids sorting all tasks by virtual finish time. Cost estimates must be consistent; for streaming tasks, updates can reflect actual bytes/CPU within a max bound.

### Quantum Example

Suppose flow A has weight 2, flow B has weight 1, and base quantum is 10 cost units:

| Round | Added to A | Added to B |
|---|---:|---:|
| 1 | 20 | 10 |
| 2 | 20 | 10 |
| 3 | 20 | 10 |

If A's task costs 15, A runs one task in the first round with 5 deficit remaining. If B's task costs 15, B accumulates deficit across rounds before running. Long-term service approaches the weight ratio, though individual short windows are not identical.

## 9. Round-Robin Is Insufficient When Costs Differ

Plain round-robin alternates task by task:

```text
A1 -> B1 -> C1 -> A2 -> B2 -> C2 -> ...
```

It is fair by turn count, not by bytes, CPU time, or connection hold time. If A1 takes 1 ms and B1 takes 2 seconds, equal turns do not mean equal resource shares.

Use weighted round-robin when costs are fairly uniform, or DRR/WFQ when costs vary. For CPU-bound tasks, measure/estimate CPU units; for memory, enforce a separate retained-byte budget rather than forcing everything into a single scalar cost.

## 10. Max-Min Fairness

Max-min fairness increases allocations for the least-served groups first until they reach their demand or cap; leftover capacity is divided among remaining groups. This prevents small-demand groups from being starved by large-demand groups.

Example with 100 units of capacity and three tenants with max demands of 10, 30, and 100:

1. Raise shares evenly; once each hits 10, A meets its demand and stops at 10.
2. 70 units remain for B and C; add 20 more evenly so B meets its demand of 30.
3. The remaining 30 units go to C, yielding A=10, B=30, C=60.

Max-min fairness works well for byte or concurrency quotas when ensuring small groups get served. With priorities/weights, weighted max-min can be used; document exact policies to avoid false expectations of equal shares.

## 11. Priority Scheduling and Starvation

Priority selects critical workloads first, but strict priority can prevent lower classes from ever running if higher classes continuously receive new tasks.

Example:

```text
P0: P0 P0 P0 P0 P0 P0 ...
P1: P1 P1 P1 ...
P2: P2 P2 ...

Strict priority may keep selecting P0 indefinitely.
```

Solutions:

- Priority aging: boost effective priority with wait time.
- Weighted service: guarantee a minimum worker/time ratio for lower classes.
- Reserved slots: critical work gets a guaranteed share without taking the entire pool.
- Admission caps: rate-limit P0/P1 so other classes have opportunities.
- Deadline-aware selection: drop stale tasks instead of keeping them forever.

Do not age tasks that have passed their deadline or are no longer valuable. Fairness does not require running every task; it requires a clear policy for eligible tasks.

## 12. Aging Must Be Bounded and Controllable

Aging boosts priority over wait time to reduce starvation, but unbounded aging lets old bulk tasks overtake fresh critical requests.

Policies need:

- A maximum effective priority or aging cap.
- Aging only for tasks with valid deadlines that are not cancelled.
- Preserving hard priority classes for safety-critical operations if contracts require.
- Monotonic in-process enqueue timestamps.
- Monitoring oldest age per class and priority promotion counts.

Never mutate a comparator field of an element sitting inside a priority heap unless the data structure re-heapifies automatically; compute effective priority on dequeue or use an aging-aware scheduler.

## 13. Concurrency Fairness

Concurrency limits bound active operations. You can configure:

- Global max active operations.
- Per-tenant max active operations.
- Per-class max active operations.
- Per-destination max active calls.
- Per-resource max simultaneous allocations.

For example, 100 global active permits: tenant A max 30, tenant B max 30, tenant C max 20; the remaining 20 permits form shared capacity. If tenant A holds 30, it cannot consume the shared slice beyond policy. When B/C do not use their full quotas, A can borrow spares if permitted.

Concurrency fairness does not guarantee CPU fairness. A tenant running 10 CPU-heavy operations can consume far more CPU than a tenant running 30 I/O-bound operations. Bound worker/CPU-intensive classes separately and monitor service time.

## 14. Semaphore Fairness in Java

`Semaphore` offers a constructor supporting fair mode:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore permits = new Semaphore(20, true);
try {
    if (permits.tryAcquire(0, TimeUnit.NANOSECONDS)) {
        try {
            callDownstream();
        } finally {
            permits.release();
        }
    } else {
        rejectOrDefer();
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    rejectOrCancel();
}
```

A fair semaphore favors longer-waiting threads when granting permits according to semaphore rules, though fairness adds overhead and does not provide per-tenant fair share. The zero-argument `tryAcquire()` overload can barge ahead of waiting threads and ignores fairness; timed overloads such as `tryAcquire(0, TimeUnit.NANOSECONDS)` honor fairness but can throw `InterruptedException`.

Permits must be released exactly once after the operation genuinely stops. Never release immediately on caller timeout if background I/O still consumes capacity.

## 15. Fairness Across CPU and Worker Pools

CPU-bound and blocking I/O behave differently:

- CPU-bound work must cap runnable workers close to actual CPU quotas.
- Blocking I/O may need more concurrent tasks than cores, while bounding downstream connections and memory.
- GC, TLS, decompression, and serialization also consume CPU outside business workers.
- Container CPU quotas/throttling can lengthen service times even when host CPU utilization is low.

Separate executors for CPU-intensive, blocking I/O, and background work. Each executor gets its own worker count and bounded queue; total thread/queue memory remains within the process budget.

Never use an unbounded cached thread pool to isolate blocking work. It can spawn thousands of platform threads when a downstream slows down.

## 16. Fairness Across Memory and Byte Budgets

Memory is not shared fairly by task count alone. One tenant can hold a few tasks each retaining hundreds of MiB.

Enforce:

- Per-request max retained bytes.
- Per-tenant in-flight byte quotas.
- Per-workload-class byte budgets.
- Global heap/direct memory operational budgets.
- Queue byte budgets and active byte budgets.
- Expanded/decoded byte limits at each pipeline stage.

Byte reservations should be acquired before materializing large payloads and released when ownership ends. If payloads grow during streaming, reserve incremental bytes before reading/allocating the next chunk.

### Do Not Treat Estimates as Hard Guarantees

Retained-byte estimates can drift due to object graphs, duplicate buffers, parser overhead, and allocators. Combine conservative estimates, hard per-stage byte caps, and telemetry. When actual usage exceeds estimates, reserve more or abort the operation rather than allocating unboundedly.

## 17. Fairness for Connection Pools

A shared connection pool can be monopolized by one tenant holding connections for long periods. Options:

- Per-tenant concurrent lease caps.
- Per-destination bulkheads.
- Weighted semaphores before pool acquisition.
- Dedicated pools/clients for workloads with strict isolation requirements.
- Max lease durations or query/request deadlines.
- Admission gated on pool pending waits and active/idle states.

Separate pools improve isolation, yet can cause fragmentation: pool A runs dry while pool B sits idle, and aggregate server connections rise. Use separate pools only with clear isolation needs and verified total max connections.

With HTTP/2/gRPC, connections multiplex streams; fair sharing generally requires capping concurrent streams or request permits rather than socket counts alone.

## 18. Do Not Hold Resources While Waiting in Schedulers

Waiting tasks should retain small metadata and bounded payloads, never connection leases or file handles before needed:

- Enqueue operations first; acquire connections when a worker actually starts.
- Do not open files/temp files before acquiring disk quotas and worker slots.
- Never hold semaphore permits during backoff or delayed retries.
- Never keep direct buffers after consumers finish.
- When tasks are dropped/rejected/expired, release byte reservations and payload ownership.

This is vital for effective fairness: a tenant must not lock up scarce resources merely by enqueueing many tasks and waiting.

## 19. Fairness Across Disk, File Descriptors, and Sockets

Operating system resources also require quotas:

| Resource | Fairness/Isolation Policy |
|---|---|
| File descriptors | Per-workload open-file caps, global FD headroom, close idle handles |
| Temp disk | Per-tenant byte/file quotas, TTL cleanup, global disk reserve |
| Sockets | Per-destination connection caps, per-tenant stream/concurrency caps |
| Ephemeral ports | Reuse persistent clients, rate-limit connection creation, avoid churn |
| Native memory | Per-class direct buffer budgets, allocator metrics, bounded in-flight buffers |

Not every FD maps directly to a single tenant; a shared client socket can serve many tenants. Enforce quotas at the layer with actual ownership, such as concurrent streams or request permits.

## 20. Fairness Between Interactive and Background Work

Background tasks can usually be deferred, while interactive requests carry short deadlines. Use separate workload classes:

- Interactive: latency-sensitive, short bounded queue, fail fast when out of capacity.
- Background: durable/bounded queue, low concurrency, pause when interactive saturation rises.
- Bulk: bounded batch size and worker count, chunkable.
- Best effort: drop/coalesce when capacity is scarce.

Background tasks should not share an unbounded executor with request threads. When sharing pools, interactive traffic can get stuck behind bulk queues; use bulkheads or class-aware schedulers.

## 21. Work-Conserving Scheduling

A work-conserving scheduler never leaves workers idle if eligible tasks are waiting, even when one group's soft quota is exhausted while another group has no demand. Still, hard quotas and reserved shares must hold.

For instance, tenant A has a soft share of 40 permits but uses only 10; tenant B has a soft share of 30 and wants 40. The scheduler can let B borrow 10 unused permits from A, provided new demand from A stops new admissions for B or drains per policy.

Borrowing must specify:

- Which capacity is borrowable and which is hard-reserved.
- Whether preemption applies or reclamation happens on permit release.
- Maximum duration borrowed permits may be held.
- Behavior when the quota owner returns.
- Guarantees that global caps are never exceeded.

Never preempt active connections or transactions without safe semantics; typically, stop new admissions and let current leases finish.

## 22. Isolation via Bulkheads

Bulkheads partition resources into regions so failures or traffic spikes in one group do not exhaust total capacity:

- Dedicated executors for blocking I/O and CPU-heavy work.
- Separate semaphores per downstream.
- Separate queues/byte budgets for background/bulk work.
- Separate connection pools for dependencies requiring isolation.
- Per-tenant concurrency caps.

Bulkheads shrink blast radius, but add overhead and can leave capacity idle inside a partition. Combine reserved shares with borrowable capacity where suitable.

## 23. Fairness Across Multiple Replicas

Per-process quotas multiply by replica count. If each replica grants tenant A 20 permits and there are 10 replicas, the aggregate cap reaches 200 permits. Under autoscaling, shares shift as well.

Strategies:

- Divide global quotas by replica count and update as replicas scale.
- Use gateways or distributed quota coordinators.
- Apply destination-side limits if downstreams support them.
- Keep local emergency caps when coordinators fail.
- Use consistent hashing/partitioning when tenant affinity fits.
- Account for rollout surges and old/new replica overlap.

Distributed limiters are dependencies needing timeouts, failure policies, metrics, and clock/consistency assumptions. Fail-open risks overload; fail-closed risks blocking all traffic. Local fallbacks must enforce hard caps.

## 24. Distributed Fairness and Approximate Accounting

Achieving exact fleet-wide fairness often incurs coordination overhead and latency. Many systems use approximate quotas:

- Each replica obtains a short-lived quota lease from a coordinator.
- Replicas enforce quotas locally without per-request round-trips.
- Quotas refresh periodically and carry expirations.
- If a replica loses contact, it stops issuing new quota or falls back to a conservative local cap.

Approximate quotas may slightly overshoot during lease overlap or replica membership changes. If a downstream has an absolute hard limit, place final enforcement at the gateway/dependency or leave safety margins in split quotas.

## 25. Fairness and Deadlines

Fairness does not mean holding tasks indefinitely while waiting for turns. Tasks require deadlines/TTLs:

- Drop tasks whose deadlines expired before scheduling.
- Prefer tasks with enough useful time remaining, not simply the oldest task.
- Never hold worker/connection permits while waiting in line.
- If quota will not become available before the deadline, reject/defer per contract.
- Apply aging only to still-valid tasks.

Across differing SLAs, weighted fair scheduling can incorporate deadline class as an input without replacing deadline enforcement. A P0 task past its deadline may still need to fail fast rather than run.

## 26. Priority Inversion and Lock Contention

Priority inversion occurs when a high-priority task waits on a resource/lock held by a low-priority task. For example, a low-priority background task holds a mutex for a long time; an interactive request stalls even with free CPU.

Reduce risk:

- Keep critical sections short and never make network/database calls while holding locks.
- Avoid locks shared across workload classes whenever possible.
- Use immutable snapshots or message passing where appropriate.
- Never hold locks while waiting on queues, semaphores, or futures.
- Monitor lock wait times and contention.
- On platforms/runtimes supporting priority inheritance, understand limitations and never assume the JVM automatically resolves every priority inversion.

Java thread priorities do not guarantee business-level priority or fair scheduling. Do not rely on `Thread.setPriority()` for tenant isolation.

## 27. Fairness and Lock/Semaphore Ordering

Fair locks can reduce starvation, but typically reduce throughput and do not guarantee fairness across multiple locks/resources. `ReentrantLock(true)` favors longer-waiting threads on lock grant, yet OS schedulers and reentrant acquisitions still influence behavior.

Never hold a fair lock while performing I/O. If multi-resource reservation is needed, hold the lock only for a brief check-and-reserve step, then release before executing the task. Maintain consistent lock ordering to prevent deadlocks.

## 28. Adaptive Weights and Quota Changes

Weights/quotas can change by service tier, contract, or operational state, but should not thrash per request.

Rules:

- Update weights via a versioned/audited control plane.
- Bound min/max weights and total reserved shares.
- Ramp changes gradually to avoid sudden queue reordering.
- When lowering quotas, do not revoke in-use permits if resources cannot be safely preempted.
- Never let tenants raise their own weights via request metadata.
- Provide fallback policies when config refreshes fail.

An adaptive controller can reduce background weights when interactive latency climbs, provided it enforces hysteresis and hard safety bounds. Never let noisy metrics flip weights continuously.

## 29. Observability for Fairness and Isolation

Measure by workload class, tenant tier, and resource dimension. Avoid unbounded raw user ID or tenant ID labels; aggregate by top-N, tier, or bucket instead.

| Metric | Meaning |
|---|---|
| Resource usage by tenant/class | Bytes, permits, connections, or worker time per group |
| Granted vs. requested share | Quota/weight fulfillment level |
| Queue wait by class | Which groups wait longest |
| Oldest task age | Starvation/stale backlogs |
| Rejection by quota reason | Hard cap, tenant cap, deadline, destination cap |
| Active concurrency | Operations holding permits |
| CPU/worker time by class | Actual cost per group |
| In-flight bytes by tenant/class | Memory fairness |
| Connection lease duration | Which groups hold pools longest |
| Borrowed capacity | Soft capacity currently borrowed by other groups |
| Priority promotion/aging | Tasks promoted in priority |
| Starvation duration | Time a group has demand without getting served |
| p95/p99 by workload class | Relative quality of service |

### Fairness Index

Jain's fairness index can gauge balance among groups eligible under equal terms:

\[
J(x) = \frac{(\sum_i x_i)^2}{n \times \sum_i x_i^2}
\]

Values near 1 indicate balanced allocation on the chosen metric. However, this index does not say whether equal shares match policy; when tenants have different weights, normalize `x_i` by target share before comparing. Do not use a single composite fairness index to hide saturation on a specific resource.

## 30. Investigation Runbook for Noisy Neighbors or Starvation

1. Identify the affected tenant/workload class and the relevant resource dimension.
2. Compare requested, granted, active, queued, and rejected counts per group.
3. Inspect cost distributions: bytes, CPU time, connection hold time, and task duration.
4. Check global caps, per-tenant quotas, weights, and reserved shares.
5. Determine whether strict priority or queue ordering is causing starvation.
6. Check stale tasks, deadlines, cancellations, and retry backlogs.
7. Verify whether resources are held while waiting in queues/backoff.
8. Check semaphore/lock fairness and contention durations.
9. Compare per-process usage with fleet-wide usage during autoscaling.
10. Test adjusted weights/quotas or split bulkheads in load tests before rolling out.

Do not raise one tenant's quota if global capacity or downstreams lack headroom. If a tenant exceeds its contract, enforce quotas/policies; if critical workloads starve due to scheduling, fix scheduling semantics.

## 31. Testing Fairness and Isolation

Tests should cover:

1. Two tenants under load with equal weights.
2. Tenants weighted 5:3:2 with continuous sufficient demand.
3. One idle tenant to verify work-conserving borrowing.
4. Large burst tenant competing against a low-traffic tenant.
5. Widely varying task costs comparing round-robin against DRR/WFQ.
6. Continuous P0 arrivals checking P1/P2 starvation.
7. Aging with expired vs. valid deadlines.
8. Byte budgets when one tenant sends large payloads.
9. Long connection pool leases and per-destination caps.
10. Concurrent CPU-bound and blocking I/O workloads.
11. Multi-resource reservation rollback when one permit fails.
12. Cancellation/rejection/shutdown verifying release-once behavior.
13. Autoscaling changing replica counts and fleet quotas.
14. Distributed limiter unavailability and local fallback.
15. Lock contention/priority inversion in mixed workloads.

Measure useful throughput, p95/p99 per tenant/class, granted share vs. target, oldest wait, starvation duration, heap/direct memory, CPU time, connection hold time, and rejection reasons. Verify aggregate resource usage stays below global hard caps.

## 32. End-to-End Example: Interactive API and Report Batch

A service has 80 worker slots and 60 database connections. It serves a multi-tenant interactive API alongside background report exports. Reports hold workers and DB connections far longer than interactive requests.

Design:

1. Maintain a global hard cap of 80 workers and prevent all classes from exhausting the full cap simultaneously.
2. Reserve 20 worker slots for interactive; share the remainder via weighted allocation between interactive and batch according to demand.
3. Cap batch at 12 active jobs and 8 DB leases; interactive gets dedicated destination permits within the 60-connection total.
4. Enforce per-tenant active caps and in-flight byte budgets so one tenant cannot monopolize report workers.
5. Use a weighted fair/DRR scheduler for tenants with differing report costs.
6. Bound background queues by count and bytes; never hold DB leases while tasks wait.
7. When interactive latency climbs, throttle batch admission first; do not abort running transactions.
8. When batch has no demand, interactive can borrow spare shared capacity within the global cap.
9. Batch tasks carry deadlines/TTLs; expired tasks are dropped and reservations released.
10. Monitor queue wait, DB lease duration, worker time, in-flight bytes, and share per tenant.

Database connection limits must include other service connections and other replicas. If every replica has a 60-connection pool and 10 replicas run, the database can see 600 connections; local fairness does not automatically provide fleet-wide protection.

## 33. Review Checklist

When reviewing fairness/isolation, check:

1. Are fairness groups tenants, workload classes, routes, or destinations?
2. Are shared resources CPU, bytes, worker time, connection time, FDs, or disk?
3. Do cost estimates reflect task sizes and hold durations?
4. Are global hard caps, per-class quotas, and per-tenant quotas enforced?
5. Are reserved shares and borrowable capacity clearly separated?
6. Does borrowing support preemption; if not, what is the drain/stop-admission policy?
7. Is the scheduler work-conserving when a group is idle?
8. Can priority/aging cause starvation or breach hard caps?
9. Is fairness enforced by bytes/cost rather than request count alone?
10. Do CPU-bound, blocking I/O, and background workloads have proper isolation?
11. Are connection/file/socket/buffer ownerships held unnecessarily while waiting?
12. Are per-process quotas multiplied by replica counts?
13. Do distributed quotas have fallbacks and hard local caps?
14. Are granted share, queue wait, starvation, borrowed capacity, and hold time tracked?
15. Do load tests cover noisy neighbors, unequal costs, idle borrowing, and autoscaling?
16. Do rejection/cancellation/shutdown release reservations exactly once?

## 34. Key Takeaways

- Fairness allocates capacity according to policy; it does not mean splitting request counts equally.
- Isolation limits blast radius; fairness lets groups with demand share capacity by weights/quotas.
- One request can consume multiple resource types; count-based fairness fails when costs vary.
- Use hierarchical quotas, hard caps, reserved shares, and borrowable soft shares with clear semantics.
- Weighted fair scheduling, DRR, or max-min fairness outperform plain round-robin under varying costs.
- Strict priority can cause starvation; use reserved shares, weighted service, or capped aging.
- Fair semaphores/locks only govern ordering at the primitive scope, not business-level tenant fairness.
- Separate CPU-bound, blocking I/O, and background workloads; total threads/queues must stay bounded.
- Enforce byte budgets and per-tenant concurrency for heap/direct memory/connection pools.
- Never hold connection leases, file handles, or permits while tasks are merely waiting or backing off.
- Work-conserving borrowing utilizes idle capacity without ever exceeding global hard caps.
- Per-process quotas scale with replica count; critical dependencies may need fleet-wide quotas.
- Track granted shares, resource cost/hold times, queue waits, starvation, and p95/p99 by workload class.

Priority and fair allocation allow multiple tasks to share CPU, memory, threads, sockets, and connection pools without letting one workload overwhelm the entire service. When hierarchical quotas, cost-aware scheduling, bounded starvation controls, and policy-driven borrowing of idle capacity work together, systems maintain isolation while utilizing resources efficiently.
