# Checking Capacity, Quotas, and Scale-Out Readiness

## 1. Why Check Capacity Before Deployment?

A deployment may need to run old and new versions concurrently. During a rolling deployment, the system typically starts new replicas before stopping old replicas to maintain serving availability. Consequently, resources required during the transition period can exceed steady-state usage after the rollout finishes.

A capacity check determines whether the environment has enough resources to execute the planned change. A quota check determines the resources permitted under cluster, namespace, cloud account, or service policies. A scale-out readiness check verifies that the platform can actually create, schedule, launch, and bring additional replicas into service.

These three checks are related, yet answer different questions:

- **Capacity:** how much CPU, memory, storage, IP space, and processing headroom remains in the system?
- **Quota:** what is the maximum amount of resources or objects the deployment scope is permitted to consume?
- **Scale-out readiness:** when additional replicas are requested, can resources be provisioned in the right place, at the right time, while satisfying operational constraints?

For example, an API runs 12 replicas and plans to deploy a new version with up to 3 additional surge replicas during the rolling update. The temporary replica count can reach 15. If the cluster only holds enough capacity for 12 replicas, the rollout can stall even while the current system appears healthy. If the cluster has spare CPU and RAM but the namespace has exhausted its quota, Pod creation requests will still be rejected. If quota remains but no single node has enough fitting capacity or the subnet is out of IP addresses, new replicas still cannot start.

Pre-deployment checks must evaluate current state, transient surge demand during transition, and remaining headroom after the change. The goal is to spot limits before modifying production, avoiding a state where part of the new version is created without enough capacity to finish the rollout.

## 2. Distinguishing Usage, Available Resources, and Headroom

Do not judge capacity simply by looking at current CPU or RAM utilization percentages. Platforms may allocate resources based on requests, reservations, quotas, or hard limits. A host with idle CPU may still refuse new workloads if its declared or allocated capacity is already exhausted.

Concepts to distinguish:

| Concept | Meaning | Question to answer |
|---|---|---|
| Usage | Resources actively consumed by workloads at measurement time | How much CPU/RAM is actually being used right now? |
| Requested/reserved | Resources requested or reserved by workloads | How much capacity has the platform already committed? |
| Allocatable | Host/cluster resources available to workloads after subtracting system reservations | Which nodes can schedule additional workloads? |
| Limit | Maximum usage enforced on a workload or group of workloads | What is the most a workload can consume? |
| Quota | Total resources or object counts allowed within a scope | How much more can the namespace or account create? |
| Headroom | Remaining spare capacity after accounting for current demand and committed obligations | Is there enough space for rollout and traffic variations? |

In container orchestration platforms, schedulers usually check resource requests against node allocatable capacity to decide whether a Pod fits. Actual CPU and RAM usage being lower than requests will not let new Pods schedule if total requests already saturate allocatable capacity. Conversely, setting requests too low relative to real demand lets the scheduler pack too many workloads onto the same node; workloads then compete for resources, causing throttling, memory pressure, or eviction.

Headroom must be calculated for the proper scope: per node, pool, cluster, namespace, deployment zone, and resource type. Cluster-wide total capacity may look sufficient while a specific node pool is short. A workload needing GPUs or fast disks cannot use spare CPU/RAM on nodes lacking those resources.

### Demand Estimation Formulas

For a workload with $N$ replicas where each replica requests $R$ units of a resource, baseline declared demand is:

\[
D_{\text{base}} = N \times R
\]

If the rollout can create up to $S$ additional concurrent replicas, temporary demand is:

\[
D_{\text{rollout}} = (N + S) \times R
\]

Headroom after accounting for other workloads can be estimated as:

\[
H = C_{\text{allocatable}} - D_{\text{current}} - D_{\text{rollout-extra}}
\]

Here, $C_{\text{allocatable}}$ is allocatable capacity, $D_{\text{current}}$ is total current requests or reservations in the evaluated scope, and $D_{\text{rollout-extra}}$ is the extra capacity required by the rollout. Across multiple resource types, calculate CPU, RAM, storage, IPs, and related quotas separately.

This formula serves as initial screening. It does not guarantee scheduling will succeed, because placement also depends on per-node distribution, affinity, topology, specialized devices, and other constraints.

## 3. Calculating Demand During Rollout

Deployment demand is not just the final replica count. Read the rollout strategy and calculate how many old and new replicas can coexist.

In a rolling update, parameters like max surge (maximum extra replicas created) and max unavailable (maximum replicas allowed to be temporarily unavailable) define the transition shape. If configuration permits 25% surge on 12 replicas, the platform may need room for 3 new replicas on top of the existing 12. If a strategy requires creating the entire new group before removing the old group, temporary demand can nearly double.

