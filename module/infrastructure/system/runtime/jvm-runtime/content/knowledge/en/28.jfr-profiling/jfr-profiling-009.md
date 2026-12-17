# Profiler Accuracy Limits, Sampling Bias, and Overhead

## Lesson Objectives

Profilers help locate code consuming CPU, generating allocations, waiting on locks, or performing I/O. However, a profiler is not a stopwatch that precisely logs every instruction and method call. Many modern profilers use sampling: periodically capturing stacks of active threads and inferring trends from the sample set. This generally incurs lower overhead than instrumenting every call, but the output is a statistical estimate.

Reading a flame graph as an exact time measurement, or treating sample counts as method call counts, can lead to wrong conclusions. Sampling can miss short code segments, bias toward running threads, omit wait time when using CPU samples alone, and be skewed by sample period, JIT, stack depth, native frames, workload phases, and sample count.

This lesson focuses on accuracy limits, sampling bias, and profiler overhead, especially when using Java Flight Recorder (JFR) to analyze the JVM. You will learn how to choose a profiling mode by question, understand what is measured vs. unmeasured, design repeatable experiments, measure overhead, and report results with appropriate confidence bounds.

After this lesson, you will be able to:

- Distinguish sampling profilers, instrumentation profilers, and event-based recording.
- Explain why sample counts are neither method call counts nor exact timings.
- Identify bias from sample intervals, short workloads, thread states, native code, and stack truncation.
- Distinguish CPU profiling from wall-clock/latency profiling.
- Understand limitations of JFR execution, allocation, lock, thread, and I/O events.
- Choose appropriate event settings, thresholds, stack traces, and recording durations.
- Read flame graphs, self time, and inclusive time accurately.
- Evaluate CPU, allocation, memory, safepoint coordination, and I/O overhead.
- Design baseline/A-B benchmarks and verify result stability.
- Write profiling conclusions stating uncertainty, scope, and limitations.

## 1. What Does a Profiler Measure?

A profiler is a tool that gathers evidence about program activity to identify where resources are consumed or delays occur. Common categories:

- **CPU profiler:** finds code paths consuming CPU.
- **Wall-clock profiler:** observes real elapsed time in operations, including when threads wait.
- **Allocation profiler:** identifies where objects are created or estimated allocation volume.
- **Lock/contention profiler:** observes wait time on monitors, locks, or parks.
- **I/O profiler:** observes file/socket operations and wait times.
- **Method tracing/instrumentation:** records method calls within an instrumented scope.
- **Event recorder:** records timestamped runtime events, such as JFR.

One profiler may support multiple data types, which does not mean all data is collected with equal accuracy or identical overhead.

### 1.1. Sampling Profiler

A sampling profiler periodically observes the state of a set of threads. For CPU profiling, it typically captures the stack of executing threads at sampling points. Stacks recorded more often receive greater weight in results.

Example:

~~~text
Sample 1: RequestHandler -> parse -> normalize -> tokenize
Sample 2: RequestHandler -> parse -> normalize -> tokenize
Sample 3: RequestHandler -> databaseCall -> driverRead
Sample 4: RequestHandler -> parse -> normalize -> tokenize
~~~

Across four samples, the `parse` branch appears three times. This suggests the `parse` branch consumed substantial CPU during the observation window. It does not prove `parse` was called exactly three times or used precisely 75% CPU.

### 1.2. Instrumentation Profiler

An instrumentation profiler injects probes or wrappers into methods, bytecode, native boundaries, or monitored APIs. Every traversal through a probe can be recorded.

Advantages:

- Can count calls within the instrumented scope.
- Can measure method entry/exit duration.
- Can capture parameters or context if configured.

Costs and limitations:

- Probes execute on every invocation, so overhead scales with call frequency.
- Can alter inlining, JIT compilation, and code layout.
- Can introduce allocations, lock contention, or I/O.
- May miss native code or uninstrumented code.
- Can alter timing and mask or expose race conditions.

Instrumentation is not automatically an absolute measurement. Clock resolution, nested calls, async handoffs, and code outside the instrumented scope still affect results.

### 1.3. Event-Based Recording

JFR records events from the JVM and instrumented components. An event can be a GC, thread park, monitor contention, allocation sample, or I/O operation depending on JDK and recording settings.

Event-based recording can provide timestamps, durations, threads, and stack traces. However:

