# Correlating Application Latency Spikes with Runtime Events

When p95 or p99 latency spikes, the first question is usually whether the JVM caused that delay. A GC pause, safepoint, parked thread, lock contention, CPU saturation, or slow I/O can all coincide with stretched requests. Java Flight Recorder (JFR) provides the runtime event timeline to test these hypotheses; application metrics and distributed tracing reveal which requests were impacted and to what extent.

To correlate two data sources, you must place them on the same timeline, understand the exact semantics of each event, and check the overlap between requests and runtime activity. A GC event occurring near a p99 spike does not suffice to prove GC was the cause. You must determine whether the pause overlapped the slow requests, whether other requests were impacted simultaneously, and how much of the added latency the pause explains.

This lesson presents a workflow for correlating application latency with GC, safepoints, CPU samples, thread parks/locks, I/O, allocations, and class/runtime events. You will learn how to synchronize timestamps, use trace IDs and custom JFR events, read timelines, distinguish correlation from causation, and write conclusions backed by evidence and explicit limitations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish request latency, service latency, queue time, CPU time, and runtime event duration.
2. Synchronize timestamps across application metrics, traces, logs, and JFR.
3. Identify the time window where a latency spike occurred.
4. Correlate GC pauses and safepoints with impacted requests.
5. Use CPU samples to investigate CPU-consuming code paths.
6. Use thread parks, monitor contention, and I/O events to identify wait times.
7. Understand limitations of sampling, thresholds, and event coverage.
8. Design custom JFR events carrying appropriate operation context/correlation IDs.
9. Combine JFR with histograms, traces, logs, and OS/container metrics.
10. Distinguish temporal correlation from causal evidence.
11. Build verifiable diagnostic timelines and reports.
12. Avoid false conclusions from a single event near a slow request.

## 1. Understanding Time Quantities Accurately

### 1.1. Request Latency

Request latency is the time from start to finish of a request as defined by the measuring system. For example, a gateway measures from receiving the request to sending the response; an application measures from handler start to handler completion.

Two different measurement points can yield different latencies. Before analyzing, confirm the exact boundary and layer emitting the metric.

### 1.2. Queue Time, Service Time, and Downstream Time

A request can pass through multiple stages:

- Waiting to enter a worker/thread pool.
- Running application code.
- Waiting on a lock or semaphore.
- Waiting on a database, HTTP service, filesystem, or network.
- Waiting on a GC pause/safepoint that prevents thread progress.
- Serializing and sending the response.

Total latency is the wall-clock duration of the whole chain. CPU time is only the portion when the thread was actively executing on a CPU. A request with low CPU time yet high latency typically spent most of its time waiting, facing scheduling delays, or paused.

### 1.3. Wall-Clock Duration and CPU Duration

| Quantity | Meaning | Common Source |
|---|---|---|
| Request wall-clock latency | Time from request start to end | Metrics, traces/spans |
| Thread CPU time | CPU execution time on a thread | JFR/OS/profiler |
| Runtime event duration | Time a defined event lasted | JFR duration event |
| GC pause duration | Interval during which the application is stopped in a pause | GC logs/JFR |
| Queue wait | Wait time before being processed | Application metrics/traces |
| Downstream duration | Time spent calling a dependency | Traces/spans, client metrics |

Never sum every JFR duration event to deduce request latency. Events can overlap, run on multiple threads, or sit off the request's critical path.

### 1.4. Latency Spikes Can Affect Many Requests

An STW pause typically affects multiple application threads simultaneously. If many requests are in flight during the pause, they can all be stretched together.

Conversely, a request slowed by waiting on one connection or lock may affect only a subset of requests. Impact scope is an important signal for distinguishing JVM-wide causes from localized causes.

## 2. Preparing Data Sources

### 2.1. Application Metrics

At a minimum, you should have:

- Request count.
- Error count/rate.
- Latency histograms by endpoint or operation.
- p50/p95/p99 over time windows.
- Concurrency/in-flight requests.
- Queue depth and queue wait if available.
- Downstream latency if the application calls dependencies.

Histograms are more useful than recording only a p99 gauge at each scrape, because histograms allow computing quantiles over arbitrary windows. Document buckets, units, and labels.

### 2.2. Distributed Tracing

Traces/spans provide the timing and duration of individual requests or operations. With a trace ID, you can locate slow requests and see which span dominates duration.

