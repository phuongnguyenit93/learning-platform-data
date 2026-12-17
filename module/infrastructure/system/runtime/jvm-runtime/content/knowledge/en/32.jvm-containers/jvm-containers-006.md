# CPU Throttling and Its Impact on GC, JIT, and Response Time

A JVM running inside a container shares the node's CPUs with other containers and processes. On Linux, cgroups can limit the total CPU time a container is permitted to use within each period. When the container exhausts its quota before the period ends, runnable threads can be throttled by the kernel and forced to wait until the next period to resume execution.

CPU throttling directly affects the execution time of application threads as well as internal JVM activities. GC workers may require more wall-clock time to complete a pause; concurrent GC may fail to keep up with allocation; the JIT compiler may compile more slowly; threads needing to reach a safepoint may be delayed; request queues grow; and p95/p99 latency degrades. A container can show low average CPU utilization over a minute yet still suffer heavy throttling over short intervals because quota ran out within individual periods.

This lesson belongs to the **JVM in Containers** chapter of the `RUNTIME_JVM_RUNTIME` module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; this lesson focuses on CPU throttling and how it impacts GC, JIT, and response time.

After this lesson, you will be able to:

- Distinguish CPU quota/period, CPU weight, and cpuset.
- Calculate average CPU capacity granted from cgroup quota.
- Explain why low average CPU usage can still coincide with throttling.
- Understand Kubernetes CPU requests and limits in relation to cgroups.
- Inspect cgroup v1/v2 CPU statistics and throttling metrics.
- Confirm how the JVM detects container CPUs.
- Explain the impact of throttling on GC pauses, concurrent GC, JIT, and safepoints.
- Read latency/throughput symptoms when CPU quota is exhausted.
- Combine GC logs, JFR, thread dumps, cgroup metrics, and application metrics.
- Design experiments to distinguish CPU throttling from other latency causes.

## 1. How Is CPU Limited in a Container?

A container does not necessarily have dedicated physical CPUs. On Linux, the cgroup CPU controller coordinates CPU time for tasks belonging to a group. A container can be constrained by three different mechanisms:

| Mechanism | Purpose | Behavior |
|---|---|---|
| CPU quota and period | Sets a hard cap on total CPU time within a period. | Once quota is exhausted, tasks may be throttled until the next period. |
| CPU weight/shares | Divides CPU proportionally when multiple groups compete. | Groups with higher weight receive a larger proportional share under contention; not a hard cap by CPU count. |
| CPU affinity/cpuset | Restricts the set of CPUs tasks are permitted to run on. | Tasks run only on CPUs within the permitted set. |

These mechanisms can coexist. For example, a container may have a cpuset permitting execution on four CPUs, yet a quota equivalent to only 1.5 CPUs on average. In that case, the permitted CPU set is wider than the CPU time the quota allows consuming continuously.

### 1.1. CPU Quota and Period

Quota is the total CPU time a cgroup is allowed to consume during a period. Example:

- Period: 100 ms.
- Quota: 50 ms of CPU time.
- Average CPU capacity: 50 / 100 = 0.5 CPU.

If two threads run in parallel on two CPUs, they can consume 50 ms of CPU time in roughly 25 ms of wall-clock time. Once quota is exhausted, tasks in the cgroup may be throttled for the remaining ~75 ms until the next period begins.

Conceptual formula:

~~~text
Average CPU capacity = quota / period
Equivalent CPU count = quota_us / period_us
~~~

Examples:

| Quota | Period | Average Capacity |
|---:|---:|---:|
| 100,000 µs | 100,000 µs | 1 CPU |
| 50,000 µs | 100,000 µs | 0.5 CPU |
| 150,000 µs | 100,000 µs | 1.5 CPU |
| 200,000 µs | 100,000 µs | 2 CPU |

This is a per-period average CPU time limit. It does not guarantee the container can always use that exact CPU count at every instant; node contention, cpuset, CPU shares/weight, and scheduling also affect execution capability.

### 1.2. CPU Weight/Shares Is Not Quota

CPU weight (cgroup v2) or CPU shares (cgroup v1) determines relative proportions when cgroups compete for CPU. If the node has plenty of idle CPU, a cgroup with low weight can still run well above its relative proportion. Under contention, weights influence how CPU is divided among groups.

Do not interpret CPU request or CPU shares as a hard cap. Quota is the mechanism typically used to enforce hard CPU limits in Linux container runtimes.

### 1.3. Cpuset and CPU Affinity

Cpuset specifies which logical CPUs a process can run on. It can restrict a container to a specific subset of CPUs, such as CPU 2–3. Cpuset differs from quota:

- Cpuset limits where tasks run.
- Quota limits total CPU time.
- Weight adjusts contention share.

A container can have a two-CPU cpuset and a 1-CPU quota, or an eight-CPU cpuset and a 2-CPU quota. Inspect all three mechanisms to understand actual CPU capacity.

## 2. CFS Bandwidth Control and Throttling

