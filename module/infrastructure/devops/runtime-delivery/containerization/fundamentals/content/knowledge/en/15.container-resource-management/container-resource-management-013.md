# JVM Container Limit Awareness and Reserving Memory Outside the Java Heap

A Java Virtual Machine (JVM) running inside a container must plan memory based on the limits the kernel enforces on the container, rather than looking solely at the host machine's total RAM. On Linux, these limits are typically expressed via cgroups. Container-aware JVM versions can read CPU and memory limits from cgroups to adjust default heap sizing, the processor count the runtime reports to the application, and other ergonomic decisions.

However, a container's memory limit applies to total usage charged by the kernel to the cgroup, not just the Java heap. Beyond heap, the JVM also needs metaspace, code cache, thread stacks, direct buffers, garbage collector data structures, native library memory, and memory-mapped file regions. If Xmx is set close to the memory limit, the process can be terminated by the kernel OOM killer even before the heap fills up. Therefore, you must reserve budget for off-heap memory, measure real usage, and verify how the JVM detects cgroups on your exact JDK version.

In the chapter **Resource Limits and Reading cgroups Behavior**, learners study how the kernel allocates resources to containers and how to observe effective limits. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle.

## 1. How Does the JVM See Container Resources?

Linux containers typically run inside dedicated cgroups. Cgroups allow the kernel to track and limit resource usage for a group of processes. For memory, limits can be set in the memory controller; for CPU, cgroups can restrict CPU time, contention weight, or the allowed CPU set.

Previously, some JVMs relied solely on host-level system information such as total RAM and logical CPU count. Inside containers, this could lead to poor decisions: the JVM assumed the machine had tens of gigabytes of RAM when the container was only given a few gigabytes, or assumed it had more CPUs than its quota permitted.

Modern OpenJDK builds include Linux container awareness. Depending on JDK version, vendor, kernel, and cgroup version, the JVM can read:

- Cgroup memory limits to compute the amount of RAM the JVM treats as available.
- CPU quota and period to estimate available CPUs.
- Cpuset to determine the set of logical CPUs the process is allowed to run on.
- Other system details used for runtime default selection.

On supported versions, container support is typically enabled by default. Some older JDK builds or customized distributions may behave differently. Verify the exact Java build running inside the image rather than inferring solely from the Java version listed in project source code.

### 1.1. Cgroup v1 and Cgroup v2

Linux has two common cgroup hierarchy generations:

- **Cgroup v1:** controllers such as memory, cpu, and cpuset can be mounted on separate hierarchies.
- **Cgroup v2:** uses a unified hierarchy, with control and statistics files per controller.

Memory files commonly inspected:

| Cgroup | Limit File | Usage or Event Files |
|---|---|---|
| v2 | memory.max | memory.current, memory.events |
| v1 | memory.limit_in_bytes | memory.usage_in_bytes, memory.failcnt |

Actual paths depend on cgroup mounts, cgroup namespaces, systemd, and the runtime. A container may see only part of the hierarchy. Do not assume the path is always /sys/fs/cgroup/memory or /sys/fs/cgroup across every system.

### 1.2. JVM Container Support and JDK Versions

Cgroup detection capabilities depend on JDK version and build. Modern JDKs have significantly improved container detection and cgroup v2 support. Some older Java 8 builds use different mechanisms or flag names compared to newer JDKs.

When upgrading or changing base images, check:

- Actual Java version and JDK vendor.
- Whether the JVM enables container support.
- Cgroup version on the host.
- Whether the JVM reads the memory limit and CPU quota correctly.
- Whether ergonomic options are overridden by Xmx, MaxRAM, or ActiveProcessorCount.

Do not copy JVM flags from an outdated guide without verifying those flags are still supported in the running JDK build.

## 2. Container Memory Limit Is Not Java Heap Limit

A container's memory limit is a kernel/cgroup-level limit. The JVM heap is only one component of total memory usage. A Java application also consumes memory across many other regions:

| Memory Region | Contents |
|---|---|
| Java heap | Java objects allocated and managed by the garbage collector |
| Metaspace | Class metadata, method metadata, and related JVM structures |
| Code cache | Machine code compiled by the JIT compiler |
| Thread stacks | Per-thread stacks |
| Direct buffers | Off-heap memory used by NIO and networking libraries |
| GC native memory | Heap management structures, remembered sets, mark bitmaps, and collector data |
| JNI/native libraries | Memory allocated by native libraries or JNI code |
| Memory-mapped files | File regions mapped into the process address space |
| JVM internal | Runtime structures, symbols, compilers, class loaders, and other internal data |

The kernel can charge multiple types of resident pages, caches, and native regions toward cgroup usage. Accounting details depend on the kernel and controller. Thus, you cannot take the heap used metric from JMX and treat it as the total RAM consumed by the container.

### 2.1. Heap Used, Heap Committed, and Heap Max

Distinguish three heap values:

- **Used:** the amount of heap currently holding allocated objects.
- **Committed:** the amount of heap the JVM has committed for use without immediately requesting more from the OS.
- **Max:** the maximum heap size to which the JVM is allowed to expand.

Heap committed can exceed heap used. Heap max is typically determined by Xmx or ergonomic sizing. Even when heap used is low, the JVM may retain committed regions; total resident memory of the process also depends on native allocations and other regions.

### 2.2. Why Is Setting Xmx Equal to Memory Limit Dangerous?

Suppose a container has a 1 GiB memory limit and the JVM is launched with:

~~~bash
java -Xmx1g -jar app.jar
~~~

The JVM can consume nearly 1 GiB for heap alone. When combined with metaspace, thread stacks, direct buffers, code cache, GC metadata, native libraries, and auxiliary processes in the same cgroup, total memory usage can exceed 1 GiB. The kernel can trigger an OOM kill before the heap ever hits Xmx.

When the kernel sends SIGKILL, the JVM has no chance to throw a normal OutOfMemoryError or write a heap dump. Consequently, logs may not contain any Java heap space error even though the container stopped due to memory exhaustion.

## 3. How the JVM Sizes Heap from Container Limits

The JVM can use available memory information to select initial and maximum heap sizes via ergonomic defaults. Operators can tune this using options:

- Xms: initial or minimum committed heap size.
- Xmx: maximum heap size.
- MaxRAMPercentage: percentage of JVM-detected RAM used as the maximum heap limit when no Xmx overrides it.
- InitialRAMPercentage: percentage used to compute initial heap under ergonomic sizing.
- MinRAMPercentage: percentage governing maximum heap in low-RAM scenarios per JVM rules.
- MaxRAM: RAM ceiling used by the JVM as the basis for ergonomic calculations.

Percentage flags are supported on many modern JDKs; defaults and exact rules can vary by version, architecture, and JVM implementation. Verify active flags via PrintFlagsFinal or vendor documentation.

### 3.1. MaxRAMPercentage

Example:

~~~bash
java -XX:MaxRAMPercentage=60.0 -jar app.jar
~~~

If the JVM detects a 1 GiB memory limit and no other flag overrides it, MaxRAMPercentage=60.0 targets a max heap equal to 60% of the RAM detected by the JVM for ergonomic sizing. The remainder must accommodate non-heap/native memory and headroom.

No single percentage is optimal for all applications. Applications using heavy direct buffers or many threads may need a lower heap percentage. Applications creating many Java objects with minimal native memory may need a higher heap percentage after measuring.

### 3.2. Xmx and MaxRAMPercentage

If Xmx is explicitly specified, it generally determines max heap instead of the MaxRAMPercentage calculation. Configuring both can therefore cause confusion. When sizing proportionally to container limits, it is usually best to use MaxRAMPercentage without a fixed Xmx, unless an operational reason dictates otherwise.

If the application requires a fixed Xmx, calculate it from the total budget and re-check whenever the memory limit changes. An Xmx suited for a 4 GiB container may be unsafe when the same image runs in a 1 GiB container.

### 3.3. MaxRAM Is Not a Cgroup Limit

MaxRAM tells the JVM the upper RAM bound to use in ergonomic calculations. It does not impose a memory limit on the container and does not replace Docker memory limits or cgroup configuration.

