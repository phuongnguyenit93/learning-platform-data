# Distinguishing Requested Resources, Used Resources, and Remaining Node Allocatable Capacity

A Kubernetes node has **8 CPUs and 16 GiB RAM**. Observability dashboards show actual CPU utilization at roughly **30%**, yet a new Pod requesting **2 CPUs** remains **Pending** and the scheduler reports **Insufficient cpu**. This is not necessarily a scheduler bug: **the resources a Pod requests to be scheduled are not the same as the resources processes are actively consuming at measurement time**.

In Kubernetes, you must separate at least four concepts: **Capacity** (total node capability), **Allocatable** (portion allocatable to Pods), **Requests** (amount declared by workloads for scheduler calculation), and **Usage** (actual consumption measured by metrics). A fifth concept is **Limits**, the container's runtime constraint when configured. Confusing these numbers skews sizing, troubleshooting, autoscaling, and capacity planning.

This lesson belongs to the **Compute Resources** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. The topic connects Kubernetes scheduling mechanics to Pods, Deployments, Services, DaemonSets, storage, networking, RBAC, autoscaling, and operations following **desired state**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **requests**, **limits**, **usage**, **node capacity**, **node allocatable**, total committed requests, and remaining request headroom.
- Read CPU **m** (*millicore*) and memory **Mi/Gi** units without confusing decimal and binary values.
- Understand why the scheduler evaluates **Pod requests** and other constraints rather than using **`kubectl top`** as its placement criterion.
- Roughly calculate whether a node can accept a Pod with given requests, and detect **fragmentation** across nodes.
- Distinguish CPU throttling, memory `OOMKilled`, node memory pressure/eviction, and Pod `Pending`.
- Read **`kubectl describe node`**, **`kubectl get node -o yaml`**, **`kubectl top node/pod`**, Pod specs, and Events without mixing up metric types.
- Recognize the impact of init containers, sidecars, pod overhead, DaemonSets, `LimitRange`, `ResourceQuota`, and QoS.
- Explain differences between HPA, VPA, cluster autoscaler, and changing workload requests/limits.
- Practice deploying a small Deployment with requests/limits, observe node placement and actual usage, and make safe sizing decisions.

## 2. Five Concepts to Keep Separate

| Concept | Where does it live? | What question does it answer? | Is it actual usage? |
| --- | --- | --- | --- |
| **Node Capacity** | Node.status.capacity | How many total resources does the node report? | No |
| **Node Allocatable** | Node.status.allocatable | How much resource does the node make available for Pods under allocation rules? | No |
| **Requests** | Pod/container resources.requests | How much resource budget must the scheduler reserve to accept placement? | No |
| **Limits** | Pod/container resources.limits | What usage ceiling/constraint does the runtime enforce? | No |
| **Usage** | Metrics from kubelet/metrics-server/monitoring | How much CPU/memory is actually being consumed during the measurement window? | **Yes**, subject to measurement method and latency |

**Requests are a scheduling commitment, not a region of RAM or CPU hard-allocated exclusively upfront.** A container requesting **500m CPU** may use almost no CPU while idle, yet the scheduler still counts 500m in the placement budget. Conversely, without a CPU limit on an idle node, it can consume **more than 500m**.

**Limits do not replace requests.** A Pod requesting 100m CPU with a 500m CPU limit is evaluated by the scheduler mainly on its **100m request**, without needing 500m free to accept placement. The runtime enforces limits when the container runs, using distinct mechanisms for CPU and memory.

**Usage does not decide whether a Pod can be scheduled.** The scheduler makes decisions from declared resources, node capability, and Pod constraints rather than assuming usage in one brief sample will stay constant.

## 3. Which Units Do CPU and Memory Use?

### 3.1. CPU: Cores and Millicores

Kubernetes expresses CPU in logical cores and the **m** unit:

| Value | Meaning |
| --- | --- |
| **1** | One equivalent CPU/logical core |
| **1000m** | Equal to 1 CPU |
| **500m** | Equal to 0.5 CPU |
| **250m** | Equal to 0.25 CPU |
| **50m** | Equal to 0.05 CPU |
| **2** | Equal to 2000m CPU |

**A CPU request does not mean pinning to a physical CPU.** By default, containers share CPU under Linux/runtime scheduling. Specialized configurations such as CPU Manager static policy with Guaranteed Pods requesting whole CPUs can assign exclusive CPUs under specific rules; do not infer that from a typical request.

### 3.2. Memory: Mi/Gi and Uppercase Symbols

| Value | Approximate | Note |
| --- | --- | --- |
| **128Mi** | 128 × 2^20 bytes | Binary unit |
| **1Gi** | 1024 MiB | Not equal to 1000 MB |
| **1G** | 10^9 bytes | Decimal unit |
| **512M** | 512 × 10^6 bytes | Not equal to 512Mi |
| **400m** | 0.4 byte in quantity notation | **Does not** mean 400 MB |

**Warning:** **m** in CPU represents millicores; in a memory quantity, **m** is still the milli prefix on bytes, not megabytes. Use **Mi/Gi** for memory to avoid severe misconfiguration.

### 3.3. Requests and Limits in a Container

~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi
~~~

Meaning:

- The scheduler counts a request of **0.25 CPU + 256Mi** when evaluating a node for the Pod.
- CPU limit **500m** can throttle the container's CPU time if it tries to exceed that rate across enforcement intervals.
- Memory limit **512Mi** can cause an **OOM kill** when accounted memory exceeds the threshold under runtime/cgroup enforcement.
- If the app currently consumes only **40m CPU and 100Mi**, requests remain 250m/256Mi in scheduling calculations.

