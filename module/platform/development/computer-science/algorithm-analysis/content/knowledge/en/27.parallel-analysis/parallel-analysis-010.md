# Contention, load imbalance, and false sharing

A parallel program can run slowly even after dividing work across multiple threads. The cause often lies not in the operation count of the sequential algorithm, but in how threads share resources and how work is distributed. When multiple threads contend for a lock, counter, queue, or memory bandwidth, they must wait for one another. When work pieces have different durations, some threads finish early while others stay busy. When threads update independent variables that happen to lie on the same cache line, the cache coherence protocol may repeatedly transfer cache-line ownership between cores. This last phenomenon is called false sharing.

These three issues can appear simultaneously and reduce speedup, increase latency, consume more energy, or make benchmark results unstable. To analyze a parallel algorithm, one must examine total work, critical-path length, contention level, load distribution, cache behavior, and coordination cost.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; we also examine lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Parallel Analysis** chapter and focuses on contention, load imbalance, and false sharing.

After this lesson, you can:

- Distinguish resource contention, load imbalance, true sharing, and false sharing.
- Explain the impact of locks, atomic operations, hot counters, and memory bandwidth.
- Use work, span, speedup, and efficiency to understand parallelism limits.
- Analyze why a static assignment schedule can leave cores idle.
- Choose among static, dynamic, guided scheduling, and work stealing.
- Identify false sharing at the cache-line level even when threads write different variables.
- Apply data partitioning, local reduction, batching, padding, and memory alignment.
- Balance task size against scheduling overhead.
- Evaluate the effects of NUMA, affinity, and shared I/O.
- Design benchmarks and verify the correctness of parallel programs.

## 1. Three phenomena that commonly degrade performance

### 1.1. Contention

Contention occurs when multiple threads need the same limited resource at the same time. The resource may be:
- A mutex or spinlock.
- An atomic variable updated by multiple cores.
- A shared queue.
- A locked data structure.
- A cache line that multiple cores want to write to.
- RAM, cache, network, or storage device bandwidth.

If the resource allows only one operation at a time, remaining threads must wait or retry. Adding threads can increase wait counts rather than completed work.

For example, if every thread updates a total variable protected by a lock, naturally independent additions become serialized at the lock region.

### 1.2. Load imbalance

Load imbalance occurs when work is divided unevenly in execution time. Some threads may finish early and sit idle, while a few remaining threads process heavy work items.

For instance, dividing an array into four segments with equal element counts does not guarantee each segment has equal cost if some elements trigger heavier processing. In graphs, dividing vertices equally does not guarantee equal edge counts or traversal workload.

### 1.3. False sharing

False sharing occurs when two or more threads access different variables that reside on the same cache line, and at least one thread writes. The cache coherence protocol must coordinate write ownership for the entire cache line, causing cores to repeatedly invalidate or transfer ownership of that cache line.

Threads do not logically share the same variable, so the program may have no data race. However, hardware manages coherence at cache-line granularity rather than per individual variable.

### 1.4. Comparison table

| Phenomenon | Primary cause | Common symptoms | Remediation direction |
|---|---|---|---|
| Contention | Multiple threads need the same resource | Lock wait time, atomic retries, hot queues | Shrink shared regions, shard resources, batch updates |
| Load imbalance | Work items have differing durations | Some workers sit idle while others still run | Better partitioning, dynamic scheduling, work stealing |
| False sharing | Independent variables sit on the same cache line | Cache coherence traffic rises with multiple writers | Padding, alignment, data layout, region ownership |
| Bandwidth limit | Multiple threads consume finite bandwidth together | Adding threads does not increase throughput | Increase data reuse, reduce bytes transferred, blocking |

One should not infer the cause merely from high CPU utilization or low speedup. Measure and inspect actual access patterns.

## 2. Parallel performance model

To understand the impact of these three phenomena, first establish the theoretical limits of the work.

### 2.1. Work and span

- **Work W:** total amount of work to perform if run on one processor under the chosen model.
- **Span S:** length of the longest dependency path; this is the minimum time in an idealized model with infinitely many processors.

