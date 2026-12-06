# Selecting Nodes with Labels, Affinity, and Tolerations

> **Chapter: DaemonSet.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: understanding Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and safe operational principles. The focus here is determining **which nodes are eligible to run a DaemonSet Pod** using node labels, `nodeSelector`, `nodeAffinity`, and `tolerations`.

## Learning Objectives

After this lesson, you can:

1. Explain why a DaemonSet maintains Pods **per eligible node**, rather than declaring a fixed replica count like a Deployment.
2. Use node labels and `nodeSelector` to select the set of nodes running a DaemonSet.
3. Write `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` with `matchExpressions`, distinguishing **required** from **preferred** rules.
4. Distinguish **taints on a node** from **tolerations on a Pod**; understand the effects of `NoSchedule`, `PreferNoSchedule`, and `NoExecute`.
5. Analyze how Kubernetes combines `nodeSelector`, node affinity, taints/tolerations, and other constraints when placing Pods.
6. Create a safe hands-on DaemonSet, inspect `DESIRED/CURRENT/READY`, and diagnose nodes missing expected Pods.

## 1. How Does a DaemonSet Select Nodes?

A **DaemonSet** is a Kubernetes controller that ensures **each eligible node** has a corresponding DaemonSet Pod, subject to actual scheduling state. For example, a log-collecting agent may need to run on every Linux worker node, while a GPU agent only needs to run on nodes with GPU hardware.

Unlike a Deployment:

| Characteristic | Deployment | DaemonSet |
|---|---|---|
| Count target | Typically based on `spec.replicas` or HPA. | Derived from the **set of eligible nodes**, without `spec.replicas`. |
| Pod distribution | The scheduler may place multiple replicas on one node. | The controller aims for **one DaemonSet Pod per eligible node**. |
| New node joins | Does not automatically create additional replicas. | The DaemonSet evaluates the new node and creates a Pod if eligible. |
| Node leaves scope | Deployment replicas may be scheduled on other nodes. | The DaemonSet reconciles and removes Pods that are no longer eligible per controller rules. |
| Examples | Web APIs, queue workers. | Log collectors, node exporters, CNI/CSI node agents. |

**“Every node” does not mean every node in the cluster unconditionally.** The DaemonSet checks labels, affinity, and corresponding constraints to determine the appropriate node set. Taints/tolerations, node runnability, resource requirements, and admission/scheduling mechanisms also determine whether a Pod can actually run.

```mermaid
flowchart TD
    DS["DaemonSet: per-node agent"] --> N["List nodes in cluster"]
    N --> L{"Node satisfies nodeSelector and required affinity?"}
    L -->|No| X["Do not create Pod for that node"]
    L -->|Yes| T{"Taints tolerated?"}
    T -->|No| X2["Node not yet suitable for Pod under those constraints"]
    T -->|Yes| E["Node is in eligible set"]
    E --> S["Controller creates Pod targeting specific node"]
    S --> K["Scheduler / kubelet / runtime process Pod"]
    K --> R{"Pod running and Ready?"}
    R -->|Yes| OK["One DaemonSet Pod ready on node"]
    R -->|No| P["Check capacity, image, policy, probes, and events"]
```

The diagram illustrates the general logical flow; the actual mechanism involves multiple reconciliation loops and can be asynchronous. **An eligible node does not guarantee the Pod on that node is Ready.**

## 2. Understanding the Three Components: Label, Affinity, and Toleration

Before writing YAML, distinguish **node attributes**, **Pod preferences/requirements**, and **node barriers**:

| Mechanism | Where Placed? | Question It Answers | Required / Preferred |
|---|---|---|---|
| **Node label** | `Node.metadata.labels` | Which group does the node belong to? OS, pool, zone, role? | Labels alone neither allow nor forbid Pods. |
| **nodeSelector** | `PodSpec.nodeSelector` | Should the Pod only run on nodes with **these exact labels**? | **Required** filter; key/value pairs joined by AND. |
| **Required node affinity** | `PodSpec.affinity.nodeAffinity` | Select nodes via more complex label/field conditions? | **Required** filter. |
| **nodeAffinity.preferred...** | `PodSpec.affinity.nodeAffinity` | Which nodes to prefer if choices exist? | **Soft** constraint during scoring. |
| **Node taint** | `Node.spec.taints` | Does the node require Pods to accept a condition to be placed/remain? | Depends on the taint effect. |
| **Pod toleration** | `PodSpec.tolerations` | Does the Pod accept the matching taint? | **Allows bypassing a taint barrier**; does not actively attract Pods to that node. |

A short rule of thumb:

> **Labels/affinity say “Which nodes do I want”; taints/tolerations say “Which Pods does this node allow”.**

These inspection layers apply **simultaneously**, not as substitutes for one another. A Pod with a toleration for GPU nodes still has no reason to choose GPU nodes if it lacks a `nodeSelector`/`required nodeAffinity`; conversely, a Pod selecting GPU nodes by label still may not run there if the node has a taint the Pod does not tolerate.