Do not call a memory request a hard-locked block of pre-allocated RAM for the container. Requests influence placement, resource sharing, and certain pressure decisions, while actual RAM fluctuates during execution.

## 4. Capacity Differs From Allocatable

A node may advertise:

~~~yaml
status:
  capacity:
    cpu: "8"
    memory: 16Gi
    pods: "110"
  allocatable:
    cpu: "7500m"
    memory: 14Gi
    pods: "110"
~~~

This is an **illustrative example**, not fixed output for every 8 CPU/16Gi node.

- **Capacity** reflects resources advertised by kubelet/node at the node level.
- **Allocatable** reflects the portion available for Pod workloads after accounting for node-reserved budgets and reservation mechanisms.
- The gap between Capacity and Allocatable can stem from **kubeReserved**, **systemReserved**, eviction thresholds, and kubelet/node settings.
- **Allocatable does not mean the node currently has that much free capacity.** It is the total scheduling budget ceiling for Pods before subtracting requests of already-scheduled Pods.
- **pods** is also a capacity/allocatable resource: nodes cap total Pod count, not only CPU/memory.

Do not assume Capacity minus Allocatable equals the CPU/memory the OS **is actively consuming**. Those are distinct concepts.

### 4.1. Inspecting Directly on the Node

~~~bash
kubectl get nodes
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CAP_CPU:.status.capacity.cpu,ALLOC_CPU:.status.allocatable.cpu,CAP_MEM:.status.capacity.memory,ALLOC_MEM:.status.allocatable.memory,ALLOC_PODS:.status.allocatable.pods
kubectl describe node <node-name>
~~~

In **kubectl describe node**, the **Capacity**, **Allocatable**, and **Allocated resources** sections answer different questions. Do not treat **Allocated resources** as runtime usage; it primarily summarizes Pod requests/limits known to Kubernetes.

If your account only has namespace-scoped RBAC, reading cluster-scoped Node objects may be denied. Use appropriate permissions or ask an operator for the output; never grant `cluster-admin` merely to inspect resources.

## 5. Remaining Request Budget Considered by the Scheduler

Conceptually, for a request-allocatable resource:

\[
\text{Requested headroom} \approx \text{Node Allocatable} - \sum\text{effective Pod Requests placed on the node}
\]

The **≈** reminds us this is a rough budget view, not the complete scheduling algorithm: the scheduler also evaluates node affinity, taints, volumes, Pod overhead, Pod count, topology, assumed/reserved Pods in flight, and active plugins.

**Node example:**

| Item | CPU | Memory |
| --- | ---: | ---: |
| Capacity | 8000m | 16Gi |
| Allocatable | 7500m | 14Gi |
| Requests of node agents/workloads | 700m | 1Gi |
| Requests of application group A | 4500m | 7Gi |
| Requests of application group B | 1200m | 2Gi |
| **Total committed requests** | **6400m** | **10Gi** |
| **Approximate requested headroom** | **1100m** | **4Gi** |

Calculation:

~~~text
CPU headroom = 7500m - (700m + 4500m + 1200m) = 1100m
Memory headroom = 14Gi - (1Gi + 7Gi + 2Gi) = 4Gi
~~~

A Pod requesting **900m CPU and 3Gi memory** can pass the **CPU/memory resource check** on this node, **if** all other scheduling constraints also pass. A Pod requesting **1200m CPU and 2Gi memory** does not fit the 1100m CPU budget, even if the node is very idle in CPU usage.

### 5.1. Why Can the System Show Low Usage Yet Report Insufficient cpu?

Suppose metrics around that time show:

~~~text
Measured CPU usage:    2700m
Measured memory usage: ~8.5Gi
Total CPU requests:    6400m
Total memory requests: 10Gi
Allocatable CPU:       7500m
Allocatable memory:    14Gi
~~~

Actual CPU usage of **2700m** does not pull total scheduler-counted requests down from **6400m** to 2700m. A 1200m request is still rejected because requested headroom is only **1100m**.

Conversely, if requests total only 2500m while actual memory usage climbs close to physical capacity, the scheduler may still see enough request headroom to place a new Pod. That Pod may then hit **memory pressure/eviction** when actual workloads exceed what requests reflect.

**Never substitute a usage number directly for request headroom or vice versa.**

## 6. Node Usage Is Observational Data, Not Committed Budget

**kubectl top** typically retrieves resource metrics through metrics-server (when installed and healthy), sourced ultimately from kubelet metrics. Data reflects sampling timestamps, delay, and specific measurement semantics.

~~~bash
kubectl top nodes
kubectl top pods -A
kubectl -n staging top pods --containers
~~~

Typical outputs:

| Output | Primary content | What it is not |
| --- | --- | --- |
| **kubectl top node** | CPU/memory usage measured over a window/timestamp | Total committed requests |
| **kubectl top pod** | CPU/memory usage of containers in the Pod | Declared requests/limits |
| **kubectl describe node** Allocated resources section | Summed requests/limits from Pod specs | Live memory working set or CPU usage |
| **kubectl get pod -o yaml** | resources.requests/limits and status | Historical usage graphs |
| Prometheus/Grafana systems | Time series measured per specific metric | Automatically equivalent to scheduling headroom |

**CPU usage** is a CPU consumption rate aggregated over a time window. **Memory usage** is typically a working-set-style metric or pipeline metric, not necessarily equal to total RSS or immediately reclaimable RAM. Different dashboards include or exclude different cache/system memory categories.

