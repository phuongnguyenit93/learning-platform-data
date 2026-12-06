# Pod Pending Due to Resource Shortage, Affinity, or Unready PVC

A Deployment may declare the right number of desired replicas while several Pods remain stuck in **Pending**, leaving the Service short on ready endpoints, slowing down rollouts, or causing an HPA to scale up replicas without increasing serving capacity. In Kubernetes, **Pod Pending** is not the name of a single root cause: it signals that the Pod has been accepted by the API Server but has not completed the preparation phase required to run its containers. Three very common root cause groups are **unable to find a Node with enough resources**, **unmatched placement constraints** (node selector/affinity, anti-affinity, taints), and **PersistentVolumeClaims (PVCs) not yet usable**.

This lesson belongs to the **Workload Troubleshooting** chapter and connects Kubernetes orchestration skills across Pods, Deployments, Services, scheduling, storage, autoscaling, and safe operations. The goal is to read scheduler signals accurately, identify blocking constraints, and choose a controlled remediation following the *desired state* principle.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a Pod **not yet scheduled** from a Pod **already assigned to a Node whose containers are not yet running**.
2. Find the root cause via `PodScheduled`, `.spec.nodeName`, `Events`, `kubectl describe pod`, and Node/PVC details.
3. Explain why the scheduler evaluates **resource requests and Node allocatable**, rather than using live CPU/RAM usage reported by `kubectl top` as its primary criterion.
4. Analyze `nodeSelector`, node/pod affinity, anti-affinity, topology spread, taints, and tolerations.
5. Distinguish a Pending PVC waiting for provisioning/binding from a `WaitForFirstConsumer` PVC waiting for a valid Node selection.
6. Choose verifiable remediations and avoid actions that risk storage data loss or break workload policies.

## 2. Where Does Pending Occur in the Pod Lifecycle?

Simplified flow:

```mermaid
flowchart TD
    A["API Server accepts Pod"] --> B{"Is spec.nodeName set?"}
    B -->|"No"| C["Scheduler filters Nodes<br/>by requests, affinity, taints, volumes..."]
    C --> D{"Eligible Node found?"}
    D -->|"No"| E["PodScheduled=False<br/>Pending / FailedScheduling"]
    E -->|"Cluster or Pod conditions change"| C
    D -->|"Yes"| F["Scheduler assigns Pod to Node"]
    B -->|"Yes"| G["Kubelet prepares Pod"]
    F --> G
    G --> H{"Volumes, images, and runtime ready?"}
    H -->|"No"| I["May stay Pending<br/>ContainerCreating / FailedMount / Pull error"]
    H -->|"Yes"| J["Containers start running<br/>Pod transitions to Running when appropriate"]
```

**Key point:** `STATUS` in `kubectl get pods` output is a summary display string showing a reason or container state; it does not always match the `status.phase` field. A Pod with `status.phase: Pending` may have **not yet been assigned a Node by the scheduler**, or **already been assigned a Node** while kubelet is still pulling images, attaching volumes, or creating containers.

To classify:

| Indicator | Interpretation | Where to Investigate Next |
|---|---|---|
No `.spec.nodeName`; `PodScheduled=False`, reason `Unschedulable` | Scheduler has not found a Node meeting all constraints | `FailedScheduling`, resource requests, affinity, taints, PVC |
Has `.spec.nodeName`; `PodScheduled=True`; container in `ContainerCreating` | Scheduling finished; kubelet is preparing the Pod | `FailedMount`, `FailedAttachVolume`, image pull, CNI, runtime |
`PodScheduled=False`, reason `SchedulingGated` | Pod has `spec.schedulingGates` and is not yet in the scheduling queue | Who adds/removes the scheduling gate; do not assume CPU shortage |
ReplicaSet/Deployment reports `FailedCreate` and **no Pod exists** | API admission may have rejected Pod creation (quota, policy…) | `kubectl describe rs`, namespace ResourceQuota/LimitRange, admission |

