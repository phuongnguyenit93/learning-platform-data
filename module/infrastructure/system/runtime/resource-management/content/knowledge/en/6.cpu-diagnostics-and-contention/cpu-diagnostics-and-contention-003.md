# Capturing Multiple Thread Dumps to Identify CPU-Consuming Threads

## 1. Why Multiple Thread Dumps Are Needed

When a JVM process experiences high CPU, knowing how many threads the application has or taking a single thread dump is rarely enough to pinpoint the root cause. A thread dump is a point-in-time snapshot of thread states. It shows each thread's state and current stack frames, but a single snapshot cannot reveal how much CPU a thread consumed over an interval.

A thread in the `RUNNABLE` state may be actively running on CPU, ready to be scheduled CPU time, or executing a native call. A `WAITING` thread is typically waiting for an event, lock, or other work. Therefore, you cannot identify CPU-burning threads simply by counting `RUNNABLE` threads.

To locate threads genuinely consuming CPU, combine two types of evidence:

- **Per-thread CPU from the OS or JMX:** shows which threads actually burned CPU during a measurement interval.
- **Multiple timestamped thread dumps:** show what code those threads were executing and whether their stacks repeat or change over time.

When the same thread exhibits high CPU usage across multiple measurement intervals and appears with similar stacks across multiple dumps, you have strong evidence to investigate that code path. This narrows the scope from "the JVM process has high CPU" down to a specific thread and execution path.

## 2. Overall Diagnostic Workflow

A practical workflow consists of the following steps:

1. Identify the PID of the high-CPU JVM and record the timestamp, CPU level, available cores, and container CPU limits if applicable.
2. Measure per-OS-thread CPU over a long enough interval to surface prominent threads.
3. Capture multiple thread dumps of the same PID, spaced a few seconds apart, recording the timestamp for each dump.
4. Map the OS thread ID to `nid` in the thread dumps.
5. Compare each thread's CPU against its thread name, state, and stack trace across snapshots.
6. Categorize the cause: CPU-bound loop, lock contention, I/O wait, GC, JIT, or native code.
7. Use a profiler or JFR to confirm the CPU-consuming methods before modifying code or configuration.

```mermaid
flowchart TD
    A[JVM process CPU spikes] --> B[Measure per-OS-thread CPU]
    B --> C[Capture multiple thread dumps for same PID]
    C --> D[Map TID to nid]
    D --> E[Correlate CPU, state, and stack]
    E --> F{Which pattern stands out?}
    F -->|Repeating stack, high CPU| G[Investigate loop or expensive method]
    F -->|Many threads waiting on same lock| H[Investigate lock owner and contention]
    F -->|GC/JIT/native prominent| I[Cross-check JFR, GC logs, native profiler]
    G --> J[Confirm via profiling]
    H --> J
    I --> J
    J --> K[Fix and re-measure]
```

## 3. Measuring Per-Thread CPU at the OS Level

### 3.1. Linux: Identifying Threads Using CPU

On Linux, `top -H` displays individual threads of a process. For example:

```bash
top -H -p 24680
```

Replace `24680` with the actual JVM PID. The `PID` column in thread mode typically shows the operating system thread ID (TID). You can use `ps` for a text-based snapshot:

```bash
ps -L -p 24680 -o pid,tid,pcpu,stat,comm
```

To collect per-thread CPU over an interval, use `pidstat` if `sysstat` is installed:

```bash
pidstat -t -p 24680 1 10
```

This command samples every second for 10 iterations. Record TIDs with high CPU and observe whether they remain elevated in subsequent samples or spike only briefly.

Thread CPU percentage on Linux is usually reported relative to one logical CPU: a fully busy thread can show near 100%. Total process CPU can exceed 100% when multiple threads execute concurrently across multiple cores. Read the convention of the tool in use and compare against the number of cores or CPU quota actually allocated to the process.

### 3.2. Containers and CPU Quota

