# Coordinating Workload Scaling With Adding or Shrinking Node Capacity

When load grows, Kubernetes can spawn more Pods to increase serving capacity. If no suitable nodes remain for those new Pods, the cluster must add compute capacity by expanding a node pool. When load drops, the system can reduce Pod counts and shrink the node pool to save cost. These two processes are tightly coupled, yet driven by different controllers.

Horizontal Pod Autoscaler (HPA) adjusts a workload's replica count based on metrics. The scheduler finds eligible nodes for new Pods based on resource requests and scheduling constraints. Cluster Autoscaler or the platform's node autoscaler adds nodes when unschedulable Pods appear and a compatible node group can expand. During contraction, the autoscaler must identify removable nodes, migrate Pods, and respect applicable disruption limits.

Effective scaling coordinates all three layers: workload demand, Pod scheduling feasibility, and node provisioning capability. Increasing replicas without node capacity leaves Pods `Pending`; adding nodes without scaling workloads wastes resources. On scale-down, shrinking Pods and deleting nodes in the wrong order can disrupt services or leave Pods unable to reschedule elsewhere.

## Three Control Layers When Scaling a Cluster

A typical cluster expansion flow proceeds as follows:

1. Metrics indicate the workload needs additional capacity.
2. HPA increases the replica count on a Deployment or StatefulSet.
3. The scheduler tries to place new Pods onto existing nodes based on requests, taints, affinity, topology, volumes, and other constraints.
4. If some Pods cannot be scheduled due to capacity shortages, they remain `Pending` with `FailedScheduling` events.
5. Cluster Autoscaler or a node autoscaler detects the unschedulable Pods and identifies a node group that can satisfy their requirements.
6. New nodes are provisioned, join the cluster, and become `Ready`.
7. The scheduler places the Pods onto the new nodes; Pods start, pass readiness, and begin serving.

```mermaid
flowchart TD
    A[Load metrics or demand increase] --> B[HPA adjusts replicas]
    B --> C[New Pods created]
    C --> D[Scheduler evaluates requests and constraints]
    D --> E{Suitable node available?}
    E -->|Yes| F[Pod assigned to node]
    E -->|No| G[Pod Pending / FailedScheduling]
    G --> H[Cluster Autoscaler finds suitable node group]
    H --> I[New node provisioned and joins cluster]
    I --> D
    F --> J[Container starts and readiness succeeds]
    J --> K[Workload serves more traffic]
```

HPA does not create nodes directly. Cluster Autoscaler does not automatically raise application replicas simply because node CPU is high. Each layer responds to different signals and resources; monitor the latency between steps to pinpoint whether bottlenecks sit in the workload, scheduler, or infrastructure.

## Horizontal Scaling and Vertical Scaling

There are two primary directions for increasing workload capacity:

| Scaling direction | Change | Best suited when | Common limits |
|---|---|---|---|
| Horizontal scaling | Increase or decrease Pod replica count. | Application can run multiple instances and balance load via Service/queues. | Must handle state, sessions, synchronization, and dependency limits across concurrent replicas. |
| Vertical scaling | Increase or decrease Pod CPU/memory requests and optionally limits. | A single process needs more resources or is hard to partition. | Nodes must have capacity; changing requests may require recreating Pods depending on the update mechanism. |

Horizontal scaling is typically driven by HPA. Vertical Pod Autoscaler (VPA) can recommend or apply requests/limits based on historical usage. VPA does not provision nodes; if updated requests no longer fit existing nodes, Pods still go through the scheduler and may prompt the node autoscaler to expand the cluster.

Not every workload scales horizontally safely. Databases may need protocol-specific member addition, shard migration, or quorum participation. StatefulSets only create additional ordinals and PVCs; they do not automatically configure replication or redistribute data. For stateful workloads, follow supported database operators or runbooks.

## Resource Requests Are the Basis for Pod Scheduling

The scheduler primarily uses `requests` to evaluate how much capacity must be reserved on a node. `limits` enforce runtime container ceilings for CPU/memory; they do not replace requests in standard Pod placement decisions.

