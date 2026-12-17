# Correlating Process CPU Usage to Running Threads

## 1. Why Drill Down from Process CPU to Individual Threads?

When a dashboard shows high CPU usage for a Java process, that number only tells you the total CPU time consumed by the process. It does not tell you which threads are running, whether those threads belong to the application or the JVM, or which methods are generating the load.

A JVM process can contain several groups of threads:

- Application request-handling, worker, and scheduler threads.
- Garbage collector threads.
- JIT compiler threads.
- The VM thread, reference handler, cleaner, signal dispatcher, and other service threads.
- Platform threads acting as carriers for virtual threads.

High CPU usage can come from a loop in business code, excessive GC activity, JIT compilation, serialization, compression, cryptography, a native library, or a continuously running background thread. Looking only at total CPU or a single thread dump is not enough to determine the root cause.

The investigation workflow needs to connect three views:

1. **Process:** Which PID is consuming CPU, and how does consumption change over time?
2. **OS thread:** Which TID inside the process is using CPU?
3. **Java/JVM thread:** Which Java thread, JVM internal thread, or carrier does that TID correspond to, and what stack is it executing?

Once the hot thread is identified, use JFR or an appropriate profiler to locate the call stack and activity consuming CPU.

## 2. Understanding CPU Time and CPU Utilization

CPU time is the amount of time the CPU spends actually executing code for a process or thread. Wall-clock time is the real elapsed time. A thread can exist for 10 seconds yet use only 100 ms of CPU time if it spends most of its time waiting on I/O or locks.

CPU utilization is typically calculated from the change in CPU time over a time window:

\[
\text{CPU utilization} = \frac{\Delta\text{CPU time}}{\Delta\text{wall time}} \times 100\%
\]

For example, a process using a total of 2 CPU seconds in 1 second of wall-clock time may be running on an average of roughly two logical CPUs during that interval. A monitoring tool may normalize percentages to one core, total machine cores, or a container CPU limit.

### 2.1. Why Can a Process Show More Than 100%?

In many Linux tools, 100% corresponds to one fully utilized logical CPU. A process running concurrently on four logical CPUs can display close to 400%. Some dashboards normalize against total machine capacity and cap at 100%; others normalize against container quota.

Before comparing numbers, determine:

- Which percentage convention the tool uses.
- How many logical CPUs the machine has.
- Whether the container has a CPU quota or cpuset limit.
- The sampling interval and averaging method.

### 2.2. CPU Time vs. CPU Load

CPU load average on Unix-like systems indicates the number of tasks running or waiting to run on the CPU (plus certain uninterruptible wait states depending on the system). It is not the CPU percentage of a specific process. Use process/thread CPU metrics to find the process causing load.

## 3. First Step: Identify the Process and Observe Total CPU

Before drilling down, verify the exact PID using `jcmd -l`, `jps -lv`, or OS tools. Cross-check the command, executable, user, start time, and container/PID namespace to avoid inspecting the wrong process.

On Linux:

```bash
ps -p 18420 -o pid,ppid,user,etime,%cpu,%mem,comm,args
top -p 18420
```

In `top`, press `1` to view individual CPUs if needed. Observe the process across several intervals rather than drawing conclusions from a single refresh.

To measure CPU over intervals:

```bash
pidstat -u -p 18420 1 10
```

This command samples the PID's CPU every second for 10 iterations. `pidstat` is part of the `sysstat` package on many Linux distributions; if unavailable, use an equivalent tool.

On Windows, Task Manager, Resource Monitor, or Process Explorer can show per-process CPU. On macOS, `top -pid 18420` or Activity Monitor provides a similar view.

## 4. Inspecting Per-OS-Thread CPU on Linux

### 4.1. Using `top -H`

The `-H` option displays threads instead of only processes:

```bash
top -H -p 18420
```

Useful columns:

- `PID` in thread mode is usually the thread ID/TID of each task.
- `%CPU` shows per-thread CPU usage using `top`'s convention.
- `TIME+` is total accumulated CPU time.
- `S` is the scheduler state, e.g., running/sleeping.
- `COMMAND` usually displays the thread name if the kernel is configured to provide it.

Sort by `%CPU` to find the hottest TIDs. Record multiple TIDs if CPU is spread across several threads; looking only at the top thread can miss a group of workers generating load together.

### 4.2. Using `ps -L`

```bash
ps -L -p 18420 -o pid,tid,psr,stat,pcpu,time,comm
```

Fields:

- `pid`: process ID.
- `tid`: kernel thread ID.
- `psr`: CPU that the thread most recently ran on.
- `stat`: task state.
- `pcpu`: CPU utilization as calculated by `ps`.
- `time`: accumulated CPU time.
- `comm`: task/thread name from the kernel's perspective.

