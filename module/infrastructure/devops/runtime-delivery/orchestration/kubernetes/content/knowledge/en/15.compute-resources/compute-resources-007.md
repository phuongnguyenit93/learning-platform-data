# Overcommit, System Reservations, and Risk Levels

A Kubernetes node has 8 vCPUs and 32 GiB RAM. You deploy multiple Pods, each container declaring `cpu request: 100m` while allowed up to `cpu limit: 1` during traffic spikes. The scheduler accepts all the Pods because total **requests** fit within the limit, yet the node cannot deliver every container's full CPU limit at the same time. If containers also set **memory limits higher than memory requests**, simultaneous memory spikes can trigger `MemoryPressure`, evictions, or `OOMKilled`. Meanwhile, kubelet, container runtime, OS, and node agents still need resources to keep the cluster alive.

That is **overcommit**: the amount of resources workloads *could consume or demand at peak* exceeds physical capacity or the budget allocated to Pods. It improves utilization of idle capacity, while creating risk when workloads surge concurrently.

This lesson belongs to the **Compute Resources** chapter of the Kubernetes module: from Pods/Deployments and the scheduler to DaemonSets, autoscaling, monitoring, and troubleshooting workloads per desired state. After this lesson, you will be able to:

- Distinguish `Node.status.capacity`, `Node.status.allocatable`, requests, limits, and actual usage.
- Explain `kubeReserved`, `systemReserved`, `evictionHard`, and node-system resource overhead.
- Compute and accurately interpret CPU/memory overcommit ratios and headroom planning.
- Distinguish CPU throttling/contention, memory OOM, node-pressure eviction, and scheduler `FailedScheduling`.
- Understand `Guaranteed`, `Burstable`, and `BestEffort` QoS along with priority/preemption effects.
- Combine requests from DaemonSets, init containers, Pod overhead, ephemeral storage, quotas, and autoscaling.
- Practice inspecting cluster resources and testing an unschedulable Pod **without generating load that exhausts resources**.

> **Core mindset:** the scheduler primarily checks **requests** when placing Pods; stable runtime operation depends on **limits, concurrent usage, Linux/kernel, kubelet, system resources, and app characteristics**. Successfully scheduling Pods does not mean all containers can hit their limits simultaneously.

## 1. Four Resource Layers to Keep Separate

~~~mermaid
flowchart TD
    HW["Node capacity"] --> RES["System reservations and eviction thresholds"]
    RES --> ALLOC["Node Allocatable"]
    ALLOC --> REQ["Scheduler checks Pod requests"]
    REQ --> BIND["Pod bound to node"]
    BIND --> RUN["Kubelet and runtime run containers"]
    RUN --> USAGE["Actual CPU/memory usage"]
    RUN --> LIMIT["CPU quota / memory limit if configured"]
    USAGE --> RISK["CPU contention / OOM / node eviction"]
~~~

| Concept | Field or source | Meaning | Must not be mistaken for |
| --- | --- | --- | --- |
| Capacity | `Node.status.capacity` | Total resource capacity reported by the node to Kubernetes | Entire portion available for Pods |
| Allocatable | `Node.status.allocatable` | Pod scheduling budget after relevant reservations | Real-time free memory |
| Request | `containers[].resources.requests` | Input for scheduling and certain resource-allocation rules | Upper cap on CPU/memory a process uses |
| Limit | `containers[].resources.limits` | Usage ceiling enforced by the system per resource | Total guaranteed resources present on the node |
| Usage | Node/container metrics | Resources actively consumed over time | Peak demand across every hour/week |
| System reservation | Kubelet/node configuration | Budget reserved for kubelet, runtime, OS, daemons | An automatic hard isolation barrier around every system process |

### 1.1. CPU and Memory Are Not the Same

`cpu: 1` is one CPU unit, typically equivalent to one logical core/vCPU as reported by Kubernetes; `cpu: 500m` is half a CPU, `100m` is 0.1 CPU. CPU can be time-sliced: when multiple containers need CPU concurrently, processes share CPU cycles and may experience throttling.

Memory uses `Mi` and `Gi` (binary); `1Gi = 1024Mi`. `M`/`G` denote decimal units and are not strictly equal to `Mi`/`Gi`. In particular, **`memory: 400m` is not 400 MiB**: the `m` suffix is a milli-unit, an error-prone misconfiguration.

Memory must accommodate active working sets concurrently; when processes hold more data than physical RAM allows, the node must reclaim memory, swap if supported, or hit OOM/eviction. Therefore, you cannot copy CPU overcommit ratios blindly onto memory without measuring peaks.

## 2. How Do Requests and Limits Govern Scheduling and Execution?

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-resource-demo
spec:
  containers:
    - name: web
      image: docker.io/library/nginx:stable-alpine
      resources:
        requests:
          cpu: "200m"
          memory: "128Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
~~~

In this manifest:

1. The scheduler typically counts **200m CPU and 128Mi memory** toward the node's request budget.
2. The container can consume more CPU than its request when spare CPU exists, though `cpu limit: 1` is typically enforced via CPU quota/cgroups.
3. Memory can grow past the 128Mi request; exceeding the 512Mi limit can trigger a container OOM kill.
4. With 10 identical Pods, total requests equal **2 CPUs and 1.25Gi memory**, whereas total limits equal **10 CPUs and 5Gi**. The scheduler **does not verify 10 CPUs/5Gi are free** before placing them.

