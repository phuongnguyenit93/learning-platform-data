# Distinguishing Statistical Samples from Complete Operation Counts

JFR can record data in several ways. Some events are sampled periodically to estimate where CPU is spent or where allocations originate; some events are emitted each time a runtime occurrence happens; and some events are recorded only if duration exceeds a threshold. Consequently, the number of events seen in a JFR file does not automatically equal the actual number of operations in the application.

This distinction determines how profiling results should be read. If `jdk.ExecutionSample` appears 2,000 times, it does not mean the corresponding method was called exactly 2,000 times. That is the count of collected stack samples, used to estimate execution time distribution. Likewise, `jdk.ObjectAllocationSample` is allocation sampling data; the sample count is not the number of objects created. Conversely, an event designed to record each time an operation completes can support counting occurrences, but only when the event is enabled, not filtered by threshold/throttling, the recording suffers no data loss, and instrumentation genuinely emits exactly one event per operation.

This lesson distinguishes three data groups: statistical samples, occurrence events, and duration-filtered events. You will learn how to interpret samples/weights, check thresholds and recording settings, create application events when operations need to be counted, cross-check against metrics counters, and avoid turning a JFR event count into a misleading exact number.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between statistical sampling and event counting.
2. Understand why the number of execution samples is not a method call count.
3. Interpret allocation samples and the `weight` field accurately as estimates.
4. Identify occurrence events and duration/threshold events in JFR.
5. Understand how `enabled`, `threshold`, `period`, `throttle`, and data loss affect data.
6. Distinguish recorded event counts from actual application operation counts.
7. Design a custom JFR event to observe a business operation.
8. Choose metrics counters when exact, stable counts are required.
9. Combine JFR, application metrics, and traces to explain performance.
10. Evaluate limits, error margins, and overhead before concluding from a recording.

## 1. Three Ways JFR Represents Activity

### 1.1. Statistical Samples

Sampling is a technique for observing a subset of activity by time or probability. Instead of recording every execution, the profiler takes samples periodically or via a sampling mechanism to estimate program behavior.

For example, an execution sampler can capture the stacks of running threads periodically. If a method appears in many samples, that indicates the method or code beneath it accounted for a significant portion of CPU time during the measurement window.

Samples answer questions such as:

- Where are threads typically running?
- Which stack accounts for many CPU samples?
- Which area has high allocation pressure?
- Did the activity distribution shift between two intervals?

Samples do not directly answer accurately:

- How many times was the method called?
- How many business requests completed?
- Exactly how many objects were allocated?
- What is an operation's latency if the event only samples CPU stacks?

### 1.2. Occurrence Events

An occurrence event is emitted when a specific event happens, such as a thread starting, a class loading, or an application event being committed.

If the event is enabled and unfiltered, the number of event records can represent how many times the JVM emitted that event in the recording. However, you must understand what that event represents.

For example:

- Counting `jdk.ThreadStart` events shows how many thread-start events were recorded.
- Counting `jdk.ClassLoad` events shows how many class-load events were recorded per the JVM's definition.
- Counting a custom `com.example.OperationCompleted` event can show how many times instrumentation emitted the operation-completed event.

These counts do not automatically equal request counts, transactions, or object allocations. The relationship depends on the event's semantics.

### 1.3. Duration Events and Thresholds

Some events describe operations with duration, such as lock contention, socket reads, or file I/O. Events may be recorded only when duration exceeds a threshold.

For example, if the socket read event threshold is 10 ms, read operations faster than the threshold may not appear. Counting events then only tells you how many recorded operations exceeded the threshold, not the total number of socket reads.

Thresholds are useful for reducing event volume and focusing on slow operations. They are unsuitable when the goal is counting every occurrence.

### 1.4. Overall Comparison

| Data Type | Mechanism | Meaning of Record Count | Appropriate Question |
|---|---|---|---|
| Statistical sample | Time-based or probabilistic sampling | Number of samples collected | Which code paths consume CPU or allocation? |
| Occurrence event | Emit event when occurrence happens | Number of recorded events | How many times was a specific event emitted? |
| Duration event with threshold | Emit event when operation ends and meets criteria | Number of recorded operations after filtering | How many slow operations exceeded the threshold? |
| Application counter | Increment counter per business logic | Number of operations per application definition | How many requests/payments/jobs were processed? |

