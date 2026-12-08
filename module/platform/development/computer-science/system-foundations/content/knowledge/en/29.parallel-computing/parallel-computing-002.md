# Sequential Fraction, Coordination Overhead, and Amdahl's Law

Adding CPU cores or execution threads does not automatically make a program faster in the same proportion. Part of the work may have to execute sequentially; the rest only runs in parallel effectively when the costs of splitting work, transferring data, synchronizing, and waiting are small enough. Amdahl's law describes the speedup limit of a program when problem size is kept fixed and the number of processors increases.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this topic connects multicore CPU architecture, processes/threads, memory, synchronization, and performance. Learners use the sequential fraction to estimate theoretical limits, then extend the model to understand why measured results are often lower: work must be split, data must move, threads must coordinate, and shared resources can become bottlenecks.

## 1. Sequential and Parallel Parts in a Program

A program typically consists of operations with dependency relationships. Some operations can only start after others finish; others are independent and can run concurrently across multiple cores.

For example, when processing a dataset:

1. Reading configuration and allocating data buffers may need to happen once.
2. Individual elements can be processed independently across multiple threads.
3. Per-thread results may need to be combined into a single result.
4. Writing the final output may have to wait for all processing parts to complete.

Reading configuration, initialization, combining results, or writing data can form sequential sections. Loops processing individual elements are parallel candidates if iterations do not depend on each other or if dependencies are handled properly.

```mermaid
flowchart TD
    A["Initialize and read data"] --> B["Split data into parts"]
    B --> C1["Thread 1: process part A"]
    B --> C2["Thread 2: process part B"]
    B --> C3["Thread 3: process part C"]
    C1 --> D["Synchronize and combine results"]
    C2 --> D
    C3 --> D
    D --> E["Write output and finish"]
```

Independent processing parts can run concurrently. Arrows indicate dependency relationships: the combine step must wait for the necessary parts to finish. If one thread takes significantly longer than the others, faster threads may have to wait at the synchronization step.

### Distinguishing Concurrency and Parallelism

- **Concurrency:** the system manages multiple tasks making progress within the same time period; they may interleave on a single CPU core.
- **Parallelism:** multiple operations actually execute at the same instant on different processing units.

A multithreaded program has concurrency, but achieves hardware parallelism only when concurrent execution resources are available. On one core, the scheduler may time-slice threads; that does not mean their instructions execute simultaneously.

## 2. Sequential Fraction and Parallelizable Fraction

Suppose running the program on one processor takes \(T_1\) seconds. We split this time into two parts:

- \(f\): fraction of time belonging to the sequential part, which cannot be split to run concurrently under the model being analyzed.
- \(1-f\): fraction of time belonging to the parallelizable part.

With \(0 \leq f \leq 1\), single-processor time is normalized as:

\[
T_1 = fT_1 + (1-f)T_1
\]

If we use \(N\) identical effective processing units (typically understood as CPU cores) and split the parallel part perfectly evenly, the ideal time for that part drops to \((1-f)T_1/N\). The sequential part still takes \(fT_1\). Therefore:

\[
T_N = fT_1 + \frac{(1-f)T_1}{N}
\]

Speedup is defined as sequential runtime divided by parallel runtime:

\[
S(N) = \frac{T_1}{T_N}
     = \frac{1}{f + \frac{1-f}{N}}
\]

This is **Amdahl's law** in the ideal model. It assumes a fixed workload, an unreduced sequential portion, evenly split parallel work, and zero coordination overhead or resource contention.

## 3. Computing Speedup with Amdahl's Law

Suppose 80% of the original runtime belongs to the parallelizable part and 20% is sequential. Then \(f=0.2\).

With 4 processors:

\[
S(4)=\frac{1}{0.2+\frac{0.8}{4}}
    =\frac{1}{0.4}=2.5
\]

The program is 2.5× faster in the ideal model. It is not 4× faster because the sequential portion still accounts for 20% of the original time.

With 8 processors:

\[
S(8)=\frac{1}{0.2+\frac{0.8}{8}}
    =\frac{1}{0.3}\approx 3.33
\]

Increasing processors from 4 to 8 only improves speedup from 2.5 to about 3.33. Marginal gains diminish because the sequential portion accounts for a growing share of the remaining runtime.

| Sequential Fraction \(f\) | 1 Processor | 2 Processors | 4 Processors | 8 Processors | 16 Processors |
|---:|---:|---:|---:|---:|---:|
| 0% | 1.00× | 2.00× | 4.00× | 8.00× | 16.00× |
| 5% | 1.00× | 1.90× | 3.48× | 5.93× | 9.14× |
| 10% | 1.00× | 1.82× | 3.08× | 4.71× | 6.40× |
| 20% | 1.00× | 1.67× | 2.50× | 3.33× | 4.00× |
| 40% | 1.00× | 1.43× | 1.82× | 2.11× | 2.29× |