Inside a container, a process may see many host logical CPUs while being constrained by a CPU quota or cpuset. For example, a process running on a 16-core machine may be granted a quota equivalent to only 2 cores. In that case, total CPU usage and throttling time must be evaluated together.

If container CPU hits its quota, threads receive less execution time even when many are `RUNNABLE`. Inspect container CPU throttling, CPU quota, and cpuset before concluding the application needs more threads or more CPUs. Adding threads while quota remains fixed can worsen contention and context switching.

### 3.3. Tools on Other Operating Systems

On Windows, Process Explorer can show Java process threads, TIDs, and per-thread CPU usage. On other operating systems, use equivalent tools capable of listing native thread IDs and CPU time. The principle remains identical: capture the TID of the high-CPU thread and match it to the native ID in the JVM thread dump.

## 4. Capturing Multiple Thread Dumps of the Same JVM

### 4.1. Prefer `jcmd`

For HotSpot/OpenJDK, `jcmd` is typically the most convenient choice for capturing thread dumps:

```bash
jcmd 24680 Thread.print -l > thread-1.txt
```

Wait briefly, then capture again for the same PID:

```bash
jcmd 24680 Thread.print -l > thread-2.txt
```

```bash
jcmd 24680 Thread.print -l > thread-3.txt
```

Capturing 3 to 5 dumps spaced about 5 to 10 seconds apart is a practical starting point for an initial investigation. This spacing is only a guideline; adjust based on how long the CPU spike lasts and the cost of taking dumps. If a spike lasts only a few hundred milliseconds, use continuous sampling profiling rather than relying on discrete dumps.

`Thread.print -l` instructs the JVM to print thread details along with relevant lock information. `jstack -l <pid>` can be used if available in the environment, though you should stick to one consistent capture method and the same JVM PID throughout an observation series.

Record external timestamps around each capture, for example:

```bash
date -Ins
jcmd 24680 Thread.print -l > thread-1.txt
date -Ins
```

Store dumps in a location with sufficient disk space and protect them according to operational data policies. Thread dumps can expose class names, thread names, SQL, URLs, file paths, or sensitive application details present in stacks.

### 4.2. Capturing Dumps Safely in Production

Thread dumps are usually lighter than heap dumps, but they still place load on the JVM—especially when tens of thousands of platform threads exist. With virtual threads, how dumps are captured and how threads are displayed depend on the JDK version and command used. Avoid capturing dumps continuously at high frequency without assessing overhead. Start with a few snapshots and monitor file sizes and latency impact.

Ensure every dump comes from the same PID and an uninterrupted process lifecycle. If the JVM restarts between captures, TIDs can be reused and stacks will no longer belong to the same observation session.

## 5. Mapping OS Thread IDs to `nid` in Thread Dumps

A HotSpot thread dump header typically looks like this:

```text
"http-worker-17" #142 prio=5 os_prio=0 cpu=18432.50ms elapsed=220.31s tid=0x00007f... nid=0x1a2b runnable
   java.lang.Thread.State: RUNNABLE
        at com.example.parser.Tokenizer.scan(Tokenizer.java:184)
        at com.example.parser.RequestParser.parse(RequestParser.java:92)
        at com.example.http.RequestHandler.handle(RequestHandler.java:61)
```

Where:

- The quoted string is the thread name set by the application or framework.
- `tid` is the JVM's internal Java thread identifier.
- `nid` is the native thread ID reported by the JVM to the OS, typically formatted in hexadecimal on HotSpot.
- `cpu` and `elapsed` may appear in the header depending on JDK version and dump mechanism; check your JVM's output format rather than relying solely on these fields.
- The stack trace lists the methods on the execution path at capture time.

On Linux, TIDs from `top -H` or `ps -L` are decimal, whereas `nid` in HotSpot dumps is hexadecimal. Convert the TID to hex to match them. For example, an OS TID of `6699` converts to `1a2b` in hex, corresponding to `nid=0x1a2b`.

Convert easily in the shell:

```bash
printf '%x\n' 6699
```

