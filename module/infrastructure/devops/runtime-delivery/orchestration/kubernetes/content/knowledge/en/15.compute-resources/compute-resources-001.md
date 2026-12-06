# CPU and Memory Requests and Limits and Their Meaning for Scheduling

> **Chapter:** Compute Resources  
> **Context:** Kubernetes schedules Pods onto nodes based on **desired state** and resource constraints. When designing a Deployment, StatefulSet, Job, or standalone Pod, operators must specify how much CPU/memory the workload **needs so the scheduler can place the Pod** and **how much it is allowed to consume at runtime**. The two fields `requests` and `limits` are related but not identical. Misconfiguration can leave Pods stuck in `Pending`, cause containers to be `OOMKilled`, trigger CPU throttling, or overcommit the cluster leading to unstable performance.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `resources.requests` from `resources.limits` for **CPU** and **memory**, and identify which layer in Kubernetes uses each value.
2. Read and write `m`, `Mi`, and `Gi` units accurately, distinguish decimal/binary units, and avoid order-of-magnitude configuration errors.
3. Explain how the scheduler compares **Pod effective requests** against **node allocatable** and why limits are not a standard placement criterion.
4. Calculate total requests for multi-container Pods, understand differences with init containers and overhead, and recognize that native sidecars require separate calculation.
5. Distinguish **CPU throttling**, **memory OOM kill**, **node memory pressure/eviction**, and **FailedScheduling**.
6. Identify the **Guaranteed, Burstable, and BestEffort QoS** classes and their relationship to requests/limits, eviction, and OOM.
7. Understand the impact of **LimitRange**, **ResourceQuota**, defaulting, HPA/VPA, and rolling updates on requests/limits.
8. Deploy an example Deployment with explicit resources, verify which node a Pod was placed on, inspect actual resource usage, and analyze Events.
9. Estimate capacity, choose requests based on workload metrics rather than copying arbitrary thresholds, and establish a safe change process.

---

## 1. Mental Model: Three Different Resource Questions

When writing resource configurations, separate three questions:

1. **Placement:** Which node has enough **reserved** resource budget to hold the new Pod?
2. **Runtime:** While the container runs, how much CPU/memory is actually used and what constraints do the OS/container runtime enforce?
3. **Availability:** If the application lacks resources, what behavior occurs and what determines whether the Pod is considered `Ready`?

These three questions correspond to different layers:

```mermaid
flowchart TD
    M["Deployment/Job: Pod template with requests and limits"] --> API["Kubernetes API server"]
    API --> SCH["Scheduler"]
    SCH -->|"Placement uses Pod effective requests + constraints"| NODE["Node with sufficient allocatable"]
    NODE --> K["Kubelet and container runtime"]
    K --> CG["Linux cgroups / resource enforcement mechanisms"]
    CG --> APP["Application process"]
    APP --> MET["Metrics, health probes, logs"]
    MET -. "Data for tuning configuration" .-> M
```

A simplified diagram of the logical flow. Actual steps include admission/defaulting, scheduler plugins, quotas, and asynchronous reconciliation.

### 1.1. `requests`: Resource Amount Declared for Scheduling

Example:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
```

Meaning:

- The container declares a **CPU request of 0.25 core** and a **memory request of 128 MiB**.
- The scheduler considers Pod effective requests along with resources already allocated by requests of other Pods when selecting a node.
- CPU request also influences relative CPU sharing when contention occurs.
- Memory request contributes to priority/scoring decisions when a node experiences memory pressure; it is **not** a command to pre-allocate a fixed RAM region exclusively reserved for the application to consume in full.

Requests are a **basis for allocation and capacity planning**, not a measurement of ongoing CPU/memory usage.

### 1.2. `limits`: Threshold Enforced at Container Runtime

Example:

```yaml
resources:
  limits:
    cpu: "750m"
    memory: "384Mi"
```

Meaning:

- When reaching the CPU limit, the runtime/cgroup can **throttle** the container's CPU usage.
- When a container exceeds its memory limit and the system cannot keep usage within bounds, the process may be **OOM killed**, causing the container to terminate/restart according to its policy.
- Limits are enforced **at runtime**, not a promise that the scheduler reserves the full 750m CPU and 384Mi memory for the Pod.
- If no CPU limit is set, the container is still constrained by actual CPU available on the node, requests/shares, policies, and other platform limits.

**Core distinction:** The scheduler looks at **requests** to decide whether a Pod can be placed; CPU/memory **limits** govern runtime enforcement. It does not sum limits as a standard placement check.

### 1.3. `requests` Is Not Usage and `limits` Is Not Node Capacity

Suppose two containers:

| Container | CPU request | CPU limit | Current CPU usage |
| --- | ---: | ---: | ---: |
| API A | `200m` | `700m` | `80m` |
| Worker B | `300m` | `1000m` | `500m` |

- The scheduler has budgeted a total of **`500m` CPU requests** for them within the appropriate scope.
- The sum of CPU limits is `1700m`, which **does not mean 1.7 cores are currently in use**.
- Example usage is `580m` and can change continuously.
- CPU quota/runtime may throttle if an individual container attempts to use CPU beyond its enforced limit over an enforcement interval.

Low workload usage does not **automatically reduce** its request. To lower a request, you must change the desired state via manifests, VPA/controllers, or the corresponding management workflow.

---

## 2. Kubernetes Syntax and CPU/Memory Units

Kubernetes represents quantities as **resource quantities**. Know the units before tuning.

### 2.1. CPU: Cores and Millicores

| YAML value | Equivalent | Interpretation |
| --- | --- | --- |
| `cpu: "1"` | 1 CPU core | One CPU unit in the Kubernetes resource model |
| `cpu: "500m"` | 0.5 CPU | 500 millicores |
| `cpu: "250m"` | 0.25 CPU | 250 millicores |
| `cpu: "100m"` | 0.1 CPU | 100 millicores |
| `cpu: "2000m"` | 2 CPU | Two equivalent cores |

`m` in CPU means **milli**, 1 core = 1000m.

Do not confuse `100m` CPU with 100 MB memory. A CPU request is not a measure of a program's thread count; a Java process with dozens of threads can still average under one core.

**Important:** Kubernetes does not support CPU quantity precision finer than `1m` for standard container resource values. Choose suitable values such as `5m`, `50m`, `100m`, `500m`, `1`.

### 2.2. Memory: Bytes, Ki, Mi, Gi and M, G

| YAML value | Approximate amount | Meaning |
| --- | ---: | --- |
| `memory: "64Mi"` | 67,108,864 bytes | 64 mebibytes, base 2 |
| `memory: "256Mi"` | 268,435,456 bytes | 256 MiB |
| `memory: "1Gi"` | 1,073,741,824 bytes | 1 gibibyte |
| `memory: "1G"` | 1,000,000,000 bytes | 1 gigabyte, base 10 |
| `memory: "500M"` | 500,000,000 bytes | 500 megabytes, base 10 |

`Mi` uses base **1024²**, `Gi` uses **1024³**; `M` and `G` use base 1000. When calculating capacity, **do not mix** the two unit systems.

In particular: lowercase `m` in a quantity means **milli**, not megabyte. A configuration like `memory: "400m"` does not denote 400 MB and may be interpreted by the parser as an extremely small amount. For memory, use `Mi` or `Gi` for clarity.

### 2.3. Why Put Quantities in Quotes?

Kubernetes YAML allows multiple notations, but resource quantities are typically declared as strings:

```yaml
resources:
  requests:
    cpu: "150m"
    memory: "96Mi"
  limits:
    cpu: "600m"
    memory: "256Mi"
```

Quotes help YAML parsers, tooling, and code reviews recognize these as resource quantities. Simple values like `cpu: 1` can also be valid, but keep project conventions consistent.

### 2.4. Unit Mistakes That Easily Cause Incidents

**Mistake 1:** `cpu: "500"` when intending 500 millicores. `500` is **500 cores**, not `500m`. The Pod will very likely fail to schedule on a small cluster.

**Mistake 2:** `memory: "512M"` when intending to allocate 512 MiB. The two values are close but not equal; capacity planning and heap settings must use matching units.

**Mistake 3:** Assuming `limits.memory: "512Mi"` means the JVM can safely set `-Xmx512m`. The JVM also needs metaspace, thread stacks, direct buffers, native memory, code cache, and overhead; the heap must leave adequate headroom.

**Mistake 4:** Setting a CPU limit lower than actual demand, then masking latency by raising the liveness failure threshold. If throttling is occurring, the primary cause is CPU quota/sizing, not just the probe.

---

## 3. Declaring requests/limits in a Pod Template

Container resources reside at:

```yaml
spec:
  containers:
    - name: app
      resources:
        requests:
          cpu: "200m"
          memory: "128Mi"
        limits:
          cpu: "800m"
          memory: "384Mi"
