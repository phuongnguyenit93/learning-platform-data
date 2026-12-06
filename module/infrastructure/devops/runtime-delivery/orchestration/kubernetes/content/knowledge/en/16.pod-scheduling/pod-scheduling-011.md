# Reading FailedScheduling Events and Resolving Conflicting Constraints

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—while practicing deploying, updating, monitoring, and troubleshooting workloads under **desired state** and **safe operational** principles.

Within the **Pod Scheduling** chapter, this lesson tackles a common operational incident: Pods remain stuck in `Pending`, `FailedScheduling` Events repeat, and multiple constraints that look valid individually **leave zero nodes able to satisfy all of them simultaneously**.

After this lesson, you will be able to:

1. Distinguish Pods waiting on the **scheduler** from Pods already bound to a node that failed at **kubelet/runtime**.
2. Read `PodScheduled=False`, `Unschedulable`, and `FailedScheduling`; interpret summary messages like `0/N nodes are available` accurately.
3. Separate **mandatory** constraints from **preferences** across `nodeSelector`, node affinity, Pod affinity/anti-affinity, taints/tolerations, and topology spread.
4. Inspect CPU/memory requests, extended resources, PVC/PV topology, `hostPort`, taints, and node conditions before picking a fix.
5. Understand why preemption or adding nodes **does not always resolve** constraint conflicts.
6. Practice creating a Deployment with two **guaranteed-conflicting** node conditions, reading Events, fixing the Pod template, and watching the scheduler reschedule cleanly.
7. Follow a controlled troubleshooting workflow without disabling security policies or disrupting live workloads.

> **Scope and Safety:** Resource modifications happen strictly inside an authorized **lab** namespace. Never delete, taint, or relabel production nodes, escalate cluster permissions, force-delete system Pods, or hardcode `spec.nodeName` to "bypass" the scheduler. Event wording varies across Kubernetes versions and scheduler configurations; always rely on live cluster evidence.

## 1. A Pending Pod Is Not Always a Scheduler Failure

When you submit a Deployment, Job, or standalone Pod, the API server persists the object, admission checks policies, controllers create Pods when needed, and the scheduler finds eligible nodes. After binding, **kubelet** prepares images, networking, storage, and containers.

```mermaid
flowchart TD
    A["Manifest / controller creates Pod"] --> B["API server and admission"]
    B --> C{"Is Pod already bound to a node?"}
    C -->|"No"| D["Scheduler: Filter, Score, Bind"]
    D -->|"No eligible node"| E["Pod Pending; PodScheduled=False\nEvents: FailedScheduling"]
    D -->|"Eligible node found"| F["Pod.spec.nodeName populated"]
    C -->|"Yes"| F
    F --> G["Kubelet: image, volume, CNI, runtime"]
    G -->|"Success"| H["Container runs; check readiness"]
    G -->|"Failure"| I["Pending / ContainerCreating\nor container error state"]
```

Never glance solely at the `STATUS` column in `kubectl get pods` and blame the scheduler. Inspect at least:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

Key signals:

| Signal | What It Suggests | Next Step |
| --- | --- | --- |
| `spec.nodeName` empty, `PodScheduled=False`, reason `Unschedulable` | Scheduler found no eligible node | Read `FailedScheduling` and all active constraints |
| `spec.nodeName` set, Pod `ContainerCreating` | Scheduling likely finished; kubelet preparing container | Check image pull, CSI/PVC, CNI, sandbox, runtime |
| Pod `Running` yet `Ready=False` | Pod scheduled; issue is readiness or application | Inspect probes, endpoints, logs, dependencies |
| Deployment created no Pod, shows `FailedCreate` | Admission, quota, policy, or controller config issue | Read Deployment/ReplicaSet/Job Events; don't blame scheduler |
| Pod has unremoved `schedulingGates` | Pod held prior to entering scheduling | Inspect `SchedulingGated`/gates; don't confuse with `FailedScheduling` |

**Key point:** `FailedScheduling` signals **inability to pick a node at evaluation time**. It does not describe every reason a Pod fails to run.

### 1.1. Reading the `PodScheduled` Condition

In Pod YAML, you may see:

```yaml
status:
  conditions:
    - type: PodScheduled
      status: "False"
      reason: Unschedulable
      message: '0/3 nodes are available: ...'
```

This is an **illustrative status snippet**, not a manifest for creating Pods. Once the scheduler picks a node and binds successfully, `PodScheduled` turns `True`.

When `PodScheduled=False`, do not reach for `kubectl logs` first since no container has started: application logs cannot explain a `nodeAffinity` or taint conflict.

## 2. What Does a Scheduling Cycle Actually Check?

Conceptually, the scheduler processes pending Pods through plugin phases such as **PreFilter, Filter, Score, Reserve, Permit, PreBind, Bind** per its active profile. Not every plugin is enabled on every cluster; order and messaging depend on scheduler configuration.

- **Filter:** eliminates nodes failing mandatory requirements—insufficient CPU requests, missing GPUs, mismatched node affinity, untolerated taints, or incompatible volumes.
- **Score:** ranks nodes **that passed Filter** using preferences, resource balancing, soft affinity, and active plugins.
- **Bind:** assigns the Pod to the chosen node so kubelet can start containers.

If **zero nodes pass Filter**, the scheduler cannot "score to pick a close-enough node." That is what generates `FailedScheduling`.

```mermaid
flowchart LR
    P["Pod with hard constraints"] --> N1["Node A"]
    P --> N2["Node B"]
    P --> N3["Node C"]
    N1 -->|"Insufficient CPU"| X1["Eliminated"]
    N2 -->|"nodeSelector mismatch"| X2["Eliminated"]
    N3 -->|"Untolerated NoSchedule taint"| X3["Eliminated"]
    X1 --> F["Eligible node set = empty\nFailedScheduling"]
    X2 --> F
    X3 --> F
```

A single Pod can fail multiple checks on the **same node**. Read all reasons and compare constraints rather than mechanically adding counts in one Event sentence.

