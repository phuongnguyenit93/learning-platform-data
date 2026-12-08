# Costs of Data Transfer, Synchronization, and Result Aggregation

## 1. Why Don't Parallel Programs Automatically Run Faster?

Splitting a job across multiple cores or multiple machines can shorten computation time. However, those parts typically need to exchange data, wait for one another, and combine results. If coordination costs are high, a multi-processor program can still run slower than its sequential counterpart.

A parallel program typically pays three categories of cost:

- **Communication (data transfer):** moving data between CPU cores, memory regions, sockets, or machines.
- **Synchronization:** coordinating execution order, protecting shared state, and waiting for related work.
- **Result aggregation:** combining local results into a final output or distributing results to consumers.

These costs arise in both shared-memory multicore systems and distributed-memory clusters. On a multicore machine, data may have to move across caches and NUMA sockets; on a cluster, data may cross a network at far higher latency.

Good parallel design therefore goes beyond maximizing thread counts. It minimizes data movement, limits global synchronization points, balances work, and matches aggregation strategies to the output structure.

In **Computer Science System Foundations**, this topic connects multicore architecture, cache coherence, NUMA memory, threads, networking, distributed systems, and performance analysis.

## 2. Parallel Execution Time Model

An approximate model for analyzing runtime across \(p\) processors is:

\[
T_p \approx T_{\text{compute}} + T_{\text{comm}} +
T_{\text{sync}} + T_{\text{imbalance}} + T_{\text{serial}}
\]

Where:

- \(T_{\text{compute}}\): time spent performing computation divided across processors.
- \(T_{\text{comm}}\): time spent transferring data and exchanging messages.
- \(T_{\text{sync}}\): time spent waiting on barriers, locks, atomics, or coordination points.
- \(T_{\text{imbalance}}\): time wasted when some processors finish early and wait on the slowest part.
- \(T_{\text{serial}}\): work that cannot be or has not been parallelized.

This is a mental model. In practice, some computation and data transfer can overlap, caches can hide some latency, and contention causes components to interact. Therefore, terms cannot always be summed independently with exact precision.

The goal of analysis is finding which cost dominates runtime. Adding cores helps only if computation can be subdivided further without coordination overhead outgrowing the gains.

## 3. Data Transfer Latency and Bandwidth

Two key quantities in data transfer are:

- **Latency:** time required for a transfer to begin yielding results or for a message to reach its destination.
- **Bandwidth:** volume of data that can be transmitted per unit time.

A simple model for sending a message of size \(n\) bytes:

\[
T_{\text{message}} \approx \alpha + \beta n
\]

Where:

- \(\alpha\) is the fixed latency cost per transfer.
- \(\beta\) is the transfer time per byte, roughly the inverse of effective bandwidth.
- \(n\) is the number of bytes transmitted.

This is commonly called the latency-bandwidth or alpha-beta model. It omits full costs of packing, buffer copies, network contention, routing, queuing, and protocol handling.

For example, sending 8 bytes and sending 8 MiB both pay a latency term. For tiny messages, \(\alpha\) dominates runtime. For large messages, the \(\beta n\) term usually dominates.

Design implications:

- Many small messages can cost far more than a few large messages even for the same total byte count.
- Batching data reduces how often latency is paid.
- Excessive batching increases buffer memory, batch-assembly wait time, and end-to-end latency.
- Unnecessary data transfers still burn bandwidth and CPU time at both ends.

## 4. Data Transfer in Shared Memory

On a multicore machine, threads generally share an address space. Transfers can occur through shared memory, yet data is not accessed by every core at equal cost.

When one core writes to a cache line held by another core, the cache coherence protocol must coordinate copy states. Cache-line ownership may migrate between cores. If multiple cores repeatedly write to the same location, coherence overhead can exceed the actual arithmetic.

Common cost sources:

- Cache misses and DRAM accesses.
- Cache lines bouncing between cores.
- False sharing when independent variables share a cache line.
- Contention on a shared counter or structure.
- Remote memory accesses in NUMA systems.

