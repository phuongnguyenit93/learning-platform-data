# Warmup, dynamic compilation, and cache state

## Warmup, dynamic compilation, and cache state

A performance measurement is only meaningful when we know what state the system is in at the start of the measurement. The first run of a program may have to initialize the process, load libraries, parse code, compile hot code, allocate data structures, and read data from storage devices. Later runs can take advantage of compiled code, data already residing in cache, and initialized state. Consequently, cold run time and warm run time can differ substantially.

In environments with dynamic compilation (Just-In-Time compilation, JIT), a program may begin with interpretation or low-optimization compiled code, then collect execution profiles and recompile frequently called segments. Performance therefore changes right in the middle of the benchmark. If measured too early, results may reflect startup and compilation costs; if measured only after the system has stabilized, results reflect long-running steady behavior.

Cache state also has multiple layers. CPU cache holds data and instructions close to the processing core; the TLB stores address mappings; the branch predictor holds information on common branches; the operating system has a page cache for file data; databases have buffer pools; applications may have their own caches. A run that is "warm" at one layer does not mean every layer is warm.

This lesson belongs to the **Empirical Analysis** chapter of the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. The module studies correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Understanding startup state, JIT, and caching helps explain why measured times can differ from asymptotic models, and helps design experiments that are repeatable and aligned with usage goals.

After this lesson, learners can:

- Distinguish cold start, cold cache, warm-up, and steady state.
- Identify startup phases that can affect measurements.
- Explain how JIT collects profiles and compiles hot code.
- Distinguish interpretation, initial compilation, optimizing compilation, and deoptimization.
- Describe cache layers from CPU to OS, database, and application.
- Identify which state layer is warmed or cooled in an experiment.
- Design a warm-up phase suited to the workload.
- Avoid arbitrarily discarding a fixed number of initial iterations without justification.
- Separate cold-start measurements from steady-state measurements.
- Control data, execution order, GC, CPU frequency, and background processes.
- Detect biases from dead-code elimination, constant folding, and overly small datasets.
- Report time distributions, variability, and system state.
- Interpret results within the proper scope of the test environment.

## 1. Why does startup state matter?

Suppose the same function processes one million records. The first function call may take 120 ms, while subsequent calls take 35 ms. The difference does not necessarily mean the algorithm changed. The first call may have had to load classes, compile code, allocate buffers, and read data from disk; subsequent calls use code and data already available.

If the goal is evaluating the experience of a user opening an application for the first time, the 120 ms time may be the key metric. If the goal is measuring throughput of a service handling thousands of requests after stabilizing, the 35 ms time may be more appropriate.

No single state is always right for every benchmark. The state to measure must come from the experimental question.

### 1.1. Two different questions

**Cold-start question:** How long must a user or system wait from starting a new process until completing the first task?

**Steady-state question:** Once the program has started, hot code has been optimized, and frequently used data is in cache, how long does each operation or request take?

These two questions measure two different behaviors. They should not be mixed into a single average if the application goal clearly distinguishes the first time from subsequent times.

### 1.2. Web service example

A Java service may need time to:

- Initialize the runtime and load classes.
- Establish database connections.
- Load configuration and reference data.
- JIT-compile frequently called methods.
- Populate application caches.
- Create worker threads and connection pools.

If measuring the very first request after the process starts, results reflect many of these costs. If measuring the 10,000th request, results mainly reflect processing in a stabilized operating state.

### 1.3. Command-line program example

A small program that runs once and exits may not get much opportunity to benefit from JIT. For this kind of program, cold-start may be the primary metric. A benchmark measuring only a loop calling the function millions of times in the same process can exaggerate JIT benefits compared to how the program is actually used.

### 1.4. Do not call every first-time cost JIT

First-time execution can consist of multiple components:

\[
T_{\mathrm{first}} =
T_{\mathrm{process}}+
T_{\mathrm{load}}+
T_{\mathrm{init}}+
T_{\mathrm{compile}}+
T_{\mathrm{data}}+
T_{\mathrm{work}}
\]

This is a conceptual decomposition model; some phases may overlap or occur asynchronously. Measuring total time alone does not tell which component dominates. Logs, profilers, or appropriate counters must be observed to distinguish them.

## 2. Terms to distinguish

The terms cold and warm are often used inconsistently. A good report must define them according to the experimental scope.

