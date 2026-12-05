# Task creation, synchronization, and communication costs

A parallel algorithm may have many independent tasks yet still run slowly if the cost of managing those tasks exceeds useful computation. Each task may need to be created, enqueued, dequeued, have data transferred, and synchronize with other tasks. When tasks are too small, this cost repeats very many times. When tasks are too large, the number of ready work units may be insufficient to utilize all processors or balance load.

Parallel analysis must therefore examine three cost groups together: task creation and scheduling, synchronization to protect dependency relations, and data transfer between tasks or processors. A transfer can be modeled as a fixed latency plus a cost proportional to data size; synchronization cost depends on the mechanism and number of participating threads; task cost depends on task count and size. These costs increase work, span, or both in the task graph.

This lesson belongs to the **Parallel Analysis** chapter of the course on analyzing correctness, time, and space of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also covers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Model the cost of creating, scheduling, and completing a task.
- Choose suitable task granularity and explain the trade-off between overhead and load balance.
- Analyze the cost of barriers, locks, atomics, and other synchronization mechanisms.
- Use latency and bandwidth models to estimate data transfer cost.
- Identify communication on the critical path and effects of data placement.
- Incorporate overhead into work, span, speedup, and efficiency.
- Design experiments to separately measure computation, scheduling, synchronization, and communication time.

## 1. Ideal time and actual time

In the idealized work-span model, a DAG with total work \(W\) and span \(S\) running on \(P\) processors has bound:

\[
T_P=O\left(\frac WP+S\right)
\]

This model usually assumes ready tasks can be distributed at negligible cost, required data is available, and dependency relations are properly enforced.

In real programs, running time may also include:

- Creating tasks and placing them into queues.
- Fetching tasks, context switching, and completing tasks.
- Synchronizing at barriers, locks, semaphores, or atomics.
- Transferring data across caches, NUMA memory, buses, or networks.
- Waiting on I/O and memory allocation.

One decomposition for planning measurements is:

\[
T_{\mathrm{actual}}
=T_{\mathrm{compute}}
+T_{\mathrm{schedule}}
+T_{\mathrm{sync}}
+T_{\mathrm{communication}}
+T_{\mathrm{other}}
\]

This is a cost classification, not always an exact sum of wall-clock times. The CPU can compute while devices transfer data; some costs can overlap. When measuring, distinguish resource-consuming time from waiting time lying on the critical path.

## 2. Task creation and scheduling cost

A parallel runtime typically performs the following steps for each task:

1. Create a task descriptor and store arguments.
2. Insert the task into a queue or scheduling structure.
3. Select a processor or thread to run the task.
4. Remove the task from the queue.
5. Branch to executing the work function.
6. Record completion status and unlock successor tasks.

Let \(\tau\) be the average management cost per task, covering the parts included in the model. If \(Q\) tasks are created and all tasks incur similar overhead, total management work can be estimated as:

\[
\boxed{W_{\mathrm{schedule}}\approx Q\tau}
\]

If management operations run in parallel, not all of \(Q\tau\) necessarily lies on wall-clock time. However, it still consumes CPU capacity and can cause queue contention. On the critical path, sequential task creation or activation operations also increase span.

### 2.1. Tasks too small

If a task performs only a single addition or a few operations, computation time may be smaller than creation and scheduling cost. Processors then spend most of their time managing work.

For example, a task performs useful work in \(g=1\) microsecond, while creation and scheduling overhead is \(\tau=4\) microseconds. Total time for a single task is 5 microseconds, of which only 1 microsecond is computation.

Overhead time ratio:

\[
\frac{\tau}{g+\tau}
=\frac45=80\%
\]

Creating many such small tasks can make the parallel program slower than the sequential version.

### 2.2. Tasks too large

Bundling lots of work into one task reduces management counts. However, if only a few large tasks remain while many processors are available, some processors will have no work to do.

For example, if a program has 8 independent tasks and 32 processors, at most 8 processors can run tasks at the same time. If one task lasts much longer than others, completion time is also dominated by the longest task.

Task granularity must balance overhead, available parallelism, and load distribution capability.

## 3. Task granularity and overhead ratio

Let:

- \(g\): average useful computation time in one task.
- \(\tau\): overhead of creating, scheduling, and completing a task.

The overhead fraction of a task's total time is:

\[
\boxed{\rho=\frac{\tau}{g+\tau}}
\]

The fraction of time spent on useful work is:

\[
\boxed{\eta=\frac{g}{g+\tau}=1-\rho}
\]

