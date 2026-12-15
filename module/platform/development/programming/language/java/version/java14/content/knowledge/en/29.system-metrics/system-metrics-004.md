# getFreeMemorySize() and getTotalMemorySize() — Reading System Environment Memory Metrics

## 1. Meaning and Scope of the Two Methods

The **System Metrics** topic in Java 14 introduces two APIs on the `com.sun.management.OperatingSystemMXBean` interface:

- **`long getFreeMemorySize()`**: returns the amount of **free** memory in the operating environment where the JVM runs, in **bytes**.
- **`long getTotalMemorySize()`**: returns the **total amount of memory** of that environment, in **bytes**.

Both carry **`Since: 14`** in Javadoc and remain present in JDK 17, 25, and 26. The interface lives in the JDK's **`jdk.management`** module and is a **documented public extension**, not an internal implementation class requiring reflection.

The phrase **"operating environment"** is crucial. A JVM may run on a physical operating system, a virtual machine, or a container. The result may reflect resources visible inside that environment, **not necessarily always the host's physical RAM**. And these are **not Java heap metrics**.

These two methods replace the older names `getFreePhysicalMemorySize()` and `getTotalPhysicalMemorySize()`, which have been **deprecated since Java 14**. Use only the two new names in modern code; the old names are mentioned for recognition and replacement, not as legacy APIs to learn how to use.

### Lesson Objectives

1. Know the correct interface and module, and how to retrieve the platform MXBean via `ManagementFactory`.
2. Understand that returned values are `long` in **bytes**, how to convert to MiB/GiB, and how to compute ratios.
3. Distinguish system memory, Java heap, process RSS, swap, and virtual memory.
4. Understand the effects of VMs, containers/cgroups, and resource limits.
5. Recognize that live data changes over time and calling both methods **does not produce an atomic snapshot**.
6. Write, compile, and run a Java 17+ program combining deterministic sample inputs and variable live machine metrics.
7. Avoid using the metric as an allocation-success guarantee or sizing `-Xmx` without accounting for native memory.
8. Organize production measurement and alerting with consistent units, scopes, and policies.

## 2. Exact Interface: com.sun.management, Not java.lang.management

The name `OperatingSystemMXBean` appears in two packages:

| Interface | Module | Role |
|---|---|---|
| `java.lang.management.OperatingSystemMXBean` | `java.management` | Base API: `getName`, `getArch`, `getVersion`, `getAvailableProcessors`, `getSystemLoadAverage` |
| **`com.sun.management.OperatingSystemMXBean`** | **`jdk.management`** | Extension providing **`getFreeMemorySize()`** and **`getTotalMemorySize()`**, plus CPU/swap/virtual-memory metrics |
| `java.lang.management.MemoryMXBean` | `java.management` | Observes **heap** and **non-heap** memory managed by the JVM |

If you declare the variable using the base interface:

~~~java
java.lang.management.OperatingSystemMXBean basic =
        java.lang.management.ManagementFactory.getOperatingSystemMXBean();

// basic.getFreeMemorySize(); // Does not compile: base interface lacks this method.
~~~

This is an illustrative snippet with the invalid line commented out. The reason is that the **compile-time type** of `basic` lacks the requested member. Do not work around this with internal reflection or blind casting.

### Recommended Bean Retrieval

~~~java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;

OperatingSystemMXBean os =
        ManagementFactory.getPlatformMXBean(
                OperatingSystemMXBean.class);
if (os != null) {
    long totalBytes = os.getTotalMemorySize();
    long freeBytes = os.getFreeMemorySize();
}
~~~

This snippet sits inside a Java method. `getPlatformMXBean(Class<T>)` retrieves the exact platform-management interface you want and **can return `null`** when no matching implementation exists. This is the right approach for modern JDK applications with the `jdk.management` module.

A second approach is `ManagementFactory.getOperatingSystemMXBean()` followed by a check:

~~~java
java.lang.management.OperatingSystemMXBean base =
        ManagementFactory.getOperatingSystemMXBean();

if (base instanceof com.sun.management.OperatingSystemMXBean ext) {
    long total = ext.getTotalMemorySize();
    long free = ext.getFreeMemorySize();
}
~~~