Traces help link a request to downstream calls, database queries, or queue waits. JFR adds JVM runtime state over the same window.

Default JFR events do not carry trace IDs. If direct linking is required, instrumentation or custom events must carry appropriate correlation context.

### 2.3. JFR Recording

Recordings should contain the events needed for your hypothesis:

- GC and GC phases/pauses.
- Safepoints if provided by runtime/settings.
- Execution samples and CPU load.
- Thread parks and monitor contention.
- Socket/file I/O durations.
- Allocation samples.
- Class loading or compilation when relevant.

Event names and settings depend on JDK/vendor. Confirm events actually exist and were enabled in the recording using JMC, JFR metadata, or corresponding JDK tools.

### 2.4. GC Logs

GC logs supplement the timeline of collections, pauses, heap occupancy, and phases. They help corroborate JFR events, especially when GC or safepoint details not enabled in the recording are needed.

On JDK 9 and later, unified logging can be enabled at startup:

~~~bash
-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Logging configurations need proper rotation and retention. Do not change startup flags mid-incident without evaluating impact and deployment procedures.

### 2.5. OS and Container Metrics

Collect CPU usage, throttling, run queues, RSS/working set, cgroup memory, disk/network, and process thread counts. JFR does not describe the full state of the host or container.

If CPU quota is throttled, both application threads and concurrent GC workers can slow down even though JFR shows no long GC pause.

## 3. Synchronizing Time Between JFR and Application Data

### 3.1. Using a Common Clock Domain

To link requests with JFR events, timestamps must share a common time axis. Record:

- Timezone of application logs.
- Clock/time source of the JFR viewer/export.
- Recording start/end timestamps.
- Time on the host/container.
- Clock skew across hosts if traces traverse multiple services.

JFR typically displays timestamps as absolute wall-clock times or relative timelines depending on the tool. When exporting, preserve original timestamps and recording metadata so reference points are not confused.

### 3.2. Wall Clock and Monotonic Clock

In Java applications, `System.nanoTime()` suits measuring elapsed duration inside the same JVM because it is unaffected by calendar clock adjustments. `Instant.now()` or wall-clock time suits recording timestamps that can be compared with logs/JFR.

Never compare a `nanoTime` value directly against an epoch timestamp. When needed, record both wall-clock start and elapsed duration, or map elapsed time back to wall-clock timestamps within the same operation.

Example:

~~~java
Instant startedAt = Instant.now();
long startNanos = System.nanoTime();

try {
    handleRequest();
} finally {
    long elapsedNanos = System.nanoTime() - startNanos;
    Instant endedAt = startedAt.plusNanos(elapsedNanos);

    recordLatency(startedAt, endedAt, elapsedNanos);
}
~~~

This is a conceptual example; if an operation runs long and the system clock jumps, wall-clock mapping still carries error. Use monotonic duration for calculating latency, and wall-clock time only for approximate correlation.

### 3.3. Clock Skew Between Hosts

A trace may traverse a gateway, service A, service B, and a database on different hosts. Machine clocks can drift from one another even with NTP enabled.

When analyzing cross-host traces:

- Prefer tracing systems with clock-skew adjustment mechanisms.
- Use per-service span durations rather than subtracting two wall-clock timestamps from different hosts.
- Compare JFR against JVM events on the same host/process.
- Document clock synchronization error margins.
- Avoid concluding one event occurred a few milliseconds before/after another if clock uncertainty exceeds that gap.

### 3.4. Identifying the Incident Window

From metrics or alerts, determine:

- Spike start time.
- End time.
- Affected endpoints/operations.
- p50/p95/p99 before and during the spike.
- Error rate and throughput.
- Proportion of in-flight requests.

Expand the observation window slightly before and after the spike to see baseline state, initiating triggers, and recovery.

### 3.5. Correlation Does Not Require Identical Timestamps

A pause can start before request start and end before request end; the request is still impacted if the pause falls inside its critical interval. Evaluate overlap intervals rather than comparing start timestamps alone.

Given request interval \([R_s,R_e]\) and event interval \([E_s,E_e]\), overlap duration can be estimated as:

\[
\text{overlap} =
\max(0,\min(R_e,E_e)-\max(R_s,E_s))
\]

This formula is valid only when both intervals share a clock domain and compatible duration semantics.

