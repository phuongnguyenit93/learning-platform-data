# Version-Dependent Support for Pod-Level Resources and In-Place Resource Resizing

> **Chapter: Compute Resources.** This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: mastering how Kubernetes orchestrates Pods, Deployments, and Services alongside networking, storage, scheduling, RBAC, and autoscaling; and practicing deploying, updating, monitoring, and troubleshooting cluster workloads under **desired state** and safe operations principles. It focuses on two capabilities that must not be conflated: **declaring a CPU/memory budget at the Pod level** and **resizing a running Pod's resources without replacing the Pod**. Availability of each capability depends on Kubernetes version, feature gates, node/runtime, resource types, and operational policy.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish `spec.containers[].resources` from `Pod.spec.resources`, including the roles of requests, limits, and supported resource types.
2. Look up alpha/beta/stable milestones for `PodLevelResources`, `InPlacePodVerticalScaling`, and `InPlacePodLevelResourcesVerticalScaling`, and understand why API, feature gate, and kubelet support must each be verified separately.
3. Explain how the scheduler, kubelet, and cgroups handle a Pod-level budget vs. per-container limits.
4. Perform container CPU/memory updates via the **Pod `/resize` subresource** on supported clusters, and track `spec`, `status`, and `PodResizePending`/`PodResizeInProgress` conditions.
5. Distinguish **container-level** resizing from **Pod-level budget** resizing; understand `resizePolicy`, restarts, QoS, insufficient node capacity, and OS limits.
6. Choose between **in-place resizing** and **editing the Pod template to roll out replacement Pods** when working with Deployments, StatefulSets, HPA/VPA, or GitOps.
7. Practice manifests and `kubectl` commands with pre-write safety checks.

## 1. Three Similar-Looking Operations That Are Not the Same

Suppose a Pod has containers `api` and `log-agent`. Initially each container has its own request/limit; later the team sees `api` needs more CPU without dropping active connections.

Three distinct courses of action exist:

| Approach | Target configuration | Meaning | Disruption likelihood |
|---|---|---|---|
| **Container-level resources** | `spec.containers[].resources.requests/limits` | Allocates CPU/memory per container; widely used across Kubernetes versions. | Editing a Deployment Pod template normally triggers a rollout creating new Pods. |
| **Pod-level resources** | `spec.resources.requests/limits` in **PodSpec** | Sets a shared budget for the Pod, letting containers draw from spare headroom within the overall cap. | Declaring this at Pod creation does not automatically allow resizing an already-running Pod. |
| **In-place resource resize** | Patching the **Pod `/resize` subresource** | Requests kubelet to change container CPU/memory or Pod-level budget **on the existing Pod**, when supported. | Can avoid Pod replacement, though it may trigger a **container** restart, be deferred, or be rejected. |

**Common mistake:** seeing `Pod.spec.resources` accepted by the API and assuming `kubectl edit pod` can raise CPU on a running Pod. **Pod-level resource declaration** and **in-place resizing** have **separate feature gates and release milestones**.

```mermaid
flowchart TD
    A["Want to change workload resources"] --> B{"Creating a new Pod or editing a running Pod?"}
    B -->|"Create Pod"| C["Use container resources<br/>or Pod.spec.resources if supported"]
    B -->|"Running Pod"| D{"Does cluster support Pod /resize?"}
    D -->|"No"| E["Edit controller Pod template<br/>and roll out replacement Pods"]
    D -->|"Yes"| F{"Which level to resize?"}
    F -->|"Container CPU/memory"| G["InPlacePodVerticalScaling"]
    F -->|"Pod-level CPU/memory"| H["InPlacePodLevelResourcesVerticalScaling<br/>and prerequisites"]
    G --> I["Verify conditions and live resources"]
    H --> I
```

During practice, **never attempt to alter resources by manually editing status or node kubelet/cgroup state**. Kubernetes must remain the source of desired state; kubelet and the runtime enforce limits.

## 2. Version Compatibility Matrix: Reading Feature States Accurately

The milestones below follow upstream Kubernetes documentation through **v1.37**. Feature state describes **upstream capability only**; managed clusters may run older versions, custom gate settings, unsupported runtimes, or restrictive admission policies. Always anchor decisions to your **actual cluster version**.

| Capability | v1.27–v1.31 | v1.32 | v1.33 | v1.34 | v1.35 | v1.36–v1.37 |
|---|---|---|---|---|---|---|
| **Per-container resources** `containers[].resources` | Standard usage | Standard usage | Standard usage | Standard usage | Standard usage | Standard usage |
| **Pod-level resources** `PodLevelResources` | Not upstream as this feature | **Alpha**, default off | **Alpha**, default off | **Beta**, default on | **Beta**, default on | **Beta**, default on |
| **Container CPU/memory in-place resize** `InPlacePodVerticalScaling` | **Alpha from v1.27**, default off | **Alpha**, default off | **Beta**, default on | **Beta**, default on | **Stable**, locked on | **Stable**, locked on |
| **Pod-level budget in-place resize** `InPlacePodLevelResourcesVerticalScaling` | Not available | Not available | Not available | Not available | **Alpha**, default off | **Beta from v1.36**, default on |
| **Pod-level resource managers/NUMA** `PodLevelResourceManagers` | Not available | Not available | Not available | Not available | Not available | Alpha v1.36; Beta v1.37 (default off), verify separately |