A JFR file can contain all three event types. Identify the type of each event before interpreting numbers.

## 2. Execution Sampling Is Not Method Invocation Counting

### 2.1. `jdk.ExecutionSample`

`jdk.ExecutionSample` is a common sampling event in JFR for observing stacks of executing Java threads. Samples are collected periodically or according to runtime sampling settings.

For example, in a recording, method `calculatePrice()` appears in 35% of execution samples. This means stacks containing that method accounted for a substantial share of collected execution samples. It is a signal to investigate CPU cost, not proof that the method was called in 35% of requests or called a number of times equal to 35% of total samples.

### 2.2. Example of Sample Counts

Suppose a recording collects:

| Stack/Method | Execution Samples |
|---|---:|
| `calculatePrice()` | 3,500 |
| `serializeResponse()` | 2,000 |
| `loadConfiguration()` | 500 |
| Total | 10,000 |

If sampling is relatively uniform across the same time span and thread set, you can use sample proportions to estimate observed CPU time distribution:

- Stack containing `calculatePrice()`: ~35% of samples.
- Stack containing `serializeResponse()`: ~20% of samples.
- Stack containing `loadConfiguration()`: ~5% of samples.

Do not conclude `calculatePrice()` was called 3,500 times. A single long invocation can occupy many samples; thousands of very fast invocations may barely appear in samples.

### 2.3. Sampling Has Variance

Samples are statistical observations. Results can fluctuate due to:

- Short recordings.
- Low sample frequency.
- Changing workload during measurement.
- Short bursts occurring between samples.
- Changing active thread counts.
- Sampling bias or limitations of the sampling mechanism.
- Unrecorded or depth-limited stack traces.

Increasing recording duration or sample count can stabilize estimates, but increases event volume and potentially overhead. No single duration fits every workload.

### 2.4. Execution Samples Primarily Reflect Running Time

Execution sampling helps locate CPU-consuming code paths. A thread waiting on network, sleeping, or blocked may not appear in execution samples the way a CPU-running thread does.

To analyze wall-clock latency or wait time, also inspect:

- Thread state and thread park events.
- Java monitor contention.
- Socket/file I/O duration events.
- Application tracing/span durations.
- Request-level latency metrics.

Do not use CPU sample distributions to directly infer wait times or end-to-end latency.

### 2.5. Few Samples Do Not Mean Few Calls

A very fast method may be called millions of times while consuming little CPU, thus rarely appearing in execution samples. If the goal is counting invocations, use instrumentation or a counter at the call site.

## 3. Allocation Sampling Is Not Object Count

### 3.1. `jdk.ObjectAllocationSample`

`jdk.ObjectAllocationSample` is an allocation sampling event. It helps identify classes and stacks tending to generate heavy allocations without recording a full event for every object in every situation.

Sample count is not the total number of objects created. One sample can represent an estimated amount of allocation according to the sampling mechanism.

### 3.2. The `weight` Field

Some allocation samples include a `weight` field representing the weight/estimated allocated bytes represented by that sample per event and runtime semantics.

Illustrative example:

| Class/Stack | Sample Count | Illustrative Total Weight |
|---|---:|---:|
| `byte[]` from response encoder | 120 | 48 MiB |
| `String` from parser | 80 | 12 MiB |
| `HashMap$Node` from cache | 60 | 8 MiB |

An accurate interpretation is that allocation samples suggest `byte[]` from the response encoder contributed the largest estimated allocation bytes in the observed samples. Do not conclude the application created exactly 120 byte arrays.

How JFR computes and displays `weight` depends on the event type and JDK. Read the event metadata and runtime documentation; do not assume `weight` is the single sampled object's size or object count.

### 3.3. Distinguishing Allocation Rate from Live Set

Allocation samples reflect object creation activity. They do not say how long those objects stay alive.

