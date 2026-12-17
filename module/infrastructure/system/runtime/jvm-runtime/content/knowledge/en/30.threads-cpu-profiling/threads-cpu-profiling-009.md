# Correlating CPU Profiles with Compilation, GC, and Application Work

## Lesson Objectives

When JVM CPU usage spikes, a single flame graph or standalone process CPU metric is insufficient to pinpoint the cause. CPU may be consumed by application threads handling requests, JIT compiler threads generating machine code, GC workers reclaiming memory, or other runtime threads/components. These activities can run concurrently and compete for the same CPU quota.

A CPU profile can show stacks from application methods, compilers, or GC workers, yet you must understand how the data was collected. JFR execution samples are stack samples taken at sampling instants; compilation and GC events describe runtime work with their own semantics; thread CPU time measures a thread's CPU usage over an interval; OS metrics reflect the process and container. These signals complement one another and cannot be substituted or summed directly.

This lesson shows how to correlate CPU profiles with three main work categories: JIT compilation, garbage collection, and application processing. You will learn to identify thread roles, separate CPU time from event duration, correlate JFR with GC logs and OS metrics, and build a timeline explaining why CPU surged or latency degraded.

After this lesson, you will be able to:

- Distinguish process CPU, thread CPU time, execution samples, and wall-clock duration.
- Identify application threads, JIT compiler threads, GC workers, and JVM service threads.
- Correlate JFR execution samples with compilation events without mistaking compilation duration for CPU time.
- Distinguish GC pause duration, concurrent phase duration, and total CPU used by GC workers.
- Recognize how application allocation pressure can drive up GC CPU.
- Cross-check CPU profiles against thread dumps, GC logs, JFR, and OS/container metrics.
- Analyze the latency impact of JIT warm-up, deoptimization, GC, and CPU quotas.
- Build a unified timeline across compilation, GC, and request workloads.
- Design measurements with baselines, matched workloads, and multiple runs.
- Write CPU attribution conclusions broken down by activity group with evidence and limitations.

## 1. Why Correlate CPU Profiles with Runtime Events?

A Java process consumes CPU across multiple types of work. Looking solely at process CPU tells you how much CPU the process uses, not how much belongs to application code, the compiler, or the collector.

For example, in a 10-second window:

- Application threads use ~5 CPU-seconds.
- GC workers use ~2 CPU-seconds.
- JIT compiler threads use ~1 CPU-second.
- Other runtime/native threads use ~0.5 CPU-seconds.

Total CPU time can exceed 10 seconds because multiple threads execute concurrently across cores. Process CPU percentages also depend on whether your tool normalizes to a single core or total available CPUs.

### 1.1. Three Main Work Categories

~~~text
                         JVM process
                              |
             +----------------+----------------+
             |                |                |
       Application work   JIT compilation   Garbage collection
             |                |                |
       request threads    compiler threads   GC worker threads
             |                |                |
       business stacks    compile events     GC phase events
             |                |                |
             +----------------+----------------+
                              |
                    OS / container CPU
                  usage, quota, throttling
~~~

- **Application work:** executes business logic, frameworks, serialization, parsing, database clients, request handling, and background jobs.
- **JIT compilation:** compiles bytecode into native code, optimizes methods, and manages the code cache.
- **Garbage collection:** marking, evacuation, copying, relocation, sweeping, or collector-specific phases.

These categories are not always completely separate. Application threads allocate objects; allocation pressure triggers more GC work. JIT can compile methods while the application continues running. Concurrent GC work can consume CPU while requests are actively processed.

### 1.2. One Symptom, Multiple Causes

A post-deployment CPU spike can stem from:

- JIT warm-up compiling many methods.
- Rising traffic or concurrency.
- Rising allocation rate causing more GC activity.
- A CPU-heavy new code path.
- GC workers competing with application threads under a tight CPU quota.
- A native library consuming CPU while Java stacks appear incomplete.
- Monitoring/profiling overhead itself adding CPU.

To locate the true cause, align CPU profiles with runtime events and workload metrics on the same timeline.

## 2. Distinguishing Time Types and CPU Metrics

### 2.1. Process CPU Time

