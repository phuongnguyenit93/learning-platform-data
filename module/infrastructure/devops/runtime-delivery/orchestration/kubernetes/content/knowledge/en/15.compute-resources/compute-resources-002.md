# CPU and Memory Units and Common Declaration Mistakes

## Lesson Objectives

In module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practice deploying, updating, monitoring, and troubleshooting cluster workloads according to **desired state** and **safe operations** principles.

Within the **Compute Resources** chapter, this lesson dives into a group of seemingly small mistakes that can leave Pods `Pending`, overly restrict CPU, trigger `OOMKilled`, or exhaust a namespace quota: **misdeclaring CPU and memory units**.

After this lesson, you will be able to:

1. Convert accurately between **CPU cores**, **millicores** (`m`), and decimal values.
2. Distinguish **decimal SI** memory units (`M`, `G`) from **binary SI** (`Mi`, `Gi`), and recognize why `m` in memory is dangerous.
3. Explain how `resources.requests` and `resources.limits` affect the **scheduler**, **kubelet**, **CPU throttling**, **OOM**, and **eviction** differently.
4. Spot YAML errors, case-sensitivity issues, precision limits, admission defaults, `LimitRange`, and `ResourceQuota` effects.
5. Write valid manifests, inspect resources accepted by the API, and use `kubectl` to investigate scheduling or memory issues.
6. Design a workflow to measure, set requests/limits, and tune resources from data instead of arbitrary copying.

> **Context:** Examples use modern Kubernetes and Bash-style `kubectl` commands. Quantity units follow consistent parsing rules, though actual resource enforcement depends on Linux/Windows, the container runtime, kubelet, CPU/memory policies, and cluster configuration. Commands that mutate workloads are only for the **lab** namespace and must not be applied arbitrarily to production.

## 1. Which Layers Do Compute Resources Pass Through?

When you declare CPU and memory in a Pod template, at least three layers must be examined separately:

1. **API server/admission** receives the manifest, validates the schema/Quantity values, and may inject defaults or reject it per policy.
2. **Scheduler** evaluates **requests** against node allocatable capacity (`Allocatable`), along with node affinity, taints, topology, volumes, and other constraints, to choose an eligible node.
3. **Kubelet + runtime** enforce resource limits and sharing mechanisms for containers on the node; the OS handles CPU scheduling and memory pressure.

```mermaid
flowchart TD
    A["Manifest\nresources.requests / resources.limits"] --> B["API server + admission\nQuantity, LimitRange, ResourceQuota"]
    B --> C["Accepted Pod spec"]
    C --> D["Scheduler\nrequests vs Node Allocatable"]
    D -->|"Fits"| E["Kubelet + container runtime\ncgroups / OS mechanisms"]
    D -->|"Does not fit"| F["Pod Pending\nFailedScheduling"]
    E --> G["Application runs\nCPU usage / memory usage"]
    G --> H["Throttling, OOM, or eviction\nif triggered"]
```

**Requests are not a measurement of usage**, and **limits do not mean the scheduler reserves that full amount**. You can encounter a Pod using less CPU than its requests, or a Pod using more memory than its requests without exceeding its limits.

A typical resource configuration:

```yaml
containers:
  - name: api
    image: nginx:1.27-alpine
    resources:
      requests:
        cpu: "250m"
        memory: "128Mi"
      limits:
        cpu: "500m"
        memory: "256Mi"
```

This is a **Pod spec snippet**, not a complete manifest. It states: the container asks the scheduler to budget **0.25 CPU and 128 MiB**, while runtime limits are **0.5 CPU and 256 MiB**.

## 2. CPU Units: Core, Millicore, and Decimal

In Kubernetes, CPU is measured in units based on a **CPU core**. One CPU unit corresponds to roughly one vCPU/logical core as advertised by the node; actual performance still depends on CPU model, virtualization, and system load.

**Key conversion rules:**

```text
1 CPU = 1 equivalent logical core = 1000m
0.5 CPU = 500m
0.25 CPU = 250m
0.1 CPU = 100m
0.001 CPU = 1m
2 CPU = 2000m
```

The letter `m` stands for **milli**, meaning 1/1000 of a unit. It is **not** an abbreviation for "megabyte", "million cores", or "percentage CPU usage".

| CPU declaration | CPU value | Can be read as |
| --- | ---: | --- |
| `cpu: "1"` | 1 | One equivalent CPU |
| `cpu: "1000m"` | 1 | One thousand millicores |
| `cpu: "500m"` | 0.5 | Half a CPU |
| `cpu: "0.5"` | 0.5 | Half a CPU |
| `cpu: "250m"` | 0.25 | A quarter of a CPU |
| `cpu: "100m"` | 0.1 | One-tenth of a CPU |
| `cpu: "10m"` | 0.01 | One-hundredth of a CPU |
| `cpu: "1m"` | 0.001 | One-thousandth of a CPU |

`cpu: "500m"` and `cpu: "0.5"` represent the exact same **requested amount**. Kubernetes may canonicalize Quantity formatting when read back from the API; do not rely on character-by-character string matching to check whether resources are equal.

### 2.1. A CPU Request Does Not Mean the Container Uses Exactly That Amount

If a container requests `100m`:

- The scheduler counts **0.1 CPU** toward the Pod's demand.
- When the node has spare CPU, the container may use **more than 0.1 CPU**, provided no limit or runtime condition restricts it.
- When multiple containers compete for CPU, requests influence relative weights/shares under kubelet/runtime mechanisms.
- A request **does not pin a dedicated physical CPU core** to the container.

If the container has `limit: 500m`, average CPU consumption is constrained by runtime quota/period enforcement when supported. Execution intervals may experience **throttling**, even if the node appears to have idle resources.

### 2.2. CPU Precision

Kubernetes does not accept CPU declarations with precision finer than **1 millicore** under CPU resource rules. Example:

```yaml
# Avoid: smaller than 1m, invalid CPU precision.
resources:
  requests:
    cpu: "0.5m"
```

For small apps, measure actual load and pick at least `1m` for the CPU request if cluster policy permits; in practice, overly tiny requests cause the scheduler to underestimate demand and worsen contention when many Pods share a node.

### 2.3. Do Not Confuse CPU Quantities With Percentages

`cpu: "100m"` is **0.1 CPU**, not "100% CPU" and not 10% **of the entire node regardless of core count**. On an 8-CPU node, 100m is still 0.1 equivalent CPU; its fraction of total Node Allocatable is smaller than on a 2-CPU node.

Specifically, `requests.cpu: "1"` does not mean one core is exclusively pinned. CPU Manager modes and QoS can grant exclusive CPUs to eligible containers under specialized configurations, but that is a **separate** mechanism, not the default from requesting 1 CPU.

## 3. Memory Units: Decimal SI and Binary SI

Unlike CPU, Kubernetes expresses **memory as byte counts**, supporting suffixes in both decimal SI and binary SI systems. Suffixes are **case-sensitive and sensitive to the letter `i`**.

### 3.1. Decimal SI

| Suffix | Value | Example |
| --- | --- | --- |
| No suffix | 1 byte | `memory: "1024"` is 1024 bytes |
| `k` | 1000 bytes | `memory: "100k"` is 100,000 bytes |
| `M` | 1,000,000 bytes | `memory: "128M"` is 128,000,000 bytes |
| `G` | 1,000,000,000 bytes | `memory: "1G"` is 1,000,000,000 bytes |
| `T` | 10¹² bytes | `memory: "1T"` is 1,000,000,000,000 bytes |

### 3.2. Binary SI

| Suffix | Value | Example |
| --- | --- | --- |
| `Ki` | 2¹⁰ = 1024 bytes | `memory: "1Ki"` is 1024 bytes |
| `Mi` | 2²⁰ = 1,048,576 bytes | `memory: "128Mi"` is 134,217,728 bytes |
| `Gi` | 2³⁰ = 1,073,741,824 bytes | `memory: "1Gi"` is 1,073,741,824 bytes |
| `Ti` | 2⁴⁰ bytes | `memory: "1Ti"` is 1024 GiB |

Comparison:

```text
1G    = 1,000,000,000 bytes
1Gi   = 1,073,741,824 bytes
1Gi   = 1024Mi

128M  = 128,000,000 bytes
128Mi = 134,217,728 bytes

512Mi = 536,870,912 bytes
0.5Gi = 536,870,912 bytes
```

The difference between `G` and `Gi` may seem small for a single test workload, but across many Pods, tight sizing, and node pressure, cumulative discrepancies can trigger `OOMKilled` or `FailedScheduling`.

### 3.3. Classic Trap: Lowercase `m` in Memory

In Kubernetes Quantity syntax, `m` still means **milli**. Because memory is measured in bytes, writing:

```yaml
# SEMANTICALLY WRONG: 400m is not 400 MB or 400 MiB.
resources:
  requests:
    memory: "400m"
```

means **0.4 bytes**, not 400 MB. Kubernetes can accept this Quantity syntax and round/canonicalize it when interpreting the value, yielding something completely unrelated to real demand. This bug is more dangerous than a syntax error because you may believe you requested ample memory while the scheduler sees virtually zero.

Write what you actually intend:

```yaml
resources:
  requests:
    memory: "400Mi"  # 400 × 1,048,576 bytes
```

or:

```yaml
resources:
  requests:
    memory: "400M"   # 400 × 1,000,000 bytes
```

**Memory rule of thumb:** `m` fits **CPU millicores**; for typical memory sizes, use `Mi`, `Gi` or `M`, `G` consistently with your team's convention.

### 3.4. Case Sensitivity and Invalid Suffixes

These forms commonly cause errors:

| Declaration | Problem | Better form |
| --- | --- | --- |
| `memory: "256m"` | Only 0.256 bytes before Quantity rounding, not 256 MiB | `"256Mi"` |
| `memory: "1g"` | Lowercase `g` is not a valid Quantity suffix | `"1G"` or `"1Gi"` |
| `memory: "512MB"` | `MB` is not a Kubernetes Quantity suffix | `"512M"` or `"512Mi"` |
| `memory: "2GiB"` | `GiB` is not a Quantity suffix | `"2Gi"` |
| `memory: "1024M"` | Valid, but does not equal 1 GiB | `"1Gi"` or `"1024Mi"` if 1 GiB is desired |
| `cpu: "100M"` | `M` is 10⁶, not 100m; huge CPU request if parsed | `"100m"` |
| `cpu: "0.5m"` | Precision finer than 1m CPU | `"1m"` or choose an appropriate request |

