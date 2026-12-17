# Tracking Thread Counts, Thread States, and Growth Over Time

The JVM thread count is a key metric in runtime resource management. An application's thread count may rise due to high traffic, pool expansion, stuck tasks, or code spawning threads without stopping them. Looking at thread count at a single instant is insufficient to distinguish these cases. You must track thread states, thread creation rate, growth over time, workload, and OS/container limits together.

A high thread count is not automatically an error. Many workers sitting in `WAITING` inside a pool may be completely normal. Conversely, thread count rising by only a few threads per minute without dropping after requests finish can signal a thread leak. Trends must be observed across multiple load cycles, compared against baselines, and broken down to identify which thread group is growing.

This lesson covers how to measure platform thread counts and states in the JVM, track pool and OS-level metrics, build time series, recognize abnormal thread growth, and investigate using thread dumps/JFR. The material sits within managing CPU, heap, native stacks, threads, files, sockets, connection pools, and buffers in runtime applications.

## Learning Objectives

After this lesson, learners can:

- Distinguish current thread count, peak count, total started threads, and thread churn rate.
- Collect Java thread states and understand the limits of each state.
- Monitor worker counts, active tasks, queues, and task completions of executors.
- Compare JVM platform thread counts with OS native thread counts.
- Design time-series metrics, baselines, and appropriate alerting thresholds.
- Distinguish normal thread growth, pool warm-up/expansion, thread churn, and thread leaks.
- Combine thread dumps, JFR, `ThreadMXBean`, and OS/container metrics to find root causes.
- Monitor virtual threads separately when applications use that threading model.
- Assess the impact of thread count on native memory, CPU, context switching, and pids limits.

## 1. Metrics to Monitor

Do not collapse everything into a single "thread count" number. Different quantities answer different questions.

| Metric | Meaning | Question answered |
|---|---|---|
| Current thread count | Live threads at measurement time | How many platform threads does the JVM currently have? |
| Peak thread count | Highest live thread count since JVM start or peak reset | What was the highest level reached? |
| Total started thread count | Cumulative threads started since JVM start | Are new threads being created rapidly or slowly? |
| Thread state distribution | Threads per `NEW`/`RUNNABLE`/`BLOCKED`/`WAITING`/`TIMED_WAITING`/`TERMINATED` within observation scope | Are threads running, waiting on locks, or waiting on events? |
| Thread creation rate | Threads started per unit of time | Is continuous thread creation occurring? |
| Thread pool size | Workers in an executor | How many workers does the pool currently hold? |
| Active worker count | Workers executing tasks | How many workers are busy? |
| Queue depth | Tasks waiting for workers | Is work arriving faster than processing capacity? |
| OS task/thread count | Native threads/tasks seen by the OS | How many native threads does the JVM have and how close is the OS limit? |
| Thread CPU time | CPU time per thread over an interval | Which threads are genuinely consuming CPU? |

Some metrics are snapshots, some are cumulative counters, and some are pool gauges. Distinguish them when designing metrics and computing rates of growth.

### Current Count vs. Peak Count

Current count reports live threads at sampling time. Peak count is a high-water mark since JVM startup or the most recent peak reset. Peak does not decrease when threads terminate, so it cannot be used to conclude current thread count is still high.

### Total Started and Thread Churn

Total started thread count is a cumulative counter. Take the difference between two samples to estimate new threads started over an interval:

**Thread starts per second = (totalStarted(t2) − totalStarted(t1)) / (t2 − t1)**

If current count stays stable while total started rises quickly, the application may be creating and terminating many threads continuously. This is thread churn. Churn can incur native thread creation, stack allocation, scheduler, and GC overhead even when concurrent thread count does not rise.

`ThreadMXBean` does not expose a matching cumulative counter of terminated threads. Observe thread start/end events via JFR or custom instrumentation if finer counts are needed.

