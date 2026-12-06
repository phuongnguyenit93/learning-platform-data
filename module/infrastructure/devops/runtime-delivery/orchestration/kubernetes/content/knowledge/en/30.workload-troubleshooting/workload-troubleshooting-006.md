# OOMKilled, CPU Throttling, and Resource Limit Troubleshooting

> **Chapter:** Workload Troubleshooting
>
> **Context:** Kubernetes workloads are maintained toward desired state, yet Pods can repeatedly restart, process slowly, or fail to reach desired ready replicas due to resource configuration. This lesson connects signals across Pods, Deployments, Services, scheduling, autoscaling, and system observability to pinpoint root causes, reduce service impact, and apply safe changes.

## 1. Objectives and Symptom Overview

After this lesson, learners will be able to:

1. Explain the differences between **OOMKilled**, **CPU throttling**, **Pod Evicted**, and **CrashLoopBackOff**.
2. Distinguish the role of **CPU/memory requests** in scheduling from **CPU/memory limits** at runtime.
3. Combine Pod status, Kubernetes events, pre-restart logs, cgroup counters, and metrics to diagnose incidents.
4. Select an evidence-based remediation: fix the application, adjust requests/limits, tune autoscaling, improve probes, or resolve node resource shortages.
5. Verify workload recovery and commit changes through a safe deployment workflow.

The running example throughout is Deployment **checkout-api** in namespace **shop**. The system can exhibit three symptoms:

- A Pod restarts with **last terminated reason = OOMKilled**; Ready replicas drop and the Service occasionally returns 503.
- Containers do not crash, yet p99 response latency climbs after setting a **low CPU limit**; **CFS throttling** counters increase.
- New Pods stay **Pending** after a rollout or HPA scale-up, even though existing containers are not overloaded: the scheduler cannot find a node with enough capacity under **requests** or scheduling constraints.

All three phenomena can coexist while requiring different fixes. Never look solely at Running Pod counts or blindly raise limits and assume the problem is solved.

### Quick Identification Table

| Phenomenon | Common Symptom | Mechanism / Signals to Check |
| --- | --- | --- |
| **OOMKilled** | Container is terminated, often showing exit code **137** and reason **OOMKilled** in the latest termination | Kernel OOM kill due to memory/cgroup pressure; cross-reference memory limit, node pressure, events, memory usage |
| **CPU throttling** | Container remains Running yet responds slowly, latency rises, queues grow, probes may time out | Cgroup CPU quota caps CPU time available per period; inspect CPU usage, throttled periods, p95/p99 |
| **Evicted** | Pod is in Failed state with reason **Evicted**, accompanied by a node resource shortage message | Kubelet actively reclaims the Pod due to node pressure, potentially involving memory/disk/PIDs |
| **CrashLoopBackOff** | Kubernetes extends the backoff delay between restart attempts | **Restart retry waiting state**, not a root cause; inspect last termination reason and logs |
| **Pending / FailedScheduling** | Pod is not assigned to a node, or cannot allocate sufficient resources | Scheduler evaluates CPU/memory requests, taints/tolerations, affinity, topology, quota, PVC |
| **Liveness probe failed** | Pod restarts per probe policy, potentially with exit code 137 if SIGKILLed after grace period | Inspect events and probe timeouts; **137 alone does not prove OOMKilled** |

**Key point:** exit code 137 means the process was terminated by **SIGKILL** (128 + 9). An OOM kill is one reason this code can appear; a process can also be SIGKILLed for other reasons. Read **reason** and kernel/kubelet evidence whenever available.

## 2. Requests, Limits, and What Is Actually Guaranteed?

Kubernetes lets each container declare **resources.requests** and **resources.limits**. They serve two different stages.

| Attribute | CPU | Memory |
| --- | --- | --- |
| **Request** | Used by the scheduler to evaluate Pod placement on nodes; influences CPU share during contention | Used by the scheduler to verify node fit; factors into QoS/eviction |
| **Limit** | Runtime uses CFS/cgroup quota to cap CPU time; exceeding demand causes **throttling** | Cgroup sets the memory ceiling charged to the container; exceeding it when reclaim fails can trigger **OOM kill** |
| **Sign of shortage** | Latency, queuing, CPU throttling, or contention | Restarts/OOMKilled or node memory pressure and eviction |
| **Auto-restarts when exceeded?** | No, a CPU limit itself does not kill the container | Possible, if the kernel OOM killer selects a process in the cgroup |