| Strategy | Typical capacity demand | What to check |
|---|---|---|
| Rolling update | Old and new coexist per max surge and max unavailable | Maximum replica spike, readiness, and per-batch schedulability |
| Blue-green | Two environment groups or versions may run concurrently | Capacity for the new green group while the old blue group still serves |
| Canary | A small new-version group runs alongside the stable group | Capacity for canary, test traffic, and scaling percentages |
| Recreate | Stops old group before starting new group | May need less concurrent capacity, but incurs downtime |
| Pre-rollout scale-out | Scales infrastructure or baseline replicas prior to release | Node provisioning time, cloud quotas, and warm-up time |

Do not pick batch sizes based solely on replica count. A small batch can still consume large amounts of RAM if each replica is heavy; a large batch can strain the registry, network, database, and initialization systems. Beyond application resources, account for transient load when multiple replicas pull images, warm caches, run migrations, or open connection pools simultaneously.

### Calculation Example

A service runs 12 replicas. Each replica declares requests of 500 millicores CPU and 1 GiB RAM. Rolling update settings allow up to 3 extra replicas during transition.

| Component | CPU request | RAM request |
|---|---:|---:|
| 12 existing replicas | 6 CPU | 12 GiB |
| 3 surge replicas | 1.5 CPU | 3 GiB |
| Total app demand during rollout | 7.5 CPU | 15 GiB |

Suppose after subtracting other workloads, the node pool has 9 CPU and 18 GiB allocatable remaining. In aggregate, the rollout has roughly 1.5 CPU and 3 GiB of headroom. However, the team must still check whether individual nodes can accept Pods given their request sizes, topology, and Pod limits. If four nodes have 0.3 CPU, 0.35 CPU, 0.4 CPU, and 0.45 CPU free respectively, total free CPU is 1.5, yet no single node has the 0.5 CPU needed for one replica. RAM can suffer from the same per-node fragmentation.

This example shows aggregate capacity is necessary, while per-node placement capability is what actually enables creating replicas.

## 4. Checking CPU, Memory, and System Resources

### CPU

CPU must be evaluated at both usage and request/reservation levels. Check:

- Total allocatable CPU of the node pool and the amount already requested.
- CPU usage, throttling, and CPU wait time during peak hours.
- CPU demand during startup, cache loading, or background tasks.
- CPU reserved for the OS, daemons, security agents, and monitoring agents.
- CPU architecture or instruction set constraints if the workload has specific requirements.

A new replica can consume more CPU than normal during its first few minutes due to JIT compilation, warm-up, data loading, or cache building. Relying only on low average usage can underestimate startup demand.

### Memory

RAM must be evaluated across working set, requests, limits, and peak usage. Check:

- Total memory requests/reservations and allocatable memory.
- Peak memory, growth trends over time, and container/VM limits.
- Memory pressure, swap, OOM kills, and evictions.
- Temporary memory needed during startup or migrations.
- Memory reserved for the OS and node daemons.

If limits are too low, new replicas can be OOM-killed during warm-up. If requests are too low, the scheduler may overcommit replicas onto a node even if actual memory looks fine at measurement time. Use peak data from a representative time window rather than a single snapshot.

### Disk and I/O

Free disk space alone does not reflect full storage capability. Check:

- Filesystem, volume, and ephemeral storage capacity.
- IOPS, throughput, latency, and storage class limits.
- Space for image caches, logs, temporary files, and initialization data.
- Maximum attachable volumes per node or zone.
- Volume expansion capability and provisioning time.
- Space needed for snapshots, backups, or temporary migration data.

Multiple new replicas pulling large images or initializing data concurrently can trigger I/O bursts. A volume with enough capacity that hits an IOPS cap will still slow down startup and readiness.

### Other Resources

Some workloads depend on resources that cannot be converted into CPU/RAM:

- GPUs, FPGAs, or specialized hardware devices.
- Huge pages, local SSDs, or specific storage tiers.
- File descriptor counts, process/thread limits, and kernel limits.
- Network bandwidth, connection tracking tables, or socket limits.
- Commercial software license seats or concurrent session limits.

Identify these specialized resources from application requirements and platform settings. If a replica needs a specialized device, verify available devices exist in the right node pool.

## 5. Checking Quotas and Limits

Quotas are limits enforced across an administrative scope. They can apply at the namespace, project, cloud account, subscription, region, cluster, or individual service level. Quotas usually take two forms:

- **Resource quotas:** CPU, RAM, storage, IP counts, volume counts, load balancers, or node counts.
- **Object count quotas:** number of Pods, VMs, services, volumes, public IPs, API requests, or creatable resources.

In Kubernetes, `ResourceQuota` caps total requests/limits or object counts within a namespace. `LimitRange` sets defaults or min/max request and limit constraints for individual containers or Pods. `ResourceQuota` and `LimitRange` play different roles: one bounds aggregate consumption in a scope, while the other constrains per-object values. Available quota does not guarantee the scheduler can place a Pod; nodes still need allocatable capacity and constraint satisfaction.

In cloud environments, quotas can cap VMs by instance family, vCPUs, volume capacity, IP addresses, or load balancers per region. An account may have overall quota left while hitting the limit for a specific instance type. A managed service may have capacity while account API quotas or rate limits block creation calls.

### Quota Verification Process

1. Identify every relevant quota scope: account, project, region, cluster, namespace, and dependent services.
2. Fetch current quota limits and consumption from platform APIs or consoles.
3. Calculate the increase based on replica counts, resource profiles, and rollout strategy.
4. Add demand from other approved or pending changes scheduled in the same window.
5. Check hard limits, rate limits, per-resource-type quotas, and organizational policies.
6. Confirm quota suffices for both rollout surge and normal post-rollout operation.
7. If insufficient, request a quota increase or adjust the plan before starting.

Do not check quota only at planning time and assume it stays unchanged. Another team could provision resources in the same project before your deployment pipeline runs. For critical changes, re-verify right before provisioning and manage conflicts with locks or reservations if supported by the platform.

## 6. Checking Schedulability and Replica Distribution

Having enough aggregate CPU and RAM does not guarantee replicas can be created. The scheduler must find nodes satisfying every Pod or workload constraint.

Common factors:

- **Node selectors and affinity:** Pods can be placed only on nodes with matching labels or pools.
- **Taints and tolerations:** nodes may reject workloads lacking matching tolerations.
- **Pod anti-affinity:** replicas requiring spread cannot add another copy if all eligible nodes already host a replica.
- **Topology spread constraints:** require balanced distribution across zones, racks, or hostnames.
- **Pod capacity:** a node may hit its max Pod count limit even with spare CPU and RAM.
- **Specialized hardware:** GPUs, local storage, or specific CPU architectures may exist on only a subset of nodes.
- **Persistent volumes:** volumes must provision, attach, and match node topology.
- **Node health:** NotReady, cordoned, or under-maintenance nodes cannot accept normal workloads.

Check capacity per pool and per fault domain. If an application requires at least one replica per zone, one zone running out of capacity can prevent the rollout from meeting distribution policy. If all eligible nodes are cordoned for maintenance, cluster-wide spare capacity is meaningless for that workload.

### Pod Disruption and Rollout

`PodDisruptionBudget` (PDB) limits how many Pods can be voluntarily disrupted simultaneously. A PDB does not create extra capacity and does not guarantee a rollout can finish. Evaluate PDBs alongside max surge, max unavailable, ready replica counts, and real capacity. Overly strict PDBs can block node drains or replacements; overly loose PDBs can drop available replicas too low during maintenance.

For VMs or bare-metal servers, equivalent concepts include host placement policies, anti-affinity, fault domains, reservations, maintenance modes, and VM-per-host limits. Teams must verify placement locations and fault-domain spread rather than looking only at total cluster CPU.

## 7. Network, IP, and Dependency Capacity

New replicas need more than compute slots. They can require IP addresses, DNS entries, load balancer targets, registry access, and connections to databases or message brokers.

Items to verify:

- IP ranges or Pod CIDRs have enough addresses for expected replicas and growth.
- Subnets have usable IP addresses remaining after accounting for reserved addresses.
- CNI, overlay networks, route tables, and security policies permit creating new endpoints.
- Load balancers or ingresses have remaining backend/target quota and endpoint registration capacity.
- DNS can update records or service discovery as endpoint counts change.
- Network policies, firewalls, and connection tracking do not drop traffic from new replicas.
- Bandwidth and concurrent connection limits suffice for post-scale-out load.

Beyond networking, calculate dependency capacity. Scaling from 12 to 15 replicas where each replica opens up to 40 database connections increases potential connection pool demand from 480 to 600. The database may exhaust connection limits before cluster CPU or RAM approaches thresholds. Message brokers, caches, external APIs, license servers, and authentication systems may also have quotas or connection caps.

Scaling out expands application-tier capacity only if dependent tiers can absorb the extra load. An application can add replicas successfully yet overload the database when all replicas open connections simultaneously. Therefore, capacity checks must account for cascading load on dependencies, connection pools, rate limits, and external service quotas.

