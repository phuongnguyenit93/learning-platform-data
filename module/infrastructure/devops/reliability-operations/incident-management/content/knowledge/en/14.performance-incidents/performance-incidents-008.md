# Choosing Load Shedding, Scaling, or Feature Degradation Based on the Bottleneck

A sales campaign triples checkout traffic. Application CPU sits at only 55%, yet database connection pool wait times climb rapidly, queries hold locks longer, and payment timeout rates breach SLO. On-call doubles the application pod count to “add capacity”; each pod opens additional connections, pushing the database to its limit, worsening lock contention, and driving goodput even lower. Later, another group turns off product recommendations and reporting batches while capping checkout concurrency to match DB capacity. Although some secondary requests are deferred, core transactions start completing steadily.

This is a critical operational decision: **when a system is overloaded, scaling is not always the right answer.** You must find the true bottleneck, then choose between **scaling resources**, **cutting incoming load**, **shedding/degrading secondary features to protect core flows**, or combining several moves in a safe order. Scaling the wrong tier amplifies resource contention; unprioritized load shedding rejects critical customers; disabling features recklessly breaks business logic or product contracts.

This lesson belongs to the **Performance Incidents** chapter in **DEVOPS_INCIDENT_MANAGEMENT**. The goal is building capability across bottleneck investigation, impact classification, Incident Command, selecting and verifying mitigations, confirming recovery, communication, blameless postmortems, runbook improvements, and response drills.

**After this lesson, you will be able to:**

1. Distinguish **offered load, useful capacity, saturation, bottlenecks, headroom, and overload**.
2. Locate bottlenecks in CPU, memory, DB, network, queues, locks, caches, thread pools, or external dependencies.
3. Decide when to **scale up/out**, when to **rate-limit/admission-control/load-shed**, and when to **degrade or temporarily disable secondary features**.
4. Design concurrency limits, backpressure, bulkheads, priorities, and deadlines so one flow cannot topple the entire service.
5. Coordinate decisions using **user impact, goodput, correctness, fairness, capacity, and reversibility**, never a single isolated metric.

## 1. Goals of Overload Response

When a system lacks capacity, the goal is not simply keeping every endpoint returning HTTP 200. Responders must preserve **the highest-value outcomes** within resource limits and business policies.

A typical priority order is:

1. **Protect data safety and correctness:** prevent duplicate charges, lost orders, wrong inventory, data leaks, or broken invariants.
2. **Preserve core business flows:** high-value, tight-deadline operations such as checkout or transaction confirmation.
3. **Keep the system controllable:** reserve resources for health/control planes, telemetry, admin/incident operations, and rollback paths.
4. **Shed recoverable secondary load:** defer reporting, recommendations, batches, non-essential refreshes, or replayable tasks.
5. **Serve fairly within limits:** prevent one tenant, key, or client from monopolizing shared capacity if policy requires fairness.
6. **Restore fully in controlled steps:** relax limits and re-enable features with verification to prevent a second overload wave.

This ordering is a **decision framework**, not a uniform severity policy for every product. In healthcare, industrial control, or payments, business owners must define invariants and priority orders upfront.

## 2. Concepts That Must Stay Separate

| Concept | Meaning | Operational Question |
|---|---|---|
| **Offered load** | Demand sent to a system boundary, including retries if measured at that hop. | How much is genuine new demand vs retries/attempts? |
| **Accepted load** | Work admitted by the system under its contract. | How many requests were rejected by admission control? |
| **Throughput** | Work crossing a boundary per unit time. | Are we counting started, dequeued, responses, or business completions? |
| **Goodput** | Useful business outcomes completed accurately, usually in logical operations. | How many transactions actually succeeded? |
| **Capacity** | Load a configuration can handle under defined conditions and SLOs. | Capacity of CPU, DB, vendor, or the full user journey? |
| **Utilization** | Usage of a resource over a measurement window. | Is 80% CPU a bottleneck? Are there queues/waits and remaining headroom? |
| **Saturation** | Contention/waiting when a resource cannot satisfy demand immediately. | Are run queues, pool pending, queue depth, or lock waits rising? |
| **Bottleneck** | Component constraining goodput or latency of the whole path. | If we expand capacity here, do user outcomes actually improve? |
| **Headroom** | Remaining capacity usable safely before SLOs/guards break. | Can it absorb bursts, failovers, or losing a node? |
| **Load shedding** | Intentionally rejecting or dropping work to protect what remains. | Which work is rejected, who is affected, and will clients retry? |
| **Graceful degradation** | Reducing non-core quality/features while keeping critical journeys working. | Which features can degrade temporarily while honoring contracts? |
| **Scaling** | Changing resources or instance count to expand processing ability. | Which tier needs capacity, how long does it take, and what limits apply? |

**High CPU does not automatically prove CPU is the bottleneck.** A service at 35% CPU can fail to serve requests because it is blocked on DB locks or connection pools. Conversely, a worker at 90% CPU can be completely healthy if goodput and tail latency stay on target, no queue builds, and burst headroom remains.

## 3. Relating Load, Capacity, and Latency

In a simplified model with arrival rate \(\lambda\) and useful completion rate \(\mu\):

\[
\frac{dB}{dt}\approx\lambda-\mu
\]

Where \(B\) is backlog of the same work set. If \(\lambda > \mu\), backlog tends to grow. If \(\mu > \lambda\), backlog can drain, though retries, drops, expiries, and unfinished states still matter.

In steady state, Little's Law states:

\[
L=\lambda W
\]

Where \(L\) is average work in the system, \(\lambda\) is steady throughput, and \(W\) is average sojourn time. This explains why **rising latency expands concurrency**, though it cannot predict exact behavior while backlog grows or admission/rejection fluctuates.

### 3.1. Near-Ceiling Utilization Makes Tail Latency Sensitive

A worker pool with nominal capacity 1,000 jobs/s receiving 900 jobs/s has modeled utilization \(\rho = 0.9\). If bursts hit 1,100/s, backlog grows. Even below 1,000/s, service-time variance and lock contention can drive sharp p95/p99 spikes.

Never use a simple queueing formula to predict p99 without knowing **service-time distributions, concurrency, arrival patterns, batching, dependency waits, and scheduling**. Rely on load tests and production evidence for your request mix.

### 3.2. Capacity Must Be Tied to SLOs

Never say “the DB handles 5,000 QPS” without specifying:

- Query mix, read/write ratio, transaction size, index/cache state.
- p95/p99 latency and error rate while sustaining that throughput.
- Lock contention, pool wait, CPU, IO, replication lag.
- Background load, batches, backups, failover, connection counts.
- Data shape, deployment region, node count, and version.

**Useful capacity** is the load sustainable under defined SLOs and correctness rules—not peak RPS right before the process crashes.

## 4. Evidence-Based Bottleneck Identification

| Signals | Candidate Bottleneck | Evidence to Inspect | Common Mistake |
|---|---|---|---|
| CPU quota throttling, long run queues, core saturation, CPU hotspots. | CPU/compute. | Throttled time, runnable wait, per-core usage, flame graphs, goodput/core. | Adding pods when a dependency is the bottleneck. |
| RSS/cgroup memory near limit, GC pauses, high allocation rate, OOMs. | Memory/GC. | Heap vs native, GC pauses, RSS, memory pressure, allocation profile. | Scaling pods increases total memory pressure. |
| Rising pool pending/acquire wait, DB lock waits/query duration. | Database/connections/locks. | Query traces, active/pending connections, locks, DB CPU/IO/quotas. | Increasing pool size ignoring DB `max_connections`. |
| Rising worker queue/oldest age, busy or blocked workers. | Worker capacity or slow dependency. | Queue age, active/idle, task states, processing time, retry counts. | Adding workers when all just wait on the DB. |
| One Redis shard/partition/NIC far hotter than peers. | Hot shard/key or network. | Per-node ops, key distribution, bytes, packet drops, latency. | Trusting cluster-average CPU. |
| Vendor returns 429/503, rising latency, quota exhausted. | External dependency. | Provider rate limits, `Retry-After`, outbound concurrency, error classes. | Scaling callers overloads the vendor further. |
| Event-loop lag, thread pool starvation, rejected tasks. | Scheduling/threading/blocking. | Thread dumps, queue wait, blocked states, event-loop lag. | Looking only at total CPU. |
| Rising disk latency/IOPS/queue, slow `fsync`. | Storage. | IO wait, queue depth, throughput, latency, filesystem health. | Adding CPU/memory without fixing IO. |
| Packet loss, retransmits, resets, saturated bandwidth. | Network. | Per-interface bytes/drops, RTT, retransmits, DNS/TLS, routes. | Retrying harder over a packet-losing path. |
| Rising cache misses/fills/origin traffic. | Cache policy/origin path. | Per-layer hit/miss, origin fetches, evictions, stampedes. | Flushing caches or widening DB pools. |
| Both CPU and DB low while latency climbs. | Queueing in proxy, locks, external dependency, or scheduling. | End-to-end traces, pending requests, network spans, wait states. | Bumping every resource at once. |

