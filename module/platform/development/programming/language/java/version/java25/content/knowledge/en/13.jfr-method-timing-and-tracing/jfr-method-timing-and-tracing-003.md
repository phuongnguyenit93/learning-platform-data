# Distinguishing Method Timing Statistics from Per-Invocation Trace Events

When a Java method runs slowly, there are two distinct questions to answer:

- **How long does this method take overall?** How many times was it called, and what are the minimum, average, and maximum times?
- **How did a specific invocation unfold?** When did it start, which thread did it run on, how long did it take, and from which stack path was it called?

Java 25 brings both capabilities into **JDK Flight Recorder (JFR)** via **JEP 520 — JFR Method Timing & Tracing**. The distinction is expressed through two events:

- **jdk.MethodTiming:** aggregates execution times per method, including invocation count and min/average/max.
- **jdk.MethodTrace:** records an event for each invocation of a selected method, with timestamp, duration, thread, and stack trace.

Both use bytecode instrumentation at runtime and are configured via filters. You do not need to manually add logging to every method or write a Java agent just to measure JFR-supported methods. This lesson belongs to the **JFR Method Timing and Tracing** chapter of the **JAVA_VERSION_JAVA25** module, focusing on picking the right measurement mode, reading the data, and controlling overhead in real applications.

> **Java 25 Scope:** JEP 520 is a stable feature released in JDK 25, not a preview feature, and does not require the --enable-preview flag. This lesson also contrasts it with JFR method sampling to avoid mistaking CPU sample counts for actual invocation counts. Examples use the java, jcmd, and jfr tools bundled with JDK 25.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish a sampling profiler, method timing statistics, and per-invocation tracing.
2. Explain what jdk.MethodTiming aggregates and why reported times approximate wall-clock time.
3. Use jdk.MethodTrace to inspect individual invocations alongside stack traces.
4. Configure filters by class, method, or annotation in JDK 25.
5. Choose thresholds and throttling to control event volume and overhead.
6. Start, check, dump, and stop JFR recordings using JDK tools.
7. Read jfr view method-timing, jfr view jdk.MethodTrace, jfr view hot-methods, and jfr summary.
8. Combine timing, trace, CPU samples, and wait events to diagnose why a method is slow.
9. Understand the limits of method tracing and how to protect .jfr files in production environments.

## 2. Three Ways to Observe Methods in JFR

Not all data grouped by method means the same thing. Distinguish these three approaches:

| Observation Approach | Mechanism | Data Received | Counts Every Invocation Accurately? |
|---|---|---|---|
| **Method sampling** (jdk.ExecutionSample) | JVM periodically samples stacks of running threads | Distribution of samples by method/stack, helping locate CPU-consuming code | No |
| **Method timing** (jdk.MethodTiming) | Bytecode instrumentation measures each execution and aggregates per method | Invocation count, minimum, average, maximum duration | Has an invocation counter for instrumented methods; times are approximate |
| **Method tracing** (jdk.MethodTrace) | Bytecode instrumentation emits an event for each matching invocation | Timestamp, duration, thread, method, and stack trace of each call | Yes, for filtered invocations not dropped by threshold/throttle |

```mermaid
flowchart TD
    A["A method in the application"] --> B["JFR method sampling"]
    A --> C["JFR MethodTiming"]
    A --> D["JFR MethodTrace"]
    B --> E["Stack samples"]
    E --> F["Hot methods / CPU profile"]
    C --> G["Count + min / average / max"]
    D --> H["Separate event per invocation"]
    H --> I["Timestamp + duration + thread + stack"]
```

### 2.1. Method Sampling Answers Questions About CPU

JFR provides the **jdk.ExecutionSample** event. The JVM samples stacks of threads executing code. Methods appearing in many samples are typically where the application spends a large relative share of CPU time during the recording.

Sampling does not emit an event for every method call. If a method is invoked 100,000 times with each call being very short, the sample count will not necessarily be 100,000. Conversely, a long-running method may appear in many samples even if invoked only a few times.

