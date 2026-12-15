# Relationship Between Handshakes, Safepoints, and Application Latency in HotSpot

*Java 10 Context — Thread-Local Handshakes. This Knowledge article focuses on JEP 312's **Thread-Local Handshakes**, their difference from **global safepoints**, effects on latency and the p95/p99/p99.9 tail, and verification on current HotSpot. Core knowledge still applies on Java 17+, Java 21, and Java 25; examples use `javac --release 17` and do not rely on removed features.*

## 1. Short Answer: A Handshake Is Not a Global Safepoint

Before thread-local handshakes existed, many HotSpot maintenance/state-inspection operations needed to ask all relevant Java threads to reach a **global safepoint**. During that interval, threads executing Java had to reach a safe state so the VM could perform the globally scoped operation.

**JEP 312 (Java 10)** added infrastructure for HotSpot to ask one or more **specific JavaThreads** to execute an internal callback at a safe state, **without necessarily bringing the entire VM into a global safepoint**. Non-target threads can continue running; the target thread resumes work once the handshake for it completes.

This helps narrow the stop scope when a VM operation only needs to inspect a single thread. However, you must never draw these false conclusions:

- Java 10+ **no longer has global safepoints**.
- A handshake **pauses no** threads at all.
- All GC, deoptimization, class unloading, or stack tracing operations moved to thread-local handshakes.
- Applications will automatically see lower p99/p99.9 across **all workloads**.
- There is a public Java API `handshake(thread)` to control this mechanism directly.

**More accurately:** handshakes help HotSpot reduce operations needing global coordination **when the VM operation can be executed per thread**. Global safepoints still exist for operations requiring JVM-wide consistent state, and actual latency still depends on GC, scheduler, lock contention, JNI/native, system resources, and workload.

## 2. Background Concepts: JavaThread and Safepoint

### 2.1. `JavaThread` in HotSpot

`java.lang.Thread` is a language-level object. HotSpot has an internal `JavaThread` structure representing a Java execution thread at the VM layer. When this article says "a handshake runs on a thread," that refers to **HotSpot infrastructure**, not a promise that every `Thread` property or every Java virtual thread has an independent OS thread object.

Internal coordination mechanisms use safe states, checkpoints (*safepoint polling*), and relationships between threads executing Java and the VM. Details such as poll placement, VM-thread assistance, and native/JNI conditions depend on implementation and version.

### 2.2. What is a safepoint?

A **safepoint** is a state/point where HotSpot has sufficient safe information to execute certain operations on Java execution state. With a **global safepoint**, the VM coordinates relevant Java threads to reach a safe state before running a globally required VM operation.

The term "stop-the-world" (STW) is often used to describe the period when Java mutator threads halt normal progress during certain GC phases or VM operations. **STW should not be understood as freezing every OS thread in the process**: native, daemon/VM internal threads, and already-safe states follow different coordination rules.

Examples that may require a global safepoint depending on GC/VM implementation:

- GC phases requiring mutators to pause, as part of the collection process.
- Certain operations handling class structures, stacks, metadata, or global VM operations.
- Certain forms of thread dumps or coordination depending on specific implementation.

**Not every GC phase is global STW**, especially with concurrent collectors. Check logs for the exact GC and exact JDK.

### 2.3. What is a thread-local handshake?

A thread-local handshake is HotSpot infrastructure that executes an internal callback/operation **pertaining to each target thread** when that thread's state is suitable. Targets can be one thread or a set of threads.

- The VM requests a handshake with target thread(s).
- A target thread can self-process upon reaching a poll, or the operation can be performed with VM-thread assistance when the target is in an appropriately safe state.
- Once the operation for that thread completes, the thread can continue **without being forced to wait for all other threads to exit a global safepoint**, provided the specific VM operation needs no other global coordination.
- Threads outside the target set do not have to stop solely for this handshake.

This is not an arbitrary "pause" command like historical `Thread.suspend()`, nor an application synchronization mechanism replacing `Lock`, `CountDownLatch`, `volatile`, or the Java Memory Model.

## 3. Timeline Diagrams: Global Safepoint vs. Handshake

### 3.1. Global safepoint

~~~text
Time →
Thread A:  run ──────┐ [paused] ┌────── run
Thread B:  run ─────┐│ [paused] │┌───── run
Thread C:  run ────┐││ [paused] ││┌──── run
                   ↓↓↓          ↑↑↑
VM:             sync  →  global op  →  resume
~~~

Explanation:

1. The VM signals a global safepoint request.
2. Relevant Java threads move to a safe state; they do not necessarily arrive at the same instant.
3. Once sufficiently coordinated, the VM executes the global operation.
4. The VM ends the safepoint, and Java threads can resume.

One slow-responding thread or a complex JNI/native situation can lengthen the **reaching safepoint** phase. Once the global safepoint is established, **at safepoint** duration depends on the operation such as GC.

### 3.2. Handshake targeting only one thread

~~~text
Time →
Thread A:  run ────────────────────────────────── run
Thread B:  run ──[safe point: callback]────────── run
Thread C:  run ────────────────────────────────── run
VM:              request B → callback B completes
~~~

For an operation targeting thread B, the VM may not need to stop A and C. B's latency can still include time to reach a safe state and execute the callback, yet the impact scope is smaller than a global stop in suitable cases.

### 3.3. Handshake with multiple threads

