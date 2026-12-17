# Load Balancing Across Threads or Processors

## 1. Why Is Load Balancing Needed?

A program can generate many pieces of work and execute them concurrently across multiple threads or processors. If one thread must handle far too much work while another sits nearly idle, total completion time can be dictated by the busiest thread. Spare compute resources elsewhere go unused effectively.

**Load balancing** is distributing or adjusting work across execution units to utilize available capacity more efficiently. An execution unit can be a thread, worker, CPU core, logical processor, or another compute resource depending on system scope.

For instance, a service receives 1,000 requests. If all requests are fed into a single worker, the remaining workers sit idle while the first worker's queue keeps growing. If work is distributed appropriately, multiple workers can process requests in parallel and reduce wait times.

However, load balancing is not simply dividing the count of tasks equally. One task might take a few milliseconds while another takes several seconds; one core may be faster than another; migrating a task can lose cached data; and multiple workers operating concurrently may contend on locks or memory bandwidth. Therefore, the goal is to **improve overall efficiency while preserving correctness, resource limits, and responsiveness requirements**.

In the **RUNTIME_FUNDAMENTALS** module, runtime is understood as the mechanisms and services supporting the execution of **programs and software in general**, not tied to any single programming language. This lesson describes load-balancing principles at the runtime, operating system, and multiprocessor levels; exact algorithms depend on architecture and workload.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish scheduling from load balancing.
2. Explain static, dynamic, and hybrid work distribution.
3. Describe work sharing, work stealing, worker pools, and work queues.
4. Recognize the effects of affinity, caches, NUMA, and heterogeneous processors.
5. Distinguish CPU-bound and I/O-bound workloads and the impact of oversubscription.
6. Select metrics and balancing strategies suited for throughput, latency, fairness, and coordination cost.

## 2. Distinguishing Scheduling and Load Balancing

These two concepts are related yet answer different questions:

- **Scheduling:** decides which job or thread executes, when, and on which resource.
- **Load balancing:** distributes work so that load across execution units matches capacity and system goals.

A scheduler can schedule in the right priority order yet still leave load imbalanced. Conversely, a balancing mechanism can distribute work fairly evenly yet still rely on the scheduler to decide when each thread runs on a CPU.

### 2.1. Two Common Coordination Layers

In a multithreaded application, at least two layers may exist:

1. **Runtime or application:** distributes tasks across workers, processing threads, or queues.
2. **Operating system:** schedules runnable threads onto logical processors.

Example:

~~~text
Application tasks
          |
          v
Runtime distributes tasks
          |
     +----+----+
     v         v
  Worker A  Worker B
     |         |
     +----+----+
          |
          v
Runnable threads scheduled by the OS
          |
     +----+----+
     v         v
  CPU core 0 CPU core 1
~~~

The runtime can decide which task belongs to which worker. The OS decides which thread actually runs on which core at any moment. One layer can alter the conditions observed by the other.

### 2.2. Tasks, Threads, and Processors Are Not the Same Thing

| Concept | Role |
| --- | --- |
| **Task/job** | Unit of work the application wants to complete. |
| **Thread/worker** | Execution context capable of picking up and running work. |
| **Processor/core** | Hardware resource executing instructions; one core can support multiple hardware threads depending on architecture. |
| **Queue** | Where pending jobs wait to be picked up. |
| **Scheduler** | Component deciding execution order or placement. |

One task does not necessarily correspond to one thread. One worker can process many tasks sequentially; a single task can also be split into parts running across multiple workers if the algorithm allows.

## 3. What Does Load Balancing Optimize?

No single objective fits every system. One strategy may boost throughput while raising latency for certain requests; another may be fairer yet lower cache utilization.

Common objectives:

- **Throughput:** number of jobs completed per unit of time.
- **Latency:** time from when a job is received until completion.
- **Tail latency:** latency at the slow end of requests, often tracked via p95, p99, or other percentiles.
- **Utilization:** usage level of compute resources.
- **Fairness:** equity across workers, tasks, users, or work groups.
- **Responsiveness:** ability to react quickly to interactive or prioritized work.
- **Predictability:** ability to predict completion times and meet deadlines.
- **Efficiency:** useful work done relative to coordination, synchronization, and data-movement overhead.

### 3.1. Equal Task Counts Do Not Mean Equal Load