| Term | Meaning in benchmarks |
|---|---|
| Cold start | Starting from a new process or session, before application initialization is complete |
| Warm-up | Running a preparatory workload to bring the runtime and data to a representative state |
| Warm run | A run after one or more states have been warmed |
| Steady state | Period where key metrics are relatively stable under a chosen criterion |
| Cold CPU cache | Data or instructions to be accessed are not yet in the relevant CPU cache |
| Warm CPU cache | Part of the working set has already been loaded into CPU cache |
| Cold page cache | File data is not yet served from the OS page cache |
| Warm page cache | File data can be served from OS memory |
| Cold application cache | Application-layer cache does not yet hold the item to be accessed |
| Warm application cache | Data item is already present in application cache |

A new process does not necessarily mean a cold CPU cache. Data may still remain in hardware cache from prior activity. Conversely, a long-running process may still access a new dataset not yet in cache.

### 2.1. State is a vector

Initial state can be described as a vector:

\[
S=(J,C_{\mathrm{CPU}},C_{\mathrm{OS}},C_{\mathrm{DB}},C_{\mathrm{APP}},G)
\]

Where:

- J: dynamic compilation state.
- \(C_{\mathrm{CPU}}\): CPU cache and TLB state.
- \(C_{\mathrm{OS}}\): page cache state.
- \(C_{\mathrm{DB}}\): database buffer pool state.
- \(C_{\mathrm{APP}}\): application cache state.
- G: garbage collector (GC) and heap state.

This vector is a mental checklist, not a mandatory standard. A specific benchmark may need to add connection pool state, DNS cache, TLS session, branch predictor, or storage device state.

### 2.2. "Cold" must specify where it is cold

The phrase "cleared the cache" is not precise enough. One must record:

- Which cache was cleared or invalidated?
- What was the procedure?
- Did cooling affect other components?
- Was the state verified after the operation?

For example, starting a new process clears in-memory caches of that application, but does not necessarily clear the OS page cache or database cache.

## 3. Startup phases of a program

An application usually passes through several phases before reaching a stable operating state.

### 3.1. Process creation and runtime loading

The operating system creates the process, maps memory regions, loads libraries, and sets up the execution environment. For applications with their own runtime, there is also the cost of initializing the virtual machine or managed environment.

Influencing factors include:

- Number of libraries to load.
- Executable size.
- Dynamic linking mechanism.
- Number of memory pages to map.
- Runtime configuration.
- OS page cache state.

### 3.2. Class and data structure initialization

The application may read configuration, create objects, build indexes, initialize lookup tables, and establish connections. These operations may occur once per process or once per session.

If data structures are large, initialization time can be substantial and initial memory usage increases as well.

### 3.3. Interpretation and initial compilation

A runtime may begin executing code in interpreted form or fast-compiled machine code with low optimization. This lets the program start running early without optimizing all code prior to execution.

### 3.4. Execution profiling

The runtime may track:

- Which methods are called frequently.
- Which branches are commonly taken.
- Which object types appear at polymorphic call sites.
- Loop frequencies.
- Memory allocation behavior.
- Execution paths eligible for optimization.

This profile helps the runtime decide which code segments deserve optimizing compilation.

### 3.5. Hot code compilation

When a method or code segment reaches a hot threshold, JIT can compile it into more optimized machine code. Compiled code is stored in the code cache for use in subsequent calls.

Compilation may run on background threads. Therefore, observed benchmark time may include CPU contention between application threads and compiler threads.

### 3.6. Steady operation

Once most frequently used code has been compiled, representative data sits in cache, and runtime structures are initialized, performance can approach a stable region. However, steady state is not necessarily an unchanging constant: GC, workload shifts, cache eviction, and additional compilations can still cause fluctuations.

## 4. Dynamic JIT compilation and warm-up

JIT is the technique of compiling code while the program runs. It allows the runtime to use real information about program behavior to optimize code.

### 4.1. From interpretation to machine code

A simple model may consist of:

1. Loading bytecode or intermediate representation.
2. Executing with an interpreter or fast compiler.
3. Collecting counters and type information.
4. Identifying hot methods or loops.
5. Compiling hot code segments into machine code.
6. Running subsequent invocations with the compiled code.

Not every runtime uses this exact sequence. Some runtimes compile ahead-of-time (AOT), some combine AOT and JIT, and some use multiple compiler tiers.

### 4.2. Tiered compilation

Tiered compilation uses multiple optimization levels. Code can be compiled quickly at a low level to reduce startup time, then recompiled at a high level once sufficient execution profile is gathered.

Benefits:

- The program starts running early.
- The compiler gains data about actual behavior.
- Only hot code needs deep optimization investment.

Costs:

- The compiler consumes CPU and memory.
- Multiple versions of code may coexist.
- Code can be replaced or invalidated.
- Performance during tier transitions can fluctuate.

### 4.3. Deoptimization

A JIT optimization may rely on assumptions about data types or common branches. If an assumption no longer holds, the runtime can discard or downgrade optimization and fall back to a more general execution path. This process is called deoptimization.