Example container resources section:

~~~yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
~~~

- **250m CPU** is 0.25 logical CPU as a scheduling request; **500m** is a CPU quota equivalent to 0.5 CPU at execution time.
- **256Mi memory request** is used in scheduling math. At runtime, actual memory usage may exceed the request; exceeding the request **does not itself cause OOMKilled**.
- **512Mi memory limit** is the cap on memory charged to the container's cgroup, not merely the heap or RSS of a single process.
- When sidecars, init containers, or multiple Pods share a node, evaluate the resource budget of the **entire workload/node**, rather than looking at one container in isolation.

**The scheduler relies on requests**, so a Pod can stay Pending even when a dashboard shows idle memory on nodes: the sum of requests of already-placed Pods plus scheduling constraints may leave no room. Conversely, the scheduler can place Pods whose combined **limits** exceed node capacity; if they simultaneously consume high memory, the node can experience memory pressure.

### How Does QoS Class Affect Behavior?

- **Guaranteed:** in every container, both CPU and memory specify requests and limits, and each request equals its limit.
- **Burstable:** CPU or memory requests/limits are configured without meeting the Guaranteed criteria.
- **BestEffort:** no CPU or memory requests/limits are specified.

QoS influences prioritization during node resource shortages and OOM score adjustment, yet **Guaranteed does not grant immunity from OOM at the container's own memory limit**. Kubelet eviction also factors in Pod priority, usage exceeding requests, and resource conditions; do not reduce all eviction behavior solely to QoS.

### Connection to HPA and Autoscaling

When an HPA computes CPU utilization as a percentage of request, the container/Pod-level formula conceptually is:

~~~text
CPU utilization (%) ≈ CPU usage / CPU request × 100
~~~

For instance, if an app uses **200m** on average with a **250m** request, utilization is near **80%**. Setting a request too low inflates utilization and triggers HPA prematurely relative to capacity planning; setting it too high restricts scheduling. Setting a CPU limit too low can prevent requests from being served fast enough **even as HPA scales out**. HPA does not fix memory leaks, bad heap settings, or dependency bottlenecks.

## 3. OOMKilled: Mechanism, Signals, and How to Distinguish

**OOM (Out Of Memory)** occurs when a memory allocation cannot be satisfied under kernel/cgroup policy. On Linux, container memory limits are typically enforced via the memory cgroup. When the cgroup hits its limit and the kernel cannot reclaim enough memory, a process can be terminated by the OOM killer. Kubernetes records that termination in **containerStatuses.lastState.terminated**, typically with reason **OOMKilled**.

~~~mermaid
flowchart TD
    A["Workload allocates memory"] --> B{"Cgroup memory near / over limit?"}
    B -->|Yes| C["Kernel attempts memory reclaim"]
    C --> D{"Enough reclaimed?"}
    D -->|No| E["OOM kill process"]
    E --> F["Container exits / kubelet records reason"]
    F --> G["Restart per restartPolicy and Pod controller"]
    B -->|No| H{"Node under memory pressure?"}
    H -->|Yes| I["Kubelet may Evict Pod; node-level OOM can also occur"]
    H -->|No| J["Continue monitoring trends and application"]
~~~

Separate two branches during investigation:

1. **Container/cgroup OOM:** memory charged to the container approaches its limit, triggering OOM at that ceiling. Causes include higher load, memory leaks, caches, JVM heap/off-heap config, or increased connections/workers.
2. **Node memory pressure / node-level OOM:** the node runs short on overall memory. Kubelet may **Evict Pods** per eviction thresholds; if severe, the kernel may kill processes. Inspect node conditions and events rather than assuming the container limit is always to blame.

**Distinguishing OOMKilled from Evicted:** `OOMKilled` is normally the termination reason of a **container** inside a Pod, which may then restart. `Evicted` is a Failed state of the **Pod** caused by kubelet reclaiming resources. An Evicted Pod is typically replaced by its controller with a new Pod rather than simply restarting a container in place.

