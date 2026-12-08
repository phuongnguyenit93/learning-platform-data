# Configuring the JVM for Container CPU and Memory Limits

## 1. The Challenge of Containerizing Java

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud across VPC networking, ECS, OSS, databases, containers, and integrated services. In the **Java Deployment and Optimization** chapter, understanding **how the JVM perceives container CPU and RAM resources** is essential before tuning latency, throughput, and cost on **Container Service for Kubernetes (ACK)**.

Consider a Spring Boot order-processing service running in an ACK Pod. The ECS node has 16 vCPUs and 64 GiB RAM, while the **Java container** is configured with `limits.cpu: 1500m` and `limits.memory: 1Gi`. If the JVM or application libraries size allocations based on the **node's** resources instead of container limits, the application may spawn too many GC threads or executor threads, or size the heap too large. Common consequences include CPU throttling, increased latency, container `OOMKilled`, and continuous Kubernetes Pod restarts.

This lesson covers:

- Distinguishing Kubernetes `requests` and `limits`, and how Linux cgroups enforce resources.
- Verifying whether a container-aware JVM (primarily JDK 17/21) detects CPU/RAM limits accurately.
- Selecting `-XX:MaxRAMPercentage`, `-Xmx`, `-Xms`, native memory bounds, and appropriate thread counts.
- Setting CPU limits aligned with GC and thread pools; identifying CPU throttling.
- Writing ACK Deployment YAML for Java and checking effective values inside the container.
- Distinguishing Java `OutOfMemoryError` from kernel/cgroup OOM kills using metrics, GC logs, and Native Memory Tracking.
- Building a repeatable load-testing, tuning, and rolling-deployment workflow.

Examples target **OpenJDK/HotSpot 17 or 21 on Linux** and standard Kubernetes syntax. For JDK 8, other Java distributions, different architectures, or cgroup v1 vs. v2 environments, verify the exact version and container detection behavior; never copy tuning results blindly from one version to another.

## 2. Understanding CPU Request, CPU Limit, Memory Request, and Memory Limit

Kubernetes provides two resource categories per container:

| Property | Primary Impact | Example |
| --- | --- | --- |
| `requests.cpu` | Used by the scheduler for Pod placement; during CPU contention, requests typically determine CPU shares/weights. | `500m` equals **0.5 CPU** requested. |
| `limits.cpu` | Caps CPU time via quota/throttling; the application continues running but may slow down. | `1500m` equals a **1.5 CPU** ceiling. |
| `requests.memory` | Used by the scheduler to place Pods; affects memory-pressure handling and QoS. | `512Mi` RAM requested. |
| `limits.memory` | Caps cgroup/container memory usage; exceeding it under memory pressure can trigger a kernel OOM kill. | `1Gi` equals **1,024 MiB**. |

**CPU is not like RAM:** exceeding `limits.cpu` typically causes Linux to *throttle* the container; exceeding `limits.memory` can cause allocations to trigger an **OOM kill**. Setting a low memory request does not automatically cap the JVM heap at that request; the memory limit observable by the JVM is normally the cgroup **memory limit**. If no limit is set, the system may use node capacity or namespace/runtime defaults—verify on the actual cluster.

Key units:

- `1 CPU = 1000m`. For instance, `250m = 0.25 CPU`; this represents a quota share of CPU time, **not** exclusive pinning to 1/4 of a single physical core.
- `1Gi = 1,024Mi = 1,073,741,824 bytes`. `1G` and `1Gi` represent different units; avoid mixing them up when sizing the heap.
- Pod `resources` apply **per container**. A Pod containing a Java container and a service-mesh sidecar needs separate budgets for each container, and the sum must fit the scheduler and node capacity.

Example:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1500m"
    memory: "1Gi"
```

When multiple Pods share a node, the scheduler relies on requests for placement; containers can burst above requests up to their allowed limits. Choose limits alongside latency goals and exhaustion risk—not solely on whether "the app manages to boot."

```mermaid
flowchart LR
    A["Deployment on ACK<br/>requests / limits"] --> B["Kubelet + container runtime"]
    B --> C["Linux cgroups<br/>CPU quota / memory limit"]
    C --> D["Container-aware JVM<br/>heap + CPU ergonomics"]
    D --> E["GC / JIT / threads / heap"]
    D --> F["Spring Boot and libraries<br/>pools, buffers, caches"]
    E --> G["Actual CPU & memory"]
    F --> G
    G --> H["Kubernetes metrics<br/>GC logs / NMT"]
