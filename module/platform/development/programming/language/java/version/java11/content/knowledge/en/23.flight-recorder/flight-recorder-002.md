# Flight Recorder: Distinguishing JFR, Heap Dump, Thread Dump, and Sampling Profiler (Java 11+)

> **Scope:** Diagnosing performance and incidents in JVM applications using **Java Flight Recorder (JFR)**, **heap dumps**, **thread dumps**, and **sampling profilers**. This lesson focuses on **which questions each tool answers**, how to collect evidence on Java 11+, operational costs, how to combine tools in production investigations, and what conclusions **cannot** be drawn from a single snapshot or statistical sample. The mechanisms described remain current on modern JDKs; when running commands, check the documentation and `jcmd <PID> help <command>` of the exact deployed JVM.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between a **timeline of events**, an **object graph snapshot**, a **thread state snapshot**, and **stack samples collected periodically or by event**.
2. Choose the right tool for high CPU, latency spikes, growing heap, `OutOfMemoryError`, deadlock, lock contention, thread leaks, allocation pressure, and slow I/O.
3. Distinguish a **JFR recording** (`.jfr`) from a **heap dump** (`.hprof`), a **thread dump** (typically text), and a **profile/flame graph** (`.html`, `.jfr`, or profiler-supported formats).
4. Understand that JFR **itself includes method sampling**, so "JFR" and "sampling profiler" are **overlapping dimensions**, not mutually exclusive tools.
5. Use `jcmd JFR.start`/`JFR.check`/`JFR.dump`/`JFR.stop`, `jfr summary`, and `jfr print` with appropriate time limits, size caps, access controls, and cleanup.
6. Use `jcmd Thread.print -l`, `GC.class_histogram`, and `GC.heap_dump` in the right situations; recognize pause costs, potential GC triggers, and sensitive data risks.
7. Read CPU and wall-clock samples properly; understand that a sampled hot path does not prove exact call counts or per-request latency.
8. Create a JFR custom event recording using the **Java 11 `jdk.jfr` API** and read it back with `jdk.jfr.consumer.RecordingFile`.
9. Capture a **thread snapshot** without `jcmd` using `ThreadMXBean` to demonstrate `BLOCKED`/lock owner state.
10. Establish a reproducible investigation workflow: form hypothesis → note timestamp/scope → collect proper evidence → analyze → apply fix → re-measure.
11. Protect JFR/heap dumps/thread dumps from data leaks; bound observability overhead in production.

## 2. Four Kinds of Evidence: Fundamentally Different

### 2.1. Java Flight Recorder (JFR)

JFR is an **event recording mechanism built into the JVM/JDK** that collects timestamped events and related attributes such as GC pauses, thread parks, monitor blocks, socket/file I/O, CPU load, exceptions, allocation sampling, or execution sampling depending on **recording configuration**. JFR can record over **a time span**, typically analyzed with **JDK Mission Control (JMC)** or the `jfr` tool.

JFR answers questions like: "What happened around the time p99 spiked? Where are threads waiting? How much time did GC take? Which stacks/methods frequently appeared while the JVM was working?"

JFR **is not a heap dump**: by default it does not store **every live object and all reference paths**. JFR **is not a complete instantaneous thread dump** either: events may be sampled or emitted only when conditions/thresholds are met.

### 2.2. Heap Dump

A heap dump is a **snapshot of heap memory as an object graph**, commonly in **HPROF** format: object instances, classes, fields, references, arrays, and the information needed to analyze objects retaining memory.

A heap dump answers questions like: "Which objects hold the most heap? Why is a large `Map` still reachable? Which reference chain keeps millions of instances alive and prevents GC from freeing them?"

A heap dump **does not provide the full timeline** of what created those objects; a post-incident snapshot does not tell you when each object was allocated or which thread created it.

### 2.3. Thread Dump

