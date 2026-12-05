# Allocation, garbage collection, and runtime environment variance

Two runs of the same algorithm on the same dataset can still produce different running times and memory usage. One major reason is data lifecycle: how many objects the program creates, how long it retains them, when it frees them, and how much work the allocator must do. In languages with a garbage collector (GC), cost also depends on when collection runs, how much live data exists, and how GC coordinates with running threads.

In addition, the runtime environment can change between measurements: JIT may not have warmed up stably, GC may have just run, CPU frequency may shift, the process may be preempted by the operating system, caches may be cold, page faults may occur, or threads may run on different NUMA nodes. Without isolating these factors, benchmarks easily mistake environmental variance for properties of the algorithm.

This lesson presents how to analyze allocation, garbage collection, and runtime environment variance in empirical measurement. The goal is to build explainable measurements: knowing how much the program allocates, how much it retains, what GC does, and which background factors can alter results.

This lesson belongs to the **Empirical Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions across input scales.

## Learning objectives

After this lesson, you can:

- Distinguish allocations, live memory, retained memory, and committed heap capacity.
- Describe the allocation path across stack, heap, allocator, and thread-local regions.
- Explain object lifecycles and common garbage collection mechanisms.
- Distinguish allocation rate, live set, retained heap, and GC counts.
- Analyze the impact of GC pauses, concurrent collection, and allocation pressure.
- Identify variance caused by JIT, CPU, scheduler, cache, page faults, and NUMA.
- Design benchmarks that control warm-up, heap state, GC, and the runtime environment.
- Report time, latency, memory, and variance using appropriate metrics.

## 1. Memory of a process and data lifecycle

A program uses multiple memory regions with different purposes and lifetimes. Exact layout depends on language, compiler, runtime, and ABI, but a conceptual model typically includes:

~~~text
Tiến trình
├── Code và dữ liệu tĩnh
├── Stack của từng luồng
├── Heap / vùng cấp phát động
├── Runtime metadata và JIT code
└── Mapping, buffer và vùng nhớ thư viện
~~~

### 1.1. Stack

The stack typically holds call frames, return addresses, local variables whose lifetime is tied to a call, and some temporary values. Creating or destroying a stack frame usually requires only adjusting the stack pointer, so cost is small and predictable.

However, not every local variable is guaranteed to stay on the stack. The compiler can keep variables in registers, eliminate variables, or move objects to the heap if they escape the safe scope of the call. Specific rules depend on the language and optimizations.

### 1.2. Heap

The heap serves data with dynamic lifetimes, not simply tied to a single function call. For example:

- Lists or trees built at runtime.
- Objects returned from a function and kept in use.
- Buffers whose sizes are determined from input data.
- Structures shared across multiple threads.

Heap allocation typically requires finding or obtaining a sufficiently large region, updating metadata, and possibly synchronizing with other threads. Deallocation can return memory to the allocator, coalesce free blocks, or leave regions for later allocations. Therefore, cost is not necessarily a constant independent of allocator state.

### 1.3. Logical objects and actual memory may not match

A logical object may include a header, data fields, alignment padding, and references to other objects. The object size seen from the program can be smaller than the actual capacity consumed in the heap.

For example, a list node with two references and an integer does not cost strictly the sum of its field sizes. The runtime may add headers, alignment, and metadata. Creating millions of small nodes can turn per-object overhead into a substantial share.

### 1.4. Allocation does not mean process memory growth

The allocator can reuse a freed block. Consequently, a program can allocate very many bytes over its execution while live heap size or resident set size (RSS) does not grow proportionally.

Conversely, the runtime may keep heap pages obtained from the operating system for reuse, so RSS stays high after objects are no longer alive. Cumulative allocated bytes must be distinguished from live memory and memory retained by the process.

## 2. Path of an allocation

A language-level object creation statement may pass through multiple layers:

1. The program requests creating an object of a specific size and alignment.
2. The runtime or allocator searches for a suitable memory region.
3. If the current region has room, the allocation pointer may simply advance.
4. If the current region is full, the allocator finds another block, acquires more pages, or requests memory from the operating system.
5. The runtime initializes the header and data fields per language rules.
6. The object is returned for program use.

