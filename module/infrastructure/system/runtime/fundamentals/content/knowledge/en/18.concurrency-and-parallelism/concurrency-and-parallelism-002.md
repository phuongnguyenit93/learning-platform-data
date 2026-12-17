# Data Parallelism, Task Parallelism, and Pipeline Parallelism

A program can increase its processing capacity by splitting work so multiple execution units make progress together. However, "splitting work" can be done in different ways. Sometimes a program performs **the same operation across multiple pieces of data**; sometimes it runs **different tasks** at the same time; sometimes it splits a workflow into **multiple stages**, so each stage processes a different input while other stages remain active.

These three organizations are commonly called **data parallelism**, **task parallelism**, and **pipeline parallelism**. They describe how work is decomposed at a logical level. The runtime can map them onto threads, workers, tasks, CPU cores, vector units, GPUs, or different machines depending on the environment.

In the **RUNTIME_FUNDAMENTALS** module, this content covers the runtime of programs and software in general, independent of any specific programming language. The models below are not tied to the syntax or libraries of a single language; what matters is how work is divided, dependency relationships, resource distribution, synchronization, and result collection.

## 1. Concurrency and parallelism in the context of work decomposition

### 1.1. Concurrency does not necessarily mean running at the same time

**Concurrency** describes multiple tasks being able to make progress during the same time period. The runtime can interleave them on one CPU core, or run them truly simultaneously on multiple cores.

**Parallelism** refers to multiple pieces of work actually executing at the same time on different processing units. A program can have concurrency without parallel execution; conversely, parallelism typically requires multiple independent tasks eligible to run.

~~~text
One CPU core:
  A ── run ───┐       ┌── resume
              └─ B ───┘
  A and B alternate making progress (concurrency).

Two CPU cores:
  Core 0: A ───────────────
  Core 1: B ───────────────
  A and B run at the same time (parallelism).
~~~

Decomposing by data, task, or pipeline creates different parallelism opportunities. The runtime still needs to check hardware limits, worker counts, dependencies, and resource sharing constraints before actually running in parallel.

### 1.2. Three questions to identify the model

When examining a workload, ask:

1. **Can the data be divided into multiple independent parts to apply the same operation?** If yes, data parallelism may fit.
2. **What different activities can make progress independently?** If yes, task parallelism may fit.
3. **Does the workflow have sequential steps where multiple inputs can be at different steps simultaneously?** If yes, pipeline parallelism may fit.

The three models are not mutually exclusive. A pipeline can use data parallelism inside one stage, while each stage contains multiple distinct tasks.

## 2. Data parallelism

### 2.1. Core idea

Data parallelism divides a dataset into multiple parts and performs **the same computation or processing rule** across those parts. Each execution unit receives a partition or a group of elements.

~~~text
Input dataset
       │
       ▼
 Split into partitions
   ┌───┼────┬────┐
   ▼   ▼    ▼    ▼
  D1  D2   D3   D4
   │   │    │    │
   ▼   ▼    ▼    ▼
 Same operation F
   │   │    │    │
   ▼   ▼    ▼    ▼
  R1  R2   R3   R4
   └───┴────┴────┘
       │
       ▼
 Merge or aggregate results
~~~

Examples:

- Applying the same filter to each region of an image.
- Computing sums or statistics over segments of a large array.
- Encrypting each data block under the same rule.
- Validating each record in a dataset.
- Transforming each element of a vector collection.

The common trait is that the work performed on each data portion has a similar structure.

### 2.2. Splitting data into partitions

A dataset can be partitioned by:

- **Index range:** each worker receives a contiguous slice of an array.
- **Spatial block:** an image or matrix is divided into tiles.
- **Record batch:** each worker receives a batch of records.
- **Key partitioning:** data is divided by hash or key range.
- **Object partitioning:** each worker receives a group of independent objects.

Partition quality directly impacts efficiency. If partitions have roughly equal volume and similar processing cost, workers can finish around the same time. If one partition is much heavier, other workers may sit idle while one worker is still running.

### 2.3. Granularity: size of each piece of work

**Granularity** is how large or small each unit of work is. In data parallelism, granularity can be a single element, a group of elements, a tile, or a batch.

