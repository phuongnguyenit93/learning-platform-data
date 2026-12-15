# Analyzing Stack Traces to Identify CPU-Consuming Code

When a Java application exhibits high CPU usage, the key question is not only which threads are busy, but also **which methods and call paths are actually consuming CPU**. Java Flight Recorder (JFR) provides stack-sampling events to pinpoint running code. However, CPU time must be distinguished from elapsed time: a method waiting 500 ms on a database may have a large wall-clock duration while consuming virtually no CPU while waiting.

Java 25 adds **JEP 509 — JFR CPU-Time Profiling (Experimental)**. On Linux, JFR can use the CPU-time sampler to emit `jdk.CPUTimeSample` events, sampling by the CPU time a thread has consumed and covering both Java and native code execution. This is a useful option when applications use JNI, native libraries, or the Foreign Function & Memory API. This feature **remains experimental in the JDK 26 documentation and is Linux-only**; it does not replace standard JFR stack sampling on other platforms.

This lesson belongs to the **CPU-time profiling** chapter of the **JAVA_VERSION_JAVA25** module, focusing on **analyzing stack traces to identify CPU-consuming code**. You will distinguish `jdk.ExecutionSample`, `jdk.CPUTimeSample`, and `jdk.ThreadCPULoad`, enable CPU-time profiling, read hot methods/call trees, check for lost or biased samples, and correlate results with real workloads. The content prioritizes current JFR, JMC, `jcmd`, and `jfr` tools.

> **Key point to remember:** stack sample counts are statistical evidence, not method invocation counts or absolute measurements per instruction. CPU-time profiling helps attribute CPU time more accurately per thread; you still need to inspect the sampling period, lost samples, native symbols, thread roles, and workload conditions before deciding to optimize.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish CPU time, wall-clock time, CPU utilization, and method execution samples.
2. Explain the limitations of `jdk.ExecutionSample` when threads execute native code or wait.
3. State the exact status of JEP 509: experimental, Linux-only, and disabled by default.
4. Explain how `jdk.CPUTimeSample` samples by CPU time and covers Java/native execution.
5. Enable CPU-time profiling via JVM options or `jcmd`.
6. Read `jdk.CPUTimeSamplesLost`, `samplingPeriod`, `failed`, and `biased` to assess recording quality.
7. Use `jfr view cpu-time-hot-methods`, `jfr print`, and JMC to analyze stacks.
8. Distinguish CPU-time samples from `jdk.CPULoad` and `jdk.ThreadCPULoad`.
9. Identify hot methods, self time, inclusive time, call trees, and native frames.
10. Correlate a CPU profile with GC, locks, I/O, container CPU quota, and OS metrics.
11. Choose appropriate alternatives when running on Windows, macOS, or environments without JEP 509 support.
12. Design pre/post-optimization benchmarks and report the limitations of the results.

## 2. How does CPU time differ from wall-clock time?

**Wall-clock time** is the actual time elapsed between two timestamps. **CPU time** is the time the CPU actually spent running for a thread or process. The two measurements can differ greatly.

For example, consider a method calling an HTTP service and waiting 400 ms for the response:

- Wall-clock duration may be close to 400 ms.
- Thread CPU time may be only a few milliseconds because the thread spends most of the time blocked/waiting.
- If the method parses JSON and computes for 400 ms, CPU time can be closer to wall-clock time, depending on scheduling and other waits.

| Activity | Wall-clock time | Thread CPU time | Investigation approach |
|---|---:|---:|---|
| Sorting a large array | High | Usually high | CPU stack profiling |
| Waiting on socket/database | High | Low while waiting | JFR SocketRead / DB tracing |
| Waiting on monitor/lock | High | Low while blocked | Monitor/park events |
| Computing in a native library | High | Can be high | CPU-time profiling, including native stacks |
| Thread sleeping or parked | High | Nearly zero growth while waiting | Thread/synchronization events |

CPU time across multiple threads can sum to more than wall-clock duration. For instance, 8 threads running simultaneously on CPU for 1 second can accumulate nearly 8 CPU-seconds if enough cores are available and there is no throttling. Therefore, do not divide total CPU time by wall-clock time and call that the latency of a single request.

### 2.1. CPU utilization is not a method profile

Metrics also differ in scope:

- **Machine CPU utilization:** how busy the entire host or container host's CPUs are.
- **JVM CPU utilization:** the portion of CPU used by the JVM process.
- **Thread CPU time/load:** CPU consumed by individual threads.
- **Method profile:** which stack traces appear in thread samples.
- **Wall-clock latency:** time from start to completion of an operation.

High CPU utilization signals that investigation is needed, but does not identify which method caused it. A stack profile locates call paths; CPU load events clarify the scale and distribution of load.

## 3. CPU sampling options in JFR

Java 25 has two stack-sampling approaches to distinguish:

1. **Method/execution sampling:** JFR samples threads executing Java code via the `jdk.ExecutionSample` event.
2. **CPU-time sampling:** JEP 509 adds the `jdk.CPUTimeSample` event on Linux, sampling by CPU time consumed by the thread and covering both Java and native execution.

Additionally, `jdk.CPULoad` and `jdk.ThreadCPULoad` provide JVM/machine/thread CPU load, though they do not replace stack traces.

| Event/mechanism | What does it measure or record? | Native code | Platform |
|---|---|---|---|
| `jdk.ExecutionSample` | Stack sample of a thread executing Java code | Does not sample native execution like CPUTimeSample | HotSpot platforms supporting JFR |
| `jdk.CPUTimeSample` | Stack sample based on consumed CPU time | Yes, includes Java and native execution | Linux, experimental |
| `jdk.CPUTimeSamplesLost` | Number of lost CPU-time samples | Applies to the CPU-time sampler | Linux, experimental |
| `jdk.ThreadCPULoad` | Periodic per-thread CPU load | Does not provide stack traces for method attribution | As supported by runtime/JFR |
| `jdk.CPULoad` | JVM and machine CPU load | Does not provide stack traces | As supported by runtime/JFR |

**Do not confuse CPUTimeSample with ThreadCPULoad:** the former provides stack samples based on CPU time; the latter shows which threads use more CPU without identifying specific call paths.

## 4. JEP 509 — JFR CPU-Time Profiling in Java 25

JEP 509 brings CPU-time profiling into JFR as an **experimental feature**. On Linux, it uses CPU-time timers and the `SIGPROF` signal to request thread sampling based on consumed CPU time. Unlike elapsed-time interval sampling, the sampler focuses on threads actively using CPU.

### 4.1. Why is CPU-time profiling needed?

With `jdk.ExecutionSample`, JFR only samples threads running Java code. That works well for many pure-Java applications, but can miss CPU consumed inside native code.

For example, an application calling a native library via JNI or FFM:

~~~text
OrderService.process()
  -> NativeCrypto.encrypt()
      -> native library
          -> CPU-intensive native routine
~~~

Java stack samples may show the Java method calling the native entry point, without fully describing the native routine executing underneath. `jdk.CPUTimeSample` can sample native execution as well, helping the profile better reflect CPU spent in those segments.

### 4.2. Status and support scope

**Experimental · Linux only**

Limitations to understand before enabling:

- JEP 509 is still marked **experimental** in the JDK 26 Oracle Migration Guide.
- Supported only on Linux; do not use as a general CPU profiling workflow for Windows/macOS.
- The `jdk.CPUTimeSample` event is not enabled by default.
- The mechanism relies on the CPU-time sampler and `SIGPROF`, so behavior depends on compatible Linux/JDK/runtimes.
- Samples can be lost or fail stack capture; diagnostic events and recording quality must be checked.
- Sampling period/throttle affects event volume, granularity, and overhead.

Experimental does not mean deprecated or legacy. It means the API/behavior does not yet carry the same stability guarantee as a product feature; enable it deliberately, verify on the target JDK/platform, and keep a fallback plan.

### 4.3. How does JEP 518 relate?

**JEP 518 — JFR Cooperative Sampling** improves HotSpot's stack sampling mechanism: stack walking occurs at safepoints while reducing safepoint bias, making sampling safer and more scalable.

JEP 509 and JEP 518 complement each other:

- JEP 518 improves how HotSpot walks stacks safely.
- JEP 509 adds CPU-time-based sampling on Linux.
- `jdk.ExecutionSample` remains useful for cross-platform Java execution profiles.
- `jdk.CPUTimeSample` expands visibility into native execution and CPU time.

Do not assume JEP 518 automatically turns `jdk.ExecutionSample` into a CPU-time profiler or makes JEP 509 cross-platform.

