# Detecting Frequently Executed Code

In a large program, not every function or instruction sequence runs with the same frequency. Some execution paths only run at startup or when handling rare conditions; others execute thousands or millions of times during a workload. Frequently repeated code segments can heavily influence total CPU time, latency, and resource consumption. However, high frequency alone does not prove a segment is the bottleneck: a tiny function may be called many times while accounting for very little time, whereas a rare yet expensive operation can slow down an important request.

This lesson belongs to the **Code Optimization** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes** module. In this module, "runtime" refers to the runtime of programs and software in general, not belonging to any single programming language. This lesson explains how to detect hot code and hot paths using representative workloads, profiling, sampling, instrumentation, and execution data; how to read call counts, inclusive/exclusive time, and flame graphs; and how to distinguish frequently executed code from code that actually dominates performance.

After completing this lesson, you will be able to:

- Explain hot code, hot functions, hot loops, and hot paths.
- Distinguish execution frequency from total cost and impact on latency.
- Choose representative workloads and measurement scenarios.
- Distinguish sampling profilers, instrumentation profilers, tracing, and code coverage.
- Read call counts, sample counts, inclusive time, exclusive time, and flame graphs.
- Identify CPU-bound work, I/O-bound work, lock contention, and memory allocation costs.
- Understand the overhead, bias, and limitations of each measurement approach.
- Find hot paths in multithreaded programs or JIT-enabled runtimes.
- Prioritize optimizations based on data and verify results after changes.

## 1. What Are Hot Code and Hot Paths?

**Hot code** is code that is executed frequently or consumes a significant share of resources in the workload under consideration. A **hot path** is a sequence of operations across multiple steps that the program traverses frequently to complete an important task.

Related concepts:

- **Hot function:** a function or routine called many times or consuming substantial time.
- **Hot loop:** a loop running many iterations or consuming most of the time in a task.
- **Hot basic block:** a contiguous sequence of instructions with no mid-block branch entry, executed at high frequency.
- **Hot path:** a sequence of operations that frequently executes in a scenario, potentially spanning multiple modules.
- **Hot data path:** a common data-processing pipeline, such as parse, transform, filter, and serialize.

"Hot" is always tied to a specific workload and environment. Code that is hot during batch processing may not be hot in an interactive application; hot paths at peak hours may differ from those at low load.

### 1.1. Frequency Does Not Equal Cost

Suppose two code segments have the following numbers:

| Code Segment | Execution Count | Average Time per Call | Estimated Total Time |
|---|---:|---:|---:|
| A | 1,000,000 | 2 microseconds | 2 seconds |
| B | 100 | 15 milliseconds | 1.5 seconds |

Segment A executes far more frequently and accounts for slightly more total time. Yet B can cause significant latency for every request passing through it. If the goal is overall throughput, A may be worth examining first; if the goal is latency for a particular request, B may matter more.

Total cost can be estimated by:

\[
\text{Total cost} \approx \text{Execution count} \times \text{Average cost per call}
\]

This is an approximation. With concurrency, caching, batching, and overlapping I/O, you cannot always sum per-function times to deduce actual total system time.

### 1.2. Hot Paths Depend on the Optimization Question

Before profiling, define your objective:

- Increase throughput: find parts consuming high CPU or limiting completed operations.
- Reduce latency: find segments on the request's critical path.
- Reduce CPU: find parts with high CPU time or instruction counts.
- Reduce memory pressure: inspect allocation rates, object churn, and long-lived retained data.
- Reduce tail latency: investigate contention, pauses, queueing, and unusually slow operations.
- Reduce energy: identify unnecessary CPU/I/O activity and broken idle periods.

A segment with a high call count is not necessarily related to the metric you want to improve.

## 2. Why Measure Before Optimizing?

In real programs, time can be spent in many places:

