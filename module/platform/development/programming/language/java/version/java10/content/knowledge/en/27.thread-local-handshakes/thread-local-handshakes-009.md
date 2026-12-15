# Limits of Inferring Latency Causes Solely from Application Logs When Thread-Local Handshakes Exist

## 1. Context: A Gap in Logs Is Not a Causal Explanation

In a Java application, we sometimes see two log lines for the same request separated by hundreds of milliseconds:

~~~text
2026-11-07T09:00:00.000Z requestId=r-42 step=begin thread=37
2026-11-07T09:00:00.180Z requestId=r-42 step=end thread=37
~~~

We can state: **between these two timestamps, the observed gap is approximately 180 ms**. Yet from those two lines alone, we **do not know** what the thread was doing during those 180 ms.

All of these possibilities must be considered:

- The thread was executing Java or native code and consuming CPU.
- The thread was preempted from CPU by the OS scheduler or container CPU throttling.
- The thread waited on a monitor/lock, `LockSupport.park`, `Thread.sleep`, or a synchronization condition.
- The thread waited on network, database, disk, or another service.
- The JVM was performing a **global safepoint**, such as a stop-the-world GC pause.
- That specific thread experienced a **thread-local handshake** or another VM task.
- The code actually ran fast, while the logging system buffered, delayed, or adjusted timestamps.
- Multiple **simultaneous or overlapping** causes occurred rather than a single cause.

In particular, **you must never conclude "a thread-local handshake caused the 180 ms delay"** merely because you know the app runs on JDK 10+ and see a gap between two log lines.

This article belongs to the **Thread-Local Handshakes** topic of Java 10. The goal is accurately understanding the JVM mechanism and limits of evidence, and then knowing how to measure, correlate, and confirm latency causes using currently supported tools.

## 2. What Actually Is Java 10's Thread-Local Handshake?

### 2.1. JEP 312 provides an internal HotSpot mechanism

**OpenJDK JEP 312 — Thread-Local Handshakes**, integrated since **JDK 10**, enables HotSpot to execute an operation (*callback / VM operation*) involving **one or a group of Java threads** **without forcing** the entire JVM into a **global safepoint**.

Before this mechanism, operations needing to ensure safe thread state might have used a global safepoint, requiring many application threads to coordinate and pause. Thread-local handshakes enable narrower-scoped work, improving scalability and reducing the need for global safepoints for eligible operations.

**Important distinctions:**

- **Global safepoint:** the JVM requires relevant Java threads to reach a safe state for a global task; cases such as stop-the-world GC pause application threads.
- **Thread-local handshake:** the JVM asks an operation to execute with a **target thread** or target group; untargeted threads are not **forced** to wait together as in a global safepoint.
- **Does not mean zero pauses ever:** the target thread may still pause application work briefly to serve the internal operation.
- **Does not mean every handshake is caused by GC:** the mechanism is leveraged by multiple HotSpot components depending on version and JVM activity.
- **Does not mean all global safepoints disappeared:** global tasks still exist on modern JDKs.

JEP 312 is primarily a **JVM infrastructure enhancement**, not a public API like `Thread.handshake()` that ordinary applications call to command handshakes. Never invent examples using a nonexistent Java SE method.

### 2.2. Near-safe-point coordination is not an application schedule

Calling it a *handshake* does not mean the thread performs an HTTP call, TLS handshake, or network communication. Here, it means **coordination between the HotSpot VM and a Java thread** to perform an operation when the thread's state is suitable.

In the implementation, the target thread may handle a request upon reaching a safety checkpoint, or the JVM may perform the operation while the thread is in an appropriate state. Details of poll placement and which tasks moved to handshakes can vary across JDKs/architectures; application developers should not rely on a single internal log string as a Java SE contract.

Conceptual view:

~~~text
Global safepoint (conceptual diagram)
Thread A: --work--| STOP .......... |--work--
Thread B: --work--| STOP .......... |--work--
Thread C: --work--| STOP .......... |--work--
VM:               | global work    |

Thread-local handshake to B (conceptual diagram)
Thread A: --work------------------------------work--
Thread B: --work--| handshake work |----------work--
Thread C: --work------------------------------work--
VM:              | operation on B |

STOP markers only illustrate coordination scope, not exact
timings, implementation, or a promise of no other pauses
occurring concurrently.
~~~

Thus if a request running on thread B is slow, *handshake* may be among hypotheses, yet there must still be **evidence of that operation**, its start/end times, and overlap with the request. JEP 312 only proves **the mechanism can exist**, not that it happened during a specific request.

## 3. What Can Application Logs Prove?

### 3.1. Observed elapsed time differs from CPU execution time

If application code records:

~~~java
long start = System.nanoTime();
doWork();
long durationNs = System.nanoTime() - start;
~~~

