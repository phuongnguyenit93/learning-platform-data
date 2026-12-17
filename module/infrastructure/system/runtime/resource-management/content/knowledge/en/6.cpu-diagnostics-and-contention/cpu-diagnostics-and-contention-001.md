# Distinguishing Process, Thread, and Container CPU

In the **RUNTIME_RESOURCE_MANAGEMENT** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control the lifecycle of allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to troubleshoot bottlenecks or leaks. When CPU spikes or requests slow down, you must accurately identify which scope is consuming CPU: the entire container, a single process, or a specific thread.

These three scopes are related but not interchangeable. Container CPU reflects the total CPU time consumed by tasks within the cgroup scope being measured. Process CPU is the sum of CPU across the threads belonging to that process. Thread CPU shows how much CPU time a specific execution thread is consuming. Misreading the scope can lead to wrong conclusions, such as assuming the JVM uses little CPU while a sidecar has exhausted the container quota, or blaming a single thread just because total process CPU is high.

## 1. Three CPU Measurement Scopes

### Thread CPU

A thread is the unit of execution scheduled by the scheduler. In an operating system, each thread can execute on one logical processor at a time. Thread CPU time is the total time the thread actually runs on the CPU during the measurement interval; time spent sleeping, waiting for I/O, or waiting for a lock is generally not counted in CPU time.

Measuring per-thread CPU helps find threads performing heavy computation, for example:

- Request-handling threads running tight loops or serializing large payloads.
- GC threads or JIT compiler threads consuming CPU inside the JVM.
- Worker threads processing messages or background jobs.
- Scheduler, telemetry, or logging threads performing background work.

A thread with low CPU time but high wall-clock time is usually spending much of its time waiting. Inspect thread state and stack traces to distinguish I/O wait, monitor/lock wait, park, sleep, or runnable.

### Process CPU

A process is a running program instance. On Linux, the threads of a process are represented as tasks within the same thread group. Process CPU time is typically the sum of user CPU time and system CPU time across all threads belonging to that process.

For a JVM, process CPU includes several kinds of threads:

- Application threads serving requests or jobs.
- Garbage collector and memory management threads.
- JIT compiler and runtime service threads.
- Threads handling networking, timers, logging, metrics, and frameworks.

Therefore, high JVM process CPU does not automatically mean a specific piece of business code is hot. You must break it down by thread or use a profiler to identify the consuming component.

### Container CPU

Containers are typically resource-isolated using cgroups. Cgroup CPU usage reflects the CPU time of tasks within the cgroup scope according to how the kernel and runtime are configured. It may include multiple processes inside the container, such as the JVM, helper processes, or agents running in the same container. At the Pod level, the cgroup scope may encompass multiple containers depending on the runtime and monitoring system configuration.

Container CPU must be read alongside quota, cpuset, and CPU weight:

- **Quota** caps the total CPU time that can be consumed within a period.
- **Cpuset** restricts the set of logical processors on which tasks are allowed to run.
- **Weight/shares** determine relative weighting when cgroups contend for CPU.

A container may appear to use less CPU than a JVM process if the process is not the sole workload in the measured scope or if the metric is reading from a different cgroup. Container CPU can also be higher than JVM CPU because a sidecar or another process is running in the same scope.

## 2. CPU Time, Wall-Clock Time, and CPU Percentage

**CPU time** is the time the processor actually spends executing instructions for a task. **Wall-clock time** is the elapsed time according to a real-world clock. These two quantities answer different questions.

For example, if a thread uses 200 ms of CPU within a 1-second wall-clock interval, the thread has consumed 0.2 CPU-seconds in that window. If the thread runs continuously on one logical processor for 1 full second, it consumes approximately 1 CPU-second.

CPU percentage is typically calculated from the difference in CPU time between two samples:

\[
CPU\% = \frac{\Delta CPU\ time}{\Delta wall\ time} \times 100
\]

Under the convention where one fully busy logical processor equals 100%, a process running concurrently across two logical processors can display around 200%. This is a common display convention in Linux tools like `top`, whereas other dashboards may normalize against total host CPU or container quota.

For example, if a process accumulates 15 CPU-seconds over 10 seconds:

\[
CPU\% = \frac{15}{10} \times 100 = 150\%
\]

The process has consumed an average equivalent of 1.5 logical processors over the measurement window. If the container has a 2-CPU quota, that consumption equals 75% of the quota. If a dashboard normalizes against 16 host logical processors, the value might only be around 9.4%. All three numbers can describe the exact same amount of CPU time using different denominators.

When reading CPU percentage, always identify the denominator:

| Normalization method | Denominator | Interpretation |
|---|---|---|
| Per logical processor | 1 CPU-second per second | 100% equals one fully busy logical processor; multi-threaded processes can exceed 100% |
| Per entire host | Total host CPU capacity | 100% equals all logical processors on the host busy per metric convention |
| Per container CPU quota | Maximum CPU time allowed by quota | 100% equals the container consuming its full quota on average over the measurement window |
| Core-equivalent | Average number of CPUs used | For example, 1.5 CPU means consuming an average equivalent of 1.5 CPU-seconds per second |

Never compare two percentage charts without confirming that they use the same denominator, window, and aggregation method.

## 3. Process and Thread CPU on Linux

### Checking Process CPU

Useful commands include:

```bash
# View process and CPU/memory usage over time
top -p <PID>

# Snapshot of CPU, cumulative CPU time, and command
ps -p <PID> -o pid,ppid,pcpu,etime,time,stat,comm

# Sample process CPU every second
pidstat -u -p <PID> 1
```

`top` displays usage over its refresh window and can show multi-threaded processes exceeding 100%. `ps %CPU` is usually a lifetime average since process startup rather than an instantaneous measurement; keep this in mind when comparing it against per-second dashboard samples.

### Checking Per-Thread CPU

You can inspect threads with `top -H`, `pidstat -t`, or `ps -L`:

```bash
# Display threads of a process in top
top -H -p <PID>

# Per-thread CPU, sampled every second
pidstat -t -u -p <PID> 1

# List thread ID, CPU, state, and name
ps -L -p <PID> -o pid,tid,psr,pcpu,stat,comm
```

On Linux, the thread ID (TID) is the task ID of the thread. `psr` generally indicates the logical CPU on which the thread was last observed or currently running at sample time; it does not prove the thread is permanently pinned to that CPU.

In `top -H`, a thread with high CPU helps narrow down which TID to investigate. However, threads can exit or reuse TIDs during sampling; correlate timestamps and stack traces. JVM thread names are often more helpful than a raw TID alone when correlating OS data with JFR or thread dumps.

### Reading Data from procfs

Linux exposes CPU data under `/proc`:

```bash
# Cumulative CPU information for the process
cat /proc/<PID>/stat

# CPU information for a single thread
cat /proc/<PID>/task/<TID>/stat

# Names of threads
for f in /proc/<PID>/task/*/comm; do cat "$f"; done
```

In `/proc/<PID>/stat`, the `utime` and `stime` fields represent CPU time in user mode and system mode, respectively, expressed in clock ticks. You must parse field positions carefully because the `comm` field is enclosed in parentheses and may contain spaces. To calculate CPU% manually, take the delta of `utime + stime` between two reads, convert clock ticks to seconds using `_SC_CLK_TCK` (e.g., via `getconf CLK_TCK`), and divide by the corresponding elapsed wall-clock time.

`/proc/<PID>/task/<TID>/stat` provides similar information at the thread level. The sum of CPU time across existing threads approximates the process CPU time; discrepancies can occur due to exited threads, non-simultaneous sample timestamps, or differences in how tools aggregate values.

## 4. Container CPU via cgroup

### Identifying a Process's cgroup

On Linux, you can check which cgroup a process belongs to with:

```bash
cat /proc/<PID>/cgroup
```

With cgroup v2, the line typically has the form `0::/path/to/cgroup`. The actual path inside a container may be affected by cgroup namespaces and mount points; do not assume the file always resides directly at `/sys/fs/cgroup` without verifying mounts.

### CPU Usage in cgroup v2

In cgroup v2, `cpu.stat` typically contains these counters:

```bash
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
```

Common fields:

- `usage_usec`: total CPU time consumed, in microseconds.
- `user_usec`: CPU time in user mode.
- `system_usec`: CPU time in kernel mode.
- `nr_periods`: number of quota enforcement periods elapsed.
- `nr_throttled`: number of periods in which the cgroup was throttled.
- `throttled_usec`: total time spent throttled as recorded by the kernel.

Available fields may vary by kernel and controller version. `usage_usec` is a cumulative counter; take two samples to calculate the consumption rate:

\[
CPU_{cores} = \frac{\Delta usage\_usec}{\Delta wall\_usec}
\]

For example, if `usage_usec` increases by 1,200,000 microseconds over a 1,000,000-microsecond wall-clock window:

\[
CPU_{cores} = \frac{1,200,000}{1,000,000} = 1.2
\]

The container used an average equivalent of 1.2 CPUs during that window.

### Reading Quota and Calculating Container Percentage

In cgroup v2, `cpu.max` has the format `quota period` in microseconds. For example:

```text
150000 100000
```