## 3. Node Labels and Selection with `nodeSelector`

### 3.1 Inspecting Node Labels Before Selecting

Kubernetes commonly attaches node labels such as:

- `kubernetes.io/os=linux` or `kubernetes.io/os=windows`;
- `kubernetes.io/arch=amd64`, `arm64`, etc.;
- `topology.kubernetes.io/zone` and `topology.kubernetes.io/region` when provided by the environment;
- labels defined by the platform/admin team, such as `lab.example.com/pool=telemetry`.

Specific labels **vary by cluster and provider**. Do not rely on node names or assume every node has a zone label.

```bash
# Read-only, verify context first:
kubectl config current-context
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os,lab.example.com/pool -o wide
kubectl describe node <node-name>
```

Example in a lab cluster with preconfigured labels:

```text
NAME           OS      POOL
lab-worker-a   linux   telemetry
lab-worker-b   linux   telemetry
lab-worker-c   linux   frontend
lab-worker-d   windows telemetry
```

`POOL` in the table is an **illustrative column for the label** `lab.example.com/pool`, not a standard field named `POOL`.

### 3.2 Simple Selection with nodeSelector

Placed in `spec.template.spec` of the DaemonSet:

```yaml
nodeSelector:
  lab.example.com/pool: telemetry
```

This selector requires the node to have the **exact** label `lab.example.com/pool=telemetry`. If you add another pair:

```yaml
nodeSelector:
  lab.example.com/pool: telemetry
  kubernetes.io/os: linux
```

then the node must match **both** conditions. You cannot use `nodeSelector` to express “telemetry **or** observability” on the same key; it only supports exact key/value pairs. For lists of values or more complex logic, use `nodeAffinity`.

**Note on scope:** node labels are **cluster-scoped**, whereas a DaemonSet is **namespaced**. A DaemonSet's namespace does not turn node labels into namespace labels and does not automatically restrict Pods to a node pool. Each Deployment/DaemonSet also needs its own selector to match Pods, which is different from `nodeSelector` selecting **Nodes**.

### 3.3 Labeling Nodes in a Lab Environment

The following commands **modify node metadata in the cluster** and require appropriate permissions. Run them only on lab nodes you administer, after confirming the label is not already used by the system or another team:

```bash
kubectl label node <lab-node-a> lab.example.com/pool=telemetry
kubectl label node <lab-node-b> lab.example.com/pool=telemetry
kubectl get nodes -l lab.example.com/pool=telemetry
```

Do not use `--overwrite` carelessly: changing labels currently used by the scheduler, autoscaler, or other workloads can alter where applications run. Likewise, deleting a label on a node should not be used as a “safe off switch” without knowing which DaemonSets/Deployments depend on it.

### 3.4 Security-Sensitive Labels Need a Trusted Source

Do not treat every node label as a trustworthy assertion of compliance. In some configurations, kubelet/nodes can modify labels they are permitted to manage. If node isolation relies on labels, the platform must consider **Node authorizer**, **NodeRestriction admission**, and protected label prefixes, as well as controlling who may attach labels/taints. The `lab.example.com/pool` label in this lesson is only **lab metadata**, not a compliance attestation or security boundary.

## 4. Node Affinity: Complex Conditions and Preferences

Node affinity belongs under `affinity.nodeAffinity` in the Pod template. It is more expressive than `nodeSelector` for label sets, yet remains only **one of the scheduling conditions**.

### 4.1 Required Node Affinity: Mandatory Conditions

Example selecting only **Linux nodes** in the telemetry pool:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/os
              operator: In
              values:
                - linux
            - key: lab.example.com/pool
              operator: In
              values:
                - telemetry
```

Within **one** `nodeSelectorTerm`, `matchExpressions` are joined by **AND**. If there are **multiple** `nodeSelectorTerms`, the terms are joined by **OR**. Thus you can write “Linux in telemetry pool **or** Linux in audit pool” as follows:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: [telemetry]
        - key: kubernetes.io/os
          operator: In
          values: [linux]
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: [audit]
        - key: kubernetes.io/os
          operator: In
          values: [linux]
```

In practice, you can combine both pools using `In: [telemetry, audit]`. The two-term example illustrates the OR rule. If **both `nodeSelector` and required nodeAffinity** are configured, a node must satisfy **nodeSelector AND required affinity**.

Common `matchExpressions` operators:

| Operator | Meaning |
|---|---|
| `In` | Key exists and value is in the list. |
| `NotIn` | Key does not exist **or** value is not in the list. |
| `Exists` | Key exists; `values` not required. |
| `DoesNotExist` | Key does not exist; `values` not required. |
| `Gt`, `Lt` | Compares label values interpreted as integers; ensure valid label data. |