`durationNs` is the **elapsed time of that code block** on a monotonic clock used to measure intervals within the same JVM. It can include:

- Actual CPU execution inside `doWork()`.
- Waiting on locks, parks, I/O.
- OS preemption.
- JVM pauses affecting the thread.
- Other waits or measurement overhead inside the span.

It does **not** directly return the thread's **CPU time**. Measuring `180 ms` via `System.nanoTime()` **does not mean the thread held CPU for 180 ms**.

### 3.2. Log timestamps reflect write/observation moments, not CPU sampling data

Example:

~~~text
09:00:00.000 start request r-42
09:00:00.180 finished request r-42
~~~

If both timestamps follow a consistent definition, they help estimate latency between two instrumented points. However:

- Asynchronous loggers can buffer and flush to disk later than event creation.
- Other threads can interleave logs; line order in a file does not always reflect business **happens-before**.
- Wall clocks can be adjusted, and clocks across machines can drift.
- If logging occurs only around large steps, there is no visibility into sub-intervals inside.
- Subtracting a JVM-side log creation timestamp from a centralized log collector's ingestion timestamp is error-prone due to network transfer and buffering.

**Permitted conclusion:** "Request r-42 had a large observed log interval."

**Unsupported conclusions:** "The JVM had a 180 ms thread-local handshake," "GC took 180 ms," "the database caused 180 ms," "the thread burned 180 ms of CPU."

### 3.3. Application logs do not record uninstrumented JVM activity

Even if all Java code paths log at entry/exit, activities such as VM scheduling, safepoint synchronization, GC, native calls, or JVM-internal tasks do not necessarily emit **application logs**.

Absence of `handshake` in app logs **is not** proof of zero handshakes. Conversely, an application method having `handshake` in its name does not prove a HotSpot thread-local handshake.

This is an **instrumentation coverage** issue: application logs primarily answer "what did application code observe?", not "everything the VM did internally."

## 4. Why Does a Log Gap Have Multiple Plausible Explanations?

| Hypothesis | Real-world example | What app logs typically show | Additional data to verify |
| --- | --- | --- | --- |
| CPU-bound code | Parser or algorithm processing excessive data | Begin/end far apart, CPU time unclear | JFR execution samples, thread CPU, profiler |
| Monitor contention | Many requests waiting on one `synchronized` | Logs before and after the locked block | JFR `jdk.JavaMonitorEnter`, thread dumps |
| Condition/park wait | Executor, queue, `CompletableFuture` waiting | A long "wait" step | JFR `jdk.ThreadPark`, stack/queue metrics |
| Database/network wait | JDBC call or HTTP to downstream | "DB begin / DB end" logs far apart | Client metrics, distributed traces, JFR socket events, server logs |
| Blocking I/O | File or socket read/write | Same thread progressing slowly | JFR file/socket events and OS I/O |
| Global STW | GC pause or VM-wide operation | Multiple threads share a log gap | `-Xlog:safepoint`, GC logs, JFR GC events |
| Thread-local handshake | VM operation targeting a specific thread | One thread slows with no app-log reason | VM/JFR/sampling evidence matching **current JDK** |
| OS descheduling | CPU cgroup throttling, overloaded host | End log arrives late | OS scheduler/cgroup/CPU metrics |
| Logging overhead | Slow logger lock/disk, full queue | Missing logs, bursts, or higher latency | JFR monitor/file events, logger queue/drop metrics |
| Non-STW GC or JIT | CPU competition, compilation | Variable latency | JFR/compiler/GC/OS metrics |
| Clock skew | NTP adjustments, multiple hosts | Log lines appear shifted in time | Clock source, monotonic spans, clock-offset metrics |

Causes can be **concurrent**. For instance, a request waiting on a socket during an STW GC might then be delayed by the CPU scheduler. Do not treat overlapping events as "independent slices you can simply sum" into total latency.

## 5. Common Fallacies When Discussing Handshakes

### 5.1. "JDK 10 has thread-local handshakes, so any log gap is a handshake"

**False.** JEP 312 merely provides a mechanism for the JVM to execute per-thread operations without a global safepoint. When a request is slow, probabilities of network, locks, GC, CPU, or OS scheduling depend on the workload and cannot be dismissed just because handshakes exist.

You must confirm an involved handshake, the operation's timing, and that the target thread was indeed the request's thread.

### 5.2. "No GC log means it is definitely a handshake"

**False.** GC logs and handshakes have different coverage. Missing GC logs can mean logging was off, log level insufficient, the event was non-GC, logs were dropped, or clocks were misaligned.

Beyond handshakes, CPU, locks, I/O, scheduler, async logging, and many other factors exist.

### 5.3. "One thread slowed while others were fine, so it must be a per-thread handshake"

