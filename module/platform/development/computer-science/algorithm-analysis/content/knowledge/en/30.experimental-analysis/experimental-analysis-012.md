# Measuring peak memory versus total allocated bytes

When evaluating an algorithm's memory, two questions are often confused: across the entire run, how many total bytes did the program allocate, and at any single moment, what is the maximum number of bytes it needed to hold simultaneously? These two quantities can differ dramatically. A loop can create and free the same buffer thousands of times, resulting in large total allocations while simultaneous live memory stays small. Conversely, a large data structure held until the end of the program can make peak memory high despite only a few allocation events.

Total allocated bytes reflect allocation volume (allocation traffic): the amount of work the allocator must handle during the run. Peak live memory reflects the volume of data coexisting simultaneously at the highest point. Retained heap memory, committed memory, and process resident set size (RSS) are yet other metrics, influenced by the allocator, runtime, and operating system. To draw sound conclusions about space complexity, pick the metric matching the question and document how it is measured.

This lesson belongs to the **Empirical Analysis** chapter of the module analyzing correctness, time, and memory of algorithms. The module combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Distinguish total allocation volume from peak live memory.
- Model allocation timing, deallocation timing, and the set of live objects.
- Distinguish live memory, reserved/committed heap, and RSS.
- Explain effects of garbage collection, allocators, fragmentation, and object pooling.
- Choose measurement tools suited to each memory question.
- Design benchmarks to compare allocation volume and peak memory.
- Relate empirical metrics to space complexity and auxiliary memory.

## 1. Two questions, two metrics

Suppose a program allocates many memory regions during execution. There are two ways to sum:

1. Sum the sizes of all successful allocations across the entire run.
2. At each point in time, sum the sizes of memory regions still alive; then take the maximum over time.

The first quantity is total allocation volume. The second is peak live memory under the chosen allocation and deallocation model.

Notation:

- \(A\): total bytes allocated during a run.
- \(L(t)\): bytes of allocated regions still live at time \(t\).
- \(L_{\max}\): maximum value of \(L(t)\) during the run.

When measured as a function of input size \(n\), we can write:

\[
A(n)=\text{total bytes allocated during a run on input }n
\]

\[
L_{\max}(n)=\max_t L(t)
\]

Both metrics have byte units, yet describe different aspects of memory behavior.

## 2. Defining total allocation volume

Suppose a run has \(q\) successful allocation events. The \(i\)-th event asks the allocator for \(s_i\) payload bytes. Counting only the payload sizes requested by the program, total allocation volume is:

\[
\boxed{A=\sum_{i=1}^{q}s_i}
\]

This is a sum over time, not the amount of memory needed simultaneously. A byte allocated, freed, and allocated again is counted at each allocation event.

### 2.1. Repeated allocation example

~~~text
for i = 1 to 1000:
    buffer = allocate(1 MiB)
    process(buffer)
    free(buffer)
~~~

If every allocation succeeds and each buffer is 1 MiB:

\[
A=1000\cdot 1\text{ MiB}=1000\text{ MiB}
\]

Total allocation volume is about 1,000 MiB, even though the program only needs to hold one loop buffer at a time if memory is freed before the next allocation.

### 2.2. Conventions must be explicitly stated

Allocated bytes can be reported under several conventions:

- **Requested bytes:** payload size requested by the program.
- **Usable or rounded bytes:** actual size reserved by the allocator for the block after rounding to a size class.
- **Allocator overhead:** metadata, headers, alignment, and management structures.
- **Runtime object bytes:** object size per runtime counters, which may include runtime headers.

Do not add figures from different conventions into one total. When comparing two programs, use the same calculation method or clearly explain why two tools report differently.

For realloc operations, tools may count the new size as a new allocation event, count only the increment, or follow allocator-specific rules. State the convention clearly to avoid misinterpreting total allocation volume.

## 3. Defining live memory over time

Consider the \(i\)-th allocation region:

- \(s_i\) is region size.
- \(a_i\) is the time the region is allocated.
- \(f_i\) is the time the region is freed.