**Misconfiguring AND/OR rules** can cause a DaemonSet to select unintended nodes or no nodes at all. Specifying an empty `nodeSelectorTerms: []` in required affinity does not mean “select all nodes”; it can create a condition that **matches no nodes**.

### 4.2 Preferred Node Affinity: Only a Preference

Syntax example preferring nodes labeled `lab.example.com/hardware=fast`:

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: lab.example.com/hardware
              operator: In
              values: [fast]
```

`weight` ranges from `1` to `100`. The scheduler can use preferences when **scoring eligible nodes**. However, for a DaemonSet, the controller already targets **each eligible node** to create a Pod; therefore, preferred affinity is **not the right tool to reduce how many nodes a DaemonSet runs on**. If you only want a DaemonSet on a specific group of nodes, use `nodeSelector` or `requiredDuringSchedulingIgnoredDuringExecution`.

Specifically, do not assume “prefer zone A” will make a DaemonSet run only in zone A. It still aims for one Pod on **every eligible node** unless another mandatory filter exists.

### 4.3 Meaning of `IgnoredDuringExecution`

`requiredDuringSchedulingIgnoredDuringExecution` means the rule is evaluated when determining/scheduling the Pod; the scheduler alone does not immediately evict an already-running Pod just because node labels change later. However, the **DaemonSet controller continuously reconciles the set of eligible nodes** and can delete/adjust Pods when a node no longer matches the DaemonSet's selector/affinity.

Therefore, never assume a Pod will remain forever on a node whose labels changed. When changing node labels, observe **DaemonSet desiredNumberScheduled, numberMisscheduled, Pod lifecycle**, and actual cluster behavior.

## 5. Taints and Tolerations: Nodes Actively Restricting Workloads

A **taint** belongs to `Node.spec.taints` and expresses a condition a Pod must accept. For example:

```text
lab.example.com/reserved=telemetry:NoSchedule
```

The structure is **`key=value:effect`**. A node with this taint rejects new Pods **lacking a matching toleration**; it does not attract Pods that have the toleration.

### 5.1 Three Main Effects

| Effect | For Pods Not Tolerating the Taint | Operational Meaning |
|---|---|---|
| `NoSchedule` | Scheduler does not place new Pods on the node. | Protects nodes reserved for a specific workload group. |
| `PreferNoSchedule` | Scheduler **tries to avoid** the node, but not a strict prohibition. | Soft preference; may still use the node if eligible nodes are scarce. |
| `NoExecute` | Untolerated Pods should not be placed on the node and running Pods can be **evicted** if untolerated. | Affects both placement and existing Pods. |

Do not equate `NoSchedule` with a firewall or node access control. Taints are a scheduling/eviction mechanism, **not network control, RBAC, or a standalone security boundary**.

### 5.2 Matching Toleration in the Pod Template

```yaml
tolerations:
  - key: lab.example.com/reserved
    operator: Equal
    value: telemetry
    effect: NoSchedule
```

This toleration allows the Pod to accept the taint `lab.example.com/reserved=telemetry:NoSchedule`. It **does not** force the Pod to run on tainted nodes. If you want it to run only on telemetry-dedicated nodes, you must add **labels + nodeSelector/required affinity** as shown earlier.

Another form uses `operator: Exists`:

```yaml
tolerations:
  - key: lab.example.com/reserved
    operator: Exists
    effect: NoSchedule
