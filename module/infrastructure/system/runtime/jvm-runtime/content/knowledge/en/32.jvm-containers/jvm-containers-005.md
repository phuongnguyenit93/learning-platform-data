# availableProcessors(), ActiveProcessorCount, and Background Thread Counts

In a container, the number of CPUs a Java application is allowed to use can differ from the physical CPU count or the CPU count seen by the host. The JVM needs an appropriate figure to select many internal configurations, such as GC worker count, compiler threads, and certain parallel pools. Libraries and frameworks also commonly use `Runtime.availableProcessors()` to select default parallelism.

If the JVM perceives more CPUs than the container's actual capacity, the application may create too many threads competing for the same quota, leading to CPU throttling, context switching, and elevated tail latency. If the JVM perceives fewer CPUs than the container is granted, GC, JIT, or worker pools may underutilize resources. You need to distinguish CPU quota, cpuset/CPU affinity, and the processor count reported by the JVM, then observe actual threads instead of inferring from a single flag.

This lesson belongs to the JVM in Containers chapter of the `RUNTIME_JVM_RUNTIME` module. The content guides you through reading CPU limits in cgroups, understanding `Runtime.availableProcessors()`, using `-XX:ActiveProcessorCount`, identifying JVM background thread groups, and designing experiments to compare configurations inside a container.

## Objectives

After this lesson, you will be able to:

- Distinguish CPU quota, CPU period, cpuset, affinity, and CPU shares/weight.
- Read CPU limits in cgroup v1 and cgroup v2.
- Explain `Runtime.getRuntime().availableProcessors()`.
- Understand the role and limitations of `-XX:ActiveProcessorCount`.
- Verify whether the JVM is container-aware.
- Observe background thread groups such as GC, JIT compiler, common `ForkJoinPool`, and framework pools.
- Distinguish available CPU count from existing thread count.
- Recognize CPU throttling and excessive threads in a container.
- Design benchmarks comparing processor count, throughput, latency, and thread count.
- Choose parallelism configurations suited for CPU-bound or I/O-bound workloads.

## 1. CPU in Containers Involves Multiple Concepts

No single number fully describes a container's CPU capacity. Two key mechanisms are often configured separately:

- CPU quota limits total CPU time a cgroup may consume within a period.
- CPU set limits which logical CPUs tasks in the cgroup are permitted to run on.

Additionally, CPU affinity can restrict allowed CPUs for a process or thread; CPU shares/weight determines relative priority when cgroups contend.

### 1.1. CPU Quota and Period

Quota is usually expressed as permitted CPU time within a period. For example, a quota of 150,000 microseconds in a period of 100,000 microseconds corresponds to an average capacity of 1.5 CPUs:

\[
\text{CPU capacity from quota} =
\frac{\text{quota}}{\text{period}}
\]

Quota does not mean the process is pinned to a fixed CPU. Threads can run across multiple permitted CPUs, yet total CPU time of the cgroup is limited by the quota in each period.

### 1.2. CPU Set

CPU set defines the list of logical CPUs on which tasks in the cgroup are permitted to run. Example:

~~~text
0-3,6
~~~

means logical CPUs 0, 1, 2, 3, and 6 are permitted under that configuration.

CPU set does not mean the container can use 100% of the time of all listed CPUs. If quota is smaller than the number of CPUs in cpuset, the cgroup can still be throttled by the quota.

### 1.3. CPU Affinity

Affinity is the set of CPUs allowed for a specific process or thread. It may be set by the OS, container runtime, `taskset`, or scheduler. A thread's affinity can be narrower than the cgroup's cpuset.

Therefore, during diagnosis, distinguish:

- Cgroup CPU set.
- Process/thread affinity.
- Cgroup quota and period.
- Processor count reported by the JVM.

### 1.4. CPU Shares and Weight

CPU shares in cgroup v1 or `cpu.weight` in cgroup v2 is a relative CPU distribution weight when cgroups compete. This is not a fixed hard quota and does not guarantee an absolute amount of CPU.

Do not interpret `cpu.weight=100` as 100% CPU or `cpu.shares=1024` as one CPU. The meaning is relative scheduler weight under contention.

## 2. Cgroup v1 and Cgroup v2

Container runtimes may use cgroup v1, v2, or a hybrid configuration. File names and paths differ.

### 2.1. Cgroup v1

Common CPU files:

| File | Meaning |
|---|---|
| `cpu.cfs_quota_us` | CPU quota in microseconds |
| `cpu.cfs_period_us` | Quota period in microseconds |
| `cpu.stat` | Usage and throttling statistics |
| `cpu.shares` | Relative weight under contention |
| `cpuset.cpus` | Permitted logical CPUs |
| `cpuset.effective_cpus` | Effective CPU set if provided by kernel/controller |

