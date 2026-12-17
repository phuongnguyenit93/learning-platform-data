# More Threads Do Not Automatically Guarantee Faster Completion

## Learning Objectives

In the **Common Misconceptions** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Languages**, this lesson helps you:

1. Distinguish concurrency, parallelism, threads, and tasks.
2. Understand why increasing thread count can improve responsiveness without necessarily reducing completion time.
3. Recognize the costs of thread creation, context switching, synchronization, and resource contention.
4. Explain the effects of available CPUs, memory bandwidth, caches, and I/O.
5. Understand speedup limits imposed by sequential portions and shared bottlenecks.
6. Distinguish throughput, latency, response time, and tail latency when evaluating performance.
7. Identify oversubscription, queueing, lock contention, starvation, and false sharing.
8. Choose concurrency levels based on workload characteristics and actual resources.
9. Design controlled measurements to verify whether adding workers genuinely improves the system.

> **Scope:** Runtime in this module is the execution environment of **programs and software in general**, not belonging to any single programming language. "Thread" here refers to an execution unit such as an OS thread, runtime thread, or worker; "task" is a unit of work that a scheduler can execute on one or more workers. Exact mechanisms depend on the runtime, operating system, hardware, and application concurrency model.

## 1. Misconception: Increasing Threads Makes the Program Run Faster

A program has one worker processing jobs. A developer increases it to 4, 8, or 32 workers and expects completion time to drop proportionally.

Possible outcomes:

- Throughput rises because multiple independent jobs are processed simultaneously.
- Latency of some requests drops because waiting times overlap.
- Performance barely changes because work is constrained by a shared resource.
- Performance degrades because scheduler, synchronization, and context-switching overhead rise.
- The system becomes unstable due to overloaded queues, memory, or connection pools.

Thread count is only one parameter of a system. Speed also depends on how parallelizable the work is, which resource is limiting, and the cost of coordinating across threads.

**More threads create additional concurrent execution capacity; they do not automatically create more CPUs, memory bandwidth, connections, or dependency processing capacity.**

## 2. Distinguishing Concurrency and Parallelism

Two frequently confused concepts:

- **Concurrency:** multiple tasks have overlapping execution timelines; the system can switch between them.
- **Parallelism:** multiple tasks genuinely execute at the exact same instant on separate processing units.

A single CPU core can interleave execution of multiple threads. This is concurrency even though at any given instant the core executes only one instruction stream. On a multi-core machine, threads can execute in parallel.

~~~mermaid
flowchart TD
    A["Multiple jobs"] --> B["Concurrency"]
    B --> C["Interleaved / overlapping progress"]
    B --> D["Parallelism when simultaneous processing units exist"]
    C --> E["One core can serve multiple threads over time"]
    D --> F["Multiple cores can execute multiple threads simultaneously"]
~~~

Concurrency remains useful when work must wait on I/O. While one thread waits on the network, another worker can use the CPU. However, if all work needs the same CPU core and has negligible wait time, adding threads does not increase that core's compute capacity.

## 3. Threads, Workers, and Tasks Are Not the Same

- **Thread:** an execution unit scheduled by the runtime or operating system.
- **Worker:** a component that picks up and executes work; may be bound to a thread or an execution context.
- **Task/job:** a logical unit of work, typically placed into a queue or scheduler.
- **Process:** a unit with its own address space and operating system resources.

A system can have thousands of tasks while using only a finite pool of workers. A task does not necessarily map 1:1 to an OS thread.

### Why Distinguish Them?

Increasing pending tasks is not the same as increasing threads. A task can sit in a queue without consuming CPU. Increasing workers increases execution contexts capable of running work; if workers exceed needed resources, management overhead can rise.

When reading configuration, identify whether the number being increased is:

- Maximum concurrent accepted tasks.
- Active workers.
- OS threads.
- Processes.
- Allowed concurrent in-flight requests.

These limits impact the system differently.

## 4. Limited by Available CPUs

For CPU-bound workloads, multiple threads can run in parallel only when matching processing units exist.

If a machine has 4 available cores yet a program spawns 40 CPU-bound threads, the operating system must time-slice CPU across many more threads. Only a subset runs at any instant; the rest remain runnable or waiting.