The table shows how strongly the sequential fraction impacts results. With \(f=0.2\), even as processors approach infinity, speedup never exceeds 5×. If the sequential fraction rises to 40%, the limit drops to 2.5×.

## 4. Speedup Limit as Processors Approach Infinity

Consider the limit as \(N \rightarrow \infty\):

\[
S_{\max}=\lim_{N\to\infty}S(N)=\frac{1}{f}
\]

This is the upper bound of Amdahl's model. If 10% of the work is sequential, maximum speedup is 10×; if 2% is sequential, the limit is 50×.

This result has a practical consequence: optimizing the sequential part can yield greater gains than adding cores. For instance, if the sequential part takes 30% of total time, the parallel part could be made arbitrarily fast yet the program still cannot exceed \(1/0.3 \approx 3.33\)×. Reducing the sequential part from 30% to 10% raises the theoretical limit from about 3.33× to 10×.

Do not think of \(f\) solely as code written before a parallel loop. It is the fraction of time that cannot be shortened by adding processors in the model. An operation that looks independent in code can still become sequential due to data dependencies, exclusive locks, shared queues, or hardware limits.

## 5. Processor Utilization Efficiency

Speedup tells us how many times faster the program is. **Parallel efficiency** normalizes speedup by the number \(N\) of processors used:

\[
E(N)=\frac{S(N)}{N}
\]

If 8 processors yield a 3.33× speedup:

\[
E(8)=\frac{3.33}{8}\approx 0.416
\]

Parallel efficiency is about 41.6%. In other words, achieved speedup is only about 41.6% of the ideal 8× speedup. The rest reflects sequential limits in Amdahl's model; in real systems, it also reflects coordination overhead and resource contention.

As \(N\) grows, speedup may keep rising while efficiency typically drops. Consequently, a program achieving 6× speedup on 16 threads is not necessarily using resources better than one achieving 3.5× speedup on 4 threads. Runtime, speedup, efficiency, and resource cost must be evaluated together.

## 6. Coordination Overhead Reduces Parallel Gains

The basic Amdahl model assumes thread creation, data splitting, result exchange, and synchronization are free. In reality, these operations consume CPU time or force threads to wait.

Common overhead categories:

### Thread Creation, Scheduling, and Teardown

Creating workers, allocating stacks, registering work, context switching, and reclaiming resources all have costs. If each task is tiny, management time can exceed useful work time. A thread pool typically reduces repeated thread creation/destruction cost, but the pool itself requires queues, wake-up mechanisms, and synchronization.

### Work Splitting and Load Imbalance

If data partitions do not have equal complexity, some threads finish early and wait for the slowest thread. Completion time depends on the thread with the longest execution path and synchronization points. Splitting data too coarsely causes imbalance; splitting too finely increases scheduling and task-management overhead.

### Communication and Data Movement

Threads may need to pass data via shared memory, message queues, or the network. Copying data, serialization, cache misses, remote NUMA accesses, and message exchanges all add time. In distributed systems, network latency is typically orders of magnitude larger than in-machine memory operations.

### Synchronization and Waiting

Mutexes, semaphores, condition variables, barriers, and atomic operations protect shared state or coordinate order. However, locks can force threads to queue up; barriers force everyone to wait for the slowest thread; contending atomic operations on the same cache line can cause cores to bounce cache-line ownership repeatedly.

### Shared Resource Contention

Multiple threads can contend for memory bandwidth, cache, buses, storage controllers, or an I/O device. Once memory bandwidth is saturated, adding cores does not fetch data any faster. If multiple threads update independent variables located on the same cache line, false sharing can also degrade performance.

## 7. Amdahl's Model with Coordination Overhead

To model reality more closely, add \(T_{overhead}(N)\) as the extra overhead time when running on \(N\) processors:

\[
T_N = T_1\left(f+\frac{1-f}{N}\right)+T_{overhead}(N)
\]

Normalize overhead relative to sequential runtime:

\[
o(N)=\frac{T_{overhead}(N)}{T_1}
\]

Then:

\[
S(N)=\frac{1}{f+\frac{1-f}{N}+o(N)}
\]

If the sequential part is 20%, the parallel part is 80%, running on 8 cores, and coordination overhead equals 10% of the original sequential runtime:

\[
S(8)=\frac{1}{0.2+0.8/8+0.1}
    =\frac{1}{0.4}=2.5
\]

The ideal model predicts about 3.33×; adding overhead reduces the result to 2.5×. This is an extended model for reasoning, not a complete formula for all systems. Actual overhead may overlap with useful work, vary with data and thread count, or even alter what appears as sequential time.