On Linux, CPU quota is commonly enforced by CFS bandwidth control. The cgroup receives a runtime allowance in each period. When runtime quota is depleted, the scheduler throttles tasks belonging to the cgroup until quota is replenished in the next period.

### 2.1. One Quota Period

~~~mermaid
sequenceDiagram
    participant K as Kernel scheduler
    participant C as Container tasks
    K->>C: Grant quota at start of period
    C->>C: Threads run in parallel, consuming CPU time
    C->>K: Quota exhausted
    K-->>C: Throttle, cannot run on CPU
    Note over C: Runnable threads still have to wait
    K->>C: Grant quota in next period
    C->>C: Resume execution
~~~

Imagine a workload where a request needs 30 ms of CPU time while other tasks share the same cgroup. With an average capacity of 0.5 CPU, naive division suggests about 60 ms wall-clock time if CPU were delivered smoothly. However, quota is granted per period and can be consumed by other tasks before the request finishes; the request may have to wait until the next period. Actual duration also depends on arrival time, parallelism, scheduling, and total cgroup CPU demand.

### 2.2. Why Does Average CPU Usage Hide the Problem?

Suppose a container has a quota equivalent to 1 CPU. A bursty workload uses two CPUs for 50 ms and is then throttled for the remainder of the period. Over a one-minute window, average CPU usage may sit near or below 1 CPU, yet requests arriving during bursts still experience waiting intervals.

Therefore, observe:

- CPU usage over short windows.
- Number of throttled periods.
- Total throttled time.
- Ratio of throttled periods.
- Request latency at the same timestamp.

Looking solely at averaged CPU utilization or smoothed CPU graphs can miss brief throttling episodes that degrade tail latency.

### 2.3. Runnable Does Not Mean Running

A thread dump may show a Java thread in state `RUNNABLE`. That does not prove the thread is continuously executing on a CPU. The thread may be runnable yet delayed by the scheduler or cgroup-throttled.

To distinguish, correlate thread dumps with cgroup CPU statistics, process CPU time, host scheduler metrics, and JFR. Java thread state does not directly report cgroup throttle state.

## 3. CPU Limits in Kubernetes

In Kubernetes, CPU resources are typically configured via `requests` and `limits`.

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "1"
    memory: "2Gi"
~~~

In this example:

- CPU request `500m` corresponds to 0.5 CPU used for scheduling and relative resource sharing.
- CPU limit `1` corresponds to an average limit of one CPU; on Linux this is usually enforced via cgroup quota.
- Memory request/limit is a separate resource, outside the scope of CPU throttling.

### 3.1. CPU Request

CPU request helps the Kubernetes scheduler decide whether a node has enough capacity to place a Pod. It also participates in relative CPU sharing when the node experiences contention.

Request does not carve out an exclusive physical CPU for the container. When the node is idle, the container can use more CPU than its request, provided it does not exceed its hard limit or other constraints.

### 3.2. CPU Limit

CPU limit is a hard cap on CPU time in typical Linux container runtimes. When the cgroup exhausts its quota, tasks are throttled. Thus, a low limit can induce tail latency even while the node has idle CPU elsewhere; the cgroup is bound by its own quota.

Some environments configure CPU manager policies or omit CPU limits under certain conventions. Inspect runtime/node policy rather than assuming every cluster behaves identically.

### 3.3. Guaranteed QoS and Static CPU Manager

Pods with CPU/memory requests equal to limits across all containers can fall under the `Guaranteed` QoS class. In some clusters, CPU Manager with the `static` policy can assign exclusive CPUs to eligible containers, typically requiring integer CPU values and appropriate configuration.

This is an advanced deployment mechanism and does not activate automatically just because a Pod has `Guaranteed` QoS. Verify kubelet policy, container requests/limits, CPU topology, and runtime configuration.

### 3.4. Inspecting Actual Pod Configuration

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod <pod-name> -n <namespace>
~~~

These commands show requests/limits and a usage snapshot. `kubectl top` is insufficient to measure per-period throttling; use cAdvisor/Prometheus metrics or read cgroup statistics on the container/node.

## 4. Reading Cgroup CPU Statistics

Linux has two common cgroup generations:

- cgroup v1: the CPU controller typically provides files such as `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpu.stat`.
- cgroup v2: the unified hierarchy uses `cpu.max`, `cpu.weight`, and `cpu.stat`.

Mount paths and read permissions depend on container runtime, namespaces, systemd, and how cgroups are mounted. Do not hard-code a single path across all images/nodes.

### 4.1. cgroup v1

Common files:

| File | Meaning |
|---|---|
| `cpu.cfs_quota_us` | CPU time quota per period; negative values typically indicate no quota limit. |
| `cpu.cfs_period_us` | Period length in microseconds. |
| `cpu.shares` | Legacy relative weight under CPU contention. |
| `cpuset.cpus` | Permitted CPU set, if the cpuset controller is configured. |
| `cpu.stat` | Period statistics, throttled periods, and throttled time. |

Reading example in an environment with these files:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.stat
~~~