Sampling also focuses on runnable/running threads. Threads that are sleeping, waiting on I/O, or waiting on a lock are typically not sampled as executing code. Thus, sampling works well for finding CPU hotspots; it is not a complete measurement of request wall-clock latency.

### 2.2. Method Timing Answers Questions About Per-Method Time Distribution

**jdk.MethodTiming** aggregates call durations for selected methods. A result row can report:

- **Invocations:** number of times the method was called in the recording window.
- **Minimum Time:** estimated minimum duration.
- **Average Time:** estimated average duration.
- **Maximum Time:** estimated maximum duration.

This data helps surface methods with high call counts, high averages, or unusual maximums. However, the summary table does not pinpoint which exact invocation was slowest, when it occurred, or which request triggered it.

### 2.3. Method Trace Answers Questions About Individual Invocations

**jdk.MethodTrace** emits a separate event for each invocation of a selected method that passes recording criteria. Each event can provide:

- Start time and duration.
- Instrumented method.
- Thread executing the invocation.
- Stack trace showing the call path.
- Ordering of invocations within the recording window.

Method trace helps investigate a specific call or reconstruct an operation's call path. In return, event counts can grow very quickly if the method is invoked at high frequency.

## 3. JEP 520 in Java 25

**JEP 520 — JFR Method Timing & Tracing** extends JFR with bytecode instrumentation to time and trace method invocations. The two primary events:

| Event | Data Shape | Use When |
|---|---|---|
| **jdk.MethodTiming** | Per-method aggregate statistics | You want to know which methods are called often and their min/average/max |
| **jdk.MethodTrace** | Per-invocation event | You want to know when a call happened, on which thread, and from which stack |

Key points:

- Only methods matching the filter are instrumented according to the configuration.
- Filters can select classes, specific methods, method names, or annotations.
- jdk.MethodTiming suits aggregating data across a recording interval.
- jdk.MethodTrace produces per-invocation detail; threshold and throttle help bound event volume.
- Method duration includes wait time inside the method, not just CPU time.
- JFR stores data in the .jfr file alongside other JVM events, allowing correlation with GC, locks, I/O, and thread events.

JEP 520 does not replace JFR sampling. The three mechanisms answer different questions and can be combined in a single investigation.

## 4. Understanding the Measured Time

A crucial point is that **wall-clock duration differs from CPU time**.

Suppose an order-processing method takes 120 ms:

- 8 ms executing on CPU.
- 70 ms waiting on the database.
- 25 ms waiting on a lock.
- 17 ms affected by scheduling and other waits.

MethodTiming and MethodTrace measure elapsed time within the instrumented method's scope. The value can include waiting time, not only time the thread spent actively running on the CPU.

| Data | What It Reflects | Cannot Conclude Directly |
|---|---|---|
| MethodTiming average/max | Statistical elapsed time inside the method | That the method used that amount of CPU time |
| MethodTrace duration | Elapsed time of a specific invocation | That all duration was caused by code in the method |
| jdk.ExecutionSample | Stacks of threads sampled while running | Total wall-clock method time or invocation count |
| jdk.JavaMonitorEnter | Recorded wait time to enter a monitor | Total database/network wait time |
| jdk.SocketRead / jdk.SocketWrite | Recorded socket operation duration | Every kind of latency in the application |

If method timing is high while method sampling shows no corresponding CPU hotspot, investigate I/O, locks, thread parks, GC, or external dependencies. If both timing and sampling point to the same method, the method may be both CPU-intensive and high-latency.

## 5. Enabling Method Timing in JDK 25

The most direct way is using the **method-timing** option of **-XX:StartFlightRecording**. For example, timing OrderService's submit method:

```bash
java -XX:StartFlightRecording=method-timing='com.example.orders.OrderService::submit',dumponexit=true,filename=method-timing.jfr \
     -jar app.jar
```

Explanation:

- method-timing tells JFR to aggregate timing for methods matching the filter.
- com.example.orders.OrderService::submit specifies the class and method to measure.
- dumponexit=true writes the recording to file on normal JVM exit.
- filename=method-timing.jfr names the recording file.
- The application runs normally on the HotSpot JVM.

