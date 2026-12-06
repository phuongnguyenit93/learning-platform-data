# Preparing Capacity Headroom for Application Updates

A Deployment update may need to run old-version Pods and new-version Pods simultaneously. If the cluster barely has enough resources for the current replica count, new Pods may stay `Pending`, causing rollouts to drag on or stall. Conversely, allowing too many new Pods to start at once can strain CPU, memory, the image registry, storage, and downstream dependencies.

Preparing capacity headroom means reserving sufficient resources for workloads to create replacement Pods, warm up, and reach Ready while the old version continues serving. Calculations must account for Pod resources, namespace quotas, node allocatable capacity, failure domains, autoscalers, and how the application shuts down.

## 1. Why Do Updates Require Capacity Headroom?

During a rolling update, a Deployment replaces old Pods with new Pods in batches. To keep the service uninterrupted, the controller can create extra new Pods before deleting old Pods. During this transition, both versions coexist.

For example, consider a Deployment with 6 replicas. If the rollout strategy allows 2 extra Pods (`maxSurge: 2`), the cluster may need resources for up to 8 Pods, not counting old Pods currently terminating that are still consuming resources. If each Pod requests 500m CPU and 512Mi memory, the basic surge portion requires an extra 1 CPU and 1Gi memory. Actual demand may be higher due to terminating Pods, init containers, startup peaks, DaemonSets, and node system overhead.

Capacity headroom enables:

- Creating new-version Pods without terminating old Pods prematurely.
- Keeping enough Ready replicas throughout the rollout.
- Leaving room for Pods to start up, load configuration, open connection pools, and warm up.
- Avoiding stalled rollouts caused by insufficient CPU, memory, ephemeral storage, or quota.
- Reducing reliance on the autoscaler provisioning new nodes mid-deployment.
- Having sufficient capacity to roll back or redeploy after a failed update.

Headroom is not merely unused CPU and memory. You must check resources allocatable by the scheduler, remaining quota, and constraints that restrict Pods to specific node groups or zones.

## 2. How Does Deployment Use maxSurge and maxUnavailable?

For a Deployment with `strategy.type: RollingUpdate`, two key fields are:

- `maxSurge`: the number of Pods permitted above the desired replica count during a rollout.
- `maxUnavailable`: the maximum number of Pods allowed to be unavailable relative to the desired replica count during a rollout.

Both values can be integers or percentages. With percentages, Kubernetes rounds `maxSurge` up and `maxUnavailable` down. If omitted, the default is typically 25% for each field. Both cannot be set to 0 simultaneously.

Example for an 8-replica Deployment:

| Configuration | Max Surge Pods | Max Unavailable Pods | Meaning |
| --- | ---: | ---: | --- |
| `maxSurge: 25%`, `maxUnavailable: 25%` | 2 | 2 | Can create up to 2 extra Pods and allow up to 2 Pods unavailable per rollout rules |
| `maxSurge: 1`, `maxUnavailable: 0` | 1 | 0 | Maintains desired Ready Pods per rollout rules; requires headroom for at least 1 new Pod |
| `maxSurge: 0`, `maxUnavailable: 1` | 0 | 1 | Creates no Pods above desired replicas; accepts one unavailable Pod per replacement step |
| `maxSurge: 50%`, `maxUnavailable: 0` | 4 | 0 | Updates faster if capacity suffices, but requires larger headroom |

Higher `maxSurge` allows creating more new Pods concurrently, requiring higher capacity headroom. Higher `maxUnavailable` allows replacing Pods with less surge capacity, but lowers serving capacity during the update.

