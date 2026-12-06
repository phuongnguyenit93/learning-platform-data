# Verifying Failover Capacity When a Region Is Temporarily Unavailable

Multi-region deployment helps keep a service operating when one region experiences an outage or requires maintenance. However, having multiple regions does not automatically equate to fault tolerance. When one region stops serving, that region's traffic must be shifted to the remaining regions. If the surviving regions lack sufficient CPU, memory, connections, database throughput, queue capacity, or quotas, failover can turn a localized outage into a system-wide outage.

Therefore, before declaring a multi-region architecture failover-capable, you must verify **N-1 capacity**: after losing one region, can the remaining regions absorb the required load within SLO limits? Verification must examine peak load, headroom, shared dependencies, scale-up time, traffic shifting capability, data, and prioritized load when the system enters degraded mode.

## Learning Objectives

After this lesson, learners can:

1. Explain N-1 capacity and distinguish nominal capacity from sustainable capacity under SLOs.
2. Calculate shifted load on each surviving region when one region stops serving.
3. Evaluate headroom, autoscaling, quotas, and standby capacity provisioning time.
4. Inspect multi-region dependencies such as databases, queues, caches, identity, and external APIs.
5. Define failover behavior, traffic shifting, RTO/RPO, and degraded mode.
6. Design failover tests and verify serving capability under region-loss conditions.
7. Build runbooks for safe traffic shifting, load limiting, recovery, and failback.

## 1. What Is N-1 Capacity?

### 1.1. From Normal State to Losing One Region

Suppose a service runs across three regions:

- Region A receives 40% of traffic.
- Region B receives 35% of traffic.
- Region C receives 25% of traffic.

When A is temporarily unavailable, A's 40% traffic must be shifted to B and C, or handled under a degraded mode policy. If B and C only have enough capacity for their own normal load, they can overload immediately after traffic shifts over.

**N-1 capacity** is the ability to sustain committed load when one infrastructure unit accounted for in the design is lost. For multi-region, the common check is removing one region from the model and recalculating loads, capacities, and limits of the remaining regions. If the requirement is to survive losing multiple regions simultaneously, N-2 or the corresponding failure scenario must be checked.

### 1.2. Capacity Is Not Just Pod or VM Count

A region can only genuinely absorb additional traffic when the entire processing path has sufficient capacity:

- Compute: CPU, memory, Pods/instances, threads, and connection pools.
- Network: bandwidth, packet rate, load balancer capacity, and cross-region paths.
- Data: database read/write throughput, connections, replication, and storage IOPS.
- Messaging: queue partitions, consumers, broker quotas, and backlog.
- Cache: memory, hit rate, eviction, and warm-up capability.
- Platform: node quotas, IP addresses, load balancer quotas, autoscaling limits, and cloud service quotas.
- External dependencies: API quotas, payment providers, identity providers, and third-party services.

If the API server has enough Pods but the database has already hit its connection limit, the region still cannot sustainably accept extra load. Capacity must be evaluated across the entire request path and actual bottlenecks.

### 1.3. Distinguishing Nominal Capacity and Sustainable Capacity

Nominal capacity is typically the maximum limit from configuration or short benchmarks. Sustainable capacity is the load level that can be sustained for the required duration while still meeting SLOs, without causing continuous queue growth, exhausting connections, or destabilizing dependencies.

For example, a region might handle 10,000 requests/second in a short test yet only sustain 7,000 requests/second with p95 latency under SLO over a prolonged period. When planning failover, use the verified 7,000 requests/second or a more conservative figure, not the 10,000 peak number.

## 2. Calculating Load When a Region Stops Serving

### 2.1. Traffic Redistribution Formula

Let:

- (D): total system-wide traffic demand in the scenario to protect against.
- (w_i): normal traffic weight of region (i), with weights summing to 1.
- (C_i): sustainable capacity of region (i) under SLO.
- (f): failed region.
- (q_i): traffic share shifted to surviving region (i), with sum (q_i=1) across traffic-receiving regions.

When region (f) stops serving and all traffic must continue to be processed, the new load of surviving region (i) is:

\[
L_i = D \times q_i
\]

