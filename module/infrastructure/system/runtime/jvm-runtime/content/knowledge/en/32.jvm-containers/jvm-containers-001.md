# Cgroups, CPU Quota, and Resource Limits Perceived by the JVM

## 1. Why Must We Understand Container Resources?

A JVM running inside a container is still a process scheduled and allocated memory by the operating system. A container creates resource boundaries using cgroups, namespaces, and runtime/orchestrator policies. Therefore, a JVM may run on a 64-CPU host while being granted only a fraction of CPU capacity and a much smaller memory limit.

If the JVM does not accurately recognize these limits, it may:

- Choose a maximum heap size that is too large relative to the memory limit.
- Create a number of worker or compiler threads based on the host CPU count instead of the container CPU quota.
- Experience CPU throttling even while the host still has idle CPUs.
- Fail to create platform threads due to a PID/thread limit.
- Be terminated by the kernel/container runtime for exceeding the memory limit before having a chance to throw a Java `OutOfMemoryError`.

**Cgroup** (control group) is a Linux mechanism for organizing and limiting resources for a group of processes/tasks. The JVM can read certain cgroup information to adjust ergonomics, such as the number of available processors and the RAM used to compute the heap size. The level of support depends on the JDK, vendor, operating system, and cgroup version.

The scope of this lesson covers CPU quota, CPU set, memory limit, PID/thread limit, how HotSpot detects containers, and how to verify which limits the JVM actually sees.

## 2. A Container Is Not a Machine with Dedicated CPU and RAM

Containers typically share a kernel with the host. Cgroups apply resource policies to processes within a group; namespaces isolate how processes view PIDs, mounts, networks, and certain other resources.

~~~mermaid
flowchart TD
    H[Linux host: physical CPU and RAM] --> CG[Cgroup hierarchy]
    CG --> C1[Container A]
    CG --> C2[Container B]
    C1 --> J1[JVM A]
    C2 --> J2[JVM B]
    J1 --> L1[CPU quota, cpuset, memory limit]
    J2 --> L2[CPU quota, cpuset, memory limit]
~~~

Two JVMs on the same host may see different limits. Beyond the container's direct limits, a parent cgroup or pod quota may further restrict total resources.

A container does not necessarily have dedicated physical CPU/RAM. It has a permitted resource scope defined by cgroup configuration and platform policies.

## 3. Cgroup v1 and Cgroup v2

Linux has two common cgroup generations:

- **cgroup v1:** controllers such as CPU, memory, and pids can be mounted in separate hierarchies.
- **cgroup v2:** uses a unified hierarchy where controllers are managed in a unified cgroup tree.

File names, mount locations, and metric representations differ. You should not assume every container has the exact same path such as `/sys/fs/cgroup/cpu.max`.

To identify the environment, you can inspect:

~~~bash
cat /proc/self/cgroup
cat /proc/self/mountinfo
~~~

These two files show which cgroup the current process belongs to and how cgroup filesystems are mounted. Inside a container, paths may have been adjusted by namespaces or the runtime.

### 3.1. Controllers Important to the JVM

| Controller | Resource | Impact on the JVM |
|---|---|---|
| cpu | CPU bandwidth and CPU distribution | CPU quota, throttling, relative CPU allocation |
| cpuset | Set of CPUs permitted to run on | Restricts the specific CPUs on which tasks can be scheduled |
| memory | Memory accounted to the cgroup | Memory limit, reclaim, and OOM kill |
| pids | Number of tasks in the cgroup | Kernel-level process and thread limit |

The JVM does not manage every controller or every container policy on its own. It can only adjust according to the information that the runtime/JDK supports and can read.

## 4. CPU Quota: Limiting CPU Time

CPU quota limits the amount of CPU time a cgroup can consume within a period. It is typically expressed using quota and period.

### 4.1. Cgroup v2: cpu.max

The `cpu.max` file has the format:

~~~text
quota period
~~~

Example:

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Hypothetical output:

~~~text
150000 100000
~~~

Meaning:

- Quota: 150,000 microseconds of CPU time.
- Period: 100,000 microseconds of wall-clock time.
- Average CPU capacity granted: 150,000 / 100,000 = 1.5 CPUs.

If quota is `max`, the cgroup has no CPU hard quota limit at that level. A parent cgroup may still enforce a limit.

### 4.2. Cgroup v1: CFS Quota and Period

In cgroup v1, common files include:

- `cpu.cfs_quota_us`: CPU quota in microseconds.
- `cpu.cfs_period_us`: period length in microseconds.
- `cpu.stat`: usage and throttling statistics.

Example:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpu/cpu.stat
~~~

If quota is `-1`, that controller does not set a hard quota limit. Actual paths may vary depending on hierarchy and mounts.

### 4.3. Quota Is Not Physical Core Count

A quota of 1.5 CPUs does not mean the container owns a dedicated core and a half. The cgroup can run across multiple CPUs during part of a period, exhaust its quota, and then be throttled until the next period.

For example, a workload may run concurrently on multiple CPUs for a short burst and then be paused temporarily when the quota runs out. This can raise p95/p99 latency even when average CPU utilization is not always high.

CPU quota limits total CPU time within a period, whereas cpuset limits the set of CPUs on which tasks are permitted to run. Both types of limits can coexist.

## 5. CPU Set and CPU Weight/Share

### 5.1. Cpuset: Which CPUs Are Permitted to Run?

Cpuset specifies the set of CPUs on which tasks are permitted to run. In cgroup v2, a commonly used file is:

~~~bash
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

In cgroup v1, the common file is `cpuset.cpus`. The value can be a range or list of CPUs, for example:

~~~text
2-5
~~~

This indicates that tasks can be scheduled on CPUs with IDs 2, 3, 4, and 5, within the current hierarchy and configuration.

### 5.2. CPU Weight/Share: Relative Distribution Under Contention

In cgroup v2, `cpu.weight` represents the relative weight among sibling cgroups when they compete for CPU. In cgroup v1, `cpu.shares` serves a similar role.

Weight/share is not a hard CPU cap like quota. A cgroup with low weight can still use substantial CPU when other cgroups have no demand; under contention, weights affect how capacity is divided.

Do not confuse them:

| Mechanism | Question Answered |
|---|---|
| CPU quota | How much total CPU time can the cgroup consume per period? |
| Cpuset | Which CPUs are tasks permitted to run on? |
| CPU weight/share | When cgroups compete, how is relative CPU capacity distributed? |

CPU weight/share should not be used as a direct measure of the number of processors the application can use. How the JVM interprets CPU shares varies across JDKs; check the behavior and flags of the exact runtime.

## 6. Reading CPU Throttling

In cgroup v2, `cpu.stat` may provide fields such as:

- `usage_usec`: total CPU time consumed.
- `user_usec` and `system_usec`: CPU time in user mode and kernel mode.
- `nr_periods`: number of periods elapsed.
- `nr_throttled`: number of periods with throttling.
- `throttled_usec`: total throttled time as reported by the controller.

Example:

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Hypothetical output:

~~~text
usage_usec 98500000
user_usec 81200000
system_usec 17300000
nr_periods 12000
nr_throttled 3100
throttled_usec 184000000
~~~

If `nr_throttled` and `throttled_usec` rise rapidly while request latency increases, CPU quota may be constraining throughput. You must compare deltas over the same time window rather than looking only at cumulative totals since container startup.

## 7. How Does the JVM Detect Container CPUs?

HotSpot has a container awareness mechanism to read CPU and memory limits on Linux. Starting in JDK 10, container support is enabled by default in suitable HotSpot builds; certain JDK 8 builds backported container support, such as updates starting from 8u191. Cgroup v2 is supported in newer JDKs, starting from the JDK 15 line in upstream HotSpot; vendors may backport or change details.

Therefore, always record:

- JDK version and vendor/build.
- Whether cgroup v1 or v2 is used.
- Container-related JVM flags.
- Actual CPU quota and cpuset.
- The processor count reported by the JVM itself.