Negative quotas or special values may indicate unlimited depending on controller/kernel. Read system documentation and inspect actual data instead of assuming every value is positive.

### 2.2. Cgroup v2

Common files:

| File | Meaning |
|---|---|
| `cpu.max` | Quota and period |
| `cpu.stat` | Usage, throttled count, and throttled time |
| `cpu.weight` | Relative weight |
| `cpuset.cpus` | Configured CPU set |
| `cpuset.cpus.effective` | Effective CPU set actually in force |

Example `cpu.max`:

~~~text
150000 100000
~~~

The first value is quota and the second is period, in microseconds. This example permits an average of 1.5 CPUs per period. If the first field is `max`, quota is unlimited at that cgroup.

### 2.3. Finding a Process's Cgroup

On Linux, you can inspect:

~~~bash
cat /proc/self/cgroup
cat /proc/self/mountinfo
~~~

Inside a container, mount paths may differ from the host. Do not assume a fixed file always exists at `/sys/fs/cgroup/cpu.max` or `/sys/fs/cgroup/cpu/cpu.cfs_quota_us`. Determine the cgroup path and mount corresponding to the process.

### 2.4. Reading Quota and Throttling on Cgroup v2

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Example `cpu.stat` may contain:

~~~text
usage_usec 8123456
user_usec 6500000
system_usec 1623456
nr_periods 1200
nr_throttled 240
throttled_usec 900000
~~~

Field names and details depend on the kernel. `nr_throttled` shows the number of throttled periods; `throttled_usec` shows total throttled time per kernel accounting. This is useful evidence when CPU quota is limiting the process.

### 2.5. Reading Quota and Throttling on Cgroup v1

~~~bash
cat cpu.cfs_quota_us
cat cpu.cfs_period_us
cat cpu.stat
cat cpuset.cpus
~~~

For example, quota 200000 and period 100000 gives quota capacity equivalent to 2 CPUs. If quota is `-1` on a v1 controller, it typically means no hard quota is enforced at that level.

## 3. Runtime.availableProcessors()

Java provides:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("availableProcessors = " + processors);
~~~

This API returns the number of processors the JVM considers available to the application. On HotSpot with container awareness support, this number can be based on container CPU limits rather than host-wide CPU count.

### 3.1. This Is an Integer Reported by the JVM

CPU quota can be fractional such as 1.5 CPUs, whereas `availableProcessors()` returns an integer. How the JVM interprets quota and rounds can depend on JDK, vendor, kernel, and cgroup configuration.

Do not assume a 1.5 quota always makes the API return 1 or always return 2. Measure on the exact JDK/container being deployed.

### 3.2. The Value Can Change

Per the contract of `Runtime.availableProcessors()`, available processor count may change during a single JVM invocation. Applications needing to react to resource changes can re-read the value periodically instead of permanently caching a startup snapshot.

In many implementations, certain ergonomic decisions and thread pool sizings are calculated at initialization time. Having the API return a new value does not mean all existing pools or running GC worker counts automatically resize in the same way.

### 3.3. Not the Maximum Thread Count

`availableProcessors()` does not limit the number of threads an application is allowed to create. It is an input for the JVM and libraries to choose default parallelism. Applications can still create more threads, though they will compete for CPU and other resources.

### 3.4. Not the Physical CPU Count

The value may reflect logical CPUs, quota/cpuset, and how the JVM detects containers. It does not indicate socket count, physical cores, or full hyper-threading topology.

## 4. HotSpot Container Awareness

HotSpot has the capability to read certain container limits on Linux. Capabilities and defaults depend on JDK release, vendor, kernel, and cgroup mode.

### 4.1. UseContainerSupport

On modern supporting HotSpot builds, container support is typically enabled by default on Linux. You can check the flag:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Look for `UseContainerSupport`. On supporting runtimes, you can try:

~~~bash
-XX:+UseContainerSupport
~~~

or in a lab:

~~~bash
-XX:-UseContainerSupport
~~~

Do not assume the flag exists or shares the same default across every vendor/JDK. Verify using the exact production binary.

### 4.2. What Does Container Support Read?

Depending on version, HotSpot can read cgroup information such as:

- CPU quota/period.
- CPU set.
- Memory limits.
- CPU usage/throttling metrics.