Suppose there are two workers and four tasks:

| Task | Estimated Duration |
| --- | ---: |
| A | 1 second |
| B | 1 second |
| C | 8 seconds |
| D | 8 seconds |

If A and B go to the first worker and C and D go to the second worker, each worker gets two tasks yet their time loads differ. The first worker finishes in about 2 seconds, while the second needs about 16 seconds if processed sequentially. The group's total completion time is dominated by the second worker.

A better split gives each worker one long task and one short task. However, actual durations may not be known ahead of time; in that case, dynamic distribution or runtime adjustment is needed.

### 3.2. Equal Load Is Not Always Desired

If one processor is twice as fast as another, giving both the same number of jobs can turn the slower processor into a bottleneck. The goal is usually load proportional to **processing capacity**, not strictly equal raw counts.

## 4. Causes of Load Imbalance

Load can become imbalanced for many reasons:

1. **Varying task durations:** some inputs are harder to process or larger in size.
2. **Bursty arrivals:** one worker receives bursts of requests while another gets few.
3. **Skewed data partitioning:** one partition holds more records or hotter keys than others.
4. **Blocking:** workers stall waiting on I/O, locks, or external services.
5. **Heterogeneous resources:** cores or machines have differing capabilities.
6. **Contention on shared resources:** locks, cache lines, memory bandwidth, or I/O devices.
7. **Dependencies between tasks:** some jobs must wait for outputs from other jobs.
8. **Different priorities and deadlines:** critical jobs may need earlier service.
9. **Affinity and locality:** a worker benefits from continuing to process data already in its local cache or NUMA region.
10. **Indivisible tasks:** a long job cannot be easily redistributed mid-flight.

Before choosing an algorithm, identify whether the imbalance comes from task distribution, processor capacity, I/O wait times, or resource contention.

## 5. Static Distribution

**Static scheduling/distribution** divides work among workers or processors before execution starts, based on known counts, locations, or partitioning rules.

For example, a dataset of 12 elements is split into three fixed groups:

~~~text
Worker A: 1, 2, 3, 4
Worker B: 5, 6, 7, 8
Worker C: 9, 10, 11, 12
~~~

### 5.1. Advantages

- Low coordination overhead after initial partitioning.
- Easy to predict which worker handles which data slice.
- Can preserve good locality when data is placed near the worker.
- Well-suited for uniform tasks and known work counts.
- Easy to test partitioning correctness.

### 5.2. Limitations

- If processing times vary, workers that finish early may sit idle waiting.
- If input load shifts, initial splits can quickly become imbalanced.
- Skewed partitions can create persistent hot workers.
- Changing the worker count may require re-partitioning work.

### 5.3. When Does It Fit?

Static distribution fits when work units have similar cost, counts are known upfront, and data can be divided evenly by a reliable criterion. Examples include applying similar transforms to equal-sized image blocks or computing over elements with nearly uniform cost.

## 6. Dynamic Distribution

**Dynamic scheduling/distribution** decides which worker receives the next piece of work while the system is running. Work is typically placed into a shared queue or local queues; workers pull work when ready.

~~~text
               Work queue
            +--------------------+
            | Task A, B, C, D... |
            +---------+----------+
                      |
          +-----------+-----------+
          |           |           |
          v           v           v
       Worker A   Worker B    Worker C
       pulls work  pulls work  pulls work
~~~

### 6.1. Advantages

- Idle workers can pick up the next job without waiting on a fixed partition.
- Adapts better when task durations are uneven.
- Can absorb bursty load if the queue has appropriate bounds.
- Easy to combine with worker pools and elastic worker counts.

### 6.2. Costs

- Requires queue management and synchronization when pulling work.
- Many workers contending on the same queue can cause contention.
- Tasks may run on a different worker from where data resides, hurting locality.
- Small jobs can incur coordination overhead large relative to processing time.

### 6.3. Work Granularity (Chunk Size)

If work is split into chunks that are too small, workers pull work constantly and management overhead grows. If chunks are too large, one worker may hold a long slice while others have already run out of work.

Chunk size should balance:

- Processing time per chunk.
- Work-fetching and synchronization cost.
- Variance across chunks.
- Data volume and locality.
- Ability to cancel or adjust work.

For unpredictable workloads, smaller chunks can balance better, yet they must stay large enough that coordination overhead does not become a significant fraction.