Therefore, whenever comparing two numbers, check the **source, metric definition, timestamp, sampling window, and units**.

### 6.1. Why Might kubectl top Not Work?

If a cluster lacks metrics-server or the metrics API is unhealthy, `kubectl top` can report metrics unavailable. That **does not mean the scheduler cannot schedule Pods**; the scheduler still reads resource requests and Node Allocatable from the API.

Example:

~~~bash
kubectl top pods -n staging
~~~

If the command fails, continue with **kubectl get/describe** and your organization's observability stack instead of installing cluster-wide components during a lab.

### 6.2. Do Not Mechanically Set Requests From a Usage Snapshot

If an application uses 80m CPU while idle, do not immediately set its request to 80m. Examine:

- p50/p95/p99 usage across representative cycles.
- Traffic spikes and startup/warmup windows.
- Latency/SLOs under CPU contention.
- Memory working set, heap/off-heap, and true peaks.
- Replica count, HPA, architecture, and rolling update impact.
- Node overcommit effects and competing Pods.

Requests are a **commitment for stable operation when nodes are busy**, not a snapshot of one quiet moment.

## 7. The Scheduler Does Not Evaluate a Single "Free CPU" Number

Generalized scheduler flow:

~~~mermaid
flowchart TD
    A["Pod Pending / unscheduled"] --> B["Read Pod effective resource requests"]
    B --> C["Filter nodes by Allocatable - committed requests"]
    C --> D{"Any eligible nodes left?"}
    D -->|No| E["Pending / Unschedulable; inspect Events"]
    D -->|Yes| F["Check taints, affinity, volumes, topology, ports, Pod count..."]
    F --> G{"Any node passes all filters?"}
    G -->|No| E
    G -->|Yes| H["Score / select node"]
    H --> I["Reserve/Bind Pod and kubelet runs containers"]
    I --> J["Measure actual usage; check pressure/limits"]
~~~

This is a learning diagram, not an exact plugin-by-plugin trace across every Kubernetes version. The key insight is that the scheduler checks **declared constraints and scheduling state**, never solely measured CPU/memory usage.

### 7.1. Fragmentation: Cluster Total Looks Sufficient, Yet No Single Node Fits

Suppose two nodes each have **4 CPU and 8Gi** allocatable:

| Node | CPU headroom by requests | Memory headroom by requests |
| --- | ---: | ---: |
| worker-a | 1 CPU | 6Gi |
| worker-b | 3 CPU | 1Gi |
| **Sum across both nodes** | **4 CPU** | **7Gi** |

A new Pod requests **2 CPU and 2Gi**. Total cluster headroom looks sufficient, yet:

- worker-a lacks **2 CPU**.
- worker-b lacks **2Gi memory**.

No single node satisfies **both** resources, so the Pod stays Pending with **Insufficient cpu/memory** even though cluster-wide sums appear "plenty."

This is **fragmentation**. Never subtract total cluster requests from total cluster capacity and declare a Pod guaranteed to fit.

### 7.2. Other Constraints Can Still Block a Pod

A Pod can stay Pending even when one node has enough requested headroom because:

- The node has a **NoSchedule taint** that the Pod does not tolerate.
- **nodeSelector/required nodeAffinity** does not match.
- A Volume/PVC can only attach in a different topology.
- **Pod count** on the node has reached its limit.
- A HostPort is occupied or extended device resources (GPU) are insufficient.
- **Topology spread**, pod affinity/anti-affinity, or another policy forbids placement.

When diagnosing, read **Pod Events** rather than staring only at CPU charts.

## 8. Effective Pod Requests Are Not Always the Sum of Every Container

For a Pod with **regular application containers**, the scheduler sums their requests accordingly:

~~~yaml
spec:
  containers:
    - name: api
      resources:
        requests:
          cpu: 200m
          memory: 256Mi
    - name: proxy
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
~~~

In this simple example:

~~~text
Pod CPU request = 200m + 100m = 300m
Pod memory request = 256Mi + 128Mi = 384Mi
~~~

### 8.1. Regular Init Containers

For init containers that run sequentially and exit before app containers start, the basic effective Pod request calculation uses the **maximum between the sum of app container requests and the largest individual init container request** per resource (plus Pod overhead if any).

Example:

~~~yaml
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo preparing"]
      resources:
        requests:
          cpu: 700m
          memory: 64Mi
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 200m
          memory: 256Mi
    - name: proxy
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
~~~

In this **regular sequential init container** model:

~~~text
CPU effective request = max(700m, 200m + 100m) = 700m
Memory effective request = max(64Mi, 256Mi + 128Mi) = 384Mi
~~~

**Do not apply this simplified formula blindly to every modern Pod** without checking details. **Restartable init containers/sidecars** can run concurrently with app containers, changing effective resource rules; Kubernetes also supports **Pod-level resources** and **Pod overhead** depending on version/features. When those are present, consult documentation for your cluster version and inspect the admission-defaulted Pod spec.

### 8.2. Pod Overhead and RuntimeClass

If a Pod uses a **RuntimeClass** with overhead, the scheduler can add **Pod overhead** on top of container requests. A Pod using a sandboxed runtime can carry substantial overhead relative to a standard container.

~~~text
Effective Pod request
  = component requests per Pod semantics
  + Pod overhead (if applicable)
~~~

Node.status.allocatable is the budget **for Pods**, so the scheduler must account for the entire Pod's request, not just the main container while ignoring init containers and sandbox overhead.

## 9. Requests and Limits Affect Runtime Differently

### 9.1. CPU Request and CPU Limit

