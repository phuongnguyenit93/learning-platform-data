# Correlating Profiling Results with Load and Latency Targets

A CPU profile reveals which code paths consumed processing time during a capture window. By itself, it does not tell you whether the service meets real-world load or SLO targets. A method can account for a large share of CPU samples yet run only on a rarely called endpoint; conversely, a tiny per-request operation can become a major cost at high traffic. Similarly, p99 latency can degrade even when no method looks hot in a CPU profile, because requests are waiting on queues, locks, databases, networks, or the scheduler.

Therefore, CPU diagnostics must place profiling within the context of arrival rate, throughput, workload mix, concurrency, latency, and runtime limits. This lesson covers how to read profiles, normalize cost per unit of work, tie findings to latency targets, and decide next diagnostic steps.

Within **RUNTIME_RESOURCE_MANAGEMENT**, the objective is identifying where CPU goes, which load drives that cost, whether the cost causes latency violations, and which changes can improve service performance within JVM and container limits.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish CPU time, wall-clock time, latency, and throughput.
- Understand how CPU, wall-clock, allocation, and lock profiles capture different costs.
- Read flame graphs and distinguish self time from total/inclusive time.
- Correlate profiles with arrival rate, throughput, workload mix, and concurrency.
- Normalize CPU cost per request or business unit of work.
- Connect profiling data to p50, p95, p99, and latency SLOs.
- Diagnose scenarios with high CPU, high latency, or both rising together.
- Account for CPU quota, throttling, GC, thread scheduling, and contention at JVM/container level.
- Design comparable before/after measurements and draw evidence-based conclusions.

## 1. Time Metrics to Distinguish

Timing metrics often sit side by side while describing different phenomena. Confusing them leads engineering teams to optimize the wrong component.

| Quantity | Meaning | Question answered |
|---|---|---|
| CPU time | Time CPU actually executed instructions for the thread or process | How much compute capacity did the code consume? |
| Wall-clock time | Elapsed real time from start to end of an activity | How long did the operation take by a real clock? |
| Request latency | Time from request ingress boundary to response completion per measurement definition | How long did the caller wait? |
| Throughput | Units of work completed per unit of time | How much work is the service finishing? |
| Queue wait | Time work waits before starting execution | Where was work delayed before running? |
| CPU utilization | Fraction of CPU capacity used over a measurement interval | Is CPU busy or nearing saturation? |

For example, a request taking 400 ms wall-clock may use only 12 ms of CPU, spending the rest waiting on a connection pool, database, network, lock, or queue. Adding CPU cores will help little if waiting dominates.

Conversely, a request using 250 ms of CPU out of 280 ms wall-clock spends most of its time on CPU. When many such requests run concurrently, CPU saturates and latency climbs due to execution contention.

### 1.1. CPU Profiles vs. Wall-Clock Profiles

**CPU profiles** sample stacks actively executing on CPU, identifying hot methods, loops, algorithms, data conversions, and costly call chains.

**Wall-clock profiles** sample thread states over real elapsed time—including running, waiting, or blocked threads depending on the tool—uncovering off-CPU stalls such as monitors, I/O, sleep, or parking.

These two modes complement each other:

- CPU profile hot in a compute method: examine algorithms, invocation counts, allocations, and reuse opportunities.
- Flat CPU profile while wall-clock profile clusters in socket reads or database calls: examine I/O and external dependencies.
- Wall-clock profile showing many blocked/parked threads: examine locks, pools, queues, and concurrency limits.

Never take a CPU profile sample percentage as proof that requests spend the same percentage of wall-clock time in that method. CPU samples reflect only time spent running on CPU.

### 1.2. Allocation and Lock Profiles

Some profilers also sample allocations or lock events:

- **Allocation profiles** identify code allocating excessive objects or bytes; heavy allocation can trigger frequent GC and indirectly inflate latency.
- **Lock/contention profiles** identify which monitors or locks stall threads.
- **Thread state profiles** show whether threads are runnable, blocked, waiting, or timed waiting.