- High allocation rate with stable post-GC live set may be allocation churn.
- Live set growing across multiple GCs may be object retention or rising workload.
- Many allocation samples do not prove a memory leak.
- Heap dumps and paths to GC roots are needed when you want to know which objects are retained.

### 3.4. Other Allocation Events

Some JDKs provide other detailed allocation events, such as TLAB-related or outside-TLAB allocation events. Their semantics differ: TLAB events may describe TLAB allocation/refill events, whereas allocation sample events use sampling to estimate activity.

Do not sum event counts across different allocation event types as if they each counted one object once. Check metadata and event descriptions for the specific JDK in use.

## 4. Occurrence Events and Event Counts

### 4.1. One Event Does Not Equal One Business Operation

An occurrence event only represents the event defined by the JVM or instrumentation. For example:

- One request can generate many thread-related events.
- One transaction can perform many I/O events.
- One request can trigger multiple GC-related events or zero GC events.
- One class load event is not the number of times the class is used.
- One GC event is not the number of objects reclaimed.

Counting events is meaningful only when the event definition matches the unit being measured.

### 4.2. When Can an Event Count Be Complete?

To treat an event count as the number of occurrences of an event type, confirm:

1. The event is emitted once per occurrence under the chosen definition.
2. The event was enabled in the recording.
3. No threshold filtered out some instances.
4. No throttle/rate limit dropped events.
5. The recording covers the entire counting window.
6. There was no data loss or file truncation.
7. The event was not emitted multiple times for a single operation.
8. The event carries proper operation identity if requests must be distinguished.

Even when all conditions hold, exact conclusions apply only to how many times that event was emitted and recorded. If instrumentation misses a code path, the event count still fails to reflect all business operations.

### 4.3. Counting Events in a File

The `jfr` tool can print or summarize events from a file. Specific filtering syntax depends on version:

~~~bash
jfr summary recording.jfr
jfr print --events jdk.ThreadStart recording.jfr
~~~

Summary can display event counts by type. These are counts of events present in the recording file, not a universal count of all application activity.

When an exact count is needed, verify event semantics, settings, recording span, and data loss status before using summary numbers as operational counts.

## 5. Duration Events and Threshold Filtering

### 5.1. Event Duration

A duration event records an operation with a start and end, such as monitor wait time or I/O time. JFR may save the event only when duration satisfies a threshold.

An event can have:

- Start time.
- Duration.
- Thread.
- Stack trace.
- Resource/operation fields.
- Event-specific fields.

### 5.2. Thresholds Drop Short Events

Suppose `jdk.SocketRead` has a 10 ms threshold. If 1,000 socket reads occur during the recording:

- 20 last at least 10 ms.
- 980 are shorter than 10 ms.

The recording may store only the 20 events exceeding the threshold. The summary count of 20 is not the total number of socket reads; it is the number of qualifying recorded events.

Thresholds help focus on slow operations and reduce overhead. However, they prevent event counts from representing total counts.

### 5.3. Setting a Low or Zero Threshold

If you need to record every duration event of an instrumented type, consider lowering the threshold, even to zero where the event/configuration permits. However:

- Event volume can surge dramatically.
- CPU and disk overhead rise.
- Recording files grow larger.
- Ultra-short events can generate lots of low-value data.
- The runtime or specific event may impose its own limits/semantics.

Only change thresholds with a clear question and after evaluating overhead. Verify actual settings in JMC/JFC or using your JDK's JFR configuration tools.

### 5.4. Threshold Differs from Sampling Period

Two commonly confused settings:

- Sampling period determines how often samples are taken over time.
- Duration threshold determines the minimum event duration required to be recorded.

Lowering a threshold does not make the execution sampler sample more frequently. Increasing sampling frequency likewise does not guarantee short duration events are fully recorded.

### 5.5. Event Throttling

Some events/configurations can apply throttling to cap recording rate. When throttling is active, the event count in the file can be lower than the number of times the event occurred.

Inspect actual settings rather than reading only template names. When a complete count is needed, verify both thresholds and throttling.

## 6. Periodic Events and Counters

