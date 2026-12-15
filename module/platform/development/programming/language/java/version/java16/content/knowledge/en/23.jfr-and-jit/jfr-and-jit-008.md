# Checking Overhead and Inference Limits from Sampled Data

Java Flight Recorder (JFR) is designed to collect runtime information at low cost, yet a recording can still impact CPU, memory, I/O, and response times. The degree of impact depends on the application, event configuration, and recording duration. At the same time, sampled data reflects only part of the activity; it is useful for spotting trends, not a complete log of every allocation or every execution.

When using JFR to evaluate performance, you must examine both sides: overhead introduced by the tool and the limits of the collected data. This lesson explains factors that increase overhead, how to compare recording on vs. off under equivalent conditions, and conclusions you should not draw solely from sample counts, weights, or stack traces.

## 1. Why Can a Profiling Tool Also Impact the Application?

A profiling tool must observe JVM activity. To record data, the JVM must create events, capture timestamps, collect fields, potentially capture stack traces, write data into buffers, and flush buffers to files.

These operations consume resources. Overhead depends on:

- Number of enabled event types.
- Frequency at which events occur.
- Whether stack traces are captured and stack trace depth.
- Duration threshold for duration events.
- Frequency of flushing buffers and writing data to disk.
- Events that require collecting additional data from the heap or runtime.
- CPU load, thread count, and application workload characteristics.

A lightweight recording may have almost no noticeable impact on an application. A recording enabling many detailed, high-frequency events or heap statistics can noticeably increase overhead.

Therefore, measurements taken while JFR is enabled must be understood as application results under instrumentation. Before using them to draw conclusions about production performance, verify the impact using a representative workload.

## 2. default.jfc and profile.jfc Have Different Levels of Detail

The JDK provides two standard JFR configurations in the **JAVA_HOME/lib/jfr** directory:

| Configuration | Goal | Characteristics |
| --- | --- | --- |
| **default.jfc** | Continuous recording, long-term monitoring | Collects baseline event groups with low overhead |
| **profile.jfc** | Time-bounded performance investigation | Collects more events and finer details, can have greater performance impact |

Current JDK documentation describes **default.jfc** as suitable for continuous recording, typically incurring less than 1% overhead in standard configurations. Troubleshooting documentation also describes a standard profiling recording as having under 2% overhead for most applications. These are reference figures for standard configurations and workloads, not guarantees for every application or environment.

A service with many threads, high-frequency events, or latency-sensitive I/O may see different impact. Containers with low CPU quotas can also show more pronounced overhead when CPU is already near saturation.

Guidelines for choosing a configuration:

- Use **default** as the starting point for continuous recordings.
- Use **profile** in a targeted investigation session with an appropriate duration.
- Do not enable every event just to get as much data as possible.
- When more data is needed, enable only the missing events and re-measure overhead.
- Create a custom copy of a JFC configuration rather than editing template files directly inside the JDK.

Example continuous recording with a lightweight configuration:

~~~bash
java -XX:StartFlightRecording=filename=default.jfr,settings=default,dumponexit=true -jar app.jar
~~~

Example time-bounded profiling:

~~~bash
java -XX:StartFlightRecording=filename=profile.jfr,settings=profile,duration=5m -jar app.jar
~~~

Do not use results from a **profile** recording to represent unprofiled application performance without verifying overhead.

## 3. Recording Components That Commonly Increase Overhead

### High-frequency events

Frequently occurring events force the JVM to create and record more data. For instance, an event logging a small operation on every iteration of a hot loop can generate huge volumes of data.

Before enabling events, define the question to answer. If you only need to locate allocation hot spots, **jdk.ObjectAllocationSample** can be more practical than enabling multiple detailed allocation events simultaneously.

### Stack traces

Stack traces help trace back to call sites, but capturing stack traces also carries cost. Enabling stack traces for too many high-frequency events can increase CPU usage and recording size.

Enable stack traces only for events where identifying the origin is necessary. If an event already provides needed information through its fields, capturing an extra stack trace is not always required.

### Duration thresholds