```

## 3. Does the JVM Automatically See Container Limits?

### 3.1. Container Awareness

On modern HotSpot releases, `-XX:+UseContainerSupport` is enabled by default. The JVM detects available memory and CPU count inside Linux containers, then uses those figures to compute default heap sizing and certain GC/JIT thread pool sizes.

| JDK / JVM | Practical Notes |
| --- | --- |
| Supported OpenJDK/HotSpot 17 and 21 | Container support enabled by default; verify patch level and cgroup v1/v2 support in the **specific image**. |
| Supported OpenJDK/HotSpot 11 | Has container support, though older updates/cgroup handling may differ from newer releases. |
| Java 8 | Container support was added in later 8u updates (commonly cited around 8u191); vendors/builds vary, so verify directly. |
| Non-HotSpot JVMs or custom images | Do not assume identical `-XX` flags or behavior; consult vendor documentation. |

Container awareness does **not** mean the JVM automatically bounds every native memory region, nor does it mean all framework thread pools self-adjust properly under changing workloads. Measure both the application and the cgroup.

### 3.2. Inspecting Resources Perceived by the JVM

Run **inside the exact container/image, with the same JDK and resource limits** as the deployment environment:

```bash
java -version

# Modern OpenJDK/HotSpot: prints system/container configuration.
java -XshowSettings:system -version

# Inspect active JVM flags and final ergonomic values chosen by the JVM.
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E \
  'UseContainerSupport|MaxRAMPercentage|InitialRAMPercentage|MaxHeapSize|ActiveProcessorCount'

# For deeper cgroup diagnostics, temporarily enable trace logging:
java -Xlog:os+container=trace -version
```

In a running app, a small plain-Java snippet verifies `availableProcessors` and the heap limit **actually** seen by application code:

```java
public final class RuntimeSizing {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        long mib = 1024L * 1024L;

        System.out.println("Available processors: "
                + runtime.availableProcessors());
        System.out.println("Maximum heap (MiB): "
                + runtime.maxMemory() / mib);
        System.out.println("Currently allocated heap (MiB): "
                + runtime.totalMemory() / mib);
        System.out.println("Free within allocated heap (MiB): "
                + runtime.freeMemory() / mib);
    }
}
```

**Do not confuse `maxMemory()` with total container RAM:** it indicates the Java heap ceiling, excluding metaspace, thread stacks, direct buffers, and other native memory. Likewise, `availableProcessors()` is the CPU count the JVM reports to Java code, not the actual CPU the application consumes.

### 3.3. Checking cgroups Independently of the JVM

In Linux containers using **cgroup v2**, inspect (exact paths depend on runtime mounts/layout):

```bash
# cgroup v2: e.g., "150000 100000" = 1.5 CPU quota.
cat /sys/fs/cgroup/cpu.max

# Memory limit and current usage, in bytes.
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current

# CPU throttling statistics.
cat /sys/fs/cgroup/cpu.stat

# Cgroup OOM / OOM kill events.
cat /sys/fs/cgroup/memory.events
```

Under **cgroup v1**, common paths are `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `memory.limit_in_bytes`, and `memory.usage_in_bytes` under separate CPU and memory controller mounts; exact paths depend on the container runtime. On v2, `max` in `memory.max` or the quota field of `cpu.max` indicates **no direct limit at that cgroup level**; parent cgroup quotas may still exist. Never hardcode a single path across every ACK node.

If the JVM reports heap based on node RAM instead of limits, check the JDK build, flags disabling container support, cgroup mounts, runtime versions, and whether `-Xmx` or `-XX:MaxRAM` overrides are present.

## 4. Memory Budgeting: Heap Is Only Part of RSS

A Java container uses multiple memory categories:

| Component | Purpose | Flags / Observation Points |
| --- | --- | --- |
| **Java heap** | Java objects and arrays managed by GC. | `-Xms`, `-Xmx`, `-XX:InitialRAMPercentage`, `-XX:MaxRAMPercentage`; `jvm.memory.used`. |
| **Metaspace/class metadata** | Class metadata; grows with class counts, frameworks, classloaders. | `-XX:MaxMetaspaceSize` only if genuinely needed; NMT `Class` / `Metaspace`. |
| **Code cache/JIT** | JIT-compiled machine code and related data. | `-XX:ReservedCodeCacheSize`; JFR/NMT, compiler metrics. |
| **Thread stacks** | Stacks for Java/native threads; scales with thread count and actual stack depth. | `-Xss`, thread count, NMT `Thread`; do not assume full stack pages commit immediately. |
| **Direct/off-heap buffers** | NIO/Netty, network buffers, I/O, compression. | `-XX:MaxDirectMemorySize` **only caps related direct buffers**, not all native allocations. |
| **GC/JVM runtime/JNI/libc** | GC structures, native libraries, malloc arenas, TLS, agents. | NMT within its scope; native profiling when needed. |
| **Non-JVM cgroup-charged memory** | Page cache, tmpfs `emptyDir`, other processes in the same container. | `memory.current`, `container_memory_working_set_bytes`/RSS per monitoring stack. |

Therefore:

```text
Container memory usage (overview)
  ≈ committed/page-touched heap
  + used native/off-heap memory
  + memory of other processes
  + page cache / tmpfs charged to the cgroup

Actual metrics depend on kernel, cgroup, and how caches/shared pages are accounted.
```

**`-Xmx` is the heap ceiling, not the container RAM ceiling.** For example, `limits.memory=1Gi` with `-Xmx1g` can trigger an OOM kill as soon as the JVM allocates native memory. A Java process can be OOMKilled even while heap `jvm_memory_used_bytes` is nowhere near full.

### 4.1. Example Budget for a 1Gi Container

Suppose a container runs only a Spring Boot app with `limits.memory: "1Gi"`. Testing `-XX:MaxRAMPercentage=55.0`:

```text
Container memory limit = 1024 MiB
Reference proportional max heap ≈ 1024 × 55% = 563.2 MiB
Remaining for native + cache + headroom ≈ 460.8 MiB
```

The remaining **460.8 MiB** is **not "guaranteed free RAM"**: metaspace, thread stacks, JIT, NIO buffers, JNI, agents, native GC structures, and cgroup-charged pages all draw from it. Illustrative initial budget model (merely a **measurement target**, not caps enforced by the JVM):

| Budget Item | Illustrative Estimate |
| --- | ---: |
| Max heap | ~563 MiB |
| Metaspace/class metadata | ~90 MiB |
| Code cache/JIT | ~50 MiB |
| Thread stacks | ~48 MiB |
| Direct buffers and native I/O | ~100 MiB |
| Other native, libc, GC, and cache | ~100 MiB |
| Remaining operational headroom | ~73 MiB |
| **Total** | **1,024 MiB** |

These numbers do not guarantee a real app fits in 1Gi. An app with heavy Spring modules, Netty, native memory, or many threads may need a smaller heap or larger limit. A **~7% headroom** in this table is quite tight for spiky workloads; verify peak usage under load testing and increase headroom if needed. If peak RSS/cgroup usage nears the limit, **shrinking the heap** is only one option; identify which component is actually growing.

## 5. Choosing Heap Flags for Container Limits

### 5.1. Approach A: Sizing Heap as a Percentage of Container Resources

Suited when the same image runs across environments with varying RAM limits:

```bash
java \
  -XX:+UseContainerSupport \
  -XX:InitialRAMPercentage=15.0 \
  -XX:MaxRAMPercentage=55.0 \
  -XX:+ExitOnOutOfMemoryError \
  -jar app.jar
```

- `-XX:MaxRAMPercentage=55.0` instructs the JVM to size max heap at 55% of the memory detected for ergonomic sizing (typically the cgroup limit when container-awareness is active). This is an **illustrative starting point**, not a fixed recommendation.
- `-XX:InitialRAMPercentage=15.0` sets initial heap proportionally, reducing initial footprint for small services. Actual values may be shaped by JVM ergonomics.
- `-XX:+ExitOnOutOfMemoryError` forces the process to exit when the JVM throws `OutOfMemoryError`, letting the orchestrator restart it per policy. **It cannot intervene when the kernel SIGKILLs the container due to cgroup OOM.**
- `-XX:+UseContainerSupport` is enabled by default on HotSpot 17/21, written explicitly to document intent; verify flag support in the actual JDK.

**Limitation:** setting explicit `-Xmx` alongside `MaxRAMPercentage` makes max heap selection depend on flag precedence/rules; avoid mixing both strategies without checking actual `MaxHeapSize`. Once `-Xmx` is fixed, `MaxRAMPercentage` no longer dynamically sizes the heap ceiling as expected.

### 5.2. Approach B: Fixing Heap After Measurement

Suited for containers with stable limits and profiled workloads:

```bash
java -Xms256m -Xmx512m -XX:+ExitOnOutOfMemoryError -jar app.jar
```

`-Xms256m` sets initial heap and `-Xmx512m` sets the heap cap (JVM `m` units are typically base-2). Leave room for native memory and overhead as shown earlier. Setting `-Xms` close to `-Xmx` suits steady workloads by avoiding heap resizing, at the cost of a higher initial memory footprint and less savings during low load. Verify via `Runtime.maxMemory()` rather than assuming from flag names.

### 5.3. When to Cap Off-Heap Memory?

If metrics show direct buffers growing sharply, you can test:

```bash
-XX:MaxDirectMemorySize=128m
```

This cap affects JVM-managed direct buffers and may trigger direct buffer allocation errors under load spikes. It does not cap all JNI/native `malloc`, does not replace RSS tracking, and can break Netty/NIO if set too low. Set it only after measuring usage and testing peak throughput.

`-XX:MaxMetaspaceSize` can similarly cap class metadata, but setting it too low risks `OutOfMemoryError: Metaspace`. Do not apply hard caps merely to "bound total native memory" without measurement; adding such flags requires testing class loading and realistic load.

