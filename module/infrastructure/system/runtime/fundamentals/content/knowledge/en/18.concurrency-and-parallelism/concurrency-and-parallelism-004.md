# Tasks, Jobs, and Partitioning Units of Work

## 1. Why split a job into multiple units?

A program often must complete many operations to produce a single result: reading data, validating input, computing, querying external services, writing outputs, and updating state. Some operations are independent and can execute concurrently; some must wait for results from earlier steps; some can be split into smaller parts to run across multiple CPU cores or workers.

To coordinate that work, runtimes and applications typically represent work as **tasks**, **jobs**, or **work items**. These logical units are placed into queues, linked with dependencies, and distributed to workers or processing devices. A worker may be an OS thread, process, coroutine scheduler, GPU execution unit, or a worker on another machine.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **RUNTIME_FUNDAMENTALS** module, examining the runtime of programs and software in general, independent of any programming language. The focus is on how to decompose work, choose unit sizes, identify dependencies, distribute work to processing units, and balance parallelism against coordination overhead.

| Term | General Meaning |
|---|---|
| **Work / workload** | The work or total volume of work to be completed |
| **Job** | A business-level or orchestration-level unit of work; may consist of many tasks |
| **Task** | A logical unit of execution with state, inputs, outputs, and a lifecycle |
| **Work item** | A piece of work placed into a queue for a worker to pick up and process |
| **Worker** | A component that executes tasks; often an OS thread, process, or worker service |
| **Execution unit** | The unit actually granted processing resources, e.g., a thread or GPU lane |
| **Scheduler** | The component selecting which task a worker runs and when |
| **Partitioning** | Dividing data or work into parts that can be processed separately |
| **Granularity** | How large or small each task or work item is |
| **Dependency** | A relationship indicating a task needs a result/state from another task |

The names **job, task, and work item do not have a single uniform definition across all runtimes**. One system calls a request a job while another calls it a task; what matters is identifying which unit is schedulable, which contains multiple steps, and which workers pull for execution.

## 2. Distinguishing logical work from execution units

A task does not necessarily map 1:1 to a thread. A task describes **what needs to be done**; a worker or execution unit describes **where and by what means it is executed**.

| Component | Question Answered | Example |
|---|---|---|
| **Job** | What is the overall work objective? | Processing an order |
| **Task** | Which logical step needs to run? | Checking inventory, calculating fees, sending notification |
| **Work item** | Which concrete piece of work will a worker pick up? | Processing a batch of 100 records |
| **Worker** | Who claims and executes the work? | A worker thread in a pool |
| **Execution unit** | Which resource executes instructions? | A CPU core running an OS thread |

~~~mermaid
flowchart TD
    J["Job: process a data batch"] --> T1["Task: read and validate"]
    J --> T2["Task: transform data"]
    J --> T3["Task: aggregate results"]
    T1 --> Q["Work queue"]
    T2 --> Q
    T3 --> Q
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 --> E1["OS thread / execution unit"]
    W2 --> E2["OS thread / execution unit"]
~~~

The diagram illustrates just one organizational pattern. In practice, tasks may be executed directly on workers by the runtime, a task may spawn additional work items, or one worker may process many tasks sequentially. A task can also wait for I/O without holding a worker thread if the runtime supports asynchronous execution.

### 2.1. Tasks have their own lifecycle

A task typically carries metadata such as:

- An identifier or handle.
- Required inputs and context.
- State: created, ready, running, waiting, completed, failed, or cancelled.
- Dependencies to wait on.
- Result or error.
- Timeout, retry, and cancellation rules if applicable.

Not every task needs to store all of this information. A simple work item might just be a pair of data and a handler function; an asynchronous task may need continuations, promises/futures, and longer-lived metadata.

### 2.2. Tasks can be lighter than threads

A runtime can manage thousands or millions of logical tasks on a much smaller pool of OS worker threads. A task only occupies a worker when actively running; when waiting for I/O or dependencies, it can suspend so the worker handles other work. Thus, you should not assume each task requires its own OS thread.

## 3. Work decomposition: split by work or split by data?

There are multiple ways to split a workload. The choice depends on work structure, data, dependencies, and performance goals.

### 3.1. Task parallelism: split by work

**Task parallelism** splits a program into different kinds of work that can run concurrently:

- One task reads data.
- One task decodes data.
- One task computes.
- One task writes results.