For example, the compiler optimizes a call site assuming only one object type usually appears. When the workload later introduces multiple other types, the assumption may no longer hold.

A benchmark using only a single data type may measure highly optimized code that does not represent diverse production workloads.

### 4.4. Warm-up changes both code and data state

Warm-up does not merely bring data into cache. It can:

- Trigger JIT compilation.
- Populate profiles and lookup tables.
- Create connections.
- Load metadata.
- Initialize pools.
- Grow or resize the heap.
- Trigger GC.
- Warm CPU caches and page caches.

Because multiple states change simultaneously, measurements must be designed to identify which effect is being investigated.

## 5. Cache tiers affecting execution time

The word "cache" can refer to several different mechanisms. Each tier has its own capacity, latency, replacement policy, and persistence scope.

### 5.1. CPU data and instruction caches

CPU caches store data or instruction lines close to the processor. An access may be served from L1, L2, L3, or have to fetch from RAM. Latency increases when accessing farther tiers.

Common concepts:

- **Cache hit:** required data is present in the cache tier being checked.
- **Cache miss:** data is absent and must be sought in a lower tier.
- **Cache line:** unit of data transferred between cache tiers.
- **Working set:** set of data the program is using over a period of time.
- **Locality:** tendency to access data close in time or address.

A loop iterating over a small array may run faster after the first pass because most data already sits in cache. If the array is much larger than cache, behavior may differ.

### 5.2. Instruction cache

If the program repeatedly runs the same code segment, instruction lines can stay in the instruction cache. Code with many branches or large footprint can behave differently from a small loop, even with the same language-level operation count.

### 5.3. TLB

The Translation Lookaside Buffer stores recent virtual-to-physical address mappings. A TLB miss may require page table walks, increasing memory access cost.

A workload accessing many distinct pages can be affected by TLB even if total data still fits in CPU cache.

### 5.4. Branch predictor

The CPU predicts branch direction to keep pipelines full. If a branch has stable behavior, the predictor can learn the pattern. If branches vary unpredictably, misprediction counts can increase.

A benchmark using only sorted data can yield different results from random data, even when both have the same element count.

### 5.5. Operating system page cache

The OS can keep file contents in RAM so subsequent reads do not need to access the storage device. A first file read may incur physical I/O cost; later reads may be served from page cache.

Page cache is not CPU cache. Data served from page cache still must pass through memory tiers for the CPU to process.

### 5.6. Database buffer pool

Database management systems typically keep data pages in a buffer pool. The first query may have to read pages from storage; later queries may use pages already in RAM.

Beyond the buffer pool, there may also be query plan caches, result caches, metadata caches, or application-tier caches. One must pinpoint exactly which tier is being measured.

### 5.7. Application cache

An application may cache:

- Query results.
- Decoded objects.
- Configuration.
- Authentication tokens.
- Static content.
- Expensive computation results.

Application caches can change the amount of work performed. A benchmark measuring cache hits no longer measures the same data-processing algorithm as a cache-miss benchmark.

## 6. Cold cache and warm cache in practice

A cold-cache experiment must specify clearly which state is cooled. Starting a new process is only one way to alter part of the state.

### 6.1. Cold CPU cache

The goal is measuring when the working set is not yet in relevant CPU caches. In practice, it is very hard to guarantee every CPU cache is completely cold on multicore systems. Thread migration across cores, OS activity, and background processes can all alter caches.

An approximate method is accessing a sufficiently large memory region to evict old data from cache before measuring, though this operation also has a cost and does not guarantee absolute coldness. It must be described as a cache-perturbation or working-set replacement procedure, not claiming all caches were wiped clean.

### 6.2. Cold page cache

To measure reading from storage devices, one must know whether data is served from page cache. Clearing system-wide page cache usually requires special privileges, affects other processes, and can skew the environment. It should not be done arbitrarily on shared machines.

In many cases, one can use datasets larger than available RAM, fresh files, or I/O monitoring tools to estimate behavior. However, data larger than RAM does not automatically prove every read is physical I/O.

### 6.3. Warm page cache

Pre-reading files or running a preparatory workload can bring data into page cache. When measuring, ensure data and access order match the target being evaluated.

If the production application frequently reads the same set of files repeatedly, warm page cache may be the representative state. If the task only reads a large file once, cold or streaming behavior may be more suitable.

### 6.4. Warm database buffer pool

Running a preparatory query can load necessary data and index pages into the buffer pool. When measuring, record clearly:

- Was the database restarted?
- Was the buffer pool preserved between runs?
- Was the query plan cache preserved?
- Did data change between runs?
- Were other queries competing for cache?

### 6.5. Application cache