A single issue can trigger a chain reaction: code allocates heavily, GC runs more often, threads pause during GC phases, and p99 climbs. Application CPU profiles looking solely at Java execution stacks may understate GC cost; always cross-check GC events and heap metrics.

## 2. Reading CPU Profiles and Flame Graphs

Profilers gather stack samples over an interval and aggregate counts by method or call stack. A profile is actionable only when you know where it was captured, over what window, with which event type, and under what workload.

### 2.1. Self Time vs. Total Time

- **Self time:** time or samples attributed directly to the method itself, excluding child calls.
- **Total/inclusive time:** time or samples within the method plus all descendant calls underneath it.

For instance, buildResponse() shows 45% total time but 3% self time because it calls a serializer, formatter, and compressor. Optimizing the body of buildResponse() yields minimal gain; expand the call tree to find which child branch burns the CPU.

Conversely, if parseHeader() has 25% self time, the method itself does heavy work—look for string manipulation, redundant parsing, or suboptimal data structures.

### 2.2. Interpreting Flame Graphs

In standard flame graphs:

- The horizontal axis represents accumulated samples or CPU weight across stacks; wider frames represent more samples.
- The vertical axis represents stack depth; upper frames represent deeper callees.
- A wide frame does not mean a single invocation was slow; it may simply be called very frequently.
- Left-to-right ordering does not represent chronological request execution.

Scan wide frames to find CPU-heavy branches, then trace child frames to separate caller overhead from callee work. Never jump to conclusions from a single wide box or top method name alone.

### 2.3. CPU Samples Are Not Absolute Measurements

Sampling profiles carry variance from sampling interval, capture length, thread states, symbol resolution, JIT effects, and tool overhead. A 30% share in a profile reflects the sampled event distribution—not automatically 30% of process wall-clock time.

To estimate core consumption, pair profile percentages with CPU time or core usage over the exact same scope and window. If a branch represents ~30% of CPU samples while the process averages 2 cores, that branch corresponds roughly to 0.6 cores assuming representative sampling. Treat this as a directional estimate, not exact per-request accounting.

### 2.4. Tying Profiles to Specific Workloads

A process-wide profile can mask sharp differences across endpoints or tenants. An endpoint representing 2% of traffic yet burning extreme CPU per request might look small in an aggregate profile.

When needed:

- Capture profiles during controlled windows running a single target workload in test environments.
- Use tracing or workload tags to identify which request types trigger specific call paths.
- Compare profiles across distinct workload categories.
- Measure per-unit CPU time per category rather than relying solely on service-wide profile percentages.

Avoid placing request IDs, user IDs, or other high-cardinality values into metric labels; stick to normalized endpoint names, business groups, or workload classes.

## 3. Placing Profiles in the Same Load Window

Profiling is meaningful only alongside the load that produced it. The measurement window must record arrival rate, throughput, concurrency, workload mix, payload sizes, and environmental events.

### 3.1. Arrival Rate and Throughput

**Arrival rate** is incoming work per unit time. **Throughput** is completed work per unit time. At steady state, both align unless requests are rejected or backlogged.

When arrival rate exceeds throughput for a sustained period, queues grow. User-perceived latency can surge even if the CPU profile barely changes, because requests wait longer before execution starts.

Record within the same window:

- Incoming requests/messages.
- Accepted, completed, errored, and rejected work.
- Successful throughput by category.
- Queue depth and oldest queued task age.
- Retries and execution attempts per logical unit of work.

Never use arrival rate as the denominator for CPU/work when many requests are rejected or unfinished. Align boundaries and explicitly state whether the denominator is logical requests, execution attempts, or completed operations.

### 3.2. Workload Mix and Payload Size

Two runs at 500 req/s can consume vastly different CPU if endpoint proportions or payloads differ—500 cache lookups are not equivalent to 500 report exports.

Record category mix, payload sizes, record counts, cache hit/miss ratios, and business branches. If a profile shows JSON serialization taking 20% CPU, check whether payloads in that window were larger than baseline.