Process CPU time is the sum of CPU time accounted to the process's threads by the OS/runtime. When multiple threads run in parallel, total CPU time grows faster than wall-clock time.

For instance, four threads running simultaneously on four cores for one second can consume nearly four CPU-seconds. Thus, process CPU utilization can show near 400% in tools normalized to one logical CPU.

In containers, CPU quota may be smaller than host core counts. Always note whether metrics normalize against host CPU, cpuset, or quota.

### 2.2. Thread CPU Time

Thread CPU time is the amount of CPU consumed by an individual thread during an interval. Compute deltas between two readings:

~~~text
thread_cpu_delta = cpu_time_now - cpu_time_before

thread_cpu_percent =
    thread_cpu_delta / elapsed_wall_time * 100
~~~

A value of 100% equals one logical CPU continuously occupied over that window. Combined percentages across multiple threads can exceed 100%.

Thread CPU time excludes time the thread spent sleeping, awaiting locks, parked, or awaiting I/O if it did not consume CPU during that wait.

### 2.3. Execution Samples

CPU sampling profilers capture thread stacks at sampling intervals. Frequently sampled stacks carry larger weight in the profile.

Execution samples answer "where are threads actively executing code?" They are not exact CPU-cycle measurements per method and not method invocation counters.

Frames appearing in a profile must be attributed to a thread and activity type. Frames on compiler threads represent compilation work. Frames on GC workers represent collector work. Frames on request threads represent application work or runtime work triggered by requests.

### 2.4. Event Duration

A JFR event's duration describes the event span per that event's semantics. Duration does not necessarily equal CPU time.

Examples:

- Compilation event duration shows the recorded compilation span; it does not automatically equal total compiler CPU time.
- GC phase duration can be the phase's wall-clock span; multiple GC workers may run in parallel.
- Monitor contention duration reflects waiting time per event semantics, not CPU consumed.
- Request duration can encompass CPU, I/O wait, lock wait, and queue time.

### 2.5. Wall-Clock Latency

Wall-clock latency is the real elapsed time of an operation. A 500 ms request might use only 30 ms of CPU while spending most of its time awaiting databases, queues, or locks.

A CPU profile cannot explain overall latency when most time is spent waiting. Combine tracing, JFR duration events, thread states, and pool metrics.

### 2.6. Comparison Table

| Signal | Question answered | What NOT to infer |
|---|---|---|
| Process CPU | How much CPU is the process consuming? | Which thread group is using CPU |
| Thread CPU delta | Which threads consumed CPU in the window? | How long threads spent waiting |
| Execution samples | Which stacks are sampled most often while executing? | Exact invocation counts or CPU cycles |
| Compilation event | Which compilations ran and how long did they span? | Total compiler CPU time |
| GC phase duration | How long did the GC phase last per the event? | Combined CPU of all GC workers |
| Request latency | How long did the user wait? | Request CPU time |
| OS throttling | How is the process/container CPU-capped? | Which specific code path generates load |

## 3. Identifying Thread Groups Inside the JVM

### 3.1. Application Threads

Application threads execute requests, background jobs, scheduled tasks, message consumers, and framework-managed work.

Common signs:

- Stacks include application or framework packages.
- Thread names indicate HTTP workers, executors, schedulers, or consumers.
- Thread CPU time scales alongside throughput or workload.
- JFR execution samples show business methods, serialization, parsing, or data processing.

Thread names are clues, not infallible identifiers. Frameworks can change naming conventions, and one thread can handle diverse tasks over time.

### 3.2. JIT Compiler Threads

HotSpot runs compiler threads for C1/C2 or compiler pipelines per configuration and JDK. They compile methods the runtime deems hot enough or in need of optimization.

Possible signs:

- Thread names contain `Compiler` or `C1`/`C2`.
- Dense JFR compilation events.
- Compiler-related stacks appearing in CPU samples.
- Code Cache growing during warm-up.
- Rising compilation queue or compilation activity.

Thread names and compiler thread counts depend on JDK, tiered compilation, CPU visibility, and flags. Never hardcode thread names across all runtimes.

### 3.3. GC Worker and Concurrent GC Threads

GC threads execute collector tasks:

