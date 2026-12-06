# Distinguishing Planned Disruptions from Unplanned Outages

A service can become unavailable when operations teams proactively maintain nodes, upgrade clusters, or deploy new versions. A service can also be disrupted by power outages, hardware faults, node disconnections, process crashes, or critical dependency failures. These two categories require different preparation and response approaches.

**Planned disruptions** are proactive changes where operations teams can schedule timing, verify preconditions beforehand, and bound the number of affected workloads. **Unplanned outages** occur when a component loses functionality without a fully prepared transition sequence. Kubernetes offers mechanisms to reduce the impact of both, yet cannot guarantee constant availability simply by declaring multiple replicas.

Designing for availability requires combining replica counts, failure-domain distribution, readiness, PodDisruptionBudgets, rollout strategies, application fault tolerance, and data recovery capability.

## 1. Availability and Disruption Categories

Availability describes the proportion of time or requests a service satisfies according to defined criteria. A `Running` Pod alone is not enough to conclude a service is available; users must be able to reach endpoints and complete critical functions.

A simple time-based calculation:

\[
Availability = \frac{T_{total} - T_{downtime}}{T_{total}} \times 100\%
\]

In real operations, SLIs may rely on successful request ratios, latency, or a business journey rather than merely measuring how long Pods exist.

| Disruption category | Examples | Advance preparation possible? | Primary control mechanisms |
| --- | --- | --- | --- |
| Planned (voluntary) | Node drain for maintenance, node upgrades, intentional evictions | Can choose timing, verify capacity, and cap disrupted Pods | PodDisruptionBudget, cordon/drain, replicas, topology spread, maintenance procedures |
| Unplanned (involuntary) | Power loss, hardware faults, kernel panic, node/network failure, process crash | Cannot choose timing or guarantee advance warning | Redundancy, failure-domain spread, replication, health checks, failover, backups |

Certain intentional actions such as changing a Deployment template trigger a controller-managed rollout. This is a coordinated disruption governed by the workload's strategy; a PDB is not the mechanism controlling Deployment or StatefulSet rollouts. Those controllers use their own rollout settings.

## 2. Planned Disruptions (Voluntary Disruption)

Planned disruptions typically stem from operational actions or system changes. Because they are predictable, operations teams can inspect service health, verify replacement replicas, and halt operations if safe conditions no longer hold.

Common scenarios:

- Maintaining or replacing worker nodes.
- Upgrading the operating system, kernel, or container runtime on a node.
- Upgrading Kubernetes or networking/storage components.
- Migrating workloads off a node slated for maintenance.
- Evicting Pods to rebalance workloads under a policy.
- Administrative operations invoking the Kubernetes Eviction API.

The goal is not to forbid all disruptions. The goal is to bound how many replicas are affected simultaneously and maintain sufficient serving capacity while work proceeds.

### 2.1. Cordon: Preventing New Pods from Scheduling onto a Node

`kubectl cordon` marks a node as unschedulable. The scheduler stops choosing that node for new Pods, while existing running Pods keep operating.

```bash
kubectl cordon worker-01
kubectl get nodes
```

Cordoning prepares for maintenance. It does not automatically move or terminate existing Pods, nor does it guarantee remaining nodes have enough resources to absorb workloads.

### 2.2. Drain: Evicting Workloads from a Node

`kubectl drain` moves eligible Pods off a node so maintenance can proceed. Drain normally cordons the node and uses the Eviction API to evict Pods, allowing PodDisruptionBudgets to govern allowable voluntary disruptions.

```bash
kubectl drain worker-01 --ignore-daemonsets
```

This command is only an example; before running it, check Pods on the node, DaemonSets, unmanaged Pods, local storage, PDBs, and capacity on remaining nodes. `--ignore-daemonsets` skips DaemonSet-managed Pods because drain does not delete those Pods in the normal manner.

When a Pod managed by a Deployment or StatefulSet is evicted, its controller can create a replacement Pod. The scheduler places the new Pod on an eligible node, and it must pass readiness before serving traffic. With StatefulSets, volume attach, ordinals, replication, and quorum can lengthen replacement time.