This example assumes the application is packaged as app.jar and contains com.example.orders.OrderService. Replace the class and method names with actual ones from your application.

### 5.1. Reading Aggregate Results

After the recording finishes:

```bash
jfr summary method-timing.jfr
jfr view method-timing method-timing.jfr
```

The method-timing view shows a per-method statistics table, typically with these columns:

| Column | Meaning |
|---|---|
| Timed Method | Measured method name, possibly with signature |
| Invocations | Invocation count in the recording |
| Minimum Time | Estimated minimum time |
| Average Time | Estimated average time |
| Maximum Time | Estimated maximum time |

Illustrative output format example:

```text
Timed Method                                  Invocations  Minimum Time  Average Time  Maximum Time
--------------------------------------------  -----------  ------------  ------------  ------------
OrderService.submit(OrderRequest)                      80       2.1 ms        8.4 ms       47.2 ms
PaymentService.authorize(Payment)                       80       1.3 ms        5.8 ms       35.1 ms
InventoryService.reserve(String, int)                  80       0.4 ms        1.2 ms        6.8 ms
```

These numbers only illustrate the format. Do not treat them as benchmarks or performance guarantees. Actual data depends on workload, JDK build, filters, and recording window.

### 5.2. Interpreting Statistics

Suppose a method has a high invocation count, low average time, yet a maximum time many times higher than the average. That method may usually be fast while occasionally stalling due to I/O, locks, GC, or a dependency with variable latency. Looking only at the average hides tail latency.

If both invocation count and average are high, the method may be a major hotspot. Combine with hot-methods to isolate the CPU portion and with wait events to pinpoint the cause.

**Limitation:** MethodTiming provides min/average/max, not a full histogram or p95/p99 percentiles. If you need latency percentiles per request or business category, use appropriate tracing/metrics or analyze detailed events.

## 6. Enabling Method Trace to Inspect Individual Calls

Method tracing uses the **jdk.MethodTrace** event. Example recording each invocation of OrderService.submit:

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter='com.example.orders.OrderService::submit',filename=method-trace.jfr,dumponexit=true \
     -jar app.jar
```

After the application finishes:

```bash
jfr summary method-trace.jfr
jfr view --cell-height 30 --width 200 jdk.MethodTrace method-trace.jfr
```

To inspect detailed events as text:

```bash
jfr print --events jdk.MethodTrace --stack-depth 32 method-trace.jfr
```

A method trace event may display fields like:

```text
jdk.MethodTrace {
  startTime = 10:15:20.123
  duration = 43.3 ms
  eventThread = "http-nio-8080-exec-1"
  stackTrace = [
    com.example.orders.OrderController.submit(...)
    ...
  ]
  method = "com.example.orders.OrderService.submit(...)"
}
```

This is an illustrative formatting example, not real application output. When multiple invocations occur, each call is recorded as a separate event if it matches the filter and satisfies recording conditions.

### 6.1. What Else Does Method Trace Tell You?

Suppose submit is called 100 times. The MethodTiming table might show a maximum of 47 ms, without identifying which invocation hit 47 ms. Method trace lets you find the event with the highest duration and inspect its timestamp, thread, and stack trace.

From that specific event, you can correlate timestamps with:

- jdk.SocketRead or jdk.SocketWrite.
- jdk.JavaMonitorEnter or jdk.JavaMonitorWait.
- jdk.ThreadPark.
- GC events.
- Nested method traces on the same execution flow.

This moves the investigation from “which method is slow?” to “which call was slow, when did it occur, and where is there evidence of waiting?”.

### 6.2. Per-Invocation Tracing Is Not Distributed Tracing

jdk.MethodTrace tracks method invocations within a single JVM. It does not automatically create OpenTelemetry spans, propagate trace context across HTTP/message brokers, or replace distributed tracing across multiple processes.

To follow a request through a gateway, services, queues, and databases across multiple processes, use a distributed tracing system. JFR method trace can supplement it with deep in-JVM detail when intensive analysis is needed.

## 7. Filters: Measure Only Meaningful Methods

JFR supports filters for jdk.MethodTiming and jdk.MethodTrace. Filter syntax takes these forms:

| Filter Form | Example | Meaning |
|---|---|---|
| Class | com.example.orders.OrderService | Selects methods in the class |
| Class + method | com.example.orders.OrderService::submit | Selects a specific method in the class |
| Method name | ::submit | Selects methods named submit matching the filter |
| Annotation | @jakarta.ws.rs.GET | Selects methods marked with the corresponding annotation |
| Multiple targets | A::method;B::method | Combines multiple targets separated by semicolons |

Example filtering two methods:

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter='com.example.orders.OrderService::submit;com.example.payment.PaymentService::authorize',filename=trace.jfr,dumponexit=true \
     -jar app.jar
```

