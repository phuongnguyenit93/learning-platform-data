# Cross-Checking Metrics with JFR and Operating System Tools

> **Context:** Java 14 → *System Metrics* → **Cross-Checking Metrics with JFR and Operating System Tools**. JFR Event Streaming was introduced in Java 14 (JEP 349) and remains supported in modern JDKs. This lesson uses **Java 17+**, `jdk.jfr`, `jdk.management`, `jcmd`, and `jfr`; it avoids old commercial JFR flags or deprecated MXBean methods.

## 1. Principle: Differing Numbers Do Not Mean One Tool Is Wrong

A JVM may have JFR report **around 20% CPU**, while Linux `top` displays **160% CPU for the Java process**. The JVM heap might be using **500 MiB** while process RSS is **900 MiB**, and `jdk.PhysicalMemory` shows **24 GiB** total system memory in use. All of these numbers **can be simultaneously true**, because they measure different scopes and units.

To reconcile them, you must align at least five factors:

1. **Scope:** host/machine, VM/container environment, cgroup, JVM process, Java thread, or Java heap?
2. **Unit:** CPU fraction in `[0,1]`, percentage, nanoseconds, seconds, bytes, KiB, MiB, or page count?
3. **Metric type:** instantaneous value (*gauge*), cumulative counter, interval average, or event duration?
4. **Time:** sampling interval, UTC timestamp, callback instant vs. event start/end; clock skew?
5. **Source and configuration:** JDK/version, JFR settings/period, OS tool/counter, virtual machine, quotas, read permissions, and container boundaries?

**Never compare directly:** Java heap with total machine RAM; cumulative CPU time with recent CPU load; or require a JFR periodic sample and an OS snapshot taken at **two different instants** to match identically.

~~~text
JVM application
  +-- JFR: CPU load, GC, heap summary, thread events
  +-- MXBean: process CPU time/load, heap snapshot
  +-- OS: process CPU, RSS, virtual memory, host RAM
  +-- cgroup: container CPU quota, usage, memory limits
                       |
                 Align scope + PID
                 Align time + units
                       |
                 Test hypotheses
~~~

JFR complements OS tools: JFR understands **JVM context**, while the OS understands **process and host resources**. Combining both helps avoid misattributing root causes.

## 2. Metric Matching Table by Exact Quantity

| Question | JFR or Java API | Corresponding OS Tool | Do Not Confuse With |
| --- | --- | --- | --- |
| How much CPU is the whole machine/environment using? | `jdk.CPULoad.machineTotal`, `OperatingSystemMXBean.getCpuLoad()` | Linux `top`/`sar`; Windows Processor counter; macOS `top` | Not JVM-only CPU |
| How much CPU is the JVM process using? | `jdk.CPULoad.jvmUser+jvmSystem`, `getProcessCpuLoad()` | `pidstat -u`, `ps %cpu`, process counters | Per-core vs. total-CPUs normalization |
| Cumulative CPU time? | `getProcessCpuTime()` (nanoseconds) | `Get-Process.CPU` (seconds), `/proc/PID/stat` | Cumulative counter, not instantaneous load |
| Java heap used? | `MemoryMXBean.getHeapMemoryUsage().getUsed()`; `jdk.GCHeapSummary` | `jcmd PID GC.heap_info` | Heap does not equal process RSS |
| Total environment memory? | `jdk.PhysicalMemory.totalSize/usedSize`; `getTotalMemorySize()` | `free -h`, `/proc/meminfo`, Windows RAM counters | Not Java-only RAM |
| Resident process memory? | No single JFR event always equals RSS | `ps rss`, `/proc/PID/status`, Windows WorkingSet64 | Includes native, mappings, shared memory |
| GC activity? | `jdk.GarbageCollection`, `jdk.GCHeapSummary` | `-Xlog:gc*`, heap diagnostics | GC pause differs from response latency |
| Java/OS threads? | `ThreadMXBean`, JFR thread events | `pidstat -t`, `ps -L` | Virtual threads need not map 1:1 to OS threads |
| Container CPU/RAM? | JVM environment-specific views | cgroup v2 `cpu.stat`, `memory.current` | Counter for whole cgroup, not just one PID |

JFR events may **not appear** if disabled, if no matching activity occurred, or if the recording was too short. Never convert "no event" into "value equals 0".