- Not every activity produces an event.
- Some events have thresholds.
- Some data is sampled rather than recorded on every occurrence.
- Stack traces can be depth-limited.
- Events can be lost or dropped per buffer/recording policy.
- Higher event detail increases overhead and file size.

## 2. Sampling Is Statistical Estimation

### 2.1. Sample Count Is Not Invocation Count

Suppose method A is called one million times, each taking a few microseconds. Method B is called only one thousand times, each taking 5 ms. CPU samples may show B dominating A because the profiler observes threads inside B much more often.

Therefore:

- Sample counts on a frame are not method invocation counts.
- Sample proportions do not automatically equal wall-clock latency proportions.
- CPU sample proportions typically estimate CPU execution distribution within the sampled scope.
- Never use a CPU flame graph to infer request or invocation counts without separate instrumentation/counters.

### 2.2. Why Does Sampling Work?

If enough samples are collected, the sample distribution can approximate the distribution of time threads spend across code paths. A CPU-heavy code path has a higher probability of being caught.

Reliability improves when:

- The workload is representative and steady.
- The recording is long enough to yield many samples.
- Sampling frequency is appropriate.
- No single brief phase dominates results.
- Multiple independent runs are performed.
- Stack frames are resolved accurately.

This is an estimate, not a guarantee. Short or rare segments may never appear even if critical to a particular request.

### 2.3. Sample Size and Uncertainty

With few samples, a handful of observations can shift percentages substantially. As sample count grows, results generally stabilize, yet this cannot fix systematic bias such as sampling only running threads when the real question is wait time.

Example:

| Samples | Method X Samples | Observed Share |
|---:|---:|---:|
| 20 | 8 | 40% |
| 100 | 37 | 37% |
| 1,000 | 365 | 36.5% |
| 10,000 | 3,590 | 35.9% |

These percentages illustrate stabilization as sample counts rise, not statistical guarantee thresholds. If the workload shifts or sampling is biased, more samples may simply make a biased result look steadier.

## 3. Forms of Sampling Bias

### 3.1. Short and Rare Code Segments

A method running for only 200 microseconds per request may rarely be caught by CPU sampling with a multi-millisecond period. If that method is a critical validation step running on every request, it may barely appear in a flame graph.

When you need invocation counts or latency of short operations, use application metrics, tracing, or narrow-scope instrumentation. Do not crank sample frequency upward indefinitely trying to catch every method.

### 3.2. Periodic Workloads and Aliasing

If a workload repeats on a period close to the sample interval, samples may repeatedly hit the same phase or skip another phase altogether. This is aliasing.

For example, a task running for 2 ms every 100 ms alongside a fixed-schedule profiler can miss the task if the two schedules stay out of phase. Varying duration, sampling period, or taking multiple runs helps expose this effect.

### 3.3. Thread State Bias

CPU sampling typically focuses on executing threads. Threads waiting on monitors, parked on locks, sleeping, waiting on socket/file I/O, or waiting on queues/futures may not contribute to CPU execution samples while waiting.

If the problem is an 800 ms request waiting on a database, a CPU flame graph may not show database wait taking 800 ms. To analyze latency, combine duration events such as socket reads, file reads, monitor enters, thread parks, application traces, or wall-clock profiling.

### 3.4. Workload Phase Bias

If a recording spans startup, warm-up, and steady state, phases with very different behavior get blended into one flame graph.

For example:

- Startup: class loading, verification, and JIT compilation.
- Warm-up: tiered compilation and profile collection.
- Steady state: request processing.
- Shutdown: cleanup, executor termination, and resource closing.

Separate phases using timestamps, distinct recordings, or custom events. Never compare two profiles if one includes startup and the other covers only steady state.

### 3.5. Native Code and Boundaries

Stack samples may not fully resolve native frames if symbols are missing, frame unwinding is unsupported, or profiler settings omit native stacks. A Java method calling a native function can appear as a boundary with CPU inside the native library unrepresented in detail.

When native CPU is suspected:

- Verify native method sampling or native stack support in the profiler.
- Install appropriate debug symbols if required by the tool.
- Use an OS/native profiler when needed.
- Correlate with JFR native events and library metrics if available.

Do not conclude native code uses no CPU merely because a Java flame graph lacks detailed frames.

### 3.6. Stack Truncation and Inlining

