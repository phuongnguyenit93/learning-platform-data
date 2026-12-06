# Placing Multiple Replicas and Distributing Across Nodes or Availability Zones

> **Chapter:** Availability and Disruptions
>
> **Scope:** Designing and operating Kubernetes workloads with multiple Pod replicas across nodes and availability zones. This lesson connects Deployments, the scheduler, Services/EndpointSlices, topology, PodDisruptionBudgets, autoscaling, storage, and observability to maintain desired state during maintenance or infrastructure failures.

## 1. Why can multiple replicas still suffer disruptions?

Suppose the **checkout-api** service has three Pods in the **Running** and **Ready** state. The Deployment reports available replicas matching the desired count. That alone does not prove the service is fault-tolerant:

- If all three Pods land on the same **node**, that node shutting down or losing connectivity takes out all three backends.
- If the three Pods run on three nodes within the same **availability zone**, a zone-level network or power outage can take out all backends.
- If Pods are spread across multiple zones but the **database, storage, DNS, ingress, or egress path** still shares a single point of failure, users can still face disruptions.
- If Pods are properly distributed but **remaining processing capacity** is insufficient when a zone is lost, latency and error rates still rise even while the Service has Ready endpoints.

**High availability (HA)** is not just a replica number. You must design simultaneously for: **replica count + independent failure domains + remaining capacity + traffic shifting mechanisms + dependency availability**.

### Looking Across Failure Domains

~~~mermaid
flowchart TD
    U["Users"] --> LB["Ingress / Gateway / Load Balancer"]
    LB --> S["Service checkout-api"]
    S --> A1["Zone A — Node A1 — Pod 1"]
    S --> A2["Zone A — Node A2 — Pod 2"]
    S --> B1["Zone B — Node B1 — Pod 3"]
    S --> B2["Zone B — Node B2 — Pod 4"]
    S --> C1["Zone C — Node C1 — Pod 5"]
    S --> C2["Zone C — Node C2 — Pod 6"]
    A1 --> DB[("Database / dependencies")]
    B1 --> DB
    C1 --> DB
~~~

The diagram illustrates **6 Pods across 3 zones, 2 Pods per zone**, each Pod on a different node. This placement goal requires a cluster with enough nodes, topology labels, scheduling permissions, and resources; simply setting **replicas: 6** does not produce this outcome automatically.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **node failure**, **zone failure**, planned maintenance, and dependency failures.
2. Size replica counts for **N−1 node/zone** fault tolerance and traffic demand.
3. Configure **topologySpreadConstraints**, **podAntiAffinity**, and related scheduling rules.
4. Coordinate **Deployment rolling updates**, **readiness**, **PodDisruptionBudgets (PDB)**, and autoscaling.
5. Verify distribution, investigate **Pending** Pods, handle zone loss, and confirm service SLI recovery.

## 2. Failure Domains and Conditions for True Independence

A **failure domain** is the scope within which a single failure can render multiple components unavailable simultaneously. Common failure domains include:

| Failure Domain | Incident Examples | Mitigation |
| --- | --- | --- |
| **Container/Pod** | Process crash, OOMKilled, Pod replacement | Multiple replicas, appropriate readiness/liveness probes, Deployment Pod recreation |
| **Node** | Host reboot, disk/node pressure, kubelet or NIC failure | Spread replicas across nodes, spare node headroom, scheduler and cluster autoscaler |
| **Rack / failure group** | Shared switch or power loss | Rack/failure-group topology labels if provided by the platform |
| **Availability zone** | Loss of connectivity or infrastructure services in a zone | Spread replicas across zones, cross-zone routing/ingress, and capacity in surviving zones |
| **Region** | Wide-scale outage within a region | Multi-region architecture with dedicated data, traffic failover, and operational procedures |
| **Shared dependency** | Primary DB, DNS, or egress gateway failure | Corresponding HA design for dependencies and network paths |

**Node** and **zone** are two distinct layers: three nodes in the same zone tolerate node failure better than one node, but cannot withstand losing the entire zone. A cluster with three zones but only **one truly schedulable node** per zone may also fail to accommodate a **maxSurge** rollout or desired replica count when a node is lost.

Standard node labels commonly used:

- **kubernetes.io/hostname**: distributes across hostnames/nodes by topology label.
- **topology.kubernetes.io/zone**: distributes across availability zones.
- **topology.kubernetes.io/region**: distributes across regions where infrastructure supports it.

These labels must **exist, be accurate, and be consistently managed**. Never apply fake zone labels to nodes that actually share the same failure domain just to let the scheduler place Pods.

### Desired State Differs from Actual Distribution

