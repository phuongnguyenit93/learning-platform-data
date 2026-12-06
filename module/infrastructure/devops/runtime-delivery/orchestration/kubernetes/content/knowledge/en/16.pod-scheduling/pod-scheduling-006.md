# TopologySpreadConstraints for Distributing Pods Across Nodes or Zones

A Deployment has six replicas, yet all six Pods accidentally land on the same worker node. When that node fails, all six replicas go down together. In another case, six Pods land on three different nodes, but all three nodes sit in the same availability zone. When that zone goes down, nearly the entire service is impacted.

**TopologySpreadConstraints** help the Kubernetes scheduler spread **new Pods** across infrastructure domains (*topology domains*) such as nodes or zones, rather than focusing only on replica count. They let you specify **the allowed Pod count skew** and choose whether to enforce a **hard constraint** or a **soft preference** when the cluster lacks enough places to put them.

This lesson belongs to the **Pod Scheduling** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pod orchestration, Deployments, and Services with networking, storage, scheduling, RBAC, and autoscaling under **desired state** principles and safe operations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **topologyKey**, **topology domain**, **labelSelector**, **maxSkew**, and **whenUnsatisfiable**.
- Create constraints spreading Pods by **kubernetes.io/hostname** and **topology.kubernetes.io/zone**.
- Distinguish **DoNotSchedule** from **ScheduleAnyway**, and describe what happens when the cluster lacks nodes or zones.
- Compute **skew** in a three-zone example, including when one zone currently has zero Pods.
- Understand **minDomains** and the concept of **eligible domains**.
- Understand **nodeAffinityPolicy**, **nodeTaintsPolicy**, and **matchLabelKeys** when supported by the cluster.
- Combine node/zone spreading with resource requests, node affinity, taints/tolerations, Pod anti-affinity, and PVC topology.
- Predict interactions with Deployment RollingUpdates, HPA, Cluster Autoscaler, and losing a zone.
- Practice with a Deployment in a lab namespace, observing Pod distribution across nodes without modifying node labels or taints.
- Diagnose Pending Pods and distinguish topology spread failures from resource shortages or other constraints.

## 2. Why Are Multiple Replicas Not Enough to Guarantee Distribution?

**Deployment.spec.replicas: 4** means the controller desires four Pods. It **does not automatically ensure** those four Pods run on four nodes or span two zones.

~~~text
Case A - no distribution constraint:

Zone east
  Node east-1: api-1, api-2, api-3, api-4

Zone west
  Node west-1: no API Pods

If east-1 or all of zone east fails, all replicas are affected.
~~~

~~~text
Case B - distributed across fault domains:

Zone east
  Node east-1: api-1
  Node east-2: api-2

Zone west
  Node west-1: api-3
  Node west-2: api-4

Losing one node or one zone does not necessarily knock out all replicas.
~~~

**Topology spread** governs *where Pods are placed*; it does not make a service fully highly available by itself. Even with evenly spread Pods, a shared database, bad readiness configuration, DNS, load balancer, or storage can still become a single point of failure.

Deployments, Services, PDBs, Ingress, and the application itself must all work together to survive faults in the target domain.

## 3. Topology Domains and Node Labels

A **topology domain** is the set of nodes sharing **the same value for the node label** selected by **topologyKey**.

| topologyKey | Domain Represented | Use Case |
| --- | --- | --- |
| **kubernetes.io/hostname** | One node by hostname label | Balance Pods across nodes |
| **topology.kubernetes.io/zone** | One availability zone | Balance Pods across zones |
| **topology.kubernetes.io/region** | One region | When multi-region architecture genuinely applies |
| **infra.example.com/rack** | One rack from a custom node label | When racks are managed failure domains |

Suppose node labels are:

~~~text
node-a: hostname=node-a, zone=east
node-b: hostname=node-b, zone=east
node-c: hostname=node-c, zone=west
~~~

With **topologyKey=kubernetes.io/hostname**, there are three domains; with **topologyKey=topology.kubernetes.io/zone**, there are two domains.

~~~mermaid
flowchart TD
    C["Cluster"] --> E["Zone east"]
    C --> W["Zone west"]
    E --> A["Node a"]
    E --> B["Node b"]
    W --> D["Node c"]
    A --> P1["Pod api-1"]
    B --> P2["Pod api-2"]
    D --> P3["Pod api-3"]
~~~

Inspect labels on a **real cluster** rather than guessing from node names:

~~~bash
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone
kubectl get nodes --show-labels
kubectl get nodes -l 'topology.kubernetes.io/zone'
~~~

Bare-metal or test clusters may **lack zone labels**. Nodes missing `topologyKey` cannot serve as a domain as designed. Node labels must also **reflect real physical fault domains**: giving two independent racks the same zone label distorts spread calculations away from true fault tolerance.

### 3.1. Node or Zone?

- To reduce risk from losing one node: `topologyKey` **kubernetes.io/hostname**.
- To reduce risk from losing an availability zone: `topologyKey` **topology.kubernetes.io/zone**.
- For both: combine constraints with appropriate evaluation of priorities.
- For strictly one agent per node: normally use a **DaemonSet**, not just a Deployment with topology spread.

A Pod on **node-a** counts toward both hostname domain **node-a** and zone domain **east**. A single Pod contributes to counts across multiple constraints simultaneously.

## 4. Structure of topologySpreadConstraints

A constraint inside **Pod.spec**:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: checkout-api
~~~