### 7.1. UseContainerSupport

HotSpot on Linux supports the flag:

~~~bash
-XX:+UseContainerSupport
~~~

This flag enables container resource detection on supported runtimes. In many modern JDKs, it is enabled by default. The opposite flag is:

~~~bash
-XX:-UseContainerSupport
~~~

When container support is disabled, the JVM may rely on host information instead of container limits for certain ergonomic calculations. You should not arbitrarily disable this flag in production containers.

### 7.2. availableProcessors()

An application can inspect the processor count the JVM currently detects:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("JVM available processors = " + processors);
~~~

This value is an integer and cannot directly represent a fractional quota like 1.5 CPUs. Rounding behavior and how quota is combined with cpuset depend on the JDK/implementation. For example, a quota of 1.5 CPUs may be converted by the JVM into a suitable integer processor count for ergonomics; do not infer the exact quota solely from this value.

`availableProcessors()` is also not a measure of CPU utilization. It tells you the number of processors the runtime considers available, not how busy the CPU is or whether the cgroup is being throttled.

### 7.3. ActiveProcessorCount

You can override the processor count the JVM uses for ergonomics with:

~~~bash
-XX:ActiveProcessorCount=2
~~~

This flag is useful when the platform grants a fractional quota or when you need to control the internal thread count of the JVM/framework. It changes how the JVM computes settings based on processor count; it does not grant extra CPU and does not change the cgroup quota.

If set too high, many GC/JIT/application workers may contend for CPU. If set too low, the application may underutilize its quota. Benchmark inside the exact target container.

## 8. Cgroup Memory Limits

CPU is not the only limit. Containers also have a memory controller to regulate memory accounted to the cgroup.

### 8.1. Cgroup v2

Common files:

| File | Meaning |
|---|---|
| `memory.max` | Hard memory limit; the value `max` indicates no limit at that level |
| `memory.current` | Memory currently accounted to the cgroup |
| `memory.high` | Threshold that triggers reclaim/throttling pressure before the hard limit if configured |
| `memory.events` | Event counters such as `high`, `max`, `oom`, `oom_kill` |
| `memory.swap.max` | Swap limit within the cgroup if supported by the controller |

Reading metrics:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

### 8.2. Cgroup v1

Common files:

- `memory.limit_in_bytes`: memory limit.
- `memory.usage_in_bytes`: current usage.
- `memory.failcnt`: number of times the limit was hit according to the controller.
- `memory.oom_control`: OOM controller status/information.

Some systems use a very large number as a sentinel for "unlimited." Do not interpret a large number in `memory.limit_in_bytes` as actual usable RAM.

### 8.3. Cgroup Memory Is Not Equal to Java Heap

A memory cgroup accounts for memory according to kernel accounting, which can include anonymous memory, page cache, and other memory types depending on kernel configuration. Java heap is only one part.

Total footprint can include:

- Java heap.
- Metaspace and compressed class space.
- Platform thread stacks.
- JIT code cache and compiler structures.
- GC/runtime native structures.
- Direct buffers and mapped buffers.
- JNI/FFM and native libraries.
- Shared libraries, file mappings, and page cache charged to the cgroup.

Therefore, if `memory.max` is 2 GiB, you should not set `-Xmx` to 2 GiB. You must leave headroom for native memory, thread stacks, GC, code cache, direct buffers, and workload fluctuations.

## 9. JVM Heap Sizing Based on Memory Limits

HotSpot can use the memory limit it perceives to compute the default heap size. Important flags include:

| Flag | Purpose |
|---|---|
| `-Xms` | Configured initial/minimum heap |
| `-Xmx` | Maximum heap limit |
| `-XX:MaxRAMPercentage` | Percentage of JVM-perceived RAM used to calculate max heap |
| `-XX:InitialRAMPercentage` | Percentage of RAM used to calculate initial heap |
| `-XX:MinRAMPercentage` | Sizing percentage for certain small-RAM configurations per HotSpot rules |
| `-XX:MaxMetaspaceSize` | Metaspace limit |
| `-XX:MaxDirectMemorySize` | Limit on direct buffer memory managed by the JDK |
| `-Xss` | Stack size for platform threads |