- **CPU request** informs the scheduler of the Pod's CPU budget and shapes CPU sharing when multiple containers contend.
- **CPU limit** is typically enforced by Linux CPU cgroup quota/throttling (when configured and supported).
- When a node is idle, a container **without a CPU limit** can consume more CPU than its request.
- With a low CPU limit, a container can be **throttled** even while the node overall has idle CPU.
- CPU throttling can elevate latency, slow startup, and cause liveness/readiness probe timeouts if the app is starved of CPU.

Example container:

~~~yaml
resources:
  requests:
    cpu: 100m
  limits:
    cpu: 200m
~~~

If the workload tries to use 800m CPU while serving a request, the **200m** CPU limit can throttle it. **Observed CPU usage of 200m** does not prove the app only needs 200m; it may simply be hitting the ceiling and unable to get more.

### 9.2. Memory Request and Memory Limit

- **Memory request** serves scheduling decisions and factors into certain protection/eviction rules.
- **Memory limit** is a cgroup/runtime cap; exceeding it can result in the process being **OOMKilled**.
- Memory is generally not "throttled" like CPU as a universal default policy; excessive memory allocation can trigger a kill.
- **`OOMKilled`** must be verified via **`lastState.terminated.reason`**, Events, and memory metrics—never inferred from exit code alone.
- A Pod whose memory usage exceeds its request while staying under its limit can continue running; however, risk rises when the node hits **memory pressure**.

Example:

~~~yaml
resources:
  requests:
    memory: 128Mi
  limits:
    memory: 256Mi
~~~

If the application regularly consumes 220Mi while requesting only 128Mi, the scheduler may pack more Pods onto the node than actual memory usage allows. When all Pods increase memory concurrently, the node can hit pressure/eviction even if no single container crossed its individual limit.

### 9.3. Total Limits Can Exceed Allocatable

The scheduler primarily checks **requests**, without requiring the sum of all **CPU/memory limits** to stay below Node Allocatable. Thus a node can have summed limits exceeding allocatable, commonly known as **overcommit**.

CPU overcommit is generally managed through sharing and throttling; memory overcommit carries higher risk because RAM is finite and can lead to OOM/eviction.

**Never raise limits arbitrarily to fix Pending due to Insufficient cpu**. When a Pod is Pending because of large requests, changing limits without adjusting requests will not solve placement conflicts.

## 10. QoS Classes and Node Pressure

Kubernetes traditionally groups Pods into QoS classes:

| QoS | Typical characteristics | General meaning |
| --- | --- | --- |
| **Guaranteed** | Every container has equal CPU/memory requests and limits meeting API/QoS criteria | Given stronger protection in certain node-pressure mechanisms |
| **Burstable** | Has requests/limits but does not satisfy all Guaranteed conditions | Protection depends on requests, usage, priority, and eviction mechanisms |
| **BestEffort** | No CPU/memory requests/limits per applicable classification | Most exposed to disruption during node pressure |

**QoS is not a guarantee that a Pod will never be evicted.** Pod priority, actual usage relative to requests, node pressure type, resource type, and eviction ranking all matter. Severe resource exhaustion on a node can still disrupt properly requested Pods.

Example:

~~~yaml
resources:
  requests:
    cpu: 200m
    memory: 256Mi
  limits:
    cpu: 200m
    memory: 256Mi
~~~

This is a single container's requests=limits pattern and can contribute to a **Guaranteed** Pod if **every container** and all other classification criteria align. Do not infer Pod-wide QoS from one container alone.

### 10.1. When Does Kubelet Evict Pods?

Kubelet monitors pressure signals such as memory, ephemeral-storage, and PIDs. When thresholds are crossed and sufficient resources cannot be reclaimed, kubelet can evict Pods per policy. This differs from:

- **Container OOMKilled:** killed due to memory limit or related OOM condition.
- **Pending/Unschedulable:** scheduler has not placed the Pod due to requests/constraints.
- **CPU throttling:** container keeps running with restricted CPU time.
- **Deployment rollout:** controller deliberately replaces Pods when the Pod template changes.

An evicted Pod may be replaced by its ReplicaSet/Deployment/Job, though that does not guarantee nodes have enough capacity to place the replacement Pod.

## 11. ResourceQuota and LimitRange Are Not Node Allocatable

**ResourceQuota** and **LimitRange** are **namespace-level** resource management policies, distinct from per-node resource budgets.

### 11.1. ResourceQuota

Example namespace quota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: workload-budget
  namespace: staging
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
~~~

Quota caps total declared requests/limits within the namespace. A Pod can be **rejected at creation by the API** for quota even when nodes have spare resources; conversely, remaining namespace quota does not guarantee the scheduler can find a node fitting the Pod's requests.

~~~bash
kubectl -n staging get resourcequota
kubectl -n staging describe resourcequota workload-budget
~~~

### 11.2. LimitRange

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: staging
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      min:
        memory: 32Mi
      max:
        memory: 2Gi
~~~

LimitRange can inject **defaults** or enforce min/max bounds per container policy. Hence a manifest declaring no resources may receive requests/limits at admission, making the **live Pod differ from the source YAML**.

Additionally, when only a CPU/memory limit is declared without a request, Kubernetes defaulting can set **the request equal to the limit** if no other default request applies. Never assume **omitted request = scheduler counts zero request**; read the live post-admission Pod.

~~~bash
kubectl -n staging get limitrange
kubectl -n staging describe limitrange container-defaults
kubectl -n staging get pod <pod-name> -o yaml
~~~

