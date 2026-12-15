# Diagnosing Pinning and Blocking Tasks According to the Running JDK's Behavior

> **Context:** Java 27 — chapter **Virtual Threads and Task Context**. This lesson explains how to tell whether a virtual thread is blocking normally, holding a carrier (*pinning*), or simply waiting on a resource; and how to diagnose using JDK Flight Recorder (JFR), `jcmd`, and scheduler metrics. The content is tailored to the behavior of **the JDK actually running**; do not mechanically apply outdated advice from JDK 21–23.

## 1. Goal: do not lump every slow task under pinning

A virtual thread is a lightweight `java.lang.Thread` scheduled by the JDK onto a **platform thread** called a *carrier thread*. Virtual threads suit many independent jobs that spend most of their time waiting on I/O. They increase capacity to serve many concurrent requests, **not CPU computation speed**.

In an application using virtual threads, when latency spikes or many tasks appear "stuck," the causes can be very different:

1. **Normal blocking with unmount:** the virtual thread waits on a socket, timer, or virtual-thread-aware blocking operation; the carrier is released to run another task.
2. **Pinning:** the virtual thread cannot unmount during a blocking interval, forcing its carrier to wait along with it.
3. **Lock contention:** tasks wait on an owned monitor or lock; waits can be long without necessarily pinning the carrier on current JDKs.
4. **Resource bottleneck:** connection pool, database, API limits, semaphores, or queues are at capacity.
5. **CPU saturation:** compute tasks occupy carriers because they are genuinely using the CPU, not "pinning" in the sense of the scheduler failing to unmount a blocked task.
6. **Deadlock or coordination bug:** two or more threads wait on each other, or a condition is never signaled.

**Proper diagnosis matches symptoms with evidence across thread state, JFR events, durations, stack traces, and resource saturation.** Never judge solely from a method name like `synchronized`, `sleep`, `read`, or `wait`.

### 1.1. Condensed workflow

~~~text
Application slow / throughput drops
          │
          ▼
Verify actual JDK version and runtime configuration
          │
          ▼
Are there JFR jdk.VirtualThreadPinned events?
          ├── Yes ──▶ stack + pinnedReason + carrier + duration
          │                 │
          │                 ▼
          │           Classify root cause
          │
          └── No  ──▶ check JFR threshold/window;
                          thread dumps, scheduler, I/O, CPU,
                          contention, and resource pools
          │
          ▼
Fix the real bottleneck, test, and re-measure
~~~

A run with zero pinned events **does not prove** no virtual thread ever pinned. Recording might not have been enabled, pinning may have been below threshold or outside the capture window, or the real issue may lie in another kind of blocking.

## 2. Carrier, mount, unmount, and pinning

When a virtual thread is scheduled:

- **Mount:** the JVM places the virtual thread onto a carrier to execute code.
- **Running:** the virtual thread uses CPU via the carrier.
- **Unmount:** at a runtime-supported blocking operation, the JVM suspends the virtual thread and returns the carrier to the scheduler.
- **Remount:** when ready to resume, the scheduler assigns the virtual thread to an available carrier. The next carrier is not guaranteed to be the previous one.
- **Pinned:** the virtual thread temporarily cannot unmount under a specific condition. If it blocks while pinned, the carrier may also be held.

~~~text
Unmountable block
  Virtual thread V1 ── runs on carrier C1 ── socket wait
                                  │
                                  └─ V1 unmounts
                                     C1 runs V2, V3, ...
                         socket ready
                                  │
                                  └─ V1 is rescheduled

Blocked while pinned
  Virtual thread V4 ── runs on carrier C2 ── blocking call
                         │
                         └─ cannot unmount
                            C2 is held for the blocking duration
~~~

**Pinning does not mean functional incorrectness.** It can degrade scalability when it occurs **frequently**, lasts **long enough**, and holds many carriers precisely when the system needs to run other tasks.

### 2.1. Distinguishing "running on a carrier" from "carrier is pinned"

A virtual thread **running ordinary Java code** must always execute on a carrier; that is not evidence of pinning. The term *pinning* applies when a virtual thread **needs to block but cannot yield its carrier** via the normal mechanism.

Similarly:

- A virtual thread in state `WAITING` does not inherently pin a carrier.
- A monitor with waiting threads does not inherently cause pinning.
- A slow socket request does not prove the carrier is slow too.
- A scheduler with many queued virtual threads is not enough to declare pinning; you still need to inspect CPU, resource waits, and running operations.

### 2.2. Different blocking operations mean different things

| Activity | What to observe | Conclusion not to jump to |
| --- | --- | --- |
| `Thread.sleep(...)` on a virtual thread | Sleep duration, scheduler capacity, JFR `jdk.ThreadSleep` | "Sleep always pins the carrier" |
| Virtual-thread-friendly socket read | Network latency, `jdk.SocketRead`, poller state | "Slow network I/O means the carrier is occupied" |
| Waiting to enter `synchronized` | Monitor contention, lock hold time, JDK version | "Synchronized always causes pinning" |
| `Object.wait()` | Condition, notify, JDK version | "Wait definitely holds the carrier" |
| `Semaphore.acquire()` | Permit count and wait time | "Many WAITING tasks mean a scheduler bug" |
| JDBC / connection pool | Pool active/idle/pending, driver and DB latency | "Slow JDBC means JVM pinning" |
| JNI / foreign function | Native frames, callbacks, `pinnedReason` | "Every native call bottlenecks the system" |
| CPU-heavy loop | CPU profile, hot methods, core count | "Busy CPU means virtual-thread pinning" |

## 3. Pinning behavior depends on the JDK version

This is the most important check before editing code. Guidance accurate for JDK 21–23 may **no longer be true for Java 27**.

