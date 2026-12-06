# kube-scheduler and Pod Placement Decisions on Nodes

## Learning Objectives

In module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, learners explore how Kubernetes maintains the **desired state** of workloads—from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—while practicing safe deployment, updates, monitoring, and troubleshooting. This lesson focuses on a pivotal cluster-architecture decision: **which node will a new Pod run on?**

After this lesson, you can:

- Explain the role of `kube-scheduler` in the control plane and distinguish **scheduling** from **running containers**.
- Describe the lifecycle from a Pod without `spec.nodeName` to node assignment: **queueing → filtering nodes (Filter) → scoring (Score) → binding to a node (Bind)**.
- Distinguish hard constraints from soft preferences when using resource requests, node selectors/affinity, taints/tolerations, topology spread, and storage constraints.
- Read `FailedScheduling` events, diagnose why a Pod has not been assigned to a node, and propose appropriate remediations.
- Understand the limits of the scheduler and its relationship with preemption, kubelet, Deployments, and autoscalers.

## 1. Where is kube-scheduler in the cluster architecture?

`kube-scheduler` is the **control plane** component responsible for selecting nodes for Pods that need scheduling. Typically, a Deployment/ReplicaSet, Job, or user creates a Pod via the Kubernetes API; the Pod appears in the API server **without `spec.nodeName`**. The scheduler watches Pods matching its scheduler name and searches for a node that can satisfy the Pod's requirements.

Once a node is chosen, the scheduler performs a **binding** operation via the API server to record the target node. From there, **kubelet on the chosen node** observes the Pod and coordinates with the container runtime, networking, and volumes to start the workload. The scheduler does **not** run containers itself, create ReplicaSets, or provision new nodes for the cluster.

```mermaid
flowchart TD
    A["User or controller creates Pod"] --> B["API server stores Pod without nodeName"]
    B --> C["kube-scheduler: scheduling queue"]
    C --> D{"Filter: any eligible node?"}
    D -- "No" --> E["Pod keeps waiting; FailedScheduling event"]
    E --> C
    D -- "Yes" --> F["Score: rank eligible nodes"]
    F --> G["Select node and Bind via API server"]
    G --> H["Pod has spec.nodeName"]
    H --> I["Kubelet on node prepares and runs container"]
```

**Crucial distinction:** A Pod in the `Pending` phase is not necessarily waiting on the scheduler. A Pod that already has `spec.nodeName` set but is still pulling images, attaching volumes, or initializing containers can still be in `Pending`. Therefore, verify **whether a node has been assigned** before concluding it is a scheduling failure.

### Desired state as it relates to scheduling

Suppose a Deployment requests three replicas. Its controller ensures the Pod count matches the declared intent; the scheduler decides where to place **each new Pod**; the kubelet executes the Pod on the chosen node. If a Pod is deleted and the controller creates a replacement Pod, the new Pod is evaluated again by the scheduler. By default, the scheduler **does not continuously migrate running Pods** to rebalance load whenever live resource utilization fluctuates.

## 2. What information does the scheduler rely on?

A Pod placement decision is not simply picking the machine with the most free CPU. The scheduler must simultaneously consider **Pod requirements**, **node status/resources**, and **workload distribution rules**.

| Information category | Question the scheduler must answer | Examples |
| --- | --- | --- |
| Resources | Does the node have enough allocatable resources for **requests**? | `cpu: 500m`, `memory: 512Mi`, max Pods, ephemeral storage, or extended resources |
| Node health | Is the node ready and allowed to accept new Pods? | Node `Ready`, not marked `cordon`, relevant conditions/taints |
| Mandatory placement | Which nodes is the Pod allowed to run on? | `nodeSelector`, `requiredDuringSchedulingIgnoredDuringExecution` in node affinity |
| Taints and tolerations | Does the Pod tolerate constraints placed on the node? | Node has taint `dedicated=platform:NoSchedule` |
| Distribution and Pod relations | Does the Pod need to be co-located, separated, or spread evenly relative to other Pods? | Pod affinity/anti-affinity, `topologySpreadConstraints` |
| Networking | Are there host port conflicts? | Two Pods requesting the same `hostPort` on one node |
| Storage | Can volumes be attached and used on that node? | Local PersistentVolume, volume zone, `volumeBindingMode: WaitForFirstConsumer` |
| Soft preferences | Among eligible nodes, which node better aligns with distribution goals? | Preferred node affinity, spread, configured scoring plugins |

### 2.1. Requests differ from actual utilization