Not every container mounts controllers at the paths above. Locate the process's cgroup path in `/proc/self/cgroup` and cross-check the mount layout if needed.

### 4.2. cgroup v2

Common files:

| File | Meaning |
|---|---|
| `cpu.max` | Two values: quota and period; `max` in the quota position indicates unlimited. |
| `cpu.weight` | Relative weight under CPU contention. |
| `cpuset.cpus.effective` | Effective permitted CPUs after considering parent/child configs, if mounted/exposed. |
| `cpu.stat` | Usage and throttling counters. |
| `cpu.pressure` | CPU pressure stall information if kernel supports and mount permits. |

Example:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

If `cpu.max` is:

~~~text
50000 100000
~~~

then quota corresponds to 0.5 CPU on average. If it is:

~~~text
max 100000
~~~

then the cgroup has no hard quota on that controller; it can still be constrained by cpuset, ancestor cgroups, node contention, or other policies.

### 4.3. Reading cpu.stat by Delta

Cgroup CPU counters are typically cumulative since cgroup creation. Take two snapshots separated by an observation window and compute the delta.

For example, cgroup v2 may report:

~~~text
usage_usec 120000000
user_usec 90000000
system_usec 30000000
nr_periods 1200
nr_throttled 360
throttled_usec 18000000
~~~

Interpretation:

- `usage_usec`: total CPU time used.
- `nr_periods`: number of periods processed.
- `nr_throttled`: number of periods with throttling.
- `throttled_usec`: throttled time recorded by the kernel per cgroup semantics.

Field names and units can differ across cgroup versions/kernels. On cgroup v1, `cpu.stat` typically has `nr_periods`, `nr_throttled`, and `throttled_time`; `throttled_time` is usually reported in nanoseconds. Verify the actual file format.

The throttled period ratio can be estimated as:

~~~text
throttled period ratio = delta(nr_throttled) / delta(nr_periods)
~~~

This is not the fraction of lost CPU capacity. It simply shows how many periods experienced at least one throttling event. Examine throttled time, CPU usage, and latency as well.

### 4.4. Measuring Deltas Instead of Reading a Single Snapshot

Example:

| Counter | Reading 1 | Reading 2 | Delta |
|---|---:|---:|---:|
| `nr_periods` | 10,000 | 10,600 | 600 |
| `nr_throttled` | 2,000 | 2,480 | 480 |
| `throttled_usec` | 30,000,000 | 42,000,000 | 12,000,000 |

During that window, 480/600 = 80% of periods experienced throttling. This is a notable signal if it aligns with latency spikes, though you must inspect workload, quota, and node conditions before concluding.

## 5. How Does the JVM Detect Container CPUs?

The JVM uses available processor count for many ergonomic decisions:

- Number of GC worker threads.
- Number of concurrent GC threads.
- Number of JIT compiler threads.
- `ForkJoinPool` common parallelism and certain framework defaults.
- Other sizing and parallel execution decisions.

If the JVM sees the host CPU count rather than the container's CPU capacity, it can spawn too many worker threads. If the JVM detects quota accurately yet the quota is too low, thread counts may be reasonable while overall execution still gets throttled.

### 5.1. Container Awareness

HotSpot can detect container limits in suitable JDK releases. Container support was introduced in modern JDKs and backported to certain JDK 8 update releases. Details depend on vendor, update release, Linux kernel, and cgroup version.

On modern HotSpot builds, `UseContainerSupport` is typically enabled by default on Linux. Do not assume every older JDK or every vendor build behaves identically.

### 5.2. Checking Runtime.availableProcessors()

You can log the processor count seen by the JVM:

~~~java
public final class CpuInfo {
    public static void main(String[] args) {
        System.out.println(
                "availableProcessors=" +
                Runtime.getRuntime().availableProcessors());
    }
}
~~~

Compare the result against:

- CPU quota/period.
- Effective cpuset.
- Pod CPU request/limit.
- Host CPU count.

`Runtime.availableProcessors()` returns an integer; it cannot directly represent a fractional quota like 0.5 CPU. How the JVM maps fractional quotas to processor count depends on version and implementation. Verify the output on the actual runtime.

### 5.3. Confirming JVM Flags and Container Detection

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
~~~

On HotSpot builds supporting unified logging and container tags, you can use container startup logging, for example:

~~~bash
java -Xlog:os+container=trace -version
~~~

Exact tags and log levels depend on the JDK. Use `java -Xlog:help` to confirm. These commands inspect the runtime/flags; they do not replace reading the process's cgroup files inside the container.

### 5.4. ActiveProcessorCount

HotSpot has the flag:

~~~bash
-XX:ActiveProcessorCount=2
~~~

This flag tells the JVM to use the specified processor count for decisions based on available CPUs, including certain GC and compiler ergonomics. Support depends on JDK/vendor; verify the flag on the running runtime.

This is an override for cases where the JVM misdetects limits or you need to configure processor count intentionally. Do not use it to "create extra CPU." If container quota is only 0.5 CPU while `ActiveProcessorCount=4` is set, the JVM may spawn more workers, yet the cgroup will still throttle to the quota.