Pattern matching `instanceof` was introduced in Java 16 and is stable in Java 17. This check prevents `ClassCastException` if the application runs on a JVM that does not provide the extension.

### Is the `jdk.management` Module Always Available?

On a full JDK supporting the interface, **yes**. However, a custom runtime built with `jlink` may intentionally exclude this module. For JPMS applications:

~~~java
module example.memory.monitor {
    requires java.management;
    requires jdk.management;
}
~~~

This is an **illustrative `module-info.java`**; compiling a full modular application requires matching module layout, source packages, and module path. The standalone program in Section 6 runs on the **classpath** and needs no `module-info.java`. Never use `--add-opens` or code accessing private implementation classes to call this public extension.

## 3. Returns `long`, Always in Bytes

Both methods return a `long` representing bytes; they do not return MiB, GiB, or percentages.

~~~java
long total = os.getTotalMemorySize();
long free  = os.getFreeMemorySize();
~~~

For display purposes, distinguish these units:

| Unit | Equivalent in Bytes | Appropriate When |
|---|---:|---|
| Byte (B) | 1 | Storing raw metrics or JSON payloads |
| KiB | 1,024 | Small capacity figures |
| MiB | 1,048,576 | Memory dashboards |
| GiB | 1,073,741,824 | Total memory |
| MB (decimal) | 1,000,000 | Use only when source defines decimal MB |
| GB (decimal) | 1,000,000,000 | Do not confuse with GiB |

Example:

~~~java
double totalMiB = total / (1024.0 * 1024.0);
double freeGiB  = free / (1024.0 * 1024.0 * 1024.0);
~~~

Using `1024.0` performs floating-point division. Writing `total / 1024 / 1024` using integer division discards the fractional part before formatting. Never convert bytes into MiB and arbitrarily label them `MB`.

### Calculating Environment Memory Used

Given a valid sample pair where `total > 0` and `0 <= free <= total`:

~~~text
usedBytes       = totalBytes - freeBytes
freePercent     = 100.0 * freeBytes / totalBytes
usedPercent     = 100.0 * usedBytes / totalBytes
totalMiB        = totalBytes / 1_048_576.0
usedGiB         = usedBytes / 1_073_741_824.0
~~~

This is an **estimate of non-free memory in the environment**, **not** what the Java process alone has consumed. The operating system, other processes, and caches can all contribute to that value.

**Fixed-number example:**

~~~text
total = 8 GiB
free = 2 GiB
used = 6 GiB
usedPercent = 75.0%
freePercent = 25.0%
~~~

Do not confuse these example numbers with the capacity of the machine you are studying on.

### Avoiding Overflow When Computing Ratios

~~~java
double usedPct = (total - free) * 100.0 / total;
~~~

Promote to `double` **before multiplying**. Writing `(total-free)*100/total` performs `long` multiplication and could overflow before division. Compute percentages only when **`total` is positive and both values are valid**.

## 4. Environment Total and Free Differ from JVM Heap Memory

Distinguish the following:

~~~java
// Operating system / VM / container as observed:
long systemTotal = os.getTotalMemorySize();
long systemFree  = os.getFreeMemorySize();

// Java heap memory managed by the JVM:
Runtime runtime = Runtime.getRuntime();
long heapCurrentTotal = runtime.totalMemory();
long heapFree = runtime.freeMemory();
long heapMaximum = runtime.maxMemory();
~~~

These `Runtime` numbers **do not** describe total/free host RAM. `Runtime.totalMemory()` is the heap currently available for objects; `Runtime.freeMemory()` is the estimated free portion within that heap; `Runtime.maxMemory()` reflects the maximum amount the JVM will attempt to allocate for the heap.

Or using `MemoryMXBean`:

~~~java
java.lang.management.MemoryUsage heap =
        java.lang.management.ManagementFactory
                .getMemoryMXBean()
                .getHeapMemoryUsage();

long heapUsed = heap.getUsed();
long heapCommitted = heap.getCommitted();
long heapMax = heap.getMax();
~~~

`heapUsed` is the portion of the **JVM heap** currently in use as reported by GC/JVM, not process RSS; `heapCommitted` is memory committed by the JVM for the heap. Java also uses metaspace, code cache, native buffers, thread stacks, JIT/JNI, GC structures, and other off-heap regions.

### Metric Selection Table

