# NodeSelector and Controlled Node Labeling Practices

> **Chapter:** Pod Scheduling  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Focus:** Using `nodeSelector` to target node groups via labels, managing node labels safely, reading `FailedScheduling` signals, and understanding the limits of scheduling constraints.

Kubernetes continuously works to reconcile **actual state** toward **desired state** for Pods, Deployments, Services, and other workloads. An essential part of this is **scheduling**: deciding which node a new Pod will run on. When an application may only run on a group of nodes with compatible CPU architecture, operating system, hardware, or operational policy, you can attach **labels** to nodes and specify **`spec.nodeSelector`** in the Pod template. This is a simple, auditable way to express a **mandatory condition at scheduling time**.

However, `nodeSelector` is **not** a "run on this node immediately" command, nor is it an absolute security boundary. It works alongside CPU/memory requests, taints/tolerations, node affinity, topology, volumes, and cluster policies. Adding or removing a label modifies a **cluster-scoped Node resource** and can affect multiple workloads. Therefore, this lesson pairs **controlled label management** directly with YAML syntax.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the scheduling lifecycle: unassigned Pod → scheduler filters and scores nodes → Pod is bound to a node → kubelet starts containers.
2. Explain node labels as cluster-scoped **key–value** metadata, and how a selector matches **all** specified key–value pairs simultaneously.
3. Write `nodeSelector` in Pods and `Deployment.spec.template.spec`; use standard labels `kubernetes.io/os`, `kubernetes.io/arch`, and organization-prefixed custom labels.
4. Understand what happens when **no node matches**, when nodes lack resources, when nodes are tainted, or when a Pod has other constraints.
5. Distinguish `nodeSelector`, required/preferred node affinity, taints/tolerations, topology spread, and `nodeName`.
6. Add, update, and remove node labels under an approved change process; understand why **changing a label does not automatically relocate running Pods**.
7. Use `kubectl get nodes -L`, `--show-labels`, `get pods -o wide`, `describe pod`, and Events to pinpoint scheduling bottlenecks.
8. Practice creating a Deployment restricted to a **specifically labeled lab node**, reproduce a Pod Pending state, restore the label, and verify the Pod actually schedules.
9. Identify risks of mislabeling, label spoofing, overly narrow or overly broad selectors, and interactions with autoscaling/rollouts.

## 1. How Is a Pod Placed on a Node?

A newly created Pod normally has no `spec.nodeName`. The **Scheduler** watches unassigned Pods, inspects the node pool, and performs selection. Conceptually:

1. **Filtering:** eliminates nodes that fail mandatory requirements such as `nodeSelector`, allocatable resources available for requests, untolerated taints, and certain affinity, volume, or topology constraints.
2. **Scoring:** ranks **remaining eligible** nodes using scheduler plugins/policies, such as resource distribution or preferences.
3. **Binding:** assigns the Pod to the selected node via the Kubernetes API.
4. **Kubelet:** on that node, prepares the container runtime, images, networking, and volumes, then starts containers; readiness/liveness and application status are reported back.

~~~mermaid
flowchart TD
    A["Deployment/Job/Pod creates Pod without node"] --> B["Scheduler inspects Pod + Nodes"]
    B --> C{"Does node match nodeSelector?"}
    C -->|No| D["Eliminate node from candidates"]
    C -->|Yes| E{"Sufficient resources and other scheduling conditions?"}
    E -->|No| D
    E -->|Yes| F["Candidate node"]
    F --> G["Scoring / select node"]
    G --> H["Binding: Pod.spec.nodeName"]
    H --> I["Kubelet pulls image, mounts volumes, runs containers"]
    I --> J["Pod Running / Ready if application is healthy"]
    D --> K{"Any candidate nodes left?"}
    K -->|No| L["Pod Pending, Events FailedScheduling"]
~~~

**Important distinction:** the scheduler picks the **node**, but it does not guarantee the application becomes **Ready**. A Pod can be bound to a node and then hit `ImagePullBackOff`, `FailedMount`, `CrashLoopBackOff`, or failing readiness probes; those belong to different failure classes.

### 1.1. Three Situations That All Show "Pending" With Different Causes

| Observation | Stage | Investigation Path |
| --- | --- | --- |
| Pod `Pending`, `NODE=<none>`, Events show `FailedScheduling` | No eligible node found yet | Node labels, selector, requests, taints, affinity, PVC/topology |
| Pod `Pending` but already has `spec.nodeName` | Node selected; preparing runtime/volume/network | `describe pod`, `FailedMount` Events, image pull, CNI, kubelet |
| Pod `Running`, `READY=0/1` | Container started but not yet ready | Readiness/startup probes, logs, ports, dependencies, app logic |

Do not edit `nodeSelector` right away simply because you see `Pending`; first determine whether the Pod is stuck **before or after binding**.

### 1.2. Who Maintains Desired State?

A Deployment with `replicas: 3` can create three Pods, each carrying the same `nodeSelector` from the Pod template. The ReplicaSet maintains the Pod count; the scheduler attempts to place each Pod onto eligible nodes. If only one node is eligible and has enough resources, **all three Pods may land on that same node**.

Thus:

- `replicas` determines the **desired Pod count**, not one Pod per node.
- `nodeSelector` defines the **allowed node set**, without guaranteeing distribution.
- `topologySpreadConstraints` or affinity/anti-affinity address distribution goals under their respective rules and limits.
- **DaemonSet** is used when the true goal is "one agent per matching node," rather than Deployment + `nodeSelector`.

## 2. Node Labels: Metadata Expressing Capabilities or Policy

A **Node label** is a `key=value` pair attached to a Node object in the Kubernetes API. For example:

~~~text
kubernetes.io/os=linux
kubernetes.io/arch=amd64
topology.kubernetes.io/zone=zone-a
training.example.com/pool=app-lab
~~~

These labels serve different purposes:

| Label | Common Purpose | Caution |
| --- | --- | --- |
| `kubernetes.io/os` | Node operating system, e.g., `linux`/`windows` | System/node-supplied; do not manually edit to "pretend" to change OS |
| `kubernetes.io/arch` | CPU architecture, e.g., `amd64`/`arm64` | Image must support the actual architecture; wrong labels do not change the CPU |
| `topology.kubernetes.io/zone` | Topology zone | Must come from trustworthy provider metadata |
| `node.kubernetes.io/instance-type` | Node machine type from provider | Reflects existing metadata only; does not provision new hardware |
| `node-role.kubernetes.io/control-plane` | Identifies role in some clusters | Node role labels may have an empty value; do not confuse labels with taints |
| `training.example.com/pool` | **Custom** team-managed label | Apply only on permitted lab nodes |

A label **does not transform hardware**. Putting `kubernetes.io/arch=amd64` on an arm64 node will not make an amd64 image run; that is a misconfiguration that causes Pods to be scheduled onto incompatible hosts.

### 2.1. Label Structure and Naming Rules

A label key has the form:

~~~text
[optional-dns-prefix/]name
~~~

In Kubernetes:

- **Name** is up to **63 characters**; typically alphanumeric plus `-`, `_`, `.`, with valid start/end characters.
- **Prefix**, if used, is a DNS subdomain up to **253 characters** following DNS naming rules, placed before `/`.
- **Value** is up to **63 characters**, can be empty; if non-empty, must follow valid character and boundary rules.
- Prefixes such as `kubernetes.io/`, `k8s.io/`, and related reserved forms are reserved for Kubernetes components. **Do not place arbitrary custom labels under reserved prefixes.**
- For team-managed labels, use a **DNS domain owned by your organization** or an agreed governance prefix, such as `scheduling.example.com/pool`.

In this lesson, `training.example.com/pool` is a **sample name**. On a real cluster, choose an admin-approved prefix; you do not have to use this example domain.

### 2.2. How Labels Differ From Annotations, Taints, and Node Roles

| Attribute | Role | Used Directly by `nodeSelector`? |
| --- | --- | --- |
| **Label** | Resource classification, filtering/selection | **Yes** |
| **Annotation** | Auxiliary metadata generally not used for selection | **No** |
| **Taint** | Repels/restricts certain Pods from scheduling onto or staying on a node depending on effect | **No**; evaluated via tolerations |
| **Node role** | Label/convention sometimes paired with a taint | Only if the selector specifies matching key/value |
| **Node condition** | `Ready`, pressure, and node health states | Not a label; handled by scheduler/kubelet mechanisms |

For example, a node has label `training.example.com/pool=app-lab` and taint `dedicated=team-a:NoSchedule`. A Pod matching `nodeSelector` **without tolerating the taint** can still stay Pending. Labels are a **necessary condition**, not the entire set of sufficient conditions.

