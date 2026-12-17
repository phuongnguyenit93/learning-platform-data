# availableProcessors() and Resources Observed by the JVM

A Java application often uses the processor count reported by the JVM to determine parallelism for worker pools, batch jobs, or data-processing algorithms. The **Runtime.availableProcessors()** API provides the number of processors the JVM currently considers available to the process. In container environments, this number may differ from the host's CPU count because the JVM can detect CPU affinity, cpuset, and CPU limits enforced by cgroups.

The available processor count is an important input for the runtime, but it is not a guarantee that the application can use that many CPU cores simultaneously at all times. CPU quota limits CPU time within a period; cpuset restricts the set of CPUs on which a process is allowed to run; CPU contention and throttling also affect actual throughput. A JVM may report 4 processors while the application still experiences throttling due to quota or CPU sharing with other workloads.

This lesson belongs to the **Runtime API** chapter of the RUNTIME_JVM_RUNTIME module. It focuses on how the JVM observes resources, how containers limit CPU and memory, how APIs and flags reflect those limits, and how to diagnose cases where the reported processor count differs from expectations.

## 1. What Does Runtime.availableProcessors() Answer?

### 1.1 Basic API

In Java:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("Available processors: " + processors);
~~~

The return value is the number of processors the JVM currently considers available to the application. It is commonly used to:

- Choose parallelism for worker pools.
- Estimate the number of CPU-bound tasks that can run concurrently.
- Set algorithm parallelism levels.
- Help runtime components choose GC worker or compiler thread counts.
- Configure default parallelism for certain frameworks and concurrency utilities.

This is a positive integer, but its meaning is **available processors from the runtime's perspective**, not necessarily the host's socket count, physical core count, or hardware thread count in every environment.

### 1.2 The value may change during the JVM lifecycle

The API specification allows the number of available processors to change during JVM execution. Therefore, if an application needs an up-to-date value, it should not assume a single reading at startup will always reflect current resource configuration.

In practice, the extent to which a JVM reflects dynamic resource changes depends on JDK version, platform, container detection mechanism, and how the runtime updates this information. Some executors or frameworks read parallelism at initialization and keep it fixed; calling the API again does not automatically resize existing pools.

Example:

~~~java
Runtime runtime = Runtime.getRuntime();

int atStartup = runtime.availableProcessors();
// ... application runs ...
int current = runtime.availableProcessors();

System.out.printf("startup=%d, current=%d%n", atStartup, current);
~~~

If the two values differ, inspect which pools and runtime components can adapt. If they are equal, that does not prove the host/container did not change limits; the JVM/runtime may not have updated or the environment may not support dynamic updates.

### 1.3 Not a measure of CPU utilization

`availableProcessors()` does not indicate:

- How busy the CPU is in percentage terms.
- How many cores are idle.
- How long the application is being throttled.
- How many other workloads are competing for CPU.
- How much CPU time a task will receive in the next second.

To evaluate throughput, combine CPU usage, cgroup throttling metrics, run queue, application throughput, and latency.

## 2. CPU Resource Layers to Distinguish

### 2.1 Host CPU topology

A physical machine or VM may have:

- Sockets/packages.
- Physical cores.
- Hardware threads/logical processors.
- NUMA nodes.

The operating system schedules threads onto logical CPUs. The logical CPU count visible on the host is typically the number shown by commands like `lscpu` or monitoring systems.

However, a Java process may be restricted to running on a subset of CPUs or limited in total CPU time. Hence, the host's logical CPU count is not necessarily the JVM's available processor count.

### 2.2 CPU affinity and cpuset

CPU affinity is the set of CPUs on which a process or thread is permitted to run. On Linux, the `cpuset` cgroup can restrict a workload to a specific set of CPUs.

For example, a host has 32 logical CPUs, but a container is only allowed to run on CPUs 8–11. Then cpuset permits 4 logical CPUs. The process cannot execute on other CPUs even though the host has more CPUs available.

### 2.3 CPU quota and period

