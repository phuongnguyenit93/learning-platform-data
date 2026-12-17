# Execution Profiling and Tracing Overhead

To improve a program's performance, you first need to know where time and resources are being spent. **Profiling** gathers data on execution behavior to locate areas consuming CPU, waiting on I/O, allocating memory, or contending for resources. **Tracing** records the path of an operation across components to explain latency and causality. **Metrics** aggregate quantities over time, while **logs** record discrete events or diagnostic details with context.

Collecting data also consumes resources. Every sample taken, timestamp recorded, span created, counter updated, stack trace captured, event serialized, or payload exported has a cost. If monitoring is too aggressive, observability tools can alter the very behavior being measured: CPU rises, latency lengthens, memory grows, lock contention appears, or events drop when buffers fill up.

Therefore, a sound measurement workflow answers two questions in parallel: **where is the system spending resources?** and **how much is the measurement itself costing?** No single profiling mode fits every workload. Choose the method based on the question, required precision, execution environment, and acceptable overhead budget.

This lesson belongs to **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes**. Here, "runtime" refers to the runtime of programs and software in general, not belonging to a single language. These principles apply to native processes, managed runtimes, services, workers, desktop applications, containers, and distributed systems; specific tooling depends on the OS, runtime, hardware, and deployment architecture.

## 1. Profiling, Tracing, Metrics, and Logging

The four observability signals generally complement one another:

| Signal | Unit of Observation | Questions Answered | Example Data |
| --- | --- | --- | --- |
| **Profiling** | Samples or statistics over an execution window | Where do CPU, memory, waits, or allocations concentrate? | Stack samples, allocation profiles |
| **Tracing** | An operation and its related spans | Where did the request go, and which step waited? | Trace ID, span duration, parent-child links |
| **Metrics** | Aggregated values over time | Is the system healthy or overloaded? | CPU utilization, request rate, P99 |
| **Logging** | Contextual event records | What happened and why? | Errors, state transitions, diagnostic details |

Profiling generally locates hot areas in a workload. Tracing connects the steps of a request. Metrics reveal trends and alert thresholds. Logs explain specific events.

Do not expect a single signal type to answer every question. A CPU profile may pinpoint a CPU-intensive function without showing which request called it; a trace may expose a slow span without showing which call stack consumed CPU inside that span.

## 2. Starting from the Measurement Question

Before enabling a profiler or adding instrumentation, define the hypothesis and the quantities to observe.

Examples:

- CPU increased after a release: need a CPU profile and call stacks.
- Request P99 rose: need a latency distribution and per-request traces.
- Memory grows over time: need heap/allocation profiles and lifetime data.
- Workers look mostly idle yet throughput is low: need wait/off-CPU profiles, queue depth, and lock contention data.
- An operation calls multiple services: need distributed traces to decompose latency.
- Enabling telemetry reduces throughput: need to isolate collector/exporter overhead.

A good question has a clear scope—for example: "In workload X, how does the inclusive CPU share of JSON processing change between build A and build B?" Asking "Is the app slow?" is too broad to guide tool selection.

## 3. Defining Baselines and Representative Workloads

A profile is meaningful only within the context of the workload that produced it. A tiny benchmark, synthetic request, or single warm-cache run may not represent production.

Before collecting data, record:

- Application version, build ID, and configuration.
- OS, architecture, CPU, memory limits, and runtime.
- Inputs, datasets, request mix, and concurrency.
- Warm-up, cache state, and run duration.
- Iteration count and aggregation method.
- Background load and competing processes.
- Whether profiling/tracing is enabled or disabled.

Baselines should be gathered under repeatable conditions. When comparing two versions, keep workloads and configurations equivalent, or document intentional differences.

## 4. Sampling Profiling: Observing by Samples

A sampling profiler periodically captures execution state—typically the instruction pointer and call stack of running threads or threads in supported states. Samples are aggregated to estimate where the program spends time.

~~~mermaid
flowchart TD
    A["Running process"]
    A --> S["Profiler samples periodically"]
    S --> T["Instruction pointer / stack"]
    T --> G["Aggregate samples by function and call path"]
    G --> P["Profile: sample share, hotspots"]
~~~

Advantages of sampling:

- No need to insert instrumentation into every function call.
- Can observe running binaries or processes if the OS permits.
- Overhead is generally controllable via sampling frequency.
- Well suited for identifying overall hotspots in long workloads.

