# Formulating Root-Cause Hypotheses and Verifying with Load and Timestamps

## 1. Goal: Turn Symptoms into Falsifiable Hypotheses

When a Java service slows down, CPU spikes, or requests fail to complete, inspecting a single thread dump or standalone CPU chart is rarely enough to locate the cause. The same symptom—rising p99—can stem from computational loops, lock contention, slow I/O, exhausted thread pools, GC pauses, CPU throttling, or external dependencies.

An effective investigation formulates a specific hypothesis and tests it with controlled workloads and timestamp-synchronized data sources. Every test must answer:

1. Which symptom is being explained, and under what load conditions does it appear?
2. Which mechanism is suspected: CPU-bound work, blocking, contention, starvation, GC, or throttling?
3. If the hypothesis is true, what should thread dumps, CPU time, JFR, or OS metrics show?
4. If the hypothesis is false, what evidence would contradict the prediction?
5. Does the fix improve latency/throughput without degrading error rates or other resources?

The goal is not collecting mountains of dumps. The goal is collecting the right evidence, within the same load window, to distinguish competing causes.

## 2. Distinguishing CPU Time, Wall-Clock Time, and Latency

### 2.1. CPU Time

CPU time is the time the CPU spends actively running a thread or process. If a thread computes continuously, its CPU time rises rapidly. If a thread waits on a socket, monitor, or semaphore, wall-clock time elapses while CPU time barely moves.

On multi-core machines, total process CPU time can rise faster than real time. For instance, multiple threads running concurrently for one second can consume more than one CPU-second.

### 2.2. Wall-Clock Time

Wall-clock time is the real elapsed time between two points. It includes:
- Time the thread was scheduled on CPU.
- Time waiting on locks/monitors.
- Time waiting on network, disk, or databases.
- Time sleeping/parked.
- Time delayed by the scheduler or CPU quota throttling.

A wall-clock profile therefore highlights call paths spending lots of time waiting, whereas a CPU profile focuses on code actively executing on CPU.

### 2.3. Request Latency

Request latency generally includes in-application processing time plus waiting on dependencies, queues, the scheduler, or locks. High request p99 does not automatically mean high process CPU.

Examples:
- 95% CPU, many `RUNNABLE` threads, and one method dominating the CPU profile: suspect CPU-bound work.
- 20% CPU, many threads `BLOCKED` on the same lock: suspect contention.
- Low CPU, threads waiting on sockets/databases, and rising downstream latency: suspect a blocking dependency.
- CPU lower than demand alongside heavy cgroup throttling: suspect CPU quota.

Measure latency alongside CPU time and thread states to avoid picking the wrong fix.

## 3. Identifying Thread States

Java thread dumps generally display these states:

| State | Meaning | Investigation question |
|---|---|---|
| `RUNNABLE` | Thread may be running or executing; can also appear during native calls | Is the thread genuinely consuming CPU? |
| `BLOCKED` | Thread waiting on an intrinsic monitor lock | Who holds the monitor? Are multiple threads waiting? |
| `WAITING` | Thread waiting indefinitely on a condition or synchronization step | Is it awaiting a queue, future, condition, or join? |
| `TIMED_WAITING` | Thread waiting with a deadline, e.g., sleep, timed wait, or park | Is this normal behavior or a timeout/retry? |
| `TERMINATED` | Thread has finished; generally absent from live thread lists | Are threads being created and destroyed too often? |

`RUNNABLE` does not guarantee the thread was running on CPU at the exact dump moment. `BLOCKED` mainly describes monitor waiting; threads awaiting I/O or other synchronizers may show `WAITING`/`TIMED_WAITING` or native state depending on the JVM.

A thread dump is a point-in-time snapshot. To determine whether threads progress, compare multiple snapshots and cross-check CPU samples.

## 4. Common Root-Cause Categories

### 4.1. CPU-Bound

Examples: computational loops, expensive regexes, heavy serialization/deserialization, hashing/compression, high-complexity algorithms, or reprocessing identical data repeatedly.

Signs:
- Process CPU high relative to allocated quota.
- Specific threads showing steep CPU time increases.
- Many samples in the CPU profile concentrated on one or a few call paths.
- Threads typically in `RUNNABLE` state.
- Throughput fails to scale with concurrency; p99 can worsen due to CPU contention.

