# Isolating Effects of Startup, Allocation, Garbage Collection, and Caching

## Why Isolate Cost Sources?

When measuring the performance of a data structure, observed time typically includes multiple components: process startup, library loading, code compilation, memory allocation, garbage collection, cache accesses, and the work of the target operation itself. Simply timing the entire program and attributing the result to the data structure can lead to wrong conclusions.

For example, searching an array can be faster than searching a linked list because contiguous data utilizes the CPU cache better. Yet if a program builds a large array inside the timed region while the linked list was built beforehand, the comparison includes initialization cost for only one side. Similarly, the first run of a program on a JIT-enabled runtime can be slow due to class loading and code compilation; later runs become faster even though the algorithm has not changed.

In the data structures module, we care about operations, invariants, and time and memory complexity. To evaluate those choices accurately, experiments must be designed to separate **operation cost**, **memory management cost**, **startup cost**, and **memory-hierarchy cost**.

## Observed Time Model

An overall measurement can be conceptualized as:

`T_observed = T_startup + T_setup + T_operation + T_allocation + T_GC + T_cache_effects + T_noise`

This is a categorization for reasoning, not an exact additive formula of independent components. Several costs overlap or interact. For instance, allocation can increase GC pressure; GC can alter cache contents; startup can warm data into caches before the target operation is measured.

Define the goal up front:

- **Startup time:** from the request to launch the program until the service is ready to accept work.
- **First-operation latency:** time to handle the very first operation, potentially including data loading, structure initialization, or JIT.
- **Steady-state performance:** time or throughput after the system has started up and reached a representative operating state.
- **Memory cost:** memory usage, allocated bytes, GC frequency, and GC pause times.
- **Data access efficiency:** impact of CPU caches, TLB, OS page cache, and storage devices.

No single measurement represents all goals. If users care about time from opening an application to the first result, startup cost must remain in the measurement. If you want to compare the complexity of a search operation, measure the operation separately after data and structure are ready.

## 1. Isolating Startup Cost

### What Does Startup Include?

When a process starts, the OS and runtime may perform many tasks:

- Creating the process, mapping memory regions, and loading libraries.
- Initializing the runtime, allocator, garbage collector, and shared components.
- Loading classes, modules, configuration, or initial data.
- Building data structures and indices.
- Compiling code on demand in a JIT runtime.
- Opening connections, files, or initializing thread pools.

Therefore, startup time is not synonymous with the time to execute a data operation. A small program may spend most of its time initializing; in long-running services, this cost is amortized across many requests.

### Timing from a Fresh Process

To measure cold start, run each sample in a fresh process. Outside the process, use a high-resolution monotonic clock to measure from launch initiation until the program emits a ready signal.

For example:

~~~
for each sample:
    start = monotonic_clock()
    process = launch_program()
    wait_until_ready_signal(process)
    elapsed = monotonic_clock() - start
    record(elapsed)
    stop(process)
~~~

The ready signal must be clearly defined. If a program merely opens a socket and loads data in the background afterward, "socket opened" and "ready to serve queries" are two different milestones. Choose the milestone matching the user experience or service contract being evaluated.

Perform multiple independent launches. Do not take only the first run because the OS, file caches, machine state, and background tasks can cause results to fluctuate.

### Measuring Post-Startup Performance

If the goal is measuring operations, separate initialization from the timed region:

1. Launch the program.
2. Load or generate test data.
3. Build the data structure.
4. Run warm-up passes if the runtime needs to stabilize.
5. Start measuring the target operations.
6. Record results and stop measurement.

This does not mean omitting initialization cost from all reports. Report startup time and operation time separately so readers know at which stage the system pays the cost.

### JIT and Warm-Up

In a runtime with JIT compilation, code may run via an interpreter or unoptimized code before being compiled into optimized machine code. Thus, the first few calls can be noticeably slower.

Warm-up means executing representative operations before measuring. The number of warm-up iterations should be sufficient for performance and compilation state to stabilize, rather than picking an arbitrary number and assuming all programs behave identically. You can track per-batch timings to observe the stabilization trend.

Do not use warm-up when the primary goal is cold start or first-request latency. For real services, it may be necessary to report cold start, first-request latency, and steady-state latency.

## 2. Isolating Memory Allocation Cost

### Where Does Allocation Sit in the Measurement?

Allocation is requesting memory to store a new object or element. Costs can include:

- Finding a suitable memory block in the allocator.
- Updating metadata and aligning addresses.
- Initializing or zeroing memory contents.
- Growing the heap or requesting additional pages from the OS.
- Putting pressure on the garbage collector in managed runtimes.

Two measurement approaches answer different questions:

**Measuring operations on an existing structure:** build the structure and data before the timed region, then measure only the target search, traversal, or update.

**Measuring the full application path:** include node allocations, array expansions, object creation, and freeing or garbage collection just as the system runs in production.