For instance, eight threads incrementing a single global atomic counter contend on the same cache line. Each increment is tiny, yet bouncing cache-line ownership becomes a bottleneck.

A usually better approach is having each thread update a local counter and merging counters at the end. This reduces writes to a shared location.

## 5. Data Transfer in Distributed Memory

In a cluster, each process typically has private memory. One process cannot directly read variables in another process's memory; data must be sent via communication mechanisms such as MPI or networking.

Sending a message typically requires:

1. Preparing data in a send buffer.
2. Packing or describing data for the transport interface.
3. Passing data to the runtime or network stack.
4. Transmitting across the network link.
5. Receiving the message and placing data into the target buffer.
6. Checking completion status and resuming computation.

Beyond latency and bandwidth, CPU time goes into serialization, copies, protocol processing, memory allocation, and message handling. When data resides on another machine, these costs are far higher than local cache accesses.

MPI provides point-to-point operations like send/receive and collectives like broadcast, reduce, and gather. These APIs express communication cleanly, yet the application must still choose appropriate timing, data volume, and exchange patterns.

## 6. Granularity: Work Unit Size

**Granularity** describes the size of a unit of work assigned to a thread or process.

- **Fine-grained:** many small work units, each finishing quickly.
- **Coarse-grained:** fewer large work units, each running longer.

Overly small units make task creation, scheduling, messaging, and synchronization outweigh computation. Overly large units cause load imbalance when some workers receive heavier workloads or work cannot be subdivided further.

A pragmatic rule is that each unit of work should contain enough computation to offset coordination overhead, while remaining small enough to distribute and balance load.

For example, when processing an array of millions of elements, splitting into chunks of several thousand elements incurs much lower scheduling cost than creating one task per element. Optimal chunk size depends on work per element, memory latency, and worker count.

## 7. Data Transfer Cost and Partitioning Rules

Data can be partitioned in several ways:

- **Block partitioning:** each worker gets a contiguous segment.
- **Cyclic partitioning:** elements are distributed round-robin across workers.
- **Block-cyclic:** split into blocks, then distribute blocks round-robin.
- **Domain decomposition:** split a data domain into spatial or grid regions.
- **Task decomposition:** split by independent jobs or steps rather than data slices.

Block partitioning usually leverages locality well when data is contiguous in memory and work is fairly uniform. Cyclic or block-cyclic balances better when processing cost varies with element position, at the expense of less sequential memory access.

In grid simulations, each worker owns a cell region and must exchange **halo/ghost cells** along boundaries with neighboring regions. Boundary size relative to interior compute volume determines the communication ratio.

## 8. Computation-to-Communication Ratio

A useful metric is the **communication-to-computation ratio**, or bytes moved per unit of computation. Terminology and measurement conventions vary by domain, yet the core question remains: how much data must move per unit of work?

In a 3D grid problem, dividing a domain into large blocks causes interior data to grow with volume while halo exchange grows with surface area. Larger blocks yield smaller surface-to-volume ratios, lowering relative exchange cost.

For example, a cubic subdomain of side \(L\) has volume proportional to \(L^3\) and boundary area proportional to \(L^2\). As L grows, the boundary-to-volume ratio drops roughly as \(1/L\).

This explains why slicing a problem into too many tiny subdomains inflates halo exchange volume relative to interior computation.

## 9. What Is Synchronization?

**Synchronization** is coordinating threads or processes to ensure proper execution order, access rights, and timing.

Reasons synchronization is needed:

- Prevent multiple threads from overwriting each other's data.
- Preserve invariants of shared structures.
- Ensure data is published before another thread reads it.
- Wait for all parts to finish before the next step.
- Coordinate producers and consumers.
- Enforce stage ordering in an algorithm.

Synchronization can be logically right yet still expensive. Every synchronization point can stall threads, execute atomic operations, change cache states, or wake sleeping workers.

Avoid sprinkling barriers everywhere "just to be safe." Identify which data dependencies genuinely require enforcement and use the lightest primitive that meets the requirement.

## 10. Barriers and the Cost of Waiting for the Slowest Part

A **barrier** is a point that every member of a group must reach before any member may proceed.