### 4.3. Using `pidstat -t`

```bash
pidstat -t -u -p 18420 1 10
```

`-t` displays per-thread statistics. This is a convenient way to track CPU per TID across multiple samples instead of relying on a single snapshot.

### 4.4. Reading Data from `/proc`

Linux exposes thread information under:

```text
/proc/<PID>/task/<TID>/
```

For example:

```bash
cat /proc/18420/task/18507/comm
cat /proc/18420/task/18507/stat
```

`comm` usually contains the thread/task name. `stat` contains accumulated CPU time fields and state in procfs format. When parsing `stat` yourself, follow the procfs documentation because the `comm` field is enclosed in parentheses and can contain spaces.

## 5. Correlating Linux TIDs with `nid` in HotSpot Thread Dumps

On Linux/HotSpot, a thread dump typically has header lines in this format:

```text
"http-worker-7" #42 prio=5 os_prio=0 cpu=1834.21ms elapsed=912.45s tid=0x00007f... nid=0x48fb runnable
```

Notable fields:

- `http-worker-7`: Java thread name.
- `#42`: Java thread sequence number/identifier in the dump format, depending on version.
- `cpu=...`: CPU time reported by HotSpot for the thread, if available.
- `tid=0x...`: HotSpot internal thread structure/address, not the Linux TID.
- `nid=0x48fb`: native thread ID that HotSpot associates with the OS thread.
- `runnable`: Java/JVM state at dump time.

On Linux, `nid` is usually displayed in hexadecimal, while `top -H` and `ps -L` usually display TID in decimal. Convert before matching.

For example, if `top -H` reports TID `18683`, convert to hexadecimal:

```bash
printf '0x%x\n' 18683
```

The result `0x48fb` matches `nid=0x48fb` in the thread dump. Thus, the hot OS thread correlates to the Java thread named `http-worker-7`.

This is a common convention for HotSpot on Linux. Native thread ID representation and thread dump format can differ on Windows, macOS, other JVM vendors, or other versions. Do not use HotSpot's `tid=0x...` in place of the OS TID.

### 5.1. Taking a Thread Dump with `jcmd`

```bash
jcmd 18420 Thread.print -l > /tmp/threads.txt
```

Or:

```bash
jstack -l 18420 > /tmp/threads.txt
```

`Thread.print -l` typically provides stack traces and lock information. Depending on the JDK, the format may include CPU time, elapsed time, `nid`, and state. Check the format of your specific runtime.

Take several thread dumps spaced briefly apart, such as 5–10 seconds. If the same thread continues to appear at the same hot stack across multiple snapshots, that is a stronger clue than a single snapshot. However, always cross-check with CPU samples; a `RUNNABLE` thread is not necessarily consuming CPU continuously.

## 6. Distinguishing Java Thread State from Actual CPU Usage

`Thread.State.RUNNABLE` means the thread may be executing or ready to execute in Java's thread model. It does not prove the thread is actively consuming CPU at the exact moment of the dump.

A `RUNNABLE` thread may be:

- Executing Java bytecode on a CPU.
- Executing native code.
- Waiting on an I/O operation in a native/runtime path while Java state still reports runnable.
- Ready to run but waiting for the scheduler to grant CPU time.

Other states:

- `BLOCKED`: waiting to acquire an intrinsic monitor.
- `WAITING`: waiting indefinitely for a condition.
- `TIMED_WAITING`: waiting with a timeout, such as sleep or timed wait.
- `TERMINATED`: the thread has finished.

Threads in waiting states generally do not use significant CPU while waiting, though they may consume CPU before/after waiting or wake up repeatedly. Combine TID CPU time and stack samples to tell them apart.

## 7. Not Every High-CPU Thread Is an Application Business Thread

The JVM has many internal threads. Some examples:

| Thread group | Role | When CPU may be high |
|---|---|---|
| Application worker | Handles requests/tasks | Loops, computation, serialization, regex, crypto |
| GC worker | Collects and manages heap | Allocation pressure, large live set, collector workload |
| JIT compiler | Compiles bytecode | Warm-up, many hot methods, or compilation queue |
| VM thread | Coordinates certain VM operations | Runtime operations needing processing |
| Reference handler | Processes reference queues | Many references to process or cleanup backlog |
| Cleaner/finalizer-related | Cleanup via corresponding mechanisms | Many cleanup tasks or slow/heavy callbacks |
| Signal/attach/service thread | Supports JVM and tooling | System events, attach, or service activity |