A handshake operation can target **multiple threads**. Threads can process callbacks at different times and continue after their own part finishes; this differs from forcing everyone to stand still simultaneously at a global safepoint. Even so, if the overall workload or VM operation needs extra coordination, observable cost can still exist.

**Do not conclude "handshakes always run completely asynchronously."** Synchronous/asynchronous operations exist depending on infrastructure and VM release; callbacks require safe conditions, and the requester may have to wait for completion.

## 4. Why Does Java 10 (JEP 312) Matter?

JEP 312 **Thread-Local Handshakes**, implemented in JDK 10, aimed to provide a cheaper, selective way to execute operations on Java threads without reaching a global VM safepoint every time.

Key points:

- JEP 312 is a **JVM/HotSpot change**; it does not extend Java syntax or add a public method for developers to manually invoke handshakes.
- Handshake infrastructure opens the door to moving **eligible** VM operations that previously needed global scope onto target threads where appropriate.
- **Not every VM operation can move**: if an operation needs globally consistent state, a global safepoint is still needed.
- The potential benefit is **reducing the count or scope of global pauses** for certain internal tasks, not guaranteeing a reduction in total application CPU time.

Historical articles often mention **biased-lock revocation** as a beneficiary. However, biased locking has been deprecated/removed in modern HotSpot; **do not use enabling/disabling biased locking or legacy flags as practical advice today**. What remains valuable is the *per-thread VM operation* model and how to observe it.

## 5. Three Latency Concepts That Must Be Separated

When requests appear slow, there are at least three distinct things:

| Aspect | Question | Observation tools |
| --- | --- | --- |
| **Application latency** | How long did the request/task take from the user's perspective? | Server metrics, tracing, p50/p95/p99 |
| **Global safepoint pause** | How long did HotSpot halt Java mutator progress for a VM operation? | `-Xlog:safepoint=info`, JFR safepoint events |
| **Thread handshake cost** | How long did a target thread spend coordinating/executing a handshake? | `-Xlog:handshake=info` if the VM logs that operation, suitable profilers |

Additionally, **GC pauses** are one cause category of global stops, not synonymous with all safepoints. A safepoint named `ThreadDump` may be unrelated to GC; a GC can have many concurrent phases and a few STW phases.

### 5.1. Request latency does not equal the sum of all safepoints in the JVM

Suppose a safepoint lasts 8 ms, yet a request already finished before the safepoint occurred. That request **does not magically gain 8 ms**.

To evaluate latency impact, inspect **temporal overlap**:

~~~text
Request X:    |---------- 20 ms ----------|
Global STW:               |--- 8 ms ---|
Request Y:    |-- 3 ms --|
~~~

In this illustration, X can be affected by STW if X's execution thread needed progress during that interval; Y finished earlier and is unaffected by this pause. Actual impact also depends on scheduling, other overlapping work, and queueing; **do not blindly add event durations onto every request** without correlation.

### 5.2. Handshakes narrow impact scope, not eliminate cost

For an operation targeting worker B, thread B may still have to pause long enough for internal processing. A request running on B may see increased latency, while requests on A/C continue.

If the entire program is bottlenecked on CPU, locks, or I/O, selective handshakes **do not solve those bottlenecks**. They only reduce the need to pause **unrelated threads** during certain VM operations.

### 5.3. Tail latency is sensitive even when mean duration is small

An 8 ms event may barely shift the mean across millions of requests, yet can push several requests into p99 or p99.9 if the event overlaps a critical path. Thus **latency distribution** must be measured, not just "average JVM startup" or a single request.

Impact still depends on:

- Frequency and duration of pauses/handshakes.
- Number of concurrent in-flight requests.
- Scheduler and queueing behavior.
- Heap/GC algorithm, allocation rate, and pressure.
- Thread pool saturation.
- Actual overlap with requests.
- Product deadline/SLA/SLO thresholds.

## 6. Three Phases in Safepoint Logs and How to Read Them

In a current HotSpot build, logs may contain fields:

~~~text
Safepoint "G1CollectFull",
  Reaching safepoint: ... ns,
  At safepoint: ... ns,
  Leaving safepoint: ... ns,
  Total: ... ns
~~~

Exact values depend on the run. Read each part as follows:

1. **Reaching safepoint:** time coordinating to bring relevant Java threads to a safe state.
2. **At safepoint:** time spent executing the operation once the safepoint is reached.
3. **Leaving safepoint:** time leaving the safepoint / letting threads resume per implementation.
4. **Total:** total time recorded by HotSpot for that event.

Field names, granularity, and precision can vary across JDKs. Never assume all of `Total` is "GC execution time," because non-GC safepoint operations exist as well as synchronization/exit overhead.

### 6.1. Time to safepoint (TTSP)

**TTSP** commonly refers to the time from requesting a global safepoint until threads coordinate to the required state. If one thread takes a long time to respond:

- Total safepoint time can be long even if the VM operation itself is short.
- Other threads may already be stopped waiting.
- Request tail latency can increase.

Do not attribute every high TTSP to "slow GC algorithm": separate the reaching phase from the at-safepoint phase first. JDK, native/JNI sections, and scheduling can all play a role.

### 6.2. Time at safepoint

High `At safepoint` can stem from a global VM operation like a GC phase taking substantial time. GC logs, heap occupancy, allocation rate, and collector type help pinpoint the cause.