Kubernetes schedules primarily based on **requested resources** (`resources.requests`), compared against the node's **Allocatable** capacity and the sum of requests already accounted for on that node. `Allocatable` is what can be allocated to Pods after subtracting resources reserved for system daemons, so it can be smaller than physical `Capacity`.

For example, a node has `Allocatable CPU = 4000m` and Pods already placed on it request a total of `3000m` CPU. For a new Pod requesting `1500m` CPU, this node **fails the resource check**, even if live CPU usage graphs look very low:

```text
Available CPU for new request = Allocatable - total accounted requests
                              = 4000m - 3000m
                              = 1000m

New Pod requests 1500m > 1000m  →  insufficient CPU to schedule
```

- `requests` help the scheduler decide placement feasibility; `limits` primarily constrain runtime consumption. If requests are omitted, values may be defaulted from limits or namespace admission policies.
- The scheduler calculates resource demand at the **Pod level**, applying specific rules for application containers, init containers, Pod overhead, and supported resources; do not simply sum every `requests` field mechanically.
- `kubectl top nodes` reflects measured usage; `kubectl describe node` shows `Allocatable` and `Allocated resources`. These two views answer **two different questions**.

### 2.2. Hard constraints and soft preferences

A **hard constraint** can eliminate a node during the filtering step. A **soft preference** only influences ranking among nodes that passed filtering.

| Configuration | Meaning to the scheduler |
| --- | --- |
| `nodeSelector` | Hard condition: the node must have all required labels and values. |
| `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` | Mandatory node-selection rule, more expressive than `nodeSelector`. |
| `nodeAffinity.preferredDuringSchedulingIgnoredDuringExecution` | Weighted preference; placement can still succeed if unmatched. |
| `podAffinity/podAntiAffinity` | Supports both `required` and `preferred` forms, evaluating relationships with other Pods by topology. |
| `topologySpreadConstraints` | `DoNotSchedule` enforces a hard distribution constraint; `ScheduleAnyway` is a soft preference. |
| Taint `NoSchedule` | Excludes the tainted node if the Pod lacks a matching toleration. |
| Taint `PreferNoSchedule` | Tries to avoid the node, though it may still be used. |
| Taint `NoExecute` | Affects both accepting new Pods and the continued stay of running Pods without matching tolerations. |

**A toleration is not a command to "place the Pod on this node."** It only prevents the Pod from *being rejected by the matching taint*; the Pod must still meet all other requirements. To restrict Pods strictly to a node group, combine appropriate labels/affinity with taints/tolerations.

For `...IgnoredDuringExecution` rules, conditions apply at scheduling time; changing node labels afterward **does not automatically cause the scheduler to move running Pods to another node**.

## 3. How does a scheduling cycle unfold?

Conceptually, the decision for a new Pod has four main stages: **Queue → Filter → Score → Bind**. Modern Kubernetes implements these stages via the **Scheduling Framework** with plugin extension points. The default plugin list and scoring behavior can vary by cluster version and configuration.

### Step 1 — Pick up a Pod needing scheduling

The scheduler watches Pods that have no node assigned and match its `spec.schedulerName`. Without a custom scheduler name configured, Pods typically use `default-scheduler`. The scheduler stores pending Pods in a queue and uses an internal cache of nodes/Pods to make decisions.

A Pod with unremoved `spec.schedulingGates` will **not enter the node selection process**, even though externally it still has no node assigned. This is an intentional mechanism to delay scheduling, not necessarily a resource shortage.

### Step 2 — Filter: eliminate nodes that fail constraints

Plugins evaluate feasible nodes, typically including:

- `NodeUnschedulable`: nodes marked not to accept new Pods, e.g., after `kubectl cordon`.
- `NodeResourcesFit`: whether remaining allocatable resources suffice for the Pod's requests.
- `NodeAffinity`: whether the node satisfies `nodeSelector` and required node affinity.
- `TaintToleration`: whether the Pod tolerates required taints on the node.
- `NodePorts`, `PodTopologySpread`, `InterPodAffinity`, `VolumeBinding`, and other relevant checks depending on configuration.

If **no node passes Filter**, the Pod cannot be bound yet. The scheduler typically emits a `Warning / FailedScheduling` event describing the reason, then retries when conditions change. Eligible cases may go through **PostFilter/preemption** before continuing to wait.

### Step 3 — Score: rank eligible nodes

When multiple nodes pass Filter, plugins score each candidate according to cluster strategy: resource allocation balance, preferred affinity, topology spread, image locality, or other configured criteria. Scores are normalized and aggregated using plugin weights so the scheduler can choose a candidate.

