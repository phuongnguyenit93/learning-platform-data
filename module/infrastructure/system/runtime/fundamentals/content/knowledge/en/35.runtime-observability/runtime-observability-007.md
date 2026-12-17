# Optional Events for GC, JIT, and Schedulers

A runtime can emit diagnostic events to describe what is happening inside execution. Some events relate to memory management, such as the start and end of a garbage collection (GC) cycle; some describe code compilation or specialization, such as JIT compilation and deoptimization; others record tasks being enqueued, workers starting execution, or work being suspended. When enabled and collected properly, these events help explain why an application experiences pauses, slow warm-up, growing queues, or fluctuating latency.

These events are typically **optional** because emitting, recording, and transmitting them can consume CPU, memory, I/O, and storage capacity. A runtime may lack a GC or JIT; another runtime may support them yet emit only a subset of events, require enabling a separate provider, or expose them only in a diagnostic mode. Therefore, you must understand event sources, enabling conditions, detail levels, costs, and interpretation limits before using them to conclude root causes.

This lesson belongs to the **Runtime Observability** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to a single programming language. GC, JIT, and schedulers are presented as types of services that may appear in a runtime or execution platform; not every program has all three.

## 1. What Is a Runtime Event?

A runtime event is a record describing something that occurred or a milestone during execution. An event typically has a name, timestamp, emitter, associated process/thread or execution context, and a set of attributes.

Examples:

- A GC cycle starts or finishes.
- A memory region is collected or compacted.
- A function is queued for JIT compilation.
- A code region compiles successfully or fails.
- A guard fails and the runtime deoptimizes back to a generic execution path.
- A task is enqueued, dequeued, starts running, or gets suspended.
- A worker wakes up or a task migrates to another worker.

Events help answer "what happened and when?". They typically complement metrics, traces, logs, and profiles rather than replacing those observation sources.

### 1.1. Events, Metrics, Traces, and Logs

| Data Type | Description | Example |
| --- | --- | --- |
| Event | A specific occurrence or milestone | GC pause started at T and ended at T+12 ms |
| Metric | Value aggregated over time | GC pause time per minute, current queue depth |
| Trace | Sequence of spans describing the path of an operation | Request traverses API, queue, worker, and database |
| Log | Message record emitted by a component | Runtime reports compilation failure |
| Profile | Statistical sample of where CPU/time is spent | Which functions consume the most CPU over an interval |

An event stream can be aggregated into metrics or linked with traces. However, storing only aggregated metrics can lose details about the ordering and context of individual events.

### 1.2. Events Are Not Always Complete Truth

Events may be sampled, filtered, dropped due to full buffers, or emitted only when a provider is enabled. A missing event sequence does not prove the corresponding activity did not occur. Before drawing conclusions, check collection configuration and potential event loss.

## 2. Why Are These Events Usually Optional?

A runtime may offer different levels of telemetry:

- Low-cost aggregated metrics only.
- Basic events such as GC cycles or compilation summaries.
- Detailed events per task, object, method, or phase.
- Traces/profiles with stacks, call sites, or execution contexts.
- Diagnostic modes with additional internal info and larger buffers.

Higher detail generally carries higher cost. For example, emitting an event on every allocation or every task switch can produce millions of records in a short time.

### 2.1. Reasons They Are Off by Default

- **CPU overhead:** the runtime must check conditions, build payloads, and emit events.
- **Memory overhead:** event buffers and metadata occupy memory.
- **I/O overhead:** writing files or streaming events can create contention.
- **Data volume:** detailed events generate massive data volumes.
- **Timing perturbation:** instrumentation can alter timing and mask or create symptoms.
- **Privacy:** events may contain module names, paths, symbols, tenant IDs, or sensitive info if misconfigured.
- **Compatibility:** event names, fields, and semantics can change across runtime/provider versions.

### 2.2. No Single Universal Switch for All Runtimes

Some runtimes use event providers; others use diagnostic APIs, tracing sessions, logging categories, profilers, or platform telemetry systems. Names and enabling mechanisms depend on the implementation.