| Field | Role |
| --- | --- |
| **maxSkew** | Maximum allowed Pod count imbalance per constraint semantics; must be a positive integer |
| **topologyKey** | Node label key used to partition domains |
| **whenUnsatisfiable** | **DoNotSchedule** or **ScheduleAnyway** |
| **labelSelector** | Selects which Pods are counted when calculating spread |
| **minDomains** | Minimum number of eligible domains; alters the global minimum calculation when domains are lacking |
| **nodeAffinityPolicy** | How `nodeSelector`/`nodeAffinity` affect eligible domains |
| **nodeTaintsPolicy** | How taints/tolerations affect eligible domains |
| **matchLabelKeys** | Adds Pod selection conditions based on label values from the Pod being scheduled |

Support for advanced fields depends on Kubernetes version. Always verify against your **cluster API server/scheduler**; examples here focus on core semantics.

### 4.1. labelSelector Selects Pods, topologyKey Selects Nodes

~~~yaml
topologyKey: topology.kubernetes.io/zone
labelSelector:
  matchLabels:
    app.kubernetes.io/name: checkout-api
~~~

- **topologyKey** reads **Node labels**, identifying domains like `east`/`west`.
- **labelSelector** reads **Pod labels**, identifying which Pods count toward skew.
- Matching counts are evaluated within the **namespace of the Pod being scheduled** per constraint semantics.

Suppose there are two Deployments:

~~~text
checkout-api:    app=checkout,component=api
checkout-worker: app=checkout,component=worker
~~~

A spread `labelSelector` matching only **app=checkout** counts both API and worker Pods together. To spread only API Pods, use a sufficiently specific selector:

~~~yaml
labelSelector:
  matchLabels:
    app: checkout
    component: api
~~~

Ensure the Pod template carries those exact labels. Do not substitute Deployment names, `ownerReference`, or Service selectors for the topology spread `labelSelector`.

### 4.2. Selector Is Not an Ownership Constraint

Pods carrying **app=checkout** do not necessarily belong to the `checkout-api` Deployment; they could belong to another Deployment or be standalone Pods. Topology spread cares about **labels matching the selector**, not `ownerReferences`. An overly broad or overly narrow selector makes the scheduler distribute Pods differently from your intent.

## 5. maxSkew and Domain Counts

With **whenUnsatisfiable=DoNotSchedule**, a simplified conceptual formula is:

\[
\text{skew for candidate placement} = \text{Pod count in domain after adding new Pod} - \text{global minimum}
\]

**Global minimum** is normally the lowest count of matching Pods across all **eligible domains**. When **minDomains** is configured and fewer than that many eligible domains exist, the global minimum is treated as **0**.

This is a conceptual calculation for a candidate node; the scheduler also weighs other plugins/constraints and instantaneous Pod state.

### 5.1. Three Zones, maxSkew=1

| Zone | Current Matching Pods |
| --- | ---: |
| zone-a | 2 |
| zone-b | 1 |
| zone-c | 1 |
| **Global minimum** | **1** |

Trying to add one more Pod:

| Candidate Zone | New Count | Skew vs. min=1 | Result With DoNotSchedule |
| --- | ---: | ---: | --- |
| zone-a | 3 | 2 | Ineligible |
| zone-b | 2 | 1 | Eligible |
| zone-c | 2 | 1 | Eligible |

If both `b` and `c` have nodes satisfying requests/taints/affinity, the scheduler can choose either. `maxSkew` does not name a specific node directly.

### 5.2. One Zone Has Zero Pods

~~~text
zone-a: 2 Pods
zone-b: 1 Pod
zone-c: 0 Pods
global minimum: 0
maxSkew: 1
~~~

Placing into `a` yields count=3, skew=3; into `b` yields count=2, skew=2; into `c` yields count=1, skew=1. Under hard spread, **zone-c is the only permitted domain in this example**, assuming other conditions pass.

If `zone-c` nodes lack CPU or cannot mount the PVC, the new Pod stays Pending rather than falling back into the busier zones.

### 5.3. maxSkew=1 Does Not Mean At Most One Pod per Node

If the cluster has only **one eligible domain** with default `minDomains`, the global minimum comes from that single domain as well. Adding Pods to that same domain still keeps skew valid.

~~~text
Cluster has only node-a eligible:
  node-a: api-1, api-2, api-3, api-4

Topology spread by hostname with maxSkew=1 does not forbid this result.
~~~

If you need **never to place two matching Pods on the same node**, consider **required podAntiAffinity**; if you need a minimum number of domains, review **minDomains**, recognizing Pods will stay Pending if infrastructure lacks enough nodes.

## 6. DoNotSchedule vs. ScheduleAnyway

### 6.1. DoNotSchedule: Hard Constraint

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: api
~~~

The scheduler eliminates a candidate placement if it would push skew past the limit. If no node satisfies this constraint alongside all other hard constraints, the Pod remains **Pending/Unschedulable**.

Strength: protects against over-concentrating Pods in an already busy domain.

Trade-off: **available replicas** can fall below desired replicas when an emptier zone lacks capacity, lacks labels, or is blocked by other constraints. This is an availability decision, not just a YAML knob.

### 6.2. ScheduleAnyway: Soft Preference

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: api
~~~

The scheduler prefers choices that improve spread during scoring, yet **can still place the Pod where skew is higher**. With `ScheduleAnyway`, `maxSkew` does not act as a hard rejection cutoff like `DoNotSchedule`.

**`ScheduleAnyway` does not disable `nodeSelector`, resource requests, taints, PVC topology, or hard affinity.** If a Pod is Pending due to those constraints, switching `DoNotSchedule` to `ScheduleAnyway` will not unblock it.

| Comparison | DoNotSchedule | ScheduleAnyway |
| --- | --- | --- |
| Classification | Hard constraint | Soft preference |
| When skew cannot be maintained | Can leave Pod Pending | Accepts uneven distribution |
| Ability to keep replicas running when a zone is short | More restrictive | More flexible |
| Guarantees every zone gets a Pod? | No | No |
| Use when | Strict domain fault tolerance is mandatory | Prefer spreading without blocking on skew |
| Risk | Falling short of desired replicas | Concentration into fewer domains than hoped |