If we want overhead not to exceed a ratio \(\epsilon\), we need:

\[
\frac{\tau}{g+\tau}\leq\epsilon
\]

Hence:

\[
\boxed{g\geq\frac{1-\epsilon}{\epsilon}\tau}
\]

For example, to keep overhead at or below 10%, we need:

\[
g\geq9\tau
\]

This is an initial rule of thumb. In real runtimes, \(\tau\) can vary with thread count, queue load, argument size, and whether a task is created locally or migrated to another thread.

## 4. Batching to amortize management cost

Suppose there are \(N\) small work units, each taking \(c\) computation time. If one task is created per unit, management overhead is approximately:

\[
N\tau
\]

Instead, group \(b\) units into a batch. The number of tasks becomes roughly:

\[
Q=\left\lceil\frac Nb\right\rceil
\]

Management overhead is approximately:

\[
W_{\mathrm{schedule}}
=\left\lceil\frac Nb\right\rceil\tau
\]

Useful time per batch is roughly \(bc\). Overhead per unit of work drops from \(\tau\) to nearly:

\[
\frac{\tau}{b}
\]

Batching is a form of amortization: one creation and scheduling operation serves many units of work.

### 4.1. Trade-offs when increasing batch size

As \(b\) increases:

- Task count and management overhead decrease.
- Each task lasts longer.
- The number of ready tasks may fall below the processor count.
- Time differences across batches can increase load imbalance.
- Early stopping or cancellation of part of the work can waste more computation.

Therefore, do not choose the largest possible batch. There must be enough tasks to give the scheduler options, while each task is large enough that overhead does not dominate.

## 5. Example of choosing granularity for a parallel loop

Suppose \(N=1\,000\,000\) elements must be processed. Each element takes \(c=0.05\) microseconds of computation. Overhead to create and schedule one task is \(\tau=5\) microseconds.

### 5.1. One task per element

Number of tasks:

\[
Q=1\,000\,000
\]

Estimated total management work:

\[
Q\tau=5\,000\,000\text{ microseconds}
\]

Total useful work:

\[
Nc=50\,000\text{ microseconds}
\]

Management overhead is 100 times larger than useful computation.

### 5.2. Each task processes 1,000 elements

Number of tasks:

\[
Q=1\,000
\]

Each task has useful computation time:

\[
g=1\,000\cdot0.05=50\text{ microseconds}
\]

Overhead per task is 5 microseconds, so the overhead ratio is:

\[
\rho=\frac5{50+5}\approx9.1\%
\]

Estimated total management overhead is 5,000 microseconds. Compared to one task per element, management cost drops by about 1,000 times.

With only 4 processors, 1,000 tasks are still plenty for the runtime to distribute and balance load. This example shows batching can dramatically cut overhead while keeping many tasks ready.

## 6. What is synchronization?

Synchronization coordinates data access order and when tasks are allowed to proceed. Synchronization is needed when:

- One task must wait for another task's result.
- Multiple tasks update the same state.
- A group of tasks must finish before the next phase begins.
- The program must ensure written data is visible to other tasks.

Synchronization protects correctness, yet also introduces waiting time. If a synchronization point lies on the critical path, its cost directly increases span.

## 7. Barriers

A barrier is a point that a group of threads must all reach before any thread in the group is allowed to continue.

~~~text
parallel:
    compute_local_result()

barrier()

parallel:
    combine_results()
~~~

Each thread computes a local result. Only after the barrier does the program begin combining results.

### 7.1. Barrier cost

The time of a barrier depends on:

- Number of participating threads.
- How the runtime implements the barrier.
- Variance in completion times across threads.
- Cache-line contention and thread wake-up cost.
- Number of participating processors or NUMA nodes.

If a fast thread arrives at the barrier early, it must wait for the slowest thread. Therefore, waiting time includes not only the barrier operation cost but also load imbalance prior to the barrier.

An illustrative model can be written:

\[
T_{\mathrm{barrier}}
=T_{\mathrm{arrive}}+T_{\mathrm{release}}
\]

Where \(T_{\mathrm{arrive}}\) reflects the wait for remaining threads to arrive, and \(T_{\mathrm{release}}\) is the cost of releasing the group. This is a conceptual breakdown; there is no single constant formula for all implementations.

### 7.2. Repeated barriers

If a loop has \(R\) stages and each stage ends with a barrier, total synchronization cost can approach:

\[
R\cdot T_{\mathrm{barrier}}
\]