~~~mermaid
sequenceDiagram
    participant T1 as Worker 1
    participant T2 as Worker 2
    participant T3 as Worker 3
    T1->>T1: Finish local work
    T1->>T1: Wait at barrier
    T2->>T2: Finish local work
    T2->>T2: Wait at barrier
    T3->>T3: Finish slowest work
    T3-->>T1: Release barrier
    T3-->>T2: Release barrier
    T3->>T3: Continue to next phase
~~~

Barrier wait time depends on the last worker to arrive. If one worker takes 10 ms and another takes 30 ms, the group cannot enter the next phase until the slow worker finishes.

Barriers also carry implementation overhead: updating counters, atomics, cache coherence, waking threads, or exchanging cluster messages. With frequent global barriers, overhead grows significantly as worker count scales.

If parts do not need to wait on each other, remove barriers or synchronize smaller subgroups. Only remove barriers when no data dependency exists between phases.

## 11. Mutexes, Atomics, and Critical Sections

A **critical section** is a code segment accessing shared state that must be protected.

- **Mutex/lock:** grants exclusive access to one thread at a time.
- **Atomic operation:** updates an object atomically under a specified memory order.
- **Critical directive/region:** a language or runtime construct protecting a block, typically implemented using locks or equivalent primitives.

OpenMP example:

~~~cpp
long long total = 0;

#pragma omp parallel
{
    long long local = compute_local_sum();

    #pragma omp critical
    {
        total += local;
    }
}
~~~

Each thread computes a local sum and enters the critical region to add to total. This is correct when protected by the runtime, though threads still take turns updating one shared variable.

An alternative is reduction, letting the runtime manage private copies and merge them appropriately:

~~~cpp
long long total = 0;

#pragma omp parallel for reduction(+:total)
for (long long i = 0; i < count; ++i) {
    total += values[i];
}
~~~

Reduction avoids having every thread repeatedly write to the same variable inside the loop. However, implementation and association order depend on compiler/runtime; for floating-point numbers, results may differ from sequential addition as summation order changes.

## 12. Race Conditions and the Cost of Synchronization Fixes

If two threads update an ordinary variable without synchronization, a data race can occur. In C++, a data race on a non-atomic object causes undefined behavior.

Example:

~~~cpp
int counter = 0;

#pragma omp parallel for
for (int i = 0; i < 100000; ++i) {
    counter++;
}
~~~

Multiple threads perform read-modify-write on counter, so results are not guaranteed. It can be fixed via atomics or reduction:

~~~cpp
int counter = 0;

#pragma omp parallel for reduction(+:counter)
for (int i = 0; i < 100000; ++i) {
    counter++;
}
~~~

Synchronization preserves correctness, though putting atomics on every iteration can hurt speed due to contention. Reduction is usually better when aggregating independent values.

## 13. Result Aggregation (Reduction)

**Reduction** combines multiple local values into one shared result using an operator such as sum, min, max, product, logical AND/OR, or an application-defined associative combiner.

Summation example:

\[
S = \sum_{i=0}^{N-1} x_i
\]

Split the array into p segments:

\[
S_j = \sum_{i \in P_j} x_i
\]

Then:

\[
S = \sum_{j=0}^{p-1} S_j
\]

Instead of updating a global variable per element, each worker computes its private S_j. Finally, those small results are combined.

~~~mermaid
flowchart TD
    D["Input data"]
    P1["Worker 1: compute S1"]
    P2["Worker 2: compute S2"]
    P3["Worker 3: compute S3"]
    P4["Worker 4: compute S4"]
    R["Reduction: S = S1 + S2 + S3 + S4"]
    O["Final result"]
    D --> P1
    D --> P2
    D --> P3
    D --> P4
    P1 --> R
    P2 --> R
    P3 --> R
    P4 --> R
    R --> O
~~~

Reduction is especially effective when each worker produces a tiny result compared to input volume. For example, counting matching elements needs only one local integer per worker, followed by summing those integers.

## 14. Conditions for Correct Reduction

The combining operator should be **associative**:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Associativity allows regrouping partial results while preserving the algebraic result.

