# Evaluating PDBs, Spare Capacity, and Disruption Risk During Node Rotation

## Objective

In the **Cluster Upgrades** chapter, a Kubernetes upgrade is more than changing kubelet versions or swapping Node images. *Node rotation* must also keep critical Pods serving while old Nodes are cordoned, drained, and replaced. If a PodDisruptionBudget (PDB) is too tight, drains can stall; if a PDB is too loose, too many replicas can be lost simultaneously. Even when a PDB permits eviction, replacement Pods can still end up `Pending` due to insufficient resources, zone constraints, volumes, or quotas.

This lesson combines three decision layers:

1. **Disruption budget:** how many Pods are currently healthy and permitted to undergo voluntary disruption?
2. **Spare capacity:** after removing one Node from scheduling, where can replacement Pods **actually** run?
3. **Service safety:** do remaining replicas, readiness, data, and traffic paths meet SLOs/RTO throughout the rotation?

After this lesson, you will be able to read and calculate PDBs, check `disruptionsAllowed`, evaluate resource requests vs. allocatable, spot StatefulSet/PVC/topology risks, design a cordon–drain–replace–verify sequence, and confirm Kubernetes applications converge cleanly back to desired state.

## 1. Where Does Node Rotation Disrupt Workloads?

A typical Node replacement cycle looks like:

```mermaid
flowchart LR
    A["Check PDBs, capacity,<br/>zones, storage, SLOs"] --> B["Prepare new Node<br/>or spare capacity"]
    B --> C["Cordon old Node<br/>prevent new Pod scheduling"]
    C --> D["Drain via Eviction API<br/>when permitted"]
    D --> E["Controller creates replacement Pod<br/>Scheduler picks Node"]
    E --> F["Pull image / mount / init / probes"]
    F --> G["Pod Ready, EndpointSlice and<br/>traffic verified"]
    G --> H["Replace / remove old Node<br/>proceed to next Node"]
```

This is a **design sequence**, not a guarantee that every automated node-upgrade platform executes each step identically. Managed node groups, autoscalers, and maintenance tools may replace Nodes differently; confirm whether they use the **Eviction API and respect PDBs**.

### Cordon vs. Drain

| Operation | Effect | What It Does Not Guarantee |
| --- | --- | --- |
| `kubectl cordon <node>` | Sets `spec.unschedulable=true`, preventing the scheduler from placing new Pods on the Node | Does not move running Pods; does not add capacity |
| `kubectl drain <node>` | Cordons then attempts to evict/delete eligible Pods on the Node; defaults to Eviction API when supported | Does not ensure replacement Pods are Ready; can be blocked by PDBs, time out, or hit storage constraints |
| `kubectl uncordon <node>` | Re-allows normal scheduler placement onto the Node | Does not rebalance existing Pods back onto the Node; does not fix kubelet failures |
| Deleting/reclaiming Node from infra | Removes the VM/machine resource | Can cause data loss, outages, or split-brain if stateful Pods were not safely handled |

**A successful drain does not mean the service remains available.** In a multi-replica workload, Kubernetes may evict a Pod and the controller may create a replacement; yet the app recovers serving capacity only once the new Pod is **Ready** and routing has converged.

Conversely, a `Ready=True` Node can still refuse new Pods if it is `SchedulingDisabled`, lacks available CPU/memory requests, carries a `NoSchedule` taint, or fails node affinity.

## 2. What Does a PodDisruptionBudget Protect?

A **PDB** is a `policy/v1` API object describing the **voluntary** disruption tolerance of a group of Pods. The Eviction API checks this budget before accepting Pod eviction requests such as `kubectl drain`.

Example 5-replica Deployment selected by `app=checkout-api`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-pdb
  namespace: shop
spec:
  minAvailable: 4
  selector:
    matchLabels:
      app: checkout-api
