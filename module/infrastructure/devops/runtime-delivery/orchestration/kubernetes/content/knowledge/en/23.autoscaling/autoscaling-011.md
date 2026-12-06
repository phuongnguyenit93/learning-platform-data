# Impact of Scheduling Constraints, Volumes, and PDBs When Scaling Down Nodes

## Learning Objectives

Scaling down nodes in Kubernetes is not as simple as finding a lightly utilized machine and turning it off. A nearly idle node **still cannot be safely removed** if Pods running on it cannot move to surviving nodes, data lives on node-pinned storage, or a **PodDisruptionBudget (PDB)** forbids voluntary disruption. Conversely, a Pod may pass PDB eviction checks yet **fail to reschedule** due to insufficient resources, wrong availability zones, node affinity, taints, or volume limits.

This topic belongs to the **Autoscaling** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, connecting Pods, Deployments, StatefulSets, Services, scheduling, and persistent storage to safe node scale-down operations. It focuses on **why a node fails to scale down**, how to tell distinct blockers apart, and how to verify a node can genuinely be removed without sacrificing availability or data.

After this lesson, you will be able to:

1. Distinguish **replica scaling** via HPA from **node scaling** via Cluster Autoscaler (CA), Karpenter, or equivalent autoscalers.
2. Describe the scale-down lifecycle: candidate selection → movability check → disruption/eviction → rescheduling → volume detach/attach → provider node termination.
3. Explain why low CPU/memory requests, low utilization, or `Ready` node status do not prove a node can be deleted.
4. Distinguish **hard** vs. **soft** constraints: `nodeSelector`, node affinity, pod affinity/anti-affinity, `topologySpreadConstraints`, taints/tolerations, topology/zones, resource requests, and node pool bounds.
5. Predict how PVCs/PVs, local PVs, PV `nodeAffinity`, `ReadWriteOnce`, `ReadWriteOncePod`, `WaitForFirstConsumer`, CSI attach/detach, and Multi-Attach affect node consolidation.
6. Read PDB fields—specifically `minAvailable`, `maxUnavailable`, `disruptionsAllowed`, `currentHealthy`, `desiredHealthy`, and eviction semantics.
7. Separate **PDB permitting eviction** from **scheduler ability to place replacement Pods**; both are required and neither substitutes for the other.
8. Analyze additional factors including DaemonSets, static Pods, system Pods, `emptyDir`/`hostPath`, priorities, Pod annotations, termination grace periods, node-provisioner disruption budgets, and cloud capacity.
9. Run a scoped kind lab observing a PDB blocking drain, then in an isolated environment watch a replacement Pod stay Pending due to anti-affinity—**without deleting nodes or touching production data**.
10. Build pre-maintenance/scale-down checklists, investigate `scaleDownUnneeded`/`NotTriggerScaleDown`, and define rollback/uncordon steps.

**Scope and safety:** Replace command placeholders for context, namespace, and node names with real values. Never run `kubectl drain`, `kubectl delete node`, edit PDBs, or shrink node groups on production clusters just to test a hypothesis. The hands-on lab uses a **completely private kind cluster** owned by you containing zero sensitive data. This lesson does not assume a single CA/Karpenter release or cloud provider; always verify exact behavior against your installed controller and provider version.

## 1. Node Scale-Down Is a Rescheduling Problem, Not Just Resource Accounting

### 1.1. Classic Scenario

A cluster runs three worker nodes:

```text
Node A: 75% CPU requests, multiple Pods
Node B: 15% CPU requests, running api-1 and db-0
Node C: 45% CPU requests, running api-0 and api-2

Goal: remove Node B to save cost.
```

Looking solely at 15% CPU, Node B looks like an easy candidate. However:

- `db-0` may rely on a **local PV pinned to Node B**, unable to move while retaining the same data.
- `api-1` may enforce **hard pod anti-affinity** preventing co-location with `api-0`/`api-2` on Node C.
- The API's PDB may demand **every replica healthy**, leaving `disruptionsAllowed=0`.
- Nodes A/C may lack spare **CPU/memory requests**, max Pod slots, ephemeral storage, or topology room.
- The node controller/provisioner may be halted by its own **disruption budget** or workload protection policy.

Right conclusion: **low resource usage never guarantees a node can scale down**. Predict exactly what happens to **every movable Pod** and data dependency before acting.

### 1.2. Three Conditions Must Hold Simultaneously

```mermaid
flowchart TD
    N["Candidate node for scale-down"] --> A{"Are Pods permitted<br/>to disrupt/evict?"}
    A -->|"No: PDB, policy..."| X["Cannot safely scale down"]
    A -->|"Yes"| B{"Is there eligible placement<br/>matching constraints?"}
    B -->|"No: affinity, resources..."| X
    B -->|"Yes"| C{"Can volumes and data<br/>move safely?"}
    C -->|"No: local PV, attach..."| X
    C -->|"Yes"| D["Prerequisites for drain/<br/>consolidation satisfied"]
    D --> E["Still verify controller policy,<br/>timing, provider, and health"]
```

**All three prerequisites are necessary**, yet even together do not force immediate cloud VM deletion. Autoscalers also check cluster stability windows, replacement feasibility, node pool floors, disruption budgets, and provider capacity/pricing.

### 1.3. "Can Evict" Differs from "Can Replace"

Suppose an API runs two healthy Pods with PDB `minAvailable: 1`. Evicting one Pod is valid because one Ready Pod remains. Yet if the replacement Pod specifies `requiredDuringSchedulingIgnoredDuringExecution` anti-affinity against co-locating with the surviving replica—while all other eligible nodes are cordoned or removed—**the new Pod stays Pending**. A PDB authorizes disrupting a Pod; it **creates no capacity** and never relaxes scheduler rules.

The reverse also happens: a cluster has plenty of idle nodes, yet `disruptionsAllowed=0` causes the Eviction API to reject voluntary evictions.

### 1.4. The "Bottleneck Gate" Checklist

```text
         PDB: eviction allowed?             →  YES / NO
         Scheduler: valid placement exists? →  YES / NO
         Storage: attach/mount feasible?    →  YES / NO
         Controller: disruption permitted?  →  YES / NO
         Provider: node delete/replace ok?  →  YES / NO

Safe scale-down requires every mandatory gate to pass,
followed by watching eviction, rescheduling, volumes, and app health.
```

## 2. HPA, VPA, and Node Autoscaling Solve Separate Problems

### 2.1. Horizontal Pod Autoscaler (HPA)

HPA adjusts `replicas` on scale-capable workloads (such as Deployments) using CPU/memory utilization or custom/external metrics when supported. As load drops, HPA scales Pods down.

**HPA never deletes Nodes directly.** Fewer replicas leave nodes empty or lighter, **creating an opportunity** for a node autoscaler to consider removal. Yet PDBs, storage, and scheduling rules can still pin those nodes.

### 2.2. Vertical Pod Autoscaler (VPA)

VPA recommends or adjusts container CPU/memory requests/limits per mode and release. Changing requests can:

- Allow more Pods to pack onto one node.
- Prevent Pods from fitting existing nodes as requests grow.
- Trigger Pod restarts/evictions or in-place resizes depending on cluster/VPA support.

**Never treat VPA as a direct node-removal tool.** On stateful workloads, any disruptive update mode must account for PDBs, volume attachments, and data safety.

### 2.3. Cluster Autoscaler and Provisioners Like Karpenter

**Cluster Autoscaler (CA)** generally manages predefined node groups / managed instance groups: expanding groups when Pending Pods fail resource checks, and shrinking groups after simulating whether Pods on an underutilized candidate node fit elsewhere alongside disruption/exclusion rules.

**Karpenter**, where supported, uses `NodePool`/`NodeClaim` objects plus consolidation, drift, expiration, and disruption-budget policies to create and replace nodes—still respecting Pod placement, PDBs, disruption safety, and storage topology. **Candidate selection and flags differ from CA**; never apply CA runbooks verbatim to Karpenter.

Some platforms run proprietary autoscalers, GKE Autopilot, managed AKS/EKS node automation, or cloud-native components. This lesson covers **core principles** without assuming identical flags, thresholds, or mechanics everywhere.

### 2.4. Controller Comparison Table

| Controller | What It Adjusts | Typical Signals | Role in Node Scale-Down |
|---|---|---|---|
| HPA | Pod replica counts | Workload metrics | May free Pod slots; never deletes Nodes |
| VPA | Requests/limits or recommendations | Historical resource usage | Changes Pod packing fit and Pod update triggers |
| CA | Node count per node group | Unschedulable Pods, utilization, simulation, policy | Evaluates whether node's Pods can relocate safely |
| Karpenter or equivalent | `NodeClaims`/nodes | Requirements, provisioning, consolidation/disruption | Replaces/deletes nodes per own models and budgets |
| Scheduler | Target node per Pod | Constraints, scoring, capacity | Decides whether replacement Pods actually fit |
| PDB controller + Eviction API | Disruption allowance | Healthy/desired replicas, policy | Can reject voluntary evictions |
| CSI / storage controllers | Volume bind/attach/publish | PVCs/PVs, topology, drivers | Governs whether data can attach on another Node |

### 2.5. Actual CPU Usage Differs from Scheduling Requests

The scheduler evaluates **requests**, not instantaneous CPU usage, when placing Pods. CA likewise relies heavily on **resource requests and scheduling simulation** when weighing node removals alongside utilization thresholds.

Example:

```text
Node A allocatable CPU: 2000m
Pod X request:          1000m
Pod X actual usage:      100m
Pod Y request:           500m
Pod Y actual usage:       50m

Total requests:         1500m (75% of allocatable)
Total actual usage:      150m (7.5% of allocatable)
```

Glancing at 7.5% actual CPU and declaring the node trivial to remove is **wrong**. Running Pods still **hold 1500m of requests** for scheduling guarantees. Conversely, slashing requests too low causes oversubscribed packing, throttling, OOMs, and failures under load.

Never lower requests recklessly just to speed up CA scale-down; base sizing on load tests and SLOs.

## 3. Lifecycle of a Node Scale-Down

Conceptual flow:

```mermaid
flowchart TB
    S["Node running normally"] --> O["Autoscaler observes cluster"]
    O --> U["Node flagged as candidate<br/>after policy/delay/threshold"]
    U --> SIM["Simulate moving Pods<br/>and checking constraints"]
    SIM --> Q{"Any blocker present?"}
    Q -->|"Yes"| KEEP["Keep Node, log reason/event/metric"]
    Q -->|"No"| COR["Cordon/mark disruption<br/>per controller"]
    COR --> EVICT["Evict eligible Pods<br/>respecting PDBs"]
    EVICT --> REPL["Controller spawns replacement Pods"]
    REPL --> SCHED["Scheduler places replacements"]
    SCHED --> VOL["CSI detach/attach/mount if needed"]
    VOL --> HEALTH["Ready, service traffic, app health"]
    HEALTH --> DELETE["Provider terminates/releases Node"]
```

**Exact ordering varies across controllers.** Some provisioners launch a replacement node first, drain before deprovisioning, or reclaim `NodeClaims` differently; in proactive replacement flows, the new node arrives before the old node exits. Always consult version-specific docs.

### 3.1. Candidate Evaluation Phase

A node may be skipped because:

- It has not remained unneeded/underutilized long enough.
- The node group / node pool hit its minimum size floor.
- An immovable Pod exists, or a PDB blocks eviction.
- System/critical Pods, local storage, or protective annotations exist per controller policy.
- No surviving node fits displaced Pods, or cloud capacity prevents launching replacements.
- The node is undergoing changes, unregistered, `NotReady`, or governed by provider policies.
- Node pool disruption budgets, concurrency caps, or active maintenance block it.

**There is no universal "delete below 20% CPU" rule across all clusters.** Thresholds and flags vary by autoscaler implementation and release.

### 3.2. Drain Phase and the Eviction API

`kubectl drain` explicitly cordons a node (`SchedulingDisabled`) and submits evictions/deletions per flags. Autoscalers usually run **internal draining workflows**, though eviction and PDB mechanics explain why voluntary disruptions pause.

The `policy` Eviction API checks matching PDBs before approving eviction. If budget is exhausted, the request fails and retries later.

**Cordoning does not move running Pods**; it blocks new normal scheduling onto that node. **Draining does not guarantee replacement Pods become Ready elsewhere.** Nor does a successful `kubectl drain` terminate a cloud VM automatically.

### 3.3. Rescheduling and SLO Protection Phase

Once a Pod is evicted:

1. Deployment/ReplicaSet/StatefulSet notices missing replicas and spawns replacements where applicable.
2. Scheduler searches for a node matching requests, labels, taints, affinity, topology, and volume rules.
3. Storage controllers/CSI prepare volumes if PVCs are mounted.
4. Containers start, pass readiness probes, and Service/EndpointSlices update asynchronously.
5. Long-lived connections may need draining/retries; Kubernetes alone gives zero automatic zero-drop guarantees.

A node can **exit the cluster** before replacement Pods reach Ready if budgets permit and controller drains do not wait on full app warm-up. Verify client-side availability and SLOs directly.

### 3.4. Automated Consolidation vs. Manual Drain Differ

Running `kubectl drain` on a test cluster verifies **the Eviction API / PDB path**, not every CA or Karpenter check. CA may reject a node during simulation or local-storage checks **before** ever calling drain; Karpenter enforces `NodePool` disruption budgets **on top of** PDBs. Always inspect your live controller.

## 4. Hard and Soft Scheduling Constraints When Evacuating Nodes

The scheduler evaluates Pod constraints **at placement time**. Packing Pods from a candidate node onto remaining nodes is a multi-dimensional scheduling problem, not simple CPU/RAM addition.

### 4.1. `nodeSelector`: Restricts Placement to Labeled Nodes

```yaml
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: storage
```

The Pod runs strictly on nodes labeled `workload-tier=storage`. If the node slated for removal is the **only** node carrying that label, no eligible destination exists regardless of idle space elsewhere.

**Failure pattern:** A workload still targets `nodepool=legacy`. The team wants to drain the whole legacy pool without updating placement rules or adding matching labels to replacement pools.

**Remediation:** Audit why the selector exists (hardware, licensing, compliance, architecture, data locality). If safe to change, update node labels/Pod scheduling through reviewed PRs and verify on target pools before shrinking old capacity. **Never strip Pod selectors or slap arbitrary labels onto production nodes** just to let the autoscaler delete faster.

### 4.2. Required Node Affinity

Example restricting Pods to specific hardware tiers:

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: node.kubernetes.io/instance-type
                operator: In
                values:
                  - example.large
```

`example.large` is a synthetic placeholder instance label, not a real cloud SKU. This is a **hard constraint**: if zero matching nodes exist, replacement Pods stay Pending.

`IgnoredDuringExecution` means editing node labels underneath a running Pod **does not auto-evict it**. Yet **once the Pod is replaced**, the scheduler re-evaluates required affinity—so breakage often surfaces only during drains or rollouts.

### 4.3. Preferred Node Affinity

```yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: workload-tier
                operator: In
                values: ["compute"]
```

This is a **preference**, not a requirement. When `compute` nodes fill up, the scheduler can fall back to other nodes satisfying hard rules. Preferred rules accommodate scale-down more gracefully while sacrificing guaranteed placement or optimal instance pricing.

**Never downgrade `required` to `preferred`** where licensing, compliance, data locality, or security boundaries require strict isolation.

### 4.4. Pod Affinity and Anti-Affinity

Example separating two replicas across nodes:

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: payments-api
        topologyKey: kubernetes.io/hostname
```

If two workers host two replicas and you remove one worker, one replica remains on the survivor. **Hard anti-affinity forbids co-locating the replacement Pod** with no second hostname available.

That block is often **intentional fault isolation**, not a "scheduler bug." Sustaining two replicas under hard hostname anti-affinity mandates **at least two eligible placement domains**. Removing one node without replacing it breaks HA design.

Relaxing to `preferred` lets both replicas co-locate under space pressure, forfeiting single-node fault tolerance. Treat that choice as an SLO trade-off, not pure cost cutting.

### 4.5. Pod Affinity Can Pin a Node Too

Suppose a Pod must co-locate on the same hostname as a helper service:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: local-agent
      topologyKey: kubernetes.io/hostname