```

This is a **Pod spec snippet**, not a standalone manifest.

In a Deployment, the full path is:

```text
Deployment.spec.template.spec.containers[].resources.requests
Deployment.spec.template.spec.containers[].resources.limits
```

In a Job:

```text
Job.spec.template.spec.containers[].resources
```

In a StatefulSet:

```text
StatefulSet.spec.template.spec.containers[].resources
```

All workload types follow the same basic principle: the controller creates Pods from the template; the scheduler places the **Pod**, and the runtime manages **each container**.

### 3.1. With Multiple Containers

```yaml
containers:
  - name: api
    image: example.invalid/api:1.0
    resources:
      requests:
        cpu: "300m"
        memory: "256Mi"
      limits:
        cpu: "1"
        memory: "512Mi"
  - name: proxy
    image: example.invalid/proxy:1.0
    resources:
      requests:
        cpu: "100m"
        memory: "64Mi"
      limits:
        cpu: "400m"
        memory: "128Mi"
```

The `example.invalid` images are **fictitious** and only used to illustrate fields. In real operations, each container uses an approved image source.

For two regular app containers running concurrently, the sum of requests is simply:

```text
CPU request = 300m + 100m = 400m
Memory     = 256Mi + 64Mi = 320Mi
```

The scheduler cannot place `api` on Node A and `proxy` on Node B if both containers belong to the same Pod. Both run on the node the scheduler chooses for the Pod.

### 3.2. Avoid Jumping to Conclusions About Summed Limits

The summed limits `cpu: 1.4`, `memory: 640Mi` in the example above **do not automatically become an API-level Pod limit** in every cluster. Each container has its own cgroup limits; the scheduler evaluates Pod effective requests and relevant policy/overhead mechanisms.

Some recent Kubernetes versions include a **Pod-level resources** mechanism with corresponding support conditions; do not assume your cluster always has this feature enabled. This lesson focuses on the common configuration under `containers[].resources`.

---

## 4. How Does the Scheduler Place Pods?

### 4.1. Node `capacity` Differs From `allocatable`

Each node has resource fields:

```text
status.capacity
status.allocatable
```

- **Capacity:** Total resources reported by the node.
- **Allocatable:** The portion of resources available to allocate to Pods after accounting for node reservations and constraints under Kubernetes mechanisms.

Illustrative example:

```text
Node worker-a
  Capacity:    4 CPU, 8Gi RAM
  Allocatable: 3800m CPU, 7Gi RAM
```

The scheduler generally evaluates **allocatable**, rather than treating the full 4 CPUs and 8Gi as the budget for application Pods.

### 4.2. Scheduling Evaluates Allocated Requests, Not Only Current Usage

Suppose node `worker-a` has:

```text
Allocatable CPU:    3800m
Allocatable memory: 7168Mi

Total requests of scheduled Pods:
  CPU:    3000m
  Memory: 6000Mi
```

Unallocated request budget:

```text
CPU    = 3800m - 3000m = 800m
Memory = 7168Mi - 6000Mi = 1168Mi
```

A new Pod:

```yaml
requests:
  cpu: "700m"
  memory: "1024Mi"
```

can satisfy **these two resource dimensions** on the node in this example, provided no other constraints block it.

Another Pod:

```yaml
requests:
  cpu: "900m"
  memory: "512Mi"
```

does not satisfy the CPU request on that node because only 800m remains; even though 1168Mi memory remains and **actual current CPU usage is low**, the scheduler does not simply ignore declared requests.

### 4.3. A Node With Enough CPU but Insufficient Memory Still Cannot Place the Pod

The scheduler must satisfy **all** relevant conditions. If a node has 1200m CPU remaining but only 256Mi of unallocated memory requests, a Pod requesting `cpu: 100m`, `memory: 512Mi` can still be filtered out by the resources filter.

Beyond CPU/memory, there are also:

- Maximum number of Pods supported by the node.
- `nodeSelector`, node affinity/anti-affinity, topology spread.
- Taints and tolerations.
- PVC/PV binding, volume topology, and attach limits.
- Extended resources such as GPUs if required by the workload.
- Admission policies, quotas, and PriorityClass/preemption where applicable.

**Having sufficient resources is a necessary condition, not a sufficient condition, for the scheduler to select a node.**

### 4.4. Intuitive Formula

For node `n`, a Pod meets basic CPU/memory eligibility only when:

\[
\begin{aligned}
R_{\text{CPU,allocated}}(n) + R_{\text{CPU,new Pod}} &\le A_{\text{CPU}}(n)\\
R_{\text{Mem,allocated}}(n) + R_{\text{Mem,new Pod}} &\le A_{\text{Mem}}(n)
\end{aligned}
\]

Where:

- \(R\) represents the requests calculated by the scheduler for Pods.
- \(A\) is node allocatable.
- Actual placement must also satisfy **all other scheduling filters**.

Do not substitute \(R\) with instantaneous CPU usage or CPU limits when performing scheduling calculations in the standard model.

### 4.5. The Scheduler Does Not Wait for Memory to Be Actually Consumed Before Reacting

Suppose a node has 1Gi of allocatable RAM not yet allocated by requests, while existing Pods currently consume only 1Gi even though they declared different requests. The scheduler does not rely solely on "free memory" shown by `free` or `kubectl top` to evaluate placement.

Requests enable resource planning in a system with fluctuating usage. However, if requests are far lower than actual demand, the node can become **overloaded at runtime** even though the scheduler placed the Pods validly.

---

## 5. Pod Effective Requests: App, Init Containers, and Overhead

A common sizing mistake is summing containers incorrectly.

### 5.1. App Containers Only

For application containers running concurrently:

| Container | CPU request | Memory request |
| --- | ---: | ---: |
| `api` | `300m` | `256Mi` |
| `proxy` | `100m` | `64Mi` |
| **App total** | **`400m`** | **`320Mi`** |

In the simple case without init containers, native sidecars, or special overhead, the baseline Pod request is the sum of the app containers' requests.

### 5.2. Regular Init Containers Running Sequentially

Suppose the same Pod has an init container `prepare-data`:

```yaml
initContainers:
  - name: prepare-data
    image: busybox:1.36
    command: ["sh", "-c", "echo preparing; sleep 2"]
    resources:
      requests:
        cpu: "800m"
        memory: "512Mi"
```

This init container normally runs and finishes **before** the app containers start. In the simple model with **only regular init containers**:

```text
Total app requests: CPU 400m, Memory 320Mi
Init requests:      CPU 800m, Memory 512Mi

Basic effective request:
  CPU    = max(400m, 800m)   = 800m
  Memory = max(320Mi, 512Mi) = 512Mi
```

Because the node must be large enough for the **init phase**, a Pod whose app only needs 320Mi can still stay `Pending` if the init container requests 512Mi and no node satisfies it.

If there are multiple sequential regular init containers, the baseline calculation takes the **maximum per resource** across the init containers, compared against the sum of app containers. Do not mechanically sum every init container as if they ran simultaneously.

### 5.3. Native Sidecar / Restartable Init Containers Require Separate Handling

Kubernetes supports native sidecars via a **restartable init container** (`initContainers[]` with `restartPolicy: Always`) on supported versions. This container can **keep running alongside app containers**, so the "max of one sequential init" calculation cannot be applied across the board.

Pod effective requests when restartable init containers are present must account for **cumulative resources of sidecars still alive in each phase** together with app containers, according to the Kubernetes algorithm for the cluster version.

**Do not treat `max(sum(app), max(init))` as an absolute rule for every Pod type.** For complex configurations, inspect the effective resource request/Pod status and documentation matching your cluster version.

### 5.4. Pod Overhead and RuntimeClass

A Pod can have overhead accounted for via RuntimeClass and the `PodOverhead` mechanism if supported/configured by the platform. Overhead contributes to resource planning; it does not appear as a standard app container.

In clusters with sandboxed runtimes or specialized isolation environments, overhead must be factored into sizing. Do not assume the sum of requests in the app container list always equals the full resource footprint the scheduler evaluates.

---

## 6. CPU Request: Relative Priority Under Contention

CPU is a **compressible** resource in the sense that an application can generally have its allocated CPU time reduced for a period rather than being killed immediately.

### 6.1. Requests Influence CPU Distribution

When multiple containers compete for CPU on a node, CPU requests influence how the system distributes CPU relatively via scheduling/shares/weights.

Example within the same contended resource pool:

```text
Container A CPU request = 200m
Container B CPU request = 600m
```

Under simple conditions, B has a higher CPU weight than A. However, there is **no contract** that A always receives exactly 25% and B always receives 75% CPU on every node, because other factors apply:

- Each container's CPU limit.
- Idle CPU and other workloads.
- Cgroup implementation and kernel scheduler.
- CPU manager policy, cpuset, and OS.
- Core count, topology, and workload scheduling.

A CPU request does not "pin" a dedicated physical core to the Pod in standard configurations.

### 6.2. Do Requests Guarantee Performance?

If the scheduler places a Pod on a node with sufficient allocatable capacity for its requests, the node has been planned to meet the resource request **under the capacity model**. However, actual latency still depends on application concurrency, CPU contention, throttling, I/O, GC, and network.

If actual CPU usage is consistently 800m while the request is only 100m, the Pod may get CPU when the node is idle; when the node gets busy, latency can degrade sharply because the low request fails to reflect demand.

Use **actual measurements** to set requests rather than treating requests as decorative numbers just to get past the scheduler.

---

## 7. CPU Limit: Throttling Differs From Memory OOM

### 7.1. What Happens When CPU Exceeds the Limit?

Suppose:

```yaml
requests:
  cpu: "200m"