Example container declaration:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

The scheduler looks for a node with at least 500 millicores of CPU and 512 MiB of allocatable memory remaining after summing requests of existing assigned Pods. A node with low actual CPU usage may still reject new Pods if total reserved requests have nearly exhausted allocatable capacity.

At the node level, distinguish:

- `capacity`: total physical/virtual resources the node provides.
- `allocatable`: resources available to Pods after reserving portions for the OS, kubelet, and system components.
- Total scheduled requests: resources already accounted for by the scheduler across Pods bound to the node.
- Actual usage: CPU/memory currently consumed; useful for capacity planning, though not the scheduler's primary placement input.

Requests set too low let the scheduler overpack nodes, causing contention and throttling. Requests set too high reduce Pod density and force the autoscaler to expand node pools prematurely. Measure p95/p99 usage under realistic load, account for bursts and safety margins, and tune requests periodically.

## HPA Adjusts Replica Counts

HPA is a controller that periodically reads metrics and adjusts the scale field of a target workload. It typically targets Deployments and StatefulSets via the scale subresource. Common metric sources include:

- **Resource metrics:** Pod CPU or memory, typically fetched from Metrics Server.
- **Custom metrics:** Pod or application metrics, such as in-flight requests or queue latency.
- **External metrics:** metrics outside Kubernetes, such as queue depth or pending messages from an external monitoring system.

For proportional metrics, the general formula for desired replicas is:

\[
desiredReplicas = \left\lceil currentReplicas \times \frac{currentMetricValue}{targetMetricValue} \right\rceil
\]

For example, with 4 replicas, 80% average CPU utilization, and a 50% target:

\[
\left\lceil 4 \times \frac{80}{50} \right\rceil = 7
\]

HPA computes roughly 7 desired replicas before applying min/max limits and scaling policies. Actual calculations are also influenced by missing metrics, unready Pods, tolerance, and controller rules.

### CPU-Based HPA Example

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Max
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
```

HPA maintains a minimum of 3 and a maximum of 20 replicas. Scale-up grows according to the declared policies; scale-down uses a 300-second stabilization window to avoid dropping replicas immediately after a brief dip. Values are examples and must be calibrated to Pod startup speeds and dependency tolerance.

With CPU `averageUtilization`, utilization is computed relative to CPU requests. If containers omit CPU requests, utilization for those containers cannot be computed reliably and HPA may not behave as expected. Ensure requests are declared consistently on containers evaluated by HPA.

### Choosing Metrics Reflecting Real Demand

CPU does not always reflect actual load. An API may wait on a database or hit concurrency caps while CPU stays low. A worker may need to scale on pending messages rather than CPU. Pick metrics aligned with the application's bottleneck:

| Workload type | Potentially suitable metrics |
|---|---|
| HTTP API | Request rate, active requests, latency, or CPU depending on the bottleneck. |
| Queue worker | Queue depth, oldest message age, messages per worker. |
| Stream processor | Consumer lag, partition assignment, and throughput. |
| Batch workload | Pending jobs, target completion time, or allowed parallelism. |
| Database | Usually needs dedicated scaling/replication mechanisms; do not merely scale replicas on CPU. |

Metrics must come from a reliable source that does not drop out when load rises. If a metrics adapter or monitoring system fails, HPA cannot compute desired replicas. Monitor HPA status and metric events, not merely replica counts.

## Regulating Scale-Up and Scale-Down Speed

Scaling up too slowly raises latency and backlogs. Scaling up too fast causes many Pods to pull images, open connection pools, warm caches, and hit dependencies simultaneously, triggering startup storms. Scaling down too quickly removes capacity before load stabilizes or interrupts in-flight requests.

HPA `behavior` lets you configure:

- `stabilizationWindowSeconds`: time window reviewing recent replica proposals to curb oscillation.
- `policies`: caps on Pods or percentages allowed to change per period.
- `selectPolicy`: chooses how multiple policies apply, such as largest or smallest change.
- `selectPolicy: Disabled`: disables scaling in that direction while leaving the other direction active.

Generally, scale-up should react faster than scale-down. Adding capacity as load rises drains backlogs. Waiting longer on scale-down avoids oscillation from brief bursts. However, excessively long windows retain idle Pods and add cost; calibrate to real load patterns.

HPA does not replace application retry/backoff logic. If a dependency is already overloaded, adding replicas can increase total requests or connections. Configure connection pools, concurrency limits, rate limits, and circuit breakers matching dependency capacity.

## VPA Adjusts Per-Pod Resources

Vertical Pod Autoscaler can observe usage and recommend CPU/memory requests. Depending on VPA version and settings, it can either only publish recommendations or apply updates to Pods, which may require recreating Pods.

Example VPA in recommendation-only mode:

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: catalog-api-vpa
  namespace: production
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  updatePolicy:
    updateMode: "Off"
```