```

If only one node runs `local-agent`, dependent Pods cannot move elsewhere while that anchor stays pinned. Inspect **anchor Pods and group dependencies**, not single Pods in isolation.

### 4.6. Node Labels and Anti-Affinity Are Not Access Controls

Authorized users/controllers can modify labels, so labels alone do not guarantee strong isolation. To dedicate nodes strictly to sensitive workloads, combine:

- RBAC/admission controls over Pod specs and Node labels.
- Taints and tolerations rejecting unauthorized Pods.
- Node affinity **requiring** placement onto dedicated pools.
- Topology/zone boundaries and data-exposure reviews.

Remember a toleration alone **never forces a Pod onto a tainted node**; it merely permits placement there.

## 5. Taints, Topology Spread, and Eligible Domains

### 5.1. Taints and Tolerations in Node Consolidation

Inspecting a node:

```bash
kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>
```

May reveal under Taints:

```text
dedicated=analytics:NoSchedule
```

Pods lacking a matching toleration cannot land there—leaving a node with 8 free CPUs ineligible as an evacuation target for unrelated workloads.

Conversely, adding a toleration **allows** placement on tainted nodes without **requiring** it. Pair tolerations with node affinity/selectors if strict targeting is desired.

### 5.2. `NoSchedule` vs. `NoExecute`

| Effect | Core Behavior | Scale-Down Relevance |
|---|---|---|
| `NoSchedule` | Blocks new Pods without matching tolerations | Restricts replacement targets |
| `PreferNoSchedule` | Scheduler tries avoiding the node softly | Influences choices without hard-blocking |
| `NoExecute` | Also evicts already-running Pods lacking tolerations | Can cause disruptions outside planned scale-down |

Cordoning sets `spec.unschedulable: true`. While `cordon` also blocks normal scheduling onto that node, it differs internally from admin-applied taints.

### 5.3. `topologySpreadConstraints`

Example spreading an API across hostnames:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: payments-api
```

`whenUnsatisfiable: DoNotSchedule` enforces a hard constraint. Removing a node can leave replacements unschedulable if remaining **eligible domains** violate `maxSkew` or minimum domain rules.

**Never judge feasibility solely from replica count**: check eligible topology domains, Pod labels, nodeAffinity/taint filtering, and release-specific fields like `minDomains`, `nodeAffinityPolicy`, and `nodeTaintsPolicy`.

### 5.4. `ScheduleAnyway` Is Best-Effort, Not Guaranteed Balance

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: payments-api
```

With `ScheduleAnyway`, the scheduler **prefers** balanced placement without rejecting Pods on skew violations. After scale-down, replacements can land in a single surviving zone—**trading away zone redundancy**.

If SLOs mandate three-zone HA, switching `DoNotSchedule` to `ScheduleAnyway` merely to shrink nodes violates reliability expectations.

### 5.5. `minDomains` and Shrinking Domain Counts

On clusters supporting `minDomains`, teams can mandate a minimum number of eligible domains alongside `DoNotSchedule`. If too few eligible domains remain, skew math follows explicit rules (where global minimum may count as 0). Replacements can stall Pending whenever an autoscaler proposes deleting the **last node in a topology domain**.

Always check:

1. Is `topologyKey` hostname, zone, or rack?
2. How many eligible nodes/domains exist right now?
3. Does `labelSelector` match the intended replicas?
4. Do `nodeAffinity` or taints filter domains out?
5. Is the requirement strict fault tolerance or soft balancing?

### 5.6. Hard Constraints Are Often Worth Keeping

If compliance or SLAs require keeping replicas across two availability zones, the scheduler blocking consolidation into one zone **protects uptime**. Dropping hard rules just to save one VM invites full-service outages during zone failures—weigh node cost against incident cost honestly.

## 6. Resource Requests and Node Attributes That Block Fit

Beyond affinity and topology, the scheduler checks:

- CPU, memory, and extended resource **requests**.
- Node/CNI max-Pod and IP slot limits.
- Ephemeral-storage requests/allocatable limits where enforced.
- Node architecture, OS, and `RuntimeClass` compatibility.
- GPUs, RDMA, hugepages, device plugins, and hardware accelerators.
- `hostPort` collisions, CSI volume attach ceilings, and CSI topology.
- Node conditions, taints, and enabled scheduler plugins.

### 6.1. CPU Fits While Memory Fails

```text
Node A allocatable:
  4 vCPU, 8 GiB RAM

Existing Pods on Node A:
  CPU requests = 2 vCPU
  Memory requests = 7 GiB

Pod evacuating from Node B:
  CPU request = 500m
  Memory request = 2 GiB
```

Node A shows 2 vCPUs free, yet only 1 GiB memory remains unallocated—**failing to fit the 2 GiB Pod**. Removing Node B is unsafe unless another node fits.

### 6.2. `kube-system`/DaemonSets and Hidden Overhead

Node `Allocatable` sits below physical hardware capacity due to kube/system reservations and eviction thresholds. DaemonSets (CNI, log shippers, security agents) also consume requests and Pod slots on every node.

Back-of-the-envelope math summing only app Deployments **misses DaemonSets and system Pods**. Inspect true node accounting directly:

```bash
kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide --field-selector spec.nodeName=<NODE_NAME>
```

### 6.3. Should You Expect CA to Launch a Replacement Node Automatically?

CA primarily **scales up when Pending Unschedulable Pods satisfy scale-up conditions**. It does not necessarily launch a fresh node merely to retire an older node whose Pods are already running cleanly, especially if node group rules prevent it or no Pending demand exists.

Provisioners supporting consolidation-with-replacement (like Karpenter) may swap nodes proactively per policy—**never assume CA works the same way**. If HA requires extra zones or hostnames, preserve existing nodes or provision replacement headroom intentionally.

## 7. PodDisruptionBudget (PDB): Budgeting Voluntary Disruptions

PDBs live in `policy/v1` and declare **how many Pods in a selected group must remain healthy during voluntary disruptions submitted via the Eviction API**. PDBs neither guide scheduler node selection nor spawn replacement Pods.

### 7.1. Distinguishing Disruption Types

| Event | Type | How Much Does a PDB Protect? |
|---|---|---|
| `kubectl drain` via Eviction API | Voluntary | Evictions checked against PDB |
| Autoscaler scale-down using Eviction API | Voluntary | Must respect PDB alongside other policies |
| Controlled Node maintenance draining cleanly | Voluntary | PDB acts as one guardrail |
| Direct API Pod deletion (`kubectl delete pod`) | Usually user/script action | **Direct deletes bypass PDB eviction checks**—do not rely on PDBs to block them |
| Deployment rollout replacing Pods | Controller-managed update | PDB does not pace rollouts; Deployment strategy governs it |
| Node power/network loss, hardware failure | Involuntary | PDBs **never prevent hardware failures** |
| OOMKill, process crash, kubelet restart | Involuntary / in-Pod fault | PDBs do not keep broken processes alive |
| HPA reducing Deployment replicas | Scaling operation | PDBs do not veto normal HPA replica reductions |

**A PDB is neither a Pod firewall nor an absolute guarantee of "N Running Pods forever."** It coordinates **voluntary disruptions** alongside readiness probes, scheduler headroom, workload controllers, and resilient apps.

### 7.2. `minAvailable` Manifest

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Meaning: during voluntary eviction, preserve at least **2 healthy Pods** matching the selector, compared against controller expectations.

Prerequisites:

- PDB resides in the **same namespace** as target Pods.
- `selector` accurately matches target Pod labels.
- Pods must be Ready to count toward `currentHealthy` under PDB semantics.
- A parent controller (ReplicaSet/Deployment/StatefulSet) defines expected replica counts.

This PDB **neither pins specific nodes nor enforces zone placement**. With 2 healthy Pods and `minAvailable: 2`, evicting a healthy Pod gets blocked.

### 7.3. `maxUnavailable` Manifest

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: orders
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: orders-api
```

For a Deployment with valid desired replicas, `maxUnavailable: 1` permits at most one unhealthy Pod under voluntary disruption at evaluation time. **Never set both `minAvailable` and `maxUnavailable` in one PDB**; pick whichever matches your intent.

`maxUnavailable` pairs naturally with controller-owned workloads exposing expected replicas (e.g., Deployments/StatefulSets). Avoid mechanically applying it to bare unowned Pods where `minAvailable` can behave more predictably.

### 7.4. Integers vs. Percentages

PDBs accept percentages:

```yaml
minAvailable: 80%
```

or:

```yaml
maxUnavailable: 25%
```

When rounding percentages, **Kubernetes rounds up**. For 3 expected replicas:

- `minAvailable: 80%` → `ceil(2.4) = 3` healthy Pods required → zero healthy Pods can be voluntarily evicted while only 3 exist.
- `maxUnavailable: 25%` → `ceil(0.75) = 1` unavailable Pod permitted—exceeding strict 25% on small replica counts.

**Small replica counts turn percentages into step functions.** Never guess 80% or 25%; test exact rounding against real `minReplicas`/`maxReplicas` across HPA swings.

### 7.5. Reading PDB Status

```bash
kubectl --context <APPROVED_CONTEXT> -n orders \
  get pdb orders-api-pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n orders \
  describe pdb orders-api-pdb

kubectl --context <APPROVED_CONTEXT> -n orders \
  get pdb orders-api-pdb \
  -o custom-columns=NAME:.metadata.name,ALLOWED:.status.disruptionsAllowed,HEALTHY:.status.currentHealthy,DESIRED:.status.desiredHealthy,EXPECTED:.status.expectedPods
```

Key status fields:

| Field | Meaning |
|---|---|
| `status.currentHealthy` | Matching Pods currently counted healthy |
| `status.desiredHealthy` | Minimum healthy Pods demanded by `minAvailable`/`maxUnavailable` |
| `status.expectedPods` | Total expected Pods per controller model |
| `status.disruptionsAllowed` | Voluntary evictions permitted at that snapshot |
| `status.conditions` | Controller budget status/conditions |
| `status.disruptedPods` | Pods recently granted eviction during processing |

**PDB status updates asynchronously**, never instantaneously. Eviction requests verify fresh state, and concurrent evictions decrement remaining allowance. Never treat `ALLOWED=1` in one `kubectl get` output as a permanent license to delete arbitrary Pods.

### 7.6. Budget Calculation Examples

Assuming a Deployment with 3 expected replicas, all Ready:

| PDB | Expected | Current Healthy | Desired Healthy | Typical Disruptions Allowed |
|---|---:|---:|---:|---:|
| `minAvailable: 3` | 3 | 3 | 3 | 0 |
| `minAvailable: 2` | 3 | 3 | 2 | 1 |
| `minAvailable: 1` | 3 | 3 | 1 | 2 |
| `minAvailable: 80%` | 3 | 3 | 3 | 0 |
| `maxUnavailable: 1` | 3 | 3 | 2 | 1 |
| `maxUnavailable: 25%` | 3 | 3 | 2 | 1 |

These figures assume **steady state** with no terminating Pods, overlapping PDBs, unready Pods, rollouts, or status lag. Always verify against live API state in your cluster.

### 7.7. When Readiness Drops, Budget Collapses to Zero

Suppose Deployment expects 3 Pods with PDB `minAvailable: 2`:

```text
All Ready:     currentHealthy=3, desiredHealthy=2 → allowed ~ 1
One NotReady:  currentHealthy=2, desiredHealthy=2 → allowed ~ 0
Two NotReady:  currentHealthy=1, desiredHealthy=2 → allowed = 0
```

**Node A holding just one Ready Pod may still block drains** if sibling Pods elsewhere became NotReady. Fix failing readiness, dependencies, or stalled rollouts instead of raising drain timeouts forever.

### 7.8. PDB Selectors Are High-Risk

Under `policy/v1`, **an empty selector `{}` can match every Pod in the namespace** (differing from legacy beta behavior). Missing or sloppy selectors either leave apps unprotected or accidentally lock the entire namespace.

Dangerous if unintended:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: too-broad-pdb
  namespace: orders
spec:
  minAvailable: 1
  selector: {}
```

Never apply this in shared namespaces. Overbroad selectors merge unrelated workloads into one shared eviction pool.

Always write explicit `matchLabels`, keep labels consistent across rollouts, and review every selector edit.

## 8. How Long Can PDBs Block Node Drains?

### 8.1. PDB Equals Replica Count

A Deployment runs 2 Ready replicas with:

```yaml
spec:
  minAvailable: 2
```

Evicting even one healthy Pod drops healthy count to 1, **violating the PDB**. The node stays pinned—not from resource shortage, but because **availability rules forbid disruption**.

That design makes sense if zero capacity loss is permitted. Yet if node consolidation is expected, add **spare headroom replicas** or schedule maintenance windows rather than demanding 100% healthy Pods while expecting automatic node deletion.

### 8.2. PDB `minAvailable` Exceeds Replica Count

Suppose `replicas: 2` while `minAvailable: 3`. The PDB demands 3 healthy Pods when only 2 exist. Healthy evictions will **never get budget** in steady state.

Report such mismatches to workload owners—commonly caused by HPA lowering `minReplicas`, edits to Deployment specs, or copying production PDBs into smaller environments.

### 8.3. Single Replica with Strict Protection

```yaml
spec:
  minAvailable: 1
```

With one Ready Pod, voluntary evictions stay blocked to preserve that single Pod. Yet this **never makes the service HA**: a node crash still takes the app down. Strict single-Pod PDBs block routine maintenance and consolidation while leaving involuntary outages unresolved.

To achieve real maintenance availability, add replicas, spread across nodes/zones, design for failover, and test readiness and sessions.

### 8.4. PDB `unhealthyPodEvictionPolicy`

Pods stuck `NotReady` can stall node drains indefinitely. `unhealthyPodEvictionPolicy` configures how PDBs treat unhealthy Pods in supported versions:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: example-pdb
  namespace: orders
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: orders-api
```

`AlwaysAllow` permits evicting eligible **unhealthy** Pods even when healthy budget is tight, preventing stuck broken Pods from blocking drains forever. The default `IfHealthyBudget` stays conservative toward unhealthy Pods.

**Do not misread `AlwaysAllow` as ignoring PDBs for every Pod.** Healthy Pods remain protected by the budget. Check exact `policy/v1` version behavior, ensure NotReady Pods do not hold critical work or locks, and test in staging first.

### 8.5. PDBs Do Not Block Direct Deletions Like Evictions

`kubectl delete pod ...` invokes direct deletion rather than `pods/eviction`. That deletes Pods even at `disruptionsAllowed=0`, **bypassing availability guardrails**.

Never run `kubectl delete pod --force --grace-period=0` to sneak past a PDB during stalled scale-down. On StatefulSets/databases with RWO PVCs, force-deletion risks **dual writers** if an unreachable node keeps writing.

### 8.6. PDBs Do Not Govern Deployment Rollouts Like Drains

Deployments use `strategy.rollingUpdate.maxUnavailable` and `maxSurge` to pace updates. PDBs regulate Eviction-API **voluntary disruptions**, never replacing Deployment rollout strategies.

Note that an ongoing rollout dropping Pod readiness also drops PDB allowance to 0, blocking **concurrent** drains. Avoid running major node consolidations concurrently with critical workload rollouts unless coordinated.

### 8.7. Overlapping PDBs

If multiple PDBs in a namespace match the same Pod, the Eviction API rejects evictions when multiple conflicting budgets apply. **Never stack a namespace-wide PDB on top of per-Deployment PDBs assuming budgets merge smartly.**

When troubleshooting:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pdb -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide
```

Compare selectors and owners, eliminating unintended overlaps via review rather than blindly deleting active production PDBs.

### 8.8. PDBs Count Readiness, Not Mere `Running` Status

A `Running` Pod failing readiness probes is **not counted healthy**. When `disruptionsAllowed=0` due to unready Pods:

1. Check Deployment/StatefulSet desired vs. available replicas.
2. Check readiness/liveness probes, startup, and backend dependencies.
3. Inspect stalled rollouts, image pulls, OOMs, DNS/networking, and CSI errors.
4. Drain only once healthy counts and SLOs recover.

Never crank up drain timeouts while automation loops endlessly printing `"Cannot evict pod as it would violate the pod's disruption budget"`.

## 9. HPA, PDBs, and Fluctuating Replica Counts

### 9.1. HPA Scale-Down Can Tightly Lock Percentage PDBs

Suppose a PDB sets `minAvailable: 80%`:

```text
HPA desired replicas = 10:
  desiredHealthy ≈ 8
  Up to 2 Pods can be evicted if all 10 are Ready

