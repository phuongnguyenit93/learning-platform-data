# Reading Call Trees, Hot Spots, and Flame Graphs

When a program uses high CPU or responds slowly, the key question is not only **how much resource was consumed**, but also **where in the execution flow that work occurs**. One function may consume substantial CPU on its own; another may merely call many expensive child functions; an operation may spend most of its time waiting on I/O or locks even while CPU utilization stays low. Looking at a single aggregate metric makes it easy to optimize in the wrong place.

Profilers collect active stacks or execution events and aggregate them into **call trees**, **call graphs**, and visualizations such as **flame graphs**. These tools reveal paths through functions, self cost, cost inclusive of child calls, and the branches accounting for the largest share of the measured workload.

Remember that a flame graph is not a timeline along the horizontal axis. Width usually represents sample count or accumulated weight of stacks; the vertical axis represents caller/callee relationships. Reading it properly depends on the profile type, measurement unit, sampling policy, and how the tool handles frames. A CPU flame graph does not on its own explain latency caused by network, disk, or queue wait.

This lesson belongs to the **Performance** chapter of **RUNTIME_FUNDAMENTALS**: understanding program and software runtimes in general, without tying to a single programming language. The focus is reading call trees, locating hot spots, and interpreting flame graphs to pinpoint where to investigate or optimize based on evidence.

## Learning objectives

After this lesson, learners can:

1. Explain call stacks, call trees, and call graphs.
2. Distinguish self cost from inclusive cost.
3. Understand how sampling and instrumentation profilers collect data.
4. Identify hot spots by CPU time, wall time, allocation, or blocking.
5. Read the horizontal axis, vertical axis, and frame width on a flame graph.
6. Distinguish flame graphs, inverted flame graphs, and icicle graphs.
7. Interpret recursion, inline frames, native frames, and async boundaries.
8. Select the right profile for CPU-bound, I/O-bound, or contention symptoms.
9. Recognize sampling bias, overhead, missing frames, and workload-induced skew.
10. Use flame graphs to form hypotheses and verify them through controlled measurements.
11. Compare before/after profiles without confusing workload differences for performance improvements.
12. Present conclusions alongside profile scope, units, and limitations.

## 1. From call stack to call tree

A **call stack** is the sequence of active frames at a given moment. Each frame represents a call or execution context holding information needed to continue or return to its caller. A stack sample captures part or all of this chain at sampling time.

For example, a request passing through layers:

```text
handle_request
  -> route_request
     -> load_document
        -> read_from_store
           -> decode_record
```

If a profiler samples while the CPU is executing **decode_record**, the stack sample can record the entire path from the root function to the current frame. Aggregating many samples forms a structure showing which execution paths appear frequently.

### 1.1. Call tree

A **call tree** represents parent-child relationships as a tree starting from a root or entry point. A node represents a function/frame in a specific calling context; child nodes are functions called from the parent node.

One function can appear multiple times in a call tree if invoked by different callers or along different call paths. Thus, a call tree preserves call-path context.

### 1.2. Call graph

A **call graph** represents calling relationships between functions as a graph. A node is a function; an edge indicates one function can call another. Call graphs can be built statically from code or dynamically from profiles.

Unlike a call tree, a call graph can contain cycles due to recursion or mutual recursion. A single function can have multiple callers and multiple callees.

### 1.3. Static and dynamic call graphs

- **Static call graph:** inferred from source code, symbols, or bytecode without observing a specific run. It may include call paths never reached in real workloads and miss dynamically resolved targets.
- **Dynamic call graph:** records calling relationships observed during a run or set of workloads. It reflects observed behavior but does not prove unrecorded paths cannot happen.

Flame graphs are typically constructed from stack samples or dynamic profile data, not from every theoretically possible call in the program.

### 1.4. An example call tree

```text
service_entry
├── parse_request
│   ├── decode_header
│   └── validate_payload
└── execute_operation
    ├── lookup_record
    │   └── query_store
    └── format_response
```

This tree shows call paths and nested structure. Looking at the tree shape alone is insufficient to know which node costs the most time; quantitative metrics such as sample count, CPU time, wall time, or allocation must be attached.

## 2. Self cost and inclusive cost

The two most important concepts when reading call trees are **self cost** and **inclusive cost**.