```

When all 5 Pods are healthy and counted by the PDB, the theoretical budget allows **1 Pod to be voluntarily disrupted at a time**. If 1 Pod is already not Ready, there is typically zero budget left to evict another healthy Pod.

`minAvailable` and `maxUnavailable` are mutually exclusive alternatives; **never specify both in the same PDB**.

### Two Ways to Express a Budget

| Field | Meaning | Example with 5 Replicas |
| --- | --- | --- |
| `minAvailable: 4` | Requires at least 4 healthy Pods | Starts at 5 healthy → allows 1 disruption |
| `maxUnavailable: 1` | Allows at most 1 unavailable Pod under budget | Starts at 5 healthy → allows 1 disruption |
| `minAvailable: "70%"` | Minimum percentage of healthy Pods; Pod count rounds up | 70% × 5 = 3.5 → requires 4; allows 1 |
| `maxUnavailable: "30%"` | Allowed unavailable Pods; percentage rounds up | 30% × 5 = 1.5 → allows 2 |

With percentages, Pod counts follow Kubernetes rounding rules. The example above shows `minAvailable: "70%"` and `maxUnavailable: "30%"` are **not necessarily strictly equivalent** because both round up from opposite ends.

`maxUnavailable` has clear semantics when selected Pods belong to **one controller with a matching replicas field**. For multiple controllers or standalone Pods, avoid assuming it acts as an arbitrary global budget; validate the PDB design before applying.

### PDBs Do Not Guard Against Every Disruption Type

| Disruption Type | Can PDB Block It? | Notes |
| --- | --- | --- |
| `kubectl drain` via Eviction API | **Yes**, if eviction would violate budget | Can wait/retry until budget recovers |
| Proactive maintenance using Eviction API | **Yes**, if the tool honors PDBs | Verify node management tool behavior |
| Unexpected Node or zone failure | **No** | Cannot stop hardware/network failures |
| Node-pressure eviction | **No** | Kubelet acts to protect Node stability |
| Container `OOMKilled` | **No** | Container/cgroup event |
| Deployment rolling update | **Not directly** | Deployment controller manages via `maxSurge`/`maxUnavailable`, not blocked by PDBs for rollouts |
| Direct Pod deletion bypassing Eviction API | **No** | Can cause outage despite PDB |

**Key takeaway:** PDBs **reject or defer voluntary evictions via the Eviction API**—they do not add replicas, add Nodes, or prevent sudden failures.

## 3. Reading PDB Status Before and During Drain

Key fields:

| Field | How to Interpret |
| --- | --- |
| `.spec.selector` | Group of Pods protected by this PDB in that namespace |
| `.status.expectedPods` | Pod count expected from associated controllers per PDB calculation |
| `.status.currentHealthy` | Count of Pods considered healthy (typically `Ready=True`) |
| `.status.desiredHealthy` | Healthy Pod count required by the budget |
| `.status.disruptionsAllowed` | New voluntary evictions currently permissible under budget state |
| `.status.disruptedPods` | Pods whose disruption was approved and are being tracked/completed |
| `.status.observedGeneration` | PDB config generation observed by the controller |

Inspect full PDB state:

```bash
kubectl get pdb -n shop
kubectl describe pdb checkout-api-pdb -n shop
kubectl get pdb checkout-api-pdb -n shop -o yaml
```

Print a quick summary:

```bash
kubectl get pdb checkout-api-pdb -n shop \
  -o jsonpath='{.status.expectedPods}{" expected; "}{.status.currentHealthy}{" healthy; "}{.status.desiredHealthy}{" required; "}{.status.disruptionsAllowed}{" allowed\n"}'

kubectl get pdb checkout-api-pdb -n shop \
  -o jsonpath='{.metadata.generation}{" desired generation / "}{.status.observedGeneration}{" observed generation\n"}'
```

Hypothetical output:

```text
NAME               MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
checkout-api-pdb   4               N/A               1                     12d
```

**Never treat `disruptionsAllowed=1` as blanket permission to evict any Pod.** It represents the PDB's budget at one instant and shifts as Pod readiness, replicas, or approved evictions change. The target Pod must still satisfy Eviction API/controller checks and other constraints.

### Three Common States During Node Rotation

Suppose `expectedPods=5`, `desiredHealthy=4`:

| Condition | `currentHealthy` | Expected `disruptionsAllowed` | Consequence |
| --- | ---: | ---: | --- |
| 5 Pods Ready, no pending evictions | 5 | 1 | Can attempt one eligible eviction |
| 4 Pods Ready, 1 Pod not Ready | 4 | 0 | Evicting another healthy Pod is normally blocked by PDB |
| 3 Pods Ready | 3 | 0 | System is already below minimum; prioritize restoring readiness/capacity |

On live clusters, `disruptedPods`, concurrent events, and controller state affect the calculation. The table assumes **no pending evictions** and converged status.

When creating/editing a PDB, compare `observedGeneration` against `metadata.generation`; lagging status means displayed budgets may not yet reflect the new spec.

### Does the Selector Match the Right Pods?

```bash
kubectl get pdb checkout-api-pdb -n shop \
  -o jsonpath='{.spec.selector}{"\n"}'