## 7. Work Sharing and Work Stealing

Two common strategies for multi-worker runtimes are **work sharing** and **work stealing**.

### 7.1. Work Sharing

In work sharing, a busy worker or coordinator proactively pushes part of its work to a less-busy worker.

~~~text
Worker A: [A1][A2][A3][A4][A5]
Worker B: [B1]

Move A5 to B:

Worker A: [A1][A2][A3][A4]
Worker B: [B1][A5]
~~~

The advantage is addressing hotspots early. The disadvantage is needing to monitor load and decide when, what, and where to transfer. If transfers occur too often, migration costs can exceed benefits.

### 7.2. Work Stealing

In work stealing, each worker typically has its own local work queue. A worker that runs out of work can look for and pull a task from another worker's queue.

~~~text
Before stealing:
Worker A: [A1][A2][A3][A4]
Worker B: []
Worker C: [C1][C2]

Worker B is idle, steals part of A's work:

Worker A: [A1][A2]
Worker B: [A3][A4]
Worker C: [C1][C2]
~~~

Runtimes may pop from the front or back of queues depending on data structures and algorithms. The goal is for idle workers to find work themselves, reducing the need for a central dispatcher to distribute every task.

### 7.3. Advantages and Limitations

Work stealing is often helpful for workloads with many small tasks or runtime-spawned task trees. It keeps most operations in local queues and only incurs cross-worker contention when an idle worker goes searching for work elsewhere.

However:

- Stealing can sacrifice locality.
- A worker may be processing data related to the remaining tasks in its queue.
- Queues and steal operations require safe synchronization.
- If work cannot be split or moved, stealing effectiveness is limited.
- Multiple workers probing simultaneously can create probing overhead.

Work stealing is a work-distribution strategy, not a guarantee that all workers always carry equal load.

## 8. Work Queues and Worker Pools

A **worker pool** is a group of workers created and reused to execute many jobs. Instead of spawning a new thread for each request, the application submits work into a queue and workers take items when ready.

~~~text
New request
    |
    v
Bounded queue
    |
    +------> Worker 1
    +------> Worker 2
    +------> Worker 3
    |
    v
Result / completion status
~~~

### 8.1. Benefits of Worker Pools

- Reduces repeated thread creation and teardown costs.
- Bounds the number of concurrent workers.
- Decouples arrival rate from processing speed.
- Provides a control point to apply backpressure.
- Makes queue depth and wait time observable.

### 8.2. Queues Need Bounds

An unbounded queue can accumulate work faster than workers process it. Each queued item may hold payloads, buffers, or references to large objects. As the queue grows endlessly, the system can exhaust memory even with a constant worker count.

A bounded queue forces the application to choose a policy when full:

- Block the sender for a bounded duration.
- Reject new requests.
- Return a busy status or ask the caller to retry later.
- Drop optional or expired work if the contract allows.
- Persist work into an external durable queue if appropriate.

### 8.3. Pool Size Does Not Necessarily Equal Core Count

For CPU-bound workloads, concurrent worker count is often set near the number of usable processors, then measured and tuned. For I/O-bound workloads, some workers may be waiting on I/O, so worker count can exceed core count. Still, spawning too many workers incurs stack, memory, context-switch, and contention costs.

No single optimal number applies to every workload. You must factor in actual CPU time, wait time, CPU quotas, available cores, and application concurrency.

## 9. CPU-Bound and I/O-Bound

Workload type directly affects balancing strategy:

- **CPU-bound:** most time is spent on the CPU computing.
- **I/O-bound:** most time is spent waiting on files, network, databases, or devices.
- **Mixed workload:** alternates between computing and waiting on resources.

| Characteristic | CPU-Bound | I/O-Bound |
| --- | --- | --- |
| Primary bottleneck | Compute capacity | I/O latency or throughput |
| Worker count | Often starts near usable cores for measurement | May exceed core count since some workers wait |
| Risks of adding workers | CPU, cache, and memory-bandwidth contention | More connections, buffers, queues, and downstream pressure |
| Improvements | Splitting work, vectorization, locality, reducing contention | Async I/O, pipelining, concurrency limits, and backpressure |

### 9.1. Blocked Workers Can Cause Imbalance

If a worker pool has a fixed thread count and all workers block waiting on an external service, other jobs cannot be processed even when CPUs are idle. Here, the problem is not missing CPU cores, but workers being tied up while waiting.