| Question | Appropriate Metric/API |
|---|---|
| How much memory is free in the environment? | `OperatingSystemMXBean.getFreeMemorySize()` |
| What is the total memory of the environment? | `OperatingSystemMXBean.getTotalMemorySize()` |
| How much Java heap is currently in use? | `MemoryMXBean.getHeapMemoryUsage().getUsed()` |
| How much heap is committed? | `MemoryUsage.getCommitted()` |
| What is the JVM heap limit? | `Runtime.maxMemory()` or `MemoryUsage.getMax()` if defined |
| How much RSS does the Java process occupy? | Platform-specific native/OS/process-level metrics |
| How much swap does the machine have left? | `getFreeSwapSpaceSize()` and `getTotalSwapSpaceSize()` |
| Process committed virtual memory? | `getCommittedVirtualMemorySize()` |
| How much memory is the container using? | Container/cgroup metrics, cross-checked with MXBean |

### Why You Cannot Use Free System Memory to Predict OOM

A Java application constrained with `-Xmx512m` on a 16 GiB RAM machine can still hit a heap `OutOfMemoryError` even with plenty of free OS memory. Conversely, excessive native allocations/JNI/direct buffers can cause the JVM to hit container or OS limits while the heap is not yet full. `getFreeMemorySize()` does not capture all of these bounds.

**Never treat free environment memory as a guarantee that allocation will succeed.** Between reading the number and allocating memory, other processes and the JVM may consume memory; relying solely on a snapshot to decide whether to allocate introduces a `time-of-check/time-of-use` race.

## 5. A JVM May Run on a Host, VM, or Container

The `OperatingSystemMXBean` Javadoc states explicitly that the JVM's environment can be a native OS, virtualized OS, or **container-managed environment**. On OpenJDK/HotSpot builds that support and enable container awareness—especially with Linux **cgroups**—metrics can reflect container limits rather than total host RAM.

Example:

~~~text
Host:              64 GiB RAM
Container limit:    4 GiB RAM
JVM running in container with recognized resource limits
~~~

When the JVM properly observes the container limit, `getTotalMemorySize()` **may** be close to 4 GiB instead of 64 GiB. However, **do not claim all JDKs/OSes/containers return the exact limit**: results also depend on JDK vendor/build, container support flags, cgroup version, exposed resources, and platform behavior.

### Differences Between Host RAM and Container Memory

- **Host RAM:** full physical memory of the server.
- **VM memory:** memory visible to the virtual machine's guest OS.
- **Container limit:** quota/cap potentially enforced on the process group.
- **JVM heap max:** limit set by JVM/GC/`-Xmx`.
- **Memory available:** some operating systems define reclaimable memory differently from "free" under a specific metric's definition.

Do not mix these scopes on one chart without labels. On Kubernetes or Docker, compare against container/cgroup metrics and JVM configuration rather than assuming `getTotalMemorySize()` is obviously host RAM.

### Container Awareness Does Not Replace `-Xmx` Tuning

Even when total reflects the container limit, the JVM still needs memory outside the heap. Setting the heap close to the entire limit can get the process OOM-killed due to direct buffers, stacks, class metadata, native code, or other memory. To budget container memory, account for **heap + non-heap/native + auxiliary process memory + safety headroom**.

## 6. Complete Java 17+ Example, Compiled and Tested

The following program has **two parts**: a synthetic example with fixed 8 GiB / 2 GiB inputs to test the formulas, and a section reading **live values** on the running machine via `OperatingSystemMXBean`. The live section validates value ranges before computing percentages, since sources can change between reads.

Save file **`SystemMemoryMetricsDemo.java`**:

~~~java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.Locale;

public final class SystemMemoryMetricsDemo {
    private static final long MIB = 1024L * 1024L;
    private static final long GIB = 1024L * MIB;

    record MemorySample(long totalBytes, long freeBytes) {
        boolean valid() {
            return totalBytes > 0
                    && freeBytes >= 0
                    && freeBytes <= totalBytes;
        }

        long usedBytes() {
            if (!valid()) {
                throw new IllegalStateException("invalid sample");
            }
            return totalBytes - freeBytes;
        }

        double usedPercent() {
            return usedBytes() * 100.0 / totalBytes;
        }
    }