### 4.1. Following One Logical Operation

A checkout may traverse:

~~~text
Client → Gateway → Checkout worker → Inventory → Payment → Database → Response
~~~

Watching only Checkout CPU misses a 2-second wait inside Inventory. Use **per-hop trace spans**, controlled correlation/logical operation references, and final business outcomes. Never place raw customer IDs, payment tokens, or order IDs into high-cardinality metric labels.

### 4.2. Separating Initial Cause from Cascading Symptoms

One DB query regression can trigger:

1. DB query time rises.
2. Connections stay held longer; pool pending rises.
3. Workers/threads wait on DB; queue age rises.
4. Timeouts and retries rise.
5. App CPU climbs from serialization/logging/retries; autoscaler adds pods.
6. DB connections and lock contention climb further.

CPU, queues, and retries all turn red, yet **query regression/DB saturation** may be the initial bottleneck. Trace timelines before scaling.

## 5. Decision Matrix: Scale, Shed, or Degrade?

| Option | Appropriate When | Inappropriate When | Success Measured By |
|---|---|---|---|
| **Scale up** (more CPU/memory/IO on instance/node) | Local resource genuinely constrained and workload scales vertically. | Bottleneck is quota/lock/dependency, or node is at physical cap. | Goodput rises, latency/errors meet SLO, no downstream congestion. |
| **Scale out** (more instances/workers/replicas) | Workload parallelizes cleanly, stateless/partitionable, dependency has headroom. | Single partition/DB/vendor bottlenecks, unshared state, replicas add contention. | Goodput scales near expectations, per-instance load drops, dependencies hold. |
| **Load shedding / admission control** | Offered load exceeds capacity; priority flows must be protected. | No fairness policy, or unbounded client retries trigger storms. | Core goodput stabilizes; rejected demand measured with clear client behavior. |
| **Graceful degradation / feature shedding** | Secondary features consume scarce resources or non-essential dependencies. | Disabling breaks core correctness, security, or contracts. | Core flow recovers; feature state published and tested. |
| **Backpressure / throttling** | Upstream can slow down while keeping work within deadlines. | Upstream queues lack capacity/TTL or producers cannot be throttled. | Backlog stops growing uncontrollably; E2E and deadlines hold. |
| **Traffic routing / failover** | One region/cluster/node fails; target has capacity and consistent data. | Target also lacks headroom or shifting splits state. | Load balances cleanly without duplicate/lost state. |
| **Rollback** | Regression tied to specific change with safe reversal path. | Schema/data incompatibility or rollback introduces higher risk. | Bottleneck clears; correctness and dependency health recover. |

An incident may require **combining options simultaneously**: throttle low-priority traffic, scale stateless workers at the right tier, turn off recommendations, and cap checkout concurrency. Every action needs an owner, scope, approval, rollback, and post-change measurement.

## 6. When to Scale Up?

Scaling up expands a specific instance/node's CPU, RAM, disk IOPS, or network capacity.

**Appropriate when:**

- Per-core CPU/run queues or memory pressure prove local resource limits.
- The workload can exploit extra resources on the same instance.
- Resizing causes no unacceptable downtime or risk.
- Downstream tiers have sufficient capacity for higher throughput.

**Use caution when:**

- The database is already lock/IO/quota-bound.
- The instance has a single-threaded hot path; extra cores add no throughput.
- Extra RAM merely enlarges caches while OS/node memory pressure stays high.
- Resizing forces restarts, wiping warm caches or triggering failovers.
- Resource expansion blows budgets or hits licensing/quota walls.

### Example

An image-processing worker hits 95% CPU, heavy throttling, and rising queue age; jobs are independent, and DB/vendors have headroom. Scaling from 4 to 8 vCPUs can lift throughput. Measure **goodput per core, job p95, queue age, memory, and downstream load** before/after.

If CPU is 35% and thread dumps show 70% of threads waiting on DB connections, scaling worker CPU yields no gain.

## 7. When to Scale Out?

Scaling out adds replicas, consumers, or partitions for parallel execution. Effectiveness depends on **work parallelizability and shared bottlenecks**.

### Preconditions to Verify

1. Work distributes across instances without breaking ordering or consistency.
2. Load balancers/queues spread load evenly with no hot key/partition pinning one worker.
3. DB, cache, broker, vendor, network, and connection limits retain headroom.
4. New replicas become ready fast enough; warm-ups avoid cache stampedes.
5. Autoscalers/manual scaling stay within pool/concurrency budgets.
6. A rollback or scale-down path exists if dependencies worsen.

### Scaling Is Not Always Linear

If 10 workers process 500 jobs/s, scaling to 20 workers **does not guarantee 1,000 jobs/s**. A shared DB might cap out at 600 jobs/s; lock contention and pool waits halt gains there. In some cases, adding workers drops goodput.

### Calculating Concurrency Limits Against Dependencies

Suppose the DB has a verified budget of **600 concurrent queries** for this service, while peer services consume 400. If each app pod opens up to 100 connections across 10 pods, configuration allows 1,000 app connections. Adding pods never adds DB capacity. Enforce **global/service pool budgets, per-pod caps, admission limits, or connection proxies**.

## 8. When to Shed Incoming Load?

Load shedding intentionally rejects or defers part of incoming work when **accepting everything would prevent serving critical flows**.

### 8.1. Admission Control at the Right Boundary

Controls can sit at:

- Edge/API gateway: rate limits by route, tenant, client, or token.
- Application: concurrency caps before expensive handlers.
- Queue producer: refuse enqueues beyond capacity/deadlines.
- Worker: cap concurrent executions per dependency.
- Dependency client: cap outbound concurrency and retry budgets.

**Rejecting earlier saves more resources**, provided the boundary understands authorization, fairness, and contracts. Before accepting a logical operation, track **rejected demand** separately; once accepted and promised async execution, never silently drop jobs.

### 8.2. Rate Limits and Concurrency Limits Differ

| Mechanism | Constrains | Best Fit For |
|---|---|---|
| **Rate limit** | Requests per time interval, e.g., 100/s. | Curbing bursts/abuse, client/tenant quotas. |
| **Concurrency limit** | In-flight requests/jobs, e.g., max 40. | Protecting DB pools, thread pools, or vendor connections. |
| **Queue capacity limit** | Queued item count or bytes. | Preventing unbounded backlog, protecting memory and deadlines. |
| **Token bucket** | Average rate plus burst token allowance. | Permitting bounded short bursts. |
| **Leaky bucket / fixed pacing** | Smooth steady output rate. | Smoothing traffic to fragile dependencies. |

A 10 ms lightweight request and a 5-second heavy request have vastly different costs. **RPS-only rate limits** often fall short; consider weighted cost classes, concurrency caps, or per-operation budgets.

### 8.3. Fairness and Tenant Isolation

If one tenant generates 80% of traffic and consumes all concurrency, other customers starve. Apply:

- Per-tenant quotas and **global safety caps**.
- Weighted fair queueing or priority-based round-robin.
- Separate burst, concurrency, and backlog caps.
- **Aging** policies so low-priority jobs do not starve indefinitely.
- Business/deadline priority rules approved by product owners.

Never turn raw tenant/user IDs into unbounded metric labels; use bounded dimensions and access-controlled logs for deep dives.

## 9. Load Shedding: Intentional and Explainable Rejection

### 9.1. Work Classes Eligible for Shedding