Accurate reading depends on cgroup v1/v2, mount namespace, nested cgroups, kernel, and runtime. If the JVM fails to detect the hierarchy properly, CPU count and ergonomic settings may reflect the host or a different cgroup.

### 4.3. Verifying with JVM Diagnostics

On HotSpot Linux, you can use:

~~~bash
java -XshowSettings:system -version
~~~

Output may show the container provider and detected CPU/memory limits, depending on the JDK.

To view container detection logs:

~~~bash
java -Xlog:os+container=trace -version
~~~

Tags and log levels must be checked with:

~~~bash
java -Xlog:help
~~~

Do not keep trace logging enabled long-term in production unnecessarily, as log volume can be high and implementation-dependent.

### 4.4. When the JVM Detects Wrong Limits

Possible causes include:

- Older JDK not yet supporting the cgroup version in use.
- Container mount hierarchy differing from JVM assumptions.
- Nested cgroups or namespaces altering paths.
- Container runtime not setting quota/cpuset as expected.
- Flag disabling container support.
- Process running on the host or an environment lacking the corresponding cgroup controller.

Cross-check JVM diagnostics against actual cgroup files and container runtime configuration.

## 5. -XX:ActiveProcessorCount

HotSpot provides the option:

~~~bash
-XX:ActiveProcessorCount=2
~~~

This option instructs the JVM to use the specified processor count for CPU-related ergonomic calculations and sizing of certain internal pools. It is useful when you need to control the CPU count the JVM uses to compute configuration, or when container detection does not reflect operational intent.

### 5.1. What Does It Do?

- Changes the processor count the JVM uses across many ergonomic decisions.
- Affects the return value of `Runtime.availableProcessors()` on HotSpot builds supporting the flag.
- Can affect default GC and compiler worker counts.
- Can affect libraries/frameworks that read `availableProcessors()` to size pools.

Exact impact depends on the JDK, collector, and libraries. Do not assume every thread pool automatically has exactly N threads when setting N.

### 5.2. What Does It Not Do?

- Does not grant additional physical CPUs or CPU quota.
- Does not change `cpu.max`, quota/period, or cpuset.
- Does not pin threads to specific CPUs.
- Does not cap total threads the application can create.
- Does not guarantee higher throughput when increased.
- Does not automatically resize pools already created beforehand.

This is an override for the JVM's view of processor count, not a CPU reservation or affinity setting.

### 5.3. Use in Containers

Example:

~~~bash
java -XX:ActiveProcessorCount=2 -jar application.jar
~~~

If a container has a 2-CPU quota yet the JVM sees 8, overriding to 2 can help size pools more appropriately. If the container actually has only 1 CPU yet is overridden to 4, the JVM may spawn more workers than quota capacity and increase throttling.

### 5.4. Valid Values and Supportability

On supporting HotSpot builds, `ActiveProcessorCount` typically accepts a positive integer or `-1` to use the automatic value. Options and syntax can vary across JVM implementations or older JDKs. Check the flag on the exact runtime:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

If the flag is unrecognized, the JVM may refuse to start. Do not add flags to production before verifying on the exact JDK vendor/build.

### 5.5. Comparison with ForkJoinPool.common.parallelism

The common `ForkJoinPool` has its own system property:

~~~bash
-Djava.util.concurrent.ForkJoinPool.common.parallelism=4
~~~

This configures the parallelism of the common pool, distinct from `ActiveProcessorCount`. One flag adjusts the processor count the JVM uses for ergonomics; the property sets the target parallelism of the common pool.

If you only want to change the common pool, there is no need to alter the JVM-wide processor count. If you want JVM components and libraries to share a different processor view, `ActiveProcessorCount` has broader scope.

## 6. Background Threads in the JVM

A JVM process contains several distinct thread groups. Not all of them are application workers.

### 6.1. VM Background Threads

Examples of common groups:

- VM thread and service threads handling internal work.
- Reference Handler processing certain reference queues.
- Cleaner or cleanup-related threads per runtime.
- Signal Dispatcher on certain platforms.
- Threads managing JFR or runtime services.

Exact names and counts vary by JDK, collector, and enabled features.

### 6.2. Garbage Collector Threads

GC may use:

- Parallel worker threads for stop-the-world work.
- Concurrent worker threads running alongside application threads.
- Threads for refinement, marking, sweeping, or relocation depending on the collector.

With HotSpot, common flags to check include:

~~~text
ParallelGCThreads
ConcGCThreads
~~~

Names and roles depend on collector/JDK. G1, Parallel, ZGC, and Shenandoah do not necessarily share the same thread structure.

### 6.3. JIT Compiler Threads