### Memory Figures Frequently Misunderstood

- **Working set** (e.g., metric `container_memory_working_set_bytes`) is useful for tracking non-easily-reclaimable memory trends, yet **is not an exact mirror of the counter deciding OOM**. Working set and cgroup-charged memory can differ.
- **RSS** reflects a process's resident memory, which may not account for all memory charged to the cgroup.
- **Page cache, shared memory, mmap, thread stacks, and native allocations** can all affect charged memory depending on cgroup and kernel behavior.
- For JVM apps, **heap is not all container memory**: there is also metaspace, direct buffers, thread stacks, JIT/code cache, and GC/native overhead. Setting max heap close to 100% of the memory limit is risky.

Example: a container has a **512Mi** limit and JVM max heap **450Mi**. As traffic rises, direct buffers, threads, and native allocations push total cgroup memory past the limit. The container can be `OOMKilled` even while a Java heap dashboard remains below 450Mi. Analyze **heap and non-heap/native** together before choosing new settings.

### Evidence-Based OOM Diagnosis

Run these read-only commands, replacing **POD_NAME** with the actual Pod name:

~~~bash
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop describe pod POD_NAME
kubectl -n shop logs POD_NAME -c checkout-api --previous --tail=200 --timestamps
kubectl -n shop top pod --containers
kubectl -n shop top node
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

**Read results in order:**

1. In **describe pod**, inspect **Last State → Terminated → Reason: OOMKilled**, exit code, and restart count for the exact container. If the Pod has sidecars, verify which container died.
2. Inspect that container's **resources.requests/limits**; compare memory time series before the restart rather than only a post-restart snapshot.
3. Read **logs --previous** for app errors, GC logs, stack traces, and timestamps. Previous logs are only available if kubelet/runtime still retains data from a prior container run; retrieval is not guaranteed.
4. Inspect **Node Conditions** (`MemoryPressure`), kubelet events, evictions, and co-located Pods on the same node.
5. Correlate OOM timing with rollouts, traffic spikes, higher concurrency, or changes to heap, caches, or dependencies. A single OOM does not prove a memory leak.

If deeper inspection on a Linux node/container using **cgroup v2** is needed and authorized, you can read the following files in the corresponding cgroup:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

**memory.current** is the memory currently charged to the cgroup; **memory.max** is the cap or **max** if unlimited at that cgroup level. **memory.events** contains counters such as `oom` and `oom_kill`. Exact paths depend on cgroup namespaces, runtime, kernel version, and cgroup v1/v2; absence of these files does not prove no OOM occurred. In production, node access or container exec requires proper authorization, and centralized metrics/logs should come first.

## 4. CPU Throttling: Why Does a Container Slow Down Without Dying?

On Linux, Kubernetes CPU limits are typically enforced via cgroup **CFS bandwidth control**. Within a quota period, once a workload exhausts its allotted CPU time, runnable tasks in that cgroup must wait until quota is replenished. Consequently, the container stays **Running** with zero extra restarts, yet request response times climb.

Example **cpu: 250m** limit: in principle, quota corresponds to **25ms of CPU time per 100ms period** when the period is configured as 100ms. This illustrates how quota works; real cgroups may use different periods, run multiple threads concurrently, and exhaust quota earlier. The **throttled periods** counter does not directly measure latency percentage or lost CPU percentage.

### CPU Utilization vs. CPU Throttling

| Signal | What It Measures | How to Interpret |
| --- | --- | --- |
| **container_cpu_usage_seconds_total** | Total CPU time consumed (counter) | Take `rate` for CPU usage in cores; 0.5 equals half a CPU core over the window |
| **container_cpu_cfs_periods_total** | Number of observed CFS quota periods | Denominator for throttled period ratio |
| **container_cpu_cfs_throttled_periods_total** | Periods with at least one throttling event | High ratio shows quota is constraining runnability, **not** % CPU lost |
| **container_cpu_cfs_throttled_seconds_total** | Throttling duration recorded by CPU accounting | Helps gauge contention severity; do not mechanically equate to request latency |
| **p95/p99 latency, queue depth, saturation** | Observed service impact | Confirms whether throttling harms users or is merely benign short bursting |