Available CPUs may be lower than physical core count due to:

- Container CPU quotas or CPU affinity.
- A VM provisioned with a specific number of vCPUs.
- Process restrictions from the scheduler or job manager.
- Other processes consuming CPU.
- CPU capacity reserved for the kernel and system services.

Therefore, do not choose worker count solely from the machine's advertised core count.

### Logical CPUs vs. Physical Cores

One core can expose multiple hardware threads/logical CPUs. Logical CPUs share part of the core's execution resources, so two logical CPUs do not always deliver the performance of two independent physical cores.

Logical CPU count is useful data, yet you must benchmark on real workloads to find the beneficial parallelism level.

## 5. Sequential Portions Limit Speedup

Not all work can be split across threads. Sequential parts include:

- Initialization and reading configuration.
- Updating a shared state.
- Writing outputs in a mandatory order.
- Waiting on a single dependency.
- Code sections holding an exclusive lock.
- Aggregating results after workers finish.

**Amdahl's Law** describes the idealized speedup limit when part of the work cannot be parallelized.

\[
S(N)=\frac{1}{(1-P)+\frac{P}{N}}
\]

Where:

- \(P\) is the parallelizable fraction of work.
- \(1-P\) is the sequential fraction.
- \(N\) is the ideal number of parallel processing units.
- \(S(N)\) is the speedup compared to running on one processing unit.

For example, if 30% of time is sequential and 70% is parallelizable:

| Ideal processing units | Max speedup per model |
| ---: | ---: |
| 1 | 1.00x |
| 2 | 1.54x |
| 4 | 2.11x |
| 8 | 2.58x |
| 16 | 2.91x |
| 32 | 3.11x |

Even as processing units grow very large, the sequential portion remains. This formula is an idealized model; real-world costs from threads, scheduling, memory, and synchronization can lower actual speedup.

## 6. Costs of Creating, Managing, and Terminating Threads

Threads typically require:

- A stack or corresponding runtime memory region.
- Thread-local state.
- Scheduler metadata.
- Runtime and OS contexts.
- Synchronization resources.
- Startup, teardown, and reclamation costs.

Spawning a new thread for every tiny piece of work can make management overhead larger than the work itself.

### Thread Pools

A thread pool reuses a group of workers instead of repeatedly creating and destroying threads:

~~~mermaid
flowchart TD
    A["Request / task"] --> B["Bounded work queue"]
    B --> C["Worker pool"]
    C --> D["Worker 1"]
    C --> E["Worker 2"]
    C --> F["Worker N"]
    D --> G["Result"]
    E --> G
    F --> G
~~~

Pools reduce repeated thread creation costs and help bound concurrency. However, an oversized pool still causes oversubscription; an undersized pool can cause long queue waits.

## 7. Context Switching and Scheduler Overhead

When the CPU switches from one thread to another, the system may need to:

- Save and restore execution state.
- Switch address spaces or scheduling state in some cases.
- Update accounting and timers.
- Impact CPU caches and the TLB.
- Synchronize between the scheduler and runtime.

Context switches do not always cost the same. Cost depends on the OS, architecture, switch type, and cache state.

If too many threads are runnable, the scheduler can spend substantial time managing switches instead of executing useful work.

### Signs of Oversubscription

- Runnable thread count far exceeds available CPUs.
- Context switches spike sharply.
- CPU utilization is high without increasing throughput.
- Latency fluctuates or tail latency rises.
- Workers spend significant time waiting for CPU.

High CPU utilization does not prove the program is doing useful work.

## 8. Synchronization and Lock Contention

Multiple threads often need to access shared data. To preserve correctness, a program may use mutexes, locks, semaphores, atomic operations, or message passing.

If many threads contend for the same lock, only limited operations can pass through the critical section at a time. Other threads must wait.

~~~mermaid
flowchart TD
    A["Worker 1"] --> L["Shared lock"]
    B["Worker 2"] --> L
    C["Worker 3"] --> L
    D["Worker N"] --> L
    L --> E["Sequential critical section"]
    E --> F["Shared state"]
