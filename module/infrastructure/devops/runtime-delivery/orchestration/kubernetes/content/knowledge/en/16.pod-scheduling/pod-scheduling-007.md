# PriorityClass, Preemption, and Guarantee Limits for Priority Workloads in Kubernetes

## Learning Objectives

When a Kubernetes cluster lacks eligible nodes or CPU/memory reserved via `requests`, multiple Pods may wait to be scheduled at the same time. Certain workloads such as critical APIs, event coordinators, or cluster operations components need to be **considered earlier** than deferrable batch jobs. Kubernetes provides **Pod priority** via `PriorityClass` and **preemption**: the scheduler can evict lower-priority Pods to make room for a higher-priority Pod.

However, **high priority does not mean guaranteed immediate execution, zero disruption, or unlimited resources**. Priority does not replace capacity planning, CPU/memory requests, storage, PodDisruptionBudgets, autoscaling, or application safety mechanisms.

This lesson belongs to the **Pod Scheduling** chapter of the Kubernetes orchestration track, linking Pods, Deployments, Services, scheduling, RBAC, monitoring, and autoscaling with workload operations under **desired state** and **safe troubleshooting** principles.

After this lesson, you will be able to:

1. Understand what `PriorityClass` is, its cluster-wide scope, `value`, `globalDefault`, and `preemptionPolicy`.
2. Distinguish **queue/scheduling ordering priority** from **preemption** of running Pods.
3. Explain when the scheduler considers preemption, how *victims* are chosen, and why preemption may still fail to resolve `Pending`.
4. Understand `preemptionPolicy: Never`, the role of PodDisruptionBudgets, and the limits of guarantees for priority workloads.
5. Distinguish priority from QoS, `resources.requests`, node-pressure eviction, ResourceQuota, and autoscaling mechanisms.
6. Read `Pod.spec.priority`, `priorityClassName`, `preemptionPolicy`, `status.nominatedNodeName`, scheduler Events, and node resources for troubleshooting.
7. Practice **without triggering preemption** on a lab cluster and establish safe `PriorityClass` governance policies.

## 1. Overview of the Scheduling Flow and Where Priority Applies

A new Pod without `spec.nodeName` is evaluated by the appropriate scheduler. The scheduler checks nodes against the Pod's resource demands and constraints, then selects a node if an eligible one exists.

~~~mermaid
flowchart TD
    A["New Pod created<br/>priorityClassName"]
    B["Admission resolves<br/>priority and preemptionPolicy"]
    C["Scheduler queues Pod<br/>higher priority considered first"]
    D{"Eligible node available<br/>for requests + constraints?"}
    E["Bind Pod to node<br/>kubelet starts container"]
    F{"Can preempt<br/>lower-priority Pods?"}
    G["Select suitable victims<br/>trigger graceful termination"]
    H["Pod stays Pending<br/>waiting for condition changes"]
    I["Re-evaluate scheduling<br/>when node frees up"]
    A --> B --> C --> D
    D -->|"Yes"| E
    D -->|"No"| F
    F -->|"Yes and policy allows"| G --> I --> D
    F -->|"No"| H
    H --> I
~~~

This is a conceptual diagram for the **default scheduler**. Scheduler profiles, custom schedulers, enabled plugins, and Kubernetes versions can alter exact behavior. Preemption does not happen automatically just because a Pod has high priority: the scheduler must determine that removing lower-priority Pods actually makes a node **feasible** for the waiting Pod.

### What Questions Does Priority Answer?

| Mechanism | Question Solved | What Is Not Guaranteed |
|---|---|---|
| `PriorityClass.value` | Which Pod should be considered first when multiple Pods wait in the queue? | Immediate execution or guaranteed node availability. |
| Preemption | Can **lower-priority** Pods yield space to a Pending higher-priority Pod? | Instant termination of lower-priority Pods, zero app disruption, or always finding victims. |
| CPU/memory `requests` | How much capacity must the scheduler reserve on a node? | Exclusive physical hardware reservation at all runtime moments. |
| QoS `Guaranteed/Burstable/BestEffort` | Which request/limit tier does the Pod declare? | Scheduling queue priority or preemption rights over other Pods. |
| PDB | Bounds certain voluntary disruptions via the Eviction API | Absolute prevention of preemption, node failure, OOM, or all rollouts. |
| Node autoscaling | Can capacity be added if configured appropriately? | Always succeeding, instantaneous scaling, or bypassing quotas/unmet topology. |

**Do not confuse scheduling with runtime:** the scheduler decides which node a Pod gets; kubelet/container runtime runs the containers. High priority does not speed up image pulls, fix failing readiness probes, or make a PVC attach automatically.

## 2. `PriorityClass`: Declaring Priority Policy

`PriorityClass` is a **cluster-scoped** API object:

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: business-critical
value: 10000
globalDefault: false
preemptionPolicy: PreemptLowerPriority
description: "Priority for explicitly approved business-critical workloads"
~~~

Fields:

| Field | Function | Operational Note |
|---|---|---|
| `metadata.name` | PriorityClass name referenced by Pods | **Non-namespaced** object; names must avoid cluster-wide collisions. |
| `value` | Integer priority; **higher means higher priority** | Can be negative; regular user classes cap at 1 billion, while higher values are reserved for system priority. |
| `globalDefault` | Whether this acts as the default for Pods omitting `priorityClassName` | Defaults to `false`; changing default broadly affects subsequently created Pods. |
| `preemptionPolicy` | Whether Pods using this class may preempt other Pods | `PreemptLowerPriority` or `Never`; defaults to `PreemptLowerPriority` when omitted. |
| `description` | Documents intended usage | Should note owner, approval criteria, and usage scope. |