if barriers do not overlap and have similar cost. A small barrier repeated millions of times can become a bottleneck.

Cost can be reduced by:

- Increasing the amount of work between two barriers.
- Using independent task groups and synchronizing only when results are needed.
- Replacing global barriers with local synchronization if dependencies permit.
- Using pipelining to overlap independent stages.

## 8. Locks and critical sections

A lock allows one thread at a time to enter a critical section. It is commonly used to protect shared data structures or state.

~~~text
lock(mutex)
    shared_counter = shared_counter + 1
unlock(mutex)
~~~

If many threads continually contend for the same lock, threads must queue. Updates inside the lock become a sequential segment.

### 8.1. Contention cost

Lock cost includes:

- Acquiring and releasing the lock.
- Waiting while the lock is held.
- Thread state switching or spinning.
- Cache synchronization and enforcing memory ordering.

If the critical section takes \(c_s\) time and all threads must pass through the same lock, total protected work cannot run concurrently. Increasing thread count may raise waiting time without increasing throughput.

### 8.2. Reducing contention

Some techniques:

- Shrink the size of the critical section.
- Use a local counter per thread and sum results at the end.
- Partition data structures into multiple shards with separate locks.
- Use lock-free queues or structures when suitable.
- Batch multiple updates into one lock acquisition to amortize overhead.

Any change must preserve required atomicity and data ordering.

## 9. Atomic operations

An atomic is a read-modify-write operation executed as a single unit that cannot be interleaved by competing operations at the same location.

~~~text
atomic_fetch_add(counter, 1)
~~~

Atomics can avoid an explicit lock, yet that does not mean they are free or always scale well. Multiple threads updating the same atomic variable can contend for a single cache line or a serialization point in the memory controller.

### 9.1. A single shared update point

If \(P\) threads increment one counter together, each update must be serialized at that counter's location. Throughput may be capped by the rate of atomic operations on the same address.

### 9.2. Local counters and reduction

Instead of updating one shared counter:

1. Each thread maintains its own counter.
2. Threads only update local state inside the loop.
3. At the end of the stage, counters are summed via reduction.

If there are \(P\) threads and each processes \(n/P\) elements, total shared updates can drop from \(n\) to around \(P\). A tree reduction can have span \(O(\log P)\), provided the combining operation is suitable.

For floating-point numbers, reduction can alter addition order and cause rounding differences relative to the sequential method. Accuracy and reproducibility requirements must be weighed.

## 10. False sharing and cache communication

False sharing happens when two threads update different variables that reside on the same cache line. Logically, the two threads do not write the same variable; at the hardware level, cache coherence must still coordinate cache-line ownership.

For example, two threads' counters sit adjacent in an array. If they occupy the same cache line, updates by both threads can bounce the cache line back and forth between cores.

Consequences:

- Increased coherence traffic.
- Slowed writes despite having no true data dependency.
- Performance degradation as thread count grows.

One way to reduce false sharing is aligning or padding variables so threads' counters lie on separate cache lines. However, padding increases memory usage and must be measured on the target architecture because cache-line sizes vary across systems.

## 11. Latency-and-bandwidth data transfer model

When one task needs to send \(s\) bytes to another task, a simple model is:

\[
\boxed{T_{\mathrm{msg}}=\alpha+\beta s}
\]

Where:

- \(\alpha\) is fixed latency per transfer, including startup, packing, and protocol overhead.
- \(\beta\) is transfer time per byte, approximately the inverse of effective bandwidth.
- \(s\) is message size.

If effective bandwidth is \(R\) bytes/second, one can estimate:

\[
\beta\approx\frac1R
\]

This model is commonly used in communication analysis between processes or compute nodes. For intra-machine communication, \(\alpha\) and \(\beta\) represent corresponding memory-path or runtime costs, not necessarily network costs.

### 11.1. Many small messages versus one large message

Suppose \(S\) bytes total must be transferred:

- Sending one message: \(T_1=\alpha+\beta S\).
- Sending \(q\) equal messages: \(T_q=q\alpha+\beta S\), if sent sequentially ignoring overlap.

The payload has the same total size, yet sending many messages triggers the fixed latency multiple times.

Hence, batching data into one message can reduce overhead. In return, batching can increase buffer memory, delay before sending, and the amount of data transferred if some results are not yet needed.

## 12. Example of calculating data transfer cost

Suppose:

- Fixed latency \(\alpha=10\) microseconds.
- Effective bandwidth \(R=10\) GB/second.
- Total data to transfer \(S=64\) KiB, roughly 65,536 bytes.