### 2.1. Hard Constraints vs. Soft Preferences

| Mechanism | Constraint Class | When Unmet |
| --- | --- | --- |
| `nodeSelector` | **Mandatory** | Node eliminated |
| `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` | **Mandatory** | Node eliminated |
| `nodeAffinity.preferredDuringSchedulingIgnoredDuringExecution` | **Preference** | Node can still be selected if hard constraints pass |
| `podAffinity.requiredDuringSchedulingIgnoredDuringExecution` | **Mandatory** | Nodes lacking required Pod/topology match eliminated |
| `podAntiAffinity.requiredDuringSchedulingIgnoredDuringExecution` | **Mandatory** | Nodes conflicting with existing Pods eliminated |
| `preferredDuringSchedulingIgnoredDuringExecution` in Pod affinity/anti-affinity | **Preference** | Influences score; does not eliminate all nodes |
| Untolerated `NoSchedule` taint | **Blocks new Pods** | Node eliminated |
| `PreferNoSchedule` taint | **Soft avoidance** | Does not strictly block Pods |
| `topologySpreadConstraints.whenUnsatisfiable: DoNotSchedule` | **Mandatory** | Nodes violating skew limit eliminated |
| `topologySpreadConstraints.whenUnsatisfiable: ScheduleAnyway` | **Preference** | Scheduler tries to balance while still scheduling |
| CPU/memory/extended resource requests | **Mandatory** in Filter | Nodes short on resources treated as ineligible |
| PV node affinity / volume binding | **Mandatory** per volume semantics | Nodes unable to attach/provision volume eliminated |

**Diagnostic rule:** If only soft preferences fail, the scheduler can still choose another node. When every node is eliminated, examine **mandatory conditions** to see whether their intersection is empty.

## 3. Decoding `FailedScheduling` Events

Example message:

```text
Warning  FailedScheduling  default-scheduler
0/4 nodes are available: 1 Insufficient cpu,
2 node(s) didn't match Pod's node affinity/selector,
1 node(s) had untolerated taint {dedicated: infrastructure}.
preemption: 0/4 nodes are available:
4 Preemption is not helpful for scheduling.
```

This is a **simulated example**, not rigid text every scheduler version emits identically. Real Events may combine clauses, phrase reasons differently, record multiple evaluation cycles, and display varied preemption messages.

### 3.1. Breaking Down Each Piece

- **`Warning`**: Warning Event type.
- **`FailedScheduling`**: Scheduler reason when no node was bound.
- **`default-scheduler`**: Reporting component in this example; clusters may run custom scheduler profiles or schedulers.
- **`0/4 nodes are available`**: During that pass, **none** of the four evaluated nodes were feasible candidates.
- **`Insufficient cpu`**: Available CPU based on **requests/Allocatable** fell short—**not simply 100% live CPU usage**.
- **`didn't match Pod's node affinity/selector`**: Nodes failed `nodeSelector` or required node affinity.
- **`had untolerated taint`**: Nodes carried a taint excluding the Pod.
- **`preemption`**: Scheduler additionally tested preemption (where applicable), finding no helpful victim plan in this example.

### 3.2. Never Add Counts as a Strict Node Partition Audit

Plugin failure counts are aggregated per plugin check. Depending on how the scheduler reports failures, **a single node can fail multiple checks**; counts across clauses do not always partition the node set cleanly.

For instance, `Insufficient cpu` and `node affinity mismatch` can both apply to the same node, while Events omit full Filter and topology details. Gather the **Pod spec + Node labels/taints/allocatable + running workloads** to verify.

### 3.3. Events Are Point-in-Time Signals

Multiple `FailedScheduling` Events can appear with evolving messages:

- Autoscaler added a node, yet the GPU device plugin hasn't registered GPUs yet.
- Another Pod completed, freeing CPU requests.
- A node was cordoned or received a new taint.
- A new PVC finished provisioning and bound.
- Someone updated the Pod template via a controller.

Never treat an old Event line as permanent truth. Events aggregate, expire via TTL, and are not an audit log. Compare `LAST SEEN`, `COUNT`, `metadata.creationTimestamp`, and live Pod/Node state.

### 3.4. Core Information-Gathering Commands

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp

# Inspect Pod spec and conditions for schedulerName, affinity, requests, volumes
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

With appropriate permissions, also inspect nodes:

```bash
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl describe node NODE_NAME
```

**Data hygiene note:** `get pod -o yaml` can expose environment variables, internal paths, and sensitive config; review and redact before pasting into tickets or chat.

## 4. Conflicts Between `nodeSelector` and Node Affinity

This is a frequent mistake when multiple tools or templates layer placement rules together.

### 4.1. `nodeSelector` Is Mandatory

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
```

The Pod fits only nodes labeled `kubernetes.io/os=linux`. Nodes with other values or missing the label are eliminated.

### 4.2. Required Node Affinity Is Also Mandatory

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
                  - zone-b
```

The Pod fits only nodes with a listed zone label **while also satisfying `nodeSelector`** if present.

### 4.3. AND/OR: Commonly Misread Logic

Combination rules:

1. **`nodeSelector` AND required node affinity**: both must hold.
2. Multiple **`nodeSelectorTerms`** in required node affinity are **ORed**: satisfying any one term suffices.
3. Multiple **`matchExpressions` inside one term** are **ANDed**.
4. With `operator: In`, multiple entries in `values` are **ORed** for **that single key**.
5. Preferred node affinity adds score points yet **cannot fix** a conflicting required constraint.

```text
nodeSelector
  AND
(nodeSelectorTerm_1 OR nodeSelectorTerm_2 OR ...)

nodeSelectorTerm_1 =
  expression_A AND expression_B AND ...

expression_A with operator In =
  key has value in {value_1, value_2, ...}
```

Requiring `kubernetes.io/os=linux` via `nodeSelector` while simultaneously requiring `kubernetes.io/os=windows` via required node affinity is a **logical contradiction**, since one node cannot carry two different values for the same label key.

### 4.4. "IgnoredDuringExecution" Does Not Mean Optional