`Off` instructs VPA to generate recommendations without automatically updating Pods. VPA must be installed separately; it is not a built-in API in every cluster. Before enabling automatic update modes, understand whether your installed version uses eviction/recreation or in-place updates.

Do not let VPA and HPA change CPU requests simultaneously while HPA evaluates request-based CPU utilization without analyzing the feedback loop. When VPA raises requests, relative utilization drops and HPA may scale down; when VPA lowers requests, utilization rises and HPA may scale up. Common patterns include driving HPA with custom/external metrics while VPA optimizes requests, or assigning distinct resource dimensions per controller after verifying support.

## Cluster Autoscaler Provisions Nodes When Pods Cannot Schedule

Cluster Autoscaler typically watches `Pending` Pods marked unschedulable by the scheduler. It evaluates expandable node groups to determine whether adding a node to a group would allow those Pods to be scheduled. If a matching node group exists within configured limits, the autoscaler requests the infrastructure provider to provision a new node.

Cluster Autoscaler does not add nodes simply because cluster average CPU is high. If all Pods are already scheduled and none are unschedulable, the node autoscaler will not expand even if node usage is high. In that case, review requests, workload limits, HPA metrics, or per-Pod capacity.

Conditions affecting node expansion:

- Node group matches CPU architecture, GPU, memory, and instance type requirements.
- Taints/tolerations and node affinity allow Pods onto the new node.
- Node pool has not reached `maxSize` or cloud provider quotas.
- Volume topology and zones allow Pods to run in the new location.
- Node template provides sufficient Pod capacity, allocatable resources, and extended resources.
- Images, CNI, CSI, and node bootstrapping complete so the node becomes Ready.

If Pods require GPUs but the node group has no GPUs, or Pods require a zone lacking a node pool, adding nodes to an incompatible group will not clear `Pending` Pods. Inspect `FailedScheduling` events and node group configurations before adjusting the autoscaler.

## Node Pools and Scaling Limits

A node pool is a group of similarly configured nodes, typically partitioned by machine type, zone, architecture, or workload class. Each pool usually enforces minimum and maximum node limits. Cluster Autoscaler or a node autoscaler adjusts node counts within those bounds.

A cluster can have multiple pools:

| Node pool | Purpose | Example constraints |
|---|---|---|
| General | Standard APIs and workers | General CPU/memory, Linux. |
| Memory optimized | Caches or large data processing | High RAM, large memory requests. |
| GPU | Inference or ML batch jobs | GPU resources, compatible drivers and runtimes. |
| System | CoreDNS, metrics, and platform components | Prioritized availability and reserve capacity. |

Pool limits must factor in cloud quotas, CNI IP limits, subnets, Pod IP addresses, volume attachment limits, and bootstrap times. Regional or instance-type quotas can exhaust before a node pool hits `maxSize`.

To preserve scaling flexibility, avoid overly narrow node affinity constraints unless the workload genuinely needs them. Conversely, for GPUs or sensitive data, specialized placement constraints may be mandatory; ensure those corresponding node pools can expand.

## End-to-End Scale-Up: Example of an API Under Rising Load