**False.** Lock contention, I/O, or CPU scheduling can affect a single thread too. Differences across threads are **a clue about impact scope**, not the identity of the cause.

If **many** requests/threads pause around the same time, that too is merely a hint of a shared task such as a safepoint or shared infrastructure; JVM/OS logs are still needed to confirm.

### 5.4. "Global safepoints and thread-local handshakes are the same"

**False.** Global safepoints coordinate global state; thread-local handshakes can handle a narrower set of threads. Both relate to safe-point mechanisms, yet **their scope and purposes differ**.

Never read a `Safepoint` event in JFR and assume it is a thread-local handshake. Never assume all global safepoints were removed in newer JDKs.

### 5.5. "A JVM log or JFR event overlapping a slow request is absolute causal proof"

**Insufficient.** A VM event overlapping a request increases confidence that they are **related**, yet you must check:

- Which request the target thread actually belonged to.
- Whether the event **actually delayed the thread**, or the request was already waiting on something else.
- How much of the event's duration overlapped the request's duration.
- Whether other events **overlapped**.
- Whether the pattern repeats across similar requests.
- Whether latency changes when controlling workload or altering one variable.

Temporal correlation is **useful evidence**, not enough by itself to quantify *causal contribution*.

## 6. Designing Application Logs for Better Measurement

### 6.1. Record request ID/trace ID and thread identity

Investigative logs should include at least:

- Event creation timestamp with a clearly defined clock.
- `requestId` / `traceId` to correlate steps.
- Specific span or step name: `authorize`, `dbQuery`, `serialize`, etc.
- Thread name/ID via valid APIs for the running JDK.
- Result/duration of the **measured code block**, if available.
- JDK version, service version, instance/container info for cross-host analysis.
- Exception or error status if the step failed.

**Illustrative** example, not a mandatory structured schema:

~~~text
ts=2026-11-07T09:00:00Z trace=t42 span=db thread=37 action=start
ts=2026-11-07T09:00:00.180Z trace=t42 span=db thread=37 action=end elapsedMs=180
~~~

Having `elapsedMs` reduces the risk of readers subtracting two wall-clock timestamps manually, yet that number is still **elapsed time**, not CPU time or pause time.

### 6.2. Use `System.nanoTime` for local elapsed time

~~~java
// Illustrative code inside a method, not a complete file.
long startNs = System.nanoTime();
try {
    serviceOperation();
} finally {
    long elapsedNs = System.nanoTime() - startNs;
    long elapsedMs =
            java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
                    elapsedNs);

    logger.info("span=serviceOperation elapsedMs=" + elapsedMs);
}
~~~

`System.nanoTime()` uses an arbitrary origin suitable for measuring **differences between two calls in the same JVM**; its absolute value is not a Unix timestamp. Never take a `nanoTime()` from machine A and subtract one from machine B.

Measuring with `nanoTime()` does not separate CPU time, I/O, or VM pauses. Additional sources are needed.

### 6.3. Wall-clock timestamps are for correlation, not replacing CPU time

`Instant.now()` or logger timestamps help align across systems. For local durations, prefer a monotonic clock. System clock adjustments can make wall-clock subtraction unreliable.

When comparing logs from two hosts:

1. Verify time standards (UTC, skew, and NTP health).
2. Attach trace/span IDs across services.
3. Use each span's internal duration when available.
4. Expect error margins when correlating with JVM/OS events on another host.
5. Never take nearby timestamps in two logs as proof they sit on an exact microsecond-aligned timeline.

### 6.4. Do not turn logging into a new bottleneck

Overly broad debug logging, synchronous disk writes, frequent stack-trace formatting, or per-loop logging can slow the system down. Asynchronous loggers reduce synchronous cost in many cases, yet can:

- Flush to disk later than event creation.
- Alter observed ordering across producers.
- Drop events when queues/buffers fill depending on config.
- Generate excessive log volume, burying key signals.

Measure instrumentation overhead and choose just enough logging; avoid altering the problem you are trying to investigate.

## 7. Using Modern JVM Tools for Supporting Evidence

### 7.1. JVM Unified Logging: GC and global safepoints

On HotSpot Java 17+, you can enable:

~~~bash
java -Xlog:gc=info,safepoint=info:file=jvm-events.log:time,uptime,level,tags -jar app.jar
~~~

This creates a separate JVM log containing GC and safepoint info at `info` level. It **does not automatically report every per-thread handshake** and **does not** replace application logs.

To inspect tags and options supported by your **exact JVM build**:

~~~bash
java -Xlog:help
~~~

For deeper investigation, select appropriate tags/levels **after confirming with `-Xlog:help`**; never copy internal tag names that do not exist across all JDKs. Log strings can differ across HotSpot releases, and `-Xlog:safepoint` mainly observes **global safepoint activity**, insufficient to blame every individual delay on handshakes.