## 4. Reading the JFR Timeline

### 4.1. Opening the Recording and Checking Metadata

Use JMC or the `jfr` tool:

~~~bash
jfr summary recording.jfr
~~~

Verify:

- Recording start/end.
- Event types and event counts.
- Recording duration.
- Whether events exist during the spike window.
- Whether warnings/data loss occurred.
- Whether settings/thresholds suffice to observe the required event types.

A recording with a valid file can still lack critical events if settings disabled them or thresholds filtered them out.

### 4.2. Viewing Events Along the Timeline

In JMC, select the time range matching the latency spike. Filter by event type, thread, and duration. Place GC pauses, safepoints, thread parks, lock contention, and I/O side by side on the timeline.

Do not look only at an event list sorted by duration. Timing position and involved threads often matter more than the longest single event in the entire recording.

### 4.3. Using `jfr print` to Extract Events

Example:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.ThreadPark recording.jfr
~~~

Event names and filtering syntax depend on JDK version. Verify event metadata and the `jfr` tool before scripting.

When exporting, retain timestamps, durations, threads, stack traces, and required fields. Extracting only messages or counts can discard information needed for correlation.

### 4.4. Segmenting the Timeline

Divide the timeline into phases:

1. Pre-spike baseline.
2. Spike onset.
3. Window of affected requests.
4. Spike peak.
5. Recovery.
6. Post-spike baseline.

Comparing phases separates an isolated event from sustained shifts such as CPU saturation, allocation bursts, or queue backlogs.

## 5. Correlating Latency with GC Pauses and Safepoints

### 5.1. GC Pauses Can Stretch Requests

During an STW pause, application threads make no progress on Java code. In-flight requests can be halted mid-execution and resume after the pause.

Example:

- Request starts at 10:00:00.100.
- GC pause runs from 10:00:00.300 to 10:00:00.550.
- Request finishes at 10:00:00.800.

The request interval overlaps a 250 ms pause. Without the pause, latency might have been roughly that much lower, though you cannot automatically claim the entire 250 ms as pure added delay if the request also waited on I/O or hit scheduling delays.

### 5.2. GC Events to Check

Common JFR events on HotSpot include:

- `jdk.GarbageCollection`.
- `jdk.GCPhasePause`.
- Collector-specific phase/heap summary events.

Names and fields can vary by JDK/collector. GC logs serve as a complementary source to confirm collection types, pause durations, and heap before/after.

### 5.3. Comparing Pauses with Request Latency

Verify:

- Does the pause coincide with the p99 rise?
- Which requests were in flight during the pause?
- How many requests overlapped?
- Does the overlap length explain the added latency?
- Do unaffected endpoints show the same pattern?
- Are pauses recurring or a single isolated event?

If multiple endpoints spike simultaneously during a pause, the STW hypothesis strengthens. However, downstream services or host pauses can create similar patterns.

### 5.4. Distinguishing Time-to-Safepoint and Time-at-Safepoint

A safepoint operation can have two major parts:

- Time-to-safepoint (TTSP): time from when the VM requests a safepoint until required threads reach a safe state.
- Time-at-safepoint: time the VM operation runs once threads are stopped.

If a long pause is dominated by TTSP, GC work itself may not be the main time consumer. CPU scheduling, threads inside native/critical paths, or time to poll may contribute.

Some JDKs provide JFR safepoint events for detailed breakdown; if not, use unified safepoint logs. Do not assume every recording has the same event breakdown.

### 5.5. GC Is Not the Only Cause of Safepoints

Other VM operations can also require safepoints. If a pause coincides with a non-GC VM operation, identify that operation before switching collectors or tuning the heap.

### 5.6. Interpretation Example

Metrics show p99 jumping from 90 ms to 340 ms for 2 seconds. JFR/GC logs record a 220 ms pause inside that window, with many requests in flight concurrently.

Reasonable conclusion: the pause overlapped and has sufficient magnitude to explain a substantial part of the latency spike. Continue inspecting GC cause, heap pressure, allocation rate, and TTSP to find why the pause occurred.

Overstated conclusion: "GC explains exactly all 250 ms of added latency" without measuring request-level overlap, queueing, and downstream durations.

## 6. Correlating Latency with CPU Saturation

### 6.1. Execution Samples

`jdk.ExecutionSample` samples stacks of executing threads. If a code path appears at high sample share during the spike window, that indicates it consumed significant CPU in the sample set.