HotSpot uses compiler threads to compile hot methods. The `CICompilerCount` flag can indicate or partially tune compiler thread configuration on supporting releases.

JIT needs CPU to compile code. When CPU quota is low, compilation can compete with application threads and GC. Do not assume increasing compiler threads always makes the application faster.

### 6.4. ForkJoinPool Common Pool

`ForkJoinPool.commonPool()` is a shared pool used in many Java APIs, such as certain parallel streams and `CompletableFuture` async operations when no custom executor is specified.

Default parallelism is typically based on `availableProcessors()`, with a minimum worker threshold per common pool rules. You can inspect:

~~~java
System.out.println(
        ForkJoinPool.getCommonPoolParallelism());
~~~

The common pool is not a dedicated executor for every task in an application. Some APIs allow supplying a custom executor.

### 6.5. Frameworks and Libraries

Many libraries read `availableProcessors()` at initialization to pick pool sizes:

- Netty event loop groups.
- HTTP clients.
- Database drivers and connection management.
- Framework schedulers.
- Parallel processing libraries.

Not every library uses the same formula. Some use their own system properties or explicit configuration. Inspect actual configuration rather than inferring thread counts solely from `availableProcessors()`.

### 6.6. Application Threads

The application itself creates:

- `ThreadPoolExecutor`.
- `ScheduledExecutorService`.
- Dedicated `ForkJoinPool`.
- Direct `Thread` instances.
- Virtual threads on supporting JDKs.

A `ThreadPoolExecutor` with explicitly configured `corePoolSize` and `maximumPoolSize` does not automatically change its worker count just because `availableProcessors()` changes. If code sizes a pool from `availableProcessors()`, the size is typically fixed at pool creation time.

## 7. CPU Count Does Not Equal Thread Count

CPU count and thread count answer two different questions:

- `availableProcessors()`: how many processors the JVM considers available.
- Thread count: how many threads currently exist in the JVM or OS process.

A container can have 2 available CPUs yet hundreds of threads. That is not necessarily wrong: many threads may be waiting on network, locks, or disk. However, too many concurrently runnable threads on a small quota can create contention.

### 7.1. CPU-Bound Workloads

CPU-bound tasks continuously perform computation. Parallel worker count should generally start near effective CPU capacity, then be benchmarked. More workers than quota do not create extra compute capacity; they can increase context switching and throttling.

### 7.2. I/O-Bound Workloads

I/O-bound tasks typically wait on network, databases, or files. More concurrent tasks than CPUs may be needed to keep CPUs busy while other tasks wait.

However, raising thread count is not the only way to increase concurrency. Consider:

- Connection pool limits.
- Remote service capacity.
- Queue depth.
- Backpressure.
- Stack/heap memory overhead.
- Timeouts and cancellation.

### 7.3. Virtual Threads

Virtual threads (JDK 21 and later in common production environments) allow spawning many concurrent tasks at lower cost than platform threads for suitable blocking workloads. They still run on carrier platform threads and still consume the container's bounded CPU.

Virtual threads do not turn a 2-CPU quota into hundreds of CPUs. For CPU-bound work, concurrent execution remains bounded by CPU capacity.

## 8. Measuring Thread Counts in the JVM

### 8.1. ThreadMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class ThreadCountProbe {
    public static void main(String[] args) {
        int processors = Runtime.getRuntime().availableProcessors();
        ThreadMXBean threads =
                ManagementFactory.getThreadMXBean();

        System.out.println("availableProcessors = " + processors);
        System.out.println("liveThreadCount = " + threads.getThreadCount());
        System.out.println("peakThreadCount = " + threads.getPeakThreadCount());
        System.out.println("daemonThreadCount = " + threads.getDaemonThreadCount());
    }
}
~~~

`ThreadMXBean` provides the thread counts managed by the JVM via API. Values are snapshots and may change immediately after reading.

### 8.2. Thread Dump

~~~bash
jcmd <pid> Thread.print
~~~

A thread dump helps observe:

- Thread names and states.
- Stack traces.
- Lock/monitor contention.
- Whether threads are running or waiting.
- Certain deadlock information.

Counting thread lines in a dump is only an estimate. Classify threads by name, stack, and owner instead of treating every thread as a CPU-hungry worker.

### 8.3. OS Thread Count on Linux

~~~bash
grep Threads /proc/<pid>/status
ps -o pid,nlwp,cmd -p <pid>
~~~

`NLWP` typically represents the number of lightweight processes/threads of the process. OS numbers can differ from what Java management APIs report, especially with virtual threads.

### 8.4. Virtual Threads and Platform Threads