- **Self cost** (also called exclusive cost): cost attributed directly to that function/frame, excluding the cost of child functions.
- **Inclusive cost** (also called cumulative cost): cost of the function/frame plus all execution beneath it in the call path.

### 2.1. Cost calculation example

Suppose a profile records the following costs:

| Function | Self cost | Inclusive cost |
| --- | ---: | ---: |
| handle_request | 5 ms | 100 ms |
| parse_request | 15 ms | 25 ms |
| execute_operation | 10 ms | 70 ms |
| query_store | 40 ms | 40 ms |
| format_response | 5 ms | 20 ms |

`handle_request` has a large inclusive cost because it spans the whole request, but a small self cost. `query_store` has a large self cost, making it a direct hot spot candidate. `execute_operation` has a high inclusive cost, showing this branch accounts for most of the request even though the function's own direct cost is modest.

### 2.2. When to check self cost

Self cost helps answer:
- Which function directly consumes the most CPU?
- Which code region performs heavy computation?
- Which function allocates many objects or buffers?
- Which function holds a lock or performs direct work for a long time?

If you want to optimize an expensive CPU loop or transformation, self cost is usually a good starting point.

### 2.3. When to check inclusive cost

Inclusive cost helps answer:
- Which processing branch accounts for most of the work?
- Which entry point leads to expensive activity?
- Is a wrapper function triggering an expensive dependency?
- Which branch should be broken down for further investigation?

Do not optimize a wrapper merely because its inclusive cost is high if most of the cost resides in the callees it invokes.

### 2.4. Do not arbitrarily sum inclusive costs across nodes

In a call tree, a parent's inclusive cost already includes its children's costs. Adding a parent's and child's inclusive costs double counts. When summing across the whole program, understand how the tool aggregates by root, thread, sample, or event.

### 2.5. Cost units must be explicit

Cost can be CPU samples or CPU time, wall-clock samples or elapsed time, allocation bytes/count, lock wait or blocked time, call count, or specific event count.

A node with 30% of CPU samples does not mean it accounts for 30% of request wall-clock latency. Always verify the profile type and units before interpreting.

## 3. Sampling profilers and instrumentation profilers

Call trees and flame graphs are typically built from two data collection families.

### 3.1. Sampling

A sampling profiler periodically observes execution state, usually the stacks of running threads or threads in tracked states. Each sample contributes weight to the frames appearing on the stack.

Advantages:
- Can measure large programs without instrumenting every function.
- Overhead is generally lower than dense instrumentation.
- Can observe compiled code, native code, and runtime internals if supported by the profiler.

Limitations:
- Statistical sample, not a log of every call.
- Short or rare functions may be missed.
- Results depend on sampling interval, trigger event, and how the profiler captures stacks.
- Sampling can introduce bias if sampling frequency synchronizes with execution patterns.

### 3.2. Instrumentation

Instrumentation inserts counters or hooks at function entry/exit, call sites, or events:
- Counting invocations.
- Recording start/end timestamps.
- Measuring allocations at allocation sites.
- Recording lock or I/O events.
- Tracking transitions between states.

The advantage is capturing per-function or per-event detail. The drawback is potentially significant overhead, altered timing, added locks/branches, and cache interference.

### 3.3. Sampling vs. instrumentation differences

| Criterion | Sampling | Instrumentation |
| --- | --- | --- |
| Collection method | Samples at instants/events. | Records when code/events execute. |
| Detail | Statistical estimate. | Can detail every call/event. |
| Overhead | Usually lower, depending on profiler. | Can be high with dense instrumentation. |
| Short functions | Can miss them. | Can count them if hooks cover them. |
| Timing distortion | Possible sampling bias. | Hooks can significantly distort timing. |
| Best suited for | Finding hot paths in large workloads. | Investigating specific call counts or events. |

Neither approach is universally superior. You can use sampling to locate areas of interest, then narrow instrumentation to validate hypotheses.

### 3.4. Sampling interval and resolution

Shorter intervals increase sample count and can distinguish short functions, but raise overhead and data size. Longer intervals reduce overhead but can miss brief activity or yield noisier results.

Do not compare two profiles with different sampling configurations without noting the difference.

## 4. What is a hot spot?