**Key milestones:**

- **v1.32:** Pod-level resource budget introduced as alpha; requires enabling `PodLevelResources` and verifying all components; not on by default.
- **v1.34:** `PodLevelResources` reaches beta, enabled by default upstream. `Pod.spec.resources` can be declared on compliant clusters.
- **v1.35:** `InPlacePodVerticalScaling` for **container** CPU/memory reaches stable; the gate is locked and can no longer be disabled via gate flags.
- **v1.36:** **Pod-level** in-place resize reaches beta enabled by default under gate `InPlacePodLevelResourcesVerticalScaling`, still subject to controller/node/runtime conditions.
- **v1.37:** Pod-level resource scope remains CPU, memory, hugepages; core in-place resizing still supports **CPU and memory**, with container-type and node limits.

**Never infer backward or sideways:** "Kubernetes v1.35 supports in-place resize" does **not** mean v1.35 supports Pod-level budget resizing without enabling its separate alpha gate. Likewise, `PodLevelResources` support in v1.34 does **not** make every PodSpec resource field mutable on a running Pod.

### 2.1 Feature State vs. Feature Gate

- **Alpha:** normally disabled by default, API/behavior subject to change, unsuitable for production defaults.
- **Beta:** normally enabled by default upstream, yet **no guarantee** every CRI, OS, and cluster policy combination supports it.
- **Stable:** API/behavior has stabilized upstream; you must still verify nodes, quotas, runtimes, unsupported resource types, and OS constraints.
- **Feature gate:** configuration flag on Kubernetes components, e.g., `PodLevelResources`, `InPlacePodLevelResourcesVerticalScaling`. Must be enabled across all relevant components per version docs.
- **Locked gate:** with `InPlacePodVerticalScaling` stable from v1.35, setting the gate to `false` no longer disables the capability as it did in alpha.

On clusters with mixed node versions, **never rely solely on `kubectl version --client`**. Verify API server version, kubelet versions on target nodes, provider-managed feature gates, and **test with a lab Pod**.

## 3. Container-Level Resource Requests and Limits

Traditional Pods declare resources per container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: container-budget-example
  namespace: compute-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 30; done"]
      resources:
        requests:
          cpu: "150m"
          memory: "96Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
    - name: agent
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 30; done"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
```

This example has **two concurrent containers**:

- Standard total CPU request is 150m + 50m = **200m**, total memory request = **128Mi** for regular app containers, excluding init containers, Pod overhead, or special rules.
- Per-container CPU/memory limits enforce at container level; CPU limits can cause **throttling**, and exceeding memory limits can trigger **OOM kill**.
- The scheduler inspects **requests** when finding node space; low live CPU usage never guarantees a large request will schedule.
- Total Pod requests with init containers, sidecars, and overhead **are not always simple addition**. Consult effective Pod request rules for complex Pod structures.

**Units to keep straight:** `100m` CPU = 0.1 CPU; `100Mi` memory is 100 mebibytes. `500m` CPU is not 500 CPUs. For memory, `M` and `Mi` differ; `400m` memory **does not** mean 400Mi.

### 3.1 Requests, Limits, and QoS

| Field | Where used? | Practical effect |
|---|---|---|
| `requests.cpu` | Scheduling; CPU sharing under contention | Affects Pod placement and weighted CPU shares. |
| `limits.cpu` | Linux runtime/kernel cgroups | Caps CPU time; excess demand typically throttles rather than OOMing. |
| `requests.memory` | Scheduling and part of memory protection behavior depending on OS/runtime | Not a strictly reserved "hard-pinned" physical RAM slice. |
| `limits.memory` | Linux runtime/kernel cgroups | Exceeding cap can cause OOM kill; apps need headroom. |
| `status.qosClass` | Guaranteed/Burstable/BestEffort assigned at Pod creation | Influences resource-shortage handling; in-place resizing cannot arbitrarily change QoS class. |

Values remain subject to **LimitRange**, **ResourceQuota**, Pod overhead, init container requests, and admission policies. Valid YAML does not guarantee admission or kubelet accepts the resource spec.

## 4. Pod-Level Resources: A Shared Budget for the Pod

With `PodLevelResources`, place `resources` **directly under `Pod.spec`**, at the same level as `containers`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-budget-demo
  namespace: compute-lab
spec:
  resources:                # Pod-level; not Pod.spec.containers[].resources
    requests:
      cpu: "300m"
      memory: "256Mi"
    limits:
      cpu: "800m"
      memory: "512Mi"
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 30; done"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
    - name: helper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 30; done"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "300m"
          memory: "128Mi"
```

The **Pod-level** section defines a 300m CPU request / 800m limit and 256Mi memory request / 512Mi limit budget. Both containers still retain individual caps while able to share unused room within the shared Pod budget under runtime enforcement. Numbers here stay within Pod bounds for clean lab practice.

### 4.1 Precedence Rules When Declaring Both Levels

Under the Pod-level resources model on supported versions:

1. For **resource types declared at the Pod level**, Pod-level values take precedence when determining effective **Pod** request/limit; do not simply add Pod-level requests onto summed container requests.
2. Containers may still define **individual limits**; a container cannot arbitrarily exceed its own cgroup cap simply because the Pod has spare headroom.
3. Pod-level limit is the **aggregate boundary**; summed container limits may exceed the Pod limit because containers do not necessarily peak simultaneously. Individual container limits remain subject to API validation rules during resizing.
4. For **resource types omitted at Pod-level**, effective requests/limits continue using container/init container and overhead rules.
5. QoS and OOM scoring are influenced by both levels. Never mechanically apply legacy container-only QoS formulas once Pod-level resources are declared.