Considerations:

- Async I/O so workers are not held across the entire wait.
- Separating pools for task groups with different traits.
- Setting timeouts and bounding pending requests.
- Using semaphores or admission control to limit load on external services.

### 9.2. Do Not Add Workers to Mask an External Bottleneck

If a database is already overloaded, adding more workers sending queries can worsen the situation. Load balancing must consider the entire processing chain, not only the current process's CPU.

## 10. Affinity, Locality, and Migration Cost

**CPU affinity** is the degree to which a thread or job is bound to a specific processor or group of processors. **Data locality** is the ability to keep processing close to where data already resides in cache or memory.

A worker that just processed data X may have brought X into cache. Moving that worker to another core may require reloading data or transferring it via cache coherence mechanisms. Migration can erode the gains of load balancing.

### 10.1. When Is Affinity Beneficial?

- Repeated tasks operating on the same data or local state.
- Workers using dedicated caches or buffers.
- Data placed near a specific core group or NUMA node.
- High initialization cost for local state.

### 10.2. When Can Affinity Cause Imbalance?

If a worker is tightly pinned to one core or partition, load can pile up there while other resources sit idle. Overly rigid affinity constraints prevent the scheduler from moving work to fix imbalances.

A good design typically balances **preserving locality when beneficial** against **allowing migration when balancing gains outweigh migration costs**.

### 10.3. NUMA

In NUMA (Non-Uniform Memory Access) systems, memory access latency depends on a processor's location relative to memory nodes. A worker running on one node while repeatedly accessing data placed on another node pays remote-access penalties.

Strategies can include:

- Partitioning data per node.
- Creating workers near the memory regions they typically process.
- Keeping tasks on the current node while load remains acceptable.
- Migrating work when imbalance is large enough to offset remote-access costs.

NUMA-aware scheduling requires measuring on real hardware; hard-pinning workers to a node can cause imbalance when workloads shift.

## 11. Heterogeneous Processors

Not all cores or processors have identical capacity. A system may have:

- High-performance cores and power-efficiency cores.
- Processors with different clock speeds, caches, or instruction sets.
- CPUs alongside accelerators like GPUs or specialized processors.
- Machines or nodes with varying specs in a cluster.

Consequently, assigning the same number of tasks to every resource may not produce balanced load.

### 11.1. Capacity-Aware Balancing

If one core group has higher processing capacity, more work can be routed to it, factoring in task type. One task may leverage an accelerator very effectively, whereas another is latency- or data-bound and unsuitable for offloading.

### 11.2. Data Transfer Cost

Moving work from a CPU to a GPU or from one node to another may require copying data, transferring state, or synchronizing. When data volume is large, transfer overhead can outweigh compute savings.

Before offloading or migrating, evaluate:

- Target resource capacity.
- Where data currently lives.
- Transfer and conversion overhead.
- Task startup latency.
- Cancellation or fallback capability if the target resource fails.

## 12. Work Distribution Policies

Many simple policies serve as starting points. They differ in overhead and required information.

| Policy | How It Works | Advantages | Limitations |
| --- | --- | --- | --- |
| **Round robin** | Assigns turns cyclically | Simple, distributes counts relatively evenly | Ignores varying processing times or capacities |
| **Random** | Picks a worker randomly | Low decision overhead, avoids some hotspots | Can create short- or long-term skew |
| **Least loaded** | Picks the worker with lowest measured load | Reacts to current state | Measuring load has cost and can go stale immediately |
| **Shortest queue** | Picks the queue with fewest items | Simple when tasks are roughly uniform | Item count does not reflect remaining work time |
| **Weighted distribution** | Distributes by capacity weights | Supports heterogeneous resources | Requires estimating appropriate weights |
| **Work stealing** | Idle workers pull work from other workers | Self-balancing with local queues | Probing cost and locality loss |
| **Feedback-based** | Adjusts by observed latency, queues, or load | Can adapt to changes | Must avoid oscillation and overreaction |

### 12.1. Least Loaded Needs the Right Metric

Picking the worker with the fewest items only helps when items have similar cost. If one queue has a single 30-second task and another has three 1-second tasks, picking the queue with fewer items can be the wrong choice.

You can use estimated remaining time, total work weight, recent CPU utilization, or pending task counts, depending on measurability and maintenance overhead.

