# Relationship Between Replica Count, Availability, and Disruption Budget

Replica count, availability, and disruption budgets determine whether an application can continue serving when an instance fails or when operations teams need to deploy, maintain, or replace infrastructure. These three factors are closely linked but cannot substitute for one another. Having many replicas does not automatically guarantee service availability; a replica marked Ready may still lack the capacity to handle load; and a well-chosen disruption budget only works when the system has enough reserve resources.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this topic helps determine how many instances to run, how many instances can be temporarily lost during a change, and how to bound disruptions during rollouts. Design must simultaneously consider processing capacity, failure domain distribution, readiness, update strategies, quorum for stateful systems, and resource provisioning speed.

## 1. Distinguishing desired, running, and available replicas

A replica is an execution instance of a workload, such as a Pod, container, VM, or process. In orchestration systems, distinguish these states:

- **Desired replicas:** the number of replicas requested by the desired configuration.
- **Current/running replicas:** the number of replicas created and currently running.
- **Ready replicas:** the number of replicas passing readiness checks and eligible to receive new work.
- **Available replicas:** the number of replicas considered available by the orchestrator under the workload's availability criteria; some platforms also require being continuously Ready for a minimum duration.
- **Serving capacity:** the actual capacity that available replicas can deliver under current load.

For example, a Deployment specifies 5 desired replicas. The orchestrator has created all 5 Pods, but one Pod is still starting up and one Pod has not yet passed readiness. Here, running Pods may be 5, while only 3 Pods are ready to receive traffic.

Do not use the Running state as a proxy for availability. A process may be running yet still lack a database connection, have not loaded configuration, or be draining. Readiness is the key signal for routing, while available replicas indicate current redundancy as assessed by the orchestrator.

## 2. How does replica count affect fault tolerance?

For a stateless service, multiple replicas can handle requests concurrently. When one replica fails or is taken out of traffic for maintenance, the remaining replicas keep serving. However, the required replica count depends on load and per-replica capacity.

A simple model:

- \(N\): desired number of replicas.
- \(f\): number of replicas temporarily unavailable.
- \(C\): safe processing capacity of one replica.
- \(L\): total load to serve.

Remaining capacity can be estimated as:

\[
C_{\text{remaining}} = (N-f)\times C
\]

To maintain operational headroom, actual load should sit comfortably below remaining capacity. If the system can barely handle load when all replicas are healthy, losing a single replica can overload the remaining ones, spike latency, and trigger cascading failures.

Example: a service has 5 replicas, each with a safe capacity of roughly 80 requests/second. When one replica temporarily goes down, remaining capacity is estimated at 320 requests/second. If peak load is 250 requests/second, the system still has headroom. If peak load is 310 requests/second, the system is close to its limit and you must further examine load variance, CPU, memory, database connections, and latency.

Actual capacity does not always scale linearly with replica count. Replicas may contend for the same database, cache, network, or external quota. Adding replicas may fail to raise throughput proportionally if the bottleneck sits in a shared service.

## 3. Availability is not just replica count

Availability describes a system's ability to deliver required functionality over a period of time. In application operations, Ready replica count is a helpful signal, but not the sole measure.

A service with 4 Ready replicas can still fail requirements if:

- All replicas simultaneously lose connectivity to the database.
- The load balancer fails to route traffic to endpoints.
- Remaining replicas lack enough capacity to handle the load.
- A required dependency fails.
- The new version returns business logic errors even though the health endpoint passes.
- All replicas reside in the same failure domain and that domain suffers an outage.

Define availability using Service Level Objectives (SLOs), such as success rate, latency within thresholds, and completion of critical transactions. Replica availability is an operational metric that helps explain and protect SLOs.

Distinguish **instance availability** from **service availability**. One instance can be unavailable while the service continues operating normally thanks to other instances. Conversely, every instance may report Ready while the service is down due to routing issues or a shared dependency outage.

## 4. Defining the allowed disruption budget

A disruption is a temporary reduction in serving workloads or a partial interruption of capacity. A disruption budget defines the acceptable level of disruption within a given scope and timeframe.

It can be expressed in two common ways:

- **minAvailable:** minimum number of replicas that must remain available.
- **maxUnavailable:** maximum number of replicas permitted to be unavailable.

If there are \(N\) replicas and at least \(M\) available replicas are required, a simple calculation for maximum unavailable replicas is:

\[
U_{\max}=N-M
\]

For example, a service has 6 replicas and needs at least 5 available replicas. The allowed unavailable count is 1. If two replicas are lost simultaneously, the system has exceeded the configured disruption budget.

