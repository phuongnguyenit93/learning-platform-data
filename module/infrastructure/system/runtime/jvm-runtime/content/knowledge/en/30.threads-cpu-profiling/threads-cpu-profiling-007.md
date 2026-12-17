# Evaluating Parallelism, Context Switching, and CPU Throttling

A Java service may increase its thread count yet see throughput plateau, latency climb, and CPU remain underutilized relative to expectations. The cause can be insufficient workload parallelism, threads contending on locks, the OS scheduler constantly context-switching, threads migrating across CPUs, or the container exhausting its CPU quota and getting throttled.

To diagnose properly, separate three questions:

1. **Parallelism:** how many threads can genuinely run concurrently, and does the workload contain enough independent work to utilize those CPUs?
2. **Context switching:** is the OS switching CPUs across too many threads/tasks, and does that switching increase scheduling/cache overhead?
3. **CPU throttling:** is the process being capped on CPU time by cgroup/container limits even while the host still has idle CPU?

This lesson shows how to evaluate all three factors using thread dumps, `ThreadMXBean`, JFR, Linux/Windows tools, and cgroup metrics. You will also run a CPU-bound Java experiment across multiple pool sizes, measure wall time and thread CPU time, and compare context switches and quota throttling.

After this lesson, you will be able to:

- Distinguish concurrency, parallelism, runnable threads, and CPU utilization.
- Estimate usable parallelism from CPU cores, cpuset, and CPU quota.
- Explain voluntary/involuntary context switches and CPU migration.
- Identify oversubscription, lock contention, and scheduling overhead.
- Distinguish CPU saturation from cgroup CPU throttling.
- Measure per-thread CPU time via `ThreadMXBean` where supported by the runtime.
- Use JFR, thread dumps, and OS tools to find CPU-hot threads.
- Read cgroup v2 `cpu.max`, `cpu.stat`, and CPU pressure.
- Choose thread pool/concurrency settings suited for CPU-bound and I/O-bound workloads.

## 1. Concurrency, Parallelism, and CPU Capacity

Concurrency is the ability of multiple tasks to make progress over an interval. Parallelism is multiple tasks genuinely executing simultaneously on multiple CPU execution contexts.

If a process has 100 runnable threads inside a container limited to 2 CPU cores, at any instant typically at most around 2 threads can execute on CPU. The remaining threads wait on the scheduler or resources.

~~~mermaid
flowchart TD
    A["100 runnable Java threads"] --> B["OS scheduler"]
    B --> C["CPU capacity: 2 cores"]
    C --> D["At most ~2 threads run simultaneously"]
    B --> E["Remaining threads wait to be scheduled"]
~~~

Thread count does not equal running thread count. Distinguish:

- **Created/live:** thread has been created and has not terminated.
- **Runnable:** thread is ready to run or running under the Java/OS model.
- **Running:** thread is currently executing on a CPU.
- **Blocked/waiting:** thread is waiting on a monitor, condition, I/O, or event.

Java thread dumps use `RUNNABLE` per the JVM definition; this state does not prove a thread was consuming CPU at the exact instant of capture. To identify CPU-running/hot threads, cross-check OS per-thread CPU or profiler samples.

### 1.1. CPU Cores Are Not Always the Allocated CPU Capacity

A JVM might run:

- On a physical machine with 32 logical processors.
- Inside a container whose cpuset permits only 4 CPUs.
- With a CPU quota equivalent to 1.5 CPUs.
- In an environment sharing CPUs with neighboring containers.

Effective capacity is governed by the permitted CPU set and CPU quota. Sizing solely from host core counts leads to misconfiguration.

### 1.2. `Runtime.availableProcessors()`

`Runtime.getRuntime().availableProcessors()` returns the processor count the JVM considers available to the application. Modern JDKs are container-aware; the value can reflect cpuset or CPU quota depending on runtime and configuration.

This is an integer used for JVM ergonomics, not an exact measure of every CPU constraint. You can override the processor count the JVM uses for certain decisions via:

~~~bash
java -XX:ActiveProcessorCount=2 -jar app.jar
~~~

This option affects how the JVM computes CPU availability; it does not grant extra CPU quota to the container or alter the OS cpuset.

## 2. CPU-Bound vs. I/O-Bound Workloads

Workload characteristics determine appropriate thread counts.

| Workload | Characteristics | Typical fitting model |
|---|---|---|
| CPU-bound | Spends most time computing | Bounded pool close to CPU capacity |
| I/O-bound | Spends most time waiting on network, file, or DB | Can run more concurrent tasks than CPU count |
| Mixed | Combines computation and waiting | Measure CPU phase and wait phase separately; bound dependencies |
| Lock-bound | Many threads wait on the same critical section | Reduce contention/critical section; adding threads rarely helps |

