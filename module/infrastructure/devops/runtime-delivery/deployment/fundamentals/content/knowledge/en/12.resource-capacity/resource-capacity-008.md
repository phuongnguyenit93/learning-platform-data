# Temporary Costs of Running Multiple Versions in Parallel

During a release, the new version is usually launched before the old version is completely stopped. This allows testing the new version, shifting traffic incrementally, and keeping a rollback path if errors occur. In return, the system must operate multiple versions concurrently for a period of time. Extra instances, buffer resources, cache initialization, database connections, logs, metrics, and networking infrastructure can all increase costs.

This cost is an intentional part of a safe deployment strategy. Blue-green may require running two nearly full workload groups; canary needs a new instance pool and capacity alongside the stable group; rolling updates typically require only a modest resource bump bounded by surge settings. Without advance planning, rollouts can hit quota limits, leave Pods unscheduled, force sudden autoscaler expansion, or push cloud bills higher than expected.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson focuses on estimating and controlling temporary costs when multiple versions run in parallel. The objective is to retain enough capacity for rollouts, control dependency impact, and set appropriate budget guardrails without weakening release recoverability.

## 1. Why does parallel execution increase costs?

When a new version is deployed, the old version typically must keep serving traffic until the new version reaches readiness, passes checks, and receives sufficient traffic. During this overlap window, both versions consume resources concurrently.

Additional cost drivers can include:

| Source | Why cost rises during parallel execution |
|---|---|
| CPU and memory | New instances are created while old instances remain running |
| Node/VM/container capacity | Cluster needs extra nodes or VMs to host surge workloads |
| Storage | Image layers, temporary volumes, snapshots, logs, and cache data can grow |
| Network | Image pulls, data syncing, replication, health checks, and inter-version traffic |
| Load balancers/gateways | Additional backends, listeners, rules, or processed requests |
| Databases | Both versions open connection pools; migrations or backfills increase I/O |
| Caches | New version requires cache warm-up or separate key namespaces |
| Message brokers | Old and new consumers may run together, adding connections and message processing |
| Observability | Logs, metrics, traces, and events grow due to extra instances and rollout telemetry |
| Licenses and per-instance billed services | Billable instances, cores, or agents increase temporarily |

Not every line item doubles. A blue-green deployment might double only application compute while sharing the database and load balancer; a fully isolated blue-green setup can double far more infrastructure components. Model the actual architecture instead of applying a fixed multiplier to every release.

### 1.1. Incremental cost differs from total cost

When budgeting, separate:

- **Baseline cost:** resources already required to serve current traffic.
- **Rollout cost:** extra resources needed to run the new version, keep the old version, and run verification.
- **Recovery reserve cost:** capacity retained to allow rollbacks or incident handling during the release window.
- **Post-rollout cost:** lingering resources caused by autoscaling, unshrunk replicas, debug logs/traces, or uncleaned temporary data.

For example, a service needs 10 Pods for normal load. If blue-green spins up 10 more Pods for the new version, total Pods during overlap can reach 20. Incremental application cost is roughly one 10-Pod pool, while total system cost also depends on databases, networking, nodes, and shared services.

### 1.2. Distinguishing requested, used, and billable resources

These three quantities are not the same:

- **Resource request:** resources declared for the scheduler or platform to place workloads and reserve capacity.
- **Resource usage:** actual CPU, memory, I/O, or network consumed by the workload.
- **Billable capacity:** units billed by the provider, such as node-hours, VM-hours, vCPU-hours, GB-months, requests, or egress.

A Pod with a low CPU request but spiking usage can still overload a node or get throttled. Conversely, requests set too high can force the cluster to spin up extra nodes even when the workload barely uses them. Estimates must consider requests/limits, measured usage, and how the platform bills.

## 2. Costs by rollout strategy

Different rollout strategies produce different levels of overlap. Actual scale also depends on workload isolation, replica counts, per-version resource profiles, old-version retention duration, and traffic distribution.

### 2.1. Rolling update

Rolling updates replace old instances with new ones in batches. During the update, some old and new instances run simultaneously. Surge parameters control maximum extra instances above desired replicas; unavailable parameters limit how many instances can be temporarily down.