Total started is a cumulative counter over the JVM lifecycle. When a process restarts, the counter resets; monitoring systems must detect resets/counter decreases rather than treating negative deltas as valid creation rates. If peak count is reset via `resetPeakThreadCount()`, log the reset event so charts are not misread.

## 2. Java Thread States and Operational Meaning

Java defines states in `Thread.State`. These describe the JVM's view of a thread, not a one-to-one map to kernel states.

| State | Meaning | Interpretation during monitoring |
|---|---|---|
| `NEW` | `Thread` object created but not yet started | Typically absent from `ThreadMXBean` live threads |
| `RUNNABLE` | Running or ready to run | Inspect CPU time and stacks; does not always mean actively using CPU |
| `BLOCKED` | Waiting to acquire an intrinsic monitor | Many `BLOCKED` threads on the same lock indicate monitor contention |
| `WAITING` | Waiting indefinitely for an event | May be idle workers, queue/latch waiting, or parked |
| `TIMED_WAITING` | Waiting with a timeout | May be sleep, timed wait, timed park, or bounded waiting |
| `TERMINATED` | `run()` has exited | No longer a live thread; thread dumps usually omit terminated threads |

A `RUNNABLE` thread may be running on a CPU or ready and waiting for the scheduler. A `BLOCKED` thread is typically waiting for an intrinsic monitor. `ReentrantLock`/AQS park waiters and can show as `WAITING` or `TIMED_WAITING`. Some native I/O can still report `RUNNABLE` in Java while the thread blocks inside the kernel.

Therefore, state distribution must be combined with:

- CPU utilization and thread CPU time.
- Stack traces.
- Lock owners and wait durations.
- Executor active counts and queue depth.
- OS-level thread states or scheduling metrics when needed.

### `WAITING` Is Not Abnormal by Default

A pool with 100 workers and only 5 active tasks can have 95 workers waiting on the queue. That can be completely normal. Check how the pool is configured and whether workers are truly idle or stuck on a dependency.

If `WAITING` threads climb alongside queue depth and processing time, the system may have many workers waiting on a shared lock, semaphore, or resource. Stack traces distinguish normal queue waiting from waiting on congested resources.

## 3. Measuring Threads with `ThreadMXBean`

Java provides `ThreadMXBean` in `java.lang.management`. This bean exposes current platform thread count, peak count, total started count, and live thread state details.

Example retrieving primary counters:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class ThreadMetrics {
    private final ThreadMXBean bean =
        ManagementFactory.getThreadMXBean();

    public void report() {
        int current = bean.getThreadCount();
        int peak = bean.getPeakThreadCount();
        long totalStarted = bean.getTotalStartedThreadCount();

        System.out.printf(
            "current=%d, peak=%d, totalStarted=%d%n",
            current, peak, totalStarted
        );
    }
}
~~~

Key methods:

- `getThreadCount()`: live platform threads at invocation time.
- `getPeakThreadCount()`: highest live platform thread count since JVM start or peak reset.
- `getTotalStartedThreadCount()`: cumulative platform threads started since JVM start.
- `getAllThreadIds()`: IDs of live platform threads at invocation time.
- `getThreadInfo(...)`: state, stack, and lock info of threads by ID.

`ThreadMXBean` manages platform threads. Do not use `getThreadCount()` as the total virtual thread count in an application. If the application uses virtual threads, add tooling and instrumentation suited to the JDK/runtime, JFR, and application-level metrics.

### Sampling State Distribution

You can fetch IDs, retrieve `ThreadInfo`, and count by `Thread.State`:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.EnumMap;
import java.util.Map;

public final class ThreadStateSampler {
    private final ThreadMXBean bean =
        ManagementFactory.getThreadMXBean();

