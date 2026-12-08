# Measurement and Profiling

Performance is a core attribute of a Domain-Specific Language (DSL). A DSL may offer concise syntax and clean business expressiveness, yet if parsing is slow, compilation consumes excessive resources, or runtime execution lags, both user experience and system scalability suffer.

**Performance measurement** is the process of collecting quantifiable metrics on time, resources, and system throughput. **Profiling** is the technique of observing detailed program execution to pinpoint which functions, code paths, call stacks, or resource types incur costs. The two complement each other: measurement reveals where problems exist and how severe they are; profiling explains why they occur.

For a DSL, you must observe both the toolchain and programs written in the DSL. The toolchain may span parser, symbol resolver, type checker, validator, optimizer, code generator, compiler, and runtime. A DSL program can run slowly due to complex expressions, large data queries, external service calls, excessive object allocations, or unsuitable algorithms. Measuring only overall elapsed time mixes all these causes together.

A reliable optimization workflow starts with a representative workload, defines target metrics, captures a baseline, profiles to locate bottlenecks, changes a single specific cause, and re-measures under identical conditions. Never optimize on intuition or a single run. Also verify that results preserve DSL semantics and that instrumentation overhead does not skew conclusions.

This lesson covers measurement and profiling concepts, DSL performance models, benchmark design, latency and throughput, CPU and memory profiling, allocation and garbage collection, profiling compiler phases, runtimes and queries, tracing, sampling, flame graphs, JVM tools, bottleneck analysis, verified optimization, and establishing a long-term measurement workflow.

## 1. Performance measurement and profiling

Measurement and profiling both inspect the system, yet answer different questions.

### 1.1. Performance measurement

Performance measurement collects metrics such as:
- Completion time.
- Operations per second.
- Wait times.
- CPU time.
- Memory usage.
- Allocation rate.
- Garbage collection time.
- I/O and network latency.
- Output size.
- Error and timeout rates.

For example, a benchmark might report that the compiler compiles 500 DSL files in 2.4 seconds using up to 420 MB of heap. These are aggregate figures used to compare versions.

### 1.2. Profiling

Profiling inspects internal activity to pinpoint where costs concentrate. A CPU profile might show 35% of samples in type inference, 25% in AST traversal, and 18% in string formatting.

A memory profile may reveal one AST node class dominating retained heap, or a cache holding more workspace objects than expected.

### 1.3. Monitoring

Monitoring observes live systems continuously in production using metrics, logs, traces, and alerts to detect trends and incidents.

| Activity | Scope | Primary Question |
| --- | --- | --- |
| Measurement | A workload or measurement window | How fast is it? |
| Profiling | Inside an execution run | Where is cost spent? |
| Monitoring | Operating production systems | Is current performance abnormal? |
| Benchmarking | Comparing versions or configurations | Did the change improve things? |

### 1.4. Benchmarks do not replace profiling

Benchmarks reveal how much faster version B is than version A on a specific workload, without explaining why. Profiling locates causes, yet a single profile does not replace controlled comparative measurements.

### 1.5. Optimizing without data

A seemingly simpler code change can actually slow execution through extra allocations, cache misses, or algorithmic complexity. Every performance claim requires a baseline and post-change measurements.

## 2. DSL performance model

A DSL spans many stages. Clarify measurement boundaries before comparing runs.

~~~text
Source Files
    |
    v
Load Workspace
    |
    v
Parse
    |
    v
Resolve Symbols
    |
    v
Type Check
    |
    v
Validate
    |
    v
Optimize IR
    |
    v
Generate Code
    |
    v
Load / Link
    |
    v
Execute
    |
    v
External Services and Data
~~~

### 2.1. Front end

The front end typically covers:
- Lexing.
- Parsing.
- AST construction.
- Name resolution.
- Type checking.
- Semantic validation.

These stages depend on source size, declaration count, symbol count, expression depth, and type complexity.

### 2.2. Middle end

The middle end normalizes or optimizes intermediate representation (IR):
- Constant folding.
- Dead code elimination.
- Common subexpression elimination.
- Control-flow simplification.
- Query rewrites.
- Inlining or specialization.

An optimizer may raise compile time while lowering runtime. Measure both sides.

### 2.3. Back end

The back end emits bytecode, source code, SQL, schemas, or other artifacts. Costs depend on target, IR node count, template expansion, serialization, and output size.

### 2.4. Runtime

Runtime work includes:
- Loading artifacts.
- Resolving functions.
- Interpreting or executing bytecode.
- Allocating objects.
- Calling host APIs.
- Querying data.
- Performing I/O.
- Scheduling workflows.
- Persisting results.

### 2.5. External dependencies

A DSL program may compute fast yet stall on databases, APIs, or message brokers. Separate internal processing time from external wait time.

### 2.6. Cold paths vs. warm paths

Cold paths include runtime startup, loading metadata, initial parsing, or populating caches. Warm paths leverage caches, JIT compilation, and prepared queries.

Measure both if users run both short-lived and long-lived workloads. Never benchmark only warm paths when users routinely evaluate single-shot expressions.

## 3. Defining representative workloads

Measurements carry meaning only when workloads mirror actual usage.

### 3.1. Workloads by size

Categorize sizes:
- Small: single expression or single file.
- Medium: module with many declarations and dependencies.
- Large: workspace with many files, types, and queries.
- Very large: multi-module project or millions of runtime records.

Never let a single tiny file stand in for the whole system.

### 3.2. Workloads by structure