**Do not assign system-critical priority tiers on your own.** Kubernetes includes built-in PriorityClasses such as `system-cluster-critical` and `system-node-critical` with elevated values reserved for system components. Putting business workloads in equivalent tiers can destabilize the entire cluster and must follow governance processes.

### 2.1. `PriorityClass` Has Cluster-Wide Scope

Unlike a ConfigMap or Deployment, `PriorityClass` names resolve cluster-wide. Pods across multiple namespaces can reference the same `PriorityClass` if policy allows.

~~~bash
# Read-only; requires permission to read cluster-scoped resources
kubectl get priorityclasses
kubectl get priorityclass business-critical -o yaml
kubectl auth can-i get priorityclasses.scheduling.k8s.io
~~~

Anyone permitted to **create PriorityClasses** affects the cluster-wide scheduling configuration space. Yet **restricting class creation alone is not enough** to control who uses an existing class: you must also govern Pod/Deployment creation permissions, admission policies, and PriorityClass-scoped quotas where appropriate.

### 2.2. Pods Select a Class via `priorityClassName`

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-important
  namespace: app-lab
spec:
  priorityClassName: business-critical
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "echo 'running'; sleep 600"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "300m"
          memory: "128Mi"
~~~

This YAML is purely a structural example; it requires the namespace and named `PriorityClass` to exist. When the API accepts the Pod, admission resolves the numeric priority into `spec.priority` and sets the corresponding preemption policy.

~~~bash
kubectl -n app-lab get pod api-important \
  -o jsonpath='{.spec.priorityClassName}{" "}{.spec.priority}{" "}{.spec.preemptionPolicy}{"\n"}'
~~~

Never try to edit `spec.priority` directly to "bump the number": use `PriorityClass` and managed manifests. For Pods managed by a Deployment, updating `spec.template.spec.priorityClassName` triggers a new rollout, so evaluate `maxSurge`, `maxUnavailable`, readiness, and impact on other workloads.

### 2.3. `globalDefault` and Pods Without a PriorityClass

When a Pod **does not specify `priorityClassName`**:

- If the cluster has a PriorityClass with `globalDefault: true`, new Pods normally receive that default's priority.
- If no default class exists, Pods normally receive priority `0`.
- If a cluster ends up with multiple default classes, selection follows specific rules and must be cleaned up by admins to avoid ambiguity; never intentionally create multiple defaults.
- Changing the default class **does not change priority on already-existing Pods**; only admission of newly created Pods reflects it.

In labs, always set `globalDefault: false` so you do not affect Pods outside the exercise.

### 2.4. Priority Differs From App-Declared Criticality Labels

Priority is **not** an arbitrary label such as `labels.criticality=high`. Labels can help selectors or monitoring, yet the scheduler will not treat them as priority without a custom plugin or policy.

Conversely, `priorityClassName` works only if the class actually exists and the Pod passes admission. If the referenced class does not exist, Pod creation is rejected before scheduling. Check `kubectl describe` and API error messages rather than investigating kubelet in that case.

## 3. When Does Preemption Happen?

### 3.1. The Scheduler Must Prove Preemption Actually Helps

Suppose a node has 2 allocatable CPUs for scheduling, nearly full by requests. A new Pod requests `600m` CPU and no node currently fits it. If the new Pod has priority 10000, the scheduler evaluates whether removing lower-priority Pods from a node yields enough **request capacity** and satisfies all other constraints for the new Pod.

~~~text
Node A: allocatable 2000m CPU
  Pod low-1: request 700m, priority 100
  Pod low-2: request 800m, priority 100
  Pod existing-high: request 300m, priority 10000
  Accounted requests: 1800m, remaining 200m

New Pod:
  high-api: request 600m, priority 10000
  preemptionPolicy: PreemptLowerPriority

If low-1 (700m) is removed and all other constraints pass:
  requests after removal: 1100m
  remaining 900m -> enough for 600m
  scheduler can select preemption on Node A
~~~

This is a **hypothetical scenario** examining CPU only for illustration. In practice, the scheduler also checks memory, Pod counts, taints/tolerations, `nodeSelector`/affinity, topology spread, PVC/volume constraints, plugins, and cluster state. Never assume with certainty the scheduler will pick `low-1` solely from CPU arithmetic.

### 3.2. Victims Must Have Strictly Lower Priority

Scheduler preemption targets **Pods with lower priority than the waiting Pod**. It does not normally evict Pods of equal or higher priority simply because the new Pod is urgent.

If a node hosts only Pods with priority equal to or higher than `high-api`, preempting them is not a normal scheduler option for `high-api`. If no node has a valid victim set—or removing victims still fails constraints—the new Pod stays Pending.

### 3.3. Conceptual Steps When Preemption Is Chosen

1. The scheduler sees the Pod has no feasible node in the normal scheduling pass.
2. If policy allows, the scheduler simulates removing lower-priority Pods on candidate nodes.
3. The scheduler tries to pick an eligible victim set, respecting constraints and **PodDisruptionBudgets on a best-effort basis**.
4. The system issues deletions for the victim Pods using graceful termination per configuration.
5. The high-priority Pod may record a nominated node via `status.nominatedNodeName`, though it may not run immediately.
6. Once resources and constraints become satisfiable, the scheduler can bind the Pod; the chosen node can still change before binding completes.

~~~mermaid
sequenceDiagram
    participant H as High-priority Pod
    participant S as Scheduler
    participant N as Node / kubelet
    participant L as Low-priority Pod
    H->>S: Waiting to schedule
    S->>S: No currently feasible node
    S->>S: Simulate removing low-priority Pods
    alt Viable preemption plan found
        S->>L: Request victim deletion
        L-->>N: Graceful termination
        Note over S,H: nominatedNodeName may be set; not bound yet
        N-->>S: Resources free up after victim stops
        S->>N: Bind high-priority Pod once node feasible
    else No viable plan
        S-->>H: Stay Pending, record FailedScheduling / reason
    end