## 12. DaemonSets, Node System Components, and Real Overhead

Logging agents, metrics collectors, CNI, or CSI plugins often run as **DaemonSets** on eligible nodes. Those Pods also consume resource requests/limits from node budgets. An 8-CPU node is not reserved solely for your application.

~~~text
Node Allocatable
  ├─ Logging agent DaemonSet requests
  ├─ Metrics/CNI/CSI DaemonSet requests
  ├─ Namespace A workload requests
  ├─ Namespace B workload requests
  └─ Requested headroom
~~~

The **Capacity − Allocatable** difference accounts for node reservation mechanisms, yet **it does not mean all DaemonSet requests are already deducted in that gap**. DaemonSet Pods are workload Pods whose requests count toward total allocated requests on the node.

When the cluster autoscaler provisions a node, that new node may need to host several DaemonSet Pods. Usable capacity for new workloads is therefore smaller than raw allocatable before subtracting required node-agent requests.

Likewise, changing a DaemonSet's image or resource requests can alter requested headroom across **many nodes**, impacting scheduling for other applications.

## 13. CPU/Memory and Other Resources

Although this lesson focuses on compute resources, placement decisions also involve:

| Resource | Example | Note |
| --- | --- | --- |
| **ephemeral-storage** | 2Gi | For temporary local storage on the node; subject to eviction |
| **pods** | Node allocatable pods=110 | Caps Pod count per node |
| **hugepages-2Mi** | 64Mi | Not regular memory; requires proper configuration |
| **nvidia.com/gpu** | 1 | Extended device resource; cannot substitute with CPU |
| **Pod overhead** | Sandbox CPU/memory | Depends on RuntimeClass; must enter effective resource budget |

**ephemeral-storage** differs from PVC/PV persistent storage. A node with plenty of RAM does not automatically have enough temporary disk; writing heavy logs or `emptyDir` data on the node can trigger storage pressure or eviction.

GPUs and extended resources follow distinct request/limit rules (for instance, many extended resources require requests equal to limits). Do not apply CPU/memory formulas blindly to every resource type.

## 14. HPA, VPA, and Cluster Autoscaler View Resources Differently

| Component | Primary adjustment | Key data/signals | Limitations |
| --- | --- | --- | --- |
| **HPA** | Desired replica count of scalable workloads | Metrics such as CPU utilization, memory/custom/external metrics | Does not directly add nodes or edit Pod limits |
| **VPA** | Recommends or adjusts container requests/limits per policy | Historical usage, sizing signals | Applying changes via recreation or resize depends on controller/features |
| **Cluster Autoscaler** | Node/node-group count when capacity/scheduling demands | Unschedulable Pods, requests, node group capabilities | Adding nodes does not fix bugs, bad images, or unmatched taints |
| **Scheduler** | Assigns Pods to nodes | Requests, allocatable, and constraints | Does not decide from CPU usage snapshots |

### 14.1. HPA CPU Utilization Uses Requests as Denominator

An HPA driven by CPU utilization percentage generally computes:

\[
\text{CPU utilization} \approx \frac{\text{CPU usage}}{\text{CPU request}}\times100\%
\]

For example, a container averaging **80m CPU** with a **100m** request shows roughly **80% utilization**, not 80m/500m even if its limit is 500m. Across multiple Pods/containers, the controller applies its own aggregation/adjustment rules; the single-container example merely illustrates the denominator.

If relevant Pods/containers lack CPU requests, CPU-utilization HPA may fail to compute the metric or fail to scale as expected. Increasing requests **lowers request-relative utilization** for the same usage, while also making scheduling tighter. Request sizing thus shapes both **placement and autoscaling**.

### 14.2. VPA and Resource Changes

VPA can suggest requests/limits from historical usage and policies; how updates take effect depends on cluster support, eviction/recreation, or in-place resize. Do not treat editing requests in a Deployment's Pod template as auto-resizing all running Pods; changing the Pod template normally triggers a rollout.

Watch interactions between VPA and HPA if both adjust based on CPU/memory; align policies instead of creating competing control loops.

### 14.3. Cluster Autoscaler Does Not Simply Read kubectl top

Cluster Autoscaler typically expands a node pool when eligible Pods cannot schedule due to insufficient node capacity and adding a node would allow them to run. A cluster at **90% CPU usage** where every Pod is already scheduled may not scale up solely because a `top` graph looks high.

Conversely, a Pod Pending with a 4-CPU request can trigger node scale-out even while existing nodes have low usage, provided a matching node group exists and autoscaler policies permit it.

## 15. Lab: Deployment Requests/Limits and Reading Node Headroom

This lab uses a small Deployment with **two BusyBox Pods**. The goal is observing declared resource requests, node placement, and actual usage without generating heavy CPU/memory load. **Run only in a test cluster or assigned lab namespace.**

### Step 1 — Check Context and Permissions

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace compute-lab
kubectl auth can-i create deployments -n compute-lab
kubectl auth can-i get pods -n compute-lab
kubectl auth can-i get nodes
~~~

If the namespace already exists, verify it is your isolated lab scope. Without permission to create a Namespace, use an assigned test namespace and update **metadata.namespace** and **-n** flags accordingly.

**get nodes** may be restricted because Nodes are cluster-scoped; if denied, you can still learn the Pod resources portion and use node details provided by an administrator.

### Step 2 — Save Manifest compute-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: compute-demo
  namespace: compute-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: compute-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: compute-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 3600"]
          resources:
            requests:
              cpu: 50m
              memory: 24Mi
            limits:
              cpu: 200m
              memory: 96Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