For a DSL compiler, assemble workloads with:
- Shallow and deep ASTs.
- Many symbols and scopes.
- Complex generics and union types.
- Heavy overloading.
- Dense dependencies.
- Long expressions.
- Many diagnostics.
- Macros or expansions if supported.

### 3.3. Runtime workloads

For runtimes, cover:
- Small and large inputs.
- Empty, medium, and large collections.
- Common and rare branches.
- Repeated function calls.
- Indexed and unindexed queries.
- Fast and slow host APIs.
- Async operations.
- Error and retry paths.

### 3.4. Production workloads

Where permitted, use anonymized data or synthetic workloads matching production distributions. Never copy sensitive data into benchmarks. Match real size, structure, and frequency proportions.

### 3.5. Representative suites

A benchmark suite should cover distinct goals:
- Parser throughput.
- Semantic analysis scaling.
- Incremental compilation.
- Code generation.
- Runtime expression evaluation.
- Query execution.
- Memory footprint.
- Startup latency.

### 3.6. Avoid happy-path-only benchmarks

Error-heavy inputs incur different costs from diagnostic creation and recovery. Cache misses and unavailable dependencies also matter when common in operations.

## 4. Key performance metrics

No single metric tells the whole story.

### 4.1. Latency

Latency is elapsed time from operation start to completion:
- End-to-end latency.
- Stage latency.
- Queue wait.
- Host call latency.
- Database latency.
- Time to first result.

Report latency distributions rather than averages alone.

### 4.2. Throughput

Throughput measures completed work per unit time, such as:
- DSL files per second.
- AST nodes per second.
- Queries per second.
- Workflow transitions per second.
- Records processed per second.

Throughput depends on concurrency and resource contention.

### 4.3. CPU time vs. wall-clock time

Wall-clock time is real elapsed time. CPU time is processor time consumed by a process or thread.

High wall-clock time with low CPU time points to waiting on I/O, locks, queues, or schedulers. High values for both point to CPU-bound computation.

### 4.4. Memory footprint

Memory footprint includes:
- Heap used.
- Heap committed.
- Resident set size (RSS).
- Native memory.
- Metaspace or class metadata.
- Direct buffers.
- Child worker memory.

Do not mistake heap usage for total process memory.

### 4.5. Allocation rate

Allocation rate measures objects created per unit time. High allocation triggers frequent garbage collection even when live heap stays modest.

### 4.6. GC pauses and overhead

Monitor:
- Total GC time.
- Collection counts.
- Pause durations.
- Allocation pressure.
- Promotion rates.
- Post-collection heap occupancy.

High throughput paired with long pauses still causes latency spikes.

### 4.7. Scalability

Scalability measures how cost grows with workload size. For example, if file count doubles, does compile time roughly double or grow quadratically?

### 4.8. Resource efficiency

Measure work completed per unit of CPU, memory, or infrastructure cost. Good performance means both speed and economical resource use.

## 5. Latency distributions and percentiles

Latency distributions are typically skewed. Slow outlier requests disappear behind simple averages.

### 5.1. Mean

The arithmetic mean reflects total cost but is skewed by outliers.

### 5.2. Median and percentiles

- p50: half of operations finish within this time or less.
- p90: 90% of operations finish within this time or less.
- p95: 95% of operations finish within this time or less.
- p99: 99% of operations finish within this time or less.

p95 and p99 illuminate tail latency, critical for multi-request services.

### 5.3. Example

Suppose 1,000 expression evaluations yield:

| Metric | Duration |
| --- | ---: |
| p50 | 4 ms |
| p90 | 9 ms |
| p95 | 18 ms |
| p99 | 75 ms |
| Max | 210 ms |

The median is low, yet a subset runs very slowly. Investigate tail inputs instead of optimizing only common cases.

### 5.4. Percentiles and sample size

Upper percentiles need ample samples. Computing p99 from 20 runs is statistically meaningless. Record sample counts and time windows alongside percentiles.

### 5.5. Coordinated omission

If a benchmark sends a new request only after the prior request finishes, slowdowns automatically throttle load and hide queueing latency that would occur under fixed arrival rates. This is coordinated omission.

Use a load generator issuing requests on an independent schedule matching target traffic while including queue wait times.

## 6. Designing controlled benchmarks

Benchmarks are repeatable measurements comparing changes.

### 6.1. Formulate a hypothesis

For example: caching symbol resolution will reduce semantic analysis duration when many files share declarations.

Specify:
- Affected workloads.
- Expected metric changes.
- Why the change should help.
- Possible side effects.

### 6.2. Baselines

Run benchmarks before editing. Record:
- Commit or revision.
- Compiler version.
- Runtime version.
- Machine profile.
- OS and JVM version.
- Workload version.
- Configuration.
- Raw results.

### 6.3. Controlled environments

Stabilize:
- CPU model and frequency scaling policy.
- Memory.
- OS.
- JVM flags.
- Background load.
- Disk cache state.
- Network conditions.
- Dataset.
- Warmup.

Whenever any factor cannot be pinned, record differences explicitly.

### 6.4. Warmup

On the JVM, JIT compilation and class loading slow initial runs. Warm up sufficiently for steady state, while measuring cold startup separately when startup matters.

### 6.5. Repetitions

Run multiple iterations and report medians, percentiles, or confidence intervals. Never cherry-pick the fastest single run.

### 6.6. A/B comparisons

Compare old and new builds on the same machine and inputs. Interleave runs (A-B-B-A) where feasible to cancel thermal drift, background noise, or temporal variance.

### 6.7. Benchmark harnesses

