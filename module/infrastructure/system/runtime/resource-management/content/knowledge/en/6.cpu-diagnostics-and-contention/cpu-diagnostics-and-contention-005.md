# Reading Call Trees, Hot Paths, and Flame Graphs

When a Java application's CPU spikes, CPU usage metrics only indicate how much compute capacity the process consumes. To find the root cause, you must know **which threads are running, which methods consume CPU, and which call paths lead to those methods**. A CPU profiler collects stack traces while the program executes; call trees group stacks by caller-callee relationships; hot paths highlight the costliest branches; flame graphs visualize those stacks through proportional width.

Reading these visualizations accurately guides targeted optimization rather than guesswork. A method with high self time directly performs substantial work; a method with high total time may simply be calling expensive child methods. A wide flame graph branch shows many CPU samples passing through a path, though it does not automatically prove the method is buggy or trivial to optimize. Combine profiles with workload context, latency, allocation, GC, and JVM/container CPU limits.

## 1. What Does a CPU Profile Show?

A CPU profile describes how CPU time was spent over a time interval. A CPU sampling profiler periodically samples threads currently running or executing on CPU and records their stack traces. Once enough samples accumulate, the tool aggregates frequently occurring methods and call paths.

For example, a profile may contain stacks such as:

```text
httpWorker
  -> OrderController.handle
    -> OrderService.calculate
      -> TaxCalculator.compute

httpWorker
  -> OrderController.handle
    -> OrderService.calculate
      -> DiscountEngine.evaluate

httpWorker
  -> OrderController.handle
    -> JsonEncoder.write
```

If the profiler collects 10,000 samples and 2,500 pass through `TaxCalculator.compute`, that branch represents about 25% of collected CPU samples. This is a statistical estimate of CPU sample proportion within the chosen profile scope—not a claim that the method accounts for exactly 25% of total request wall-clock time.

### 1.1. Sampling vs. Instrumentation

Two common profiling approaches exist:

- **Sampling:** periodically captures stacks of running threads. Overhead is generally lower than recording every method call, making it suitable for observing real workloads over time. Results are statistical estimates.
- **Instrumentation:** injects measurement hooks into methods or entry/exit events. It captures detailed per-call counts and timings but carries significant overhead risk, especially for high-frequency calls.

Sampling can miss very short methods that rarely coincide with sampling ticks, whereas long-running methods readily appear across many samples. Collect profiles long enough under representative load. When exact latency for a specific operation is required, use tracing or targeted instrumentation rather than relying solely on CPU sampling.

### 1.2. CPU Time vs. Wall-Clock Time

A CPU profile primarily reflects time threads spend executing on CPU. It does not capture time requests spend waiting on databases, networks, locks, conditions, or queues.

For example, a request taking 500 ms wall-clock time may spend only 20 ms on CPU and 480 ms waiting on a database. A CPU flame graph will not show the database as dominant because the thread is off-CPU while waiting. In that case, examine distributed traces, thread states, I/O metrics, or off-CPU profiles.

## 2. Call Trees: Reading Function Call Relationships

A call tree organizes collected stacks into a tree showing which functions call which. Depending on the tool, trees display top-down (caller to callee) or bottom-up (leaf back to caller). Always verify the display direction before interpreting percentages.

Example caller-to-callee tree:

```text
Application
└── HttpWorker.run                 100% total
    └── OrderController.handle      82% total
        ├── OrderService.calculate  55% total
        │   ├── TaxCalculator       28% total
        │   └── DiscountEngine      18% total
        └── JsonEncoder.write       20% total
```

Percentages in this example are illustrative. `OrderController.handle` likely does not execute all 82% CPU directly; much of it resides in child methods. Call trees let you trace from a general entry point down to the specific resource-consuming branch.

### 2.1. Self Time vs. Total Time

Two concepts must be distinguished:

- **Self time** (*exclusive time*): CPU samples attributed directly to the method itself, excluding child calls.
- **Total time** (*inclusive time*): self time plus CPU samples from all descendant calls beneath that branch.

| Function | Self time | Total time | Interpretation |
|---|---:|---:|---|
| `OrderController.handle` | 2% | 82% | Method itself is lightweight; most CPU is spent in callees |
| `OrderService.calculate` | 9% | 55% | Has modest direct cost and invokes costly child branches |
| `TaxCalculator.compute` | 28% | 28% | Leaf method directly performing heavy CPU work |
| `DiscountEngine.evaluate` | 18% | 18% | Another hot leaf method |
| `JsonEncoder.write` | 20% | 20% | Substantial serialization cost |