### 6.1. Periodic Sampling

Some events are emitted periodically, such as CPU load or execution samples. Each record reflects an observation point, not a business occurrence.

If a periodic event appears 60 times in a one-minute recording, that typically indicates roughly 60 recorded samples/measurements, not that the application served 60 requests.

### 6.2. Counters vs. Samples

A counter is a cumulative value or occurrence count measured at an instrumentation point. Examples:

- Completed requests.
- Consumed messages.
- Committed transactions.
- Errors by type.
- Cache hits/misses.

Counters are usually better suited than JFR sampling when the question is "how many operations occurred?". JFR is better suited when the question is "where and why do operations spend time?".

### 6.3. Counter Deltas

If a counter is monotonic, the number of operations in a window can be calculated as:

\[
\text{count}_{window} = C_{end} - C_{start}
\]

You must account for process restarts, counter resets, rollovers, or label cardinality. For counters broken down by status/endpoint, define stable labels to avoid cardinality explosion.

### 6.4. Counters Do Not Replace Traces

Counters tell you totals and rates, but not per-operation stacks/latencies. Traces/spans or custom JFR events can provide duration and context for a subset of operations.

Combine them:

- Counters for counting.
- Histograms for latency distribution.
- JFR sampling for CPU/allocation hotspots.
- Traces to follow one request across multiple components.

## 7. Creating Custom JFR Events for Application Operations

### 7.1. When Are Custom Events Needed?

When you need to observe a business unit lacking a corresponding JVM event, the application can define a custom JFR event. Examples:

- One completed order processing operation.
- One batch partition run.
- One downstream service call.
- One pricing calculation.
- One retry or cache refresh.

Events should have clear semantics: which operation one event represents, at what point in time, and which fields to record.

### 7.2. Example Event Measuring an Operation

~~~java
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.Operation")
@Label("Application operation")
@Category({"Application", "Service"})
@Description("One completed application operation")
public final class OperationEvent extends Event {
    @Label("Operation")
    public String operation;

    @Label("Succeeded")
    public boolean succeeded;

    @Label("Items")
    public long itemCount;
}
~~~

### 7.3. Committing an Event for Each Completion

~~~java
void processOrder(Order order) {
    OperationEvent event = new OperationEvent();

    if (event.isEnabled()) {
        event.operation = "process-order";
        event.begin();
    }

    try {
        performOrderWork(order);
        if (event.isEnabled()) {
            event.succeeded = true;
        }
    } catch (RuntimeException failure) {
        if (event.isEnabled()) {
            event.succeeded = false;
        }
        throw failure;
    } finally {
        if (event.isEnabled()) {
            event.end();
            if (event.shouldCommit()) {
                event.commit();
            }
        }
    }
}
~~~

This example illustrates one event per pass through the wrapper, though instrumentation semantics still require verification. If the event is disabled or filtered by threshold, no record is written for that call. If code has exit paths bypassing the wrapper, those are not counted.

For duration events intended to record every invocation, configure the event not to filter by duration (an appropriate threshold, typically zero) and confirm the event is enabled. If only slow operations are desired, set a threshold intentionally and do not call the resulting event count the total operation count.

### 7.4. Never Put Sensitive Data into Events

Custom events may be stored in JFR files and shared for analysis. Avoid recording:

- Passwords, tokens, API keys.
- Full request contents.
- Unnecessary personal data.
- SQL containing sensitive values.
- Very high-cardinality IDs when unnecessary.

Use operation types, outcomes, buckets, sizes, or correlation IDs sanitized per data policy.

### 7.5. Cost of Per-Operation Events

Per-request events can generate high data volume in high-throughput systems. Measure overhead, event rate, recording size, and CPU. Consider recording events only for a subset of operations, using intentional sampling, or recording detailed events when anomalous conditions are detected.

If a complete count is required, sampling cannot replace counters. Use lightweight metric counters alongside JFR sampling for root-cause analysis.

## 8. Choosing the Right Tool for the Question

