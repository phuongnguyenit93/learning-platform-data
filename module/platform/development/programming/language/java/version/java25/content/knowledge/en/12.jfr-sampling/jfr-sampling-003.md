# Cooperative Sampling in JDK 25 and the Significance of Safe Sampling Points

## 1. Lesson Objectives

When a Java application runs slowly, the first question is usually: where is the CPU spending its time? A profiler can sample stack traces while the program runs, then aggregate frequently occurring methods to pinpoint *hot code*. However, stopping a thread at an arbitrary machine instruction and reading its stack is not always safe. The JVM only guarantees that a stack can be walked at points where frame structure and execution state are known.

In **JDK 25**, **JFR Cooperative Sampling** (JEP 518) improves HotSpot's method sampling mechanism. The core idea is separating two points in time:

- **Logical sampling time:** when the sampler records the execution location of the target thread.
- **Safe stack-walking time:** when the sampled thread itself reaches a safepoint poll and can cooperate to construct the stack trace.

This mechanism lets JFR capture information representing the requested execution location while stack walking occurs at a point the JVM knows is safe. As a result, JFR reduces safepoint bias and improves sampling stability, including with ZGC. JEP 518 is an enhancement integrated into JDK 25; it is not a preview API that applications must enable with `--enable-preview`.

The lesson **Cooperative Sampling in JDK 25 and the Significance of Safe Sampling Points** belongs to the **JFR Sampling** chapter of the **JAVA_VERSION_JAVA25** module. It focuses on JFR in HotSpot JDK 25, how to interpret `jdk.ExecutionSample` and `jdk.SafepointLatency`, recording and reading workflows, and the limits of statistical results.

### After This Lesson, You Will Be Able To

1. Explain that sampling is a statistical technique and distinguish a sample from a method invocation.
2. Describe safepoints, safepoint polls, and why the JVM needs locations where stacks can be walked safely.
3. Explain cooperative sampling under JEP 518: the sampler records the location, the target thread continues running, and completes the stack walk at an appropriate poll.
4. Distinguish safepoint safety from safepoint bias; understand why sampling only at poll points can make profiles unrepresentative.
5. Read `jdk.ExecutionSample` and `jdk.SafepointLatency` to analyze profiles and poll latency.
6. Create JFR recordings using `-XX:StartFlightRecording`, `jcmd`, and `jfr`.
7. Recognize limitations with native code, waiting threads, missed samples, and recording overhead.
8. Distinguish JEP 518 from JEP 509 CPU-Time Profiling (Experimental) and choose the right tool for a performance question.

> **Version scope:** the primary commands and events in this lesson target JDK 25 HotSpot. JFR Cooperative Sampling (JEP 518) is a core JFR improvement in JDK 25. JFR CPU-Time Profiling (JEP 509) is **experimental** and Linux-only in JDK 25; it is introduced only for comparison and should not be treated as a mandatory stable production baseline. Do not use legacy preview flags or internal HotSpot APIs in applications.

## 2. What Is Sampling and What Questions Does It Answer?

**Sampling** is a technique for observing a program by capturing execution state at selected instants. For method profiling, a sample typically includes:

- The sampled thread.
- The stack trace at the sample point.
- The thread state.
- The sample timestamp.

If a method appears in many samples, it likely accounts for a substantial share of execution time in the recorded workload. This is a clue to investigate, not an exact measurement of how many times the method was called or its absolute runtime.

Example call tree:

~~~text
HTTP worker
  └── OrderController.handle()
       └── OrderService.submit()
            ├── PricingService.calculate()
            │    └── TaxEngine.compute()
            └── InventoryService.reserve()
~~~

Suppose in the recording, stacks containing `TaxEngine.compute()` appear more often than `InventoryService.reserve()`. That suggests tax calculation is worth inspecting under this workload. It does not prove `TaxEngine.compute()` was called the exact number of samples, nor does it prove every call had the same duration.

### 2.1. A Sample Is Not an Invocation Counter

| Data | Meaning | Cannot Be Directly Inferred |
| --- | --- | --- |
| 1 `jdk.ExecutionSample` | A stack snapshot at one sampling instant | The top-frame method was called exactly once |
| 100 samples with a method | The method appeared frequently in snapshots | The method ran exactly 100 times |
| A frame appearing across many stacks | The method may lie on a hot execution path | That method is always the root cause |
| Method absent from recording | No sample captured that method | The method never ran |
| Time between two samples | Configured sampling interval | Exact CPU time of a method |

