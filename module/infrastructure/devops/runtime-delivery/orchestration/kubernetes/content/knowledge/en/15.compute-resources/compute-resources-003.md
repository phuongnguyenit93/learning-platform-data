# CPU Throttling, Memory Limits, and Causes of OOMKilled

## 1. The Problem: Pods Running Slowly, or Repeatedly Terminated

You deploy an API via a Deployment with enough replicas, and the Service shows Ready endpoints, yet response times suddenly spike. Sometimes `kubectl top` shows CPU hovering near the declared limit; in other cases, Pods restart shortly after starting and `kubectl describe pod` records `Last State: Terminated` with `Reason: OOMKilled`. Both symptoms relate to compute resources, yet they involve **different mechanisms and require different fixes**:

- **CPU throttling:** The kernel restricts how much CPU time a container receives when it exhausts its CPU limit quota. The process may stay Running without restarting, while requests or workers wait.
- **OOMKilled:** The process is terminated by the kernel when memory is constrained or under severe memory scarcity, typically stopping the container and allowing kubelet to restart it per policy.
- **Evicted:** The kubelet may remove a Pod because the node lacks resources; this is not the same event as a container being OOM-killed by its memory cgroup.

This lesson aims to **accurately distinguish signals, causes, and fixes** rather than raising limits by guesswork.

This lesson belongs to the **Compute Resources** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Understanding CPU, RAM, scheduling, Pod lifecycle, probes, Deployments, HPA, and observability supports deploying, updating, monitoring, and troubleshooting Kubernetes workloads under **desired state** and **safe operations**.

After this lesson, you will be able to:

1. Distinguish CPU/memory `requests` and `limits`, and read `m`, `Mi`, and `Gi` units correctly.
2. Explain CPU quota mechanics and identify throttling via metrics or cgroups.
3. Explain how memory limits are enforced by the kernel, why containers receive `OOMKilled`, and why exit code `137` alone is inconclusive.
4. Distinguish cgroup OOM, node memory pressure, kubelet eviction, and application-level `OutOfMemoryError`.
5. Use `kubectl`, metrics, Events, and container status to investigate, and select appropriate fixes for Java APIs, sidecars, and autoscaling.
6. Practice on a lab cluster with a CPU-bounded Pod and a Pod that **deliberately triggers OOM within a 64 MiB limit** without creating uncontrolled load on the cluster.

## 2. Requests and Limits Serve Different Roles

Kubernetes declares resources in `resources.requests` and `resources.limits` **per container**. The scheduler evaluates Pod placement from requests and Pod resource aggregation rules; kubelet/container runtime enforces resource limits when launching containers.

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "1000m"
    memory: "768Mi"
```

This is a **container spec snippet**, not a standalone manifest.

| Resource | `request` | `limit` |
| --- | --- | --- |
| **CPU** | Used for scheduling; sets CPU weight/share under contention | Typically enforced by the kernel via **CPU quota**; hitting quota causes throttling |
| **Memory** | Used for scheduling and Pod evaluation when node RAM runs low | Hard cap enforced by runtime/cgroup per environment; exceeding it can trigger **OOM kill** |
| **When the node has spare capacity** | Container can use CPU above request if permitted | CPU can still be throttled by its limit; memory remains bounded by its limit |
| **Under resource contention** | CPU request influences relative sharing; memory request factors into eviction priority | CPU is capped by quota; memory exceeding its cap can trigger a kill |

**Important:** `memory request` **is not a dedicated RAM region reserved exclusively by the kernel for the container**, and `cpu request` **does not lock a CPU core exclusively to one container**. They guide scheduler planning from desired state; enforcement depends on the node, cgroups, QoS, and resource type.

### 2.1. CPU and Memory Units

| Value | Interpretation |
| --- | --- |
| `cpu: "100m"` | 0.1 CPU (100 millicores) |
| `cpu: "500m"` | 0.5 CPU |
| `cpu: "1"` or `"1000m"` | 1 CPU |
| `memory: "128Mi"` | 128 mebibytes, 128 × 1,048,576 bytes |
| `memory: "1Gi"` | 1 gibibyte, 1,073,741,824 bytes |
| `memory: "1G"` | 1 decimal gigabyte, 1,000,000,000 bytes |
| `memory: "400m"` | **400 millibytes** in decimal suffix notation, not 400 MiB |

When configuring memory, deliberately use `Mi` or `Gi` to avoid confusing CPU's `m` suffix with memory. In YAML, quoting values helps readers identify resource quantities clearly.

### 2.2. The Scheduler Evaluates the Pod, Not Just One Container

Pods with multiple app containers/sidecars typically sum requests across concurrent containers. Regular init containers follow separate rules when determining Pod needs, as they run before app containers; native sidecars and Pod overhead also affect actual calculations. Therefore, **never compute multi-container Pod requests by reading only the primary container**.

Example of a Pod with two concurrent containers:

```text
web:      request 250m CPU, 256Mi RAM
sidecar:  request 100m CPU, 128Mi RAM
------------------------------------
Standard total: 350m CPU, 384Mi RAM
```

With `replicas: 8`, these containers alone demand a scheduling budget of roughly **2.8 CPUs** and **3 GiB RAM**, excluding overhead or init containers. Adding Pods does not conjure extra cluster resources: the scheduler still needs nodes with sufficient `allocatable` capacity.

## 3. How Does CPU Throttling Work?

CPU behaves differently from memory: if a container attempts to exceed its CPU limit, the kernel usually **does not kill the container** merely for demanding too much CPU. Instead, under standard Linux CPU quota enforcement, the kernel temporarily **pauses CPU allocation** for the process group once its period budget is exhausted, then resumes execution when a new period starts.

### 3.1. Example: 100m CPU With a Common Quota Period

Suppose a container sets `limits.cpu: "100m"` (0.1 CPU). With a common **100 ms** CFS quota period, the budget corresponds to about **10 ms of CPU time per 100 ms period**. A CPU-bound task can quickly burn through that budget and stay throttled for the remainder of the period.

```text
CPU limit: 100m
Illustrative period: 100 ms