A harness should:
- Prepare inputs before starting timers when excluding setup.
- Execute configured warmup.
- Measure multiple iterations.
- Persist raw measurements.
- Assert output correctness.
- Reset state or caches per policy.
- Report environment metadata.

### 6.8. Avoiding dead-code elimination

In microbenchmarks, compilers or JITs strip computations whose outputs go unused. Consume outputs or use framework blackholes to prevent bogus measurements.

## 7. Microbenchmarks vs. macrobenchmarks

These two tiers answer different questions.

### 7.1. Microbenchmarks

Microbenchmarks isolate tiny operations:
- Tokenizing a source snippet.
- Symbol lookup.
- Evaluating an arithmetic node.
- Allocating an AST node.
- Serializing an IR instruction.

They isolate behavior cleanly, though they may miss real-system interactions.

### 7.2. Macrobenchmarks

Macrobenchmarks measure realistic end-to-end flows:
- Opening a workspace.
- Compiling a module.
- Running a query.
- Deploying a workflow.
- Processing an event batch.
- Building artifacts from source to package.

Macrobenchmarks exercise component interactions and capture holistic user experience.

### 7.3. Phase-level benchmarks

Compiler benchmarks should separate:
- Parse only.
- Resolve only over an existing AST.
- Type check only.
- Optimize only.
- Generate only.
- End-to-end compile.

Phase separation pinpoints which stage regressed.

### 7.4. Setup overhead

When measuring parsers, exclude disk reads unless I/O is part of the target workload. When measuring cold end-to-end startup, include setup.

### 7.5. When to use each

Use microbenchmarks to test narrow hypotheses. Use macrobenchmarks to prove end-user impact. Both are typically needed before accepting major optimizations.

## 8. CPU profiling

CPU profiling identifies where processes or threads spend execution time.

### 8.1. Instrumentation profiling

Instrumentation inserts counters or timers around functions or blocks:

~~~java
long start = System.nanoTime();
try {
    return typeChecker.check(module);
} finally {
    metrics.recordTypeCheck(System.nanoTime() - start);
}
~~~

It reports exact timings for instrumented scopes, at the cost of overhead, code noise, and blind spots across uninstrumented call paths.

### 8.2. Sampling profiling

Sampling profilers periodically capture stack traces of running threads. Functions appearing frequently in samples likely consume substantial CPU.

Sampling incurs much lower overhead than pervasive instrumentation and suits long-running applications.

### 8.3. Self time vs. total time

- Self time: time spent directly inside the function, excluding callees.
- Total time: time spent inside the function plus all callees it invokes.

High total time paired with low self time usually marks a pass-through function leading to a deeper bottleneck.

### 8.4. Hot methods

A hot method appears frequently in CPU samples. High sample share alone does not imply wasted work—it may simply be essential primary logic.

### 8.5. Call trees

Call trees show caller-callee hierarchies and accumulated time per branch, revealing why a parser or type checker invokes a routine excessively.

### 8.6. Thread states

Beyond `RUNNABLE`, inspect whether threads are:
- `BLOCKED` on monitors.
- `WAITING`.
- `TIMED_WAITING`.
- Parked.
- Waiting on I/O.

Pure CPU profiles miss bottlenecks when threads sit waiting on locks or external calls.

## 9. Flame graphs

Flame graphs visualize sampled call stacks: horizontal width shows sample count or share; vertical height shows call stack depth.

~~~text
                 executeWorkflow
              /        |          \
        evaluate      hostCall    persist
        /     \          |           |
     parse   typeCheck  httpClient  database
                |
           resolveSymbol
~~~

This diagram illustrates call relationships rather than a measured flame graph.

### 9.1. Reading flame graphs

- Wide blocks represent high sample share.
- Tall towers represent deep stacks.
- Wide lower branches indicate CPU-heavy execution paths.
- A wide block higher up may aggregate calls from multiple paths.

### 9.2. Inclusive width

Frame widths include callee durations. Never sum widths vertically across stacked frames, as that double-counts time.

### 9.3. Flame graphs are not timelines

Flame graphs aggregate samples without preserving chronological order. Use traces or timeline profilers to investigate races, pauses, or latency spikes.

### 9.4. Differential flame graphs

Comparing before/after profiles highlights stacks that shrank or grew. Ensure matching workloads, sampling configs, and environments.

### 9.5. On-CPU vs. off-CPU

On-CPU flame graphs show threads running on processors. Off-CPU profiling captures time spent blocked on locks, I/O, or schedulers. Slow systems can lack obvious CPU hotspots.

## 10. Memory and allocation profiling

Memory profiling isolates causes of excessive heap or native memory consumption.

### 10.1. Heap usage

Distinguish:
- Used heap.
- Committed heap.
- Maximum heap.

High committed heap does not automatically mean objects fill all of it.

### 10.2. Allocation profiles

Allocation profiles identify object classes and allocation call sites. In DSL compilers, common culprits include:
- AST nodes.
- Tokens.
- Symbols.
- Type objects.
- Diagnostics.
- Strings.
- Collections.
- IR nodes.

Classes allocated millions of times are candidates for reduction or safe immutable sharing.

### 10.3. Retained heap

Retained heap estimates memory freed if an object and everything exclusively reachable through it became unreachable—vital for finding caches or workspaces pinned too long.

### 10.4. Object graphs

Heap dumps allow inspecting reference paths for:
- Dominators.
- Oversized collections.
- Unbounded caches.
- Unregistered listeners.
- Static references pinning workspaces.
- Classloader leaks.