If the cgroup has no memory limit, the JVM may fall back on host memory or MaxRAM depending on version and settings. Do not use MaxRAM as a substitute for setting runtime resource limits.

## 4. Reserving Budget for Memory Outside the Java Heap

When designing a Java container, plan total memory as a budget:

~~~text
Container memory limit
  = Java heap
  + Metaspace
  + Code cache
  + Thread stacks
  + Direct buffers
  + GC/JVM native memory
  + JNI and native libraries
  + Memory-mapped pages and cgroup-accounted cache
  + Headroom
~~~

This is a planning model, not an exact accounting formula. Certain regions may be shared or accounted differently by the kernel; reserved virtual address space also does not mean all of it has become resident memory.

### 4.1. Example 1 GiB Container Budget

Suppose a service runs in a container with a 1 GiB limit. A starting configuration might allocate about 50% to heap and keep the remainder for other regions:

| Component | Illustrative Budget |
|---|---:|
| Java heap max | 512 MiB |
| Direct memory cap | 128 MiB |
| Metaspace cap | 128 MiB |
| Thread stacks, code cache, GC, JNI/native, and other regions | 160 MiB |
| Headroom for fluctuations, page cache, and system activity | 96 MiB |
| Total | 1,024 MiB |

These numbers only illustrate budget breakdown. Not every component hits its cap simultaneously; some regions may require more. If an application has hundreds of threads, heavy direct buffers, or large native libraries, re-measure and adjust.

Do not add reserved sizes of code cache or thread stacks as if they were fully resident. Conversely, do not ignore native pages that actually become allocated and charged to the cgroup.

## 5. Non-Heap Regions and How to Bound Them

### 5.1. Metaspace

Metaspace stores class metadata in native memory. Applications with many classes, dynamic class loaders, proxies, frameworks, or hot reloading can consume substantial metaspace.

You can set a cap:

~~~bash
-XX:MaxMetaspaceSize=128m
~~~

Too low a limit can trigger OutOfMemoryError: Metaspace even with plenty of Java heap free. Observe metaspace used/committed and class loader lifecycles before setting a cap.

### 5.2. Direct Buffers

NIO and many networking libraries can allocate direct ByteBuffers outside the Java heap. These buffers help reduce copying during I/O, yet still consume native memory and count against the container budget.

You can cap total JVM-managed direct buffer capacity with:

~~~bash
-XX:MaxDirectMemorySize=128m
~~~

This limit does not cover all native allocations. A JNI library or native networking stack may allocate outside the JVM's direct buffer mechanism. If the cap is too low, the application may hit OutOfMemoryError: Direct buffer memory even when heap has space.

### 5.3. Thread Stacks

Each Java thread normally has its own stack. Stack size is tuned with Xss:

~~~bash
-Xss512k
~~~

Lowering Xss can shrink stack budget when an application has many threads, yet too small a stack can trigger StackOverflowError in deep call chains or stack-heavy frameworks. Stacks are reserved and committed depending on the JVM/OS; do not multiply Xss by thread count and treat it as exact resident memory.

Optimizing thread count is often just as important as lowering Xss. Unbounded thread pools increase stack memory, native thread metadata, and scheduler pressure.

### 5.4. Code Cache

The JIT compiler stores compiled machine code in the code cache. The JVM may reserve an address range for code cache and commit as needed. It can be tuned via ReservedCodeCacheSize, though setting it too low can prevent further JIT compilation or hurt performance.

Tune code cache only when you have measurements and understand compiler behavior. Do not treat reserved capacity as actual RSS.

### 5.5. GC and JVM Internals

The garbage collector requires native structures to track heap regions, marking, remembered sets, card tables, region metadata, and other internal state. Usage depends on collector, heap size, CPU count, and workload characteristics.

G1, ZGC, Shenandoah, and other collectors have different memory profiles. Switching collectors can alter both heap layout and native overhead. When choosing a collector for small containers, benchmark under the exact memory limit rather than relying solely on heap size.

### 5.6. JNI and Native Libraries

Native libraries can allocate via malloc or custom allocators, spawn native threads, map files, or hold caches off-heap. These allocations do not necessarily show up in Java heap metrics or standard heap dumps.