Do not assume turning on one generic flag captures all GC, JIT, and scheduler events. Check the specific runtime's providers, event catalog, version, and required permissions.

## 3. Event Sources

Events can originate from multiple layers:

- Runtime memory manager or garbage collector.
- JIT compiler or execution engine.
- Task scheduler, thread pool, or event loop.
- Operating system and kernel tracing.
- Libraries or frameworks running on the runtime.
- Monitoring agents or profilers attached to the process.
- Application instrumentation.

A runtime scheduler event may describe a task placed into a worker queue; an OS scheduler event may describe a thread scheduled onto a CPU. Both speak about scheduling, yet at two different layers.

### 3.1. Providers and Event Catalogs

A provider is a component publishing collectible events. An event catalog typically describes:

- Event name or identifier.
- Provider/source.
- Fields and data types.
- Units of values.
- Start/end events versus instantaneous events.
- Emission conditions.
- Version or compatibility level.

Save the provider version and session configuration alongside collected data so later analysis understands the schema used.

## 4. Event Collection Lifecycle

A collection pipeline typically includes:

1. Selecting providers and event groups to observe.
2. Configuring filters, sampling, and thresholds.
3. Enabling the session or diagnostic listener.
4. The runtime emitting events into buffers or consumers.
5. Consumers reading, enriching, and correlating events.
6. Writing to files, streams, or observability systems.
7. Aggregating, querying, and analyzing.
8. Disabling the session or reducing collection level when no longer needed.

```mermaid
flowchart LR
    A["GC / JIT / Scheduler"] --> B["Runtime event providers"]
    B --> C["Filter / sampling / thresholds"]
    C --> D["Event buffer"]
    D --> E["Collector / agent"]
    E --> F["Storage / trace / analytics"]
    F --> G["Metrics and diagnosis"]
    H["Configuration and permissions"] --> C
```

Buffers decouple producers from consumers, yet do not make events free. If consumers fall behind producers, buffers can fill and events may be dropped, block, or apply backpressure to producers depending on the implementation.

### 4.1. Enable Continuously or On-Demand?

Two strategies can be used:

- **Continuous low-cost collection:** collect a basic set of events/metrics continuously to maintain a baseline and detect anomalies.
- **On-demand detailed capture:** enable detailed events only when investigating a specific process, instance, or time window.

Some runtimes support toggling providers dynamically; others require startup configuration or restarts. Verify this before designing operational runbooks.

## 5. Garbage Collection Events

GC is a mechanism managing the lifetime of certain memory regions/objects in a runtime. Not every runtime has GC; some use explicit allocation/deallocation, reference counting, or other mechanisms.

When GC is present, events may describe collection phases and outcomes:

- GC cycle started, finished, or aborted.
- Trigger reason, if exposed by the runtime.
- Generation/heap region processed.
- Pause duration or concurrent phase duration.
- Heap capacity before and after.
- Bytes allocated or reclaimed.
- Promotion across regions/generations.
- Compaction, relocation, or pinning statistics.
- Finalization/cleanup queue if exposed.
- Allocation failures or memory pressure events.

### 5.1. Cycle Start and End Events

A start event may include cycle ID, GC type, and reason. An end event may include duration, post-collection heap size, or outcome.

When pairing them, use correlation identifiers or activity fields if the provider supplies them. Do not pair solely by log line order if multiple cycles or phases can interleave.

### 5.2. Stop-the-World Pauses and Concurrent Phases

Some collectors must pause some or all mutator threads during a phase; other phases can run concurrently with the application. Events may report:

- Pause start/end timestamps.
- Pause reason.
- Concurrent phase start/end.
- Total cycle duration.

**A GC cycle's total duration does not equal how long the application was paused.** A cycle can span hundreds of milliseconds while containing only one or a few brief pauses; conversely, a short pause hitting a latency-sensitive request can still cause a noticeable spike.

### 5.3. Allocation and Heap Events

Detailed allocation events help identify workloads creating many objects or buffers. However, per-allocation events are high-volume and costly. Some runtimes only provide allocation samples or interval summaries.