Do not append `"B"` to Kubernetes resource units just because OS documentation writes MB/GB. The Kubernetes Quantity parser has its own syntax.

## 4. YAML, Quantity, and What the API Actually Accepts

### 4.1. Quote Quantity Values

Kubernetes Quantity accepts flexible formatting, yet across multi-layered YAML/JSON manifests and templates, **quoting values as strings** improves readability and prevents unexpected parser coercion:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Values such as `cpu: "0.5"`, `cpu: "1"`, or `memory: "1Gi"` express Quantity semantics clearly. Quoting **does not turn a value into a secret**; it simply keeps the manifest unambiguous.

Common structural mistakes:

```yaml
# Wrong placement: requests/limits must live under the container's resources.
containers:
  - name: api
    image: nginx:1.27-alpine
    requests:
      cpu: "100m"

# Correct structure:
containers:
  - name: api
    image: nginx:1.27-alpine
    resources:
      requests:
        cpu: "100m"
```

The YAML above is purely for structural comparison; **do not** place two `containers` keys in the same mapping and apply it. In a complete manifest, there is only one `containers` array under `spec.containers` of a Pod or `spec.template.spec.containers` of a Deployment.

### 4.2. Post-Admission Values Can Differ From Initial Values

When a namespace has a `LimitRange` or other admission policy, the API server can inject defaults. Consequently:

- A manifest omitting request/limit does not guarantee the final Pod has no request/limit.
- When a container declares a resource **limit** without a **request**, and admission **provides no default request**, Kubernetes can set **the request equal to that limit** for that resource.
- `LimitRange` defaulting rules can produce values different from what you expected by reading only the raw manifest.
- `ResourceQuota` or `LimitRange` can reject the object at creation time before the scheduler ever sees the Pod.

A surprising example:

```yaml
resources:
  limits:
    cpu: "2"
    memory: "2Gi"
```

In a namespace **without another admission default request**, the corresponding requests can become **2 CPUs and 2 GiB**. The Pod then requires a node with enough Allocatable capacity for that large request, even if the container normally consumes very little. **Do not rely on omitting `requests` as an automatic trick to "ask small, cap high."**

Inspect the **Pod accepted by admission**, not only the source manifest:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
```

### 4.3. Schema Validation and Server Dry-Run

Validate manifests in layers:

```bash
# Validate via the API server without persisting changes (requires appropriate permissions).
kubectl apply --dry-run=server -f resource-demo.yaml

# Inspect created objects and post-admission values.
kubectl get deployment resource-demo -n resource-lab -o yaml
kubectl get pods -n resource-lab -l app=resource-demo -o yaml
```

`--dry-run=server` catches schema errors, invalid Quantities, and certain admission rules, though it **does not** prove the Pod will schedule successfully or avoid OOM at runtime. If creation is rejected immediately, read the API message and fix the manifest; if the object is created yet the Pod stays `Pending`, check the scheduler.

## 5. Requests and Limits Solve Two Different Problems

### 5.1. Requests: Scheduler Evaluates Node Demand

`resources.requests.cpu` and `resources.requests.memory` are the demand inputs used in scheduling. The scheduler evaluates total Pod requests (following Kubernetes rules for containers, init containers, sidecars, and Pod overhead if any) against **Node Allocatable**, not merely raw hardware capacity.

Suppose a node has:

```text
Capacity CPU:              4 CPU
Allocatable CPU:           3500m  (after system reservations)
Current total requests:    3200m
New Pod request:            500m
```

Total 3200m + 500m = 3700m exceeds Allocatable 3500m. The scheduler can reject placing the Pod on that node, **even when dashboards show current CPU usage at only 10%**. Instantaneous metrics reflect **usage**; the scheduler uses **requests** and constraints.

CPU and memory are evaluated independently: spare CPU with insufficient memory request still leaves a Pod `Pending`. Even with enough CPU/memory, a Pod can be blocked by PVC topology, taints, node affinity, quotas, or other factors.

### 5.2. Limits: Runtime Controls Consumption

| Resource | Primary role of request | Primary role of limit | Typical symptom |
| --- | --- | --- | --- |
| CPU | Scheduling and CPU sharing weight under contention | Enforces CPU time via quota/throttling when applied by runtime | Higher latency, CPU throttling |
| Memory | Scheduling, and part of commitment/eviction signals | Enforces memory consumption limit at runtime | Container may be `OOMKilled` |

A **CPU limit** does not mean a Pod gets `OOMKilled` for high CPU. When exceeding its CPU budget, a container is normally restricted in execution time (**throttled**) rather than killed for CPU.

A **memory limit** does not behave like CPU throttling. When a container consumes memory past its enforced limit and memory cannot be reclaimed, the kernel/runtime may terminate the process; Kubernetes typically reports `reason: OOMKilled` for that container. Node-wide memory exhaustion can additionally trigger **eviction**, a separate mechanism from container memory-limit OOM.

### 5.3. Requests/Limits Are Not Absolute Performance Guarantees

Declaring:

```yaml
requests:
  cpu: "500m"
  memory: "256Mi"
limits:
  cpu: "1"
  memory: "512Mi"