Sampling is especially useful for **ranking where to investigate** in a running application. To measure latency of a specific operation, also inspect duration events, request traces, benchmarks, or appropriate instrumentation.

### 2.2. How Sampling Differs from Tracing and Timing

- **Sampling:** captures periodic or on-demand snapshots; ideal for finding hot code without instrumenting every call.
- **Method timing:** measures duration of instrumented invocations; can generate large event volumes if enabled too broadly.
- **Tracing:** connects processing steps into a business execution path, typically keyed by request/trace ID.
- **JFR duration event:** an event with `begin()`/`end()` can record the elapsed time of a specific activity.

JFR can collect many event types in the same recording, but each answers a different question. Do not interpret `jdk.ExecutionSample` counts as request latency.

## 3. What Is a Safepoint in HotSpot?

The JVM needs locations where a thread can pause and its execution state is fully describable. In HotSpot, these locations are tied to **safepoints** and **safepoint polls**.

A safepoint is a state in which the JVM can perform operations requiring consistent thread state, such as certain runtime operations or garbage collection. A safepoint poll is a check inserted in the code stream where a thread tests whether the JVM has requested it to enter safepoint handling.

Poll points commonly appear at locations such as:

- Loop backedges/headers in compiled code.
- Method return points.
- Certain state transitions between Java and JVM/native code.
- Other locations placed by the compiler/runtime to uphold safepoint rules.

Not every bytecode or machine instruction is a safepoint poll. The JVM cannot assume a stack can always be safely walked at every program counter.

### 3.1. Why Is a Stack Safe Only at Certain Locations?

A stack trace consists of multiple stack frames. To walk from the current frame to caller frames, the JVM needs to know frame layout, stack pointer location, and metadata describing the frames.

In a compiled method, the compiler may temporarily alter the stack during prologue/epilogue sequences. Some internal routines, stubs, or intrinsics also have specialized layouts. If a sampler halts a thread mid-transition on the stack and tries to parse frames as if they were stable, the result can be inaccurate or even unsafe.

At an appropriate safepoint poll, the JVM guarantees the invariants required for stack walking. This is why waiting until a safe point matters for profiler stability.

### 3.2. A Safepoint Poll Does Not Mean the Whole JVM Stops

Hearing "safepoint" often brings Stop-the-World GC pauses to mind. However, in JEP 518, the sampling mechanism leverages per-thread poll control. A target thread can be asked to process a sample request at its own poll.

Therefore, when reading about cooperative sampling:

- Do not assume every sample forces the entire JVM to pause.
- Do not equate `SafepointLatency` with a GC pause duration.
- Distinguish a single thread reaching its own poll from a global safepoint serving a JVM-wide operation.

This distinction is crucial so you do not misattribute sampling latency to application-wide pauses.

## 4. Safepoint Bias: Why Sampling Only at Safe Points Is Not Enough

If a profiler captures stacks solely at safepoint polls, it can miss most execution happening between polls. Locations with frequent polls appear far more often than code regions with fewer polls. The profile then reflects **where polls exist** rather than faithfully reflecting **where the program is actually spending time**.

This phenomenon is called **safepoint bias**.

Example:

~~~text
Method A:
  loop header ---- work ---- work ---- work ---- poll
       ^ lots of time spent between polls

Method B:
  poll ---- short work ---- poll ---- short work ---- poll
       ^ polls occur much more densely relative to work
~~~

If samples are taken directly at polls, Method B may be overrepresented in the profile. Method A may consume substantial CPU yet not be observed proportionally.

### 4.1. Two Seemingly Conflicting Requirements

A profiler wants to satisfy two goals simultaneously:

1. **Safety:** walk the stack only where the JVM guarantees frame consistency.
2. **Representativeness:** ensure samples reflect the execution point chosen at the sampling instant rather than just safepoint poll locations.

Traditional sampling that picks only poll points can be safe yet biased. Conversely, trying to walk stacks at arbitrary instructions increases risk and requires complex defensive checks.

JEP 518 designs a workflow that separates the time the sample location is recorded from the time the stack is walked.

## 5. How Does Cooperative Sampling Work?

The name **cooperative** emphasizes that the sampler thread and the sampled thread collaborate to complete a sample. The sampler does not have to walk the full stack at an arbitrary instruction.