kubectl get pods -n shop -l app=checkout-api \
  --show-labels -o wide
```

A wrong PDB selector leaves workloads unprotected, whereas an overly broad selector can trigger contention or block drains for unrelated apps.

**Note on `policy/v1`:** an empty `selector: {}` selects **all Pods in the namespace**; never use it thinking it selects nothing. Avoid overlapping PDBs targeting the same Pod: evictions on Pods covered by multiple PDBs may be rejected.

## 4. How PDBs Interact with Readiness and Unhealthy Pods

PDBs count healthy Pods, so readiness directly controls drainability:

- **Failing readiness probes** strip `Ready` from Pods; PDB budget can drop to 0.
- **Starting Pods** not yet Ready do not count as healthy.
- **Terminating Pods** or tracked evictions can consume budget for subsequent evictions.
- **A replica lost to Node failure** can block proactive maintenance on remaining Nodes—this is intentional protective behavior.

### `unhealthyPodEvictionPolicy`

A practical snag: Pods already `Ready=False` exist while the PDB guards healthy Pods, yet drain also needs to clear unhealthy Pods off the old Node. On supporting Kubernetes versions, PDB provides `spec.unhealthyPodEvictionPolicy`:

| Value | Operational Meaning |
| --- | --- |
| `IfHealthyBudget` (common default) | Evicting unhealthy Pods can be blocked if healthy Pods do not meet the budget |
| `AlwaysAllow` | Allows evicting unhealthy Pods even when budget is exhausted; **does not relax budget for healthy Pods** |

Policy illustration only:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-pdb
  namespace: shop
spec:
  minAvailable: 4
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: checkout-api
```

This field does not heal failing Pods or fix missing capacity. Verify cluster version support and availability impact before enabling; older clusters or certain configs may reject it.

If Pods are unready due to a widespread database outage, loosening PDBs "to keep drains moving" can strip remaining replicas from an already degraded service. Prioritize **restoring workload health** or diagnosing unready Pods first.

## 5. Spare Capacity: PDB Approval Does Not Guarantee Scheduling

Once a Pod is evicted, its controller creates a replacement. The scheduler places it only if another Node simultaneously satisfies:

- **CPU and memory requests** fitting within unallocated `Allocatable` capacity.
- `nodeSelector`, node affinity, taints/tolerations, topology spread, and anti-affinity rules.
- **Max Pods per Node**, Pod IPs, namespace quotas, and infra limits.
- Volume topology, PVC/PV, CSI attach/mount, and storage access permissions.
- Runtime, image pulls, init containers, readiness, and dependencies.

Capacity must be computed from **requests of Pods being displaced**, not instantaneous CPU/RAM usage metrics. `kubectl top nodes` can look low while Nodes have zero room left for Pod requests.

### 5.1. Capacity and Allocated Pods

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>

# Pods assigned to the Node scheduled for maintenance
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

# Metrics available only when Metrics API/Metrics Server is working
kubectl top nodes
kubectl top pods -A --containers
```

`kubectl describe node` displays **Capacity**, **Allocatable**, and **Allocated resources**. The last section sums requests/limits considered by the scheduler, **not** live RAM/CPU consumption at query time.

To estimate capacity for rotating a Node, sum the requests of Pods to be moved:

```text
CPU to re-place      = sum of effective CPU requests of Pods being moved
Memory to re-place   = sum of effective memory requests of Pods being moved
Additional Pod slots = number of Pods needing placement on other Nodes
```

Effective requests must follow Kubernetes calculation rules for init containers, sidecars, and Pod-level resources (where supported); never add up a single arbitrary container and assume accuracy.

### 5.2. N+1 Example with Requests

Suppose three Nodes in the same failure-independent zone group each have:

- `Allocatable: 4 CPU and 8 GiB RAM`.
- Currently allocated requests per Node: `3 CPU and 6 GiB RAM`.

The group has 12 CPU/24 GiB allocatable and 9 CPU/18 GiB requested. When one Node rotates out, the two remaining Nodes have only **8 CPU and 16 GiB allocatable**. Even if PDBs allow eviction, **all 9 CPU/18 GiB of requests cannot fit** onto two Nodes. Result: replacement Pods stay `Pending`.

| Metric | Before Rotation (3 Nodes) | While Losing 1 Node (2 Nodes) |
| --- | ---: | ---: |
| Allocatable CPU | 12 CPU | 8 CPU |
| Allocatable Memory | 24 GiB | 16 GiB |
| Total workload CPU requests | 9 CPU | 9 CPU needed |
| Total memory requests | 18 GiB | 18 GiB needed |
| Sufficient total capacity? | Yes | **No** |

This illustrates **N+1**: to survive losing one Node while re-placing all workloads, remaining resources must suffice. Having a new Node Ready **before draining** keeps state much healthier.

Even when total CPU/RAM suffices, scheduling can still fail from resource fragmentation: e.g., two Nodes each have 1 free CPU, yet a replacement Pod requests 1.5 CPU; two gaps on separate Nodes cannot combine for one Pod.

### 5.3. Zone and Topology Redundancy

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl get deployment checkout-api -n shop -o yaml
```