```

This form tolerates any **value** for the same key/effect, making its scope broader than `Equal`. With `operator: Exists` and **no key**, a toleration can match every key for the chosen effect; this is a very broad configuration. Do not copy `operator: Exists` indiscriminately just to make a Pod run.

Omitting `effect` in a toleration allows matching **any effect** of a taint with the corresponding key/value. With `NoExecute`, `tolerationSeconds` can limit how long a Pod stays after the taint appears; tolerating `NoExecute` without a time limit generally tolerates matching taints **indefinitely**.

### 5.3 Which Tolerations Are Automatically Added to DaemonSets?

DaemonSet-created Pods receive **automatic tolerations** so agents can operate under special node states. In modern Kubernetes versions, common ones include:

| Node Taint | Effect | Typical DaemonSet Pod Behavior |
|---|---|---|
| `node.kubernetes.io/not-ready` | `NoExecute` | Automatically tolerated **indefinitely**. |
| `node.kubernetes.io/unreachable` | `NoExecute` | Automatically tolerated **indefinitely**. |
| `node.kubernetes.io/disk-pressure` | `NoSchedule` | Automatically tolerated. |
| `node.kubernetes.io/memory-pressure` | `NoSchedule` | Automatically tolerated. |
| `node.kubernetes.io/pid-pressure` | `NoSchedule` | Automatically tolerated. |
| `node.kubernetes.io/unschedulable` | `NoSchedule` | Automatically tolerated. |
| `node.kubernetes.io/network-unavailable` | `NoSchedule` | Automatically tolerated **when the DaemonSet Pod uses `hostNetwork: true`**. |

These tolerations exist because many DaemonSets are infrastructure agents such as log/network agents. That does **not** mean a Pod is guaranteed to run healthily when a node is under pressure, unreachable, or out of resources. Nor does a DaemonSet automatically tolerate **custom taints created by your organization**.

For example, control-plane nodes often carry `node-role.kubernetes.io/control-plane:NoSchedule` (older clusters may use `node-role.kubernetes.io/master:NoSchedule`). If you want a DaemonSet to run on the control plane, **evaluate whether it is truly needed** and define appropriate tolerations/permissions; do not add broad tolerations for all control-plane taints by default. Many managed clusters do not allow or expose control-plane nodes as regular worker nodes.

### 5.4 Why a Toleration Is Not Enough

Consider a node with:

```text
Labels: lab.example.com/pool=frontend, kubernetes.io/os=linux
Taint:  lab.example.com/reserved=telemetry:NoSchedule
```

A Pod with the toleration `lab.example.com/reserved=telemetry:NoSchedule` whose `nodeSelector` requires `lab.example.com/pool=telemetry` is **still ineligible** to run on this node. A toleration only clears **a taint barrier**; it does not override label filters.

Furthermore, if a node has **multiple taints**, every blocking taint must be tolerated according to its effect, or the Pod may still be blocked/evicted. Tolerating one key does not “grant a pass” for other taints.

## 6. Putting Node Selection Logic Together with a Concrete Example

Suppose a DaemonSet is declared with:

- `nodeSelector: lab.example.com/pool=telemetry`;
- required node affinity: `kubernetes.io/os In [linux]`;
- toleration: `lab.example.com/reserved=telemetry:NoSchedule`.

Evaluating nodes:

| Node | Labels | Relevant Taints | Conclusion |
|---|---|---|---|
| `lab-a` | `pool=telemetry`, `os=linux` | None. | **Eligible**, if other scheduling conditions allow. |
| `lab-b` | `pool=telemetry`, `os=linux` | `reserved=telemetry:NoSchedule` | **Eligible**, thanks to the matching toleration. |
| `lab-c` | `pool=frontend`, `os=linux` | None. | **Ineligible**, fails `nodeSelector`. |
| `lab-d` | `pool=telemetry`, `os=windows` | None. | **Ineligible**, fails required node affinity. |
| `lab-e` | `pool=telemetry`, `os=linux` | `lab.example.com/special=finance:NoSchedule` | **Ineligible**, lacks toleration for custom taint. |

In the table, `pool` abbreviates `lab.example.com/pool`; `os` abbreviates `kubernetes.io/os`; `reserved` abbreviates `lab.example.com/reserved`. This is **illustrative data**, not output from a real cluster.

Further analysis:

1. Putting the DaemonSet in a different namespace while keeping the same selector/affinity **does not change node eligibility**.
2. If a new node `lab-f` appears with Linux and telemetry labels, the DaemonSet can create a Pod for it **without manually increasing replicas**.
3. If `lab-a` loses the pool label, the DaemonSet can adjust/delete the Pod that no longer fits the node set; do not rely on `IgnoredDuringExecution` to skip DaemonSet reconciliation.
4. If `lab-b` runs low on resources, the Pod may still be `Pending` or `NotReady` even though label/taint conditions are satisfied.
5. If `lab-b` gains another untolerated `NoSchedule` taint, scheduling a new Pod onto this node may be blocked.

## 7. Complete, Non-Privileged DaemonSet Manifest Example

This example illustrates a lightweight log-printing agent on Linux nodes labeled `lab.example.com/pool=telemetry`. It **does not** read host logs, mount `hostPath`, use `hostNetwork`, or run privileged; thus it is better suited for a scheduling lab than copying a sensitive system agent.

Save the following as `node-observer.yaml`, adjusting namespace/labels for your lab if needed:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-observer
  namespace: telemetry-lab
  labels:
    app.kubernetes.io/name: node-observer
spec:
  selector:
    matchLabels:
      app: node-observer
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: node-observer
        app.kubernetes.io/name: node-observer
    spec:
      nodeSelector:
        lab.example.com/pool: telemetry
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: kubernetes.io/os
                    operator: In
                    values:
                      - linux
      tolerations:
        - key: lab.example.com/reserved
          operator: Equal
          value: telemetry
          effect: NoSchedule
      containers:
        - name: observer
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "node-observer heartbeat"
                sleep 30
              done
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
```

### 7.1 Reading Each Block in the Manifest

