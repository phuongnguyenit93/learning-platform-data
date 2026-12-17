# Testing Applications in CPU- and Memory-Constrained Containers

Running an application inside a container with CPU and memory limits tests runtime behavior close to real deployment conditions. An application that runs smoothly on a developer machine may slow down noticeably under a low CPU quota, suffer periodic throttling, experience longer GC pauses, or be killed by the OS when total memory exceeds the cgroup limit.

Tests must verify both the application and the limits the container actually receives. CPU limits constrain how much processing time a process may use; memory limits cap memory accounted to the cgroup. For the JVM, the heap is only one part of total process memory. Therefore, you must reconcile heap, native memory, thread stacks, direct buffers, page cache, and cgroup metrics before concluding whether the application fits within budget.

## 1. Testing Objectives

A container test should answer:

- Does the application detect the available CPU count inside the container accurately?
- Does the CPU quota cause throttling as load rises?
- How do throughput and latency change when lowering the CPU limit?
- How do heap and native memory grow with request sizes and concurrency?
- Does the JVM hit heap OOM or does the container suffer a cgroup OOM kill?
- Does the application preserve enough headroom for metaspace, thread stacks, direct buffers, and native libraries?
- When load drops, do CPU, memory, and queues return to baseline?
- Are results repeatable across the same image, configuration, dataset, and workload?

The goal is identifying the resource envelope where the application serves stably, understanding how it degrades under limits, and catching throttling, memory pressure, or OOM early.

## 2. How CPU Limits and Memory Limits Work

Containers share the host kernel. CPU and memory limits are typically enforced via Linux control groups (cgroups). A cgroup places processes into a group and enforces resource limits on that group.

### 2.1. CPU Quota

CPU limits are typically expressed as a quota within a time period. For example, a 50,000-microsecond quota per 100,000-microsecond period equals an average of 0.5 CPU per period:

\[
\text{CPU capacity} = \frac{\text{quota}}{\text{period}}
\]

| Quota | Period | Average CPU Capacity |
|---:|---:|---:|
| 100,000 µs | 100,000 µs | 1 CPU |
| 50,000 µs | 100,000 µs | 0.5 CPU |
| 200,000 µs | 100,000 µs | 2 CPUs |

This is a CPU time limit, not a guarantee that the process always runs on a dedicated core. Once the container group exhausts its quota in a period, threads may be throttled until the next period. If the application runs many CPU-bound threads concurrently, the quota can burn through rapidly and force the entire group to wait.

Distinguish three concepts:

- **CPU quota/limit**: limits total CPU time the cgroup may consume per period.
- **CPU affinity/cpuset**: restricts which CPUs the process is allowed to run on.
- **CPU request/weight**: relative CPU share under resource contention, depending on runtime and orchestrator.

A low CPU quota can raise latency even when average CPU usage looks modest. Measure throttled time and throttled periods alongside latency.

### 2.2. Memory Limit

Memory limits cap the memory accounted to the cgroup. As usage nears the limit, the kernel may reclaim page cache or stall allocations. When insufficient memory can be reclaimed, the cgroup may invoke OOM handling and terminate one or more processes in the group.

For the JVM, container memory can include:

- Java heap.
- Metaspace and class metadata.
- JIT code cache.
- Thread stacks for Java and native threads.
- Direct `ByteBuffer`s and native buffers.
- JNI, native libraries, and OS allocators.
- Memory-mapped files.
- Page cache and certain kernel memory charged to the cgroup.
- Sidecar or helper processes sharing the same cgroup.

Consequently, setting max heap equal to the memory limit is dangerous: the JVM may not have filled its heap yet, while total container memory has already exceeded the limit.

### 2.3. Two Types of OOM to Distinguish

| Failure Type | Typical Symptoms | Where to Investigate |
|---|---|---|
| Java heap `OutOfMemoryError` | JVM logs show `java.lang.OutOfMemoryError: Java heap space` or similar heap error | Heap usage, object retention, GC, max heap |
| Cgroup/container OOM kill | Container killed; Kubernetes may show `OOMKilled`; `memory.events` increments `oom`/`oom_kill` | Total cgroup memory, native memory, memory limit, and co-located processes |

`OOMKilled` often accompanies exit code 137 in many environments because the process receives `SIGKILL`, yet exit code 137 alone does not prove memory OOM with certainty. Inspect container state, orchestrator events, and cgroup counters.

If the kernel kills the process, the JVM may not have time to write a heap dump or run shutdown hooks. You cannot rely on in-app cleanup to handle a cgroup OOM kill.