Thread names vary by JDK and collector. Read the stack traces and JFR events to determine function rather than jumping to conclusions from the name alone.

If GC workers are hot, inspect GC logs, allocation rate, and live set. If compiler threads are hot during warm-up, it may be normal JIT compilation. If an application worker is continuously hot, find the methods and input data driving the computation.

## 8. Using Java Flight Recorder to Find CPU-Consuming Stacks

OS tools only tell you which TID is using CPU. JFR connects that activity to Java stacks and runtime events.

Start a short recording:

```bash
jcmd 18420 JFR.start name=cpu-investigation settings=profile duration=90s filename=/tmp/cpu-investigation.jfr
```

Inspect the summary:

```bash
jfr summary /tmp/cpu-investigation.jfr
```

Print execution samples:

```bash
jfr print --events jdk.ExecutionSample /tmp/cpu-investigation.jfr
```

In Java Mission Control, open Method Profiling/Threads to group execution samples by thread and stack trace. Look for methods with high sample counts during the high-CPU window.

### 8.1. Understanding Execution Sampling

`jdk.ExecutionSample` samples the stacks of executing threads according to the recording configuration. This is statistical data:

- Methods with many samples typically account for significant CPU time during the recording window.
- Sampling does not count every exact method invocation.
- Short methods may not appear in samples.
- Results depend on sampling frequency, workload, and recording settings.
- Event availability and details depend on the JDK.

Do not conclude a method did not run just because no samples appear. Check whether the event was enabled, whether the recording covered the right time window, and whether enough samples were collected.

### 8.2. Correlating Samples to Hot Threads

A practical workflow:

1. Use `top -H` or `pidstat -t` to identify hot TIDs in the time window.
2. Convert the TID to hex and locate the matching `nid` in the thread dump if on HotSpot/Linux.
3. Record the Java thread name and stack at snapshot time.
4. Open the JFR recording from the same time window and filter execution samples by thread.
5. Check whether the method stacks match the hot thread and repeat across samples.
6. If the thread is GC/JIT/native, cross-reference the corresponding specialized events and tools.

JFR can record Java thread identity and thread name; OS TID mapping depends on the runtime and platform. Do not assume every recording includes a native TID formatted identically to `nid` in a thread dump.

## 9. Measuring Per-Java-Thread CPU Time with `ThreadMXBean`

`ThreadMXBean` provides CPU time for JVM-managed threads if supported by the implementation and enabled.

Example measuring CPU time delta between two snapshots:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.HashMap;
import java.util.Map;

public class ThreadCpuSnapshot {
    public static void main(String[] args) throws InterruptedException {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isThreadCpuTimeSupported()) {
            System.out.println("Thread CPU time is not supported");
            return;
        }

        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        Map<Long, Long> before = snapshot(bean);
        Thread.sleep(1_000);
        Map<Long, Long> after = snapshot(bean);

        for (long id : after.keySet()) {
            Long start = before.get(id);
            if (start == null) continue;

            long deltaNanos = after.get(id) - start;
            if (deltaNanos > 0) {
                System.out.printf("threadId=%d cpuMs=%.3f%n",
                        id, deltaNanos / 1_000_000.0);
            }
        }
    }

    static Map<Long, Long> snapshot(ThreadMXBean bean) {
        Map<Long, Long> result = new HashMap<>();
        for (long id : bean.getAllThreadIds()) {
            long cpu = bean.getThreadCpuTime(id);
            if (cpu >= 0) result.put(id, cpu);
        }
        return result;
    }
}
```

This example measures accumulated CPU time deltas; it is not a full profiler. In a real application, also capture thread names and snapshot timestamps; threads can terminate between measurements, IDs can become invalid, and CPU time can return negative values if unsupported or unavailable.

### 9.1. Caveats When Using `ThreadMXBean`

- Check `isThreadCpuTimeSupported()` before reading.
- Check `isThreadCpuTimeEnabled()`; enabling it may require appropriate permissions and incur overhead.
- CPU time is accumulated CPU time, not wall-clock duration.
- Threads created after the first snapshot lack a baseline for delta calculation.
- Terminated threads can disappear from the list.
- Traditional `ThreadMXBean` is not a reliable per-virtual-thread profiling tool; support and behavior with virtual threads depend on the JDK. Use JFR and observe carriers when analyzing virtual-thread workloads.

A Java thread ID is not the same as an OS TID. `Thread.threadId()` (on JDKs with this API) is a Java thread identifier; it is not `nid` or a kernel TID.

## 10. Measuring Process CPU with `OperatingSystemMXBean`

Some JDKs provide the `com.sun.management.OperatingSystemMXBean` extension to read process CPU time/load:

```java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;