| Work Class | Examples | Candidate Actions | Guards |
|---|---|---|---|
| **Secondary async work** | Analytics, event enrichment, email digests. | Defer, throttle concurrency, bound queues. | Retention, deadlines, DLQs, backlog owner. |
| **Auxiliary features** | Recommendations, personalization, previews, related items. | Temporarily disable or return simple fallback. | Never compromise core business logic or permissions. |
| **Expensive non-essential requests** | Large exports, ad-hoc reports, full scans. | Quotas, explainable rejections, defer batches. | User notice, quota fairness; never drop committed jobs. |
| **Retryable/polling traffic** | Client retries, overly frequent polling. | Cap retries/polling, `Retry-After`, backoff. | Idempotency and clear operation status. |
| **Untrusted workloads** | Bots/abuse or malformed requests. | WAF/rate limits/policy blocks. | Guard against false positives; keep audits. |
| **Non-urgent background refresh** | Cache warming, recomputes, prefetching. | Throttle/pause per origin budget. | Avoid cold-cache bursts upon re-enabling. |

Never arbitrarily shed **already-accepted transactions, reconciliation data, security/audit logs, or regulatory obligations**. When deferring, preserve status, deadlines, owners, and user notices.

### 9.2. Shedding by Priority Tier

An illustrative tier model:

| Tier | Scope | During Overload |
|---|---|---|
| **P0 — Control/safety** | Health, control plane, security, rollbacks, essential telemetry. | Keep reserved capacity; never lose system control. |
| **P1 — Core transactions** | Required login, checkout, payment status, core transactions. | Protect within safe limits; cap concurrency to match downstream. |
| **P2 — User-facing secondary** | Search facets, recommendations, related items, previews. | Degrade/fallback, throttle, or defer. |
| **P3 — Background/optional** | Analytics, batches, non-essential prewarming, exports. | Pause/bound queues; drain afterward. |

This is an **illustrative tiering**, not a default severity/priority policy. Security audits or financial reconciliation may outrank P2/P3. Business owners must define ordering and deadlines upfront.

### 9.3. Returning Semantically Accurate Rejections

When rejecting pre-acceptance:

- Use contract-compliant statuses: **429** for quotas/rate limits or **503** for temporary overload.
- Include `Retry-After` when giving valid retry windows; clients still need jitter/deadlines.
- Return machine-readable error codes and correlation/reference IDs.
- Discourage immediate or infinite retries.
- Track rejected logical demand separately from server errors and business failures.

Once a request returns **202 Accepted** and commits to async execution, retain durable state or deliver final outcomes. Never silently delete queued jobs and call it admission control.

## 10. Graceful Degradation: Keep Core Journeys Alive, Reduce Extras

Graceful degradation ensures a service preserves **useful core functionality** when dependencies or resources degrade.

### Examples

| Under Overload | Feature to Degrade | Journey Invariants to Preserve |
|---|---|---|
| Recommendation service slow. | Hide “similar items,” return defaults, or omit block. | Prices, stock, and checkout buttons still use authoritative sources. |
| Search facets overload DB. | Temporarily drop advanced filters or cap facet count. | Basic search and access controls stay accurate. |
| Analytics pipeline backlogged. | Defer enrichment/reporting. | Mandatory transaction events still record per policy. |
| Image transform failing. | Serve original or pre-cached resized assets. | Never leak private assets or skip auth checks. |
| Profile personalization slow. | Serve default layout. | Never mix user/tenant data. |
| Heavy export/report scans. | Queue, quota, or temporarily reject new exports. | Already-accepted exports keep status without data loss. |
| External ratings API slow. | Omit ratings or show recent cached values if permitted. | Never fabricate ratings or misattribute sources. |

### 10.1. Feature Flags for Degradation Modes

Effective degradation flags require:

- **Clear name and scope:** route, tenant, region, feature, activation reason.
- **Owner and approver:** who can toggle during incidents.
- **Safe defaults:** fallback behavior if the flag service becomes unreachable.
- **Expiration/TTL:** prevents forgotten permanent degradation post-incident.
- **Telemetry:** enabled/disabled state, fallback counts, user impact, dependency load.
- **Rollback/restore:** re-enable criteria and verifying owner.

Avoid dozens of independent flags creating untested state combinations. Prefer **versioned degradation profiles** disabling tested bundles of secondary features.

### 10.2. Never Degrade into Wrong Data

For instance, when Inventory slows down, defaulting to “in stock” to keep checkout moving risks overselling. Safer fallbacks include **holding stock confirmation and asking users to retry later**, or bounding transactions via an authoritative reservation mechanism. Graceful degradation must preserve invariants even when some users wait or see temporary states.

## 11. Concurrency Limits and Bulkheads

Bulkheads isolate resources across flows, tenants, or dependencies so one congested track cannot starve all threads, connections, or memory.

### 11.1. Concurrency Partitioning Example

Suppose a service has 100 worker slots:

| Workload | Illustrative Budget | Goal |
|---|---:|---|
| Checkout core | 50 | Protect core transactions. |
| Product/search reads | 25 | Serve reads with dedicated quota. |
| Recommendations | 10 | Degradable when slow. |
| Background jobs | 10 | Keep batches from exhausting slots. |
| Control/operations reserve | 5 | Preserve health/incident controls. |

Numbers are purely illustrative. Account for **service time, dependency pools, CPU/memory, fairness, and bursts**. Never allocate 100 slots per service while forgetting they share a 60-connection database budget.

### 11.2. Concurrency Limits Should Follow Dependencies

A checkout request may require:

- One DB connection during the transaction.
- One outbound payment call.
- One inventory call.
- One or more cache lookups.

Global worker caps fail if **payment concurrency** is the true bottleneck. Per-dependency **semaphores/connection budgets** may be needed—carefully avoiding deadlocks where request 1 holds semaphore A waiting for B while request 2 holds B waiting for A. Enforce acquisition order, timeouts, releases, and cancellations.

### 11.3. Circuit Breakers and Bulkheads Differ

| Mechanism | Prevents What? | Example |
|---|---|---|
| **Bulkhead** | One workload consuming another's resources. | Recommendations capped at 10 worker slots. |
| **Concurrency limiter** | Too many in-flight calls to one dependency. | Payment client capped at 40 concurrent calls. |
| **Circuit breaker** | Hammering a failing/unavailable dependency. | Open breaker when errors/latency trip policy. |
| **Rate limiter** | Arrival rate exceeding boundary limit. | 300 calls/s matching vendor quota. |
| **Queue bound** | Unbounded queued item/byte growth. | Reject new jobs when queue hits limit. |

These tools complement one another. Circuit breakers fail fast without guaranteeing fairness; bulkheads do not lower RPS on their own; rate limiters do not cap in-flight concurrency when service time climbs.

## 12. Backpressure: Signaling Upstream When Downstream Falls Behind

Backpressure is how downstream **signals or forces upstream to slow down** when unable to safely accept more work.

### 12.1. A Flow with Backpressure

~~~mermaid
flowchart LR
    P["Producer / API"] --> A["Admission + bounded queue"]
    A --> W["Workers with concurrency limit"]
    W --> D["Dependency"]
    D -->|"Sufficient headroom"| W
    W -->|"Wait/queue full"| A
    A -->|"Slow down / 429 / 503 / defer"| P
~~~

If producers ignore signals and retry immediately, backpressure degrades into a **retry storm**. Contracts must define:

- Flow-control status/error codes or signals.
- `Retry-After`/backoff and total deadlines.
- Queue max size/age/retention and full-queue behavior.
- Client cancellation and user-abandonment handling.
- Which work is accepted vs rejected.

### 12.2. Queues Are Not Infinite Capacity

Queues absorb short bursts, not sustained \(\lambda > \mu\). If arrivals hit 1,000/s and workers finish 700/s, backlog grows 300/s. A 100,000-job queue hits capacity in ~333 seconds under that simple model. Account for **deadlines, oldest age, byte sizes, and priority work**.

### 12.3. When Queues Fill

Options include:

- **Reject before enqueue** returning contract-compliant status.
- **Pause producers** via genuine flow control.
- Reserve slots for approved priority classes.
- Spill to **durable storage** only after proving capacity, retention, and consistency.
- Halt non-essential batches.

Never silently drop accepted jobs, payments, or security/audit events.

## 13. Autoscaling: Faster Does Not Equal Safer

Autoscalers typically read CPU, memory, queue depth, concurrency, or custom metrics. When the metric misses the true bottleneck, autoscaling **reacts wrongly**.

### 13.1. Common Autoscaling Traps