Choose a disruption budget based on:

- Peak load and remaining capacity when losing one or more replicas.
- SLOs and acceptable user-facing error rates.
- Startup and replacement time for a replica.
- Degree of independence among replicas.
- Replica distribution across nodes and zones.
- Recoverability when a replica cannot be replaced immediately.
- Quorum or consistency requirements of stateful systems.

Do not pick a budget solely for faster maintenance. Allowing too many unavailable replicas can strip the service of capacity; allowing too few can block node drains or cluster upgrades. The right level balances availability against the ability to complete maintenance.

## 5. Disruption budgets and rolling updates are separate mechanisms

In Kubernetes, a Deployment uses the `RollingUpdate` strategy with two key parameters:

- **maxUnavailable:** maximum number of Pods that can be unavailable during a rollout.
- **maxSurge:** maximum number of Pods that can be created above desired replicas during a rollout.

These two parameters govern how a Deployment replaces old Pods with new Pods. They are not synonymous with a PodDisruptionBudget (PDB).

A PDB restricts certain voluntary disruption actions performed via the Eviction API, such as node drain operations. A PDB helps protect availability during maintenance activities that rely on the eviction mechanism.

Key takeaway: a PDB does not govern `RollingUpdate` for a Deployment or StatefulSet. Workload controllers follow their own rollout strategies. Therefore, configure both the rollout strategy and the PDB if you want to manage application updates and node maintenance together.

Example:

- A Deployment has 6 replicas.
- `RollingUpdate` sets `maxUnavailable` to 1 and `maxSurge` to 1.
- During a rollout, the controller can create up to one extra Pod above desired count and allow up to one Pod unavailable per strategy rules.
- A PDB can set `minAvailable` to 5 to restrict voluntary evictions when nodes are drained.

Actual behavior also depends on readiness, startup time, `minReadySeconds`, quotas, and scheduler capacity. Inspect rollout and PDB status after applying changes rather than relying solely on manifest numbers.

## 6. PDBs protect against voluntary disruptions

A PodDisruptionBudget is a Kubernetes resource used to specify the minimum number of Pods that must remain available or the maximum number of Pods that can be disrupted by voluntary actions managed through the Eviction API.

Example:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-pdb
spec:
  minAvailable: 5
  selector:
    matchLabels:
      app: api
~~~

If the PDB accurately selects the Pods of a 6-replica application with `minAvailable` set to 5, a voluntary eviction is normally allowed only when enough available Pods remain per the budget. When another Pod is already failing or not Ready, drain operations may be blocked until availability recovers.

A PDB cannot prevent every failure:

- Nodes or physical hosts can fail unexpectedly.
- Zones can lose network connectivity or power.
- Processes can crash.
- Pods can be `OOMKilled`.
- Network partitions can render replicas unable to serve.
- Forceful deletions or mechanisms bypassing the Eviction API may not honor the budget.

Involuntary failures still reduce availability and count against budget status, but a PDB cannot stop them from happening. Thus, a PDB is a safeguard for certain voluntary operations, not an uptime guarantee.

Ensure the PDB selector targets only the intended workload. An overly broad selector can block maintenance across multiple services; an overly narrow selector can leave critical Pods unprotected.

## 7. Distributing replicas across nodes and zones

Six replicas do not provide six independent units of redundancy if all run on a single node or in a single zone. When that node or zone fails, multiple replicas can be lost at once.

Distribute workloads across failure domains:

- **Node:** avoid placing all replicas on the same machine.
- **Availability zone:** spread replicas across multiple zones when architecture and data allow.
- **Rack or fault domain:** for on-premises infrastructure, consider power, switches, and racks.
- **Region:** use multi-region only when recovery and consistency requirements support that model.

Kubernetes provides topology spread constraints and pod anti-affinity to guide scheduler placement. Configuration must choose topology keys, selectors, and `whenUnsatisfiable` behavior suited to the available nodes/zones. If a cluster spans only one zone, declaring zone spread does not create true zone redundancy.

Even distribution must also pair with capacity. If one zone goes down, remaining zones must have enough resources to run the required replicas. Do not pack all replicas right up to each zone's maximum capacity and assume workloads can shift into other zones during an outage.

## 8. Quorum in stateful systems

For distributed databases, consensus clusters, or replicated storage systems, replica count must also account for quorum. Quorum is the minimum number of members that must participate for an operation or decision to be accepted under the protocol.

In a simple majority quorum model with \(N\) members, the required votes are typically:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Example:

| Members | Majority quorum | Members that can be lost while retaining majority |
|---:|---:|---:|
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

This is a simple majority model; individual systems have their own rules for voting, learners, witnesses, read quorums, and write quorums. Running replica count also does not necessarily equal the number of voting members.

When maintaining a quorum-based cluster, never stop so many members that the rest cannot reach quorum. If a 3-member cluster needs 2 votes, stopping 2 members simultaneously can halt commits. After one member leaves the cluster, verify the replacement member has synced and joined quorum before stopping the next member.

For leader-based systems, also consider leader election, failover time, replication lag, and split-brain risks. Do not apply the majority formula mechanically to every database or distributed system.

## 9. Capacity headroom during rollouts and maintenance

To replace a replica while preserving availability, the system generally needs free resources to launch the replacement before stopping the old one. This is capacity headroom.

For example, a Deployment has 6 replicas and `maxSurge` is 1. The scheduler needs enough CPU, memory, quotas, and network capacity to create a seventh Pod during transition. If the cluster is out of resources, the new Pod can stay `Pending`; the rollout stalls even with a valid image and configuration.

Account for:

- CPU and memory requests/limits.
- Max Pods per node and namespace quotas.
- IP addresses, volumes, and storage quotas.
- Connection limits to databases and dependent services.
- Load balancer target or endpoint quotas.
- Node autoscaler scaling speed.
- Image pull and startup times.
- Resources needed while running two versions side by side.

An autoscaler can add nodes, but provisioning VMs, initializing nodes, and registering with the cluster take time. If the rollout deadline is shorter than scale-up time, the controller may report progress deadline exceeded. Keep headroom or schedule rollouts around real resource provisioning capabilities.

## 10. Example calculating replica count and disruption budget

Suppose an API has these requirements:

- Peak load requires 300 requests/second.
- One replica has a safe capacity of 75 requests/second.
- The system must continue serving when losing one replica.
- The team wants to roll out with at most one unavailable replica.

Four replicas provide only 300 requests/second of nominal capacity when all are healthy. Losing one replica drops remaining capacity to roughly 225 requests/second, below peak load. Thus, four replicas do not meet the requirement to tolerate one lost replica under the stated load.

Five replicas provide 375 requests/second nominal capacity. Losing one leaves 300 requests/second. This barely meets assumptions, leaving little margin for load variance or shared bottlenecks. The team can choose 6 replicas for extra headroom and set a minimum available count of 5 during maintenance.

Still verify:

1. Are the six replicas spread across independent nodes and zones?
2. Can the database and dependencies handle increased load on the five remaining replicas?
3. Do `maxUnavailable` and `maxSurge` allow rollouts to progress within current quotas?
4. Does the PDB allow node drains per the maintenance schedule?
5. Does readiness keep uninitialized instances out of traffic?
6. After replacing a replica, does the new replica sync data or join quorum if required?

Capacity calculations are a starting point. Load testing and single-node/zone loss drills demonstrate whether the system can truly sustain the required service level.

## 11. Coordinating rollouts, node drains, and maintenance

Application rollouts and infrastructure maintenance can occur concurrently. If both reduce available replicas at the same time, total disruption can breach the budget even though each operation looks safe on its own.

A maintenance schedule should:

- Avoid running major rollouts simultaneously with node drains or cluster upgrades.
- Limit the number of nodes drained concurrently.
- Wait for replacement Pods to become Ready and available before continuing.
- Check PDBs before starting maintenance.
- Verify capacity on remaining nodes/zones.
- Pause operations if availability drops below thresholds or latency/error rate climbs.
- Have a plan to uncordon/restore nodes or defer maintenance if budgets disallow eviction.

If a PDB blocks a drain, do not arbitrarily lower `minAvailable` just to force maintenance through. First check which Pods are not Ready, whether the selector is right, whether the workload has enough replicas, and whether the cluster has enough capacity. Budget changes should be based on impact assessment and an acceptable disruption window.

## 12. Autoscaling does not replace replica floors and disruption budgets

The Horizontal Pod Autoscaler (HPA) can scale replicas up or down based on CPU, memory, or custom metrics. However, autoscaling reacts on metrics and observation intervals; it does not guarantee replacing a lost instance fast enough.

Configure:

- `minReplicas` high enough to maintain baseline and desired fault tolerance.
- `maxReplicas` aligned with cluster quotas and capacity.
- Scaling behavior to avoid scale-up/down thrashing.
- Accurate resource requests so HPA calculates properly.
- Headroom and a node autoscaler fast enough to provision resources.
- Disruption budgets grounded in real replica counts and service needs.