Do not modify CPU requests or PVCs immediately upon seeing `Pending`. First, determine whether the Pod is stuck **before or after** the Node assignment step.

## 3. Fast Evidence-Based Triage Workflow

Assume the workload is named `web` in namespace `demo`. Replace `<pod-name>` with the actual Pod name:

```bash
# View Pods, assigned Nodes (if any), and container statuses.
kubectl get pods -n demo -o wide
kubectl get pod <pod-name> -n demo -o yaml

# First place to read: Conditions and Events at the bottom.
kubectl describe pod <pod-name> -n demo

# Events ordered by time; older events may have expired.
kubectl get events -n demo --sort-by=.lastTimestamp

# Also inspect the controller if the Pod belongs to a Deployment.
kubectl describe deployment web -n demo
kubectl get rs -n demo
```

In the YAML/describe output, focus on:

- `spec.nodeName`: empty usually means no Node has been assigned yet.
- `status.conditions` with `type: PodScheduled`: `status`, `reason`, `message`.
- `Warning  FailedScheduling` Events emitted by the scheduler: explain why Nodes were filtered out.
- Fields `spec.containers[].resources.requests`, `spec.initContainers`, `spec.nodeSelector`, `spec.affinity`, `spec.tolerations`, and `spec.volumes`.
- If a PVC is present, the claim name in `spec.volumes[].persistentVolumeClaim.claimName`.

An example event may look like:

```text
Warning  FailedScheduling  default-scheduler
0/4 nodes are available:
2 Insufficient cpu,
1 node(s) didn't match Pod's node affinity/selector,
1 node(s) had volume node affinity conflict.
```

It does **not** say all four Nodes lack CPU. Two Nodes lack CPU, one Node fails affinity, and one Node has a volume topology conflict. The scheduler needs to find **at least one Node satisfying all conditions simultaneously**. Fixing one isolated constraint may still leave the Pod unscheduled if other constraints exclude every remaining Node.

Note: Counts and exact wording in Events depend on the Kubernetes version, scheduler plugins, and cluster configuration. If old Events are missing, review Pod conditions and newer Events; avoid guessing based on an expired message.

## 4. Cause Group 1 — Insufficient Resources for the Pod

### 4.1. The Scheduler Matches Requests Against Allocatable

The Kubernetes scheduler evaluates a Pod's resource requests against the **allocatable resources** on each Node after subtracting what is already requested by other Pods. A Node's `capacity` does not mean all of it can be handed to workloads, because the OS, kubelet, and system services require reserved headroom.

Example for a single Node:

| CPU Metric | Value |
|---|---:|
Node allocatable | `2000m` |
Sum of CPU requests of already-scheduled Pods | `1650m` |
Remaining available for scheduling by simple arithmetic | `350m` |
New Pod's CPU request | `500m` |

The new Pod **does not fit on this Node** because `500m > 350m`, even if the Node is only actively using `250m` CPU at that moment. `kubectl top nodes` measures current usage, whereas scheduling decisions rely on **requests**, Node conditions, and scheduler plugins. CPU/memory *limits* govern runtime enforcement; they do not replace resource *requests* during Pod placement.

```bash
# Capacity, SchedulingDisabled flag, labels, and Node conditions.
kubectl get nodes -o wide
kubectl describe node <node-name>

# Inspect Allocatable and Allocated resources on the Node.
kubectl get node <node-name> -o yaml
kubectl describe node <node-name>

# Only for comparing actual utilization; not the scheduler's requests table.
kubectl top nodes

# View resources declared by the workload.
kubectl get deployment web -n demo -o yaml
kubectl get pod <pod-name> -n demo -o yaml
```

In `kubectl describe node`, the `Allocated resources` section shows requests/limits declared by Pods managed on that Node. You may need to inspect other Nodes too because the scheduler picks a Node **per individual Node**—it cannot pool "free CPU" across the cluster to split one Pod across multiple Nodes.

### 4.2. Easily Overlooked Details