0 ms         10 ms                              100 ms
| CPU runs  |──────── waiting for new quota ────────|
          throttled

Next period:
| CPU runs  |──────── waiting for new quota ────────|
```

This is a **simplified model** to explain quotas, not an exact execution schedule on every node. Period length and runtime enforcement depend on kernel/kubelet/cgroup configuration; multiple concurrent threads can burn quota faster than a single-threaded process.

```mermaid
flowchart LR
    A["CPU-bound app"] --> B["Demands CPU time"]
    B --> C{"Period CPU quota remaining?"}
    C -->|Yes| D["Kernel allows execution"]
    D --> B
    C -->|Exhausted| E["Throttling: wait for next period"]
    E --> C
```

Key takeaways:

- Throttling **can happen even when the node has idle CPU**, because a container limit is its own quota.
- Throttling typically increases request latency, stalls event loops, slows batch/GC work, or causes probe timeouts.
- CPU usage near the limit is a **suspicion signal**, not definitive proof; you need throttling counters and latency metrics.
- Removing the CPU limit avoids quota throttling for that container but **creates no extra physical CPU**, does not guarantee latency, and can impact neighboring workloads under contention.
- Under CPU Manager/dedicated CPU allocation rules or other operating systems, enforcement details may differ; verify the actual node configuration.

### 3.2. Does a CPU Request Prevent Throttling?

No. Suppose a container has `requests.cpu: 500m` and `limits.cpu: 500m`. The scheduler accounted for 0.5 CPU, yet if the process tries to consume 1 CPU's worth of compute, it can still hit its CPU limit and get throttled. Request governs node selection and contention sharing; **limit sets the CPU ceiling under active enforcement**.

Similarly, raising `requests.cpu` while **keeping `limits.cpu` unchanged** will not eliminate throttling if the app still hits the cap. Conversely, raising the limit on an already saturated node helps little if physical CPU is unavailable.

### 3.3. Key Metrics

In environments with Prometheus/cAdvisor or similar metric collectors, you may see:

| Metric/counter | Meaning | What must not be inferred directly |
| --- | --- | --- |
| `container_cpu_usage_seconds_total` | Cumulative CPU time used | Does not by itself prove throttling |
| `container_cpu_cfs_periods_total` | Recorded CFS quota periods | Not a request count |
| `container_cpu_cfs_throttled_periods_total` | Periods in which throttling occurred | Does not directly show percentage of latency affected |
| `container_cpu_cfs_throttled_seconds_total` | Total throttled time as counted by cgroup/exporter | Cannot be mapped one-to-one as wait time of a single HTTP request |
| `cpu.stat` in cgroup v2 | May expose `nr_periods`, `nr_throttled`, and `throttled_usec` | Paths, units, and read permissions depend on cgroup/runtime |

A **reference** PromQL query, valid only if your environment exports the metrics and labels:

```promql
sum by (pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="compute-lab", container!="", container!="POD"
  }[5m])
)
/
clamp_min(
  sum by (pod, container) (
    rate(container_cpu_cfs_periods_total{
      namespace="compute-lab", container!="", container!="POD"
    }[5m])
  ),
  1e-9
)
```

This ratio indicates the **fraction of periods that experienced at least one throttling event**, not "the container was locked out of CPU for X% of wall time" and not CPU utilization. Exporters, cgroup versions, and labels vary. Verify the counter exists before treating a zero value as absence of throttling.

## 4. Memory Limits and the OOMKilled Mechanism

Unlike CPU limits, **memory limits do not merely slow processes down**. On Linux, the container runtime typically configures a memory cgroup. If the process group's memory demand exceeds the limit and the kernel cannot reclaim enough memory within that scope, the kernel can invoke the **cgroup Out-Of-Memory (OOM) killer** and terminate one or more processes.

Kubernetes may report:

```text
State:          Waiting
  Reason:       CrashLoopBackOff