```

neither proves the app always receives 500m CPU under every node failure scenario, nor guarantees 512 MiB is enough for every spike. Requests help the scheduler allocate, and limits protect the node and neighboring workloads via OS mechanisms, but you must still measure actual demand, traffic bursts, GC, page cache, runtime overhead, and workload dependencies.

### 5.4. Requests Larger Than Limits Are Typically Rejected

A self-contradictory configuration:

```yaml
resources:
  requests:
    cpu: "1000m"
    memory: "512Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

CPU request is 1 CPU while limit is only 0.5 CPU; memory request is 512 MiB while limit is 256 MiB. When a limit is specified for a resource, Kubernetes rejects requests larger than the corresponding limit. Adjust requests or limits to reflect real needs; **do not blindly delete requests just to pass validation**.

## 6. CPU Throttling, OOMKilled, and Evicted

These three symptoms appear frequently with resource misconfigurations, but their causes and fixes differ.

### 6.1. CPU Throttling: Slow Application Without Container Death

Suppose an API needs 1 CPU during peak load but sets:

```yaml
resources:
  requests:
    cpu: "100m"
  limits:
    cpu: "200m"
```

The container can be throttled down to the equivalent of 0.2 CPU even when the node has idle CPU. Response latency rises, timeouts happen, or GC stalls. CPU throttling does not necessarily generate warning Kubernetes Events in `kubectl describe pod`.

Investigation steps:

- Measure CPU usage and CPU throttling metrics (e.g., via configured cgroup/Prometheus metrics).
- Compare request/limit against p95/p99 latency and concurrency.
- Verify whether the app is actually CPU-bound or waiting on I/O, network, or locks.
- Consider raising the CPU limit or adopting a **no CPU limit** policy where consistent with organizational resource standards and capacity; keep reasonable requests.

Do not conclude "CPU is at 200m so the app only needs 200m" when the limit itself is **preventing the app from using more CPU**.

### 6.2. OOMKilled: Excessive Memory Usage

If a container is capped at `memory: "128Mi"` while peak heap, stack, and page cache require more, it can be OOM killed. Inspect:

```bash
kubectl describe pod POD_NAME -n NAMESPACE

kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.lastState.terminated.reason}{"\t"}{.restartCount}{"\n"}{end}'

kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --previous
```

`--previous` only works when the runtime still retains logs from the previous container run. If the Pod was replaced or deleted, use centralized logging to investigate.

Remediation may involve fixing a memory leak, trimming caches, tuning heap to match cgroup limits, bounding batch sizes, or raising the memory limit based on measurements. Do not raise limits indiscriminately since total node memory is finite.

### 6.3. Evicted: Node Under Resource Pressure

A Pod can be `Evicted` when the kubelet needs to reclaim resources under **node pressure** (memory, disk/ephemeral storage, or other eviction signals). An evicted Pod does not necessarily mean it exceeded its own memory limit.

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl describe node NODE_NAME
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Read the Pod's `Reason`/`Message`, the node's `MemoryPressure` and `DiskPressure` conditions, and workload request/usage status. QoS, usage relative to requests, Pod priority, and eviction policies affect eviction order; **no blanket statement that "Guaranteed will never be evicted"** holds true in every incident.

### 6.4. Memory-Backed Volumes Also Consume Memory

An `emptyDir` with `medium: Memory` uses RAM instead of regular temporary disk. Data stored in this volume can count toward cgroup memory usage; unbounded writes can trigger memory pressure/OOM even with a small process heap.

Example:

```yaml
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: "64Mi"
```

`sizeLimit` caps the volume size, but it does not replace container requests/limits or total memory monitoring. If an application needs large scratch space, design storage and `ephemeral-storage` appropriately rather than assuming temporary files are free.

## 7. QoS: BestEffort, Burstable, and Guaranteed

Kubernetes assigns **Quality of Service (QoS) classes** important for resource management and eviction behavior. Classification depends on container CPU and memory requests/limits under current rules.

| QoS class | Typical example | Operational meaning |
| --- | --- | --- |
| **BestEffort** | No CPU/memory requests or limits declared for relevant containers | No allocation guarantees requested; more exposed when resources run short |
| **Burstable** | Has CPU or memory request/limit, not meeting Guaranteed criteria | Bounded baseline demand; can burst above request up to limits when allowed |
| **Guaranteed** | Every required container specifies both CPU **and** memory requests and limits, with request equal to limit for both | Clear resource commitment; still subject to node failures and other limits |

Example of a standard container in a Guaranteed Pod:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

**Do not look at only one container to declare an entire Pod Guaranteed.** For multi-container Pods or Pods with init/sidecar containers, evaluate QoS rules across the **entire Pod** using post-admission values. Moreover, Guaranteed does not stop a Pod from OOMing if it exceeds its memory limit, nor does it guarantee immunity from every eviction cause.

Check actual QoS:

```bash
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.status.qosClass}{"\n"}'

kubectl describe pod POD_NAME -n NAMESPACE
```

### 7.1. Trap When Specifying Only Limits

In a namespace with no other default request, a container declaring only `limits.cpu=500m`, `limits.memory=256Mi` can have the API assign `requests` equal to those limits. Consequently, **QoS or scheduling differs from the assumption that "omitting requests keeps the Pod BestEffort."**