### 3.1. Turning point with JEP 491

| Runtime era | Blocking inside `synchronized` | `Object.wait()` | Pinning cases still worth watching |
| --- | --- | --- | --- |
| JDK 21–23 | Could pin virtual threads when blocking while holding a monitor | Also subject to legacy monitor implementation limits | Native/foreign + monitors |
| **JDK 24 and later** | JEP 491 lets virtual threads block/unmount properly while holding a monitor | Monitor/wait implementation improved so monitors alone do not pin | Native/foreign frames; certain VM/class initialization cases |
| **Java 27** | Current JDK 24+ behavior applies | Do not retain JDK 21–23 monitor-pinning advice | Use JFR to confirm actual root cause |

JEP 491 — **Synchronize Virtual Threads without Pinning** — was integrated in **JDK 24**. Virtual threads can still **contend on monitors and wait**; the change is that waiting on a monitor no longer forces holding a carrier merely due to ordinary synchronized blocks. If a native/VM frame prevents a virtual thread from unmounting, other operations such as a contended monitor enter may still appear as `blockingOperation` in a pinned event.

**Implication for Java 27:** do not replace every `synchronized` with `ReentrantLock` just to avoid the kind of pinning JEP 491 already fixed. Keep `synchronized` where it is the right, simple lock; shorten lock hold times if real contention exists.

### 3.2. Old diagnostic flags are no longer appropriate

Tutorials for JDK 21–23 sometimes used:

~~~text
-Djdk.tracePinnedThreads=full
-Djdk.tracePinnedThreads=short
~~~

This is **historical context to recognize legacy configurations**, **not a recommendation for Java 27**. Since JDK 24, `jdk.tracePinnedThreads` no longer emits pinning traces as before; adding it to Java 27 JVM arguments is not a reliable pinning verification step.

**On Java 27, prefer JFR `jdk.VirtualThreadPinned`** for stack traces, reasons, carriers, and durations; combine with thread dumps and scheduler metrics to pinpoint bottlenecks.

### 3.3. JDK version belongs to the process, not the IDE

Example checking the running runtime:

~~~java
public class RuntimeCheck {
    public static void main(String[] args) {
        System.out.println(System.getProperty("java.version"));
        System.out.println(System.getProperty("java.runtime.version"));
        System.out.println(Runtime.version());
        System.out.println(Runtime.version().feature());
    }
}
~~~

Terminal check commands:

~~~text
java -version
javac -version
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

`java -version` in a terminal may reflect only the current shell `PATH`/`JAVA_HOME`, **which can differ from the runtime of the server process** under diagnosis, especially inside containers, IDEs, service managers, or custom runtime images. Always inspect **the exact process PID** before applying JDK 24+ rules.

If a system runs multiple instances, confirm **every instance** uses the same version and scheduler/JFR configuration before comparing results.

## 4. Remaining pinning cases in Java 27

Current Java SE 27 documentation describes pinning when a virtual thread is executing a **native method** or **foreign function**. VM-related situations, such as waiting for class initialization, can also appear in `jdk.VirtualThreadPinned` events.

### 4.1. Native/foreign frames

Code using JNI or the Foreign Function & Memory API can place native/foreign frames on the stack. If a virtual thread needs to block while such a frame remains on the stack, it may be unable to unmount, holding its carrier.

Conceptual example:

~~~text
Virtual thread
    └── Java method
         └── native / foreign call
               └── callback into Java
                    └── blocking / parking
                          └── carrier may be held
~~~

This is a diagram, **not a compilable example**. Actual impact must be measured on real libraries and workloads. Do not write custom native code just to force pinning in a basic tutorial.

### 4.2. VM operations and class initialization

Certain internal VM situations, such as a thread waiting for class initialization performed by another thread, can prevent unmounting and be reported via JFR `pinnedReason`. If a stack points to `<clinit>` or a class under initialization:

- Check for I/O, locks, or long waits inside static initializers.
- Move long-running initialization into a clearly managed startup phase if appropriate.
- Do not assume every class load causes pinning.
- Do not "fix" it by removing synchronization protecting shared state.

### 4.3. Pinning may be a symptom, not the root cause

A native callback waiting 30 seconds on a DB timeout can hold a carrier. Yet the root cause may be **a DB timeout**, **exhausted connection pool**, or **network congestion**. Diagnosis requires answering both questions:

1. **Why was the carrier held?** — Classify pinning/native/VM.
2. **Why did the task wait so long?** — Classify resources, timeouts, contention, logic.

Eliminating pinning alone while ignoring external latency may help throughput without improving individual request latency.

## 5. JDK Flight Recorder: primary tool for seeing pinning

JFR is the JDK's event recording mechanism. In Java 27, `jdk.VirtualThreadPinned` diagnoses a virtual thread pinned and holding its carrier longer than the **recording configuration's duration threshold**. The Java SE 27 guide notes this event is **enabled by default with a 20 ms threshold** in standard configurations.

Related events:

| JFR event | What it provides | Notes |
| --- | --- | --- |
| `jdk.VirtualThreadPinned` | Pinned blocking duration, stack, reason/operation, and carrier | Events below threshold may not be recorded |
| `jdk.VirtualThreadSubmitFailed` | Scheduler could not accept submit/start/unpark under abnormal resource conditions | Not every long queue emits this event |
| `jdk.VirtualThreadStart` | Virtual thread started | Disabled by default; enable for lifecycle counting only if genuinely needed |
| `jdk.VirtualThreadEnd` | Virtual thread ended | Disabled by default; very high volume with many tasks |
| `jdk.SocketRead`, `jdk.SocketWrite` | Observes socket I/O operations | Slow I/O does not imply pinning |
| `jdk.FileRead`, `jdk.FileWrite` | Observes file I/O operations | Check backend/OS and native stack |
| `jdk.JavaMonitorEnter` | Contended monitor wait duration | Contention differs from pinning |
| `jdk.ThreadPark`, `jdk.ThreadSleep` | Park/sleep activity | Does not by itself prove carrier retention |