Low average CPU usage **does not rule out throttling**: a workload can burst across multiple threads briefly, burn its quota early, and stall for the remainder of the period. Conversely, rising throttled periods need not be the main driver of p99 spikes if the service is simultaneously waiting on a database or I/O.

### When to Suspect CPU Throttling?

- p95/p99 latency climbs while no `OOMKilled` occurs.
- CPU usage approaches the limit; throttled periods rise alongside load spikes.
- Service handles high concurrency, multiple workers/threads, or CPU-intensive tasks.
- Probes time out when the CPU limit is too tight; kubelet may restart via liveness failure, misleadingly resembling a memory issue.
- After changing limits, requests, or app version, throughput fails to scale proportionally even as HPA adds replicas.

If cgroup v2 files are exposed, you can inspect:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

**cpu.max** usually takes the form **quota period**, e.g., **25000 100000** for 0.25 CPU, or **max 100000** when no quota is set at that cgroup. **cpu.stat** may include **nr_periods**, **nr_throttled**, and **throttled_usec**. Exact files and fields vary by kernel, runtime, and cgroup version; cgroup v1 uses different paths and filenames.

## 5. Diagnostic Workflow Driven by Service Impact

Before tuning resources, tie Kubernetes signals to user experience. For instance, if `checkout-api` experiences an `OOMKilled` yet the Deployment still maintains enough Ready replicas, verify whether Service error rates and latency actually degraded. If multiple Pods are sluggish due to CPU throttling, user impact can exceed that of an isolated restart.

~~~mermaid
flowchart TD
    A["User errors / slowness, or workload alert"] --> B["Measure SLIs: 5xx, latency, request rate, Ready replicas"]
    B --> C{"Container restarts or Pod evicted?"}
    C -->|Yes| D["Read Last State, events, previous logs"]
    D --> E{"OOMKilled / Evicted / probe failure?"}
    E -->|OOMKilled| F["Memory cgroup, limit, heap/native, load, node pressure"]
    E -->|Evicted| G["Node MemoryPressure, requests, priority, eviction events"]
    E -->|Probe / other| H["Timeouts, exit reason, dependencies, liveness config"]
    C -->|No| I{"CPU throttling and latency rising together?"}
    I -->|Yes| J["CPU quota, usage, concurrency, latency, dependencies"]
    I -->|No| K["Networking, DNS, Service endpoints, storage, scheduling"]
    F --> L["Remediate root cause with a safe plan"]
    G --> L
    H --> L
    J --> L
    K --> L
    L --> M["Verify SLIs, Pod Ready, and stable rollout"]
~~~

### Inspection Commands from Workload to Node

~~~bash
# Service scope and live state
kubectl -n shop get deployment checkout-api
kubectl -n shop rollout status deployment/checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop get hpa
kubectl -n shop get service checkout-api

# Inspect one Pod; replace POD_NAME with actual name
kubectl -n shop describe pod POD_NAME
kubectl -n shop logs POD_NAME -c checkout-api --previous --tail=200
kubectl -n shop get events --sort-by=.lastTimestamp

# Metrics snapshot; requires metrics-server or equivalent Metrics API source
kubectl -n shop top pod --containers
kubectl top node

# When Pods are Pending or Service lacks healthy backends
kubectl -n shop describe deployment checkout-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api
~~~

These commands are **read-only**. **kubectl top** gives a point-in-time snapshot, not a time series right before OOM or during CPU throttling. If metrics or events are unavailable, note the observability gap; never assume the container is healthy. Unready Pods may be removed from traffic endpoints; inspect Service and EndpointSlices whenever failures appear at the access layer.

### Practical Investigation Table