If measuring the cache-miss path, ensure keys are not yet in the application cache. If measuring the cache-hit path, populate keys beforehand. One cannot simply call both cases "request latency" and compare them while ignoring the differing amount of work.

## 7. Designing controlled warm-up

Warm-up is a preparation phase, not a fixed number applied to every program. The goal is bringing the system to a state appropriate for the experimental question.

### 7.1. Choose a representative workload

The warm-up workload should reflect:

- Functions and execution paths to be measured.
- Data type distributions.
- Input sizes and structures.
- Cache access levels.
- Branch frequencies.
- Memory allocation levels.
- I/O access patterns.

If warm-up runs only a simple branch while the benchmark measures many branches, JIT may optimize based on an unrepresentative profile.

### 7.2. Do not use an arbitrary iteration count

Rules like "discard the first 1,000 runs" are not universal principles. For a tiny function, 1,000 runs may be overkill; for a large application, 1,000 runs may not be enough to finish initialization or JIT.

Observe timing across warm-up batches, compiler profiles, or runtime state metrics. Choose stopping criteria before viewing comparison results to avoid tuning rules in favor of one version.

### 7.3. Checking stability

Warm-up can be divided into batches, each consisting of many operations. After each batch, compute the median or another stable statistic. If consecutive batches fall within a predefined variance threshold, the system can be considered to have reached a stable region under that criterion.

For example, choosing a 5% variance threshold across three consecutive batches is a heuristic rule usable in a project; it is not a universal threshold. Clearly state batch count, batch size, and calculation method.

### 7.4. Warm-up may not converge to a single level

If the workload changes over time, JIT may recompile, caches may be evicted, and GC may create cycles. Then execution time does not necessarily settle at a flat constant.

Measurement may need to be broken into phases, such as:

- Startup.
- Ramp-up.
- Steady load.
- Load decay or cache eviction.

If the system lacks a clear steady state, report time series or distributions by phase rather than forcing data into a single mean.

### 7.5. Separating warm-up and formal measurement

A common workflow:

1. Start the environment per the defined scenario.
2. Run the warm-up workload.
3. Check stability criteria.
4. Begin the formal measurement region.
5. Record times and system state.
6. Terminate or restart per experimental design.

Do not include warm-up in steady-state results if the goal is measuring steady-state. Conversely, if the goal is cold-start, do not omit startup time from main results.

## 8. Designing the two benchmark types

### 8.1. Cold-start benchmark

Each measurement sample should start from a defined startup state. For example:

- Start a new process.
- Use the same configuration.
- Prepare cache state per stated rules.
- Send one initial request or run a single task.
- Measure from the starting mark until completion.
- Record startup time and task time separately if separable.

If measuring only one operation per process, include process creation cost when real usage includes that cost.

### 8.2. Steady-state benchmark

One sample can run many operations within the same process after warm-up. One can measure:

- Time per operation.
- Throughput over a time window.
- Latency quantiles such as p50, p95, p99.
- CPU time and wall-clock time.
- Cache miss count or allocation count if tools support it.

Define which operations are counted in the sample and whether I/O wait time is included.

### 8.3. Comparing cold and warm

| Characteristic | Cold-start | Steady-state |
|---|---|---|
| Process | Usually new | Already started |
| JIT | May be unoptimized | Hot code likely compiled |
| Cache | Defined as cold or unprepared | Part of working set likely loaded |
| Initialization | Usually counted | Usually already complete |
| Goal | First-time experience, one-off tasks | Long-term throughput or latency |
| Reporting unit | Time to first result | Time per operation or latency distribution |

There is no reason to conclude one system is better based solely on one column if the application needs both behaviors.

## 9. JIT and biases in microbenchmarks

Microbenchmarks measure a small piece of code, sometimes only a few operations. At this scale, compiler optimizations and harness overhead can exceed the work being measured.

### 9.1. Dead-code elimination

Compilers can remove computation if the result is unused and has no observable side effects.

Example:

    benchmark:
        for i from 1 to N:
            compute_value(i)

If compute_value produces no side effects and the result is discarded, the compiler may eliminate part or all of the computation.

Feed the result into an observable sink or use a benchmark framework with proper mechanisms preventing code elimination.

### 9.2. Constant folding

If inputs are always constants, the compiler may precompute results at compile time. The benchmark thinks it is measuring a calculation, while actually measuring reading a precomputed value.

Use varying data and control how data is generated to avoid accidentally turning computation into constants.

### 9.3. Escape analysis and scalar replacement

JIT can prove an object does not escape method scope and replace object allocation with scalar variables. If the benchmark measures object allocation cost, this optimization can make results differ from expectations.