The fast path can be very short; the slow path may require locks, searching, expanding the heap, or triggering GC. Hence, average cost of an allocation statement depends on request size, heap state, and contention levels.

### 2.1. Bump-pointer allocation

Inside a contiguous allocation region with sufficient space, the allocator can use a current pointer:

~~~text
allocate(size):
    p = next_free
    next_free = align(p + size)
    return p
~~~

Without complex checks, this operation amounts to a few arithmetic instructions and a bounds check. This is why allocation in some runtimes can be very fast when the allocation region has space.

When the region runs out of space, the program must take the slow path: acquiring a new region, running a collection, or asking the runtime for more memory. A benchmark measuring only a short snippet might accidentally measure only the fast path or only the moment a slow path just triggered.

### 2.2. Free lists and general-purpose allocators

A general-purpose allocator may manage free blocks via free lists or size classes. On allocation, it finds a matching block; on free, it updates management structures and may coalesce adjacent blocks.

External fragmentation arises when total free space is sufficient yet split into disconnected blocks, with no single block large enough for a request. Internal fragmentation arises when an allocated block is larger than requested, leaving unused remainder for that object.

### 2.3. Arenas, pools, and thread-local allocation

If a program creates many objects of the same size or similar lifetimes, pools or arenas can reduce per-object management overhead. An arena allocates many objects from one large region and frees the entire region when the processing phase finishes. A pool reuses blocks of matching sizes.

Some runtimes use thread-local allocation buffers to reduce lock contention across threads. When the local buffer runs out, the thread needs to request another region from the shared allocator.

These techniques can speed up execution yet have trade-offs: holding memory longer, increasing fragmentation, raising RSS, or leaving threads holding unused regions. Evaluations must measure both time and memory.

## 3. Object lifecycle and escape

An object's lifetime begins when memory is allocated and ends when the program no longer needs that object under the memory management model.

### 3.1. References and live objects

In automatic memory management systems, an object is typically considered alive if reachable from roots (GC roots), such as:

- Active reference variables on the stack or in registers recognized by the runtime.
- Static fields or global variables.
- Objects held by the runtime or executing threads.
- Certain references inside internal VM structures.

An object no longer referenced from any root can become garbage, though reclamation does not necessarily happen immediately when the last reference disappears.

### 3.2. Escape and lifetime

An object escapes its creation scope when stored in a longer-lived structure, returned to a caller, or shared with another thread. Non-escaping objects can be optimized by the compiler via allocation elimination or replacing the object with scalar values, if the language and runtime permit.

Example:

~~~text
function sumPair(a, b):
    pair = Pair(a, b)
    return pair.left + pair.right
~~~

If the compiler proves `pair` does not escape the function, it may avoid creating an actual heap object. However, one should not assume this optimization occurs by default; inspect the language, runtime, machine code, or profiling tools.

### 3.3. Allocation rate and live set

Two quantities to distinguish:

- **Allocation rate:** amount of newly allocated bytes per unit of time, e.g., MB/s.
- **Live set:** amount of memory belonging to live objects at a point in time or after collection completes.

A program can have a high allocation rate yet a small live set if it continuously creates and discards temporary objects. Another program can have a low allocation rate yet a large live set because it holds a cache or long-lived object graph.

### 3.4. Retained heap

Retained heap is the amount of memory that could be freed if an object or group of objects were no longer held by references. A root object can indirectly hold a large tree through child references.

For instance, a cache entry takes only a few dozen bytes yet references a large data structure. Evicting the cache entry can free the whole structure; conversely, an inadvertently kept reference can keep the entire structure alive.

Retained heap should not be equated with the shallow size of the root object alone or with bytes allocated throughout the program.

## 4. Automatic garbage collection

A garbage collector identifies objects no longer needed under the runtime's reachability rules and reclaims memory for reuse. GC reduces manual deallocation burden yet still consumes CPU, memory bandwidth, and can impact latency.

### 4.1. Mark-and-sweep

A basic GC model consists of two phases:

1. **Mark:** starting from GC roots, traverse references and mark reachable objects.
2. **Sweep:** scan the heap, reclaiming unmarked objects.

An advantage is collecting complex reference structures and object cycles. Mark cost depends on reachable objects and traversed references; sweep cost can depend on the size of the heap region scanned.