A **hot spot** is a function, call path, or code region accounting for a significant share of a given cost or workload. A hot spot is not necessarily the function with the highest call count; it may be called rarely yet be very expensive each time.

### 4.1. Types of hot spots

- CPU hot spot: consumes heavy CPU time.
- Allocation hot spot: creates many objects or allocated bytes.
- Lock/contention hot spot: generates substantial lock wait time.
- Blocking hot spot: waits on I/O, conditions, or resources.
- Wall-time hot spot: occupies significant elapsed time in an operation.
- Call-count hot spot: invoked very frequently, even if cheap per call.

### 4.2. Frequency and cost per call

A function can be hot because it is called very frequently at low cost, called rarely at high cost per call, sits inside a loop or retry path, serves as a shared callee across many paths, or blocks multiple threads/holds resources for long periods.

Inspect call count, self cost, inclusive cost, and cost per call if the profiler provides them.

### 4.3. Hot spots depend on the workload

A function hot in a benchmark may not be hot in production. Workloads differing in input size, request mix, cache hits, concurrency, or dependencies can reorder hot spots.

When stating conclusions, always record the workload and profiling window. One profile does not represent every scenario.

### 4.4. A hot spot is not automatically the place to optimize

A function consuming high CPU may already be close to optimal. Optimizing it could be hard or risky, while another branch might cut more latency with a smaller change.

Prioritization should consider cost share, potential reduction, affected requests/jobs, correctness risk, memory/latency/throughput impact, and implementation/maintenance cost.

## 5. Flame graph structure

A **flame graph** visualizes a stack profile using stacked rectangular blocks. It helps identify execution branches accounting for many samples or high weight.

### 5.1. Horizontal axis

The horizontal axis represents the total weight of aggregated stacks, usually sample count or event weight. A wider box means that branch appeared in more samples or carries greater weight under the profile type.

The horizontal axis generally does not represent elapsed time. Whether a box appears on the left or right does not indicate it ran earlier or later.

### 5.2. Vertical axis

The vertical axis represents call stack depth:
- Frames near the root sit at the bottom.
- Callers sit below callees.
- Deeper frames stack higher up.
- A tall stack shows a deep call path, not necessarily a slower one.

### 5.3. Frame width

Frame width reflects the sample count/weight associated with that frame in the flame graph context. A parent is typically as wide as the sum of its child branches plus its own self weight, depending on graph construction.

A wide frame indicates it appears in many stack samples or holds significant weight. It does not directly indicate how many times the function was called if the profile does not count invocations.

### 5.4. Color

Color is typically used for grouping or visual contrast, depending on the tool. In traditional flame graphs, color usually does not encode heat intensity; width is the primary weight indicator.

Some tools use palettes to categorize modules, runtime, state, or frame types. Check the tool's legend before interpreting colors.

### 5.5. Illustrative flame graph

```mermaid
flowchart BT
    A["request_handler<br/>100 units"] --> B["parse<br/>25 units"]
    A --> C["execute<br/>70 units"]
    C --> D["query_store<br/>40 units"]
    C --> E["format<br/>20 units"]
```

The diagram above illustrates conceptual relationships and weights, not a proportional flame graph. In a real flame graph, each frame is drawn as a box whose width matches sample/weight; siblings sit side by side along the horizontal axis.

### 5.6. Reading bottom-up and top-down

- Read bottom-up to identify which entry/caller leads to a hot branch.
- Read top-down to drill into callees and locate where cost is generated.
- Select a block to inspect the full stack path.
- Compare self and inclusive cost to determine whether the function directly or its child call branch generates the cost.

### 5.7. Do not read a flame graph like a timeline

A flame graph is not a waterfall chart. Two adjacent blocks did not necessarily execute sequentially; they may represent distinct stack samples. Horizontal ordering is usually alphabetical or sorted to group stacks, not start/end timestamps.

To inspect event ordering or latency over time, use a trace timeline or event timeline.

## 6. Flame graph, inverted flame graph, and icicle graph

Some tools offer multiple orientations for displaying stack profiles.

### 6.1. Standard flame graph

Root/caller at the bottom, callees above. It highlights deep call branches rising from entry paths.

### 6.2. Inverted flame graph

An inverted flame graph flips the stack so deep or leaf frames sit near the base, depending on the tool. This layout helps identify functions appearing across many different stacks or focus on where cost is consumed.