### 10.5. Allocation rate vs. GC

An app with modest live heap yet high allocation churn can spend heavy CPU in GC. Correlate allocation rate, GC duration, and latency.

### 10.6. Native memory

Libraries using direct buffers, JNI, or native allocations push RSS beyond Java heap dumps. Use native memory tracking or OS tools when needed.

### 10.7. Memory leaks vs. high allocation

Memory leaks involve unneeded objects remaining reachable; high allocation involves rapid short-lived churn. The two demand different fixes.

## 11. Garbage collection and latency

GC impacts both throughput and tail latency in JVM applications.

### 11.1. Allocation pressure

When object creation outpaces collection or heap is tight, GC runs continuously.

### 11.2. Pause times

Stop-the-world pauses freeze application threads temporarily. In interactive editors and request runtimes, long pauses directly spike latency.

### 11.3. GC logs

GC logs reveal:
- Collection types.
- Heap before/after sizes.
- Pause durations.
- Allocation failures.
- Promotions.
- Concurrent phases.
- Humongous allocations where applicable.

### 11.4. Cut allocations before tuning collectors

When DSLs allocate too many temporaries, investigate:
- Avoiding intermediate `String`s.
- Cutting boxing.
- Using primitive representations where sensible.
- Avoiding redundant collection copies.
- Sharing immutable metadata.
- Bounding caches.

Switching GC algorithms alone will not cure excessive allocations.

### 11.5. GC tuning

Tune heap sizes and collectors only after gathering data. Larger heaps cut GC frequency while raising memory footprint and potentially certain pauses. Pick collectors matching latency, throughput, and memory budgets.

## 12. Profiling a DSL compiler

Instrument compilers by phase to attribute costs accurately.

### 12.1. Parse profiling

Measure:
- Tokenization time.
- Parser time.
- AST construction time.
- Token counts.
- AST node counts.
- Peak memory.
- Error recovery cost.

Test small files, large files, and files with syntax errors separately.

### 12.2. Name resolution profiling

Measure:
- Symbol lookup counts.
- Scope depths.
- Import resolution.
- Dependency traversals.
- Cache hits/misses.
- Created symbol counts.

Linear scans over large scopes point toward hash maps or indexed symbol tables.

### 12.3. Type checking profiling

Measure:
- Expressions checked.
- Constraint generation.
- Constraint solving.
- Overload resolution.
- Generic instantiations.
- Type substitutions.
- Type cache hits/misses.

Type inference can blow up on deeply nested expressions or dense overloads; profiling locates algorithmic hotspots.

### 12.4. Validation profiling

Record duration and visited nodes per validation rule. Rules repeatedly scanning the whole AST accumulate large overhead.

### 12.5. Optimization profiling

Measure pass duration and node counts before/after each pass. Expensive passes may not pay off for small programs or may fail to recoup compile cost at runtime.

### 12.6. Code generation profiling

Measure:
- IR node counts.
- Output instruction counts.
- String building.
- Template expansion.
- Serialization.
- File writes.
- Source map generation.

Repeated string concatenation copies buffers heavily; builders or streaming writers mitigate this.

### 12.7. Incremental compilation

Measure:
- Invalidated files.
- Dirty dependencies.
- Reused nodes.
- Recompile duration.
- Cache hits.
- Dependency graph traversals.

Ensure small edits do not invalidate the entire workspace.

## 13. Profiling a DSL runtime

Runtime profiling targets costs during DSL execution.

### 13.1. Interpreters

Measure:
- AST dispatch.
- Opcode dispatch.
- Environment lookups.
- Variable access.
- Function calls.
- Type conversions.
- Allocations.
- Exception paths.

Virtual calls and map lookups per AST node impose heavy interpreter overhead.

### 13.2. Bytecode and generated code

When compiling to bytecode or host code, measure:
- Class loading.
- Linkage.
- JIT compilation.
- Deoptimization.
- Generated method execution.
- Code cache usage.
- Compilation warmup.

### 13.3. Function call overhead

DSLs calling host functions heavily must distinguish dispatch overhead from actual function work.

### 13.4. Environment lookups

Dynamic scopes or deep environment chains slow variable lookups. Use slot indices or lexical bindings when semantics allow.

### 13.5. Branch behavior

Branch-heavy expressions and pattern matching vary in speed by input distribution. Feed realistic branch distributions into benchmarks.

### 13.6. Exception paths

Throwing exceptions costs far more than normal control flow. Avoid using exceptions for routine control flow when values or diagnostics suffice.

### 13.7. Runtime contexts

Creating contexts, binding host capabilities, and loading metadata can dominate short runs. Measure setup separately from steady-state evaluation.

## 14. Profiling queries and data access

Query DSLs often spend most of their time in query planners, databases, and data transport.

### 14.1. Breaking down query time

Measure separately:
- Query parsing.
- Query validation.
- Logical planning.
- Plan optimization.
- SQL/request generation.
- Queue wait.
- Database execution.
- Result fetching.
- Result mapping.
- Runtime projection.

### 14.2. Query plans

Query plans expose scans, filters, joins, sorts, aggregates, and projections. Measure per-operator timing and row cardinality when supported.

### 14.3. Cardinality estimates

Bad estimates yield poor join orders or algorithms. Compare estimated rows to actual rows wherever possible.

### 14.4. N+1 queries

Projections triggering per-record queries generate N+1 patterns. Traces and query counters spot this quickly.

### 14.5. Over-fetching

