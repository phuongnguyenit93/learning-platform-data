# Topology Spread, Affinity, and PodDisruptionBudget in Alibaba Cloud ACK

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning accounts/RAM, VPC, ECS, and OSS to databases, Kubernetes, containers, serverless, event integration, monitoring, and cost optimization. This lesson in the **Kubernetes Deployment and Operations** chapter explains how to keep applications **available when a node fails, an Availability Zone (AZ) has an outage, or operations teams maintain node pools**.

On **Alibaba Cloud Container Service for Kubernetes (ACK)**, having nodes in multiple Zones does not automatically spread an application's Pods across Zones. The Kubernetes scheduler must be guided using **`topologySpreadConstraints`** and **node/pod affinity or anti-affinity**. For maintenance, **`PodDisruptionBudget` (PDB)** caps how many Pods may be *intentionally evicted* at once. These three feature sets answer **three distinct questions**:

- **Topology spread:** "How *evenly* should replicas be distributed across nodes or Zones?"
- **Affinity/anti-affinity:** "Where *must/should* this Pod run, and near or away from which other Pods?"
- **PDB:** "During a **voluntary eviction** such as `kubectl drain` or an ACK node upgrade involving drains, how many serving Pods can be temporarily unavailable?"

> **Core takeaway:** Scheduling policies shape Pod **placement**; PDBs shape **voluntary disruption limits**. Neither guarantees HA on its own. Combine sufficient replicas, multiple nodes/Zones, spare capacity, readiness, graceful termination, suitable storage/networking, and tested maintenance procedures.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **nodes, Zones, Regions, fault domains, replicas, eligible domains, and scheduling** in ACK.
2. Configure `topologySpreadConstraints` with `topologyKey`, `maxSkew`, `whenUnsatisfiable`, `labelSelector`, and `minDomains`, and calculate skew in concrete examples.
3. Distinguish **nodeSelector**, **node affinity**, **podAffinity**, **podAntiAffinity**, and hard vs. soft rules: `requiredDuringSchedulingIgnoredDuringExecution` vs. `preferredDuringSchedulingIgnoredDuringExecution`.
4. Combine **Zone and hostname spread** in one Deployment, understanding the impact when a Zone lacks nodes or new Pods go `Pending`.
5. Create a **PodDisruptionBudget** with `minAvailable` or `maxUnavailable`, and read `disruptionsAllowed`, `currentHealthy`, and `desiredHealthy`.
6. Distinguish **voluntary** vs. **involuntary disruptions**, recognizing that PDB does not stop node crashes, Zone loss, Spot reclaims, or direct Pod deletion.
7. Analyze how PDB affects **`kubectl drain` and ACK node pool upgrades**, without confusing it with `Deployment RollingUpdate`.
8. Practice on multi-Zone ACK using Kubernetes manifests, `kubectl`, eviction tests, and maintenance runbooks.
9. Diagnose `FailedScheduling`, PDB-blocked drains, capacity shortages, missing topology labels, storage/taint constraints, and cross-Zone cost trade-offs.
10. Design resilient deployments without stacking overly rigid scheduling rules that deadlock the application.

## 2. Visualizing HA Mechanisms on ACK

Suppose a learning API has **4 replicas** running across two Zones in one Region, with at least two ACK-managed ECS worker nodes per Zone. If all four Pods land on a single node, one node failure takes down the entire API; if all land in one Zone, a Zone outage breaks the service.

~~~mermaid
flowchart LR
  USER["Client / Ingress / ALB"] --> SVC["Kubernetes Service"]
  SVC --> ZA1["AZ A: node-a1, web-1"]
  SVC --> ZA2["AZ A: node-a2, web-2"]
  SVC --> ZB1["AZ B: node-b1, web-3"]
  SVC --> ZB2["AZ B: node-b2, web-4"]
  SPREAD["Topology spread: ideal 2 Pods/AZ"] -.-> ZA1
  SPREAD -.-> ZB1
  ANTI["Pod anti-affinity: avoid same node"] -.-> ZA2
  ANTI -.-> ZB2
  PDB["PDB minAvailable=3: max 1 eviction when all 4 healthy"] -.-> SVC
~~~

**The diagram illustrates desired placement**, not that Pods are permanently "locked" to specific nodes. When a node is cordoned or lost, the controller creates replacement Pods and the scheduler evaluates constraints at that new scheduling time. Already-running Pods do not automatically rebalance simply because new nodes join the cluster.

### 2.1. Frequently Confused Layers

| Layer | What It Controls | Helps With | Does Not Guarantee |
| --- | --- | --- | --- |
| **ACK node pools / ECS / vSwitch** | Compute sources, Zones, node counts | Providing nodes in multiple AZs for workloads | Even Pod distribution automatically |
| **Topology spread** | Scheduler rule counting replicas per domain | Distributing Pods across Zones/hostnames | Adding nodes when missing or moving running Pods |
| **Node affinity** | Node labels | Selecting machine types, Zones, GPUs/SSDs, stable pools | Preventing replicas from co-locating on one node without extra rules |
| **Pod affinity** | Labels on other Pods | Co-locating to reduce cross-AZ latency | Failure independence across replicas |
| **Pod anti-affinity** | Labels on other Pods | Separating replicas across nodes/Zones | Room for Pods under all scenarios |
| **PDB** | Eviction API for matched Pods | Limiting **voluntary evictions** | Stopping crashes, Spot reclaims, or direct scale-to-zero |
| **Readiness + termination** | Pod serving / connection closing | Shifting traffic and draining requests cleanly | Running in another Zone |
| **HPA + node autoscaling** | Replica counts and compute capacity | Absorbing load and provisioning nodes | Satisfying impossible hard rules or guaranteeing ECS stock |

### 2.2. Topology Labels on ACK Nodes

Per ACK HA architecture guides, typical ECS node pools carry topology labels such as:

| Node Label | Meaning | Used For |
| --- | --- | --- |
| `kubernetes.io/hostname` | Node identifier | Avoiding two replicas on the same ECS/node |
| `topology.kubernetes.io/zone` | Availability Zone of the node | Spreading Pods across AZs in a Region |
| `topology.kubernetes.io/region` | Region of the node | Regional grouping; one ACK cluster typically runs in one Region |
| Custom labels, e.g., `workload-tier=stable` | Node pool classification | Node affinity or `nodeSelector` |
| `node.kubernetes.io/instance-type` (if present) | ECS instance type | Preferring suitable compute |

Check on a live cluster:

~~~bash
# Read-only; kubectl configured to the target ACK cluster context.
kubectl config current-context
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl get nodes --show-labels

# Verify node Ready status, Zone, and expected machine type.
kubectl describe node <NODE_NAME>
~~~

Do not assume **virtual nodes/ECI** behave identically to ECS nodes during scheduling. ECI-based Pod docs cover additional `ResourcePolicy`, vSwitch settings, and annotations affecting placement. The main labs here use **ECS-backed ACK worker nodes**; review cluster-type, plugin, and version-specific docs when using ECI.

## 3. Topology Spread Constraints: Balancing Replicas Across Fault Domains