    public Map<Thread.State, Integer> sample() {
        long[] ids = bean.getAllThreadIds();
        ThreadInfo[] infos = bean.getThreadInfo(ids, 0);

        Map<Thread.State, Integer> counts =
            new EnumMap<>(Thread.State.class);

        for (Thread.State state : Thread.State.values()) {
            counts.put(state, 0);
        }

        for (ThreadInfo info : infos) {
            if (info != null) {
                Thread.State state = info.getThreadState();
                counts.merge(state, 1, Integer::sum);
            }
        }
        return counts;
    }
}
~~~

A thread can terminate between fetching IDs and fetching `ThreadInfo`, so some array entries can be `null`. State totals may differ slightly from `getThreadCount()` because sampling is not atomic. These are observational metrics, not a strictly synchronized transactional snapshot.

`ThreadInfo` with `maxDepth` `0` omits full stack traces, reducing overhead when only state counts are needed. During investigations, fetch deeper stacks or capture a dedicated thread dump.

Never export individual thread names or IDs as unbounded-cardinality metric labels. Group stably by component, executor name, worker role, or thread-name prefix; keep per-thread details in diagnostic snapshots or logs.

## 4. Measuring Thread Creation Rate and Detecting Churn

Current count can remain steady while the application spawns and destroys threads continuously. To detect this, track `totalStarted` over time.

Example:

| Time | Current | Peak | Total started |
|---|---:|---:|---:|
| T0 | 80 | 100 | 1,200 |
| T1 | 82 | 100 | 1,500 |
| T2 | 81 | 100 | 1,800 |
| T3 | 83 | 100 | 2,100 |

Current count is nearly flat, yet 300 new threads start every interval. This suggests churn. Inspect code creating threads per request, executors continually spawning workers, task schedulers, or libraries opening short-lived threads.

Thread creation rate between T0 and T1:

**(1,500 − 1,200) / interval duration**

If the interval is 60 seconds, the rate is 5 threads/second. This number is an example only. There is no universal threshold for all applications; compare against baselines and pool designs.

### Thread Growth vs. Thread Churn

- **Thread growth:** current count climbs over time without returning to baseline.
- **Thread churn:** `totalStarted` climbs rapidly while current count may stay flat because old threads terminate.
- **Thread pool warm-up:** pool expands workers up to core/max size and then stabilizes.
- **Thread leak:** threads outlive their intended lifecycle, usually due to unstopped workers, un-shutdown executors, or tasks that never finish.

Patterns can coexist. For instance, an application can both grow thread count during request bursts and churn by spawning new `Thread`s per request.

## 5. Tracking Threads Over Time

A single snapshot shows state at only one instant. To see trends, sample periodically with timestamps.

Core metrics can include:

- `jvm_threads_live_threads`: current platform thread count.
- `jvm_threads_peak_threads`: peak platform thread count.
- `jvm_threads_started_total`: cumulative platform thread starts.
- Thread state counts: `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`.
- Executor pool size, active count, queue size, and completed task count.
- Process OS thread count.
- Container `pids.current`/`pids.max` when using Linux cgroups.
- Process CPU, CPU throttling, and RSS/native memory.

Exact metric names depend on the exporter, agent, and framework. Verify actual mappings instead of assuming every library uses these exact names.

### Sampling Intervals

Choose a cadence fast enough to spot changes without heavy overhead. For example:

- 10–30 seconds for overview metrics in systems needing relatively fast reaction.
- 1–5 minutes for long-term trend dashboards.
- Event-driven thread dump/JFR snapshots when anomalies appear, rather than continuous capture.

These are starting points only. Appropriate frequency depends on instrumentation cost, thread count, operational requirements, and storage capacity.

### Aligning Timelines

For accurate analysis, align timestamps across:

- JVM thread metrics.
- Executor/pool metrics.
- Request rate and latency.
- CPU usage and throttling.
- Container memory and pids.
- GC activity.
- Deployment/restart events.

If thread count rises with request rate and drops once load subsides, it may simply be load-driven scaling. If count keeps climbing while idle, investigate lifecycles.

When calculating start rates or comparing deltas, sample within the same JVM lifetime. Tag series with instance/process start time or JVM uptime to separate counter resets from real changes.