A Deployment maintains the desired replica count through ReplicaSets and controllers. The **scheduler decides where to place new Pods** based on current conditions, but it does not continuously move running Pods just because topology becomes unbalanced after a node or zone returns. Pods may remain skewed until the next Pod creation/replacement cycle or an intentional rebalancing operation.

Therefore, monitor all of the following:

- **Desired / updated / ready / available replicas** of the Deployment.
- **Ready Pods per node/zone**, including distribution after rollouts, failovers, scale-ups, or scale-downs.
- **User-facing SLIs**: success/error rates, latency, and completion of critical journeys.
- **Remaining capacity**: node allocatable resources, CPU/memory requests, HPA, cluster autoscaler, and overload thresholds.

## 3. Replica Distribution Strategies

Kubernetes provides two common mechanisms: **topology spread constraints** and **inter-Pod anti-affinity**. They share similar goals but express conditions differently.

| Mechanism | Meaning | Best When |
| --- | --- | --- |
| **topologySpreadConstraints** | Balances Pods matching a selector across topology domains (node/zone) within **maxSkew** | Spreading 6 replicas evenly across 3 zones or multiple nodes |
| **podAntiAffinity: preferred...** | Prefers placing away from Pods matching selector, but allows co-location if needed | Seeking spread while prioritizing schedulability |
| **podAntiAffinity: required...** | Never places a new Pod on a domain that already has a matching Pod | Strictly requiring **no co-location on the same node**, willing to accept Pending |
| **nodeAffinity / nodeSelector** | Selects eligible node groups by zone, node type, or hardware | Restricting where Pods are allowed to run |
| **taints / tolerations** | Repels/allows Pods on a group of nodes | Isolating dedicated nodes or managing drain/maintenance |

### 3.1. Topology Spread: Balancing by Count

Suppose a Deployment has six Pods and the cluster has **three eligible zones**. To keep the difference in Pod count between the fullest and emptiest zones at most one, configure:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout-api
~~~

**How to read the fields:**

- **topologyKey**: the node label defining a domain; every eligible node must carry the exact label.
- **labelSelector**: selects **the Pods counted in the balance calculation**; it must match the workload's own Pod labels. If the selector is wrong, the scheduler will not see the right counts.
- **maxSkew: 1**: caps the allowed difference in matching Pod counts across eligible domains according to scheduler calculation rules.
- **whenUnsatisfiable: DoNotSchedule**: refuses to place new Pods if placement violates the constraint.
- **whenUnsatisfiable: ScheduleAnyway**: still allows placement when balance cannot be met, while prioritizing placements that minimize skew.

With **6 Pods and 3 schedulable zones with sufficient capacity**, the natural target is **2–2–2**. If only two zones are currently eligible, do not assume the constraint automatically guarantees presence in the third zone. **Eligible domains**, taints, node affinity, node labels, and Kubernetes version all affect the calculation; always verify actual Pod placement.

When a minimum number of domains must be spanned, some Kubernetes versions support **minDomains** alongside **DoNotSchedule**. However, this can leave Pods **Pending during a zone outage** instead of recovering onto surviving zones. Use it only after deciding whether the priority is **maintaining minimum spread** or **fast recovery using spare capacity**.

### 3.2. Spreading Across Nodes with a Separate Constraint

You can add a second constraint using **kubernetes.io/hostname**:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout-api
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: checkout-api
~~~

Both constraints apply when the scheduler evaluates Pod placement. This example **keeps the zone constraint strict** while **preferring node-level spread**, still permitting multiple Pods on a node if needed to avoid capacity stalls. Do not advertise this configuration as guaranteeing a single Pod per node.

**Important note:** topology spread balances across **currently eligible** domains; it is not equivalent to "at most one Pod per node." If a cluster has only one eligible node, `maxSkew` alone cannot force Pods onto multiple nodes.

### 3.3. Pod Anti-Affinity: One Replica per Node

When business or operational rules forbid placing two replicas of the same service on one node, you can use hard anti-affinity:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: checkout-api
        topologyKey: kubernetes.io/hostname
~~~

This configuration requires that **a new Pod cannot be placed on a node already running a matching Pod**, within the scheduler's evaluation scope. Consequences:

- For **3 replicas**, at least **3 eligible nodes** (with enough CPU, memory, IPs, and volumes) are required.
- If HPA scales to **4 replicas** when only 3 matching nodes exist, the fourth Pod stays **Pending** until a new eligible node joins or configuration changes.
- During a rollout, creating a **surge Pod before deleting an old Pod** may require an extra temporary node. Forgetting surge capacity will stall the rollout.
- **IgnoredDuringExecution** means topology or label changes after a Pod is running do not cause the scheduler to evict or reshuffle existing Pods.

Hard anti-affinity by **zone** with multiple replicas is usually inappropriate if you want more than one Pod per zone: it restricts matching Pods to at most one per zone. Use topology spread to express a **2–2–2** distribution cleanly.