- CPU computation.
- Waiting on file or network reads/writes.
- Waiting on locks or shared resources.
- Allocating and reclaiming memory.
- Copying, encoding/decoding, or parsing data.
- Scheduler overhead, context switches, or queues.
- Runtime pauses, JIT compilation, or garbage collection.

Reading source code alone is rarely enough to know what consumes the most time in a real workload. Code that looks complex may rarely run, while a short operation inside a loop can incur massive cost because it repeats continuously.

### 2.1. Intuition-Driven Optimization Often Fails

Common assumptions:

- The longest loop must be the bottleneck.
- Functions with many lines of code must be expensive.
- A system API call is always costlier than in-memory computation.
- The most frequently called function must consume the most CPU.
- Switching to a faster-looking algorithm will definitely improve end-to-end latency.

Profiling replaces assumptions with evidence. It does not choose the fix on its own, but points to where deeper investigation is needed.

### 2.2. Measuring a Baseline

Before making changes, save a comparable baseline:

- Workload and inputs.
- Binary version and configuration.
- Hardware and operating system environment.
- Number of workers/threads and concurrency level.
- Warm-up state if the runtime has JIT or caches.
- Throughput, latency percentiles, and resource usage.
- Necessary profiles or traces.

Without holding measurement conditions steady, differences after optimization may come from inputs, load, caches, or environment rather than code changes.

## 3. Choosing a Representative Workload

A profiler only describes what ran during the observation window. If the workload is unrepresentative, conclusions about hot code can also be wrong.

### 3.1. Workload Types to Consider

- **Typical workload:** common behavior under everyday conditions.
- **Peak workload:** high load or high request concurrency.
- **Large-input workload:** large datasets, many records, or large files.
- **Small-input/high-frequency workload:** many repeated small operations.
- **Cold-start workload:** freshly started process with cold caches.
- **Warm workload:** caches, connection pools, or JIT have stabilized.
- **Error/recovery workload:** retries, timeouts, reconnects, or fallbacks.
- **Long-running workload:** process runs long enough to expose memory growth and periodic work.

Not every measurement needs to cover all cases. Choose scenarios matching your objective and explicitly state the scope of conclusions.

### 3.2. Avoiding Artificial Workloads

A microbenchmark isolating a single function is useful for comparing two implementations, but it may omit:

- Overhead of calling across multiple layers.
- Data caching and locality.
- Allocation and garbage collection.
- Contention between workers.
- I/O and queueing.
- Interactions with dependencies.

Use microbenchmarks to answer narrow questions, then validate with an integrated workload close to reality.

### 3.3. Sufficient Duration and Samples

A short run may fail to observe:

- Rare code paths.
- JIT tiering or warm-up.
- Periodic background tasks.
- Garbage collection.
- Cache eviction.
- Load variation over time.

Measurement duration should be long enough to collect meaningful samples, yet not longer than necessary if the profiler adds noticeable overhead.

## 4. Ways to Detect Frequently Executed Code

There are several ways to gather execution data. Each answers a different type of question and carries different measurement costs.

| Measurement Method | Primary Data | Best Suited When |
|---|---|---|
| Sampling profiler | Stack or instruction samples at sampling intervals | Finding where CPU/time is spent in a workload |
| Instrumentation profiler | Call counts, entry/exit times, branch or block counts | Needing more exact counts within an instrumented scope |
| Runtime counters | Counters exposed by the runtime or application | Tracking allocations, GC, JIT, tasks, queues, or operations |
| Tracing | Timeline/spans of an operation or request | Finding latency, dependencies, and the critical path |
| Hardware performance counters | CPU cycles, instructions, cache misses, branch misses, and other hardware events | Analyzing root causes at the CPU/memory level |
| Coverage | Whether code executed or not | Verifying test coverage; does not directly measure cost |

A system can combine multiple approaches: sampling to find hot regions, tracing to understand request flow, and instrumentation to count a suspected section precisely.

## 5. Sampling Profilers