### 2.1. CPU-Bound

Examples: compression, cryptographic hashing, image processing, heavy parsing, or numeric computation. While running, threads consume CPU continuously.

If 4 CPU cores are allocated, raising pool size from 4 to 100 threads does not create 96 more cores. It can grow the runnable queue, context switches, cache disruption, and latency.

### 2.2. I/O-Bound

Examples: requests awaiting databases, HTTP responses, or file reads. Many tasks can exist concurrently while only a small fraction actively use CPU.

A pool larger than CPU count can raise throughput when threads frequently block, yet must still respect connection pool limits, file descriptors, remote quotas, and memory.

Virtual threads support a thread-per-task model for many blocking workloads. However, CPU-bound virtual threads still compete for the same carrier threads and CPU quota; they do not increase hardware parallelism.

### 2.3. Lock-Bound

If 32 threads contend for one monitor where only one thread enters the critical section, increasing pool size may just add waiting threads. Thread dumps and JFR should locate the lock owner and contention duration before adjusting concurrency.

## 3. Oversubscription and Parallelism

Oversubscription occurs when the number of runnable threads competing for CPU significantly exceeds usable CPU capacity.

That does not mean thread count must always equal core count. Pools may need to exceed CPU count when tasks block. What matters is how many runnable threads actively compete for CPU at once and what workload they perform.

### 3.1. Signs of Oversubscription

- High runnable thread count against fixed CPU capacity.
- Context switches/second surge when worker count increases.
- Increasing CPU migrations.
- Throughput fails to scale proportionally with thread count.
- Rising p95/p99 latency.
- Rising CPU cache misses or memory bandwidth pressure if hardware profilers expose them.
- Thread dumps showing many `RUNNABLE` threads on similar stacks.

Do not conclude oversubscription from total thread count alone. A process with thousands of virtual threads waiting on I/O can still use low CPU without oversubscribing carriers.

### 3.2. Estimating Initial Pool Size

For CPU-bound tasks, a common baseline is a pool size near the actually allocated CPU count. Then measure throughput and latency across neighboring values.

For I/O-bound tasks, higher concurrency may be needed, bounded by:

- Ratio of CPU time to wait time.
- Database/HTTP connection capacity.
- File descriptor and socket limits.
- Per-task memory footprint.
- Timeouts and deadlines.
- Queues and backpressure.

Do not substitute a fixed formula for actual measurement. Optimal pool size depends on workload, runtime, container quotas, and dependencies.

## 4. What Is a Context Switch?

A context switch occurs when the OS scheduler pauses a running execution context and switches the CPU to another execution context. The kernel must save and restore required state such as registers and scheduling state. Switching can also affect cache locality and the TLB.

Context switching is normal OS behavior. High counts are not automatically a bug; evaluate whether they surge abnormally alongside latency, throughput, or CPU pressure.

### 4.1. Voluntary Context Switches

A thread voluntarily yields CPU or blocks waiting for an event, such as:

- Waiting on I/O.
- Waiting on a monitor/lock/condition.
- Waiting on a semaphore or future.
- Sleeping or parking.

On Linux, each task's status reports:

- `voluntary_ctxt_switches`

Reading `/proc/<pid>/status` inspects the task with that PID (typically the thread leader); to inspect individual workers, read `/proc/<pid>/task/<tid>/status`. Do not treat the thread leader's counter as the total context switches of the entire process. Use `pidstat` or `perf` to measure process/task metrics per tool semantics. Many voluntary switches can be normal for I/O-bound workloads. If they spike alongside pool wait or lock wait, inspect where threads are blocking.

### 4.2. Involuntary Context Switches

A thread is preempted by the scheduler, such as when its time slice expires or the scheduler selects another runnable task. On Linux, this counter is typically called:

- `nonvoluntary_ctxt_switches`

High involuntary switches can occur when many runnable threads compete for CPU. Compare against CPU quota, runnable queues, process load, and workload.

### 4.3. Context Switch Cost Goes Beyond the Kernel

Costs can include:

- Saving/restoring CPU execution state.
- Scheduler bookkeeping.
- Loss of cache locality when threads move CPUs.
- TLB/cache effects.
- CPU migration and NUMA locality effects.

Not every context switch costs the same. Switching to a thread on the same core behaves differently from migrating across cores. Treat these numbers as supporting evidence rather than a metric to drive to zero.

## 5. CPU Migration and Cache Locality