`requiredDuringSchedulingIgnoredDuringExecution` means the constraint is **mandatory at scheduling time**; if node labels change **after the Pod is scheduled**, the scheduler does not evict the Pod solely because node affinity stopped matching.

Never alter labels post-scheduling hoping to "relocate" already-misplaced Pods. Check controllers, taints/eviction, workload health, and Pod replacement workflows to move Pods properly.

### 4.5. Resolving Conflicts

- Confirm the **actual goal**: Linux nodes only, a GPU pool, or a specific zone?
- Inspect **existing** labels via `kubectl get nodes --show-labels`.
- Ensure **at least one node** satisfies the intersection of all hard constraints.
- Switch to preferred affinity if the requirement is only a preference rather than mandatory.
- If two policies come from a Helm chart and an admission webhook/Operator, fix the **desired-state source**, not merely live spawned Pods.

**Never attach fake labels to nodes** or relax `nodeSelector` so far that workloads land on nodes lacking required OS, security, or hardware traits.

## 5. Taints and Tolerations: Permitted, Not Forced

Nodes carry **taints** to keep unsuitable Pods out. Pods with matching **tolerations** are permitted past that restriction according to the taint's effect.

Example node taint:

```text
dedicated=infra:NoSchedule
```

A Pod lacking a matching toleration is eliminated from that node:

```text
1 node(s) had untolerated taint {dedicated: infra}
```

Sample toleration:

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: infra
      effect: NoSchedule
```

This is a **Pod spec snippet**. It does not command "schedule this Pod onto infra nodes": it only removes **one barrier**. If that node lacks CPU or fails node affinity, the Pod still stays `Pending`.

### 5.1. Distinguishing the Three Effects

| Effect | Core Behavior | When Reading FailedScheduling |
| --- | --- | --- |
| `NoSchedule` | Blocks new Pods lacking a matching toleration | Likely reason node was eliminated |
| `PreferNoSchedule` | Prefers avoiding placement without hard blocking | Should not be treated as a hard blocker |
| `NoExecute` | Prevents non-tolerating Pods from remaining, evicting running Pods | Affects both placement and Pod lifecycle |

System taints such as `node.kubernetes.io/not-ready`, `node.kubernetes.io/unreachable`, node pressure, or dedicated pool taints must be read in context. Never delete system taints just to rush a lab Pod onto a node.

### 5.2. `Exists` Is Not Equivalent to `Equal`

```yaml
tolerations:
  - key: dedicated
    operator: Exists
    effect: NoSchedule
```

This tolerates any value for that key/effect under `Exists` semantics, giving it broader reach than `Equal` with a specific value. **Never add `operator: Exists` with empty key/effect to "tolerate everything"** if the workload isn't authorized for sensitive nodes.

### 5.3. Cordon Differs From Taints

A node marked with `kubectl cordon` sets `spec.unschedulable: true`. The scheduler avoids placing new normal Pods on cordoned nodes even if Pods tolerate other taints. Verify with:

```bash
kubectl get nodes
kubectl describe node NODE_NAME
```

Running `uncordon` requires authority and maintenance runbook sign-off, never an impulsive fix for Pending Pods.

## 6. CPU/Memory Requests, GPUs, and Reserved Capacity

### 6.1. Scheduler Uses Requests, Not `kubectl top`, to Calculate Room

Suppose a node has:

```text
Allocatable CPU:             2000m
Accounted requests:          1800m
New Pod needs:                300m
Measured CPU usage:           100m
```

The new Pod **does not fit** by requests because `1800m + 300m = 2100m`, exceeding `2000m` allocatable—despite tiny live usage.

`Insufficient cpu` thus does not mean the node is hitting 100% CPU utilization; it means total scheduled request commitments exceed available allocatable headroom.

Related commands:

```bash
kubectl describe node NODE_NAME
kubectl top node NODE_NAME
kubectl get pods -A -o wide
```

`kubectl top` requires Metrics Server/metrics pipelines; lacking metrics does not disable scheduling. The `Allocated resources` section of `describe node` displays accounted requests/limits, not live usage graphs.

### 6.2. Multiple Containers Raise Total Pod Requests Beyond Expectations

Example:

| Component | CPU Request | Memory Request |
| --- | ---: | ---: |
| Main container | 300m | 256Mi |
| Regular sidecar | 100m | 64Mi |
| **Total app containers** | **400m** | **320Mi** |

Looking only at the main container's `resources` underestimates the Pod's demand. Regular **init containers** apply sequential peak rules; **native sidecars** (`initContainers` with `restartPolicy: Always`) overlap with app containers and add to totals. Pod overhead or pod-level resource specs in supported versions can also contribute.

Never blindly add all init containers as if they ran concurrently; inspect the Pod spec and your cluster's resource rules.

### 6.3. Limits and Admission Defaults Can Alter Effective Requests

When a container declares a **limit** without a **request** for that resource and no other default applies, Kubernetes can default the request to match the limit. `LimitRange` can also inject requests/limits.

If a manifest has only:

```yaml
resources:
  limits:
    cpu: "2"
    memory: "4Gi"
```

the live Pod may end up requesting 2 CPUs and 4 GiB, leaving the scheduler unable to place it. Inspect the **post-admission Pod**, not just your local YAML file.

### 6.4. GPUs and Extended Resources

A Pod declaring:

```yaml
resources:
  limits:
    nvidia.com/gpu: "1"
```

normally requires the scheduler to find a node with at least one allocatable GPU under that resource name. If no GPU nodes exist, the resource name is misspelled, or existing Pods hold every GPU, Events report `Insufficient nvidia.com/gpu`.

Low GPU utilization **does not mean GPUs are free to schedule**, because requests differ from live usage; adding CPU-only nodes also won't help. Never write `nvidia.com/gpu: "500m"` expecting half a GPU: traditional extended resources require integer quantities.

### 6.5. Quotas Differ From the Scheduler

`ResourceQuota` governs namespace budgets. If Pod creation is **rejected** for exceeding quota, you see `FailedCreate` on the ReplicaSet/Job with **zero Pods for the scheduler to consider**. If the Pod exists and hits `FailedScheduling` due to allocatable capacity, that is the scheduler layer.

Inspect:

```bash
kubectl get resourcequota,limitrange -n NAMESPACE
kubectl describe resourcequota -n NAMESPACE
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Separate failure layers so you don't "fix" nodes by removing `ResourceQuota`, or edit quotas when GPUs are genuinely missing.