Kubernetes supports `spec.topologySpreadConstraints` inside **PodSpec**, usable directly or through `Deployment.spec.template.spec`, StatefulSet, Job, and other controllers.

Conceptual configuration:

~~~yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: learning-web
~~~

### 3.1. Fields and Semantics

| Field | Value | Meaning |
| --- | --- | --- |
| `topologyKey` | `topology.kubernetes.io/zone` or `kubernetes.io/hostname` | Nodes sharing the **same label value** form one topology domain |
| `maxSkew` | Positive integer, e.g., `1` | Maximum allowed imbalance under `DoNotSchedule` rules |
| `whenUnsatisfiable` | `DoNotSchedule` | If placing the Pod violates skew, the new Pod stays **Pending** |
| `whenUnsatisfiable` | `ScheduleAnyway` | Schedules the Pod even if imbalanced; prefers nodes that reduce skew |
| `labelSelector` | `app: learning-web` | **Which Pods are counted** to measure distribution |
| `minDomains` | e.g., `2` | Minimum expected eligible domains; valid only with `DoNotSchedule` |
| `nodeAffinityPolicy` | `Honor` or `Ignore` | Whether `nodeAffinity`/`nodeSelector` filters eligible domains |
| `nodeTaintsPolicy` | `Honor` or `Ignore` | Whether nodes with untolerated taints are excluded from skew math |
| `matchLabelKeys` | e.g., `pod-template-hash` | Includes matching Pod label values in the selector when counting, version-dependent |

**Key rule:** `labelSelector` must match the **actual labels on the Pod template**. Writing `app=learning-web` in the selector while Pods carry `app=web` causes the scheduler to miscount and misplace Pods.

### 3.2. How Is Skew Calculated?

With `whenUnsatisfiable: DoNotSchedule`, after placing the candidate Pod, the count of matching Pods in the **target domain** must not exceed **global minimum + maxSkew**. Global minimum is the smallest count of matching Pods among **eligible domains**; if fewer than `minDomains` eligible domains exist, global minimum is treated as **0**.

Example with three eligible Zones A/B/C:

| Zone | Matching Pods Before | If Placed in Zone | Count After, Global Min | Violates `maxSkew: 1`? |
| --- | ---: | --- | --- | --- |
| A | 2 | A | 3, min still 1, skew = 2 | **Yes** |
| B | 2 | B | 3, min still 1, skew = 2 | **Yes** |
| C | 1 | C | 2, min = 2, skew = 0 | **No** |

Given **[2, 2, 1]**, a new Pod can only land in **C** under `DoNotSchedule` (assuming resources/taints allow). Conversely, `ScheduleAnyway` treats balance as a **scoring signal**, not a hard filter; the Pod could still land in A if other scheduler plugins outweigh it.

~~~mermaid
flowchart TD
  P["New learning-web Pod"] --> ELIG["Filter nodes: resources, taints, affinity, topologyKey"]
  ELIG --> COUNT["Count matching Pods per Zone/hostname"]
  COUNT --> SKEW["Simulate placement per domain and compute skew"]
  SKEW --> MODE{"whenUnsatisfiable?"}
  MODE -->|"DoNotSchedule"| HARD{"Skew valid?"}
  HARD -->|"Yes"| BIND["Node eligible if all other filters pass"]
  HARD -->|"No"| PENDING["Pod Pending / FailedScheduling"]
  MODE -->|"ScheduleAnyway"| SCORE["Prefer balancing domain, may still skew"]
~~~

**Do not confuse `maxSkew` with maximum replicas per Zone.** One Zone can host many replicas; skew only bounds the **difference** across eligible domains.

### 3.3. `minDomains` and Availability vs. Strictness Trade-Offs

Example requiring at least **3 Zones**:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    minDomains: 3
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: learning-web
~~~

If only **2 eligible Zones** remain, global minimum becomes **0**. Once each Zone holds 1 replica, trying to place a 3rd Pod in either Zone yields count=2, skew=2, exceeding `maxSkew: 1` and leaving the Pod **Pending**, even with spare CPU/RAM. This is **correct per the constraint, yet it reduces serving replicas**.

- **Use `minDomains: 3`** when three-domain dispersion is so critical you prefer Pending Pods over packing more replicas into two Zones.
- **Avoid overly strict rules** if restoring serving capacity after an AZ outage takes priority. Use `ScheduleAnyway` or omit `minDomains` where appropriate.
- `minDomains` is only valid with `DoNotSchedule`; omitting it behaves like **1**.
- Check your ACK Kubernetes version: this field is generally available in modern versions, though older clusters may lack support or require feature gates.

### 3.4. Eligible Domains: Node Affinity, Taints, and Missing Labels

Domains are determined from **nodes matching policy rules**:

- `nodeAffinityPolicy: Honor`: counts only nodes matching the Pod's `nodeAffinity`/`nodeSelector` (current default behavior per docs).
- `nodeAffinityPolicy: Ignore`: ignores node affinity when computing topology spread; **does not** let the Pod schedule onto nodes violating hard node affinity.
- `nodeTaintsPolicy: Honor`: excludes nodes with untolerated taints from eligible domains.
- `nodeTaintsPolicy: Ignore`: includes tainted nodes in spread math (default); the scheduler still enforces taint/toleration checks at bind time.
- Nodes missing the chosen `topologyKey` are excluded from distribution for that key; audit labels across all node pools.

When specifying both **zone spread** and **hostname spread**, the scheduler evaluates **both constraints**; if both use `DoNotSchedule`, a Pod is placed only when both pass. That improves dispersion, though it increases `Pending` risk if nodes or Zones are scarce.

## 4. Affinity and Anti-Affinity: Conditional Pod Placement

### 4.1. `nodeSelector` vs. Node Affinity

`nodeSelector` is a concise way to require exact node labels:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
~~~

`nodeAffinity` is more expressive: multiple expressions, value lists, weighted preferences, and two enforcement levels:

- **`requiredDuringSchedulingIgnoredDuringExecution`**: **hard** — new Pods only schedule onto matching nodes.
- **`preferredDuringSchedulingIgnoredDuringExecution`**: **soft** — the scheduler prefers matching nodes, falling back to others if unavailable.
- **`IgnoredDuringExecution`**: if node labels change after a Pod is scheduled, the Pod **is not automatically evicted because of that affinity rule**.

If **both `nodeSelector` and `nodeAffinity`** are set, nodes must satisfy **both**. Inside hard node affinity, multiple `nodeSelectorTerms` combine with **OR**; multiple `matchExpressions` within **one term** combine with **AND**.

Example: require Linux, **prefer** the `stable` node pool:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/os
              operator: In
              values: ["linux"]
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 70
        preference:
          matchExpressions:
            - key: workload-tier
              operator: In
              values: ["stable"]
~~~

`workload-tier=stable` is a **custom node pool label**, not an automatic ACK built-in label. When configuring node pool labels, check ACK rules for preserving/reapplying labels during upgrades or ECS replacements.

### 4.2. Pod Affinity: Placing Two Workloads Near Each Other