### 2.1. Deployment Configuration Example

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: example/catalog-api:2.4.0
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
```

With 8 replicas and `maxSurge: 2`, initial planning needs enough quota and node capacity for 10 Deployment Pods during the rollout. `maxUnavailable: 0` instructs the controller to preserve available Pods per rollout rules; if new Pods cannot be scheduled or fail to reach Ready, rollout progression may wait.

Readiness probes must reflect true traffic-handling ability. If a probe succeeds too early, the rollout can advance before new Pods process requests properly. If a probe is too strict, new Pods may never become Ready and the rollout stalls.

### 2.2. Terminating Pods Can Push Resource Demand Beyond maxSurge

When old Pods are asked to terminate, they do not release resources immediately. They may keep running during `terminationGracePeriodSeconds`, executing `preStop`, draining requests, or waiting for connections to close. The Deployment controller does not count terminating Pods the same way as active Pods when calculating surge limits, so actual Pod count and resource consumption can temporarily exceed `replicas + maxSurge`.

When calculating headroom, add capacity for terminating Pods that may remain alive concurrently. Long shutdown times, slow `preStop` hooks, or stuck request drains can leave multiple generations of Pods consuming resources at once.

## 3. Calculating Headroom from Resource Requests

The scheduler primarily uses resource requests to decide whether a Pod fits on a node. Current CPU/memory usage may be low, yet if requests already consume all `allocatable` capacity, new Pods can still remain `Pending`.

### 3.1. Calculating Basic Surge Demand

For a workload with:

- \(R\): desired replica count.
- \(S\): allowed surge Pod count.
- \(C_{pod}\): effective CPU request of one Pod.
- \(M_{pod}\): effective memory request of one Pod.

Basic surge resource demand:

\[
CPU_{surge} = S \times C_{pod}
\]

\[
Memory_{surge} = S \times M_{pod}
\]

Example with 8 replicas and `maxSurge: 25%`:

- `maxSurge` rounds up: \(S = 2\).
- Each Pod requests 500m CPU and 512Mi memory.
- Basic CPU surge: \(2 \times 500m = 1\) CPU.
- Basic memory surge: \(2 \times 512Mi = 1Gi\).

This is the incremental capacity for two surge Pods. It does not yet include still-running terminating Pods, node auxiliary services, or startup load higher than requests.

### 3.2. Using Effective Pod Requests

Do not sum only the main container's requests. A Pod can include sidecars, init containers, ephemeral-storage requests, extended resources such as GPUs, and Pod overhead.

For Pods using regular init containers that do not run concurrently with application containers, the scheduler computes effective requests per Kubernetes rules: the sum of application container requests is compared against the maximum init container request, plus any Pod overhead. Pods using restartable init containers/sidecars follow more complex rules since they can run alongside application containers. Use the effective request reported by the scheduler or calculate per your cluster version's exact semantics.

Example Pod containing:

| Container | CPU Request | Memory Request |
| --- | ---: | ---: |
| API | 500m | 512Mi |
| Logging sidecar | 100m | 128Mi |
| Regular init container | 800m | 256Mi |

With a regular init container, total application container requests are 600m CPU and 640Mi memory. The highest init request is 800m CPU and 256Mi memory. Effective requests before Pod overhead take the larger value per resource: 800m CPU and 640Mi memory. With restartable init containers, calculate per the corresponding sidecar init container rules.

### 3.3. Requests and Limits Serve Different Roles

- **Requests** govern scheduling and how Kubernetes allocates resources to Pods.
- **Limits** cap runtime usage. CPU limits can cause throttling; memory limits can lead to OOM kills.

Do not use memory limit as a proxy for memory request when estimating scheduling capacity. A Pod with a 512Mi request and a 2Gi limit is scheduled based on its 512Mi request, yet at runtime it can grow up to 2Gi. If all Pods surge memory simultaneously during warm-up, nodes can experience higher pressure than anticipated.

Set requests close enough to actual operational needs while accounting for peak usage, startup peaks, and memory growth as caches fill. If requests are far below normal usage, the scheduler may pack too many Pods onto a single node, raising the risk of resource contention during rollouts.

## 4. Headroom Must Exist on the Right Nodes and Failure Domains

Cluster-wide total free CPU/memory does not guarantee new Pods can be scheduled. The scheduler must find an individual node that satisfies the requests and all Pod constraints.

Conditions that can make capacity unusable:

- Nodes lack sufficient allocatable CPU or memory after accounting for existing requests.
- Nodes carry taints that the Pod does not tolerate.
- `nodeSelector`, node affinity, or Pod affinity does not match.
- Topology spread requires distribution across zones or hostnames, but the target zone has no room.
- PVCs/PVs have topology or access mode constraints limiting placement.
- Nodes lack required GPUs, hugepages, or extended resources.
- Pods are blocked by namespace quotas or admission policies.
- Node groups have hit max size or cloud quotas.

### 4.1. Capacity Must Be Calculated from Allocatable

`capacity` is total reported node resources; `allocatable` is the portion Kubernetes can assign to Pods after reserving resources for the system and kubelet. When planning, use `allocatable` and scheduled requests rather than raw hardware totals.

A node estimate:

\[
FreeAllocatable = Allocatable - Sum(ScheduledPodRequests)
\]

If a node has 8 allocatable CPUs and existing Pods request 7.5 CPUs, 500m remains from the scheduler's perspective. A surge Pod requesting 500m might fit on CPU yet still fail to schedule if memory, ephemeral storage, taints, or topology constraints do not match.

### 4.2. Distributing Headroom Across Zones

If a workload must place Pods across three zones, headroom must exist in all three zones per the topology policy. Concentrating all spare capacity in a single zone does not help the rollout preserve balance if new Pods are constrained to other zones.

Example topology spread:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: catalog-api
```