### 2.3. What Should Labels Describe?

Team-managed labels can describe:

1. **Node pool/workload class:** `pool=api`, `pool=batch`, `pool=observability`.
2. **Verified hardware/drivers:** GPU class, accelerator, or specialized disk tiers.
3. **Operational requirements:** nodes verified for compliance or equipped with an appropriate runtime.
4. **Environment classification with clear policy:** lab, staging, or production within the respective cluster scope.

Do not embed **passwords, tokens, personal data, or sensitive customer names** in labels. Node labels are widely readable via APIs, audits, dashboards, and `kubectl describe node`.

### 2.4. Safely Inspecting Node Labels

~~~bash
# Nodes are cluster-scoped resources; there is no -n namespace flag.
kubectl config current-context
kubectl get nodes -o wide

# View all labels (verbose; avoid sharing raw output if metadata is restricted).
kubectl get nodes --show-labels

# View specific labels as columns.
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch,training.example.com/pool

# Filter nodes with an exact label/value.
kubectl get nodes -l training.example.com/pool=app-lab -o wide

# Filter nodes that have the key (any value).
kubectl get nodes -l 'training.example.com/pool' -o wide
~~~

Quoting in these examples follows **Bash/POSIX shell** syntax; PowerShell supports compatible quoting in many cases, though line continuation and shell variable rules differ.

**Do not assume `STATUS=Ready` implies the node has the right labels.** Those are two separate signals.

## 3. `nodeSelector`: Mandatory Exact Key–Value Matching

`nodeSelector` is a map located at `Pod.spec.nodeSelector`. Every entry requires the node to have the **exact matching key and value**.

### 3.1. A Single Condition

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: selector-one-pod
  namespace: sched-lab
spec:
  nodeSelector:
    training.example.com/pool: app-lab
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo running; exec sleep 3600"]
~~~

This Pod is purely an **illustrative example**, not intended for production. The scheduler may only consider nodes with:

~~~text
training.example.com/pool=app-lab
~~~

If no node in the cluster carries that label, the Pod will stay **Pending** with a `FailedScheduling` Event. Kubernetes **does not automatically label nodes** or create new nodes to satisfy a Pod.

### 3.2. Multiple Conditions = AND Logic

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  kubernetes.io/arch: amd64
  training.example.com/pool: app-lab
~~~

A node must satisfy **all of them simultaneously**:

~~~text
OS = linux
AND architecture = amd64
AND pool = app-lab
~~~

| Node | `os` | `arch` | `pool` | Matches Selector? |
| --- | --- | --- | --- | --- |
| node-a | linux | amd64 | app-lab | **Yes** |
| node-b | linux | arm64 | app-lab | No |
| node-c | windows | amd64 | app-lab | No |
| node-d | linux | amd64 | batch | No |
| node-e | linux | amd64 | *(missing key)* | No |

There is no OR operator in the `nodeSelector` map. If you need "pool=a **or** pool=b," use node affinity with `In` or multiple `nodeSelectorTerms`; avoid duplicating the same key twice in YAML, as duplicate keys are invalid or unpredictable depending on the parser.

### 3.3. Matching a Selector Label Does Not Guarantee the Pod Will Run

A node selected by label can still be eliminated due to:

- Insufficient **available allocatable CPU/memory for requests**.
- Untolerated `NoSchedule` or `NoExecute` taints.
- Node conditions / `Unschedulable` status.
- `nodeAffinity`, `podAffinity`/`podAntiAffinity`, or topology spread constraints.
- PV/PVC zone/node affinity mismatching the node.
- Host port limits, volume limits, or admission/scheduler policies.

Therefore, when `FailedScheduling` occurs, read the **entire scheduler message**; do not add labels to "fix" CPU or volume shortages.

### 3.4. Where Does `nodeSelector` Go in a Controller?

For a Deployment, the field goes inside **`spec.template.spec`**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: sched-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      nodeSelector:
        training.example.com/pool: app-lab
      containers:
        - name: app
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo started; exec sleep 3600"]
~~~

Distinguish between these easily confused selectors:

| Field | Target Object Selected | Example |
| --- | --- | --- |
| `Deployment.spec.selector.matchLabels` | **Pods** managed by the Deployment/ReplicaSet | `app: catalog-api` |
| `Deployment.spec.template.spec.nodeSelector` | **Nodes** the scheduler may choose for new Pods | `training.example.com/pool: app-lab` |
| `Service.spec.selector` | **Pods** acting as Service backends | `app: catalog-api` |

**A Node label is not a Pod label.** Adding `app=catalog-api` to a Node does not help `Deployment.spec.selector` recognize Pods. Conversely, putting `training.example.com/pool=app-lab` on a Pod does not make a node match `nodeSelector`.

### 3.5. Other Resources With Pod Templates

`nodeSelector` can also be placed in:

- `StatefulSet.spec.template.spec.nodeSelector`
- `DaemonSet.spec.template.spec.nodeSelector`
- `Job.spec.template.spec.nodeSelector`
- Standalone Pods at `Pod.spec.nodeSelector`

For DaemonSets, node selection is core to the "one Pod per eligible node" model; also consider DaemonSet-specific tolerations and node pool upgrade schedules. For StatefulSets and PVCs, account for **volume zone/node affinity**, and do not force Pods into a different zone via labels alone.

## 4. Controlled Node Label Governance

Adding a node label is a **write operation on a cluster-scoped resource**. Anyone permitted to perform it must understand the blast radius: changing labels can allow or block scheduling for **new Pods across multiple Deployments, Jobs, and DaemonSets**. On shared or production clusters, changes must go through runbooks, change reviews, or the organization's node pool management system.

### 4.1. Label Governance Rules

1. **Clear ownership:** platform team, infra-as-code, or node autoscaler/provider? Who has write access, and who must be notified?
2. **Standardized naming:** e.g., `training.example.com/pool` instead of creating inconsistent variants like `pool`, `nodePool`, `node-pool`.
3. **Few, stable values:** `app-lab`, `batch`, `observability`; avoid creating new labels per release unless necessary.
4. **Never overwrite system/provider labels:** `kubernetes.io/*`, topology, and instance-type metadata are not the place to express application preferences.
5. **Verify before modifying:** read existing labels, owner, dependent workloads, and Pod counts using that selector.
6. **Have a rollback plan:** if the key did not exist on the lab node before, you can remove that exact key; if it already existed, record the **original value** and restore procedure.
7. **Never put Secrets in labels:** labels are broadly exported.
8. **Never use node labels as a sole security boundary:** enforce RBAC, admission, taints/tolerations, identity, and policy accordingly.

### 4.2. Read Node State Before Making Changes

~~~bash
# Read-only inspection.
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L training.example.com/pool

# Replace LAB_NODE with the actual lab node name you are permitted to edit.
LAB_NODE="worker-lab-1"
kubectl get node "$LAB_NODE" --show-labels
kubectl describe node "$LAB_NODE"
~~~

For each node you plan to modify:

- Confirm the **node belongs to the right lab cluster context**, not a system/production node.
- Check whether `training.example.com/pool` already exists.
- Inspect taints/conditions and currently running Pods on the node if you have read access.
- Verify your API permissions:

~~~bash
kubectl auth can-i get nodes
kubectl auth can-i patch nodes
kubectl auth can-i update nodes
~~~

Nodes are **cluster-scoped**: do not pass `--namespace` as if permissions were namespace-limited. Write permission on nodes is powerful and learners are not always granted it; if you do not have it, **switch to the read-only exercise**.

### 4.3. Apply the Label Only on an Owned Node

~~~bash
# ONLY on a lab node that did not already have this label and is approved for metadata changes.
kubectl label node "$LAB_NODE" training.example.com/pool=app-lab

# Verify the label is present in the Node API.
kubectl get node "$LAB_NODE" -L training.example.com/pool
kubectl get nodes -l training.example.com/pool=app-lab -o wide
~~~

If the key already exists with another value, `kubectl label` refuses to overwrite it. **Do not add `--overwrite` for convenience** without knowing whether another Deployment, DaemonSet, or automation relies on the original value.

### 4.4. Updating Values and Removing Labels

Only when **approved alongside the owner**:

~~~bash
# Illustrates an intentional update; NOT a default lab step.
# kubectl label node "$LAB_NODE" training.example.com/pool=app-lab --overwrite

# Remove the label you created if no workload still depends on this key.
kubectl label node "$LAB_NODE" training.example.com/pool-
~~~

The trailing `-` syntax in the second command **deletes the label key**, rather than setting its value to a hyphen. If the label existed beforehand, **do not delete it**; restore the original value per runbook or let the node pool manager reconcile it.

