# Speedup, efficiency, and parallelization overhead

## Learning objectives

After this lesson, you can:

- Define speedup, efficiency, and overhead of a parallel algorithm.
- Distinguish ideal speedup, actual speedup, and superlinear speedup.
- Use Amdahl's law to evaluate limits when problem size is fixed.
- Use Gustafson's law to analyze problems scaled with processor count.
- Analyze work, span, and the critical path to estimate maximum parallelism.
- Explain cost-optimality and why one should not allocate too many processors.
- Identify costs of task creation, scheduling, synchronization, communication, and data movement.
- Choose appropriate task granularity and load-balancing strategies.
- Analyze memory bandwidth, cache coherence, false sharing, and NUMA.
- Evaluate strong scaling and weak scaling through controlled experiments.

## 1. Why does processor count not directly determine running time?

Parallelization splits work into multiple parts so multiple CPU cores, processors, or machines can execute concurrently. If the parts are independent and coordination costs are small, running time can drop substantially.

However, a parallel program also pays costs for:

- Splitting the problem into tasks.
- Creating, enqueuing, and scheduling tasks.
- Exchanging data between cores or machines.
- Synchronizing to ensure ordering and consistency.
- Waiting for slower tasks.
- Contending for CPU, cache, RAM, network, and I/O devices.

A program may run on 16 cores yet be no faster than a single-core program if most of the time is spent synchronizing or waiting for data.

Therefore, parallel analysis must examine both useful work and the overhead of organizing the execution of that work.

## 2. Sequential time and parallel time

Let:

- \(T_1\): running time on one processor for the same problem.
- \(T_p\): running time on \(p\) processors.
- \(p\): number of processors or parallel execution units.

When comparing, use the same input, same output requirements, and same measurement conditions. If the sequential and parallel algorithms differ in strategy, state that clearly.

Ideal time when work is divided evenly, with no dependencies and no overhead, is:

\[
T_p=\frac{T_1}{p}.
\]

This is a reference baseline. In real programs, time is usually larger due to sequential portions, load imbalance, communication, and synchronization.

## 3. Speedup

Speedup measures the reduction in running time:

\[
\boxed{S_p=\frac{T_1}{T_p}.}
\]

For example, if the sequential algorithm runs in 80 seconds and the 8-core version runs in 15 seconds:

\[
S_8=\frac{80}{15}\approx5.33.
\]

The program is about 5.33 times faster than the sequential baseline.

Ideal linear speedup is:

\[
S_p=p.
\]

If 8 cores achieve a speedup of 8, time decreased in exact proportion to core count. This is an ideal case, not a default outcome.

## 4. Parallel efficiency

Parallel efficiency indicates how effectively processors are utilized:

\[
\boxed{E_p=\frac{S_p}{p}=\frac{T_1}{pT_p}.}
\]

If \(S_8=5.33\), efficiency is:

\[
E_8=\frac{5.33}{8}\approx0.666.
\]

That is approximately 66.6% efficiency relative to the linear speedup baseline.

It can be interpreted as:

- \(E_p\) near 1: processors are used effectively.
- Low \(E_p\): a substantial fraction of resources is waiting or spent on overhead.
- \(E_p\) drops as \(p\) grows: the problem may have hit sequential, communication, or bandwidth limits.

In an ideal model with the same algorithm and input, \(E_p\leq1\). In real measurements, superlinear speedup can yield computed values above 1 due to cache effects, memory effects, or algorithm changes; one must explain the cause before drawing conclusions.

## 5. Example of computing speedup and efficiency

Suppose a task runs sequentially in 120 seconds. Using different core counts, we measure:

| Core count \(p\) | Time \(T_p\) | Speedup \(S_p\) | Efficiency \(E_p\) |
|---:|---:|---:|---:|
| 1 | 120 s | 1.00 | 100% |
| 2 | 66 s | 1.82 | 91% |
| 4 | 38 s | 3.16 | 79% |
| 8 | 25 s | 4.80 | 60% |
| 16 | 21 s | 5.71 | 36% |

