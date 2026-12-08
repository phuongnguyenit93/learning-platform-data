# Task Decomposition and Data Decomposition for Parallel Execution

A program can finish work faster when multiple processors participate together. However, adding CPU cores does not automatically make a program faster. First, the designer must identify which parts of the work can run concurrently, divide that work into suitable units, distribute them across processors, and then coordinate them to produce the correct result.

**Decomposition** is the step of breaking a problem into smaller parts that can be processed by different execution units. The two foundational approaches are:

- **Data decomposition:** splitting the data into parts; multiple execution units apply the same processing operation to different parts.
- **Task decomposition:** dividing the work into tasks with different functions or responsibilities; tasks may run independently or depend on one another.

These two approaches are often combined. For example, a video processing system may divide frames into multiple groups (data decomposition), while each group goes through decoding, filtering, and encoding stages (task decomposition). The quality of the decomposition determines the exploitable parallelism, communication cost, load-balancing capability, and synchronization complexity.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish concurrency from parallelism and explain why decomposition is needed before increasing the number of processors.
2. Identify problems suited for data decomposition, task decomposition, or a hybrid model.
3. Describe data dependencies and task graphs, and identify parts of the work that can run concurrently.
4. Choose data partitioning schemes and task sizes suited to workload characteristics.
5. Explain the impact of load balancing, communication, synchronization, and scheduling overhead.
6. Evaluate speedup, efficiency, and scalability, and recognize Amdahl's limits.
7. Read and apply an example of splitting data into chunks for multi-process execution.

## 1. From Sequential Problems to Parallel Problems

### 1.1. Concurrency and Parallelism

**Concurrency** is organizing multiple pieces of work so they make interleaved progress over the same time period. On a single CPU core, the operating system can time-slice between threads; at any given instant, only one thread is actually executing on that core.

**Parallelism** is actually executing multiple parts of the work at the same time, such as across multiple CPU cores or multiple machines. Parallelism requires concurrent execution hardware and work that can be separated into sufficiently independent parts.

~~~text
Single CPU core — concurrency via time-slicing:

Time ─────────────────────────────────────────>
Core 0:  [Task A][Task B][Task A][Task C][Task B]


Multiple CPU cores — parallel execution:

Time ─────────────────────────────────────────>
Core 0:  [──────── Task A ────────────────]
Core 1:  [────── Task B ─────────]
Core 2:  [────────── Task C ─────────────]
~~~

A multithreaded program can run concurrently without running in parallel if only one core is available. Conversely, a program with multiple independent parts distributed across multiple cores can take advantage of parallelism. The two concepts are related, not synonymous.

### 1.2. Why Can't We Divide Arbitrarily?

Consider the computation:

\[
y = (a+b)\times(c+d)
\]

The two additions can be performed concurrently because they do not depend on each other's results. The multiplication can only begin after both additions finish.

~~~mermaid
flowchart TD
    A["Compute a + b"] --> C["Multiply the two results"]
    B["Compute c + d"] --> C
    C --> D["Result y"]
~~~

If the multiplication were scheduled as a task that runs before both results are ready, the program would have to wait or use invalid data. Therefore, decomposition must preserve the **dependency relationships** of the problem.

A good partitioning must answer:

- Which parts can be executed independently?
- Which parts require the results of other parts?
- What data must be transferred between parts?
- How much work and resources does each part require?
- What are the costs of splitting, sending, synchronizing, and combining results?

## 2. Data Decomposition

### 2.1. Core Idea

In data decomposition, a problem has a sufficiently large dataset. We split that dataset into parts (partitions/chunks) and assign each part to a worker to apply the same transformation or computation. Finally, the local results are combined or aggregated.

For example, suppose we need to sum an array of one million numbers:

\[
S = \sum_{i=0}^{n-1} x_i
\]

We can split the array into four segments:

\[
S = S_0 + S_1 + S_2 + S_3
\]

where each worker sums one segment. The four local sums are independent, followed by a reduction step that adds the four results.