### 4.5. Why Avoid Manually Editing Labels on Autoscaler/Provider-Managed Nodes?

With managed Kubernetes, Cluster Autoscaler, Karpenter, or other node provisioners, many nodes are **ephemeral**. A label applied manually to a live node may:

- Be lost when the node is replaced.
- Not be inherited by new nodes after scale-out.
- Be reverted by the controller/provisioner.
- Fail to inform the autoscaler to provision nodes of the right pool.

For production node pools, define labels in the **node group template, machine template, NodePool, or IaC source of truth** appropriate for your provider. Before rollout, verify that labels apply to **both existing nodes and future provisioned nodes**.

### 4.6. Security-Sensitive Labels Require Trusted Sources

Some workloads must run only on compliance-verified nodes, such as FIPS or PCI nodes. Relying purely on custom labels set by any actor with node-edit rights risks **spoofing**.

Kubernetes provides the **Node authorizer + NodeRestriction admission plugin** model to restrict certain node actions and labels a kubelet can modify on itself. When configured properly, teams can use **protected label prefixes following the `node-restriction.kubernetes.io` convention** for isolation requirements, such as DNS-prefixed labels containing `node-restriction.kubernetes.io` controlled by the platform team.

**Never assume NodeRestriction is enabled or that every label looking like this prefix is trustworthy.** Confirm the actual cluster configuration, node RBAC, admission, and label provenance. Labels assist scheduling, but they do not replace sandboxing, image policies, RBAC, NetworkPolicy, or data access controls.

## 5. Changing a Node Label Does Not Automatically Move Running Pods

This boundary is frequently misunderstood. `nodeSelector` is a **constraint applied when the scheduler selects a node for a Pod**; changing node labels after a Pod has already been bound **does not automatically evict or reschedule running Pods**.

### 5.1. Timeline Example

~~~text
09:00 worker-a has label training.example.com/pool=app-lab
09:01 Pod api-1 requires pool=app-lab → scheduler binds to worker-a
09:02 Pod api-1 is Running and Ready

09:10 admin removes label pool=app-lab from worker-a
09:11 Pod api-1 can remain Running on worker-a

09:12 Deployment creates Pod api-2 requiring current pool=app-lab
09:13 if no other node matches → api-2 stays Pending/FailedScheduling
~~~

This is the expected behavior of a **scheduling constraint**. Kubernetes does not live-migrate running processes like virtual machines simply because a node condition changed.

### 5.2. What Triggers Re-Selecting a Node for a Pod?

New or replacement Pods go through the scheduler when:

- A controller creates a new replica.
- An old Pod is deleted/evicted and the ReplicaSet/StatefulSet/Job creates a replacement Pod per controller semantics.
- The Deployment Pod template changes, triggering a rollout of new Pods.
- A node fails and controllers—after detection and cleanup—create replacement Pods if needed.

There is no generic "reschedule existing Pod onto another node" operation that preserves Pod UID, network sockets, and memory. Kubernetes normally **creates a new Pod object**, and ephemeral data or old IPs are not preserved.

### 5.3. Changing `nodeSelector` in a Deployment Behaves Differently From Changing a Node Label

| Action | Typical Impact |
| --- | --- |
| **Change Node label** | Changes the eligible node set for **new Pods**; already-running Pods are not automatically relocated |
| **Change `Deployment.spec.template.spec.nodeSelector`** | Updates the **Pod template** → can create a new ReplicaSet/revision and roll out Pods with the new constraint |
| **Scale Deployment from 2 to 3** | Additional Pod is created with the current selector; scaling alone does not create a new template revision |
| **Remove `nodeSelector` from Deployment template** | New Pods have a broader scheduling scope, while still subject to other constraints |
| **Set `spec.nodeName` in Pod** | Pins a specific node and bypasses normal scheduler selection; not a safe replacement for selectors |

**Do not edit `nodeSelector` directly on an already-bound Pod expecting it to move.** Most fields in a Pod spec cannot be freely updated after creation. For workload controllers, edit the **Pod template in the managed source** and roll out properly.

### 5.4. Can Taints Be Used to "Evict" Pods?

A `NoSchedule` taint primarily blocks **new Pods** without a matching toleration from entering the node; it does not automatically evict running Pods. A `NoExecute` taint can cause non-tolerating Pods to be **evicted** per its semantics.

**Warning:** applying `NoExecute` is a powerful action that can disrupt all workloads on a node. Do not use it to test `nodeSelector` on shared or production clusters. Label edits and eviction must be evaluated separately for impact.

## 6. Comparing nodeSelector With Related Scheduling Mechanisms

### 6.1. Node Affinity: More Expressive Conditions

`nodeSelector` supports **exact key–value** pairs combined with AND. Node affinity additionally supports:

- `requiredDuringSchedulingIgnoredDuringExecution`: **mandatory** condition during scheduling, with operators like `In`, `NotIn`, `Exists`, `DoesNotExist`, `Gt`, `Lt`.
- `preferredDuringSchedulingIgnoredDuringExecution`: **soft preference**; the scheduler tries to choose matching nodes when possible, but can fall back to others.

Example choosing pool `app-lab` **or** `batch-lab`:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: training.example.com/pool
              operator: In
              values:
                - app-lab
                - batch-lab
~~~

This expression is more flexible than the `nodeSelector` map. In `nodeSelectorTerms`, separate terms are ORed, while multiple requirements inside a single term are ANDed per affinity semantics.

Example **preferring** a zone when possible:

~~~yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values: [zone-a]
~~~

Preference is not a hard requirement; if `zone-a` nodes are ineligible due to other hard constraints, the scheduler can choose another zone.

### 6.2. Combining `nodeSelector` and Node Affinity

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: training.example.com/pool
              operator: In
              values: [app-lab, batch-lab]
~~~

Both conditions combine: the node must be `linux` **and** belong to `app-lab` or `batch-lab`. Node affinity does not automatically override `nodeSelector`.

Some clusters also use **scheduler profile `addedAffinity`**, admission policies, or defaulting mechanisms. If a Pod appears to match its selector yet stays Pending, review all active policies and Events; implicit profile constraints may affect the outcome.

### 6.3. Taints/Tolerations: Complementary, Not a Replacement for Selectors

Suppose a node pool is reserved for analytics applications:

~~~text
Node label:
  scheduling.example.com/pool=analytics

Node taint:
  dedicated=analytics:NoSchedule
~~~

An eligible Pod can declare:

~~~yaml
nodeSelector:
  scheduling.example.com/pool: analytics
tolerations:
  - key: dedicated
    operator: Equal
    value: analytics
    effect: NoSchedule
~~~

- `nodeSelector` **attracts/restricts** the Pod to nodes carrying the label.
- The `NoSchedule` taint **repels** Pods lacking a matching toleration.
- A toleration only **permits** passing the taint barrier; it **does not force** the Pod onto that node.

**Use both when you want a controlled dedicated pool.** However, this remains a scheduling policy, not complete security isolation; admission/RBAC and additional controls are still needed to prevent untrusted workloads from adding tolerations or changing selectors.

### 6.4. Pod Affinity and Topology Spread

| Mechanism | Question Asked | Example |
| --- | --- | --- |
| **nodeSelector** | Does the node have these exact labels? | Linux app pool nodes only |
| **required nodeAffinity** | Does the node satisfy this hard expression? | Pool in `In(app,batch)` |
| **preferred nodeAffinity** | Which nodes should be preferred? | Prefer zone-a |
| **podAffinity** | Should/must this run near Pods with which labels? | Close to cache tier when appropriate |
| **podAntiAffinity** | Avoid sharing a domain with Pods having which labels? | Avoid placing two replicas on the same node |
| **topologySpreadConstraints** | Are replicas balanced across nodes/zones? | Keep replica counts relatively even across zones |
| **taints/tolerations** | Is the Pod allowed past node placement restrictions? | Dedicated GPU pool |
| **`spec.nodeName`** | Bind directly to a specific node? | Special operations; generally avoided for managed workloads |

For a Deployment with `replicas: 3` and a `nodeSelector` matching two nodes, **all three Pods could land on one node** unless a distribution policy says otherwise. If your SLO requires node fault tolerance, consider topology spread or anti-affinity, while ensuring enough nodes/zones exist so overly strict constraints do not leave Pods Pending.

### 6.5. How Does `nodeName` Differ From `nodeSelector`?

`spec.nodeName` specifies the name of **one particular node** assigned to the Pod. When set directly, the Pod can bypass the scheduler's normal node-selection process; scheduling constraints like `nodeSelector` and `NoSchedule` taints may **not be evaluated by the scheduler in the normal way**.