### 5.5. Flags Related to Worker Counts

HotSpot flags that can affect thread counts include:

- `ParallelGCThreads`: number of GC worker threads for parallel phases.
- `ConcGCThreads`: number of concurrent GC worker threads in supporting collectors.
- `CICompilerCount`: number of compiler threads per configuration/runtime.
- `ActiveProcessorCount`: processor count the JVM uses for ergonomics.

Names, defaults, and tunability depend on collector/JDK. Do not tune all of them simultaneously; first confirm how many CPUs the JVM sees and measure thread counts/CPU throttling.

## 6. CPU Throttling Impacts GC

GC needs CPU to scan roots, mark objects, process references, copy/evacuate objects, compact, and update metadata. When a container is throttled, GC workers can be delayed even when the JVM has created plenty of worker threads.

### 6.1. Parallel GC Phases and STW Pauses

During a stop-the-world (STW) pause, application threads are stopped and GC workers perform the work. If the cgroup quota runs out mid-pause, GC workers cannot keep running until CPU time is replenished in the next period.

This increases wall-clock pause duration. A collection requiring a similar amount of CPU work can take longer to complete because:

- GC workers collectively consume quota quickly.
- The container gets throttled mid-pause.
- Workers must wait across multiple periods.
- CPU contention on the node shrinks useful execution time.

For example, GC logs show pauses rising from 20 ms to 80 ms while throttled periods surge. This is a correlation worth investigating; it is not yet proof that throttling is the sole cause. Heap size, live bytes, collection set, and CPU contention may also have changed.

### 6.2. Too Many GC Workers Can Exhaust Quota Early

More GC workers can reduce wall-clock pause time when sufficient CPU capacity exists. However, if quota is low, many workers running in parallel can burn through quota faster and all get throttled. Raising `ParallelGCThreads` in a CPU-limited container does not automatically shorten pauses.

Conversely, setting too few workers can prolong GC work. Benchmark with the same workload and observe:

- Pause duration.
- GC worker utilization.
- Cgroup throttled periods/time.
- CPU usage and run queue.
- Allocation rate and live bytes.

### 6.3. Concurrent GC Can Fall Behind

Concurrent collectors need CPU while application threads continue executing. When quota is low:

- Application threads and GC threads compete for the same quota.
- Concurrent marking/relocation can stretch out.
- Application allocation continues while the collector progresses slowly.
- Heap headroom can shrink before the cycle completes.
- Allocation stalls, evacuation pressure, or fallbacks may occur depending on the collector.

Concurrent GC reduces STW work, but it is not CPU-free. If CPU limits are too tight, the collector may fail to keep pace with allocation rate.

### 6.4. G1 and Concurrent Marking

G1 uses concurrent marking to identify old regions eligible for reclamation in mixed collections. CPU throttling can prolong the concurrent mark cycle and reduce remaining headroom before allocation pressure builds.

Monitor:

- Duration from concurrent start to cycle completion.
- Old region occupancy.
- Allocation rate during the cycle.
- Mixed pause frequency and phase costs.
- Evacuation failures or Full GC fallbacks if they appear.

Do not conclude G1 needs a collector switch from a single incident. First confirm quota, cgroup throttling, live set, and allocation workload.

### 6.5. ZGC and Shenandoah

ZGC and Shenandoah perform many concurrent phases to keep pauses short. Those concurrent phases still consume CPU and memory bandwidth. If CPU quota is low, relocation/marking may fail to keep up with allocation; the application can hit stalls even while individual pauses stay brief.

When analyzing, look at both pause duration and cycle duration, allocation stalls, relocation/evacuation metrics, and CPU throttling. Do not rely solely on p99 pause to conclude the collector is unaffected.

## 7. CPU Throttling Impacts the JIT Compiler

HotSpot's JIT compiler runs on compiler threads. Tiered compilation typically has multiple execution/compilation levels; code can start in the interpreter or C1 and be compiled with higher optimization once a method becomes hot enough.

### 7.1. Slower Warm-Up

When compiler threads are throttled or contend for CPU:

- Compile queues drain more slowly.
- Hot methods remain in the interpreter/C1 longer.
- Optimized code is installed later.
- Startup/warm-up throughput can be lower.
- Early-stage latency can be higher compared to an environment with ample CPU.

This is one reason short benchmarks can yield misleading results if warm-up is not controlled.

### 7.2. JIT Competes with Request Threads for CPU

JIT compilation consumes CPU. In a container with a small quota, compiler threads can consume part of the quota needed by request threads. When the workload bursts, both compiler and application threads can be delayed.

Reducing compiler threads can lessen contention in some workloads, yet also slows down compilation. Do not disable tiered compilation or force compiler count low based on guesswork; measure compile activity, throughput, and latency.

### 7.3. Deoptimization and Recompilation

Deoptimization can occur when assumptions of compiled code no longer hold; the JVM falls back to an appropriate execution level and may recompile later. CPU throttling does not directly mean deoptimization increases, yet it can slow recovery/recompilation and prolong the latency impact.