`podAffinity` selects nodes based on **co-located Pods** in the same topology domain. For example, placing web Pods near cache Pods to reduce cross-AZ latency:

~~~yaml
affinity:
  podAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        podAffinityTerm:
          labelSelector:
            matchLabels:
              app: course-cache
          topologyKey: topology.kubernetes.io/zone
~~~

Meaning: **prefer** Zones hosting `app=course-cache` Pods. If no cache Pod or eligible node exists, web Pods can still schedule because this is a **soft rule**. Avoid blindly making pod affinity hard when cache Pods themselves could disappear; that can create circular dependencies and leave web Pods `Pending`.

### 4.3. Pod Anti-Affinity: Separating Replicas

~~~yaml
affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchLabels:
              app: learning-web
          topologyKey: kubernetes.io/hostname
~~~

This rule **prefers not** placing two `learning-web` Pods on the same hostname. If nodes are scarce, the scheduler can still co-locate them. Switching to `requiredDuringSchedulingIgnoredDuringExecution` on hostname allows only one matching Pod per node; 4 replicas require at least 4 eligible nodes—easily going `Pending` if a node pool scales down.

**Hard pod anti-affinity with custom `topologyKey`** may be restricted to `kubernetes.io/hostname` by the `LimitPodHardAntiAffinityTopology` admission controller depending on cluster configuration. For strict Zone balance, `topologySpreadConstraints` is usually clearer.

### 4.4. Namespaces and Label Selectors in Pod Affinity

Without `namespaces` or `namespaceSelector`, pod affinity/anti-affinity checks Pods in the **same namespace**. To match across namespaces, specify namespace selection explicitly and check organizational policy risks. Avoid overly generic selectors like `app=web` if multiple teams share that label, as unrelated workloads could interfere with each other's scheduling.

Inter-pod affinity/anti-affinity requires the scheduler to evaluate pairwise Pod relationships, which can slow scheduling in large clusters (Kubernetes recommends caution beyond several hundred nodes). For simple **replica dispersion**, prefer `topologySpreadConstraints` over large numbers of hard anti-affinity rules.

### 4.5. Choosing the Right Mechanism by Intent

| Intent | Preferred Mechanism | Example |
| --- | --- | --- |
| Keep Pods on Linux/GPU nodes | Hard node affinity / `nodeSelector` | `kubernetes.io/os=linux` |
| Prefer On-Demand/stable ECS pool | Soft node affinity | `workload-tier=stable` |
| Spread 6 replicas across 3 AZs | Topology spread by `zone` | `maxSkew: 1` |
| Avoid two replicas on one node | Topology spread by `hostname` or pod anti-affinity | Hard/soft depending on pool capacity |
| Place web near cache in same AZ | Pod affinity by `zone` | `app=course-cache` |
| Keep at least N Pods healthy during drain | PDB | `minAvailable: 3` |
| Shift traffic before Pod stops | Readiness, `preStop`, termination | Graceful connection close/shutdown |

**Hard constraints do not create capacity.** Without nodes having enough CPU, memory, volume topology, or matching labels, the scheduler cannot invent valid slots. Ensure node autoscaling can provision in the right AZ/instance type and monitor `FailedScheduling` reasons.

## 5. PodDisruptionBudget: Controlling Intentional Evictions

A **PodDisruptionBudget (PDB)** is a `policy/v1` resource specifying how many healthy Pods must remain when an actor uses the **Eviction API** to perform a **voluntary disruption**—such as `kubectl drain`, or ACK replacing system disks / upgrading node pools and migrating Pods elsewhere.

Not every Pod loss is governed by a PDB.

### 5.1. Voluntary vs. Involuntary Disruptions

| Scenario | Disruption Type | Can PDB Block It? |
| --- | --- | --- |
| `kubectl drain` using Eviction API | **Voluntary** | **Yes**, if PDB matches and Eviction API is honored |
| ACK node pool upgrade draining before node swap | **Voluntary** | **Yes**, per supported ACK workflow |
| Node autoscaler shrinking nodes via eviction | **Voluntary** when eviction is used | **Yes** if the component respects PDBs |
| Sudden ECS host crash / power loss | **Involuntary** | **No** |
| Entire Availability Zone loses connectivity | **Involuntary** | **No** |
| Forced Spot ECS reclamation | **Involuntary** | **Not guaranteed**; even with advance notice, PDB cannot keep the VM alive |
| Direct `kubectl delete pod` | Bypasses budget-aware Eviction API | **Not blocked by PDB like drain** |
| Deployment rolling update | Controller replaces Pods per rollout strategy | **PDB does not directly govern** rollouts |
| `kubectl scale deployment` reducing replicas | Updates controller desired state | **Not protected by PDB as an eviction** |

**A PDB is not an "anti-delete switch."** It preserves availability **during compliant voluntary operations using the Eviction API**; node crashes, AZ outages, and direct Pod deletions must be tolerated via replicas, health checks, persistence, and retries.

### 5.2. `minAvailable` and `maxUnavailable`

A typical PDB selects Pods via `spec.selector.matchLabels` and sets **exactly one** of:

- `minAvailable`: minimum count or percentage of Pods that must remain healthy.
- `maxUnavailable`: maximum count or percentage of Pods allowed to be unavailable relative to controller desired replicas.

Example Deployment with **4 replicas**, all `Ready`:

| PDB | Healthy Pods Required (Expected) | Initial `disruptionsAllowed` |
| --- | ---: | ---: |
| `minAvailable: 3` | 3 | **1** |
| `maxUnavailable: 1` | 3 | **1** |
| `minAvailable: 100%` | 4 | **0** — drain has no room |
| `maxUnavailable: 0` | 4 | **0** — drain blocked |
| `minAvailable: 50%` | 2 | **2** |
| `maxUnavailable: 25%` | 3 | **1** |

When using percentages, Kubernetes **rounds up** the Pod count. For instance, with 3 replicas, `maxUnavailable: "30%"` permits **ceil(0.9) = 1** Pod, allowing over 30% unavailability. Never use percentages without checking rounding at small replica counts.

With `minAvailable: 3` and 4 desired replicas:

~~~text
Desired replicas = 4
Current healthy = 4
Desired healthy = 3
Disruptions allowed = 1   # one Ready Pod may be evicted

After one Pod loses Ready:
Current healthy = 3
Desired healthy = 3
Disruptions allowed = 0   # wait for recovery

When replacement Pod turns Ready:
Current healthy = 4
Desired healthy = 3
Disruptions allowed = 1   # drain may proceed
~~~

**Note:** Live status depends on Pod `Ready` state, controller scale, granted evictions, and PDB controller sync timing. Never compute `disruptionsAllowed` in a script and treat it as authoritative; read `kubectl get pdb`.

### 5.3. Sample PDB and Selector Rules

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: learning-web-pdb
  namespace: demo-ha
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: learning-web
  unhealthyPodEvictionPolicy: AlwaysAllow
~~~