Equivalent quota capacity:

\[
CPU_{quota} = \frac{150000}{100000} = 1.5\ CPU
\]

If the container consumes an average of 1.2 CPUs, utilization relative to the quota is:

\[
CPU\%_{quota} = \frac{1.2}{1.5} \times 100 = 80\%
\]

If `cpu.max` returns `max 100000`, there is no hard quota on this controller. In that case, you cannot compute a percentage against a finite quota; inspect cpuset, CPU weight, and host capacity instead.

### cgroup v1

In cgroup v1, CPU accounting is typically provided through the `cpuacct` controller, such as `cpuacct.usage` in nanoseconds. CPU quota can be found in `cpu.cfs_quota_us` and `cpu.cfs_period_us`; cpuset resides in the `cpuset` controller. Mount paths and controller names depend on system configuration.

Do not mix units between cgroup v1 and v2. When calculating CPU cores, both numerator and denominator must use the same time unit; when computing quota percentage, use the quota and period from the exact same cgroup.

### Verifying the cgroup Scope

A Pod may have a parent cgroup containing multiple containers or child cgroups. A container metric may read the container's dedicated cgroup, while a Pod metric reads the parent cgroup. When comparing JVM CPU against container/Pod CPU, verify the exact cgroup path and whether the metric includes auxiliary processes or descendant cgroups. Never compare a single JVM process to an entire Pod cgroup while expecting the two numbers to match.

## 5. Why Process CPU and Container CPU Differ

Common causes include:

1. **Multiple processes in the container:** helper processes, log agents, or sidecars consuming CPU within the measured cgroup scope.
2. **Scope mismatch:** JVM process CPU is compared against the Pod cgroup or a broader parent cgroup.
3. **Different sampling windows:** process and container metrics are scraped at different timestamps or intervals.
4. **Different normalizations:** one metric shows core-equivalents while the other shows host percentage or quota percentage.
5. **Thread termination or process churn:** aggregated thread CPU and process counters may diverge slightly between reads.
6. **Different CPU accounting sources:** one tool reads from procfs while another reads from cgroups or runtime metrics.
7. **Process outside the observed container:** PID namespaces and cgroup namespaces can cause PID or path confusion.

For example, the JVM consumes 0.9 CPU, a telemetry agent consumes 0.2 CPU, and an auxiliary process consumes 0.1 CPU. Together the container uses about 1.2 CPU. If an operator looks only at the JVM process, they will see 0.9 CPU and miss the remaining consumption eating into the quota.

## 6. High CPU Does Not Mean Threads Are Actively Computing

CPU accounting shows how much CPU time was consumed, not what work a thread is doing. To diagnose effectively, distinguish thread states:

| Thread state | Common meaning | What to inspect |
|---|---|---|
| RUNNABLE | Thread is ready to run or running on CPU; in the JVM this state does not prove the thread is continuously executing on a CPU | Cross-check thread CPU time, OS TID, stack trace, and profiler |
| BLOCKED | Thread is waiting for a monitor lock in the JVM | Inspect the lock holder, lock contention, and wait duration |
| WAITING | Thread is waiting indefinitely for a condition or signal | Inspect stack trace, monitor, condition, future, or queue |
| TIMED_WAITING | Thread is waiting with a timeout, sleeping, or parked | Inspect timeouts, schedulers, and retry/polling logic |
| OS-level I/O wait | Thread/process is waiting on I/O; not always mapped to a single equivalent Java state | Inspect syscalls, network/disk latency, and tracing |

A `RUNNABLE` thread may be waiting for the scheduler to allocate CPU; a `WAITING` thread may consume no CPU while still holding resources. A polling loop or spin-wait can keep a thread runnable and burn CPU without completing useful work.

## 7. Measuring Per-Thread CPU in the JVM

Java provides `ThreadMXBean` to query CPU time for platform threads when supported by the JVM and OS:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