- Young/old collections.
- Marking.
- Evacuation/copying.
- Relocation.
- Sweeping.
- Reference processing.
- Concurrent cycles and cleanup.

Some collectors use parallel worker pools during pauses; others run concurrent workers alongside the application. Thread names depend on the collector and JDK.

### 3.4. JVM Service Threads

Beyond those three main groups:

- Reference Handler.
- Finalizer thread on runtimes still supporting finalization.
- Signal Dispatcher.
- VM thread.
- Service thread.
- Sweeper or compiler support threads.
- Attach Listener.
- Native library worker threads.

These threads can consume CPU or impact resource lifecycles. Do not lump all non-application threads under "GC."

### 3.5. Virtual Threads and Carrier Threads

Virtual threads are multiplexed by the scheduler onto carrier platform threads. Thread CPU time via `ThreadMXBean` does not always offer direct per-virtual-thread attribution as it does for platform threads.

When using virtual threads:

- Monitor carrier/platform thread CPU.
- Use JFR virtual-thread events if supported by the JDK.
- Combine application traces or task-level metrics.
- Distinguish runnable virtual threads from carrier threads actively burning CPU.

High virtual thread counts do not automatically imply proportional increases in OS threads or CPU utilization.

## 4. Correlating CPU Profiles with JIT Compilation

### 4.1. Two Types of CPU to Distinguish

JIT relates to CPU in two distinct ways:

1. **Compilation CPU:** compiler threads spending CPU compiling and optimizing methods.
2. **Execution CPU:** application threads executing JIT-compiled native code.

Seeing an application method take high CPU in a profile does not mean the JIT compiler is burning CPU. That method may already be compiled and executing native instructions.

Conversely, high compiler thread CPU during warm-up does not mean business methods became heavier; the runtime may simply be optimizing code for upcoming requests.

### 4.2. Tiered Compilation and Warm-Up

HotSpot can use multiple compilation tiers. Methods start interpreted or at lower tiers, then get recompiled with deeper optimizations once sufficiently hot and profiled.

During warm-up:

- Compiler threads may consume substantial CPU.
- Application threads both execute and gather profiling data.
- Code Cache grows.
- Methods recompile at higher tiers.
- Latency and throughput shift over time.

Never treat a startup profile as representative of steady state if your target workload is warmed-up requests.

### 4.3. Compilation Events Are Not Compiler CPU Counters

JFR includes events like `jdk.Compilation` on supported JDKs. Events can report method, compiler, compile ID, duration, code size, and completion status depending on version.

Compilation duration is not total compiler-thread CPU time. Compiler threads may wait, run concurrently with other compiler threads, or compete for CPU with the application. To measure CPU, cross-check thread CPU time or an OS profiler.

### 4.4. Execution Samples of Compiled Methods

Once compiled, execution samples show application stacks. JIT inlining can reshape call trees relative to source code. Some logical frames may be reconstructed by profilers; exact rendering depends on the tool.

When spotting a hot method:

- Check which compilation tier it reached if data is available.
- Inspect compilation events within the same window.
- Inspect execution samples on application threads.
- Separate compilation activity from execution activity.
- Check whether code was inlined or deoptimized.

### 4.5. Deoptimization and Recompilation

JIT can invalidate speculative optimizations and revert execution levels when assumptions break. Deoptimization or recompilation can cause temporary CPU spikes and shift profiles.

If JFR/runtime exposes deoptimization events, align them beside compilation events and execution samples. Event availability and names depend on the JDK.

### 4.6. Code Cache

The Code Cache holds JIT-generated native code. Code Cache growth during warm-up can be completely normal. If the Code Cache nears capacity or shows code-cache pressure, compilation behavior can change.

Cross-check:

- Code Cache `MemoryPoolMXBean`.
- NMT Code category.
- JFR compilation events.
- Compiler thread CPU.
- Runtime warnings or compilation-disabled events if present.

Never diagnose a Code Cache leak solely from rising committed memory at startup.

## 5. Correlating CPU Profiles with Garbage Collection

### 5.1. GC Can Burn CPU While Pauses Stay Short

Concurrent collectors perform part of their work in parallel with the application. CPU can surge because concurrent GC workers are active while stop-the-world pauses remain short.

Therefore:

- Short pauses do not mean GC consumes no CPU.
- Long GC durations do not mean the entire duration is stop-the-world.
- GC worker CPU time can exceed wall-clock duration when multiple workers run concurrently.
- Concurrent GC can starve the application of CPU inside tight container quotas.

### 5.2. Pause Phases and Concurrent Phases

GC logs/JFR record distinct phases:

- Stop-the-world pause phases.
- Concurrent marking or concurrent relocation.
- Reference processing.
- Cleanup.
- Evacuation or compaction.
- Collector-specific phases.

Event names and phase structures vary by collector and JDK. Read the log/event metadata for your exact runtime.

### 5.3. GC Phase Duration Is Not Total Worker CPU

Illustrative example: a GC phase lasts 200 ms using 4 workers running roughly in parallel. Combined worker CPU time can approach 800 ms while wall-clock duration is just 200 ms.

Consequently, do not compare GC phase duration directly against process CPU-seconds without accounting for worker count and parallelism.

### 5.4. Allocation Pressure Connects Application to GC

Application code allocating heavily can drive up the allocation rate. When allocation outpaces reclamation or heap headroom shrinks, GC runs more frequently.

A causal chain can look like:

~~~text
Application allocation rate rises
             |
             v
More frequent / larger GC work
             |
             v
GC workers consume more CPU
             |
             v
Less CPU headroom for application
             |
             v
Request throughput or latency degrades
~~~

Here, GC is where CPU is spent, yet the origin lies in application allocation patterns. Tuning GC flags without inspecting allocation profiles may treat only the symptom.

### 5.5. High GC CPU or High Application CPU?

Cross-check:

- Execution samples on GC worker threads.
- GC event counts and phase durations.
- Allocation rate and allocation profile.
- Post-collection heap occupancy.
- Process CPU and container throttling.
- Application thread CPU time.
- Request throughput and latency.

If GC worker CPU climbs alongside allocation rate, inspect allocation sites. If GC CPU is high even without rising allocations, examine live set size, collector configuration, heap headroom, and internal GC behavior.

## 6. Correlating CPU Profiles with Application Work

### 6.1. Application Stacks Can Include Runtime Work

A request thread can trigger:

- Allocation and object initialization.
- Class loading.
- Reflection or dynamic proxies.
- Locking and synchronization.
- Native methods.
- Serialization/compression.
- Database/network clients.

CPU samples on a request thread may reflect business methods or runtime/library methods. Categorize by stack frames, not just thread name.

### 6.2. A CPU Hotspot Is Not Always the Latency Bottleneck

A method may consume substantial aggregate CPU without sitting on the critical path of slow requests. Conversely, a rare lock wait can spike p99 latency while barely registering in a CPU profile.

Combine CPU profiles with:

- Request latency histograms.
- Distributed traces.
- Executor queue depth.
- Connection pool waits.
- Lock contention events.
- Socket/file I/O durations.
- Thread park events.

### 6.3. Background Work

Scheduled jobs, metrics exporters, log appenders, async consumers, and cache refreshes can burn CPU without appearing in request traces. Place thread roles and task context alongside profiles to separate foreground from background workloads.

### 6.4. Workload Correlation

Record request count, throughput, concurrency, queue depth, and payload mix for the exact JFR recording window. If CPU climbs while throughput stays flat, suspect background jobs, retry storms, spin loops, or GC/JIT overhead.

## 7. Useful JFR Events for Correlation

JFR event availability depends on JDK vendor/version, VM, and recording settings. Inspect recording metadata to confirm active events before building automation.

| Category | Possible events | Meaning |
|---|---|---|
| CPU execution | `jdk.ExecutionSample` | Stack sample of thread executing Java code |
| Native execution | `jdk.NativeMethodSample` | Native stack sample if supported by runtime |
| Compilation | `jdk.Compilation` | Details of a single compilation |
| Compiler phase | `jdk.CompilerPhase` | Compiler phase details if present |
| Deoptimization | `jdk.Deoptimization` | Deoptimization events if present |
| GC | `jdk.GarbageCollection` | Collection-level event |
| GC phase | `jdk.GCPhasePause`, `jdk.GCPhaseConcurrent` | Phase-specific events depending on JDK |
| Heap summary | `jdk.GCHeapSummary` | Heap state at certain GC milestones |
| Safepoint | `jdk.SafepointBegin`, `jdk.SafepointEnd` or related events | Safepoint timing per JDK |
| Thread | `jdk.ThreadStart`, `jdk.ThreadEnd`, `jdk.ThreadPark` | Thread lifecycles and parking |
| Lock | `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait` | Monitor contention/waits per threshold |
| Allocation | `jdk.ObjectAllocationSample` | Allocation sampling |