| Granularity | Pros | Trade-offs |
|---|---|---|
| Very small | Easy to load-balance; flexible distribution | Scheduling, synchronization, and task management overhead increases |
| Medium | Balances coordination cost and distributability | Requires choosing a size suited to the workload |
| Very large | Fewer tasks, low overhead, potentially good locality | Prone to imbalance if one partition takes longer than others |

There is no single optimal partition size for all programs. You must consider per-element cost, worker count, caches, memory bandwidth, and data variability.

### 2.4. Data parallelism does not mean data must be identical

Data portions can hold different values; what is shared is the **processing rule**. For example, the same conditional validation function is applied to many records, while each record has its own content.

If each element requires a vastly different processing branch, load across workers can become unbalanced. In that case, adjust partitioning, use a dynamic work queue, or combine with task parallelism.

### 2.5. SIMD and SIMT

Algorithmic data parallelism can be implemented with multiple independent threads, or by hardware executing a single instruction across multiple elements:

- **SIMD (Single Instruction, Multiple Data):** a vector instruction applies the same operation across multiple data lanes.
- **SIMT (Single Instruction, Multiple Threads):** a model commonly used to describe how groups of hardware threads execute programs together on parallel processors like GPUs.

These two terms describe hardware-level execution organization; they are not synonymous with the entire concept of data parallelism. Data parallelism can run with ordinary workers without using SIMD or GPUs.

### 2.6. Example: tile-based image processing

Suppose a large image is split into four regions. Each worker applies the same filter to one tile:

~~~text
Input image
┌─────────────┬─────────────┐
│ Tile 0      │ Tile 1      │
├─────────────┼─────────────┤
│ Tile 2      │ Tile 3      │
└─────────────┴─────────────┘

Worker 0: filter Tile 0
Worker 1: filter Tile 1
Worker 2: filter Tile 2
Worker 3: filter Tile 3

Assemble the processed tiles into the output image.
~~~

This example works well if the filter only needs data within the tile or has a sufficient halo region provided for boundary pixels. If each tile needs neighboring pixels from another tile, boundaries must be handled or data must be exchanged between partitions.

## 3. Task parallelism

### 3.1. Core idea

Task parallelism splits work into **different tasks** that may perform distinct operations or handle different parts of a workflow. Tasks can run concurrently if dependencies and resources allow.

Examples in a service:

- One task reads data from a source.
- One task processes a user request.
- One task writes logs or persists results.
- One task updates a cache.

Tasks do not necessarily perform the same operation on uniform partitions.

~~~text
              Overall job
                   │
        ┌──────────┼──────────┐
        ▼          ▼          ▼
     Task A      Task B      Task C
    Read data   Compute    Write log
        │          │          │
        └──────────┴──────────┘
                   │
            Combine as needed
~~~

### 3.2. Dependencies between tasks

Not every task can run immediately. One task may depend on the output of another task:

~~~text
          Task A: read config
                  │
             ┌────┴────┐
             ▼         ▼
       Task B: load   Task C: prepare
       data           filter
             │         │
             └────┬────┘
                  ▼
         Task D: process result
~~~

Tasks B and C can run concurrently after A completes. Task D can only run once both B and C have provided the required results.

This relationship is commonly represented as a **task graph** or DAG (directed acyclic graph). Each node is a task; edges represent dependencies. The scheduler only selects ready tasks—those whose mandatory dependencies have all completed.

### 3.3. Fork-join

A common task-parallel pattern is **fork-join**:

1. A parent job splits into multiple child tasks (fork).
2. Child tasks execute independently if possible.
3. The parent job waits or synchronizes until child tasks complete (join).
4. Results are aggregated to continue.

~~~text
             Parent task
                  │
                fork
          ┌───────┼───────┐
          ▼       ▼       ▼
        Task A  Task B  Task C
          │       │       │
          └───────┼───────┘
                  │
                 join
                  │
                  ▼
            Parent continues
~~~

Fork-join suits work that can split into branches and then needs aggregation. If one child task is much slower, the parent must wait for the slowest branch.

### 3.4. Task graph and critical path

In a task graph, the **critical path** is the dependency chain with the largest total processing time from start to finish. Even with many workers, the program cannot finish faster than the limit imposed by the critical path without changing the dependency structure.

Example:

~~~text
             A (2 ms)
            /        \
       B (8 ms)      C (3 ms)
            \        /
             D (2 ms)
~~~

If B and C run in parallel, the ideal dependency-bound time is approximately 2 + max(8, 3) + 2 = 12 ms, excluding overhead. Adding workers does not shorten branch B if B is a sequential task that cannot be split further.

### 3.5. Example: handling a service request

A report-generation request might create tasks to:

- Verify permissions.
- Read source data.
- Load auxiliary information.
- Compute the report.
- Save results and send notification.

Reading source data and loading auxiliary information can run concurrently after authentication succeeds. Computation must wait for both results. Sending the notification may depend on saving the result succeeding.

Task parallelism helps utilize wait times and independent resources. However, it requires rules for handling when a branch fails, times out, or is cancelled.

## 4. Pipeline parallelism

### 4.1. Core idea

A pipeline splits a workflow into ordered **stages**. Each stage performs one part of the work and passes its output to the next stage. Once the pipeline is filled, multiple different inputs can be processed concurrently at different stages.

Example data processing workflow:

1. Receive input.
2. Decode.
3. Transform.
4. Write output.

~~~text
Input 1 ─► [Receive] ─► [Decode] ─► [Transform] ─► [Write]
Input 2             └─► [Receive] ─► [Decode] ─► [Transform] ─► [Write]
Input 3                           └─► [Receive] ─► [Decode] ─► [Transform] ─► [Write]
~~~

The diagram shows that when the first stage processes Input 3, downstream stages can be processing Input 2 and Input 1. Different inputs progress through stages simultaneously.

### 4.2. How does a pipeline differ from task parallelism?

A pipeline also consists of multiple tasks, but they are organized into **repeated ordered stages**. Each stage typically receives data from the previous stage and produces data for the next stage. Task parallelism is more general: tasks may not belong to the same processing chain and do not necessarily have a repeating stage structure.

Examples:

- Task parallelism: loading an image, querying access permissions, and reading configuration simultaneously.
- Pipeline parallelism: receiving each image, decoding, filtering, and saving; multiple images can be at different stages simultaneously.

A pipeline can be modeled as a task graph, but its emphasis is the flow of data through stages and overlapping processing across many items.

### 4.3. Stages, queues, and workers

A practical pipeline often places queues between stages. Queues decouple execution speeds and allow one stage to temporarily run faster than the next:

~~~text
Input
  │
  ▼
Stage A ──► Queue A-B ──► Stage B
                              │
                              ▼
                         Queue B-C
                              │
                              ▼
                           Stage C
~~~

Each stage can have one worker or a pool of workers. Queues can be bounded in capacity to prevent a fast producer stage from causing unbounded memory growth.

### 4.4. Throughput and latency

Two key pipeline metrics:

- **Latency:** the time it takes a single item to travel from the start of the pipeline to completion.
- **Throughput:** the number of items completed per unit of time.

Once the pipeline is full, throughput is typically limited by the slowest stage or a contended shared resource. If stages run sequentially on the same worker, a pipeline does not create parallelism on its own; overlapping execution across multiple workers or suitable hardware is required.

For example, three stages with processing times of 2 ms, 5 ms, and 3 ms respectively:

| Metric | Ideal Estimate |
|---|---:|
| Latency for one item through all three stages | 2 + 5 + 3 = 10 ms |
| Completion interval when pipeline is full | About 5 ms/item |
| Maximum throughput by slowest stage | About 1 item / 5 ms |

This estimate assumes stages can run independently in parallel, without significant resource contention or queue transfer overhead. Real-world times can be higher.

### 4.5. Balancing stages

If one stage is much slower, the queue before that stage can grow and other stages may sit idle. Remedies include:

- Optimizing the algorithm of the slow stage.
- Increasing the worker count for that stage if work inside the stage can be parallelized.
- Splitting the stage into smaller steps.
- Rate-limiting the input stage.
- Offloading part of the work to other hardware or services if appropriate.

Adding workers to a stage cannot bypass the limit of a shared resource. For example, many workers reading from the same fixed-bandwidth device may only increase contention.

### 4.6. Backpressure between stages

If Stage A produces items faster than Stage B processes them, Queue A-B will grow. **Backpressure** sends a signal upstream so Stage A slows down, pauses, or rejects new data.