    public static void main(String[] args) {
        MemorySample example =
                new MemorySample(8L * GIB, 2L * GIB);

        System.out.printf(Locale.ROOT,
                "example.usedGiB=%.2f%n",
                example.usedBytes() / (double) GIB);
        System.out.printf(Locale.ROOT,
                "example.usedPercent=%.1f%%%n",
                example.usedPercent());

        OperatingSystemMXBean os =
                ManagementFactory.getPlatformMXBean(
                        OperatingSystemMXBean.class);
        if (os == null) {
            System.out.println("environment=not-supported");
            return;
        }

        long total = os.getTotalMemorySize();
        long free = os.getFreeMemorySize();
        MemorySample sample = new MemorySample(total, free);

        if (!sample.valid()) {
            System.out.println("environment=invalid-or-changing-sample");
            return;
        }

        System.out.println("environment=available");
        System.out.printf(Locale.ROOT,
                "environment.totalMiB=%.1f%n",
                total / (double) MIB);
        System.out.printf(Locale.ROOT,
                "environment.freeMiB=%.1f%n",
                free / (double) MIB);
        System.out.printf(Locale.ROOT,
                "environment.usedPercent=%.1f%%%n",
                sample.usedPercent());

        MemoryUsage heap = ManagementFactory
                .getMemoryMXBean()
                .getHeapMemoryUsage();
        System.out.printf(Locale.ROOT,
                "jvm.heapUsedMiB=%.1f%n",
                heap.getUsed() / (double) MIB);
    }
}
~~~

Run with JDK 17+ having the `jdk.management` module:

~~~bash
javac --release 17 SystemMemoryMetricsDemo.java
java SystemMemoryMetricsDemo
~~~

This program **compiled with `javac --release 17` and ran successfully**. `record` has been a stable feature since Java 16 and requires no preview flags.

### Always-Deterministic Stdout Portion

~~~text
example.usedGiB=6.00
example.usedPercent=75.0%
~~~

Because the synthetic inputs `total=8 GiB, free=2 GiB` never change, these two lines do not depend on the OS or execution time.

### Example Stdout from a Real Run

~~~text
example.usedGiB=6.00
example.usedPercent=75.0%
environment=available
environment.totalMiB=130835.2
environment.freeMiB=57447.5
environment.usedPercent=56.1%
jvm.heapUsedMiB=0.0
~~~

**Note:** This is **one run on a test environment**, not stdout you can predict identically on every machine. The lines `environment.totalMiB`, `environment.freeMiB`, `environment.usedPercent`, and `jvm.heapUsedMiB` vary with the machine/JDK/container and sampling instant. If the bean is not provided, the program prints `environment=not-supported` and exits; if the pair violates validation checks, it prints `environment=invalid-or-changing-sample` and exits.

### Detailed Program Explanation

**1. Creating a compact, immutable `MemorySample`**

`record MemorySample(long totalBytes, long freeBytes)` holds two `long` values. `valid()` accepts only `totalBytes > 0` and `0 <= freeBytes <= totalBytes`. `usedBytes()` refuses to compute on invalid samples. This is **program-level defensive validation**, not a claim that the API itself must return negative sentinels when unsupported.

**2. Using `Locale.ROOT` for testable output**

`System.out.printf(Locale.ROOT, ...)` preserves `.` as the decimal separator, avoiding comma decimals on systems with other locales. `%%` in the format string prints a literal percent sign; `%n` emits a platform-appropriate newline.

**3. Retrieving the platform MXBean accurately**

~~~java
OperatingSystemMXBean os =
        ManagementFactory.getPlatformMXBean(
                OperatingSystemMXBean.class);
~~~

Do not use the base interface and expect the new methods, nor perform unchecked casts.

**4. Computing on a valid snapshot**

~~~java
long total = os.getTotalMemorySize();
long free = os.getFreeMemorySize();
MemorySample sample = new MemorySample(total, free);
~~~

These two reads **have no atomic snapshot guarantee**. If `free > total` or `total` is non-positive, the example avoids printing a bogus percentage and instead reports an abnormal state.

**5. Distinguishing heap usage from environment memory**

~~~java
MemoryUsage heap = ManagementFactory
        .getMemoryMXBean()
        .getHeapMemoryUsage();
~~~

