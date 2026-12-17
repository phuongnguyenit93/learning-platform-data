# Identifying Scaling Limits When Adding Threads or Cores

Adding threads or provisioning more CPU cores does not guarantee an application scales proportionally. A program can leverage multiple cores only when enough of its work is independent enough to run in parallel. Even with abundant independent work, locks, synchronization, context switching, memory allocation, RAM bandwidth limits, or external dependencies can halt throughput growth. Adding threads past the saturation bottleneck can consume more CPU and memory while degrading p95/p99 latency.

In runtime resource management, distinguish three questions: how far the work can parallelize, how much CPU capacity the environment actually provides, and how coordination overhead grows across threads. Measuring throughput, latency, and resource usage across concurrency levels pinpoints where adding threads or cores still helps and where saturation begins.

## 1. Distinguishing Concurrency and Parallelism

**Concurrency** is managing multiple tasks whose execution lifetimes overlap in time. **Parallelism** is executing multiple work pieces literally simultaneously on distinct processing units.

A thread pool with 100 workers does not execute 100 CPU tasks simultaneously if the machine has only a handful of available CPU cores. The scheduler time-slices CPUs across threads. Conversely, an application with fewer threads can still exploit multiple cores if each thread runs an independent computational share.

| Concept | Meaning | Example |
| --- | --- | --- |
| Thread | Execution stream with private state and stack | Worker processing a task |
| Concurrency | Multiple tasks actively managed simultaneously | 500 requests waiting on I/O or processing |
| Parallelism | Multiple tasks executing at the exact same instant | 8 compute tasks on 8 available cores |
| CPU core | Hardware execution unit | Physical core inside CPU |
| Logical processor | OS-schedulable logical CPU | Hardware thread provided by SMT/Hyper-Threading |
| CPU quota | CPU time a container may consume per period | Container capped at 2 CPU equivalents |

An I/O-bound request may spend most of its time waiting on networks or databases. Increasing concurrent tasks lets the CPU handle other requests while earlier ones wait. A continuously computing CPU-bound task behaves differently: extra workers mostly divide the same finite CPU capacity.

## 2. Why Doesn't Adding Threads Increase Throughput Forever?

As workers scale up from low counts, more tasks execute concurrently. Yet each added thread also introduces overhead and contention. Common limits include:

- **CPU saturation:** total CPU demand exceeds real capacity, forcing threads to wait in the scheduler.
- **Lock contention:** multiple threads compete for the same lock or monitor, letting only one or a few proceed.
- **Synchronization overhead:** atomic operations, memory barriers, queues, and shared state updates add extra work.
- **Context switching:** the scheduler rotates CPUs across many runnable threads; CPU caches lose hot data.
- **Memory bandwidth:** cores read/write RAM concurrently and saturate memory bus capacity.
- **Cache coherence and false sharing:** writing to adjacent fields bounces cache lines across cores.
- **I/O or downstream bottlenecks:** databases, filesystems, external APIs, or networks saturate before CPU.
- **GC and allocation:** more active workers allocate objects concurrently, raising allocation rates and GC pressure.
- **Container limits:** CPU quota, cpuset, or throttling caps capacity below host core counts.

When these overheads outpace added parallel work, throughput slows, flattens, or drops. Latency often climbs before throughput drops because tasks wait longer on locks, queues, or CPU turns.

### 2.1. Typical Scaling Curve

```text
Throughput
  ^
  |                         _________
  |                    ____/
  |                ___/
  |            ___/
  |        ___/
  |    ___/
  |___/________________________________> Workers or cores
      good scaling  diminishing   saturation
                     returns
```

Real curves can peak and decline when overhead, contention, or throttling turns severe. Never judge solely by CPU utilization: high CPU can indicate healthy capacity utilization, whereas low CPU paired with low throughput occurs when threads block on locks or downstream waits.

## 3. Theoretical Limits: Amdahl's Law

Amdahl's law describes speedup limits when part of a program cannot be parallelized. Let `s` be the fraction of work that must execute sequentially and `p` be the number of parallel processing units:

\[
Speedup(p) = \frac{1}{s + \frac{1-s}{p}}
\]

As core count grows huge, the sequential portion remains:

\[
Speedup_{max} = \frac{1}{s}
\]

For example, if 20% of a task is sequential (`s = 0.2`), adding infinite cores caps speedup at 5x. With 8 ideal cores:

\[
Speedup(8) = \frac{1}{0.2 + \frac{0.8}{8}} \approx 3.33
\]

Parallel efficiency across `p` cores is:

\[
Efficiency(p) = \frac{Speedup(p)}{p}
\]

In that example, 8 cores yield roughly 3.33x speedup, or ~41.7% parallel efficiency. This theoretical ceiling excludes locks, scheduling, communication, and memory contention; real results are usually lower.

| Cores | Theoretical Speedup (20% Sequential) | Parallel Efficiency |
| ---: | ---: | ---: |
| 1 | 1.00x | 100% |
| 2 | 1.67x | 83.3% |
| 4 | 2.50x | 62.5% |
| 8 | 3.33x | 41.7% |
| 16 | 4.00x | 25.0% |

Doubling cores does not double speed. When the sequential fraction is large, shrink sequential bottlenecks or redesign algorithms before adding cores.

### 3.1. Gustafson's Law and Problem Scaling

Amdahl's law typically considers a fixed-size problem. In some systems, extra cores let you process larger problems in roughly the same time. Gustafson's law models this perspective:

\[
ScaledSpeedup(p) = p - s(p-1)
\]

This fits batch processing, data analytics, or rendering where workload volume scales with compute capacity. Even then, service throughput does not automatically scale linearly. Systems remain bounded by I/O, memory, synchronization, downstream limits, and SLOs.

## 4. Identify Work Types Before Adding Threads

### 4.1. CPU-Bound

CPU-bound tasks spend most of their time computing with minimal I/O waits. Examples: encryption/decryption, compression, image processing, numerical math, heavy parsing, or in-memory analytics.

For this group, runnable worker counts should generally start near actually usable CPU cores. Adding workers past that adds zero compute capacity. It raises context switches, run queues, stack memory, and cache contention.

If CPU-bound tasks hold locks while computing, extra workers create lock queues. Shrink critical sections, partition data, or choose concurrent-friendly structures.

### 4.2. I/O-Bound

I/O-bound tasks wait frequently on networks, disks, databases, or external services. While one task waits on I/O, a worker can execute another. Concurrency can therefore exceed core counts.

However, adding threads helps only until another bottleneck appears: full connection pools, database query limits, socket limits, per-request memory growth, or overloaded downstreams. Measure I/O wait times and dependency capacity before raising concurrency.

### 4.3. Mixed Workloads

Many requests blend CPU and I/O. For example, a request parses payloads, queries a DB, calls an external API, and serializes output. A single shared executor risks I/O-waiting tasks occupying CPU workers, or heavy CPU tasks delaying lightweight actions.

Separate executors or bound concurrency by work type. Each pool requires dedicated caps and budgets; total workers, queues, connections, and buffers must still fit within process and downstream limits.

| Task Type | How to Pick Starting Concurrency | Risk of Over-Scaling |
| --- | --- | --- |
| CPU-bound | Near available CPUs, then benchmark | Context switches, cache contention, run queues |
| I/O-bound | Based on waiting ops and I/O/dependency caps | Threads, stacks, connections, and request memory grow |
| Mixed | Split CPU and I/O stages or use dedicated pools | One pool stalls another; complex queueing and backpressure |
| Large batch | Split into reasonable tasks, bound parallelism | Memory pressure, GC, disk/network saturation |

## 5. Visible Cores Do Not Always Equal Usable CPU Capacity

Java applications run on bare metal, VMs, or containers. Host CPU counts, logical processors, and container-allocated quotas can differ.

### 5.1. Physical Cores vs. Logical Processors

SMT (Simultaneous Multithreading), also known as Hyper-Threading on some CPUs, lets one physical core expose multiple logical processors. Logical processors share core execution resources. Thus, 2 logical processors on one core do not equal 2 independent physical cores.