| Block | Purpose |
|---|---|
| `spec.selector.matchLabels.app: node-observer` | Selects **Pods** managed by the DaemonSet; must match `spec.template.metadata.labels`. |
| `spec.template.spec.nodeSelector` | Restricts nodes to the telemetry pool. |
| `requiredDuringSchedulingIgnoredDuringExecution` | Selects only nodes with the Linux OS label. |
| `tolerations` | Allows Pods past the custom taint `reserved=telemetry:NoSchedule` if present on the node. |
| `updateStrategy: RollingUpdate` | Controls DaemonSet Pod updates when the **Pod template** changes, not node filtering. |
| `resources.requests` | States CPU/memory budget so the scheduler can evaluate Pod placement. |
| `securityContext` | Restricts privileges in the demo container; does not replace cluster-wide policies. |

**Note:** Image `busybox:1.36` is an illustrative choice; image version, mirror/registry, CPU architecture, Pod Security Admission, signature policies, and runtime support must be verified in a real environment. Pods may fail to run if registries are blocked, the image is incompatible with node architecture, or cluster policy requires otherwise. In production, pin image digests and apply organization-standardized security policies.

There is no `spec.replicas` field in a DaemonSet. If only **two nodes** are eligible, the controller aims for two Pods; if **five nodes** are eligible, it aims for five Pods.

### 7.2 Cases Where This Manifest Cannot Be Used Directly

Real CNI, CSI, or host log-collection agents sometimes require `hostPath` mounts, the host network namespace, privileged service accounts, or kernel permissions. **Do not** arbitrarily add `privileged: true`, `hostPID`, or `hostPath: /` just to make a Pod run when hitting scheduling errors. Every permission must be evaluated against the use case, security policy, and agent documentation.

The demo manifest has no Service because its goal is merely observing Pods across nodes. If an agent exposes a scrape endpoint, you must design per-Pod/node discovery, Services, NetworkPolicies, and appropriate permissions; a DaemonSet does not provide a ClusterIP automatically.

## 8. Hands-On Lab on a Cluster

> `create`, `label`, `taint`, `apply`, and `delete` commands **write changes to the cluster**. Run them only in a lab with dedicated nodes, proper permissions, and authorization to make changes. In particular, tainting a node running other workloads can affect scheduling of new Pods.

### Step 1 — Check Context and Node Status (Read-Only)

```bash
kubectl config current-context
kubectl get nodes -L kubernetes.io/os,lab.example.com/pool -o wide
kubectl get namespaces
kubectl get namespace telemetry-lab
```

If the namespace does not exist and you are allowed to create it in the lab:

```bash
kubectl create namespace telemetry-lab
```

If you lack permission to create a namespace, use your assigned lab namespace and update the DaemonSet's `metadata.namespace` accordingly. A DaemonSet is **namespaced**, whereas a Node is cluster-scoped.

### Step 2 — Label Two Dedicated Lab Linux Nodes

Inspect `kubectl describe node <lab-node-a>` and `<lab-node-b>` first. Replace placeholders with **actual lab node names**; do not modify nodes serving production workloads:

```bash
kubectl label node <lab-node-a> lab.example.com/pool=telemetry
kubectl label node <lab-node-b> lab.example.com/pool=telemetry

kubectl get nodes -l lab.example.com/pool=telemetry -o wide
```

If a node already has this label, do not rewrite it. If the same key has a different value, do not use `--overwrite` without understanding the impact. If you lack `update nodes` permission, ask an administrator to set the labels or use pre-labeled lab nodes/pools.

### Step 3 — Test a Custom Taint on One Node (Optional)

Only if `<lab-node-b>` **does not have** a taint with the same key managed by another system and is dedicated to this exercise:

```bash
kubectl taint node <lab-node-b> lab.example.com/reserved=telemetry:NoSchedule
kubectl describe node <lab-node-b>
```

This taint will **block new Pods lacking a matching toleration** on node B. The example Pod has an `Equal` toleration for that exact key/value/effect, so regarding this specific taint it is permitted on the node; it must still satisfy `nodeSelector`, affinity, resources, and other conditions.

If you are not permitted to taint nodes, **skip this step**. You can still learn `nodeSelector`/affinity with the manifest. Do not test `NoExecute` on shared nodes to observe eviction, as it may affect existing Pods.

### Step 4 — Validate the Manifest Before Deploying

Save `node-observer.yaml` from Section 7, then check:

```bash
kubectl explain daemonset.spec.template.spec.nodeSelector
kubectl explain daemonset.spec.template.spec.affinity.nodeAffinity
kubectl explain daemonset.spec.template.spec.tolerations

kubectl apply --dry-run=client -f node-observer.yaml -o yaml
kubectl apply --dry-run=server -f node-observer.yaml
kubectl diff -f node-observer.yaml
```

Server-side dry-run requires the namespace to exist, connectivity to the API server, RBAC, and compatible webhooks. `kubectl diff` may return exit code `1` due to **expected differences**, not necessarily an error. A successful dry-run does not prove nodes have sufficient resources or that Pods will become Ready.

### Step 5 — Deploy and Observe Pods per Node