- **Every container has requests:** the scheduler sums requests across regular containers in the Pod; sidecars, agents, and auxiliary containers all count.
- **Init containers can raise the effective request:** for regular init containers, the scheduler takes the maximum request among init containers per resource compared to the sum of app container requests, plus overhead if applicable. Restartable init-container sidecars follow separate accounting rules; do not always assume you just add every request together.
- **Not only CPU/RAM:** `ephemeral-storage`, maximum Pods per Node, GPUs/extended resources, and Pod overhead can also block scheduling.
- **Node conditions and taints:** a Node that is `NotReady`, `DiskPressure`, `MemoryPressure`, `PIDPressure`, or cordoned (`cordon`) may refuse new Pods even with plenty of CPU.
- **Quotas behave differently:** a `ResourceQuota` normally rejects Pod creation at admission when exceeded, causing an error at the controller and possibly **producing no Pending Pod at all**; do not lump every quota failure into `FailedScheduling`.

Example manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          resources:
            requests:
              cpu: "750m"
              memory: "512Mi"
            limits:
              cpu: "1500m"
              memory: "1Gi"
```

This configuration illustrates how to read the relationship between requests and limits; **do not arbitrarily reduce requests** just to get a Pod out of Pending. If requests are lowered below real load requirements, too many Pods may co-locate on a Node, causing resource contention and instability.

### 4.3. Remediation Options

1. **Right-size requests** using real measurements under reasonable peak load, memory requirements, JVM/runtime settings, and headroom; evaluate the impact of any change.
2. **Increase Node/pool capacity** or fix Node autoscaler configuration if supported by your infrastructure. A cluster autoscaler can only scale out if a Node group matches the selectors, taints, volume topology, and system limits.
3. **Reduce contention** by adjusting replicas/rollout strategy or moving other workloads off the pool if policy permits.
4. **Investigate specialized resources**: if the Event says `Too many pods`, `Insufficient ephemeral-storage`, or `Insufficient nvidia.com/gpu`, adding CPU will not resolve the bottleneck.

An HPA can increase the **desired Pod count**, but it does not create eligible Nodes on its own. An HPA scaling up replicas when the cluster has no room for more Pods simply produces more Pending Pods; you must evaluate capacity at the Node layer as well.

## 5. Cause Group 2 — Selectors, Affinity, Anti-Affinity, and Taints

### 5.1. Hard Constraints vs. Soft Preferences

Kubernetes offers multiple mechanisms to specify where a Pod can run:

| Mechanism | Meaning | Can Cause Pod Pending? |
|---|---|---|
 `nodeSelector` | Requires Nodes to carry labels with matching values | Yes |
 `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` | Mandatory condition during scheduling | Yes |
 `nodeAffinity.preferredDuringSchedulingIgnoredDuringExecution` | Prefers matching Nodes; can fall back to other Nodes | Usually does not block scheduling alone |
 `podAffinity.requiredDuringSchedulingIgnoredDuringExecution` | Requires co-location within a topology with Pods matching labels | Yes |
 `podAntiAffinity.requiredDuringSchedulingIgnoredDuringExecution` | Requires avoiding the same topology as specific Pods | Yes |
 `topologySpreadConstraints` with `whenUnsatisfiable: DoNotSchedule` | Requires maintaining spread within `maxSkew` | Yes |
 Taint `NoSchedule`/`NoExecute` without a matching Pod toleration | Node rejects new Pods (or can evict existing Pods with `NoExecute`) | Yes |

Both `nodeSelector` **and** required node affinity must be satisfied if declared together. Within required node affinity, `nodeSelectorTerms` are combined with **OR**; `matchExpressions` within the same term are combined with **AND**. `IgnoredDuringExecution` means changing Node labels after a Pod is scheduled normally does not evict the Pod because of that affinity rule.

Example of a Pod constrained to run only on Nodes in a specific zone:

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
```

