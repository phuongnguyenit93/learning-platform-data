# Coordination Overhead and Diminishing Speedup When Adding Resources

Splitting a job into multiple parts and running across multiple CPUs, processing cores, or machines can shorten completion time. However, each part must be distributed, coordinated, and aggregated. Workers may have to wait for each other at synchronization points, exchange data, contend for locks, access shared memory regions, or wait on shared resources. As resource count grows, coordination overhead can also grow, and the parallelizable portion gradually becomes a smaller share of total time.

Therefore, **adding resources does not mean speed scales proportionally**. Performance depends on the portion of work that can truly run in parallel, the length of sequential dependency chains, task creation and scheduling overhead, load-balancing effectiveness, memory bandwidth, and resource contention levels.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime within this scope refers to the runtime of **programs and software in general**, not tied to a single programming language. The principles apply across many system types: multi-threading on one machine, multiple CPUs, GPUs, worker pools, clusters, and distributed services. Specific costs and limits depend on architecture, operating system, runtime, data, and workload.

## 1. Distinguishing concurrency, parallelism, and speedup

Three concepts must be separated clearly:

- **Concurrency:** a system organizes multiple tasks with overlapping execution spans; tasks may make alternating progress or wait on one another.
- **Parallelism:** multiple pieces of work genuinely execute at the same time on different processing resources.
- **Speedup:** the ratio of completion time under a reference execution configuration to completion time under the configuration being evaluated.

A program can be concurrent on a single logical CPU by alternating among tasks, without having parallelism at the exact same instant. Conversely, a calculation can be split into parts running in parallel across multiple cores if the parts are sufficiently independent.

If runtime on one resource is `T(1)` and runtime on `N` resources is `T(N)`, speedup is defined as:

~~~text
Speedup(N) = T(1) / T(N)
~~~

For example, a job takes 20 seconds on one CPU and 6 seconds on four CPUs:

~~~text
Speedup(4) = 20 / 6 = 3.33
~~~

The program is roughly 3.33 times faster. It has not reached the ideal 4x speedup.

### 1.1. Resource utilization efficiency

**Parallel efficiency** compares actual speedup against ideal linear scaling:

~~~text
Efficiency(N) = Speedup(N) / N
~~~

With the example above:

~~~text
Efficiency(4) = 3.33 / 4 = 0.8325
                ≈ 83.3%
~~~

This efficiency describes relative speedup across N resources. It does not mean every CPU is busy doing compute exactly 83.3% of the time; part of the time may go to synchronization, waiting for data, or coordination work.

## 2. Why is scaling non-linear?

If every piece of work were completely independent, had identical volume, needed no data exchange, and incurred zero coordination overhead, N resources could complete the job nearly N times faster. Real systems rarely satisfy all of those conditions.

Common limits include:

1. **Serial portions:** steps that must execute in sequence or by a single control stream.
2. **Data dependencies:** later steps needing results from earlier steps.
3. **Synchronization:** workers waiting on locks, barriers, events, or other workers' outputs.
4. **Data exchange:** transferring data across workers, CPUs, devices, or machines carries cost.
5. **Load imbalance:** some workers finish early and wait for the slowest worker.
6. **Resource contention:** multiple workers sharing memory, caches, I/O, locks, or external services.
7. **Coordination overhead:** creating tasks, enqueueing, scheduling, context switching, and collecting results.

