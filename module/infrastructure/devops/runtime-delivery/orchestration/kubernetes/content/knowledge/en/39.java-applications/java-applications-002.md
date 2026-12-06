# Configuring Container-Aware JVMs and Balancing Heap vs. Non-Heap Memory

A Java application that runs stably on a developer machine can repeatedly restart in Kubernetes when deployed into a Pod with a `1Gi` memory limit. Application logs show no `java.lang.OutOfMemoryError`, yet `kubectl describe pod` reveals that the previous container terminated with `reason: OOMKilled`. A common cause is that **the JVM heap accounts for only part of a Java process's memory**: outside the heap are metaspace, thread stacks, direct buffers, code cache, garbage collector (GC) structures, native libraries, and other allocations counted against the container limit.

Therefore, setting `-Xmx` equal to `resources.limits.memory` does not mean "utilizing all available RAM"; doing so typically **leaves no budget for non-heap memory** and increases the risk of the OS terminating the process. Conversely, setting the heap too low can trigger continuous GC, higher latency, or `OutOfMemoryError: Java heap space` even while the Pod still has unused memory capacity.

This lesson belongs to the **Java Applications** chapter in the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects JVM internals with cgroups, `requests/limits`, Pods, Deployments, probes, autoscaling, and a safe observe-tune-rollout workflow on Kubernetes.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between Kubernetes `memory request`, `memory limit`, and JVM `max heap`.
- Determine the conditions for JVM container awareness on the JDK/HotSpot version in use.
- Estimate a memory budget for heap and non-heap categories instead of picking a fixed percentage blindly.
- Select and verify `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage`, `-XX:InitialRAMPercentage`, `-XX:MaxDirectMemorySize`, and related flags.
- Distinguish container `OOMKilled` from JVM-thrown `OutOfMemoryError` as well as native memory exhaustion.
- Use `kubectl`, GC logs, `jcmd`, Native Memory Tracking (NMT), and cgroup metrics to isolate issues.
- Design Deployments, probes, and rollouts with resource limits, observing real behavior before further tuning.

## 2. Three Distinct Limit Layers: Scheduler, Cgroup, and JVM

Suppose a Java container is declared as:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

Three concepts must be separated:

| Layer | Quantity | Who uses it? | Meaning |
| --- | --- | --- | --- |
| **Kubernetes scheduling** | `requests.memory: 512Mi` | Scheduler | Used when deciding whether a node has enough resources to place the Pod; not a hard RAM cap on the process. |
| **Container runtime / Linux cgroup** | `limits.memory: 1Gi` | Kernel and runtime | Upper bound of memory the container may use within its cgroup; exceeding it can trigger an OOM kill. |
| **JVM heap policy** | `-Xmx` or `MaxRAMPercentage` | JVM | Maximum limit on the **Java heap**, not the ceiling for total process/container memory. |

`requests.memory` affects scheduling and resource reservation for the Pod under resource management; it does **not** cause the JVM to pick `-Xmx = 512Mi`. `limits.memory` is the ceiling typically read by a container-aware JVM when calculating default or percentage-based heap sizes.

### 2.1. From Pod to Linux Cgroup

```mermaid
flowchart TD
    DEP["Deployment: replicas + Pod template"] --> POD["Pod"]
    POD --> SCHED["Scheduler uses resource requests"]
    SCHED --> NODE["Node with sufficient capacity"]
    NODE --> CG["Container runtime creates cgroup"]
    CG --> LIM["Cgroup: memory limit/accounting"]
    LIM --> JVM["JVM: container awareness"]
    JVM --> HEAP["Max Java heap"]
    JVM --> NATIVE["Native / non-heap / threads"]
    HEAP --> OOM{"Total memory hits limit?"}
    NATIVE --> OOM
    OOM -->|"Yes, cannot reclaim enough"| KILL["Kernel OOM kill -> restart per Pod policy"]
```

In modern Linux-based Kubernetes clusters, the runtime sets up a cgroup corresponding to the container's limits. A container-aware JVM can read the cgroup to determine the **effective memory limit**, without basing heap calculations on the entire physical RAM of the node.

However, cgroup detection depends on the **JDK distribution, patch level, Linux kernel, cgroup v1/v2, and how the JVM is launched**. Never assume every `java -version` detects container limits accurately, especially with older JDKs or custom images.

### 2.2. When No Memory Limit Is Declared

If a container has no `limits.memory`, the JVM may compute its heap from the memory it sees at the OS or parent cgroup level, depending on version and configuration. In a shared-node cluster, the resulting heap can exceed what is actually safe for the workload. The container can also still suffer from node memory pressure or eviction when the node runs low on resources.

Thus, "omitting the limit so the JVM can freely use RAM" is **not** an automatically viable policy. You must evaluate capacity, requests, QoS, node eviction policies, HPA/VPA (if used), and infrastructure-level limits.

### 2.3. What Happens When the Limit Is Exceeded?

When cgroup-accounted usage hits the limit and the kernel cannot reclaim enough memory, processes inside the cgroup can be terminated by the OOM killer. In Kubernetes, the container often shows `lastState.terminated.reason: OOMKilled` and frequently exit code `137` (killed by `SIGKILL`). However, **exit code 137 alone does not prove memory OOM**; always cross-check `reason`, Events, and metrics.