If reaching is tiny while `At` is large, optimizing polls/handshakes **will not solve GC execution time**.

### 6.3. Very short events can still be worth observing

JFR or logs may use different thresholds. An event shorter than the default threshold may not appear in a recording, which does not mean it never happened. When investigating micro-pauses, use suitable JFR settings and weigh data-collection overhead.

## 7. In Which Operations Can Thread Handshakes Appear?

VM operations concerning a single thread's state can leverage handshakes when HotSpot's implementation supports it. Examples:

- Capturing stack info of a single thread for diagnostics.
- Certain VM operations needing coordinated handling of target thread state.
- Internal runtime, profiling, or thread-state maintenance mechanisms in specific JDK builds.

**There is no Java SE guarantee that `Thread.getStackTrace()` must use a thread-local handshake.** That is an observation **in a specific HotSpot build**. Other VMs or versions may implement it differently.

Conversely, a full thread dump may require a global safepoint in some HotSpot versions. That too **is not a fixed contract across all JDKs and all dump APIs**.

### 7.1. Distinguish from TLS/HTTP handshakes

The word "handshake" in this topic **is not** a TLS handshake (`SSLSocket`, HTTPS) or network protocol handshake. `-Xlog:handshake` logs concern **JVM thread-local handshakes**. Do not use `-Djavax.net.debug=ssl:handshake` to investigate JEP 312 issues; that flag belongs to TLS/JSSE.

### 7.2. Distinguish from Java monitors/locks

Threads waiting on `synchronized`, `ReentrantLock`, or `Thread.sleep` can cause application latency yet are not thread-local handshakes themselves. JFR `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark`, and `jdk.ThreadSleep` help investigate those states. Do not lump everything with "thread" in its name into safepoints.

## 8. Runnable Example on Java 17+: Handshake and Safepoint Logs

This lab uses two worker threads, runs several diagnostic operations, issues an illustrative GC request, and verifies workers still terminate cleanly.

**Explicit limitation:** the program uses public Java APIs to **create scenarios that can cause HotSpot to perform handshakes or safepoints**. It **does not** directly call a public handshake API (as none exists). We rely on **actual logs from the test JDK** to observe which mechanism the VM used in that run.

### 8.1. Complete program

~~~java
// File: SafepointHandshakeDemo.java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public final class SafepointHandshakeDemo {
    private static final AtomicBoolean RUNNING = new AtomicBoolean(true);
    private static final AtomicLong PROGRESS = new AtomicLong();

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch ready = new CountDownLatch(2);
        Runnable busy = () -> {
            ready.countDown();
            while (RUNNING.get()) {
                PROGRESS.incrementAndGet();
            }
        };

        Thread first = new Thread(busy, "worker-one");
        Thread second = new Thread(busy, "worker-two");
        first.start();
        second.start();

        try {
            ready.await();
            System.out.println("workers ready = "
                    + (ready.getCount() == 0));
            Thread.sleep(100);

            System.out.println("worker stack visible = "
                    + (first.getStackTrace().length > 0));
            System.out.println("all thread stacks visible = "
                    + !Thread.getAllStackTraces().isEmpty());

            // Demo only: may trigger a Full GC in default HotSpot.
            System.gc();
            System.out.println("explicit GC requested = true");
            Thread.sleep(100);
        } finally {
            RUNNING.set(false);
            first.join();
            second.join();
        }

        System.out.println("workers terminated = "
                + (!first.isAlive() && !second.isAlive()));
        System.out.println("workers made progress = "
                + (PROGRESS.get() > 0));
    }
}
~~~

**Why use `AtomicBoolean` and `AtomicLong`?**

- `RUNNING` is a stop signal safely visible between workers and the main thread.
- `PROGRESS` records worker activity without a data race.
- `CountDownLatch` lets the main thread know both workers started their loops.
- `finally` ensures stopping/joining workers even if an exception occurs mid-way.
- `Thread.getStackTrace()` and `Thread.getAllStackTraces()` are diagnostic operations; do not call them continuously on latency-sensitive request paths.

The app uses two brief CPU-active loops to keep some Java threads executing. Never use busy-spin loops like this in production; it serves a short test intentionally consuming CPU for VM observation.

### 8.2. Compile

~~~bash
javac --release 17 SafepointHandshakeDemo.java
~~~

The program uses Java 17 and earlier APIs, requiring no external libraries.

### 8.3. Run with Unified Logging on HotSpot

~~~bash
java -Xlog:handshake=info,safepoint=info,gc=info SafepointHandshakeDemo
~~~

On Windows PowerShell, a similar one-line command can be run, quoting the flag if the shell interprets special characters:

~~~powershell
java '-Xlog:handshake=info,safepoint=info,gc=info' SafepointHandshakeDemo
~~~

This option uses three **HotSpot log tags**:

- `handshake`: thread-local handshake operations logged by the VM.
- `safepoint`: global safepoints recorded by the VM.
- `gc`: GC information, helping correlate GC safepoints with collector activity.

**There is no guarantee every operation produces a log line or identical message names across all JDKs.** If the VM is a non-HotSpot implementation, `-Xlog`/tags may be unsupported; check `java -Xlog:help`.

### 8.4. Verified application stdout

Separating application-printed lines (omitting `[info][...]` JVM lines), a run on **HotSpot JDK 24, compiled with `--release 17`** produced:

~~~text
workers ready = true
worker stack visible = true
all thread stacks visible = true
explicit GC requested = true
workers terminated = true
workers made progress = true
~~~

Each line describes **a program check result**, not latency numbers. Boolean values conveniently confirm the example executed properly, instead of hardcoding CPU/JDK-dependent durations.

### 8.5. Real VM logs — reading by meaning

The same test run produced three characteristic markers; the example below keeps only key fields:

~~~text
[info][handshake] Handshake "GetStackTraceClosure", Targeted threads: 1, ...
[info][safepoint] Safepoint "ThreadDump", ... Reaching safepoint: ... ns, At safepoint: ... ns, ...
[info][safepoint] Safepoint "G1CollectFull", ... Reaching safepoint: ... ns, At safepoint: ... ns, ...
~~~

These three lines are **abbreviated with variable parts omitted**, not verbatim output for exact string matching; real logs include uptime, durations, and dynamic metadata. In the actual run:

- `first.getStackTrace()` triggered `GetStackTraceClosure` with **Targeted threads: 1** under tag `handshake`.
- `Thread.getAllStackTraces()` was handled by HotSpot via global safepoint `ThreadDump` in that test case.
- `System.gc()` caused the default G1 collector to trigger global safepoint `G1CollectFull` in that run.

**Very important:** Those mappings are **observations of HotSpot/JDK 24**, not Java SE standard requirements. GC may differ, `System.gc()` may be ignored/configured differently, and other implementations may not use a `ThreadDump` global safepoint for the same API.

### 8.6. Key takeaway

Within **the same JVM**, a request targeting **one thread** can use a handshake, while a request needing state across **multiple threads** may need a global safepoint. Meanwhile, GC still has its own safepoints.

Hence the claim "JEP 312 replaced all safepoints" is refuted by this very example: both handshake logs and safepoint logs can appear in the same program.

## 9. Can Latency Be Predicted from This Demo?

**Do not use this demo's runtime to claim a p99 improvement.** It demonstrates **observable mechanisms**, not a handshake benchmark.

Why:

1. Two workers may run on different CPU cores or share contended resources.
2. JVM startup/JIT warmup, GC, OS scheduler, and machine state alter timings.
3. `System.gc()` is a manual intervention, unrepresentative of real application GC frequency.
4. `Thread.getStackTrace()` is a public diagnostic call; VM implementations can change underlying mechanisms.
5. Short app loops do not represent multi-request systems, network/DB I/O, and queue delays.
6. A handshake log with small completion time **cannot** be mapped directly into a proportional per-request increase.

The demo is great for **learning and log verification**, insufficient for production performance claims. Measuring tail latency requires standardized workloads, metrics, and comparison methodology.

## 10. Guide to Reading `-Xlog:safepoint` Logs to Find Pause Causes

JDK 17+ `java` documentation supports unified logging:

~~~bash
java -Xlog:safepoint=info MyApp
~~~

Or combined with GC:

~~~bash
java -Xlog:safepoint=info,gc*=info MyApp
~~~

If more detail is needed during a brief investigation:

~~~bash
java -Xlog:safepoint*=debug,gc*=info MyApp
~~~

The `*` in unified logging selects tag sets containing the requested tag, whereas `+` selects an exact combined tag set. Check `java -Xlog:help` before enabling in production to avoid excessive logs or picking the wrong scope.

### 10.1. Aligning the time axis

When investigating a p99 request spike:

1. Obtain exact request timestamps from service tracing/metrics.
2. Obtain safepoint logs on the same time base and convert epoch/uptime per logging config.
3. Check whether a slow request **overlaps** a real global safepoint.
4. Distinguish `Reaching`, `At`, and `Leaving`.
5. Combine GC logs, JFR, and thread stacks to find root causes.
6. Use multiple requests/samples to avoid concluding from a single isolated event.

**Do not sum all safepoint durations in 1 minute, divide by request count, and declare that as per-request latency.** Events can overlap many requests, few requests, or none at all.

### 10.2. Seeing many `Safepoint "G1CollectFull"` entries

Inspect causes of explicit GC, memory pressure, allocation rate, heap sizing, collector configuration, and Full GC frequency. **Do not blindly disable GC or switch collectors solely because safepoints appear**: that can affect correctness/heap safety and introduce new problems.

### 10.3. Unusually long Reaching safepoint

Investigate:

- Which thread is struggling to reach a safe state per logs/tracing?
- Are there native/JNI critical regions, blocking, or unusual scheduling?
- Is there a VM operation genuinely requiring a global safepoint?
- Were there recent changes to JIT, CPU load, or agents/profilers?

**Never assert a cause from a single counter alone**. Correlate thread info, VM operations, and workload.

### 10.4. Handshake log has no lines

Not seeing `[handshake]` **does not prove handshakes are disabled**. Either no operations logged at that level occurred, the JDK/implementation differs, or thresholds/log options differ.

Do not use experimental/historical flags that disable handshakes or safepoints as a "tuning trick" without understanding the exact JVM and constraints. On modern JDKs, prioritize **observation** and removing real bottlenecks first.

## 11. Java Flight Recorder (JFR): Measuring Beyond Logs

Unified logs work well for seeing safepoint/handshake events when emitted by the VM. **JFR** helps investigate application-level causes in parallel:

- `jdk.SafepointBegin` and related safepoint events when enabled.
- `jdk.ExecuteVMOperation` to correlate VM operations.
- GC pause/heap events to assess collections.
- `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`.
- `jdk.ThreadPark`, `jdk.ThreadSleep`.
- I/O events such as `jdk.SocketRead` or `jdk.FileRead`.
- CPU method sampling/profiling if appropriate for the workload.

Event names, fields, default enabled states, and thresholds can differ across JDKs/releases/settings. **An absent event does not necessarily mean it never occurred**.

### 11.1. Capturing a JFR recording on JDK 17+

~~~bash
java -XX:StartFlightRecording=filename=run.jfr,settings=profile,dumponexit=true MyApp
~~~

After the application finishes:

~~~bash
jfr summary run.jfr
jfr print --events jdk.SafepointBegin,jdk.ExecuteVMOperation run.jfr
~~~

Commands use the `jfr` tool bundled with the JDK. For this article's demo, replace `MyApp` with `SafepointHandshakeDemo`. JFR writes the file when the recorder runs and the VM exits cleanly.

**There is no guarantee a short recording captures enough safepoint events**: templates have thresholds, and operations may be too brief. When high resolution is needed, tune JFR configuration carefully and measure overhead. Do not enable all low-threshold events on high-traffic production systems for long periods just to "have enough data."

### 11.2. Event `jdk.SafepointLatency` since JDK 25

JDK 25 includes **JEP 518 — JFR Cooperative Sampling** and the **`jdk.SafepointLatency`** event. It measures **the delay for a thread to reach the next safepoint poll after an asynchronous sampling request**, aiding understanding of safepoint sampling characteristics; it is **not** synonymous with the total duration of a global STW pause.

On **JDK 25+ supporting the event**, it can be enabled:

~~~bash
java -XX:StartFlightRecording:jdk.SafepointLatency#enabled=true,filename=run.jfr MyApp
jfr print --events jdk.SafepointLatency run.jfr
~~~

**Do not hand this command to JDK 17 as an event guaranteed to exist.** It is a newer JFR addition, not a JEP 312/Java 10 API. Before using it, confirm the event is provided by the runtime and matches your deployed JDK's JFR settings.

### 11.3. Reading JFR to distinguish causes

If a request is slow, compare events:

- Did safepoints/GC overlap in time?
- Was the thread waiting on a monitor or parked?
- Was there a long `SocketRead`/`SocketWrite`?
- Was CPU continuously runnable?
- Did you expect a thread-local handshake yet logs showed a global VM operation?

From there, form a hypothesis, change **one variable**, and re-measure. Never blame safepoints when evidence points only to waiting on a DB or lock.

## 12. Multi-Threaded Applications: How Do Handshakes Help Tail Latency?

Suppose a service has 32 worker threads handling requests. A VM operation only needs to check the state of worker `T7`.

**If a global safepoint is required** for that operation, other Java workers can experience a simultaneous pause. When many requests overlap the pause, a batch of requests can suffer latency spikes.

**If the operation can use a thread-local handshake targeting T7**, workers T1–T6 and T8–T32 can keep running. Only T7 and related infrastructure overhead must coordinate in that operation. This creates the **opportunity** to reduce the number of affected requests and the breadth of "stop-the-world."

However, do not deduce a fixed formula:

~~~text
New P99 = Old P99 - duration of each global safepoint
~~~

That formula is wrong because:

- Not every former global safepoint was converted to a handshake.
- Requests may not overlap those events.
- Workloads have many other latency sources.
- Schedulers, lock contention, heap pressure, and thread pools interact non-linearly.
- Handshakes still incur cost on the target thread, potentially slowing requests on T7.

**Proper evaluation is an A/B experiment** on the same runtime/workload and SLO targets, not taking theoretical gains as measurements.

### 12.1. Example p99 measurement strategy

Prepare a load scenario with:

~~~text
Target RPS:        fixed or controlled levels
Concurrency:       matching real traffic
Warmup:            long enough to minimize JIT/startup skew
Measurement window:long enough for meaningful sample size at p99.9
Metrics:           p50 / p95 / p99 / p99.9 + timeout/error rate
VM signals:        safepoint events, GC pauses, handshake logs, CPU load
Environment:       identical JDK/build, CPU, heap, container resources
~~~

Reports should include sample sizes and confidence/variance, not just a single percentile value. At p99.9, **low sample size** makes conclusions very weak.

## 13. GC Still Plays an Independent Role in Latency

Thread-local handshakes do not replace the garbage collector and do not make every GC phase concurrent.

Different collectors have different profiles:

- Some collectors have significant STW phases.
- Some collectors aim to perform most work concurrently with Java mutators.
- Some phases still require stops/coordination, depending on GC type, JDK, and configuration.

Points to remember:

1. **A global safepoint can be caused by GC, yet is not necessarily GC.**
2. **A GC cycle can consist of multiple phases**, not a single safepoint.
3. **Thread-local handshakes do not promise eliminating all GC pauses.**
4. **JFR/GC logs** allow correlating exact causes instead of guessing from terminology.

For instance, if a JDK is configured to ignore `System.gc()`, the demo may not produce `G1CollectFull`. In that case **do not modify production code to force a Full GC just to observe safepoints**; use a sensible test workload or read real events emitted by the application.

## 14. Safepoint Polling and Thread Responsiveness