Suppose an API runs 3 replicas, each requesting 500m CPU and 512 MiB memory. An HPA targeting 60% CPU scales up to 8 replicas as load climbs. The cluster currently has space for only 2 new Pods, leaving 3 Pods `Pending`.

Flow:

1. HPA updates the scale target to 8 replicas.
2. Deployment creates new Pods via its ReplicaSet controller.
3. Scheduler places some Pods on existing nodes; remaining Pods do not fit requests or constraints.
4. Cluster Autoscaler detects unschedulable Pods and evaluates node groups.
5. Autoscaler expands an eligible node pool within quota and `maxSize`.
6. New nodes finish bootstrapping, CNI/CSI initialization, and turn `Ready`.
7. Scheduler binds `Pending` Pods to the new nodes.
8. Pods pull images, mount volumes if needed, start up, and pass readiness.
9. Service/EndpointSlice adds Ready Pods to the backend set; traffic spreads across more replicas.

Total scaling duration includes metric detection, HPA sync period, Pod creation, unschedulable detection, VM/node provisioning, node bootstrapping, image pulls, and application startup. If response targets are only a few seconds, scaling nodes from scratch is too slow; keep reserve capacity or apply an appropriate overprovisioning strategy.

## Overprovisioning and Reserve Capacity

New nodes can take several minutes to provision and become ready. For workloads facing sudden bursts, maintaining idle buffer capacity allows new Pods to schedule immediately. Overprovisioning trades idle infrastructure cost for faster scale-up response.

Common approaches:

- Keep node pool minimums above average baseline needs.
- Run low-priority placeholder Pods requesting resources to hold space; when high-priority Pods arrive, the scheduler preempts the placeholder Pods.
- Dedicate a node pool for workloads with tight scale-response targets.
- Pre-scale node pools on a schedule ahead of known peaks if the platform supports it.

Overprovisioning with placeholder Pods requires careful design: placeholder Pods must carry low priority, generate zero application load, and avoid holding unexpected resources. Verify preemption behavior, PDBs, and scheduling for high-priority workloads, and factor reserve capacity into cost budgets.

## Workload Scale-Down and Node Pool Contraction

When load drops, HPA lowers replicas according to its stabilization window and scale-down policies. The Deployment controller removes Pods to match the desired count. This is a workload-level change; it does not mean nodes disappear right away.

After Pods shrink, some nodes may become underutilized. Cluster Autoscaler evaluates whether underutilized nodes can scale down safely by confirming their Pods can move elsewhere without breaking operational rules. Typical steps:

1. Identify underutilized nodes per autoscaler thresholds.
2. Verify Pods on the node can be scheduled on remaining nodes.
3. Cordon the node and request eviction for eligible Pods.
4. Wait for evictions to finish and confirm workload controllers can recreate Pods on remaining nodes; PDBs keep disruptions within budget.
5. Once drained per autoscaler policy, instruct the cloud provider to delete the node. Replacement Pods may continue starting after the old node is removed.

Node scale-down can be blocked by PDBs, local storage, unmanaged Pods without controllers, node affinity, topology, zonal PVCs, insufficient space on remaining nodes, or non-movable workloads. DaemonSet Pods are handled by special rules and usually do not block draining like ordinary Pods; exact behavior varies by autoscaler and platform settings.

### PDBs and Node Scale-Down

Cluster Autoscaler generally uses the Eviction API to respect PDBs while relocating Pods. If `disruptionsAllowed` is 0, a node cannot be removed. Overly strict PDBs prevent node pools from shrinking; overly permissive PDBs allow too many replicas to be disrupted at once.

PDBs do not directly block replica reductions triggered by HPA or operators editing scale targets. The Deployment controller deletes Pods to meet the new replica count without going through the Eviction API. Therefore, `minAvailable` does not limit HPA scale-down; use HPA `behavior` and application policies to throttle replica reductions.

### Local Storage and Non-Movable Pods

