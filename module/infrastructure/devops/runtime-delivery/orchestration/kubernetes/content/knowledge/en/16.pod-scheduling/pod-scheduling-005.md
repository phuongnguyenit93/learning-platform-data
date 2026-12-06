# Taints and Tolerations for Reserving or Avoiding Node Pools

## 1. The Problem: Not Every Pod Should Run on Every Node

Suppose a cluster has general-purpose nodes for web APIs and a dedicated node pool for payment services. The operations team wants to **prevent regular Pods from being scheduled onto the payments pool**, while still allowing approved Pods to use those nodes. Another example is expensive GPU nodes: the scheduler should not place non-GPU workloads there when alternatives exist.

Kubernetes uses two complementary mechanisms:

- A **Taint** is a marker placed on a **Node** that **repels** Pods not meeting the condition.
- A **Toleration** is a declaration in the **Pod spec** indicating the Pod **tolerates** a matching taint; it **does not pull the Pod onto that node**.

To **steer** a Pod onto a dedicated node group, you typically add `nodeSelector` or `nodeAffinity`. The trio of **taint + toleration + node affinity** forms the basis for dedicating nodes by purpose, though it is not an absolute security isolation mechanism.

This lesson belongs to the **Pod Scheduling** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It connects scheduling with Pods, Deployments, node capacity, RBAC, autoscaling, networking, and safe operations under desired-state principles.

After this lesson, you will be able to:

1. Explain the differences between taints, tolerations, and node affinity.
2. Distinguish accurately between the effects of `NoSchedule`, `PreferNoSchedule`, and `NoExecute`, including for already-running Pods.
3. Write valid YAML and `kubectl taint` commands, understanding `operator: Equal/Exists` and `tolerationSeconds`.
4. Design dedicated node groups for workloads without inadvertently widening scheduling permissions or affecting system nodes.
5. Observe `Pending`/`FailedScheduling` and troubleshoot using Pod Events, taints, selectors, and node resources.
6. Practice with **one dedicated worker node in a lab cluster**, one blocked Pod, and one permitted Pod, then revert labels and taints cleanly.

## 2. How the Scheduler Works: Taints Repel, Tolerations Permit, Affinity Attracts

Imagine two nodes:

```text
worker-general
  labels:   pool=general
  taints:   no custom taints

worker-payments
  labels:   pool=payments
  taints:   dedicated=payments:NoSchedule
```

And three Pods:

| Pod | Toleration for `dedicated=payments` | Selects `pool=payments`? | Expected Outcome |
| --- | --- | --- | --- |
| `web-normal` | No | No | Blocked from payments node due to `NoSchedule`; can run on general |
| `payments-tolerated` | Yes | No | **Permitted to consider** payments node, yet **can still run on general** |
| `payments-pinned` | Yes | Yes, via node affinity/selector | Can be placed on payments node **if** other conditions pass |

A toleration is **not** an unconditional pass: the scheduler still checks CPU/memory requests, other taints, node readiness, affinity/anti-affinity, storage topology, ports, admission, and other constraints.

```mermaid
flowchart TD
    A["Pod not yet bound to node"] --> B["Scheduler evaluates candidate nodes"]
    B --> C{"All strong-effect taints tolerated?"}
    C -->|No, untolerated NoSchedule / NoExecute| D["Eliminate node from feasible set"]
    C -->|Yes| E{"Selector/required affinity and other conditions match?"}
    E -->|No| D
    E -->|Yes| F["Feasible node"]
    F --> G["Rank by score; PreferNoSchedule may reduce score"]
    G --> H["Bind Pod to selected node"]
```

### Where Are Taints Configured?

Taints reside in **`spec.taints`** of a **Node**:

```yaml
spec:
  taints:
    - key: dedicated
      value: payments
      effect: NoSchedule
```

This YAML snippet illustrates part of a Node spec, **not a complete Node manifest**. In CLI commands, a taint is written `key=value:effect`, for example:

```bash
kubectl --context LAB_CONTEXT taint nodes LAB_NODE dedicated=payments:NoSchedule
```

`LAB_CONTEXT` and `LAB_NODE` are placeholders. Do not run this immediately on a real node; Section 8 includes node verification steps and uses a **dedicated taint key** to avoid affecting other workloads.

### Where Are Tolerations Configured?