That **does not guarantee the Pod will run**: kubelet still requires the node to exist and be healthy, plus valid images, volumes, CNI, and runtime conditions. For workloads needing self-healing and autoscaling, **do not hardcode `nodeName`**. Use `nodeSelector` or node affinity to declare intent so the scheduler and controllers can handle dynamic node changes.

## 7. Interactions With Resources, Volumes, Autoscaling, and Rollouts

### 7.1. A Node Matches Labels, Yet Lacks CPU/Memory

The scheduler evaluates container **resource requests**, along with Pod overhead/Pod-level semantics where applicable and existing allocated capacity, not merely idle real-time CPU.

~~~yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

If the `app-lab` pool has very little allocatable headroom left for requests, the Pod can stay Pending with `Insufficient cpu` or `Insufficient memory` even though labels match. **Editing labels does not create capacity.** Optimize requests, add matching nodes, or adjust node pool / Cluster Autoscaler settings if authorized.

### 7.2. Volumes Also Have Topology

For Pods using PVCs:

- A PV can have node affinity or zone constraints.
- A `WaitForFirstConsumer` StorageClass coordinates provisioning with scheduling.
- Local PVs or cloud block storage may only attach in a specific node or zone.

A `nodeSelector` forcing a Pod into `zone-b` when its PV is only usable in `zone-a` can leave the Pod Pending or failing to mount. When reading Events, cross-check **`nodeSelector` + PVC/PV topology** instead of "fixing" it by deleting a PVC holding data.

### 7.3. Does Cluster Autoscaler Automatically Add Nodes With the Right Label?

Do not assume so. Autoscalers/provisioners typically rely on **node group templates, labels, taints, capacity, and their own configuration** to decide whether they can provision a node that satisfies a Pending Pod.

If an operator only **manually labels** an existing node, the node group template may **lack that label**; during scale-out, the autoscaler may not know how to add more matching nodes. A Pending Pod with a narrow `nodeSelector` can sit Pending indefinitely even with autoscaling enabled.

Therefore, critical labels must be managed in the **node pool definition source** and verified in scale-up scenarios.

### 7.4. HPA Does Not Remove Selectors

Horizontal Pod Autoscaler increases a Deployment's replica count, and **new Pods still carry the active `nodeSelector`**. Scaling from 2 to 10 replicas when the node pool only holds 4 leaves six Pods Pending.

Coordinating HPA with Cluster Autoscaler or node provisioning:

1. Ensure the target node pool can scale with the required labels.
2. Set requests reflecting actual load and appropriate resource limits.
3. Reserve capacity headroom for rollout surges.
4. Monitor Pending Pods, scheduled/unscheduled counts, node pool scale-up failures, and SLOs.

### 7.5. Changing the Pod Template Triggers a Rollout

In a Deployment, modifying `spec.template.spec.nodeSelector` updates the **Pod template**. The Deployment controller can create a new ReplicaSet and start a RollingUpdate:

~~~text
Deployment v1: selector pool=old
     ↓
Pod template changed: selector pool=app-lab
     ↓
ReplicaSet v2 creates new Pods
     ↓
Scheduler picks only pool=app-lab nodes
     ↓
Pod v2 Ready/Available → controller scales down Pod v1 per strategy
~~~

If the new pool lacks nodes or capacity, the rollout can stall. With `maxUnavailable: 0`, the controller tries to keep old replicas Available during the update, though it **does not guarantee zero downtime** against independent node or application failures. Monitor `rollout status` and Deployment conditions.

### 7.6. Planning for Node Replacement

A node running Pods can be upgraded, drained, or fail. If only one node in the cluster matches `nodeSelector`, replacement Pods have nowhere else to run. To avoid a single point of failure:

- Maintain enough matching nodes across failure domains.
- Apply topology spread or anti-affinity where appropriate.
- Ensure labels are applied to newly provisioned nodes, not just existing ones.
- Configure a PodDisruptionBudget appropriate for voluntary disruptions, **without confusing PDBs with node pinning**.
- Test failover and capacity during maintenance windows.

## 8. Controlled Lab: Selecting Nodes With Labels, Observing Pending, and Recovering

**Scope:** only on a **lab cluster** and a **lab node you are authorized to manage**. This exercise intentionally creates a Pending Pod before labeling the node, while **never cordoning, draining, tainting, or deleting nodes** and never affecting system daemons.

### 8.1. Preparation and Risk Checks

Assumptions:

- Dedicated lab namespace is `sched-lab`; if it already exists with someone else's resources, use another authorized namespace and update the manifests.
- Only one Node is authorized for label changes, illustrated as `worker-lab-1`; you must substitute your **actual node name**.
- Dedicated lab label is `training.example.com/pool=app-lab`.
- Cluster can pull `busybox:1.36` from an allowed registry, run non-root containers, and allocate small CPU/RAM requests.
- No existing `selector-demo` Deployment or conflicting node label belongs to someone else; if present, **do not overwrite**.

**Read-only** checks before creating anything:

~~~bash
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get nodes -L training.example.com/pool
kubectl get nodes -l training.example.com/pool=app-lab

# Replace with a dedicated lab node.
LAB_NODE="worker-lab-1"
kubectl get node "$LAB_NODE" --show-labels
kubectl describe node "$LAB_NODE"

kubectl auth can-i create deployments -n sched-lab
kubectl auth can-i patch nodes
~~~

If you **do not have permission to update nodes** or the cluster lacks a dedicated lab node, **do not request broad privileges just for this exercise**. Switch to the read-only practice in Section 9 and analyze Events on an existing test Pod.

**If a node already has the `training.example.com/pool` key**, stop the label modification step and choose another lab node or coordinate with the owner. Do not use `--overwrite` without understanding its impact.

### 8.2. Complete Manifest: Two-Pod Deployment Requiring the Same Node Pool

