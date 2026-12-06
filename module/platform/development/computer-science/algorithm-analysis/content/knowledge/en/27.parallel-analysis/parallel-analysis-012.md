# Why reducing span alone does not guarantee faster actual runtime

In parallel analysis, depth (or span) denotes the longest chain of dependent steps an algorithm must traverse. Reducing depth is often an important goal because it shortens the critical path and increases the potential for executing many tasks concurrently. However, an algorithm with smaller depth does not necessarily run faster on a real computer.

Actual running time also depends on total amount of work, processor count, scheduling policy, task size, synchronization, data transfer, memory bandwidth, I/O, and load balance. A transformation may shorten the critical path while simultaneously adding operations, creating too many tiny tasks, increasing synchronization points, or causing more data movement. When the new costs exceed the time saved, the program can run slower.

The work-span model gives us two basic quantities: work \(W\), which is total work, and span \(S\), which is the longest dependency path. With \(P\) processors, ideal time is lower-bounded by:

\[
T_P\ge \max\left(\frac WP,S\right).
\]

This bound helps identify two important limits, yet does not fully describe system overhead. To evaluate an algorithmic change, examine \(W\), \(S\), how tasks distribute over time, and hardware costs incurred.

This lesson explains why reducing depth does not imply reducing runtime; analyzes the effects of work overhead, scheduling, synchronization, communication, memory, I/O, and load imbalance; illustrates with reduction and prefix scan; and establishes a workflow to compare, measure, and decide on a parallel design. The goal is learning how to turn a theoretical improvement on a DAG into an observable empirical improvement.

This lesson belongs to the **Parallel Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. When evaluating a parallel transformation, analyze work, span, memory, communication, I/O cost, and measurement conditions together. There are no additional notes for this lesson.

## 1. What is depth and what does it fail to tell?

A parallel algorithm can be described by a directed acyclic task graph (DAG). Each node represents a task; an edge \(u\rightarrow v\) indicates task \(v\) can execute only after \(u\) finishes.

### 1.1. Work and span

Work is the total cost of all tasks:

\[
W=\sum_{v\in V}w(v).
\]

Span is the total cost along the longest dependency path:

\[
S=\max_{\pi}\sum_{v\in\pi}w(v).
\]

If every node has unit cost, span is simply the number of nodes on the longest path. If tasks have varying durations, weights must be used; merely counting levels may not reflect true time.

In the idealized model:

\[
T_1=W,\qquad T_\infty=S.
\]

\(T_1\) is time on one processor; \(T_\infty\) is time when infinitely many processors exist with zero scheduling or data-transfer overhead.

### 1.2. What can reducing depth improve?

If a transformation lowers span from \(S\) to \(S'\), with \(S'<S\), the longest dependency path is shorter. This can:

- Reduce minimum time caused by dependencies.
- Increase available parallelism \(W/S\), if work does not grow too much.
- Allow the scheduler to utilize more processors.
- Reduce waiting time between dependent stages.

Yet span is only one term in the time bound. If work grows, processors must perform extra work. If overhead grows, processors may spend time managing and waiting rather than computing.

### 1.3. Depth is not measured runtime

Depth is typically analyzed in an abstract model where:

- Each task's cost is fixed.
- Independent tasks can run concurrently.
- Dispatching a task onto a processor costs nothing or is already modeled.
- Needed data is ready when the task starts.
- Synchronization and communication are accounted for under specific assumptions.

Real computers have finite processors, caches, bandwidth, networks, storage devices, and runtimes. A DAG with small span can still take a long time if tasks repeatedly wait on data or contend for resources.

## 2. Theoretical bounds and their limits

With \(P\) identical processors, the two fundamental lower bounds are:

\[
T_P\ge \frac WP,\qquad T_P\ge S.
\]

Therefore:

\[
\boxed{T_P\ge\max(W/P,S)}.
\]

The first bound stems from total work; the second stems from the critical path.

### 2.1. Upper bound from work and span

In the DAG model with a suitable scheduler, a common upper bound takes the form:

\[
T_P=O\left(\frac WP+S\right).
\]

