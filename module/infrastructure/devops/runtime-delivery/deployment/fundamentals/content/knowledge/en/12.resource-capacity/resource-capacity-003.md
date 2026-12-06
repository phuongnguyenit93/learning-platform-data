# Reserve Capacity for New Replicas and Old Versions

During a rolling update, new versions are typically created before old versions are stopped. For a period of time, both versions coexist and concurrently consume CPU, memory, network connections, storage space, or platform quotas. If a cluster only has enough resources for the normal running replica count, the orchestrator may fail to create new replicas; if old replicas are stopped too early to make room, the service may lose serving capacity.

Therefore, deployments require a capacity plan for the entire transition phase. Teams must calculate the resources of both old and new versions while they overlap, keep buffer headroom for load spikes or node failures, and define conditions to scale up, hold, or scale down replicas. In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this is part of selecting a rollout strategy and ensuring the new version can replace the old version without degrading service.

## 1. Why does a rollout need reserve capacity?

Suppose a service has four replicas serving traffic. When a rolling update starts, the orchestrator creates one new replica. While the new replica starts up and waits for readiness, all four old replicas may still be serving. Only after the new replica becomes ready is one old replica stopped. Thus, replica counts and resource consumption can exceed normal steady-state levels.

Without reserve capacity, several issues can occur:

- New Pods or instances get stuck in `Pending` because no node has enough requested CPU or memory.
- The orchestrator is forced to terminate old instances before new ones are ready, reducing serving capacity.
- HPA tries to add replicas as load rises, but the cluster has no room to schedule them.
- The new version consumes more resources and causes contention for neighboring workloads.
- Blue-Green needs to run two environments simultaneously, but quotas or budgets fall short.
- A node fails mid-rollout, wiping out buffer capacity right when the system needs it most.

Rollout capacity planning is not just counting replicas. You must also account for resources per replica, system overhead, quotas, topology constraints, actual load, and the duration both versions run together.

## 2. Distinguishing steady-state capacity from transition capacity

Suppose a service has \(N\) replicas in steady state. Each replica requests \(R\) CPU and \(M\) memory. If deployed by creating up to \(S\) new replicas before removing old replicas, temporary resource demand is roughly:

\[
CPU_{rollout} \approx (N+S)\times R
\]

\[
Memory_{rollout} \approx (N+S)\times M
\]

This is a simple model assuming all replicas share identical resource requests. In practice, add resources for other workloads, DaemonSets, monitoring systems, sidecars, background processes, and node overhead.

For example, a service has 6 replicas, each requesting 500 millicores of CPU and 768 MiB of memory. If the rollout permits creating 2 additional replicas, request demand during the overlap window is:

- CPU: \(8 \times 0.5 = 4\) CPU.
- Memory: \(8 \times 768 = 6144\) MiB, equivalent to 6 GiB.

This covers only that service. The cluster must also have enough allocatable capacity after subtracting system resources and other workloads. If the new version requests more memory than the old version, calculate each group separately instead of multiplying a single value.

## 3. Calculating resources for two coexisting versions

During a rollout, the old and new versions may have different requests or usage profiles. Let:

- \(N_o\): number of old replicas still running.
- \(R_o\): CPU request of one old replica.
- \(M_o\): memory request of one old replica.
- \(N_n\): number of new replicas created.
- \(R_n\): CPU request of one new replica.
- \(M_n\): memory request of one new replica.

Requested resource demand during the overlap phase:

\[
CPU_{overlap}=N_oR_o+N_nR_n
\]

\[
Memory_{overlap}=N_oM_o+N_nM_n
\]

For example, six old replicas request 400m CPU and 700 MiB memory; two new replicas request 600m CPU and 900 MiB memory:

| Group | Replicas | CPU per replica | Memory per replica |
|---|---:|---:|---:|
| Old version | 6 | 400m | 700 MiB |
| New version | 2 | 600m | 900 MiB |
| Total during overlap | 8 | 3.6 CPU | 6.0 GiB |

Total CPU is \(6\times0.4+2\times0.6=3.6\) CPU. Total memory is \(6\times700+2\times900=6000\) MiB, approximately 5.86 GiB (can be rounded to about 6 GiB).