Limitations:

- Does not record every function call.
- Very short or rare functions may not appear.
- Results are statistical estimates, not exact counts.
- Stack unwinding, symbolization, and sample capture still incur cost.
- Sampling can suffer bias if the sampling period correlates with workload cadence.

## 5. Sampling Frequency and Resolution

Higher sampling frequency improves visibility into short execution intervals, but increases collection cost, profile size, and processing pressure.

Sampling too sparsely may miss short hotspots. Sampling too densely can cause the profiler itself to consume substantial CPU and introduce noise.

There is no universal optimal frequency. Start low, measure overhead, and increase gradually if the question demands finer resolution. Measure on realistic workloads rather than relying solely on published profiler claims.

Sampling frequency also does not guarantee accuracy. A million samples will not ensure a valid profile if stacks fail to unwind properly, the workload is unrepresentative, or most samples come from an atypical phase.

## 6. Sampling Bias and Statistical Error

Sampling profilers estimate time proportions from observed samples. Results can be skewed if:

- Sampling period synchronizes with application loops or timers.
- Workload shifts drastically over time while sampling covers only one slice.
- Certain threads or processes are excluded from profiler observation.
- Stack unwinding fails on certain frames.
- Runtime JIT alters code layout during collection.
- Threads block or sleep while the profiler samples only CPU-running state.
- Samples drop due to buffer overflows or collector overload.

Reduce bias by running long enough, repeating runs, selecting suitable sampling intervals, comparing multiple profiles, and cross-checking with other data sources. When estimating shares, examine sample counts and cross-run stability rather than a single flame graph.

## 7. Instrumentation Profiling: Measuring via Inserted Probes

Instrumentation profilers insert probes into code or the runtime to record events such as function entry/exit, allocations, lock acquire/release, or I/O operations.

Advantages:

- Can count exact calls or measure per-region durations.
- Useful for tracking a specific operation.
- Can gather custom metadata.
- Can measure events not easily inferred from CPU sampling.

Trade-offs:

- Each instrumentation point adds instructions and branches.
- Recording timestamps at entry/exit incurs cost.
- Writing events into buffers generates memory traffic.
- Heavy probing can alter scheduling and lock behavior.
- Dense instrumentation can make the profile reflect profiler overhead itself.

Instrumentation fits targeted observation. Avoid probing every function in a latency-sensitive workload without first assessing overhead.

## 8. CPU Profiles, Wall-Clock Profiles, and Off-CPU Profiles

Not all elapsed time is CPU time.

- **CPU profile:** samples or measures time threads actively execute on CPU.
- **Wall-clock profile:** observes real elapsed time within an operation, potentially including waiting.
- **Off-CPU/wait profile:** records time threads are not running due to blocking, sleeping, I/O, locks, or scheduler waits.
- **Thread/process CPU time:** total CPU time consumed under OS semantics.

A request with 2 seconds of wall time and only 50 ms of CPU time may have spent most of its duration waiting on network, locks, or downstream services. A CPU profile alone may fail to explain that latency.

~~~mermaid
flowchart LR
    A["Operation starts"]
    A --> C["CPU runs 20 ms"]
    C --> W["Wait for I/O 900 ms"]
    W --> C2["CPU runs 30 ms"]
    C2 --> E["Operation ends"]
    E --> T["Wall time 950 ms; CPU time 50 ms"]
~~~

Choose the profile matching the quantity you need to explain. When latency is high but CPU is low, inspect waits, queues, locks, the scheduler, and external dependencies.

## 9. Allocation Profiles and Memory Profiles

Allocation profiling records where memory is allocated, sizes, counts, and sometimes call stacks at allocation time.

Data types include:

- Total bytes allocated.
- Allocation counts.
- Allocations by call stack.
- Live objects or live bytes in a snapshot.
- Object lifetimes and retention paths.
- Heap growth over time.
- Native allocations outside the managed heap if supported by the tool.

A high allocation rate does not equal a memory leak. A program can allocate rapidly and reclaim quickly. Conversely, a leak can have a low allocation rate while objects survive indefinitely because references remain held.

Allocation instrumentation can add high overhead because every allocation is recorded. Sampling allocations reduces cost but yields only estimates and may miss small or rare allocations. Heap snapshots can induce pauses, raise memory usage, or alter GC behavior depending on the runtime.