In an explicit management model, the region is considered live at time \(t\) if:

\[
a_i\leq t<f_i
\]

The set of live regions at \(t\):

\[
\mathcal L(t)=\{i\mid a_i\leq t<f_i\}
\]

Total live bytes at that time:

\[
\boxed{
L(t)=\sum_{i\in\mathcal L(t)}s_i
}
\]

Peak live memory:

\[
\boxed{
L_{\max}=\max_t\sum_{i\in\mathcal L(t)}s_i
}
\]

This metric depends on the overlap of region lifetimes, not solely on the sum of their sizes.

In systems with garbage collection, when an object stops being referenced by the program and when the collector actually reclaims it can differ. Therefore, distinguish reachable live objects, heap occupancy at a moment, and memory still retained by the allocator or operating system.

## 4. Two programs with identical total allocations yet different peaks

Suppose both programs allocate a total of 1,000 MiB.

### Program A: sequential reuse

~~~text
for i = 1 to 1000:
    x = allocate(1 MiB)
    use(x)
    free(x)
~~~

If each region is freed before the next is allocated, peak live memory is approximately:

\[
L_{\max,A}\approx 1\text{ MiB}
\]

Total allocation volume:

\[
A_A=1000\text{ MiB}
\]

### Program B: retaining everything until the end

~~~text
items = []
for i = 1 to 1000:
    items.append(allocate(1 MiB))
use_all(items)
~~~

If all regions remain held until after the loop:

\[
L_{\max,B}\approx 1000\text{ MiB}
\]

Total allocation volume:

\[
A_B=1000\text{ MiB}
\]

The two programs have the same allocation volume yet peak live memory differs by about a thousandfold in this simple model.

| Metric | Program A | Program B |
|---|---|---|
| Allocation count | 1,000 | 1,000 |
| Total allocation volume | 1,000 MiB | 1,000 MiB |
| Peak live payload | Approx. 1 MiB | Approx. 1,000 MiB |
| Lifetime of each region | Short, non-overlapping | Nearly fully overlapping |

This example shows reporting only total allocated bytes is insufficient to conclude how much simultaneous memory a program needs.

## 5. Peak live memory differs from heap occupancy

Peak live memory is the total size of live objects or regions as defined by the tool. Heap occupancy typically describes the amount of heap space currently in use or marked as occupied by the allocator/runtime at a given moment.

The two values can differ:

- The heap may still hold freed blocks not yet returned to the OS.
- The allocator may retain arenas or pools to serve future allocations.
- Fragmentation may force reserved heap space to exceed total live payload.
- The runtime may delay reclaiming unreferenced objects.

Hence, peak live payload is usually helpful when analyzing data lifetimes; heap occupancy or committed heap is helpful when understanding pressure on the runtime heap.

## 6. Reserved heap, committed heap, and RSS

System tools can provide different metrics:

### 6.1. Reserved memory

Virtual address space set aside for the heap or memory regions. Reserved memory does not necessarily have corresponding physical pages or active usage yet.

### 6.2. Committed memory

Memory space the system or runtime has committed to provide under the platform's memory management mechanism. Exact definition depends on OS and runtime; committed does not equal total live object payload.

### 6.3. Resident Set Size (RSS)

RSS estimates the process pages currently resident in RAM. RSS may include:

- Heap pages.
- Thread stacks.
- Loaded program code and libraries.
- Other memory-mapped regions.

RSS is not a direct measurement of peak live payload. It may also count shared pages according to OS rules, so it does not always represent exclusive physical RAM of the process.

### 6.4. High-water mark

High-water mark is the highest usage recorded by the system during a monitoring window, such as peak RSS of the process. This metric depends on resource type and OS update behavior. State clearly whether high-water mark refers to RSS, committed heap, or another metric.

| Metric | Primary question |
|---|---|
| Total allocated bytes | How much allocation traffic occurred across the whole run? |
| Peak live memory | At the highest point, how much payload was simultaneously alive? |
| Heap occupancy | How much space is the heap holding at measurement time? |
| Heap reserved/committed | How much space has the runtime or OS reserved/committed for the heap? |
| Peak RSS | How many resident pages did the process ever hold per RSS? |