These figures illustrate reading mechanics rather than real benchmark results. When comparing percentages in a call tree, verify whether the tool computes them from sample counts, CPU time, or custom normalization.

**High total time, low self time:** the method acts as an aggregator or entry point into a hot branch. Expand child nodes to locate which callees dominate the cost.

**High self time:** the method executes heavy work directly. Inspect loops, algorithms, string operations, arithmetic, encryption, parsing, or native calls inside that method.

### 2.2. Child Node Percentages

Some tools display child percentages relative to the entire profile; others display them relative to the parent node. These two representations differ.

For example, if `OrderService.calculate` accounts for 55% of the entire profile and `TaxCalculator.compute` accounts for 28% of the entire profile, `TaxCalculator` represents roughly 51% of its parent's total time (28/55). If a UI displays 51%, it may be showing relative share within `OrderService.calculate`. Always inspect labels and denominators before adding or comparing percentages.

### 2.3. Tracing Call Paths That Drive Cost

Call trees shine when the same method is invoked by multiple business flows. Suppose `String.format()` appears in several branches: one branch consumes 1% of the profile while another consumes 25%. A flat hot-methods table shows `String.format()` is hot, but the call tree reveals which requests and callers generate most of that cost.

Expand branches from caller to leaf while checking other call sites of the same method. Optimizing inside a widely shared leaf impacts all callers; optimizing at a specific caller targets only the problematic workload.

## 3. Hot Paths and Hot Methods

A **hot method** is a method with a high proportion of CPU samples or CPU time. A **hot path** is a specific call chain leading to CPU-intensive work. They are related but distinct: a method may be hot simply because many callers invoke it frequently, whereas a hot path pinpoints the specific chain creating the expense.

For instance, `HashMap.get()` may appear across many hot paths. Questions to answer go beyond `HashMap.get()` itself:

- How many lookups occur per request?
- Do keys have expensive `hashCode()` or `equals()` implementations?
- Are there excessive hash collisions or an unsuitable data structure?
- Do lookups happen inside nested loops or over huge datasets?
- Can results be precomputed, batched, or accessed fewer times without altering business outcomes?

### 3.1. Prioritizing by Self Time and Impactability

A practical workflow for isolating hot paths:

1. Filter to the exact process, thread group, time window, and workload under investigation.
2. Sort methods by self time or self samples to find directly hot execution sites.
3. Open the call tree to examine callers and child branches.
4. Identify branches that represent a large share and can be safely improved through reasonable changes.
5. Cross-check against source code, input payloads, and request metrics.
6. Formulate a measurable hypothesis, then re-profile after the change.

The top method in a table is not always the first place to modify. A native or framework method may sit at the top because it is the sink for valid operations; the real root cause often lies in call frequency or inputs passed by callers. Prioritize branches combining significant CPU share, clear root cause, and safe remediation paths.

### 3.2. Call Frequency vs. Per-Call Cost

Total CPU cost of a method can grow due to:

- **Higher per-call cost:** the algorithm or internal work per invocation is CPU-intensive.
- **Excessive invocation frequency:** each call is cheap, but total call volume is huge.
- **Both happening together.**

If your profiler or tracer provides invocation counts, combine call counts with self time to estimate average per-call cost. Pure sampling profiles do not always report accurate call counts; you may need JFR events, instrumentation, or microbenchmarks to test your hypothesis.

### 3.3. Do Not Confuse a Hot Path with the Only Bottleneck

A branch representing 40% of a CPU profile is worth investigating, yet it may not be the service's sole bottleneck. If requests also wait 300 ms on a database, cutting 40% of CPU might improve end-to-end wall-clock latency only modestly. Conversely, if throughput is capped by CPU quota, reducing that branch can markedly raise capacity. Impact depends on your goal: reducing CPU/request, raising throughput, lowering p99, or cutting infrastructure cost.

## 4. Flame Graphs: Reading Stacks by Width

Flame graphs merge and sort stack traces into stacked horizontal rectangles. Each block represents a stack frame/function; block width reflects the number of samples or profile weight whose stack passes through that frame.