### Choosing Hard or Soft Constraints?

No single rule fits every system:

- **Hard constraints** fit when sharing a failure domain is an unacceptable risk and sufficient nodes, zones, and capacity exist. The trade-off is potential Pending Pods or stalled rollouts when infrastructure degrades.
- **Soft constraints** fit when continuing service on surviving nodes during emergencies is paramount, accepting temporary imbalance.
- Many systems combine **stricter zone spread** with **softer node spread**, or soft preferences paired with spare capacity. Always test node/zone loss scenarios to validate your choice.

## 4. Design Example: Six-Replica Deployment Across Three Zones

Suppose **checkout-api** needs to run across three zones A/B/C. The cluster has at least two eligible nodes per zone, nodes have accurate topology labels, and capacity is available for both Pods and rollouts.

The following configuration illustrates how **replicas**, **topologySpreadConstraints**, **RollingUpdate**, **readiness**, and **resource requests** work together:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
  labels:
    app: checkout-api
spec:
  replicas: 6
  minReadySeconds: 10
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 40
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: checkout-api
          image: registry.example.org/checkout-api:v1.2.3
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "300m"
              memory: "256Mi"
            limits:
              memory: "768Mi"
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**This is an illustrative configuration**, not a ready-to-apply manifest: the registry and probe paths are examples and must be replaced with tested images and real application health endpoints. Pin images by digest in production and apply through your organization's configuration management or GitOps workflow.

**Operational significance:**

- **replicas: 6** is the desired Pod count. If a Pod is lost, the ReplicaSet creates a replacement; whether an eligible node exists for it depends on the scheduler.
- **topologySpreadConstraints** works to balance Pods across zones and nodes. With three eligible zones, new Pods can be scheduled toward a **2–2–2** ratio.
- **maxSurge: 1** allows the Deployment to create one extra Pod during updates; **maxUnavailable: 1** allows up to one Pod missing from rollout availability calculations. This requires spare resources and does not automatically ensure sufficient throughput if another zone is also failing.
- **readinessProbe** controls whether a Pod is ready to serve via the Service; Running but unready Pods are normally excluded from traffic endpoints.
- **startupProbe** gives the application startup time before liveness/readiness take effect per probe rules; **livenessProbe** should only indicate conditions requiring a restart, avoiding mass restarts when a dependency briefly slows down.
- **minReadySeconds: 10** requires a new Pod to stay Ready long enough before the Deployment counts it as Available.
- **terminationGracePeriodSeconds** provides time for the process to handle SIGTERM and shut down cleanly. The application itself must drain connections, stop accepting new requests, and finish in-flight requests within the time limit.

You cannot treat **6 Pods** as **6 equal units of capacity** if Pods vary in configuration, load warmth, dependencies, or cross-zone latency. Measure safe throughput and reserve headroom through load testing.

## 5. Calculating Capacity When a Node or Entire Zone Disappears

For stateless workloads without local state, the required replica count is determined by **the load that must be served after a failure**, not just load while the cluster is healthy.

Suppose:

- The application must serve **600 requests/second** at target load.
- Each Pod has been tested and can steadily handle **100 requests/second** within acceptable latency/SLO limits.
- The cluster has **3 zones**, and the goal is to continue serving that load if **any single zone** is lost.

When one of three evenly balanced zones fails, roughly **2/3 of the replicas** remain.

~~~text
Minimum surviving active Pods = ceil(600 / 100) = 6
With 3 evenly distributed zones, losing 1 zone leaves 2/3 of total Pods
Expected pre-incident Pods >= ceil(6 / (2/3)) = 9
Target distribution = 3 Pods/zone, leaving 6 Pods if 1 zone is lost
~~~

This is a **simplified capacity model**: it holds only if Pods perform uniformly, traffic shifts cleanly to surviving zones, dependencies can handle the load, and headroom exists for side effects like retries, connection warm-up, or cache misses.

| Configuration | Normal | One Zone Lost | Against 600 RPS Target Load |
| --- | --- | --- | --- |
| **3 Pods / 3 zones** | 1–1–1 | 2 Pods left | Only ~200 RPS; insufficient |
| **6 Pods / 3 zones** | 2–2–2 | 4 Pods left | Only ~400 RPS; insufficient |
| **9 Pods / 3 zones** | 3–3–3 | 6 Pods left | Theoretically meets 600 RPS at tested ceiling |
| **12 Pods / 3 zones** | 4–4–4 | 8 Pods left | Provides extra headroom if each Pod handles 100 RPS |

In practice, include a safety margin because 600 RPS right at the tested ceiling of six Pods leaves little room for variance. Also check whether **nodes in the two surviving zones have enough CPU, memory, Pod IPs, ENIs, volumes, and quotas** for replacement Pods. If capacity only increases after Cluster Autoscaler provisions nodes, scale-up time may exceed your recovery threshold.