~~~

**Victim termination can take time** due to `terminationGracePeriodSeconds`, finalizers, storage detach, and other factors. Preemption is not an "instant eject" button; never use `--force --grace-period=0` arbitrarily to speed it up.

### 3.4. `nominatedNodeName` Is a Hint, Not a Binding Guarantee

Inspection command:

~~~bash
kubectl -n app-lab get pod POD_NAME \
  -o jsonpath='{.status.nominatedNodeName}{"\n"}'
~~~

This field may be empty or hold a nominated node name after preemption begins. It **does not mean** `spec.nodeName` is assigned, the Pod is Running, or the node is permanently reserved exclusively for this Pod. The scheduler can update or abandon the nomination depending on subsequent events.

When diagnosing, check `spec.nodeName`, Pod conditions, Events, and the state of Pods on that node.

## 4. `preemptionPolicy`: Queue Priority Without Preempting Others

Kubernetes supports two primary values:

| `preemptionPolicy` | When This Pod Is Pending | When a Higher-Priority Pod Wants to Preempt It |
|---|---|---|
| `PreemptLowerPriority` (default) | Scheduler **can** preempt lower-priority Pods if conditions pass | This Pod **can still become a victim** of an even higher-priority Pod. |
| `Never` | Will not preempt other Pods; still ordered ahead in the scheduling queue | This Pod **can still become a victim** of a higher-priority Pod. |

### 4.1. Non-Preempting PriorityClass Example

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority-nonpreempting
value: 10000
globalDefault: false
preemptionPolicy: Never
description: "High queue priority, but must not preempt other Pods"
~~~

A Pod using this class is evaluated by the scheduler ahead of lower-priority Pods when resources become free, yet if no node is eligible, it **waits** instead of evicting running Pods. This suits workloads that should run promptly when capacity opens without disrupting live serving workloads.

### 4.2. `Never` Does Not Mean "Cannot Be Preempted"

Suppose:

~~~text
Pod A: priority=10000, preemptionPolicy=Never
Pod B: priority=20000, preemptionPolicy=PreemptLowerPriority
~~~

When Pod B needs space and the scheduler finds a valid plan, Pod A **can still be picked as a victim** because priority 10000 is lower than 20000. `preemptionPolicy: Never` only states **Pod A will not preempt others**, not that others cannot preempt Pod A.

This is also distinct from other disruptions like node crashes, OOM kills, liveness restarts, evictions, or admin deletions. No `preemptionPolicy` flag shields a Pod from all of those.

### 4.3. When to Choose Each Policy

| Need | Option to Consider | Trade-Off |
|---|---|---|
| Critical request-serving service that must run when cluster capacity is tight | High priority with preemption, after approval | Can disrupt low-priority Pods; impacted workloads need protection. |
| Important batch job that must never evict live APIs | Moderate-to-high priority with `preemptionPolicy: Never` | May stay Pending longer; requires suitable capacity/queueing/deadlines. |
| Experimental or deferrable work | Low priority, non-preempting or per org policy | Likely to wait or be preempted; must support retries/checkpoints. |
| Stateful database with quorum and sensitive data | Governed priority paired with quorum/PDB/capacity | Preemption ignores leaders/quorum; never treat it as HA. |
| Truly critical cluster control components | System priority per cluster admin runbook | Never assign system classes casually to business apps. |

**High priority does not grant ownership of node resources.** If every team puts its workloads in the highest class, priority differentiation collapses and cascading preemption risk rises.

## 5. Limits of Preemption: When High-Priority Pods Still Stay Pending

Preemption helps only in **certain** resource-shortage cases. Key limitations:

### 5.1. No Node Satisfies Hard Constraints

If a Pod requires:

~~~yaml
spec:
  nodeSelector:
    topology.kubernetes.io/zone: zone-does-not-exist
~~~

no matter how high its priority, preempting other Pods cannot conjure a node in a nonexistent zone. The same holds for required node affinity, untolerated taints, mismatched CPU architecture, or unavailable storage topology.

**Conclusion:** fix invalid constraints, provision matching node pools/zones, or adjust storage placement; do not raise priority as a cure-all.

### 5.2. Insufficient Resources Even After Removing Lower-Priority Pods

Suppose a new Pod requests 16Gi memory while the largest node has only 8Gi `allocatable`. Preempting every single Pod on that node still leaves less than 16Gi. You need larger nodes, revised workload sizing, or new capacity.

The scheduler evaluates CPU/memory **requests** and managed resources, not instantaneous `kubectl top` usage. A node with low live memory utilization can still reject a Pod if total accounted memory requests fill its allocatable budget.

### 5.3. No Suitable Lower-Priority Victim Set Found

Preemption does not evict Pods of **equal or higher** priority under normal scheduler rules. If lower-priority Pods do not free enough resources or removing them still leaves filter constraints unmet, you may see:

~~~text
Warning  FailedScheduling  ...  preemption:
0/3 nodes are available: 3 No preemption victims found for incoming pod
~~~

This is an **illustrative message**; wording varies by scheduler version and cause. "No preemption victims found" does not mean `priorityClassName` was ignored; it means no viable preemption plan existed at that moment.

### 5.4. Inter-Pod and Storage Constraints Can Block Preemption

A Pod with hard Pod affinity to a lower-priority Pod on a candidate node is tricky: removing that lower-priority Pod would **break the incoming Pod's own affinity constraint**. PV node affinity and CSI topology constraints likewise persist even if existing Pods are evicted.

Standard Kubernetes preemption operates **per candidate node**, rather than solving "evict Pods across multiple nodes simultaneously to satisfy a Pod group." Gang scheduling or quorum constraints require specialized solutions when needed.

