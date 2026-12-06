# Pod Affinity and Anti-Affinity Based on Inter-Workload Relationships

> **Chapter:** Pod Scheduling  
> **Scope:** Kubernetes does not select nodes based solely on CPU, memory, or labels on the node itself. In many systems, **a Pod's placement also depends on other running Pods**: a worker wants to be near a cache to reduce latency; API replicas must avoid sharing the same node to reduce correlated outages; a group of members may need to spread across zones. **Pod affinity** and **pod anti-affinity** express these relationships in the Pod spec so the scheduler can compute suitable placements. This lesson covers syntax, required vs. preferred rules, topology, namespace scoping, limitations, and hands-on verification.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **pod affinity**, **pod anti-affinity**, **node affinity**, and **topology spread constraints** by the exact question each tool solves.
2. Understand that Pod affinity/anti-affinity uses **Pod labels** to identify related workloads, then uses **node topology labels** to define the placement domain.
3. Write `requiredDuringSchedulingIgnoredDuringExecution` and `preferredDuringSchedulingIgnoredDuringExecution` with `labelSelector`, `topologyKey`, and `weight`.
4. Explain **hard constraints** in node filtering and **soft preferences** in scoring, without confusing "preferred" with "guaranteed."
5. Use `kubernetes.io/hostname` to co-locate or separate replicas by node; know when `topology.kubernetes.io/zone` is more appropriate.
6. Identify the default namespace scope, intentionally use `namespaces` or `namespaceSelector`, and avoid overly broad cross-app matches.
7. Build a lab with two Deployments `placement-backend` and `placement-frontend`, observing `frontend` forced onto the same node as `backend`.
8. Test a Deployment with hard anti-affinity separating replicas and understand why Pods stay `Pending` when only one eligible node exists.
9. Diagnose infeasible affinity relationships when combined with `nodeSelector`, taints, resource requests, zones, and rollout surges.
10. Design realistic availability requirements instead of assuming "spreading Pods apart" automatically makes a workload highly available.

---

## 1. Why Does Relative Pod Placement Matter?

Suppose a system has these components:

```text
frontend API → backend API → cache
           ↘ database
```

For service discovery, frontend calls backend via a Service without necessarily knowing which Pod runs on which node. Yet placement still affects:

- **Latency:** Two workloads exchanging heavy traffic or making frequent calls may benefit from sharing a node or zone, depending on network architecture.
- **Fault tolerance:** If all three replicas sit on one node, losing that node takes down all three Pods together.
- **Resources:** Co-locating two CPU/memory-heavy applications can overload a node despite shorter network hops.
- **Failure domains:** Multiple nodes inside the same availability zone can still suffer a shared outage.
- **Specialized constraints:** A data-processing Pod may need proximity to a data service or to meet network/storage conditions.

Kubernetes supports describing **Pod-to-Pod relationships** via `.spec.affinity.podAffinity` and `.spec.affinity.podAntiAffinity`.

```mermaid
flowchart TB
    NEW["New Pod: placement-frontend"] --> SCHED["kube-scheduler"]
    SCHED --> SELECT["Find existing Pods matching labelSelector + namespace"]
    SELECT --> TOPO["Read topologyKey on nodes of matching Pods"]
    TOPO --> FILTER["required: filter eligible nodes"]
    FILTER --> SCORE["preferred: score remaining nodes"]
    SCORE --> BIND["Bind Pod to selected node"]
    BIND --> RUN["Kubelet starts containers"]
```

This diagram is a conceptual model, not the entire chain of scheduler plugins. Other conditions such as resource requests, taints, node affinity, volumes, and quotas also influence the outcome.

### 1.1. Four Placement Tools to Distinguish

| Mechanism | Target Compared | Typical Question |
| --- | --- | --- |
| `nodeSelector` | **Node** labels | Run only on nodes with `disktype=ssd` |
| `nodeAffinity` | **Node** labels with richer expressions | Require/prefer nodes in a matching pool or zone |
| `podAffinity` | **Other Pods'** labels, then the topology of nodes running them | Co-locate near backend/cache Pods |
| `podAntiAffinity` | **Other Pods'** labels, then topology | Avoid sharing a node/zone with similar replicas |
| `topologySpreadConstraints` | Distribution of selector-matching Pod counts across domains | Balance replicas across nodes or zones |

`podAntiAffinity` is not a synonym for `nodeAffinity` with `NotIn`. One mechanism reasons about **other Pods**; the other reasons about **node labels**.

### 1.2. Scheduling Is a Point-in-Time Placement Decision

Full field name commonly seen:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
```

Meaning:

- **RequiredDuringScheduling:** Condition must hold when the scheduler picks a node.
- **IgnoredDuringExecution:** Once a Pod is placed, deleting/moving other Pods or changing labels **does not automatically evict the running Pod** solely because the relationship no longer holds.

Affinity/anti-affinity is not a continuous controller "pulling Pods onto better nodes." Relocating running Pods normally requires replacement/rescheduling via workload controllers along with application-safe procedures.

---

## 2. Pod Labels, Node Labels, and `topologyKey`

Inter-pod affinity uses **two separate label systems**:

1. `labelSelector` locates relevant **Pods**, e.g., Pods carrying `app=placement-backend`.
2. `topologyKey` specifies a **label on nodes**, e.g., `kubernetes.io/hostname`, defining which nodes belong to the same domain.

Example:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: placement-backend
      topologyKey: kubernetes.io/hostname
```

The scheduler searches for `app=placement-backend` Pods within the configured namespace scope, inspects which nodes those Pods run on, and accepts only nodes in the same `kubernetes.io/hostname` domain as at least one matching Pod (assuming no other constraint blocks it).

### 2.1. Pod Labels Are Not Deployment Names

In a manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-release
spec:
  selector:
    matchLabels:
      app: placement-backend
  template:
    metadata:
      labels:
        app: placement-backend
```

Pod affinity matches labels on the **Pod template applied to Pods**, not the Deployment name `backend-release`, nor does it infer matches from a Service named `backend-release`.

If Pods lack `app=placement-backend`, the rule above will not match, even if the Pods are logically related.

### 2.2. Node Topology Labels

Two common keys:

| `topologyKey` | Domain Represented | Interpretation |
| --- | --- | --- |
| `kubernetes.io/hostname` | Usually represents each individual node | "Same node" or "different node" |
| `topology.kubernetes.io/zone` | Availability zone | "Same zone" or "different zone" |
| `topology.kubernetes.io/region` | Region | Co-location/separation across geographic regions |
| Organization-managed node label | Rack, pool, failure domain by design | Trustworthy only if labeled consistently |

Example with three nodes:

```text
worker-a: hostname=worker-a, zone=zone-1
worker-b: hostname=worker-b, zone=zone-1
worker-c: hostname=worker-c, zone=zone-2
```

- Anti-affinity by **hostname**: two Pods will not share a node if enough eligible nodes exist.
- Anti-affinity by **zone**: two Pods will not share an availability zone if enough zones exist.
- Affinity by **zone**: a new Pod can land on a **different** node that is still in the same zone as the reference Pod.

**Same zone does not mean same node.** If your goal is avoiding total replica loss during a zone outage, separating by hostname alone is not enough.

### 2.3. Inspect Real Node Labels Before Designing

```bash
kubectl get nodes -o wide

kubectl get nodes \
  -L kubernetes.io/hostname,topology.kubernetes.io/zone,topology.kubernetes.io/region

kubectl describe node NODE_NAME
```

Do not assume a cluster has two or three zones. Single-node clusters, kind/minikube, on-premises, or bare-metal setups often lack `topology.kubernetes.io/zone`.

In this lab, only **read** node labels; do not add labels to nodes owned by others. Adding fake zone labels makes the scheduler act on a topology that **does not reflect real failure domains**.

### 2.4. `labelSelector` Uses Kubernetes LabelSelector Syntax

You can use `matchLabels`:

```yaml
labelSelector:
  matchLabels:
    app: backend
    environment: staging
```

Both conditions must hold (*AND*).

Or `matchExpressions`:

```yaml
labelSelector:
  matchExpressions:
    - key: app
      operator: In
      values:
        - backend
        - cache
    - key: environment
      operator: NotIn
      values:
        - production
```

Common LabelSelector operators are `In`, `NotIn`, `Exists`, and `DoesNotExist`. Pay attention to absent-key semantics when using negation and test selectors against live Pod labels; do not assume `NotIn` enforces key existence.

---

## 3. `podAffinity`: Placing a Pod Near Other Workloads

**Pod affinity** expresses: "The new Pod's node should/must be in the same topology domain as Pods matching the selector."

Common scenarios:

- A data-heavy worker wants to sit on the same node as a local cache.
- An adapter needs to run in the same zone as a data service.
- A batch helper Pod must sit near a coordinator group per product requirements.
- A component sensitive to cross-zone latency where measurements prove co-location helps.

However, **sharing a node is not always better**: two workloads can compete for CPU/memory, NIC, and disk I/O, degrading performance. Measure both network latency and resource contention.

### 3.1. Hard Pod Affinity

Example Pod spec snippet:

```yaml
affinity:
  podAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: placement-backend
        topologyKey: kubernetes.io/hostname