For example, a Deployment has 20 replicas, `maxSurge` 25%, and `maxUnavailable` 0. The platform can create up to 5 extra Pods during the update, bringing peak Pods to roughly 25. That is a 25% temporary increase over desired Pods, not two full pools.

Cost advantages:

- Overlap is usually smaller than blue-green.
- Instances swap progressively and old ones are reclaimed as new ones become ready.
- Surge can be capped to bound capacity usage.

Points to watch:

- Setting `maxSurge` too low drags out rollouts and can lengthen total overlap time.
- Setting `maxSurge` too high demands extra cluster capacity in a short burst.
- High `maxUnavailable` can drop serving capacity if old instances terminate before new ones are ready.
- Coexisting versions must stay compatible across APIs, schemas, and messages during transition.

### 2.2. Blue-green

Blue-green prepares a new workload group alongside the existing group. Once the new group passes checks, traffic cuts over from blue to green. The old group is normally kept around for a period to enable fast rollback if needed.

If each group needs 20 Pods, overlap can involve 40 Pods. With completely separate environments, extra nodes, load balancers, networking, caches, and auxiliary services may also incur charges. Costs rise more than rolling updates, in exchange for fast traffic cutover and keeping the prior environment ready for fallback.

How long blue is retained after cutover is a major cost variable. Keeping it too long racks up node-hours and operational cost; deleting it immediately sacrifices fast rollback. Define retention time based on risk, SLOs, recoverability, and data compatibility.

### 2.3. Canary

Canary sends a small slice of workload or traffic to the new version before expanding. Looking only at traffic share might suggest a 5% canary needs only 5% of resources. That is rarely true.

The new version still needs minimum instances to:

- Boot and pass readiness.
- Serve routed requests.
- Absorb traffic bursts or uneven distribution.
- Handle warm-up, health checks, and smoke tests.
- Avoid overload if one instance fails.

Therefore, a canary serving 5% traffic may still require 1–3 replicas or a small pool exceeding 5% capacity depending on request size, per-request cost, and HA policy.

Canary is usually cheaper than full blue-green, though multi-stage observation can stretch overlap duration. Keeping the new pool running for many hours across stages can add up to meaningful cumulative cost.

### 2.4. Recreate

Recreate stops the old workload before starting the new workload. This eliminates parallel overlap and saves capacity, but typically introduces downtime or capacity gaps during switchover. Under high availability requirements, compute savings rarely justify business downtime costs.

Recreate fits only when downtime is acceptable, a maintenance window exists, or the workload does not need continuous availability. Check data state, queues, open connections, and startup time before picking this strategy.

### 2.5. Quick comparison

| Strategy | Typical overlap | Temporary cost | Characteristics |
|---|---|---|---|
| Rolling update | Partial old/new replicas | Low to moderate | Can bound surge; requires mixed-version compatibility |
| Blue-green | Two nearly full pools | High | Fast traffic cutover; preserves rollback path |
| Canary | Small new pool alongside stable pool | Low to moderate, time-dependent | Limits blast radius; needs multi-step observation |
| Recreate | Little or no overlap | Lower compute | Possible downtime or capacity drop |

This is a qualitative comparison. Actual cost depends on replica counts, instance sizes, rollout duration, topology, dependencies, and billing models.

## 3. Estimating peak capacity during overlap

Before a rollout, determine old workload counts, new workload counts, and per-replica resources. A basic estimate:

\[
C_{peak} = C_{old} + C_{new} + C_{rollout}
\]

Where:

- \(C_{old}\): capacity of the old version still required to run.
- \(C_{new}\): capacity of the new version.
- \(C_{rollout}\): auxiliary resources added by warm-up, jobs, sidecars, migrations, telemetry, or cutover tasks.

Calculate separately for CPU, memory, storage, network, and dependency limits. Never collapse everything into a single CPU number.

### 3.1. Calculating by replicas and resource requests