Metrics to distinguish:

- Allocation rate: volume of data allocated per unit of time.
- Live heap: volume of objects still considered live at a point in time.
- Reclaimed bytes: volume of data reclaimed.
- Committed/reserved memory: memory regions committed or reserved by the runtime.
- Process RSS: resident memory of the process per OS accounting.

A high allocation rate does not necessarily mean a memory leak. Steadily growing live heap is more worth investigating, while still checking workload, caches, and sampling timing.

### 5.4. Promotion, Compaction, and Pinned Objects

Collectors may move objects or promote them to different regions/generations. Promotion/compaction events help explain:

- Why certain objects survive multiple cycles.
- Why compaction times increase.
- Why pinned regions or fragmentation degrade collection efficiency.
- Why post-GC heap size changes.

Exact meanings of generations, regions, and pinning depend on the collector; do not directly compare metrics across two different runtimes if semantics are not equivalent.

## 6. Interpreting GC Events Correctly

Common interpretation errors:

- Seeing a long GC cycle and concluding the application paused for that entire duration.
- Seeing many GC events and concluding there is definitely a memory leak.
- Comparing pre/post heap sizes while ignoring allocations occurring in between.
- Treating all allocations as bad overhead even when workloads require temporary objects.
- Ignoring concurrent phases, pinned objects, and native memory.
- Treating missing events as meaning no GC occurred.

### 6.1. Linking GC to Latency

To determine whether GC relates to slow requests, correlate:

- Pause timestamps with request latency spikes.
- Affected processes/threads or workers.
- GC reason and phase.
- Allocation rate prior to the pause.
- Heap/live set and memory pressure.
- Simultaneous CPU throttling or host contention.

Time correlation is an investigative clue, not automatic proof of causation. An overloaded host can slow down both GC and requests simultaneously.

### 6.2. Missing GC Events

If a start event appears without an end event, possible reasons include:

- The process crashed or terminated.
- The collector/consumer stopped.
- The buffer overflowed.
- Filters kept only one event type.
- The end event was not flushed before capture stopped.

Check session status, drop counters, and process lifecycle before assuming a cycle hung.

## 7. JIT and Compilation Events

JIT (Just-in-Time compilation) is an optional feature of certain runtimes. A JIT-enabled runtime can compile or specialize code regions while the program runs. Other runtimes may only interpret, execute ahead-of-time compiled code, or use a different execution engine.

When JIT is supported, events may describe:

- Methods/functions or code regions requested for compilation.
- Compile requests enqueued, started, and finished.
- Tier or optimization level.
- Compilation duration.
- Size of generated machine code.
- Success/failure outcome and reason.
- Inlining decisions or optimization summaries.
- Code cache usage or pressure.
- Guard failures, invalidations, and deoptimizations.

### 7.1. Compile Request and Compile Completion

A compile request event only indicates the runtime requested compilation. It does not mean the code is ready to run. Pair it with start/end events or code publication status.

If compilation runs asynchronously, requests may continue using the interpreter or lower-tier code while compiler workers build a more optimized version.

### 7.2. Tiered Compilation

A runtime may generate multiple code versions:

- An initial path for fast startup.
- An intermediate tier guided by profiles.
- A higher optimization tier after gathering sufficient profiling info.

Tier/level events show when code is promoted. Tier names and tier counts vary across runtimes.

### 7.3. Inlining and Optimization Events

Some providers report which functions were inlined or whether an optimization was applied or rejected. These events explain code size and performance, though not every runtime publishes optimizer decisions in detail.

Do not conclude "no inline events" means no inlining occurred; the provider may not emit that event type or capture may not have enabled it.

## 8. Deoptimization and Code Invalidation

A JIT may optimize based on runtime assumptions such as commonly seen data types, object shapes/layouts, or favored branches. When an assumption stops holding, the runtime may:

- Fail a guard and fall back to a generic execution path.
- Invalidate compiled code.
- Deoptimize to a state where execution can safely continue.
- Recompile using updated profiles.