Do not assume every event in this table exists or is enabled on every JDK. Use `jfr metadata` or Java Mission Control to inspect the actual schema.

### 7.1. Execution Samples

Execution samples show which stacks are most often observed on running threads. Group by thread name/type and stack frames to distinguish application, compiler, and GC work.

### 7.2. Compilation Events

Read method, compiler, compile ID, duration, code size, and success fields if present. Place them alongside execution samples to separate the compilation phase from method execution.

### 7.3. GC Events

Read collector name, cause, duration, and phase hierarchy if present. Separate pause phases from concurrent phases; avoid collapsing everything into one "GC time" figure when attributing CPU.

### 7.4. Safepoint Events

Safepoint events explain time the JVM spent bringing threads to a safepoint and executing VM operations. Time to reach a safepoint differs from the pause operation duration itself. Correlate with GC logs and latency.

### 7.5. Thread Lifecycle

`ThreadStart`/`ThreadEnd` and thread names help identify pool growth, compiler/GC worker lifecycles, or thread leaks. Event counts do not replace thread CPU time.

## 8. Capturing JFR and Complementary Data

### 8.1. Time-Bounded Recordings

Example on JDKs supporting matching `jcmd` JFR commands:

~~~bash
jcmd <pid> JFR.start name=cpu-runtime-correlation settings=profile duration=180s filename=cpu-runtime-correlation.jfr
~~~

Before running, verify:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> JFR.check
~~~

Settings names and options vary by JDK. `profile` captures more events than `default`, so evaluate overhead and file size.

### 8.2. Inspecting the Recording

~~~bash
jfr summary cpu-runtime-correlation.jfr
jfr metadata cpu-runtime-correlation.jfr
~~~

`summary` verifies duration, event counts, and file integrity. `metadata` lists the exact event types and fields inside the recording.

### 8.3. Printing Event Groups

~~~bash
jfr print --events jdk.ExecutionSample,jdk.Compilation,jdk.GarbageCollection cpu-runtime-correlation.jfr
~~~

If an event is absent or named differently in your JDK, check `metadata` and use the names listed by the tool. Filter large outputs by time range, thread, or event.

### 8.4. GC Logging

On JDK 9+, enable unified logging:

~~~bash
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

Use GC logs to observe phases, pauses, and ergonomic decisions. Do not assume GC log durations equal total worker CPU time.

### 8.5. Thread Dumps

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dumps show thread roles, stacks, and lock states at capture time. They are snapshots, not CPU history. Take multiple dumps spaced apart if checking whether threads advance or stall.

### 8.6. OS-Level Thread CPU

On Linux you can use:

~~~bash
pidstat -t -p <pid> 1
top -H -p <pid>
~~~

These tools observe CPU per native thread/TID. Map TIDs to thread dumps or JFR whenever possible. Thread naming and display formats vary across OSes and tools.

In containers, inspect cgroup CPU quota and throttling. High process CPU relative to host may still be constrained if the container has a small quota.

## 9. Measuring Thread CPU Time with `ThreadMXBean`

### 9.1. Capability Checks

`ThreadMXBean` may or may not support CPU timing. Before reading:

- Check `isThreadCpuTimeSupported()`.
- Check `isThreadCpuTimeEnabled()`.
- If supported yet disabled, enable only with clear need and after assessing overhead.
- Ignore negative/unsupported readings.
- Handle threads terminating between snapshots.

### 9.2. Delta Measurement Example for Platform Threads

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.HashMap;
import java.util.Map;