If RSS/cgroup memory is much higher than heap plus known JVM regions, check JNI, native libraries, allocators, memory-mapped files, and thread counts. Do not immediately conclude it is a Java heap memory leak.

## 6. Configuring a Java Container with Docker

Example running an application with a 1 GiB memory limit and percentage-based heap sizing:

~~~bash
docker run -d \
  --name orders-api \
  --memory=1g \
  -e JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=50.0 -XX:MaxDirectMemorySize=128m -XX:MaxMetaspaceSize=128m" \
  example/orders-api:1.0
~~~

JAVA_TOOL_OPTIONS is read by the JVM at startup, passing options without needing to modify the image's command. The example values are a starting point to illustrate budgeting; tune them to your real workload and JDK.

If the image already defines JAVA_TOOL_OPTIONS, check how variables are merged or overridden in the deployment environment. Avoid accidentally overwriting essential flags such as truststores, timezones, or other runtime settings.

### 6.1. Configuring in Docker Compose

~~~yaml
services:
  app:
    image: example/orders-api:1.0
    mem_limit: 1g
    environment:
      JAVA_TOOL_OPTIONS: >-
        -XX:MaxRAMPercentage=50.0
        -XX:MaxDirectMemorySize=128m
        -XX:MaxMetaspaceSize=128m
    restart: unless-stopped
~~~

mem_limit sets the service's memory limit as supported by Compose/runtime. Inspect the rendered configuration and actual limits inside the container. When using an orchestrator or deploying Compose via Swarm, resource limit declarations may differ.

### 6.2. Setting a Fixed Heap When Needed

If operations require a fixed Xmx, use:

~~~yaml
services:
  app:
    image: example/orders-api:1.0
    mem_limit: 1g
    environment:
      JAVA_TOOL_OPTIONS: >-
        -Xms256m
        -Xmx512m
        -XX:MaxDirectMemorySize=128m
        -XX:MaxMetaspaceSize=128m
~~~

An Xmx of 512 MiB does not guarantee the remainder is enough. Measure stacks, code cache, GC, JNI, memory-mapped pages, and headroom. Re-evaluate the budget whenever thread counts increase or the collector changes.

## 7. JVM Awareness of Container CPU

Container support is not limited to memory. The JVM can also inspect CPU quota and cpuset to decide the available processor count. This affects:

- Runtime.availableProcessors().
- Default sizes of several thread pools.
- Garbage collector worker counts.
- JIT compiler parallelism and runtime tasks.
- Libraries that auto-configure concurrency based on processor count.

If a container is constrained by cpuset-cpus or CPU quota, modern JVMs can adjust the processor count reported to the application. However, quota rounding and cgroup detection depend on JDK version.

### 7.1. ActiveProcessorCount

You can force the JVM to use a specific processor count via:

~~~bash
-XX:ActiveProcessorCount=2
~~~

This option is useful when tuning the CPU count the JVM uses for ergonomic decisions. It does not create a CPU quota, does not pin threads to specific CPUs, and does not replace cgroup CPU limits. The kernel still enforces the quota/cpuset configured on the container.

Do not set ActiveProcessorCount higher than real CPU capacity merely to enlarge thread pools. Doing so can cause the JVM to spawn too many workers and increase CPU contention.

### 7.2. Checking Processor Count in Java

A simple snippet:

~~~java
public class CpuInfo {
    public static void main(String[] args) {
        System.out.println(
            "Available processors: " +
            Runtime.getRuntime().availableProcessors()
        );
    }
}
~~~

Run inside the exact container to see how many processors the JVM reports to the application. Compare the output against the cpuset and CPU quota enforced by the runtime.

## 8. Verifying Which Memory Limit the JVM Detects

Do not rely only on configuration files. Inspect from the running JVM and the container's cgroup.

### 8.1. Viewing JVM System Information

On supporting JDKs:

~~~bash
java -XshowSettings:system -version
~~~

Output can display the container provider, memory limit, CPU quota, or available processor count. Exact entries depend on JDK version and platform.