This is not necessarily an error: if the real application shares the same conditions, that optimization is part of true performance. But if the benchmark aims to measure allocation cost when objects escape, design the workload accordingly.

### 9.4. Inlining

Compilers can inline function calls to reduce overhead and unlock further optimizations. A microbenchmark calling a small function repeatedly may be completely inlined, whereas the real application calls through polymorphic interfaces or across other module boundaries.

Check whether call structure represents the target execution path.

### 9.5. JIT compilation resource contention

Compilers running in parallel with the application can consume CPU, memory, and bandwidth. During warm-up, measured times may rise due to background compilation; after the compiler finishes, times drop.

Compilation logs or profilers can be used to identify this phase.

### 9.6. Code cache and deoptimization

The code cache has finite capacity. When code cache pressure grows, the runtime may have to manage or evict compiled code. Deoptimization can also cause sudden performance shifts.

A very short benchmark often fails to expose these issues; longer workloads or more methods may be needed.

### 9.7. Benchmark frameworks

For the JVM, frameworks like JMH are designed to handle common microbenchmark issues: warm-up, process forking, repeated measurement, result consumption, and compiler configuration. For other runtimes, choose appropriate equivalent tools.

Using a framework does not automatically guarantee a good benchmark. One must still pick suitable workloads, cache states, fork counts, durations, and result aggregation methods.

## 10. Garbage collection and heap state

GC can introduce large fluctuations in benchmarks, especially with allocation-heavy workloads.

### 10.1. Post-startup heap

As a program runs, the heap may expand, memory regions are allocated, and GC begins operating. Initial runs may not reflect GC behavior once the heap reaches normal utilization levels.

### 10.2. GC pauses

A GC cycle can pause application threads or increase background CPU usage. If measurement samples are short, even one pause can spike latency sharply.

Do not arbitrarily discard slow samples citing "probably GC". Record GC events and determine whether they belong to the real workload.

### 10.3. Forcing GC before every sample can change the problem

Forcing GC can create an artificial heap state unlike production operation. If the real application does not force GC before every request, the benchmark should not do so either unless specifically studying post-GC cost.

### 10.4. Reporting memory alongside time

In addition to running time, record:

- Allocated heap.
- Live heap in use.
- Number of GC cycles.
- Total GC time.
- Bytes allocated per operation.
- Memory growth over time.

This helps explain why two versions have similar latency yet different long-term throughput.

## 11. Hardware and operating system factors

CPU and OS state can vary across runs.

### 11.1. CPU frequency and Turbo

CPUs can adjust frequency based on temperature, load, and power limits. A short benchmark while the CPU is cool may reach higher frequencies than a long benchmark when the CPU is hot.

Record power management configuration, thermal state, and run duration. If the goal is performance on a typical user machine, locking CPU to an artificial frequency is not strictly required; what matters is describing measurement conditions.

### 11.2. Thermal throttling

When temperature or power limits exceed thresholds, the CPU may reduce frequency. This makes later samples slower despite identical code and data.

Monitoring temperature and frequency during long benchmarks helps identify this trend.

### 11.3. Background processes

Other processes can compete for CPU, memory, cache, and I/O. A brief background task can spike the latency of a sample.

Control or at least monitor background load. Do not assume a machine is idle merely because no other application windows are open.

### 11.4. Scheduler and core placement

The operating system may migrate threads between cores. Core migration can lose part of local cache state. Pinning threads to cores can reduce one source of variation in specialized experiments, though it also alters run conditions compared to production.

If CPU affinity is used, document the configuration and rationale clearly.

### 11.5. NUMA

On NUMA systems, memory access latency depends on processor and memory node placement. Initializing data on one node and processing it on another can incur remote memory accesses.

Parallel benchmarks should record NUMA policy and data allocation placement if it affects results.

## 12. Data design and working set

Data size and access patterns govern cache behavior.

### 12.1. Small working set

If frequently used data fits inside CPU cache, repeated runs can achieve many cache hits. Time mainly reflects computation and near-cache accesses.

### 12.2. Large working set

If data exceeds cache, the program may suffer more cache misses. If data exceeds RAM, page faults and device I/O can become dominant factors.

Distinguish CPU cache capacity, RAM, and storage. Data fitting in RAM may still fail to fit in CPU cache.

### 12.3. Sequential vs. random

Sequential access typically exploits spatial locality and prefetching. Random access can reduce cache efficiency and increase TLB costs.

A benchmark using only sequential access does not represent algorithms with random access patterns.

### 12.4. Repeated data vs. fresh data

If every measurement round uses the exact same memory region, caches can grow progressively warmer. If each round uses a different memory region, the effective working set may be larger.

Decide whether data repeats or varies based on the real workload.