If the router redistributes by capacity weight or policy, (q_i) may differ from normal weight (w_i). The basic condition is:

\[
L_i \leq C_i
\]

To maintain headroom for bursts and forecast error, load typically needs to stay below sustainable capacity:

\[
L_i \leq C_i \times U_{target}
\]

Where (U_{target}) is the target utilization level, such as 0.7 or 0.8 depending on service and measurement method. This is a planning factor, not a default value applicable to every system.

### 2.2. Example Redistribution by Existing Weights

Total peak load is 12,000 requests/second. When all three regions operate, traffic splits in A/B/C = 40/35/25 proportions. If A is lost and the router redistributes the lost load to B and C in proportion to their current relative weights:

\[
q_B = \frac{35}{35+25} = 58.33\%
\]

\[
q_C = \frac{25}{35+25} = 41.67\%
\]

New loads:

| Region | Normal load | Load after losing A | Sustainable capacity |
| --- | ---: | ---: | ---: |
| A | 4,800 RPS | 0 RPS | 7,000 RPS |
| B | 4,200 RPS | 7,000 RPS | 8,500 RPS |
| C | 3,000 RPS | 5,000 RPS | 6,500 RPS |

B and C have enough sustainable capacity in this example. If a maximum utilization target of 80% capacity is set, B's target limit is 6,800 RPS and C's is 5,200 RPS; post-failover load remains close to these limits with little headroom left on B. Peak bursts and request cost must be examined further.

### 2.3. Checking Every Failure Scenario

Do not test just one arbitrary region. For each region (f), recalculate loads across all surviving regions and check:

1. Do remaining regions have enough sustainable capacity?
2. Can load balancers/DNS shift traffic accurately?
3. Can databases and queues handle the new total load?
4. Do cross-region networks have sufficient bandwidth and acceptable latency?
5. Are there any cloud quotas or service limits preventing scale-up?
6. Does the system maintain SLOs when load concentrates?

If each region has different roles or capacities, calculate each scenario separately. The largest-capacity region is not necessarily able to take all traffic due to differences in data, residency, networking, or dependencies.

### 2.4. Two Active-Active Regions

With two regions A and B serving traffic together, if each region is only provisioned for a normal 50/50 load, when one region is lost, the remaining region must handle double the load and may overload. To survive losing one region without shedding user load, each region must have sustainable capacity sufficient for the entire protected load, or the system must accept degraded mode/load shedding.

This is why active-active does not mean each region only needs 50% capacity. Capacity must be designed around failure modes, not only normal-state traffic shares.

## 3. Headroom and Standby Capacity

### 3.1. Headroom Is Unused Sustainable Capacity

Headroom is the margin between current load and the sustainable capacity limit. Headroom percentage can be calculated as:

\[
Headroom = \frac{C-L}{C} \times 100\%
\]

Where (C) is sustainable capacity and (L) is current load. If a region has 8,000 RPS capacity and is currently processing 5,000 RPS, headroom is 37.5%.

Do not treat spare CPU as overall headroom. A region with low CPU whose database pool, network, or queue is near its limit still cannot absorb more traffic.

### 3.2. Warm Capacity and Cold Capacity

- **Warm capacity:** instances/Pods already running or able to take traffic almost immediately; typically consumes resources when there is no outage, but reduces recovery time.
- **Cold capacity:** capacity that must be scaled or provisioned after an outage occurs; saves normal-state cost but incurs wait times for image pull, node provisioning, startup, warm-up, and readiness checks.

If RTO is short, relying solely on cold capacity may fail to meet it. Maintain a portion of standby replicas/nodes or capacity sufficient to handle load while autoscalers expand.

### 3.3. Autoscaling Does Not Replace a Capacity Plan

Autoscalers need time to:

1. Receive metrics reflecting increased load.
2. Make a scaling decision.
3. Request new nodes or instances if the cluster lacks capacity.
4. Pull images and start containers.
5. Wait for startup/readiness probes.
6. Update endpoints and load balancers.

During that interval, requests may queue, time out, or fail without warm capacity. Autoscaling is also constrained by quotas, subnet IPs, node pool max sizes, cloud capacity, and control plane rate limits.