Always inspect the **admitted Pod** and verify `status.qosClass` when analyzing eviction.

## 8. Multiple Containers, Init Containers, and Pod Effective Requests

When a Pod has multiple containers, the scheduler does not read only the first container's requests.

### 8.1. Concurrent App Containers

Example within the same Pod:

| Container | CPU request | Memory request |
| --- | ---: | ---: |
| `application` | 200m | 128Mi |
| regular `log-sidecar` | 50m | 64Mi |
| **App container total** | **250m** | **192Mi** |

Both containers share the node and run concurrently, so the scheduler sums their requests accordingly. With three replicas of this Pod, total app container requests are **750m CPU and 576Mi memory**, before counting init containers or Pod overhead.

### 8.2. Init Containers and Native Sidecars Have No Single Simple Addition Formula

**Regular** init containers run sequentially before app containers start. For Pods with only regular init containers, part of the effective request is based on the **maximum** across the init containers compared against the **sum of app container requests**, rather than adding all init containers as if they ran simultaneously.

However, **native sidecars** in `initContainers` with `restartPolicy: Always` can remain running alongside subsequent init steps and app containers. Resource planning must account for that **overlapping execution**; do not treat a sidecar like a short-lived init container that exits and disappears.

Additionally, Kubernetes may account for **Pod overhead** or Pod-level resources depending on version and enabled features. When sizing accurately, consult the actual Pod spec and cluster version's resource rules rather than applying one simple addition rule everywhere.

### 8.3. CPU/Memory Differ From ephemeral-storage and Hugepages

`resources.requests`/`limits` can hold other resource types such as `ephemeral-storage` or hugepages. `ephemeral-storage` is local temporary storage capacity, using byte units similar to memory, yet it is **not RAM**.

Example:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
    ephemeral-storage: "256Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
    ephemeral-storage: "1Gi"
```

Do not confuse `memory: 512Mi` with disk capacity of a default `emptyDir`. `DiskPressure` or exceeding local ephemeral storage triggers separate eviction/monitoring mechanisms depending on the cluster, so monitor both disk and memory.

## 9. LimitRange and ResourceQuota: Namespace Policies

### 9.1. LimitRange Defines Defaults and Container Bounds

A namespace can have a `LimitRange` setting default requests/limits or min/max bounds:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: demo-container-limits
  namespace: resource-lab
spec:
  limits:
    - type: Container
      min:
        cpu: "25m"
        memory: "16Mi"
      max:
        cpu: "2"
        memory: "1Gi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "500m"
        memory: "256Mi"
```

This is an **illustrative manifest** and does not need to be applied to the lesson's lab namespace. When actually applied, new Pods may receive default requests/limits or be rejected at admission if out of bounds.

Inspect:

```bash
kubectl get limitrange -n resource-lab
kubectl describe limitrange demo-container-limits -n resource-lab
```

If a namespace already contains an organizational LimitRange, do not overwrite it just to test. Create a dedicated namespace and observe post-admission effects.

### 9.2. ResourceQuota Caps the Namespace Budget

Example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: example-compute-budget
  namespace: resource-lab
spec:
  hard:
    requests.cpu: "2"
    requests.memory: "2Gi"
    limits.cpu: "4"
    limits.memory: "4Gi"
    pods: "20"
```

ResourceQuota governs **aggregate namespace requests/limits**. It does not pin two CPU cores on a specific node for the namespace and does not guarantee "2 exclusive CPUs" across teams.

If total requests from new Pods exceed the quota, the API can reject Pod creation. Symptoms appear in ReplicaSet/Deployment Events as Pod creation errors due to `exceeded quota`, unlike an already-created Pod sitting `Pending` with `Insufficient cpu` in the scheduler.

Inspect:

```bash
kubectl get resourcequota -n resource-lab
kubectl describe resourcequota -n resource-lab
kubectl get events -n resource-lab \
  --sort-by=.metadata.creationTimestamp
```

### 9.3. Connection to HPA

When HPA uses **CPU utilization percentage**, utilization relates CPU usage **to CPU requests**, not to total node CPU or CPU limits. For example, 200m usage with a 100m request equals **200% utilization relative to request**, even if the CPU limit is 1 core.

If CPU requests are too small, HPA may see high utilization and scale aggressively; if requests are too large, utilization appears low. HPA also depends on metrics, tolerance, readiness, policies, and schedulable replica capacity.

Do not alter requests merely to "prettify" HPA percentages; determine actual demand and autoscaling objectives. If relevant containers lack CPU requests, certain HPA CPU utilization calculations may fail to operate as intended.

## 10. Hands-on: Declare and Verify CPU/Memory

This lab demonstrates a lightweight Deployment with two BusyBox Pods requiring no host privileges or sensitive data. The goal is distinguishing **declared resources**, **admitted resources**, and **observed usage**, without intentionally causing OOM or heavy CPU load on shared nodes.

### 10.1. Preparation

Run only on a lab cluster where you have permission to create namespaces/Deployments and nodes can run `busybox:1.36`:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get storageclass
kubectl create namespace resource-lab
```

`get storageclass` is solely to inspect the environment; this lab **does not need a PVC**. If `resource-lab` already exists and belongs to another group, **do not reuse or delete it**; pick a separate namespace and replace it consistently across manifests and commands.