Trace Pod → Node → zone:

- Are replicas spread across multiple Nodes/zones or packed into one failure domain?
- Are there `topologySpreadConstraints` with `whenUnsatisfiable: DoNotSchedule` blocking scheduling during maintenance?
- Does Pod anti-affinity require one Pod per Node without an available spare Node?
- Do node pools have distinct taints/labels, and do Pod tolerations/affinities match?
- Is one zone overloaded while another has free space that Pods are forbidden from using?

Example topology spread for a stateless app:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: checkout-api
```

`ScheduleAnyway` turns the constraint into a best-effort spread preference without guaranteeing balanced counts. `DoNotSchedule` can hold Pods `Pending` when violated, yet is valuable when failure-domain isolation is mandatory. Choose per service requirements; never strip hard topology rules merely to drain faster.

### 5.4. Storage, Local Nodes, and Stateful Workloads

For StatefulSets, evicting a Pod and recreating it on another Node also depends on:

- PVC/PV `nodeAffinity` or zone-bound volumes.
- CSI support for safe detach/attach and volume handoff timing.
- `ReadWriteOnce` volumes and single-writer fencing to prevent dual writers.
- Local PersistentVolumes bound to the old Node that cannot move data like stateless Pods.
- `emptyDir` and local ephemeral storage lost on Pod delete/eviction; can the app tolerate losing temporary data?
- StatefulSet Pod ordinals and update strategies requiring the current Pod to become Ready before the next proceeds.

```bash
kubectl get statefulsets -n shop
kubectl get pvc -n shop
kubectl describe pvc <claim-name> -n shop

kubectl get pv <pv-name> -o yaml
kubectl get storageclasses
```

**Never force-delete stateful Pods, delete PVCs, or pass protection-bypass flags** to force past a stalled drain without verifying data consistency and Node/volume state.

## 6. Evaluating PDBs, Rollout Strategy, and Autoscaling Together

### 6.1. PDBs and Deployment Rolling Updates Guard Different Events

Deployments use `spec.strategy.rollingUpdate.maxSurge` and `maxUnavailable` to govern **rollouts**. PDBs use `minAvailable` or `maxUnavailable` to govern **voluntary evictions**. Evaluate them **together** when rotating Nodes concurrently with app upgrades.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
spec:
  replicas: 5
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
      containers:
        - name: app
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
```

In this Deployment:

- `maxSurge: 1` may require **extra capacity** for one additional Pod beyond the 5 desired replicas during rollouts.
- `maxUnavailable: 1` caps unavailable Pods allowed by the Deployment controller under its rollout strategy.
- PDB `minAvailable: 4` can permit evicting one Ready Pod when all 5 are healthy.
- Yet if a rollout already leaves 1 Pod unready, the PDB may have zero budget left for drains; or draining multiple Nodes concurrently can overwhelm the scheduler.

Therefore, **never run application upgrades, Node replacements, and major config changes concurrently** without verified fault tolerance and tight coordination.

### 6.2. HPA, Cluster Autoscaler, and Convergence

HPAs change desired replicas as metrics fluctuate:

```bash
kubectl get hpa -n shop
kubectl describe hpa <hpa-name> -n shop
```

PDB status tracks expected Pods and Ready state. HPA scale-down during Node rotation can shrink effective redundancy; HPA scale-up adds Pods requiring extra Node capacity.