Determine how much load must be served immediately after failover and how much load can wait for scale-up. If enough warm capacity cannot be kept, use queuing, admission control, rate limiting, or degraded mode to protect the system.

### 3.4. Calculating Capacity by Concurrency and Processing Time

RPS is not the only metric. With average processing time (T) seconds, approximate concurrent requests follow Little's Law:

\[
Concurrency \approx ArrivalRate \times AverageLatency
\]

For example, 5,000 requests/second with an average processing time of 0.2 seconds generates roughly 1,000 concurrent requests in flight. When latency rises to 0.8 seconds at the same arrival rate, concurrency can climb to roughly 4,000. This increases thread, memory, socket, and connection pool usage, creating an overload feedback loop.

When planning N-1, measure concurrency, queue depth, and connections alongside RPS. A system can hit concurrency limits before CPU reaches 100%.

## 4. Checking Shared Dependencies Across Regions

### 4.1. Databases and Write Authority

Compute failover means nothing if surviving regions cannot read/write data. Determine:

- Is the database active-active, primary/replica, or single-writer multi-region?
- Which region holds write authority after the primary region is lost?
- What is the current replication lag and maximum acceptable data loss (RPO)?
- Does failover require promoting a replica or changing connection strings?
- Is there risk of split-brain or two regions claiming write authority concurrently?
- Does the database have enough connections, IOPS, CPU, and throughput when load shifts?

A single database primary in region A can become a single point of failure even if APIs run in B and C. If a replica in B is promoted, understand the fencing/leader election procedure and ensure A does not keep writing when connectivity returns.

### 4.2. Queues and Event Processing

If a queue only has brokers in one region, consumers in other regions may be unable to process messages when that region is lost. With multi-region queues, inspect replication, ordering, duplicate delivery, consumer offsets, and processing-ownership handover.

When multiple regions consume concurrently, design idempotency so duplicate messages do not create duplicate side effects. Check partition throughput, consumer concurrency, backlogs, and post-failover drain times.

### 4.3. Caches and Sessions

Losing cache in a failed region can cause surviving regions to experience a wave of cache misses. Databases can overload even without an increase in API RPS. Consider cache warm-up, request coalescing, TTL jitter, concurrency limits, and fallback mechanisms when cache is unavailable.

Sessions stored in memory or local disk of the failed region can be lost. Use a multi-region session store, stateless tokens, or appropriate reconnect mechanisms. If failover forces users to log in again, document that availability/UX impact in the plan.

### 4.4. Identity, Secrets, and Configuration

Surviving regions must be able to access the identity provider, key management, secret store, configuration service, and certificates. If these services only exist in the failed region, the application may be unable to authenticate users or start new Pods.

Check credential caching, cross-region access permissions, key rotation, internal DNS, and the ability to fetch secrets in a degraded state. Do not scatter broad copies of secrets solely for failover; enforce access control and auditing.

### 4.5. External Dependencies and Global Quotas

Some providers enforce request limits per global account or per region. When traffic shifts regions, quotas may not scale automatically. Payment providers, SMS, email, fraud detection, and partner APIs can become shared bottlenecks. Confirm quotas, regional endpoints, rate limits, IP allowlists, and credential-switching procedures before drills.

## 5. Traffic Shifting and Failover

### 5.1. DNS and Global Load Balancing

DNS-based failover or global traffic managers can shift users to surviving region endpoints. Account for:

- How quickly and accurately health checks detect the failed region.
- Resolver/client TTL and caching.
- Open connections and clients holding old IPs.
- Whether weighted/geo policies shift the exact proportions.
- Whether health checks inspect application readiness and dependencies or only TCP ports.

DNS failover is rarely instantaneous across all clients. If low RTO is required, consider a global load balancer or edge proxy with health-based routing and appropriate connection management. Regardless of technology choice, test real client and resolver behavior.

### 5.2. Active-Active

In the active-active model, multiple regions concurrently receive traffic. When one region is lost, the router increases traffic weights on remaining regions. The advantage is that capacity is already warmed and traffic can shift faster. In return, data, conflicts, caches, quotas, and routing are more complex; regions must retain sufficient headroom for failure scenarios.