- **Selector must match** the Pod template managed by the Deployment/StatefulSet. Matching zero Pods protects nothing.
- `unhealthyPodEvictionPolicy: AlwaysAllow` allows evicting **Running but unhealthy Pods**, preventing drains from stalling solely on a `CrashLoopBackOff` or unready Pod. **Healthy** Pods still respect the budget. Verify **Kubernetes/ACK version support** before using this field.
- The default when omitted behaves like **`IfHealthyBudget`**: Running unhealthy Pods can only be evicted if the app already meets the healthy budget. While protective in some cases, it can block maintenance when a broken Pod stays stuck.
- Never let **multiple PDBs select the same Pod**; overlapping selectors can cause evictions to be rejected.
- With Deployment + HPA, PDB tracks the **current desired replicas** from the owner; re-verify behavior as HPA scales.

### 5.4. PDB and Readiness

PDB counts **healthy Pods** primarily via the `Ready` condition, not whether business API requests succeed. Consequently:

- A `Running` Pod is **not healthy** if its readiness probe fails.
- A `Ready` Pod might still return application errors if its readiness probe is poorly written.
- Combine PDB with **readinessProbe**, graceful termination, connection draining, and rescheduling.
- A newly created replacement Pod that is not yet `Ready` **does not restore `disruptionsAllowed`**.

**Misconfigured PDB example:** A **1-replica** Deployment with `minAvailable: 1` permits zero voluntary evictions. During ACK node pool maintenance, drains can hang indefinitely or time out. The real fix is **adding replicas and capacity**, not deleting PDBs or blindly passing `--force`.

## 6. Combining All Three Mechanisms in One ACK Deployment

### 6.1. Deployment Goals

Example `learning-web` workload:

- **4 replicas** of an illustrative web server.
- **2 Zones** in ACK node pools with at least **4 worker nodes** total to test dispersion.
- **Soft topology spread by Zone and hostname** to prefer a 2/2 split while still scheduling if one Zone runs out of capacity.
- **Soft pod anti-affinity** to avoid co-locating replicas on the same node when resources allow.
- **Soft node affinity** preferring custom-labeled `workload-tier=stable` nodes without hard lock-in.
- **PDB `minAvailable: 3`** so drains disrupt at most one healthy Pod when all 4 are healthy.
- **RollingUpdate** with explicit `maxSurge: 1` and `maxUnavailable: 0`, because PDB does not govern rollouts.
- Readiness/liveness probes, resource requests, and graceful termination.

**Why use soft spread here?** If Zone A runs out of capacity, the scheduler can still place Pods in Zone B to maintain serving capacity, trading off an uneven split like 1–3 or 0–4. For workloads requiring strict Zone dispersion over serving capacity, switch selected rules to `DoNotSchedule`, accepting `Pending` Pods and designing fallbacks.

### 6.2. Complete Lab Manifest

Save under any chosen name, e.g., `learning-web-ha.yaml`, **in your own controlled lab directory** (this lesson provides the manifest text without writing cluster files directly):

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-ha
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-web
  namespace: demo-ha
spec:
  replicas: 4
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: learning-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: learning-web
    spec:
      terminationGracePeriodSeconds: 30
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: learning-web
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: learning-web
      affinity:
        nodeAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 50
              preference:
                matchExpressions:
                  - key: workload-tier
                    operator: In
                    values: ["stable"]
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: learning-web
                topologyKey: kubernetes.io/hostname
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
---
apiVersion: v1
kind: Service
metadata:
  name: learning-web
  namespace: demo-ha
spec:
  type: ClusterIP
  selector:
    app: learning-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: learning-web-pdb
  namespace: demo-ha
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: learning-web
  unhealthyPodEvictionPolicy: AlwaysAllow
~~~

**This manifest illustrates scheduling mechanics**, not production security or performance tuning. `nginx:stable-alpine` is a demo image; production must use vetted images pinned by version/digest with non-root settings, NetworkPolicies, secrets, and tuned resources.

**`preStop: sleep 5` only simulates a shutdown pause** and does not guarantee all active requests finish. Real apps must stop accepting new connections, clean up state, align with readiness/Service endpoint sync, and close connections within `terminationGracePeriodSeconds`. Long jobs need external checkpoints.

### 6.3. Why Not Cram Every Hard Rule into One Manifest?

If you simultaneously enforce:

- hard `nodeAffinity` pinning to pool A,
- hard `podAntiAffinity` by hostname,
- `topologySpreadConstraints DoNotSchedule` across 3 Zones,
- `minDomains: 3`,
- PDB `minAvailable: 100%`,

then a single pool running low on capacity or one Zone outage leaves **new Pods Pending** while the PDB **blocks draining old nodes**. Maintenance stalls and missing replicas cannot recover. That is not "strict HA"—it is a **self-inflicted scheduling deadlock**.

**How to balance:** Keep **hard** rules only for invariants like CPU/OS architecture, security isolation, or mandatory volume locality; use **soft** rules for topology/cost preferences when uptime matters most; size PDBs for tolerable disruption; and maintain spare node pool capacity.

## 7. Multi-Zone ACK: Verify Infrastructure Before Demanding Pod Spread

### 7.1. Node Pools Must Span Multiple AZs

ACK docs recommend:

1. Configuring **multiple vSwitches across Zones** when creating a node pool, or using separate per-Zone pools.
2. Considering **Distribution Balancing** scaling policies to balance ECS worker nodes across AZs.
3. Evaluating **deployment sets** to spread ECS instances across physical hosts where supported.
4. Ensuring node pools have enough **Ready nodes and capacity** for all replicas plus maintenance headroom.
5. Verifying `topology.kubernetes.io/zone` and `kubernetes.io/hostname` labels after nodes join or rotate.
6. Reviewing **taints/tolerations, node selectors, StorageClasses, quotas, Pod IPs, and vSwitch IPs**—all affect scheduling.
7. If using cluster autoscaler, testing Pending Pod scenarios to prove it can actually scale in **the required Zone and instance type**.

Kubernetes cannot distribute 4 replicas 2/2 if ACK only has eligible worker nodes in **one Zone**. Likewise, a cloud disk PVC **bound to a specific Zone** can block a Pod from shifting Zones regardless of spread rules.

### 7.2. Comparing Desired State vs. Reality

~~~bash
# Read-only; verify kubectl points to the right ACK cluster.
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname

# After applying the lab manifest:
kubectl -n demo-ha get deploy learning-web
kubectl -n demo-ha get pods -o wide -l app=learning-web
kubectl -n demo-ha get pdb learning-web-pdb -o wide

# To inspect placement reasoning:
kubectl -n demo-ha describe pod <POD_NAME>
kubectl -n demo-ha get events --sort-by=.lastTimestamp
~~~

A `Running` Pod does not prove a 2/2 split; **map Pod → Node → Zone** and count explicitly. `kubectl get pods -o wide` shows each Pod's Node, and `kubectl get nodes -L topology.kubernetes.io/zone` maps Nodes to Zones.

### 7.3. Interactions with Storage, Networking, and Compute Types