Cluster Autoscaler or node provisioners supply capacity, though not instantaneously: creating VMs, booting kubelet, pulling images, joining the cluster, and meeting topology all take time. With managed Node groups, check:

1. Is **surge capacity** enabled during upgrades, and is surge placed in the right zone/Node pool?
2. Are VM quotas, subnet IPs, node count limits, and instance types sufficient?
3. Does the node replacement tool respect PDBs, or can it force-terminate on timeout?
4. Does the autoscaler mark old Nodes unschedulable and calculate replacement capacity accurately?
5. Can recreated Pods mount volumes, run init containers, and become Ready within target time?

### 6.3. When a Single Replica Cannot Tolerate Disruption

For a **1-replica** Deployment:

- PDB `minAvailable: 1` typically sets `disruptionsAllowed=0` when exactly 1 Pod is Ready; Eviction API drains are blocked.
- PDB `maxUnavailable: 1` allows evicting the sole Pod, causing **downtime** until the replacement Pod becomes Ready.
- PDB `minAvailable: "100%"` can block eviction unless an extra healthy Pod exists under PDB counting rules.

No magic PDB setting lets a single replica be evicted with zero downtime. You need extra replicas or app/storage-level HA failover, plus capacity to run them.

## 7. Pre-Check Runbook Before Node Rotation

This section uses **read-only** commands. Namespace `shop`, Deployment `checkout-api`, PDB `checkout-api-pdb`, and Node `worker-a` are illustrative. Do not run against nonexistent objects; substitute real resources.

### Step 1 — Confirm Cluster, Node, and Maintenance Scope

```bash
kubectl config current-context
kubectl cluster-info

kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

kubectl describe node worker-a
kubectl get pods -A \
  --field-selector spec.nodeName=worker-a -o wide
```

Record: Node pool, zone, `Ready` condition, taints, labels, running workloads, and whether the Node hosts critical system components or stateful Pods.

Distinguish Pods owned by Deployments, DaemonSets, StatefulSets, Jobs, static Pods, or standalone Pods. `kubectl drain` does not treat DaemonSet Pods like regular workloads; certain Pod/volume types stall drains or need specific flags.

### Step 2 — Audit PDBs in Affected Namespaces

```bash
kubectl get pdb -A
kubectl get pdb -n shop
kubectl describe pdb checkout-api-pdb -n shop

kubectl get pdb checkout-api-pdb -n shop \
  -o jsonpath='{.status.currentHealthy}{" healthy / "}{.status.desiredHealthy}{" required; allowed="}{.status.disruptionsAllowed}{"\n"}'
```

Cross-check Pods on the target Node against the **actual selector** of PDBs in the same namespace. Never assume a PDB sharing a Deployment's name selects the right Pods.

Questions to answer:

- Are any critical workloads **missing a PDB**?
- Do any PDBs show `disruptionsAllowed=0`? Why—unready Pods, too-high `minAvailable`, or single replica?
- Do overlapping PDBs select the same Pod?
- Are there PDBs with `selector: {}` or overly broad labels?
- Could unhealthy Pods block drains, and is `unhealthyPodEvictionPolicy` appropriate?
- Are active rollouts, HPA scaling, or other maintenance consuming budget?

### Step 3 — Verify Availability Before Losing a Pod

```bash
kubectl get deployment checkout-api -n shop
kubectl describe deployment checkout-api -n shop
kubectl get pods -n shop -l app=checkout-api -o wide

kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.spec.replicas}{" desired, "}{.status.readyReplicas}{" ready, "}{.status.availableReplicas}{" available\n"}'

kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=checkout-api
```

Read selectors from the Deployment/Service before using `-l app=checkout-api`; that label is illustrative. If the app already lacks Ready replicas, further disruption can breach SLOs even if paper PDB budgets are not violated.

### Step 4 — Inspect Node Allocatable, Requests, and Topology

```bash
kubectl describe node worker-a

# Repeat for candidate Nodes able to receive replacement Pods
kubectl describe node <candidate-node>

kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pvc -n shop
```

Sum **requests to re-place** and verify bin-packing on **individual Nodes**, not just cluster-wide totals. Check max Pods/Node, IPs, taints, affinities, and PV topology.

### Step 5 — Check Node Addition Capability Before Draining

Before manually starting a drain, confirm surge capacity is already Ready or node provisioning time is proven in your workflow. A newly `Ready=True` Node lacking CNI, image caches, or ready volume drivers still extends startup latency.