### 5.5. Preemption Is Not a Capacity Reservation

When the scheduler nominates a node, victims still go through graceful termination. During that window:

- The high-priority Pod is not yet bound.
- An even higher-priority Pod can claim the slot first depending on live events.
- The node can fail or change resource state.
- Volume detach/mount can delay startup on replacement Pods.

Therefore, never treat `nominatedNodeName` as an exclusive lock on the node. Workloads needing guaranteed capacity for SLOs require **node headroom**, accurate requests, autoscalers, and HA design.

### 5.6. Scheduler and Kubelet Do Not Validate Business Functionality

Even when preemption succeeds and binds a Pod, the app can still hit `ImagePullBackOff`, `CrashLoopBackOff`, fail readiness, or fail database connections. Priority does not shorten warm-up time, fix probes, or restore data.

## 6. PodDisruptionBudget: Best-Effort Protection, Not an Absolute Preemption Lock

A PodDisruptionBudget (**PDB**) states how many Pods or availability must remain during **certain voluntary disruptions** through the Eviction API, such as a PDB-respecting `kubectl drain`.

Example:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: app-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout
~~~

For a three-replica app matching that selector, `minAvailable: 2` expresses the goal of keeping at least two Pods healthy per PDB rules during covered actions.

**Key takeaway:** during scheduler preemption, Kubernetes tries to pick a victim set **violating PDBs as little as possible**, yet only on a **best-effort** basis. If no preemption plan satisfies scheduling without breaking a PDB, the scheduler **can still** pick victims that violate the PDB. Therefore:

- PDBs **do not guarantee** blocking all scheduler preemption.
- PDBs do not stop node crashes, `OOMKilled`, hardware failures, or direct Pod deletions bypassing the Eviction API.
- PDBs know nothing about database leaders or quorum; Ready Pod counts do not guarantee consistent data state.
- Overly strict PDBs can stall `drain` and maintenance even without preemption.

### PDBs and StatefulSets / Quorum Applications

A three-member service needing a quorum of two must not assume `minAvailable: 2` makes everything safe. Also check:

1. Which member is leader, replica lag, and replication health.
2. Whether PVCs and topology permit members to change nodes safely.
3. At what point preempting or restarting multiple Pods breaks quorum.
4. Fencing mechanisms when a node loses connectivity, preventing split-brain dual writers.
5. Sequential maintenance/rollout plans and real resource headroom.

**Never use priority + PDBs as a substitute for application-level failover coordination.**

## 7. Priority, QoS, and Node-Pressure Eviction Are Distinct Mechanisms

### 7.1. PriorityClass Does Not Determine QoS

A very high-priority Pod can still be `BestEffort` if it omits CPU/memory requests and limits; a low-priority Pod can be `Guaranteed` if every container sets CPU and memory requests equal to limits.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: high-priority-but-burstable
  namespace: app-lab
spec:
  priorityClassName: business-critical
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "400m"
          memory: "128Mi"
~~~

This Pod has **Burstable** QoS under classic CPU/memory rules, even though `PriorityClass` may carry `value: 10000`. You cannot raise QoS by raising `PriorityClass`; inspect QoS through post-defaulting/post-admission requests and limits.

### 7.2. Scheduler Preemption Differs From Kubelet Eviction

| Event | Primary Component | Why It Happens | Role of Priority |
|---|---|---|---|
| **Scheduler preemption** | Scheduler | High-priority Pod Pending with no feasible node; removing lower-priority Pods may create space | Identifies incoming vs. victim Pods. |
| **Node-pressure eviction** | Kubelet on node | Node hits memory, disk, PID, or resource thresholds | Considered alongside requests/usage and eviction policy. |
| **Container OOMKilled** | Kernel/cgroup via runtime | Container/node hits memory limit under specific conditions | Not scheduler preemption; QoS/oom score can influence depending on OOM type. |
| **Drain via Eviction API** | Operator/controller | Planned node maintenance | Eviction API respects PDBs; priority does not dictate the entire drain. |
| **Deployment rollout** | Deployment controller | Pod template changed; old Pods replaced per strategy | New Pod priority can affect scheduling, while rollout obeys controller, readiness, and capacity. |

Node-pressure eviction cannot be reduced to "lowest-priority Pods always get evicted first." Kubelet considers Pods consuming pressure resources beyond requests, priority values, and usage relationships; QoS also plays a role in certain mechanisms. Even a high-priority Pod can hit OOM or be evicted under severe node pressure.

### 7.3. Requests Drive Capacity Accounting, Not SLAs

The scheduler relies on resource requests to evaluate placement. If a high-priority Pod requests `500m CPU` and `1Gi memory` while a node has only `100m CPU` request-capacity left, the Pod does not bind merely because of high priority. Preemption can help if lower-priority victims exist, yet it cannot create physical CPU or RAM.

A high-priority Pod with requests set below real consumption can schedule and then suffer CPU contention; one with undersized memory requests/limits can still OOM. Size resources from metrics rather than replacing requests with "criticality."

### 7.4. High Priority Does Not Replace Replica Counts and Multi-Zone Redundancy

When a node dies, Pods on it stop serving regardless of priority. Critical workloads still require:

- Multiple replicas with Services routing to **Ready Pods**.
- Anti-affinity or topology spread reducing shared failure domains.
- Proper startup, readiness, and liveness probes.
- PodDisruptionBudgets for covered maintenance activities.
- Spare node capacity and autoscaling where deployed.
- Data replication, quorum, and backup/restore for stateful workloads.

No single `PriorityClass` configuration replaces those layers of protection.

## 8. PriorityClass Governance: Avoiding "Every Pod Is Critical"

### 8.1. Use Intentional Priority Tiers

An **illustrative** policy for application workloads:

| Tier | Sample `value` | Purpose | Controls |
|---|---:|---|---|
| `batch-low` | 100 | Deferrable, checkpointed batch work | Supports retries and graceful shutdown. |
| `service-standard` | 1000 | Standard APIs | Proper requests, probes, replicas, and steady capacity. |
| `business-high-nonpreempting` | 5000 | Important yet must not evict live workloads | `preemptionPolicy: Never`. |
| `business-critical` | 10000 | Mission-critical, approved to preempt | `PreemptLowerPriority`, quota-capped and reviewed. |

**Values are illustrative only, not mandatory Kubernetes defaults.** Actual ordering must reflect SLOs, disruption risk, and cluster-wide policy; never assign billion-range system values to business apps.

### 8.2. Restrict Who Can Create and Use High Priority

Because `PriorityClass` is cluster-scoped:

- Allow only platform/cluster admins to create, edit, or delete `PriorityClass` objects.
- Use admission policies to restrict which namespaces or ServiceAccounts may reference high-priority classes.
- Restrict create/update permissions on Pods, Deployments, StatefulSets, Jobs, and other controllers capable of setting high priority.
- Audit changes to `priorityClassName` in Pod templates.
- Pair with PriorityClass-scoped `ResourceQuota` when capping Pods/requests in critical tiers.

**Restricting who can create PriorityClasses does not restrict who can use existing ones.** You must govern Pod creation paths and admission policies too.

### 8.3. Quota Scoped to a PriorityClass

Kubernetes supports quotas scoped to `PriorityClass` in applicable configurations. The following example is purely structural—**do not apply directly to production namespaces**:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: high-priority-quota
  namespace: app-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "2"
    requests.memory: "4Gi"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values:
          - business-critical
~~~

This caps total Pods and requests belonging to the named class within the namespace per `ResourceQuota` semantics; verify cluster version, admission, quota interactions, and org procedures. **Quotas also do not reserve node capacity**; they only cap what a namespace may request.

### 8.4. Never Casually Raise `globalDefault`

Setting `globalDefault: true` on a PriorityClass—or raising the default's value—affects **every new Pod across the cluster that omits `priorityClassName`**. That makes it hard to separate critical workloads from routine ones, especially when teams omit explicit classes.

Keep defaults stable and conservatively low, requiring explicit review and opt-in for high-priority classes. Never change `globalDefault` just to fix one Pending Pod.

## 9. Runbook When a High-Priority Pod Still Fails to Run

### 9.1. Start With Verified Context, Namespace, and Live Object

~~~bash
kubectl config current-context
kubectl -n app-lab get pods -o wide
kubectl -n app-lab describe pod POD_NAME
kubectl -n app-lab get pod POD_NAME -o yaml
kubectl -n app-lab get events --sort-by=.lastTimestamp
~~~

Replace `app-lab` and `POD_NAME` with real namespace/Pod names; these commands are illustrative and do **not** require creating an `app-lab` namespace. For controller-managed Pods, inspect the controller and rollout too so you don't patch an individual Pod that will be replaced.

Inspect fields:

~~~yaml
spec:
  priorityClassName: business-critical
  priority: 10000
  preemptionPolicy: PreemptLowerPriority
status:
  conditions:
    - type: PodScheduled
      status: "False"
      reason: Unschedulable
~~~

This is a **hypothetical status snippet** for identification, not a complete Pod manifest. Real reasons and messages must come from live API/Events. `PodScheduled=False` differs from a Pod already bound to a node yet stuck on image pull, volume mount, or probes.

### 9.2. Verify PriorityClass and Resolved Admission Values

~~~bash
kubectl get priorityclasses
kubectl -n app-lab get pod POD_NAME \
  -o jsonpath='{.spec.priorityClassName}{" "}{.spec.priority}{" "}{.spec.preemptionPolicy}{"\n"}'
~~~

Verify:

1. The class name exists on this cluster and is referenced properly by the Pod.
2. `value` and `preemptionPolicy` match intent.
3. The Pod passed admission and wasn't rejected by policy or `ResourceQuota`.
4. Which values the live Pod actually carries; do not guess from local YAML if GitOps or admission may mutate it.

If reading `PriorityClass` returns `Forbidden`, ask administrators which classes are permitted. Never request `cluster-admin` purely to debug a Pending Pod.

### 9.3. Check `FailedScheduling` Reasons Before Blaming "Broken Preemption"

~~~bash
kubectl -n app-lab describe pod POD_NAME
kubectl get nodes -o wide
kubectl describe node NODE_NAME
~~~

In Events, distinguish these message categories:

| Symptom | Diagnostic Question | Right Direction |
|---|---|---|
| `Insufficient cpu` / `Insufficient memory` | Do new requests exceed remaining capacity or every node's allocatable total? | Inspect requests, node pools, quotas, autoscaling; preemption helps only if lower-priority victims exist. |
| `node(s) didn't match node selector/affinity` | Do any nodes carry the required labels/zones? | Fix placement rules or supply matching nodes; raising priority won't help. |
| `untolerated taint` | Does the Pod hold the required toleration and permission for that node? | Review taint, security/isolation, and policy; never strip system taints. |
| `volume node affinity conflict` | Is the PVC/PV restricted to another zone or node? | Inspect PV topology, CSI, and storage policy. |
| `Too many pods` | Has the node hit its max Pod limit? | Check node Pod density limits rather than assuming free CPU means free slots. |
| `No preemption victims found` | Are there lower-priority Pods whose removal solves all constraints? | Compare priorities, requests, policies, existing workloads, and topology. |
| `Preemption is not helpful for scheduling` | Even if lower-priority Pods leave, would any node become feasible? | Focus on `nodeSelector`, affinity, taints, storage, or oversized requests. |
| API rejected due to `ResourceQuota` | Is namespace/class quota exhausted? | Follow quota/capacity runbooks; preemption cannot bypass quotas. |