### 4.2. Lock Contention

Multiple threads require the same monitor, `synchronized` block, or lock. One thread holding the lock long forces others to wait.

Signs:
- Many threads `BLOCKED` on the same monitor or lock owner.
- Repeated thread dumps showing the same threads waiting.
- JFR recording prolonged monitor contention or thread parks.
- CPU can be low if most threads wait; can also be high if the lock is held during computation.

### 4.3. Blocking I/O and Slow Dependencies

Threads await network, databases, filesystems, or RPCs. CPU can be low while request latency and thread occupancy climb.

Signs:
- Stack traces paused in socket reads, JDBC, HTTP clients, or native I/O.
- JFR showing socket/file I/O events if enabled and supported by runtime.
- Concurrent spikes in downstream latency or connection pool waits.
- Thread pool exhaustion as workers remain tied up in blocking calls.

### 4.4. Thread Pool Starvation

Worker pools have finite threads. If all workers await a dependency or await other tasks in the same pool, incoming tasks queue up even with idle CPU.

Signs:
- Rising queue depth.
- Active workers hitting max pool size.
- Many workers on similar stacks without progressing.
- Rising request latency while CPU is not necessarily high.

### 4.5. GC, Safepoints, and CPU Throttling

GC can consume significant CPU and trigger stop-the-world pauses or concurrent work. Container CPU quotas can also throttle the JVM even when the host has spare CPU.

Correlate GC logs/JFR with request latency, process CPU, and cgroup `cpu.stat`. Do not blame application code for every CPU spike.

## 5. Writing Testable Hypotheses

A good hypothesis states the symptom, mechanism, predictions, and falsification criteria.

Example:

~~~text
Symptom:
  p99 spikes when load reaches ~800 req/s, process CPU near quota.

Hypothesis:
  A JSON serialization path consumes excessive CPU on worker threads.

Predictions if true:
  CPU profile shows a large sample share in the serializer and callees.
  Thread dumps show many workers RUNNABLE on that call path.
  Worker CPU time scales with request count.
  Reducing serialization cost lowers CPU/request and p99 at the same offered load.

Falsified if:
  CPU samples are scattered or concentrated in GC/native code.
  Workers are predominantly awaiting sockets/locks.
  CPU throttling or downstream latency explains p99.
~~~

Avoid vague hypotheses like "threads have issues" or "CPU is leaking." If you cannot state expected evidence, the hypothesis is not concrete enough to test.

### 5.1. Test One Primary Cause at a Time

Do not simultaneously enlarge the thread pool, switch collectors, adjust timeouts, and optimize the serializer. If metrics improve, you will not know which change caused the effect.

A single test can adjust a tightly coupled set of parameters for one mechanism, provided it is documented. Prefer changing one call path or one resource limit per iteration.

## 6. Standardizing Load and Environment

### 6.1. Specify the Exact Workload

Each run must hold fixed or explicitly record:
- Request mix and endpoint proportions.
- Payload sizes and data distributions.
- Offered arrival rate or concurrency.
- Ramp-up, warm-up, and measurement duration.
- Dataset, cache state, and database state.
- Dependency versions/latencies.
- Instance count, CPU quota, and memory limit.
- JDK vendor/version, collector, and JVM flags.

Do not just write "high load." Know whether load is driven by request arrival rate (open-loop) or virtual user count (closed-loop), because the two behave differently once the system slows down.

### 6.2. Offered Load vs. Achieved Throughput

Offered load is the request rate the load generator attempts to send; achieved throughput is what the application actually completes. Under saturation, achieved throughput can drop while offered load stays constant.

Record both. Measuring only completed requests can hide queued or timed-out requests. For latency benchmarks, use a load generator capable of controlling arrival rate and tracking coordinated omission where applicable.

### 6.3. Warm-Up and Measurement Windows

JIT compilation, class loading, cache population, and connection initialization make initial execution different from steady state. Separate warm-up from measurement, or explicitly define warm-up as part of a startup test.

Keep measurement duration and sampling intervals identical between baseline and candidate. Run multiple iterations to gauge variance.

### 6.4. Controlling Noise