Pods using `emptyDir` can lose data when a node is terminated. Pods using local PersistentVolumes are bound to specific nodes and cannot migrate across nodes like network-backed volumes. Standalone Pods without a controller can also block node removal because nothing recreates them.

Before using local storage, decide whether data is expendable or must be backed up/migrated. For stateful workloads, follow proper decommission and volume-detachment procedures. Never delete a node purely for low utilization if its Pods lack a safe migration path.

## Coordinating HPA With Cluster Autoscaler

HPA and Cluster Autoscaler can form a coordinated chain without sharing the same target metric. HPA adds Pods; the scheduler detects capacity deficits; the node autoscaler adds nodes. To prevent oscillation:

- Set `minReplicas` high enough to handle baseline load and limit scale-up lag.
- Choose HPA metrics tied to real demand, not just CPU when dependencies are the bottleneck.
- Cap scale-up rates so too many Pods are not spawned at once.
- Set appropriate node pool min/max bounds and maintain quota headroom.
- Keep requests close to actual needs so the scheduler and autoscaler size capacity accurately.
- Set scale-down stabilization to avoid removing Pods after brief lulls.
- Factor node bootstrap and image pull durations into response targets.
- Monitor HPA, Pending Pods, node provisioning, and Pod readiness as one unified pipeline.

If HPA raises replicas but Cluster Autoscaler fails to add nodes, inspect Pod events, node group templates, max size, quotas, taints/affinity, and volume topology. If new nodes appear yet Pods stay Pending, check whether the new nodes match the Pods' requests and constraints.

## Autoscaling Stateful Workloads

Do not enable HPA by default on every StatefulSet. For databases, increasing replicas may spawn new members without joining replication groups, creating shards, rebalancing data, or updating quorum. Scaling down can delete the highest ordinal without cleanly decommissioning that member from the database.

Before scaling stateful workloads:

- Verify whether the database supports online member addition/removal.
- Use an operator or database tooling to bootstrap, join, and decommission members.
- Inspect per-ordinal PVC creation and storage topology.
- Ensure sufficient nodes exist in zones matching volume placement.
- Check quorum, replication lag, and data redundancy before reducing replicas.
- Do not let HPA automatically change replicas if the application architecture does not support safe horizontal scaling.

For queue or partitioned stream workloads, ensure consumer counts do not exceed useful partitions or downstream limits. Scaling past that point only leaves idle consumers and increases costs.

## Diagnosing Pending Pods When HPA Scales Up

Start by inspecting HPA and Pod state:

```bash
# Check HPA, current metrics, and desired replicas
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production

# Check Deployment replica counts
kubectl get deployment catalog-api -n production

# Check Pending Pods and assigned nodes
kubectl get pods -n production -o wide

# Check why the scheduler cannot place a Pod
kubectl describe pod <pending-pod> -n production
```

Inspect nodes and capacity:

```bash
kubectl get nodes
kubectl describe nodes
kubectl top nodes
kubectl top pods -n production
```

`kubectl top` requires Metrics Server or a compatible metrics source. Also inspect `Allocatable`, allocated requests, taints, labels, and node events. Low current usage does not prove a node has enough unreserved requests to schedule another Pod.

Inspect node pool/autoscaler logs and status from the cluster component or cloud provider console. Resource names and commands vary across Cluster Autoscaler, Karpenter, and managed Kubernetes services. Do not assume every platform exposes identical node pool APIs.

Common causes:

| Symptom | Causes to check |
|---|---|
| HPA reports `unknown` or missing metrics | Metrics Server, custom metrics adapter, permissions, or no metric data. |
| HPA raises replicas, Pods show `Insufficient cpu/memory` | Nodes exhausted allocatable requests; node pool has not scaled or hit limits. |
| Pods fail node affinity/selector | No matching node pool or wrong labels. |
| Pods have untolerated taints | Specialized node pool carries a taint the Pod lacks a toleration for. |
| Pods request GPU, no eligible node exists | GPU node group missing, out of quota, or wrong resource name. |
| PVC/volume zone mismatch | Storage topology restricts placement; requires nodes in the matching zone or different storage workflow. |
| New node created, stays NotReady | Bootstrap, CNI, kubelet, IAM/credentials, quotas, or provider failure. |
| HPA oscillates up and down | Noisy metrics, untuned stabilization/policies, or changing requests causing loops. |