### 2.3. What Does a PodDisruptionBudget Protect?

A PodDisruptionBudget (PDB) caps the number of Pods allowed to undergo voluntary disruption within a group. PDBs are typically checked by the Eviction API when actions like drain request Pod eviction.

PDBs can be declared using `minAvailable` or `maxUnavailable`:

- `minAvailable`: minimum number or percentage of Pods that must remain healthy.
- `maxUnavailable`: maximum number or percentage of Pods permitted to be unhealthy due to disruption.

Example of a three-replica service requiring at least two healthy Pods during maintenance:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: order-api-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: order-api
```

This PDB allows at most one Pod to undergo voluntary disruption at a time when all three Pods are healthy. If only two Pods remain healthy, the disruption budget can drop to 0 and drain must wait until a Pod recovers or the operator changes the plan.

It can also be expressed using `maxUnavailable`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: worker-pdb
  namespace: production
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: worker
```

Do not declare both `minAvailable` and `maxUnavailable` in the same PDB. The selector must match the exact Pod set to protect; a wrong or overly broad selector can leave the intended workload unprotected or accidentally combine unrelated groups.

### 2.4. A PDB Is Not a Zero-Downtime Guarantee

A PDB only bounds certain voluntary disruptions via the Eviction API. It does not stop:

- Node power loss or hardware failure.
- Kernel panics or network partitions.
- Containers crashing or getting OOM-killed.
- Node-pressure evictions triggered by kubelet to protect the node.
- Direct Pod deletions via operations bypassing the Eviction API.
- Controllers executing rolling updates according to their own rollout strategy.

Pods lost to unplanned outages still count toward current healthy status and can reduce `disruptionsAllowed`. While a PDB cannot prevent those incidents, the depleted budget can block subsequent voluntary evictions until the workload recovers.

A PDB also does not add replicas, guarantee replacement Pods can schedule, or verify application data consistency. It is a voluntary disruption limit, not a complete HA system.

## 3. Unplanned Outages (Involuntary Disruption)

An unplanned outage occurs when a component stops operating or loses connectivity without the operations team preparing an orderly maintenance sequence.

Examples:

- Physical server power loss or disk failure.
- Kernel panic abruptly halting a node.
- Network partition cutting off communication between the control plane and a node.
- Container crash caused by an application bug.
- Node running low on memory or disk, prompting kubelet to evict Pods.
- Unreachable storage backend or corrupted volume.
- Disruption of a zone or critical dependency.

PDBs cannot stop these events. To survive them, the system needs enough replicas across independent failure domains, applications tolerant of losing a member, proper data replication/backups, and safe client retries/failover.

### 3.1. Node Failure Is Not the Same as Drain

During a drain, kubelet and the control plane coordinate Pod termination while controllers create replacements. When a node loses power or network abruptly, Pods on that node may not shut down cleanly. The control plane needs time to detect that the node is no longer Ready and apply appropriate handling policies.

For stateless workloads, controllers can typically create replacement Pods once Kubernetes determines old Pods are no longer active per cluster state. For stateful workloads, volume attach/detach, access modes, storage topology, and fencing must be evaluated before letting a new process write to the same data.

Never force-delete stateful Pods on a disconnected node without verifying the old process has stopped. If the old node is still alive and writing to the volume, starting a new writer can cause split-brain or corruption.

### 3.2. Node Pressure Is an Unplanned Disruption

When memory or disk on a node drops below eviction thresholds, kubelet can proactively evict Pods to protect the node. This is a system-initiated action to relieve resource pressure, not a voluntary disruption governed by PDBs.

Evicted Pods may be recreated by controllers on other nodes. However, if the cluster lacks capacity or requests are too high, replacement Pods may stay `Pending`. Check `MemoryPressure`, `DiskPressure`, resource requests, node allocatable resources, and events before concluding self-healing is complete.

## 4. Redundancy and Failure Domains