~~~mermaid
flowchart TD
    A["Total job duration"] --> B["Serial portion / critical path"]
    A --> C["Parallelizable portion"]
    C --> D["Useful computation time"]
    C --> E["Coordination and synchronization"]
    C --> F["Data exchange and movement"]
    C --> G["Waiting from imbalance or contention"]
    B --> H["Actual completion time"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

The diagram categorizes factors affecting completion time. In practice they can overlap: one worker may transfer data while another computes, so components do not always add mechanically.

## 3. Serial portions and Amdahl's Law

**Amdahl's Law** describes the speedup limit when part of the work must execute sequentially.

Suppose:

- `s` is the fraction of time spent in the serial portion in the reference configuration.
- `1 - s` is the fraction of work that can be split evenly across `N` resources.
- Coordination overhead and other bottlenecks are temporarily ignored.

Then ideal speedup under Amdahl's model is:

~~~text
Speedup(N) = 1 / (s + (1 - s) / N)
~~~

### 3.1. Example with 10% serial work

If 10% of the work cannot be parallelized and 90% can be divided across multiple CPUs:

| CPU Count | Ideal Amdahl Speedup |
| ---: | ---: |
| 1 | 1.00x |
| 2 | 1.82x |
| 4 | 3.08x |
| 8 | 4.71x |
| 16 | 6.40x |
| 32 | 7.80x |
| Very large | Approaches 10.00x |

Even with infinite processing resources, the serial portion still takes time. The maximum speedup bound in this model is:

~~~text
Maximum speedup = 1 / s
~~~

With `s = 0.1`, the bound is 10x. Adding CPUs past a certain point yields tiny gains because the serial portion dominates remaining runtime.

~~~mermaid
xychart-beta
    title "Ideal Speedup with 10% Serial Portion"
    x-axis ["1", "2", "4", "8", "16", "32"]
    y-axis "Speedup" 0 --> 10
    line [1, 1.82, 3.08, 4.71, 6.40, 7.80]
~~~

The chart illustrates diminishing returns as CPU count increases. This is an ideal model excluding overhead, contention, or memory limits.

### 3.2. Serial portions are not just one isolated code block

Serial portions can appear in many places:

- Data initialization and work partitioning.
- Reading configuration or preparing resources.
- A computation step with sequential dependencies.
- Result aggregation points.
- Writing final output.
- A global lock forcing workers to pass through one by one.

Even if individual functions can run in parallel, a data dependency chain creates an execution path that cannot be shortened solely by adding CPUs.

### 3.3. Optimizing serial portions often yields major value

If the serial fraction is large, reducing time spent there can deliver greater gains than adding workers. Examples:

- Replace serial data preparation with independent partitioned setup.
- Reduce a global lock via sharding.
- Use data structures enabling tree aggregation.
- Eliminate unnecessary data copies or conversions.
- Replace a sequential dependency with pipelining or batching if semantics permit.

Not all serial work can be eliminated. Some ordering is required for business correctness; distinguish true dependencies from limits of the current design.

## 4. Gustafson's Law and problem-size scaling

Amdahl typically considers a fixed amount of work while adding resources. In practice, with more resources, users often choose to solve larger problems in roughly the same amount of time.

**Gustafson's Law** describes speedup when the parallel portion scales with resource count while the serial portion keeps its relative proportion or baseline duration under the model's assumptions.

One expression:

~~~text
Scaled speedup(N) = N - s * (N - 1)
~~~

Where `s` is the serial fraction observed during parallel execution of the reference configuration under the model's assumptions.

For example, if the serial portion accounts for 5% of runtime on an 8-CPU configuration:

~~~text
Scaled speedup(8) = 8 - 0.05 * 7
                  = 7.65
~~~

This shows much larger problems can be processed as resources scale while keeping total time nearly steady, provided most of the added work is parallelizable.

### 4.1. Amdahl and Gustafson do not contradict each other

| Question | Common Model |
| --- | --- |
| Keeping problem size fixed, how much faster does adding resources make it? | Amdahl |
| Scaling problem size with resources, how much more work can finish in similar time? | Gustafson |

The two laws rely on different assumptions and interpretations. Neither is an exact forecast for every program; both help identify the impact of serial portions. Coordination overhead, bandwidth, and contention can push actual results lower.

## 5. Work, span, and critical path

Another way to analyze parallelism is looking at **work** and **span** of the task graph.

- **Work (W):** total computational work summing all operations, ignoring concurrent execution.
- **Span (S):** length of the longest dependency path; this is the minimum time in an ideal model with unlimited processing resources.
- **Critical path:** the chain of dependent operations determining the span.

With `P` processing resources, completion time cannot be less than:

~~~text
T(P) >= max(W / P, S)
~~~

This bound shows two things:

- Resources cannot process total work faster than rate `W / P`.
- Even with abundant resources, the critical path still must execute in dependency order.

Average available parallelism of the graph can be described by:

~~~text
Available parallelism = W / S
~~~

If `W / S` is 4, the graph has roughly four independent units of work on average under this model. Using 32 CPUs cannot achieve linear efficiency if the graph only provides parallelism for around four CPUs.

### 5.1. Dependency graph example

~~~mermaid
flowchart TD
    A["Start"] --> B["Compute A"]
    A --> C["Compute B"]
    A --> D["Compute C"]
    B --> E["Aggregate"]
    C --> E
    D --> E
    E --> F["End"]
~~~

Computations B, C, and D can run in parallel, but aggregation step E must wait for all three. If D takes much longer than B and C, it dictates when E can start.

### 5.2. Critical path and idle parallel capacity

Adding workers helps only when there is sufficient independent work outside the critical path. If a graph consists of one long chain with only short branches, many CPUs may go underutilized.

To increase parallelism, consider:

- Splitting a large step into more independent parts.
- Reducing data dependencies across stages.
- Performing data preparation in parallel.
- Using pipelining to overlap independent stages.
- Replacing sequential algorithms with parallel-friendly algorithmic structures.

Algorithmic transformations must preserve required outputs and business ordering.

## 6. Coordination overhead

**Coordination overhead** is time and resources spent organizing workers, synchronizing state, transferring data, and combining results rather than performing useful work directly.

Common components:

| Component | Examples | Impact |
| --- | --- | --- |
| Worker creation/teardown | Spawning threads, processes, tasks, or remote workers | Initialization, stack, metadata, and reclamation costs. |
| Dispatch | Enqueueing tasks, dequeuing, selecting workers | Consumes CPU and can cause queue contention. |
| Scheduling | Choosing runnable workers, preemption, context switches | Introduces scheduling and wait time. |
| Synchronization | Locks, semaphores, barriers, conditions | Workers may block waiting for each other. |
| Communication | Messages, RPCs, shared-memory handoffs | Latency, copying, and serialization costs. |
| Data movement | Buffer copies, cache misses, remote memory | Increases memory traffic and latency. |
| Result aggregation | Merging partial results, reduction, commits | Can create a serial point or bottleneck. |
| Error coordination | Cancelling workers, retries, error collection | Extra work when part of a job fails. |

Overhead can appear in the runtime as well as the OS, libraries, network, and external services.

### 6.1. When does overhead outweigh useful work?

Suppose a task takes only 20 microseconds to compute yet costs 30 microseconds to enqueue, dequeue, and synchronize. Splitting work into smaller tasks will not reduce total time; it can make the program slower.

A practical rule of thumb is making each unit of work large enough that creation, dispatch, and synchronization costs represent a small fraction of useful computation time. However, tasks that are too large can cause load imbalance or raise latency.

## 7. Granularity: size of work units

**Granularity** describes the size of a unit of work distributed to a worker.

| Granularity | Characteristics | Risks |
| --- | --- | --- |
| **Fine-grained** | Many small tasks, flexible distribution | High dispatch, queue, and synchronization overhead. |
| **Coarse-grained** | Few large tasks, each doing substantial work | Workers may become imbalanced; long tasks are hard to redistribute. |
| **Medium-grained** | Large enough to amortize overhead while leaving more tasks than workers | Requires measuring and tuning to the workload. |

For example, processing 1 million elements:

- One task per element: easy to distribute, yet may incur 1 million dispatches.
- One task for the entire array: minimal overhead, yet only one worker stays busy.
- Splitting into appropriately sized chunks: balances dispatch cost against distributability.

### 7.1. Amortizing overhead

**Amortization** spreads a fixed cost across many units of work. If each dispatch costs `C` and one task processes `K` elements, average dispatch cost per element is roughly `C / K`.

Increasing `K` lowers per-element overhead, yet if `K` becomes too large:

- Task count drops and may not keep all workers busy.
- A slow task can tie up a worker for a long time.
- Responsiveness to high-priority requests drops.
- Fine-grained retry or cancellation becomes harder.

The right chunk size is a balance point, not "as large as possible."

## 8. Synchronization costs

Workers often must coordinate to protect data or confirm stage completion.

### 8.1. Lock contention

If many workers frequently need the same mutex, they must queue up. While one worker holds the lock long, others cannot enter the critical section.

~~~text
Worker 0: lock(shared_state) -> update -> unlock
Worker 1: wait for shared_state lock
Worker 2: wait for shared_state lock
Worker 3: wait for shared_state lock
~~~

In extreme cases, workers effectively serialize around one lock. Adding workers increases waiting parties without raising useful work proportionally.

### 8.2. Critical sections

A **critical section** is a code segment needing protection against conflicting accesses. The longer and more frequently accessed a critical section is, the greater the contention.

Costs can be reduced by:

- Narrowing lock scope.
- Avoiding I/O or long computation while holding a lock.
- Using partitioned or sharded data structures.
- Accumulating data locally and batch-updating shared state.
- Switching to message passing or ownership if suitable.

Splitting locks is not always better: more locks add complexity, lock-ordering rules, and deadlock risks.

### 8.3. Barriers and synchronization points

Barriers force a group of workers to wait until everyone reaches a point. Early-finishing workers must still wait for the slowest worker.

If worker times are 2, 2, 3, and 12 ms, the barrier can only pass after roughly 12 ms plus coordination overhead. Three fast workers accumulate significant idle wait time.

Barriers fit when phases require explicit synchronization, yet placing too many barriers erodes parallel gains.

## 9. Communication and data movement costs

In multi-core systems, workers may exchange data via shared memory, cache coherence, or message queues. In distributed systems, data also crosses networks and may require serialization.

Communication costs can include:

- Packing and decoding data.
- Copying buffers across memory regions or processes.
- Network latency and bandwidth.
- Synchronizing message order.
- Retries, timeouts, and error handling.
- Waiting for data from other workers or services.

A parallel computation can be inefficient if each worker computes very little relative to the large volume of data sent/received.

### 9.1. Compute-to-communication ratio

One evaluation metric is comparing useful computation to the volume of data exchanged. Workloads performing many operations per byte transferred generally scale better than workloads requiring constant data exchange.

Examples:

- Processing large images independently often has a high compute-to-communication ratio.
- Simulations where every step requires exchanging boundary data with neighbors incur repeated communication overhead.
- An algorithm requiring global synchronization after every few operations can be latency-bound by communication.

### 9.2. Locality reduces data movement

Placing data close to workers, reusing data in caches, partitioning by region, and minimizing copies can reduce overhead. However, overly fragmented local data needing frequent merges can increase merge overhead.

## 10. Load imbalance

**Load imbalance** occurs when workers receive unequal amounts of work or take varying times to finish. Completion time of a synchronized stage is typically dictated by the slowest worker.

Example:

| Worker | Processing Time |
| --- | ---: |
| Worker A | 4 ms |
| Worker B | 5 ms |
| Worker C | 5 ms |
| Worker D | 18 ms |

If all must reach a barrier, A, B, and C wait for D. CPU capacity of early-finishing workers sits idle during the wait.

### 10.1. Causes

- Equal item counts where per-item complexity varies.
- Some workers experiencing more cache misses or I/O.
- Skewed data distributions.
- Workers running on slower CPUs or facing resource contention.
- One worker being preempted or throttled while others are not.
- Dynamically generated work that is not redistributed.

### 10.2. Static partitioning

Static partitioning divides work before running. It offers low coordination cost and predictable locality, yet assumes processing times are relatively balanced.

### 10.3. Dynamic scheduling and work stealing

Dynamic scheduling assigns work when workers become ready. Work stealing allows idle workers to pull tasks from other workers' queues.

These mechanisms handle uneven workloads, at the cost of extra queue, synchronization, data movement, and locality overhead. If tasks are too small, stealing overhead can outweigh balancing benefits.

## 11. Shared resource contention

Even when work is logically independent, workers can still contend over physical resources:

- **CPU execution units:** many runnable threads competing for CPU time.
- **Caches:** large working sets or shared data increasing cache misses / coherence traffic.
- **Memory bandwidth:** many workers reading/writing large data concurrently.
- **Memory capacity:** many buffers and stacks increasing RAM pressure.
- **I/O bandwidth:** many workers reading/writing one device.
- **Locks and queues:** many workers updating shared state.
- **External services:** databases, APIs, or brokers with connection/throughput caps.

Once a resource is saturated, adding workers typically increases queues or contention rather than throughput.

### 11.1. Memory-bandwidth bound

If a workload mainly streams large arrays, multiple workers can quickly saturate memory bandwidth. CPUs may stay busy waiting on data while throughput stops scaling with core count.

Solutions include increasing cache reuse, reducing bytes read/written, changing data layouts, or choosing algorithms with lower memory traffic. Adding CPUs does not add DRAM bandwidth.

### 11.2. Cache coherence and false sharing

Multiple workers updating independent variables located on the same cache line can trigger false sharing. Coherence traffic shuttles cache lines back and forth across cores, adding hardware-level coordination cost.

Mitigations include separating hot data per worker, appropriate alignment/padding, or local accumulation. Measure first, as padding also enlarges cache and memory footprint.

### 11.3. I/O and external services

If every worker hits the same throughput-limited database or service, adding workers may only lengthen queues at the service. Use connection pools, rate limits, batching, and backpressure aligned with target service limits.

## 12. Strong scaling and weak scaling

Two scalability evaluation approaches are commonly used:

### 12.1. Strong scaling

**Strong scaling** holds problem size fixed while increasing resources.

Question: for the same amount of work, how much does adding CPUs reduce completion time?

For example, processing the same 100 GB dataset on 1, 2, 4, and 8 CPUs. The sharper the runtime drop, the better the strong scaling.

Strong scaling is limited by serial portions, coordination overhead, critical paths, and shared resources.

### 12.2. Weak scaling

**Weak scaling** scales problem size alongside resource count, typically holding work per resource nearly constant.

Question: if both data and resources increase proportionally, does completion time stay roughly flat?

Example:

| Workers | Total Data | Data per Worker |
| ---: | ---: | ---: |
| 1 | 10 GB | 10 GB |
| 2 | 20 GB | 10 GB |
| 4 | 40 GB | 10 GB |
| 8 | 80 GB | 10 GB |

Good weak scaling does not guarantee good strong scaling. Holding per-worker data constant lets parallel work grow with resources; however, communication, aggregation, and global contention can still grow.

### 12.3. Comparison

| Property | Strong Scaling | Weak Scaling |
| --- | --- | --- |
| Problem size | Kept fixed | Scales with resources |
| Goal | Reduce time for the same work | Keep time steady while solving larger problems |
| Metrics | Speedup, efficiency, latency | Duration, per-worker throughput, efficiency |
| Common limits | Serial portions and overhead | Communication, balance, global contention |

## 13. When adding resources makes a program slower

Scaling does not only plateau at diminishing returns. Adding workers can actually increase total time:

- Many small tasks create excessive dispatch overhead.
- Lock contention grows with worker count.
- Cache-line ping-pong and memory-bandwidth contention rise.
- Context switches and run queues lengthen.
- Remote memory accesses or network traffic grow.
- Additional workers overload queues to external services.
- Result aggregation cost exceeds saved computation time.

For instance, a job taking 10 seconds with 4 workers may take 13 seconds with 16 workers. Either the algorithm lacks sufficient parallelism, or 16 workers are contending over resources. Profile to pinpoint the cause; do not simply conclude the scheduler is broken.

## 14. Timing model accounting for overhead

Basic Amdahl's Law ignores overhead. A more realistic analytical model can be written:

~~~text
T(N) = T_serial
     + T_parallel_work(N)
     + T_coordination(N)
     + T_communication(N)
     + T_contention(N)
     + T_imbalance(N)
~~~

Components may overlap in real systems; this expression is an analytical breakdown rather than always a literal sum of directly measured numbers.

Actual speedup:

~~~text
Speedup(N) = T(1) / T(N)
~~~

If `T_coordination` or `T_contention` grows rapidly with `N`, speedup can stall or turn negative. Therefore, parallel optimization requires two efforts:

1. Increasing useful work that can execute independently.
2. Minimizing the coordination and contention costs needed to run it.

## 15. Example: processing an image batch with a worker pool

Suppose 1,000 images need processing. Each image can be decoded, filtered, and saved independently.

### 15.1. Tasks too small

~~~text
for each image:
    create_task(process_one_image, image)
~~~

If task creation carries significant overhead and each image is tiny, the system may spend much of its time on queues, dispatch, and result collection.

### 15.2. Chunked tasks

~~~text
chunks = split(images, chunk_size)

for each chunk:
    submit(worker_pool, process_chunk, chunk)

wait_for_all()
combine_results()
~~~

Larger chunks reduce dispatch frequency. Yet if images vary widely in complexity, a chunk containing many heavy images can become a straggler.

### 15.3. Dynamic task distribution

Images can be grouped into moderate tasks where workers pull the next task upon completion. This reduces imbalance at the cost of extra queue operations and potentially worse locality.

A solid design measures:

- Average processing time and variance across images.
- Dispatch cost per task.
- Worker count and CPU utilization.
- Barrier or wait-for-all wait times.
- Throughput and p95/p99 latency.
- Memory for images, intermediate buffers, and queues.

No single chunk size is optimal across all datasets. It depends on per-image processing time, queue overhead, and workload variance.

## 16. Example: parallel result aggregation

A summation can partition an array into parts:

~~~text
Worker 0: sum(partition_0) -> partial_0
Worker 1: sum(partition_1) -> partial_1
Worker 2: sum(partition_2) -> partial_2
Worker 3: sum(partition_3) -> partial_3

Final:
    total = partial_0 + partial_1 + partial_2 + partial_3
~~~

If all workers updated one shared `total` variable after every element, they would synchronize continuously. Instead, having each worker produce a local partial result and combining once reduces contention.

Aggregation can follow a tree:

~~~mermaid
flowchart TD
    A["Partial 0"] --> E["Sum 0 + 1"]
    B["Partial 1"] --> E
    C["Partial 2"] --> F["Sum 2 + 3"]
    D["Partial 3"] --> F
    E --> G["Final sum"]
    F --> G
~~~

Tree reduction can shorten aggregation depth compared to a sequential summation chain when enough resources exist. However, it requires extra coordination and can change addition order for floating-point numbers since floating-point arithmetic is not strictly associative across all groupings.

## 17. Accuracy and determinism in parallel computation

Changing execution order can alter outcomes if operations are not associative or have order-dependent side effects.

For instance, with floating-point numbers:

~~~text
(large_value + small_value) - large_value
~~~

can yield a different result than:

~~~text
large_value + (small_value - large_value)
~~~

due to finite precision and rounding. Moving from a sequential sum to tree reduction changes addition order.

Beyond arithmetic, outputs can also differ if:

- Multiple workers log or send messages in nondeterministic order.
- Shared state updates depend on order.
- Retries cause tasks with side effects to execute multiple times.
- Results are aggregated before all workers finish.

Speedup must go hand-in-hand with correctness contracts: specify which operations may reorder, which require deterministic ordering, and which require idempotency.

## 18. Pipelining and overlapping work

A system can divide work into stages and overlap them:

~~~text
Stage 1: Read
Stage 2: Transform
Stage 3: Write

Batch A: Read -> Transform -> Write
Batch B:          Read -> Transform -> Write
Batch C:                    Read -> Transform -> Write
~~~

Pipelining can boost throughput because while one batch transforms, another is read and the prior batch is written. Yet a single batch's latency still traverses all stages; pipelines also require buffers, queues, and backpressure.

If one stage is substantially slower, it becomes the bottleneck and its input queue grows. Adding workers to other stages will not clear that bottleneck.

## 19. Limits from Little's Law and queueing

When work waits in queues, admitting more concurrent tasks does not necessarily increase completion rate. **Little's Law** describes the relationship in a stable system:

~~~text
L = λ * W
~~~

Where:

- `L` is the average number of tasks inside the system.
- `λ` is average throughput (tasks completed per unit time).
- `W` is the average time a task spends in the system.

If throughput is already capped by an external service, increasing in-flight waiting tasks can raise `L` and lengthen `W` while `λ` stays nearly flat.

For example, a database completes only 500 requests per second. If the application sends 5,000 requests per second, queues build up or the system must reject/apply backpressure. Spawning more workers to send requests does not make the database process faster.

Little's Law applies to stable systems under consistent measurement; it is not a predictive formula when queues are growing unboundedly or workloads swing wildly.

## 20. Evaluating the optimal scaling point

An appropriate configuration is not necessarily the one using the most CPUs. Choose a balance point across:

- Achieved throughput.
- p95/p99 latency.
- CPU, RAM, GPU, or server cost.
- Coordination overhead.
- Stability under load changes.
- Downstream service utilization.
- Operational complexity and observability.

For example, 8 workers might reach 95% of 16 workers' throughput while using significantly less CPU and achieving better p99 latency. If cost-efficiency or latency is the priority, 8 workers may be the better choice.

### 20.1. Using marginal efficiency

You can examine the incremental gain when scaling resources from `N` to `N+1`:

~~~text
Marginal gain = Throughput(N + 1) - Throughput(N)
Marginal efficiency = Marginal gain / Additional resource cost
~~~

If each added worker yields minimal throughput gain while adding substantial CPU, memory, and operational cost, that scaling point may be uneconomical.

### 20.2. Identifying saturation points

Saturation occurs when adding resources no longer yields meaningful throughput gains or worsens latency. Causes may include:

- Serial portions / critical paths.
- Memory bandwidth.
- Lock or queue contention.
- External service limits.
- CPU quotas or scheduler limits.
- Network communication.
- Load imbalance.

Identify the bottleneck before deciding to add resources or change algorithms.

## 21. Controlled parallel benchmarking workflow

Useful measurements require consistent comparison conditions:

1. **Choose a representative workload:** data, sizes, distributions, and run counts reflecting real usage.
2. **Measure baseline:** record duration and throughput for the reference configuration.
3. **Vary resource counts step by step:** e.g., 1, 2, 4, 8, 16 workers.
4. **Hold other factors steady:** versions, configs, data, CPU affinity, and cache state where possible.
5. **Warm up properly:** avoid comparing initialized runs against cold runs.
6. **Repeat runs:** report medians and distributions, not just a single best run.
7. **Measure latency percentiles:** p50, p95, and p99 if latency-sensitive.
8. **Observe overhead:** run queues, context switches, lock wait, barrier wait, network, memory bandwidth, and queue depth.
9. **Separate startup costs:** measure startup and steady state separately if both phases matter.
10. **Verify correctness:** confirm outputs and side effects still satisfy the contract.

### 21.1. Metrics to report

| Metric | Meaning |
| --- | --- |
| T(1), T(N) | Completion times across configurations. |
| Speedup | Speedup ratio relative to baseline. |
| Efficiency | Speedup divided by resource count. |
| Throughput | Work completed per unit time. |
| p50/p95/p99 latency | Response time distribution. |
| CPU utilization and CPU time | Actual CPU usage. |
| Run queue / runnable wait | CPU competition level. |
| Lock/barrier wait | Coordination wait time. |
| Memory/network traffic | Data movement cost. |
| Queue depth | Pending work volume. |
| Memory footprint | Memory cost of workers and intermediate data. |

## 22. Diagnosing when adding resources does not speed up execution

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Speedup plateaus early | Large serial portion or critical path | Profile each stage, build a dependency graph. |
| Many workers wait on the same lock | Lock contention | Measure lock hold/wait times, shard, or shrink critical sections. |
| Fast workers wait for slow workers | Load imbalance | Inspect task duration distributions, try dynamic scheduling or work stealing. |
| Low CPU yet high elapsed time | I/O, network, lock, or dependency waits | Categorize blocked time and wait reasons. |
| High CPU, flat throughput | Oversubscription, spinning, memory bandwidth, or coherence contention | Check run queues, CPU profiles, and hardware counters. |
| Queues grow while throughput stays fixed | Downstream bottleneck | Measure external service capacity and apply backpressure. |
| Small tasks slow execution down | Dispatch/coordination overhead | Increase granularity, batching, or reduce task count. |
| Aggregation takes long | Aggregation bottleneck | Use local partial results or tree reduction if valid. |
| Adding nodes increases latency | Network, serialization, or remote data | Measure bytes, message counts, network latency, and data locality. |
| Speed fluctuates wildly | Scheduler, quotas, background load, or contention | Repeat benchmarks and observe system-wide metrics simultaneously. |

Do not blindly add workers in every scenario. Identify where time is being spent and apply the matching fix.

## 23. Common misconceptions

**"With N CPUs, a program will be N times faster."** This is only approximated when work is sufficiently parallel and overhead is negligible. Serial portions, critical paths, and contention cap speedup.

**"Concurrency means parallelism."** No. Multiple tasks can progress together over time without executing simultaneously on multiple CPUs.

**"Amdahl says adding CPUs is always useless past a fixed limit."** No. The law models limits for a fixed problem under specific assumptions; scaling workload size can be analyzed with other models such as Gustafson's.

**"Gustafson proves infinite linear speedup is possible."** No. The model still has assumptions; communication, memory bandwidth, imbalance, and real serial portions continue imposing limits.

**"Many small tasks always balance load better."** No. Tasks that are too small let dispatch and synchronization overhead overwhelm useful work.

**"Adding workers always reduces wait time."** No. Workers can contend on locks, CPU, caches, memory bandwidth, or external services.

**"A barrier costs only one instruction."** No. Barriers can stall fast workers waiting for the slowest worker and require coordination across cores or machines.

**"High CPU utilization means the program is doing useful work."** Not necessarily. CPUs can be busy spinning, synchronizing, handling overhead, or retrying work.

**"Higher throughput always means a better experience."** No. p99 latency, queueing, errors, and resource consumption must also be evaluated.

## 24. Self-check questions

**Scenario 1.** A job has a 20% serial portion and an 80% parallel portion. According to Amdahl, what is the maximum ideal speedup as CPU count becomes very large?

The limit is 1 / 0.2 = 5x. The serial portion still takes 20% of reference runtime, so speedup cannot grow unboundedly under the fixed-problem model.

**Scenario 2.** A program runs faster when scaling from 1 to 4 workers, yet slows down at 16. What causes should be investigated?

Possible causes include oversubscription, lock contention, memory-bandwidth saturation, cache-coherence traffic, tasks that are too small, load imbalance, or CPU quota limits. Profile to pinpoint the bottleneck.

**Scenario 3.** Four workers process four chunks and wait at a barrier. Three workers finish in 3 ms, while the last finishes in 15 ms. What does the wait time of the first three workers indicate?

Stage completion time is dictated by the slowest worker. This indicates load imbalance; examine work distribution and options for dynamic splitting or reducing skew.

**Scenario 4.** Creating one task per element of a large array makes the program slower. Why?

The cost of creating, dispatching, queueing, and synchronizing each task can exceed the time to process one element. Group elements into chunks to amortize overhead.

**Scenario 5.** A database has reached maximum throughput. The application doubles worker counts and request queues grow sharply. Will throughput necessarily increase?

No. The database is the bottleneck; extra workers may only increase queued requests and latency. Apply backpressure, concurrency limits, or scale downstream capacity.

**Scenario 6.** When should strong scaling vs. weak scaling be used?

Use strong scaling when keeping problem size fixed and aiming to cut completion time. Use weak scaling when growing problem size alongside resources and evaluating whether completion time stays roughly constant.

**Scenario 7.** Two workers compute independently yet send large amounts of data over the network after every small step. Why might adding nodes fail to help?

Communication latency and bandwidth costs can exceed saved computation time. Increase the compute-to-communication ratio, batch messages, or reduce synchronization frequency if the algorithm permits.

## Summary

Adding resources speeds up execution only when sufficient independent work exists and coordination costs do not outweigh the gains. **Amdahl** shows how serial portions cap speedup for a fixed problem; **Gustafson** helps analyze solving larger problems as resources scale; **work/span** highlights limits imposed by the critical path.

In real systems, coordination overhead stems from task creation and dispatch, scheduling, locks, barriers, communication, data movement, aggregation, and error handling. Granularity, load balance, cache/memory locality, bandwidth, external services, and queueing all shape scalability. To select the right worker or machine count, measure speedup, efficiency, throughput, tail latency, and wait/contention metrics on representative workloads. **The goal is increasing useful completed work at reasonable resource cost**, not simply making worker counts larger.