## 3. CPU: Understanding `jdk.CPULoad` and MXBean Properly

### 3.1. JFR Fields

JFR `jdk.CPULoad` in modern OpenJDK has these `float` fields:

- `jvmUser`: recent CPU fraction consumed by the JVM process in user mode.
- `jvmSystem`: recent CPU fraction consumed by the JVM process in system/kernel mode.
- `machineTotal`: CPU load of the machine/environment measured by JFR.

Values are represented as **fractions**: `0.52` corresponds to **52%**. `jfr print` may format it as `52%` thanks to content-type annotations, while Java `RecordedEvent.getFloat("jvmUser")` reads **0.52**, not 52. Do not multiply by 100 twice.

The sum `jvmUser+jvmSystem` represents process CPU per the event's definition; it is not identical to `machineTotal` and need not match percentages printed by OS tools. Sampling intervals depend on the event period and implementation.

### 3.2. Applicable OS Management APIs

`com.sun.management.OperatingSystemMXBean` (module `jdk.management`) provides:

| API | Type/Unit | Meaning |
| --- | --- | --- |
| `getCpuLoad()` | `double` in `[0,1]` or negative | Recent CPU of the operating environment |
| `getProcessCpuLoad()` | `double` in `[0,1]` or negative | Recent CPU of the JVM process alone |
| `getProcessCpuTime()` | `long` nanoseconds or `-1` | Cumulative process CPU time |
| `getTotalMemorySize()` | `long` bytes | Total memory of the operating environment |
| `getFreeMemorySize()` | `long` bytes | Free memory of the operating environment |

**Current names:** since Java 14, `getSystemCpuLoad()`, `getTotalPhysicalMemorySize()`, and `getFreePhysicalMemorySize()` are **deprecated**. Modern guidance uses `getCpuLoad()`, `getTotalMemorySize()`, and `getFreeMemorySize()`.

Note that `getProcessCpuLoad()` and `getCpuLoad()` report recent usage over **implementation-dependent observation windows**; the first invocation may lack a sample, and other callers can influence sampling. Never assert that an MXBean value must equal a JFR event identically.

### 3.3. A JVM Can Use Over 100% CPU in `top`

Some OS tools treat **each logical core as 100%**. A process running concurrently across multiple cores can display **160%**.

To understand that ratio, measure the delta between two timestamps:

~~~text
deltaCpuNs   = cpuTimeAfter - cpuTimeBefore
deltaWallNs  = nanoTimeAfter - nanoTimeBefore

coreEquivalents = deltaCpuNs / deltaWallNs
normalizedApprox = coreEquivalents / effectiveProcessorCount
~~~

If the process uses **1.6 CPU-seconds** in **1.0 wall-second**, it consumes an average of **1.6 core equivalents**. A per-core tool may show **160%**. With **8 logical processors** as the denominator, the estimated fraction of total capacity is **1.6/8 = 0.20**, or **20%**.

This is an **approximate explanation**, not an equality contract. `Runtime.getRuntime().availableProcessors()` can be affected by cpusets/quotas/containers and rounding; in containers with fractional CPU quotas, verify the actual conversion policy.

`System.nanoTime()` is suited for **measuring elapsed intervals**, not epoch timestamps to join with JFR `Instant`.

## 4. Memory: Java Heap Differs from RSS and System RAM

- **Heap used:** `MemoryMXBean.getHeapMemoryUsage().getUsed()` returns bytes reported by the JVM as used for the Java heap. `committed`, `max`, and `used` differ. `max` can be `-1` if undefined.
- **Process RSS/Working Set:** resident memory of the process, including resident heap **plus** thread stacks, metaspace, JIT code cache, direct buffers, native libraries, JNI allocations, mmap, and shared mappings.
- **JFR `jdk.PhysicalMemory`:** `totalSize`/`usedSize` describe physical memory of the whole system environment per implementation, **not JVM-only RSS**.
- **cgroup `memory.current`:** bytes accounted to the **entire cgroup**, not necessarily a single Java PID.

~~~text
Host/OS memory
  +-- multiple processes, kernel, cache
  +-- Java process resident memory
       +-- resident Java heap
       +-- native/non-heap metadata and JIT code
       +-- thread stacks, direct buffers, mmap
       +-- shared mappings
~~~