Sample count is not invocation count and does not directly measure wall-clock latency. A request can be slow due to CPU contention even when its own stack accounts for few samples.

### 6.2. CPU Load and Thread CPU

When provided by runtime/settings, check events such as:

- `jdk.CPULoad`.
- `jdk.ThreadCPULoad`.
- `jdk.ExecutionSample`.

Event names, sampling periods, and fields can vary across JDKs. Cross-check with OS/container CPU and throttling metrics.

### 6.3. CPU-Bound Patterns

Common symptoms:

- Process/container CPU is high or throttled.
- Execution samples concentrate in specific stacks.
- Many requests slow down together without long pauses.
- Threads are runnable yet starved of CPU scheduling.
- Concurrent GC workers and application workers compete for CPU.

When CPU quota is exhausted, a concurrent collector can slow the application even with very short pauses. Analyze both GC CPU and application CPU.

### 6.4. Distinguishing CPU-Bound from Blocked

Blocked or parked threads can have low CPU time. If latency is high while execution samples show no heavy code paths, inspect thread states, locks, I/O, and queue waits.

Do not conclude the application has no CPU issue merely because a thread dump shows `WAITING`; other threads may be saturating CPU.

## 7. Correlating Latency with Lock Contention and Thread Parks

### 7.1. Monitor Contention

JFR can provide Java monitor contention events, commonly represented by events such as `jdk.JavaMonitorEnter` depending on the runtime.

Event duration can reflect monitor wait time exceeding the threshold. Inspect:

- Waiting thread.
- Associated monitor/class.
- Stack trace at wait point.
- Duration.
- Thread holding the lock, if corresponding data is available.
- Number of impacted requests.

### 7.2. Thread Parks

Events such as `jdk.ThreadPark` can indicate thread parks from locks, synchronizers, queues, or other concurrency primitives.

Parking is not necessarily a bug. Thread pool workers park normally when idle. Treat it as abnormal only when duration, thread count, and request impact match the incident.

### 7.3. One Lock Can Create Tail Latency

If many requests need the same lock, one thread holding it too long queues the others. JFR can reveal contention durations and waiting thread stacks; traces show which operations stretched.

To locate the lock holder, combine events, thread dumps, and stacks of threads executing inside the critical section. Not every JFR event supplies full owner context.

### 7.4. Thread Pool Starvation

Symptoms:

- Growing queue depth.
- Requests waiting long for workers.
- Worker threads blocked on downstream calls or locks.
- CPU may stay low despite high latency.
- Thread dumps show many workers `WAITING`/`BLOCKED` together.

JFR thread events and trace queue-wait spans distinguish worker starvation from GC pauses.

### 7.5. Duration Thresholds

Monitor contention/park events may be threshold-filtered. If only events longer than 20 ms are recorded, event count is not total lock/park count. Inspect JFC settings before interpreting counts.

## 8. Correlating Latency with I/O and Dependencies

### 8.1. Socket Read/Write

Some JDKs provide events such as `jdk.SocketRead` and `jdk.SocketWrite`. They can record duration, byte count, peer/endpoint fields, and stacks per configuration.

A prolonged socket read does not by itself prove the remote service is slow. Causes can include:

- Remote peer has not yet sent data.
- Network delay or packet loss.
- Socket timeout.
- Remote server processing slowly.
- Client thread experiencing scheduling delays.
- Data arriving in chunks.

Cross-check with downstream traces/spans and network metrics.

### 8.2. File I/O

Events such as `jdk.FileRead` or `jdk.FileWrite` (if provided by the runtime) help detect slow filesystem operations. Inspect duration, recorded path/descriptor metadata, and associated threads/stacks.

Avoid logging or sharing paths containing sensitive information unnecessarily.

### 8.3. Database Calls

JFR does not inherently understand every JDBC query as a business operation. You may see socket I/O, thread parks, or CPU inside the driver, yet measuring query duration and SQL semantics requires JDBC instrumentation, tracing, or application metrics.

A request slowed by a database may appear in JFR as socket reads or parks; traces are needed to confirm the downstream span.

### 8.4. Comparing Spans with Runtime Events

Examples:

| Observation | Interpretation to Verify |
|---|---|
| DB span 700 ms, JFR socket read 680 ms on the same request thread | Evidence that I/O wait dominates the DB span |
| DB span 700 ms, zero socket events | Events may be disabled/thresholded; driver may use another path |
| Socket read 20 ms, DB span 700 ms | Most time may sit in queues, driver, server, or multiple calls |
| Multiple requests slow against one downstream | Check the dependency and network before tuning GC |

## 9. Allocation and Runtime Activity

### 9.1. Allocation Bursts

Rising allocation rates can drive up GC frequency and heap pressure. JFR allocation samples help locate classes/stacks contributing heavy allocations.

If an allocation burst precedes GC pauses and a p99 spike, there may be a chain of events:

1. Request burst allocates many objects.
2. Heap occupancy climbs rapidly.
3. GC cycles/pauses occur.
4. In-flight requests are impacted.

This is a hypothesis requiring confirmation via GC logs, allocation samples, and heap metrics.

### 9.2. Allocation Samples Are Not Object Counts

Events such as `jdk.ObjectAllocationSample` are statistical samples. `weight` can estimate allocation bytes per event semantics. Never treat sample counts as exact object counts or exact invocation counts.

### 9.3. Class Loading and Compilation

Class loading, JIT compilation, or deoptimization can relate to startup, warm-up, or post-deployment performance shifts. If a latency spike happens right after a rollout, check class loading/compilation events if supported by JDK/settings.

Do not conclude compilation caused a spike merely because compilation events occurred in the same minute. Check threads, durations, CPU, code paths, and request timing.

### 9.4. Safepoints and Runtime Housekeeping

Other JVM activities can cause pauses or CPU work. Use runtime-specific events/logs and identify the VM operation rather than blaming all spikes on GC.

## 10. Linking Specific Requests to JFR

### 10.1. Trace IDs Are a Useful Join Key

Default JFR events usually do not carry request trace IDs. Thread IDs/names help in some cases, though thread pools reuse threads across requests, and virtual threads complicate the mapping between requests and carriers.

When exact linking is required, include a safe correlation ID in a custom event or use corresponding tracing instrumentation.

### 10.2. Custom JFR Event for Operation Duration

Example custom event:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.RequestOperation")
@Label("Request operation")
@Category({"Application", "Request"})
public final class RequestOperationEvent extends Event {
    @Label("Operation")
    public String operation;

    @Label("Trace")
    public String traceId;

    @Label("Outcome")
    public String outcome;
}
~~~

### 10.3. Recording Events Around an Operation

~~~java
void handle(String traceId, Request request) {
    RequestOperationEvent event = new RequestOperationEvent();
    boolean enabled = event.isEnabled();

    if (enabled) {
        event.operation = "checkout";
        event.traceId = traceId;
        event.begin();
    }

    try {
        process(request);
        if (enabled) {
            event.outcome = "success";
        }
    } catch (RuntimeException failure) {
        if (enabled) {
            event.outcome = "error";
        }
        throw failure;
    } finally {
        if (enabled) {
            event.end();
            if (event.shouldCommit()) {
                event.commit();
            }
        }
    }
}
~~~

Event duration reports how long the operation wrapper ran in the application. It does not automatically split time into CPU, queue, lock, and downstream; other events or child spans are needed to explain the breakdown.

### 10.4. Limits on Correlation IDs

Trace IDs can be high-cardinality fields and may link to sensitive data. Before recording:

- Confirm data policy.
- Avoid recording tokens or user payloads.
- Consider recording only a sampled subset of requests.
- Bound event volume.
- Do not record IDs if reverse lookup is unnecessary.
- Protect JFR files as sensitive operational data.

### 10.5. Virtual Threads and Thread Identity

In applications using virtual threads, a request can run on a virtual thread mounted and unmounted across carrier threads. Joining solely on carrier thread name can mismatch requests.

Use trace IDs, operation IDs, or context instrumentation to correlate requests. Verify whether your JFR events and JDK version provide appropriate virtual-thread identity/fields.

## 11. Step-by-Step Correlation Workflow

### Step 1 — Identify the Spike via Application Metrics

Record endpoint, timestamp, p95/p99, request count, error rate, concurrency, and queue depth. Select a pre-spike baseline window and a spike window.

### Step 2 — Pick Representative Requests via Traces

Find the slowest traces or a group of abnormally slow traces. Identify the dominant span: application, queue, lock, database, downstream HTTP, or serialization.