## 3. Inspecting the Limits the Container Actually Receives

Before running workloads, record configured limits and effective cgroup values. Never assume deployment file configs always match runtime after schedulers, container runtimes, or parent cgroups apply additional constraints.

### 3.1. Identifying the Cgroup Version

Inspect cgroup membership and mounts:

~~~bash
cat /proc/self/cgroup
grep cgroup /proc/mounts
~~~

Cgroup v2 typically has a unified mount at `/sys/fs/cgroup`. Cgroup v1 uses separate hierarchies for CPU, memory, and other controllers; mount paths depend on host and container runtime configuration.

### 3.2. Reading Cgroup v2 Metrics

Common files in cgroup v2:

| File | Meaning |
|---|---|
| `cpu.max` | Quota and period; `max` means no quota set at this cgroup |
| `cpu.stat` | CPU usage, periods, and throttled time |
| `cpuset.cpus.effective` | Effective CPU set if the cpuset controller is enabled |
| `memory.max` | Memory limit; `max` means no limit set at this cgroup |
| `memory.current` | Memory currently charged to the cgroup |
| `memory.peak` | Peak memory usage if supported by the kernel |
| `memory.events` | Memory pressure and OOM event counters |
| `memory.stat` | Breakdown of certain accounted memory categories |
| `memory.swap.max` | Separate swap limit if swap controller is enabled |
| `memory.swap.current` | Current swap used if controller is enabled |

Quick read inside a cgroup v2 container:

~~~bash
for file in cpu.max cpu.stat cpuset.cpus.effective \
            memory.max memory.current memory.peak \
            memory.events memory.stat memory.swap.max \
            memory.swap.current; do
  path="/sys/fs/cgroup/$file"
  if [ -r "$path" ]; then
    echo "=== $file ==="
    cat "$path"
  fi
done
~~~

Some files do not exist on certain kernels or cgroup configurations. Paths inside containers can also differ if cgroup namespaces or mount layouts are customized. If `/sys/fs/cgroup` does not show the expected controller, cross-check `/proc/self/cgroup` against mounts instead of concluding no limit exists.

Example `cpu.max`:

~~~text
50000 100000
~~~

This corresponds to a 0.5 CPU quota. If it reads:

~~~text
max 100000
~~~

then the current cgroup has no CPU quota set directly; parent cgroups may still enforce limits.

`cpu.stat` on cgroup v2 typically contains fields such as `usage_usec`, `user_usec`, `system_usec`, `nr_periods`, `nr_throttled`, and `throttled_usec`. Compare counters before and after tests to see actual CPU time consumed and added throttling.

### 3.3. Cgroup v1

On cgroup v1, common files can include:

- `cpu.cfs_quota_us` and `cpu.cfs_period_us`: quota and period.
- `cpu.stat`: total periods and throttled periods; throttled time field depending on kernel.
- `cpuacct.usage`: CPU time consumed in nanoseconds.
- `memory.limit_in_bytes`: memory limit.
- `memory.usage_in_bytes`: current memory usage.
- `memory.max_usage_in_bytes`: peak usage if supported.
- `memory.failcnt`: count of allocations hitting the limit per controller semantics.

Paths usually sit under mounts like `/sys/fs/cgroup/cpu,cpuacct` and `/sys/fs/cgroup/memory`, though not fixed. Determine actual mounts before reading.

## 4. Creating Containers with CPU and Memory Limits

Start with a fixed image and workload. Change only one resource limit between runs so you know which factor caused differences.

### 4.1. Docker

Example running a container with half a CPU and a 768 MiB memory limit:

~~~bash
docker run --rm \
  --name runtime-limit-test \
  --cpus="0.5" \
  --memory="768m" \
  --memory-swap="768m" \
  -e JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=55" \
  my-app:tested
~~~

In Docker, `--cpus` sets the corresponding CPU quota. `--memory` sets the memory limit. `--memory-swap` is the combined limit of memory plus swap; setting it equal to `--memory` gives the container no additional swap budget under this setting. Swap behavior also depends on kernel and host configuration.

To test affinity separately, you can use `--cpuset-cpus`, but record it as a configuration variable distinct from CPU quota. Do not change both quota and cpuset in the same experiment if isolating causes.

Inspect the container from the host:

~~~bash
docker stats runtime-limit-test
docker inspect runtime-limit-test
~~~

`docker stats` is handy for quick observation but does not replace reading cgroup counters and detailed metrics. Displayed CPU percentage may be normalized by core count or quota depending on the tool and runtime.