## 10. I/O, Lock, and Scheduler Profiling

Beyond CPU and memory, you may need to observe:

- **I/O profile:** read/write counts, byte counts, latency, queueing, and syscalls.
- **Lock profile:** lock wait time, contention counts, and lock-holding call paths.
- **Scheduler profile:** runnable queues, context switches, preemption, and thread starvation.
- **Network profile:** connects, TLS handshakes, send/receive, retransmissions, and wait time.
- **GC profile:** pauses, allocation pressure, collection frequency, and time spent collecting.

A thread can consume very little CPU yet hold a lock for a long time, blocking many other threads. Looking only at a CPU profile will not fully attribute that waiting time to the lock-holding code.

Distinguish lock wait time from lock hold time. A profile recording stacks only when acquisition fails does not necessarily identify which thread or code held the lock for so long.

## 11. Tracing: Following an Operation's Path

Traces record spans or events sharing an operation. A span typically includes a start time, duration, operation name, attributes, and parent-child or link relationships.

For example, a request traverses a gateway, application, database, and cache. Distributed traces show how long each step took and which step lies on the critical path.

~~~mermaid
flowchart TD
    R["Request span"]
    R --> G["Gateway span"]
    G --> A["Application span"]
    A --> D["Database span"]
    A --> C["Cache span"]
    D --> E["Response"]
    C --> E
~~~

A trace does not automatically prove root cause. A slow span may stem from downstream delays, queueing, retries, scheduling, or faulty instrumentation. Cross-check spans with metrics, logs, and profiles.

## 12. Trace Context and Correlation

To stitch spans across processes or services, propagate context such as trace ID, span ID, and sampling flags via an appropriate protocol.

Context propagation connects operations belonging to the same trace. However:

- Not every boundary propagates context automatically.
- Queues or background jobs need context carried in message metadata to preserve trace links.
- A process can handle many concurrent requests; never store trace context in global variables.
- Async tasks must maintain appropriate parent/link semantics.
- Context propagation must not expose sensitive data.
- A trace ID is not a credential or proof of identity.

When context is missing, traces fragment into disconnected pieces and end-to-end latency becomes hard to determine.

## 13. Event Tracing and Function-Level Instrumentation

Beyond request-level spans, tracing can capture system-level events such as syscalls, context switches, file accesses, network packet metadata, scheduler events, or module loads.

Event tracing helps investigate questions like:

- Which syscall is a thread blocked on?
- Which files or sockets did the process open?
- When do heavy context switches occur?
- How long did a request wait in a queue?
- Which module loaded right before a crash?
- When did I/O completion arrive?

Low-level event capture can generate massive data volumes. Filter by process, PID, thread, event type, duration threshold, or time window. Avoid enabling all events host-wide without checking storage and CPU budgets.

## 14. Measurement Cost: The Observer Effect

The **observer effect** occurs when measurement alters the subject being measured. In profiling and tracing, overhead can arise from:

- CPU to read clocks, capture stacks, and record events.
- Memory for buffers, metadata, and profile data.
- Lock/atomic contention inside the collector.
- Cache pollution and memory bandwidth usage.
- Context switches or wake-ups triggered by exporters.
- Serialization, compression, and network I/O.
- Disk writes and flushes.
- Stack unwinding, symbol lookups, and JIT metadata processing.

~~~mermaid
flowchart TD
    A["Enable profiling / tracing"]
    A --> C["CPU overhead"]
    A --> M["Memory and buffers"]
    A --> L["Lock / cache contention"]
    A --> I["I/O / export"]
    C --> O["Alters workload behavior"]
    M --> O
    L --> O
    I --> O
~~~

Overhead does more than slow an application down. It can change scheduling order, make race conditions harder to reproduce, or introduce new contention that masks or shifts bottlenecks.

## 15. Sources of Overhead in the Pipeline

An observability pipeline typically includes multiple steps:

1. Instrumentation or sampling trigger.
2. Reading timestamps, stacks, or hardware counters.
3. Writing data into thread-local or ring buffers.
4. Aggregating and normalizing events.
5. Symbolization or stack unwinding.
6. Serialization and compression.
7. Network export or file output.
8. Backend ingestion, indexing, and querying.

Each step may execute in the instrumented process, a sidecar, a collector, or the backend. If an exporter runs synchronously on request-handling threads, slow networking directly inflates request latency. If asynchronous buffers are used, buffers can fill and drop data.