### 3.3. Concurrency and Little's Law

Little's Law relates average in-flight work, completion rate, and average residence time:

**L = λ × W**

Where L is average concurrent work inside the measured boundary, λ is average throughput across that boundary, and W is average time spent inside it.

For example, if a service completes 200 req/s with an average residence time of 150 ms:

200 × 0.150 = **30 average in-flight requests**.

If latency climbs to 300 ms at the same 200 req/s throughput, average in-flight requests double to roughly 60—increasing concurrency, buffers, connection leases, and queued tasks. This formula applies to averages under steady state with consistent boundaries.

### 3.4. Open-Loop vs. Closed-Loop Load

In an open-loop workload, arrival rate is driven independently of server response time, making it suitable for testing whether a service sustains a target arrival rate.

In a closed-loop workload, each client waits for the previous response before sending the next request. When the server slows down, arrival rate drops automatically—potentially masking overload.

When validating SLOs at a committed arrival rate, ensure the load generator maintains that rate and captures delayed or rejected requests. Watch for coordinated omission: if a generator waits on slow responses before issuing new ones, histograms omit the queuing wait real users would suffer.

## 4. Correlating CPU with Latency Targets

Latency SLOs are typically expressed in percentiles such as p95 or p99 over a defined window and request scope. Analyze CPU profiles alongside these percentiles.

### 4.1. Why p50, p95, and p99 Are All Needed

- **p50** reflects the median request experience.
- **p95** captures the slowest 5% threshold.
- **p99** exposes tail behavior where queues, GC, locks, or external dependencies disproportionately strike.

Mean latency can look stable while a tail subset degrades severely. Aggregate CPU profiles can similarly dilute rare slow requests because they generate few samples overall.

Track latency per endpoint or business group using properly mergeable histograms and sample counts. Never average p95 values across instances to produce a service-wide p95; aggregate compatible histograms or raw data instead.

### 4.2. Defining Latency Boundaries

Before comparing numbers, confirm exact measurement boundaries:

- From gateway receipt to response transmission?
- From application handler entry to response return?
- Does it include queue wait?
- Does it include retries or external dependency calls?
- For messaging, is it measured from publish time, consumer receipt, or processing completion?

If an SLO is measured at the gateway while profiling covers only a service-internal method, boundaries mismatch. Use tracing or stage timestamps to separate queue wait, application processing, and external waits.

### 4.3. Correlating CPU Time with Latency

Comparing per-unit CPU time against latency for the same group yields clear diagnostic signals:

- CPU/work up, latency up: code became more CPU-expensive or CPU is saturating.
- CPU/work steady, latency up: investigate queueing, contention, throttling, GC, or external dependencies.
- CPU/work down, latency up: batching may have added wait delay, or locks/pools are held longer.
- CPU/work up, latency steady: spare headroom or concurrency masks the cost; evaluate capacity.
- CPU/work down, latency down, steady throughput: solid improvement if guardrails also pass.

These patterns guide investigation rather than proving causation outright. Always cross-check timestamps, workload mix, and runtime telemetry.

## 5. Normalizing Profiles into Cost per Unit of Work

Sample percentages show relative profile share; cost per unit shows actual CPU consumption per operation, bridging profiling to workload impact.

### 5.1. Computing CPU Time per Request

If total CPU time in a window is C CPU-seconds and N requests completed in the same scope:

**CPU time/request = C / N**

For example, if a service consumes 720 CPU-seconds completing 120,000 requests:

720 / 120,000 = **0.006 seconds**, or **6 ms CPU/request**.

At 200 req/s and 6 ms CPU/request, average CPU demand is roughly:

200 × 0.006 = **1.2 CPU cores**.

This service-level estimate holds when the window is steady-state and CPU time aligns in scope with completed requests. In-flight requests crossing window edges skew the ratio; use sufficiently long windows, repeat runs, or per-group tracing/profiling for finer attribution. Process CPU time also includes GC, JIT, and background work, so do not attribute 100% solely to business handlers; capacity planning must budget for runtime overhead, background jobs, sidecars, and headroom.