CPU quota limits the total CPU time a cgroup may consume within a given period.

For example, a quota equivalent to 1.5 CPUs means the workload can consume roughly 1.5 CPU-seconds total per 1-second period, depending on kernel distribution and scheduler behavior. It does not mean the process is pinned to exactly one and a half cores at all times; the process may run concurrently on multiple CPUs during part of the period and then get throttled once the quota is exhausted.

A container may be allowed to run on 8 CPUs via cpuset while having a quota equivalent to only 2 CPUs. These two limits answer different questions:

- Cpuset: which CPUs is the process allowed to run on?
- Quota: how much total CPU time is the cgroup allowed to consume?

### 2.4 CPU shares/weight

CPU shares in cgroup v1 or CPU weight in cgroup v2 represent relative weight when cgroups compete for CPU. This is not a hard limit on processor count. When the host is idle, a low-weight cgroup can still use more CPU than its relative share; when under contention, the scheduler distributes time according to weights.

Do not equate CPU shares/weight with quota. Inspect the exact controllers and cgroup configuration of your deployment environment.

## 3. How Does the JVM See Containers?

### 3.1 Container-aware JVM

Before the JVM gained full container awareness, a process running inside a container might rely on host resources reported by the kernel. The JVM could then see more CPUs or memory than the container was allocated, resulting in oversized GC workers, thread pools, or heap ergonomics.

HotSpot added container awareness to detect certain cgroup limits and apply them in ergonomics. Container support is enabled by default on modern JDK releases that support it; older versions or vendor-specific builds may behave differently.

Do not infer behavior from the major version number alone. Verify the JDK vendor, update release, cgroup version, flags, and logs of the actual running process.

### 3.2 Limits that can be detected

Depending on the JDK and platform, HotSpot may consider:

- CPU set/cpuset.
- CPU quota and period.
- Cgroup memory limit.
- Other container details supported by the runtime.

The JVM does not necessarily reflect every OS limit or every orchestrator policy. PID limits, I/O limits, network limits, and other quotas are not represented by `availableProcessors()`.

### 3.3 UseContainerSupport

HotSpot provides the related flag:

~~~bash
-XX:+UseContainerSupport
~~~

On modern supporting JDKs, container support is typically enabled by default. This flag may not exist or may have different semantics on older JDKs/vendors. Check the actual flags rather than copying settings from another runtime.

You can inspect flags with:

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.flags
~~~

Do not disable container support just to make `availableProcessors()` match the host CPU count. Doing so can cause the JVM to size itself for resources the container is not actually permitted to use.

## 4. Cgroup v1 and v2: Reading CPU Limits

### 4.1 Cgroup v1

In cgroup v1, common CPU files include:

| File | Meaning |
|---|---|
| `cpu.cfs_quota_us` | CPU quota in microseconds; a negative value typically indicates unlimited quota. |
| `cpu.cfs_period_us` | Period length in microseconds. |
| `cpu.shares` | Relative weight under CPU contention. |
| `cpuset.cpus` | Set of CPUs allowed by cpuset. |

A reference calculation:

\[
CPU_{\text{quota}} =
\frac{cpu.cfs\_quota\_us}{cpu.cfs\_period\_us}
\]

For example, a quota of 150000 microseconds and a period of 100000 microseconds corresponds to 1.5 CPUs in time budget. This is a theoretical quota level, not a guarantee that the application continuously gets 1.5 cores.

### 4.2 Cgroup v2

In cgroup v2, common files include:

| File | Meaning |
|---|---|
| `cpu.max` | Two values for quota and period; `max` indicates unlimited quota. |
| `cpu.weight` | Relative weight under CPU contention. |
| `cpuset.cpus` | Permitted CPUs per cpuset configuration. |
| `cpuset.cpus.effective` | Effective CPU set after applying hierarchy limits. |

Example `cpu.max`:

~~~text
150000 100000
~~~

The first value is quota and the second is period, both in microseconds. A ratio of 1.5 corresponds to a CPU time budget of roughly 1.5 CPUs per period.