~~~

Increasing worker count can increase lock contention without raising throughput. In some cases, lock wait time and wakeup costs make the system slower.

### Ways to Reduce Contention

- Reduce lock hold duration.
- Shrink critical sections.
- Reduce shared mutable data.
- Use worker-local data and aggregate later.
- Partition/shard state by key.
- Use queues or message passing where appropriate.
- Choose algorithms requiring less synchronization.

Never remove locks purely for speed if it breaks correctness. Identify invariants and choose appropriate coordination mechanisms.

## 9. False Sharing and Cache Coherence

Two threads may update two distinct variables that happen to reside on the same cache line. Hardware must maintain cache coherence whenever cores write to the same cache line.

This phenomenon is **false sharing**: logically independent data placed close together causes cores to repeatedly contend for cache-line ownership.

Consequences:

- Cache lines bounce back and forth between cores.
- Memory traffic increases.
- Throughput drops as workers increase.
- Seemingly independent counters become a bottleneck.

Mitigations can include:

- Partitioning counters per worker.
- Deliberate padding/alignment once profiling confirms false sharing.
- Aggregating local counters in batches.
- Reducing frequent writes to shared metadata.

Padding also increases memory footprint; do not apply it blindly without profiling.

## 10. Memory Bandwidth and Cache Locality

A CPU can handle more threads, yet data read/written must still pass through caches and memory.

If a workload is memory-bandwidth bound:

- Adding workers causes more cores to contend for bandwidth.
- Cache misses and memory traffic increase.
- Throughput hits a ceiling and stops scaling.
- Memory access latency can increase.

### Cache Locality

A worker processing contiguous data in the same memory region benefits from cache locality. Splitting data across too many workers or letting workers access scattered regions can degrade locality.

When partitioning workloads, consider:

- Is data located contiguously?
- Do workers reuse data?
- Are there frequent writes to shared state?
- Are partitions balanced in size and processing time?

## 11. CPU-Bound vs. I/O-Bound Workloads

The appropriate worker count depends on the type of work.

### CPU-Bound

Most time is spent using CPU for computation, parsing, encryption, compression, or data transformation.

Characteristics:

- Adding workers helps until CPU or another resource capacity is saturated.
- Exceeding that level typically increases contention and scheduler overhead.
- Start near available CPU count, then benchmark to tune.

### I/O-Bound

Most time is spent waiting on network, disk, database, or devices.

Characteristics:

- Many operations can wait concurrently.
- Adding workers can overlap wait times and raise throughput.
- If unbounded, too many requests can overload dependencies.
- Async I/O or event-driven execution can support many waiting operations without one OS thread per operation.

### Mixed Workloads

One request may both wait on a database and use CPU for serialization. Profile stage by stage instead of labeling the entire request solely CPU-bound or I/O-bound.

## 12. More Workers Can Overload External Dependencies

Suppose a service has a connection pool capped at 20 connections. Raising workers from 20 to 200 does not create 180 extra connections.

Extra workers may:

- Wait on the connection pool.
- Build longer queues.
- Send more requests to the database.
- Push the database to CPU or connection limits.
- Increase retries and timeouts.
- Raise latency for all clients.

The same applies to API rate limits, file descriptors, GPU queues, message brokers, or concurrency-limited devices.

**Application concurrency must match dependency capacity.** Raising workers at an upstream tier can shift the bottleneck downstream.

## 13. Queueing and Little's Law

When workers accept work faster than the system completes it, queues grow.

In a stable system, Little's Law describes the relationship:

\[
L=\lambda W
\]

Where:

- \(L\): average number of jobs in the system.
- \(\lambda\): average throughput (jobs completed per unit time).
- \(W\): average time a job spends in the system.

If throughput does not rise while the number of waiting jobs rises, average time in the system increases as well.

### Example

A service steadily processes 100 requests/second. If on average 200 requests are in the system:

\[
W=\frac{L}{\lambda}=\frac{200}{100}=2\text{ seconds}
\]

If you allow more requests in while processing capacity remains 100 requests/second, queues lengthen and latency rises without changing throughput.