### 5.2. Breaking Down Cost by Category

If a service handles multiple request classes with throughput λᵢ and per-unit cost cᵢ CPU-seconds:

**Average CPU cores ≈ Σ(λᵢ × cᵢ)**

Example:

| Group | Throughput | CPU/request | CPU demand |
|---|---:|---:|---:|
| Lookup | 150/sec | 3 ms | 0.45 cores |
| Write | 40/sec | 12 ms | 0.48 cores |
| Export report | 2/sec | 180 ms | 0.36 cores |
| **Total** | | | **1.29 cores** |

These numbers are illustrative. If report exports double in share, CPU demand rises by ~0.36 cores even though total req/s barely changes—underscoring why profiles must always be paired with workload mix.

### 5.3. Normalizing Profile Sample Counts

When a tool reports only sample counts, record:

- Event type and sampling interval.
- Capture duration.
- Profiled threads and process scope.
- Requests or work units completed in the exact window.
- CPU time or core usage over that window.

You can compare stack sample percentages across two runs if profiler settings and load match. To compare per-request cost, pair sample counts or CPU time with completed work counts. Never compare profiles with different durations, sampling intervals, or thread filters without normalizing.

### 5.4. Unit Cost vs. Total Cost

An optimization can reduce CPU/request while total service CPU still grows if throughput rises faster. Conversely, total CPU can drop simply because traffic fell.

Always report all of:

- Total CPU time or core usage in the window.
- CPU time per completed work unit.
- Throughput and workload mix.
- Latency percentiles and error rates.

This separates genuine efficiency gains from simple traffic fluctuations.

## 6. Recognizing Symptom Patterns

Combining CPU, profiles, latency, and queue telemetry narrows root causes quickly.

| Symptom | Signals to check | Investigation path |
|---|---|---|
| High CPU, high latency | CPU cores near quota, hot profile stacks, rising runnable threads | Hot methods, algorithms, allocations, CPU throttling |
| High CPU, latency meets SLO | High throughput, shrinking headroom | Capacity planning, burst headroom, background costs, scaling limits |
| Low CPU, high latency | Many waiting threads, growing queue or pool wait | DB/network, locks, queues, connection limits |
| Low CPU, low throughput | Low arrival rate or idle workers | Load generator, queue dispatch, thread starvation, concurrency caps |
| p99 rising, p50 steady | Tail latency, GC pauses, or a slow request subset | Slow-request traces, locks, retries, large payloads, external dependencies |
| CPU/work rising, profile stacks shifted | A new branch dominates samples | Code regression, workload mix shift, cache misses, input changes |
| CPU/work steady, total CPU rising | Higher throughput or more retries | Traffic growth, retry amplification, background jobs |
| Flat CPU profile yet high wall time | No dominant CPU stack, many blocked threads | Wall-clock profile, locks, I/O, and pools |

### 6.1. High CPU and High Latency

Inspect CPU time/work, top self-time and total-time frames, runnable thread counts, and CPU throttling. If one algorithm dominates and per-request cost rises, examine call counts, complexity, inputs, and allocations. If CPU time/work stays flat yet latency climbs with concurrency, CPU is likely saturated and requests are queuing for scheduler time.

### 6.2. Low CPU with High Latency

Avoid blindly optimizing hot CPU methods here. Break down request latency into:

- Queue wait time.
- Connection pool wait time.
- Lock or semaphore wait time.
- Database, network, file, or remote API I/O time.
- GC or safepoint pauses.
- Scheduler delays on runnable threads.

Wall-clock profiles and distributed tracing are typically far more diagnostic than CPU profiles in this case.

### 6.3. Degrading p99 While Average Profile Barely Changes

Aggregate profiles are dominated by common fast requests and hide rare slow outliers. Capture traces for p99 samples, segment by endpoint, payload, tenant, or cache state, and compare slow requests against normal ones.