Brent's theorem shows that a DAG's work can be scheduled on \(P\) processors in time of the same order as the sum of work divided by \(P\) and span.

This is a strong result, yet its scope must be understood properly: it applies to the chosen ideal scheduling model. If the system pays extra task creation, synchronization, data transfer, cache miss, or I/O costs absent from the DAG, actual runtime can be significantly larger.

### 2.2. When a transformation changes both work and span

Suppose algorithm A has \((W_A,S_A)\), algorithm B has \((W_B,S_B)\), and:

\[
S_B<S_A,\qquad W_B>W_A.
\]

Ideal bounds of the two algorithms have the form:

\[
T_A(P)\approx W_A/P+S_A,
\]

\[
T_B(P)\approx W_B/P+S_B.
\]

These are expressions for comparing trends, not exact times. If B's work grows substantially, the \(W_B/P\) term can exceed the span savings.

A span-reducing transformation is beneficial only when the combined impact of work, span, and overhead on the target configuration lowers runtime.

### 2.3. Simple numerical example

Suppose two algorithms have the following metrics:

| Quantity | Algorithm A | Algorithm B |
|---|---:|---:|
| Work \(W\) | 1,000,000 | 4,000,000 |
| Span \(S\) | 100,000 | 10,000 |
| \(W/S\) | 10 | 400 |

B has a 10x shorter span and higher parallelism. Yet on \(P=8\) processors:

\[
W_A/P=125{,}000,\qquad W_B/P=500{,}000.
\]

A's lower bound is 125,000, while B's lower bound is 500,000. B has a shorter critical path yet must perform far more work. From span alone one cannot conclude B is faster.

With \(P=256\), the work-divided-by-P term shrinks; B's span advantage may become more important. Thus, the ranking of two algorithms can depend on processor count.

## 3. Work overhead: reducing span by doing extra work

One way to reduce depth is creating additional parallel computations, copying data, or recomputing certain results. The critical path may shrink while total work grows.

### 3.1. Work-efficient

A parallel algorithm is called work-efficient when its work has the same asymptotic order as the best sequential algorithm or standard baseline sequential algorithm used for comparison.

For example, summing \(n\) elements via a reduction tree has:

\[
W=\Theta(n),\qquad S=\Theta(\log n).
\]

It maintains linear work like sequential summation while reducing span from linear to logarithmic.

### 3.2. Work overhead

Let \(W_s\) be the work of the reference sequential algorithm and \(W_p\) be the work of the parallel algorithm. The factor:

\[
\rho_W=\frac{W_p}{W_s}
\]

measures work overhead.

- \(\rho_W\) near 1: the parallel algorithm performs work of the same order as the sequential version.
- Large \(\rho_W\): the parallel algorithm performs substantial extra work.
- \(\rho_W\) growing with input size: redundant work can become increasingly significant.

Work overhead is not always bad. Doing extra work to reduce span can be acceptable if processor count is large enough and overall runtime still drops. Yet the trade-off must be measured and explained.

### 3.3. Example: prefix scan

Prefix scan takes array \(A\) and produces:

\[
B[i]=\sum_{j=0}^{i}A[j].
\]

The sequential method has work \(\Theta(n)\) and span \(\Theta(n)\).

A recursive doubling method updates many positions across \(\Theta(\log n)\) stages. Each stage can perform \(\Theta(n)\) operations, leading to:

\[
W=\Theta(n\log n),\qquad S=\Theta(\log n).
\]

This method reduces span yet increases work from linear to \(n\log n\).

A work-efficient scan algorithm such as Blelloch scan has:

\[
W=\Theta(n),\qquad S=\Theta(\log n),
\]

with constants and read/write counts depending on implementation. It achieves short span without paying \(O(\log n)\) work overhead per element.

### 3.4. Comparing scans

| Method | Work | Span | Characteristics |
|---|---:|---:|---|
| Sequential prefix sum | \(\Theta(n)\) | \(\Theta(n)\) | Low overhead, sequential dependency |
| Recursive doubling | \(\Theta(n\log n)\) | \(\Theta(\log n)\) | Low depth, larger work |
| Work-efficient scan | \(\Theta(n)\) | \(\Theta(\log n)\) | Keeps linear work, multiple stages and synchronizations |