### 2.1. A Request Is Not RAM "Hard-Locked" for a Process

A request is a scheduling reservation and an important input to cgroups/eviction, yet **it does not mean each Pod receives an isolated physical slice of RAM exclusively**. A node can still run short of memory if Pods simultaneously consume above their requests or host daemons exceed their reservations.

### 2.2. A Limit Is Not Pre-Reserved Capacity

~~~text
Node Allocatable CPU:   4 CPU
Total Pod CPU requests: 3 CPU
Total Pod CPU limits:  12 CPU

The scheduler can admit Pods based on requests.
Yet if all Pods demand 12 CPUs simultaneously, the node does not become a 12-CPU machine.
~~~

The same holds for memory: summed memory limits exceeding allocatable **cause no immediate error** while usage stays low, yet create risk during concurrent peaks.

### 2.3. Default Request Trap

If you declare `limits.cpu` or `limits.memory` while omitting the matching `requests`, Kubernetes can default **request equal to limit** if no admission mechanism already injected a request. A namespace `LimitRange` can also inject `defaultRequest` and `default`.

Consequently, never conclude a container declaring only `limits.cpu: 2` has a CPU request of 0. Inspect the post-admission PodSpec:

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.resources.requests.cpu}{"\t"}{.resources.limits.cpu}{"\t"}{.resources.requests.memory}{"\t"}{.resources.limits.memory}{"\n"}{end}'
~~~

## 3. Node Capacity, Node Allocatable, and Reserved Resources

Nodes need CPU, RAM, and storage for kubelet, runtime, OS daemons, CNI/CSI, log collection, and routine churn during image pulls or workload turnover. Kubernetes separates **capacity** from **allocatable** to avoid scheduling Pods across 100% of physical hardware.

| Reservation | Purpose | Common pitfall |
| --- | --- | --- |
| **kubeReserved** | Reserved for node-level Kubernetes components like kubelet and container runtime | Must scale with node size, Pod density, and node agent load |
| **systemReserved** | Reserved for OS/system daemons outside Pods | Insufficient reserve can starve kubelet or make the node unresponsive |
| **evictionHard** | Thresholds triggering kubelet pressure handling and eviction | Hard memory eviction reserve can reduce computed allocatable |
| **DaemonSet Pods** | CNI, logging, metrics, CSI node agents running as Pods | Their requests consume Node Pod Allocatable through the scheduler |
| **Pod overhead** | Sandbox/runtime cost declared via RuntimeClass where supported | Increases effective Pod requests |

### 3.1. Illustrative Formula

\[
\text{Node Allocatable} \approx \text{Capacity}
 - \text{kubeReserved} - \text{systemReserved}
 - \text{eviction reservation (if applicable)}
\]

Example hypothetical node:

| Resource | CPU | Memory |
| --- | ---: | ---: |
| Capacity | 8 CPU | 32Gi |
| kubeReserved | 500m | 1Gi |
| systemReserved | 500m | 1Gi |
| Example hard eviction reserve | — | 512Mi |
| **Approximate Allocatable** | **7 CPU** | **29.5Gi** |

Memory: `32Gi − 1Gi − 1Gi − 0.5Gi = 29.5Gi`. This formula illustrates the concept; **actual `Node.status.allocatable` is what the scheduler reads**, and varies by configuration, version, and provider.

### 3.2. KubeletConfiguration Snippet, Not a Manifest to Apply

~~~yaml
# ILLUSTRATIVE ONLY; DO NOT apply directly to live nodes.
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
kubeReserved:
  cpu: "500m"
  memory: "1Gi"
  ephemeral-storage: "1Gi"
systemReserved:
  cpu: "500m"
  memory: "1Gi"
  ephemeral-storage: "1Gi"
evictionHard:
  memory.available: "512Mi"
  nodefs.available: "10%"
  imagefs.available: "15%"
~~~

Changing `evictionHard` interacts with kubelet defaults and merging behavior across versions. Never copy truncated snippets to production or manually alter kubelet config if managed platforms disallow it. **Reservations do not isolate every host process automatically**: enforcement also depends on `enforceNodeAllocatable` and kube/system cgroup configuration.

### 3.3. Reading Capacity/Allocatable From the Cluster

~~~bash
kubectl get nodes \
  -o custom-columns='NODE:.metadata.name,CPU_CAP:.status.capacity.cpu,CPU_ALLOC:.status.allocatable.cpu,MEM_CAP:.status.capacity.memory,MEM_ALLOC:.status.allocatable.memory'

kubectl describe node <NODE_NAME>
~~~

`kubectl describe node` shows **Capacity**, **Allocatable**, and **Allocated resources**. Allocated resources lists requests/limits summed across Pods counted on that node, **not real-time CPU/memory usage**.

If `Allocated resources` reports CPU requests at 70% of allocatable, never assume the remaining 30% CPU is always idle; workloads may consume more CPU than their requests. For memory, allocatable minus requests is likewise not free RAM.

### 3.4. Do Not Double-Count DaemonSets

Log agent or CNI Pods already specify requests and are counted by the scheduler inside the Pod budget. If you manually subtract DaemonSet requests from allocatable when building a spreadsheet **and** also use `Allocated resources`, you subtract them twice and miscalculate headroom. Add a separate buffer only when deliberately budgeting for usage exceeding requests, and document the math clearly.

## 4. Calculating CPU/Memory Overcommit With the Right Denominator