```mermaid
flowchart TD
    A["Parallel runtime"] --> B["Sequential work"]
    A --> C["Useful parallel work"]
    A --> D["Coordination overhead"]
    A --> E["Wait and contention time"]
    C --> F["Actual speedup"]
    B --> F
    D --> F
    E --> F
```

In real measurements, part of the overhead may show up directly in thread wait time or consumed CPU cycles. Be careful not to double-count overhead already included in sequential or parallel execution time.

## 8. Example of Barriers and Shared Locks

Suppose four threads process four data segments and must wait at a barrier before combining results. If the threads' processing times are 2, 2, 3, and 7 ms respectively, barrier release time is determined by the 7 ms thread (excluding barrier overhead itself). The other three threads spend significant combined time waiting.

Similarly, if all threads update a shared counter under the same mutex:

```c
pthread_mutex_lock(&lock);
total += partial;
pthread_mutex_unlock(&lock);
```

that update section is serialized. As thread count grows, threads may spend more time waiting on the lock than adding numbers. If addition can be replaced by a local reduction—each thread accumulating into a private variable and combining once—lock hold time and contention drop significantly.

Reduction design pattern:

```text
for each worker i in parallel:
    local_sum[i] = sum(partition[i])

total = 0
for each worker i:
    total += local_sum[i]
```

The local summation loop runs in parallel; the final combine step may be sequential but processes only a small number of partial results instead of locking per element. For sufficiently large data, reducing synchronization frequency is often more important than adding threads.

## 9. Computational Example: Processing a Numeric Array

Suppose a program sums \(M\) integers. A sequential version uses a single loop:

```c
long long sum = 0;
for (size_t i = 0; i < count; ++i) {
    sum += values[i];
}
```

A parallel version divides the array into segments. Each thread computes a local sum, and then the program combines the sums:

```c
// Pseudocode: each worker receives a range [begin, end)
void worker(size_t begin, size_t end, long long *partial) {
    long long local = 0;
    for (size_t i = begin; i < end; ++i) {
        local += values[i];
    }
    *partial = local;
}

// Main thread spawns workers, joins all, then sums partial[]
```

If the array is large enough, thread creation and joining costs are amortized across many additions. If the array is tiny, thread management and combining costs can exceed the sequential loop time. If the array is large enough to saturate RAM bandwidth, adding threads may not increase throughput.

Suppose a single-core measurement shows 90% of time is parallelizable and 10% goes to initialization/combining that cannot be shortened in the current design. With 8 cores, Amdahl predicts:

\[
S(8)=\frac{1}{0.1+0.9/8}\approx 4.71
\]

If actual measurement yields only 3.2×, the gap could come from overhead, load imbalance, memory bandwidth limits, CPU frequency scaling, or other system factors. A single speedup number is not enough to pinpoint the cause; you must measure CPU time, core utilization, cache misses, bandwidth, and lock wait time.

## 10. Measuring Speedup Properly

A meaningful measurement must compare the exact same problem under the exact same environmental conditions.

Basic procedure:

1. Select the dataset and expected output; verify sequential and parallel versions produce the same result.
2. Measure the reference sequential runtime \(T_1\). Use the same data, compiler, optimization flags, and timing rules as the parallel version; specify whether initialization or data loading is included in the timing.
3. Measure parallel runtime \(T_N\) across multiple values of \(N\), such as 1, 2, 4, 8, and 16 threads.
4. Repeat multiple runs and use the median or appropriate statistics to reduce noise.
5. Compute \(S(N)=T_1/T_N\) and \(E(N)=S(N)/N\).
6. Record hardware details, physical core count, hardware thread count, affinity settings, compiler, optimization flags, data size, and background load.

Example results table:

| Threads \(N\) | Time \(T_N\) (ms) | Speedup \(S(N)\) | Efficiency \(E(N)\) |
|---:|---:|---:|---:|
| 1 | 1000 | 1.00× | 100% |
| 2 | 560 | 1.79× | 89.3% |
| 4 | 330 | 3.03× | 75.8% |
| 8 | 290 | 3.45× | 43.1% |
| 16 | 300 | 3.33× | 20.8% |

These are illustrative numbers. They show performance improving up to 8 threads, then 16 threads actually becoming slower. The system may have saturated bandwidth, increased contention, or incurred scheduling overhead exceeding the gains from additional parallelism.

On Linux, `time` can measure overall execution times:

```bash
/usr/bin/time -v ./program --threads 4 --input data.bin
```

Output includes elapsed time, user CPU time, system CPU time, and several resource metrics. `perf stat` can provide hardware counter metrics if kernel and system permissions allow:

```bash
perf stat -e cycles,instructions,cache-misses,context-switches ./program --threads 4
```

Benchmarking must avoid biases such as running multiple heavy benchmarks concurrently, warm caches on subsequent runs, CPU thermal throttling, changing turbo frequencies, or compiler dead-code elimination of computations whose outputs are unused. Verify outputs and make measurements long enough that timer overhead does not dominate.