A **sampling profiler** captures execution state periodically or upon specific events. Samples can record the instruction pointer, call stack, thread, process, and metadata. After collecting enough samples, the tool aggregates where the CPU spent the most time.

### 5.1. Conceptual Overview

~~~mermaid
flowchart TD
    A["Program runs workload"] --> B["Profiler samples by period or event"]
    B --> C["Records instruction and call stack"]
    C --> D["Aggregates samples by function/module/thread"]
    D --> E["Hot functions / call tree table"]
    D --> F["Flame graph"]
    E --> G["Select regions to investigate"]
    F --> G
~~~

For example, the profiler samples every few milliseconds. If a function appears in many CPU samples, the CPU likely spent significant time inside that function or functions it called.

### 5.2. Sample Count Is an Estimate

Sampling does not count every invocation. A function called millions of times that takes very little time per call might not appear frequently in samples. A function called rarely that consumes heavy CPU per call can appear prominently.

Sample count generally estimates the proportion of CPU time during the measurement interval, not the exact invocation count.

### 5.3. Sampling Period and Resolution

- More frequent sampling detects short segments better but increases overhead and data volume.
- Less frequent sampling reduces overhead but can miss short or rare activity.
- Timer-based sampling can synchronize with periodic patterns and introduce bias.
- Hardware-event sampling fits questions about cycles/caches/branches, though it depends on the CPU and OS.

When a function appears in only a few samples, avoid drawing strong conclusions. Increase observation time or verify with another method.

### 5.4. CPU Sampling Does Not Fully Measure Wait Time

A thread waiting on network, disk, or a lock may not consume CPU and thus will not show up prominently in a CPU profile. If the objective is latency, use wall-clock profiling, tracing, or dedicated wait/queue time measurements.

## 6. Instrumentation Profilers and Execution Counters

**Instrumentation** inserts or attaches measurement code at functions, blocks, or events to observe. Every time execution passes the measurement point, the system can increment a counter, record a timestamp, or update a histogram.

### 6.1. Counting Invocations

Pseudocode:

~~~text
function process_record(record):
    counter.process_record_calls += 1
    ...
~~~

Counters indicate how many times execution passed the probe within the observation scope. If multiple threads update the same counter, synchronization or per-thread counters are needed; atomic increments can introduce contention and skew results.

### 6.2. Timing Each Invocation

~~~text
function process_record(record):
    start = monotonic_clock()
    result = do_processing(record)
    duration = monotonic_clock() - start
    histogram.process_record_duration.observe(duration)
    return result
~~~

This is pseudocode. A monotonic clock is suitable for measuring durations because it does not jump backward or forward due to system clock adjustments. Timing every invocation can incur substantial overhead; sampling, histograms, or batched aggregation can help.

### 6.3. Function Counts and Basic-Block Counts

Function counts show how often a function is called. Basic-block counts show how often a specific block or branch executes. The two datasets answer different questions:

- Is the function being called too many times?
- Which branch is chosen most often?
- How many iterations does the loop run on average?
- Is a fallback path firing more frequently than expected?

Block-level instrumentation carries higher overhead and complexity. Only instrument that deeply when the question requires that resolution.

### 6.4. Instrumentation Overhead

Recording timestamps, logging, or incrementing counters in a hot path can alter the hot path itself. You should:

- Use lightweight counters and batch/per-thread updates when appropriate.
- Avoid logging on every iteration.
- Sample instrumentation if event volume is very high.
- Compare results with instrumentation enabled vs. disabled.
- Limit collection scope and duration.

## 7. Runtime Counters and Telemetry

The runtime can expose counters for internal activities that a CPU profiler does not fully explain.

Examples:

- Allocation count and total bytes allocated.
- Allocation rate and object lifetimes.
- Garbage collection counts and pause durations.
- JIT compilation counts or code tier transitions.
- Enqueued, completed, or waiting task counts.
- Running, blocked, or runnable thread counts.
- Queue depth and wait times.
- Cache hits/misses and evictions.