Do not substitute one metric for another without explanation.

## 7. Impact of garbage collection

In languages with garbage collection (GC), programs usually do not free objects directly. An object becomes garbage when no reference paths remain from GC roots, yet its memory is reclaimed only during a suitable collection cycle.

Thus there are at least three concepts:

1. **Reachable/live objects:** objects still reachable from roots.
2. **Garbage awaiting collection:** objects no longer reachable yet not yet reclaimed.
3. **Heap occupancy:** heap space occupied per runtime counters, potentially including uncollected regions.

A program can have a small live set yet large heap occupancy if GC has not run or has not reclaimed enough. Conversely, after a GC cycle, occupancy may drop while RSS has not dropped because the runtime keeps pages for reuse.

### 7.1. Allocation rate

If total allocation over interval \(\Delta t\) is \(A_{\Delta t}\), allocation rate can be defined as:

\[
\boxed{
R_A=\frac{A_{\Delta t}}{\Delta t}
}
\]

Common units are bytes/second or MiB/second.

High allocation rates can make GC run more frequently, especially when many short-lived objects are created. However, a high allocation rate does not automatically mean high peak live memory: short-lived objects can be reclaimed quickly.

### 7.2. Measuring live set in a GC environment

Profilers can estimate live set at a snapshot or after GC completes. A pre-GC snapshot may include much uncollected garbage; a post-GC snapshot usually lies closer to the reachable object set, yet measurements still depend on GC type, finalizers, weak references, and runtime.

Forcing GC before every measurement can alter program behavior, add overhead, and create states unrepresentative of normal operation. Use forced GC only when the measurement goal explicitly requires it and report that condition separately.

## 8. Impact of allocators and fragmentation

In manual memory management, calling free does not guarantee memory returns immediately to the operating system. The allocator may hold free blocks in arenas or internal caches to serve future allocations.

Fragmentation occurs when free space splits into pieces inconvenient for new requests. One can distinguish:

- **Internal fragmentation:** an allocated block is larger than payload due to size rounding, alignment, or size classes.
- **External fragmentation:** total free space may be sufficient yet cannot form a contiguous region suitable for a large request.

Therefore:

\[
\text{live payload}
\leq
\text{space retained by allocator}
\]

in many cases, though exact relations depend on the allocator and tool counting rules. Total allocated bytes also do not equal heap space the allocator must retain because the same region can be reused.

A loop repeatedly creating and freeing buffers can have low peak live payload yet keep RSS high after the first large allocation. This is not necessarily a memory leak; the allocator may retain pages for reuse.

## 9. Object pooling and memory reuse

An object pool pre-allocates a group of objects or buffers and reuses them. This can reduce allocation events and allocation volume observed at the allocator layer.

~~~text
pool = create_pool(100 buffers)
for request in requests:
    buffer = pool.acquire()
    process(request, buffer)
    pool.release(buffer)
~~~

Benefits:

- Reduces allocator call counts.
- Reduces object initialization and management overhead.
- Can reduce GC pressure because fewer short-lived objects are created anew.
- Can improve locality if buffers lie close together.

Trade-offs:

- The pool reserves memory upfront, making peak reserved or RSS higher than live need of a single request.
- Overly large pools hold idle memory.
- Pools need synchronization if accessed by multiple threads.
- Lifetimes must be managed to avoid reusing a buffer before old tasks finish.

Pooling can lower allocation volume while raising peak retained memory. Hence both metrics must be measured before and after optimizing.

## 10. Connection to space complexity

Space analysis of algorithms typically cares about how much memory is needed simultaneously to solve a problem. A standard metric is peak auxiliary space:

\[
S_{\mathrm{aux}}(n)=
\max_t\{\text{auxiliary bytes still needed at time }t\}
\]

This metric is close to peak live auxiliary memory, provided which memory counts as auxiliary is clearly defined.

Allocation volume:

\[
A(n)=\text{total bytes allocated during run}
\]