This diagram illustrates scope only: regions can share pages, so **do not sum each line as disjoint sets**.

### 4.1. Units to Remember

| Value | Typical Unit |
| --- | --- |
| `getHeapMemoryUsage().getUsed()` | bytes |
| `jdk.PhysicalMemory.totalSize` and `usedSize` | bytes |
| `ps rss` / `ps vsz` on Linux | KiB |
| `/proc/PID/status`: `VmRSS` | KiB, kernel estimate |
| Windows `WorkingSet64` | bytes |
| cgroup `memory.current` | bytes |

`1 MiB = 1_048_576 bytes`; avoid confusing binary MiB with decimal MB, especially when numbers come from different tools.

**Example:** heap used **500 MiB**, RSS **900 MiB**, OS memory used **24 GiB**. Do not immediately conclude the **400 MiB** gap is a "native leak"; investigate by measuring memory regions, metaspace, threads, direct buffers, mmap, NMT, and trends over time.

**Native Memory Tracking (NMT)** can categorize HotSpot native memory if enabled at JVM startup, though it carries overhead and does not track every allocation outside HotSpot. NMT committed also **does not automatically equal RSS**.

### 4.2. Heap and GC Events Correspond to Different Instants

`jdk.GarbageCollection` records a GC activity and its duration. `jdk.GCHeapSummary` (when enabled and emitted) carries `heapUsed` with **Before/After GC** context, typically with a `gcId`. `MemoryMXBean` is a snapshot at call time; `GC.heap_info` is a JVM heap diagnostic.

Do not compare JFR's **Before GC** heap against RSS read **20 seconds later** to declare "GC did not free RAM". Aside from live objects, there is committed heap retained for reuse as well as OS page residency behavior.

## 5. Aligning Timestamps, PID, and Sampling Windows

A practical workflow:

1. Verify the **exact PID**, JVM version/distribution, host OS, architecture, container identity, and process start time.
2. Start the recording and OS monitoring so **both windows overlap**, e.g., for 60 seconds.
3. Capture OS samples at a fixed interval (say 1 second) with **UTC timestamps**.
4. Use `RecordedEvent.getStartTime()/getEndTime()` (`Instant`) to place JFR events on the timeline; never rely on the copied `.jfr` file's filesystem timestamp.
5. When comparing CPU load, compare **roughly corresponding time windows**, not an instant against an average.
6. For cumulative CPU time/cgroup counters, **take deltas**; for gauges like heap used, compare closely timed snapshots.
7. Across multiple hosts, verify clock synchronization (NTP/chrony or equivalent); clock drift can falsely invert event ordering.

~~~java
// Inside a handler with RecordedEvent variable event:
java.time.Instant start = event.getStartTime();
System.out.println(start); // ISO-8601 UTC

// When local wall time display is needed:
System.out.println(
        start.atZone(java.time.ZoneId.of("Asia/Ho_Chi_Minh")));
~~~

Changing the timezone changes only presentation. `System.nanoTime()` is not a UTC timestamp, only suitable for measuring time differences inside the JVM.

**Expected discrepancies:** JFR periodic events have periods/chunks/flushes; `pidstat` or Performance Counters have their own intervals. Two timestamps showing the same second on screen do not mean both measurements covered the exact same window.

## 6. Using `jcmd` to Record JFR and `jfr` to Read

### 6.1. Identifying the Right JVM PID

~~~bash
jcmd -l
~~~

In the Linux example below, replace **12345** with the real JVM PID, and ensure the output path is writable:

~~~bash
jcmd 12345 JFR.start name=SystemCompare settings=default duration=60s filename=/tmp/system-compare.jfr
jcmd 12345 JFR.check
~~~

While a recording is running, you can dump it without stopping the recording:

~~~bash
jcmd 12345 JFR.dump name=SystemCompare filename=/tmp/system-compare-snapshot.jfr
~~~

`JFR.check` inspects a **running** recording, whereas `jfr summary` inspects a **saved file**. `jcmd` must attach to the right process with appropriate permissions (typically same effective user/host; containers may require matching PID namespaces).

`settings=default` and `settings=profile` differ in enabled events and overhead. To verify events and periods, use `JFR.check verbose=true`, `jfr metadata`, and `.jfc` configs or the Java Recording API. Not every recording is guaranteed to contain every event.