The phrase "overcommit ratio" can refer to several ratios. Always state clearly whether you are comparing **summed requests**, **summed limits**, or **usage** against **allocatable**.

\[
\text{CPU request ratio} =
\frac{\sum \text{Pod CPU requests}}{\text{Node CPU Allocatable}}
\]

\[
\text{CPU limit ratio} =
\frac{\sum \text{Pod CPU limits}}{\text{Node CPU Allocatable}}
\]

\[
\text{Memory request ratio} =
\frac{\sum \text{Pod memory requests}}{\text{Node memory Allocatable}}
\]

\[
\text{Memory limit ratio} =
\frac{\sum \text{Pod memory limits}}{\text{Node memory Allocatable}}
\]

**Important:** the summed limits ratio **cannot be treated as a finite upper bound** if any container omits a limit. Never silently treat a missing limit as 0. Effective Pod requests must also account for init containers, restartable sidecars, and Pod overhead when present.

### 4.1. Hand Calculation Example

Assume a node has `7 CPU` and `29.5Gi` allocatable:

| Metric | CPU | Memory |
| --- | ---: | ---: |
| Allocatable | 7 CPU | 29.5Gi |
| Sum of requests | 6 CPU | 25Gi |
| Sum of limits | 12 CPU | 40Gi |
| Requests / Allocatable | 85.7% | 84.7% |
| Limits / Allocatable | 171.4% | 135.6% |

What this tells us:

- Requests fit within the scheduler's budget, assuming affinity, taints, topology, ports, PVs, and quotas also pass.
- 12 CPUs of limits does not mean the node can supply 12 CPUs simultaneously; competing processes will wait or get throttled.
- 40Gi of memory limits exceeds the 29.5Gi budget; if many containers demand high memory simultaneously, OOM/eviction risk is high. However, **you cannot conclude the node will definitely OOM** solely because limits exceed allocatable; measure usage.
- An individual container can still be `OOMKilled` by **its own limit** even when the node has ample memory.

### 4.2. No Universal Overcommit Threshold Exists

Safe overcommit levels depend on workloads and SLOs:

- Do Pod CPU peaks coincide in time?
- Is memory working set steady, or does it spike during batches/GC/caching?
- Can node autoscalers provision resources fast enough when traffic climbs?
- Can surviving nodes absorb load if one node fails?
- Are workloads pinned to one zone/node or bound to local PVs?
- Could starving a system agent push the node `NotReady`?

Never adopt "2:1 CPU overcommit is always safe" or "1.2:1 memory is always dangerous" as a blanket policy. Observe P95/P99 metrics, correlated peaks, app profiles, and recovery margins.

## 5. CPU Overcommit: CPU Contention and CPU Throttling

### 5.1. Requests Influence CPU Sharing

Linux cgroups and the scheduler can use CPU requests to assign relative CPU shares when containers contend. When CPU is idle, a Pod requesting `250m` can consume more than its request unless blocked by a limit.

~~~yaml
resources:
  requests:
    cpu: "250m"
  limits:
    cpu: "2"
~~~

The `250m` request governs placement and relative CPU weighting, **not per-request latency guarantees**. When nodes saturate CPU, Pods contend and applications can slow down.

### 5.2. Limits Can Throttle Even When the Node Has Spare CPU

CPU limits are typically enforced via cgroup quota. If a container burns its quota within a period, it gets **throttled**; this can occur even when node-wide CPU is well below 100%.

Common consequences:

- Rising HTTP P99 latency and upstream timeouts.
- Background jobs holding locks longer.
- Slow readiness/liveness probes.
- Apps marked unhealthy when the bottleneck is CPU quota.

For latency-sensitive workloads, decide on CPU limits using throttling metrics, node contention, and SLOs. **Do not blindly drop limits in production** if your organization needs runaway-CPU protection or multi-tenant fairness.

| Signal | Interpretation | What to check |
| --- | --- | --- |
| Node CPU constantly near 100% | Contention among multiple CPU-hungry workloads | Per-node usage, requests, placement, scaling |
| Container slow while node CPU is not full | Possible throttling at the container CPU limit | Cgroup throttling metrics, limits, threads |
| Pod Pending while `kubectl top` shows low CPU | Insufficient scheduler request headroom | `FailedScheduling`, Allocatable, and committed requests |
| Pod slow without CPU shortage | Possible I/O, lock, GC, or downstream bottleneck | Traces, disk/network metrics, latency |

## 6. Memory Overcommit: OOM and Node-Pressure Eviction

### 6.1. Low Request, High Limit

~~~yaml
resources:
  requests:
    memory: "256Mi"
  limits:
    memory: "2Gi"
~~~

If 12 such Pods land on a node with 8Gi allocatable:

~~~text
Memory requests: 12 × 256Mi = 3Gi
Memory limits:   12 × 2Gi   = 24Gi
Allocatable:                   8Gi
~~~

The scheduler accepts them based on requests, yet the node cannot sustain 24Gi of concurrent working set. Risk spikes when Pods run batches, warm caches, reconnect, or retry together.

### 6.2. Container OOMKilled From Hitting Its Limit

When a container exceeds its memory limit under cgroup/kernel enforcement, the kernel can terminate the process. Kubernetes records `OOMKilled` in `containerStatuses[].state.terminated` or `lastState.terminated`, and kubelet may restart the container per `restartPolicy`.