```

Expected outcome:

- If a matching backend Pod is already placed on `worker-a`, nodes in that hostname domain become candidates.
- If that node has enough capacity and meets other scheduling constraints, the frontend Pod can be placed there.
- If the backend is not scheduled anywhere yet, no node satisfies the relationship, so frontend stays `Pending` until backend appears.
- If the backend sits on a tainted node that frontend does not tolerate, hard affinity does not "bypass" the taint; frontend can still stay `Pending`.

**Hard affinity is a constraint on placing new Pods, not a privilege overriding all other rules.**

### 3.2. One Reference Pod Is Enough When Selector Matches Multiple Pods

Suppose backend has Pods on `worker-a` and `worker-b`:

```text
backend-1 → worker-a
backend-2 → worker-b
```

A frontend with `required` affinity by hostname can be placed in **one of the matching backend Pods' domains**, assuming other constraints pass. It does not impose an impossible rule like "share a node with all backend Pods simultaneously" when backends live on different nodes.

If you need affinity to a **specific member**, design explicit identifying labels/selectors; do not confuse a broad selector with a fixed target.

### 3.3. Hard Affinity Can Create Startup Dependencies

If an app Pod can run only when a cache Pod already exists on a suitable node:

```text
No cache Pod yet → app waits to schedule
Cache Pod on node A → app can schedule on node A
```

This is a **scheduling dependency**. It does not guarantee the cache is `Ready`, accepting TCP connections, or serving valid data. If the app needs a healthy cache, you still need startup retries, Service discovery, health probes, and timeouts.

### 3.4. Do Not Use Hard Affinity as a Data-Sharing Mechanism

Co-location does not mean sharing a filesystem, sessions, or data durability. Two Pods on the same node **do not automatically share `emptyDir`**, since `emptyDir` is scoped to each Pod's lifecycle. To share data, use network protocols or appropriate volumes with proper consistency and permission controls.

---

## 4. Soft Pod Affinity: Prefer Proximity While Allowing Flexibility

If "being near backend" is only a performance optimization rather than a hard requirement, use:

```yaml
affinity:
  podAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        podAffinityTerm:
          labelSelector:
            matchLabels:
              app: placement-backend
          topologyKey: topology.kubernetes.io/zone
```

Here:

- `preferredDuringSchedulingIgnoredDuringExecution` is a **preference**.
- `weight` is the weight for one preference, typically in the range **1–100**.
- `podAffinityTerm` holds `labelSelector` and `topologyKey`.
- The scheduler favors nodes in the zone running backend, yet can choose another node if overall scoring and other constraints dictate.

### 4.1. Why Is `preferred` Not a Guarantee?

The scheduler broadly applies two phases:

1. **Filtering:** Nodes must pass all mandatory conditions like resource requests, taints/tolerations, hard node affinity, and hard pod affinity/anti-affinity.
2. **Scoring:** Remaining nodes are ranked by multiple plugins/policies; preferences are one contributor.

A `weight: 100` in a term **does not turn the term into a hard constraint**. A node that does not match the preference can still be selected.

### 4.2. When Is Preferred Better Than Required?

| Situation | Hard Affinity | Preferred Affinity |
| --- | --- | --- |
| App cannot function without a co-located helper in the same domain | Can be valid when risks are understood | May be too weak |
| Want lower latency, yet app still works across nodes | Easily causes unnecessary `Pending` | Usually appropriate |
| Backend can scale to 0 | Can block frontend startup | Allows fallback |
| Single-node cluster where app wants multi-replica HA | Hard does not improve HA | Pair with spread/anti-affinity as needed |
| Small cluster with shifting capacity | Easily starves scheduler choices | More resilient |
| Traffic flows via Service with already good latency | Require benchmarks before forcing co-location | Affinity may not be needed at all |

Constraint choices must reflect **real system requirements**, not "harder is always safer."

---

## 5. `podAntiAffinity`: Avoiding Another Pod or Group of Pods

Pod anti-affinity expresses: "A new Pod should/must not be placed in the same topology domain as Pods matching the selector."

A very common use case is **separating replicas of the same application across distinct nodes**:

```text
web-0 → worker-a
web-1 → worker-b
web-2 → worker-c
```

Assuming the cluster has at least three eligible nodes.

### 5.1. Hard Anti-Affinity by Hostname

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: web
        topologyKey: kubernetes.io/hostname
```

Each new `app=web` Pod will not be placed on a node whose hostname domain already runs a matching Pod. When hostname labels identify individual nodes, this hard rule yields **at most one `app=web` Pod per node**.

If the Deployment requests three Pods while only two eligible nodes exist:

```text
worker-a → web-A
worker-b → web-B
Pod web-C → Pending
```

There is no "fall back to sharing a node" in a hard rule. For availability, this is an explicit **trade-off**: lower risk of losing two replicas with one node, at the risk of falling short of desired replicas when capacity is tight.

### 5.2. Soft Anti-Affinity by Hostname

```yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchLabels:
              app: web
          topologyKey: kubernetes.io/hostname
```

The scheduler **tries** to pick nodes without an `app=web` Pod, yet if other nodes are ineligible or overall scoring favors another choice, Pods can still share a node.

**Preferred anti-affinity does not guarantee two replicas land on two nodes.** To verify, check each Pod's `NODE` after scheduling completes.

### 5.3. Anti-Affinity Against Different Workloads

It does not have to target only replicas of the same app. Suppose an `api` app should avoid sharing nodes with a heavy batch processor:

```yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 70
        podAffinityTerm:
          labelSelector:
            matchLabels:
              workload-class: high-cpu-batch
          topologyKey: kubernetes.io/hostname
```

This is a Pod-label preference. If you need stronger resource isolation between workload classes, consider **node pools, taints/tolerations, node affinity, ResourceQuotas, and resource limits**, rather than treating pod anti-affinity as strict isolation.

### 5.4. Anti-Affinity Is Not a Security Policy

Even when two Pods run on separate nodes, they can still reach each other over the network, share a namespace, access the same storage backend, or use granted ServiceAccount permissions.

Use RBAC, NetworkPolicy, Pod Security, node isolation, and infrastructure security controls for access control; affinity is strictly a **placement constraint**.

---

## 6. `required` and `preferred`: Understanding Combination Logic

### 6.1. Different YAML Structures

Hard terms sit directly in the list:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  - labelSelector:
      matchLabels:
        app: cache
    topologyKey: kubernetes.io/hostname
```

Soft terms are wrapped with a weight:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 75
    podAffinityTerm:
      labelSelector:
        matchLabels:
          app: cache
      topologyKey: kubernetes.io/hostname
```

Adding `weight` inside a required term or omitting `podAffinityTerm` inside a preferred term fails schema validation.

### 6.2. Multiple PodAffinityTerms in a List

With **`podAffinity.requiredDuringSchedulingIgnoredDuringExecution`**, multiple terms represent **OR** alternatives: a candidate node passes the pod affinity check if it satisfies **at least one term**. Conversely, with **`podAntiAffinity.requiredDuringSchedulingIgnoredDuringExecution`**, all anti-colocation requirements must be **satisfied simultaneously**: a candidate node must not sit in a topology domain containing Pods matching **any** forbidden term. Inside **one** `labelSelector.matchLabels`, all label pairs combine with AND.

Example:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: cache
      topologyKey: kubernetes.io/hostname
    - labelSelector:
        matchLabels:
          app: coordinator
      topologyKey: kubernetes.io/hostname
```

Under term semantics, the new Pod can co-locate with `cache` **or** `coordinator` in an eligible domain. **Do not** use this structure if business logic requires co-locating with both `cache` **and** `coordinator` on the same node; design constraints with exact awareness of how conditions combine.

### 6.3. Two Hard Constraints Can Conflict

Suppose frontend specifies:

```text
Hard podAffinity:
  Must share hostname with backend

Hard podAntiAffinity:
  Cannot share hostname with another frontend
```

If backend has only one Pod on `worker-a`, **every** frontend is constrained to `worker-a`, yet hard anti-affinity allows at most one frontend there. With `replicas: 2`, one Pod stays `Pending` even while `worker-b` and `worker-c` have free CPU.

This is not a scheduler bug: the configuration created an **empty eligible node set** for the second replica.

### 6.4. Existing Pods Can Also Enforce Hard Anti-Affinity

When evaluating a new Pod, the scheduler also enforces hard anti-affinity constraints carried by already-existing Pods so placing the new Pod will not violate mandatory rules on those existing Pods.

Consequently, a new Pod **without** any `podAntiAffinity` of its own can still be blocked from a node holding an existing Pod whose hard anti-affinity matches the new Pod. Always inspect **both the new Pod and existing Pods** on relevant nodes.

---

## 7. Namespace Scope: A Very Common Trap

Every Pod affinity term combines `labelSelector` with a namespace scope. Without care, you may assume the scheduler searches cluster-wide when it only checks one namespace.

### 7.1. Default Is the Namespace of the Pod Being Scheduled

Suppose a frontend Pod lives in `shop`:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: cache
      topologyKey: kubernetes.io/hostname
```