Little's Law describes stable systems with quantities measured over the same boundary; do not apply it directly when queues are growing unboundedly.

## 14. Throughput Is Not the Same as Latency

- **Throughput:** work completed per unit time.
- **Latency:** time one piece of work takes to complete or respond.
- **Response time:** time a caller waits for a result; often used similarly to latency depending on measurement scope.
- **Tail latency:** the upper tail of the distribution, such as p95 or p99.

Increasing concurrency can increase throughput while individual request latency also rises due to queueing and contention.

Example:

| Worker count | Throughput | p50 latency | p99 latency |
| ---: | ---: | ---: | ---: |
| 4 | 800 req/s | 20 ms | 90 ms |
| 8 | 1,000 req/s | 25 ms | 160 ms |
| 16 | 1,020 req/s | 48 ms | 420 ms |
| 32 | 1,010 req/s | 95 ms | 900 ms |

These figures are illustrative examples. They show how throughput can plateau while latency continues climbing.

Do not pick worker counts based solely on throughput if the system has response-time or tail-latency requirements.

## 15. Oversubscription

**Oversubscription** occurs when runnable execution contexts significantly exceed available execution capacity, causing many threads to compete for CPU or resources.

Examples:

- 64 CPU-bound workers on 4 available CPUs.
- Multiple independent thread pools running inside the same process.
- Multiple service replicas each sizing workers to host core count even though each replica has only a fractional CPU quota.
- Requests spawning new threads when the pool already has many workers.

Consequences:

- Higher scheduler overhead and context switching.
- Worse cache locality.
- Higher lock contention.
- Higher memory consumption for stacks and metadata.
- Unpredictable latency and tail latency.

Oversubscription is not always harmful. I/O-bound workloads may need more waiting operations than CPUs. The key is distinguishing waiting operations from runnable threads competing for CPU.

## 16. Thread Starvation and Priority Inversion

### Thread Starvation

A thread or task fails to receive sufficient execution time because other workers monopolize resources or scheduler/queue policies are unfair.

Signs:

- Tasks wait long even while the system is active.
- One group of workers continuously holds slots.
- Low-priority tasks make no progress.
- Queues contain old items while workers keep taking new items.

### Priority Inversion

A high-priority task must wait for a resource held by a low-priority task. Medium-priority tasks can keep running and prevent the lock-holding task from finishing promptly.

Adding workers does not automatically resolve priority inversion. Appropriate scheduling and synchronization policies are required, such as priority inheritance if supported by the platform.

## 17. Granularity: Tasks Too Small or Too Large

Splitting workloads into many tasks carries costs:

- Enqueueing/dequeueing.
- Scheduling.
- Context passing.
- Result synchronization.
- Metadata allocation.

If a task runs for only a few microseconds while dispatch and coordination cost more, adding workers does not help.

Conversely, overly large tasks can keep one worker busy for long periods while others sit idle, increasing load imbalance.

### Choosing Task Size

- Batch small operations when dispatch overhead is significant.
- Split work finely enough to distribute evenly.
- Avoid creating millions of tasks if streaming or bounded queues work instead.
- Measure actual processing time and scheduler overhead.
- Consider work stealing if task sizes vary and the runtime supports it.

## 18. Imbalanced Workloads

If one worker receives a very heavy task while others receive light ones, total completion time is dictated by the slowest worker or final dependency.

Adding workers does not help if the distribution algorithm keeps piling heavy work onto one worker.

Strategies that can help:

- Partitioning by estimated work volume.
- Dynamic work queues.
- Work stealing.
- Bounded batch sizes.
- Splitting oversized partitions.

These strategies carry their own overhead. Measure both load balance and coordination cost.

## 19. Shared Mutable State and Serialization

A program may have many workers, yet all of them must update a single shared state:

- Global counter.
- Single cache.
- Single output file.
- Single transaction or database row.
- Shared queue or registry.

If every worker must pass through the same critical section, that portion of work is serialized.

Ways to reduce this:

- Accumulate local results and merge in batches.
- Partition state by key.
- Use append-only logs or message passing.
- Separate read paths and write paths.
- Reduce update frequency to shared state.