Key takeaway: **container `OOMKilled` does not always mean node-wide `MemoryPressure`**. A container capped at 512Mi can OOM at 512Mi while the node has plenty of free RAM. Raising only **request** will not fix the failure if the limit remains too low for normal execution.

### 6.3. Node-Pressure Eviction Is a Separate Mechanism

Kubelet monitors node pressure thresholds (memory/disk/inodes, etc.). Once crossed, kubelet tries to reclaim resources and then evicts Pods per policy. Evicted Pods normally show phase `Failed` with reason `Evicted`; higher-level controllers can spawn replacement Pods.

~~~mermaid
flowchart TD
    MEM["Node-wide memory usage rises"] --> THRESH{"Crossed eviction threshold?"}
    THRESH -->|"Yes"| RECLAIM["Kubelet tries reclaiming resources"]
    RECLAIM --> EVICT["Evict Pods if pressure remains"]
    THRESH -->|"No, yet container exceeds limit"| OOM["Kernel may OOM-kill container"]
    EVICT --> REPLACE["Controller creates new Pod if needed"]
    OOM --> RESTART["Kubelet restarts container if policy requires"]
~~~

Generalized view: a container can OOM **whether or not the node hit an eviction threshold**; during sudden memory spikes, kernel OOM can strike before kubelet has time to evict. Eviction is a Pod-level kubelet decision, whereas OOM kill is a process/container-level kernel action.

### 6.4. Memory-Backed emptyDir

An `emptyDir` with `medium: Memory` stores temp files in RAM/tmpfs:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: 128Mi
~~~

Tmpfs usage can count toward container/Pod memory consumption. Writing large temp files can trigger OOM even when the process heap looks small. `sizeLimit` caps volume size, **not replacing the container's memory limit**. When diagnosing memory, include heap/RSS, page cache, tmpfs, shared memory, and helper processes.

## 7. QoS: Guaranteed, Burstable, BestEffort

Kubernetes determines Pod QoS from CPU/memory requests and limits per applicable rules.

| QoS | Typical configuration | What to remember |
| --- | --- | --- |
| **Guaranteed** | Every container sets CPU and memory requests **equal to limits**, declared completely | Favored under certain pressures, yet can still OOM if exceeding its own limit |
| **Burstable** | Has CPU or memory requests/limits without meeting Guaranteed criteria | Can burst past request up to limit; risk depends on usage and node pressure |
| **BestEffort** | No CPU/memory requests or limits per classification rules | Weakest resource protection under contention; exposed during pressure |

### 7.1. Examples

~~~yaml
# Guaranteed
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 100m
    memory: 64Mi
~~~

~~~yaml
# Burstable
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
~~~

~~~yaml
# BestEffort, when namespace has no admission defaults:
containers:
  - name: demo
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
~~~

`LimitRange` can inject requests/limits at admission, causing a Pod without declared resources in YAML to **no longer be BestEffort**. Always inspect `status.qosClass` and the API-stored PodSpec.

### 7.2. QoS Is Not Absolute

Guaranteed Pods **can still be `OOMKilled`** by their own limits; QoS cannot prevent node failures, disk errors, or app crashes. During node-pressure eviction, kubelet also evaluates **Pod priority**, usage above requests, and pressure type; never apply a rigid rule like "BestEffort is always evicted first, Guaranteed is never evicted."

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.qosClass}{"\n"}'
~~~

## 8. Effective Pod Requests, DaemonSets, and Easily Overlooked Overhead

### 8.1. App Containers, Init Containers, Sidecars

Pods often hold multiple containers. Effective requests for standard resources generally consider the **sum of app container requests**, the **maximum of sequential init container requests**, and separate rules for **restartable init sidecars**. Pod overhead from RuntimeClass can also be added.

Example **without restartable init sidecars**:

~~~text
App container A memory request:  256Mi
App container B memory request:  128Mi
Total app memory requests:       384Mi
Init container memory request:   512Mi
Effective memory request:        max(384Mi, 512Mi) = 512Mi
~~~

Do not sum `512Mi + 384Mi` when init finishes before app containers start, yet when restartable init sidecars or Pod overhead are present, use actual Pod semantics. Never sum `containers[].resources.requests` from one JSONPath and assume it represents total footprint for every Pod.

### 8.2. DaemonSets Consume Budget on Every Node

When adding nodes, matching DaemonSet Pods such as CNI, metrics, logging, and CSI usually run on the new nodes too. Example:

~~~text
Node Allocatable CPU:              2000m
CNI DaemonSet requests:             100m
Logging DaemonSet requests:         150m
Metrics DaemonSet requests:         100m
----------------------------------------
Requests left for other Pods:      1650m
~~~

This is request headroom math, **not live CPU usage**. If agents burst above requests, inspect metrics and add operational buffers.

### 8.3. Pod Overhead and RuntimeClass

Certain RuntimeClasses/sandboxes carry overhead for hypervisors or runtime isolation. Kubernetes can record `Pod.spec.overhead` from RuntimeClass configuration and count it in relevant requests. Ignoring overhead underestimates footprints at high Pod counts or with memory-heavy sandbox runtimes.

### 8.4. Ephemeral Storage and DiskPressure

Beyond CPU/memory, Pods write logs, writable layers, and `emptyDir` onto local disk:

~~~yaml
resources:
  requests:
    ephemeral-storage: "256Mi"
  limits:
    ephemeral-storage: "1Gi"
~~~