With P processors, running time \(T_P\) has the lower bound:

\[
T_P\geq \max\left(\frac{W}{P},S\right)
\]

This bound indicates two limits:
- Cannot run faster than W/P because total work W must be performed.
- Cannot run faster than S because steps on the critical path depend sequentially.

### 2.2. Parallelism

Potential parallelism is defined as:

\[
\mathcal{P}=\frac{W}{S}
\]

If P is much larger than W/S, hardware may lack enough independent work to keep all processors busy. If P is smaller than or near W/S, opportunity to exploit parallelism remains, yet contention and imbalance can still push real time above the ideal bound.

### 2.3. Speedup and efficiency

Speedup:

\[
Speedup(P)=\frac{T_1}{T_P}
\]

Efficiency:

\[
Efficiency(P)=\frac{Speedup(P)}{P}
\]

If speedup is P, efficiency equals 1 (100%). In practice, synchronization, scheduling, communication, contention, and memory limits usually pull efficiency below 1.

### 2.4. Sequential portion and Amdahl's law

If a fraction f of work is sequential and the remainder can be ideally parallelized, maximum speedup with P processors is bounded by:

\[
Speedup(P)\leq
\frac{1}{f+\frac{1-f}{P}}
\]

Even without contention or false sharing, a sequential portion still caps speedup. If the sequential region is a shared lock, contention increases the effective sequential fraction.

### 2.5. Practical overhead

Real time can be described with a conceptual model:

\[
T_P \approx \frac{W}{P}+S+
T_{\text{sync}}+
T_{\text{imbalance}}+
T_{\text{coherence}}+
T_{\text{memory}}
\]

This is not an exact general identity for every system; components may overlap. Its purpose is to remind analysts to examine each source of overhead separately.

## 3. Lock contention

Locks protect shared data regions to prevent unsafe concurrent updates. However, if too many threads frequently need the same lock, the protected region becomes a bottleneck.

### 3.1. Critical section

Example:

    lock(mutex)
    shared_total = shared_total + value
    unlock(mutex)

If the operation inside is very short, acquiring/releasing the lock and waiting for it can exceed useful work. As thread count grows, more threads contend for the same lock.

### 3.2. Serialization

Suppose P threads must all enter the same critical section and it allows only one thread to run at a time. If total lock-holding time is significant, throughput of that region is capped by sequential processing speed.

Adding threads does not speed up the locked part. It can increase:
- Context switch counts.
- Thread wake-up counts.
- Waiting and cache-line contention on the lock itself.
- Tail latency when one thread holds the lock for a long time.

### 3.3. Coarse-grained and fine-grained locking

- **Coarse-grained locking:** one lock protects a large data scope. Easy to write and prove correct, yet can restrict parallelism.
- **Fine-grained locking:** multiple locks protect smaller regions. Can allow more concurrent operations, yet increases complexity, management cost, and deadlock risk.

Do not split locks too finely if operations are inherently short or most accesses still concentrate on the same region.

### 3.4. Deadlock and lock ordering

When an operation needs multiple locks, threads can wait in a cycle. A common rule is acquiring locks in a fixed global order. This rule helps prevent wait cycles in appropriate designs.

Reducing contention must not break concurrent correctness. Every optimization must preserve data invariants and synchronization rules.

## 4. Contention on atomic operations

Atomic operations allow updating a shared variable without an explicit mutex. However, atomics are not free and do not automatically eliminate contention.

### 4.1. Shared counter

Example:

    parallel_for each item:
        atomic_add(global_count, 1)

Each thread executes an atomic increment. If all update the same address, the cache line holding the counter becomes a hotspot. Hardware must coordinate write ownership across cores.

### 4.2. Retry overhead

Some atomic operations or lock-free structures use compare-and-swap (CAS) loops. When multiple threads modify one location simultaneously, one thread's success can force other threads to re-read and retry.

Lock-free does not mean every thread makes fast progress or faces no contention. The lock-free property typically guarantees at least one operation completes under certain conditions, yet an individual thread may still retry many times.