| Evidence | Hypothesis to Test | Additional Checks Before Acting |
| --- | --- | --- |
| Last State = OOMKilled, memory near limit | Memory footprint exceeds limit or grows abnormally | Working set time series, heap vs. non-heap, `memory.events`, concurrency changes |
| Evicted, node MemoryPressure | Aggregate node memory demand exceeds available capacity | Node events/conditions, co-located Pods, requests, priority, and eviction policy |
| CPU throttled periods rising, p99 rising, no restarts | CPU quota insufficient for bursts | CPU usage in cores, CPU limit, per-route latency, queue depth, dependency latency |
| High CPU usage with almost no throttling | App genuinely consumes heavy CPU or node contention | Node utilization, CPU requests, profiling, HPA, and scheduling |
| Pod Pending with FailedScheduling | Requests too large or node/constraints unsatisfied | Scheduler events, taints, affinity, quota, PVC, allocatable vs. requests |
| CrashLoopBackOff, last reason = Error | Startup, config, dependency, or liveness failure | Previous logs, entrypoint, probes, ConfigMap/Secret (as authorized) |
| 5xx from Gateway, Pod logs no requests | Backends not ready or networking fault | Service selector, EndpointSlice, readiness, DNS, Ingress/Gateway |
| Restarts after liveness failure under high CPU | Probe too strict or container too slow to respond | Probe timeout/threshold, startup duration, CPU throttling, app threads |

## 6. PromQL to Verify Root Causes

Assumes **Prometheus**, **kube-state-metrics**, and **kubelet/cAdvisor metrics**. Metric and label names vary across Kubernetes versions, exporters, and scrape configs; verify actual series before copying queries. Examples filter by namespace **shop** and container **checkout-api**, preserving **namespace, pod, container** labels to separate replicas.

### 6.1. Container Restarts in 15 Minutes

~~~promql
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total{
    namespace="shop",container="checkout-api"
  }[15m])
)
~~~

This metric reports recent restart counts, **not the cause**. Read last termination reason and events. You can filter for Pods that restarted recently and have last reason `OOMKilled`:

~~~promql
(
  increase(kube_pod_container_status_restarts_total{
    namespace="shop",container="checkout-api"
  }[15m]) > 0
)
and on (namespace,pod,container)
(
  kube_pod_container_status_last_terminated_reason{
    namespace="shop",container="checkout-api",reason="OOMKilled"
  } == 1
)
~~~

This query is a **diagnostic aid**, not an exact OOM counter over time: **last terminated reason** only reflects the most recent recorded termination and can change after a subsequent restart. For reliable OOM event counting, supplement with long-term Kubernetes event storage, kubelet logs, or runtime/cAdvisor OOM event metrics if available.

### 6.2. Working Set vs. Memory Limit

~~~promql
max by (namespace, pod, container) (
  container_memory_working_set_bytes{
    namespace="shop",container="checkout-api",image!=""
  }
)
/
on (namespace, pod, container)
max by (namespace, pod, container) (
  kube_pod_container_resource_limits{
    namespace="shop",container="checkout-api",
    resource="memory",unit="byte"
  }
)
~~~

A result around **0.9** means the working set is roughly **90% of the memory limit**. This is a **risk indicator**, not an OOM probability or exact kernel kill trigger. If no memory limit is set, the denominator series may be absent; display **No data / No limit** separately. Some environments do not expose **kube_pod_container_resource_limits**, requiring an equivalent metric or config inventory.

### 6.3. CPU Usage in Cores

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace="shop",container="checkout-api",image!=""
  }[5m])
)
~~~

A value of **0.4** indicates roughly **0.4 CPU cores** used on average over the 5-minute window, not 40% of the CPU limit unless the limit happens to be 1 core.

### 6.4. CFS Throttled Period Ratio

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="shop",container="checkout-api",image!=""
  }[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{
    namespace="shop",container="checkout-api",image!=""
  }[5m])
)
~~~

For example, **0.3** means roughly **30% of observed CFS periods experienced throttling**; it does not mean the container lost 30% of performance or 30% of CPU time. Compare alongside p95/p99 latency, throughput, queue depth, and CPU limit changes. If CFS metrics are not exposed by the runtime or no CPU quota applies to that cgroup, verify collection mechanics before drawing conclusions.

### 6.5. Available Replica Ratio

~~~promql
kube_deployment_status_replicas_available{
  namespace="shop",deployment="checkout-api"
}
/
kube_deployment_spec_replicas{
  namespace="shop",deployment="checkout-api"
}
~~~