HPA desired replicas = 3:
  desiredHealthy = ceil(2.4) = 3
  With 3 Ready, disruptionsAllowed = 0
```

During quiet hours, HPA scaling Pods down causes the PDB to **forbid evicting even one Pod**, stopping the node autoscaler from shrinking nodes accordingly. That is expected interaction between two independent policies—neither HPA nor CA is broken.

### 9.2. Percentage `maxUnavailable` Rounding Surprises

With `maxUnavailable: 25%`:

```text
4 expected replicas → ceil(1.00) = 1 unavailable
3 expected replicas → ceil(0.75) = 1 unavailable
2 expected replicas → ceil(0.50) = 1 unavailable
1 expected replica  → ceil(0.25) = 1 unavailable
```

At 1 replica, allowing 1 unavailable Pod **leaves zero healthy endpoints** despite saying "25%." Evaluate SLOs and **ceiling rounding** across all replica counts rather than assuming percentages always preserve one Pod.

### 9.3. HPA Scale-Up Does Not Clear Constraints

If HPA climbs from 3 to 6 Pods under hard hostname anti-affinity on a 3-worker cluster, the extra 3 Pods sit Pending. Node autoscalers can add nodes if eligible pools and quotas allow, still bounded by labels, zones, GPUs, and cloud stock.

When HPA shrinks again, extra nodes become candidates—still filtered by PDBs, data locality, and disruption rules.

### 9.4. Test Disruption Budgets at `minReplicas`

Checklist:

| Question | Why It Matters |
|---|---|
| What is `HPA.minReplicas`? | Governs minimum budget during quiet traffic |
| What is `HPA.maxReplicas`? | Bounds peak placement and cost |
| Does the PDB use integers or percentages? | Rounding shifts steeply at small replica counts |
| Is hard anti-affinity/spread active? | Dictates minimum node/zone floor |
| Per-Pod PVCs or shared? | Governs detach/attach migration limits |
| Can the app lose one replica briefly? | Determines viable `maxUnavailable` |
| Do load balancers drain and clients retry? | PDBs alone never ensure zero HTTP errors |

### 9.5. Scale-Down Savings vs. Fault Tolerance Is a Deliberate Trade-Off

Requiring **each replica in a distinct availability zone** imposes a higher **minimum node floor** than co-locating replicas freely. If teams want deeper autoscaler savings, agree explicitly on acceptable fault tolerance instead of quietly weakening PDBs or topology constraints.

## 10. Volumes and PVCs: Why Data Pins Nodes in Place

Unlike stateless Pods rebuilt cleanly from container images, stateful Pods must reconnect to **persistent state**. Kubernetes does not magically teleport disks across hardware or cloud zones just because the scheduler wants a different node.

### 10.1. Four Storage Layers

```text
Pod / StatefulSet
   |
   +-- PVC (capacity claim and access mode)
           |
           +-- PV (bound volume and topology)
                   |
                   +-- CSI / cloud / local storage backend
```

- **PVC:** workload's namespace-scoped storage claim.
- **PV:** provisioned volume carrying access modes, capacity, `nodeAffinity`, and reclaim policies.
- **`StorageClass`:** defines provisioning, binding mode, topology, and expansion rules.
- **CSI driver/backend:** executes attach, stage, mount, publish, and detach calls.

Node autoscalers spot PVCs, yet **never assume any PVC can mount onto any node**. Always check **PV topology + driver capabilities + app recovery + Pod scheduling**.

### 10.2. Local PVs Pin Data to a Specific Node

Example local PV (illustrative only—**do not apply**):

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: example-local-data
spec:
  capacity:
    storage: 20Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: example-local
  local:
    path: /var/local/example-data
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - example-worker-a
```

This **simulated snippet** points strictly to `example-worker-a`. Deleting that node without migrating data first leaves replacement Pods unable to access existing state on Node B.

**Local PVs differ from network disks:** they bind topologically to a single node. Removing the node requires **application- or storage-level data migration/replication**, not extra replicas or Pod deletes.

### 10.3. `hostPath` Is Also Immobile

`hostPath` mounts a host filesystem directory into a Pod. If rescheduled onto Node B, the same path points to **an unrelated or empty directory**.

Never store critical data on `hostPath` expecting Cluster Autoscaler to relocate it. Security-wise, `hostPath` also exposes node filesystems—enforce strict Pod Security admission controls.

### 10.4. `emptyDir` and Ephemeral State

`emptyDir` lives strictly for the Pod's lifecycle on that Node; evicting the Pod **destroys `emptyDir` contents**. Suitable for rebuildable caches/scratch files, unsuitable for uncheckpointed durable work.

Example:

```yaml
volumes:
  - name: cache
    emptyDir:
      sizeLimit: 2Gi
```

In CA, Pods mounting local storage are handled per controller flags, volume types, and protective annotations varying by version. Karpenter and other autoscalers follow distinct rules. Treat `emptyDir` neither as an automatic hard blocker nor universally safe to wipe—**business logic must tolerate losing caches/scratch**, and controller policy must allow disruption.

### 10.5. RWO Does Not Mean "Pinned Forever to the Old Node"

A **`ReadWriteOnce` (RWO)** PVC generally restricts read-write mounting to **one Node** at a time, yet network/cloud block disks can **detach from the old Node and attach to a new Node** within matching topology/zones.

Thus **RWO alone does not block all node scale-down**. Prerequisites:

1. Old writer Pod stops cleanly and releases the disk.
2. Volume unmounts, unpublishes, and detaches properly.
3. Destination node sits in an eligible zone/topology.
4. CSI controller and node plugin attach/publish without error.
5. Application starts, recovers cleanly, and keeps consistent state.

Failure at any step leaves replacements stuck `Pending` or `ContainerCreating` even though the PVC stays `Bound`.

### 10.6. RWO vs. RWOP vs. RWX

| Access Mode | Core Meaning | Node Scale-Down Relevance |
|---|---|---|
| `ReadWriteOnce` | Single-Node read-write per backend; multiple Pods on same Node may share | Requires detach/attach when switching Nodes; not a single-Pod lock |
| `ReadWriteOncePod` | Single-Pod exclusivity in supported CSI/Kubernetes versions | Protects per-Pod writer exclusivity; relocation still needs CSI/zone match |
| `ReadWriteMany` | Multi-Node concurrent read-write if backend supports | More flexible scheduling, yet app still requires concurrency safety |
| `ReadOnlyMany` | Multi-Node concurrent read-only if supported | Fits shared read-only assets; unsuitable for writers |

**Never equate "RWX = safe for arbitrary multi-writer databases."** Shared filesystems and block devices still require app-level locking, transactions, or fencing.

### 10.7. Multi-Attach and Unreachable Nodes

Moving an RWO database Pod from Node A to Node B while the storage backend still tracks the disk attached at A triggers CSI errors:

```text
Multi-Attach error for volume ...
```

A perilous case: Node A loses Kubernetes control-plane connectivity while **app processes on Node A keep writing**. Forcing a detach and attaching to B causes split-brain corruption depending on storage fencing.

**Never "fix" Multi-Attach with force Pod deletion, force detaches, or deleting `VolumeAttachment` objects recklessly.** Confirm the old writer halted and execute proper backend fencing per storage-team runbooks.

### 10.8. PV `nodeAffinity` and Availability Zones

Cloud zonal disks carry explicit zone bindings. Suppose:

```text
Node A: zone-a  (Pod db-0, PV db-data in zone-a)
Node B: zone-b  (spare CPU)
Node C: zone-b  (spare CPU)
```

If Node A is the sole node in `zone-a` and the PV requires `zone-a`, **`db-0` cannot relocate to B or C** despite plenty of CPU and PDB budget. Keep/provision a compatible node in `zone-a` or execute an approved **storage/data migration**.

Never hack PV `nodeAffinity` pretending a zonal disk spans multiple zones. Affinity reflects **physical storage topology**, not configurable policy.

### 10.9. `WaitForFirstConsumer` Never Rebinds an Already-Bound PV

A `StorageClass` using:

```yaml
volumeBindingMode: WaitForFirstConsumer
```

delays initial provisioning/binding until a Pod schedules, aligning volume topology cleanly on creation. That helps **new PVCs**—once Bound to a disk in `zone-a`, evicting the Pod **never recreates the old disk in `zone-b`**.

During scale-down, evaluate **actual existing Bound PVs**, never assuming WFFC grants cross-zone mobility later.

### 10.10. CSI Attach Limits and New Nodes

Cloud VMs cap maximum concurrently attached volumes per node. Scheduler and CSI node allocatable volume counts can block placing multiple stateful Pods onto one node even when CPU/RAM sit wide open.

Failure symptoms:

- Scheduler rejects placements due to max volume count.
- CSI controller reports attach/quota failures.
- Node stage/publish fails mounting devices.
- Volume attaches cleanly while filesystem checks or DB recovery stall readiness.

Never inflate driver attach caps artificially. Select instances with adequate volume slots or spread stateful Pods cleanly.

## 11. Stateless Apps, StatefulSets, and Data Safety During Consolidation

### 11.1. Stateless Deployments Move Easier, Yet Still Have PDBs

A frontend Deployment with no PVCs, small requests, no hard affinity, proper readiness, and multiple replicas relocates easily. Even so:

- PDBs can still block eviction.
- Anti-affinity or topology spread can block replacements.
- Graceful shutdown remains vital for HTTP/gRPC/WebSockets.
- HPA scale-in can shrink percentage PDB budgets to 0.
- Clients may see transient blips while EndpointSlices/LBs converge.

**"Stateless" does not mean "delete any Pod anytime with zero effect."**

### 11.2. StatefulSets Preserve Ordinal Identity and PVCs

StatefulSets assign deterministic Pod names (`db-0`, `db-1`), DNS identities, and dedicated PVCs via `volumeClaimTemplates`. Evicting `db-1` recreates `db-1` elsewhere while **reclaiming that exact ordinal's PVC**.

Template excerpt:

```yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      storageClassName: example-zone-csi
      accessModes:
        - ReadWriteOnce
      volumeMode: Filesystem
      resources:
        requests:
          storage: 20Gi
```

Placeholder `StorageClass` for illustration. With 3 replicas, PVCs become `data-db-0`, `data-db-1`, `data-db-2`. **Rebuilding `db-1` never teleports its PVC to another zone.**

### 11.3. Database PDBs Do Not Replace Consensus Quorum

A 3-member database needing a majority of 2 for writes might set PDB `minAvailable: 2` to prevent draining two healthy members together. Yet:

- Kubernetes `Ready` status may not accurately mirror database quorum/leader health.
- Unplanned node/zone failures ignore PDBs completely.
- RWO Multi-Attach or zonal locks delay member recovery.
- Network partitions or replication lag can break quorum even while Pods read Ready.
- Database operators enforce deeper safety workflows beyond PDBs.

Quorum, replication, leader election, backups, and fencing belong to **the database application/operator**, never Kubernetes PDBs alone.

### 11.4. Never Slash Database PDBs Just to Remove a Node

If `db-0` holds leadership or quorum on a target node, dropping PDB `minAvailable` from 3 to 1 just to force a drain risks breaking quorum. For single-replica databases, no hot standby serves while the Pod recreates.

Require operator/owner verification first:

1. Member health, leader/follower roles, and replication lag.
2. Surviving failure domains.
3. Vendor-supported PDB and rolling-maintenance workflows.
4. Volume detach/attach timing and restore paths.
5. Backup RPO/RTO compliance.
6. Approved SLO maintenance windows and rollback plans.

### 11.5. PVC Retention Differs from Node Scale-Down

Deleting a node does not delete PVCs. Conversely, deleting a PVC triggers `reclaimPolicy: Delete`, wiping underlying cloud disks. StatefulSets also support `persistentVolumeClaimRetentionPolicy` governing scale-down/deletion lifecycles separately.

**Never delete PVCs or hack reclaim policies just to clear Pending Pods** during consolidation—you risk permanent data loss. Keep Pod, Node, and PVC/PV lifecycles distinct.

## 12. Special Pods and Additional Blockers

### 12.1. DaemonSets

DaemonSets place system agents (CNI, log collectors, security agents) on eligible nodes. `kubectl drain` typically passes `--ignore-daemonsets` to **skip DaemonSet Pods** since DaemonSet controllers manage them per node lifecycle rather than moving them across nodes.

**Ignoring DaemonSets does not erase node-exit duties.** Agents may need log flushing, shutdown hooks, or clean termination coordination. How CA/Karpenter account for DaemonSet overhead varies by controller and node shape.

### 12.2. Mirror / Static Pods and System Pods

Static Pods managed directly by kubelet node manifests cannot be rescheduled across nodes by the scheduler. `kubectl drain` cannot delete mirror Pods like normal controller-owned Pods.

Autoscalers enforce guardrails around `kube-system`/critical Pods, PDBs, and system protections. Some CA releases expose flags skipping nodes with system Pods or local storage—**never assume uniform defaults across versions/providers**. Karpenter implements separate disruption rules.

Never strip `kube-system`/`etcd`/control-plane protections merely to trim bills.

### 12.3. Unmanaged Bare Pods

Standalone Pods lacking a Deployment, Job, or StatefulSet owner **will not respawn automatically** after eviction. Some autoscalers skip evicting bare Pods unless configured otherwise.

Use controllers for critical workloads or plan owner-approved maintenance—never evict bare Pods assuming Kubernetes recreates them.

### 12.4. Eviction Protection Annotations

Some CA setups honor Pod annotations such as:

```yaml
metadata:
  annotations:
    cluster-autoscaler.kubernetes.io/safe-to-evict: "false"
```

to pause autoscaler evictions per version policy. Karpenter uses annotations such as:

```yaml
metadata:
  annotations:
    karpenter.sh/do-not-disrupt: "true"
```

**These are controller-specific hints**, not universal Kubernetes API barriers stopping `kubectl drain` or involuntary terminations forever. Forced disruptions, node expirations, and controller upgrades behave differently.

Never delete production protection annotations before learning why they exist: uncheckpointed caches, active migrations, single writers, or stateful batch jobs.

### 12.5. Pod Priority and Graceful Termination

`PriorityClass`, preemption, system-critical priorities, `terminationGracePeriodSeconds`, and `preStop` hooks affect eviction ordering and drain speed. Long grace periods delay drains **even when PDBs permit eviction**.

Low-priority Pods still pin nodes if bound to non-movable local PVs or protective annotations. Nor can preemption make a wrong-zone node attach a zonal volume.

### 12.6. Short-Lived Workloads and Batch Jobs

Job/CronJob Pods may run non-idempotent work or lack durable checkpoints. Mid-run eviction triggers retries per `restartPolicy`/Job specs, with **no built-in guarantee against duplicated side effects**.

For long batch jobs:

- Persist checkpoints onto durable storage instead of `emptyDir`.
- Implement graceful termination, idempotency keys, and safe retries.
- Clarify when voluntary disruption is acceptable.
- Never assume Jobs lacking PDBs are safe to kill anytime.

### 12.7. Provisioner Disruption Budgets

Karpenter `NodePools` configure node-level disruption budgets (version-dependent) capping concurrent node replacements by reason, schedule, count, or percentage. These are **distinct from PDBs** and do not share a combined budget.

Even if PDBs allow Pod eviction, a `NodePool` disruption budget of 0 **stops voluntary consolidation**. Conversely, open `NodePool` budgets never override Pod PDBs.

In CA, scan intervals, candidate backoff, concurrency flags, and node-group bounds impose analogous controls with distinct names/semantics. Runbooks must clarify **which controller governs the Node**.

## 13. CA, Karpenter, and Why Nodes Stay Up

### 13.1. Cluster Autoscaler Waits Before Deleting Light Nodes

CA normally requires candidate nodes to pass unneeded criteria, **stabilization delays**, Pod rescheduling simulations, node-group floor checks, and protective flags such as:

- `--scale-down-unneeded-time` (or similar wait windows).
- `--scale-down-utilization-threshold` across eligible candidates.
- Cooldowns after scale-up, scale-down, or failed deletions.
- System-pod and local-storage skip behaviors per release.
- Unremovable-node backoffs and concurrent disruption limits.