If execution order can vary, **commutativity** is also helpful:

\[
a \oplus b = b \oplus a
\]

Non-overflowing integer sum, min, and max are straightforward examples. However, fixed-width integer addition can overflow; if overflow is undefined or disallowed by the language, that cannot be ignored.

Floating-point addition is not strictly associative due to rounding:

\[
(a+b)+c \ne a+(b+c)
\]

Consequently, parallel floating-point reductions can differ from sequential results or vary across runs if association order changes. If reproducible outputs are required, use deterministic reduction algorithms or suitable numerical methods while understanding accuracy and cost trade-offs.

## 15. Gather, Reduce, and Allreduce

In distributed environments, collective operations help processes coordinate:

| Operation | Result |
|---|---|
| Broadcast | One process sends the same data to all processes |
| Scatter | One process distributes distinct data slices to processes |
| Gather | Collects data from multiple processes onto one root process |
| Allgather | Every process receives the concatenated data from all processes |
| Reduce | Combines values across processes and returns the result to one root process |
| Allreduce | Combines values and distributes the result to every process |
| Alltoall | Each process exchanges a distinct data slice with every other process |

Reduce fits when only one process needs the final output. Allreduce fits when every process needs the same result, such as aggregating gradients at every step of distributed training.

Allgather can produce huge outputs because every process receives data from all others. Alltoall generates heavy communication and stresses networks as process counts or data sizes grow.

Choose collectives based on where results are needed. If only rank 0 needs the result, avoid running Allreduce and discarding results on all other ranks.

## 16. MPI_Reduce Example

The example below assumes each process has computed local_sum from its own partition. MPI_Reduce sums the values and delivers the total to rank 0:

~~~c
#include <mpi.h>
#include <stdio.h>

int main(int argc, char **argv) {
    MPI_Init(&argc, &argv);

    int rank;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);

    double local_sum = compute_local_sum();
    double global_sum = 0.0;

    MPI_Reduce(
        &local_sum,
        &global_sum,
        1,
        MPI_DOUBLE,
        MPI_SUM,
        0,
        MPI_COMM_WORLD
    );

    if (rank == 0) {
        printf("sum = %.12f\n", global_sum);
    }

    MPI_Finalize();
    return 0;
}
~~~

This snippet illustrates the reduction step; compute_local_sum must be supplied by the program and compute over the process's owned data.

MPI_Reduce is collective: every process in the communicator must participate in matching calls in the same collective order. If one process skips or calls a different collective out of order, the program can deadlock or exhibit invalid behavior.

There is no need to add a barrier after MPI_Reduce just to ensure rank 0 has the result: by collective semantics, once the call returns, the root's receive buffer holds the result. If another synchronization constraint applies to the next phase, specify that requirement explicitly.

## 17. Cost of Tree and Ring Reductions

A common aggregation pattern is **tree reduction**. Workers combine results across levels:

~~~text
Level 1:   (R0 + R1)       (R2 + R3)
                \           /
Level 2:         (R0 + R1 + R2 + R3)
~~~

With p processes, a balanced binary tree has roughly \(\log_2 p\) levels. A simple latency model for small messages approximates:

\[
T_{\text{tree}} \approx \alpha \log_2 p
\]

If each step transfers n bytes, the model adds a bandwidth term. Exact details depend on the collective algorithm and network topology.

For large messages, ring allreduce can utilize bandwidth effectively. In a simplified model with p processes and n bytes per process, time is commonly approximated as:

\[
T_{\text{ring}} \approx 2(p-1)\alpha +
2\frac{p-1}{p}n\beta
\]

This is an idealized model for ring reduce-scatter plus allgather, not an exact prediction for every MPI implementation. Network topology, node count, NIC count, message size, and contention all affect real results.

No single collective algorithm is optimal across all message sizes and topologies. MPI libraries choose algorithms based on process count, data size, and configuration.

## 18. Result Aggregation Is Not Always Addition

Many problems combine complex data structures:

- Histograms: sum corresponding bins.
- Top-k: merge candidate lists and select the best k items.
- Search: return the first match or matches meeting criteria.
- Graph processing: merge frontiers or update vertex states.
- Machine learning: sum or average gradients.
- Simulations: stitch grid regions and reconcile boundary values.