When desired replicas equal **0**, handle division by zero explicitly. Dropping available replicas during repeated OOMs/crashes signals availability impact, though **HTTP error rates, latency, and Service endpoints** are needed to measure user impact.

### Alert on Impact, Not on Isolated Metrics

Consider structuring dashboards and alerts as follows:

| Purpose | Preferred Signals | Alerting Approach |
| --- | --- | --- |
| Detect service degradation | SLI/SLO 5xx/latency/synthetic probes, available replicas | **Page** when users are impacted and impact threshold is breached |
| Detect repeated memory failures | OOMKilled + rising restarts + unrecovered replicas | **Page/ticket** per severity; include pod/container, limit, runbook |
| Spot CPU bottleneck risk | Throttled periods + rising latency + CPU usage/limit | **Ticket or conditional page**; avoid paging solely on high throttling |
| Detect node pressure | Node MemoryPressure, evictions, Pending | Triage by blast radius; route to platform/workload owner |
| Observability loss | Scrape failures, missing series, no probe data | Alert separately on missing telemetry; never interpret No data as healthy |

Do not alert simply because working set crosses 80% or CPU throttling appears. Safe thresholds vary heavily with application profile, traffic burstiness, and memory/CPU patterns. Dashboards should annotate rollout timestamps, image versions, and HPA activity to tie symptoms to changes.

## 7. From Diagnosis to Right-Sized Resource Configuration

When adjusting requests/limits, evaluate **stability, cost, scheduling, autoscaling, latency**, and fault tolerance together. Blindly inflating limits/requests can shift failures from containers onto nodes or make new Pods unschedulable.

### For Memory

1. **Clarify the cause:** does memory scale with in-flight requests or climb steadily even under constant load? Track memory over time across heap, GC, native allocations, caches, threads, and connection pools.
2. **Estimate valid peak demand:** base it on target load, concurrency, hourly spikes, and cache retention. Leave headroom for runtime overhead; avoid setting the limit equal to heap/app cache size.
3. **Choose meaningful scheduling requests:** reflect minimum or steady-state memory required for reliability. Requests set too low invite unmanageable overcommit; requests set too high cause Pending Pods.
4. **Choose a sensible limit or equivalent isolation:** protect nodes from runaway usage without killing legitimate workloads. Choices depend on platform rules, ResourceQuota/LimitRange, and QoS goals.
5. **Fix the root cause:** leaks must be fixed in code via profiling. Raising limits only buys temporary relief if consumption grows unboundedly.

For Java applications, check whether the JVM detects container limits, review **-Xmx**, **-XX:MaxRAMPercentage**, native/direct memory, thread stacks, and heap dump policies. Do not casually enable full heap dumps on nodes low on disk or risk exposing sensitive data. If using sidecars/agents, account for their memory overhead too.

### For CPU

1. Measure CPU utilization, throttling, p99, and throughput over the **same time window**.
2. Determine whether it is a true CPU bottleneck or time spent waiting on databases/network/storage. Profiling helps when CPU stays persistently high.
3. Set **requests** sufficient for steady load and scheduling. If HPA scales on CPU utilization, revisit HPA targets and scaling behavior after changing requests.
4. Set **limits** so critical bursts are not choked; some platforms choose **no CPU limit** for latency-sensitive workloads, governing capacity via requests, quotas, and node headroom. Any such choice must follow cluster resource-sharing policies.
5. Reduce concurrency or improve CPU efficiency if the app genuinely saturates cores. Adding replicas helps parallel load, but will not cure a bottlenecked dependency or a single overly expensive request.

### Example Deployment Tuned to Load

Suppose after measurement and testing, `checkout-api` requires at least **500m CPU and 512Mi memory** for stable operation, with enough memory headroom for valid peaks. An illustrative configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: registry.example.org/checkout-api:v2
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              memory: "768Mi"
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
~~~