This is an **illustrative spec snippet**, not a complete Pod manifest. If no eligible Node has this zone label, the Pod is blocked. For workloads that do not strictly require that zone, you can consider switching to `preferredDuringSchedulingIgnoredDuringExecution`; if data or operational requirements depend on that zone, provision Nodes in the right zone instead of loosening constraints arbitrarily.

### 5.2. How to Inspect

```bash
kubectl get nodes --show-labels
kubectl get nodes -L topology.kubernetes.io/zone
kubectl describe node <node-name>

# Read nodeSelector, affinity, topologySpreadConstraints, and tolerations.
kubectl get pod <pod-name> -n demo -o yaml
kubectl describe pod <pod-name> -n demo
```

Compare Node labels against Pod requirements; remember to verify the Node is `Ready=True`, not cordoned, and has sufficient resources. Even a Node with matching labels cannot accept the Pod if it carries a taint the Pod does not tolerate.

Example of required anti-affinity avoiding two `app: web` Pods on the same hostname:

```yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: web
          topologyKey: kubernetes.io/hostname
```

If only two Nodes are eligible while the Deployment asks for three replicas, the third replica can stay Pending due to the anti-affinity rule. You can add more eligible Nodes or switch to a soft preference if availability and spread requirements permit; do not remove anti-affinity if it was designed for Node fault tolerance.

### 5.3. Taints Are Not Node Selectors

A taint is a property of a **Node**; a toleration is a condition on a **Pod** allowing the scheduler to bypass certain taints. A toleration **does not guarantee** the Pod will be placed on that Node; all resource, affinity, and volume constraints must still hold.

Example:

```text
Node taint:
dedicated=database:NoSchedule

Matching Pod toleration:
```

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: database
      effect: NoSchedule
```

If a regular application Pod is not supposed to run on a pool dedicated to databases, **do not** add a toleration just to "fix Pending". Check workload isolation intent, pool labels, and operations team policies.

### 5.4. Topology Spread and Per-Zone Capacity

A Deployment can use `topologySpreadConstraints` to distribute replicas across zones/hostnames. When `DoNotSchedule` is set, the scheduler rejects a Node if placing the Pod would violate `maxSkew` as defined by the topology spread configuration. If one zone has no eligible Nodes left or lacks topology labels, a Pod may stay Pending even while Nodes in other zones still have resources. When investigating, check the number of valid domains, `topologyKey`, `labelSelector`, `minDomains` if present, and `nodeAffinityPolicy`/`nodeTaintsPolicy` settings if configured.

**Principle:** Fix the actual blocking condition; relax hard constraints only after understanding the workload's availability, fault isolation, data locality, and compliance intent.

## 6. Cause Group 3 — PVC Not Yet Provisioned or Incompatible with Node

### 6.1. From PVC to PV and StorageClass

When a Pod references a PVC, Kubernetes must ensure a volume matches both storage requirements and placement constraints. Each object has a distinct role:

- **PersistentVolumeClaim (PVC):** the workload's volume request, specifying size, access modes, and StorageClass.
- **PersistentVolume (PV):** an existing or dynamically provisioned volume resource.
- **StorageClass:** defines the provisioner, parameters, and binding mode such as `Immediate` or `WaitForFirstConsumer`.
- **CSI driver / provisioner:** integrates with the storage system to create, attach, or mount volumes depending on type.

Inspection commands:

```bash
kubectl get pvc -n demo
kubectl describe pvc <claim-name> -n demo
kubectl get pv
kubectl get storageclass
kubectl get storageclass <storage-class-name> -o yaml

# Confirm which PVC the Pod actually references.
kubectl get pod <pod-name> -n demo -o yaml
kubectl describe pod <pod-name> -n demo
```

For a `Pending` PVC, carefully read the **Events** section in `kubectl describe pvc`. Common issues include a missing StorageClass, failing provisioner/CSI controller, insufficient quota/capacity, an access mode or selector with no matching PV, or unsatisfiable topology constraints.

Illustrative PVC example:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: demo
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 10Gi
```