Read the tool's legend and conventions because "inverted" can be implemented differently.

### 6.3. Icicle graph

An icicle graph flips the standard flame graph vertically: root at the top, stacks growing downward. It carries the same stack relationships while reversing visual direction.

### 6.4. Flame graphs vs. trace flame charts

Some interfaces call a time-based span chart a flame chart. It may show duration along the horizontal axis or an event timeline. This differs from a stack-sampling flame graph, where horizontal width represents sample weight rather than elapsed time.

Do not confuse a profiler flame graph with a distributed trace flame chart.

## 7. Finding hot spots by reading a flame graph

A practical workflow starts from wide regions, expands call paths, and checks cost types.

### 7.1. Step 1: confirm profile type

Before reading:
- Is it a CPU, wall-clock, allocation, lock, or I/O profile?
- Is the unit samples, bytes, counts, or duration?
- Which threads/processes was the profile taken from?
- What time window and workload?
- What was the sampling or instrumentation policy?

If it is a CPU profile, wide regions relate to CPU samples. If it is an allocation profile, wide regions point to where objects are created rather than where CPU is spent.

### 7.2. Step 2: find wide branches

Look for boxes or branches taking a large share. A wide branch near the root can encompass many activities. Drill down to see which callees generate most of the cost.

### 7.3. Step 3: separate self and child cost

If a parent is wide while its self cost is small, explore child branches. If a leaf frame has a large self cost, that code region may directly consume the resource.

If the tool displays only inclusive widths, check the function statistics table or self-time view to avoid blaming a parent for child costs.

### 7.4. Step 4: check call count and cost per call

A function with many samples might be called excessively. Another might be called rarely yet take a long time per call. The two cases call for different strategies:
- Reduce call frequency or batch operations.
- Reduce cost per call.
- Cache results if semantics permit.
- Eliminate duplicate work or redundant copies.
- Reduce contention or blocking.

### 7.5. Step 5: expand to context

Check which callers invoke the function, which inputs make the path hot, whether retries or loops exist, whether multiple threads traverse the path simultaneously, which dependency/runtime events coincide, and whether the hot spot appears across all instances.

### 7.6. Step 6: form testable hypotheses

Examples:
- The parser allocates too many intermediate objects.
- A formatter invokes regex repeatedly.
- Connection pool lookups consume significant CPU.
- A retry loop calls a dependency excessively.
- A lock is held too long.
- A function is frequently inlined or deoptimized.

Each hypothesis should predict an observable signal and a measurement capable of refuting it.

## 8. Choosing a profile type by symptom

A flame graph is useful only if the profile measures the resource actually causing the issue.

### 8.1. CPU profile

A CPU profile fits when CPU utilization is high, throughput fails to scale with CPU, requests are slow and appear CPU-bound, or you need to find hot functions/CPU-heavy loops.

CPU profiles do not fully measure time threads spend blocked or waiting on the network.

### 8.2. Wall-clock profile

A wall-clock profile measures elapsed time or samples thread stacks regardless of running or waiting state, depending on the profiler. It exposes lock wait, I/O wait, scheduler delay, sleep/timer wait, and dependency calls.

Check whether the tool distinguishes running, runnable, and blocked states. Total wall time can exceed CPU time manyfold when threads wait.

### 8.3. Allocation profile

An allocation profile locates heavy object creation, buffer copying, temporary objects, allocation sites causing GC pressure, and high-overhead data structures.

An allocation hot spot is not necessarily a memory leak. Identifying leaks requires checking live objects over time, retaining paths, and heap snapshots.

### 8.4. Lock/contention profile

This profile identifies heavily contended locks, long lock hold times, threads competing for shared resources, hot mutexes or critical sections, and blocking synchronization.

Functions appearing in a contention profile may consume little CPU while severely limiting concurrency.

### 8.5. I/O and event profile

An I/O profile or event profile can capture file operations, network calls, system calls, context switches, or runtime events. It helps uncover wait sources or off-CPU overhead.

Not every profiler generates flame graphs for every event. You may need to combine trace timelines, event tables, and flame graphs.

### 8.6. Choosing a profile by symptom