Backpressure helps bound memory and keep latency under control. A pipeline without queue bounds can accumulate many waiting items, increasing memory footprint and causing stale data to lose value before it is processed.

## 5. Comparing the three models

| Criterion | Data parallelism | Task parallelism | Pipeline parallelism |
|---|---|---|---|
| How it splits | Splits data into partitions | Splits into distinct tasks | Splits workflow into stages |
| Work of each unit | Usually the same operation | Can be different | Each stage has its own responsibility |
| Primary relationship | Partitions are usually independent or loosely coupled | Dependencies between tasks | Stage ordering and data flow |
| Result mechanism | Merge or reduce partition results | Join or await dependencies | Output of one stage becomes input to the next |
| Common bottlenecks | Partition imbalance, memory bandwidth | Critical path, tasks too small, or dependencies | Slowest stage, inter-stage queues |
| Example | Filtering image tiles | Reading data and loading config in parallel | Decoding, processing, and writing many messages |

### 5.1. Quick identification guide

- If a repeated operation runs across many pieces of data, think of data parallelism.
- If there are multiple distinct activities that can run independently, think of task parallelism.
- If data flows through sequential processing steps and multiple items can occupy different steps simultaneously, think of pipeline parallelism.

### 5.2. They can be combined

A video processing pipeline might have:

- A decoding stage processing multiple frames via data parallelism.
- An analysis stage running multiple different tasks via task parallelism.
- Receive, decode, analyze, and encode stages overlapping via pipeline parallelism.

Therefore, treat the three models as perspectives on work decomposition rather than three separate runtime types.

## 6. Dependencies, synchronization, and correctness

### 6.1. Only parallelize when dependencies permit

Two pieces of work can only safely run in parallel if there are no unsatisfied dependencies between them or a synchronization mechanism protects that dependency.

Common dependency types:

- **Data dependency:** a later task needs data produced by an earlier task.
- **Control dependency:** executing a branch depends on a prior condition's outcome.
- **Resource dependency:** multiple tasks need the same lock, device, or connection limit.
- **Ordering dependency:** operations must occur in a business-defined order.

Ignoring dependencies can produce wrong results even if every task finishes.

### 6.2. Read-after-write and write conflicts

Suppose two tasks both update a total variable:

~~~text
Task A: total = total + partial_A
Task B: total = total + partial_B
~~~

If the read-add-write operation is not atomic and unsynchronized, the two tasks can overwrite each other's results. This is a data race or lost update depending on the memory model and implementation.

Remedies:

- Use a separate local total per partition, then reduce.
- Use an atomic operation if the update operation permits it.
- Use a lock to protect the update region.
- Partition ownership so each data region has only one writer.

### 6.3. Barriers and joins

Data parallelism often needs an aggregation point when all partitions have finished. Task parallelism can use joins or dependency counters. Pipelines typically use queues and messages between stages instead of waiting for all items to finish before advancing.

Barriers are easy to reason about but can force fast workers to wait for slow workers. Inter-stage queues can reduce global waiting but require managing buffering and backpressure.

## 7. Aggregating results: reduction and deterministic output

### 7.1. Map and reduce

A common data parallelism pattern is:

- **Map:** apply a transformation to each piece of data.
- **Reduce:** combine the results of all parts into a single result.

~~~text
Data ──► Split into partitions
              │
       ┌──────┼──────┐
       ▼      ▼      ▼
     Map A  Map B  Map C
       │      │      │
       ▼      ▼      ▼
      R-A    R-B    R-C
       └──────┼──────┘
              ▼
            Reduce
              │
              ▼
        Final result
~~~

For example, when summing: each worker computes a local sum for its partition, then the local sums are combined. This reduces multiple workers updating a single shared total variable.

### 7.2. Reduction order can affect results

For integer addition within a non-overflowing range, grouping order usually does not change the result. With floating-point numbers, however, addition is not strictly associative due to rounding errors:

\[
(a+b)+c \neq a+(b+c)
\]

Thus, parallel reduction results can differ slightly from sequential calculation or vary depending on partitioning and aggregation order.

If reproducible results are required, you can:

- Use a fixed reduction order.
- Use an error-compensated summation algorithm.
- Choose numeric types or representations matching precision requirements.
- Specify an acceptable error tolerance instead of demanding bit-for-bit identity when the model does not guarantee it.