### 6.3. Choose Based on Service Goals

- Multi-replica API with strict fault-tolerance targets and sufficient node pools per zone: consider **DoNotSchedule**.
- Batch workers needing idle nodes to drain a backlog: consider **ScheduleAnyway**.
- Workloads bound to a single-zone PVC: design storage or locality first before demanding cross-zone hard spread.
- Agents required on every node: **DaemonSet** is usually better.

Do not enforce hard spread just for clean dashboard numbers; be clear whether the business accepts running under-capacity during zone degradation.

## 7. minDomains: When Eligible Domains Drop Below Target

**minDomains** defines the minimum number of **eligible domains** expected in the skew calculation. This field applies only with **whenUnsatisfiable: DoNotSchedule** under supported Kubernetes versions.

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    minDomains: 3
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: payment-api
~~~

If three or more eligible zones exist, global minimum equals the lowest matching Pod count among them. If **fewer than three eligible zones** remain, the constraint treats the global minimum as **0**.

### 7.1. Zone Loss Example

Suppose:

~~~text
minDomains = 3
maxSkew = 1
zone-a: 1 Pod
zone-b: 1 Pod
zone-c: no eligible nodes

Eligible domains left = 2 (< 3).
Global minimum used for skew = 0.
~~~

Placing the next Pod into `a` or `b` creates count=2, skew=2 against minimum 0. Under **DoNotSchedule**, that candidate violates the constraint. The Pod stays Pending even if `a` and `b` have spare CPU/memory.

This is a deliberate trade-off: **enforcing strict spread** at the cost of **not recovering full replicas when a zone is missing**. A service prioritizing throughput over strict spread may need a more flexible policy.

### 7.2. minDomains Does Not Create Infrastructure

**minDomains: 3** does not automatically:

- Create a new cloud availability zone.
- Spin up a node pool in an unprovisioned zone.
- Migrate Running Pods into another zone.
- Guarantee Cluster Autoscaler can provision nodes in the right zone.
- Fix a PV tied to a single zone.

Before setting `minDomains`, operators must verify which zones their node pools, quotas, capacity, and storage classes actually span.

### 7.3. Default minDomains

When **minDomains** is omitted, the calculation defaults to a minimum domain threshold of **1** in supported versions. Thus a single domain alone does not block additional Pods. If your workload requires at least two nodes/zones before scaling up, design constraints carefully and test domain-loss scenarios.

## 8. Eligible Domains and nodeAffinityPolicy/nodeTaintsPolicy

Not every node carrying a zone label is actually valid for a Pod. A node might differ in OS/architecture, lack CPU/memory, carry a taint, or lack PVC compatibility.

### 8.1. nodeAffinityPolicy

**nodeAffinityPolicy** controls how the scheduler factors the Pod's **`nodeSelector` and `nodeAffinity`** into eligible domains:

- **Honor:** respects those constraints when identifying eligible nodes/domains.
- **Ignore:** ignores them **in the spread calculation**, though not in final placement.

On supported versions, the default when omitted is normally **Honor**.

Example Linux-only Pod:

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    nodeAffinityPolicy: Honor
    labelSelector:
      matchLabels:
        app: api
~~~

If `zone-west` has only Windows nodes, `zone-west` is excluded from eligible Linux zones under `Honor`. **`Ignore` does not allow a Linux Pod onto a Windows node** when the hard `nodeSelector` remains; it only changes the skew math.

### 8.2. nodeTaintsPolicy

**nodeTaintsPolicy** works similarly for **node taints**:

- **Honor:** evaluates taints and tolerations when determining eligible nodes for spread.
- **Ignore:** ignores taints in domain/skew calculations.

When omitted, the default on supported versions is normally **Ignore**.

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    nodeAffinityPolicy: Honor
    nodeTaintsPolicy: Honor
    labelSelector:
      matchLabels:
        app: api
~~~

Suppose `zone-west` has only nodes carrying **`dedicated=database:NoSchedule`**, which the API Pod does not tolerate:

- With **Honor**, nodes rejecting the Pod due to taints are excluded from eligible nodes for the constraint under those rules.
- With **Ignore**, they can still enter domain counting even though the Pod cannot schedule there.
- In both cases, the scheduler still enforces **`NoSchedule` taints** during final placement.

**Never add tolerations for every taint just to raise the domain count.** That can let apps run on control-plane, database, or dedicated nodes against operational policy.

### 8.3. Eligible Domains Do Not Guarantee Capacity

Even when a node belongs to an eligible spread domain, a new Pod still needs sufficient resource requests, compatible volume topology, ports/devices, and other constraints. Eligible spread domains are just one part of scheduling, **not a guarantee a node in that domain has capacity at bind time**.

| Field | What It Changes | What It Does Not Do |
| --- | --- | --- |
| nodeAffinityPolicy | How affinity/selector filter eligible domains | Does not bypass hard `nodeSelector` during placement |
| nodeTaintsPolicy | How taints/tolerations affect domain eligibility | Does not grant real tolerations |
| topologyKey | How nodes are grouped by label | Does not add labels or nodes |
| labelSelector | Which Pods get counted | Does not alter Deployment ownership |
| minDomains | Global minimum when domains are missing | Does not expand cloud zones |
| resource requests | Which nodes have request budget | Does not cap runtime usage to stay tiny |

## 9. Combining Zone and Hostname Spread

You can declare multiple constraints—for example, **hard spread by zone** and **soft spread by hostname**:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: checkout-api
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: checkout-api
~~~

This configuration enforces:

- **Zone:** do not exceed the hard skew limit across eligible zones.
- **Hostname:** among nodes passing hard filters, favor nodes improving hostname balance.

With multiple **`DoNotSchedule` constraints**, a node must satisfy every hard constraint. **`ScheduleAnyway` constraints** feed into scoring rather than acting as hard gates.

### 9.1. Example: Two Zones, Two Nodes Each

~~~text
Zone east                 Zone west
  node-e1                  node-w1
  node-e2                  node-w2
~~~

With four replicas, the desired spread might look like:

~~~text
Zone east: 2 Pods         Zone west: 2 Pods
  node-e1: 1                node-w1: 1
  node-e2: 1                node-w2: 1
~~~

**This exact layout is not strictly guaranteed** when hostname is only a soft preference. If `node-e2` lacks memory, both `east` Pods can land on `node-e1` while still honoring the hard zone constraint.

### 9.2. When Should You Avoid Hard Constraints on Both Zone and Hostname?

In small clusters where some nodes have plenty of CPU while others are full, making both zone and hostname hard can trigger Pending Pods if one domain runs out of eligible choices.

Agree on the priority:

- **Strict distribution:** accept running fewer replicas if fault domains are short.
- **Serve traffic first:** accept temporary Pod concentration to preserve throughput.

No single configuration fits every workload.

## 10. Comparing Topology Spread With Pod Anti-Affinity

**Required `podAntiAffinity`** for Pods with matching labels:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app.kubernetes.io/name: checkout-api
        topologyKey: kubernetes.io/hostname
~~~

This prevents a new `checkout-api` Pod from landing in a hostname domain already hosting a matching Pod. If only two eligible nodes exist and you want three replicas, the third Pod stays Pending.

| Mechanism | Core Semantics | Use Case |
| --- | --- | --- |
| Topology spread **DoNotSchedule**, `maxSkew=1` | Bounds matching Pod count difference within threshold | Balancing across nodes/zones |
| Topology spread **ScheduleAnyway** | Favors balance during scoring | Prefer spreading without blocking on skew |
| **Required podAntiAffinity** | Forbids new Pod in same domain as matching Pod | At most one matching Pod per domain |
| **Preferred podAntiAffinity** | Prefers avoiding same domain | Flexible separation |
| **nodeAffinity/nodeSelector** | Restricts which nodes are allowed | OS, zone/pool, hardware constraints |
| **Taints/tolerations** | Permission to schedule onto tainted nodes | Dedicated pool separation |

**Topology spread `maxSkew=1` is not synonymous with required anti-affinity.** With only one eligible domain, spread can still place multiple Pods together, whereas required anti-affinity still forbids co-location by selector.

Conversely, required anti-affinity caps max replicas at the domain count; topology spread permits `2/2/1` across three nodes while keeping skew valid.

### 10.1. Anti-Affinity Does Not Replace Capacity Planning

If HPA tries to scale from three to ten Pods with only five eligible nodes and hard anti-affinity, five Pods stay Pending. Cluster Autoscaler must be able to provision matching nodes, or the workload policy must be adjusted intentionally.

## 11. Spread Does Not Automatically Rebalance Running Pods

Suppose two nodes initially hold four Pods:

~~~text
node-a: 2 Pods
node-b: 2 Pods
~~~

Later, `node-c` joins the cluster:

~~~text
node-a: 2 Pods
node-b: 2 Pods
node-c: 0 Pods
~~~

The scheduler **does not automatically move Running Pods** just because topology changed. Only when new Pods are created (scale-ups, rolling updates, Pod replacements) does the scheduler evaluate spread at that moment.

A separate **descheduler** can be deployed to evict/rebalance Pods by policy, yet that is not an automatic feature of `topologySpreadConstraints`. Evictions must respect availability, PDBs, and startup times; never mass-delete production Pods just to force rebalancing.

### 11.1. Node Labels Changed After Pods Are Running

Running Pods are not automatically rescheduled simply because a Node changes zone labels or leaves a `nodeAffinity` group under `IgnoredDuringExecution` semantics. Future scheduling runs inspect the new topology. Manage labels accurately and stably; never treat continuous label edits as a Pod-migration controller.

## 12. RollingUpdate, ReplicaSets, and matchLabelKeys

During a Deployment RollingUpdate, Pods from old and new ReplicaSets exist simultaneously. If the spread `labelSelector` selects a shared `app=checkout-api`, both revisions count toward skew.

~~~text
Deployment checkout-api:
  Old revision: 3 Pods
  New revision: 2 Pods rolling out

Spread selector: app=checkout-api
All 5 Pods can be counted if they share this label.
~~~

This works well when the goal is maintaining good spread across the **whole service**. If a canary needs per-revision spreading, you must scope selectors more precisely.

### 12.1. matchLabelKeys and pod-template-hash

In Kubernetes versions that support it, **matchLabelKeys** appends label conditions pulled from the Pod currently being scheduled.

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: checkout-api
    matchLabelKeys:
      - pod-template-hash
~~~

**pod-template-hash** is added by the Deployment controller to distinguish ReplicaSet revisions. When supported by the cluster, the constraint counts Pods from the same revision rather than lumping all revisions together.

Notes:

- Version, feature gates, and merge semantics for `matchLabelKeys` can vary; verify on your cluster.
- Never manually edit a Pod's **pod-template-hash**.
- Do not assume per-revision counting is always better than total counting; sometimes rollouts need total Pods spread to protect availability.
- Pods must carry the referenced label, and the resulting selector follows active API/scheduler behavior.

### 12.2. Impact of maxSurge/maxUnavailable

A Deployment RollingUpdate can spin up **maxSurge** extra Pods before removing old ones. When old Pods remain counted in skew, creating new Pods can temporarily run into hard spread limits, especially when the emptier zone lacks CPU/memory.