| Symptom | Suitable starting profile | Question to answer |
| --- | --- | --- |
| High CPU | CPU profile | Which function/call path consumes CPU? |
| High latency, low CPU | Wall/blocked/trace profile | Where are threads waiting? |
| Growing memory | Allocation and heap profile | Where are allocations occurring, and what stays alive? |
| Throughput drops as concurrency rises | Lock/contention and scheduler profile | Where are threads contending or starved? |
| Slow I/O | I/O, trace, and wall profile | At which step is it waiting on disk/network/pool? |
| Slow startup | Startup trace/profile | Is loading, verification, JIT, or initialization taking time? |

## 9. Recursion, inline frames, and native frames

A flame graph may not mirror source code structure directly. Compilers, JITs, and runtimes can alter how frames appear.

### 9.1. Recursion

When a function calls itself, the call stack can hold multiple frames with the same name. A call tree displays each occurrence at a different depth. A call graph can represent recursion as a cycle.

When aggregating profiles, tools may collapse adjacent frames with the same symbol or retain each depth. Know how your tool handles recursion so you do not mistake a recursive function for distinct functions.

### 9.2. Mutual recursion

Function A calling B and B calling A creates a cycle. Naive inclusive cost aggregation can double count. Tools generally require special recursion/cycle handling in call graphs.

### 9.3. Inlining

Compilers can inline a function, embedding the callee's body into the caller and removing the physical call boundary. Profilers may show only the caller, use inline metadata to reconstruct inline frames, or display inlined symbols as logical frames despite no separate physical frame.

If inline metadata is missing, a hot function can get folded into its caller, affecting attribution back to source functions.

### 9.4. Native and runtime frames

A stack can traverse application code, runtime/VM code, native libraries, system call boundaries, and kernel frames if the profiler has permission/support.

If symbols or debug information are missing, parts of a stack may appear as raw addresses or unknown frames. Do not assume unknown frames are unimportant; they could be a library or runtime doing the bulk of the work.

### 9.5. Async boundaries

In asynchronous models, an operation may pause and resume on another thread. The physical call stack at sample time may not hold the entire logical call chain.

Some runtimes provide async-aware profilers or trace contexts to link continuations/tasks. Otherwise, the flame graph may show only scheduler/worker callbacks without the originating request.

### 9.6. Tail calls and frame elision

Compilers/runtimes may eliminate frames during tail calls or stack optimizations. Thus, stack traces do not always preserve every source-level call. Understand compiler modes, optimizations, and profiler unwinding behavior.

## 10. Thread, process, and aggregated profiles

Profiles can be collected per thread, per process, or system-wide.

### 10.1. Per-thread profile

Useful when a single worker or event loop is hot, a thread is blocked, you need to compare thread roles, or you are investigating lock contention/thread starvation.

### 10.2. Process-wide profile

Merging multiple threads shows the overall workload, but can mask differences between CPU-bound workers, blocked event loop threads, background maintenance, GC/JIT threads, and threads waiting on dependencies.

Preserve the ability to filter by thread name/role or state if the tool supports it.

### 10.3. System-wide profile

A system-wide profile reveals the kernel, other processes, and scheduler activity. It is useful when suspecting contention or resource competition outside the process, though it requires appropriate permissions and tools.

### 10.4. Aggregating across multiple instances

Merging profiles across instances highlights common hot paths, though it can hide an anomalous instance. Compare per-instance profiles, version/config generations, workload cohorts, and fleet-wide totals.

Do not merge profiles with differing sampling rates, durations, or workloads without normalization.

## 11. Flame graph diffs and before/after comparisons

A single flame graph shows cost distribution during one measurement. A diff flame graph compares two compatible profiles to show which regions grew or shrank.

### 11.1. Comparison prerequisites

Before diffing, ensure identical profile type and units, identical sampling/instrumentation policy, equivalent workload, sufficient measurement duration, matching or documented artifact/runtime/config, matching thread/process scope, and consistent warm-up/background activity.

If one profile ran for 10 seconds and another for 10 minutes, raw sample counts cannot be compared directly.

### 11.2. Absolute and relative differences

- Absolute difference shows how much cost increased/decreased.
- Relative difference shows the percentage change relative to baseline.

A function may grow by a large percentage while representing a tiny fraction of total cost. Conversely, a slight increase in a wide branch can produce a larger overall impact.

### 11.3. Diffs do not explain root causes by themselves