Aggregation must fit the data structure. If every worker creates a full copy of a large result and sends it to a single process, network and memory costs explode.

Useful strategies:

- Have each worker send only the needed portion of results.
- Aggregate locally within a node before sending upstream.
- Use hierarchical trees or topology-aware reductions.
- Use streaming aggregation when data arrives continuously.
- Use compact sketches or summaries when approximations are acceptable.
- Store results in distributed fashion if no single global copy is needed.

## 19. Local Aggregation: Merge Early or Late?

Suppose 100 workers count word frequencies. Two options exist:

1. On every word seen, send a small message to a central server.
2. Each worker counts locally in memory, then sends one count map after finishing a batch.

The second approach cuts messages from millions down to roughly one per worker or batch. The server only sums counts.

However, local aggregation introduces trade-offs:

- Requires memory to hold local state.
- Global totals update less frequently.
- If a worker fails before flushing, unmerged results can be lost.
- If near-real-time visibility is required, large batches delay updates.

Choose merge frequency according to freshness requirements, reliability, and transfer cost. Not every system should wait until the end; some need checkpoints or periodic summaries.

## 20. Load Balancing and Wait Time

Suppose four workers receive 100, 100, 100, and 400 units of work respectively. The first three finish early yet must wait for the fourth at a barrier or before final aggregation can complete.

Runtime is governed by the longest task:

\[
T_{\text{phase}} \approx \max(T_1,T_2,\ldots,T_p) + T_{\text{coordination}}
\]

Distribution strategies:

- **Static scheduling:** partition upfront; low scheduling overhead and predictable locality.
- **Dynamic scheduling:** workers fetch new chunks upon completion; balances uneven work well at higher coordination cost.
- **Guided scheduling:** chunk size shrinks over time; balances overhead against adaptability.
- **Work stealing:** idle workers take tasks from other workers' queues; useful for task graphs or irregular recursion.

Smaller chunks improve balance at the cost of more allocations and task fetches. Larger chunks cut overhead but risk leaving one worker stuck with heavy work.

## 21. Phased Synchronization and Pipelining

Some algorithms proceed in phases: compute, exchange boundaries, update state, and repeat. Global barriers between phases are easy to reason about yet stall everyone on the slowest worker.

An alternative is pipelining: once one slice of data is ready, the downstream worker begins processing without waiting for the entire batch.

~~~mermaid
gantt
    title Three-stage pipeline
    dateFormat X
    axisFormat %s
    section Batch 1
    Read data         :a1, 0, 2
    Compute           :a2, 2, 5
    Write output      :a3, 5, 7
    section Batch 2
    Read data         :b1, 2, 4
    Compute           :b2, 5, 8
    Write output      :b3, 8, 10
    section Batch 3
    Read data         :c1, 4, 6
    Compute           :c2, 8, 11
    Write output      :c3, 11, 13
~~~

Pipelining raises throughput when stages use distinct resources and can overlap. However, it requires inter-stage buffers, backpressure, and error handling. If one stage runs much slower, queues pile up ahead of it.

## 22. Reducing Data Transfer Costs

Commonly effective techniques:

- **Data locality:** process data on the node or NUMA domain holding it.
- **Batching:** combine many items into one transfer to amortize fixed latency.
- **Compression:** shrink bytes transferred when compression/decompression CPU cost is below network savings.
- **Data partitioning:** place data near compute and cut cross-region exchanges.
- **Replication:** keep read replicas near workers when synchronization cost is acceptable.
- **Zero-copy or buffer reuse:** cut copies when APIs and buffer lifetimes permit.
- **Fusion:** fuse processing steps to avoid writing and re-reading intermediate data.
- **Local reduction:** combine data locally before sending over the network.

Each technique has preconditions. Compression adds CPU load; replication adds update and consistency cost; zero-copy complicates buffer ownership; batching increases latency for the first item in a batch.

## 23. NUMA and Data Placement