When a rollout stalls:

~~~bash
kubectl -n production rollout status deployment/checkout-api --timeout=180s
kubectl -n production describe deployment checkout-api
kubectl -n production get replicasets,pods -l 'app.kubernetes.io/name=checkout-api' -o wide
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Inspect both Pod Events and Pod counts per zone. Do not repeatedly trigger rollout restarts to fix a placement constraint lacking capacity.

## 13. HPA, Cluster Autoscaler, and Zone Outages

### 13.1. HPA Scales Replicas, Not Zones

**Horizontal Pod Autoscaler** adjusts Deployment desired replicas from metrics. If hard topology spread allows placement only in a zone that is out of capacity, HPA still raises desired replicas while new Pods stay Pending.

Never equate **desiredReplicas** with **availableReplicas**. Monitor HPA status, Deployment conditions, Pending Pods, and application error rates.

### 13.2. Cluster Autoscaler Helps Only When Node Groups Support It

Cluster Autoscaler can add nodes to matching node groups when Pods are Unschedulable and adding nodes actually resolves scheduling. However, it cannot:

- Create an availability zone that has no managed node group.
- Exceed resource quotas, node group max sizes, or cloud limits.
- Bypass hard `nodeAffinity`/taints, volume topology, or architecture rules.
- Move a local PVC to another zone.
- Fix an invalid Pod selector or `topologyKey`.

Verify node pools exist in the **target zones and OS/architectures**, rather than merely enabling cluster autoscaling globally.

### 13.3. Losing a Zone

When `zone-west` loses connectivity:

- Pods there may become `NotReady`/`Unknown` or be handled after policy timeouts.
- The Deployment tries to restore desired replicas.
- `DoNotSchedule` with strict `minDomains` can block placing replacement Pods in remaining healthy zones.
- `ScheduleAnyway` allows temporarily packing Pods into healthy zones if other hard constraints pass.

This is the trade-off between **preserving serving capacity during domain loss** and **enforcing anti-concentration constraints**.

### 13.4. PodDisruptionBudget Does Not Replace Topology Spread

**PodDisruptionBudget (PDB)** governs certain **voluntary disruptions**, such as controlled evictions. PDBs do not decide which node or zone a Pod lands on. Topology spread does not replace PDBs; both must work alongside readiness, rollout strategy, and graceful shutdown.

## 14. Resource, Network, and Storage Constraints

### 14.1. CPU/Memory Requests

The scheduler compares effective Pod requests against Node Allocatable, not raw `kubectl top` usage. A zone with fewer Pods that has already exhausted its request headroom cannot accept new Pods matching requirements.

### 14.2. Platform Labels

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  kubernetes.io/arch: amd64
~~~

A zone containing only Windows or `arm64` nodes cannot host Linux/`amd64` Pods. Do not count it as an unconditional eligible zone merely because it carries a topology label.

### 14.3. Taints and Node Pools

If a node carries taint **dedicated=gpu:NoSchedule** without a Pod toleration, the Pod cannot run there. `nodeTaintsPolicy` can change how spread counts domains, yet **it does not change final placement eligibility**.

### 14.4. PV/PVC and CSI Topology

A local PV or StorageClass volume attachable only in `zone-a` conflicts with a hard spread requiring placement in `zone-b`. Inspect PersistentVolume node affinity, StorageClass, volume binding Events, and stateful workload needs before relaxing or dropping spread.

### 14.5. HostPort, Pod Count, and Extended Resources

A node with spare CPU that has hit its max Pod limit, an occupied `hostPort`, or zero remaining GPUs also cannot accept the Pod. Topology spread is **one of several hard filters/scoring inputs**, not the sole check.

### 14.6. Services Do Not Automatically Adjust Routing Due to Spread

Services select endpoints via Pod labels and readiness; spreading Pods across zones does not automatically balance traffic per zone. Traffic locality, EndpointSlices, Ingress, and service meshes follow their own rules. During a zone failure, verify backends remain Ready and networking/dependencies actually route traffic properly.

## 15. Hands-On Lab: Spreading Pods by Hostname

This lab creates a **4-replica Deployment** with **DoNotSchedule, maxSkew=1** and **topologyKey=kubernetes.io/hostname**. BusyBox containers print Pod and node names via Downward API so we can observe distribution. No `hostPath`, `privileged`, node label edits, or live traffic are needed.

**Prerequisites:** a test cluster/assigned lab namespace, `kubectl`, permission to create namespaces/Deployments, and ability to pull **busybox:1.36**. To observe real spreading, use at least **two Ready, schedulable Linux nodes** with hostname labels. With one node, all Pods can still share that node under default semantics.

### Step 1 — Verify Cluster and Permissions

~~~bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/hostname,topology.kubernetes.io/zone,kubernetes.io/os
kubectl get nodes -l 'kubernetes.io/os=linux' -o wide
kubectl auth can-i create namespaces
~~~

Verify:

- Do real nodes carry **kubernetes.io/hostname**?
- How many Linux nodes are **Ready** and schedulable?
- Do **`NoSchedule`** taints or cordons shrink the node pool available to the lab?
- Does each node have room for the lab container's small requests?
- On mixed Windows/Linux clusters, the **Linux `nodeSelector`** narrows eligible domains accordingly.

If you lack cluster-scoped Node read permissions, ask operators for topology info and observe Pods in your lab namespace. **Never alter production node labels/taints just to force a result.**

### Step 2 — Create a Dedicated Namespace

~~~bash
kubectl create namespace topology-lab
kubectl auth can-i create deployments -n topology-lab
kubectl auth can-i list pods -n topology-lab
~~~