This example **omits a CPU limit** to illustrate one option when latency is sensitive to CFS quota, though this is **not automatically appropriate for every cluster**. **registry.example.org** and **/ready** are placeholders; use real images, probes, and resource policies. If the namespace has a LimitRange, Kubernetes may inject default limits or reject non-compliant specs. RollingUpdate with **maxSurge: 1** requires capacity for the extra Pod; if nodes lack request headroom, the rollout can stall Pending.

In real operations, roll out changes via manifests/Helm/GitOps under change control, review HPA and ResourceQuota impacts, watch the rollout, and stay ready to rollback if SLIs degrade.

## 8. Staging Lab to Reproduce OOMKilled and CPU Throttling

**Goal:** recognize symptoms via Pod status, logs, events, cgroup/metrics, and tie them back to resource settings. Use a **practice cluster** or authorized staging namespace; never generate synthetic load on production. Ensure nodes have spare capacity, suitable limits, and observable metrics.

### Lab A — Container Killed by OOMKilled

Create namespace **k8s-resource-lab** and the illustrative Pod manifest below. The Python script intentionally allocates 8Mi chunks and touches each memory page so allocations are accounted to the cgroup.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-demo
  namespace: k8s-resource-lab
spec:
  restartPolicy: Always
  containers:
    - name: memory-hog
      image: python:3.12-alpine
      command: ["python", "-c"]
      args:
        - |
          import time
          blocks = []
          while True:
              block = bytearray(8 * 1024 * 1024)
              for offset in range(0, len(block), 4096):
                  block[offset] = 1
              blocks.append(block)
              time.sleep(0.25)
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "64Mi"
~~~

Save as **memory-demo.yml** on your lab workstation, then run:

~~~bash
kubectl create namespace k8s-resource-lab
kubectl apply -f memory-demo.yml
kubectl -n k8s-resource-lab get pod memory-demo -w
~~~

Stop watching with Ctrl+C once restarts appear. Inspect the evidence:

~~~bash
kubectl -n k8s-resource-lab describe pod memory-demo
kubectl -n k8s-resource-lab logs memory-demo -c memory-hog --previous --tail=50
kubectl -n k8s-resource-lab get events --sort-by=.lastTimestamp
~~~

**Expected result:** memory grows until it exceeds the limit's allocation ceiling; the container is `OOMKilled` and restarted by kubelet per policy; if repeated, status may become `CrashLoopBackOff`. **Exact timing may vary across runs** depending on when the runtime/kernel reclaims or kills. Previous logs may be minimal or empty because the script prints nothing and is killed abruptly.

Discussion question: in this Pod, request is **32Mi** and limit is **64Mi**; is the container killed immediately upon crossing 32Mi? Why does merely raising the request to 64Mi not directly prevent OOM while the limit stays 64Mi?

### Lab B — CPU Quota Causing Throttling

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: cpu-demo
  namespace: k8s-resource-lab
spec:
  containers:
    - name: cpu-hog
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while :; do :; done"]
      resources:
        requests:
          cpu: "50m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

Save as **cpu-demo.yml**, apply, and observe:

~~~bash
kubectl apply -f cpu-demo.yml
kubectl -n k8s-resource-lab get pod cpu-demo
kubectl -n k8s-resource-lab top pod cpu-demo --containers
kubectl -n k8s-resource-lab describe pod cpu-demo
~~~

If Prometheus scrapes cAdvisor metrics, filter by **namespace=k8s-resource-lab, pod=cpu-demo, container=cpu-hog** on **container_cpu_cfs_periods_total** and **container_cpu_cfs_throttled_periods_total**. Expect the loop to consume CPU continuously while cgroup quota caps it near **100m**, generating throttled CFS periods. The Pod can remain **Running** with 0 restarts, demonstrating that CPU throttling does not equal container crashes.

In staging, try comparing a higher CPU limit and observe **usage + throttling + task completion time**. Never size limits solely from the throttled period ratio.

**Clean up the test environment after recording results:**

~~~bash
kubectl -n k8s-resource-lab delete pod memory-demo cpu-demo
kubectl delete namespace k8s-resource-lab
~~~

Deleting the namespace is appropriate only when it was created specifically for this lab and holds no other resources that must be kept.

## 9. Case Study: One Change Producing Two Symptoms