If the cluster **does not have** a `fast-ssd` StorageClass or its provisioner is unhealthy, the PVC cannot be provisioned. Never guess class names from examples; always check `kubectl get storageclass` in the real cluster.

### 6.2. `Immediate` vs. `WaitForFirstConsumer`

| Binding Mode | When Volume Selection or Provisioning Occurs | Diagnostic Consequence |
|---|---|---|
 `Immediate` | Binding/provisioning happens when the PVC is created, without waiting for a Pod to pick a Node | An unbound PVC can block scheduling with `pod has unbound immediate PersistentVolumeClaims` |
 `WaitForFirstConsumer` | Volume binding/provisioning is coordinated with the scheduler choosing a Node for a Pod using the PVC | A PVC staying `Pending` for a while can be **normal**; inspect Pod, Node topology, and Events together |

`WaitForFirstConsumer` is especially useful for topology-constrained volumes, such as cloud disks that must be provisioned in the same zone as the Node slated to run the Pod. Scheduling and binding interact bidirectionally: a Node valid for CPU/affinity can still be rejected if incompatible with the volume's topology.

```mermaid
flowchart TD
    A["Pod references PVC"] --> B{"Which mode on StorageClass?"}
    B -->|"Immediate"| C["Provision/bind PVC first"]
    C --> D{"Is PVC Bound?"}
    D -->|"No"| E["Read PVC Events<br/>StorageClass, quota, CSI, PV matching"]
    D -->|"Yes"| F["Scheduler evaluates Node and volume constraints"]
    B -->|"WaitForFirstConsumer"| G["Scheduler evaluates Node, topology,<br/>affinity, and PVC needs"]
    G --> H{"Feasible Node + volume?"}
    H -->|"No"| I["Read both Pod FailedScheduling<br/>and PVC Events"]
    H -->|"Yes"| J["Select Node and coordinate provision/bind"]
    J --> F
```

With `WaitForFirstConsumer`, **do not** conclude the CSI driver is broken just because the PVC stays `Pending` before a Pod consumes it. Conversely, if a Pod stays Pending for a long time, the scheduler reports `volume node affinity conflict`, or the provisioner logs errors, address the specific constraint. Avoid setting `spec.nodeName` directly to "force" a Pod onto a Node under this mode because it can bypass the scheduler's volume binding logic; use standard scheduling mechanisms like `nodeSelector`/affinity if placement truly must be pinned.

### 6.3. Recognizing Post-Scheduling Storage Errors

If `.spec.nodeName` is populated and `PodScheduled=True`, yet Events report `FailedMount` or `FailedAttachVolume`, the problem lies in the **kubelet/CSI volume preparation stage after Node assignment**. Investigate volume attachment, the driver, node plugins, attachment limits, PV/PVC state, and CSI error details; this is no longer a case of the scheduler failing to find a Node.

Regarding access modes: `ReadWriteOnce` (RWO) typically allows a volume to be mounted read-write by **a single Node**, not necessarily only one Pod if Pods share the same Node. `ReadWriteOncePod` specifically targets single-Pod access where supported by CSI/Kubernetes. Do not change access modes arbitrarily to fix `Pending`; understand the backend storage capabilities first.

**Data safety warning:** Do not delete PVCs/PVs, alter reclaim policies, or swap StorageClasses arbitrarily to "clear" errors. Depending on the reclaim policy and storage backend, deletion can cause data loss. Many attributes of an existing PVC are immutable; migrating to a new PVC requires a backup/restore plan and verification.

## 7. Decision Table Based on Observed Events