**Expected from the manifest**:

- One Pod requests **50m CPU + 24Mi memory**.
- One Pod has limits **200m CPU + 96Mi memory**.
- Two Pods total **100m CPU + 48Mi memory** in requests barring extra overhead/containers.
- Two Pods total **400m CPU + 192Mi memory** in container limits.
- **Actual usage** of the `sleep` process is typically lower than the CPU request; memory usage does not necessarily equal the request and must be measured.

This is a small illustrative configuration; clusters with LimitRange/ResourceQuota or admission policies may impose extra bounds. Do not assume this manifest is accepted unchanged on every cluster.

### Step 3 — Dry-Run, Apply, and Observe Pods

~~~bash
kubectl apply --dry-run=server -f compute-demo.yaml
kubectl apply -f compute-demo.yaml
kubectl -n compute-lab rollout status deployment/compute-demo --timeout=180s
kubectl -n compute-lab get pods \
  -l 'app.kubernetes.io/name=compute-demo' -o wide
~~~

**--dry-run=server** validates schema/admission without creating live Pods. Once rollout finishes, both Pods may land on the same node or on two different nodes. **A Deployment does not by default guarantee one Pod per node**; do not treat two Pods on one node as a failure.

Read resources from the live Pods to check for defaulting:

~~~bash
kubectl -n compute-lab get pods \
  -l 'app.kubernetes.io/name=compute-demo' -o yaml
kubectl -n compute-lab describe deployment compute-demo
~~~

Check **spec.containers[*].resources.requests** and **limits** on each Pod.

### Step 4 — Identify Which Nodes Placed the Pods

~~~bash
kubectl -n compute-lab get pods \
  -l 'app.kubernetes.io/name=compute-demo' \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase
~~~

If both Pods sit on the same node, that node absorbs both Pods' requests. If each Pod is on a separate node, each node absorbs one Pod's requests. Never subtract the entire Deployment's requests from **each individual node**; allocate according to actual node placement.

### Step 5 — Inspect Capacity, Allocatable, and Allocated Requests

If permitted to read Nodes:

~~~bash
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CPU:.status.capacity.cpu,ALLOC_CPU:.status.allocatable.cpu,MEM:.status.capacity.memory,ALLOC_MEM:.status.allocatable.memory
kubectl describe node <node-name>
~~~

In **kubectl describe node <node-name>**, inspect the **Allocated resources** section. It summarizes total **Requests** and **Limits** counted on the node along with percentages. This is **not live CPU/memory usage**.

Build a small table from real output:

| Field to record | Meaning |
| --- | --- |
| CPU Allocatable | Node CPU budget for Pods |
| Memory Allocatable | Node memory budget for Pods |
| Allocated CPU requests | Sum of CPU requests of placed Pods |
| Allocated memory requests | Sum of memory requests of placed Pods |
| CPU requested headroom | Allocatable CPU minus allocated CPU requests |
| Memory requested headroom | Allocatable memory minus allocated memory requests |

Numbers may shift while you inspect because other workloads are scheduling or terminating concurrently; the calculation is an **approximate snapshot of current state**, not an exclusive lock.

### Step 6 — Compare With Measured Usage

If the cluster runs metrics-server:

~~~bash
kubectl top nodes
kubectl -n compute-lab top pods --containers
~~~

Compare the numbers:

- **Requests** from YAML/Pod spec.
- **Limits** from YAML/Pod spec.
- **Usage** from `kubectl top`.
- **Allocatable** and total allocated requests from the Node.

Do not be surprised if sleeper's CPU usage is near **0m** while its request stays **50m per Pod**. The scheduler still reserves the request. For memory, interpret usage according to the metric's definition rather than inferring exact free RAM from one `top` reading.

If the metrics API is absent, record **usage unverified** rather than substituting **Allocated resources** for usage.

### Step 7 — Illustrate Insufficient Resources by Reasoning, Without Creating Real Pressure

**Do not create a Pod requesting dozens of GiB just to force the cluster Pending** during the lab. Instead, use real Node Allocatable/Allocated data or the conceptual example in Sections 5–7 to evaluate a candidate Pod:

~~~yaml
resources:
  requests:
    cpu: "2"
    memory: 4Gi
~~~

This snippet is **for paper calculation only**, not a Pod manifest to apply. For each node, ask:

~~~text
CPU headroom by requests >= 2000m ?
Memory headroom by requests >= 4Gi ?
Do taints/affinity/volumes/pod count permit it ?
~~~

If any necessary condition fails, the scheduler cannot place the Pod on that node. Server dry-run **does not run the scheduler** and cannot prove a Pod will fit on a node.

### Step 8 — Clean Up the Lab

~~~bash
kubectl -n compute-lab delete deployment compute-demo --ignore-not-found
~~~

Delete namespace **compute-lab** only if you created it yourself and verified it holds no other users' resources.

## 16. Diagnostic Workflow: "Node Looks Free Yet Pod Is Still Pending"

### 16.1. First, Read Pod Events

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

An Event might report:

~~~text
0/3 nodes are available: 2 Insufficient cpu, 1 Insufficient memory.
~~~

This is an illustrative message. The scheduler evaluated Pod requests against node resources; inspect exactly what the Pod wants and what each node has.

### 16.2. Inspect Actual Pod Requests and Limits

~~~bash
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production get deployment <deployment-name> -o yaml
~~~

Inspect:

- Every container, init container, and sidecar.
- Post-admission resource requests/limits.
- Pod overhead/RuntimeClass if present.
- Pod-level requests if the cluster uses that feature.
- Namespace LimitRange and ResourceQuota.
- NodeSelector/affinity, tolerations, and PVC topology.