limits:
  cpu: "500m"
```

When the app receives more traffic and wants to use an average of 1 core over an extended period, the 500m CPU limit can cause the system to restrict the container's CPU execution time within each quota period. The container is **not killed solely for wanting to use more CPU than its limit** under normal mechanisms; it is **throttled**.

Symptoms:

- Higher P95/P99 latency, especially under high load.
- Lower throughput than expected.
- Growing internal queues or thread pool backlogs.
- Slow JVM GC/compilation and prolonged warm-up.
- Startup/readiness/liveness probes may time out even without code bugs.
- CPU throttling metrics rise if the observability stack provides that data.

### 7.2. CPU Limit Is Not an Absolute Guaranteed Speed

A limit like `500m` generally corresponds to about 0.5 CPU on average under the quota mechanism, but **does not guarantee the process always has exactly 0.5 physical core**. Actual CPU consumed over a short interval and how the Linux scheduler distributes it also depend on the cgroup period, node load, and runtime.

A multithreaded application can consume multiple cores during a brief slice of the quota period and then get throttled, making tail latency worse than average CPU usage would predict. For latency-sensitive apps, measure throttling at the cgroup level rather than looking only at per-minute average CPU usage.

### 7.3. When Might You Omit a CPU Limit?

Some organizations choose to **set an appropriate CPU request without setting a CPU limit** for latency-sensitive workloads, allowing the app to utilize idle CPU instead of hitting quota throttling.

Example:

```yaml
resources:
  requests:
    cpu: "300m"
    memory: "256Mi"
  limits:
    memory: "512Mi"
```

There is no `limits.cpu` in this example. That **does not mean unlimited CPU monopoly**: the node is still finite, and requests/shares and other policies still apply. This approach may also be prohibited by LimitRange/ResourceQuota or organizational resource governance requirements.

**Do not remove a CPU limit simply because you see throttling** without checking quotas, fairness, multitenancy, capacity, neighboring workloads, and cluster policies.

### 7.4. Interaction Between CPU Request/Limit and Startup Probe

A Java service needs heavy CPU during startup but settles to a low level afterward. If the CPU limit is too tight:

- During warm-up, the container gets throttled.
- Startup takes longer.
- The startup probe may exceed its budget, so the kubelet restarts the container.
- Repeated restarts consume more CPU, causing a prolonged failure loop.

The fix requires measuring CPU throttling and startup time. You can increase the CPU limit appropriately, optimize startup, or adjust startup probe thresholds based on data; **do not just raise `failureThreshold` to mask a sizing problem**.

---

## 8. Memory Request and Limit: More Critical Differences Than CPU

### 8.1. Memory Request Does Not Pre-Allocate a Fixed Dedicated RAM Region

With:

```yaml
requests:
  memory: "128Mi"
```

The scheduler uses 128Mi in placement calculations; the node and kubelet have management/eviction mechanisms involved during memory pressure.

However, a container is **not forced to use only 128Mi**. Without a lower memory limit, the application can consume more than its request when physical resources allow.

**Warning:** Exceeding a request does not automatically trigger an OOM kill on the container. Memory pressure and memory limits operate through distinct mechanisms.

### 8.2. Memory Limit Can Lead to OOMKilled

With:

```yaml
limits:
  memory: "256Mi"
```

If the process requests memory beyond what the runtime/kernel permits, allocation may be blocked or the process may be OOM killed. The kubelet records container status, commonly showing:

```text
Last State: Terminated
Reason:     OOMKilled
Exit Code:  137
```

This is a **common output**, not a guarantee that every OOM produces exit code 137 or that every exit code 137 is definitely an OOM. A process can also receive SIGKILL for other reasons. Check `reason`, Events, kernel/node metrics, and logs.

A memory limit does not behave like CPU throttling: the kernel cannot simply "let the process use RAM more slowly" to prevent every allocation. With memory exhaustion, the outcome can be a **kill/restart**, affecting availability and in-memory data.

### 8.3. Why Java Applications Easily Exceed Memory Limits Even With a Small Heap

Container memory is not only the Java heap:

```text
Container memory usage
  ├── Java heap
  ├── Metaspace / compressed class space
  ├── Thread stacks
  ├── Direct buffers / off-heap
  ├── JIT code cache
  ├── Native libraries and runtime allocations
  ├── Portion of page cache / memory accounting
  └── Other components depending on environment
```

If the limit is `512Mi` and `-Xmx512m` is set, the JVM still needs other native memory; the risk of `OOMKilled` is clear. Design the heap with headroom for non-heap usage, paying attention to JVM version and container awareness.

With Node.js, Go, Python, Rust, or other runtimes, you must still account for peak memory, buffers, mmap/page cache, and appropriate overhead.

### 8.4. How Low Memory Requests Cause Scheduler Overcommit

Suppose a node has 4Gi allocatable remaining and holds 12 Pods, each requesting `256Mi`:

```text
12 × 256Mi = 3072Mi
```

The scheduler sees total requests within acceptable bounds. However, if each Pod actually consumes nearly `512Mi`:

```text
12 × 512Mi = 6144Mi
```

Total usage can exceed available physical memory; the kubelet/kernel must respond with memory pressure handling, eviction, or OOM. The scheduler does **not** go back and "undo placement" afterward because usage increased.

This is an example of **overcommit caused by requests set lower than actual demand**, not a scheduler bug.

### 8.5. Memory Limits Do Not Guarantee an App Will Never OOM

Even with a high limit, an application can:

- Leak memory.
- Experience sudden spikes not measured during load testing.
- Have multiple processes inside the same container exceed the limit.
- Be affected by node-wide memory pressure or cgroup settings.
- Run alongside auxiliary containers/Pods consuming other memory.
- Encounter OOM when batch size, traffic, or cache settings change.

Measure memory working set, peak, allocation rate, GC, and node pressure alongside container status. **Blindly increasing limits** can shift risk from a single Pod to the entire node.

---

## 9. `OOMKilled`, `Evicted`, and `FailedScheduling` Differ

These three symptoms are often lumped together as "out of RAM," yet they require different actions.

| Symptom | When it occurs | Decision layer | What to inspect first |
| --- | --- | --- | --- |
| `FailedScheduling: Insufficient memory` | Before the Pod is assigned to a node | Scheduler | Requests, node allocatable, quota/affinity, Pod effective requests |
| Container `OOMKilled` | While the container is running | Kernel/runtime cgroup, kubelet reports status | Memory limit, peak usage, application allocations |
| Pod `Evicted` due to memory pressure | While the node is under resource pressure | Kubelet eviction manager per node conditions | Node memory pressure, usage above requests, Pod priority/QoS |
| `CrashLoopBackOff` after OOM | After repeated container restarts | Kubelet restart/backoff | `lastState.reason=OOMKilled`, logs, and workload sizing |

### 9.1. `OOMKilled` Does Not Always Delete the Pod

With a Deployment's `restartPolicy: Always`, if a container is `OOMKilled`, the kubelet can usually restart **the container within the same Pod**. At that time:

- The Pod name/UID may remain unchanged.
- `restartCount` increases.
- `lastState.terminated.reason` may be `OOMKilled`.
- Readiness may be lost while the container restarts.
- Repeated failures may show `CrashLoopBackOff`.

If a Pod is evicted or a node fails, the Deployment/ReplicaSet may need to create a **new replacement Pod**; its name/IP usually changes.

### 9.2. Is Eviction Different From Memory Limit OOM?

**Memory limit OOM:** A container exceeds its container-level limit and the system enforces the memory constraint.

**Node-pressure eviction:** The node runs low on node-wide resources; the kubelet may select Pods to evict according to conditions and policy, considering priority, usage relative to requests, and related factors. QoS is related to eviction, but it is **not an absolute ordering based solely on the QoS name**.

Do not conclude "Guaranteed is never evicted" or "BestEffort is always evicted first in every situation": the scheduler, PriorityClass, resource usage relative to request, local-storage/disk pressure, and special cases all affect the outcome.

### 9.3. Reading Evidence

```bash
kubectl -n compute-lab get pods -o wide
kubectl -n compute-lab describe pod POD_NAME
kubectl -n compute-lab get pod POD_NAME -o yaml
kubectl describe node NODE_NAME
kubectl get events -A --sort-by=.lastTimestamp
```

Reading Events across all namespaces may require cluster-wide permissions; if you lack them, read only permitted namespaces:

```bash
kubectl -n compute-lab get events --sort-by=.lastTimestamp
```

---

## 10. QoS Classes: Guaranteed, Burstable, and BestEffort

Kubernetes classifies Pods by **Quality of Service (QoS)** based on container requests/limits configurations.

### 10.1. Guaranteed

For standard container-level configurations, a Pod is `Guaranteed` when **every relevant container** specifies CPU and memory requests and limits, and the corresponding values are **equal**, satisfying QoS conditions.

Example for a single app container:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

This keeps requests and limits consistent, reducing overcommit in terms of requests/limits. However, setting CPU limit equal to request can cause throttling, and **Guaranteed Pods can still be impacted by node failures, app bugs, or OOM**.

### 10.2. Burstable

A Pod that specifies some requests/limits without meeting the Guaranteed criteria is generally `Burstable`.

Example:

```yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
```

This is a common choice: containers reserve a baseline load level and have room to burst usage up to their limits. However, overly low requests increase the risk of runtime contention.

### 10.3. BestEffort

A Pod that does not declare CPU/memory requests or limits on its containers according to classification rules can be assigned `BestEffort`.

Example:

```yaml
containers:
  - name: worker
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