Deoptimization events often include code region, reason, guard, or related metadata. They are not necessarily application bugs; they can be correctness mechanisms when specialized assumptions no longer hold.

### 8.1. Deoptimization and Performance

Repeated deoptimizations can add overhead if the runtime continually bounces between specialized and generic code paths. Yet a single event is insufficient to conclude a problem. Check frequency, reasons, code regions, recompilation, and associated latency.

### 8.2. Warm-Up

In JIT/profile-driven runtimes, early execution can be slower due to:

- Loading modules and resolving dependencies.
- Collecting profiles.
- Compiling hot code paths.
- Building caches or code metadata.
- Promoting tiers after invocation thresholds.

When measuring performance, separate startup, warm-up, and steady-state. A capture covering only warm-up does not represent steady-state behavior; conversely, measuring only steady-state misses significant startup costs.

## 9. Code Cache and JIT Resources

A JIT needs resources to compile, store code, and manage metadata. Events/metrics may report:

- Compile queue depth.
- Compiler worker activity.
- Compile duration.
- Code cache size/usage.
- Allocation or eviction of code regions.
- Compilation failures.
- Recompile/invalidation counts.

Code cache pressure can force a runtime to reclaim or recompile code, depending on implementation. Do not confuse the code cache with the application heap; they have distinct lifecycles and accounting.

## 10. Scheduler Events

Schedulers decide which task or thread runs, where, and when. Within a runtime, there may be a task/fiber/coroutine scheduler; the OS has a thread/process scheduler; a hypervisor has a vCPU scheduler.

Depending on the runtime/platform, scheduler events may include:

- Task/job enqueued.
- Task dequeued or started running.
- Worker/thread woken up.
- Task yielded, suspended, resumed, or completed.
- Task migrated across workers or execution contexts.
- Work stealing.
- Queue wait or scheduler delay.
- Thread blocked/unblocked.
- Worker pool scaling up/down.
- Task cancelled or expired.

### 10.1. Runtime Scheduler vs. OS Scheduler

A runtime may multiplex many tasks onto a pool of OS threads. Runtime events describe tasks waiting or executing on workers; OS events describe threads scheduled onto CPUs.

A task may already be dequeued by the runtime while its worker thread has not yet been granted CPU by the OS. Therefore, distinguish:

- Runtime task queue wait.
- Time the worker/thread is runnable yet waiting on the OS scheduler.
- Time actually executing on CPU.
- Time the task is blocked waiting on I/O or locks.

### 10.2. Enqueue, Start, and Completion Events

If a provider emits sufficient milestones, you can estimate:

- Queue delay = start time − enqueue time.
- Execution interval = completion time − start time.
- End-to-end task time = completion time − creation/enqueue time.

These intervals are accurate only when timestamps share the same clock domain, no events were lost, and milestone semantics are clearly defined. Execution interval can include blocked or suspended time and does not equal CPU time.

### 10.3. Work Stealing and Task Migration

Some schedulers migrate tasks across workers to balance load. Migration/work-stealing events help detect imbalanced workers or tasks bouncing too frequently.

Migration is not necessarily a problem. It can be normal scheduler behavior. Inspect context switch costs, locality, lock contention, and queue delay before concluding.

## 11. Interpreting Scheduler Events

Typical patterns:

- Queue delay rises while execution time stays flat: insufficient workers or admission exceeding capacity.
- Workers are busy while throughput stays flat: lock contention, blocking, or downstream waits.
- Tasks repeatedly suspend/resume: normal I/O or inefficient polling.
- Threads are runnable with little CPU time: host contention, quota limits, or priority.
- One worker has a long queue while others are idle: unbalanced partitioning or scheduling policy.

Runtime events do not necessarily reveal OS-level causes. To determine whether threads are being preempted or CPU-throttled, OS/hypervisor metrics or tracing may be required.

### 11.1. Queue Delay Does Not Equal CPU Starvation

A task can wait because of:

- No suitable worker available.
- Concurrency limits.
- Admission control.
- Locks or resource dependencies.
- Scheduler policies.
- Workers being delayed by the OS scheduler.

Cross-check runtime events against worker, thread, and resource states.

## 12. Event Schemas and Key Fields

A useful event typically has standard fields:

| Field | Purpose |
| --- | --- |
| `timestamp` | Time the event was recorded |
| `provider/source` | Component emitting the event |
| `event_name/id` | Event type |
| `process_id` | Process emitting or owning the activity |
| `thread_id/worker_id` | Associated thread/worker if applicable |
| `activity_id/correlation_id` | Links events belonging to the same activity |
| `duration` | Duration and unit if the event describes an interval |
| `reason/status` | Cause or outcome |
| `version` | Schema/provider/runtime version |
| `payload fields` | Heap size, generation, code region, queue depth, etc. |

Not every event carries all of these fields. When a field is missing, determine whether the provider omits it or filters stripped it.

### 12.1. Timestamps and Clock Domains

Events may use:

- Wall clocks to align with logs and real-world time.
- Monotonic clocks to measure durations unaffected by clock adjustments.
- Relative timestamps since process start.
- Dedicated clocks from a tracing provider or device.

Do not subtract two timestamps from different clock domains without converting. Wall clocks can jump; monotonic clocks suit duration measurement within the same clock domain.

### 12.2. Event Ordering

In multithreaded systems, events may be buffered and flushed asynchronously. Collector receipt order can differ from emission order. An event from worker A with an earlier timestamp than worker B's event may arrive at the collector later.

When analyzing causality, prefer activity/correlation IDs, sequence numbers, and source timestamps if available. Never infer order solely from line order in a merged file.

### 12.3. Duration and Units

Durations may be expressed in ticks, nanoseconds, microseconds, or milliseconds. Read schema/provider metadata. Never assume every field named `duration` shares the same unit or rounding rule.

## 13. Stitching Events into an Execution Story

A single event usually reveals only one milestone. Combining sources reveals relationships:

1. Request received.
2. Task enqueued.
3. Worker starts running after a queue wait.
4. Runtime emits a GC pause.
5. Task resumes.
6. JIT compilation completes and the new code tier is used.
7. Task finishes.

### 13.1. Correlation IDs

If the runtime/provider supports activity IDs or context propagation, link events to requests/jobs/traces. Avoid using sensitive payloads as correlation IDs.

Without direct correlation, align by process/thread, time windows, and operation metadata, bearing in mind lower confidence.

### 13.2. Distinguish Process-Wide Events from Per-Request Events

A GC cycle or JIT compilation can affect many requests concurrently; it is not necessarily emitted per request. Scheduler events may belong to a specific task without containing request identity.

A slow request overlapping a GC pause is evidence of temporal coincidence; to confirm impact, check which workers paused, which tasks were active, and the latency distribution of concurrent requests.

## 14. Filtering, Sampling, and Thresholds

Event collection must be scoped to goals:

- Enable only necessary providers.
- Select specific event names/categories instead of capturing everything.
- Filter by process, instance, worker, or time window.
- Emit detailed allocations only above a threshold if supported by the runtime.
- Sample high-frequency events.
- Bound buffer sizes and capture duration.
- Use ring buffers to keep the most recent data leading up to an incident.

### 14.1. Sampling Changes Interpretation

If only a fraction of events is captured, observed counts do not equal actual totals. You can estimate based on sampling ratios if sampling mechanics and distributions allow, but do not treat sample counts as exact counts.

Sampling can miss rare events or brief bursts. Critical events like crashes/terminations need a dedicated durable channel if zero loss is required.

### 14.2. Thresholds

Thresholds reduce event volume by recording only operations exceeding a duration, allocation size, or queue delay limit. Document thresholds and units in capture metadata; otherwise, comparing two captures can mislead.

## 15. Buffers, Event Loss, and Backpressure

A runtime may emit events faster than collectors process them. When that occurs:

- Buffers can grow memory usage.
- Events can be dropped when buffers fill.
- Producers can block or experience backpressure.
- Collectors can flush slowly.
- Disk/network sinks can become bottlenecks.

### 15.1. Tracking Dropped Events

If a provider exposes dropped/lost event counters, record them alongside the capture. When event loss is non-zero, counts, start/end pairing, and ordering conclusions may be incomplete.

A zero or absent lost-event counter does not guarantee zero loss; some providers do not expose it or collectors omit that metadata.

### 15.2. Ring Buffers and Time-Bounded Captures

Ring buffers retain a rolling window of the latest events, overwriting old data when full. They are effective for preserving evidence right before an incident, though they require proper sizing and flushing to durable storage before the process exits.

Unbounded long captures can inflate disk usage and degrade performance. Set duration caps, maximum sizes, and stop conditions.

## 16. Overhead and Instrumentation Impact

Enabling events can cause the system to:

- Add branches or counters onto execution paths.
- Construct payloads and copy metadata.
- Read timestamps or capture stacks.
- Synchronize between producers and buffers.
- Write files or transmit over IPC/network.
- Increase CPU and memory pressure.

Overhead varies by runtime, event category, sampling, consumer, and workload. There is no fixed percentage valid across all environments.

### 16.1. Measuring Tool Overhead

Run comparisons:

1. Baseline with detailed events disabled.
2. Basic events enabled.
3. Investigative event groups enabled.
4. Detailed stacks/samples enabled only if truly needed.

Compare throughput, latency, CPU, memory, event loss, and output volume. If instrumentation materially alters the workload, note that when interpreting results.

### 16.2. Observer Effect

Instrumentation can alter the system under observation. For instance, overly granular scheduler events increase lock contention; allocation tracing alters allocation timing; file sinks compete with workload I/O.

Diagnostic capture is a measurement with cost, not a completely transparent window.

## 17. Access Permissions and Sensitive Data

Events can contain:

- File and module paths.
- Symbol or function names.
- Process/thread/tenant identifiers.
- Endpoints and network addresses.
- Stack traces.
- Metadata about workloads or business data.

You should:

- Grant permissions to enable/read diagnostic providers only to authorized personnel or agents.
- Bound capture duration and scope.
- Redact sensitive fields.
- Protect event files/streams with appropriate permissions.
- Set retention and deletion policies.
- Never place payloads, tokens, or secrets into custom events.

Stack traces and module names can reveal internal architecture. Events containing tenant or request IDs must be handled as user-linkable telemetry.

## 18. Investigation Scenarios

### 18.1. Request Latency Spikes Alongside GC Pauses

Check:

- Pause durations and pause reasons.
- Request latency histograms in the same time window.
- Which workers/threads were affected.
- Allocation rate and live heap.
- Host CPU/memory pressure.
- Event loss and timestamp quality.

If a brief pause hits very latency-sensitive requests, impact can be significant. If a cycle is long yet mostly concurrent, do not attribute the entire cycle duration to pause time.

### 18.2. Slow Startup Yet Fast Steady-State

Check:

- JIT compile requests/completions.
- Tier transitions.
- Warm-up duration.
- Deoptimizations/invalidations.
- Code cache usage.
- Request latency over time since process start.

If the runtime has no JIT, look for other causes such as cache warm-up, connection pool initialization, or lazy loading.

### 18.3. Queue Delay Rises While Task Execution Stays Flat

Check:

- Enqueue-to-start duration.
- Queue depth and worker utilization.
- Concurrency limits/admission control.
- OS thread scheduling and CPU throttling.
- Task migration/work stealing.
- Blocked workers and downstream waits.

High queue delay does not automatically prove CPU scarcity; tasks may be waiting for slots, locks, or dependencies.

### 18.4. GC/JIT/Scheduler Events Appear Missing

Check:

- Was the provider enabled on the right process?
- Did filters exclude the event category?
- Did sampling/thresholds drop the events?
- Did capture start before the activity?
- Were there buffer overflows or lost-event counters?
- Did provider versions/schemas change?
- Did the process terminate before flushing?