### 12.2. Weighted Scheduling

For resources with differing capacities, the system can assign weights to each worker. For example, a worker with capacity 2 units can target twice as much work as a worker with capacity 1 unit, assuming tasks are comparable under that weight.

Weights should be measured and tuned per workload. A core faster at arithmetic is not necessarily proportionally faster for memory- or I/O-bound tasks.

### 12.3. Feedback and Avoiding Oscillation

A coordinator may scale active workers up or down based on queue depth, CPU, or latency. Reacting too fast can cause thrashing—constantly spawning/tearing down workers or bouncing load between nodes.

Oscillation can be damped using:

- Asymmetric scale-up/scale-down thresholds (hysteresis).
- Minimum observation windows.
- Rate limits on changes.
- Moving averages or multiple samples instead of single data points.
- Upper/lower bounds on worker counts and work migration rates.

## 13. Oversubscription and Excessive Thread Counts

**Oversubscription** occurs when runnable threads or competing tasks significantly exceed available execution capacity—for example, dozens of CPU-bound threads competing over a few CPU cores.

The OS must rotate threads, creating context switches and cache contention. Time spent coordinating can grow while each thread receives less CPU time.

Consequences can include:

- Throughput drops despite higher thread counts.
- Latency and tail latency rise.
- Thread stacks and metadata consume substantial memory.
- Poor cache locality and rising cache misses.
- Contention on internal locks and queues.
- Unpredictable completion times.

### 13.1. High Thread Counts Are Not Always Bad Oversubscription

For I/O-bound workloads, many threads can be useful because several are waiting. However, if all wake up at once and contend for CPUs or external services, the system can still overload.

Distinguish between:

- Total existing threads.
- Runnable threads competing for CPUs.
- Workers actively computing.
- Tasks waiting on I/O.

Looking only at total thread count is insufficient to diagnose oversubscription.

### 13.2. Concurrency Limits

Worker pools, semaphores, bounded queues, and admission control bound active work. Appropriate limits must account for CPU budgets, memory, connections, and downstream dependency capacity.

## 14. Fairness, Priorities, and Deadlines

Load balancing must consider not just work volume, but also service eligibility across work groups.

- **Fairness:** prevent one group from continuously monopolizing resources and starving others.
- **Priority:** critical work may require earlier service.
- **Deadline:** some jobs must complete before a specific time.
- **Isolation:** one load group must not exhaust resources for another group.

### 14.1. Starvation

If workers or schedulers always prioritize newly arrived high-priority work, low-priority work can wait forever. This is **starvation**. Aging, wait-time caps, or per-group budget allocations can reduce this risk.

### 14.2. Priority Inversion

A high-priority task may wait on a lock held by a low-priority task. If the scheduler only looks at priorities without tracking lock relationships, a medium-priority task can keep running and delay the critical task. Priority inheritance or suitable lock protocols can mitigate some cases of priority inversion.

### 14.3. Deadlines and Load Balancing

Routing a task to the least-busy worker does not guarantee completion before its deadline. You must consider estimated processing time, wait time, dependencies, data transfer latency, and required resources.

In real-time systems, scheduling and deadline schedulability analysis form a dedicated discipline; load balancing is only one part of it.

## 15. Task Dependencies and the Critical Path

Not all work can run in parallel. Some tasks must wait for data or results from predecessor tasks.

~~~text
          Task A
         /      \
        v        v
     Task B    Task C
        \        /
         v      v
          Task D
~~~

Tasks B and C can run in parallel after A, but D must wait for both. The longest chain of dependencies is typically called the **critical path**. If a task on the critical path slows down, adding workers to another branch may not shorten total completion time.

### 15.1. Balancing in a Task Graph

Runtimes can prioritize tasks on the critical path or tasks that unblock many downstream jobs. Picking only the shortest task or shortest queue can delay overall progress.

Some algorithms prioritize large tasks first to reduce the remaining tail; others prioritize tasks that fan out many parallel branches. The right approach depends on graph structure and goals.

### 15.2. Granularity and Parallelism

Splitting work into too many tiny tasks increases scheduling, data transfer, and synchronization overhead. Splitting too coarsely reduces parallelism and can leave one large unbalanced task. Choose granularity fine enough to distribute well yet coarse enough to keep coordination cost reasonable.