**There is no universal rule that the scheduler always picks the node with the least CPU used or lowest live load.** A node with plenty of idle resources might not be preferred if scoring plugins/weights and spread rules steer toward another choice. When nodes tie in score, do not rely on a fixed node ordering.

### Step 4 — Reserve, Bind, and hand off to kubelet

After choosing a node, the framework can pass through phases such as **Reserve → Permit → PreBind → Bind → PostBind**; on failure, temporary reservations are rolled back. The Bind operation persists the Pod-to-node assignment via the API server. Only then does the kubelet begin actual execution tasks such as preparing the sandbox, networking, mounting volumes, pulling images, and starting containers.

In real systems, scheduling also includes retry branches, backoffs, re-evaluation, and conflict handling as cluster state changes. The four-step diagram is a **mental model**, not an exhaustive list of every internal hook.

## 4. Illustrative scenario: why is the Pod placed on node B?

Suppose three nodes are all `Ready`. The numbers below represent **Allocatable** and total accounted requests on each node, not instantaneous usage measurements:

| Node | CPU Allocatable / requested | Memory Allocatable / requested | Other constraints |
| --- | --- | --- | --- |
| `node-a` | `4000m / 3000m` | `8Gi / 6Gi` | No relevant taints |
| `node-b` | `4000m / 2000m` | `8Gi / 3Gi` | No relevant taints |
| `node-c` | `8000m / 1000m` | `16Gi / 2Gi` | `dedicated=batch:NoSchedule` |

Pod `api` needs:

```yaml
resources:
  requests:
    cpu: "1500m"
    memory: "4Gi"
```

The Pod does not declare a toleration for taint `dedicated=batch`. During filtering:

1. **`node-a` is eliminated:** only `1000m` CPU and `2Gi` memory remain by requests, both insufficient.
2. **`node-b` is eligible:** `2000m` CPU and `5Gi` memory remain, with no taint blocking the Pod.
3. **`node-c` is eliminated:** plenty of resources, but has an untolerated `NoSchedule` taint.

Result: **`node-b` is the sole candidate**, so the Score stage has no competing choice. If an appropriate toleration were added, `node-c` could become a candidate; which node is selected then would depend on Score plugins and scheduler configuration.

This example illustrates two principles: **sufficient resources are necessary, not sufficient**; and **Filter determines the candidate set before Score chooses among candidates**.

## 5. Hands-on: observing a scheduling decision

Practice on a **lab cluster** with at least one `Ready` node and permissions to view Pods and edit node labels. Only modify labels on a node designated for the lab to avoid impacting workloads using labels in a shared cluster.

### 5.1. Create a Pod with a nodeSelector constraint

Create file `scheduler-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: scheduler-demo
  labels:
    app: scheduler-demo
spec:
  nodeSelector:
    lab.example.com/scheduler: "enabled"
  containers:
    - name: web
      image: nginx:1.27-alpine
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
```

The label `lab.example.com/scheduler=enabled` is a **mandatory** condition. To observe the Filter stage clearly, first ensure no node in the lab has this label/value pair:

```bash
kubectl get nodes -L lab.example.com/scheduler
kubectl apply -f scheduler-demo.yaml
kubectl get pod scheduler-demo -o wide
kubectl describe pod scheduler-demo
```

If no node matches the label, the Pod will not yet have a selected node. In the `Events` section of `kubectl describe pod`, you may see a message like:

```text
Warning  FailedScheduling  ...  0/N nodes are available:
N node(s) didn't match Pod's node affinity/selector
```

Actual messages vary by cluster and may list **multiple simultaneous reasons**; for example, nodes might also lack CPU or carry untolerated taints.

### 5.2. Make a node eligible

Replace `<TEN_NODE_LAB>` with the **name of a node dedicated to the lab**:

```bash
kubectl label node <TEN_NODE_LAB> lab.example.com/scheduler=enabled
kubectl get nodes -L lab.example.com/scheduler
kubectl get pod scheduler-demo -o wide
kubectl describe pod scheduler-demo
```

The scheduler gets a chance to retry. If that node has enough available requests and satisfies all other constraints, the Pod will be bound to the node. Observe the difference between:

- **Before assignment:** `NODE` is `<none>` in the Pod table; `spec.nodeName` has no value.
- **After assignment:** `NODE` shows the node name; `Events` usually shows `Normal / Scheduled`; kubelet takes over starting the container.

You can inspect the binding result directly:

```bash
kubectl get pod scheduler-demo -o jsonpath='{.spec.nodeName}'
kubectl get pod scheduler-demo -o yaml
```

If `spec.nodeName` is set yet the Pod is not `Running`, investigate events for image, volume, networking, or container runtime issues; it may no longer be a node-selection error.

### 5.3. Clean up lab resources

```bash
kubectl delete -f scheduler-demo.yaml
kubectl label node <TEN_NODE_LAB> lab.example.com/scheduler-
```

Only remove the label if you created it for this lab. **Do not run commands to change labels, taints, or cordon nodes in production** without assessing the impact on running workloads and new Pods.

## 6. Common scheduling conditions in manifests

### Selecting node groups with labels and preferences

`nodeSelector` fits when you only need exact label matches. `nodeAffinity` allows expressing "must belong to one of these groups" and "prefer this group if available."

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values: ["amd64", "arm64"]
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: workload-tier
                operator: In
                values: ["general"]
```

The snippet above is the **`spec` section of a Pod**: the Pod can only be placed on nodes whose architecture is in the list, while preferring nodes carrying `workload-tier=general`. `weight: 80` is a weight *within preferred node affinity*, not a guarantee of selection if other Score plugins have stronger influence.

### Avoiding concentrating replicas into one failure domain

For multi-replica Deployments, `topologySpreadConstraints` can limit Pod count skew across zones:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: api
```

This is also part of the **Pod `spec`**. It works when nodes carry matching topology labels and the selector matches the application's Pod labels. `DoNotSchedule` enforces the distribution constraint but can leave new replicas waiting if no valid placement exists. If availability of new replicas matters more than strict skew bounds, consider `ScheduleAnyway` and design priority levels accordingly.

### Storage and topology must align

Pods using PersistentVolumes constrained to a node/zone can hit `volume node affinity conflict` even when CPU and memory are sufficient. With a StorageClass using `volumeBindingMode: WaitForFirstConsumer`, volume selection/binding is coordinated with node placement to avoid provisioning a volume in an incompatible location. Do not work around volume errors by arbitrarily removing node affinity or moving volumes across zones without understanding data and topology.

## 7. Investigating Pending Pods: diagnostic workflow

Start with read-only commands:

```bash
kubectl get pods -A -o wide
kubectl describe pod <TEN_POD> -n <NAMESPACE>
kubectl get pod <TEN_POD> -n <NAMESPACE> -o yaml
kubectl get events -n <NAMESPACE> --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
kubectl describe node <TEN_NODE>
```

Follow this sequence to avoid fixing the wrong system layer:

1. **Check `spec.nodeName`.** If a node is already assigned, inspect container status, kubelet, and `Events`: `ImagePullBackOff`, failed volume mounts, or containers failing to start require different remediation than `FailedScheduling`.
2. **If no node is assigned, check `PodScheduled` and `Events`.** Look for `FailedScheduling`, how many nodes were filtered out, and specific reasons. Also check `schedulerName` and `schedulingGates` if expected events are absent.
3. **Compare Pod requirements against node state.** Inspect `requests`, `Allocatable/Allocated resources`, node labels, taints, `Ready`, `Unschedulable`, volume topology, and affinity/spread rules.
4. **Fix the root cause.** Adjust requests to match real needs, add eligible capacity, fix labels/affinity, add a toleration *only when the workload is actually permitted on that node group*, or intentionally adjust topology/volume policies.
5. **Re-observe scheduling.** The scheduler usually retries automatically after relevant updates. Confirm the Pod gets bound to a node, then keep monitoring until it reaches the desired application state.

| Signal in `Events` or Pod | Common interpretation | First check |
| --- | --- | --- |
| `Insufficient cpu` / `Insufficient memory` | Not enough resources by requests on eligible nodes | Pod requests, node `Allocatable` and `Allocated resources` |
| `didn't match Pod's node affinity/selector` | Node labels fail a hard constraint | `nodeSelector`, `nodeAffinity`, and existing node labels |
| `had untolerated taint` | Node carries a taint the Pod does not tolerate | Taints, tolerations, and workload isolation policies |
| `node(s) were unschedulable` | Node is cordoned or marked not to accept new Pods | `kubectl get nodes`, maintenance policy |
| `volume node affinity conflict` | Node location is incompatible with the volume | PV/PVC, StorageClass, zone, and topology |
| `Too many pods` | Maximum Pod limit on the node has been reached | Node Pod capacity/Allocatable and Pod count on node |
| `PodScheduled=False` with scheduling gate | Pod is intentionally waiting for gate removal | `spec.schedulingGates` and the gate-managing component |