Payload transfer time:

\[
\beta S\approx\frac{65\,536}{10^{10}}
=6.55\text{ microseconds}
\]

One message:

\[
T_1\approx10+6.55=16.55\text{ microseconds}
\]

If split into 64 messages of 1 KiB sent sequentially:

\[
T_{64}\approx64\cdot10+6.55
=646.55\text{ microseconds}
\]

In this model, sending one large message saves substantial fixed latency. If the system can transmit multiple messages in parallel, wall-clock time may differ; shared bandwidth and link counts must then be modeled.

## 13. Data transfer in a DAG

An edge \(u\to v\) represents a dependency: task \(v\) needs data produced by \(u\). If both tasks run on the same processor or same memory region, data may be shared at low cost. If they run on two different processors, data may have to be copied or sent across a network.

Let \(s(u,v)\) be the data size on the edge. Under the message model:

\[
c(u,v)=\alpha+\beta s(u,v)
\]

If a path \(\pi\) includes both task times and transfer costs, its length can be modeled as:

\[
L(\pi)=
\sum_{v\in\pi}w(v)
+\sum_{(u,v)\in\pi}c(u,v)
\]

Communication-aware span is the maximum path length with added weights:

\[
S_{\mathrm{comm}}=\max_\pi L(\pi)
\]

This is a simple model when transfer costs along a dependency path add sequentially. If multiple messages can overlap or share a link, a more detailed network model is needed.

## 14. Data transfer cost and task mapping

Mapping decides which processor or node runs a task. The same DAG can incur different communication costs depending on mapping.

For example, if A produces data for B and C:

- Running A, B, C on the same node avoids network transfers yet increases CPU or memory contention.
- Running B and C on two different nodes may require sending A's data twice.
- Copying data once to an intermediate node can reduce remote transfers if many tasks use it.

The goal is not always packing all tasks onto one node. Balance:

- Data transfer cost.
- Work per node.
- Local memory.
- Concurrency potential.
- Network load and contention level.

A mapping that reduces communication yet overloads one node can increase overall time.

## 15. Locality and NUMA

In NUMA (Non-Uniform Memory Access) systems, memory access time depends on memory location relative to the processor. Processors usually access local memory faster than memory belonging to another NUMA node.

If a task runs on node A while data is allocated on node B, each access may traverse an inter-node interconnect. This is data-transfer cost even when the program calls no explicit message-send operation.

Common principles:

- Place data near the processor that frequently uses it.
- Partition data the same way tasks are partitioned.
- Use an appropriate first-touch policy so data is allocated on the node that actually initializes it.
- Limit multiple nodes writing to the same cache line.
- Measure local and remote accesses separately on the target system.

NUMA locality does not eliminate data dependencies. It merely lowers data-movement cost when tasks can be placed near suitable data regions.

## 16. Synchronization and data transfer often go together

A successor task does not only need the predecessor's data; it also needs to know that the data is ready and visible.

For example, in message passing:

1. Task A produces data.
2. A sends a message to B.
3. B receives the message.
4. Only then does B begin computing using the data.

B's wait time includes transfer latency and A's completion time. If A sends the message before data is fully written or B reads before receipt finishes, results can be wrong.

In shared memory, synchronization relations such as mutexes, condition variables, or release/acquire atomics guarantee ordering and data visibility. Merely writing a flag variable without proper synchronization can cause visibility errors or data races.

## 17. Synchronization cost with thread count

Some mechanisms tend to increase overhead as thread count grows:

- Barriers must track the state of more threads.
- Locks may have more threads contending for the same location.
- Atomics on the same cache line can serialize updates.
- Reductions must combine results across groups.

There is no single universal formula for every mechanism. Simple models can be used for estimation:

| Mechanism | Common cost components | Potential bottlenecks |
|---|---|---|
| Barrier | Arrival tracking, group release, waiting for slow threads | Late-arriving threads, cost growing with group size |
| Lock | Acquire/release, waiting, ownership transfer | Sequential critical section |
| Atomic | Atomic operation, coherence | Many updates to the same address |
| Reduction | Level-by-level result combining | Number of levels and result transfer |
| Message passing | Latency, bandwidth, send/receive synchronization | Small messages or overloaded links |

When measuring, separate fixed cost, thread-count-dependent cost, and load-imbalance cost.

## 18. Integrating overhead into work-span