CPU migration happens when a thread is scheduled onto a different CPU core than it ran on previously. Migration can reduce core-private cache locality and raise memory access latency.

### 5.1. When Does Migration Matter?

- Workloads with large working sets sensitive to cache locality.
- Threads migrating repeatedly across NUMA nodes.
- Changing CPU affinity/cpuset.
- Hosts experiencing heavy competing workloads.
- Perf counters showing rising migrations/cache misses alongside latency.

### 5.2. Do Not Pin Threads Arbitrarily

CPU affinity can help specialized workloads, yet misconfigured thread pinning can:

- Imbalance cores.
- Hinder the scheduler from distributing load.
- Conflict with container cpusets.
- Worsen latency when a pinned core is throttled or busy.

Only tune affinity with profiling evidence and before/after measurements.

## 6. Measuring CPU Time and Wall-Clock Time

Two critical quantities:

- **Wall time:** real elapsed time from start to finish.
- **CPU time:** total time CPUs actually spent executing the thread or process.

A CPU-bound task running for 1 second can have wall time near 1 second and CPU time near 1 second. A task waiting 1 second on network I/O has wall time of 1 second while CPU time can be tiny.

With multiple threads running in parallel, summed thread CPU time can exceed wall time:

~~~text
4 threads each use 1 CPU second concurrently
wall time ≈ 1 second
sum of thread CPU time ≈ 4 CPU seconds
~~~

### 6.1. `ThreadMXBean`

The Java Management API provides `ThreadMXBean` to read CPU time for platform threads when supported by the JVM/OS and enabled.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean =
        ManagementFactory.getThreadMXBean();

if (bean.isThreadCpuTimeSupported()) {
    if (!bean.isThreadCpuTimeEnabled()) {
        bean.setThreadCpuTimeEnabled(true);
    }

    long threadId = Thread.currentThread().getId();
    long cpuNanos = bean.getThreadCpuTime(threadId);
    long userNanos = bean.getThreadUserTime(threadId);
    System.out.println("cpu ns=" + cpuNanos);
    System.out.println("user ns=" + userNanos);
}
~~~

Values may return `-1` if unsupported, disabled, or the thread no longer exists. Enabling CPU-time monitoring can carry overhead; avoid toggling it repeatedly on hot paths.

### 6.2. CPU Time of Virtual Threads

`ThreadMXBean` is not a general-purpose tool for measuring per-virtual-thread CPU time across all virtual threads. Support and semantics depend on the JDK; some legacy thread-management APIs apply only to platform threads. For virtual-thread-heavy applications, use JFR, OS process/thread metrics, and runtime-compatible profilers.

### 6.3. Process CPU and CPU Utilization

Process CPU time is the sum of CPU time across threads in the process. Interpret CPU utilization relative to allocated cores:

- 100% under a single-core convention means one CPU core fully busy.
- A process can exceed 100% when using multiple cores.
- Containers may have fractional quotas or dedicated cpusets, so verify whether your metric exporter defines percentage relative to host or quota.

Always inspect metric units and denominators before drawing conclusions.

## 7. Java Experiment: Pool Size and CPU-Bound Workload

This experiment executes the same CPU-bound workload across varying worker counts. It measures overall wall time and summed per-task thread CPU time. This is an exercise for observing scheduling, not a microsecond-accurate benchmark; use JMH or load tests for rigorous performance conclusions.

Create `ParallelismLab.java`:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;

public final class ParallelismLab {
    private static final int WORK_PER_TASK = 500_000;

    private static long cpuWork(int seed) {
        long value = seed + 0x9E3779B97F4A7C15L;
        for (int i = 0; i < WORK_PER_TASK; i++) {
            value ^= value >>> 12;
            value ^= value << 25;
            value ^= value >>> 27;
            value *= 0x2545F4914F6CDD1DL;
        }
        return value;
    }