OperatingSystemMXBean os =
        ManagementFactory.getPlatformMXBean(OperatingSystemMXBean.class);

long cpuNanosBefore = os.getProcessCpuTime();
long wallBefore = System.nanoTime();

Thread.sleep(1_000);

long cpuNanosAfter = os.getProcessCpuTime();
long wallAfter = System.nanoTime();

double coresUsed = (double) (cpuNanosAfter - cpuNanosBefore)
        / (wallAfter - wallBefore);
System.out.println("average cores used=" + coresUsed);
```

`coresUsed` approximates the average number of logical CPUs used by the process during the measurement interval, provided the implementation returns nanoseconds per the API contract. To express it as a percentage of one core, multiply by 100. To normalize against total CPU capacity, divide further by the processor count appropriate for the environment.

Extension methods such as `getProcessCpuLoad()` may return invalid/negative values when data is not yet available or unsupported. Verify your JDK vendor/version API behavior before using it for production alerts.

## 11. CPU in Containers: Quota and Throttling

Inside a container, the JVM may see fewer CPUs than the host. Process CPU percentage must be interpreted relative to CPU quota and cpuset.

With cgroup v2, you can inspect:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
```

`cpu.max` describes quota and period. For example, `150000 100000` corresponds to an average quota of about 1.5 CPUs per 100 ms period. `cpu.stat` can show usage as well as throttling count and throttled time.

With cgroup v1, common files include `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpu.stat`. Actual paths depend on the container namespace/mount.

A process may show 150% on a single-core scale while already exhausting its 1.5 CPU quota. If the host has 32 cores, a host-normalized dashboard might display only a small percentage. Always compare using the same denominator and check throttling before concluding the application still has CPU headroom.

## 12. Virtual Threads and Carriers: Different CPU Mapping

Virtual threads are not permanently bound to a single OS thread. Many virtual threads are mounted sequentially onto a pool of carrier platform threads by the scheduler. Therefore:

- OS profilers measure CPU on carrier/native threads.
- Thread dumps or JFR can show logical virtual threads and task stacks.
- A virtual thread can run on one carrier and later resume on another.
- One carrier can run many virtual threads at different times.
- A virtual thread's Java thread ID is not the carrier's OS TID.

When CPU is high in a virtual-thread application, combine JFR execution samples, JDK-appropriate virtual-thread/carrier information, and OS per-thread CPU. Do not try to map one virtual thread to a fixed TID.

If a carrier is hot, JFR stack samples can indicate which virtual thread or code was running at sample time. If a native call holds a carrier, the stack may enter JNI or a foreign function. If a virtual thread is CPU-bound, it can continue occupying a carrier while computing; the scheduler does not forcibly time-slice every virtual thread.

## 13. Using Linux `perf` for Deeper Analysis

JFR is usually a convenient starting point for Java stacks. Linux `perf` can complement it with CPU samples, kernel/native frames, and hardware performance counters if system permissions allow.

Record a profile for a process:

```bash
perf record -F 99 -g -p 18420 -- sleep 30
perf report
```

This records samples for 30 seconds and builds a call graph according to system capabilities. Access depends on `perf_event_paranoid`, capabilities, kernel, and security policies.

To focus on a single TID, `perf` supports thread selection via `-t` in compatible versions. Check `perf record --help` on the target machine before using. Symbol resolution for JIT code may require a perf map or appropriate profiler/JVM integration; otherwise, call stacks may lack Java method names.

`perf` and JFR measure via different mechanisms. Use them complementarily when you need to distinguish Java code, native libraries, kernel work, or CPU stalls.

## 14. Investigation Workflow from High Process CPU to Hot Method

1. **Verify the process:** PID, command, executable, user, start time, container, and JVM version.
2. **Define the window:** record timestamps when CPU rises and keep the same window across process, thread, and JFR metrics.
3. **Measure process CPU:** use `pidstat`, `top`, OS monitoring, or process CPU time.
4. **Find hot TIDs:** use `top -H`, `ps -L`, or `pidstat -t`; record multiple TIDs and CPU time deltas.
5. **Take thread dumps:** use `jcmd PID Thread.print -l`; on Linux/HotSpot, convert TIDs to hex to match `nid`.
6. **Classify threads:** application worker, GC, JIT, VM, native, or carrier.
7. **Record JFR:** choose `profile` during the high-CPU window; keep recording duration appropriate.
8. **Analyze stacks:** filter `jdk.ExecutionSample` and identify threads and methods with high sample counts.
9. **Correlate runtime activity:** if GC threads are hot, check GC logs; if compiler threads are hot, check compilation/warm-up; if native threads are hot, consider `perf` or a native profiler.
10. **Check container limits:** inspect quota, cpuset, and throttling.
11. **Reproduce:** run an equivalent workload, recapture data, and verify whether the hot stack repeats.
12. **Fix and re-measure:** adjust algorithms, batching, locks, allocations, or configuration as appropriate, then compare CPU, latency, and throughput.