Tolerations reside in `spec.tolerations` of a **Pod** or `spec.template.spec.tolerations` of a Deployment/StatefulSet/DaemonSet:

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
```

A taint and toleration **match** when key, value, effect, and operator satisfy Kubernetes rules. **Having a toleration does not guarantee scheduling**: it only removes the barrier imposed by that specific taint.

## 3. Three Effects: `NoSchedule`, `PreferNoSchedule`, and `NoExecute`

The effect tells the scheduler/kubelet what to do when a Pod **does not tolerate** a taint.

| Effect | For **Unbound** Pods | For **Already-Running** Pods on the Node | Common Purpose |
| --- | --- | --- | --- |
| `NoSchedule` | New Pods without toleration are not placed on the node | **Does not evict** running Pods merely because the taint was added | Dedicate nodes to tolerating workloads |
| `PreferNoSchedule` | Scheduler **tries to avoid** the node yet can still choose it | Does not evict Pods | Softly avoid a node group |
| `NoExecute` | Blocks new Pods lacking toleration | Non-tolerating Pods can be **evicted**; Pods with timed tolerations can be evicted after expiration | Drain Pods off unsuitable nodes |

### 3.1. `NoSchedule`: Reserving Nodes for Permitted Pods

Suppose a node carries:

```text
dedicated=payments:NoSchedule
```

A Pod lacking a matching toleration is excluded from the feasible node set. If a Pod was already scheduled and running **before the taint was added**, `NoSchedule` does not automatically remove that Pod. Clearing old Pods requires a planned migration/drain respecting PodDisruptionBudgets, controllers, and availability; do not casually apply `NoExecute` for a "quick eviction."

### 3.2. `PreferNoSchedule`: Avoid the Node Without an Absolute Guarantee

A taint:

```text
expensive=true:PreferNoSchedule
```

helps the scheduler favor other nodes for Pods lacking the toleration. However, if better options are unavailable, the Pod **can** still land on the expensive node. Thus `PreferNoSchedule` suits **soft cost/performance preferences**, not strict rules like "no Pods outside group X may ever enter this node."

A Pod carrying a matching toleration ignores the avoidance penalty from this taint, yet it still receives no boost forcing it onto that node.

### 3.3. `NoExecute`: Affects Already-Running Pods Too

`NoExecute` is stricter than the other two effects. When added, Pods that do not tolerate it can be evicted. For Pods with a matching toleration specifying `tolerationSeconds`, Kubernetes lets the Pod stay **for that duration** after the taint is applied; if the taint remains once the period expires, the Pod can be evicted.

Example allowing a Pod to tolerate a maintenance taint for at most 120 seconds:

```yaml
tolerations:
  - key: maintenance.example.com/drain
    operator: Equal
    value: planned
    effect: NoExecute
    tolerationSeconds: 120
```

**Important:**

- `tolerationSeconds` is meaningful only with the `NoExecute` effect.
- Omitting `tolerationSeconds` on a `NoExecute` toleration lets the Pod tolerate that taint **indefinitely** until another reason removes it.
- Removing the taint before the timer expires allows the Pod to keep running; actual behavior also depends on controllers and node state.
- Never experiment with `NoExecute` on shared nodes: it can disrupt user-facing Pods.

```mermaid
sequenceDiagram
    participant Op as Operator
    participant Node as Node
    participant Ctrl as Taint Eviction Controller
    participant P1 as Non-tolerating Pod
    participant P2 as Pod with 120s toleration
    Op->>Node: Add maintenance=planned:NoExecute
    Node-->>Ctrl: Taint appears
    Ctrl->>P1: Trigger eviction per active policy
    Note over P2: Allowed to stay during toleration window
    Ctrl->>P2: If taint persists after 120s, evict
```

This sequence illustrates the semantics; it **does not guarantee exact eviction timing** or that PodDisruptionBudgets prevent all taint-driven evictions. Disconnected nodes, controller unavailability, or eviction behavior across Kubernetes versions can affect actual timing.

## 4. Valid Toleration Syntax: `Equal`, `Exists`, and Multiple Taints

### 4.1. `operator: Equal` for an Exact Value

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: payments
    effect: NoSchedule
```

Use this when a Pod should tolerate **one specific value** designated for a node group. `Equal` is the default operator when omitted, though writing it explicitly makes reviews clearer.

### 4.2. `operator: Exists` to Match Any Value of a Key

```yaml
tolerations:
  - key: dedicated
    operator: Exists
    effect: NoSchedule
```

This tolerates **every value of key `dedicated`** with effect `NoSchedule`. Omit `value` when using `Exists`. Use this only when the workload is truly authorized for all values of that key; if only `payments` is permitted, `Equal` is narrower and preferred.

Overly broad variants are a common pitfall:

```yaml
tolerations:
  - operator: Exists
```

With both `key` and `effect` omitted, this toleration matches **all taints**. That bypasses intentional scheduling boundaries (including sensitive pools or unhealthy nodes). **Never use a wildcard toleration as a blanket fix for Pending Pods.**

### 4.3. Effects and Co-Existing Taints

If a toleration omits `effect`, it matches all effects for that key/value/operator. Specifying `effect` intentionally narrows unexpected scope.