Java does not necessarily get a chance to print a stack trace, write a heap dump, or execute shutdown hooks when hit by `SIGKILL`. That is the fundamental difference from an `OutOfMemoryError` thrown by the JVM itself.

## 3. JVM Container Awareness: Verify Instead of Guessing

### 3.1. Support by JVM Version

In modern HotSpot releases, `-XX:+UseContainerSupport` is typically enabled by default, allowing the JVM to use cgroup information when determining memory/CPU limits. Container support was introduced in modern JDK lines and backported to certain JDK 8 branches; full cgroup v2 support also depends on patch milestones and vendor.

Practical rules:

1. Record the **exact** vendor, major, minor, and patch/build via `java -version`, rather than simply saying "Java 8" or "Java 17".
2. Check whether the runtime uses cgroup v1 or v2, and whether the JVM detects the container's limit accurately.
3. Verify the **actual MaxHeapSize** inside the production image; do not infer it from another JDK's default table.
4. If an older runtime does not support the current cgroup version, prioritize upgrading to a supported JDK release per your release plan; fixed `-Xmx` flags are only a partial control and do not fix every CPU/memory detection issue.

Example commands you can run **inside a Java container that has a JDK and shell**:

```bash
java -version

# Flag values for a newly launched JVM inside the same container/cgroup
java -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'UseContainerSupport|MaxHeapSize|InitialHeapSize|MaxRAMPercentage|InitialRAMPercentage'

# On JDKs supporting this option, view OS/container resource settings
java -XshowSettings:system -version
```

`java -XshowSettings:system` may not be supported on older JDKs. Some distroless images lack a shell, `grep`, or `java` on PATH; in those cases use an appropriate debug/JDK image per operational policy rather than adding tools to production containers solely for inspection.

The output of `java -XX:+PrintFlagsFinal` inside a container reflects the **configuration of a new Java process**, not necessarily the running application process (which may have different flags/entrypoint). To inspect the live process, use `jcmd` if available, as shown in the diagnostics section below.

### 3.2. Cgroup v1 and v2

On Linux, you can inspect the **available cgroup paths from inside the container**:

```bash
# Common on cgroup v2; "max" means no limit at that level
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current

# On cgroup v1 environments, paths may vary depending on mount layout
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
```

Not all of these paths **necessarily exist** and they may require interpreting the cgroup/namespace hierarchy; run only the commands appropriate for your system. Do not treat an enormous number from cgroup v1 as a usable memory limit if it represents "unlimited".

When checking Java running in a container limited to `1Gi`, we expect the JVM to use a corresponding effective limit rather than sizing heap against a `64Gi` node. If the numbers differ, check the JDK version, cgroup v2 support, `UseContainerSupport` flag, any manually set `MaxRAM`, and cgroup topology.

### 3.3. CPU Also Affects JVM Memory

Container awareness does not apply solely to heap. The effective CPU count can influence:

- The number of GC worker threads and the behavior of different collectors.
- The number of JIT compiler threads and JVM background threads.
- `Runtime.availableProcessors()`, which applications and frameworks use to size thread pools automatically.

With low CPU limits, the application may perform GC or startup more slowly, while excessive threads increase native memory consumption. `-XX:ActiveProcessorCount` can be used in certain scenarios to adjust how many processors the JVM sees, but **should not be set arbitrarily** as it alters GC and concurrency behavior. Measure latency, throughput, thread count, and CPU throttling.

## 4. Java Memory Is More Than Just Heap

### 4.1. Container Memory Budget Diagram

```mermaid
flowchart TD
    LIMIT["Container memory limit: 1Gi"] --> HEAP["Java heap: objects, arrays"]
    LIMIT --> META["Metaspace + class metadata"]
    LIMIT --> THREADS["Thread stacks + TLS"]
    LIMIT --> DIRECT["NIO direct buffers / native allocations"]
    LIMIT --> CODE["JIT code cache"]
    LIMIT --> GC["GC structures + JVM internals"]
    LIMIT --> OTHER["JNI, malloc, mmap, filesystem cache, tmpfs..."]
    HEAP --> TOTAL["Total memory accounted by cgroup"]
    META --> TOTAL
    THREADS --> TOTAL
    DIRECT --> TOTAL
    CODE --> TOTAL
    GC --> TOTAL
    OTHER --> TOTAL
```

This is a conceptual model, not a simple additive sum of raw metrics. Some categories use different accounting methods or share memory pages; `reserved` virtual memory differs from `committed` and actual resident memory. When investigating, cross-check **JVM metrics**, **process RSS**, and **cgroup usage** to avoid double counting.

### 4.2. Main Regions