Stack depth limits can truncate callers or callees. JIT inlining can cause stacks to differ from source-level call trees. Some profilers reconstruct logical frames, while others display compiled frames or inlined frames in their own way.

When reading stacks:

- Check whether the profiler displays inlined frames.
- Check stack depth limits.
- Cross-check source code, JIT compilation logs, or profiler metadata.
- Avoid comparing flame graphs from different tools when stack reconstruction differs.

### 3.7. Safepoints and Runtime Activity

Some profiler operations can be affected by safepoints, thread suspension, runtime scheduling, or collector behavior. Never assume every sample is captured under identical conditions.

If many runtime/VM frames appear in a profile, separate application, GC, compiler, class loading, and runtime support costs. Check event settings and how the profiler captures samples before attributing all CPU to business code.

## 4. CPU Time and Wall-Clock Time Are Not the Same

### 4.1. CPU Profiling

A CPU profile answers: "Where are threads spending CPU?"

It is useful when process CPU is high, throughput is compute-limited, a code path burns cycles, or there are hot loops, parsing, compression, serialization, or hashing.

A CPU profile does not directly report how long requests were blocked.

### 4.2. Wall-Clock Profiling

A wall-clock profile answers: "Where did the real elapsed time of an operation go?"

It can encompass CPU execution, monitor/lock waits, thread parks, socket/file I/O, scheduler delays, queue waits, sleeps, or timer waits.

Wall-clock profiling requires clearly defined thread sampling and state accounting. Not every profiler or default JFR recording provides a complete wall-clock flame graph.

### 4.3. Example of a Request Slow Due to I/O Wait

A request takes 500 ms:

~~~text
CPU work             35 ms
Database/socket wait 420 ms
Queue/scheduler       25 ms
Total                480 ms
Other/measurement     20 ms
~~~

A CPU flame graph may show parsing and serialization dominating the 35 ms of CPU. It will not show the 420 ms spent waiting on the database if the profiler samples only executing stacks.

To explain latency, combine request traces, socket read events, connection pool waits, and CPU profiles.

### 4.4. Do Not Sum Time Types Incorrectly

CPU time across multiple threads can sum to more than wall-clock duration because threads execute in parallel. A single request's wall-clock latency includes wait time and overlaps with other operations. Never sum process-wide CPU time and call it request duration.

## 5. JFR and Event Groups

JFR is a built-in event recorder in many HotSpot JDK distributions. Specific events and settings depend on JDK vendor/version.

### 5.1. Execution Samples

Events such as `§jdk.ExecutionSample§` capture stack samples of executing threads. They are useful for estimating where CPU execution concentrates.

Limitations:

- Samples, not records of every method invocation.
- Do not fully represent time threads spend blocked/parked.
- Depend on sample period, recording duration, and workload.
- Can be affected by native frame visibility and stack depth.
- Not an exact CPU cycle measurement per method.

### 5.2. Allocation Events

JFR provides sampled allocation events and certain TLAB/outside-TLAB events depending on JDK/settings. Distinguish:

- **Allocation samples:** statistical samples estimating where allocations occur and byte weights.
- **TLAB allocation events:** events tied to TLAB allocation or refill per event/JDK semantics.
- **Exact object counts:** cannot be inferred from all allocation samples.
- **Retained heap:** cannot be determined solely from an allocation profile; objects may be reclaimed immediately or retained long term.

Use allocation profiling to locate code paths generating many bytes or objects, then use heap analysis to find which objects remain live and what retains them.

### 5.3. Lock and Thread Events

Events such as monitor contention, thread parks, sleeps, or thread lifecycle can explain waits. Event availability and thresholds depend on the JDK.

Thresholded events may record only operations exceeding the threshold. If the threshold is 10 ms, thousands of 1 ms waits may not appear. Lowering thresholds increases event volume and overhead.

### 5.4. File and Socket I/O

JFR can record certain file/socket I/O events depending on JDK, event settings, and thresholds. These events help identify slow operations, though they do not replace distributed tracing or server-side database telemetry.

Do not assume JFR records every syscall or full network packets. Events may record only metadata and durations of runtime-instrumented operations.

### 5.5. GC and Safepoint Events

GC events describe collections and phases; safepoint events describe time to reach/exit safepoints or related intervals per available events. Use them to separate time waiting to reach a safepoint, operation time at the safepoint, concurrent GC work, and impacted application execution.

Event names and details change across JDKs. Inspect recording metadata before writing schema-dependent parsers.

