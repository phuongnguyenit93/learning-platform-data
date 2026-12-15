# Experimental Status of JFR CPU-Time Profiling in JDK 25

> **Chapter:** CPU-time profiling
>
> **Scope:** JDK 25, JEP 509 — **JFR CPU-Time Profiling (Experimental)**. This is an experimental feature that can be enabled for evaluation in a Linux environment. This lesson explains its support status, differences from `jdk.ExecutionSample`, how to collect recordings, and how to interpret the data so that experimental results are not treated as an absolute CPU measurement.

## 1. Why does JFR need CPU-time profiling?

JFR already has method sampling to show where threads are while running. However, **execution time (wall-clock/execution time) and CPU time are two different quantities**:

- A matrix-computation method may run continuously on the CPU. Its wall-clock time and CPU time are usually close.
- A method calling an HTTP service may take 800 ms waiting on the network while consuming only a few milliseconds of CPU. High wall-clock time does not mean the method burns a lot of CPU.
- An application using JNI or the Foreign Function & Memory API may consume CPU in native code. Traditional JFR method sampling does not fully reflect native frames in the way the new CPU-time sampler does.

JEP 509 adds the `jdk.CPUTimeSample` event to sample according to **each thread's CPU time** on Linux. This event can capture the stack when a thread is executing Java or native code, helping identify methods that genuinely consume CPU in situations where I/O wait time skews how a profile is read.

This feature adds another perspective to existing JFR capabilities. It does not replace `jdk.ExecutionSample`, `jdk.CPULoad`, `jdk.ThreadCPULoad`, or OS-level CPU measurement tools.

## 2. Status of JEP 509 in Java 25

**Status in JDK 25: Experimental.**

**JFR CPU-Time Profiling is an experimental feature in JDK 25.** Oracle explicitly documents this status in the JDK 25 changes documentation. The Oracle JDK 26 Migration Guide (March 2026), in its summary of JDK 25 changes, still notes CPU-Time Profiling as experimental; therefore, it should not be treated as a stable API merely because JEP 509 was integrated into the release.

Practical implications:

1. The related event is marked with the `@Experimental` annotation.
2. Event structure, sampling behavior, or configuration may change across JDK releases.
3. JFR visualization tools may hide experimental events by default or require the user to enable displaying them.
4. The feature is available only on Linux in JDK 25; do not assume the same command will work on Windows or macOS.
5. The event is disabled by default. To evaluate it, you must enable it explicitly in the recording.

This is an **experimental JFR event**, not a typical experimental VM option. You do not need to add `-XX:+UnlockExperimentalVMOptions` to enable the event. You only need to configure `jdk.CPUTimeSample#enabled=true` in the recording.

If an application requires a stable profiling mechanism across all platforms, continue using widely supported JFR events and profiling tools approved by your organization. Only enable JEP 509 in controlled experiments after explicitly accepting the risk of change.

## 3. How does CPUTimeSample differ from ExecutionSample?

| Characteristic | `jdk.ExecutionSample` | `jdk.CPUTimeSample` |
| --- | --- | --- |
| Sampling mechanism | On a wall-clock interval of the method sampler | According to the amount of CPU time the thread has consumed |
| Code scope | Primarily stacks of threads running Java code | Stacks of threads running Java or native code |
| Threads waiting on I/O/lock | Not a sampling target when the thread is not running Java code | Does not accrue CPU time while waiting; therefore not counted as waiting time |
| Platforms in JDK 25 | Available on JDK platforms that support JFR | Linux-only |
| Status | Current standard JFR event | Experimental |
| Default configuration | Enabled in standard recording profiles | Disabled by default, opt-in required |

`ExecutionSample` answers the question: *During the sampling ticks, which method was the program most often executing?* `CPUTimeSample` answers closer to: *When threads were actually consuming CPU, which stacks appeared in the CPU-time samples?*

For example, the following two methods have similar completion times:

- `oneSlowRequest()` sends one request and waits a long time for the response.
- `tenFastRequests()` sends ten small requests, processes more data, and completes in a similar elapsed time.

An execution-time profile may show both taking comparable time. A CPU-time profile can show that `tenFastRequests()` uses more CPU because it performs more computational work. This is why having an additional CPU-time perspective is useful.

**Note:** `CPUTimeSample` is still sampling. It does not measure and sum every exact CPU cycle per method like a comprehensive hardware counter. Interpret sample counts as statistical evidence, combined with real metrics and workload data.

## 4. Conceptual mechanism of operation

JDK 25 uses the Linux CPU timer mechanism to issue sampling requests based on CPU time. JFR receives the request, safely collects the stack via cooperative stack walking related to JEP 518, and writes the `jdk.CPUTimeSample` event.

~~~mermaid
flowchart TD
    A["Thread runs Java or native code on Linux"] --> B["Thread CPU time increases"]
    B --> C["Linux CPU timer emits sampling request"]
    C --> D["JFR requests stack collection"]
    D --> E["Cooperative stack walking at safepoint"]
    E --> F["Record jdk.CPUTimeSample"]
    F --> G[".jfr file"]
    G --> H["jfr view / JDK Mission Control"]
~~~

The difference is that the sampling moment is tied to **consumed CPU time**, not merely a wall-clock interval. A thread blocked waiting on I/O does not consume CPU while waiting and therefore does not continually generate samples like a thread doing computation.

JEP 518 helps JFR walk stacks at safepoints more safely and reduces safepoint bias. Even so, the CPU-time event still includes a `biased` field so analysts can identify samples that remain associated with safepoint bias.

## 5. Related events and meaning of each field

### 5.1. `jdk.CPUTimeSample`

This event records one CPU-time sample. In JDK 25, the main fields include:

| Field | Meaning | When analyzing |
| --- | --- | --- |
| `eventThread` | Sampled thread | Group samples by thread to see which threads consume CPU. |
| `stackTrace` | Stack trace at the time of sampling; may be absent | Identify the methods and call chains involved. |
| `failed` | Indicates whether stack capture failed | If `true`, do not interpret the event as a successful stack. |
| `samplingPeriod` | Actual CPU-time sampling period | Check the effective sampling frequency. |
| `biased` | Indicates whether the sample is safepoint-biased | Assess the impact of bias when evaluating reliability. |

If `failed=true`, the stack trace may be `null`. Do not discard this information when assessing recording quality; a high rate of failed samples can make a profile unrepresentative.

### 5.2. `jdk.CPUTimeSamplesLost`

JDK 25 also includes the `jdk.CPUTimeSamplesLost` event, which records the number of lost samples. The sampler uses a bounded queue; if samples cannot be processed in time, some may be lost.

The `lostSamples` field indicates the number of lost samples reported in the event. When reviewing a profile, you must inspect all of the following:

- Total successful samples.
- Samples that failed stack capture.
- Samples with safepoint bias.
- Lost samples.

A nice-looking flame graph with many failed or lost samples can still miss an important part of the workload.

## 6. Enabling CPU-time profiling at JVM startup

Minimal example on Linux with JDK 25:

~~~bash
java -XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,filename=cpu-time.jfr -jar checkout-service.jar
~~~

The option `jdk.CPUTimeSample#enabled=true` enables the event in the recording. The file `cpu-time.jfr` contains the samples collected while the application runs.

You can collect execution-time samples concurrently for comparison:

~~~bash
java -XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.ExecutionSample#enabled=true,filename=cpu-and-execution.jfr -jar checkout-service.jar
~~~

Both events can be collected in the same recording; enabling the CPU-time event does not disable or change the meaning of `jdk.ExecutionSample`.

If you need a short test run, set a duration:

~~~bash
java -XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,duration=2m,filename=cpu-time-2m.jfr -jar checkout-service.jar
~~~

