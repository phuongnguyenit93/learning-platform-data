# Data Dependencies and Limits on Parallel Execution

## 1. Why can't every task run in parallel?

A program may have many operations, threads, or tasks, but the number of execution units alone does not determine actual parallelism. One operation may have to wait for another's result; a loop may need a value produced by the previous iteration; multiple tasks may update shared state that must be protected. These relationships limit how much work can run concurrently.

**Data dependency** arises when an operation requires a value or state produced or modified by another operation. **Parallelism** is the degree to which work can genuinely advance simultaneously across multiple processing units while preserving required output correctness.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **RUNTIME_FUNDAMENTALS — Exploring Runtime Independently of Programming Languages** module. Runtime here refers to the runtime of programs and software in general, not belonging to a specific programming language. The principles apply to multi-core CPUs, GPUs, distributed systems, worker pools, pipelines, firmware, and other execution environments.

After this lesson, learners can:

- Distinguish concurrency, parallelism, and readiness to run.
- Identify RAW, WAR, and WAW dependencies.
- Represent dependency relationships with task graphs.
- Detect loop-carried dependencies and parallelism limits in loops.
- Understand work, span, critical path, and theoretical parallelism.
- Explain speedup limits using Amdahl's and Gustafson's laws.
- Select appropriate data/task partitioning, reductions, and pipelines.
- Identify overhead, load imbalance, memory limits, and synchronization bottlenecks.

## 2. Concurrency, parallelism, and dependencies

Three concepts must be separated:

- **Concurrency:** multiple tasks have overlapping or interleaved execution progress over time; they may take turns on a single CPU.
- **Parallelism:** multiple tasks are genuinely executed at the same time on different processing units.
- **Dependency:** a relationship forcing one task to need a result, state, or resource from another task before proceeding properly.

A program can be concurrent without being parallel: a single CPU core alternates serving multiple tasks. Conversely, an application with many cores may still only run a small fraction in parallel if operations depend sequentially on one another.

~~~mermaid
flowchart TD
    A["Multiple tasks created"]
    B["Analyze dependencies"]
    C["Eligible ready tasks"]
    D["Scheduler dispatches"]
    E["Single CPU: interleaved"]
    F["Multiple CPUs: parallel execution"]
    A --> B --> C --> D
    D --> E
    D --> F
~~~

The scheduler can only pick tasks that are ready. If Task B needs A's result, B cannot start that dependent portion before A finishes, even if CPUs are idle.

## 3. What is a data dependency?

Two operations have a data dependency when the order or outcome of one affects the other via read/written data. Example:

~~~text
result = read_input()
output = transform(result)
~~~

The `transform` operation requires the `result` value produced by the prior operation. The two operations cannot be executed independently in arbitrary order while preserving program semantics.

Conversely, if two operations read two independent data regions and write to two separate output regions, they can run concurrently without waiting on each other, provided there are no hidden dependencies or other shared resources.

### 3.1. Reads and writes are the basis for analysis

To analyze dependencies, determine:

- Which operations **read** a location or data object?
- Which operations **write** or modify that location?
- Can two operations access the same actual location?
- Does a written value affect a subsequent read's result?
- Is there an ordering rule that must be preserved to keep results correct?

Different variable names do not prove independent memory regions. Two pointers or views may point to the same region; two different functions may read/write the same global state or external record.

## 4. Three fundamental types of data dependencies

In instruction and program analysis, three dependency types are commonly distinguished by read/write ordering on the same logical location:

| Type | Common Name | Relationship | Meaning |
| --- | --- | --- | --- |
| **RAW** | Read after Write, true dependence | A writes, B reads the value A produced. | B needs A's result. |
| **WAR** | Write after Read, anti-dependence | A reads, B writes to that location after A. | Must ensure A reads the old value before B overwrites. |
| **WAW** | Write after Write, output dependence | A writes, B writes the same location after A. | Write order determines the final value. |

### 4.1. RAW — true dependence

~~~text
A: total = price * quantity
B: tax = total * tax_rate
~~~