Identify precisely which steps execute on the critical path and which are offloaded to the background.

## 16. Measuring Profiler and Tracer Overhead

Never assume zero overhead or trust a generic quoted figure. Measure the difference with observability enabled vs. disabled under identical conditions.

A basic procedure:

1. Run the baseline workload with profiling/tracing disabled.
2. Run the same workload with the tool enabled in the planned configuration.
3. Repeat multiple times while keeping warm-up/cache state equivalent.
4. Compare throughput, latency distribution, CPU, memory, and I/O.
5. Test multiple sampling rates or instrumentation levels.
6. Record dropped data counts and collector utilization.
7. Separate collection cost from export/analysis cost where possible.

A simple estimate of relative overhead:

~~~text
overhead_percent =
    (metric_enabled - metric_disabled)
    / metric_disabled * 100
~~~

This formula only fits metrics where larger values signify higher cost, such as CPU time or latency. For throughput, the interpretation reverses or a different metric is needed. Inspect distributions and run-to-run variance rather than relying on a single subtraction.

## 17. Baselines, Controls, and A/B Measurement

To evaluate observability tooling, use a control run and a treatment run:

- **Control:** workload running with telemetry disabled or at minimum level.
- **Treatment:** workload running with the profiler/tracer configuration under evaluation.

Keep inputs, concurrency, machine class, runtime flags, and other influencing factors constant. If possible, alternate run order to reduce bias from CPU temperature, caches, or background load.

Do not compare a morning run against a run during host overload and attribute the entire gap to profiler overhead. Repeat runs and check medians, percentiles, confidence intervals, or appropriate dispersion metrics.

In production, canary deployments or instance subsets with differing instrumentation can be used, accounting for traffic and routing differences.

## 18. Buffering, Event Loss, and Backpressure

Profilers and tracers usually buffer data before flushing. Bounded buffers limit memory usage but can overflow if producers generate events faster than collectors consume them.

Policies may include:

- Dropping new events.
- Dropping old events.
- Blocking the producer.
- Coalescing or sampling.
- Flushing in batches.
- Spilling to disk.
- Growing buffers within limits.
- Disabling an event group when exceeding budget.

Blocking the producer can severely distort measurements because instrumentation directly stalls the workload. Dropping events reduces perturbation, though profiles/traces may have missing data. Track metrics for buffer utilization, dropped events, flush latency, and export failures.

If traces are dropped, the backend may display a trace with missing spans. Never conclude a request bypassed a service simply because its span is absent.

## 19. Sampling in Distributed Tracing

Distributed tracing typically cannot record every request at high load. Sampling reduces stored trace volume.

Common approaches:

- **Head-based sampling:** decides whether to capture a trace at the start of a request.
- **Tail-based sampling:** decides after observing part or all of a trace, e.g., favoring errors or high latency.
- **Probabilistic sampling:** selects randomly by probability.
- **Rate-limited sampling:** caps traces per second.
- **Adaptive sampling:** adjusts rates based on load or conditions.

Head sampling is simple and lowers overhead early, but can miss slow or failing requests because the decision precedes the outcome. Tail sampling preserves more valuable traces, but requires buffering and state to await decisions, increasing memory and complexity.

Sampling policies must be consistent or carry explicit metadata so traces are analyzed accurately. Do not treat error ratios computed from sampled traces as whole-traffic rates without adjusting for sampling bias.

## 20. Sampling Profilers vs. Trace Sampling

Both use the word "sampling," yet they operate at different layers:

| Aspect | Sampling Profiler | Trace Sampling |
| --- | --- | --- |
| Selected target | Time points / threads / stack samples | Requests or traces |
| Objective | Estimate time/resource distribution | Reduce the number of fully recorded operations |
| Output unit | Stack samples, profile periods | Traces containing spans/events |
| Common bias | Sampling interval, stack visibility | Sampling policy, request mix |
| Primary overhead | Sample collection and stack processing | Context propagation, span recording, buffering/export |

Do not use trace sampling rates to infer CPU profiler sampling frequency. They govern separate mechanisms.

## 21. Hardware Performance Counters

CPUs and certain devices provide performance monitoring units (PMUs) to count hardware events such as cycles, instructions, cache misses, branch mispredictions, or memory stalls.

These counters help explain why a code region is slow: high cache misses, branch mispredictions, or elevated instruction counts.