Save locally as `selector-demo.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: selector-demo
  namespace: sched-lab
  labels:
    app: selector-demo
spec:
  replicas: 2
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: selector-demo
  template:
    metadata:
      labels:
        app: selector-demo
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        training.example.com/pool: app-lab
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: observer
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Starting pod=$POD_NAME on node=$NODE_NAME"
              touch /work/ready
              while true; do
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
          volumeMounts:
            - name: work
              mountPath: /work
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /work/ready"]
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: work
          emptyDir: {}
~~~

**Safe operational manifest:** no `privileged`, no `hostNetwork`/`hostPath`, and no mounted ServiceAccount token. `emptyDir` is used solely for an ephemeral readiness marker file. Downward API exposes `POD_NAME` and `NODE_NAME` to observe the scheduled node **without querying the Kubernetes API from inside the container**.

### 8.3. Why Each Field in the Manifest Matters

| Field | Purpose |
| --- | --- |
| `spec.replicas: 2` | Creates two Pods to demonstrate `nodeSelector` **does not enforce one Pod per node** |
| `selector.matchLabels: app=selector-demo` | Deployment selects Pods; **it does not select Nodes** |
| `template.spec.nodeSelector` | Scheduler considers only nodes with `training.example.com/pool=app-lab` |
| `automountServiceAccountToken: false` | Lab requires no API token inside the container |
| `fieldRef.spec.nodeName` | Logs the node where the container runs without hardcoding a node |
| `resources.requests` | Scheduler validates resource headroom before binding |
| `readinessProbe` | Observes the distinction between a created Pod and a Ready Pod |
| `emptyDir` | Avoids PVC/CSI dependencies so focus stays on scheduling |
| `runAsNonRoot` + `capabilities.drop` | Minimizes container privileges per lab standards |

In clusters with distinct Pod Security or registry policies, the image or securityContext may need adjustment per policy. **Do not disable security admission or alter system config** just to run an example.

### 8.4. Step A — Create the Deployment Before Any Node Matches

Confirm **no node** currently has `training.example.com/pool=app-lab`:

~~~bash
# Create the lab namespace only if it does not exist and you have permission.
kubectl create namespace sched-lab

# Create the Deployment from your manifest without modifying nodes yet.
kubectl apply -f selector-demo.yaml

kubectl -n sched-lab get deployment selector-demo
kubectl -n sched-lab get pods -l app=selector-demo -o wide
kubectl -n sched-lab get events --sort-by=.metadata.creationTimestamp
~~~

To inspect a specific Pod:

~~~bash
# Pick POD_NAME from the actual get output.
kubectl -n sched-lab describe pod POD_NAME
kubectl -n sched-lab get pod POD_NAME -o yaml
~~~

**Expected result when no node matches:**

~~~text
POD           READY   STATUS    NODE
selector-...  0/1     Pending   <none>

PodScheduled=False
Reason=Unschedulable
Event=FailedScheduling
... node(s) didn't match Pod's node affinity/selector
~~~

This is **illustrative output**, not a fixed node count or Event wording. The scheduler can report multiple reasons in parallel; if no node matches the selector and other resource/taint constraints apply, the message may list multiple node groups.

If the Pods become Running even though you haven't labeled any node, check whether a node **already carried that label** or the live Pod template differs from what you expected. Do not strip labels from unowned nodes just to force Pending.

### 8.5. Step B — Label the Correct Lab Node and Wait for Scheduler Convergence

Only after verifying `LAB_NODE` is a dedicated node you are authorized to edit:

~~~bash
LAB_NODE="worker-lab-1"

# Read labels again before editing.
kubectl get node "$LAB_NODE" -L training.example.com/pool

# WRITE OPERATION: add the label solely to the lab node.
kubectl label node "$LAB_NODE" training.example.com/pool=app-lab

# Verify the matching node set.
kubectl get nodes -l training.example.com/pool=app-lab -o wide

# Watch Pods get assigned; Ctrl+C to stop watching.
kubectl -n sched-lab get pods -l app=selector-demo -o wide -w
~~~

When the scheduler re-evaluates the Pods, they can be bound to the labeled node if no other constraint blocks them. Once containers start and pass readiness:

~~~bash
kubectl -n sched-lab rollout status deployment/selector-demo --timeout=180s
kubectl -n sched-lab get deployment selector-demo
kubectl -n sched-lab get pods -l app=selector-demo -o wide
kubectl -n sched-lab logs deployment/selector-demo -c observer --tail=10
~~~

Illustrative log output:

~~~text
Starting pod=selector-demo-... on node=worker-lab-1
~~~

**Observation:** both Pods **can run on the same node** if that node has enough capacity and no hard anti-affinity or topology spread constraint forbids it. `nodeSelector` defines the **eligible pool**, not replica spreading.

### 8.6. Step C — Compare Pod Spec Against Node Labels

~~~bash
# See the actual selected node.
kubectl -n sched-lab get pods -l app=selector-demo \
  -o custom-columns=POD:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase

# See the nodeSelector requested by the Deployment.
kubectl -n sched-lab get deployment selector-demo \
  -o jsonpath='{.spec.template.spec.nodeSelector}'

# See the Node label.
kubectl get node "$LAB_NODE" -L training.example.com/pool
~~~

Always cross-check **three distinct items**: `template.spec.nodeSelector`, the Node's `metadata.labels`, and the bound Pod's `spec.nodeName`.

### 8.7. Step D — Optional: Prove Removing the Label Does Not Evict Running Pods

**Only on a lab node where you own the label**, never on a shared node or one hosting production agents. This step briefly changes a node label; have a restore plan ready beforehand.

~~~bash
# Remove the LAB label you just added.
kubectl label node "$LAB_NODE" training.example.com/pool-

# Existing Pods can remain Running/Ready on this node.
kubectl -n sched-lab get pods -l app=selector-demo -o wide

# Create an additional Pod requiring the current nodeSelector.
kubectl -n sched-lab scale deployment/selector-demo --replicas=3
kubectl -n sched-lab get pods -l app=selector-demo -o wide
~~~

If no other node in the cluster carries the label, the new Pod typically stays **Pending**, while the old Pods remain **Running** on the unlabeled node. If the new Pod runs on another node, that may be completely expected because that other node still matches.

**Immediately restore lab scope:**

~~~bash
# Restore the label you originally created.
kubectl label node "$LAB_NODE" training.example.com/pool=app-lab

# Observe convergence, then scale replicas back to 2.
kubectl -n sched-lab rollout status deployment/selector-demo --timeout=180s
kubectl -n sched-lab scale deployment/selector-demo --replicas=2
kubectl -n sched-lab get pods -l app=selector-demo -o wide
~~~

For **pre-existing labels**, do not remove and re-add them like this; in that case, **skip this optional step**.

### 8.8. Step E — Clean Up Only the Resources You Created

~~~bash
# Delete the lab Deployment only after verifying context/namespace.
kubectl -n sched-lab delete deployment selector-demo --ignore-not-found

# Confirm lab Pods are removed.
kubectl -n sched-lab get pods -l app=selector-demo

# If you created the label on the lab node and no other workload uses it:
kubectl label node "$LAB_NODE" training.example.com/pool-

# Verify the label is gone from this node.
kubectl get node "$LAB_NODE" -L training.example.com/pool
~~~

Delete namespace `sched-lab` only if **you created it exclusively and verified no other user's resources remain**. Never run `kubectl delete pods --all -A`, never strip labels managed by a cloud provider/platform team, and never label a control-plane node just to "meet" a replica count.

### 8.9. Read-Only Variant When You Lack Node Edit Permissions

You can still learn and report findings without modifying Nodes or Pods:

~~~bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch
kubectl get nodes --show-labels

# Replace NS/WORKLOAD with a namespace/Deployment you are permitted to view.
kubectl -n NS get deployment WORKLOAD -o yaml
kubectl -n NS get pods -o wide
kubectl -n NS get events --sort-by=.metadata.creationTimestamp
~~~

Pick a Pending Pod (if one exists), run `describe pod`, tabulate **which nodes match or do not match the selector**, and list any other conditions blocking scheduling. Do not modify real manifests or nodes purely to demonstrate theory.

## 9. Runbook: Diagnosing a Pod Pending Due to nodeSelector

### 9.1. Evidence-Based Investigation Flow

~~~mermaid
flowchart TD
    A["Pod Pending"] --> B{"Does Pod have spec.nodeName?"}
    B -->|Yes| C["Investigate kubelet, image, CNI, CSI/volume, init"]
    B -->|No| D["Read PodScheduled condition + FailedScheduling Events"]
    D --> E{"No nodes match nodeSelector?"}
    E -->|Yes| F["Compare template selector with Node labels + owner"]
    F --> G["Fix label in node pool source OR update template via process"]
    E -->|No| H{"Nodes match, but other scheduling reasons remain?"}
    H -->|Yes| I["Requests, taints/tolerations, affinity, PVC topology, quota"]
    H -->|Unclear| J["Check generation, scheduling gates, scheduler profile/events"]
    G --> K["Wait for controller/scheduler convergence, verify Pod NODE and Ready"]
    I --> K
    J --> K
~~~

**Do not start by deleting the Pod.** If the Deployment template still requests a label missing from Nodes, the replacement Pod will just go Pending again.

### 9.2. Step 1 — Confirm the Pod Is Truly Unscheduled

~~~bash
kubectl config current-context
kubectl -n sched-lab get pods -o wide
kubectl -n sched-lab describe pod POD_NAME
kubectl -n sched-lab get pod POD_NAME -o yaml
~~~

Look inside `status.conditions[]`:

~~~yaml
# Illustrative status snippet, not a manifest to apply.
status:
  phase: Pending
  conditions:
    - type: PodScheduled
      status: "False"
      reason: Unschedulable
      message: "0/3 nodes are available: 3 node(s) didn't match Pod's node affinity/selector"
~~~

**Do not treat the exact message string above as fixed.** Different scheduler versions, plugin configurations, and node counts produce different wording; focus on the `node affinity/selector` cause category.

If `spec.nodeName` is already populated, the Pod is bound and you must investigate runtime; an `ImagePullBackOff` error cannot be cured by changing node labels while the container is pulling on the assigned node.

### 9.3. Step 2 — Inspect nodeSelector and Other Hard Constraints

~~~bash
kubectl -n sched-lab get pod POD_NAME -o yaml
kubectl -n sched-lab get deployment selector-demo -o yaml

# Check labels and taints on suspect nodes.
kubectl get nodes -L training.example.com/pool,kubernetes.io/os
kubectl describe node NODE_NAME
~~~

In the Pod spec, review:

~~~text
spec.nodeSelector
spec.affinity.nodeAffinity
spec.affinity.podAffinity / podAntiAffinity
spec.tolerations
spec.topologySpreadConstraints
spec.schedulerName
spec.schedulingGates
spec.volumes / PVC references
spec.containers[].resources.requests
~~~

Do not inspect only the latest Deployment template: if a Pod belongs to an older ReplicaSet mid-rollout, the **live Pod spec** may differ from the current template. Record Pod UID, `ownerReferences`, and creation timestamp if needed.

### 9.4. Step 3 — Separate FailedScheduling Reasons

**Simulated** message example:

~~~text
0/6 nodes are available:
  2 node(s) didn't match Pod's node affinity/selector,
  2 Insufficient cpu,
  2 node(s) had untolerated taint.
~~~

Analysis:

| Eliminated Group | Meaning | Reasonable Fix Direction |
| --- | --- | --- |
| Affinity/selector mismatch | Node labels or Pod expression do not match | Verify key/value spelling, label management source, pool selection policy |
| `Insufficient cpu/memory` | Pod requests exceed remaining scheduler headroom on nodes | Check allocatable/requests, node capacity, scale node pool |
| Untolerated taint | Pod lacks a matching toleration for a mandatory taint | Confirm whether the Pod is allowed on that pool/node before adding a toleration |
| Volume node affinity conflict | PV/CSI topology conflicts with candidate nodes | Inspect PVC/PV/StorageClass/zone; never delete PVCs recklessly |
| Pod affinity/anti-affinity | Inter-Pod placement requirement not satisfied | Check referenced Pod labels and topology domains |
| Scheduling gates | Pod is held back from normal scheduling | Inspect `spec.schedulingGates` and the gate-owning controller |

**Regarding preemption:** evicting lower-priority Pods can free CPU/RAM in applicable cases, yet it **cannot turn an unlabeled node into a node matching `nodeSelector`**. Do not raise `PriorityClass` or force preemption to work around a selector mismatch.

### 9.5. Step 4 — Check Node Labels and New Node Provisioning Capability

~~~bash
kubectl get nodes -l training.example.com/pool=app-lab -o wide
kubectl get nodes -L training.example.com/pool,kubernetes.io/os,kubernetes.io/arch
kubectl get nodes --show-labels
~~~

For clusters with an autoscaler:

- Does the node group/NodePool declare the new label?
- Do recently scaled-out nodes carry the same labels as existing nodes?
- Is scale-up blocked by quotas, instance availability, or node group max size?
- Is the Pod requesting too much CPU/RAM or a volume/zone unavailable in that pool?

Avoid "fixing" the problem by slapping the label onto any node with spare CPU, as that can break OS, hardware, security, or workload placement policies.

### 9.6. Step 5 — Verify Results After Remediation

~~~bash
kubectl -n sched-lab get pods -l app=selector-demo -o wide
kubectl -n sched-lab describe deployment selector-demo
kubectl -n sched-lab rollout status deployment/selector-demo --timeout=180s
kubectl get nodes -l training.example.com/pool=app-lab -o wide
~~~

Verify **two independent conditions**:

1. New Pods are bound to nodes that actually satisfy the selector and policies.
2. Containers and the application are Ready/Available without runtime errors.

**A successful `rollout status`** does not automatically prove node fault tolerance, configuration accuracy, or application SLOs; also monitor request error rates, latency, and replica distribution.

## 10. Common Failure Scenarios

| Symptom | Suggested Cause | Check Before Making Changes |
| --- | --- | --- |
| `0/3 nodes didn't match selector` | Typo in key/value or node pool is unlabeled | Compare Pod `spec.nodeSelector` with Node `metadata.labels` |
| Pod Pending even though a node has the label | Insufficient resources, taint, affinity, PVC constraint | Full `describe pod` and Events |
| Deployment `0/2 Ready` after selector change | New ReplicaSet targets a pool lacking nodes/capacity | `get rs/pods`, rollout conditions, node labels |
| Both Pods on the same node despite `replicas=2` | `nodeSelector` only filters the pool, does not spread | `get pods -o wide`, topology spread/anti-affinity |
| Node lost label yet Pod stays Running | Constraint applies at scheduling time | Pod UID/node, label change history; not a bug |
| Newly scaled-out node lacks the label | Node group template/provisioner missing the label | Inspect node pool definition source |
| Pod hits `ImagePullBackOff` on matching node | Registry, image architecture, or credentials | Image, Events, `kubernetes.io/arch`, registry |
| Node pool has `NoSchedule` taint | Pod lacks toleration | Node taints, Pod tolerations, owner policy |
| Pod with PVC is Pending | PV/CSI/zone mismatch or unprovisioned | PVC/PV/StorageClass, volume binding mode |
| Pool has only one node, rollout stuck | Insufficient surge capacity or PDB/affinity conflict | Requests, strategy, capacity, topology |
| HPA scales Pods up but new Pods stay Pending | Node group capacity cannot scale for selector | HPA, Cluster Autoscaler, requests, node labels |
| `nodeSelector` has `kubernetes.io/arch=amd64` yet image fails | Mislabelled hardware or incompatible image architecture | Image manifest, actual node, runtime errors |
| Pod running on a node whose label no longer matches | Label changed **after** binding | Pod age/UID, Node label history, rollout |
| Unauthorized namespaces use a "dedicated" pool | Labels are not a security barrier; other Pods can match them | Admission/RBAC, taints, service accounts, policy |
| Manually removed label reappears on its own | Controller/GitOps/provider manages node metadata | Source of truth, node provisioning config |
| `kubectl label` says label already exists | Key already has a value and needs overwrite | Check original owner/value; do not blindly pass `--overwrite` |
| Pod targets a missing pool and autoscaler adds no nodes | Provisioner lacks a matching node template | NodePool/node group constraints, scale-up events |