Never inspect only the container named **app** while overlooking an init container requesting 4 CPUs.

### 16.3. Inspect Node Allocatable and Allocated Resources

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
~~~

If a Pod requests 2 CPU cores while every eligible node has only 1 core of requested headroom, options include:

- Right-sizing requests based on measurements and SLOs, **if requests are genuinely oversized**.
- Scaling out the node pool with suitable capacity.
- Adjusting placement/anti-affinity if it overly narrows candidate nodes.
- Reducing workload or cleaning up unneeded Pods **following change control**.
- Splitting an oversized task into smaller pieces when architecture allows.

**Do not drop requests to near-zero merely so the Pod schedules and later OOMs/evicts.** Aim to balance utilization and stability.

### 16.4. Compare Usage and SLOs Together

~~~bash
kubectl top nodes
kubectl -n production top pods --containers
~~~

If metrics are available, compare historical usage against requests/limits. An overly tight CPU limit causing throttling may require a higher limit or revised resource profile; a memory request far below steady-state consumption can overcommit node memory and trigger evictions under peak load.

Never optimize resources for peak season from a one-minute snapshot.

## 17. Symptom Comparison Table

| Symptom | Do not jump to this conclusion | Check properly |
| --- | --- | --- |
| Node CPU usage low yet Pod Pending | Scheduler is broken | Committed CPU requests, effective Pod request, constraints |
| Cluster total requests have room yet Pod Pending | Just sum total cluster capacity | Headroom on **each individual node**, fragmentation |
| CPU usage near limit, high latency | Request too low is the sole cause | CPU throttling, CPU limit, load, SLO |
| Memory usage exceeds request | Certain immediate OOM | Memory limit, node pressure, QoS, headroom |
| Container OOMKilled | Scheduler misread CPU request | Memory limit, heap/working set, Events |
| Pod Evicted due to memory pressure | Container definitely exceeded its memory limit | Node pressure, requests/usage, eviction reason |
| Namespace has remaining quota yet Pod Pending | Nodes definitely have capacity | Node allocatable/requests and scheduling constraints |
| Nodes free yet API rejects Pod | Scheduler issue | ResourceQuota, LimitRange, admission, RBAC |
| Pod Running yet CPU HPA not scaling | CPU usage must be too low | CPU requests/metrics, HPA conditions and target |
| Cluster autoscaler does not add nodes at 90% top | Autoscaler is broken | Are there eligible unschedulable Pods, node groups, and policies? |
| Scaling Deployment causes Pending Pods | Bad image in Deployment rollout | Replica requests, node budget, quota, affinity |
| DaemonSet rollout leaves many Pods Pending | Only Deployments consume load | Node agent overhead, requests/limits, maxUnavailable |
| kubectl top returns no data | Nodes are using zero CPU | Metrics API/metrics-server and monitoring pipeline |
| Node Allocatable lower than Capacity | OS is currently consuming that exact delta | Kubelet reservations/eviction budget |
| CPU limit larger than request | Scheduler reserves full limit | Scheduler checks requests (and other constraints) |

## 18. Safe Requests/Limits Sizing Rules

### 18.1. Sizing CPU

1. Measure CPU usage under representative traffic and startup phases.
2. Check CPU throttling and latency when limits apply.
3. Set requests reflecting resources needed to preserve SLOs under contention.
4. Weigh CPU limits against tenant/noisy-neighbor policies; do not set them overly tight solely because average usage is low.
5. Check the **usage/request** ratio when designing HPA; utilization targets depend on requests.

### 18.2. Sizing Memory

1. Measure working set and peaks over time, not just idle snapshots.
2. Account for heap, off-heap, caches, runtime overhead, native libraries, and worker concurrency.
3. Set requests high enough to reflect needed memory and avoid overpacking.
4. Set limits with adequate headroom, verifying no OOM under spikes and GC/warmup.
5. Monitor node pressure, evictions, and multi-Pod concurrent memory spikes.

### 18.3. Evaluate Before Scaling Replicas

Suppose a Deployment has Pods each requesting **500m CPU + 512Mi memory**, currently running 4 Pods and planning to scale to 8 Pods. The 4 new Pods alone add:

~~~text
CPU: 4 x 500m = 2000m (2 CPU)
Memory: 4 x 512Mi = 2048Mi (2Gi)
~~~

However, the scheduler must **place each Pod individually** onto eligible nodes. Cluster-wide requested headroom of 2 CPU + 2Gi does not prove scale-out will succeed if resources are fragmented or candidate nodes are narrowed by affinity/taints.

If the Deployment uses **RollingUpdate maxSurge**, updating an image while scaling can create temporary extra Pods; budget capacity for the **transition state**, not only steady state.

### 18.4. Do Not Optimize by Stripping Requests Down

Overly high requests cause underutilization and Pending Pods; overly low requests let the scheduler overpack nodes, raising resource contention/eviction risk. A sound strategy optimizes around **SLOs, historical usage, spikes, reliability, and cost**, rather than setting requests to zero or the lowest value ever seen.

## 19. Pre-Deployment Checklist