### 10.2. Write a Manifest With Explicit Units

Create `resource-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: resource-demo
  namespace: resource-lab
  labels:
    app: resource-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: resource-demo
  template:
    metadata:
      labels:
        app: resource-demo
    spec:
      terminationGracePeriodSeconds: 15
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                echo "resource-demo heartbeat"
                sleep 30
              done
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
```

Each Pod has one container with:

- CPU request **100m = 0.1 CPU** and CPU limit **250m = 0.25 CPU**.
- Memory request **64Mi = 67,108,864 bytes** and limit **128Mi = 134,217,728 bytes**.
- Two replicas total **200m CPU request** and **128Mi memory request**, excluding overhead if any.

The manifest runs a `sleep` loop so actual CPU usage stays below the request. This is intentional, illustrating that requests do not measure how much CPU an app is actively consuming.

### 10.3. Validate Before Creating

```bash
kubectl apply --dry-run=server -f resource-demo.yaml
```

If rejected due to `LimitRange`, `ResourceQuota`, or schema errors, read the error and fix the root cause. Do not disable policies in a shared namespace just for a demo.

### 10.4. Apply the Manifest and Check Status

```bash
kubectl apply -f resource-demo.yaml

kubectl rollout status deployment/resource-demo \
  -n resource-lab --timeout=180s

kubectl get deployments,pods -n resource-lab -o wide
kubectl describe deployment resource-demo -n resource-lab
```

If a Pod stays `Pending`, check `kubectl describe pod` and Events before assuming a resource request error. Only once a Pod is created can the scheduler report `Insufficient cpu` or `Insufficient memory` for that Pod.

### 10.5. Inspect Values Accepted by Admission

List Pods:

```bash
kubectl get pods -n resource-lab -l app=resource-demo
```

Replace `POD_NAME` with a name from the output:

```bash
kubectl get pod POD_NAME -n resource-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{" CPU request="}{.resources.requests.cpu}{" CPU limit="}{.resources.limits.cpu}{" Memory request="}{.resources.requests.memory}{" Memory limit="}{.resources.limits.memory}{"\n"}{end}'

kubectl get pod POD_NAME -n resource-lab \
  -o jsonpath='{.status.qosClass}{"\n"}'

kubectl describe pod POD_NAME -n resource-lab
```

When admission does not modify the manifest, the Pod has different CPU/memory requests and limits, so QoS is typically **Burstable**. If cluster admission rules alter the configuration, trust the actual Pod spec rather than assuming the outcome.

### 10.6. Distinguish Usage From Requests/Limits

If Metrics Server or a compatible metrics pipeline is running:

```bash
kubectl top pods -n resource-lab --containers
kubectl top nodes
```

`kubectl top` output typically shows CPU in `m` and memory in `Mi` or appropriate units. These numbers are **usage at observation time**, not requests/limits. If you get `Metrics API not available`, you can still finish the lab: that indicates a missing metrics source, not automatically a Pod or resource error.

`kubectl top` does not directly expose all CPU throttling metrics or peak memory values. For production-grade right-sizing, use time-series monitoring and appropriate cgroup metrics.

### 10.7. Change Requests/Limits Deliberately

On this **lab** Deployment, try changing CPU request and limit:

```bash
kubectl set resources deployment/resource-demo \
  -n resource-lab -c worker \
  --requests=cpu=150m,memory=64Mi \
  --limits=cpu=400m,memory=128Mi

kubectl rollout status deployment/resource-demo \
  -n resource-lab --timeout=180s

kubectl get pods -n resource-lab -l app=resource-demo -o wide
```

Editing resources in the Deployment's **Pod template** triggers a new rollout; old Pods are replaced per controller strategy. Inspect resources on the new Pods, since updating a Deployment does not directly alter cgroups of existing Pods in this standard flow.

Observe the difference: the scheduler now uses a **150m CPU request** for each new Pod, while the new limit is **400m**. Do not use results from a lightweight lab to conclude these values fit production.

### 10.8. Clean Up the Lab

```bash
kubectl delete deployment resource-demo -n resource-lab

# Only delete the namespace if you created it yourself and no data needs to be kept.
kubectl delete namespace resource-lab
```

Do not delete shared namespaces. Deleting a namespace removes everyone else's namespaced resources inside it, including Secrets, PVCs, and workloads outside the lab.

## 11. Common Declaration Errors and Fixes

