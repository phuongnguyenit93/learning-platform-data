# Guaranteed, Burstable, and BestEffort Quality of Service Classes in Kubernetes

## Learning Objectives

In Kubernetes, containers need CPU and memory to run. When multiple Pods share a node, the scheduler evaluates resource requests while kubelet and the OS handle CPU contention, memory scarcity, or node resource pressure. Kubernetes assigns every Pod a **QoS class (Quality of Service)**: `Guaranteed`, `Burstable`, or `BestEffort`. This class reflects **how CPU/memory requests and limits are declared**, not a label rating application code quality.

This lesson belongs to the **Compute Resources** chapter of the Kubernetes operations track. Understanding QoS connects Pod, Deployment, Service, scheduling, monitoring, autoscaling, and workload troubleshooting with **desired state and safe operations** principles.

After this lesson, you will be able to:

1. Explain the relationship between `resources.requests`, `resources.limits`, and **Pod-wide** QoS.
2. Accurately distinguish conditions for `Guaranteed`, `Burstable`, and `BestEffort`, including multi-container Pods and init containers.
3. Understand how QoS affects resource contention, node-pressure eviction, and OOM scoring, while **not being an absolute guarantee** of performance or availability.
4. Inspect `status.qosClass`, Pod/Node conditions, Events, and metrics to verify actual state.
5. Analyze trade-offs when selecting requests/limits to avoid CPU throttling, memory OOM, scheduling shortages, and wasted capacity.
6. Practice creating three test Pods corresponding to the three QoS classes and observe them without intentionally exhausting cluster memory.

## 1. Big Picture: Requests, Limits, QoS, and Nodes

A Pod involves multiple resource layers:

~~~mermaid
flowchart LR
    A["Pod / Deployment Manifest<br/>CPU & memory requests/limits"]
    B["Admission<br/>validation, LimitRange, quota"]
    C["Scheduler<br/>evaluates requests and nodes"]
    D["Kubelet + runtime<br/>configures cgroups and runs containers"]
    E["Resource contention<br/>CPU throttling, OOM, node pressure"]
    Q["Pod QoS class<br/>Guaranteed / Burstable / BestEffort"]
    A --> B --> C --> D --> E
    B --> Q
    Q -.->|"participates in certain pressure-handling policies"| E
~~~

**Requests** and **limits** serve two distinct purposes:

| Field | Primary meaning | What must not be assumed |
|---|---|---|
| `resources.requests.cpu` | CPU demand used by the scheduler for Pod placement; also influences CPU sharing weight under contention | Does not mean the Pod always gets an exclusive, unshared CPU core. |
| `resources.limits.cpu` | Enforced CPU cap under standard runtime/cgroup mechanisms | Does not guarantee zero latency; throttling can occur at the limit. |
| `resources.requests.memory` | Memory demand evaluated by the scheduler during placement; factors into node memory shortage scoring | Not a hard memory cap and not an exclusively locked RAM reservation. |
| `resources.limits.memory` | Cgroup memory limit on the container | Does not prevent OOM; exceeding it can result in `OOMKilled`. |

Common notation:

- CPU `1000m` = 1 CPU, `250m` = 0.25 CPU, `100m` = 0.1 CPU.
- Memory `64Mi` = 64 mebibytes (64 × 2²⁰ bytes), `1Gi` = 1024Mi.
- CPU measures **CPU time**, not clock speed; capacity and load vary per node.
- Memory is measured in bytes, with differences between decimal `M`/`G` and binary `Mi`/`Gi` suffixes.

The scheduler primarily uses **requests** plus other constraints (affinity, taints, topology, volumes, etc.) to pick a node. At runtime, actual CPU/memory consumption and enforcement depend on the runtime, cgroups, kernel, QoS, and neighboring workloads.

### Who Assigns QoS?

Kubernetes derives a Pod's QoS from its relevant CPU/memory configuration after inspecting the actual spec accepted by the API server. You normally read it via:

~~~bash
kubectl -n qos-lab get pod qos-guaranteed \
  -o jsonpath='{.status.qosClass}'
~~~

This returns `Guaranteed`, `Burstable`, or `BestEffort` once Pod status is populated by kubelet. It is a **computed Pod attribute**, not a field you set directly like `spec.qosClass: Guaranteed`.

## 2. Three QoS Classes: Identification Criteria

### 2.1. Quick Comparison Table

| QoS class | Core requirement in the container-level resource model | Operational characteristics |
|---|---|---|
| **Guaranteed** | **Every container** (including regular init containers) has requests and limits for **both CPU and memory**, with request **equal** to limit for each | Consistent resource declaration with advantages in pressure-handling policies; requires higher scheduling reservations. |
| **Burstable** | Does not qualify for Guaranteed, yet specifies **at least one** CPU/memory request or limit in the Pod | Allows requests below limits to utilize spare node headroom; more exposed when exceeding requests. |
| **BestEffort** | No CPU/memory requests or limits on **any container** in the Pod | No CPU/memory reserved via requests; typically faces higher risk under node pressure. |

**Scope note:** These are the standard rules for **container-level** CPU/memory declarations. Newer versions/features supporting **Pod-level** resources can extend QoS determination; when using `spec.resources` at the Pod level or specialized feature gates, check documentation for your exact cluster version and inspect `status.qosClass`. Examples here use the traditional container-level model.