`DoNotSchedule` ensures the scheduler does not violate spread constraints, though it can leave Pods `Pending` when one zone runs out of capacity. When choosing policies, balance HA distribution against rollout capability during single-zone capacity shortages.

## 5. ResourceQuota and LimitRange Can Block Surge

Even when nodes have spare capacity, namespace quotas can prevent creating new Pods. `ResourceQuota` can cap total `requests.cpu`, `requests.memory`, `limits.cpu`, `limits.memory`, or Pod count in a namespace.

Quota example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: production-compute
  namespace: production
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "100"
```

If current workloads already consume nearly the entire quota, surge Pods may be rejected at creation time. Events can report quota exceeded even when nodes still have free CPU and memory. Size quotas for peak Pod counts during rollouts plus other workloads in the namespace.

`LimitRange` can inject default requests/limits for containers that omit them. These defaults affect effective Pod requests and can shift headroom math away from expectations. Check both `ResourceQuota` and `LimitRange` before updating.

## 6. Calculating Capacity for a Complete Rollout

Realistic capacity math involves more components than just the surge Pod count.

### 6.1. Components Requiring Buffer

| Component | What to Account For | Why |
| --- | --- | --- |
| Surge Pods | `maxSurge × effective Pod requests` | New Pods run concurrently with old Pods |
| Terminating Pods | Requests of old Pods still running during grace period | Terminating Pods can still consume CPU/memory |
| Startup peak | Extra CPU/memory during cache loading, JIT, model loading, or opening connections | Requests may be lower than runtime peaks |
| Sidecar/init | Requests of all containers plus Pod overhead | A Pod contains more than just its primary app container |
| DaemonSets | Log agents, CNI, security agents, and node services | They consume allocatable capacity on each node |
| Node system | Kubelet, runtime, OS, and reserved resources | Not all hardware capacity is available to applications |
| Storage/network | Ephemeral storage, volume attachments, IPs, and bandwidth | Rollouts can stall even with adequate CPU/memory |
| Namespace quota | Remaining request/limit/Pod quota | API server can reject new Pods |
| Concurrent HPA | Replicas may scale up during a rollout | Desired replicas may exceed the starting count |

### 6.2. Calculation Example for an 8-Replica Deployment

Assume:

- 8 current replicas.
- `maxSurge: 25%`, so surge is 2 Pods.
- Each Pod requests 500m CPU and 512Mi memory.
- Two old Pods may remain terminating concurrently for 30 seconds.
- Startup uses extra CPU temporarily, though requests are sized adequately for scheduling.

Surge demand by requests:

| Resource | Calculation | Basic Headroom |
| --- | --- | ---: |
| CPU | 2 × 500m | 1 CPU |
| Memory | 2 × 512Mi | 1Gi |

If two terminating Pods remain active while two new surge Pods are created, temporary demand above the 8-Pod baseline can reach 4 additional Pod requests: 2 CPUs and 2Gi memory. This is an illustrative conservative planning scenario; actual concurrent terminating Pods depend on shutdown duration and rollout speed.

Then add headroom for DaemonSets, node system overhead, other workloads, and operational margin. Verify capacity per node and zone rather than just cluster totals.

### 6.3. When HPA Runs Concurrently

If HPA manages the Deployment, traffic may rise during the rollout and HPA may increase desired replicas. In that case, capacity needed is no longer just initial replicas plus surge.

For conservative planning, evaluate:

\[
PeakPods \approx HPA_{maxReplicas} + maxSurge + TerminatingPods
\]

This is a provisioning buffer model, not a guarantee of exact Pod counts at every instant. HPA and the Deployment controller update asynchronously; terminating Pods can persist beyond the computed surge count. Using `maxReplicas` helps plan for load spikes coinciding with a rollout.

If capacity cannot cover the worst-case scenario, establish clear priorities: keep a higher baseline, throttle scaling rates, pause rollouts under high load, or expand node pools ahead of updates.

## 7. Cluster Autoscaler Does Not Replace Headroom Planning

Cluster Autoscaler (CA) can expand a node group when it detects unschedulable Pods and finds a suitable node group to accommodate them. However, node provisioning takes time:

1. Surge Pods are created.
2. Scheduler attempts placement and records `FailedScheduling`.
3. CA evaluates node groups capable of fitting the Pods.
4. Cloud provider provisions VMs.
5. Nodes boot, register with the cluster, and start required DaemonSets.
6. Scheduler places Pods onto the new nodes.
7. Containers pull images, start up, and become Ready.

While waiting, old Pods must continue carrying traffic. Without adequate remaining capacity, rollouts can slow down or stall in `Progressing`.

CA cannot resolve every situation:

- Namespace `ResourceQuota` is exhausted.
- Pods have affinity, taints, or topology constraints incompatible with any node group.
- PVCs force Pods into a zone without an expandable node group.
- Node groups have reached `maxSize`.
- Cloud account quotas are exhausted or instance types are unavailable.
- Pod requests exceed the capacity of every node type in the node group.

For critical updates, pre-scale node pools or maintain warm capacity rather than assuming CA will provision nodes fast enough. Ensure headroom is reserved in the exact zones and node types required by the workload.

## 8. Capacity Preparation Strategies

### 8.1. Maintain Permanent Node Headroom

Keeping a portion of `allocatable` unreserved by requests enables immediate scheduling of new Pods. Headroom size can be derived from:

- The largest routine rollout size.
- Surge and terminating Pod counts.
- Load growth rates and HPA max replicas.
- Startup duration and node provisioning time.
- Simultaneous node/zone failure tolerance requirements.

The advantage is minimal rollout dependence on cloud provisioning. The drawback is paying for idle capacity.

### 8.2. Pre-Scale Prior to Updates

If maintaining large continuous headroom is undesirable, scale up node groups prior to the release window. Wait for nodes to become Ready, DaemonSets to stabilize, and verify `allocatable` capacity before starting the rollout.

Pre-scaling must occur early enough to cover VM provisioning, boot, CNI initialization, storage mounting, and node registration. Do not treat issuing a command to raise desired node count as proof that nodes are ready.

### 8.3. Tune maxSurge and maxUnavailable

When capacity is constrained, lower `maxSurge` to reduce concurrent Pod count, though you may need to raise `maxUnavailable` and accept reduced serving capacity during the rollout.

When high availability is required, use `maxUnavailable: 0` and allocate headroom for surge. If headroom cannot be provided, postpone the update or add capacity first; do not expect a rollout to keep full replica counts without resources for replacements.

### 8.4. Split Rollouts into Smaller Batches

For large systems, update by Deployment group, namespace, zone, or canary stage. This lowers peak resource demand and allows observing the new version before expanding the rollout.

However, per-zone updates must verify that remaining zones have enough capacity and data access. Do not concurrently deploy multiple heavy workloads that compete for shared node headroom without an overarching plan.

### 8.5. Use Placeholder Pods to Reserve Node Capacity

Some clusters use overprovisioning with low-priority Pods to keep empty capacity ready on nodes. When higher-priority workload Pods are created, the scheduler can preempt placeholders to make room.

This is an advanced operational technique. Carefully manage `PriorityClass`, quotas, preemption, and placeholder counts; do not rely on preemption during routine rollouts to evict other real workloads. Placeholders also consume quota and can trigger unexpected evictions/disruptions.

## 9. Interaction with Autoscaling and Disruption Policies

### 9.1. PDBs Do Not Grant Resources for Rollouts

`PodDisruptionBudget` restricts certain voluntary evictions via the Eviction API. PDBs do not create CPU/memory headroom, do not make unschedulable Pods schedulable, and do not govern Deployment rolling updates.

Deployments use `maxSurge` and `maxUnavailable` to control rollouts. Node drains use the Eviction API and can be blocked by PDBs. The two mechanisms serve different purposes yet both require spare capacity.

### 9.2. HPA Can Alter Rollout Plans

When HPA scales replicas up, desired Pod counts change. Surge is calculated against current desired replicas; therefore, headroom must account for peak traffic possible during the release window.

When HPA and a rollout run concurrently, monitor:

- `spec.replicas` and HPA desired/current replicas.
- New, old, and terminating Pod counts.
- Ready Pods and actual endpoints.
- Scheduled resource requests.
- Pending Pods and scheduling events.

Do not arbitrarily disable HPA during a release. If freezing replicas is needed for predictable rollouts, make an explicit operational decision, monitor load, and restore autoscaling afterwards.

### 9.3. StatefulSets Have Distinct Update Semantics

Do not mechanically apply Deployment `maxSurge`/`maxUnavailable` thinking to StatefulSets. StatefulSets have ordinal identities, dedicated volume claims, ordered updates, and application-specific readiness/replication rules. Calculate resources based on the update strategy, partition, number of concurrently operating members, and application join/leave workflows.

For databases, adding a Pod does not immediately add write capacity. A new Pod may need to synchronize data, catch up on logs, or join a quorum. Spare capacity must also cover recovery and replication catch-up overhead.

## 10. Preparing for Rollback

A rollback may need to start old-version Pods while new-version Pods are still running or terminating. When rolling back right after a failed rollout, the cluster may need to create additional Pods from the old ReplicaSet.

Capacity planning should cover:

- Ensuring old-version images remain pullable from the registry.
- Keeping ConfigMaps/Secrets and dependent resources of the old version intact.
- Retaining node headroom for recreated old Pods.
- Ensuring old code remains compatible with altered schemas and data.
- Checking whether failing new Pods have drained/shut down and released resources.

Deployment rollback only alters the Pod template/ReplicaSet. It does not automatically roll back database migrations or committed transactions. If a new schema breaks backward compatibility, a separate migration/restore process is required before bringing old code back.

## 11. Pre-Release Capacity Planning Process

1. **Inspect workload configuration:** replica count, `maxSurge`, `maxUnavailable`, requests/limits, sidecars, init containers, and termination grace period.
2. **Calculate peak Pods:** desired replicas plus surge, terminating Pods, and HPA scale-out scenarios during the release window.
3. **Calculate effective requests:** CPU, memory, ephemeral storage, GPUs/extended resources, and Pod overhead.
4. **Check quotas:** namespace `ResourceQuota`, `LimitRange`, Pod quotas, and storage/IP quotas.
5. **Check node allocatable capacity:** total scheduled requests, DaemonSets, node system overhead, and per-node headroom.
6. **Check topology:** zones, hostnames, affinity, taints/tolerations, topology spread, and volume constraints.
7. **Evaluate autoscaler:** node group min/max, instance types, cloud quotas, provisioning time, and scale-down delays.
8. **Check dependencies:** database connections, cache warm-up, registries, storage, and downstream capacity when multiple new Pods start up.
9. **Choose rollout strategy:** `maxSurge`/`maxUnavailable` or appropriate update strategy; stage in batches if needed.
10. **Prepare rollback:** preserve compatible images/configs/schemas and enough capacity to revert to the old version.
11. **Monitor during release:** Pending Pods, scheduling events, Ready counts, resource pressure, error rates, and latency.
12. **Verify post-release:** replica counts, endpoints, metrics, business flows, and remaining capacity.

## 12. Diagnosing Rollouts Stalled by Insufficient Capacity

### 12.1. New Pods Stuck in Pending

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <new-pod> -n <namespace>
kubectl get nodes
kubectl describe nodes
```