Running multiple replicas only improves availability when replicas do not share a single point of failure. If three Pods sit on the same node and that node loses power, all three replicas disappear together.

Failure domains commonly considered:

- **Process/container:** process or container runtime failures.
- **Node:** worker host, kernel, power, or networking for one machine.
- **Rack/zone:** a group of nodes sharing power, switches, or an infrastructure zone.
- **Region:** a broader geographic or cloud infrastructure region.
- **Shared dependency:** shared databases, DNS, identity providers, message brokers, or storage.

Topology spread constraints and Pod anti-affinity distribute Pods across hostnames or zones. However, they only control Pod placement; they do not establish independence if nodes still share one storage backend or a single network gateway.

Example of Pod topology spread across zones:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: order-api
```

This constraint directs the scheduler to keep the Pod count difference across zones within `maxSkew`. Ensure nodes carry accurate zone labels, sufficient resources, and an explicit strategy for when a zone becomes unavailable. With `DoNotSchedule`, new Pods may remain Pending if the constraint cannot be met; choosing `ScheduleAnyway` prefers balanced spread while permitting skew.

## 5. Readiness and Services Reduce Impact When Pods Fail

When a readiness probe fails, a Pod is no longer marked Ready. EndpointSlices reflect endpoint health, and Services generally stop routing new connections to unready endpoints.

This shields clients from broken Pods, yet does not guarantee zero request errors:

- In-flight requests on a Pod may be interrupted when the Pod stops.
- Existing TCP connections can persist for some time.
- Gateways/load balancers may have separate health-check intervals and propagation delays.
- Clients still need appropriate timeouts, retries, and idempotency.
- If all replicas become NotReady simultaneously, the Service has no healthy backends left.

During deployments or maintenance, applications should support graceful shutdown: stop accepting new requests, finish in-flight requests within a bounded period, close connections, and exit before the termination grace period expires.

## 6. Rolling Updates Are Coordinated Disruptions

When a Deployment's Pod template changes, the Deployment creates a new ReplicaSet and replaces Pods per its rollout strategy. `maxSurge` and `maxUnavailable` govern how many extra Pods can be created or how many can be unavailable during updates.

Example:

```yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
```

With four replicas, this setting lets the controller create up to one extra Pod above desired replicas and allow up to one Pod to be unavailable per rollout rules. Actual values can be integers or percentages; check rounding behavior for your Kubernetes version and replica count.

PDBs do not control rollouts driven by Deployment or StatefulSet controllers. To govern rollout disruptions, configure the rollout strategy, readiness probes, `minReadySeconds`, progress deadlines, and health checks on the new version.

For StatefulSets, update strategies and ordinal order carry distinct semantics. Verify replication, quorum, leadership, and schema compatibility before replacing members one by one.

## 7. Planning Safe Node Maintenance

A node maintenance procedure can follow these steps:

1. **Define scope:** which nodes need maintenance, which workloads run there, and which services are impacted.
2. **Verify health:** Ready replicas, endpoints, error rates, latency, queue backlog, and database status.
3. **Check disruption budgets:** whether PDBs allow eviction, selectors match the exact workloads, and current `disruptionsAllowed`.
4. **Check capacity:** whether remaining nodes have enough CPU, memory, storage, and matching topology for replacement Pods.
5. **Check storage:** whether PVCs/PVs can attach on other nodes, and whether local PVs or local data need handling.
6. **Cordon the node:** prevent the scheduler from placing new Pods on the node under maintenance.
7. **Drain the node:** evict eligible workloads and wait for replacement Pods to become Ready.
8. **Perform maintenance:** upgrade or repair the node after confirming workloads moved safely.
9. **Uncordon the node:** allow the scheduler to use the node again after verifying node health.
10. **Verify the service:** inspect replicas, endpoints, latency, error rates, and data after maintenance.

Example commands:

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-01
kubectl get pdb -A
kubectl cordon worker-01
kubectl drain worker-01 --ignore-daemonsets
# Perform maintenance according to runbook
kubectl uncordon worker-01
```