### 5.3. Active-Passive

In active-passive, one primary region serves while the backup region keeps partial or full capacity on standby. Normal-state costs may be lower, but cold starts, data promotion, DNS/route updates, and warm-up can extend RTO. Determine whether standby is warm, pilot light, or cold standby; each tier has different recovery times and costs.

### 5.4. Full Shift or Partial Shift?

Not every incident requires shifting all traffic immediately. You can:

- Shift completely when the region is confirmed unsafe and remaining regions have capacity.
- Shift gradually when the region is partially degraded and the router can distribute in a controlled way.
- Shift only critical flows while rejecting or deferring lower-priority workloads.
- Use degraded mode to disable resource-heavy features such as heavy reporting, recommendations, or non-urgent batches.

Avoid shifting traffic to a region that is already overloaded or has unready dependencies. Failover must have capacity guardrails and clear decision authority.

## 6. RTO, RPO, and Service Levels During Region Loss

### 6.1. RTO

Recovery Time Objective (RTO) is the target time to restore service after an outage. For regional failover, RTO may include:

\[
T_{RTO} \approx T_{detect} + T_{decision} + T_{route} + T_{data} + T_{warmup} + T_{verify}
\]

Where:

- `T_detect`: time to detect the region is unserviceable.
- `T_decision`: time to decide on failover if manual approval is needed.
- `T_route`: time to shift traffic and update DNS/load balancers.
- `T_data`: time to promote/switch database authority or synchronize required state.
- `T_warmup`: time to scale, start up, and warm caches.
- `T_verify`: time for smoke tests and SLO confirmation.

This is a decomposition model for planning; phases may overlap. Measure actual timings through drills to know whether RTO is met.

### 6.2. RPO

Recovery Point Objective (RPO) is the maximum amount of data loss an organization accepts, expressed in time or recovery points. If a database replica lags by 30 seconds, failover can lose unreplicated writes. RPO must be defined with data and business owners; it cannot be inferred merely from the API running across multiple regions.

### 6.3. Degraded Mode

If remaining capacity cannot serve all features, the system needs an intentional load-shedding policy:

- Prioritize authentication, core transaction reads/writes, and high-commitment flows.
- Pause heavy reports, exports, recommendations, or non-urgent background tasks.
- Throttle requests per user/tenant and apply rate limits.
- Queue or return retry-later statuses for deferrable tasks.
- Disable cache refreshes or background jobs causing burst loads.
- Display clear notices for temporarily unavailable features.

Degraded mode must be designed and tested ahead of time. Do not wait until a region is lost to decide which features to sacrifice.

## 7. Verifying Capacity on Multi-Cluster Kubernetes

### 7.1. Do Not Assume a Deployment Shifts Across Regions Automatically

A Kubernetes Deployment manages Pods inside a single cluster. Multi-region typically involves multiple independent clusters, each with its own node pools, quotas, networking, secrets, ingress/gateway, and observability. Cross-cluster traffic shifting is typically managed by a global load balancer, DNS, Gateway, or a fleet control plane.

When checking N-1, verify:

- Each surviving cluster has enough replica/Pod and node capacity.
- HPA/VPA or autoscalers have appropriate limits and metrics.
- Node pool max sizes and cloud quotas are sufficient for scaling.
- Subnets have enough IPs for Pods/LoadBalancers.
- Image registries, secret stores, and control planes remain reachable.
- Gateway/Ingress target health updates after failover.
- Stateful workloads have dedicated replication/failover procedures.

### 7.2. Resource Requests and Headroom

Suppose a Deployment in region B has 20 Pods, each requesting 500m CPU and 1 GiB memory. Total requests are 10 vCPU and 20 GiB. If losing region A forces B to scale to 30 Pods, an extra 5 vCPU and 10 GiB of request capacity is needed, excluding system overhead and headroom.

The scheduler needs capacity on nodes matching affinity, topology spread, taints/tolerations, and quotas. Cluster-wide free CPU does not guarantee new Pods can schedule if resources are fragmented or subnets run out of IPs.

### 7.3. HPA and Cluster Autoscaler