When neither `namespaces` nor `namespaceSelector` is specified, the scope defaults to the frontend Pod's **`shop` namespace**.

If `app=cache` only runs in namespace `shared-cache`, the frontend Pod stays `Pending` because the selector finds no cache within the default scope.

### 7.2. Selecting One or More Namespaces by Name

Example:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: shared-cache
      namespaces:
        - platform-data
      topologyKey: topology.kubernetes.io/zone
```

This creates a relationship with `app=shared-cache` Pods in namespace `platform-data`, evaluated by the zone topology of their nodes.

**Pods do not need to reside in the same namespace to share a topology domain** once the term's scope is intentionally expanded. However, placement selection **does not automatically grant** network access, Secret access, Service discovery, RBAC, or cross-namespace volume sharing.

### 7.3. `namespaceSelector` Matches Namespaces by Namespace Labels

Example:

```yaml
podAffinity:
  preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 60
      podAffinityTerm:
        labelSelector:
          matchLabels:
            app: shared-cache
        namespaceSelector:
          matchLabels:
            placement.example.invalid/group: shared-services
        topologyKey: topology.kubernetes.io/zone
```

This looks up:

1. Namespaces labeled `placement.example.invalid/group=shared-services`.
2. `app=shared-cache` Pods inside those selected namespaces.
3. Zone/hostname domains of nodes hosting those Pods.

Labels in `namespaceSelector` live on the **Namespace object**, not on Pods.

### 7.4. `namespaceSelector: {}` Does Not Mean "No Namespaces"

In Kubernetes LabelSelector syntax, an empty selector **matches all** namespaces when placed in `namespaceSelector`:

```yaml
namespaceSelector: {}
```

Think carefully before pairing this with common Pod labels like `app: api`, especially on multi-team clusters. An unrelated Pod in another team's namespace could inadvertently steer placement.

When strict scoping is needed, list explicit `namespaces` or use Namespace labels with clear ownership and naming conventions.

### 7.5. Using Both `namespaces` and `namespaceSelector`

Kubernetes defines specific combination rules when both scope fields appear; do not guess whether they act like AND or OR as in `matchLabels`. When writing complex configurations, check the API schema and verify on your exact cluster version. Practically, **prefer a single explicit namespace selection mechanism** whenever sufficient.

### 7.6. Broad Scopes Create Implicit Dependencies

A Pod with hard affinity targeting Pods in another namespace can go `Pending` if the other team scales their workload to 0 or changes labels. That creates cross-team coupling that manifest reviews and monitoring should surface.

Document ownership and label contracts; avoid hard cross-namespace placement when workloads work fine over Services without strict locality needs.

---

## 8. Topology Failure Domains: Node, Zone, and Region

### 8.1. What Does Node Separation Buy You?

Three replicas of a Deployment placed on:

```text
api-0 → worker-a
api-1 → worker-b
api-2 → worker-c
```

If **one node** fails while the remaining nodes and dependencies stay healthy, Pods on the other nodes can continue serving.

However, if `worker-a`, `worker-b`, and `worker-c` sit in the same zone, a zone-wide outage can still knock out all three.

### 8.2. What Does Zone Separation Buy You?

Suppose there are two availability zones:

```text
Zone A: worker-a, worker-b
Zone B: worker-c, worker-d
```

Hard `podAntiAffinity` on `topology.kubernetes.io/zone` for `app=api` Pods requires each new Pod to land in a zone without an existing matching Pod (assuming labels and other conditions match).

With three replicas across only two zones, the third replica stays **Pending** because no third eligible zone exists, even though four nodes exist.

**Do not configure hard zone anti-affinity for three replicas on a two-zone cluster and expect all three to run.**

### 8.3. A `topologyKey` Is Only Meaningful When Labels Are Accurate

If nodes lack `topology.kubernetes.io/zone` or carry wrong zone values, the scheduler lacks the accurate topology map operators expect.

Verify:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get pods -A -o wide
```

Never infer a node's zone simply from `Ready` status. Infrastructure topology labels must be managed consistently by the platform team.

### 8.4. Hard Anti-Affinity Differs From "Load Balancing Across Zones"

Hard anti-affinity forbids co-location, yet it does not enforce a **50/50 split** or bounded skew across zones when many Pods and mixed policies exist.

When the primary goal is **distributing replica counts relatively evenly**, `topologySpreadConstraints` usually states the intent better. When the goal is strictly avoiding Pods matching a specific label, `podAntiAffinity` is the direct tool.

### 8.5. Policy Restrictions on Hard Anti-Affinity

Some clusters enable the **`LimitPodHardAntiAffinityTopology`** admission plugin, restricting `topologyKey` in hard `podAntiAffinity` to `kubernetes.io/hostname`. If hard zone anti-affinity is rejected, inspect the admission error and cluster policy; **never disable admission** just to bypass validation.

Soft anti-affinity or topology spread constraints may be alternatives depending on requirements and cluster support.

---

## 9. Pod Relationship Scheduling Does Not Bypass Other Constraints

A Pod schedules only when **all mandatory hard constraints** can be satisfied simultaneously.

### 9.1. Resource Requests and Node Allocatable

A Pod has hard affinity requiring the backend's node, yet the backend's node has only 100m unallocated allocatable CPU left while frontend requests 500m.

Result: the backend's node satisfies the Pod relationship, yet **lacks request capacity**, leaving frontend `Pending`.

```text
Hard affinity      → only worker-a eligible
Resource requests  → worker-a lacks CPU
Intersection       → empty
```

Lowering requests unrealistically just to "get past the scheduler" trades `Pending` for CPU contention or memory pressure. You need capacity or a revised locality model.

### 9.2. Taints and Tolerations

If backend runs on a tainted node dedicated to the data team and frontend lacks the matching toleration, hard affinity **does not grant** frontend entry onto that node.

Scenario:

```text
Node A: taint dedicated=data:NoSchedule
Backend: tolerates dedicated=data
Frontend: no toleration
Frontend hard affinity to Backend by hostname
→ Frontend stays Pending
```

A toleration allows the scheduler to **consider** a tainted node; it does not guarantee selection. Combine ownership and policy node affinity for dedicated placement.

### 9.3. Node Affinity Can Conflict With Pod Affinity

Suppose frontend has:

```text
nodeAffinity: only node-pool=frontend
podAffinity: must share node with app=backend
```

If backend runs only in `node-pool=data`, no node belongs to both pools by hostname. Do not tweak selectors blindly: decide whether co-location is truly required or adjust node pool placement deliberately.

### 9.4. Volumes, Zones, and Topology

A PVC backed by a PV constrained to a zone or node can force a Pod onto a subset of nodes. Hard `podAffinity`/`podAntiAffinity` targeting another zone makes scheduling impossible even with spare requests.

Inspect simultaneously:

- Node labels and volume topology.
- `WaitForFirstConsumer`/PV binding if used.
- Pod Events: `FailedScheduling`, `FailedMount`, `FailedAttachVolume`.
- PVC/PV access modes and CSI driver constraints.

Do not treat a single `Insufficient cpu` Event as the sole cause if the scheduler reports multiple blocking reasons.

### 9.5. Priority and Preemption Do Not Guarantee Resolving Anti-Affinity

A Pod with a high `PriorityClass` can trigger preemption in supported scheduler scenarios. However, preemption does not create new nodes or zones, fix wrong labels, or turn an impossible topology configuration into a feasible one.

Be careful pairing hard anti-affinity with critical workloads: forcing a third replica onto a node by evicting another workload does not automatically protect cluster-wide SLOs.

---

## 10. Lab Preparation: Inspect Nodes First, Never Edit Shared Nodes

> The lab uses namespace `pod-placement-lab` and three illustrative Deployments. Never edit node labels or taints, never create public LoadBalancers, and never use PVCs. Perform steps only on a learning cluster or a namespace with explicit permissions. The steps intentionally demonstrate `Pending` Pods under hard constraints in certain configurations; that is a diagnostic observation, not a reason to force nodes.

### 10.1. Verify kubeconfig

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version --client
```

Never assume the right namespace flag compensates for pointing at the wrong cluster context. If the active context points to production, **do not** run the lab there.

### 10.2. Verify Permissions

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n pod-placement-lab
kubectl auth can-i get pods -n pod-placement-lab
kubectl auth can-i get events -n pod-placement-lab
kubectl auth can-i list nodes
```

Some environments withhold `list nodes` from learners. In that case, ask the platform team for topology/capacity details or use a personal cluster for the lab; never attempt to bypass RBAC.

### 10.3. Create a Dedicated Namespace

```bash
kubectl create namespace pod-placement-lab
kubectl get namespace pod-placement-lab
```

If the namespace already exists and ownership is unclear, **do not overwrite or delete it**. Choose another authorized learning namespace and update the name consistently across all manifests and commands.

### 10.4. Inspect Nodes and Topology