Suppose a node has **two taints**:

```text
dedicated=payments:NoSchedule
security-zone=restricted:NoSchedule
```

A Pod tolerating only `dedicated=payments:NoSchedule` still **cannot be placed** on that node without tolerating `security-zone=restricted:NoSchedule`. The scheduler checks **every untolerated taint**, not just the first matching one.

Likewise, tolerating `NoSchedule` does not automatically tolerate `NoExecute` on the same key/value. If both are needed, declare each effect explicitly or omit `effect` only after assessing consequences.

### 4.4. Use Scoped Key Names

Taint keys can follow qualified naming rules, such as `scheduling.example.com/dedicated`. In production, pick keys under an **agreed governance prefix** to avoid colliding with other components' taints/labels. Never tamper with Kubernetes-managed `node.kubernetes.io/*` taints.

## 5. Properly Designing a Dedicated Node Pool

Setting a taint alone **blocks regular Pods**, yet does not ensure approved Pods land **exclusively on the dedicated pool**. A complete setup combines:

1. **Node label:** identifies the target pool, e.g., `scheduling.example.com/pool: payments`.
2. **`NoSchedule` taint:** excludes Pods without a matching toleration.
3. **Workload toleration:** allows payment Pods past the taint.
4. **`nodeSelector` or required `nodeAffinity`:** steers payment Pods onto the labeled pool.
5. **RBAC/admission controls:** restricts who can modify node labels/taints and who can add tolerations to Pods.

```mermaid
flowchart LR
    subgraph General["General-purpose nodes"]
      G["worker-general"]
    end
    subgraph Dedicated["Payments node pool"]
      D["worker-payments
      label pool=payments
      taint dedicated=payments:NoSchedule"]
    end
    P1["Regular web Pod
    no toleration"] --> G
    P2["Payments Pod
    toleration + nodeSelector"] --> D
    P1 -. "Blocked by NoSchedule" .-> D
```

Pod spec snippet for the payments pool:

```yaml
spec:
  nodeSelector:
    scheduling.example.com/pool: payments
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
```

**Toleration opens the door; `nodeSelector` points the way.** If the payments node lacks CPU/memory, is `NotReady`, or carries another untolerated taint, the Pod still stays `Pending`. Do not strip taints just to get Pods Running.

### 5.1. "Dedicating" vs. "Avoiding"

| Goal | Recommended Design | Strength |
| --- | --- | --- |
| Keep regular Pods off a pool | `NoSchedule` taint and **no** toleration on regular Pods | Hard scheduling constraint |
| Allow specialized Pods onto a pool | Toleration matching the taint | **Permits** only; does not force selection |
| Force specialized Pods onto a pool | Toleration + `nodeSelector` or required affinity | Hard steering constraint |
| Try to avoid expensive nodes | `PreferNoSchedule` without toleration on regular Pods | Soft preference, no guarantee |
| Prefer a pool while allowing fallback | Preferred node affinity plus matching taint policy | Depends on which nodes are actually feasible |
| Remove running Pods from a node | `NoExecute` or controlled drain procedure | Disruptive; must be planned |

### 5.2. `nodeAffinity` Is More Flexible Than `nodeSelector`

When managing multiple pools and conditions, use required node affinity:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: scheduling.example.com/pool
              operator: In
              values:
                - payments