Local ephemeral storage has its own quotas and eviction mechanics. It is **not the same as stateful PVCs/PVs**. Image garbage collection, log rotation, inode exhaustion, and `DiskPressure` can evict Pods even when CPU/memory are healthy.

GPUs, extended resources, and HugePages follow separate scheduling rules; never apply simple CPU/memory overcommit patterns across every resource type.

## 9. Building an Overcommit Risk Matrix

| Scenario | Primary risk | Key indicators to watch |
| --- | --- | --- |
| Summed CPU limits exceed allocatable while peaks rarely overlap | CPU contention and latency when multiple Pods get busy simultaneously | CPU usage, throttling, P99 latency |
| CPU requests near 100% of allocatable | No headroom for rollouts, HPA scale-out, or node failover | Allocated requests, `FailedScheduling` |
| Memory limits exceed allocatable with correlated peaks | OOM, `MemoryPressure`, eviction | Working set, OOM events, node conditions |
| BestEffort apps competing with critical services | Secondary workloads dropped easily or trigger retry storms | QoS, priority, evictions, restarts |
| Inadequate kube/system reservations | Kubelet/runtime starved, node goes `NotReady` | Host daemon RSS/CPU, node health |
| Heavy DaemonSets with requests below real usage | Per-node agent overhead grows with cluster, starving apps | DaemonSet resource metrics, node saturation |
| Unbounded images/logs/`emptyDir` | `DiskPressure`, image GC, eviction | Filesystem and ephemeral-storage metrics |
| Loss of one node shifts Pods to remaining nodes | Scheduling capacity shortfall or memory peak surge | N-1 capacity, topology, Pending Pods |

Two workloads both showing a `4:1` memory limit/request ratio can behave completely differently in safety:

**API with bounded cache:** request `256Mi`, limit `1Gi`, staggered peaks across replicas; with solid data, manageable.  
**Batch ETL firing together at 02:00:** request `256Mi`, limit `1Gi`, every Pod climbs near `950Mi` simultaneously; highly correlated peaks easily trigger memory pressure.

Overcommit ratios are therefore **analytical inputs**, not universal safety thresholds across every node pool and application.

## 10. HPA, VPA, Cluster Autoscaler, and PriorityClass

### 10.1. HPA Relies on Requests as Denominator

CPU-utilization HPA typically compares usage against the **CPU request** of evaluated Pods/containers. Overly low requests inflate utilization percentages; Pods missing requests where required can leave utilization metrics incomplete.

HPA scales `Deployment.spec.replicas`, increasing total requests. If the node pool nears allocatable or namespace quota runs out, new Pods stay `Pending` even though HPA requested scaling.

### 10.2. Node Autoscaling Has Latency

Cluster Autoscaler/node provisioners can launch new nodes for unschedulable Pods, but provisioning, networking, CNI/CSI, DaemonSets, and node readiness take time. Cloud quotas, subnet IPs, instance stock, topology, or budgets can block provisioning. Rapid memory spikes can hit **before a new node becomes ready**, so critical workloads need pre-provisioned headroom.

### 10.3. VPA and Right-Sizing

Vertical Pod Autoscaler or historical-usage recommenders can help tune requests/limits. Whether updates apply in-place or via Pod replacement depends on version, feature gates, and configuration. Never rely on average memory alone: examine working set peaks, GC, batches, caches, and leaks.

### 10.4. Priority and Preemption Do Not Create Resources

`PriorityClass` communicates importance to the scheduler. Higher-priority Pods can preempt lower-priority Pods when policy permits; kubelet also factors priority into eviction decisions. However, priority **adds zero physical CPU/RAM** and will not fix application OOM bugs. Preemption disrupts and triggers retries in lower-priority workloads, so govern it through cluster policy.

### 10.5. PDBs Do Not Replace Node Capacity Reserves

`PodDisruptionBudget` constrains certain **voluntary evictions** via the Eviction API. It does not block node failures, kernel OOMs, or kubelet node-pressure evictions. High availability still depends on enough Ready replicas, topology spread, N-1 capacity, and failover testing.

## 11. ResourceQuota, LimitRange, and Guardrails

| Mechanism | Scope | Effect |
| --- | --- | --- |
| **ResourceQuota** | Namespace | Caps aggregate resource requests/limits and object counts per config |
| **LimitRange** | Namespace/admission | Sets defaults, min/max, and limit/request ratios for Pods/Containers/PVCs |
| **Node Allocatable** | Node | Pod scheduling budget on the node |
| **Admission policy** | Per cluster config | Enforces security, image provenance, resources, or org policies |

### 11.1. Example ResourceQuota

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: training-quota
  namespace: resource-risk-lab
spec:
  hard:
    pods: "10"
    requests.cpu: "1500m"
    requests.memory: "1Gi"
    limits.cpu: "3"
    limits.memory: "2Gi"
~~~

ResourceQuota **does not reserve 1.5 CPU/1Gi RAM on any node**. It caps aggregate objects created in the namespace. When request/limit quotas apply, new Pods omitting resource fields may be rejected unless admission injects defaults.

### 11.2. Example LimitRange

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-resources
  namespace: resource-risk-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      default:
        cpu: 500m
        memory: 128Mi
      min:
        cpu: 10m
        memory: 16Mi
      max:
        cpu: "2"
        memory: 1Gi
~~~

LimitRange operates at admission for new objects; it **does not retroactively modify already-running Pods**. After Pod creation, verify actual requests/limits because live values can diverge from source manifests.