### 8.2. Viewing JVM Flags

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseContainerSupport|MaxRAM|InitialRAMPercentage|MaxRAMPercentage|MaxHeapSize|ActiveProcessorCount'
~~~

This command shows final values of selected flags. Inspect both default/command-line status in the output. Some flags do not exist or have different names in older Java versions.

For a running process, use jcmd:

~~~bash
jcmd 1 VM.flags
jcmd 1 VM.info
~~~

PID 1 is only correct if the JVM is PID 1 inside the container. If the app runs under a supervisor or shell wrapper, locate the actual JVM PID first.

### 8.3. Checking Cgroup Memory Directly

On cgroup v2, inside the container you can view:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

memory.max displays the maximum limit; max indicates no hard limit at that cgroup. memory.current is current kernel-accounted usage. memory.events contains counters such as high, max, oom, and oom_kill depending on the kernel.

On cgroup v1, common files:

~~~bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
~~~

Paths can vary by mount layout and cgroup namespace. If files are missing inside the container, inspect from the host by locating the corresponding cgroup path.

### 8.4. Checking Limits via Docker

View the container's memory configuration:

~~~bash
docker inspect -f 'memory={{.HostConfig.Memory}} memorySwap={{.HostConfig.MemorySwap}}' orders-api
~~~

A Memory value of 0 usually means no memory limit was set in container config; that does not mean the host has no limits from a parent cgroup or orchestrator. Cross-check against effective cgroup files.

Docker stats:

~~~bash
docker stats orders-api
~~~

docker stats gives an operational view of memory usage and displayed container limits. Cache calculations and presentation can differ from JVM metrics. Use it together with cgroup files and JVM metrics rather than treating any single metric as the sole source of truth.

## 9. Measuring Heap and Native Memory in the JVM

### 9.1. Heap Metrics

JMX MemoryMXBean and garbage collector metrics show heap used, committed, and max. You can use JConsole, VisualVM, JMX exporters, or runtime monitoring tools to collect them.

Heap dumps help analyze retained Java objects. They do not describe all native allocations and do not replace measuring RSS/cgroup memory.

### 9.2. Native Memory Tracking

HotSpot includes Native Memory Tracking (NMT) to track several internal native allocation categories of the JVM. Enable at JVM startup:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Then query:

~~~bash
jcmd 1 VM.native_memory summary
~~~

You can use detail instead of summary for deeper information, though detail and overhead are higher. NMT incurs memory and CPU overhead; enable only the level needed for diagnostics.

NMT does not track every allocation made by third-party native libraries or every kernel-accounted page. If total cgroup memory substantially exceeds NMT, continue checking JNI, native allocators, memory-mapped files, page cache, and other processes in the same cgroup.

### 9.3. Direct Buffer Metrics

Observe BufferPoolMXBean to view buffer counts, memory used, and capacity of direct/mapped pools. These metrics help spot growing direct memory when heap does not grow proportionally.

If using networking libraries such as Netty, inspect their separate allocator metrics because libraries may manage off-heap pools and caches independently.

### 9.4. Thread Count and Stacks

Track Java and native thread counts over time. Each new thread typically brings a stack and related native structures. Uncontrolled thread growth can inflate off-heap memory and cause native thread creation errors before heap fills.

Common messages include unable to create native thread or OutOfMemoryError: unable to create native thread. Investigate PID limits, host user process limits, stack memory budget, and thread pools.

## 10. Distinguishing Java OutOfMemoryError from Cgroup OOM Kill

Not all memory incidents produce the same error type:

| Symptom | Possible Meaning | Where to Check |
|---|---|---|
| Java heap space | Cannot allocate objects in heap | Heap metrics, heap dumps, Xmx |
| GC overhead limit exceeded | JVM spends most of its time in GC recovering very little | Heap sizing, allocation rate, object retention |
| Metaspace | Insufficient metadata space | Class loading, classloader leaks, metaspace cap |
| Direct buffer memory | Exhausted JVM-managed direct buffer budget | BufferPoolMXBean, MaxDirectMemorySize |
| Unable to create native thread | Cannot create more native threads | Thread count, PID limit, stack and native memory |
| Container OOMKilled | Kernel/cgroup terminated process due to memory pressure | Docker inspect, memory.events, kernel logs |
| Exit code 137 | Process may have received SIGKILL | Check OOMKilled and kernel events; 137 alone does not prove OOM |