Never tag metrics with unique request IDs to hunt down slow requests; use trace sampling or bounded trace queries while keeping metric cardinality low.

## 7. Checking JVM and Container Factors Before Concluding

CPU visible to the application may be capped by container limits or shared with other processes. The JVM also carries runtime costs that do not look like ordinary business methods.

### 7.1. CPU Quota and Throttling

Inside a container, CPU limits cap CPU time allowed per quota period. When the process exhausts its quota, threads are throttled even when the host has idle cores.

Compare:

- Container and node CPU usage.
- CPU requests/limits or effective quota.
- CPU throttling duration and throttled periods.
- CPU count visible to the JVM.
- Runnable threads and latency within the same window.

If throttling climbs alongside p99, quota exhaustion or burst limits may be the cause. CPU profiles still show which code burned CPU, yet they do not show time lost while throttled.

### 7.2. Garbage Collection and Allocation

When profiles highlight serializers, mappers, or builders allocating heavily, cross-check allocation rate, GC frequency, pause durations, and post-GC heap. Cutting allocations often improves latency indirectly by relieving GC pressure.

Do not blame GC solely because CPU and latency rose together. Confirm via GC logs or JFR events, pause distributions, and timestamp alignment with slow requests.

### 7.3. Thread Scheduling and Contention

High thread counts do not mean CPU is doing useful work. Many runnable threads compete for CPU; many blocked threads wait on locks or resources. Point-in-time thread dumps show instantaneous state, while time-series profiles reveal trends.

Correlate thread count, runnable/blocked/waiting counts, lock contention, queue depth, and executor wait times. If requests pile up on one lock, adding threads worsens contention.

### 7.4. Native and OS Overhead

CPU may be spent in native code, TLS, compression, cryptography, kernel I/O, or third-party libraries. Without symbol resolution, profilers may show opaque native frames or unknown regions.

Do not attribute unresolved native time blindly to JVM or business code. Use appropriate OS, JDK, and profiler tools, verifying symbols, native libraries, and capture flags.

## 8. Capturing Comparable Profiles

Trustworthy profiles require documented capture conditions representative of real load.

### 8.1. Preparation

Before capturing:

1. Lock down application version, JDK, JVM flags, and container settings.
2. Record CPU requests/limits, replica count, vCPU count, and memory limits.
3. Define the workload and category mix.
4. Record arrival rate, concurrency, payload characteristics, and dataset.
5. Define latency SLOs and operational guardrails.
6. Verify metrics, tracing, and clock alignment across data sources.
7. Choose a capture duration long enough for statistical stability without excessive overhead.

### 8.2. Warm-Up and Steady-State Windows

The JVM performs JIT compilation, class loading, cache warming, and pool initialization. Profiling too early captures startup cost rather than steady-state serving behavior.

For steady-state performance, warm up the JVM first and confirm throughput, latency, and CPU/work have stabilized before capturing. For startup analysis, run a dedicated startup test keeping the cold phase distinct.

### 8.3. Tooling and JFR Example

Java Flight Recorder (JFR) captures runtime events with overhead typically suitable for production diagnostics when settings and duration are bounded. Example commands for a time-boxed profile:

~~~shell
jcmd PID JFR.start name=cpu-check settings=profile duration=120s filename=cpu-check.jfr
jfr summary cpu-check.jfr
jfr print --events jdk.ExecutionSample,jdk.CPULoad,jdk.ThreadCPULoad cpu-check.jfr
~~~

PID is the target JVM process ID. Use JDK tools compatible with the running process and check `jcmd` help for `JFR.start` or `jfr help print`, as flags and event names vary across JDK releases. Open JFR files in a JFR analysis tool to inspect call trees, threads, GC, and related events.

Profilers like async-profiler offer CPU, wall-clock, allocation, or lock profiles depending on version and setup. Pick the event matching your hypothesis: CPU events alone cannot explain waiting time, so wall-clock or lock events are often essential when latency is high despite low CPU.

### 8.4. Controlling Overhead and Data Exposure