public final class ThreadCpuWindow {
    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isThreadCpuTimeSupported()
                || !bean.isThreadCpuTimeEnabled()) {
            System.out.println("Thread CPU time is unavailable");
            return;
        }

        Map<Long, Long> before = new HashMap<>();
        Map<Long, String> names = new HashMap<>();

        for (long id : bean.getAllThreadIds()) {
            long cpu = bean.getThreadCpuTime(id);
            ThreadInfo info = bean.getThreadInfo(id);

            if (cpu >= 0 && info != null) {
                before.put(id, cpu);
                names.put(id, info.getThreadName());
            }
        }

        long wallStart = System.nanoTime();
        Thread.sleep(1000);
        long wallElapsed = System.nanoTime() - wallStart;

        for (Map.Entry<Long, Long> entry : before.entrySet()) {
            long id = entry.getKey();
            long cpuNow = bean.getThreadCpuTime(id);

            if (cpuNow < 0 || cpuNow < entry.getValue()) {
                continue;
            }

            long cpuDelta = cpuNow - entry.getValue();
            double oneCorePercent =
                    cpuDelta * 100.0 / wallElapsed;

            System.out.printf(
                    "thread=%d name=%s cpuPercentOfOneCore=%.1f%n",
                    id, names.get(id), oneCorePercent);
        }
    }
}
~~~

This illustrates a one-second window. In real systems, avoid printing every thread every second when thread counts are large; aggregate by group and limit frequency.

### 9.3. Limitations with Virtual Threads

`ThreadMXBean` CPU time is not a complete direct attribution mechanism for individual virtual threads. Virtual threads run on carrier platform threads; measuring carrier CPU does not automatically show how much CPU each virtual task used.

Use JFR virtual-thread events, application instrumentation, or task-level metrics when per-virtual-thread attribution is needed.

### 9.4. Do Not Confuse Thread CPU with Event Duration

A thread can consume 10 ms of CPU during a 500 ms operation because the rest was I/O wait. A 30 ms compilation event does not mean the compiler thread spent all 30 ms on CPU. Always specify the exact time type.

## 10. Building a Unified Timeline

### 10.1. Synchronizing Timestamps

To link CPU profiles, JIT, GC, and request workloads:

- Use the same recording window or alignable timestamps.
- Record wall-clock start/end and JVM uptime.
- Record process start time to detect restarts.
- Record workload phases and deployment markers.
- Use a monotonic clock for intra-process durations.
- Account for clock skew when merging data across hosts.

### 10.2. Example Timeline

~~~text
Time       Application       JIT compiler          GC
----------------------------------------------------------------
0-10s      startup/load      compile many methods  little GC
10-20s     warm-up requests  compilation active    young collections
20-30s     steady requests   lower compile rate    concurrent cycle
30-40s     CPU hotspot       occasional compile    GC workers busy
40-50s     lower traffic     mostly idle            cleanup/pause
~~~

This is an illustrative timeline. In reality, JIT, GC, and application work overlap rather than running in neat sequential blocks.

### 10.3. Grouping by Thread

Build a summary table by thread group:

| Thread group | CPU time delta | Execution samples | Runtime events | Interpretation |
|---|---:|---:|---|---|
| Application workers | 4.8 CPU-s | 62% | Request/IO/lock events | Business workload |
| Compiler threads | 0.9 CPU-s | 11% | Compilation events | JIT warm-up/recompile |
| GC workers | 1.7 CPU-s | 20% | GC phase events | Collector work |
| Other JVM/native | 0.5 CPU-s | 7% | Thread/runtime events | Runtime support |

Numbers are purely illustrative formatting examples. Never add sample percentages and CPU time together as if they shared units. Keep each column faithful to its semantics.

### 10.4. Do Not Match by Thread Name Alone

Thread names can change across JDKs and collectors. Combine:

- Thread ID/TID.
- Thread name.
- Stack frames.
- JFR event thread identity.
- OS thread metrics.
- Thread lifecycle events.

Thread IDs can be reused after threads terminate; process identity and timestamps prevent misattribution.

## 11. Investigation Workflow for CPU Spikes

### Step 1: Confirm Where CPU Rose

Measure process CPU, host CPU, container quota, and throttling. Determine whether the process actually consumed more CPU or simply had its CPU entitlement tightened.

### Step 2: Record Workload Context