Actual demand can be even higher if both versions initialize caches, load models, open connection pools, or run migration tasks simultaneously. Some workloads spike in memory usage during startup before stabilizing. Measure peak usage during startup and under traffic rather than relying solely on idle averages.

## 4. Requests, limits, and usable resources

In Kubernetes, CPU and memory requests help the scheduler decide which node a Pod can be placed on. CPU limits and memory limits enforce runtime usage caps via container mechanisms.

- **Request:** the resource amount declared for the scheduler to evaluate Pod placement and for certain orchestration mechanisms to allocate resources.
- **Limit:** the maximum threshold enforced on a container. CPU may be throttled when exceeding the limit; exceeding the memory limit can cause the container to be `OOMKilled`.
- **Usage:** the actual amount of resources a workload is consuming at a given moment.
- **Allocatable:** the resources a node can allocate to Pods after subtracting reservations for the OS, kubelet, and system components.

Do not simply sum instantaneous usage and conclude the cluster has enough capacity. The scheduler typically evaluates requests, whereas runtime pressure comes from high actual usage. A node with low CPU usage whose requests have already filled `allocatable` may still refuse new Pods. Conversely, overly low requests let the scheduler pack too many Pods onto a node, causing contention when load rises.

When calculating rollout capacity, check both sides:

1. Can the total requests of new Pods be scheduled onto the cluster?
2. Does actual usage during startup and serving stay within CPU, memory, network, and storage capacities?

Sidecar proxies, observability agents, init containers, and ephemeral storage also consume resources. Calculate using the complete Pod specification rather than looking only at the main application container.

## 5. Cluster capacity differs from nominal total resources

A cluster might have a total of 64 CPUs and 128 GiB of memory across nodes yet still fail to schedule a Pod needing 8 CPUs and 16 GiB if no single node has that amount of contiguous resources available. Nominal total resources do not fully reflect scheduling capability.

Contributing factors include:

- **Per-node allocatable:** resources reserved for the operating system and platform components have already been subtracted.
- **Fragmentation:** remaining resources are scattered across many nodes, leaving insufficient contiguous room for a large Pod.
- **Taints and tolerations:** Pods are not permitted to run on certain nodes.
- **Node selectors and affinity:** Pods can only be placed on matching node groups.
- **Topology spread and anti-affinity:** Pods must be distributed across nodes or zones, shrinking the set of eligible nodes.
- **Persistent volumes:** Pods may wait for volumes or be bound to a specific zone.
- **Quotas and limit ranges:** namespaces or projects can exhaust quotas even when the cluster has free resources.
- **Priority and preemption:** lower-priority Pods may be evicted to make room for higher-priority Pods if policy permits.

Therefore, capacity checks must verify both total resources and placement constraints. A rollout can stall due to insufficient memory on eligible nodes even while an aggregate dashboard shows plenty of memory elsewhere.

## 6. Rolling updates: maxSurge and maxUnavailable

In a Kubernetes Deployment, two parameters are commonly used to control rolling updates:

- **maxSurge:** the maximum number of additional Pods that can be created above the desired replica count during an update.
- **maxUnavailable:** the maximum number of Pods allowed to be unavailable during an update relative to the desired replica count.

These two parameters balance speed, capacity, and availability. Increasing `maxSurge` generally requires more temporary resources but keeps more old replicas serving while new ones start. Increasing `maxUnavailable` can reduce the need to run two versions concurrently, but lowers available replica count during the rollout.

Example with 6 replicas:

| Configuration | Operational meaning |
|---|---|
| `maxSurge` = 2, `maxUnavailable` = 0 | Up to 2 extra new Pods can be created; does not proactively reduce available Pods below 6 under normal rollout conditions |
| `maxSurge` = 1, `maxUnavailable` = 1 | Allows 1 extra Pod and up to 1 unavailable Pod; balances extra resources against serving capacity |
| `maxSurge` = 0, `maxUnavailable` = 2 | Creates no Pods above desired replicas; can stop up to 2 Pods during update, saving resources but lowering capacity |

Percentage values are rounded per Kubernetes rules: `maxSurge` rounds up, `maxUnavailable` rounds down. Check actual Pod counts and controller behavior when configuring percentages.

These two parameters cannot replace capacity checks. If `maxSurge` asks for extra Pods when no suitable node exists, new Pods will remain `Pending` and the rollout may stall. If `maxUnavailable` is too large, the application may lose capacity if remaining Pods fail or traffic increases.