### 4.2. Kubernetes

In Kubernetes, `requests` and `limits` serve different roles. `requests` is the resource amount used by the scheduler to place Pods and compute relative priority; `limits` is the cap enforced while the container runs.

Example Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: runtime-limit-test
spec:
  replicas: 1
  selector:
    matchLabels:
      app: runtime-limit-test
  template:
    metadata:
      labels:
        app: runtime-limit-test
    spec:
      containers:
        - name: app
          image: my-app:tested
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=55"
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "768Mi"
~~~

In this example, the scheduler accounts 500m CPU and 512Mi memory as requests; runtime limits are 1 CPU and 768Mi memory. CPU limits can cause container throttling when exceeding quota. Exceeding memory limits can trigger OOM kills.

Inspect configuration and status:

~~~bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o wide
kubectl top pod <pod-name> --containers
kubectl get pod <pod-name> -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
~~~

`kubectl top` typically samples periodically from the metrics pipeline and suits high-level checks. Investigating throttling, memory events, or short spikes requires cgroup/cAdvisor metrics or node-level stats.

Never use a production-serving Pod to intentionally induce memory pressure or OOM in a lab. Create a dedicated test namespace or environment with quotas, bounded replicas, and recoverable data.

## 5. Configuring the JVM for Containers

### 5.1. Heap Must Leave Headroom for Native Memory

Max heap sets the upper bound for the heap. `MaxRAMPercentage` sets max heap as a percentage of RAM detected by the JVM. For example:

~~~bash
java \
  -XX:MaxRAMPercentage=55 \
  -XX:InitialRAMPercentage=30 \
  -XX:NativeMemoryTracking=summary \
  -Xlog:os+container=info \
  -jar app.jar
~~~

The options above illustrate a modern HotSpot JDK such as JDK 17. Flag availability and defaults depend on JDK vendor and version; verify using `java -XX:+PrintFlagsFinal -version` and startup logs. If the JVM fails to detect container memory, RAM percentages may be calculated against an unexpected limit.

Do not set `MaxRAMPercentage` to 100%. Reserve headroom for metaspace, code cache, thread stacks, direct buffers, native libraries, allocators, and other memory charged to the cgroup. The right percentage depends on the application, thread count, frameworks, native libraries, and load size.

`ActiveProcessorCount` can pin the CPU count used by the JVM for sizing certain pools and runtime subsystems when testing a specific hypothesis, e.g., `ActiveProcessorCount=1`. Record this flag explicitly in results because it alters how the JVM perceives available processors; do not use it to mask broken CPU quota detection.

### 5.2. Heap Is Not Total JVM Memory

An approximate budget can be structured as:

| Component | Source of Consumption |
|---|---|
| Heap | Java objects, collections, heap buffers |
| Metaspace | Class metadata and classloaders |
| Code cache | Machine code compiled by JIT |
| Thread stacks | Stack per thread |
| Direct memory | Direct `ByteBuffer`s and certain I/O buffers |
| JNI/native | Native libraries, allocators, and native data structures |
| Mapped files | Files mapped into address space |
| Page cache/kernel | Memory charged to the cgroup for cache and kernel |

This is a budgeting model, not an exact sum of JVM metrics. Regions may be committed or resident differently; cgroup accounting and RSS also have distinct semantics.

If the container limit is 768 MiB and max heap is set to 55%, nominal max heap is roughly 422 MiB. The remaining ~346 MiB must cover all other memory regions and headroom. Never treat 346 MiB as guaranteed free space; measure actual peaks and spikes under running workloads.

### 5.3. Inspecting JVM Details

Inspect flags and heap:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
~~~

If Native Memory Tracking was enabled at startup:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT carries overhead and does not track all memory allocated by third-party native libraries. Use it to analyze trends and allocation categories, then cross-check against cgroup memory, RSS, and OS metrics.

On modern JDKs, `-Xlog:os+container=trace` provides diagnostics on how the JVM detects cgroups. Enable verbose logging only while investigating because log volume can be high.

## 6. Designing a Test Matrix

Do not change CPU, memory, heap, and workload simultaneously on the very first run. Start from a baseline and change one variable at a time.

Example matrix:

| Run | CPU Limit | Memory Limit | Heap Policy | Objective |
|---|---:|---:|---|---|
| A | 2 CPU | 1.5 GiB | Base config | Baseline |
| B | 1 CPU | 1.5 GiB | Unchanged | Measure CPU quota impact |
| C | 0.5 CPU | 1.5 GiB | Unchanged | Find throttling/latency knee |
| D | 2 CPU | 1 GiB | Unchanged | Measure memory limit impact |
| E | 2 CPU | 768 MiB | Unchanged | Determine memory headroom |
| F | 1 CPU | 768 MiB | Tuned heap config | Verify combined configuration |

Values are illustrative. Choose limits based on deployment requests/limits and application budgets. When comparing CPU, hold memory limit and workload constant. When comparing memory, hold CPU quota and workload constant.

For each configuration, run at least these phases:

1. **Baseline/idle**: record baseline memory and thread counts after startup.
2. **Warm-up**: warm JIT, caches, and connection pools per the chosen scenario.
3. **Ramp-up**: increase load in a controlled manner.
4. **Steady state**: hold load long enough to observe CPU throttling, GC, and memory trends.
5. **Peak/burst**: simulate peak load if required by objectives.
6. **Cool-down**: reduce load and observe whether resources return to baseline.

Record image digest, JDK vendor/version, JVM flags, container runtime, kernel, cgroup version, CPU/memory requests-limits, dataset, workload version, and run timestamps. If these change, runs may not be directly comparable.

## 7. Selecting Workloads to Expose Limits

Use workloads with request classes derived from real behavior. Container tests should include at least a set of explainable load types:

| Load Type | Purpose | Signals to Watch |
|---|---|---|
| CPU-bound | Test quota and throttling | CPU usage, throttled periods/time, throughput, latency |
| Allocation-heavy | Test heap allocation and GC | Allocation rate, GC frequency/pauses, post-GC heap |
| Memory-resident | Test working set and memory limit | `memory.current`, RSS, heap, native memory |
| Thread/blocking | Test stacks and thread pools | Thread count, stack memory, blocked/waiting |
| I/O/network | Test direct buffers and sockets | Direct memory, active sockets, network bytes |
| Mixed workload | Simulate combined real traffic | Resource saturation and per-class request latency |

You do not need every load type in a single scenario. Run isolated tests to understand causes, then run a mixed workload to verify interactions across resources.

The load generator should run in a separate container or host with ample headroom. If the generator becomes CPU- or network-constrained, emitted request rate drops below configuration and skews results for the target application.

## 8. Monitoring CPU Throttling

### 8.1. Capturing Before and After Each Run

On cgroup v2, record `cpu.stat` before and after the workload. Example:

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Compare deltas:

- `usage_usec`: CPU time consumed.
- `nr_periods`: number of quota periods elapsed.
- `nr_throttled`: number of periods experiencing throttling.
- `throttled_usec`: throttled time recorded by the kernel.

Throttled period ratio can be estimated as:

\[
\text{Throttled period ratio} =
\frac{\Delta nr\_throttled}{\Delta nr\_periods}
\]

This is the ratio of periods with throttling, not the fraction of CPU capacity lost. Combine `throttled_usec` deltas, CPU usage, latency, and throughput to understand impact. Do not interpret `throttled_usec` as a direct measurement of request wait time.

In Prometheus/cAdvisor, similar metrics such as `container_cpu_cfs_periods_total`, `container_cpu_cfs_throttled_periods_total`, and `container_cpu_cfs_throttled_seconds_total` may be available depending on runtime/exporter version. Metric names and semantics can differ between cgroup v1/v2 and exporter versions.

### 8.2. Signs That CPU Quota Is Too Low

- p95/p99 latency climbs sharply once load reaches a threshold.
- Throughput plateaus even as incoming requests grow.
- `nr_throttled` and `throttled_usec` climb rapidly.
- Runnable threads or queues grow.
- GC and background tasks take longer due to CPU contention.
- CPU usage may appear capped at the quota ceiling while the workload maintains a backlog.

CPU-bound requests make throttling easy to spot. With I/O-bound workloads, quota may not be the primary bottleneck. Analyze by request class and measure actual CPU time instead of looking solely at total CPU.

### 8.3. Distinguishing Throttling from Host CPU Contention

CPU contention occurs when multiple containers compete for physical CPUs. CPU quota is the cgroup's cap; contention is available CPU being shared across workloads. Both can occur together.

If the cgroup has not hit its quota yet latency rises, inspect node CPU pressure, scheduler, run queues, and neighboring workloads. Never assume every latency spike under a CPU limit stems from quota throttling.

## 9. Monitoring Memory Pressure and OOM

### 9.1. Recording Cgroup Memory