### 10.1. Scenario A — Case Sensitivity Mismatch

Deployment requests:

~~~yaml
nodeSelector:
  training.example.com/pool: App-Lab
~~~

while the Node has:

~~~text
training.example.com/pool=app-lab
~~~

**No match.** Label keys and values are strictly case-sensitive; `App-Lab` differs from `app-lab`. Standardize naming and use `get nodes -L` to verify instead of guessing.

### 10.2. Scenario B — Selecting Linux AMD64 When the Pool Only Has ARM64

Pod requires:

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  kubernetes.io/arch: amd64
  training.example.com/pool: app-lab
~~~

The node pool runs `linux/arm64`. No candidates match. Options include:

- Build and publish a **multi-architecture** image and update constraints accordingly.
- Add AMD64 nodes in an authorized node pool.
- Move the workload to a node group compatible with its ABI/SDK.

**Never change an ARM64 system label to AMD64** to trick the scheduler; hardware does not change with a label.

### 10.3. Scenario C — Only One Matching Node Exists, and It Is Full

In a three-node cluster, only `worker-a` has `pool=app-lab`, and its allocatable request budget is nearly full. A new Pod stays Pending with `Insufficient cpu`. Adding `pool=app-lab` to a dedicated database node just to create room breaks resource isolation.

The right path is reviewing **node pool policy**, scaling out nodes within the same pool/configuration, right-sizing requests with evidence, or revising capacity plans.

### 10.4. Scenario D — "I Added the Label, Yet the Pod Is Still Pending"

After adding the label:

~~~bash
kubectl get nodes -l training.example.com/pool=app-lab
kubectl -n sched-lab describe pod POD_NAME
~~~

If the message shifts from `node affinity/selector` to `untolerated taint`, **one constraint was resolved, revealing another**. Do not keep adding labels; inspect the taint and whether the workload is authorized for that pool.

### 10.5. Scenario E — Removing a Label Does Not Move Pods Off Old Nodes

A team wants to migrate an API from an old node pool to a new one and only removes the label on the old nodes. Old Pods keep running because label removal does not trigger eviction. To migrate cleanly, the team needs to:

1. Ensure the new node pool is ready with sufficient capacity.
2. Update **`nodeSelector` in the Pod template** inside the GitOps/Deployment source to point to the new pool.
3. Monitor RollingUpdate, readiness, Service endpoints, and serving versions.
4. Handle graceful shutdown and PodDisruptionBudgets appropriately.
5. Remove the old pool label only after dependent workloads have migrated.

**Do not delete all production Pods simultaneously** to force a "reschedule"; replacement Pods could fail to schedule and cause downtime.

### 10.6. Scenario F — A New Pod Scheduled Onto an Unexpected Node

If a new Pod scheduled onto a node you believe does not match the selector, verify:

- Which ReplicaSet/template owns the Pod, and does it have the expected `nodeSelector`?
- What were the node labels at **scheduling time**; did labels change afterward?
- Was `spec.nodeName` or a custom scheduler used?
- Are you looking at the wrong Pod, namespace, or context?
- Are cluster node labels managed or overwritten automatically?

**Do not conclude the scheduler has a bug from a current snapshot of node labels** without comparing Pod creation timestamps and metadata change history.

## 11. Using nodeSelector in Production Design

### 11.1. Design Labels Around Capability Pools, Not Pod Names

Good design:

~~~text
scheduling.example.com/pool=general
scheduling.example.com/pool=memory-optimized
scheduling.example.com/pool=accelerated
~~~

Avoid creating labels like:

~~~text
node-for-orders-pod-7=true
node-for-release-2026-11-29=true
~~~