| Situation | What Autoscaler Might Do | Consequence |
|---|---|---|
| DB overloaded, app CPU low. | Stay flat on low CPU or scale on queue depth. | Adding pods adds DB connections. |
| Queue depth grows due to slow DB. | Scale workers aggressively. | More workers wait on DB; contention worsens. |
| Cold L1 caches on new pods. | Rapid scale-out. | Misses hammer L2/origin; warm-up stampede. |
| Vendor rate-limiting. | Scale callers on high latency/queues. | Outbound calls and 429s climb. |
| Slow startup/cold start. | Add replicas after spike ends. | Capacity arrives late, wastes cost, then flaps down/up. |
| Retry storm drives high RPS. | Scale on RPS. | Scales caller capacity for retries rather than real demand. |
| Single hot partition. | Add consumers. | Parallelism stays flat; new consumers sit idle. |

### 13.2. Scaling on the Right Signals

Combine **queue age, logical goodput, in-flight concurrency, and real resource saturation**, guarded by dependency checks:

- Scale workers on rising queue age **only if** DB/vendors retain headroom.
- Never scale outbound payment concurrency past vendor quotas.
- Cap `maxReplicas` via the **connection budget**.
- Rate-limit cache warm-ups rather than prefetching entire keyspaces at startup.
- Configure cooldowns/hysteresis to prevent flapping.

Autoscalers **execute policy**; they never replace operators diagnosing bottlenecks and business priorities.

### 13.3. Scaling Down Also Carries Risk

Scaling down too quickly after backlog clears can reignite queues; dropping pods chills L1 caches, triggers consumer rebalances, or drops sessions. Always:

- Step down gradually on metrics rather than dropping all at once.
- Wait for queue age, goodput, and headroom stability.
- Watch cache warm-up and consumer reassignment impacts.
- Keep burst/failover reserves.
- Define rollback triggers for scale-down if latency/backlog rebounds.

## 14. Decision Order by Bottleneck Type

| Evidence-Backed Bottleneck | Priority Direction | What to Avoid |
|---|---|---|
| **True CPU compute** | Profile hotspots, scale CPU/replicas if parallelizable, shed secondary compute. | Scaling if CPU grew only from retries/serialization. |
| **Memory/GC** | Trim allocations/cache footprint, fix leaks, cap concurrency, raise memory where needed. | Adding pods ignoring combined memory/GC overhead. |
| **DB connections/locks/IO** | Cut query cost, cap concurrency/retries, prioritize transactions, roll back regressions. | Blindly raising app replicas or pool sizes. |
| **Vendor quotas** | Cap rate/concurrency, circuit breakers, deadline-bounded queues, degrade optional dependencies. | Sending more calls or failing over without quota. |
| **Queue worker compute** | Scale workers if downstream has headroom, partition work, pause side batches. | Scaling workers while they block on DB. |
| **Hot partition/key** | Address skew, caching/locality, partitioning design, throttle hot classes. | Adding consumers when partition parallelism cannot grow. |
| **Network bandwidth/loss** | Trim payloads/chatter, shift traffic, fix network path, cap retries. | Aggressive retries and caller scaling. |
| **Cache misses/stampede** | Coalescing, TTL jitter, refresh budgets, targeted warm-up, origin concurrency caps. | Flushing caches or widening DB pools. |
| **Disk/IOPS** | Cut write amplification, batch/queue, scale storage capacity, verify durability. | Adding CPU when IO wait is the choke point. |
| **Thread/event-loop starvation** | Find blocking calls/locks, isolate pools, cap in-flight work. | Adding CPU or threads that merely lengthen wait queues. |

When **multiple bottlenecks appear concurrently**, fix the one **capping goodput and threatening cascading failure** first. Shedding load often precedes scaling to buy safety margin.

## 15. Measuring Mitigation Effectiveness: Beyond CPU and Replica Counts

An action succeeds only when **business outcomes and resource constraints improve together**. Before/after dashboards should cover:

| Layer | Before/After Metrics | Question |
|---|---|---|
| **Demand** | New logical operations/s, offered requests, retries/attempts. | Did demand grow or did traffic amplify? |
| **Admission** | Accepted, rejected, throttled, deferred by route/tenant/priority. | How much demand was rejected or deferred? |
| **Goodput** | Logical operations finishing accurately and on time. | Are users receiving useful outcomes? |
| **Latency** | E2E p50/p95/p99, queue wait, processing time, dependency latency. | Did waits drop or are errors just failing faster? |
| **Saturation** | CPU throttling, memory/GC, pool pending, locks, queue age, network. | Did the real choke point ease? |
| **Dependency headroom** | DB/vendor/cache quotas, connections, replication lag. | Did mitigation merely shift the bottleneck elsewhere? |
| **Correctness** | Duplicates/gaps, pending/unknown, reconciliation, data freshness. | Are outcomes still accurate? |
| **Fairness** | By tenant, region, priority, client class. | Was any cohort sacrificed outside policy? |
| **Stability** | Autoscaling events, restarts/rebalances, retries, backlog slope. | Is oscillation or a second overload looming? |

### 15.1. Measuring Goodput at the Exact Boundary

Suppose an endpoint returns 202 when enqueuing jobs. **HTTP 202/s is not business goodput.** If 1,000 jobs/s are accepted while workers finish only 600/s, backlog grows 400 jobs/s assuming no other boundary exits.

When evaluating load shedding, track separately:

- **Accepted logical operations**.
- **Rejected-before-acceptance demand**.
- **Accepted but pending/deferred**.
- **Final successful outcomes**.
- **Final failures, expiries, and cancellations**.

For on-time ratios, group cohorts by `accepted_at` and follow to deadline/outcome; avoid dividing window completions by new window arrivals during backlog drains.

### 15.2. Never Fabricate “Improvement” by Changing Denominators

After rate limiting starts, latency of **admitted** requests may plunge because heavy requests were rejected upfront. That may be sound mitigation under policy, yet reports must show **rejected demand, cohort coverage, and user impact**. Never announce “latency dropped 80%” as though every customer recovered.

## 16. Incident Command: One Objective Across Multiple Workstreams

Overloads frequently involve application, DB, platform, queue, vendor, product, and support teams. One Incident Commander maintains **one impact-reduction objective**, stopping teams from scaling or disabling features at cross-purposes.

### 16.1. Roles

| Role | Required Deliverables |
|---|---|
| **Incident Commander (IC)** | Impact statement, severity, priority order, approvals/delegations, states, next update, recovery decision. |
| **Technical Lead** | Request-path map, bottleneck evidence, hypotheses/confidence, mitigation order, measurement outcomes. |
| **Application owner** | Request concurrency, worker/thread states, feature flags, retries, rollbacks, logical outcomes. |
| **Database/dependency SME** | Queries/locks/IO/pools/quotas, capacity budgets, conditions for accepting extra load. |
| **Platform/SRE** | Autoscaling, nodes/clusters/networks, resource limits, deployments, observability. |
| **Queue/async owner** | Backlog/oldest age, producer flow control, worker capacity, DLQs, deadlines. |
| **Product/business owner** | Priority order, degradable features, tolerable rejections, customer impact. |
| **Data/security owner** | Invariants, freshness, access controls, reconciliation, data risks. |
| **Communications Lead** | Scoped messaging, workarounds, safe retry guidance, update timestamps. |
| **Scribe** | Timeline, metrics, decisions, approvers, actors, results, unknowns, handoffs. |

### 16.2. When to Declare?

Do not wait to pinpoint the exact bottleneck before declaring if:

- Core transaction flows fail to complete or miss deadlines substantially.
- Overload threatens to cascade into shared databases, caches, brokers, or dependencies.
- Load shedding impacts broad users/tenants or a business-critical group.
- Data corruption, duplicate/missing records, or loss of control/rollback risk exists.

Severity follows **organizational impact policy**; 95% CPU alone never dictates severity. Low CPU alongside unverified payment states can warrant a higher response.

### 16.3. Coordination Cadence

Each checkpoint should answer:

1. **Impact:** which users/flows are affected; has scope widened?
2. **Evidence:** which bottleneck is verified; what data is missing?
3. **Decision:** next action, goal, and risks?
4. **Ownership:** who executes, approves, and verifies?
5. **Guards:** which metrics trigger continuing, halting, or rolling back?
6. **Next update:** timestamp and channel.

Never let multiple teams simultaneously tweak **replica counts, pool sizes, retries, feature flags, and rate limits** unlogged. Overlapping changes obscure what helped or hurt.

## 17. Example Decision Card for Scaling, Shedding, and Degradation

~~~yaml
incident_id: INC-LOAD-184
state: RESPONDING
severity: SEV2
impact: 'Checkout slow, DB pool pending and deadline misses rising in region A'
incident_commander: 'On-call IC'
technical_lead: 'Checkout Technical Lead'
bottleneck:
  component: primary_database
  confidence: high
  evidence:
    - 'Query latency and lock waits climbed post-rollout'
    - 'DB pool pending high; app CPU retains headroom'
    - 'Adding app pods increased DB connections without lifting goodput'