Do not continue draining if a PDB blocks eviction or replacement Pods fail to become Ready. Investigate causes such as insufficient replicas, wrong selectors, lack of node capacity, storage attach failures, or crashing Pods. Never bypass eviction budgets just to finish draining faster without evaluating the impact.

## 8. PDBs and Special Cases

### 8.1. Choosing minAvailable vs. maxUnavailable

`minAvailable` is intuitive when a service must keep a minimum number of healthy replicas. `maxUnavailable` is convenient when you want to cap how many replicas may be disrupted.

| Desired replicas | PDB | Outcome when all replicas are healthy |
| ---: | --- | --- |
| 1 | `minAvailable: 1` | Voluntary evictions cannot remove the sole healthy Pod; drains may block |
| 2 | `minAvailable: 1` | Allows one Pod to undergo voluntary disruption |
| 3 | `minAvailable: 2` | Allows at most one Pod to undergo voluntary disruption |
| 5 | `maxUnavailable: 1` | Allows only one Pod to be unhealthy due to disruption |
| 5 | `maxUnavailable: 20%` | Percentage is converted to a Pod count via Kubernetes rounding rules; inspect actual status values |

A PDB with one replica and `minAvailable: 1` can block node maintenance until an alternative plan is arranged. Do not choose PDB numbers merely to look neat; pick them based on real disruption tolerance and replacement capability.

### 8.2. PDBs and Unhealthy Pods

PDBs evaluate health primarily from Pod Ready conditions. A NotReady Pod can exhaust the disruption budget and prevent evicting other healthy Pods. This protects remaining capacity, yet can stall drains if broken Pods linger.

Some Kubernetes versions support `unhealthyPodEvictionPolicy` to adjust how the Eviction API handles unhealthy Pods, such as `IfHealthyBudget` or `AlwaysAllow`. Support and defaults depend on cluster version. Before using it, check API version and cluster behavior; permitting eviction of unhealthy Pods does not replace investigating why those Pods failed.

### 8.3. PDBs Do Not Govern Scale-Down or All Deletions

PDBs are checked by the Eviction API. Direct Pod deletions, controller deletions, or workload scaling do not necessarily follow PDBs in the same way. Deployment and StatefulSet controllers apply their own rollout or scaling mechanics.

Therefore, PDBs are not guardrails for every administrative action. Operations still require RBAC, change reviews, automation guardrails, and restricted delete permissions.

## 9. Unplanned Outages: Response and Recovery

When an unplanned outage strikes, priorities are usually protecting users and data, identifying the failure domain, restoring serving capacity, and then finding root cause.

### 9.1. Detection and Scoping

Inspect:

- Node conditions: `Ready`, `NotReady`, `MemoryPressure`, `DiskPressure`.
- Pod phase, readiness, restart counts, exit codes, and events.
- EndpointSlices and healthy backend counts.
- Metrics for request rate, error rate, latency, and resource usage.
- Status of databases, queues, storage, DNS, and dependencies.
- Blast radius by node, zone, namespace, version, or user segment.

Never rely solely on a CPU dashboard. A service can fail due to connection pools, DNS, storage latency, or quotas while CPU stays low.

### 9.2. Mitigating Impact

Depending on the incident, you can:

- Pause a rollout or roll back a version if errors began after a change and schemas are compatible.
- Disable a faulty feature with a feature flag.
- Shift traffic away from a failing zone or backend when healthy failure domains remain.
- Reduce concurrency or rate to protect dependencies.
- Enter degraded mode for non-essential features.
- Fail over a database when quorum, fencing, and replication state allow.
- Provision replacement Pods or expand node capacity when resources are exhausted.

Never trigger database failover or force-delete stateful workloads without verifying the state of the old writer, volumes, and quorum. A fast but incorrect action can turn an availability incident into data loss or corruption.

### 9.3. Recovery and Verification

Once runtime capacity is restored, verify:

- Are replacement Pods Ready and have endpoints updated?
- Can clients complete critical requests and business workflows?
- Does the database have sufficient replicas/quorum and acceptable replication lag?
- Is queue backlog draining down?
- Are there transactions or data needing reconciliation?
- Have SLOs and error budgets stabilized at target levels?

`Running` Pods or matching replica counts alone are not sufficient criteria to close an incident.

## 10. Availability, SLOs, and Error Budgets

Availability is commonly measured via SLIs and SLO targets. For example, a service might target 99.9% successful requests over a 30-day window. Across 43,200 minutes in 30 days, a 0.1% downtime budget equals 43.2 minutes under continuous time-based measurement.

| Availability target | Equivalent downtime in 30 days |
| ---: | ---: |
| 99% | 7 hours 12 minutes |
| 99.9% | 43 minutes 12 seconds |
| 99.95% | 21 minutes 36 seconds |
| 99.99% | 4 minutes 19.2 seconds |
| 99.999% | 25.92 seconds |

These are illustrative time-based conversions; when an SLI measures successful request ratio, actual allowable downtime depends on traffic volume and request classification. An error budget is the acceptable amount of failure/disruption in an SLO period. When burn is high, teams slow down risky changes and prioritize reliability work.

SLOs answer "is the service meeting its committed reliability target?". PDBs merely throttle certain voluntary operations. A strict PDB will not yield a good SLO if the application has bugs, the database is a single point of failure, or traffic is not distributed across failure domains.

## 11. Limitations to Assess Before Claiming High Availability

- **Replicas on the same node:** a single node failure can wipe out all replicas.
- **Replicas across nodes in the same zone:** a zone outage can take down the entire group.
- **Single database:** multiple API Pods still depend on one database without failover.
- **Shared storage:** a storage backend or network storage outage can deny data access to every replica.
- **Single DNS/identity/payment provider:** an external dependency can become a single point of failure.
- **Insufficient spare capacity:** replacement Pods are created, yet no node can schedule them.
- **Overly strict PDB:** maintenance cannot proceed even when upgrades are needed.
- **Overly loose PDB:** drains can remove most healthy replicas at once.
- **Inaccurate readiness:** broken Pods continue receiving traffic or healthy Pods get dropped by mistake.
- **Missing backup/restore:** replicas keep running, yet deleted or corrupted data cannot be recovered.
- **No graceful shutdown:** in-flight requests break when Pods drain or roll out.

## 12. Mechanism Selection Matrix

| Scenario | Suitable mechanisms | What to verify |
| --- | --- | --- |
| Single-node maintenance | Cordon + drain, PDB, spare capacity | Replacement Pods Ready, volume attach, and PDB permits eviction |
| Application rolling update | Deployment `maxSurge`/`maxUnavailable`, readiness, canary if needed | New version healthy and data-compatible |
| Node power outage | Replica spread, controller replacement, scheduler, failover | Old node stopped, safe volume/fencing, quorum, and endpoints |
| Zone outage | Multi-zone replicas, topology spread, multi-zone dependencies | Surviving zones hold enough capacity and synced data |
| Container crash | Restart policy, liveness if appropriate, logs/metrics | Underlying bug addressed; restarts do not cause a crash loop |
| Memory/disk pressure | Resource requests/limits, node capacity, eviction handling | Evicted Pods reschedule elsewhere and ephemeral data is handled |
| Database primary failure | Database/operator failover mechanism | Quorum, fencing, replication lag, and consistency |
| Accidental data deletion | Backups/PITR and restore procedures | Recovery point, consistency, and business reconciliation |

## 13. Diagnostics and Operational Commands