### Two Types of Capacity to Separate

1. **Immediate serving capacity:** **already-Ready** Pods in surviving zones capable of handling traffic without waiting for new Pods.
2. **Recovery capacity:** the scheduler's ability to place additional Pods on existing nodes or after a node autoscaler adds nodes; this incurs image pull, startup, readiness, and warm-up time.

A reliable zone-fault-tolerance plan must define clear **RTO/SLO** targets: is a brief degradation during autoscaling acceptable, or must user requests stay fully served immediately after failure?

## 6. PodDisruptionBudget and Availability During Maintenance

**PodDisruptionBudget (PDB)** sets a budget for **voluntary disruptions** respected by the **Eviction API**, such as standard node drains. A PDB prevents concurrent maintenance from removing too many healthy replicas. It **does not** create new Pods, replace requests/limits, guarantee topology, or stop every kind of disruption.

Example for a six-replica **checkout-api** Deployment requiring at least five healthy Pods during controlled evictions:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: shop
spec:
  minAvailable: 5
  selector:
    matchLabels:
      app: checkout-api
~~~

With **6 healthy Pods** counted by the PDB as meeting criteria, the budget typically allows **1 eviction** at that moment. After an eviction, maintenance may need to wait for the replacement Pod to become Ready before continuing. If one healthy Pod is already missing, allowed evictions may be 0 and drain will block.

**Limitations to remember:**

- A PDB **does not prevent unexpected node death**, zone loss, hardware failures, or network partitions; those are **involuntary disruptions**.
- A PDB **is not the mechanism controlling unavailable limits during a Deployment rolling update**. Deployments have their own rollout policies; scaling down or directly deleting Pods may not be blocked by a PDB the way the Eviction API is.
- An overly strict PDB can prevent **drains or the cluster autoscaler from freeing nodes**, especially alongside hard anti-affinity and tight capacity.
- A PDB does not guarantee the remaining five Pods sit on **five nodes** or **multiple zones**; topology must be configured separately.
- Verify the selector so the PDB does not match the wrong workload or zero Pods. The PDB must target **the exact replica group**.

You can use **maxUnavailable** instead of **minAvailable** depending on policy. Avoid percentage-based PDBs without checking rounding behavior on small-replica workloads; confirm the actual **disruptionsAllowed**.

~~~bash
kubectl -n shop get poddisruptionbudgets
kubectl -n shop describe poddisruptionbudget checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
~~~

**Node maintenance:** drain real nodes only when authorized and after identifying all affected workloads. A drain command can impact multiple applications and be blocked by PDBs; never treat a drain as a harmless test in production.

## 7. Rolling Updates, Readiness, and Traffic Shifting on Pod Loss

Properly distributed replicas can still suffer disruptions if new Pods receive traffic too early or old Pods are terminated before finishing in-flight requests.

### Lifecycle Sequence to Watch

~~~mermaid
flowchart LR
    A["Deployment creates new Pod"] --> B["Scheduler selects node/zone"]
    B --> C["Kubelet pulls image and starts container"]
    C --> D["Startup / readiness probe passes"]
    D --> E["EndpointSlice receives endpoint status"]
    E --> F["Service / LB can send traffic to Ready Pod"]
    F --> G["Old Pod begins termination"]
    G --> H["Endpoint marked as terminating"]
    H --> I["Application drains and exits before grace period"]
~~~

In practice, propagation delays exist between readiness/termination changes and routing/proxy components updating endpoint lists. Existing connections also depend on HTTP keep-alive, WebSocket, gRPC, ingress, or service mesh behavior. Therefore:

- **Readiness** should reflect real request-serving ability, keeping traffic away until warm-up finishes.
- **Liveness** should not depend directly on every external dependency; a brief downstream slowdown can trigger cascading restarts.
- **Startup probes** help when applications have long cold starts.
- **Graceful shutdown** should stop accepting new requests, complete in-flight work, and respect a realistic shutdown timeout.
- **RollingUpdate** needs suitable maxSurge/maxUnavailable values and capacity so new Pods can actually schedule.
- Monitor **available replicas** and SLIs throughout rollouts; a Kubernetes-successful rollout does not prove the service meets latency/SLO targets.

When a **node dies suddenly**, Kubernetes cannot ask applications on that node to close connections cleanly. Clients need timeouts, bounded retries, circuit breakers, and proper **idempotency**. Unbounded retries can trigger a **retry storm** and overload surviving Pods.

### Role of Service and EndpointSlice

When a Pod becomes unready or terminates, endpoint conditions change. Services and proxies use endpoint data to route traffic along the specific datapath. Inspect:

~~~bash
kubectl -n shop get svc checkout-api -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout-api -o yaml
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop rollout status deployment/checkout-api
~~~

If Service DNS resolves but no Ready endpoints exist, client errors may appear as 503, connection refused, or timeouts depending on ingress, proxies, and the CNI. Gather evidence from **EndpointSlices** and observability before blaming DNS or networking.

## 8. Autoscaling and Recovery During Zone Loss

**Horizontal Pod Autoscaler (HPA)** adjusts replica counts based on metrics; **Cluster Autoscaler** or an equivalent node autoscaler adds nodes when Pods cannot be scheduled and node group configurations allow it.

This combination is helpful but does not automatically guarantee HA:

| Component | What It Helps With | What It Cannot Solve Alone |
| --- | --- | --- |
| **HPA** | Increases replicas when load/metrics exceed target | Cannot guarantee node/zone space; cannot fix broken dependencies |
| **Node autoscaler** | Adds nodes to place Pending Pods within node group limits | Cannot guarantee meeting RTO; surviving zones may lack quota/IPs/node groups |
| **Topology spread** | Guides scheduler to balance new Pods across nodes/zones | Cannot immediately move running Pods to rebalance |
| **Pod anti-affinity** | Prevents co-locating replicas in the same failure domain per selector | Can cause HPA-added Pods to go Pending despite spare CPU on existing nodes |
| **PDB** | Limits voluntary evictions through compatible APIs | Cannot prevent node/zone loss or directly add replicas |
| **Readiness + Service** | Directs traffic only to Pods evaluated as ready | Cannot guarantee throughput or dependency distribution |

### Zone Outage Scenario

With six replicas distributed **2–2–2**:

1. Zone B goes down; the two Pods in that zone stop processing requests.
2. Services/Gateways must remove unreachable endpoints within an acceptable time; timeouts may occur during detection.
3. The Deployment observes unavailable Pods and reconciles as the controller allows; **replacement may wait on detection/eviction timers for Pods on unreachable nodes**.
4. The scheduler evaluates surviving eligible nodes and zones. If capacity is lacking or spread constraints are too strict, new Pods stay **Pending**.
5. A node autoscaler can add nodes in surviving zones if node groups, quotas, and topology support it.
6. Even once two replacement Pods are created, time is still needed for image pulls, startup, readiness, cache warming, and traffic balancing.

If the SLO requires **no noticeable degradation** during a zone outage, serving capacity must be pre-provisioned in **the remaining zones before an incident**. Relying solely on HPA reacting after zone loss is rarely enough.

### Zone Recovery Does Not Immediately Rebalance Pods

After Zone B returns, the Deployment does not automatically move running Pods out of Zones A and C just to restore a 2–2–2 split. Verify actual placement and plan **rebalancing** via controlled rollouts or managed tooling. Watch out for interactions with PDBs, resource requests, maxSurge, and scheduling policies when rebalancing.

## 9. Conditions That Cause Distribution Policies to Fail

### 9.1. Unexpected Node Labels and Zones

~~~bash
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl get nodes --show-labels
kubectl get nodes -o wide
~~~

Cross-check nodes and labels against actual infrastructure layout. If a node group lacks **topology.kubernetes.io/zone**, it may not participate in spread calculations as intended. Nodes can also be **NotReady**, **cordoned**, carry a **NoSchedule taint**, or lack **allocatable** resources; check all of those conditions.

### 9.2. Requests/Limits and Quotas

The scheduler primarily evaluates **requests**, not just instantaneous CPU/memory usage. A Pod requesting 2 CPU may sit Pending even when dashboards show low CPU utilization, because nodes have no remaining **unallocated requested CPU** or hit other constraints.

~~~bash
kubectl -n shop describe pod PENDING_POD
kubectl describe node NODE_NAME
kubectl -n shop get resourcequota,limitrange
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

A **FailedScheduling** event can point to insufficient CPU/memory, unsatisfied topology spread, affinity mismatches, untolerated taints, Pod IP limits, PVCs, or quotas. A common failure after scaling up is **hard anti-affinity demanding an extra node** when the node group cannot scale further.

### 9.3. Volumes and Stateful Workload Scheduling

The examples above focus on stateless workloads. For Pods using a **PersistentVolume (PV)**, volume topology can pin a Pod to a single zone:

- Many cloud block volumes are **zonal**; the PV has node affinity/topology tied to that zone.
- A PVC using **ReadWriteOnce** does not inherently allow multiple Pods across multiple nodes to mount the same volume.
- **StorageClass volumeBindingMode: WaitForFirstConsumer** helps provision volumes matching initial scheduling decisions, but it does not replicate data across zones.
- **StatefulSets** provide stable identities and per-replica volumes; database/queue availability and quorum still rely on application-level replication, failover, and consistency mechanisms.