### 4.2. Copying collector

A copying collector divides memory into spaces. Live objects are copied to a target space; the source space can then be completely reused.

This enables fast allocation and avoids fragmentation within the copied space. However, collection cost depends on the volume of live data moved, and a sufficiently large target space must be reserved.

### 4.3. Generational GC

Many runtimes partition the heap by object age. A common hypothesis is that most objects die young, while long-lived objects represent a small fraction.

- **Young generation:** holds new objects; collections are frequent and scan a relatively small region.
- **Old generation:** holds long-lived objects; collections are typically less frequent yet can be more expensive.

When an old object references a young object, the runtime must track that using a card table, remembered set, or similar mechanism so young-generation collections do not miss references.

The "most objects die young" assumption does not hold for every workload. If an application continually creates long-lived structures or promotes too much, cost can rise in the old generation.

### 4.4. Concurrent and parallel collection

Parallel GC uses multiple threads to finish a phase faster, yet GC threads still consume CPU and memory bandwidth. Concurrent GC performs part of its work concurrently with the application to reduce pause times, yet must coordinate with reference writes and may have to rescan or fix up state.

A concurrent collector does not mean "zero pauses". Many collectors still have short stop-the-world phases to set up, finish, or synchronize.

### 4.5. Reference counting

Reference counting maintains the count of references to each object. When the count hits 0, the object can be reclaimed immediately.

This can provide more predictable deallocation timing, though every increment/decrement operation has cost. Reference cycles may not be reclaimed without an additional cycle-detection mechanism. Some systems combine reference counting with tracing collectors.

### 4.6. Destructors, finalizers, and off-heap resources

Memory is not the only resource. Objects may hold file handles, sockets, locks, GPU buffers, or database connections. Memory collection does not guarantee off-heap resources are released on time.

Use deterministic resource-closing mechanisms like `close`, `dispose`, RAII, or `try/finally` per the language. Finalizers or GC-collection callbacks are usually unsuitable for managing resources needing timely release.

## 5. GC costs and metrics to monitor

GC affects both throughput and latency. A measurement recording only total time may fail to reveal the cause of slowness.

### 5.1. Allocation pressure

Allocation pressure is the rate of creating new objects relative to reuse or collection capacity. High allocation rates can quickly fill allocation regions and trigger frequent GC.

If each request allocates A bytes and the system handles R requests per second, allocation volume is roughly:

~~~text
allocation_rate = A * R bytes/second
~~~

For example, if each request creates 40 KiB and the system processes 5,000 requests/second, the allocation rate is approximately 200,000 KiB/s, or about 195 MiB/s in binary units. This is newly created bytes, not live heap growing at the same rate.

### 5.2. Live set and heap occupancy

Live set measures still-living data. Heap occupancy typically describes the amount of heap in use or occupied as defined by the runtime. These two values can differ due to uncollected garbage, empty heap regions, fragmentation, and metadata.

When measuring, know whether figures were taken before GC, after GC, or at an arbitrary point. Comparing two runs at different collection states can yield wrong conclusions.

### 5.3. Pause time and total GC time

Useful metrics include:

- Number of young/minor collections and old/major collections.
- Total GC time in the run session.
- Maximum, median, and high quantiles of pause time.
- Concurrent GC time and GC CPU usage.
- Bytes allocated between collections.
- Live bytes, promotions, and volume of data moved.

Small total GC time does not guarantee good latency. A single long pause can cause timeouts even when total collection time is modest.

### 5.4. Throughput and pause times

Application throughput can drop if GC consumes substantial CPU or memory bandwidth. Pause times directly affect waiting requests if the collector halts application threads.

For interactive services, report p50, p95, p99, or suitable latency quantiles alongside throughput. Means can hide rare yet very long pauses.

### 5.5. Example distinguishing allocation and live set

A loop creates temporary strings and retains only the final result:

~~~text
result = empty
for i in 1..N:
    temp = format(i)
    result = combine(result, temp)
~~~

If `temp` from the previous iteration is no longer referenced, those objects can become garbage. Cumulative allocation can scale with N, while live set consists only of result, the current temp, and some runtime objects.