**Mental check:** Pod sets CPU request 300m while `app` requests 100m and `helper` 50m. The scheduler does not sum them to 450m simply because both layers specify requests; with CPU set at Pod-level, the Pod budget governs in supported models. Yet if `app` sets CPU limit 500m, it remains bounded by 500m even though the Pod limit is 800m.

### 4.2 Which Resource Types Support Pod-Level?

Through Kubernetes v1.37, `Pod.spec.resources` supports:

- `cpu`;
- `memory`;
- `hugepages-<size>`, when nodes/applications actually use huge pages.

**Do not** assume Pod-level support extends to `ephemeral-storage`, GPUs, or any extended resource merely because containers declare them. For GPUs/devices, use appropriate device plugin or Dynamic Resource Allocation mechanisms.

**Note:** hugepages follow specialized request/limit rules and are not overcommitted like CPU; they may be declared at Pod-level on supported versions, **yet do not belong to standard in-place resizing** in this guide.

### 4.3 OS and Resource Manager Constraints

- Per upstream v1.37 docs, **Pod-level resources do not support Windows Pods**. Never use these manifests by default on Windows nodes.
- When needing NUMA alignment, CPU Manager, Memory Manager, or Topology Manager, additionally verify `PodLevelResourceManagers` and runtime policy; **do not** assume Pod-level CPU/memory automatically applies container-level topology policies.
- `PodLevelResourceManagers` is a **separate** feature gate: alpha v1.36, beta v1.37 yet disabled by default in current gate tables. Beta `PodLevelResources` does not mean Pod-level NUMA management is enabled too.
- Verify kubelet support across **all eligible nodes** if the cluster spans mixed versions during upgrades.

### 4.4 Where Do Pod-Level Resources Go in a Deployment?

In a Deployment, the path is `Deployment.spec.template.spec.resources`, inside the **Pod template**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: compute-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      resources:
        requests:
          cpu: "300m"
          memory: "256Mi"
        limits:
          cpu: "800m"
          memory: "512Mi"
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "150m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
```

This manifest targets **clusters supporting Pod-level resources**. Editing `Deployment.spec.template.spec.resources` causes the Deployment to create a new revision and replacement Pods via RollingUpdate; **it does not automatically `/resize` running Pods in place**. Always distinguish updating controller templates from resizing live Pods.

## 5. Container-Level In-Place Resize: Changing CPU/Memory on a Running Pod

### 5.1 Why a Separate Subresource?

Before in-place resizing, updating app requests/limits meant editing a controller's Pod template (Deployment, StatefulSet, etc.) and replacing Pods. With `InPlacePodVerticalScaling`, certain CPU/memory fields can change on an **existing Pod** via the `pods/resize` API.

Flow:

```mermaid
sequenceDiagram
    participant O as Operator / automation
    participant API as API server
    participant K as Kubelet on node
    participant CRI as Container runtime / cgroup
    O->>API: PATCH Pod /resize (CPU/memory)
    API-->>O: Stores desired resources, increments generation
    K->>API: Watches updated Pod spec
    K->>K: Checks policy, capacity, QoS
    alt Executable now
        K->>CRI: Adjusts cgroup or restarts container per resizePolicy
        K->>API: Updates status resources / observedGeneration
    else Temporarily short on resources
        K->>API: PodResizePending: Deferred
    else Impossible on node
        K->>API: PodResizePending: Infeasible
    end
```

**Crucial point:** a **successful API patch** confirms only that desired state was saved, **not that kubelet finished applying it**. A Pod can reflect the new spec while runtime enforcement remains at the old allocation.

### 5.2 Example Resizable Pod

Save `container-resize.yaml` for a supported lab cluster. This example uses Guaranteed QoS: equal requests and limits for CPU and memory.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: container-resize-demo
  namespace: compute-lab
  labels:
    app: container-resize-demo
spec:
  containers:
    - name: sleeper
      image: registry.k8s.io/pause:3.9
      resizePolicy:
        - resourceName: cpu
          restartPolicy: NotRequired
        - resourceName: memory
          restartPolicy: RestartContainer
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
```

Meaning:

- `resizePolicy` sits **on the container**, not under `Pod.spec.resources`.
- `NotRequired` for CPU tells kubelet to try updating CPU **without restarting the container**, if runtime/platform allows.
- `RestartContainer` for memory allows restarting the container when resizing memory; the container remains in the **same Pod** where conditions allow.
- If `resizePolicy` is omitted for a resource, it defaults to `NotRequired`.
- Do not set `RestartContainer` on Pods with `spec.restartPolicy: Never` per API validation rules. Here the Pod uses default `restartPolicy: Always`.

### 5.3 Resizing CPU via `/resize`

Once the Pod is `Running`, raise CPU 100m → 200m in **both request and limit**, leaving memory untouched:

```bash
# WRITE COMMAND; run only in an authorized lab when cluster supports resize.
kubectl patch pod container-resize-demo -n compute-lab \
  --subresource=resize --type=merge \
  -p '{"spec":{"containers":[{"name":"sleeper","resources":{"requests":{"cpu":"200m"},"limits":{"cpu":"200m"}}}]}}'
```