On cgroup v2, capture values before and after testing:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Fields in `memory.events` commonly include:

- `low`: events related to the low threshold.
- `high`: times hitting the high threshold and undergoing reclaim/throttling via `memory.high`.
- `max`: times hitting `memory.max`.
- `oom`: times the cgroup entered OOM state.
- `oom_kill`: processes terminated by the OOM killer.
- `oom_group`: OOM group kill events if enabled.

Exact fields depend on kernel and configuration. Compare counter deltas to tell whether events happened during the current run or predated it.

`memory.current` is total memory currently accounted to the cgroup. `memory.stat` breaks down categories like anonymous memory and file cache. Do not equate `memory.current`, RSS, and Java heap used; they measure different scopes.

### 9.2. Identifying Whether Heap or Native Memory Is Growing

If heap used rises continuously and post-GC heap fails to drop, investigate object retention, unbounded caches, or leaks. If heap stays flat while `memory.current` or RSS climbs, inspect direct buffers, thread stacks, metaspace, native libraries, mapped files, and page cache.

Several signals:

| Observation | Investigation Direction |
|---|---|
| Heap used rising, post-GC also rising | Object retention, caches, unbounded collections |
| Heap stable, RSS rising | Native memory, direct buffers, thread stacks, mmap |
| Thread count rising alongside memory | Thread leaks or unbounded pools |
| `memory.events` shows `oom_kill` rising | Cgroup OOM kill |
| JVM log shows heap OOME while cgroup has headroom | Max heap, heap pressure, or allocation patterns |
| `memory.current` high due to file cache | I/O and page cache; check reclaim and `memory.stat` |

### 9.3. Inspecting Container State After OOM

With Kubernetes:

~~~bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
kubectl get events --sort-by=.lastTimestamp
~~~

With Docker:

~~~bash
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' runtime-limit-test
docker logs runtime-limit-test
~~~

Logs may miss the cause if the process was `SIGKILL`ed before flushing. Cross-check container state, kernel/node logs, and cgroup counters. If the container auto-restarts, capture the terminated state before the orchestrator overwrites it.

## 10. Establishing a JVM Memory Budget

A practical approach is setting the total budget first, then allocating max heap and remaining regions.

Illustrative example for a 768 MiB memory limit:

| Component | Illustrative Budget |
|---|---:|
| Max Java heap | 420 MiB |
| Metaspace and code cache | 70 MiB |
| Thread stacks | 80 MiB |
| Direct/native buffers and JNI | 90 MiB |
| Runtime/allocator/mapped files and headroom | 108 MiB |
| Total | 768 MiB |

Values only illustrate how to build a budget. Never use this table as a default config for every application. Thread stacks depend on thread count and `-Xss`; direct memory depends on I/O; metaspace depends on class loading; page cache and kernel memory depend on workload and kernel.

To verify, run the workload under the exact memory limit and compare:

- Heap used, committed, max, and post-GC.
- Metaspace and code cache.
- Thread count and stack configuration.
- Direct buffer pool.
- NMT summary if enabled.
- RSS and cgroup `memory.current`.
- Memory events and OOM counters.

If heap must be lowered to preserve headroom, deliberately adjust `MaxRAMPercentage` or max heap and rerun the exact same workload. Do not simultaneously alter heap, thread pools, and request mix if you want to know which variable improved results.

## 11. Measuring Performance and Pass Criteria

Each run should record these metric groups:

| Group | Metrics |
|---|---|
| Input load | Arrival rate, request mix, concurrency, request/response bytes |
| Outcomes | Completed throughput, error rate, timeouts, dropped iterations |
| Latency | p50, p95, p99 by request class |
| CPU | Usage, throttled periods, throttled time, CPU time per class |
| Memory | Heap, RSS, cgroup `memory.current`/peak, memory events |
| GC | Allocation rate, collection count, pause duration, post-GC heap |
| Threads | Live/peak threads, blocked/waiting, queue length |
| Pools | Active/idle/pending, acquire latency, timeouts |
| Container | Restart count, `OOMKilled`, exit reason, effective limits |

A run passes only when predefined criteria hold simultaneously, for example:

- Throughput hits target with dropped requests within thresholds.
- p95/p99 latency stays within each request class's SLO.
- CPU throttling remains within acceptable bounds.
- Memory peak leaves adequate headroom and shows no continuous upward drift over soak runs.
- Zero unexpected OOM kills or restarts occur.
- GC pauses and allocation rates do not degrade service.
- Thread pools and connection pools show no uncontrolled queue growth.
- After cool-down, resources return to reasonable baselines.