```bash
kubectl get nodes -o wide

kubectl get nodes \
  -L kubernetes.io/hostname,topology.kubernetes.io/zone

kubectl get nodes --show-labels
```

Verify:

- At least **one Ready node** can schedule lab Pods.
- Nodes carry `kubernetes.io/hostname`, usually provided by Kubernetes.
- If you plan to test two-replica hard anti-affinity: at least **two eligible nodes** exist, not merely two Node objects.
- Enough CPU/memory requests and quota exist for the tiny lab Pods.
- BusyBox image pulls are permitted; if blocked, substitute an organization-approved image.

**You do not depend on zone labels** to complete the main lab. The first exercise uses hostname, so it can run even on a single-node cluster.

---

## 11. Lab A: One Backend Pod, Frontend Required on the Same Node

Goal:

```text
Backend 1 replica → placed by scheduler on any eligible node
Frontend 2 replicas → required to share hostname with Backend
```

If the cluster has capacity, both frontends will **share the node with backend**. A soft anti-affinity between frontend Pods is declared simultaneously to prove **hard co-location overrides an unsatisfiable preference**.

### 11.1. Complete Manifest `pod-relations.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: placement-backend
  namespace: pod-placement-lab
  labels:
    app: placement-backend
    lab: pod-relations
spec:
  replicas: 1
  selector:
    matchLabels:
      app: placement-backend
      lab: pod-relations
  template:
    metadata:
      labels:
        app: placement-backend
        lab: pod-relations
        role: upstream
    spec:
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "backend pod=$HOSTNAME started"
              while true; do sleep 3600; done
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: placement-frontend
  namespace: pod-placement-lab
  labels:
    app: placement-frontend
    lab: pod-relations
spec:
  replicas: 2
  selector:
    matchLabels:
      app: placement-frontend
      lab: pod-relations
  template:
    metadata:
      labels:
        app: placement-frontend
        lab: pod-relations
        role: client
    spec:
      affinity:
        podAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: placement-backend
                  lab: pod-relations
              topologyKey: kubernetes.io/hostname
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: placement-frontend
                    lab: pod-relations
                topologyKey: kubernetes.io/hostname
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "frontend pod=$HOSTNAME started"
              while true; do sleep 3600; done
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Why use `lab: pod-relations` alongside `app`?

- Reduces accidental matches against Pods from other labs in the same namespace.
- Makes `kubectl -l lab=pod-relations` target just these resources.
- Deployment selectors and Pod template labels align cleanly.
- `podAffinity` and `podAntiAffinity` express relationships via stable labels rather than generated Pod names.

### 11.2. Analyze Both Constraints Precisely

Frontend's hard PodAffinity:

```yaml
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - labelSelector:
        matchLabels:
          app: placement-backend
          lab: pod-relations
      topologyKey: kubernetes.io/hostname
```

This means backend must already have a matching Pod in the selected node's hostname domain (aside from special inter-pod affinity cases; in this lab backend is a single Pod created alongside or before frontend).

Frontend's soft PodAntiAffinity:

```yaml
podAntiAffinity:
  preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        labelSelector:
          matchLabels:
            app: placement-frontend
            lab: pod-relations
        topologyKey: kubernetes.io/hostname
```

This means frontend **prefers** a node without another frontend. Yet all frontends must share the node with the **single backend** under the hard term. Thus the soft preference cannot push the second frontend onto a node lacking backend.

### 11.3. Dry-Run and Apply

```bash
kubectl apply --dry-run=client -f pod-relations.yaml
kubectl apply --dry-run=server -f pod-relations.yaml
kubectl apply -f pod-relations.yaml
```

Server-side dry-run validates schema, RBAC, and admission where available; it **does not actually run the scheduler**, so it does not prove topology or capacity can be satisfied.

Wait for backend:

```bash
kubectl -n pod-placement-lab rollout status \
  deployment/placement-backend --timeout=180s
```

Wait for frontend:

```bash
kubectl -n pod-placement-lab rollout status \
  deployment/placement-frontend --timeout=180s
```

If frontend times out, check Pod Events and node resources first. Even a single-node cluster **can run** all three Pods in this lab, because the anti-affinity is only preferred; two nodes are not required.

### 11.4. Verify Node Placement

```bash
kubectl -n pod-placement-lab get deployments

kubectl -n pod-placement-lab get pods \
  -l lab=pod-relations -o wide

kubectl -n pod-placement-lab get pods \
  -l lab=pod-relations \
  -o custom-columns='NAME:.metadata.name,APP:.metadata.labels.app,NODE:.spec.nodeName,PHASE:.status.phase'
```

Illustrative output:

```text
NAME                              APP                  NODE       PHASE
placement-backend-abc123-x01      placement-backend    worker-a   Running
placement-frontend-def456-y01     placement-frontend   worker-a   Running
placement-frontend-def456-y02     placement-frontend   worker-a   Running
```

Hash suffixes and node names are examples, not fixed values. **All three Pods landing on the same node is expected** when backend has one replica and frontend uses hard affinity by hostname.

### 11.5. Inspect Labels and Affinity of Live Pods

```bash
kubectl -n pod-placement-lab get pods \
  -l lab=pod-relations --show-labels

kubectl -n pod-placement-lab get deployment placement-frontend \
  -o yaml

kubectl -n pod-placement-lab describe deployment placement-frontend
```

If your cluster runs webhooks injecting sidecars or a custom scheduler, live Pods may contain extra fields; always inspect live objects post-admission, not only files on disk.

### 11.6. What Can We Conclude From the Results?

**Proven:**

- The scheduler placed frontend on the node satisfying hard `podAffinity`.
- Preferred anti-affinity is not guaranteed when it conflicts with a hard constraint.
- Labels and hostname topology determine the relationship, not Deployment names or Pod IPs.

**Not yet proven:**

- Frontend actually calls backend successfully over the network.
- Sharing a node improved latency.
- Replicas tolerate a node failure; in fact, both frontends share one node and share that failure risk.
- Hard affinity moves frontend automatically if backend is deleted and recreated on another node.

This is a **scheduling** lab, not a load-balancing or Service connectivity exercise.

---

## 12. Lab B: Hard Anti-Affinity for Two Replicas

The second lab demonstrates **separating replicas of the same workload across two nodes**.

> Run this section only after confirming your lab cluster has at least **two eligible schedulable nodes** with sufficient capacity. On a single-node cluster, the second Pod staying `Pending` is the **expected outcome**; you can study the concept without forcing the cluster or editing labels on shared nodes.

### 12.1. Manifest `hard-spread.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: placement-spread-hard
  namespace: pod-placement-lab
  labels:
    app: placement-spread-hard
    lab: pod-relations
spec:
  replicas: 2
  selector:
    matchLabels:
      app: placement-spread-hard
      lab: pod-relations
  template:
    metadata:
      labels:
        app: placement-spread-hard
        lab: pod-relations
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: placement-spread-hard
                  lab: pod-relations
              topologyKey: kubernetes.io/hostname
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "spread-hard pod=$HOSTNAME started"
              while true; do sleep 3600; done
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

This rule matches only `app=placement-spread-hard` Pods in the new Pod's namespace (by default). It does **not** forbid `placement-backend` or `placement-frontend` Pods on the same node.

### 12.2. Deploy and Observe

```bash
kubectl apply --dry-run=server -f hard-spread.yaml
kubectl apply -f hard-spread.yaml

kubectl -n pod-placement-lab get deployment placement-spread-hard
kubectl -n pod-placement-lab get pods \
  -l app=placement-spread-hard -o wide
```

Wait when the cluster can satisfy it:

```bash
kubectl -n pod-placement-lab rollout status \
  deployment/placement-spread-hard --timeout=180s
```

When two eligible nodes exist, expect:

```text
placement-spread-hard-<hash>-a   worker-a
placement-spread-hard-<hash>-b   worker-b
```

If both Pods somehow run on the same node, **do not immediately declare the rule broken**: check the live Pod spec, `kubernetes.io/hostname` labels, selector scope, admission mutations, scheduling timestamps, and whether the hard rule is still present. On a clean lab with proper hard rules, they normally land in distinct hostname domains.

### 12.3. What If the Cluster Has Only One Node?

One Pod schedules first, and the second Pod stays `Pending`:

```bash
kubectl -n pod-placement-lab get pods \
  -l app=placement-spread-hard -o wide

kubectl -n pod-placement-lab describe pod PENDING_POD_NAME

kubectl -n pod-placement-lab get events \
  --sort-by=.lastTimestamp
```

Events will indicate the Pod did not satisfy pod anti-affinity, though exact wording varies by version and scheduler plugin.

**Do not drop hard anti-affinity just to see `READY 2/2`** if failure-domain isolation is genuinely required. Instead, add nodes, adjust replica counts, or revisit availability design.

### 12.4. Comparing With Preferred Anti-Affinity

If you change:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  - labelSelector:
      matchLabels:
        app: placement-spread-hard
        lab: pod-relations
    topologyKey: kubernetes.io/hostname
```

to:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 100
    podAffinityTerm:
      labelSelector:
        matchLabels:
          app: placement-spread-hard
          lab: pod-relations
      topologyKey: kubernetes.io/hostname
```