## 5. Understanding the `jdk.CPUTimeSample` event

The `jdk.CPUTimeSample` event records a thread stack snapshot from the CPU-time sampler. In JDK 25, important fields include:

| Field | Meaning during analysis |
|---|---|
| `stackTrace` | Call stack captured at the sample |
| `eventThread` | Sampled thread |
| `samplingPeriod` | CPU-time interval corresponding to the sample |
| `failed` | Indicates whether stack trace capture failed |
| `biased` | Indicates whether the sample was safepoint-biased |

Read these fields to judge whether the profile is trustworthy. If many samples have `failed=true` or a substantial share have `biased=true`, revisit the runtime, recording, and interpretation before concluding.

### 5.1. Sampling period and throttle

The event has a `throttle` setting. It can cap the event emission rate (e.g., `500/s`) or set a CPU-time period (e.g., `10ms`). Shorter periods usually yield more samples, but also increase data volume and potential overhead.

Example configuring a 10 ms CPU-time period:

~~~text
jdk.CPUTimeSample#enabled=true
jdk.CPUTimeSample#throttle=10ms
~~~

Another configuration can cap the event rate:

~~~text
jdk.CPUTimeSample#enabled=true
jdk.CPUTimeSample#throttle=500/s
~~~

Do not pick the fastest throttle by default. Start with a sensible configuration in a test environment, inspect event volume, and measure overhead before applying to production.

### 5.2. The `jdk.CPUTimeSamplesLost` event

`jdk.CPUTimeSamplesLost` records lost CPU-time samples. Inspect the `lostSamples` field and associated thread if present. Lost samples can render hot-method rankings incomplete; a recording with high sample loss should not be treated as a pristine profile.

Additionally, `jdk.CPUTimeSample` has the `failed` field to indicate cases where stack capture failed. Distinguish the two situations:

- **Lost samples:** the sampler failed to record some samples at all.
- **Failed stack capture:** a sample event was processed, but the desired stack trace could not be captured.

Do not look solely at total event count while ignoring these quality indicators.

## 6. Starting CPU-time profiling on Linux

### 6.1. Recording at application launch

On Linux with a JDK supporting JEP 509:

~~~bash
java -XX:StartFlightRecording:settings=profile,filename=cpu-time.jfr,duration=60s,jdk.CPUTimeSample#enabled=true -jar app.jar
~~~

You can specify `throttle` explicitly:

~~~bash
java -XX:StartFlightRecording:settings=profile,filename=cpu-time.jfr,duration=60s,jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=10ms -jar app.jar
~~~

Parameters:

- `settings=profile`: enables the richer profile event set over the default configuration.
- `filename`: output recording file.
- `duration=60s`: limits recording duration.
- `jdk.CPUTimeSample#enabled=true`: enables the CPU-time sampling event.
- `jdk.CPUTimeSample#throttle=10ms`: optional tuning of the CPU-time period.

The standard JFR profile template does not automatically enable `CPUTimeSample`; you must enable the event explicitly. When running on unsupported platforms, use standard execution sampling and verify event metadata/runtime rather than assuming the command produced CPU-time samples.

### 6.2. Attaching to a running JVM with `jcmd`

List processes:

~~~bash
jcmd -l
~~~

Start a recording:

~~~bash
jcmd <pid> JFR.start name=cpu-time settings=profile duration=60s filename=cpu-time.jfr jdk.CPUTimeSample#enabled=true jdk.CPUTimeSample#throttle=10ms
~~~

Check the recording:

~~~bash
jcmd <pid> JFR.check
~~~

Dump the recording:

~~~bash
jcmd <pid> JFR.dump name=cpu-time filename=cpu-time-snapshot.jfr
~~~

Stop the recording:

~~~bash
jcmd <pid> JFR.stop name=cpu-time
~~~

`jcmd` must run on the same host and under the same effective user/group as the target JVM. Inside containers, run in the appropriate container/namespace or use an appropriate PID/attach mechanism. If attach fails, verify PID, permissions, and matching JDK tools/runtime.

### 6.3. Confirming events are present in the recording

Before analyzing, inspect the summary:

~~~bash
jfr summary cpu-time.jfr
~~~

Print CPU-time events:

~~~bash
jfr print --events jdk.CPUTimeSample,jdk.CPUTimeSamplesLost cpu-time.jfr
~~~

Inspect metadata:

~~~bash
jfr metadata --events jdk.CPUTimeSample
~~~

Generate a hot-methods table using the view provided in JDK 25:

~~~bash
jfr view cpu-time-hot-methods cpu-time.jfr
~~~

If the view is missing or events do not appear, check the JDK build, OS, enabled settings, recording duration, and workload. A `.jfr` file created without error does not mean `CPUTimeSample` was enabled or captured samples.

## 7. Analyzing hot methods and stack traces

A useful CPU-time profile must answer three questions:

1. Which threads are consuming CPU?
2. Which methods appear in the stacks of CPU-time samples?
3. Which callers drive execution into those methods?

### 7.1. Hot methods

Hot methods are methods with a high share of samples in the recording. They are candidates for investigation, not automatically bugs.

Illustrative table example:

| Method | Sample share | Follow-up question |
|---|---:|---|
| `com.example.crypto.NativeCipher.encrypt` | 34% | Is the native routine doing more work than expected? |
| `com.example.json.JsonEncoder.write` | 22% | Is there repeated serialization or intermediate output creation? |
| `com.example.order.PriceCalculator.calculate` | 16% | Is there a CPU-heavy algorithm or loop? |
| `java.util.HashMap.getNode` | 9% | Are there repeated lookups, hash collisions, or skewed key distribution? |
| `com.example.trace.ContextFormatter.format` | 6% | Is logging/tracing allocating many strings? |

These percentages are illustrative only to demonstrate interpretation. Use results from a real recording and document the capture window, workload, and sample count.

### 7.2. Self time and inclusive time

- **Self time:** time/samples attributed directly to the method itself, excluding child methods.
- **Inclusive time:** time/samples of the method plus all methods called beneath it in the call tree.

If a parent method has high inclusive time but low self time, the cost may reside in child methods. Optimizing the parent without locating the hot child method may not reduce CPU.

### 7.3. Reading a call tree from leaf up to caller

An illustrative stack:

~~~text
com.example.api.OrderController.handle
  com.example.order.OrderService.process
    com.example.crypto.CryptoService.encrypt
      com.example.nativecrypto.NativeBridge.invoke
        native library frame
~~~

How to read it:

1. Start from leaf frames with significant CPU samples.
2. Determine whether the frame is native or Java.
3. Walk upward to callers to identify the business operation initiating the work.
4. Check whether the method lies on a critical request path or a background worker.
5. Correlate with request rate, CPU load, and latency.
6. Determine whether the cost stems from algorithm, serialization, native call, or repeated operations.

Do not optimize a helper method just because it shows up in many stacks; examine the call paths, operation frequency, and whether total work can be reduced.

## 8. When to use `ExecutionSample` vs. `CPUTimeSample`?

This is the central decision of the lesson.

| Scenario | Appropriate choice | Reason |
|---|---|---|
| Pure-Java application, cross-platform | `jdk.ExecutionSample` | Available on HotSpot platforms supporting JFR |
| High CPU in Java methods | `jdk.ExecutionSample` and `jdk.ThreadCPULoad` | Identifies hot stacks and CPU-heavy threads |
| Application with JNI/FFM/native libraries | `jdk.CPUTimeSample` on Linux | Can sample native execution as well |
| Need CPU-time profile rather than wall-clock method sampling | `jdk.CPUTimeSample` on Linux | Samples are triggered by CPU time |
| Windows or macOS | `jdk.ExecutionSample` and platform-compatible profiler | JEP 509 does not support these operating systems |
| Need overall CPU utilization | `jdk.CPULoad` | Measures JVM and host load, not just methods |
| Need to know which threads consume CPU | `jdk.ThreadCPULoad` | Tracks per-thread CPU load |

### 8.1. Do not use `ExecutionSample` to conclude native code uses no CPU

If an application calls native code heavily, a Java profile may show the Java caller while missing execution inside the native library. In that case:

- Process CPU utilization can be high.
- Java execution samples may fail to account for all CPU.
- `CPUTimeSample` on Linux can reveal native frames and CPU-time distribution more clearly.

This is an ideal case to test JEP 509, provided the runtime supports it and recording quality is adequate.

### 8.2. Do not use `CPUTimeSample` to analyze I/O waiting