```text
                    ┌──────────────┐
                    │ JsonEncoder  │
        ┌───────────┴──────────────┴───────────┐
        │           OrderService.calculate    │
┌───────┴───────────────┐        ┌────────────┴───────────┐
│ TaxCalculator.compute │        │ DiscountEngine.evaluate│
└───────────────────────┘        └────────────────────────┘
        OrderController.handle / HttpWorker.run
```

This diagram illustrates the concept only. Real flame graphs often contain hundreds or thousands of frames and many narrow branches.

### 4.1. Horizontal and Vertical Axes

- **Horizontal axis:** represents cumulative sample count or weight across stacks. Wider blocks mean more samples traversed that frame during the profile.
- **Vertical axis:** represents call stack depth. Each tier is a caller or callee frame in the stack.
- **Wide blocks:** highlight branches taking a large share of CPU samples, guiding where to look first.
- **Narrow but tall stacks:** may represent rare paths with deep call chains; depth alone does not imply high CPU cost.

The horizontal axis is not a timeline. A block on the left did not necessarily run earlier than a block on the right. Standard flame graphs also do not depict request ordering or exact timestamps of individual invocations.

### 4.2. Reading Bottom-Up

In standard CPU flame graphs, root frames sit at the bottom and child calls stack upward. To trace a branch:

1. Pick a wide block near the bottom to identify the thread or entry point.
2. Follow child blocks upward to inspect the specific work performed.
3. Look for wide plateaus (leaf tops): these typically mark where sampled stacks terminate, often pointing to methods doing direct CPU work or native/runtime frames.
4. Click or zoom into a branch to inspect full class, method, and package names.

If a wide block near the bottom spans many child blocks, its total cost may reflect the sum of its branches. If a leaf top is wide, it usually carries significant self cost within the profile scope. Always verify the exact conventions of the flame graph viewer in use.

### 4.3. Color Does Not Inherently Indicate Performance

In many traditional flame graphs, colors are chosen simply to differentiate frames and help the eye track blocks; red or orange does not automatically mean hotter CPU. Some tools assign specific palettes to frame types, thread states, or data categories. Always read the tool's legend rather than guessing from color.

### 4.4. Spotting Hot Branches

Inspect wide blocks and read their frame labels. Common patterns include:

- Wide leaf blocks inside business code: likely expensive loops or calculations.
- Multiple branches passing through serializers/parsers: requests may produce huge payloads or convert data repeatedly.
- GC workers occupying substantial width: check allocation rate, live set size, and GC logs.
- Wide hash/equals/compare frames: inspect lookup counts, sorting, or data structures.
- Wide native frames: inspect native libraries, encryption, compression, TLS, or syscalls.

## 5. Types of Flame Graphs and How to Interpret Them

Not every flame graph is a CPU flame graph. Tools can generate flame graphs from several kinds of data:

| Profile type | Sample data | Question answered |
|---|---|---|
| CPU flame graph | Stacks of threads running on CPU | Which functions/call paths consume CPU? |
| Wall-clock flame graph | Stacks sampled over real time, potentially including waits | Where do threads spend elapsed time? |
| Off-CPU flame graph | Stacks tied to non-running thread intervals, profiler-dependent | Where do threads wait and for how long? |
| Allocation flame graph | Stacks at object allocation sites or allocation samples | Which call paths allocate the most objects/bytes? |
| Lock/contention profile | Stacks tied to lock contention or monitor waits | Which locks and callers cause contention? |

A wide block in an allocation flame graph means heavy allocation along that path—not necessarily that the path consumes the same percentage of CPU. Similarly, off-CPU flame graphs pinpoint waiting rather than CPU consumption.

Before analyzing, verify the data source, weight unit, sampling mechanism, and active filters.

## 6. Tools for Capturing Java CPU Profiles

### 6.1. Java Flight Recorder (JFR)

JFR is the JVM's built-in runtime event recorder. Use profile recordings to capture execution samples, GC, allocations, and related events. Example on HotSpot with JFR support:

```bash
jcmd <pid> JFR.start name=cpu-investigation settings=profile duration=60s filename=cpu-investigation.jfr
```

Once the recording finishes, open the file in Java Mission Control or a JFR-compatible viewer to examine CPU usage, hot methods, call trees, threads, and GC. Exact flags, events, and overhead depend on JDK version; check `jcmd <pid> JFR.help` or documentation for your running JVM before production use.