If a long global safepoint overlaps many slow requests, you gain evidence for an STW hypothesis. Yet distinguish **waiting for threads to reach safepoint**, **work at safepoint**, and **resumption**; never collapse all log numbers into the time a specific thread was halted.

### 7.2. Java Flight Recorder (JFR)

**JDK Flight Recorder** is a supported profiling/diagnostics tool built into the JDK. Recordings can start at launch:

~~~bash
java -XX:StartFlightRecording=filename=latency.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

Or against a running JVM (substitute real PID):

~~~bash
jcmd 12345 JFR.start name=latency duration=60s settings=profile filename=latency.jfr
~~~

`12345` is only an **illustrative PID**; replace it with the target JVM's PID. `jcmd` requires proper permissions and usually runs in the same host/container context. For long-running processes, `duration=60s` captures an observation window; ensure the window covers the incident.

Use the CLI to inspect events:

~~~bash
jfr print --events jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.SocketRead,jdk.FileRead,jdk.GCPhasePause latency.jfr
~~~

Events must be **enabled and recorded** per the recording configuration. Useful event types include:

| JFR event | Signal | What not to infer |
| --- | --- | --- |
| `jdk.ThreadPark` | Time thread was parked | Every park is caused by a handshake |
| `jdk.JavaMonitorEnter` | Contended monitor entry wait | Every gap is a lock |
| `jdk.JavaMonitorWait` | Wait via `Object.wait` | Identical to entering a monitor |
| `jdk.SocketRead` / `SocketWrite` | Network I/O operation time | Only the JVM is at fault if sockets are slow |
| `jdk.FileRead` / `FileWrite` | File I/O time | All tiny I/O operations are captured by default |
| `jdk.GCPhasePause` | Recorded GC pause activity | Every request overlapping GC was caused entirely by GC |
| `jdk.CPULoad` / `jdk.ThreadCPULoad` | CPU usage in sampling intervals | Numbers always give exact per-ns causes |
| `jdk.ExecutionSample` | Stack samples of threads executing code | No sample = ran no code |

**Distinguish `JavaMonitorEnter` from `JavaMonitorWait`:** the former tracks **contention entering a monitor**; the latter tracks waiting after calling `Object.wait`. Both relate to `synchronized` code yet carry different semantics.

### 7.3. Event thresholds and sampling can hide brief events

Oracle's JFR troubleshooting docs note that many wait/I/O events in default configs are only recorded if exceeding a duration threshold (often around **20 ms** in documented templates/releases). Thus:

- Not seeing `jdk.ThreadPark` **does not prove the thread never parked**.
- One hundred 1 ms waits can hurt performance without appearing as one hundred events under a 20 ms threshold.
- CPU stack sampling is **statistical sampling**, not a continuous log of every instruction.
- The `profile` recording typically collects more data than `default`, potentially raising overhead.
- Events can be disabled or have thresholds adjusted via templates/custom configurations.

To verify short waits, you can create a **custom JFR configuration** with higher sensitivity over a **short test window**, then measure overhead. Do not promise JFR lets you account for 100% of every microsecond.

### 7.4. Thread dumps and CPU thread metrics

Diagnostic command:

~~~bash
jcmd 12345 Thread.print
~~~

A thread dump gives a **snapshot** of JVM thread states/stacks. It can suggest BLOCKED/WAITING, locks, or running methods, yet **a single snapshot is not a complete history** of the preceding 180 ms.

`java.lang.management.ThreadMXBean` can check thread CPU time where supported:

~~~java
// Java 17+, illustrative code inside a method.
var bean = java.lang.management.ManagementFactory
        .getThreadMXBean();

if (bean.isThreadCpuTimeSupported()
        && bean.isThreadCpuTimeEnabled()) {
    long cpuNs = bean.getThreadCpuTime(
            Thread.currentThread().getId());
    // cpuNs is the thread's CPU info per MXBean.
}
~~~

On some JVMs, thread CPU time is unsupported or disabled; never assume a value is always available. Measurements can return a sentinel indicating unavailability per the API. And CPU time differs from elapsed time: a request waiting 200 ms on a socket can consume very little CPU.

### 7.5. OS/container data cannot be ignored

If JVM logs and JFR do not explain everything, inspect:

- CPU utilization, run queue, scheduler delays.
- Container CPU throttling/cgroup quotas.
- Memory pressure and swapping/page faults.
- Disk I/O saturation and network timeouts.
- Other processes competing with the JVM for CPU/I/O.
- Deployment platform changes, autoscaling, or resource limits.

A request can slow down due to **CPU starvation for scheduling** without any app log pointing to it, and without necessarily involving a per-thread handshake.

## 8. JFR and Logging Scope Across Different JDKs

### Java 10 and Java 17