Monitor CPU throttling, noisy neighbors, host memory pressure, swap, disk I/O, and downstream jitter. Avoid running baseline and candidate concurrently on the same host without isolation.

If environment or workload shifts significantly between runs, mark results inconclusive or re-run.

## 7. Synchronizing Timestamps and Building a Timeline

### 7.1. Use One Time Standard

Record timestamps in ISO 8601 with timezone, e.g.:

~~~text
2026-12-05T14:32:10.125Z
2026-12-05T21:32:10.125+07:00
~~~

Synchronize host, container, application logs, APM, and load generators via NTP or environment time services. Record start/end times for recordings and capture commands.

JFR maintains an internal timeline; when correlating against external logs, retain recording time metadata and know the host clock offset.

### 7.2. Recording an Event Timeline

| Milestone | Event | Evidence |
|---|---|---|
| T0 | Load starts | Load generator |
| T1 | Offered load reaches target | Load generator |
| T2 | p99 begins climbing | APM |
| T3 | CPU/thread/GC metrics shift | OS/JVM metrics |
| T4 | Capture thread dumps and start JFR | Capture manifest |
| T5 | Stop load and drain | Load generator |
| T6 | Candidate reaches steady state or degrades further | APM/JVM/OS |

Time correlation guides which profile segments to inspect. It does not prove causality by itself; inspect stacks, events, and targeted change experiments.

### 7.3. Use Monotonic Durations When Measuring Intervals

For durations within one process, use a monotonic clock such as `System.nanoTime()` rather than subtracting two wall-clock timestamps that could jump. Wall-clock timestamps remain essential for correlating logs across systems.

## 8. Collecting Process and Per-Thread CPU on Linux

### 8.1. Process Snapshot

~~~bash
date -Is
ps -p <pid> -o pid,etime,%cpu,%mem,rss,vsz,nlwp,args
pidstat -p <pid> 1 10
~~~

Record process CPU, memory, and OS thread count. On Linux, process CPU can exceed 100% if the tool sums across multiple cores; verify tool display conventions before comparing.

### 8.2. Per-Thread CPU

~~~bash
top -H -p <pid>
ps -L -p <pid> -o pid,tid,psr,stat,pcpu,comm
pidstat -t -p <pid> 1 10
~~~

These commands identify which native threads consume CPU. Capture across multiple intervals rather than a single instant to tell persistently busy threads apart from brief spikes.

### 8.3. Matching Linux TIDs with Thread Dumps

On Linux HotSpot, thread dumps print the native thread ID in hex under the `nid` field. `top`/`ps` typically display TID in decimal. Convert decimal TID to hexadecimal:

~~~bash
printf '%x\n' <tid>
~~~

Match the hex value against `nid` in the thread dump. Do not confuse:
- Linux TID: kernel native thread ID, typically shown in decimal by `ps`.
- `nid` in HotSpot dumps: native thread ID, typically shown in hexadecimal.
- Java thread ID: ID provided by JVM/`ThreadMXBean`; not guaranteed to equal Linux TID.

Formatting can differ across JVM vendors and OSes. Verify the dump format of your active runtime.

## 9. Capturing and Comparing Thread Dumps

### 9.1. Using `jcmd`

~~~bash
jcmd <pid> Thread.print -l
~~~

`jstack -l` can be used if compatible with your JDK and environment. Save raw output with timestamp, PID, and host/container.

Thread dumps typically contain:
- Thread name, Java thread ID, and native ID if provided by runtime.
- State and stack trace.
- Held or awaited monitors.
- Ownable synchronizer/lock information if supported.
- Deadlock report if detected by the JVM.

### 9.2. Taking Multiple Snapshots

For suspected contention, deadlock, starvation, or stuck threads, capture around three snapshots spaced 5–10 seconds apart if the process tolerates it.

Compare:
- Which threads stay on identical stacks across snapshots?
- Which threads wait on the same monitor/lock?
- Does the lock owner change or advance?
- How do `RUNNABLE`/`BLOCKED`/`WAITING` counts shift?
- Is the worker pool full while the queue keeps growing?
- Which threads have native IDs matching high-CPU TIDs?

Avoid dumping every second on an overloaded process. A single dump cannot prove deadlock or pinpoint CPU hotspots.

### 9.3. Reading States in Context