Never alter semantics just to drop a lock. Determine the ordering and consistency required by business logic.

## 20. Runtimes and Execution Models Can Limit Parallelism

Not all runtimes map threads/tasks identically. Some environments have:

- One execution lane for a group of tasks.
- A global lock or critical runtime section.
- Dedicated schedulers for coroutines/fibers.
- Thread affinity.
- Coordinated JIT or garbage collector phases.
- Native extensions with their own synchronization rules.

A runtime might allow many concurrent tasks yet let only a subset execute application code in parallel at once. Conversely, a runtime might run many threads in parallel while a specific library serializes internal access.

Therefore, understand:

- How are tasks mapped onto workers/threads?
- Does the runtime restrict execution lanes?
- Do APIs or libraries hold internal locks?
- Do callbacks run on the calling thread or another thread?
- Do garbage collection or runtime pauses affect the workload?

Do not infer parallelism merely because an API allows creating many threads or tasks.

## 21. Memory and Stack Costs When Adding Threads

Each thread may require its own stack and metadata. Increasing threads can raise:

- Virtual memory usage.
- Memory commit or resident memory depending on the OS.
- Thread-local storage.
- Scheduler metadata.
- Cache footprint.
- Memory pressure and page faults.

Stack reservation does not mean all of that region is resident in RAM, yet high thread counts can still hit memory limits or raise management costs.

If memory pressure rises, the system may page, run GC more often, or be terminated by container memory limits. At that point, adding threads sharply lowers throughput.

## 22. Do Not Spawn Unbounded Threads

A server spawning a new thread per request can work at low load yet collapse during traffic spikes.

Problems:

- No upper bound on thread count.
- Accumulating stacks and metadata.
- Overloaded scheduler.
- Flooded dependencies.
- New requests lack admission control.
- Difficult shutdown because too many execution contexts must stop.

Use instead:

- Bounded thread pools.
- Bounded queues.
- Semaphores or concurrency limits.
- Backpressure.
- Admission control.
- Timeouts and cancellation.

When a queue fills, define a clear policy: reject, shed load, delay, or persist. Never accept unboundedly in silence.

## 23. How to Choose Concurrency Levels

No single thread-count formula fits every application. Start according to workload type:

| Workload type | Starting point | What to monitor |
| --- | --- | --- |
| Purely CPU-bound | Close to available CPUs | CPU utilization, throughput, context switches |
| I/O-bound with blocking threads | Can exceed CPU count | Wait times, pool capacity, dependency limits |
| Async I/O | Pending operations can be high; CPU workers bounded | Event loop utilization, queues, completion latency |
| Mixed CPU and I/O | Separate worker pools by role if needed | CPU queues, I/O wait, handoff overhead |
| Uneven workloads | Bounded pools and controlled queues | Load balance, task duration distribution |

Initial numbers are only test baselines. Tune based on actual allocated CPUs, dependency capacity, memory budget, and SLAs.

### Separating Workers by Work Type

A CPU-bound pool should not be starved by long blocking tasks when avoidable. Some systems use separate pools for:

- CPU computation.
- Blocking I/O.
- Request orchestration.
- Background maintenance.

Separating pools can reduce cross-type starvation, though it adds total threads and queues. Set an overall cap for the entire process.

## 24. Backpressure and Admission Control

When incoming work rate exceeds processing rate, the system must choose how to react.

- **Backpressure:** slows producers or throttles intake rate.
- **Admission control:** decides whether to accept additional work.
- **Load shedding:** rejects or drops part of the work when overloaded.
- **Bounded queue:** limits the number of waiting items.

Adding workers can temporarily shrink a queue, yet if a dependency is saturated, it merely shifts pressure to another tier.

~~~mermaid
flowchart TD
    A["Incoming work"] --> B["Admission control"]
    B -->|Within limits| C["Bounded queue"]
    B -->|Overloaded| D["Reject / shed / backpressure"]
    C --> E["Worker pool"]
    E --> F["Dependency / resource"]
    F --> G["Completed work"]
~~~

A healthy system has explicit limits and predictable overload behavior, rather than accepting infinite work and letting latency climb unchecked.