Example:

~~~bash
java -XX:MaxRAMPercentage=60 -jar app.jar
~~~

The `MaxRAMPercentage` flag affects max heap relative to the RAM perceived by the JVM. It does not cap total process memory at 60% of the container limit and does not guarantee RSS always stays below that percentage.

Default values of sizing flags depend on the JDK and VM type. Read the actual flags rather than relying on remembered defaults from a different Java release.

### 9.1. Building a Memory Budget

Suppose a container has `memory.max` of 2048 MiB. An illustrative budget:

| Group | Budget |
|---|---:|
| Java heap | 1200 MiB |
| Metaspace/class space | 160 MiB |
| Thread stacks | 120 MiB |
| Code cache and JIT | 100 MiB |
| GC/runtime native | 140 MiB |
| Direct/mapped/native buffers | 120 MiB |
| Native libraries and miscellaneous | 80 MiB |
| Headroom for spikes/kernel accounting | 128 MiB |
| **Total** | **2048 MiB** |

This is only an example. An actual budget must be based on RSS/cgroup measurements, workload, platform thread count, direct memory, collector, and native libraries.

### 9.2. Why Can an OOM Kill Happen Before a Java OutOfMemoryError?

If total cgroup memory accounting exceeds `memory.max`, the kernel may invoke the OOM killer and terminate a process in the cgroup. The JVM may have no opportunity to throw `OutOfMemoryError`, write a heap dump, or run shutdown hooks.

In Kubernetes, the container may be reported with status `OOMKilled`. In that case, inspect `memory.events`, pod/container `lastState`, restart count, and kernel/runtime logs.

## 10. PID and Thread Count Limits

On Linux, the cgroup `pids` controller limits the number of tasks in a cgroup. Task accounting typically counts threads as well, not only standalone processes.

In cgroup v2:

~~~bash
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
~~~

In cgroup v1, common files are `pids.max` and `pids.current` under the `pids` controller hierarchy.

If the JVM cannot create a platform thread, an error like this may occur:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Possible causes include:

- Hitting `pids.max` or a parent-level PID limit.
- User or OS process/thread limits.
- Insufficient native memory for stacks/structures.
- Too many threads created without terminating.
- Container memory limit set too low.

Increasing `-Xmx` does not solve a PID limit; in fact, a larger heap reduces headroom for stacks and native structures.

Virtual threads do not create a separate OS thread per virtual thread. However, carriers and other platform threads still consume native thread/PID quota. Millions of virtual threads also consume heap and object state, so they are not a free resource.

## 11. Verifying Which Limits the JVM Actually Sees

Do not infer container awareness merely from the fact that the application runs in Docker/Kubernetes. Inspect both cgroups and the JVM.

### 11.1. Inspecting via Flags and Diagnostic Commands

On the target JVM:

~~~bash
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

Look for:

- Whether `UseContainerSupport` is enabled.
- Whether `ActiveProcessorCount` is overridden.
- `MaxRAMPercentage`, `InitialRAMPercentage`, and `MaxRAM`.
- `Xms`/`Xmx` and GC selection.
- Container/CPU/memory information if provided by that JDK's `VM.info`.

`VM.info` contents and flag names depend on the JDK/vendor. Use `help` and flags from the target process itself.

### 11.2. Printing System Settings at Startup

Some JDKs support:

~~~bash
java -XshowSettings:system -version
~~~

The output may display container configuration such as CPU quota, CPU set, and memory limit. This checks the Java executable invoked in the command. For an already running application, you must verify the executable and flags of the target process.

### 11.3. Enabling Container Detection Logging

On JDKs supporting unified logging:

~~~bash
java -Xlog:os+container=trace -jar app.jar
~~~