### 7.3. Pipelines and output ordering

In a pipeline, an earlier input item may move through stages slower than a later item. Consequently, results may complete out of input order.

If output order matters, the system can attach sequence numbers and use a reorder buffer to emit results in order. This buffer needs bounded capacity because one slow input item can stall many subsequent results.

## 8. Granularity and coordination overhead

### 8.1. Tasks too small

If each task performs only a few operations while the runtime must allocate the task, enqueue it, switch workers, and collect results, overhead can exceed actual work.

Remedies:

- Batch multiple elements together.
- Use vectorized loops inside a partition.
- Reuse workers and task structures.
- Spawn tasks only for units with sufficient work.

### 8.2. Tasks too large

Tasks that are too large can cause load imbalance and reduce responsiveness. If one worker receives a huge partition while others are idle, resources are underutilized.

Remedies:

- Split partitions smaller.
- Use dynamic queues or work stealing.
- Estimate work cost and partition by weight rather than element count alone.
- Use chunking: split into moderate-sized chunks for workers to pull incrementally.

### 8.3. Context switch and communication overhead

Parallelism can increase:

- Context switches or task switches.
- Data exchange between workers.
- Buffer copying or serialization.
- Synchronization and lock contention.
- Task creation, queue, and state retention overhead.
- Cache misses and data movement across NUMA nodes or devices.

Therefore, do not assume adding workers always speeds up a program. Measure useful work against coordination and communication costs.

## 9. Load balancing and scheduling

### 9.1. Static partitioning

The runtime or application divides work before execution starts. Each worker receives a fixed portion.

Pros:

- Low coordination overhead.
- Predictable data regions owned by each worker.
- Can improve locality.

Limitations:

- Hard to balance if part costs vary.
- Early-finishing workers may sit idle while others remain busy.

### 9.2. Dynamic scheduling

Workers pull the next piece of work from a queue upon completing the previous one. This adapts better when partition processing times vary.

The trade-off is extra queue, synchronization, and distribution overhead. If tasks are too small, this cost can be significant.

### 9.3. Work stealing

Idle workers steal tasks from other workers' queues. This mechanism is often useful for task graphs or workloads with uneven branches.

Work stealing helps utilize idle workers, but it does not eliminate dependencies, does not guarantee all tasks can run concurrently, and is not free with respect to locality.

### 9.4. Stage-level balancing in a pipeline

Pipelines need to monitor queue depth and processing rates per stage. If one stage is consistently slower, you can add workers or parallelize within that stage. However, check shared resources such as disk, network, memory, and GPUs.

## 10. Speedup limits and scalability

### 10.1. Amdahl's Law

If a portion of a program must run sequentially, that portion limits speedup when adding workers.

Let:

- \(S\) be the serial fraction of work.
- \(1-S\) be the parallelizable fraction.
- \(N\) be the number of processing units.

Ideal speedup under Amdahl's Law:

\[
\operatorname{Speedup}(N)
= \frac{1}{S+\frac{1-S}{N}}
\]

For example, if 20% of the work is serial and 80% is parallelizable, as worker count grows very large, the model's maximum speedup is:

\[
\frac{1}{0.2}=5
\]

In practice, overhead, resource contention, and imbalance can make actual speedup lower.

### 10.2. Gustafson's Law

When workload scales with the number of processing units, users can solve larger problems in a similar amount of time. One form of Gustafson's scaled speedup model is:

\[
\operatorname{ScaledSpeedup}(N)
= N-S(N-1)
\]

This model uses the serial fraction S observed during parallel execution and assumes the parallel portion scales with problem size. It complements Amdahl's perspective, but does not remove memory, bandwidth, or dependency limits.

### 10.3. Other limits

- **Memory bandwidth:** many workers reading/writing simultaneously can saturate RAM bandwidth.
- **I/O bandwidth:** a pipeline can be bottlenecked by disk or network.
- **Synchronization:** locks and barriers make workers wait on each other.
- **Communication:** exchanging data between partitions or nodes can be costly.
- **Load imbalance:** uneven distribution of work.
- **Critical path:** sequential dependencies cap completion time.
- **Resource contention:** contention on CPU, cache, GPU, connection pools, or devices.