If `cpu.max` is:

~~~text
max 100000
~~~

then the cgroup has no hard quota at that level. Cpuset limits or quotas in parent cgroups may still apply.

### 4.3 Hierarchy and parent limits

Containers typically reside inside a cgroup hierarchy. Effective limits may come from the current cgroup or an ancestor. Reading only one file in the container directory can miss quotas/limits set at a parent level.

In Kubernetes or other orchestration platforms, pod/container specs may be translated into cgroup settings depending on the runtime and kernel version. When investigating, identify the process's actual cgroup path and inspect relevant ancestors.

### 4.4 Cpuset and quota can coexist

Suppose:

- cpuset permits CPUs 2–7, i.e., 6 logical CPUs.
- `cpu.max` corresponds to 2 CPUs.

The JVM may detect a CPU set of 6 CPUs while the time budget corresponds to only 2 CPUs. How the JVM converts this information into active processor count depends on the HotSpot version and algorithm. Inspect the runtime-reported value and container detection logs rather than taking a single number as definitive.

## 5. How CPU Limits Affect Thread Pools and GC

### 5.1 availableProcessors is a runtime input

Many components use processor count to choose parallelism:

- The garbage collector chooses worker counts for parallel/concurrent phases.
- The JIT compiler may adjust compiler threads.
- `ForkJoinPool.commonPool()` defaults its parallelism based on available processors and pool-specific rules.
- Frameworks may size worker pools based on `availableProcessors()`.
- Applications select concurrency for CPU-bound tasks.

If the JVM sees 32 processors while the container only has a 2-CPU quota, some pools may spawn too many workers, causing context switching, CPU contention, and increased memory footprint.

### 5.2 Too many workers do not create more CPU capacity

Suppose an application has a quota equivalent to 2 CPUs but spawns 32 CPU-bound workers. At most ~2 CPU-seconds per second are granted by the quota. All 32 workers must compete for that same budget.

Consequences may include:

- Increased context switching.
- Long run queues.
- CPU throttling.
- Throughput failing to scale with worker count.
- Higher tail latency as tasks wait for CPU.
- Increased thread stack and per-thread memory.

Increasing thread count only helps when the workload spends most of its time waiting on I/O or when genuine unutilized parallel capacity exists. For CPU-bound work, size based on CPU budget and benchmarks.

### 5.3 Too few workers also waste capacity

If an application creates only one worker even though it can use 8 CPUs, CPU-bound throughput may suffer. Therefore, do not hard-code a pool size for one environment and copy it unchanged across every deployment.

Use environment-appropriate configuration and measure CPU utilization, throttling, queue depth, and latency. Needs may differ across local development, bare metal, VMs, and containers.

## 6. ActiveProcessorCount

### 6.1 Overriding the processor count used by the JVM

HotSpot provides:

~~~bash
-XX:ActiveProcessorCount=2
~~~

This flag specifies the active processor count the JVM uses for internal decisions related to processor count. It is useful when:

- An older JDK's container detection does not accurately reflect limits.
- The runtime environment has special quota/affinity setups.
- You want to control GC/runtime parallelism.
- You need to test behavior across different processor counts.

This overrides the JVM's view; it does not alter kernel CPU quota or cpuset. Setting `ActiveProcessorCount=8` in a container with a 2-CPU quota causes the JVM to configure for 8 processors while the kernel still caps CPU time.

### 6.2 Using the override carefully

Example:

~~~bash
java -XX:ActiveProcessorCount=2 -jar service.jar
~~~

Before setting it:

1. Measure actual quota, cpuset, and throttling.
2. Check `availableProcessors()` inside the process.
3. Identify which pools/GC components use the processor count.
4. Choose a value aligned with the CPU budget and workload.
5. Benchmark throughput, p95/p99 latency, CPU usage, and thread count.
6. Document the reason for the override in deployment configuration.

Do not use this override to mask misconfigured containers. If the orchestrator allocates a 4-CPU quota but the JVM sees only 1, investigate the detection issue before forcing it to 4.