1. Are **CPU/memory units** correct? Any confusion between **m** and **Mi**?
2. Are **requests and limits** declared on all appropriate containers?
3. Do init containers, restartable sidecars, Pod overhead, or Pod-level resources affect the effective request?
4. Why do Node **Capacity and Allocatable** differ (which reservations apply)?
5. Are **DaemonSet/system agent** requests counted in the node budget?
6. Have you checked **per-node** requested headroom, not just cluster totals?
7. Do `nodeSelector`/affinity/taints/volume/topology narrow eligible nodes?
8. Do namespace `ResourceQuota` and `LimitRange` default or cap requests/limits?
9. Do you have usage metrics for representative traffic, peaks, throttling, and OOM history?
10. Could CPU limits harm latency/throughput even when nodes have idle CPU?
11. Are memory requests far below steady-state usage, elevating node pressure risk?
12. Does HPA have accurate CPU requests and metrics to compute utilization?
13. Can the cluster autoscaler/node groups supply the node type the Pod requires?
14. During rolling updates, does `maxSurge` need extra capacity?
15. If metrics-server is unavailable, do you have other metrics sources rather than only declared specs?
16. Have you run **server dry-run**, verified context/namespace, and checked Pod Events before production changes?
17. Are dashboards/alerts in place for **Pending/Unschedulable, throttling, OOMKilled, eviction**?
18. Have changes been committed to the desired-state source via GitOps/Helm rather than patched only manually on the cluster?

## 20. Common Confusions

| Confusion | Correct understanding |
| --- | --- |
| "Node CPU usage 30% means 70% is free for the scheduler to allocate" | Placement evaluates committed requests and constraints |
| "Capacity equals Allocatable" | Nodes keep system reservations and other budgets |
| "Allocated resources in describe node is CPU usage" | It primarily lists requests/limits summed from Pod specs |
| "Request 500m means the container always holds 0.5 core" | Request is a scheduling/CPU-sharing input, not fixed usage |
| "Limit 500m makes the scheduler reserve 500m" | CPU scheduling primarily uses request; limit governs runtime |
| "Sum of CPU limits must be below Allocatable" | Kubernetes permits summed limits to exceed allocatable |
| "Memory usage above request means immediate OOM" | OOM relates to limits and memory conditions; pressure is separate |
| "OOMKilled means the scheduler rejected the Pod" | OOM is a runtime failure; Pending is scheduling |
| "CPU throttling works just like memory OOM" | CPU quota throttles CPU time; memory limits can kill processes |
| "Cluster-wide free CPU/memory guarantees the Pod will run" | An individual node must satisfy both and all other constraints |
| "kubectl top is the only source the scheduler reads" | Scheduler reads specs and scheduling state; `top` is observational metrics |
| "Counting only the main container is enough" | Init containers, sidecars, and Pod overhead can raise effective requests |
| "Namespace quota remaining means nodes have room" | ResourceQuota is distinct from Node Allocatable |
| "Omitting request means request is always 0" | Admission/defaulting can fill in requests |
| "HPA CPU utilization is usage/limit" | It is normally usage/request |
| "Raising replicas always increases running Pods" | New Pods may stay Pending due to requests/constraints |
| "Low CPU usage proves requests were oversized" | Account for peaks, SLOs, and resource contention |
| "Pod Ready means the node has no pressure" | App readiness differs from node resource pressure |

## 21. Self-Check Questions

1. Distinguish **Capacity**, **Allocatable**, **Requests**, **Limits**, and **Usage** in Kubernetes.
2. Why can a Pod requesting **1200m CPU** remain Pending even though the node is using only **2700m** out of **7500m Allocatable**?
3. A node has **14Gi** Allocatable and **10Gi** total requests. What is the theoretical requested headroom? Does that guarantee a new Pod will run?
4. Why does combined free capacity across two nodes fail to prove a large Pod can schedule?
5. How many CPUs is **500m CPU**? How many Mi is **1Gi**? Why is **400m** memory error-prone?
6. How do CPU **request** and **limit** differ under CPU contention?
7. A container has memory request 128Mi, limit 256Mi, and usage 220Mi. What is true, and what cannot be concluded yet?
8. How does **`OOMKilled`** differ from **`Evicted`** and **`Pending: Insufficient memory`**?
9. With two app containers requesting 200m/256Mi and 100m/128Mi, what is the basic effective Pod request?
10. Adding a sequential init container requesting **700m CPU + 64Mi memory** changes the simple effective request to what?
11. Why must sidecars and Pod overhead be included when calculating effective requests?
12. Why do logging/metrics DaemonSets shrink node requested headroom without being fully subtracted in Capacity − Allocatable?
13. How do **ResourceQuota** and **LimitRange** differ from Node Allocatable?
14. HPA observes 80m CPU usage with a 100m request. Roughly what is utilization? If the limit is 500m, does the denominator change?
15. When **`kubectl top nodes`** shows low usage yet Pods stay Pending, which commands do you run in order?
16. Why inspect CPU throttling when measured CPU usage sits right at the limit?
17. Why might the cluster autoscaler add nodes during low usage, or refuse to scale during high usage?
18. A Deployment adds 4 Pods, each requesting 500m + 512Mi. How much request budget is added, and what should you check before scaling?
19. Does server dry-run verify a Pod will definitely schedule onto an eligible node? Why or why not?
20. Should requests be based on idle average usage or historical data/SLOs? Explain.

**Key Takeaways:** **Capacity** is total node resources, **Allocatable** is the budget for Pods, **Requests** are what the scheduler counts against that budget, **Limits** are runtime caps, and **Usage** is actual measured consumption. To explain a Pending Pod, start from **effective Pod requests + Node Allocatable − committed requests + scheduling constraints**. To explain a slow, OOMing, or evicted app, add **usage metrics, throttling, memory pressure, Pod conditions, and Events**. Never let one number stand in for all the others.