These counters reveal which resources a hot path pressures, or where the runtime spends effort on background work.

### 7.1. Counting Allocations Differs from Counting CPU

A function may not consume much CPU in a profile yet allocate huge numbers of short-lived objects. The impact may surface later in garbage collection or allocator contention. Therefore, when suspecting memory pressure, inspect allocation profiles and object lifetimes alongside CPU profiles.

### 7.2. JIT and Tiered Execution

In a JIT-enabled runtime, the same function can execute in multiple code forms over time: interpreter, baseline code, or optimized code. Warm-up and tier transitions can make early profiles look different from steady-state profiles.

When measuring, note:

- Does the profile include startup/warm-up?
- Has the code reached its optimized tier?
- Was compilation active during the measurement window?
- Did workload shape changes trigger deoptimization or recompilation?

This is characteristic of certain runtimes, not a mandatory condition for every program.

## 8. Tracing: Viewing an Operation's Path

**Tracing** records events or spans with start/end timestamps to show which components an operation traverses and where time is spent.

Tracing is especially useful when:

- Requests cross multiple services.
- Tasks split into asynchronous steps.
- Latency is dominated by I/O or queue waits.
- You need to see which branch a specific request took.
- You need the critical path across parallel tasks.

### 8.1. Spans and Timelines

~~~text
Request
  ├─ Parse input             2 ms
  ├─ Read database          18 ms
  ├─ Fetch remote metadata  70 ms
  └─ Serialize response      4 ms
Total                        94 ms
~~~

In this example, fetching remote metadata takes most of the time. If the goal is reducing latency, that is likely the first area to investigate, even if the serialization function has a higher call count.

### 8.2. Traces and Profiles Complement Each Other

- Traces show how long an operation spent in each step and which dependencies lie on the critical path.
- CPU profiles show which functions/modules consumed CPU during the measurement window.
- Allocation profiles show where many objects/bytes were allocated.
- Queue metrics show wait times before workers began processing.

A trace might pinpoint a slow remote call while a CPU profile shows the process used almost no CPU during that time. Together, they distinguish a CPU bottleneck from a dependency bottleneck.

### 8.3. Trace Sampling

Tracing every request can consume significant storage and overhead. Systems can sample by percentage, prioritize errors or high latency, or use head/tail sampling. When traces are sampled, remember that an absent trace does not mean an operation never happened.

## 9. Code Coverage Is Not Profiling

Coverage indicates whether a line, branch, or function executed during tests. It helps evaluate test thoroughness, but does not tell you how many times code ran or how long it took.

| Tool/Data | Answers |
|---|---|
| Line/function coverage | Was the code executed at least once? |
| Branch coverage | Were the branches traversed? |
| Call counter | How many times was the probe crossed? |
| Sampling profile | What share of time did the CPU spend in a code region? |
| Wall-clock trace | At which step did the operation wait or spend time? |

One line of code can have 100% coverage while running only once at startup. Another line can have 100% coverage while running millions of times in a hot loop. Coverage does not distinguish between the two.

## 10. Reading Call Counts, Time, and Cost

When reading a profile, do not sort by a single column alone.

### 10.1. Call Count

Call count is the number of times a function or probe executed. It helps detect:

- Functions unexpectedly called inside a loop.
- Computations repeated unnecessarily.
- Repeated small lookups or parses.
- Callbacks/events emitted more often than expected.
- Retry or polling loops running too frequently.

Call count alone does not indicate how expensive each call is.

### 10.2. Self Time and Inclusive Time

- **Self time (exclusive time):** time attributed directly to the function itself, excluding time spent in callees.
- **Inclusive time:** time of the function plus time spent in functions called by it.

Example:

~~~text
handle_request        inclusive 100 ms
  parse_input         inclusive  10 ms
    decode_text       self        7 ms
  query_database      inclusive  70 ms
    wait_for_socket   self       65 ms
  build_response      self       20 ms
~~~