### 4.3. Local aggregation

Instead of updating one shared counter per element, each thread keeps its own counter:

    parallel_for worker t:
        local_count[t] = 0
        for item in partition[t]:
            if predicate(item):
                local_count[t] += 1

    total = sum(local_count)

Each thread updates private data; afterward a reduction step sums the results. Local increment count remains O(N), while the values to merge are only O(P).

This reduces contention whenever the merge step is small relative to the initial updates.

### 4.4. Sharding

Sharding splits one logical resource into multiple partitions. For example, replace one global counter with P counters or a set of buckets. Each thread updates a partition by a deterministic rule, and results are merged afterward.

Note:
- Uneven distribution can turn one shard into a hotspot.
- Reading the total requires merging multiple shards.
- Increasing shard count consumes memory.
- If multiple threads write the same shard, contention still exists.

### 4.5. Batching

If a thread has many updates, it can group them into a batch and update the shared resource once. For instance, replace 1,000 atomic increments with one addition of 1,000.

Batching reduces synchronization counts, yet can increase update latency and require holding local state. Choose batch size based on throughput and latency limits.

## 5. Memory and bandwidth contention

Even without shared locks, multiple threads can still compete for memory bandwidth.

### 5.1. Memory-bound problems

A loop may perform few computations per byte of data. When multiple cores read/write large arrays simultaneously, RAM bandwidth can hit its limit before CPUs run out of compute capacity.

In this case:
- Increasing threads initially may improve throughput.
- Past a point, adding threads brings no speedup.
- CPUs may stay below 100% across cores even though memory is saturated.
- Optimizing arithmetic operations may help less than reducing transferred data volume.

### 5.2. Arithmetic intensity

Arithmetic intensity is the number of arithmetic operations per byte transferred:

\[
I=\frac{\text{number of operations}}{\text{bytes transferred}}
\]

Algorithms with low I are typically sensitive to memory bandwidth. Increasing cache data reuse or using blocking can raise operations per byte transferred.

### 5.3. Shared reads and shared writes

Multiple threads only reading the same immutable data normally cause no write-ownership contention on cache lines. Yet multiple threads writing to the same cache line or location can trigger coherence communication.

If a structure has both heavily read fields and frequently updated fields, separating them can reduce unnecessary interaction.

### 5.4. NUMA

On NUMA systems, memory access time depends on the node holding the data page. A thread running on one socket yet repeatedly reading data allocated on another socket can experience different latency and bandwidth.

Common strategies:
- Bind threads to appropriate CPUs or CPU groups (affinity).
- Allocate data near the processing node (first-touch or proper NUMA policy).
- Partition data by node.
- Limit unnecessary remote accesses.

NUMA is a data-placement and bandwidth issue; it should not be confused with false sharing.

## 6. Load imbalance

The goal of load distribution is keeping workers sufficiently supplied with work throughout execution without letting scheduling overhead overwhelm useful computation.

### 6.1. Equal item counts do not guarantee equal time

Suppose there are 100 tasks:
- 90 tasks take 1 ms.
- 10 tasks take 20 ms.

Giving each thread 25 tasks can produce vastly different completion times depending on how the 10 heavy tasks are distributed. If several heavy tasks land on the same thread, other threads go idle early.

For graphs, vertex count does not fully reflect work when vertex degrees differ. For image processing, regions with many objects can take more work than background regions.

### 6.2. Completion time depends on the slowest worker

If each worker receives one partition with no redistribution, parallel loop time roughly equals the slowest partition's time plus overhead:

\[
T_P\approx \max_i W_i + T_{\text{overhead}}
\]

Where \(W_i\) is the processing time of worker i's share. Total work may be divided evenly by element count while max \(W_i\) remains large.

### 6.3. Static scheduling

Static scheduling partitions work pieces to workers in advance. For example, split an array into P contiguous chunks of roughly equal size.

Advantages:
- Low scheduling overhead.
- Predictable data ownership.
- Can improve locality.
- Results are usually more reproducible.