Both handshakes and global safepoints involve how the VM detects that a thread is in a safe state. The JIT compiler can insert safepoint polls in code execution paths, and moving from Java into native/blocked states follows different rules.

This explains why:

- A thread needs **time to reach an appropriate point**.
- An operation targeting one thread can still be delayed by that thread's own state.
- A thread in a VM-safe state can be processed differently from one continuously executing bytecode/JIT-compiled Java.
- Poll placement and HotSpot mechanisms can improve across JDK releases.

**Do not** advise developers to insert countless `Thread.yield()`, `Thread.sleep(0)`, or `System.gc()` calls to "create safepoints." Those calls are not reliable fixes for TTSP and can degrade performance or introduce side effects. Rather, observe symptoms and root causes via VM logs/profiling.

### 14.1. Native / JNI thread caveat

A thread in a JNI critical region or special native state can affect how the VM obtains safe state and coordination time. There is no simple rule "native always blocks global safepoints" or "native never causes delays."

Use `safepoint` logs, VM-level diagnostics, and native stack info where appropriate; avoid inferring from Java's `Thread.State` alone whether a thread is "at a safepoint" or "not at a safepoint."

## 15. How to Distinguish Three Practical Situations

| Observation | Possible interpretation | Verification step |
| --- | --- | --- |
| Log `Handshake "...", Targeted threads: 1` | VM operation selected one target thread | Cross-check operation name and workload; do not treat as global STW |
| Log `Safepoint "ThreadDump"` | In that runtime, VM created a global safepoint for a thread dump | Check frequency/duration and caller |
| Log `Safepoint "G1CollectFull"` | Full GC on G1 triggered a global safepoint | Check GC cause, heap/allocations |
| Long `Reaching` safepoint | Threads slow to reach safe state or scheduling issue | Use JFR, threads, JNI/VM logs |
| Long `At` safepoint | Long STW VM operation/GC phase | Check GC/VM operation details |
| Long handshake completion time | Target/VM coordination incurred cost | Investigate target and frequency; do not immediately blame GC |
| p99 spikes yet safepoint logs are short | Could be queues, locks, I/O, CPU, downstream | Check distributed tracing/JFR contention |
| No handshake logs | No concrete evidence of logged handshakes yet | Check log level, workload, JDK; do not assert disabled |
| JFR shows long `ThreadPark` events | Thread parked/waiting, not necessarily safepoint | Check stack, lock, caller |
| GC pauses dropped yet p99 remains high | One cause reduced, another bottleneck remains | Plot timeline by request and event times |

**Measurement warning:** event/log names can change across implementations. This article uses **HotSpot JDK 24** examples and Java 17/25 docs; never write production alerts tied verbatim to a single log string from one JDK without upgrade testing.

## 16. Handshakes and Virtual Threads on JDK 21+

JDK 21 standardized **virtual threads** via JEP 444. An application can have vast numbers of virtual threads executed by a pool of platform/carrier threads. Never equate:

~~~text
1 virtual thread == 1 OS thread == 1 HotSpot JavaThread
~~~

That statement is false under the virtual-thread scheduling model.

JEP 312 describes **HotSpot JavaThread infrastructure**. How VM operations, stack walking, carrier threads, and virtual-thread continuations interact is an implementation detail that can evolve across JDKs. When measuring latency for virtual-thread applications:

- Measure request/task latency according to the application's actual concurrency structure.
- Separate pinning/blocking, scheduling, and queueing from safepoints/handshakes.
- Use version-matched JFR/VM logs.
- Do not treat a handshake event targeting "one JavaThread" as proof it affects only one **logical virtual-thread request** in all cases.

**Do not** use historical biased locking / `Thread.suspend` examples in place of the current concurrency model.

## 17. Practical Optimization When Latency Is High

### 17.1. Step 1: Confirm the symptom

Record a baseline with request latency percentiles, throughput, errors/timeouts, CPU, heap, GC, safepoints, and thread-level contention. If the application is healthy, there is no reason to tweak VM flags yet.

### 17.2. Step 2: Categorize latency

- Do GC/VM global pauses overlap request windows?
- Are threads running or waiting for CPU?
- Monitor/lock contention?
- Network/DB/I/O?
- Thread pool/queue saturation?
- JVM/JIT warmup or dynamic classloading?

There is no single "magic JVM flag" that cures everything.

### 17.3. Step 3: Check if thread-local operations are involved

Enable appropriate `handshake` logging, identify corresponding operations and durations. If the VM already uses handshakes for a task, altering code merely to "turn on handshakes" usually makes no sense.

### 17.4. Step 4: Reduce proven root causes

Examples:

- If Full GCs are frequent: inspect allocation rate, heap sizing, collector, and explicit GC configuration.
- If blocking: reduce lock contention or improve synchronization design.
- If network: check downstream latency, connection pools, and timeouts.
- If thread-dump VM operations are invoked constantly: check monitoring/profilers and diagnostic request frequency.
- If safepoint reaching is long: analyze specific threads/JNI/VM operations.

**Do not disable observability/diagnostics completely** just to shrink logs; adjust frequency and overhead to operational needs.

### 17.5. Step 5: A/B test and re-verify

Only claim improvements when comparing equivalent environments with repeated runs and objective metrics. When upgrading JDK, GC, or profiler, re-run baselines because VM mechanisms may have changed.