Time still decreases as core count increases, yet marginal gains shrink. From 8 to 16 cores, time drops only from 25 to 21 seconds.

This suggests the program has encountered one or more limits: sequential fraction, memory bandwidth, resource contention, or synchronization cost.

## 6. Amdahl's law

Amdahl's law analyzes the speedup limit when problem size is fixed.

Suppose:

- \(f\) is the fraction of sequential time that cannot be parallelized.
- \(1-f\) is the fraction of work that can be evenly divided across \(p\) processors.

Normalize sequential time to 1. Using \(p\) processors, ideal time is:

\[
T_p=f+\frac{1-f}{p}.
\]

Therefore:

\[
\boxed{S_p=\frac{1}{f+\frac{1-f}{p}}.}
\]

As \(p\) approaches infinity:

\[
\boxed{S_{\max}=\frac1f.}
\]

The sequential fraction sets an upper limit on speedup, no matter how large the processor count becomes.

## 7. Example of Amdahl's law

Suppose 10% of the program's time is sequential:

\[
f=0.1.
\]

When using 8 processors:

\[
S_8=
\frac{1}{0.1+\frac{0.9}{8}}
=
\frac{1}{0.2125}
\approx4.71.
\]

Even with 8 processors, ideal speedup under Amdahl's model is only about 4.71x.

The limit as processor count approaches infinity is:

\[
S_{\max}=\frac1{0.1}=10.
\]

If the sequential fraction rises to 20%, the speedup limit drops to 5x. Hence, reducing the sequential portion is often more important than merely adding cores.

## 8. Where can the sequential portion hide?

The sequential portion is not only an obvious loop. It can appear in:

- Data initialization.
- Reading configuration or parsing input.
- Building shared data structures.
- A step depending on results of all prior tasks.
- Writing results in a required order.
- A critical section protected by a lock.
- Synchronization at a barrier.
- Merging results after tasks finish.

A program may have many parallel loops yet still be constrained by a short sequential step lying on the main execution path.

One must profile phase by phase to identify which part actually limits speedup.

## 9. Gustafson's law

Amdahl examines a fixed problem. In many applications, when more processors become available, users want to solve larger problems in roughly the same time.

Gustafson's law analyzes the case of scaling problem size with processor count.

Let \(\alpha\) be the fraction of sequential time during a parallel run on \(p\) processors. Speedup in the scaled-size model is:

\[
\boxed{S_G(p)=p-\alpha(p-1).}
\]

If the sequential fraction is small, speedup can stay close to \(p\) as problem size grows with resources.

For example, with \(p=16\) and sequential fraction \(\alpha=0.05\):

\[
S_G(16)=16-0.05(15)=15.25.
\]

The result is nearly linear because the model assumes parallelizable work can scale with processor count while sequential work does not grow proportionally.

## 10. Amdahl and Gustafson answer two different questions

| Model | Question | Problem size |
|---|---|---|
| Amdahl | How much faster can a fixed problem run? | Kept fixed |
| Gustafson | How much larger a problem can be processed when adding resources? | Scales with processor count |

Do not use the two formulas interchangeably.

If users need to process the same dataset faster, Amdahl is the suitable starting model.

If the system can increase processed data as machines or cores are added, evaluate scaled speedup and weak scaling.

Both models are idealized. They do not automatically account for communication, contention, scheduling, and bandwidth costs.

## 11. Work and span

The work-span model describes the dependency structure of a parallel algorithm.

- **Work \(W\):** total useful work if executed sequentially.
- **Span \(D\):** length of the longest dependency path, also called the critical path.

With \(p\) processors, time cannot be less than:

\[
T_p\geq\frac Wp
\]

because \(p\) processors cannot execute more than \(p\) units of work per unit time in the simple model.

At the same time:

\[
T_p\geq D
\]

because operations on the critical path must follow dependency order.

Therefore:

\[
\boxed{T_p\geq\max(W/p,D).}
\]

In the idealized greedy scheduling model, a common upper bound has the form:

\[
T_p\leq W/p+O(D).
\]

These formulas ignore communication, synchronization, and shared-resource costs; they describe limits from work structure.

## 12. Parallelism and critical path

Parallelism of an algorithm is defined as:

\[
\boxed{\mathcal{P}=\frac WD.}
\]

This is the maximum average parallelism under the work-span model.

If \(W=1{,}000{,}000\) operations and \(D=10{,}000\), parallelism is 100.

Using more than about 100 processors cannot substantially accelerate execution in this ideal model, because the critical path has become the limit.

For example, a sequential sum:

~~~text
sum = 0
for i = 1 to n:
    sum = sum + A[i]
~~~

has a dependency chain through the sum variable: an earlier addition result affects later additions.

Tree reduction can be used to reduce span from \(O(n)\) to \(O(\log n)\), provided the operation is associative and ordering is handled as required.

## 13. Cost-optimality

A parallel algorithm must not only run fast. It must also use total resources reasonably.

Processing cost on \(p\) processors is commonly measured as:

\[
C_p=pT_p.
\]

If the corresponding sequential algorithm has work \(W\), a parallel algorithm is called cost-optimal when:

\[
pT_p=\Theta(W).
\]

In other words, total processor time consumed is only a constant factor larger than sequential work.

If:

\[
pT_p\gg W,
\]

the algorithm is wasting substantial resources due to communication, synchronization, imbalance, or unsuitable task partitioning.

Cost-optimality is not synonymous with linear speedup at every processor count. An algorithm can be cost-optimal yet still underutilize some configurations due to its critical path.

## 14. Parallelization overhead

Overhead is the extra work or time incurred when moving from sequential to parallel execution.

One way to measure total extra cost is:

\[
\boxed{T_o=pT_p-T_1.}
\]

Where \(T_1\) is the time of the corresponding sequential version on the same input.

Overhead can include:

- Creating and terminating threads or tasks.
- Scheduling and context switching.
- Sending messages or copying data.
- Synchronization and waiting for locks.
- Waiting at barriers.
- Handling cache and memory contention.
- Tasks sitting idle due to load imbalance.

This is an aggregate measure. It does not pinpoint specific causes, so a profiler or hardware counters are needed to separate the components.

## 15. Time model with overhead

A more general model for parallel time is:

\[
T_p
\approx
\frac{W}{p}
+
T_{\text{serial}}
+
T_{\text{comm}}
+
T_{\text{sync}}
+
T_{\text{schedule}}
+
T_{\text{imbalance}}.
\]

Where:

- \(W/p\): idealized evenly divided work.
- \(T_{\text{serial}}\): sequential portion.
- \(T_{\text{comm}}\): data transfer time.
- \(T_{\text{sync}}\): synchronization time.
- \(T_{\text{schedule}}\): management and scheduling time.
- \(T_{\text{imbalance}}\): waiting time from uneven task completion.

Components may overlap with one another. Hence, this formula is an analytical framework, not always a direct sum of independent measurements.

The optimization goal is to reduce the dominating components in the actual workload.

## 16. Task granularity

Granularity describes the amount of useful work in each task.

- Fine-grained tasks: each task does only a few operations.
- Coarse-grained tasks: each task performs more operations.

If tasks are too small:

- Task creation cost may exceed computation.
- Scheduling queues are accessed constantly.
- Synchronization happens too frequently.
- Data is passed back and forth repeatedly.

If tasks are too large:

- There are fewer tasks than processors.
- Some cores may sit idle.
- The longest task determines completion time.
- Load balancing is hard when per-task times vary.

A good choice creates enough tasks for even distribution, while keeping each task large enough that management overhead is small relative to useful work.

## 17. Example of choosing task size

Suppose one million records must be processed. Each record takes 100 simple operations. The cost of creating and enqueuing a task equals 2,000 operations.

If each task processes only 10 records, there are 100,000 tasks and the equivalent management cost is:

\[
100{,}000\times2{,}000
=
200{,}000{,}000.
\]