## 6. Baselines and Alert Thresholds

There is no single standard thread count across all JVMs. Baselines depend on:

- JDK and JVM flags.
- Number of executors and worker configurations.
- Frameworks, libraries, GC, and JIT.
- CPU/memory quotas.
- Dependency and connection counts.
- Background load, scheduled tasks, and background workers.
- Whether virtual threads are used.

Establish baselines in steady operation, after warm-up and after caches/pools reach normal operating levels.

A baseline might record:

| Metric | Observed value |
|---|---|
| Current platform threads | 72 |
| Peak platform threads | 96 |
| Total started after 1 hour | 310 |
| `RUNNABLE` | 8 |
| `BLOCKED` | 1 |
| `WAITING` | 50 |
| `TIMED_WAITING` | 13 |
| OS threads | 85 |
| Executor active/max | 6/16 |
| Queue depth | 0 |

These numbers are examples only. Baselines must be measured from the actual system.

### Multi-Condition Alerting

Do not alert merely because current thread count crosses a static number. Combine conditions such as:

- Current thread count persistently above baseline.
- Thread count climbing steadily while request rate stays flat.
- Abnormally high `totalStarted` rate.
- OS thread count approaching the pids limit.
- Native memory/RSS rising alongside thread count.
- Rising `BLOCKED` threads concentrated on one lock.
- High `RUNNABLE` alongside CPU/run queue/throttling.
- Executor active count pinned at max with climbing queue depth.
- Thread count failing to drop after workload ends.

Useful alerts include a sustained duration window to avoid firing on brief bursts. Tune thresholds against SLOs, headroom, and actual container limits.

## 7. Tracking by Executor and Thread Pool

Total JVM thread count does not show which pool spawns workers. For `ThreadPoolExecutor`, observe:

- `getPoolSize()`: current workers in the pool.
- `getActiveCount()`: approximate count of workers executing tasks.
- `getLargestPoolSize()`: largest number of workers ever reached since pool creation.
- `getTaskCount()`: approximate total tasks submitted/scheduled per implementation accounting.
- `getCompletedTaskCount()`: completed task count.
- `getQueue().size()`: tasks waiting in the queue.

Example:

~~~java
ThreadPoolExecutor executor = ...;

int poolSize = executor.getPoolSize();
int active = executor.getActiveCount();
int largest = executor.getLargestPoolSize();
long submitted = executor.getTaskCount();
long completed = executor.getCompletedTaskCount();
int queued = executor.getQueue().size();

System.out.printf(
    "pool=%d active=%d largest=%d submitted=%d completed=%d queued=%d%n",
    poolSize, active, largest, submitted, completed, queued
);
~~~

Values like active count and queue size are snapshots/approximations that can change immediately after being read. Never use them as synchronization invariants or atomic business decisions.

### Pool Analysis

| Observed pattern | Possible interpretation | What to check |
|---|---|---|
| Pool size climbs then stabilizes | Pool warm-up or increased load | Core/max size and workload |
| Active pinned at max, queue climbs | Pool saturated | Task duration, dependency latency, rejections |
| Pool size steady, completed tasks rise | Pool reusing workers normally | Throughput and queue wait |
| Pool size grows continuously without shrinking | Configuration permits expansion or executors created repeatedly | Lifecycle and where executors are constructed |
| Queue low while thread count climbs | Non-pool threads or multiple executors | Thread names, thread dumps, registries |
| Active low while queue climbs | Blocked workers, pool shutting down, or scheduling issue | Stack traces and executor state |

When using multiple executors, give every pool a clear name and owner. Metrics should distinguish pools by component while avoiding dynamic per-thread or per-request labels.

## 8. Reconciling JVM Thread Count with OS Thread Count

Platform threads on common JVMs usually map one-to-one with native OS threads. Still, a process's OS thread count is normally higher than business thread count due to GC, JIT compiler, signal handling, runtime, framework, and native library threads.