Trace-level logs can show how HotSpot detects cgroups and reads quota, cpuset, and memory limit. It can generate substantial log volume; enable it only during the investigation window and verify whether the tag/level is supported on the exact JDK.

### 11.4. Comparing with Java APIs

Inside the application:

~~~java
Runtime runtime = Runtime.getRuntime();
System.out.println("availableProcessors="
        + runtime.availableProcessors());
System.out.println("heapMax="
        + runtime.maxMemory());
System.out.println("heapTotal="
        + runtime.totalMemory());
~~~

These figures show the processor count and heap reported by the JVM. They do not directly show `memory.current`, CPU throttling, or all native memory. Compare them against cgroup files and OS metrics.

## 12. Docker and Kubernetes: Request vs. Limit

### 12.1. Docker

Docker can configure CPU quota, CPU set, and memory limit when creating a container. Illustrative example:

~~~bash
docker run --cpus=1.5 --memory=2g my-java-app
~~~

`--cpus` is typically implemented via CFS quota/period; `--memory` sets the container memory limit. Actual configuration depends on Docker, cgroup version, and runtime.

You can inspect container configuration:

~~~bash
docker inspect orders-container
docker stats orders-container
~~~

`docker stats` provides a high-level view; to understand throttling and cgroup accounting, read the controller files directly in the appropriate namespace/hierarchy.

### 12.2. Kubernetes

In Kubernetes, `request` and `limit` have different meanings:

| Resource | Request | Limit |
|---|---|---|
| CPU | CPU amount used for scheduling and relative allocation | Hard CPU bandwidth limit usually implemented via quota |
| Memory | Memory amount used for scheduling | Hard memory limit enforced via cgroup; exceeding it can lead to OOM kill |

Condensed manifest example:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "1500m"
    memory: "2Gi"
~~~

A CPU request of `500m` does not mean the JVM can only use 0.5 CPU if the node has spare capacity and policy permits. A CPU limit of `1500m` corresponds to a quota of approximately 1.5 CPUs. A memory request is not a hard memory cap; the memory limit is the enforced cap.

A Pod with multiple containers can have per-container limits as well as pod/node-level constraints. Inspect the exact container running the JVM.

## 13. Interpreting Common Cases

| Symptom | Possible Cause | Evidence to Check |
|---|---|---|
| JVM reports `availableProcessors` higher than CPU quota | Container support disabled, JDK does not support current cgroup, PID in another namespace, or runtime detection failure | `VM.flags`, `VM.info`, `os+container` log, `cpu.max`, `cpuset` |
| Low CPU utilization but high latency | CPU quota throttling or tasks waiting | `cpu.stat` delta, queue wait, `throttled_usec` |
| Host has idle CPU but container is slow | Quota or cpuset constrains the container | `cpu.max`, `cpuset.cpus.effective`, `cpu.stat` |
| Heap has free space but container is `OOMKilled` | Native memory, direct buffers, stacks, page cache, or total cgroup usage exceeded limit | `memory.current`/`events`, NMT, RSS/PSS, `BufferPoolMXBean` |
| JVM picks `Xmx` too large | Container memory not detected or sizing percentage too high | `UseContainerSupport`, `MaxRAMPercentage`, `VM.flags` |
| Unable to create platform threads | `pids.max`, OS limits, native memory, or thread leak | `pids.current`/`max`, thread count, `ulimit`, NMT |
| Many virtual threads but low PID count | Virtual threads are mainly Java objects; carrier count is much smaller | Thread dump, JFR, heap metrics, carrier count |

These are investigative hypotheses. Do not draw conclusions from a single metric alone.

## 14. Diagnostic Workflow for a JVM in a Container