This shows POSIX/Bash quoting; in PowerShell, adjust JSON escaping and line continuations accordingly. `kubectl --subresource=resize` requires a compatible client (upstream docs cite `kubectl >= v1.32`).

Because the Pod is Guaranteed, changing **request and limit together** preserves Guaranteed QoS; raising request to 200m while leaving limit at 100m is invalid, and changing QoS class via resize is unsupported.

### 5.4 Observing After Resize

```bash
kubectl get pod container-resize-demo -n compute-lab -o yaml
kubectl describe pod container-resize-demo -n compute-lab
kubectl get pod container-resize-demo -n compute-lab \
  -o jsonpath='{.status.containerStatuses[0].resources}'
kubectl get pod container-resize-demo -n compute-lab \
  -o jsonpath='{.status.containerStatuses[0].restartCount}'
```

Compare these fields:

| Source | Field | What it tells you |
|---|---|---|
| Desired | `spec.containers[0].resources` | New request accepted by the API. |
| Enforced/active | `status.containerStatuses[0].resources` | Resources kubelet reports actually applied to the container. |
| Allocation accounting | `status.containerStatuses[0].allocatedResources` if present | Allocation recorded by kubelet, primarily for scheduling/accounting. |
| Progress | `status.conditions` | Check `PodResizePending` / `PodResizeInProgress`, reasons, and messages. |
| Spec generation | `metadata.generation` and `status.observedGeneration` when supported | Confirms which spec generation kubelet observed. |
| Restarts | `restartCount`, `containerID`/`startedAt`, and logs | Confirms whether unexpected restarts happened. |

If `spec` shows 200m CPU yet `status.containerStatuses[].resources` still shows 100m, **do not report the resize complete**. Inspect conditions and Node events to see if it is `Deferred`/`InProgress` or `Infeasible`.

### 5.5 `PodResizePending` and `PodResizeInProgress` Conditions

| Condition/reason | Meaning | Action |
|---|---|---|
| `PodResizePending` / `Deferred` | Kubelet lacks immediate capacity; may retry once node resources free up. | Check allocatable, neighbor workloads, wait per SLO, or lower request/roll onto another node. |
| `PodResizePending` / `Infeasible` | Request cannot be satisfied on current node (e.g., exceeds node capacity). | Choose a feasible size or move workload via controlled Pod replacement/rollout. |
| `PodResizeInProgress` | Resize started and is actively being applied. | Monitor status and container health; do not equate API patch with completion. |
| Pending/in-progress conditions cleared, status matches new spec | Resize completed according to kubelet. | Verify metrics, QoS, throttling/OOM, and real request handling. |

Kubelet can retry `Deferred` resizes; depending on version and features, scheduler/preemption behavior for resizes varies. Never count on the scheduler automatically evicting other workloads to make room unless your cluster explicitly enables dedicated feature gates and `PriorityClass` policies.

## 6. In-Place Resizing of the Pod-Level Budget: A Distinct Feature

Once `PodLevelResources` is enabled, a Pod can declare an aggregate CPU/memory budget. However, **modifying that budget while the Pod runs** requires `InPlacePodLevelResourcesVerticalScaling` and matching version support.

This modifies `Pod.spec.resources`, **not** `spec.containers[].resources`.

### 6.1 Example: Resizing Pod-Level CPU

Suppose `pod-budget-demo` from Section 4 runs on a cluster supporting **Pod-level in-place resize** with initial `spec.resources`:

```yaml
spec:
  resources:
    requests:
      cpu: "300m"
      memory: "256Mi"
    limits:
      cpu: "800m"
      memory: "512Mi"
```

On a verified lab cluster, raise the Pod CPU budget:

```bash
# WRITE COMMAND. Run only after verifying gates, quotas, and node resources.
kubectl patch pod pod-budget-demo -n compute-lab \
  --subresource=resize --type=merge \
  -p '{"spec":{"resources":{"requests":{"cpu":"400m"},"limits":{"cpu":"1000m"}}}}'
```

This patches only **Pod-level CPU request/limit**, leaving `memory` and individual containers untouched. New values must still pass API validation, quotas, and capacity.

**Contrast with container resizing:** changing the Pod-level budget updates the aggregate Pod cap **without inherently requiring container restarts**. If you **also change** individual container resources, each container's `resizePolicy` still governs restarts.

### 6.2 Validating Pod vs. Container Constraints

Per v1.37 Pod-level resize documentation:

- Post-resize **Pod-level requests** must be **≥ the sum of corresponding container requests** per supported validation rules; e.g., requesting 100m Pod CPU when containers total 150m is invalid.
- For **Pod-level limits**, **each individual container's limit** cannot exceed the Pod limit, yet the **sum** of container limits **may** exceed the Pod limit to share idle capacity.
- For resource types not supporting resize, replace Pods via rollout instead of patching.
- QoS, container-type, node/OS, and resource manager constraints still apply.

In our example, `app` requests 100m and `helper` 50m, so a 400m Pod CPU request clears the 150m sum. `app` limit 500m and `helper` limit 300m are both ≤ the 1000m Pod limit.

### 6.3 Prerequisites in Newer Releases