The Deployment can place both Pods on a single node when no second eligible node exists. **This is an availability design change**, not just a syntax tweak. In real projects, review it via PR and re-verify scheduling and availability behavior.

---

## 13. An Impossible Problem: Requiring Co-Location With Backend While Separating All Frontends

Suppose:

```text
Backend:
  backend-0 → worker-a

Frontend:
  replicas=2
  hard podAffinity with backend-0 by hostname
  hard podAntiAffinity with other frontends by hostname
```

Conditions:

- Frontend must run on `worker-a` because backend lives only there.
- Two frontends cannot share `worker-a`.
- Other nodes lack backend, failing `podAffinity`.

Expected result:

```text
frontend-0 → worker-a
frontend-1 → Pending
```

**Never add hard rules without verifying that the intersection of constraints remains feasible.**

### 13.1. Eligible Domain Flow

```mermaid
flowchart LR
    ALL["Nodes: A, B, C"] --> AFF["Hard affinity to backend: only A"]
    AFF --> ANTI["Hard anti-affinity with frontend-0 on A"]
    ANTI --> EMPTY["Empty candidate set → frontend-1 Pending"]
    FIX["Solutions"] --> X["Scale backend replicas across multiple nodes"]
    FIX --> Y["Change anti-affinity to preferred"]
    FIX --> Z["Change hard affinity to preferred if locality is just optimization"]
```

A subtle catch: scaling backend from one to two Pods **is not enough if both backends land on the same node**. To unlock more candidate domains, you must also control how backend replicas spread or adjust structural rules.

### 13.2. Choosing Fixes Based on Real Requirements

| Real Goal | Potentially Suitable Design |
| --- | --- |
| Frontend merely **prefers** proximity to backend | Preferred `podAffinity` + anti-affinity as appropriate |
| Frontend **must** share a node with backend, multiple frontends/node acceptable | Hard `podAffinity`, soft anti-affinity |
| Frontend **must** separate across nodes while backend spans multiple nodes | Spread backends + tested hard `podAffinity`/`podAntiAffinity` |
| Balance replicas evenly without tying to backend Pods | Topology spread constraints |
| Isolate apps by resource tier | Dedicated node pools, taints/tolerations, node affinity |
| Survive an entire zone outage | Multi-zone capacity + topology constraints + fault-tolerant app |

Do not prize strict YAML over real availability. A `2/2 Ready` service on one node is exposed to single-node failure, yet a `1/2 Ready` service due to hard anti-affinity may lack serving capacity. Decide based on SLOs and failure models.

---

## 14. Rolling Updates, `maxSurge`, and Anti-Affinity

Anti-affinity directly affects Deployment updates.

### 14.1. How Hard Anti-Affinity Stalls Rollouts

Suppose a Deployment has:

```text
replicas: 3
hard podAntiAffinity: at most one matching Pod per hostname
```

The cluster has exactly three eligible nodes, each running one old Pod. When the Pod template changes, a RollingUpdate may try to **create a new Pod first** before removing an old Pod due to `maxSurge`/`maxUnavailable`.

The new Pod carries the same `app` label as the old Pods, so all three nodes already host Pods matching hard anti-affinity:

```text
Node A: app-v1
Node B: app-v1
Node C: app-v1

New app-v2 Pod → no node has an eligible domain left
```

There is no CPU shortage even if nodes have plenty of free headroom: **the blocker is hard anti-affinity**.

### 14.2. Rollout Strategy Changes Involve Trade-Offs

Suppose:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

The controller tries to keep all three replicas available while surging a new Pod. Yet hard anti-affinity permits at most three Pods across three nodes; without a fourth node, the new Pod stays Pending and the rollout stalls.

Options:

1. **Add nodes/domains** during rollout windows.
2. Allow an appropriate `maxUnavailable` so an old Pod leaves a node before a new Pod schedules, after assessing SLO impact.
3. Use soft anti-affinity or topology spread if strict separation is not mandatory.
4. Use blue/green or canary strategies with dedicated capacity and distinct revision/label scoping.
5. Check `maxSurge`/`maxUnavailable`, `terminationGracePeriodSeconds`, and Pod termination speed before blaming the scheduler.

Never flip `maxUnavailable: 0` to `1` in production if the application cannot tolerate a temporary capacity dip.

### 14.3. Revision Labels and Anti-Affinity

When old and new Pods share `app=web`, a broad anti-affinity selector matching **both revisions** prevents new Pods from co-locating with old Pods during a rollout.

Some Kubernetes versions support fields such as `matchLabelKeys`/`mismatchLabelKeys` to incorporate labels of the Pod being scheduled when scoping revision/tenant matches. Confirm feature support and semantics against your **cluster API/version and feature gates**; never copy advanced fields into production manifests without understanding label lifecycles.

Simpler options include provisioning rollout surge capacity or deciding explicitly whether two revisions may share a node.

### 14.4. `IgnoredDuringExecution` During Rolling Updates

Once a new Pod is placed, removing old Pods does not trigger the scheduler to relocate the new Pod just to re-optimize affinity. Workload controllers replace Pods during rollouts, while the scheduler only places **new Pods awaiting scheduling**.

There is no "continuous automatic rebalancing" simply from enabling preferred `podAntiAffinity`.

---

## 15. `topologySpreadConstraints`: When the Goal Is Even Distribution

`PodAntiAffinity` excels at expressing **avoiding Pods with certain labels**. When the goal is spreading replicas relatively evenly across domains, `topologySpreadConstraints` is usually the cleaner tool.

### 15.1. Zone Spread Example

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: web
```

This is a **Pod spec snippet** placed inside a Deployment's `spec.template.spec`. Fields:

- `maxSkew: 1`: maximum allowed difference across domains under skew rules.
- `topologyKey`: distribution domain, here the zone.
- `whenUnsatisfiable: DoNotSchedule`: scheduler refuses placement if it would violate the skew limit.
- `labelSelector`: set of Pods counted when computing distribution.

Do not assume this manifest works unless nodes actually carry zone labels and enough eligible domains exist. Review `minDomains` and node inclusion policies as needed for your cluster version when topologies are complex.

### 15.2. Soft Spread

You can set:

```yaml
whenUnsatisfiable: ScheduleAnyway
```

Then the scheduler favors placements reducing skew while still permitting scheduling when even spread cannot be maintained. Like soft anti-affinity, this is not a hard distribution guarantee.

### 15.3. Quick Comparison

| Requirement | PodAntiAffinity | Topology Spread |
| --- | --- | --- |
| Avoid sharing a node with `app=database` Pods | Expressed directly via selector | Not its primary use case |
| Put each web replica on a different node if enough nodes exist | Hard anti-affinity works | Possible with appropriate skew/eligible-domain rules |
| Balance 10 Pods across 3 zones | Hard zone anti-affinity is too strict | Usually better suited |
| Prefer separate nodes yet keep running on small clusters | Preferred anti-affinity | `ScheduleAnyway` spread |
| Express relationships to a *different* workload | Pod affinity/anti-affinity | Spread mainly counts the selector's own Pod group |
| Bound numerical imbalance across domains | No `maxSkew` | Has `maxSkew` |

Mechanisms can be combined, though stacking hard constraints increases Pending risks and rollout friction. **Test feasibility before deploying.**

---

## 16. Using Affinity With StatefulSets, Jobs, and Other Workloads

### 16.1. StatefulSets and Stateful Members

A StatefulSet creates `db-0`, `db-1`, `db-2`, each with its own PVC and potentially participating in replication/quorum.

`podAntiAffinity` by hostname helps reduce the chance of multiple replicas sharing one node. However:

- Stable ordinals do not pin Pods to fixed nodes forever.
- PVC/PV topology can prevent a member from scheduling onto another node or zone.
- Quorum and leadership are not inferred by Kubernetes from labels.
- Hard anti-affinity on a cluster with too few nodes prevents the StatefulSet from reaching desired replicas.
- When Pods replace, storage detach/attach and data catch-up can lengthen startup.

**Anti-affinity reduces correlated infrastructure failures; it does not replace database replication and failover design.**

### 16.2. Jobs/CronJobs and Workers

For a Job with `parallelism: 10`, operators may want Pods spread across nodes to reduce resource contention. Soft anti-affinity on Job labels or topology spread can help.

However:

- Actual node counts must be sufficient.
- Hard one-Pod-per-node can prevent the Job from reaching full concurrency.
- A Job without enough slots may still finish over time at lower effective parallelism, depending on the workload.
- Do not confuse `parallelism` with node count.
- If tasks need local data or GPUs, node affinity and volume topology dominate.

### 16.3. DaemonSets Have a Different Goal Than Anti-Affinity

DaemonSet runs its own controller to place one Pod on each eligible node per policy. Do not create a Deployment with hard anti-affinity expecting it to act like a DaemonSet or automatically place one Pod on **every** node.

If you need a node-level agent on every node, use a **DaemonSet** with appropriate node constraints and tolerations.

### 16.4. CNI/Service Do Not Enforce Placement

NetworkPolicy and Services govern traffic, not Pod co-location or zone placement. A Service having Endpoints across multiple zones does not prove Pods are properly spread; inspect `NODE` and node labels.

If the goal is cutting cross-zone traffic costs, measure **traffic paths, Service routing policies, actual latency, and locality settings** alongside backend health; `podAffinity` is only one piece.

---

## 17. Important Scheduling Edge Cases

### 17.1. Reference Pod Deleted After New Pod Was Scheduled

If frontend has `required` affinity to backend on Node A, and backend is later deleted and recreated on Node B:

- Frontend running on Node A is **not automatically evicted or moved** due to `IgnoredDuringExecution`.
- The new backend runs on Node B.
- The "same-node" relationship is no longer satisfied.
- The scheduler enforces the rule for **newly created frontend Pods**, without rebalancing older ones.

If business logic strictly requires continuous co-location, you need a controller or operational workflow to recreate Pods or handle coordination; affinity alone does not preserve the invariant across subsequent changes.

### 17.2. Pod Labels Mutated While Running

If the backend Pod loses its `app=placement-backend` label, older frontends keep running. New frontends will fail to find a matching backend and go `Pending`.

Therefore, Pod labels referenced by scheduling are **configuration contracts**. Never edit labels on running Pods casually when other workloads depend on them.

### 17.3. Self-Affinity and the "First Pod" Case

A Pod group having **hard pod affinity with itself** looks circular: the first Pod has no existing peer to match. Kubernetes scheduler handles **first-Pod self-affinity** specially under appropriate conditions so a self-affine group does not deadlock naturally.

Still, do not assume every dependency cycle resolves itself. If workload A hard-affines to B and B hard-affines to A while both target a **different** nonexistent workload, neither can schedule. Design a bootstrap seed or make one side preferred.

### 17.4. A `Pending` Pod Is Not Always Caused by Affinity

A Pod in `Pending` state may be waiting because:

- The scheduler found no node meeting CPU/memory requests.
- Node affinity or `nodeSelector` does not match.
- An untolerated `NoSchedule` taint blocks placement.
- Pod affinity/anti-affinity is unsatisfied.
- PVC/PV topology is incompatible.
- The scheduler hasn't processed it yet or binding failed.
- Admission/Quota blocked Pod creation in the controller (in which case the Pod object **might not exist**).

Read Events and the `PodScheduled` condition to isolate the failing layer rather than guessing from the lesson title.

---

## 18. Performance, Large Scale, and Label Governance

### 18.1. Inter-Pod Affinity Has Computational Cost

Unlike checking a simple node label, inter-pod affinity can require scanning many Pods and topology domains to evaluate relationships.

In very large clusters or with complex rules:

- Many PodSelectors and broad namespace scopes increase scheduling overhead.
- Hard anti-affinity across many groups sharply shrinks candidate node sets.
- Cross-namespace selectors create hard-to-debug coupling.
- Stale rules left on workloads keep adding scheduling latency.

Kubernetes documentation recommends watching the performance impact of inter-pod affinity/anti-affinity in clusters with hundreds of nodes or more. Small rules aren't automatically problematic, yet you should monitor scheduling latency and consult your platform team.

### 18.2. Designing Labels for Placement

Prefer structured labels such as:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/component: api
    app.kubernetes.io/instance: checkout-prod
    placement.example.invalid/group: checkout-api
```