Look for events such as `Insufficient cpu`, `Insufficient memory`, `Insufficient ephemeral-storage`, untolerated taints, or unsatisfied affinity/topology constraints. If PVCs are used, check binding, attachment, and zone state.

### 12.2. Checking Rollout and ReplicaSets

```bash
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get deployment,replicaset,pod -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>
```

Compare desired, updated, ready, and available replicas. If new Pods are not Ready, inspect startup/readiness probes, logs, image pull, configs, Secrets, and dependencies.

### 12.3. Checking Quotas and Policies

```bash
kubectl get resourcequota,limitrange -n <namespace>
kubectl describe resourcequota -n <namespace>
kubectl describe limitrange -n <namespace>
```

If Pod creation is rejected due to quota, adding nodes will not fix it. Re-evaluate quotas or surge settings against namespace resource policies.

### 12.4. Checking the Autoscaler

Inspect Cluster Autoscaler status, node group min/max limits, cloud quotas, and Pod events. If CA cannot match an appropriate node group, fix node labels/taints/instance types or Pod constraints rather than merely increasing rollout timeouts.

## 13. Common Planning Mistakes

- **Sizing only for desired replicas:** forgetting surge Pods and terminating Pods still consuming resources.
- **Using CPU/memory usage instead of requests:** the scheduler evaluates placement using requests.
- **Ignoring sidecars/init containers:** effective requests exceed the primary container alone.
- **Looking only at total cluster capacity:** headroom sits on the wrong nodes, zones, or fails affinity constraints.
- **Forgetting ResourceQuota:** Pods get rejected despite available node capacity.
- **Assuming Cluster Autoscaler reacts instantaneously:** nodes take time to provision and bootstrap.
- **Setting maxSurge too high:** rollouts spawn too many Pods, triggering startup storms and straining dependencies.
- **Setting maxUnavailable too high:** drops serving capacity excessively during updates.
- **Making readiness pass too early:** Pods count as available before actually able to serve.
- **Overly long shutdowns:** old Pods keep holding resources long after new Pods are created.
- **Ignoring HPA:** replicas scale up mid-rollout, pushing peak demand past plan.
- **Mistaking PDBs for rollout protection:** PDBs do not govern Deployment rolling updates.
- **Omitting rollback capacity:** the old version cannot restart quickly when needed.
- **Sharing a single release window across multiple heavy workloads:** combined surge demand exhausts shared headroom.