The same filter can be applied to jdk.MethodTiming via its filter setting, or via the method-timing option to enable aggregate timing mode.

### 7.1. Choosing the Right Scope

Start with one method or a small suspect group. Once you have results, expand the filter if needed.

Avoid selecting all framework methods or entire libraries from the outset. A web application may invoke thousands of methods per request; broad tracing produces excessive events, large recording files, and unnecessary overhead.

### 7.2. Overloads and Constructors

If a class has multiple overloads with the same name, a class-and-method filter can match all corresponding signatures. Use signature details in the output to distinguish overloads.

JFR filters can also select constructors via ::<init> and static initializers via ::<clinit>. Enable these only when analyzing object or class initialization costs.

## 8. Threshold and Throttle: Controlling Trace Volume

Method tracing can emit an event for every invocation. For high-frequency methods, data volume grows rapidly. JFR provides settings to limit events.

### 8.1. Threshold

threshold is the minimum duration required to record an event. For example, saving only submit calls that take at least 10 ms:

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter='com.example.orders.OrderService::submit',jdk.MethodTrace#threshold=10ms,filename=slow-methods.jfr,dumponexit=true \
     -jar app.jar
```

To record every invocation matching the filter, set threshold to 0:

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter='com.example.orders.OrderService::submit',jdk.MethodTrace#threshold=0ns,filename=all-calls.jfr,dumponexit=true \
     -jar app.jar
```

Threshold reduces event volume by duration. When a 10 ms threshold is set, calls shorter than the threshold are omitted; consequently, the recording no longer reflects every invocation.

### 8.2. Throttle

throttle caps the maximum number of events per unit of time. For example:

```text
jdk.MethodTrace#throttle=100/s
```

Throttle can curb volume on very hot methods, though some invocations will not be recorded. Do not use a throttled recording to infer total actual call counts.

### 8.3. Stack Trace

Stack traces are helpful for identifying callers, but enlarge events and increase recording cost. Keep stack traces enabled when analyzing call paths; turn them off if you only need method, thread, and duration and want smaller files.

### 8.4. Selection Table

| Goal | Filter | Threshold | Throttle |
|---|---|---:|---|
| Find very slow calls | Specific method | e.g., 10 ms | Can be set if rate remains high |
| Inspect every invocation in a short test | Specific method | 0 ns | Off |
| Monitor a very high-frequency method | Specific method | Matching investigation cutoff | Deliberate cap |
| Measure aggregate statistics | jdk.MethodTiming | Matching measurement goal | Usually no trace events needed |
| Find CPU hotspots before choosing methods | jdk.ExecutionSample | Sampling period | Not applied like method trace |

There is no single right threshold for every application. Start in staging, inspect event counts, recording size, and overhead, and then pick a production configuration.

## 9. Combining MethodTiming, MethodTrace, and Hot Methods

An effective investigation workflow typically has three steps:

1. Use **Hot Methods** to locate notable CPU consumers.
2. Use **MethodTiming** to check invocation counts and min/average/max of suspect methods.
3. Use narrowly filtered **MethodTrace** to find anomalous invocations and their stack traces.