Do not enable the event in production just to "try it out." Run a representative workload in a Linux test environment first, and check the event count, overhead, and sample quality.

## 7. Enabling the event on a running JVM with a custom JFC

If the application is already running, you can create a custom JFC file to enable the event and then use `jcmd` to start the recording.

Create a configuration based on `profile.jfc`:

~~~bash
jfr configure --input profile.jfc --output cpu-time-profile.jfc jdk.CPUTimeSample#enabled=true jdk.CPUTimeSample#throttle=500/s
~~~

Then attach to the JVM PID:

~~~bash
jcmd <pid> JFR.start name=cpu-time-profile settings=cpu-time-profile.jfc duration=2m filename=cpu-time-profile.jfr
~~~

Check the recording:

~~~bash
jcmd <pid> JFR.check
~~~

When the duration expires, the recording is written to the file. To stop early, use `JFR.stop` and specify `filename` to preserve the data:

~~~bash
jcmd <pid> JFR.stop name=cpu-time-profile filename=cpu-time-profile-final.jfr
~~~

Keep the custom JFC alongside the test artifacts so results can be reproduced. Do not edit `default.jfc` or `profile.jfc` directly inside the JDK directory.

## 8. Adjusting throttle to control event volume

`jdk.CPUTimeSample` has a `throttle` setting. It can be configured in one of two ways:

| Value type | Meaning | Example |
| --- | --- | --- |
| CPU-time interval | Sample each thread after a consumed amount of CPU time | `10ms` |
| Event rate limit | Limit the overall event emission rate | `500/s` |

With `10ms`, a CPU-bound thread can produce up to about 100 samples per second. When there are many hardware threads, the total event rate can scale with the number of threads actively using CPU. With `500/s`, the sampler adjusts the sampling interval to keep the total event rate near 500 events per second.

JDK 25 provides different default settings across recording templates:

| Template | `jdk.CPUTimeSample#enabled` | `throttle` |
| --- | --- | --- |
| `default.jfc` | `false` | `500/s` |
| `profile.jfc` | `false` | `10ms` |

Both templates leave the event disabled. Enabling the event is an explicit choice by the operator. For an initial test, capping the event rate with a value like `500/s` helps avoid generating excessive data on machines with many hardware threads. If higher resolution is needed, gradually increase the sampling level under a controlled workload.

Do not treat `throttle` as a fixed overhead guarantee. The actual event count also depends on the number of CPU-bound threads, hardware, recording duration, and stack-capture capability.

## 9. Reading recordings with JFR tools

First inspect the file:

~~~bash
jfr summary cpu-time.jfr
~~~

List the available views:

~~~bash
jfr view all-views cpu-time.jfr
~~~

JDK 25 builds provide views for CPU-time profiling:

~~~bash
jfr view cpu-time-hot-methods cpu-time.jfr
jfr view cpu-time-statistics cpu-time.jfr
~~~

`cpu-time-hot-methods` ranks the methods that appear most frequently at the top of the stack in CPU-time samples. `cpu-time-statistics` summarizes successful samples, failed samples, biased samples, total samples, and lost samples.

You can also inspect events directly:

~~~bash
jfr print --events jdk.CPUTimeSample,jdk.CPUTimeSamplesLost cpu-time.jfr
~~~

If a view is missing in your JDK build, check with `jfr view all-views` and `jfr metadata`. Do not assume every vendor or update release ships the exact same list of views.

### How to interpret results

1. Start with `cpu-time-hot-methods` to find methods with high sample counts.
2. Open the stack traces of the top methods to understand the callers and related work.
3. Check `cpu-time-statistics` to evaluate failed, biased, and lost samples.
4. Group by `eventThread` if you need to identify which threads consume CPU.
5. Correlate with CPU utilization, request throughput, latency, and workload during the same time window.

Sample counts are statistical estimates. Do not interpret `Percent` in a view as a percentage of total machine CPU or total process CPU unless the view defines the denominator that way.