Meanwhile, useful work is:

\[
1{,}000{,}000\times100
=
100{,}000{,}000.
\]

Management cost is twice the useful work.

If each task processes 1,000 records, there are only 1,000 tasks. Equivalent management cost is 2,000,000, which is much smaller.

The numbers above are modeling examples. In real programs, task cost does not necessarily convert cleanly into operation counts, yet the calculation shows why suitable granularity must be chosen.

## 18. Load balancing

Load balancing distributes work so that processors receive relatively uniform amounts of work.

If one processor receives too much work, others may finish early and have to wait.

Completion time is typically dominated by the last worker or task:

\[
T_p\approx\max_i T_i
\]

in a model where workers execute independently without other overheads.

Common strategies:

- **Static scheduling:** partition work before execution.
- **Dynamic scheduling:** workers fetch more work upon finishing the current task.
- **Work stealing:** idle workers steal tasks from another worker's queue.

Static scheduling has low overhead and suits predictable task times. Dynamic scheduling is more flexible when task times fluctuate, at the expense of queue and coordination overhead.

## 19. Synchronization and critical sections

Parallel tasks sometimes need to access shared data. If multiple tasks update the same state without synchronization rules, results can be wrong due to race conditions.

Common mechanisms:

- Mutex or lock.
- Semaphore.
- Atomic operation.
- Barrier.
- Condition variable.
- Reductions and thread-safe data structures.

A critical section is a code region allowing only a limited number of tasks to access concurrently, typically one task.

If most of the work lies inside a critical section, workers queue up waiting for the lock. Increasing core count then fails to increase throughput.

Minimize lock hold time, shrink shared-data scope, and prefer worker-local data whenever possible.

## 20. Barriers and waiting overhead

A barrier forces workers to wait until all workers in a group reach the same synchronization point.

Barriers are useful when an algorithm is structured into phases:

1. Each worker computes its own part.
2. All finish the current phase.
3. Data is aggregated or exchanged.
4. The next phase begins.

If one worker has a much longer workload than others, workers finishing early wait at the barrier.

This waiting time is a form of load imbalance and synchronization overhead.

Cost can be reduced by:

- Partitioning tasks more evenly.
- Using pipelining if phases can overlap.
- Using local synchronization instead of global barriers.
- Replacing barriers with dependency-driven notifications when appropriate.

## 21. Communication cost

In distributed programs or multi-machine systems, workers must exchange data over the network.

A simple model for a message of size \(m\) bytes is:

\[
T_{\text{message}}\approx\alpha+\beta m,
\]

where:

- \(\alpha\): message startup latency.
- \(\beta\): transfer time per byte, approximately the inverse of effective bandwidth.

If \(q\) small messages are sent, latency cost can be close to \(q\alpha\), even if total bytes are small.

Batching data into a single message can reduce startup counts. However, excessive batching can increase response latency and buffer memory.

Even on a single multi-core machine, communication has cost: data must move across the cache coherence fabric, RAM, or inter-socket interconnects.

## 22. Memory bandwidth as a limit

Some algorithms perform few operations per byte of data. They are often limited by RAM bandwidth rather than CPU compute capacity.

For example, adding two arrays:

~~~text
for i = 0 to n - 1:
    C[i] = A[i] + B[i]
~~~

Each element requires reading two values and writing one value. If operations per byte are low, the CPU may wait for data even when many cores remain idle.

Once memory bandwidth saturates, adding workers may not increase throughput. In fact, cache and RAM-controller contention can increase running time.

Therefore, measure actual bandwidth and data traffic, not just CPU core count.

## 23. Cache coherence and false sharing

In multi-core systems, cores have private caches. When one core writes data, the system must maintain coherence across cached copies.

Cache coherence incurs cost when multiple cores write to the same data region or the same cache line.

False sharing occurs when two workers update two independent variables that happen to reside on the same cache line. Logically, they share no variable; yet hardware must transfer cache-line ownership back and forth.

Example:

~~~text
worker 1 updates counterA
worker 2 updates counterB
~~~