## 6. JFR Settings: Detail and Cost

### 6.1. `default` and `profile` Settings

JDKs typically provide recording configurations such as `§default§` and `§profile§`. Exact names, events, and thresholds can vary by JDK.

Typically, `profile` settings capture finer detail than `default` settings. That can locate root causes faster while increasing event volume, stack trace collection, and file size.

Never assume `profile` settings carry the same overhead on every JDK or workload.

### 6.2. Event Enablement

Enable an event only if it helps answer the question. Examples:

- CPU hotspots: execution sampling.
- Allocation pressure: allocation sampling.
- Lock waits: monitor contention and thread park events.
- I/O latency: file/socket events.
- GC pauses: GC and safepoint events.

Enabling every event with stack traces at maximum detail can produce vast amounts of data without a matching gain in investigative value.

### 6.3. Thresholds

Thresholds filter duration events or conditions per event settings. High thresholds lower volume but can miss short operations. Low thresholds raise visibility but can increase overhead and file size.

Choose thresholds around SLAs and questions. If the request SLA is 100 ms, a 1-second threshold is unhelpful for finding waits hurting requests; yet a 1-microsecond threshold for all I/O can generate massive event volume.

### 6.4. Stack Traces

Stack traces pinpoint call paths but carry collection and storage cost. You do not need stack traces on every event if you only need counts or durations.

Start with a standard profile, see which events help, and raise detail only on necessary events.

### 6.5. Sample Period and Duration

Shorter sample periods yield more samples and better visibility into short segments, at the cost of higher overhead and event volume. Longer sample periods reduce cost but increase variance and risk of misses.

Longer recording durations raise sample counts and catch rarer workloads, yet blend multiple phases and create larger files. Pick steady-state windows or split recordings by phase.

## 7. Profiler Overhead

### 7.1. CPU Cost

Profilers can consume CPU for sampling timers, stack walking, event generation, stack trace collection, filtering, aggregation, and serialization.

Overhead grows with sampling frequency, thread count, stack depth, enabled event count, event occurrence rate, stack trace volume, and how native frames are handled.

### 7.2. Allocation and GC Cost

Profilers or agents may allocate objects to hold samples, metadata, trace contexts, and event payloads. When telemetry exports continuously, serialization and queueing can also allocate.

Profiler-induced allocations can increase GC activity, altering the very workload under test. Monitor allocation rates, heap, GC frequency, and profiler-specific metrics if exposed.

### 7.3. Memory and Buffer Cost

JFR uses recording buffers and can write chunks to disk. Other profilers hold sample buffers, symbol tables, call trees, or trace queues.

Buffers that are too small can drop data or overwrite older data per policy; oversized buffers increase memory footprint. Check runtime recording modes, retention, and buffer settings.

### 7.4. I/O and Storage

Disk recordings, profile exports, and flame graph writes generate I/O. File size depends on event rate, stack traces, duration, and compression.

For continuous recordings, enforce rotation/retention. For incident recordings, bound duration and verify free space.

### 7.5. Safepoints and Pauses

Some profiler operations coordinate with the JVM or collect stacks using mechanisms that can interact with safepoints. Other sampling profilers use different mechanisms and may avoid certain pauses. Do not apply a blanket claim to every profiler.

Distinguish:
- Continuous CPU overhead.
- Pauses from JVM coordination.
- Command/capture time.
- File write time.
- Latency increases from CPU/I/O contention.

Measure each aspect if exposed by the tool and runtime.

### 7.6. Observer Effect

A profiler alters the system it measures. If a profiler adds 5% CPU, the application receives less CPU; if instrumentation wraps hot methods, method duration can climb substantially; if allocations increase, GC behavior can shift.

Profiled behavior can differ from production when the profiler is off. Reports must state the profiler, settings, and observed overhead.

## 8. Flame Graphs and How to Read Them Properly

Flame graphs typically display stack frames merged from samples. Horizontal width represents sample weight, not chronological order. Vertical height represents the call stack.

### 8.1. Self Weight and Inclusive Weight

- **Self weight:** samples attributed to that frame excluding descendant frames.
- **Inclusive weight:** total weight of the frame plus all descendants in the stack.

A method with large inclusive weight may simply be a caller of many CPU-heavy methods. Inspect self weight to identify frames actually consuming CPU under the tool's aggregation model.