If the namespace already exists, verify it is dedicated to you with no one else's workloads. If you cannot create namespaces, use your assigned lab namespace and update **metadata.namespace** and **`-n` flags** consistently.

### Step 3 — Save spread-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spread-demo
  namespace: topology-lab
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app.kubernetes.io/name: spread-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: spread-demo
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app.kubernetes.io/name: spread-demo
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "pod=$POD_NAME node=$NODE_NAME"
                sleep 60
              done
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          resources:
            requests:
              cpu: 25m
              memory: 24Mi
            limits:
              cpu: 100m
              memory: 96Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
~~~

Why this lab is safe:

- **`nodeSelector: kubernetes.io/os=linux`** prevents Linux images from landing on Windows nodes.
- No root, **`privileged`**, `hostNetwork`, `hostPID`, or `hostPath`.
- Container only echoes and sleeps; no CPU/memory stress or system edits.
- **`automountServiceAccountToken: false`** since no Kubernetes API calls are needed.
- Downward API provides Pod/node names without granting **`get nodes`** inside containers.
- Spread **`labelSelector`** matches the Pod template so counts are accurate.
- **`replicas`** and **`maxSkew`** are explicit and easy to observe.

On clusters with strict Pod Security Admission or runtime policies, minor adjustments may be needed after validation. Never bypass organizational policy just to run a lab.

### Step 4 — Validate via API and Apply

~~~bash
kubectl apply --dry-run=server -f spread-demo.yaml
kubectl apply -f spread-demo.yaml
kubectl -n topology-lab rollout status deployment/spread-demo --timeout=180s
kubectl -n topology-lab get deployments,replicasets,pods -o wide
~~~

**`--dry-run=server`** checks validation and admission **without running the scheduler or starting containers**. It does not prove enough CPU/zones exist or show which node will be chosen.

If the rollout times out, keep current state intact to inspect Events rather than repeating rollout restarts or changing node taints recklessly.

### Step 5 — Count Pods per Node

~~~bash
kubectl -n topology-lab get pods \
  -l 'app.kubernetes.io/name=spread-demo' \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase

kubectl -n topology-lab get pods \
  -l 'app.kubernetes.io/name=spread-demo' -o wide
~~~

Record Pod counts per **NODE**:

| Eligible Nodes | Possible Distribution for 4 Pods |
| --- | --- |
| 1 | 4 on one node can still be valid |
| 2 | e.g. 2/2 |
| 3 | e.g. 2/1/1 |
| 4 | e.g. 1/1/1/1 |

This is illustrative **when nodes pass all other conditions**. Taints, low capacity, or other scheduler filters can reduce eligible nodes below total visible nodes.

With two nodes ending at 2/2, skew is 0. With three nodes at 2/1/1, the difference between highest and lowest is 1, matching `maxSkew=1`.

### Step 6 — Check Logs and Pod Labels

~~~bash
kubectl -n topology-lab logs \
  -l 'app.kubernetes.io/name=spread-demo' \
  --prefix=true --tail=4

kubectl -n topology-lab get pods \
  -l 'app.kubernetes.io/name=spread-demo' --show-labels

kubectl -n topology-lab get deployment spread-demo -o yaml
~~~

Use logs to check **`NODE_NAME`** from Downward API without editing any Node labels. Confirm Pod labels match **`topologySpreadConstraints.labelSelector`**.

If multiple namespaces use the same label, spread counts only within the Pod's relevant namespace per semantics, not across the entire cluster.

### Step 7 — When Pods Are Pending

~~~bash
kubectl -n topology-lab get pods -o wide
kubectl -n topology-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n topology-lab describe deployment spread-demo
kubectl -n topology-lab describe pod <pod-name>
~~~

Possible findings:

- **Topology spread constraint** Event: recalculate `maxSkew`, eligible domains, and Node labels.
- **`Insufficient cpu/memory`**: requests exceed remaining request headroom on eligible nodes.
- **Untolerated taint**: Pod cannot enter certain nodes.
- **Node affinity/selector mismatch**: nodes lack the Linux label or fail hard affinity.
- **`ImagePullBackOff`** after binding: image/runtime error, not skew filtering.

Never delete control-plane taints, fake zone labels, or escalate Pod privileges just to match textbook output.

### Step 8 — Clean Up Initial Lab

~~~bash
kubectl -n topology-lab delete deployment spread-demo --ignore-not-found
~~~

Delete `topology-lab` only if you created it exclusively and confirmed no other user's resources exist. Never delete shared namespaces or run `delete pods -A`.

## 16. Optional Experiments: Soft Spread and Zone Spreading

After the basic lab, you can recreate the Deployment from your saved file and test changes one at a time **inside `topology-lab`**.

### 16.1. Switch DoNotSchedule to ScheduleAnyway

In **spread-demo.yaml**, change:

~~~yaml
whenUnsatisfiable: ScheduleAnyway
~~~

Apply:

~~~bash
kubectl diff -f spread-demo.yaml
kubectl apply --dry-run=server -f spread-demo.yaml
kubectl apply -f spread-demo.yaml
kubectl -n topology-lab rollout status deployment/spread-demo --timeout=180s
kubectl -n topology-lab get pods -l 'app.kubernetes.io/name=spread-demo' -o wide
~~~

Editing the Pod template triggers a rollout creating new Pods. **`kubectl diff`** can return exit code 1 when differences exist; that does not mean `apply` failed.

When the cluster has plenty of capacity and nodes, hard and soft results **may look identical**. Seeing the same 2/2 split does not prove equivalence; the difference surfaces when hard cannot maintain skew while soft falls back to nodes meeting remaining hard constraints.

### 16.2. Spread Across Zone and Hostname