```

`requiredDuringSchedulingIgnoredDuringExecution` is a hard constraint **at scheduling time**, yet does not evict running Pods if node labels change later—unlike `NoExecute`. With preferred affinity, the scheduler favors matching nodes without making them mandatory.

### 5.3. Never Rely on Taints as an Absolute Security Barrier

Anyone permitted to create/edit Pods can add a toleration unless admission blocks it; anyone permitted to edit Nodes can alter labels/taints. Hence taints **are a scheduling mechanism**, not data protection or network access control.

For multi-team or sensitive environments, also enforce:

- RBAC/Admission restricting who can edit Nodes, taints, labels, Pod templates, and namespaces.
- Trusted node labels managed centrally rather than self-applied by workloads.
- Pod Security Admission, RuntimeClass, and `securityContext` limiting host access and privileges.
- NetworkPolicy, workload identity, and Secret/storage protections supported by your CNI/cluster.
- ResourceQuota, LimitRange, and priority policies preventing resource exhaustion.

Never claim "the payments node is securely isolated" purely because it has a taint and a few tolerations.

## 6. Kubernetes-Managed Taints and Node Lifecycle

Beyond operator-defined taints, Kubernetes manages taints reflecting node health. Common keys include:

| Taint / Condition | General Meaning | Note |
| --- | --- | --- |
| `node.kubernetes.io/not-ready` | Node is not in `Ready` state | Pods may carry default `NoExecute` tolerations per cluster policy |
| `node.kubernetes.io/unreachable` | Control plane lost contact with node | Do not mistake this for an app liveness failure |
| `node.kubernetes.io/memory-pressure` | Node is under memory pressure | Inspect requests, memory usage, eviction, and node conditions |
| `node.kubernetes.io/disk-pressure` | Node is low on disk space | Check images, logs, ephemeral storage, filesystems |
| `node.kubernetes.io/pid-pressure` | Node is under PID pressure | Check process counts, PID limits, and fork-heavy tasks |
| `node.kubernetes.io/network-unavailable` | Node networking is not ready | CNI or host networking may be involved |
| `node.kubernetes.io/unschedulable` | Node marked unschedulable for normal scheduling | Interacts with cordon, DaemonSets, and system rules |

Not every node carries all of these at once, and **actual effects must be read from `spec.taints`**. Clusters may also use dedicated taints protecting control-plane or specialized pools. Never delete system taints just to unblock a `Pending` Pod; diagnose why the node is under pressure or `NotReady` first.

### 6.1. Default Tolerations for NotReady and Unreachable

In many standard Kubernetes configurations, admission automatically adds ~**300-second** `NoExecute` tolerations for `node.kubernetes.io/not-ready` and `node.kubernetes.io/unreachable` to normal Pods if not explicitly set. This lets Pods survive brief node hiccups before eviction kicks in on prolonged outages.

DaemonSets receive automatic system tolerations in several cases so node-level agents keep operating; never treat DaemonSet behavior as proof that normal application Pods can tolerate all taints.

```yaml
tolerations:
  - key: node.kubernetes.io/unreachable
    operator: Exists
    effect: NoExecute
    tolerationSeconds: 300
```

This snippet is illustrative, **not a recommendation to copy into every Pod**. In production, unreachable toleration duration must align with data safety and failover behavior; stateful Pods may require protections against dual-writer scenarios when an unreachable node might still be running.

### 6.2. Are Cordon, Drain, and NoExecute the Same?

No:

- `kubectl cordon NODE` marks a node **unschedulable for normal Pods**; it does not evict already-running Pods.
- `kubectl drain NODE` systematically evicts managed Pods from a node while respecting constraints such as PodDisruptionBudgets and special Pod types.
- A `NoSchedule` taint blocks scheduling of new Pods **without a toleration**, without evicting existing Pods.
- A `NoExecute` taint can affect **already-running Pods too**, and taint-based eviction should not be treated as equivalent to a controlled maintenance drain.

For production node maintenance, follow your organization's approved procedure checking PodDisruptionBudgets, storage, and active connections; never "replace drain with `NoExecute`" to skip safeguards.

## 7. Interactions With Deployments, DaemonSets, Resources, and Autoscaling

### 7.1. Deployments Do Not Bypass Taints During Rollouts

A Deployment with `replicas: 3` whose Pod template selects a tainted node pool without a matching toleration produces `Pending` Pods. The ReplicaSet keeps trying to maintain desired replicas, while the Deployment reports insufficient Available replicas or `ProgressDeadlineExceeded`. Increasing replicas **will not resolve this**.

Updating the Pod template to add the right toleration creates a new revision and lets the scheduler evaluate new Pods. Monitor with:

```bash
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get deployments,replicasets,pods -o wide
kubectl --context LAB_CONTEXT -n scheduling-taints-lab describe pod POD_NAME
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get events --sort-by=.metadata.creationTimestamp
```

`POD_NAME` is a placeholder. Do not run these commands against unrelated resources without verifying context and namespace.

### 7.2. DaemonSets Differ From Deployments

DaemonSets place Pods on eligible nodes and automatically receive certain system tolerations—for instance for `not-ready`, `unreachable`, or pressure conditions per system rules. However, **custom taints on dedicated pools** must still be evaluated explicitly; do not assume DaemonSets tolerate every taint automatically.

A monitoring DaemonSet configured to tolerate control-plane taints can increase cluster risk if it consumes heavy CPU/memory or accesses host resources. Add control-plane tolerations only after confirming necessity, reviewing permissions, and budgeting resources.

### 7.3. Requests/Limits and Other Constraints Still Apply

Suppose a Pod carries the right toleration yet requests **2 CPU**, while the dedicated node has only **500m allocatable CPU left unrequested**. The scheduler still rejects it with `Insufficient cpu`. In a dedicated pool, also check:

- `Allocatable` capacity and requests held by existing Pods.
- `nodeSelector`/affinity, Pod affinity/anti-affinity, and topology spread constraints.
- Volume topology, PVC/StorageClass, and related scheduling constraints.
- Port bindings, OS/architecture, runtime, and admission policies.
- Any other untolerated taints.

**A toleration does not override resource limits or other scheduling constraints.**

### 7.4. HPA and Cluster Autoscaler

HPA scales a Deployment's `replicas` based on metrics and policy; it **never adds tolerations**. If a dedicated pool lacks capacity, adding replicas simply yields more `Pending` Pods.

Cluster Autoscaler or a node autoscaler can provision nodes from a node pool template; to maintain partitioning, new nodes must carry **the same labels and taints defined in the node pool's source configuration**. If the autoscaler doesn't recognize a pool as able to satisfy a Pending Pod, scale-up won't occur as expected. Never rely on manually tainting/labeling autoscaled nodes as persistent state; changes can vanish when nodes recycle.

Taints on newly scaled nodes keep regular Pods out, yet autoscaling does not guarantee infinite capacity for every burst; design requests, quotas, node limits, and budgets alongside scheduling policy.

## 8. Lab: Reserving One Worker Node for Tolerating Pods

This lab creates two Pods in an isolated namespace:

- `blocked-on-reserved`: **targets the reserved worker node via label**, yet **lacks the toleration**; it stays `Pending` due to the `NoSchedule` taint.
- `allowed-on-reserved`: targets the same node and carries the matching toleration; it schedules and runs if resources suffice.

The lab uses **`NoSchedule` only**, avoiding `NoExecute` so existing Pods are not evicted. **Node taints are cluster-scoped changes**, so use only a **multi-node kind cluster or isolated test cluster**, choosing a dedicated worker node with no critical workloads. Never run this on production, control-plane nodes, shared nodes, or nodes you are not authorized to administer.

### 8.1. Checks Before Touching Any Node

Replace `LAB_CONTEXT` with a verified context and `LAB_NODE` with **the name of a single test worker node**. A kind cluster with a control-plane and at least two workers is recommended so you can contrast reserved vs. general nodes.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide --show-labels
kubectl --context LAB_CONTEXT describe node LAB_NODE
kubectl --context LAB_CONTEXT get pods --all-namespaces -o wide
```