Quotas curb runaway allocation across namespaces, yet **they are not real-time memory usage throttles**. Multiple namespaces can still share nodes; combine quotas with placement, node capacity, and monitoring.

## 12. Safe Lab: Observing QoS, Requests, and Scheduling

This lab creates only a few tiny containers plus one Pod with oversized requests **so the scheduler refuses placement**, without running CPU/RAM stress tools. You need a test cluster, `kubectl` permission to create namespaces/Pods/Deployments, and nodes able to pull BusyBox/Nginx images or mirrors.

### 12.1. Preflight and Node Allocatable

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns='NODE:.metadata.name,CPU:.status.allocatable.cpu,MEM:.status.allocatable.memory'
kubectl describe node <NODE_NAME>
~~~

Inspect `Capacity`, `Allocatable`, and `Allocated resources`. Note workload and DaemonSet requests/limits on the node.

If Metrics Server or a metrics API is present:

~~~bash
kubectl top nodes
kubectl top pods -A
~~~

`kubectl top` may fail if no metrics pipeline is installed. That is not proof the node consumes zero CPU/memory, and a single usage snapshot never replaces historical peak/P99 data.

### 12.2. Create Namespace and Manifest

~~~bash
kubectl create namespace resource-risk-lab
~~~

Save `resource-risk-demo.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-burstable
  namespace: resource-risk-lab
  labels:
    app: resource-risk-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: resource-risk-web
  template:
    metadata:
      labels:
        app: resource-risk-web
    spec:
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Pod
metadata:
  name: qos-guaranteed
  namespace: resource-risk-lab
  labels:
    app: qos-demo
spec:
  containers:
    - name: demo
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: qos-besteffort
  namespace: resource-risk-lab
  labels:
    app: qos-demo
spec:
  containers:
    - name: demo
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

Run:

~~~bash
kubectl apply -f resource-risk-demo.yaml
kubectl -n resource-risk-lab rollout status deployment/web-burstable --timeout=180s
kubectl -n resource-risk-lab get pods -o wide
~~~

Expected if no admission policy injects defaults or blocks BestEffort:

| Resource | Request/container | Limit/container | QoS |
| --- | --- | --- | --- |
| `web-burstable`, 2 Pods | 100m, 64Mi | 500m, 128Mi | Burstable |
| `qos-guaranteed` | 100m, 64Mi | 100m, 64Mi | Guaranteed |
| `qos-besteffort` | None | None | BestEffort |

If admission rejects BestEffort or defaults resources, **do not bypass policy**: record observed behavior and check cluster LimitRange/ResourceQuota/admission rules.

### 12.3. Inspect QoS and Stored Resources

~~~bash
kubectl -n resource-risk-lab get pods \
  -o custom-columns='NAME:.metadata.name,QOS:.status.qosClass,NODE:.spec.nodeName,CPU_REQ:.spec.containers[*].resources.requests.cpu,CPU_LIMIT:.spec.containers[*].resources.limits.cpu,MEM_REQ:.spec.containers[*].resources.requests.memory,MEM_LIMIT:.spec.containers[*].resources.limits.memory'

kubectl -n resource-risk-lab get pod qos-guaranteed -o yaml
kubectl -n resource-risk-lab get pod qos-besteffort -o yaml
~~~

Compare live PodSpecs against your source manifest. QoS depends on the post-admission resource spec, not solely the author's YAML intent.

### 12.4. Demonstrate Requests Govern Scheduling Without Generating Load

Save `unplaceable-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: unplaceable-demo
  namespace: resource-risk-lab
spec:
  containers:
    - name: placeholder
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "100000"
          memory: "1Ti"
~~~

~~~bash
kubectl apply -f unplaceable-demo.yaml
kubectl -n resource-risk-lab get pod unplaceable-demo -o wide
kubectl -n resource-risk-lab describe pod unplaceable-demo
~~~

Expect `unplaceable-demo` in `Pending` with Event `FailedScheduling` because no node satisfies those massive requests. **When a Pod stays unscheduled, no process runs and no CPU/RAM stress hits the node.** If quotas/admission apply, creation may be rejected upfront; that is **admission rejection**, not `FailedScheduling`.

~~~bash
kubectl -n resource-risk-lab delete pod unplaceable-demo
~~~

### 12.5. Sum Requests Across Lab Pods

Assuming admission did not alter resources:

~~~text
2 web-burstable × 100m CPU = 200m
1 qos-guaranteed × 100m      = 100m
1 qos-besteffort             = 0m request
-------------------------------------
Total CPU requests           = 300m

2 web-burstable × 64Mi       = 128Mi
1 qos-guaranteed × 64Mi      =  64Mi
1 qos-besteffort             = 0Mi request
-------------------------------------
Total memory requests        = 192Mi
~~~

**Declared** CPU limits equal `2 × 500m + 100m = 1100m`; declared memory limits equal `2 × 128Mi + 64Mi = 320Mi`. However, `qos-besteffort` **has no limits**, so you cannot treat total namespace CPU/memory ceilings as bounded by these sums. **Omitting requests/limits does not mean zero usage.**

### 12.6. Try Policies (Optional)

**Only after observing BestEffort QoS**, you may save the ResourceQuota and LimitRange from Section 11 as `training-quota.yaml` and `training-limit-range.yaml`, then run:

~~~bash
kubectl apply -f training-limit-range.yaml
kubectl apply -f training-quota.yaml
kubectl -n resource-risk-lab describe resourcequota training-quota
kubectl -n resource-risk-lab describe limitrange default-container-resources
~~~

Policies take effect via admission for **new Pods**, without altering already-running Pods. Lab namespace quotas may constrain subsequent Pods/rollouts; never apply example policies to production namespaces.

### 12.7. Clean Up the Lab

~~~bash
kubectl delete namespace resource-risk-lab
~~~

Run this only if the namespace was created solely for the lab and holds no data to preserve; deleting it wipes all namespaced resources inside.

## 13. Troubleshooting: Pinpointing the Type of Resource Shortage

~~~bash
kubectl get nodes -o wide
kubectl describe node <NODE_NAME>
kubectl get pods -A --field-selector spec.nodeName=<NODE_NAME> -o wide
kubectl get events -A --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get pod <POD_NAME> -o yaml
~~~

| Symptom | Check first | Evidence-based fix |
| --- | --- | --- |
| `FailedScheduling: Insufficient cpu` | Requests vs. allocatable, node constraints | Rightsize requests, add nodes/capacity, fix placement |
| `FailedScheduling: Insufficient memory` | Memory requests, init requests, Pod overhead | Rightsize/add capacity; do not confuse with container OOM |
| Rising CPU latency | Usage, CPU throttling, P99, dependency latency | Tune CPU requests/limits and capacity at the real bottleneck |
| `OOMKilled` | Memory limit, `lastState`, peak usage | Fix leaks/caches/GC, adjust limit and request if warranted |
| Pod `Evicted` | Node pressure, kubelet events, priority, QoS | Reduce node load and check eviction thresholds |
| `MemoryPressure=True` | Working set, system reservations, agent memory | Add headroom, trim workloads, size nodes appropriately |
| `DiskPressure=True` | Image caches, logs, ephemeral usage, inodes | Control storage/logs and GC per runbook |
| Unexpected QoS | Post-admission PodSpec, LimitRange | Fix defaults and templates instead of guessing from raw YAML |
| HPA scales yet Pods stay Pending | HPA requests, node capacity, quotas, topology | Add capacity or tune scaling/placement |
| RollingUpdate stalls | Surge capacity, resource requests, terminating Pods | Budget headroom for old/new Pods and shutdown |
| Node `NotReady` on traffic spike | Kubelet/runtime/OS resources, CNI, system OOM | Inspect node services and system reservations |

**Three cases you must keep distinct:**

1. **Pending/FailedScheduling:** the scheduler cannot find a node with request budget or matching constraints; lowering a **limit** while keeping requests unchanged rarely helps.
2. **OOMKilled:** the container ran and exceeded its memory limit/capacity; raising **request** while leaving the limit too low will not stop the crash.
3. **Evicted:** kubelet removed Pods under node pressure; inspect node state, system usage, QoS/priority, pressure type, and root workload growth.

~~~bash
# Current metrics if metrics API exists
kubectl top nodes
kubectl top pods -A --containers

# Previous instance logs after restart if retained
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --previous
~~~

`--previous` logs may be absent if the Pod was deleted/evicted or the runtime rotated them away. Rely on centralized metrics and logging for historical postmortems.

## 14. Safe Capacity Planning Runbook

### Step 1 — Classify Workloads

Separate high-SLO services, deferrable batch/ETL jobs, DaemonSet node agents, GPU/volume-topology workloads, and memory-intensive apps. Never mix every critical workload into one node pool merely because summed requests stay below allocatable.

### Step 2 — Measure Requests, Limits, and Usage Over Time

Collect per-node requests/allocatable, CPU usage and throttling, memory working sets, OOM/evictions, disk/inode pressure, system daemon usage, batch windows, and rollout churn. Focus on **concurrent peaks and P95/P99**, not averages or one-off `kubectl top` snapshots.

### Step 3 — Plan N-1 Capacity and Headroom

Suppose a three-node pool has `4 CPU, 12Gi` allocatable per node. Total allocatable is `12 CPU, 36Gi` before counting DaemonSet Pod requests. Losing one node leaves only **8 CPUs and 24Gi** across two nodes.

Total requests for workloads needing recovery must fit inside remaining capacity **and** satisfy affinity, topology, ports, volumes, and Pod anti-affinity. Otherwise, controllers retain desired replicas while replacement Pods sit Pending.

A buffer such as 10–30% is sometimes used as an initial baseline for evaluation, **not a built-in Kubernetes safety threshold**. Select headroom based on SLOs, node failure models, node provisioning latency, and load tests.

### Step 4 — Rightsize Requests and Limits

- CPU request: reflects reasonable contention weighting and scheduling capacity.
- CPU limit: balances tenant protection against throttling risk.
- Memory request: reflects realistic working set/peaks, not just average memory.
- Memory limit: leaves headroom for GC/caches/scratch while bounding runaway memory.
- Ephemeral storage: accounts for logs, writable layers, `emptyDir`, and image churn.

### Step 5 — Enforce Policies and Monitor

Combine LimitRange/ResourceQuota, dedicated node pools, affinity/taints, PriorityClass, autoscaling, kubelet reservations, metrics, and alerting. Account for Terminating Pods, DaemonSets, and RuntimeClass overhead.

### Step 6 — Run Controlled Chaos Drills in Test Clusters