## 18. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Java 10 removed global safepoints." | No. JEP 312 added per-thread handshake capability. |
| "Handshakes never pause anything." | The target thread may need to coordinate/execute callback at a safe state. |
| "All GCs are thread-local." | No; global safepoints and STW phases still exist. |
| "Any thread dump is a global safepoint." | Depends on API, JDK, and implementation; verify with logs. |
| "`Thread.getStackTrace()` is guaranteed by Java SE to use JEP 312." | No; its using a handshake in JDK 24 is just an observation. |
| "Seeing a handshake log means every thread stopped." | No; the log may target a single thread. |
| "A global safepoint freezes all OS threads." | It coordinates Java mutator states; VM/native internal states have separate details. |
| "TTSP and GC time are equal." | Reaching safepoint differs from time at safepoint and GC phases. |
| "An 8 ms safepoint slows every request by 8 ms." | Only requests whose critical paths overlap the pause can be directly impacted; queueing also matters. |
| "Handshakes automatically lower p99 for all workloads." | Only potentially narrows scope of certain operations; must benchmark. |
| "`System.gc()` always triggers a Full GC." | Depends on GC/JVM flags; use only as controlled demo intervention. |
| "`-Djavax.net.debug=ssl:handshake` inspects JEP 312." | That is TLS handshake, not JVM thread handshake. |
| "Enabling `-Xlog:handshake` alone measures all request stalls." | Must combine request tracing, GC, JFR, and contention. |
| "Missing JFR event means zero safepoints." | Thresholds/recording settings can filter events. |
| "`jdk.SafepointLatency` existed since Java 10." | Newer event in JDK 25/JEP 518; not synonymous with total STW pause. |
| "Adding `Thread.yield` always fixes TTSP." | No guarantee; often adds noise or hurts performance. |
| "Biased-lock tuning is modern advice for handshakes." | Historical context only; avoid applying legacy flags in current Java. |
| "Each virtual thread is a handshake-targeted OS thread." | Virtual threads do not map 1-to-1 to OS threads. |
| "Seeing no STW in GC logs means no stalls in the application." | Locks, I/O, CPU, scheduling, and other VM operations can still cause delays. |
| "A JDK 24 run result is a Java SE contract." | Internal implementation and log formats can change. |

## 19. Exercises with Answers

### Exercise 1 — Core difference

**Question:** How do a global safepoint and a thread-local handshake differ?

**Answer:** A global safepoint must coordinate all relevant Java threads to execute a global VM operation; a handshake can target one or a subset of threads in a safe state without requiring the entire VM to stop simultaneously.

### Exercise 2 — JEP and release

**Question:** Which JEP introduced thread-local handshakes and starting in which JDK?

**Answer:** **JEP 312**, integrated in **JDK 10**. It is a VM-internal enhancement, not new Java syntax.

### Exercise 3 — Public API

**Question:** Does Java have a public `Thread.handshake()` for developers to request directly?

**Answer:** No such public Java SE API exists. The JVM executes handshakes internally for implemented operations.

### Exercise 4 — Stopping one thread

**Question:** A VM operation only needs thread B's state. Why is a handshake beneficial?

**Answer:** It can complete on B without forcing A/C to stand still in a global safepoint, narrowing the blast radius.

### Exercise 5 — GC still has safepoints

**Question:** With handshakes available, can all global safepoints be removed?

**Answer:** No. Operations requiring global consistency, including certain GC phases, can still require global safepoints.

### Exercise 6 — Handshake log

~~~text
Handshake "GetStackTraceClosure", Targeted threads: 1
~~~

**Question:** Can we conclude every worker suffered STW?

**Answer:** No. The log shows one target thread for that handshake. Checking whether a global safepoint happened requires inspecting separate safepoint logs.

### Exercise 7 — Safepoint log

~~~text
Safepoint "G1CollectFull", Reaching safepoint: ..., At safepoint: ...
~~~

**Question:** Which phase relates to coordinating toward a safe state?

**Answer:** **Reaching safepoint**. **At safepoint** is the phase in safepoint state executing the operation; do not conflate the two.

### Exercise 8 — Observation in JDK 24

**Question:** In the tested demo, which mechanisms did `first.getStackTrace()` and `Thread.getAllStackTraces()` use?

**Answer:** The HotSpot JDK 24 test showed a 1-thread `GetStackTraceClosure` handshake and a `ThreadDump` global safepoint respectively. This is an implementation observation, not an API contract.

### Exercise 9 — Request not overlapping pause

**Question:** A 10 ms safepoint occurs after a request already finished. Do you automatically add 10 ms to that request?

**Answer:** No. Temporal/critical-path correlation is required.

### Exercise 10 — p99

**Question:** Why can reducing some global safepoints help tail latency more than the average?

**Answer:** Short yet simultaneous pauses can push a subset of requests into the tail, while the average across large request volumes changes little. Real results depend on workload and must be measured.

### Exercise 11 — Long Reaching safepoint

**Question:** Reaching is 20 ms, at-safepoint is 1 ms. Can we state GC work definitely took 21 ms?

**Answer:** No. 20 ms is coordination time, and 1 ms is time at safepoint for the VM operation; inspect the operation and causes of reaching time.

### Exercise 12 — Handshake with no logs

**Question:** Not seeing `[handshake]` means JEP 312 is disabled?