HPA scales replicas based on workload metrics, while the cluster autoscaler or node autoscaler adds nodes when needed. Verify:

- Do metrics rise fast enough and reflect true bottlenecks?
- Do HPA min/max replicas permit the levels required after failover?
- Can the node autoscaler provision nodes within RTO?
- Are quotas and instance availability in surviving regions sufficient?
- Do image pulls, startup, and readiness introduce delays?
- Is there overprovisioning or warm nodes to absorb load immediately?

Do not raise `maxReplicas` in HPA without checking node quotas, database capacity, and dependencies. Autoscalers can spin up more Pods yet overload downstream services faster.

### 7.4. Isolating Workloads by Priority

You can use namespaces, ResourceQuotas, PriorityClasses, and node pools to ensure core workloads get resources during failover. Assign higher priority to critical transactional APIs than batch jobs; constrain analytics and background tasks. Inspect eviction/preemption behavior and its impact on evicted workloads.

## 8. End-to-End N-1 Calculation Example

### 8.1. Assumptions

A service has a total peak load of 9,000 RPS across three regions. Normal load and sustainable capacity under SLO:

| Region | Normal load | Sustainable capacity | Normal utilization |
| --- | ---: | ---: | ---: |
| A | 3,600 RPS | 7,000 RPS | 51.4% |
| B | 3,150 RPS | 7,500 RPS | 42.0% |
| C | 2,250 RPS | 6,000 RPS | 37.5% |

Traffic redistributes proportionally to capacity/normal load across surviving regions. Check each case:

### 8.2. Losing Region A

B and C absorb 9,000 RPS in a 3,150:2,250 ratio, i.e., 58.33% and 41.67%:

| Surviving region | Post-failover load | Capacity | Post-failover utilization |
| --- | ---: | ---: | ---: |
| B | 5,250 RPS | 7,500 RPS | 70.0% |
| C | 3,750 RPS | 6,000 RPS | 62.5% |

Both regions have enough capacity in this example. However, databases, networks, and queues must be verified to handle the corresponding load increase.

### 8.3. Losing Region B

A and C absorb 9,000 RPS in a 3,600:2,250 ratio, i.e., approximately 61.54% and 38.46%:

| Surviving region | Post-failover load | Capacity | Post-failover utilization |
| --- | ---: | ---: | ---: |
| A | 5,538 RPS | 7,000 RPS | 79.1% |
| C | 3,462 RPS | 6,000 RPS | 57.7% |

A approaches an 80% utilization target. Bursts and traffic skew must be factored in; A's load can be reduced by redistributing with different weights or enabling degraded mode.

### 8.4. Losing Region C

A and B absorb 9,000 RPS in a 3,600:3,150 ratio, i.e., approximately 53.33% and 46.67%:

| Surviving region | Post-failover load | Capacity | Post-failover utilization |
| --- | ---: | ---: | ---: |
| A | 4,800 RPS | 7,000 RPS | 68.6% |
| B | 4,200 RPS | 7,500 RPS | 56.0% |

The three scenarios show losing region B is the tightest case for A. Designs must optimize for the worst-case failure scenario, not just the average scenario.

## 9. Load Shedding and Protecting the System When Capacity Is Insufficient

### 9.1. Prioritizing Requests

When total surviving capacity is less than total demand, not all requests can be processed normally. Determine:

- Which flows must be served.
- Which flows can be queued or processed later.
- Which flows can be temporarily disabled.
- Which tenants or request classes have different priorities.
- Concurrency and rate limits for each class.

Load shedding should fail fast on low-priority requests with an appropriate retryable response rather than letting every request slow down and time out. Retries need backoff and jitter to avoid creating amplified retry load.

### 9.2. Bulkheads and Concurrency Limits

Isolate connection pools, thread pools, or concurrency budgets across dependency groups so one heavy flow cannot exhaust all resources. Limit concurrent requests to databases or external APIs; use bounded queues and timeouts. Do not use unbounded queues, as they only delay overload and spike memory usage.

### 9.3. Circuit Breakers and Retry Budgets