`checkout-api` just deployed a new version. Request rate rose 30%, p99 latency jumped from 250ms to 1.8s, and one Pod repeatedly hit `OOMKilled`. The Deployment has three replicas, though Ready count occasionally drops to two. Config inspection shows each container has a **512Mi memory limit** and **300m CPU limit**.

Reasoned investigation flow:

1. **Impact:** Service error charts, p99 latency, and rollout markers confirm user impact right after the deployment.
2. **Memory:** `describe pod` records reason `OOMKilled`, with memory climbing near the limit before restart. JVM metrics show heap oscillating normally while direct memory and thread counts climbed sharply. This indicates the memory limit no longer covers the **total footprint**, and the app may be retaining buffers too long.
3. **CPU:** other containers did not restart, yet throttled periods spiked in lockstep with p99 degradation; CPU usage hugged 300m. Profiling revealed the new release performs extra JSON parsing and encryption per request.
4. **Scheduling/HPA:** CPU request is only 100m, so HPA quickly added replicas. Extra Pods intermittently stayed Pending because nodes lacked remaining scheduling headroom for all Pods.
5. **Remediation:** prioritize reducing customer impact via rollback/mitigation per runbook; afterward fix buffer lifecycle, optimize CPU work, right-size requests/limits, and load-test under production-like traffic.
6. **Verification:** ensure Ready replicas stabilize, OOMs stop, throttling stops driving p99 spikes, Pending Pods clear, and 5xx/latency return within SLO.

**Lesson:** raising the memory limit does not fix CPU throttling; raising the CPU limit does not fix a memory leak; adding replicas without accounting for requests/node capacity can turn a latency incident into a scheduling outage.

## 10. Common Pitfalls and Operational Checklist

| Pitfall | Why It Is Wrong | Proper Practice |
| --- | --- | --- |
| Treating exit code 137 as sole proof of OOM | 137 only indicates SIGKILL | Inspect last reason, kubelet/node events, and time series |
| Confusing CrashLoopBackOff with root cause | It is kubelet's restart backoff mechanism | Look for OOMKilled, Error, probe failures, or config errors |
| Raising memory request to fix container OOM at unchanged limit | Requests affect scheduling; limits enforce runtime memory cap | Analyze footprint, fix leaks, size limit appropriately |
| Relying on a `kubectl top` snapshot taken after restart | Memory dropped once the container restarted | Use historical metrics right up to the OOM event |
| Treating every CPU throttle event as a critical outage | Brief bursts do not always harm latency | Correlate throttling with SLIs, p99, queue depth, and throughput |
| Assuming low average CPU usage means zero throttling | Short bursts can exhaust quota despite low averages | Check CFS periods, measurement windows, and quota config |
| Setting requests artificially low to pack more Pods | Nodes easily overcommit; HPA percentages skew | Size requests from load, node capacity, and SLO goals |
| Raising requests/limits without checking capacity | Rollouts or HPA can produce Pending Pods | Check allocatable, quota, affinity, and `maxSurge` |
| Treating OOMKilled and Evicted as identical | Different mechanisms and scopes | Inspect container last state alongside Pod/node conditions |
| Tweaking production directly without testing | Risks extra downtime or breaking GitOps state | Test in staging, roll out via workflow, watch SLIs, prepare rollback |

**Pre-closure incident checklist:**

- **Impact:** Have HTTP error rates, latency, throughput, and synthetic probes returned within acceptable thresholds?
- **Kubernetes state:** Are desired/available replicas, Pending count, restarts, readiness, EndpointSlices, and HPA stable?
- **Root-cause evidence:** Do memory/CPU time series, last termination reasons, events, logs/traces, and change timelines support the conclusion?
- **Configuration:** Are requests/limits aligned with load, namespace quotas, QoS, node allocatable, and autoscaling?
- **Operations:** Are changes committed in manifests/GitOps with clear ownership, updated dashboards/alerts, and runbooks?

The goal of workload troubleshooting is **restoring measurable service quality** while keeping the cluster aligned with desired state and controlled changes. **OOMKilled**, **CPU throttling**, and **Pending/Evicted** are all vital signals, but they must be interpreted through resource mechanics, longitudinal observation, and real user impact.