`ThreadMXBean` and OS process thread count do not count virtual threads in the same way. Many virtual threads can be multiplexed onto a set of carrier platform threads. When investigating applications using virtual threads, use JFR, virtual-thread-aware thread dumps, and JDK-appropriate tooling to view both layers.

## 9. Testing Which CPUs the JVM Sees

### 9.1. Java Probe

~~~java
import java.util.concurrent.ForkJoinPool;

public final class CpuSizingProbe {
    public static void main(String[] args) {
        System.out.println("availableProcessors="
                + Runtime.getRuntime().availableProcessors());
        System.out.println("commonPoolParallelism="
                + ForkJoinPool.getCommonPoolParallelism());
        System.out.println("java.version="
                + System.getProperty("java.version"));
        System.out.println("java.vm.name="
                + System.getProperty("java.vm.name"));
        System.out.println("os.name="
                + System.getProperty("os.name"));
    }
}
~~~

Compile:

~~~bash
javac CpuSizingProbe.java
~~~

Run:

~~~bash
java CpuSizingProbe
~~~

### 9.2. Comparing Container Detection and Overrides

Run inside the same container:

~~~bash
java CpuSizingProbe
java -XX:ActiveProcessorCount=1 CpuSizingProbe
java -XX:ActiveProcessorCount=2 CpuSizingProbe
java -XX:ActiveProcessorCount=4 CpuSizingProbe
~~~

Record `availableProcessors` and `commonPoolParallelism` for each run. Do not run variants within a single JVM and expect `ActiveProcessorCount` to change; it is a startup option.

### 9.3. Checking Flags

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Look for the flags:

- `ActiveProcessorCount`.
- `UseContainerSupport`.
- `ParallelGCThreads`.
- `ConcGCThreads`.
- `CICompilerCount`.

Not every flag exists on every JDK or collector. Record the output from the exact runtime under test.

## 10. Reading CPU Count in a Container

A practical verification workflow:

1. Determine whether the process runs in cgroup v1 or v2.
2. Read CPU quota and period.
3. Read effective cpuset.
4. Read `cpu.stat` to check throttling.
5. Run the Java probe to get `availableProcessors()`.
6. Inspect HotSpot container logs or system settings.
7. Compare results with the orchestrator configuration.

### 10.1. Cgroup v2

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

### 10.2. Cgroup v1

~~~bash
cat cpu.cfs_quota_us
cat cpu.cfs_period_us
cat cpu.stat
cat cpuset.cpus
~~~

### 10.3. Viewing JVM Container Logs

~~~bash
java -Xlog:os+container=trace -XshowSettings:system -version
~~~

Depending on the JDK, you may see the cgroup provider, quota, period, cpuset, and limits detected by the JVM. If output is absent, check tags, flags, and JDK support before concluding container detection is broken.

## 11. Impact on GC Threads

GC worker count is typically chosen via ergonomics based on processor count, heap, collector, and runtime constraints.

### 11.1. Stop-the-World Workers

Some collectors use multiple parallel workers during pauses to scan/copy/compact. If worker count is too high relative to CPU quota, workers compete with each other and may get throttled.

If worker count is too low, pauses can lengthen because granted CPUs are not fully utilized.

### 11.2. Concurrent GC Workers

Concurrent marking or relocation requires CPU while application threads keep running. With a small quota, concurrent GC can compete directly with application work and stretch out cycles.

### 11.3. Checking Flags

~~~bash
jcmd <pid> VM.flags -all
~~~

Or at startup:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Observe `ParallelGCThreads` and `ConcGCThreads` if the collector/runtime provides these flags.

### 11.4. Do Not Mechanically Pin GC Threads to CPU Count

Setting `ParallelGCThreads` equal to `availableProcessors()` is not a universal optimization rule. The collector may use a different policy, concurrent workers have different needs, and CPU quota may be shared with sidecars.

Only tune after measuring pauses, GC CPU, throttling, throughput, and latency.

## 12. Impact on JIT Compiler Threads

JIT compiler threads compile hot methods into machine code. They consume CPU and can contend with application threads, especially during warm-up or when many methods become hot.

### 12.1. Signs of Compiler Contention

- CPU spikes during warm-up.
- Compilation queues grow or compilations complete slowly.
- Application latency rises while the workload warms up.
- High container CPU throttling.

### 12.2. Inspection

On HotSpot:

~~~bash
jcmd <pid> VM.flags -all
~~~

Check `CICompilerCount` if present. Compilation logs can be enabled in a lab:

~~~bash
java -Xlog:jit+compilation=debug -jar application.jar
~~~

Logging tags depend on the JDK; verify with `-Xlog:help`.

### 12.3. Trade-Offs

Lowering compiler threads can reduce short-term CPU contention but prolong compilation backlogs, leaving code running in the interpreter or lower compiled tiers. Raising compiler threads can speed warm-up while taking CPU from the application. Measure the entire transition from startup to steady state.

## 13. Impact on ForkJoinPool and Framework Pools

### 13.1. Common ForkJoinPool

Many Java APIs use the common pool when the caller does not specify a dedicated executor. Parallel streams and certain `CompletableFuture` async operations are common examples.

Inspect:

~~~java
System.out.println(
        ForkJoinPool.getCommonPoolParallelism());
~~~

The property can be set before the common pool is initialized:

~~~bash
java -Djava.util.concurrent.ForkJoinPool.common.parallelism=2 -jar application.jar
~~~

This property configures the common pool specifically. Read documentation for your JDK because the common pool has additional properties for thread factory, exception handler, and maximum size.

### 13.2. Application-Created Thread Pools

Example:

~~~java
int workers = Runtime.getRuntime().availableProcessors();
ExecutorService executor = Executors.newFixedThreadPool(workers);
~~~

Pool size is determined when this code executes. If `availableProcessors()` changes later, an already created fixed pool does not resize automatically.

With `ThreadPoolExecutor`, `corePoolSize` and `maximumPoolSize` can be managed explicitly if the application needs runtime adjustment. Resizing should be based on queue depth, latency, CPU quota, and workload.

### 13.3. Framework Pools May Use Custom Formulas

Some frameworks:

- Use `availableProcessors()` directly.
- Use a multiplier/fraction of CPU count.
- Have their own system properties.
- Have YAML/environment variable configuration.
- Create multiple pools for different purposes.

Record the actual configuration of each pool. Do not estimate total thread count by multiplying `availableProcessors()` by a constant.

## 14. CPU-Bound vs. I/O-Bound: Choosing Different Pools

### 14.1. CPU-Bound

For primarily compute-intensive tasks, runnable worker count typically starts near effective CPU count. If the pool is much larger than the quota, many threads contend for CPU without increasing processing capacity.

### 14.2. I/O-Bound

For tasks waiting on network/databases, concurrency can exceed CPU count because tasks spend most of their time blocked. However, connection pool limits, remote service capacity, memory, and queues must be accounted for.

### 14.3. Queues and Backpressure

When increasing worker count while upstream sends faster than downstream processes, queues can grow unbounded. Configure:

- Queue capacity.
- Request timeouts.
- Rejection/backpressure policies.
- Per-dependency concurrency limits.
- Cancellation when clients disconnect.

Raising thread counts does not fix a database or remote service bottleneck.

## 15. Lab: Comparing Processor Count and Common Pool

### 15.1. Probe Source Code

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.ForkJoinPool;

public final class RuntimeSizingLab {
    public static void main(String[] args) {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        System.out.println("availableProcessors="
                + Runtime.getRuntime().availableProcessors());
        System.out.println("commonPoolParallelism="
                + ForkJoinPool.getCommonPoolParallelism());
        System.out.println("liveThreads=" + bean.getThreadCount());
        System.out.println("peakThreads=" + bean.getPeakThreadCount());
        System.out.println("daemonThreads=" + bean.getDaemonThreadCount());
        System.out.println("java.version="
                + System.getProperty("java.version"));
        System.out.println("vm.name="
                + System.getProperty("java.vm.name"));
    }
}
~~~

### 15.2. Compile

~~~bash
javac RuntimeSizingLab.java
~~~

### 15.3. Run Variants

~~~bash
java RuntimeSizingLab
java -XX:ActiveProcessorCount=1 RuntimeSizingLab
java -XX:ActiveProcessorCount=2 RuntimeSizingLab
java -XX:ActiveProcessorCount=4 RuntimeSizingLab
java -Djava.util.concurrent.ForkJoinPool.common.parallelism=2 RuntimeSizingLab
~~~

Run each variant in a fresh process. The common pool may be initialized lazily; to measure actual worker threads, submit a task and wait for it to run rather than only reading target parallelism.

### 15.4. Observing Thread Count After Triggering the Common Pool

~~~java
ForkJoinPool.commonPool().submit(() -> {
    System.out.println("worker=" + Thread.currentThread().getName());
}).join();
~~~

Measure `ThreadMXBean` before and after the task. The common pool can spawn workers on demand; parallelism does not equate to the number of threads alive at all times.