## 7. Pod Affinity and Anti-Affinity: Dependencies on Other Pods

Unlike node affinity (which reads **node labels**), Pod affinity/anti-affinity inspects **other Pods** within a topology domain (node, zone, region by label).

### 7.1. Required Pod Affinity Can Create Hard-to-Satisfy Dependencies

Suppose a worker must run on the **same node** as an `app=cache` Pod:

```yaml
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: cache
          topologyKey: kubernetes.io/hostname
```

If no matching cache Pod exists on candidate nodes, placement is blocked. Using `namespaceSelector` or `namespaces` changes search scope; when omitted, understand the default same-namespace scoping.

**Do not confuse with Services:** having a Service named `cache` does not mean a Pod carrying `app=cache` exists or matches Pod affinity.

### 7.2. Required Pod Anti-Affinity and Node Counts

Suppose no two `app=api` Pods may share a node:

```yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: api
          topologyKey: kubernetes.io/hostname
```

If only **two eligible nodes** exist while the Deployment asks for **three replicas**, the third replica stays `Pending`. The bottleneck isn't necessarily CPU/memory.

If the goal is **preferring spread** while allowing co-location under capacity shortages, consider `preferredDuringSchedulingIgnoredDuringExecution` after assessing availability risks. If strict multi-domain HA is mandatory, do not weaken hard rules just to make `READY` turn green.

### 7.3. Self-Affinity and Special Rules

Cases where "the first Pod in a group requires running near Pods of its own group" receive special handling from the scheduler to prevent chicken-and-egg deadlocks. **Never treat that exception as an excuse to skip checking Pod labels, namespaces, and `topologyKey`.**

When debugging complex affinity, verify concretely **which reference Pods exist**, in which namespaces, on which nodes, and with which labels at scheduling time.

## 8. Topology Spread: Even Distribution Can Also Stall Pods

`topologySpreadConstraints` distributes Pods across failure domains like **zones** or **nodes**. Example:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: sample-api
```

With `whenUnsatisfiable: DoNotSchedule`, nodes whose selection would push skew past the threshold are **excluded**. If only one zone is eligible or another zone lacks capacity/labels, subsequent Pods may fail to schedule as expected.

### 8.1. `ScheduleAnyway` vs. `DoNotSchedule`

| Value | Meaning | When to Consider |
| --- | --- | --- |
| `DoNotSchedule` | **Mandatory** constraint across skew and eligible domains | HA strictly demands bounded imbalance |
| `ScheduleAnyway` | Scheduler **prefers** skew-reducing nodes while still scheduling | Keep availability when topology/capacity is uneven |

`minDomains`, `nodeAffinityPolicy`, `nodeTaintsPolicy`, and real topology labels affect domain/skew calculations depending on API and version. Never adjust `maxSkew` blindly without knowing which domains are counted.

### 8.2. Topology Labels Must Exist and Be Accurately Managed

If you specify `topologyKey: topology.kubernetes.io/zone` while target nodes **lack accurate zone labels**, the scheduler cannot balance as intended. Verify:

```bash
kubectl get nodes \
  -L topology.kubernetes.io/zone,kubernetes.io/hostname
```

Never attach fake zone labels onto production nodes: inaccurate topology makes workloads appear spread while actually sharing a failure domain.

## 9. PVCs, PVs, and Storage Topology Are Scheduling Constraints

A Pod mounting a volume must land on a node capable of using that volume.

### 9.1. Unbound PVCs Do Not Always Mean Broken Scheduling

With a `Immediate` StorageClass, PVCs provision/bind before the scheduler picks a node. With `WaitForFirstConsumer`, binding/provisioning **waits until the scheduler knows where the Pod needs to run** to select compatible topology.

Related Events:

```text
pod has unbound immediate PersistentVolumeClaims
node(s) had volume node affinity conflict
```

Exact wording varies by version, plugin, and volume state. Do not mistake a `Pending` PVC under `WaitForFirstConsumer` for immediate storage failure; read StorageClass/PVC Events and Pod scheduling together.

### 9.2. PV Node Affinity Conflicts

Suppose a PV holds data pinned to zone A, while the Pod specifies `nodeSelector` for zone B. The scheduler cannot find any node both in zone B and able to attach a zone-A volume.

```mermaid
flowchart TD
    P["Pod requires zone-b node"]
    V["PV usable only in zone-a"]
    N["Any node satisfies both?"]
    P --> N
    V --> N
    N --> E["No: volume node affinity conflict\nor Pending per storage constraints"]
```

**Never delete PVCs/PVs for a quick fix:** they may hold real data. Proper remediation aligns placement with the PV, or follows a runbook to migrate/snapshot/restore data or redesign storage.

### 9.3. Other Storage Factors

- CSI driver/StorageClass does not support the desired zone or node.
- Incompatible PVC access mode or attach/detach rules.
- Volume cannot be shared concurrently the way the app assumes.
- Local PVs impose very tight node affinity.
- Missing storage credentials or provisioner failures; those may surface post-scheduling rather than pure `FailedScheduling`.

Inspect read-only:

```bash
kubectl get pvc -n NAMESPACE
kubectl describe pvc PVC_NAME -n NAMESPACE
kubectl get pv
kubectl get storageclass
kubectl describe pod POD_NAME -n NAMESPACE
```

## 10. Other Easily Overlooked Constraints

### 10.1. `hostPort` and Occupied Ports

When a Pod declares `hostPort`, the scheduler avoids port conflicts on the same node under host-port rules. Two Pods requesting `hostPort: 8080` with the same protocol cannot co-locate on one node.

```yaml
ports:
  - containerPort: 8080
    hostPort: 8080
    protocol: TCP