`handle_request` has a high inclusive time because it encompasses child steps. Summing inclusive times of parents and children double-counts time. When aggregating profiles, check whether the tool displays self or inclusive time.

### 10.3. Total Time and Average Time

For frequently called functions, examine all of:

- Invocation count.
- Total/self time.
- Average time.
- Percentiles if histograms are available.
- Variance or dispersion.

Averages can hide tail latency. A function that is normally fast but occasionally blocks for a long time may not stand out in averages yet degrade P99.

### 10.4. CPU Time and Wall-Clock Time

- **CPU time:** time the CPU actively spends running the thread/process code.
- **Wall-clock time:** real elapsed time from start to finish, including waits and scheduler delays.

If wall-clock time is high while CPU time is low, inspect I/O, locks, queues, the scheduler, and dependencies. If both are high, there may be heavy CPU computation or concurrent CPU work.

## 11. Flame Graphs and Call Trees

A flame graph visualizes stack samples. Each frame typically represents a function; horizontal width reflects sample count or weight proportion; vertical depth represents stack/call hierarchy. Exact conventions depend on the flame graph variant and tool.

### 11.1. Basic Reading

- Wider frames generally have more samples in the viewed profile.
- Narrower frames have fewer samples.
- Stacked frames represent caller/callee relationships according to the chart's direction; verify tool conventions.
- Wide plateaus help locate regions consuming significant CPU.
- Clicking a frame typically filters or zooms into related stacks.

The horizontal axis generally does not depict sequential time from left to right; it represents sample weight or stacks sorted alphabetically/by hierarchy.

### 11.2. A Flame Graph Is Not a Timeline

Flame graphs reveal proportions and stack structure, not necessarily chronological event order. To see whether a request waited before or after an operation, use a trace/timeline.

### 11.3. Call Trees

Call trees group data by caller/callee relationships. They help determine:

- Which caller invokes a function excessively.
- Whether a function is hot due to many callers or a single caller.
- Whether cost lies within the function itself or in its callees.
- Which call path to investigate first.

## 12. Distinguishing CPU-Bound, I/O-Bound, and Contention

Hot code is not always CPU-hot code.

| Symptom | Likely Cause | Data to Inspect |
|---|---|---|
| High CPU utilization, CPU samples concentrated in specific functions | CPU-bound | CPU profile, cycles, instructions |
| High wall time, low CPU time | I/O-bound or waiting | Traces, I/O latency, wait states |
| Many threads waiting on the same lock | Lock contention | Lock profile, blocked time, wait graph |
| Growing queue depth, idle or unevenly busy workers | Queue/scheduler bottleneck | Queue latency, runnable/blocked threads |
| High allocation rate, rising GC pauses | Memory/allocation pressure | Allocation profile, GC counters |
| High cache misses / branch misses | Memory hierarchy or branch behavior | Hardware counters |

### 12.1. Waiting Functions Appear in Wall-Clock Profiles

A function waiting on a socket can dominate wall-clock time while consuming virtually no CPU for most of that interval. Optimizing a CPU loop elsewhere will leave request latency unchanged because the network dependency has not changed.

### 12.2. Lock Contention Changes Cost

A critical section may be tiny under single-threaded execution yet cause long waits when multiple workers contend for the lock. Measure under representative concurrency, not solely in single-threaded benchmarks.

### 12.3. Queueing Can Add Heavy Latency Before Code Runs

If tasks sit in a queue for a long time, the processing function itself may be fast while requests remain slow. Measure enqueue time, dequeue time, and execution time separately.

## 13. Detecting Hot Loops and Redundant Work

A hot loop typically repeats the same group of operations many times. Look not only at iteration counts, but also at the work repeated inside.

Pseudocode example:

~~~text
for each item in items:
    config = load_config()
    rule = parse_rule(config)
    result = apply_rule(item, rule)
~~~