Three database Pods across three zones are not enough if data resides on a single volume in one zone. Storage HA design must account for **RPO/RTO, quorum, backups, and tested failovers**.

### 9.4. Centralized Ingress, DNS, and Dependencies

Pods may be well distributed yet still rely on:

- An ingress/gateway running in only one node or zone.
- A NAT/egress gateway or proxy concentrated in a single zone.
- A primary database or external API endpoint lacking redundancy.
- Inter-zone network paths with high latency or restrictive NetworkPolicies.
- DNS/Service discovery failures when many clients retry simultaneously.

Analyze the **end-to-end request path** and shared dependencies. If the application communicates heavily across zones, evaluate **latency, cross-zone traffic costs, and routing behavior during zone loss**. Same-zone locality optimizations must never break failover paths to healthy zones.

## 10. Troubleshooting and Inspection Workflow for Replica Distribution

### First Check: How Many Replicas Exist and Where Are They?

~~~bash
kubectl -n shop get deployment checkout-api -o wide
kubectl -n shop get replicaset -l app=checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl -n shop get pdb
kubectl -n shop get hpa
~~~

Combine the **NODE** column from `get pods` with each node's **ZONE** label to build the true placement table:

| Zone | Nodes | Ready Pods | Non-Ready Pods | Remaining Allocatable Resources |
| --- | --- | ---: | ---: | --- |
| zone-a | node-a1, node-a2 | 2 | 0 | CPU/memory/IP |
| zone-b | node-b1, node-b2 | 2 | 0 | CPU/memory/IP |
| zone-c | node-c1, node-c2 | 2 | 0 | CPU/memory/IP |

This is an **illustrative target table**, not automatic output from the commands above. Also track Pods per node if node-level fault tolerance is required, since two Pods in the same zone could still share one node.

### When Pods Are Pending or Rollouts Stall

~~~bash
kubectl -n shop describe deployment checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop describe pod PENDING_POD
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get pdb checkout-api -o yaml
~~~

**Read events before acting.** Possible causes:

| Signal | Hypothesis to Verify | Remediation |
| --- | --- | --- |
| FailedScheduling due to topology spread | No valid node/zone can satisfy maxSkew | Inspect zone labels, eligible nodes, capacity; consider soft vs. hard constraints per goals |
| Pod anti-affinity conflict | Candidate nodes already host a matching Pod | Add nodes or relax constraints in a controlled manner |
| Insufficient cpu/memory | Requests exceed schedulable resources | Adjust node pool capacity or right-size resource requests |
| Untolerated taint | Nodes have capacity, but Pods are not permitted | Check node pools, tolerations, and isolation intent |
| PVC node affinity conflict | Volume is attached or bound in another zone | Analyze PV/PVC, StorageClass, and data migration options |
| Rollout has non-Ready new Pods | Startup, readiness, dependency, image pull, or app bug | Inspect Pod status, logs, events, and probes; do not just add replicas |
| Drain blocked by PDB | Insufficient healthy Pods to permit eviction | Wait for recovery or increase capacity; do not force-delete without impact analysis |

### When a Node or Zone Fails

1. Confirm **service impact** via error rate, p95/p99 latency, throughput, synthetic probes, and transaction completion rates.
2. Verify **Node Ready/NotReady**, Ready Pods, and active Service endpoints.
3. Determine **how many replicas were lost per failure domain** and current load on surviving zones.
4. Distinguish between **capacity shortfall**, **unsatisfied constraints**, **node eviction timers**, **failing readiness**, and **lost dependencies**.
5. Apply approved mitigations: add capacity in surviving zones, targeted scheduling policy adjustments, dependency recovery, or rolling back faulty changes.
6. Monitor until SLIs stabilize; once the zone recovers, plan rebalancing if placement remains skewed.

**Do not** mass force-delete Pods on unreachable nodes before understanding split-brain risks and stateful workload behavior. For data-writing applications, two processes could simultaneously believe they hold ownership if fencing or quorum is improperly handled.

## 11. Lab Practice: Controlled Distribution and Disruption

**Prerequisites:** a dedicated lab namespace with permissions to create Deployments, Services, and PDBs; a cluster with **at least three eligible nodes** to test hard anti-affinity. To observe true multi-zone behavior, the cluster must have nodes across **at least two or three physical zones** with reliable labels. Do not fake zone labels and treat that as testing zone fault tolerance.

### Part A — Initialize Deployment and PDB

Create an isolated namespace:

~~~bash
kubectl create namespace ha-lab
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
~~~

Save the manifest as **ha-web.yml** on your practice machine:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ha-web
  namespace: ha-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: ha-web
  template:
    metadata:
      labels:
        app: ha-web
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: ha-web
              topologyKey: kubernetes.io/hostname
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: ha-web
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: ha-web
  namespace: ha-lab