| Question | Appropriate Tool | Interpretation |
|---|---|---|
| Which code paths consume CPU? | JFR execution sampling | Sample share estimates CPU distribution |
| Where do allocations originate? | JFR allocation samples | Samples/weights estimate allocation pressure |
| How many requests completed? | Application counter | Counter delta over window |
| How many operations exceeded 100 ms? | Duration event with matching threshold or latency histogram | Filtered count; verify threshold |
| Which request was slow and why? | Trace/span, custom event, JFR | Combine duration with stack/runtime context |
| How many times did threads start? | Occurrence event if fully enabled | Recorded event count, not equal to requests |
| Which objects remain on the heap? | Heap dump | Object graph/retention, not sampling |
| When did GC pauses happen? | JFR GC events and GC logs | Event/pause timeline, verify recording coverage |

Do not pick a tool solely because it outputs a number. Pick a source whose semantics match the question.

## 9. Evaluating Sample Reliability

### 9.1. Sufficiently Long Recording

The recording must cover representative workload cycles. A recording of a few seconds can miss batches, periodic tasks, or infrequent bursts.

### 9.2. Stable or Clearly Segmented Workload

If load fluctuates sharply, do not collapse all samples into one ratio. Split the recording into phases: warm-up, steady state, peak, recovery, or incident.

### 9.3. Adequate Sample Count

With few samples, a handful of stack events can swing percentages wildly. Increase duration or sampling frequency when needed, balancing overhead. Report sample count and duration alongside percentages.

### 9.4. Reading `weight` per Event

Do not apply one interpretation of `weight` to every event. Read event metadata and event docs in the target JDK. One `weight` may represent estimated allocation bytes; another event may lack `weight` or have a similarly named field with different meaning.

### 9.5. Checking for Data Loss and Recording Gaps

Recordings can lose events due to buffer pressure, disk I/O, limits, or stopped/truncated recordings. Check warning/data-loss events if emitted by the runtime, recording status, start/end timestamps, and file integrity.

Do not conclude "everything was counted" if there are signs of data loss or the recording does not cover the full measurement window.

### 9.6. Sampling Cannot Guarantee Catching Ultra-Short Bursts

A CPU-intensive operation lasting only a tiny interval may miss sampling points. Repeating runs can raise observation probability, though sample count still never becomes an invocation count.

## 10. Workflow for Analyzing a JFR Recording

### Step 1 — Define the Question

Write clearly whether the goal is CPU hotspots, allocation pressure, latency, business operation counts, or operations exceeding a threshold. One recording can support multiple questions, though each requires its own interpretation.

### Step 2 — Check Settings

Confirm which events were enabled, sampling periods, thresholds, throttling, stack traces, and duration. Do not infer settings solely from the name `default` or `profile`.

### Step 3 — Inspect Summary and Event Types

Use `jfr` or JMC to inspect event types and record counts. Classify each event as a sample, occurrence, or duration event.

### Step 4 — Analyze Samples

For execution samples, check stack shares and recording duration. For allocation samples, inspect classes, stacks, and weights per event semantics. Do not call sample counts invocation counts or object counts.

### Step 5 — Analyze Event Counts

For occurrence events, confirm the event is emitted once per occurrence to be counted. Check thresholds/throttling and data loss. For custom events, inspect instrumented code paths.

### Step 6 — Cross-Check Counters and Histograms

Compare completed request counts, error counters, and latency histograms over the recording window. If custom event counts differ from metrics counters, check sampling/thresholds, event enablement, recording gaps, and instrumentation logic.

### Step 7 — Cross-Check Traces and Logs

Use traces to inspect individual requests, logs to understand business state, and JFR to understand JVM behavior. Ensure timestamps/timezones and correlation contexts align.

### Step 8 — Document Conclusion Boundaries

Reports should clearly distinguish complete counts under an event contract, post-threshold counts, and statistical estimates. Document JDK version, settings, duration, sample counts, data loss, and workload.

## 11. Data Interpretation Examples

### 11.1. CPU Samples Are Not Invocation Counts

A 60-second recording contains 12,000 execution samples. Stacks containing `compressPayload()` appear 3,000 times.