On Linux, inspect:

~~~bash
grep '^Threads:' /proc/<PID>/status
~~~

List tasks:

~~~bash
ls /proc/<PID>/task
~~~

View thread states:

~~~bash
ps -L -p <PID> -o pid,tid,psr,stat,comm
~~~

Monitor per-thread context switches:

~~~bash
pidstat -w -t -p <PID> 1
~~~

These tools and paths are Linux-specific. Containers may mount procfs/cgroup differently; permissions also depend on the environment.

A difference between JVM `ThreadMXBean` and OS task count is not automatically an error. Account for runtime version, internal threads, native libraries, and how each tool counts.

### Cgroup PIDs Limit

In Linux cgroups, the pids controller caps tasks created inside the cgroup. With cgroup v2, `pids.current` shows current tasks and `pids.max` is the limit. Exact paths depend on cgroup hierarchy and container mounts.

Check the process's cgroup info:

~~~bash
cat /proc/<PID>/cgroup
~~~

Then read `pids.current` and `pids.max` under the corresponding cgroup path. Do not assume both files always sit directly under `/sys/fs/cgroup/` in every environment.

If `pids.current` approaches `pids.max`, the application can fail to create more platform threads or child processes even with free heap. Account for other tasks inside the same cgroup as counted by the kernel.

## 9. Using Thread Dumps to Understand Growing Thread Groups

When metrics show thread counts or a state climbing abnormally, take a thread dump:

~~~bash
jcmd <PID> Thread.print -l
~~~

Thread dumps provide:

- Thread name.
- Java `Thread.State`.
- Stack trace.
- Monitor/lock info in many cases.
- Thread group, priority, and daemon flag depending on output/JDK.

Capture multiple dumps a few seconds apart. Compare names, states, and stack traces to see:

- Do threads with identical stacks appear repeatedly?
- Are workers waiting normally on a queue or waiting on dependencies?
- Are multiple threads `BLOCKED` on the same monitor?
- Are threads looping inside the same method or retry loop?
- Which threads hold sockets, connections, or buffers for long durations?
- Which component created the threads?

A single dump can make a slow-processing thread look like a thread leak. Multiple dumps reveal whether threads make progress or remain stuck.

### Grouping by Thread Name

Name threads by convention:

~~~java
ThreadFactory factory = runnable -> {
    Thread thread = new Thread(runnable);
    thread.setName("orders-worker-" + sequence.incrementAndGet());
    return thread;
};
~~~

Prefixed names make filtering per-component threads straightforward. Group by patterns like:

- `orders-worker-*`
- `http-client-*`
- `scheduler-*`
- `database-pool-*`
- `ForkJoinPool-*`

Avoid putting request IDs or user IDs in thread names when they inflate cardinality and hinder observation. Detailed request identifiers belong in traces/logs.

## 10. JFR and Thread Start/End Events

Java Flight Recorder (JFR) tracks thread activity over time. Depending on JDK version and recording configuration, useful events can include:

- `jdk.ThreadStart`: thread started.
- `jdk.ThreadEnd`: thread terminated.
- `jdk.ThreadPark`: thread parked/waiting.
- `jdk.JavaMonitorEnter`: waiting to acquire an intrinsic monitor.
- `jdk.JavaMonitorWait`: `Object.wait` activity.
- `jdk.ExecutionSample`: stack trace samples of executing threads.

Event names, thresholds, and settings depend on JDK. If events are disabled or thresholds do not match, short-lived activities may not appear.

Start a time-bounded recording:

~~~bash
jcmd <PID> JFR.start name=thread-observation settings=profile duration=120s filename=threads.jfr
~~~

Once recording finishes, open the file in Java Mission Control to analyze thread start/end, parks, monitor contention, and execution samples.

JFR helps distinguish:

- Threads created frequently during a window.
- Unusually long-lived threads.
- Workers continually parking/waiting.
- Threads consuming CPU.
- Monitor contention or blocked tasks.