### Step 3 — Verify JFR Coverage

Confirm the recording covers the entire spike window, required events were enabled, and thresholds did not filter out key signals. Record JDK/vendor/version and recording settings.

### Step 4 — Align All Sources onto One Timeline

Use JFR timestamps and wall-clock logs in the same timezone; use monotonic durations inside the application. Check clock skew across hosts. Mark request start/end and runtime event start/end.

### Step 5 — Check JVM-Wide Events

Inspect GC pauses, safepoints, CPU load, compilation, and process-wide events. Determine whether an event affected many threads concurrently.

### Step 6 — Check Per-Thread/Per-Operation Events

Filter thread parks, monitor contention, socket/file I/O, and custom operation events. Join on trace IDs if available; otherwise, correlate via thread/stack/time overlap cautiously.

### Step 7 — Measure Overlap and Explanatory Share

Estimate how much time the event overlapped the request. Compare against added latency over baseline. Never sum overlapping events or events on threads off the critical path.

### Step 8 — Test Competing Hypotheses

For example, if a GC pause coincides with the spike yet CPU throttling also rose, determine which factor dominates. If socket reads stretched, check downstream traces and networks.

### Step 9 — Verify Repeatability

A cause is much more compelling when the pattern repeats across multiple spikes, multiple impacted requests, and non-spike intervals lack the same event.

### Step 10 — Document Conclusions and Limitations

State events, timestamps, durations, related requests/traces, before/after metrics, settings, and error margins. Separate direct evidence, hypotheses, and missing data.

## 12. Scenario Analysis Examples

### 12.1. Spike Coinciding with a GC Pause

Observations:

- p99 climbs from 100 ms to 420 ms in a 3-second window.
- GC log shows a 280 ms pause.
- Many in-flight requests overlap the pause.
- Heap occupancy was high before the collection.
- After the pause, request latency returns near baseline.

Interpretation:

- Strong evidence that the pause contributed significantly to the spike.
- Inspect collection cause, allocation rate, live set, heap headroom, and TTSP.
- If TTSP is large, optimizing GC work alone may be insufficient.

### 12.2. Spike Caused by Lock Contention

Observations:

- No long GC pauses.
- A group of requests hitting the same endpoint shows high p99.
- JFR shows large monitor contention durations.
- Thread dumps show many workers waiting on the same monitor.
- The lock-holding thread's stack sits inside cache refresh logic.

Interpretation:

- Lock serialization is a strong hypothesis.
- Confirm the lock owner and critical section duration.
- Consider narrowing lock scope or changing concurrency design.
- Do not switch collectors without GC-related evidence.

### 12.3. Spike Caused by Downstream I/O

Observations:

- Traces show a downstream span taking 85% of request latency.
- JFR shows long socket read durations on corresponding threads/operations.
- Process CPU is not saturated.
- Many requests hitting the same downstream are affected.

Interpretation:

- I/O/dependency is the primary investigation lead.
- Check the remote service, network, timeouts, retries, and connection pool.
- Do not blame the JVM merely because socket events appear in the recording.

### 12.4. Spike Caused by CPU Saturation

Observations:

- Container CPU sits near quota and throttling increases.
- No long GC pauses.
- Execution samples concentrate in specific code paths.
- Many requests see rising latency, and queue depth grows.
- Threads are runnable yet starved of CPU.

Interpretation:

- CPU saturation or CPU-intensive code paths may be the cause.
- Identify CPU-consuming stacks, concurrency, and quota.
- Compare application CPU with concurrent GC CPU.
- Sampling only estimates CPU distribution, not invocation counts.

### 12.5. Spike with No Matching Runtime Events

If application p99 spikes yet JFR shows no obvious GC, lock, I/O, or CPU events:

- Verify the recording covers the spike.
- Check event settings and thresholds.
- Check clock alignment.
- Check queueing at the gateway/load balancer.
- Check network, DNS, TLS, remote services, and host scheduling.
- Check whether latency is measured at a layer distinct from the JVM process.

Absence of events does not mean absence of cause; telemetry may simply not have captured the relevant layer.

## 13. Correlation Is Not Causation

### 13.1. Temporal Proximity Is Not Enough

A GC event happening in the same minute as a latency spike may be coincidence. If the pause did not overlap requests or its duration is too small to explain the spike, look elsewhere.