| Event / Symptom | Likely Cause | Immediate Check | Remediation Direction |
|---|---|---|---|
 `Insufficient cpu`, `Insufficient memory` | Requests do not fit within remaining allocatable on eligible Nodes | `describe pod`, `describe node`, container/init container resources | Right-size requests using metrics, add matching Node/pool capacity |
 `Too many pods` | Pod-per-Node limit reached (may relate to network/CNI config) | Scheduled Pod count, Node allocatable `pods` | Add Nodes/adjust limits by design, not just CPU |
 `didn't match Pod's node affinity/selector` | Wrong labels, overly strict selector/required affinity | Node labels and Pod spec | Fix labels/selectors per policy or add matching Nodes |
 `had untolerated taint` | Node pool is tainted and Pod lacks toleration | `describe node`, `spec.tolerations` | Target the right pool or add approved tolerations |
 `didn't match pod anti-affinity rules` | Constraint forbids co-location with other Pods in topology | `podAffinity`/`podAntiAffinity` selectors, eligible Node count | Add topology/capacity or consider soft preference |
 `didn't match pod topology spread constraints` | Cannot satisfy topology skew | Zone/hostname labels, `maxSkew`, available domains | Fix labels, add capacity in missing domains, or adjust policy |
 `pod has unbound immediate PersistentVolumeClaims` | Immediate-mode PVC is not yet `Bound` | `describe pvc`, StorageClass, PV/CSI Events | Restore provisioning/binding, check class, quota, access modes |
 `volume node affinity conflict` | PV/volume is only usable in another Node topology | PV nodeAffinity, Pod affinity, Node topology | Schedule Pod in the right topology or plan volume migration/provisioning |
 `FailedMount`/`FailedAttachVolume` with Node assigned | Kubelet/CSI failed to complete mount/attach | Pod Events, CSI driver, volume attachments | Investigate post-scheduling storage path |
 No Pod created; ReplicaSet `FailedCreate` | Admission, policy, quota, LimitRange, or invalid spec | `describe rs`, controller Events, quota | Fix Pod creation requirements; not scheduler-induced Pod Pending |

The messages above are **common patterns**, not an exhaustive list, and exact wording varies across Kubernetes versions.

## 8. Three Sample Diagnostic Scenarios

### Scenario A — Low CPU Usage Yet Scheduler Rejects Pod

**Observation:** `kubectl top nodes` shows only 20% CPU utilization, yet the new Pod reports `0/3 nodes are available: 3 Insufficient cpu`.

**Analysis:** Each Node may already have nearly all its allocatable CPU **reserved by requests** of existing Pods. 20% actual usage does not reflect what the scheduler is allowed to commit. Inspect `kubectl describe node` and the new Pod's `resources.requests`, including sidecars/init containers. Decide between adding capacity and right-sizing requests with real data; **do not** raise `limits.cpu` hoping scheduling will succeed.

**Verification:** After the change, the Pod has `PodScheduled=True`, a valid `.spec.nodeName`, running containers, passing readiness, and increased `availableReplicas` on the Deployment.

### Scenario B — Node Constraint and Anti-Affinity Narrow Placement Together

**Observation:** A Deployment needs three replicas, `nodeSelector` restricts it to two Nodes in pool `frontend`, and required pod anti-affinity is set on `kubernetes.io/hostname`. Two Pods are Running; the third Pod is Pending.

**Analysis:** When Pods share the label matched by anti-affinity, each eligible hostname can host at most one Pod. Two Nodes can accommodate at most two replicas under this constraint regardless of spare CPU. Choose to **add eligible Nodes** when fault tolerance must be preserved, or consider soft affinity if policy allows.

**Verification:** `kubectl get pods -o wide` shows Pods distributed across eligible Nodes; the `FailedScheduling` Event for that constraint stops recurring.

### Scenario C — Pending PVC with `WaitForFirstConsumer`

**Observation:** A Pod in namespace `demo` and PVC `app-data` are both Pending. The StorageClass specifies `volumeBindingMode: WaitForFirstConsumer`.

**Analysis:** You cannot yet conclude CSI is broken. Check Pod Events first: do only Nodes in `zone-a` satisfy node affinity while that zone's pool is out of resources? The volume cannot be provisioned/bound to a valid Node until the scheduler finds a feasible placement. If Pods/Nodes are eligible yet binding still stalls, inspect PVC Events and the provisioner/CSI controller.