Fetching whole entities when using only two fields wastes bandwidth and mapping CPU. Projection pushdown trims fetched data.

### 14.6. Caching

Track cache hits, misses, lookup times, and invalidations. Caches lower latency while adding memory cost and staleness risks if keys or invalidation break.

### 14.7. Connection pools

If queries queue for connections, database execution looks fast while end-to-end latency climbs. Track active, idle, pending connections, and acquisition times.

## 15. Profiling I/O and networking

DSL programs frequently spend most wall-clock time waiting on external systems.

### 15.1. I/O wait

Measure file, database, queue, and remote service latencies, separating wait time from CPU work.

### 15.2. Network latency

Track DNS, connection setup, TLS handshakes, requests, responses, and retries where clients support instrumentation.

### 15.3. Payload sizes

Large payloads inflate serialization, transfer time, and memory. Log byte counts alongside durations.

### 15.4. Batching

Many small calls incur round-trip penalties. Batching lowers latency at the cost of larger payloads or batching delays.

### 15.5. Timeouts and retries

Retries raise success rates while lengthening tail latency and amplifying load on struggling dependencies. Track attempt counts and cumulative wait time.

### 15.6. Async execution

Async does not make operations faster on its own; it uses threads efficiently during I/O waits. Monitor queue delays, event-loop lag, and concurrency.

## 16. Profiling concurrency and contention

When multiple threads or workflows run together, locks and scheduling become bottlenecks.

### 16.1. Lock contention

Track:
- Monitor blocked time.
- Lock wait duration.
- Contended locks.
- Waiter counts.
- Hold durations.

A single global lock on a symbol cache can serialize parallel compile tasks.

### 16.2. Thread pool saturation

Growing task queues alongside busy workers point to insufficient pool capacity or blocking tasks. Adding too many threads raises context switches and stack memory.

### 16.3. False sharing

Threads updating adjacent memory variables fight over cache lines. Investigate this low-level issue only when profiles and hardware counters point to it.

### 16.4. Work stealing

Track queue imbalance, steal counts, and idle time to confirm work-stealing schedulers distribute work evenly.

### 16.5. Parallelism overhead

Splitting tiny tasks into too many pieces spends more on scheduling and synchronization than real work. Tune task granularity to workloads.

### 16.6. Deadlocks and starvation

Thread dumps and traces expose deadlocks or starved tasks. Starvation occurs when high-priority or continuous tasks monopolize workers.

## 17. Profiling on the JVM

JVM-based DSL compilers and runtimes benefit from rich built-in and ecosystem profilers.

### 17.1. Java Flight Recorder

Java Flight Recorder (JFR) captures JVM events including CPU samples, allocations, GC, thread parking, monitor contention, and class loading with configurable overhead suited for live observation.

### 17.2. Java Mission Control

Java Mission Control (JMC) inspects JFR recordings—events, threads, allocations, and latency windows—to pinpoint when anomalies happen.

### 17.3. async-profiler

`async-profiler` captures CPU, allocation, lock, and wall-clock profiles on the JVM, generating flame graphs and supporting native frames depending on environment.

### 17.4. JFR event selection

Events like execution samples, allocation samples, monitor enters, thread parks, and GC pauses diagnose distinct bottlenecks. Enable only needed events to bound overhead.

### 17.5. JMH

Java Microbenchmark Harness (JMH) handles JVM microbenchmarks properly—managing warmups, forks, measurement iterations, and dead-code elimination.

### 17.6. JFR command line

Start a recording via JDK tools:

~~~bash
jcmd <pid> JFR.start name=dsl-profile settings=profile duration=60s filename=dsl-profile.jfr
~~~

Adjust command options to match JDK version, permissions, and target process.

### 17.7. Heap dumps

Capture heap dumps to diagnose retained memory with compatible analyzers. Because dumps may hold sensitive data, secure files and enforce retention cleanup.

### 17.8. Native memory tracking

When RSS far exceeds heap size, Native Memory Tracking or OS profilers help inspect direct buffers, thread stacks, code cache, and native allocations.

## 18. Profiling tools at other layers

Not every bottleneck resides inside the JVM.

### 18.1. OS tools

OS utilities reveal:
- CPU utilization.
- Context switches.
- Page faults.
- Disk I/O.
- Network I/O.
- Process RSS.
- Thread states.

### 18.2. Linux perf

`perf` collects hardware counters, CPU samples, and OS call stacks—valuable for diagnosing cache misses, branch mispredictions, and native hotspots.

### 18.3. eBPF-based profiling

eBPF profilers observe processes and kernel behavior at low overhead in many environments. Verify kernel support, privileges, and security policies.

### 18.4. Database profilers

Database execution plans, slow query logs, and wait stats identify costly queries. Correlate query fingerprints to DSL query IDs without logging sensitive literals.

### 18.5. Distributed tracing backends

Trace viewers compare spans and dependency latencies, locating slow services before diving into per-process CPU profiles.

### 18.6. Application metrics

Standardize metric names, units, and labels across compiler and runtime, exporting via OpenTelemetry or existing metrics infrastructure.

## 19. Instrumentation in compilers and runtimes

Place instrumentation at meaningful boundaries without altering semantics.

### 19.1. Phase timers

Wrap compiler phases with timers:

~~~java
try (var ignored = profiler.start("dsl.typeCheck")) {
    typeChecker.check(module);
}
~~~

Profilers record elapsed time, counts, and outcomes.

### 19.2. Nested spans

Phases can emit child spans for symbol resolution, constraint solving, and overload resolution. Never emit per-AST-node spans in production.