## 7. Other Resources the JVM Can Observe

`availableProcessors()` only answers about CPU. The JVM can observe or consume several other system limits and details.

### 7.1 Memory limit

The container memory limit influences how the JVM chooses heap max via ergonomics. Common flags:

- `-XX:MaxRAMPercentage`
- `-XX:InitialRAMPercentage`
- `-Xms`
- `-Xmx`

Example:

~~~bash
java -XX:MaxRAMPercentage=65 -jar service.jar
~~~

This percentage applies to the memory base recognized by the JVM per runtime/flags. It does not guarantee 65% of total container memory is safely usable as heap after accounting for all native memory. Metaspace, code cache, thread stacks, direct buffers, JNI allocations, and OS overhead still require budget.

### 7.2 PID/thread limits

Cgroups or the OS may limit process/thread counts. Java platform threads typically map to OS threads; creating too many threads can fail even when heap is free and `availableProcessors()` is high.

Typical symptoms:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
pthread_create failed
Resource temporarily unavailable
~~~

Causes may include PID limits, `ulimit`, insufficient native memory for stacks, kernel limits, or an excessive thread count. `availableProcessors()` does not report the maximum number of threads allowed.

### 7.3 I/O and network

The JVM can observe I/O state via APIs and the OS, but `availableProcessors()` cannot represent:

- IOPS quotas.
- Disk bandwidth limits.
- Network throughput/connection limits.
- File descriptor limits.
- Storage latency.

An application may have abundant CPU yet be bottlenecked by database, disk, or network. Classify the bottleneck before increasing parallelism.

### 7.4 NUMA and CPU topology

On multi-NUMA-node machines, memory access latency may depend on the node. `availableProcessors()` does not fully describe topology, locality, or memory bandwidth. For NUMA-sensitive workloads, use specialized OS/JVM tools and benchmark on matching hardware.

## 8. Verifying the JVM's Perspective

### 8.1 Printing availableProcessors() from within the process

A simple diagnostic snippet:

~~~java
public final class RuntimeSnapshot {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        System.out.println("availableProcessors="
                + runtime.availableProcessors());
        System.out.println("maxMemory=" + runtime.maxMemory());
        System.out.println("totalMemory=" + runtime.totalMemory());
        System.out.println("freeMemory=" + runtime.freeMemory());
        System.out.println("os.name=" + System.getProperty("os.name"));
        System.out.println("os.arch=" + System.getProperty("os.arch"));
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vm.name=" + System.getProperty("java.vm.name"));
    }
}
~~~

`Runtime.maxMemory()` estimates the maximum heap the JVM may attempt to use; `totalMemory()` is the heap currently allocated to the JVM as reported by the runtime; `freeMemory()` is the free portion within the allocated heap. These values are not total process RAM or native memory metrics.

### 8.2 jcmd

For a running process:

~~~bash
jcmd <pid> VM.info
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

`VM.info` can display VM and container details on supporting HotSpot builds. Exact contents vary by JDK. `VM.flags` shows effective flags; `system_properties` shows runtime properties.

### 8.3 Container logging

On HotSpot builds supporting unified logging, container detection logs can be enabled:

~~~bash
java -Xlog:os+container=trace -version
~~~

Tags and log levels depend on the JDK. Use:

~~~bash
java -Xlog:help
~~~

to check available tags. Trace output can be very verbose; enable it while investigating startup or container detection and turn it off when not needed.

### 8.4 Viewing flags and system settings

~~~bash
java -XX:+PrintFlagsFinal -version
java -XshowSettings:system -version
~~~

Availability of system/container settings output depends on the JDK. Compare output against:

- Orchestrator resource configuration.
- Actual cgroup files.
- `availableProcessors()` inside the process.
- CPU throttling metrics.

## 9. Checking Cgroups and CPU Throttling on Linux

### 9.1 Cgroup v2

In Linux environments using cgroup v2, inspect the relevant files in the process's cgroup:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.weight
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/cpu.stat
~~~

