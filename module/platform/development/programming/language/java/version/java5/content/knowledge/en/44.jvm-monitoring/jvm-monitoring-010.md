# OperatingSystemMXBean and Limits of OS Metric Interpretation

## 1. What Metrics Does OperatingSystemMXBean Provide?

The Java Management API provides the `java.lang.management.OperatingSystemMXBean` interface to observe information about the operating system and the JVM's execution environment. Applications obtain an instance through `ManagementFactory.getOperatingSystemMXBean()`.

The standard interface provides platform information such as operating system name, architecture, version, the number of processors currently seen by the JVM, and system load average if supported by the platform.

The JDK also provides the `com.sun.management.OperatingSystemMXBean` extension with additional metrics such as system-wide CPU load, JVM process CPU time/CPU load, physical memory, and swap. This is a JDK extension API, not a portable Java SE contract; check the runtime/provider before using it.

This lesson belongs to the **JVM Monitoring** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on how to read OperatingSystemMXBean, distinguish system and process metrics, understand the limits of load average/CPU/memory metrics, container awareness, sampling and interpreting data, JMX integration, and designing alerts. The standard Java 5 API still applies; extensions and newer JDK capabilities have their scope clearly noted.

## 2. Obtaining OperatingSystemMXBean from ManagementFactory

Basic example using the Java SE API:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

public final class OsMetricsExample {

    public static void main(String[] args) {
        OperatingSystemMXBean os =
            ManagementFactory.getOperatingSystemMXBean();

        System.out.println("Name: " + os.getName());
        System.out.println("Arch: " + os.getArch());
        System.out.println("Version: " + os.getVersion());
        System.out.println(
            "Available processors: " + os.getAvailableProcessors()
        );

        double loadAverage = os.getSystemLoadAverage();

        if (loadAverage < 0.0) {
            System.out.println("Load average: unavailable");
        } else {
            System.out.println("Load average: " + loadAverage);
        }
    }
}
~~~

`ManagementFactory` returns the platform MXBean provided by the JVM. The application does not need to instantiate an OperatingSystemMXBean implementation itself.

Standard methods usable in Java 5:

| Method | Meaning |
|---|---|
| `getName()` | Operating system name |
| `getArch()` | System architecture |
| `getVersion()` | Operating system version |
| `getAvailableProcessors()` | Number of processors currently seen by the JVM |
| `getSystemLoadAverage()` | System load average; may be unsupported |

This is environment observation information. Do not use OS name or version to precisely infer all kernel characteristics, container properties, or resource configurations.

## 3. Distinguishing the Java SE API and JDK Extension

There are two interfaces with nearly identical names:

| Interface | Scope | Content |
|---|---|---|
| `java.lang.management.OperatingSystemMXBean` | Java SE | Basic OS information, processor count, load average |
| `com.sun.management.OperatingSystemMXBean` | JDK extension | Adds CPU time/load and memory/swap metrics |

The interface in `com.sun.management` is commonly present on popular JDKs but is not a portable API across all Java implementations. Applications need to check instance type before casting:

~~~java
OperatingSystemMXBean base =
    ManagementFactory.getOperatingSystemMXBean();

if (base instanceof com.sun.management.OperatingSystemMXBean) {
    com.sun.management.OperatingSystemMXBean extended =
        (com.sun.management.OperatingSystemMXBean) base;

    // Đọc các metric mở rộng được runtime hỗ trợ.
}
~~~

If the application compiles directly against the extension, the build needs the corresponding JDK API. On the Java module system, a module using this extension must declare a dependency on module `jdk.management`. If the goal is to run across multiple vendors/runtimes, keep the extension part in an optional adapter and always have a fallback path to the Java SE interface.

Do not cast directly without checking. A JVM may provide the standard interface without providing the JDK extension.

## 4. getAvailableProcessors() Is Not the Physical Core Count

`getAvailableProcessors()` returns the number of processors the JVM can currently use as perceived by the runtime. This number may differ from physical CPU sockets, total physical cores, host logical processors, or CPU quota allocated to a container.

Modern runtimes can recognize certain container/cgroup limits and adjust the visible processor count. Behavior depends on the JDK, update release, operating system, and configuration. Do not assume all older JVMs are container-aware or that every fractional quota is accurately represented as an integer.