Last State:     Terminated
  Reason:       OOMKilled
  Exit Code:    137
Restart Count:  4
```

This is merely **illustrative output** for a restarting container; not every OOM produces this exact display. A container with `restartPolicy: Never` may stay in `Terminated` with `Reason: OOMKilled` and zero restarts. When a container is repeatedly killed and kubelet restarts it, `CrashLoopBackOff` describes the restart backoff delay, not the root cause.

### 4.1. What Counts Toward the Memory Limit?

Do not equate a memory limit with the application's heap size. Cgroup usage can include multiple categories of memory:

- Heap allocated by the application process (e.g., Java heap or Python allocations).
- Native/off-heap memory, direct buffers, mmap, and system libraries.
- Thread stacks, runtime metadata, JIT/compiler structures, and other buffers.
- Page cache and kernel-accounted cgroup memory regions; reclaimability depends on data type.
- Usage of child processes within the same container/cgroup per runtime management.

The kernel may reclaim part of the page cache before triggering an OOM kill; hence `working set` from metrics-server/cAdvisor **is not a perfect gauge** of exactly when OOM will occur. Examine the memory limit, growth curve, memory breakdown, and actual termination events.

### 4.2. Difference Between Memory Request and Limit

Example:

```yaml
resources:
  requests:
    memory: "256Mi"
  limits:
    memory: "512Mi"
```

The scheduler considers **256 MiB** of memory demand when selecting a node. At runtime, the app can grow past its request without necessarily being killed; **512 MiB** is the limit enforced on the container under normal operation. If many containers on a node simultaneously exceed their requests, the node can hit memory pressure even if every Pod was validly scheduled.

If a container **omits a memory limit**, it can consume more memory while still bounded by total node resources, other-level limits, and eviction/OOM mechanisms. Omitting a memory limit does not make a workload immune to running out of RAM.

### 4.3. OOMKilled Is Not the Same as Java `OutOfMemoryError`

For JVM applications:

- **`java.lang.OutOfMemoryError: Java heap space`** is generally a JVM exception when the heap cannot satisfy an allocation; the app may log the error, exit on its own, or keep running depending on configuration. Kubernetes **does not necessarily** record `Reason: OOMKilled`.
- **`OOMKilled`** is termination enforced by the kernel/system limit. The JVM may **not have time to flush a stack trace** before the process is killed.
- A container can OOM due to **native memory, direct buffers, thread stacks, metaspace, or page cache**, even before the heap reaches `-Xmx`.
- An application memory leak typically appears as memory climbing over time; an overly tight limit appears as kills even under normal load. The two issues require different fixes.

Do not fix `OOMKilled` by setting `-Xmx` equal to `limits.memory`: that leaves no room for off-heap memory and runtime overhead, often making things worse.

## 5. Distinguishing OOMKilled, Exit Code 137, Evicted, and Probe Failures

A stopped container does not automatically indicate insufficient RAM. **Inspect `reason`, Events, and resource trends together.**

| Signal | Commonly involved mechanism | Investigation notes |
| --- | --- | --- |
| `Terminated.reason: OOMKilled` | Kernel/runtime recorded an OOM kill | Cross-check `limits.memory`, memory metrics, and node events |
| `exitCode: 137` | Process received `SIGKILL` (128 + 9) | **Insufficient by itself to prove OOM**: may have been force-killed after grace period or for another reason |
| `Pod.status.reason: Evicted` | Kubelet chose to evict the Pod under node pressure | Check `describe pod`, node Conditions/Events, memory/disk/PID pressure |
| `CrashLoopBackOff` | Kubelet is backing off after repeated container exits/restarts | Inspect `lastState.terminated.reason`, logs, and Events |
| `Liveness probe failed` followed by restart | Kubelet terminated the container due to liveness | Could be app hang, CPU throttling/timeouts, or misconfigured probe; do not assume OOM |
| `Error` / other exit code | Process exited itself or runtime reported an error | Inspect logs, entrypoint, dependencies, permissions, and config |
| `ContainerCreating`/`Pending` | Not yet running successfully | Inspect scheduling, image pull, volumes, admission; cannot conclude app OOM yet |

### 5.1. Container OOM vs. Node OOM

**Container/cgroup OOM:** Memory demand exceeds the cgroup limit; the kernel can kill processes in that cgroup even when the node still has free memory. This is common when `limits.memory` is too low.

**Node memory pressure:** Multiple processes/Pods consume RAM together, and the kubelet may start evicting Pods to free resources. If a node-level OOM occurs before eviction frees enough RAM, the kernel may kill processes under node OOM mechanics. Pod-level observations may look different from a single cgroup OOM.

```mermaid
flowchart TD
    A["Container/Pod issue"] --> B{"Is the process still running?"}
    B -->|Yes, but slow| C["Check CPU throttling, latency, node CPU contention"]
    B -->|No| D{"Container terminated reason?"}
    D -->|OOMKilled| E["Check memory limit, cgroup, increase memory"]
    D -->|Error / other exit 137| F["Check SIGTERM/SIGKILL, probes, logs, rollout"]
    D -->|Pod Evicted| G["Check MemoryPressure/DiskPressure, kubelet eviction"]
    E --> H["Fix root cause and retest"]
    F --> H
    G --> H