| Component | What does it hold? | Symptoms / Risks |
| --- | --- | --- |
| **Java heap** | Objects, arrays, application data managed by GC. | `OutOfMemoryError: Java heap space`, elevated GC; can trigger cgroup kill if total footprint exceeds limit. |
| **Metaspace** | Class metadata, class loaders, and related native structures. | `OutOfMemoryError: Metaspace`; grows with class/class-loader count or reload leaks. |
| **Code cache** | Machine code generated by the JIT compiler. | When full, performance degrades as JIT stops compiling; usage adds to native footprint. |
| **Thread stacks** | Stacks for Java/native threads, governed by `-Xss` and runtime. | Many threads increase native memory demand; can hit `unable to create native thread` due to memory or process/thread limits. |
| **Direct buffers / off-heap** | `ByteBuffer.allocateDirect`, Netty, NIO, and off-heap allocators. | `OutOfMemoryError: Direct buffer memory` or rising RSS even while heap stays flat. |
| **GC/JVM native structures** | Bookkeeping, remembered sets, GC threads, compiler/runtime metadata. | Footprint grows with heap size, collector, configuration, and workload. |
| **JNI/native libraries** | `malloc`, compression, SSL, image/data libraries, allocators. | Can leak off-heap; will not necessarily appear in a heap dump. |
| **Filesystem cache, `tmpfs`, memory-backed `emptyDir`** | File cache and data stored in RAM-backed filesystems. | Cgroup usage can climb even while `jcmd GC.heap_info` looks normal. |

A heap dump mainly captures **objects on the heap**; it does not fully explain native allocations, kernel page cache, or `emptyDir.medium: Memory` data.

### 4.3. Threads: Even a Small Heap Configuration Can Exhaust RAM

Suppose an application spawns hundreds of background threads or an HTTP framework allocates too many threads due to pool settings. Each thread requires a native stack and control structures. `-Xss1m` is the default stack size in many HotSpot setups, though **you should not assume** every thread consumes a full 1Mi of RSS; stacks have a reserved portion and an actually touched (resident) portion.

Reducing `-Xss` or thread counts can ease memory pressure, but cutting stack size too aggressively can cause `StackOverflowError`. Prefer sizing thread pools to match CPU and workload, measure actual thread counts, and test changes under load.

### 4.4. Direct Memory and Frameworks

Some Java servers use Netty/NIO to manage network buffers off-heap. Direct memory can spike under heavy load, high connection counts, or when buffers are held too long. Depending on the JVM/framework, the default direct memory limit may relate to the heap limit, yet it is **not** a guarantee that total native memory stays bounded by `-Xmx`.

`-XX:MaxDirectMemorySize=128m` caps the direct buffer pool managed by this JVM mechanism; it does **not** cap all off-heap memory or JNI/malloc allocations. Setting it below real demand causes `Direct buffer memory` errors; setting it too high allows the cgroup to kill the container before the JVM hits the direct memory cap.

## 5. Calculating a Heap Budget from the Memory Limit

The design principle is:

```text
Container memory limit
  >= peak Java heap resident/committed
   + peak native/non-heap memory
   + other cgroup-accounted memory
   + headroom for variance and measurement error
```

There is no universal `-Xmx` ratio that fits every Java service. The right ratio depends on the framework, thread count, metaspace, direct buffer usage, collector, classpath, traffic, and other processes in the container.

### 5.1. A 1Gi Example: Why Is `-Xmx 1Gi` Dangerous?

Assume a container limit of `1Gi = 1024Mi`.

| Configuration | Theoretical max heap | Remaining budget before native and other items | Assessment |
| --- | ---: | ---: | --- |
| `-Xmx1024m` | 1024Mi | 0Mi | Leaves virtually no room for non-heap, GC, stacks, cache; high OOMKilled risk. |
| `-Xmx768m` | 768Mi | 256Mi | May work for compact apps, easily runs short with many threads/direct buffers. |
| `-Xmx512m` | 512Mi | 512Mi | Safer starting point for measuring native footprint. |
| `-XX:MaxRAMPercentage=50.0` | ~512Mi if JVM sees effective 1Gi limit | ~512Mi | Good for testing, though dependent on runtime and other flags. |
| `-XX:MaxRAMPercentage=60.0` | ~614Mi | ~410Mi | Can work if native footprint is low and verified under load. |

`-Xmx512m` and `MaxRAMPercentage=50.0` yield similar values **when the effective limit is truly 1Gi**, yet they behave differently: `-Xmx` is fixed, whereas the percentage scales with whatever memory limit the JVM sees. When `-Xmx` is explicitly specified, that fixed max heap value typically takes precedence over `MaxRAMPercentage`.

Do not pick 50% merely because of this table. For apps with thousands of classes, many threads, and large Netty direct buffers, even 50% can be too high; for a low-thread batch app, 50% may waste heap and trigger unnecessary GC.

### 5.2. A Budgeting Breakdown for Formulating Hypotheses

Suppose a `1Gi` container starts with a `512Mi` heap cap and we draft an *estimate* (not values guaranteed by the JVM):

| Category | Estimated peak under load |
| --- | ---: |
| Heap able to grow up to max | 512Mi |
| Metaspace/class loading | 96Mi |
| Direct buffers/NIO | 96Mi |
| Thread stacks and related structures | 64Mi |
| Code cache/JIT | 64Mi |
| Other GC/JVM native | 64Mi |
| Headroom for cache/tmpfs, spikes, and margin | 128Mi |
| **Total estimate** | **1024Mi** |

These numbers illustrate the **budgeting method** only. Some workloads exceed 96Mi of metaspace, or see direct buffers spike at peak traffic. Thread stack reserved virtual memory does not equal RSS usage. A table cannot guarantee immunity from OOM: measure in a realistic environment while avoiding double-counting memory reported across overlapping metrics.

### 5.3. When Limits Change Across Environments