Messages vary by Kubernetes version and scheduler plugins. Treat this table as **guidance**, then verify against live Events, specs, and metrics.

### 9.4. Check Whether Preemption Is Active or Waiting

~~~bash
kubectl -n app-lab get pod POD_NAME \
  -o custom-columns='NAME:.metadata.name,PRIORITY:.spec.priority,POLICY:.spec.preemptionPolicy,NOMINATED:.status.nominatedNodeName,NODE:.spec.nodeName,PHASE:.status.phase'

kubectl -n app-lab describe pod POD_NAME
~~~

If `nominatedNodeName` is populated, victim termination may be underway; inspect Pod and node Events per your permissions. Never force-delete other Pods to clear a node immediately. If no nomination appears, the Pod may still be waiting for resources or the scheduler has found no viable preemption plan.

### 9.5. If the Pod Is Already Scheduled Yet Not Ready

Once `spec.nodeName` is set, the issue is likely **no longer scheduling**:

~~~bash
kubectl -n app-lab get pod POD_NAME -o wide
kubectl -n app-lab describe pod POD_NAME
kubectl -n app-lab logs POD_NAME -c CONTAINER_NAME --tail=100
kubectl -n app-lab get events --sort-by=.lastTimestamp
~~~

Distinguish:

- `ImagePullBackOff`: registry, image tag/digest, `imagePullSecrets`, or node networking.
- `ContainerCreating` / `FailedMount`: volume/CSI, container runtime, or network sandbox.
- `CrashLoopBackOff`: container exiting/restarting repeatedly; check logs and `lastState`.
- `Running` yet `Ready=False`: readiness/startup probe, application dependency, or readiness gates.
- `OOMKilled`: memory limit/usage; **not** fixed by raising Pod priority.

**Priority affects only a specific slice of Pod orchestration.** Never use preemption to work around application bugs.

## 10. Non-Disruptive Practice on a Lab Cluster

### Objective and Two Paths

The goal is **observing** `PriorityClass`, resolved Pod priority, and `preemptionPolicy: Never`. This lab **does not intentionally exhaust resources or evict other Pods**, making it safer for managed environments.

Two paths:

- **Path A (read-only):** if you lack permission to create cluster-scoped `PriorityClass` objects, use read-only inspection commands inside an authorized namespace. Do not create Pods or change cluster policies.
- **Path B (controlled write):** only on an **isolated test cluster or an environment explicitly approved by admins**, create two PriorityClasses with `globalDefault: false` and `preemptionPolicy: Never`, then run two small Pods in a lab namespace.

**`cluster-admin` is not required.** If your org prohibits creating PriorityClasses, complete Path A or ask admins to pre-create classes in the lab cluster.

### Step 1 — Verify Context and Permissions

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i get priorityclasses.scheduling.k8s.io
kubectl auth can-i create priorityclasses.scheduling.k8s.io
kubectl auth can-i create namespaces
~~~

If the active cluster is not your intended test cluster, **stop before any write command**. Creating PriorityClasses is a cluster-scoped privilege; use it only with explicit approval.

### Step 2A — Read-Only Inspection of Existing Classes and Pods

~~~bash
# Requires read access to PriorityClass
kubectl get priorityclasses

# Inside a namespace you are permitted to read:
kubectl -n TARGET_NAMESPACE get pods \
  -o custom-columns='NAME:.metadata.name,CLASS:.spec.priorityClassName,VALUE:.spec.priority,POLICY:.spec.preemptionPolicy,PHASE:.status.phase'

# Inspect Events and conditions on an observable Pod
kubectl -n TARGET_NAMESPACE describe pod POD_NAME
~~~

Substitute `TARGET_NAMESPACE` and `POD_NAME` per your access. Even if no Pending Pod exists in your view, you can compare priority fields and class policies; **there is no need to induce an outage** just to watch preemption.

### Step 2B — Create Two Non-Preempting Lab PriorityClasses

Run only on a test cluster with granted permissions. First confirm class names don't overwrite someone else's objects:

~~~bash
kubectl get priorityclass training-007-low
kubectl get priorityclass training-007-high-nonpreempting
~~~

Both commands should return `NotFound` if unused. If either already exists, **do not overwrite**; pick unique names and update all references in the manifests.

Save as `priorityclasses.yaml`:

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: training-007-low
value: 100
globalDefault: false
preemptionPolicy: Never
description: "Disposable training class: low priority, no preemption"
---
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: training-007-high-nonpreempting
value: 10000
globalDefault: false
preemptionPolicy: Never
description: "Disposable training class: higher priority, no preemption"
~~~

Neither class **can initiate preemption**, regardless of whether Pods go Pending. That prevents the hazard of creating a default `PreemptLowerPriority` high-priority class on a shared cluster.

~~~bash
kubectl apply --dry-run=server -f priorityclasses.yaml
kubectl apply -f priorityclasses.yaml
kubectl get priorityclasses
~~~

**Attention:** `PriorityClass` is **cluster-scoped**. Passing `-n` does not isolate PriorityClass creation to a namespace. Even though `globalDefault: false` and `Never` minimize risk, creating classes still requires proper naming and permission governance.

### Step 3B — Create Lab Namespace and Two Small Pods

~~~bash
kubectl create namespace priority-lab-007
kubectl auth can-i create pods -n priority-lab-007
~~~