The JVM's own heap may be tiny even when tens of GiB of environment memory are in use by other processes and caches. That is why `jvm.heapUsedMiB` is printed alongside `environment.*`.

### Why Not Hardcode "Host RAM" in Tests?

Because both methods observe a **live system**. A good test separates **pure computation** (synthetic inputs, deterministic output) from **environment observation** (dynamic output). Asserting that total or free memory equals a hardcoded constant makes tests non-portable and prone to false failures in CI/containers.

## 7. Defensive Measures and Edge Cases

### 7.1. Negative Values or Zero Total

The Javadoc for both methods succinctly states "returns amount of ... in bytes", **without documenting `-1` as an unsupported sentinel like `getCommittedVirtualMemorySize()`**. Even so, programs should still verify `total > 0` and `0 <= free <= total` to handle unusual environments, faulty sources, or skewed sample pairs.

Do not publish bogus metrics if data is invalid; emit an unavailable/inconsistent status and retry per monitoring policy.

### 7.2. Changes Between Two Reads

~~~java
long total = os.getTotalMemorySize();
long free = os.getFreeMemorySize();
~~~

These are **two separate observations**, not one transaction. Container limits can change, and OS free memory fluctuates rapidly due to other processes; when timing precision matters, attach sampling timestamps, read both values close together, and validate consistency.

### 7.3. Do Not Blindly "Clamp" Anomalous Numbers

If `free > total`, code should not silently force `free=total` and report `used=0` without knowing why. Doing so hides mismatches and can make dashboards look falsely healthy. Re-sample and inspect raw metrics alongside JVM/OS details.

### 7.4. Understanding "Free" vs. "Available"

Operating systems measure memory in many ways: free pages, reclaimable cache, memory pressure, working set, host memory, or container memory. These two APIs refer to **free** memory of the environment observed by the JVM; there is no guarantee they match a specific column like Task Manager's "Available" or a specific field in `/proc/meminfo`.

### 7.5. Missing `jdk.management` Module

A stripped `jlink` runtime may lack `com.sun.management.OperatingSystemMXBean`. If an application has a hard dependency on it, include `jdk.management` in the runtime image at build time. An `if (os == null)` branch only handles **an unimplemented bean once the class is loaded**; it cannot recover if the runtime lacks the class/module at load time.

### 7.6. Do Not Use Free Memory to Guarantee Allocation

Do not write:

~~~java
if (os.getFreeMemorySize() > bytesNeeded) {
    // DO NOT conclude: new byte[(int) bytesNeeded] will definitely succeed.
}
~~~

This is an **anti-pattern**. Reasons: `-Xmx`, allocation type, process address space, OS/container limits, native memory, fragmentation, other processes, and time-of-check/time-of-use drift can all interfere. To bound workload, use proper resource management/queues/circuit-breakers informed by metrics, never a single snapshot comparison alone.

## 8. Sampling and Alerting in Production

These two metrics are well-suited for observing health and capacity, especially when recorded as **time series** and combined with heap/process/container metrics.

### Suggested Metric Naming (Illustrative)

| Metric | Unit | Source |
|---|---|---|
| `environment_memory_total_bytes` | byte | `getTotalMemorySize()` |
| `environment_memory_free_bytes` | byte | `getFreeMemorySize()` |
| `environment_memory_used_bytes` | byte | `total-free` when valid |
| `environment_memory_used_ratio` | 0 to 1 | `(total-free)/total` |
| `jvm_heap_used_bytes` | byte | `MemoryMXBean.getHeapMemoryUsage().getUsed()` |
| `jvm_heap_committed_bytes` | byte | `MemoryMXBean.getHeapMemoryUsage().getCommitted()` |
| `jvm_nonheap_used_bytes` | byte | `MemoryMXBean.getNonHeapMemoryUsage().getUsed()` |

These are **suggested names**, not mandatory Micrometer/OpenTelemetry/Prometheus standards. If your application already uses a metrics exporter, check its semantic conventions and avoid publishing duplicate values under conflicting names/labels.

### Metadata Accompanying Samples

When sending metrics to an observability system, store or label:

- JDK vendor/version/build.
- OS/architecture name, container or VM context, and container-awareness status.
- Workload/process/container ID (per telemetry policy).
- Timestamp and sampling period.
- Raw unit as **bytes**, never mixing MiB with MB.
- Missing-MXBean or invalid-sample status.