If counterA and counterB sit adjacent in the same cache line, concurrent updates can cause cache-line bouncing.

Ways to reduce false sharing:

- Separate frequently updated variables onto different cache lines.
- Use worker-local counters and aggregate at the end of a phase.
- Avoid frequent writes to the same shared structure.
- Measure cache coherence traffic when tools support it.

Padding can reduce false sharing yet increases memory footprint; use it only with measurement evidence.

## 24. NUMA and data placement

In NUMA (Non-Uniform Memory Access) systems, each CPU socket or node has a RAM region close to it. Accessing local RAM is usually faster than accessing RAM attached to another node.

If a worker runs on one socket while its data is allocated on another socket, the system may have to transfer data across NUMA interconnects.

Some principles:

- Initialize data on the node that will process it when the OS uses first-touch placement.
- Keep workers close to their data regions.
- Partition data to reduce remote accesses.
- Limit shared structures written from multiple sockets.
- Measure local/remote memory accesses if hardware supports it.

NUMA locality can be critical for algorithms processing large arrays, in-memory databases, and multi-socket servers.

## 25. Example: parallel matrix multiplication

Multiplying two square \(n\times n\) matrices \(A\) and \(B\) has work:

\[
W=\Theta(n^3).
\]

A simple parallelization assigns rows of the result matrix \(C\) to workers. Each worker computes a group of rows:

~~~text
parallel for each row i of C:
    for each column j:
        C[i, j] = 0
        for k = 0 to n - 1:
            C[i, j] += A[i, k] * B[k, j]
~~~

If each row is independent and data is evenly split, computation can approach:

\[
O(n^3/p).
\]

However, workers still must read parts of \(A\) and \(B\). If data layout or loop ordering fails to exploit cache, RAM bandwidth can become a bottleneck.

Tiling the matrices increases reuse. Each data tile is used many times before being evicted from cache.

When running across multiple machines, tiles must also be distributed over the network. Communication volume and network topology affect scalability.

## 26. Strong scaling and weak scaling

Two common ways to measure scalability:

### Strong scaling

Keep problem size \(N\) fixed, increase processor count \(p\).

Question: how much faster can the same problem run when adding resources?

Speedup:

\[
S_p=\frac{T_1(N)}{T_p(N)}.
\]

Strong scaling is usually limited by sequential portions and overhead as worker count grows.

### Weak scaling

Increase problem size together with processor count to keep work per worker nearly constant.

If each worker processes \(n\) elements, total input can grow near \(pn\).

Question: when resources and data grow proportionally, does running time stay nearly constant?

Weak scaling suits large simulations, distributed data processing, and problems decomposable into independent domains.

## 27. Superlinear speedup

Sometimes one measures:

\[
S_p>p.
\]

This is superlinear speedup.

It can occur when:

- Each worker's data fits in private cache while the sequential version suffers heavy cache misses.
- The parallel algorithm uses a different search or branching strategy.
- Some computations are eliminated due to pruning or different exploration order.
- Sequential and parallel versions have different measurement or execution conditions.

Superlinear speedup does not mean a single processor executes more than one unit of work per unit time in the same idealized model. Check the baseline, cache size, actual operation counts, and measurement methodology.

## 28. Procedure for evaluating parallel performance

An experiment can follow these steps:

1. Identify the sequential version as the baseline.
2. Use the same input and same output requirements.
3. Measure sequential time \(T_1\).
4. Run with worker counts \(p=1,2,4,8,\ldots\) suitable for the hardware.
5. Repeat multiple times, including warm-up if the runtime needs initialization.
6. Report the median and percentiles such as p95 when times vary.
7. Compute speedup \(S_p=T_1/T_p\).
8. Compute efficiency \(E_p=S_p/p\).
9. Record CPU utilization, memory, bandwidth, and wait time.
10. Measure task count, task size, and scheduling overhead.
11. Measure synchronization and communication time if possible.
12. Plot strong scaling or weak scaling matching the objective.
13. Verify output correctness across all configurations.
14. Record CPU, socket count, core count, RAM, runtime, compiler, and thread configuration.