    private static void run(int poolSize, int taskCount)
            throws Exception {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();
        if (!bean.isThreadCpuTimeSupported()) {
            throw new UnsupportedOperationException(
                    "Thread CPU time is not supported");
        }
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        ExecutorService pool =
                Executors.newFixedThreadPool(poolSize);
        LongAdder cpuNanos = new LongAdder();
        List<Future<Long>> futures = new ArrayList<>();
        long wallStart = System.nanoTime();
        long checksum = 0;

        try {
            for (int task = 0; task < taskCount; task++) {
                final int seed = task + 1;
                futures.add(pool.submit(() -> {
                    long cpuStart = bean.getCurrentThreadCpuTime();
                    long result = cpuWork(seed);
                    long cpuEnd = bean.getCurrentThreadCpuTime();
                    if (cpuStart >= 0 && cpuEnd >= cpuStart) {
                        cpuNanos.add(cpuEnd - cpuStart);
                    }
                    return result;
                }));
            }

            for (Future<Long> future : futures) {
                checksum ^= future.get();
            }
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }

        long wallNanos = System.nanoTime() - wallStart;
        double wallMs = wallNanos / 1_000_000.0;
        double cpuMs = cpuNanos.sum() / 1_000_000.0;
        double cpuToWall = wallNanos == 0
                ? 0
                : (double) cpuNanos.sum() / wallNanos;

        System.out.printf(
                "pool=%d tasks=%d wall=%.1f ms "
                + "taskCpu=%.1f ms cpu/wall=%.2f checksum=%d%n",
                poolSize, taskCount, wallMs, cpuMs,
                cpuToWall, checksum);
    }

    public static void main(String[] args) throws Exception {
        int poolSize = Integer.parseInt(args[0]);
        int taskCount = Integer.parseInt(args[1]);
        run(poolSize, taskCount);
    }
}
~~~

Compile:

~~~bash
javac ParallelismLab.java
~~~

Run sequentially with the same task count:

~~~bash
java ParallelismLab 1 32
java ParallelismLab 2 32
java ParallelismLab 4 32
java ParallelismLab 8 32
~~~

Select pool sizes based on allocated CPU capacity. If the container has 2 CPUs, try 1, 2, 4, and 8 to observe oversubscription effects.

### 7.1. Reading the Results

- `wall`: real time taken to finish all tasks.
- `taskCpu`: total CPU time measured inside the tasks.
- `cpu/wall`: ratio of total task CPU time to wall time.
- `checksum`: uses the computation result to ensure output is not optimized away.

If `cpu/wall` is near 2, tasks collectively consumed roughly 2 CPU seconds per wall second during the measurement window. This is an average ratio of task CPU time, not an exact core count due to overhead, pool startup, and work outside tasks.

### 7.2. Variables to Control

- Run multiple iterations and record JDK, CPUs, quota, and heap.
- Warm up separately before comparing.
- Keep task count and work per task identical.
- Avoid running noisy background benchmarks concurrently.
- Compare medians or distributions rather than picking the fastest run.
- Use JMH for method-level benchmarking with proper warm-up and forking.

## 8. Measuring Context Switches on Linux

Linux exposes several data sources for measuring context switching.

### 8.1. Process Status

~~~bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' /proc/<pid>/status
~~~

Both counters are cumulative since process creation. Take two snapshots spaced apart and compute the delta:

~~~text
delta = counter_after - counter_before
switches_per_second = delta / elapsed_seconds
~~~

### 8.2. Per-Thread Tracking