| Component | Multi-Zone Risk | Mitigation |
| --- | --- | --- |
| **Alibaba Cloud Disk CSI/PVC** | Disk/PV is Zone-bound; Pod in another Zone cannot attach | Check PV `nodeAffinity`, StorageClass binding mode, design volume/replication |
| **NAS / OSS object storage** | Accessed over network; varying latency, permissions, and costs | Pick fitting storage tier; measure bandwidth and SLA |
| **RDS/PolarDB** | Web replicas span Zones, yet primary DB remains a bottleneck | Use HA database deployments and tested failover connections |
| **Ingress/ALB/NLB** | Backends span AZs, yet LB/target health has limits | Configure multi-Zone LB, health checks, and graceful draining |
| **ECS Spot node pools** | Nodes can be reclaimed involuntarily | Keep an On-Demand baseline for critical services; never rely on PDB against reclaims |
| **ECI virtual nodes** | Scheduling/resource policies, annotations, and stock differ from ECS | Check ACK/ECI guidance for your cluster type and version |
| **Cross-zone traffic** | Network fees and latency can increase | Measure traffic, co-locate judiciously without sacrificing HA |
| **vSwitch/IP quota** | Zone has spare CPU yet runs out of Pod/node IPs | Monitor ENI/Pod IP quotas and size vSwitches with headroom |

## 8. PDB During Drains and ACK Node Pool Upgrades

### 8.1. Execution Flow

~~~mermaid
sequenceDiagram
  participant OP as Operator/ACK Node Upgrade
  participant API as Kubernetes API
  participant PDB as PDB Controller
  participant N as Node A
  participant RS as ReplicaSet
  participant S as Scheduler/Nodes B,C
  OP->>API: Cordon node A and request Eviction
  API->>PDB: Check disruptionsAllowed
  alt Budget permits
    PDB-->>API: Allow eviction
    API->>N: Terminate Pod per grace period
    RS->>API: Create replacement Pod
    API->>S: Schedule per spread + affinity
    S-->>PDB: New Pod becomes Ready
    OP->>API: Proceed to next eviction
  else Budget is 0
    PDB-->>API: Temporarily reject eviction
    OP->>API: Retry until healthy recovers or timeout
  end
~~~

**ACK node pool upgrades using system disk replacement** **drain** first, evicting Pods to healthy nodes while honoring PDBs. ACK documentation updated in 2026 notes a **default drain timeout of 30 minutes**; if Pods fail to migrate within that window, the upgrade task may halt to preserve stability. This describes the corresponding ACK upgrade flow; not all node update modes drain identically.

### 8.2. PDB vs. Deployment RollingUpdate

**During a Deployment image rollout:**

- `strategy.rollingUpdate.maxUnavailable` and `maxSurge` control Pod replacement order for that Deployment.
- PDB **does not directly constrain** the Deployment controller during rolling updates, though unready Pods from a rollout still reduce `disruptionsAllowed` for concurrent drains.
- Configure **both** rollout strategy and PDB, never PDB alone.

**During a node pool upgrade:**

- Replacing a node triggers eviction across diverse workloads co-located on that node.
- Each workload has its own PDB; ACK/drain respects every applicable PDB.
- If any critical workload's Pod is blocked by its PDB without capacity to recover, the node upgrade may time out.
- Never set concurrent node upgrades higher than **actual fault tolerance**; having PDBs on individual apps does not guarantee whole-cluster capacity.

### 8.3. Why Can a PDB Deadlock Maintenance?

Suppose a **4-replica** Deployment has `minAvailable: 3`, yet **only 3 Pods are Ready** because the 4th is Pending due to hard affinity or resource shortages. When an operator runs `kubectl drain`, `disruptionsAllowed=0`, blocking eviction of any healthy Pod. Steps:

1. Identify why the 4th Pod is Pending.
2. Add nodes or fix labels, taints, volumes, or image/readiness issues.
3. Wait for the new Pod to become **Ready** so PDB permits one voluntary eviction.
4. If emergency maintenance cannot wait, obtain owner approval to adjust the budget/load/maintenance plan with full service-impact awareness. **Never use force eviction to "skip PDB quickly."**

The `replicas: 1` with `minAvailable: 1` case is a classic indefinite hang—you cannot keep 1 Pod Ready while voluntarily evicting the sole replica with no spare.

### 8.4. Pre/Post ACK Upgrade Runbook

**Before:**

- Verify **ACK cluster version, node pools, Zone distribution, and upgrade mode**.
- Check Kubernetes version compatibility for `policy/v1` and advanced fields; adjust manifests accordingly.
- Confirm all critical workloads have ≥2 replicas, proper readiness, Pods across multiple nodes, and non-deadlocking PDBs.
- Verify headroom on sibling nodes and working HPA/cluster-autoscaler; verify PVCs can mount on replacement nodes.
- Run `kubectl get pdb -A` and verify **`ALLOWED DISRUPTIONS`** before draining.
- Pick a maintenance window, snapshot/backup persistent data if needed, and set conservative upgrade concurrency.
- Monitor ALB/NLB connectivity, service latency, queue backlogs, and alerts.

**During:**

- Watch evictions, PDB status, Pending Pods, `FailedScheduling` events, and time-to-Ready.
- On `Cannot evict pod as it would violate the pod's disruption budget`, diagnose root cause instead of forcing.
- Avoid changing `replicas`, `PDB`, `nodeAffinity`, and node pool sizes simultaneously without a clear baseline.

**After:**

- Confirm nodes return `Ready`, apps have full replicas, and Zone balance meets goals.
- Verify `PDB.disruptionsAllowed` recovers once healthy.
- Check error rates, p95 latency, dropped connections, and volume mounts.
- Record versions, drain duration, and improvements in the runbook for next time.

## 9. Hands-On Lab: Deploy, Observe Spread, and Test Node Maintenance

### 9.1. Safe Lab Preparation

Use an **authorized lab ACK cluster**—never production node pools or nodes carrying critical data. Prerequisites:

- ACK cluster with ECS workers in at least **2 Zones** and at least **4 Ready nodes** reasonably balanced. Single-Zone clusters can still practice hostname spread and PDBs, but **cannot demonstrate cross-AZ availability**.
- Kubernetes version supporting `policy/v1` PDB and the fields used. If `unhealthyPodEvictionPolicy` is unsupported, adjust the manifest to match your ACK version.
- `kubectl` pointing to the right ACK context with permissions to create namespaces/Deployments/Services/PDBs in allowed scopes.
- Permissions to inspect node labels and events; **only run drain if authorized to administer the lab cluster**.
- Sufficient **CPU/memory/IP headroom** in the node pool for Pods to reschedule without waiting for new ECS VMs.
- Cost awareness: ECS nodes, ACK, NAT/ALB/NLB (if created), logs, and add-ons still accrue charges; set budgets and cleanup plans.

> **Never run `kubectl drain` on production nodes "just to try it."** Draining impacts **every evictable Pod on that node**, not just `learning-web`; other workloads may have their own PDBs or unsaved `emptyDir` data.

### 9.2. Step 1 — Confirm Real Topology

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname

# Inspect labels and taints on a lab node only.
kubectl describe node <LAB_NODE_NAME>
~~~

Record observations:

| Node | Zone from Label | Ready | Important Taints? | Available CPU/Memory |
| --- | --- | --- | --- | --- |
| `node-a1` | Measure | Measure | Measure | Measure |
| `node-a2` | Measure | Measure | Measure | Measure |
| `node-b1` | Measure | Measure | Measure | Measure |
| `node-b2` | Measure | Measure | Measure | Measure |

If the cluster only has nodes in one Zone, adapt the lab topology or limit verification to **hostname spread**; never fabricate two-Zone results.

### 9.3. Step 2 — Deploy Manifests

Use `learning-web-ha.yaml` from Section 6 in your authorized lab folder:

~~~bash
# Cluster-mutating operations: run ONLY on the verified ACK lab context.
kubectl apply -f learning-web-ha.yaml

# Wait for 4 Available replicas.
kubectl -n demo-ha rollout status deployment/learning-web --timeout=180s

# Observe Deployment, Pods, and PDB.
kubectl -n demo-ha get deploy,svc,pdb
kubectl -n demo-ha get pods -l app=learning-web -o wide
kubectl -n demo-ha describe pdb learning-web-pdb
~~~

**Expected:** `AVAILABLE=4` if the cluster has capacity and pulls images cleanly. With four Ready Pods, PDB shows `ALLOWED DISRUPTIONS=1`. If fewer than four Pods are Ready, **do not proceed to drain**; investigate scheduler events, image pulls, networking, storage, and readiness first.

### 9.4. Step 3 — Measure Zone/Hostname Spread

Map Pods to Nodes and Nodes to Zones:

~~~bash
kubectl -n demo-ha get pods -l app=learning-web -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/hostname
~~~

Fill in:

| Zone | Actual Pod Count | Ideal Target (4 Replicas / 2 Zones) | Met? |
| --- | ---: | ---: | --- |
| Zone A | Measure | 2 | Check |
| Zone B | Measure | 2 | Check |

Because `ScheduleAnyway` is a **soft spread**, 2/2 is a **preference**, not a guarantee. If you see 3/1 or 4/0, inspect node capacity, labels, taints, image pulls, and competing scoring plugins. **Never assume Pods are balanced just because the node pool spans two Zones.**

### 9.5. Step 4 — Compare Hard vs. Soft Spread on Paper or in Isolated Staging

Leave the running workload intact. Before editing live policies, evaluate outcomes in a table:

| Scenario | Hard: `DoNotSchedule` + `maxSkew: 1` | Soft: `ScheduleAnyway` |
| --- | --- | --- |
| 2 Zones, 4 replicas, sufficient capacity | Can achieve 2/2 | Prefers 2/2 |
| 2 Zones, Zone A full, Zone B has room | May go `Pending` if placing in B makes skew > 1 | Can place in B to preserve capacity |
| 3 Zones, `minDomains: 3`, only 2 eligible Zones left | Excess Pods go `Pending` since global min = 0 | `minDomains` cannot be used in soft mode |
| Hard hostname anti-affinity, 4 replicas, 3 nodes | At least 1 Pod `Pending` | Soft hostname can co-locate Pods |
| Out of CPU/Pod IPs on all nodes | `Pending` regardless of spread mode | `Pending` due to resources, not preference |

To verify on a live cluster, create a **separate test Deployment with distinct names/labels** and tiny resources rather than flipping hard rules on a serving app. Never share `labelSelector` values across test Deployments, or they will count each other's Pods.

### 9.6. Step 5 — Observe PDB and Drain a Lab Node

**Proceed only if authorized to manage the lab node pool, the node hosts no critical workloads, spare capacity exists, and all four `learning-web` Pods are Ready.** Otherwise stop after **reading PDB status** and skip draining.

~~~bash
kubectl -n demo-ha get pdb learning-web-pdb -o wide
kubectl -n demo-ha describe pdb learning-web-pdb
kubectl -n demo-ha get pods -l app=learning-web -o wide

# Eviction-triggering operation: use ONLY a verified LAB node name.
# Do not pass --force or --disable-eviction to bypass PDB.
kubectl drain <LAB_NODE_NAME> --ignore-daemonsets --timeout=3m
~~~

During the drain, one Pod is evicted and the controller spawns a replacement. Until that replacement becomes Ready, the PDB drops `ALLOWED DISRUPTIONS` from **1** to **0**, blocking further evictions. If the same node held another matching Pod, drain waits until the budget recovers.

**If drain fails:** record the message, inspect the PDB, events, and Pending Pods—do not force-delete Pods. Afterward, **re-enable scheduling on the lab node**:

~~~bash
# Run only on the lab node that was cordoned/drained, with permission.
kubectl uncordon <LAB_NODE_NAME>

# Verify Pods, PDB, and Node readiness.
kubectl get nodes
kubectl -n demo-ha get pods -l app=learning-web -o wide
kubectl -n demo-ha describe pdb learning-web-pdb
~~~

Drain may refuse if the node runs Pods with `emptyDir`, unmanaged Pods, or other workloads. **Never reflexively add `--delete-emptydir-data` or `--force`**: those flags delete local data or bypass safeguards. Production clusters must follow dedicated maintenance runbooks.

### 9.7. Step 6 — Compare with a Deployment Rollout

In the lab namespace, restart the Deployment to observe the rolling strategy:

~~~bash
# Rolling update Pod replacement; lab apps only.
kubectl -n demo-ha rollout restart deployment/learning-web
kubectl -n demo-ha rollout status deployment/learning-web --timeout=180s

# Inspect replicas and PDB after rollout completes.
kubectl -n demo-ha get deploy learning-web
kubectl -n demo-ha get pdb learning-web-pdb -o wide
~~~

**Key observation:** Rollout pacing is governed by the Deployment's `maxSurge`/`maxUnavailable`, **not directly by the PDB**. However, the PDB still tracks healthy Pods and can make concurrent node drains wait if a rollout temporarily reduces readiness.

### 9.8. Step 7 — Clean Up the Lab

Only if `demo-ha` is an **isolated lab namespace with no shared resources**, delete it:

~~~bash
# ONLY run after verifying the namespace contains exclusively lab resources.
kubectl delete namespace demo-ha
~~~

Confirm the node is **uncordoned**, lab PDBs/Deployments are gone, and no stray external Alibaba Cloud resources remain. Never delete node pools, vSwitches, or production resources when cleaning up a lab.

## 10. Common Errors and Diagnostic Ordering

### 10.1. `Pending` Due to Topology/Affinity