spec:
  selector:
    app: ha-web
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: ha-web
  namespace: ha-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: ha-web
~~~

**Lab design rationale:**

- Hard anti-affinity ensures two **ha-web** Pods are not scheduled onto the same hostname/node under normal scheduler behavior.
- **ScheduleAnyway** topology spread prefers zone distribution without leaving Pods Pending solely due to zone imbalance.
- **maxSurge: 1** can stall a new rollout when exactly three nodes exist under hard anti-affinity. This illustrates the trade-off between rollout flexibility and node constraints.
- **PDB minAvailable: 2** protects voluntary evictions via compatible APIs; it does not block direct Pod deletion.
- Image **nginx:stable-alpine** is for lab use; production requires pinned, tested versions/digests. The cluster must be able to pull the image; if blocked, substitute an equivalent internal image.

Apply and observe:

~~~bash
kubectl apply -f ha-web.yml
kubectl -n ha-lab rollout status deployment/ha-web
kubectl -n ha-lab get pods -o wide --show-labels
kubectl -n ha-lab get deployment,svc,pdb
kubectl get nodes -L topology.kubernetes.io/zone
~~~

If three Pods do not become Ready or stay Pending, read events and verify whether the cluster actually has at least three eligible nodes. Do not relax constraints before recording the cause.

### Part B — Verify Distribution and Availability

Build a **Pod → node → zone** mapping table from the two `get` commands. Answer:

1. Are the three Pods running on three distinct nodes?
2. If three zones exist, are Pods placed one per zone? If not, how do zone labels, capacity, and soft preference explain it?
3. If one Pod is lost, do the remaining two Pods have enough capacity for expected traffic? Do not rely on Ready status alone.
4. What **disruptionsAllowed** value does the PDB report when all Pods are healthy?

To simulate a **Pod crash** in the lab namespace, delete **one Deployment-managed Pod**:

~~~bash
kubectl -n ha-lab get pods -l app=ha-web
kubectl -n ha-lab delete pod HA_WEB_POD_NAME
kubectl -n ha-lab get pods -o wide -w
~~~

Replace **HA_WEB_POD_NAME** with an actual Pod name. Run this only inside **ha-lab** under your control. This is a **direct Pod deletion**, not a full node/zone failure simulation, and **is not blocked by the PDB the way the Eviction API is**. Expect the ReplicaSet to recreate the Pod on an eligible node; whether the replacement becomes Ready immediately depends on capacity, image availability, probes, and anti-affinity.

### Part C — Test Scaling Beyond Capacity

Only in the lab cluster, try scaling to **4 replicas** if there are exactly three eligible nodes:

~~~bash
kubectl -n ha-lab scale deployment/ha-web --replicas=4
kubectl -n ha-lab get pods -o wide
kubectl -n ha-lab get events --sort-by=.lastTimestamp
~~~

**Expectation with only three eligible nodes:** the fourth Pod may stay Pending due to hard anti-affinity; this is protective constraint enforcement, not a scheduler bug. If a fourth eligible node exists or an autoscaler adds one, the Pod can schedule normally.

Restore the desired replica count:

~~~bash
kubectl -n ha-lab scale deployment/ha-web --replicas=3
kubectl -n ha-lab rollout status deployment/ha-web
kubectl -n ha-lab get pods -o wide
~~~

**Do not run `kubectl drain` or `cordon` on nodes serving other workloads** just for a lab exercise. To rehearse real node/zone outages, use a dedicated staging cluster with a clear rollback plan in coordination with the infrastructure team. Scaling replicas in a lab does not prove the cluster can survive zone loss.

### Part D — Report Results

| Test | Required Evidence | Valid Conclusions |
| --- | --- | --- |
| Three Ready replicas | Deployment, Pod status | Controller maintains Pod count; does not prove zone-loss tolerance |
| Pod → node → zone | Pod placement and node labels | Degree of spread across failure domains |
| PDB minAvailable=2 | PDB status and disruptionsAllowed | Voluntary eviction budget at the time of observation |
| Delete one lab Pod | Old Pod terminates, new Pod created and Ready | Reconciliation works; not equivalent to node failure |
| Scale to four replicas | Pod placement or FailedScheduling | Impact of anti-affinity and capacity |
| Restore three replicas | Deployment Ready, no unexpected Pending Pods | Return to desired state |

Clean up **only if the `ha-lab` namespace was created solely for this exercise and holds no other resources to retain**:

~~~bash
kubectl delete namespace ha-lab
~~~

## 12. Case Study: Rollout Succeeds, Yet Zone Loss Causes Disruption