## 16. End-to-End Example: Processing an Image Batch

Suppose a program needs to apply a filter to 1,000 images. Image sizes and processing times vary.

### 16.1. Static Distribution

Divide the 1,000 images into four groups of 250 images per worker. This is simple, yet if one group happens to contain many high-resolution images, that worker finishes much later.

### 16.2. Dynamic Queue Distribution

Place individual images or small image batches into a queue. Workers pull the next item upon finishing their current image. This adapts better to variable processing times, though queue bounds and dequeue cost must be managed.

### 16.3. Work Stealing

Each worker has a local queue. An idle worker pulls part of the work from a busier worker. This reduces central coordination, though you must consider which images are already cached or which node holds the loaded data.

### 16.4. Selection Process

1. Measure image processing time by size and filter type.
2. If costs are nearly uniform, try static block partitioning.
3. If costs skew noticeably, use a dynamic queue or work stealing.
4. Bound worker count by core count and memory budget.
5. Reuse buffers to avoid heavy allocations per image.
6. Measure throughput, p95/p99 latency, CPU, queues, and cache misses.
7. Test different chunk sizes and choose based on measurements.

Do not measure total duration alone. If one worker finishes early while another stays busy for long, find the root cause: heavy images, skewed partitioning, remote NUMA data, or resource contention.

## 17. End-to-End Example: A Network Request Service

A service receives network requests, queries a database, and generates responses. The workload combines CPU time and I/O wait time.

If a CPU-bound worker pool sized near the core count is used and every worker blocks waiting on the database, all workers can become occupied. New requests must wait even when CPUs are idle.

A possible design:

- Use async I/O so workers are not tied up solely waiting for responses.
- Bound concurrent database queries to protect the database.
- Use a separate pool for CPU-heavy tasks.
- Use bounded queues and return busy status under overload.
- Monitor per-stage latency to locate the true bottleneck.

~~~text
Network request
     |
     v
Check load and admission limits
     |
     v
Handle async I/O
     |
     v
Query result ready
     |
     v
Bounded CPU task queue
     |
     v
Worker pool processes task
     |
     v
Send response
~~~

If the database is slow, adding CPU workers will not solve the bottleneck. If heavy CPU tasks exhaust shared workers, splitting pools or bounding processing duration can improve responsiveness for lightweight requests.

## 18. Measuring and Tuning Load Balancing

Do not pick a strategy on intuition alone. Observe tasks, workers, processors, and downstream dependencies together.

| Metric | Meaning |
| --- | --- |
| **Queue depth** | Number of jobs waiting in each queue |
| **Queue wait time** | Time jobs wait before starting processing |
| **Task duration** | Execution duration per task type |
| **Worker utilization** | Fraction of time workers spend working, waiting, or idle |
| **CPU utilization** | Process or system CPU usage |
| **Throughput** | Tasks completed per unit of time |
| **Latency percentiles** | p50, p95, p99, or relevant latency percentiles |
| **Context switches** | Rate of context switching |
| **Migration/steal count** | Number of task migrations or steals from other workers |
| **Lock contention** | Contention level on locks or shared structures |
| **Cache/NUMA metrics** | Cache misses, remote memory accesses, or locality metrics if available |
| **Resource saturation** | Utilization of memory, bandwidth, I/O, and dependent services |

### 18.1. Measure Distributions, Not Just Averages

Two workers averaging 70% utilization can behave very differently: one stays steadily at 70%, while the other alternates between idle and 100% saturated. Likewise, a good average latency can mask a severely slow tail of requests.

Inspect distributions of task durations, queue waits, latency percentiles, and per-worker or per-resource-group load.

### 18.2. Locate the Bottleneck Before Adding Workers

If CPUs are already saturated, adding CPU-bound workers usually increases contention. If CPUs are idle while queue wait is high, check whether workers are blocked on I/O, locks, or connection limits. If workers run yet throughput stalls, the bottleneck may be memory, cache coherence, or external services.

### 18.3. Controlled Experimentation

When tuning worker counts, chunk sizes, or distribution policies:

1. Keep a representative workload and stable measurement conditions.
2. Change one group of parameters at a time.
3. Measure throughput, latency, and resource usage simultaneously.
4. Test low load, high load, and sudden spikes.
5. Verify fairness is not degraded and deadlines are not violated.
6. Monitor after deployment since production workloads shift.