if (bean.isThreadCpuTimeSupported()) {
    if (!bean.isThreadCpuTimeEnabled()) {
        bean.setThreadCpuTimeEnabled(true);
    }

    for (long threadId : bean.getAllThreadIds()) {
        long cpuNanos = bean.getThreadCpuTime(threadId);
        long userNanos = bean.getThreadUserTime(threadId);
        if (cpuNanos >= 0) {
            System.out.printf(
                "threadId=%d cpuMs=%.3f userMs=%.3f%n",
                threadId,
                cpuNanos / 1_000_000.0,
                userNanos / 1_000_000.0
            );
        }
    }
}
```

`getThreadCpuTime()` returns the cumulative CPU time of the thread in nanoseconds; a negative value indicates it is unsupported, disabled, or the thread no longer exists, depending on the situation. To compute per-thread CPU%, take two samples for the same thread ID and divide the CPU time delta by the wall-clock interval.

Enabling thread CPU time can introduce overhead depending on the JVM and platform. Avoid polling all threads too frequently in applications with a large number of threads; measure the overhead and use an appropriate sampling interval.

### Platform Threads vs. Virtual Threads

`ThreadMXBean` and OS tools typically associate CPU time with platform/native threads. Virtual threads are scheduled onto carrier platform threads; actual CPU is consumed while a virtual thread is mounted and running on its carrier. Therefore, measuring CPU by OS TID or `ThreadMXBean` does not automatically report exact CPU time for each virtual thread as if it were a dedicated platform thread.

For applications heavily using virtual threads, use JFR, a virtual-thread-aware profiler, or task-level tracing to correlate virtual thread activity with carrier threads and call paths. At the same time, monitor process and container CPU to track total capacity consumption.

## 8. Using JFR and Profilers to Map CPU to Code

Once you identify a hot process or thread, you need to locate the methods and call paths consuming CPU. Suitable tools include:

- **Java Flight Recorder (JFR):** records CPU load, execution samples, threads, locks, allocations, GC, and JVM events. Use short profile recordings under representative load to pinpoint call paths.
- **async-profiler:** a sampling profiler that generates CPU flame graphs and supports analyzing Java and native stacks depending on the environment.
- **`perf` on Linux:** observes CPU cycles, instructions, context switches, and OS-level call stacks; requires appropriate permissions and kernel configuration.
- **Thread dumps:** show stack traces and thread states at a point in time; useful for finding loops, locks, or waits, though a single dump does not measure CPU time.

Example starting an application with JFR profiling enabled:

```bash
java -XX:StartFlightRecording=filename=cpu-diagnostic.jfr,settings=profile,dumponexit=true -jar service.jar
```

Or attach JFR to a running process with `jcmd` if the JDK and attach permissions allow:

```bash
jcmd <PID> JFR.start name=cpu-diagnostic settings=profile duration=60s filename=cpu-diagnostic.jfr
```

In production deployments, keep recording durations concise, protect recording files since they may contain class names, method names, and operational data, and evaluate overhead before enabling continuous profiling.

## 9. Identifying CPU Contention and Throttling

CPU contention occurs when there are more runnable tasks than available CPU capacity or when tasks compete for execution resources. Common symptoms include:

- CPU usage remaining near allocated capacity for extended periods.
- Growing run queues or many runnable threads waiting for the scheduler.
- Throughput plateauing despite increased concurrency.
- p95/p99 latency rising alongside CPU usage or throttling.
- Rapid increases in cgroup `nr_throttled` and `throttled_usec`.
- Elevated context switches, lock contention, or cache/memory stalls.

**CPU throttling** happens when a cgroup is prevented from running after exhausting its CPU quota within a period. It indicates that the quota is taking effect, though it must be interpreted together with usage and latency. A small rise in `nr_throttled` during burst traffic is not necessarily an incident; sustained throttling accompanied by SLO degradation warrants investigation.

Linux Pressure Stall Information (PSI) reports how long tasks are delayed due to resource scarcity. `cpu.pressure` can show the fraction of runnable workload delayed waiting for CPU. PSI complements utilization and throttling: a container with high utilization and low pressure may be using CPU efficiently, whereas rising pressure indicates tasks are ready to run but forced to wait. Available fields and exact interpretation depend on the kernel.

```bash
cat /proc/pressure/cpu
cat /sys/fs/cgroup/cpu.pressure
```

The cgroup PSI path may not be mounted or enabled in every environment. Do not assume PSI is zero if the system does not expose the file or metric.

## 10. Diagnostic Workflow from Container to Thread

When a dashboard reports high container CPU, narrow down from broad scope to specific code:

1. **Confirm the scope:** determine whether the metric represents container, Pod, process, or host; verify cgroup path, PID namespace, quota, cpuset, and CPU% normalization.
2. **Check total container CPU:** take two samples of `usage_usec` or `cpuacct.usage`, calculate CPU cores, and compare against quota/limits. Check `nr_throttled`, `throttled_usec`, and CPU pressure.
3. **List processes in the cgroup:** determine whether the JVM is the main consumer or if sidecars, agents, or helper processes contribute significantly.
4. **Measure JVM process CPU:** use `pidstat`, `top`, or procfs over the same time window; compare process CPU against cgroup CPU.
5. **Find hot threads:** use `top -H`, `pidstat -t`, or `ps -L`; record TID, thread name, CPU%, and state.
6. **Correlate TID with Java threads:** use `jcmd <PID> Thread.print`, JFR, or a profiler to obtain thread names and stack traces. For tools displaying native TIDs in hexadecimal, convert bases accurately before matching against decimal Linux TIDs.
7. **Identify call paths:** use JFR, async-profiler, or `perf` to locate hot methods, GC/JIT activity, spin loops, lock contention, or native code.
8. **Verify hypotheses:** change a single factor such as algorithm, concurrency, quota, or pool settings; rerun the same workload and compare CPU time/request, throughput, p95/p99, and errors.

Do not start by enlarging thread pools before knowing which process or thread is consuming CPU. Increasing concurrency while a container is already throttled can increase queued tasks without improving throughput.

## 11. Example: JVM Uses 1.1 CPU While Container Uses 1.8 CPU

A container has a quota of 2 CPUs. Over a 10-second window, the cgroup metric increases by 18 CPU-seconds, averaging 1.8 CPUs. Over the same window, the JVM process increases by 11 CPU-seconds, averaging 1.1 CPUs. Thus roughly 0.7 CPU is being consumed by other tasks within the cgroup scope—or due to inconsistent measurement scopes.

The operations team lists running processes and discovers a telemetry agent using about 0.5 CPU and an auxiliary process using about 0.2 CPU. Together they align with the cgroup total of nearly 1.8 CPU. Looking solely at the JVM would have falsely suggested the container had plenty of headroom left.

Next, `top -H -p <PID>` reveals one JVM worker thread accounting for most of the process CPU. A thread dump shows the worker processing large JSON payloads; JFR confirms CPU time is concentrated in serialization and buffer copying. The team optimizes serialization and reduces payload copies, then reruns the same load.

A valid outcome should show lower CPU time per request, higher or steady successful throughput at the same load, improved p95/p99 latency, no increase in error rate, and restored container CPU headroom. If JVM CPU drops while the telemetry agent continues to climb, the container quota can still become saturated.

## 12. Common Mistakes

| Mistake | Why it is wrong | Correct approach |
|---|---|---|
| Treating 100% process CPU as the entire container being out of CPU | 100% may equal only one logical processor; the container may have a multi-CPU quota | Verify the denominator and inspect cgroup usage/quota |
| Assuming process CPU must equal container CPU | The cgroup may contain multiple processes or use a different measurement scope | List all processes and verify the exact cgroup |
| Assuming a `RUNNABLE` thread is definitely running on CPU | JVM `RUNNABLE` threads may be waiting for the scheduler | Cross-check thread CPU time and OS sampling |
| Using `ps %CPU` as an instantaneous metric | The value is usually a lifetime average since process start | Use `top`, `pidstat`, or CPU time deltas |
| Looking only at CPU usage while ignoring throttling | Usage can appear capped by quota and normalization | Inspect `cpu.stat`, quota, and CPU pressure |
| Treating `availableProcessors()` as physical core count | The JVM returns runtime-available processors, which may be logical processors or quota-constrained | Compare against topology, cgroups, and benchmarks |
| Increasing thread pools to fix high CPU | More threads can increase contention and throttling | Profile hotspots, compute CPU demand, and benchmark concurrency |
| Using a single thread dump to identify hot threads | A thread dump is only a point-in-time state/stack snapshot | Combine multiple dumps, CPU time, and a profiler |

## 13. Key Takeaways

- Thread CPU measures execution time of one thread; process CPU sums all threads in the process; container CPU measures CPU time of tasks within the cgroup scope.
- CPU time differs from wall-clock time; a multi-threaded process can exceed 100% when one logical processor equals 100%.
- CPU percentage depends on its denominator: one logical CPU, the entire host, or the container quota.
- On Linux, `top -H`, `pidstat -t`, `ps -L`, and `/proc/<PID>/task/<TID>/stat` help locate CPU-consuming threads.
- Cgroup `cpu.stat`, `cpu.max`, `cpuset.cpus.effective`, and PSI expose container CPU, quota, and contention.
- JVM `ThreadMXBean` supports platform thread CPU time; for virtual threads, use JFR or a profiler to map tasks to carrier threads.
- JFR, async-profiler, and `perf` pinpoint hot methods and call paths; thread dumps only provide state and stack snapshots.
- Diagnostics should progress from cgroup to process, process to thread, and thread to method; after optimization, re-benchmark under the same workload.

Accurately distinguishing container, process, and thread CPU helps pinpoint who is consuming compute capacity, detect throttling, and isolate hot call paths. By combining CPU accounting with profiling, latency, and throughput data, engineering teams can choose targeted fixes rather than blindly tuning concurrency based on an ambiguous CPU number.