## 11. Choosing the right model

| Workload Characteristic | Typical Suitable Model | Things to Watch |
|---|---|---|
| Same operation on many independent elements | Data parallelism | Partitioning, locality, reduce, memory bandwidth |
| Many distinct activities that can run independently | Task parallelism | Dependency graph, critical path, task granularity |
| Many items passing through the same sequence of steps | Pipeline parallelism | Stage balance, queues, backpressure, ordering |
| One stage has many independent items | Pipeline + data parallelism | Worker allocation within stages and resource limits |
| A workflow branches and then converges | Task parallelism / fork-join | Joins, branch failures, and result synchronization |
| Uneven work, hard to partition statically | Dynamic task scheduling | Queue overhead and work stealing |

### 11.1. Decision questions

1. Can data be split without frequent communication?
2. Are there many independent activities or just one repeated operation?
3. Does the workflow have clear stages with overlapping items?
4. Do results need to preserve input order?
5. Is there shared state or exclusive resources?
6. Is the cost per task large enough to amortize coordination overhead?
7. Is the bottleneck CPU, memory bandwidth, I/O, or dependencies?
8. Can work be reduced or the algorithm changed before adding workers?

## 12. Combined example: video processing

A video processing system might include:

~~~text
Video source
    │
    ▼
Stage 1: Receive frame
    │
    ▼
Frame queue
    │
    ▼
Stage 2: Decode frame
    │
    ▼
Stage 3: Analyze frame
    │
    ▼
Stage 4: Encode / write output
~~~

### 12.1. Pipeline parallelism

The receive, decode, analyze, and encode stages can process different frames at the same time. While frame 10 is being analyzed, frame 11 can be decoded and frame 12 can be received.

### 12.2. Data parallelism inside a stage

A large frame can be divided into tiles so multiple workers apply transformations or analyses across independent regions simultaneously. Tile results are then reassembled.

### 12.3. Task parallelism within a frame

Different analysis steps can run concurrently on the same frame—for example, motion detection and region-of-interest detection—if they have no unsatisfied dependencies.

### 12.4. Combining and managing results

The system needs to:

- Attach frame IDs or sequence numbers.
- Bound queues between stages to control memory.
- Define which frames can be dropped if late and which are mandatory.
- Synchronize when multiple branches produce results for one frame.
- Monitor which stage is the bottleneck.
- Cancel or clean up frame data when the pipeline stops or encounters an error.

This example shows how all three models can coexist in one runtime, complementing each other at different layers of the problem.

## 13. Common design mistakes

| Mistake | Consequence | What to Check |
|---|---|---|
| Partitions too small | High task/queue overhead | Increase batch or chunk size |
| Partitions too large | Imbalance, idle workers waiting | Split smaller or use dynamic scheduling |
| Multiple workers writing to the same total variable | Lost updates or data races | Local reduction, atomics, or locks |
| Ignoring dependencies between tasks | Reading unready data or wrong results | Explicit task graph and dependencies |
| One stage much slower than others | Queue before stage grows, throughput capped | Optimize or add workers at the bottleneck |
| Unbounded pipeline queues | Memory and latency grow continuously | Bounded queues and backpressure |
| Measuring only CPU utilization | Missing I/O, locks, or critical path | Measure queue wait, stage time, and resource usage |
| Assuming results always arrive in order | Business-order violations | Sequence numbers and reorder buffers |
| Floating-point reduction in varying order | Results drift due to rounding | Fixed reduction order or suitable algorithm |
| Adding workers without bound | CPU, cache, RAM, and I/O contention | Limit concurrency to resource capacity |

## 14. Observing and measuring parallel efficiency

Useful metrics:

| Metric | Meaning |
|---|---|
| Worker utilization | Fraction of time workers are actually doing work |
| Throughput | Items or tasks completed per unit of time |
| End-to-end latency | Time from input arrival to result |
| Queue depth | Number of items waiting between stages or workers |
| Queue wait time | Time work waits before being processed |
| Stage duration | Execution time of each stage |
| Load imbalance | Variance in time or work count across workers |
| Synchronization wait | Time spent waiting on locks, barriers, or joins |
| Communication cost | Time spent exchanging or copying data |
| Speedup | Ratio of sequential time to parallel time |
| Efficiency | Speedup divided by the number of processing units |