Profiling introduces overhead, particularly with long captures, high sampling rates, or verbose event sets. Start with moderate settings, bound durations, monitor impact, and follow operational policies.

Profiles and traces may contain class names, SQL statements, URLs, or sensitive strings depending on tooling. Store and share artifacts under organizational access controls, and never place payloads or identifiers into metric labels.

## 9. Workflow for Correlating Profiles with Latency SLOs

Follow this sequence during a CPU incident or optimization pass:

**1. Define the symptom.** Specify endpoints/workloads, time window, p50/p95/p99, throughput, errors, and SLO breach severity.

**2. Characterize load in the window.** Record arrival rate, completed throughput, workload mix, payloads, concurrency, retries, and queue depth.

**3. Verify runtime limits.** Check CPU quota, throttling, replicas, GC, thread counts, and node/container health.

**4. Capture the right profile type.** Use CPU profiles for suspected compute; wall-clock for suspected waits; allocation for heavy object creation; lock profiles for suspected contention.

**5. Read the call tree.** Inspect self time and total time, hot branches, invocation frequencies, and workload associations—never stop at a single high-percentage method.

**6. Normalize cost.** Compute CPU time per completed unit, break down by category, and compare against traffic mix; check whether total CPU rose due to throughput or retries.

**7. Break down latency.** Use traces or stage timestamps to separate queue wait, CPU execution, external wait, lock/pool wait, and runtime pauses.

**8. Form a concrete hypothesis.** For example: the serializer allocates excessively per large response; a lock serializes updates; CPU throttling stretches runnable delays.

**9. Test one controlled change.** Alter one primary factor at a time under matching workload and environment, then re-capture the same profile type.

**10. Evaluate against criteria.** Verify CPU/work, throughput, p95/p99, errors, memory, GC, pools, and queues. Accept only if target improvements hold and all guardrails remain satisfied.

## 10. Example: Profile Changes Yet SLO Does Not

Suppose an API has a p95 SLO below 200 ms at 300 req/s. A baseline profile shows:

| Metric | Baseline |
|---|---:|
| Completed throughput | 300 req/s |
| CPU time/request | 5 ms |
| Estimated CPU demand | 1.5 cores |
| p50 latency | 45 ms |
| p95 latency | 150 ms |
| p99 latency | 280 ms |
| Error rate | 0.05% |

The CPU profile shows the serializer takes 28% of CPU samples, mostly self time in object conversion and field writing. Yet p99 request traces reveal slow database queries, and a wall-clock profile shows stacks waiting in socket reads.

Accurate diagnosis separates two distinct issues:

- The serializer is a candidate for lowering CPU per request.
- Database waits drive the tail latency.

Optimizing serialization reduces CPU yet may not fix p99 if tail requests wait mostly on the DB. Measure DB duration, pool wait, and query counts on slow requests separately.

Suppose after optimizing the serializer:

| Metric | Before | After |
|---|---:|---:|
| Throughput | 300 req/s | 300 req/s |
| CPU time/request | 5 ms | 4 ms |
| CPU demand | 1.5 cores | 1.2 cores |
| p50 latency | 45 ms | 42 ms |
| p95 latency | 150 ms | 145 ms |
| p99 latency | 280 ms | 275 ms |
| Error rate | 0.05% | 0.05% |

These illustrative numbers show a 20% drop in CPU/work while p99 improves only slightly. That remains a worthwhile capacity win, yet insufficient to claim the tail-latency cause is resolved; DB waits and p99 requests still require investigation.

## 11. Example: Low CPU Yet p99 Breaches SLO

Suppose a service receives 180 req/s with only 35% CPU utilization and 60 ms p50, yet p99 spikes to 1.2 seconds. The CPU profile shows no dominant method.

Additional metrics reveal:

- Connection pool wait p99 is 800 ms.
- Borrowed connections frequently hit max pool size.
- Thread dumps show many request threads waiting to acquire a connection.
- Actual DB query execution takes only ~70 ms.