Capture throughput, request mix, concurrency, queue depth, background jobs, and deployment timestamps. Higher CPU from higher traffic differs from higher CPU per request.

### Step 3: Capture a Representative JFR Profile

Choose profile and duration long enough to gather samples. Separate startup/warm-up from steady state where needed. Record JDK, JFR settings, and event availability.

### Step 4: Classify Thread Samples

Group samples into application, compiler, GC, and other runtime/native. Rely on thread identity and stacks, not package names alone.

### Step 5: Correlate Compilation

If compiler activity rises, inspect compilation events, JIT warm-up, deoptimization, Code Cache, and deployment/class-loading changes.

### Step 6: Correlate GC

If GC worker samples rise, inspect GC event counts, phase durations, allocation rates, heap occupancy, live sets, and collector configuration.

### Step 7: Correlate Application Work

If application samples rise, inspect self-weight hot frames, request/task types, algorithms, allocations, and I/O. Determine whether CPU rose per request or from higher request volume.

### Step 8: Check OS/Native Activity

If Java samples do not explain process CPU, examine native samples, OS profilers, per-TID thread CPU, and native library activity.

### Step 9: Formulate a Hypothesis and Change One Variable

Example: "Compiler threads burn CPU during warm-up due to many generated classes post-deploy." Verify with compilation events and class loading, then test one scoped change.

### Step 10: Re-Run and Compare

Use the same workload, concurrency, CPU quota, and JDK. Compare per-group CPU time, throughput, p99, GC behavior, and compilation rate. Keep or roll back based on acceptance criteria.

## 12. Case Study: CPU Spike Right After Deployment

Suppose after deployment:

- Process CPU spikes for the first 90 seconds.
- Request latency fluctuates.
- After a few minutes, CPU drops and throughput stabilizes.
- Heap usage shows no abnormal growth.

One hypothesis is JIT warm-up and class loading. Check:

1. Do JFR execution samples show compiler thread activity?
2. Are compilation events dense during the initial period?
3. Did class loading rate rise?
4. Did Code Cache grow and then plateau?
5. Did application execution samples shift once compilation settled?
6. Did GC activity rise concurrently from warm-up allocations?

If compiler activity subsides over time and latency stabilizes, evidence fits warm-up. If compiler CPU stays elevated past steady state, check recompilation/deoptimization, generated code, or Code Cache pressure.

Never conclude solely from process CPU dropping; traffic may also have dropped over the same window.

## 13. Case Study: High GC CPU with Short Pauses

Suppose:

- GC pause p99 is low.
- Process CPU climbs.
- JFR shows many GC worker samples.
- Container CPU throttling climbs.
- Request p99 climbs.

This may be concurrent GC competing with application threads for CPU. Next steps:

1. Check concurrent GC phase durations.
2. Measure GC worker thread CPU deltas if possible.
3. Inspect allocation rate and live set.
4. Check heap headroom and collector pacing.
5. Inspect cgroup CPU quota/throttling.
6. Check whether application workers are losing CPU share.

Fixes may involve cutting allocations, adjusting capacity, or bounding workload concurrency. Change GC flags only with supporting evidence and benchmarks.

## 14. Case Study: Application CPU Hotspot Triggering GC Downstream

A method allocates many temporary objects and burns CPU. Shortly after, GC counts and GC worker CPU rise.

Analysis:

- CPU samples pinpoint the hot application method.
- Allocation profile shows bytes/object types allocated.
- GC events show collection frequency and phases.
- Post-GC heap shows whether the live set grew.
- Request traces show which critical path hits the method.

Optimizing allocations can reduce both application CPU and GC CPU. However, not all allocations are harmful; object pooling can add complexity, contention, or retention. Measure before and after.

## 15. Case Study: High Process CPU Unexplained by Java Profiles

If process CPU is high while JFR Java execution samples are low:

- Native code may be burning CPU.
- Native stack portions may not be sampled/resolved.
- Agents/profilers or runtime service threads may consume CPU.
- You may be measuring the wrong process/container or time window.
- Another OS thread may be consuming CPU.
- The tool may filter out certain thread states or native execution.