Never run once and treat the result as conclusive. OS noise, temperature, CPU frequency, and other processes can skew measurements.

## 29. How to find bottlenecks when speedup is low

If increasing workers yields low speedup, check in order:

- **Sequential portion:** does any phase run on only one worker?
- **Critical path:** is there a long dependency chain?
- **Granularity:** are tasks too small relative to management cost?
- **Load balance:** does one worker receive too much work?
- **Synchronization:** do locks or barriers stall workers?
- **Communication:** is exchanged data excessive or too fragmented?
- **Memory bandwidth:** is RAM saturated?
- **Cache coherence:** are there frequent updates to shared data?
- **NUMA:** do workers often access remote RAM?
- **I/O:** are workers waiting on the same device?

Each cause requires measurement evidence. Do not increase thread count merely because CPU utilization is low; the cause may be data dependencies or I/O waiting.

## 30. Common mistakes

- **Equating core count with speedup.** Having \(p\) cores does not mean time drops by a factor of \(p\).
- **Ignoring the sequential portion.** The sequential fraction sets Amdahl's limit.
- **Using Amdahl for a scaled problem without stating it.** Distinguish fixed-size and scaled-size.
- **Confusing speedup with efficiency.** Speedup measures time ratio; efficiency normalizes speedup by worker count.
- **Counting only work while ignoring span.** The critical path limits speed even with many workers.
- **Making tasks too small.** Scheduling cost can exceed useful work.
- **Making tasks too large.** Workers sit idle when processing times vary.
- **Using a global lock for partitionable data.** This creates a sequential bottleneck.
- **Treating communication as free.** Data exchange has latency and bandwidth limits.
- **Ignoring RAM bandwidth.** Multiple workers can contend for the same memory controller.
- **Neglecting false sharing and NUMA.** Logically independent data can still cause cache-line movement or remote RAM access.
- **Comparing two versions with different baselines.** Speedup is meaningful only when comparison conditions are clear.
- **Drawing conclusions from a single run.** Timing must be repeated and distributions reported.

## 31. Self-check

### Question 1

If \(T_1=100\) seconds and \(T_8=20\) seconds, what are speedup and efficiency?

**Answer:**

\[
S_8=\frac{100}{20}=5,
\qquad
E_8=\frac58=0.625=62.5\%.
\]

### Question 2

If 20% of the time is sequential, what is the maximum speedup under Amdahl?

**Answer:**

\[
S_{\max}=\frac1{0.2}=5.
\]

### Question 3

How do work \(W\) and span \(D\) differ?

**Answer:** Work is total useful work; span is the length of the longest dependency path. Work determines total workload, whereas span limits speed due to sequential dependencies.

### Question 4

Why can overly small tasks make a program slower?

**Answer:** Each task incurs creation, scheduling, management, and synchronization cost. When useful work is too small, overhead can exceed computation.

### Question 5

What is false sharing?

**Answer:** Two workers update independent variables lying on the same cache line, forcing the cache coherence mechanism to transfer ownership of the line back and forth and degrading performance.

### Question 6

How do strong scaling and weak scaling differ?

**Answer:** Strong scaling keeps problem size fixed and increases worker count; weak scaling increases problem size along with worker count to keep work per worker nearly steady.

## Conclusion

Parallel efficiency depends on concurrently executable work and coordination cost among workers. Speedup \(S_p=T_1/T_p\) and efficiency \(E_p=S_p/p\) measure practical outcomes; Amdahl's law shows how the sequential portion bounds speedup for a fixed problem, while Gustafson describes scaling capacity as problem size grows. The work-span model adds critical-path limits, while cost-optimality checks total consumed resources. Granularity, load balance, synchronization, communication, memory bandwidth, cache coherence, and NUMA can all raise overhead. Accurate evaluation requires repeated measurements, a consistent baseline, computing speedup and efficiency, and inspecting resources and access patterns to locate the true bottleneck.