```

**`containerPort` does not create the same scheduling conflict as `hostPort`.** Most apps communicating via Services or Pod IPs do not need `hostPort`. When `hostPort` is truly required, plan node distribution and replica counts accordingly.

### 10.2. Maximum Pods per Node

A node with spare CPU/RAM that has hit its configured Pod limit (`allocatable.pods`) cannot accept more Pods. Some clusters cap density due to CNI IP limits, Pod density policy, or kubelet config.

```bash
kubectl get node NODE_NAME \
  -o jsonpath='{.status.allocatable.pods}{"\n"}'
kubectl describe node NODE_NAME
```

Never bump `maxPods` in production unless CNI/IPAM and node capacity support it.

### 10.3. `schedulerName` and Scheduling Gates

A Pod may set:

```yaml
spec:
  schedulerName: custom-scheduler
```

If that scheduler does not exist or ignores the Pod, the Pod stays unbound **without necessarily producing `FailedScheduling` from `default-scheduler`**. Likewise, `schedulingGates` hold the Pod out of scheduling until cleared.

Check:

```bash
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.spec.schedulerName}{"\n"}'
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.spec.schedulingGates}{"\n"}'
```

### 10.4. Node Readiness, Network, and Disk Pressure

A node can be `NotReady`, carry `MemoryPressure`/`DiskPressure` taints, or be under maintenance. Never stop at checking GPU/zone labels: inspect `kubectl describe node`, Node conditions, taints, and cordon state.

A bound Pod whose CNI fails to create the Pod sandbox needs different debugging than `FailedScheduling` on a tainted node; identify the stage before making changes.

## 11. Preemption: Why Is It "Not Helpful"?

When a high-priority Pod needs to fit onto nodes packed with lower-priority Pods, the scheduler evaluates **preemption** to free resources, subject to policy, config, and cluster state.

Preemption can **help** when:

- Nodes satisfy the new Pod's node/zone/volume/taint constraints.
- The remaining blocker is resource capacity recoverable by evicting lower-priority Pods.
- Eligible victims exist and the scheduler finds a viable plan.

Preemption usually **does not help** when:

- No node matches `nodeSelector` or required node affinity.
- Required nodes carry untolerated taints.
- No node meets volume/topology requirements.
- Nodes lack essential GPUs even if every other Pod stops.
- Removing existing Pods still leaves remaining hard constraints unsatisfied.

```text
preemption: 0/3 nodes are available:
3 Preemption is not helpful for scheduling.
```

This does **not** mean the scheduler is broken. It states that evicting other Pods off those nodes still would not yield a feasible candidate. Exact messages and victim selection depend on live state.

### 11.1. Priority and PDBs Are Not a License for Unlimited Disruption

Preemption disrupts other workloads. The scheduler considers `PodDisruptionBudget` on a best-effort basis when picking victims, yet PDBs **are not an absolute barrier** against preemption in all scenarios.

**Never alter `PriorityClass`/`preemptionPolicy` or force-delete other Pods** just to unblock a lab Deployment with broken affinity. First verify whether any node can logically satisfy constraints at all.

### 11.2. Autoscalers Also Cannot Resolve Every Conflict

Cluster autoscalers help when capacity is short **and** a node pool exists capable of launching matching nodes. They cannot:

- Create a single node carrying both `kubernetes.io/os=linux` **and** `kubernetes.io/os=windows`.
- Supply GPU models exceeding cloud quotas or regional availability.
- Automatically move a local PV from node A to zone B.
- Resolve contradictory taints/`nodeSelector` inside a Pod spec.

Thus "turn on autoscaling and wait" is not a fix for every `FailedScheduling`.

## 12. Ordered Diagnostic Workflow: From Signal to Root Cause

### Step 1 — Confirm Whether the Pod Exists or Failed Creation

```bash
kubectl get deployment,replicaset,pods -n NAMESPACE -o wide
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

If no Pod exists, inspect controller `FailedCreate`, admission, `ResourceQuota`, and `LimitRange`. If the Pod exists, proceed.

### Step 2 — Read Scheduler Conditions and Events

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.status.conditions}{"\n"}'
```

Note the latest Event timestamp, evaluated node count, and every elimination reason. If `nodeName` is already populated, pivot to kubelet/runtime/CSI/CNI instead of tweaking node affinity.

### Step 3 — Audit All Hard Constraints on the Pod

```bash
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

Identify:

- `nodeSelector`, required node affinity, and preferred node affinity.
- Pod affinity/anti-affinity, `labelSelector`, namespace scope, and `topologyKey`.
- `topologySpreadConstraints`, `maxSkew`, and `whenUnsatisfiable`.
- Tolerations vs. node taints.
- `resources.requests` across **all containers**, init/native sidecars, and device resources.
- Volumes, PVC/PV topology, `hostPort`, `schedulerName`, and `schedulingGates`.

For controller-managed Pods (Deployment/StatefulSet/Job), inspect the **controller Pod template** to locate the source of constraints. Editing individual Pods hits immutability limits or gets overwritten by controllers.

### Step 4 — Evaluate Each Candidate Node

```bash
kubectl get nodes --show-labels
kubectl get nodes \
  -L kubernetes.io/os,topology.kubernetes.io/zone
kubectl describe node NODE_NAME
```

Tabulate constraints:

| Node | OS/`nodeSelector` | Required Affinity | Taints Tolerated | Sufficient CPU/Memory Requests | Volume/Topology | Outcome |
| --- | --- | --- | --- | --- | --- | --- |
| `worker-a` | Pass | Fail | Pass | Pass | Pass | Eliminated |
| `worker-b` | Pass | Pass | **Fail** | Pass | Pass | Eliminated |
| `worker-c` | Pass | Pass | Pass | **Fail** | Pass | Eliminated |

This is a **reasoning table**, not output generated automatically by the scheduler. When every row says "Eliminated," you have concrete proof the feasible node set is empty.