| Symptom/Event | Possible Cause | Inspection/Fix |
| --- | --- | --- |
| `didn't match Pod's node affinity/selector` | Hard node affinity label/Zone mismatch, overly narrow `nodeSelector` | Check `kubectl describe pod`, `kubectl get nodes --show-labels`; fix label/constraint |
| `didn't match pod topology spread constraints` | `DoNotSchedule` + `maxSkew/minDomains` unsatisfied | Count Pods per eligible domain; relax rule or add capacity in target Zone |
| `didn't match pod anti-affinity rules` | Hard anti-affinity, too few hostnames, or overly broad selector | Add nodes, switch to soft if suitable, narrow selector |
| `Insufficient cpu/memory` | Nodes out of allocatable request capacity | Review resource requests, quotas, node autoscaling |
| `had untolerated taint` | Pod lacks matching toleration for tainted node | Inspect taints; avoid adding tolerations arbitrarily to dedicated nodes |
| Node missing `topology.kubernetes.io/zone` | Missing/misconfigured topology label; node excluded | Check node type, plugins, pool labels per ACK procedures |
| Pods `Pending` after AZ outage | Hard spread/`minDomains` or PV bound to lost Zone | Recalculate eligible domains; inspect PV/`nodeAffinity` and data failover |
| `volume node affinity conflict` | PV/Cloud Disk restricted to a specific AZ | Inspect PV/StorageClass/CSI; never force invalid cross-AZ mounts |
| Old Pods stay on one node after adding new nodes | Constraints only evaluate **at scheduling time**, no auto-rebalance | Perform controlled rollout/drain if rebalancing is needed |
| Node autoscaler fails to add nodes | Out of stock, exhausted vSwitch IPs, quota, or simulated node fails hard rules | Inspect autoscaler logs/events, pool/Zone/instance type, and limits |

### 10.2. PDB and Eviction

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `kubectl drain` reports PDB violation | `disruptionsAllowed=0` | Check healthy Pods, add replicas, or fix unready Pods |
| PDB matches 0 Pods | Selector does not match Pod template labels/namespace | Fix selector and verify matching owner |
| `PDB minAvailable=100%` blocks all drains | Zero voluntary disruption budget | Set a budget with headroom, raise replicas, or adjust maintenance plan |
| PDB shows low `currentHealthy` | Failing readiness, CrashLoop, Pending, or image pull failure | Fix app, image, probes, or scheduler issues first |
| Unhealthy Pod stalls drain | Default `IfHealthyBudget` with unready Pod | Consider `unhealthyPodEvictionPolicy: AlwaysAllow` if supported; fix root cause |
| Deployment rollout drops more Pods than PDB seemed to allow | Deployment controller obeys rollout strategy, not PDB directly | Adjust `maxSurge`/`maxUnavailable`, readiness, and test rollouts |
| Node crashes despite strict PDB | PDB does not prevent involuntary disruptions | Use multi-node/AZ, multiple replicas, recovery, and backups |
| ACK upgrade times out waiting for Pod migration | PDB, hard scheduling, lack of capacity, storage locality | Check drain events, node pool headroom, PV, and app readiness |
| Multiple PDBs match one Pod | Overlapping selectors | Narrow selectors so at most one PDB owns each Pod set |
| Pod still deleted via `kubectl delete pod` | Direct delete bypasses Eviction API | Restrict RBAC, add audit/guardrails; do not treat PDB as a delete lock |

### 10.3. Investigation Sequence

1. **Right context and namespace?** Check `kubectl config current-context`, `kubectl get pods -A`.
2. **Is the Pod `Pending` or `Running` but `NotReady`?** Inspect `kubectl describe pod`, events, and probes.
3. **Are nodes/Zones available?** Run `kubectl get nodes -L topology.kubernetes.io/zone`, check capacity, taints, and quotas.
4. **Do constraints conflict?** Review `nodeSelector`, `nodeAffinity`, `podAffinity`/`antiAffinity`, and **all** `topologySpreadConstraints`.
5. **Are storage/networking blocking?** Inspect PVC/PV topology, CNI/ENIs, image pulls, and security policies.
6. **If drain is stuck**, inspect PDB `ALLOWED DISRUPTIONS`, `currentHealthy`, `desiredHealthy`, and co-located workloads on that node.
7. **If during an ACK upgrade**, check node pool upgrade history, stage, timeouts, cluster autoscaler, and OS/runtime changes.
8. **After remediation**, verify Ready replicas, actual placement distribution, SLO latency/error rates, and restored drain behavior.

No single YAML fits all workloads. First decide **which constraints are mandatory for safety vs. mere optimization hints** before changing `DoNotSchedule` to `ScheduleAnyway` or relaxing PDBs.

## 11. Monitoring and Cost: HA Is an Operational Outcome, Not Just YAML

### 11.1. Recommended Metrics

| Layer | Metric/Source | What to Watch |
| --- | --- | --- |
| Application | HTTP 5xx, p95/p99 latency, active connections | Does the service drop traffic when nodes rotate? |
| Pod readiness | Ready vs. desired replicas, restart count | How many replicas are actually serving? |
| Placement | Replicas per Zone / per hostname | Does spread match goals and hold after rescheduling? |
| Scheduling | Pending age, `FailedScheduling` rate, scheduler latency | Are hard rules or capacity shortfalls starving replicas? |
| PDB | `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` | Can drains start and finish cleanly? |
| Node pools | Ready nodes/Zone, autoscaler attempts, Spot vs. stable | Is there headroom in every AZ and spare vSwitch IPs? |
| Lifecycle | Drain duration, eviction failures, upgrade timeouts | Is node maintenance getting stuck? |
| Storage | PVC binding, disk topology, attach/mount failures | Can data still operate if Pods shift Zones? |
| Networking | ALB/NLB target health, cross-zone traffic | Is traffic routed and drained properly? |
| Billing | ECS/node counts, inter-AZ data transfer, LB/egress | Is HA headroom within budget? |

Use **ACK Console, Kubernetes Events, CloudMonitor/Prometheus-compatible monitoring, and SLS** according to deployed components. PDB status lives in the Kubernetes API; automated alerts require an exporter/collector scraping those metrics. Do not assume every metric is automatically available in CloudMonitor without verifying agents and integrations.

### 11.2. Trade-Offs Among HA, Performance, and Cost

- **Multi-AZ dispersion** reduces single-Zone failure impact while potentially increasing **cross-zone latency and traffic charges** between apps, databases, and caches.
- **Affinity co-location** lowers latency yet concentrates blast radius when critical Pods share a node or Zone.
- **Hard spread** enforces strong fault-domain isolation when capacity exists, yet risks replica shortages if an AZ loses capacity.
- **Strict PDBs** prevent simultaneous voluntary losses yet stall upgrades/drains when nodes lack headroom.
- **More nodes and replicas** raise compute bills; balance against business RTO, RPO, and SLOs.
- **Node autoscaling** replenishes capacity, subject to ECS boot latency and stock availability; never rely on it to beat tight maintenance timeouts.
- **Stateful workloads** need real storage/replication design; never treat topology spread as data replication.

The goal is not "2/2 forever at all costs," but **preserving serving capacity and clear recovery paths** with measured topology distribution and deliberate trade-offs.

## 12. Comprehensive Scenario Exercise

### 12.1. Scenario

A Spring Boot system on ACK serves **50,000 concurrent learners**. It uses ALB/Ingress, a stateless API, and HA RDS. The cluster sits in an Alibaba Cloud Region with **3 AZs**, yet the current node pool spans only two AZs and several Pods pile onto the same node. The team plans to upgrade the ACK node pool this weekend. The workload has **6 replicas**, a PDB of `minAvailable: 6`, and several nodes are nearly full.