### 13.2. Evidence on the Critical Path Is Required

An event can directly delay a request only if it lies on the execution path or impacts a resource the request needs. For example, an I/O event on an unrelated thread does not explain a slow request.

### 13.3. Global vs. Local Effects

- STW pauses can affect many requests concurrently.
- Lock contention typically affects threads competing for that lock.
- Downstream latency typically affects requests calling that dependency.
- CPU saturation can affect the process/container broadly.
- An allocation hotspot can indirectly raise GC pressure later on.

Impact-scope patterns help evaluate hypotheses.

### 13.4. Control Comparisons

Compare:

- Affected vs. unaffected requests.
- Spike vs. baseline windows.
- Endpoints calling the dependency vs. endpoints not calling it.
- Instances of the same service on different hosts.
- Different spike occurrences.

If an event occurs in every interval while latency spikes in only one, that event may not be a sufficient cause.

### 13.5. Avoid Summing Overlapping Durations

A request can wait on a downstream call while another thread holds a lock; event durations can overlap. Summing every duration double-counts time.

Use critical-path/span hierarchies or per-thread timelines to determine the truly sequential time inside a request.

## 14. Data Limitations and Recording Quality

### 14.1. Sampling

Execution samples and allocation samples are statistical data. Sample counts are not method call counts or created object counts. Short recordings can miss bursts.

### 14.2. Thresholds

Duration events may be recorded only when duration exceeds a threshold. With a 10 ms threshold, 2 ms operations do not appear. Event counts are not total operation counts.

### 14.3. Disabled Events

If an event is not enabled in settings, JFR cannot supply that event for the recording window. Never infer that the activity did not happen.

### 14.4. Data Loss and Buffer Pressure

Check warnings/data loss, recording gaps, file integrity, and event rates. If loss occurred, counts and timelines may be incomplete.

### 14.5. Recording Start/End

If a recording started after the spike or stopped before recovery, the full incident cannot be analyzed. Record actual start/end and duration.

### 14.6. Overhead

Overly detailed settings can introduce extra CPU/disk overhead, altering the very system under measurement. Document recording settings and assess before/after overhead.

## 15. Optimizing Instrumentation and Observability

### 15.1. Use Histograms for Latency Distribution

Metrics histograms support windowed p95/p99 and preserve service-wide trends. Pick buckets matching SLAs, avoiding overly coarse buckets that quantize the tail too roughly.

### 15.2. Use Traces for Specific Requests

Traces/spans reveal a single request's critical path. Maintain a trace sampling policy sufficient to capture slow requests; tail-based sampling helps if supported by infrastructure.

### 15.3. Use JFR for Runtime Context

JFR adds JVM events and stack/runtime context. Do not use it to replace metrics or traces. Enable targeted events per hypothesis to minimize overhead and simplify analysis.

### 15.4. Custom Events at Stable Boundaries

Place custom events at meaningful operation boundaries: request handling, transactions, batch jobs, or downstream calls. Define clear begin/end, outcome, duration, and correlation keys.

Do not emit heavy events for every helper method without a goal. High event volume and high-cardinality fields can bloat recordings.

### 15.5. Keep Context Sufficient Yet Minimal

Useful fields:

- Operation name/route template.
- Outcome/status class.
- Duration.
- Policy-permitted trace/correlation ID.
- Instance/region or workload class.
- A few dimensions with controlled cardinality.

Avoid recording request bodies, credentials, user data, or sensitive SQL.

## 16. Correlation Report Template

A good report should include:

| Section | Content |
|---|---|
| Incident window | Start/end and timezone |
| Application impact | Endpoint, p95/p99, request count, error rate |
| Trace evidence | Representative traces/spans and critical path |
| JFR recording | JDK, settings, start/end, event coverage |
| Runtime event | Event type, timestamp, duration, thread/stack |
| Overlap | Interval where event overlapped requests |
| System context | CPU, throttling, RSS, memory, network |
| Hypothesis | Primary cause and competing hypotheses |
| Confidence | Evidence strength and limitations |
| Next action | Changes/measurements to perform |

Example conclusion:

"During 10:02:14–10:02:17 UTC, checkout endpoint p99 rose from 110 ms to 390 ms. JFR and GC logs recorded a 240 ms STW pause overlapping multiple in-flight requests. Traces of slow requests show the application span stretched during the same interval; downstream spans did not rise correspondingly. Evidence indicates the GC pause contributed substantially to the spike. Next step: inspect allocation bursts and heap headroom to determine the collection trigger."