If a Deployment using the same image runs in test at `1Gi`, staging at `2Gi`, and production at `4Gi`, using a percentage lets the heap scale with the limit. However, thread pools, direct memory, connection counts, and metaspace **do not scale linearly with heap**.

For example, at `2Gi`, `MaxRAMPercentage=60.0` sets max heap near `1229Mi`, leaving roughly `819Mi` for other items and headroom. Only adopt 60% after observing peak RSS/cgroup usage and actual performance.

A batch workload with large native spikes, compression libraries, memory-mapped files, or thousands of threads may need a lower ratio. With Kubernetes HPA or VPA, verify that changing limits does not alter heap/GC behavior unexpectedly.

## 6. Common JVM Options

| HotSpot Option | Controls | Usage and Notes |
| --- | --- | --- |
| `-Xmx512m` | Absolute maximum heap limit. | Predictable for a single sizing; must be updated when container limit changes. |
| `-Xms256m` | Initial/minimum heap per JVM behavior. | Too large increases initial footprint; too small triggers frequent heap expansions. |
| `-XX:MaxRAMPercentage=50.0` | Computes max heap from effective RAM seen by JVM. | Does not protect non-heap; verify container awareness and effective flags. |
| `-XX:InitialRAMPercentage=20.0` | Computes initial heap as a percentage of effective RAM. | Impacts startup/GC; measure with workload. |
| `-XX:MinRAMPercentage` | Percentage heap policy for small memory limits. | Misleading name: not simply "min heap"; consult your HotSpot version docs. |
| `-XX:MaxDirectMemorySize=128m` | Caps direct buffers managed by HotSpot. | Does not bound all JNI/native allocations; too low causes Direct buffer OOME. |
| `-XX:MaxMetaspaceSize=...` | Metaspace ceiling. | Consider only with clear measurements; too low triggers Metaspace OOME. |
| `-Xss...` | Java thread stack size. | Tune carefully; test deep recursion and `StackOverflowError`. |
| `-XX:ReservedCodeCacheSize=...` | JIT code cache region. | Too small a cap can degrade compilation and throughput. |
| `-XX:+UseContainerSupport` | Uses container limits if supported by JVM. | Usually on by default in modern HotSpot; verify runtime and cgroup. |
| `-XX:+ExitOnOutOfMemoryError` | Exits the JVM when a JVM-handled `OutOfMemoryError` occurs. | Helps trigger policy-based restarts; does **not** turn OOMKilled into a Java OOME. |
| `-XX:+HeapDumpOnOutOfMemoryError` | Writes a heap dump on certain Java OOMEs. | Requires disk space, permissions, and file security; kernel OOMKilled usually produces no dump. |
| `-XX:NativeMemoryTracking=summary` | Enables NMT to diagnose JVM native memory. | Adds overhead; must be set at JVM startup, does not cover all native allocations. |

### 6.1. Fixed `-Xmx` or Percentage?

**Use a fixed `-Xmx`** when workload, Pod memory limit, and capacity are stable; you want an explicit budget and want to raise limits without accidentally enlarging the heap. Example: `limits.memory=1Gi`, `-Xmx512m`.

**Use `MaxRAMPercentage`** when the same artifact runs across multiple container sizes and you want the heap to scale with the effective limit. Example: `limits.memory=1Gi`, `-XX:MaxRAMPercentage=50.0`; verify the JDK reads the cgroup accurately and no wrapper or environment variable injects a conflicting `-Xmx`.

Avoid setting conflicting flags simultaneously across Docker entrypoints, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and the command line without checking **effective flags**. Flag ordering and launcher parsing can alter the final option; never guess solely from manifest strings.

### 6.2. Should `-Xms` Equal `-Xmx`?

`-Xms = -Xmx` can reduce heap resizing overhead under steady load, but it also causes the JVM to maintain a larger heap from the start, potentially increasing footprint/committed memory and startup time. For small Pods or highly elastic workloads, consider setting `Xms` lower than `Xmx` and measuring GC impact. There is no universal rule requiring `Xms` to equal `Xmx` for Kubernetes apps.

### 6.3. Warning on Hard Non-Heap Caps

Lowering `MaxDirectMemorySize`, `MaxMetaspaceSize`, or `Xss` should only be done with evidence identifying that region as the culprit. An overly tight cap can turn a **cgroup OOMKilled** failure into an in-app **OutOfMemoryError** without actually improving availability.

In other words, memory ceilings are no substitute for fixing memory leaks, thread pool sizing, or the volume of data loaded into memory.

## 7. Example Manifest for Spring Boot on Kubernetes

Assume the application image runs a **compatible JDK 17 or 21**, listens on port `8080`, and exposes Spring Boot Actuator readiness/liveness endpoints. This is an **illustrative manifest with placeholders**, not a ready-to-run production image.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example.com/team/orders-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: JAVA_TOOL_OPTIONS
              value: >-
                -XX:MaxRAMPercentage=50.0
                -XX:InitialRAMPercentage=20.0
                -XX:MaxDirectMemorySize=128m
                -XX:+ExitOnOutOfMemoryError
                -Xlog:gc*:stdout:time,level,tags
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
          resources:
            requests:
              cpu: "250m"
              memory: "768Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Example prerequisites:** namespace `shop` must exist; the image under `registry.example.com` is a placeholder; the application must actually serve Actuator endpoints and use a Spring Boot/JDK version that understands these flags. If Actuator runs on a separate management port or custom path, update the probes accordingly. The `-Xlog` syntax is for modern JVMs—**do not use it verbatim on older HotSpot Java 8 releases**.