If `config` and `rule` do not vary per item, loading/parsing inside the loop may be redundant work. Still, verify semantics: `config` could change dynamically, `load_config` could have side effects, or parsing could depend on item state in some systems.

### 13.1. Signs Worth Investigating

- A small function has a call count roughly equal to item count multiplied by step count.
- Identical data is parsed/converted repeatedly.
- A linear lookup runs for every element.
- Temporary objects are created on every iteration.
- Loop-invariant computation stays inside the loop.
- A fallback branch designed to be rare triggers on most inputs.

### 13.2. Measuring Iteration Counts

You can measure:

- Loop entry counts.
- Total iterations.
- Iteration distribution per request.
- Execution counts per branch.
- Average and percentile time per iteration.

Counters must avoid introducing contention. Per-thread counting aggregated afterward works well if real-time observation is not required.

## 14. Hot Paths in Multithreaded Programs

In multithreaded programs, aggregated data can hide differences between threads.

Examples:

- One worker handles most requests.
- One thread suffers lock contention.
- One CPU core saturates while other cores remain idle.
- A group of threads blocks waiting on the same dependency.
- A queue has a slower consumer than producer.

### 14.1. Inspecting by Process, Thread, and Core

When possible, profiles should show:

- Process/module.
- Thread or task.
- CPU core.
- Call stack.
- Context switches and runnable/blocked state.

A function may consume 40% of total CPU yet be hot on only one thread. Conversely, a small per-thread cost can add up to high aggregate cost.

### 14.2. Per-Thread Counters

Shared counters may require atomic operations or locks. As thread count rises, the counter itself can become a contention point. Per-thread counters or local aggregation reduce measurement impact and can be summed when read.

### 14.3. Work Stealing and Task Migration

In runtimes with task schedulers, tasks can migrate across worker threads. Thread-local state does not necessarily represent a single task end-to-end. When analyzing task-level hot paths, use task/trace context rather than relying solely on thread IDs.

## 15. Choosing the Right Profiling Tools

No single profiler answers every question. Select tools by layer:

| Observation Layer | Tool Type | Questions Answered |
|---|---|---|
| Process/OS | System profiler, performance recorder | Which process uses CPU, which thread waits, which syscalls appear? |
| CPU/hardware | Hardware-counter profiler | Are there high cache misses, branch misses, or instruction counts? |
| Runtime | Runtime profiler/counters | Which JIT, GC, allocation, scheduler, or task activity stands out? |
| Application | Instrumentation and application metrics | Which operations run most often, how long do they take, what errors occur? |
| Distributed system | Tracing platform | Which services does a request traverse, and where does it wait? |

Specific tool names depend on the OS, runtime, and architecture. For example, a system might use a built-in runtime profiler, an OS performance tool, or a standardized trace collector. Verify symbol resolution, stack unwinding support, and collection permissions in the target environment.

### 15.1. Symbols and Debug Information

If a profiler shows only raw addresses or unclear symbol names, pinpointing hot functions becomes difficult. Keep matching symbol/debug information for the running binary.

In optimized binaries, compilers may inline or transform functions; profiles may display inlined frames, merged symbols, or generated code. Do not assume profile names always map one-to-one to source functions.

### 15.2. Permissions and Environmental Impact

Some tools require elevated privileges to collect hardware events, kernel stacks, or data from other processes. In production, follow operational policies and cap overhead, sensitive data exposure, and capture duration.

## 16. Bias and Limitations of Measurement Data

Profilers provide evidence, not a flawless snapshot of every execution.

### 16.1. Observer Effect

Measurement itself can alter the program:

- Instrumentation adds instructions.
- Logging generates I/O and locks.
- Frequent sampling increases interrupt/collection overhead.
- Stack capture and symbolization consume CPU.
- Trace propagation adds metadata and allocations.

Measure tool overhead and collect only the detail required.

### 16.2. Sampling Bias

If the sampling interval aligns with a periodic task, the profiler may sample in lockstep and over- or under-represent certain activities. Try different durations, frequencies, or independent measurement methods to cross-check.