~~~bash
for f in /proc/<pid>/task/*/status; do
  echo "$f"
  grep -E 'Name|voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "$f"
done
~~~

This locates threads whose counters climb rapidly. These remain OS counters; match them with thread names, stacks, and JFR to understand why.

### 8.3. `pidstat`

~~~bash
pidstat -w -p <pid> 1
~~~

`pidstat -w` prints per-process/per-thread context switches depending on `sysstat` version. Columns typically include:

- `cswch/s`: voluntary context switches per second.
- `nvcswch/s`: non-voluntary context switches per second.

### 8.4. `perf stat`

Measure context-switch and CPU-migration events:

~~~bash
perf stat -e context-switches,cpu-migrations,task-clock -- java ParallelismLab 4 32
~~~

Or attach to a running process (subject to permissions and kernel):

~~~bash
perf stat -e context-switches,cpu-migrations,task-clock -p <pid> sleep 30
~~~

Perf events may be restricted by `perf_event_paranoid`, container permissions, or kernel configuration. Without privileges, fall back to `pidstat` and `/proc` counters.

### 8.5. `vmstat` and `mpstat`

~~~bash
vmstat 1
mpstat -P ALL 1
~~~

`vmstat` includes a `cs` column for context switches per second in many `procps` versions. `mpstat` shows per-CPU utilization. These tools are system-wide; filter/correlate by process so other processes' activity is not attributed to your Java service.

### 8.6. Per-Thread `top`

~~~bash
top -H -p <pid>
~~~

Displays process threads and CPU usage. Use it to find busy native threads, then take thread dumps or JFR to inspect stacks. OS thread IDs and Java thread IDs can differ; HotSpot thread dumps typically display native IDs in hex in the `nid` field.

## 9. Measuring Context Switches on Windows

Windows has different scheduler and performance counters than Linux. Inspect via Performance Monitor, PowerShell, or Windows Performance Recorder/Analyzer.

### 9.1. Process Snapshot

~~~powershell
Get-Process -Id 12345 |
    Select-Object Id, ProcessName, CPU, Threads, WorkingSet64
~~~

`CPU` is cumulative CPU time per process; `Threads` is current thread count. A single snapshot does not show context switches per second.

### 9.2. Performance Counters

In Performance Monitor, look for counters:

- `System\Context Switches/sec`.
- `Process(java)\% Processor Time`.
- `Process(java)\Thread Count`.
- `Processor(_Total)\% Processor Time`.

Instance names may be `java`, `java#1`, etc. if multiple processes run. Counter names may be localized based on Windows display language.

PowerShell:

~~~powershell
Get-Counter '\System\Context Switches/sec' -SampleInterval 1 -MaxSamples 10
~~~

This is the system-wide context-switch rate. Use WPR/WPA or ETW when per-process/per-thread scheduling analysis is needed.

### 9.3. Windows Performance Recorder/Analyzer

WPR can capture CPU usage and scheduling events; WPA lets you examine thread scheduling, wait reasons, CPU usage, and context-switch timelines. Capturing ETW traces adds overhead and may require elevated privileges. Do not leave heavy traces running long in production without assessing impact.

## 10. Distinguishing Context Switches from Thread Parking and Lock Contention

A thread waiting on a lock can transition to `WAITING`/`BLOCKED` and yield the CPU. Context switching is scheduler mechanics; lock contention is an application/synchronization cause that can lead to waiting.

Examples:

- Many threads awaiting the same monitor: high contention, potentially generating voluntary switches.
- Many runnable CPU-bound threads: can elevate involuntary switches.
- I/O-bound threads awaiting sockets: can generate normal voluntary switches.
- Threads parked waiting on a queue: can be normal when the queue has no work.

### 10.1. Thread Dumps

~~~bash
jcmd <pid> Thread.print -l
~~~

Look for:

- Many `RUNNABLE` threads on the same hot stack.
- Many `BLOCKED` threads on the same monitor.
- Many `WAITING` threads in `LockSupport.park`, `Future.get`, or queues.
- Owner threads holding locks for long periods.
- Pool workers blocked in I/O.

A thread dump is a snapshot. Take multiple dumps spaced seconds apart to see whether threads advance or stay stuck.

### 10.2. Do Not Infer CPU Usage from a Single State

- `RUNNABLE` may be executing or ready to run; it can include native I/O behavior.
- `BLOCKED` typically means waiting on an intrinsic monitor.
- `WAITING` can mean an idle worker or a task waiting on a condition.

Combine thread dumps with CPU profiles and OS metrics to pinpoint CPU-hot threads.

## 11. Using JFR to Locate CPU-Hot Threads

Java Flight Recorder provides timelines and sampling to reveal where the JVM spends CPU.

Start a recording:

~~~bash
jcmd <pid> JFR.start name=cpu-investigation settings=profile duration=2m filename=cpu-investigation.jfr
~~~

Or:

~~~bash
jcmd <pid> JFR.start name=cpu-investigation settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=cpu-investigation filename=cpu-investigation-snapshot.jfr
jcmd <pid> JFR.stop name=cpu-investigation
~~~

Check supported commands:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

### 11.1. Events and Views to Inspect

In JDK Mission Control (JMC), inspect:

- JVM and machine CPU load if matching events exist in the recording.
- Execution samples and hot methods.
- Thread CPU load if provided by the JDK/recording.
- Thread parks, monitor enters, and sleeps.
- Garbage collection and allocation.
- Compilation activity.

`jdk.ExecutionSample` shows stacks sampled while threads were executing. This is sampling, not a trace of every instruction; brief methods or rare events may not appear.

### 11.2. Separating Application CPU from JVM Background CPU

CPU can be consumed by:

- Application worker threads.
- GC workers.
- JIT compiler threads.
- JVM service threads.
- Class loading/verification.
- Profiling/monitoring overhead.

If CPU rises with GC activity, inspect GC events and allocations. If it rises with compilation, check warm-up or code churn. If hot stacks sit inside application methods, optimize those code paths.

### 11.3. JFR Does Not Directly Explain All Throttling

JFR reveals which stacks the JVM executes and CPU load within the process/machine. Cgroup throttling is a kernel scheduling/quota decision; inspect `cpu.stat` or container metrics to confirm. Combine both sources to distinguish "the app wants CPU" from "the kernel capped CPU."

## 12. CPU Throttling in Containers

CPU throttling occurs when a cgroup/container exhausts its allocated CPU quota within a period. Runnable threads must wait until the next period even when the host still has idle CPU.

~~~mermaid
flowchart TD
    A["Runnable Java threads"] --> B["Cgroup CPU quota"]
    B --> C{"Quota left in period?"}
    C -- "Yes" --> D["Scheduled onto CPU"]
    C -- "No" --> E["Cgroup throttled"]
    E --> F["Threads wait for next period"]
    F --> C
~~~

### 12.1. `cpu.max` in cgroup v2

Read (common path in cgroup v2; verify mount and process cgroup path before relying on it):

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Format:

~~~text
<quota> <period>
~~~

Example:

~~~text
50000 100000
~~~

A quota of 50,000 microseconds per 100,000-microsecond period equals an average of 0.5 CPUs. The value:

~~~text
max 100000
~~~

means no `cpu.max` quota is enforced at that cgroup level; limits can still come from cpuset, ancestor cgroups, or host contention.

### 12.2. `cpu.stat`

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Common fields in cgroup v2:

- `usage_usec`: total CPU time used.
- `user_usec` and `system_usec`: user/kernel CPU time breakdown.
- `nr_periods`: number of quota periods elapsed.
- `nr_throttled`: number of periods with throttling.
- `throttled_usec`: cumulative throttled time reported by the cgroup.

Take two snapshots and compute deltas. If `nr_throttled` and `throttled_usec` jump significantly during a latency spike, that evidences cgroup CPU quota capping the workload.

### 12.3. Calculating CPU Quota

For a finite quota:

\[
CPU_{quota} = \frac{quota}{period}
\]

Example:

\[
\frac{150000}{100000} = 1.5\ CPU
\]

This is the average CPU allowed over the quota period, not a guarantee of 1.5 continuous cores at all instants.

### 12.4. `cpuset` and Quota

Quota is not the only constraint:

- `cpuset.cpus.effective` shows which CPUs the cgroup is permitted to run on in cgroup v2 when available.
- `cpu.max` caps CPU time per quota.
- Ancestor cgroups can impose stricter quotas.
- Host contention and CPU weights can affect scheduling.

Usable CPU capacity is bounded by the intersection of these limits. Inspect the full cgroup hierarchy if in-container results disagree with the leaf cgroup files.

### 12.5. CPU Pressure

On Linux with PSI, inspect:

~~~bash
cat /proc/pressure/cpu
cat /sys/fs/cgroup/cpu.pressure
~~~

PSI reports time tasks were delayed waiting for CPU over an interval. File locations and support depend on kernel/cgroup version. Use it to assess contention severity, not as a replacement for quota counters.

## 13. Distinguishing CPU Saturation from CPU Throttling

Both phenomena can yield identical symptoms: stalled throughput and high latency.

| Sign | Host CPU saturation | Cgroup throttling |
|---|---|---|
| Host CPU | Nearly full capacity | Host may still have idle CPU |
| Quota counters | May not climb if no quota | `nr_throttled`/`throttled_usec` climb |
| Runnable queue | Can be high | Can be high during throttled periods |
| Cgroup CPU usage | High relative to quota | Regularly hits quota |
| Impact of adding threads | Can worsen contention | Can exhaust quota earlier in the period |
| Remediation direction | Reduce CPU work or increase host capacity | Adjust quotas/limits or reduce CPU demand |

### 13.1. Example: Small Quota on a Large Host

A host has 32 logical CPUs while a container has a 1-CPU quota. The Java service spawns 8 CPU-bound workers. All 8 are runnable, yet the cgroup only receives roughly one CPU on average. The quota can be exhausted early in each period, leaving all workers waiting.

In this situation:

- `Runtime.availableProcessors()` may reflect container CPU availability per container support, though this should be verified.
- Host-wide CPU utilization may look low.
- Cgroup throttling counters climb.
- Throughput fails to scale with worker count.

Enlarging the thread pool does not enlarge the quota. Review CPU limits, workload, and pool sizing.

## 14. Container CPU Metrics

### 14.1. Docker

~~~bash
docker stats <container>
~~~

Inspect container CPU usage, memory, and PIDs. CPU percentage display may be normalized to host CPUs; check the exact Docker version's definition and do not compare directly against quota-normalized metrics without converting.

### 14.2. Kubernetes

In Kubernetes:

- CPU requests influence scheduling and relative allocation.
- CPU limits are typically enforced as quotas by the runtime/kernel.
- Pods can be throttled whenever workload bursts exceed the CPU limit.

Check usage/throttling via cluster metrics, cAdvisor/Prometheus, or cgroup files. Never conclude from a raw CPU usage percentage without knowing whether it is normalized to request, limit, or node.

### 14.3. CPU Weight/Share

In cgroup v2, `cpu.weight` tunes relative CPU proportion when cgroups contend for CPU. Weight is not a hard quota; when the host has idle CPU, a cgroup can consume more than its weight share unless blocked by a quota.

## 15. Thread Scheduling with Platform and Virtual Threads

Platform threads generally correspond 1:1 with native OS threads for their lifetime. The OS scheduler schedules native threads onto CPUs.

Virtual threads are managed by the JVM scheduler and multiplexed onto a pool of carrier platform threads. Those carriers are the OS threads scheduled onto CPUs.

### 15.1. CPU-Bound Virtual Threads

A virtual thread executing CPU-bound code occupies its carrier while running. Many CPU-bound virtual threads create no extra CPU capacity. When runnable virtual threads outnumber carrier parallelism, they still wait for the scheduler.

### 15.2. Blocking Virtual Threads

For many JVM-supported blocking operations, a virtual thread can unmount from its carrier so the carrier can run another task. This benefits I/O-bound workloads.

However, if blocking occurs in native/foreign code or a non-unmountable runtime situation, the carrier can remain held. Pinning specifics depend on the JDK; JDK 24 improved monitor pinning via JEP 491, while native/foreign calls still require attention.

### 15.3. Thread Count Does Not Indicate Parallelism

A process may have 20,000 virtual threads while only a few hundred are runnable and a handful of carriers run. Total virtual thread count equals neither OS runnable thread count nor required CPUs.

When analyzing virtual threads, inspect:

- Live virtual thread count.
- Carrier/platform thread count.
- CPU load and execution samples.
- Park/blocking durations.
- Pinning events if supported by the JDK.
- CPU quota/cgroup throttling.

## 16. Investigation Workflow: High CPU Without Rising Throughput

### Step 1: Determine Actual Capacity

Record:

- Host logical CPUs.
- Container cpuset.
- CPU quota/period.
- Ancestor cgroup limits.
- `Runtime.availableProcessors()`.
- JVM `-XX:ActiveProcessorCount` if set.

### Step 2: Inspect Process and Per-Thread CPU

Linux:

~~~bash
top -H -p <pid>
pidstat -u -t -p <pid> 1
~~~

Windows: use Process Explorer, Performance Monitor, or WPA to inspect per-thread CPU.

### Step 3: Capture Thread Dumps

~~~bash
jcmd <pid> Thread.print -l
~~~

Identify hot stacks, monitor contention, pool waits, and repeating `RUNNABLE` threads. Do not treat `RUNNABLE` as proof of CPU execution.

### Step 4: Capture JFR

~~~bash
jcmd <pid> JFR.start name=cpu-check settings=profile duration=2m filename=cpu-check.jfr
~~~

In JMC, inspect execution samples, CPU load, GC, and compilation.

### Step 5: Measure Context Switches

Linux:

~~~bash
pidstat -w -p <pid> 1
perf stat -e context-switches,cpu-migrations,task-clock -p <pid> sleep 30
~~~

Compare before and after raising pool size. Watch deltas over identical time windows and identical load.

### Step 6: Check Throttling

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

Read the exact cgroup of the process and any ancestor hierarchy.

### Step 7: Change One Variable

- Decrease/increase worker count.
- Adjust CPU limit if authorized and appropriate.
- Reduce contention or critical sections.
- Reduce CPU work or allocations.
- Test platform vs. virtual threads for the specific workload.

Re-measure throughput, latency, CPU time, context switches, and throttling counters.

## 17. Analyzing Results in a Table

A report can use a table like:

| Configuration | Pool size | Wall time | Task CPU time | Context switches/s | Throttled periods | Throughput |
|---|---:|---:|---:|---:|---:|---:|
| A | 1 | | | | | |
| B | CPU quota | | | | | |
| C | 2 × quota | | | | | |
| D | 4 × quota | | | | | |

Keep workload, inputs, and observation window constant. Also record p95/p99 if measuring a request service. Single runs can be skewed by warm-up, GC, host noise, and thermal state.

### 17.1. How to Interpret

- Pool size rises, throughput rises, latency drops: previously underutilizing available parallelism.
- Pool size rises, context switches rise, throughput stalls: likely oversubscription or contention.
- CPU quota regularly hit and throttled time rises: container is CPU-limited.
- High host CPU without cgroup throttling: likely host contention or CPU saturation.
- Low thread CPU time with high wall time: tasks likely spend significant time waiting.
- High CPU time in GC/JIT stacks: runtime background work accounts for part of CPU demand.

Never rely on a single metric to diagnose root cause.

## 18. Mistakes When Tuning Thread Counts

- Setting pool size to host core count while ignoring container quota.
- Increasing thread count because CPU utilization is low without checking whether tasks are blocked or awaiting locks.
- Assuming many `RUNNABLE` threads mean many CPU cores are busy.
- Using total thread count to judge virtual-thread parallelism.
- Ignoring CPU throttling while host CPU shows spare capacity.
- Reading context-switch counters without taking time-window deltas.
- Treating every voluntary switch as bad.
- Treating every `TIMED_WAITING` or parked thread as an error.
- Pinning threads to CPUs without profiling evidence.
- Raising quota without checking host/node capacity and downstream systems.
- Running a heavy profiler during baseline measurement.
- Comparing two runs with different workloads, JDKs, or container limits.

## 19. Parallelism and Throttling Evaluation Checklist

### Capacity

- [ ] Record host CPUs and cpuset.
- [ ] Record cgroup quota/period and ancestor limits.
- [ ] Record `Runtime.availableProcessors()`.
- [ ] Check `-XX:ActiveProcessorCount` if present.
- [ ] Classify workload as CPU-bound, I/O-bound, or mixed.

### Scheduling

- [ ] Distinguish live, runnable, and running threads.
- [ ] Measure voluntary/involuntary context switches.
- [ ] Track CPU migrations if relevant.
- [ ] Inspect per-thread CPU usage.
- [ ] Capture multiple thread dumps within the window.
- [ ] Capture JFR execution samples and CPU load.

### Throttling

- [ ] Read `cpu.max`.
- [ ] Convert quota/period into equivalent CPU count.
- [ ] Compute deltas for `nr_throttled` and `throttled_usec`.
- [ ] Check `cpu.pressure` if available.
- [ ] Compare cgroup metrics against host CPU.

### Optimization Verification

- [ ] Test multiple pool sizes under the same workload.
- [ ] Warm up and repeat runs sufficiently.
- [ ] Measure throughput and p95/p99.
- [ ] Monitor GC, JIT, and allocations.
- [ ] Change one variable at a time.
- [ ] Record JDK, flags, CPU quota, and environment.

## 20. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| 100 threads means 100 threads run in parallel | Parallelism is bounded by CPU capacity and the scheduler |
| `availableProcessors` always equals host core count | Container awareness, cpuset, quota, and JVM flags can change it |
| Increasing pool size always increases throughput | Oversubscription and contention can flatten or drop throughput |
| Context switches are always bad | They are normal OS activity; evaluate correlation with latency and CPU |
| Voluntary switches prove lock contention | They can come from I/O, park, conditions, or locks |
| Involuntary switches prove CPU quota | Inspect scheduler pressure and cgroup throttling counters |
| `RUNNABLE` in thread dump means using CPU | `RUNNABLE` does not cleanly distinguish running from runnable/native boundary |
| Low host CPU means container is unrestricted | Quota can exhaust within a period even when host has idle CPU |
| 100% CPU always means the whole machine is busy | Metrics can be normalized to one core or container quota |
| Virtual threads create extra CPU cores | Virtual threads improve concurrency, not hardware parallelism |
| `ThreadMXBean` measures all virtual threads | Virtual-thread CPU-time support is not equivalent to platform threads |
| CPU quota and CPU weight are identical | Quota is a per-period cap; weight is relative share under contention |

## Key Takeaways

Concurrency is multiple tasks progressing; parallelism is multiple tasks genuinely running simultaneously. Created thread count does not tell you running thread count. For CPU-bound workloads, pools larger than CPU capacity can cause oversubscription, raising context switches and latency without raising throughput. For I/O-bound workloads, concurrency higher than CPU count can make sense yet must still be bounded by connections, memory, and dependencies.

Context switching is normal OS behavior. Voluntary switches generally occur when threads block or yield; involuntary switches generally result from scheduler preemption. Read counters as deltas, and combine per-thread CPU, thread dumps, JFR execution samples, and CPU migrations. Never treat `RUNNABLE` as proof a thread is consuming CPU.

In containers, CPU quotas can throttle a service even when host CPUs sit idle. Inspect cgroup `cpu.max`, `cpu.stat`, and CPU pressure; compute quota/period and check ancestor cgroups. `Runtime.availableProcessors()` informs JVM ergonomics yet does not replace checking actual quotas. Choose pool sizes experimentally using identical workloads while measuring wall time, CPU time, throughput, p95/p99, context switches, and throttling. Adjust configuration only after identifying the bottleneck.