### Designing Reasonable Thresholds

Shutting down an application solely because `freePercent < 10%` may be inappropriate with OS page cache or containers. Good alerts rely on **multiple consecutive samples**, memory pressure, cgroup current/limit, JVM heap, GC activity, and business impact. Do not call `System.gc()` repeatedly just because the OS reports low free memory; that cannot free memory owned by other processes or all JVM native allocations.

### Avoid Overly Frequent Polling

Not every HTTP request needs to emit a new log/event from `getFreeMemorySize()`. Poll at a cadence sufficient for dashboards and alerts—such as every few seconds or tens of seconds as needed. OS figures can shift quickly, but excessive polling frequency adds overhead and observational noise.

## 9. Common Mistakes in Practice

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Importing `java.lang.management.OperatingSystemMXBean` | Lacks these two Java 14 methods | Use `com.sun.management.OperatingSystemMXBean` |
| Using `getFreePhysicalMemorySize()` | Deprecated since Java 14 | Switch to `getFreeMemorySize()` |
| Using `getTotalPhysicalMemorySize()` | Deprecated since Java 14 | Switch to `getTotalMemorySize()` |
| Assuming `com.sun.management` requires internal reflection | It is a documented JDK extension interface | Read `jdk.management` module Javadoc |
| Calling `Runtime.freeMemory()` for free system RAM | It measures JVM heap | Use OS MXBean |
| Calling `Runtime.totalMemory()` for total host RAM | It measures current heap | Use OS MXBean and verify scope |
| Treating `getTotalMemorySize()` as equal to `-Xmx` | Environment total memory differs from max heap | Track `Runtime.maxMemory()` separately |
| Treating `total-free` as Java process memory | May include OS/other processes/cache | Use process/JVM memory metrics |
| Labeling bytes as MiB | Off by more than a millionfold | Divide by `1_048_576.0` |
| Multiplying `long used*100` before dividing | Can overflow | Multiply by `100.0` |
| Dividing percentage by `total=0` | Invalid | Validate `total > 0` |
| Not checking `free > total` | Can produce negative percentages | Mark sample invalid |
| Hardcoding 16 GiB RAM in unit tests | Not portable | Fixed synthetic inputs + flexible live checks |
| Treating container cgroup as host memory | Different scopes | Cross-check container/host scope |
| Assuming all containers share identical semantics | Depends on JDK/OS/cgroup | Verify on target runtime |
| Concluding a memory leak from a single read | No trend data | Observe heap/GC/process over time |
| Missing `jdk.management` in a jlink image | Class/API may fail to load | Include module at build time |
| Printing without timestamp and unit | Hard to interpret | Use clear metric names/labels |
| Using free memory to promise no OOM on allocation | JVM/OS/native constraints still apply | Resource budgeting and testing |

## 10. Pre-Production Checklist

- [ ] Select the right `com.sun.management.OperatingSystemMXBean`.
- [ ] Ensure runtime has module `jdk.management` along with `java.management` as needed.
- [ ] Retrieve the bean via `ManagementFactory.getPlatformMXBean(...)` and handle absence.
- [ ] Use the two new Java 14 names, not the deprecated old names.
- [ ] Understand the `long` return unit is bytes.
- [ ] Label MiB/GiB using base 1024; do not confuse with MB/GB.
- [ ] When computing ratios, validate `total>0`, `free>=0`, and `free<=total`.
- [ ] Avoid integer multiplication that risks overflow.
- [ ] Know whether the environment is a host, VM, or container.
- [ ] Cross-check cgroup/container limits and JDK container awareness as needed.
- [ ] Do not treat two calls as an atomic snapshot.
- [ ] Do not treat `total-free` as RSS or process heap.
- [ ] Track heap/non-heap/native/process memory separately when diagnosing the JVM.
- [ ] Do not treat free memory as an allocation-success guarantee.
- [ ] Include timestamp, sampling interval, unit, and invalid/unavailable status.
- [ ] Test on the actual production JDK, OS, container, and Java runtime image.
- [ ] Base alert policies on multiple samples and correlated signals rather than one fixed number.

## 11. Knowledge Self-Check

**Question 1.** On which interface are `getFreeMemorySize()` and `getTotalMemorySize()` declared?