Many Java Application duration events in standard configurations only record operations exceeding a specific threshold; Oracle troubleshooting documentation notes a common threshold of 20 ms, which can be adjusted. This threshold reduces short events and lowers overhead, while simultaneously omitting operations shorter than the threshold from the recording.

For example, if a monitor wait lasts only 2 ms while the threshold is 20 ms, the corresponding event may not be recorded. You cannot conclude the application has no contention simply because the recording shows no short wait events.

### Writing data to disk

JFR uses buffers to collect events and writes data in chunks. Writing excessive data or storing files on slow storage can increase I/O and recording size.

For continuous recordings, use a lightweight configuration and cap retention size/time as needed. Avoid enabling detailed events long-term without evaluating their impact.

### Heap Statistics

Heap Statistics can incur significant overhead. According to Oracle documentation, enabling this feature may trigger an old/full garbage collection at the start and end of collection, introducing pauses beyond normal application behavior.

Accordingly:

- Do not enable Heap Statistics during normal latency measurements or performance benchmarks.
- Use it only when investigating live sets or memory leaks.
- If enabled, explicitly document that the recording may alter GC behavior.
- Do not directly compare pause times from a run with Heap Statistics against a baseline without it while ignoring its impact.

## 4. Allocation Samples Are Not a Complete Log of All Allocations

The **jdk.ObjectAllocationSample** event samples allocation activity and provides **objectClass**, **weight**, thread, and stack trace. It does not emit an event for every allocated object.

Distinguish clearly:

- **Sample count:** number of sample events recorded.
- **Weight:** relative weight of the sample, used to estimate allocation pressure.
- **Actual allocation count:** total objects created, which cannot be derived directly by counting samples.
- **Object size:** size of a specific object; weight cannot be treated as the exact size of the object in the event.

When aggregating weight across enough samples by class, thread, or stack trace, the result can yield a useful statistical estimate of allocation pressure. However, a short recording or a low-sample workload may not be sufficiently representative.

Example:

| Class | Sample count | Total weight |
| --- | ---: | ---: |
| **byte[]** | 30 | 420 MB |
| **String** | 75 | 260 MB |
| **OrderDto** | 18 | 110 MB |

This table only illustrates interpretation. You cannot conclude the application created exactly 30 byte arrays or that the total size of byte array objects is precisely 420 MB. Weight is an estimated quantity represented by the samples.

A class with a low sample count can still have a high total weight. Therefore, when ranking allocation hot spots, examine both count and weight; use weight to estimate allocation pressure and stack traces to locate call sites.

## 5. Limits of Stack Traces and Method Sampling

A stack trace shows the call path recorded at the moment of the event. It helps pinpoint where activity originates, but does not always capture full business context.

Some limitations:

- Stack traces may be truncated by depth limits.
- A recording may not have stack traces enabled for the event of interest.
- A rare call site may not appear during a short window.
- A library frame may be the direct allocation site, while upper application frames reveal the business action that triggered it.
- Internal JDK or Stream implementation class names can change across versions.

For **jdk.ExecutionSample**, JFR samples threads actively executing code. Threads waiting on I/O, sleeping, parked, or waiting on monitors are generally not counted as executing code in execution samples. Consequently, high method sample counts usually indicate heavier CPU usage, but are not an exact CPU time measurement per thread.

When investigating waiting threads, check appropriate duration events such as **jdk.JavaMonitorEnter**, **jdk.ThreadPark**, **jdk.SocketRead**, or **jdk.FileRead**, provided those events are enabled and durations exceed the configured threshold.

Do not use method samples to conclude a thread is idle merely because it does not appear. The thread may be waiting, the event may be disabled, or the recording window may not have covered that activity.

## 6. Workload and Recording Duration Affect Representativeness

A recording only describes what happened during the captured window. If the workload does not resemble production scenarios, conclusions may not apply to production.

Situations that easily make recordings unrepresentative:

- Recording during low traffic when trying to draw conclusions about peak hours.
- Recording too briefly to cover batch jobs or scheduled tasks.
- Testing only one request type when production has diverse routes and data sizes.
- Omitting the warm-up phase, leaving JIT compilation and cache state different from steady state.
- Different request loads between two recordings.
- A rare incident not occurring inside the recording window.