If a real application must allocate a new node for every linked-list insertion, allocation cost is part of the workload and should not be excluded from the overall measurement. However, when comparing lookup cost alone, prepare data beforehand so allocation does not distort the result.

### Example: Dynamic Array vs. Linked List

Suppose `N` elements need to be added:

- A dynamic array can allocate a contiguous region and grow capacity in batches. Appending is typically `O(1)` amortized, though resizing may copy `O(n)` elements.
- A linked list typically allocates one node per element. Inserting at the head or a known position can be `O(1)` in pointer updates, but incurs allocator and node-metadata overhead.

Measuring only link updates without allocation measures only part of the operation. To know the actual cost of inserting new elements, include allocation and memory impact.

### Measuring Allocated Bytes

Besides time, record:

- Total bytes allocated in an operation or batch.
- Number of allocations.
- Average object size and size distribution.
- Live heap usage and peak usage.
- Number of backing-storage expansions.

You can use profilers, runtime counters, or allocator instrumentation. Verify whether the tool alters program behavior; tracking every single allocation can introduce significant overhead.

### Preventing the Compiler from Eliminating Work

If objects are created but their results are never used, the compiler may optimize away part or all of the work. Benchmarks must consume results in a way supported by the harness, such as checking a checksum or passing results into an observable sink.

Conversely, do not add heavy work inside the timed region just to "keep" results. Result consumption must be lightweight and applied equally across alternatives.

## 3. Isolating Garbage Collection Effects

### How Does GC Work?

In runtimes with automatic memory management, unreferenced objects may be reclaimed later. GC may run when the heap hits a threshold, when allocation pressure rises, or according to runtime policy.

Some collectors pause application threads for a period (stop-the-world); others perform part of their work concurrently with the application. Regardless of implementation, GC can affect:

- Latency due to pauses.
- CPU throughput due to collection work.
- Memory headroom needed to avoid overly frequent collections.
- Locality as objects are moved or memory regions are reused.
- Tail latency when a request coincides with a GC phase.

Thus, two structures with similar average operation times can still have different p99 latencies if one creates many temporary objects.

### Designing Two Experiment Types

**Experiment on preallocated data:** build the structure and elements before the timed region, then measure lookups or traversals. The goal is to limit GC triggered by data setup during measurement.

**Realistic allocation workload experiment:** run sequences of inserts, deletes, updates, and queries long enough for GC to occur under operating conditions. The goal is to measure allocation, collection, and the latencies users may encounter.

The two results answer different questions. Do not disable GC during measurement and treat that result as representative of an application that always runs with GC.

### Do Not Arbitrarily Force GC Before Every Sample

Manually calling a GC trigger before each sample can produce an unrealistic heap state. It also adds pause time and can warm or cool caches in unnatural ways. Some runtimes do not even guarantee that the request triggers an immediate full collection.

If a clean heap state is needed, describe preparation clearly and measure preparation cost separately. For long-running workloads, let GC run naturally and record collection counts, pause times, and reclaimed volume.

### GC Metrics to Record

| Metric | Meaning |
|---|---|
| Allocation rate | Rate of allocation, e.g., bytes/second |
| Allocated bytes/op | Average bytes allocated per operation |
| GC count | Number of collection cycles by generation or type |
| GC pause time | Time application threads are paused or affected by GC |
| Heap occupancy | Amount of heap currently in use |
| Promotion rate | Rate at which long-lived objects move to older generations/regions |
| Tail latency | p95/p99 latency revealing rare but long pauses |

Exact metric names and availability depend on the runtime. Document the tools and metric definitions when reporting.

## 4. Isolating Caching Effects

The word "cache" can refer to several distinct layers. Do not conflate them into a single concept.

### CPU Caches and TLB

CPUs have multiple cache levels, typically L1, L2, and L3/LLC. Caches keep data lines close to the CPU to reduce RAM access latency. The TLB caches virtual-to-physical address translations; TLB misses can incur page-table walk overhead.

Arrays store elements contiguously, so accessing one element can bring neighboring elements into the same cache line. Linked lists usually chase pointers from node to node; if nodes are scattered, the CPU struggles to predict the next address and may suffer frequent cache misses.

This explains why two structures with the same `O(n)` traversal complexity can have vastly different actual runtimes.

### Warm Cache vs. Cold Cache

- **Warm cache:** needed data, or most of it, already resides in the relevant cache.
- **Cold cache:** needed data is not yet in that cache and must be fetched from a lower memory tier.

To measure warm-cache performance, run one or more scans over the data before starting measurement. Specify which cache is being warmed: CPU cache, OS page cache, or application cache.

Measuring cold-cache performance requires controlling the specific cache layer. Restarting a process does not necessarily flush the OS page cache or clean all hardware caches. Flushing OS caches may require admin privileges and affect other processes; do not use such operations without explicitly documenting experimental conditions.