## Diagnosing When Node Pools Fail to Shrink

When load has fallen yet nodes remain active, inspect:

```bash
# View Pod distribution across nodes
kubectl get pods -A -o wide

# View PDBs and disruption budgets
kubectl get pdb -A
kubectl describe pdb -n production <pdb-name>

# View nodes and scheduling status
kubectl get nodes
kubectl describe node <node-name>

# Inspect Pods using local/ephemeral storage and PVCs
kubectl get pods -A -o yaml
kubectl get pvc -A
```

Do not share full cluster YAML output if it may contain Secrets or sensitive data; extract only needed fields and redact before sharing reports.

Common causes include PDBs blocking eviction, Pods with local storage, unmanaged Pods, anti-affinity blocking relocation, insufficient request capacity on remaining nodes, zonal PVCs, system/DaemonSet Pod rules, or the autoscaler's cooldown period not yet elapsing. Address each underlying blocker or adjust maintenance plans rather than force-deleting nodes.

## Runbook for Coordinated Expansion and Contraction

### When Load Rises

1. Confirm metrics reflect real demand and dependencies can take extra traffic.
2. Check which replica count HPA computes and whether metrics are missing or noisy.
3. Inspect newly created Pods and `FailedScheduling` events.
4. If nodes are lacking, verify eligible node pools, quotas, max size, and topology.
5. Track new nodes from provisioning to `Ready`, then track Pods to `Ready`.
6. Verify Service endpoints, latency, error rates, and load on databases/caches.
7. If downstream saturates, cap concurrency or rates instead of continuing to scale the API.

### When Load Drops

1. Confirm load has stayed low steadily over an appropriate window.
2. Check HPA scale-down policies and minimum replica floors.
3. Let workload controllers reduce Pods per strategy; ensure in-flight requests drain cleanly.
4. Monitor node utilization and whether Pods can relocate to remaining nodes.
5. Check PDBs, local storage, PVC topology, and capacity before the autoscaler deletes nodes.
6. Confirm the node pool stays within its min size without impacting system workloads.
7. Watch latency, error rates, queue depth, and readiness to scale back up.

## Setting Targets and Cost Trade-Offs

Autoscaling balances response latency against cost. High minimum replicas keep capacity warm at higher baseline cost. Low minimum replicas save money, but scale-up latency can expose users to elevated response times. Node pool minimum sizes involve the same trade-off.

When planning capacity, account for:

- Baseline load, peak load, and load ramp speed.
- Time for HPA to detect metrics and create Pods.
- Time for the provider to provision, bootstrap, and join nodes.
- Image pull, startup, cache warm-up, and readiness durations.
- Reserve capacity to survive node/zone failures during scaling.
- Cost of idle nodes versus cost of high latency or service errors.
- Quotas, IP addresses, storage attachments, GPUs, and platform limits.

Do not optimize node utilization until every node runs nearly full. A cluster with zero headroom cannot absorb bursts or node failures even if average utilization looks efficient. Size headroom from SLOs and rehearse node or zone loss scenarios.

## Key Takeaways

HPA adjusts Pod counts from metrics; the scheduler places Pods using requests and constraints; Cluster Autoscaler or a node autoscaler adds nodes when Pods cannot schedule and a compatible pool exists. When load drops, HPA shrinks replicas while the node autoscaler removes nodes only when Pods can relocate and eviction, storage, topology, and capacity rules allow.

To coordinate smoothly, declare accurate requests, align metrics with true bottlenecks, limit scaling speeds, maintain headroom, design matching node pools, and check PDBs and storage before maintenance. For stateful workloads, replica scaling must pair with database membership and replication workflows. Monitor HPA, Pending Pods, node provisioning, Pod readiness, and dependencies together to pinpoint bottlenecks across the entire chain.