measures cumulative allocation. It can grow faster than peak space if the algorithm creates many temporary regions and frees them.

For example, an algorithm processing \(n\) elements across \(n\) passes, each pass creating a buffer of size \(\Theta(n)\), using it, and freeing it before the next pass:

\[
A(n)=\Theta(n^2)
\]

yet if only one buffer exists at a time:

\[
S_{\mathrm{aux}}(n)=\Theta(n)
\]

This is the difference between total allocation traffic and simultaneous memory.

## 11. Input, output, and auxiliary memory

When reporting space complexity, specify clearly whether counting:

- Input memory already existing before the algorithm runs.
- Output memory that must be created.
- Auxiliary memory allocated by the algorithm.
- Call stack of recursive calls.
- Runtime, library, or OS buffers.

For example, an in-place sorting algorithm may use \(O(1)\) or \(O(\log n)\) auxiliary memory depending on implementation, yet the program still occupies \(O(n)\) memory for the input array. If measuring total process RSS, both parts can appear.

A good report records separately:

\[
M_{\mathrm{total}}
=M_{\mathrm{input}}+M_{\mathrm{output}}+M_{\mathrm{aux}}+M_{\mathrm{runtime}}
\]

This is a conceptual breakdown; components may share pages or allocate in the same arena so system measurements cannot always separate them cleanly.

## 12. Example: quadratic total allocation yet linear peak

Suppose an algorithm has \(n\) loop iterations. Each iteration allocates a temporary array of \(n\) elements, processes it, and frees it.

~~~text
for i = 1 to n:
    temp = allocate_array(n)
    process_row(i, temp)
    free(temp)
~~~

Suppose each element occupies \(w\) bytes and no temporary regions overlap between iterations.

Each iteration allocates:

\[
wn\text{ bytes}
\]

Total allocation volume:

\[
\boxed{A(n)=n\cdot wn=\Theta(n^2)}
\]

Peak live payload:

\[
\boxed{L_{\max}(n)=wn=\Theta(n)}
\]

If changing order to keep all temporary arrays in a list until the end:

\[
L_{\max}(n)=wn^2=\Theta(n^2)
\]

while total allocation volume stays \(\Theta(n^2)\). Lifetimes and overlap determine the peak.

## 13. Example: low allocation volume yet high peak

Suppose a program allocates just one large region of \(n^2\) bytes and holds it throughout processing:

~~~text
matrix = allocate(n * n bytes)
process(matrix)
free(matrix)
~~~

Total allocation volume:

\[
A(n)=\Theta(n^2)
\]

Peak live payload:

\[
L_{\max}(n)=\Theta(n^2)
\]

Allocation event count is just one. Counting only allocation count or average bytes per event can miss very large simultaneous memory pressure.

## 14. Peak memory over time and concurrency

In multithreaded programs, multiple temporary regions can be created simultaneously. If each thread holds a buffer of size \(b\) and \(P\) threads are active:

\[
L_{\mathrm{buffers}}\approx Pb
\]

Increasing thread count from \(P\) to \(2P\) can double buffer memory even when total work stays unchanged.

For pipelines, stages can hold data for multiple elements processed concurrently. In-flight item count is an important variable:

\[
M_{\mathrm{pipeline}}\approx q\cdot s
\]

where \(q\) is simultaneously existing data units and \(s\) is average size per unit.

Therefore, parallel benchmarks must record thread count, queue depth, batch size, and active task count, not only \(n\).

## 15. Tools suited to each metric

No single tool accurately measures every kind of memory. Choose tools by question:

| Question | Appropriate metric/tool |
|---|---|
| How many total bytes were allocated? | Allocation profiler or allocator/runtime counters |
| How many bytes are currently live? | Heap profiler, live-object snapshot |
| What is peak live memory? | Profiler tracking live bytes over time or live-heap high-water mark |
| How much space does the heap retain? | Runtime heap statistics, allocator statistics |
| How much RAM was resident for the process? | Peak RSS or process memory counters |
| Which code paths create many objects? | Allocation sampling and call stack profiling |