In upstream v1.37, Pod-level resize documentation requires relevant feature gates, including:

- `PodLevelResources`;
- `InPlacePodVerticalScaling`;
- `InPlacePodLevelResourcesVerticalScaling`;
- `NodeDeclaredFeatures` and matching node/runtime support.

Even when gates default to on upstream, managed clusters may disallow customizing gates, include older incompatible nodes, or block changes via admission policies. Never treat `kubectl` version as sole proof. When running across multiple nodes, verify node compatibility and scheduling; otherwise stick to **controller template rollouts**.

## 7. Version Limits and Exceptions to Know Before Resizing

The resize capabilities described here apply primarily to **CPU and memory**; they do not make every Pod attribute mutable. This table highlights commonly overstated claims:

| Scenario | Safe conclusion | Why |
|---|---|---|
| **Raise CPU request/limit** | Possible in-place on supported versions; may still hit Deferred/Infeasible if node lacks capacity. | Controller/kubelet must honor allocation; cannot exceed allocatable freely. |
| **Lower CPU limit** | Can apply the tighter cap without replacing the Pod if policy permits. | App may suffer heavier throttling and latency spikes. |
| **Raise memory limit** | Possible in-place; check `resizePolicy` and runtime/app behavior. | Cgroup cap rises, yet JVM heaps or app caches do not auto-reconfigure. |
| **Lower memory limit** | High risk; no guarantee against OOM if usage is near/above target limit. | Kubelet performs best-effort checks, yet races and live memory pressure exist. |
| **Change QoS from BestEffort to Burstable** | Invalid resize operation. | An existing Pod's QoS is immutable after creation. |
| **Desynchronize Guaranteed request/limit** | Invalid or breaks QoS rules. | Guaranteed must keep requests=limits for CPU and memory. |
| **Resize ephemeral-storage, GPU, or hugepages** | Outside basic in-place CPU/memory scope. | Separate mechanics; hugepages declare Pod-level yet do not resize like CPU. |
| **Windows Pods** | Pod-level resources/in-place resize unsupported like Linux in upstream v1.37 scope. | OS and runtime differences. |
| **Static CPU/Memory Manager policy** | May block in-place resize. | Exclusively pinned/NUMA allocations cannot be mutated arbitrarily. |
| **Pods using swap** | Special restrictions on memory requests and `resizePolicy`. | Memory resize behavior is not guaranteed across all swap setups. |
| **Ephemeral containers** | Not resized by this mechanism. | Debug containers are not managed like regular app containers. |
| **Init containers** | Capabilities evolve between v1.35/v1.36/v1.37; verify version-specific docs. | Init container resize support evolved separately from regular containers. |

**Note on init containers:** in v1.36 guides, non-restartable init containers did not support in-place resize; v1.37 expanded support to certain **running** init containers while still disallowing `RestartContainer` policy on non-restartable init containers. Always verify exact version and gates, and never experiment on production init containers.

Additionally, v1.37 includes **separate** alpha gates for cases like resizing `emptyDir medium: Memory` or scheduler preemption for Deferred resizes. Never lump those into claims that "CPU/memory resize is stable," as extra gates are not necessarily enabled.

### 7.1 In-Place Resize Does Not Guarantee "Zero Disruption"

- Pod UID/IP can remain unchanged during in-place resize, **yet containers can still restart** if `resizePolicy` allows or the runtime/app hits errors.
- Changing CPU quotas can induce throttling and slow readiness probes.
- Lowering memory limits while heap is large can trigger `OOMKilled`; raising memory limits does not reconfigure JVM heap, app memory pools, or GC.
- A `Deferred` resize can linger; without timeouts or alerts, operators may mistake the new spec for the enforced limit.
- Node/runtime cgroup, OS, and policy constraints do not vanish just because the API server accepts `/resize`.

## 8. Lab Scenarios on a Lab Cluster

> **Never run write commands in production just to test new features.** Labs require an authorized lab cluster/namespace. Split into branches: **A** declares Pod-level resources (v1.34+ with gates), **B** resizes container CPU (v1.35+ stable or beta enabled). Branch **C** (in-place Pod-level resize) runs only when the cluster meets v1.36+ with all relevant gates/nodes.

### Step 1 — Check Versions and Context (Read-Only)

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes -o custom-columns=NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,OS:.status.nodeInfo.operatingSystem
kubectl get namespace compute-lab
```

If permitted to inspect API schemas:

```bash
kubectl explain pod.spec.resources
kubectl explain pod.spec.containers.resources
kubectl explain pod.spec.containers.resizePolicy
kubectl get --raw /version
```

**Do not confuse:** seeing a field in `kubectl explain` **does not confirm** gates are enabled on every node; `kubectl version` also hides runtime details and gates. Ask platform/cluster admins about active feature gates and consult Kubernetes docs for the **exact minor version**. On self-managed clusters, inspect component configs through admin processes—never edit control plane or kubelet flags directly in a lab.

If the namespace does not exist, create it only in an authorized lab:

```bash
kubectl create namespace compute-lab
```

### Step 2 — Branch A: Create a Pod-Budgeted Pod

Only when the cluster supports `PodLevelResources`, save `pod-budget-demo.yaml` from Section 4 and validate:

```bash
kubectl apply --dry-run=server -f pod-budget-demo.yaml
kubectl diff -f pod-budget-demo.yaml