```

### 5.2. QoS and Eviction

Pods are classified into QoS classes `Guaranteed`, `Burstable`, or `BestEffort` based on CPU and memory requests/limits per Kubernetes rules:

- **Guaranteed:** All relevant containers declare CPU/memory requests and limits, with each request equal to its limit per QoS rules.
- **Burstable:** Declares some requests/limits without satisfying Guaranteed criteria.
- **BestEffort:** Declares no corresponding CPU/memory requests or limits.

QoS influences how kubelet/kernel handle resource shortages, yet **Guaranteed does not mean a Pod cannot be OOM killed** when it exceeds its own memory limit. Pod Priority and usage above requests can also affect eviction order. On an overloaded node, changing QoS alone without addressing memory growth is not a fix.

## 6. Observability: From kubectl to Metrics and Cgroups

### 6.1. Check Real Context, Pods, and Containers First

In an environment you are authorized to manage, substitute `LAB_CONTEXT`/`compute-lab` or the appropriate Pod name:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT -n compute-lab get pods -o wide
kubectl --context LAB_CONTEXT -n compute-lab describe pod memory-oom
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom -o yaml
kubectl --context LAB_CONTEXT -n compute-lab get events --sort-by=.metadata.creationTimestamp
```

`describe pod` reveals requests/limits, container `Last State` history, restart count, scheduler/node info, and Events. `get pod -o yaml` gives exact status fields, though it may contain sensitive metadata/env vars in poorly written production manifests; **review output before sharing**.

### 6.2. Extracting Termination Status With JSONPath

For a single-container Pod like the lab example:

```bash
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom -o jsonpath='{.status.containerStatuses[0].state.terminated.reason}{" exitCode="}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
```

If the container is running again, `.state.terminated` may be absent; check `.lastState.terminated.reason`. With multiple containers, do not assume `[0]` is always the app container you want: select the container by name and match `containerStatuses[].name`.

To view logs:

```bash
kubectl --context LAB_CONTEXT -n compute-lab logs pod/memory-oom -c allocator --tail=80
kubectl --context LAB_CONTEXT -n compute-lab logs pod/memory-oom -c allocator --previous --tail=80
```

`--previous` only works when the Pod still retains logs from a **prior container run**; if no restart occurred, the command may error. A kernel OOM kill can cut off a process instantly, so application logs may not hold an obvious explanation.

### 6.3. `kubectl top` Is Useful but Insufficient

```bash
kubectl --context LAB_CONTEXT -n compute-lab top pod --containers
kubectl --context LAB_CONTEXT top nodes
```

`kubectl top` requires the Metrics API/metrics-server and reflects sampled point-in-time usage; **it does not directly expose CFS throttling counters or exact memory peaks at the instant of OOM**. If the cluster reports `Metrics API not available`, that indicates missing metrics collection tooling, not evidence that the Pod is healthy or broken.

Correlate together:

- CPU usage (cores/millicores) and **throttled periods/time** over time.
- Memory working set/usage, pre-OOM growth curve, container limits, and restarts.
- P95/p99 latency, timeout rate, throughput, and application garbage collection.
- Node `Allocatable`, `MemoryPressure`, `DiskPressure`, co-located Pod count, and newly scheduled Pods.

Prometheus setups may expose `container_memory_working_set_bytes`, `container_memory_usage_bytes`, `container_cpu_usage_seconds_total`, and terminated reason metrics from kube-state-metrics. Metric names, labels, and availability vary by environment; do not assume every cluster runs Prometheus.

### 6.4. Inspecting Cgroups When Permitted

On Linux/cgroup v2 nodes, some containers allow viewing metrics such as:

```bash
kubectl --context LAB_CONTEXT -n compute-lab exec pod/cpu-bound -c worker -- cat /sys/fs/cgroup/cpu.stat
```

Fields may include `nr_periods`, `nr_throttled`, and `throttled_usec`. If the node uses cgroup v1, some environments place counters at:

```bash
kubectl --context LAB_CONTEXT -n compute-lab exec pod/cpu-bound -c worker -- cat /sys/fs/cgroup/cpu/cpu.stat
```

Paths and read permissions are **not guaranteed to be identical** across runtimes, kernel versions, and container policies. Do not request `privileged` access or host cgroup mounts just to gather lab data; use available metrics if paths are inaccessible.

In cgroup v2, `memory.current`, `memory.max`, and `memory.events` can help distinguish usage, limits, and `oom_kill` counters; again, read permissions and runtime mount layouts depend on the environment. Use for controlled investigation rather than concluding from a single snapshot.