### 9.1. Step 1: Locate CPU Hotspots via Sampling

Run a time-bounded profiling recording:

```bash
java -XX:StartFlightRecording=filename=cpu-profile.jfr,settings=profile,duration=60s \
     -jar app.jar
```

Inspect methods with many samples:

```bash
jfr view hot-methods cpu-profile.jfr
jfr print --events jdk.ExecutionSample --stack-depth 20 cpu-profile.jfr
```

hot-methods aggregates methods by sample count. It is a statistical indicator of code sampled while threads are running, not an exact counter of every call.

### 9.2. Step 2: Measure Aggregate Statistics for Suspect Methods

```bash
java -XX:StartFlightRecording=method-timing='com.example.orders.OrderService::submit',dumponexit=true,filename=timing.jfr \
     -jar app.jar
jfr view method-timing timing.jfr
```

Compare invocation counts and min/average/max across a representative workload.

### 9.3. Step 3: Trace Slow Invocations

```bash
java -XX:StartFlightRecording=jdk.MethodTrace#filter='com.example.orders.OrderService::submit',jdk.MethodTrace#threshold=10ms,filename=trace.jfr,dumponexit=true \
     -jar app.jar
jfr view jdk.MethodTrace trace.jfr
```

Locate events with high duration and inspect threads and stack traces. Correlate timestamps with I/O, lock, and GC events in the same or corresponding recording.

### 9.4. Combined Interpretation

| Result | Investigation Direction |
|---|---|
| High Hot Methods, high MethodTiming average/max | Method may be both CPU-intensive and slow in wall-clock time |
| Low Hot Methods, high MethodTiming max | Inspect I/O, locks, scheduling, GC, or downstream latency |
| Very high invocation count, low average | Check cumulative cost, allocation, and potential to reduce call count |
| Low average but high maximum | Find tail invocations with MethodTrace and correlate wait events |
| MethodTrace shows multiple caller stacks | Determine which caller produces most invocations or latency |
| MethodTiming count differs from expectation | Check filter, recording duration, and workload scope |

Sampling and method timing measure two different dimensions. Do not conclude a method is unimportant merely because its sample count is low; a method may spend most of its time waiting on I/O and still be a major source of latency.

## 10. Controlling Recordings on a Running JVM

JFR can be controlled with jcmd while a JVM is running. This is useful for inspecting or dumping an already-started recording.

List JVMs:

```bash
jcmd -l
```

Check running recordings:

```bash
jcmd <pid> JFR.check
```

Dump recording data to a file without stopping the recording:

```bash
jcmd <pid> JFR.dump name=method-investigation filename=method-investigation.jfr
```

Stop the recording and write the file:

```bash
jcmd <pid> JFR.stop name=method-investigation filename=method-investigation-final.jfr
```

<pid> is the JVM's process ID. The recording name must match an active recording. jcmd must be run on the same host as an appropriate user/group for the Java process.

**Note on Method Timing/Trace:** configure the corresponding filters when starting the recording with -XX:StartFlightRecording as shown earlier. JFR.check, JFR.dump, and JFR.stop manage existing recordings; they do not by themselves choose which methods to instrument.

## 11. JFR Files and Analysis Tools

JFR writes data to binary .jfr files. Common commands:

| Command | Purpose |
|---|---|
| jfr summary file.jfr | Summarize event types, counts, and sizes |
| jfr view method-timing file.jfr | View MethodTiming statistics |
| jfr view jdk.MethodTrace file.jfr | View MethodTrace event table |
| jfr print --events jdk.MethodTrace file.jfr | Print detailed events |
| jfr print --events jdk.ExecutionSample file.jfr | View sampled stacks |
| jfr metadata --events jdk.MethodTrace file.jfr | Inspect event metadata/field layout |
| jfr --help view | List views available in the current JDK |

JDK Mission Control (JMC) helps browse timelines, events, stack traces, and performance views graphically. Whether using CLI or JMC, verify that the recording contains the expected events before drawing conclusions.