If old replicas number \(N_{old}\) with requests \(r_{cpu,old}\) and \(r_{mem,old}\), and new replicas number \(N_{new}\) with requests \(r_{cpu,new}\) and \(r_{mem,new}\), then:

\[
CPU_{peak} = N_{old} \times r_{cpu,old} + N_{new} \times r_{cpu,new}
\]

\[
Memory_{peak} = N_{old} \times r_{mem,old} + N_{new} \times r_{mem,new}
\]

Example:

- Old version: 10 replicas, each requesting 0.5 vCPU and 1 GiB memory.
- New version: 10 replicas, each requesting 0.7 vCPU and 1.2 GiB memory.

During blue-green overlap:

\[
CPU_{peak} = 10 \times 0.5 + 10 \times 0.7 = 12\ vCPU
\]

\[
Memory_{peak} = 10 \times 1 + 10 \times 1.2 = 22\ GiB
\]

Baseline capacity of the old version is 5 vCPU and 10 GiB. Incremental requests from the new version add 7 vCPU and 12 GiB, excluding OS, daemons, sidecars, or other workloads on nodes.

### 3.2. Calculating rolling surge

With rolling updates, if desired replicas are \(N\) and `maxSurge` ratio is \(s\), maximum Pods potentially needed during rollout are roughly:

\[
N_{peak} \approx N + \lceil N \times s \rceil
\]

For example, 20 replicas and 25% `maxSurge`:

\[
N_{peak} \approx 20 + \lceil 20 \times 0.25 \rceil = 25
\]

This is a Pod-count estimate and does not reflect resource differences between old and new versions or terminating Pods. Also factor in termination grace periods, volume attach/detach times, PodDisruptionBudgets, and scheduler constraints.

### 3.3. Canary does not scale linearly with traffic weight

If the new version receives traffic share \(p\), do not assume new replicas simply equal \(p \times N\). Minimum replicas must account for:

- Target throughput each replica handles safely.
- CPU/memory profile of representative requests.
- Minimum replicas for fault tolerance.
- Warm-up and cache requirements.
- Traffic distribution and session affinity.
- Spare factor when one replica becomes unavailable.

For instance, if a canary receives 5% traffic yet needs at least two replicas to avoid a single point of failure, new replicas remain two despite the small traffic weight.

### 3.4. Capacity must be evaluated cluster-wide

A new workload does not consume resources in isolation. It competes with:

- Other services on the same nodes.
- System daemons, network plugins, logging agents, and monitoring agents.
- Sidecars or proxies.
- Concurrent migration, backup, or batch jobs.
- Workloads with dedicated priorities or quotas.

Therefore, verify remaining capacity per node/zone, not only theoretical cluster totals. If nodes have spare CPU but lack memory or fail affinity checks, Pods can still sit in `Pending`.

## 4. Calculating temporary costs

Rollout cost can be estimated by multiplying extra resource quantities by usage duration and unit prices. For each resource type \(i\):

\[
Cost_{extra} = \sum_i Quantity_{extra,i} \times Duration_i \times UnitPrice_i
\]

Example billing units:

- vCPU-hours or VM-hours.
- GiB-hours for memory if billed separately.
- GB-months or GB-hours for storage.
- GB of egress or request counts.
- Load balancer-hours, rule-hours, or connection-hours.
- Per-core, per-node, or instance-hour licenses.

Many cloud providers bill by node/VM or service tier rather than per Pod. In that case, translate incremental workload requests into additional nodes/VMs required and their lifetime.

### 4.1. Node-based estimation formula

If a rollout requires \(K\) additional nodes, each priced at \(P\) per hour and active for \(T\) hours:

\[
Cost_{nodes} = K \times P \times T
\]

For example, needing two extra nodes at an assumed rate of \$0.40/node-hour for 3 hours:

\[
Cost_{nodes} = 2 \times 0.40 \times 3 = 2.40\ USD
\]

This is an illustrative calculation excluding storage, network, load balancers, observability, licenses, taxes, or dependency charges.

### 4.2. Calculating overlap duration

Overlap duration is more than just the time a pipeline runs the deploy command. It can encompass:

1. Pulling images and booting the new workload.
2. Warming caches or syncing data.
3. Running smoke tests and health checks.
4. Canary observation windows.
5. Shifting traffic and draining old connections.
6. Retaining the old version for rollback readiness.
7. Cleaning up resources and scaling nodes back to baseline.

If a canary rollout takes 45 minutes but the old version is retained for 2 more hours for observation, overlap cost must reflect the full 2 hours 45 minutes—or however long both pools coexist.

### 4.3. Direct and indirect costs

Direct costs appear on bills: compute, storage, load balancers, egress, licenses, and managed services. Indirect costs include operator engineering time, monitoring complexity, resource contention risk with neighboring workloads, and opportunity cost when reserve capacity cannot be used elsewhere.

A rollout might barely raise the bill if the cluster already has idle capacity, yet it still carries an opportunity cost by occupying that headroom during the release window. Conversely, a brief surge can trigger the autoscaler to spin up a new node and incur minimum billing increments or provider commitments.

## 5. Dependencies can bottleneck before compute

Running two versions in parallel can increase load on shared systems even when Pod counts grow modestly.

### 5.1. Database connection pools

If each replica opens up to \(M\) connections and there are \(N\) replicas, potential connections are:

\[
Connections_{max} = N \times M
\]

When two versions run together:

\[
Connections_{overlap} = N_{old}M_{old} + N_{new}M_{new}
\]

For example, 10 old replicas and 10 new replicas, each with a max pool of 20 connections, can demand up to 400 connections. The database may hit its limit or see elevated memory/CPU from extra sessions. Include migrations, admin connections, jobs, and other services sharing the database.

### 5.2. Cache warm-up and cache fragmentation

A new version may start with cold caches. During warm-up, it sends extra queries to databases or dependencies. If cache keys or schemas change, both versions may fail to share the cache efficiently, driving up memory usage and cache misses.

Controls:

- Rate-limit cache warm-up.
- Avoid flushing the entire cache simultaneously during rollouts.
- Monitor hit ratios, evictions, and backend query rates.
- Evaluate cache key compatibility across both versions.
- Throttle prefetch or cache-rebuild jobs.

### 5.3. Message consumers and background jobs

Two coexisting versions may consume from the same queues or run the same cron/background jobs. Without proper consumer groups, distributed locks, or leader election, the system can process work twice.

Determine:

- Do old and new consumers read the same queue?
- Can they run in parallel without duplicate processing?
- Is the message schema backward-compatible?
- Do cron jobs run on both versions?
- Are idempotency keys, deduplication, or leases preventing duplicate execution?

A safe rollout design may allow only one version to run scheduled jobs while both versions serve live requests. Express this ownership explicitly in configuration or coordination logic rather than relying on implicit assumptions.

### 5.4. Network and downstream APIs

The new version may generate extra requests from retries, warm-ups, syncing, or algorithmic changes. This increases egress, external API quota consumption, and downstream pressure. Monitor request rates, retry rates, timeouts, rate-limit responses, and request-billed costs.

## 6. Capacity headroom and quotas

Capacity headroom is spare capacity left after serving current load and planned workloads. It must accommodate the new workload during overlap without pushing the system past safe thresholds.

### 6.1. Determining headroom per resource

Do not check total CPU alone. Verify:

- Allocatable CPU and actual usage.
- Allocatable memory and working set.
- Ephemeral storage and disk I/O.
- Network bandwidth, conntrack, and connection limits.
- IP address / Pod CIDR capacity.
- GPUs or accelerators if required by the workload.
- Persistent volumes and storage quotas.
- Database connections, IOPS, and transaction throughput.
- API quotas, load balancer target limits, and cloud service quotas.

A cluster can have free CPU yet run out of Pod IPs, exhaust load balancer quotas, or lack nodes matching zone/affinity constraints. Preflight checks must verify these limits before starting.

### 6.2. Reserving for fluctuations and failures

Do not spend 100% of nominal headroom on rollouts. Keep a reserve for traffic spikes, node failures, autoscaling lag, and system workloads. Reserve levels depend on SLOs and load profiles; no single percentage fits every cluster.