### 5.4. Practical Memory Limits in Operations

- Choose GC based on environment/JDK and workload (JDK 17/21 commonly use G1 in server configurations, though small containers may warrant another collector). Check `-XX:+PrintFlagsFinal` and GC logs to confirm.
- Too small a heap causes constant GC, burning CPU and lowering throughput; too large relative to the memory limit increases `OOMKilled` risk.
- Do not slash thread stack size `-Xss` arbitrarily: too small causes `StackOverflowError` or breaks native libraries. Correlate thread count and actual stack depth.
- If the app uses a tmpfs `emptyDir` or writes heap dumps into container-charged storage, include that in the memory budget.

## 6. Choosing CPU Limits and JVM Thread Counts

### 6.1. How CPU Quotas Affect Java

Linux commonly uses **CFS quota** to enforce Pod/container CPU limits. For instance, when cgroup v2 `cpu.max` is `150000 100000`, the container can run up to roughly **150 ms of CPU time per 100 ms period**; workloads running many parallel threads can exhaust the quota early and get throttled until the next period.

When container-aware, the CPU count detected by the JVM influences:

- GC workers (e.g., `ParallelGCThreads`, `ConcGCThreads` per collector).
- JIT compilation threads and certain ergonomic calculations.
- `Runtime.getRuntime().availableProcessors()`, used by many executors, `ForkJoinPool.commonPool()`, and frameworks to pick default concurrency.

**The CPU count reported inside the JVM does not guarantee full dedicated CPU cores.** A container with limit `1500m` may display a processor count rounded/derived by the JVM from quota or cpuset depending on JDK version; measure the actual value rather than assuming. If CPU is heavily throttled, adding threads does not add CPU quota.

### 6.2. Should You Set `-XX:ActiveProcessorCount`?

This HotSpot flag **overrides the logical CPU count** the JVM uses for ergonomic decisions:

```bash
java -XX:ActiveProcessorCount=2 -jar app.jar
```

It is useful when the JVM misdetects CPUs, or when deliberately limiting GC/JIT worker counts in experiments. However, it **does not alter** Kubernetes `limits.cpu`, nor does it **automatically resize** all Netty, Tomcat, HikariCP, or application thread pools. Normally, start with automatic container detection and measure. Override only after identifying a specific issue and proving a benefit via testing.

For configurable application thread pools, consider these **together**:

| Component | Problem When Too Large | Mitigation |
| --- | --- | --- |
| Tomcat/Jetty worker threads | High concurrency contends on CPU, stack memory, and DB pools. | Bound concurrency to latency and downstream capacity; prefer backpressure. |
| CPU-bound task executors | More threads than CPU quota increases context switching and throttling. | Start near effective CPU count; measure `p95/p99` and throughput. |
| I/O-bound executors | May need higher concurrency than CPU count if mostly waiting on network. | Bound by DB/API pools, timeouts, and queues—not CPU count alone. |
| Kafka/RabbitMQ consumers | Too many consumers can saturate target DBs/APIs. | Size concurrency to partitions/queues and downstream capacity. |
| GC/JIT threads | Overcommit on containers with tight CPU quotas. | Track CPU time/GC pauses; consider collector/flag adjustments after profiling. |

### 6.3. Comparing Three CPU Limit Levels

| CPU Limit | Scenario | What to Observe |
| --- | --- | --- |
| `500m` | Small, low-traffic service; half-core quota. | Startup/GC may be slow; CPU throttling elevates `p99` during bursts. |
| `1500m` | Common service with moderate burst needs. | JVM worker counts, throttling, throughput, and latency. |
| `4000m` | CPU-heavy or high-throughput service. | CPU utilization, DB limits, thread pools, resource cost on horizontal scale. |

There is no universal "1 CPU = N requests/second" formula. CPU requests and limits should come from **measuring real workloads** alongside SLOs, HPA scaling behavior, and vCPU cost.

## 7. Sample Deployment YAML on Alibaba Cloud ACK

This example uses an application image built on JDK 21 containing `app.jar` for a single Java container (if sidecars exist, define `resources` per container). Image names and namespaces are **illustrative values** and must be replaced with your ACR image and environment security settings:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: orders-api
          image: registry.example.invalid/team/orders-api:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1500m"
              memory: "1Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: >-
                -XX:+UseContainerSupport
                -XX:InitialRAMPercentage=15.0
                -XX:MaxRAMPercentage=55.0
                -XX:+ExitOnOutOfMemoryError
                -Xlog:gc=info:stdout:time,uptime,level,tags
          command: ["java"]
          args: ["-jar", "/app/app.jar"]