### 12.5. Generating data outside the timed region

If the goal is measuring a data-processing algorithm, random data generation should generally stay outside the timed region. Yet if the real application must read and prepare data before processing, report preparation cost in a separate measurement as well.

Do not let data generation time inadvertently dominate the algorithm measurement.

## 13. Sample experimental workflow

A workflow applicable to JIT and cache benchmarks:

### 13.1. Define the objective

Write clearly what to measure:

- Startup time to first result.
- Latency after warm-up.
- Throughput at steady load.
- Cache miss cost.
- File read cost when page cache is cold.
- Query performance with a warm buffer pool.
- Performance of a function after JIT optimization.

Each objective requires a different starting state.

### 13.2. Fix configuration

Record runtime version, compiler, OS, CPU, RAM, storage device, heap config, GC, and relevant parameters.

### 13.3. Prepare data

Use representative data, recording size and distribution. If using random seeds, save seeds for reproducibility.

### 13.4. Choose warm-up strategy

Choose batch count and stability criteria. If studying JIT, record compiler profiles or compilation timestamps. If measuring cold-start, do not run warm-up before the main sample.

### 13.5. Execute multiple independent samples

For cold-start, each sample may require a new process. For steady-state, multiple process forks can be used, each with its own warm-up, then measure many operations. Many operations within one process are not completely independent because they share runtime state.

### 13.6. Randomize execution order

When comparing versions A and B, do not always run A first and B second. Temperature, cache, CPU frequency, and background processes can drift over time.

Alternate or randomize A/B order by block while keeping initialization conditions identical.

### 13.7. Record events

Log start time, end time, GC, JIT compilation if applicable, page faults, I/O, CPU utilization, and errors. Not every experiment needs every counter; select metrics capable of explaining the hypothesis.

### 13.8. Analyze and report

Report medians, quantiles, dispersion, and appropriate confidence intervals. Present cold-start and steady-state separately. State run counts, fork counts, warm-up method, and handling of failed samples.

## 14. Practical example: measuring a JIT function

Suppose we want to compare two ways of computing the sum of squares of an integer array.

    sum_squares(values):
        total = 0
        for each value in values:
            total = total + value * value
        return total

### 14.1. Experimental questions

Three distinct questions may arise:

1. How long does a new process take to compute the sum the first time?
2. How long does the function take after the runtime has optimized hot code?
3. What throughput is achieved when processing many arrays consecutively?

Do not use the same measurement procedure for all three.

### 14.2. Cold-start design

- Launch a new process for each sample.
- Create or load the array in the defined manner.
- Call the function once.
- Measure time from the chosen mark until result availability.
- Record process startup time separately if separating it from function time.

If array creation sits outside the timed region, state it clearly. If the real application must create the array in the same processing flow, total end-to-end time can also be measured.

### 14.3. Steady-state design

- Launch a process fork.
- Run the function on representative data for multiple batches.
- Check that time or profile has stabilized.
- Run the timed region across many arrays.
- Consume results so the compiler does not eliminate computation.
- Repeat across multiple independent forks.

### 14.4. Things that can invalidate the benchmark

- Using the same tiny array so all data always sits in cache.
- Using constants allowing the compiler to precompute results.
- Discarding the return value allowing the compiler to eliminate computation.
- Measuring only once after warm-up while the runtime is still compiling in the background.
- Failing to verify whether results are correct.
- Mixing array creation time into one version but not the other.

### 14.5. Sample report

| Attribute | Values to record |
|---|---|
| Runtime | Name and version |
| Array size | Element count and data type |
| State | Cold-start or steady-state |
| Warm-up | Batch count and stopping criterion |
| Forks | Number of independent processes |
| Formal measurement | Operations per fork |
| Cache | Repeated or varying data |
| Results | Median, p95 if applicable, dispersion |
| Correctness | Sum verification |

## 15. Practical example: database query

A query fetching records by key can take different times depending on buffer pool and plan cache.

### 15.1. Cold state

- Database just started or buffer pool does not yet hold required pages.
- Data and index pages may have to be read from storage.
- Query plan may not yet be generated or cached.
- Connections may not yet be established.

### 15.2. Warm state

- Required pages already reside in the buffer pool.
- Query plan may already be cached.
- Connections and sessions are already created.
- Application cache may already hold related results or data.

If the goal is measuring DB engine query performance, disable or isolate application-layer result caching so you do not inadvertently measure returning cached results instead of executing the query.

### 15.3. Metrics to observe

- Wall-clock latency.
- DB process CPU time.
- Physical page reads.
- Logical page reads.
- Cache hits/misses if provided by the DB.
- Rows returned.
- Query plan.
- Concurrent load and contention levels.