```bash
# Write command; run only after confirming the right lab cluster.
kubectl apply -f node-observer.yaml

# Observation commands:
kubectl get daemonsets -n telemetry-lab
kubectl describe daemonset node-observer -n telemetry-lab
kubectl get pods -n telemetry-lab -l app=node-observer -o wide
kubectl rollout status daemonset/node-observer -n telemetry-lab --timeout=120s
kubectl get events -n telemetry-lab --sort-by=.metadata.creationTimestamp
```

Common columns of `kubectl get ds`:

| Field | Meaning |
|---|---|
| `DESIRED` / `status.desiredNumberScheduled` | Number of nodes the controller determines should run a DaemonSet Pod. |
| `CURRENT` / `status.currentNumberScheduled` | Number of nodes currently having at least one DaemonSet Pod per controller state. |
| `READY` / `status.numberReady` | Number of nodes with a Ready DaemonSet Pod per controller state. |
| `UP-TO-DATE` / `status.updatedNumberScheduled` | Number of nodes having a Pod matching the updated revision/template. |
| `AVAILABLE` / `status.numberAvailable` | Number of nodes with an Available Pod; may differ from Ready due to timing and rollout. |
| `MISSCHEDULED` / `status.numberMisscheduled` | Pods placed on nodes the DaemonSet currently evaluates as ineligible. |

These numbers **are not** the same metrics as `DESIRED/CURRENT/READY` on a Deployment/ReplicaSet despite similar column names: DaemonSet counts **eligible nodes and nodes with Pods**, not a fixed replica count.

Inspect detailed fields:

```bash
kubectl get daemonset node-observer -n telemetry-lab -o yaml
kubectl get pods -n telemetry-lab -l app=node-observer -o wide
```

If `DESIRED=2`, `CURRENT=2`, `READY=1`, one Pod might be `Pending`, blocked by image policy, or hitting a runtime error. Do not increase replicas, because DaemonSet **has no** `spec.replicas`.

### Step 6 — Inspect Conditions on the Actual Pod

Pick a Pod from the list, then inspect:

```bash
kubectl get pod -n telemetry-lab <pod-name> -o yaml
kubectl describe pod -n telemetry-lab <pod-name>
kubectl logs -n telemetry-lab <pod-name> -c observer
```

**Important implementation detail:** In modern DaemonSet implementations, the DaemonSet controller determines eligible nodes, then **replaces the original node affinity on the created Pod** with a rule targeting a **specific node name** (e.g., `metadata.name` via `matchFields`) so the scheduler places the Pod on the exact node. Thus, when viewing the actual `Pod.spec.affinity.nodeAffinity`, you may see something different from `DaemonSet.spec.template.spec.affinity.nodeAffinity`. This is expected DaemonSet controller behavior, **not necessarily someone mis-editing the manifest**.

Check the **DaemonSet template**, **Pod.spec.nodeName**, **Node labels/taints**, and **Pod events** rather than comparing only a single affinity field.

### Step 7 — Clean Up Lab Resources and Restore Nodes

Only after confirming no other team depends on the DaemonSet/labels/taint from this exercise:

```bash
# Delete only the lab DaemonSet, do not delete a shared namespace:
kubectl delete daemonset node-observer -n telemetry-lab

# If you added the taint in Step 3, remove that exact taint:
kubectl taint node <lab-node-b> lab.example.com/reserved:NoSchedule-

# Only remove labels if you added them and no other workload uses them:
kubectl label node <lab-node-a> lab.example.com/pool-
kubectl label node <lab-node-b> lab.example.com/pool-
```

Do not blindly delete the `telemetry-lab` namespace after the exercise: it may contain other users' workloads. Removing taints/labels on active nodes can expand where new Pods may be placed and change which nodes other DaemonSets select; review ownership and impact before cleaning up.

## 9. Diagnosing Why a DaemonSet Is Not Running on Expected Nodes

Follow this order: **node labels → required constraints → taints/tolerations → Pod events → runtime/ready**.