Scan shows that span reduction can be achieved in multiple ways. Work-efficient approaches are usually a good starting point, yet runtime still depends on communication, memory, and hardware structure.

## 4. Scheduling and task creation overhead

A parallel task does not appear on a processor automatically. The runtime must create, store, dispatch, dequeue, and track its state.

### 4.1. Tasks too small

If a task executes only a few additions while task creation and enqueuing take comparable or longer time, overhead overwhelms useful work.

For example, spawning a separate task for each array element can generate millions of tasks. Even if the DAG has many independent nodes and low computational span, the runtime must manage an enormous number of tasks.

### 4.2. Tasks too large

If data is bundled into a few huge tasks, total task count can be fewer than processor count. Some processors sit idle while large tasks keep running.

Large tasks also cause load imbalance if processing time varies across chunks.

### 4.3. Grain size

Grain size is the amount of work in each task. When choosing grain size, balance:

- Tasks large enough that overhead is small relative to computation.
- Enough tasks to distribute across processors.
- Tasks not too large so the scheduler can balance load.
- Good cache locality for data inside a task.
- Task creation cost not extending the critical path.

There is no single optimal grain size for all data and hardware. Test several sensible block sizes and measure.

### 4.4. Scheduling cost can lie on the critical path

If a task is spawned only after the previous task completes, task-creation cost can chain onto the critical path. An algorithm that reduces computational span yet adds many sequential task spawns may fail to reduce execution span.

When modeling, task creation costs can be represented as weighted nodes or edges. Ignoring those costs makes the span bound reflect only the ideal computation DAG.

## 5. Synchronization and barriers

Synchronization ensures tasks observe data in a valid state. Yet synchronization also forces processors to wait.

### 5.1. Barriers

A barrier forces tasks in a group to reach the same point before the next stage begins.

An algorithm with \(k\) reduction levels may need synchronization after each level. Even though operations within each level are independent, the next level must still wait for the previous level and barrier to finish.

If each barrier costs \(h\), overhead can scale as:

\[
O(kh).
\]

With a reduction tree, \(k=\Theta(\log n)\). For very small tasks, barrier time can exceed computation time per level.

### 5.2. Locks and atomic operations

Locks, compare-and-swap, and atomic updates can cause contention when multiple processors update the same location.

A sum variable using atomic add can create a hotspot. Many tasks that are independent on input data still become serialized at the shared update operation.

### 5.3. Reducing synchronization

Some techniques to reduce synchronization counts:

- Group multiple operations into one task.
- Use local reductions and combine results afterward.
- Use partitioned data structures.
- Replace one global lock with multiple local locks if correctness permits.
- Use two-phase algorithms instead of continuous shared updates.

These changes also carry memory or extra-work costs; analyze both.

## 6. Communication and data transfer cost

In multi-machine or multi-node systems, tasks may need data from another processor. Data transfer has latency and message-size costs.

### 6.1. Latency-bandwidth model

A simple model for the transfer time of an \(m\)-byte message is:

\[
T_{\text{comm}}(m)=\alpha+\beta m,
\]

where:

- \(\alpha\): fixed startup latency per transfer.
- \(\beta\): transfer time per byte, related to the inverse of bandwidth.
- \(m\): data size.

An algorithm with small computational span yet generating very many small messages can pay the \(\alpha\) cost repeatedly.

### 6.2. Message count and message size

Two designs can transfer the same total bytes yet take different times:

- Many small messages: pay startup latency repeatedly.
- Fewer large messages: reduce startup counts yet may wait to gather data.

Optimization usually requires reducing both total bytes and message count.

### 6.3. Topology and data placement

Communication within a socket, across sockets, over a local network, or across a cluster has different latencies. An unweighted DAG does not reflect these differences.

If tasks frequently send data across a network, execution span may include many sequential transfers. In that case, reducing computation levels while increasing communication rounds can worsen runtime.