### 11.1. Reading MethodTrace Events Over Time

Use jfr view jdk.MethodTrace to scan many invocations in a table. Use jfr print when you need detailed fields or deeper stack traces:

```bash
jfr print --events jdk.MethodTrace --stack-depth 64 method-trace.jfr
```

The default stack depth may be shorter than needed to reach deep callers. Increase depth only when required; recordings holding many deep stacks increase data volume.

### 11.2. Reading Recording Statistics

```bash
jfr summary method-trace.jfr
```

Check:

- How long the recording lasted.
- How many jdk.MethodTrace events exist.
- How many jdk.MethodTiming events exist.
- Whether jdk.ExecutionSample is present.
- Whether the file covers the target workload window or ended prematurely.

If event counts are 0, inspect the filter, recording settings, threshold, and JDK version before concluding the method was not called.

## 12. Distinguishing JFR MethodTrace from Custom JFR Events

JEP 520 works well when the goal is instrumenting method invocations by filter. Sometimes an application needs to record business data that method trace does not know about, such as orderId, tenant, resultCode, or operation type.

In those cases, the application can define a custom event by subclassing jdk.jfr.Event, adding fields, and calling begin(), end(), and commit(). Custom events attach business payloads to an operation's time interval.

| Mechanism | Who Defines Scope? | Primary Data |
|---|---|---|
| jdk.MethodTiming | JFR filter selects methods | Per-method timing statistics |
| jdk.MethodTrace | JFR filter selects methods | Invocation events and stack traces |
| Custom JFR event | Developer marks operations in code | Duration and application-supplied business fields |

For example, custom events fit measuring a business flow like checkout, a downstream call, or a batch step. They are unnecessary for measuring ordinary methods when JEP 520 already provides method timing/tracing.

## 13. Costs and Limits to Account For

Bytecode instrumentation enables JFR to observe method invocations, but it is not free. Instrumentation scope and event counts must be bounded to the investigation goal.

### 13.1. Cost by Mode

| Mode | Data Volume | Typical Cost | Goal |
|---|---|---|---|
| Sampling with profile.jfc | Moderate | Overhead from sampling and additional events | Find CPU hotspots |
| Narrow MethodTiming | Lower than detailed tracing in many cases | Instrumentation and per-method aggregation | Invocation counts and time statistics |
| Narrow MethodTrace | Can grow quickly | Instrumentation, event creation, stack traces, and recording I/O | Inspect individual invocations |
| Broad MethodTrace | Very large | Can noticeably affect throughput/latency | Use short-term only in controlled environments |

There is no fixed overhead figure for all applications. Measure under the same workload with and without recording enabled, especially if methods are called millions of times per minute.

### 13.2. Choosing Appropriate Recording Settings

JFR provides two commonly used configurations:

- default.jfc: collects less data, suitable for continuous low-overhead recording.
- profile.jfc: collects more data, suitable for short-term profiling.

Method Timing/Trace have their own filters. Do not enable all events and instrument the entire codebase if you only need to measure a few methods. Keep recordings short, set maxage/maxsize for continuous runs, and dump data at the right time.

### 13.3. Do Not Confuse Wall-Clock Duration with CPU Time

If MethodTiming reports submit() took 200 ms, that does not mean the CPU ran for 200 ms. The method may have waited on a database, lock, or scheduler. Use other JFR events to identify the waiting components.

### 13.4. Do Not Confuse Method Trace with Cross-Service Tracing

jdk.MethodTrace does not automatically create cross-JVM trace IDs. To correlate a request across multiple services, use distributed tracing. To bring business IDs into JFR, use custom events with appropriate fields and follow data policies.

## 14. Protecting Recording Files

.jfr files can contain class/method names, stack traces, thread names, environment info, and payloads from custom events. Treat recordings as internal diagnostic data.

- Restrict file read/write permissions.
- Do not write tokens, passwords, session cookies, or sensitive personal data into custom events.
- Retain recordings only as long as needed for the investigation.
- Scrub or filter sensitive events before sharing externally.
- Do not upload production recordings to public locations or unrestricted tickets.
- Document the JDK build, JVM options, capture window, and workload when comparing results.