## 8. Autoscaling and Time to Provision New Capacity

Autoscaling can add replicas or nodes when demand rises, but not always instantaneously. Distinguish between:

- **Horizontal Pod Autoscaler (HPA):** adjusts replica count based on metrics such as CPU, memory, or custom metrics.
- **Vertical Pod Autoscaler (VPA):** recommends or adjusts container requests/limits per configuration and supported mode.
- **Cluster/node autoscaler:** adds or removes nodes to satisfy unschedulable workloads.
- **Cloud autoscaling group:** creates or terminates VMs according to group scaling policies.

An autoscaler needs time to detect load, call cloud APIs, provision instances, boot the OS, start agents, join the cluster, pull images, and reach Ready state. If cloud quota is exhausted or the region lacks the right instance type, the node autoscaler cannot create more capacity.

Before deployment, verify:

- Autoscalers are enabled and targeting the right node pools.
- Min/max replica and min/max node bounds do not block planned scale.
- Metric sources are working without lag or missing data.
- Node templates specify the right instance types, disks, networks, and service identities.
- Cloud quotas cover new nodes and associated resources.
- Node provisioning time is shorter than, or accounted for within, the rollout timeout.
- Pre-warmed headroom exists if the rollout cannot wait for autoscaling.
- Scale-down will not remove nodes hosting critical workloads or needed volumes.

Do not treat autoscaling as a promise that capacity will always appear on demand. For time-sensitive releases, keep headroom ready or scale up ahead of time, wait for nodes to become Ready and verify them, then begin the rollout.

## 9. Scale-Out Rehearsals and Practical Verification

Quota and metric reports are necessary, yet may miss subtle constraints. A controlled replica creation test verifies the entire chain from API to runtime.

Rehearsals can be run in staging or with an equivalent test workload:

1. Use the same resource classes, affinity, tolerations, volumes, and network policies as the production workload.
2. Request additional replicas matching the expected batch or surge size.
3. Verify the scheduler places replicas onto appropriate nodes/zones.
4. Check image pulls, secret mounts, volume attachments, IP assignments, and service discovery registration.
5. Wait for startup and readiness, and verify connectivity to dependencies.
6. Apply appropriate test load to confirm CPU, RAM, I/O, and connection pool headroom.
7. Measure the time from requesting scale-out until replicas become ready.
8. Collect scheduler events, logs, metrics, and quota errors.
9. Tear down the test workload and verify resources are released as expected.

If you cannot run test creations in production, use dry-run, policy validation, scheduler simulation, or an equivalent staging environment. However, dry-run only verifies what tools can check statically; it does not prove actual runtime quotas, per-node capacity, image pulling, or dependency reachability at release time.

Do not generate test load or test replicas beyond approved scope. The goal is to verify provisioning capability without pressuring live services. Record rehearsal results with timestamp, environment, configuration, and replica count so reviewers know which conditions were verified.

## 10. Deployment Blocking Criteria and Remediation Options

A capacity check must yield a clear verdict: eligible, conditionally eligible, or ineligible.

| Outcome | Example condition | Action |
|---|---|---|
| PASS | Headroom and quotas suffice; node placement, network, and dependencies are satisfied | Allow next deployment step |
| PASS WITH LIMITS | Capacity suffices only for smaller batches or a single deployment zone | Adjust batch size, surge, or release schedule and re-verify |
| BLOCKED | Quota exhausted, lacking eligible nodes, out of IPs, or dependency cannot absorb load | Stop before modifying state; add capacity or resolve limits |
| UNKNOWN | Missing data, stale metrics, unreachable quota API, or unclear constraints | Gather evidence; never treat UNKNOWN as PASS |

Blocking thresholds should be predefined. For example, do not start rollout if projected post-surge capacity exceeds allocatable resources, remaining quota falls below demand, database connection headroom is insufficient, or a mandatory zone has nowhere to place replicas.

When capacity is insufficient, options include:

- Expand node pools or VM groups after verifying quotas and provisioning time.
- Request cloud or namespace quota increases.
- Reduce batch size or max surge to lower peak concurrent demand.
- Defer rollout to low-traffic periods if business requirements permit.
- Target another node pool or zone if architecture and policies allow.
- Correct mis-sized requests after re-profiling the workload through a review process.
- Optimize image size, startup, connection pools, or resource consumption.
- Pause test workloads or non-essential tasks per policy.

Never lower requests/limits solely to squeeze past quotas without measurement data. Under-declared requests mislead the scheduler; overly tight limits risk CPU throttling or OOM kills. Resource tuning must rely on real profiles, peak load, and performance requirements.