JFR is valuable because it correlates execution samples with threads and runtime events. However, profile settings carry overhead; pick appropriate durations and detail levels, and avoid running overly verbose profiles long-term without evaluating impact.

### 6.2. async-profiler and Similar Tools

Profilers such as async-profiler can generate CPU flame graphs directly from a Java process. Illustrative command:

```bash
asprof -e cpu -d 60 -f cpu-flamegraph.html <pid>
```

Depending on version and environment, installation steps, attach permissions, sampling mechanisms, and native frame options may differ. Check documentation for your installed version; never assume every container permits profiler attach or native symbol resolution.

### 6.3. Notes on JIT and Symbols

The JVM compiles bytecode to machine code at runtime. Profilers map native frames back to Java method names; if symbols or metadata are missing, flame graphs may display hard-to-read frames or raw addresses.

JIT inlining can also make call stacks differ from source code structure. A small method may be inlined into its caller; profilers or analysis tools may reconstruct logical frames, though not always completely. Treat method names in profiles as clues back to source code rather than literal transcripts of every source-level call.

## 7. Reading Profiles in JVM and Container Context

### 7.1. Filtering the Right Threads

A Java process contains distinct thread groups:

- Application workers serving requests or messages.
- GC workers and concurrent GC threads.
- JIT compiler threads.
- Schedulers, timers, logging, metrics, and background tasks.
- Native library or framework threads.

If your goal is per-request CPU, filter to application workers while inspecting GC/JIT separately. If your goal is total process CPU, do not exclude runtime threads since they consume CPU budget as well. Always document which thread groups a profile includes.

### 7.2. CPU Quota and Throttling

Inside a container, a CPU profile reflects workload execution under quota constraints. If a container is limited to 1 vCPU, a branch taking 50% of CPU samples represents half of that allocated CPU capacity over the interval—not 50% of the entire host node.

Correlate profiles against:

- CPU usage and CPU quota/limits.
- CPU throttling duration.
- Runnable thread counts and run queue depth.
- Throughput, p95/p99 latency, and error rates.

If CPU usage is low while requests are slow, a CPU profile will likely miss the wait component. Pivot to traces, thread dumps, off-CPU profiles, or dependency metrics.

### 7.3. Warm-Up and Stability

Profiling too soon after JVM startup captures class loading, JIT compilation, cold caches, and framework initialization. Those costs are real during startup but may not represent steady-state execution.

When investigating steady-state request performance, allow warm-up first and profile during stable load. When investigating startup latency, keep startup profiles separate so the two objectives do not mix.

### 7.4. Tie Every Profile to Workload Context

Record the endpoints/jobs, payload sizes, concurrency, throughput, build version, JDK, GC collector, CPU/memory limits, and profiling window. Without workload context, flame graphs are hard to compare meaningfully across releases.

## 8. Turning Flame Graphs into Optimization Hypotheses

When you spot a hot branch, avoid rushing to edit code. Turn the observation into a testable hypothesis.

| Profile observation | Hypothesis to test | Next measurement |
|---|---|---|
| JSON parser shows high self time | Large payloads or costly parser/validation | CPU/request by payload size, per-endpoint profile |
| `StringBuilder`/format/regex takes many samples | Repeated string building or inefficient regex | Allocation profile, call count, benchmark with representative inputs |
| Hash/equals dominates total time | Excessive lookups or costly key hash/equals | Call tree, call count, map size distribution |
| GC workers appear wide | Allocation pressure, large live set, or GC tuning | GC logs, JFR allocations, post-GC heap, GC CPU |
| Serializer uses heavy CPU | Oversized responses or redundant serialization | Response bytes, CPU/request, per-stage trace |
| Native crypto/compression frames are hot | TLS, encryption, or compression overhead | Profile by request type, payload size, and library configuration |
| Flat CPU profile despite high latency | I/O or lock waits dominate | Distributed traces, thread dumps, off-CPU/lock profiles |

A solid hypothesis has three parts: a measurable symptom, a plausible mechanism explaining it, and a test capable of refuting it. For example: "Each request normalizes strings inside a 1,000-item loop; the call tree shows this method accounts for 18% of CPU samples; hoist normalization out of the loop and compare CPU/request alongside output equivalence."

## 9. Comparing Profiles Before and After Optimization