Circuit breakers stop calling failing dependencies; retry budgets cap extra retries added onto base load. When a region is lost, many clients may retry simultaneously. If each request retries 3 times across multiple layers, total load can multiply several-fold. Explicitly specify retry layers, max attempts, backoff, jitter, and idempotency.

### 9.4. Capacity for Failback

When the failed region returns, do not immediately shift all traffic back if the region just started up, caches are cold, or data replication has not caught up. Failback is also a risky load shift. Ensure you:

- Verify data consistency and write authority.
- Warm caches and scale workloads before accepting heavy traffic.
- Shift incrementally or by weight if the router supports it.
- Monitor latency, errors, queues, and replication lag.
- Retain a path back to the currently stable region if possible.

## 10. Testing and Rehearsing Failover

### 10.1. Testing via Load Tests

Generate workloads representative of peak traffic, including route distributions, payloads, tenants, read/write mixes, and dependencies. Run a baseline with all regions healthy, then remove one region from traffic or simulate capacity loss. Measure:

- RPS and concurrency in each region.
- CPU, memory, throttling, networking, and Pending Pods.
- p95/p99 latency, 4xx/5xx, and timeouts.
- Database connections, throughput, IOPS, and lock waits.
- Queue lag, duplicate messages, and consumer recovery.
- Rate of shed requests and degraded features.
- Time from detection to reaching stable SLOs.

Load tests must be confined to authorized environments with controlled impact. Do not intentionally cause production outages outside approved change/chaos exercises.

### 10.2. Game Day / Chaos Exercise

An exercise can follow this sequence:

1. Confirm objectives, scope, duration, owner, and stop conditions for the drill.
2. Record baseline metrics and data state.
3. Isolate one region from traffic using the approved method.
4. Observe health checks, routing, autoscaling, and load on surviving regions.
5. Verify databases/queues and core business functions.
6. Measure RTO/RPO and compare against targets.
7. Recover the region and perform controlled failback.
8. Record bottlenecks, action items, owners, and deadlines.

### 10.3. Drill Stop Conditions

Drills need dedicated safety stops, such as:

- Error rate or latency exceeding critical limits.
- Databases/queues hitting hard limits or risking data loss.
- Traffic shifting to out-of-scope regions or affecting non-participating tenants.
- Inability to roll back routing or restore data write authority.
- Incidents affecting other production systems outside scope.

The facilitator must have authority to halt immediately, and recovery actions must be verified before starting.

## 11. Regional Failover Runbook

| Step | Action | Required evidence |
| --- | --- | --- |
| 1. Detect | Confirm region is unserviceable or severely degraded | Regional health checks, alerts, errors, and telemetry |
| 2. Assess | Identify fault scope, dependencies, and surviving capacity | N-1 capacity view and data plane status |
| 3. Protect | Enable degraded mode/load shedding if capacity is insufficient | Priority load and rate limits applied |
| 4. Route | Shift traffic per approved policy | Global LB/DNS/Gateway targets and actual traffic |
| 5. Scale | Bring up warm/cold capacity within quota limits | Replicas/nodes/instances Ready, dependencies retain headroom |
| 6. Validate | Run smoke tests, verify transactions, latency, and errors | SLOs, data consistency, queues, and KPIs pass |
| 7. Stabilize | Keep routing and capacity stable over observation window | No rising backlog or abnormal errors |
| 8. Recover | Restore failed region and prepare failback | Data sync, write authority, caches, and health checks pass |
| 9. Failback | Shift traffic incrementally if appropriate | Metrics stable in both old and new regions |
| 10. Review | Compare RTO/RPO, capacity, and action items | Incident report and improvement plan |

## 12. N-1 Capacity Checklist

### Before Declaring Multi-Region Capability

- [ ] Identify failure unit: region, zone, cluster, or dependency.
- [ ] Calculate peak load and traffic distribution per region.
- [ ] Recalculate load while removing each region one by one.
- [ ] Use sustainable capacity under SLO, not just nominal capacity.
- [ ] Include headroom for bursts, retries, warm-up, and forecast errors.
- [ ] Verify compute, memory, network, IPs, load balancers, and quotas.
- [ ] Verify databases, queues, caches, identity, secrets, and external APIs.
- [ ] Define RTO, RPO, write authority, and split-brain prevention.
- [ ] Verify warm/cold capacity and actual autoscaling times.
- [ ] Have degraded mode, load shedding, rate limits, and retry budgets ready.
- [ ] Have a separate failback plan.