## 7. How to Fix Causes of Throttling and OOMKilled

### 7.1. When CPU Throttling Is High

1. **Verify real throttling:** throttled period ratio, CPU usage near limit, latency, and when requests/GC slow down.
2. **Measure CPU demand:** distinguish legitimate short bursts from infinite CPU loops, unoptimized algorithms, excessive thread counts, or new load.
3. **Evaluate the limit:** if nodes have headroom and SLOs justify it, raise the CPU limit or consider omitting the CPU limit per organizational policy; keep reasonable requests.
4. **Evaluate request/scheduling:** if nodes are saturated, raising limits will not resolve real CPU scarcity. Adjust requests, Pod distribution, node capacity, or autoscaling.
5. **Monitor after changes:** verify latency, throttling, throughput, CPU cost, and impact on neighboring Pods.

Do not assume a high throttle rate always degrades SLOs. A latency-insensitive batch Pod may tolerate a low CPU limit, whereas an interactive API needs headroom for short bursts. Let business metrics guide the decision.

### 7.2. When a Container Is OOMKilled

1. **Verify the reason:** `OOMKilled` in `containerStatuses` or cgroup/node evidence; do not rely solely on exit 137.
2. **Check current bounds:** what is the memory limit, is the memory request too low, and did `LimitRange` or admission alter the spec?
3. **Inspect the memory curve:** steady upward growth suggests a leak/unbounded cache; spikes correlated with requests/concurrency suggest bursts or large file reads.
4. **Break down memory layers:** heap, native, direct buffers, page cache, thread count, allocator, sidecars, init/startup memory.
5. **Fix code and config:** bound queues/buffers, reduce concurrency, stream instead of buffering entire files, fix leaks, tune GC/heap, and adjust limits only if genuinely warranted.
6. **Check the node:** ensure enough RAM for the new replica count without pushing nodes into `MemoryPressure` and hurting other workloads.
7. **Controlled rollout:** update manifests/Helm/GitOps, and track restart count, peak memory, p99 latency, application errors, and cost.

Raising `limits.memory` can help a container lacking headroom, yet it can also let **co-located Pods exceed node capacity**. If an unpatched leak exists, a higher limit merely delays the next OOM.

### 7.3. For Java Applications

Example **container spec snippet** for a Java API with a 1 GiB memory limit:

```yaml
containers:
  - name: api
    image: your-registry/java-api:1.0.0
    env:
      - name: JAVA_TOOL_OPTIONS
        value: "-XX:MaxRAMPercentage=60.0"
    resources:
      requests:
        cpu: "250m"
        memory: "512Mi"
      limits:
        cpu: "1000m"
        memory: "1Gi"
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: http
      periodSeconds: 5
      failureThreshold: 24
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 5
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 10
```

This snippet **is not a standalone runnable manifest**; the image and endpoints are illustrative and must exist in a real application. With modern container-aware JVMs, `MaxRAMPercentage=60.0` caps the heap relative to RAM detected by the JVM, leaving budget for metaspace, thread stacks, direct buffers, JIT, and native memory. This is **not an optimal rule for every Java service**: profile your workload and verify JDK version, cgroup support, whether `-Xmx` is already set elsewhere, thread counts, and how the container runtime reports memory limits.

If `java.lang.OutOfMemoryError` appears, examine JVM logs and the OOME subtype; if `OOMKilled` occurs without a stack trace, analyze cgroup/container memory. Heap dumps can contain sensitive data and grow very large, requiring proper storage, access controls, and retention policies; never dump heaps onto a nearly full ephemeral filesystem just for debugging.

### 7.4. Connection to HPA and Probes

Standard CPU-based HPA utilization is computed relative to **CPU requests**, not CPU limits. If requests are set too low, the percentage can look very high even when absolute CPU consumption is modest; if requests misrepresent demand, scaling behaves erratically. HPA does not raise per-container CPU limits, and adding replicas does not fix per-replica memory leaks or tight limits.

CPU throttling can cause **liveness/readiness timeouts**. If liveness kills a container after repeated timeouts, the Pod can restart even though it **did not OOM**. Do not simply raise `failureThreshold` or disable probes; inspect CPU quota, CPU contention, probe handlers, startup delays, and actual request-serving health.

## 8. Safe Lab: Observing CPU Throttling and Controlled OOMKilled

This lab intentionally demonstrates **two resource behaviors**:

1. Pod `cpu-bound` runs a CPU-bound loop under `limits.cpu: 100m` to observe CPU quota/throttling.
2. Pod `memory-oom` gradually allocates memory until exceeding `limits.memory: 64Mi` to observe `OOMKilled`. The Pod uses `restartPolicy: Never` and `activeDeadlineSeconds` to prevent infinite restarts.

**Use only kind/minikube or a dedicated test cluster.** Never run on production, nodes shared with real workloads, or environments containing sensitive data. The manifest's resource caps keep the lab from consuming unbounded CPU/RAM on standard Linux Kubernetes nodes. These low numbers are strictly for training.