**Never paste legacy blog defaults or flags across CA versions blindly.** Names and semantics shift across releases and clouds. `kubectl describe node` never reveals CA internals—inspect controller logs, status objects/events, and cloud node groups.

### 13.2. Common "Unremovable" Causes

| Cause | Example | Check |
|---|---|---|
| Immovable Pod | Hard `nodeAffinity` pinned to candidate node | Does any replacement node match? |
| Remaining nodes lack room | Needs 4Gi memory, survivors have 1Gi left | Allocatable, requests, DaemonSet overhead |
| PDB budget = 0 | Two Ready replicas, `minAvailable: 2` | PDB status, readiness, active rollouts |
| Local volume | Local PV `nodeAffinity` pins node | Migration/restore plan |
| Multi-Attach / zone | RWO PV in zone A, target node in zone B | PV `nodeAffinity`, CSI, backend attach |
| System Pods | Critical/DaemonSet/static/unmanaged Pods | Controller exclusion rules |
| Taints | Surviving nodes tainted `NoSchedule` | Tolerations and security isolation |
| Node group minimum | Pool sits at `minSize` | Node group / `NodePool` limits |
| Disruption concurrency | `NodePool` budget or CA cooldowns | Controller settings and concurrent drains |
| Replacement stockout | Spot capacity absent in target zone | Cloud quotas and inventory |
| Elapsed time too short | Node just recently turned idle | Observation delays/windows |

One node often trips **multiple rows simultaneously**. Never tweak five blockers at once—change one hypothesis cleanly with rollback intact.

### 13.3. CA Scale-Down Simulation Is Not a Full Drain Guarantee

An autoscaler might **simulate** every movable Pod fitting onto surviving nodes, only for cluster state to shift mid-drain:

- HPA scales up a neighboring Deployment concurrently.
- Newly submitted Pods claim remaining slots first.
- CSI detach/attach stalls or fails.
- Another Pod turns `NotReady`, dropping PDB budget to 0.
- Target nodes develop unexpected taints or pressure conditions.

Thus scale-down always relies on **reconciliation, retries, backoffs, and telemetry**. When a candidate gets picked then aborted, that often reflects changing live state rather than a bug.

### 13.4. Karpenter Consolidation Differs from Utilization Scale-Down

In supported Karpenter releases, consolidation actively evaluates:

- Deleting empty nodes.
- Draining underutilized nodes onto existing neighbors.
- Replacing sets of nodes with better-fitting or cheaper shapes when constraints permit.

Decisions remain constrained by Pod scheduling rules, PDBs, volume topology, disruption budgets/annotations, and cloud inventory. Fields like `NodePool`/`NodeClaim`, `disruption.consolidationPolicy`, `consolidateAfter`, and `expireAfter` vary across API versions.

**Never treat Karpenter as "Cluster Autoscaler with renamed flags."** Investigate `NodePool`/`NodeClaim`/Events on Karpenter clusters; investigate CA logs and node groups on CA clusters. Never let both controllers manage overlapping nodes without explicit platform ownership split.

### 13.5. Provisioner Disruption Budgets vs. PDBs

Compare two cases:

```text
API PDB:                    disruptionsAllowed = 1
Karpenter NodePool budget:  forbids voluntary disruption right now
---------------------------------------------------------------
Result: node stays pinned without consolidation
```

and:

```text
NodePool budget:            allowance open
API PDB:                    disruptionsAllowed = 0
---------------------------------------------------------------
Result: Pod Eviction API still blocks eviction
```

The two mechanisms operate at **distinct control scopes**: `NodePool` budgets cap node-level provisioner disruptions, while PDBs guard per-Pod eviction availability. They do not sum together.

### 13.6. Nodes Pinned by Pool `minSize`

When a node group already sits at `minSize=2`, the autoscaler honors that floor even if one node looks idle. `NodePool` constraints/floors act similarly.

That is an **intentional infrastructure guardrail**. Lowering `minSize` requires auditing HA, multi-zone spread, system Pods, and burst scale-up lag first.

### 13.7. Never Diagnose from a Single Timestamp

Because autoscalers run continuous control loops:

- An idle `Ready` node at 10:00 may become ineligible by 10:01.
- A `Ready` Pod may flip `NotReady` milliseconds before eviction.
- `disruptionsAllowed` is a point-in-time snapshot, never a drain lease.
- Cloud instance termination and volume detaches finish asynchronously.

Always trace a **chronological sequence of Events and logs** linking Nodes, Pods, PDBs, and PVCs.

## 14. Combined Matrix: Why One Node Refuses to Scale Down

Suppose `worker-b` hosts:

```text
orders-api-1:   Deployment, PDB minAvailable 3/3
ledger-db-0:    StatefulSet, local PV pinned to worker-b
metrics-agent:  DaemonSet
batch-job-x:    Job, emptyDir scratch, no checkpoint
```

Relaxing the API's PDB alone **still leaves `worker-b` unsafe to remove** because `ledger-db-0` holds node-local data and `batch-job-x` loses work. Migrating only `ledger-db-0` still leaves the PDB and Job blockers.

| Pod | Disruption Allowed? | Replacement Schedulable? | Data Safety | Action Before Scale-Down |
|---|---|---|---|---|
| `orders-api-1` | PDB 0 allowed | Fits if nodes suffice | No PVC | Blocked by PDB |
| `ledger-db-0` | PDB might allow | PV pinned to `worker-b` | Local PV immobile | Migrate/replicate data or keep node |
| `metrics-agent` | Managed by DaemonSet | Every surviving node already runs one | Mostly local agent cache | Follow DaemonSet/controller rules |
| `batch-job-x` | API may permit eviction | Job retries if configured | `emptyDir` wiped on deletion | Add durable checkpoints / idempotency |

This illustrates why you must inspect **every Pod individually** and aggregate constraints per Node rather than reading CPU percentages.

### 14.1. Listing Every Pod on a Target Node

```bash
kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide --field-selector spec.nodeName=<NODE_NAME>
```

For each Pod, verify:

1. Namespace and owner/controller?
2. `priorityClassName`, protection annotations, local storage?
3. Matching PDBs and current `disruptionsAllowed`?
4. Do surviving nodes satisfy hard selectors, affinity, and spread?
5. Any PVCs, and which PV/zone/driver holds them?
6. Graceful shutdown, recovery behavior, and safe retries?
7. System, DaemonSet, or static restrictions?

### 14.2. Judging by Node CPU Alone Is Incomplete

```mermaid
flowchart LR
    N["Underutilized Node"] --> R["Requests / Allocatable"]
    N --> S["Scheduling constraints"]
    N --> P["PDB / eviction rules"]
    N --> V["PV / PVC / CSI topology"]
    N --> O["Owners / DaemonSets / Jobs"]
    N --> C["Autoscaler policy / provider"]
    R --> D["Consolidation outcome"]
    S --> D
    P --> D
    V --> D
    O --> D
    C --> D
```

Nodes that look **wasteful** on CPU graphs often provide mandatory fault domains for hard anti-affinity, multi-zone spread, or RWO volume access.

## 15. Service Impact When Pods Actually Relocate

Even after every scale-down gate passes, applications still feel transition effects:

### 15.1. Readiness and `EndpointSlice`

As Pods enter `Terminating`, Kubernetes/Service dataplanes withdraw endpoints asynchronously so new connections avoid dying Pods. Because propagation takes time, ensure:

- Readiness reflects genuine request-serving ability.
- `SIGTERM` handlers and `terminationGracePeriodSeconds` cover active work.
- `preStop` hooks serve clear drain roles without endless sleeps.
- Clients implement timeouts, retries, and idempotency.
- Graceful draining handles HTTP keep-alive, gRPC streams, and WebSockets.

PDBs regulate how many healthy Pods evict together—**never open connection lifetimes or session replication**.

### 15.2. Volumes and Application Recovery

Stateless Pods with cached images turn Ready swiftly. Stateful Pods undergo:

1. CSI volume detachment from the old node.
2. CSI attachment to a compatible node in the same zone.
3. Filesystem mount **preserving existing data intact**.
4. Journal/filesystem checks where needed.
5. Database WAL replay and replication catch-up.
6. Application-level readiness passing.

Hence **Pod rescheduling speed differs from app recovery time**. Track scheduling lag, volume attach/mount lag, and time-to-Ready separately.

### 15.3. HPA and Sudden Load Post-Consolidation

Right after packing workloads onto fewer nodes, a sudden traffic burst prompts HPA to spawn Pods while node autoscalers need time to provision fresh VMs. If Pod requests understate true demand, packed survivors can overload before new nodes arrive.

Evaluate node consolidation savings against **burst capacity, headroom, warm-up lag, and SLOs**, not idle trough node count alone.

### 15.4. PDBs Never Guarantee "Zero Downtime"

A PDB `minAvailable: 2` on 3 replicas allows evicting 1 healthy Pod—yet if sticky sessions or connection pools concentrated load onto that victim Pod, clients still see errors during termination. Verify readiness, draining, and client-side behavior directly.

### 15.5. Cluster Autoscaling Is Not a Backup Strategy

If a Pod depends on a node-local PV with un-replicated data, an autoscaler refusing to remove that node **protects your data from vanishing**. Removing the node demands proper backups, replication, and storage architecture—scaling nodes never clones local disks.

## 16. Controlled `kind` Lab: PDB Blocks Eviction and Anti-Affinity Blocks Replacement

This lab isolates **two independent reasons** a node stays un-shrinkable even when keeping desired replicas small:

1. **PDB:** blocks the Eviction API from removing a healthy Pod.
2. **Scheduler:** once eviction is allowed, hard anti-affinity leaves the replacement Pod **`Pending`**.

**Mandatory safety warning:** Run `kubectl drain` strictly on a **brand-new, private `kind` cluster of your own containing zero real data or shared workloads**. In production, use strictly the read-only troubleshooting commands and approved change workflows. `kubectl drain` impacts availability; here the app is a stateless NGINX dummy demo.

### 16.1. Expected Results and Caveats

```text
kind cluster:       eviction-lab
kubectl context:    kind-eviction-lab
Namespace:          node-scale-lab
Control-plane:      kind-eviction-lab-control-plane
Worker A:           kind-eviction-lab-worker
Worker B:           kind-eviction-lab-worker2

Deployment drain-api: 2 replicas, one Pod/worker (required anti-affinity)
PDB drain-api-pdb:   minAvailable=2 (initially)
Storage:             no PVCs, zero important data
```

With two Ready replicas and PDB `minAvailable: 2`, `disruptionsAllowed=0`. Draining Worker A **is expected to reject eviction**. Afterward (strictly inside this lab), patching PDB `minAvailable: 1` lets Worker A evict one Pod; yet the replacement **cannot fit onto Worker B** due to hard anti-affinity while Worker A is cordoned—leaving 1 Ready replica and 1 Pending Pod.

**Not live test telemetry:** These predictions stem from manifest semantics. Real outputs depend on Kubernetes version, system Pods on workers, `kind` CNI setup, and controller timing—report "tested" only after executing in your own lab.

### 16.2. Environment Prerequisites

Required:

- `kubectl`, `kind`, and a `kind`-supported container runtime.
- Ability to pull public `nginx` images used by the lab.
- Local capacity and rights to create/delete a private `kind` cluster, label nodes, create namespaces/workloads/PDBs, and drain workers inside it.
- Room for 1 control-plane and 2 worker nodes.
- Zero production data or shared cluster overlap.

No Cluster Autoscaler, Karpenter, or cloud provider is needed. Draining demonstrates the **Eviction API + scheduler slice** that real node autoscalers also encounter.

### 16.3. Create a Two-Worker `kind` Cluster

Save locally as `kind-eviction.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Preflight:

```bash
kubectl version --client
kind version
kind get clusters
```

**If a cluster named `eviction-lab` already exists and you do not clearly own it, stop and pick another name**—never delete someone else's cluster. With a fresh name:

```bash
kind create cluster --name eviction-lab --config kind-eviction.yaml

kubectl config get-contexts
kubectl --context kind-eviction-lab cluster-info
kubectl --context kind-eviction-lab get nodes -o wide
```

Expected node names:

```text
kind-eviction-lab-control-plane
kind-eviction-lab-worker
kind-eviction-lab-worker2
```

**Verify actual names/roles** before labeling or draining; adjust commands if names differ.

### 16.4. Label Strictly the Two Lab Workers

On your newly created private cluster after verifying names:

```bash
kubectl --context kind-eviction-lab \
  label node kind-eviction-lab-worker lab.autoscaling/worker=true

kubectl --context kind-eviction-lab \
  label node kind-eviction-lab-worker2 lab.autoscaling/worker=true

kubectl --context kind-eviction-lab \
  get nodes -L lab.autoscaling/worker
```

This marks **two eligible worker nodes** for the Deployment. Control-plane lacks the label so demo Pods never spill onto it even if taints change.

**Never run node-labeling commands like this on shared clusters**, as label changes affect existing selectors.

### 16.5. Create the Lab Namespace

```bash
kubectl --context kind-eviction-lab get namespace node-scale-lab
```

If API returns NotFound on your lab cluster:

```bash
kubectl --context kind-eviction-lab \
  create namespace node-scale-lab
```

If a namespace exists containing someone else's objects, pick another name and update manifests/commands consistently rather than deleting it.

### 16.6. Deployment Manifest with Hard Anti-Affinity

Save locally as `drain-api.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: drain-api
  namespace: node-scale-lab
  labels:
    app.kubernetes.io/name: drain-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: drain-api
  template:
    metadata:
      labels:
        app: drain-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      nodeSelector:
        lab.autoscaling/worker: "true"
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: drain-api
              topologyKey: kubernetes.io/hostname
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
```

Notes:

- `nodeSelector` pins Pods strictly to the 2 labeled workers.
- `podAntiAffinity.required...` prevents two `app=drain-api` Pods from sharing a hostname.
- `replicas: 2` → steady state puts one Pod on each worker.
- Demo web container only—no PVCs, no persistent state.
- Readiness probes let the PDB controller measure healthy counts.

Never copy hard anti-affinity blindly into real workloads without sizing nodes, as it **reduces scheduling flexibility** when nodes drop.

### 16.7. PDB `minAvailable: 2` Manifest

Save `drain-pdb.yaml`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: drain-api-pdb
  namespace: node-scale-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: drain-api
```

This PDB selects both Deployment Pods. While both stay Ready, it demands **2 healthy Pods**, leaving zero eviction budget.

### 16.8. Dry-Run and Apply Manifests

Before creating live resources:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  apply --dry-run=server -f drain-api.yaml -o name

kubectl --context kind-eviction-lab -n node-scale-lab \
  apply --dry-run=server -f drain-pdb.yaml -o name

kubectl --context kind-eviction-lab -n node-scale-lab \
  diff -f drain-api.yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  diff -f drain-pdb.yaml
```

`kubectl diff` may exit with code 1 when changes exist; dry-run **does not test rescheduling, readiness, or PDB enforcement**.

Once context, namespace, and files are verified:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  apply -f drain-api.yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  apply -f drain-pdb.yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  rollout status deployment/drain-api --timeout=180s

kubectl --context kind-eviction-lab -n node-scale-lab \
  get deployment,pods,pdb -o wide
```

Wait for both Pods to report Ready. If Pending, troubleshoot image pulls, node labels, anti-affinity, or nodes first—**never run drain before establishing a clean baseline**.

### 16.9. Verify Placement and PDB Budget Before Altering Nodes

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  get pods -l app=drain-api -o wide

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb -o wide

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb \
  -o custom-columns=NAME:.metadata.name,ALLOWED:.status.disruptionsAllowed,HEALTHY:.status.currentHealthy,DESIRED:.status.desiredHealthy,EXPECTED:.status.expectedPods

kubectl --context kind-eviction-lab -n node-scale-lab \
  describe pdb drain-api-pdb
```

Expected output:

```text
Pod 1: worker
Pod 2: worker2