Disadvantages:
- Sensitive to per-element cost variation.
- A worker sits idle if its partition finishes early.
- Unsuitable when work arrives dynamically or durations are unpredictable.

### 6.4. Dynamic scheduling

Dynamic scheduling divides work into chunks. A worker finishing its current chunk fetches the next chunk from a queue or scheduler.

Advantages:
- Self-adjusts when chunks have differing processing times.
- Reduces risk of one worker holding all heavy work.
- Suits tasks with unpredictable durations.

Disadvantages:
- Incurs task-fetching and coordination cost.
- A shared queue can become a contention point.
- Small chunks can worsen locality.
- Processing order can vary across runs.

### 6.5. Guided scheduling

Guided scheduling typically starts with large chunks and shrinks chunk size over time. Large initial chunks reduce coordination overhead; smaller chunks near the end help balance remaining work.

This is a middle-ground option when task costs vary yet one wants to avoid paying high overhead for small chunks from the start.

## 7. Work stealing and recursive tasks

Work stealing suits many algorithms with task trees or dynamically spawned tasks.

### 7.1. Idea

Each worker maintains a deque (double-ended queue) holding tasks:
- A worker typically takes tasks from one end of its local queue.
- An idle worker can steal a task from another worker.
- Stealing normally occurs less frequently than local work retrieval.

This reduces reliance on a central queue.

### 7.2. Why can it balance well?

If one worker has many tasks while another runs out of work, the idle worker can take part of the work from the busy worker. The system adapts automatically to varying depths and widths of the task tree.

### 7.3. Limitations

Work stealing still incurs overhead:
- Failed steal attempts.
- Deque synchronization.
- Migrating state and data between workers.
- Cache misses when a worker processes data belonging to another worker.

If tasks are too small, steal cost can exceed the work. If work has tight dependencies or data cannot easily change ownership, benefits also shrink.

### 7.4. Idealized time bound

For certain work-stealing models on computation DAGs, expected-time results have the form:

\[
T_P=O\left(\frac{W}{P}+S\right)
\]

plus constants and scheduling-model assumptions. This must not be treated as a guarantee for every runtime, every workload, or every system with arbitrary I/O and contention.

## 8. Choosing chunk size

Chunk size determines the trade-off between load balance and overhead.

### 8.1. Chunk too large

- Few coordination steps.
- Usually better locality.
- Yet tail work can concentrate on one worker.
- Hard to balance if per-element time varies.

### 8.2. Chunk too small

- Many opportunities to balance load.
- Workers can quickly pick up new work.
- Yet increases task fetches, queue updates, and synchronization.
- Data can scatter, increasing cache misses and false sharing.

### 8.3. A selection model

Suppose each chunk has g elements, scheduling cost per chunk is c_s, and average processing cost per element is c_w. Scheduling overhead per element is approximately:

\[
\frac{c_s}{g}
\]

As g grows, amortized scheduling cost per element falls. Yet large chunks reduce redistributable units, raising imbalance risk.

There is no single optimal g for all workloads. One can start with chunks large enough to keep overhead small, then benchmark different values.

### 8.4. Contiguous chunks

For arrays, contiguous chunks let workers read adjacent regions. This can improve prefetching and locality. However, chunk boundaries must be checked if workers write elements on both sides of the same cache line.

## 9. False sharing at the cache-line level

False sharing is a data-layout and cache-coherence protocol issue.

### 9.1. Cache line

CPUs typically transfer cached data in cache lines, usually of a fixed architecture-dependent size. A small variable may share the same line with several other variables.

If one core writes a byte or word inside a cache line, the coherence protocol may need to grant ownership of that cache line to the writing core. Copies of the line on other cores may be invalidated.

### 9.2. False sharing example

Suppose a structure:

    struct Counters:
        count_A
        count_B

Thread 0 updates only count_A; thread 1 updates only count_B. The two fields are distinct, so there is no logical data conflict. Yet if they lie on the same cache line, each write can bounce the cache line back and forth between the two cores.

### 9.3. False sharing and true sharing

- **True sharing:** multiple threads actually read/write the same variable or same data location.
- **False sharing:** threads access different variables that share the same cache line.