**Important:** whether an event is enabled, its threshold, stack traces, and sampling depend on **recording settings**. Never draw conclusions assuming "defaults are always identical" when production uses a custom `.jfc` file.

### 5.1. Recording JFR from startup

Example with an application whose main class is `com.acme.Main`:

~~~bash
java -XX:StartFlightRecording:filename=virtual-threads.jfr,settings=profile,dumponexit=true -cp app.jar com.acme.Main
~~~

For an application packaged as an executable JAR:

~~~bash
java -XX:StartFlightRecording:filename=virtual-threads.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

These commands are **illustrative**: adjust paths and main class for the artifact being run. `dumponexit=true` writes the recording when the JVM exits; for long-running processes, record from the live process using `jcmd`.

### 5.2. Recording JFR on a running JVM

From a machine/container with access to the process and JDK tools:

~~~bash
jcmd <pid> JFR.start name=PinCapture settings=profile duration=60s filename=pinning.jfr
~~~

This starts a 60-second recording. To inspect active recordings:

~~~bash
jcmd <pid> JFR.check
~~~

Another option is running a recording and dumping on demand:

~~~bash
jcmd <pid> JFR.start name=PinCapture settings=profile
jcmd <pid> JFR.dump name=PinCapture filename=pinning.jfr
jcmd <pid> JFR.stop name=PinCapture
~~~

`jcmd` commands must run with appropriate privileges on the **target JVM's** machine, typically the same effective user and with attach permissions. Inside containers or custom runtime images lacking `jcmd`/`jfr`, use compatible JDK diagnostic tools in the proper process namespace. **Never** test against a different process and attribute the results to a failing production instance.

### 5.3. Inspecting pinned events

~~~bash
jfr summary pinning.jfr
jfr print --events jdk.VirtualThreadPinned pinning.jfr
~~~

Inspect additional events indicating bottlenecks:

~~~bash
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed,jdk.JavaMonitorEnter,jdk.SocketRead,jdk.FileRead pinning.jfr
~~~

When a system spawns very many virtual threads, enabling `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd` can generate massive event volume. Enable them only if lifecycle counts are truly needed and recording overhead has been verified.

### 5.4. How to read a VirtualThreadPinned event

An event record typically includes fields such as:

~~~text
jdk.VirtualThreadPinned {
    duration = ... ms
    blockingOperation = "LockSupport.park"      # example
    pinnedReason = "Native or VM frame on stack" # example
    carrierThread = "ForkJoinPool-...-worker-..."
    eventThread = "...virtual..."
    stackTrace = [...]
}
~~~

This is an **illustrative structure**, not a JFR event captured from a live system. Field names and values reflect the event layout documented for Java SE 27.

How to interpret:

1. **duration:** duration of a single pinned blocking interval, not total request latency.
2. **blockingOperation:** operation at the blocking point (`LockSupport.park`, `Object.wait`, contended monitor enter...).
3. **pinnedReason:** reason preventing the virtual thread from unmounting (native/VM frame, class initialization...).
4. **carrierThread:** the platform thread being held.
5. **eventThread and stackTrace:** the virtual thread and call chain leading to the block.

For example, `blockingOperation = "Contended monitor enter"` on Java 27 **does not automatically mean "monitors cause pinning like in JDK 21"**: check **pinnedReason**; monitor contention can occur while a native/VM frame already pinned the virtual thread.

### 5.5. Why might no VirtualThreadPinned events appear?

Several possibilities:

- No pinning long enough occurred during the captured workload.
- Recording did not run at the right time or against the right process.
- The event was disabled or its threshold was too high.
- Stack traces/events were sampled or restricted by tool settings.
- The actual issue is unmountable DB/pool/I/O waits, CPU saturation, or lock contention.
- Pinning was too brief and infrequent to be a significant bottleneck.

**Do not declare an absolute "zero pinning" conclusion from an empty JFR.** Verify event configuration, reproduce the workload, and cross-check other metrics/dumps.

## 6. Thread dumps: distinguishing mounted virtual threads from waiting threads

The JDK provides two dump commands with different goals.

### 6.1. Traditional Thread.print

~~~bash
jcmd <pid> Thread.print
~~~

Java SE 27 documentation describes HotSpot VM dump output as showing **platform threads and mounted virtual threads**, including stack traces. It is useful for spotting CPU loops, monitor holders, or other runtime issues, but it is **not a reliable way to list all unmounted virtual threads**.

### 6.2. Thread.dump_to_file: viewing virtual threads too

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Or use the default text format if JSON is unnecessary:

~~~bash
jcmd <pid> Thread.dump_to_file threads.txt
~~~

This command captures information across many virtual threads, including waiting ones. Important characteristics:

- Does not produce an **atomic whole-VM snapshot**; the dump may record threads at slightly different moments.
- Includes thread states and `java.util.concurrent` locks.
- Does not automatically run deadlock detection.
- Does not include all data such as object addresses, JNI statistics, and heap statistics found in traditional HotSpot dumps.
- JSON format is well suited for custom analysis tools, though never infer "every WAITING thread is pinned."

**Note on tool documentation differences:** the Core Libraries guide shows text format examples with `-format=text`, while the `jcmd` manpage describes text/plain as the default option. To reduce confusion in runbooks, you can **omit `-format` for default text** or pass `-format=json`; before automating, confirm syntax with `jcmd <pid> help Thread.dump_to_file` on the target JDK runtime.