**Do not confuse:** QoS does not represent three Service tiers or three Kubernetes-enforced SLAs; it is purely a technical classification derived from the resource spec.

### 2.2. `Guaranteed`: CPU and Memory Requests Must Equal Limits

A **single-container** Pod qualifies as Guaranteed when:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-guaranteed
  namespace: qos-lab
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'Guaranteed sample started'; sleep 1800"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

Both pairs match:

~~~text
CPU:    request = 100m   limit = 100m
Memory: request = 64Mi   limit = 64Mi
QoS:    Guaranteed
~~~

The rule must hold for **every relevant container in the Pod**, not just the primary app container. Adding a helper container or init container without matching CPU/memory requests/limits drops the Pod out of Guaranteed.

Guaranteed can suit critical workloads needing explicit resource declarations and predictable capacity planning. However:

- High requests can leave the Pod **Pending** when nodes lack room.
- Setting CPU limit equal to request can cause **throttling** during CPU bursts.
- A memory limit can still trigger **`OOMKilled`** if the process exceeds its cap.
- Guaranteed **is not immune** to node failures, eviction under all circumstances, application bugs, or quorum loss.

### 2.3. `Burstable`: Declares Resources Without Meeting Guaranteed Criteria

Example of a Pod allowed to scale usage from request → limit:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-burstable
  namespace: qos-lab
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'Burstable sample started'; sleep 1800"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
~~~

Because `50m < 250m` and `32Mi < 128Mi`, the Pod is not Guaranteed. Because it specifies requests, it cannot be BestEffort; the result is **Burstable**.

Burstable also covers cases such as:

- Having a CPU request without a CPU limit.
- Having both memory request and limit, with different values.
- Declaring requests for only one resource type, e.g., memory without a CPU request.
- Multi-container Pods where one container lacks matching requests/limits, disqualifying the Pod from Guaranteed.

This is often the practical choice for applications with fluctuating resource consumption: set requests close to steady-state demand and limits high enough to protect the node. Still, not every workload needs tight memory limits: measure peak memory and OOM behavior.

### 2.4. `BestEffort`: No CPU/Memory Requests or Limits Declared

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-besteffort
  namespace: qos-lab
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'BestEffort sample started'; sleep 1800"]
~~~

Because this Pod **lacks `resources.requests` and `resources.limits` for CPU and memory**, it is classified as BestEffort unless admission injects resource defaults.

BestEffort does not mean the container is capped at 0 CPU/memory. When the node has spare resources, it can consume substantial CPU/RAM. The catch is that the scheduler reserves no CPU/memory capacity via requests for it; under node pressure, BestEffort Pods face higher eviction/OOM risk.

**Warning:** A `LimitRange` with default requests/limits in the namespace can **automatically inject** resources on Pod creation, turning a resource-less manifest into `Burstable` or `Guaranteed`. Always inspect the **live Pod** and `status.qosClass`, not just pre-admission YAML.

## 3. Pod Classification Rules: Easily Confused Cases

### 3.1. Decision Tree Summary

~~~mermaid
flowchart TD
    A["Post-admission Pod<br/>inspect CPU/memory"]
    B{"Does every container have both<br/>CPU and memory request=limit?"}
    G["Guaranteed"]
    C{"Is there at least one CPU/memory<br/>request or limit?"}
    U["Burstable"]
    E["BestEffort"]
    A --> B
    B -->|"Yes"| G
    B -->|"No"| C
    C -->|"Yes"| U
    C -->|"No"| E
~~~

This decision tree covers traditional container-level resource declarations. The first branch requires **non-empty valid** CPU/memory pairs, not both fields missing. On clusters supporting Pod-level resource declarations, check version-specific rules.

### 3.2. Common Configurations

| Single-container Pod declaration | Expected QoS | Reason |
|---|---|---|
| CPU request=limit=200m; memory request=limit=128Mi | Guaranteed | Both CPU and memory present, each pair equal. |
| CPU request=100m, limit=500m; memory request=limit=128Mi | Burstable | CPU request differs from limit. |
| CPU request=100m; memory request=128Mi; no limits | Burstable | Has requests, lacks limits required for Guaranteed. |
| Only memory limit 256Mi, no CPU resources | Burstable | Cannot be Guaranteed without the CPU pair. |
| No CPU/memory requests or limits | BestEffort | No tracked resource fields for either type. |
| Only CPU limit 500m and memory limit 256Mi, requests omitted | **May become Guaranteed after API defaulting** | When limits are set without corresponding requests and no other default applies, requests default equal to limits. Check the live manifest. |
| App has full CPU/memory request=limit, init container has no resources | Burstable | Evaluates **init containers too**, not only app containers. |

These outcomes assume **no other mutating admission webhook modifies the spec**, aside from the defaulting row. Inspect `kubectl get pod -o yaml` whenever a namespace has LimitRanges, webhooks, or resource policies.

### 3.3. Setting Only Limits Without Requests

Kubernetes performs defaulting: if you set a CPU or memory limit without the corresponding request, the request **can be filled in equal to the limit** when no other mechanism already supplied a request. Example:

~~~yaml
resources:
  limits:
    cpu: "200m"
    memory: "128Mi"
~~~

After API server/admission processing, you may observe:

~~~yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "200m"
    memory: "128Mi"
~~~