### 8.2. Horizontal Axis Is Not a Timeline

Two adjacent frames did not necessarily execute sequentially in time. Flame graphs merge stacks into a call-tree structure.

Use the JFR event timeline or trace view to inspect event ordering.

### 8.3. Width Is Sample Weight

If a branch spans 40% of the width, a safe interpretation is that it accounts for roughly 40% of sample weight in the filtered profile. Do not conclude it accounts for exactly 40% of request latency or 40% of system-wide wall-clock time.

### 8.4. Callers Are Not Automatically Bottlenecks

A frame near the top with high inclusive weight and low self weight may simply be an entry point. Locate descendants with high self weight and inspect their source/algorithms.

### 8.5. Comparing Flame Graphs

When comparing two profiles, keep the same JDK/vendor/version, profiler/settings, workload, concurrency, dataset, duration, phase, filters, stack depth, and weight calculation.

If one profile has a much lower sample count, width differences may simply be noise.

## 9. Choosing a Profiler by Question

| Question | Appropriate Data Type | Limitations to Remember |
|---|---|---|
| Which code path consumes CPU? | CPU sampling / JFR execution samples | Does not capture full wait time |
| Where is the request waiting? | Wall-clock profile, traces, duration events | Requires instrumentation/event coverage |
| How many times was a method called? | Scoped counter/instrumentation | Probes add overhead and count only instrumented scope |
| Where do allocations originate? | JFR allocation samples/profiler | Samples/weights are not exact counts of every object |
| Which objects remain alive? | Heap dump and heap analysis | Snapshot has cost; not an allocation profile |
| Which lock causes waits? | JFR contention/park events, thread dumps | Thresholds can omit short waits |
| Where does a native library spend CPU? | Native-aware profiler / JFR native sampling if supported | Needs symbols and stack support |
| How does GC affect latency? | JFR GC/safepoint events, GC logs | Event semantics vary by collector/JDK |

Do not pick a tool out of popularity. Pick it according to the question and required precision.

## 10. Repeatable Profiling Workflow

### Step 1: Write the Question and Hypothesis

Examples:
- "The JSON parser dominates CPU on the request path."
- "Request p99 rises due to threads waiting on the connection pool."
- "One code path allocates excessive temporary objects."
- "A native compression library is consuming CPU."

The hypothesis must specify which metrics will confirm or refute it.

### Step 2: Document the Environment

Record JDK vendor/full version/VM, OS/architecture/container limits, CPU quota/memory limit/GC collector, application/dependency/profiler versions, JVM flags/JFR settings, and workload/concurrency/duration.

### Step 3: Establish a Profiler-Off Baseline

Run a representative workload with the profiler off or at minimal settings. Record throughput, latency distribution, CPU, allocation, GC, and memory.

This baseline serves to measure profiler overhead.

### Step 4: Warm Up and Separate Phases

Wait for class loading/JIT warm-up using a fixed procedure. Never mix startup and steady state if the question concerns steady state only.

Record timestamps for workload start, warm-up end, and recording start/end.

### Step 5: Choose the Minimal Profile Type

- CPU: execution samples.
- Allocation: allocation sampling.
- Wait/locks: duration events and thread states.
- I/O: file/socket events.
- Full request latency: tracing or wall-clock instrumentation.

Enable only necessary events.

### Step 6: Choose Sample Period, Threshold, and Duration

Pick a period detailed enough without excessive overhead. Pick thresholds aligned with SLAs and event frequency. Run long enough for meaningful sample counts while separating phases and avoiding unbounded capture.

### Step 7: Run Multiple Iterations

Repeat across at least several independent runs. Compare sample distributions, throughput, and latency. If results swing widely across runs, investigate noise/workload drift before concluding.

### Step 8: Measure Overhead

Compare baseline vs. profiler-on: CPU utilization, throughput, p50/p95/p99, allocation rate and GC, RSS and recording buffers, disk I/O and file growth, and application error rate.

If the profiler perturbs the workload beyond acceptable bounds, reduce detail/frequency or use another method.

### Step 9: Read the Profile and Verify Independently

Locate hot frames, check self/inclusive weights, verify source code, and confirm with independent metrics/traces. Never rewrite code solely because one frame looks wide in a single profile.

### Step 10: Record Limitations and Conclusions

Document sample counts, duration, sample period, event thresholds, profiler settings, overhead, workload, and what the tool could not observe.