Example removing certain environment events before sharing a recording:

```bash
jfr scrub --exclude-events jdk.InitialEnvironmentVariable,jdk.InitialSystemProperty,jdk.JVMInformation original.jfr sanitized.jfr
```

Scrub removes the specified events; it does not automatically detect every secret inside custom events or application strings. Review contents against organizational policies before sharing.

## 15. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| method-timing has no data | Wrong filter, method did not run, or recording too short | Check class/method, workload, and jfr summary |
| jdk.MethodTrace does not appear | Event not enabled or filter mismatch | Check jdk.MethodTrace#filter setting, recording, and JDK 25 |
| MethodTrace has too many events | Filter too broad, low threshold, or throttle off | Narrow filter, raise threshold, or set throttle |
| MethodTrace missing short invocations | Threshold higher than call durations | Lower threshold; use 0ns if all invocations are needed |
| Invocation count lower than expected | Workload under-called method, filter missed overloads, or recording stopped early | Check scenario and method signatures |
| MethodTiming max high but hot-methods low | Method likely waiting on I/O/locks rather than burning CPU | Inspect socket, monitor, park, GC, and trace events |
| Stack trace not deep enough | Stack depth too low or stack traces disabled | Increase --stack-depth / enable stackTrace if needed |
| Recording too large | Tracing too many methods or retaining data too long | Use narrow filter, threshold, throttle, maxage/maxsize |
| JFR overhead skews benchmark | Profile/trace too broad or recording too long | Separate unrecorded baseline from short recordings |
| Recording not visible in jcmd | Wrong PID, insufficient user permissions, or recording stopped | jcmd -l, JFR.check, verify user/process |
| JEP 520 events missing | Runtime not a suitable JDK 25+ or unsupported build/provider | Check java --version and actual process runtime |

## 16. Comprehensive Practice Labs

### Lab A — Timing Statistics for One Method

Create an application where OrderService.submit is called repeatedly under a representative workload.

1. Launch JDK 25 with a method-timing filter.
2. Write method-timing.jfr.
3. Run jfr view method-timing.
4. Record invocation count, min, average, and max.
5. Vary the workload to trigger some slower calls and measure again.

**Deliverables:** run command, shareable recording file, results table, and workload description.

### Lab B — Tracing Individual Invocations

1. Apply jdk.MethodTrace#filter to OrderService.submit.
2. Run a short workload window.
3. Use jfr view jdk.MethodTrace and jfr print.
4. Find the invocation with the largest duration.
5. Record that event's timestamp, thread, and stack trace.

**Deliverables:** a table of selected invocations explaining why specific calls warrant investigation.

### Lab C — Comparing Thresholds

Run the same workload under two configurations:

- Threshold 0ns.
- Threshold 10ms.

Compare event counts, recording size, and retained slow invocations. Explain why the 10 ms threshold result cannot represent the total invocation count.

### Lab D — Combining Sampling and Method Timing

1. Run a recording with settings=profile.
2. Inspect jfr view hot-methods.
3. Pick a method with many samples.
4. Measure that method with method-timing.
5. Compare CPU samples against wall-clock timing.
6. If there is a large gap, inspect I/O, lock, or thread park events.

### Lab E — Investigating a Tail Invocation

Use jdk.MethodTrace on a method with a high maximum time. Find the slowest invocation and identify its thread and stack trace. Correlate its timestamp with jdk.SocketRead, jdk.JavaMonitorEnter, jdk.ThreadPark, or GC events to form a root-cause hypothesis.

### Lab F — Evaluating Tracing Cost

Run the same workload with:

1. JFR disabled.
2. settings=profile with sampling only.
3. MethodTiming for one method.
4. MethodTrace for the same method with threshold 0.
5. MethodTrace with threshold 10 ms.