decision:
  objective: 'Keep checkout accurate within safe DB capacity'
  scale:
    action: 'Do not scale checkout replicas further while DB is saturated'
  shed:
    action: 'Pause batch reports temporarily and cap non-critical exports'
  degrade:
    action: 'Disable recommendations and related-item aggregation'
  protect:
    action: 'Enforce checkout concurrency cap per DB budget'
owners:
  scale_and_platform: 'Platform on-call'
  db_guard: 'DB SME'
  feature_flags: 'Product service owner'
  business_approval: 'Product incident delegate'
risks:
  - 'Batch/report backlog requires owner and deadline tracking'
  - 'Recommendation fallback must preserve privacy and avoid fabricated data'
  - 'Never drop already-accepted checkouts'
rollback:
  condition: 'DB pool waits/locks/latency worsen or checkout goodput drops below guard'
verify:
  - 'Checkout logical success and on-time ratio climb'
  - 'DB pool pending, lock waits, and query p95 drop'
  - 'Batch queue age has active drain plan'
  - 'Rejected demand and feature-disabled cohorts are measured'
next_review_at: '2026-12-01T09:25:00+07:00'
~~~

This is a **decision-record template**, not a deployment config. Concurrency caps must come from DB SMEs and capacity evidence rather than copying example numbers into production. Record **timestamps, actors, approvers, before/after metrics, and outcomes**.

## 18. Decision Tree for Action Selection

~~~mermaid
flowchart TD
    A["SLO / goodput drops or backlog grows"] --> B["Verify impact + trace each hop"]
    B --> C{"Is the bottleneck verified?"}
    C -->|"No"| D["Gather evidence; cap risky load if needed"]
    C -->|"Yes"| E{"Can the bottleneck resource scale safely?"}
    E -->|"Yes"| F{"Do dependencies and state allow headroom/parallelism?"}
    F -->|"Yes"| G["Scale exact tier, canary, measure goodput"]
    F -->|"No"| H["Do not scale callers; cap concurrency / find next bottleneck"]
    E -->|"No"| I{"Are there secondary features or non-essential traffic?"}
    I -->|"Yes"| J["Degrade features / pause batches / priority shed"]
    I -->|"No"| K["Admission control, backpressure, protect core flow"]
    D --> L["Action owner + approver + rollback + recovery guard"]
    G --> L
    H --> L
    J --> L
    K --> L
    L --> M["Measure user outcomes + saturation + correctness"]
    M --> N{"Within guards and stable?"}
    N -->|"No"| O["Adjust/roll back, remain RESPONDING"]
    N -->|"Yes"| P["MONITORING → RESOLVED with evidence"]
~~~

### Rules When the Bottleneck Is Not Yet Confirmed

If impact is severe before full proof arrives, apply **low-risk, reversible containment**: halt recent rollouts, pause approved non-essential batches, trim fruitless retries, freeze concurrency, safeguard the control plane, and measure. Avoid changing multiple big levers simultaneously (**pool size, replica count, timeouts, and cache policy**) before knowing which layer they hit.

## 19. Illustrative PromQL for Load, Goodput, and Saturation

Metric names below are **hypothetical**. Verify actual schemas and units before deploying alerts or incident dashboards.

### 19.1. Logical Demand and Business Goodput

~~~promql
# Newly accepted logical operations per second:
sum by (service, region, operation_type) (
  rate(logical_operations_accepted_total[5m])
)

# Logical operations finishing successfully:
sum by (service, region, operation_type) (
  rate(logical_operations_final_total{outcome="success"}[5m])
)

# Demand rejected before acceptance:
sum by (service, region, operation_type, reason) (
  rate(logical_operations_rejected_total[5m])
)

# Dependency retry attempts:
sum by (service, dependency, region) (
  rate(dependency_attempts_total{attempt_kind="retry"}[5m])
)
~~~

Never mix `logical_operations_accepted_total` with HTTP requests or multi-hop attempts. Define rejected counters **at the exact admission boundary**. Goodput tracks final outcomes, not worker starts.

### 19.2. Queues, Pools, and CPU

~~~promql
# Oldest queue age by workload:
max by (service, queue, priority) (
  queue_oldest_pending_age_seconds
)

# Pending connection pool acquires:
sum by (service, dependency) (
  connection_pool_pending_acquires
)

# CPU throttling ratio if matching counters are instrumented:
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total[5m])
  ),
  0.000001
)

# Active worker tasks per dependency:
sum by (service, dependency, priority) (
  worker_tasks_in_flight
)
~~~

The CPU throttling metric is the **fraction of periods throttled**, not % CPU utilization; never conflate them. `queue_oldest_pending_age_seconds` is a gauge; never wrap it in `rate()`. Zero samples must render as no-data and trigger exporter/traffic checks.

### 19.3. Latency by Outcome and Rejections

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, operation_type, outcome) (
    rate(logical_operation_duration_seconds_bucket[5m])
  )
)

sum by (service, region, reason) (
  rate(admission_rejections_total[5m])
)
~~~

Logical-operation histograms recording only final outcomes miss unfinished pending work. Pair with **deadline misses, pending age, and cohort outcomes**; never treat missing samples as good latency. Keep identical bucket schemas when comparing p95 and never average per-pod p95s.

## 20. End-to-End Scenario: Checkout Overloaded by a Database Bottleneck

**Hypothetical scenario:** A flash sale spikes checkout demand. The primary DB has tested safe capacity around **1,200 transaction operations/s** for the current workload mix. Batch/reporting and recommendation queries share the DB. After a new query rollout, transaction hold times climb. On-call initially scales app pods up, driving more connections and lock contention.

### 20.1. Initial Load Distribution

| DB Workload | Illustrative Consumption | Target Action |
|---|---:|---|
| **Checkout core** | 840 tx/s | Core transactions; keep accurate. |
| **Recommendations / related items** | 300 tx/s | Can disable or fall back per product policy. |
| **Batch/reporting** | 250 tx/s | Can defer with owner/deadline. |
| **Retry/duplicate query overhead** | 150 tx/s | Trim fruitless retries. |
| **Total** | **1,540 tx/s** | Exceeds 1,200 tx/s safe capacity. |

This is an **illustrative workload breakdown**; measure at the exact DB boundary without assuming 1 HTTP request = 1 transaction. Core checkout needs 840 tx/s while side workloads and retries push total load over the cap.

### 20.2. Why Did Scaling the App Make Things Worse?

- Pod count doubled.
- Each pod carries its own pool, expanding total potential connections.
- The DB already sat near its limit; extra concurrent transactions raised lock waits and context switching.
- The new query held connections longer, driving **pool pending** up.
- Timeouts and retries injected even more query attempts.
- App CPU was not the initial cap; adding app capacity simply threw **higher offered load** at the DB.

### 20.3. Mitigation Strategy

| Action | Expected Load Reduction | Guard |
|---|---:|---|
| Pause batch/reporting with owner | ~250 tx/s | Log batch backlog and deadlines; never drop. |
| Degrade recommendation/related-item queries | ~300 tx/s | Product owner approval; fallback avoids wrong data. |
| Cut fruitless query retries | ~120 tx/s | Keep valid retries, idempotency, and transaction states. |
| Cap checkout concurrency to DB budget | Not directly convertible to tx/s | Never over-admit capacity; never drop accepted checkouts. |
| Roll back query regression if confirmed | Cuts transaction hold time | Verify schema/data compatibility and goodput. |

After pausing batches, degrading recommendations, and cutting retry overhead, estimated DB load drops to:

\[
840 + 30 = 870\;\text{tx/s}
\]

Assuming retry overhead falls from 150 to 30 tx/s, roughly **330 tx/s of headroom** remains below the 1,200 tx/s safe limit. This is a directional model, not a production guarantee; query mix, locks, caches, write amplification, and traffic may shift.

**Scale app workers only after** verifying DB headroom and pool/lock/latency health, and only if worker capacity truly constrains core demand. While DB remains the bottleneck, hold or safely cap concurrency.

### 20.4. Response Timeline