## 14. Hands-On Exercises

### Exercise 1: Calculating Surge for a Deployment

Create a lab Deployment with 8 replicas, each Pod requesting 500m CPU and 512Mi memory. Compare configurations:

- `maxSurge: 2`, `maxUnavailable: 0`.
- `maxSurge: 25%`, `maxUnavailable: 25%`.
- `maxSurge: 0`, `maxUnavailable: 1`.

Calculate maximum Pods during the rollout and basic CPU/memory surge. Observe actual Pod counts, including terminating Pods.

### Exercise 2: Observing ResourceQuota

Set a `ResourceQuota` lower than total requests needed for a rollout. Update the image and observe Pod creation rejection. Then adjust the quota in the lab namespace and verify rollout progression.

Answer: Why are Pods still not created even when node capacity remains?

### Exercise 3: Observing Node Headroom and Cluster Autoscaler

Trigger a rollout where new Pods fail to schedule due to insufficient CPU. Observe `FailedScheduling` events, CA response, and time from Pod Pending to Node Ready. Compare against a pre-scaled node pool.

### Exercise 4: Evaluating Topology Spread

Deploy three replicas across multiple zones with a topology spread constraint. Reduce capacity in one zone in the lab cluster, then roll out a new version. Identify which Pod stays Pending and why cluster-wide capacity does not satisfy a per-zone constraint.