PDB expectedPods:       2
PDB currentHealthy:     2
PDB desiredHealthy:     2
PDB disruptionsAllowed: 0
```

If PDB status lags behind 2 Ready Pods, check readiness, selectors, and wait for reconciliation—**do not rush ahead**.

### 16.10. Inspect All Pods on Worker A

Before any drain:

```bash
kubectl --context kind-eviction-lab \
  get pods -A -o wide \
  --field-selector spec.nodeName=kind-eviction-lab-worker

kubectl --context kind-eviction-lab \
  describe node kind-eviction-lab-worker
```

**Proceed only on your private `kind` cluster once confirmed no unexpected/critical workloads occupy Worker A.** System DaemonSet Pods from `kind` will appear; `drain` skips them via `--ignore-daemonsets`. If non-DaemonSet unmanaged/system Pods appear, **stop instead of passing `--force`**.

### 16.11. Part A: Attempt Drain and Watch the PDB Block Eviction

**Run solely on the verified private `kind` cluster**:

```bash
kubectl --context kind-eviction-lab \
  drain kind-eviction-lab-worker \
  --ignore-daemonsets \
  --timeout=45s
```

Typical output:

```text
Cannot evict pod as it would violate the pod's disruption budget
```

The drain command retries until **timing out with a nonzero exit code**. Still, Worker A is now marked **`SchedulingDisabled`/cordoned**. Immediately inspect and uncordon afterward:

```bash
kubectl --context kind-eviction-lab \
  get nodes

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pods,pdb -o wide

# Restore scheduling on Worker A inside the lab cluster.
kubectl --context kind-eviction-lab \
  uncordon kind-eviction-lab-worker
```

Takeaway: at `disruptionsAllowed=0`, **the Eviction API shields the Pod** regardless of low CPU usage. Note this did **not** yet exercise storage/topology rules or cloud CA/Karpenter candidate selection.

If drain failed for a different reason (unmanaged/system Pod, API error, unrelated timeout), **do not claim "PDB blocked it."** Inspect Events and errors, uncordon, and never force past failures with `--force`.

### 16.12. Part B (Optional): Relax Lab PDB and Watch Replacement Stall Pending

Only after Part A finished cleanly and uncordoned—and strictly on a disposable demo cluster—run Part B to prove **`PDB allowance ≠ scheduling feasibility`**.

Lower `minAvailable` from 2 to 1 on the lab PDB:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  patch pdb drain-api-pdb \
  --type=merge \
  -p '{"spec":{"minAvailable":1}}'

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb -o wide
```

With both Pods Ready, expect `disruptionsAllowed=1`. If not, **hold off draining** and check controller health.

Confirm Worker A is schedulable and holds only the demo Pod and standard DaemonSets:

```bash
kubectl --context kind-eviction-lab \
  drain kind-eviction-lab-worker \
  --ignore-daemonsets \
  --timeout=90s
```

On a compliant cluster:

1. Evicting the demo Pod on Worker A **succeeds under the PDB** because Worker B still holds 1 Pod.
2. Node A becomes **cordoned**, refusing new placements.
3. Deployment creates a replacement Pod to satisfy `replicas: 2`.
4. Node B already hosts one `app=drain-api` Pod, blocking the replacement under **hard `podAntiAffinity`**.
5. Control-plane lacks `lab.autoscaling/worker=true`, so it is also ineligible.
6. The replacement Pod stalls **`Pending`** despite PDB permitting eviction.

Remember `drain` exiting zero means **Pods on the drained node were evicted per flags**, not that the Deployment stayed 2/2 Available.

Observe:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  get deployment,pods,pdb -o wide

kubectl --context kind-eviction-lab -n node-scale-lab \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context kind-eviction-lab \
  get nodes
```

Inspect the Pending Pod using its real name:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  describe pod <PENDING_POD_NAME>
```

Events should cite Pod anti-affinity, node selectors, and cordoned/unschedulable nodes—**read the exact message** rather than guessing.

### 16.13. Restore Immediately After Part B

**Whether Part B succeeded or failed**, never leave Worker A cordoned afterward:

```bash
kubectl --context kind-eviction-lab \
  uncordon kind-eviction-lab-worker

kubectl --context kind-eviction-lab -n node-scale-lab \
  rollout status deployment/drain-api --timeout=180s

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pods -l app=drain-api -o wide
```

Once both replicas return Ready across both workers, restore the baseline PDB:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  patch pdb drain-api-pdb \
  --type=merge \
  -p '{"spec":{"minAvailable":2}}'

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb -o wide
```

If Pods remain Pending post-uncordon, check node readiness, anti-affinity, Deployment events, and images—never move to deleting nodes. The lab cleanly proved that PDB permission alone still fails if the scheduler lacks an **eligible placement domain**.

### 16.14. Do Not Abuse Real Volumes to Stage Storage Errors

This lab deliberately avoids PVCs. To explore storage interactions safely, run strictly **read-only inspection** on a separate lab cluster containing an existing PVC you own:

```bash
kubectl --context <APPROVED_LAB_CONTEXT> -n <LAB_NAMESPACE> \
  get pvc -o wide

kubectl --context <APPROVED_LAB_CONTEXT> -n <LAB_NAMESPACE> \
  describe pvc <LAB_PVC>

kubectl --context <APPROVED_LAB_CONTEXT> \
  get pv <LAB_PV_NAME> -o yaml

kubectl --context <APPROVED_LAB_CONTEXT> \
  get storageclasses -o wide
```

Check `nodeAffinity`, `volumeBindingMode`, `accessModes`, `volumeMode`, `csi.driver`, zone/node topology, and reclaim policies. Note cluster-scoped PV reads may need platform permissions—ask platform admins instead of escalating RBAC.

**Never point local PVs at populated host directories, force-detach RWO volumes, or delete PVCs to "test node scale-down."** Those risk real data loss and are completely unnecessary.

### 16.15. Verify PDB and Deployment State After Recovery

Inspect:

```bash
kubectl --context kind-eviction-lab -n node-scale-lab \
  get deployment drain-api -o yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pdb drain-api-pdb -o yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  get pods -l app=drain-api -o wide

kubectl --context kind-eviction-lab \
  get nodes
```

Expected:

- Both workers `Ready`, no `SchedulingDisabled`.
- Deployment `READY 2/2`.
- Two Pods scheduled on two distinct hostnames.
- PDB restored to `minAvailable: 2` and `disruptionsAllowed=0` with both Pods Ready.

If nodes remain cordoned or Pods stay Pending, diagnose Events before wiping the cluster; on disposable labs once evidence is logged, proceed with controlled cleanup.

### 16.16. Safe Lab Cleanup

Strictly on **your private `kind` cluster**:

```bash
kubectl --context kind-eviction-lab \
  cluster-info

kubectl --context kind-eviction-lab -n node-scale-lab \
  get deployment,pods,pdb

# Delete only lab manifests; never run --all on shared clusters.
kubectl --context kind-eviction-lab -n node-scale-lab \
  delete -f drain-pdb.yaml

kubectl --context kind-eviction-lab -n node-scale-lab \
  delete -f drain-api.yaml
```

If verified the namespace belongs strictly to you and holds nothing else:

```bash
kubectl --context kind-eviction-lab \
  delete namespace node-scale-lab

# ONLY when the entire kind cluster is your disposable lab resource:
kind delete cluster --name eviction-lab
```

That final command **deletes the entire `kind` cluster**, not just Worker A—never run it on multi-user or data-bearing clusters.

### 16.17. Hands-On Report Table

| Step | What to Record | Meaning |
|---|---|---|
| Baseline | Both Ready Pods and Node names | Anti-affinity split 1 Pod/worker |
| PDB `minAvailable: 2` | `currentHealthy=2`, `desiredHealthy=2`, `allowed=0` | Zero budget for healthy Pod eviction |
| Drain #1 | Exit code, reason, Node cordon state | Did PDB block the Eviction API? |
| Uncordon #1 | Is `SchedulingDisabled` gone? | Restores worker schedulability |
| PDB `minAvailable: 1` | `allowed=1` while both healthy | Permits evicting one Pod |
| Drain #2 (optional) | Old Pod, Pending Pod, Node state | Scheduler fails due to hard anti-affinity/selector |
| Uncordon #2 | Deployment returns `2/2` Ready | Restores eligible placement domain |
| Restore PDB | `minAvailable=2` | Returns to baseline availability |

**Label your report explicitly as "tested on local `kind` lab"—never claim "CA auto-consolidated cloud nodes."** This lab exercises only the Eviction API, scheduler rules, and PDBs—not CA, Karpenter, or cloud termination.

### 16.18. Paper Thought Experiment: With a Local PV

Imagine swapping demo NGINX for a StatefulSet whose `db-0` uses a local PV pinned to Worker A:

```text
db-0 PVC Bound -> PV nodeAffinity: Worker A
Worker B has spare CPU/RAM
PDB minAvailable permits eviction

Expected result if removing Worker A:
  db-0 still requires Worker A's local PV
  Cannot mount the same local disk on Worker B
  Replacement Pod stalls Pending
```

Valid resolutions require **application-level data migration, replication, or restore**—or retaining the host node. Never delete PV `nodeAffinity` or yank disks expecting local data to migrate magically.

## 17. Troubleshooting: Idle-Looking Nodes Staying Alive

### 17.1. Start by Identifying the Owner and Controller

Before pulling scale-down metrics, verify:

- Does the node belong to a managed node group/ASG, `NodePool`/`NodeClaim`, or static infra?
- Which controller governs it: CA, Karpenter, cloud-managed automation, or a custom operator?
- What node-group `minSize`, `NodePool` disruption budgets, caps, or protection rules apply?
- Did another controller cordon/drain or lock the node for maintenance?
- Are scheduled maintenance, drift rotation, or recent scale-ups underway?

**Never assume "seeing a Karpenter object means Karpenter owns every node in the cluster."** Verify node labels, `providerID`, and pool ownership per RBAC and runbooks.

### 17.2. Practical Decision Tree

```mermaid
flowchart TD
    A["Node fails to scale down"] --> B{"Does the controller actually<br/>own this Node?"}
    B -->|"Unclear/No"| C["Verify nodegroup/NodePool,<br/>provider, and ownership"]
    B -->|"Yes"| D{"Did Node pass candidate/<br/>delay/budget checks?"}
    D -->|"No"| E["Check minSize, utilization,<br/>cooldowns, disruption budgets"]
    D -->|"Yes"| F["List every Pod on the Node"]
    F --> G{"Blocked by a PDB?"}
    G -->|"Yes"| H["Check PDB selector, Ready state,<br/>healthy/desired/allowed"]
    G -->|"No"| I{"Do hard scheduling constraints<br/>prevent moving a Pod?"}
    I -->|"Yes"| J["Affinity, spread, taints,<br/>requests, zones, Pod limits"]
    I -->|"No"| K{"Do storage/CSI rules let<br/>Pod & data relocate?"}
    K -->|"No"| L["PVC/PV topology, local PV,<br/>RWO attach, driver limits"]
    K -->|"Yes"| M["DaemonSets/system/unmanaged Pods,<br/>provider events & controller logs"]
```

Nodes frequently hit **multiple** blockers together—audit every Pod thoroughly before proposing edits.

### 17.3. Verify Context and Node Status

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> \
  get nodes -o wide

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get node <NODE_NAME> -o yaml
```

Inspect:

- Labels, taints, `Allocatable`, `Capacity`, and `Allocated resources`.
- `spec.unschedulable` (already cordoned?).
- Node readiness and pressure conditions.
- `providerID`, zone, and instance shape.
- Pod count, DaemonSet overhead, and CPU/memory/ephemeral-storage requests.

Never `uncordon` or delete nodes undergoing maintenance managed by another team—`unschedulable` may be deliberate.

### 17.4. List Every Pod on the Node and Its Controller

```bash
kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide \
  --field-selector spec.nodeName=<NODE_NAME>
```

For each suspect Pod:

```bash
kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pod <POD_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  describe pod <POD_NAME>
```

Inspect `ownerReferences` (Deployment/ReplicaSet, StatefulSet, DaemonSet, Job, or bare), `affinity`, `topologySpreadConstraints`, `nodeSelector`, tolerations, `priorityClassName`, volumes, and annotations.

### 17.5. Investigating Zero PDB Budget

```bash
kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pdb -o yaml

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pods -o wide --show-labels
```

Check:

- Which PDBs match the Pod, and do any overlap?
- Do `minAvailable`/`maxUnavailable` align with desired replicas?
- Did unready Pods or active rollouts drop `currentHealthy`?
- Did percentage rounding at HPA `minReplicas` clamp budget to zero?
- Is `unhealthyPodEvictionPolicy` relevant for stuck `NotReady` Pods?

**Never edit production PDBs rashly simply because `ALLOWED=0`.** Check availability requirements and SLOs first.

### 17.6. Hard Affinity / Spread / Resource Headroom

Verify:

- Do surviving nodes satisfy `nodeSelector`/required `nodeAffinity`?
- Does anti-affinity require N hostnames while only N-1 eligible nodes remain?
- Do `DoNotSchedule` spread rules or `minDomains` fail if this node exits?
- Do surviving nodes carry `NoSchedule` taints untolerated by the Pod?
- Do surviving nodes fit CPU, memory, ephemeral storage, Pod slots, GPUs, and `hostPorts`?
- Do node-pool minimums or zone caps stop launching replacements?

Helpful queries:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname

kubectl --context <APPROVED_CONTEXT> \
  describe node <POTENTIAL_TARGET_NODE>
```

**Never schedule fake production Pod clones manually just to probe placement** if that risks duplicate writers or live PVCs. Use scheduler Events, controller simulations, staging, or approved canaries.

### 17.7. Volume and PVC Topology

If a Pod references `persistentVolumeClaim.claimName`:

```bash
kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get pvc <CLAIM_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  describe pvc <CLAIM_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get pv <BOUND_PV_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> \
  get storageclass <STORAGE_CLASS_NAME> -o yaml
```

Check:

- Local, shared network, or zonal CSI block storage?
- Does `nodeAffinity` pin a specific node or zone?
- `accessModes`: RWO, RWOP, or RWX?
- CSI driver and destination node attach slots?
- Reclaim policy and retention/backup safeguards?
- Is `WaitForFirstConsumer` waiting to bind, or already Bound to a concrete PV?

Escalate to platform admins if cluster-scoped PV/`StorageClass` RBAC is lacking—never dump backend credentials or modify `volumeHandle`.

### 17.8. CSI Detach/Attach Errors vs. Scheduler Errors

**`Pending` + `FailedScheduling`** points toward scheduler/volume topology. **`ContainerCreating` + `FailedAttachVolume`/`FailedMount`** points toward CSI/backend/device state after scheduling succeeded.

Never blame "node autoscaler broken" across the board—attach errors can stall recovery even after scale-down validly evicted a Pod.

### 17.9. Never Write Overbroad PDB Selectors

`selector: {}` in `policy/v1` matches every Pod in the namespace, merging budgets across unrelated Deployments and colliding with specific PDBs. Audit actual Pod labels and PDB selectors before editing PDBs or starting rollouts.

### 17.10. Common Symptom Matrix

| Symptom | Primary Suspect | Evidence |
|---|---|---|
| Low CPU usage yet node stays up | High requests, wait timers, PDBs, PVs/affinity | Node allocated resources, autoscaler logs |
| PDB `ALLOWED=0` at 2/2 Ready | `minAvailable=2` | PDB status vs. Deployment scale |
| PDB `ALLOWED=0` with 3 replicas | 1 `NotReady` Pod lowers `currentHealthy` | Readiness, rollouts, PDB `desiredHealthy` |
| PDB allows eviction yet replacement Pending | Hard affinity/spread or tight capacity | Pod `FailedScheduling` events |
| Bound PV refuses to move | Local PV or zonal lock | PV `nodeAffinity`, CSI topology |
| Pod stalls `ContainerCreating` post-eviction | CSI detach/attach/mount | Pod events, CSI driver/backend logs |
| `Multi-Attach` after moving Node | RWO disk still attached to old node | `VolumeAttachment` and backend attach status |
| Pods go Pending only once Worker A cordons | Sole node matching `nodeSelector`/affinity | Node labels, unschedulable state |
| One PDB allows eviction yet drain stalls | Overlapping PDB or sibling system Pod | All PDBs and all Pods on the Node |
| Drain exits 0 yet Deployment stays 1/2 Ready | PDB passed; scheduler lacked replacement fit | Deployment status, Pending Pod |
| Empty node still remains up | `NodePool` budget / `minSize` / cooldown | Controller events and policies |
| Local storage wipes data on move | Misunderstood `emptyDir`/`hostPath`/local PV | Volume specs, data ownership |
| Job Pod slows drain | Long jobs / `terminationGracePeriodSeconds` | Owner, grace periods, checkpoints |
| Entire zone cannot shrink to 0 | Hard zone spread or PV locality | Topology domains, PV `nodeAffinity` |
| HPA shrinks yet CA holds nodes | Percentage PDB rounding or hard rules | HPA desired, PDB `ALLOWED`, scheduler |
| Manual drain works yet CA skips node | CA utilization/wait criteria or budgets | CA logs, events, `minSize` |
| Cloud VM gone yet app still unready | CSI recovery, app startup, DNS/Service lag | Pod events, PVCs, readiness, metrics |

### 17.11. Trace Events Chronologically

```bash
kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <APPROVED_CONTEXT> -n <POD_NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>
```

Because Kubernetes Events expire quickly and get rate-limited, archive controller logs and metrics per organizational policy.

### 17.12. Minimum Evidence Bundle for an Autoscaling Ticket

Include:

```text
Cluster / context:
Namespace / workload owners:
Autoscaler implementation / version:
Node name / group / zone:
Scale-down expected / observed timestamp:
Node allocatable + requested:
Pods running on Node:
PDB name / healthy / desired / allowed:
Pod affinity / anti-affinity / topology spread:
PVC / PV / CSI driver / nodeAffinity (if any):
Scheduler events / simulation output:
Provider / NodePool constraints:
SLO impact:
Actions already taken / avoided:
Rollback plan:
```

Strip tokens, Secrets, cloud credentials, and sensitive raw payloads before sharing.

### 17.13. Inspecting CA Logs Within Granted Scope

When CA logs mention `node not removable`, `failed to simulate scheduling`, or PDB/Pod blockers, correlate them with Node/Pod/PDB/PV state from the exact same timestamps. Log formats, Events, and metrics differ across versions without universal standardization.

If lacking `kube-system` read access, ask platform engineers for sanitized excerpts—**never demand `cluster-admin`** or alter global CA flags for one app.

### 17.14. Karpenter `NodePool`/`NodeClaim` Events

Where Karpenter APIs and RBAC are available:

```bash
# Valid only when Karpenter APIs and RBAC exist.
kubectl --context <APPROVED_CONTEXT> get nodepools

