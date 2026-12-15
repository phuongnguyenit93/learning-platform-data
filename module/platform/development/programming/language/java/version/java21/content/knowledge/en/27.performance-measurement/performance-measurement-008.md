# Comparing CPU Usage, Heap, Native Memory, and OS Thread Counts

When evaluating a Java 21 application, you need to observe CPU, Java heap, native memory, and OS thread counts simultaneously. These four metric groups reflect different parts of the process. CPU shows compute capacity consumption; heap shows memory dedicated to Java objects; native memory shows allocations outside the heap, while RSS reflects resident memory pages of the entire process, including both heap and native memory; OS thread count shows how many kernel threads the process currently holds.

In particular, an application using virtual threads can have tens of thousands of Java threads while using a much smaller number of platform threads. Therefore, you must not treat virtual thread count as OS thread count, nor rely solely on ThreadMXBean to determine the total number of existing Java threads.

## 1. Distinguishing the Four Metric Groups

| Group | What is being measured? | Common measurement sources |
|---|---|---|
| CPU | CPU time or CPU ratio of the JVM process and whole machine | OperatingSystemMXBean, JFR, OS tools |
| Java heap | Used, committed, and maximum limit of object memory | MemoryMXBean, GC logs, jcmd |
| Native/off-heap memory | Memory allocated by the JVM outside the Java heap, direct buffers, and native allocations | NMT, BufferPoolMXBean, OS RSS/PSS |
| OS threads | Kernel threads of the process, including application and JVM internal threads | OS tools, process explorer |

Do not sum or compare numbers without understanding their scopes. For example, heap committed is not synonymous with RSS; NMT committed does not cover every native allocation; ThreadMXBean does not count virtual threads.

## 2. Measuring JVM Process CPU and System-Wide CPU

CPU can be expressed as cumulative CPU time or CPU load over an interval:

- **Process CPU time** is total CPU time consumed by JVM threads.
- **Process CPU load** is recent CPU usage of the JVM process alone.
- **System CPU load** is recent CPU usage of the entire OS environment.

In Java 21, you can use **com.sun.management.OperatingSystemMXBean** to read process CPU:

~~~java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;

class ProcessCpuSnapshot {
    public static void main(String[] args) {
        java.lang.management.OperatingSystemMXBean base =
                ManagementFactory.getOperatingSystemMXBean();

        if (!(base instanceof OperatingSystemMXBean os)) {
            System.out.println("Process CPU metrics are unavailable");
            return;
        }

        System.out.println("availableProcessors = "
                + os.getAvailableProcessors());
        System.out.println("processCpuLoad = "
                + os.getProcessCpuLoad());
        System.out.println("processCpuTimeNs = "
                + os.getProcessCpuTime());
        System.out.println("systemCpuLoad = "
                + os.getCpuLoad());
    }
}
~~~

Load methods return values between 0.0 and 1.0; negative values indicate unavailable data. A process CPU load of 1.0 means the JVM is using all available CPU capacity during the observation interval. This value is already normalized by the environment's CPU capacity, so it does not necessarily match how an OS tool displays per-core percentages.

**getProcessCpuTime()** returns cumulative CPU time in nanoseconds. You can take two samples separated by an interval to compute the rate:

~~~java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;

class ProcessCpuInterval {
    public static void main(String[] args) throws InterruptedException {
        java.lang.management.OperatingSystemMXBean base =
                ManagementFactory.getOperatingSystemMXBean();
        if (!(base instanceof OperatingSystemMXBean os)) {
            System.out.println("Process CPU time is unavailable");
            return;
        }

        long cpuBefore = os.getProcessCpuTime();
        long wallBefore = System.nanoTime();
        Thread.sleep(1_000);
        long cpuAfter = os.getProcessCpuTime();
        long wallAfter = System.nanoTime();

        if (cpuBefore >= 0 && cpuAfter >= cpuBefore) {
            long elapsedCpu = cpuAfter - cpuBefore;
            long elapsedWall = wallAfter - wallBefore;
            double capacity =
                    (double) elapsedWall * os.getAvailableProcessors();
            double percentOfMachine = 100.0 * elapsedCpu / capacity;
            System.out.printf("Process CPU = %.1f%%%n", percentOfMachine);
        }
    }
}
~~~

The formula above expresses the percentage of total available CPU capacity. To express usage equivalent to one core, do not divide by processor count. Document the normalization convention when saving dashboards to avoid comparing two metrics with different definitions.