Before proceeding:

1. Confirm `LAB_NODE` is a **dedicated lab worker** in `Ready` state with no critical workloads.
2. Confirm the node **does not already carry** this lesson's label `scheduling.example.com/lab-pool` or taint `lab-reserved`. If present, **do not overwrite**; pick another approved node/key and update consistently.
3. Record current labels, taints, and running Pods for accurate rollback; if other taints block Pods, investigate first.
4. Confirm permissions for Nodes, Namespaces, and Pods; do not ask for `cluster-admin` purely for a lab if scoped permissions exist.

### 8.2. Add the Label and `NoSchedule` Taint

Only on the verified `LAB_NODE`:

```bash
kubectl --context LAB_CONTEXT label node LAB_NODE scheduling.example.com/lab-pool=payments
kubectl --context LAB_CONTEXT taint nodes LAB_NODE lab-reserved=payments:NoSchedule
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

The label lets Pods identify the **target node**; the taint blocks non-tolerating Pods. Since the effect is `NoSchedule`, already-running Pods are **not automatically evicted** by this taint. Still, new Pods from other workloads can be affected, which is why a dedicated node is required.

### 8.3. Create Two Pods With and Without the Toleration

Save as `taints-tolerations-demo.yaml` on your lab machine:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: scheduling-taints-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: blocked-on-reserved
  namespace: scheduling-taints-lab
  labels:
    app: blocked-on-reserved
spec:
  nodeSelector:
    scheduling.example.com/lab-pool: payments
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo 'blocked pod started'; sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: allowed-on-reserved
  namespace: scheduling-taints-lab
  labels:
    app: allowed-on-reserved
spec:
  nodeSelector:
    scheduling.example.com/lab-pool: payments
  tolerations:
    - key: lab-reserved
      operator: Equal
      value: payments
      effect: NoSchedule
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo 'allowed pod started'; sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Both Pods share the same `nodeSelector` and resources. The critical difference is that the second Pod carries `tolerations` matching `lab-reserved=payments:NoSchedule` on `LAB_NODE`. The non-root securityContext, seccomp, dropped capabilities, read-only root filesystem, and disabled API token avoid unnecessary privileges; these are scheduling test Pods, not business workloads.

Apply:

```bash
kubectl --context LAB_CONTEXT apply -f taints-tolerations-demo.yaml
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pods -o wide
kubectl --context LAB_CONTEXT -n scheduling-taints-lab describe pod blocked-on-reserved
kubectl --context LAB_CONTEXT -n scheduling-taints-lab describe pod allowed-on-reserved
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get events --sort-by=.metadata.creationTimestamp
```

**Expected:** `blocked-on-reserved` stays `Pending` with no `NODE` assigned; `allowed-on-reserved` runs on `LAB_NODE`. The second Pod may take a moment for image pull/kubelet startup, so verify with:

```bash
kubectl --context LAB_CONTEXT -n scheduling-taints-lab wait --for=condition=Ready pod/allowed-on-reserved --timeout=120s
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pods -o wide
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod allowed-on-reserved -o jsonpath='{.spec.nodeName}{"\n"}'
```

If the tolerating Pod stays `Pending`, check other taints, node conditions, scheduler Events, and resources. **Never treat a toleration as an absolute placement guarantee.**

### 8.4. Read the `FailedScheduling` Message

In `describe pod blocked-on-reserved`, you should see an Event resembling:

```text
Warning  FailedScheduling  ...  0/N nodes are available:
  ... node(s) had untolerated taint {lab-reserved: payments};
  ... node(s) didn't match Pod's node affinity/selector.