kubectl --context <APPROVED_CONTEXT> get nodeclaims
```

Check:

- `NodePool` requirements, limits, disruption policies/budgets.
- `NodeClaim` labels, capacity types, and lifecycle conditions.
- Consolidation/replacement decisions and Node/Pod constraints.
- PDBs and Pod `do-not-disrupt` annotations.
- Cloud quotas and zone/instance stock.

If the server rejects those resource types or denies access, that reflects architecture or RBAC—**never install Karpenter onto a CA cluster** just to run these commands.

### 17.15. Utilization Dashboards Never Tell the Whole Story

CPU/memory graphs from Metrics Server/Prometheus capture runtime usage, whereas consolidation weighs requests, placement rules, PDBs, storage, owners, and provider budgets. Correlate time-series telemetry directly with **Kubernetes object specs and statuses**.

## 18. Production Runbook: Evaluating a Node Before Scale-Down

Goal: render a safe **Go / No-go** decision rather than seizing admin rights to drain impulsively. Steps below are mostly **read-only**; every production node, PDB, workload, or PV change requires formal approval.

### 18.1. Step 0 — Confirm Owner and Intent

Record:

- Exact node, cluster, and environment?
- Purpose: cost savings, OS upgrade, maintenance drain, or incident fix?
- Lifecycle owner: CA, Karpenter, managed pool, or manual operations?
- Special zone, rack, hardware, or attached volumes?
- Target SLOs, RPO, and RTO to protect?
- Approved maintenance window and rollback authority?
- Ongoing migrations, backups, batch runs, or incidents?

**Never start with `kubectl drain`.** Start with inventory and safety checks.

### 18.2. Step 1 — Verify Exact Context and Node Identity

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> \
  cluster-info

kubectl --context <APPROVED_CONTEXT> \
  get node <NODE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>
```

Check node name, `providerID`, zone, nodepool, taints, labels, readiness, `Allocatable`, and allocated resources. Identical node names across staging and production can trap careless operators.

### 18.3. Step 2 — Inventory Every Pod on the Node

```bash
kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide \
  --field-selector spec.nodeName=<NODE_NAME>
```

Classify each Pod:

| Pod Kind | Mandatory Questions |
|---|---|
| Stateless Deployment | Replica count, readiness, HPA, PDB, affinity, long-lived streams? |
| StatefulSet | Ordinal, quorum/operator, PVC, zone, attach, recovery timing? |
| Job / CronJob | Checkpoints, idempotency/retries, expected end time? |
| DaemonSet | Agent lifecycle, local logs/caches, drain semantics? |
| Unmanaged / static Pod | Will any controller recreate it? Can it safely evict? |
| `kube-system` / critical | Control plane, CNI, or DNS? What policies guard it? |

### 18.4. Step 3 — Check Workload Health and PDBs

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment,statefulset -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide
```

Scope queries to namespaces actually running Pods on the node when permissions are tight. Verify:

- Desired vs. available replicas.
- Accurate non-overlapping PDB selectors.
- Current `disruptionsAllowed`.
- HPA `minReplicas`/desired/current if applicable.
- Any active rollout, incident, or backup hurting readiness.

If PDB budget equals 0 for unresolved reasons, mark voluntary eviction **No-go**.

### 18.5. Step 4 — Verify Replacement Placement Feasibility

For each evictable Pod:

1. Do surviving nodes match `nodeSelector`/required `nodeAffinity`?
2. Does hard `podAntiAffinity` demand another distinct hostname/zone?
3. Do `topologySpreadConstraints` (`DoNotSchedule`/`minDomains`) stay valid if this node exits?
4. Do surviving nodes hold enough unallocated requests and Pod slots?
5. Any taint, hardware, or architecture mismatches?
6. Does the Pod require `hostPort`, GPUs, hugepages, or extended resources?
7. Can `NodePools`/ASGs spin up replacement capacity if needed?

**Never relax hard constraints in production merely to pass a simulation.** Hard constraints safeguard HA, compliance, isolation, and data.

### 18.6. Step 5 — Audit PVCs/PVs and Data Strategy

For any Pod mounting a PVC:

- Bound PV, `accessMode`, and `volumeMode`?
- PV `nodeAffinity` and storage topology?
- Can CSI detach/attach cleanly to an eligible surviving node?
- Is it local/`hostPath` storage leaving data stuck on the old node?
- Single-writer fencing requirements?
- Recent verified backup and restore drill?
- Does the database operator offer a planned maintenance/step-down flow?

**If data cannot relocate without migration, mark node deletion No-go**, regardless of 0% CPU and spare PDB budget.

### 18.7. Step 6 — Forecast Disruption and SLO Impact

Ask:

- How long is `terminationGracePeriodSeconds`?
- Can active requests drop abruptly?
- How quickly do readiness and EndpointSlices converge?
- Are LB draining, gRPC reconnects, client retries, and idempotency wired up?
- How long does DB WAL replay, quorum rejoin, or catch-up take?
- If rescheduling takes 5 minutes, can SLOs absorb it?
- If replacement stalls briefly, can surviving capacity carry peaks?

PDB `minAvailable: 2` **never proves** 2 surviving Pods carry peak load cleanly.

### 18.8. Step 7 — Align with Controller and Cloud Policies

Verify:

- Node group `min`/`maxSize` and autoscaling mode.
- CA wait times, thresholds, or simulation reasons (if CA).
- Karpenter `NodePool` budgets, consolidation, and `NodeClaim` states (if Karpenter).
- PDB guards and `do-not-disrupt` annotations.
- Provider quotas, Spot stock, and zonal instance offerings.
- Concurrent disruptions across sibling workloads or nodes.

Do not issue competing manual drains over automated pool maintenance without coordination.

### 18.9. Step 8 — Approved Execution Plan

A safe change plan documents:

1. Target cluster/node, affected namespaces/workloads, clear owners.
2. Pre-change snapshots of PDBs, Pods, PVs, and topology.
3. Expected landing nodes or replacement node sources.
4. Data/quorum protection steps and drain timeout limits.
5. Positive checks: desired/Ready replicas, Service routing, DB health.
6. Negative checks: zero quorum loss, zero `Multi-Attach`, flat error rates.
7. Rollback steps: uncordon, restore capacity, revert config changes.
8. Abort triggers: Pending threshold breached, exhausted PDBs, CPU saturation, CSI failures.
9. Post-change audit log and owner sign-off.

In production, **prefer platform-supported node upgrade/consolidation automation**. If manual drains are required by runbook, apply exact platform-vetted flags and timeouts rather than copying lab shortcuts.

### 18.10. Step 9 — Post-Scale-Down Validation

Never stop checking simply because `kubectl get nodes` removed the node. Confirm:

- Pods returned to desired Ready/Available counts.
- PDB status shows healthy budget restored.
- PVCs/CSI cleanly detached and reattached with zero `Multi-Attach`.
- Service/EndpointSlice/Ingress traffic and error rates stay nominal.
- DB replication/quorum, Job retries, and business metrics stay healthy.
- Surviving nodes hold headroom under rising load.
- Cloud VMs/volumes terminated cleanly without orphaned billing.

Because provider cleanup is asynchronous, cloud VMs or disks can outlive Kubernetes Node deletion—never delete workload-owned volumes manually just to silence alerts.

### 18.11. Step 10 — Rollback and Recovery

If cordoned yet not deleted:

- Uncordon only once node health is verified and change owners approve.
- If Pods remain terminating, never force-delete Pods or force-detach storage.
- Restore any temporary PDB adjustments once readiness stabilizes.

If already terminated:

- You cannot "uncordon" a vanished node.
- Provision valid replacement capacity via node pools/provisioners.
- For lost local data, run formal restores, replication rebuilds, or fencing—the scheduler cannot heal missing state.
- If schemas or app state evolved, rolling back Deployment YAML alone does not revert data.

Coordinate platform, storage, and app owners along RPO/RTO runbooks—always prioritize **data integrity** over force-attach shortcuts.

### 18.12. Go / No-Go Checklist

| Criterion | Go If | No-Go If |
|---|---|---|
| Ownership | Controller/node owner clear | Unclear who manages the Node |
| PDB | Budget and SLO permit eviction | `ALLOWED=0` with no valid mitigation |
| Scheduling | Eligible targets match hard rules | Candidate node is sole match for affinity |
| Capacity | Requests, Pod slots, and bursts fit | Targets short on RAM/GPU/`hostPort` |
| Topology | HA/zone spread remains satisfied | Removes last node of required domain |
| PVC | Volume relocates/attaches cleanly | Node-pinned local PV or unfenced RWO |
| App state | Quorum/backups/recovery verified | Database lacks safe recovery path |
| System Pods | DaemonSets/critical Pods handled cleanly | Critical bare/static Pod pinned there |
| Controller budget | `NodePool`/CA/provider allow it | Group `minSize` or disruption budget blocks |
| Recovery | Rollback plan and owners ready | Missing maintenance window or owner |
| Monitoring | SLO, Ready, CSI, Events tracked | Blind to potential outage impact |

**A single No-Go gate is enough to postpone removal**, even if every other check looks green.

### 18.13. Fix Policies Long-Term Instead of Nursing Individual Nodes

Architectural improvements letting autoscalers shrink nodes safely while preserving HA:

- Align replica counts and PDBs around **`HPA.minReplicas`**.
- Tune topology spread / anti-affinity to real SLO needs without needless rigidity.
- Pick mobile CSI storage matching desired failover topology.
- Right-size CPU/memory requests from telemetry rather than inflating or starving specs.
- Isolate stateless, batch, and stateful workloads onto dedicated pools with tailored disruption rules.
- Build durable checkpoints and idempotency for Jobs, plus graceful draining and retries for APIs.
- Track unremovable reasons and idle durations—not just CPU percentages.
- Manage `NodePool`/controller budgets in GitOps/IaC with peer review.

Fix the **architecture so scale-down preconditions hold naturally**, instead of stripping safeguards whenever an autoscaler pauses.

## 19. Integrated Operational Scenarios

### 19.1. Scenario A — Node at 5% CPU Refuses to Shrink

Dashboard shows:

```text
worker-a CPU actual usage: 5%
worker-a memory actual usage: 25%
CA continues keeping worker-a
```

Inspection reveals:

```text
Node allocatable: 4 CPU, 8Gi RAM
Pod requests:     3 CPU, 6Gi RAM
Pods:             2 replicas with hard anti-affinity
```

**Conclusion:** High reservations and hard placement rules—not runtime usage—keep the node pinned. Removing it either overflows surviving memory requests or breaks anti-affinity.

**Avoid:** Cutting requests to `10m` and flipping `required` to `preferred` mid-day in production without load tests and fault-tolerance sign-off.

### 19.2. Scenario B — PDB `minAvailable: 2` with Only 2 Replicas

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-pdb
  namespace: payments
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: payments-api
```

Deployment runs 2/2 Ready. PDB shows `disruptionsAllowed=0`. Worker drains stall.

**Resolution:** Add spare replicas/domains, coordinate rolling maintenance, or get owner-approved SLO adjustments. Lowering `minAvailable` to 1 means accepting brief 50% capacity drops—and still requires valid scheduler/PVC headroom.

### 19.3. Scenario C — PDB Permits Eviction Yet Replacement Sits Pending

An API splits 2 replicas across 2 workers via hard hostname anti-affinity, with PDB `minAvailable: 1`. Cordoning Worker A evicts its Pod cleanly, yet the replacement cannot land on Worker B beside the survivor.

**Conclusion:** This is a **placement feasibility blocker**, not a PDB fault. Supply another eligible hostname domain so rescheduling succeeds—tweaking the PDB cannot make Worker B legal.

### 19.4. Scenario D — Zone A Holds a Local-PV Database

Node A in zone A hosts StatefulSet `db-0` bound to a local PV pinned to Node A.

Even with eviction permission, no other node can mount that local disk. **Node A cannot exit safely** until application-level migration, replication, or restore completes.

Never delete PV `nodeAffinity` or raw-copy live files without quiescing first.

### 19.5. Scenario E — RWO Disk Can Relocate Yet Attach Stalls

A zonal cloud RWO PVC sits in zone A alongside Workers A and B. Evicting from A onto B lets the scheduler place the replacement Pod cleanly on B, yet it stalls in `ContainerCreating` with `Multi-Attach`.

**Conclusion:** Scheduling worked; **CSI/backend detachment from A** hasn't completed, or storage locks protect single-writer safety. Inspect Pod Events, `VolumeAttachments`, cloud attach state, and fencing runbooks before ever forcing detaches.

### 19.6. Scenario F — `WaitForFirstConsumer` Does Not Fix Already-Bound PVCs

An operator assumes WFFC lets a PVC Bound in zone A move seamlessly to zone B once Node A disappears.

**False:** WFFC operates solely during initial binding/provisioning. Already-Bound PVs stay locked to their zone—provide an eligible node in zone A or migrate the data formally.

### 19.7. Scenario G — 80% PDB Meets HPA Scale-Down to 3 Replicas

At peak, HPA runs 10 replicas and 80% `minAvailable` leaves plenty of eviction room. Quiet traffic scales HPA down to 3 replicas, making `ceil(2.4) = 3` healthy—forcing `allowed=0`.

**Conclusion:** Blocked scale-down comes from **budget arithmetic at low replica counts**, not a controller bug. Review SLOs and `minReplicas` instead of blindly altering percentages to hit node targets.

### 19.8. Scenario H — 25% `maxUnavailable` on a Single Replica

A 1-replica Deployment pairs with `maxUnavailable: 25%`. Ceiling rounding yields 1 allowed unavailable Pod—taking **all endpoints offline temporarily**.

Engineers assume "25% protects a 1-Pod app from eviction," forgetting Kubernetes rounds percentages up. Use integer budgets or raise replica counts to match real HA goals.