Do not look only at process CPU. If process CPU is low while system CPU is high, the host or container environment may be contended by other workloads. If process CPU is high, check hot methods, allocation, GC, serialization, lock contention, and background tasks.

## 3. Measuring Java Heap: Used, Committed, and Max

The Java heap is the memory area holding objects and arrays managed by the garbage collector. Three key metrics:

- **Used**: amount of heap currently in use at sampling time.
- **Committed**: amount of heap the JVM has guaranteed available for use.
- **Max**: maximum heap limit; may be undefined and represented as -1.

Heap can be read via **MemoryMXBean**:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

class HeapSnapshot {
    public static void main(String[] args) {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.println("heapUsed = " + heap.getUsed());
        System.out.println("heapCommitted = " + heap.getCommitted());
        System.out.println("heapMax = " + heap.getMax());
    }
}
~~~

Values are returned in bytes. Convert to MiB or GiB for display, while keeping bytes in raw data for accurate calculations.

Heap used can swing heavily before and after GC. When comparing two application versions, record the trend over time and used levels after equivalent GC cycles; do not conclude a memory leak from a single heap snapshot.

You can inspect heap info from a running process:

~~~bash
jcmd <pid> GC.heap_info
~~~

GC logs and JFR help explain why heap grows, how long GC runs, and how allocation rate changes. A heap dump can be helpful when investigating retained objects, though it carries high cost and should be taken deliberately.

## 4. Measuring Non-Heap Memory and Direct Buffers

Java non-heap memory includes areas such as Metaspace and the code cache. These are JVM-managed metrics, but they do not represent all native memory of the process.

**MemoryMXBean.getNonHeapMemoryUsage()** provides used, committed, and max for JVM-managed non-heap areas. You can use **MemoryPoolMXBean** to inspect individual pools such as Metaspace or Code Cache.

Direct buffers are a notable off-heap source. **BufferPoolMXBean** provides buffer count, total capacity, and memory used for pools such as direct and mapped:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

class BufferPoolSnapshot {
    public static void main(String[] args) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.printf(
                    "%s: count=%d, capacity=%d, used=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed()
            );
        }
    }
}
~~~

BufferPoolMXBean helps monitor direct/mapped buffers from JVM-exposed buffer pools. It does not measure all native allocations made by third-party libraries or JNI code.

## 5. Using Native Memory Tracking to Inspect JVM Internal Memory

**Native Memory Tracking (NMT)** tracks memory areas managed by the HotSpot JVM and groups them by subsystem; reports can include Java Heap along with areas such as Class, Thread, Code, GC, and Internal. NMT is disabled by default; it must be enabled at JVM startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
~~~

Two modes:

| Mode | Data |
|---|---|
| summary | Aggregated by subsystem such as Java Heap, Class, Thread, Code, GC, and Internal |
| detail | Adds per-call-site allocation details and virtual memory regions |

Once the process is running, use jcmd:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

The baseline command saves a current reference point. After running a workload for a while, summary.diff shows which subsystems grew or shrank relative to the baseline. Use detail and detail.diff when deeper investigation is required.

NMT must be enabled at startup; it cannot be turned on or restarted via jcmd after the JVM is already running. NMT carries performance and memory overhead—Oracle documentation estimates around 5–10%—so consider the detail level and measurement environment carefully.

**Important limitation:** NMT tracks HotSpot internal allocations; it does not fully track native memory allocated directly by JNI or third-party native libraries. Nor does NMT replace OS tools for viewing process RSS.

## 6. Measuring RSS and Process Memory at the OS Level

**RSS (Resident Set Size)** is the amount of process memory pages currently resident in RAM. RSS may include heap, native memory, code, stacks, shared libraries, and memory-mapped regions.

RSS differs from:

- Heap used: live objects inside the Java heap.
- Heap committed: heap space committed by the JVM.
- NMT committed: HotSpot memory committed per subsystem.
- Virtual size: total mapped/reserved virtual address space, not equivalent to actual RAM in use.

On Linux, you can check quickly:

~~~bash
ps -o pid,rss,vsz,nlwp,comm -p <pid>
top -H -p <pid>
pidstat -p <pid> -u -r -t 1
grep -E 'VmRSS|VmSize|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