Speedup and efficiency must be measured at the same problem scale for direct comparisons. If worker count increases without throughput increasing, find the bottleneck instead of continuing to raise concurrency.

### 14.1. Distinguishing throughput and latency

A pipeline can increase throughput by having multiple items advance across different stages simultaneously, yet a single item's latency remains close to the sum of stage durations plus overhead. Thus, higher throughput does not necessarily make an individual request finish faster.

Task parallelism can reduce latency if independent branches run at the same time; data parallelism can reduce processing time for a large dataset if splitting and aggregation overhead is not too high.

## 15. Design principles

1. **Decompose according to the true structure of the work.** Choose data, task, or pipeline based on existing data, activities, and stages.
2. **Map dependencies before running in parallel.** Never execute a step before its required inputs or resources are ready.
3. **Choose appropriate granularity.** Avoid tasks that are too small and partitions that are too large.
4. **Minimize shared mutable state.** Prefer partition ownership, immutable data, or local results combined via reduction.
5. **Keep queues bounded.** Use backpressure to control rate and memory.
6. **Balance load at the right layer.** Data partitions, task queues, and pipeline stages balance differently.
7. **Define result ordering.** Use IDs and reordering if business logic requires order.
8. **Design for failures and cancellation.** A failed branch needs clear rules for stopping, retrying, or returning partial results.
9. **Measure bottlenecks before adding workers.** Distinguish CPU, memory bandwidth, I/O, synchronization, and critical path limits.
10. **Evaluate reproducibility.** If numeric results or output order must be stable, define explicit reduction and emission rules.

## 16. Self-check questions

**Question 1.** How does data parallelism divide work?

**Answer:** It splits a dataset into multiple parts and applies the same operation to those parts, then optionally merges or aggregates the results.

**Question 2.** How does task parallelism differ from data parallelism?

**Answer:** Task parallelism splits work into different activities or tasks that can progress independently; data parallelism applies the same processing rule across multiple data partitions.

**Question 3.** How does pipeline parallelism achieve parallelism?

**Answer:** By dividing a workflow into sequential stages, allowing multiple different inputs to be processed concurrently at different stages.

**Question 4.** Why must a task graph represent dependencies?

**Answer:** The scheduler should only run a task when its required inputs and preconditions are ready; missing dependencies can yield wrong results.

**Question 5.** What does the critical path limit?

**Answer:** It sets the lower bound on completion time imposed by the longest dependency chain; adding workers does not shorten a sequential branch that cannot be split further.

**Question 6.** In a pipeline, how does the slowest stage affect throughput?

**Answer:** When the pipeline is full, the slowest stage typically caps the throughput of the entire pipeline, unless a shared resource creates another bottleneck.

**Question 7.** Why must queues between stages be bounded?

**Answer:** To prevent a faster producer stage from accumulating unbounded waiting items, increasing memory and latency; backpressure helps regulate speed.

**Question 8.** What kind of contention does map-reduce help reduce?

**Answer:** Each partition can compute a local result and then reduce, avoiding many workers updating a single shared total variable simultaneously.

**Question 9.** Why can floating-point reduction results differ when run in parallel?

**Answer:** Floating-point operations have rounding errors and addition is not strictly associative; grouping/aggregation order can change the result.

**Question 10.** Does high pipeline throughput mean low latency for each item?

**Answer:** Not necessarily. A pipeline increases completed items over time by overlapping stages; an individual item's latency still depends on total time spent traversing stages and queues.

## 17. Summary of mental model

**Data parallelism** splits data into partitions and applies the same operation to each part. **Task parallelism** splits work into distinct activities that can run concurrently when dependencies permit. **Pipeline parallelism** splits a workflow into sequential stages so multiple inputs are processed overlappingly at different stages.

All three models can be combined in the same program. Effectiveness depends on granularity, dependencies, critical path, load balance, locality, bandwidth, synchronization, and coordination overhead. Pipelines typically target throughput; data parallelism can speed up large dataset processing; task parallelism can shorten execution time when independent branches run simultaneously.

To pick the right model, look at the structure of the work first, then identify shared data and resources, synchronization points, result aggregation, and failure handling. This is how the runtime of programs and software in general harnesses parallelism while preserving correctness.