Allocation sampling samples rather than recording every event. It lowers overhead yet yields estimates; read tool documentation to know how samples are weighted.

Heap snapshots are usually point-in-time captures. A single snapshot does not necessarily show a peak that occurred earlier. To find peaks, track over time or use appropriate high-water mark counters.

## 16. Designing benchmarks for total allocation

If the hypothesis concerns allocation volume:

1. Define bytes counted: requested, usable, or runtime object bytes.
2. Define measurement scope: one function, one request, or entire process.
3. Reset counters or launch a new process per identical rules.
4. Warm up if runtime has JIT or lazy initialization; state clearly whether warm-up lies inside scope.
5. Run identical sizes and input distributions.
6. Record total bytes, allocation events, and allocation rate.
7. Repeat across multiple inputs or multiple independent runs.
8. Report median, dispersion, and error-sample handling.

If an allocator serves from pre-allocated pools, OS-level counters may not see suballocations. When measuring application allocation traffic, use counters at the right runtime or pool layer.

## 17. Designing benchmarks for peak memory

If the question concerns simultaneous memory:

1. Specify whether measured peak is live payload, heap occupancy, committed heap, or RSS.
2. Define start and end marks of the timed/measured region.
3. State input status and data still retained by the caller.
4. Track memory over time or use the right type of high-water mark.
5. Isolate the process or environment to avoid mixing with other processes.
6. Control thread count, pipeline depth, and batch size.
7. If GC exists, specify pre- or post-GC snapshots and whether GC is forced.
8. Repeat across input sizes and distributions.
9. Report peak alongside allocation volume to explain lifetimes.
10. Note clearly that RSS may not drop immediately after objects are freed.

Do not use free or scope exit as proof that process RSS dropped. Allocators may keep regions for reuse.

## 18. Avoiding measurement distortion

Instrumenting (attaching counters or profilers) can alter program behavior:

- Hooking every allocation can add substantial overhead.
- Heap snapshots can pause threads or require memory to write data.
- Sampling can miss small or short-lived allocations.
- Forcing GC alters reclamation timing.
- Running profilers alongside many processes raises RSS and CPU load.

You should:

- Use identical profiler configs when comparing versions.
- Run a control benchmark without profiling to estimate measurement overhead.
- Record runtime, allocator, and tool versions.
- Never mix metrics measured under different conventions.
- Cross-check results with at least one independent measurement method if decisions depend heavily on memory.

## 19. Interpreting results in terms of complexity

Suppose measuring across multiple sizes \(n\) yields:

- \(A(n)\): total allocated bytes.
- \(L_{\max}(n)\): peak live bytes.
- \(R_{\max}(n)\): peak RSS.

These three curves can have different growth forms.

For example:

\[
A(n)=\Theta(n^2),\qquad
L_{\max}(n)=\Theta(n),\qquad
R_{\max}(n)=\Theta(n)
\]

This can happen when an algorithm creates linear buffers per iteration yet reuses or frees them before the next iteration.

Conversely, if:

\[
A(n)=\Theta(n),\qquad
L_{\max}(n)=\Theta(n)
\]

the program may allocate one linear structure and keep it until the end.

Experiments are useful for spotting lifetime patterns and constants within the measured range. To conclude asymptotic space complexity, algorithm analysis and allocation/deallocation rules are still needed.

## 20. Analysis and reporting workflow

When evaluating memory of an algorithm:

1. Clarify whether the question concerns allocation traffic, live set, heap, or RSS.
2. Define byte units and allocation/reallocation counting rules clearly.
3. Define measurement region and retained input state.
4. Analyze creation times, deallocation times, and overlap of regions.
5. Compute or estimate \(A(n)\) and \(L_{\max}(n)\) separately.
6. Account for GC, allocator, fragmentation, and object pooling.
7. Identify thread count and tasks capable of holding buffers concurrently.
8. Select profilers or counters at the right layer.
9. Design reproducible repetitions, warm-up, and run conditions.
10. Measure peak over time rather than inferring from arbitrary snapshots.
11. Compare trends across \(n\) and input distributions.
12. Report metrics separately, alongside errors and tool limitations.