### Step 5 — Fix at the **Root Cause**

- **Logical constraint conflict:** fix selector/affinity in the source manifest after confirming target placement.
- **Resource shortage:** rightsize requests from measurements, add capacity, plan replica reductions, or use suitable autoscaling.
- **Pool-protecting taint:** add the toleration only if the workload is genuinely authorized for that pool.
- **Storage topology:** align placement with the PV or execute volume migration/restore; never delete claims carelessly.
- **Anti-affinity/topology spread:** align HA targets with actual domain/node counts; never drop constraints just to clear Pending if availability demands them.
- **GPU:** check plugins, resource names, node pools, quotas, and provisioning delays.

### Step 6 — Verify With New Pods/Events, Not Just "Patch Succeeded"

After updating the controller's **Pod template**, watch the replacement Pods:

```bash
kubectl get pods -n NAMESPACE -o wide
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
kubectl rollout status deployment/DEPLOYMENT_NAME \
  -n NAMESPACE --timeout=180s
```

API acceptance of `patch`/`kubectl apply` **does not mean** Pods scheduled, containers are Ready, or the application passes smoke tests.

## 13. Lab: Creating Two Conflicting Constraints and Fixing Safely

This lab deploys a non-privileged BusyBox Deployment. Two conditions both inspect **key `kubernetes.io/os`** while demanding incompatible values: `linux` and `windows`. Because no node can satisfy both, the Pod stays unschedulable **due to a logical conflict**, without exhausting node capacity.

### 13.1. Prerequisites

- Lab cluster with at least **one Linux node able to schedule Pods** after fixing the conflict, 20m CPU / 32Mi memory headroom, and ability to pull `busybox:1.36`.
- Permission to create/delete namespaces, Deployments, Pods, and inspect Nodes/Events within your scope.
- No GPUs, PVCs, `hostPort`, `privileged`, or node admin rights needed.
- If the cluster has only Windows nodes or all Linux nodes are cordoned/tainted, **fixing the conflict** alone won't make the Deployment Ready; diagnose further using earlier steps.

Verify context and nodes:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes \
  -l kubernetes.io/os=linux -o wide
kubectl auth can-i create deployments.apps -n default
```

Create the namespace only if permitted and unused by others:

```bash
kubectl create namespace scheduling-lab
```

If `scheduling-lab` already exists on a shared cluster, choose a separate dedicated lab namespace and **update all manifests/commands consistently**; never delete another group's namespace.

### 13.2. Conflicting Manifest

Create `scheduling-conflict.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: scheduling-demo
  namespace: scheduling-lab
  labels:
    app: scheduling-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: scheduling-demo
  template:
    metadata:
      labels:
        app: scheduling-demo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      nodeSelector:
        kubernetes.io/os: linux
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: kubernetes.io/os
                    operator: In
                    values:
                      - windows
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 3600"]
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

**Why is no node guaranteed to match?**

```text
Condition 1 (nodeSelector):          os == linux
Condition 2 (required nodeAffinity): os in {windows}

Intersection:                        empty
```

This is a **logical contradiction inside the Pod template**, not a "missing CPU" scenario. Regardless of node count or free CPU, one label key `kubernetes.io/os` cannot hold two values at once.

### 13.3. Apply and Confirm `FailedScheduling`

```bash
kubectl apply --dry-run=server -f scheduling-conflict.yaml
kubectl apply -f scheduling-conflict.yaml

kubectl get deployment scheduling-demo -n scheduling-lab
kubectl get pods -n scheduling-lab \
  -l app=scheduling-demo -o wide
```

**Server dry-run can PASS** because YAML schema is valid; the API server does not verify at admission that a node satisfies all scheduling constraints. Once the Pod exists, the scheduler discovers zero eligible nodes.

Get the actual Pod name:

```bash
kubectl get pods -n scheduling-lab -l app=scheduling-demo

# Replace POD_NAME with the name returned above.
kubectl describe pod POD_NAME -n scheduling-lab
kubectl get events -n scheduling-lab \
  --sort-by=.metadata.creationTimestamp
```

You should see `FailedScheduling` citing `node affinity/selector`. Exact wording and additional reasons depend on the cluster (for example, taints or Pod capacity on other nodes). **Do not expect `rollout status` to succeed here**: the Pod is intentionally unschedulable.

Inspect both constraints on the Deployment:

```bash
kubectl get deployment scheduling-demo -n scheduling-lab \
  -o jsonpath='{.spec.template.spec.nodeSelector}{"\n"}'

kubectl get deployment scheduling-demo -n scheduling-lab \
  -o jsonpath='{.spec.template.spec.affinity.nodeAffinity}{"\n"}'
```

The lesson here is not "Kubernetes fixes it automatically," but rather **no node selection algorithm can rescue contradictory hard constraints**.

### 13.4. Fix One Field in the Pod Template

To resolve it, update required affinity from `windows` to `linux` so it aligns with `nodeSelector`. The JSON Patch below modifies only the **lab Deployment**, never any node:

```bash
kubectl patch deployment scheduling-demo -n scheduling-lab \
  --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/affinity/nodeAffinity/requiredDuringSchedulingIgnoredDuringExecution/nodeSelectorTerms/0/matchExpressions/0/values/0","value":"linux"}]'
```

Patching `spec.template` on the Deployment triggers a **new Pod template revision**. The old Pending Pod is replaced by the Deployment controller; you never need to patch scheduling fields directly on an already-created Pod.

Verify:

```bash
kubectl rollout status deployment/scheduling-demo \
  -n scheduling-lab --timeout=180s

kubectl get deployment,replicaset,pods \
  -n scheduling-lab -o wide
kubectl get events -n scheduling-lab \
  --sort-by=.metadata.creationTimestamp
```

If an eligible Linux worker exists, the updated Deployment becomes Ready. If it stays `Pending`, **read the new Events**: now CPU requests, node taints, image pulls, or another factor may be blocking it. Never assume the JSON Patch failed simply because nodes still can't accept the Pod.