### 6.3. How to analyze a dump

When opening a dump:

1. Group by similar stack traces: how many virtual threads are blocked at the exact same location?
2. Identify whether the block is in `Semaphore.acquire`, `BlockingQueue.take`, `SocketInputStream`, a monitor, or driver code.
3. Correlate request/task identifiers if the application logs or traces context.
4. Check for prominent `BLOCKED`, `WAITING`, `TIMED_WAITING`, or CPU-heavy `RUNNABLE` states.
5. Cross-reference JFR `jdk.VirtualThreadPinned`, monitor contention, and I/O events.

**Thread state is a Java API-level description, not a complete "pinned/unmounted" classifier.** A `WAITING` virtual thread may have already yielded its carrier; use JFR to confirm true pinning.

## 7. Inspecting scheduler, pollers, and MXBean metrics

If symptoms are throughput drops or virtual tasks stalling, collect scheduler metrics alongside JFR and thread dumps.

### 7.1. jcmd Thread.vthread_scheduler

~~~bash
jcmd <pid> Thread.vthread_scheduler
~~~

This command summarizes the scheduler, carrier platform threads, running/queued work, and execution state exposed by the JVM. Metrics like target parallelism, worker pool size, and queued/active tasks help gauge scheduler busyness.

**Do not see a high queued count and immediately declare "pinning."** Queued tasks can result from CPU saturation, bursts, lock/resource contention, blocked resumptions, or normal bursty task creation.

### 7.2. jcmd Thread.vthread_pollers

~~~bash
jcmd <pid> Thread.vthread_pollers
~~~

This command displays information about pollers handling socket/network I/O for virtual threads. It helps separate virtual threads mostly waiting on network readiness from carrier threads actively executing or blocked elsewhere.

Do not use poller counts alone as a pinning metric. When diagnosing network delays, correlate `jdk.SocketRead`, downstream latency, retries/timeouts, and pending request counts.

### 7.3. VirtualThreadSchedulerMXBean

Since JDK 24, module `jdk.management` provides `VirtualThreadSchedulerMXBean` to observe the scheduler.

~~~java
import java.lang.management.ManagementFactory;
import jdk.management.VirtualThreadSchedulerMXBean;

public class SchedulerSnapshot {
    public static void main(String[] args) {
        var bean = ManagementFactory.getPlatformMXBean(
                VirtualThreadSchedulerMXBean.class);

        if (bean == null) {
            System.out.println("Scheduler MXBean unavailable");
            return;
        }

        System.out.println("targetParallelism=" + bean.getParallelism());
        System.out.println("poolSize=" + bean.getPoolSize());
        System.out.println("mounted=" + bean.getMountedVirtualThreadCount());
        System.out.println("queued=" + bean.getQueuedVirtualThreadCount());
    }
}
~~~

For **named module** applications, require `jdk.management` to compile the code above:

~~~java
module com.acme.diagnostics {
    requires java.management;
    requires jdk.management;
}
~~~

Mounted/queued metrics are **estimates**, and some methods can return `-1` when unknown. `poolSize` may exceed target parallelism depending on implementation. `setParallelism` exists, yet **should not be tweaked in production merely to "clear queued counts"** before understanding the cause; adding carriers can temporarily mask bottlenecks while altering operational behavior.

## 8. Experimental examples: normal blocking vs. monitor contention

These are pure Java 27 demos contrasting **many blocked virtual threads** against **lock contention**. They use no JNI/FFM, so **they are not demos designed to provoke pinning**.

### 8.1. Many independent sleeping tasks

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class VirtualSleepDemo {
    public static void main(String[] args) throws Exception {
        long start = System.nanoTime();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var tasks = new ArrayList<Future<?>>();

            for (int i = 0; i < 100; i++) {
                tasks.add(executor.submit(() -> {
                    Thread.sleep(Duration.ofMillis(200));
                    return null;
                }));
            }

            for (Future<?> task : tasks) {
                task.get();
            }
        }

        System.out.println(
                "elapsedMs=" + (System.nanoTime() - start) / 1_000_000);
    }
}
~~~

Each task sleeps roughly 200 ms; given adequate resources, many virtual threads can sleep concurrently because the JVM can unmount them. **Never claim the measured time is always 200 ms**: startup, warmup, scheduling, OS scheduling, and machine load affect measurements.

Points to check:

- Many virtual threads in a waiting state is normal.
- `Thread.sleep` on a virtual thread does not intentionally tie up a carrier for the sleep duration.
- If a benchmark runs slowly, inspect CPU, scheduler, environment, and JFR before labeling it pinning.

### 8.2. synchronized can reduce throughput without pinning

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class MonitorContentionDemo {
    private static final Object LOCK = new Object();

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var tasks = new ArrayList<Future<?>>();

            for (int i = 0; i < 10; i++) {
                tasks.add(executor.submit(() -> {
                    synchronized (LOCK) {
                        Thread.sleep(Duration.ofMillis(100));
                    }
                    return null;
                }));
            }

            for (Future<?> task : tasks) {
                task.get();
            }
        }
    }
}
~~~

All 10 tasks contend for **a single monitor** and each holds the monitor while sleeping. Even though Java 27 does not pin carriers **merely because of synchronized**, tasks still must wait for one another to acquire the monitor. Total elapsed time can grow substantially due to **lock serialization**, not carrier scarcity.

**Lesson:** never delete `synchronized` just because latency looks bad. If the enclosed data requires mutual exclusion, shrink lock scope or redesign ownership to avoid holding monitors during unnecessary sleeps/I/O. If updates must be atomic, never pull check/update outside the lock recklessly.