- JEP 312 was integrated in Java 10 in HotSpot.
- JFR and JVM Unified Logging are still-supported diagnostic paths on JDK 17+.
- Standard tools **do not provide an automatic mapping** from every application log gap to a thread-local handshake.
- Do not write code or guides relying on `-XX:ThreadLocalHandshakes` or specific flags from ancient JDKs without confirming they remain supported; diagnostic flags have changed over HotSpot's evolution.

### Improvements in newer JDKs

Since **JDK 25**, JFR includes improvements in **cooperative sampling** (JEP 518). An event such as `jdk.SafepointLatency` records latency for a sampled thread to reach a suitable poll point on builds supporting this event.

**Critically important:**

- `jdk.SafepointLatency` **is not** a counter summing durations of all thread-local handshakes.
- A sampling delay **does not** prove a request suffered a matching delay from a handshake.
- This event **does not exist on JDK 17**, so do not make it a mandatory command in Java 17 examples.
- When using newer events/flags, verify the actual running JDK and matching JFR config.

Newer JDKs improve observability, yet **do not change the principles of evidence-based reasoning**.

## 9. Complete Java 17+ Example: Overlapping Times Do Not Prove Causation

You cannot write a simple Java program that **forces the JVM to perform an exact thread-local handshake at a predetermined instant** using only public Java SE APIs. Therefore this runnable example intentionally uses **hypothetical timing data** to practice timeline math and sound conclusions.

Suppose three intervals lie on **the same properly synchronized timeline**:

~~~text
Request   : [100 ms, 220 ms)  => 120 ms elapsed
Safepoint : [140 ms, 160 ms)  =>  20 ms
ThreadPark: [150 ms, 200 ms)  =>  50 ms

Timeline:
100       140    150    160               200     220
|---------|------|------|-----------------|-------|
Request  =============================================
Safepoint         =======
ThreadPark               ==================

Overlap of Safepoint and ThreadPark: [150,160) = 10 ms.
Union of observed intervals: 20 + 50 - 10 = 60 ms.
Do not sum 20 + 50 = 70 ms as two independent sources.
~~~

The diagram is illustrative; JFR events carry varied semantics and sometimes already include JVM stop times. The union calculation is **timeline arithmetic**, not a complete causal attribution model.

Save file **`HandshakeLatencyEvidenceDemo.java`**:

~~~java
public class HandshakeLatencyEvidenceDemo {

    record Window(String name, long startMs, long endMs) {
        Window {
            if (startMs < 0 || endMs < startMs) {
                throw new IllegalArgumentException("invalid window");
            }
        }

        long durationMs() {
            return endMs - startMs;
        }
    }

    static long overlapMs(Window a, Window b) {
        long from = Math.max(a.startMs(), b.startMs());
        long to = Math.min(a.endMs(), b.endMs());
        return Math.max(0L, to - from);
    }