## 25. Measuring Performance Before and After Increasing Workers

To verify whether adding workers helps, keep workload and conditions identical:

1. Select a representative workload.
2. Record artifact, runtime, OS, and CPU quota.
3. Fix inputs, config, and dependencies.
4. Separate warm-up from measurement if appropriate.
5. Test multiple worker counts.
6. Repeat each level multiple times.
7. Record throughput, p50/p95/p99 latency, and error rate.
8. Record CPU, memory, context switches, and queue depth.
9. Record lock wait, pool utilization, and dependency latency.
10. Compare results alongside variance.

### Sample Results Table

| Worker count | Throughput | p95 latency | CPU | Queue depth | Error rate |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | ... | ... | ... | ... | ... |
| 4 | ... | ... | ... | ... | ... |
| 8 | ... | ... | ... | ... | ... |
| 16 | ... | ... | ... | ... | ... |

Do not measure only a single number. If throughput rises 3% while p99 latency doubles and error rate climbs, the change may not serve the service's goals.

## 26. Reading Signals to Locate Bottlenecks

| Observation | Where to inspect |
| --- | --- |
| High CPU, flat throughput | CPU saturation, locks, context switches, memory bandwidth |
| Low CPU, high latency | I/O wait, queue wait, lock wait, dependency latency |
| Runnable threads rising fast | Oversubscription or excessive worker count |
| Queue depth rising continuously | Arrival rate exceeds service capacity |
| Connection pool always full | Dependency or pool capacity |
| Context switches spiking | Many runnable threads or rapid blocking/wakeups |
| Memory growing with worker count | Stacks, task metadata, buffers, or per-worker caches |
| One core busy, others idle | Serial bottleneck, affinity, or load imbalance |
| p99 rising while p50 is stable | Contention, queueing, GC/pauses, or dependency tail latency |
| Lock wait scaling with worker count | Shared mutable state or oversized critical sections |

These are directional indicators, not automatic conclusions. Profile or trace to confirm the exact mechanism.

## 27. Practical Examples

### Example A — CPU-Bound Image Processing

A program processes an image tile by tile. Raising workers from 1 to 4 improves throughput because multiple cores are available. Raising further to 32 brings no gain because memory bandwidth and CPU are nearly saturated; context switches and cache traffic rise.

The right path is measuring tile size, locality, and optimal worker count—not endlessly adding threads.

### Example B — Web Service Waiting on a Database

A service has 8 workers, yet many requests wait on the database. Raising to 64 increases requests waiting for connections, keeps the database pool full, and raises p99 latency.

The bottleneck is dependency capacity or query latency. Optimize queries, pooling, and admission control before adding workers.

### Example C — One Lock Protecting a Global Cache

Every worker must acquire the same mutex before reading/updating a cache. As worker count rises, lock wait grows nearly proportionally. Partitioning the cache or using local state can reduce contention if semantics permit.

### Example D — Multiple Threads, One Execution Lane

A runtime or library holds an internal lock around a core code path. Many threads are created, yet that processing still passes through the lock one by one. Profiling shows rising synchronization wait and flat throughput.

Understand runtime/library limits and consider changing work partitioning or APIs.

### Example E — Tasks Too Small

A program spawns a task for every tiny record. Enqueueing, scheduling, and merging results cost more than processing the record. Batching records reduces overhead and boosts throughput.

### Example F — Bounded I/O Concurrency

A worker downloads files from multiple endpoints. Raising pending operations overlaps network wait time. Yet exceeding an endpoint's rate limit drives up retries and latency. Optimal concurrency sits below the threshold that overloads the dependency.

## 28. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "More threads are always faster than one thread." | Only beneficial when parallel work exists or wait times can overlap |
| "Concurrency means running in parallel." | Concurrency is overlapping timelines; parallelism requires simultaneous execution capacity |
| "Thread count should equal core count in every case." | CPU-bound and I/O-bound differ; quotas and dependencies also matter |
| "100% CPU utilization means efficient." | Time may be spent spinning on locks, scheduler overhead, or wasted work |
| "Adding workers shortens queues." | If a dependency is the bottleneck, queues merely shift to another tier |
| "Big thread pools solve everything." | Oversized pools still cause oversubscription and memory pressure |
| "Smaller tasks are easier to parallelize." | Tiny tasks incur heavy dispatch and coordination overhead |
| "Two distinct variables have no contention." | They may share a cache line and cause false sharing |
| "Higher throughput always improves UX." | Tail latency and error rates may degrade |
| "Adding sleep fixes concurrency bugs." | Sleep does not guarantee synchronization or valid invariants |