Check native method samples if supported, `pidstat -t`, `top -H`, OS profilers, and symbols. Do not conclude the Java app is idle simply because one JFR view lacks native frames.

## 16. Common Misinterpretations

| Misconception | Correct understanding |
|---|---|
| Compilation duration equals compiler CPU | Duration is event span; CPU requires thread/OS measurement |
| GC pause duration equals GC CPU | Parallel workers can accumulate more CPU than pause duration |
| High process CPU means application code is hot | Compiler, GC, and native threads also consume CPU |
| Execution samples are invocation counts | Samples are statistical observations |
| CPU profiles explain request latency | Waits/queues/I/O may consume zero CPU |
| High GC CPU proves GC flags are wrong | Allocations, live set, quota, and workload may be the cause |
| High compiler thread CPU is always abnormal | Warm-up/recompilation can legitimately create activity |
| Stable heap means GC costs no CPU | Concurrent GC can still burn CPU |
| Thread name alone suffices for classification | Need thread identity, stacks, and event context |
| One profile covers the entire lifecycle | Startup, warm-up, and steady state differ |
| Summed thread CPU must be under wall time | CPU time accumulates across multiple cores |
| Virtual thread count equals native thread count | Virtual threads multiplex onto carrier threads |

## 17. CPU Attribution Report Structure

A report should cover:

### 17.1. Environment

- JDK vendor/version and VM.
- OS, architecture, container runtime.
- CPU quota/cpuset and memory limits.
- Collector and JVM flags.
- Application version and profiler/JFR settings.

### 17.2. Workload

- Request/transaction mix.
- Throughput and concurrency.
- Payload/dataset.
- Warm-up and steady-state windows.
- Background jobs.
- Deployment/incident timestamps.

### 17.3. Results by Group

- Process CPU and CPU throttling.
- Application thread CPU/sample share.
- Compiler thread CPU and compilation events.
- GC worker CPU/sample share and GC phase durations.
- Other JVM/native thread CPU.
- Allocation rate, post-GC heap, and Code Cache.
- Request latency p50/p95/p99 and throughput.

Keep CPU time, sample weights, and event durations in separate columns; never sum or directly compare values with different units.

### 17.4. Conclusions and Limitations

State:

- Which group consumed the most CPU in the measurement window.
- Supporting evidence from JFR, thread CPU, and OS.
- Which activities overlapped.
- Unexplained portions of CPU.
- Sample counts, recording duration, and event settings.
- Any native frames or virtual threads not fully attributed.
- Proposed change and verification metrics.

## 18. Pre-Conclusion Checklist

- Was process CPU measured alongside container quota?
- Were workload, throughput, and concurrency recorded?
- Were startup, warm-up, and steady state separated?
- Were application, compiler, GC, and other threads classified?
- Was compilation duration distinguished from compiler CPU?
- Was GC phase duration distinguished from total GC worker CPU?
- Were execution samples sufficient and aligned to the workload window?
- Did thread CPU-time handling cover unsupported flags and terminated threads?
- Was JFR event availability verified via metadata?
- Do GC logs and safepoint events share the same timeline?
- Was allocation rate correlated with GC activity?
- Were Code Cache and compilation behavior inspected?
- Were CPU throttling and OS/native CPU accounted for?
- Was virtual-thread/carrier attribution explained?
- Are baseline and multiple comparable runs available?
- Do conclusions keep CPU time, sample weight, and event duration separate?

## Key Takeaways

JVM CPU is consumed across application threads, JIT compiler threads, GC workers, and other runtime/native components. For accurate attribution, combine execution samples and thread CPU deltas with JFR compilation/GC/safepoint events, GC logs, workload metrics, and OS/container CPU. Compilation duration is not compiler CPU; GC phase duration is not total worker CPU; high process CPU does not automatically make business code the hotspot. JIT warm-up can temporarily raise compiler CPU, concurrent GC can burn CPU even with short pauses, and application allocation pressure can be the root driver of GC work. Separate CPU time, sample weight, and wall-clock duration; isolate startup, warm-up, and steady state; verify thread roles by identity and stack; record CPU quota/throttling and workload context. A strong conclusion identifies which group used CPU in the window, what evidence supports attribution, what remains unobserved, and what measurement will validate the next hypothesis.