### 19.3. Counters

Count:
- Tokens.
- AST nodes.
- Symbol lookups.
- Constraints.
- Generated instructions.
- Cache hits.
- Diagnostics.

Counters explain why workloads grow or algorithms perform extra work.

### 19.4. Histograms

Histograms suit:
- Parse durations.
- Type-check durations.
- Host-call latencies.
- Query durations.
- Workflow execution times.
- Allocation sizes when supported.

### 19.5. Context propagation

Propagate run ID, trace ID, project ID, and artifact version across stages. Keep high-cardinality values out of metric labels.

### 19.6. Sampling and overhead

Heavy instrumentation skews timings. Manage overhead by:
- Disabling debug instrumentation by default.
- Sampling a percentage of executions.
- Triggering detailed profiling above latency thresholds.
- Capping event counts.
- Emitting summaries rather than per-operation logs.

### 19.7. Measurement boundaries

Use monotonic clocks for durations. Never compute elapsed durations from wall clocks, which can jump.

## 20. Bottleneck analysis

A bottleneck is the component limiting overall performance under a specific workload.

### 20.1. CPU-bound

Signals:
- High CPU utilization.
- Threads predominantly `RUNNABLE`.
- Clear hotspots in CPU profiles.
- Adding I/O concurrency barely improves throughput.

Investigate algorithmic complexity, allocations, repeated traversals, expensive conversions, and JIT behavior.

### 20.2. I/O-bound

Signals:
- Low CPU utilization.
- High wall-clock duration.
- Traces showing database or API wait spans.
- Threads in `WAITING` or socket reads.

Investigate batching, connection pools, network latency, query plans, and timeouts.

### 20.3. Memory-bound

Signals:
- High allocation rate.
- Frequent GC.
- RSS or heap near limits.
- Latency spikes aligned with GC pauses.
- OOMs or swapping.

Investigate object churn, retained objects, caches, collection sizes, and heap configuration.

### 20.4. Lock-bound

Signals:
- Threads `BLOCKED` or parked on the same lock.
- Modest CPU alongside flat throughput.
- Contention profiles highlighting hot monitors.

Investigate lock scope, shared mutable state, cache synchronization, and parallelism limits.

### 20.5. Queue-bound

Signals:
- Growing queue depths.
- Busy or insufficient workers.
- Queue wait dominating latency while task service time stays flat.

Investigate worker capacity, scheduling, backpressure, and tenant fairness.

### 20.6. Algorithmic bottlenecks

An O(n²) algorithm runs fine on tiny inputs and collapses on larger inputs. Benchmark across multiple sizes to plot scaling curves.

### 20.7. Amdahl's law

Amdahl's law bounds total speedup when optimizing only a subset of execution. If 20% of runtime improves infinitely, overall speedup remains bounded:

\[
S = \frac{1}{(1 - P) + \frac{P}{N}}
\]

Where `P` is the improved fraction and `N` is that fraction's speedup factor.

Optimizing a stage taking 10% of total time even by 10x yields limited whole-system improvement.

## 21. Optimizing compilers and DSL runtimes

Once bottlenecks are isolated, apply targeted optimizations.

### 21.1. Cut repeated traversals

When multiple phases traverse the whole AST for identical facts, build indices or annotation caches—invalidating accurately on AST edits.

### 21.2. Symbol tables

Pick suitable lookup structures. Hash maps deliver strong average speed, while weighing memory, collisions, and deterministic iteration order if required.

### 21.3. Type caches

Cache type inference or substitution results, ensuring keys cover type environments and versions to prevent correctness bugs.

### 21.4. Incremental compilation

Recompile only affected parts using accurate dependency graphs that avoid both over-invalidation and stale outputs.

### 21.5. IR optimization

Run selective optimization passes matched to target and workload, measuring compile cost against runtime savings separately.

### 21.6. Code generation

Cut string copies, use suitable writers/buffers, avoid re-serializing identical metadata, and stream large outputs.

### 21.7. Runtime dispatch

When interpreters dispatch through layers of virtual calls, evaluate opcode representations or specialized evaluators—comparing before and after so added complexity earns its keep.

### 21.8. Object layout

Eliminate wrappers and boxing where allocation hotspots appear, adopting primitive arrays or compact layouts when semantics and maintainability permit.

### 21.9. Caching

Cache immutable metadata or compiled artifacts with stable keys, eviction, size limits, invalidation, and tenant isolation.

### 21.10. Query optimization

Push filters to sources, project only needed columns, eliminate N+1 queries, batch requests, and use proper indices—verifying query plans and null, ordering, and collation semantics.

## 22. Optimizing without breaking semantics

An optimization is valid only if observable behavior adheres to the DSL contract.

### 22.1. Correctness first

After every change, run equivalence tests, regression suites, and representative workloads, comparing compiler outputs and runtime behavior.

### 22.2. Floating-point

Reordering floating-point addition alters rounding. Constant folding must strictly match DSL numeric semantics.

### 22.3. Evaluation order

Lazy evaluation, short-circuiting, and side effects break if optimizers reorder expressions carelessly.

### 22.4. Exception behavior

Dropping expressions or pushing predicates alters when exceptions trigger. Document and respect error semantics.

### 22.5. Cache invalidation

Include source version, compiler version, dependencies, and configuration in cache keys to avoid serving stale outputs.

### 22.6. Concurrency

Shared caches and parallel passes can introduce races. Verify thread safety and deterministic results.

### 22.7. Resource limits