| Milestone (UTC+07:00) | Observation / Decision | Evidence & Status |
|---|---|---|
| **08:55** | Baseline: DB stable, checkout within SLO, batches/reports normal. | Baseline queries/locks/pools, goodput, autoscaling. |
| **09:00** | Flash sale begins; checkout demand climbs. | Log campaign event; not automatically an incident. |
| **09:02** | Checkout p95 and timeouts rise; DB pool pending climbs past baseline. | Estimated impact start from traces and RUM. |
| **09:05** | DB lock wait, pool pending, and checkout goodput alerts fire. | Detected; on-call verifies cohorts. |
| **09:07** | Autoscaler adds app pods; DB connections climb while goodput stagnates. | Proof that scaling app failed to relieve the bottleneck. |
| **09:09** | IC declares provisional SEV2 by impact; assigns DB/app/product/platform/data roles. | RESPONDING, bridge, scribe, next update. |
| **09:12** | Traces confirm query regression plus shared DB load from batches/recommendations. | Evidence-backed DB bottleneck hypothesis; inspect rollback. |
| **09:16** | IC approves pausing batches, disabling recommendations, and capping retries/concurrency. | Owner/approver, data guards, rollback, backlog plan. |
| **09:20** | DB pool pending/lock waits fall, checkout goodput climbs; batch backlog remains. | Mitigation working; not yet Monitoring due to checkout deadline misses. |
| **09:25** | Query-path rollback completes post-compatibility check. | Measure query times, locks, transaction correctness. |
| **09:30** | Modeled DB load ~870 tx/s, checkout latency enters initial threshold bounds. | Verify actual counters rather than treating model as live metrics. |
| **09:35** | Batch backlog has drain plan; recommendations remain off with product notice. | Secondary workstreams carry owners/deadlines. |
| **09:40** | IC enters MONITORING for illustrative 20-min window with DB/checkout guards. | Watch peak traffic and previously failing cohorts. |
| **09:50** | Checkout success, DB pools/locks, and deadlines steady; batch drain progressing. | Monitoring continues; data verified. |
| **10:00** | Window met; core E2E and data correctness pass; IC marks Resolved per stated scope. | Degraded feature/backlog tracked as follow-ups if policy permits. |
| **10:05** | Communications Lead publishes service status. | Public update distinct from recovery timestamp. |
| **10:15** | Bridge closes; hands off action items. | Closed; postmortem and feature-restore plan continue. |

### 20.5. Timestamps and States

- Impact start 09:02; detected 09:05 → **3-minute detection delay**.
- Declared 09:09 → detection to declare **4 minutes**.
- Mitigation started 09:16; DB improvement observed 09:20.
- Monitoring 09:40–10:00 → **20 minutes** per scenario.
- Impact start to recovered decision 09:02–10:00 = **58 minutes** per illustrative convention.
- Public update 10:05 and Closed 10:15 are distinct milestones.

**Resolved here applies strictly to the verified core checkout scope.** Recommendations stay degraded and batch backlog retains an owner/plan; if policy or SLA requires full feature restoration before closing, keep the appropriate state open or spawn a linked follow-up incident. Never swap labels to hide ongoing impact.

## 21. Verifying Recovery and Re-Enabling Features

### 21.1. Entry Criteria for Monitoring

- Bottleneck verified and mitigations eased saturation at **the right tier**.
- Core-flow goodput rises/stabilizes; latency and deadline misses enter acceptable bands.
- Dependencies hold headroom with no rebounding queue/pool/lock backlogs.
- Rejected demand, deferred jobs, and feature degradations are **measured with owners and deadlines**.
- No unaddressed data risks remain; accepted transactions finish per contract.
- Monitoring window, cohorts, owner, next update, and return-to-RESPONDING triggers are set.

### 21.2. Recovery Evidence Pack

| Area | Evidence | Insufficient Alone |
|---|---|---|
| **Core business** | On-time logical operation success, errors, and pending per cohort. | Fast HTTP responses or low CPU. |
| **Bottleneck** | DB pools/locks/IO, CPU throttling, vendor quotas, queue age within thresholds. | Higher replica counts. |
| **Capacity/headroom** | Baseline + burst/failover test or approved forecast inside limits. | One minute of good throughput at low load. |
| **Admission** | Rejected/deferred demand, fairness, client behavior. | Low error rate achieved by rejecting all requests. |
| **Feature degradation** | Flag states, fallback quality, data correctness, product sign-off. | Dashboard showing only flag on/off. |
| **Async work** | Backlog, DLQ, retries, expiry, grounded drain ETA, owner. | Main queue shrinking without ledger checks. |
| **Data integrity** | Duplicates/gaps/reconciliation and audits. | Zero new alerts. |
| **Stability** | Representative window without autoscaler oscillation or recurrence. | One green snapshot. |
| **Decision** | Technical/business owners confirm; IC logs scope/timestamp/evidence. | Bot auto-resolving when CPU drops. |

### 21.3. Re-Enabling Features Gradually

Once load subsides, never turn every feature and batch back on simultaneously. Safe sequence:

1. Keep the core path stable and confirm dependency headroom.
2. Re-enable **one secondary feature group or small batch** by canary/tenant/region.
3. Measure DB query mix, pools, queues, latency, goodput, and errors.
4. Ramp percentage gradually; halt or roll back if guards degrade.
5. Restore autoscaling/concurrency caps only per tested policy.
6. Reconcile deferred/rejected work, communicate remaining status, close follow-ups when finished.

If a batch carries a 30-minute deadline, never leave it paused indefinitely under a “Resolved” label. **Owned, time-bound degraded modes** belong inside the recovery plan.

### 21.4. Post-Incident Scale-Down

When capacity was added to respond, scale-down also needs guards:

- Wait for backlog/queue age to return to target.
- Watch pod draining, connection pool shutdown, and in-flight work.
- Avoid wiping all L1 caches or rebalancing consumers simultaneously.
- Step down incrementally, preserving burst/failover reserves.
- Monitor dependency headroom and autoscaler cooldowns.

## 22. Communicating When Shedding Load or Disabling Features

Users need to know **which functions are limited**, what still works, what is delayed, and when updates arrive. Avoid saying “everything is fine” while running in degraded mode.

### Initial Update

> **09:10 — Investigating.** Some order operations are slow or missing deadlines due to elevated processing load. The team is protecting core transaction flows and inspecting supporting components. If an order was submitted without a final result yet, please check order status before resubmitting. Next update at 09:25.

### Degraded-Mode Update

> **09:22 — Mitigating.** We capped selected background tasks and temporarily reduced recommendation content to prioritize order processing. Core ordering is improving; some reports or secondary content may update more slowly. Next update at 09:40.

### Monitoring Update

> **09:42 — Monitoring.** Ordering is operating more steadily and core processing metrics have returned to target bounds. Secondary features are being restored step-by-step while engineering monitors data and deferred tasks.

### Scoped Resolved Update

> **10:05 — Resolved (Core Ordering Flow).** Checkout was verified stable as of 10:00. Selected secondary features and reporting tasks continue restoring under a controlled plan. We will update if anything affects completion times for remaining work.

Never encourage customers to **retry repeatedly** when transaction state is unclear. If a secondary feature stays off, report its status and workaround honestly rather than claiming full service restoration.

## 23. Blameless Postmortem

Postmortems must explain why **load exceeded safe capacity, why the bottleneck surfaced late, why scaling/degradation policies misfired, and how invariants held**.

### 23.1. Post-Incident Questions

1. **Impact:** which user journeys, tenants, regions, operations, deadlines, and data suffered?
2. **Load:** did logical demand, attempts/retries, accepted/rejected, and goodput share units and windows?
3. **Bottleneck:** which resource first capped throughput; what trace/metric evidence confirms it?
4. **Cascading effects:** did scaling apps/workers worsen pools, locks, quotas, or queues?
5. **Capacity model:** were load tests run for production workload mix and failover; was headroom sufficient?
6. **Admission:** were rate/concurrency limits at the right boundaries with valid fairness and `Retry-After`?
7. **Degradation:** which features could disable, who approved, were defaults/fallbacks safe and rehearsed?
8. **Autoscaling:** did signals measure logical demand vs retry attempts; how did lag/cooldowns/limits behave?
9. **Correctness:** how fared deferred/rejected/accepted jobs, idempotency, duplicates/gaps, and reconciliation?
10. **Incident Command:** roles, decisions, approvals, timeline, comms, and handoffs?
11. **Recovery:** were peak load, feature restore, scale-down, and batch/queue cycles tested?
12. **Learning:** which action items carry owners, deadlines, and acceptance tests?

### 23.2. Acceptance-Testable Improvement Actions