True sharing typically requires changing synchronization algorithms or data partitioning. False sharing can often be reduced by changing memory layout and region ownership.

### 9.4. Not necessarily a data race

If each thread writes only to its own variable and never reads another thread's variable, the program can be completely correct under the language memory model. False sharing still degrades performance due to coherence traffic.

Conversely, if two threads write the same variable without synchronization, that may be a data race or concurrency violation; padding does not fix this correctness bug.

### 9.5. Symptoms

- The program runs fast with one thread yet unusually slowly when adding threads.
- CPU utilization is high yet throughput barely grows.
- Private local counters still generate coherence traffic.
- Changing padding or alignment noticeably alters performance.
- Hardware profilers report rising cache-to-cache transfers or coherence events.

These are suggestive signs, not sole proof. Verify with a profiler or controlled experiments.

## 10. Fixing false sharing

### 10.1. Padding and alignment

Independently updated variables can be placed in separate cache-line regions. Illustrative example:

    struct alignas(CACHE_LINE_SIZE) PaddedCounter:
        value
        padding_to_next_line

    counters[P]  // each element starts at a cache line boundary

CACHE_LINE_SIZE must match the architecture or be provided by the platform. Do not assume every machine has the same cache-line size.

Padding increases memory consumption. If there are millions of counters, this cost can be significant.

### 10.2. Per-worker ownership of data regions

Instead of having workers write to scattered elements, partition into contiguous segments and assign each segment to one worker. Partition boundaries can be aligned to prevent two workers from writing to the same cache line.

### 10.3. Local aggregation then reduction

Each worker writes results into a local variable or private region. At the end, a reduction step merges the results.

This is usually more efficient than updating one shared variable per element.

### 10.4. Separating hot and cold fields

If a structure has frequently updated fields and read-only fields, separate them into different memory regions. This avoids writing to cache lines holding data that other workers only want to read.

### 10.5. Structure of Arrays and Array of Structures

- **Array of Structures (AoS):** each element holds multiple fields.
- **Structure of Arrays (SoA):** each field is stored in a separate array.

If workers update the same field across consecutive elements, SoA can improve layout and locality. However, the choice depends on overall access patterns; SoA is not always better than AoS.

### 10.6. Padding is not a cure-all for contention

If all threads update the exact same true variable, placing it on its own cache line does not eliminate true sharing. If RAM bandwidth is the limit, padding can worsen performance by increasing data volume. Identify the true root cause before optimizing.

## 11. Example: parallel counters

Problem: count elements in an array satisfying condition P(x).

### 11.1. Using a shared counter

    atomic_count = 0

    parallel_for x in A:
        if P(x):
            atomic_add(atomic_count, 1)

The advantage is short code, clear semantics, and atomic protection on increments. The disadvantage is all threads update the same address.

If N is large and the matching fraction is high, atomic updates can become numerous and cause contention.

### 11.2. Using private counters

    parallel_for worker t:
        local[t] = 0
        for x in partition[t]:
            if P(x):
                local[t] += 1

    result = 0
    for t = 0 to P - 1:
        result += local[t]

Each worker updates a private counter. Merging requires only P additions. Total checks remain O(N), and total extra work is O(P).

If local[t] sits adjacent to local[t+1] on the same cache line and workers update continuously, false sharing can still occur. Padding or cache-line-aligned private regions can be applied if a profiler confirms the issue.

### 11.3. Comparison

| Criterion | Shared atomic counter | Local counters |
|---|---|---|
| Per-element update | Atomic on one location | Local addition |
| Contention | Potentially high | Lower |
| Merge step | None needed | O(P) |
| Auxiliary memory | O(1) | O(P) |
| False sharing | True sharing on shared variable | Possible if counters sit close together |
| Code complexity | Simple | Requires reduction |

### 11.4. Correctness

If every element is processed exactly once and each worker updates only its own counter, the final result is the sum of local counters. Because partitions do not overlap and cover the entire array, every element is examined once.

If partitions overlap or skip elements, the result is wrong even with zero contention.