```

Key details here:

1. `requests` guides the ACK scheduler's minimum resource allocation, while `limits` sets runtime caps. Scaling from 2 to 10 replicas applies per-container CPU/memory requests, so **total requested resources scale with replica count**.
2. `JAVA_TOOL_OPTIONS` injects JVM flags at startup. Used here because it works across Java launch styles; the runtime usually logs picked-up options. **Never put credentials in this variable**, as they can appear in startup logs.
3. `-Xlog:gc=info:stdout:time,uptime,level,tags` writes basic GC logs to stdout for ACK log collection. Before enabling verbose logging, account for log volume and retention costs.
4. `command`/`args` directly starts `java` as PID 1. In real images, verify `/app/app.jar` and the Java binary exist. If an image uses a shell entrypoint, verify variables pass to the JVM and SIGTERM forwards properly.
5. This is a **tuning sample**, omitting readiness/liveness/startup probes, `securityContext`, secret mounts, service accounts, topology spread, and network policies. Add those per ACK design and application architecture for production.

**No single heap percentage fits every service:** apps using Netty/WebFlux, JNI, image processing, heavy threading, or in-memory caches have different native/off-heap footprints than basic CRUD services. Adjust after observing `RSS`, heap usage, and GC.

## 8. Verifying Settings Actually Applied in the Pod

### 8.1. Kubernetes Commands

Run from an admin machine with `kubectl` access to the ACK cluster:

```bash
# View effective requests/limits on the Deployment.
kubectl -n demo describe deployment orders-api

# Check created Pods and restart counts.
kubectl -n demo get pods -l app=orders-api

# View point-in-time usage if Metrics Server / metrics pipeline is installed.
kubectl -n demo top pods -l app=orders-api --containers

# Inspect events and container status (substitute actual pod name).
kubectl -n demo describe pod <orders-api-pod>

# Print cgroup memory limit from inside the exact container.
kubectl -n demo exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/memory.max
```

To inspect CPU, also read `cpu.max`/`cpu.stat` as in section 3. Paths assume cgroup v2; if files do not exist, locate the appropriate controller mount rather than assuming ACK failed to set limits.

### 8.2. Cross-Checking JVM Runtime

If the image includes `jcmd` (typical of JDK images, not every JRE/runtime image):

```bash
# Run directly in the container; Java is typically PID 1.
kubectl -n demo exec <orders-api-pod> -c orders-api -- \
  jcmd 1 VM.flags

# If NMT was enabled at JVM startup:
kubectl -n demo exec <orders-api-pod> -c orders-api -- \
  jcmd 1 VM.native_memory summary scale=MB
```

`jcmd` requires attach permissions and presence in the image; `PID=1` holds only if Java is actually PID 1. If it fails, check processes, user permissions, and image contents rather than assuming the JVM ignored cgroups.

To measure native memory, enable **Native Memory Tracking** in test environments at startup:

```bash
-XX:NativeMemoryTracking=summary
```

Then run `jcmd <pid> VM.native_memory summary` to view JVM memory breakdowns; NMT adds overhead and **does not cover all third-party JNI/native `malloc` allocations**. Do not enable `detail` by default in high-load production; use it only for controlled investigations.

### 8.3. Which Values Must Be Verified?

| Where to Check | Expected Values | Purpose |
| --- | --- | --- |
| Kubernetes Deployment/Pod | `limits.cpu=1500m`, `limits.memory=1Gi` | Confirm manifests were applied. |
| cgroup | CPU quota, memory max, throttling, OOM events | Confirm kernel enforcement. |
| JVM | `UseContainerSupport=true`, `MaxHeapSize`/`Runtime.maxMemory()`, `availableProcessors()` | Verify ergonomics and override flags. |
| JVM/GC logs | Active collector, pre/post-GC heap, pauses, allocation pressure | Assess heap/CPU pressure. |
| Container metrics | Memory working set/RSS, CPU usage, throttled periods/seconds | Measure total process footprint beyond heap. |

If numbers mismatch, check `LimitRange`, Helm values, args/entrypoint ordering, init containers, namespaces, and flag overrides baked into the image.

## 9. Distinguishing Types of "Out of Memory"

### 9.1. Java `OutOfMemoryError: Java heap space`

**Signs:** JVM exception; heap exhausted or GC cannot reclaim enough; may show `GC overhead limit exceeded` depending on collector. Common causes are unbounded caches, long-lived object retention, oversized batches, or too small a heap.

**Investigation:** heap usage, allocation rate, GC logs, securely handled heap dumps, and object retention. If `ExitOnOutOfMemoryError` is set, the JVM exits immediately on OOME and the Pod restarts per policy. This does not prove the container breached its cgroup limit.

### 9.2. Java `OutOfMemoryError: Metaspace` or `Direct buffer memory`

**Signs:** errors in class metadata or direct buffers despite free heap space. Occurs with excessive classloaders, dynamic class generation, or too low a `MaxDirectMemorySize`.

**Investigation:** NMT, classloader metrics, thread counts, direct buffer metrics, and native memory. Do not simply raise `-Xmx`, as that shrinks native memory headroom.

### 9.3. Container `OOMKilled` / Exit Code 137

**Signs:** `kubectl describe pod` or `containerStatuses[].lastState.terminated.reason` shows `OOMKilled`; exit code is typically **137** when terminated by SIGKILL. However, exit code 137 **alone does not prove OOM**, as a process can receive SIGKILL for other reasons.

**Investigation:** cross-check `memory.max`, `memory.current`, `memory.events`/`oom_kill`, container RSS/working set, JVM heap, and restart timestamps. When killed by the kernel, the JVM may not write stack traces or heap dumps: the kernel terminates the process before the JVM handles the error.

```bash
# Get the last termination reason of the container.
kubectl -n demo get pod <orders-api-pod> \
  -o jsonpath='{.status.containerStatuses[?(@.name=="orders-api")].lastState.terminated.reason}'

