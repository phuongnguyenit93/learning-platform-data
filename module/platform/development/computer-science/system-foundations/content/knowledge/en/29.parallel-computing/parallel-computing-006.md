# Load Balancing, Task Granularity, and Scheduling Overhead

When splitting a program into tasks across multiple CPU cores, more workers do not automatically mean a faster program. If one worker gets too much work, others sit idle while it stays busy. If work is split too finely, the system wastes time creating tasks, enqueuing them, waking workers, and synchronizing results. If split too coarsely, redistribution flexibility drops and load easily becomes unbalanced.

Three factors must be designed together:

- **Load balancing:** distributing work so execution units have reasonable workloads and wait times.
- **Task granularity:** the size of each piece of work assigned to a worker.
- **Scheduling overhead:** the time and resources spent creating, queuing, dispatching, synchronizing, and completing tasks.

The goal is not to force every worker to execute the exact same number of tasks at all costs. The goal is to minimize total workload completion time, keep workers doing useful work, curb management overhead, and preserve program correctness.

This lesson builds a cost model, compares static and dynamic scheduling, analyzes chunk sizing, work stealing, and task graphs, and applies them to parallel loops, image processing, and multi-request servers. Learners will also learn how to measure imbalance, overhead, throughput, and latency to choose a strategy fitting the workload.

## 1. Why Is Load Balancing Needed?

Suppose a program has 100 independent jobs and 4 workers. If every job takes exactly 10 ms, assigning 25 jobs per worker looks reasonable. Each worker needs roughly 250 ms and the program finishes around then, excluding management overhead.

However, if job durations vary, equal task counts do not mean equal execution times:

| Worker | Job Count | Time per Job | Total Work Time |
|---|---:|---:|---:|
| A | 25 | 2 ms | 50 ms |
| B | 25 | 3 ms | 75 ms |
| C | 25 | 4 ms | 100 ms |
| D | 25 | 12 ms | 300 ms |

Three workers finish early and wait for D. Total workload time is governed by the slowest worker plus related overheads. This is **load imbalance**.

When job durations vary, the system can dispatch individual tasks or chunks so idle workers pick up more work. Yet pulling tasks from a queue takes time too; if each task takes only a few microseconds and scheduling takes nearly as long, parallel speedup disappears.

### 1.1. Makespan and Idle Time

**Makespan** is the elapsed time from start until the last piece of work finishes. With P workers, let Wᵢ be the actual computation time of worker i; minimum makespan is bounded below by the worker with the heaviest load:

\[
T_{\text{work}} \geq \max_{1 \leq i \leq P} W_i
\]

If total work is W, the ideal bound under equal division is W/P. Real distributions rarely hit this bound exactly because:

- Task durations vary.
- Dependencies prevent tasks from starting early.
- Workers wait for data or resources.
- Task creation and dispatch incur overhead.
- Contention occurs over memory, caches, locks, or bandwidth.

One worker finishing early is not necessarily a bug; what matters is whether useful work remains and whether the cost of fetching new work is smaller than the gain.

### 1.2. Two Common Forms of Imbalance

- **Assignment imbalance:** some workers are given more work or heavier tasks from the start.
- **Runtime/progress imbalance:** execution time shifts due to data, caches, I/O, or events; workers start balanced but diverge later.

Image processing example: each worker processes a group of image rows. If object density varies across regions, some rows require more analysis steps. Server example: each request may trigger a fast cache hit or a slow processing pipeline. Equal request counts do not guarantee equal processing times.

## 2. Cost Model of a Parallel Program

To understand performance, separate useful computation time from parallel management time.

A simple model:

\[
T_P \approx \frac{W}{P} + T_{\text{imbalance}} +
T_{\text{schedule}} + T_{\text{sync}} + T_{\text{communication}}
\]

Where:

- W: total sequential computation work.
- P: number of workers or execution units able to run concurrently.
- T_imbalance: extra time caused by uneven loads.
- T_schedule: cost to create, fetch, and dispatch tasks.
- T_sync: cost of locks, barriers, atomics, or waiting on conditions.
- T_communication: cost of data exchange and data movement.

This is a conceptual reasoning model, not an exact predictive formula for every machine. Components can overlap: a worker waiting on data may simultaneously experience scheduling or contention delays.

### 2.1. Speedup and Efficiency

Speedup measures improvement over sequential execution:

\[
S(P) = \frac{T_1}{T_P}
\]

Efficiency measures how effectively workers are utilized:

\[
E(P) = \frac{S(P)}{P}
\]

For instance, if 1 worker takes 8 seconds and 4 workers take 3 seconds:

- Speedup = 8/3 ≈ 2.67.
- Efficiency = 2.67/4 ≈ 0.67, or about 67%.

The shortfall from ideal can come from sequential sections, imbalance, scheduling overhead, synchronization, or memory limits. You cannot pinpoint the cause from speedup and efficiency alone; deeper profiling is needed.

### 2.2. Amdahl and Non-Parallelizable Work

If a fraction f of the workload is strictly sequential, ideal speedup is bounded by:

\[
S(P) \leq \frac{1}{f + \frac{1-f}{P}}
\]

Scheduling overhead and load imbalance push actual time above this ideal bound. Adding workers cannot fix sequential work, nor does it automatically fix unevenly distributed work.

## 3. Task Granularity

**Granularity** describes the size of work a scheduler assigns to a worker at one time:

- **Coarse-grained:** each task performs substantial work and runs relatively long.
- **Fine-grained:** each task performs little work and finishes quickly.

Example processing one million elements:

- Coarse-grained: split into 4 segments; each worker handles 250,000 elements.
- Fine-grained: split into 10,000 chunks of 100 elements each.

Coarse granularity reduces scheduling operations but risks imbalance if segment durations differ. Fine granularity improves distribution flexibility but increases task fetches, queue updates, synchronization, and metadata management.

### 3.1. Why Do Overly Small Tasks Slow Programs Down?

Suppose a task takes 5 microseconds to compute and 2 microseconds to create and dispatch. Nearly 29% of total task time goes to management:

\[
\frac{2}{5+2} \approx 0{,}286
\]

If computation is only 1 microsecond, the same 2-microsecond overhead takes 2/3 of total time. Increasing task count then slows the program down.

Overly small tasks can also cause:

- More queue lock acquisitions or atomic operations.
- More task objects and metadata memory usage.
- More context switches or wakeups when using worker threads.
- Poorer cache locality as data fragments or migrates across workers.
- Higher result-aggregation cost.

### 3.2. Why Do Overly Large Tasks Also Slow Programs Down?

Overly large tasks can:

- Keep one worker busy long after others finish.
- Delay opportunities to redistribute remaining work.
- Increase single-request latency in shared-worker systems.
- Reduce responsiveness for cancellation, prioritization, or load shedding.
- Increase temporary memory held per task.

Appropriate granularity depends on processing time, variance, scheduler cost, worker count, data layout, and latency targets.

## 4. Chunks and Chunk Size

Many systems avoid dispatching individual elements and instead dispatch a **chunk** of multiple elements or micro-tasks.

With N elements and chunk size C, the approximate number of chunks is:

\[
K = \left\lceil \frac{N}{C} \right\rceil
\]

Large chunks:

- Fewer fetches and lower overhead.
- Better locality when consecutive elements sit adjacent in memory.
- Higher imbalance risk if per-element duration varies.

Small chunks:

- More redistribution opportunities.
- Shrinks the tail work left on slow workers at the end.
- Increases scheduling overhead and can hurt locality.

A common starting heuristic is creating more chunks than workers to allow balancing, without creating so many that the scheduler bottlenecks. This is only a starting point for benchmarking, not a universal optimum.

### 4.1. Chunk Size Example

Suppose there are 1,000,000 elements and 8 workers:

| Chunk Size | Approx. Chunks | Characteristics |
|---:|---:|---|
| 125,000 | 8 | One chunk per worker; low overhead, hard to rebalance |
| 25,000 | 40 | Multiple opportunities to grab new chunks |
| 1,000 | 1,000 | More flexible, noticeably more scheduling calls |
| 10 | 100,000 | Huge chunk count; overhead risks dominating |

If per-element time is uniform, large chunks make sense. If durations skew heavily, smaller chunks or dynamic scheduling can improve makespan.

## 5. Static Scheduling

With **static scheduling**, work is partitioned and assigned to workers upfront or at loop entry. Each worker knows its share without repeatedly pulling from a shared queue.

Example splitting 16 elements across 4 workers:

    Worker 0: 0 1 2 3
    Worker 1: 4 5 6 7
    Worker 2: 8 9 10 11
    Worker 3: 12 13 14 15

Advantages:

- Low scheduling overhead.
- Predictable assignment.
- Preserves good locality when each worker handles contiguous memory.
- Well suited when elements have nearly equal cost.

Limitations:

- Adapts poorly if per-element runtime varies.
- Workers finishing early may wait on the slowest worker.
- Skewed data can cause severe imbalance.

### 5.1. Static Block vs. Static Cyclic