# WRITE COMMAND, lab cluster only:
kubectl apply -f pod-budget-demo.yaml

# Read-only checks:
kubectl get pod pod-budget-demo -n compute-lab -o wide
kubectl describe pod pod-budget-demo -n compute-lab
kubectl get pod pod-budget-demo -n compute-lab -o yaml
```

Keep filenames consistent. `--dry-run=server` checks schema/admission yet does not prove scheduling or node/runtime enforcement. `kubectl diff` may return exit code 1 when diffs are expected.

Inspect `.spec.resources`, container resources, and `.status.qosClass`. If Pending due to CPU/memory requests, read `FailedScheduling` messages and capacity rather than setting `requests=0` to sneak past checks.

### Step 3 — Branch B: Create a Pod and Resize Container CPU

Save `container-resize.yaml` from Section 5.2 and validate:

```bash
kubectl apply --dry-run=server -f container-resize.yaml
kubectl diff -f container-resize.yaml

# WRITE COMMAND, lab namespace:
kubectl apply -f container-resize.yaml

# Confirm Pod is Running before resizing:
kubectl get pod container-resize-demo -n compute-lab -o wide
kubectl get pod container-resize-demo -n compute-lab -o yaml
```

Record `metadata.uid`, CPU/memory in `spec`, `status.containerStatuses[*].resources`, `restartCount`, and `status.qosClass`. Run `kubectl patch ... --subresource=resize` from Section 5.3 **only after** confirming version support and subresource RBAC.

After patching, monitor with Section 5.4 commands until kubelet status shows 200m CPU or an error condition. Never declare "success" solely from the API patch response.

### Step 4 — Branch C: Pod-Level Resize When Gates Are Supported

Only on clusters supporting `InPlacePodLevelResourcesVerticalScaling`, using `pod-budget-demo` from Branch A:

```bash
# Inspect state before writing:
kubectl get pod pod-budget-demo -n compute-lab -o yaml

# WRITE COMMAND, use the command from Section 6.1 when prerequisites hold:
# kubectl patch pod pod-budget-demo ... --subresource=resize ...