Conversely, if the program appends every temp to a list and keeps the list until the end, live set grows with N. Identical object creation counts with different lifetimes lead to different heap and GC pressures.

## 6. Variance from the runtime environment

Measured time reflects more than the algorithm. It also incorporates effects from the runtime, OS, and hardware.

### 6.1. JIT compilation and warm-up

In runtimes with a just-in-time compiler, code is compiled or optimized while the program runs. Initial runs may execute via an interpreter or lightly optimized code; once a method is hot enough, the runtime can compile a faster version.

Warm-up does not merely reduce time. JIT can change inlining, code layout, escape analysis, and allocation strategies. A benchmark measuring the very first run may reflect startup; a benchmark measuring after warm-up reflects a steadier state.

Define whether the measurement question is cold start, startup time, steady-state throughput, or latency of a single request after the system is warm.

### 6.2. CPU frequency, turbo, and thermal throttling

CPU frequency can vary with load, power limits, and temperature. A short benchmark can run at high turbo boost, while a long benchmark heats the CPU and lowers frequency.

Other processes also compete for power and CPU resources. Therefore, record CPU model, power policy, thermal state if available, and run duration.

### 6.3. Scheduler and context switches

The OS can pause a process to run other tasks. Thread migration across cores loses part of local cache state; context switches can also alter the working set.

In multithreaded benchmarks, scheduler and affinity affect how threads are placed. Two runs on the same core count with different placement can have different times.

### 6.4. Cache and TLB

CPU caches retain recent data and instruction lines. The TLB caches virtual-to-physical address translations. Cold cache or TLB misses can make an initial pass slower than subsequent passes.

Working set size, access order, cache contention, and page size all have effects. When benchmarking an algorithm with large data accesses, separate cold-cache and warm-cache measurements if both are meaningful.

### 6.5. Page faults and page allocation

Touching a memory page for the first time can trigger a page fault for the OS to allocate the page or load its contents. A measurement counting only virtual address allocation without writing to pages may miss page-touch costs.

First-touch policy on NUMA systems can place physical pages near the node of the first accessing CPU. If another thread on a remote node uses the data, accesses may traverse inter-node links and run slower.

### 6.6. NUMA and memory placement

On NUMA machines, RAM access time depends on the node holding the page and the node running the thread. Initializing data on one node and processing it on another can cause remote-memory accesses.

For repeatable benchmarks, control or record CPU affinity, memory policy, socket count, and data initialization method. Not every system is NUMA; where absent, omit this factor rather than assuming it.

### 6.7. I/O and background tasks

File reads, log writes, disk syncs, network traffic, and background processes can intrude into measured time. If the benchmark generates data immediately before the timed region, page cache or I/O costs can leak into algorithm results.

Clarify whether the benchmark measures core in-memory processing or the entire path including reading, parsing, allocating, processing, and writing results.

## 7. Designing controlled benchmarks

A good benchmark defines metrics to measure beforehand, builds representative workloads, and controls factors that could shift results. One should not start by running a loop and taking a single timing number.

### 7.1. Define the measurement question

First select a concrete question:

- What is the allocation cost per object?
- How does allocation rate change as request rate increases?
- What is the live set after collection?
- How much CPU does GC consume or how long are pauses?
- Does a pool/arena reduce latency while increasing retained memory?
- How do results differ between cold start and steady state?

Each question needs an appropriate measurement. Total time alone cannot answer all of them.

### 7.2. Separate setup from the timed region

If measuring processing operations, create data and configure the environment before the timed region. If measuring end-to-end, keep setup inside the timed region and state so clearly.

Example benchmark skeleton:

~~~text
prepare_input()
warm_up_if_measuring_steady_state()
reset_or_record_gc_state()

start_measurement()
run_workload()
stop_measurement()

record_latency_throughput_allocations_gc_memory()
~~~

Do not force GC between measurement rounds without explaining the purpose. Manual GC calls can alter heap, cache, and scheduling; they do not represent natural application behavior.

### 7.3. Control JIT and warm-up

For JIT runtimes, run sufficient warm-up to reach steady state if that is the goal. Observe timings across rounds to check stabilization, rather than picking an arbitrary fixed iteration count.