~~~mermaid
sequenceDiagram
    autonumber
    participant S as JFR sampler
    participant T as Target thread
    participant J as JFR recording

    S->>T: Request sample at time t
    S->>S: Capture PC/SP snapshot and timestamp
    S->>T: Enqueue sample request into thread's queue
    S->>T: Arm thread's poll page
    S-->>T: Let thread resume execution
    T->>T: Execute code normally
    T->>T: Reach next safepoint poll
    T->>T: Process sample request and reconstruct stack
    T->>J: Emit jdk.ExecutionSample
    T->>J: Optionally emit jdk.SafepointLatency
~~~

Conceptual explanation:

1. The sampler selects a thread and captures its execution location at the sampling time.
2. It creates a request describing that location, including program counter, stack pointer, and timestamp; for interpreter frames, required bytecode state is also captured.
3. The request is placed into a structure associated with the target thread.
4. The thread's poll page is armed so the thread processes the request upon reaching an appropriate poll.
5. The target thread continues normal execution until the next poll.
6. At the poll, the thread is at a point where its stack can be walked safely. It reconstructs a stack trace representing the previously captured location.
7. JFR records the sample event with a timestamp tied to the request instant, rather than treating poll arrival time as the sampled execution instant.

The key point is that **stack walking happens at a safe location**, while the top frame is reconstructed from the sample request's program counter. As a result, the output can represent an execution location that does not coincide with a poll point.

### 5.1. What Does the Sampler Capture?

In JEP 518's design, a sample request describes the sampled state. For compiled frames, core information includes:

- `pc`: program counter at the sample location.
- `sp`: frame stack pointer.
- `ticks`: sample timestamp.

For interpreter frames, the request also requires the bytecode program counter (BCP) and corresponding frame information.

These are HotSpot implementation details, not an API for applications to construct or modify sample requests. JFR users should not depend on these internal structures in production code.

### 5.2. Why Must the Target Thread Cooperate?

When the target thread reaches a poll, its stack is in a state the JVM can interpret. That thread can reconstruct the previously recorded sample location without forcing the sampler to guess frame layout at an arbitrary instruction.

Offloading the heavy part of stack walking to the target thread reduces work on the sampler and lets JFR walk stacks at locations defined as safe by the JVM.

### 5.3. Cooperative Does Not Mean Application Code Calls an API

Developers do not need to insert `checkpoint()`, `poll()`, or JFR calls into every method. This is an internal collaboration between HotSpot/JFR components. Applications simply need to run on a supported JDK with appropriate recording settings.

Do not write loops calling internal APIs to "assist" the profiler; that is not how JFR is used.

## 6. Why JEP 518 Reduces Bias Without Turning Sampling into an Exact Measurement

JEP 518 reduces dependency on poll locations because the sample request stores the program counter at the selected instant. When the stack is reconstructed later at a poll, JFR can include a frame representing the original location in the stack trace.

However, sampling remains a statistical technique:

- Samples are taken periodically or on schedule, not at every instruction.
- Some sample requests may not complete or may fail to produce a stack trace.
- Native code regions follow different rules and handling paths.
- Sampling frequency, workload, JIT compilation, and thread state affect the data.
- A short recording or unrepresentative workload can lead to wrong conclusions.

Therefore, the accurate interpretation is that **JFR reduces safepoint bias and improves the safety/scalability of method sampling**, not that "JFR eliminated all bias and measures exact 100% CPU time per method."

## 7. Key Event: jdk.ExecutionSample

`jdk.ExecutionSample` records a snapshot of a thread executing Java code. It is the primary event for reading method profiles.

Commonly inspected fields:

| Field | Meaning |
| --- | --- |
| `startTime` | Timestamp when the sample was recorded |
| `sampledThread` | The sampled thread |
| `state` | Thread state at the sample |
| `stackTrace` | Stack trace representing the sample location |

This event reflects threads executing Java code. Waiting threads or threads executing native code do not appear in `ExecutionSample` in the same way. To observe native method samples, JFR provides `jdk.NativeMethodSample`; JDK 25 also provides JEP 509 CPU-Time Profiling (Experimental) with its own event on Linux.

In referenced JDK 25 configurations, `jdk.ExecutionSample` is enabled under both profile and default settings with different periods (profile is typically denser than default). Inspect the actual `.jfc` of your running distribution instead of hardcoding assumptions about the period.

### 7.1. Reading a Sample

Illustrative example:

~~~text
jdk.ExecutionSample {
  startTime = 10:15:30.120
  sampledThread = "http-worker-3"
  state = "STATE_RUNNABLE"
  stackTrace = [
    com.acme.tax.TaxEngine.compute(...)
    com.acme.order.OrderService.submit(...)
    com.acme.web.OrderController.handle(...)
  ]
}
~~~