## 9. Symptom-driven diagnosis: pinning, contention, pool, or CPU?

When a system slows down, start from **observable evidence**, not by swapping every lock type.

| Symptom | Data to collect | Likely causes to check |
| --- | --- | --- |
| JFR shows many long `jdk.VirtualThreadPinned` events with the same stack | `pinnedReason`, `blockingOperation`, carrier, frequency | JNI/FFM/native callbacks, VM/class initialization |
| Few or no pinned events, yet thousands of `WAITING` tasks | Thread dump and pool/queue metrics | Waiting on DB connections, semaphores, sockets, or downstream |
| Many `BLOCKED` tasks on the same monitor | `jdk.JavaMonitorEnter`, monitor owner, critical section duration | Lock contention or overly broad lock scope |
| High scheduler queued count alongside busy CPU | CPU profile, mounted count, runnable stacks | CPU-bound workload, hot loops, too many compute tasks |
| Thread dump shows many long socket reads | `jdk.SocketRead`, request timeouts, server latency | Downstream/network latency; do not assume pinning |
| Many tasks waiting on connection pool | Active/idle/pending/acquire-time metrics | Overloaded DB or pool too small for workload |
| JFR shows `jdk.VirtualThreadSubmitFailed` | Scheduler/resource diagnostics, container limits, heap | Submit/unpark failures; inspect resource capacity |
| JFR shows pinned events yet overall latency is flat | Frequency, duration, carrier occupancy, p95/p99 | Rare/short pinning may not be the primary bottleneck |
| Some tasks never complete | Thread stacks, lock order, timeouts, external waits | Deadlock, lost signal, missing timeout, failing dependency |
| After JDK upgrade, synchronized pinning disappeared yet service stays slow | Before/after JEP 491, CPU, pool, monitor contention | Monitor pinning gone, serialization or another bottleneck remains |

### 9.1. Do not judge by a single number

Align metrics over **the exact same time window**:

- Request rate, throughput, and p50/p95/p99 latency.
- Running, waiting, timed-out, and cancelled request/task counts.
- `jdk.VirtualThreadPinned` count, total duration, max duration, distribution by stack.
- CPU utilization, available cores, and GC pauses.
- Scheduler parallelism, carrier pool size, mounted/queued virtual threads.
- Connection pool active/idle/pending, DB/network latency, retry rates.
- Monitor contention event counts and wait times on the same lock.

A single 30 ms pinning event every 10 minutes is completely different from thousands per second holding multiple carriers. **Prioritize issues by their impact on throughput and latency**, not by an alarming event name.

## 10. Step-by-step investigation runbook on Java 27

Here is a practical runbook when a service using virtual threads experiences throughput degradation.

### Step 1 — Confirm exact process and version

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

Match the PID to the process serving degraded traffic and check its runtime version. If it is genuinely JDK 24+ (including Java 27), **do not default to the JDK 21–23 "synchronized causes pinning" remediation**.

Verify the actual environment: container limits, CPU quotas, processor count visible to the JVM, JVM flags, and library/native integration versions.

### Step 2 — Capture JFR under representative workload

~~~bash
jcmd <pid> JFR.start name=PinCapture settings=profile duration=60s filename=pinning.jfr
~~~

Time the capture to cover the period of degradation. For workloads with longer cycles, capture longer recordings or supplement with metrics. Mind file write permissions and disk space.

While a recording is still active, check status with:

~~~bash
jcmd <pid> JFR.check
~~~

Once `pinning.jfr` is ready:

~~~bash
jfr summary pinning.jfr
jfr print --events jdk.VirtualThreadPinned pinning.jfr
~~~

Verify event settings and thresholds if nothing appears; **do not jump to concluding no pinning occurs**.

### Step 3 — Capture thread dump and scheduler metrics concurrently

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
jcmd <pid> Thread.vthread_scheduler
jcmd <pid> Thread.vthread_pollers
~~~

To find platform threads burning CPU or mounted virtual threads:

~~~bash
jcmd <pid> Thread.print
~~~

Remember `Thread.print` omits unmounted virtual threads, while `Thread.dump_to_file` does not provide a VM-wide consistent snapshot or automatic deadlock analysis.

### Step 4 — Group stacks and blocking sources

From JFR/dumps, answer:

- Are tasks blocking on **monitors**, **`LockSupport.park`**, **sockets**, **semaphores**, **DB connection acquisition**, **file I/O**, or native callbacks?
- Does one repeated stack account for most blocking time?
- Do native/VM frames appear in pinned events and `pinnedReason`?
- Are blocked tasks piling up due to downstream caps or overly fast task arrival?
- Does the carrier pool have many queued tasks even while CPU is idle?

**Do not make sweeping edits** before knowing which stack drives most of the impact.

### Step 5 — Fix the true cause and re-measure

- Native/foreign pinning → inspect native calls/callbacks or dependencies; reduce blocking inside native stacks where feasible.
- Monitor contention → properly shrink critical sections, adjust ownership, avoid holding locks across I/O.
- Pool exhaustion → check leaks, timeouts, slow queries, concurrency budgets; tune caps to real capacity.
- CPU-heavy → cut CPU work, apply batching/better algorithms, bound concurrency.
- Slow I/O → measure downstream, timeouts, retries, backpressure.
- Deadlock → fix lock ordering, dependency cycles, and task coordination.

After fixing, rerun the same workload or test suite comparing p95/p99 latency, throughput, CPU, pool waits, pinned events, and queued task counts. **Pinned events dropping while throughput stays flat** signals you must keep looking for the next bottleneck.

## 11. When to replace `synchronized` and when not to

### 11.1. On Java 27, synchronized remains appropriate for shared invariants