An optimization may save CPU while increasing memory. Track multiple resource dimensions rather than optimizing one blindly.

## 23. Comparing and interpreting results

Present benchmark numbers with full context.

### 23.1. Absolute vs. relative changes

If latency drops from 200 ms to 160 ms:
- Absolute improvement: 40 ms.
- Relative reduction: 20%.
- Speedup: 1.25x.

State clearly which framing you report.

### 23.2. Noise

Common noise sources:
- Background processes.
- CPU frequency scaling.
- JIT compilation.
- GC timing.
- Filesystem caching.
- Network variance.
- Thermal throttling.
- Shared CI workers.

Repeat measurements in stabilized environments.

### 23.3. Confidence

Report run counts, variance, or confidence intervals where possible. Never claim a 1% gain when benchmark noise exceeds 1%.

### 23.4. Regression budgets

A change may slightly raise compile time while slashing runtime. Agree on acceptable trade-offs based on use cases and SLOs.

### 23.5. Compare matching workloads

Never compare runs with differing input sizes, cache states, toolchains, or hardware without controlling or normalizing differences.

### 23.6. Unsuccessful optimizations

If a change yields no measurable improvement, document it and revert or redesign. Never retain complex code just because it seems clever.

## 24. Tracking performance regressions

Performance regressions occur when changes to source, dependencies, configuration, or infrastructure degrade performance.

### 24.1. CI benchmarks

Run a compact benchmark subset on CI and comprehensive suites periodically or pre-release. CI benchmarks must stay stable enough to avoid noisy false alarms.

### 24.2. Thresholds

Calibrate thresholds from baselines and noise—alerting when p95 climbs above tolerance across multiple runs or memory breaches budgets.

### 24.3. Trends

Plot metrics across commits and compiler versions to catch gradual regressions accumulating across releases.

### 24.4. Baseline updates

Update baselines only after understanding changes and accepting trade-offs—never auto-accept arbitrary new measurements as baselines.

### 24.5. Environment consistency

Run CI benchmarks on dedicated consistent workers, or tag machine metadata and group trends by runner class.

### 24.6. Performance test failures

When thresholds fail, archive raw data, traces, or profiles alongside the failure; bare red metrics without diagnostic artifacts are difficult to investigate.

## 25. Example: measuring a DSL parser

Suppose a parser converts source into ASTs.

### 25.1. Measurement questions

- How many bytes per second does the parser process?
- How does duration scale with token count?
- How much memory do AST allocations consume?
- How much extra cost does error recovery add?
- Does caching accelerate repeated parses?

### 25.2. Workloads

Create test files:
- 1 KB with simple expressions.
- 50 KB with many declarations.
- 500 KB with deeply nested expressions.
- Files with syntax errors at start, middle, and end.
- Many files importing shared modules.

### 25.3. Instrumentation

~~~java
long start = System.nanoTime();
ParseResult result = parser.parse(source);
long elapsed = System.nanoTime() - start;

metrics.recordParseDuration(elapsed);
metrics.recordTokenCount(result.tokenCount());
metrics.recordAstNodeCount(result.nodeCount());
metrics.recordDiagnosticCount(result.diagnostics().size());
~~~

In production, design instrumentation so it avoids per-node object allocations or log floods.

### 25.4. Illustrative results

| Source size | Parse time | AST nodes | Peak heap delta |
| ---: | ---: | ---: | ---: |
| 1 KB | 0.8 ms | 120 | 0.2 MB |
| 50 KB | 14 ms | 6,800 | 4.5 MB |
| 500 KB | 210 ms | 72,000 | 41 MB |

Figures are illustrative. Superlinear growth relative to source size calls for profiling tokenization, lookahead, backtracking, error recovery, and AST allocations.

### 25.5. Profiling

CPU profiles may reveal time spent in lookahead or string comparisons; allocation profiles may show per-token substring allocations.

### 25.6. Optimization and verification

After modifying tokenizers or AST representations, re-run identical workloads, verify AST equivalence, and compare latency, allocations, memory, and error recovery.

## 26. Example: profiling a type checker

Type checkers can slow down on generics, overloads, and nested expressions.

### 26.1. Metrics to collect

- Expression count.
- Type constraint count.
- Unification count.
- Overload candidate count.
- Substitution count.
- Cache hits/misses.
- Symbol resolution time.
- Constraint solving time.

### 26.2. Phase trace

~~~text
semantic.check
  resolve.imports
  resolve.symbols
  infer.expression
    collect.constraints
    solve.constraints
    resolve.overload
  validate.assignments
~~~

### 26.3. Finding hotspots

If `resolve.overload` dominates CPU, inspect candidate counts, arity filtering, and type compatibility checks. If `collect.constraints` grows sharply with depth, investigate memoization or representations.

### 26.4. Scaling experiments

Scale declaration counts across 100, 500, 1,000, and 5,000, recording durations, memory, and constraint counts to plot algorithmic scaling curves.

### 26.5. Cache experiments

Compare cold vs. warm runs while testing cache invalidation on type declaration edits. Never trade correctness for higher cache hit ratios.

## 27. Example: profiling a DSL runtime

Suppose a rule executes across 100,000 records.

### 27.1. End-to-end measurement

Measure:
- Input loading.
- Rule loading.
- Evaluation.
- Host functions.
- Result serialization.
- Total duration.

### 27.2. Throughput

~~~text
throughput = completed_records / elapsed_seconds
~~~

Report errored and skipped records separately so throughput never masks incomplete work.

### 27.3. CPU profile

