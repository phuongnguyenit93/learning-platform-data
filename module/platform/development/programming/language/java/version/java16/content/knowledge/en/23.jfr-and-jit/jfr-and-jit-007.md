# Correlating Allocation Samples, GC Logs, and Response Times

When a Java application is slow, looking at only one type of data is usually not enough to find the root cause. Java Flight Recorder (JFR) can show which classes and stack traces create many objects; the GC log records the timing, causes, and durations of garbage collection activities; and application metrics or distributed traces show how long requests take to complete.

These three data sources answer three different questions. Allocation samples help locate where objects are created, GC logs help understand the impact of garbage collection, and response times reflect the user's experience. By aligning them on a shared timeline, you can test the hypothesis that allocation pressure is increasing GC work and contributing to latency. However, temporal coincidence alone does not prove causality.

This lesson explains how to collect, time-align, and correlate these three data sources using JFR, unified JVM logging, and application metrics used in modern Java.

## 1. Three Data Sources and the Questions Each Answers

| Source | Primary data | Questions it answers well |
| --- | --- | --- |
| JFR allocation sample | Class, weight, thread, stack trace | Which objects are allocated and which code paths create them? |
| GC log | GC type, cause, heap before/after, pauses, and duration | When did the JVM collect, how long did pauses last, and how did the heap change? |
| Response time metric/trace | Request duration, percentiles, route, status | How long did the user or client have to wait? |

None of these sources completely replaces the other two:

- The GC log does not pinpoint the exact application method that created the objects.
- Allocation samples do not tell you by how many milliseconds a specific request was delayed.
- Response time metrics do not by themselves explain whether latency comes from GC, CPU, lock contention, I/O, or downstream dependencies.

They must be combined to identify a sequence of events capable of explaining the problem.

## 2. Reading Allocation Samples to Locate Allocation Sources

JDK 16 added the JFR event **jdk.ObjectAllocationSample**. The event samples allocation activity and provides important fields:

| Field | Meaning |
| --- | --- |
| **objectClass** | Class of the sampled object |
| **weight** | Sample weight, used to estimate represented allocation volume |
| **eventThread** | Thread performing the allocation |
| **stackTrace** | Call stack at the point where the sample was recorded |
| **startTime** | Timestamp of the event in the recording |

The **weight** field is not the exact size of the sampled object, and the event count is not the total number of objects created. Aggregating weight by class or stack trace provides an estimate of allocation pressure over the recording window.

For example, a recording may show substantial weight for **byte[]** with stack traces passing through a file-reading method, or **String** with stack traces passing through a formatter. This provides a lead for inspecting which code is repeatedly creating objects.

You can capture JFR while the application is running:

~~~bash
java -XX:StartFlightRecording=filename=app.jfr,settings=profile,duration=10m -jar app.jar
~~~

After the recording completes, inspect the summary and filter allocation samples:

~~~bash
jfr summary app.jfr
jfr print --events jdk.ObjectAllocationSample --stack-depth 32 app.jfr
~~~

In JDK Mission Control (JMC), use the Memory and Method Profiling pages to view allocations by class, method, thread, and stack trace. These views help locate hot spots, though weight and sample count must each be interpreted according to their proper meaning.

## 3. Reading GC Logs with Unified Logging

Since Java 9, the JVM uses Unified JVM Logging to record GC and runtime information. In modern Java, use the **-Xlog** option. Legacy flags such as **-XX:+PrintGCDetails** and **-Xloggc** have been replaced or deprecated and should not be used in new configurations.

Example of writing GC and safepoint logs to a file with timestamps, uptime, and rotation:

~~~bash
java -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

Meaning:

- **gc*** logs messages belonging to the GC tag set, including sub-tags.
- **safepoint** additionally logs safepoint information.
- **file=logs/gc.log** sets the output file.
- **time** records wall-clock time.
- **uptime** records how long the JVM has been running.
- **level,tags** adds log level and tags to clarify message types.
- **filecount=5,filesize=20M** limits the number of rotated files and the size of each file.

Create the **logs** directory before launching. If you need to verify syntax or supported tags on the exact runtime, run:

~~~bash
java -Xlog:help
~~~

For an already-running application, you cannot arbitrarily add this startup option to the existing JVM; it must be configured at launch time or via logging/diagnostic mechanisms already supported in that environment.

### Fields to read in a GC log

An illustrative GC log line may look like this:

~~~text
[2026-11-27T10:15:12.345+0700][123.456s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 512M->180M(1024M) 12.345ms
~~~

This is an illustrative line to explain structure, not output from an actual JVM.

- The timestamp indicates when the event occurred.
- Uptime indicates elapsed time since JVM startup.
- **GC(42)** is the GC cycle identifier in the log.
- **Pause Young** describes the type of GC activity.
- **512M->180M(1024M)** represents heap used before and after the event along with the corresponding heap capacity per the log format.
- **12.345ms** is the pause duration in the example.

When analyzing, do not just count GC occurrences. Inspect collection type, cause, pause time, heap before/after, and intervals between GCs. For collectors with concurrent phases, the total duration of a GC cycle does not equal the time the application was paused; separate pause phases from concurrent work.

## 4. Response Times Must Come from Application Metrics or Traces

JFR and GC logs do not automatically supply complete business response times for every application. Obtain those figures from the metrics or tracing system used in the service.

Metrics typically needed:

- **Request count/throughput:** number of requests completed per time interval.
- **p50:** median latency.
- **p95:** 95% of requests complete within this value.
- **p99:** 99% of requests complete within this value.
- **Error rate:** proportion of failed requests.
- **Route or operation:** distinguishes which endpoint or task is affected.

Do not rely solely on average latency. Averages can hide a severely slow subset of requests; p95 and p99 reveal the tail of the distribution clearly.

If the application lacks response time metrics yet, add instrumentation at the request boundary or use current framework metrics/tracing. Label using route templates like **GET /orders/{id}**, avoiding full URLs or user IDs as labels due to high cardinality and potential sensitive data.

### Recording request duration with a custom JFR event

JFR allows applications to define custom events. The following example records request processing duration along with route and status:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.Request")
@Label("Request")
@Category({"Application", "HTTP"})
class RequestEvent extends Event {
    @Label("Route")
    String route;

    @Label("Status")
    int status;
}
~~~

At the request handling boundary:

~~~java
RequestEvent event = new RequestEvent();
event.route = "GET /orders/{id}";
event.begin();

try {
    handleRequest();
    event.status = 200;
} catch (RuntimeException exception) {
    event.status = 500;
    throw exception;
} finally {
    event.end();
    if (event.shouldCommit()) {
        event.commit();
    }
}
~~~

The event captures duration from **begin()** to **end()**. When a recording enables the corresponding event, JFR stores the duration and fields so they can be viewed alongside GC and allocations on the same timeline.

In real applications, place instrumentation at the request boundary in a way consistent with how the framework handles exceptions and statuses. You can add an outcome field, but do not record raw payloads, tokens, personal information, or high-cardinality IDs. If standard framework metrics/tracing already exist, keep using them as the primary source of response times; custom JFR events are a supplementary option when direct correlation inside a recording is needed.

## 5. Collecting All Three Sources in the Same Time Window

For meaningful comparison, record JFR, enable GC logging, and collect response time metrics within the same workload window.

Example JVM startup:

~~~bash
java -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M -XX:StartFlightRecording=filename=logs/app.jfr,settings=profile,duration=10m -jar app.jar
~~~

Before running:

1. Create the **logs** directory.
2. Ensure service metrics/tracing are active.
3. Record the JDK version, GC in use, heap size, CPU/memory limits, and workload configuration.
4. Run a representative workload throughout or across most of the recording window.
5. Record start/end timestamps and completed request counts.

**profile** collects more data than **default** and is suitable for bounded investigations. If long-term recording is needed, consider the **default** configuration and measure overhead in the deployment environment. Do not enable extra detailed events without a specific question to answer.

## 6. Aligning Timestamps Across JFR, GC Logs, and Response Times

This is an essential step to avoid misattributing causes.

### Using timestamps and uptime

In the GC logging example, **time** records wall-clock time while **uptime** records JVM elapsed time. JFR recordings have event timestamps and durations for duration events. Metrics/tracing must also have timestamps or time buckets.

You can align by:

- Same host and same JVM: use wall-clock timestamps together with uptime to verify event ordering.
- Multiple services or multiple hosts: synchronize clocks via infrastructure time synchronization and verify time zones.
- Metrics aggregated by minute: map JFR/GC events into matching one-minute buckets, or use shorter buckets if traffic is sufficient.
- Per-request traces: use the trace ID in the tracing system to identify specific requests; do not assume trace IDs appear automatically in JFR unless instrumented to record them.

Do not compare a ten-minute p99 against a single GC pause and conclude that pause caused the p99. Narrow down to the corresponding time window and route.

### Building a unified timeline

Illustrative example:

| Time | Allocation sample | GC log | Response time |
| --- | --- | --- | --- |
| 10:00–10:01 | Stable weight | Short, regular Young GCs | Stable p95 |
| 10:01–10:02 | Sharp byte[] weight increase in one stack trace | More frequent Young GCs, rising pauses | p95 begins rising |
| 10:02–10:03 | Allocation remains high | Long pause coinciding in time | p95/p99 rises sharply |
| 10:03–10:04 | Allocation drops | GC returns to prior cadence | p95 gradually decreases |

The table merely illustrates one observable correlation pattern; it is not measured data. You still need to inspect workload, throughput, CPU, thread contention, and I/O before concluding.

## 7. Analyzing Correlation and Forming Hypotheses

You can start with the following symptom matrix:

| Observed symptom | Hypothesis to test |
| --- | --- |
| Allocation weight rises, Young GCs become denser, p95 rises in the same window | Allocation pressure may be increasing GC work and contributing to latency |
| Allocation weight is high but p95 is stable, GC pauses are short | Allocations may be collected efficiently; no evidence yet that they cause latency |
| Long GC pause coincides with a request latency spike | In-flight requests may be affected by stop-the-world pauses |
| GC pauses are low but p99 rises | Check CPU saturation, lock contention, I/O, thread pools, and downstream services |
| Post-GC heap grows steadily over multiple cycles | Check object retention, growing caches, or memory leaks |
| GC runs concurrently for a long time but pauses are short | Separate concurrent GC time from application pause time; check CPU contention |

### High allocation does not equal a memory leak

Allocation samples show where objects are created and the estimated allocation volume. Many short-lived objects can be collected normally without causing a leak.

A memory leak involves objects that are no longer needed yet remain referenced. When retention is suspected, examine post-GC heap, live objects, GC roots, or heap dumps. JFR has other events and analyses supporting long-lived object investigation; allocation samples alone are insufficient to prove a leak.

### GC pauses do not explain every latency spike

A request can be slow because of waiting on a database, calling downstream HTTP services, locks, queues, CPU scheduling, or thread pool exhaustion. In addition, some collectors perform most of their work concurrently, so total GC time does not equal application stop time.

Check whether pauses actually overlap with request processing time, and compare pause length against the observed latency increase. If latency jumps far more than the pause duration, additional causes likely exist.

## 8. Analyzing Recordings in JDK Mission Control

Open **app.jfr** in JDK Mission Control (JMC). Commonly useful sections:

- **Memory:** view heap, allocations, GC events, and pauses.
- **Method Profiling:** view methods and stack traces related to allocations or CPU.
- **Threads:** view thread activity, states, and stack traces.
- **I/O:** view I/O operations that could cause requests to wait.
- **Automated Analysis:** view warnings and signals requiring investigation.

Select the same time window as in the GC log and response time metrics. Drill down from a window with elevated p95 to related GC events, allocation sites, or threads.

JMC supports inspecting allocation sites, GC pauses, and latency-related views through I/O and Threads. Tab names and layouts may vary by JMC version. Use the JFR recording as a shared data source, then verify events with **jfr summary** and **jfr print** as needed.

## 9. Example Investigation of a Slow Endpoint

Suppose a report-generation endpoint sees p95 rise from 180 ms to 900 ms during one minute.

**Step 1 — Check response times**

Metrics show only the **GET /reports/{id}** route experienced elevated p95; other endpoints remained nearly flat. Throughput did not increase noticeably.

**Step 2 — Check the GC log**

During that same minute, the log shows more Young GCs and several pauses longer than baseline. Post-GC heap still drops back near its prior level, showing no clear sign of continuously growing heap retention.

**Step 3 — Check allocation samples**

JFR shows **byte[]** weight spiked sharply. Stack traces frequently pass through a report serialization method creating intermediate buffers.

**Step 4 — Form a hypothesis**

Serialization creates many temporary buffers, increasing allocation pressure. GC pauses coinciding with requests may contribute to stretching request durations. However, CPU and I/O must also be checked to rule out other causes.

**Step 5 — Inspect code and make targeted optimizations**

Check whether the serializer allocates a new buffer per element or copies data repeatedly. Change allocation or reuse buffers only when object lifetimes and data ownership allow it.

**Step 6 — Re-measure**

Run the same workload with the same JFR and GC logging configuration. Compare:

- Allocation weight per request or per completed request.
- GC frequency and pause times.
- Endpoint p50, p95, and p99.
- Throughput, CPU, and error rate.

If allocations drop while p95 stays unchanged, continue investigating other latency sources. If allocations, GC pauses, and p95 all improve together, the hypothesis is strengthened, though it should still be verified across multiple runs.

## 10. Normalizing Data When Comparing Before and After

Do not compare total weight across two recordings if request counts or workload durations differ substantially.

You can normalize weight by the number of completed requests:

\[
\text{Estimated allocation per request}
=
\frac{\text{Total allocation sample weight}}
{\text{Completed requests}}
\]

This is a sampling estimate, not an exact byte measurement per request. Comparisons are only meaningful when recording settings, workloads, and environments are equivalent.

For GC logs, you can aggregate within the same time bucket:

- GC count by type.
- Total pause time in the bucket.
- Longest pause.
- Heap before/after relevant cycles.
- Concurrent time if logged by the collector.

For response times:

- Compare p50, p95, and p99 by route.
- Use the same time buckets and units.
- Record request counts to ensure percentiles have sufficient samples.
- Separate status codes or request types if workloads differ.

Do not use a p99 calculated from very few requests to conclude a stable trend. Ensure sufficient sample size and repeat tests.

## 11. Common Analysis Mistakes

| Mistake | Why it is wrong | Correct approach |
| --- | --- | --- |
| Treating weight as exact object size | Weight is a sampling weight | Aggregate by class/stack and treat as an estimate |
| Using sample event count as total objects | JFR does not record an event for every allocation | Use weight and JMH/metrics suited for quantitative measurement |
| Concluding every GC pauses requests | There are separate concurrent GC phases and pauses | Read specific pause events/logs and align with requests |
| Using average latency alone | Can mask p95/p99 spikes | Track percentiles and request counts |
| Comparing recordings with different workloads | Allocations and latency vary with input | Normalize per request and run equivalent workloads |
| Concluding a memory leak from high allocation | Allocation does not show if objects remain retained | Check live set, GC roots, and heap dumps |
| Using legacy GC logging flags | Modern configuration uses unified logging | Use **-Xlog** and syntax matching your JDK |
| Treating correlation as causation | Multiple factors can change together | Check stacks, pause overlap, CPU, locks, and I/O |

## 12. Practical Workflow

When investigating a latency spike, follow this sequence:

1. Identify the route or operation with rising p95/p99 and record request counts.
2. Enable GC unified logging with timestamps and uptime.
3. Record JFR with an appropriate configuration, including allocation samples and necessary GC/thread events.
4. Run a representative workload and record timestamps.
5. Rank allocations by class, weight, and stack trace.
6. Correlate GC pauses, GC types, heap before/after, and latency spike timestamps.
7. Check CPU, lock contention, I/O, and downstream calls if GC does not explain all latency.
8. Form a specific hypothesis and apply targeted changes.
9. Re-run the same workload, normalize allocations per request, and compare p50/p95/p99, GC pauses, throughput, and CPU.
10. Conclude only when trends repeat and all data sources support the hypothesis.

## 13. Conclusion

Allocation samples, GC logs, and response times complement one another. JFR reveals object types and stack traces generating allocations; GC logs reveal collection activity and pauses; application metrics or traces show how slow requests actually are.

Align these three sources on a shared timeline, inspect percentiles by route, separate GC pauses from concurrent work, and normalize allocation weight by request count. Rising allocations, denser GCs, and rising p95 occurring together form a hypothesis worth investigating, not final proof. Verify CPU, locks, I/O, heap retention, and repeat workloads before concluding root cause or evaluating an optimization.

## References

- [JDK Mission Control 9 — Using JDK Flight Recorder](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
- [JDK Mission Control 9 User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Unified JVM Logging — OpenJDK Java Launcher Documentation](https://dev.java/learn/jvm/tools/core/java/)
- [Event — Java SE 16 JFR API](https://docs.oracle.com/en/java/javase/16/docs/api/jdk.jfr/jdk/jfr/Event.html)
- [Java Flight Recorder API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [JEP 328: Flight Recorder](https://openjdk.org/jeps/328)