Try this only if the cluster **genuinely has multiple zone labels** and enough matching nodes. Replace **`topologySpreadConstraints`** in the Pod template with:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: spread-demo
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app.kubernetes.io/name: spread-demo
~~~

This is **a YAML snippet** inside **`spec.template.spec`**, not a standalone manifest to apply directly. Update the Deployment file, run server dry-run, watch the rollout, and read Node labels to tabulate Pod counts by zone.

If the cluster has only one zone, do not edit node labels to simulate multi-zone. Stick to hostname spreading in the live exercise and work zone math on paper.

### 16.3. Explore minDomains Analytically Without Causing Unnecessary Pending Pods

If your environment has two zones and you evaluate **`minDomains: 3, maxSkew: 1`**, calculate beforehand that new Pods will stay Pending once each zone holds one Pod. Avoid applying hard constraints intentionally starving shared environments of replicas. In production, any change like this needs clear availability, rollback, and capacity plans.

## 17. Diagnostic Checklist When Pods Do Not Place as Expected

### 17.1. Read FailedScheduling Events First

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Pods go Pending for many reasons, topology spread being only one. Events are the starting point to distinguish resource shortages, taints, PVCs, affinity, Pod counts, and spread constraints.

### 17.2. Inspect Actual Post-Admission Pod Spec

~~~bash
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production get deployment <deployment-name> -o yaml
~~~

Cross-check:

- Pod's **`topologySpreadConstraints`** vs. Deployment template.
- **`maxSkew`**, `topologyKey`, `whenUnsatisfiable`, and `minDomains`.
- **`labelSelector`** and `matchLabelKeys`; does the Pod actually carry those labels?
- **`nodeSelector`/required `nodeAffinity`**, tolerations, and resource requests.
- RuntimeClass/Pod overhead, PV/PVC topology, `HostPort`, or device limits.
- Which ReplicaSet owns the Pod? Are old and new Pods co-existing mid-rollout?

Cluster scheduler profiles or admission policies may inject default topology spreading on Pods that omit it. If behavior surprises you, inspect cluster-wide policies rather than looking only at one manifest.

### 17.3. Check Node Labels and Eligible Domains

~~~bash
kubectl get nodes \
  -L topology.kubernetes.io/zone,kubernetes.io/hostname,kubernetes.io/os
kubectl describe node <node-name>
~~~

For each zone or node:

1. Does it carry the `topologyKey` label?
2. Does it match OS/architecture and required `nodeAffinity`?
3. Do taints exclude the Pod?
4. Do Node Allocatable and allocated requests still have headroom?
5. Do volume, port, or extended resource constraints eliminate the node?

**Total cloud zones do not equal total eligible domains for a Pod.** Compute eligibility from the template, node policies, and live cluster state.

### 17.4. Count Pods by Selector and Topology

~~~bash
kubectl -n production get pods \
  -l 'app.kubernetes.io/name=checkout-api' --show-labels -o wide
~~~

From the `NODE` column, look up each node's zone label and sum matching Pods per zone. Do not include Pods in other namespaces or lacking matching labels merely because they share an application name.

During an active Deployment rollout, Pod counts shift moment by moment. Match Events and status by timestamp; never treat a later snapshot as definitive proof of what the scheduler saw minutes earlier.

### 17.5. Distinguish Soft vs. Hard

- **`DoNotSchedule`** can directly eliminate candidates.
- **`ScheduleAnyway`** affects scoring only; if the Pod stays Pending, investigate other hard filters.
- Combining multiple hard constraints can leave zero eligible nodes even if each constraint looks reasonable alone.
- **`minDomains`** and eligibility policies can shift the global minimum calculation.

## 18. Common Failure Scenarios

| Symptom | Likely Cause | Verification Direction |
| --- | --- | --- |
| Pod Pending, Event cites topology spread | `maxSkew` cannot be satisfied across eligible domains | Count Pods per domain and check hard constraints |
| Empty zone exists yet Pod stays Pending | Zone lacks resources or is blocked by affinity/taints/PVC | Describe nodes and Pod Events |
| `maxSkew=1` yet four Pods land on one node | Only one eligible domain exists | Check semantics, `minDomains`, node count |
| `ScheduleAnyway` does not balance evenly | Soft scoring does not guarantee outcome | Inspect capacity, scoring policies, and labels |
| Cloud has three zones yet only two are used | Missing `topologyKey` label or one zone ineligible | Node labels, `nodeAffinityPolicy`, `nodeTaintsPolicy` |
| `minDomains=3`, only two zones remain, Pod Pending | Global minimum treated as 0 | Re-evaluate HA vs. capacity preference |
| RollingUpdate stalls | Old/new Pods, surge, skew, or node shortage | ReplicaSets, rollout, scheduler Events |
| HPA raises replicas yet available doesn't grow | New Pods blocked by scheduling constraints | HPA, Deployment, Pending Pods |
| Hostnames balanced yet all in one zone | Missing zone constraint | Check `topology.kubernetes.io/zone` |
| Zones balanced yet two Pods share one node | Hostname constraint isn't hard | Consider soft/hard hostname spread as needed |
| New node joins yet old Pods stay put | No automatic rebalancing | Scheduler places new Pods only |
| Switching spread to soft still leaves Pending | Requests, taints, affinity, volume, or quota | Read full `FailedScheduling` message |
| Apply rejected by API validation | Invalid field or unsupported feature | Server dry-run, Kubernetes version |
| Skew differs from manual count | Wrong Pod selector, different eligibility, active rollout | Compare labels, domains, and timestamps |
| Service has no Ready endpoints despite spread | App/probe/network failure | EndpointSlice, readiness, logs |
| Stateful Pods cannot spread across zones | PVC/PV topology or data replication | CSI/StorageClass, PV node affinity |
| New Pods run yet latency rises | Cross-zone traffic/storage or resource contention | Network metrics, traces, node usage |