### 15.5. Recording Results

| Variant | CPU quota | cpuset | ActiveProcessorCount | availableProcessors | common parallelism | JVM threads |
|---|---:|---|---:|---:|---:|---:|
| A | | | auto | | | |
| B | | | 1 | | | |
| C | | | 2 | | | |
| D | | | 4 | | | |

Fill in actual measurements. Record JDK vendor/build and cgroup version so results are reproducible.

## 16. Lab: Measuring CPU Throttling and Throughput

A probe only shows how many CPUs the JVM perceives. To know whether a configuration fits, measure a workload.

### 16.1. Experiment Design

Run the same CPU-bound task inside a container with configurations:

- CPU quota 1.
- CPU quota 2.
- CPU quota 4.
- At each quota, test auto-detection and one or more `ActiveProcessorCount` values.

Hold constant:

- JDK vendor/version/build.
- Image and application build.
- Memory limit and heap flags.
- Workload, inputs, and run duration.
- Iteration count.
- Host type or node class.

### 16.2. Metrics to Record

- `availableProcessors()`.
- JVM and OS thread counts.
- Throughput.
- p50/p95/p99 latency.
- Process CPU usage.
- Cgroup `usage_usec`.
- `nr_throttled` and `throttled_usec`.
- GC pauses/CPU.
- JIT compilation activity during warm-up.

### 16.3. Interpretation

If throughput fails to climb while throttling and thread count rise when `ActiveProcessorCount` exceeds quota, the JVM or libraries may be creating excessive parallelism.

If throughput is low and CPU quota is underutilized, check pool sizing, blocking, queues, dependency latency, and CPU affinity.

If startup is fast yet warm-up is slow, inspect compiler thread contention and compilation logs.

### 16.4. Do Not Rely on a Single Run

Repeat multiple runs using the same warm-up and measurement windows. Compare medians and percentiles; keep raw results. CPU scheduling and host contention can introduce significant variance.

## 17. Diagnostic Scenarios

### 17.1. JVM Reports 8 CPUs while Container Quota Is 2

Check:

- Does the JDK support container awareness?
- Is `UseContainerSupport` enabled?
- Is the JVM reading the right cgroup hierarchy?
- Is `ActiveProcessorCount` overridden?
- Which nested cgroup is the process in?

If detection cannot be fixed immediately, consider setting `ActiveProcessorCount` to the verified value. Then benchmark GC/JIT/pool behavior.

### 17.2. availableProcessors Is 2 yet There Are 100 Threads

Not necessarily an error. Classify:

- GC/compiler/VM threads.
- Common pool.
- Framework pools.
- Blocking I/O workers.
- Scheduler/timer threads.
- Application platform threads.

Inspect thread states, queue depth, CPU usage, and stack traces. If many `RUNNABLE` threads contend for CPU, lowering concurrency or adding backpressure can help.

### 17.3. High CPU Throttling Despite Low Thread Count

The cause can be a few CPU-bound threads exhausting the quota. Check:

- CPU usage and throttling per cgroup.
- Hot methods via JFR.
- Concurrent GC CPU.
- Compiler activity.
- Native code or JNI.

A low thread count does not guarantee low CPU usage.

### 17.4. GC Pauses Increase After Lowering ActiveProcessorCount

The collector may have fewer workers, lengthening some STW phases. However, lowering processor count can also reduce contention/throttling. Compare pauses, total GC CPU, application throughput, and p95 latency.

### 17.5. Common Pool Smaller Than Expected

Check:

- `availableProcessors()`.
- `ForkJoinPool.getCommonPoolParallelism()`.
- `java.util.concurrent.ForkJoinPool.common.parallelism`.
- Whether the common pool was initialized before the property was set.
- Whether the framework uses its own executor.

### 17.6. Increased Quota Yet JVM Still Reports the Same CPU Count

Inspect cgroup path, cpuset, JDK container detection, and whether the JVM is using an `ActiveProcessorCount` override. If quota increased while cpuset still has only one CPU, cpuset may remain the effective constraint.

## 18. Production Sizing Workflow

1. Record JDK vendor/version/build and container runtime.
2. Read quota, period, cpuset, and CPU affinity.
3. Confirm JVM container support and `availableProcessors()`.
4. Record `ActiveProcessorCount` and relevant JVM flags.
5. Inspect GC, compiler, common pool, and framework thread counts.
6. Classify workload as CPU-bound or I/O-bound.
7. Measure CPU throttling, throughput, latency, and queue depth.
8. Test changing one variable at a time.
9. Repeat in a production-like environment.
10. Document final values and rationale.