This is illustrative data to show structure, not guaranteed identical output across every JDK build.

You can read it in order:

1. Which thread was sampled?
2. Was the thread runnable or in another state?
3. Which method is in the top frame?
4. Does the caller chain indicate a particular business path?
5. In how many samples does the method appear over the recording window?
6. Are there other events like allocation, lock, I/O, or GC that help explain it?

Do not conclude a method is slow solely because it appears in many stacks. It might simply be a wrapper/caller for a child method that actually consumes CPU. Inspect the entire stack and deeper frames.

## 8. Related New Event: jdk.SafepointLatency

JEP 518 adds the `jdk.SafepointLatency` event to record the elapsed time from the asynchronous sampling interrupt until the thread reaches its next safepoint poll and processes the sample request.

This event provides visibility into an important part of the sampling pipeline: how long a thread takes to reach the next poll.

### 8.1. How to Interpret Duration

Illustrative example:

~~~text
jdk.SafepointLatency {
  startTime = 10:15:30.120
  duration = 0.028 ms
  threadState = "_thread_in_Java"
  eventThread = "http-worker-3"
  stackTrace = [
    com.acme.tax.TaxEngine.compute(...)
    com.acme.order.OrderService.submit(...)
  ]
}
~~~

`duration` is the poll latency as defined by the event. It is **not** a whole-application pause time, not a GC pause, and not HTTP request latency.

### 8.2. When Is This Event Useful?

- Checking whether threads frequently take a long time to reach a poll.
- Comparing time-to-poll latency across workloads.
- Investigating cases where sample requests are delayed.
- Understanding sampling behavior when methods run long or threads are in special execution states.
- Correlating timestamps and stack traces of `ExecutionSample` with related latency events.

You do not need to enable this event in every continuous recording. Enable it when investigating sampling latency or diagnosing a specific issue, while monitoring recording size and overhead.

## 9. Lab 1 — Recording a Method Profile with JFR on JDK 25

Assume the application has an executable artifact `orders.jar`.

### 9.1. Verify the Correct JDK and Tools

~~~bash
java -version
jfr --version
jcmd -l
~~~

Use JDK 25 to run the application and matching JFR tools. On a machine with multiple JDKs, verify `java` and `jfr` belong to the same toolchain; otherwise invoke executables via `JAVA_HOME/bin`.

### 9.2. Record a Profile Over a Fixed Window

~~~bash
java \
  -XX:StartFlightRecording:settings=profile,filename=orders-profile.jfr,duration=60s \
  -jar orders.jar
~~~

On PowerShell, you can use a single line:

~~~powershell
java '-XX:StartFlightRecording:settings=profile,filename=orders-profile.jfr,duration=60s' -jar orders.jar
~~~

`settings=profile` collects more data than `default`, suited to a short profiling run. Do not enable a heavier profile than needed in a continuous recording without evaluating cost and size.

### 9.3. Inspect the Recording

~~~bash
jfr summary orders-profile.jfr
jfr print --events jdk.ExecutionSample orders-profile.jfr
~~~

If deeper stacks are needed:

~~~bash
jfr print --events jdk.ExecutionSample --stack-depth 64 orders-profile.jfr
~~~

To list available views in the file:

~~~bash
jfr view all-views orders-profile.jfr
~~~

Then pick a supported view, or use JDK Mission Control to examine flame graphs, call trees, and the event timeline. View names can vary by JDK build and recording content; check `all-views` rather than guessing names.

## 10. Lab 2 — Enabling SafepointLatency to Analyze Poll Timing

`jdk.SafepointLatency` is not necessarily enabled in default recordings. Enable it explicitly at JVM startup.

~~~bash
java \
  -XX:StartFlightRecording:settings=profile,filename=safepoint-latency.jfr,duration=60s,jdk.SafepointLatency#enabled=true \
  -jar orders.jar
~~~

On PowerShell:

~~~powershell
java '-XX:StartFlightRecording:settings=profile,filename=safepoint-latency.jfr,duration=60s,jdk.SafepointLatency#enabled=true' -jar orders.jar
~~~

After the recording completes:

~~~bash
jfr print --events jdk.SafepointLatency safepoint-latency.jfr
~~~

If you want to inspect it alongside execution samples:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.SafepointLatency safepoint-latency.jfr
~~~

### 10.1. Reading Results Through Questions