## 7. Memory, cache, and locality

CPUs process data only once data reaches the compute units. Memory bandwidth and latency can dominate running time even when a DAG has many independent tasks.

### 7.1. Cache locality

An algorithm may reduce span by splitting data into many tiny tasks. Yet if each task accesses disjoint memory regions, cache misses rise and efficiency drops.

Conversely, tasks processing contiguous data blocks typically utilize caches better.

### 7.2. False sharing

Two threads may write to two different variables that reside on the same cache line. Cache coherence must exchange cache-line ownership, causing extra traffic and delays.

Logically, the two tasks are independent; at the hardware level, they still contend for a single data-transfer unit.

### 7.3. NUMA

On NUMA systems, memory access time depends on memory placement relative to the CPU. If a task runs on a different socket from where its data was allocated, accesses can be slower.

A schedule that reduces span while scattering tasks far from their data can increase memory time.

### 7.4. Bandwidth saturation

When many processors read/write data concurrently, memory bandwidth can hit its limit. Adding CPUs past saturation does not speed up data delivery.

An algorithm with high computational parallelism yet low arithmetic intensity (few operations per byte) is often memory-bound.

## 8. I/O and out-of-core algorithms

If data exceeds RAM, the algorithm must read and write data through external storage. In that case, I/O counts can matter more than CPU operation counts.

### 8.1. I/O model

A common model considers:

- \(N\): number of data elements.
- \(B\): number of elements in one I/O block.
- \(M\): main memory capacity in elements.

The number of block transfers between main memory and external storage can be the dominant resource.

An algorithm that reduces span yet increases data passes or creates many intermediate files can run slower due to increased I/O.

### 8.2. Coalescing accesses

Large sequential block reads and writes are usually more efficient than small random accesses. Parallel designs must avoid having workers read the same region redundantly or issue many tiny I/O requests.

### 8.3. When is another model needed?

If time is dominated by disk, network, or accelerator device I/O, the W/S metric alone is insufficient. Combine an I/O model, communication model, or actual bandwidth measurement.

## 9. Load imbalance and straggler tasks

Even when total work and span look good, running time can be dominated by a few slow tasks.

### 9.1. Task time distribution

Suppose there are \(P\) workers and many tasks. If most tasks finish quickly while one task takes a long time, other workers sit idle waiting for the last task.

This is the tail effect.

### 9.2. Uneven data

In graphs, search, image processing, or data analytics, processing steps per element can vary. Dividing element counts equally across workers does not necessarily divide work equally.

For example, a worker assigned a dense graph region may process far more edges than a worker assigned a sparse region.

### 9.3. Dynamic scheduling

A dynamic scheduler can dispatch new tasks to idle workers. It helps balance load yet incurs queue, synchronization, and task-state access overhead.

If tasks are too small, scheduler cost can be large. If tasks are too large, workers may wait long when a hard block has not finished.

### 9.4. Work stealing

Some runtimes use work stealing: idle workers pull tasks from a busy worker's queue. This technique can improve load balance for suitable DAGs, yet cannot erase the critical path or data-movement costs.

## 10. Sequential portions and the Amdahl bottleneck

An algorithm can shrink span in most of the program yet still be dominated by one sequential section.

If a fraction \(f\) of sequential time cannot be parallelized, Amdahl's law gives:

\[
\operatorname{Speedup}(P)
\le
\frac{1}{f+(1-f)/P}.
\]

As processor count approaches infinity:

\[
\operatorname{Speedup}_{\max}\le\frac1f.
\]

### 10.1. Example

If 5% of the time is sequential, the ideal speedup limit is:

\[
1/0.05=20.
\]

Even if the parallel portion's span is reduced very low, speedup still cannot exceed 20 in this model.

### 10.2. Where can the sequential portion appear?

- Reading and parsing input.
- Allocating data structures.
- Runtime initialization.
- Building schedules or partitions.
- Final result aggregation.
- Writing results.
- A sequentially dependent algorithmic step.

An improvement optimizing only the parallel portion cannot remove a bottleneck in another phase.