Recordings can incur overhead and produce files containing stack traces, class names, or sensitive data. Choose settings and durations sufficient to answer the investigative question; avoid enabling every high-detail event indefinitely without assessing cost.

## 11. Virtual Threads and `ThreadMXBean` Limitations

Since JDK 21, virtual threads are an official option for representing many concurrent tasks. A JVM can have vast numbers of virtual threads while maintaining far fewer platform/carrier threads.

`ThreadMXBean` and traditional platform-thread metrics do not count all virtual threads. When an application uses virtual threads, track separately:

- Platform/carrier thread counts.
- Live or active virtual thread counts.
- Runnable, parked, or I/O-waiting virtual thread counts.
- In-flight business tasks.
- Held downstream connections and resources.

Observability mechanisms for virtual threads depend on JDK and tooling. JFR, virtual-thread-aware thread dumps, runtime diagnostics, and application-layer instrumentation provide additional visibility. Verify capabilities on your deployed JDK.

Do not create per-virtual-thread metric labels. Count by workload, endpoint, executor/operation type, and aggregate state.

Virtual threads reduce the cost of spawning many blocking tasks without increasing CPU capacity or database connection limits. A million virtual threads can still overwhelm downstream dependencies unless bounded by semaphores, rate limits, or admission control.

## 12. Recognizing Abnormal Growth Patterns

| Time-series pattern | Symptom | Likely cause |
|---|---|---|
| Rises at startup then plateaus | Current count climbs during warm-up then stabilizes | JVM/frameworks initializing background workers |
| Rises with load then drops afterward | Current count fluctuates with request rate | Load-driven pool scaling or short-lived tasks |
| Current steady, `totalStarted` rises fast | Thread churn | Creating new `Thread`s too frequently |
| Current climbs steadily even when idle | Abnormal thread growth | Thread leak, repeating schedulers/tasks, or continually spawned executors |
| `WAITING` rises while queue is empty | Workers waiting on dependency/condition or stuck tasks | Inspect stack traces |
| `BLOCKED` climbs on the same monitor | Monitor contention | Long critical sections or shared locks |
| `RUNNABLE` climbs with CPU/run queue | Many jobs competing for CPU | Oversubscription, spinning, or CPU-bound backlog |
| OS thread count climbs while `ThreadMXBean` does not | Native threads outside platform threads or runtime/library threads | Inspect JNI/native libraries and JVM internals |
| Thread count steady while `pids.current` climbs | Other tasks or child processes in the cgroup growing | Inspect the entire cgroup |

A key sign of a thread leak is thread count failing to return to baseline or designed plateau after workload cycles. Still, verify whether retained workers are intentional. Schedulers or pools holding long-lived core threads are normal when clearly owned and bounded.

## 13. Connecting Thread Counts to CPU and Memory Budgets

Thread count is more than a concurrency metric. Each platform thread can consume native stack and kernel resources; runnable threads also compete for CPU.

### Native Memory

Nominal stack estimate:

**Stack budget ≈ platform thread count × configured stack size**

This is only a reservation/budget estimate, not exact RSS. Stacks may not be fully committed or resident. Beyond stacks, there are kernel metadata and runtime overhead.

If thread count climbs from 500 to 1,500, nominal native stack budget grows significantly even if heap stays unchanged. Monitor RSS, NMT, and container memory alongside thread count.

### CPU and Scheduling

When runnable threads exceed effective CPUs, run queues, context switches, and latency can climb. Yet high total thread count alone does not prove oversubscription; many threads may be `WAITING` or `TIMED_WAITING`.

Correlate:

- Runnable/CPU time.
- Process/container CPU utilization.
- Run queue.
- Context switches.
- CPU throttling.
- Throughput and p95/p99 latency.

### PIDs and Process Limits

Containers can hit pids limits before memory limits. Conversely, native stacks can exhaust memory before pids limits. Monitor both `pids.current`/`pids.max` and memory current/limit.