Work can be split into contiguous blocks or assigned round-robin:

    Block:
      W0: 0 1 2 3
      W1: 4 5 6 7
      W2: 8 9 10 11
      W3: 12 13 14 15

    Cyclic:
      W0: 0 4 8 12
      W1: 1 5 9 13
      W2: 2 6 10 14
      W3: 3 7 11 15

Block scheduling generally has strong locality when adjacent elements touch nearby memory. Cyclic scheduling spreads heavy elements more evenly if cost follows a periodic pattern by index, though it can reduce spatial locality.

## 6. Dynamic Scheduling

With **dynamic scheduling**, workers pull tasks from a queue when ready. Workers finishing early keep taking work instead of idling.

Model:

    Task queue: [T1][T2][T3][T4][T5]...
                  |   |   |   |
                  v   v   v   v
                 W0  W1  W2  W3

Advantages:

- Adapts better to uneven task durations.
- Idle workers stay productive.
- Reduces idle time from inaccurate initial estimates.

Limitations:

- Each task fetch has overhead.
- Shared queues can suffer contention.
- Execution order is unpredictable.
- Locality can suffer as workers pull data from scattered regions.

Dynamic scheduling fits when per-element cost varies or cannot be predicted upfront. When tasks are tiny, group them into chunks to cut queue accesses.

## 7. Guided Scheduling and Hybrid Policies

**Guided scheduling** typically starts with large chunks and shrinks chunk size as remaining work decreases. The aim is low overhead early in the loop while preserving balance toward the end.

Visualizing the progression:

    Loop start:   [large chunk] [large chunk] [large chunk]
    Loop middle:  [med chunk] [med chunk] [med chunk]
    Loop end:     [small] [small] ...

Exact chunk sizing depends on implementation and minimum chunk parameters. Guided scheduling is not always faster than dynamic; benchmark on real workloads.

Systems may also support:

- **Work queue:** all workers pull from one shared queue.
- **Per-worker queue:** each worker keeps its own queue to cut contention.
- **Work stealing:** idle workers pull tasks from another worker's queue.
- **Priority scheduling:** higher-priority tasks run first.
- **Affinity-aware scheduling:** prefers running tasks near their data or on the CPU that previously ran them.

Policies can combine: for instance, per-worker queues, work stealing when empty, and affinity hints to preserve locality.

## 8. Work Stealing

**Work stealing** is a strategy where each worker typically owns a private task queue. A worker pulls from its own queue; when out of work, it searches and takes a task from another worker.

Model:

    Queue W0: [A][B][C]       Queue W1: [D]
           |                       |
           v                       v
          W0                      W1
                                   |
                                   | out of work
                                   v
                            steal a task from W0

Work stealing reduces contention on a single global queue and adapts to irregular task durations. It is widely used in task runtimes, fork-join frameworks, and parallel schedulers.

### 8.1. Why Steal From the Opposite End of a Queue?

A common design uses a deque (double-ended queue) per worker:

- The owner pushes and pops from one end in a locality-friendly order.
- Thieves steal from the opposite end.

This reduces conflicts when owner and thief operate concurrently, though exact mechanics depend on the algorithm and data structure. Not every runtime uses the same push/pop ends.

### 8.2. Limits of Work Stealing

Work stealing is not zero-cost:

- Searching for busy workers and stealing takes time.
- Multiple thieves can contend on the same victim queue.
- Migrating a task to another worker can cause cold-cache misses.
- Tasks with unmet dependencies cannot run immediately.
- For tiny workloads, steal overhead can exceed remaining computation.

Consequently, work stealing is usually paired with adequate task granularity and affinity hints where beneficial.

## 9. Task Graphs and Critical Path

Not all tasks are independent. Some cannot start until predecessors finish. Programs can be represented as a **task graph**:

    A -----> C -----> E
      \       ^
       \     /
        -> B

In this diagram, C requires A and B to finish first; E requires C. Edges represent dependencies.

The **critical path** is the longest dependency chain by total task duration. Regardless of worker count, completion time cannot be shorter than the critical path length:

\[
T_P \geq T_{\text{critical path}}
\]

If a task on the critical path slows down, the entire program lengthens. Balancing task counts across workers cannot overcome this sequential dependency limit.

### 9.1. Pipeline Example

A data processing pipeline may consist of:

1. Read data.
2. Decode.
3. Transform.
4. Compress.
5. Write output.

Different items pass through stages concurrently. Within one item, however, compression must wait for transformation to finish. If one stage is much slower, it becomes the bottleneck and builds a queue upstream.

### 9.2. Granularity in Task Graphs

Overly large tasks limit available parallel branches. Overly small tasks inflate node counts, edges, metadata, and graph management cost. Choose granularity to:

- Keep enough ready tasks for available workers.
- Avoid excessive empty or ultra-short tasks.
- Preserve required dependencies without adding unnecessary barriers.
- Keep data close to the worker consuming it.

## 10. Where Does Scheduling Overhead Come From?

Scheduling overhead is the management work required to get tasks to execution and collect results. It can include:

- Allocating task objects, closures, or futures.
- Enqueuing and dequeuing tasks.
- Synchronizing queues with mutexes or atomics.
- Waking sleeping workers.
- Context switching between threads.
- Tracking task state, dependencies, and cancellation.
- Reclaiming memory or releasing resources post-task.
- Transferring data and migrating tasks between CPUs.

### 10.1. Fixed Cost vs. Per-Task Cost

An approximate model for N tasks:

\[
T_{\text{overhead}} \approx T_{\text{startup}} +
N \cdot t_{\text{schedule}} + T_{\text{sync}}
\]

Where t_schedule is the average cost to create, enqueue, and dequeue one task. This is only an approximation; actual cost varies with contention, queue size, and worker state.

If each task takes t_work computation time, the overhead ratio is roughly:

\[
R = \frac{t_{\text{schedule}}}
{t_{\text{work}} + t_{\text{schedule}}}
\]

When t_work is small, R rises. Batching multiple work units into one chunk reduces scheduling frequency.

### 10.2. Worker Startup and Thread Pools

Spawning a new thread or process per task incurs stack allocation, runtime initialization, and OS registration costs. A **thread pool** keeps a reusable worker group ready:

- Producers submit tasks to a queue.
- Idle workers pull tasks.
- Workers run tasks and return to the queue.

Thread pools cut repeated thread creation/teardown costs, yet have finite capacity. If tasks block for long periods or the pool is too small, queues grow and latency climbs. If the pool is too large, oversubscription and contention hurt throughput.

### 10.3. Barriers and Global Synchronization

Barriers force workers to wait until all members reach the same point. Barriers fit phased algorithms cleanly, yet one slow worker stalls everyone else.

If a loop has many small barriers, waiting and synchronization costs become significant. Where possible, task dependencies or pipelines can reduce global synchronization while preserving data dependencies.

## 11. Locality, Caches, and NUMA

Distributing work solely by task count ignores data placement. CPUs run much faster when data resides in nearby caches. If tasks bounce across workers or read remote memory, performance can drop even when task counts look balanced.

### 11.1. Cache Locality

When consecutive elements share cache lines, a worker handling a contiguous block gets good cache utilization. Static block scheduling naturally enjoys this advantage.

Conversely, cyclic scheduling or tiny dynamic chunks can cause multiple workers to touch interleaved regions, increasing cache misses and cache-line bouncing.

### 11.2. False Sharing

**False sharing** occurs when workers update distinct variables located on the same cache line. The CPU must transfer cache-line ownership between cores, hurting performance even though no logical race exists on the same variable.

Example:

~~~c
struct Counters {
    long count_a;
    long count_b;
};
~~~

If worker A continually updates count_a and worker B updates count_b, both variables may share a cache line. Padding or aligning data to cache-line boundaries reduces false sharing, though measure first since padding increases memory usage and depends on architecture.

False sharing is a performance issue, not a data race. Two threads still update separate variables correctly, just slowly due to cache coherence traffic.

### 11.3. NUMA

On NUMA (Non-Uniform Memory Access) systems, RAM access time depends on memory location relative to the CPU socket or node. A worker running on one node while repeatedly reading memory on another suffers higher latency and lower bandwidth.

Strategies:

- First-touch: initialize data on the node whose worker will use it.
- CPU affinity: keep workers pinned near the CPU or node holding their data.
- Partition by NUMA node.
- Limit task migration when datasets are large and locality matters.

Overly rigid affinity can prevent load balancing when one node is overloaded. Balance locality against work mobility.

## 12. Parallel Loop Example with OpenMP

OpenMP offers scheduling policies for parallel loops. Example:

~~~c
#include <omp.h>
#include <stdio.h>

int main(void) {
    const int n = 1000000;
    double sum = 0.0;

    #pragma omp parallel for reduction(+:sum) schedule(static)
    for (int i = 0; i < n; ++i) {
        sum += 1.0 / (i + 1);
    }

    printf("sum = %.6f\n", sum);
    return 0;
}
~~~

reduction specifies how per-worker local values are combined without unsynchronized concurrent writes to sum. schedule(static) assigns iterations statically.

### 12.1. Static, Dynamic, and Guided

You can swap the schedule clause:

~~~c
#pragma omp parallel for schedule(static)
for (int i = 0; i < n; ++i) {
    work(i);
}