This report describes evidence and next investigative steps; it does not claim the pause explains all latency before per-request overlap is measured.

## 17. Checklist for Investigating a Latency Spike with JFR

- [ ] Identified which endpoint/operation and latency metric rose.
- [ ] Documented request boundaries, timezone, and incident window.
- [ ] Obtained histograms/traces identifying which requests were affected.
- [ ] JFR recording covers before, during, and after the spike.
- [ ] Verified JDK version, settings, and event coverage.
- [ ] Checked GC pauses and GC logs.
- [ ] Checked safepoints/TTSP if pause symptoms appear.
- [ ] Checked CPU load, throttling, and execution samples.
- [ ] Checked monitor contention and thread parks.
- [ ] Checked socket/file I/O and downstream spans.
- [ ] Checked allocation samples if heap pressure rose.
- [ ] Verified event thresholds, sampling periods, and data loss.
- [ ] Linked requests via trace IDs or safe context where possible.
- [ ] Measured overlap rather than just comparing nearby timestamps.
- [ ] Avoided summing overlapping event durations.
- [ ] Checked competing hypotheses and control request groups.
- [ ] Stated evidence, confidence level, and conclusion limitations.
- [ ] Protected JFR/traces/logs per data policy.

## 18. Mistakes to Avoid

1. **Assuming an event near the spike is the cause.** Overlap and evidence on the critical path are required.
2. **Assuming a GC pause explains the entire request latency increase.** Requests may also experience queueing, I/O, or downstream waits.
3. **Assuming p99 at one scrape timestamp represents a single specific request.** A quantile is a statistic over a windowed sample set.
4. **Assuming CPU time equals wall-clock latency.** Requests can spend most of their time waiting.
5. **Assuming execution sample count is invocation count.** Sampling only estimates CPU activity distribution.
6. **Assuming missing JFR events mean zero activity.** Events may be disabled, thresholded, or missing coverage.
7. **Assuming duration event counts equal total operations.** Thresholds/throttling can filter out short events.
8. **Assuming `ThreadPark` is always abnormal.** Parking can be normal waiting behavior.
9. **Assuming long socket reads prove the remote service is slow.** Network, scheduling, and client behavior also play a role.
10. **Assuming every safepoint is GC.** Other VM operations can also stop threads.
11. **Assuming time-at-safepoint and TTSP are identical.** Both portions must be distinguished when diagnosing pauses.
12. **Assuming thread names suffice to link requests with JFR.** Thread pool reuse and virtual threads make this link unstable.
13. **Assuming trace IDs can be recorded without limits.** High cardinality and privacy must be controlled.
14. **Assuming summing event durations yields request latency.** Events can overlap or lie off the critical path.
15. **Assuming a heap dump is needed for every latency spike.** Use it only when the question involves object retention.
16. **Assuming a short recording is representative.** It can miss bursts or periodic workloads.
17. **Assuming JFR overhead is always negligible.** Event volume/settings can impact the system.
18. **Assuming clocks across all hosts are perfectly synchronized.** Clock skew can invert event ordering.
19. **Assuming JFR includes application trace IDs by default.** Instrumentation or custom events are required for direct linking.
20. **Assuming a single correlation justifies production config changes.** Look for recurring patterns and run control checks.

## Conclusion

Correlating latency spikes with runtime events requires three complementary data sources: application metrics pinpoint spike timing and magnitude, traces/spans identify requests and critical paths, and JFR provides the internal JVM activity timeline. GC pauses, safepoints, CPU samples, lock contention, thread parks, I/O, and allocations can each explain part of a delay, yet each event has its own semantics and limits.

Synchronize time, verify recording coverage/settings, place request intervals alongside runtime event intervals, and measure overlap. Check whether the event lies on the critical path, whether affected request scope aligns, and whether patterns repeat. For request-level correlation, use controlled trace IDs or custom JFR events; for service-wide numbers, use histograms and counters.

A reliable conclusion cites specific events, timestamps, durations, linked requests/spans, corroborating metrics, and data limitations. Clearly separating direct evidence from hypotheses prevents mistuning collectors or CPU when the real bottleneck sits in locks, I/O, queueing, or infrastructure outside the JVM.