Many `WAITING` threads can be normal if waiting on a queue. Many `RUNNABLE` threads can include both executing threads and threads inside native calls. Combine CPU time/per-thread CPU with multiple snapshots.

If a dump shows one thread holding a monitor while many others are `BLOCKED`, locate the lock-holding code path and hold duration. If workers wait on network calls, check timeouts, connection pools, and downstream services before adding threads.

## 10. Using `ThreadMXBean` to Measure Per-Java-Thread CPU Time

`ThreadMXBean` can measure cumulative CPU time for Java platform threads if supported by JVM/OS and enabled. The ID passed to `getThreadCpuTime` is the Java thread ID from `ThreadMXBean`, not the Linux TID.

Simple sampler example measuring CPU delta between two snapshots:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class ThreadCpuSampler {
    private static Map<Long, Long> snapshot(ThreadMXBean bean) {
        Map<Long, Long> values = new HashMap<Long, Long>();
        for (long id : bean.getAllThreadIds()) {
            long cpuNanos = bean.getThreadCpuTime(id);
            if (cpuNanos >= 0) {
                values.put(id, cpuNanos);
            }
        }
        return values;
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isThreadCpuTimeSupported()) {
            System.out.println("Thread CPU time is not supported");
            return;
        }

        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        Map<Long, Long> before = snapshot(bean);
        TimeUnit.SECONDS.sleep(2);
        Map<Long, Long> after = snapshot(bean);

        for (Map.Entry<Long, Long> entry : after.entrySet()) {
            Long oldValue = before.get(entry.getKey());
            if (oldValue == null) {
                continue;
            }

            long deltaNanos = entry.getValue() - oldValue;
            if (deltaNanos <= 0) {
                continue;
            }

            ThreadInfo info = bean.getThreadInfo(entry.getKey());
            String name = info == null ? "thread-ended" : info.getThreadName();

            System.out.printf(
                "javaThreadId=%d name=%s cpuDeltaMs=%.2f%n",
                entry.getKey(), name, deltaNanos / 1_000_000.0
            );
        }
    }
}
~~~

Notes:
- Enabling CPU-time monitoring may be restricted by Security Manager or runtime policies.
- `-1` indicates data is unavailable for that thread.
- Threads can terminate between snapshots; IDs may become invalid.
- `ThreadMXBean` mainly covers platform threads; do not use it to infer per-virtual-thread CPU time.
- Overly frequent sampling adds overhead. Pick an interval suited to your investigation.

This sampler ranks Java threads by CPU time delta. It does not replace stack-sampling profilers because it cannot tell which methods inside the thread consumed CPU.

## 11. Java Flight Recorder for CPU and Thread Activity

### 11.1. What Evidence Does JFR Provide?

Depending on JDK, recording settings, and event configuration, JFR can capture:
- Execution samples to inspect running stacks.
- Native method samples if supported by runtime.
- Thread CPU/load events.
- Monitor contention and thread parks.
- Thread start/end events.
- Garbage collection and safepoints.
- Allocation samples.
- Socket/file I/O events.

Check available events on your target JDK and actual recording settings. Do not assume all events are active in every profile.

### 11.2. Time-Bounded Recordings

On JDKs supporting JFR via `jcmd`:

~~~bash
jcmd <pid> JFR.start name=thread-cpu settings=profile duration=60s filename=thread-cpu.jfr
~~~

Once the recording finishes:

~~~bash
jfr summary thread-cpu.jfr
jfr print --events jdk.ExecutionSample,jdk.NativeMethodSample thread-cpu.jfr
~~~

Event lists and `jfr print` options vary by JDK. If `NativeMethodSample` is absent in your runtime or recording, omit it and check the available event list.

Use identical JDK, settings, duration, and load windows when comparing baseline and candidate. `profile` settings incur overhead; begin with short recordings and assess impact.

### 11.3. Analyzing JFR by Hypothesis

- CPU-bound: inspect `ExecutionSample`, stacks, and frequently appearing methods.
- Lock contention: inspect monitor contention, thread parks, and lock durations if recorded.
- Blocking I/O: inspect socket/file I/O and thread wait durations.
- GC: align GC events and safepoints with latency/CPU.
- Thread lifecycle: watch for abnormal thread start/end spikes.