Record throughput, latency, CPU, file size, and event count. Do not rely on instrumented recordings as your sole benchmark result; confirm optimization gains in an untraced run.

## 17. Acceptance Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| JFR-MT-01 | Verify JDK 25 runtime | JFR Method Timing & Tracing available |
| JFR-MT-02 | Run method-timing on one method | Per-method statistics present |
| JFR-MT-03 | Read jfr view method-timing | Invocation count and min/average/max present |
| JFR-MT-04 | Enable jdk.MethodTrace#filter | Events recorded for selected method |
| JFR-MT-05 | Read jfr view jdk.MethodTrace | Individual invocation events visible |
| JFR-MT-06 | Set threshold 0ns | No invocations filtered by duration |
| JFR-MT-07 | Set threshold 10ms | Invocations shorter than threshold not recorded |
| JFR-MT-08 | Use class + method filter | Only matching methods instrumented |
| JFR-MT-09 | Use multiple filter targets | Targets separated by semicolons |
| JFR-MT-10 | Compare jdk.ExecutionSample with MethodTiming | Understand sample count is not invocation count |
| JFR-MT-11 | Compare MethodTiming with MethodTrace | Distinguish aggregate statistics from per-call events |
| JFR-MT-12 | Correlate method duration with I/O/lock events | Do not confuse wall-clock with CPU time |
| JFR-MT-13 | Enable stack trace for MethodTrace | Identify invocation caller chain |
| JFR-MT-14 | Narrow filter/throttle | Event volume controlled |
| JFR-MT-15 | Use jcmd JFR.check/dump/stop | Manage running recording |
| JFR-MT-16 | Scrub recording before sharing | Specified sensitive events removed |
| JFR-MT-17 | Compare overhead across modes | Instrumentation/recording cost figures recorded |
| JFR-MT-18 | Verify distributed tracing scope | Do not treat MethodTrace as cross-service tracing |

## 18. Self-Assessment Questions

1. Which JFR events does JEP 520 add in Java 25?
2. How does jdk.MethodTiming differ from jdk.MethodTrace in how data is stored?
3. Why cannot MethodTiming's Invocations count be inferred from jdk.ExecutionSample?
4. Does MethodTiming report exact CPU time for a method?
5. What does a method with a low average yet high maximum suggest?
6. When should you inspect individual invocations instead of an aggregate table?
7. How does the filter com.example.Service::submit differ from ::submit?
8. What is the semicolon used for in a filter?
9. How does a 10 ms threshold change the meaning of a recording?
10. Why can tracing every method in an application create high overhead?
11. Does JFR MethodTrace replace OpenTelemetry distributed tracing?
12. If MethodTiming is high while Hot Methods is low, which event groups should you inspect?
13. What data do jfr view method-timing and jfr view jdk.MethodTrace show?
14. Why should you measure JFR overhead before enabling broad tracing in production?
15. Why must .jfr files be protected before sharing?

**Completion Criteria:** You select jdk.MethodTiming appropriately for per-method invocation counts and timing statistics, select jdk.MethodTrace to inspect individual calls, distinguish both from a sampling profiler, configure sensible filters/thresholds, and use JFR data to determine why a method is slow without confusing wall-clock duration with CPU time.

## 19. Official References

- [OpenJDK JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520)
- [Inside.java — What's New in Java 25: JEP 520 Method Timing & Tracing](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/)
- [Inside.java — What's New for JFR in JDK 25](https://inside.java/2025/06/03/new-jfr-jdk25/)
- [Oracle Java SE 25 — JFR package summary and filter grammar](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [Oracle Java SE 25 — Event API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html)
- [Oracle Java SE 25 — The java Command and StartFlightRecording](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Oracle Java SE 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html)
- [Oracle — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)

**Key Takeaways:** jdk.MethodTiming reports how many times a method was called and its min/average/max duration; jdk.MethodTrace reports individual invocations. jdk.ExecutionSample is statistical sampling to locate CPU hotspots. Choose the right mechanism for the question, narrow the filter, and bound the recording so you capture enough detail while keeping observation costs within limits.