## 19. Example: A Selective Capture

A service experiences brief latency spikes. Rather than capturing every event for a long period, an operator selects:

- GC cycle and pause summaries.
- JIT compile/deoptimization summaries if the runtime supports JIT.
- Scheduler enqueue/start/complete and queue delay.
- Process/worker identities.
- Request trace IDs if safely linkable.
- Platform CPU throttling and memory pressure metrics.

Capture is scoped by process and duration, using a modestly sized ring buffer while recording provider versions, filters, sampling ratios, and dropped-event counts.

Analysis flow:

```mermaid
flowchart TD
    A["Latency alert"] --> B["Select process and time window"]
    B --> C["Enable GC / JIT / scheduler providers"]
    C --> D["Collect with filters and bounded buffer"]
    D --> E["Check lost events and capture metadata"]
    E --> F["Correlate events with request traces and host metrics"]
    F --> G["Form hypotheses"]
    G --> H["Repeat with narrower capture or controlled test"]
    H --> I["Confirm or reject cause"]
```

One hypothesis might be a GC pause coinciding with the latency spike; another might be rising task queue delay due to worker saturation. Correlate data and run controlled tests before altering runtime settings.

## 20. Measurement and Diagnostics

Metadata and indicators to record alongside event streams:

| Group | Indicators/Metadata |
| --- | --- |
| Capture | Session ID, provider/version, start/end time, filters |
| Event quality | Dropped/lost count, buffer utilization, sampling ratio |
| GC | Cycle count, pause duration, allocation rate, heap before/after, reclaimed bytes |
| JIT | Compile count/duration, tier, code cache usage, deoptimization count |
| Scheduler | Queue depth, enqueue-to-start delay, task duration, worker utilization |
| Process | Process ID, start time, restart count, runtime version |
| Correlation | Trace/activity ID, pseudonymized request ID, thread/worker ID |
| Overhead | CPU, memory, I/O, and latency during capture |

### 20.1. Symptoms and Possible Causes

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Long GC cycle yet short pauses | Concurrent phases make up most of the cycle | Separate pause time from total cycle duration |
| Latency spike overlapping a pause | Requests impacted by stop-the-world phase | Correlate requests/threads with pause intervals |
| High allocation rate yet flat live heap | Many temporary objects reclaimed rapidly | Check allocation sources and GC frequency |
| High JIT compile time at startup | Warm-up or compile queue backlog | Separate startup, warm-up, and steady-state |
| Repeated deoptimizations | Runtime assumptions/guards frequently invalidated | Check reason, code region, and recompilations |
| High queue delay, flat execution time | Worker saturation, admission limit, or OS scheduling delay | Correlate runtime queues with thread/CPU metrics |
| Start event missing end event | Event loss, process termination, or capture stopped early | Check session status and lost counters |
| Capture raises latency | Instrumentation overhead or sink contention | Compare baseline and capture profiles |
| No GC/JIT events visible | Runtime lacks feature, provider disabled, or overly strict filter | Check capabilities/providers/versions |
| Event order looks wrong | Buffering, multithread flush, or differing clock domains | Use source timestamps, sequences, and correlation IDs |

### 20.2. Investigation Workflow

1. Define the specific question: GC pause, JIT warm-up, or scheduler queue delay.
2. Confirm the runtime exposes the needed event groups.
3. Record runtime/provider versions and capture configuration.
4. Select minimal events, appropriate filters, and time windows.
5. Monitor buffers, sampling, and lost-event counts.
6. Normalize timestamps, durations, and clock domains.
7. Correlate events with requests/traces, processes/threads, and host metrics.
8. Distinguish queue time, execution time, pause time, and CPU time.
9. Evaluate instrumentation overhead.
10. Repeat controlled captures to verify hypotheses.

## 21. Principles for Safe Usage