### 13.1. Checking Nodes and Workloads

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
```

### 13.2. Checking PDBs

```bash
kubectl get pdb -A
kubectl describe pdb <pdb-name> -n <namespace>
```

Check `CURRENT`, `DESIRED`, `MIN AVAILABLE`, and `ALLOWED DISRUPTIONS` in the output. If `ALLOWED DISRUPTIONS` is 0, evictions may be blocked. Inspect selectors and Ready Pods before editing a PDB.

### 13.3. Checking Rollouts

```bash
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get replicasets -n <namespace>
```

If a rollout stalls, inspect readiness, image pulls, resource capacity, admission policies, quotas, and events. Do not treat raising `maxUnavailable` as a default safe fix; doing so can reduce active serving replicas.

### 13.4. Checking Endpoints and Serving Capability

```bash
kubectl get service,endpointslice -n <namespace>
kubectl get pods -n <namespace> -l app=<app-label> -o wide
```

Cross-check endpoints against Ready Pods, then verify from a client or synthetic monitor perspective. Having an endpoint listed in the API does not prove the backend executes business logic properly.

## 14. Practice Labs

### Lab 1: Node Maintenance with a PDB

In a lab namespace, deploy a three-replica Deployment and a PDB with `minAvailable: 2`. Cordon one node, drain it, and observe the eviction budget, Pod replacement, and Ready status. Attempt to drain another node when only two healthy Pods remain.

Answer: Why can the second drain be blocked? What condition restores the disruption budget?

### Lab 2: Comparing PDBs and Rollout Strategy

Create a Deployment with `maxSurge: 1` and `maxUnavailable: 1` alongside a PDB with `minAvailable: 2`. Change the image or Pod template and observe the rollout. Compare controller rollout behavior against eviction during a drain.

Answer: Which component governs the rollout? Which operations does the PDB govern?

### Lab 3: Simulating a Node Failure

In a test cluster, simulate a node becoming unavailable using a method supported by your lab environment. Observe node conditions, old Pods, replacement Pods, and time to endpoint recovery. Never force-delete stateful Pods without checking fencing and volumes.

Answer: Why can a node failure recover more slowly than a planned drain?

### Lab 4: Evaluating Failure Domains

Diagram three replicas across nodes and zones. Mark shared components such as databases, DNS, storage, and load balancers. Identify which outages still stop the entire service despite running three API replicas.

### Lab 5: Calculating Error Budgets

For a 99.9% SLO over 30 days, calculate the equivalent downtime. Compare it with 99.95% and explain how error budgets influence decisions around risky changes.

## 15. Checklist Before Planned Disruptions

- [ ] Clearly identify affected nodes, workloads, zones, and dependencies in maintenance scope.
- [ ] Confirm enough Ready replicas exist to sustain function while a group of Pods is disrupted.
- [ ] Verify PDB selectors match and `disruptionsAllowed` is adequate.
- [ ] Verify remaining nodes hold enough CPU, memory, storage, and matching topology for replacements.
- [ ] Confirm volumes can detach/attach safely; handle any local storage explicitly.
- [ ] Confirm applications implement proper readiness and graceful shutdown.
- [ ] Understand the distinct scope of rollout strategies versus PDBs.
- [ ] Define an abort condition if replacement Pods fail to become Ready or SLOs degrade.
- [ ] Prepare steps to verify endpoints and business workflows after maintenance.

## 16. Checklist During Unplanned Outages

- [ ] Identify the failure domain: process, container, node, zone, storage, or dependency.
- [ ] Determine how many replicas are truly healthy and how many endpoints still serve.
- [ ] Check node conditions, Pod events, exit codes, and restart counts.
- [ ] Verify whether replacement Pods can schedule.
- [ ] For stateful workloads, verify volumes, fencing, quorum, and replication state.
- [ ] Protect data and avoid unwarranted force deletions or failovers.
- [ ] Mitigate impact via traffic shifts, degraded mode, or rollbacks if appropriate.
- [ ] Verify business functions once Pods and endpoints recover.
- [ ] Review SLOs, error budget burn, backlogs, and transactions needing reconciliation.
- [ ] Document root cause and update runbooks after the incident.

Learners master this topic when they can distinguish voluntary disruptions from involuntary failures, explain the role and limits of PDBs, execute controlled cordon/drain maintenance plans, and design redundancy across failure domains. Most importantly, they recognize that running Pod counts alone do not prove availability; endpoints, dependencies, data integrity, and business outcomes must be verified after every disruption.