| Symptom / error | Typical cause | Remediation |
| --- | --- | --- |
| Pod `Pending` with `Insufficient cpu` | Total CPU requests exceed Node Allocatable | Check requests, allocatable, quotas, autoscaling; do not look only at CPU usage |
| Pod `Pending` with `Insufficient memory` | Memory requests exceed eligible node capacity | Reduce demand based on data, add capacity, check node constraints |
| Pod `OOMKilled` | Container exceeded memory limit or memory bug | Check lastState, logs, metrics; inspect heap/cache/memory-backed volumes |
| Pod `Evicted` | Node memory/disk pressure, kubelet eviction | Read Pod message, Node conditions, and usage |
| API rejects due to invalid quantity | Wrong suffix `GB`/`GiB`/`1g`, or CPU precision too small | Use `Mi`/`Gi` and valid millicores, test with server dry-run |
| Pod created but memory request abnormally tiny | Typed `400m` instead of `400Mi` or `400M` | Inspect YAML and Pod spec; fix unit |
| Unexpectedly huge CPU request | Typed `100M` instead of `100m` | Fix suffix casing |
| Container slow, restart count unchanged | Possible CPU throttling from low limit | Measure cgroup throttling, CPU usage, and latency |
| API rejects due to exceeded quota | Namespace ResourceQuota budget exhausted | Inspect ResourceQuota used/hard and controller Events |
| Pod spec has requests despite blank manifest | LimitRange defaults or request inferred from limit | Inspect post-admission Pod and LimitRange |
| Omitted requests yet Pod still cannot run | Request defaulted to a large limit | Set reasonable requests and check LimitRange |
| Pod Ready yet app times out | CPU limit/throttling, memory GC, network/DB issue | Use metrics and traces; readiness does not prove SLO |
| CPU metric shows `5m` despite `100m` request | Usage lower than request is normal | Do not "fix" requests from a single snapshot |
| HPA CPU utilization too high | CPU requests too small or workload genuinely CPU-starved | Compare usage/request and load test, do not guess |
| Sidecar makes Pod hard to schedule | Forgot to sum multi-container requests or native sidecar | Inspect full Pod and effective resource rules |
| Pod with `emptyDir.medium: Memory` causes RAM pressure | Files live in RAM and inflate container usage | Cap volume size, evaluate total memory/cgroup |

## 12. Layered Investigation Workflow

### Step 1 — Verify API/Admission First

```bash
kubectl config current-context
kubectl describe deployment DEPLOYMENT_NAME -n NAMESPACE
kubectl get limitrange,resourcequota -n NAMESPACE
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

If the controller reports failure to create Pods due to quota/LimitRange, the scheduler has no Pod to place yet. Fix the admission policy or resource sizing per permissions and process rather than restarting the kubelet unnecessarily.

### Step 2 — If the Pod Exists but Is Pending, Check the Scheduler

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get nodes -o wide
kubectl describe node NODE_NAME
```

Read `FailedScheduling`, CPU/memory Allocatable, total requests, node affinity, tolerations, taints, volume topology, and node status. **Insufficient CPU/memory** is one possibility, not the sole cause.

### Step 3 — If the Pod Runs but Is Slow or Crashing, Check Kubelet/Runtime

```bash
kubectl get pod POD_NAME -n NAMESPACE -o yaml
kubectl describe pod POD_NAME -n NAMESPACE
kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --tail=100
kubectl logs POD_NAME -n NAMESPACE -c CONTAINER_NAME --previous

# Use only when Metrics Server is available:
kubectl top pod POD_NAME -n NAMESPACE --containers
```

Distinguish:

- `OOMKilled`: check memory limits, peaks, leaks, heap, page cache, and memory-backed volumes.
- `Evicted`: check Pod events, node pressure, and eviction policy.
- Rising latency without restarts: check CPU throttling metrics, locks/I/O/network before raising limits.
- Pod `CrashLoopBackOff`: may stem from command/args, dependencies, probes, or app errors; do not default to assuming OOM.

### Step 4 — Verify After Changes

When editing requests/limits on a Deployment, the Pod template changes and the controller performs a rollout. Use:

```bash
kubectl rollout status deployment/DEPLOYMENT_NAME \
  -n NAMESPACE --timeout=180s
kubectl get pods -n NAMESPACE -l app=APP_LABEL -o wide
```

Evaluate results using CPU throttling, memory peaks, Pod Ready status, latency, error rate, and HPA behavior. Do not treat a successful `rollout status` as proof of proper right-sizing.

## 13. Evidence-Based Process for Choosing Requests and Limits

### 13.1. Capture a Baseline Before Setting Values

For a new workload:

1. Identify traffic/profile: idle, typical load, peak burst, batch, and request processing times.
2. Collect CPU usage over time, especially during real load; measure memory **working set**, peak, RSS, or runtime-appropriate indicators.
3. Correlate measurements with replica counts and autoscaling behavior.
4. Budget for bursts, GC, caches, log buffers, sidecars, and init containers.
5. Choose requests that reflect what the scheduler must allocate, rather than minimizing requests just to "pack more Pods."
6. Choose limits per node-protection policies and app behavior; weigh CPU throttling costs against memory OOM risks.
7. Load test, observe, iterate, and monitor post-deployment.

### 13.2. When to Consider Omitting a CPU Limit

Some systems prioritize avoiding excessive throttling on latency-sensitive workloads. Within cluster policy limits and well-managed node capacity, you may consider **setting appropriate CPU requests without a CPU limit**. Containers still contend for CPU when the node is busy; this is not a guaranteed unlimited CPU entitlement.

Conversely, multi-tenant environments needing to constrain CPU hogging by untrusted workloads may mandate CPU limits. There is no single universal answer; base decisions on policy, metrics, latency priorities, and isolation needs.

### 13.3. Memory Limits Must Account for Peaks and OOM Behavior

Runtime memory usage (e.g., JVM, Node.js, Python, Go) is never just a single "heap" variable:

- Heap, stack, native buffers, runtime metadata, JIT, thread stacks.
- Caches and page cache accounted under cgroup mechanisms.
- `emptyDir` data in memory, memory maps, large file processing.
- Sidecars in the same Pod with their own memory limits/usage.

Setting a memory limit too close to normal working set risks crashes under moderate load. Setting it too high on small nodes risks memory pressure for other Pods and the node. Measure peaks and apply an **evidence-based safety margin** instead of copying another service's CPU/memory limits.

### 13.4. Measure Post-Rollout and Sync Back to Source of Truth

If you change resources via `kubectl set resources` during an incident, sync those changes back to Git/Helm/GitOps manifests so reconcilers do not revert them. Update alerts for CPU throttling, OOM, Pending, quotas, and node pressure. Each right-sizing pass should define success criteria and a rollback path if latency/availability degrades.

## 14. Pre-Production Resource Manifest Checklist

- [ ] All CPU Quantities use consistent units such as `m` or core counts, without confusing `m` and `M`.
- [ ] All memory Quantities use `Mi`/`Gi` or `M`/`G` consistently; never use `m` when MB is intended.
- [ ] Invalid suffixes `MB`, `GB`, `GiB` are absent and casing is verified.
- [ ] CPU requests do not use precision finer than `1m`.
- [ ] `requests` sit cleanly under `resources.requests`, and `limits` under `resources.limits` of each container.
- [ ] Requests do not exceed corresponding limits; values comply with namespace LimitRange and ResourceQuota.
- [ ] **All containers**, init containers, native sidecars, and Pod overhead per cluster version are accounted for.
- [ ] Requests reflect representative scheduling data rather than instantaneous usage snapshots.
- [ ] CPU limits are evaluated against latency and isolation requirements, with throttling monitored.
- [ ] Memory limits cover peaks with headroom, with OOMKilled and eviction alerts configured.
- [ ] Node Allocatable, quotas, autoscaling, topology, and rollout surge headroom have been verified.
- [ ] Manifests passed server dry-run, and post-admission Pods were inspected for defaults/policies.
- [ ] HPA CPU utilization is tuned alongside requests, without confusing them with node CPU percentages.
- [ ] Dashboards/alerts cover CPU, memory, app latency/errors, OOM, Pending, and quotas.
- [ ] Correct kubeconfig context/namespace is verified and the source of truth will not overwrite changes.

## 15. Self-Check Questions

1. How much CPU is `cpu: "500m"`? Is it equal to `cpu: "0.5"`?
2. Is `cpu: "100m"` 10% of one CPU or 10% **of the entire node**?
3. Do `memory: "128M"` and `memory: "128Mi"` represent the same number of bytes?
4. Why is `memory: "400m"` an extremely dangerous bug even though the Quantity parser may accept it?
5. Is `memory: "1GB"` valid Kubernetes Quantity syntax?
6. How does `cpu: "100M"` differ from `cpu: "100m"`?
7. Why can a Pod with low CPU usage still sit `Pending` with `Insufficient cpu`?
8. Does an overly low CPU limit typically cause throttling or `OOMKilled`?
9. What is the difference between `OOMKilled` and `Evicted`?
10. When only `limits.memory` is set without a request, why might the scheduler treat the request as equal to the limit?
11. Why is reading the first container's resources insufficient to determine total resource requests for a multi-container Pod?
12. Are `Guaranteed` Pods completely immune to OOM or eviction?
13. Does HPA CPU utilization compare usage against the CPU request or the CPU limit?
14. Does `kubectl top` measure request, limit, or usage?
15. After modifying Deployment resources, what should you inspect once new Pods roll out?

**Hints:** (1) 0.5 CPU, equal; (2) 10% of one equivalent CPU; (3) no, `M` is decimal and `Mi` is binary; (4) `m` is milli of one byte, not MiB; (5) no, use `G` or `Gi`; (6) `M` is 10⁶ whereas `m` is 10⁻³; (7) the scheduler uses requests/Allocatable, not instantaneous usage; (8) throttling; (9) container limit exceeded vs. node pressure/eviction; (10) default rule when no admission request default exists; (11) must combine app sum + effective init/native sidecar/overhead; (12) no; (13) CPU request; (14) usage; (15) post-admission Pod spec, Ready status, latency, CPU throttling, OOM, and node pressure.

## Summary

In Kubernetes, **`1000m CPU = 1 CPU`**, while memory is declared in **bytes and Quantity suffixes**. `M/G` are decimal and `Mi/Gi` are binary; specifically, **`memory: "400m"` is not 400 MiB**. Casing, suffixes, and precision define actual resource semantics, not mere YAML formatting.

**Requests** let the scheduler place Pods and influence resource sharing; **limits** are used by kubelet/runtime to cap consumption. CPU exceeding its limit can be **throttled**, memory exceeding its limit can result in **`OOMKilled`**, and node pressure can trigger **`Evicted`**. Admission via `LimitRange`/`ResourceQuota`, multiple containers, QoS, and HPA make real-world sizing richer than a single pair of CPU/memory numbers.

Safe operations require examining the **manifest, post-admission Pod spec, Node Allocatable, and metrics** together. Using accurate units, validating manifests with server dry-run, monitoring throttling/OOM, tuning from real load, and syncing the source of truth keeps workloads stable, avoids waste, and prevents unit-declaration incidents.