### 16.3. Workload Bias

A profile reflects only the observed inputs, traffic mix, cache state, concurrency, and timing. Do not generalize a profile from a small test into conclusions for every production workload.

### 16.4. Optimization and Inlining

Compilers/JITs can inline, specialize, vectorize, or eliminate code. A source function may no longer exist as an independent frame in the binary. Read profiles in light of the executed code and understand how symbols map back to source.

### 16.5. Statistics and Confidence

A small difference in a single run can simply be noise. You should:

- Repeat measurements.
- Keep workload and environment consistent.
- Compare distributions rather than single averages.
- Record sample counts and capture durations.
- Inspect run-to-run variance.
- Verify that observed changes exceed background noise.

## 17. Practical Workflow for Finding Hot Code

A workflow applicable across many types of programs:

1. **Define the goal:** latency, throughput, CPU, memory, startup, or energy.
2. **Choose a workload:** representative of the inputs and concurrency to optimize.
3. **Measure baseline:** save results, binary version, config, and environment.
4. **Select a profiler:** sampling for CPU hotspots; tracing for latency; counters for frequency/allocation/queues; instrumentation when exact counts are needed.
5. **Collect the profile:** run long enough and document warm-up, cache state, and scope.
6. **Identify prominent regions:** rank by self time, total cost, call count, allocations, or latency depending on the goal.
7. **Expand call paths:** examine callers/callees, threads, dependencies, and associated data.
8. **Form a hypothesis:** explain why the region is hot and which change could reduce cost.
9. **Test a small change:** preserve semantics and add correctness tests.
10. **Re-measure:** compare on the same workload across both target and secondary metrics.
11. **Check trade-offs:** memory, startup, tail latency, concurrency, and maintainability.
12. **Record outcomes:** archive profiles, baselines, changes, and applicability scope.

### 17.1. Workflow Diagram

~~~mermaid
flowchart TD
    A["Choose performance goal"] --> B["Build representative workload"]
    B --> C["Measure baseline"]
    C --> D["Select sampling / tracing / counters"]
    D --> E["Collect profile"]
    E --> F["Identify hot path"]
    F --> G["Inspect callers, cost, and root cause"]
    G --> H["Propose change"]
    H --> I["Run correctness tests"]
    I --> J["Re-measure same workload"]
    J --> K{"Consistent improvement?"}
    K -- "Yes" --> L["Document and monitor"]
    K -- "No" --> F
~~~

## 18. Prioritizing Code Segments to Optimize

When you have a list of hot regions, prioritize them by objective and feasibility of improvement.

### 18.1. A Ranking Approach

Evaluate each region by:

- Share of relevant total CPU time or wall-clock time.
- Execution count.
- Cost per execution.
- Impact on critical path and P95/P99.
- Number of workloads affected.
- Feasibility of changing without breaking semantics.
- Risk of increasing memory, contention, or complexity.

### 18.2. Amdahl's Law and Improvement Limits

If a segment accounts for a small share of total time, optimizing even aggressively yields limited overall improvement.

\[
\text{Total speedup} = \frac{1}{(1-p)+\frac{p}{s}}
\]

Where:

- \(p\) is the fraction of time that can be optimized.
- \(s\) is the speedup factor of that segment.

For example, if a segment takes 20% of total time and is sped up 2x, total speedup is only about 1.11x. Finding the segment that accounts for a large share matters far more than making a minor function dramatically faster.

### 18.3. Do Not Optimize Call Counts Without Reducing Cost

Reducing call counts may yield no improvement if:

- The function was already very cheap.
- The cost simply shifted elsewhere.
- Cache/memory footprint increased.
- The change sacrificed concurrency.
- The result must be recomputed at another layer.

After optimizing, measure the total cost of the operation and related metrics.

## 19. Comprehensive Example: Finding the Hot Path in Request Processing