If automated platform maintenance handles rotation, document node surge settings, batching, retries/timeouts, and verify two tools are not evicting Pods unexpectedly at the same time.

### Step 6 — Define Go Criteria

Example **GO** criteria:

- Zero active incidents impacting critical workloads.
- Relevant workload PDBs hold sufficient budget for the **planned eviction step**, not merely the whole theoretical plan.
- Every displaced Pod has at least one schedulable destination accounting for volumes/topology and Pod slots.
- Remaining Pods can serve live load during transition, including bursts and scaling time.
- Monitoring, active operator, and rollback/pause plans are ready; client-endpoint checks meet SLOs.

If any criterion fails, switch to **NO-GO / defer maintenance** to fix root causes, add capacity, or approve a controlled disruption plan.

## 8. Executing Drain and Knowing When to Stop

Commands below are **cluster-mutating examples**, not tasks to run in a read-only lab. Execute only after passing preflight, with authorization, and per organizational runbook.

```bash
# 1. Cordon to prevent new Pods from scheduling
kubectl cordon worker-a

# 2. Drain with bounded timeout after carefully reviewing Pods and local data
kubectl drain worker-a \
  --ignore-daemonsets \
  --timeout=10m

# 3. Watch Pods, PDBs, Nodes, and endpoints from another terminal
kubectl get pdb -n shop
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=checkout-api
```

`--ignore-daemonsets` tells drain to ignore DaemonSet Pods per tool semantics; it **does not delete** normal DaemonSet Pods. If Pods use `emptyDir`, drain stops and requires evaluating local data. `--delete-emptydir-data` allows proceeding by wiping `emptyDir` contents; **use only when losing that data is acceptable**.

**Never use these flags as default blocker workarounds:**

- `--disable-eviction`: deletes Pods directly bypassing the Eviction API and PDB protections.
- `--force`: handles certain Pods lacking recognized controllers; not synonymous with safe.
- `--grace-period=0` or force deletion: prevents graceful app shutdown, risking data loss and StatefulSet corruption.
- `--delete-emptydir-data`: wipes data stored in `emptyDir` volumes.

If you receive `Cannot evict pod as it would violate the pod's disruption budget` or Eviction API `429 Too Many Requests`, inspect PDBs and readiness **before retrying or tweaking configs**. Do not assume every 429 comes from a PDB: the API server also enforces rate limiting.

### Check One Node at a Time; Do Not Scale Up Batches Unproven

For a workload with `minAvailable: 4` and 5 Ready replicas, draining one Node holding one Pod may succeed. If the replacement Pod stays unready due to missing capacity, `disruptionsAllowed` drops to 0. Draining the next Node immediately will block—or become dangerous if tooling bypasses the Eviction API.

Safe sequence:

1. Cordon/drain one Node.
2. Wait for replacement Pods to schedule, become Ready, and serve traffic via healthy endpoints.
3. Re-read PDB `disruptionsAllowed` and `Ready/Available` replicas.
4. Advance to the next Node only after full recovery.

Concurrent Node rotation count must be **calculated from actual Pods on each Node and the PDBs of all affected workloads**, never from a single generic batch size applied across every app.

## 9. Three Risk Scenarios During Node Upgrades

### Scenario A — PDB Blocks Drain Because the App Is Degraded

A Deployment has 3 replicas and PDB `minAvailable: 2`. Before maintenance, one Pod fails readiness due to a slow database; only 2 Pods remain Ready, leaving zero budget to evict a healthy Pod.

Attempting to drain a Node holding a Ready Pod blocks. You must investigate the database/probe/app, restore full Ready replicas, and re-evaluate the budget. Never casually lower `minAvailable` while a service is already degraded.

If the Node needing drain holds the unready Pod itself, consider `unhealthyPodEvictionPolicy` where supported, yet only after understanding why the Pod failed and verifying healthy Pods are unaffected.

### Scenario B — PDB Allows Eviction, Yet No Node Can Accept the New Pod

4 Ready Pods sit across four Nodes; PDB `minAvailable: 3`. Draining the first Node succeeds. However, remaining Nodes are nearly full on CPU requests; the replacement Pod stays `Pending` with `FailedScheduling: Insufficient cpu`.

PDBs cannot manufacture CPU, so you must provision a new Node, expand the Node group, adjust constraints appropriately, or defer maintenance. Draining a second Node by bypassing the PDB would strip another backend from the app.