Example thread-safe counter:

~~~java
public final class Counter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int value() {
        return value;
    }
}
~~~

Both operations use **the same monitor instance**, protecting read-modify-write atomicity and visibility of `value`. Switching to `ReentrantLock` will not make the program faster; on JDK 24+ there is also **no need to switch just to avoid monitor pinning**.

### 11.2. Still minimize monitor hold time under contention

Inefficient example:

~~~java
public final class ReportService {
    private final Object lock = new Object();
    private long processed;

    public void recordWithSlowExternalCall(Runnable externalCall) {
        synchronized (lock) {
            externalCall.run(); // may block long, calls external code
            processed++;
        }
    }
}
~~~

The flaw here is **keeping an external call inside the critical section**, forcing requests to serialize and risking deadlocks via callbacks. On Java 27, it **does not imply the monitor pins the carrier**.

A potential improvement separates I/O from the state update:

~~~java
public final class ReportService {
    private final Object lock = new Object();
    private long processed;

    public void record(Runnable externalCall) {
        java.util.Objects.requireNonNull(externalCall, "externalCall");
        externalCall.run();

        synchronized (lock) {
            processed = Math.addExact(processed, 1);
        }
    }

    public long processed() {
        synchronized (lock) {
            return processed;
        }
    }
}
~~~

**Critical condition:** moving I/O outside the lock is valid only if the contract allows multiple `externalCall`s concurrently and incrementing `processed` afterward is semantically sound. If atomicity across both actions is required, design a proper transaction/ordering mechanism; never shrink locks blindly.

### 11.3. When to use ReentrantLock?

`ReentrantLock` is appropriate when you need:

- `tryLock()` or timed lock acquisition.
- `lockInterruptibly()`.
- Multiple distinct `Condition`s.
- Locking policies different from intrinsic monitors.

~~~java
import java.util.concurrent.locks.ReentrantLock;

public final class GuardedCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    public int increment() {
        lock.lock();
        try {
            return ++value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Always `unlock()` in `finally` after acquiring the lock. **Do not choose ReentrantLock merely because "virtual threads" are in play.** Choose it for lock API features, interruptibility/timeouts, or measured contention.

## 12. Limiting resources: do not pool virtual threads to fix bottlenecks

Modern Java guidance favors **one virtual thread per task** when appropriate, rather than creating a fixed pool of virtual threads to mimic platform thread pools.

Example using `Executors.newVirtualThreadPerTaskExecutor()`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualTasks {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<Integer>> futures = new ArrayList<>();

            for (int i = 0; i < 20; i++) {
                final int id = i;
                futures.add(executor.submit(() -> id * id));
            }

            for (Future<Integer> future : futures) {
                System.out.println(future.get());
            }
        }
    }
}
~~~

There is no `newFixedThreadPool(n)` for virtual threads here. If downstream supports at most 10 concurrent calls, **limit that exact resource** instead of capping virtual threads at 10 and forfeiting the one-task-per-virtual-thread model.

### 12.1. Semaphore to cap downstream concurrency

~~~java
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

public final class LimitedCalls {
    private final Semaphore permits = new Semaphore(10);

    public <T> T call(Callable<T> action) throws Exception {
        Objects.requireNonNull(action, "action");

        permits.acquire();
        try {
            return action.call();
        } finally {
            permits.release();
        }
    }
}
~~~

At most 10 calls inside `action` execute concurrently through this `LimitedCalls` instance. Other virtual threads can wait for a permit without necessarily holding carriers.

**However:** a semaphore does not expand database or API capacity. If 10 requests hold permits while waiting on long timeouts, remaining requests still wait. Track `pending` counts, permit wait times, timeouts, and retry behavior.

If a library already enforces limits with a connection pool, adding a **duplicate-limit** semaphore creates two queues that are harder to monitor; add one only for distinct load-policy or resource-partitioning reasons.

### 12.2. Timeouts and cancellation are separate requirements

Virtual threads do not automatically add timeouts to I/O operations. Configure timeouts on the outbound APIs:

- HTTP client request/connect timeouts per the client library's contract.
- JDBC/query timeouts if supported by the driver.
- Wait times for permits or connection pools.
- Overall request deadlines, retry caps, and idempotency.

If the caller cancels a task, whether cancellation **actually interrupts the operation** depends on the operation, driver, or native library. Never treat `Future.cancel(true)` as a guarantee that native I/O stops instantaneously. Verify interrupt/cancellation support in your libraries.

## 13. Native/JNI/FFM pinning: practical handling

Because JDK 27 can still pin when virtual threads execute across native or foreign frames, applications using native libraries must measure with JFR.

### 13.1. When JFR shows native frames

If a pinned event reports:

~~~text
pinnedReason = "Native or VM frame on stack"
blockingOperation = "LockSupport.park"
stackTrace = ... native callback / library method ...
~~~

then:

1. Trace the call path from application code into JNI/FFM or an internal library.
2. Confirm the blocking operation occurs **while the native/foreign frame is still on the stack**.
3. Measure frequency, duration, held carrier count, and throughput impact.
4. Look for an API or library version that handles blocking in a carrier-friendly manner.
5. If the native operation is hard to fix, consider isolating it in a component with an explicit concurrency budget rather than unleashing unbounded virtual tasks into native blocking.
6. Re-measure after changes; do not assume "running native on another executor" reduces latency automatically.

A very short, non-blocking native call may **not be a priority**. What matters is how long carriers are actually held during blocking operations, not the mere presence of JNI/FFM in the codebase.

### 13.2. Class initialization: an easy case to overlook

If `pinnedReason` cites waiting on class initialization, inspect whether static initializers are:

- Making network connections or reading large files.
- Acquiring locks or waiting on a task that itself needs the class being initialized.
- Calling into plugins or external library code.
- Triggering dependency cycles or nested initialization.

Make class initialization **short and deterministic**; move slow I/O into a service lifecycle step with clear ownership and timeouts rather than stripping synchronization haphazardly.

### 13.3. Do not attribute all file I/O to virtual thread pinning

A file I/O operation may use a **blocking OS call** and occupy a carrier depending on platform, JDK, library, and file type. However, carrier occupancy from blocking file I/O **is not necessarily classified or emitted as `jdk.VirtualThreadPinned` in the same way as native-frame pinning**.

Distinguish:

- **Frame-induced pinning:** virtual thread cannot unmount due to a native/VM frame at a blocking point.
- **OS- or library-level blocking:** carrier platform thread can be held by a call lacking unmount support.
- **Storage resource contention:** many operations queue up with high latency even without pinned events.

Use JFR file I/O events, stack traces, OS disk metrics, and per-call timings to diagnose. Never claim `Files.readString()` "always pins" or "never holds a carrier" across all environments.

## 14. Task context and traceability

To make pinning diagnosis actionable, correlate JFR stacks with specific **requests/tasks**. Knowing `Thread-123` is not enough; you need to know which request, dependency, and timestamp it served.

Practical habits:

- Give virtual threads recognizable names when managing threads manually, without embedding sensitive data in names.
- Log `traceId`/`requestId` according to your logging framework's contract.
- Wrap major I/O spans in distributed traces to measure external latency.
- Separate permit/connection wait time, actual DB/network call time, and CPU time.
- Do not cache large objects in `ThreadLocal` per virtual thread; virtual thread counts can be huge.
- Ensure every request context is cleaned up within its proper lifetime, especially `ThreadLocal` in legacy code.

Virtual threads support `ThreadLocal`, yet each task may spawn its own virtual thread. Do not carry over the fixed platform-thread-pool assumption that thread locals are reused long-term across many requests.

Example naming when creating manually:

~~~java
Thread worker = Thread.ofVirtual()
        .name("invoice-task-")
        .start(() -> {
            System.out.println(Thread.currentThread().getName());
        });

worker.join();
~~~

The thread name here is an illustrative label; if you want sequential numbering or task identity, design naming with the `Thread.Builder` API and bound string length. Never put emails, tokens, card numbers, or private data into thread names.

## 15. Realistic scenario: service slows down after raising concurrency

Suppose after enabling virtual threads, a service exhibits:

- Increasing concurrent requests stops increasing throughput.
- Thread dumps show thousands of virtual threads in `WAITING`.
- JFR shows no significant `jdk.VirtualThreadPinned`.
- The DB pool has only 20 connections, with many requests queued waiting for a connection.
- DB query p95 climbs from tens of milliseconds to hundreds of milliseconds.

**Sound analysis:**

1. No significant pinning evidence exists; `WAITING` matches waiting on the pool.
2. Virtual threads avoid holding a platform thread per waiting request, yet **do not create extra DB connections**.
3. Likely drivers are DB capacity, slow queries, transactions holding connections too long, or retry storms.
4. Increasing `jdk.virtualThreadScheduler.parallelism` will likely **not improve** throughput because the limit lies in the DB.
5. Measure pool acquire waits, query durations, transaction lengths, indexes, timeouts, and arrival rates.

Fixes may include tuning queries, shortening transactions, sizing the pool appropriately for the DB, capping upstream concurrency, or adding caching where valid; do not rewrite `synchronized` to `ReentrantLock` when no monitor contention exists.

### 15.1. Opposite scenario: native blocking genuinely holds carriers

Suppose JFR shows numerous `jdk.VirtualThreadPinned` events with native callback stacks and long durations while scheduler queues climb and CPU sits idle. That is the right situation to prioritize investigating **unmount capability / carrier retention** in the native library and improving or replacing that call path.

Confirm under matching load that changing the native code or reducing blocking on that path produces measurable improvement; never conclude a single root cause from one stack snapshot alone.

## 16. Testing so symptoms are not confused with causes

A useful test suite should cover at least three independent workload patterns:

| Scenario | Test objective | How to interpret results |
| --- | --- | --- |
| Many virtual threads calling `Thread.sleep` | Unmount-friendly wait | Many tasks can wait concurrently; do not infer pinning |
| Many virtual threads contending on one monitor | Lock contention | Total time grows due to serialization even without pinning |
| Native/foreign callback with blocking operation, **if the real app uses one** | Remaining pinning | JFR events with reason/duration/stack if above threshold |

Do not invent fake JNI/FFM just to have a "complete" test. If the real system has no native integration, testing against real I/O sources and drivers is far more valuable.

### 16.1. How to collect test results

Under the exact same JDK version and configuration, record:

- Task count, arrival rate, duration, and timeouts.
- CPU utilization and scheduler queued/mounted metrics.
- JFR pinned events and monitor/socket/file events.
- p50/p95/p99 latency, throughput, and error rate.
- DB/HTTP pool metrics over the same window.

Warm up properly, repeat multiple runs, and avoid drawing conclusions from a single wall-clock reading. If running inside containers, monitor CPU quotas and resource limits.

### 16.2. Caution when tuning scheduler parallelism

The JDK exposes `jdk.virtualThreadScheduler.parallelism` to adjust target scheduler parallelism in certain contexts. It can be a useful knob for **controlled experiments**, yet:

- It is not a default fix for pinning or saturated downstream pools.
- Increasing carrier count can raise memory and resource usage.
- Effects depend on CPU quotas and the current workload.
- Verify the JDK version, applicability scope, and metrics when adjusting it.