- **Start from a question:** enable only events needed to test a hypothesis.
- **Verify capabilities:** never assume every runtime has GC, JIT, or the same scheduler model.
- **Record provider/version:** event schemas and semantics can change.
- **Bound captures:** configure filters, sampling, thresholds, buffers, and durations.
- **Monitor event loss:** never treat a partial stream as proof an activity did not occur.
- **Use appropriate clocks:** monotonic within the same clock domain for durations; wall clocks to align with real time.
- **Separate time categories:** GC cycles, pauses, queue waits, and CPU time are not synonymous.
- **Correlate contexts:** use process/thread/activity/trace IDs when available.
- **Measure overhead:** compare baseline against active instrumentation levels.
- **Protect telemetry:** restrict access, redact secrets, and enforce retention.
- **Never conclude from a single event:** combine events, metrics, traces, logs, and controlled reproduction.
- **Disable or dial back captures after investigating:** avoid leaving heavy detail enabled long-term.

## 22. Common Misconceptions

**"Every runtime has GC and JIT."** False. These are architecture-dependent runtime services; some environments use neither GC nor JIT.

**"Events are a complete record of everything that happened."** False. Providers can filter, sample, drop, or omit event types.

**"GC cycle duration equals pause time."** False. A cycle can contain concurrent phases alongside one or more separate pauses.

**"A high allocation rate means a memory leak."** False. High allocation can stem from short-lived objects reclaimed quickly; check live heap and retention.

**"Deoptimization is always a bug."** False. It can be a normal correctness fallback when JIT assumptions stop holding.

**"Task start means the task ran continuously on CPU."** False. Tasks can block, suspend, or be delayed by the OS scheduler after starting.

**"High queue delay proves CPU shortage."** False. Tasks can wait on worker slots, locks, admission policies, or dependencies.

**"Event line order is actual execution order."** Uncertain. Buffering and asynchronous flushing can reorder arrivals.

**"Enabling every event always improves diagnosis."** Not necessarily. Massive event volume and overhead can alter workloads or drop events via buffer overflow.

**"Seeing no events means no activity occurred."** False if the provider was disabled, unsupported by the runtime, or capture dropped data.

## 23. Self-Check

**Question 1.** Why are GC, JIT, and scheduler events usually optional?

**Answer:** Detailed collection can consume CPU, memory, and I/O and produce large volumes; some runtimes also lack GC or JIT.

**Question 2.** How do events differ from metrics?

**Answer:** Events record specific occurrences/milestones; metrics aggregate values over time or sample sets.

**Question 3.** Why does GC cycle duration not equal pause duration?

**Answer:** Cycles can include phases running concurrently with the application alongside separate pauses.

**Question 4.** Does a high allocation rate prove a memory leak?

**Answer:** No. Inspect live heap, object retention, reclaimed bytes, and trends over time.

**Question 5.** Is deoptimization always a runtime error?

**Answer:** No. It can happen when guards or JIT assumptions no longer hold and the runtime falls back to generic execution.

**Question 6.** What can task queue delay include?

**Answer:** Time waiting for a worker, concurrency slot, admission policy, or scheduler—not necessarily waiting for CPU.

**Question 7.** Why is a lost-event counter needed?

**Answer:** When buffers fill or consumers lag, events can be dropped; missing events distort counts and start/end pairing.

**Question 8.** Why distinguish monotonic clocks from wall clocks?

**Answer:** Monotonic clocks accurately measure durations unaffected by clock adjustments; wall clocks align with real-world time and system logs.

**Question 9.** How do you reduce the observer effect?

**Answer:** Enable only needed providers, bound time windows, sampling, and buffers; measure overhead against baseline and disable detailed captures after investigation.

**Key takeaway:** GC, JIT, and scheduler events are optional diagnostic sources depending on the runtime and provider. They expose collection cycles, pauses, compilation, deoptimization, queues, and worker activity, yet events can be filtered, sampled, or dropped. Distinguish GC cycles from pauses, allocation from live heap, task queue delay from CPU time, and runtime schedulers from OS schedulers. Record providers/versions, timestamps/clock domains, correlation context, and lost-event counts; bound captures to control overhead and protect data. Conclusions should combine multiple observation sources and controlled experiments across program and software runtimes in general.