The value can change over the JVM's lifetime when the environment or resource limits change. If a system relies on processor count to size pools, consider re-reading it periodically instead of caching it permanently.

Do not use this value as proof that the application can consume all CPU on the host. In containers, CPU quota, cpuset, and throttling can limit actual capacity.

## 5. getSystemLoadAverage() Is Load Average, Not CPU Percentage

`getSystemLoadAverage()` returns the system load average over the most recent period supported by the platform; the Java contract describes a one-minute average. On some operating systems, this metric is unavailable and the method returns a negative value.

Load average is not CPU percentage. On Unix-like systems, it typically reflects the number of runnable or waiting-to-run tasks plus certain uninterruptible sleep states, according to OS conventions.

For example, on a machine with 8 logical CPUs:

- A load average near 2 does not mean CPU is at 2%.
- A load average near 8 may indicate runnable work roughly matching concurrent processing capacity.
- A load average of 16 may indicate many tasks waiting for CPU, though you must also check CPU utilization, I/O wait, and workload.
- On operating systems with different definitions, do not mechanically apply Linux interpretation.

Do not compare load average between two machines without considering CPU count, OS semantics, and workload. A value of 4 on a 4-CPU machine has a different meaning from 4 on a 64-CPU machine.

## 6. Handling Unavailable Values

Some metrics return a negative sentinel value when unsupported by the provider or platform. For example, `getSystemLoadAverage()` returns a negative value if load average is unavailable.

In the JDK extension, load metrics typically use `-1.0` to indicate unavailability; CPU time may return `-1` if unmeasurable. Check the documentation of the exact method and running runtime.

Important rules:

- Do not convert negative values to 0 and write them into the metrics backend.
- Do not interpret "no data" as "CPU is idle".
- Record the unavailable state separately.
- Track missing-metric rates to detect provider or exporter changes.
- When rendering dashboards, use null/gaps or an unavailable state instead of fake zeros.

If unavailable is converted into zero, a dashboard may report the system as completely idle even when no data actually exists.

## 7. System-Wide CPU Load and JVM Process CPU Load

The JDK extension may provide separate CPU metrics:

- `getCpuLoad()`: recent CPU usage of the entire system; this method was added in JDK 14.
- `getProcessCpuLoad()`: recent CPU usage of the JVM process.

These are two different scopes. If system CPU load is high while process CPU load is low, the cause may lie in other processes, the kernel, or workloads outside the JVM. If process load is high while system load is low, the JVM may be consuming most of the available CPU.

Load values are expressed as ratios in the range 0.0 to 1.0 when data is available; negative values indicate unavailability. Multiply by 100 if displaying percentages, while keeping it clear whether the metric is system or process.

Do not confuse process CPU load with system CPU load. Also do not add these two values together because the process is part of the system.

## 8. Reading CPU Metrics from the Modern JDK Extension

On JDKs with the `com.sun.management.OperatingSystemMXBean` extension, you can read process CPU load and process CPU time. Modern JDKs also provide `getCpuLoad()` for system-wide CPU load.

The example below targets modern JDKs that have the used methods:

~~~java
import java.lang.management.ManagementFactory;
import com.sun.management.OperatingSystemMXBean;

OperatingSystemMXBean os =
    (OperatingSystemMXBean)
        ManagementFactory.getOperatingSystemMXBean();

double systemCpu = os.getCpuLoad();
double processCpu = os.getProcessCpuLoad();
long processCpuTimeNanos = os.getProcessCpuTime();

if (systemCpu >= 0.0) {
    System.out.println("System CPU: " + (systemCpu * 100.0) + "%");
}

if (processCpu >= 0.0) {
    System.out.println("JVM process CPU: " + (processCpu * 100.0) + "%");
}

if (processCpuTimeNanos >= 0L) {
    System.out.println("JVM CPU time ns: " + processCpuTimeNanos);
}
~~~

`getCpuLoad()` was added in JDK 14; do not use this snippet if the compile/runtime target lacks the method. If older runtimes must be supported, create an adapter matching the actual API of that JDK or use only the Java SE interface.

The JDK extension should not be treated as a portable API merely because the package exists on some vendors. Document the tested JDK/vendor and handle the case where the extension is absent.

## 9. Process CPU Time Is a Cumulative Counter