When suspecting JIT-related latency, use JFR/compilation logs to inspect compile activity, compilation time, code cache, and deoptimization events if recorded by the runtime.

## 8. CPU Throttling and Safepoint Latency

To perform certain VM operations, the JVM requires Java threads to reach a safe state at a safepoint. Running threads need an opportunity to hit a safepoint poll or equivalent mechanism.

If the cgroup throttles CPU, runnable threads may not get scheduled to reach a safepoint promptly. This can lengthen time-to-safepoint or increase the coordination time of VM operations.

Distinguish:

- **Time to safepoint/synchronization:** time from when the VM requests a safepoint until required threads reach a safe state.
- **At safepoint/VM operation:** time the VM spends performing the operation after synchronization.
- **GC phase duration:** time the collector spends executing logged GC phases.

If synchronization increases alongside throttling while GC phase duration does not rise proportionally, investigate thread scheduling/CPU availability. If synchronization is stable while GC work increases, inspect phase costs and live bytes.

A thread dump is only a snapshot; a thread in `RUNNABLE` may be waiting for CPU due to cgroup throttling. Combine multiple dumps with cgroup counters and safepoint logs for evidence.

## 9. Impact on Response Time and Throughput

CPU throttling reduces usable CPU time over short intervals. Requests must wait longer to be processed; queues grow and tail latency can degrade faster than average latency.

### 9.1. Average Latency Masks Tail Latency

Some requests may finish before quota runs out, while requests arriving late in the period must wait for quota replenishment. Thus, p95/p99 can spike sharply even when average CPU usage is not particularly high.

Monitor:

- p50, p95, p99, and max latency.
- Request rate and concurrency.
- Queue depth and time-in-queue.
- CPU usage over short windows.
- Throttled periods/time.
- GC pause/cycle durations.
- JIT compilation/warm-up.

### 9.2. Queueing and Cascading Effects

When a service processes requests slower than the arrival rate, queues grow. Large queues increase memory retention, timeouts, and retries. Retries can generate extra CPU work, exhausting quota even faster and driving latency higher.

Here is a feedback loop that can occur:

~~~mermaid
flowchart TD
    A[CPU quota exhausted] --> B[Threads throttled]
    B --> C[Requests and GC/JIT progress slowly]
    C --> D[Queue depth and latency rise]
    D --> E[Timeouts/retries increase]
    E --> F[Extra CPU work generated]
    F --> A
~~~

Bounding concurrency, queue size, retry budgets, and timeouts helps prevent incident amplification. These limits must be designed around application semantics.

### 9.3. CPU Usage Does Not Equal CPU Demand

If a container is quota-capped, CPU usage may sit right at the limit while demand is much higher. CPU utilization displaying 100% of quota can conceal that the workload wants much more CPU.

Throttling counters, queue growth, and latency reveal clipped demand. Compare CPU usage against request rate and processing time to gauge CPU efficiency.

## 10. Observing CPU Throttling in Production

No single metric suffices for a conclusion. Combine multiple groups of evidence.

### 10.1. cgroup Counters

Read `cpu.stat` and compute deltas for:

- Number of periods.
- Number of throttled periods.
- Total throttled time.
- Total CPU usage.

On cgroup v1, inspect `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpu.stat`. On cgroup v2, inspect `cpu.max`, `cpu.weight`, `cpu.stat`, and `cpu.pressure` if available.

### 10.2. Prometheus/cAdvisor Metrics

Common metrics in Kubernetes/cAdvisor environments include:

- `container_cpu_usage_seconds_total`
- `container_cpu_cfs_periods_total`
- `container_cpu_cfs_throttled_periods_total`
- `container_cpu_cfs_throttled_seconds_total`

Names and availability depend on cAdvisor version, runtime, and metrics pipeline. Some `cfs` metrics may be missing or have different semantics across cgroup v2 environments. Verify the actual series before writing alerts.

Conceptual PromQL example:

~~~promql
rate(container_cpu_cfs_throttled_periods_total[5m])
/
rate(container_cpu_cfs_periods_total[5m])
~~~

This expression estimates the ratio of throttled periods over a 5-minute window, provided both series exist and label selections match. Filter to the exact namespace/pod/container and guard against division by zero.

Throttled seconds rate:

~~~promql
rate(container_cpu_cfs_throttled_seconds_total[5m])
~~~

The throttled seconds metric can accumulate across multiple CPUs/threads per cgroup semantics; do not interpret it directly as wall-clock downtime of the whole container.

### 10.3. Kubernetes Usage

~~~bash
kubectl top pod <pod-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
~~~

`kubectl top` is useful for snapshot CPU and memory usage. It does not directly display all cgroup throttle counters. Use Prometheus/cAdvisor or read cgroup files when needed.

### 10.4. CPU Pressure

Linux Pressure Stall Information (PSI) can show how much time tasks are delayed due to CPU contention. On supporting environments, inspect `/proc/pressure/cpu` or cgroup `cpu.pressure`.

