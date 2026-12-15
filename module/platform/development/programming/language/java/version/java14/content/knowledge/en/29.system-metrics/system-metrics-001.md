# Extended OperatingSystemMXBean in the jdk.management Module

## 1. Objective: Observing JVM CPU and OS Resources with the Current API

In a Java service, common operational questions include:

- What environment is the JVM running on, and how many processors are available to it?
- How does the recent CPU usage of the **operating environment** differ from the CPU usage of the **JVM process itself**?
- How much total memory and free memory does the operating system or container report?
- How much swap space remains, and how much CPU time has the process consumed?
- Which values may be **unsupported** and must be displayed as N/A?
- When running in a container or virtual machine, do the measurements necessarily represent the entire physical host?

Java Management Extensions (JMX) provides the standard interface `java.lang.management.OperatingSystemMXBean` for reading basic information. The **JDK** extends that interface with `com.sun.management.OperatingSystemMXBean` in the **`jdk.management`** module, adding resource metrics useful for system monitoring.

An important point: there are **two interfaces with the same simple name** in **two different packages and modules**. The extended API is a **public API documented by the JDK**, not synonymous with internal `sun.*` classes. However, because it is a **JDK-specific extension**, you should not assume that every minimal Java runtime or every JVM implementation includes the same module and supports every metric.

This lesson focuses on usage that **still applies on Java 17, 21, 25, and modern releases**. Deprecated methods are explicitly identified **to avoid calling them in new code**, rather than being used as primary examples.

## 2. Distinguishing the Standard Interface from the Extended Interface

| Aspect | Standard Java API | JDK Extended API |
| --- | --- | --- |
| Full name | `java.lang.management.OperatingSystemMXBean` | `com.sun.management.OperatingSystemMXBean` |
| Module | `java.management` | `jdk.management` |
| Role | OS name, architecture, version, processor count, load average | Adds CPU usage, CPU time, memory, swap, and committed virtual memory |
| Relationship | Base MXBean interface | **Extends** the standard interface |
| Portability | Defined by Java SE | Dependent on JDK/implementation/platform |
| How to obtain | `ManagementFactory.getOperatingSystemMXBean()` | Check type and cast, or retrieve the platform bean by extended interface |

Example of the inheritance hierarchy:

~~~text
java.management
  java.lang.management.OperatingSystemMXBean
       |
       +-- jdk.management
             com.sun.management.OperatingSystemMXBean
                  |
                  +-- com.sun.management.UnixOperatingSystemMXBean
                      (optional interface on Unix platforms)
~~~

`ManagementFactory.getOperatingSystemMXBean()` returns the **standard** interface type at compile time. To call additional methods such as `getProcessCpuLoad()`, you need a reference declared with the **extended interface**.

The `jdk.management` module **exports the `com.sun.management` package** and has a `requires transitive java.management` dependency. Because this is a publicly exported package, normal usage **does not require `--add-exports` or reflective access to internal JVM classes**.

### What does the basic API provide?

The standard interface defines:

- `getName()`: OS name of the environment the JVM is running on.
- `getArch()`: OS architecture.
- `getVersion()`: OS version.
- `getAvailableProcessors()`: number of processors **available to the JVM**, at least 1; this value may change while the JVM is running.
- `getSystemLoadAverage()`: recent load average (typically a 1-minute average); returns a negative value if unsupported by the platform.

**Load average is not CPU percentage.** A load average can be greater than 1 and reflects the OS run-queue/runnable mechanism; do not multiply it by 100 and call it CPU percentage. Nor should you assume it is available on Windows.

## 3. Obtaining the Extended MXBean Safely

A readable approach that handles implementations without the extension:

~~~java
import java.lang.management.ManagementFactory;
import com.sun.management.OperatingSystemMXBean;

java.lang.management.OperatingSystemMXBean standard =
        ManagementFactory.getOperatingSystemMXBean();

if (standard instanceof OperatingSystemMXBean extended) {
    double cpuLoad = extended.getCpuLoad();
    long totalMemory = extended.getTotalMemorySize();
    // Process metrics; always check for unavailable values when needed.
} else {
    // Current runtime does not provide the expected extension.
}
~~~

This is an **integration snippet**, not a complete class. It uses `instanceof` pattern matching on Java 17+. The declaration line `java.lang.management.OperatingSystemMXBean` is written **fully qualified** to avoid confusing the standard interface with `com.sun.management.OperatingSystemMXBean`.

Do not write:

~~~java
OperatingSystemMXBean extended =
    (OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();
~~~

and assume the cast **always succeeds** on any Java runtime. On common JDKs, the actual implementation supports the extension, but portable library code should **check `instanceof` or the result of the corresponding bean-retrieval API**.

Another approach when you know the runtime supports this platform interface:

~~~java
com.sun.management.OperatingSystemMXBean os =
        ManagementFactory.getPlatformMXBean(
            com.sun.management.OperatingSystemMXBean.class);
if (os != null) {
    System.out.println(os.getProcessCpuTime());
}
~~~

This is also a **snippet**. `ManagementFactory.getPlatformMXBean(Class)` returns a single MXBean; on a runtime lacking a matching implementation, you must handle the case where the bean cannot be obtained rather than assuming the data definitely exists.

The **standard ObjectName in the platform MBeanServer** is:

~~~text
java.lang:type=OperatingSystem
~~~

`extended.getObjectName()` returns this JMX object name; it is **not** the operating system name and **not** the name of a specific process.

## 4. Table of Recommended Extended Metrics

The methods below are the public APIs of `com.sun.management.OperatingSystemMXBean` in current JDKs:

| Method | Type / Unit | Meaning | What to Check |
| --- | --- | --- | --- |
| `getCpuLoad()` | `double`, ratio [0,1] | Recent CPU usage of the operating environment | Negative value = unavailable; sampling window is not fixed |
| `getProcessCpuLoad()` | `double`, ratio [0,1] | Recent CPU usage of the JVM process | Negative value = unavailable; includes JVM internal threads |
| `getProcessCpuTime()` | `long`, nanosecond | Cumulative CPU time of the JVM process | `-1` when unsupported; precision differs from accuracy |
| `getTotalMemorySize()` | `long`, byte | Total memory size reported by OS/JVM environment | Not synonymous with max heap or always host physical RAM |
| `getFreeMemorySize()` | `long`, byte | Free memory size of the environment | Not `Runtime.freeMemory()` |
| `getTotalSwapSpaceSize()` | `long`, byte | Total swap space | 0 can be valid; do not automatically conclude an error |
| `getFreeSwapSpaceSize()` | `long`, byte | Free swap space | Evaluate together with total swap and OS specifics |
| `getCommittedVirtualMemorySize()` | `long`, byte | Virtual memory committed/guaranteed for the process | `-1` if unsupported; **not RSS** |

In addition, methods **inherited** from the standard interface such as `getAvailableProcessors()`, `getName()`, `getArch()`, and `getSystemLoadAverage()` can still be called through the extended interface.

**Three old names that should not be used in new code** (all deprecated since Java 14):

| Deprecated Name | Current Replacement Method |
| --- | --- |
| `getSystemCpuLoad()` | **`getCpuLoad()`** |
| `getFreePhysicalMemorySize()` | **`getFreeMemorySize()`** |
| `getTotalPhysicalMemorySize()` | **`getTotalMemorySize()`** |

The renaming emphasizes that the measured environment can be a **native OS, virtual machine, or container**, not necessarily the entire physical memory of the host server. Modern JDK documentation still describes the replacement methods above; do not put deprecated names into primary code examples.

## 5. Understanding CPU Usage Correctly: 0..1 Is Not a Pre-Multiplied Percentage

### 5.1. `getCpuLoad()`

This method returns the **recent** CPU usage of the environment in which the JVM operates:

- `0.0`: CPUs were idle during the observation period.
- `1.0`: all measured CPU capacity was busy.
- `0.25`: corresponds to 25% utilization according to the metric's normalization.
- **Negative value**: no measurement available according to the implementation.

If you want to display a percentage:

~~~java
double load = os.getCpuLoad();
String display = load < 0
        ? "N/A"
        : String.format(java.util.Locale.ROOT,
                        "%.1f%%", load * 100.0);
~~~

This is a **code snippet** inside a method that has a variable `os` of the extended bean type. For a real dashboard, you should also check `Double.isFinite(load)` and `load <= 1.0` to detect abnormal values.

**Do not take a single sample and call it "CPU at this exact millisecond".** The documentation describes CPU load as **recent CPU usage**, and the observation period is implementation-defined; the first invocation may not have a well-defined observation window.

### 5.2. `getProcessCpuLoad()`

This method returns the recent CPU usage ratio of the **JVM process**, including:

- Application threads.
- JVM internal threads (GC, JIT, runtime services...).
- CPU level of the **entire process**, not of a single `Thread`.

The value is normalized against the CPU capacity of the environment. Therefore, **do not** add this ratio to `getCpuLoad()` and treat it as total CPU usage; the two metrics have **different scopes**.

A display rule:

~~~java
double processLoad = os.getProcessCpuLoad();
if (processLoad < 0) {
    System.out.println("JVM CPU: N/A");
} else {
    System.out.printf(java.util.Locale.ROOT,
            "JVM CPU: %.1f%%%n", processLoad * 100.0);
}
~~~

This is a **code snippet**. The percentage output varies with workload, CPU count, JDK, and container; there is no reliable fixed numeric stdout for this example.

### 5.3. Other Callers Can Affect the Observation Period

The Javadoc notes that multiple callers of `getCpuLoad()` or `getProcessCpuLoad()` **may affect the calculation interval and observed values**. For example, if an APM agent, Java Mission Control, or a dashboard also polls the bean, you should not assume measurements are independent of your code's polling schedule.

Do not call CPU-load getters in a **tight loop** hundreds of thousands of times per second to "get a more accurate result"; that both wastes system calls and can produce very short, noisy, or hard-to-interpret measurement intervals. Choose a polling interval suited to the goal, such as a few seconds for an operational dashboard.

## 6. CPU Time Is a Cumulative Value, Not a CPU Percentage

`getProcessCpuTime()` returns the **CPU time of the JVM process** in **nanoseconds**.

CPU time is the total time CPUs have spent serving the process's threads; it is **not wall-clock elapsed time**. In a JVM with multiple threads running concurrently across multiple CPU cores, the CPU time increase in one wall-clock second **can exceed one CPU second**.

Example:

~~~java
long cpuTimeNs = os.getProcessCpuTime();
if (cpuTimeNs < 0) {
    System.out.println("CPU time unavailable");
} else {
    double seconds = cpuTimeNs / 1_000_000_000.0;
    System.out.println("Process CPU seconds: " + seconds);
}
~~~

This is a **code snippet**; the printed seconds depend on runtime duration and workload.

The documentation states that the returned time has **nanosecond precision**, but **actual accuracy is not necessarily down to the individual nanosecond**. Do not use it as a nanosecond-accuracy clock to measure the latency of a single call.

### Comparing Two CPU Time Samples

Suppose two samples are taken at times `t0`, `t1`, with CPU times `cpu0`, `cpu1`:

~~~text
deltaCpuNs = cpu1 - cpu0
deltaWallNs = wall1 - wall0

averageCpuCoreEquivalent = deltaCpuNs / deltaWallNs
~~~

This ratio can be **greater than 1** if the process uses multiple cores concurrently. To estimate the fraction of allocated CPU capacity, people sometimes divide further by the number of available CPUs, though normalization/quotas/container settings may change. **Do not claim that a calculation derived from CPU time is as exact as `getProcessCpuLoad()`**: that API has implementation-specific sampling and normalization rules.

Code like the following is meant only as an **estimate**:

~~~java
long cpuBefore = os.getProcessCpuTime();
long wallBefore = System.nanoTime();

// Work happens here; avoid modifying producer/consumer variables.
Thread.sleep(200);

long wallAfter = System.nanoTime();
long cpuAfter = os.getProcessCpuTime();

if (cpuBefore >= 0 && cpuAfter >= cpuBefore
        && wallAfter > wallBefore) {
    double coreEquivalent =
            (cpuAfter - cpuBefore) /
            (double) (wallAfter - wallBefore);
    System.out.printf(java.util.Locale.ROOT,
            "Approx. CPU cores: %.3f%n", coreEquivalent);
}
~~~

This is a **code snippet inside a method declaring `throws InterruptedException`**. `System.nanoTime()` is used to measure elapsed wall time, not to obtain a UTC timestamp. If CPU time is unavailable or the measurement interval is too short, do not fabricate a fake result.

## 7. Total/Free Memory: Environment Memory Differs from Java Heap

Current methods:

~~~java
long totalBytes = os.getTotalMemorySize();
long freeBytes = os.getFreeMemorySize();
~~~

These provide information about memory reported by the **JVM's operating environment**. In a container/VM, that environment may have its own limits rather than the entire physical RAM of the host.

**Do not confuse with Java heap memory:**

| Question | What to Use |
| --- | --- |
| What total/free memory does the OS/container environment report? | `OperatingSystemMXBean.getTotalMemorySize()/getFreeMemorySize()` |
| How much Java heap is the JVM currently using/committing? | `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage()` |
| What is the maximum heap configured for the JVM? | `MemoryUsage.getMax()` or `Runtime.maxMemory()`, depending on context |
| Off-heap memory, direct buffers, metaspace? | Appropriate `MemoryPoolMXBean`/`BufferPoolMXBean`, combined with observability tools |
| Exact process resident set size (RSS)? | **Not** directly provided by `getCommittedVirtualMemorySize()`; requires appropriate OS/agent metrics |

For example, two values can **differ greatly**:

- `getTotalMemorySize()` measures the memory of the OS/container environment.
- `getHeapMemoryUsage().getMax()` measures the heap limit.
- `getCommittedVirtualMemorySize()` relates to committed virtual memory of the **process**.
- RSS reflects actual resident memory pages according to OS accounting.

**Do not arbitrarily add or subtract** these values to deduce "actual remaining RAM" or "how much heap is used". You must understand the specific scope of each metric.

### MiB and MB Are Not the Same

Memory getters return **bytes**. Converting to MiB:

~~~java
double mib = totalBytes / (1024.0 * 1024.0);
~~~

`MiB = 2^20 bytes`, whereas `MB = 10^6 bytes`. When reporting or setting thresholds, keep units consistent. **Do not assign bytes into an `int`**, because real memory can exceed 2 GiB; keep the type `long`.

Do not compute "% memory used" as `(total-free)/total` without checking **`total > 0`**, unavailable values, and how the OS defines free/cached/available; that is only a metric-specific proxy, not a substitute for official memory pressure indicators.

## 8. Swap and Committed Virtual Memory

### 8.1. Swap Space

~~~java
long totalSwap = os.getTotalSwapSpaceSize();
long freeSwap = os.getFreeSwapSpaceSize();
~~~

Both getters return bytes. On a machine/VM/container **without swap configured**, total swap may be **0**, and this is not automatically an API error.

A cautious interpretation:

- `totalSwap = 0`: the operating system reports no swap within the scope of this metric.
- `freeSwap = totalSwap`: no swap used according to the reported measurement, if scope/system conditions match.
- `freeSwap < totalSwap`: there is a difference between total and free, but that entire difference should not be attributed to the **JVM alone**.

**Do not use swap total/free as direct metrics for Java heap or CPU.** The operating system may swap data belonging to other processes; how swap is represented in containers also varies by platform.

### 8.2. Committed Virtual Memory

~~~java
long committedBytes = os.getCommittedVirtualMemorySize();
if (committedBytes < 0) {
    // Unsupported in the current environment.
}
~~~

According to the Javadoc, this is the **amount of virtual memory guaranteed to be available to the running process**, in bytes, or `-1` if the operation is unsupported.

Do not infer:

- That this is **Java heap used**.
- That this is **RSS (resident set size)**.
- That this is the **actual physical memory currently occupied**.
- That this is **how much memory can still be allocated** to the application.

A process may have many virtual address regions mapped/committed that do not match the number of physical pages currently resident. Analyzing OOM or native memory pressure requires combining multiple properly scoped metrics.

## 9. Standalone Java 17+ Example: Checking the MXBean and Data Availability

When measuring system metrics, CPU/memory values **cannot produce identical stdout across machines**. Therefore, the program below mainly prints:

- Whether the standard MXBean exists.
- The package/module of the extended interface.
- The bean's ObjectName.
- The **available/unavailable statuses**.
- A few sanity checks, instead of hardcoding fake CPU/RAM numbers.

The example was **compiled targeting Java 17** and tested on **Azul OpenJDK 24.0.2/Windows**.

Create the file **`ExtendedOsMxBeanDemo.java`** (UTF-8):

~~~java
import java.lang.management.ManagementFactory;
import com.sun.management.OperatingSystemMXBean;

public class ExtendedOsMxBeanDemo {
    private static String bytesStatus(long value) {
        return value < 0 ? "unavailable" : "available";
    }

    private static String loadStatus(double value) {
        if (value < 0) return "unavailable";
        return Double.isFinite(value) && value <= 1.0
                ? "available" : "unexpected";
    }

    public static void main(String[] args) {
        java.lang.management.OperatingSystemMXBean standard =
                ManagementFactory.getOperatingSystemMXBean();
        System.out.println("standard-bean=" + (standard != null));
        System.out.println("extension-module=" +
                OperatingSystemMXBean.class.getModule().getName());

        if (!(standard instanceof OperatingSystemMXBean os)) {
            System.out.println("extended-bean=false");
            return;
        }

        System.out.println("extended-bean=true");
        System.out.println("object-name=" + os.getObjectName());
        System.out.println("processors-positive=" +
                (os.getAvailableProcessors() >= 1));

        long total = os.getTotalMemorySize();
        long free = os.getFreeMemorySize();
        System.out.println("total-memory-status=" +
                bytesStatus(total));
        System.out.println("free-memory-status=" +
                bytesStatus(free));
        System.out.println("free-not-greater-than-total=" +
                (total >= 0 && free >= 0 && free <= total));

        System.out.println("system-cpu-load-status=" +
                loadStatus(os.getCpuLoad()));
        System.out.println("process-cpu-load-status=" +
                loadStatus(os.getProcessCpuLoad()));
        System.out.println("process-cpu-time-status=" +
                bytesStatus(os.getProcessCpuTime()));
        System.out.println("swap-total-status=" +
                bytesStatus(os.getTotalSwapSpaceSize()));
        System.out.println("swap-free-status=" +
                bytesStatus(os.getFreeSwapSpaceSize()));
        System.out.println("committed-virtual-memory-status=" +
                bytesStatus(os.getCommittedVirtualMemorySize()));

        double average = os.getSystemLoadAverage();
        System.out.println("one-minute-load-average-status=" +
                (average < 0 ? "unavailable" : "available"));
    }
}
~~~

Compile and run commands with JDK 17+:

~~~bash
javac --release 17 --add-modules jdk.management -encoding UTF-8 ExtendedOsMxBeanDemo.java
java --add-modules jdk.management ExtendedOsMxBeanDemo
~~~

This command **ran successfully** on OpenJDK 24, targeting Java 17 with the module explicitly specified. Depending on the runtime, many classpath environments resolve the module automatically, but specifying `--add-modules jdk.management` keeps the lesson clear and avoids relying on default module roots.

**Observed stdout on Azul OpenJDK 24.0.2/Windows:**

~~~text
standard-bean=true
extension-module=jdk.management
extended-bean=true
object-name=java.lang:type=OperatingSystem
processors-positive=true
total-memory-status=available
free-memory-status=available
free-not-greater-than-total=true
system-cpu-load-status=available
process-cpu-load-status=available
process-cpu-time-status=available
swap-total-status=available
swap-free-status=available
committed-virtual-memory-status=available
one-minute-load-average-status=unavailable
~~~

**This is verified output from the test machine, NOT a fixed result for every OS/JDK.** For instance:

- `getSystemLoadAverage()` on the tested Windows environment returned a negative number, so the last line reads `unavailable`; on Linux it may be `available`.
- Both CPU load getters can return negative numbers when insufficient data is available or the system does not support the measurement.
- `free-not-greater-than-total=true` is merely a **sanity check** on two consecutive reads, not an absolute invariant. These metrics are **not taken from an atomic snapshot**, so changes between the two calls can cause the comparison to fail in some environments.
- A runtime that does not implement `com.sun.management.OperatingSystemMXBean` may print `extended-bean=false` and exit.
- Because the program compiles **directly** against a JDK-specific module, a runtime missing this module will fail to load the code; the `instanceof` check only handles a missing *implementation*, not a missing required module at runtime.

### Explaining Key Lines

`OperatingSystemMXBean.class.getModule().getName()` returns `jdk.management`, proving the extended interface comes from the right module.

`os.getObjectName()` yields the standard JMX object name `java.lang:type=OperatingSystem`. Use this object name in the platform MBeanServer when building monitoring/JMX tools.

`bytesStatus` turns negative values into an unavailable label in the demo. For getters with specific contracts (such as `getProcessCpuTime`/`getCommittedVirtualMemorySize` specifying `-1`), production code should rely on the **individual metric's documentation**, rather than assuming every getter shares a uniform sentinel.

`loadStatus` handles negative, non-finite, or out-of-`[0,1]` CPU load ratios. If the implementation provides a negative value, do not display a negative percentage or treat `-1` as "-100% CPU".

The program only reads information; it does not set up a JMX remote agent, open any network ports, or require file write permissions.

## 10. Printing Raw Values for Exporting Metrics

The demo uses statuses so stdout is easy to compare. In operational applications, you need the **actual numbers**:

~~~java
static String toMiB(long bytes) {
    if (bytes < 0) return "N/A";
    return String.format(java.util.Locale.ROOT,
            "%.2f MiB", bytes / (1024.0 * 1024.0));
}

static String toPercent(double ratio) {
    if (!Double.isFinite(ratio) || ratio < 0 || ratio > 1) {
        return "N/A";
    }
    return String.format(java.util.Locale.ROOT,
            "%.1f%%", ratio * 100.0);
}
~~~

These are **two helper methods** that can be placed in the same class as `main`. The output is human-readable strings; if sending to a telemetry system, keep **numeric byte values or 0..1 ratios** and attach unit labels via the metric system's schema.

Usage example:

~~~java
System.out.println("os-memory=" +
        toMiB(os.getTotalMemorySize()));
System.out.println("free-memory=" +
        toMiB(os.getFreeMemorySize()));
System.out.println("cpu-load=" +
        toPercent(os.getCpuLoad()));
System.out.println("jvm-cpu-load=" +
        toPercent(os.getProcessCpuLoad()));
~~~

This snippet assumes `os` is the extended bean and the two helper methods are declared. **The printed numbers change over time**, so no fake "exact stdout" is provided for this section.

### Do Not Misread Units

- CPU load `0.5` means **50% by the CPU ratio metric**, not 0.5%.
- Memory getters return **bytes**, not KiB/MiB/MB.
- Process CPU time returns **nanoseconds**, not milliseconds.
- Load average **is not CPU percentage**; do not multiply by 100.
- `getAvailableProcessors()` is the number of processors available to the JVM, not necessarily the total physical cores on the host.
- Committed virtual memory is not RSS and not Java heap used.

When building dashboards, add `source=jvm`, `scope=process/environment`, and explicit units. Do not use a vague label like `memory` for all memory types.

## 11. Creating a Monitoring Loop: Sampling Instead of a One-Shot Snapshot

A single report describes **the moment it was taken**, not a trend. To detect rising CPU or memory pressure, you must observe multiple samples over time.

Structuring pattern:

~~~java
for (int i = 0; i < 5; i++) {
    double processLoad = os.getProcessCpuLoad();
    long freeMemory = os.getFreeMemorySize();

    // Send metrics with timestamp, source, and unit.
    // Do not record negative values as valid CPU percentages.
    if (processLoad >= 0 && Double.isFinite(processLoad)) {
        exportCpuRatio(processLoad);
    }
    if (freeMemory >= 0) {
        exportFreeMemoryBytes(freeMemory);
    }

    Thread.sleep(1000);
}
~~~

This is an **illustrative code snippet**:

- `os` is the obtained bean.
- `exportCpuRatio/exportFreeMemoryBytes` are metric-system functions, not built into the JDK.
- The enclosing method must handle or declare `InterruptedException`.
- The 1-second value is just an illustrative interval; choose a sampling frequency based on actual needs and overhead.

Design considerations:

1. **Explicit timestamps**: record the sampling time, and do not assume getters come from the same atomic instant.
2. **Rate-limiting**: unbounded tight polling creates overhead and noise.
3. **Unavailable values**: store N/A/missing sample per contract, never substitute 0.
4. **Distinct scopes**: process CPU load versus environment CPU load are two separate series.
5. **Startup**: the first few samples may lack sufficient history; do not alert on a single initial sample.
6. **Configuration changes**: `getAvailableProcessors()` and container limits can change while the app runs.
7. **Thread safety**: if multiple consumers call CPU metrics simultaneously, they can affect the observation window.
8. **Long-term monitoring**: use a proper telemetry pipeline, retention policy, and access controls instead of printing detailed diagnostics to public consoles.

### Alerts Should Follow Stable Rules

Do not fire a "CPU high" alert just because `getProcessCpuLoad() > 0.8` **a single time**. Use multiple samples, duration, and workload context; combine with JVM GC, request latency, queue depth, and container metrics.

High CPU does not automatically mean the JVM is out of heap; high swap does not prove the Java application is the cause. Read metrics in context.

## 12. JVM in a Container or VM: Do Not Assume Metrics Represent the Whole Host

The Javadoc describes the operating environment as possibly being:

- A native operating system.
- A virtualized operating system environment.
- A container-managed environment.

This is especially important with Docker, Kubernetes, or PaaS. If a process has its own CPU quota or memory limit, metrics from the runtime/JDK must be interpreted according to the **limits exposed to the JVM and operating system**.

Several principles:

- **Do not equate** `getTotalMemorySize()` with the physical RAM capacity of the node.
- **Do not equate** `getAvailableProcessors()` with the number of hardware cores on the server.
- **Do not compare** a containerized app's CPU ratio directly with the node's CPU ratio without checking scopes and quotas.
- **Do not claim** every JDK/vendor/cgroup version reports container metrics identically; reporting behavior depends on the runtime, OS, cgroup configuration, and JVM options.
- When investigating OOMKilled, CPU throttling, or container limits, include **metrics provided by the container runtime/orchestrator**; OperatingSystemMXBean does not cover all cgroup details.
- When distributing a custom runtime via `jlink`, ensure `jdk.management` is included if the app needs the extended API.

A `getTotalMemorySize()` call can return a valid value under the Java API yet **mean something different from what an administrator assumes** if it is reporting host memory instead of container memory or vice versa. Dashboards must state the observation scope clearly.

## 13. Comparison with Other Java Metrics APIs

| Need | Appropriate API | Why |
| --- | --- | --- |
| OS name, architecture, processor count, load average | `java.lang.management.OperatingSystemMXBean` | Standard interface, minimal JDK coupling |
| JVM/process CPU ratio, environment CPU ratio | **`com.sun.management.OperatingSystemMXBean`** | Extension in `jdk.management` |
| Cumulative process CPU time | `getProcessCpuTime()` or another suitable API | Tracks cumulative process CPU |
| Heap used/committed/max | `MemoryMXBean.getHeapMemoryUsage()` | Scoped to the **JVM heap** |
| GC count and GC time | `GarbageCollectorMXBean` | GC diagnostics |
| JVM threads and deadlocks | `ThreadMXBean` | Thread analysis |
| Direct/mapped buffer pools | `BufferPoolMXBean` | NIO-related buffer memory |
| Open file descriptor count on Unix | `com.sun.management.UnixOperatingSystemMXBean` | Platform-specific extension; not present on all OSes |
| Cgroup, node CPU, RSS, detailed IO throttling | Appropriate OS/container monitoring tools or agents | Metrics not directly provided by every MXBean |

Do not force `OperatingSystemMXBean` to answer questions outside its role. For example, to find a heap leak, inspect `MemoryMXBean` and GC/allocation data rather than looking only at `getFreeMemorySize()`.

### UnixOperatingSystemMXBean Is Only a Conditional Extension

On supported platforms, `UnixOperatingSystemMXBean` provides `getOpenFileDescriptorCount()` and `getMaxFileDescriptorCount()`. Always guard its use:

~~~java
if (os instanceof com.sun.management.UnixOperatingSystemMXBean unix) {
    System.out.println("open-fd=" +
            unix.getOpenFileDescriptorCount());
}
~~~

This is a **code snippet**. Never apply this cast unconditionally on Windows. The file descriptor count reported by the OS/JDK differs from concepts such as connection count or Java stream count.

## 14. Using Modules in Modular Applications or Custom Runtimes

### 14.1. Applications with module-info.java

If the application is a Java module:

~~~java
module com.example.monitor {
    requires java.management;
    requires jdk.management;
}
~~~

This is a **`module-info.java` snippet**, assuming module source `com.example.monitor`. Because `jdk.management` transitively requires `java.management`, code in the module can use `ManagementFactory` and the extension; add `requires java.management` only when you want to express the direct dependency per project conventions.

Do not habitually add `opens com.example.monitor to jdk.management`: reading public MXBean getters **does not require opening application packages for reflection**.

### 14.2. Classpath Apps and --add-modules

For the demo in Section 9, the explicit commands are:

~~~bash
javac --release 17 --add-modules jdk.management ExtendedOsMxBeanDemo.java
java --add-modules jdk.management ExtendedOsMxBeanDemo
~~~

On a full JDK, `--add-modules` is often unnecessary when the module is in the default root modules for the classpath runtime, but specifying it explicitly makes the dependency clear. Do not solve a missing-module error with `--add-exports java.base/sun...`: that accesses an **internal API** unnecessarily.

### 14.3. Runtimes Built with jlink

If the application is packaged with a minimal runtime image, verify the module is in the image:

~~~bash
jlink --add-modules java.base,jdk.management \
      --output monitor-runtime
~~~

This is an **illustrative command**, requiring a JDK with `jlink`, the needed modules, and filesystem permissions. `jlink` automatically links transitive dependencies of the root modules. If the native launcher was not stripped, you can inspect it with:

~~~bash
monitor-runtime/bin/java --list-modules
~~~

In heavily stripped runtimes or those built with `--strip-native-commands`, `bin/java` may be absent; check the `release` file/build toolchain and run the app image to verify.

**Do not claim the app runs on any minimal "JRE":** if the runtime lacks `jdk.management`, importing the extension class can trigger `ClassNotFoundException` or class/module linkage errors before your code ever reaches `instanceof`. Resolve module dependencies at **build/packaging time**, not solely at runtime.

## 15. JMX, Monitoring Tools, and Security

Platform MXBeans are registered in the **platform MBeanServer**, obtainable via:

~~~java
javax.management.MBeanServer server =
        ManagementFactory.getPlatformMBeanServer();
~~~

This is a code snippet with `ManagementFactory` imported. The ObjectName associated with OperatingSystemMXBean is:

~~~text
java.lang:type=OperatingSystem
~~~

JMX/JConsole/Java Mission Control tools or observability agents can read metadata/attributes through the appropriate Java management mechanisms.

**Important:** calling `ManagementFactory.getOperatingSystemMXBean()` in the **same process** does not automatically open a remote JMX port. Remote JMX access from another host involves **separate remote connector configuration**, network connectivity, and security controls.

When enabling remote monitoring:

- Grant access only to authorized administrators/agents.
- Enable authentication and encryption (TLS) according to JDK guidelines and infrastructure policy; never expose an unauthenticated JMX RMI port just to view CPU.
- Enforce firewall, network policy, credentials, certificates, and user permissions.
- Avoid writing unnecessary OS/version/architecture details, internal paths, and diagnostic metadata to public logs.
- Evaluate polling frequency and metric storage/retention costs per policy.

When you only need to read the CPU/memory of the **JVM itself**, calling the MXBean directly in-process is simpler and presents a smaller attack surface than enabling a remote management endpoint.

## 16. Common Pitfalls to Avoid

| Misconception or Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Importing only `java.lang.management.OperatingSystemMXBean` and calling `getCpuLoad()` | The standard API does not define the extended methods | Use `com.sun.management.OperatingSystemMXBean` from `jdk.management` |
| Casting directly to the extension without checking | Other runtimes may not implement the extension | Use `instanceof` or checked bean retrieval |
| Using old names for CPU load | Old names have been deprecated since Java 14 | Use **`getCpuLoad()`** |
| Using old names for total/free physical memory | Old names have been deprecated since Java 14 | Use **`getTotalMemorySize()/getFreeMemorySize()`** |
| Displaying CPU `0.5` as "0.5%" | 0.5 is a ratio | Multiply by 100 to display 50% |
| Displaying CPU `-1` as "-100%" | Negative values mean unavailable | Display N/A/missing |
| Treating `getSystemLoadAverage() = -1` as a JVM failure | Many OSes do not provide load average | Handle missing data without raising false errors |
| Treating a single CPU load call as an exact instantaneous point | It is recent usage over its own observation window | Poll periodically and interpret as a time series |
| Treating CPU time nanoseconds as milliseconds | Off by a factor of 10^6 | Store as ns; convert units deliberately |
| Treating process CPU load as the CPU of one Java thread | Process scope includes multiple threads | Use ThreadMXBean or a profiler for per-thread detail |
| Reading free memory and calling it free Java heap | OS/environment memory differs from JVM heap | Use MemoryMXBean for heap |
| Reading committed virtual memory and calling it RSS | Virtual commit differs from resident memory | Use OS metrics if RSS is needed |
| Assuming total memory always equals host RAM | JVM may be running in a container/VM | State scope clearly and cross-check cgroup/OS |
| Taking swap delta and claiming the JVM used that much | Swap metrics have environment scope, not process-only | Use appropriate process/container metrics |
| Dividing `(total-free)/total` without validation | Total may be invalid/0 and snapshots may skew | Validate each value and metric meaning |
| Opening remote JMX without authentication/encryption | Leaks monitoring data and expands attack surface | Use TLS/auth/network controls |
| Omitting `jdk.management` from a jlink image | Code depends on this interface | Ensure the module is linked into the runtime |
| Polling getters continuously to increase "accuracy" | Tight polling can cause overhead and noise | Choose a purposeful interval |

## 17. Measurement and Verification Workflow in Production

### Step 1 — Ask a Clear Question

For example: "Is the JVM experiencing CPU throttling under high load?" or "How much free memory does the container environment report?" Do not start with a dashboard containing every getter without explaining scopes.

### Step 2 — Choose a Metric with the Right Scope

- Choose `getProcessCpuLoad()` to observe the JVM's own CPU.
- Choose `getCpuLoad()` to observe the environment's CPU.
- Choose `getProcessCpuTime()` for cumulative CPU time.
- Choose `getTotalMemorySize()/getFreeMemorySize()` for environment memory.
- Choose `MemoryMXBean` for heap.
- Choose container/OS agents for RSS/cgroup throttling when needed.

### Step 3 — Check Availability

Treat every negative CPU ratio metric as **unavailable**, never substituting 0. For `getProcessCpuTime()` and `getCommittedVirtualMemorySize()`, handle `-1` per Javadoc. For other metrics, follow the corresponding contract of the target JDK.

### Step 4 — Standardize Units and Frequency

Specify CPU ratio 0..1 vs percent 0..100, memory bytes vs MiB, CPU time ns vs seconds; choose an appropriate polling interval.

### Step 5 — Test on the Target Environment

Test on the actual JDK/vendor, OS, container, CPU quota, and memory limit configuration. In particular, test `getSystemLoadAverage` when unsupported; avoid assuming Linux test results guarantee identical data on Windows.

### Step 6 — Correlate with Other Metrics

Combine request latency, throughput, GC pauses, heap usage, CPU throttling, queue depth, and OS/container metrics to avoid misattributing root causes.

### Step 7 — Operate Securely

Avoid exposing unnecessary system information; secure JMX remote endpoints and metric stores; define appropriate alert and retention policies.

## 18. Practice Exercises and Answers

### Exercise 1 — Choosing the Right Interface

**Task:** Call `getProcessCpuLoad()`. Does the standard `java.lang.management.OperatingSystemMXBean` interface have this method?

**Answer:** No. It belongs to **`com.sun.management.OperatingSystemMXBean`** in `jdk.management`. You can obtain the standard bean and check `instanceof`, or retrieve the platform bean using the extended interface.

### Exercise 2 — Converting CPU Ratio

`getProcessCpuLoad()` returns `0.125`. The dashboard needs a percentage.

**Answer:** `0.125 × 100 = 12.5%`. If the getter returns a negative value, display N/A; do not convert it into a negative percentage.

### Exercise 3 — Distinguishing CPU Load and Load Average

`getSystemLoadAverage()` returns `2.5`. Does that mean "250% CPU usage"?

**Answer:** No. Load average reflects OS load/queuing and is not a 0..1 ratio like `getCpuLoad()`. Interpret it alongside processor count and OS specifics.

### Exercise 4 — Process CPU Time

Two `getProcessCpuTime()` samples taken 1 wall-clock second apart have a CPU time delta of 2 seconds.

**Answer:** This can be valid if multiple threads run across multiple cores. Cumulative CPU time is not the wall-clock time of a single thread.

### Exercise 5 — OS Memory and Heap

`getTotalMemorySize()` reports 8 GiB, while Java max heap is 1 GiB. Is that wrong?

**Answer:** Not necessarily. The two metrics have **different scopes**: environment memory versus max heap; there are also native memory, metaspace, page cache, and other processes.

### Exercise 6 — Single MXBean in a Container

A service in Kubernetes needs exact cgroup memory pressure and CPU throttling. Does `OperatingSystemMXBean` provide all of that data?

**Answer:** Not guaranteed. Use it for the OS/JVM view, combined with container runtime/cgroup/orchestrator metrics for specific requirements.

### Exercise 7 — Unavailable Values

`getSystemLoadAverage()` on Windows returns `-1`, and `getProcessCpuLoad()` at startup can also be negative.

**Answer:** Store **N/A/missing**, do not record 0, and do not trigger error alerts from a single missing sample.

### Exercise 8 — App Image Missing a Module

A modular application with `requires jdk.management` is run in a minimal runtime lacking that module.

**Answer:** The runtime must be rebuilt with `jdk.management` and its dependencies. Do not try to use `--add-exports` to work around a missing module.

### Exercise 9 — Verifying on a Current JDK

Compile and run `ExtendedOsMxBeanDemo.java` with the commands in Section 9. Observe:

- The module name is `jdk.management`.
- The ObjectName is `java.lang:type=OperatingSystem`.
- Processors are at least 1.
- The `*-status` lines reflect real data; do not assume every OS populates all of them.
- Try printing raw values per Section 10 and explain why there is **no universal stdout** for CPU/memory.

## 19. Knowledge Checklist

1. Distinguish the **standard interface** and **extended interface** despite having the same simple name.
2. Know that the `com.sun.management` package resides in the `jdk.management` module.
3. Use only current getters instead of the names deprecated since Java 14.
4. Know that `getCpuLoad/getProcessCpuLoad` return a **0..1 ratio or a negative value**, not a direct percentage.
5. Know that `getProcessCpuTime` returns **ns**, not wall-clock time.
6. Know that `getSystemLoadAverage` is load average, **not CPU percentage**.
7. Know that total/free memory differs from Java heap and may depend on container limits.
8. Know that swap metrics do not apply exclusively to the JVM.
9. Know that committed virtual memory is not equivalent to RSS.
10. Know how to handle missing metrics per Javadoc without replacing them with 0.
11. Know that the module must be included in a `jlink` runtime if the app depends on the extension.
12. Know how to secure JMX when using remote monitoring.
13. Know to test on real JDK/OS/container targets and not expect fixed stdout for dynamic metrics.

## 20. Current Official Documentation

- [Oracle JDK 25 — com.sun.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): authoritative source for CPU ratios, CPU time, total/free memory, swap, committed virtual memory, and methods deprecated since Java 14.
- [Oracle JDK 17 — com.sun.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): verify API names and availability on Java 17+.
- [Oracle JDK 25 — java.lang.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html): standard interface, OS name/arch/version, availableProcessors, and system load average.
- [Oracle JDK 25 — Module jdk.management](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/module-summary.html): defines the module containing `com.sun.management` and transitive `java.management` dependency.
- [Oracle JDK 25 — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): `getOperatingSystemMXBean`, `getPlatformMXBean`, and platform MBeanServer.
- [Oracle JDK 25 — MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): JVM heap/non-heap metrics, distinct from OS memory.
- [Oracle JDK 25 — UnixOperatingSystemMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/UnixOperatingSystemMXBean.html): file descriptor count on supported platforms.
- [Oracle JDK 17 — Monitoring and Management Using JMX](https://docs.oracle.com/en/java/javase/17/management/monitoring-and-management-using-jmx-technology.html): monitoring practices and authentication/encryption requirements when enabling remote JMX.