A thread dump is a **point-in-time snapshot of thread states**, including names/IDs, stack frames, states such as `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, and optionally lock owners / synchronizers.

A thread dump answers questions like: "Which thread is waiting on a monitor? Is there a deadlock cycle? Which stack are request workers stuck on? Are hundreds of threads waiting on the same lock?"

A thread dump **is not a timeline**, does not show live heap byte counts, and **is not an accurate CPU profile** merely because a thread is in the `RUNNABLE` state.

### 2.4. Sampling Profiler

A sampling profiler observes **running stacks or events** at sampling intervals/triggers and aggregates them into **flame graphs**, top methods, or call trees. Tools may measure **CPU**, **wall-clock**, **allocation**, **lock contention**, or hardware performance events depending on the implementation.

A sampling profiler answers questions like: "Which call paths account for the most CPU samples? What computations is the JVM burning CPU on? Which execution paths are most often on the stack during measurement?"

Because it is **sampling**, results have **statistical error** and depend on the observation window, sample frequency, event type, stack unwinding capability, and profiler bias. It is not an exact count of every method invocation.

## 3. Core Comparison Table

| Criterion | JFR | Heap Dump | Thread Dump | Sampling Profiler |
| --- | --- | --- | --- | --- |
| **Data nature** | **Events over time**, with metadata/stacks per event | **Object graph** at one point in time | **Thread states/stacks** at one point in time | Aggregated **stack samples** |
| **Common output format** | `.jfr` | `.hprof` | Text, or other formats per JDK/tool | Flame graph/call tree, `.html`, `.jfr`, collapsed stacks... |
| **Observation span** | Seconds to continuous bounded recording | Single capture | Single or multiple discrete captures | A session bounded by duration/sample count |
| **Best answers** | Correlating CPU/GC/lock/I/O/latency over time | Heap retention and GC roots | Blocked/deadlocked threads and current stacks | CPU/wall/alloc hot paths depending on mode |
| **Inspect every object reference** | Not as complete as a heap dump | **Yes**, if dump/analysis supports it | No | No |
| **See GC trends over time** | **Yes**, if appropriate events are recorded | Not directly | No | Only if the profiler has matching events |
| **See BLOCKED stacks right at capture** | May have related events/stacks, not guaranteed full current snapshot | No | **Yes** | Wall samples may observe them; CPU mode often misses sleeping/waiting threads |
| **Operational overhead** | Usually low with `default.jfc`, increases with settings | **High**, may pause/trigger GC and write very large files | Usually lower than heap dump, depends on thread count | Depends on profiler/mode/frequency/symbolization |
| **Sensitive data exposure** | Thread names, stacks, event payloads/paths; depends on config | **Very high:** objects can contain tokens/passwords/customer data | Stacks, thread names, lock metadata, may expose internal paths/names | Method names, stacks, native symbols, metadata |
| **Main blind spots** | Disabled events, threshold/sampling omissions | No allocation timeline | A brief snapshot does not show trends | Sample bias, cannot see the full object graph |

**Do not pick by tool name.** Start from the **symptom and investigation question**. Many incidents require combining two or more types of evidence rather than looking for one "strongest" tool.

## 4. Observability Cost: Low Does Not Mean Zero

JFR is designed for production monitoring. According to Oracle documentation, `default.jfc` generally has very low overhead, and standard continuous configurations can suit long-term operation. However:

- Overhead **is not a guaranteed fixed number**. It depends on event types, thresholds, stack trace frequency, allocation rate, event rate, hardware, and application load.
- `profile.jfc` enables more data for deep analysis; use it **time-bounded** under production-like load and consider CPU/disk overhead.
- Certain JFR events or **heap statistics/old object analysis** settings can cause significant GC/overhead. Do not assume every JFR feature is "equally lightweight."
- If JFR writes to a disk repository, cap capacity/retention, check file permissions, write throughput, and free filesystem space.
- A heap dump can cause a **stop-the-world pause** and require very large disk space. Modern JDK `jcmd GC.heap_dump` documentation notes **high impact**, and by default often triggers a full GC unless another option is used. Do not trigger heavy dumps during peak traffic without assessing the risk.
- A thread dump on a JVM with thousands of threads can take noticeable time and file size. Taking multiple consecutive dumps must have an interval and limit.
- A sampling profiler at very high frequency, with native stacks/`perf` events or allocation mode, can impact performance and require OS permissions. Seeing "no overhead" in dev **does not guarantee** the same in production.

## 5. What JFR Records and What It Does Not

A JFR recording contains **events**, such as:

- `jdk.CPULoad`: JVM/machine CPU load over time.
- `jdk.ThreadCPULoad`: per-thread CPU load statistics.
- `jdk.ExecutionSample` and enabled execution sampling events: stack samples for inferring hot methods.
- `jdk.GarbageCollection`, `jdk.GCPhasePause`: GC events and pauses.
- `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark`: monitor/park activity and wait durations (subject to threshold configuration).
- `jdk.SocketRead`/`jdk.SocketWrite`, `jdk.FileRead`/`jdk.FileWrite`: I/O operations (when available and enabled).
- Events for allocation sampling, object-count/heap statistics, thread lifecycle, or custom events depending on JDK/settings.

**An event name may exist in the schema while disabled or thresholded by default**, or may not appear if the workload did not trigger an occurrence meeting the condition. **Absence of an event in a file does not prove the phenomenon did not happen.**

### JFR Custom Events

Applications can create events via the `jdk.jfr.Event` API. This is useful for attaching **controlled business context** to the timeline (e.g., batch processing, ingest phase, operation latency). Never write raw HTTP payloads, user info, tokens, or secret keys into JFR events.

### `default.jfc` and `profile.jfc`

Two configurations shipped with the JDK typically reside in:

~~~text
<JAVA_HOME>/lib/jfr/default.jfc
<JAVA_HOME>/lib/jfr/profile.jfc
~~~

- `default.jfc`: starting point for **continuous recording** with a more conservative event/overhead balance.
- `profile.jfc`: more events and detail, used for **targeted investigation or time-bounded profiling**.
- Settings are separate from **recording duration and retention**. You can use the same profile settings with different durations or maxsize limits.
- If an important event is disabled or its threshold is too high, use a **custom configuration** based on a copy and test it. Do not edit the default files inside the JDK installation.
- Newer JDKs add extra configurations/management tools; if a project targets Java 11, use only features Java 11 supports or note version differences explicitly.

## 6. Using `jcmd` to Capture JFR from a Running JVM

`jcmd` is a diagnostic tool included with a **full JDK** that can send commands to a running JVM. It typically requires the same host or appropriate namespace, proper OS permissions, and a JVM allowing attach. In containers, consider the PID namespace and actual privileges.

### 6.1. Identify the Process

~~~bash
jcmd -l
~~~

This lists observable JVMs. **Do not** copy a PID from an example and run commands against production; verify the PID/service/container/user first. In some environments where attach is restricted, `jcmd -l` may not list the expected process.

### 6.2. Start a Bounded JFR Recording

~~~bash
jcmd <PID> JFR.start name=IncidentA settings=default maxage=20m maxsize=128m
~~~

**Example command, not run on production.** `<PID>` must be replaced with the real PID; `maxage/maxsize` are retention limits for a disk-repository recording per the target JDK's options. Run `jcmd <PID> help JFR.start` to verify the syntax and capabilities of the build in use.

Then:

~~~bash
jcmd <PID> JFR.check
~~~

### 6.3. Dump a Snapshot Without Waiting for the JVM to Stop

~~~bash
jcmd <PID> JFR.dump name=IncidentA filename=/secure/incident-a.jfr
~~~

`JFR.dump` exports recorded data from a recording to a file. **Do not assume it is the same as `JFR.stop`.** To stop the recording altogether, there is a separate command:

~~~bash
jcmd <PID> JFR.stop name=IncidentA
~~~

Notes:

- Choose an existing path with enough free space and **write permission for the target JVM**; the file may be created by the target process, not just the `jcmd` shell.
- Multiple recordings can run concurrently, so assign a specific `name` and verify with `JFR.check`.
- For short recordings, you can specify `duration=...` and `filename=...` directly in `JFR.start` instead of a manual sequence of commands.
- Do not leave a `profile` recording running indefinitely if workload overhead is high or disk limits could be hit.
- Review handling policies for files containing sensitive data before copying them to another machine.

### 6.4. Inspect the File via CLI

~~~bash
jfr summary /secure/incident-a.jfr
jfr print --events jdk.CPULoad /secure/incident-a.jfr
jfr print --events jdk.ExecutionSample /secure/incident-a.jfr
~~~

`jfr summary` shows event type statistics; `jfr print` prints events/fields, which can produce huge output. For large files, filter by event/time window or use **JDK Mission Control** for timeline/hot-thread/GC/lock charts. Do not share raw output publicly.

**Important:** `default.jfc` may collect fewer execution samples than `profile.jfc`. Therefore, a short recording with few `jdk.ExecutionSample` events is not enough to conclude "the application is not using CPU."

## 7. JDK Mission Control: Visualizing JFR

JFR is the **recording engine/API**, whereas **JDK Mission Control (JMC)** is a separate GUI analysis/monitoring suite; **it is not included by default in every JDK installation**.

In JMC, investigators typically start with:

1. **Overview / automated analysis**: time span and notable warnings.
2. **Threads**: thread activity, monitor waits, parks, locks, thread changes.
3. **Code / method profiling**: execution samples, hot methods/call tree, stack traces.
4. **Memory**: allocation pressure, GC events, heap usage trends; check which events exist before inferring.
5. **I/O**: socket/file operations and latencies if events were enabled.
6. **Event browser**: find exact event names/thresholds/payloads to verify hypotheses.
7. **Time range filtering**: isolate the incident window and compare before–during–after.

Do not look at a flame graph and ignore the timeline. A hot method appearing heavily across the whole recording **is not necessarily** the cause of a 3-second spike you are investigating. Select the incident window and compare against a baseline.

## 8. Complete Java 11 Example: Creating and Reading a JFR Recording

This example **needs no server, attach, JMC, or Internet**. It:

- Uses `jdk.jfr.Recording` with the `profile` configuration.
- Registers custom event `lesson.WorkUnit`.
- Records exactly **three events** with indices 1, 2, 3.
- Dumps to a temporary `.jfr` file and reads it back using `RecordingFile`.
- Counts only the created event type, then deletes the temporary file.

Create **`JfrRecordingDemo.java`**:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.Configuration;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

import java.nio.file.Files;
import java.nio.file.Path;

public class JfrRecordingDemo {

    @Name("lesson.WorkUnit")
    @Label("Work unit")
    static class WorkUnit extends Event {
        @Label("Index")
        int index;
    }

    public static void main(String[] args) throws Exception {
        Path output = Files.createTempFile(
                "jfr-lesson-", ".jfr");
        long matched = 0;

        try {
            try (Recording recording = new Recording(
                    Configuration.getConfiguration("profile"))) {

                recording.setName("lesson");
                recording.enable(WorkUnit.class);
                recording.start();

                for (int i = 1; i <= 3; i++) {
                    WorkUnit event = new WorkUnit();
                    event.index = i;
                    event.commit();
                }

                recording.stop();
                recording.dump(output);
            }

            try (RecordingFile reader = new RecordingFile(output)) {
                while (reader.hasMoreEvents()) {
                    RecordedEvent event = reader.readEvent();

                    if ("lesson.WorkUnit".equals(
                            event.getEventType().getName())) {
                        matched++;
                    }
                }
            }

            System.out.println(
                    "jfr.file.created="
                            + Files.isRegularFile(output));
            System.out.println(
                    "jfr.customEvents=" + matched);
        } finally {
            Files.deleteIfExists(output);
        }
    }
}
~~~

Compile with Java 11 APIs, run on a JDK with the `jdk.jfr` module:

~~~bash
javac --release 11 JfrRecordingDemo.java
java JfrRecordingDemo
~~~

**Stdout verified by actual execution:**

~~~text
jfr.file.created=true
jfr.customEvents=3
~~~

### What the Example Proves

- A real JFR recording is created in-process.
- A `.jfr` file can be saved and events read via `jdk.jfr.consumer`.
- Custom events can be counted by **event type name**.
- No need to fake a record format with JSON or manual logging.
- No need to predict the total number of JVM events, since they depend on JDK/settings/workload; assert only the stable **three custom events**.
- The temporary file is deleted afterward, leaving no artifacts that could contain internal events on the filesystem.
- The demo uses `profile` to illustrate the API; in production continuous recordings, `default` with resource limits is usually preferred.

**Do not conclude** that the demo tested `jcmd` attach from an external process or measured overhead under production load. Those require testing in the target environment.

## 9. Heap Dump: Reading the Object Graph, Not a Profile Over Time

A **heap dump** lets you see:

- Object types, instance counts, and sizes in the snapshot.
- References between objects.
- GC roots and the retention paths keeping objects reachable.
- **Retained size**: the amount of memory that would be freed if an object or group of objects were no longer kept alive through the reference graph, according to the analyzer's model.
- **Dominator tree**: which object or group of objects retains the bulk of the heap.
- Large collections/maps/caches or classloaders holding unexpected references.

### 9.1. Capturing a Heap Dump Safely

~~~bash
jcmd <PID> GC.heap_dump filename=/secure/heap-incident.hprof
~~~

This is an **illustrative command**, not run in production. On JDK 11, the Oracle Troubleshooting Guide documents `GC.heap_dump` via `jcmd`; some JDKs accept a positional filename, so verify with `jcmd <PID> help GC.heap_dump`. The goal is to produce an **HPROF snapshot**, not just print a histogram.

**Operational warnings:**

- This command has **high impact**; depending on implementation/version, it may trigger a full GC before dumping. That alters heap state and causes a pause.
- The file can be comparable to a large heap size; prepare disk quota, free space, path, and permissions. Containers can be affected by I/O, memory, and disk limits.
- HPROF files can contain **secrets, tokens, passwords, PII, session data, and customer data** inside object fields/strings/arrays. Treat them as highly sensitive data with encryption, access control, and retention limits.
- Do not trigger repeated dumps while a JVM is near `OutOfMemoryError` or during peak traffic without assessing risks.
- A dump generally describes heap state **at capture time** and does not fully cover native memory, thread stacks, or all off-heap allocations.

### 9.2. Class Histogram Is Lighter Than a Dump, Still Not Free

~~~bash
jcmd <PID> GC.class_histogram
~~~

A histogram aggregates **object counts and sizes by class**. It is a better initial step when you only need to know which classes are growing, but:

- It does not show full object references or the dominator tree.
- It does not prove an object/class is leaking; high counts may be normal for the workload.
- It can still incur significant cost and affect GC/heap depending on options/JDK.
- If you want to see all objects including unreachable ones, read the `-all` contract on your exact JDK; do not overuse the flag just to get "more data."

### 9.3. Analyzing a Heap Dump Methodically

Use an appropriate HPROF analyzer such as **Eclipse Memory Analyzer (MAT)** or equivalent:

1. Open the safely collected heap dump.
2. Check **heap size**, class histogram, and abnormal instance counts.
3. Use the **Dominator Tree** to find groups retaining heap.
4. For suspect objects, inspect **Path to GC Roots** to see what holds references.
5. Cross-reference code: static caches, maps without eviction, unsubscribed listeners, `ThreadLocal`, classloaders, queues, sessions, buffers.
6. Distinguish **shallow size** from **retained size**: a small `HashMap` object can still retain gigabytes of entries if it dominates the graph's lifecycle.
7. Compare multiple snapshots/metrics over time under equivalent load; a single snapshot does not prove a **leak**.
8. Fix ownership/cleanup/retention policies and re-measure post-GC heap under equivalent conditions.

**Do not automatically assume the "largest object" is a leak.** A large, well-bounded cache can be intentional by design. The decisive question is **why objects remain reachable and whether that matches their intended lifecycle**.

### 9.4. `HeapDumpOnOutOfMemoryError`

You can configure the JVM to assist OutOfMemory investigations:

~~~bash
java -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/secure/dumps -jar app.jar
~~~

**Illustrative command**, no real app run in this lesson. Check storage policies, disk space, read permissions, alerting, and cleanup. Dumping on OOME is not guaranteed to always succeed (disk may be full, write permissions missing, or resources exhausted), so pair it with monitoring, metrics, and recovery mechanisms.

## 10. Thread Dump: Snapshot of Stacks, States, and Locks

Collect using `jcmd`:

~~~bash
jcmd <PID> Thread.print -l
~~~

Pass `-l` to request `java.util.concurrent` locks/synchronizers information as supported by the JVM. During an incident, redirect output to a file protected with proper OS permissions.

### 10.1. Meaning of `Thread.State`

| State | Correct Interpretation | What Not to Infer |
| --- | --- | --- |
| `NEW` | Thread has not started yet | No other activity |
| `RUNNABLE` | May be executing or inside native/I/O calls depending on platform | **Does not** mean 100% CPU consumption |
| `BLOCKED` | Waiting to acquire an **object monitor** (e.g., `synchronized`) | Does not represent all lock types or I/O waits |
| `WAITING` | Waiting indefinitely via `wait`/`join`/`park`... | Not automatically a deadlock |
| `TIMED_WAITING` | Waiting with a timeout/sleep/parkNanos | Does not prove a system failure |
| `TERMINATED` | Thread has finished | May not appear in every dump as the thread may be gone |

**Specifically:** `ReentrantLock` can use `LockSupport.park`, so a thread waiting on it **is not necessarily in the `BLOCKED` state**. Read the stack and synchronizer/lock owner information; do not conclude solely from the word `WAITING`.

### 10.2. Deadlock, Contention, and Thread Leaks

- **Deadlock:** a circular wait on resources or monitors/synchronizers with zero progress possible. Some dumps/tools detect deadlocks; verify the actual wait cycle.
- **Contention:** multiple threads waiting on a lock while still making progress. Stack and owner snapshots help locate bottlenecks; JFR `JavaMonitorEnter` or a lock profiler reveals **duration/frequency**.
- **Thread leak:** thread or worker count rising steadily without dropping; one dump may hint at it, but **trend metrics or multiple dumps** prove the trend.
- **Slow requests:** if many request threads share stacks waiting on an HTTP client/database/lock, that is a clue, though you should cross-check duration/trace metrics and JFR I/O events.
- **CPU hot loop:** a single dump may or may not catch the hot stack; use execution sampling / a CPU profiler over a window for statistical evidence.

### 10.3. Multiple Thread Dumps Spaced Over Time

When an incident looks like a "hang":

~~~bash
jcmd <PID> Thread.print -l > thread-1.txt
# Wait a deliberate measurement interval, e.g., 5 seconds.
jcmd <PID> Thread.print -l > thread-2.txt
# If needed, take a third snapshot.
~~~

This is an **illustrative workflow**, not an automated production capture script. Compare:

- Are the same threads stuck in the same frame/lock owner?
- Does the lock owner change and make progress?
- Is the thread count growing?
- Are threads consistently sitting at a particular operation?
- Did dump capture coincide with the latency peak or happen too late?

Do not automatically claim "same stack in two dumps = deadlock." A consumer thread may legitimately be waiting for work or sleeping in the same method.

## 11. Java 11 Example: Capturing a Thread Snapshot Without Attach

This demo aims to illustrate **a single point-in-time stack snapshot**. The program creates two threads:

- `demo-lock-holder` holds a monitor;
- `demo-lock-blocked` tries to acquire the same monitor and becomes `BLOCKED`.

Main uses `ThreadMXBean` to read the state and lock owner name, then releases the monitor. No `jcmd` or second JVM process is needed.

Create **`ThreadSnapshotDemo.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class ThreadSnapshotDemo {
    private static final Object LOCK = new Object();

    public static void main(String[] args) throws Exception {
        CountDownLatch holding = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        Thread owner = new Thread(() -> {
            synchronized (LOCK) {
                holding.countDown();

                try {
                    release.await();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "demo-lock-holder");

        Thread blocked = new Thread(() -> {
            synchronized (LOCK) {
                // The lock was acquired after the snapshot.
            }
        }, "demo-lock-blocked");

        owner.start();
        holding.await();
        blocked.start();

        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(5);

        while (blocked.getState() != Thread.State.BLOCKED
                && System.nanoTime() < deadline) {
            Thread.yield();
        }

        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        ThreadInfo info =
                bean.getThreadInfo(blocked.getId(), 8);

        if (info == null
                || info.getThreadState() != Thread.State.BLOCKED) {
            throw new AssertionError(
                    "Expected a blocked thread");
        }

        System.out.println(
                "thread.state=" + info.getThreadState());
        System.out.println(
                "thread.lockOwner=" + info.getLockOwnerName());
        System.out.println(
                "thread.stackPresent="
                        + (info.getStackTrace().length > 0));

        release.countDown();
        owner.join();
        blocked.join();
    }
}
~~~

Compile/run:

~~~bash
javac --release 11 ThreadSnapshotDemo.java
java ThreadSnapshotDemo
~~~

**Stdout verified by execution on JDK:**

~~~text
thread.state=BLOCKED
thread.lockOwner=demo-lock-holder
thread.stackPresent=true
~~~

### Takeaways from the Example

- `CountDownLatch` ensures the owner holds the monitor before the blocked thread starts; main then waits for the `BLOCKED` state with a bounded deadline.
- `ThreadMXBean.getThreadInfo(threadId, maxDepth)` takes a **snapshot** at the moment of the call; the `8` argument limits stack depth.
- `ThreadInfo.getLockOwnerName()` reports which thread holds the monitor the blocked thread is waiting on; in this fixture, `demo-lock-holder`.
- This is **not a deadlock**: main lets the owner exit by calling `release.countDown()`, so the blocked thread eventually proceeds.
- The example deliberately creates contention, showing why **`BLOCKED` does not mean deadlock**.
- The example does not write a thread dump file and does not test `jcmd` attach. For production JVMs, `jcmd Thread.print` gives a broader external snapshot when attach permissions allow.
- In real systems, thread IDs, frame counts, lock owners, and timing vary; do not assert fixed names/stacks outside a controlled fixture.

## 12. Sampling Profiler: CPU, Wall-Clock, and Allocation Are Three Different Goals

### 12.1. CPU-Time Sampling

A CPU sampler takes samples when a thread is consuming **CPU time** (depending on mode/profiler/OS). Results favor call paths actually executing heavy computation.

Read a hot path in the right direction:

~~~text
http-worker
  -> Service.calculate
      -> Codec.parse
          -> Parser.match          [many CPU samples]
~~~

If most samples fall in `Parser.match`, it is a CPU optimization candidate within the **measurement window**. However:

- 40% of samples **does not necessarily** equal 40% of a single request's latency.
- Small sample counts have high statistical error.
- A CPU sampler usually **cannot directly explain** why a request waited 2 seconds on a socket/database while consuming only 5 ms of CPU.
- Native/kernel frames may require additional symbol/debug information and OS privileges.

### 12.2. Wall-Clock Sampling

Wall-clock mode samples stacks by **elapsed real time**, capturing threads that are sleeping, parked, or waiting on I/O depending on the profiler and filters.

Suitable for high latency with low CPU. However:

- A thread legitimately waiting on a queue may produce many samples without **being a bottleneck**.
- To conclude "requests are slow because of DB," combine tracing/metrics, stack samples, and I/O timings—do not rely solely on seeing `SocketInputStream.read`.
- Know whether the profiler samples **all threads** or only request workers; otherwise proportions will be skewed.

### 12.3. Allocation Sampling

An allocation profiler samples where objects are created. It answers "Why is GC happening too often or throughput suffering due to object creation?"

However:

- **Allocation rate** differs from **retained heap**. Code can create many short-lived objects without leaking.
- An object allocated at hotspot A but kept alive by cache B requires a **heap dump/GC roots** to find the retention cause.
- Allocation sampling is not an exhaustive inventory of every object in the heap.
- Some modes support "live object sampling," whose methodology, overhead, and semantics vary by profiler. Do not equate it with a full HPROF graph.

### 12.4. The `async-profiler` Tool

**async-profiler** is a sampling profiler independent of the JDK's built-in JFR engine, supporting modes like CPU, allocations, locks, and certain OS/platform counters.

Example per project documentation (**requires matching version and OS permissions**):

~~~bash
asprof -e cpu -d 30 -f cpu.html <PID>
~~~

This illustrative command uses `asprof` syntax; **it is not an executable bundled with JDK 11**. Some modes require HotSpot, Linux `perf_events`, or appropriate container/host privileges; OS support varies by release. Do not force one profiler command across every JVM/vendor/platform.

Some profilers can **write output in `.jfr` format** for analysis in JMC. **The same output format does not mean the same engine or sampling semantics.** Check metadata and event types to tell whether data came from JVM JFR or an external sampling profiler.

### 12.5. A Sampling Profiler Is Not an Instrumentation Profiler

- **Sampling:** observes a subset of activity with lower overhead than instrumenting every call, trading exactness for **statistical estimation**.
- **Instrumentation/tracing:** inserts hooks into methods or requests to measure specific events/latencies (by design), increasing overhead and data volume.
- **JFR:** includes both JVM-instrumented events and **execution samples**; hence it does not fall exclusively under either label.

## 13. Reading Flame Graphs Correctly

In typical flame graphs:

- **Frame width** reflects the proportion of samples/metric aggregated into that stack, **not chronological position**.
- **Vertical axis** represents call stack depth, usually caller at the bottom / callee at the top.
- **Blocks with the same name** in multiple places may be the same method invoked from different call paths.
- **Colors** are usually for visual distinction, not "red = bad" by default, unless the tool/legend defines it that way.
- **Many samples in a method** must be evaluated against volume/throughput before optimizing; sometimes a method uses significant CPU because it is doing essential work.
- CPU flame graphs and wall flame graphs **cannot be directly compared with the same meaning**. One reflects CPU time, the other elapsed/wait time.
- If JIT inlining, native frames, GC threads, or compiler code are present, understand how the profiler maps frames before concluding which exact Java method consumed the time.

### An Example Investigation

~~~text
CPU usage: 90%
    |
    v
CPU profiling -> 60% sampled stacks through JSON serializer
    |
    v
Compare against baseline / equivalent load
    |
    v
Check JSON allocations with JFR allocation events
    |
    v
Optimize serialization / bounded cache
    |
    v
Re-measure CPU, GC, throughput, p95/p99
~~~

This is a **hypothetical workflow**, not a specific benchmark result. Do not optimize based on a short sample flame graph without verifying the workload.

## 14. Choosing Tools by Symptom: Quick Decision Table

| Symptom | Start With | Expand If Needed | Avoid Confusing |
| --- | --- | --- | --- |
| **Sustained 95% CPU** | Time-bounded JFR `profile` or CPU sampling profiler | OS process CPU, thread CPU samples, JIT/native stacks | A single thread dump does not measure % CPU |
| **p99 latency up, low CPU** | JFR I/O/park/lock timeline, request tracing | Wall-clock profiling + a few thread dumps | CPU profile may miss I/O waits |
| **Post-GC heap growing over hours** | Heap usage metrics, JFR GC/allocation trends | Histogram, then heap dump if roots needed | Allocation hotspots differ from retention |
| **`OutOfMemoryError: Java heap space`** | Heap metrics, heap dump per policy | MAT retained size/path to GC roots | JFR by default lacks the full object graph |
| **Long Full GC/pauses** | JFR GC events, GC logs | Heap histogram/dump if large live set suspected | Dump may trigger an extra GC |
| **Many request threads BLOCKED** | Thread dump `-l` | JFR monitor contention / lock profiling | `WAITING` is not automatically deadlock |
| **Suspected deadlock** | Thread dumps/deadlock detector | JFR lock events, check acquisition order | One snapshot lacking a cycle does not rule it out |
| **Thread count rising without dropping** | Thread count metrics, multiple thread dumps | JFR thread lifecycle events | High thread count alone does not prove a leak |
| **Frequent object creation/GC** | JFR allocation samples/allocation profiler | Histogram, heap dump if objects remain retained | Not all high allocation is a leak |
| **Native memory rising, heap stable** | Process RSS, Native Memory Tracking if configured | Native allocation profiler/OS tools | Heap dump does not cover all native memory |
| **Per-request slow I/O** | Tracing + JFR socket/file events | Wall-clock samples, downstream metrics | Low CPU does not mean fast requests |
| **Intermittent stalls lasting seconds** | JFR bounded continuous recording | Alert-triggered dumps, trace correlation | Capturing a dump after the incident may be too late |

### Ask the Right Question Before Collecting

- "Which object is holding memory?" → **heap dump**.
- "What are threads doing at a single moment?" → **thread dump**.
- "From 10:00 to 10:05, how did GC/locks/I/O/CPU change?" → **JFR**.
- "Which hot methods frequently appear while CPU is high?" → **CPU sampling profiler or JFR execution samples**.
- "Why did a request take 3 seconds with near-zero CPU?" → **JFR latency events + tracing + wall profiling**.
- "Where are objects allocated, and at what rate?" → **allocation sampler/JFR allocation events**.
- "Why are objects still not garbage collected?" → **heap dump + retained graph/GC roots**.

## 15. High CPU Investigation Workflow: JFR and Sampling Profiler

**Scenario:** a server reports CPU rising from 40% to 90% for 5 minutes while throughput stays roughly flat.

1. **Confirm scope:** host CPU or JVM CPU? Are other processes competing for CPU? Check metrics over the same time window.
2. **Collect timeline:** a time-bounded JFR `profile` recording covering the incident window. If a default continuous recording is running, dump the latest first.
3. **Read CPU samples:** find methods/call paths with high sample counts. Check top threads and native frames if relevant.
4. **If deeper detail is needed:** run `async-profiler` CPU mode for an approved window, with an interval giving enough samples without excessive load.
5. **Correlate GC:** if `GCPhasePause` or allocation rises, CPU may be heavily spent on GC rather than business logic alone.
6. **Form a concrete hypothesis:** e.g., a parser running a repeated loop due to cache misses; confirm with additional metrics/logs.
7. **Fix and re-measure:** CPU, throughput, p95/p99, heap allocation rate, and GC pauses under equivalent workload.

Do not conclude "60% of CPU is in method X" from **one** stack trace or from a thread shown as `RUNNABLE` in a dump.

## 16. Growing Heap Investigation Workflow: JFR → Histogram → Heap Dump

**Scenario:** post-GC heap climbs steadily over many hours while traffic stays flat.

1. **Track baseline:** post-GC/old-gen heap used, GC frequency, allocation rate, and request volume. Distinguish cache warm-up from a leak.
2. **JFR recording:** use GC and allocation events over a long enough window to observe trends and identify classes/methods creating many objects.
3. **Histogram:** under safe conditions, take a class histogram to inspect growing types. If needed, compare histograms at two equivalent points in time.
4. **Heap dump:** only when **object graph/GC roots** are needed to find what holds references, and disk space/permissions/maintenance window allow.
5. **MAT/dominator tree:** inspect dominators/retained sizes and paths to GC roots, distinguishing strong/soft/weak references if the analyzer provides them.
6. **Inspect code:** caches without eviction, un-cleared `ThreadLocal`, listeners, queues, sessions, classloader lifetimes, buffer references.
7. **Apply fix:** remove invalid retention or add bounded eviction policies; do not merely increase `-Xmx` to mask symptoms.
8. **Regression:** run equivalent load tests and confirm post-GC heap stabilizes without latency regression.

### Example: "High Allocation Without a Leak"

A JSON serializer creates many temporary strings while serving 10,000 requests/s. JFR/allocation profiler shows a high allocation rate; GC frequency increases too. However, **post-GC heap stays stable** and a heap dump shows no abnormal retained graph. This may be an **allocation pressure** issue, **not a memory leak**.

### Example: "High Retention Without Being a Hot Allocator"

A global cache loads large records infrequently but retains them for the process lifetime. Recent allocation sampling may show few allocations in the cache, while a heap dump reveals a **large retained size** and paths to GC roots through a static map. Here a heap dump answers the question better.

## 17. High Latency with Low CPU Investigation Workflow

**Scenario:** HTTP p99 jumps from 200 ms → 4 s while JVM CPU is only 20%.

1. Check request metrics, error rates, downstream latency, and pool saturation.
2. Inspect the JFR timeline around the incident: `ThreadPark`, `JavaMonitorEnter`, socket/file read/write events, and GC pauses (if enabled).
3. Capture 2–3 thread dumps at meaningful moments; hundreds of dumps are rarely necessary.
4. Compare request worker stacks: locks, DB pools, socket reads, queues, semaphores, sleeps, or GC safepoints?
5. Use a wall-clock profiler when you need frequencies of waiting stacks; CPU profiling typically misses waiting threads.
6. Check external services with tracing and network metrics; a `read()` stack alone does not prove which side is slow.
7. Fix timeouts/pools/backpressure/lock granularity or upstream issues; re-measure p99 and throughput.

**Trap:** seeing hundreds of threads in `WAITING` and calling it a deadlock. Healthy worker threads legitimately waiting on a queue can remain in `WAITING` throughout normal JVM operation. Check lock ownership, progress, pool metrics, and explicit wait cycles.

## 18. A Bounded Diagnostic Command Menu (Reference)

The examples below target **HotSpot-based JDKs** with `jcmd`/`jfr` and valid attach permissions. Replace `<PID>` with a verified PID. **Do not** paste these commands directly into production without approval and cost assessment.

### Check Processes and Supported Commands

~~~bash
jcmd -l
jcmd <PID> help
jcmd <PID> help JFR.start
jcmd <PID> help Thread.print
jcmd <PID> help GC.heap_dump
~~~

### Short High-Detail Recording for Diagnosis

~~~bash
jcmd <PID> JFR.start name=Diag271 settings=profile duration=60s filename=/secure/diag271.jfr
~~~

When specifying `duration` and `filename`, once the recording ends at the deadline, the file is written as configured; ensure the JVM remains running/healthy and the path is writable. **This is a documentation command example, not output verified against a live JVM here.**

### Continuous Bounded Recording and Incident Snapshot

~~~bash
jcmd <PID> JFR.start name=IncidentRing settings=default maxage=30m maxsize=128m
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=IncidentRing filename=/secure/snapshot.jfr
jfr summary /secure/snapshot.jfr
jcmd <PID> JFR.stop name=IncidentRing
~~~

### Thread Snapshot

~~~bash
jcmd <PID> Thread.print -l > /secure/threads.txt
~~~

### Histogram First, Heap Dump Only After Deliberation

~~~bash
jcmd <PID> GC.class_histogram > /secure/class-histogram.txt
jcmd <PID> GC.heap_dump filename=/secure/heap.hprof
~~~

### External CPU Sampling Profiler (If Installed)

~~~bash
asprof -e cpu -d 30 -f /secure/cpu.html <PID>
~~~

**Do not treat this as a single batch script to run all at once.** It is a **menu of operations**: choose only what is needed, tuning duration, file size, permissions, and traffic window. Run a heap dump only when the object graph is genuinely required. `asprof` is not part of the JDK; check the documentation for the installed tool version.

### What Permissions Are Required?

- `jcmd` generally requires the same user/namespace and an attach-enabled JVM; containers may restrict this via security settings.
- The JFR file path is resolved by the target JVM; create the directory and set permissions beforehand.
- CPU profiling with native/OS events may need extra privileges; do not weaken production permissions merely for profiler convenience.
- If attach does not work, do not disable security policies yourself. Use approved JFR startup options or a suitable test environment.
- Record **timestamp, timezone, PID, JDK build, container/pod ID, CPU/memory limits, and application version** so analysis results have context.

## 19. Distinguishing Overhead Types and Risks

| Tool | Main Risk | Mitigation |
| --- | --- | --- |
| JFR default bounded | Event/buffer/disk overhead | Bound size/time, select useful events, measure impact |
| JFR profile | More stacks/events/low thresholds, potentially higher overhead | Run time-bounded, test beforehand, avoid unnecessary heavy events |
| Heap dump | JVM pause, full GC, huge I/O/disk usage, secrets | Maintenance window when possible, space/quota, access control, retention |
| Thread dump | Snapshots many threads, brief latency impact | Capture purposefully, infrequently, protect files |
| CPU sampling profiler | Sampling overhead, native permissions/symbols | Appropriate interval, short profile, allowlisted target |
| Wall profiler | Many threads/waits produce high data volume | Filter threads and scope, choose interval |
| Allocation profiler | Records many allocation-related events | Sampling/rate limits, compare by workload |
| Continuous full-method tracing | Can be very expensive on CPU/disk | Do not enable on all methods by default; use selective instrumentation |

In cloud/containers, a heap dump can **fill ephemeral storage** and trigger pod eviction; an overly long JFR recording poses a similar risk. Do not overlook filesystem limits, cgroup/CPU quotas, and GC impact on latency.

## 20. Evidence Security: JFR and Dumps Are Sensitive Data

**Heap dumps** carry the highest risk because the object graph can directly contain:

- Passwords/tokens/API keys, session cookies, Authorization headers;
- Emails/phone numbers/PII or customer data records;
- Request/response payloads, caches, and connection configurations;
- Cryptographic keys as bytes residing in the heap, even when sourced from a secret store.

**JFR/thread dumps/profiles** can expose method/class/package names, endpoints/paths, thread names, and application metadata; custom events may also hold specific data.

Minimum safeguards:

1. Collect only with **purpose, authorization, and retention limits**.
2. Write files to a **restricted-access directory**, never inside a web static directory or uncontrolled shared temp space.
3. Encrypt and enforce access control when transferring files to an analysis machine.
4. Never upload raw files to public issue trackers or chats.
5. Never enable custom JFR events containing raw payloads, tokens, or PII.
6. Set appropriate retention/cleanup. Delete files per policy after analysis.
7. Keep an audit trail: who ran it, in which environment, when, and why.
8. For SaaS/multi-tenant systems, consider redaction/approval per organizational data policies.

## 21. Wrong Inferences to Avoid

| Wrong Claim | Why It Is Wrong | Correct Reading |
| --- | --- | --- |
| "JFR is a lightweight heap dump." | JFR is an event stream | Use a heap dump for the object graph |
| "JFR has stack samples, so no other profiler is needed." | JFR execution sampling has its own goals/granularity | Choose an appropriate profiler if CPU/native/wall detail is required |
| "No event seen = no issue." | Event may be disabled or below threshold | Check recording settings and duration |
| "`default.jfc` is always <1% overhead everywhere." | Overhead depends on workload/settings | Measure actual impact, cap events/duration |
| "`profile.jfc` is fine to leave on indefinitely in production." | Can be heavier than default | Run with time limits and approval |
| "Heap dump shows which method allocated every object." | Snapshot holds current object graph, not full allocation history | Use allocation events/profiler |
| "Largest object is a memory leak." | May be a valid cache/lifecycle | Check retained path, growth across GCs, and business context |
| "High allocation rate = leak." | Objects may die quickly | Monitor retained heap/GC |
| "One thread dump proves deadlock." | A `WAITING` state can be normal | Confirm wait cycle/owners across multiple captures |
| "`RUNNABLE` means burning CPU." | `RUNNABLE` can include native/I/O and scheduling | Use CPU samples/thread CPU metrics |
| "`BLOCKED` means high CPU." | `BLOCKED` is waiting for a monitor | Check lock owner/contention |
| "Thread dump is a CPU profiler." | Just a stack snapshot, not statistically representative | Use sampling over a time window |
| "CPU profiler proves requests are slow due to network." | CPU samples can miss wait time | Use JFR I/O, wall-clock, and tracing |
| "50% samples means 50% of every request's time." | Sample % does not equal per-request latency | Check metrics/profile window |
| "Wall-clock hot frame is a CPU bug." | Could be normal queue waiting/sleep | Classify running vs waiting |
| "JFR heap statistics have zero overhead." | Some heap statistics have notable GC/impact | Enable selectively and time-bounded |
| "`GC.heap_dump` is lightweight and safe anytime." | High impact, large file, may force full GC | Plan capacity and incident policy |
| "Thread dumps aren't sensitive because they're just text." | Can contain code details/paths/names | Protect the files |
| "`.jfr` means it was only created by JDK JFR." | Other profilers can output JFR-compatible data | Check provenance/event metadata |
| "PID is the same on host and container." | PID namespaces can differ | Verify the exact target JVM |
| "Having `jcmd` means it can attach to any JVM." | Attach/permissions/security have restrictions | Check policies and runtime version |

## 22. Knowledge and Tool Verification Matrix

| Test Scenario | How to Check | PASS Condition |
| --- | --- | --- |
| JFR custom event | Run `JfrRecordingDemo` | File created; reads back exactly **3** `lesson.WorkUnit` |
| JFR command availability | `jcmd <PID> help JFR.start` | Target JVM supports command and attach is permitted |
| Bounded JFR recording | `JFR.start/JFR.check/JFR.dump` | Valid snapshot containing required metadata/events |
| Empty JFR method samples | Inspect event settings/time window | Do not conclude workload uses no CPU |
| Thread monitor contention | `ThreadSnapshotDemo` | `BLOCKED`, lock owner matches fixture |
| Production thread dump | `Thread.print -l` | Contains target threads/frames at the right moment |
| Deadlock test | Controlled wait-cycle test, analysis tool | Verifies lock ownership cycle, not merely `WAITING` |
| Allocation pressure | JFR allocation events/profiler, GC metrics | Allocation hotspot/trend is visible |
| Heap retention | HPROF + MAT | Suspect dominators/GC roots can be traced |
| Full heap dump impact | Staging benchmark | Estimates pause, I/O, and disk before production |
| CPU hot loop | CPU sampling over sufficient duration | Hot path shows statistically repeatable samples |
| I/O wait | Tracing, JFR I/O, wall profile | Latency correlates with downstream/wait stacks |
| File access permissions | Permission/audit/retention test | Artifacts are not exposed to unauthorized users |
| JDK update | Re-run diagnostic smoke tests | Target commands/formats/events still work |

### Notes on Reproducibility

- **Both Java demos** in Sections 8 and 11 were compiled with `javac --release 11` and executed for real.
- **`jcmd` examples attaching to another JVM and `asprof`** are presented per documentation and must be tested on an appropriate production-like JVM/OS. They are not part of the stdout verified inside the two Java demos.
- Do not assert the full contents of a JFR recording because JVM event counts vary by JDK/provider/OS. Assert only fixture custom events.
- Do not use `Thread.sleep(1000)` and assume a thread is definitely `BLOCKED`. The demo uses `CountDownLatch` and polls state with a deadline.
- In production measurements, record the full time span, JDK build, JFR/profiler settings, sample counts, and related metrics.

## 23. Production Investigation Checklist

- [ ] Identified the **question** to answer before choosing a tool.
- [ ] Captured metrics/timestamp/timezone/host/container/PID and application version.
- [ ] For high CPU: selected JFR execution samples or a CPU sampling profiler as needed.
- [ ] For low-CPU latency: checked JFR lock/I/O/park, thread dumps, and wall profile/traces.
- [ ] For memory leaks: inspected **post-GC** heap, then dumped only when graph/GC roots were needed.
- [ ] Did not use a heap dump as a substitute for an allocation profile.
- [ ] Did not use a single thread dump as a %CPU metric or proof of a leak.
- [ ] For JFR, deliberately chose `default` vs `profile`, checking event settings/thresholds.
- [ ] Bounded duration/maxsize/maxage/disk and verified where files are written.
- [ ] Assessed pause/GC/disk/memory cost before running `GC.heap_dump`.
- [ ] Verified external profilers are installed/approved for the exact version/platform/permissions.
- [ ] Ensured the recording/profile window matches the incident time and has a baseline for comparison.
- [ ] Did not treat very few samples as firm statistical proof.
- [ ] Handled JFR/HPROF/thread dumps/flame graphs as sensitive information.
- [ ] Collected **post-fix** measurements confirming latency, CPU, GC, and memory improvements.
- [ ] Avoided legacy JDK 8 commercial license/unlock flags on Java 11+.
- [ ] Checked `jcmd help`/docs for the exact running JDK rather than assuming newer commands exist on Java 11.

## 24. Self-Check Questions

**Question 1.** You need to know which object holds 2 GB of heap and the reference path from a GC root. Use JFR or a heap dump?

**Answer:** **Heap dump** with MAT/dominator tree/path-to-GC-roots. JFR allocation events may hint at allocation sites, but cannot replace the full retained object graph.

**Question 2.** You need to know why p99 spiked for 90 seconds along with GC/lock/I/O activity. What should you use?

**Answer:** A **JFR recording** with timestamps and relevant events, combined with tracing/metrics. Thread dumps can supplement at key moments.

**Question 3.** Does a `RUNNABLE` thread in a thread dump definitely consume an entire CPU core?

**No.** The state only reflects a snapshot under JVM semantics; use CPU metrics/sampling to assess CPU consumption.

**Question 4.** A sampling profiler shows method A at 45% of samples. Can you say "45% of request latency is spent in A"?

**No.** Sample % depends on the metric (CPU/wall/alloc) and profiling window, not per-request latency breakdown.

**Question 5.** Is JFR always "non-sampling profiling"?

**No.** JFR has **execution sampling** as well as JVM-instrumented events. "JFR" is a recording system, not the absolute opposite of sampling.

**Question 6.** Why doesn't a heap dump show which code allocated every object?

**Because** a heap dump records the **current object graph state**, not an allocation trace of each object over time. For allocation sites, use JFR allocation events or an allocation profiler.

**Question 7.** How does `GC.class_histogram` differ from `GC.heap_dump`?

A **histogram** gives aggregated class counts/sizes; a **heap dump** includes object references for retained-graph analysis. Both have cost, but a heap dump is much heavier in many cases.

**Question 8.** Seeing hundreds of threads in `WAITING`, is that enough to conclude a deadlock?

**No.** You must inspect lock owners, wait cycles, stacks, progress, and workload. Many worker threads legitimately sit in `WAITING` on queues.

**Question 9.** Why does JFR `default.jfc` have fewer events than `profile.jfc`?

**Because** `default` balances data and overhead for long-term capture, whereas `profile` collects extra detail for short-term investigation. Do not run `profile` indefinitely without measuring overhead.

**Question 10.** Can JFR/heap dumps be posted to a public issue tracker because they are "just diagnostic files"?

**No.** Both can contain metadata and secrets, and HPROF especially holds raw object data. Enforce permissions, encryption, redaction, and retention.

**Question 11.** Can a `.jfr` file come from `async-profiler` rather than the JVM's JFR engine?

**Yes.** Some profilers output JFR-compatible data. Inspect provenance/metadata, event semantics, and the collection tool.

**Question 12.** Post-GC heap remains stable while allocation rate is very high. Is that a memory leak?

**Not necessarily.** It may be allocation pressure from short-lived objects; check retained heap/roots before concluding a leak.

## 25. Official and Current References

1. [Oracle Java 11 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html): `jcmd`, JFR, `GC.heap_dump`, `GC.class_histogram`, and `Thread.print`.
2. [Oracle JDK 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): modern JVM diagnostics, JFR/JMC, thread/heap dumps, command overview.
3. [Oracle JDK 27 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html): `default.jfc`, `profile.jfc`, event settings, and overhead trade-offs.
4. [dev.java — Configuring the JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): recording options, configurations, custom events, and JDK-appropriate tuning.
5. [Oracle JDK 26 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html): CPU/GC/lock/latency events, sampling limits, and heap statistics overhead.
6. [Oracle Java 11 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): creating and controlling recordings via Java API.
7. [Oracle Java 11 — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): declaring custom events.
8. [Oracle Java 11 — `jdk.jfr.consumer.RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading events from `.jfr` files.
9. [Oracle Java 11 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/ThreadMXBean.html) and [`ThreadInfo`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/ThreadInfo.html): thread stack snapshots, lock owner, and deadlock APIs.
10. [Oracle Java 11 — `Thread.State`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Thread.State.html): semantics of `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING`.
11. [async-profiler — Official documentation](https://github.com/async-profiler/async-profiler) and [Profiler options](https://github.com/async-profiler/async-profiler/blob/master/docs/ProfilerOptions.md): CPU/wall/alloc sampling modes, intervals, outputs, and execution permissions.
12. [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/): analyzing HPROF files, dominator trees, and paths-to-GC-roots.

**Conclusion:** **JFR** provides a **time-ordered event** context and can sample hot methods; a **heap dump** provides the **object graph retained in the heap**; a **thread dump** reveals **thread stacks/states at a single moment**; and a **sampling profiler** aggregates **call paths appearing in CPU/wall/alloc samples**. Choose the tool based on the question, manage overhead and access controls, combine multiple evidence sources, and **re-measure after fixing**. These principles apply from Java 11 through modern JDKs.