## 14. Thread Growth Investigation Procedure

When dashboards show abnormal thread growth, follow these steps:

1. **Verify scope:** exact JVM, PID, container, pod, and time window.
2. **Compare with baseline:** current, peak, `totalStarted`, and growth rate.
3. **Correlate with load:** request rate, in-flight requests, queue depth, deployments, and scheduled jobs.
4. **Group threads:** by name prefix, executor, daemon flag, and stack trace.
5. **Check state distribution:** `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING`.
6. **Capture multiple thread dumps:** see which thread groups repeat and what they wait on.
7. **Measure OS/container:** native thread count, `pids.current`/max, CPU, RSS, and throttling.
8. **Record JFR if needed:** thread start/end, park, monitor contention, and execution samples.
9. **Identify owners:** which component creates threads, who must stop them, and what the stop condition is.
10. **Fix and verify:** replay workload and observe thread counts plateauing and `totalStarted` rate returning to normal.

If thread count rises alongside queue depth, the issue may be backlog or pool scaling. If thread count climbs while idle, look for scheduled tasks or worker creation lacking shutdown. If current stays flat while `totalStarted` climbs rapidly, investigate churn.

## 15. Time-Series Analysis Example

Suppose a service processes requests using three executors. The dashboard records:

| Time | JVM platform threads | Orders active/max | Orders queue | Total started |
|---|---:|---:|---:|---:|
| 09:00 | 90 | 4/16 | 0 | 2,000 |
| 09:05 | 104 | 16/16 | 300 | 2,020 |
| 09:10 | 105 | 16/16 | 850 | 2,040 |
| 09:15 | 105 | 15/16 | 200 | 2,060 |
| 09:30 | 105 | 3/16 | 0 | 2,080 |

In this example, thread count climbs from 90 to 105 and stabilizes. The Orders pool hits max and the queue spikes during peak load, then drains once traffic subsides. This reflects pool warm-up or scaling up to max, not yet a thread leak.

If after 09:30 current count kept climbing 105 → 120 → 135 despite request rate and queue being 0, investigate the new threads. If current stayed at 105 while `totalStarted` jumped 2,080 → 5,000 in a short span, churn is likely occurring.

The next step is capturing a thread dump and grouping by thread name. If new threads belong to `retry-worker-*` or per-request names, inspect creation sites. If they belong to long-lived configured worker pools, verify pool owners and lifecycles.

## 16. Designing Metrics and Dashboards

A thread-monitoring dashboard should include at least four groups:

### JVM Threads

- Current platform thread count.
- Peak platform thread count.
- Total started thread count.
- Start rate per minute.
- State distribution.
- Thread CPU time if needed.

### Executor/Pool

- Pool size and max size.
- Active worker count.
- Queue depth and queue wait time.
- Completed task rate.
- Rejected task count.
- Task duration and shutdown state.

### OS/Container

- OS thread count.
- `pids.current` and `pids.max`.
- Process RSS/native memory.
- CPU utilization, run queue, context switches.
- CPU throttling.
- Container memory current/limit.

### Application

- Request rate and in-flight requests.
- p50/p95/p99 latency.
- Timeout/error rate.
- Dependency latency and connection pool pending.
- Deployment/restart events.

Never use thread IDs, request IDs, or sequence-numbered thread names as metric labels. High-cardinality labels bloat memory and load on monitoring systems. Use stable labels by service, pool, component, and state; keep per-thread details in dumps or logs.

## 17. Alerts and Thresholds

Good alerts rely on trends and headroom rather than a single instantaneous value.

Possible alert conditions:

- Current thread count above baseline across multiple intervals.
- Thread count rising continuously while request rate is flat.
- `totalStarted` rate exceeding baseline over a sustained period.
- `pids.current` reaching a high ratio of `pids.max`.
- Native memory/RSS rising alongside thread count.
- Pool active pinned at max with steadily climbing queue.
- `BLOCKED` count rising with latency or lock wait.
- Thread count failing to drop after load subsides.
- Shutdown duration rising or workers missing shutdown deadlines.