**Verification:** The PVC transitions to `Bound` once provisioning/binding completes; the Pod is assigned to a topology-compatible Node, mounts successfully, and reaches container running and readiness. Never delete a PVC holding data just to retry.

## 9. Controlled Lab in a Test Cluster

This lab intentionally creates an unschedulable Pod by requiring a nonexistent Node label. Run it only in a **test cluster or namespace** you are authorized to manage. Before starting, verify that no Node has the label `training.example.com/scheduler-lab=unmatched-value`.

```bash
kubectl get nodes --show-labels
kubectl create namespace pending-lab
```

Create `pending-affinity.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: affinity-blocked
  namespace: pending-lab
  labels:
    app: pending-demo
spec:
  nodeSelector:
    training.example.com/scheduler-lab: unmatched-value
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
```

Execute:

```bash
kubectl apply -f pending-affinity.yaml
kubectl get pod affinity-blocked -n pending-lab -o wide
kubectl describe pod affinity-blocked -n pending-lab
kubectl get events -n pending-lab --sort-by=.lastTimestamp
```

Expected result: the Pod has no Node, `PodScheduled=False`, and Events mention Nodes not matching the selector/affinity. Inspect Pod conditions to verify the exact cause. To observe recovery, delete **only the test Pod**, remove the `nodeSelector` block from the file, recreate the Pod, and verify Node assignment, `PodScheduled`, and container state. Updating `nodeSelector` directly on an existing Pod may be rejected by the API because many `spec` fields are immutable; in a real Deployment, the change goes in `spec.template` so the controller creates new Pods.

```bash
# Run after completing observation or recovery.
kubectl delete pod affinity-blocked -n pending-lab --ignore-not-found
kubectl delete namespace pending-lab
```

Only delete the `pending-lab` namespace if it was newly created for this lab and contains no resources belonging to others. If the namespace existed beforehand, delete only the lab resources.

## 10. Operational Runbook When Pending Pods Degrade Serving Capacity

When an incident occurs in a user-facing environment, prioritize restoring Service capacity in a controlled manner:

1. **Confirm impact:** How many `availableReplicas` is the Deployment missing compared to `spec.replicas`? Does the Service still have ready endpoints? Are latency, request errors, or traffic increasing? A Pending Pod during a rollout may cause no outage if old replicas remain ready.
2. **Read scheduler evidence:** Record `PodScheduled`, `nodeName`, `FailedScheduling`, and start time. Rely on actual reasons rather than guessing from utilization.
3. **Classify the issue:** Requests/allocatable; labels, affinity, taints, topology; or PVC binding/provisioning. If a Node is already assigned, pivot to kubelet/CSI/image diagnostics.
4. **Assess change impact:** If adding Nodes, check Node pools with the right labels/taints/zones; if tuning requests, evaluate real load; if changing affinity, assess availability; if touching PVCs, prioritize data preservation.
5. **Change via source config:** For Pods managed by Deployment/StatefulSet, update the manifest/Helm/GitOps or controller Pod template following change procedures rather than editing a Pod about to be replaced. For PVCs and StatefulSets, factor in immutability, data, migration strategy, and rollback.
6. **Verify across layers:** Pod scheduled, containers running, readiness passing, Available replicas rising, and Service actually serving requests successfully. Continue monitoring Events, Pending Pod count, PVC status, Node pools, and HPA.

Post-fix verification commands (substitute workload name if different):

```bash
kubectl get pods -n demo -o wide
kubectl get pvc -n demo
kubectl get deployment web -n demo
kubectl rollout status deployment/web -n demo
kubectl get events -n demo --sort-by=.lastTimestamp
```

If the rollout stalls, `kubectl rollout status` may continue waiting; re-read `describe pod`, `describe deployment`, and Events to find why. In emergencies, a rollback decision must also weigh schema/data compatibility and system change policies.

### Feeding Signals into Observability