### Scenario C — StatefulSet with Single-Zone PVs

A database StatefulSet has 3 replicas across zones A/B/C, each ordinal with its own PVC. One zone-A Node needs upgrading, yet that Pod's PV is bound to zone A and zone A has no other healthy Node with sufficient capacity.

The PDB may allow eviction, yet the Pod cannot schedule in zone B/C with its old PVC. You need fresh capacity in zone A or an app- and CSI-supported data/volume migration procedure. Never hack PV `nodeAffinity` or force-delete Pods just to advance maintenance; data risk outweighs maintenance delay.

## 10. Read-Only Practice Exercise: Simulating a GO/NO-GO Decision

This lab does not cordon, drain, or delete Nodes. Run it on a learning cluster or authorized read-only environment. If example workloads do not exist, substitute real resources you are permitted to view; **never create production resources** solely for exercises.

### 10.1. Capture Investigation Data

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

kubectl get pdb -A
kubectl get deployments -n shop
kubectl get statefulsets -n shop

# Pick a planned target Node and inspect only Pods placed on that Node
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

kubectl describe node <node-name>
```

For each workload running a Pod on the target Node:

```bash
kubectl describe pdb <pdb-name> -n <namespace>
kubectl get deployment <deployment-name> -n <namespace> -o yaml
kubectl get pods -n <namespace> -l app=<app-label> -o wide
```

If a PDB or workload does not exist, record that fact explicitly; never infer "safe" merely because no PDB exists.

### 10.2. Calculate Budget for a Sample Scenario

Assume two distinct Deployments:

| Workload | Desired Replicas | Currently Ready | PDB | Initial Eviction Budget |
| --- | ---: | ---: | --- | ---: |
| `frontend` | 5 | 5 | `minAvailable: 4` | 1 |
| `checkout` | 3 | 2 | `minAvailable: 2` | 0 |

Node `worker-a` holds one frontend Pod and one checkout Pod. Conclusion: **do not drain this Node as a routine step**, because while frontend has a budget of 1, checkout has zero budget to evict a Ready Pod. Resolve the unready checkout Pod or alter the maintenance plan with separate evaluation.

If the checkout Pod on the Node is itself the unhealthy one, handling may also depend on `unhealthyPodEvictionPolicy`. Table figures are hypothetical; always inspect live PDB status and selectors on the cluster.

### 10.3. Simulating Insufficient Capacity After One Node Rotation

Suppose four Nodes in a group each have `Allocatable` 4 CPU and 8 GiB RAM. Total allocated requests are 12 CPU and 24 GiB. Removing one Node **without adding a new Node before draining** leaves three Nodes totaling exactly 12 CPU/24 GiB allocatable. On paper it looks barely enough, yet you must also account for:

- Fragmented requests that may not bin-pack onto remaining Nodes.
- Pod slots and IP addresses.
- New DaemonSet/system workloads when replacement Nodes appear.
- Taints/affinity/topology and PVCs.
- Real headroom for bursts, startup/rollout spikes, and an additional Node failure.

Hence, barely sufficient aggregate resources are **not yet GO**. Verify real schedulability and operational safety margins.

### 10.4. Complete the Decision Matrix

| Item | Measured Result | GO/NO-GO |
| --- | --- | --- |
| PDBs of all relevant Pods | `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` | Sufficient budget for planned eviction? |
| Controllers/rollouts | Ready/Available, `observedGeneration`, revisions | Degraded or rolling out concurrently? |
| Capacity | Requests to re-place, Node allocatable/headroom | Room to run replacement Pods? |
| Topology | Zones, labels, taints, affinities, spread | Suitable scheduler domains available? |
| Storage | PVCs/PVs, zones, CSI, data safety | Safe volume move and re-attach? |
| Node management | Surge, drain timeouts, provider behavior | Does tool honor PDBs without unplanned force? |
| Application | Error rate, latency, synthetic checks | Tolerates temporary loss of one replica? |
| Recovery | Monitoring, on-call owner, pause/rollback | Can rotation stop immediately if things degrade? |

**Exercise pass criteria:** identify at least one evidence-backed blocker and one risk-mitigation action before rotating Nodes. You do not need to trigger a real outage to demonstrate understanding.

## 11. Verifying After Each Node and After the Full Upgrade

After every step, verify both the Kubernetes layer and the application layer:

```bash
kubectl get nodes -o wide
kubectl get pdb -A