### 12.2. Design and Operations Questions

1. Identify architectural flaws: why 3 AZs in a Region doesn't guarantee nodes/Pods in all 3 AZs; what does `minAvailable: 6` with 6 replicas do to a drain?
2. Propose node counts and vSwitches for **3 AZs**, node pool balancing, and maintenance headroom; account for quotas and ECS stock.
3. Write a topology spread constraint with **`maxSkew: 1` by Zone**. Compare `DoNotSchedule` vs. `ScheduleAnyway` if the 3rd AZ runs short on nodes.
4. With `minDomains: 3`, simulate having only two eligible Zones and 6 desired replicas. How many Pods go Pending and why?
5. Write **preferred** hostname pod anti-affinity and compare with hard anti-affinity if only 5 nodes exist for 6 replicas.
6. Propose node affinity preferring On-Demand/stable nodes for the API, while batch workloads can prefer Spot or ECI under separate policies.
7. Choose a workable PDB: e.g., `minAvailable: 5` or `maxUnavailable: 1` for 6 replicas; state the conditions required for drain to start.
8. Design Deployment RollingUpdate separately: with `replicas: 6`, `maxSurge: 1`, `maxUnavailable: 0`, explain why PDB does not replace rollout strategy.
9. Trace **cordon → eviction → replacement Pod → readiness → next drain** and identify potential stall points.
10. List pre-upgrade verification evidence: Ready Pods, PDB `disruptionsAllowed`, node pool health, capacity, PV topology, ingress health, and backups.
11. Assume one real Zone fails: explain why PDB **does not** stop Pod loss and how the scheduler/cluster autoscaler recovers, including the risk of hard topology constraints causing `Pending`.
12. Evaluate cross-AZ traffic impact, standby ECS cost, and RDS/OSS/NAS data locality requirements.
13. Design a dashboard tracking pending Pods, replicas-per-Zone, PDB status, drain duration, 5xx, and p95 latency.
14. Write a rollback/recovery runbook if the node upgrade stalls on a PDB, without using `--force` to bypass controls.

### 12.3. Assessment Matrix

| Criterion | Passing Evidence |
| --- | --- |
| Fault domains | Nodes/Pods actually spread across nodes/Zones, not just YAML on paper |
| Topology | `topologyKey`, `maxSkew`, `minDomains` justified with reasoning |
| Affinity | Hard vs. soft and pod vs. node affinity distinguished; valid selectors |
| PDB | Maintenance-friendly budget; voluntary eviction separated from node crash |
| Rollout | `maxSurge`/`maxUnavailable` aligned with readiness and PDB |
| Capacity | Headroom planned; autoscaler aligns with Zone/volume/IP constraints |
| Storage | Durable/replicated data; PVCs not forced across unsupported Zones |
| Observability | `Ready`, `Pending`, `disruptionsAllowed`, and drain duration tracked |
| Security | Only authorized roles alter node pools/PDBs; actions audited |
| Cost | Replica/headroom and cross-zone traffic costs quantified |
| Lab | Context, manifests, rollout, PDB, and post-drain recovery verified |
| Safety | No forced eviction/deletion of production Pods during testing |

### 12.4. Self-Check Questions

1. How does `topologySpreadConstraints` differ from `podAntiAffinity`?
2. How do `topology.kubernetes.io/zone` and `kubernetes.io/hostname` represent two fault-domain tiers?
3. Given counts `[2, 2, 1]` and `maxSkew: 1`, which Zone can a new Pod schedule into under `DoNotSchedule`?
4. Does `ScheduleAnyway` guarantee placing a Pod into the Zone with fewest replicas?
5. Can `minDomains: 3` leave Pods `Pending` when only 2 Zones remain?
6. Does `IgnoredDuringExecution` in node affinity evict a running Pod if node labels change?
7. If both `nodeSelector` and hard `nodeAffinity` are specified, how many conditions must the scheduler satisfy?
8. Why can hard hostname anti-affinity leave the 6th replica `Pending` on 5 nodes?
9. For PDB `minAvailable: 3` with 4 Ready replicas, how many concurrent voluntary evictions are permitted?
10. Does a PDB stop hardware node failures, Zone loss, or forced Spot ECS reclamation?
11. Does `kubectl delete pod` receive the same PDB protection as `kubectl drain`?
12. Does a PDB directly restrict Deployment `RollingUpdate`?
13. Why doesn't a `Running` yet `NotReady` Pod increase `disruptionsAllowed`?
14. When ACK upgrades nodes via system disk replacement, how does PDB interact with drain?
15. When a PDB blocks drain, should you pass `--force` to bypass the budget?
16. Does adding a node to a new Zone automatically migrate existing Pods to that Zone?
17. If a PVC uses a cloud disk in Zone A, can the Pod freely run in Zone B?
18. Why must HA cost planning include cross-zone traffic and node headroom?

**Answer guide:** (1) Spread balances replica counts per topology domain, whereas anti-affinity checks matching Pod presence; (2) Zone vs. individual node; (3) Zone C; (4) No, it only scores as a preference; (5) Yes; (6) No; (7) All hard constraints simultaneously; (8) Not enough distinct hostnames; (9) One when all four are Healthy; (10) No; (11) No; (12) No, rollout strategy governs rollouts; (13) PDB evaluates `Ready`; (14) Drain uses the Eviction API and honors PDBs; (15) No—resolve the blocker or get formal approval; (16) No, only newly scheduled Pods evaluate new nodes; (17) Only if storage topology/replication supports it; (18) Those are real costs of fault-domain redundancy.

## 13. Summary and References

**Topology spread**, **node/pod affinity**, and **PodDisruptionBudget** complement each other:

- **Spread** prevents replicas from piling onto a single fault domain, choosing hard vs. soft enforcement based on capacity and recovery goals.
- **Affinity/anti-affinity** expresses node targeting, co-location, or separation; overly strict hard constraints can make Pods unschedulable.
- **PDB** bounds voluntary evictions during ACK drains/upgrades; it does not prevent sudden crashes or Deployment-initiated rollouts.
- **Real production apps** require adequate replicas, readiness, graceful shutdown, multi-Zone node pools, valid storage topology, and dashboards confirming real dispersion and health.
- **Safe maintenance** means monitoring disruption budgets, rotating Pods within available headroom, and never forcing past PDBs without assessing impact.

### Official Kubernetes Documentation

- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — Assign Pods to Nodes: nodeSelector, affinity, anti-affinity](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Specifying a PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
- [Kubernetes — Disruptions: voluntary, involuntary and eviction](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Perform a Rolling Update on a Deployment](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/)

### Official Alibaba Cloud ACK Documentation

- [ACK — Recommended HA configurations for ACK clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-high-availability-architecture-recommend-configuration)
- [ACK — Upgrade a node pool; drain and PDB](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-updates)
- [ACK — Upgrade clusters and prepare nodes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/)
- [ACK — Node pool concepts and lifecycle](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/node-pool-overview)
- [ACK — Spread ECI-based Pods across Zones and configure affinities](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/spread-elastic-container-instance-based-pods-across-zones-and-configure-affinities)