## 11. Resource contention and oversubscription

Having more workers than physical cores or hardware threads can force the system to context-switch frequently.

### 11.1. Context switching

When too many runnable threads exist, the OS must time-slice CPU access among them. Context switching incurs overhead and can evict cache data.

### 11.2. Shared-resource contention

Workers can compete for:

- Memory bandwidth.
- Shared caches.
- Memory allocators.
- Global locks.
- I/O controllers.
- Network connections.

Increasing worker count can lower throughput past a threshold.

### 11.3. Choosing worker count

Do not assume more workers is always better. Measure according to physical cores, hardware threads, NUMA, and workload. Fewer workers than logical threads may be needed if the task is memory-bound or I/O-bound.

## 12. Reordering computations and correctness

Reducing span often requires changing the order in which operations execute. For some operations, results stay unchanged; for floating-point arithmetic, ordering can affect results.

### 12.1. Associativity

An operation \(\oplus\) is associative if:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Associativity permits replacing a sequential chain with a tree without changing the mathematical result.

### 12.2. Floating-point numbers

Floating-point addition is not strictly associative due to rounding. For example, adding a very large number and a small number can lose the small part; changing addition order can yield a different result.

Thus, a tree reduction can produce a different result from sequential summation despite the same mathematical formula.

### 12.3. Determinism

If bit-for-bit reproducible results are required, control reduction order, partitioning, and the operations used. A parallel algorithm without deterministic ordering may produce slightly different results across runs.

### 12.4. Correctness is mandatory

An algorithm that runs faster yet introduces race conditions, omits dependencies, or changes output semantics is not a valid optimization. Before comparing runtimes, confirm both versions solve the same problem and satisfy the same correctness criteria.

## 13. Example: tree reduction on a small array

Consider summing \(n\) elements.

### 13.1. Sequential summation

~~~text
SUM_SEQUENTIAL(A):
    total = 0

    for i = 0 to n - 1:
        total = total + A[i]

    return total
~~~

With unit-cost additions:

\[
W_s=\Theta(n),\qquad S_s=\Theta(n).
\]

### 13.2. Tree reduction

~~~text
SUM_TREE(A):
    while length(A) > 1:
        in parallel for each pair of values:
            replace pair with their sum

    return A[0]
~~~

Ideal work and span:

\[
W_p=\Theta(n),\qquad S_p=\Theta(\log n).
\]

In terms of DAG structure, this is a clear improvement.

### 13.3. Why can a small array still run slowly?

A real implementation may need to:

- Initialize a thread pool or task runtime.
- Partition the array into tasks.
- Allocate intermediate buffers.
- Synchronize after each level.
- Merge final results.
- Move data across caches or workers.

When \(n\) is small, sequential summation needs only a simple loop. Parallel overhead can exceed the saved time.

### 13.4. Illustrative cost example

Suppose each addition costs 1 unit, \(n=64\), \(P=8\).

- Sequential summation: about 64 units.
- Tree reduction: work is still about 63 additions; ideal computation across 8 workers may be only around 8–12 units depending on schedule.
- If task creation, synchronization, and allocation cost 40 units total, parallel runtime may be around 48–52 units.

In this example, parallel execution may still be slightly faster, yet the gain is much smaller than predicted from span alone. If overhead is 70 units, the parallel version will be slower.

These numbers only illustrate how to compare; actual overhead must be measured on the target system.

### 13.5. Threshold for switching to parallel

A threshold \(n_0\) can be set:

~~~text
SUM(A):
    if length(A) < n0:
        return SUM_SEQUENTIAL(A)
    else:
        return SUM_TREE(A)
~~~

Choose \(n_0\) by benchmarking representative input sizes. The threshold depends on CPU, runtime, data type, cache size, and implementation.

## 14. Example: prefix scan and synchronization counts

Prefix scan clearly illustrates the difference between span, work, and overhead.

### 14.1. Recursive doubling

One approach updates elements across multiple stages. In stage \(k\), element \(i\) may add with the element \(2^k\) positions away if that position exists.

The number of stages is \(\Theta(\log n)\), yet each stage can update \(\Theta(n)\) elements:

\[
W=\Theta(n\log n),\qquad S=\Theta(\log n).
\]

Besides increased work, each stage usually requires a barrier to ensure data from the previous stage is ready.

### 14.2. Work-efficient scan

Blelloch scan uses two phases:

1. Up-sweep: compute segment sums up a tree.
2. Down-sweep: distribute prefix sums down to branches.

Typical bounds:

\[
W=\Theta(n),\qquad S=\Theta(\log n).
\]

This method keeps work linear yet still requires multiple dependency and synchronization levels.

### 14.3. Hardware-dependent runtime

On a system with high barrier cost, synchronization level count can dominate. On GPUs, operations within a warp can coordinate very efficiently, whereas cross-block synchronization or global memory access carries different costs.

Thus, algorithms with the same \(W,S\) can have different runtimes depending on how tasks map to hardware.

## 15. Extended runtime model

A useful way of thinking breaks real time into components:

\[
T_{\text{real}}
\approx
T_{\text{compute}}
+
T_{\text{schedule}}
+
T_{\text{sync}}
+
T_{\text{comm}}
+
T_{\text{memory}}
+
T_{\text{I/O}}.
\]

This is conceptual accounting, not an exact equality on every system. Components can overlap: the CPU can compute while DMA transfers data, or some I/O can run concurrently with other tasks.

Another model may take the largest bottleneck instead of summing all components, depending on overlap and architecture. What matters is knowing which costs the model includes and which it omits.

### 15.1. Compute

Time executing useful operations. It depends on work, processor count, processing speed, and vectorization.

### 15.2. Schedule

Time creating tasks, enqueuing tasks, dequeuing tasks, dispatching, and context switching.

### 15.3. Sync

Time waiting at barriers, locks, atomic contention, and convergence points.

### 15.4. Communication

Time transferring data across threads, sockets, machines, or devices.

### 15.5. Memory

Time from cache misses, RAM accesses, bandwidth, NUMA, and cache-line contention.

### 15.6. I/O

Time reading/writing files, networks, or storage devices.

Reducing computational span may improve only \(T_{\text{compute}}\), while another component continues dominating runtime.

## 16. How to compare two parallel designs

When a new design reduces depth, compare across the same set of criteria.

| Criterion | Design A | Design B |
|---|---|---|
| Work \(W\) | Total work | Did it increase or decrease? |
| Span \(S\) | Critical path | Is it genuinely shorter? |
| Task count | Number of tasks | Are there too many small tasks? |
| Synchronization | Wait points | Were barriers/locks added? |
| Communication | Bytes and message count | Is more data transferred? |
| Memory | Capacity and locality | Were extra buffers/cache misses added? |
| I/O | Read/write passes | Were extra scans added? |
| Correctness | Output semantics | Are there races or ordering changes? |
| Runtime | Measured time | Did it improve on target workloads? |

### 16.1. Check the model first

Compute:

\[
L_A(P)=\max(W_A/P,S_A),
\]

\[
L_B(P)=\max(W_B/P,S_B).
\]

These are ideal lower bounds, not complete predictions. If B's lower bound is already larger than A's on configuration P, B is unlikely to be significantly better in the same model.

If B's bound is smaller, that is only a potential signal; overhead and benchmarks must still be checked.

### 16.2. Compare across multiple P

An algorithm may be good at small P yet poor at large P, or vice versa. Measure at configurations:

- One worker.
- Workers equal to physical core count.
- Workers equal to hardware thread count.
- Several lower and higher configurations to observe saturation points.

Do not infer the optimal configuration from \(W/S\) alone.

### 16.3. Compare across multiple input sizes

Fixed overhead typically forms a large share at small inputs. At large inputs, work and bandwidth can dominate.

Measure across multiple sizes to locate the break-even point between sequential and parallel algorithms.

## 17. Reliable benchmarking workflow

Empirical measurement is necessary to confirm a theoretical improvement.