### 15.4. Same query, different states

A query running in 5 ms with a warm buffer pool and 80 ms when reading from storage is not necessarily contradictory. The two measurements have different starting states. Record the state clearly so results can be interpreted properly.

## 16. Data analysis and variability

Benchmarks should not report just a single number. Measured time can experience noise from scheduler, GC, JIT, I/O, and temperature.

### 16.1. Median

The median is the middle value after sorting samples. It is less pulled by a few extreme samples than the mean, yet does not replace inspecting the distribution.

### 16.2. Quantiles

Quantiles like p50, p90, p95, and p99 are useful for latency:

- p50 describes the middle sample.
- p95 indicates 95% of samples do not exceed that value.
- p99 helps observe the slow tail.

To estimate p99 reliably, enough samples and a stable measurement procedure are needed.

### 16.3. Confidence intervals

Bootstrap or suitable statistical models can estimate confidence intervals for the median, mean, or difference between two versions. The method must fit the sample structure and distribution.

### 16.4. Independent forks vs. repeated samples in one process

One thousand calls in the same process are not equivalent to one thousand independent startups. They share JIT profiles, heap, caches, and runtime state.

To draw conclusions about cold-start, multiple independent process startups are needed. To draw conclusions about steady-state, many operations can be measured inside a fork, but multiple forks are needed to assess inter-process variance.

### 16.5. Outliers

A slow sample may stem from GC, context switches, page faults, or background tasks. Do not remove outliers merely because they make results look worse. Instead:

- Record sample exclusion rules beforehand.
- Inspect logs and counters.
- Report both the number of excluded samples and the reason.
- Consider keeping samples if they reflect real system behavior.

## 17. Common mistakes

1. **Calling cold-start a cold CPU cache.** A new process does not guarantee a cold CPU cache.
2. **Calling warm-up running a fixed number of iterations.** Iteration counts must depend on workload and runtime state.
3. **Discarding all initial samples.** This may accidentally discard the exact cost users need to measure.
4. **Measuring steady-state while JIT is still optimizing.** Observe state or check stability.
5. **Confusing page cache with CPU cache.** The two tiers have different mechanisms and latencies.
6. **Failing to control application caches.** Cache hit results may skip the main processing work.
7. **Using overly small data.** The working set may always fit in cache and fail to represent real data.
8. **Using constant data.** The compiler may constant-fold calculations.
9. **Not consuming results.** The compiler may eliminate unobservable work.
10. **Not accounting for GC.** Pauses or allocations can create latency tails.
11. **Ignoring CPU frequency and temperature.** Long benchmarks may suffer throttling.
12. **Always running A then B.** Ordering may align with thermal or cache trends.
13. **Treating calls in one process as independent.** They share JIT and memory state.
14. **Arbitrarily forcing system-wide cache drops.** This can affect shared machines and alter test conditions.
15. **Reporting only the mean.** A few slow samples can distort or hide latency distributions.
16. **Omitting runtime versions and configs.** Results become hard to reproduce and compare.
17. **Failing to distinguish CPU time from wall-clock time.** I/O and waiting can make the two metrics diverge.
18. **Claiming steady-state is completely invariant.** GC, load, cache eviction, and JIT can still cause performance fluctuations.

## 18. Checklist for a benchmark with warm-up

Before running, answer the following questions:

- [ ] Is the goal cold-start, cache miss, warm steady-state, or long-term throughput?
- [ ] Have measurement start and end marks been defined?
- [ ] Are process, runtime, and cache states described?
- [ ] Does the warm-up workload represent the measured workload?
- [ ] Are warm-up stopping criteria defined in advance?
- [ ] Are independent fork counts and operations per fork recorded?
- [ ] Are computation results consumed and verified?
- [ ] Does data have appropriate size and distribution?
- [ ] Are GC, JIT, page faults, and I/O logged when needed?
- [ ] Is version execution order alternated or randomized?
- [ ] Are outlier handling rules predefined?
- [ ] Do results report median or quantiles along with variability?
- [ ] Are software versions and hardware configuration recorded?

This checklist helps uncover ambiguities before measuring. Not every benchmark requires every counter, yet every choice should align with the experimental question.

## 19. Self-check exercises

### Exercise 1: Cold-start and steady-state

A service takes 2 seconds to start and handles the first request in 100 ms. After warm-up, each request takes 20 ms. If evaluating the experience of a user opening the service for the first time, which metric should be reported?

**Answer:**

Report end-to-end cold-start time, including startup and the first request per the defined measurement marks. The 2-second startup and 100 ms processing can be broken out to explain. Do not use the 20 ms steady-state alone to represent the first time.

### Exercise 2: JIT