A more practical way to study CPU caching is varying the working set:

- Working set smaller than target cache: data can fit in cache after warm-up.
- Working set larger than LLC: data cannot fit entirely in the last-level CPU cache.
- Sequential access: exploits spatial locality and hardware prefetching.
- Random access: reduces address predictability and increases cache/TLB pressure.

Working-set size must count metadata and auxiliary structures, not just payload.

### Application Cache vs. OS Page Cache

An application cache may store query results, parsed records, or decoded objects. The OS page cache stores file pages in RAM to reduce storage device reads. These are distinct from CPU caches.

If a benchmark reads files, the first read may hit storage I/O while subsequent reads may hit the page cache. If a benchmark calls an API with an application cache, the first call queries the data source while subsequent calls return cached results. State clearly which path is being measured.

Do not label a result "cold disk read" if you merely restarted the process while the file remained in the OS page cache.

## 5. Designing Experiments to Isolate Each Factor

### Building an Experiment Matrix

Instead of mixing all factors in a single run, design scenarios with clear targets:

| Scenario | Startup | Allocation in Timed Region | GC | Cache State | Question |
|---|---|---|---|---|---|
| A. Cold start | Fresh process | Follows real startup path | Natural | Documented | How long until ready? |
| B. First operation | Fresh process | Follows first operation | Natural | First access | What is the first-operation latency? |
| C. Steady-state | Started and warmed up | No test-data creation | Minimized from setup | Warm | What is steady-state operation cost? |
| D. Allocation-heavy | Started | Allocates per workload | Natural | Recorded warm/cold | How do allocation and GC affect it? |
| E. Preallocated | Started | Data created beforehand | Monitored | Warm | What is operation cost without allocation? |
| F. Large/random working set | Started | Per workload design | Natural or recorded | Exceeds target cache, random access | How does locality affect it? |

The matrix does not require running every combination. Pick scenarios that directly answer your design questions while holding other factors constant when comparing two structures.

### Microbenchmark Flow

A simple operation benchmark can be structured as follows:

~~~
prepare:
    data = create_test_data()
    structure = build_structure(data)
    queries = create_representative_queries()

warm_up:
    repeat until runtime_is_stable:
        run_operations(structure, queries)

measure:
    gc_before = read_gc_counters()
    alloc_before = read_allocation_counter()
    start = monotonic_clock()

    result = run_operations(structure, queries)
    consume(result)

    elapsed = monotonic_clock() - start
    alloc_after = read_allocation_counter()
    gc_after = read_gc_counters()

report:
    elapsed
    elapsed / operation_count
    alloc_after - alloc_before
    gc_after - gc_before
~~~

Data generation, structure construction, and query generation sit outside the measured region when the goal is operation cost on an existing structure. If the goal is measuring structure construction, move only construction into the measured region and do not mix it with query time.

The clock used for timing should be a monotonic clock, unaffected by system wall-clock adjustments. For very short operations, timing a single call can be noisy due to timer overhead; measure a large enough batch and divide by operation count, keeping batch size identical across options.

### Using Identical Data and Operations

When comparing an array and a linked list:

- Use the same set of values and the same logical order.
- Execute the same number of lookups or traversals.
- Use the same query distribution, such as the same indices or keys.
- Separate build time from query time when comparing queries.
- When measuring build time, use the same data source and include allocation for both.
- Do not allow one option to use a result cache or secondary index that the other lacks.

To study sequential versus random access, create two separate workloads. Do not change the access pattern between compared structures, as the comparison would no longer share equal conditions.

## 6. Repetition, Statistics, and Noise Control

A single measurement is not enough to draw conclusions. Performance fluctuates due to scheduling, background tasks, CPU frequency scaling, temperature, cache state, GC, and other processes.

### Sampling Practices

- Run multiple independent trials; for JIT programs, consider multiple fresh processes to avoid measuring a single runtime state.
- Interleave or shuffle the order of alternatives so one structure is not always measured on a cool machine or freshly warmed cache.
- Keep operation counts, data, and conditions identical across samples.
- Record individual samples rather than storing only the mean.
- Use the median to reduce sensitivity to outliers; use p95/p99 when tail latency matters.
- Report dispersion, such as IQR or confidence intervals, alongside sample count.

The mean can be useful for total throughput but is easily skewed by a single long GC pause. The median reflects typical behavior; p99 reveals rare slowdowns that can hurt user experience.

### Controlling the Environment

Record at minimum:

- CPU, core count, RAM, and storage device.
- OS, runtime, compiler version, and optimization flags.
- Heap size, GC policy, and allocator settings if applicable.
- Data size, key distribution, read/write ratio, and access pattern.
- Thread count, warm-up duration, and repetition count.
- Cache state intentionally established or how that state was determined.