| Observation | Follow-Up Question |
| --- | --- |
| `ExecutionSample` has clear stack traces | Which methods appear frequently during the workload? |
| `SafepointLatency` shows large durations | Where was the thread when waiting for a poll? |
| Some samples lack stacks or are missing | Are there event limits, thread states, or dropped sample requests? |
| Latency events appear only on certain threads | How do their workload or thread states differ? |
| Many events in a short recording | Are the sampling period and workload producing overly dense data? |

Do not treat a single high-duration event as definitive proof of a JVM bug. Repeat the recording, inspect the workload, and correlate with thread states, safepoint/GC events, and application metrics.

## 11. Lab 3 — Starting a Recording on a Running JVM

It is not always possible to restart a service just to enable JFR. You can use `jcmd` if the JVM permits diagnostic command attach and your user has the required permissions.

List Java processes:

~~~bash
jcmd -l
~~~

Start a recording:

~~~bash
jcmd <pid> JFR.start name=cooperative-profile settings=profile duration=60s filename=cooperative-profile.jfr
~~~

In the command above, replace `<pid>` with the actual process ID. To enable `SafepointLatency`, configure the event setting via `JFR.start` using `jdk.SafepointLatency#enabled=true`, or use a prepared and verified `.jfc` file.

Once the recording finishes, inspect the file with `jfr summary`, `jfr print`, or JDK Mission Control.

**Note:** attach may be restricted by containers, user permissions, security policies, or JVM configuration. Confirm operational procedures before using it in production. Do not enable attach or open management ports merely to experiment on an unauthorized system.

## 12. Understanding "Sample Time" vs. "Poll Time"

This is the most important concept in JEP 518.

Suppose the sampler observes a thread at time **t0** while the thread is executing method `calculate()` at location **P**. The thread reaches its next poll only at time **t1**.

~~~text
t0                         t1
|--------------------------|
sample request             next safepoint poll
PC = P                     stack walk is safe
timestamp = t0             thread reconstructs sample
                            event represents P at t0
~~~

If a profiler recorded the event as if execution occurred only at the poll at `t1`, the results would exhibit safepoint bias. With cooperative sampling, the request saves the location at `t0`, while the stack is reconstructed at `t1`. The sample's timestamp reflects the request time, and `SafepointLatency` reveals the delay until the poll.

### 12.1. Why Not Just Take the Stack at t1?

Because `t1` is where the thread continued running until a poll. It is not necessarily what was executing at `t0`. Using the top frame from `t1` drags samples toward poll sites and ceases to represent the chosen program counter.

### 12.2. Why Not Walk the Stack Directly at t0?

Because the stack may be in a state unsuitable for parsing. Certain frames, prologues/epilogues, or internal routines do not guarantee sufficient metadata to walk caller frames safely.

JEP 518 preserves the **logical location at t0** while waiting for **safe conditions at t1** to reconstruct the stack. That combines representativeness and safety.

## 13. Limitations: Native Code and Threads Not Returning to Polls

Cooperative sampling relies on the target thread reaching an appropriate poll to handle the request. If a thread is running inside third-party native code and has not returned to the JVM, it may not reach a poll for an extended period.

Distinguish this from threads running Java code:

- `jdk.ExecutionSample` describes threads executing Java code.
- `jdk.NativeMethodSample` captures snapshots of threads in native code according to JFR's corresponding mechanism.
- JDK 25 also adds JEP 509 CPU-Time Profiling (Experimental) on Linux, using a CPU-time sampler to observe both Java and native execution differently.

A long-running native call can keep a cooperative request pending until the thread transitions back to a suitable poll point. Do not assume every thread in native code is handled identically to a Java method loop.

### 13.1. If CPU Consumption Is Suspected in Native Code

Check:

1. `jdk.NativeMethodSample` in the recording.
2. Relevant native libraries and call paths.
3. JFR CPU-Time Profiling if running on Linux and experimental status is acceptable.
4. OS/native profiling tools appropriate for the platform.
5. FFM/JNI boundaries and time threads spend in native code.

Do not conclude "there are no Java samples so CPU is idle." CPU may be executing inside native libraries, the VM runtime, or code outside the scope of the event being inspected.

## 14. How JEP 509 CPU-Time Profiling (Experimental) Differs from JEP 518

JDK 25 has two JFR enhancements that are easily confused:

| Criterion | JEP 518 — Cooperative Sampling | JEP 509 — CPU-Time Profiling |
| --- | --- | --- |
| Goal | Improve method sampling and safe stack walking | Add more accurate CPU-time profiling |
| JDK 25 status | JFR enhancement in JDK 25 | **Experimental** |
| Platform scope | HotSpot method sampling mechanism | Linux in JDK 25 |
| Related events | `jdk.ExecutionSample`, `jdk.SafepointLatency` | `jdk.CPUTimeSample`, `jdk.CPUTimeSamplesLost` |
| Interpretation | Java execution snapshot, stack reconstructed at safe poll | CPU-time sampler covering Java and native execution |
| Use by default in production? | Can use JFR profiling per operational procedure | Controlled experimentation and compatibility evaluation only |

JEP 509 uses `SIGPROF` on Linux to collect CPU-time samples. It builds upon JEP 518's stack-safety improvements but has a different goal and status. Do not enable an experimental feature merely because you are studying cooperative sampling.

Experimental example on Linux:

~~~bash
java \
  -XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,filename=cpu-time.jfr \
  -jar orders.jar
~~~

To check views if supported by your JDK build:

~~~bash
jfr view all-views cpu-time.jfr
~~~

Then locate the corresponding CPU-time view, or print the event:

~~~bash
jfr print --events jdk.CPUTimeSample cpu-time.jfr
~~~

The `jdk.CPUTimeSample` event can record fields such as `failed`, `samplingPeriod`, `biased`, thread, and stack trace. `biased` indicates whether the sample had safepoint bias; `failed` indicates the stack trace could not be captured. Because this feature is experimental, verify actual events/settings on your JDK distribution before using it in automation or production.

## 15. Why SafepointLatency Is Not a GC Pause

Three related concepts have distinct meanings:

| Concept | What It Measures | Not Equivalent To |
| --- | --- | --- |
| `jdk.SafepointLatency` | Delay from sampling interrupt to the thread's next safepoint poll | GC pause or global safepoint duration |
| `jdk.GCPhasePause` / GC pause events | Pause caused by a GC phase | Latency of a single sample request |
| Request latency | Request processing time from the application's perspective | Stack sampling latency |

A request can be slow due to GC pauses, lock contention, I/O, queueing, or CPU. `SafepointLatency` only helps analyze one stage of the sampling pipeline; it is not a request-latency aggregation tool.

If you need to investigate JVM-wide pauses, inspect the corresponding safepoint/GC events in JFR and correlate with application metrics.

## 16. Sampling Frequency and Recording Impact

Sampling frequency is a trade-off:

- Shorter periods produce more samples and improve visibility into brief methods.
- Shorter periods can also increase overhead, recording size, and analysis cost.
- Longer periods reduce data volume but may miss short or infrequent activity.
- An unstable workload can produce varying profiles across runs.

In JDK 25, JFR typically provides `default.jfc` targeting low overhead for continuous recordings and `profile.jfc` collecting more detail for short profiling. No single period suits every service.

### 16.1. Changing ExecutionSample Period

You can set the event setting when starting a recording:

~~~bash
java \
  -XX:StartFlightRecording:settings=profile,filename=sample-10ms.jfr,duration=60s,jdk.ExecutionSample#period=10ms \
  -jar orders.jar
~~~

Before changing the period, inspect the active configuration. `period` is the minimum interval between periodic events, not a guarantee that every 10 ms interval will produce a successful sample for every thread.

### 16.2. Do Not Tune the Period Just for a Pretty Flame Graph

A pretty flame graph does not guarantee an accurate profile. Choose a frequency suited to your goal, record long enough to cover a representative workload, and compare against a baseline. If a method appears in only one sample in a short recording, do not conclude it is a stable hotspot.

## 17. Analyzing Samples in JDK Mission Control

A JFR recording can be opened with **JDK Mission Control (JMC)** to examine:

- Method profiling / hot methods.
- Call trees and stack traces.
- Thread activity.
- Garbage collection.
- Lock contention.
- I/O and related runtime events.

Suggested analysis workflow:

1. Open the `.jfr` recording.
2. Check the duration, event count, and recording time window.
3. Inspect method profiling to find frequently appearing methods.
4. Select a method and open the call tree to understand its callers.
5. Correlate threads and execution states.
6. Check related events such as allocation, locks, GC, or I/O.
7. Formulate a hypothesis testable via benchmark/test.
8. Modify code or configuration, then record again under the same workload.

Do not change code based solely on a top-methods table. A method with many samples might just be a wrapper/caller for a deeper hotspot. Inspect the full call tree, thread states, and related events.

## 18. Writing a Small Program to Generate a Samplable Workload

The following example creates a CPU-bound workload to observe stacks. This is a practice program, not a benchmark for comparing CPUs.

~~~java
public class SamplingWorkload {