## 7. PodDisruptionBudget and disruption limits

A PodDisruptionBudget (PDB) defines the minimum number of Pods that must remain available or the maximum number of Pods that can be disrupted by voluntary disruptions via the Eviction API, such as certain node drain operations.

PDBs are useful during node maintenance or intentional operations that disrupt Pods. However, distinguish a PDB from a Deployment's rolling update strategy. The Deployment controller uses `maxSurge` and `maxUnavailable` to drive rollouts; a PDB does not replace these parameters and does not directly govern every Pod replacement performed by workload controllers.

Example PDB requiring at least 4 available Pods:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api
spec:
  minAvailable: 4
  selector:
    matchLabels:
      app: order-api
~~~

This is an illustrative configuration. The selector must accurately match the workload's Pods. If current replicas are only 4, a PDB with `minAvailable` set to 4 can block voluntary evictions until replacement Pods are ready. This protects capacity, but can also stall node maintenance if the cluster lacks room to create new Pods.

A PDB does not create additional resources. It only limits certain types of disruptions; the cluster still needs capacity to spin up replacement replicas when required.

## 8. Headroom for traffic spikes and node failures

Unallocated resources are called headroom or capacity headroom. This reserve covers scenarios such as:

- Creating new replicas during a rolling update.
- Adding replicas when HPA detects rising load.
- A node or zone failing.
- Workloads increasing usage during peak hours.
- Scheduled jobs or batches coinciding with a release window.
- Sidecars, agents, or platform components needing extra resources.

Do not consume 100% of allocatable capacity for steady-state workloads. If a cluster always runs near its limit, a single node failure or small rollout can leave Pods unschedulable.

A simple planning formula:

\[
Capacity_{required}=Capacity_{steady}+Capacity_{surge}+Capacity_{failure}+Margin
\]

Where:

- \(Capacity_{steady}\): resources for normally running workloads.
- \(Capacity_{surge}\): additional resources during rollouts or autoscaling.
- \(Capacity_{failure}\): capacity needed to tolerate the targeted number of node or zone failures.
- \(Margin\): reserve for measurement error, load variance, and overhead.

Components must be calculated in consistent units and per resource type. Spare CPU cannot offset missing memory; Pod count, IP, or volume quotas can also become independent limits.

## 9. HPA and rollouts may compete for resources simultaneously

The Horizontal Pod Autoscaler (HPA) adjusts replica counts based on metrics like CPU utilization or custom metrics. While a rollout is creating new Pods, HPA may increase desired replicas due to rising load. In that case, the number of Pods needing scheduling can exceed the initial surge estimate.

For example, a service has 6 replicas. A rollout adds 2 new Pods; simultaneously, HPA raises desired replicas to 10 due to increased traffic. The orchestrator may have to manage more Pods than the 8 from a static rollout scenario. Consider the interaction among desired replicas, `maxSurge`, autoscaling, and cluster capacity.

Points to check:

- HPA computes CPU utilization against requests; misconfigured requests can lead to inappropriate scaling decisions.
- Startup CPU spikes can trigger HPA to add replicas if metrics are evaluated immediately as new Pods boot.
- HPA can continue scaling while a rollout is in progress.
- Cluster Autoscaler may need time to add nodes; node provisioning time must fit within the rollout window.
- Cloud quotas, IP subnets, or node pool limits can prevent the autoscaler from expanding.

Test scenarios where load increases concurrently with a rollout. If capacity is only sufficient when HPA stays idle, the system can still run out of resources during an actual release.

## 10. Blue-Green requires provisioning nearly two environments

Blue-Green maintains two environments or two workload groups: one serving traffic, and the other running the new version for verification before switching traffic. During overlap, resource demand can nearly double if both groups have comparable scale and configuration.

Example:

| Group | Replicas | CPU request per replica | Memory request per replica |
|---|---:|---:|---:|
| Blue | 8 | 500m | 1 GiB |
| Green | 8 | 500m | 1 GiB |
| Total | 16 | 8 CPU | 16 GiB |

This covers requests for the two application groups only, excluding platform infrastructure, databases, caches, gateways, and reserves. If Green needs to run smoke tests or synthetic load before cutover, include the usage generated during that phase.