Key Kubernetes dashboard/alert signals include: Pending Pod count per namespace/workload, `availableReplicas` vs. `spec.replicas`, Node conditions, requests/allocatable ratios, PVC phase, and scheduler events. **kube-state-metrics** exposes object state; **Prometheus/TSDB** retains history; **Metrics Server** shows near-real-time usage. However, state metrics **do not replace** `FailedScheduling` Events when pinpointing exact root causes.

Avoid triggering urgent pages just because a Pod stays Pending for a few seconds during a rollout. Tie alerts to real serving capacity, duration, Available replicas, or Service error rates. Low remaining Node headroom can also serve as a capacity-planning warning before users are affected.

## 11. Common Misconceptions

| Misconception | Key Fact to Remember |
|---|---|
 "CPU usage is still low, so CPU cannot be insufficient." | The scheduler checks requests vs. allocatable per Node; current usage does not directly govern placement. |
 "A Pending Pod definitely has no Node yet." | A Pod already assigned to a Node can remain Pending while kubelet prepares volumes/images/runtime. |
 "Just lower the CPU limit." | Limits do not resolve requests exceeding allocatable capacity. |
 "A toleration forces a Pod onto a tainted Node." | A toleration only permits bypassing the matching taint; affinity, resources, and storage still apply. |
 "Soft affinity preferences also block Pods." | `preferredDuringScheduling...` only influences Node scoring/order; `required...` fields are hard constraints. |
 "A Pending PVC always means the storage driver is broken." | With `WaitForFirstConsumer`, waiting for a Pod/Node is expected behavior. |
 "Deleting and recreating the PVC is a quick fix." | Can cause data loss or PV deletion depending on reclaim policy; verify root cause and data protection first. |
 "When HPA raises replicas, the cluster automatically has room." | HPA raises desired Pod count; Node autoscaling (if enabled) is a separate mechanism still bound by affinity, taints, and volumes. |

## 12. Self-Check Questions

**1.** A Node has `allocatable.cpu = 2` cores, already-scheduled Pods request `1700m`, and a new Pod requests `400m`. Current CPU usage is only `200m`. Does the new Pod fit on this Node by CPU?  
**Answer:** No, by simple requests arithmetic: `300m` remains, which is less than `400m`. Check other Nodes and the remaining scheduling constraints.

**2.** `PodScheduled=True`, `nodeName=worker-2`, and Events show `FailedMount`. Should you change node affinity first?  
**Answer:** No. The Pod has already been assigned to a Node; investigate volume attachment/mount, CSI, and Pod/PVC/PV Events.

**3.** A Deployment wants 4 replicas, uses hard anti-affinity of one Pod per hostname, and only 3 hostnames satisfy the other constraints. Why is the fourth replica Pending?  
**Answer:** There are not enough eligible Nodes to satisfy the hard constraint. Add matching Nodes or weigh the anti-affinity policy against fault-tolerance goals.

**4.** A PVC using `WaitForFirstConsumer` stays Pending when no Pod uses it yet. Is it right to conclude CSI is broken?  
**Answer:** No. Binding/provisioning waits for a consuming Pod and Node selection. If it remains stuck once a Pod exists, inspect both Pod Events and PVC Events.

**5.** An Event reports `Insufficient memory` on some Nodes and `volume node affinity conflict` on others. Will adding RAM to any arbitrary Node definitely fix it?  
**Answer:** Not necessarily. The Node receiving extra RAM must also match the volume topology and all other constraints.

## 13. Key Takeaways

- Start with **`PodScheduled` + `nodeName` + `FailedScheduling`**, then choose the investigation branch.
- **Requests/allocatable govern resource scheduling**; `kubectl top` shows usage for comparison and right-sizing.
- **Selectors, affinity, anti-affinity, topology spread, and taints are evaluated together**; failing just one hard constraint disqualifies a Node.
- **PVCs tie into scheduling via StorageClass, binding mode, and volume topology**. `Immediate` and `WaitForFirstConsumer` require different diagnostic steps.
- Every change must preserve the workload's **availability, data integrity, and operational safety**; afterward, verify from Pod state all the way to actual Service serving capability.