JFR events reflect sampling or event thresholds; not every method invocation is recorded. Review event counts, durations, stack traces, and recording settings before concluding.

## 12. CPU Profilers, Wall-Clock Profilers, and Lock Profilers

### 12.1. CPU Profiling

A CPU profiler samples thread stacks while running on CPU. It locates methods/call paths accounting for the bulk of CPU samples.

Example with `async-profiler` if installed and compatible:

~~~bash
asprof -e cpu -d 30 -f cpu.html <pid>
~~~

Commands, binary names, and supported events depend on `async-profiler` version. Verify attach permissions, JDK/OS compatibility, and version documentation.

### 12.2. Wall-Clock Profiling

A wall-clock profiler samples threads both while running and while waiting. It highlights call paths spending substantial time blocked, sleeping, parked, or awaiting dependencies.

Example:

~~~bash
asprof -e wall -d 30 -f wall.html <pid>
~~~

A wall-clock profile is not a CPU profile. A wide stack in a wall profile can reflect long wait times rather than high CPU usage.

### 12.3. Lock Profiling

Lock profilers or JFR monitor contention events help locate locks causing waits. Some `async-profiler` versions support `lock` events with version-dependent semantics.

~~~bash
asprof -e lock -d 30 -f lock.html <pid>
~~~

Verify your specific version's event list before running. Do not enable CPU, wall, lock, allocation, and all profilers simultaneously without measuring overhead.

### 12.4. Linux `perf`

When kernel and privileges allow, `perf` captures CPU call stacks:

~~~bash
perf record -F 99 -g -p <pid> -- sleep 30
perf report
~~~

Results depend on kernel symbols, frame pointers, JIT symbol integration, and `perf_event` permissions. For Java, appropriate JIT-symbol mapping support is required; otherwise, parts of stacks may display raw addresses or unknown symbols.

## 13. Reading Flame Graphs Properly

Flame graphs aggregate stack samples:
- Width represents the sample share of a stack/frame within the sample set.
- Height represents call stack depth.
- Wide frames indicate many samples passed through that frame.
- Top frames are typically leaf/hot methods in sampled stacks.
- A flame graph is not a timeline; the horizontal axis does not represent elapsed time.

When reading:
1. Check whether the profile type is CPU, wall, or lock.
2. Confirm the load window and recording duration.
3. Locate wide frames, then expand callers/callees to trace the call path.
4. Distinguish self time from inclusive time per tool conventions.
5. Classify whether methods belong to application, framework, JDK, GC, or native libraries.
6. Verify with a small targeted change and re-profile under the same workload.

Do not optimize a method solely because it appears in a flame graph. If samples concentrate in code you cannot change directly, inspect callers or configuration generating that work.

## 14. Hypothesis-to-Evidence Matrix

| Hypothesis | Prediction | Evidence to look for | Verification experiment |
|---|---|---|---|
| CPU-bound hot method | High CPU, repeating stack in CPU profile | `ExecutionSample`, per-thread CPU, `RUNNABLE` | Optimize call path and rerun same offered load |
| Lock contention | Many threads waiting on same lock | Repeated thread dumps, monitor contention | Narrow critical section or reduce lock sharing |
| Blocking dependency | Low CPU, workers awaiting I/O | I/O stacks, JFR socket events, downstream latency | Stub/benchmark dependency or tune timeouts/pools |
| Thread pool starvation | Growing queue, zero idle workers | Active=max, queue depth, thread dumps | Split pools or remove synchronous wait inside worker |
| Thread creation leak | Thread count climbs over cycles | `ThreadMXBean`, OS TID count, thread start events | Fix executor lifecycle and run repeated cycles |
| GC CPU/pause | Spikes match GC/safepoints | GC logs, JFR GC events, GC worker stacks | Inspect allocation/live set and workload |
| CPU quota throttling | Throttled time climbs when p99 worsens | cgroup `cpu.stat`, `cpu.max`, process CPU | Test adjusted quota or lower CPU/request |
| Busy spin/retry | High CPU despite low throughput | CPU samples in spin/retry path, many `RUNNABLE` | Bound retries/backoff and re-measure |

Hypotheses can be falsified. If evidence disagrees with predictions, document the mismatch and move to the next hypothesis.

## 15. Practical Example: p99 Spiking Under Rising Load