```

This is an **example**, not fixed output: node counts, plugins, and Event phrasing depend on the cluster. It means nodes lacking the `payments` label were eliminated by `nodeSelector`, while the `payments` node was eliminated by the untolerated taint.

For the permitted Pod, verify:

```bash
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod allowed-on-reserved -o yaml
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

`spec.tolerations` and `spec.nodeSelector` on the Pod should reflect your declaration, and `spec.nodeName` should point to the node chosen by the scheduler. In production, review YAML before sharing externally in case Pod templates hold sensitive data.

### 8.5. What Happens If You Remove the Taint? (Optional)

Run only on the **dedicated lab node**. Removing `lab-reserved=payments:NoSchedule` allows `blocked-on-reserved` to schedule because the node label still matches:

```bash
kubectl --context LAB_CONTEXT taint nodes LAB_NODE lab-reserved=payments:NoSchedule-
kubectl --context LAB_CONTEXT -n scheduling-taints-lab wait --for=condition=Ready pod/blocked-on-reserved --timeout=120s
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pods -o wide
```

Removing the taint here simply **confirms directly** that the taint filtered out the node. If the node has other constraints or lacks capacity, the Pod can still fail to schedule; always inspect Events first. **Do not re-add the taint expecting the running Pod to be evicted**: `NoSchedule` does not evict existing Pods.

If you skip this step, the taint is removed during cleanup. If you ran it, do not run the taint-removal command a second time once the key is already gone.

### 8.6. Clean Up Pods, Labels, and Node Taints

This step is **critical**: deleting the namespace **does not automatically remove taints or labels from Nodes**, because Nodes are cluster-scoped. Revert only changes **created by this lab**.

If you have not removed the taint in Section 8.5:

```bash
kubectl --context LAB_CONTEXT delete namespace scheduling-taints-lab --wait=true
kubectl --context LAB_CONTEXT taint nodes LAB_NODE lab-reserved=payments:NoSchedule-
kubectl --context LAB_CONTEXT label node LAB_NODE scheduling.example.com/lab-pool-
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

If you already removed the taint in Section 8.5:

```bash
kubectl --context LAB_CONTEXT delete namespace scheduling-taints-lab --wait=true
kubectl --context LAB_CONTEXT label node LAB_NODE scheduling.example.com/lab-pool-
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

If the namespace was shared, **do not delete the entire namespace**; delete only the lab Pods by name after confirming ownership. If the node already had a label/taint with the same name beforehand, do not run the delete commands above; restore the **recorded original state** or ask node administrators to handle it.

Verify after cleanup: `LAB_NODE` has neither the `lab-reserved` taint nor the `scheduling.example.com/lab-pool` label created by the lab. Even if namespace deletion stalls, make sure Node configuration is restored cleanly so no stray test taint lingers.

## 9. Runbook: Diagnosing a Pod Pending Due to Taints/Tolerations

Never guess the root cause from `STATUS=Pending` alone. A Pod can be waiting on image pulls, PVCs, quotas, CPU, affinity, or taints. For scheduling, **Events and node conditions** are primary evidence.

### 9.1. Evidence-Gathering Commands

```bash
kubectl config current-context
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pods -o wide
kubectl --context LAB_CONTEXT -n scheduling-taints-lab describe pod POD_NAME
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod POD_NAME -o yaml
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT get nodes -o wide --show-labels
kubectl --context LAB_CONTEXT describe node LAB_NODE
```

`POD_NAME` is a placeholder. On large clusters, avoid dumping full Node/Pod configs into shared logs without checking sensitivity. Even read-only `describe pod` output can expose internal design details.

### 9.2. Distinguishing Error Categories