### 6.2. Reading the File

~~~bash
jfr summary /tmp/system-compare.jfr
jfr print --events jdk.CPULoad,jdk.PhysicalMemory /tmp/system-compare.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary /tmp/system-compare.jfr
jfr metadata --events CPULoad /tmp/system-compare.jfr
~~~

`jfr print` supports `--json`, `--xml`, and `--exact`. When combining category and event filters, Oracle documentation notes filters may combine as a **union**, not an intersection.

If a file is missing events, check **event enablement, platform support, and duration**; never default missing values to 0.

### 6.3. Heap Snapshot from the Same JVM

~~~bash
jcmd 12345 GC.heap_info
~~~

This reports **Java heap** details, not process RSS. Oracle's `jcmd` documentation rates the impact of `GC.heap_info` as **Medium**; weigh its frequency in production.

Do not use legacy commercial JFR flags from older JDK generations; `jcmd JFR.start` and modern API/launcher options are the right choices.

## 7. Linux: Capturing OS Metrics for the Exact PID

Assuming PID `12345` is running:

~~~bash
pid=12345
date -u '+%Y-%m-%dT%H:%M:%SZ'

# Process CPU, elapsed time, RSS, and virtual size:
ps -p "$pid" -o pid,etime,%cpu,rss,vsz,cmd

# 1-second interval data from sysstat when available:
pidstat -u -r -p "$pid" 1 5

# Process memory and thread count:
grep -E 'VmRSS|VmSize|VmHWM|Threads' "/proc/$pid/status"

# System-wide RAM:
free -h
~~~

- `ps %cpu` has its own calculation method and is **not necessarily** CPU over the single most recent second.
- `pidstat` emits interval samples; check how your sysstat version defines `%CPU`.
- `rss` and `vsz` are typically in KiB; `vsz` is virtual memory, **not resident**.
- The Linux kernel notes that `VmRSS` in `/proc/PID/status` is an estimate that can drift. For finer detail, inspect `/proc/PID/smaps_rollup` (if permitted), at a higher read cost.
- `free -h` is a **host** metric including page cache/buffers and does not equal JVM RSS.

### Thread CPU

~~~bash
pidstat -t -u -p "$pid" 1 5
ps -L -p "$pid" -o pid,tid,pcpu,comm
~~~

JFR `jdk.ThreadCPULoad` can expose per-Java-thread views if enabled; OS TID/CPU threads differ from Java thread names. With **virtual threads (Java 21+)**, never assume every virtual thread has a dedicated OS thread 1:1.

## 8. Windows PowerShell and macOS Terminal

### 8.1. Windows

~~~powershell
$javaPid = 12345
Get-Date -Format o
Get-Process -Id $javaPid |
    Select-Object Id, ProcessName, CPU, WorkingSet64, PrivateMemorySize64

# Example performance counter on English Windows:
Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 5
~~~

`Get-Process.CPU` is **cumulative CPU seconds**, not instantaneous %CPU. `WorkingSet64` is resident bytes per Windows; `PrivateMemorySize64` measures something else again and must not substitute for Java heap used.

`Get-Counter` uses **localized** counter names: English names may not exist on non-English Windows installations. Use `Get-Counter -ListSet *` to discover actual names.

**Note:** `$PID` is an automatic variable holding the **current PowerShell process's** PID, not the JVM you want to inspect. Use a separate variable like `$javaPid`.

### 8.2. macOS

~~~bash
pid=12345
date -u '+%Y-%m-%dT%H:%M:%SZ'
ps -p "$pid" -o pid,etime,%cpu,rss,vsz,command
top -l 1
vm_stat
~~~

macOS `ps` differs from GNU/Linux; `vm_stat` typically reports **page counts**, so you must know the page size before converting to bytes. `top -l 1` is a snapshot and will not automatically align intervals with JFR.

## 9. Containers/cgroups Introduce Another Measurement Scope

In containers, distinguish **host**, **cgroup/container**, and **JVM process**. One cgroup can hold multiple processes. JFR/MXBean may observe a scope that diverges from dashboards depending on JDK vendor, JDK version, and container policy.

On **Linux cgroup v2**, common files at the corresponding cgroup mount are:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