If HPA scales down replicas during a node drain, both actions can reduce capacity at the same time. Control scale-down behavior and avoid maintenance windows coinciding with traffic drops or rollouts. A PDB can limit certain voluntary evictions, but it does not replace designing `minReplicas` and rollout strategies.

## 13. Common misconfigurations

**Setting `maxUnavailable` too high:** rollouts can remove too many replicas at once, causing insufficient capacity or quorum loss.

**Setting `maxUnavailable` to 0 without `maxSurge`:** rollouts can stall if there is no way to create new replicas before stopping old ones, depending on strategy and resources.

**Setting PDB `minAvailable` equal to desired replicas:** no Pod can be voluntarily evicted under normal conditions. Node drains can be blocked until the budget or replica count changes.

**Setting PDB `maxUnavailable` too high:** node drains can evict more Pods than the service can tolerate.

**Concentrating replicas in one zone:** replica count looks sufficient, but one zone outage can wipe out all capacity.

**No capacity for `maxSurge`:** new Pods stay `Pending`, rollouts stall, and node drains cannot finish.

**Readiness too lenient:** Pods not yet capable of serving are counted available and can receive traffic.

**Readiness too strict:** replicas are pulled from traffic when an optional dependency fails, shrinking system-wide capacity.

**Ignoring quorum:** multiple members are stopped simultaneously, causing databases or consensus clusters to lose commit capability.

## 14. Monitoring availability and disruptions in operations

Track workload state, capacity, and user experience together:

- Desired, current, ready, and available replicas.
- Unavailable Pod count and time spent in `NotReady`.
- Restarts, `OOMKilled`, and scheduling errors.
- PDB `disruptionsAllowed` and rejected evictions.
- Deployment progress, rollout duration, and surge replica counts.
- CPU, memory, network, and storage utilization.
- Request rate, error rate, p95/p99 latency, and saturation.
- Queue lag or backlog for asynchronous workloads.
- Replication lag, quorum membership, and leader changes for stateful systems.
- Replica distribution across nodes, zones, and failure domains.

Alerts should focus on service-impacting conditions: available replicas below threshold, PDB showing zero disruptions allowed for extended periods, stalled rollouts, numerous `Pending` Pods, or latency/error rates breaching SLOs. A single isolated Pod restart may not be a major incident if the system self-heals and service availability remains unaffected.

## 15. Checklist before a rollout or maintenance

Before making changes:

- [ ] Desired replicas are sufficient for normal load and load under replica loss.
- [ ] Running, Ready, available, and serving capacity are distinguished.
- [ ] Replicas are distributed across nodes/zones matching fault-tolerance needs.
- [ ] `maxUnavailable` and `maxSurge` suit the rollout strategy.
- [ ] PDB protects the right workload and the right level of voluntary disruption.
- [ ] Verified that PDB is not mistaken for the rolling update control mechanism.
- [ ] Stateful systems account for quorum and voting member counts.
- [ ] Cluster has spare capacity for surge, scheduling, and node replacement.
- [ ] HPA min/max and scale-down behavior align with the maintenance window.
- [ ] Readiness and startup probes accurately reflect serving readiness.
- [ ] Schedule avoids running rollouts simultaneously with node drains or major infrastructure changes.

During execution:

- [ ] Monitor available replicas and remaining capacity.
- [ ] Proceed with drains only after replacement workloads are Ready/available.
- [ ] Pause if error rate, latency, or queue lag breaches thresholds.
- [ ] Do not lower disruption budgets merely to bypass a blocked operation without understanding why.
- [ ] For quorum clusters, verify the replacement member is synced before stopping the next member.

After changes:

- [ ] Desired and available replicas return to expected state.
- [ ] Traffic is served by the intended revision.
- [ ] PDBs and rollouts report no abnormal conditions.
- [ ] Quorum, replication lag, and leader state are stable.
- [ ] Remaining capacity suffices for peak load and one expected failure.
- [ ] SLOs and critical business flows have been verified.

## Conclusion

Replica count establishes execution redundancy, availability indicates actual readiness to serve, and disruption budgets bound acceptable interruption during controlled operations. Sound design calculates capacity under replica loss, distributes across failure domains, configures rollouts and PDBs in their proper roles, preserves quorum for stateful systems, and reserves resources for surge. When combined with readiness, autoscaling, and telemetry, teams can deploy and maintain systems while keeping service levels aligned with SLOs.