## 19. Pre-Production Design Checklist

Review across these areas:

**Fault domains and labels**

- Protecting against node, zone, or rack failures?
- Is `topologyKey` a real, stable node label?
- How many eligible domains remain after OS/arch, taints, and `nodeAffinity`?
- Does `labelSelector` select only target workload Pods without catching workers or other releases?

**Constraints and capacity**

- Does `maxSkew` fit replica counts and domain counts?
- Is `DoNotSchedule` worth the risk of Pending Pods?
- Is `minDomains` intentionally meant to block Pods when zones are short?
- Are `nodeAffinityPolicy` and `nodeTaintsPolicy` chosen deliberately?
- Can Pod anti-affinity, resource requests, quotas, and PV topology all be met together?

**Rollout and operations**

- Do `maxSurge`/`maxUnavailable` have capacity headroom per zone?
- Can HPA/Cluster Autoscaler scale replicas and nodes in the right domains?
- During zone loss, do you prioritize keeping spread or keeping throughput?
- Are PDBs, readiness, graceful shutdown, and Service routing aligned?
- Are dashboards tracking Pods per node/zone, Pending counts, and error rates?
- Tested in an environment with equivalent topology and prepared a rollback plan?
- Updated configuration in GitOps/Helm/Kustomize as the desired-state source?
- Verified API version support for `minDomains`, node policies, and `matchLabelKeys`?

## 20. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`replicas=4` means four nodes" | Deployments do not enforce one Pod per node by default |
| "`topologyKey` selects Pods" | `topologyKey` is a Node label |
| "`labelSelector` selects Nodes" | `labelSelector` selects the Pods being counted |
| "`maxSkew=1` means at most one Pod per node" | Only bounds imbalance; does not cap Pods per domain |
| "`DoNotSchedule` always guarantees spread replicas" | Can leave Pods Pending if nodes or capacity are short |
| "`ScheduleAnyway` enforces `maxSkew` as a hard rule" | It only guides scoring and accepts greater skew |
| "`minDomains=3` creates a third zone" | Creates no infrastructure; only alters calculation |
| "`nodeAffinityPolicy: Ignore` bypasses `nodeSelector`" | Affects domain counting only, not hard placement |
| "`nodeTaintsPolicy: Ignore` lets Pods ignore taints" | Does not grant real tolerations |
| "Any node with a zone label can run the Pod" | OS/arch, resources, taints, PVCs, and topology still apply |
| "Adding a new node moves old Pods onto it" | Spread applies only when scheduling new Pods |
| "Hostname spread protects against zone outages" | Zone domains are required for multi-zone fault tolerance |
| "PDB spreads Pods across zones" | PDB governs voluntary disruptions, not placement |
| "HPA creates new zones when replicas are short" | HPA adjusts only replica targets |
| "Services balance traffic evenly by zone due to spread" | Service routing follows its own semantics |
| "`matchLabelKeys` works on every cluster" | Verify version/feature support and Pod labels |
| "Evenly spread Pods mean stateful apps are HA" | Replication, storage, and dependency failover are still required |
| "Only spread causes Pending" | CPU shortages, taints, affinity, PVCs, or quotas may be the cause |

## 21. Self-Check Questions

1. Why can a six-replica Deployment still land all Pods on a single node?
2. What objects do **topologyKey** and **labelSelector** select?
3. With three zones having counts **2/1/1**, `maxSkew=1`, `DoNotSchedule`, which zones can receive a new Pod if all other conditions pass?
4. With counts **2/1/0**, why is the empty zone the only valid choice under hard spread in that example?
5. Why does `maxSkew=1` not always mean at most one Pod per node?
6. When can **DoNotSchedule** leave Pods Pending even with free CPU in the cluster?
7. How does **ScheduleAnyway** differ from hard spread when the least-populated zone lacks capacity?
8. What does **minDomains: 3** set the global minimum to when only two eligible zones remain?
9. Why does `minDomains` not automatically provision node pools or zones?
10. How does `nodeAffinityPolicy: Honor` affect a Linux-only Pod?
11. How do `nodeTaintsPolicy: Honor` and `Ignore` differ when one zone holds only tainted nodes?
12. With two constraints—hard zone and soft hostname—which is mandatory and which is a preference?
13. What requirement does required `podAntiAffinity` express that `maxSkew=1` does not guarantee in every scenario?
14. Why does adding a new node not automatically relocate Running Pods?
15. How do old and new Pods during a RollingUpdate affect skew counting?
16. What does `matchLabelKeys` with `pod-template-hash` help achieve for per-revision Pod counting, if supported?
17. HPA increases replicas yet new Pods stay Pending due to spread; what should you check in Cluster Autoscaler and node groups?
18. Why might hostname spreading not survive a full zone failure?
19. If a PVC can attach only in `zone-a`, what happens if hard spread forces a Pod into `zone-b`?
20. Which `kubectl` commands help distinguish topology-driven Pending from resources, taints, or affinity?
21. If Pods are spread across zones yet the Service fails to serve, what else besides placement must be checked?
22. Why shouldn't you alter node topology labels/taints in a lab just to get clean numbers?

**Takeaways:** **TopologySpreadConstraints shape placement decisions for new Pods across topology domains defined by Node labels.** **`maxSkew`** bounds imbalance, **`DoNotSchedule`** is a hard constraint while **`ScheduleAnyway`** is a soft preference, and **`minDomains`** plus eligibility policies adjust math when domains are missing. Always inspect **Pod selectors, Node/zone labels, requests, affinity, taints, volume topology, rollouts, HPA, and Events**. Spreading Pods lowers concentration risk, yet does not replace end-to-end HA architecture.