Evaluate:

- Is remaining capacity sufficient after losing a node or zone?
- How long does the autoscaler take to add nodes?
- Do cloud quotas permit adding nodes at that time?
- Can you pre-scale before the rollout to avoid provisioning delays?
- Do critical workloads have appropriate priorities and disruption budgets?

### 6.3. Pre-scaling and post-rollout scale-down

Pre-scaling adds capacity ahead of the rollout so new workloads schedule immediately. This shortens Pod `Pending` time and reduces stalled rollout risk. Once the old version drains and terminates, node pools can scale back to baseline.

Pre-scaling incurs node charges earlier; scaling down too early can crowd Pods or trigger another scale-up cycle. Coordinate node boot time, image pulls, rollout pacing, and autoscaler cooldowns.

### 6.4. Quotas and provider limits

Quotas can apply to VM counts, vCPUs, IP addresses, load balancers, volumes, public IPs, or API requests. A rollout with ample theoretical capacity will still fail if quotas run out.

Before major releases:

- Check current quotas and active usage.
- Estimate peak surge and rollback capacity needs.
- Request quota increases ahead of time if needed.
- Verify limits per region/account/subscription.
- Never assume quotas will increase automatically mid-rollout.

## 7. Reducing cost while preserving recoverability

The goal is not to eliminate all overlap cost. Eliminate waste while preserving enough time and capacity for verification, traffic shifting, and recovery.

### 7.1. Choosing strategies by risk and capacity

- Rolling update fits when mixed-version execution is compatible and surge must be bounded.
- Canary fits when observing the new version on a subset of traffic with a small pool.
- Blue-green fits when fast cutover is needed and reserve capacity exists for two groups.
- Recreate fits workloads that tolerate downtime and need minimal overlap.

Do not pick a strategy on compute cost alone. Factor in data compatibility, rollback ease, recovery time, and downtime cost.

### 7.2. Bounding surge and concurrency

Set `maxSurge`, canary replica counts, concurrent rollouts, and migration jobs according to real capacity. Avoid deploying multiple heavy services simultaneously when they share node pools or databases.

Stagger releases in waves—for instance by region or service group—to smooth compute demand and prevent overlapping resource peaks.

### 7.3. Safely shortening overlap duration

Overlap duration shrinks when:

- Images are lean and image caches are properly warmed.
- Readiness and startup probes accurately match boot time.
- Smoke tests have clear scope and predictable runtimes.
- Metric gates are prepared beforehand instead of building dashboards mid-rollout.
- Continue/pause decisions have clear criteria and owners.
- Connection draining and cleanup are automated.

Never shrink observation windows so far that sample sizes are insufficient or load cycles are missed. A fast rollout that misses a bug can incur far higher incident costs than the overlap savings.

### 7.4. Separating heavy tasks from rollout windows

Where possible, schedule migration backfills, index rebuilds, cache prewarming, or large scans separately with rate limits. Avoid running heavy I/O jobs concurrently while traffic transitions between versions.

These tasks still require release coordination because they affect data compatibility. Separating timing does not mean separating governance.

### 7.5. Cleaning up temporary resources post-release

Once a release stabilizes:

- Delete or scale down the old-version pool per retention policy.
- Reclaim temporary nodes or scale node pools back to baseline.
- Remove temporary volumes, snapshots, and unneeded artifacts.
- Stop lingering warm-up, migration, or test jobs.
- Clean up temporary canary routes and backends once finished.
- Dial debug logs/traces back to normal operating levels.
- Confirm no autoscalers or minimum replica settings are pinning capacity unexpectedly high.

Cleanup must follow release state and recovery rules. Never delete the old version before the rollback window closes or data integrity is verified.

## 8. Rollout budgeting and guardrails

A release plan should estimate temporary resources and costs. For critical services, establish budget guardrails and threshold actions.

### 8.1. Information to include in estimates