| Gap | Action | Illustrative Owner | Acceptance Criteria |
|---|---|---|---|
| CPU alerts fired while DB pool was bottleneck. | Dashboards linking traces + DB pools/locks/queries + goodput. | Observability/DB owners | Query-regression game day surfaces exact bottleneck. |
| App scale-out inflated DB connections unboundedly. | Global connection budget and max replicas tied to DB capacity. | Platform/DB owners | Scale test never exceeds quotas/locks. |
| Recommendations shared DB with checkout. | Bulkhead, cache/fallback, or dedicated resource budget. | Product/backend owners | Disabling recommendations preserves checkout correctness. |
| No overload prioritization existed. | Product-approved priority classes, quotas, and fairness. | Product/architecture owners | Tenant-burst test never starves peers. |
| Clients retried immediately on 503. | Retry contracts, `Retry-After`, jitter, budgets. | API/client owners | Fault test produces zero retry amplification. |
| Queues lacked bounds/oldest-age alerts. | Queue caps, deadlines, producer backpressure. | Async owner | Overload test prevents unbounded backlog growth. |
| Autoscaler watched CPU only. | Dependency-aware custom signals and guards. | SRE/platform owners | DB/vendor bottleneck blocks over-scaling callers. |
| Degraded modes were untested. | Feature profiles, owners, expiries, rollbacks, game days. | Product/reliability owners | Drill toggles scoped modes cleanly and restores stepwise. |
| Deferred jobs lacked ownership. | Status ledger, drain plans, SLAs. | Business/data owners | Zero accepted work lost post-incident. |
| Scale-down caused cold caches/rebalances. | Staged drains, warm-up budgets, consumer handoffs. | Platform/queue owners | Scale-down test causes no secondary outage. |

Never close an action item at “added alert” without proving **the alert fires accurately, recipients know what to do, and results are verifiable**.

## 24. Game Day: Testing Overload and Scale/Shed/Degrade Decisions

### Scenarios

| Round | Controlled Fault Injection | What to Verify |
|---|---|---|
| **CPU-bound** | Raise compute load on canary/test. | Profiling, scaling the right resource, goodput/core. |
| **DB pool saturation** | Inject query latency/lock contention in DB sandbox. | Avoid blind app scale-out; cut concurrency and query regression. |
| **Vendor quota** | Mock 429/503 and quota caps. | Rate/concurrency budgets, circuit breakers, `Retry-After`. |
| **Queue overload** | Push logical arrivals above worker capacity. | Backpressure, oldest age, accepted/rejected, drain ETA. |
| **Hot partition** | Skew key distribution in test. | Avoid scaling consumers if parallelism cannot expand. |
| **Cache cold start** | Roll out pod group with cold L1. | Budgeted warm-up without driving origin stampede. |
| **Feature degradation** | Disable recommendations/reports on canary. | Core checkout accurate, user comms, flag expiry. |
| **Admission control** | Drive bursts past limits. | Fairness, rejected demand accounting, client retry behavior. |
| **Autoscaling oscillation** | Oscillate load near thresholds. | Hysteresis/cooldowns, guarded scale-down. |
| **Recovery and restore** | Relax traffic limits and re-enable features stepwise. | No recurring bottleneck; backlog/data resolved. |

### Evaluation Criteria

- Identified **bottlenecks from evidence**, never one isolated metric.
- Distinguished when scale up/out boosts goodput vs worsening downstream load.
- Executed load shedding with **priorities, fairness, rejected-demand accounting, and contracts**.
- Executed graceful degradation without **breaking invariants, access controls, or data accuracy**.
- Enforced **dependency guards, max caps, cooldowns, and rollbacks** on autoscaling.
- Kept **deadlines/owners/drain plans** for queues, retries, and deferred work.
- Logged **decision cards, actors, approvers, before/after metrics, and next checks**.
- Verified recovery across **user outcomes, headroom, correctness, feature restore, and stability**.

Never run production-overloading load tests, pause transactions, alter pool limits, or flip broad feature flags without isolated scope, approvals, watchers, and rollback plans.

## 25. Quick Runbook

~~~text
1. IMPACT
   User journey, logical success, deadlines, data/safety risk.

2. LOAD
   New logical demand, retries, accepted/rejected, goodput, backlog.

3. TRACE
   Client → edge → service → queue → DB/vendor → final outcome.

4. BOTTLENECK
   CPU/memory, DB pool/locks/IO, network, queue, cache, vendor quota.

5. HEADROOM
   Resource limits, dependency capacity, failover and concurrency budgets.

6. CHOOSE
   Scale correct layer / admission / load shed / graceful degradation /
   backpressure / rollback.

7. ACTION CARD
   Scope, owner, approver, expected effect, risks, rollback and next check.

8. PROTECT
   Idempotency, data correctness, priority, fairness, control plane.

9. VERIFY
   Goodput, E2E, rejections, saturation, dependency headroom and backlog.

10. MONITOR
    Stability window, feature state, deferred work, owner and triggers.

11. RESTORE
    Re-enable features, scale down and drain backlog gradually.

12. CLOSE & LEARN
    IC evidence, communications, postmortem, runbook and game day.
~~~

### Incident Commander Checklist

- [ ] Verified **user impact, logical goodput, deadlines, and data correctness**?
- [ ] Separated **offered load, accepted, rejected, attempts, and final outcomes**?
- [ ] Backed bottleneck with **traces and resource-specific metrics**?
- [ ] Checked **dependency headroom, connection budgets, partitionability, and startup lag** before scaling?
- [ ] Considered **load shedding/degradation** for secondary features approved by product/data owners?
- [ ] Ensured priorities/fairness protect critical groups without letting one tenant hog capacity?
- [ ] Enforced **status/retry contracts** and rejected-demand measurement in admission control?
- [ ] Enforced bounds, oldest age, deadlines, retention, and drain owners on queues/backpressure?
- [ ] Configured **max limits, dependency guards, and cooldowns/hysteresis** on autoscaling?
- [ ] Assigned scope, owner, expiry, telemetry, and rollback to degradation flags?
- [ ] Ensured accepted work is never dropped; pending/deferred/retry items have ledgers and plans?
- [ ] Backed every mitigation with actor, approver, risks, rollback, and checkpoint?
- [ ] Verified **core flow, downstream, headroom, backlog, feature restore, and fairness** for recovery?
- [ ] Communicated degraded features and safe user actions transparently?
- [ ] Recorded recovered scope/time/evidence and handed off owned follow-ups?

## 26. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| **High CPU → always scale pods.** | Multiplies DB/vendor load, pools, and retries. | Trace bottleneck; verify dependency headroom. |
| **Low CPU → plenty of capacity left.** | Threads may be blocked on DB/network/locks. | Wait states, pool pending, queue age, E2E. |
| **Widening DB pool when DB is congested.** | Increases lock/IO contention and connections. | DB budgets, concurrency caps, query fixes. |
| **Adding workers to drain queues at all costs.** | More workers stall on dependencies; backlog worsens. | Size to downstream capacity; cap concurrency. |
| **RPS-only rate limiting.** | Heavy and light requests carry vastly different costs. | Weighted costs, concurrency, tenant quotas. |
| **Rejecting everything to keep errors low.** | User harm climbs; business goodput can drop to 0. | Priorities, fairness, rejected demand, contracts. |
| **Dropping already-accepted jobs.** | Lost transactions/data and contract breaches. | Durable ledgers, defer/cancel policies, reconciliation. |
| **Turning off features without product approval.** | Broken product behavior or contract violations. | Pre-approved degradation profiles with expiries. |
| **Fallback data defaulting to “in stock.”** | Overselling or business errors. | Fail-safe per invariants; never fake success. |
| **Autoscaling on attempts/retries.** | Rewards retry storms with more caller capacity. | Logical demand/goodput and dependency guards. |
| **Scaling down as soon as CPU dips.** | Cold caches, consumer rebalances, rebounding backlog. | Stepwise drains, warm-up, hysteresis. |
| **Treating queues as infinite buffers.** | Memory/backlog bloat, missed deadlines, cost. | Queue bounds, backpressure, admission control. |
| **Watching only cluster totals.** | Hot shards/tenants/partitions stay hidden. | Per-node, per-dependency, per-cohort views. |
| **Mitigation done = Resolved.** | Remaining rejected/deferred work, data, or degraded features. | Recovery evidence pack and scoped follow-ups. |
| **Re-enabling everything simultaneously.** | Second overload and unclear trigger. | Canary/stepwise restoration with guards. |
| **Postmortem blaming on-call for not scaling.** | Misses capacity models, alerts, and policy gaps. | Blameless causal analysis and acceptance tests. |