| File/Counter | How to Interpret |
| --- | --- |
| `cpu.max` | CPU quota and period of the cgroup |
| `cpu.stat usage_usec` | Cumulative CPU time of the cgroup, microseconds |
| `cpu.stat nr_throttled` / `throttled_usec` | Throttle count/duration when provided |
| `memory.current` | Current memory usage in bytes of the **entire cgroup** |
| `memory.max` | Memory limit; `max` can mean unlimited at that level |
| `memory.events oom/oom_kill` | Kernel memory events, distinct from Java heap exceptions |

The `/sys/fs/cgroup` path is only an example. Inspect `/proc/PID/cgroup` and mount info to find the **JVM's actual cgroup**; under cgroup v1, paths differ.

A JVM whose heap is not yet full can still be **OOMKilled** by its cgroup due to native memory, stacks, page cache, mmap, and other processes. Kernel termination does not imply a Java heap `OutOfMemoryError`.

## 10. Java 17+ Program Illustrating Cross-Checking Two Sources

This example creates a **3.5-second** JFR recording, enables `jdk.CPULoad`/`jdk.PhysicalMemory`, reads MXBean values, and reads events from a temporary file. Results use **booleans checking types/ranges**, rather than turning live CPU and RAM into fixed numbers.

**File: `JfrSystemComparisonDemo.java`**