| Symptom | Common Possibilities | How to Check |
|---|---|---|
| `DESIRED=0` despite cluster having nodes | No node matches `nodeSelector`/required affinity; or taint/config constraints | `kubectl get nodes --show-labels`; `kubectl describe ds`; compare exact keys/values and taints. |
| Pod runs on worker A, not worker B | B lacks the pool label, has a different OS/architecture, or has an untolerated taint | Compare `kubectl describe node A/B` against the Pod template. |
| Toleration added yet still not running on node | Toleration does not replace `nodeSelector`/affinity; another taint or resource shortage exists | Cross-check **all** constraints; read Pod events if a Pod exists. |
| `Pod Pending` / `FailedScheduling` | Node lacks CPU/memory, volume constraints, missing toleration, or scheduling rule | `kubectl describe pod` and events; check requests/quotas/topology. |
| Pod created but `ImagePullBackOff` | Incompatible image/registry/credentials/architecture | Pod events, `imagePullSecret`, policy, and node platform. |
| `CURRENT=DESIRED` but `READY` is low | Pod exists but container is not Ready, crashing, or failing probe | Pod status, logs, readiness probe, resource pressure. |
| New node added but no Pod appears | Missing label, controller has not reconciled yet, scheduling or admission error | Node labels/taints, DaemonSet status/events, and API/controller health. |
| DaemonSet Pod remains after node label changes | Reconciliation delay; `IgnoredDuringExecution` is not scheduler eviction | Compare current node against DaemonSet template; watch controller and `MISSCHEDULED`. |
| Pod appears on a cordoned node | DaemonSet usually auto-tolerates the unschedulable taint | Inspect injected tolerations, `Node.spec.unschedulable`, and infra agent needs. |
| DaemonSet not running on control plane | Node has control-plane taint, selector mismatch, or provider restriction | Check Node labels/taints and policies; add tolerations only with justification. |
| `kubectl get pod -o yaml` shows node affinity naming a node | DaemonSet controller replaced original affinity on Pod to target the chosen node | Compare `DaemonSet.spec.template` with `Pod.spec.affinity`; this can be expected behavior. |
| Increasing node count increases system load | Each eligible node adds a Pod with its own requests/limits | Monitor capacity, node pressure, per-node CPU/memory, and observability agents. |

### 9.1 Root-Cause Workflow When `DESIRED` Differs from Expectations

1. **Right cluster/namespace?** Check `kubectl config current-context` and DaemonSet name.
2. **Which nodes should run it?** List nodes, OS/pool labels, Ready status, and taints.
3. **Any mandatory condition excluding nodes?** `nodeSelector`, `required nodeAffinity`, OS/architecture limits.
4. **Any untolerated taints?** Inspect all `key/value/effect` tuples; watch for `NoExecute`, control-plane taints, and DaemonSet default tolerations.
5. **Has the controller created Pods?** Check `DESIRED/CURRENT/MISSCHEDULED`, Pod ownership, and events.
6. **Has the scheduler assigned the Pod to a node?** Inspect `spec.nodeName`, `FailedScheduling`, and requests/capacity.
7. **Can the Pod run and become Ready?** Check image pull, admission, applicable PSP/Pod Security policy, init containers, readiness/liveness, and logs.
8. **Is the agent functioning properly?** For instance, a log collector must actually read and ship logs; Pod `Ready` is only one signal, not an end-to-end business guarantee.

If a DaemonSet touches infrastructure layers, avoid changing tolerations/privileges across production all at once. Identify the root cause, test on a small pool, measure impact, and roll out gradually.

## 10. Operational and Security Design for Node Selection

### 10.1 Every Node Adding a Pod Is a Resource Budget

A DaemonSet log collector requests `50m CPU` and `100Mi memory` per node. If eligible nodes grow from 10 to 100, total requests increase 10x. Yet that does not mean actual CPU/memory usage always equals requests, nor does it guarantee the agent survives node memory pressure.

Declare sensible `requests/limits`, monitor DaemonSet Pods per node, verify image compatibility with architectures, and ensure node counts fit capacity plans. Avoid piling too many auxiliary daemons onto small nodes just because “every node must have an agent”.

### 10.2 Taints/Tolerations Do Not Replace Authorization

Tolerating a taint does not grant permission to read system logs, mount host disks, or access the Kubernetes API. Those permissions come from ServiceAccount/RBAC, `securityContext`, `hostPath`, admission policies, and OS/host permissions. If an agent requires high privileges, enforce least-privilege policies, auditing, image testing, and dedicated monitoring.

### 10.3 Node OS, Architecture, and Image Versions

Selecting `kubernetes.io/os=linux` is a reasonable constraint if the container image and agent only support Linux. If only certain architectures are supported, add `kubernetes.io/arch In [amd64]` or provide proper multi-architecture images. **Never** fake OS/architecture labels to force Pods to run: the runtime may fail to execute the image and destabilize the node/agent.

### 10.4 DaemonSets on Control-Plane or Specialized Nodes

Many system DaemonSets need broad coverage (networking, monitoring), but custom applications should not automatically run on the control plane. For GPU, storage, or dedicated control-plane nodes, coordinate with the platform team before adding labels/tolerations and evaluate resources, blast radius, and host privileges. Use **sufficiently specific labels + required affinity + minimal tolerations**—never add a blanket `operator: Exists` toleration just to “run everywhere”.

## 11. Applied Scenario

**Context:** A lab cluster has four worker nodes: two Linux nodes dedicated to telemetry, one Linux node for frontend, and one Windows node for other jobs. The second telemetry node is tainted `lab.example.com/reserved=telemetry:NoSchedule`. The team wants to run a log agent on **strictly the two telemetry Linux nodes**.