### 7.1. Meaning of Each Choice

- `limits.memory=1Gi` enforces the cgroup limit on the **app container**; `requests.memory=768Mi` informs scheduling and does not determine `-Xmx`.
- `MaxRAMPercentage=50.0` sets max heap to roughly `512Mi` when the JVM sees a 1Gi limit; the remainder must cover non-heap, other memory, and headroom.
- `MaxDirectMemorySize=128m` acts as a guard on direct buffers, without removing the need to measure native memory.
- `InitialRAMPercentage=20.0` avoids committing the entire max heap at startup.
- `ExitOnOutOfMemoryError` helps in some recovery policies, though it forces a container restart whenever the JVM detects an OOME. Keep logs/metrics to find root causes rather than treating restarts as a fix.
- `startupProbe` allows slow-starting apps time before liveness/readiness are evaluated; `readinessProbe` controls whether the backend receives traffic from the Service.
- `maxUnavailable=0` and `maxSurge=1` aim to preserve old Pods during rollout until new Pods are ready, subject to capacity, scheduling, readiness, and startup time. Zero interruption is not guaranteed without spare capacity.

In real environments, evaluate `securityContext`, image digests, PodDisruptionBudgets, topology spread, metrics, and framework liveness guidance. **Do not** treat probe failures caused by GC pauses as a reason to blindly raise memory limits; check heap pressure, CPU throttling, or dependency issues first.

### 7.2. If You Want a Fixed Heap

You can replace the two percentage flags with:

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-Xms256m -Xmx512m -XX:MaxDirectMemorySize=128m"
```

This is an **alternative**, not something to append unchecked onto existing flags. Measure the JVM's effective flags after startup, then compare warm-up duration, heap occupancy, GC pauses, throughput, and peak cgroup memory.

### 7.3. Sidecars and Total Pod Memory

If a Pod includes a sidecar proxy, log agent, or monitoring agent, **each container** usually has its own requests/limits. Sidecar memory usage is outside the Java heap and is not governed by the app container's `-Xmx`. When planning capacity, sum **the requests/limits and real footprint of all containers in the Pod**, and check Pod-level limits if enabled on the cluster.

## 8. Observing the JVM and Kubernetes: Outside-In Order

### 8.1. Gathering Pod and Container Status

```bash
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe pod POD_NAME -n shop
kubectl logs POD_NAME -n shop -c app --tail=200
kubectl logs POD_NAME -n shop -c app --previous --tail=200
kubectl get events -n shop --sort-by=.metadata.creationTimestamp

# Previous termination details for each container, if present
kubectl get pod POD_NAME -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.lastState.terminated.reason}{"\t"}{.lastState.terminated.exitCode}{"\n"}{end}'
```

Replace `POD_NAME` with the actual Pod name. `--previous` only works when logs from a prior container instance still exist; lacking previous logs does not rule out OOM. In `describe pod`, inspect `Last State`, `Reason`, `Exit Code`, restart count, `Events`, probes, and resource limits.

If Metrics Server is available:

```bash
kubectl top pod -n shop
kubectl top pod -n shop --containers
```

`kubectl top` shows near-current snapshots and may miss a spike a few seconds before an OOM. Use time-series metrics (such as usage/working set/RSS and cgroup OOM events over time) to examine peaks and correlate with traffic, deployments, GC, and startup.

### 8.2. Inspecting the Running JVM

In a container with a JDK and `jcmd`:

```bash
# Assumes the Java process is PID 1; verify the actual PID first
kubectl exec -n shop POD_NAME -c app -- jcmd 1 VM.flags
kubectl exec -n shop POD_NAME -c app -- jcmd 1 GC.heap_info
kubectl exec -n shop POD_NAME -c app -- jcmd 1 VM.command_line
```

Not every Java process is PID 1; some images launch via a shell/wrapper. `jcmd` may be absent from JRE/distroless images, or unable to attach due to user/PID namespace/security policies. Do not arbitrarily alter production images to bundle debug tools; use staging or approved debugging mechanisms.

Cross-check:

- `MaxHeapSize` against `resources.limits.memory`.
- Actual runtime configuration against `JAVA_TOOL_OPTIONS`, JVM command line, and JDK vendor/version.
- Heap **used/committed/max** along with GC pauses/promotion; do not rely solely on a single heap-usage-% chart.
- Thread counts, direct buffers, and cgroup memory compared to heap, especially when cgroup usage is near the limit while heap remains low.

### 8.3. Native Memory Tracking (NMT)

To use NMT, the JVM typically must start with:

```text
-XX:NativeMemoryTracking=summary
```

You can then query:

```bash
kubectl exec -n shop POD_NAME -c app -- \
  jcmd 1 VM.native_memory summary scale=MB