## 10. Evaluating profile quality

Before using a profile to make optimization decisions, check data quality:

| Signal | Meaning | Action |
| --- | --- | --- |
| High `failed` count | Many sampling attempts failed to capture a stack | Check workload, recording duration, and JDK/provider; do not treat the profile as complete. |
| High `biased` count | Many stacks reflect safepoint frames rather than the expected sampling site | Account for bias when reading hot methods; cross-check with another recording. |
| Rising `lostSamples` | The sampler dropped events | Lower the event rate with a lower `throttle` or shorten the test window. |
| Too few total samples | Workload too short or CPU idle | Re-record over a sufficiently long, representative workload. |
| Hot methods swing sharply between runs | Unstable workload or sample count | Standardize input, concurrency, measurement duration, and configuration. |

Do not set a universal pass/fail threshold for failed, biased, or lost samples. Define thresholds based on your goal, actual load, and error tolerance for the investigation.

## 11. Experiment: comparing CPU time with execution time

Create a test application with two processing paths:

- A CPU-bound computation path, such as processing a large array in a loop.
- An I/O-waiting path, such as calling a slow HTTP endpoint and doing minimal data processing.

Collect both events in the same recording:

~~~bash
java -XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.ExecutionSample#enabled=true,filename=compare-sampling.jfr -jar profiling-lab.jar
~~~

Analyze:

~~~bash
jfr view cpu-time-hot-methods compare-sampling.jfr
jfr view cpu-time-statistics compare-sampling.jfr
jfr print --events jdk.ExecutionSample compare-sampling.jfr
~~~

**Questions to answer:**

1. Which method tops the CPU-time profile?
2. How does the I/O-waiting method appear in the execution-time profile?
3. Do the results change when concurrent requests increase?
4. How many samples are failed, biased, or lost?
5. When changing `throttle=500/s` to `throttle=10ms`, how do event volume and collection overhead change?

The goal is to understand the difference between thread execution time and thread CPU consumption. Do not use a single run to conclude which method is always the bottleneck.

## 12. Limitations and risks of an experimental feature

### Platform scope

- Only usable on Linux in JDK 25.
- Do not assume equivalent support on Windows, macOS, or runtimes that do not provide the same HotSpot implementation.
- Verify the deployed JDK vendor and patch level before running.

### Stability and compatibility

- The JFR event is marked `@Experimental`; its structure or behavior may change.
- JFR reader tools may hide experimental events by default.
- Do not design long-term storage formats or cross-system contracts around this event as if its schema were stable.
- Do not rely on `cpu-time-hot-methods` or `cpu-time-statistics` without verifying they exist in the target JDK build.

### Measurement quality and overhead

- Sampling is a statistical method, not an exact counter of every instruction or CPU cycle per method.
- High event rates can produce large recordings and increase processing cost.
- Failed, biased, and lost samples make data incomplete or skewed.
- Results are affected by workload, hardware thread count, JDK build, and the Linux environment.

Therefore, do not enable CPU-time profiling as a default always-on configuration in Java 25 production. If an incident requires testing in production, cap the duration and throttle, document the risks, have a fallback to standard JFR recordings, and do not use the results as the sole basis for optimization decisions.

## 13. When to use and when not to use?

| Scenario | Choice |
| --- | --- |
| Need to know which Java methods appear most when threads run | Start with `jdk.ExecutionSample` and `profile.jfc`. |
| Need to distinguish CPU-computing methods from mostly I/O-waiting methods on Linux | Try `jdk.CPUTimeSample` in a controlled environment. |
| Need stable profiling across multiple operating systems | Use widely supported JFR events or profiling tools supported on the target platform. |
| Need process/machine CPU utilization | Use `jdk.CPULoad`, `jdk.ThreadCPULoad`, and OS tools; CPUTimeSample does not replace these metrics. |
| Need a stable event contract for long-term telemetry | Do not depend on an experimental event. |
| Need to inspect native code in a Linux application | CPU-time profiling can help if the JDK build supports it and experimental status is accepted. |