To improve representativeness:

1. Select a workload matching the problem under investigation.
2. Cover relevant request types, input sizes, and error rates.
3. Record long enough to observe periodic tasks if they are relevant.
4. Distinguish warm-up from steady state.
5. Repeat recordings when verifying a trend.
6. Document throughput, request count, JDK version, and JVM settings to understand test conditions.

The absence of a sample does not prove an activity did not occur. It may simply not have been sampled, may not have occurred in the window, or may have been filtered out by event settings.

## 7. Measuring Overhead by Comparing Recording On vs. Off

Do not apply a fixed overhead percentage to every application. A more reliable approach is to measure on a representative workload.

You can set up two test groups:

| Group | JFR | Purpose |
| --- | --- | --- |
| Baseline | Recording off | Measure baseline application behavior |
| Recording | **default** or **profile** enabled | Measure behavior while collecting data |

Keep all other conditions as identical as possible:

- Same JDK and GC version.
- Same heap size, CPU quota, and container configuration.
- Same application version and input data.
- Same request count or load generation rate.
- Same warm-up and measurement duration.
- Same cache, database, and downstream dependency conditions.

Metrics to compare:

| Metric | What to observe |
| --- | --- |
| Throughput | Requests completed per second |
| p50/p95/p99 | Median and tail latency |
| CPU usage | JVM CPU and overall CPU utilization |
| GC frequency | Number of GCs in the same time window |
| GC pause | Total pause time and longest pause |
| Allocation rate | Allocation rate or normalized weight |
| Recording size | File size and data growth rate |

An illustrative results table:

| Metric | Baseline | JFR default | JFR profile |
| --- | ---: | ---: | ---: |
| Throughput | 10,000 req/s | 9,980 req/s | 9,850 req/s |
| p95 | 80 ms | 81 ms | 84 ms |
| CPU | 62% | 62.5% | 65% |
| Total GC pause | 420 ms | 422 ms | 430 ms |

These are hypothetical figures for illustration, not a JFR benchmark. In real measurements, repeat runs and check natural system variance. Differences smaller than run-to-run noise are insufficient to conclude JFR caused that overhead.

### Recommended measurement sequence

1. Run the baseline workload multiple times to establish normal variance.
2. Run the same workload with **default.jfc**.
3. Compare throughput, latency, CPU, and GC.
4. If more detail is needed, run a separate session with **profile.jfc**.
5. Re-measure and note the incremental overhead relative to default.
6. Enable detailed events or Heap Statistics only when the investigation question demands it and the impact is acceptable.

Do not run baseline and recording simultaneously on the same host if they contend for CPU, heap, database, or I/O. Two competing processes will skew the comparison.

## 8. Do Not Confuse JFR Overhead with Natural Variance

Application performance fluctuates even without profiling enabled. Sources of noise include:

- JIT compilation and deoptimization.
- GC timing and heap occupancy.
- Warm/cold caches.
- Thread scheduling and CPU contention.
- Database query plans or database-side caching.
- Network latency.
- Background load on the host or container node.
- Variations in request counts and payload sizes.

Therefore, a single baseline run and a single JFR run are not enough for accurate conclusions. Repeat runs and compare distributions. If the baseline varies by 3% across runs, a 0.5% difference in one recording is not solid evidence of overhead.

In microbenchmarks, use JMH to control warm-up, forks, and iterations. If you want to measure JFR overhead, run forks of the same benchmark once without recording and once with recording. Do not enable the profiler on only some benchmark methods and then compare methods with different workloads.

## 9. Limits When Inferring Causation from Samples

Some common conclusions that are not warranted by sampled data alone:

| Hasty conclusion | Why evidence is insufficient | What else to check |
| --- | --- | --- |
| The class with the most samples is causing latency | Allocations may not be on the slow request path | Route, thread, request duration, and GC pauses |
| Weight is the exact number of bytes allocated | Weight is a sample weight | Workload, sample count, and aggregation method |
| No samples means no allocations | Sampling does not record every object | Longer recording, event settings, and workload |
| One stack trace is the sole source | Multiple call sites can create the same class | Group by stack trace, thread, and time |
| A thread with many ExecutionSamples definitely uses that exact CPU share | Sampling is not an exact CPU time measurement | CPU metrics and **jdk.ThreadCPULoad** |
| High allocation proves a memory leak | Allocation does not show whether objects are retained | Live set, heap dumps, and GC roots |
| GC occurring alongside latency spikes proves GC is the cause | Both may be simultaneously affected by load | Pause overlap, CPU, locks, I/O, and workload |
| No wait events in recording means no contention | Duration events have thresholds and event settings | Targeted lower threshold or check thread dumps/traces |

In particular, **allocation pressure** and **object retention** are two different issues. Allocation samples help find where objects are created. To know whether objects are retained long-term, analyze live objects, heap dumps, GC roots, or an appropriate event such as **jdk.OldObjectSample** when configured.

## 10. Choosing Collection Level Based on the Investigation Question

Do not use the exact same configuration for every situation. Start with the question:

| Question | Collection direction |
| --- | --- |
| Does the application show CPU bottlenecks? | Method/Execution sampling, CPU load, and stack traces |
| Which classes create high allocations? | **jdk.ObjectAllocationSample**, weight, and stack traces |
| Are threads waiting long on monitors? | **jdk.JavaMonitorEnter** with an appropriate threshold |
| Is I/O or network causing requests to wait? | **jdk.FileRead**, **jdk.FileWrite**, **jdk.SocketRead**, **jdk.SocketWrite** |
| Is there a memory leak or growing live set? | Heap analysis, Heap Statistics when overhead is acceptable, Old Object Sample, or heap dump |
| How much performance impact does JFR have? | Compare baseline against recording on an equivalent workload |

When deep investigation is needed, create a custom JFC from an existing template. Enable the exact events, adjust thresholds intentionally, and keep the configuration alongside test results for reproducibility.

## 11. Checklist Before Drawing Conclusions from JFR

Before stating technical conclusions, verify:

- Did the recording use **default** or **profile**?
- Were the critical events enabled?
- Were stack traces recorded with sufficient depth?
- Could duration thresholds have filtered out short events?
- Did the recording cover the workload and the time when the issue occurred?
- Are there enough samples to show a trend rather than just a few isolated events?
- Is weight interpreted as an estimate rather than exact object size?
- Was it compared against a baseline without JFR?
- Did the runs share the same JDK, heap, CPU quota, and input?
- Were GC, response times, CPU, I/O, and thread states cross-checked?
- Was allocation confused with object retention, or correlation with causation?

If one of the key conditions is unmet, state the limitation clearly in your conclusion and gather additional data before changing code or JVM settings.

## 12. Conclusion

JFR is designed for low-overhead profiling, yet it is not resource-free. **default.jfc** suits continuous recordings; **profile.jfc** provides greater detail and can have a more noticeable performance impact. High-frequency events, stack traces, disk writes, and Heap Statistics are factors to weigh when evaluating overhead.

Sampled data also has limits: sample count is not allocation count, weight is an estimate, stack traces do not always give full context, and an absent event does not prove an activity did not happen. Measure overhead by comparing baseline and recording on an equivalent workload, repeat measurements, and correlate JFR with GC, CPU, thread states, and response times. A sound conclusion clearly states evidence, measurement conditions, and inference limits.

## References

- [Flight Recorder Configurations — Java SE 26](https://docs.oracle.com/en/java/javase/26/jfapi/flight-recorder-configurations.html)
- [Troubleshoot Performance Issues Using Flight Recorder — Java SE 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Troubleshoot Performance Issues Using Flight Recorder — Java SE 25](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Using JDK Flight Recorder — JDK Mission Control 9](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
- [JFR Event Collection for JDK 25 — ObjectAllocationSample](https://sap.github.io/jfrevents/25.html)
- [Configuring the JDK Flight Recorder — dev.java](https://dev.java/learn/jvm/jfr/configure/)
- [JEP 328: Flight Recorder](https://openjdk.org/jeps/328)