Test scenarios safely in non-production: surge rollouts, HPA scale-outs, node drains via Eviction API, batch peaks, and network/storage degradation. Define blast radius and rollback steps. **Never provoke OOM, DiskPressure, or Pod evictions via stress tools on production clusters or shared nodes.**

### Step 7 — Verify Service Quality

A resource adjustment only succeeds if Pods stabilize, error rates/latency improve, OOM/evictions drop, and costs meet targets. Re-evaluate periodically as traffic, replica counts, or instance types evolve.

## 15. Self-Check Questions

**1. Node allocatable is 4 CPUs, total requests 3 CPUs, limits 12 CPUs. Can the scheduler accept another Pod?**  
Potentially yes if other conditions pass. The scheduler evaluates requests; 12 CPUs of limits do not turn the node into 12 physical CPUs.

**2. Do total memory limits exceeding allocatable immediately cause OOM?**  
No. Limits are not actual usage; risk materializes when concurrent memory demand exceeds physical RAM or a container breaches its own limit.

**3. Capacity 8 CPUs, kubeReserved 500m and systemReserved 500m, ignoring other factors. Approximate allocatable?**  
`8 − 0.5 − 0.5 = 7 CPUs`. Read `Node.status.allocatable` for the actual value.

**4. How does a new DaemonSet requesting 200m per node affect capacity?**  
It consumes 200m of Pod allocatable budget on every matching node, reducing request headroom for other workloads.

**5. Can a low CPU limit hurt latency even when the node has spare CPU?**  
Yes. Cgroup quotas can throttle an individual container even when node-wide CPU is underutilized.

**6. Memory request 256Mi, limit 1Gi, usage 900Mi—is that an API error?**  
No. Containers can exceed requests when memory is available, though this creates overcommit risk if multiple Pods spike together.

**7. Can a Guaranteed Pod be `OOMKilled`?**  
Yes. Guaranteed does not exempt a container from its own memory limit.

**8. How does `FailedScheduling` for `Insufficient memory` differ from `OOMKilled`?**  
The first occurs when the scheduler cannot place a Pod due to requests; the second occurs after the container runs.

**9. Why is `kubectl top nodes` insufficient to prove overcommit is safe?**  
It shows only instantaneous usage—missing historical peaks, throttling, workload correlation, N-1 headroom, and unscheduled Pods.

**10. If you declare only a CPU limit and omit CPU request, is the request guaranteed to be 0?**  
No. Kubernetes/admission may default request equal to limit or apply a LimitRange; check the live PodSpec.

**11. Can HPA create Pending Pods?**  
Yes. HPA increases desired replicas, yet nodes may run out of allocatable space, quotas may block, or node autoscaling may lag.

**12. Does ResourceQuota `requests.memory: 10Gi` reserve 10Gi of physical RAM on a specific node?**  
No. It caps aggregate namespace requests rather than pinning physical RAM on any node.

**13. Under node pressure, is every BestEffort Pod guaranteed to be evicted before every Burstable Pod?**  
No absolute rule guarantees that. Priority, usage above requests, and pressure type also govern selection.

**14. Why can a memory-backed `emptyDir` cause a container to OOM even if its heap stays flat?**  
Tmpfs files consume memory and can be charged to the Pod/container memory cgroup.

**15. Why can losing one node cause outages even when prior cluster request ratios were under 100%?**  
Remaining capacity shrinks, topology rules can block re-placement, and surviving Pods may experience higher load/usage.

## 16. Reference Summary and Further Reading

| Need | Where or what to check |
| --- | --- |
| Node Capacity | `Node.status.capacity` |
| Node Allocatable | `Node.status.allocatable` |
| Resource request/limit | `spec.containers[].resources.requests/limits` |
| Effective Pod request | App/Init/Sidecar semantics and Pod overhead |
| System reservations | `kubeReserved` and `systemReserved` |
| Kubelet pressure thresholds | `evictionHard`, node conditions |
| Node-allocated requests/limits | `kubectl describe node` → Allocated resources |
| Current usage | `kubectl top nodes/pods` if metrics API exists |
| CPU throttling | Cgroup throttling metrics, P99 latency |
| Container OOM | `containerStatuses[].lastState.terminated.reason=OOMKilled` |
| Node-pressure eviction | Pod reason `Evicted`, node conditions, and Events |
| QoS class | `Pod.status.qosClass` |
| Defaults and quotas | `LimitRange`, `ResourceQuota` |
| Autoscaling | HPA/VPA and node autoscalers/provisioners |
| Failover planning | N-1 capacity, surge, DaemonSets, and topology |

Official Kubernetes documentation matching your cluster version:

- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests and limits.
- [Reserve Compute Resources for System Daemons](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/) — Node Allocatable and system reservations.
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — eviction thresholds, ranking, and node pressure.
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — Guaranteed, Burstable, BestEffort.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace-level resource budgets.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — defaults and per-container constraints.
- [Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/) — RuntimeClass overhead.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — CPU utilization and HPA.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — placement constraints.

**Conclusion:** Overcommit trades **higher resource utilization** against **risk under concurrent load surges**. Requests let the scheduler place Pods against Node Allocatable; limits bound runtime usage; `kubeReserved`/`systemReserved` and eviction thresholds protect node stability. CPU overcommit typically causes contention/throttling, whereas memory overcommit risks OOM or eviction. For Kubernetes to converge safely across rollouts, autoscaling, and failovers, include system overhead, DaemonSets, and Pod overhead, measure usage and peaks, keep adequate headroom, and validate with real SLOs.