A thread waiting on a socket or database does not continuously consume CPU while waiting. A CPU-time profile may not show that wall-clock latency. Use duration events such as `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, `jdk.FileWrite`, and distributed traces to investigate wait time.

## 9. CPU load events: from process down to thread

### 9.1. `jdk.CPULoad`

`jdk.CPULoad` tracks JVM and whole-machine CPU usage. When machine CPU is high while JVM CPU is low, another process or container/host workload may be consuming CPU.

### 9.2. `jdk.ThreadCPULoad`

`jdk.ThreadCPULoad` provides per-thread CPU load. It helps rank threads for investigation, though it is not a stack-sample event. Pair it with `jdk.ExecutionSample` or `jdk.CPUTimeSample` to find methods inside those threads.

### 9.3. `ThreadMXBean` when measuring a specific thread

The Java Management API provides `ThreadMXBean` to read thread CPU time if supported and enabled by the JVM:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public class ThreadCpuTimeExample {

    public static void main(String[] args) {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        if (!bean.isThreadCpuTimeSupported()) {
            System.out.println("Thread CPU time is not supported");
            return;
        }

        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long before = bean.getCurrentThreadCpuTime();

        doCpuWork();

        long after = bean.getCurrentThreadCpuTime();

        if (before >= 0 && after >= before) {
            long elapsedCpuNanos = after - before;
            System.out.println("CPU time (ns): " + elapsedCpuNanos);
        }
    }

    private static void doCpuWork() {
        long value = 0;
        for (int i = 0; i < 10_000_000; i++) {
            value += i;
        }
        if (value == Long.MIN_VALUE) {
            System.out.println(value);
        }
    }
}
~~~

This example measures cumulative CPU time of the **current thread** across a method invocation. It does not automatically produce a stack profile or attribute CPU time to individual child methods. For production measurements, evaluate the cost of enabling CPU-time measurement on the specific JVM and avoid adding instrumentation that perturbs the workload.

## 10. Native code and FFM: analyzing the entire call path

A modern Java application may invoke native code via JNI or FFM. Examples:

- Native encryption/decryption libraries.
- Compression, image, or audio processing libraries.
- Database clients/native transports.
- Scientific, numerical, or machine-learning libraries.
- FFM downcalls to C/C++ functions.

In these cases, `CPUTimeSample` can add visibility into CPU time spent during native execution.

### 10.1. Native frames may lack symbols

If a native library has stripped symbols or lacks debug symbols, stacks may show incomplete addresses/frames. That does not mean native code is not consuming CPU.

To improve analysis:

1. Use binary builds with appropriate symbols in profiling environments.
2. Record the build ID and native library version alongside the recording.
3. Verify JDK, CPU architecture, and native library version.
4. Use platform-appropriate symbolization/toolchains.
5. Cross-reference native stacks with source/build metadata.

Do not share binaries containing sensitive symbols outside the organization without access controls.

### 10.2. Distinguish native execution from waiting in native code

Not every thread inside a native frame is consuming CPU. A thread may be in a native blocking call waiting on I/O. Inspect thread state, CPU-time sampling, and duration events; do not draw conclusions from frame names alone.

## 11. Interpreting lost samples and biased samples

CPU-time profiling is sampling. Reliability depends on sample count, stack quality, and workload.

| Signal | Meaning | Action |
|---|---|---|
| `CPUTimeSamplesLost` with large `lostSamples` | The sampler dropped many samples | Lower event volume/throttle, extend capture window, and remeasure |
| `CPUTimeSample.failed=true` | Stack trace could not be captured | Check runtime, native state, and failure rate |
| `CPUTimeSample.biased=true` | Sample has safepoint bias | Inspect ratio and distribution; avoid over-interpreting |
| Very few samples | Recording too short or low-CPU workload | Record longer under the same workload |
| Native frames lack symbols | Missing symbol/debug metadata | Use symbolized native builds and symbolization |
| Profile differs widely between runs | Unstable workload or environment | Fix workload, CPU quota, and runtime conditions |

### 11.1. Do not convert sample counts into CPU seconds

If a method has 500 samples, you cannot automatically conclude it used 5 seconds of CPU merely by multiplying sample count by a fixed interval. Use JFR's CPU-time analysis views and check `samplingPeriod`, throttle, lost samples, and how the tool aggregates data.

If you need total CPU time measurements, cross-check with OS/container metrics or `ThreadMXBean` in an appropriate scope. Stack profiles attribute causes by method/call path; overall CPU metrics confirm magnitude.

## 12. Systematic workflow for finding high-CPU root causes

A repeatable workflow:

1. Record timestamp, CPU level, replica count, request rate, latency, and container CPU quota.
2. Determine whether the JVM or another process is using CPU via `jdk.CPULoad` and OS metrics.
3. Check which threads consume CPU via `jdk.ThreadCPULoad`.
4. On supported platforms, collect `jdk.ExecutionSample` or `jdk.CPUTimeSample`.
5. Check event volume, sampling period, lost samples, failed stacks, and biased samples.
6. Open hot methods/call tree and locate leaf methods with high share.
7. Correlate with native frames, GC, locks, socket/file I/O, and thread roles.
8. Formulate one specific hypothesis: algorithm, loop, serialization, native call, contention, or workload.
9. Change one factor and rerun the same benchmark.
10. Compare CPU time, throughput, latency, and the post-optimization profile.

~~~mermaid
flowchart TD
    A["High CPU or lower throughput"] --> B["Compare machine/JVM CPU"]
    B --> C["Select high-CPU-load threads"]
    C --> D{"Significant native execution?"}
    D -- "No / other platform" --> E["ExecutionSample + ThreadCPULoad"]
    D -- "Yes and running on Linux" --> F["CPUTimeSample (experimental)"]
    E --> G["Hot methods / call tree"]
    F --> H["Check lost, failed, biased samples"]
    H --> G
    G --> I["Find leaf method and caller"]
    I --> J["Correlate GC, locks, I/O, native symbols"]
    J --> K["Hypothesize and optimize one factor"]
    K --> L["Benchmark and re-record JFR"]
~~~

## 13. Practical scenario: Java service calling native crypto

A service encrypts payloads before writing to storage. After a library upgrade, CPU climbs while the Java method profile shows only brief wrapper methods.

Investigate in order:

- `jdk.CPULoad` confirms the JVM process uses high CPU.
- `jdk.ThreadCPULoad` shows request worker threads consume most of the CPU.
- `jdk.ExecutionSample` shows stacks stopping primarily at the Java native bridge.
- On Linux, enable `jdk.CPUTimeSample` to capture native frames as well.
- CPU-time hot methods show most samples inside the native encryption routine.
- Check build ID/symbols to identify the exact native function.
- Correlate payload size, cipher configuration, and encryptions per request.

A hypothesis may be that the new native library uses a more CPU-intensive algorithm or code path. The next step is benchmarking the library standalone with identical payloads and comparing cipher configurations. Do not rush to add worker threads; if CPU is the bottleneck, raising concurrency can worsen contention or throttling.

## 14. Practical scenario: high CPU profile yet stable request latency

A batch service processes heavy parallel work. The CPU-time profile shows one method taking a large share, yet per-request latency still meets targets.

This is not automatically a bug. Ask:

- Does the method deliver the required throughput?
- Is CPU approaching quota or causing throttling?
- Are P99 latency and queue backlog growing?
- Can method cost be lowered without increasing memory/GC?
- Does CPU time/request decrease after optimization?

CPU optimization is worthwhile only when it improves a measurable objective: lowering infrastructure cost, raising throughput, reducing throttling, or improving latency. A hot method may simply be the core business computation and have no substantial room for elimination.

## 15. Benchmarking before and after optimization

To verify a change, hold fixed:

- Same JDK vendor/build, JVM flags, and garbage collector.
- Same CPU model/architecture or instance/container type.
- Same CPU quota, memory limit, and replica count.
- Same dataset, payload, concurrency, and request rate.
- Same warm-up and measurement durations.
- Same recording type and sampling throttle.

### 15.1. Metrics to compare

| Metric | Question answered |
|---|---|
| CPU seconds/process | How much total CPU did the process use? |
| CPU seconds/request | Did the CPU cost per request decrease? |
| CPU utilization | Is the process CPU-saturated? |
| Throughput | Is more work being completed? |
| P50/P95/P99 latency | Did tail latency improve? |
| Hot-method share | Which call paths account for large sample shares? |
| Lost/failed/biased samples | Is profile quality adequate? |
| Allocation/GC | Did CPU optimization raise memory pressure? |
| Container throttling | Did cgroup CPU limits skew results? |

### 15.2. Do not optimize based solely on hot-method percentage

If method A accounts for 50% of CPU before optimization and 70% afterward, that does not necessarily mean A became slower. Other methods may have sped up, increasing A's relative share. Compare **absolute CPU time or CPU time/request**, not just flame-graph percentages.

### 15.3. Repeat runs and watch for noise

Run multiple trials and use medians or distributions rather than relying on a single run. If a `CPUTimeSample` recording shows significant sample loss, adjust throttle or workload before drawing conclusions. Also watch CPU frequency scaling, noisy neighbors, cgroup throttling, and background jobs.

## 16. Overhead and profiling safety

CPU-time profiling adds work for the sampler and event recording. Overhead depends on CPU load, thread count, throttle, stack depth, native frames, and recording duration.

Operational principles:

- Start with short recordings in staging/canary.
- Use a moderate throttle; raise granularity only when needed.
- Check recording size and sample loss.
- Measure overhead against a baseline without `CPUTimeSample` enabled.
- Do not run CPU-sensitive benchmarks simultaneously with multiple other profilers without evaluating impact.
- Restrict access permissions and retention on `.jfr` files.
- Do not write tokens, passwords, request bodies, or secrets into custom events.
- Scrub sensitive system properties/environment events before sharing recordings.

JFR typically has low overhead with proper settings, but not every profiling event is free. Specifically, do not leave heavy profiling running continuously when only a short incident investigation is needed.

## 17. When not running on Linux or JEP 509 is unavailable

Not every environment can enable `CPUTimeSample`. Current options:

| Environment | Analysis approach |
|---|---|
| Linux + JDK supporting JEP 509 | `jdk.CPUTimeSample` + `jdk.CPUTimeSamplesLost` |
| Windows/macOS | `jdk.ExecutionSample`, `jdk.ThreadCPULoad`, JMC |
| Java-only workload | `jdk.ExecutionSample` is usually sufficient to find hot methods |
| Native-heavy workload on platforms without JEP 509 | Use a suitable native/platform profiler, then correlate with JFR and symbols |
| Need to measure CPU time of one thread in test code | `ThreadMXBean` if supported by the JVM |

Do not enable an experimental option and assume it works on every OS. Check `java -version`, the OS, `jfr metadata`, and actual recordings before analyzing.

## 18. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| No `jdk.CPUTimeSample` | Event not enabled, JDK/platform unsupported, or workload uses no CPU | Check JDK, Linux, settings, and `jfr summary` |
| Events present but no stacks | Stack capture failed or native state could not be walked | Check `failed` field, runtime, and symbols |
| High CPU yet low `ExecutionSample` | CPU consumed in native code or sampler lacked data | On Linux try `CPUTimeSample` if supported |
| `CPUTimeSample` missing on Windows | JEP 509 is Linux-only | Use `ExecutionSample` and a platform-compatible profiler |
| Rising `CPUTimeSamplesLost` | Event emission exceeds write capacity or throttle is too high | Lower sampling rate, shorten recording, check storage |
| Many biased samples | Samples have safepoint bias | Check biased rate and avoid concluding from short profiles |
| Hot methods differ across two runs | Workload, CPU quota, or scheduling differed | Fix workload and environment |
| Native frames show addresses only | Missing symbol/debug information | Obtain symbols for the exact build and symbolize |
| High CPU profile yet stable latency | Workload is CPU-bound but within capacity | Evaluate CPU cost/request and SLOs before optimizing |
| Low CPU yet high latency | Threads waiting on I/O/locks or dependencies | Use JFR duration events and tracing |
| JFR cannot attach | Wrong PID, permissions, or container namespace | Run `jcmd` in the right host/container and user |
| Recording too large | Throttle too fast, long duration, or many stack events | Adjust throttle/duration and event settings |

## 19. Practice exercises

**Exercise 1 — CPU time and wall-clock:** write a CPU-bound computation method and a socket-waiting method. Compare wall-clock duration against thread CPU time; explain the difference.

**Exercise 2 — ExecutionSample:** create a repetitive Java computation workload. Record a JFR profile, inspect `jdk.ExecutionSample`, and find hot methods using JMC.

**Exercise 3 — ThreadCPULoad:** create multiple worker threads with different workloads. Identify high-CPU threads using `jdk.ThreadCPULoad`, then inspect their stack samples.

**Exercise 4 — CPUTimeSample:** on Linux with a JDK supporting JEP 509, enable `jdk.CPUTimeSample`. Use `jfr view cpu-time-hot-methods` to analyze results.

**Exercise 5 — Native code:** call a native function with substantial CPU workload via JNI or FFM. Compare stacks observed with `ExecutionSample` vs. `CPUTimeSample`.

**Exercise 6 — Sample quality:** inspect `samplingPeriod`, `failed`, `biased`, and `CPUTimeSamplesLost`. Test two different throttles and explain the effect on event volume.

**Exercise 7 — Call tree:** pick a hot method, identify self time/inclusive time, leaf frame, and caller. Propose an evidence-backed change.

**Exercise 8 — Do not confuse I/O:** create a request waiting on a remote service. Correlate the CPU-time profile with `SocketRead` duration and explain why a slow request does not mean high CPU.

**Exercise 9 — Benchmark:** optimize a CPU-bound method, run identical workloads before/after, and compare CPU seconds/request, throughput, P99 latency, and profiles.

**Exercise 10 — Platforms:** test on Linux and an OS that does not support JEP 509. Record which events are available and choose an alternative approach.

## 20. Completion checklist

- [ ] Distinguish CPU time, wall-clock duration, and CPU utilization.
- [ ] Understand the limitation of `jdk.ExecutionSample` for native execution.
- [ ] Correctly state that JEP 509 is experimental and Linux-only in JDK 25/26.
- [ ] Know that `jdk.CPUTimeSample` is disabled by default.
- [ ] Know `jdk.CPUTimeSamplesLost` and how to check sample loss.
- [ ] Read `samplingPeriod`, `failed`, `biased`, and stack traces.
- [ ] Know how to configure `jdk.CPUTimeSample#enabled` and `throttle`.
- [ ] Use `jfr view cpu-time-hot-methods` and `jfr print`.
- [ ] Distinguish `jdk.ThreadCPULoad` from CPU-time stack samples.
- [ ] Know how to use JEP 518 to understand cooperative stack sampling.
- [ ] Read hot methods, self time, inclusive time, and call trees.
- [ ] Verify native symbols when applications call JNI/FFM.
- [ ] Correlate CPU profiles with GC, locks, I/O, and container CPU quota.
- [ ] Measure overhead and repeat pre/post-optimization benchmarks.
- [ ] Do not treat sample counts as invocation counts or absolute CPU seconds.
- [ ] Have a suitable profiling plan when not running on Linux.