Tasks may operate on different data portions or interact with a single data stream across different steps.

~~~mermaid
flowchart LR
    A["Read data"] --> B["Decode"]
    C["Load metadata"] --> D["Validate"]
    B --> E["Compute"]
    D --> E
    E --> F["Write output"]
~~~

Task parallelism fits when work has distinct steps or functional branches. Dependencies must be identified to avoid running a step before its input data is ready.

### 3.2. Data parallelism: split by data

**Data parallelism** applies the same operation to multiple independent portions of data:

~~~text
Input: [D0, D1, D2, D3, D4, D5, D6, D7]

Worker 1: process [D0, D1]
Worker 2: process [D2, D3]
Worker 3: process [D4, D5]
Worker 4: process [D6, D7]
~~~

This model often suits tiled image processing, vector computation, record analysis, block encryption, or batch processing. If data portions are independent and the transformation is identical, splitting the data can be straightforward.

### 3.3. Pipeline parallelism: split by stage

A pipeline splits work into stages. Each stage processes an item and passes the result to the next stage:

~~~mermaid
flowchart LR
    A["Input queue"] --> B["Stage 1<br/>Parse"]
    B --> C["Stage 2<br/>Transform"]
    C --> D["Stage 3<br/>Persist"]
    D --> E["Output"]
~~~

In a pipeline, multiple stages can process different items at the same time. For example, Stage 1 is reading item 5, Stage 2 is transforming item 4, and Stage 3 is persisting item 3. Throughput depends on the capacity of the slowest stage and how queues between stages are bounded.

### 3.4. Hybrid models

A job can combine multiple decomposition approaches:

- Split data into partitions.
- Each partition comprises multiple tasks.
- Tasks flow through a multi-stage pipeline.
- One stage splits further into parallel subtasks.

Do not subdivide at every layer if doing so creates excessive queues, dependencies, and overhead. Each layer of decomposition needs a clear justification.

## 4. Determining which tasks can run independently

Splitting work only helps when relationships between parts are understood. Two tasks can run concurrently if neither depends on an unready result from the other and they do not create unprotected resource conflicts.

### 4.1. Data dependencies

Task B needs a result from Task A:

~~~mermaid
flowchart LR
    A["Task A: read and parse"] --> B["Task B: compute"]
    B --> C["Task C: store result"]
~~~

B cannot begin the data-dependent computation until A provides a valid result. Dependencies must be explicitly modeled rather than throwing all tasks into a queue and hoping execution order works out.

### 4.2. Independent tasks

~~~mermaid
flowchart TD
    A["Input"] --> B["Task A"]
    A --> C["Task B"]
    A --> D["Task C"]
    B --> E["Combine"]
    C --> E
    D --> E
~~~

If B, C, and D only read immutable input and write results into separate regions, they can run concurrently. Once all three finish, the `Combine` task aggregates the results.

### 4.3. Dependencies through shared resources

Two tasks may have no input data dependency yet still conflict if both write to the same file, update the same counter, or mutate the same object. In such cases, you need to:

- Partition write regions so each task owns separate data.
- Use locks or atomic operations.
- Pass data through queues/messages instead of writing directly to the same region.
- Collect separate results and merge them in a single step.
- Serialize operations that cannot run concurrently.

**Tasks that are independent in business logic are not necessarily independent in memory or resources.**

## 5. Dependency graphs and critical path

### 5.1. Directed acyclic graph (DAG)

A group of tasks with dependencies can be represented as a **directed acyclic graph (DAG)**. Each node is a task; directed edges indicate that the target task requires the source task to complete or supply data first.

~~~mermaid
flowchart TD
    A["A: Load"] --> C["C: Transform"]
    B["B: Read config"] --> C
    C --> D["D: Validate"]
    C --> E["E: Calculate"]
    D --> F["F: Commit"]
    E --> F
~~~

In this example, A and B can run concurrently. C must wait for both A and B. D and E can run concurrently after C. F must wait for both D and E.

### 5.2. Critical path

The **critical path** is the dependency chain with the longest total execution time, determining the earliest completion time of the job under a model without resource limits beyond those dependencies.

If Task A takes 4 ms, B takes 6 ms, C takes 5 ms, and D must wait for A/B before running, total time is not merely the sum of all tasks; independent branches can overlap in time. The longest branch determines when downstream steps can begin.

### 5.3. More workers cannot bypass dependencies