    private static volatile long sink;

    static long hotMethod(long seed) {
        long value = seed;

        for (int i = 0; i < 2_000_000; i++) {
            value = Long.rotateLeft(value ^ i, 7) * 0x9E3779B97F4A7C15L;
        }

        return value;
    }

    static void serviceMethod() {
        long result = hotMethod(System.nanoTime());
        sink = result;
    }

    public static void main(String[] args) throws InterruptedException {
        long deadline = System.nanoTime() + 45_000_000_000L;

        while (System.nanoTime() < deadline) {
            serviceMethod();
        }

        System.out.println("Finished: " + sink);
    }
}
~~~

Compile and run:

~~~bash
javac --release 25 SamplingWorkload.java
java -XX:StartFlightRecording:settings=profile,filename=workload.jfr,duration=45s,jdk.SafepointLatency#enabled=true SamplingWorkload
~~~

Inspect samples:

~~~bash
jfr print --events jdk.ExecutionSample workload.jfr
jfr print --events jdk.SafepointLatency workload.jfr
jfr summary workload.jfr
~~~

### 18.1. Observation Questions

- Does `hotMethod()` appear in the stack traces?
- Which method is its caller?
- Is the `main` thread runnable in the samples?
- Does `SafepointLatency` record poll latency?
- If the workload is replaced with `Thread.sleep(...)`, how does the profile change?

When a thread mostly sleeps or waits on I/O, `ExecutionSample` may not highlight a CPU-bound method. That is expected: this event snapshots threads executing Java code.

## 19. Writing a Program to Read Events via the Java API

If you need to process recordings automatically, the `jdk.jfr.consumer` package provides `RecordingFile`, `RecordedEvent`, and stack trace types.

Minimal example counting top frames of `jdk.ExecutionSample`:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;
import java.util.stream.Collectors;

import jdk.jfr.consumer.RecordingFile;

public class ExecutionSampleCounter {

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java ExecutionSampleCounter recording.jfr");
        }

        var counts = RecordingFile.readAllEvents(Path.of(args[0])).stream()
            .filter(event ->
                event.getEventType().getName().equals("jdk.ExecutionSample"))
            .map(event -> event.getStackTrace())
            .filter(stack -> stack != null && !stack.getFrames().isEmpty())
            .map(stack -> stack.getFrames().getFirst())
            .filter(frame -> frame.isJavaFrame())
            .map(frame -> frame.getMethod().getType().getName()
                + "." + frame.getMethod().getName())
            .collect(Collectors.groupingBy(
                name -> name,
                Collectors.counting()));

        counts.entrySet().stream()
            .sorted(Map.Entry.<String, Long>comparingByValue().reversed())
            .limit(20)
            .forEach(entry ->
                System.out.printf("%8d %s%n", entry.getValue(), entry.getKey()));
    }
}
~~~

Run on JDK 25:

~~~bash
javac --release 25 ExecutionSampleCounter.java
java ExecutionSampleCounter workload.jfr
~~~

This is a simple top-frame counter. It does not build a flame graph, analyze full call trees, or compute exact CPU time. For deep analysis, use JMC or JFR readers that understand stack traces, inlined frames, thread states, and event metadata.

## 20. Repeatable Profiling Workflow

A reliable performance conclusion requires comparable recordings.

~~~mermaid
flowchart TD
    A[Define performance hypothesis] --> B[Choose representative workload]
    B --> C[Select JDK 25 and JFR config]
    C --> D[Record baseline]
    D --> E[Inspect ExecutionSample and related events]
    E --> F[Check SafepointLatency when needed]
    F --> G[Propose testable change]
    G --> H[Run identical workload after change]
    H --> I[Compare profile, throughput, and latency]
    I --> J{Results improved?}
    J -- Yes --> K[Document evidence and limitations]
    J -- No --> L[Revisit hypothesis]
~~~

### Pre-Recording Checklist

- [ ] Application JDK and analysis tools are compatible.
- [ ] Representative workload and adequate duration are prepared.
- [ ] `default` or `profile` chosen according to goal.
- [ ] Additional events enabled only for specific questions.
- [ ] Configuration, build, OS, CPU, GC, and application load documented.
- [ ] Avoid writing unnecessary secrets, tokens, or personal data into custom JFR events.

### Analysis Checklist

- [ ] Inspect `jfr summary` before reading all events.
- [ ] Verify `jdk.ExecutionSample` count.
- [ ] Inspect top methods and call tree.
- [ ] Distinguish Java execution from native execution.
- [ ] Interpret `jdk.SafepointLatency` strictly as time-to-poll latency.
- [ ] Never treat sample counts as invocation counts or exact durations.
- [ ] Compare at least one repeated run before drawing conclusions.