~~~java
import java.lang.management.ManagementFactory;
import com.sun.management.OperatingSystemMXBean;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrSystemComparisonDemo {
    public static void main(String[] args) throws Exception {
        OperatingSystemMXBean os =
                ManagementFactory.getPlatformMXBean(OperatingSystemMXBean.class);
        if (os == null) {
            System.out.println("extendedOsBean=UNAVAILABLE");
            return;
        }

        Path file = Files.createTempFile("jfr-os-reconcile-", ".jfr");
        try {
            long beforeCpuNs = os.getProcessCpuTime();
            long beforeWallNs = System.nanoTime();
            try (Recording recording = new Recording()) {
                recording.enable("jdk.CPULoad")
                        .withPeriod(Duration.ofMillis(500));
                recording.enable("jdk.PhysicalMemory")
                        .withPeriod(Duration.ofMillis(500));
                recording.setToDisk(true);
                recording.start();
                Thread.sleep(3500);
                recording.stop();
                recording.dump(file);
            }
            long afterWallNs = System.nanoTime();
            long afterCpuNs = os.getProcessCpuTime();
            List<RecordedEvent> events = RecordingFile.readAllEvents(file);

            long cpuEvents = events.stream().filter(e ->
                    e.getEventType().getName().equals("jdk.CPULoad")).count();
            long memoryEvents = events.stream().filter(e ->
                    e.getEventType().getName().equals("jdk.PhysicalMemory"))
                    .count();

            System.out.println("pidPositive=" + (ProcessHandle.current().pid() > 0));
            System.out.println("wallTimePositive=" + (afterWallNs > beforeWallNs));
            System.out.println("cpuTimeSupported=" +
                    (beforeCpuNs >= 0 && afterCpuNs >= beforeCpuNs));
            System.out.println("processCpuLoadValidOrUnavailable=" +
                    isLoadValidOrUnavailable(os.getProcessCpuLoad()));
            System.out.println("systemCpuLoadValidOrUnavailable=" +
                    isLoadValidOrUnavailable(os.getCpuLoad()));
            System.out.println("jfrCpuEventsPresent=" + (cpuEvents > 0));
            System.out.println("jfrPhysicalMemoryEventsPresent=" +
                    (memoryEvents > 0));

            for (RecordedEvent event : events) {
                if (event.getEventType().getName().equals("jdk.CPULoad")) {
                    float user = event.getFloat("jvmUser");
                    float system = event.getFloat("jvmSystem");
                    float machine = event.getFloat("machineTotal");
                    System.out.println("jfrCpuFieldsValid=" +
                            (validLoad(user) && validLoad(system)
                                    && validLoad(machine)));
                    break;
                }
            }
            for (RecordedEvent event : events) {
                if (event.getEventType().getName().equals("jdk.PhysicalMemory")) {
                    long total = event.getLong("totalSize");
                    long used = event.getLong("usedSize");
                    System.out.println("jfrPhysicalMemoryValid=" +
                            (total > 0 && used >= 0 && used <= total));
                    break;
                }
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }

    private static boolean validLoad(double fraction) {
        return !Double.isNaN(fraction) && fraction >= 0 && fraction <= 1;
    }

    private static boolean isLoadValidOrUnavailable(double fraction) {
        return fraction < 0 || validLoad(fraction);
    }
}
~~~

**Compile and run** with JDK 17+ having `jdk.jfr` and `jdk.management`:

~~~bash
javac --release 17 -encoding UTF-8 JfrSystemComparisonDemo.java
java JfrSystemComparisonDemo
~~~

**Observed stdout in a verification run on Windows/JDK 24 (exit 0):**

~~~text
pidPositive=true
wallTimePositive=true
cpuTimeSupported=true
processCpuLoadValidOrUnavailable=true
systemCpuLoadValidOrUnavailable=true
jfrCpuEventsPresent=true
jfrPhysicalMemoryEventsPresent=true
jfrCpuFieldsValid=true
jfrPhysicalMemoryValid=true
~~~

Explanation:

- `pidPositive` checks the JVM PID is positive; inside a container, PID may differ from the host.
- `wallTimePositive` asserts only that monotonic time advances, not strictly 3500 ms.
- `cpuTimeSupported` checks the API yields valid CPU time; other platforms may return `-1`.
- Both `*CpuLoadValidOrUnavailable` lines accept `[0,1]` values or negative values when unavailable.
- Both `*EventsPresent` lines confirm periodic events **actually appeared during this run**. Overly short recordings, different JDKs, or disabled events may yield none.
- `jfrCpuFieldsValid` checks that the three float CPU fraction fields are valid; it is not intended as a benchmark.
- `jfrPhysicalMemoryValid` checks memory fields in **system bytes**, not JVM RSS.

**Important caveat:** the `true` booleans in stdout are **verified observations on JDK 24**, not guaranteed output on every JVM. The program avoids hardcoding real CPU/RAM numbers. When reading very large recordings, `readAllEvents` consumes substantial RAM; use `RecordingFile` sequentially or `RecordingStream` for live processing. `RecordingStream.start()` blocks the calling thread, while `startAsync()` runs on a separate thread; ensure proper closing mechanisms.

## 11. Diagnostic Scenarios Using Both Sources

### 11.1. High JVM Process CPU and Rising p99 Latency

1. Confirm exact PID/process CPU from both OS and JFR over matching intervals.
2. Align timestamps of `jdk.CPULoad` with `jdk.GarbageCollection`, `jdk.GCHeapSummary`, thread metrics, and request latency.
3. If GC pause/duration increases, inspect GC logs and heap/allocation rates; otherwise look for busy loops, contention, JIT/compiler activity, CPU-heavy workloads, or other processes.
4. In containers, check `cpu.stat` throttling: p99 can rise when quota runs short even if the process cannot consume more CPU.

**Do not assume high CPU is always caused by GC.**

### 11.2. RSS Rising While Heap Is Stable

1. Check whether you are looking at RSS or virtual size (`VmSize`) and verify timestamps.
2. Inspect direct buffers, native allocations, metaspace, code cache, thread stacks, mmap, and JNI/shared pages.
3. Use NMT if enabled, OS memory maps, and multiple samples.
4. Do not immediately call `RSS - heapUsed` a "native memory leak".

### 11.3. Low Java Heap, Yet Pod Gets OOMKilled

1. Read `memory.current`, `memory.max`, `memory.events`, and restart reason.
2. Check non-heap, off-heap, page cache, and co-located processes sharing the cgroup.
3. Distinguish **kernel OOMKilled** from **Java heap OutOfMemoryError**: a kernel kill may leave no Java stack trace or final JFR dump.
4. Do not raise `-Xmx` blindly, as that can worsen cgroup memory pressure.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "JFR 20% CPU and OS 160% must mean a bug." | Check per-core vs. normalized CPU, core count, and windows |
| "`getProcessCpuTime()` is instantaneous CPU load." | Cumulative nanosecond counter; compute deltas |
| "`jdk.PhysicalMemory.usedSize` is Java RSS." | Describes environment memory, not JVM-only |
| "Heap used equals process RSS." | RSS includes native memory, thread stacks, code/mappings |
| "Missing JFR event means value is 0." | May be disabled or no event occurred in the window |
| "`ps vsz` is actual physical RAM used." | It is virtual address space, distinct from resident |
| "Cgroup `memory.current` belongs to one PID alone." | A cgroup can contain multiple processes |
| "1.6 CPU seconds in 1 wall second is impossible." | Multicore processes can use CPUs in parallel |
| "Kernel OOMKilled is the same as Java OutOfMemoryError." | Two different limit layers and failure modes |
| "Timestamps in the same second come from the same sample." | Sampling windows and JFR batching differ |
| "`VmRSS` is an exact absolute measurement." | Linux kernel documents it as an estimate |
| "A `.jfr` file needs no protection." | It can contain sensitive stack traces, file paths, and class/thread names |

## 13. Practice Checklist and Exercises

**Checklist:**

- [ ] Selected the **right JVM PID** and know JDK version, OS, and VM/container context.
- [ ] Clarified host/process/cgroup/thread/heap scope before comparing metrics.
- [ ] Verified JFR events are present using `jfr summary`/`jfr metadata`.
- [ ] Collected JFR and OS samples over the **same time span**.
- [ ] Normalized UTC, period, fraction/percent, bytes/KiB/MiB, and nanoseconds/seconds.
- [ ] Used deltas for CPU time and cgroup counters; never treated counters as gauges.
- [ ] Avoided comparing heap used, RSS, and physical RAM as one quantity.
- [ ] In containers, checked quotas, throttling, memory events, and actual cgroup.
- [ ] Treated missing/unavailable as **missing data**, never defaulting to 0.
- [ ] Evaluated overhead and access permissions for `jcmd`, JFR, `/proc`, and `.jfr` files.
- [ ] Collected multiple samples before concluding on GC, leaks, or throttling.

**Exercises:**

1. Explain why 160% per-core CPU corresponds to roughly 20% normalized on an 8-CPU system when a process uses 1.6 core equivalents.
2. Write a program taking deltas of `getProcessCpuTime()`/`System.nanoTime()`. Why can the ratio exceed 1?
3. Run `JfrSystemComparisonDemo` on JDK 17+. If `jdk.CPULoad` events are missing, what would you check?
4. Run `pidstat -u -r -p PID 1 5` (Linux) and capture JFR CPU over the same interval. Which window differences should you watch out for?
5. Distinguish `Get-Process.CPU`, `WorkingSet64`, and `getProcessCpuLoad()` on Windows.
6. Heap 500 MiB, RSS 900 MiB: why is that insufficient to conclude a memory leak?
7. Explain how `jdk.GCHeapSummary` differs from `jdk.PhysicalMemory` in scope and timing.
8. In a container, `memory.current` nears `memory.max` while heap stays low: what should you investigate?
9. Design a data record with `timestampUTC, source, metricName, scope, unit, value, interval, pid, jdkVersion` to reconcile JFR and OS metrics.
10. Compare the questions answered by `JFR.check` (running recording) versus `jfr summary` (saved file).

## 14. Current References

- [Oracle Java SE 25 – OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): CPU load/time, memory, and methods deprecated since Java 14.
- [Oracle JDK 25 – jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `GC.heap_info`.
- [Oracle JDK 25 – jfr](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `summary`, `print`, `metadata`, JSON output.
- [Oracle Java SE 25 – JFR settings](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): periodic events and period configuration.
- [Oracle Java SE 25 – RecordingFile](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading `RecordedEvent`.
- [OpenJDK JFR metadata](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/jfr/metadata/metadata.xml): fields of `jdk.CPULoad` and `jdk.PhysicalMemory`.
- [Linux kernel – proc filesystem](https://docs.kernel.org/filesystems/proc.html): `VmRSS`, `VmSize`, process status.
- [Microsoft Learn – Get-Counter](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.diagnostics/get-counter?view=powershell-5.1): Windows counters and sampling.
- [OpenJDK JEP 349 – JFR Event Streaming](https://openjdk.org/jeps/349): streaming API since Java 14.

**Key takeaway:** JFR gives **JVM context**, OS tools give **process/host scope**, and cgroups give **container quotas and consumption**. Reliable reconciliation requires **matching PID, matching scope, matching units, and aligned time**. `jdk.CPULoad` differs from per-core `%CPU` before conversion; `jdk.PhysicalMemory` is not JVM RSS, and Java heap does not equal process resident memory.