1. **Identify the container:** pod/container ID, node, PID namespace, and the exact JVM process.
2. **Record the JDK:** vendor, version, build, command line, and flags.
3. **Determine the cgroup version:** inspect `/proc/self/cgroup` and `mountinfo`.
4. **Read CPU constraints:** `cpu.max` or CFS quota/period, `cpuset`, `cpu.weight`/`shares`, and `cpu.stat`.
5. **Read memory constraints:** `memory.max`/`current`/`events` or v1 memory limit/usage/failcnt.
6. **Read PID constraints:** `pids.max`/`current` and thread count.
7. **Verify the JVM view:** `availableProcessors`, `VM.info`, `VM.flags`, and container logging.
8. **Compare heap with process/cgroup memory:** heap used/committed/max, RSS/PSS, NMT, and direct buffers.
9. **Correlate latency/throughput:** CPU throttling, GC pauses, queue depth, and thread behavior.
10. **Change one factor at a time:** CPU limit, heap percentage, thread pool, or native memory budget.
11. **Benchmark in a production-like container:** same cgroup version, quota, memory limit, and workload.
12. **Set up alerts:** CPU throttling, memory headroom, OOM events, PID usage, and JVM metrics.

You should not run benchmarks only on the host and extrapolate container performance. Quota, CPU placement, memory reclaim, and cgroup hierarchy can alter behavior significantly.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A container with 1.5 CPUs has 1.5 dedicated physical cores | It is an average CPU time quota, not dedicated physical cores |
| CPU quota and cpuset are the same thing | Quota limits CPU time; cpuset limits which CPUs may be used |
| CPU shares/weight is a hard cap | It is a relative distribution weight under contention |
| The host has free CPU so the container cannot be throttled | A container can still exhaust its quota even when the host has spare capacity |
| `availableProcessors()` reports CPU utilization | It reports the processor count perceived by the JVM, not current CPU usage |
| The JVM always detects container limits accurately | It depends on JDK, vendor, cgroup version, flags, and namespaces |
| `MaxRAMPercentage` limits total process memory | It is used to calculate max heap; native memory still needs headroom |
| Setting `-Xmx` equal to the memory limit is safe | Heap can consume nearly the entire budget and starve native/stack/GC memory |
| A heap dump explains every container OOM | A heap dump does not capture all native memory, page cache, or cgroup accounting |
| `memory.current` is only Java heap | It is kernel-level cgroup memory accounting, not just heap |
| `pids.max` counts only processes | The `pids` controller usually counts threads/tasks as well |
| Every virtual thread consumes one PID | Virtual threads do not have dedicated OS threads; carrier/platform threads consume native threads |
| Kubernetes `request` is the same as `limit` | Request serves scheduling/relative allocation; limit is the enforced cap |

## 16. Knowledge Check

1. What is a cgroup and how does it relate to JVM resources?
2. Distinguish between cgroup v1 and v2 from a controller/filesystem perspective.
3. Read `cpu.max` and calculate CPU quota from quota/period.
4. How does CPU quota differ from cpuset and CPU weight/share?
5. Why can a container be throttled even when the host still has idle CPU?
6. Starting from which JDK releases is HotSpot container awareness supported, and why must you check the vendor/build?
7. What can and cannot `availableProcessors()` tell you about a fractional quota?
8. What does `ActiveProcessorCount` change and what does it not change?
9. Distinguish `memory.max`, `memory.current`, `memory.high`, and `memory.events`.
10. Why must `-Xmx` leave headroom for native memory?
11. How does `pids.max` affect platform thread creation?
12. Design a workflow to verify that a JVM in Kubernetes accurately perceives CPU/memory limits.

## 17. Key Takeaways

Cgroups restrict resources for a group of processes in Linux. CPU quota limits CPU time per period; cpuset restricts permitted CPUs; CPU weight/share distributes CPU relatively under contention. The memory controller limits cgroup memory accounting, while the pids controller typically counts threads as well. HotSpot container awareness can adjust processor count and heap ergonomics, but it depends on JDK/vendor, cgroup version, flags, and namespaces. Verify using cgroup files, `VM.info`, `VM.flags`, `availableProcessors()`, and container logs. `-Xmx` only limits the heap; leave headroom for Metaspace, stacks, code cache, GC, direct buffers, and native libraries. When investigating OOMs or latency in containers, correlate CPU throttling, memory events, PID limits, heap metrics, and process/container memory within the same time window.