Example alert logic:

~~~text
IF live_platform_threads > baseline_threads * 1.5
AND condition persists for 10 minutes
THEN warn

IF pids_current / pids_max > 0.85
AND live_platform_threads is increasing
THEN critical

IF total_started_rate > baseline_start_rate * 3
AND live_thread_count is stable
THEN investigate thread churn
~~~

Coefficients in this example are illustrative only. Calibrate against baselines, container limits, normal traffic spikes, and SLOs. Never fire a critical alert solely because peak count was high in the past; peak is a high-water mark and may not reflect current state.

## 18. Common Mistakes When Measuring Threads

| Measurement mistake | Why it is wrong | How to fix |
|---|---|---|
| Using peak count as current count | Peak does not drop when threads exit | Track current separately |
| Treating `totalStarted` as live threads | It is a cumulative counter | Compute deltas over time |
| Assuming `RUNNABLE` means executing on CPU | `RUNNABLE` covers both runnable and running | Combine CPU time and OS metrics |
| Treating `WAITING` as a leak | Idle workers normally wait on queues | Compare with pool size, queue, and stacks |
| Expecting JVM thread count to equal OS task count | OS also includes runtime/native threads | Understand each source's scope |
| Taking only one thread dump | Cannot tell if threads make progress | Take multiple dumps over time |
| Not grouping threads | Cannot tell which component creates threads | Name and group by pool/component |
| Putting thread IDs in metric labels | Unbounded cardinality | Use aggregate metrics |
| Ignoring pids limits | Tasks can exhaust before heap fills | Monitor cgroup pids and OS limits |
| Ignoring virtual threads | `ThreadMXBean` is not total virtual threads | Use JFR/runtime/app metrics suited to them |

## 19. Operations Checklist

- [ ] Current, peak, and total started thread metrics exist.
- [ ] Thread start rate over time is tracked.
- [ ] Java `Thread.State` distribution is captured.
- [ ] Understood that `RUNNABLE` does not guarantee active CPU usage.
- [ ] Per-executor/pool metrics are collected.
- [ ] Queue depth, active workers, and rejected tasks are monitored.
- [ ] Thread names carry stable per-component prefixes.
- [ ] Thread dumps/JFR are captured on abnormal thread growth.
- [ ] JVM counts are reconciled with OS thread counts.
- [ ] `pids.current`/`pids.max` and process/container memory are tracked.
- [ ] CPU, run queue, context switches, and throttling are monitored as needed.
- [ ] Post-warm-up baselines and trend-based thresholds are established.
- [ ] Dynamic IDs are excluded from metric labels.
- [ ] Virtual threads are monitored separately if used.
- [ ] Thread counts are verified after load drops and after shutdown.
- [ ] Every thread/executor has an explicit owner and termination procedure.

## Conclusion

Effective thread monitoring combines current count, peak count, total started, state distribution, and executor metrics. Current count shows live threads; total started detects churn; state distribution and thread dumps reveal what threads are doing; OS/container metrics reveal remaining native thread and pids budgets.

A high thread count can be normal if pools are bounded and workers are waiting. Warning signs worth investigating are thread counts rising without plateauing after load, abnormal creation rates, native memory or pids nearing limits, or groups of threads blocked together on locks/dependencies. Combining `ThreadMXBean`, JFR, thread dumps, and time-series metrics identifies which component spawns threads and which lifecycles are unmanaged.

When applications adopt virtual threads, separate platform/carrier thread counts from virtual thread counts and in-flight task counts. Regardless of thread type, CPU, memory, sockets, connection pools, and downstream capacity remain finite. Solid baselines, low-cardinality metrics, bounded queues/concurrency, and controlled shutdown keep thread budgets stable in production.