### 13.5. Inspect the Scheduled Pod and Running Container

```bash
kubectl get pods -n scheduling-lab \
  -l app=scheduling-demo -o wide
```

Pick the new Pod, note `NODE`, and check:

```bash
kubectl get pod POD_NAME -n scheduling-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl describe pod POD_NAME -n scheduling-lab
kubectl logs POD_NAME -n scheduling-lab -c worker --tail=20
```

Because the container only runs `sleep`, **empty logs are normal** and not an error. The key evidence is a populated `spec.nodeName`, `PodScheduled=True`, Running container, and Ready Deployment.

### 13.6. Source of Truth: Avoid Reintroducing the Error

Your local `scheduling-conflict.yaml` still says `windows`. If you re-run:

```bash
# DO NOT re-run before editing the file: it reapplies the conflicting template.
kubectl apply -f scheduling-conflict.yaml
```

the Deployment rolls right back into a broken state. Update the **source file** to `values: [linux]` afterward—or keep `scheduling-conflict.yaml` strictly marked as an intentional failure example, never part of a live pipeline.

In production with Helm, Kustomize, GitOps, or Operators, a direct `kubectl patch` hotfix will be **overwritten** by reconciliation unless the source of truth is updated too.

### 13.7. Clean Up Resources

```bash
kubectl delete deployment scheduling-demo -n scheduling-lab

# Delete the namespace ONLY if you created it exclusively and no other data exists.
kubectl delete namespace scheduling-lab
```

Never delete shared namespaces. Deleting a namespace deletes every namespaced resource inside it, not just this demo Deployment. Never run `kubectl delete pods --all -A` or delete system Pods to "clean up" a scheduling lab.

## 14. Common Multi-Constraint Scenarios Outside the Lab

### 14.1. Node Has Free RAM, Yet Pod Blocked by Taint

**Context:** Pod requests 256Mi, node has plenty of RAM, yet Events report `untolerated taint`.

**Explanation:** Resource Fit is just **one** Filter check. Dedicated pools still exclude Pods missing tolerations.

**Action:** Check why the taint exists. If authorized for that pool, add a toleration with the **exact key/value/effect** plus any required node selector. If unauthorized, add capacity in an allowed pool instead of stripping the node taint.

### 14.2. Three Nodes Exist, Yet Required Pod Anti-Affinity Allows Only Two Replicas

**Context:** Deployment wants 3 replicas; only 2 nodes have both resources and matching topology labels; required anti-affinity forbids two replicas on one node.

**Explanation:** Nodes with headroom provide too few **failure domains** to satisfy the constraint.

**Action:** Add eligible nodes/domains, revise HA expectations, or switch to preferred anti-affinity **only if** the business accepts reduced separation.

### 14.3. PVC Exists Only in Zone A While Pod Targets Zone B

**Context:** Pod uses a PVC bound to a PV with node affinity for zone A; `nodeSelector` mandates zone B.

**Explanation:** The scheduler cannot satisfy two mutually exclusive location rules.

**Action:** Allow zone A if the application permits, or follow a safe storage migration/backup/restore plan. Never delete a data-bearing PVC expecting it to "re-provision elsewhere" without a recovery plan.

### 14.4. GPU Request and Node Affinity Target Different GPU Models

**Context:** Pod requests 1 `nvidia.com/gpu` and uses required node affinity for GPU model X. Cluster has spare allocatable GPUs, yet only on model Y nodes.

**Explanation:** The scheduler must satisfy **both resource availability and node labels simultaneously**. Free GPUs on the wrong hardware model don't count.

**Action:** Confirm which model is genuinely needed, driver/SDK compatibility, GPU pool quotas, and capacity to provision matching nodes. Never delete model affinity if the app is incompatible.

### 14.5. Tiny Live CPU Usage Alongside `Insufficient cpu`

**Context:** Metrics show idle CPU, while accounted requests on nodes nearly equal Allocatable.

**Explanation:** The scheduler counts **requests**, never "borrowing" headroom from low instantaneous usage.

**Action:** Rightsize requests using long-term metrics and peak headroom, check `LimitRange` defaults, scale node pools, or rebalance workloads. Never set all requests to `1m` just to fool the scheduler.

### 14.6. Taint and Topology Spread Combine to Block Placement

**Context:** One zone hosts many Pods while the other zone carries tainted nodes. `DoNotSchedule` demands balance, yet new Pods cannot enter the tainted zone.

**Explanation:** Hard topology spread, taint eligibility, and resource fit intersect to form an **empty set**. Adding CPU to the already-crowded zone will not help.

**Action:** Recalculate eligible domains, `maxSkew`, taints, node labels, and per-zone capacity. Make a valid trade-off aligned with SLOs and isolation.

### 14.7. New Node Joins Yet Pending Persists

**Context:** Autoscaler spins up a node; Event shifts from `Insufficient cpu` to `didn't match node selector`.

**Explanation:** The new node solved capacity yet **failed placement labels**.

**Action:** Inspect labels, zones, taints, and the autoscaler pool template. Never let scale-out spin up unusable nodes indefinitely when pool templates fail hard constraints.

## 15. "Quick Fixes" to Avoid

| Hasty Fix | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Delete all `nodeSelector`/required affinity | Pod can land on wrong OS, hardware, or security zone | Resolve the specific conflict per placement goal |
| Add broad `Exists` toleration | Grants access to infra or sensitive pools | Tolerate only explicitly approved taints |
| `kubectl uncordon` maintenance node | Disrupts maintenance and invites more failures | Coordinate with node owner, use another pool, or wait |
| Delete live PVC/PV | Risk of permanent data loss | Verify topology and run safe migration/backup |
| Hardcode `spec.nodeName` | Bypasses scheduler; ignores runtime/capacity checks | Fix Pod template constraints so scheduler places validly |
| Slash CPU/memory requests near zero | Scheduler overpacks nodes, raising OOM/throttling/evictions | Rightsize from real workload telemetry |
| Raise priority to preempt others | Disrupts peer services without fixing affinity | Fix hard constraints or matching capacity |
| Force-delete system Pods/DaemonSets | Breaks CNI, CSI, or logging on the node | Inspect Events and follow runbooks |
| Check only `kubectl top` | Usage differs from accounted requests/Allocatable | Read Pod requests and Node `Allocated resources` |
| Close incident once Pod shows Running | Scheduling is only step one; app may still fail readiness | Verify readiness, logs, endpoints, and SLOs |
| Hotfix cluster directly, forget Git | GitOps/Helm overwrites manual edits with broken template | Update source of truth, review, and watch rollout |