| Symptom | Likely Cause to Inspect | Appropriate Action |
| --- | --- | --- |
| `had untolerated taint {dedicated: payments}` | Pod lacks toleration or value/effect mismatches | Check whether Pod is **authorized** on that node; add toleration only if approved |
| `didn't match Pod's node affinity/selector` | Node labels and selector/affinity mismatch | Check original labels and required rules; do not alter Nodes casually |
| `Insufficient cpu/memory` | Node is in the right pool yet requests exceed capacity | Inspect node allocatable, Pod requests, quotas; scale capacity or rightsize |
| `node(s) were unschedulable` | Node is cordoned or in another unschedulable state | Check if maintenance is underway; never `uncordon` without authorization |
| Pod has toleration yet stays Pending | Another taint, affinity, volume, `hostPort`, or quota blocks it | Read all Events; toleration does not skip other constraints |
| Pod has toleration yet lands on another node | Missing `nodeSelector`/affinity, or using soft preference | Add required affinity/selector if pinning to the pool is mandatory |
| Running Pod not evicted after adding `NoSchedule` | Expected `NoSchedule` semantics | To relocate, drain/roll out properly; never abuse `NoExecute` |
| Pod suddenly Terminating/Evicted after `NoExecute` taint | Taint impacts running Pods; `tolerationSeconds` expired or missing toleration | Inspect taint history/Events, restore node safely, assess data impact |
| Pod on `NotReady` node lingers for minutes | Default `NoExecute` toleration, unreachable node, or eviction controller | Inspect taints/conditions, toleration timeout, controller; avoid careless force-delete |
| Deployment lacks Available replicas after rollout | Pod template missing toleration or mismatched pool | `describe deployment`, ReplicaSet, and new Pod Events |
| HPA scales replicas up yet new Pods go Pending | Dedicated pool lacks capacity or autoscaler lacks matching template | Check requests, node labels/taints, autoscaler config, quotas |
| DaemonSet missing on a group of nodes | Custom taint, node selector mismatch, or system taint | Check `desiredNumberScheduled`, spec, and automatic/manual tolerations |

### 9.3. Inspect Exact Fields, Avoid Wrong Edits

```bash
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod POD_NAME -o jsonpath='{.spec.nodeSelector}{"\n"}'
kubectl --context LAB_CONTEXT -n scheduling-taints-lab get pod POD_NAME -o jsonpath='{.spec.tolerations}{"\n"}'
kubectl --context LAB_CONTEXT get node LAB_NODE -o jsonpath='{.spec.taints}{"\n"}'
kubectl --context LAB_CONTEXT get node LAB_NODE -o jsonpath='{.status.conditions}{"\n"}'
```

These JSONPath queries show compact fields only. When investigating complex affinity/matching rules, go back to full Pod/Node YAML and Events.

**Safe remediation workflow:**

1. Confirm user, context, namespace, workload owner, and target node pool.
2. Read actual taints on the Node and actual tolerations on the Pod (including admission-injected ones).
3. Verify node labels and required affinity; inspect **all** taints, not only the first one mentioned.
4. Check requests, node capacity, node health, and storage if tolerations are already correct.
5. Update the **desired-state source** for the Pod template or Node pool (GitOps/Helm/operator via process), rather than manual patches reconciliation will overwrite.
6. Monitor new Pods, Events, node placement, readiness, Service endpoints, and impact on other workloads.

## 10. Real-World Scenarios and Common Mistakes

### A. Keeping General Workloads Off the Payments Pool

**Design:** taint `dedicated=payments:NoSchedule` on payments nodes, label `pool=payments`, give payments Pods an `Equal` toleration plus required node affinity. Do not grant this toleration to general namespaces. In multi-tenant clusters, use admission/RBAC to stop other workloads from adding the toleration.

**Mistake:** adding only the toleration to payments Pods and assuming they will always land on payments nodes. A toleration does not force the scheduler onto that node.

### B. Reducing Accidental Use of Expensive GPU Nodes

If you only want to *softly avoid* GPU nodes for unrelated workloads, `PreferNoSchedule` guides the scheduler toward other nodes when available. If regular Pods **must never** run on GPU nodes, use `NoSchedule` and restrict tolerations. GPU workloads still need device-plugin GPU resource requests and matching affinity/selectors; a toleration alone does not allocate GPUs.

### C. Node Entering Maintenance While Serving a Database

Adding `NoExecute` can evict existing Pods and disrupt a writer/replica, risking data corruption if the node loses contact. Follow a maintenance runbook accounting for quorum, fencing, volume detach, PDBs, and graceful shutdown; never pick `NoExecute` just because it is "stronger."

### D. New Deployment `Pending` Despite Idle Dedicated Pool

The Pod template might select `pool=payments` while forgetting the toleration, or the taint value differs across environments. Read `FailedScheduling` to see if taints, selectors, or requests blocked it. If the node lacks resources, adding a toleration will not help.

### E. Regular Pod Already Running Before Taint Was Added