`getProcessCpuTime()` returns the total CPU time used by the JVM process, typically in nanoseconds. This is a cumulative counter since process start, not actual elapsed wall-clock run time.

A process with multiple threads running in parallel can accumulate CPU time faster than wall-clock time. For example, if two threads truly run simultaneously on two CPUs for one second, the process can accumulate approximately two seconds of CPU time.

This metric is useful for computing average utilization between two samples:

~~~text
deltaCpu = cpuTime(t2) - cpuTime(t1)
deltaWall = nanoTime(t2) - nanoTime(t1)

CPU percent of one logical CPU =
    deltaCpu / deltaWall * 100
~~~

If you want to express a percentage of total CPU capacity seen by the JVM:

~~~text
CPU capacity percent =
    deltaCpu / (deltaWall * availableProcessors) * 100
~~~

This calculation is based on two samples and the corresponding processor count. Verify both samples are valid, deltas are positive, and processor count is greater than 0. If processor count or quota changes between two samples, the normalized ratio may no longer be directly comparable.

Do not divide process CPU time by uptime and call that current CPU utilization. That result is the average utilization since process startup.

## 10. Sampling CPU with System.nanoTime()

Use `System.nanoTime()` to measure the elapsed interval between two samples. Do not use `System.currentTimeMillis()` for elapsed time calculations because the wall-clock can be adjusted.

Example:

~~~java
long previousCpu = os.getProcessCpuTime();
long previousWall = System.nanoTime();

Thread.sleep(1000L);

long currentCpu = os.getProcessCpuTime();
long currentWall = System.nanoTime();

if (previousCpu >= 0L
        && currentCpu >= previousCpu
        && currentWall > previousWall) {

    long deltaCpu = currentCpu - previousCpu;
    long deltaWall = currentWall - previousWall;

    double oneCpuPercent =
        (deltaCpu * 100.0) / deltaWall;

    int processors = os.getAvailableProcessors();

    double capacityPercent = processors > 0
        ? oneCpuPercent / processors
        : -1.0;

    System.out.println("CPU of one CPU: " + oneCpuPercent);
    System.out.println("CPU capacity: " + capacityPercent);
}
~~~

This snippet is a simple sampling example. In a real service, do not call sleep on request threads; use a dedicated scheduler or metrics collector. Also handle unavailable metrics, process restarts, invalid counters, and changes in processor count.

Do not assume the provider's sampling window matches the application's sampling interval. `getProcessCpuLoad()` is a recent figure computed by the provider; your process CPU time delta is the average over the exact interval between your two reads.

## 11. Memory Metrics of the OperatingSystemMXBean Extension

The JDK extension provides physical memory and swap metrics on supporting runtimes. Modern methods include:

| Method | Meaning |
|---|---|
| `getTotalMemorySize()` | Total system physical memory reported by the provider |
| `getFreeMemorySize()` | Free physical memory according to the provider |
| `getTotalSwapSpaceSize()` | Total swap space size |
| `getFreeSwapSpaceSize()` | Free swap space size |

`getTotalMemorySize()` and `getFreeMemorySize()` were added in the JDK extension in JDK 14; a supporting target JDK is required. They do not belong to the standard Java SE interface.

Physical memory metrics are system-level figures as seen by the provider. In container environments, values may reflect the host or limits recognized by the runtime/provider; do not assume all JDKs accurately report container memory limits.

`getFreeMemorySize()` is not the free heap of the JVM. Do not subtract free physical memory from total physical memory to infer the exact memory occupied by the Java application.

## 12. Distinguishing Physical Memory, JVM Heap, and Virtual Memory

Memory concepts that are frequently confused:

| Metric | Scope | Appropriate API |
|---|---|---|
| Physical memory | System physical memory | JDK OS MXBean extension or OS/container metrics |
| JVM heap used/committed/max | Heap managed by the JVM | MemoryMXBean |
| Non-heap memory | Metaspace, code cache, and related pools | MemoryMXBean/MemoryPoolMXBean |
| Direct buffer | Off-heap buffers managed by NIO | BufferPoolMXBean |
| Process resident memory (RSS) | Memory pages actually resident in the process | OS/container metrics or appropriate exporter |
| Virtual memory size | Process virtual address space | OS-specific process metrics |