## 21. Practical Exercises

### Exercise A — Explain Safepoint Bias

Describe a long loop doing substantial work between two poll points. Explain why a profiler capturing stacks only at polls can skew the profile.

**Pass when:** you distinguish the requested sample location from the location where the stack can be safely walked.

### Exercise B — Record ExecutionSample

Run `SamplingWorkload` for 45 seconds with `settings=profile`. Print `jdk.ExecutionSample` and identify the most frequent top frame.

**Pass when:** you explain why samples are snapshots rather than method call counts.

### Exercise C — Enable SafepointLatency

Record the workload with `jdk.SafepointLatency#enabled=true`. Inspect `duration`, `threadState`, and stack traces.

**Pass when:** you accurately explain it as latency from the sampling interrupt to the next poll, not a GC pause.

### Exercise D — Compare CPU vs. Waiting Workloads

Modify the program to replace `hotMethod()` with `Thread.sleep(...)`. Capture two equal-duration recordings and compare `ExecutionSample`.

**Pass when:** you explain why waiting threads do not appear as CPU-bound methods in this event.

### Exercise E — Native Code

Read the documentation for `NativeMethodSample` and JEP 509. State the differences among `ExecutionSample`, `NativeMethodSample`, and `CPUTimeSample`.

**Pass when:** you recognize JEP 509 is experimental in JDK 25 and Linux-only, and do not treat it as a portable default.

### Exercise F — Plan Profiling

Pick a real service and write a recording plan covering workload, settings, duration, events to enable, reading criteria, and baseline comparison.

**Pass when:** measurements are repeatable and limitations of the conclusions are stated.

## 22. Misconceptions to Eliminate

1. **"Cooperative sampling only samples at safepoints, so it is always biased."** Incorrect: stack walking occurs at a safe poll, but frames are reconstructed from the location recorded at the sample request time.
2. **"The sampler must walk the entire stack at any arbitrary instruction."** Incorrect under JEP 518; the target thread cooperates to complete the stack trace at a poll.
3. **"Applications must call a poll API."** Unnecessary; this is an internal HotSpot/JFR mechanism.
4. **"SafepointLatency is a GC pause."** Incorrect; it measures time until a thread reaches a poll after a sampling interrupt.
5. **"ExecutionSample measures exact method call counts."** Incorrect; it is statistical data.
6. **"No ExecutionSample means the thread was idle."** The thread could be waiting, running native code, or outside the event's scope.
7. **"JEP 509 and JEP 518 are the same feature."** Incorrect; JEP 518 improves cooperative method sampling, whereas JEP 509 is experimental CPU-time profiling on Linux in JDK 25.
8. **"JFR always has zero overhead."** Incorrect; overhead depends on configuration, events, period, stack depth, and recording duration.
9. **"A single flame graph is enough to conclude."** Incorrect; you need a representative workload, baseline, call tree, and supporting events.

## 23. Official References

1. [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): design of cooperative sampling, safepoint stack walking, and reducing safepoint bias.
2. [Oracle JDK 25 Release Notes — JFR Cooperative Sampling](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): confirms JEP 518 in JDK 25 and its stack-sampling stability goal.
3. [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): experimental CPU-time profiling feature, contrasted with JEP 518.
4. [Oracle Java 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording`, settings, and event-setting options.
5. [Oracle Java 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr print`, `view`, `summary`, `metadata`, and `configure`.
6. [Oracle Java 25 — JFR Consumer API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/package-summary.html): reading events and stack traces from recordings.
7. [Inside Java — What's new for JFR in JDK 25](https://inside.java/2025/06/03/new-jfr-jdk25/): summary of JEP 518, `SafepointLatency`, and JEP 509.
8. [JDK Flight Recorder Event Reference for JDK 25](https://sap.github.io/jfrevents/25.html): event schemas and fields for `ExecutionSample`, `SafepointLatency`, and `CPUTimeSample`.

**Expected outcome:** learners understand that JDK 25 JFR can capture the execution location at the sampling request while walking the stack only where the JVM guarantees safety. Cooperative sampling combines these two instants to reduce safepoint bias and improve profiler stability. When reading recordings, interpret `ExecutionSample` and `SafepointLatency` accurately, distinguish Java from native execution, and always treat samples as statistical evidence to be verified with representative workloads and corroborating measurements.