## 12. Example: processing irregular graphs

Parallel graph traversal can suffer load imbalance due to varying vertex degrees.

### 12.1. Equal vertex split

If V vertices are split into P equal groups, each worker gets about V/P vertices. Yet one vertex may have very few edges, while another has millions of edges.

Equal vertex counts do not mean equal edge traversal counts.

### 12.2. Splitting by estimated work

Sum of vertex degrees can yield a more balanced partitioning. However, actual cost also depends on:
- Newly discovered edges.
- Duplicates and visited checks.
- Contention when multiple workers discover the same vertex.
- Frontier size across rounds.

### 12.3. Frontiers and shared queues

If all workers push newly discovered vertices into one shared queue, that queue can become a contention point. Per-worker local buffers can be used, merging frontiers at each round.

### 12.4. Work stealing

Workers with little work can take additional tasks from other workers. However, consider data transfer cost, adjacency-list locality, and synchronization of visited state.

## 13. Correctness when optimizing parallel code

Optimizing contention or false sharing must never break correctness.

### 13.1. Data race

A data race occurs when multiple threads access the same memory location, at least one operation is a write, and there is no proper synchronization under the language memory model.

False sharing is not automatically a data race because threads may access distinct variables.

### 13.2. Race condition

A race condition is a logic bug where the outcome depends on uncontrolled execution order. It can arise even when individual operations are atomic.

For example, checking and then updating a structure in two separate operations can be interleaved by another thread in between, breaking an invariant.

### 13.3. Atomicity and visibility

An atomic operation guarantees atomicity of that specific operation and can provide memory ordering under the chosen memory order. It does not automatically protect a multi-operation sequence as a single transaction.

When replacing a mutex with atomics, prove:
- Each update is atomic at the right location.
- Required happens-before relationships are established.
- No invalid intermediate state is observed.
- All exit and error paths preserve invariants.

### 13.4. Reduction and operation order

For non-overflowing integer addition, changing addition grouping order does not change the result. For floating-point numbers, addition is not strictly associative:

\[
(a+b)+c\ne (a+(b+c))
\]

due to rounding. Parallel reduction can produce results differing by a few bits from sequential execution. If reproducible results or tight error bounds are required, select an appropriate summation strategy and error criterion.

### 13.5. Testing

Combine:
- Data invariant checks.
- Stress testing across many thread counts.
- Running multiple schedules or seeds.
- Thread sanitizer/race detector where supported.
- Comparing outputs against a trusted sequential version.
- Boundary testing such as empty arrays, single elements, uneven partitions, and very heavy tasks.

## 14. Measurement and diagnosis

Do not optimize by guesswork. Measure to distinguish contention, imbalance, false sharing, and bandwidth limits.

### 14.1. Measuring speedup vs. thread count

Run the same workload with:

\[
P=1,2,4,8,\ldots
\]

Record \(T_P\), speedup, and efficiency. If time fails to drop as P grows, investigate causes:
- Work/span limit reached.
- Contention increasing.
- Load imbalanced.
- Memory bandwidth saturated.
- Task-creation or synchronization overhead.
- I/O bottleneck.

### 14.2. Measuring wait times

If provided by the runtime or profiler, record:
- Mutex wait time.
- Lock contention count.
- CAS retry count.
- Worker idle time.
- Tasks per worker.
- Work-fetching time.
- I/O wait time.

These metrics identify which costs grow with P.

### 14.3. Measuring cache coherence and false sharing

Hardware profilers can expose cache miss, cache-to-cache transfer, or coherence traffic events. Event names and meanings depend on CPU and tool.

A useful experiment compares:
1. Private counters placed adjacently.
2. Counters padded/aligned.
3. Same thread count and same workload.
4. Multiple runs under identical conditions.

If padding cuts coherence traffic and improves time, that is stronger evidence than looking at speedup alone.

### 14.4. Measuring load distribution

Record processing time or work units completed per worker. Compare:
- Mean.
- Median.
- Maximum.
- Standard deviation.
- Idle time percentage.