The paths above are examples at the root cgroup. In a real container, the process may reside in a subdirectory; find the cgroup path from `/proc/self/cgroup` and mount information in `/proc/self/mountinfo`.

`cpu.stat` commonly contains counters such as `usage_usec`, `nr_periods`, `nr_throttled`, and `throttled_usec` on supporting kernels. Compare deltas over time to see whether the cgroup is being throttled.

### 9.2 Cgroup v1

Files may be located under controller mount points:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.shares
cat /sys/fs/cgroup/cpuset/cpuset.cpus
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/pids/pids.max
~~~

Actual names and paths depend on mount layout, systemd slices, and container runtime. Do not assume every machine mounts controllers at these exact example paths.

### 9.3 Interpreting throttling

If `nr_throttled` and `throttled_usec` increase rapidly under high load, the workload may be exhausting its CPU quota. `availableProcessors()` may still return a reasonable positive number, yet the application does not receive continuous CPU time.

Diagnostic example:

1. `availableProcessors()` reports 4.
2. CPU quota corresponds to 2 CPUs.
3. CPU usage hits the quota across multiple periods.
4. `nr_throttled` rises.
5. p99 latency increases even though worker count is unchanged.

The logical conclusion is that the workload is experiencing quota throttling or CPU contention; do not assume the JVM reported incorrectly based solely on the number 4. Check which cpuset/quota the JDK used to compute active processor count and whether pool parallelism fits a 2-CPU budget.

## 10. Example: JVM Reports More CPUs Than Quota

An application runs in a container:

- Host has 16 logical CPUs.
- Container cpuset allows CPUs 0–7.
- Cgroup quota corresponds to 2 CPUs.
- An older runtime or one that does not detect quota may report `availableProcessors()` as 8 based on cpuset.

This can happen when container support is missing, disabled, or unable to detect quota in the runtime in use. A modern HotSpot that recognizes both controllers may calculate active processor count differently, typically factoring quota together with cpuset per that version's algorithm. Whether the API value is 8 or 2, the quota still caps total CPU time; workers can run on multiple CPUs for part of a period and then be throttled.

Resolution workflow:

1. Verify JDK vendor/version and container support.
2. Read `cpu.max` or v1 quota/period, effective cpuset, and ancestor limits.
3. Enable container trace logging to see which controllers the JVM detects.
4. Measure throttling and CPU usage under real workload.
5. Inspect `ForkJoinPool`, GC workers, and executor sizes.
6. If needed, test `ActiveProcessorCount=2` in a controlled benchmark.
7. Compare throughput, latency, CPU throttling, and thread counts.

The goal is choosing a configuration suited to the CPU budget and workload, not necessarily forcing the API return value to match a single number taken from the host.

## 11. ForkJoinPool and Default Parallelism

### 11.1 Common pool

`ForkJoinPool.commonPool()` is shared by many APIs, including certain async `CompletableFuture` operations when no executor is specified. Default parallelism is generally based on available processors subject to pool-specific rules and can be overridden via system property:

~~~bash
-Djava.util.concurrent.ForkJoinPool.common.parallelism=4
~~~

Do not assume common pool size always equals `availableProcessors()`. Check at runtime:

~~~java
ForkJoinPool pool = ForkJoinPool.commonPool();
System.out.println("processors="
        + Runtime.getRuntime().availableProcessors());
System.out.println("commonPoolParallelism="
        + pool.getParallelism());
~~~

### 11.2 Blocking in ForkJoinPool

`ForkJoinPool` is primarily designed for splittable tasks and work-stealing. If workers block for long periods on I/O or locks, effective parallelism drops. `ManagedBlocker` can inform the pool of certain blocking operations, though not every blocking API automatically triggers worker compensation.

For I/O-bound tasks, consider virtual threads or an appropriate dedicated executor. Do not raise common pool parallelism just to compensate for prolonged blocking without measuring the impact.

### 11.3 Dedicated executors

An application can create a dedicated executor configured for its workload:

~~~java
int cpuBudget = Runtime.getRuntime().availableProcessors();
int workers = Math.max(1, cpuBudget);

ExecutorService cpuPool = Executors.newFixedThreadPool(workers);
~~~

This example is only a simple baseline. Consider quota, CPU contention, task duration, blocking, latency targets, and other pools running in the same container. If multiple pools each size themselves to `availableProcessors()`, total workers can far exceed the CPU budget.

## 12. availableProcessors and Virtual Threads

Virtual threads do not equate to one platform thread per task. The scheduler uses a number of carrier platform threads to execute many virtual threads.

The virtual-thread scheduler's default carrier parallelism is related to processor availability and JVM settings, whereas the number of virtual threads created can be much larger. That does not increase CPU capacity.

Distinguish:

- **Virtual thread count:** number of existing logical tasks/threads.
- **Carrier count:** number of platform threads executing virtual threads.
- **availableProcessors():** number of processors the JVM considers available.
- **CPU quota:** the cgroup's CPU time budget.

For I/O-bound workloads, many virtual threads can wait without pinning carriers during supported blocking operations. For CPU-bound workloads, concurrent executing tasks remain limited by the CPU budget.

## 13. Memory and Other Container Limits

### 13.1 Memory limit is not heap max

Container memory limits can encompass:

- Java heap.
- Metaspace and class metadata.
- Code cache.
- Thread stacks.
- Direct buffers and mapped pages.
- JNI/native library allocations.
- JVM internal native structures.
- Page cache or other cgroup/kernel memory accounting.

The JVM may use the container memory limit to choose heap ergonomics, but `Xmx` must still leave room for non-heap/native memory.

### 13.2 PID limit and unable to create native thread

A process can hit `pids.max` even when `availableProcessors()` is high. Creating new platform threads then fails. Check:

- `pids.current` and `pids.max` on cgroup v2.
- `pids.current` and `pids.max` under v1 controllers.
- `ulimit -u`.
- Thread count in `/proc/<pid>/status` or OS tools.
- Stack size and native memory.

Reducing thread count, pool size, or raising the PID limit per policy may be necessary. Increasing heap does not fix native thread creation errors.

### 13.3 I/O limits

If disk I/O is limited, adding CPU workers may just lengthen queues. If network or database is the bottleneck, `availableProcessors()` does not determine optimal concurrency. Observe downstream latency, queue depth, IOPS/bandwidth, and connection limits.

## 14. Common Discrepancies Across Environments

| Environment | What may differ |
|---|---|
| Developer laptop | Host CPU count, power mode, and background workload. |
| VM | vCPU topology, hypervisor scheduling, and CPU steal time. |
| Uncapped container | May see many CPUs per host/cpuset. |
| Container with cpuset | Allowed to run only on a specific set of CPUs. |
| Container with quota | Capped on total CPU time even if runnable on multiple CPUs. |
| Kubernetes | CPU request and CPU limit have different semantics; limit usually translates to quota, request usually affects scheduling/weight. |
| CI runner | CPU quota, shared host, and contention vary by runner type. |

CPU request does not mean CPU limit. A pod with a low request and no limit can use more CPU than its request when the node has spare capacity, depending on cluster configuration. Conversely, a CPU limit enforces a hard cgroup quota.

## 15. Investigation Workflow When availableProcessors() Looks Unusual