### Exercise 5: Testing Rollback

Deploy a new version with a failing readiness check in a lab environment. Observe resources of the new and old ReplicaSets, then roll back. Confirm image, config, and schema compatibility so the old version resumes serving.

## 15. Pre-Update Checklist

- [ ] Calculated surge Pod count from `maxSurge` and rounding rules?
- [ ] Accounted for terminating Pods that may still run during the grace period?
- [ ] Calculated effective requests across app containers, sidecars, init containers, and Pod overhead?
- [ ] Sufficient headroom for CPU, memory, ephemeral storage, and extended resources?
- [ ] Headroom located on nodes/zones satisfying affinity, taints, and topology spread?
- [ ] `ResourceQuota` and `LimitRange` permit creating surge Pods?
- [ ] DaemonSets and node system overhead subtracted from `allocatable`?
- [ ] Can HPA scale replicas during the release window; accounted for `maxReplicas`?
- [ ] Does Cluster Autoscaler have matching node groups, quotas, and sufficient provisioning time?
- [ ] Can image registries, storage, databases, and downstream services withstand startup bursts?
- [ ] Does `maxUnavailable` align with availability targets?
- [ ] Have readiness and graceful shutdown been verified?
- [ ] Is there capacity for rollback and is the old version still schema-compatible?
- [ ] Are stop conditions defined for Pending Pods, resource pressure, or SLO degradation?
- [ ] Are Ready Pod counts, endpoints, latency, and error rates monitored throughout the release?

Learners have mastered this topic when they can compute headroom for surge Pods, explain why quotas or topology constraints can block a rollout despite total cluster capacity, and choose strategies to preserve capacity before, during, and after updates. The goal is giving the new version room to start and reach Ready while the old version continues serving, while maintaining capacity to roll back when needed.