Do not set universal thresholds across all services. Each deployment's SLOs, request mix, serving window, and budgets govern its thresholds.

## 12. Hands-On Scenarios

Run tests in an isolated environment with reproducible images and datasets.

### Lab A: CPU Quota

1. Run a baseline with 2 CPUs and a fixed CPU-bound workload.
2. Drop to 1 CPU, then 0.5 CPU, holding memory limit constant.
3. Record `cpu.stat`, throughput, and p50/p95/p99 latency.
4. Compare deltas for `nr_throttled`, `throttled_usec`, and waiting requests.
5. Identify the point where throughput stops scaling or latency breaches SLO.

Questions: Did lowering the CPU quota increase throttling with load? Which request classes were hit hardest? Did GC or background tasks slow down as well?

### Lab B: Memory Limit

1. Run an allocation-heavy workload with a generous memory limit.
2. Record heap, RSS, `memory.current`, and `memory.events`.
3. Step down the memory limit while keeping CPU and request mix constant.
4. Observe post-GC heap, direct memory, thread count, and memory peak.
5. Stop the test if the container starts recording OOM events or crosses defined safety thresholds.

Questions: Was heap the largest memory consumer? How much headroom remained for native memory? Did cgroup OOM appear before or after Java heap OOME?

### Lab C: Constrained CPU and Memory Together

1. Pick a CPU and memory pair previously tested individually.
2. Run a mixed workload with a representative request mix.
3. Monitor CPU throttling, GC, heap, RSS, pools, and latency simultaneously.
4. Inspect interactions: did a low CPU quota lengthen GC while memory sat near its limit?
5. Run cool-down to verify queues and memory trends.

Questions: When both constraints act together, which bottleneck surfaces first? Was there an amplification effect between CPU throttling, GC, and memory pressure?

### Lab D: Recoverability

1. Hold load at nominal levels.
2. Inject a brief burst during the test window.
3. Return to nominal load and then drop to idle.
4. Observe queue drain time, thread/pool return to normal, and post-GC memory.
5. Repeat to verify stability.

Questions: Did the application recover after the burst? Did threads, connections, or cache entries creep upward after each round?

## 13. Common Mistakes in Container Testing

- **Setting max heap equal to memory limit:** leaves zero headroom for native memory and off-heap regions.
- **Looking only at CPU usage:** ignores throttled periods and throttled time.
- **Confusing CPU request with CPU limit:** requests affect scheduling; limits cap runtime CPU in standard configs.
- **Confusing cpuset with quota:** affinity and quota have different effects.
- **Looking only at heap used:** misses direct buffers, thread stacks, JNI, or page cache.
- **Assuming exit code 137 is always OOM:** verify container state and cgroup counters.
- **Failing to check cgroup version:** reads wrong file paths or misinterprets counter semantics.
- **Ignoring parent cgroups:** effective limits can be tighter than values visible on the container itself.
- **Using `kubectl top` as sole evidence:** sampling can miss short spikes and does not explain throttling.
- **Letting the load generator hit limits:** emitted load falls below configuration, skewing results.
- **Changing multiple variables at once:** prevents isolating which change caused the difference.
- **Testing OOM in production environments:** can disrupt other workloads or corrupt test data.

## 14. Repeatable Testing Procedure

1. Record image digest, JDK, kernel, container runtime, and cgroup version.
2. Verify effective CPU/memory requests-limits from runtime and cgroup.
3. Record JVM flags, heap policy, thread policy, and pool configuration.
4. Prepare fixed workloads and datasets; place the generator on a separate host.
5. Run the baseline and record baseline metrics.
6. Vary CPU limits alone; measure throttling and latency.
7. Vary memory limits alone; measure heap, native memory, and OOM events.
8. Run a mixed workload to verify interactions across limits.
9. Run cool-down/recovery and confirm resources return to baseline.
10. Archive configurations, run commands, metrics, logs, and results per run.

Each run report should state configured limits alongside actual cgroup limits, JVM flags, workload, achieved throughput, per-class latency, CPU throttling, memory peaks, GC, pools, and container state. When OOM or throttling occurs, record evidence and timestamps to correlate with the request mix.

Testing in CPU- and memory-constrained containers turns runtime budgets into measurable, reproducible conditions. By reading cgroup, JVM, and workload metrics together, you can pinpoint whether an application lacks CPU, lacks memory headroom, suffers prolonged GC, or gets OOM-killed—and tune configurations and load limits based on evidence.