Appropriate conclusion: this stack accounts for roughly 25% of observed execution samples in the recording, making it a CPU hotspot candidate.

Inappropriate conclusion: `compressPayload()` was called 3,000 times. One long invocation can appear in many samples; many short invocations may appear in very few samples.

### 11.2. Allocation Sample Weight

JFR shows 200 allocation samples for `byte[]` with a total weight of 80 MiB.

Appropriate conclusion: under the event/runtime's weighting mechanism, samples suggest the largest share of represented allocation bytes comes from stacks creating `byte[]`.

Inappropriate conclusion: the application created only 200 byte arrays or allocated exactly 80 MiB of object payload. Check weight semantics and cross-check with allocation metrics.

### 11.3. Duration Threshold Lowers Count Below Total

The application executes 50,000 socket reads during a recording. The event threshold is set to 20 ms, and only 120 events are recorded.

Appropriate conclusion: 120 socket read events exceeded the threshold and were recorded as configured.

Inappropriate conclusion: the application performed only 120 socket reads. Operations shorter than the threshold may not appear.

### 11.4. Custom Events Cross-Checked Against Counters

Application metrics record 10,000 completed orders. The custom JFR event has 9,850 records.

Before concluding 150 operations were lost, check:

- Did the recording start before traffic began and end after traffic stopped?
- Was the event enabled throughout the entire recording?
- Did a threshold filter out short operations?
- Was there event throttling or data loss?
- Did any completion code path bypass instrumentation?
- Do the counter and JFR share the exact same definition of "completed"?

Once these causes are ruled out, investigate instrumentation logic. Do not automatically blame the discrepancy on a JFR bug.

### 11.5. High Event Count with Low Business Count

One request can produce many I/O, lock, or allocation events. High event counts reflect detailed runtime activity, not necessarily a correspondingly high request count.

Always distinguish the unit: request, operation, database query, socket read, allocation sample, or GC event.

## 12. Optimizing Recordings for the Measurement Goal

### 12.1. Finding CPU Hotspots

Use execution sampling during a window with representative load. Ensure the sampling event is enabled and stack traces suffice to distinguish code paths. Inspect sample shares alongside total sample count and duration.

Do not try to convert sampling into an exact invocation count by multiplying sample count by the period.

### 12.2. Finding Allocation Pressure

Use allocation sampling and inspect weights/classes/stacks per event metadata. If exact object counts are required, use specialized instrumentation or controlled allocation benchmarks; never infer them from allocation sample counts.

### 12.3. Counting Every Operation

Prefer well-defined application metrics counters. If JFR context per operation is needed, use a custom event once per operation configured without filtering that event. Monitor overhead, event loss, and coverage.

### 12.4. Counting Slow Operations

Thresholded duration events are an appropriate choice. State clearly that the count reflects operations exceeding the threshold, not total operations. Base thresholds on SLAs or target percentiles.

### 12.5. Measuring Latency Distribution

Use histograms/summaries from metrics or tracing. JFR duration events can add stack/runtime context, though if a threshold filters events, they do not represent the full distribution.

## 13. Interpretation Errors and Fixes

### 13.1. Using Sample Count as Call Count

Fix: inspect the event type; if it is a sample, report sample proportion or weight estimates. Use counters/instrumentation to count invocations.

### 13.2. Summing Sample Weights Across Events with Different Semantics

Fix: read event metadata, units, and weight definitions. Sum only weights sharing the same meaning and scope.

### 13.3. Counting Duration Events While Forgetting Thresholds

Fix: state the threshold and throttle in the report; label the number as the count of events passing the filter criteria.

### 13.4. Comparing Two Recordings with Different Settings

Fix: keep the same JDK, settings, thresholds, sampling periods, workload, and duration when comparing. If they differ, note the differences and do not treat ratios as direct comparisons.

### 13.5. Comparing Recordings of Different Durations

Fix: normalize by time only when event streams and workloads are sufficiently comparable. For samples, compare shares/distributions and sample counts; for counters, use deltas over equivalent windows.

### 13.6. Not Checking for Data Loss