If the evaluator dominates CPU, inspect dispatch and environment lookups. If host functions dominate, inspect databases or APIs.

### 27.4. Allocation profile

If every record allocates maps, lists, and wrappers, examine compact record layouts or immutable metadata reuse.

### 27.5. Concurrency

Benchmark across 1, 2, 4, and 8 workers, tracking throughput, p95 latency, CPU, memory, and contention. Sublinear scaling points toward locks, memory bandwidth, or saturated dependencies.

### 27.6. Correctness

After every optimization, validate outputs across a fixed corpus covering nulls, boundary values, error cases, and side-effect policies.

## 28. Profiling and optimization workflow

A repeatable process:

1. Identify symptom and scope.
2. Select representative workload.
3. State hypothesis and target metrics.
4. Capture baseline.
5. Collect appropriate profiles.
6. Target the highest-impact addressable bottleneck.
7. Make a single change.
8. Run correctness tests.
9. Re-measure under identical conditions.
10. Document results and keep or revert the optimization.

### 28.1. Choosing profilers by symptom

| Symptom | Suitable Tool or Data |
| --- | --- |
| High CPU | CPU sampling, flame graphs |
| Steadily growing heap | Heap dumps, retained heap |
| Frequent GC | GC logs, allocation profiles |
| Threads waiting | Thread dumps, lock profiles, traces |
| Slow queries | Query plans, database statistics |
| Network latency | Distributed traces, network metrics |
| Slow startup | Startup traces, class-loading profiles |
| RSS exceeds heap | Native memory tracking, OS profilers |

### 28.2. Optimize one bottleneck at a time

Prioritize high-share bottlenecks affecting key workloads with low-risk solutions. Avoid polishing rare code paths simply because they are easy to edit.

### 28.3. Documenting results

Record for each optimization:
- Initial problem.
- Workload.
- Baseline.
- Profile evidence.
- Change made.
- Post-change measurements.
- Correctness evidence.
- Trade-offs.
- Machine and toolchain metadata.

## 29. Common mistakes in measurement and profiling

**Measuring only total time.** Hides which stage lags. Separate compiler, runtime, I/O, and queue waits.

**Relying solely on averages.** Tail latency can fail despite low averages. Report medians and percentiles with sample counts.

**Benchmarking without warmup.** JIT and class loading destabilize JVM numbers. Measure cold and warm paths separately.

**Using tiny workloads.** Overhead and quadratic scaling stay hidden. Test across varied sizes and structures.

**Profiling with heavy instrumentation.** Measurement perturbs behavior. Understand overhead and favor sampling or scoped detail.

**Optimizing from one flame graph.** Profiles reflect one workload and moment. Validate across repeated benchmarks.

**Confusing wall-clock with CPU time.** I/O waits look like slow computation. Inspect thread states and traces.

**Confusing high allocation with memory leaks.** Object churn and retained objects require different tools and fixes.

**Skipping correctness checks.** Optimizations can alter evaluation order or null semantics. Run regression and equivalence tests.

**Omitting environment metadata.** Blocks reproducibility. Record hardware, JVM flags, revisions, and workload versions.

**Optimizing only compile time.** May slow runtime, or vice versa. Measure both compile and execution costs.

**Ignoring external dependencies.** Compilers or runtimes may just be waiting on databases or services. Isolate dependency latency.

**Failing to track regressions.** Gains erode in subsequent commits. Maintain benchmark suites and trend tracking.

## 30. Building a performance engineering strategy for a DSL

Make measurement continuous by combining benchmarks, profiling, monitoring, and performance budgets.

### 30.1. Define performance budgets

Set budgets for:
- Editor validation response time.
- Cold compiles.
- Incremental compiles.
- Runtime expressions.
- Query execution.
- Memory per worker.
- Startup.
- Deployment pipelines.

Base budgets on user experience and production load, not developer laptops.

### 30.2. Maintain stable benchmark suites

Version workloads in repositories or artifact stores, documenting purpose, inputs, setup, warmup, and correctness assertions.

### 30.3. Monitor production

Collect metrics and traces with bounded label cardinality, using sampling to inspect slow or failed requests without excessive telemetry cost.

### 30.4. Performance reviews

For changes touching compilers or runtimes, review:
- Algorithmic complexity.
- Allocations.
- Cache behavior.
- Concurrency.
- Compatibility.
- Correctness.
- Performance impact on representative workloads.

### 30.5. Incident learning

After performance incidents, add regression benchmarks, missing metrics/traces, and alerts—never patch a symptom without improving detection.

### 30.6. Avoid premature optimization

Optimize from profiles and requirements. Simple, clear code remains best until data proves a bottleneck needs attention.

## 31. Conclusion

Measurement and profiling illuminate DSL performance from parsers, semantic analyzers, optimizers, and code generators through runtimes, query engines, and external services. Measurement captures latency, throughput, CPU, memory, and allocations; profiling uncovers costly call paths and resource consumers. Controlled benchmarks compare releases, while monitoring guards live systems.

An effective process pairs representative workloads, reproducible baselines, appropriate percentiles and sample counts, symptom-matched profilers, and post-change correctness verification. On the JVM, JFR, JMC, `async-profiler`, and JMH provide strong visibility, complemented by OS profilers, database plans, and distributed traces when bottlenecks lie outside Java code.

Measure before optimizing, profile to diagnose causes, apply focused changes, and re-measure under matching conditions. Making benchmarks and telemetry routine parts of the DSL lifecycle catches regressions early, improves efficiency, and preserves language semantics.