An API's p99 jumps sharply once offered load crosses a threshold. Process CPU also rises, though it is unclear whether the culprit is serialization, locks, or GC.

### 15.1. Formulate Initial Hypotheses

Hypothesis A: serializer is the CPU hotspot. Predicts CPU profile shows a wide call path in the serializer; many workers `RUNNABLE`; CPU/request scales with payload size.

Hypothesis B: lock contention in cache. Predicts many workers `BLOCKED` or parked on the same lock; monitor contention rises; wall-clock profile is wide in the critical section.

Hypothesis C: slow downstream exhausting the worker pool. Predicts CPU stays below quota; many workers await sockets; queue depth and connection wait climb; downstream latency correlates with p99.

### 15.2. Collect Baseline

1. Record JDK, flags, image digest, CPU quota, and instance count.
2. Fix request mix, payload, offered rate, and warm-up.
3. Capture process/per-thread CPU and cgroup `cpu.stat`.
4. Take three thread dumps spaced 5–10 seconds apart during high p99.
5. Capture a 60-second JFR profile in the same load window.
6. Save APM p50/p95/p99, throughput, error rate, queue depth, and dependency latency.

### 15.3. Analyze and Select Experiment

If the CPU profile clusters in the serializer with `RUNNABLE` threads, build a candidate optimizing serialization or reducing payload work. If dumps reveal contention, test narrowing the critical section. If stacks await sockets and downstream latency climbs, fix dependency/pools instead of adding CPU.

Change only one primary mechanism per candidate. Re-run with identical offered load, warm-up, duration, and measurement window.

### 15.4. Confirmation Criteria

A fix has supporting evidence only when:
- p99 improves at the same offered load.
- Achieved throughput rises or meets target.
- Error/timeout rate does not increase.
- CPU/request or wait time for the suspected mechanism drops.
- Bottlenecks do not shift destructively to GC, queues, or downstream.
- Results repeat across multiple runs.

## 16. Evaluating Results and Stop Conditions

### 16.1. Baseline/Candidate Comparison Table

| Metric | Baseline | Candidate | Criterion |
|---|---|---|---|
| Offered load | Measured value | Measured value | Equal level |
| Achieved throughput | Measured value | Measured value | No drop beyond threshold |
| p95/p99 latency | Measured value | Measured value | Meets target improvement |
| Error/timeout rate | Measured value | Measured value | No increase |
| Process CPU / CPU per request | Measured value | Measured value | Matches hypothesis |
| CPU throttling | Measured value | Measured value | No abnormal increase |
| Thread count/queue depth | Measured value | Measured value | No accumulation or pool exhaustion |
| Lock wait / I/O wait | Measured value | Measured value | Drops in target mechanism |
| GC pause/CPU | Measured value | Measured value | No regression shifted to GC |

Never enter predicted estimates in result columns. Archive raw profiles, dumps, logs, and dashboard queries alongside.

### 16.2. Stop Conditions

Halt an experiment if error rate or p99 breaches safety thresholds, queues grow unboundedly, dependencies overload, CPU/memory quotas stay pinned, processes restart/OOM, or profiler overhead noticeably skews the workload.

Record the stop timestamp and final state. Never extend a test just for more data once the system crosses stop thresholds.

### 16.3. Inconclusive Results

Mark INCONCLUSIVE if offered load differed, environment was noisy, recordings missed the symptom window, profiler overhead was excessive, thread ID mapping was uncertain, or two hypotheses produced indistinguishable results.

Do not pick a cause just because it sounds plausible. Design a smaller experiment to isolate variables.

## 17. Hypothesis and Capture Record Template

~~~text
Incident / experiment ID:
Application build / revision:
JDK vendor/version/build:
OS/kernel:
Container CPU quota / memory limit:
JVM flags / collector:

Symptom:
Affected endpoint/job:
Start time / end time / timezone:
SLO impact:
Offered load / achieved throughput:
Request mix / payload / concurrency:

Hypothesis:
Expected thread state:
Expected CPU/JFR/profile evidence:
Expected timestamp correlation:
Evidence that would disprove the hypothesis:

Baseline:
  Process CPU:
  Per-thread CPU:
  Thread dump timestamps:
  JFR recording/settings:
  CPU/wall/lock profile:
  GC log:
  Queue and dependency metrics:
  cgroup throttling:

Candidate change:
Measurement window:
Sampling interval:
Repeated runs:

Results:
  p95/p99:
  Throughput:
  Errors:
  CPU/request:
  Thread/queue:
  Lock/I/O wait:
  GC:
  CPU throttling:

Decision: CONFIRMED / REJECTED / INCONCLUSIVE
Rollback:
Next hypothesis:
Artifact paths and checksums:
~~~

Preserve command lines, timestamps, recording settings, and raw outputs. If sensitive data was redacted, document where the original artifact is stored and who has access.

## 18. Common Mistakes

| Mistake | Why it is wrong | Better practice |
|---|---|---|
| Concluding CPU-bound from p99 alone | Latency may stem from lock/I/O waits | Combine CPU time, thread states, and profiles |
| Treating `RUNNABLE` as always executing on CPU | Thread may be in native calls or awaiting scheduler | Cross-check per-thread CPU |
| Treating Java thread ID as Linux TID | The two IDs are not identical | Use `nid`/native ID and convert decimal/hex as needed |
| Taking only one thread dump | Snapshots do not show progress | Take several spaced snapshots |
| Using CPU profiles to find blocking | CPU profiles omit most wait time | Use wall/lock profiles and JFR events |
| Reading flame graphs as timelines | Horizontal width is sample share, not time | Read as stack sample aggregation |
| Running profiler in baseline but not candidate | Overhead and coverage differ | Keep settings/duration equivalent |
| Increasing thread pool immediately when queues grow | Can worsen contention and memory | Determine whether workers are in CPU, lock, or I/O wait |
| Ignoring CPU quota | Host has spare CPU while container throttles | Read cgroup `cpu.max`/`cpu.stat` |
| Comparing unequal offered loads | Latency/CPU are no longer comparable | Fix workload and record achieved throughput |
| Changing multiple factors at once | Cannot isolate the true cause | One primary hypothesis per test |
| Omitting timestamps | Cannot align logs, profiles, and metrics | Synchronize clocks and build timelines |

## 19. Load and Timestamp Verification Checklist

- [ ] Describe symptoms using p95/p99, throughput, error rate, and timestamps.
- [ ] Record JDK, JVM flags, build, OS, and container quota.
- [ ] Write a hypothesis with predictions and falsification criteria.
- [ ] Fix request mix, payload, offered load, concurrency, and warm-up.
- [ ] Synchronize timestamps across load generator, APM, JVM, and OS.
- [ ] Capture process/per-thread CPU and cgroup throttling.
- [ ] Capture multiple thread dumps within the symptom window.
- [ ] Choose JFR or profilers matching the hypothesis.
- [ ] Distinguish CPU, wall-clock, lock wait, and I/O wait.
- [ ] Match native thread IDs in the correct number format.
- [ ] Archive raw artifacts, commands, settings, and checksums.
- [ ] Change one primary mechanism and rerun the same workload.
- [ ] Compare latency, throughput, errors, CPU/request, and guardrails.
- [ ] Record CONFIRMED, REJECTED, or INCONCLUSIVE.
- [ ] Define stop conditions and rollback before testing.

## 20. Key Takeaways

Thread and CPU investigations start with a falsifiable hypothesis. Separate CPU time from wall-clock time and request latency; distinguish CPU-bound execution from lock contention, blocking I/O, thread pool starvation, GC, and CPU throttling.

Keep workload, environment, and measurement windows constant. Synchronize timestamps across load generators, APM, GC logs, thread dumps, JFR, and OS metrics. Multiple thread dumps reveal state changes; per-thread CPU identifies busy threads; CPU/wall/lock profiles and flame graphs locate call paths matching the type of time being measured.

Java thread IDs, native thread IDs, and Linux TIDs are distinct identifiers. Flame graphs represent stack sample proportions, not timelines. JFR/profiler overhead and coverage depend on JDK/settings. Record capture configurations, preserve raw evidence, and validate with one primary change under identical offered load.

Confirm a root cause only when predictions are corroborated across independent data sources and repeated tests yield consistent results. If profiles contradict the hypothesis or environments were incomparable, reject or mark inconclusive and continue investigating.