Do not copy a fixed `ActiveProcessorCount` from another cluster if quota, cpuset, JDK, or workload differ.

## 19. Common Errors and Misconceptions

1. **"availableProcessors is the host's physical CPU count."** False. It is the number of processors the JVM considers available.
2. **"A CPU quota of 2 means the process runs only on two fixed cores."** False. Quota limits CPU time; cpuset/affinity limits which logical CPUs are allowed.
3. **"A cpuset with four CPUs means the container gets four CPUs worth of time continuously."** False. Quota can still be lower.
4. **"cpu.weight is a hard limit."** False. It is a relative weight under contention.
5. **"availableProcessors always equals the quota."** False. The API returns an integer; detection/rounding depends on the runtime.
6. **"ActiveProcessorCount grants additional CPU."** False. It only changes the processor count the JVM uses for sizing.
7. **"ActiveProcessorCount caps all threads."** False. The application can still create more threads.
8. **"Setting ActiveProcessorCount=N gives every pool N threads."** False. Each pool has its own policy and may spawn workers lazily.
9. **"Thread count equal to CPU count is optimal."** False. I/O-bound workloads have different concurrency needs than CPU-bound ones.
10. **"More threads always increase throughput."** False. They can increase contention, throttling, and memory overhead.
11. **"Reducing GC threads always reduces latency."** False. Pauses can lengthen even as contention drops.
12. **"ForkJoinPool common parallelism equals ActiveProcessorCount."** False. The common pool has its own default formula and system property.
13. **"When availableProcessors changes, existing pools resize automatically."** False. Pools generally retain their creation-time configuration unless custom resize logic exists.
14. **"ThreadMXBean counts all virtual threads like OS threads."** False. Virtual threads and platform threads have different observability models.
15. **"Seeing no container logs means the JVM lacks container support."** Insufficient. Check tags, log level, JDK, and runtime configuration.

## 20. CPU and Thread Sizing Report Template

~~~text
Environment:
  JDK vendor/version/build:
  Container runtime:
  Cgroup version:
  CPU quota / period:
  CPU set effective:
  CPU affinity:
  CPU shares/weight:

JVM:
  UseContainerSupport:
  ActiveProcessorCount:
  Runtime.availableProcessors:
  ParallelGCThreads:
  ConcGCThreads:
  CICompilerCount:
  CommonPoolParallelism:

Threads:
  JVM live/peak:
  OS process threads:
  GC threads:
  Compiler threads:
  Framework/application pools:
  Runnable / blocked / waiting:

Workload:
  CPU-bound or I/O-bound:
  Throughput:
  p50/p95/p99 latency:
  CPU usage:
  nr_throttled:
  throttled_usec:

Decision:
  Chosen processor count:
  Chosen pool sizes:
  Evidence:
  Tradeoffs:
  Follow-up:
~~~

Specify units, timestamps, JDK build, and cgroup path. If a flag does not exist or a metric is unavailable, write `N/A`.

## 21. Completion Checklist

- Identified cgroup v1/v2.
- Read CPU quota/period and effective cpuset.
- Distinguished quota, affinity, and shares/weight.
- Read CPU throttling counters.
- Ran Java probe for `availableProcessors()`.
- Verified `UseContainerSupport` and container logs.
- Tested `ActiveProcessorCount` on the exact JDK.
- Distinguished `ActiveProcessorCount` from common pool property.
- Observed JVM thread count and OS thread count.
- Classified GC, JIT, VM, and application threads.
- Inspected thread dumps during contention.
- Distinguished CPU-bound and I/O-bound pool sizing.
- Measured throughput, latency, and throttling.
- Repeated benchmarks with the same workload.
- Documented configuration limits and trade-offs.

## Conclusion

`availableProcessors()` reflects the processor count the JVM considers available; inside a container, this depends on cgroups, cpuset, affinity, JDK, and container awareness. CPU quota limits total CPU time, cpuset restricts permitted logical CPUs, and shares/weight adjusts relative priority under contention. These concepts are not interchangeable.

`-XX:ActiveProcessorCount` adjusts the processor count HotSpot uses in ergonomic decisions and certain pool sizings. It does not grant extra CPU, does not change quota, and does not limit all threads. Processor count affects GC/JIT and libraries relying on `availableProcessors()`, yet each pool has its own policy. Verify using JVM flags, container logs, `ThreadMXBean`, thread dumps, and cgroup counters; then benchmark throughput, latency, and throttling with a real workload. A sound configuration aligns with CPU capacity, work type, and the resource limits of the actual running container.