### 8.1. Verify Context and Namespace

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace compute-lab
```

Replace `LAB_CONTEXT` with your verified context. If `compute-lab` already exists with someone else's resources, choose a separate name and replace it consistently across manifests and commands. Do not delete a shared namespace just to reuse the lab name.

### 8.2. Create a CPU-Limited Pod

Save the following as `compute-cpu-demo.yaml` on your lab machine:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: compute-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: cpu-bound
  namespace: compute-lab
  labels:
    app: cpu-bound
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 300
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
      args:
        - |
          echo "CPU-bound test started (max 5 minutes)"
          while :; do :; done
      resources:
        requests:
          cpu: "25m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "32Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

The Pod runs only a shell built-in loop, writes no files, and needs no API token or host privileges. `activeDeadlineSeconds: 300` caps Pod active lifetime; after about 5 minutes the Pod transitions to Failed due to deadline. To repeat after completion, **create a fresh lab Pod deliberately** rather than changing policies or forcing container restarts on a shared cluster.

Apply and observe:

```bash
kubectl --context LAB_CONTEXT apply -f compute-cpu-demo.yaml
kubectl --context LAB_CONTEXT -n compute-lab get pod cpu-bound -o wide
kubectl --context LAB_CONTEXT -n compute-lab describe pod cpu-bound
kubectl --context LAB_CONTEXT -n compute-lab top pod cpu-bound --containers
```

`top` works only when Metrics API is available. While `cpu-bound` is running, CPU usage can approach `100m`; **looking at that number alone cannot confirm throttling**. If cgroup mounts permit reading, run the check twice a short interval apart:

```bash
kubectl --context LAB_CONTEXT -n compute-lab exec pod/cpu-bound -c worker -- cat /sys/fs/cgroup/cpu.stat
```

On cgroup v2, `nr_throttled` and `throttled_usec` can increment as the shell tries to exceed quota. If the path does not exist, check the cgroup v1 option in Section 6.4 or use the cluster's metric exporter; **do not grant privileged access** to force reading metrics. On real nodes using different quota enforcement, counter increments are not guaranteed to be identical.

### 8.3. Intentionally Trigger OOM Within a Very Small Memory Limit

**This step intentionally causes the kernel to kill the process.** Run it only on a lab cluster while understanding that Pod `memory-oom` **performs no useful work**. Create `compute-oom-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-oom
  namespace: compute-lab
  labels:
    app: memory-oom
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 300
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: allocator
      image: python:3.12-alpine
      command: ["python", "-u", "-c"]
      args:
        - |
          import time
          blocks = []
          print("Bounded memory test started")
          while True:
              blocks.append(bytearray(b"x" * (4 * 1024 * 1024)))
              print("Allocated another block")
              time.sleep(0.2)
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "64Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Inside the container, Python holds 4 MiB byte arrays in a list, so memory demand climbs deliberately. Upon crossing the **64 MiB** cgroup limit, the kernel normally terminates the process and container status records `OOMKilled`. `restartPolicy: Never` prevents an allocate–OOM–restart loop; `activeDeadlineSeconds` adds an upper time cap. This experiment assumes **Linux/cgroup memory limit enforcement**; on differently configured runtimes or clusters, observations may vary.

```bash
kubectl --context LAB_CONTEXT apply -f compute-oom-demo.yaml
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom --watch
```

Press `Ctrl+C` to stop the **watch command**, not the Pod. Wait until the container terminates, then inspect:

```bash
kubectl --context LAB_CONTEXT -n compute-lab describe pod memory-oom
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom -o jsonpath='{.status.containerStatuses[0].state.terminated.reason}{" exitCode="}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
kubectl --context LAB_CONTEXT -n compute-lab logs pod/memory-oom -c allocator --tail=30
kubectl --context LAB_CONTEXT -n compute-lab get events --sort-by=.metadata.creationTimestamp
```

Expect `reason=OOMKilled` and typically `exitCode=137`. If you see only `Pending`/`ImagePullBackOff`, resolve image/scheduling first and **do not conclude OOM occurred**. If `activeDeadlineSeconds` expires before enough memory is allocated, the Pod may record `DeadlineExceeded` instead of `OOMKilled`; inspect status and node. `kubectl top` may miss the memory peak because the process is killed quickly.

### 8.4. Comparing Signals of the Two Pods

| What you observe | `cpu-bound` | `memory-oom` |
| --- | --- | --- |
| Key configuration | CPU limit `100m` | Memory limit `64Mi` |
| Intentional behavior | Process continuously demands CPU | Process allocates RAM incrementally |
| Typical effect | Runs slowly due to throttling, stays Running | Container killed by kernel upon exceeding limit |
| Pod phase | May stay Running until active deadline expires | Typically Failed with container `OOMKilled` |
| Confirmation metrics | CFS throttling counters / CPU latency | Container terminated reason, memory limit/cgroup evidence |
| Remediation in real apps | Measure CPU usage/latency, adjust limit/capacity/code | Analyze memory usage, heap/native/queues/leaks, adjust limit if warranted |