kubectl get deployment checkout-api -n shop
kubectl get pods -n shop -l app=checkout-api -o wide

kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=checkout-api

kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Practical checklist:

- New Node is `Ready=True`, kubelet/runtime versions match plan, and Node labels/taints are accurate.
- Critical Pods are not stuck in `Pending`, `ContainerCreating`, `ImagePullBackOff`, or `CrashLoopBackOff`.
- PDBs return to expected budgets; `disruptionsAllowed` updates and no stuck evictions remain.
- Deployments/StatefulSets reach desired state; new ReplicaSets/Pods are `Ready` and `Available` per controller semantics.
- Services/EndpointSlices point to ready backends; end-to-end client tests and error/latency metrics meet targets.
- PVCs/PVs and stateful data are intact with no prolonged attach/mount errors.
- Old Nodes are terminated/deleted only after replacement confirms zero protected workloads remain and storage is clean.
- If degradation appears, **halt rotating subsequent Nodes**, investigate, and recover before proceeding.

At the end of the wave, verify final Node/control-plane versions against the upgrade plan, workload spread across zones, spare capacity, and PDBs. All Nodes reporting `Ready` does not prove applications experienced zero disruption during the upgrade.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "With a PDB, drain definitely succeeds without traffic loss." | PDBs can block evictions, do not supply capacity, and do not guarantee app serving |
| "`disruptionsAllowed=1` means any Node can be drained." | A Node can hold multiple Pods across multiple PDBs; evaluate every Pod |
| "PDBs protect Deployment rolling updates." | Rollouts use `maxSurge/maxUnavailable`; PDBs primarily govern voluntary evictions |
| "PDBs prevent Node or zone failures." | Does not guard against involuntary disruptions |
| "Without a PDB everything is safe because Deployment has replicas." | Evictions can drop multiple Pods; readiness and capacity remain risks |
| "Enough free CPU in metrics means Pods can schedule." | Scheduler checks requests/allocatable and constraints; resources do not pool across Nodes |
| "Cluster Autoscaler always brings replacements immediately." | Node provisioning, IPs, volumes, and startup have latency/limits |
| "Pod Ready=True pre-drain means it will be Ready post-drain." | New Pods still depend on images, volumes, configs, probes, and infra |
| "`maxUnavailable: 0` on 1 replica still drains zero-downtime." | Cannot evict the sole healthy Pod via Eviction API if budget forbids it |
| "`--disable-eviction` is how to fix a stuck PDB." | That flag strips PDB protection and can cause outages |
| "Once drained, a database Node can be deleted immediately." | Verify old writer exit, fencing, PVCs, volume attachments, and data |
| "Upgrade Nodes first and add capacity later." | If workloads cannot re-place, degradation hits during the wait |

## 13. Quick Reference

| Operational Question | Verification Source |
| --- | --- |
| How many evictions does the PDB allow? | `kubectl describe pdb <name> -n <ns>`, `.status.disruptionsAllowed` |
| Which Pods belong to the budget? | `PDB.spec.selector` and Pod labels/owners |
| Which Pods run on the Node to drain? | `kubectl get pods -A --field-selector spec.nodeName=<node>` |
| Does the controller have enough Ready Pods? | `kubectl get deployment/statefulset`, conditions, replica counts |
| Do other Nodes have room for Pods? | `kubectl describe node`, requests/allocatable, Pod slots, and IPs |
| Are new Pods pinned by zone or volume? | Affinity/spread, PVC/PV, StorageClass, CSI |
| Are rollouts/HPA/other maintenance running concurrently? | `kubectl rollout status`, `kubectl get hpa`, maintenance schedules |
| Ready to advance to the next Node? | PDB budget recovered, Pods Ready, capacity, synthetic client checks |
| What if drain blocks? | Inspect PDB/readiness/Events/capacity; **do not bypass Eviction API** without risk assessment |

The core decision workflow is **evaluate disruption budget → inspect live Pods/Nodes → confirm headroom and storage/topology → rotate one Node at a time with monitoring → verify convergence before proceeding**. PDBs are essential for voluntary disruptions, yet never replace High Availability design, spare capacity, and user-facing monitoring.

### Official Kubernetes Documentation

- [Configure a PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/)
- [`kubectl drain`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/)
- [Deployments — Rolling Update](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment)
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