The benefit of Blue-Green is fast traffic switching and keeping the old group as a rollback path. In return, the team must budget for both environments and manage shared data so both versions can coexist safely. If the database or queue only has capacity for one group, doubling application instances can shift the bottleneck to dependencies.

## 11. Canary also creates overlapping load

Canary routes only a percentage of traffic to the new version, yet the new version still must be created and maintained alongside the stable version. Canary replica count is not necessarily proportional to the traffic percentage.

For example, 5% of traffic might still require at least one or two replicas to ensure availability and distribution across multiple nodes. A single replica may be insufficient if requests arrive in bursts or the instance fails.

When planning capacity for canary, account for:

- Minimum replicas needed for canary fault tolerance.
- Elevated CPU and memory during startup.
- Actual routed traffic and synthetic test load.
- Shared resources such as database connections, caches, and message brokers.
- Capacity to expand the canary if metrics meet expectations.
- Ability to retain the old version throughout the entire observation period.

Do not reduce capacity of the old version as soon as the canary begins receiving traffic. If a rollback is needed, the team needs enough resources to shift load back to the stable version without waiting for a scale-up.

## 12. Calculating capacity for shared dependencies

Two application versions may run in parallel while accessing the same database, cache, broker, or external API. These dependencies also need headroom during the rollout phase.

For example, each replica opens up to 20 database connections. Six old replicas and two new replicas may require up to 160 connections, not counting jobs, admin tools, and other services. If the database only permits 120 connections, the rollout can exhaust the connection pool even if cluster CPU and memory are ample.

Shared resources to calculate separately:

- **Database connections:** total maximum pools across all replicas, migrations, and workers.
- **Cache:** memory for new caches, key namespaces, or simultaneous cache warm-ups.
- **Message broker:** consumers, channels, partition assignments, and message backlog.
- **Network:** bandwidth, concurrent connections, NAT gateways, or file descriptor limits.
- **Storage:** volumes, snapshots, image pull caches, logs, and temporary data.
- **External API quotas:** request counts and rate limits when both versions make calls simultaneously.

If the new version increases pool sizes or introduces heavier queries, check dependency capacity before expanding traffic. Application capacity cannot be separated from the capacity of the full processing path.

## 13. Spreading replicas and fault tolerance

Having enough total CPU and memory is still insufficient if all new replicas are placed on the same node or zone. One node failure can wipe out the entire canary group or most of the service's capacity.

Topology spread constraints and pod anti-affinity help distribute replicas across nodes, zones, or failure domains. However, the stricter the spread constraints, the narrower the valid node set; Pods can get stuck in `Pending` if there are not enough nodes in each zone.

When designing:

- Define the minimum number of replicas that must remain after losing a node or zone.
- Ensure node pools in each zone have enough allocatable capacity.
- Account for both new and old Pods when applying anti-affinity.
- Check topology spread when one zone is already nearly full.
- Avoid overly strict constraints that prevent the rollout from placing Pods even when the cluster has resources elsewhere.

A capacity plan should explicitly state supported failure scenarios. For example, the system must continue serving when losing any single node in any zone; or it must keep at least two replicas in two different zones. Do not claim multi-zone fault tolerance if the cluster lacks resources to sustain replicas in the remaining zones.

## 14. When resources are tight: controlled trade-offs

If the cluster lacks headroom, the team can adjust the strategy while understanding the trade-offs:

| Option | Benefit | Risk or condition |
|---|---|---|
| Add nodes or resize node pool | Adds capacity before rollout | Incurs cost and may require node provisioning time |
| Lower `maxSurge` | Reduces overlapping resources | Slower rollout |
| Raise `maxUnavailable` | Reduces replicas running concurrently | Lower serving capacity during rollout |
| Deploy in smaller batches | Bounds resource footprint and risk | Requires multiple steps and observation windows |
| Reduce declared requests | Can help scheduler place Pods | Only do when measurements prove requests are over-provisioned; avoid risky overcommit |
| Defer batch or non-essential workloads | Frees resources during deployment window | Requires schedule coordination and ensuring jobs are not missed |
| Use a dedicated node pool | Isolates workloads and capacity | Can leave idle resources and raise costs |

Do not lower requests or limits merely to push a rollout past `Pending` without measuring usage. Requests set too low can pack multiple workloads onto the same node; memory limits set too low can cause `OOMKilled` once traffic arrives.