**Answer:** Insufficient data. Maybe no operation logged at the selected level occurred, or the JDK logs differently. Check `java -Xlog:help` and test conditions.

### Exercise 13 — JFR event

**Question:** Is `jdk.SafepointLatency` in JDK 25 the total STW time of a global safepoint?

**Answer:** No. The event measures delay for a thread to reach a poll after an async sampling interrupt (JEP 518), distinct from total global pause time.

### Exercise 14 — ThreadPark

**Question:** A request is slow because a thread was parked for 500 ms. Is this definitely a safepoint?

**Answer:** No. Parking can stem from synchronization, waiting on a queue, or a condition; inspect JFR/thread stacks.

### Exercise 15 — System.gc

**Question:** Should `System.gc()` be added to request paths to create safe points?

**Answer:** No. It can cause GC pauses/latency and is not a handshake tuning method.

### Exercise 16 — Biased locking

**Question:** Should historical biased-lock flags be enabled to "benefit from JEP 312" on newer JDKs?

**Answer:** No. That was a historical JEP 312 example; biased locking is no longer a relevant tuning technique in modern HotSpot.

### Exercise 17 — Virtual threads

**Question:** Can each virtual thread on JDK 21 be treated as an individual OS thread getting handshakes?

**Answer:** No. Virtual threads use a different scheduling model; distinguish logical tasks, carrier/platform threads, and VM operations.

### Exercise 18 — Evaluation methodology

**Question:** Is a benchmark measuring only average request time enough to claim JEP 312 improved latency?

**Answer:** No. Measure p50/p95/p99/p99.9, sample size, CPU, GC, safepoint logs, handshake logs, request correlation, and repeated runs.

## 20. Checklist When Reviewing and Investigating Latency

- [ ] Are JDK vendor/version and GC in use known?
- [ ] Are thread-local handshakes distinguished from global safepoints?
- [ ] Is it understood that a handshake target thread still must handle callbacks at a safe state?
- [ ] Have claims that Java 10 eliminated all STW/GC safepoints been avoided?
- [ ] Confirmed that handshakes are HotSpot-internal mechanisms, not thread synchronization APIs?
- [ ] Avoided confusing VM handshakes with TLS handshakes?
- [ ] Recorded p95/p99 and errors/timeouts rather than mean alone?
- [ ] Correlated safepoint timestamps with slow requests?
- [ ] Read full Reaching/At/Leaving and separated TTSP from GC work?
- [ ] Checked `-Xlog:safepoint`, `-Xlog:handshake`, and GC tags on the target runtime?
- [ ] Used JFR to investigate monitors/parks/I/O when safepoints do not explain latency?
- [ ] Noted JFR thresholds/configs that might omit short events?
- [ ] Checked whether global `ThreadDump` or diagnostic calls are invoked too frequently?
- [ ] Controlled profiler/diagnostic overhead and log volume?
- [ ] Avoided using `Thread.yield`/`System.gc` as "TTSP fixes"?
- [ ] Understood JNI/native/scheduler effects on safepoint coordination?
- [ ] Inspected GC phases rather than treating all GC as STW?
- [ ] For virtual threads, distinguished tasks from carrier/platform threads?
- [ ] Checked that `jdk.SafepointLatency` is only supported on JDK 25+?
- [ ] Treated results from one HotSpot JDK as an observation, not a universal Java SE contract?
- [ ] Run benchmarks with real workloads, warmup, and adequate sample counts before concluding?

## 21. Still-Applicable Official Documentation

- [JEP 312 — Thread-Local Handshakes (JDK 10)](https://openjdk.org/jeps/312): motivation for delivering callbacks to specific Java threads without a global VM safepoint, operation model.
- [JDK 17 — `java` launcher and unified logging](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework): `-Xlog` syntax, `safepoint` tag, using `java -Xlog:help`.
- [JDK 25 — `java` launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): continued unified logging support and modern diagnostic options.
- [Oracle JDK 17 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/17/troubleshoot/troubleshoot-performance-issues-using-jfr.html): reading JFR for CPU, monitors, parks, file/socket I/O, and other latency sources.
- [JDK Flight Recorder — `jfr` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): printing event lists, viewing summaries, processing recordings.
- [JEP 518 — JFR Cooperative Sampling (JDK 25)](https://openjdk.org/jeps/518): adds `jdk.SafepointLatency` event regarding delay to poll during async sampling, **distinct** from total STW pause.
- [JDK 25 migration — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms JFR Cooperative Sampling added in JDK 25.
- [JEP 444 — Virtual Threads (JDK 21)](https://openjdk.org/jeps/444): understanding the difference between logical virtual threads and platform/carrier threads.
- [OpenJDK scalability slides — JEP 312 overview](https://cr.openjdk.org/~redestad/slides/openjdk-scalability.pdf): illustration of handshake principle executing per-thread operations where threads complete their own part and continue.

**Remember:** A **global safepoint** coordinates safe state VM-wide for global operations; Java 10's **thread-local handshake** lets HotSpot perform internal operations on **target threads** without necessarily stopping every Java thread. This can reduce widespread pauses and help tail latency for some workloads, **without replacing GC safepoints or guaranteeing p99 always drops**. Use `-Xlog:handshake`, `-Xlog:safepoint`, GC logs, JFR, and request tracing to distinguish actual mechanisms and measure impact, rather than guessing from names.