Suppose an algorithm creates \(Q\) tasks, each with average overhead \(\tau\). Estimated management work is:

\[
W_{\mathrm{sched}}\approx Q\tau
\]

If total data-transfer cost is \(W_{\mathrm{comm}}\) and total synchronization cost is included in management operations, effective work can be modeled as:

\[
W'=W+W_{\mathrm{sched}}+W_{\mathrm{comm}}+W_{\mathrm{sync}}
\]

To estimate span, add only overheads lying on the longest dependency path. Let \(H_{\mathrm{crit}}\) be the management, synchronization, and data-transfer overhead along the critical path:

\[
S'=S+H_{\mathrm{crit}}
\]

In the idealized model once these overheads are incorporated as task or edge weights:

\[
T_P\geq\max\left(\frac{W'}P,S'\right)
\]

With an appropriate greedy schedule, the work-span upper bound takes the form:

\[
T_P=O\left(\frac{W'}P+S'\right)
\]

This is an analytical modeling approach. If transfers contend for the same link, overheads may not add independently; bandwidth constraints or a network model must be added.

## 19. Relation to Amdahl's law

Let \(f\) be the unparallelizable sequential time fraction and \(1-f\) be the perfectly divisible fraction. Ideal speedup bound:

\[
S_P\leq
\frac{1}{f+\frac{1-f}{P}}
\]

In real implementations, an extended model can be written:

\[
T_P\approx
T_1\left(f+\frac{1-f}{P}\right)
+T_{\mathrm{overhead}}(P)
\]

Where overhead may include task creation, synchronization, and data transfer. \(T_{\mathrm{overhead}}(P)\) typically depends on processor count, task count, message size, and contention.

If overhead grows faster than the time saved by parallelization, adding processors can make the program slower.

## 20. Example: reduction with a shared counter

Suppose \(P\) threads count elements satisfying a condition in an array \(A\) of \(N\) elements.

### 20.1. One shared atomic counter

~~~text
parallel for i = 0 to N - 1:
    if predicate(A[i]):
        atomic_fetch_add(count, 1)
~~~

The advantage is simple code. The drawback is that updates to the same address can contend and become serialized.

### 20.2. Local counters and reduction

~~~text
parallel for each worker p:
    local[p] = 0
    for i in assigned_range(p):
        if predicate(A[i]):
            local[p] = local[p] + 1

count = parallel_reduce_sum(local)
~~~

Each thread updates a local counter. Afterward, counters are combined via reduction.

With \(P\) threads:

- Total local updates remain proportional to \(N\).
- Values to combine are only \(P\).
- A tree reduction has work \(O(P)\) and span \(O(\log P)\).
- A barrier may be needed between counting and reduction phases.

This approach usually reduces contention on a shared location. However, if the predicate is very cheap and \(N\) is small, thread creation or reduction cost can exceed the savings.

## 21. Example: choosing between many messages and batching

Suppose one node needs to send 10,000 small results, 16 bytes each, to another node.

Total data:

\[
S=10\,000\cdot16=160\,000\text{ bytes}
\]

If sent one result at a time, modeled cost:

\[
T_{\mathrm{many}}
=10\,000\alpha+\beta S
\]

If batching 100 results into one message, message count is 100:

\[
T_{\mathrm{batch}}
=100\alpha+\beta S
\]

Payload transfer stays nearly unchanged, while paying fixed latency drops 100x.

If the application needs each result immediately after computation, waiting to batch 100 results can increase response latency. If results can wait until the end of a batch, batching usually utilizes bandwidth better.

## 22. Measuring overhead empirically

To evaluate a parallel program, record:

- Tasks created and completed.
- Useful computation time per task.
- Task creation, enqueuing, and dequeuing time.
- Counts of barriers, locks, atomics, and wait time.
- Message count, average size, and total bytes transferred.
- Cache hit/miss rate or remote NUMA accesses if tools support it.
- Estimated work, span, speedup, and efficiency.
- Imbalance across threads or nodes.

### 22.1. Measuring individual components

Runtime counters or traces can be used to separate:

1. Work function execution time.
2. Queue and scheduling wait time.
3. Lock or barrier wait time.
4. Message transmission and wait time.
5. Memory allocation and deallocation time.

Do not simply measure wall-clock time and attribute the entire difference from the sequential version to overhead. The sequential version may have different locality, a different algorithm, or less work.

### 22.2. Varying granularity experiment

Hold total work fixed, vary batch size \(b\):

\[
b\in\{1,8,32,128,512,2048,\ldots\}
\]

For each value, measure:

- Task count \(Q\).
- Scheduling overhead.
- Completion time.
- Processor utilization.
- Time skew across tasks.

Plots typically show high overhead in the too-small-task region and load imbalance in the too-large-task region. The sweet spot lies in balancing both factors.

## 23. Workflow for analyzing parallel cost

When evaluating a parallel algorithm, follow this sequence:

1. Determine useful work and span of the DAG.
2. Count tasks and estimate useful time per task.
3. Measure or estimate creation and scheduling overhead \(\tau\).
4. Determine batch size and ready task count relative to \(P\).
5. List barriers, locks, atomics, and reductions.
6. Identify which tasks must wait on synchronization and which wait sits on the critical path.
7. List data-transfer edges and message sizes.
8. Use \(T_{\mathrm{msg}}=\alpha+\beta s\) to estimate communication when appropriate.
9. Inspect cache, false sharing, NUMA, and data placement.
10. Fold overheads into effective work and span.
11. Measure speedup, efficiency, and load imbalance.
12. Experiment with granularity, batching, and task mapping.

A good analysis explains why adding processors helps or fails, rather than merely reporting how many threads were used.

## 24. Common mistakes

- **Creating a task for every tiny operation.** Overhead can exceed useful work.
- **Bundling all work into a few large tasks.** Ready tasks may be too few to utilize processors.
- **Counting only useful work.** Task creation, queuing, and completion also consume resources.
- **Treating a barrier as just a function call.** Early-arriving threads must wait for the slowest thread.
- **Using a lock for very frequent updates.** Contention can serialize the entire update region.
- **Assuming atomics always scale better than locks.** Many updates to the same address still contend for the cache line.
- **Confusing false sharing with data races.** Two threads can write different variables yet still contend for the cache line.
- **Sending many small messages without counting latency.** The \(\alpha\) term is paid many times.
- **Batching too aggressively.** Batching reduces overhead yet can raise response latency and buffer memory.
- **Summing only total bytes transferred.** Message count and fixed latency also matter.
- **Ignoring NUMA and data placement.** Remote accesses can raise memory cost significantly.
- **Assuming overhead always lies off the critical path.** Synchronization or data transfer on dependency edges can directly increase span.
- **Inferring causes from speedup alone.** Scheduling, synchronization, communication, and imbalance must be measured separately.

## 25. Practice exercises

**Exercise 1.** A task has useful time \(g=36\) microseconds and scheduling overhead \(\tau=4\) microseconds. What is the overhead ratio? If we want overhead not to exceed 5% with the same \(\tau\), what minimum useful time is needed?

**Answer hint:**

\[
\rho=\frac4{36+4}=10\%
\]

Condition:

\[
g\geq\frac{1-0.05}{0.05}\cdot4=76
\]

Thus at least 76 microseconds of useful work per task are needed.

**Exercise 2.** There are 20,000 units of work. If each task processes 200 units, how many tasks are needed? If overhead per task is 3 microseconds, what is the estimated total management work?

**Answer hint:**

\[
Q=20\,000/200=100
\]

\[
W_{\mathrm{schedule}}=100\cdot3=300
\]

microseconds of management work.

**Exercise 3.** A message has fixed latency \(\alpha=8\) microseconds and 32 KiB of data transferred at effective bandwidth 8 GB/second. Estimate time under the \(\alpha+\beta s\) model.

**Answer hint:** \(s=32\,768\) bytes, so data transfer time is roughly \(32\,768/(8\cdot10^9)=4.10\) microseconds. Total is about \(8+4.10=12.10\) microseconds.

**Exercise 4.** Why can using a single shared atomic variable to count results in a large loop perform worse than local counters and reduction?

**Answer hint:** A shared atomic causes many threads to contend for the same address and cache line, serializing updates. Local counters allow independent updates; at the end only \(P\) values need combining via reduction. Reduction and synchronization costs must still be included, especially when \(N\) is small.

## Conclusion

Task creation, synchronization, and data-transfer costs can sharply reduce the benefits of parallelization. Tasks that are too small pay scheduling overhead too many times; tasks that are too large reduce ready work and cause load imbalance. Barriers, locks, and atomics enforce ordering or atomicity yet can create waiting points and contention. Data transfer incurs both fixed latency \(\alpha\) and size-dependent cost \(\beta s\), so batching can save many latency payments. When analyzing, incorporate overheads along dependency paths into span, resource-consuming overheads into work, and measure each component separately on the target system.