If the goal is startup, do not warm up before measuring. Run a fresh process per sample or use a controlled startup measurement procedure.

Do not merge cold-start and steady-state into a single average because they describe two different deployment situations.

### 7.4. Control GC and heap state

One of the following approaches can be chosen:

- Measure the workload under natural GC conditions and record every collection.
- Establish a heap snapshot or baseline before the timed region to compare runs.
- Measure allocation-heavy workloads and low-allocation workloads separately.
- Record clearly whether GC is explicitly invoked.

When comparing two algorithms, run them under equivalent heap states or repeat enough times so random state does not dominate. Do not let algorithm A run right after a major collection while algorithm B runs when the heap is nearly full without controlling order.

### 7.5. Repetition and statistics

Running time can fluctuate. Run multiple independent trials, save raw samples, and report suitable statistics:

- Median (p50): less sensitive to a few large outliers.
- p90, p95, p99: describe the latency tail.
- Mean and standard deviation: useful when distribution and goal fit.
- Min: should only serve as a reference for low-noise states, not represent typical experience.

In latency benchmarks, distributions are typically right-skewed due to GC, scheduler, or I/O. Means can be pulled up by a few long pauses; reporting only the mean hides distribution shape.

### 7.6. Randomize execution order and avoid bias

When comparing multiple versions, alternate or randomize execution order so one version is not always measured under cooler CPU, warmer cache, or emptier heap conditions.

Input data also needs diversity and recorded seeds. If an algorithm has data-dependent behavior, a single input pattern can produce biased results.

### 7.7. Record the environment

A benchmark report should record:

- CPU, core count, sockets, RAM, and operating system.
- Runtime, VM, compiler, and library versions.
- Heap, GC, allocator, and JIT flags if applicable.
- Thread count, affinity, and NUMA policy.
- Source code version, build configuration, and optimization flags.
- Data source, size, distribution, and seeds.
- Warm-up, cache, page cache, and GC states.

Without recording runtime version and GC settings, results are hard to reproduce after environment upgrades.

## 8. Memory metrics to distinguish

A report should distinguish at least the following metrics:

| Metric | Meaning | Question answered |
| --- | --- | --- |
| Allocation bytes | Total newly allocated bytes in the interval | How much new data does the program create? |
| Allocation count | Number of objects or blocks created | Are too many small objects created? |
| Allocation rate | Bytes allocated per second | What is the garbage creation rate? |
| Live heap | Live data after a checkpoint or collection | How much does the application actually retain? |
| Retained heap | Data held indirectly by a root/reference | What prevents memory from being freed? |
| Heap committed/reserved | Heap space requested or reserved by the runtime | How much memory space is the runtime holding? |
| RSS | Physical pages resident for the process per the OS | How much physical RAM does the process occupy? |

These metrics cannot be directly summed or substituted for one another. RSS can include code, stacks, native allocations, memory mappings, and heap; live heap is usually only a portion.

### 8.1. Measuring allocation levels

Bytes and allocation counts can be counted over a workload interval. When comparing two implementations, normalize per unit of work:

~~~text
bytes_per_operation = allocated_bytes / completed_operations
allocations_per_operation = allocation_count / completed_operations
~~~

Normalizing per completed operation allows comparison when throughput differs across versions. Comparing only allocation bytes per second can make a faster version look like it allocates more even though each request creates fewer objects.

### 8.2. Measuring live set and retained heap

Measure live heap at the same point in the application lifecycle, such as after workload completion and after a collection per a stated procedure. To find retained heap, analyze the reference graph or use a heap profiler to identify reference chains keeping objects alive.

A single snapshot does not always reveal the cause. Comparing before/after snapshots of a phase, inspecting dominator trees, or checking retained sizes can identify which structure holds most of the heap.

### 8.3. Measuring RSS and native memory

RSS is useful when caring about how much RAM a process consumes on the OS. However, RSS does not equal live object bytes. Native buffers, libraries, stacks, JIT code, mapped files, and empty heap pages can still remain in RSS.

If RSS stays high after GC, an object leak is not necessarily present. The runtime may retain pages for reuse. Inspect live heap, retained heap, native memory, and RSS trends over time before concluding.

## 9. Benchmark example: temporary objects vs. buffer reuse