If the taint uses `NoSchedule`, existing Pods **do not relocate on their own**. To empty the node, you cannot rely on the scheduler alone; use an appropriate workload eviction/drain workflow for running Pods.

### F. Using Keyless `operator: Exists` to Fix Pending

A wildcard toleration can accidentally let Pods past taints protecting control-plane nodes, unhealthy nodes, or sensitive pools. Find the root cause, then use `Equal` with exact key/value/effect; if a workload isn't authorized for a pool, leave it Pending and fix the architecture instead of tearing down guardrails.

### G. Autoscaler Provisions New Nodes Without Old Nodes' Taints

New nodes joining the pool without the taint can attract general Pods. To keep policies durable, configure labels and taints in the **provisioning/node pool template** and check reconciliation rather than running `kubectl taint` manually per node.

## 11. Self-Check Questions and Operational Checklist

1. **Are taints placed on Nodes or Pods?** Taints go on Nodes; tolerations go on Pods.
2. **Is a Pod with toleration `dedicated=payments:NoSchedule` guaranteed to run on payments nodes?** No. You need `nodeSelector` or required affinity to require that pool.
3. **Is a Pod lacking a toleration for `PreferNoSchedule` forbidden from running on that node?** No; it is a soft preference.
4. **Does adding `NoSchedule` to a node evict already-running Pods?** Not automatically.
5. **When can `NoExecute` cause an already-running Pod to leave a node?** When the Pod lacks a matching toleration or its `tolerationSeconds` expires while the taint remains.
6. **Does `tolerationSeconds` have any effect with `NoSchedule`?** No; it applies only to `NoExecute`.
7. **What is dangerous about a toleration with `operator: Exists` and empty key/effect?** It can tolerate too many taints, breaking intentional scheduling boundaries.
8. **A node has two `NoSchedule` taints, and a Pod tolerates only one. Can it be scheduled there?** No, if the remaining taint is untolerated.
9. **A Pod has `nodeSelector: payments` yet fails with `FailedScheduling: untolerated taint`. Should you delete the taint?** Not necessarily. Determine whether the Pod is authorized for that pool, then add the toleration to the Pod if approved.
10. **A node turns `NotReady`, yet Pods aren't evicted immediately—why?** Default `NoExecute` toleration timeouts or ongoing detection/eviction processing.
11. **Are DaemonSets automatically allowed on every tainted node?** No; they receive only certain automatic system tolerations, while custom taints still require evaluation.
12. **What controls besides taints are needed for safe multi-team isolation?** Trusted node labels, affinity/selectors, admission/RBAC, Pod Security, NetworkPolicy, resource quotas, and monitoring.

### Checklist Before Tainting a Node Pool

| Question | Safety Criterion |
| --- | --- |
| Which node is this, and what is its role? | Verified context, name, Node `Ready`, workloads, and owner |
| Is the goal soft avoidance, blocking new scheduling, or eviction? | Picked the right effect: `PreferNoSchedule`, `NoSchedule`, or `NoExecute` |
| Which Pods should be allowed? | Specific tolerations, avoiding unnecessary wildcards |
| Must permitted Pods be forced onto this pool? | Added `nodeSelector` / required `nodeAffinity` if required |
| What other taints exist on the node? | Audited all keys/values/effects before editing |
| Does the node have enough resources? | Checked requests, allocatable, quotas, and volume topology |
| Who can modify nodes/Pods? | RBAC and admission prevent bypassing policy |
| Does the autoscaler apply labels/taints to new nodes? | Configured in node pool/template and verified |
| If Pending or disruption occurs, how do we roll back? | Recorded original config, rollback commands, and owner |
| How do we confirm success? | Pod Events, `spec.nodeName`, readiness, Service endpoints, and real impact |

### Takeaways

- **Taints repel; tolerations permit; affinity/selectors attract Pods to nodes.** Never confuse "can tolerate" with "will definitely run here."
- **`NoSchedule` blocks new Pods, `PreferNoSchedule` is a soft preference, and `NoExecute` affects running Pods as well.**
- **`tolerationSeconds` applies only to `NoExecute`**, and adding a toleration never bypasses other scheduling constraints.
- **Dedicated node pools** typically combine taints + tolerations + labels/required affinity + RBAC/admission controls.
- **Taints are not a security fence**; they do not replace NetworkPolicy, Pod Security, API permissions, or Secret protections.
- **Never delete system taints or use wildcard tolerations to fix Pending**; read Events, node conditions, and capacity instead.
- **Test taint changes only on a dedicated lab worker node**, and revert **both labels and taints** afterward.

In Kubernetes operations, taints and tolerations are tools for **governing where Pods are allowed to run**, not tools for healing unhealthy nodes or creating extra capacity. Designing them with the right strictness—paired with affinity and proper governance—keeps specialized pools clean while preserving cluster availability and safety.