- Old and new replica counts and per-version resource requests/limits.
- Projected additional nodes/VMs and instance types.
- Overlap duration and old-version retention period.
- Extra storage, snapshots, image transfers, and egress.
- Load balancer/gateway targets, connections, and request volume.
- Database connections, IOPS, storage, and migration load.
- Observability, licenses, and usage-billed services.
- Capacity reserved for node failures or rollbacks.
- Assumptions around traffic, warm-up, and approval wait times.

### 8.2. Example estimation table

| Line item | Assumed increase | Duration | Calculation |
|---|---:|---:|---|
| Compute nodes | 2 nodes | 3 hours | 2 × node hourly rate × 3 |
| Temporary storage | 100 GiB | 3 hours | 100 × GiB-hour rate |
| Egress/image pulls | 20 GiB | As incurred | GB transferred × egress rate |
| Load balancer | 1 extra target group | 3 hours | Per service rate |
| Observability | 5 GiB extra logs | Per retention | Ingestion/storage volume |
| Database | 100 extra connections | 3 hours | Verify limits and pricing model |

Numbers merely illustrate itemization. Some providers do not bill directly per connection or target group; translate those into actual service tiers and pricing models.

### 8.3. Budget guardrails

Define thresholds such as:

- Maximum added nodes or replicas.
- Maximum lifetime of canary/blue-green pools.
- Rollout concurrency caps.
- Alerts when node pools scale beyond estimates.
- Pausing rollout expansion when quotas or capacity run short.
- Requiring approval when projected cost exceeds the release budget.

Never auto-terminate a new workload solely because costs pass a threshold if doing so could cause a service outage. Guardrails should choose safe actions like pausing the rollout, notifying the owner, or requesting approval. Cleanup actions must follow release state and recovery plans.

## 9. Example: calculating blue-green overlap cost

Suppose **inventory-api** runs 12 replicas. Each old replica requests 0.5 vCPU and 1 GiB memory. The new version needs 0.75 vCPU and 1.25 GiB memory per replica. Blue-green keeps both pools running for 90 minutes for verification and rollback readiness.

Old pool capacity:

\[
CPU_{old} = 12 \times 0.5 = 6\ vCPU
\]

\[
Memory_{old} = 12 \times 1 = 12\ GiB
\]

New pool capacity:

\[
CPU_{new} = 12 \times 0.75 = 9\ vCPU
\]

\[
Memory_{new} = 12 \times 1.25 = 15\ GiB
\]

During overlap, the two application pools alone require:

\[
CPU_{peak} = 6 + 9 = 15\ vCPU
\]

\[
Memory_{peak} = 12 + 15 = 27\ GiB
\]

Compared to the old pool baseline, incremental requested capacity is 9 vCPU and 15 GiB. At illustrative unit rates of \$0.12/vCPU-hour and \$0.01/GiB-hour for extra capacity, converted compute/memory cost over 1.5 hours is:

\[
Cost = (9 \times 0.12 + 15 \times 0.01) \times 1.5
= 1.845\ USD
\]

This is a hypothetical conversion model for learning calculation mechanics, not a provider price sheet. If infrastructure bills by node-hour, compute extra nodes needed based on bin packing, allocatable capacity, and actual node types. Also add network, load balancer, log/trace, storage, database connection, and warm-up costs where applicable.

If the team keeps the old pool for 4 hours after cutover instead of 90 minutes, overlap cost grows proportionally with time. Therefore, base old-version retention on rollback targets and risk, then track it as a time-bounded resource.

## 10. Risks of optimizing purely for cost

| Flawed optimization | Consequence | Control |
|---|---|---|
| Setting surge to 0 on every rollout | New version waits for old instances to stop, cutting capacity or causing downtime | Choose surge based on SLOs and capacity |
| Keeping blue-green indefinitely with no limit | Compute and license costs accumulate | Set retention windows and cleanup ownership |
| Running a tiny single-replica canary | One instance failure breaks the canary; metrics are unrepresentative | Enforce minimum replicas and baseline capacity |
| Scaling down nodes right after cutover | May evict workloads, slow rollbacks, or starve capacity | Wait for verification and honor cooldowns |
| Cutting observation windows too short | Misses delayed errors or load-cycle bugs | Use windows with adequate samples and business signals |
| Running non-idempotent jobs on both versions | Duplicate message, transaction, or batch processing | Single leader, locks, deduplication, and ownership |
| Ignoring database connections | Database overloads despite spare compute | Estimate total pools and bound connections |
| Ignoring image pull/egress | Longer rollouts and data transfer fees | Cache images sensibly; place registries near clusters |
| Autoscaler adds nodes without quota | Pods sit Pending; rollout stalls | Check quotas and pre-scale ahead |
| Deleting old version before reconciliation | Loses rollback path or leaves inconsistent data | Clean up only after gates and retention policies pass |