Suppose a parser reads many records. Approach A creates a token object per field; approach B reuses a mutable buffer or object within processing a single record.

~~~text
# Cách A: tạo đối tượng tạm
for record in records:
    token = new Token(record.field)
    consume(token)

# Cách B: tái sử dụng vùng đệm
buffer = new TokenBuffer()
for record in records:
    buffer.set(record.field)
    consume(buffer)
~~~

Approach B can reduce allocation count and allocation rate. Yet if `consume` retains a reference to the buffer rather than reading its contents immediately, previous results can be overwritten and the algorithm becomes incorrect. Safe reuse requires clearly defining ownership and data lifetimes.

### 9.1. Metrics to compare

- Processing time per record and throughput.
- Bytes allocated per record.
- Objects per record.
- Live heap and retained heap after workload.
- GC count and total/p99 pause times.
- RSS and native memory if the buffer uses native memory.

### 9.2. Potential trade-off outcomes

Buffer reuse can reduce GC yet increase mutable state, require synchronization, or restrict parallel processing. If one buffer is shared across threads, lock contention can erase gains. If each thread keeps its own buffer, memory can scale with thread count.

Thus, one cannot conclude approach B is better merely because it allocates less. Correctness, time, memory, and scalability must be checked simultaneously.

## 10. Example: GC pauses and tail latency

A service processes requests typically taking a few milliseconds. At certain moments, GC executes a stop-the-world phase and pauses application threads. Waiting requests can be stretched out, creating a high p99 while p50 remains nearly unchanged.

Suppose a latency sample set has most requests around 5 ms while some requests are stretched to 80 ms during GC pauses. The mean rises, yet the median may remain near 5 ms. Looking only at p50 misses the tail latency problem; looking only at max makes the report overly sensitive to a single outlier.

Correlate the latency timeline with GC logs or profiler events. If latency spikes coincide with pause timestamps, there is evidence of a relationship. Still, temporal correlation does not always prove GC is the sole cause; scheduler, I/O, or CPU contention can occur concurrently.

## 11. Designing experiments to isolate causes

When results fluctuate, vary one group of factors under control to pinpoint the cause:

1. Hold input and runtime fixed, vary allocation rate.
2. Hold allocation rate nearly fixed, vary live set.
3. Hold workload fixed, vary heap limit or GC configuration.
4. Compare cold-start and steady-state separately.
5. Compare single-threaded and multithreaded execution.
6. Compare local memory and remote NUMA placement if supported by the platform.
7. Separate in-RAM processing from file reads/writes.

Do not change multiple factors simultaneously and attribute timing changes to a single cause. If heap size, thread count, and runtime change together, it is impossible to tell which factor caused the difference.

### 11.1. Experimental matrix

| Factor | Test levels | Observed metrics |
| --- | --- | --- |
| Allocation rate | Low / medium / high | GC frequency, CPU, throughput |
| Live set | Small / near heap limit / large | Pauses, occupancy, RSS |
| Warm-up | Cold / warm / steady | Startup and latency |
| Threads | 1 / multiple | Contention, throughput, allocation per op |
| Heap limit | Small / medium / large | Collection frequency and pauses |
| Memory access | Local / remote NUMA | Latency and bandwidth |

Each configuration should be repeated, with seeds and environment parameters saved.

## 12. Reading results and diagnosing

Some common symptoms:

- **High allocation rate, low live set:** workload creates many temporary objects. Check if object churn can be reduced or operations batched.
- **Live set grows across phases:** application may be retaining data longer than expected or holding unnecessary references.
- **Frequent GC with short pauses:** collector may be collecting young generation frequently; check total GC CPU and throughput.
- **Long pauses, heap near limit:** check live set, promotion, old-generation collections, or heap configuration.
- **High RSS yet low live heap:** check native memory, committed heap, fragmentation, and pages retained by the runtime.
- **Time drops after a few rounds:** may be due to JIT, cache warm-up, or page cache, not necessarily algorithm changes.
- **Fast on one thread, slow on many:** check allocator contention, locks, false sharing, GC coordination, and RAM bandwidth.
- **Stable p50 yet fluctuating p99:** check GC pauses, scheduler, I/O, and rare events.