This holds true **only when no admission/LimitRange injects default requests/limits** and no other configuration alters classification. BestEffort Pods are vulnerable when a node faces resource pressure; they are not a safe default for critical workloads.

### 10.4. QoS Is Not Set by Manually Typing a Field

You **do not set** `status.qosClass` directly in a manifest to force QoS. Kubelet/Kubernetes determines QoS from resource requirements and applicable rules.

Check it:

```bash
kubectl -n compute-lab get pod POD_NAME \
  -o jsonpath='{.status.qosClass}{"\n"}'
```

When sidecars, init containers, defaulting, or specialized pod-level resource features are involved, inspect the Pod spec actually stored by the API and cluster capabilities, not just one container written in a source file.

### 10.5. QoS Is Related to but Does Not Replace PriorityClass

`PriorityClass` is a separate mechanism affecting scheduling/preemption and plays a role in eviction. Do not deduce "Guaranteed always beats every Burstable Pod" while ignoring priority and actual resource usage relative to requests.

For safe operations:

- Set requests reflecting actual load.
- Set memory limits to prevent destabilizing the node, while leaving headroom.
- Evaluate CPU limits based on latency/multitenancy needs.
- Use `PriorityClass` deliberately according to organizational policy.
- Monitor node pressure rather than relying on a single QoS label.

---

## 11. Missing requests/limits: Defaulting and Namespace Policies

### 11.1. What If Only a Limit Is Declared and Request Is Omitted?

Example:

```yaml
resources:
  limits:
    cpu: "500m"
    memory: "256Mi"
```

In standard Kubernetes defaulting behavior, when a limit is set for a resource without a corresponding request, the request can be **defaulted to equal the limit** if another admission/policy has not already set a request value. A `LimitRange` can also inject namespace default requests/limits or enforce other constraints.

Consequence: you might think "the container requests no CPU," yet the live Pod actually has `requests.cpu=500m`. This affects scheduling and the likelihood of the Pod staying `Pending`.

**Always inspect the object stored by the API**, rather than guessing from the YAML file alone.

### 11.2. What If Only a Request Is Declared and Limit Is Omitted?

Example:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
```

If no policy injects a default limit:

- The scheduler evaluates requests.
- The container has no corresponding container-level CPU/memory limit.
- Resource usage is bounded by the node, shared cgroup/policies, and runtime conditions.
- A `ResourceQuota`, `LimitRange`, or admission policy may **require** limits to be set, rejecting the manifest.

There is no rule that "requests automatically become limits" across all clusters.

### 11.3. `LimitRange`: Namespace Resource Policy

Example:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: compute-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "500m"
        memory: "256Mi"
      min:
        cpu: "25m"
        memory: "32Mi"
      max:
        cpu: "2"
        memory: "2Gi"
```

**Do not apply this example yourself if the lab namespace is shared**, because a LimitRange affects newly created Pods/containers across many workloads in that namespace. For real configurations, review with platform administrators.

A LimitRange can:

- Set `default` and `defaultRequest`.
- Enforce `min`, `max`, or request/limit ratios per policy.
- Cause Pods to be rejected at admission if non-compliant.
- Create differences between the initial manifest and the live Pod after admission.

Importantly: a LimitRange **does not retroactively modify requests/limits of all already-running Pods** simply because the policy changed.

### 11.4. `ResourceQuota`: Limiting Namespace Totals

Example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: compute-budget
  namespace: compute-lab
spec:
  hard:
    requests.cpu: "4"
    requests.memory: "8Gi"
    limits.cpu: "8"
    limits.memory: "16Gi"
    pods: "20"
```

This is an **illustrative policy**, not a setup you must apply for the lab. Quota controls total declared resources/objects in the namespace at admission.

When quota is exhausted:

- The API can reject new Pod creation or updates that exceed quota.
- A Deployment/Job still declares its desired replica count, but the controller cannot create enough Pods.
- `FailedCreate` Events/quota messages may appear.
- This is an **admission/quota error**, not `FailedScheduling` on an already-created Pod waiting for a node.

### 11.5. Comparison Table

| Mechanism | Layer where it operates | Effect |
| --- | --- | --- |
| Requests | Pod spec, scheduler | Placement/capacity planning |
| Limits | Pod spec, runtime | CPU throttling, memory limit/OOM |
| LimitRange | Namespace admission policy | Defaults/bounds requests and limits for new objects |
| ResourceQuota | Namespace admission policy | Limits total requests/limits and resource counts |
| Node allocatable | Node status/scheduler | Node budget evaluated when placing Pods |
| QoS | Pod attribute derived from resources | Related to eviction and resource management |
| PriorityClass | Scheduling and disruption policy | Priority during contention; does not add capacity |

---

## 12. How Do HPA, VPA, and Autoscaling Depend on Requests?

### 12.1. HPA Uses CPU Utilization Relative to Requests

For an HPA using a CPU utilization metric, utilization is typically calculated from **CPU usage relative to the CPU request** of the relevant Pod/container.

Illustrative example:

```text
CPU request per Pod = 200m
Actual CPU usage    = 300m
CPU utilization     = 300m / 200m × 100% = 150%
```

If the HPA has a target CPU utilization of 60%, a value of 150% can prompt the HPA to propose increasing replicas per the controller formula (subject to tolerance, stabilization, min/max replicas, metrics availability, and other policies).

**Do not interpret 150% utilization as CPU exceeding its limit.** This is a ratio relative to the **request**, not the limit.

### 12.2. HPA Can Struggle If CPU Requests Are Missing

If HPA is configured for CPU utilization on a Pod but some containers lack a CPU request under the metric calculation rules, the controller may be unable to compute the utilization needed for scaling.

Example:

```text
CPU usage   = 200m
CPU request = none
```

No meaningful usage/request percentage can be derived. HPA may report conditions indicating missing requests/metrics. In that case, set appropriate requests or switch to a suitable metric approach.

Do not set every request to `1m` just to give HPA a denominator—HPA will observe huge utilization percentages and the scheduler will fail to plan actual load capacity.

### 12.3. HPA Increases Replicas, Scheduler Still Must Place Pods

HPA adjusts `.spec.replicas` on the corresponding Deployment/StatefulSet. Each new Pod must still have its requests and node constraints evaluated by the scheduler.

```mermaid
flowchart LR
    MET["CPU metrics"] --> HPA["HPA: proposes replicas"]
    HPA --> DEP["Deployment desired replicas increases"]
    DEP --> POD["ReplicaSet creates new Pods"]
    POD --> SCH["Scheduler checks requests/allocatable"]
    SCH -->|"Sufficient nodes"| READY["Pod Running / Ready if app is healthy"]
    SCH -->|"Insufficient nodes"| PENDING["Pod Pending / FailedScheduling"]
```

Increasing desired replicas does not guarantee **Ready replicas** increase immediately; cluster autoscaler/Karpenter or additional nodes may be needed if infrastructure supports it.

### 12.4. VPA and Field Ownership

Vertical Pod Autoscaler (VPA), if installed and configured, can recommend or adjust requests/limits according to resource policy and VPA version.

Distinguish carefully:

- **HPA:** Typically adjusts Pod replica count based on metrics.
- **VPA:** Typically affects Pod resource requests/limits sizing.
- **Cluster autoscaler/node provisioning:** Adjusts node count/capacity, not HPA/VPA.

Do not assume a Kubernetes cluster has VPA pre-installed. If HPA and VPA both act on CPU/memory utilization or the same fields, design policies to avoid conflicting feedback loops and follow your stack's guidelines.

---

## 13. Rolling Updates and Requests/Limits

Changing `resources` in a Deployment's **Pod template** usually creates a new revision because the Pod template changed.

### 13.1. Example of Changing Requests

Before:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
  limits:
    cpu: "300m"
    memory: "128Mi"
```

After:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
  limits:
    cpu: "600m"
    memory: "256Mi"
```

Running Pods may be replaced through a rolling update per strategy; new Pods require the scheduler to evaluate the **new requests**. Do not treat applying the template as immediately updating cgroups on every old container.

Some Kubernetes versions support **in-place Pod resource resizing** via dedicated features/APIs; do not assume your cluster always has that capability. The standard Deployment workflow remains **update Pod template → roll out new Pods**.

### 13.2. When `maxSurge` Temporarily Increases Resource Demand

Deployment with 3 replicas, each Pod requesting:

```text
CPU 500m
Memory 256Mi
```

If the rolling update allows 1 extra Pod (`maxSurge: 1`), at some point the cluster may need to hold **four Pods**, with total basic app requests of:

```text
CPU    = 4 × 500m  = 2000m
Memory = 4 × 256Mi = 1024Mi
```

And if new Pods have higher requests than old Pods, the calculation must separate the **two version groups**. If nodes lack capacity for the surge, the rollout can stall with new Pods `Pending`. Simply increasing the Deployment deadline will not create additional physical CPU/RAM.

### 13.3. `maxUnavailable` Does Not Fix Memory Pressure

Keeping Ready replicas during a rolling update is a controller goal, yet applications can still OOM or throttle when nodes are overloaded. `maxUnavailable: 0` is not an absolute guarantee of zero downtime.

Before a release:

1. Calculate total requests of old and new Pods at peak surge.
2. Check namespace quotas and node allocatable capacity.
3. Verify readiness/startup/liveness probes are not overly sensitive under CPU contention.
4. Measure latency/error rate, CPU throttling, and memory peak after rollout.
5. Maintain a Pod template rollback plan and a consistent manifest source.

---

## 14. Hands-on: Deployment With Explicit Requests/Limits

This lab uses NGINX to observe a simple workload without generating dangerous CPU/memory stress. It then adds a brief CPU Job to illustrate the difference between **request, limit, and usage**.

> **Safety:** Run only on a test cluster and a dedicated namespace `compute-lab`. Check your context before applying or deleting. Do not intentionally trigger OOM on shared nodes; memory pressure experiments can disrupt other workloads.

### 14.1. Prepare Context and Namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n compute-lab
kubectl auth can-i create services -n compute-lab
kubectl auth can-i get pods -n compute-lab
kubectl auth can-i create jobs.batch -n compute-lab
```

If the namespace does not exist yet, namespace-scoped `can-i` checks still only verify authorization; they do not create resources and do not guarantee admission/quota success.

Create a dedicated namespace:

```bash
kubectl create namespace compute-lab
kubectl get namespace compute-lab
```

If the namespace already exists and ownership is unclear, **do not overwrite or delete it**. Use another authorized lab namespace and update the namespace path throughout the exercise.

### 14.2. Manifest `compute-demo.yaml`

Save as a YAML file on your lab machine:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: compute-web
  namespace: compute-lab
  labels:
    app: compute-web
spec:
  replicas: 2
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: compute-web
  template:
    metadata:
      labels:
        app: compute-web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 15
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: compute-web
  namespace: compute-lab
spec:
  type: ClusterIP
  selector:
    app: compute-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Explanation:**

- Two Pods, each with one `nginx` container.
- Each Pod requests **100m CPU + 64Mi RAM** for basic placement.
- Container limits are **500m CPU + 128Mi RAM**.
- Minimum total app container requests for the two Pods are **200m CPU + 128Mi RAM**, excluding Pod overhead or other workloads.
- Total container limits are **1000m CPU + 256Mi RAM**, though the scheduler does not use them as the primary placement reservation.
- The container has an HTTP readiness probe confirming the server runs, though it is not a performance benchmark.
- The Service provides an internal HTTP route; there is no public LoadBalancer.

**Image note:** `nginx:stable-alpine` is for learning; tags can change. Production requires tested/digest-pinned images, appropriate `securityContext`, and organizational artifact policies. Some clusters use admission rules disallowing root users or privileged ports; in that case use a platform-approved lab image instead of disabling policies.

### 14.3. Validate and Deploy

```bash
kubectl apply --dry-run=client -f compute-demo.yaml
kubectl apply --dry-run=server -f compute-demo.yaml
kubectl apply -f compute-demo.yaml

kubectl -n compute-lab rollout status deployment/compute-web \
  --timeout=180s

kubectl -n compute-lab get deployments,pods,services -o wide
```

Expected output when the cluster has sufficient resources: Deployment `READY 2/2`, two Pods `Running`/`Ready`, and one ClusterIP Service.

**Do not conclude Pods were scheduled successfully merely because the API returned `deployment.apps/compute-web created`.** The API accepts the object first; the scheduler and kubelet act afterward.

### 14.4. Inspect Actual Requests and Limits

```bash
kubectl -n compute-lab get deployment compute-web -o yaml

kubectl -n compute-lab get pods -l app=compute-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.name}{" cpuReq="}{.resources.requests.cpu}{" memReq="}{.resources.requests.memory}{" cpuLimit="}{.resources.limits.cpu}{" memLimit="}{.resources.limits.memory}{"\n"}{end}{end}'
```

Inspecting the **live Pod** reveals whether admission/defaulting/injection added containers or altered requests/limits compared to the source file.

Check QoS:

```bash
kubectl -n compute-lab get pods -l app=compute-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{" qos="}{.status.qosClass}{"\n"}{end}'
```

For the two NGINX containers declared in YAML (with no injected sidecars or special admission rules), the Pod QoS is normally **`Burstable`**, because requests are lower than limits.

### 14.5. Inspect Node Resources

```bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
```

In `describe node`, look for:

```text
Capacity:
Allocatable:
Allocated resources:
```

The `Allocated resources` table in `kubectl describe node` summarizes Pod requests/limits on the node; requests indicate the allocated scheduling budget. **Allocated limits percentages can exceed 100%** in overcommitted environments without proving the node is actively consuming that much real CPU/memory.

Obtain `NODE_NAME` from the `NODE` column of `kubectl get pods -o wide` rather than guessing.

### 14.6. View Usage via Metrics API When Available

If the cluster has Metrics Server or a compatible metrics API:

```bash
kubectl top nodes

kubectl -n compute-lab top pods \
  --containers
```

`kubectl top` shows **recent usage observations near query time**, not requests/limits. It can display CPU in millicores and memory in MiB, and requires an available Metrics API. An error such as `Metrics API not available` does not imply a Pod failure; an organization may use Prometheus/OpenTelemetry or another system.

Do not use a single usage sample to choose requests; you need data across load cycles, P95/P99, and peaks.

### 14.7. Test the Service Only to Verify the Application

```bash
kubectl -n compute-lab port-forward service/compute-web 8080:80
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:8080/
```

Port-forward is for debugging; it **does not** prove load balancing, node capacity, or CPU limit sufficiency. Stop port-forward with `Ctrl+C`.

---

## 15. Additional Practice: Time-Bounded CPU-Consuming Job

A visual way to observe differences between requests and limits is running a simple compute loop for about 15 seconds. This exercise **does not attempt to cause OOM** and requires checking policies and capacity beforehand.

### 15.1. Manifest `cpu-work.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: cpu-work
  namespace: compute-lab
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "CPU sample started"
              end=$(( $(date +%s) + 15 ))
              while [ "$(date +%s)" -lt "$end" ]; do
                : # Loop actively using CPU for a bounded interval
              done
              echo "CPU sample completed"
          resources:
            requests:
              cpu: "100m"
              memory: "32Mi"
            limits:
              cpu: "250m"
              memory: "64Mi"
```

**Note:** A shell loop can consume noticeable CPU; run only on a lab cluster whose quotas and policies allow it. This workload includes `activeDeadlineSeconds` to prevent a Job from running too long if something goes wrong, and the loop is time-bounded to avoid infinite CPU load.

### 15.2. Apply and Observe

```bash
kubectl apply -f cpu-work.yaml

kubectl -n compute-lab get jobs,pods -o wide

# If Metrics API is available, run while the Job is active:
kubectl -n compute-lab top pods --containers

kubectl -n compute-lab wait \
  --for=condition=complete job/cpu-work --timeout=120s