**Answer:** `com.sun.management.OperatingSystemMXBean` in module `jdk.management`, not the base interface of the same name in `java.lang.management`.

**Question 2.** Which Java version introduced these two methods?

**Answer:** **Java 14**, and they remain in Java 17/26. The old names containing `Physical` were deprecated in Java 14.

**Question 3.** What unit do both return?

**Answer:** **Bytes**, as `long`. For MiB, divide by `1_048_576.0`.

**Question 4.** Given `total=8 GiB`, `free=2 GiB`, what are `used` and `usedPercent`?

**Answer:** `used=6 GiB`, `usedPercent=75.0%`.

**Question 5.** Is `Runtime.getRuntime().freeMemory()` equal to `os.getFreeMemorySize()`?

**Answer:** No. The `Runtime` metric reflects free memory inside the JVM heap; the OS MXBean metric reflects the operating environment.

**Question 6.** If a JVM in a 4 GiB-limited container on a 64 GiB host returns total near 4 GiB, is the API broken?

**Answer:** Not necessarily. Container-aware OpenJDK can report the container limit as the environment's resource. Verify JDK/OS/cgroup behavior.

**Question 7.** Why is `total-free` not the Java process's RSS?

**Answer:** Because it is the total non-free memory of the environment, which can include the OS, other processes, and caches.

**Question 8.** If `free > total`, should you clamp `free` to `total` and report 0% used?

**Answer:** Do not mask anomalous data; mark the sample invalid, re-sample, and inspect the source/environment conditions.

**Question 9.** Does a large `getFreeMemorySize()` guarantee you can allocate a Java array of that size?

**Answer:** No; `-Xmx`, native/OS/container limits, GC, and changes after the measurement time all apply.

**Question 10.** Are calling `getTotal` and `getFree` an atomic snapshot?

**Answer:** No such guarantee exists. Values can change between the two calls.

**Question 11.** Can `ManagementFactory.getPlatformMXBean(...)` return `null`?

**Answer:** Yes, if the platform MXBean interface is not implemented. Additionally, if the runtime lacks `jdk.management` altogether, dependent code may fail to load, so build the runtime with the required modules.

**Question 12.** Does `MemoryMXBean.getHeapMemoryUsage().getUsed()` measure the same thing as `total-free`?

**Answer:** No. It measures JVM heap usage. The two metrics must be named separately and used within their own scopes.

**Question 13.** Why does the sample program print a fixed `example.usedGiB=6.00` while `environment.totalMiB` varies?

**Answer:** The `example` lines use synthetic numbers, whereas `environment` reads the live OS/VM/container memory at runtime.

**Question 14.** Is using these two APIs to automatically set `-Xmx` based on `total` sufficient?

**Answer:** No. The JVM also uses non-heap/native memory, faces container limits, and needs headroom for workload demands. Proper resource budgeting and thorough testing are required.

## 12. Official Documentation and Operational References

- [Oracle Java SE 17 — com.sun.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): both methods `Since: 14`, byte definitions, native/virtual/container environments.
- [Oracle Java SE 26 — com.sun.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): confirms both remain supported and the two old names are deprecated.
- [Oracle Java SE 17 — ManagementFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ManagementFactory.html): retrieving platform MXBeans and potential `null` return.
- [Oracle Java SE 17 — java.lang.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html): distinguishing the base interface.
- [Oracle Java SE 17 — MemoryMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap memory.
- [Oracle Java SE 17 — Runtime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html): `freeMemory()`, `totalMemory()`, `maxMemory()`.
- [Oracle Java SE 17 — MemoryUsage](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryUsage.html): heap used/committed/max.
- [Red Hat Developer — Java 17: OpenJDK container awareness](https://developers.redhat.com/articles/2022/04/19/java-17-whats-new-openjdks-container-awareness): how OpenJDK observes resource limits in Linux containers/cgroups.

**Summary:** `getFreeMemorySize()` and `getTotalMemorySize()` on `com.sun.management.OperatingSystemMXBean` (Java 14+) measure **free/total memory of the JVM's operating environment** in **bytes**. Convert units accurately, verify host/VM/container scope, validate samples, and **do not confuse them with Java heap, `-Xmx`, process RSS, or an allocation-success guarantee**.