### 19.9. Scenario I — One `NotReady` Pod Zeroes Out PDB Budget

Deployment desires 3 replicas with 2 Ready and PDB `minAvailable: 2`. Draining a node holding a healthy Pod leaves just 1 healthy, getting rejected.

**Right move:** Repair the unready Pod, stalled rollout, or dependency elsewhere—or follow owner-approved emergency playbooks—rather than weakening the PDB while capacity is already degraded.

### 19.10. Scenario J — Permanently `NotReady` Pod Blocks Drain

A broken Pod stuck `NotReady` sits on a node needing maintenance while the PDB defaults to conservative eviction rules, blocking drain.

Consider `unhealthyPodEvictionPolicy: AlwaysAllow` where supported and appropriate: it unblocks evicting **unhealthy** Pods without dropping PDB safeguards for healthy Pods. If a `NotReady` database Pod still holds storage locks or leader leases, follow app-specific fencing steps first.

### 19.11. Scenario K — DaemonSet Pods Confuse Operators

Seeing DaemonSet Pods stay on a node after `kubectl drain`, an operator assumes drain failed and runs `--force` to delete everything.

**Wrong:** DaemonSets intentionally skip normal drains per flags/policy and track node lifecycle separately. Inspect Pod owners before acting—never force-delete CNI or security agents just to make `get pods` look empty.

### 19.12. Scenario L — Long Batch Job Using `emptyDir`

A batch Job writes 40Gi of intermediate work to `emptyDir` over 4 hours before uploading results. After 3 hours, low node load triggers consolidation.

Eviction wipes the scratch directory, forcing a full 3-hour redo or duplicate payments. **Use durable checkpoints, idempotent retries, and protective disruption rules**—never stamp `safe-to-evict=true` blindly across stateful Jobs.

### 19.13. Scenario M — Relaxing PDB Allows Removal Yet Triggers 5xx Errors

Lowering `minAvailable` from 3 to 2 lets consolidation finish, yet clients suffer 5xx errors because the app ignores `SIGTERM`, LBs hold keep-alive sockets to dying backends, or sessions live in memory.

**Takeaway:** PDBs cap concurrent disruption counts, never connection draining. Pair them with graceful shutdown, accurate readiness, retries/idempotency, and gateway SLO checks.

### 19.14. Scenario N — Karpenter `NodePool` Budget Is Zero

PDBs allow eviction and Pods are stateless, yet Karpenter keeps the node because its `NodePool` disruption budget or maintenance calendar forbids voluntary disruption at that hour.

**Conclusion:** Node-level budgets enforce a **separate control layer** above PDBs. Check `NodePool`/`NodeClaim` events and schedules—never strip `do-not-disrupt` or edit production budgets unapproved.

### 19.15. Scenario O — Node Group Sits at `minSize`

A worker sits completely empty, yet its ASG/node group specifies `minSize: 3` with 3 nodes running. CA refuses to shrink to 2.

Lowering `minSize` demands HA/zone/system-Pod review rather than manual draining that cloud groups simply spin back up anyway.

### 19.16. Scenario P — Pod Requests `hostPort`

An app reserves `hostPort: 443`. Surviving nodes already bind port 443 on the host IP/protocol. Despite abundant CPU/RAM, replacements stall unschedulable.

**Conclusion:** Capacity includes `hostPort`, GPUs, extended resources, Pod slots, and scheduler plugins—never CPU/memory alone.

### 19.17. Scenario Q — Deleting the Last Node Breaks Hard Zone Spread

A 3-replica service mandates balanced multi-zone spread with `minDomains: 3`. One zone has just one remaining node. Deleting it shrinks eligible domains to 2, stalling replacements.

If zone resilience is mandatory, **preserve per-zone node floors** or launch a replacement inside that zone rather than stripping hard spread rules just to cut node counts.

### 19.18. Scenario R — Pod Reschedules Yet `hostPath` Files Vanish

An app used `hostPath` on Node A. Draining spawns the replacement on Node B with an empty directory at the same path.

This is not a scheduler bug: **Node B's local disk is completely separate from Node A's**. Use portable PV/PVC storage or migration rather than expecting `hostPath` mobility.

### 19.19. Scenario S — CA and Karpenter Manage Overlapping Nodes

While migrating pools from CA to Karpenter without splitting ownership cleanly, freshly launched nodes get killed unexpectedly and scale-downs thrash.

**Fix:** Platform engineers must isolate node groups vs. `NodePools` cleanly—never twist app PDBs as a workaround for dual-controller fights.

### 19.20. Scenario T — Single Replica with `minAvailable: 1`

A single-replica StatefulSet uses PDB `minAvailable: 1`, pinning its node. The team wants to delete the PDB just to swap hardware.

**Questions first:** Can the app tolerate downtime? Can its PVC attach elsewhere? Are backups and restores verified? Is write quiescing/fencing needed? Without HA alternatives, pinning the node protects availability until an approved maintenance window opens.

### 19.21. Scenario U — Spot Preemptions Ignore Endless PDB Blocks

A Spot/Preemptible node gets reclaimed by the cloud provider. Kubernetes drains gracefully within a brief warning window, then the VM vanishes regardless of PDB `disruptionsAllowed=0`.

**Takeaway:** PDBs never stop **involuntary capacity loss**. Protect sensitive apps with multi-zone spread, On-Demand baselines/fallbacks, clean shutdown, checkpoints, and backups rather than leaning solely on PDBs.

### 19.22. Scenario V — Manual Drain Works Yet CA Leaves the Node Up

An engineer runs a staged `kubectl drain` cleanly, yet production CA ignores a similar node.

Why:

- CA group already sits at `minSize`.
- `unneeded-time` or utilization thresholds have not cleared.
- CA skips system/DaemonSet/local-storage Pods per its config.
- Backoff/concurrency cooldowns remain active.
- Node ownership differs between lab and production.

**Conclusion:** Manual drains exercise **the Eviction API**, not CA's full simulation/eligibility rules—read live CA logs and configs.

### 19.23. Scenario W — Volume Detaches Quickly Yet App Recovers Slowly

A zonal RWO database PVC moves from Node A to B in 30 seconds of CSI attach time—yet the Pod stays `NotReady` for 8 minutes replaying WALs and warming caches.

Never quote "30-second failover" from CSI timestamps alone. Measure **end-to-end app Ready and SLO recovery**, including replication catch-up and query latency, and plan capacity/maintenance accordingly.

### 19.24. Scenario X — Idle Requests Yet Pinned by `safe-to-evict`

A Pod carries `cluster-autoscaler.kubernetes.io/safe-to-evict: "false"` to guard uncheckpointed state, prompting CA to skip its node.

Never strip protection annotations simply because FinOps flags idle spend—verify what state needs guarding and build proper durable checkpoints before removing the lock cleanly.

## 20. Common Mistakes to Avoid

**Wrong:** "Low node CPU guarantees the autoscaler will remove the node."  
**Right:** Controllers also check requests, placement rules, PDBs, storage, timers, group floors/budgets, and provider limits.

**Wrong:** "HPA cutting replicas automatically shrinks nodes."  
**Right:** HPA scales Pods; CA/Karpenter remove nodes independently—and HPA scale-in can actually tighten percentage PDBs.

**Wrong:** "Having PDB budget guarantees Pods reschedule elsewhere cleanly."  
**Right:** PDBs authorize voluntary eviction only; scheduler constraints, capacity, zones, and volume topology must still succeed.

**Wrong:** "Free nodes automatically unlock PDB eviction."  
**Right:** Cluster capacity never turns `disruptionsAllowed` from 0 to 1.

**Wrong:** "Cordoning moves running Pods off the node."  
**Right:** Cordoning blocks new placements; existing Pods remain until disrupted separately.

**Wrong:** "Drain finishing means every replacement Pod is Ready."  
**Right:** Drain clears the target node; replacements can sit Pending or still be recovering.

**Wrong:** "PDBs stop power outages or Spot interruptions."  
**Right:** PDBs handle voluntary Eviction-API disruptions, never involuntary hardware failures.

**Wrong:** "Direct Pod deletion obeys PDBs just like the Eviction API."  
**Right:** Direct deletes bypass PDBs—never use them to dodge availability safeguards.

**Wrong:** "PDBs govern Deployment rolling updates completely."  
**Right:** Deployment rollout strategies and PDBs are separate; rollouts lowering readiness can also freeze concurrent drains.

**Wrong:** "Any `Running` Pod counts healthy for PDBs."  
**Right:** Readiness/healthy conditions govern PDB accounting.

**Wrong:** "`minAvailable: 80%` always permits at least one eviction."  
**Right:** At 3 replicas, `ceil(2.4) = 3`, dropping allowed evictions to 0.

**Wrong:** "`maxUnavailable: 25%` on 1 replica forbids evicting the lone Pod."  
**Right:** Percentages round up; verify exact math and SLOs on small replica counts.

**Wrong:** "An empty PDB selector in `policy/v1` matches zero Pods."  
**Right:** `selector: {}` in `policy/v1` can match **every Pod in the namespace**; always specify explicit labels.

**Wrong:** "Adding `minAvailable: 100%` PDBs guarantees HA."  
**Right:** That merely freezes maintenance without stopping node crashes; true HA needs replicas, spread, recovery, and data durability.

**Wrong:** "`unhealthyPodEvictionPolicy: AlwaysAllow` lets drains evict healthy Pods freely."  
**Right:** It governs **unhealthy** Pods only, leaving healthy-Pod budgets intact.

**Wrong:** "Two overlapping PDBs coordinate budgets automatically."  
**Right:** Overlapping selectors trigger eviction rejections; keep PDB scopes disjoint unless strictly intended.

**Wrong:** "Required anti-affinity is only a hint."  
**Right:** `requiredDuringSchedulingIgnoredDuringExecution` is a **hard scheduling gate** for new Pods.

**Wrong:** "Flip `DoNotSchedule` to `ScheduleAnyway` whenever you want fewer nodes."  
**Right:** That trades away zone/node fault isolation and requires explicit SLO approval.

**Wrong:** "Tolerations force Pods onto tainted nodes."  
**Right:** Tolerations merely permit placement there; pair with selectors/affinity to require it.

**Wrong:** "Spare node CPU means every Pod fits."  
**Right:** Memory, Pod slots, GPUs, ephemeral storage, `hostPorts`, volume attach caps, taints, and topology can all block fit.

**Wrong:** "`ReadWriteOnce` prevents moving volumes across nodes."  
**Right:** Network/cloud RWO volumes detach/attach across compatible nodes within allowed topology.

**Wrong:** "`ReadWriteOnce` allows only one Pod at a time."  
**Right:** RWO locks to one Node writer; `ReadWriteOncePod` (RWOP) locks to one Pod where supported.

**Wrong:** "Bound PVCs under WFFC switch zones automatically when Pods reschedule."  
**Right:** WFFC guides initial binding/creation; already-Bound PVs retain fixed topology.

**Wrong:** "Local PVs / `hostPath` follow Pods to new nodes."  
**Right:** Local storage stays tied to specific nodes; node removal demands migration/replication/backups.

**Wrong:** "Hit `Multi-Attach`? Just force-detach immediately."  
**Right:** Confirm old writers stopped and run storage fencing first—rushing invites corruption.

**Wrong:** "`emptyDir` is persistent, so evicting Jobs loses nothing."  
**Right:** `emptyDir` vanishes with the Pod; use durable checkpoints or tolerant recomputation.

**Wrong:** "DaemonSet Pods drain and move like Deployment Pods."  
**Right:** DaemonSets follow per-node lifecycles and are skipped by standard drains.

**Wrong:** "`safe-to-evict`/`do-not-disrupt` are universal Kubernetes guarantees across all tools."  
**Right:** They are implementation/version-specific annotations, never absolute protection against all disruptions.

**Wrong:** "Draining cleanly in `kind` proves cloud CA will consolidate."  
**Right:** `kind` tests Eviction API/PDBs/scheduling only—CA/Karpenter add thresholds, timers, budgets, and provider rules.

**Wrong:** "Deleting PVCs helps stateful Pods reschedule elsewhere."  
**Right:** Deleting PVCs can destroy backend storage per `reclaimPolicy`—never abuse it for mobility.

**Wrong:** "Node deletion completing equals successful SLO scale-down."  
**Right:** Verify Pod readiness, Service traffic, CSI recovery, DB quorum, error rates, and clean cloud teardown.

## 21. Practical Exercises and Review Questions

### 21.1. Distinguishing Three Controllers

A cluster runs HPA, CA, and VPA. HPA scales a Deployment down from 8 to 3 Pods; VPA bumps Pod memory requests to 2Gi; CA tries removing a worker node.

Answer:

1. What does HPA control, and what does it leave alone?
2. Which field does VPA alter that shifts scheduler fit?
3. What preconditions must CA verify before terminating a node?
4. Why isn't low runtime CPU enough to prove a 2Gi-memory-request Pod can move?
5. If PDB `allowed=0`, can the node stay pinned?

### 21.2. PDB `minAvailable` Math

A 5-replica Deployment has all 5 Ready, with PDB:

```yaml
spec:
  minAvailable: 4
```

Calculate `desiredHealthy` and `disruptionsAllowed` in steady state. Recalculate if one Pod turns `NotReady` before drain.

**Hint:** Do not count `Running` but unready Pods as healthy.

### 21.3. Percentage PDB Math

Given `minAvailable: 80%` across expected replica counts 2, 3, 4, 5, and 10, complete the table:

| Replicas | Desired Healthy (Rounded) | Allowed When All Ready |
|---:|---:|---:|
| 2 | ? | ? |
| 3 | ? | ? |
| 4 | ? | ? |
| 5 | ? | ? |
| 10 | ? | ? |

Explain why HPA scaling down from 10 to 3 can make node scale-down harder during quiet hours.

### 21.4. `maxUnavailable` on One Replica

Across 1, 2, and 3 replicas with PDB `maxUnavailable: 25%`, compute rounded max unavailable counts. At 1 replica, how low can live endpoint availability drop?

### 21.5. Voluntary vs. Involuntary Disruption

Classify each:

- Manual node drain via the Eviction API.
- Node power outage.
- Direct `kubectl delete pod`.
- HPA scaling down Deployment replicas.
- Container `OOMKilled`.
- Autoscaler consolidation using eviction.

Where do PDBs actively enforce protection? Where must you **not** rely on PDBs to stop disruption?

### 21.6. One-Pod-Per-Node Anti-Affinity

A 3-replica Deployment enforces hard hostname anti-affinity across 3 eligible workers, hosting one Pod each.

1. Can you keep all 3 replicas Ready if removing one worker without replacement?
2. Does PDB `minAvailable: 2` allow evicting one Pod while all 3 are Ready?
3. Once evicted, what scheduler blocker hits the replacement Pod?
4. If relaxing anti-affinity from `required` to `preferred`, what reliability cost do you pay?

### 21.7. `nodeSelector` Matching Only One Surviving Node

Pod spec:

```yaml
nodeSelector:
  nodepool: high-memory
```

Only Node A carries that label; Nodes B and C hold 100Gi free RAM without it. Why can't the Pod fit B/C? Is slapping the label onto B/C always safe? Weigh real hardware, licensing, and isolation.

### 21.8. Taints and Tolerations

Node B has:

```text
dedicated=analytics:NoSchedule
```

A Pod from Node A lacks that toleration while Node B holds ample CPU/RAM. Why can't Node B host the Pod? If you add the toleration, is the Pod guaranteed to land on B?

### 21.9. `TopologySpread` `DoNotSchedule`

A workload requires 3 zones and `minDomains: 3` on a supported release. The autoscaler considers deleting the last node in zone C.

List checks:

- Remaining eligible domains?
- How global minimum and skew calculate?
- Does `labelSelector` match accurately?
- Do `nodeAffinity`/taints exclude domains?
- Which HA invariant is being safeguarded?

### 21.10. CPU and Memory Requests

A target node has 4 vCPU and 8Gi memory allocatable; existing Pods reserve 1.5 vCPU and 7Gi memory. An evacuating Pod requests 500m CPU and 2Gi memory.

Does the Pod fit? Why is noting 10% actual CPU usage on that node irrelevant?

### 21.11. `hostPort` Collisions