To inspect heap:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory =
    ManagementFactory.getMemoryMXBean();

MemoryUsage heap = memory.getHeapMemoryUsage();

System.out.println("Heap used: " + heap.getUsed());
System.out.println("Heap committed: " + heap.getCommitted());
System.out.println("Heap max: " + heap.getMax());
~~~

`getMax()` may return a negative value if undefined. Heap committed is the capacity the JVM has committed, which does not mean all of that capacity is being used by the application.

Physical memory, RSS, virtual memory, and heap are related but not interchangeable. For example, RSS also includes thread stacks, native memory, direct buffers, code cache, and other native areas outside the heap.

## 13. Containers and Cgroups Change Interpretation

In a container, the host may have more CPU and RAM than the resources allocated to the container. Some modern JDKs are container-aware and adjust part of the information seen by the JVM; however, support depends on JDK version, OS, cgroup version, and runtime configuration.

Distinguish between:

- CPU quota: limit on CPU time a container is allowed to use per period.
- CPU shares/weight: CPU contention weight, not a hard quota.
- Cpuset: set of CPUs the container is allowed to run on.
- Memory limit: container memory limit.
- Host physical memory: total memory of the host machine.
- JVM heap max: heap limit determined by JVM configuration and ergonomics.

`getAvailableProcessors()` is not an API that directly reads every cgroup detail. `getTotalMemorySize()` should also not be assumed to be the container memory limit on all runtimes.

For container dashboards, obtain CPU throttling, quotas, and memory limit/current usage from the container runtime or appropriate cgroup metrics. Use OperatingSystemMXBean as a JVM/JDK perspective and cross-check with container-level sources.

If the JVM runs in Kubernetes, cross-check container requests/limits against runtime metrics. A pod can experience CPU throttling even when average CPU utilization has not reached 100% as expressed by another metric.

## 14. Do Not Infer Root Causes from a Single Metric

OperatingSystemMXBean provides signals and does not diagnose root causes on its own.

For example:

- High load average yet low process CPU: another workload may be using CPU or the system may be waiting on I/O.
- High process CPU and high request latency: the application may be compute-heavy, running GC, or experiencing contention; inspect threads/GC/profiles.
- Low free physical memory yet low heap usage: native memory, OS cache, or other processes may be using RAM.
- Rising swap usage: possible memory pressure, though swap-in/out and latency must be checked.
- Available processors lower than expected: possible container/cpuset or runtime configuration.

Combine multiple sources:

- ThreadMXBean for thread count, deadlock detection, and per-thread CPU time if supported.
- MemoryMXBean/MemoryPoolMXBean for heap and non-heap.
- GarbageCollectorMXBean for collection count/time.
- BufferPoolMXBean for direct/mapped buffer pools.
- Application metrics for request rate, latency, queue depth, and errors.
- OS/container exporter for CPU throttling, RSS, disk, and network.

Do not alert just because one metric spikes in a single sample. Look at trends, sustained duration, and service impact.

## 15. Platform MXBeans Are Also Exposed via JMX

OperatingSystemMXBean is a platform MXBean and is exposed in the platform MBean server. The standard ObjectName for the operating system MXBean is:

~~~text
java.lang:type=OperatingSystem
~~~

You can obtain the platform MBean server:

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server =
    ManagementFactory.getPlatformMBeanServer();
~~~

JMX tools can read attributes of platform MXBeans if exposed by the runtime/provider. Extended attributes depend on the JDK. Attribute names and visibility must be verified on the actual runtime.

Do not assume every extension attribute exists across all Java implementations. If an exporter uses JMX queries, handle missing attributes or unavailable values.

## 16. Securing JMX Monitoring Endpoints

JMX can expose process name, runtime version, operating system, resource metrics, and other operational details. Remote JMX can also expose administrative operations if configured with broad permissions.

Operational principles:

- Do not expose unauthenticated remote JMX to public networks.
- Enable authentication and TLS when remote access is needed.
- Restrict network access via firewalls, private networks, or service mesh policies.
- Use monitoring accounts with least privilege.
- Do not place JMX passwords on the command line, in logs, or in source control.
- Monitor and audit administrative access.
- Prefer managed exporters/agents rather than opening arbitrary endpoints manually.