A `0/N nodes are available` event usually **does not mean all N nodes are broken**; it is the number of nodes the scheduler evaluated that were **ineligible for this specific Pod**. Another Pod with different requests or constraints may still schedule normally.

## 8. Preemption, autoscaling, and limits to keep in mind

### When no node is eligible: can preemption help?

If a Pod has higher priority than running Pods, the scheduler may consider **preemption**: evicting some lower-priority Pods to free enough resources for the higher-priority Pod. Pod priority is typically expressed via `PriorityClass`.

Preemption is **not guaranteed to succeed**:

- It will not force a node to violate hard constraints such as missing required labels, untolerated taints, or incompatible volume constraints.
- There may be no set of lower-priority Pods whose eviction frees enough room; Pod termination also takes time.
- The scheduler tries to respect PodDisruptionBudgets when choosing victims, but PDB compliance during preemption is **best-effort**, not an absolute guarantee.

The `status.nominatedNodeName` field, when present, indicates a node *nominated* during processing; it is **not yet** the final binding result. Check `spec.nodeName` to confirm the assigned node.

### What does autoscaling do when the scheduler cannot place a Pod?

Three mechanisms are often mentioned together but have distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| `kube-scheduler` | Selects a node and binds an **existing Pod** to an eligible node. |
| Horizontal Pod Autoscaler (HPA) | Adjusts the **desired replica count** of a workload based on metrics/policies. |
| Cluster Autoscaler or equivalent node provisioner | Attempts to add/remove **node capacity** when workloads and policies allow. |

For example, HPA scales from 3 to 8 replicas, and the controller creates 5 more Pods. If current nodes lack resources or fail topology rules, the new Pods may wait in scheduling. A properly configured node autoscaling system can provision additional eligible nodes; then the scheduler places the pending Pods onto nodes. **The scheduler does not directly create new nodes.**

### Common false assumptions

- **"The node has plenty of free live CPU, why is the Pod still Pending?"** Because placement uses requests/Allocatable and other constraints, not just live CPU utilization.
- **"Adding a toleration guarantees the Pod will run on the tainted node?"** Not necessarily: a toleration only removes one obstacle; node selectors, resources, volumes, and topology still apply.
- **"Once a Pod has nodeName, it means it is Running?"** Not yet: binding completes before kubelet creates containers.
- **"When a new node joins, running Pods automatically move to it?"** Not automatically: normal scheduling applies when assigning a Pod; moving workloads requires recreating or evicting Pods appropriately.
- **"Increasing priority solves every FailedScheduling error?"** No: preemption cannot bypass hard constraints and must be able to free sufficient resources.

## 9. Safe operational principles

1. **Declare requests based on measurements.** Requests set too low cause runtime contention; too high increases Pending Pods or wastes cluster utilization. Coordinate requests, limits, and autoscaling with workload characteristics.
2. **Reserve hard constraints for truly mandatory requirements.** CPU architecture, data locality, security requirements, or failure domains can be hard conditions; placement preferences and cost optimization can often use soft preferences.
3. **Design taints/tolerations alongside labels/affinity.** Taints protect node groups from unintended workloads; affinity actively steers workloads to the right node groups.
4. **Ensure sufficient capacity within each topology domain.** Strict spread or anti-affinity rules can leave new Pods waiting even when the cluster still has resources in another domain.
5. **Investigate using events and live data before changing the cluster.** Prefer read commands first; carefully control the impact of uncordoning, altering taints, changing node labels, or raising priorities in shared environments.
6. **Verify two separate stages:** (a) the Pod has been assigned a node by the scheduler; (b) kubelet has successfully started the workload. This clarifies responsibility and points to the right troubleshooting tools.

## Summary

`kube-scheduler` turns a Pod's declarative requirements into a **node selection decision**. It filters out nodes that violate hard constraints, scores remaining nodes according to cluster strategy, and binds the Pod so kubelet can execute it. Scheduling success depends on **requests, node readiness, labels/affinity, taints/tolerations, topology, host ports, and storage**, and cannot be deduced from a single CPU graph.

When a Pod is not running, the first key question is: **"Does the Pod have `spec.nodeName` yet?"** If not, start with scheduler events and Filter conditions. If it does, shift focus to kubelet, images, networking, volumes, and container status. This layered approach supports deploying, monitoring, and troubleshooting Kubernetes in line with desired-state principles and safe operations.