If a new frame appears after a release, that is an observed difference. Inspect workloads, code paths, configs, compiler/JIT behavior, and dependencies to explain why.

### 11.4. Before/after profiling around a change

1. Record a baseline on a defined workload.
2. Apply one change.
3. Re-run the exact same workload and environment.
4. Capture a profile with the same configuration.
5. Compare summary metrics and flame graphs.
6. Verify correctness and tail latency.
7. Document both improvements and trade-offs.

## 12. Biases and limitations when reading profiles

Profiles are measurements with constraints. Understand factors that skew results.

### 12.1. Sampling bias

Sampling can miss short functions, skew due to interval alignment, or fail to capture stacks in certain states. Results are statistical estimates, not an exhaustive inventory of every instruction.

### 12.2. Profiler overhead

Profilers consume CPU, generate events, hold buffers, and influence scheduling. If overhead is high, the measured workload may differ from normal execution.

### 12.3. Symbolization

Missing symbols or debug info can leave stacks showing addresses or unknown names. Match symbols strictly to the corresponding binary/build; symbols from another version can misattribute frames.

### 12.4. Stack unwinding failures

Profilers may fail to reconstruct stacks when frame pointers are omitted, unwind metadata is missing, native boundaries are unsupported, stacks are corrupted, samples occur at unsafe points, or inside signal/interrupt contexts.

Truncated stacks can misattribute costs to leaf or unknown frames.

### 12.5. Workload bias

Profiles from small benchmarks, hot-cached data, or a single request type fail to represent production. Hot spots can shift when input size, traffic mix, or concurrency changes.

### 12.6. Profile duration

Overly short profiles suffer from startup, JIT warm-up, or anomalous single-request noise. Overly long profiles can blend differing workloads, versions, or config states. Choose an appropriate window and note events occurring within it.

### 12.7. Clock and time attribution

CPU samples typically rely on counters/events; wall profiles rely on clocks or thread states. Differences in clock source, sampling frequency, and time attribution affect results. Do not compare figures whose semantics differ.

### 12.8. Aggregation and double counting

A caller's inclusive cost includes callee costs. Merging profiles across threads or requests can also count the same operation across different layers. Always verify how the tool computes totals and denominators.

## 13. Workflow for analyzing a flame graph

A short, repeatable workflow turns profile visuals into engineering decisions.

### 13.1. Define the question

Examples:
- Why did CPU rise?
- Which function drives increased allocations?
- Where are requests waiting?
- Why does throughput drop as workers increase?
- Which call path did the recent change introduce?

Do not start with a vague question like "is anything weird in the flame graph?".

### 13.2. Record measurement metadata

Record artifact/build ID, runtime/OS/architecture, workload and input class, profile type, sampling rate/event, duration, thread/process scope, warm-up state, and config/dependency versions.

### 13.3. Inspect the overview

Check roots, total samples/weight, threads, and top-level branches. Confirm the profile covers the intended time window and components.

### 13.4. Find wide branches and drill down

Pick wide branches, trace caller/callee paths, and inspect self cost and inclusive cost. Open function statistics or source locations to understand concrete operations.

### 13.5. Cross-check other signals

Combine traces for per-request latency, metrics for blast radius and saturation, logs/events for changes and errors, allocation/lock/I/O profiles to classify cost types, and deployment/config timelines for context.

### 13.6. Form and test hypotheses

Each hypothesis should predict what will change if true. Run benchmarks, canaries, or re-profile with one controlled change.

### 13.7. Document conclusions

A profile report should record the question and workload, profile type and scope, confirmed hot paths, self/inclusive costs and units, corroborating trace/metric/log evidence, attempted changes, before/after results, and limitations/unknowns.

## 14. Comprehensive example: finding a CPU hot spot

A service exhibits high CPU utilization after receiving a new request type. A CPU profile shows a wide `process_document` branch containing `normalize_text`, `tokenize`, and `build_index`.

### 14.1. Reading the call tree

Suppose:
- `process_document` has high inclusive cost because it spans the whole pipeline.
- `normalize_text` has high self cost.
- `tokenize` has a very high call count but low self cost per call.
- `build_index` shows up high in an allocation profile.

Do not optimize `process_document` merely because the node is wide. Separate the direct CPU cost of normalization, the call frequency of tokenization, and allocations in index building.