## 19. Common Misconceptions

**Misconception 1 — “Load balancing means dividing the number of tasks equally.”**  
Task duration and resource needs can vary. Balance by cost or capacity, not raw task counts alone.

**Misconception 2 — “Scheduling and load balancing are the same.”**  
Scheduling decides which work runs when; load balancing adjusts distribution to utilize resources appropriately.

**Misconception 3 — “More workers always makes the program faster.”**  
Oversubscription, contention, context switches, and extra memory overhead can reduce throughput.

**Misconception 4 — “The number of tasks in a queue accurately reflects load.”**  
One long task can outweigh many short tasks. Consider remaining time or task weights.

**Misconception 5 — “An idle worker should always steal work from another worker.”**  
Stealing incurs synchronization and locality costs; sometimes waiting for new work or preserving affinity is better.

**Misconception 6 — “If CPU is idle, adding workers solves the problem.”**  
Workers may be blocked on I/O, locks, or dependency limits. Identify the bottleneck first.

**Misconception 7 — “Pinning workers to cores always improves performance.”**  
Affinity can preserve cache locality yet prevent rebalancing when load shifts.

**Misconception 8 — “All cores handle the same amount of work.”**  
Heterogeneous processors have differing capacities and traits; distribution should consider capacity and work type.

**Misconception 9 — “Balanced load means every worker has equal utilization.”**  
The goal is overall efficiency and meeting requirements; faster resources can take more work.

**Misconception 10 — “Adding workers fixes the critical path.”**  
Sequential dependencies still govern total completion time. Examine the dependency graph and truly parallelizable work.

## 20. Knowledge Self-Check

### Scenario A: Long and Short Tasks

Two workers receive the exact same number of tasks, yet one finishes much earlier. What could explain this?

**Hint:** Equal task counts do not mean equal total processing time. Tasks on the busier worker may cost more; consider dynamic distribution or smaller chunks.

### Scenario B: Worker Pool Exhausted

CPUs are idle yet every worker in the pool is waiting on the database. What should be checked?

**Hint:** This may be an I/O-bound workload with blocked workers. Consider async I/O, separate pools, and capping concurrent queries.

### Scenario C: Work Stealing

An idle worker pulls a task from another worker's queue. What benefits and costs must be weighed?

**Hint:** It can reduce idle time, yet fetching and moving tasks has overhead, can lose cache locality, or increase queue contention.

### Scenario D: Heterogeneous Processors

Two cores have different capacities. Does splitting tasks equally guarantee balanced load?

**Hint:** No. You may need weighted distribution based on capacity and task type.

### Scenario E: Unbounded Queue Growth

Workers process slower than incoming request rates. What happens if the queue is unbounded?

**Hint:** Pending tasks and retained payloads can grow memory without bound. Bounded queues and backpressure/admission control are needed.

### Scenario F: Affinity

A worker always runs on a core close to its data, yet its queue grows much longer than other workers'. What should be done?

**Hint:** Weigh migration cost against locality. Allow stealing some work when balancing gains outweigh remote data-access cost.

### Scenario G: Adding Workers Reduces Throughput

A CPU-bound workload runs slower after doubling the worker count. What causes might be involved?

**Hint:** Oversubscription, context switches, cache contention, memory bandwidth, or shared locks may have become the bottleneck.

## 21. Core Takeaways

**Load balancing is distributing work according to resource capacity and state to improve overall efficiency.** It cooperates with scheduling, yet is not identical to scheduling.

- Static distribution is simple and preserves locality well when work is uniform; dynamic distribution adapts better when task durations vary.
- Work sharing pushes work from busy to idle; work stealing lets idle workers pull work from others.
- Worker pools and bounded queues control concurrent work and establish backpressure.
- CPU-bound, I/O-bound, affinity, NUMA, and heterogeneous processors require different strategies.
- Too many workers cause oversubscription; too few leave resources idle or fail to hide wait times.
- Fairness, priorities, deadlines, and critical paths influence execution order and placement.
- Measure queue wait, task duration, throughput, latency percentiles, utilization, contention, and locality before tuning.

There is no single best load-balancing algorithm for every workload. Identify the bottleneck, optimization goals, and coordination costs, then measure on representative load. These principles apply to **runtimes of programs and software in general**, independent of programming language.