1. Confirm both versions return correct results with identical semantics.
2. Use the same input data and same environmental conditions.
3. Separate initialization time from processing time if the measurement goal excludes initialization.
4. Run warm-ups to reduce effects of JIT, cold caches, or initial allocations.
5. Repeat measurements multiple times.
6. Report median and dispersion, not just the single best run.
7. Measure multiple input sizes.
8. Measure multiple worker counts.
9. Monitor CPU utilization, cache misses, memory bandwidth, context switches, and I/O if tools allow.
10. Use profilers or traces to see whether time lies in compute, schedule, sync, memory, or I/O.
11. Document hardware, OS, runtime, compiler, and optimization flags.
12. Compute speedup and efficiency against an appropriate baseline.

### 17.1. Measured speedup

If \(T_1\) is sequential baseline time and \(T_P\) is parallel time:

\[
\operatorname{Speedup}(P)=\frac{T_1}{T_P}.
\]

Efficiency:

\[
\operatorname{Efficiency}(P)=\frac{T_1}{PT_P}.
\]

If the parallel algorithm has more work than the baseline, speedup can still be measured yet work overhead must be noted. High speedup at one size does not prove the algorithm is better across all workloads.

### 17.2. Strong scaling and weak scaling

- **Strong scaling:** hold total problem size fixed, increase processor count.
- **Weak scaling:** scale problem size proportionally with processor count, holding work per processor nearly fixed.

The two measurements answer two different questions. A design may strong-scale poorly yet weak-scale well, or vice versa.

### 17.3. Avoiding flawed benchmarks

- Do not measure while the machine has uncontrolled heavy load.
- Do not test only tiny cache-resident data.
- Do not test only one easy-to-balance data pattern.
- Do not omit initialization if the real application pays that cost.
- Do not include compilation time in runtime if users do not pay it every run.
- Do not discard slow runs without clear justification.
- Do not change worker configurations between two algorithms without recording it.

## 18. How to decide whether to reduce depth

A practical workflow:

1. Identify the current critical path and why tasks depend on one another.
2. Propose a transformation that reduces span.
3. Compute work before and after the transformation.
4. Check whether the transformation adds tasks, buffers, communication, or barriers.
5. Estimate effects on locality and bandwidth.
6. Verify correctness, especially for non-associative operations or shared state.
7. Compute work/span bounds for the target worker count.
8. Implement a prototype that can be measured separately.
9. Benchmark across multiple sizes and worker counts.
10. Profile to identify the dominant component.
11. Keep the transformation if it improves runtime or a defined system objective without violating other requirements.

### 18.1. When is reducing span usually beneficial?

- Work does not increase significantly.
- Enough independent tasks exist to fill workers.
- Tasks are large enough to amortize scheduling overhead.
- Data has good locality.
- Synchronization counts do not increase excessively.
- Communication does not dominate.
- The critical path is the true bottleneck on the target configuration.

### 18.2. When may reducing span fail to help?

- Work increases sharply.
- Runtime is bound by memory bandwidth or I/O.
- Tasks are too small.
- Synchronization becomes the bottleneck.
- Data is unevenly distributed.
- Another sequential portion still dominates.
- Input is too small to offset overhead.
- Hardware lacks sufficient parallel execution resources.

## 19. Common misconceptions

- **Assuming smaller span guarantees smaller runtime.** Runtime also depends on work, overhead, and resources.
- **Comparing only \(S\).** Compare \(W\), \(S\), communication, and memory together.
- **Treating Brent's bound as measured real time.** The bound relies on a scheduling model and specific cost assumptions.
- **Spawning as many tasks as possible to boost parallelism.** Tiny tasks can make overhead exceed computation.
- **Reducing levels while adding many barriers.** Synchronization count and per-barrier cost can dominate.
- **Ignoring work overhead.** An algorithm with low span yet extra \(n\log n\) operations can lose to a work-efficient algorithm.
- **Assuming workers receive equal work.** Uneven data can cause a tail effect.
- **Ignoring cache and NUMA.** Independent tasks can still contend for memory or access remote data.
- **Ignoring I/O.** Extra read/write passes can erase span-reduction gains.
- **Confusing core count with optimal worker count.** Memory-bound or I/O-bound workloads may need fewer workers.
- **Failing to check correctness when reordering operations.** Floating-point reductions can produce different results.
- **Benchmarking only one size.** Break-even points shift with input size.
- **Reporting only the best time.** Repeat runs and report dispersion.
- **Comparing two algorithms with different semantics.** Runtime comparison is meaningful only when both solve the same problem.