# Inspect after patching:
kubectl get pod pod-budget-demo -n compute-lab -o yaml
kubectl describe pod pod-budget-demo -n compute-lab
```

The complete patch command appears in Section 6.1; the commented line here is a reminder, **not** a runnable command. Cross-check Pod-level `spec.resources`, resize conditions, kubelet status, and authorized runtime metrics. Never rely on `kubectl top` to prove **new limits**: metrics-server reports usage, not cgroup limits.

### Step 5 — Scoped Cleanup

Delete only the lab Pods you created, preserving shared namespaces:

```bash
kubectl delete pod pod-budget-demo container-resize-demo -n compute-lab --ignore-not-found
```

If you also deployed the illustrative `web` Deployment in your lab, clean it up via approved commands. **Never** delete/recreate production Pods just to test resize behavior, as doing so disrupts traffic and drops Pod-bound state.

## 9. Deployment, HPA, VPA, and GitOps: Who Owns Desired Resources?

Crucial operational reality: **in-place patching a Pod** alters **one existing Pod**, while a Deployment/StatefulSet owns the **Pod template for future Pods**.

### 9.1 When a Deployment Owns the Pod

Suppose a Deployment template specifies 100m CPU, and an operator in-place resizes a Pod to 200m:

- The running Pod may receive 200m from kubelet if admitted.
- **The Deployment template still says 100m** until updated.
- When that Pod is replaced by a rollout, scale event, or node loss, the new Pod reverts to 100m.
- For **consistent, reproducible** long-term state, update the Deployment template/Helm/GitOps source per workflow. Keep in mind editing the template normally triggers a new revision/rollout of replacement Pods; never promise that template updates automatically sync in-place onto existing Pods.

Identify the **source of truth** before running `kubectl patch pod --subresource=resize` on controller-managed workloads.

### 9.2 HPA and VPA Are Not Equivalent

| Mechanism | What does it adjust? | Relationship to resize |
|---|---|---|
| **HPA** | Replica count from metrics (CPU utilization or others). | Does not adjust container CPU requests/limits; editing requests shifts HPA CPU utilization percentages. |
| **VPA** | Recommends/adjusts resource requests from usage history, per VPA version and update mode. | Some versions/controllers support in-place modes like `InPlaceOrRecreate`; verify actual plugin/policy. |
| **Deployment RollingUpdate** | Replaces Pods/ReplicaSets when template changes. | Creates new Pods with updated requests/limits without needing in-place resize gates. |
| **Pod `/resize`** | Adjusts CPU/memory on running Pods when supported. | Does not update controller specs or Git manifests. |

Never let in-place resize automation, VPA, and GitOps **write to the same fields** without clear ownership/precedence rules. Competing writers cause drift and endless churn.

### 9.3 Impact on Quotas, HPA, and Cost

- **Quotas:** higher requests can be rejected by admission/quota checks or exhaust namespace budgets; check `ResourceQuota` and `LimitRange` support for your version/gates.
- **Capacity:** higher CPU/memory requests can fill nodes or make placing other Pods harder.
- **HPA CPU utilization:** CPU usage is divided by request, so resizing requests shifts utilization percentages even when traffic is unchanged.
- **CPU limits:** raising limits eases throttling if nodes have spare CPU; lowering limits risks latency spikes and readiness timeouts.
- **Memory:** lowering limits risks OOM; raising limits does not auto-tune app heaps or speed up code.
- **Cost:** higher requests lower bin-packing density, prompting node/cluster autoscalers to provision more nodes even when actual CPU usage is flat.

## 10. Layered Failure Diagnosis

| Symptom | Common cause | Verification |
|---|---|---|
| `unknown field "resources"` under PodSpec | Cluster/version lacks `PodLevelResources` or wrong gate/schema; or YAML indentation typo. | `kubectl version`, `kubectl explain pod.spec.resources`, server dry-run, feature gates. |
| `unknown flag: --subresource` | `kubectl` client is too old. | Check client version; upgrade to an organization-approved release. |
| API reports resize not permitted | Server lacks subresource, gate disabled, admission policy, or missing RBAC. | Inspect error status, API server version, and `pods/resize` permissions. |
| `Forbidden` on `pods/resize` | Missing RBAC permission on subresource. | `kubectl auth can-i patch pods/resize -n compute-lab`; request least privilege. |
| Updated `spec` yet stale `status.resources` | Kubelet still applying, `Deferred`/`Infeasible`, or runtime error. | Pod conditions, `status.observedGeneration`, events, and node capacity. |
| `PodResizePending: Deferred` | Node lacks spare resources right now. | Check allocatable, neighbor requests, shed load, or roll onto larger nodes. |
| `PodResizePending: Infeasible` | Request exceeds current node capability or hard policies. | Pick feasible values or migrate workload safely. |
| CPU resize succeeds yet latency worsens | New CPU limit too tight or app/GC pressure. | CPU throttling, workload metrics, and readiness. |
| Memory resize triggers restart/OOM | `resizePolicy: RestartContainer` or limit dropped below active usage / OOM race. | `restartCount`, events, working set, logs, and policy. |
| Attempt to change QoS rejected | Guaranteed/Burstable/BestEffort cannot change during in-place resize. | Preserve original QoS rules or replace the Pod safely. |
| Pod-level request smaller than sum of container requests | Validation rule for Pod-level resize rejects it. | Sum containers, relevant init/sidecars, and Pod budget. |
| Pod-level limit smaller than an individual container limit | Violates Pod-level vs. container limit validation. | Adjust limits at the proper layer without dipping below any single container. |
| Pod uses Windows or static CPU manager | Resize unsupported for that combination. | OS, kubelet policy, runtime docs; use replacement rollout. |
| Deployment reverts to old resources | Patched Pod only, forgot Pod template/Git. | Compare `Deployment.spec.template.spec.containers[].resources` or `spec.template.spec.resources` against Pod. |
| `kubectl top` does not show new limits | `top` reports usage, not limits/allocated resources. | Check Pod status and authorized cgroup metrics instead of usage alone. |
| Server dry-run succeeds yet Pod Pending | Capacity, quotas, image, scheduling, runtime, or node gate mismatch. | Pod events, node/kubelet versions, requests, and pressure. |

### 10.1 Disciplined Investigation Sequence

1. **Right cluster and node:** current context, API version, kubelet version/OS, gates verified?
2. **Right field:** editing `Pod.spec.resources` or `Pod.spec.containers[].resources`? Indentation clean in Deployment template?
3. **Right resource type:** CPU/memory/hugepages; which support declaration vs. in-place resize?
4. **Right permissions:** `patch pods/resize` RBAC, quotas, admission? Never ask for `cluster-admin` just to test.
5. **Right desired spec:** did the API accept it and bump `metadata.generation`?
6. **Right runtime state:** `status.containerStatuses[].resources`/allocated, conditions, events, node capacity, cgroups?
7. **Right app behavior:** `restartCount`, readiness, latency, CPU throttling/OOM, heap, and connection draining?
8. **Right source of truth:** will Deployment/StatefulSet/Helm/GitOps/VPA overwrite or recreate the Pod?

## 11. Choosing the Right Mechanism per Scenario

### Scenario A — Need More CPU on an API Pod Without Dropping Active Connections

Cluster runs compatible Kubernetes v1.35+, Linux nodes, `cpu resizePolicy: NotRequired`, and node has spare capacity. You can evaluate **container-level in-place resize via `/resize`** for the running Pod, verify status and latency, and follow up by updating the controller template for persistence. If the node lacks capacity and the resize turns `Deferred`, do not treat patching as an instant fix.

### Scenario B — Two Containers Sharing One Pool

An app has a main container and a sidecar whose CPU demands alternate. On a v1.34+ cluster with `PodLevelResources` enabled, a Pod-level CPU/memory budget lets them share unused headroom within a joint cap. If static CPU/NUMA policies apply, also check `PodLevelResourceManagers` and node constraints rather than assuming defaults.

### Scenario C — Want to Resize a Pod Budget While Running

A v1.34 cluster has `PodLevelResources` in beta, **not** Pod-level in-place resize in beta. Do not assume `kubectl patch pod --subresource=resize` can alter `Pod.spec.resources`. On v1.36+ with matching gates/nodes, test in a lab. Otherwise update the controller Pod template and roll out replacement Pods.

### Scenario D — Lowering Memory Limit to "Optimize Cost"

Pod memory usage is high and application heap cannot shrink safely. In-place limit reduction risks OOM; kubelet's best-effort checks provide no absolute safety net. Measure working set/heap, tune the application, and perform a controlled rollout or gradual monitored adjustment instead.

### Scenario E — Mixed-Version Cluster

The API server was upgraded while some nodes still run older kubelets or Windows. The API may accept Pod-level configs that fail or misbehave on older nodes. Target compatible node pools, check gates/node capabilities, and test on a small sample before scaling. Never treat the highest control-plane version as guaranteed across every node.

## 12. Practice Exercises and Self-Check Questions

### 12.1 Calculation Exercises

**Exercise 1:** A Pod has two containers. App requests 200m CPU/128Mi, sidecar requests 50m CPU/32Mi. No special init containers and no Pod-level resources declared. Roughly what is the Pod's CPU/memory request (before overhead)?

**Hint:** 250m CPU and 160Mi memory for two regular containers; if special init containers or sidecars exist, apply effective Pod resource rules.

**Exercise 2:** Pod-level CPU request = 400m; two containers request 200m and 100m respectively. Should the scheduler sum them to 700m? Why or why not?

**Hint:** No; with CPU declared at Pod-level, the Pod budget governs that resource. Also verify version-specific validation and admission rules.

**Exercise 3:** Pod-level CPU limit = 600m, app limit = 400m, helper limit = 400m. Summed container limits equal 800m. Is the manifest necessarily invalid because 800m exceeds the 600m Pod limit?

**Hint:** Not necessarily: neither individual container exceeds 600m, and summed limits may exceed the Pod budget for sharing; when both peak together, the aggregate Pod limit caps combined usage.

### 12.2 Version-Based Questions

1. A v1.32 cluster has not enabled the feature gate. Should you include `Pod.spec.resources` in shared manifests?
2. A v1.34 beta cluster supports Pod-level budgets. Can you assume resizing a running Pod's budget via `/resize` works out of the box?
3. A v1.35 stable cluster supports container CPU/memory in-place resize. Is Pod-level in-place resize guaranteed enabled by default?
4. On a v1.36 beta cluster with gates enabled, which field is patched for Pod-level CPU vs. container-level CPU?
5. Why does a new `kubectl` version not prove node kubelets support the feature?
6. If `PodLevelResources` is on while `PodLevelResourceManagers` is off, can you promise container-equivalent Pod-level NUMA alignment?
7. Why can Windows Pods not blindly share Linux Pod-level/resize manifests on v1.37?
8. Why might you still pick a replacement rollout over in-place resize even on a cluster supporting in-place resize?
9. Can in-place CPU resizing change the QoS class of an existing Pod?
10. On `PodResizePending: Infeasible`, what should you do to respect node capacity?
11. Why are `kubectl rollout status deployment/...` and `kubectl patch pod --subresource=resize` fundamentally different workflows?
12. Which evidence must be recorded to confirm a resize truly took effect at runtime and in the app?

**Short answers:** (1) Not by default; requires enabling the gate and testing in the right environment. (2) No; Pod-level in-place resize has its own gate (v1.35 alpha / v1.36 beta). (3) No, they are separate features. (4) Pod-level uses `Pod.spec.resources`; container-level uses `spec.containers[].resources`. (5) API server, kubelet, runtime, and gates vary independently. (6) No, Pod-level NUMA management has a separate gate. (7) Windows support scope differs from Linux. (8) To change other PodSpec fields, keep controller templates reproducible, or due to runtime/QoS/policy limits. (9) No. (10) Lower requests, use larger nodes/rollouts per workflow, and monitor. (11) One updates a controller/Pod template and tracks a rollout; the other requests changing resources on an existing Pod. (12) Spec, `status.resources`, conditions, `observedGeneration`, `restartCount`, CPU throttling/OOM, and real request/latency metrics.

## Official References

- [Kubernetes: Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests/limits, `Pod.spec.resources`, supported resource types, and runtime enforcement.
- [Kubernetes: Assign Pod-level CPU and memory resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-pod-level-resources/) — Pod-level feature gate, interplay with container-level specs, and limitations.
- [Kubernetes: Resize CPU and Memory Resources assigned to Containers](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/) — container `resizePolicy`, `/resize`, status, and constraints.
- [Kubernetes: Resize CPU and Memory Resources assigned to Pods](https://kubernetes.io/docs/tasks/configure-pod-container/resize-pod-resources/) — Pod-level in-place resize, validation, and prerequisites.
- [Kubernetes: Feature Gates](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/) — alpha/beta/stable milestones per feature gate.
- [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod conditions and resize mechanics.
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace budgets and admission.
- [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod templates, rollouts, and state reproducibility.

## Conclusion

**Supporting Pod-level resources does not automatically mean supporting in-place Pod-level resizing.** `PodLevelResources` enables declaring CPU/memory/hugepages budgets in `Pod.spec.resources` on supported releases; `InPlacePodVerticalScaling` adjusts **container** CPU/memory via `pods/resize`; and `InPlacePodLevelResourcesVerticalScaling` allows changing the **Pod-level budget** where gates and nodes/runtimes support it. In every case, **a successful API patch does not mean kubelet has finished applying it**: verify desired spec, allocated/actual status, resize conditions, restarts, and application health. With Deployments/GitOps, manage both the **live Pod** and the **Pod template for future Pods**. Checking versions/gates and validating in a lab before production changes keeps Kubernetes desired state consistent and operations safe.