### 10.1. OOM in Java Heap

When heap reaches Xmx and cannot allocate after GC, the JVM typically throws OutOfMemoryError. When configured appropriately, a heap dump can be captured for analysis:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/java
~~~

Heap dumps can be nearly as large as the heap and require sufficient storage space. If the container filesystem is read-only, mount a dedicated writable directory for dumps. Heap dumps can contain sensitive application memory data; protect access permissions.

### 10.2. Cgroup OOM Kill

When a cgroup exceeds its memory limit, the kernel can select one or more processes to kill. The JVM can be terminated abruptly without writing logs, heap dumps, or running shutdown hooks.

Check:

~~~bash
docker inspect -f '{{.State.OOMKilled}} {{.State.ExitCode}}' orders-api
~~~

On cgroup v2, inspect memory.events for oom and oom_kill counters. On the host, kernel logs can record the process chosen by the OOM killer. Correlate data with the timestamp when the container stopped.

Exit code 137 usually corresponds to SIGKILL, yet can also be sent by an operator or another system. Do not conclude OOM from code 137 alone.

## 11. Example Heap Sizing from a Memory Limit

Suppose a service has a 1 GiB memory limit, runs around 100 threads, uses NIO direct buffers, and uses a framework with many classes.

An initial configuration might be:

~~~bash
-XX:MaxRAMPercentage=50.0
-XX:MaxDirectMemorySize=128m
-XX:MaxMetaspaceSize=128m
-Xss512k
~~~

Meaning:

- Max heap is calculated as 50% of the RAM the JVM detects for ergonomic sizing.
- JVM-managed direct buffers are capped at 128 MiB.
- Metaspace has a 128 MiB cap; verify the app fits class metadata within this limit.
- Each thread's stack is configured at 512 KiB; test actual call stack depth and thread count.

The remaining budget must accommodate code cache, GC structures, JVM internals, native libraries, memory-mapped pages, co-located processes in the cgroup, and headroom. If real metrics show more native memory is needed, lower the heap percentage or raise the container memory limit.

Do not treat the configuration above as a universal recommendation. A service using Netty, compression, cryptography, or JNI may need a much larger off-heap budget. An application with few threads and minimal direct buffers will have a different profile.

## 12. Sizing Procedure for Java Containers

A practical workflow:

1. Determine the container's real memory limit from Docker, orchestrator, and cgroups.
2. Confirm the JDK detects the limit properly via XshowSettings or JVM container info.
3. Determine heap usage, allocation rate, and max heap needed under representative load.
4. Measure metaspace, direct buffers, thread counts, code cache, and NMT.
5. Estimate JNI/native libraries, mapped files, and page cache.
6. Reserve headroom for peak load, startup, JIT warmup, and GC.
7. Choose MaxRAMPercentage or Xmx based on the total budget.
8. Set caps on direct memory/metaspace/stacks only when backed by measurements and understanding of application limits.
9. Run load tests in a container with the same memory/CPU limits as production.
10. Monitor cgroup memory, JVM metrics, GC pauses, and OOM events.
11. Test restarts, rolling updates, and behavior under elevated memory pressure.
12. Document configurations per JDK version, base image, and host type.

### 12.1. Do Not Size Based Solely on Startup

Java applications can grow memory after startup due to JIT compilation, cache warmup, dynamic class loading, connection pools, request concurrency, and direct buffers. Measuring right after process startup can underestimate peak memory.

Run a representative workload long enough to observe steady state and bursts. Collect peak cgroup memory, heap committed/used, non-heap metrics, and GC behavior.

### 12.2. Reserve Headroom for Abnormal Activity

Startup, redeploys, large data loads, heap dump creation, or concurrent requests can create memory spikes. If a container constantly runs right up against its memory limit under normal conditions, a small load surge can trigger an OOM kill.