If using a larger `maxUnavailable`, verify remaining replicas can still serve peak load and tolerate unexpected failures. Shorter rollout duration does not compensate for starving the service of capacity.

## 15. Example: sizing a rolling update for order API

An order API service has 8 steady-state replicas. Each old replica requests 500m CPU and 1 GiB memory. The new version requests 700m CPU and 1.2 GiB memory. The Deployment allows `maxSurge` of 2 and `maxUnavailable` of 1.

In the scenario where 8 old replicas and 2 new replicas coexist:

- CPU requests: \(8\times0.5 + 2\times0.7 = 5.4\) CPU.
- Memory requests: \(8\times1 + 2\times1.2 = 10.4\) GiB.

The team must confirm the cluster has at least the corresponding allocatable space on eligible nodes, after accounting for other workloads and overhead. To survive losing one node, verify that after subtracting that node's capacity, the remaining nodes can still schedule and serve the required replicas.

Each replica opens up to 15 database connections. During overlap, the application may need \(10\times15=150\) connections. If the database has a limit of 180 connections and other services already use 50, this configuration is unsafe. The team must shrink pools, raise the database limit if appropriate, or adjust the rollout approach before releasing.

When the rollout starts, the team monitors `Pending` Pods, CPU throttling, memory working set, `OOMKilled`, database connection usage, and request latency. If the two new Pods cannot be scheduled, the pipeline keeps the old Pods intact and pauses rollout progression per policy. Only after adding capacity or reviewing an adjusted plan does the rollout resume.

This example demonstrates that application and dependency resources must be calculated together. A cluster with enough CPU does not guarantee the database has enough connections; a database with spare connections does not guarantee nodes have enough memory to run new replicas.

## 16. Monitoring capacity throughout the rollout

Capacity planning does not end at the planning phase. While the rollout proceeds, the team must observe whether projections match reality.

Signals to watch:

- Desired, current, ready, and available replicas per version.
- Pending Pods and scheduler unschedulable reasons.
- CPU requests, usage, and throttling.
- Memory requests, working set, limits, and OOM events.
- Remaining node allocatable resources per node and zone.
- Autoscaler node scale-up requests and node readiness time.
- Namespace quotas, Pod counts, IPs, volumes, and API limits.
- Database connections, cache memory, broker consumers, and external API quotas.
- Request rate, latency, and error rate as old replicas scale down.

If capacity drops below reserve thresholds, the pipeline can pause the rollout to keep replica counts stable. Automatic resumption should only occur once capacity and readiness conditions are re-verified.

Tag metrics with version or release ID so you know which replica group generates load. Looking only at cluster-wide total CPU can hide the fact that the new version consumes more resources than the old one.

## 17. Rollout capacity readiness checklist

Before deploying, the team can review:

- [ ] Old replicas, new replicas, and maximum surge have been calculated.
- [ ] CPU, memory, storage, and auxiliary resources for both versions have been summed during overlap.
- [ ] Requests and limits reflect real usage, including startup spikes.
- [ ] Node allocatable capacity, fragmentation, and placement constraints have been checked.
- [ ] Namespace quotas, IPs, volumes, registry pulls, and cloud limits are sufficient.
- [ ] `maxSurge` and `maxUnavailable` match headroom and availability requirements.
- [ ] PDB is configured for voluntary disruptions and is not mistaken for a rollout strategy replacement.
- [ ] HPA, Cluster Autoscaler, and concurrent load spikes have been accounted for.
- [ ] Blue-Green or Canary has sufficient resources to retain the stable version through the rollback window.
- [ ] Database connections, caches, brokers, network, and external service quotas cover both versions.
- [ ] Replicas are spread across nodes or zones per fault-tolerance targets.
- [ ] Rollout pause thresholds exist for Pending Pods, low headroom, or near-exhausted dependencies.
- [ ] Metrics tagged by version and release ID are ready for monitoring during replacement.

Safe deployments require enough capacity for both steady state and the transition phase. When old and new versions run concurrently, application, dependency, and infrastructure resource consumption can all rise. Planning ahead for surge, keeping headroom for failures and load spikes, choosing appropriate `maxSurge`/`maxUnavailable` settings, and tracking capacity per version help rollouts progress while preserving serving capability.