~~~text
Input data: [x0 x1 x2 x3 x4 x5 x6 x7 x8 x9 x10 x11]

Worker 0:   [x0 x1 x2]       -> S0
Worker 1:               [x3 x4 x5]       -> S1
Worker 2:                           [x6 x7 x8]       -> S2
Worker 3:                                       [x9 x10 x11] -> S3

Combine: S = S0 + S1 + S2 + S3
~~~

A common pattern is **data parallelism**: multiple workers execute the same operation on different portions of the data. It is particularly suitable when:

- Elements or data regions can be processed relatively independently.
- Each part undergoes similar computation.
- How to aggregate the results is clearly defined.
- The cost of distributing data and combining results does not outweigh the computation itself.

### 2.2. Data Partitioning Strategies

Suppose there are \(N\) elements and \(P\) workers. The partitioning strategy depends on how the data is stored, whether the work per element is uniform, and whether neighboring elements need to be accessed.

| Partitioning Strategy | How It Works | Suitable Use Cases |
| --- | --- | --- |
| **Block partitioning** | Each worker receives a contiguous segment | Arrays, image row strips, sequential data |
| **Cyclic partitioning** | Distributes elements or units one by one in round-robin order | Non-uniform work per element; spreading heavy and light elements evenly |
| **Block-cyclic partitioning** | Divides into small blocks and distributes them round-robin | Large matrices, structured workloads needing load balance |
| **Domain decomposition** | Divides a spatial domain into regions; each worker processes a region and exchanges boundary data | Physics simulations, 2D/3D grids, images |
| **Recursive partitioning** | Splits a problem into smaller subproblems recursively | Divide-and-conquer, trees, searching, and sorting |

**Block partitioning** is simple and typically exhibits good memory locality. However, if some segments contain more work than others, the worker assigned a heavy segment becomes a bottleneck.

**Cyclic partitioning** distributes elements in an interleaved fashion. For example, worker 0 gets indices 0, 4, 8; worker 1 gets 1, 5, 9; worker 2 gets 2, 6, 10; worker 3 gets 3, 7, 11. This helps balance load when per-element cost varies by position, though it makes memory access less sequential in some workloads.

**Block-cyclic partitioning** uses blocks smaller than a full partition and distributes those blocks round-robin. It balances memory locality with work distribution.

### 2.3. Array Block Partitioning Example

With \(N\) elements and \(P\) workers, one way to define the \(k\)-th segment is:

\[
start_k = \left\lfloor \frac{kN}{P} \right\rfloor,\qquad
end_k = \left\lfloor \frac{(k+1)N}{P} \right\rfloor
\]

Worker \(k\) processes indices from start_k to end_k - 1. This formulation:

- Misses no elements.
- Duplicates no elements.
- Keeps segment lengths differing by at most one element.
- Still works when \(N\) is not divisible by \(P\), or when \(P\) is greater than \(N\) (some segments are empty).

Example with \(N=10\), \(P=3\):

| Worker | start | end (exclusive) | Element Count |
| --- | ---: | ---: | ---: |
| 0 | 0 | 3 | 3 |
| 1 | 3 | 6 | 3 |
| 2 | 6 | 10 | 4 |

This divides the range into [0, 3), [3, 6), [6, 10). Using half-open intervals makes index arithmetic easy to compose and avoids off-by-one errors.

### 2.4. Python Hands-On Example: Chunked Summation Across Multiple Processes

The following code illustrates data decomposition: the same summation function runs on different chunks. A process pool is used to create multiple execution processes; this is suitable for demonstrating CPU parallelism in Python and avoids relying on pure Python threads that may be limited by the GIL in common implementations.

Save as data_decomposition.py:

~~~python
import os
from concurrent.futures import ProcessPoolExecutor


def sum_chunk(chunk):
    # Every worker performs the same computation on its own data.
    return sum(chunk)