Exercise caution:

- Counters are finite in number and may be multiplexed.
- Events can differ across CPU generations.
- Virtualization can restrict or virtualize PMUs.
- Counter-overflow sampling can suffer from skid.
- Counters do not always map straightforwardly to source lines.
- Some events have architecture-specific semantics.

Document the CPU model, counter events, tool configuration, and multiplexing behavior. Never compare raw counters across different CPU generations without checking event definitions.

## 22. Managed Runtimes, JIT, and Garbage Collectors

In managed runtimes, profilers must understand code that is JIT-compiled, inlined, deoptimized, or moved in memory. Stacks may contain managed frames, native frames, and runtime internals.

Issues include:

- Symbols or method names may exist only after JIT code generation.
- Inlining prevents stacks from matching source calls one-to-one.
- JIT tiering runs the same method across multiple machine-code versions.
- Garbage collection can create pauses or shift timing.
- Allocation profilers can raise per-allocation cost.
- Async/continuations can make physical call stacks differ from logical call chains.
- The runtime may require dedicated profiler APIs or diagnostic interfaces.

When reading profiles, distinguish source-level frames, JIT code frames, and runtime/internal frames. A managed profile lacking complete symbols can lump samples into raw addresses or stubs, leading to false conclusions.

## 23. Stack Unwinding and Symbolization

To group samples by function, profilers must reconstruct call stacks and map addresses to symbols.

Stack unwinding may rely on frame pointers, unwind metadata, or runtime hooks. It can fail if binaries lack symbol/unwind data, stacks are corrupted, JIT code changes, or the profiler lacks ABI support.

Symbolization requires debug symbols or a symbol server matching the exact binary. Using symbols from another build can yield wrong function names or source lines.

Store build IDs, module paths/hashes, debug symbol identities, and runtime versions alongside profiles. Do not discard symbol artifacts before concluding investigations for the corresponding release.

## 24. Flame Graphs and Reading Profiles

Flame graphs visualize stack samples by call path. Width usually represents sample count or weight; vertical position shows caller-callee relationships. Wide frames indicate call paths accounting for a large share of samples.

Distinguish among:

- **Inclusive cost:** cost of a function plus cost inside all callees.
- **Exclusive/self cost:** direct cost within the function itself, excluding callees.
- **Sample count:** number of observed samples.
- **Weight:** assigned sample weight, such as time or a counter value.

A wide frame does not automatically indicate a bug. It may be the application's primary work. Compare against business goals, baselines, and workloads.

A CPU flame graph also does not directly reflect wall-clock latency if requests spend most of their time waiting on I/O. Choose the right profile type.

## 25. Metrics Cost and Cardinality

Metrics are typically lighter than detailed traces yet still incur costs:

- Updating counters/histograms.
- Lock or atomic contention.
- Memory for time series.
- Serialization and export.
- Backend storage/indexing.
- Query costs and retention.

**Cardinality** explodes when a metric includes too many label combinations—for example, attaching user IDs, request IDs, or full URLs. This can multiply time series counts dramatically, exhausting memory and storage on both clients and backends.

Use bounded-value labels such as service, operation, or status class. Unique IDs belong in traces or logs when needed, never as unbounded metric labels.

## 26. Choosing Observability Levels by Environment

Observability intensity should fit the purpose and budget:

- **Development:** detailed instrumentation and extended profiles can locate hotspots.
- **Test/benchmark:** repeatable setups, clear baselines, and measured overhead.
- **Staging:** production-like verification, validating exporters and sampling policies.
- **Production:** favor sampling, bounded buffers, conditional triggers, and data limits.
- **Incident response:** temporarily elevate detail for specific processes/instances/operations, with time bounds and stop thresholds.

Avoid enabling full tracing or high-frequency stack sampling fleet-wide without checking impact. Test on canaries or a small slice of instances before expanding.

## 27. Continuous Profiling and Trigger-Based Profiling

**Continuous profiling** collects low-overhead profiles continuously or periodically to track trends over time and compare releases.

**Trigger-based profiling** starts only when a condition triggers—for example, latency exceeding a threshold, CPU spiking, unusual memory growth, or operator request.

Continuous profiling builds baselines and catches regressions, but requires retention, sampling rate, and storage management. Trigger-based profiling cuts routine data volume, yet may miss root causes preceding the trigger or fire when the system is already overloaded.