**Do not draw the conclusion "raising all limits to maximum is best."** Higher CPU limits can reduce throttling on idle nodes while increasing contention on busy nodes; larger memory limits can shift OOM from a container to the node if requests/scheduler do not reflect the higher demand.

### 8.5. Cleanup

Delete the namespace only if **you created `compute-lab` and it holds no other people's workloads**:

```bash
kubectl --context LAB_CONTEXT get namespace compute-lab
kubectl --context LAB_CONTEXT -n compute-lab get pods -o wide
kubectl --context LAB_CONTEXT delete namespace compute-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/compute-lab --timeout=120s
```

If the namespace is shared, delete only **the two lab Pods `cpu-bound` and `memory-oom`** after verifying ownership. This lab creates no PVCs, Secrets, or cloud resources; local YAML files are not deleted by these commands.

## 9. Runbook for Slow or Continuously Restarting Pods

### 9.1. First Question: Slow or Being Killed?

| Symptom | Check first | Analysis direction |
| --- | --- | --- |
| Pod Running but p99 latency rising | CPU usage/limits/throttling, threads/GC, node saturation | Find quota bottleneck or CPU-bound app |
| CPU usage near limit for extended periods | Throttled periods/time, latency, request count | Do not assume high CPU usage always equals throttling |
| Memory climbs then container `OOMKilled` | Limit, working set, native/heap/cache, threads, pre-kill logs | Check for leaks, unbounded buffers, or undersizing |
| `CrashLoopBackOff` with `Last State: OOMKilled` | Memory limit and prior run usage | Fix the source of memory growth rather than just restarting |
| `CrashLoopBackOff` with `Last State: Error` | Entry point, exceptions, config, liveness, probes | Do not assume OOM |
| Exit code `137`, reason not OOMKilled | Grace period, force kill, node/kubelet Events | Conclude from reason and Events, not code 137 alone |
| Pod `Evicted` | Node MemoryPressure/DiskPressure/PIDPressure | Inspect node and requests/priority, not just Pod limits |
| Deployment rollout stalled on unready Pods | CPU throttling hurting startup/probes, OOM, or image/config | `describe deployment`, Pod status, probe Events |
| Many Pods on the same node slow | Node CPU saturation, resource contention, daemon overhead | `top node`, `describe node`, placement, HPA/Cluster Autoscaler |