A results table should keep columns separate:

| Size \(n\) | Total allocation \(A(n)\) | Peak live \(L_{\max}(n)\) | Peak heap | Peak RSS |
|---:|---:|---:|---:|---:|
| \(n_1\) | ... | ... | ... | ... |
| \(n_2\) | ... | ... | ... | ... |
| \(n_3\) | ... | ... | ... | ... |

Do not fill one metric in place of another merely because the current tool cannot measure it. If peak live figures are unavailable, state so clearly and report the closest metric such as peak heap or RSS.

## 21. Common mistakes

- **Equating total allocated bytes with peak memory.** Total allocation sums over time; peak inspects simultaneous live memory.
- **Equating peak live with RSS.** RSS also includes stacks, code, libraries, and other mapped regions.
- **Assuming free reduces RSS immediately.** Allocators may keep pages for reuse.
- **Treating unreferenced objects as already collected by GC.** Unreachability time and reclamation time can differ.
- **Measuring only one heap snapshot.** A snapshot can miss an earlier peak.
- **Omitting size conventions.** Requested bytes and allocator usable bytes can differ.
- **Ignoring realloc and pools.** Both can cause counters at different layers to report differently.
- **Judging memory leaks solely from high allocation volume.** Repeatedly allocating and freeing still creates high volume without necessarily leaking.
- **Judging memory safety solely from a low peak.** One run with a low peak does not prove all inputs have low peaks.
- **Failing to control thread counts.** Many temporary buffers can coexist as concurrency scales.
- **Comparing two tools with differing conventions.** Differences may stem from counting rules rather than algorithms.
- **Ignoring profiler overhead.** Measurement tools can alter running time and memory.
- **Concluding Big-O from a few points.** Benchmarks must combine with lifetime analysis and asymptotic proofs.

## 22. Self-study exercises

**Exercise 1.** A program allocates a 2 MiB buffer, processes it, and frees it before the next iteration. The loop runs 500 times. Compute total allocation volume and peak live payload under a model with no other memory regions.

**Suggested answer:**

\[
A=500\cdot 2=1000\text{ MiB}
\]

Since buffers do not overlap:

\[
L_{\max}=2\text{ MiB}
\]

**Exercise 2.** An algorithm has \(n\) iterations. Each iteration allocates a buffer of \(n\) elements, 8 bytes per element, then frees it before the next iteration. Determine the order of total allocation and peak live payload.

**Suggested answer:** Each iteration allocates \(8n\) bytes across \(n\) iterations, so \(A(n)=8n^2=\Theta(n^2)\). If only one buffer lives at a time, \(L_{\max}(n)=8n=\Theta(n)\).

**Exercise 3.** A profiler reports total allocation of 4 GiB, while peak live payload is 64 MiB. Do these two figures contradict? State one program behavior that could produce this result.

**Suggested answer:** No contradiction. The program may create and free many short-lived buffers. Cumulative allocation events sum to 4 GiB, while at any single instant at most about 64 MiB of payload is held.

**Exercise 4.** After freeing a large structure, peak live bytes drop in the next snapshot yet RSS does not drop. State two possible explanations.

**Suggested answer:** The allocator may hold pages in arenas for reuse; additionally RSS includes stacks, libraries, code, and other mapped regions. GC or the runtime may also keep committed heap even when objects are no longer live.

## Conclusion

Total allocation volume \(A\) is the sum of sizes of allocation events over an entire run, whereas peak live memory \(L_{\max}\) is the bytes of memory regions simultaneously alive at the highest point. An algorithm can have quadratic allocation volume yet need only linear live memory if temporary regions are freed before creating the next. Heap occupancy, reserved/committed memory, and peak RSS are separate metrics influenced by GC, allocators, fragmentation, stacks, and the OS. When measuring, define metrics clearly, track lifetimes over time, control concurrency, and report each quantity separately. Benchmarks verify behavior over specific input domains; lifetime analysis and proofs establish asymptotic space complexity.