Keys may vary by organization. What matters is:

- Clear ownership and change control.
- Avoiding overly generic selectors like `app=web` when multiple teams share a namespace.
- Never putting misleading topology claims into Pod labels.
- Separating labels used for Service selectors, controller selectors, and scheduling.
- Verifying release/version changes won't break or mis-match selectors.

### 18.3. Label Mutation and Security

Permission to edit Pod or Namespace labels can alter placement outcomes for other workloads. User-controlled labels are **unsuitable as a security boundary** if a workload can apply a label to get selected or pull another workload next to it.

In multi-tenant clusters, enforce RBAC, admission policies, namespace ownership, and label validation. For strong isolation, use dedicated node pools, hardware/namespace boundaries, and network policies.

### 18.4. Scheduler Profiles and Provider Differences

Scoring/filtering plugins, custom scheduler profiles, admission controls, and cluster policies affect which exact node wins, especially with **preferred** affinity.

Never assert "`weight: 100` will definitely beat another preference" without inspecting the scheduler profile. To explain an outcome:

1. Check the live post-admission Pod spec.
2. Check node labels and constraints.
3. Inspect Pod Events and `schedulerName`.
4. Compare against actual cluster controller/policy behavior.
5. Test on a lab with production-equivalent topology before rollout.

---

## 19. Troubleshooting: Read Root Causes Instead of Guessing

### 19.1. Standard Investigation Commands

```bash
# Confirm the right cluster and namespace
kubectl config current-context

# View Pods and where they bound
kubectl -n pod-placement-lab get pods -o wide
kubectl -n pod-placement-lab get deployments

# Inspect a specific Pod
kubectl -n pod-placement-lab describe pod POD_NAME
kubectl -n pod-placement-lab get pod POD_NAME -o yaml

# View node topology
kubectl get nodes \
  -L kubernetes.io/hostname,topology.kubernetes.io/zone

# View events in the lab namespace
kubectl -n pod-placement-lab get events \
  --sort-by=.lastTimestamp
```

Replace `POD_NAME` with the real Pod name, especially when a Deployment appends a hash/suffix. Do not rely on fake names from illustrative snippets.

### 19.2. Pod Fields to Inspect

```yaml
spec:
  schedulerName: default-scheduler
  nodeName: worker-a
  affinity:
    podAffinity: ...
    podAntiAffinity: ...
status:
  conditions:
    - type: PodScheduled
      status: "True"
```

This is an **illustrative snippet**, not a standalone manifest. When unscheduled, `.spec.nodeName` is empty and `PodScheduled` is `False` with an explanatory reason/message.

Inspect:

- `spec.affinity`: actual post-admission rules.
- `metadata.labels`: labels on the Pod itself.
- `spec.nodeName`: bound node, if present.
- `status.conditions`: scheduling condition status.
- Events: scheduler messages for each attempt.
- Node labels/taints and allocated resource requests.
- Other Pods already running on candidate nodes.

### 19.3. Symptom → Investigation Table

| Symptom | Likely Checks | Tools / Hints |
| --- | --- | --- |
| Frontend hard-affinity Pending | Backend Pod unscheduled or selector mismatch | `get pods --show-labels`, `describe frontend` |
| Backend exists yet frontend stays Pending | Backend in different namespace, wrong selector scope | `namespaces`, `namespaceSelector`, Pod labels |
| Node has CPU yet Pod cannot place | Hard affinity selects a different node | Compare backend topology and candidate nodes |
| Preferred affinity not satisfied | Scheduler weighs other scoring plugins | `get pod -o yaml`, node constraints; may be expected |
| Two frontends share a node despite preferred anti-affinity | Preferred is non-binding or overridden by hard co-location | Compare hard affinity and node placement |
| Hard anti-affinity shows only `1/2 Ready` | Only one eligible node or capacity shortage | Count eligible hostnames and Events |
| Three replicas on two zones, hard zone anti-affinity | Insufficient zone domains | Zone labels, revise strategy/scale |
| Rollout v2 Pod Pending while v1 Pods stay Ready | `maxSurge` + hard anti-affinity / domain shortage | `describe deployment`, RS and Pod Events |
| Old Pod stays running after backend moved nodes | `IgnoredDuringExecution` | Check current `NODE` of both workloads |
| Matches another team's workload | Overly broad selector or open namespace scope | Labels, `namespaceSelector` |
| Rule rejected by API | Invalid YAML schema or admission topology restriction | `apply --dry-run=server`, error message |
| Pod Pending due to taint | Node carries untolerated taint | `describe node`, Pod tolerations |
| Pod Pending due to PV/CSI | Volume topology or PV node affinity | Pod Events, PVC/PV |
| HPA scales up yet new replicas go Pending | Hard anti-affinity lacks domains | Node count, HPA desired, `PodScheduled` |
| Node labels changed, Pod did not relocate | Scheduler evaluates rules at placement time | `IgnoredDuringExecution` |
| Missing `kubernetes.io/hostname` on nodes | Missing or invalid node topology label | `kubectl get nodes -L ...` |
| Existing Pod's hard anti-affinity blocks a new Pod | Existing Pod anti-affinity rules | Inspect affinity on both Pod groups |
| `kubectl get pods` doesn't show expected Pod | Controller failed Pod creation due to quota/admission | `describe deployment/replicaset`, Events |

### 19.4. Sequential Diagnostic Workflow