def make_chunks(values, worker_count):
    n = len(values)
    return [
        values[(i * n) // worker_count:((i + 1) * n) // worker_count]
        for i in range(worker_count)
    ]


if __name__ == "__main__":
    values = list(range(1, 1_000_001))
    worker_count = min(os.cpu_count() or 1, 4)
    chunks = make_chunks(values, worker_count)

    with ProcessPoolExecutor(max_workers=worker_count) as pool:
        partial_sums = list(pool.map(sum_chunk, chunks))

    total = sum(partial_sums)
    print("Workers:", worker_count)
    print("Total:", total)
~~~

Run with Python 3:

~~~sh
python data_decomposition.py
~~~

Expected total output:

~~~text
Total: 500000500000
~~~

The displayed worker count depends on the machine. Explanation:

1. make_chunks splits the list into contiguous, non-overlapping ranges covering all data.
2. pool.map dispatches each chunk to a worker running the same sum_chunk function.
3. Each worker returns a partial sum; the main process sums the partial sums into the final result.
4. if __name__ == "__main__": is especially necessary in spawn-based process creation environments such as Windows, to avoid re-executing pool creation when the module is imported in child processes.

This is a pedagogical example of splitting work. It is **not guaranteed to be faster** than sequential summation: creating a process pool, serializing and transferring chunks, starting workers, and combining results all incur overhead. For a simple sum, that overhead can exceed the computation time. When datasets are larger and per-element processing is more CPU-intensive, parallel gains have a chance to outweigh coordination overhead. Real-world systems may use contiguous numeric arrays, shared memory, or optimized libraries to avoid copying large payloads between processes.

### 2.5. Data Boundaries and Neighboring Data

Not every element is independent. In a grid-based heat simulation, a cell's value in the next step may depend on its neighboring cells. When dividing a grid into regions, workers must exchange **boundary regions (halo/ghost cells)** with adjacent workers.

~~~text
1D data domain split across two workers:

Worker A                           Worker B
┌─────────────────────┐           ┌─────────────────────┐
│ A's owned region    │           │ B's owned region    │
│ ... a-1 | a         │           │ a+1 | a+2 ...       │
└───────────────┬─────┘           └─────┬───────────────┘
                └─── boundary exchange ─┘
~~~

If each iteration requires data from the previous iteration, you must clearly specify when workers exchange boundaries and when they update to the next step. If updates happen in place and one worker reads a new value while another still needs the old value, the result can depend on execution order. A common strategy is double buffering: read from the old state, write to the new state, synchronize, and then swap the two buffers.

## 3. Task Decomposition

### 3.1. Core Idea

In task decomposition, we divide the problem into **tasks with distinct responsibilities**. A task might read data, decode, compute, validate, write results, or send requests to another service. Tasks do not necessarily execute the same function or process similar pieces of data.

Consider an image processing pipeline:

1. Task A reads an image from a device.
2. Task B decodes the image.
3. Task C applies a filter.
4. Task D encodes and saves the image.

An individual image must go through these steps in sequence. However, when processing many images, steps for different images can overlap: while image 2 is being decoded, image 1 can be filtered and image 3 can be read.

~~~mermaid
flowchart LR
    A["Read image"] --> B["Decode"]
    B --> C["Filter image"]
    C --> D["Encode and save"]
~~~

The diagram above shows dependencies within a single image. With multiple images, the pipeline can operate as follows:

~~~text
Time ──────────────────────────────────────────────────>

Read:      [Img 1] [Img 2] [Img 3] [Img 4]
Decode:            [Img 1] [Img 2] [Img 3] [Img 4]
Filter:                    [Img 1] [Img 2] [Img 3] [Img 4]
Encode:                            [Img 1] [Img 2] [Img 3] [Img 4]
~~~

A pipeline exploits parallelism across stages and across items in flight. It differs from splitting an array into segments and applying the same function.

### 3.2. Task Graphs and Dependencies

One way to model task decomposition is using a **task graph**. Each vertex is a task; directed edges represent dependency relationships. If there is an edge A → B, B can only start once the dependency condition from A is satisfied.

Example of generating a report from three data sources:

~~~mermaid
flowchart TD
    A["Read source A"] --> D["Merge data"]
    B["Read source B"] --> D
    C["Read source C"] --> D
    D --> E["Compute metrics"]
    E --> F["Generate report"]
~~~

The three tasks reading sources A, B, and C can run concurrently. The merge task must wait for all three. Then computing metrics and generating the report depend sequentially.

Tasks can have several types of relationships:

- **Independent:** do not require data or state produced by the other task; can run concurrently if resources are sufficient.
- **Data dependency:** a later task requires the output of an earlier task.
- **Resource dependency:** two tasks can compute independently but share a limited resource such as a storage device, connection, or lock.
- **Control dependency:** a later task executes only if a preceding condition or decision branch permits it.

### 3.3. Critical Path

In a task graph, the **critical path** is the dependency path with the longest total duration from start to finish, according to the problem's timing model. This path establishes a lower bound on completion time because tasks along it cannot arbitrarily run in parallel with their own predecessors.

Example:

| Task | Duration | Dependency |
| --- | ---: | --- |
| A: load data | 2 ms | None |
| B: load config | 3 ms | None |
| C: parse data | 5 ms | A |
| D: check permissions | 1 ms | B |
| E: generate output | 2 ms | C and D |

A and B run concurrently; C and D can run concurrently after their respective predecessors; E waits for both C and D. The ideal completion time with sufficient resources is:

\[
\max(2+5,\ 3+1)+2 = 9\ ms
\]

If all of A, B, C, D, E run sequentially, total time is 13 ms. Increasing the number of workers beyond the number of ready tasks at any given time does not eliminate the critical path. To reduce the minimum completion time, you must shorten tasks on the critical path or change the algorithm's dependencies if possible.

### 3.4. Common Task Decomposition Patterns

| Pattern | Description | Examples |
| --- | --- | --- |
| **Functional decomposition** | Divides by function or responsibility | One worker receives data, one validates, one writes |
| **Pipeline decomposition** | Divides into ordered stages; multiple items flow through stages concurrently | Read → decode → filter → encode |
| **Divide-and-conquer** | Splits into smaller subproblems of the same form, solves recursively, then combines | Merge sort, quicksort, tree search |
| **Task graph / DAG** | Organizes tasks by general dependencies, potentially with multiple branches | Build systems, data analytics workflows |
| **Master-worker** | A coordinator assigns work items to workers and collects results | Tile rendering, batch processing |

A pipeline is a form of task organization; a DAG can describe pipelines as well as more complex dependencies. Master-worker is a coordination pattern, not a separate kind of data partitioning.

## 4. Comparing Data Decomposition and Task Decomposition

| Criterion | Data Decomposition | Task Decomposition |
| --- | --- | --- |
| Divided by | Data portions or data domain | Functions, processing steps, or work units |
| What do workers usually do? | Same processing on different data | Different tasks, possibly using shared or different data |
| Typical dependencies | Boundary exchange, result aggregation | Precedence relationships between tasks |
| Load balancing methods | Chunking, block-cyclic, dynamic scheduling | Dynamic task dispatch, DAG scheduler, work stealing |
| Strengths | Scales easily when data is large and elements are relatively independent | Naturally expresses multi-step workflows and heterogeneous work |
| Challenges | Skewed data, locality, partitioning/merging overhead | Dependency graphs, uneven task readiness, complex coordination |
| Examples | Summing array segments, processing image tiles | Decode–filter–encode pipeline, building modules |

Not every problem fits solely into one column. For example, image rendering may split an image into tiles (data decomposition); each tile is then processed through geometry, lighting, and shading tasks (task decomposition).

## 5. Combining Both Decomposition Approaches

Many effective systems combine data and task decomposition across multiple layers.

Example of a log analytics system:

1. Split log files into segments or partitions (data decomposition).
2. Each worker parses and filters lines within its assigned segment.
3. Workers compute local metrics such as error counts and request counts per endpoint.
4. A reduce step merges the results.
5. Another task generates reports and sends notifications.

~~~mermaid
flowchart TD
    A["Log dataset"] --> B["Split into partitions"]
    B --> C1["Worker 1: parse + aggregate"]
    B --> C2["Worker 2: parse + aggregate"]
    B --> C3["Worker 3: parse + aggregate"]
    C1 --> D["Reduce / merge"]
    C2 --> D
    C3 --> D
    D --> E["Generate report"]
    E --> F["Output results"]
~~~

Combining both approaches lets systems use many workers for large data while keeping a pipeline or DAG structure to express processing steps. However, the design must handle partition failures, retries, duplicate results, and the possibility that the reduce step becomes a bottleneck.

## 6. Granularity: How Fine Should We Split?

**Granularity** describes the size of the work unit assigned to a worker. A task can be very small (one element, one record) or very large (one file, one batch, one long processing stage).

- **Fine-grained:** many small tasks, flexible for distribution and load balancing, but increases scheduling, communication, and synchronization overhead.
- **Coarse-grained:** fewer large tasks, lowers coordination overhead, but risks imbalance if task durations vary or if there are too few tasks to keep workers busy.

Total execution time can be conceptualized as:

\[
T_p \approx T_{\text{compute}} + T_{\text{communication}} +
T_{\text{synchronization}} + T_{\text{scheduling}} + T_{\text{imbalance}}
\]

This is a conceptual model for analysis, not an exact formula for every system; components may overlap or depend on each other.

A useful rule of thumb is that **a unit of work must be large enough that coordination overhead does not overwhelm computation, yet small enough to allow distribution and load balancing**. There is no universal optimal chunk size; it must be measured on the specific workload and platform.

### Granularity Example

Suppose we need to process 10,000 images:

- Making each image a separate task creates thousands of tiny tasks; this allows flexible distribution if image processing times vary, but creates overhead if each image takes only a few microseconds.
- Grouping 1,000 images into one batch creates 10 large tasks; overhead is lower, but if one batch happens to contain complex images, that worker may run much longer than the others.
- Moderate batch sizes or a dynamic scheduler can balance both factors.

## 7. Load Balancing

**Load balancing** is distributing work so that workers have reasonably balanced workloads and completion times. If one worker must process most of the data while others sit idle, total completion time is dictated by the slowest worker.

### 7.1. Static Scheduling

The coordinator assigns work upfront—for instance, worker 0 takes the first segment and worker 1 takes the next. This approach is simple, has low scheduling overhead, and can improve data locality.

Suitable when:

- Work sizes are known in advance.
- Cost per unit is nearly uniform.
- Data and resources are relatively stable.

The drawback is that if processing times vary, some workers finish early and wait while others remain busy.

### 7.2. Dynamic Scheduling

Workers pull additional work when they finish their current task. This is useful when per-unit processing time is hard to predict, though it requires queues, a coordinator, or a work-allocation protocol.

### 7.3. Work Stealing

In some runtimes, each worker maintains its own task queue. When a worker runs out of work, it can take tasks from another worker's queue. **Work stealing** helps utilize resources when task structures are irregular or generated dynamically.

In return, work stealing requires queue synchronization, may incur data movement costs, and can lose locality when tasks move to workers far from the data.

### 7.4. Which Approach to Choose?

| Workload Characteristics | Commonly Suitable Strategy |
| --- | --- |
| Every element has nearly equal cost | Static block partitioning |
| Element cost varies predictably by position | Cyclic or block-cyclic |
| Tasks spawn dynamically with unpredictable durations | Dynamic queue or work stealing |
| Long tasks with data bound to specific workers | Static partitioning with locality, tuning task counts |
| DAG with dependency branches | Ready-task scheduler combined with load balancing |

Load balancing is not merely giving each worker an equal number of elements. If one element takes ten times longer to process than another, equal counts can still result in very unequal execution times. Balance by **estimated cost**, or let a scheduler distribute dynamically when costs are unknown beforehand.

## 8. Communication and Synchronization in Parallel Programs

### 8.1. Communication Can Become a Bottleneck

When partitioning data, workers may need to exchange boundary regions or partial results. When partitioning tasks, downstream tasks need outputs from upstream tasks. Moving data across shared memory, caches, buses, networks, or queues always incurs cost.

A rough evaluation model:

\[
T_{\text{total}} =
T_{\text{local compute}} +
T_{\text{data movement}} +
T_{\text{coordination}}
\]

If each worker performs only a tiny addition but must send data over a network and wait at a barrier, using multiple workers can be slower than running sequentially.

### 8.2. Synchronization and Barriers

A **barrier** is a synchronization point: all workers must reach that point before the group can proceed. For example, after each simulation step, all workers finish updating their regions before starting the next step.

Barriers easily enforce processing phases, but fast workers must wait for the slowest worker. When processing times vary, barriers often amplify load-imbalance problems.

Beyond barriers, systems may also use:

- Mutexes/locks to protect shared state.
- Semaphores or condition variables for producer–consumer coordination.
- Atomic operations to update variables or flags safely.
- Message passing or futures/promises to represent results and task dependencies.

These mechanisms carry overhead and risks of deadlock or race conditions if misused. Avoid overly frequent synchronization by batching multiple work units or designing data layouts that minimize sharing.

### 8.3. Race Conditions and Reducing Contention

If multiple workers write to the same sum variable simultaneously, updates can be lost. A better pattern for summation is having each worker compute a **private partial sum**, then reducing the local results. This reduces writes to a shared location.

With shared data structures, ownership must be clearly defined. If worker A owns data region A and worker B owns region B, restricting cross-writes reduces locking and races. In some workloads, data layout must also avoid **false sharing**: two workers modifying different variables that happen to reside on the same cache line, causing cache coherence to generate unnecessary traffic.

## 9. Performance: Speedup, Efficiency, and Parallel Limits

### 9.1. Speedup

**Speedup** measures how much faster the parallel program runs compared to the sequential version:

\[
S_p = \frac{T_1}{T_p}
\]

Where:

- \(T_1\): execution time on one processor or the reference sequential version.
- \(T_p\): execution time with \(p\) processors/workers.

If the sequential program takes 100 seconds and the 4-worker program takes 30 seconds:

\[
S_4 = \frac{100}{30} \approx 3{,}33
\]

This is a 3.33× speedup, below the ideal 4×.

### 9.2. Efficiency

**Parallel efficiency** is commonly defined as:

\[
E_p = \frac{S_p}{p}
\]

For the example above:

\[
E_4 = \frac{3{,}33}{4} \approx 0{,}833 = 83{,}3\%
\]

Efficiency shows how effectively resources are used relative to ideal speedup. However, this metric alone does not explain the source of overhead; you must also measure CPU time, communication, wait time, and per-worker load.

### 9.3. Amdahl's Law

Part of a program must always execute sequentially or cannot be split effectively. Let \(s\) be the sequential time fraction, and the remaining \(1-s\) be ideally parallelizable across \(p\) workers. Amdahl's law gives the speedup limit:

\[
S_p = \frac{1}{s + \frac{1-s}{p}}
\]

For example, if 10% of the work must be sequential (\(s=0{,}1\)):

| Workers | Max Speedup (Amdahl) |
| ---: | ---: |
| 1 | 1.00 |
| 2 | 1.82 |
| 4 | 3.08 |
| 8 | 4.71 |
| 16 | 6.40 |
| Infinite | 10.00 |

Even with infinite workers, a 10% sequential fraction caps speedup at 10× under the model's assumptions. In practice, communication and synchronization push results even lower.

### 9.4. Strong Scaling and Weak Scaling

- **Strong scaling:** keep total problem size fixed, increase the number of workers, and measure how much execution time decreases.
- **Weak scaling:** increase the number of workers while scaling problem size proportionally, keeping the work per worker roughly constant.

Strong scaling answers “how much faster can the same problem be solved?”. Weak scaling answers “as the system grows, can we solve larger problems without execution time growing excessively?”.

A system may strong-scale poorly because sequential work and communication dominate, yet weak-scale well if each worker processes its own data partition with relatively low communication cost.

## 10. Process for Decomposing a Problem

A practical workflow can follow these steps:

1. **Measure the sequential version:** establish baseline time, memory, I/O, and a representative workload. Avoid parallelizing parts that account for negligible time.
2. **Identify units of work:** data segments, functional tasks, batches, or spatial regions.
3. **Map dependencies:** specify which tasks need results from which others; identify the critical path and shared regions.
4. **Estimate costs:** computation, communication, synchronization, worker creation, and result merging.
5. **Choose granularity:** large enough to amortize overhead, small enough for load balancing.
6. **Choose scheduling strategy:** static when workload is uniform, dynamic when workload varies.
7. **Define data ownership:** avoid unnecessary concurrent writes; specify how results are passed and aggregated.
8. **Verify correctness:** compare parallel output against the sequential version on small inputs, edge cases, and error cases.
9. **Measure and tune:** measure speedup, efficiency, per-worker time distribution, and communication latency.

Do not start by maximizing the number of workers. If tasks are too small, data must be copied excessively, or a sequential step dominates runtime, adding workers can degrade performance.

## 11. Analytical Example: Matrix Multiplication

Consider matrix multiplication \(C = A \times B\). Each element is:

\[
C_{ij} = \sum_{k=0}^{n-1} A_{ik}B_{kj}
\]

Elements of the result matrix can be computed independently if input matrices A and B remain unchanged.

**Data decomposition:** distribute rows of C across multiple workers. Worker 0 computes the first rows, worker 1 computes the next group of rows. Each worker executes the same algorithm for its assigned rows.

**Task decomposition:** within an element computation, one could model fetching data, multiplying element pairs, accumulating, and writing results. However, creating separate tasks for individual tiny multiplications is far too fine-grained; scheduling overhead exceeds the computation.

**Tile-based decomposition:** split A, B, and C into blocks/tiles. A worker computes a tile of C from corresponding tiles of A and B. This improves cache locality and reduces data movement compared to unstructured element-by-element access.

| Partitioning Approach | Advantages | Challenges |
| --- | --- | --- |
| Row partitioning of C | Simple, low contention when each worker owns distinct rows | Each worker needs access to regions of B; locality depends on layout |
| Tile partitioning | Good cache utilization; suits multicore/GPU architectures | Requires tile management and dependency handling when an output tile needs multiple input tiles |
| Per-element tasks | Easy to express logical independence | Granularity too fine, high coordination overhead |

This example demonstrates that **the unit of decomposition must fit the memory architecture and data costs**, not just the mathematical expression.

## 12. Common Design Pitfalls

| Pitfall | Consequence | Improvement |
| --- | --- | --- |
| Splitting too finely | Scheduling/communication overhead dominates computation | Group work into larger chunks or batches |
| Splitting too coarsely | Few workers stay busy, hard to balance load | Split moderately or use dynamic scheduling |
| Ignoring dependencies | Reading unready data, wrong results | Model the DAG and synchronize properly |
| All workers writing one variable | Race conditions, lock contention | Compute local results then reduce |
| Excessive data transfer | Wastes bandwidth, increases latency | Move computation closer to data, reduce payload |
| Overly frequent barriers | Fast workers wait for slow workers | Batch phases, reduce global synchronization |
| Measuring only once | Results affected by noise/background load | Repeat multiple times, use representative workloads, report percentiles |
| Measuring only total time | Cannot identify which worker or phase is the bottleneck | Measure compute, communication, wait, and scheduling separately |

## 13. Self-Check Exercises

### Exercise 1: Choosing Decomposition Type

A dataset has 100 million records; each record can be validated independently using the same rule. Which type of decomposition should you start with?

**Hint:** Data decomposition. Split records into chunks and apply the same validation function. If validation steps or record sizes are uneven, consider dynamic scheduling or smaller chunks for balance.

### Exercise 2: Identifying Parallel Tasks

A report must fetch data from three independent APIs, then merge and compute a total. Which steps can run in parallel?

**Hint:** The three API fetches can run concurrently. Merging waits for all three results; summing depends on the merged data. If downstream steps can compute per source independently, the graph can be restructured to reduce waiting as long as business semantics are preserved.

### Exercise 3: Block Partitioning When N Is Not Divisible by P

There are 11 elements and 4 workers. Use the start/end formula in Section 2.3 to determine each worker's range.

**Hint:**

- Worker 0: [0, 2)
- Worker 1: [2, 5)
- Worker 2: [5, 8)
- Worker 3: [8, 11)

Every element appears exactly once; segment lengths are 2, 3, 3, 3.

### Exercise 4: Critical Path

A graph has A (4s) and B (2s) running independently; C (3s) requires A; D (5s) requires B; E (1s) requires both C and D. With enough workers and ignoring overhead, what is the minimum time?

**Hint:** Branch A → C takes 7s; branch B → D takes 7s; E waits for both and takes 1s. Total ideal time is 8 seconds.

### Exercise 5: Speedup and Efficiency

A sequential program takes 120 seconds, and a 6-worker program takes 30 seconds. Compute speedup and efficiency.

**Hint:**

\[
S_6 = \frac{120}{30}=4,\qquad
E_6=\frac{4}{6}\approx 66{,}7\%
\]

The gap from ideal can stem from sequential sections, communication, synchronization, imbalance, or other overhead.

### Exercise 6: Choosing Granularity

A system has 1 million tasks, each taking 2 microseconds to compute but requiring 10 microseconds to enqueue into the scheduler. What should be considered?

**Hint:** Coordination cost exceeds per-task computation time. Batching multiple small units together reduces per-unit overhead. After batching, re-measure because overly large batches can cause load imbalance.

### Exercise 7: Pipeline or Data Parallelism?

An image processing system has read, decode, filter, and encode stages. What kind of decomposition is assigning stages to workers? What if the image set is split into groups and each worker runs all four stages?

**Hint:** Splitting by stages is task/pipeline decomposition. Splitting the image set into groups and running the same pipeline per group is data decomposition. Both can be combined.

## 14. Key Terminology

| Term | Meaning |
| --- | --- |
| **Concurrency** | Multiple tasks making interleaved progress within the same time period |
| **Parallelism** | Multiple parts of work actually executing simultaneously on multiple execution resources |
| **Decomposition** | Dividing a problem into distributable parts |
| **Data decomposition** | Splitting data so workers apply similar processing to different portions |
| **Task decomposition** | Dividing work into tasks with distinct functions/responsibilities |
| **Partition / chunk** | A divided portion of data or work |
| **Task graph / DAG** | Directed acyclic graph describing tasks and dependency relationships |
| **Critical path** | Longest dependency chain limiting ideal completion time |
| **Granularity** | Size of a work unit assigned to a worker |
| **Load balancing** | Distributing work to minimize idle and overloaded workers |
| **Work stealing** | An idle worker taking tasks from another worker's queue |
| **Barrier** | A synchronization point requiring all workers to arrive before continuing |
| **Speedup / efficiency** | Speed improvement / resource utilization relative to ideal |
| **Strong / weak scaling** | Measuring speedup on a fixed problem / scaling problem size with worker count |

When designing a parallel program, start from **the structure of the problem and data**: what is independent, what is dependent, and how far data must move. Data decomposition fits when many data portions can be processed similarly; task decomposition fits when the problem consists of distinct steps or responsibilities. Combining both, choosing appropriate granularity and scheduling, and measuring both correctness and performance will help you leverage multiple cores while keeping results reliable.