## 20. Self-check exercises

1. What quantity does span \(S\) represent in a DAG?
2. Why does reducing span not automatically guarantee reducing \(T_P\)?
3. State the two basic lower bounds of time on \(P\) processors.
4. If an algorithm reduces span yet work quadruples, which term can push runtime up?
5. What does work-efficient mean?
6. What are the typical work and span of recursive doubling scan?
7. Why is a work-efficient scan usually preferred over a scan with work \(\Theta(n\log n)\) when both have span \(\Theta(\log n)\)?
8. What is grain size?
9. Why can overly small tasks make a program slow?
10. How can barriers affect execution span?
11. Write a simple model for the transfer time of an \(m\)-byte message.
12. What is false sharing?
13. How can NUMA alter runtime even when the DAG is unchanged?
14. Why can an algorithm with many independent tasks still be limited by memory bandwidth?
15. When does the tail effect occur?
16. How does Amdahl's law limit speedup when the sequential fraction is \(f\)?
17. Why can parallel reduction give a floating-point result different from sequential summation?
18. Distinguish strong scaling and weak scaling.
19. State at least five items that should be recorded in a parallel benchmark.
20. Describe how to evaluate a change that lowers span from \(S\) to \(S'\) while increasing work from \(W\) to \(W'\).

**Suggested answers**

1. The total cost along the longest dependency path of the DAG.
2. Because work, scheduling, synchronization, communication, memory, I/O, and load balance also affect runtime.
3. \(T_P\ge W/P\) and \(T_P\ge S\).
4. The \(W/P\) term can increase, especially when P is small or moderate.
5. The parallel algorithm's work has the same asymptotic order as the standard sequential algorithm.
6. Typically \(W=\Theta(n\log n)\), \(S=\Theta(\log n)\).
7. Because a work-efficient scan keeps total work linear while still achieving logarithmic span.
8. The amount of work bundled into one task.
9. Task creation, distribution, and synchronization costs can exceed useful work.
10. Barriers force next-stage tasks to wait for all prior tasks to finish; many barriers can add waiting time.
11. \(T_{\text{comm}}(m)=\alpha+\beta m\).
12. Two threads writing different variables on the same cache line, causing cache-line ownership transfers.
13. Accessing memory from a remote socket can be slower and increase data access time.
14. Multiple workers reading/writing concurrently can saturate memory bandwidth.
15. When a few straggling tasks leave other workers idle while waiting for the last work items.
16. \(\operatorname{Speedup}(P)\le1/(f+(1-f)/P)\), with infinite-worker limit \(1/f\).
17. Because floating-point addition is not strictly associative; a reduction tree changes addition order and alters rounding.
18. Strong scaling keeps the problem fixed as P grows; weak scaling grows problem size with P to keep work per worker nearly fixed.
19. Hardware, runtime/compiler, data size, worker count, warm-up, repetition count, median/dispersion, initialization time, and environment conditions.
20. Compare \(\max(W/P,S)\) bounds, assess work overhead and task/sync/communication/memory/I/O overheads, verify correctness, then benchmark across multiple P and sizes.

## 21. Key takeaways

Shorter depth reduces the longest dependency path in the DAG model, yet actual runtime is not decided by span alone. A transformation can increase work, task count, synchronization, communication, memory accesses, or I/O; load imbalance and sequential portions can also keep runtime high.

Evaluate both \(W\) and \(S\), then incorporate scheduler and hardware overheads into the model. Reduction and scan show that span can be lowered while keeping work linear, yet synchronization levels and locality still affect results. Finally, controlled benchmarking across multiple sizes and worker counts confirms improvements. **Reducing depth creates parallelism potential; only measuring runtime confirms practical benefit.**