### 9.2. Low-Impact Evidence-Gathering Commands

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n compute-lab get pods -o wide
kubectl --context LAB_CONTEXT -n compute-lab describe pod POD_NAME
kubectl --context LAB_CONTEXT -n compute-lab get pod POD_NAME -o yaml
kubectl --context LAB_CONTEXT -n compute-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n compute-lab top pod --containers
kubectl --context LAB_CONTEXT top nodes
```

`POD_NAME` is a placeholder to replace with a real Pod. Do not run `kubectl exec`/debug into production apps without authorization and justification; those actions can add load or expose process environments. If Metrics API is unavailable, note the gap and use existing Prometheus/logs/Events.

### 9.3. Evaluate Before Raising Requests or Limits

1. Identify the controller owning the Pod: Deployment, StatefulSet, DaemonSet, Job, or standalone Pod. **Do not patch only a running Pod** if the controller will replace it and overwrite the change.
2. Check `LimitRange`/`ResourceQuota` in the namespace and requests/limits across all containers, including sidecars.
3. Check node allocatable, affinity/taints, and running Pod count; higher requests may leave new Pods `Pending`.
4. For CPU, estimate peak/bursts and test on a small slice; for memory, verify peaks, GC, and actual allocation profiles.
5. Update the **desired-state source** (GitOps/Helm/manifests per process), review, then roll out safely.
6. Monitor actual outcomes: app metrics, throttling, OOM/restarts, node pressure, and impact on other workloads.

On real clusters, **bulk-deleting Pods to reset state** fixes nothing; once the controller recreates the Pods, resource failures will recur if manifests/configs remain unchanged.

## 10. Pitfalls to Avoid

### 10.1. "Container uses 100m CPU, so is it throttled?"

Not necessarily. `100m` from `kubectl top` is average usage over a sampling window; confirming throttling requires checking the CPU limit and throttling counters. The process may simply only need 100m and not demand more CPU.

### 10.2. "Does a 256Mi memory request mean the container can never use over 256Mi?"

No. Requests are used for scheduling and eviction semantics. With a 1Gi limit, the container can consume more than 256Mi without hitting its limit, though total Pod/node demand must still be managed.

### 10.3. "Does OOMKilled always mean a code memory leak?"

No. An overly low memory limit, traffic spikes, large dataset loads, high thread counts, native memory, caches, or startup bursts can all trigger OOM. A memory leak is one **hypothesis** that must be verified with profiles/metrics.

### 10.4. "Does exit code 137 prove the container OOMed?"

No. 137 normally indicates `SIGKILL`; a process may have been killed after exceeding its grace period, by an operator action, or for another reason. Inspect `Reason`, `Last State`, and Events.

### 10.5. "Will setting huge CPU limits boost throughput everywhere?"

No. On saturated nodes, raising limits adds no physical cores and can slow down neighboring Pods. Combine request sizing, capacity, HPA, scheduling, and application optimization.

### 10.6. "If JVM heap is smaller than the memory limit, can it definitely not be OOMKilled?"

No. Memory also includes direct buffers, metaspace, thread stacks, native allocations, JIT, memory mappings, and cgroup-accounted page cache.

### 10.7. "Can a Guaranteed Pod never OOM?"

No. QoS affects resource-shortage handling; a container is still killed if it exceeds its own memory limit.

### 10.8. "Will HPA automatically solve every OOMKilled?"

No. Scaling replicas can reduce per-Pod load in some applications, but it will not fix memory leaks, bad JVM settings, or overly low startup limits. HPA uses request-based metrics and still depends on readiness, metrics APIs, replica limits, and node capacity.

### 10.9. "Is raising liveness timeouts enough to hide slow Pods?"

No. Probes may reflect symptoms of CPU throttling or GC pauses. Raising timeouts without fixing the root cause leaves the app with poor latency or eventual OOM.

### 10.10. "Can a single memory working-set chart prove exactly why OOM happened?"

No. Metrics have sampling intervals, working set is an approximation, and cgroups track multiple memory categories. Cross-check limits, status reasons, cgroup events, logs/runtime, and memory growth sources.

## 11. Self-Check Questions and Summary

1. **A container has `requests.cpu=250m`, `limits.cpu=500m` and wants to use 1 CPU continuously.** What can happen? CPU quota may throttle it because demand exceeds its limit, even though the scheduler weighted it by its request.
2. **Why can a CPU limit increase latency even when the node has spare CPU?** Because the quota belongs to the container/cgroup, not solely to total idle CPU on the node.
3. **A container has `requests.memory=128Mi` and `limits.memory=256Mi`, using 200Mi.** Must it be `OOMKilled`? No; usage is below the limit (assuming normal conditions). Request is not a hard cap.
4. **`kubectl describe pod` records `OOMKilled` yet JVM logs show no `OutOfMemoryError`.** Is that a contradiction? No; the kernel can kill the process before the JVM logs an exception.
5. **Does Pod `Evicted` mean the container exceeded `limits.memory`?** No. Check node pressure and the eviction reason.
6. **Is exit code 137 enough to confirm a cgroup OOM?** No; check `terminated.reason` and supporting evidence.
7. **Which metric best identifies CPU throttling?** Throttled periods ratio or throttling counters from cgroup/cAdvisor, correlated with CPU usage and latency.
8. **Why can a Java service with a 600Mi heap still OOM under a 768Mi limit?** Because off-heap memory, thread stacks, metaspace, and other non-heap regions consume RAM.
9. **What risk arises from raising memory limits across all replicas?** Total RAM usage may exceed node headroom, causing memory pressure/eviction or shifting the failure to the node.
10. **A Pod has a 100m CPU limit and `kubectl top` shows 90m CPU. Can you conclude there is no throttling?** No. Average usage does not replace throttling counters and burst behavior.
11. **Does HPA CPU target utilization typically use request or limit?** Usually the container/Pod CPU request per metric configuration, not the CPU limit.
12. **When `OOMKilled` happens repeatedly, what is a sustainable fix?** Identify the source of memory growth, profile the app, set requests/limits from measurements, verify node capacity, and roll out from the desired-state source.

### Key Takeaways

- **CPU request ≠ CPU limit:** requests serve scheduling/sharing; limits can enforce quota throttling even on idle nodes.
- **Memory request ≠ RAM cap:** exceeding memory limits can trigger cgroup OOM and `OOMKilled`; low requests affect scheduling/eviction.
- **`OOMKilled`, `Evicted`, and exit `137` are three different signals:** use `Reason`, Events, logs, and node conditions to tell them apart.
- **`kubectl top` alone is insufficient for diagnosis:** you need throttling counters, memory trends, `containerStatuses`, and application metrics.
- **The JVM uses multiple memory regions outside the heap**; configure `-Xmx`/`MaxRAMPercentage` with headroom and verify with real measurements.
- **Raising limits does not fix leaks or node scarcity**, and HPA does not replace profiling.
- **Run OOM experiments only in bounded lab clusters**, never deleting production Pods or system agents to test.

When troubleshooting Kubernetes compute resource issues, start with three questions: **is the container waiting for CPU, being kernel-killed for memory, or being evicted by the kubelet due to node pressure?** The answer determines whether to tune quotas, fix memory allocation, or improve scheduling and cluster-level capacity.