#pragma omp parallel for schedule(dynamic, 64)
for (int i = 0; i < n; ++i) {
    work(i);
}

#pragma omp parallel for schedule(guided, 64)
for (int i = 0; i < n; ++i) {
    work(i);
}
~~~

- static: assigns iterations upfront; an optional chunk size may be specified.
- dynamic: workers pull the next chunk after finishing the current one; 64 specifies the chunk size here.
- guided: chunks typically start large and shrink, never going below the specified minimum chunk size (except possibly the final chunk).

Exact distribution details depend on the OpenMP implementation and schedule variant. When no chunk size is given, the implementation applies OpenMP defaults.

### 12.2. Choosing a Schedule by Workload

| Workload Characteristics | Policy Worth Trying | Rationale |
|---|---|---|
| Uniform iteration cost | static | Low overhead and strong locality |
| Highly variable, unpredictable cost | dynamic | Idle workers pull more chunks |
| Reduce early overhead, balance at the tail | guided | Large chunks first, smaller later |
| Block-level data locality | static (blocked) | Keeps data regions near workers |
| Periodic cost variation | static cyclic or dynamic | Measure based on data distribution |

Do not pick dynamic solely out of habit for load balancing. If static already balances well with better locality, dynamic can make the program slower.

## 13. Thread Pool and Task Queue Example

A thread pool typically includes:

- A queue holding pending tasks.
- A group of worker threads.
- Synchronization so workers dequeue tasks safely.
- Result, exception, or completion reporting.
- A policy bounding pending tasks.

Model:

    Producer
       |
       | submit(task)
       v
    +--------------------+
    | Task queue         |
    +--------------------+
      |       |       |
      v       v       v
     W0      W1      W2
      |       |       |
      +-------+-------+
              |
              v
       Result / completion

### 13.1. Unbounded Queues Can Cause Problems

If producers enqueue tasks faster than workers complete them, the queue grows continuously. Consequences:

- Memory consumed by queued tasks and attached payloads climbs.
- Queue wait time before execution starts grows.
- Request latency rises even though workers stay busy.
- Under overload, the system can exhaust memory or become unresponsive.

**Bounded queues** cap pending tasks. When full, producers must block, slow down, reject work, or apply backpressure.

### 13.2. Choosing Worker Count

For CPU-bound workloads, initial worker counts are often tested around the number of available logical processors. Yet this is only an experimental baseline:

- SMT is not equivalent to adding a full physical core.
- Runtimes may impose their own concurrency limits.
- Processes may face CPU quotas from containers or cgroups.
- Workers may stall on memory bandwidth or locks.
- Background system tasks also consume CPU.

For I/O-bound workloads, more workers than logical processors may be needed since many sit waiting. However, excessive workers increase concurrent connections, memory pressure, and backend contention.

### 13.3. Avoiding Pool Starvation

Pool starvation occurs when all workers are occupied by tasks waiting for other tasks that also need the same pool to run. For example, every worker submits a subtask and blocks waiting for it; with no free workers left to run subtasks, the system deadlocks.

Solutions include:

- Avoid blocking workers waiting on subtasks in the same pool.
- Use async continuations or allow waiting workers to execute other tasks.
- Separate pools by task type when justified and clearly bounded.
- Use structured concurrency or task runtimes with dependency-aware scheduling.

Splitting into many pools is not automatically better: it can fragment resources and leave one pool idle while another overloads.

## 14. Granularity in Real-World Processing Patterns

### 14.1. Image Processing

An 8,000 × 8,000 pixel image can be divided into tiles:

- Large tiles: fewer tasks, strong locality, but heavy regions can slow individual workers.
- Small tiles: more distribution opportunities, better balance across varying complexity, but more overhead and tile boundaries.

If filters read neighboring pixels, tiles need halo/overlap regions so workers have border data. When merging outputs, avoid overwriting overlapping regions incorrectly.

### 14.2. Dataset Processing

For large numeric arrays, contiguous blocks leverage caches and prefetchers. If per-element compute cost is uniform, static blocks are a solid starting point.

If certain elements trigger heavy branches, dynamic chunking reduces imbalance. However, overly small chunks scatter reads and hurt locality.

### 14.3. Request-Handling Servers

Requests are heterogeneous: cache reads finish quickly, external service calls wait long, report generation demands heavy CPU and RAM.

A server might use:

- An event loop for sockets and I/O.
- A thread pool for blocking or CPU-bound work.
- Bounded queues to cap pending work.
- Priorities or deadlines for critical request classes.
- Rate limiting and admission control to shed overload.