Labels tied closely to individual instances or releases undermine self-healing and autoscaling. Node pools are long-lived operational tiers; Pods and Deployments change across releases.

### 11.2. Constrain Label Values With a Taxonomy

Sample governance table:

| Key | Allowed Values | Owner | Meaning |
| --- | --- | --- | --- |
| `scheduling.example.com/pool` | `general`, `batch`, `gpu` | Platform team | Provisioned resource pool |
| `scheduling.example.com/storage-class` | `local-ssd`, `network` | Storage team | Verified node/storage design capability |
| `scheduling.example.com/lifecycle` | `on-demand`, `spot` | Infra team | Node preemption/reclaim risk |
| `scheduling.example.com/compliance` | `restricted`, `general` | Security + platform | Use only when labels come from trusted sources with additional policy |

In production, use your organization's real domain prefix and policy versioning; this table is only a **sample taxonomy**.

### 11.3. Taints for Dedicated Pools

If the `gpu` pool must exclude regular apps:

1. Label `scheduling.example.com/pool=gpu` so GPU workloads **target the right nodes**.
2. Taint `dedicated=gpu:NoSchedule` so regular Pods **do not land there** without a toleration.
3. RBAC/admission controls **who may declare the toleration or use the pool**.
4. Resource quotas, RuntimeClass/driver checks, and monitoring are operated separately.

Taints/tolerations + labels assist scheduling isolation, yet **they do not turn a node into a complete security sandbox**.

### 11.4. Node Labels and Supply-Chain Security

A `nodeSelector` can steer workloads with crypto/compliance requirements toward a verified set of nodes. However:

- A label alone does not prove the node runs verified hardware/firmware or meets standards.
- A compromised kubelet/node can undermine metadata trust if admission/authorizers are insufficient.
- Verify label provenance, restrict node-edit permissions, enforce `NodeRestriction`, and apply attestation policies when assurance requirements are high.
- Do not log internal identifiers or sensitive data inside labels or annotations.

Node placement is **one component** of a security posture, not sole compliance proof.

### 11.5. Planning Node Label Changes in Multi-Workload Environments

Before the change:

- Inventory Deployments, StatefulSets, DaemonSets, and Jobs whose `nodeSelector` or affinity depends on that key.
- Inspect current Pod counts on the nodes and request/limit utilization.
- Check autoscalers, taints, provider-managed labels, and topology/volume constraints.
- Predict **new Pending Pods** if the key/value changes.
- Verify the change window, owner, approver, and rollback plan.

During the change:

- Roll out on a **small, controlled node/pool batch** where appropriate.
- Watch Node labels, Pending Pods, `FailedScheduling`, and workload Available/Ready status.
- Avoid deleting/evicting running Pods without a capacity plan.

After the change:

- Verify newly scaled-out nodes receive the right labels.
- Check rollouts on workloads using related Pod templates.
- Monitor Service error rates, latency, Pod scheduling latency, and capacity.
- Update inventories, runbooks, and ownership diagrams; roll back if anomalies appear.

## 12. Case Study: Migrating an HTTP API From a General Pool to a High-Performance Pool

An API `orders-api` currently runs three replicas in the `general` pool. The team wants to move it to the `performance` node pool to lower request latency. Both pools are in the same cluster, with HPA and a Service serving traffic.

### 12.1. An Approach That Looks Right Yet Fails

The team **removes** `pool=general` from old nodes and **adds** `pool=performance` on some new nodes, while leaving `nodeSelector: general` unchanged in the Deployment template.

Likely consequences:

- The three old Pods keep running on the unlabeled nodes.
- When an old Pod is deleted or scaled, new Pods still require `general` and stay Pending.
- HPA scaling up replicas does not help because new Pods still carry the old selector.
- The Service can lose backends as old Pods disappear, even though `performance` nodes sit idle.

**Root error:** the team changed **Node labels** without updating the **desired state of the Pod template**.

### 12.2. A Controlled Migration Process

1. Verify the `performance` pool has the required labels, image architecture, taints, request capacity, and volume/network access.
2. Review Deployment strategy (`maxSurge`/`maxUnavailable`), readiness/startup probes, warm-up time, Pod topology, and SLOs.
3. In the source of truth, update `spec.template.spec.nodeSelector` to `pool=performance` using the actual prefix.
4. Roll out via canary/rolling update when authorized, watching new Pods bind to the right nodes, become Ready/Available, and serve cleanly.
5. Monitor HPA and Cluster Autoscaler, adding capacity if new Pods go Pending due to requests.
6. Only after the workload has migrated successfully should you modify labels or decommission the old node pool per runbook.

### 12.3. Sample Pod Template Snippet

~~~yaml
# Snippet inside Deployment.spec.template.spec only
nodeSelector:
  scheduling.example.com/pool: performance
containers:
  - name: api
    image: example.invalid/orders-api:v2
    resources:
      requests:
        cpu: 250m
        memory: 256Mi
~~~

Image `example.invalid/orders-api:v2` is **not a real image**; do not apply directly. The task is **updating the selector alongside a capacity plan**, not blindly increasing replicas or pinning Pods to one fixed node.

### 12.4. Post-Rollout Verification

~~~bash
# Sample inspection commands; substitute authorized namespaces/names.
kubectl -n demo get deployment orders-api -o yaml
kubectl -n demo get pods -l app=orders-api -o wide
kubectl -n demo describe deployment orders-api
kubectl get nodes -L scheduling.example.com/pool
~~~

Success criteria must include:

- New Pods belong to the right template/revision.
- Each Pod's `spec.nodeName` points to a node verified to belong to `performance`.
- Ready/Available Pod count meets targets.
- Service/backends are healthy; HTTP error rates and latency meet expectations.
- The node pool can scale out when HPA increases replicas.
- A rollback plan exists if the `performance` pool lacks capacity.

## 13. Common Misconceptions to Correct

**"`nodeSelector` directly launches Pods onto a node."** No. It **filters** eligible nodes; the scheduler and kubelet still handle all remaining steps.

**"Every node matching the selector runs at most one Pod of a Deployment."** No. Multiple Pods can run on the same node; use DaemonSet when you want one Pod per node.

**"Two keys in `nodeSelector` use OR logic."** No. They use **AND**; every key–value pair must match.

**"If a node has the right label, the Pod is guaranteed to run."** No. Taints, requests, volumes, admission, and runtime can still block it.

**"Removing a label from a node automatically moves old Pods elsewhere."** No. Already-scheduled Pods generally keep running; new Pods are affected.

**"Editing `nodeSelector` on a running Pod reschedules it."** No. Manage Pod templates/controllers and new Pod lifecycles instead.

**"Changing a node label to `amd64` turns an `arm64` machine into `amd64`."** False. Metadata does not alter CPU architecture.

**"If `nodeSelector` and node affinity are both set, the latter overrides the former."** No. Hard constraints combine; both must be satisfied.

**"A toleration forces a Pod to run on the tainted node."** No. A toleration merely permits passing a taint gate; use selectors/affinity to narrow placement.

**"Any node missing the label is broken."** No. Control-plane, Windows, or other pools may **intentionally** sit outside the target group.

**"Node labels are an infallible security boundary."** No. Trust depends on node-write permissions, authorizer/admission, and layered controls.

**"Cluster Autoscaler will always provision nodes matching a Pending Pod's label."** No. You need matching node group/NodePool templates and provisioning capacity.

**"A Running Pod means scheduling picked the right pool under current policy."** Not necessarily. Node labels might have changed after scheduling; compare timestamps, templates, and node state.

## 14. Self-Check Exercises

### Exercise 1 — AND or OR?

A Pod specifies:

~~~yaml
nodeSelector:
  kubernetes.io/os: linux
  training.example.com/pool: app-lab
~~~

Node A has only `os=linux`; Node B has only `pool=app-lab`; Node C has both. Which node matches?

**Answer Hint:** Only **Node C**. `nodeSelector` combines key–value pairs with **AND**.

### Exercise 2 — Missing Key

A node has `training.example.com/pool=app-lab` but lacks `kubernetes.io/arch`. A Pod requires both `pool=app-lab` and `arch=amd64`. Is the node eligible?

**Answer Hint:** **Does not match `nodeSelector`** because the required `kubernetes.io/arch` key is absent. Do not manually attach an architecture label without verifying hardware and management source.

### Exercise 3 — Where to Put the Selector?

In a Deployment, you place `nodeSelector` under `spec.selector.matchLabels` and add `training.example.com/pool=app-lab` there. Is that correct?

**Answer Hint:** Wrong target. `spec.selector.matchLabels` selects the Deployment's **Pods**; `nodeSelector` belongs at `spec.template.spec.nodeSelector`.