```mermaid
flowchart TD
    A["Pod Pending?"] --> B{"Does Pod object exist?"}
    B -->|No| C["Controller Events / admission / ResourceQuota"]
    B -->|Yes| D{"PodScheduled condition?"}
    D -->|True| E["Check image, CNI, volume, kubelet, and startup"]
    D -->|False| F["Read FailedScheduling reason"]
    F --> G{"Affinity/anti-affinity?"}
    G -->|Yes| H["Check Pod labels, namespace scope, topologyKey, and nodes"]
    G -->|No| I["Requests, node affinity, taints, PV, priority"]
    H --> J["Compute intersection of nodes passing all hard constraints"]
    J --> K{"Any eligible node?"}
    K -->|No| L["Revise design/capacity via review"]
    K -->|Yes| M["Check capacity, scheduler profile, and sync state"]
```

### 19.5. Do Not Stop at `kubectl describe deployment`

Deployment status shows desired/ready replicas, while details on **why a Pod failed to schedule** live on Pod Events and scheduler messages. Inspect the ReplicaSet and specific Pod:

```bash
kubectl -n pod-placement-lab describe deployment placement-frontend
kubectl -n pod-placement-lab get replicaset
kubectl -n pod-placement-lab describe pod PENDING_POD_NAME
```

If admission blocked Pod creation, ReplicaSet Events are more informative because **no Pod exists yet**.

### 19.6. Snapshot Pod Placement When Comparing

During scaling or rollout checks:

```bash
kubectl -n pod-placement-lab get pods \
  -l lab=pod-relations -o wide

kubectl get nodes \
  -L kubernetes.io/hostname,topology.kubernetes.io/zone
```

Record timestamps and Pod UIDs/names for deeper investigations. Replacement Pods share the same app label while having different UIDs and `NODE` assignments; never assume a snapshot at `t1` reflects placement history at `t0`.

---

## 20. Operational Design: Matching Constraints to Workloads

### 20.1. Define Your Failure Model Before Adding Affinity

Questions to answer first:

1. What is the real failure domain: container, Pod, node, rack, or zone?
2. What is the minimum number of replicas needed to survive losing one domain?
3. How many **eligible** domains currently exist, excluding nodes lacking CPU/PVC/topology?
4. Is co-location **functionally mandatory** or merely a latency optimization?
5. Are there data sources, leaders, or quorums where zone separation alone still isn't HA?
6. Under capacity loss, do you prioritize **running all Pods** or **enforcing strict distribution**?
7. Do rolling updates have enough surge capacity under hard anti-affinity?
8. Can other controllers/operators modify workloads or Pod labels?
9. Have node/zone outages and real capacity been tested?
10. Who owns the rule and responds when it causes Pending Pods?

Never add `required` simply because YAML looks like a "best practice." Hard constraints carry long-term availability and operational trade-offs.

### 20.2. Selection Matrix

| Goal | Starting Recommendation | Required Evidence |
| --- | --- | --- |
| API replicas prefer separate nodes yet must run on small clusters | Preferred `podAntiAffinity` by hostname | Test on single-node cluster |
| Every replica strictly on a separate node to cut correlated failures | Hard `podAntiAffinity` by hostname | Enough eligible nodes including rollout surge |
| Spread many replicas relatively evenly across zones | Topology spread constraints | Skew, eligible zones, SLOs |
| Worker strictly on same node as upstream Pod | Hard `podAffinity` by hostname | Stable upstream placement and capacity |
| Worker prefers proximity to cache while able to run elsewhere | Preferred `podAffinity` | Latency benchmarks |
| Restrict Pod to SSD/GPU nodes | Node affinity/selector plus device resource requests | Node labels, device plugin, allocatable |
| Isolate team workloads for security | Dedicated nodes, taints/RBAC/network policy | Threat model and policy enforcement |
| Zonal PVC attached | Storage topology / volume-aware scheduling | PV/PVC, CSI constraints |
| One agent on every node | DaemonSet | Agent health, node eligibility |

### 20.3. Pre-Production Manifest Review

- Does `labelSelector` target the exact Pod group without matching unrelated workloads?
- Is the namespace scope accurate?
- Does the `topologyKey` node label exist across all candidate nodes?
- Is `required` truly functionally mandatory rather than an optimization?
- Is `preferred.weight` understood as scoring preference rather than a hard guarantee?
- Do requests, taints, node affinity, and PVC topology leave a non-empty intersection?
- Are there enough nodes/zones for max replicas, HPA peaks, and rolling updates?
- Do Pod labels stay stable across revisions?
- Does the app handle cross-node/cross-zone networking and reconnects?
- Are alerts set up for Pending/`FailedScheduling` and rollout progress?
- Is there a constraint rollback plan if capacity tightens?
- Is there an owner and outage runbook for the policy?

### 20.4. Post-Rollout Verification

Look beyond `kubectl rollout status`:

```bash
kubectl -n pod-placement-lab get deployments
kubectl -n pod-placement-lab get pods -o wide
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone
```

In production, also track Pod counts per zone, Service endpoint availability, error rates, latency, resource pressure, scheduler latency, and node/zone incidents. **Placing Pods in the right topology does not by itself prove the application meets its SLOs.**

---

## 21. Practice Scenarios

### Exercise 1 — Same Node as Cache

A backend cache has a Pod on `worker-b`; frontend has hard `podAffinity` by `kubernetes.io/hostname` matching the cache selector.

**Question:** Which node is frontend placed on considering affinity alone?

**Answer Hint:** The node sharing the cache's hostname domain—normally `worker-b`—though it must still pass resource requests, taints, node affinity, and other constraints.

### Exercise 2 — Two Replicas on One Node

A Deployment has two replicas and hard `podAntiAffinity` for `app=web` by hostname on a cluster with only one schedulable node.

**Question:** How many Pods can run?

**Answer Hint:** Normally one Pod schedules while the second stays Pending. Do not weaken the hard rule if failure isolation is mandatory.

### Exercise 3 — Two Zones, Three Replicas

Nodes span zones A and B; a three-replica Deployment uses hard `podAntiAffinity` by zone.

**Question:** Are all three Pods guaranteed to become Ready?

**Answer Hint:** No. With only two eligible zones, one replica lacks a third zone satisfying the hard rule.

### Exercise 4 — Preferred Weight 100

A Pod prefers co-location with cache using `weight: 100`, yet gets placed in a zone without the cache.

**Question:** Is the scheduler necessarily buggy?

**Answer Hint:** No. Preferred is scoring; another node can win after other plugins and constraints are evaluated.

### Exercise 5 — Different Namespaces

Frontend is in `shop` and backend is in `data`, carrying matching labels, yet `PodAffinityTerm` leaves namespace fields unset.

**Question:** Why is frontend Pending?

**Answer Hint:** By default it searches only within frontend's namespace. Expand scope deliberately if needed.

### Exercise 6 — `namespaceSelector: {}`

A Pod has hard affinity to `app=cache` with an empty `namespaceSelector`.

**Question:** Can another team's namespace affect its placement?

**Answer Hint:** Yes, because an empty `namespaceSelector` matches all namespaces; prefer explicit namespace labels or `namespaces` lists.

### Exercise 7 — Backend Moves Nodes, Frontend Stays Put

A backend Pod on Node A is replaced and lands on Node C; frontend was previously placed on Node A via hard affinity.

**Question:** Why is frontend still running on Node A?

**Answer Hint:** `IgnoredDuringExecution` does not evict existing Pods when relationships change.

### Exercise 8 — HPA Scales Replicas Without Reaching Ready

HPA scales from 3 to 5; hard anti-affinity permits one replica per node, and only four eligible nodes exist.

**Question:** Does HPA create physical node capacity?

**Answer Hint:** No. HPA raises desired replicas; the scheduler still needs nodes. Add nodes or revise policy.

### Exercise 9 — Rolling Update Blocked

Three `v1` Pods occupy all three hostname domains under hard anti-affinity; Deployment uses `maxSurge: 1`, `maxUnavailable: 0`.

**Question:** Why is the `v2` Pod Pending despite ample CPU/memory?

**Answer Hint:** All nodes already host matching Pods; the new Pod cannot co-locate, while the controller avoids removing an old Pod first.

### Exercise 10 — Conflicting Node Affinity and PodAffinity

Node A hosts cache and has `pool=data`; frontend is constrained to `pool=web` while requiring hard `podAffinity` to cache by hostname.

**Question:** Does the scheduler have any eligible node?

**Answer Hint:** No, if no node has both `pool=web` and the cache's hostname. Revisit locality or node pool design.

### Exercise 11 — Workload Unsuited for Hard Anti-Affinity

A short-lived Job has `parallelism=100` on a 20-node cluster.

**Question:** Is hard one-Pod-per-node appropriate?

**Answer Hint:** It caps concurrency; consider soft anti-affinity, topology spread, or aligning Job parallelism with real capacity.

### Exercise 12 — Multiple Backends Across Multiple Nodes

Backend has three Pods across three distinct nodes; frontend uses hard `podAffinity` to `app=backend` by hostname.

**Question:** Must frontend share a node with **all three** backends?

**Answer Hint:** No; matching one term against a single qualifying domain suffices. If a specific member is required, tighten the selector.

### Exercise 13 — Missing Zone Labels

A bare-metal cluster lacks `topology.kubernetes.io/zone`. You apply zone anti-affinity and Pods fail to schedule as expected.

**Question:** What should you fix?