1. **Measure inside the JVM:** log `availableProcessors()`, JDK version/vendor, `os.name`, and `os.arch`.
2. **Inspect JVM flags:** check `UseContainerSupport` and `ActiveProcessorCount`.
3. **Identify container/cgroup:** retrieve the process cgroup path and hierarchy.
4. **Read cpuset:** inspect `cpuset.cpus.effective` or `cpuset.cpus`.
5. **Read quota:** inspect v2 `cpu.max` or v1 quota/period.
6. **Check ancestor limits:** do not read only the leaf cgroup.
7. **Read JVM container logs:** enable `os+container` logging if supported by the runtime.
8. **Measure throttling:** compare `cpu.stat` before/after workload.
9. **Check pool sizes:** common pool, executors, GC workers, and compiler threads.
10. **Check other bottlenecks:** memory, PIDs, I/O, network, and downstream services.
11. **Benchmark changes:** test flags or pool sizes under comparable load conditions.
12. **Document configuration:** JDK, kernel, cgroup mode, quota, cpuset, flags, and metrics.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `availableProcessors()` always equals host physical cores. | It reflects the processor count the JVM considers available, which can be affected by containers and affinity. |
| `availableProcessors()` is CPU utilization. | It is the available processor count, not percentage of busy CPU. |
| A 2-CPU quota means the process always runs on exactly two cores. | Quota caps total CPU time; the process can run on multiple CPUs during part of a period and then be throttled. |
| Cpuset and quota are the same thing. | Cpuset restricts which CPUs can run the process; quota restricts total CPU time. |
| CPU shares/weight are a hard quota. | Shares/weight are relative weights under contention. |
| The JVM always reads every cgroup limit on every JDK. | Support depends on JDK, vendor, OS, and cgroup version; verify at runtime. |
| Raising `ActiveProcessorCount` gives the container more CPU. | The flag only overrides the JVM's view; kernel quota/cpuset do not change. |
| If `availableProcessors()` is 4, every pool should have 4 workers. | Pool size depends on workload, blocking, quota, other pools, and latency targets. |
| Virtual threads make CPU-bound tasks run faster. | Virtual threads reduce thread cost for many waiting tasks; CPU remains bounded by the budget. |
| As long as heap is free, creating platform threads always succeeds. | PID limits, ulimit, native memory, and stack budgets can prevent thread creation. |
| CPU request in Kubernetes is the CPU limit. | Request governs scheduling/weight; limit usually applies a hard quota. |
| The JVM reporting fewer processors than the host is definitely a bug. | Container cpuset/quota can legitimately produce a lower count. |

## 17. Operational Checklist

- Log `availableProcessors()` from within the process and record JDK vendor/version.
- Check effective `UseContainerSupport` and `ActiveProcessorCount`.
- Identify cgroup v1/v2 and the process path.
- Read both quota/period and effective cpuset.
- Check quotas/limits in ancestor cgroups.
- Measure `cpu.stat`/throttling alongside throughput and latency.
- Do not treat `availableProcessors()` as CPU utilization or a guarantee.
- Check the total worker count across all executors/common pool/GC/compiler.
- Distinguish CPU-bound from I/O-bound workloads before choosing pool sizes.
- Inspect memory, PID, I/O, and network limits when encountering thread creation errors or high latency.
- Benchmark `ActiveProcessorCount`/pool changes under the same workload.
- Save cgroup settings and JVM flags with the production baseline.

## 18. Key Takeaways

- `Runtime.availableProcessors()` returns the number of processors the JVM currently considers available; it is not physical cores, CPU utilization, or guaranteed CPU time.
- Cpuset/affinity answers which CPUs the process can run on; quota/period limits total CPU time.
- Cgroup v1 commonly uses `cpu.cfs_quota_us` and `cpu.cfs_period_us`; cgroup v2 uses `cpu.max`. CPU shares/weight are relative weights, not hard quotas.
- Container-aware JVMs can use cgroup limits in ergonomics, though support depends on JDK/vendor/OS; verify with flags and container logs.
- `ActiveProcessorCount` overrides the processor count the JVM uses for internal decisions without changing kernel limits.
- GC, `ForkJoinPool`, compiler, and executors may rely on processor count; too many workers do not create extra CPU capacity.
- Virtual threads allow many waiting tasks, while CPU-bound work remains bounded by processors/quota.
- Memory, PID, file descriptor, I/O, and network limits are separate resource dimensions not represented by `availableProcessors()`.
- Investigating unusual processor counts requires cross-checking JVM output, cgroup hierarchy, cpuset, quota, throttling, and pool sizes.
- Tuning must be validated using realistic workloads, throughput, tail latency, CPU usage, and throttling metrics.