Avoid running benchmarks alongside large builds, antivirus scans, file syncing, or unrelated CPU/disk loads. If a shared CI environment cannot be fully controlled, document it as a noise source and avoid treating small differences as definitive conclusions.

### Do Not Subtract Overhead Mechanically

You can measure an empty loop to estimate harness overhead, but you should not always subtract empty-loop time from benchmark time and treat the remainder as "true time." Compilers can optimize two code snippets differently; timers, branches, result consumption, and caches also interact.

Keep overhead small by measuring sufficiently large batches, using the same harness for all alternatives, and documenting the methodology. If applying adjustments, present both raw measurements and the adjustment method.

## 7. Reading Results and Avoiding Misinterpretation

Suppose an experiment traversing `N` elements yields:

| Structure | Warm Cache | Working Set Larger Than LLC |
|---|---:|---:|
| Array | 8 ms | 31 ms |
| Linked list | 19 ms | 86 ms |

The numbers above are illustrative examples only. The results suggest the array benefits from contiguous access and better locality. However, verify that both options used the same element count, traversal order, data preparation, and allocation accounting.

If the linked list was allocated node by node while the array was allocated once, the difference may reflect both the allocator and memory layout. That can be a genuine implementation cost, but the entire gap should not be attributed solely to algorithmic operation count.

### Use Hardware Counters When Needed

Profilers or hardware performance counters can help observe:

- Cache references and cache misses.
- CPU cycles and instruction counts.
- Branch misses.
- TLB misses.
- Page faults.
- Memory bandwidth.

These counters help test hypotheses, such as whether a linked list is slow due to cache misses. However, readings depend on CPU, OS, tooling, and event definitions. Use them alongside wall-clock measurements rather than treating a single counter as complete proof.

### Distinguish Correlation from Causation

If a benchmark shows a GC pause alongside a slow sample, that alone does not prove GC was the sole cause. A larger heap might increase cache misses, or the workload in that sample might create more objects. Design a control experiment: keep the workload fixed, vary allocation policy, or observe GC counters across multiple runs.

Similarly, a working set larger than LLC typically increases RAM traffic, but not every gap comes from cache alone. Memory bandwidth, TLB, prefetching, and data layout can also contribute.

## 8. Common Mistakes

**Timing from launch and drawing algorithmic conclusions.** Runtime loading or JIT can dominate the operation. Report startup separately from steady-state.

**Warming up a benchmark meant to measure cold start.** Warm-up removes the very cost you wanted to observe. Match the procedure to the measurement goal.

**Building data in one option while reusing it in another.** That is an unfair comparison. Isolate setup or include setup for both.

**Disabling GC and inferring real application performance.** Results only describe an altered environment. Include a workload measurement with natural GC if the application uses GC.

**Forcing GC before every sample.** This can produce an unrepresentative heap and cache state while adding overhead.

**Restarting a process and calling it a cold cache.** The OS page cache and hardware caches are not necessarily cleared when a process exits.

**Measuring once or reporting only the mean.** A single pause or background task can skew conclusions. Repeat runs and report distributions.

**Not consuming results.** The compiler can eliminate work that produces no observable effect.

**Using data that is too small.** Data can fit in cache and fail to represent production scale. Test multiple working-set sizes.

**Putting heavy profilers inside timing runs.** Instrumentation can alter the very behavior under observation. Separate diagnostic profiling from final timing measurements.

## Practical Workflow

When evaluating a data structure, proceed in order:

1. **State the measurement question:** do you need cold start, first operation, steady-state, allocation cost, or cache efficiency?
2. **Define timing boundaries:** where does timing start and end; which monotonic clock is used?
3. **Standardize data:** same element count, same distribution, and same operations.
4. **Isolate setup:** place initialization and structure building outside the timed region when they are not the subject of study.
5. **Design allocation variants:** one preallocated scenario and one scenario allocating per workload.
6. **Record GC:** keep runtime configuration consistent and capture pauses, allocation rate, and heap usage.
7. **Design working sets:** test data fitting in cache and data exceeding the target cache; separate sequential and random access.
8. **Warm up appropriately:** warm up only for steady-state; do not warm up cold-start measurements.
9. **Repeat and shuffle:** collect multiple samples under equivalent conditions.
10. **Report full context:** timings, percentiles, dispersion, allocated bytes, GC, cache, and environment.

## Conclusion

Benchmark time reflects more than just the algorithm. Startup can dominate the first run; allocation increases memory cost and GC pressure; GC affects both throughput and tail latency; caching and locality determine which memory tier serves the data.

To compare data structures fairly, define goals clearly, keep workloads equivalent, and isolate each cost source via controlled scenarios. Reporting operation time alongside memory cost and cache conditions explains why a structure is faster and indicates whether the conclusion carries over to real workloads.