    public static void main(String[] args) {
        Window request = new Window("request", 100, 220);
        Window globalSafepoint = new Window("safepoint", 140, 160);
        Window threadPark = new Window("park", 150, 200);

        long safepointOverlap = overlapMs(
                request, globalSafepoint);
        long parkOverlap = overlapMs(request, threadPark);
        long commonOverlap = overlapMs(
                globalSafepoint, threadPark);

        long unionObserved = safepointOverlap
                + parkOverlap - commonOverlap;

        System.out.println("requestMs="
                + request.durationMs());
        System.out.println("safepointOverlapMs="
                + safepointOverlap);
        System.out.println("parkOverlapMs=" + parkOverlap);
        System.out.println("commonOverlapMs="
                + commonOverlap);
        System.out.println("observedUnionMs="
                + unionObserved);
        System.out.println("notCoveredByTheseSignalsMs="
                + (request.durationMs() - unionObserved));

        boolean hasDirectHandshakeEvidence = false;
        boolean isHandshakeCauseProven =
                hasDirectHandshakeEvidence
                        && safepointOverlap > 0;

        System.out.println("handshakeCauseProven="
                + isHandshakeCauseProven);
        System.out.println("appLogsAloneEnough=false");

        Window unrelated = new Window("other", 300, 350);
        System.out.println("noOverlap="
                + (overlapMs(request, unrelated) == 0));
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac --release 17 HandshakeLatencyEvidenceDemo.java
java HandshakeLatencyEvidenceDemo
~~~

**Exact, environment-independent stdout:**

~~~text
requestMs=120
safepointOverlapMs=20
parkOverlapMs=50
commonOverlapMs=10
observedUnionMs=60
notCoveredByTheseSignalsMs=60
handshakeCauseProven=false
appLogsAloneEnough=false
noOverlap=true
~~~

### Proper analysis

1. The request interval is 120 ms, the elapsed time of the hypothetical sample.
2. The safepoint interval overlaps the request by 20 ms; the park interval overlaps by 50 ms.
3. The two intervals overlap each other by 10 ms. Adding 20+50 blindly double-counts `[150,160)`.
4. The union of the two intervals is 60 ms. The remaining 60 ms is **not covered by these two signals**, which does not mean those 60 ms are CPU time, a handshake, or "completely uncaused time."
5. The variable name `globalSafepoint` is not equivalent to a thread-local handshake. The program has zero direct handshake evidence, so `handshakeCauseProven=false`.
6. Even if a handshake event overlapped the request window, you would still need to verify it targeted the exact thread and how much it delayed request work; interval intersection alone does not prove causal contribution.
7. `noOverlap=true` illustrates that an event outside the request window does not directly overlap the observed span.

**This is not a test triggering real handshakes or GC**, but a runnable Java program to avoid **confusing correlation with causation** and **double-counting durations**.

## 10. Three Reasoning Scenarios with Real-World Data

### Scenario A: one slow request, nothing extra in app logs

~~~text
trace=r7, thread=worker-7, requestStart=10:00:00.000
trace=r7, thread=worker-7, requestEnd  =10:00:00.220
~~~

**Permitted to say:** the interval from start to end per logs is ~220 ms.

**Not yet permitted to say:** caused by handshake, GC, CPU, or database. It is unclear where timestamps were generated, whether buffering occurred, what the thread's workload was, and what JVM events happened then.

**Next steps:** add elapsed time via `nanoTime`, log sub-spans, trace downstream calls, and capture JFR/GC/safepoints to narrow the hypothesis space.

### Scenario B: multiple threads share a log gap alongside STW GC

~~~text
10:00:00.000 multiple requests running
10:00:00.070 JVM starts global safepoint / GC pause
10:00:00.110 JVM ends pause
10:00:00.160 multiple requests write end logs
~~~

If timestamps are properly correlated, we have evidence **the global safepoint/GC overlapped part of the request windows**. That supports a hypothesis of GC increasing latency, yet does not say how much it contributed to each individual request: some threads may have been waiting on sockets/locks during the pause, and end-to-end duration also includes other phases.

**Never rename a global safepoint to a thread-local handshake.**

### Scenario C: only one thread is slow and JFR records monitor wait

A request is executing on thread T; JFR shows T waiting on a monitor for tens of milliseconds at that same time, and stack traces point to the lock contention site.

This is **stronger evidence** for lock contention. Still, verify the trace ID bound to thread T in that interval, check whether the thread processed multiple sequential tasks, and measure end-to-end impact.

**No need to invent a handshake** to explain things when clear lock-wait evidence exists. Conversely, if no monitor event appears, do not rule out short contention due to thresholds and sampling.

## 11. Practical Workflow to Investigate a Suspicious "Log Gap"

### Step 1 — Define the symptom

- Which requests slowed, which endpoints, how many occurrences?
- What do p50/p95/p99 latencies look like over time?
- Just one JVM or all instances?
- Specific thread pool or the entire service?
- Scope: one step, one request, or system-wide?
- Any prior release, config, or traffic changes?

A single log gap is sometimes an outlier; incident assessment requires latency distributions and representative samples.

### Step 2 — Audit the measurement method

- Where were timestamps taken: app, logging framework, or log collector?
- Did duration use `System.nanoTime()` or wall-clock subtraction?
- Any async logging, queueing, dropped logs, or time sync drift?
- Do traces/spans accurately link requests across threads and services?
- Is thread ID attached to each step or only a generic thread name?

Never compute a duration from two clocks with different reference frames and blame a handshake.

### Step 3 — List competing hypotheses

Explicitly list: CPU, locks, I/O, scheduler, global safepoint, handshake, logging overhead, queue wait, and downstream latency. For each hypothesis, state **a signal that would support or weaken it**.

Example:

| Hypothesis | Supporting signal | Weakening signal |
| --- | --- | --- |
| Lock contention | JFR JavaMonitorEnter matching thread and span | No notable contention after widening coverage appropriately |
| Network wait | Long SocketRead, long downstream trace | Short socket events, no network calls in span |
| CPU hot path | Rising thread CPU and samples | Thread mostly WAITING/I/O |
| Global STW | GC/safepoint logs overlapping many threads | No STW in a window with complete logs |
| Per-thread handshake | VM signal/trace showing operation on exact thread | Absence of VM evidence with only app logs still cannot rule it out |
| OS scheduling | Overlapping CPU throttling/run queue delay | No OS pressure observed over a sufficiently long window |

A "not observed" signal only helps rule out causes when **coverage and measurement thresholds** are known; never equate absence with proof.

### Step 4 — Gather correlated data

1. App logs with request ID/span ID and timings of key steps.
2. JFR covering the spike window using an appropriate template.
3. Unified JVM logs `gc` and `safepoint` when needed.
4. Controlled repeated thread dumps if locking/waiting is suspected.
5. Host CPU, container quota/throttling, disk/network metrics.
6. Traces down to downstream services and server-side results.

In production, start with low-overhead tools, capture short windows or sample, protect sensitive data, and never turn on unrestricted debug levels everywhere.

### Step 5 — Align timelines and analyze overlaps

Before comparing a JFR event against a request:

- Identify VM instance, thread, request/span, host, and timezone.
- Convert all timestamps to a common trustworthy time reference.
- For monotonic durations, compare durations from the same measurement source.
- Compute interval intersections; never sum overlapping events.
- Distinguish an event occurring **while a request was already waiting** from an event that actually slowed the request.
- Explicitly state confidence level: *observed*, *correlated*, *strongly supported*, or *unproven*.

Never take `duration of JFR event` and subtract it wholesale from request latency if the event only partially overlapped or overlapped other waiting time.

### Step 6 — Re-verify with controlled changes

A strong hypothesis should be reproducible in a controlled workload:

- For locks: shrink critical sections, compare JFR and p99.
- For network: check downstream latency or mock appropriately, compare results.
- For CPU: profile and optimize the real hot path.
- For GC: compare GC logs, heap pressure, object allocation, and pauses.
- For thread-local handshakes: require sufficient matching JVM evidence, and avoid unverified internal/diagnostic flags on the running JDK.

Never disable safepoints, disable handshakes, or randomly flip HotSpot flags just to "eliminate lag": that is neither safe nor universal operations practice.

## 12. Common Mistakes and Fixes

| Wrong claim/action | Problem | Correct approach |
|---|---|---|
| "Saw a 200 ms log gap so the JVM halted 200 ms." | Gap between logs does not equal STW | Measure spans, JFR, JVM logs |
| "Java 10 has handshakes so the gap is a handshake." | Mechanism existing does not confirm a specific event | Need VM + thread + timeline evidence |
| "No GC logs means it's a handshake." | Multiple causes and limited log coverage | Check CPU, locks, I/O, OS |
| "Only thread T slowed so it's a local handshake." | Locks/scheduler/I/O can also be local | Inspect T's state/events |
| "Safepoint logs prove all handshakes." | Global safepoint and per-thread differ | Do not conflate the two mechanisms |
| "JFR recorded no ThreadPark so no parking happened." | Event thresholds, sampling, config | Check template/threshold, widen coverage carefully |
| "One thread dump shows the entire past 5 seconds." | A snapshot is not a timeline | Use JFR/snapshot series/tracing |
| "Elapsed=CPU time." | Elapsed includes waiting and scheduling | Check CPU time/profiling separately |
| "Sum GC and lock durations for the request." | Intervals can overlap | Compute overlap/union and check event semantics |
| "Two logs from two hosts share exact absolute timestamps." | Clock skew and network buffering | Trace IDs + clock sync + local durations |
| "Heavy logging does not affect results." | Logging can add overhead/contended locks | Measure overhead, enable just enough |
| "Missing event means it did not occur." | Sampling and thresholds can miss events | Report coverage limitations |
| "JFR SafepointLatency is total handshake pause." | Different event purpose and absent on older JDKs | Read its spec; do not mislabel |
| "STW GC overlapping request caused all latency." | Other CPU/wait phases exist | Analyze overlap and other evidence |
| "Disable JVM mechanisms to stop lag." | High risk, flags may be unsupported | Optimize by evidence, exact JDK |
| "One benchmark run is enough." | JIT, GC, OS, load cause variance | Measure multiple times under stable workloads |

## 13. Code Review and Operations Checklist

### When writing instrumentation

- [ ] Do logs or traces carry clear request/span IDs properly across thread hops?
- [ ] Is it known when and with which clock type timestamps are captured?
- [ ] Is elapsed time of a block in the same JVM measured via `System.nanoTime()`?
- [ ] Avoided using `nanoTime()` as an epoch timestamp or subtracting across two JVMs?
- [ ] Separated elapsed time, CPU time, queue wait, I/O wait, and VM pauses?
- [ ] Recorded necessary JVM version and deployment environment details?
- [ ] Checked overhead and potential dropping/reordering of loggers?
- [ ] Avoided accidentally logging sensitive user data in traces/logs?
- [ ] Logged enough segments to localize issues without logging too densely?

### When concluding an incident

- [ ] Distinguished **application log gap** from **thread-local handshake**?
- [ ] Collected JFR or JVM logs on the exact instance/time window?
- [ ] Confirmed supported log tags via `java -Xlog:help`?
- [ ] Gathered appropriate lock, I/O, CPU, OS scheduling, and GC data?
- [ ] Aware of JFR recording thresholds and disabled events?
- [ ] Verified thread identity matching the request during the window?
- [ ] Aligned event intervals on the same timeline and checked overlaps?
- [ ] Distinguished an event **overlapping in time** from a **causal slowdown**?
- [ ] Multiple observations or a controlled test back the conclusion?
- [ ] Conclusion clearly states confidence level and missing data?

### Self-Assessment Questions

**Question 1.** What did JEP 312 since Java 10 enable?

**Answer:** HotSpot can perform operations/handshakes targeting individual Java threads or thread groups without always performing a global VM safepoint. This is JVM infrastructure, not a directly callable Java SE API.

**Question 2.** Do two logs of the same request 180 ms apart prove a handshake lasted 180 ms?

**Answer:** No. It only shows the observed interval; it is unknown whether CPU, locks, I/O, GC, scheduling, log buffering, or JVM activity caused it.

**Question 3.** Is a thread-local handshake synonymous with a global safepoint?

**Answer:** No. A global safepoint requires global coordination; a handshake can target individual threads and avoid stopping all threads for that operation.

**Question 4.** Does measuring 100 ms with `System.nanoTime()` mean the thread ran on CPU for exactly 100 ms?

**Answer:** No. It is the elapsed time of the measured block, which can include waiting, descheduling, and VM pauses.

**Question 5.** Does absence of `jdk.ThreadPark` mean the thread never parked?

**Answer:** No. The event may be disabled, below threshold, or missed due to measurement scope. Recording configuration must be understood.

**Question 6.** Are `jdk.JavaMonitorEnter` and `jdk.JavaMonitorWait` identical?

**Answer:** No. `MonitorEnter` observes contention entering a monitor; `MonitorWait` observes waiting via `Object.wait`.

**Question 7.** Is `-Xlog:safepoint` enough to confirm every thread-local handshake?

**Answer:** No. It is useful for global safepoints, not a guaranteed listing of all per-thread handshakes.

**Question 8.** If a 20 ms GC event and a 50 ms park overlap by 10 ms, can you add them as 70 ms of request delay?

**Answer:** No. The union of the two intervals is `20+50-10=60` ms, and intersection alone only aids correlation rather than quantifying true causation.

**Question 9.** Can one thread dump reconstruct an entire thread history?

**Answer:** No. It is a snapshot; use JFR/tracing and controlled sampling series when history is needed.

**Question 10.** Why shouldn't `jdk.SafepointLatency` be used directly on Java 17?

**Answer:** It is an event added in newer JDKs such as JDK 25, not an event available in Java 17; furthermore, it does not measure total handshake pauses.

**Question 11.** What is the logical next step after seeing a log gap?

**Answer:** Document symptoms, verify measurement methods, list competing hypotheses, collect matching JFR/JVM/OS evidence, and run controlled verification.

**Question 12.** Is a log showing GC overlapping a slow request enough to prove GC caused all the latency?

**Answer:** Not yet. You must determine the overlap, which thread was affected, other waits, and actual duration evidence.

## 14. Still-Applicable Official Documentation

- [OpenJDK JEP 312 — Thread-Local Handshakes](https://openjdk.org/jeps/312): goal of the JDK 10 enhancement enabling per-thread handshakes without requiring global safepoints.
- [Oracle — Introducing Java SE 10](https://blogs.oracle.com/java/introducing-java-se-10): confirms JEP 312 as a Java 10 feature and describes stopping individual threads.
- [Oracle Java SE 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): analyzing bottlenecks from thread blocking, I/O, GC, CPU, and event recording thresholds.
- [Oracle Java SE 17 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/17/troubleshoot/troubleshoot-performance-issues-using-jfr.html): JFR events suitable for Java 17 targets.
- [Oracle Java SE 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-Xlog`, `gc`/`safepoint` tags, `-XX:StartFlightRecording`, and supported command-line examples.
- [Oracle Java SE 17 — The jcmd Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `JFR.start`, `JFR.dump`, `Thread.print`, and usage requirements.
- [Oracle Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time using differences of `nanoTime` readings.
- [Oracle Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html): CPU time and thread observation state per JVM support.
- [OpenJDK JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): sampling improvements in JDK 25 and context on `jdk.SafepointLatency` in newer JVMs.
- [Inside Java — What's New for JFR in JDK 25](https://inside.java/2025/06/03/new-jfr-jdk25/): explains the scope of `SafepointLatency`, avoiding treating it as a general handshake counter.

**Remember:** **Application logs show what the application recorded, not everything the JVM and operating system did.** Thread-local handshakes from Java 10 help HotSpot perform certain operations per thread without a global safepoint, yet you cannot treat a 180 ms log gap as proof a handshake caused the delay. To reach reliable conclusions, **measure elapsed time properly, collect JFR/JVM/OS evidence over the same window, verify thread/span identity, avoid double-counting overlapping intervals, and distinguish correlation from causation**.