### 14.2. Cross-referencing other profiles

- CPU profile identifies `normalize_text` as a CPU hot spot.
- Call counts show `tokenize` runs multiple times on the same data.
- Allocation profile shows `build_index` creates many temporary objects.
- Traces show the new request type carries larger inputs.
- Metrics show CPU/request scales with document size.

The signals support that larger inputs amplify pipeline work. You can try reducing redundant normalization or optimizing representation, then re-measure on identical inputs.

### 14.3. Verifying the change

After optimizing:
- Compare CPU time per document.
- Compare throughput and p95/p99.
- Compare allocation bytes/document.
- Verify output/index correctness.
- Test small, large, and varied input formats.
- Collect a new flame graph with the same sampling policy.

A CPU improvement may raise memory or startup cost; record trade-offs.

## 15. Comprehensive example: high latency with no clear CPU hot spot

An API has high p99 latency, yet the CPU profile reveals no prominent function. A wall-clock profile shows many stacks stopped at connection pool acquisition and socket reads.

### 15.1. Interpretation

A CPU flame graph looks dispersed because the process is off-CPU most of the time. Wall-clock or blocked profiles highlight waiting time. Traces reveal which span requests wait in; pool usage and dependency latency metrics pinpoint queue or network issues.

### 15.2. Next steps

Check connection pool wait duration, active/idle connection counts, timeouts and retries, socket/network metrics, dependency server latency, pre-send queue wait, concurrency, and request mix.

Do not try to optimize CPU functions when the main bottleneck is resource waiting.

## 16. Testing and verifying profile conclusions

A hot spot must be verified through repeatable measurements.

### 16.1. Verifying profile collection

- Profiler captures the right process/threads.
- Sampling interval and events are recorded.
- Symbols match the binary.
- Stack unwinding succeeds at an acceptable rate.
- Profile duration is long enough.
- Overhead is measured.
- Warm-up and background activity are controlled.

### 16.2. Verifying workload

- Use representative inputs.
- Cover common workloads plus large/rare cases.
- Keep concurrency and request mix equivalent.
- Separate cold start from steady state.
- Record config, dependency, and artifact versions.

### 16.3. Verifying optimization

- Compare the same profile type.
- Use the same units and denominators.
- Compare self/inclusive costs.
- Measure throughput, latency, and resource usage.
- Verify output and side effects.
- Check for regressions on other workloads.
- Repeat measurements to assess stability.

### 16.4. Avoid optimizing off a single snapshot

A flame graph is an aggregate picture of one window. Before modifying code, verify the hot spot repeats across runs or has independent support from traces/metrics. If profiles fluctuate sharply between runs, investigate workload, sampling, and concurrency first.

## 17. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "A flame graph is a timeline." | The horizontal axis usually represents samples/weight; the vertical axis is stack depth. |
| "The widest block is always the function using the most CPU itself." | Width is usually cumulative cost; check self cost and profile type. |
| "A block on the right ran after a block on the left." | Horizontal position usually does not show chronological order. |
| "Parent inclusive cost can be added to child inclusive cost." | Parent already includes child; adding double counts. |
| "Call graph and call tree are the same." | Call trees preserve call-path context; call graphs show caller-callee relations and may contain cycles. |
| "The function with the most samples was called the most times." | Samples reflect weight at sampling instants, not necessarily call count. |
| "A CPU flame graph explains all latency." | CPU profiles do not fully capture blocked time or dependency waits. |
| "A function not appearing means it didn't run." | Sampling can miss short/rare functions, or stack unwinding may fail. |
| "One flame graph represents all workloads." | Profiles depend on input, concurrency, version, environment, and window. |
| "Red always means hotter." | Colors usually just group or contrast frames; check the legend. |
| "Inlining making a function disappear means it costs nothing." | Inline metadata may be needed to reconstruct logical frames; missing symbols fold cost into the caller. |
| "Wall time and CPU time are interchangeable." | Wall time includes waiting; CPU time measures on-CPU execution per profiler semantics. |
| "A hot spot must be optimized immediately." | Evaluate impact, risk, workload, and potential savings first. |
| "Different before/after profiles prove the new code is better." | You need matching workload, profile configuration, environment, and correctness checks. |