Why does a function run faster after a few thousand calls within the same process?

**Answer:**

The runtime may have gathered profiles, identified hot code, and applied optimizing JIT compilation. Data and runtime structures may also have been warmed up.

### Exercise 3: CPU cache and page cache

Does reading a file faster the second time prove the data resides in L1 cache?

**Answer:**

No. Data may be served from the OS page cache, then still traverse CPU cache tiers. Each tier must be measured or observed separately.

### Exercise 4: Fixed warm-up

Should the first 1,000 calls always be discarded in every microbenchmark?

**Answer:**

No. Warm-up iteration count depends on runtime, workload, and objective. It should be determined via stability criteria or compiler state, rather than applying a fixed number to every case.

### Exercise 5: Dead-code elimination

What risk arises when a benchmark calls a function without using its return value?

**Answer:**

The compiler may eliminate the computation if it produces no observable side effects. Consume the result via a sink or appropriate benchmark framework.

### Exercise 6: Constant folding

Why can fixed inputs make a benchmark unusually fast?

**Answer:**

The compiler may precompute expressions at compile time and replace computation with constants. Use varying data suited to the workload being measured.

### Exercise 7: Independent forks

To measure cold-start, are 500 calls in one process equivalent to 500 fresh startups?

**Answer:**

No. Calls share JIT, heap, and cache state. Multiple processes or independent forks are needed to measure cold-start variance.

### Exercise 8: Garbage collection

A latency sample spikes sharply at the exact time of a GC pause. Should that sample be automatically excluded?

**Answer:**

No. First determine whether GC belongs to the real workload. Record the event and apply predefined sample-handling rules.

### Exercise 9: Working set

An array much smaller than CPU cache is iterated repeatedly. What do results mainly reflect?

**Answer:**

They may reflect warm cache state and good locality, not necessarily representing workloads with data larger than cache.

### Exercise 10: Database buffer pool

A query takes 70 ms the first time and 6 ms the second time. State one possible cause.

**Answer:**

The first run may have had to read data or index pages from storage; the second run found those pages already in the buffer pool. Plan caches or application caches may also contribute.

### Exercise 11: CPU frequency

Why can a long benchmark gradually slow down even though the workload does not change?

**Answer:**

The CPU may heat up and reduce frequency due to thermal throttling or power limits. Background processes and GC can also contribute.

### Exercise 12: A/B order

Why should version A not always be measured first and B second?

**Answer:**

Time, temperature, cache, and background load can drift over time. A fixed order can cause time effects to be mistaken for differences between versions. Alternate or randomize order.

### Exercise 13: Median and p99

When measuring service latency, what information does p99 add compared to the median?

**Answer:**

Median describes the middle sample; p99 describes the slow tail, where 1% of samples have higher latency. Enough samples are needed to estimate p99 meaningfully.

### Exercise 14: Cooling caches

Does starting a new process guarantee the OS page cache is cold?

**Answer:**

No. Page cache belongs to the OS and can persist across process lifetimes. Document separately how page cache state is prepared.

### Exercise 15: Steady state

If time per warm-up batch keeps fluctuating due to GC and workload shifts, should a threshold be forced and the rest discarded?

**Answer:**

Not necessarily. The system may lack a flat steady state. Report by phase or time series and explain sources of variation.

### Exercise 16: Experimental reporting

List at least five pieces of information to record when benchmarking with JIT.

**Answer:**

For example: runtime version, compiler configuration, workload, warm-up batch count, stability criteria, fork count, operations per fork, cache state, GC, median, and latency quantiles.

## 20. Conclusion on warmup, dynamic compilation, and cache state

Measured time depends on the state of the process, runtime, compiler, and multiple cache layers. Cold-start typically includes process creation, library loading, initialization, compilation, and data preparation. Warm-up can trigger JIT, complete initialization, and bring the working set into cache. Steady-state describes a representative operating phase after preparation, yet can still fluctuate due to GC, background load, cache eviction, and CPU frequency changes.

JIT may initially interpret or fast-compile, collect profiles, optimize hot code, and sometimes deoptimize when assumptions no longer hold. CPU cache, TLB, page cache, database buffer pools, and application caches are separate layers; starting a new process does not automatically cool all of them.

A reliable benchmark begins by defining the question to measure. Cold-start and steady-state need separate procedures. Warm-up must use representative workloads and predefined criteria; initial samples should not be arbitrarily dropped. Data, JIT, GC, hardware, execution order, and background load must be controlled, while reporting timing distributions along with system state.

When presenting results, specify measurement marks, fork counts, warm-up iterations, which caches were prepared, how stability was checked, and which statistics were used. A number can only be properly interpreted when the reader knows what state the system was in when measurement began.