If max is much larger than mean, load distribution may be the issue.

### 14.5. Controlling benchmarks

- Use the same input data and seed.
- Warm up the runtime if needed.
- Record actual thread count used.
- Avoid other processes generating uncontrolled CPU/I/O load.
- Repeat enough times and report median or percentiles.
- Measure both wall-clock and CPU time.
- Do not test only tiny cache-resident workloads if the real application handles large data.
- Document compiler, runtime, CPU, RAM, NUMA, and affinity policy.

### 14.6. Sample benchmark table

| P | Time \(T_P\) | Speedup | Efficiency | Worker idle | Lock wait | Notes |
|---:|---:|---:|---:|---:|---:|---|
| 1 | \(T_1\) | 1.0 | 1.0 | — | — | Sequential baseline |
| 2 | measured | \(T_1/T_2\) | Speedup/2 | measured | measured | |
| 4 | measured | \(T_1/T_4\) | Speedup/4 | measured | measured | |
| 8 | measured | \(T_1/T_8\) | Speedup/8 | measured | measured | |

Never enter fabricated numbers into a results table. The “measured” cells must be replaced with experimental data.

## 15. Workflow for resolving a parallel bottleneck

When speedup is low or drops as thread count grows, proceed in order:

1. **Confirm the workload.** Are inputs, operation counts, and outputs identical across runs?
2. **Measure the sequential baseline.** Is there a correct and reasonably optimized sequential version?
3. **Compute W and estimate S.** Is there enough parallel work to use P workers?
4. **Measure load distribution.** Do workers have similar completion times?
5. **Measure synchronization.** Are locks, atomics, or queues experiencing contention?
6. **Check memory bandwidth.** Are there signs of saturation as threads increase?
7. **Check false sharing.** Do independently updated variables share the same cache line?
8. **Check NUMA and affinity.** Is data close to the worker processing it?
9. **Try another scheduling policy.** Static, dynamic, guided, or work stealing.
10. **Tune chunk size.** Balance scheduling cost against imbalance.
11. **Reduce shared updates.** Local aggregation, batching, or sharding.
12. **Remeasure each change.** Keep one variable changing at a time to isolate impact.
13. **Verify correctness.** Stress test and compare with sequential outputs.
14. **Report limits.** State remaining sequential portions, residual contention, and hardware limits.

Do not change locks, chunk size, data layout, and thread count simultaneously and infer the cause from a single result.

## 16. Technique selection table

| Symptom | Possible cause | Technique to try | What to monitor |
|---|---|---|---|
| High lock wait | Many workers enter critical section together | Shrink lock scope, sharding, local aggregation | Correctness and lock counts |
| High CAS retries | Atomic hotspot | Batching, sharding state, reduction | Merge latency |
| Uneven worker idle | Tasks have differing costs | Dynamic scheduling, work stealing | Scheduling overhead |
| Padding clearly helps | False sharing | Alignment, padding, cache-line partitioning | Memory increase |
| Adding workers does not raise throughput | RAM bandwidth saturated | Blocking, cache reuse, reducing data traffic | Cache misses and bandwidth |
| High remote memory | Unsuitable NUMA placement | First-touch, affinity, per-node partitioning | Balance across nodes |
| Hot shared queue | Scheduler/queue contention | Local queues, batching, work stealing | Task fetch and migration cost |

## 17. Self-check exercises

### Exercise 1: Distinguishing three phenomena

Three workers update three distinct variables, yet the three variables lie within the same cache line. Which phenomenon can occur?

**Reference answer:** False sharing. The variables are logically distinct, yet cache coherence manages the whole cache line.

### Exercise 2: True sharing

Ten threads increment one atomic variable together. Is this false sharing or true sharing?

**Reference answer:** True sharing, because all truly update the exact same logical location. Atomics guarantee atomicity but do not eliminate contention.

### Exercise 3: Load imbalance

One thread processes 100 heavy tasks, while three other threads process 100 light tasks each. Why is dividing task count equally not necessarily good?