## 14. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| No `jdk.CPUTimeSample` in the file | Event was not enabled or runtime does not support it | Check Linux/JDK build and the `jdk.CPUTimeSample#enabled=true` setting. |
| No events seen on Windows/macOS | JDK 25 feature is Linux-only | Use standard execution sampling events on those platforms. |
| `jfr view cpu-time-hot-methods` reports missing view | JDK/vendor build does not provide that view | Run `jfr view all-views` or use `jfr print`. |
| Missing stack trace | `failed=true` or stack trace could not be captured | Inspect event fields and recording quality; do not interpret such samples as valid stacks. |
| Many lost samples | High event rate or sampler cannot keep up | Increase throttle period or lower rate; record shorter windows and compare. |
| Heavily skewed profile | High `biased` count or unrepresentative workload | Check statistics and rerun with a standardized workload. |
| Added `-XX:+UnlockExperimentalVMOptions` but still no events | Confusing an experimental event with an experimental VM option | Enable the event with `jdk.CPUTimeSample#enabled=true`; unlocking VM options does not replace this setting. |
| GUI tool does not display the event | Viewer may hide `@Experimental` events | Check experimental-event display settings or use `jfr print`. |

## 15. Safe experimentation checklist

- [ ] Confirmed running JDK 25 on Linux.
- [ ] Confirmed the JDK vendor/build includes the `jdk.CPUTimeSample` event.
- [ ] Understood the feature is still experimental; do not treat it as a stable contract.
- [ ] Enabled the event explicitly with `jdk.CPUTimeSample#enabled=true`.
- [ ] Did not add `-XX:+UnlockExperimentalVMOptions` as a required step.
- [ ] Set an appropriate `throttle` to limit event volume.
- [ ] Ran a representative workload and collected long enough for useful samples.
- [ ] Checked `jdk.CPUTimeSamplesLost`, `failed`, `biased`, and `samplingPeriod`.
- [ ] Correlated with `jdk.ExecutionSample`, CPU metrics, and OS data.
- [ ] Did not treat a single flame graph or single run as the sole conclusion.
- [ ] Did not enable always-on in production without explicitly accepting experimental risk.
- [ ] Recorded JDK build, kernel/platform, JFC, throttle, and measurement duration for reproducibility.

## 16. References

1. [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): goals and experimental status of the feature.
2. [Oracle — Significant Changes in JDK 25 Release](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms CPU-Time Profiling on Linux and its experimental status in JDK 25.
3. [Oracle — JDK Migration Guide 26](https://docs.oracle.com/en/java/javase/26/migrate/jdk-migration-guide.pdf): March 2026 migration guide still notes CPU-Time Profiling as experimental.
4. [JDK 25 JFR Event Reference — CPUTimeSample](https://sap.github.io/jfrevents/25.html): fields, `throttle` configuration, `CPUTimeSamplesLost` event, and platform scope in JDK 25.
5. [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): cooperative stack walking mechanism supporting safe stack sampling.
6. [Oracle Java 25 — `jfr` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): how to view, print, and summarize recordings.
7. [Oracle Java 25 — JFR API and Event Settings](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event setting syntax `event-name#setting-name`.
8. [Red Hat — JDK 25 Release Notes: JFR CPU-Time Profiling](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): event is marked `@Experimental` and does not require `-XX:+UnlockExperimentalVMOptions`.

**Remember:** JEP 509 brings a new CPU-time event into JDK 25 JFR, but it remains **experimental, Linux-only, and disabled by default**. Enable it only in controlled experiments, limit the sample rate, inspect failed/biased/lost samples, and correlate with other metrics. It is a complementary lens for finding where CPU is consumed, not an absolute CPU counter or a stable foundation for every application.