Save `pods.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: low-demo
  namespace: priority-lab-007
  labels:
    app: priority-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  priorityClassName: training-007-low
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'low started'; sleep 900"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: high-demo
  namespace: priority-lab-007
  labels:
    app: priority-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  priorityClassName: training-007-high-nonpreempting
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'high started'; sleep 900"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

Both Pods share identical CPU/memory requests and limits, giving them the exact same **Burstable** QoS class while differing only in `priorityClassName` and priority value. This illustrates that **priority is not QoS**.

~~~bash
kubectl apply --dry-run=server -f pods.yaml
kubectl apply -f pods.yaml
kubectl -n priority-lab-007 get pods -l app=priority-demo -o wide
kubectl -n priority-lab-007 wait --for=condition=Ready pod \
  -l app=priority-demo --timeout=180s
~~~

Proceed only if node resources suffice and image pulls succeed. When `sleep 900` finishes, Pods with `restartPolicy: Never` transition to `Succeeded`; if you check too late, readiness is no longer the best check.

### Step 4B — Compare Priority, preemptionPolicy, and QoS

~~~bash
kubectl -n priority-lab-007 get pods -l app=priority-demo \
  -o custom-columns='NAME:.metadata.name,CLASS:.spec.priorityClassName,VALUE:.spec.priority,POLICY:.spec.preemptionPolicy,QOS:.status.qosClass,NODE:.spec.nodeName'

kubectl -n priority-lab-007 describe pod low-demo
kubectl -n priority-lab-007 describe pod high-demo
~~~

Expected output (**illustrative only**):

~~~text
NAME       CLASS                            VALUE  POLICY  QOS
low-demo   training-007-low                 100    Never   Burstable
high-demo  training-007-high-nonpreempting  10000  Never   Burstable
~~~

Actual node names, row ordering, and status columns can vary. Since both classes use `Never`, the lab **does not permit either Pod to evict other Pods**. Queue ordering differences may also be unobservable when the cluster has plenty of capacity and both schedule nearly simultaneously; that is normal for the lab.

### Step 5 — Inspect Events If Pods Stay Pending

~~~bash
kubectl -n priority-lab-007 get pods -o wide
kubectl -n priority-lab-007 get events --sort-by=.lastTimestamp
kubectl -n priority-lab-007 describe pod high-demo
~~~

If a high-priority Pod stays Pending, locate the `FailedScheduling` reason and check node resources, taints, and policies. **Do not flip `preemptionPolicy` to `PreemptLowerPriority` just to force an experimental eviction.** The lab aims at safe observation, not proving the scheduler can evict another workload.

### Step 6 — Clean Up Namespace and PriorityClasses Separately

Re-verify context, Pods, and ownership:

~~~bash
kubectl config current-context
kubectl -n priority-lab-007 get pods
kubectl get priorityclass training-007-low
kubectl get priorityclass training-007-high-nonpreempting
~~~

Only if you created the namespace and no other data/workloads exist inside it:

~~~bash
kubectl delete namespace priority-lab-007
~~~

**For cluster-scoped PriorityClasses:** delete them only if **you created them exclusively**, verified no Pods in any other namespace reference them, and admins permit cleanup. On a verified isolated lab cluster, run:

~~~bash
kubectl delete priorityclass training-007-low
kubectl delete priorityclass training-007-high-nonpreempting
~~~

If you cannot confirm whether another namespace uses a class, **do not delete it yourself**; notify admins instead. Never use class names matching real org policies in the first place.

## 11. Design Scenarios for Priority Workloads

### 11.1. Payment API and Reporting Batch Jobs Sharing a Cluster

Suppose a cluster runs:

- `payments-api`: 4 replicas, high availability needed, PriorityClass value 10000.
- `daily-report`: retryable, checkpointed batch job, PriorityClass value 100.
- Nodes maintain buffer capacity; autoscaler (if installed) has node pool limits.

When the API scales out on nodes full of requests, the scheduler may preempt batch Pods if policies allow and removing batch Pods creates room. **Safety conditions:**

1. Batch jobs must support graceful termination, retries, and idempotency (no duplicate writes).
2. The API still requires accurate resource requests, fast image pulls, readiness, and warm-up handling.
3. The cluster maintains capacity headroom to keep preemption infrequent.
4. HPA and node autoscaling are monitored; priority does not replace provisioning new nodes.
5. PDBs on batch/API are considered, remembering PDBs do not strictly block preemption.

If a batch job sends emails or charges payments without idempotency, preemption followed by retry can create duplicates. Therefore, **Job/CronJob design and PriorityClass policy must be evaluated together**, never in isolation.

### 11.2. Three-Member Quorum Database

Suppose the cluster has room for only two members unless another Pod is preempted, or the database risks losing quorum if preempted simultaneously. High priority **cannot fix** replica lag, PV topology, leader fencing, or backups.

Databases need:

- Dedicated capacity buffer and deliberate topology distribution.
- Measured requests/limits and probes reflecting leader/follower readiness appropriately.
- PDBs, rollouts, and node drains designed around quorum.
- CSI/storage and safe failover plans preventing dual writers.
- Alerts on pending scheduling, replication health, quorum, and data integrity.

Never "protect a database" merely by assigning `system-node-critical` or expecting it to preempt everything else.

### 11.3. Rapid HPA Scale-Out on Full Nodes

HPA can raise a Deployment's `spec.replicas`, yet new Pods still need the scheduler to find nodes. If those Pods have high priority and allow preemption:

1. The API can claim nodes faster **if** lower-priority victims exist.
2. Low-priority batch/workers may churn repeatedly during traffic spikes.
3. If every node still lacks capacity or storage/topology fails, the API stays Pending.
4. Cluster Autoscaler/Karpenter or node provisioners **operate only if installed and configured**, and remain bounded by quotas, node pool limits, and boot time.

A sustainable solution combines **capacity buffers, HPA, accurate requests, governed PriorityClasses, workload checkpointing, and SLO monitoring**.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Priority 10000 guarantees running ahead of all other Pods on every node." | Priority influences queue order and some preemption; feasible nodes, capacity, and constraints are still required. |
| "`preemptionPolicy: Never` means this Pod cannot be preempted." | It only stops this Pod from preempting others; higher-priority Pods can still pick it as a victim. |
| "Having `nominatedNodeName` means the Pod is bound to that node." | Nomination is not binding; check `spec.nodeName` and Pod conditions. |
| "PriorityClass is namespaced, so each namespace can create the same name." | `PriorityClass` is **cluster-scoped** and shares names cluster-wide. |
| "Setting a high PriorityClass protects database data." | Does not replace quorum, PVCs, fencing, backups, or application HA design. |
| "Preemption always evicts low-priority Pods to make space." | Depends on requests, constraints, node pools, PV topology, and feasible victim sets. |
| "Preemption strictly obeys PDBs." | Scheduler honors PDBs best-effort; it can still violate a PDB if needed. |
| "PDBs protect against node crashes, OOM, and direct Pod deletion." | PDBs apply primarily to Eviction API disruptions; they cannot stop all failures. |
| "High priority means Guaranteed QoS." | QoS comes from CPU/memory requests/limits; priority is an independent scheduling attribute. |
| "BestEffort Pods always get evicted first by kubelet, so PriorityClass doesn't matter." | Node-pressure eviction follows its own rules weighing priority alongside requests and usage, not one rigid order. |
| "A Pod Pending due to taint/zone just needs higher priority." | Preemption cannot fix `nodeSelector`, untolerated taints, or wrong storage topology. |
| "High-priority Pods reserve physical CPU/RAM for their entire lifetime." | Priority does not reserve physical capacity; the scheduler uses requests while runtime handles sharing/limits. |
| "Creating `PriorityClass` with `globalDefault: true` affects only my namespace." | Global default affects new Pods across the whole cluster omitting a class. |
| "Restricting PriorityClass creation stops anyone from using high priority." | You must also restrict Pod creation paths, admission, and quotas; creating classes differs from using them. |
| "Preempting low-priority Pods has zero business impact." | Victim Pods may hold active transactions, connections, or state; retries, checkpoints, and graceful shutdown are required. |

## 13. Production Adoption Checklist

- [ ] Verified target cluster, namespace, workload owner, and manifest/GitOps source of truth.
- [ ] Is the business justification for priority clear and approved by the organization?
- [ ] Do PriorityClass name, `value`, `globalDefault`, and `preemptionPolicy` follow policy?
- [ ] Controlled who can create PriorityClasses and **who can reference** high-priority classes?
- [ ] Reviewed `ResourceQuota`, admission policies, PriorityClass scope, and scheduling feasibility?
- [ ] Do Pods declare accurate CPU/memory requests and reasonable limits instead of substituting priority for capacity?
- [ ] Distinguished `PriorityClass` from QoS, PDBs, eviction, and autoscaling?
- [ ] If preemption is allowed, do potential victim workloads support safe retries, checkpoints, shutdown, and recovery?
- [ ] For stateful apps, evaluated leader/quorum, fencing, PVC topology, backups, and failover plans?
- [ ] Provided capacity buffers or node autoscaling to minimize frequent preemption?
- [ ] Confirmed `nodeSelector`/affinity/taints/topology/CSI constraints are satisfiable on candidate nodes?
- [ ] Checked `PodScheduled`, `nominatedNodeName`, scheduler Events, and `spec.nodeName`?
- [ ] Verified image pull, startup/readiness, Service endpoints, and SLOs after binding?
- [ ] Tested safely in a lab cluster and prepared a rollback plan for Pod template changes?
- [ ] Configured alerts for prolonged Pending, preemption frequency, victim churn, and impact on lower-priority apps?

## 14. Self-Check Questions

1. Is `PriorityClass` namespaced or cluster-scoped? How does that affect naming and RBAC?
2. Pod A has priority 10000 with `preemptionPolicy: Never`; Pod B has priority 100 with `PreemptLowerPriority`. Which Pod can initiate preemption when no feasible node exists?
3. Why does `preemptionPolicy: Never` not guarantee a Pod will never become another Pod's victim?
4. If an incoming Pod requests 16Gi RAM and the largest node has only 8Gi allocatable, will raising priority or preempting every Pod help?
5. Under normal scheduler behavior, can the scheduler preempt Pods with priority equal to the incoming Pod?
6. How do `Pod.status.nominatedNodeName` and `Pod.spec.nodeName` differ?
7. When a Pending Pod reports `node(s) didn't match node selector`, why is preemption unlikely to help?
8. Does scheduler preemption always obey PDBs? Why shouldn't PDBs replace quorum safeguards?
9. Can a high-priority Pod have `BestEffort` QoS? What CPU/memory configuration produces that?
10. Compare scheduler preemption, kubelet node-pressure eviction, and container `OOMKilled` by actor and outcome.
11. Why can setting `globalDefault: true` on a high-priority class impact workloads outside the creator's namespace?
12. If you restrict creating PriorityClasses yet every developer can create Deployments referencing critical classes, what governance gap remains?
13. When HPA scales replicas up while nodes are full and no lower-priority victims exist, what solutions should be considered?
14. A high-priority Pod is Running yet Not Ready due to image pull or readiness failures. Should you raise priority further?
15. Why must a preemptible batch Job implement retries and idempotency before preemption can be considered safe?

**Takeaways:** `PriorityClass` is a **cluster-scoped scheduling prioritization mechanism**. `preemptionPolicy: PreemptLowerPriority` allows the scheduler to evict lower-priority Pods to make room; `Never` still orders the Pod by priority in the queue without **initiating preemption**. Priority does not increase CPU/RAM, bypass node constraints, enforce PDBs strictly, change QoS, or protect application data. Combine **accurate requests, capacity buffers, admission/quotas, graceful shutdown, readiness, PDBs, HPA, and safe data runbooks** to give critical workloads genuine resilience.