**Answer Hint:** Inspect actual topology and ask the platform team to manage accurate node labels. Never invent fake zone labels just to make Pods run.

### Exercise 14 — Hard Affinity Satisfied Yet App Returns 503

Frontend lands on the same node as the backend Pod, yet calling the backend Service returns 503.

**Question:** Is affinity broken?

**Answer Hint:** Insufficient evidence. Affinity governs placement, not readiness, Service endpoints, network routes, or backend health.

### Exercise 15 — Using PodAntiAffinity for Secret Isolation?

**Answer Hint:** No. It does not control RBAC, NetworkPolicy, ServiceAccounts, host access, or tenant isolation.

---

## 22. Self-Assessment Questions and Answers

**1. Whose labels does Pod affinity evaluate?**  
It selects **other Pods** via `labelSelector`, then inspects topology labels on the nodes hosting matching Pods.

**2. Are Node affinity and Pod affinity the same?**  
No. Node affinity evaluates node labels directly; Pod affinity finds matching Pods and checks their nodes' topology domains.

**3. What relationship does `topologyKey: kubernetes.io/hostname` represent?**  
Normally **same node / different node**, assuming every node has a distinct, accurate hostname label.

**4. Does `topologyKey: topology.kubernetes.io/zone` force sharing the exact same node?**  
No. It checks same/different **zone**; multiple nodes can share a zone.

**5. Does `requiredDuringSchedulingIgnoredDuringExecution` evict Pods when topology changes?**  
No. It is enforced at scheduling time; afterward it does not trigger eviction simply because affinity stops matching.

**6. Does `preferred...weight: 100` guarantee the scheduler picks the preferred node?**  
No. It is a scoring preference evaluated alongside other plugins and factors.

**7. Why did both frontends in Lab A land on the same node despite preferred anti-affinity?**  
Because hard `podAffinity` restricted them to the single hostname running backend; soft anti-affinity cannot override a hard constraint.

**8. With hard anti-affinity separating replicas by hostname, how many nodes are needed for three replicas?**  
Normally at least **three eligible hostname domains** with enough capacity; Node object count alone does not equal eligible node count.

**9. When no namespace is listed in PodAffinityTerm, what is the default scope?**  
The namespace of the Pod being scheduled.

**10. Does `namespaceSelector` match Pod labels or Namespace labels?**  
It matches **Namespace labels**; `labelSelector` matches **Pod labels**.

**11. What does `namespaceSelector: {}` normally mean?**  
It selects all namespaces as an empty LabelSelector when configured that way.

**12. If backend is not scheduled yet, can frontend with hard `podAffinity` still be placed?**  
No. There is no matching Pod with a topology domain yet, so frontend must wait.

**13. Does a Running frontend Pod guarantee the backend application is Ready?**  
No. Affinity does not replace readiness/liveness probes, Services, or connectivity checks.

**14. Can `nodeAffinity` and `podAffinity` be combined?**  
Yes, though hard constraints must have a **non-empty intersection of eligible nodes**; conflicts cause Pending.

**15. Why can hard `podAntiAffinity` block a rolling update with `maxSurge: 1`?**  
Old Pods occupy all topology domains; the new Pod sharing the selector has no eligible domain left until a new node arrives or an old Pod terminates.

**16. Does StatefulSet `podManagementPolicy: Parallel` alter `podAffinity` semantics?**  
No. It governs Pod creation/deletion ordering in StatefulSets, not scheduler `required`/`preferred` semantics.

**17. When the goal is distributing ten Pods relatively evenly across three zones, which mechanism should be considered?**  
`topologySpreadConstraints` with appropriate skew and domain policies, rather than one-Pod-per-zone hard anti-affinity.

**18. If a Pod hits `FailedScheduling`, what should you read first?**  
`kubectl describe pod`, `PodScheduled` condition, Events, live Pod spec, and node labels/resources.

**19. Does anti-affinity guarantee complete safety against node or zone outages?**  
Not completely. It affects placement only; availability still depends on replica count, health, storage, quorum, networking, and recovery capacity.

**20. When is soft `podAffinity` better than hard?**  
When co-location only optimizes latency/cost and the application still works from another node or zone.

**21. Does adding a third node always unblock a Pending Pod affected by affinity?**  
No. The new node must also carry right topology labels, capacity, tolerated taints, node affinity match, volume topology, and all other hard constraints.

**22. Why avoid a broad selector like `app=api` in multi-tenant clusters?**  
It can inadvertently match unrelated Pods, creating placement coupling and affecting scheduling across teams.

---

## 23. Summary, Verification Workflow, and Lab Cleanup

### 23.1. Core Quick Reference

| You Want To... | Use... | Evidence |
| --- | --- | --- |
| Place a Pod near a backend workload | `podAffinity` | Pod labels, node topology, `NODE` |
| Avoid co-locating with another workload | `podAntiAffinity` | Pod labels and `NODE`/zone |
| Enforce a hard constraint at schedule time | `requiredDuringSchedulingIgnoredDuringExecution` | Pod `Pending` if no eligible node exists |
| Suggest a placement preference | `preferredDuringSchedulingIgnoredDuringExecution` + `weight` | Node scoring; may not always be honored |
| Same node | `topologyKey: kubernetes.io/hostname` | Node hostname label |
| Same/different zone | `topologyKey: topology.kubernetes.io/zone` | Node zone label |
| Scope within same namespace | Leave namespace scope unset | Matching Pods in same namespace |
| Scope to specific namespaces | `namespaces` or `namespaceSelector` | Namespace metadata/labels |
| Balance replica counts across zones | `topologySpreadConstraints` | Skew and eligible domains |
| Diagnose Pending Pods | Read `FailedScheduling` and compute hard constraint intersection | Events, live spec, node capacity |

### 23.2. Quick Verification Workflow

```text
1. Identify the real goal: latency, failure domain, HA, cost?
2. Choose Pod labels and namespace scope to avoid accidental matches
3. Pick accurate topologyKey: hostname or zone with real labels
4. Decide hard vs. preferred based on SLO and fallback needs
5. Calculate eligible nodes combining requests, taints, PVC, and node affinity
6. Check peak scale, HPA, and rolling update maxSurge
7. Dry-run schema/admission, apply in lab, inspect PodScheduled/Events
8. Cross-check each Pod's node against topology/node labels
9. Test app, Service, readiness, and fault tolerance independently of placement
10. Document manifest source, monitoring, runbooks, and rollback plan
```

### 23.3. Clean Up Lab Resources

Verify cluster, namespace, and resources before deleting:

```bash
kubectl config current-context

kubectl -n pod-placement-lab get deployments,pods,services
kubectl -n pod-placement-lab get persistentvolumeclaims
```

Delete only this lesson's Deployments:

```bash
kubectl -n pod-placement-lab delete deployment placement-backend
kubectl -n pod-placement-lab delete deployment placement-frontend
kubectl -n pod-placement-lab delete deployment placement-spread-hard \
  --ignore-not-found
```

Only if the namespace **was created solely by you and holds no shared resources or data to keep**, delete the namespace:

```bash
kubectl delete namespace pod-placement-lab
```

**Warning:** Deleting a namespace deletes all namespaced resources inside it, including resource types omitted by `kubectl get all`. Never run this on shared/production namespaces or delete data workload PVCs/PVs outside a plan.

### 23.4. Conclusion

**Pod affinity** expresses "place near Pods with trait X"; **pod anti-affinity** expresses "avoid sharing a topology domain with Pods with trait X." Both mechanisms rely on **Pod labels, namespace scope, and node topology labels**, not Deployment or Service names. `required` is a mandatory scheduling constraint; `preferred` is scoring that may not be satisfied; `IgnoredDuringExecution` does not rebalance already-running Pods.

For workloads needing HA, treat placement as **one layer of resilient design**, alongside replica counts, capacity, storage/quorum, Service endpoints, readiness, observability, and rollout strategies. Unsatisfiable hard constraints leave Pods Pending—especially during HPA scale-ups or rolling update surges. Pick the right tool for the job: **`podAffinity` to co-locate with other workloads, `podAntiAffinity` to stay apart from other workloads, `nodeAffinity` to filter nodes, and `topologySpreadConstraints` to spread evenly**.

### References

- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — Pod affinity, anti-affinity, node affinity, and scheduling constraints.
- [Inter-Pod Affinity and Anti-Affinity](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/#inter-pod-affinity-and-anti-affinity) — Hard/preferred terms, `namespaceSelector`, `topologyKey`.
- [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/) — Skew, eligible domains, zone/node spreading.
- [Kubernetes Scheduler](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) — Filter and score.
- [Well-Known Labels, Annotations and Taints](https://kubernetes.io/docs/reference/labels-annotations-taints/) — Topology/hostname labels.
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) — Interaction with eligible nodes.
- [Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — Requests and node capacity.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rolling updates, surge, and Pod templates.
- [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — Pod identity and scheduling in stateful workloads.
- [Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — PDBs and voluntary disruptions.
- [kubectl describe](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_describe/) — Viewing Pod Events and scheduler messages.