A CPU profile cannot reveal time spent waiting on a pool because threads execute no CPU instructions while waiting. Focus instead on connection hold times, overly long transactions, worker concurrency, and pool limits—raising CPU limits will not solve the problem.

This demonstrates why the profile type and metrics must match the dominant component of latency.

## 12. Criteria for Conclusions After Correlation

A diagnostic report should state conclusions strictly backed by evidence:

| Conclusion | Required evidence |
|---|---|
| A code branch is a hot path | Repeated CPU profiles show high self/total time under representative load |
| Per-request cost increased | CPU time/work rose after normalizing for throughput and workload mix |
| CPU is driving latency | CPU sits near limits, runnable/queues grow, and latency correlates with load |
| Latency comes from external waits | Traces/wall-clock profiles show external waits dominate elapsed time |
| Locks cause contention | Lock profiles or thread states show many threads waiting on the same sync point |
| GC contributes to tail latency | GC/safepoint pauses align with latency spikes backed by telemetry |
| Container throttling slows requests | Throttling rises alongside runnable delays and latency under quota |
| Optimization improved efficiency | CPU/work dropped under equivalent conditions, throughput held target, guardrails passed |

Avoid declaring "CPU is the root cause" merely because high CPU utilization coincides with rising latency. Verify temporal alignment, per-group behavior, and controlled tests whenever possible.

## 13. Common Mistakes

- **Reading flame graph percentages as latency percentages:** CPU samples represent on-CPU execution time only.
- **Inspecting only the widest block:** ignoring self time, call trees, and invocation counts.
- **Comparing profiles with different durations or sampling intervals:** sample proportions are no longer comparable.
- **Omitting workload mix:** profile shifts may simply reflect endpoint or payload changes.
- **Looking only at CPU utilization:** ignoring per-unit CPU time and throughput.
- **Using throughput instead of arrival rate without checking backlogs:** queues can grow while throughput appears steady.
- **Using closed-loop load to validate open-loop capacity:** arrival rate throttles back automatically when responses slow.
- **Checking only mean latency:** p99 can violate SLOs while averages look healthy.
- **Averaging p95 across instances:** yields mathematically invalid percentiles.
- **Optimizing hot CPU methods when requests wait on I/O:** leaves dominant latency untouched.
- **Ignoring CPU throttling:** mistaking container limits for slow application code.
- **Ignoring GC and allocations:** missing indirect pause impacts on latency.
- **Profiling during warm-up and comparing to steady state:** mixes distinct runtime phases.
- **Inferring causality from a single measurement:** ignores noise and environmental variance.

## 14. Checklist for Running a Diagnostic Session

- [ ] Identified affected endpoints/workloads and SLO breach window.
- [ ] Collected p50, p95, p99, throughput, errors, and arrival rate for the same window.
- [ ] Recorded workload mix, payload sizes, concurrency, retries, and queue depth.
- [ ] Verified CPU quota/limits, throttling, and JVM-visible CPU count.
- [ ] Selected CPU, wall-clock, allocation, or lock profile matching the hypothesis.
- [ ] Recorded capture duration, sampling/event settings, and thread scope.
- [ ] Completed warm-up when targeting steady-state performance.
- [ ] Inspected self time, total time, and call trees of hot branches.
- [ ] Normalized CPU time per completed unit of work.
- [ ] Correlated traces, queue waits, external waits, GC, and pools when latency is high.
- [ ] Analyzed tail latency separately when p99 degrades while p50 holds steady.
- [ ] Verified equivalent workload and environment when comparing before/after runs.
- [ ] Confirmed throughput, latency, errors, and guardrails after changes.
- [ ] Saved profiles, capture settings, dashboards, and clearly scoped conclusions.

Profiling becomes actionable evidence only when read alongside load and latency targets. Profiles show where CPU executes; workload data shows what generates the cost; latency and tracing show where callers wait. Combining all three perspectives directs optimization to the right layer, separates compute bottlenecks from wait bottlenecks, and verifies improvements with comparable metrics.