## 11. Example JFR Capture and Data Verification

### 11.1. Bounded Recording

Example on a JDK supporting the corresponding JFR commands:

~~~bash
jcmd <pid> JFR.start name=cpu-profile settings=profile duration=90s filename=cpu-profile.jfr
~~~

Before running, check:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> JFR.check
~~~

Setting names, options, and command behavior depend on the JDK. Never assume every vendor build uses identical configuration.

### 11.2. Viewing Summary and Event Metadata

~~~bash
jfr summary cpu-profile.jfr
jfr metadata cpu-profile.jfr
~~~

Summary shows recording duration, event counts, and general metadata. Metadata lists event types and fields in that recording.

### 11.3. Printing an Event Group

~~~bash
jfr print --events jdk.ExecutionSample cpu-profile.jfr
~~~

Verify `jfr print` syntax and event names against the tool version. Output can be large; filter by event, thread, or time range if supported by the tool.

### 11.4. Analyzing in Java Mission Control

JMC can visualize event timelines, threads, hot methods, allocations, and GC. Available tabs/visualizations depend on JMC/JDK version and recorded event data.

Check metadata and recording settings before interpreting an empty chart; the event may have been disabled or absent in the workload.

## 12. Example: CPU Hotspot or Latency Bottleneck?

An API shows 900 ms p99 latency yet average CPU is only 35%.

1. Collect request latency histograms and distributed traces.
2. Collect JFR execution samples to inspect CPU hot paths.
3. Collect socket read, thread park, and monitor events if needed.
4. Compare running threads against waiting threads.
5. Check connection pool pending/acquire wait times.
6. Determine whether most of the 900 ms sits in CPU, locks, I/O, or queues.
7. Target fixes at the confirmed time component.

If the CPU profile shows JSON serialization using 20% CPU, optimizing the serializer may lower CPU without necessarily fixing 700 ms of database wait. Always separate CPU bottlenecks from latency bottlenecks.

## 13. Example: Allocation Samples and Retained Heap

A JFR allocation profile shows `buildResponse` carrying heavy allocation weight.

That suggests the method creates many bytes or objects during the profiled window. It does not tell you how many objects survive GC, which objects are held by a cache, whether a memory leak exists, the method's exact retained heap, or how escape analysis/TLAB handled those objects.

Next steps:

1. Confirm allocation samples are sufficient and repeatable across multiple runs.
2. Inspect object types and allocation weights.
3. Inspect code paths and expected lifetimes.
4. If retention is suspected, capture a planned heap dump.
5. Use dominators/GC roots to identify retaining owners.
6. Compare post-GC heap and retained sizes.

Allocation pressure and retained heap are two distinct questions.

## 14. Example: Choosing Thresholds for Lock Contention

Suppose the request p99 SLA is 200 ms and a lock is suspected of causing waits.

- A 100 ms threshold focuses on major waits likely breaching SLA.
- A 10 ms threshold catches moderate waits while producing more events.
- A 1 ms threshold can create dense, hard-to-analyze recordings if the lock is heavily used.

Start with a threshold meaningful relative to SLA, then lower it if short waits need inspection. Combine thread dumps to view owners with JFR timelines to inspect durations.

Thresholds only filter events per configuration; they do not prove shorter waits do not exist.

## 15. Measuring Overhead via A/B Testing

### 15.1. Experiment Design

- **A:** profiler off or minimal configuration.
- **B:** profiler on with target deployment settings.

Hold constant: JDK, flags, workload, CPU quota, memory limit, dataset, concurrency, and run duration.

### 15.2. Metrics to Compare

| Metric | What to Watch |
|---|---|
| Throughput | Does it drop when the profiler is enabled? |
| p50/p95/p99 | Does latency rise? |
| Process CPU | How much extra CPU does the profiler consume? |
| Allocation rate | Does the profiler allocate additional objects? |
| GC frequency/pause | Does monitoring alter GC behavior? |
| RSS/heap | Do recording buffers or agents raise memory? |
| Disk I/O | Does recording cause storage contention? |
| File size | Does event volume stay within budget? |
| Error rate | Does the profiler trigger timeouts or overload? |

### 15.3. Repeatability and Noise Control

Run multiple A/B iterations in alternating or interleaved order to reduce drift. Keep warm-up identical. Never run A off-peak and B at peak and attribute the difference to the profiler.