If all requests share a single FIFO queue, a long request at the head stalls short requests behind it (head-of-line blocking). Separate queues by work class, priority, or deadline help, provided low-priority groups are protected from starvation.

## 15. Priority, Deadlines, and Fairness

Not all tasks share equal importance. Schedulers may consider:

- Priority: relative importance.
- Deadline: when a task should finish.
- Fairness: share of CPU or worker time across tasks/tenants.
- Age: how long a task has waited.
- Cost estimate: expected time or resource usage.

### 15.1. Priority Inversion and Starvation

If a low-priority task holds a lock needed by a high-priority task, the high-priority task must wait. This is priority inversion. Conversely, if a scheduler endlessly picks high-priority tasks, low-priority tasks suffer starvation.

Mitigation policies:

- Aging: gradually raise priority as wait time grows.
- Capping worker occupancy time.
- Priority inheritance where supported by mutexes and schedulers.
- Per-group or per-tenant quotas.
- Avoiding holding locks across long I/O waits.

### 15.2. Deadline Scheduling

For tasks with deadlines, schedulers may prioritize earliest-deadline work. Yet an imminent deadline does not guarantee completion in time; cost estimation and admission control are required.

In real-time systems, proving deadline compliance requires real-time modeling and worst-case execution time (WCET) bounds. Deadline-priority scheduling alone cannot meet all deadlines under overload.

## 16. Backpressure and Admission Control

When arrival rate exceeds processing rate for long enough, queues grow. No scheduling policy can process unbounded overload beyond capacity.

**Backpressure** slows or limits producers so they do not push more work into an overloaded system. **Admission control** decides whether to accept or immediately reject new tasks.

Common policies:

- Cap queued task counts.
- Cap active task counts.
- Reject requests with overload codes or retry-after headers.
- Degrade processing quality under heavy load if business rules permit.
- Limit concurrency per tenant or task class.
- Use timeouts and deadlines to drop expired work.

Long queues can make throughput look high briefly while latency spikes. Bounding queues keeps wait times controllable and prevents memory exhaustion.

## 17. Measuring Load Balancing and Scheduling

Granularity cannot be chosen by guesswork. Measure both computation time and management cost.

### 17.1. Key Metrics

- **Makespan:** time from start until the final task finishes.
- **Throughput:** tasks completed per unit time.
- **Latency:** time from task arrival to completion; inspect p50, p95, and p99.
- **Queue wait:** time a task spends waiting in a queue before running.
- **Execution time:** time workers spend actually running tasks.
- **Worker utilization:** fraction of time workers perform useful work.
- **Scheduling overhead:** time creating, dispatching, and managing tasks.
- **Imbalance:** variance in work times across workers.
- **Memory bandwidth/cache misses:** helps spot memory and locality bottlenecks.

### 17.2. Measuring Imbalance

If Wᵢ is the time worker i spends on useful work, a simple metric is:

\[
I = \frac{\max_i W_i}{\frac{1}{P}\sum_i W_i}
\]

I close to 1 indicates useful work time is fairly even across workers. I much greater than 1 shows at least one worker bears far more load than average.

This metric does not capture wait time, overhead, or critical paths on its own. Record worker idle time and queue wait time alongside it.

### 17.3. Controlled Benchmarking

A measurement workflow:

1. Choose a representative workload and fix input data.
2. Run a sequential version as a baseline.
3. Measure static scheduling across several chunk sizes.
4. Measure dynamic and guided with the same worker count.
5. Vary worker count around available logical CPUs.
6. Repeat multiple runs with warm-up and record latency percentiles.
7. Verify output equivalence across all configurations.
8. Record CPU utilization, context switches, cache misses, or memory bandwidth where tools allow.
9. Retest with inputs of varying skew.

Never compare a warm-cache run against a cold-cache run, or runs under shifting background load. Report hardware, runtime, compiler, and worker counts.

## 18. Simple Python Benchmark Example

The code below shows how to measure chunk-size effects when chunks are queued onto a ProcessPoolExecutor. Free workers pull the next task from the pool; this demonstrates application-level queue dispatch rather than a complete comparison of a parallel runtime's static/dynamic policies. Multiple processes are used because standard CPython builds with the GIL cannot run CPU-bound bytecode in parallel across threads.

~~~python
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter

def work_range(bounds):
    start, end = bounds
    total = 0
    for value in range(start, end):
        total += (value % 97) * (value % 89)
    return total

def make_chunks(total_items, chunk_size):
    return [
        (start, min(start + chunk_size, total_items))
        for start in range(0, total_items, chunk_size)
    ]