## 18. Self-check exercises

### Exercise 1. Self and inclusive cost

Function A has an inclusive cost of 80 ms and a self cost of 10 ms. Function B beneath A has an inclusive cost of 50 ms.

- How much does A consume directly?
- Why can you not add 80 ms and 50 ms for a total?
- Where should you drill down?

**Hint:** A's self cost is 10 ms; A's inclusive cost already contains B. Inspect A's other children to locate the remaining major cost.

### Exercise 2. Call tree and call graph

Function A calls B and C; B calls D; D calls B via recursion.

- How does a call tree display the recursion?
- What relationships does a call graph display?
- Why must cost aggregation be careful?

**Hint:** A call tree can repeat frames by depth; a call graph has a B–D cycle. Inclusive costs and cycles can cause double counting if aggregated improperly.

### Exercise 3. Reading a flame graph

A lower-level block spans 60% of the total profile width, while a leaf frame above it spans 8%.

- Can you conclude the lower block consumes 60% of CPU on its own?
- Which metric should you inspect?
- What does horizontal width indicate?

**Hint:** No; width can be inclusive weight. Check self cost/profile statistics; width represents samples/weight according to the profile.

### Exercise 4. CPU or wall profile?

API latency is high while CPU utilization is low. A CPU flame graph shows no clear hot spot, while a wall profile shows many stacks waiting on socket reads.

- Which profile is more suitable?
- Which metrics/traces should be cross-checked?
- Why might optimizing CPU code not help?

**Hint:** Wall/blocked profile; check dependency latency, network, pool wait, and trace spans. The process is waiting rather than executing on CPU.

### Exercise 5. Sampling and instrumentation

A very brief function is called millions of times, yet a sampling profile rarely displays it.

- Why might sampling miss it?
- How does instrumentation help?
- How should overhead be controlled?

**Hint:** Short functions have a low probability of being sampled. Call-count instrumentation detects frequency; instrument narrowly and measure overhead.

### Exercise 6. Inlining and native frames

A source function disappears from the flame graph after an optimized build, while the profile shows its caller's cost increased.

- How can inlining explain this?
- What symbols/metadata are needed?
- Why should you not conclude the function stopped executing?

**Hint:** The compiler may have inlined its body into the caller; inline debug metadata helps reconstruct logical frames. Its cost was likely attributed to the caller.

### Exercise 7. Flame graph diff

A post-release profile shows a wider new branch. Simultaneously, the workload received larger inputs.

- Why can you not conclude the release caused a regression yet?
- What must be normalized?
- What test helps verify?

**Hint:** Different workloads alter costs. Hold input class, concurrency, duration, profile type, and environment steady; run A/B or replay the identical workload.

### Exercise 8. Writing a hot spot conclusion

A CPU profile shows `normalize_text` has high self cost; an allocation profile shows `build_index` creates many objects; traces show larger documents are slower.

- Which facts are confirmed?
- Which hypotheses can be formed?
- What should be measured after optimization?

**Hint:** Separate CPU cost, allocation, and input size. Try optimizing normalization and reducing allocations independently; measure CPU/document, allocation/document, throughput, tail latency, and correctness.

## Takeaways

- A call stack is a chain of frames at an instant; a call tree preserves caller/callee context; a call graph depicts call relations and may have cycles.
- Self cost is the frame's direct cost; inclusive cost includes all execution beneath it.
- Sampling is a statistical estimate; instrumentation captures more detailed events at the risk of higher overhead.
- Hot spots depend on cost type and workload; CPU, allocation, lock, blocking, and call count offer different perspectives.
- Flame graphs typically use width for samples/weight and height for stack depth; they are not timelines.
- Wide blocks generally show cumulative weight; check self cost before attributing cost to a function directly.
- Flame graphs, inverted flame graphs, icicle graphs, and trace flame charts follow different display conventions.
- Inlining, recursion, native frames, and async boundaries can make stack profiles differ from source-level call structure.
- Pick CPU, wall, allocation, contention, or I/O profiles according to symptoms.
- Comparing profiles requires matching workloads, units, sampling policies, scopes, versions, and environments.
- Use flame graphs to form hypotheses, then verify with traces, metrics, logs, and controlled measurements.
- These principles apply to **program and software runtimes in general**, independent of a specific programming language.