The most reliable approach is **fixing the blocking bottleneck** and re-measuring. Never try to solve every delay by raising thread counts.

## 17. Common mistakes

| Misconception | Why it is wrong | Current practice |
| --- | --- | --- |
| "Every synchronized block pins virtual threads" | Reflected JDK 21–23 monitor limits, inaccurate as-is for Java 27 | Rely on JEP 491 and JFR evidence |
| "Virtual thread WAITING means carrier is also WAITING" | Virtual thread may have unmounted | Inspect JFR, thread dumps, scheduler |
| "No pinned events means definitely no pinning" | Thresholds, capture windows, and settings apply | Verify recording settings and workload |
| "JFR VirtualThreadPinned covers every kind of blocking" | Focuses on blocking **while pinned** | Combine with socket/monitor/park events |
| "One native call means throughput drops" | Significant impact occurs only when carriers are held long/frequently enough | Measure duration, frequency, and impact |
| "Replace all synchronized with ReentrantLock" | Adds complexity without fixing lock contention | Keep appropriate locks, shorten hold times when needed |
| "Adding carriers fixes an exhausted DB pool" | Scheduler does not create connections | Check capacity, timeouts, and queries |
| "Slow sleep means pinning" | Virtual-thread sleep normally unmounts | Check scheduler/JFR and context |
| "Many threads waiting on a monitor proves pinning" | Lock contention and pinning are distinct phenomena | Inspect JavaMonitorEnter and pinnedReason |
| "`jcmd Thread.print` lists every virtual thread" | Mostly platform + mounted virtual threads | Use Thread.dump_to_file for a fuller view |
| "Growing a virtual thread pool boosts throughput" | Do not pool virtual threads as fixed workers | Virtual thread per task, budget at downstream |
| "Old trace flag is still useful in Java 27" | `jdk.tracePinnedThreads` no longer emits pinning traces as in JDK 21–23 | Use JFR pinned events |
| "Thread dump proves deadlock definitively" | Dump_to_file does not automatically detect deadlocks | Analyze lock cycles with appropriate tools |
| "All file I/O emits VirtualThreadPinned" | File I/O blocking depends on OS/JDK/library; pinning is a specific condition | Measure file events, OS metrics, and stacks |
| "Cancelling a Future always interrupts native operations" | Cancellation depends on library and operation | Design timeouts/interrupts and test |

## 18. Pre-fix diagnostic checklist for production

- [ ] Verified the **exact PID** and **exact JDK version** of the failing JVM.
- [ ] Distinguished JDK 21–23 behavior from JDK 24+/Java 27 per JEP 491.
- [ ] Not relying on `-Djdk.tracePinnedThreads` to diagnose Java 27.
- [ ] Captured JFR covering the problematic workload window.
- [ ] Checked event/threshold configuration and presence/absence of `jdk.VirtualThreadPinned`.
- [ ] When pinned events exist, inspected `pinnedReason`, `blockingOperation`, carrier, duration, and stack.
- [ ] Not labeling pinning solely from `WAITING` or `BLOCKED` states.
- [ ] Captured `Thread.dump_to_file` when needing to inspect many unmounted virtual threads.
- [ ] Checked `Thread.vthread_scheduler`/`Thread.vthread_pollers` when scheduling or network waits are involved.
- [ ] Correlated CPU usage, scheduler queues, request latency, and resource pool metrics.
- [ ] Checked for monitor contention, deadlock, DB pool starvation, and downstream I/O latency.
- [ ] Identified whether bottlenecks originate from native/foreign calls or class initialization.
- [ ] Never removed locks protecting invariants just to chase throughput.
- [ ] Set concurrency budgets at the actual resources instead of using fixed virtual thread pools.
- [ ] External operations have appropriate timeout/cancellation policies.
- [ ] Not confusing unmount improvements with single-request latency improvements.
- [ ] Tested before/after with the same workload and the same JDK/configuration.
- [ ] JFR/dump/log artifacts have timestamps, request context, and proper access control; no sensitive data leaked.
- [ ] Documented the fix decision and measurement results in the service runbook.

## 19. Official sources and references

- [Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — mount/unmount, carriers, pinned virtual threads, JFR, `jcmd`, scheduler, and adoption guide.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — removes monitor-related pinning since JDK 24; contrast with JDK 21–23 guidance.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — virtual threads finalized in Java 21, task-per-thread.
- [Java SE 27 — jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `Thread.print`, `Thread.dump_to_file`, `Thread.vthread_scheduler`, `Thread.vthread_pollers`, and `JFR.start`.
- [Java SE 27 — jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — printing and analyzing JFR recordings.
- [Java SE 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — diagnosing a running JVM, JFR, and `jcmd`.
- [Java SE 27 API — VirtualThreadSchedulerMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html) — target parallelism, pool size, mounted and queued virtual-thread estimates.
- [Java SE 27 API — Thread](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html) — virtual thread creation, sleep, interruption, and lifecycle.
- [Java SE 27 API — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — `newVirtualThreadPerTaskExecutor()`.
- [Java SE 27 API — Semaphore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html) — concurrency budgets on resources.
- [Java SE 27 API — ReentrantLock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — lock/timeout/interrupt capabilities.

**Conclusion:** On Java 27, a virtual thread **blocking** does not mean **pinning the carrier**, and `synchronized` no longer inherently causes the monitor pinning that JEP 491 resolved in JDK 24. Diagnosis should rely on the actual runtime version, `jdk.VirtualThreadPinned` (especially `pinnedReason`), thread dumps, scheduler metrics, and external wait times. Fixing the true root cause — native/VM pinning, monitor contention, pool saturation, CPU, or I/O — is far more effective than swapping locks or raising carrier counts out of habit.