# Fetch logs from the previous run if the container restarted.
kubectl -n demo logs <orders-api-pod> -c orders-api --previous
```

### 9.4. Node Memory Pressure and Eviction

A Pod can be **Evicted** due to node-level resource pressure, distinct from a container `OOMKilled` on its cgroup limit. Inspect `kubectl describe node`, Pod events, node usage, and workload requests/limits. Setting memory `requests` far below steady usage increases eviction risk when the node runs low on RAM.

## 10. Reading CPU Metrics and Handling CPU Throttling

On ACK, combine CloudMonitor / Managed Service for Prometheus or compatible metrics systems depending on installed cluster add-ons. Key signals:

| Signal | Meaning | How to Use |
| --- | --- | --- |
| `container_cpu_usage_seconds_total` | Total CPU time consumed by the container. | Take `rate()` to inspect actual CPU over time. |
| `container_cpu_cfs_throttled_periods_total` | Number of throttled CFS periods (where exported). | Compare rate against total periods to spot quota stalls. |
| `container_cpu_cfs_throttled_seconds_total` | Total throttled time per CFS stats. | Correlate with latency; do not directly read as "N lost CPU seconds" for all workloads. |
| `container_memory_working_set_bytes` | Working set estimate from container metrics. | Compare against memory limit; not identical to Java heap. |
| `container_memory_rss` | Container resident memory per exporter. | Helps distinguish native/heap growth from page cache fluctuations. |
| `jvm_memory_used_bytes` / `jvm_memory_max_bytes` | JVM memory per pool (Micrometer/JMX naming varies). | Measure heap/metaspace pools; does not replace container metrics. |
| GC pauses / allocation / thread count | GC intensity, pauses, thread counts. | Evaluate heap, contention, and JVM behavior. |

Illustrative PromQL **only when the cluster exports those exact metrics**; adjust labels for your environment:

```promql
# Percentage of CPU quota periods throttled over a 5-minute window.
100 * rate(container_cpu_cfs_throttled_periods_total{
  namespace="demo", container="orders-api"
}[5m])
/
clamp_min(rate(container_cpu_cfs_periods_total{
  namespace="demo", container="orders-api"
}[5m]), 1e-9)
```

High throttling ratios during CPU-bound workloads paired with rising `p95/p99 latency` signal a need to review CPU limits, concurrency, and GC/JIT. However, throttled period percentage alone does not show exact latency impact; also inspect **throttled time**, CPU usage, bursts, and request traces.

### Handling High CPU Throttling

1. Cross-check `cpu.max` and `cpu.stat` with Kubernetes limits to confirm whether quota is enforced.
2. Identify where CPU time goes: business logic, GC, JIT, serialization, TLS, or busy loops. Use JFR/profilers/traces safely.
3. Eliminate wasted work, batch appropriately, optimize queries, and cap thread pools/concurrency.
4. Test raising the CPU limit or scaling horizontally if budget and downstream capacity allow. **Increasing CPU requests** only helps scheduling and CPU weight under contention; it does not raise CPU quota while `limits.cpu` stays fixed.
5. Re-run load tests under equivalent conditions and compare `p95/p99`, throughput, throttling, and cost.

Never "fix" CPU issues by raising `-XX:ActiveProcessorCount` above the quota: that only tricks the JVM into thinking more CPUs exist without granting real CPU. Conversely, setting it too low can starve GC despite available container headroom.

## 11. Operational Risks and Quick Diagnostics

| Symptom | Likely Cause | What to Check First |
| --- | --- | --- |
| Container restarts, `OOMKilled` | Heap + native + page cache exceeds limit. | `kubectl describe`, cgroup `memory.events`, RSS/working set, heap/native metrics. |
| `Java heap space` below container limit | Heap too small or object retention/leak. | GC logs, heap usage, allocation/retained objects, `-Xmx`. |
| High RSS with low heap usage | Direct buffers, metaspace, thread stacks, JNI, mmap, or caches. | NMT, buffer pools, classloaders, thread counts, cgroup metrics. |
| High p99 latency, CPU near limit | CPU throttling or GC/JIT CPU saturation. | `cpu.stat`, throttled periods/time, GC logs/traces. |
| Low CPU usage yet slow requests | I/O wait, exhausted thread/DB pools, locks, external APIs. | Thread dumps, pool metrics, traces, network latency. |
| Heap exceeds 1Gi under a 1Gi memory limit | JVM misses cgroups or `-Xmx`/`-XX:MaxRAM` overrides it. | `-XshowSettings:system`, `PrintFlagsFinal`, JDK image and cgroups. |
| Direct buffer OOME after enabling `MaxDirectMemorySize` | Off-heap cap too low or abnormal buffering. | NIO/Netty metrics, NMT, peak traffic, revert/tune after load test. |
| Pod Pending, unschedulable | Sum of requests exceeds node allocatable CPU/RAM or quota. | `kubectl describe pod`, node allocatable, namespace `ResourceQuota`. |
| Pod Evicted without JVM OOME | Node memory pressure, QoS/requests, kubelet eviction. | Pod events, node pressure, requests vs. usage. |

### Common Configuration Mistakes

- **Mistake 1:** setting `-Xmx1024m` with `limits.memory=1Gi` assuming heap equals total RAM. Always reserve native/cgroup headroom.
- **Mistake 2:** using a non-container-aware JDK while assuming memory limits apply to the heap. Always verify with `Runtime.maxMemory()` and cgroup commands.
- **Mistake 3:** enlarging every thread pool to "use more CPU" inside a `500m` container. Measure contention/throttling and bound concurrency.
- **Mistake 4:** increasing memory request while leaving memory limit untouched and expecting OOMs to disappear. Requests govern placement; limits remain the cap.
- **Mistake 5:** setting `-XX:MaxRAMPercentage=85` everywhere. Many Java services have substantial native overhead; safe ratios depend on workload.
- **Mistake 6:** changing collector, heap size, CPU limit, thread pools, and HPA policies simultaneously. That makes attributing changes nearly impossible.
- **Mistake 7:** writing heap dumps to `emptyDir.medium=Memory` in a container near its limit. The dump consumes cgroup RAM, accelerating OOM; heap dumps can also contain sensitive data.

## 12. Data-Driven Tuning Workflow

### Step 1 — Define SLOs and Cost Targets

Specify target throughput (requests/s), `p95/p99`, startup time, restart rate, vCPU/RAM budget, and max scale. HTTP APIs, messaging consumers, batch jobs, and cron workloads each have distinct profiles.

### Step 2 — Capture Baseline Before Tuning

On the current image/JDK/ACK node pool, record:

- Requests/limits, actual cgroup CPU/memory limits, and `availableProcessors()`.
- `Runtime.maxMemory()`, post-GC heap used, GC pauses/rate, allocation rate.
- Container peak memory (working set, RSS, cgroup events) and CPU throttling.
- DB connections, thread pools, thread counts, native memory, traffic bursts.

### Step 3 — Form a Hypothesis and Change One Key Variable

For example: "`OOMKilled` occurs when peak heap reaches ~600Mi and native reaches ~500Mi in a 1Gi container." Try **lowering `MaxRAMPercentage` from 65 to 50**, or raising the memory limit if workload needs and cost permit. Another case: "high p99 correlates with 40% throttled periods"; try raising the CPU limit from 500m to 1000m or lowering CPU-bound concurrency. Act only after metrics confirm the issue.

### Step 4 — Load Test in a Production-Equivalent Setup

Run at least three profiles: idle/startup, steady load, and burst/peak; optionally add soak testing to uncover cache/classloader/native leaks. Measure p95/p99, GC, OOM/restarts, throttling, pool saturation, and cost. Local laptops without cgroup quotas do not represent ACK production.

### Step 5 — Roll Out Gradually and Monitor

Apply changes via Deployment/Helm/IaC; roll out to a few Pods or a canary first per system practice. Watch `OOMKilled`, restart counts, CPU throttling, GC, throughput, and latency. Keep a ready rollback plan if KPIs regress, avoiding unconditional resource bumps that inflate bills.

## 13. Hands-On Labs

### Lab A — Observing Container Limits

Prepare an ACK/test Kubernetes cluster with deploy permissions, a JDK 17/21 image, and the `RuntimeSizing` program:

1. Deploy the container with `requests.cpu=500m`, `limits.cpu=1500m`, `requests.memory=512Mi`, `limits.memory=1Gi`.
2. Run `java -XshowSettings:system -version` or `RuntimeSizing` **under those exact limits**, recording `availableProcessors()` and max heap.
3. Read `cpu.max` and `memory.max` (or cgroup v1 equivalents).
4. Set `MaxRAMPercentage` to **40**, **55**, and **65** sequentially in the test environment, redeploy, and compare `MaxHeapSize`. Never rely on a single estimated number.
5. Explain why `MaxHeapSize` changes while `limits.memory` stays constant.

### Lab B — Distinguishing Heap OOME from cgroup OOM

1. Enable GC logging and metrics in the test environment; use a controlled, bounded allocation workload.
2. With a small `-Xmx` and plenty of container memory limit headroom, apply heap pressure to observe `OutOfMemoryError`; **never run this on a production cluster**.
3. In a separate test, observe `OOMKilled` in a container with a tight memory limit and high native/memory consumption; inspect Pod events and `memory.events`.
4. Build a comparison table: JVM stack trace present/absent, kernel kill yes/no, heap usage, RSS, and restart reason.

### Lab C — Testing CPU Throttling

1. Set `limits.cpu=500m` and run controlled CPU-bound load; measure `cpu.stat`, p95 latency, and throughput.
2. Raise the limit to `1500m` under the same load and JVM flags; compare JVM-reported CPUs, CPU usage, and throttling.
3. Only with evidence of mismatched concurrency, test `-XX:ActiveProcessorCount=1` or `2` and re-measure.
4. Document the configuration with the best latency and cost rather than assuming "more threads means faster."

### Lab D — Building a Memory Budget

For a `1Gi` container, draft an initial budget covering heap, metaspace, threads, direct buffers, native overhead, and headroom. Use NMT in test and container metrics to compare estimates with reality. If using native libraries like Netty or JNI, note what NMT **does not** cover and investigate via RSS/cgroups.

### Acceptance Criteria

- [ ] Correctly distinguish requests and limits; understand CPU throttling vs. memory OOM kill.
- [ ] Running JVM accurately detects JDK, cgroups, and resource limits with flag/runtime evidence.
- [ ] Max heap leaves practical headroom for native/off-heap memory; heap is not set equal to container limit.
- [ ] CPU concurrency, GC, and thread pools are measured against quotas; `ActiveProcessorCount` is not overridden blindly.
- [ ] Metrics cover heap/native/container memory, GC, CPU throttling, and Pod restart reasons.
- [ ] Able to distinguish `OutOfMemoryError`, `OOMKilled`, and `Evicted` from observed evidence.
- [ ] Tuning is load-tested with a rollback plan, without leaking heap dumps or sensitive data into logs.

## 14. Self-Check Questions

1. Why can a container with a `1Gi` memory limit still be `OOMKilled` when `-Xmx=768m`?
2. With `requests.cpu=500m` and `limits.cpu=1500m`, what different purposes do CPU request and CPU limit serve?
3. Why cannot `Runtime.maxMemory()` measure RSS or total cgroup memory?
4. If the JVM reports 16 CPUs from the node while the container is limited to 2 CPUs, what should you check before setting `ActiveProcessorCount`?
5. Which commands distinguish a Java heap OOME from a kernel cgroup OOM kill after a Pod restarts?
6. Does lowering `MaxRAMPercentage` always fix `OOMKilled`? List cases where it does not.
7. Why can enlarging a thread pool from 50 to 500 worsen latency even when node CPU is idle?
8. Why cannot NMT replace cgroup metrics when an application relies heavily on JNI libraries?
9. When adjusting `limits.memory` via rolling update, why compare GC pauses, working set, throughput, and cost rather than just restart counts?
10. A Pod uses a sidecar and `emptyDir.medium=Memory`; which memory items must be budgeted for each container and the Pod?

## 15. References

Cross-check documentation against the **ACK, Kubernetes, JDK/JVM, and image versions** in use:

1. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests, limits, cgroups, throttling, and OOM kill.
2. [Kubernetes — Assign CPU Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/) — CPU quotas, requests/limits, and experiments.
3. [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — QoS classes and eviction risks.
4. [Alibaba Cloud ACK — Best practices for production-ready workloads](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/recommended-configurations-for-high-reliability) — requests, limits, resource profiling, and reliable operations.
5. [Alibaba Cloud ACK — View and modify pod configurations](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/manage-pods) — managing requests/limits via the ACK console.
6. [Alibaba Cloud EDAS — Configure Java startup parameters for Kubernetes applications](https://www.alibabacloud.com/help/en/edas/user-guide/configure-java-startup-parameters) — JVM heap, GC, and performance on ACK.
7. [Oracle JDK 21 — The java Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — `UseContainerSupport`, `MaxRAMPercentage`, `ActiveProcessorCount`, `-Xlog:os+container`, and JVM flags.
8. [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html) — NMT scope, `jcmd`, and overhead.