Remote JMX configurations depend on the runtime and deployment environment. Follow the security guide of the JDK in use; do not treat merely changing ports as a security measure.

## 17. Sampling and Exporting Metrics Properly

A collector typically takes periodic snapshots and converts them into metrics with clear names and labels.

Examples of exportable metrics:

| Metric | Data type | Notes |
|---|---|---|
| `jvm_os_available_processors` | Gauge | Processor count seen by the JVM |
| `jvm_os_system_load_average_1m` | Gauge | Not CPU percent |
| `jvm_process_cpu_time_seconds_total` | Counter | Cumulative CPU time counter |
| `jvm_process_cpu_load_ratio` | Gauge | Process CPU load from extension |
| `system_cpu_load_ratio` | Gauge | System-wide CPU load from extension |
| `system_memory_total_bytes` | Gauge | Physical memory per provider |
| `system_memory_free_bytes` | Gauge | Free physical memory per provider |
| `system_swap_free_bytes` | Gauge | Free swap space |

For CPU time, prefer exporting a cumulative counter in seconds; the metrics system can compute rates from the counter. If calculating percentages yourself, clearly document whether the denominator is one logical CPU or total available CPU capacity.

Labels should have low, stable cardinality. Do not add usernames, request IDs, session IDs, or arbitrary per-request data to labels.

If a metric is unavailable, represent it as missing/unavailable rather than recording 0. Include the JDK/provider version in metadata or target info to analyze differences across environments.

## 18. Sampling Intervals and Metric Latency

Provider-supplied CPU load is usually a recent figure computed over an internal time window. It does not necessarily reflect the exact instant the method is called and does not necessarily align with Prometheus or agent scrape intervals.

When designing a collector:

- Choose a sampling interval suited to observation goals; do not poll excessively without reason.
- Preserve sample timestamps.
- Do not compare two metrics across different sampling windows without noting it.
- Use counter deltas with monotonic time to compute rates.
- Handle process restarts or invalid counters.
- Keep missing values distinct from zero.
- Avoid creating multiple independent collectors polling the same metric at high frequency.

Load average has a one-minute window per the method contract, whereas process CPU load is "recent" per the provider. Do not merge them into one series or apply the same thresholds without accounting for semantics.

## 19. Designing Alerts from OperatingSystemMXBean

A useful alert should link metrics to service impact:

- Sustained high load average plus rising request latency may indicate CPU pressure.
- Sustained high process CPU load combined with growing queues may indicate CPU saturation in the application.
- High system CPU yet low process CPU suggests inspecting workloads outside the JVM or the host.
- Low free physical memory combined with container memory near its limit may signal OOM risk.
- Rising swap-in/out and degrading latency may indicate memory pressure.
- Changing available processors may warrant reviewing pool sizing or container configuration.

Base thresholds on workload baselines, sustained duration, and impact severity. Do not alert simply because load average exceeds a fixed number across all machine sizes.

If a metric returns unavailable, raise a telemetry quality alert when that metric is required. Do not turn unavailable into a 0 or 100 CPU alert.

## 20. Combined Example: Collector with Fallback

Java SE example that retrieves portable information and checks for the extension before reading extended metrics:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

public final class OperatingSystemCollector {

    public static void collect() {
        OperatingSystemMXBean base =
            ManagementFactory.getOperatingSystemMXBean();

        System.out.println("os.name=" + base.getName());
        System.out.println("os.arch=" + base.getArch());
        System.out.println(
            "os.processors=" + base.getAvailableProcessors()
        );

        double load = base.getSystemLoadAverage();

        if (load >= 0.0) {
            System.out.println("os.load.average.1m=" + load);
        } else {
            System.out.println("os.load.average.1m=unavailable");
        }

        if (base instanceof com.sun.management.OperatingSystemMXBean) {
            com.sun.management.OperatingSystemMXBean extended =
                (com.sun.management.OperatingSystemMXBean) base;

            double processLoad = extended.getProcessCpuLoad();
            long processCpuTime = extended.getProcessCpuTime();

            if (processLoad >= 0.0) {
                System.out.println(
                    "jvm.process.cpu.load=" + processLoad
                );
            }

            if (processCpuTime >= 0L) {
                System.out.println(
                    "jvm.process.cpu.time.ns=" + processCpuTime
                );
            }
        }
    }
}
~~~