### Exercise 4 — One Node, Three Pods

A Deployment has `replicas: 3`, and only one node matches the selector with enough resources. Could all three Pods run on that node?

**Answer Hint:** **Yes.** `nodeSelector` does not enforce one Pod per node or spreading. Use topology spread or anti-affinity to distribute; use DaemonSet for per-node agents.

### Exercise 5 — Pending Yet Node Is Labeled

A Pod lacks `spec.nodeName`. Events say: `2 nodes match selector, 2 Insufficient cpu`. Should you label another node?

**Answer Hint:** Do not jump to that conclusion. The scheduler already found matching nodes, which lack request capacity. Inspect allocatable capacity, Pod requests, and node pool capacity/scale-out policy.

### Exercise 6 — Taint Blocks Pod

A node has label `pool=gpu` and taint `dedicated=gpu:NoSchedule`. A Pod has `nodeSelector: pool=gpu` without a toleration. Will it be scheduled?

**Answer Hint:** Normally **no**. The selector matches, but the taint is untolerated. Add the toleration only if the workload is authorized to use the GPU pool.

### Exercise 7 — Is Toleration Enough?

A Pod has toleration `dedicated=gpu:NoSchedule` but no `nodeSelector`/affinity. Will it definitely land on a GPU node?

**Answer Hint:** No. A toleration merely makes the tainted node a candidate if other conditions pass; the Pod can still land on regular nodes.

### Exercise 8 — Label Changed After Scheduling

Pod A is Ready on a node with `pool=app-lab`. An admin removes the label. Is Pod A immediately evicted?

**Answer Hint:** **No.** Labels/`nodeSelector` are scheduling-time constraints; existing Pods normally keep running. **New** Pods requiring that selector will not pick that node once the label is gone.

### Exercise 9 — HPA Scales Up but Pods Stay Pending

HPA scales a Deployment from 2 to 8 replicas. The pool matching `nodeSelector` has capacity for only 3 replicas; the rest remain Pending. What should you inspect?

**Answer Hint:** Resource requests, node pool templates, Cluster Autoscaler/node provisioning, taints, and quotas. HPA does not change Pod selectors or guarantee new nodes are provisioned with the right labels.

### Exercise 10 — New Nodes Lack the Label

The team manually labeled three existing nodes; the node autoscaler added two new nodes without the label. Why don't Pods schedule onto the new nodes?

**Answer Hint:** The label was not configured in the provisioning source for new nodes. Manage labels in the NodePool/node group/IaC rather than patching live nodes manually.

### Exercise 11 — Using Affinity for OR Logic

You want a Pod to land on a node with `pool=app-lab` **or** `pool=batch-lab`. Can a single key in `nodeSelector` express this?

**Answer Hint:** No. Use `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` with `operator: In` and values `[app-lab, batch-lab]` or appropriate terms.

### Exercise 12 — Selector With a PVC

A Pod requests `zone-b` via `nodeSelector`, while its PVC is bound to a PV usable only in `zone-a`. Can raising CPU limits fix this?

**Answer Hint:** No. This is a **topology/scheduling-storage** conflict. Check PV node affinity, StorageClass, binding mode, and compatible node/volume placement; never delete a PVC without understanding its data.

### Exercise 13 — Labeling a Production Node

You have `kubectl label node` access, and `scheduling.example.com/pool` on a production node currently has value `database`. Should you pass `--overwrite` to change it to `app` to test a Deployment?

**Answer Hint:** No. The label is likely managed by the platform team and relied upon by other workloads. Use proper ownership/change requests, blast-radius evaluation, and a dedicated lab node.

### Exercise 14 — Compliance Workload

A Pod specifies `nodeSelector: compliance=restricted`. Is that alone enough to guarantee sensitive data runs only on compliant nodes?

**Answer Hint:** No. You must verify label provenance, `NodeRestriction`/authorizer, admission/RBAC, runtime/hardware policies, and appropriate data controls.

### Exercise 15 — Distinguishing Two Pending States

Pod X: `Pending` and `NODE=<none>`, Event `FailedScheduling`. Pod Y: `Pending` with a node assigned, Event `FailedMount`. Do you handle them the same way?

**Answer Hint:** No. For Pod X, inspect scheduling constraints; Pod Y is already scheduled and requires volume/CSI/kubelet debugging. Changing Y's `nodeSelector` likely won't help.

### Exercise 16 — Migrating Pools Properly

A Deployment runs in pool `general` and needs to move to `performance`. Is removing the `general` label from old nodes sufficient?

**Answer Hint:** No. Old Pods do not relocate automatically, and new Pods will still request `general`. Prepare the new pool, update **`nodeSelector` in the Pod template** at the source of truth, roll out, verify readiness/traffic, and only then clean up old labels.

## 15. Operational Checklists and Summary

### 15.1. Checklist Before Adding `nodeSelector`

- [ ] Identified **why the workload needs this node/pool type**: OS, architecture, accelerator, capacity, topology, or compliance.
- [ ] Verified label key/value format and ownership; avoided system prefixes for self-managed labels.
- [ ] Inspected actual labels using `kubectl get nodes -L` or `--show-labels`.
- [ ] Confirmed how many nodes satisfy both the selector **and request capacity**.
- [ ] Accounted for active taints/tolerations, affinity, PV topology, and admission policies.
- [ ] For Deployments, placed `nodeSelector` under `spec.template.spec`, without confusing it with Pod/Service selectors.
- [ ] Accounted for replica count, rollout surge, failure domains, and node pool autoscaling.
- [ ] Confirmed node pool templates/IaC assign **the same labels to newly created nodes**.
- [ ] Avoided relying on unverified labels as a sole security boundary.

### 15.2. Checklist Before Modifying Node Labels

- [ ] Confirmed right context/cluster; Nodes are **cluster-scoped** resources.
- [ ] Have authorization and approval, and know the owner of existing labels.
- [ ] Inventoried workloads whose `nodeSelector` or affinity depends on the key/value changing.
- [ ] Recorded original labels, node taints/conditions, and currently running Pods.
- [ ] Avoided `--overwrite` or removing system labels without a runbook.
- [ ] Prepared a label rollback plan and assessed which **new** Pods will go Pending if the label disappears.
- [ ] Have metrics tracking scheduling latency, Pending Pods, Ready replicas, and node pool capacity.
- [ ] Updated labels in the **source of truth** so changes survive node replacement.

### 15.3. Checklist When a Pod Is Pending

- [ ] Checked `spec.nodeName` and `PodScheduled`: is the Pod bound yet?
- [ ] Read `kubectl describe pod` and `FailedScheduling` Events rather than guessing from `STATUS` alone.
- [ ] Compared `spec.nodeSelector` against current node labels, checking case sensitivity.
- [ ] Checked hard node affinity, taints/tolerations, requests, Pod affinity, and volume topology.
- [ ] Verified whether the node pool has eligible capacity or can be scaled by the autoscaler.
- [ ] Fixed the **true root cause** rather than deleting Pods or randomly labeling arbitrary nodes.
- [ ] Verified after remediation that the selected node, Pod Ready/Available status, and application behavior are healthy.

### 15.4. Quick Reference Table

| Component | One-Sentence Summary |
| --- | --- |
| **Node label** | `key=value` metadata describing or classifying nodes; requires ownership and a trusted source |
| **`nodeSelector`** | **AND** map of mandatory key–value pairs checked when the scheduler picks a node |
| **Node affinity** | More flexible node selection expressions: **required** or **preferred** |
| **Taints/tolerations** | Mechanism blocking or permitting Pods on nodes according to taint effects |
| **`spec.nodeName`** | Pins a specific node directly; usually unsuitable for self-healing managed workloads |
| **Changing a Node label** | Affects **scheduling of new Pods**; does not relocate already-running Pods |
| **Changing Pod template selector** | Changes requirements for **new Pods**; in Deployments, usually triggers a rollout |
| **Pending Pod** | Must distinguish unscheduled Pods from bound Pods waiting on containers/volumes |

**Conclusion:** `nodeSelector` is powerful because it is **simple and mandatory**: the scheduler considers a Pod only on nodes carrying all matching labels. However, it solves **only one piece of scheduling**—it does not create capacity, bypass taints, guarantee Pod readiness, or relocate running Pods when labels change. Controlled node labeling means defining ownership, standardizing keys/values, restricting node-edit rights, keeping node pool templates aligned with autoscalers, and verifying real outcomes via **`PodScheduled`, `nodeName`, Events, Pod readiness, and application health**. Combined properly with Deployments/StatefulSets, Services, networking, storage, RBAC, and autoscaling, it helps Kubernetes clusters converge safely toward desired state.