Headroom should be based on measured variance and acceptable risk. Do not apply one fixed percentage to every service.

## 13. Diagnosing When the JVM Fails to Detect the Container Properly

If the JVM reports a max heap far larger than the memory limit:

- Check whether the JDK vendor and version support the active container/cgroup setup.
- Confirm UseContainerSupport is enabled on supporting versions.
- Check cgroup v1/v2 and whether memory limit files are visible to the process.
- Check whether Docker or the orchestrator actually set a memory limit.
- Check whether Xmx, MaxRAM, or JAVA_TOOL_OPTIONS/JDK_JAVA_OPTIONS variables override ergonomic sizing.
- Verify the process is running in the intended container and Docker context.
- Inspect the container's cgroup namespace or cgroup file read permissions.

If the JVM reports more CPUs than expected:

- Inspect cpuset-cpus, CPU quota, and cgroup hierarchy.
- Check whether the JDK supports reading the host's cgroup version.
- Check Runtime.availableProcessors() inside the container itself.
- Check ActiveProcessorCount or JVM configurations baked into the image.

Do not blindly lower Xmx or ActiveProcessorCount before identifying which source the JVM is misreading. Fix the cause at the runtime or JVM configuration level so similar environments behave consistently.

## 14. Common Configuration Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Xmx equals memory limit | Non-heap pushes total memory past cgroup limit | Reserve budget for native/off-heap and headroom |
| Assuming heap used is total RAM | Misses direct memory, stacks, and native allocations | Combine JVM metrics with cgroup memory |
| Old JDK unaware of cgroups | JVM sizes against host or wrong info | Upgrade JDK or use verified compatible config |
| Using MaxRAM as a memory limit | Does not cap what kernel allows | Set limits at Docker/orchestrator |
| MaxDirectMemorySize too low | Direct buffer memory error | Measure direct buffers and adjust |
| MaxMetaspaceSize too low | Metaspace error on class loading | Measure metadata and classloader lifecycle |
| Xss too small | StackOverflowError | Check call depth and thread stack needs |
| Unbounded thread pool | Native memory and PIDs grow | Bound concurrency and thread pools |
| Treating exit 137 as proof of OOM | Misdiagnoses SIGKILL cause | Check OOMKilled, memory.events, and kernel logs |
| No headroom | Container killed during peak load or warmup | Benchmark peak and reserve buffer room |

## 15. Pre-Release Checklist for Java Containers

- Identified the actual cgroup/container memory limit.
- JDK version and vendor support the active cgroup version.
- JVM container support is enabled and verified.
- Max heap is calculated from the total budget, not equal to the entire memory limit.
- Accounted for metaspace, code cache, thread stacks, direct buffers, and native libraries.
- MaxDirectMemorySize and MaxMetaspaceSize are set only with supporting metrics.
- Thread counts and thread pools have appropriate bounds.
- Processor count detected by the JVM aligns with quota/cpuset.
- Verified with XshowSettings, PrintFlagsFinal, or jcmd.
- Monitored cgroup memory alongside JVM heap/non-heap metrics.
- Able to distinguish JVM OutOfMemoryError from kernel cgroup OOM kill.
- Heap dumps and logs have writable paths with secure access permissions.
- Load-tested in a container with production-like limits.
- Reserved headroom for startup, warmup, and peak traffic.

## 16. Concluding Principles

JVM container awareness enables the runtime to detect CPU and memory limits enforced by cgroups, adjusting heap sizing and ergonomic defaults accordingly. This capability depends on JDK version, vendor, kernel, and cgroup v1/v2; always verify using the exact JVM running inside the container.

A memory limit is a budget for every process in the cgroup. Java heap is only one portion; metaspace, code cache, thread stacks, direct buffers, GC structures, JNI/native libraries, and mapped pages also consume memory. Setting Xmx close to the memory limit can cause the kernel to OOM kill the process even before the heap is full.

Measure both heap and non-heap, reserve workload-appropriate headroom, choose MaxRAMPercentage or Xmx from the total budget, and verify with cgroup metrics. When a container stops, distinguish a JVM OutOfMemoryError from a kernel OOM kill before changing configurations.