This example uses common methods of the JDK extension; if the target JDK/provider lacks the method or interface, an appropriate adapter is needed. It does not call newer JDK methods like `getCpuLoad()` or `getTotalMemorySize()`, so it can compile on older JDKs that have the corresponding extension. To use newer methods, create a separate collector with the appropriate target JDK.

In production, do not print metrics directly to stdout on every call. Send values to a metrics registry with timestamps, units, availability status, and stable labels.

## 21. Common Limitations and Mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Treating load average as CPU percentage | Two metrics have different semantics | Read as load average, considering OS and processor count |
| Treating available processors as physical cores | JVM may see quota/cpuset/runtime limits | Interpret as processors currently seen by the JVM |
| Treating system CPU load as process CPU load | Different measurement scopes | Export two separate metrics |
| Treating physical free memory as free heap | Two different management regions | Use MemoryMXBean for heap |
| Treating total physical memory as container limit | Provider may report host/system view | Read cgroup/container metrics separately |
| Converting -1 to 0 | Loses unavailable meaning | Preserve missing state |
| Using cumulative CPU time as current CPU percent | Missing delta and elapsed time | Take two samples and compute rate |
| Using currentTimeMillis to measure elapsed time | Wall clock can jump | Use nanoTime |
| Assuming com.sun extension is portable | Not part of the Java SE contract | Feature detection and fallback |
| Polling too aggressively | Increases overhead and creates noisy data | Choose a purposeful interval |
| Diagnosing root cause from one metric | One metric lacks sufficient context | Combine JVM, application, and OS metrics |
| Opening unprotected remote JMX | Exposes information and management operations | Authentication, TLS, network restrictions |

## 22. Self-Check Exercises

### Exercise 1 — Standard API

Where is OperatingSystemMXBean obtained from?

**Answer:** `ManagementFactory.getOperatingSystemMXBean()`.

### Exercise 2 — Processor Count

Is `getAvailableProcessors()` always the host's physical core count?

**Answer:** No. It is the number of processors currently seen by the JVM; it can be affected by the runtime and container limits.

### Exercise 3 — Load Average

Does `getSystemLoadAverage()` return CPU percentage?

**Answer:** No. It is the load average; on unsupported platforms it returns a negative value.

### Exercise 4 — Process CPU

What is the difference between process CPU time and process CPU load?

**Answer:** CPU time is a cumulative counter of CPU time used by the process; CPU load is an estimate of recent usage per the provider.

### Exercise 5 — Physical Memory

Is `getFreeMemorySize()` the JVM's free heap?

**Answer:** No. It is physical memory reported by the JDK extension; use MemoryMXBean to inspect the heap.

### Exercise 6 — Unavailable

Why must a `-1` metric not be converted to 0?

**Answer:** Because -1 indicates the metric is unavailable, whereas 0 indicates it was measured and had zero load. Those are two different meanings.

### Exercise 7 — Containers

Why should OperatingSystemMXBean be cross-checked with cgroup metrics?

**Answer:** OS MXBean may reflect the system/host view or what the runtime perceives; cgroup metrics show the container's actual quotas and limits.

### Exercise 8 — CPU Sampling

To compute process CPU percentage from CPU time, what values are needed?

**Answer:** Two process CPU time samples, two `System.nanoTime()` timestamps, and processor count if normalizing against total CPU capacity.

## 23. Key Takeaways for Modern Java

**OperatingSystemMXBean is a telemetry source for the operating system and JVM environment, not a complete dashboard for application health.** The standard Java SE interface provides name, architecture, version, processor count, and load average. The JDK extension adds CPU time/load along with physical memory and swap metrics, but requires feature detection and must not be treated as a portable API.

Load average is not CPU percentage; process CPU differs from system CPU; physical memory differs from heap; host memory differs from container limits. Negative values usually indicate unavailability and their meaning must be preserved. When calculating CPU rates, divide delta CPU time by delta monotonic wall time.

Combine OS MXBean with MemoryMXBean, ThreadMXBean, GC metrics, application metrics, and container metrics. Sample at a reasonable cadence, secure JMX endpoints, and design alerts around trends and service impact. Use each metric strictly within its proper scope and semantics to avoid wrong conclusions about CPU, memory, or the JVM's actual capacity.