SMT can raise throughput when one hardware thread stalls often and spare execution units remain available. Gains depend on workload. Workloads already saturating execution units or memory bandwidth see modest gains or heightened thread contention.

### 5.2. Container CPU Quotas and cpusets

Containers can be bounded via CPU quota or restricted to specific CPUs via `cpuset`. For instance, a host has 32 logical processors while a container receives a 2-CPU quota. Spawning 16 CPU-bound workers does not grant 16 CPUs; workers contend inside that small quota.

CPU quotas are typically enforced per period. Exhausting quota early throttles threads until the next period. This creates periodic latency spikes even when host-wide CPU utilization looks low.

When benchmarking in containers, document:

- Container CPU request and CPU limit.
- Cpuset or permitted CPU list.
- CPU usage and throttled time/periods.
- Processor count visible to the JVM.
- Node-level CPU contention.

In Java, `Runtime.getRuntime().availableProcessors()` reports what the JVM considers available. It serves as a starting reference, yet verify against container configs and JDK version. It never replaces throughput benchmarks or throttling checks.

### 5.3. Do Not Confuse CPU Request with CPU Limit

In Kubernetes, CPU request drives Pod scheduling and helps determine relative weights when containers contend for CPU; it does not reserve dedicated physical cores permanently. CPU limit sets a runtime usage ceiling. A container with a low request and high limit can burst onto spare node CPU when idle, yet suffer variance when the node gets busy. On other platforms, verify exact request/limit semantics.

## 6. Thread Creation and Management Costs

Each platform thread carries a stack and state managed by both the JVM and OS. Large thread counts increase memory usage, scheduling overhead, and contention. Creating a thread per request scales thread counts directly with traffic and pressures memory limits.

Thread pools curb repeated creation/destruction costs without removing CPU limits. An oversized pool spawns excess runnable workers competing over little CPU. An unbounded-queue pool retains requests and objects in heap indefinitely when arrivals exceed service rates.

When managing executors, track all of the following together:

- Core/max worker counts.
- Queue capacity and full-queue behavior.
- Task wait durations and deadlines.
- Active, queued, rejected, and completed task counts.
- Task queue wait time and execution time.
- Process-wide thread count, not just a single executor.
- Executor shutdown lifecycle.

### 6.1. Bounded Pool for CPU-Bound Work

Example fixed-worker executor with a bounded queue:

```java
int workers = Math.max(
        1,
        Runtime.getRuntime().availableProcessors());

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

This is a starting configuration for CPU-bound benchmarking, not a universal optimum. Adjust for actual usable CPUs, task duration, sibling executors in the process, and runtime load. Queue capacity 200 is illustrative; pick capacity from tolerable wait times and per-task memory. When full, `AbortPolicy` triggers rejection so callers can apply backpressure or return appropriate responses.

Avoid `Executors.newFixedThreadPool()` when backlog limits matter without inspecting its queue: that factory uses an unbounded queue. Services facing variable load require explicit queue bounds.

### 6.2. Virtual Threads Do Not Add Cores

Virtual threads in Java 21+ represent numerous blocking tasks at lower thread overhead than allocating one platform thread per task. The JVM suspends virtual threads at supported blocking calls and frees carrier threads for other work.

Virtual threads help I/O-bound services handle higher concurrency without maintaining massive platform-thread pools. They do not run CPU-bound calculations faster than available cores. Spawning huge numbers of continuously computing virtual threads still leaves them competing for the same CPUs.

Even with virtual threads, bound downstream resources such as connection pools, concurrent requests, queues, and memory. Do not restrict virtual threads using small thread pools in the legacy style; use semaphores or admission controls around the genuinely constrained resource.

Pinning behavior and interactions with `synchronized` or native calls depend on JDK version. When deploying virtual threads, verify documentation and diagnostic tooling for your exact JDK, especially if blocking occurs inside `synchronized` blocks or native methods.

## 7. Bottlenecks That Defeat Adding Cores

### 7.1. Sequential Sections and Lock Contention

A lock-protected critical section admits one thread at a time. As workers grow, lock queues lengthen. Holding locks long or across I/O bounds overall throughput by that sequential bottleneck.

Common mitigations:

- Shrink critical sections.
- Avoid holding locks during I/O or lengthy operations unless strictly necessary.
- Partition data to reduce threads contending on one lock.
- Use immutable data or copy-on-write when appropriate.
- Select concurrent data structures suited to actual access patterns.
- Measure lock wait times and contention counts before changing algorithms.

Do not blindly replace `synchronized` with lock-free structures. Lock-free designs still suffer CAS retries, cache-line bouncing, and starvation; they pay off only under fitting access patterns.

### 7.2. Memory Bandwidth and Cache Misses

When many cores process large datasets simultaneously, the bottleneck can shift from compute to RAM bandwidth. Extra cores cannot help once memory controllers saturate. Array scans, joins, compression, or image processing are sensitive to cache locality and memory bandwidth.

Improvements include boosting locality, blocking data to fit caches, cutting memory reads/writes, reusing cached data, and avoiding unneeded temporary objects. Profile on target hardware since cache and bandwidth behavior depend on CPU architecture.

### 7.3. False Sharing and Cache Coherence

False sharing happens when threads modify distinct variables sharing a single cache line. Cache coherence forces cores to repeatedly transfer cache-line ownership, hurting performance even though threads share no logical data.

Symptoms include high CPU, poor scaling, and minimal contention visible at Java monitors. Use profilers or hardware performance counters to confirm cache misses/coherence traffic. Apply padding or layout adjustments only after gathering evidence; altered layouts can expand memory footprints.

### 7.4. Garbage Collection and Allocation

Adding workers typically increases simultaneously running tasks. If each allocates heavily, allocation rates scale with concurrency. GC must process larger volumes, while queued or longer-running requests expand the live set.

When throughput stalls, inspect allocation bytes/request, allocation rate, GC CPU, pauses, promotion, and post-GC live set. Fixing allocation hotspots or capping concurrent tasks often yields bigger gains than adding cores.

### 7.5. I/O and External Dependencies

An application can have spare CPU while databases or external APIs cap throughput. Adding threads then opens more concurrent connections and requests against dependencies, overloading downstream systems.

Monitor connection pool active/idle/pending counts, acquisition latency, query latency, network RTT, timeouts, and error rates. When dependencies saturate, raising caller concurrency mostly inflates queues and retries.

## 8. Finding Saturation Points via Measurement

Never select thread counts solely from core counts or generic formulas. Benchmark under production-like setups, step concurrency up gradually, and locate where throughput stops scaling proportionally or SLOs degrade.

### 8.1. Preparing Measurements

Before running tests, record:

- CPU model, physical cores, logical processors, and memory.
- VM/container specs, CPU request/limit, cpuset, and JDK version.
- Heap, GC, thread stack size, and active executors.
- Application version, settings, and input datasets.
- CPU-bound vs. I/O-bound mix, payload sizes, and task distributions.
- State of DBs, caches, networks, and dependencies.
- SLOs, target throughput, and error/rejection limits.

Keep workloads, data, and configs consistent while sweeping worker counts. Changing cores, heap, GC, and threads together obscures causality.

### 8.2. Stepping Up Worker Counts

For CPU-bound workloads, try steps like 1, 2, 4, 8 workers and upward within allocated resources. In a 2-CPU container, counts above 2 can still help if workloads block, yet separate CPU time from wait time when interpreting results.

At each step, warm up sufficiently for JIT and caches to stabilize, then repeat measurements. Never conclude from one brief run. If variance is high, investigate CPU steal, throttling, GC, background jobs, or shifting cache state.

### 8.3. Metrics to Observe

| Category | Metrics | Interpretation |
| --- | --- | --- |
| Performance | Throughput, p50/p95/p99 latency | Processing speed and user-facing impact |
| CPU | Utilization, run queue, throttled time | Separate CPU saturation from quota throttling |
| Threads | Runnable/blocked/waiting counts, context switches | Spot oversubscription and lock/I/O waits |
| Synchronization | Lock wait, monitor contention, park time | Locate sequential sections or hot locks |
| Memory | Heap live set, allocation rate, RSS, stacks | Detect memory scaling with concurrency |
| GC | GC CPU, pauses, promotion, collection rates | Measure allocation or live-set pressure |
| I/O | Disk/network latency, DB pool wait, downstream latency | Identify dependency bottlenecks |
| Queues | Queue depth, wait time, rejected tasks | Detect backlog buildup and missing backpressure |

High CPU utilization is not inherently bad if throughput and latency meet SLOs with safe headroom. Low CPU utilization likewise does not prove spare capacity if threads block on locks or I/O.

### 8.4. Distinguishing Throughput Plateau from Latency Collapse

A throughput plateau occurs when raising concurrency yields minimal gain in completed work per second. Latency collapse occurs when queues or wait times surge, p95/p99 breaches SLOs, and errors/rejections climb.

If throughput plateaus while latency stays steady, useful capacity may be reached. If latency spikes sharply past the plateau, the system admits more work than it can finish; bound concurrency or queues.

## 9. Reading Benchmark Results

Illustrative hypothetical results for a CPU-bound workload:

| Workers | Throughput (task/s) | p95 latency (ms) | CPU usage |
| ---: | ---: | ---: | ---: |
| 1 | 100 | 10 | 18% |
| 2 | 190 | 11 | 36% |
| 4 | 350 | 13 | 70% |
| 8 | 390 | 24 | 96% |
| 12 | 385 | 41 | 98% |
| 16 | 360 | 58 | 99% |

These are illustrative numbers. Throughput scales well from 1 to 4 workers, inches up at 8, and drops past that. p95 latency climbs sharply from 8 workers onward. Reasonable operating points likely lie near 4 or 8 workers depending on SLOs and headroom; 16 workers perform worse despite higher concurrency.

When choosing an operating point, never pick peak throughput blindly. Evaluate:

- Do p95/p99 meet SLOs?
- Does CPU retain headroom for GC, logging, health checks, and background work?
- Does processing latency remain stable under load fluctuations?
- Do queues drain cleanly after bursts rather than growing endlessly?
- Can downstream services sustain this concurrency?
- If one replica fails, can remaining capacity cover design load?

### 9.1. Calculating Speedup and Efficiency from Results

If single-worker throughput is `T1` and `p`-worker throughput is `Tp`, measured speedup is:

\[
Speedup(p) = \frac{T_p}{T_1}
\]

Scaling efficiency is:

\[
Efficiency(p) = \frac{T_p}{p \times T_1}
\]

If 1 worker delivers 100 task/s and 8 workers deliver 390 task/s, speedup is 3.9x and efficiency is roughly 48.75%. Dropping efficiency does not automatically demand fixes; weigh absolute throughput, resource cost, and SLO targets.

## 10. Sound Benchmarking Methodology

### 10.1. Microbenchmarks vs. System Benchmarks

JMH suits measuring small Java calculations under proper JIT warm-up and optimization. Never rely on a simple `System.nanoTime()` loop, as JIT, dead-code elimination, constant folding, GC, and scheduling skew results.

System benchmarks must exercise the application alongside real networks, storage, databases, container limits, and representative workloads. A fast microbenchmark does not prove a service hits matching throughput in production.

### 10.2. Warm-Up, Repeats, and Stability

- Separate warm-up from measurement windows.
- Run multiple iterations and report distributions, not single means.
- Keep JDK, GC, heap, and JVM flags identical across comparisons.
- Ensure benchmark hosts stay free of anomalous background tasks.
- Log GC, compilation, and CPU throttling during measurements.
- Use sufficiently large, varied datasets to avoid measuring only warm caches or atypical inputs.

### 10.3. Closed-Loop vs. Open-Loop Load

Closed-loop load generators issue a new request only after the previous finishes. When servers slow down, send rates automatically drop, masking overload and introducing coordinated omission.

Open-loop generators sustain target arrival rates independently of response times. They reveal queue buildup and latency spikes when arrivals do not slow down. Pick the model matching production behavior and ensure the generator itself does not bottleneck.

### 10.4. Test Both Normal and Degraded Conditions

Beyond healthy baselines, test slow dependencies, higher cache miss rates, lost replicas, or tightened CPU quotas. A worker count optimal under ideal conditions can crash a system faster when downstreams stall and too many requests/connections pile up concurrently.

## 11. Choosing Concurrency Strategies in Java

### 11.1. Dedicated Executors for Distinct Work Types

CPU-bound tasks and blocking I/O tasks differ fundamentally. Sharing one pool risks blocking tasks starving CPU workers, or heavy compute delaying lightweight tasks. Separating executors enforces boundaries, though avoid creating excessive pools whose combined workers exceed budgets.

### 11.2. ForkJoinPool and Work Stealing

`ForkJoinPool` fits workloads splittable into small, independent, generally non-blocking tasks. Work stealing lets idle workers claim tasks from other workers' queues, balancing uneven task sizes.

Long blocking inside tasks ties up workers and shrinks effective parallelism. Use appropriate mechanisms for blocking tasks or offload them to another executor. Parallel streams typically use the common `ForkJoinPool`; raising global parallelism can impact unrelated components in the same JVM.

### 11.3. Semaphores to Bound Downstream Resources

When many tasks target a dependency with limited concurrency, semaphores cap simultaneous access:

```java
Semaphore dbPermits = new Semaphore(20);