Multi-socket servers often use **Non-Uniform Memory Access (NUMA)** architecture. Each socket has its own memory controller and nearby RAM. A core accessing local RAM generally gets lower latency and higher bandwidth than accessing RAM attached to another socket.

If a thread runs on socket 0 while its data was allocated and initialized on socket 1, it incurs remote memory accesses. Multiple threads reading or writing remote memory can saturate inter-socket links.

Guiding principles:

- Keep workers near the data regions they process.
- Apply proper first-touch: initialize memory pages on the node expected to use them.
- Consider pinning/affinity when workloads are steady.
- Avoid migrating tasks and data repeatedly across NUMA nodes.
- Measure local/remote memory traffic before optimizing.

NUMA locality matters especially for memory-bandwidth-heavy workloads such as large array processing, data analytics, and scientific simulations.

## 24. False Sharing and Shared Data

False sharing occurs when threads update logically independent variables residing on the same cache line. Coherence protocols track ownership at cache-line granularity, so writes still cause invalidations and line transfers.

For example, if each worker increments its own counter stored adjacently in an array, multiple counters may occupy the same cache line.

Mitigations:

- Pad or align frequently written data to separate lines.
- Group state per worker.
- Merge results after a phase instead of continually updating a shared region.
- Avoid placing control flags next to unrelated hot data.

Padding increases memory footprint and can waste cache capacity. Apply it only after measuring false sharing via profilers or hardware counters.

## 25. Amdahl, Overhead, and Speedup Limits

Amdahl's law describes speedup limits when part of a program remains sequential. If s is the sequential fraction and p is processor count:

\[
S(p) = \frac{1}{s + \frac{1-s}{p}}
\]

As p grows very large, maximum speedup approaches \(1/s\). In real programs, data transfer, synchronization, and load imbalance add overhead:

\[
T_p = T_{\text{ideal}}(p) + T_{\text{overhead}}(p)
\]

Real speedup can thus fall well below the basic Amdahl curve. Adding workers can increase contention, message counts, reduction cost, and barrier time.

Gustafson offers another perspective: if problem size grows with processor count, parallel work scales while the sequential portion stays relatively small. Even when scaling problem size, however, data exchange and synchronization must remain under control.

## 26. Design Example: Summing a Large Array

Suppose we need to sum an array of N numbers. A poor design has every worker add each element into a global variable protected by a mutex or atomic.

A better design:

1. Divide the array into p segments.
2. Each worker reads its segment sequentially.
3. Each worker accumulates into a private local_sum.
4. Upon finishing, each worker contributes one value.
5. The runtime reduces them into the final total.

~~~cpp
#include <omp.h>
#include <cstddef>
#include <cstdint>

std::uint64_t parallel_sum(const std::uint64_t* values,
                          std::size_t count) {
    std::uint64_t total = 0;

    #pragma omp parallel for reduction(+:total) schedule(static)
    for (std::size_t i = 0; i < count; ++i) {
        total += values[i];
    }

    return total;
}
~~~

This example assumes the sum fits in uint64_t and the array is not modified concurrently. schedule(static) fits when element costs are uniform and memory is contiguous.

This problem performs very little computation per byte read. It can quickly hit memory-bandwidth limits rather than ALU capacity. Once threads exceed RAM bandwidth, adding more threads yields no further speedup.

## 27. Design Example: Distributed Grid Simulation

In a grid simulation, each node holds a subdomain. On each time step:

1. Compute interior cells that depend only on local data.
2. Send boundary (halo) cells to neighboring nodes.
3. Receive halos from neighboring nodes.
4. Update boundary-adjacent cells.
5. Advance to the next time step.

If every step uses a cluster-wide barrier, every node waits for the slowest node. Nonblocking communication can overlap halo exchange with interior computation:

~~~text
post nonblocking receives for halo
post nonblocking sends for halo

compute interior cells

wait for halo communication to complete

compute boundary cells
advance to next step
~~~

This hides part of the transfer latency. However, actual overlap depends on the MPI implementation, network progress, interior region size, and how the program invokes progress/test/wait. If subdomains are too small, there is not enough interior work to cover the transfer.