B reads `total` written by A. B must wait for A to produce `total` before calculating `tax`. This is a true (flow) data dependency.

### 4.2. WAR — anti-dependence

~~~text
A: old_value = buffer[index]
B: buffer[index] = new_value
~~~

A needs to read the old value before B overwrites that slot. If B writes before A, A's read result changes. WAR is typically a constraint caused by reusing the same storage location; in some cases it can be eliminated using separate storage locations/versions, but cannot be ignored if both operations truly share the memory location.

### 4.3. WAW — output dependence

~~~text
A: status = "processing"
B: status = "completed"
~~~

If two operations write to the same location and the program requires the final state to be `completed`, write order must be preserved. If executed concurrently without coordination rules, the final value can depend on whichever writes last.

### 4.4. Data dependencies and data races are not synonymous

A dependency describes a necessary relationship between operations to preserve results. A data race is a conflicting memory access without proper synchronization under the memory model. A dependency can be safely enforced via synchronization; conversely, a data race can be a bug even where the program never intended a dependency.

## 5. Control dependencies and resource dependencies

Not every execution constraint is a data dependency:

- **Control dependency:** an operation only executes if a prior condition or branch permits it.
- **Resource dependency:** a task needs a finite resource such as a mutex, pool slot, connection, or device.
- **I/O dependency:** a task needs data from a file, network, device, or external service.
- **Ordering dependency:** operations must keep order due to protocol or observable requirements, even if data values are not directly passed.

For instance, a log-writing operation may not depend on another task's computed value, yet still must wait for a mutex protecting the file writer. A response-sending step must wait for authentication to finish due to control dependency before using the authentication outcome.

When analyzing parallelism potential, examine all of these constraints. Looking only at input/output data can miss dependencies through locks, queues, devices, or external state.

## 6. Dependency graphs and DAGs

Each operation or task can be represented as a **node**; a directed edge A → B means B needs A to finish or reach a defined state before executing its dependent part.

A dependency graph without cycles is called a **DAG (directed acyclic graph)**. A DAG helps identify:

- Which tasks can start immediately.
- Which tasks must wait for one or more predecessors.
- Which tasks can run in parallel.
- The longest dependency chain limiting completion time.