Do not confuse `tid` with `nid`. `tid` is the Java thread identifier; OS TIDs must be matched against `nid`. Representation and mapping capabilities vary by JVM and OS, so verify headers for your specific runtime.

An OS thread can terminate and have its ID reused. When comparing multiple snapshots, also verify thread name, lifetime, stack context, and capture timestamp rather than relying on a numeric ID alone.

## 6. Reading Multiple Dumps to Spot CPU Patterns

A thread consistently consuming CPU usually exhibits these traits:

- OS CPU sampling shows the TID using high CPU across multiple intervals.
- The same `nid` appears across multiple thread dumps of the same JVM.
- The thread frequently reports `RUNNABLE` across snapshots while running or ready to run.
- One or more stack frames repeat, often centered around computation or a loop.

Hypothetical example:

| Observation | Dump 1 | Dump 2 | Dump 3 |
|---|---|---|---|
| OS TID / `nid` | 6699 / `0x1a2b` | 6699 / `0x1a2b` | 6699 / `0x1a2b` |
| CPU in sampling window | 91% | 96% | 94% |
| Thread name | `http-worker-17` | `http-worker-17` | `http-worker-17` |
| State | `RUNNABLE` | `RUNNABLE` | `RUNNABLE` |
| Prominent stack frame | `Tokenizer.scan` | `Tokenizer.scan` | `Tokenizer.scan` |

This pattern marks `http-worker-17` as a clear profiling candidate. The parser may be scanning input redundantly, handling unusual payloads, or repeating an expensive calculation. Thread dumps pinpoint the execution path; a profiler is still needed to measure how much CPU each method and line consumed over the full interval.

### 6.1. Identical Stacks vs. Changing Stacks

If stacks remain identical across multiple dumps and thread CPU is high, the thread may be looping inside the same method or code block. Inspect loops, regexes, serialization, parsing, compression/decompression, cryptographic operations, data transformations, or large collection processing.

If stacks change across dumps while CPU remains high, the thread may be executing varied CPU-bound work. Use a sampling profiler to quantify total time per method, call trees, and call paths.

If the same thread transitions into `WAITING`, `TIMED_WAITING`, or `BLOCKED`, CPU usage may occur in bursts. Compare against interval CPU time instead of attributing all process CPU to that thread.

### 6.2. `RUNNABLE` Does Not Mean Actively Consuming CPU

In Java, `RUNNABLE` covers threads executing on CPU as well as threads ready to run while waiting for the scheduler. Certain native or I/O operations may also be represented differently depending on the runtime. Therefore:

- `RUNNABLE` paired with high CPU usage is worth investigating.
- `RUNNABLE` with low CPU usage may indicate a thread waiting for scheduler allocation or blocked inside a native call.
- `BLOCKED` usually indicates waiting for a monitor lock.
- `WAITING` and `TIMED_WAITING` usually indicate waiting on conditions, queues, futures, sleep, or other synchronization primitives.

Inspect stacks and lock details alongside states. Never declare a CPU hotspot solely from `RUNNABLE` counts.

## 7. Measuring Java Thread CPU Time with ThreadMXBean

`ThreadMXBean` in `java.lang.management` can read cumulative CPU time for Java threads if supported by the JVM and platform. Rather than inspecting cumulative values directly, take two samples and compute the delta over the same interval.

Illustrative example:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.HashMap;
import java.util.Map;

public class ThreadCpuSampler {
    static final class Sample {
        final String name;
        final long cpuNanos;
        final Thread.State state;

        Sample(String name, long cpuNanos, Thread.State state) {
            this.name = name;
            this.cpuNanos = cpuNanos;
            this.state = state;
        }
    }

    static Map<Long, Sample> snapshot(ThreadMXBean bean) {
        Map<Long, Sample> samples = new HashMap<>();

        for (long id : bean.getAllThreadIds()) {
            long cpu = bean.getThreadCpuTime(id);
            ThreadInfo info = bean.getThreadInfo(id, 32);
            if (cpu >= 0 && info != null) {
                samples.put(id, new Sample(
                        info.getThreadName(), cpu, info.getThreadState()));
            }
        }
        return samples;
    }