```

In NMT output, distinguish **reserved** (virtual address space reserved) from **committed** (memory committed per NMT tracking). Do not sum every reserved value and compare directly against `limits.memory`; large virtual reservations are not necessarily resident in the cgroup footprint.

NMT carries overhead and **does not track every native allocation outside HotSpot**, such as certain JNI/third-party allocators and page cache. Combine NMT with RSS, cgroup metrics, and application metrics; enable it only in suitable environments or diagnostic windows after evaluating its impact.

### 8.4. Reading Kernel and Process Memory

If the container has a shell, you can check:

```bash
# PID 1 is only valid when Java is the main process
grep -E 'VmRSS|VmSize|Threads' /proc/1/status

# For cgroup v2 mounted at the standard path
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

`VmRSS` is the process resident set size and `VmSize` is virtual memory size; both **differ** from `max heap`. `memory.current` reflects cgroup-accounted usage across kernel-tracked memory categories, which can differ from RSS due to page cache, kernel memory, and multiple processes. `memory.events` (when present) shows counters like `oom`/`oom_kill`, though cgroup scope and timing must be matched to the specific incident.

On cgroup v1, paths and metric names differ; do not hardcode a single command across all nodes. Compare metrics from **the same container and timestamp**; a restarted Pod may show numbers completely different from the peak that caused an OOM.

### 8.5. Recommended Dashboard Metrics

| Group | Suggested Metrics / Signals | Questions Answered |
| --- | --- | --- |
| Kubernetes/container | Memory usage/working set/RSS, limit, OOM kill events, restart count. | Is total footprint approaching 1Gi; was there a spike before restart? |
| Java heap | Used/committed/max, old-gen occupancy, GC pause, allocation rate. | Is GC reclaiming memory in time? Is heap cap too low for live set? |
| Non-heap/native | Metaspace, code cache, direct/mapped buffers, NMT committed by category. | Which off-heap region is growing? |
| Threads | Live thread count, thread pool queue, thread stacks, native thread creation failures. | Is there a thread leak, excessive concurrency, or unbounded pool? |
| CPU | CPU usage, throttling, GC CPU, request latency. | Are long GC pauses due to CPU quota/throttling or heap pressure? |
| Workload | RPS, concurrent requests, queue depth, response size, cache size. | Does memory grow with load or drift over time at steady load? |
| Service availability | Readiness, liveness/startup failures, backend endpoints, error rate. | Is disruption caused by restarts, rollouts, probes, or lack of Ready replicas? |

Do not treat `container_memory_working_set_bytes` as an exact substitute for the kernel counter that triggers cgroup OOM. It is useful for trend tracking, though its calculation and included categories differ from total cgroup usage.

## 9. Distinguishing Types of Memory Failures

| Symptom | Likely Failure | Primary Evidence / Action |
| --- | --- | --- |
| `lastState.terminated.reason=OOMKilled`; possibly exit `137` | Cgroup/kernel OOM kill as footprint exceeded limit. | Check `limit`, memory usage/peak/OOM events, native vs. heap, traffic, page cache, sidecars. |
| Log `java.lang.OutOfMemoryError: Java heap space` | Heap insufficient for live objects, memory leak, or huge allocation. | Heap metrics, GC logs, safe heap dump, retention/leak check, review `-Xmx`. |
| Log `OutOfMemoryError: GC overhead limit exceeded` (if enabled) | Excessive time spent in GC with very little memory reclaimed. | GC logs, live set, heap sizing, object retention logic. |
| Log `OutOfMemoryError: Metaspace` | Class/class-loader metadata exceeded space or cap. | Class loader count, metaspace metrics/NMT, cap, class-loader leaks. |
| Log `OutOfMemoryError: Direct buffer memory` | Direct buffer allocation exceeded JVM/available cap. | Direct/mapped buffer metrics, Netty leak detector/allocator, connection/buffer pools. |
| `unable to create native thread` | JVM/OS failed to create thread due to memory, `pids` limit, or OS limits. | Thread count, `-Xss`, process/pids limits, thread pools, native footprint. |
| Pod Ready turns false, liveness restarts without OOM | Probe timeout, GC pause/CPU throttling, slow startup, or dependency issue. | Events, probe endpoint, startup/readiness/liveness, GC & CPU metrics. |
| Exit code `143` after rollout/drain | Usually process received `SIGTERM`. | Inspect rollout/eviction events and lifecycle; do not assume OOM. |

An application can suffer **multiple overlapping failures**: a tiny heap triggers heavy GC, causing liveness timeouts and restarts; or a moderate heap coupled with a native leak causes a kernel OOM kill. Analyze along a timeline rather than slapping on a "needs more RAM" label and blindly raising `limits.memory`.

### 9.1. Scenario: Low Heap Yet Container Still OOMKilled

**Observation:** `limits.memory=1Gi`, `-Xmx512m`. Heap used on dashboards is only `300Mi` when the Pod abruptly restarts with `OOMKilled`.

**Hypothesis:** Direct buffers, native allocations, thread stacks, mmap, page cache, or data on a memory-backed volume spiked; or pre-crash heap metrics missed a short spike.

**Investigation:** Cross-reference peak cgroup usage, RSS, NMT, direct buffer pools, thread counts, `memory.events`, and load charts. If an unbounded thread pool or Netty leak caused the growth, fix the root cause instead of lowering `Xmx` blindly.

### 9.2. Scenario: No OOMKilled, Yet Latency Spikes