```mermaid
flowchart TD
    A[High Process CPU] --> B[Verify PID and JVM]
    B --> C[Measure CPU by TID]
    C --> D[Map TID to nid / Java thread]
    D --> E[Classify application, GC, JIT, native, carrier]
    E --> F[JFR execution samples / perf]
    F --> G[Find hot method or native stack]
    G --> H[Cross-check quota, GC log, and workload]
    H --> I[Change and re-measure]
```

## 15. Example Scenario Interpretation

Suppose a service shows process CPU near 300% on Linux. `top -H -p 18420` shows:

| TID | CPU | Initial observation |
|---:|---:|---|
| 18683 | 98% | Hottest thread |
| 18691 | 96% | Second hottest thread |
| 18702 | 92% | Third hottest thread |

The thread dump shows that after converting these TIDs to hexadecimal, they match the `nid` of three `http-worker-*` threads. JFR execution samples show all three stacks concentrated in the same payload parsing and validation function.

A grounded conclusion is that parsing/validation code is consuming CPU across multiple workers, rather than generically saying "the JVM is using high CPU." The next step is inspecting payload size, regex/JSON parsing, algorithms, and allocations in that method, then benchmarking again.

If instead the hot TIDs correspond to GC workers, examine allocation rate, heap live set, and GC phases. If JIT compiler threads are hot right after deployment, determine whether warm-up is normal or compilation is being triggered excessively.

The numbers above are hypothetical examples illustrating how to connect process, TID, `nid`, and stack.

## 16. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| 300% process CPU is an invalid metric | In tools counting 100% per core, a process can exceed 100% across multiple cores |
| CPU load average is process CPU utilization | Load average describes system load, not the CPU of a specific PID |
| Java thread ID equals Linux TID | Java ID and native OS TID are different identifiers |
| `tid=0x...` in HotSpot dump is the Linux TID | `nid=0x...` is typically the native thread ID; `tid` is an internal HotSpot structure |
| Decimal TID matches hexadecimal `nid` directly | On Linux/HotSpot, convert decimal TID to hex before comparing |
| `RUNNABLE` proves a thread is actively using CPU | RUNNABLE can mean running, ready to run, or in a native path; check CPU time/samples |
| Thread dump identifies exact CPU-heavy methods | Thread dumps are snapshots; JFR/perf sampling and CPU time show trends over time |
| Hot threads are always application workers | GC, JIT, VM, and native threads can also consume CPU |
| JFR execution samples count every method invocation | It is statistical sampling, not an invocation counter |
| A virtual thread has a fixed OS TID | Virtual threads mount/unmount across carriers; mapping changes over time |
| Host CPU percentage reflects container headroom | You must account for container quota/cpuset and throttling |

## 17. Self-Check Questions

1. Distinguish process CPU time, thread CPU time, and wall-clock time.
2. Why can a process display CPU utilization greater than 100%?
3. How do you use `top -H`, `ps -L`, and `pidstat -t` to find hot TIDs?
4. On Linux/HotSpot, how do `nid` and `tid` in a thread dump differ?
5. Why must decimal TIDs be converted to hexadecimal when matching `nid`?
6. Is `RUNNABLE` sufficient proof that a thread is consuming CPU?
7. Which JVM internal threads can consume significant CPU?
8. How does JFR `jdk.ExecutionSample` help find hot methods, and what are its limitations?
9. How does `ThreadMXBean` provide CPU time, and what conditions must be checked?
10. Why is `ThreadMXBean` not a reliable per-virtual-thread profiling choice?
11. How do CPU quota and throttling change how process CPU is interpreted in containers?
12. Build a workflow from high process CPU down to a hot method or native stack.

## 18. Key Takeaways

Process CPU is the sum of CPU time across many threads inside the JVM. Verify the exact PID, measure per-TID CPU using OS tools, and correlate native TIDs with `nid` in HotSpot thread dumps on applicable platforms. A thread dump provides a snapshot and states; `RUNNABLE` alone does not prove a thread is using CPU. JFR execution samples connect threads to Java stacks, while `ThreadMXBean` can provide CPU time for supported threads. Always account for GC/JIT/internal threads, native code, container quotas, and virtual-thread carrier mapping. Only conclude a method is hot after cross-checking process metrics, per-thread CPU, stack samples, and workload within the same time window.