Two Pods reserve `hostPort: 8080`. Moving one onto a node already running another `hostPort: 8080` Pod causes what? Explain why autoscalers inspect host-level constraints beyond CPU/memory.

### 21.12. Local PVs and Migration

StatefulSet `ledger-0` uses a local PV with `nodeAffinity` pinned to Worker A. Management wants Worker A retired for cost.

Design a safe sequence covering:

1. Data, owner, and backup verification.
2. Alternative storage/backends or replicas.
3. Write quiescing, quorum, and fencing.
4. Data transfer and consistency checks.
5. When Worker A is finally safe to delete.

**Never propose "delete the PVC so the scheduler provisions a new empty one" if data must survive.**

### 21.13. RWO Attach Mechanics

An RWO cloud disk lives in zone A, attached to Worker A. Worker B sits in zone A; Worker C sits in zone B.

- Why is B a viable target while C is not?
- Which CSI sequence happens when moving to B?
- If `Multi-Attach` triggers, what must be verified before any force-detach?
- Does `ReadWriteOnce` restrict to one Pod or one Node writer?

### 21.14. `WaitForFirstConsumer`

A WFFC PVC stays Pending until a Pod schedules, then binds a PV in zone A. Days later, an autoscaler deletes that node and tries placing the Pod in zone B.

Explain why WFFC **will not migrate that already-Bound PV** into zone B, and how to select a valid replacement node.

### 21.15. StatefulSets and PDBs

A 3-member database (quorum 2) sets PDB `minAvailable: 2` with 2 healthy members and 1 `NotReady`.

If a node holding one healthy member needs draining:

- Does the PDB allow eviction?
- What risk does force-deleting the Pod pose to quorum?
- Does the PVC need detach/attach?
- How does eviction allowance shift once the `NotReady` member recovers?

### 21.16. Batch Jobs Using `emptyDir`

A payment-processing Job writes checkpoints to `emptyDir` while triggering external side effects. Scale-down evicts it halfway through.

Design durable checkpoints, idempotency keys, retry behavior, and disruption policies—explaining why `safe-to-evict=true` should not be added blindly.

### 21.17. Combined HPA and PDB Behavior

HPA sets `minReplicas: 3`, `maxReplicas: 12`; PDB sets `minAvailable: 80%`; hard anti-affinity separates Pods by hostname. At idle, the team wants to shrink down to 2 workers.

Pinpoint **two independent constraints** blocking reduction to 2 workers and propose an architectural path keeping availability intact:

1. Does the PDB allow eviction?
2. Can 3 replicas ever fit across 2 hostnames under required anti-affinity?

### 21.18. Manual Drain vs. CA

In a lab, `kubectl drain` hit a PDB block; in production, CA leaves a node up even after a staging drain succeeded.

List CA-specific gates beyond manual drains: group `minSize`, `unneeded-time`, utilization thresholds, local/system Pod protections, simulations, provider capacity, and cooldowns. Why isn't differing behavior automatically a CA bug?

### 21.19. Comparing CA and Karpenter

Given:

```text
API Pod PDB disruptionsAllowed=1
NodePool disruption budget=0
Pod placement and PVCs are all valid
```

Will Karpenter voluntarily consolidate this node? Conversely, what happens if `NodePool` budget opens while PDB `allowed=0`? Explain the separate budget scopes.

### 21.20. `unhealthyPodEvictionPolicy`

A permanently `NotReady` Pod pins a node needing maintenance. Its PDB uses `minAvailable: 2` with `unhealthyPodEvictionPolicy: AlwaysAllow`.

Describe:

- How this shifts handling of **unhealthy Pods**?
- Does it permit evicting healthy Pods freely?
- If the `NotReady` Pod still holds a database lock, what extra step is mandatory?
- Why is staging validation required?

### 21.21. `Pending` vs. `ContainerCreating`

Inspecting post-drain replacements:

**Case A:** `Pending` citing `FailedScheduling` due to affinity.  
**Case B:** Scheduled to a node yet stuck `ContainerCreating` citing `FailedAttachVolume`.

Outline triage steps for each, explaining why editing PDBs fixes neither.

### 21.22. Multiple Blockers on One Node

A node hosts:

```text
frontend-1: PDB minAvailable 2/2
db-0:       local PV pinned to this node only
agent:      DaemonSet
job-9:      emptyDir checkpoint not uploaded yet
```

Fill in:

| Pod | Evictable? | Reschedulable? | Data Safe? | Required Pre-Scale-Down Action |
|---|---|---|---|---|
| `frontend-1` | ? | ? | ? | ? |
| `db-0` | ? | ? | ? | ? |
| `agent` | ? | ? | ? | ? |
| `job-9` | ? | ? | ? | ? |

Why is loosening only `frontend`'s PDB insufficient to delete this node safely?

### 21.23. Hands-On `kind` Verification

Run Section 16's lab and record:

1. Were both workers labeled `lab.autoscaling/worker=true`?
2. Did the 2 replicas split one per worker?
3. Did PDB `minAvailable: 2` show `allowed=0` when both Ready?
4. What exit code/message did Drain #1 return, and did the node stay cordoned?
5. After uncordoning and setting `minAvailable: 1`, did Drain #2 evict cleanly?
6. Did the replacement Pod stall `Pending` on anti-affinity/selectors?
7. After uncordoning, did Deployment recover `2/2` Ready?
8. After restoring the PDB, did status match baseline?
9. Did you clean up strictly your private lab resources?

**Never report test results as executed if you only read the text without running a `kind` cluster.**

### 21.24. Go / No-Go Review Exercise

You are reviewing a request to retire `worker-17`:

```text
Node CPU usage:          4%
Node memory requests:   75%
PDB current/desired:    2/2, allowed=0
Pod app:                required anti-affinity
PVC:                    RWO disk zone-a
Other nodes in zone-a:  None
Database quorum:        Unverified
```

Decision: Go or No-Go? Cite at least **four blockers** and list the evidence/architecture plan needed before any drain.

### 21.25. Redesigning Without Breaking HA

A team wants to shrink workers from 6 to 3 while demanding:

- 3 API replicas across 3 distinct hostnames.
- 3 database members, quorum 2, spread across two zones.
- Each DB member holding a zonal RWO PVC.
- PDBs protecting availability across maintenance and rolling upgrades.

Plan:

1. Minimum placement domains and node-pool/zone capacity.
2. Compatible PDBs and `HPA.minReplicas`.
3. CSI topology and data/fencing guarantees.
4. Grace periods and app readiness.
5. Controller and node disruption budgets.
6. Reasonable cost bounds preserving HA headroom.

No solution involves "just delete the PDB"—real SLOs must hold.

### 21.26. Incident Recovery Exercise

Post-consolidation, an API drops to `1/3` Ready, PDB shows `allowed=0`, one Pod sits Pending on topology, and another sits `ContainerCreating` on CSI `Multi-Attach`.

Order your response:

- Halt further automated scale-downs via runbook controls.
- Assess live service availability and identify the surviving Ready Pod.
- Inspect `FailedScheduling`, node labels, and spread rules for the Pending Pod.
- Inspect CSI/backend detach/attach/fencing state for the `ContainerCreating` Pod.
- Refrain from force-deleting/force-attaching live storage.
- Restore valid capacity and placement domains, verifying app recovery.
- Monitor PDB health afterward and update runbooks.

### 21.27. Designing Verification Telemetry

Propose metrics/alerts detecting:

- Nodes flagged unneeded yet unremoved past SLO targets.
- PDBs stuck at `disruptionsAllowed=0` persistently.
- Pods Pending due to hard affinity, topology, taints, or resources.
- CSI attach/mount latency and `Multi-Attach` errors.
- Deployment/StatefulSet desired vs. available gaps.
- DB replication and quorum health.
- Node scale-downs triggering HTTP 5xx/latency spikes.

Note: exact metric names vary across CA, Karpenter, `kube-state-metrics`, CSI drivers, and monitoring stacks—verify rather than assuming names exist everywhere.

### 21.28. Controlled PDB Modification Exercise

An owner proposes changing a 3-replica service's PDB from `minAvailable: 3` to `minAvailable: 2`.

Evaluate:

1. Does request capacity suffice after losing one replica?
2. Can the service handle losing one backend from load balancers cleanly?
3. Could other hard constraints stall the replacement Pod Pending?
4. Are overlapping PDBs or unhealthy Pods present?
5. Are GitOps rollback steps plus positive/negative checks documented?
6. Should replicas increase ahead of the change?

### 21.29. Reading PV `nodeAffinity`

Given PV:

```yaml
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values: ["zone-a"]
```

A Pod's PVC binds this PV, and the autoscaler wants to place the Pod in `zone-b`. Can it mount the same PV there? Why doesn't deleting or editing PV `nodeAffinity` magically create cross-zone backend attachment?

### 21.30. Before / After Lab Comparison

Complete the table:

| Condition | Before Change | After Lab Change | Accurate Conclusion |
|---|---|---|---|
| PDB `minAvailable` | 2 | 1 | ? |
| PDB `allowed` at 2 Ready | 0 | 1 | ? |
| Worker A | Schedulable | Cordoned post-drain | ? |
| Ready Replicas | 2 | Likely 1 | ? |
| Replacement Pod | Not needed | Pending on anti-affinity | ? |
| Storage | No PVC | No PVC | ? |
| CA / Karpenter | Not installed | Not installed | ? |

Why does this lab prove neither live volume migration nor cloud instance deletion?

## 22. Checklist Before Declaring Node Scale-Down Safe

Success is not merely dropping nodes from 10 to 9—it is **keeping workloads and data within SLOs after removal**. Platform and app owners should verify:

| Check | Confirmation Question | Evidence |
|---|---|---|
| Controller | Who owns node lifecycle? | Node group/`NodePool`/`NodeClaim`, logs |
| Target | Is this really the intended node? | Node name, context, `providerID`, zone |
| Floor bounds | Node pool `minSize` and spare headroom? | Cloud/pool configs |
| Requests | Do CPU/memory/ephemeral/extended requests fit? | Node allocated resources, Pod requests |
| Hard affinity | Do `nodeSelector`/required affinity have valid survivors? | `PodSpec`, node labels |
| Pod anti-affinity | Enough distinct hostnames remaining? | Replica spread, Pod selectors |
| Topology spread | Zone/hostname skew and `minDomains` preserved? | Constraints + eligible domains |
| Taints | Do destinations carry untolerated `NoSchedule`/`NoExecute`? | Node taints vs. Pod tolerations |
| Volumes | Any local PV or node/zone `nodeAffinity`? | PVC/PV/`StorageClass`, CSI traits |
| Attachments | RWO/RWOP, attach limits, and fencing clear? | CSI/backend Events |
| PDB | Eviction budget positive per Pod? | `currentHealthy`/`desiredHealthy`/`allowed` |
| Readiness | Controller desired/available and live readiness? | Deployments/StatefulSets/Pods |
| Concurrent actions | Any parallel rollouts, HPA/VPA moves, or maintenance? | Events and change calendar |
| Node-level budgets | Do Karpenter/CA policies allow disruption? | `NodePool` budgets / CA settings |
| System Pods | Are DaemonSet/static/critical Pods handled cleanly? | Pod owners and platform runbooks |
| Batch state | Durable Job checkpoints, idempotency, retries? | App/Job workflows |
| Graceful shutdown | Do connections and sessions drain properly? | HTTP/gRPC tests, termination metrics |
| Data safety | Quorum, backups, restores, fencing verified? | Operator/storage SLOs, restore drills |
| Observability | Error visibility before and after scale-down? | PDB/CSI/SLO dashboards and alerts |
| Rollback | Can capacity and app state recover promptly? | Change plan and owners |

### 22.1. Four Rapid Triage Questions

Whenever a node fails to shrink, ask in order:

1. **Does the controller want and have permission to pick this Node?** If not, inspect `minSize`, budgets, utilization thresholds, and cooldowns.
2. **Are Pods on the Node permitted to evict?** Inspect PDBs, owners, and protection annotations/guards.
3. **Do enough eligible surviving Nodes exist to host replacements?** Inspect required affinity, spread, taints, requests, and system overhead.
4. **Can data relocate safely with each Pod?** Inspect PVC/PV topology, CSI attach limits, local/`hostPath` disks, quorum, and fencing.

If any answer is **no**, bumping timeouts will never solve the architectural constraint.

### 22.2. Separating Three Report Conclusions

**Conclusion A — Node ineligible for consolidation:**

> Controller has not selected this Node due to group `minSize`, cooldowns, disruption budgets, or candidate criteria. No eviction attempted.

**Conclusion B — Node selected yet Pods cannot move:**

> One or more Pods are blocked by PDBs, hard scheduling rules prevent placement, or PV/CSI topology blocks data relocation.

**Conclusion C — Drained yet workload has not recovered:**

> Evictions succeeded, yet replacements stall `Pending`/`ContainerCreating` or remain `NotReady` due to scheduler, CSI, startup, or app recovery delays. Track SLO recovery rather than declaring victory from Node deletion alone.

Evidence-backed reporting connects app and platform owners cleanly instead of blaming "Cluster Autoscaler" indiscriminately.

### 22.3. High-Risk Actions Requiring Strict Governance

Never perform in production outside approved change procedures:

- Running `kubectl drain` or `kubectl delete node` without verifying node ownership.
- Using `kubectl delete pod --force --grace-period=0` to bypass PDBs.
- Arbitrary slashing of `minAvailable` or bumping `maxUnavailable` on quorum databases.
- Downgrading hard affinity/spread to `preferred` just to coerce scheduler placement.
- Deleting PVCs/PVs, tampering with `nodeAffinity`, force-detaching RWO disks, or deleting `VolumeAttachments`.
- Resizing node groups without verifying `minSize`, cloud capacity, and storage zones.
- Stamping labels/tolerations onto nodes to bypass security/isolation guards.
- Removing disruption protection annotations without checking checkpoints or writer locks.
- Killing CNI/CSI agents or launching privileged/`hostPath` Pods to force data moves.
- Declaring scale-down finished before Pods, storage, and SLOs fully recover.

**Core rule:** Cost efficiency matters, yet never sacrifice availability or data safeguards merely to push a "remaining nodes" counter lower.

## 23. Conclusion

Scaling down nodes in Kubernetes means **shrinking infrastructure capacity tightly coupled to Pod disruption and rescheduling**—never glancing at CPU percentages alone. HPA may cut replicas, yet **CA, Karpenter, or other node autoscalers** terminate nodes only once controller policies, the scheduler, PDBs, storage topology, and cloud providers align.

Evaluate three core constraints per Pod:

1. **Scheduling:** `nodeSelector`, required node/pod affinity, `topologySpreadConstraints`, taints, requests, allocatable headroom, and zones govern whether replacements **have a valid home**. Hard rules guard HA and compliance—never strip them blindly to trim bills.
2. **Volumes & data:** PVCs/PVs may lock nodes/zones via `nodeAffinity`, local PVs and `hostPath` stay immobile, RWO requires safe detach/attach/fencing, CSI enforces attach ceilings, and stateful apps need recovery time. `WaitForFirstConsumer` never converts Bound disks into multi-zone storage.
3. **PDBs:** `minAvailable`/`maxUnavailable`, expected replicas, Ready counts, and rounding govern `disruptionsAllowed`. PDBs can block voluntary evictions despite ample idle room; conversely, **PDB approval never guarantees scheduler, CSI, or app recovery**, stops node crashes, or replaces database quorum/backups.

Factor in DaemonSets, static/system Pods, batch Jobs, ephemeral scratch data, termination grace windows, protection annotations, `NodePool` budgets, pool floors, timers, and cloud limits—remembering multiple blockers often overlap on one node.

Follow a disciplined workflow: **verify controller and context → inventory Pods → audit PDBs and health → validate replacement placement → check PVs/CSI and data safety → approve disruption → monitor rescheduling, readiness, and SLOs → roll back cleanly if needed**. Our `kind` lab verified two essential truths: PDBs can reject eviction outright, and even after eviction passes, hard anti-affinity leaves replacements Pending.

**Final rule of thumb:** Remove a node only when relocating **every affected workload** is permitted, schedulable, and data-safe; let controllers and cloud APIs retire the node while ensuring the application returns cleanly inside its SLOs. That captures real autoscaling savings while safeguarding **availability, data integrity, and verifiable operations**.