## 29. Practical Principles

1. **Distinguish concurrency and parallelism:** determine whether work truly runs simultaneously or merely overlaps wait times.
2. **Find the bottleneck first:** CPU, locks, memory, I/O, queues, or dependencies.
3. **Never scale workers unboundedly:** use bounded pools, queues, and concurrency limits.
4. **Check actual available CPUs:** account for container quotas, VMs, and CPU affinity.
5. **Shrink sequential sections:** Amdahl's Law caps gains from adding execution capacity.
6. **Minimize synchronization:** shrink critical sections and shared mutable state.
7. **Watch caches and memory:** false sharing and bandwidth can cap scaling.
8. **Pick proper granularity:** avoid tasks that are too tiny or too huge.
9. **Match dependencies:** cap concurrency to connection pools, rate limits, and external capacity.
10. **Track queues and backpressure:** do not accept work faster than completion capacity indefinitely.
11. **Measure both throughput and latency:** especially p95/p99 and error rates.
12. **Observe scheduler and resources:** context switches, runnable threads, memory, lock wait, and CPU utilization.
13. **Benchmark under control:** same artifacts, inputs, config, and workload; repeat multiple times.
14. **Separate worker pools when needed:** CPU-bound and blocking I/O may need separate pools, with an overall cap.
15. **Re-measure after changes:** keep a new configuration only when end-to-end results meet goals.

## 30. Self-Check Exercises

**Question 1.** How does concurrency differ from parallelism?

**Suggested answer:** Concurrency is multiple tasks having overlapping progress; parallelism is multiple tasks truly executing simultaneously on separate processing units.

**Question 2.** Why do CPU-bound workloads not always speed up when threads exceed available CPUs?

**Suggested answer:** Threads compete for CPU, raising scheduling/context-switching and contention while compute capacity does not rise proportionally.

**Question 3.** What limit does Amdahl's Law explain?

**Suggested answer:** The sequential fraction of work caps overall speedup even when the rest is parallelized.

**Question 4.** Why can an oversized thread pool increase latency?

**Suggested answer:** Oversubscription, queueing, lock contention, context switching, and memory overhead can all increase.

**Question 5.** What is false sharing?

**Suggested answer:** Two threads update logically distinct data residing on the same cache line, causing cache coherence contention.

**Question 6.** When CPU is low yet request latency is high, what should you inspect?

**Suggested answer:** Queue wait, I/O, lock wait, connection pools, and dependency latency.

**Question 7.** Why can throughput rise while p99 latency also rises?

**Suggested answer:** The system may complete more total work while certain requests wait longer in queues or under contention.

**Question 8.** Why should you avoid spawning an unbounded thread per request?

**Suggested answer:** Thread counts, stacks, metadata, and dependency usage can grow unchecked, leading to resource exhaustion and scheduler overhead.

**Question 9.** What should you measure before deciding to increase worker count?

**Suggested answer:** Workload, throughput, p50/p95/p99 latency, CPU, memory, queue depth, context switches, lock wait, and dependency utilization.

## 31. Takeaways

More threads help only when workloads have sufficiently independent work or overlapping wait times. For CPU-bound workloads, available CPUs and sequential sections cap speedup. For I/O-bound workloads, adding workers can raise concurrency yet can also overload queues, connection pools, or dependencies.

Thread overhead, context switching, synchronization, cache coherence, memory bandwidth, and task scheduling can reduce performance when worker counts grow too large. Identify bottlenecks, cap concurrency, apply backpressure, and measure both throughput and latency—especially tail latency. **Choose worker count via measurements on real workloads and environments; never treat thread count as an optimization goal in itself.**