## 27. Self-Check Exercises and Answers

### Exercise 1 — Separating Offered Load from Goodput

An API receives 1,000 requests/s and returns 202 to all, while workers finish 650 logical jobs/s. Under the same work boundary with no other exits, how fast does backlog grow per second?

**Answer:** \(1{,}000 - 650 = 350\) jobs/s. HTTP 202 means accepted, not business completion.

### Exercise 2 — Identifying the Bottleneck

Application CPU is 35%, DB pool pending is 200, query p95 climbed from 20 ms to 900 ms, and checkout timeouts are rising. Should we scale app replicas immediately?

**Answer:** **Not yet.** Evidence points to a DB/query/connection bottleneck. Investigate queries/locks/DB headroom, cap concurrency/retries, or roll back regressions; scaling the app can increase DB connections.

### Exercise 3 — When Does Scaling Out Help?

An image-processing worker sits at 95% CPU with rising queue age and independent jobs; database and object storage have headroom. Could scaling out fit?

**Answer:** **Potentially**, provided workers are stateless/parallelizable, scheduling distributes evenly, node/quota capacity exists, and startup/warm-up causes no burst. Canary first and measure goodput, CPU, and queue age.

### Exercise 4 — Calculating DB Load

Checkout uses 840 tx/s, recommendations 300 tx/s, batches 250 tx/s, and retry overhead 150 tx/s. Find total load and excess above a 1,200 tx/s DB capacity.

**Answer:** Total \(840 + 300 + 250 + 150 = 1{,}540\) tx/s, exceeding capacity by **340 tx/s** in the model. Verify counters share the same DB boundary without mixing logical operations and query attempts.

### Exercise 5 — Calculating Post-Mitigation Load

Pausing batches saves 250 tx/s, disabling recommendations saves 300 tx/s, and cutting retries lowers overhead from 150 to 30 tx/s. Find remaining load and modeled headroom.

**Answer:** \(840 + 30 = 870\) tx/s. Headroom \(1{,}200 - 870 = 330\) tx/s assuming fixed capacity and workload—not a production guarantee.

### Exercise 6 — Raising Concurrency When Vendor Returns 429

A payment provider returns 429s for quota; app CPU is low and queue age climbs. Should outbound concurrency rise to drain the queue faster?

**Answer:** **No.** Honor quotas/`Retry-After`, cut attempts/concurrency, enforce admission and queue deadlines; higher concurrency worsens vendor overload.

### Exercise 7 — Can Queues Accept Infinitely?

Producers accept 1,000 jobs/s and workers finish 700 jobs/s. The queue has 100,000-job capacity and starts empty. Under this simple model, roughly when does it hit the limit?

**Answer:** Net growth 300 jobs/s; \(100{,}000 / 300 \approx 333.3\) seconds, or ~**5 minutes 33 seconds**. Real cases depend on byte sizes, retries, fluctuating arrivals, and deadlines.

### Exercise 8 — Rate Limits vs Concurrency Limits

A route averages 4 seconds per request at 50 requests/s. Roughly what average concurrency does Little's Law give in steady state?

**Answer:** \(L = \lambda W = 50 \times 4 = 200\) in-flight requests on average. A 50/s rate limit does not cap concurrency at 50.

### Exercise 9 — Why Scaling App Hurts DB

Each pod opens up to 80 DB connections. Scaling from 10 to 30 pods lifts total pool ceiling from what to what?

**Answer:** From \(10 \times 80 = 800\) to \(30 \times 80 = 2{,}400\) potential connections. This is the configured ceiling rather than always-open connections; compare against DB `max_connections` and peer-service budgets.

### Exercise 10 — Graceful Degradation

The Recommendation API lags while checkout must confirm inventory. Can we disable recommendations and return a default list?

**Answer:** **Yes, if** product policy allows and fallback preserves permissions and data accuracy. Never replace inventory checks with a default “in stock.”

### Exercise 11 — Load Shedding Cut Latency

After rate limiting, accepted-request p95 drops from 3 seconds to 400 ms, yet 40% of logical demand is rejected. Can we report “service 87% recovered” from p95 alone?

**Answer:** **No.** Report accepted, rejected, goodput, deadlines, cohorts, and user impact. This may be good containment while 40% of demand stays affected.

### Exercise 12 — CPU Throttling

A metric shows 40% of CPU scheduling periods were throttled. Can we say CPU utilization is 40%?

**Answer:** **No.** That is the fraction of throttled periods per the illustrative metric, not CPU utilization. Read exact semantics, core usage vs quota, runnable wait, and goodput.

### Exercise 13 — Queue-Depth Autoscaler

Queues grow from DB lock contention; the autoscaler adds 50 workers, doubling DB pending connections. How must scaling signals change?

**Answer:** Add **dependency guards**; queue depth alone is insufficient. Scale on queue age + worker saturation only while DB/vendors retain headroom; when DB congests, cap concurrency and investigate queries.

### Exercise 14 — Tenant Prioritization

Tenant A drives 80% of load and starves tenants B and C of worker slots. What improves fairness?

**Answer:** Per-tenant quotas, weighted fair queueing, concurrency caps, burst budgets, and global safety caps; measure per-tenant outcomes to prevent starvation.

### Exercise 15 — Deferred Accepted Jobs

A report returned 202 Accepted before the team paused batches during an incident. Can we delete the job to shrink the queue?

**Answer:** **Never silently.** Retain durable state, owners, deadlines, defer/cancel policies, and appropriate notices. Accepted work requires final outcomes or clear handling.

### Exercise 16 — Feature Flags

Recommendations stayed off for 2 hours to protect checkout, yet the flag lacks an owner or expiry. What is the risk?

**Answer:** Degraded mode may be forgotten, causing prolonged product impact. Require owners, scope, reason, expiry, telemetry, rollback, and re-enable criteria.

### Exercise 17 — Scaling Down

After queues clear, the team scales down all extra workers at once; consumer rebalances and cold L1 caches spike latency again. How to prevent this?

**Answer:** Drain stepwise, preserve reserves, budget warm-ups, monitor queues/age and consumer reassignments, and apply cooldowns/hysteresis.

### Exercise 18 — Incident Milestones

Impact start 09:02, detected 09:05, declared 09:09, mitigation 09:16, Monitoring 09:40, Resolved 10:00, notice 10:05, Closed 10:15. Find detection delay and impact-to-recovered duration.

**Answer:** Detection delay **3 minutes**; impact start to recovered decision **58 minutes**. Public update and Closed are separate milestones.

### Exercise 19 — When to Scale Up a DB?

DB CPU is 95%, IO and lock waits are low, query mix is steady, benchmarks prove compute-bound CPU, and the provider supports zero-downtime vCPU scaling. Could scaling up make sense?

**Answer:** **Potentially**, after verifying capacity, cost, compatibility, and replica/replication headroom. Apply stepwise/canary changes and measure goodput, query latency, CPU, and cost.

### Exercise 20 — Re-Enabling Features

Checkout stabilized after disabling recommendations. Should recommendations switch back to 100% the instant Monitoring ends?

**Answer:** **No.** Roll out via canary/small cohorts, monitor DB capacity, query mix, and user latency/goodput; ramp stepwise, roll back if guards slip, and keep backlog owners.

## 28. Conclusion

**Under overload, the right choice depends on the verified bottleneck and business value of each flow.** Scaling up or out helps only when the scarce resource actually scales and shared dependencies hold headroom. When DBs, vendors, locks, queues, or single partitions choke, adding callers or workers worsens matters. Load shedding, admission control, and backpressure curb demand; graceful degradation shields core paths by shedding secondary features under approved policies.

Incident Command must hold **one recovery goal, one decision channel, and clear owners and guards**. Every action requires before/after evidence, rejected/deferred accounting, data risk checks, rollbacks, and next checkpoints. **Never declare a system recovered solely because CPU or admitted-request latency dropped**: verify logical goodput, deadlines, fairness, downstream headroom, backlog, and correctness; then re-enable features and scale down in controlled steps.

Blameless postmortems, runbooks, and game days should translate incident lessons into verifiable **capacity models, dependency-aware autoscaling, priority policies, degradation profiles, admission limits, and recovery tests**. That turns raw traffic survival into safe, explainable operational resilience.