## 16. Production `FailedScheduling` Troubleshooting Checklist

- [ ] Verified active kubeconfig context, namespace, owning controller, and incident start time.
- [ ] Distinguished **no Pod created**, **Pod unbound**, and **Pod bound yet container not running**.
- [ ] Recorded `PodScheduled`, `Unschedulable`, `FailedScheduling`, and recent Events—not just the first line.
- [ ] Checked both `schedulerName` and `schedulingGates` if no Events come from `default-scheduler`.
- [ ] Audited `nodeSelector` and required node affinity using exact **AND/OR logic**.
- [ ] Separated preferred affinity from hard constraints without blindly weakening HA/security rules.
- [ ] Verified Pod affinity/anti-affinity, selectors/namespaces, and live topology domains.
- [ ] Checked taints/tolerations, `NoSchedule`, `NoExecute`, cordon state, and Node conditions.
- [ ] Compared total effective CPU/memory/extended resource requests against Node Allocatable—not merely live usage.
- [ ] Checked `LimitRange`, `ResourceQuota`, and admission defaults; avoided confusing `FailedCreate` with `FailedScheduling`.
- [ ] Checked PVC/PV/StorageClass, volume node affinity, and volume binding mode.
- [ ] Checked `hostPort`, Pod density caps, OS/arch, GPU resource names, and pool topology.
- [ ] Assessed whether preemption or autoscaling can actually yield a **matching node**, or whether constraint logic remains impossible.
- [ ] Applied one small, justified, reversible change rather than flipping multiple constraints blindly.
- [ ] Applied fixes in the **controller Pod template and source of truth**, not on ephemeral controller-owned Pods.
- [ ] Monitored **new** Pods/Events, rollout status, readiness, and app health/SLOs post-change.
- [ ] Documented the decision, root cause, blast radius, and prevention steps for future deployments.

## 17. Self-Check Questions

1. Why do `Pending` and `ContainerCreating` Pods not necessarily share the same root cause?
2. Does `FailedScheduling` saying `0/5 nodes are available` prove all five nodes are broken?
3. Does the scheduler evaluate live CPU usage or CPU requests when checking resource capacity?
4. Do `nodeSelector` and required node affinity combine using AND or OR?
5. How do multiple `nodeSelectorTerms` inside required node affinity relate to each other?
6. If `nodeSelector` demands `kubernetes.io/os=linux` and required affinity demands `kubernetes.io/os=windows`, does adding a GPU node help?
7. Can `preferredDuringSchedulingIgnoredDuringExecution` alone eliminate every node?
8. Does tolerating `dedicated=infra:NoSchedule` force the scheduler to choose infra nodes?
9. How do `NoSchedule`, `PreferNoSchedule`, and `NoExecute` differ?
10. Why can required Pod anti-affinity leave a third replica Pending on a two-node cluster?
11. How does `topologySpreadConstraints` with `DoNotSchedule` differ from `ScheduleAnyway` in Filtering?
12. Should a PV node affinity conflict be fixed by immediately deleting the PVC?
13. Why can `Insufficient nvidia.com/gpu` occur even when GPU utilization looks low?
14. What does `preemption: Preemption is not helpful` suggest, and why shouldn't you blindly raise priority?
15. If no Pods are created at all due to quota, which layer rejected the request before the scheduler?
16. Why is updating a Deployment's `spec.template` better than trying to patch a Pending Pod directly?
17. After `kubectl patch` succeeds and a Pod gets scheduled, what else must you verify?
18. Why can a manual hotfix on a Deployment "disappear" once GitOps/Helm reconciles?

**Suggested Answers:** (1) Unbound Pending points to scheduling; `ContainerCreating` usually means node bound and waiting on kubelet. (2) No, Pod constraints may fail. (3) Requests vs. Allocatable. (4) AND. (5) OR across terms, AND within one term. (6) No, contradictory values on the same key. (7) No. (8) No, it only removes the block from that taint. (9) Block new Pods, prefer avoiding, or also evict running Pods. (10) Required anti-affinity forbids co-location. (11) Hard filter vs. soft scoring preference. (12) No, follow a safe storage plan. (13) GPUs are reserved by requests or wrong hardware model. (14) Preemption finds no viable victim plan, usually because hard constraints conflict. (15) Admission/`ResourceQuota`. (16) Controllers spawn Pods from templates and many Pod fields are immutable. (17) Container readiness, traffic, health, SLOs. (18) Source of truth still holds the old state.

## Summary

**`FailedScheduling` indicates the scheduler found zero nodes satisfying all mandatory conditions at evaluation time.** Reading `PodScheduled=False`, `spec.nodeName`, and Events accurately tells you whether to inspect the scheduler, admission, or kubelet/runtime instead of guessing at resource requests.

Constraints such as `nodeSelector`, required affinity, taints/tolerations, `DoNotSchedule` topology spread, allocatable capacity, and volume topology are evaluated **simultaneously**. A node with free CPU can still fail a taint; a GPU node may have the wrong model; a zone-A PVC cannot attach to a Pod forced into zone B. **An empty intersection of hard constraints** cannot be cured by preemption or provisioning the wrong node type.

Follow a safe workflow: **read Events → inspect Pod spec → tabulate nodes vs. constraints → fix the root cause in the Pod template → watch replacement Pods → verify readiness and app health → sync the source of truth**. Doing so resolves Pending Pods while preserving intentional security, HA, data, and topology boundaries.