**Reference answer:** Task durations differ. The worker receiving heavy tasks can become a bottleneck; task count does not reflect work.

### Exercise 4: Work and span

A DAG has W = 120 million units of work and S = 10 million units of time in the model. With P = 8, what lower bound applies?

**Reference answer:**

\[
T_8\geq\max(120/8,10)=15
\]

in the same work/time units of the model.

### Exercise 5: Speedup and efficiency

A program has \(T_1=40\) seconds and \(T_4=14\) seconds. What are speedup and efficiency?

**Reference answer:**

\[
Speedup=40/14\approx2.86
\]

\[
Efficiency=2.86/4\approx0.714
\]

i.e., approximately 71.4%.

### Exercise 6: Local aggregation

Why can local counters followed by reduction be faster than a shared atomic counter?

**Reference answer:** Each worker updates private state, reducing true sharing; only P values need merging instead of synchronizing every single update.

### Exercise 7: Chunk size

What costs can overly small chunks cause?

**Reference answer:** Increased task-fetch counts, scheduler overhead, queue synchronization, and potentially worse locality.

### Exercise 8: Static or dynamic

A loop has nearly uniform cost per element and contiguous data. Which schedule is usually a reasonable starting point?

**Reference answer:** Static scheduling with contiguous segments, because of low overhead and good locality. Benchmark to confirm.

### Exercise 9: Work stealing

Why is work stealing helpful for task trees with uneven branches?

**Reference answer:** Idle workers can fetch extra work from busy workers, adapting to dynamic task distributions.

### Exercise 10: False sharing and data race

If each worker writes a separate variable, does false sharing prove there is a data race?

**Reference answer:** No. False sharing is a performance issue due to cache lines; a data race depends on accessing the same location and the language's synchronization rules.

### Exercise 11: Padding

Can padding solve all contention?

**Reference answer:** No. It can reduce false sharing, yet does not eliminate true sharing on a shared variable or RAM bandwidth limits.

### Exercise 12: Bandwidth

Adding workers fails to increase throughput while CPU time per worker stays low. Which cause should be checked?

**Reference answer:** Memory bandwidth may be saturated, or workers are waiting on data from the memory hierarchy.

### Exercise 13: NUMA

A worker runs on socket 0 while data is allocated mainly on socket 1. What can happen?

**Reference answer:** Remote memory accesses across the NUMA interconnect, raising latency or reducing bandwidth. Consider first-touch, affinity, and per-node partitioning.

### Exercise 14: False sharing benchmark

Design an experiment to test for false sharing.

**Reference answer:** Run the same workload with private counters placed adjacently versus spaced apart by cache lines; keep thread count, data, and configuration identical; measure time and coherence events across multiple runs.

### Exercise 15: Floating-point reduction

Why can a parallel reduction on floating-point numbers differ from sequential results?

**Reference answer:** Floating-point addition is not strictly associative due to rounding; changing the grouping order of additions can alter results by a few bits.

## 18. Key takeaways

Contention, load imbalance, and false sharing are three distinct causes that can jointly degrade parallel performance. Contention arises when multiple workers need the same resource; load imbalance arises when work durations differ; false sharing occurs when independent variables lie on the same cache line and are written by multiple cores.

Work W and span S give the lower bound \(T_P\geq\max(W/P,S)\), yet real time also incurs synchronization, scheduling, coherence, memory, and I/O costs. Static scheduling generally has low overhead and good locality; dynamic scheduling, guided scheduling, and work stealing suit varying task costs, provided coordination overhead is not excessive.

To reduce contention, shrink lock scopes, use local aggregation, reduction, sharding, or batching. To reduce imbalance, partition by estimated work, adjust chunk size, or redistribute tasks. To reduce false sharing, lay out data by cache line, apply controlled padding, and grant contiguous region ownership to each worker. Padding fixes neither true sharing nor data races.

An optimization is trustworthy only when measured on the same workload and configuration while preserving correctness. Report speedup, efficiency, wait times, load distribution, cache/coherence events, bandwidth, and I/O where applicable. Always state the model, hardware, thread count, and assumptions when reporting results.