A change qualifies as an improvement only when verified under comparable conditions. Standard steps:

1. Capture a baseline under identical workload, input data, concurrency, and CPU limits.
2. Save the baseline profile, GC logs, and throughput/latency metrics.
3. Apply a single change or a cohesive, well-defined set of related changes.
4. Rerun warm-up and load testing using the exact same scenario.
5. Compare CPU-seconds/request, hot-path self/total time, allocation bytes/request, GC CPU, throughput, and p95/p99.
6. Verify business outputs, error rates, and memory usage to ensure optimizations do not alter behavior or shift bottlenecks elsewhere.

### 9.1. Differential Flame Graphs

Differential flame graphs compare two profiles and highlight increases or regressions versus reductions between them. Colors typically represent differences per the tool's convention; always read the legend before interpreting.

For valid comparisons, both profiles must share sampling configuration, duration, load, and filters. If one profile ran at 50 req/s and the other at 100 req/s, wider blocks may simply reflect doubled traffic. When optimizing per-request efficiency, compare CPU time or samples normalized per request when supported by your tooling.

### 9.2. Amdahl's Law and Upper Bounds on Gains

If a portion of a program accounts for fraction \(p\) of CPU time and is sped up by factor \(s\), the theoretical overall speedup is:

\[
Speedup = \frac{1}{(1-p) + \frac{p}{s}}
\]

For example, if a hot path accounts for 20% of CPU time and is optimized to run 2x faster:

\[
Speedup = \frac{1}{0.8 + 0.2/2} \approx 1.11
\]

Total CPU time drops by roughly 10% in the ideal model. Real-world gains can differ due to new overhead, cache effects, GC, contention, or bottlenecks shifting to another branch. This formula helps estimate upside before investing heavily in optimizing a minor branch.

## 10. Pitfalls When Reading Call Trees and Flame Graphs

- **Treating the horizontal axis as a timeline.** Traditional flame graphs arrange stacks by weight; left/right order does not mean chronological order.
- **Assuming a wide block equals self time.** A block's width can include all its descendants; inspect self vs. inclusive metrics and chart type.
- **Assuming red means hot CPU.** Color may simply distinguish frames or follow a tool-specific legend.
- **Summing percentages with mismatched denominators.** Child nodes may show percentage of parent or percentage of total profile.
- **Looking only at top methods.** Always trace callers to see which workloads and call counts drive the cost.
- **Ignoring runtime threads.** GC and JIT can consume substantial portions of process CPU.
- **Using CPU profiles to diagnose I/O waits.** Waiting threads rarely produce CPU samples; use traces or off-CPU data.
- **Capturing profiles that are too short.** Results can be skewed by warm-up, bursts, or sampling variance.
- **Comparing profiles taken under different loads.** Differing throughput or concurrency shifts sample proportions and invalidates direct comparisons.
- **Forgetting native frames and JIT effects.** Missing symbols or inlining can make call trees diverge from obvious source structure.
- **Optimizing a leaf while ignoring callers.** Cost may stem from calling a cheap leaf far too many times rather than high per-call expense.

## 11. Diagnostic Checklist

Before drawing conclusions from a CPU profile, verify:

- [ ] Confirmed whether this is a CPU, wall-clock, off-CPU, allocation, or lock profile.
- [ ] Recorded workload, duration, warm-up state, throughput, and concurrency.
- [ ] Identified process/container CPU quota and throttling.
- [ ] Verified which thread groups are included in the profile.
- [ ] Distinguished self time from total time and verified percentage denominators.
- [ ] Traced hot methods back to specific callers and hot paths.
- [ ] Interpreted horizontal/vertical axes and the flame graph legend accurately.
- [ ] Checked GC, JIT, and native frames if they appear prominently.
- [ ] Correlated findings with traces, latency, allocations, and dependency metrics.
- [ ] Translated observations into testable hypotheses.
- [ ] Compared before/after profiles under matching conditions and verified business correctness.

Call trees clarify caller/callee relationships and separate self time from total time. Hot paths identify which call chains contribute the most CPU; flame graphs make wide stack branches immediately visible. To turn profiles into effective optimizations, filter to the right threads and workloads, verify denominators, trace hot branches back to code, and validate gains with before/after measurements. Always cross-check CPU profiles against latency, GC, allocations, I/O, and CPU quotas to avoid mistaking wait time for compute time.