Fix: inspect recording warnings, data-loss events if present, file integrity, and buffer/disk pressure. Document limitations if verification is impossible.

### 13.7. Instrumentation Missing Some Code Paths

Fix: place events at unified boundaries, test success/failure/retry/cancel paths, and cross-check against business counters.

## 14. Checklist for Reading JFR Samples and Event Counts

- [ ] Identified whether the event being read is a sample, occurrence, or duration event?
- [ ] Sampling period/frequency and recording duration documented?
- [ ] Execution samples treated as CPU activity distribution rather than call counts?
- [ ] Allocation samples and weights interpreted per event metadata?
- [ ] Thresholds of duration events confirmed?
- [ ] Event throttling/rate limits checked?
- [ ] Was the event enabled throughout the entire recording?
- [ ] Does the recording cover the full measurement window?
- [ ] Were there any data losses, gaps, or file truncation?
- [ ] Do event semantics match the business unit to be counted?
- [ ] Does the custom event fire exactly once across every measured code path?
- [ ] Do counters/histograms share the same definition and time window?
- [ ] Was sampling/instrumentation overhead evaluated?
- [ ] Does the report clearly distinguish exact counts from statistical estimates?

## 15. Mistakes to Avoid

1. **Assuming execution sample count is method invocation count.** One long invocation can appear in many samples.
2. **Assuming a method with few samples was called rarely.** Fast methods can be called heavily while using little CPU.
3. **Assuming allocation sample count is the number of allocated objects.** It is an allocation sample, not an event for every object.
4. **Assuming `weight` is always object size.** `weight` has event- and runtime-specific semantics, typically serving as an estimation weight.
5. **Assuming JFR event counts always equal actual total operations.** Events can be affected by disablement, thresholds, throttling, or data loss.
6. **Assuming duration event counts include every duration.** Thresholds can filter out short operations.
7. **Assuming setting threshold to zero solves all missing counts.** Events must still be enabled, recordings must cover the window, and no data can be lost.
8. **Assuming sampling period and duration threshold are the same.** One controls sampling frequency; the other filters by duration.
9. **Assuming one occurrence event represents one request.** True only if semantics and instrumentation are designed that way.
10. **Assuming GC event count equals reclaimed object count.** One GC event represents a collection per runtime definition.
11. **Assuming CPU samples reflect wall-clock latency.** Waiting threads may not appear like CPU-running threads.
12. **Assuming a high sample share proves a method causes latency for all requests.** Cross-check traces and request metrics.
13. **Assuming higher sampling frequency is always better.** It can increase overhead and event volume.
14. **Assuming a short recording adequately represents the workload.** Bursts, batches, and periodic tasks can be missed.
15. **Assuming custom JFR events automatically produce exact counts.** Events must be enabled with controlled thresholds/throttling, coverage, and verified instrumentation.
16. **Assuming JFR replaces metrics counters.** Counters are better suited for stable business counts.
17. **Assuming metrics counters explain CPU hotspots.** Profilers/samples and traces are needed to identify root causes.
18. **Assuming event counts of different types can be summed.** Different events carry different units and semantics.
19. **Assuming two recordings are comparable despite differing settings.** Sampling period, thresholds, and event sets alter results.
20. **Assuming recorded event counts are complete merely because the file opens.** Verify recording coverage and signs of data loss.

## Conclusion

JFR contains statistical samples, occurrence events, and duration events that may be filtered by thresholds. Execution samples estimate CPU distribution; allocation samples and weights estimate allocation pressure. Sample counts are neither method call counts nor created object counts.

An event count can represent the number of times a defined event occurred only when event semantics match what is being measured, the event is enabled, no thresholds/throttling drop occurrences, the recording covers the full window, and no data loss occurs. Thresholded duration events count only operations exceeding the recording condition.

When complete business counts are needed, use application counters or custom events with verified instrumentation. Use JFR sampling to locate hotspots, allocation events to understand memory pressure, duration events to find slow operations, and traces/histograms to analyze latency. Reports must always explicitly separate exact event counts, post-filter counts, and statistical estimates.