1. Establish node label convention: `lab.example.com/pool=telemetry` on the two target nodes. The frontend Linux node keeps `pool=frontend`, and Windows keeps the Windows OS label.
2. Set `nodeSelector` to target only the telemetry pool.
3. Set `required nodeAffinity` to ensure `kubernetes.io/os In [linux]`.
4. Add a **specific** toleration for `reserved=telemetry:NoSchedule`.
5. Explain why adding **only** the toleration will not make the agent run strictly on those two nodes.
6. Deploy in the lab, observe `DESIRED` expected to be two; if `CURRENT=2, READY=1`, determine the appropriate debugging steps.
7. Add a third telemetry Linux node. Predict the change in desired Pod count without editing `spec.replicas`.
8. After testing, clean up the DaemonSet and revert only the labels/taints you created; verify other workloads are unaffected.

**Suggested outcome:** Label and required affinity conditions filter to strictly the two nodes; the toleration allows the Pod on the second node despite its specified taint. `CURRENT=2, READY=1` indicates the Pod on one node is not yet ready, requiring inspection of logs/events/probes/resources rather than adding more tolerations. When a third eligible telemetry Linux node with sufficient resources joins, `DESIRED` will increase accordingly.

## 12. Self-Check Questions

1. How does a DaemonSet differ from a Deployment regarding desired Pod count?
2. How do `nodeSelector` and `spec.selector.matchLabels` differ on a DaemonSet?
3. Why might a Pod with a toleration for a GPU taint not necessarily run on GPU nodes?
4. Are conditions inside one `nodeSelectorTerm` combined with AND or OR? How are multiple terms combined?
5. Can `nodeSelector` and required `nodeAffinity` be used together? If so, what conditions must a node satisfy?
6. Does `preferredDuringSchedulingIgnoredDuringExecution` guarantee running a DaemonSet only on one pool?
7. What are the differences among `NoSchedule`, `PreferNoSchedule`, and `NoExecute`?
8. If a DaemonSet Pod lacks a toleration for a `NoSchedule` taint, what can happen?
9. Why might a DaemonSet Pod have `not-ready/unreachable` tolerations even when you did not declare them?
10. Why might inspecting an actual Pod show node affinity specifying the node name instead of the original affinity in the DaemonSet template?
11. Does `DESIRED=4, CURRENT=4, READY=2` prove the DaemonSet needs two more Pods?
12. A node is relabeled while a Pod is running: does `IgnoredDuringExecution` guarantee the DaemonSet will not delete the Pod?
13. What risks arise when adding an overly broad `tolerations: [{operator: Exists}]` to an in-house agent?
14. When should OS/arch constraints be added alongside a node pool label?
15. Why must permissions/monitoring be reviewed if a DaemonSet uses `hostPath` or `hostNetwork`?

**Brief answers:** (1) DaemonSet targets one Pod per eligible node, with no `spec.replicas`. (2) `nodeSelector` selects **Nodes**; `spec.selector` selects the controller's **Pods**. (3) Tolerations allow but do not attract. (4) AND within a term, OR across terms. (5) Yes; a node must satisfy both. (6) No, it is only a soft preference and does not define the eligible node set. (7) Forbids new scheduling, tries to avoid, and may evict running Pods. (8) New Pods are blocked from the node by that taint, barring supported exceptions. (9) DaemonSets automatically receive system tolerations for node-level tasks. (10) The DaemonSet controller creates Pods targeting specific nodes for the scheduler to bind. (11) No; two Pods are NotReady and require diagnosis. (12) No, the controller still reconciles eligibility. (13) It may run outside the intended pool and increase blast radius/operational risk. (14) When the image or agent depends on OS/architecture. (15) Host permissions expand impact scope; using DaemonSet does not make them automatically safe.

## Official References

- [Kubernetes: DaemonSet](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/) — node selection, scheduling, automatic tolerations, DaemonSet updates.
- [Kubernetes: Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — `nodeSelector`, node affinity, required/preferred rules.
- [Kubernetes: Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) — taint effects, operators, and tolerations.
- [Kubernetes: Well-Known Labels, Annotations and Taints](https://kubernetes.io/docs/reference/labels-annotations-taints/) — common node labels and taints.
- [Kubernetes: Node Isolation/Restriction](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/#node-isolation-restriction) — using protected labels for trustworthy workload isolation.

## Conclusion

**Node labels** describe nodes; **nodeSelector** and **required nodeAffinity** define **mandatory node eligibility**; **tolerations** allow Pods to pass matching **taints** but do not select nodes in place of label filters. A DaemonSet relies on those rules to maintain Pods on **each eligible node**, without a fixed replica count. When Pod counts differ from expectations, check labels, affinity, taints/tolerations, DaemonSet status, scheduler events, resources, and readiness in order. To operate safely, restrict node scope and host privileges, review specialized-node risks, use controlled declarative configuration, and verify actual behavior on the cluster.