**Observation:** Container is `2Gi` but JVM is pinned to `-Xmx256m`. Heap stays nearly full, GC runs constantly, P99 latency climbs, and readiness flaps.

**Hypothesis:** Heap cap is too small for the live set, or an object leak exists.

**Investigation:** Inspect GC logs, allocation rate (bytes/sec), old-gen occupancy after GC, request sizes, caches, and heap dumps (protecting sensitive data). If the live set is legitimate and native headroom is sufficient, a **controlled** heap increase can restore throughput/latency. If a leak exists, raising heap only delays the crash.

### 9.3. Scenario: Restarts After Changing JDK Version

**Observation:** The same `1Gi` manifest with `MaxRAMPercentage=60.0` worked on an older image, but the new image gets OOMKilled or computes a different effective max heap.

**Hypothesis:** Changes in JDK vendor/patch, cgroup support, default GC collector, native memory footprint, base image, JVM flags, or threading model.

**Investigation:** Compare `java -version`, `VM.flags`, cgroup version, NMT, direct memory, and memory metrics across both images under identical load. Do not assume the difference is a "Kubernetes bug", and do not cling to an unpatched old JDK simply because the old memory layout happened to survive.

### 9.4. Scenario: Sidecars Exhaust Pod Capacity

**Observation:** The app container has a `1Gi` limit, while the Pod also runs a `256Mi` sidecar proxy and a `256Mi` log agent; the scheduler only sees small requests and nodes become overloaded.

**Analysis:** The app heap only considers the app container limit; the Pod consumes memory for all containers combined. Low total requests relative to peak usage can trigger node memory pressure, eviction, or headroom starvation across co-located Pods.

**Remediation:** Account for per-container requests/limits, Pod/node peaks, QoS, and topology. Adjust resource planning across the whole Pod and node, not just a single `-Xmx` flag.

## 10. Safe Tuning Workflow: One Change, One Piece of Evidence

### Step 1: Establish a Baseline Before Changing Anything

Record the JDK vendor/version, Kubernetes manifest, resource requests/limits, replicas, heap flags, JVM GC, workload profile, and p95/p99 latency. Capture memory usage/peaks, OOM counts, GC logs, native/non-heap measurements, and thread counts—both right after Pod startup and under heavy load.

```bash
kubectl get deployment orders-api -n shop -o yaml
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe deployment orders-api -n shop
kubectl top pod -n shop --containers
```

Do not look only at a point-in-time snapshot. Correlate restart timestamps with rollouts, traffic spikes, batch jobs, GC pauses, and dependencies.

### Step 2: Select a Hypothesis by Failure Class

If `Java heap space` occurs and after-GC heap stays near `Xmx`, investigate object retention before increasing heap. If `OOMKilled` occurs with low heap, measure native/cgroup memory rather than blaming GC. If `Metaspace`, inspect class loading. If `Direct buffer memory`, check frameworks and direct buffer allocations. If probes time out, inspect startup, GC, CPU, and dependencies.

### Step 3: Recalculate the Budget

For a container limit `L`, select a `heap cap H` such that:

```text
H + native peak + other accounted memory + headroom <= L
```

For example, with `L=1Gi` and measured native+other peaking around `360Mi` under representative load, a `512Mi` heap cap leaves roughly `152Mi` numerically. That figure still must be validated against real peaks, unaccounted categories, workload variance, and measurement overhead. If native peak jumps nonlinearly when load doubles, the budget may no longer hold.

### Step 4: Test in a Representative Environment

Keep the JDK, image, and traffic pattern fixed when comparing flags. Test sequentially:

- Change `MaxRAMPercentage` or `-Xmx` without simultaneously altering limits and thread pools unless necessary.
- Measure after-GC heap, GC pauses, allocation rate, native footprint, RSS/cgroup peak, and latency.
- Verify probes, startup, stress tests with concurrent connections/large payloads, and graceful shutdown.
- Repeat under expected worst-case load, not just idle startup.

If you raise `limits.memory` without raising `requests.memory` to match realistic peaks, the scheduler may overcommit nodes; evaluate availability/QoS and cluster capacity.

### Step 5: Roll Out in Waves, Monitor, and Stay Ready to Roll Back

Make a managed configuration change via GitOps/IaC or your team's rollout process. Use canary or small replica waves if supported. Monitor:

```bash
kubectl rollout status deployment/orders-api -n shop
kubectl get pods -n shop -l app=orders-api -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders-api
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Verify new Pods become Ready and join the Service before terminating old Pods; ensure node capacity supports `maxSurge`; confirm 5xx errors, GC pauses, memory peaks, and OOM counts do not rise. If anomalies occur, roll back via **a tested application configuration** per team process rather than tweaking multiple flags live in production to "try your luck".

### Step 6: Maintain Alerts and Documentation

Record alert thresholds based on peak memory/limit, restarts and OOMKilled events, heap pressure, GC latency, native memory, thread counts, and Service endpoint health. Re-verify whenever upgrading Java, Spring Boot, Netty, GC collectors, or changing OS/cgroup/runtime versions; these changes can alter memory footprint even when resource manifests remain unchanged.

## 11. Budgeting and Diagnostic Practice Exercises

### Exercise A: Choosing Heap for a 1Gi Container

A Deployment has `limits.memory=1Gi`, `requests.memory=512Mi`, and `-Xmx1024m`. Under load, metaspace/direct/threads/native consume an additional `~280Mi`.

**Question:** Why is the OOMKilled risk high? Which two heap configurations should you try first for measurement?

**Guided answer:** Max heap can reach `1024Mi`, plus `~280Mi` native, easily exceeding `1Gi` (before other categories). Start testing with `-Xmx512m` or `MaxRAMPercentage=50.0` once container awareness is verified, measure peak heap/native/GC, and raise requests if needed for scheduling. This is a **starting point for testing**, not a promise against OOM.

### Exercise B: OOMKilled Without a Java OOME

A Pod runs JDK 21 with a `768Mi` memory limit and `384Mi` heap cap. When the container dies, `Reason=OOMKilled`, `ExitCode=137`; prior heap graphs only reached `220Mi`.

**Question:** Why should you not conclude there is a heap leak? List at least four pieces of evidence to inspect.

**Guided answer:** Cgroup OOM considers total memory; check cgroup peak/`memory.events`, RSS, NMT/native buffers, direct memory, and thread count; also inspect page cache/tmpfs, network load, and metric granularity. Low heap does not rule out native leaks or short spikes missed by metric polling.

### Exercise C: Fixed `-Xmx` vs. Percentage

One Java image runs in two environments:

| Environment | Container limit | Configuration |
| --- | --- | --- |
| Test | `1Gi` | `MaxRAMPercentage=50.0` |
| Production | `2Gi` | `MaxRAMPercentage=50.0` |

**Question:** What is the theoretical heap cap in each environment? What else must be measured?

**Guided answer:** Approximately `512Mi` and `1024Mi` when the JVM accurately detects those limits. Verify JDK/cgroup detection, effective `MaxHeapSize`, native footprint, direct memory/thread pools, GC, and peak container usage; non-heap does not necessarily scale linearly with the limit.

### Exercise D: Diagnosing Native Thread Creation Failure

An application shows no `Java heap space` errors, yet logs report `unable to create native thread`. The memory limit has not been hit; thread count has climbed steadily over several hours.

**Question:** Should you increase `-Xmx`? Which diagnostic areas are relevant?

**Guided answer:** Do not prioritize increasing heap, as the error relates to creating native threads; inspect thread dumps/counts, thread pools, stack size, cgroup `pids`/ulimit limits, native memory, and potential thread leaks. Increasing heap can actually **reduce** headroom available for thread stacks.

### Exercise E: Probes After a GC Change

After raising heap and changing the JDK, the app takes 75 seconds to boot, yet the liveness probe begins checking and restarts the container after 30 seconds. There is no `OOMKilled`.

**Question:** Which configuration should be examined first, and why?

**Guided answer:** Inspect `startupProbe`, readiness/liveness thresholds, startup logs, and GC/CPU throttling. Provide enough startup budget for initialization to complete; readiness should only allow traffic once ready. Do not treat raising the memory limit as a default fix for probe-induced restarts.

## 12. Checklist for Running Java in Containers

- [ ] Verify the actual **JDK vendor/version/patch**, cgroup v1/v2, and `UseContainerSupport`.
- [ ] Review `requests.memory`, `limits.memory`, and resource limits of **every container** in the Pod.
- [ ] Verify the effective `MaxHeapSize` instead of inferring from `JAVA_TOOL_OPTIONS` or percentages on paper.
- [ ] Reserve budget for metaspace, code cache, thread stacks, direct buffers, GC/JNI, and cache/tmpfs.
- [ ] Remember `-Xmx` caps the heap, **not** RSS or total cgroup memory.
- [ ] Identify whether Netty/NIO, off-heap caches, memory-mapped files, native libraries, or large thread pools are used.
- [ ] On OOM, correlate `reason=OOMKilled`, Java OOMEs, exit codes, prior logs, and time-series metrics.
- [ ] Use GC logs, heap metrics, NMT (when planned), RSS, and cgroup events to pinpoint the right memory region.
- [ ] Evaluate startup/readiness/liveness probes, CPU quota/throttling, and rolling update behavior.
- [ ] Tune flags/limits/requests methodically, load test at peak, and verify scheduling capacity before rollout.
- [ ] Monitor error rate, latency, restarts, OOM count, after-GC heap, direct memory, metaspace, and thread count.
- [ ] Protect heap dumps and diagnostic logs as sensitive data with proper retention, quotas, and access control.
- [ ] Re-evaluate whenever upgrading JDK, container base image, framework, GC, or changing OS/cgroup.

## 13. References

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): `requests`, `limits`, memory accounting, and resource management behavior.
- [Kubernetes — Assign Memory Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/): declaring memory requests/limits and observing OOM.
- [Oracle JDK 21 — java launcher documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): HotSpot options, heap sizing, and diagnostics for JDK 21.
- [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html): JVM native memory tracking tool, technical details, and limitations.

**Key takeaway:** Kubernetes limits **container memory**, while `-Xmx` limits the **Java heap**. A cgroup-aware JVM can size the heap as a percentage of the memory limit, yet the application still consumes metaspace, stacks, direct buffers, and other off-heap regions. Reliable configuration relies on **total memory budgeting, real measurements under load, and safe rollout procedures**, not a fixed heap percentage or a single OOM-free test run.