RSS and VSZ are typically shown in KiB in these tools. **nlwp** is the number of lightweight processes, corresponding to the process's kernel threads. smaps_rollup provides more detailed memory-map info; PSS can help attribute shared pages proportionally rather than counting full RSS on every process.

On Windows, you can inspect working set, private memory, and thread count with PowerShell:

~~~powershell
$process = Get-Process -Id <pid>
$process | Select-Object Id, CPU, WorkingSet64, PrivateMemorySize64
$process.Threads.Count
~~~

In PowerShell, the CPU property is cumulative CPU time in seconds, not instantaneous CPU percentage. Take two samples over time to calculate CPU consumption rate. Task Manager, Process Explorer, and Performance Monitor can also display CPU, working set, private bytes, and thread count. Counters have similar names yet different definitions; explicitly state whether you are using Working Set, Private Bytes, or Commit Size.

On macOS, Activity Monitor and system tools like top or vmmap can inspect CPU, resident memory, threads, and memory-mapped regions.

## 7. Distinguishing Native Memory from RSS

Do not subtract heap used from RSS and conclude the remainder is exact native memory. Reasons include:

- Heap committed can be larger than heap used.
- NMT reserved and committed are JVM memory-management concepts, not identical to resident page counts.
- RSS can include shared library pages, memory-mapped files, and shared pages.
- NMT does not see every allocation from JNI or native libraries outside HotSpot.
- Direct buffers, allocators, and native libraries have their own lifecycles; figures may not appear within the same metric.

Cross-check multiple sources:

1. MemoryMXBean and MemoryPoolMXBean for JVM heap/non-heap.
2. BufferPoolMXBean for direct/mapped buffers.
3. NMT for HotSpot internal native subsystems.
4. RSS/PSS and container memory for the footprint observed by the OS.

If RSS grows while heap used stays stable, inspect NMT diffs, direct buffers, JNI/native libraries, thread stacks, and memory-mapped regions. If NMT stays stable while RSS grows, the cause may lie outside NMT's scope or stem from changes in resident pages.

## 8. Counting Platform Threads and OS Threads

A **platform thread** typically maps to an OS kernel thread. The JVM also creates internal threads for GC, the JIT compiler, service tasks, signal handling, and runtime operations.

**ThreadMXBean** provides platform thread counts:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

class PlatformThreadSnapshot {
    public static void main(String[] args) {
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();

        System.out.println("livePlatformThreads = "
                + threads.getThreadCount());
        System.out.println("peakPlatformThreads = "
                + threads.getPeakThreadCount());
        System.out.println("startedPlatformThreads = "
                + threads.getTotalStartedThreadCount());
    }
}
~~~

These methods count JVM-managed platform threads, excluding virtual threads. OS thread count is usually close to this platform thread count, though it can differ due to native threads created by libraries outside Java's Thread mechanism or implementation differences; use OS tools for the true kernel thread count.

On Linux, the **Threads** field in /proc/<pid>/status or the **NLWP** column in ps reports OS thread count. On Windows, the process Threads property or Process Explorer displays OS thread count.

Do not assume OS thread count equals the number of workers created by your application. The JVM has internal threads, and frameworks can spawn additional platform threads.

## 9. Virtual Threads Are Not OS Threads

A virtual thread is a JVM-managed Thread object. While running, it mounts onto a platform thread called a carrier; when performing a supported blocking operation, it can unmount so the carrier runs another virtual thread.

Therefore:

- Tens of thousands of virtual threads do not mean the process has tens of thousands of OS threads.
- OS thread count mainly reflects platform threads, carrier threads, and JVM internal threads.
- ThreadMXBean.getThreadCount() does not count virtual threads.
- A virtual thread's stack is managed as stack chunks on the heap; it does not require a fixed native thread stack per virtual thread.

To observe virtual threads on Java 21, use JFR events or the new thread dump format:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
~~~

This command lists both platform threads and virtual threads. The JSON file can become very large when an application creates many virtual threads, so generate it only during investigations and save it to a location with sufficient disk space.

JFR includes jdk.VirtualThreadStart and jdk.VirtualThreadEnd events to observe virtual thread lifecycles; these two events are disabled by default. Events jdk.VirtualThreadPinned and jdk.VirtualThreadSubmitFailed are enabled by default in JDK 21 configurations. You can use a custom JFR configuration to enable start/end when counting or analyzing lifecycles.

You can take a short recording for analysis:

~~~bash
jcmd <pid> JFR.start name=performance settings=profile duration=60s filename=performance.jfr
jfr summary performance.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed performance.jfr
~~~

Recording with profile settings adds overhead; use identical settings when comparing two runs and avoid leaving unnecessary events enabled for long durations.

## 10. Reading CPU, Memory, and Threads Together

A single signal only makes sense alongside the other metric groups:

| Observation | Investigation direction |
|---|---|
| High CPU, stable heap, stable OS threads | Hot methods, CPU-bound work, serialization, compression, or GC CPU |
| High CPU, rapidly growing heap | High allocation rate, object churn, GC competing for CPU |
| Low CPU, growing heap and growing RSS | Growing live set/caches, object-holding backlog, or native allocations |
| Stable heap, growing RSS, growing NMT Thread | Increasing platform threads or native stacks |
| Stable heap, growing RSS, stable NMT | JNI/native libraries, direct memory, or memory mappings outside NMT scope |
| OS threads rising with CPU and context switching | Over-sized thread pools/platform threads or workload spawning many threads |
| Stable OS threads while virtual threads grow | Many waiting tasks; inspect downstreams, queues, timeouts, and context-retaining heap |
| Low CPU yet high latency and many virtual threads | Blocking I/O, semaphore/connection pool waits, or slow dependencies |

These patterns are investigative hypotheses, not automatic conclusions. Verify stacks, JFR, GC logs, NMT diffs, and dependent service metrics.

## 11. Measuring in Containers

When running inside a container, cgroup CPU and memory limits can differ from host physical hardware. Modern JVMs detect container limits, yet dashboards still need to distinguish:

- Process CPU versus granted CPU quota.
- Heap max versus container memory limit.
- JVM process RSS versus memory.current of the entire cgroup.
- JVM process thread count versus cgroup PID/thread limit.

On Linux cgroup v2, files like memory.current, memory.max, cpu.stat, and pids.current provide cgroup-level metrics. If a cgroup hosts multiple processes or sidecars, those metrics do not belong solely to the JVM.

Do not set -Xmx equal to memory.max. Leave budget for metaspace, code cache, thread stacks, direct buffers, native libraries, page cache, and any other processes in the same cgroup.

## 12. Workflow for Comparing Two Runs

To compare a build, GC configuration, or concurrency approach, keep measurement conditions consistent:

1. Use the same JDK build, container limits, CPU quota, heap flags, and GC settings.
2. Use the same data, request mix, concurrency, and run duration.
3. Warm up JIT, connection pools, and caches before sampling.
4. Record baseline CPU, heap, NMT, RSS, and OS thread count.
5. Run the workload for the same duration and sample at the same intervals.
6. Compare throughput and p95/p99 latency alongside all four resource groups.
7. Repeat multiple times and inspect variance; do not conclude from a single run.
8. If NMT or JFR is enabled, keep identical collection modes in both runs so overhead does not skew the comparison.

Store timestamp, PID, JDK version, available processors, memory limits, heap flags, and workload profile with each dataset. Changing multiple variables at once makes it hard to tell which change produced the outcome.

## 13. Measurement Checklist

- [ ] Separate process CPU load from system CPU load.
- [ ] Document how CPU percentage is normalized by processor count.
- [ ] Measure heap used, committed, and max over time.
- [ ] Monitor non-heap pools and direct/mapped buffers.
- [ ] Enable NMT at startup when native memory analysis is needed.
- [ ] Use NMT baseline/diff and remember NMT excludes JNI/native allocations outside HotSpot.
- [ ] Measure RSS/PSS at the OS level rather than inferring native memory via simple heap subtraction.
- [ ] Use ThreadMXBean to count platform threads, not virtual threads.
- [ ] Use OS tools to count actual kernel threads.
- [ ] Use JFR or JSON Thread.dump_to_file when observing virtual threads.
- [ ] In containers, compare against CPU/memory/PID cgroup limits.
- [ ] Keep workloads, warm-up, sampling intervals, and measurement tools consistent when comparing.

## References

- [Java SE 21 API: OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html)
- [Java SE 21 API: MemoryMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Java SE 21 API: ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE 21 API: BufferPoolMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/BufferPoolMXBean.html)
- [Java SE 21: Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)
- [Java SE 21: The jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Java SE 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Java SE 21: Diagnostic Tools](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)