PSI and cgroup quota throttling are related signals, not identical. PSI reflects stall pressure per kernel semantics; throttling counters reflect quota enforcement. Read both when you need to distinguish node-level contention from cgroup quota exhaustion.

## 11. Combining GC Logs, JFR, and Thread Dumps

### 11.1. GC Logs

On HotSpot JDK 9+, enable GC and safepoint logging:

~~~bash
java -Xlog:gc*=info,safepoint=info:file=logs/gc.log:time,uptime,pid,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

When phase detail is needed:

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug,safepoint=info:file=logs/gc-detail.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

Check tags on your runtime with `java -Xlog:help`. JDK 8 uses legacy GC logging flags; do not apply unified logging syntax to runtimes that do not support it.

### 11.2. JFR

JFR can provide:

- Garbage collection events and phase information.
- CPU load/thread CPU load if supported by runtime/profile.
- Execution samples and native method samples.
- Compilation events and compiler activity.
- Thread scheduling/park/monitor events depending on JDK.
- Socket/file I/O events.

Example capturing a short recording:

~~~bash
jcmd <pid> JFR.start name=cpu-gc settings=profile duration=120s filename=cpu-gc.jfr
jfr summary cpu-gc.jfr
jfr metadata cpu-gc.jfr
~~~

Event names/fields and defaults depend on the JDK. Inspect metadata before writing filters; JFR does not directly replace cgroup throttling counters.

### 11.3. Thread Dumps

~~~bash
jcmd <pid> Thread.print -l
~~~

Capture multiple thread dumps spaced briefly apart during an incident. Compare:

- Which workers continue making progress?
- Are many threads `RUNNABLE` while CPU usage hits quota?
- Are threads `BLOCKED`/`WAITING` on locks or downstream dependencies?
- Are GC/compiler threads runnable yet starved of CPU?
- Is there a deadlock or pool starvation independent of throttling?

Thread dumps do not record cgroup throttled state. Timestamp them and pair with cgroup counters.

## 12. A CPU Throttling Investigation Workflow

1. **Confirm container:** Pod, container, node, JDK vendor/version, and incident timeframe.
2. **Read resources:** CPU requests/limits, QoS, cpuset, and actual quota/period.
3. **Check JVM CPU view:** `Runtime.availableProcessors()`, container support, and `ActiveProcessorCount`.
4. **Capture cgroup counters:** snapshot `cpu.stat` twice and compute deltas.
5. **Correlate CPU usage:** compare CPU usage, throttled periods/time, and CPU pressure.
6. **Correlate latency:** p50/p95/p99, request rate, queue depth, timeouts, and retries.
7. **Correlate GC:** pause duration, cycle duration, allocation rate, phase costs, and safepoint synchronization.
8. **Correlate JIT:** warm-up, compilation events, compiler thread activity, and throughput.
9. **Capture thread dumps:** check thread states and pool/lock bottlenecks.
10. **Identify cause of contention:** node contention, CPU limit, cpuset, oversubscription, or downstream waits.
11. **Controlled experiment:** change one variable such as CPU limit, worker count, or concurrency.
12. **Compare same workload:** keep request mix, data set, JDK, heap, and warm-up equivalent.
13. **Watch for regressions:** evaluate latency, throughput, throttling, GC, and node cost together.

## 13. Example: GC Pauses Increase Alongside CPU Throttling

A service has the configuration:

- CPU request: 500m.
- CPU limit: 1 CPU.
- Heap: 2 GiB.
- G1 GC.

During a traffic increase, observations show:

- p99 latency climbs from 180 ms to 700 ms.
- GC pause p99 climbs from 25 ms to 90 ms.
- Throttled period ratio rises from 5% to 75%.
- CPU usage approaches quota during bursts.
- Post-GC heap used does not grow significantly.

A reasonable hypothesis is that the container is CPU-limited during bursts; GC workers and application threads jointly consume quota, lengthening pause wall-clock duration and delaying requests. However, check:

1. Did GC phase breakdown increase due to live bytes/evacuation work?
2. Did safepoint synchronization increase?
3. Did node-level CPU pressure increase?
4. Did JIT warm-up or compilation backlogs coincide?
5. Did downstream latency increase independently?

An experiment can raise the CPU limit or run a canary with a higher quota while holding workload equivalent. If throttling drops and latency/GC pauses improve while live bytes/phase work remain essentially unchanged, the hypothesis is strengthened.

Do not conclude heap must be increased solely because GC pauses increased. If post-GC heap usage is stable while throttling spikes sharply, CPU capacity may be the more important variable.

## 14. Example: Slow JIT Warm-Up in a Small Container

A newly started service runs with a 0.5 CPU quota. Request traffic starts immediately after startup.

What can happen:

- Application threads and compiler threads share a small quota.
- Compile queues drain slowly.
- Some methods stay in the interpreter/C1 longer.
- Early request latency is higher.
- After warm-up, throughput improves once hot methods are compiled.

To investigate:

- Compare cold-start latency and steady-state latency.
- Inspect JFR compilation events or compilation logs.
- Observe CPU throttling in the same window.
- Run a benchmark with controlled warm-up.
- Compare different quota configurations.

Do not simply increase `CICompilerCount`. More compiler threads can burn quota faster and contend with application threads. Test with an appropriate compiler count and measure both warm-up time and steady-state performance.

## 15. Choosing CPU and JVM Configuration

### 15.1. Setting Requests/Limits Based on Workload

Assess CPU demand from load tests and production metrics:

- CPU time per request.
- Peak concurrency.
- Burst duration.
- p95/p99 latency objectives.
- GC/JIT background CPU.
- Node capacity and contention.

CPU request should reflect scheduling needs and baseline consumption. CPU limit needs enough headroom for bursts if the workload is tail-latency sensitive. Too low a limit can trigger frequent CPU throttling; omitting limits must also be evaluated against cluster policy, fairness, and capacity.

No single request/limit ratio fits every Java service.

### 15.2. Confirm Container Support Before Overriding

Before using `ActiveProcessorCount` or adjusting GC/compiler worker flags:

1. Check JDK vendor/version.
2. Confirm `UseContainerSupport` and the CPU count seen by the JVM.
3. Read cgroup quota/period/cpuset.
4. Compare actual worker counts.
5. Measure throttling and latency.

If the JVM already detects quota properly, overriding processor count may worsen heuristics. If an older JVM sees host CPUs instead of the container, upgrading the JDK or configuring appropriately may resolve the root cause.

### 15.3. Tuning GC Workers Targetedly

If quota is low and GC workers are oversubscribed, test lowering `ParallelGCThreads` or `ConcGCThreads` per collector/JDK. Keep in mind:

- Too few workers prolong GC work.
- Too many workers burn quota rapidly and increase contention.
- Concurrent threads consume CPU outside pauses yet still compete for quota.
- Default ergonomics may already outperform manual tuning.

Change only one flag at a time and measure on a representative workload.

### 15.4. Do Not Use ActiveProcessorCount to Mask an Overly Low Quota

`ActiveProcessorCount` affects how the JVM calculates worker defaults; it does not change cgroup quota and grants no extra CPU. If set too low, GC/JIT may use fewer workers and drop throughput; if set too high, thread contention and throttling can rise.

### 15.5. Limiting Concurrency and Queues

When CPU quota is a fixed constraint:

- Cap request concurrency.
- Use bounded queues.
- Apply backpressure.
- Cap retries and retry concurrency.
- Set deadlines on downstream calls.
- Separate background work from request-critical paths where appropriate.

These measures prevent the workload from creating runnable work far exceeding capacity for sustained periods.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A 1-CPU request is a hard cap. | Request mainly governs scheduling/relative share; CPU limit is typically the hard quota. |
| CPU weight is a quota. | Weight only affects proportions under contention. |
| A two-CPU cpuset means the container can use two CPUs continuously. | Quota can be lower; cpuset only restricts where tasks can run. |
| Low average CPU usage means no throttling. | Bursts can exhaust quota within a period and trigger throttling. |
| Thread dump `RUNNABLE` means the thread is running on CPU. | A thread can be runnable yet delayed by scheduler/cgroup. |
| Increasing GC workers always shortens pauses. | With low quota, more workers can exhaust quota faster and get throttled. |
| Concurrent GC needs very little CPU. | Concurrent phases consume CPU alongside the application. |
| CPU throttling affects only application threads. | GC, JIT, safepoint coordination, and runtime threads are also affected. |
| `ActiveProcessorCount` increases container CPUs. | The flag only overrides the CPU count the JVM uses for ergonomics; it does not alter quota. |
| Longer GC pauses prove the heap is too small. | They can stem from throttling, phase work, safepoint synchronization, or node contention. |
| `kubectl top` is sufficient to diagnose throttling. | You need cgroup counters or dedicated throttling metrics. |
| Throttled seconds is wall-clock downtime of the container. | The counter has cgroup/kernel-specific semantics; read units and aggregation carefully. |

## 17. Practice Lab: Measuring CPU Throttling and GC/JIT

The goal is to observe the difference between CPU usage, throttling, and JVM runtime behavior. Run in a test environment with explicit CPU limits.

### 17.1. Prepare Two Configurations

Create two runs with the same image/JDK/heap/workload:

| Run | CPU Limit | Purpose |
|---|---:|---|
| A | 500m | Observe low quota and throttling. |
| B | 2 CPU | Provide extra CPU headroom for comparison. |

Keep CPU request, memory, JVM flags, and workload as consistent as possible. If changing the limit also changes request or node, record that to avoid confounding variables.

### 17.2. Record Environment

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
kubectl top pod <pod-name> -n <namespace>
~~~

Inside the container, read cgroup files corresponding to v1/v2:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

If cgroup v1, locate the controller mount and read the corresponding quota/period/stat files. Do not assume v2 paths exist.

### 17.3. Record JVM Diagnostics

Log:

- `Runtime.availableProcessors()`.
- JDK vendor/version.
- GC selection and JVM flags.
- GC logs with timestamp/uptime.
- JFR recording during the test window.

Example:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> JFR.start name=container-cpu settings=profile duration=180s filename=container-cpu.jfr
~~~

### 17.4. Run Workload

Run the same request mix, concurrency, and duration. Start from low load, ramp up, and record:

- Throughput.
- p50/p95/p99 latency.
- CPU usage.
- Throttled period ratio.
- Throttled time delta.
- GC pause/cycle durations.
- Compilation/warm-up duration.
- Queue depth and timeout/retry counts.

### 17.5. Results Table

| Metric | A: 500m | B: 2 CPU |
|---|---:|---:|
| CPU usage | Actual measurement | Actual measurement |
| Throttled period ratio | Computed from delta | Computed from delta |
| Throttled time | Computed from delta | Computed from delta |
| Throughput | Measured | Measured |
| p95 latency | Measured | Measured |
| p99 latency | Measured | Measured |
| GC pause p99 | Measured | Measured |
| Concurrent GC cycle duration | Measured | Measured |
| JIT warm-up time | Measured | Measured |
| Queue depth | Measured | Measured |

Do not draw conclusions from a single run. Repeat enough times to control for JIT warm-up, GC state, node noise, and workload variation.

## 18. Checklist for Diagnosing CPU Throttling in the JVM

1. What are the container's CPU request/limit?
2. What are the cgroup version and actual quota/period?
3. Which CPUs does effective cpuset allow?
4. Does CPU weight/share play a role under node contention?
5. How much did `nr_throttled`/`nr_periods` and throttled time grow during the incident?
6. Did CPU usage hit quota during bursts?
7. What does `Runtime.availableProcessors()` report?
8. Is container support enabled/supported on this JDK?
9. Is `ActiveProcessorCount` overridden?
10. Do GC worker/concurrent worker counts fit the quota?
11. Did GC pauses grow due to phase work or safepoint synchronization?
12. Did concurrent GC stretch out or experience allocation stalls?
13. Did JIT compilation/warm-up slow down?
14. Do p95/p99 latency, queue depth, retries, and timeouts align with throttling windows?
15. Did node CPU contention/PSI rise?
16. Have you run a canary changing a single CPU variable with the same workload?

## 19. Self-Check

**Scenario 1:** A cgroup quota of 50,000 µs and period of 100,000 µs equals how many CPUs?

**Hint:** 0.5 CPU on average. This is a time-based quota, not a reserved half of a physical CPU.

**Scenario 2:** A container has a cpuset of 4 CPUs and a quota of 1 CPU. Can it use all 4 CPUs continuously?

**Hint:** No. Cpuset restricts where tasks run; quota restricts average total CPU time.

**Scenario 3:** Average CPU usage is only 60% of the limit, yet throttled periods keep climbing. What could explain this?

**Hint:** Bursty workloads exhaust quota within certain periods and get throttled; the averaging window hides the bursts.

**Scenario 4:** GC pauses increase alongside throttled time. Can you conclude a GC algorithm regression?

**Hint:** Not yet. Compare phase work, live bytes, safepoint synchronization, and CPU quota/pressure.

**Scenario 5:** Raising `ParallelGCThreads` makes pauses longer in a 0.5-CPU container. Why?

**Hint:** Many workers can burn quota rapidly, increase contention, and get throttled together. Benchmark an appropriate worker count.

**Scenario 6:** G1 concurrent cycles stretch out under low quota while pauses stay short. Is there a problem?

**Hint:** Concurrent GC may be failing to keep up with allocation despite short STW pauses. Check cycle duration, headroom, and allocation stalls.

**Scenario 7:** `Runtime.availableProcessors()` reports more CPUs than the actual quota. What should you check?

**Hint:** JDK/container support, cgroup visibility, cpuset, and `ActiveProcessorCount`; do not raise worker counts before verifying.

**Scenario 8:** A thread dump shows many `RUNNABLE` threads while the cgroup is throttled. Is this a contradiction?

**Hint:** No. `RUNNABLE` is a Java thread state; the thread may not have been granted CPU by the scheduler.

## Conclusion

CPU throttling occurs when a cgroup exhausts its CPU quota within a period and must wait for quota replenishment. CPU quota/period sets a hard cap, CPU weight adjusts contention proportions, and cpuset restricts permitted CPUs; Kubernetes requests and limits map into these mechanisms per runtime/node policy. When a container is throttled, application threads, GC workers, concurrent collectors, the JIT compiler, and threads waiting to reach safepoints can all be delayed. The result can be longer GC pauses/cycles, slow JIT warm-up, growing queues, and degraded p95/p99 latency even when average CPU usage is not very high. Diagnosis requires reading cgroup counters by delta, verifying the JVM CPU view, correlating GC logs/JFR/thread dumps with latency and queue metrics, and then testing changes to CPU capacity or worker/concurrency settings one variable at a time. `ActiveProcessorCount` and GC worker flags only tune JVM ergonomics; they do not create additional CPU time beyond the container quota.