Increasing worker count cannot run Task C before inputs from A and B are ready. If the critical path is long, adding workers only helps parallel branches; shortening total completion time requires optimizing steps on the critical path itself or legitimately altering dependencies.

## 6. Granularity: large tasks or small tasks?

**Granularity** describes the amount of useful work inside each task. Small tasks create flexible distribution opportunities; large tasks reduce scheduling and management frequency.

### 6.1. Tasks too small

If a task performs only a few operations yet pays the cost of task allocation, queueing, context switching, and result collection, overhead can exceed useful work.

For example, splitting a 1 ms computation into 10,000 tasks—each doing roughly 0.1 microseconds of work—can cause the runtime to spend most of its time scheduling rather than computing.

### 6.2. Tasks too large

Tasks that are too large can:

- Occupy workers for a long time and reduce load-balancing opportunities.
- Create stragglers if one partition contains harder data than others.
- Be difficult to cancel or reprioritize mid-flight.
- Reduce worker utilization when fewer tasks exist than cores.
- Increase latency for smaller jobs waiting behind a large task.

### 6.3. A simple mental formula

Suppose each task has `g` units of useful work and average coordination cost `s`. The overhead ratio can be pictured as:

\[
overhead\ ratio \approx \frac{s}{g+s}
\]

When `g` is too small relative to `s`, overhead dominates. When `g` is too large, workers cannot easily redistribute work and balance load. The goal is choosing granularity large enough to amortize overhead yet small enough for flexible distribution.

### 6.4. Choosing granularity by workload

| Characteristic | Consideration |
|---|---|
| Very short, uniform work | Group multiple items into batches/chunks |
| Long work with varying durations | Split smaller for load balancing |
| Multi-level dependencies | Keep tasks at units with clear outputs and representable dependencies |
| High-latency I/O | A task can represent an async operation; bound concurrency |
| CPU-bound needing locality | Chunks large enough for contiguous data to run on the same worker |
| Fast cancellation requirement | Avoid overly long tasks without cancellation checkpoints |

## 7. Chunking: grouping multiple elements into one work item

When processing arrays or batches, data can be divided into **chunks**:

~~~text
N = 1000 records
chunk_size = 100

work items:
    [0..99]
    [100..199]
    [200..299]
    ...
    [900..999]
~~~

Each worker pulls a chunk and processes its elements sequentially. This reduces enqueue/dequeue operations compared to creating one task per record.

### 7.1. Fixed chunks

Fixed chunks make offsets easy to calculate and manage. They work well when per-element cost is roughly uniform. If data difficulty varies unevenly, one chunk may take far longer than others and become a straggler.

### 7.2. Dynamic chunks

With dynamic chunks, workers pull the next chunk upon finishing the current one. This balances load when item durations vary, but adds queue access overhead and can degrade locality if chunks are too small.

### 7.3. Adaptive or guided scheduling

Some schedulers start with large chunks and shrink chunk sizes as remaining work decreases. This reduces overhead at the start of a loop and improves load balance near the end. Chunk-shrinking rules depend on the runtime/library.

## 8. Work distribution: static and dynamic scheduling

### 8.1. Static scheduling

With **static scheduling**, work is split and assigned to workers beforehand:

~~~text
Worker 1: items 0..249
Worker 2: items 250..499
Worker 3: items 500..749
Worker 4: items 750..999
~~~

Pros:

- Low runtime queue overhead.
- Can preserve good locality since workers process stable data regions.
- Predictable when per-item durations are uniform.
- Can support deterministic partitioning.

Limitations:

- If per-item durations vary, fast workers sit idle while others remain busy.
- Hard to adapt if load changes at runtime.
- An unusually heavy partition can prolong the entire job.

### 8.2. Dynamic scheduling

With **dynamic scheduling**, work items are placed in a shared queue or distributed queues; workers pull work when ready:

~~~mermaid
flowchart TD
    P["Producer creates work items"] --> Q["Work queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    W1 --> Q
    W2 --> Q
    W3 --> Q
~~~

Dynamic scheduling adapts well when task durations vary. In return, the queue can become a contention point, execution order is less predictable, and data may be processed by a worker far from its original memory region.

### 8.3. Comparison

| Criterion | Static | Dynamic |
|---|---|---|
| Assignment | Before running or by fixed partitions | When a worker becomes ready |
| Scheduling overhead | Usually low | Usually higher due to queues/coordination |
| Load balance | Good if workload is uniform | Adapts better to uneven workloads |
| Locality | Easier to keep fixed data regions | Work may migrate between workers |
| Predictability | Usually more predictable | Completion order varies more |
| Suitable for | Uniform loops, steady batches | Tasks with varying durations or changing load |

No single choice is best for every problem. Some runtimes support hybrid approaches: static partitioning across large regions, then dynamic scheduling within each region.

## 9. Work stealing and load balancing

### 9.1. The work-stealing idea

In a multi-worker runtime, each worker can have its own task queue. When a worker runs out of work, it **steals** a task from another worker's queue instead of idling globally.

~~~mermaid
flowchart TD
    Q1["Worker 1 Queue: A, B, C"] --> W1["Worker 1"]
    Q2["Worker 2 Queue: D"] --> W2["Worker 2"]
    Q3["Worker 3 Queue: empty"] --> W3["Worker 3"]
    W3 -. "steal task" .-> Q1
    W3 --> R["Execute stolen task"]
~~~

Work stealing can reduce worker idle time when tasks are spawned unevenly or have branching structures. Many runtimes use deques so owners and thieves access tasks from opposite ends, though details depend on the implementation.

### 9.2. Why is work stealing not free?

- Workers must inspect other workers' queues.
- Steal operations require synchronization or suitable lock-free algorithms.
- Tasks may run on a different core, reducing cache/NUMA locality.
- Empty queues or high contention increase overhead.
- Some tasks have affinity or state that cannot be migrated arbitrarily.

### 9.3. Load balancing

**Load balancing** distributes work so workers carry appropriate loads, reducing scenarios where one worker stays busy long while others sit idle. It may rely on queue length, estimated duration, task counts, data locality, or runtime feedback.

Perfect load balancing is usually unattainable if task durations are unknown upfront, dependencies are complex, or resources differ. The goal is reducing stragglers and idle time without creating excessive coordination cost.

## 10. Worker count and concurrency levels

The number of tasks can exceed the number of workers. The scheduler holds tasks in queues and only a subset execute concurrently.

### 10.1. CPU-bound workloads

For compute-heavy work, parallel worker count is typically sized around available CPU cores and contention with other workloads. Creating too many CPU-bound workers causes CPU contention, increases context switches, and can hurt cache locality.

Setting workers equal to cores is a reasonable starting point to test, not a rigid rule. Consider SMT/hyper-threading, container quotas, CPU affinity, NUMA, blocking time, and other co-located processes.

### 10.2. I/O-bound workloads

For work that frequently waits on network or storage, the number of live tasks can far exceed CPU worker count. An async runtime can suspend waiting tasks so workers continue other work.

However, creating unbounded tasks can still exhaust memory, sockets, file descriptors, connection pools, or queues. Concurrency must be bounded by resource capacity, not just core count.

### 10.3. Distinguishing three counts

| Count | Meaning |
|---|---|
| **Total tasks** | Total number of tasks created or currently managed |
| **Runnable tasks** | Tasks ready to run that may be waiting for a worker |
| **Active workers** | Workers currently executing work |

A system with 100,000 tasks and only 32 workers does not mean 100,000 tasks are running in parallel. At any given instant, actually executing tasks are bounded by workers and processing resources.

## 11. Bounded queues, backpressure, and admission control

### 11.1. The unbounded queue problem

If producers generate work items faster than workers process them, queues grow continuously. That can lead to:

- Growing memory retaining inputs and task metadata.
- Longer wait times before processing begins.
- Stale requests occupying resources while new requests keep arriving.
- Exhaustion of connections, file descriptors, or buffers.
- Cascading failure under overload.

### 11.2. Bounded queues

A **bounded queue** caps the number of work items or total capacity allowed to wait. When the queue is full, producers must wait, reject, slow down, or apply an eviction policy.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded work queue"]
    Q --> W["Worker pool"]
    Q -->| "Queue full" | B["Backpressure / reject / wait"]
    B --> P
~~~

### 11.3. Backpressure

**Backpressure** signals that downstream cannot keep up, asking upstream to slow down or stop sending more work. It can be implemented by:

- Blocking the producer when the queue is full.
- Returning an error/429 or requesting a retry later.
- Lowering the number of concurrently accepted requests.
- Throttling read rates from the data source.
- Using credits/tokens to limit in-flight items.
- Coalescing or dropping old items if semantics allow.

### 11.4. Admission control

**Admission control** decides whether to accept additional jobs based on resources and service objectives. A system can reject requests early when worker pools, queues, or downstream dependencies are overloaded, rather than accepting every request and letting them wait indefinitely.

Queue bounds and concurrency limits are not merely performance tuning; they protect the system from accepting more work than it can complete.

## 12. Load balancing when per-task cost varies

Some workloads exhibit data skew: most items process quickly while a few take much longer. Splitting item counts evenly does not guarantee equal work volume.

Example:

~~~text
Partition A: 100 items × 1 ms  = 100 ms
Partition B: 100 items × 1 ms  = 100 ms
Partition C: 100 items × 8 ms  = 800 ms
Partition D: 100 items × 1 ms  = 100 ms
~~~

If each partition is pinned to one worker, Worker C becomes a straggler. Other workers finish early and wait.

Approaches:

- Split into smaller chunks for dynamic worker pulling.
- Estimate cost and allocate partitions by total weight instead of item count.
- Isolate heavy items into separate tasks.
- Use work stealing.
- Set timeouts or limits for certain task types.
- Track actual processing times to adjust partitioning on subsequent batches.

Splitting too small increases queue overhead and can hurt locality. Choose granularity based on duration distribution, not just the mean.

## 13. Locality, affinity, and data moving with tasks

A task does not only consume CPU; it also accesses data, caches, NUMA memory, files, sockets, and other resources. Moving a task to another worker may balance CPU load while forcing remote data access or cache reloads.

### 13.1. Data locality

**Data locality** is how close execution is to the data it needs to access. It can be improved by:

- Partitioning data and binding tasks to partitions.
- Keeping tasks near the worker that loaded or generated the data.
- Using batches to reuse cache contents.
- Avoiding unnecessary copies of large data.
- Moving computation to where data resides when supported by distributed systems.

### 13.2. Affinity

**Affinity** is a constraint or hint keeping a task/thread on a particular worker, core, NUMA node, or machine. Affinity can improve locality, but overly rigid affinity reduces load-balancing flexibility.

For example, a task holding large state in Worker 1's cache may run better staying on Worker 1. However, if Worker 1 is overloaded while Worker 2 is idle, enforcing affinity can prolong total completion time.

### 13.3. Task migration

Migrating a task between workers may require transferring state, context, and associated data. For lightweight tasks, the cost may be small; for tasks holding large data or thread affinity, the cost can be substantial. A runtime may only allow migration at safe suspend/resume points.

## 14. Synchronization and shared state across tasks

Splitting work does not automatically make data safe when multiple tasks run together.

### 14.1. Partitioning write ownership

A scalable design often has each task write to its own separate data region, followed by an aggregation step:

~~~text
Worker 1 → result[0]
Worker 2 → result[1]
Worker 3 → result[2]

Combine task:
    read result[0..2]
    produce final output
~~~

This avoids concurrent writes to a shared variable. You must ensure the combine step runs only after all child tasks complete.

### 14.2. Shared mutable state

If multiple tasks update the same object, locks, atomic operations, transactional updates, or equivalent synchronization mechanisms are needed. A shared counter can become a contention point; a shared map may need locking or key-level partitioning.

### 14.3. Message passing

Instead of sharing pointers to mutable data, tasks can send messages containing data or ownership to other tasks. Message passing clarifies responsibility boundaries, though queues, copy/serialization, ordering, and backpressure must still be handled.

### 14.4. Deterministic reduction

When aggregating parallel results, addition or combination order can change. With floating-point numbers, addition is not strictly associative due to rounding; results can differ slightly across execution schedules. If exact reproducibility is required, define a deterministic reduction order or use a suitable algorithm.

## 15. Task lifecycle: creation, execution, waiting, and completion

A task can transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready: Enqueued
    Ready --> Running: Worker claims task
    Running --> Waiting: Wait for dependency / I/O
    Waiting --> Ready: Condition satisfied
    Running --> Completed: Success
    Running --> Failed: Error
    Ready --> Cancelled: Cancelled before running
    Waiting --> Cancelled: Cancelled while waiting
    Running --> CancelRequested: Cancellation requested
    CancelRequested --> Cancelled: Task cooperates and stops
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

This is a general model; not every runtime exposes all states or allows immediate cancellation of running tasks.

### 15.1. Completion and results

A task can return results directly, via future/promise, message, or by updating a synchronized result slot. The parent task or subsequent step must know when the result is ready.

### 15.2. Failure propagation

If a child task fails, the system must define:

- Does the parent job fail immediately or wait for other tasks?
- Should it retry, and how many times?
- Which tasks need rollback or cleanup?
- Are partial results preserved?
- Is the error delivered to the caller or a dead-letter queue?

Retries are safe only when operations are idempotent or protected against duplicate execution. Do not endlessly retry permanently failing work or work overloading a dependency.

### 15.3. Cancellation

Cancellation can be cooperative: tasks check for stop signals at safe points, finish up, and release resources. A long CPU-bound task without checkpoints may not respond promptly to cancellation.

If a task has already sent requests to an external system, cancelling the task does not necessarily undo that effect. Distinguish cancelling waiting for a result from undoing downstream side effects.

## 16. Nested tasks and worker starvation risk

A task can spawn child tasks and wait for them to finish. If all workers are running parent tasks and each parent blocks waiting for child tasks in the same pool, no free workers remain to execute the child tasks. This is a form of **thread pool starvation** or structural deadlock.

~~~text
Worker 1 runs Parent A → waits for Child A
Worker 2 runs Parent B → waits for Child B
Queue: Child A, Child B

No workers remain to run child tasks.
~~~

Ways to avoid this:

- Use async await / non-blocking waits so parents do not hold workers while waiting.
- Use a scheduler supporting work-first/help-join where waiting workers help run child tasks.
- Avoid blocking worker pools with uncontrolled blocking operations.
- Separate pools for blocking vs. CPU-bound work when appropriate.
- Limit nesting depth or child task counts.

Not all nested tasks are dangerous; the hazard occurs when a worker is held while waiting for a task that needs that exact same pool to run.

## 17. Example: partitioned batch data processing

Suppose a service needs to analyze 1 million records. Each record is parsed, validated, and scored; then results are aggregated.

### 17.1. Splitting the work

~~~text
Job: analyze_dataset
    Task 1: load metadata
    Task 2: create partitions
    Task 3..N: process each partition
    Final task: aggregate results
~~~

If each partition has 10,000 records, there are about 100 work items. A worker pool might have 8 workers; each worker pulls the next task upon finishing its current chunk.

### 17.2. Processing DAG

~~~mermaid
flowchart TD
    A["Load metadata"] --> B["Partition 1"]
    A --> C["Partition 2"]
    A --> D["Partition N"]
    B --> E["Aggregate"]
    C --> E
    D --> E
    E --> F["Persist summary"]
~~~

In implementation, partitions can be created once metadata is ready; they are enqueued and run in parallel. Aggregation runs only once all required partitions finish.

### 17.3. Choosing chunk size

- Chunks too small fill the queue with items and increase overhead.
- Chunks too large keep workers busy longer and balance poorly on skewed data.
- Moderate chunks amortize overhead while leaving enough work items for workers to pull.
- Dynamic scheduling helps when per-record cost varies.

Measure per-chunk processing time, queue wait time, worker utilization, and p95/p99 to tune chunk size.

## 18. Example: request-processing service with pipeline and backpressure

A request-handling service may have a pipeline:

1. Receive and validate request.
2. Read data from storage or another service.
3. Perform computation.
4. Write result.
5. Return response.

~~~mermaid
flowchart LR
    I["Incoming requests"] --> Q1["Bounded input queue"]
    Q1 --> P["Parse / validate workers"]
    P --> Q2["Bounded processing queue"]
    Q2 --> C["Compute workers"]
    C --> Q3["Persistence queue"]
    Q3 --> S["Storage workers"]
    S --> O["Response / completion"]
    Q1 -. "full" .-> B["Backpressure / reject"]
    Q2 -. "full" .-> B
    Q3 -. "full" .-> B
~~~

Each stage has different processing capacity. If storage slows down, the queue before storage grows. Without queue limits, the entire system can retain excessive requests and intermediate data. Bounded queues propagate backpressure upstream.

Tasks performing I/O can suspend instead of holding workers during wait times; compute stages typically need CPU workers. Separating pools or bounding concurrency per work type keeps one stage from exhausting another stage's workers.

## 19. Measuring work-partitioning effectiveness

Partitioning cannot be evaluated solely by worker count or task count. Measure execution time, wait time, and coordination overhead.

| Metric | Meaning |
|---|---|
| **Task count / task creation rate** | How many tasks exist and how fast they are created |
| **Queue depth** | How many work items are waiting |
| **Queue wait time** | How long tasks wait before a worker claims them |
| **Task execution time** | Time a worker spends executing the work |
| **Worker utilization** | How busy vs. idle workers are |
| **Load skew / straggler time** | Time variance across partitions |
| **Throughput** | Jobs/requests/items completed per unit of time |
| **Latency p50/p95/p99** | Typical latency and distribution tail |
| **Scheduling overhead** | Cost to create, enqueue, dispatch, synchronize, and complete tasks |
| **Memory per task** | Memory held by task metadata, inputs, and state |
| **Cancellation/retry rate** | Frequency of cancelled or retried tasks |

### 19.1. Signs to investigate

- Queue grows continuously: producer outpaces consumer or downstream is bottlenecked.
- Workers idle while tasks wait: possible dependency, affinity, or scheduler bottleneck.
- One worker runs much longer: partition skew or straggler.
- Task count grows without throughput growing: granularity too small, contention, or saturated resource.
- Low CPU yet high latency: slow I/O, locks, queues, or dependencies.
- High CPU and rising context switches: oversubscription or tasks too small.
- Memory grows with queue depth: work items retain large inputs/results or queues are unbounded.

### 19.2. Optimization workflow

1. Define goals: throughput, latency, deadline, cost, or fairness.
2. Measure baseline on a representative workload.
3. Identify dependencies and the critical path.
4. Measure the distribution of task durations, not just averages.
5. Experiment with different granularities/chunk sizes and worker counts.
6. Compare static/dynamic scheduling and locality.
7. Check queue depth, memory footprint, and backpressure.
8. Verify output correctness when tasks run in different orders or are retried/cancelled.

## 20. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Every task is a thread." | A task is a logical unit; many tasks can run on one worker thread. |
| "More tasks means more parallelism." | Task count can be huge; actual concurrency is bounded by workers and resources. |
| "Equal item counts means balanced load." | Per-item cost can vary; check execution times and stragglers. |
| "Smaller tasks always utilize CPU better." | Tasks too small let scheduling/queue overhead overwhelm useful work. |
| "Larger tasks are always more efficient." | Tasks too large hurt load balancing, cancellation, and responsiveness. |
| "Static scheduling is always faster than dynamic." | Static has lower overhead when load is uniform; dynamic excels when durations vary. |
| "Work stealing is free." | Stealing requires synchronization and can hurt locality. |
| "Adding workers always increases throughput." | Oversubscription, contention, and downstream bottlenecks can lower throughput. |
| "Business-independent tasks need no synchronization." | They can still write shared data or contend on resources. |
| "Async tasks automatically create parallelism." | Async helps wait efficiently; parallelism needs multiple execution units running simultaneously. |
| "Cancelling a task rolls back all effects." | Effects already sent to external systems may not be reversible. |
| "Larger queues protect better against overload." | Unbounded queues increase memory and latency; backpressure requires bounding pending work. |
| "Idle workers mean a poor scheduler." | There may be no ready tasks due to dependencies or I/O. |
| "Raising priority solves all stragglers." | Heavy tasks, dependencies, or skewed data need proper decomposition/balancing. |

## 21. How to think about tasks and partitioning units of work

~~~text
          WORKLOAD / JOB
                |
        WORK DECOMPOSITION
                |
      TASKS + DEPENDENCY DAG
                |
       CHOOSE GRANULARITY
         (task / chunk)
                |
        SCHEDULER / QUEUE
                |
     DISTRIBUTE TO WORKERS
                |
       CPU / I/O / GPU / NODE
                |
      RESULTS + ERROR/CANCEL
                |
        AGGREGATE / COMPLETE
~~~

Good design starts by defining **the work to complete**, decomposing it into tasks with clear inputs/outputs, expressing dependencies, choosing appropriate granularity, and distributing work to workers with attention to load and locality. Bounded queues, backpressure, cancellation, and failure handling keep the system stable as load fluctuates.

When evaluating a concurrency/parallelism model, ask **which logical unit is a task, which worker executes it, whether pieces of work are independent, whether task size fits, how the scheduler balances load, and how the system reacts when queues fill up or tasks fail**. Properly distinguishing job, task, work item, and execution unit organizes processing effectively without depending on a specific programming language.