## Official references

- [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): goals and scope of CPU-time profiling in JDK 25.
- [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): stack walking at safepoints and reducing safepoint bias.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms CPU-time profiling on Linux is experimental.
- [Oracle JDK 26 — Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/jdk-migration-guide.pdf): continues marking JFR CPU-time profiling as experimental in JDK 26.
- [Oracle JDK 25 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): how to read `jdk.CPULoad`, `jdk.ThreadCPULoad`, and method samples.
- [Oracle JDK 25 — jcmd command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): starting, checking, dumping, and stopping JFR recordings.
- [Oracle JDK 25 — jfr command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr print`, `jfr view`, `jfr metadata`, and `jfr summary`.
- [What's new for JFR in JDK 25 — JDK Flight Recorder maintainer](https://egahlin.github.io/2025/05/31/whats-new-in-jdk-25.html): examples enabling `CPUTimeSample` and distinguishing `ExecutionSample`/native sampling.
- [JDK 26–27: What's new in JFR — JDK Flight Recorder maintainer](https://egahlin.github.io/2026/05/26/whats-new-in-jdk-26-27.html): context on JFR maintenance after JDK 25.
- [Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): API for measuring thread CPU time and support limits.

## Conclusion

**CPU-time profiling answers which methods and call paths consume CPU, especially when part of the work executes in native code.** Standard JFR with `jdk.ExecutionSample` remains the cross-platform choice for Java execution; `jdk.ThreadCPULoad` and `jdk.CPULoad` help locate high-CPU threads and processes. On Linux, JEP 509 adds `jdk.CPUTimeSample` to sample by CPU time and observe both Java and native execution.

JEP 509 remains experimental in the JDK 26 documentation, is Linux-only, and is disabled by default. Enable it deliberately, check lost/failed/biased samples, read hot methods together with call trees, and correlate with workload, GC, I/O, native symbols, and container quotas. **Optimization conclusions are trustworthy only when profile quality is sound, measurements are repeated, and CPU cost/request or performance targets genuinely improve.**