A combined strategy keeps lightweight continuous profiling running and increases detail within strict limits when anomalies are detected.

## 28. Security and Privacy of Profile Data

Profiles and traces can contain sensitive data:

- URLs, query parameters, or endpoints.
- User/tenant IDs.
- SQL statements or query metadata.
- File paths and internal module names.
- Function names, symbols, and source paths.
- Payloads, exception messages, or request attributes.
- Infrastructure topology and addresses.

Avoid logging payloads or secrets in spans/logs by default. Redact sensitive data, enforce access controls, set retention limits, encrypt data, and audit access. System-level profilers may also require elevated privileges; grant least privilege and restrict who can attach to processes.

Profiles can reveal internal product structure even without containing direct user data.

## 29. Safe Execution Profiling Workflow

1. Write down the specific measurement question and hypothesis.
2. Choose the signal type: CPU, wall, off-CPU, allocation, I/O, lock, trace, or metrics.
3. Select representative processes, workloads, and time windows.
4. Capture a baseline with tools disabled or at minimum level.
5. Choose the lowest sampling rate/instrumentation scope sufficient to answer the question.
6. Enable bounded buffers and define overflow policies.
7. Collect profiles/traces with build IDs, runtime versions, and configurations.
8. Monitor overhead, buffer utilization, dropped events, and collector health.
9. Repeat runs or use canary/control groups to quantify impact.
10. Analyze hotspots, critical paths, and wait states; cross-check metrics and logs.
11. Increase detail selectively if data is insufficient.
12. Disable or lower collection levels once sufficient evidence is gathered.
13. Store artifacts, symbols, and metadata for future reanalysis.
14. Redact and delete data per retention policies.

## 30. Pitfalls to Avoid

**"Profilers don't slow down the program."** False. Sampling, stack unwinding, instrumentation, and exporting all carry costs.

**"More samples always mean higher accuracy."** Not necessarily. Overhead, bias, or noise can increase without improving conclusions.

**"A CPU profile explains all latency."** False. I/O waits, locks, queues, and downstream delays require different data sources.

**"A flame graph tells you which function to optimize immediately."** False. You need context on workload, inclusive/self cost, and product goals.

**"Full tracing is always better than sampled tracing."** False. Volume and cost can become prohibitive; well-designed sampling enables production-scale observability.

**"A missing span means the operation didn't happen."** False. Trace sampling, drops, or propagation failures can cause missing spans.

**"Larger queues eliminate event loss."** False. Larger queues raise memory and latency; sustained producer overflow will still drop events.

**"Higher-cardinality metrics are always more useful."** False. Unbounded labels can overwhelm metrics infrastructure.

**"Profiles from two builds can be compared directly."** False if binaries, symbols, workloads, CPUs, or configurations differ without control.

**"Overhead is just CPU."** False. Memory, I/O, locks, caches, network, storage, and scheduling perturbation also matter.

**"Detailed profiling can stay on indefinitely."** False. Budgets, retention, access controls, and shutoff policies are required.

## 31. Takeaways

Profiling, tracing, metrics, and logging offer complementary views of execution behavior. Finding bottlenecks requires the right tool and workload. Trusting results requires measuring the cost imposed by observability tooling itself.

Remember:

1. **Start from the question:** identify whether CPU, wall time, waits, allocations, I/O, locks, or request paths need explanation.
2. **Choose the right method:** sampling is less intrusive in many cases; instrumentation yields fine detail at higher cost.
3. **Measure overhead:** compare control and treatment under equivalent workloads, repeat runs, and inspect distributions.
4. **Keep data interpretable:** attach build IDs, symbols, runtime versions, clock domains, and sampling policies to profiles.
5. **Manage buffers and sampling:** enforce bounds, track drop metrics, handle backpressure, and alert on collector issues.
6. **Combine multiple signals:** profiles locate hotspots, traces expose critical paths, metrics show trends, and logs provide context.
7. **Bound production collection:** design sampling, triggers, canaries, retention, and access controls explicitly.
8. **Do not mistake observability data for complete ground truth:** profiles are samples, traces can lose spans, metrics are aggregates, and logs record only what is instrumented.

A well-designed observability setup provides sufficient evidence to explain runtime behavior while keeping measurement overhead within an acceptable budget. Profile and trace collection should be engineered, tuned, and verified as part of general software operations, independent of any specific programming language.