~~~mermaid
flowchart TD
    A["A: read data"]
    B["B: decode"]
    C["C: validate metadata"]
    D["D: transform data"]
    E["E: write result"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E
~~~

In the diagram, B and C both depend on A but not on each other, so they can run in parallel after A. D must wait for both B and C. E starts only after D.

### 6.1. Ready task set

A task is considered ready when all of its required predecessors have completed and necessary resource conditions are met. When a task completes, the runtime can decrement the unsatisfied dependency counts of successor tasks; any task reaching 0 dependencies can be placed into the ready queue.

~~~text
pending_count[task] = number of incomplete predecessors

when predecessor completes:
    pending_count[successor] -= 1
    if pending_count[successor] == 0:
        enqueue successor into ready queue
~~~

This pseudocode illustrates one way to orchestrate a DAG. Actual runtimes may use atomic counters, local queues, work stealing, or other mechanisms.

### 6.2. Dependency cycles

If A waits for B and B waits for A, neither task can start to break the wait loop. In a dependency graph, a cycle usually indicates a design that cannot make progress without initialization conditions, timeouts, cancellation, or special resolution rules.

Not every program graph is a global DAG: loops and long-lived reactive systems can contain cycles. When scheduling per batch or per iteration, identify which state point initiates each cycle and which edges connect iterations.

## 7. Dependencies inside loops

Loops often offer major parallelism opportunities because each iteration can perform the same calculation on different elements. However, you must check whether a later iteration reads data written by an earlier iteration.

~~~text
for i = 0 .. N-1:
    output[i] = input[i] * scale
~~~

If each iteration only reads `input[i]` and writes `output[i]`, iterations can be independent provided input/output regions do not alias and no other shared state exists. They can be distributed across multiple workers.

Conversely:

~~~text
for i = 1 .. N-1:
    values[i] = values[i] + values[i-1]
~~~

Iteration `i` reads `values[i-1]`, which may be the value just updated by iteration `i-1`. This is a **loop-carried dependency**, meaning running all iterations concurrently directly alters the result.

## 8. Loop-carried dependencies and dependence distance

A **loop-carried dependency** is a dependency linking different iterations of the same loop. A dependency from iteration `i` to iteration `i+d` can be described with `d` as the dependence distance under analysis conventions.

Recurrence example:

~~~text
for i = 1 .. N-1:
    x[i] = x[i-1] + input[i]
~~~

Iteration `i` needs `x[i-1]`, produced by the previous iteration. With this recurrence, there is a sequential dependency chain across iterations; merely adding workers cannot eliminate that chain.

Another example:

~~~text
for i = 0 .. N-1:
    output[i] = input[i] + 1
~~~

There is no loop-carried dependency if each iteration uses separate elements. However, if `input` and `output` can point to overlapping regions, or a callback updates shared state, dependencies may exist even when indices look independent.

### 8.1. Dependence distance greater than one

~~~text
for i = 2 .. N-1:
    x[i] = x[i-2] + input[i]
~~~

Iteration `i` depends on iteration `i-2`. Even iterations form one chain and odd iterations form another chain. Parallelism can exist between the two chains, but you still cannot arbitrarily run all iterations at once while preserving the recurrence relation.

Distance analysis helps identify the number of independent dependency chains and algorithmic transformations capable of exploiting parallelism.

## 9. Reduction: turning many results into one result

An accumulation loop often appears to carry a dependency:

~~~text
sum = 0
for i = 0 .. N-1:
    sum = sum + values[i]
~~~

Each iteration reads and writes the same variable `sum`, so direct concurrent execution causes conflicts. However, addition can be reorganized into a **reduction**: each worker computes a local sum over a portion of data, then local sums are combined.

~~~mermaid
flowchart TD
    A["Data sequence"]
    B["Part 1"]
    C["Part 2"]
    D["Part 3"]
    E["Local sum 1"]
    F["Local sum 2"]
    G["Local sum 3"]
    H["Combine sums"]
    I["Final result"]
    A --> B
    A --> C
    A --> D
    B --> E
    C --> F
    D --> G
    E --> H
    F --> H
    G --> H
    H --> I
~~~

### 9.1. Conditions for reordering a reduction

Parallel reduction usually relies on an associative combination operator and often requires commutativity if grouping order can vary. For integer addition within non-overflowing ranges, elements can be grouped in a tree. If arithmetic involves overflow or special semantics, specific rules must be checked.

With floating-point numbers, addition is generally not strictly associative due to rounding:

\[
(a+b)+c \ne a+(b+c)
\]

Thus, parallel reduction can yield a slightly different result than sequential reduction even on identical data. If reproducible or exact order-defined results are required, choose an appropriate algorithm and combination rules.

### 9.2. Reduction vs. atomic increment

You could use an atomic increment for every element, but all workers would contend on the same variable. With large datasets, contention can degrade performance. Local reduction reduces synchronization frequency: each worker updates a private variable and only merges a few partial results.

## 10. Prefix sums, scans, and transformable recurrences

**Prefix sum (scan)** produces cumulative totals at each position:

~~~text
input:  [2, 3, 1, 4]
output: [2, 5, 6, 10]
~~~

A scan has dependencies between prefixes when computed sequentially. Yet with a suitable associative operator, parallel algorithms such as tree scan can reduce dependency depth, typically at the cost of extra steps and intermediate memory.

The key insight is that a dependency in a sequential formulation is not always the theoretical minimum limit for all algorithms. Algorithms can sometimes be transformed to shorten the critical path while preserving semantics and correctness.

Other techniques can include:

- Precomputing independent values.
- Splitting a problem into blocks and combining results.
- Using tree reduction instead of a sequential accumulation chain.
- Creating local state copies to reduce sharing.
- Changing data representations to eliminate false dependencies.

Not every recurrence has an efficient parallel transformation; some problems have true dependency chains that cannot be removed if exact sequential outputs are required.

## 11. Work, span, and critical path

To estimate parallelism potential, two quantities can be used:

- **Work (W):** total amount of work to perform, equivalent to the sum of all task costs if run sequentially under the measurement model.
- **Span (S):** length of the longest dependency path, i.e., the minimum time of the dependent task chain given enough processors and ignoring overhead.

The path with the largest total cost in a DAG is the **critical path**. Span is the length of the critical path under the model in use.

~~~mermaid
flowchart LR
    A["A: 2 units"]
    B["B: 3 units"]
    C["C: 2 units"]
    D["D: 4 units"]
    E["E: 1 unit"]
    A --> B --> D --> E
    A --> C --> D
~~~

In the example, after A, B and C can run in parallel; D waits for both. Path A → B → D → E has length 2 + 3 + 4 + 1 = 10; path A → C → D → E has length 9. Thus, span is 10 units, while work is 2 + 3 + 2 + 4 + 1 = 12 units.

### 11.1. Average parallelism

A useful theoretical measure is:

\[
Parallelism = \frac{W}{S}
\]

In the example, average parallelism is 12/10 = 1.2. This shows that even with multiple tasks, the dependency graph does not offer much concurrent independent work across the whole execution.

The W/S ratio is a theoretical average limit under the work-span model; it does not guarantee a real runtime will achieve that figure due to overhead, task distribution, memory, and other resources.

### 11.2. Runtime lower bound

With P identical processors, ignoring overhead and assuming a valid schedule:

\[
T_P \ge \max\left(\frac{W}{P}, S\right)
\]

W/P is the lower bound from total work; S is the lower bound from the longest dependency path. Even with infinite CPUs, time cannot be less than span. Even with negligible dependencies, time cannot be less than total work divided by processing capacity.

## 12. Speedup limits: Amdahl's Law

**Amdahl's Law** describes the speedup limit when a portion of a program cannot be parallelized. Let:

- `s` be the serial fraction of work.
- `1 − s` be the parallelizable fraction.
- `P` be the number of processors.

In an ideal model:

\[
Speedup(P) \le \frac{1}{s + \frac{1-s}{P}}
\]

As P approaches infinity:

\[
Speedup_{max} \le \frac{1}{s}
\]

For example, if 10% of the work is inherently sequential, maximum ideal speedup cannot exceed 10x, even with very many CPUs.

### 12.1. Why does the serial portion matter?

The serial portion may consist of:

- Initialization and configuration reading.
- A result aggregation step with a single write state.
- A critical section protected by a mutex.
- A data preparation stage.
- An untransformable recurrence.
- A service or device capable of handling only one request at a time.

Optimizing the serial portion or changing the algorithm to reduce dependencies can be more effective than adding more workers.

## 13. Gustafson's Law and problem scaling

Amdahl typically examines a fixed amount of work while adding processors. **Gustafson's Law** considers the situation where as processor count increases, problem size also scales up to utilize the added capacity.

With `s` as the serial fraction of measured runtime on a P-processor system, the scaled speedup model is often written:

\[
Speedup_{scaled}(P) = P - s(P-1)
\]

The idea is that the parallel portion can process much more data as CPUs are added, while the serial portion grows less or does not scale at the same rate.

Gustafson does not deny dependencies or overhead. It answers a different question: with a larger system, can we solve a larger problem in roughly the same time? The result still depends on the serial portion, data scalability, memory, and communication costs.

| Law | Core Question | Key Assumption |
| --- | --- | --- |
| Amdahl | For the same problem, how much faster can adding CPUs make it? | Fixed workload size, has a serial portion. |
| Gustafson | Can adding CPUs solve a larger problem in comparable time? | Scale of the parallel portion grows with system capacity. |

## 14. Data parallelism, task parallelism, and pipelines

There are several ways to organize parallel work:

### 14.1. Data parallelism

Split data into parts and apply the same operation independently to each part. For example, processing pixels, records, or array elements. This works well when data parts have no cross-dependencies or dependencies can be handled with halos/boundaries.

### 14.2. Task parallelism

Split work into tasks with different functions. For example, one task reads data, one decodes, one analyzes metadata, and one stores results. Tasks can run in parallel if dependencies allow.

### 14.3. Pipeline parallelism

Split processing into sequential stages along a data stream. While one item is at a later stage, another item can be processed at an earlier stage. Pipelines increase throughput when stages overlap, though single-item latency still depends on the path across stages.

~~~mermaid
flowchart LR
    A["Stage 1<br/>Read"]
    B["Stage 2<br/>Decode"]
    C["Stage 3<br/>Analyze"]
    D["Stage 4<br/>Store"]
    A --> B --> C --> D
~~~

A pipeline can be limited by its slowest stage, inter-stage queues, backpressure, or dependencies across records. Adding workers to a faster stage does not necessarily increase throughput if the slow stage remains the bottleneck.

## 15. Data partitioning and boundary handling

When dividing an array or data domain among workers, you must determine which region each worker reads and writes. Simple partitioning:

~~~text
Data of N elements, P workers:

worker 0: [0,          N/P)
worker 1: [N/P,      2N/P)
...
worker P-1: [...]
~~~

In practice, you must handle N not divisible by P, element size, alignment, and load distribution.

### 15.1. Halo / ghost cells

Some grid or image algorithms need to read neighbors across partition boundaries. Each region may then require a border strip of data (**halo/ghost cells**) copied or exchanged from neighboring regions.

~~~text
Worker A: [ data A ][ halo from B ]
Worker B: [ halo from A ][ data B ]
~~~

Halos allow workers to compute on local data while having neighbor values available. Before using a halo, however, you must ensure boundary data is updated; halo exchange introduces a dependency and can lie on the critical path.

### 15.2. Load balancing

Splitting into equal element counts does not guarantee equal processing time. Some elements may require more work; skewed data distribution can make one worker run longer than others. Early-finishing workers then wait for the rest.

Static partitioning works when per-element cost is uniform; dynamic queues or work stealing work when costs vary, at the trade-off of coordination overhead.

## 16. Granularity: size of each task

**Granularity** describes how large or small divided work units are.

- Tasks too small: scheduling, queueing, synchronization, and data transfer time can exceed processing time.
- Tasks too large: too few tasks, hard to balance load, workers may sit idle while one long task continues running.
- Appropriate granularity: large enough to amortize overhead yet small enough to distribute load and keep enough tasks ready.

For example, processing one million elements with one million individual tasks can generate huge overhead. Splitting into a few hundred chunks, each processing many contiguous elements, generally lowers scheduling cost and leverages locality better.

There is no fixed optimal chunk size. It depends on per-element processing time, CPU count, queue cost, cache size, memory bandwidth, and data variability.

## 17. Synchronization and shared state regions

Even when computation is independent, updating shared results or state can introduce dependencies:

- Mutexes/locks serialize update sections.
- Atomic operations guarantee single-variable atomicity but can cause contention.
- Barriers force workers to wait for each other at synchronization points.
- Bounded queues can block producers on consumers.
- A single global accumulator variable can become a bottleneck.

A commonly effective strategy is minimizing sharing during computation:

1. Each worker uses local data regions or local results.
2. Workers complete independent portions.
3. Synchronize only when results must be combined.
4. Use reduction/tree aggregation instead of locking a variable for every element.

However, creating local copies also consumes memory and requires a merge step. Balance compute, copy, and synchronization costs.

## 18. Practical limits beyond dependencies

Even when a DAG has many ready tasks, speedup can still be capped by:

| Limit | Impact |
| --- | --- |
| **CPU/compute unit count** | Cannot execute more CPU-bound tasks simultaneously than hardware capacity permits. |
| **Memory bandwidth** | Many workers reading/writing simultaneously can saturate RAM bandwidth. |
| **Cache locality** | Scattered or shared data can cause cache misses / coherence traffic. |
| **NUMA** | Accessing memory on a remote node can be slower and increase variance. |
| **Synchronization** | Lock, barrier, and atomic contention create sequential bottlenecks. |
| **I/O throughput** | A device or dependent service can be the bottleneck. |
| **Thermal/power limits** | CPU frequency may drop when many cores are active. |
| **Quota/affinity** | A process may only be allowed a fraction of available CPUs. |
| **Allocation/GC overhead** | Many workers creating intermediate data can increase memory and collection pressure. |

If a workload is memory-bandwidth bound, adding workers may not raise throughput. If tasks wait on a remote service, running more CPUs will not make that service respond faster.

## 19. Work stealing and schedulers cannot break dependencies

A task-based runtime may use **work stealing**: idle workers take tasks from busy workers' queues to balance load. This helps when task durations vary or work trees are generated dynamically.

However, work stealing only moves **ready** tasks. It cannot run Task B before B's dependencies are satisfied. If the critical path is long, many workers may still sit idle waiting for a task on that path.

~~~mermaid
flowchart TD
    A["Task A finishes"]
    B["Task B ready"]
    C["Task C ready"]
    D["Worker 1 queue"]
    E["Worker 2 idle"]
    F["Worker 2 steals task C"]
    G["Task D waits for B and C"]
    A --> B
    A --> C
    B --> D
    C --> D
    E --> F
    F --> G
    B --> G
~~~

Work stealing improves worker utilization but incurs queue, synchronization, and data-movement overhead. If tasks are too small, stealing overhead can be high; if tasks are too large, load balancing may suffer.

## 20. End-to-end example: processing a record dataset

Suppose a service receives N records, validates each record, computes scores, and produces a summary report:

1. Read and validate a shared header.
2. Split records into chunks.
3. Workers validate and score each record independently.
4. Each worker builds local statistics.
5. Combine statistics via reduction.
6. Generate final report after all chunks complete.

~~~mermaid
flowchart TD
    A["Read header / validate"]
    B["Split data into chunks"]
    C["Worker 1: process chunk 1"]
    D["Worker 2: process chunk 2"]
    E["Worker N: process chunk N"]
    F["Local results"]
    G["Reduction / aggregate"]
    H["Generate report"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
    F --> G --> H
~~~

Per-record processing can run in parallel if workers do not overwrite shared data and there are no cross-record dependencies. The shared header and report generation are sequential sections or synchronization points. If one chunk has far more complex records, dynamic load balancing is needed. If statistics use floating-point addition, reduction order can slightly alter results.

## 21. Analyzing parallelism limits in a workload

When performance stops scaling with worker count, analyze in order:

1. **Build the dependency graph:** identify RAW/WAR/WAW, loop-carried dependencies, control dependencies, and resource dependencies.
2. **Find the critical path:** identify the chain of operations that cannot overlap under the current algorithm.
3. **Estimate work and span:** see whether theoretical parallelism is large enough relative to CPU count.
4. **Check serial sections:** apply Amdahl thinking to locate limiting steps.
5. **Check granularity:** are tasks too small or too large?
6. **Measure load balance:** which workers finish early and which drag out?
7. **Measure synchronization:** wait times on locks, barriers, atomics, and queues.
8. **Measure resources:** CPU, memory bandwidth, cache, NUMA, I/O, quotas, and allocations.
9. **Try algorithmic transformations:** reduction, partitioning, pipelining, or precomputation.
10. **Re-measure on the same workload:** compare throughput, latency, and CPU efficiency.

### 21.1. Metrics to track

| Metric | Question Answered |
| --- | --- |
| Speedup | How did runtime change compared to the sequential version? |
| Parallel efficiency | How effectively are P workers utilized relative to ideal speedup P? |
| CPU utilization | Is CPU busy or mostly waiting? |
| Worker idle time | How much time are workers idle due to lack of ready tasks? |
| Critical path duration | How long does the longest dependency chain take? |
| Queue wait | How long do tasks wait for a worker to claim them? |
| Lock/barrier wait | How much time is lost to synchronization? |
| Memory bandwidth/cache miss | Is the workload bottlenecked by the memory subsystem? |
| Tail latency | Are the slowest jobs prolonged when increasing parallelism? |

Speedup is calculated as:

\[
Speedup(P)=\frac{T_1}{T_P}
\]

Parallel efficiency is typically calculated as:

\[
Efficiency(P)=\frac{Speedup(P)}{P}
\]

Measurements must use the same workload definition, data, configuration, and load conditions. If the parallel version does extra work, skips steps, or changes output quality, comparing raw time alone is unfair.

## 22. Common misconceptions

**"Creating more threads makes a program more parallel."** No. Threads can end up waiting on the same dependency, lock, or resource; thread count does not eliminate the critical path.

**"Two different lines of code are always independent."** No. They may read/write the same memory via aliases, global state, callbacks, or external resources.

**"RAW, WAR, and WAW are all equally true dependencies."** No. RAW passes required values; WAR and WAW are often ordering constraints from reusing the same write/read location.

**"Loops can always be distributed across workers."** No. Loop-carried dependencies can force later iterations to wait on earlier ones.

**"Atomic increment is always faster than reduction."** No. Many workers can contend on the same atomic location; local reduction usually reduces contention on large datasets.

**"With N CPUs, speedup is always N."** No. Serial sections, critical paths, memory bandwidth, I/O, and overhead cap speedup.

**"Work stealing can run any task."** No. It only picks ready tasks; incomplete dependencies must still be waited on.

**"Fair scheduling resolves data dependencies."** No. A scheduler allocates execution turns; it does not alter algorithmic data relationships.

**"Splitting data into equal-sized parts always balances load."** No. Per-part processing cost can differ, and boundaries/data exchanges can create extra work.

**"Concurrent I/O means parallel CPU processing."** No. Many requests can wait on I/O concurrently while computation runs sequentially on a single worker.

## 23. Self-check scenarios

**Scenario A — RAW.** A writes `total`, B reads `total` to compute `tax`. Which dependency type is this? **RAW**, because B needs the value written by A.

**Scenario B — WAR.** A reads a buffer slot, B overwrites that slot. Why must order be preserved? **A must read the old value before B writes**, otherwise the read result changes.

**Scenario C — WAW.** Two tasks both write status to the same location. Why might ordering be needed? **Because write order determines the final value and observable state.**

**Scenario D — Loop-carried dependency.** Formula `x[i] = x[i-1] + input[i]`. Can all iterations run concurrently directly? **No**, because iteration `i` needs the result of `i-1`.

**Scenario E — Reduction.** One million elements need summing. Why can local sums combined later be faster than an atomic increment per element? **It reduces contention on a single shared variable; each worker computes its own part and only merges a few results.**

**Scenario F — Critical path.** A DAG has 100 units of work and a span of 40 units. Even with very many CPUs, ideal time cannot go below what value? **40 units**, because dependencies on the critical path must execute in order.

**Scenario G — Amdahl.** 20% of a workload is inherently sequential. What is the maximum ideal speedup as CPU count approaches infinity? **5x**, because the limit is 1/0.2.

**Scenario H — Pipeline.** A four-stage pipeline has Stage 3 as the slowest stage. Will adding workers to Stage 1 necessarily increase throughput? **No.** Stage 3 remains the bottleneck unless capacity is increased or work is reduced there.

**Scenario I — Work stealing.** An idle worker steals Task D, which still has an incomplete predecessor. May the runtime execute D immediately? **No.** D is not yet ready according to the dependency graph.

**Scenario J — Memory bandwidth.** Adding workers raises CPU utilization while throughput stays nearly flat and RAM bandwidth is saturated. What may the limit be? **Memory bandwidth**, not a shortage of threads.

## 24. Key takeaways

Parallelism is constrained by data relationships and execution conditions. **RAW** is a true value dependency; **WAR** and **WAW** constrain access order on the same location. Dependency graphs show which tasks are ready, which must wait, and how long the critical path is. Work measures total work; span measures the longest dependency path; the W/S ratio describes average parallelism in an ideal model.

To increase speedup, first locate dependencies and serial sections, then consider algorithmic transformations such as partitioning, reduction, scan, or pipelining. Next, select granularity, balance load, and minimize synchronization. CPU count, memory bandwidth, I/O, caches, NUMA, quotas, and overhead can all limit performance. These principles apply to the runtime of programs and software in general, independent of programming language.