## 11. Example Pre-Rollout Check for a Service

A team prepares to update `inventory-api`, currently running 8 replicas. During the rolling update, target replicas remain 8 and settings allow up to 2 surge replicas before replacing old ones. Each replica requests 1 CPU and 2 GiB RAM, and can open up to 30 database connections.

The team checks these dimensions:

| Item | Incremental demand | Required verification |
|---|---:|---|
| CPU requests | 2 CPU | Node pool has at least 2 allocatable CPU placeable per topology |
| RAM requests | 4 GiB | Sufficient RAM on eligible nodes including overhead |
| Pod count | 2 Pods | Namespace and cluster have Pod quota remaining |
| Database connections | Up to 60 connections | Database has connection headroom after other workloads |
| Pod IPs | 2 addresses | CNI/subnet has free IPs and policy permits |
| Load balancer targets | 2 endpoints | Backend quota and health checks accept new endpoints |
| Image storage/network | 2 pulls or cache hits | Nodes have disk space, registry is reachable, bandwidth suffices |

Suppose total CPU and RAM in the node pool are sufficient, yet both nodes with matching labels have already hit their Pod-count cap. Aggregate capacity may look adequate, but scale-out readiness must be marked **BLOCKED** because the scheduler has nowhere to place replicas. The team can add nodes to the pool, adjust placement policies after review, or reduce surge replicas if rollout availability requirements still hold.

If database quota has only 40 connections remaining while max surge needs 60, adjust connection pools or increase database capacity before rollout. Successfully creating Pods does not mean the new service can serve reliably if a dependency saturates.

Once all checks pass, the team deploys two replicas per batch, waits for readiness, verifies the API and database, and then proceeds to replace old replicas. Throughout the rollout, dashboards track replica count, resource usage, connection counts, errors, and latency against baseline.

## 12. Pre-Deployment Capacity Checklist

**Scope and Demand:**

- [ ] Identify relevant environment, cluster, namespace, node pool, region, and dependencies.
- [ ] Record current replicas, target replicas, max surge, and max unavailable.
- [ ] Calculate CPU, RAM, disk, I/O, and specialized resource demand for the transition window.
- [ ] Include demand from other workloads and concurrent scheduled changes.
- [ ] Use peak or representative data covering high traffic, startup, and warm-up.

**Capacity and Quotas:**

- [ ] Compare usage, requests/reservations, limits, and allocatable capacity.
- [ ] Verify capacity per node pool, node, zone, or fault domain.
- [ ] Check resource quotas and object-count quotas across all relevant scopes.
- [ ] Check Pod, VM, volume, IP, load balancer, and API rate limits.
- [ ] Confirm remaining quota covers both surge demand and spare buffer.

**Scale-Out Readiness:**

- [ ] Node placement satisfies selectors, affinity, taints/tolerations, and topology spread.
- [ ] Required Pod slots and IP addresses are available.
- [ ] Image registries, secret managers, and volumes are reachable from target nodes.
- [ ] Storage has sufficient capacity, IOPS, throughput, and attachment slots.
- [ ] Load balancers, DNS, and service discovery can register new endpoints.
- [ ] Dependencies such as databases, caches, brokers, and external APIs have connection/rate headroom.

**Autoscaling and Rehearsal:**

- [ ] Autoscalers have appropriate min/max bounds, working metrics, and sufficient cloud quota.
- [ ] Node provisioning and warm-up times fit within rollout timeouts.
- [ ] Pre-existing headroom or a pre-release scale-up plan is ready.
- [ ] Equivalent replica creation was tested in an appropriate environment, or check limitations are documented.
- [ ] Evidence of scheduler behavior, quotas, metrics, readiness, and scale-out timing was collected.

**Release Decision:**

- [ ] Criteria for PASS, PASS WITH LIMITS, BLOCKED, and UNKNOWN are defined.
- [ ] Batch size and max surge match available headroom.
- [ ] Owners are assigned to resolve missing quotas or capacity.
- [ ] Requests/limits are not reduced without profiling data and review.
- [ ] Check results are stored with the change record and measurement timestamp.
- [ ] Capacity and quotas are re-checked right before execution if concurrent changes may occur.

A trustworthy capacity check proves aggregate resources, granted quotas, and actual workload placement capability on infrastructure. By accounting for surge demand, checking dependencies, and rehearsing replica creation before release, operations teams can spot bottlenecks early and size the rollout appropriately. This gives the new version enough room to start, pass readiness, and take traffic without exhausting resources needed by the serving system.