A team deploys **checkout-api** with **6 replicas**, HPA max 12, evenly split at 2 Pods per zone. Operations considers this zone-fault-tolerant. After Zone B fails, users experience HTTP 503 errors and sharp p99 latency spikes for several minutes.

**Observations:**

- The Deployment retains 4 Ready Pods in Zones A and C, but that only handles about 2/3 of peak load.
- Ingress shifts traffic to healthy endpoints after update propagation delays; some in-flight requests time out during the transition.
- HPA requests additional Pods, but nodes in Zones A and C are nearly out of **allocatable CPU**; new Pods stay Pending.
- The node autoscaler takes extra time to provision nodes, and new Pods must pull images, start up, and warm up.
- A read-replica database was located in Zone B, increasing dependency latency for the remaining Pods.

**Analysis and Remediation:**

1. Read checkout SLIs and the timeline to quantify real impact, not just Pod NotReady duration.
2. Recalculate capacity using the **N−1 zone** model: 6 total Pods are insufficient if peak traffic requires 6 surviving Pods after zone loss.
3. Add **ready-to-serve headroom** or reduce per-request resource cost, and verify node/IP/quota limits in Zones A and C.
4. Review topology spread, readiness, endpoint failover timing, and client retry behavior.
5. Redesign database HA to ensure surviving zones retain quorum/data replicas and accessible network paths.
6. Re-rehearse in an isolated environment under representative load, measuring **recovery time** and verifying SLO compliance.

Lesson: **replica count and placement address only part of availability**. The ultimate goal is for users to complete workflows at acceptable quality even when an entire failure domain disappears.

## 13. Common Mistakes and Acceptance Checklist

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Increasing replicas without checking Pod placement | All Pods may land on the same node or zone | Verify real placement and configure topology rules |
| Assuming maxSkew always guarantees a minimum zone count | Scheduler may see fewer eligible domains | Verify labels, capacity, conditions, and use minDomains when appropriate |
| Using hard zone anti-affinity with multiple Pods per zone | Pods stay Pending despite cluster headroom | Use topology spread when balancing counts |
| Ignoring maxSurge resource needs | Rollouts fail to schedule new Pods | Reserve capacity for rolling updates and anti-affinity |
| Treating PDB as protection against sudden node loss | Pods still drop when nodes/zones fail | Design replicas, distribution, and capacity for involuntary disruptions |
| Setting an overly strict PDB | Drains and autoscalers get stuck | Calculate disruptionsAllowed and replacement schedulability |
| Maintaining Ready Pod count without sufficient throughput | Latency and 5xx spike when a zone fails | Load test and size N−1 capacity against SLOs |
| Relying solely on HPA after zone loss | Scale-up time may exceed RTO | Pre-provision headroom; verify node autoscaler and warm-up times |
| Assuming zone return automatically rebalances Pods | Pods remain skewed in surviving zones | Inspect placement and run planned rebalancing |
| Distributing Pods while DB/ingress remains a single point of failure | Service still loses availability | Analyze dependencies and end-to-end failover |
| Inaccurate probes or non-graceful shutdown | Requests fail during rollouts or evictions | Configure probes, readiness, termination, and proper client retries |
| Testing by deleting one Pod and claiming full zone HA | Fails to reproduce node/network/zone loss | Rehearse realistic infrastructure scenarios in an isolated cluster |

**Pre-production readiness checklist:**

- **SLO and failure domains:** know whether you must survive Pod, node, or zone loss; define RTO/SLO targets and peak load.
- **Replicas and capacity:** surviving Pods after losing the largest domain handle throughput; headroom exists for rollouts, scaling, and warm-up.
- **Topology:** nodes carry trustworthy zone/hostname labels; scheduler spreads Pods per constraints; no unexpected Pending Pods.
- **Disruption control:** PDBs match maintenance needs, rollouts use sensible maxSurge/maxUnavailable, and drain procedures are documented.
- **Traffic:** readiness, Service/EndpointSlices, ingress/gateway, graceful shutdown, and retries are tested against real faults.
- **Dependencies:** DNS, storage, databases, queues, egress, and network paths do not undermine fault-tolerance goals.
- **Observability:** dashboards show SLIs, replicas by node/zone, Pending Pods, rollouts, HPA, node capacity, events, and alerts linked to runbooks.
- **Rehearsals:** verified evidence exists for Pod loss, rollouts, node unavailability, and zone-outage scenarios in appropriate environments.
- **Safe operations:** manifests are managed declaratively as desired state, changes undergo review/rollback planning, and team ownership is clear.

Distributing multiple replicas in Kubernetes is a **necessary foundation for availability, but it must be validated at the right failure domain**. By combining node/zone spread, post-failure load capacity, readiness, PDBs, rollout strategies, and dependency HA, operations teams minimize disruption blast radius and recover workloads safely.