Result queryWithLimit(Query query)
        throws InterruptedException, SQLException {
    dbPermits.acquire();
    try {
        return database.query(query);
    } finally {
        dbPermits.release();
    }
}
```

In production code, use `tryAcquire(timeout, unit)` or deadlines when indefinite waiting is unacceptable, and handle interruptions cleanly. Size permit counts to the database budget across all replicas, not a single JVM.

### 11.4. Avoid Using Thread Count as the Only Limit

Thread counts do not always reflect resource-holding concurrency. Virtual threads can number in thousands atop far fewer carrier threads; async pipelines track many tasks unbound to fixed threads. Guard concrete resources directly using semaphores, bounded queues, rate limiters, or connection pools rather than relying solely on thread caps.

## 12. When to Add Cores, Add Threads, or Optimize Algorithms?

| Observed Symptoms | Priority Action |
| --- | --- |
| Low CPU, few workers, growing queues, parallelizable work | Increase concurrency carefully and re-measure |
| CPU saturated, throughput plateaued, rising context switches | Stop adding threads; optimize code or add CPU if SLOs require |
| High lock wait or hot critical section | Cut contention, partition data, shrink lock scope |
| High memory bandwidth / cache misses | Improve locality, cut memory traffic and allocations |
| Heavy container CPU throttling | Review quota/cpuset and CPU capacity planning |
| High DB pool wait or downstream latency | Cap concurrency, tune dependencies, audit total pools |
| GC CPU/pauses climbing with allocation rate | Cut allocations, shrink live set, or cap object-holding concurrency |
| Large sequential bottleneck | Shrink sequential path or redesign algorithm |
| Low CPU with many blocked threads | Investigate locks, I/O, queues, and dependencies before adding cores |

Adding cores helps when workloads contain substantial parallelizable work, CPU is the bottleneck, and the system can leverage extra capacity. Adding threads helps when independent work exists and current workers frequently block on I/O. Optimizing algorithms helps when sequential code, contention, or memory traffic dominates.

## 13. Workflow for Identifying Scaling Limits

Follow this workflow for a service or batch worker:

1. **Classify workload:** CPU-bound vs. I/O-bound mix, blocking behavior, and resource hold times.
2. **Determine actual CPU capacity:** physical/logical cores, container quota, cpuset, and JVM-detected processors.
3. **Establish baseline:** throughput, p95/p99, CPU, run queue, thread states, lock waits, GC, and dependency latency.
4. **Step up workers incrementally:** hold workload and other settings steady; warm up and repeat runs.
5. **Spot plateau and degradation:** note where throughput gains flatten, latency climbs, or errors/rejections start.
6. **Find the first saturated resource:** CPU, locks, memory bandwidth, GC, connection pools, network, or queues.
7. **Select concurrency with headroom:** meet SLOs while absorbing traffic spikes or partial capacity loss.
8. **Verify under containers and degraded states:** re-test with realistic quotas, node contention, and slow dependencies.

Diagnostic flowchart:

```mermaid
flowchart TD
    A[Throughput stops scaling when adding workers] --> B{CPU saturated?}
    B -->|Yes| C{High throttling or run queue?}
    C -->|Yes| D[Check quota, cpuset, and oversubscription]
    C -->|No| E[Check sequential work, locks, and memory bandwidth]
    B -->|No| F{Threads waiting on locks or I/O?}
    F -->|Locks| G[Reduce contention and critical sections]
    F -->|I/O| H[Inspect pools and downstream services]
    F -->|No| I[Inspect GC, queues, and benchmark setup]
    D --> J[Tune and re-benchmark]
    E --> J
    G --> J
    H --> J
    I --> J