A single-container Pod then becomes Guaranteed. Do not treat **omitting `requests` in the source file** as proof that no resources are reserved. If a LimitRange already supplied a request lower than the limit, the outcome differs.

**Best practice:** **Explicitly** declare requests and limits from sizing decisions rather than relying on defaulting to "accidentally" get a QoS class.

### 3.4. Multi-Container Pods and Init Containers

Example:

~~~yaml
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "echo prepared"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "50m"
          memory: "32Mi"
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
    - name: side-helper
      image: busybox:1.36
      command: ["sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "20m"
          memory: "16Mi"
~~~

Because the init container and both app containers specify CPU/memory request=limit, this Pod is **Guaranteed**. Removing `limits.memory` from `side-helper` drops the Pod **out of Guaranteed**, even if the main app remains properly configured.

**Distinguish two calculations:**

- **QoS classification:** checks eligibility across every relevant container.
- **Effective Pod resource request for scheduling:** with sequential regular init containers, CPU/memory considers the larger of the sum of concurrent app containers vs. the maximum single sequential init container, plus Pod overhead if any.

With restartable init containers/sidecars (`restartPolicy: Always`), scheduling calculations are more complex because the sidecar runs alongside later containers. Do not infer from "init runs sequentially" that every sidecar's resources are ignored once the app starts.

### 3.5. Resources That Do Not Directly Determine the Three CPU/Memory QoS Classes

A Pod might declare:

~~~yaml
resources:
  requests:
    ephemeral-storage: "100Mi"
  limits:
    ephemeral-storage: "500Mi"
~~~

**Ephemeral storage** fields are critical for scheduling, eviction, and storage bounds, yet under the container-level CPU/memory QoS classification described here, setting them alone **does not make a Pod Burstable**. With CPU/memory still undeclared on all containers, the Pod remains **BestEffort** under CPU/memory QoS.

Likewise, extended resources, GPUs, and hugepages follow separate request/limit semantics; do not conflate them with CPU/memory Guaranteed criteria.

## 4. How Does QoS Affect Behavior Under Node Resource Pressure?

### 4.1. Insufficient CPU: Sharing and Throttling

CPU is time-shareable. When multiple containers on a node need CPU:

- **CPU request** influences scheduler node selection and CPU sharing weight under contention.
- **CPU limit** caps CPU consumption via standard cgroup/runtime mechanisms; if the program demands more than its limit, it can be **throttled**, even when the node has spare CPU.
- **Guaranteed QoS does not mean the application always runs faster than Burstable.** Setting `requests.cpu=limits.cpu=100m` throttles an app needing 500m bursts at 100m.
- BestEffort Pods can harvest idle CPU, but typically lose out under heavy CPU contention because they have no CPU request backing sharing weights.

Example: an API averages 100m CPU with 2-second bursts to 600m. Setting `request=limit=100m` yields Guaranteed yet can hurt latency via throttling. A Burstable setting `request=100m, limit=800m` may fit better if bursts are needed and nodes have headroom, verified by measurements.

### 4.2. Insufficient Memory: Limits, OOM, and Node Pressure

Memory differs from CPU: you cannot time-slice RAM already held by a process. When a workload exceeds its memory limit, kernel/cgroups can trigger an **OOM kill**; kubelet may restart the container per restartPolicy. When the **node** runs short on memory, kubelet can **evict Pods** to reclaim resources.

| Event | Common signals | What to understand |
|---|---|---|
| **Container OOMKilled** due to memory limit/cgroup | `lastState.terminated.reason: OOMKilled`, rising restart count | Can happen to **any QoS class** with a matching limit, including Guaranteed. |
| **Node-pressure eviction** | Pod phase Failed, reason `Evicted`; Events about memory/disk/PID pressure | Kubelet deliberately evicts Pods per node eviction policy; the container need not have breached its own limit. |
| **Node `MemoryPressure`** | Node Condition and Events reporting pressure | Node must reclaim resources; check total usage, requests, kube/system-reserved, and eviction thresholds. |
| **App exits itself due to low memory** | App exit code/`CrashLoopBackOff` | Not every container crash is an OOM or eviction. |

QoS shapes relative protection/penalties during memory contention, yet it is **no absolute shield**.

### 4.3. Why You Should Not Say "BestEffort Is Always Evicted First"

When kubelet handles **node-pressure eviction**, Pod selection considers factors such as:

1. Is the Pod consuming the pressured resource **above its corresponding requests**?
2. **Pod priority** relative to other Pods.
3. Resource usage exceeding requests compared to other Pods.

In common scenarios, BestEffort is treated as exceeding zero CPU/memory requests; Burstable Pods exceeding requests are also high targets; Guaranteed Pods staying within requests enjoy stronger protection. Yet a **rigid order BestEffort → Burstable → Guaranteed in all circumstances is wrong**: Pod priority, usage levels, the specific pressured resource, and system state all factor in.

For instance, a high-priority BestEffort Pod and a low-priority Burstable Pod exceeding its memory request may not be evicted in the naive "BestEffort first" order you expect. Observe **actual eviction events** rather than assuming from `qosClass` alone.

### 4.4. Kernel OOM Score and Kubelet Eviction Are Distinct Mechanisms

For node-level OOM, kubelet/runtime can configure `oom_score_adj` on containers based on QoS class and memory requests, biasing which process the kernel picks when forced to kill. In the traditional model:

- Guaranteed receives a very low `oom_score_adj`, reducing its likelihood of being chosen by the kernel OOM killer.
- BestEffort usually receives a high `oom_score_adj`.
- Burstable is scaled based on memory request relative to capacity and mechanism bounds.

That is **not** a guarantee Guaranteed Pods can never OOM, because **container memory-limit OOM** and **kernel node OOM** are distinct scenarios. Kernel/cgroup policies, Pod priority, and Kubernetes/runtime versions also influence exact behavior; do not hard-code a rigid survival ranking into runbooks.

### 4.5. Pod PriorityClass Is Not QoS

| Attribute | QoS | PriorityClass |
|---|---|---|
| Reflects | CPU/memory request/limit configuration | Assigned priority level for the Pod |
| Where to inspect | `status.qosClass` | `spec.priorityClassName` / `spec.priority` |
| Main effect | Certain contention/OOM/eviction handling rules | Scheduling order, preemption, and eviction ranking per policy |
| Interchangeable? | **No** | **No** |

A `Guaranteed` Pod with low priority can still lose out when cluster capacity tightens. A high-priority `BestEffort` Pod does not become Guaranteed. Never attach `priorityClassName: system-node-critical` or system classes to "protect" app workloads; only administrators should design and grant use of such PriorityClasses.

## 5. QoS Does Not Guarantee Performance or Schedulability

### 5.1. Pod Pending Due to High Requests

Suppose each node only has 200m of unallocated CPU capacity left. A Guaranteed Pod requesting `500m` can sit `Pending` with `FailedScheduling`, even if actual CPU usage across running Pods is low. The scheduler honors **request reservations**, rather than shrinking requests because nodes happen to be idle right now.

Inspect causes before changing specs:

~~~bash
kubectl -n qos-lab describe pod qos-guaranteed
kubectl -n qos-lab get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

QoS does not solve taints/tolerations, node affinity, volume topology, quotas, or image pull failures. Raising limits will not help a Pod pass request-based scheduling.

### 5.2. Pod Running Yet High Latency

If an application runs slowly:

- Check CPU throttling, CPU limits, and usage relative to requests/limits.
- Check memory working set, GC, memory limits, and OOMs; never look solely at average memory.
- Check thread pools, I/O, network, DNS, storage, and external dependencies.
- Check node contention, noisy neighbors, and scheduling placement.
- Check readiness/liveness probes: throttled CPU can trigger probe timeouts and unintended restarts.

**Do not promote every Pod to Guaranteed as a blanket fix.** Setting request=limit without measurements can swap contention latency for throttling latency or prevent the cluster from fitting all Pods.

### 5.3. ResourceQuota and LimitRange Also Shape Outcomes

A namespace may enforce:

- **LimitRange:** min/max requests/limits, default requests/limits, and limit/request ratios in some setups.
- **ResourceQuota:** caps total requests/limits, Pod counts, and other resources in the namespace.
- **Admission policies/webhooks:** default or mutate resource fields, or reject non-compliant specs.

These policies can inject defaults onto a Pod intended to be BestEffort, or block Pod creation outright. Determine QoS from the **live post-admission Pod**, not just the source YAML.

~~~bash
kubectl -n qos-lab get limitrange
kubectl -n qos-lab get resourcequota
kubectl -n qos-lab get pod qos-besteffort -o yaml
~~~

If no LimitRange/ResourceQuota exists in the namespace, listing returns "No resources found"; that is not an error. When other admission policies exist, coordinate with administrators to trace where resource defaults originate.

## 6. Hands-on: Create and Observe Three QoS Classes on a Lab Cluster

**Objective:** Create three Pods in a dedicated namespace with no heavy workload, verify the QoS assigned by kubelet, and compare resource specs. This lab **never triggers OOM, never creates CPU stress, never deliberately evicts Pods, and never alters node settings**.

**Prerequisites:** A test cluster (kind, minikube, or an authorized lab cluster), valid kubeconfig, permission to create namespaces and Pods, and nodes with at least a few hundred millicores of CPU and memory available. If quotas/LimitRanges mandate resources on all Pods, the BestEffort example may be rejected or defaulted; treat that as a cluster policy observation rather than disabling policies in production.

### Step 1 — Confirm Cluster and Permissions Scope

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Only once your context points to the right lab cluster and you have permission:

~~~bash
kubectl create namespace qos-lab
kubectl auth can-i create pods -n qos-lab
kubectl -n qos-lab get limitrange,resourcequota
~~~

Without namespace creation rights, use your assigned lab namespace and update **every namespace path** in YAML and commands before running. Never escalate RBAC or delete LimitRange/ResourceQuota just to force all three QoS outcomes.

### Step 2 — Declare the Three Pods

Save `qos-pods.yaml` on your lab machine:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-guaranteed
  namespace: qos-lab
  labels:
    app: qos-demo
    example: guaranteed
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - "echo 'Guaranteed worker started'; sleep 1800"
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: qos-burstable
  namespace: qos-lab
  labels:
    app: qos-demo
    example: burstable
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - "echo 'Burstable worker started'; sleep 1800"
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: qos-besteffort
  namespace: qos-lab
  labels:
    app: qos-demo
    example: besteffort
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - "echo 'BestEffort worker started'; sleep 1800"
~~~

**Note:** `busybox:1.36` is an educational example; in production, use curated images/versions or digests. `sleep 1800` keeps Pods alive for about 30 minutes of observation; afterward the process exits and Pods may restart under the default `restartPolicy: Always`. If your lab lasts longer, seeing a restart after 30 minutes is unrelated to QoS.

If you want Pods to exit **without** restarting afterward, you can set `restartPolicy: Never` on all three lab Pods. `restartPolicy` does not alter QoS; in the steps below, observe early while Pods are running.

### Step 3 — Preview and Apply

~~~bash
kubectl apply --dry-run=server -f qos-pods.yaml
kubectl diff -f qos-pods.yaml
kubectl apply -f qos-pods.yaml
kubectl -n qos-lab get pods -l app=qos-demo -o wide
~~~

`kubectl diff` may return exit code `1` when diffs exist; that is not necessarily an error. A successful `apply` only means the API accepted the manifest; Pods can still stay Pending due to scheduling or image pulls.

Wait for Pods to become Ready if the cluster has capacity:

~~~bash
kubectl -n qos-lab wait --for=condition=Ready pod \
  -l app=qos-demo --timeout=180s
~~~

If it times out, inspect `kubectl describe pod` and Events before changing requests/limits. In environments with resource defaulting policies, the intended BestEffort Pod may end up in another class or be rejected.

### Step 4 — Observe Live QoS

~~~bash
kubectl -n qos-lab get pods -l app=qos-demo \
  -o custom-columns='NAME:.metadata.name,QOS:.status.qosClass,PHASE:.status.phase,NODE:.spec.nodeName'

kubectl -n qos-lab get pod qos-guaranteed \
  -o jsonpath='{.status.qosClass}'

kubectl -n qos-lab get pod qos-burstable \
  -o jsonpath='{.status.qosClass}'

kubectl -n qos-lab get pod qos-besteffort \
  -o jsonpath='{.status.qosClass}'
~~~

**Expected** output when no admission mutation modifies resources:

~~~text
NAME             QOS         PHASE     NODE
qos-besteffort   BestEffort  Running   <lab-node>
qos-burstable    Burstable   Running   <lab-node>
qos-guaranteed   Guaranteed  Running   <lab-node>
~~~

This is illustrative output, not live output from your cluster. Row order, node names, and states may vary. `<lab-node>` is an example placeholder, not a literal node name.

If `qos-besteffort` shows `Burstable` or `Guaranteed`, inspect the live spec and policies:

~~~bash
kubectl -n qos-lab get pod qos-besteffort -o yaml
kubectl -n qos-lab get limitrange -o yaml
kubectl -n qos-lab get resourcequota -o yaml
~~~

Look under `spec.containers[*].resources`. Never assume `kubectl` miscomputed QoS before checking for default requests/limits or mutating webhooks.

### Step 5 — Compare Pod Resources and Schedulability

~~~bash
kubectl -n qos-lab describe pod qos-guaranteed
kubectl -n qos-lab describe pod qos-burstable
kubectl -n qos-lab describe pod qos-besteffort
kubectl -n qos-lab get events --sort-by=.lastTimestamp
~~~

Under `Containers` in `describe pod`, inspect `Requests`, `Limits`, and `QoS Class`. Next, inspect a node hosting the Pods:

~~~bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
~~~

Replace `NODE_NAME` with the node observed in the `NODE` column. In `describe node`, inspect `Allocated resources`, `Allocatable`, and `Conditions`. Reading nodes requires appropriate RBAC; if `Forbidden`, you can still complete namespace-level observations.

**Never use `kubectl describe node` to conclude actual memory consumption equals memory requests.** Those are different numbers: requests drive scheduling plans, whereas memory usage is runtime operational data.

### Step 6 — Observe Usage Without Inducing Node Pressure

If the cluster runs Metrics Server and your account has permissions:

~~~bash
kubectl -n qos-lab top pods
kubectl top nodes
~~~

These commands may report metrics API unavailable; that does not mean QoS is inactive. They report recent measured usage, **not complete history**, and cannot directly tell whether a Pod experienced CPU throttling.

Record a comparison table:

| Pod | CPU request | CPU limit | Memory request | Memory limit | QoS expected |
|---|---:|---:|---:|---:|---|
| `qos-guaranteed` | 100m | 100m | 64Mi | 64Mi | Guaranteed |
| `qos-burstable` | 50m | 250m | 32Mi | 128Mi | Burstable |
| `qos-besteffort` | Undeclared | Undeclared | Undeclared | Undeclared | BestEffort* |

*If a LimitRange or other admission injects default requests/limits, actual results may differ.

### Step 7 — Clean Up the Right Namespace

Check context and resources before deleting:

~~~bash
kubectl config current-context
kubectl -n qos-lab get pods -l app=qos-demo
~~~

Only if you created `qos-lab` solely for this lab and it **contains no other people's workloads or data**:

~~~bash
kubectl delete namespace qos-lab
~~~

Never run CPU stress commands, create memory leaks, tweak kubelet eviction thresholds, or run `BestEffort` Pods in production to "test eviction." This lab verifies classification safely without disturbing shared nodes.

## 7. Choosing Requests/Limits and QoS From Real Measurements

### 7.1. Ask the Right Questions Before Choosing a Class

Instead of starting with "this app must be Guaranteed," answer:

1. What are **steady-state** CPU usage and peak/burst levels across normal load windows?
2. What are memory working set, heap, cache, and peak consumption under tested conditions?
3. How sensitive is latency to CPU throttling and memory pressure?
4. How many replicas exist, how much `allocatable` remains per node, and how much is already requested?
5. Does the app rely on autoscaling via CPU utilization, memory, or custom metrics?
6. What quotas, LimitRanges, PriorityClasses, topology, or storage constraints apply?
7. When a Pod restarts/evicts, does it hold stateful data, leader/quorum state, or active sessions?

**Requests are capacity decisions**, not values copied from limits. **Limits are protection/isolation and performance trade-off decisions**, not values that should blindly be huge or tiny.

### 7.2. A Controlled Sizing Approach

For a stateless API, suppose metrics over a typical observation period show:

~~~text
Typical CPU usage:     120m
Short CPU burst:       500m
Memory working set:    110Mi
Memory under load:     180Mi
~~~

A **starting candidate to test in staging** might be:

~~~yaml
resources:
  requests:
    cpu: "150m"
    memory: "160Mi"
  limits:
    cpu: "750m"
    memory: "256Mi"
~~~

Resulting QoS: **Burstable**. The CPU request adds headroom above typical usage; the CPU limit accommodates bursts; memory request/limit leave margin that must still be verified under load testing rather than assumed safe for every spike.

**This is not a universal formula for every workload.** If a JVM warm-up hits 400Mi peak memory, a 256Mi memory limit causes OOM despite a 110Mi average. If the service is latency-critical and must avoid throttling, evaluate a higher CPU limit or alternative policy after measuring and checking capacity.

### 7.3. When Is Guaranteed a Reasonable Choice?

Situations **worth considering**:

- Critical workloads requiring tightly matched requests/limits on a cluster with pre-reserved capacity.
- Applications with relatively steady load, measured peaks, and a need to manage risk during node memory pressure.
- Systems with established QoS, PriorityClass, and node-pool allocation policies aligned with availability goals.

Do not make Guaranteed mandatory by default for every workload. Setting `CPU request=limit` too low throttles CPU bursts; setting it too high prevents the scheduler from placing all replicas, hurting scalability or inflating infrastructure costs.

### 7.4. When Is Burstable a Reasonable Choice?

Often suits:

- Stateless APIs/workers with variable CPU usage needing short bursts.
- Services whose peak memory exceeds steady state, measured and bounded safely.
- Clusters seeking to utilize spare capacity while still providing baseline scheduling requests.

**Not every Burstable configuration includes a CPU limit.** Setting a CPU request **without a CPU limit**, alongside memory request/limit, is still Burstable. In some environments, omitting CPU limits avoids unnecessary throttling, provided fair sharing and capacity monitoring are in place.

### 7.5. When Is BestEffort Acceptable?

Suitable for labs, short-lived experiments, or **non-critical workloads that can be lost at any time** when cluster policies permit. For production services with SLOs, BestEffort is generally poor because:

- No CPU/memory is reserved for scheduling.
- Pods are vulnerable to node contention and memory pressure.
- Runtime duration and latency become unpredictable.
- Request-based CPU utilization autoscaling lacks a valid denominator on affected containers.

Never equate BestEffort with "free resources": containers can still consume heavy CPU/RAM on idle nodes and disrupt neighbors if proper capacity governance is missing.

## 8. How Does QoS Relate to HPA, VPA, and Deployment Updates?

### 8.1. HPA Relies on Requests When Using CPU Utilization

Horizontal Pod Autoscaler may target metrics like `averageUtilization: 70` for CPU. In utilization mode, CPU consumption is compared against the **CPU request** of eligible Pods/containers.

Example with fixed 200m usage:

| CPU request | Usage | Approximate CPU utilization |
|---:|---:|---:|
| 100m | 200m | 200% |
| 250m | 200m | 80% |
| 500m | 200m | 40% |

Changing `resources.requests.cpu` alters scale-out signals even when actual usage is unchanged. Thus editing resource requests affects not only QoS and scheduling, but also HPA behavior.

HPA **does not select replicas based on QoS class alone**. On Pods missing CPU requests, CPU utilization may fail to compute or HPA may skip affected metrics; check HPA conditions/Events and metrics APIs. Using custom metrics or CPU `averageValue` instead of utilization behaves differently.

### 8.2. VPA and Resource Modification Workflows

Vertical Pod Autoscaler (VPA) is an **optional add-on** if installed in the cluster. It can recommend or modify resource requests/limits per configuration and cluster version. Updating resources may recreate Pods or apply in-place updates if supported.

Never assume VPA is installed by default or that changes apply without disruption. Clarify who owns resource specs (GitOps manifests, VPA, admission, Helm) so actors do not overwrite each other.

### 8.3. Updating Pod Templates and QoS

In standard Deployments/StatefulSets, editing `spec.template.spec.containers[*].resources`:

- Changes the Pod template and triggers a rollout of new Pods.
- New Pods receive post-admission specs; kubelet assigns QoS based on actual resources.
- Old Pods continue running during rollout, so **two groups of Pods with different QoS classes** may coexist temporarily in the same Deployment.
- If a rollout stalls because new requests fail to schedule, inspect ReplicaSet/Pod status, Events, quorum (if stateful), and rollout strategy rather than trusting `kubectl apply`'s exit code.

In clusters supporting **in-place Pod resource resizing** or Pod-level resource settings, check version/feature behavior explicitly; this lesson assumes standard Pod-replacement rollouts and never recommends manually deleting Pods as the primary way to update resources.

### 8.4. Avoid "QoS Optimization" That Breaks Availability

Changes that sound good on paper can backfire:

| Change | Goal | Risk if unmeasured/unverified |
|---|---|---|
| Raise requests to match limits for Guaranteed | Stronger protection under contention | Fails to schedule enough Pods, inflates reservation cost, shifts HPA utilization |
| Tighten CPU limit close to CPU request | Cap CPU usage | Raises throttling, latency, and health probe timeouts |
| Lower memory limit to avoid memory overcommit | Cap RAM/cost | `OOMKilled` on peaks; restart loops hurt availability |
| Remove CPU limit, keep CPU request | Allow bursting | Pod becomes Burstable unless Guaranteed criteria still hold; monitor CPU contention |
| Remove all requests and limits | Reduce scheduling requirements | BestEffort vulnerability; unstable HPA utilization and capacity planning |
| Enforce default LimitRange on namespace | Standardize resources | Live QoS and requests diverge from source manifests; quotas may block creation |

## 9. QoS Troubleshooting Runbook

### 9.1. Pod Fails to Schedule

Symptom: Pod `Pending`, Events include `FailedScheduling` or `Insufficient cpu/memory`.

~~~bash
kubectl -n qos-lab get pods -o wide
kubectl -n qos-lab describe pod qos-guaranteed
kubectl -n qos-lab get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

Investigation steps:

1. Compare CPU/memory **requests** against node `Allocatable` and already-requested resources.
2. Check node affinity, taints/tolerations, topology, PVCs, and quotas before blaming requests alone.
3. If resource requests far exceed measured needs, resize them in the **manifest source**.
4. If the workload genuinely needs those resources, provision capacity, autoscale nodes, or target a suitable node pool; never strip resources just to force scheduling at any cost.
5. For Deployments, monitor rollout status, Ready/Available Pods, and avoid disrupting healthy replicas.

### 9.2. Container Frequently `OOMKilled`

~~~bash
kubectl -n qos-lab get pod POD_NAME -o yaml
kubectl -n qos-lab describe pod POD_NAME
kubectl -n qos-lab logs POD_NAME -c CONTAINER_NAME --previous
~~~

Check `status.containerStatuses[*].lastState.terminated.reason`, `exitCode`, memory limits, and usage/working set. Increase memory limits after measuring true peaks, fix leaks, tune heaps, or shrink batch sizes.

**Do not simply switch QoS to Guaranteed and hope OOM stops.** A Guaranteed Pod with memory request=limit=128Mi will still OOM if the app needs 256Mi.

### 9.3. Pod Evicted Due to Node Pressure

~~~bash
kubectl -n qos-lab get pods -o wide
kubectl -n qos-lab describe pod POD_NAME
kubectl get nodes
kubectl describe node NODE_NAME
~~~

Check for `Evicted`, Node conditions `MemoryPressure`/`DiskPressure`/`PIDPressure`, kubelet events, and resource-consuming Pods on the node. Under `DiskPressure`, ephemeral storage usage/garbage collection may matter more than CPU/memory QoS. Never treat QoS as a cure-all for every pressure signal.

Rather than simply restarting Pods, fix the **root cause of node pressure**: tune requests/limits, clean unused artifacts via proper workflows, trim temporary logs/storage, update capacity planning, or cap workloads. If a node has an infrastructure fault, remediate the node.

### 9.4. CPU Throttling and Probe Timeouts

When an app runs abnormally slowly without OOM:

1. Check current CPU usage via available metrics and compare with CPU request/limit.
2. If Prometheus/cAdvisor or cgroup observability is available, inspect CPU throttling metrics per version/runtime; `kubectl top` alone generally **does not show throttling fully**.
3. Inspect readiness/liveness/startup probes and response-time logs.
4. Determine whether CPU is capped too tightly, experiencing contention, or blocked on a dependency.
5. Test changes in staging and measure latency, error rate, restarts, and HPA behavior before production rollout.

Never raise probe `timeoutSeconds` indefinitely to mask CPU starvation. Probes should tolerate legitimate spikes without blinding health detection.

### 9.5. Pod Has a Different QoS Than Expected From YAML

~~~bash
kubectl -n qos-lab get pod POD_NAME -o yaml
kubectl -n qos-lab describe pod POD_NAME
kubectl -n qos-lab get limitrange,resourcequota
~~~

Compare **every container's** resources, including init containers, against your manifest. Check LimitRange/defaulting, admission webhooks, server-side apply/field ownership, Pod-level resources if used, and whether VPA/an operator manages resource specs.

If the Pod belongs to a Deployment, inspect the **live Pod template** and actual revision: sometimes the source manifest was edited while old Pods remained because the rollout did not finish.

## 10. Safe Operations Checklist When Managing QoS

- [ ] Verify workload, context, namespace, owner, and manifest/GitOps source before editing.
- [ ] Check both CPU and memory `requests` and `limits`; never infer QoS from a single container.
- [ ] Verify `status.qosClass` on the live Pod; check LimitRange and admission defaulting.
- [ ] Distinguish QoS from PriorityClass, PDBs, scheduling, node affinity, and Service readiness.
- [ ] Set CPU requests from placement needs and CPU limits from measured burst/throttling behavior.
- [ ] Set memory requests/limits from working set, peaks, and runtime/heap requirements—not averages alone.
- [ ] Account for init containers/sidecars and effective resources during scheduling.
- [ ] Monitor `OOMKilled`, `Evicted`, `MemoryPressure`, and distinct crash reasons.
- [ ] Never assume Guaranteed Pods cannot OOM, evict, crash, or lose a node.
- [ ] Never assume BestEffort is always evicted first while ignoring priority and usage above requests.
- [ ] When updating Deployment/StatefulSet resources, plan rollout, Ready/Available targets, and rollback.
- [ ] Assess HPA impact when editing CPU requests and interactions with VPA/other controllers.
- [ ] Gather cluster metrics on usage, throttling, restarts, and latency after deployment.
- [ ] Never induce memory pressure/CPU stress intentionally on shared clusters for experiments.

## 11. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Guaranteed means Kubernetes guarantees the app stays fast and can never OOM." | It is a QoS class set by CPU/memory requests/limits; throttling, OOM, and node failures still happen. |
| "A Pod with CPU request=limit is Guaranteed." | **Memory request=limit is also required**, and must hold for all eligible containers. |
| "Setting CPU/memory limits without requests always produces BestEffort." | API defaulting can populate requests equal to limits; inspect the live Pod. |
| "Burstable only occurs when request and limit are both set and unequal." | Any CPU/memory request or limit that falls short of Guaranteed criteria yields Burstable. |
| "BestEffort cannot use CPU/RAM." | It uses available resources on the node, just without request-based reservations. |
| "QoS is assigned per container." | QoS class is assigned **to the whole Pod** based on eligible containers. |
| "Init containers are short-lived so they do not affect QoS/scheduling." | Init container resources still enter QoS and scheduling calculations; restartable sidecars have separate resource rules. |
| "BestEffort is always the very first Pod evicted." | Eviction also weighs usage above requests, priority, pressure type, and node state. |
| "`OOMKilled` and `Evicted` are the same error." | OOM kill involves memory/cgroups/kernel; eviction is kubelet handling node pressure per policy. |
| "Guaranteed means CPU cannot be throttled." | CPU limits can still throttle even when request=limit. |
| "Changing requests does not affect HPA." | HPA CPU utilization uses requests as its denominator in utilization mode. |
| "`kubectl top` is enough to prove no CPU throttling." | You need proper cgroup/monitoring metrics; `top` mainly shows recent usage. |
| "Removing limits is always better to prevent OOM." | Omitting memory limits increases node-pressure risk; evaluate workload and policy. |
| "`Available=True` means all replicas use the new QoS." | During a rollout, old and new Pods with different resource specs/QoS may coexist. |

## 12. Self-Check Questions

1. A single-container Pod has CPU request=limit=200m, memory request=64Mi, limit=128Mi. What is its QoS? Why?
2. A Pod has two app containers: container A has matching CPU/memory request=limit, container B declares no resources. Is it still Guaranteed?
3. Why **can** a Pod declaring CPU/memory limits without requests be classified as Guaranteed after admission?
4. A Pod declares only `ephemeral-storage` request/limit and omits CPU/memory. What is its traditional CPU/memory QoS?
5. How do CPU requests vs. CPU limits affect scheduling and throttling? Why is a request not a hard cap?
6. Why can a Guaranteed Pod with a 128Mi memory limit still be `OOMKilled` if the app needs 256Mi?
7. Distinguish a Pod `Evicted` due to Node `MemoryPressure` from a container restarting due to `OOMKilled`.
8. Why can you not claim a BestEffort Pod will **always** be evicted before every Burstable or Guaranteed Pod?
9. A Deployment modifies resource requests in its Pod template and is rolling out. Why might both `Guaranteed` and `Burstable` Pods appear simultaneously?
10. A namespace has a LimitRange supplying default CPU/memory requests/limits. Why might a Pod with no `resources` in its manifest fail to become BestEffort?
11. If an API uses 200m CPU while its CPU request increases from 100m to 500m, how does HPA CPU utilization change?
12. Why can setting CPU request=limit to 100m achieve Guaranteed yet raise p99 latency?
13. A Pod is Pending with `Insufficient memory`, while `kubectl top nodes` shows modest RAM usage. Why are these observations not contradictory?
14. When suspecting CPU throttling, `kubectl top` is insufficient: which metrics and data do you need?
15. For stateful workloads requiring quorum, why does editing requests/limits and rolling out to "upgrade QoS" require more careful planning than editing a test Pod?

**Key Takeaways:** `Guaranteed`, `Burstable`, and `BestEffort` are **Pod QoS classifications** determined by CPU/memory requests/limits (and cluster-supported resource mechanisms), not automatic SLAs. `Guaranteed` requires equal CPU/memory request=limit pairs across all relevant containers; `Burstable` specifies requests/limits without meeting Guaranteed criteria; `BestEffort` omits CPU/memory requests/limits. Verify `status.qosClass`, measure actual resources, distinguish throttling/OOM/eviction, and choose configurations supporting **capacity, performance, and resilience**.