### During Drills

- [ ] Record baseline before isolating the region.
- [ ] Verify actual routing and traffic distribution.
- [ ] Monitor load on every surviving region and every shared dependency.
- [ ] Verify SLOs, data integrity, queue lag, and user-facing workflows.
- [ ] Measure RTO/RPO and trigger safety stop if limits are exceeded.
- [ ] Do not expand traffic beyond verified capacity.

### After Drills

- [ ] Region recovered and controlled failback completed.
- [ ] Data, queues, and write authority reconciled.
- [ ] Record bottlenecks, quotas, and scale-up durations.
- [ ] Update capacity models, dashboards, runbooks, and action item owners.
- [ ] Schedule re-drills after fixing major bottlenecks.

## 13. Practice Exercises

### Exercise 1 — Calculating Load After Losing a Region

A service has a total peak of 10,000 RPS. Regions A/B/C receive 50%, 30%, and 20% respectively. When A is lost, the router redistributes traffic to B and C according to their current relative weights. Calculate the new load for B and C. If B's sustainable capacity is 6,000 RPS and C's is 5,000 RPS, does the system have enough capacity?

**Hint:** B receives (30/(30+20)=60\%\), equal to 6,000 RPS; C receives 40%, equal to 4,000 RPS. B hits 100% capacity with zero headroom; you must redistribute differently, add capacity, or shed load to meet safety targets.

### Exercise 2 — Checking Autoscaling and RTO

Region B needs 10 additional Pods after failover. Node provisioning takes 90 seconds, image pull/startup takes 45 seconds, and readiness takes 15 seconds. If RTO is 60 seconds, is relying solely on post-incident autoscaling sufficient? Propose preparation steps.

**Hint:** Minimum cold scale time is around 150 seconds if stages run sequentially, excluding detection and routing. Warm capacity, overprovisioned nodes/Pods, or degraded mode during scaling is required.

### Exercise 3 — Dependency as Bottleneck

APIs across three regions have sufficient N-1 capacity, yet all connect to a single database primary in region A. When A is lost, APIs in B/C cannot write. Identify the missing architectural piece.

**Hint:** Database replication/failover, write authority, fencing/leader election, RPO, and connection-switch procedures are needed. Multi-region compute does not resolve a single-region database dependency.

### Exercise 4 — Degraded Mode Decision

After losing a region, the two remaining regions can only handle 75% of normal load while preserving SLOs. Propose how to prioritize workloads and notify users.

**Hint:** Prioritize core transactions, authentication, and high-commitment flows; defer reports/exports/batches, apply queuing/rate limits, and return retry responses with backoff for low-priority requests. Clearly communicate temporarily limited features.

### Exercise 5 — Failback Planning

Region A has recovered after 40 minutes. Caches are cold, the database replica is catching up, and the load balancer can shift traffic by weight. Propose a failback sequence.

**Hint:** Verify replication lag and write authority, warm caches, scale workloads, run health checks and smoke tests; shift a fraction of traffic, monitor SLOs/queues, and only then ramp up gradually. Keep a fallback path to the currently stable state if regressions occur.

## Key Takeaways

- Multi-region is only fault-tolerant when surviving regions and their dependencies have enough sustainable capacity under failure scenarios.
- N-1 must be calculated for each lost region individually, using peak loads and SLO-compliant capacity.
- Headroom, warm capacity, autoscaling delays, quotas, and concurrency matter as much as Pod count or CPU.
- Databases, queues, caches, identity, secrets, and external APIs can be single points of failure even when compute is multi-region.
- DNS/global load balancing, connection reuse, and health checks determine actual traffic shifting speed.
- RTO/RPO, write authority, and degraded mode must be defined before an incident occurs.
- When capacity is tight, use load shedding, rate limiting, queuing, and retry budgets to protect critical flows.
- Both failover and failback require verifying traffic, data, SLOs, and capacity through realistic drills.