kubectl -n compute-lab logs job/cpu-work -c worker
```

This experiment is **not a CPU benchmark**: what `kubectl top` shows depends on sampling timing, container runtime, free node CPU, and shell execution. The CPU limit may throttle the computation, but proving it definitively requires inspecting throttling metrics at the cgroup/container level.

### 15.3. Do Not Use This Job to Conclude That Request Caps Usage

The worker has a 100m request and 250m limit. If Metrics API reports usage above 100m and below 250m, that is completely normal behavior. **A request does not prohibit a container from using more than its request when CPU is available.**

To experiment with different requests/limits, create a **new Job with a different name** or delete the old Job in the lab once logs are no longer needed; most fields of a Job's Pod template are immutable. Do not try `kubectl apply` to edit resource specs of a Completed Job as you would for a Deployment rollout.

---

## 16. Exploring Unschedulable Scenarios Without Generating Real Load

A Pod declaring requests higher than the allocatable capacity of all eligible nodes will typically remain `Pending` with a `FailedScheduling` event, **without any container running to consume CPU/RAM**.

### 16.1. Conceptual Example

```yaml
resources:
  requests:
    cpu: "100"
    memory: "200Gi"
  limits:
    cpu: "100"
    memory: "200Gi"
```

This is an **intentionally oversized illustrative snippet**, not meant to be applied. If the cluster only has 4 CPU/8Gi nodes, no node satisfies these requests. However, namespace policies or PriorityClass/preemption may trigger different reactions, so **do not test this on a shared cluster**.

### 16.2. Read Events Instead of Raising Requests Arbitrarily

If a real Pod is `Pending`:

```bash
kubectl -n compute-lab get pods -o wide
kubectl -n compute-lab describe pod POD_NAME
```

A commonly seen Event:

```text
Warning FailedScheduling ... 0/N nodes are available:
Insufficient cpu, Insufficient memory, ...
```

That is an **illustrative example**, not an actual observed log. Other causes may include taints, node affinity, PVCs, or admission quotas.

### 16.3. Proper Troubleshooting Approach

- Verify requests of the **entire Pod**, including init/sidecar/overhead.
- Compare against node allocatable and allocated requests.
- Check whether the workload received absurd requests due to unit typos.
- Check quotas/LimitRange in case the API rejected or mutated values.
- Consider optimizing the workload/reducing requests based on measurements, scaling nodes, or adjusting placement constraints.
- If using an autoscaler, check whether the controller can provision suitable nodes.

**Do not** drop memory requests near zero merely to avoid `Pending` if the application actually needs substantial RAM; doing so can turn a scheduling failure into runtime memory pressure/OOM.

---

## 17. Choosing Requests and Limits From Real Measurements

### 17.1. Start From the Workload Profile

Different workload types have different profiles:

| Workload | CPU profile | Memory profile | Things to watch |
| --- | --- | --- | --- |
| HTTP API | Varies with RPS, bursts on traffic spikes | Baseline + cache/heap | Tail latency, HPA, CPU throttling |
| Heavy JVM startup | High CPU during startup | Heap/non-heap rises on initialization | Startup probe, surge capacity |
| Queue worker | High CPU per message batch | Buffers and variable batch sizes | Retries, OOM, checkpoints |
| Data processing Job | Can saturate multiple cores continuously | Peaks per data/shard | ActiveDeadline, backoff, throughput |
| Reverse proxy | CPU scales with connections/TLS | Connection buffers | Request rate, throttling |
| Sidecar agent | Small CPU, multiplied by Pod count | Buffer/batch depends on log traffic | Total overhead at scale |
| Stateful database | CPU and I/O/locking | Dedicated page cache and heap | PVCs, replication/quorum, memory pressure |

Do not copy one generic requests/limits pair across every service written in the same language.

### 17.2. Step-by-Step Sizing Process

1. **Measure baseline:** CPU usage at idle and normal load; memory working set/snapshots over time.
2. **Measure peaks:** Real peak traffic, cold starts, large batches, GC cycles, or cache fills.
3. **Record SLOs:** p95/p99 latency, throughput, error rate, Job completion time.
4. **Choose CPU request:** Reflects reasonable steady/contention demand and HPA behavior; test under contention.
5. **Choose memory request:** Matches runtime needs and capacity planning, avoiding severe overcommit.
6. **Choose CPU limit:** Weigh throttling vs. fairness policies; in some cases it may be omitted if the platform allows.
7. **Choose memory limit:** Sufficient headroom for peak + native overhead while preventing one container from consuming the whole node.
8. **Test with realistic replica counts:** One Pod alone does not reflect load when 20 Pods warm up simultaneously.
9. **Observe production:** Re-evaluate after version upgrades, traffic shifts, or node class changes.
10. **Commit to source:** Commit changes, review, and roll out safely.

### 17.3. Sizing Example With Hypothetical Data

Suppose an API measured over several days shows:

```text
CPU idle               40m
CPU P50               120m
CPU P95               290m
CPU short peak        650m

Memory working set P50 170Mi
Memory P95             230Mi
Memory peak            290Mi
```

A **candidate hypothesis to test** could be:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "800m"
    memory: "384Mi"
```

Explanation:

- CPU request 250m sits near the hypothetical P95 load, aiding reasonable scheduler planning; the ideal value depends on SLO/HPA targets.
- CPU limit 800m exceeds the observed peak, though throttling and multithreaded bursts still require measurement.
- Memory request 256Mi is above P95, and memory limit 384Mi leaves headroom for the measured peak.
- This does not yet account for post-release non-heap growth or new data sizes; it must not be treated as a guaranteed safe production configuration.

There is no mandatory universal formula like "request = P95, limit = P99 × 1.2" for every workload. Percentiles are **input data for design and testing**.

### 17.4. Why Setting Requests Equal to Instantaneous Usage Easily Fails

If you take a snapshot at 3 a.m., CPU usage might be 20m; peak-hour traffic might require 600m. A 20m request leads to overly dense scheduler packing and can exaggerate HPA utilization.

For memory, GC/caches cause usage to fluctuate. A single `kubectl top` sample cannot establish working set, OOM peaks, and node pressure. Use monitoring time series over a sufficiently wide measurement window.

---

## 18. Capacity Planning for Multiple Replicas

### 18.1. Total Requests by Replica Count

A Deployment has 8 Pods, each Pod having:

```text
App request:
  CPU = 250m
  Memory = 256Mi

Sidecar request:
  CPU = 50m
  Memory = 64Mi
```

Basic total requests per Pod:

```text
CPU    = 250m + 50m = 300m
Memory = 256Mi + 64Mi = 320Mi
```

Total for 8 Pods:

```text
CPU    = 8 × 300m  = 2400m = 2.4 CPU
Memory = 8 × 320Mi = 2560Mi
```

These numbers exclude init effective requests, Pod overhead, DaemonSets, system-reserved resources, or other workloads. With rolling update surge or HPA replica increases, total requests must be recalculated.

### 18.2. Do Not Use Limits to Estimate Scheduling

Suppose each Pod has CPU limit `1500m`, memory limit `1Gi`, across 8 Pods:

```text
Simple sum of limits:
CPU    = 12 CPU
Memory = 8Gi
```

This **does not** mean the scheduler needs 12 CPUs to place the 8 Pods with the requests above; it uses requests for basic placement. However, **if many Pods approach their limits simultaneously**, nodes can overload and performance degrades. That is why two-tier capacity planning is required:

- **Scheduler capacity:** requests/allocatable.
- **Runtime risk:** usage/limits, concurrent bursts, overcommit, and isolation capability.

### 18.3. Conditions Needed for More Replicas to Become Serving Capacity

When scaling from 8 to 12:

1. Deployment desired replicas changes.
2. ReplicaSet creates additional Pod objects.
3. Scheduler finds nodes based on requests.
4. Kubelet pulls images and starts containers.
5. Startup/readiness probes pass.
6. Service/EndpointSlice updates backends.
7. New application instances actually serve traffic without overloading dependencies.

If nodes lack allocatable capacity, Pods stay `Pending`. If CPU limits are too low, Pods may become Ready without delivering the expected throughput gain. If memory limits are insufficient, new replicas may OOM during warm-up.

---

## 19. Resource Monitoring and Alerting

### 19.1. Kubernetes-Layer Indicators

| Indicator | Why track it? |
| --- | --- |
| Node allocatable and allocated requests | Remaining capacity for the scheduler |
| Pod/Container CPU request & limit | Desired resource budget |
| CPU usage per Pod/container | Actual demand and trends |
| CPU throttled periods/time | Evidence of CPU quota restriction |
| Memory working set/usage/peak | Headroom and RAM pressure |
| OOMKilled/restart count | Memory/process failures |
| Node memory pressure, eviction | Overcommit/runtime node risk |
| Pod Pending/FailedScheduling | Inability to place workloads |
| Deployment ready/available replicas | Availability after rollout/scale |
| HPA desired/current replicas and conditions | Whether autoscaling is keeping up |
| Quota used/hard | Namespace approaching budget limits |
| Application latency/error rate/throughput | Business impact of resource sizing |

Specific metrics depend on the observability stack such as cAdvisor, kubelet, Metrics Server, kube-state-metrics, or Prometheus; do not assume every cluster provides all of them.

### 19.2. Periodic Command Set

```bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME

kubectl -n compute-lab get deploy,pods -o wide
kubectl -n compute-lab describe deploy compute-web

kubectl -n compute-lab get resourcequota
kubectl -n compute-lab get limitrange

# When Metrics API exists:
kubectl top nodes
kubectl -n compute-lab top pods --containers
```

Reading Events:

```bash
kubectl -n compute-lab get events --sort-by=.lastTimestamp
```

Investigating a container:

```bash
kubectl -n compute-lab describe pod POD_NAME
kubectl -n compute-lab logs POD_NAME -c nginx --tail=100
kubectl -n compute-lab logs POD_NAME -c nginx --previous --tail=100
```

`--previous` only returns logs when the container has restarted and the runtime still retains logs; having no previous session is normal.

### 19.3. Meaningful Alerts

Examples of conditions to consider:

- Pods `Pending` due to Insufficient cpu/memory longer than acceptable startup duration.
- Deployment `availableReplicas` persistently below target.
- Multiple containers `OOMKilled` within a time window.
- CPU throttling clearly correlated with rising latency/errors.
- Node memory pressure or increasing evictions.
- Namespace `requests.cpu`/`requests.memory` quota near threshold.
- HPA wants to scale up, but new Pods fail to schedule.

Avoid alerting solely on "CPU usage > request" as an absolute error: exceeding a request **can be normal** on a node with spare CPU. Correlate with performance, contention, and SLO targets.

---

## 20. Symptom-Based Troubleshooting

| Symptom | What to distinguish first | Investigation steps |
| --- | --- | --- |
| `Pending` + `Insufficient cpu` | CPU request exceeds allocatable headroom | Node allocated requests, init/sidecars, wrong `m` unit |
| `Pending` + `Insufficient memory` | RAM request exceeds allocatable headroom | Node resources, large init containers, inflated memory request |
| API rejects Pod due to quota | ResourceQuota admission | Namespace quota `used`/`hard`, defaulted requests/limits |
| API rejects due to LimitRange | Namespace policy | Min/max/default and request/limit ratios |
| Container Running but high latency | CPU throttling, I/O, app contention | CPU usage/throttled metrics, limits, thread pools |
| Container `OOMKilled` | Memory limit, heap/non-heap, peak usage | `lastState.reason`, memory metrics, heap flags |
| Pod `Evicted` | Node memory/disk pressure, priority | Pod/Node Events, usage vs. request |
| Pod Ready but HTTP 500 errors | App/dependency issue, not necessarily resources | Logs/traces, business metrics |
| HPA utilization very high | Low CPU request, metrics, or real load | Requests, current usage, target, HPA conditions |
| HPA not computing CPU utilization | Missing requests/metrics | Container resource requests, Metrics API, HPA status |
| Scale increases but Ready replicas stagnant | Scheduling/quota/image/startup | Events, node allocatable, rollout, probes |
| Sidecar makes Pod Pending | Sum of multiple container requests | Calculate effective Pod requests |
| Repeated startup `CrashLoopBackOff` | OOM, premature liveness, CPU throttle | Logs, Events, startupProbe, memory peak |
| Node has low CPU usage yet Pod unplaced | Scheduler uses allocated requests, not just usage | `describe node`, effective requests |
| Low requests yet frequent Pod evictions | Runtime memory overcommit | Usage vs. requests, priority, node pressure |
| `kubectl top` fails | Metrics API unavailable/RBAC | Check metrics provider, do not assume Pod failure |
| Changed Deployment resources but old Pods retain old specs | Rolling update incomplete | ReplicaSet revision, Pod UID, rollout status |
| Memory limit higher than node allocatable yet Pod scheduled | Requests lower than limit; placement ignores limits | Runtime risk, node memory/eviction |

### 20.1. Checklist for `Pending` Errors

```mermaid
flowchart TD
    A["Pod Pending?"] --> B{"FailedScheduling Event present?"}
    B -->|Yes| C["Read reason: CPU/memory, affinity, taints, volume"]
    C --> D{"Insufficient CPU/memory?"}
    D -->|Yes| E["Compare effective requests vs allocatable and allocated"]
    D -->|No| F["Check scheduling constraints/CSI"]
    E --> G{"Wrong quantity or requests too large?"}
    G -->|Yes| H["Fix manifest based on evidence / roll out"]
    G -->|No| I["Increase node capacity or adjust placement"]
    B -->|No| J["Check admission/quota, scheduler status, and Events"]
```

This is a reasoning sequence, not a single Kubernetes command that executes automatically across all clusters.

### 20.2. Checklist for `OOMKilled`

1. Identify the terminated Pod and container name.
2. Run `kubectl describe pod` to inspect `Last State`, `Reason`, exit code, and restart count.
3. Compare `limits.memory` against peak usage, JVM heap/native, or application data structures.
4. Check node memory pressure and other OOM/eviction events.
5. Determine whether a memory leak, high load, batch size, cache config, or recent release is involved.
6. Optimize or adjust memory limit/request based on data; do not blindly raise limits above node capacity.
7. Roll out safely and monitor OOMs, readiness, latency, and SLOs.

### 20.3. Checklist for CPU Throttling

1. Measure CPU usage, CPU limit, and throttling time/periods.
2. Correlate throttling periods with latency/throughput/timeouts.
3. Analyze thread counts, concurrency, GC, and CPU hotspots.
4. Verify whether CPU request reflects real load and whether the node has CPU contention.
5. Increase limits carefully or consider omitting CPU limits per policy, avoiding noisy neighbors.
6. Load test before/after and check HPA and node capacity.

**CPU usage of 300m on a 500m limit does not rule out throttling**: averaged metrics can hide brief multithreaded bursts. Conversely, low CPU usage does not prove the app is not blocked on I/O or locks.

---

## 21. Safe Resource Change Process

### 21.1. Before Making Changes

| Check | Question |
| --- | --- |
| Kubeconfig/context | Correct cluster and namespace? |
| Config owner | GitOps, Helm, Kustomize, operator, or manual operation? |
| Baseline usage | CPU P50/P95/peak, memory working set/peak, throttling, OOM? |
| Pod composition | Sidecars/init/native sidecars or Pod overhead present? |
| Namespace policies | Do LimitRange/ResourceQuota impose defaults or bounds? |
| Node allocatable | Is there headroom after increasing requests? |
| Rollout surge | Are there enough resources for old and new Pods to coexist? |
| HPA/VPA | Is another controller managing replicas/resources? |
| Application SLO | Impact on latency, error rate, throughput targets? |
| Recovery | Manifest rollback and health verification steps? |

### 21.2. During the Change

1. Edit resource requests/limits in the **managed manifest source**, not just ad-hoc edits on live objects.
2. Review the diff and API/admission constraints.
3. Apply in staging/lab with representative load.
4. Confirm new Pods schedule and become `Ready`.
5. Compare CPU, throttling, memory, OOM, and latency metrics before/after.
6. Verify HPA/ResourceQuota/Node allocations produce no unintended side effects.
7. Roll out to production per review policy and safe timing.
8. Document results and update the capacity model.

### 21.3. When Rollback Is Needed

If raising requests leaves new Pods `Pending`, reverting the Pod template to a suitable configuration can restore scheduling, **but do not arbitrarily lower requests below real demand** if doing so causes runtime memory pressure.

If increasing memory limits overcommits a node, evaluate total workload, quotas, and runtime usage before reverting. `kubectl rollout undo` can revert a Deployment Pod template to a retained revision, though it does not automatically restore node health, data, or changes outside the Deployment.

### 21.4. Lab Cleanup

Confirm the namespace is solely for this lab exercise:

```bash
kubectl config current-context
kubectl -n compute-lab get deployments,jobs,pods,services
kubectl -n compute-lab get persistentvolumeclaims
```

Delete specific named resources if you want to keep the namespace:

```bash
kubectl -n compute-lab delete deployment compute-web
kubectl -n compute-lab delete service compute-web
kubectl -n compute-lab delete job cpu-work
```

If you exclusively own the namespace and it contains no other data or workloads:

```bash
kubectl delete namespace compute-lab
```

**Do not run `delete namespace` on shared or production environments.** `kubectl get all` does not list every namespaced resource type, and deleting a namespace can destroy resources outside the lab scope.

---

## 22. Common Misconceptions

**"The scheduler checks the sum of CPU/memory limits to place Pods."**  
Not under the standard scheduling model. It checks **effective requests** and other constraints; limits apply primarily at runtime.

**"Setting a 100m request prevents the container from using more than 100m CPU."**  
False. A request is not a usage cap; CPU limits or capacity/runtime constraints limit actual consumption.

**"Setting a 500m CPU limit causes the container to be OOMKilled if it uses 700m CPU."**  
False. CPU can be **throttled**, not OOM-killed for exceeding CPU quota.

**"Memory limits just slow the app down like CPU limits."**  
False. Memory limits can lead to **OOM kill**, restarts, and service disruption.