## 28. Measuring and Diagnosing Bottlenecks

Never conclude a program is communication-bound merely because it contains many send or barrier calls. Measure:

| Metric | What to Observe |
|---|---|
| Wall-clock time | End-to-end program completion time |
| Speedup / efficiency | Benefit gained as worker count scales |
| Communication volume | Bytes sent/received per worker and per phase |
| Message count | Total messages; many tiny messages inflate latency |
| Time in synchronization | Time waiting on barriers, locks, collectives |
| Load imbalance | Completion time skew across workers |
| Memory bandwidth | RAM bandwidth utilization |
| Cache misses/coherence | Cache misses, invalidations, and contention |
| Queue depth | Number of queued tasks or messages |
| Tail latency | P95/P99 completion times for tasks or requests |

Measure both local and total times. In MPI, be careful when comparing timestamps across nodes because clocks may not be perfectly synchronized. Measure local durations using monotonic clocks and aggregate durations.

Run benchmarks repeatedly with identical inputs, recording hardware specs, thread counts, affinity, compiler, and runtime. Do not cherry-pick only the fastest run.

## 29. Common Design Pitfalls

- **Splitting work too finely:** scheduling and messaging overhead exceed computation.
- **Splitting work too coarsely:** load imbalance stalls the group on a slow worker.
- **Sending element-by-element:** creates many small messages and pays latency repeatedly.
- **Continuously updating a global variable:** causes cache-line or lock contention.
- **Inserting unnecessary barriers:** adds wait time between independent phases.
- **Using Allreduce when only one worker needs the result:** broadcasts unneeded results to all ranks.
- **Aggregating at a single node:** creates network, CPU, and memory bottlenecks.
- **Ignoring operation ordering:** floating-point reductions can differ from sequential runs.
- **Leaving queues unbounded:** fast producers cause unbounded memory growth.
- **Ignoring NUMA and locality:** data travels farther than necessary.
- **Padding before measuring:** increases memory footprint without guaranteed false-sharing relief.
- **Assuming nonblocking communication always overlaps:** runtimes may need explicit progress, and interior work may be too small.

## 30. Workflow for Designing Low-Coordination-Overhead Parallel Algorithms

1. Identify inputs, expected outputs, and dependencies among work items.
2. Estimate computation per byte of data that must move.
3. Partition data and tasks for strong locality.
4. Pick granularity large enough to amortize latency and small enough to balance load.
5. Keep state updates local whenever possible.
6. Synchronize only at genuine data dependencies.
7. Choose reduction, gather, or allreduce based on where results are needed.
8. Design merges with well-defined semantics; account for associativity and numerical error.
9. Use batching, hierarchical aggregation, or pipelining where appropriate.
10. Bound queues and buffers; apply backpressure when producers can outrun consumers.
11. Measure communication volume, synchronization time, imbalance, and memory traffic.
12. Scale worker counts incrementally while checking speedup, efficiency, and tail latency.
13. Compare against an optimized sequential version; parallelization does not pay off if total overhead exceeds saved time.

## 31. Takeaways

- Parallel runtime consists of computation, data transfer, synchronization, load imbalance, and sequential sections.
- The alpha-beta model approximates transfer time as fixed latency plus per-byte cost.
- Shared-memory communication still pays cache coherence, NUMA, and false-sharing costs.
- Too-fine granularity inflates overhead; too-coarse granularity risks load imbalance.
- Barriers force the group to wait for the slowest worker and can become bottlenecks.
- Mutexes, atomics, and critical sections protect state at the risk of contention.
- Reductions let workers compute locally before merging, cutting global updates.
- Reductions require appropriate associative semantics; floating-point addition is not strictly associative.
- Gather, reduce, and allreduce differ in how widely results are distributed.
- Trees and rings are collective strategies trading off latency and bandwidth.
- Local aggregation, batching, locality, and pipelining cut exchange costs.
- NUMA placement and false sharing heavily influence multicore performance.
- Amdahl shows sequential work and overhead cap speedup.
- Measure communication volume, synchronization time, load imbalance, and memory bandwidth before optimizing.