### 15.4. Setting an Overhead Budget

Define tolerances before testing: throughput does not drop past allowed limits, p99 stays within budget, CPU headroom remains sufficient, RSS and disk growth stay bounded, and error rates do not rise meaningfully.

Limits must be set by service SLA and capacity; never apply one universal percentage across all applications.

## 16. Maximizing Detail While Preserving Observability

### 16.1. Start with Light Profiles

Use a standard low-detail configuration to pinpoint suspect areas, then raise event/stack detail selectively. This keeps event volume down and analysis focused.

### 16.2. Trigger-Based Capture

Recordings can be triggered when CPU exceeds a threshold across multiple windows, p99 climbs, GC pauses breach SLA, allocation rates spike, or thread counts/lock waits rise.

Triggers must enforce cooldowns, rate limits, and recording duration caps. Avoid continuously firing new recordings when the system is already overloaded.

### 16.3. Rotation and Retention

Long recordings need file/chunk retention policies. Define max total size, max concurrent recordings, retention period, storage path, access permissions, off-host transfer workflow, and completeness verification.

### 16.4. Omit Stack Traces When Unneeded

If only counts or durations are required, avoid enabling stack traces on every event. Stack traces aid attribution but increase CPU, memory, and file size.

### 16.5. Filter and Aggregate in the Right Place

Filter events by thread, package, or duration if tools support it. Avoid filtering prematurely before hot paths are known, yet avoid retaining unbounded raw events.

## 17. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| 100 samples means the method ran 100 times | Samples are observations at sampling instants |
| 40% in a flame graph means 40% of request latency | Usually the share of sample weight in the profile |
| CPU profiles explain all latency | Threads waiting on I/O or locks may not appear in CPU samples |
| No native frames means native code uses no CPU | Native stack or symbol support may be missing |
| Shorter sample periods are always more accurate for free | Higher sample rates can raise overhead and event volume |
| Longer recordings are always better | They can blend phases and bloat files |
| JFR profiles always contain the same events on all JDKs | Events and settings vary by JDK/version |
| Allocation samples are exact object counts | Sampling/weights only estimate allocations |
| Allocation profiles prove memory leaks | Retention requires heap analysis and GC root evidence |
| The widest frame is always the method to optimize | It may be an inclusive caller; inspect self weight |
| Flame graphs are timelines | Horizontal width shows weight, not chronological order |
| Instrumentation never alters the program | Probes can affect JIT, timing, and contention |
| JFR has zero overhead | Events, stacks, buffers, and disk all carry cost |
| One profile is enough to conclude | Requires representative workloads and multiple runs |

## 18. Checklist Before Concluding from a Profiler

- Is the profiling question CPU, wall-clock, allocation, locks, or I/O?
- Does the profiler use sampling, instrumentation, or event recording?
- Are JDK/vendor/version and profiler version documented?
- Is the workload representative of production?
- Were startup, warm-up, and steady state separated?
- Is sample count sufficient and stable across multiple runs?
- Are sample period, event thresholds, and stack depth documented?
- Are blocked/parked threads observed with appropriate data?
- Are native stacks and symbols supported?
- Have sample counts been kept distinct from invocation counts?
- Have CPU samples been kept distinct from wall-clock latency?
- Have self weight and inclusive weight been distinguished?
- Were filtered/lost events and recording buffers checked?
- Were CPU, allocation, GC, RSS, and I/O overhead measured?
- Are an A/B baseline and acceptance criteria defined?
- Does the conclusion state uncertainty and profile limitations?

## Key Takeaways

Profilers provide evidence with distinct scope and accuracy bounds. Sampling profilers estimate activity distributions from samples; they neither count every invocation nor measure exact per-method times. CPU samples primarily capture where threads execute, missing wait times on locks, I/O, or queues. Sample periods, workload phases, short code segments, native frames, stack depth, and sample counts can all introduce bias. JFR adds events covering execution, allocation, locks, threads, I/O, GC, and safepoints depending on JDK/settings, while event thresholds, stack traces, buffers, and durations govern both detail and overhead. Choose the profiler around the question, separate CPU from wall-clock time, read self vs. inclusive weights accurately, run representative workloads repeatedly, and measure A/B overhead with the profiler enabled. Conclusions must document settings, sample counts, durations, overhead, and what the tool could not observe; never treat a flame graph as absolute measurement.