```

## 14. Example: Choosing Worker Counts for a Containerized Java Service

Suppose a service runs in a container with a 4-CPU quota. Requests perform CPU-bound computation after intake, then persist results to a database. Initial runs show:

- 1 worker: low CPU, throughput rises sharply as workers increase.
- 4 workers: CPU nears peak usage, throughput still climbs.
- 8 workers: throughput barely rises, p99 latency climbs, run queue lengthens.
- 16 workers: throughput drops, context switches and queued tasks grow.

Results suggest around 4 workers as a strong baseline for the compute stage, though not automatically optimal for the whole request. Split CPU work onto a bounded executor and I/O work onto async APIs or a separate executor. Bound DB connection pools independently so aggregate connections across replicas respect database budgets.

If after splitting pools, the 4-worker CPU executor sees steadily growing queues while CPU stays saturated, cut per-request compute cost or add CPU capacity. If CPU stays low while DB pool pending counts grow, adding CPU workers will not fix the bottleneck; investigate query latency, connection hold times, and database limits.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| More threads always means faster | Threads add overhead and contention; throughput can plateau or drop |
| One logical processor equals one physical core | SMT shares core resources; gains depend on workload |
| Container sees 32 host CPUs so it can use 32 CPUs | Quota and cpuset can restrict effective capacity lower |
| 100% CPU utilization is always an error | Can represent healthy utilization if throughput, latency, and headroom meet targets |
| Low CPU utilization means missing cores | Threads may be blocked on locks, I/O, queues, or dependencies |
| Virtual threads accelerate CPU-bound code | Virtual threads cut concurrency management costs, not CPU limits |
| Enlarging connection pools lowers latency | Oversized pools overload downstreams and bloat total connections |
| A single benchmark run suffices | JIT, GC, caches, and noise require repeated runs |
| Peak throughput is always the best setting | Evaluate p95/p99, errors, resource cost, and fault tolerance |

## 16. Practical Principles

- Distinguish concurrency from parallelism and classify workloads before sizing workers.
- For CPU-bound tasks, start near available CPUs and benchmark; avoid treating it as a rigid formula.
- For I/O-bound tasks, scale concurrency with wait times while bounding pools and dependencies.
- Apply Amdahl's law thinking to sequential sections before expecting linear scaling.
- Inspect physical cores, logical processors, CPU quota, cpuset, and CPU throttling.
- Monitor run queues, context switches, lock wait, memory bandwidth, allocations, and GC.
- Use bounded queues and backpressure to avoid retaining unbounded tasks in heap.
- Separate executors by work type when justified by measurements; sum workers and resources process-wide.
- Use virtual threads to manage large blocking workloads when suitable while bounding downstreams.
- Benchmark with warm-up, repeats, and representative workloads; compare throughput alongside p95/p99 latency.
- Select operating points with headroom rather than chasing fragile peak throughput in ideal conditions.

Scaling limits appear when parallelizable work no longer offsets coordination overhead and resource contention. Adding threads helps only when independent tasks await execution or overlapping waits exist; adding cores helps only when CPU truly bottlenecks and workloads can use added capacity. Measuring accurately in the target deployment environment, identifying the first saturated resource, and tuning concurrency to SLOs keeps throughput steady without wasting threads or CPU.