These symptoms are diagnostic hypotheses, not automatic conclusions. Cross-check logs, profilers, and controlled experiments.

## 13. Common mistakes

- **Equating allocations with memory in use:** cumulative allocated bytes can be large while live set is small.
- **Equating RSS with live heap:** RSS includes many memory regions beyond heap objects.
- **Assuming GC is free:** GC consumes CPU, bandwidth, and can cause pauses.
- **Assuming GC always runs immediately when references vanish:** collection timing is decided by the runtime.
- **Measuring once and concluding:** JIT, GC, scheduler, and cache create variance across runs.
- **Failing to distinguish startup and steady-state:** the two modes answer two different performance questions.
- **Forcing GC between samples without stating so:** alters runtime state and can yield unrepresentative benchmarks.
- **Reporting only the mean:** can hide tail latency and long pauses.
- **Optimizing allocation away while breaking lifetimes:** buffer reuse can overwrite data still needed.
- **Ignoring native memory and off-heap resources:** sockets, file handles, or GPU buffers are not managed like heap objects.
- **Failing to control threads and NUMA:** differing placement can change access times.
- **Changing multiple factors simultaneously:** prevents identifying the cause of differences.

## 14. Self-check exercises

### Exercise 1: Allocation rate

A request creates 24 KiB of new data. The system handles 4,000 requests per second. Compute the approximate allocation rate in MiB/s.

**Suggested answer:** 24 × 4,000 = 96,000 KiB/s. Dividing by 1,024 gives about 93.75 MiB/s. This is newly allocated volume, not live heap growing per second.

### Exercise 2: Allocation and live set

A loop creates 10 million temporary objects but retains only the last 100 objects. Can we conclude the heap live set is 10 million objects? Why?

**Suggested answer:** no. If earlier objects are no longer referenced, they can become garbage. Cumulative allocation count is 10 million, but live set after collection may be only close to 100 objects plus auxiliary data.

### Exercise 3: RSS after GC

After a GC cycle, live heap drops from 2 GB to 500 MB, yet RSS stays near 2 GB. State two possible reasons.

**Suggested answer:** the runtime retains acquired heap pages for reuse; RSS also contains native memory, stacks, code, or mappings. Measure committed heap and native allocations additionally.

### Exercise 4: Tail latency

Service p50 is stable yet p99 spikes sharply. Which events should be checked?

**Suggested answer:** GC pauses, scheduler/context switches, page faults, I/O, lock contention, CPU throttling, and background events coinciding with latency spikes.

### Exercise 5: Warm-up

You want to measure cold-start of an application with JIT. Should warm-up be run before the timed region? Why?

**Suggested answer:** no. Warm-up alters JIT state and hides startup cost. A fresh process must be run per a consistent cold-start procedure.

### Exercise 6: Buffer reuse

One version reduces allocations by sharing one buffer across multiple threads. State two risks to check.

**Suggested answer:** race conditions or overwriting data before another thread finishes using it; lock contention when synchronizing. Thread-local buffers avoid some races yet scale memory with thread count.

### Exercise 7: Experimental design

You suspect GC increases p99. Propose metrics to record to test the hypothesis.

**Suggested answer:** per-request latency timestamps or p50/p95/p99 histograms; GC start/end and pause durations; collection counts, allocation rate, heap occupancy/live set; CPU and throughput; correlate timelines and repeat under a fixed workload.

## Conclusion

Allocation cost depends on allocator path, object size and lifetime, heap state, contention levels, and memory reuse potential. With GC, distinguish allocation rate, live set, retained heap, heap occupancy, and RSS. GC reclaims unreachable objects yet still consumes CPU, bandwidth, and sometimes induces pauses directly affecting tail latency.

Empirical results are also shaped by JIT, warm-up, CPU frequency, scheduler, cache, TLB, page faults, NUMA, and I/O. A reliable benchmark must specify whether measuring cold-start or steady-state, control heap state, repeat multiple times, record latency quantiles, and gather appropriate allocation/GC metrics.

When seeing variance, treat it as a signal to diagnose with data: separate allocation from live memory, separate GC pauses from processing time, and separate algorithmic performance from environment state. Only after controlling these factors can two implementations be fairly compared and why one version is faster or more stable be explained.