def run_benchmark(total_items, chunk_size, workers):
    chunks = make_chunks(total_items, chunk_size)
    start_time = perf_counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(work_range, chunks))
    elapsed = perf_counter() - start_time
    return sum(results), elapsed, len(chunks)

if __name__ == "__main__":
    total_items = 2_000_000
    workers = 4

    for chunk_size in (500_000, 100_000, 20_000, 5_000):
        result, elapsed, chunk_count = run_benchmark(
            total_items, chunk_size, workers
        )
        print(
            f"chunk={chunk_size:>7}, tasks={chunk_count:>4}, "
            f"time={elapsed:.3f}s, result={result}"
        )
~~~

This example has several limitations:

- Every chunk has nearly identical compute cost, so static partitioning may already suffice.
- ProcessPoolExecutor incurs serialization, argument passing, IPC, and worker startup costs.
- The pool is recreated per iteration so timings include startup; to measure task time alone, keep the pool alive across trials.
- Results depend on CPU, OS, Python runtime, and machine load.
- This is not a universal benchmark for concluding optimal chunk sizes across all workloads.

To simulate skewed workloads, replace work_range with a function whose computation depends on start or input values. Comparing chunk distributions and per-worker timing skew then becomes much more informative.

## 19. Practical Workflow for Selecting Granularity

A pragmatic approach:

1. **Measure baseline:** establish sequential runtime and parallelizable share.
2. **Pick a natural data unit:** such as array blocks, image tiles, request batches, or task-graph nodes.
3. **Start with static:** when work cost is fairly uniform, use static for low overhead.
4. **Measure per-worker time:** if clear imbalance appears, try smaller chunks or dynamic/guided.
5. **Watch overhead:** if task counts climb while throughput drops, increase chunk size or batch tasks.
6. **Check locality:** inspect cache misses, NUMA, and memory access times.
7. **Tune worker count:** avoid oversubscription and respect deployment CPU limits.
8. **Bound queues:** for continuous arrivals, apply backpressure and admission control.
9. **Verify correctness:** check races, result ordering, dependencies, and cancellation handling.
10. **Re-measure under representative load:** never tune solely from microbenchmarks.

The goal is finding a balance among distributability, overhead, locality, and overall system latency.

## 20. Task Schedulers and OS CPU Schedulers Are Two Distinct Layers

A parallel application typically involves two scheduling layers:

1. **The runtime/framework task scheduler** decides which task runs on which worker.
2. **The OS CPU scheduler** decides which software/worker thread runs on which logical processor.

Model:

    Application tasks
          |
          v
    Task scheduler / runtime
          |
          v
    Worker threads
          |
          v
    OS CPU scheduler
          |
          v
    Logical processors / CPU cores

The task scheduler can balance tasks across workers, yet does not fully control the OS CPU scheduler. If other processes are active on the host, worker threads may wait for CPU even when the task queue has work.

Conversely, the OS CPU scheduler fairly allocates CPU time across threads without understanding business semantics of tasks. It does not know task A is a heavy image tile or task B has an urgent deadline unless the application supplies hints via priorities or platform policies.

Therefore, when workers appear slow, diagnose which layer is responsible:

- The task queue has no ready work.
- The task scheduler has queue contention.
- Workers are blocked on locks or data.
- Worker threads are runnable but not scheduled by the OS.
- CPUs are capped by quotas or affinity masks.
- CPUs are active but bottlenecked by memory bandwidth or cache misses.

## 21. Work-Conserving and Fairness

A scheduler is **work-conserving** if it tries never to leave an eligible worker idle while ready tasks exist. This helps minimize idle time, though it can conflict with locality or fairness.

For example, worker W0 sits near task T's data. If W1 goes idle and takes T right away, idle time drops, but data may have to cross caches or NUMA nodes. Holding T for W0 preserves locality at the cost of W1 waiting.

**Fairness** governs how resource opportunities are shared. A scheduler optimizing total makespan might starve a specific task or tenant. Conversely, prioritizing fairness can lengthen overall completion time.

System design should clarify priorities:

- Maximize total throughput.
- Minimize p99 latency.
- Ensure fair resource shares per tenant.
- Meet deadlines.
- Preserve locality and limit data movement.

No single policy optimizes all goals simultaneously.

## 22. Determinism and Completion Order

When using dynamic scheduling or work stealing, the order in which tasks start and finish can vary across runs. If a program assumes tasks always complete in submission order, results may break.

For example, tasks A and B update a shared structure. Without synchronization or partitioned data, interleaving can alter results. Even when tasks are data-independent, results returned from workers can arrive out of submission order.

Ways to manage this:

- Attach sequence numbers or input indices to results.
- Collect results by index rather than completion order.
- Use reductions with appropriate associative operators.
- Keep tasks independent and avoid mutating shared state where possible.
- Synchronize properly when multiple tasks modify shared data.

For floating-point addition, summation order can change results due to rounding error. Parallel reductions can yield slightly different values from sequential runs even without race conditions. When strict reproducibility is required, use deterministic reduction algorithms and appropriate numerical rules.

## 23. Lab: Finding a Suitable Chunk Size

Run this exercise on a workload divisible into independent parts, such as array processing, image filtering, or segment summation.

### Part A — Establish Baseline

1. Write a sequential version.
2. Record runtime, output, and data size.
3. Repeat multiple times and take the median, plus p95 if runs are long enough.
4. Keep inputs identical across subsequent configurations.

### Part B — Static Block Partitioning

1. Divide data into P equal blocks for P workers.
2. Measure per-worker execution times.
3. Compute makespan and the imbalance index.
4. Verify locality and final output.

### Part C — Try Smaller Chunks

1. Split data into more chunks than workers.
2. Use a dynamic queue or dynamic scheduler.
3. Measure queue wait, execution, and overhead times.
4. Step chunk size up and down.
5. Find the point where imbalance reduction still justifies added overhead.

### Part D — Try a Skewed Workload

1. Generate data where certain elements require heavier computation.
2. Compare static, dynamic, and guided.
3. Observe which workers finish early and which form the critical tail.
4. Test work stealing if the runtime supports it.
5. Check whether dynamic scheduling hurts locality or increases cache misses.

### Part E — Vary Worker Count

1. Run with 1, 2, 4, 8 workers or counts suited to your machine.
2. Record speedup and efficiency.
3. Check CPU quotas if running inside a container.
4. Observe whether throughput plateaus as workers increase.
5. Explain causes using overhead, memory bandwidth, synchronization, or sequential sections.

### Deliverables

- Sequential and parallel source code.
- Results table across worker counts and chunk sizes.
- Per-worker times or worker utilization chart.
- Analysis of imbalance and scheduling overhead.
- Chosen scheduling policy and explanation of trade-offs.
- Verification proving output correctness.

## 24. Common Misconceptions

- **Equal task counts mean balanced execution times.** Varying task durations can leave workers unevenly loaded.
- **Dynamic scheduling is free.** Dequeuing, synchronization, and data movement all add overhead.
- **Smaller tasks are always better.** Overly small tasks let scheduler overhead dominate runtime.
- **Larger tasks are always better.** Large tasks restrict redistribution and lengthen the critical tail.
- **Adding workers guarantees higher throughput.** Sequential fractions, memory bandwidth, locks, or quotas can cap scaling.
- **Work stealing eliminates all imbalance.** Dependent tasks, indivisible long tasks, and locality still limit balance.
- **Static scheduling is always inflexible.** On uniform workloads, static cuts overhead and preserves strong locality.
- **An unbounded queue keeps the system stable.** Queues grow without bound whenever arrival rate exceeds capacity.
- **Task schedulers and CPU schedulers are the same.** Runtimes dispatch tasks to workers; the OS schedules worker threads onto CPUs.
- **High worker utilization means good performance.** Workers may be spinning, waiting on locks, or doing redundant work.
- **High throughput guarantees low latency.** Deep queues can boost temporary throughput while wrecking p95/p99 latency.
- **Task completion order matches submission order.** Result collection and shared data handling must account for out-of-order completion.

## 25. Self-Check

1. How does load imbalance affect makespan?
2. Why can equal task counts still cause imbalance?
3. What is task granularity? What are the drawbacks of tasks being too small or too large?
4. How does chunk size affect scheduling frequency and locality?
5. How do static, dynamic, and guided scheduling differ in distributing work?
6. How does work stealing operate, and why do runtimes use per-worker queues?
7. How do task graphs and critical paths limit speedup?
8. What costs make up scheduling overhead?
9. What costs do thread pools save, and how can pool starvation happen?
10. How does false sharing differ from a data race?
11. How does NUMA locality affect task distribution?
12. Why should task schedulers and CPU schedulers be analyzed as two layers?
13. How do bounded queues and backpressure protect systems from overload?
14. Why must queue wait, p95/p99 latency, and worker idle time be measured alongside throughput?
15. When is static scheduling better suited than dynamic scheduling?

After completing this lesson and lab, learners can explain the relationship among load balance, granularity, and scheduling overhead; choose among static, dynamic, guided, or work stealing; spot bottlenecks from dependencies, locality, and NUMA; and measure and tune worker counts, chunk sizes, and queue policies based on actual workloads.