## 11. Pre-rollout capacity and cost checklist

### Workload and strategy

- [ ] Selected rolling, blue-green, canary, or recreate based on risk and SLOs.
- [ ] Old/new replica counts and resource requests/limits are defined.
- [ ] Surge, minimum replicas, and overlap duration have been calculated.
- [ ] Terminating Pods, sidecars, system daemons, and shared workloads are included.
- [ ] Timing and conditions for cleaning up the old version are defined.

### Capacity and dependencies

- [ ] CPU, memory, storage, network, and IP capacities cover peak load.
- [ ] Node/zone placement and affinity constraints can be met.
- [ ] Autoscalers, node provisioning, and cloud quotas have been checked.
- [ ] Database connections, IOPS, queue throughput, and API quotas cover both versions.
- [ ] Cache warm-ups, image pulls, migrations, and background jobs are rate-limited.
- [ ] Jobs/consumers/schedulers will not double-execute unexpectedly.

### Cost and guardrails

- [ ] Estimated compute, storage, network, load balancers, observability, and licenses.
- [ ] Overlap duration and retention windows have assigned owners.
- [ ] Budget/capacity thresholds and breach actions are defined.
- [ ] Alerts trigger if autoscalers expand excessively or temporary resources linger past deadline.
- [ ] Opportunity cost and rollback reserve capacity are accounted for.

### Post-rollout

- [ ] New version passed health, metric, and business gates.
- [ ] Traffic shifted as planned and old connections drained.
- [ ] Old version deleted only after the rollback window closed.
- [ ] Temporary nodes/replicas/volumes/routes reclaimed on schedule.
- [ ] Debug logs, traces, and caches returned to normal operating levels.
- [ ] Actual costs compared against estimates and variances recorded.

## 12. Measuring rollout cost and efficiency

Key metrics for evaluating resource usage during releases:

- **Peak capacity ratio:** rollout peak capacity relative to baseline.
- **Surge duration:** how long temporary extra resources remain active.
- **Temporary resource cost:** cost of temporary nodes, volumes, network, and services.
- **Capacity utilization:** CPU/memory usage versus requests and allocatable capacity.
- **Pod pending time:** how long new workloads wait for resources.
- **Autoscaler response time:** lag from capacity shortage until new nodes become Ready.
- **Dependency saturation:** usage of database connections, IOPS, queues, and API quotas during rollout.
- **Cleanup delay:** time from release completion until temporary resources are reclaimed.
- **Rollback readiness:** ability to preserve enough capacity to revert within the committed window.

Tracking by release ID enables cost comparisons across releases. If a rollout exhibits an unusually long overlap window, investigate causes such as slow image pulls, misconfigured readiness, missing gate metrics, slow approvals, or manual cleanup.

Do not judge success solely by lowest cost. Spending extra capacity on a rollout that prevents major downtime or data corruption can be far more economical overall. Balance release costs against outage costs and availability requirements.

## 13. Conclusion

Running multiple versions in parallel creates temporary costs across compute, memory, storage, network, databases, caches, queues, load balancers, and observability. The magnitude depends on rollout strategy: rolling typically bounds surge, canary maintains a small pool with minimum redundancy, and blue-green may require two nearly full pools during overlap.

Before deploying, calculate peak capacity per resource, check quotas and dependencies, estimate overlap duration, and budget using actual billing units. Once a release stabilizes, reclaim temporary resources per retention policy and reconcile actual costs. This approach ensures teams retain enough capacity for safe rollouts and recovery while keeping incremental costs under control.