    public static void main(String[] args) throws InterruptedException {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        if (!bean.isThreadCpuTimeSupported()) {
            throw new IllegalStateException("Thread CPU time is not supported");
        }
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long start = System.nanoTime();
        Map<Long, Sample> before = snapshot(bean);
        Thread.sleep(1_000);
        Map<Long, Sample> after = snapshot(bean);
        long elapsed = System.nanoTime() - start;

        after.forEach((id, current) -> {
            Sample previous = before.get(id);
            if (previous == null || !previous.name.equals(current.name)) {
                return;
            }

            long deltaCpu = current.cpuNanos - previous.cpuNanos;
            if (deltaCpu <= 0) {
                return;
            }

            double oneCorePercent = 100.0 * deltaCpu / elapsed;
            System.out.printf(
                    "id=%d name=%s state=%s cpu=%.1f%% of one core%n",
                    id, current.name, current.state, oneCorePercent);
        });
    }
}
```

This snippet uses Java thread IDs from `ThreadMXBean`, not OS TIDs or `nid`. It helps identify CPU-consuming Java threads inside a process, though it does not map directly to `nid` lines without additional JVM or OS correlation.

`getThreadCpuTime()` returns cumulative CPU time in nanoseconds; negative values indicate CPU time is unavailable for that thread. `ThreadInfo` can be `null` if a thread exits between listing IDs and reading details. CPU time tracking may be unsupported or disabled depending on the JVM, and enabling it may require appropriate privileges in some environments.

The percentage in the example represents percentage of a single logical core. A thread saturating one core across the entire interval approaches 100%. Summing across threads can exceed 100%. `ThreadMXBean` typically tracks platform threads; with virtual threads, observability and CPU attribution depend on JDK version and tooling. Virtual threads mount onto carrier threads during execution, so use virtual-thread-aware tooling or JFR for thorough analysis.

## 8. Distinguishing CPU-Bound Work, Lock Contention, and I/O Wait

High CPU is not always caused by a loop in business code. Cross-check per-thread CPU against stack traces and states:

| Symptom | Typical stack/state | Investigation direction |
|---|---|---|
| CPU-bound loop | `RUNNABLE`, repeating stack, high OS CPU | Algorithms, infinite loops, regex, parsing, serialization, or oversized data processing |
| Lock contention | Many `BLOCKED` threads on the same monitor; one thread holds the lock | Locate lock owner, slow lock-held code, and critical section work |
| I/O wait | Stack in socket, file, driver, or native call; low thread CPU | Timeouts, dependency latency, connection pools, and blocking I/O behavior |
| Waiting on queue/future | `WAITING` or `TIMED_WAITING` on queue, park, or future | Slow producers, empty work queues, incomplete dependencies, or timeouts |
| GC consuming CPU | GC/collector threads show high CPU alongside allocation/GC activity | Allocation rate, heap pressure, object churn, heap sizing, and GC logs |
| JIT/compiler consuming CPU | Compiler threads prominent | Warm-up, compile queue, code cache, and new workload shapes |
| Native code consuming CPU | High OS thread CPU with minimal Java stack or paused at native frame | Native profiler, JNI libraries, compression, crypto, or drivers |

Lock contention can raise overall CPU if the lock holder is computing heavily or if heavy spinning/park-unpark occurs. However, `BLOCKED` threads themselves usually do not directly consume significant CPU. Find the lock-holding thread and measure its CPU usage.

Thread dumps show `- waiting to lock` or `- locked` alongside monitor addresses. Use these markers to identify lock owners and dependent threads. Do not simply add threads: increasing workers when a lock is the bottleneck increases waiting threads without improving throughput.

## 9. Reading Stacks to Find Root Causes

After identifying a high-CPU thread, start from the top frames of the stack and trace backward through callers:

1. Find the first application method in the stack, skipping unrelated runtime/framework frames.
2. Determine what data that method processes and how many times it may run per request.
3. Inspect loops, recursion, regexes, sorting, hashing, serialization, parsing, and data conversions.
4. Check input sizes, element counts, cache miss rates, retries, and downstream call counts.
5. Check whether multiple requests funnel into the same CPU-heavy method.
6. Use a profiler to inspect self time and total time, isolating the costly call path.

A method appearing in many stacks is not necessarily the root cause—it may simply be a common caller of a deeper CPU-intensive function. Self time reveals CPU spent directly inside a method; total time includes child calls. Distinguish both metrics before deciding where to optimize.

## 10. When Thread Dumps Are Not Enough

Thread dumps are discrete snapshots. They can miss short-lived hotspots, cannot precisely measure per-method CPU ratios, and do not always explain native code. When evidence is inconclusive, supplement with:

- **Java Flight Recorder (JFR):** captures CPU load, execution samples, thread scheduling, allocations, GC, and lock contention depending on recording settings.
- **Java Mission Control (JMC):** analyzes JFR recordings, call trees, hot methods, and per-thread timelines.
- **Async-profiler or equivalent:** samples CPU and can capture native stacks depending on platform support.
- **GC logs:** determine whether CPU spikes coincide with GC cycles, allocation pressure, or collector behavior.
- **OS profilers:** `perf` on Linux or equivalent tools to examine native frames, kernel time, and scheduler behavior.

Do not enable heavy profiling or recordings in production without evaluating overhead, file size limits, and data policies. Start with moderate sampling settings, short durations, and observe any latency impact.

## 11. Common Mistakes

- **Drawing conclusions from a single dump:** one snapshot reflects only one instant. Capture multiple dumps and check interval CPU.
- **Counting `RUNNABLE` to find CPU hotspots:** this state does not prove active CPU consumption. Correlate with OS CPU or CPU time.
- **Confusing `tid` with `nid`:** these IDs belong to different layers. Convert OS TID to match the JVM's `nid` format.
- **Comparing dumps across different PIDs:** the JVM may have restarted. Verify PID, timestamps, and process uptime.
- **Using cumulative CPU instead of deltas:** long-lived threads naturally accumulate higher CPU time. Calculate deltas over the same window.
- **Confusing single-core percentage with host-wide percentage:** multi-threaded CPU totals can exceed 100%. Document the denominator and core/quota count.
- **Enlarging thread pools when CPU is saturated:** extra threads worsen CPU contention and context switching. Optimize work per request or scale capacity carefully.
- **Ignoring GC/JIT/native threads:** process CPU does not come solely from business threads. Classify by thread name, stack, JFR, and GC logs.
- **Using thread dumps to declare a method guilty:** stacks only show position at snapshot time. Use a profiler to verify self time and call trees.

## 12. CPU Investigation Checklist

- Have you verified the exact PID, process uptime, container, and CPU quota?
- Have you measured per-OS-thread CPU across consecutive intervals?
- Have you captured 3–5 timestamped thread dumps of the same PID?
- Have you mapped the OS TID to `nid` in the proper radix?
- Have you compared thread names, states, and stacks across dumps?
- Have you distinguished CPU time from wall-clock time, and single-core CPU from total machine CPU?
- Have you checked lock-holding threads if many threads are `BLOCKED`?
- Have you checked GC, JIT, and native threads?
- Have you confirmed hotspots with JFR/profiler before making fixes?
- After changes, have you re-measured CPU, throughput, latency, and queue depth under an equivalent load?

## 13. Conclusion

Multiple thread dumps reveal execution patterns over time, yet they only deliver actionable CPU diagnostics when paired with per-OS-thread or per-Java-thread CPU time. Identify high-CPU threads, map TID to `nid`, compare stacks and states across snapshots, and verify offending methods with JFR or a profiler.

By cleanly separating CPU-bound loops, lock contention, I/O waits, GC, JIT, and native execution, remediation stays focused on the true bottleneck. Always re-measure under comparable load after a fix to verify CPU drops while throughput, latency, and runtime stability meet requirements.