A service handles requests by parsing payloads, looking up configuration, querying a database, and serializing responses.

### 19.1. Initial Observations

Metrics show high CPU as throughput rises. A sampling profile records:

| Region | CPU Sample Share |
|---|---:|
| Parse and validate payload | 28% |
| Configuration lookup | 24% |
| Serialize response | 18% |
| Database client processing | 12% |
| Runtime/GC and other | 18% |

These are illustrative percentages, not measurements from a real system.

### 19.2. Expanding the Lookup Path

The call tree reveals configuration lookup is called once per item in a request. In practice, configuration does not change during a request. This suggests taking a single snapshot and reusing it.

Before changing the code, verify:

- Can configuration reload mid-request?
- Does a snapshot have consistent semantics?
- Does lookup have side effects or per-item permissions?
- Does caching increase memory or introduce stale data?

### 19.3. Verification

After the change, re-measure with the same workload:

- Lookups per request dropped.
- CPU samples in lookup dropped.
- Throughput increased.
- P95/P99 did not regress.
- Memory usage and config freshness stayed within bounds.

Looking solely at a CPU profile without checking memory or freshness could miss important trade-offs.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "The most frequently called function is always the bottleneck." | You must consider per-call cost and the performance objective. |
| "Sample count equals call count." | Sampling estimates time proportion; instrumentation counts invocations within the measured scope. |
| "A CPU profile explains all latency." | CPU profiles do not fully capture I/O, lock, or queue wait times. |
| "High coverage means you know the hot code." | Coverage only indicates whether code ran, not frequency or cost. |
| "A flame graph is a timeline." | It typically depicts stack sample weights, not chronological order. |
| "Inclusive times of functions can be summed." | Caller inclusive time includes callee time, so summing double-counts. |
| "A microbenchmark represents production." | It isolates one case; validate with integrated workloads. |
| "More detailed instrumentation is always better." | Overly dense probes can alter the hot path and add overhead. |
| "One run is enough to conclude." | Repeat runs and inspect noise, sample count, and result distribution. |
| "Hot paths are identical at every load." | Inputs, concurrency, caches, and runtime state can shift hot paths. |
| "A hot function must always be rewritten." | The cause may be excessive calls by callers, data shapes, locks, or dependencies. |
| "Optimizing CPU always lowers latency." | Requests may be limited by I/O, queues, or other dependencies. |
| "Function names in profiles always match source." | Inlining, optimizations, and generated code can alter mappings. |

## 21. Takeaways and Application

When detecting frequently executed code, ask yourself:

1. **What is the goal?** Reduce CPU, latency, memory, or startup, or raise throughput?
2. **Is the workload representative?** Do inputs, concurrency, warm-up, and cache state match the target environment?
3. **What is being measured?** Call counts, CPU samples, wall-clock time, allocations, queues, or I/O waits?
4. **What overhead does the tool add?** Do sampling, instrumentation, or tracing alter behavior?
5. **Is the segment genuinely expensive?** What do execution counts, self time, inclusive time, and per-call cost tell you?
6. **Which callers and dependencies are involved?** Is the function hot on its own, due to repeated calls in a loop, or due to waiting on another component?
7. **Are results stable?** Do repeated measurements show the same trend beyond background noise?
8. **What trade-offs follow the change?** Were memory, tail latency, concurrency, startup, and correctness checked?

**Hot code** is code executed frequently or consuming a significant portion of resources under a workload. Sampling locates where the CPU spends time; instrumentation and counters count invocations and iterations; tracing reveals latency along an operation's path; runtime and hardware counters explain other cost dimensions. Combining the right data identifies hot paths worth investigating rather than optimizing by intuition.

In **RUNTIME_FUNDAMENTALS**, detecting frequently executed code is the first step toward evidence-based optimization. Runtimes and programs operate across many threads, processes, devices, and workloads; therefore, measure under representative conditions, understand profiler limitations, and verify end-to-end improvements after each change—independently of any programming language.