**"Low node usage guarantees a Pod with large requests will schedule."**  
False. The scheduler uses allocated requests and node allocatable, not just instantaneous usage.

**"Setting a 128Mi memory request means Kubernetes reserves a fixed 128Mi block of physical RAM for the container."**  
Do not interpret it that way. A request is a scheduling reservation and part of eviction semantics, not a fixed physical pre-allocation across all nodes/runtimes.

**"If only limits are set, requests are always 0."**  
False. Defaulting/admission can set corresponding requests equal to limits or apply a LimitRange. Always inspect the live Pod.

**"Guaranteed means the Pod can never be evicted or OOM."**  
False. It is a QoS class, not immunity against memory, node, or application failures.

**"HPA target CPU 80% means 80% of CPU limit."**  
False for the standard CPU utilization metric. Utilization is calculated relative to the **request**.

**"A Pod with two app containers gets placed across two different nodes to balance load."**  
False. The scheduler places the **entire Pod** on one node; resource planning uses effective Pod requests.

**"Init containers are always summed with app containers when calculating requests."**  
Not for regular sequential init containers; effective request rules apply. Native sidecars have separate concurrency rules.

**"Increasing Job `backoffLimit` or liveness `failureThreshold` fixes OOM."**  
No. Fix memory sizing or the application itself.

**"CPU usage below the limit means zero throttling occurred."**  
False. Short bursts and averaged samples can hide throttling intervals.

**"Scaling replicas automatically gives the application more CPU on the cluster."**  
Not necessarily. New Pods must schedule and become Ready, and backends must handle the load; node capacity remains finite.

**"Editing requests is a metadata change that does not trigger a rollout."**  
False for standard Deployment Pod templates: changing resources typically creates a new revision and replaces Pods.

---

## 23. Self-Assessment Questions

**1.** How do `cpu: "500m"` and `cpu: "500"` differ?

**Answer:** `500m` is 0.5 CPU; `500` is 500 CPUs. Unit errors can prevent Pods from scheduling.

**2.** Is `memory: "1Gi"` equal to `memory: "1G"`?

**Answer:** No. `1Gi` = 1,073,741,824 bytes; `1G` = 1,000,000,000 bytes.

**3.** CPU request is 200m, CPU limit is 1 core, current usage is 600m. Does this violate the request?

**Answer:** No. Request governs scheduling and relative weight; usage can exceed request when CPU is available and limits are not exceeded.

**4.** A node has 400m CPU remaining by requests, and a new Pod requests 500m while node CPU usage is near 0. Will the scheduler necessarily place that Pod there?

**Answer:** No. The scheduler still treats the node as lacking sufficient CPU request capacity for the Pod, even though usage is low.

**5.** Memory request is 128Mi, limit is 512Mi; the process uses 300Mi. Will it necessarily be OOMKilled?

**Answer:** No, because exceeding **request** is not exceeding **limit**; outcomes also depend on node pressure and runtime conditions.

**6.** Memory limit is 256Mi, the container spikes above it and is killed. Which status field helps identify this?

**Answer:** `containerStatuses[].lastState.terminated.reason`, typically `OOMKilled`, alongside Events/logs and metrics.

**7.** Why does CPU throttling usually cause latency rather than killing the container?

**Answer:** CPU execution time can be restricted; exceeding memory limits can trigger an OOM kill.

**8.** Two app containers have requests `200m/128Mi` and `100m/64Mi`. What are the effective app requests?

**Answer:** 300m CPU and 192Mi memory before considering init containers, overhead, or other features.

**9.** A regular init container requests 1Gi memory, and app containers total 256Mi. What is the basic effective Pod memory request?

**Answer:** 1Gi, because the node must accommodate the init phase.

**10.** Can `podManagementPolicy` or native sidecars complicate request calculations?

**Answer:** Native sidecars are restartable init containers that continue running alongside app containers, requiring phase-based calculation; StatefulSet `podManagementPolicy` primarily controls Pod creation/deletion ordering and does not alter per-Pod resource formulas.

**11.** How do you check a Pod's QoS class?

**Answer:** Inspect `.status.qosClass`, e.g., `kubectl get pod NAME -o jsonpath='{.status.qosClass}'`.

**12.** Which QoS class typically applies when CPU requests=limits and memory requests=limits on all eligible containers?

**Answer:** `Guaranteed`, assuming all QoS conditions are met.

**13.** Why does HPA using CPU utilization require requests?

**Answer:** It needs a denominator to compute CPU usage/request. Without requests/metrics, utilization may not be computable.

**14.** Why can LimitRange cause a live Pod to have requests even if the source YAML omits them?

**Answer:** Admission/defaulting can inject default requests/limits during object creation.

**15.** Is a Pod creation rejected by ResourceQuota a `FailedScheduling` event?

**Answer:** No. Quota is an admission decision before or during object creation; `FailedScheduling` occurs when the scheduler cannot place an existing Pod object.

**16.** If increasing requests from 100m to 500m in a Deployment, what should be checked before rollout?

**Answer:** Node allocatable/allocated requests, quotas, replica count, `maxSurge`, and combined resources of old and new Pods coexisting.

**17.** Why can overly low requests trigger node memory pressure even though the scheduler placed all Pods?

**Answer:** Total actual usage can far exceed requests, creating overcommit when workloads grow memory concurrently.

**18.** If `kubectl top` returns Metrics API unavailable, can you conclude the Pod is receiving no CPU?

**Answer:** No. That is a metrics availability/RBAC issue; inspect Pod status/Events and other monitoring systems.

**19.** A Java app has `limits.memory: 512Mi` and `-Xmx512m`. Is this guaranteed safe?

**Answer:** No. Beyond heap, memory is needed for native allocations, metaspace, stacks, direct memory, and other overhead.

**20.** What criteria should guide choosing requests and limits?

**Answer:** Time-series usage and peak load metrics, QoS/SLO targets, node capacity, workload concurrency, multitenancy policies, and real rollout testing.

---

## 24. Summary and Further Reading

| Concept | Summary |
| --- | --- |
| **CPU request** | CPU amount used for placement and relative sharing weight under contention |
| **Memory request** | Memory budgeted for scheduling, involved in eviction semantics |
| **CPU limit** | Runtime may throttle when a container exceeds its CPU quota |
| **Memory limit** | Runtime/kernel may trigger OOM kill when exceeded |
| **Node allocatable** | Node resource budget available for Pods after reservations |
| **Pod effective requests** | Aggregated requests from containers/init/overhead per Kubernetes rules |
| **QoS** | Guaranteed, Burstable, BestEffort derived from resources |
| **LimitRange** | Default/min/max/ratio constraints on requests/limits in a namespace |
| **ResourceQuota** | Limits total declared resources in a namespace |
| **HPA** | Adjusts replicas from metrics; CPU utilization is based on requests |
| **VPA** | Can recommend/adjust sizing when installed and configured |
| **OOMKilled** | Container terminated due to memory issues under runtime conditions |
| **Evicted** | Pod removed from a node due to resource pressure/policies |
| **FailedScheduling** | Scheduler could not find a node satisfying requests and constraints |

### Checklist Workflow

```text
1. Measure application usage, peaks, and latency/SLOs
2. Choose CPU/memory requests reflecting load and placement needs
3. Choose limits based on memory headroom, CPU throttling, and policy
4. Check init/sidecars, QoS, LimitRange, and ResourceQuota
5. Calculate total requests during scaling and rolling updates with surge
6. Verify node allocatable and allocated requests
7. Deploy from source manifests; monitor Pending, OOM, throttling
8. Confirm readiness, HPA, business SLOs, and refine with metrics
```

**Conclusion:** Kubernetes uses **requests to plan where a Pod can run** and **limits to control resource consumption during container execution**. Insufficient CPU commonly manifests as contention and throttling; exceeding memory thresholds can cause OOM, while node overcommit can lead to eviction. Requests/limits are **declared resource contracts**, not usage metrics. Combining them with node allocatable, QoS, LimitRange/ResourceQuota, HPA, and an observation-driven sizing workflow helps workloads schedule cleanly, run stably, and reduce risks during rollouts and autoscaling.

### References

- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — Requests, limits, CPU/memory, and Pod resource semantics.
- [Resource Units in Kubernetes](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#resource-units-in-kubernetes) — CPU units and memory quantities.
- [Node Allocatable Resources](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/) — Reserving resources for system daemons.
- [Assign Memory Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/) — Memory requests/limits and OOM.
- [Assign CPU Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/) — CPU requests/limits and throttling.
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — Guaranteed, Burstable, and BestEffort.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — Defaults, min/max, and request/limit policies.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — Namespace budget limits.
- [Pod Scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) — Scheduler selection and placement.
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — Eviction under node resource pressure.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — HPA utilization and requests.
- [Vertical Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/vertical-pod-autoscale/) — VPA concepts and resource sizing.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rolling updates and Pod templates.
- [kubectl top](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_top/) — Usage metrics via the Kubernetes metrics API.