## 11. Strong Scaling and Weak Scaling

Amdahl's law describes **strong scaling**: keeping problem size fixed, increasing processor count, and observing how much runtime drops. This is the right question when a fixed job needs to finish faster.

**Weak scaling** keeps work per processor roughly constant; total problem size grows with processor count. For example, each core processes one million elements; moving from 4 to 8 cores increases data from 4 to 8 million elements. The goal is to keep runtime nearly constant as the system scales.

The two metrics answer different questions:

| Scaling Mode | Problem Size | Goal |
|---|---|---|
| Strong scaling | Fixed | Reduce completion time for one problem |
| Weak scaling | Scales with processor count | Maintain runtime as total volume grows |

Because weak scaling allows workload size to grow alongside resources, results can be interpreted via Gustafson's law in certain models. That does not contradict Amdahl's limit; it answers a different assumption about problem size. When evaluating a system, explicitly state whether you are measuring strong scaling or weak scaling.

## 12. When Does Adding Cores Not Help?

Adding cores or threads may yield little benefit—or even slow down a program—in the following situations:

- Large sequential fraction: initialization, data dependencies, or final aggregation dominate runtime.
- Work units too small: thread creation, task dispatch, and synchronization cost more than useful work.
- Load imbalance: some workers have more work and dictate completion time.
- Lock contention: many threads wait on the same mutex or update the same shared state.
- Memory or I/O saturation: cores cannot fetch data faster than RAM, storage, or network limits allow.
- False sharing and cache coherence: independent data on the same cache line forces cores to transfer line ownership continuously.
- Exceeding physical core count: SMT/hyper-threading can improve execution resource utilization, but two threads on the same core still share many resources.
- NUMA costs: threads accessing memory on another node experience different latency and bandwidth than local memory.

Therefore, parallel optimization typically requires examining algorithms, data layout, task size, and synchronization together. Simply increasing worker counts without measuring bottlenecks adds complexity without improving completion time.

## 13. Strategies for Reducing Sequential Work and Overhead

Effective optimization strategies often include:

1. **Reduce mandatory sequential work:** replace sequential algorithms with parallelizable ones while preserving results and accuracy requirements.
2. **Use reductions or local aggregation:** each worker operates on private state and combines results only upon completion.
3. **Reduce synchronization frequency:** batch multiple operations together; avoid locking per element.
4. **Choose appropriate chunk sizes:** overly small chunks increase scheduling overhead; overly large chunks risk load imbalance.
5. **Reuse workers:** thread pools or task schedulers reduce repeated thread creation and teardown costs.
6. **Keep data close to processing:** improve cache and NUMA locality to reduce data movement.
7. **Avoid unnecessary sharing:** use immutable data, clear ownership, or regional partitioning to reduce contention.
8. **Measure before and after:** check speedup, efficiency, throughput, and latency rather than relying on core counts in hardware specs.

Removing synchronization is not always right. If removing a lock introduces a data race or wrong results, higher speed has no value. The goal is to eliminate unnecessary synchronization while preserving correctness.

## 14. Checklist for Analyzing a Parallel Problem

Before deciding to increase thread counts, answer:

- [ ] What portion of the workload is truly independent?
- [ ] Which steps lie on mandatory dependency paths and form the sequential fraction?
- [ ] What measurement was used to estimate the sequential fraction \(f\)?
- [ ] What is the maximum speedup \(1/f\) under Amdahl's model?
- [ ] Are there significant worker creation, scheduling, data transfer, or synchronization costs?
- [ ] Does any thread run longer and force others to wait?
- [ ] Which shared resources could saturate: locks, cache, RAM, I/O, or network?
- [ ] Are you evaluating strong scaling or weak scaling?
- [ ] Are measurements repeatable and under the same conditions as the sequential baseline?
- [ ] Does reducing overhead preserve correctness and required ordering?

## 15. Connecting to CPU, Memory, and Distributed Systems

Amdahl's law starts from runtime, yet real limits stem from multiple layers of the system. CPUs have multiple cores and hardware threads; schedulers map software threads onto cores; cache coherence keeps cache copies consistent; memory and I/O feed data to workers; synchronization mechanisms protect shared state.

On a multicore machine, coordination costs can surface as cache-line contention, locks, memory bandwidth limits, and NUMA effects. In distributed systems, workers must also exchange messages over networks, handle latency, packet loss, node failures, and coordinate results across machines. As worker count rises, these costs can grow faster than the useful work being subdivided.

Thus, evaluating parallel performance requires combining models with measurement. Amdahl indicates how far the sequential fraction limits speedup; overhead models help explain coordination costs; benchmarks and performance counters identify bottlenecks on the actual system. The key question is not merely how many cores exist, but how much useful work can run concurrently and how much coordination cost must be paid for it.
