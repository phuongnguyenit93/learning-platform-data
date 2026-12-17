# Detecting Available Processors in the JVM and Its Impact on Pools

The JVM uses information about the number of available processors to choose or initialize several concurrency mechanisms. This value can affect the common `ForkJoinPool`, parallel streams, GC/JIT threads, and libraries that automatically pick default worker counts. If the JVM sees the host's CPU count while the container is only allocated a fraction of CPU, the application can spawn too many workers, contend for CPU, and get throttled. If the JVM sees fewer processors than actual capacity, the application can leave parallel processing capacity unused.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, it is necessary to understand the source of the processor count, how the JVM detects container limits, and when pools read that value. Available processor count is one input to sizing; it does not replace measuring CPU utilization, CPU throttling, queue wait, downstream capacity, or load testing.

## 1. What Is an Available Processor in the JVM?

In Java, `Runtime.availableProcessors()` returns the number of processors the JVM considers available to the application. On conventional systems, this value is close to the number of logical CPUs the process can use. In containers, modern JVMs can account for certain container CPU limits rather than looking only at the host CPU count.

This value has the following characteristics:

- It is an integer, at least 1.
- It reflects the processors the JVM believes it can use based on runtime detection.
- It can differ from the host's physical cores or logical processors.
- It can change during JVM execution in certain environments.
- It does not tell how much CPU is currently idle.
- It does not guarantee the application can use all those processors continuously if a CPU quota applies.

For example, a host has 32 logical CPUs while a container is limited to roughly 2 CPUs. A JVM with proper container awareness may return a number close to the container limit instead of 32. Check the actual value inside the exact image, JDK build, and running configuration.

## 2. Distinguishing Physical CPU, Logical CPU, and JVM Processors

Three numbers are frequently confused:

| Concept | Meaning |
|---|---|
| Physical CPU/core | Physical processing hardware |
| Logical processor | Hardware execution thread scheduled by the OS, potentially including SMT/Hyper-Threading |
| JVM available processors | Processor count the JVM believes the process can use |

A logical processor is not equivalent to a full physical core. Two logical processors sharing a single core's resources may not yield double throughput.

The JVM's processor count is also not necessarily equal to the host's logical processors. Container CPU affinity, quota, JVM flags, and JDK implementation can alter this value.

When sizing pools, record all three layers if possible: host specs, container CPU limits, and the actual JVM value.

## 3. CPU Affinity and Cpuset

CPU affinity determines which set of CPUs a process or thread is allowed to run on. In Linux, `cpuset` can restrict a container to a specific set of CPUs.

For example, a container may only be permitted to run on CPUs 4 and 5. Even if the host has 32 logical CPUs, the process is not scheduled on the remaining CPUs.

`cpuset` is a placement limit on permitted CPUs. It differs from CPU quota: a process may be permitted to run on 8 CPUs yet only granted total CPU time equivalent to 2 CPUs.

Inspecting `cpuset` in a Linux container requires checking the actual cgroup configuration; mount paths can differ across cgroup v1, v2, and orchestration environments.

## 4. CPU Quota and Period

CPU quota limits the amount of CPU time a cgroup is allowed to consume during a period. For example, a quota equivalent to 150 ms in a 100 ms period represents an average budget of about 1.5 CPUs during that cycle.

Quota does not tie operations to a specific core. A container can run concurrently across multiple CPUs for part of a period and then be throttled once the quota is exhausted.

Therefore, a container can have many runnable workers without enough CPU time to run them all. When quota runs out, threads may be delayed even if other host CPU processors remain idle.

## 5. CPU Shares or Weight Differs from CPU Quota

CPU shares in cgroup v1 or CPU weight in cgroup v2 express relative priority when multiple cgroups contend for CPU. This is not an independent hard cap like quota.

| Mechanism | Meaning |
|---|---|
| cpuset | Which CPUs the process is allowed to run on |
| CPU quota | Total CPU time allowed to be consumed within a period |
| CPU shares/weight | Relative weight when contending for CPU |
| JVM processor count | Number of processors the JVM uses for certain runtime decisions |

Do not infer fixed CPU capacity solely from shares/weight. When the host is idle, a cgroup can use more CPU than its relative share unless blocked by quota or other limits.

## 6. Cgroup v1 and Cgroup v2

On Linux, container runtimes typically use cgroups to enforce CPU and memory limits. File names and mount structures depend on the version:

| Information | Common cgroup v1 | Common cgroup v2 |
|---|---|---|
| CPU quota/period | `cpu.cfs_quota_us`, `cpu.cfs_period_us` | `cpu.max` |
| CPU throttling | `cpu.stat` | `cpu.stat` |
| CPU set | `cpuset.cpus` | `cpuset.cpus.effective` |
| Memory limit | `memory.limit_in_bytes` | `memory.max` |

Exact paths lie under the corresponding cgroup mount and may differ across containers. Read the process's actual cgroup rather than assuming it is always the root directory.

CPU quota, cpuset, and throttling provide complementary context for understanding processor count. Do not write custom logic that reads a single fixed file and treats it as definitive across all runtimes.

## 7. JVM Container Awareness

Modern HotSpot builds can detect certain container limits on Linux. This mechanism is commonly called container awareness or container support.

The JVM may use cpuset and CPU quota information to determine the effective processor count. Support scope and interpretation depend on JDK version, vendor, operating system, cgroup version, and flags.

Common milestones:

- Container awareness was built into modern JDKs starting with the JDK 10 line.
- Some OpenJDK 8 builds backported container support, though the exact update/build must be verified.
- Cgroup v2 support depends on JDK version; newer JDKs provide better compatibility.
- The `UseContainerSupport` flag and its default state must be checked against the deployed JDK distribution.

Do not rely solely on major version numbers. Vendors may backport features or change defaults; inspect the flags and output of the actual running JVM.

## 8. `Runtime.availableProcessors()` Is Not a CPU Utilization Metric

`availableProcessors()` is the processor count detected by the JVM. It is not the percentage of CPU in use, the number of idle cores, or the number of operations that can complete immediately.

For example, the JVM returns 4 processors while the container is heavily throttled. The application might still create 4 CPU workers, yet actual throughput stays low because CPU time is capped.

Conversely, low current CPU utilization does not mean pools should immediately be enlarged. Workers may be waiting on databases, networks, or locks; adding workers can overload connection pools or downstream services.

To size pools, combine processor count with CPU utilization, throttling, queue age, task execution time, blocked time, and downstream metrics.

## 9. Checking the Value Seen by the JVM

A small Java program can record processor count at startup:

~~~java
public final class CpuVisibility {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        System.out.println(
                "availableProcessors="
                        + runtime.availableProcessors()
        );

        System.out.println(
                "java.version="
                        + System.getProperty("java.version")
        );

        System.out.println(
                "java.vm.name="
                        + System.getProperty("java.vm.name")
        );
    }
}
~~~

Record this value in startup logs or a diagnostic endpoint with appropriate access controls. During investigations, compare it against container limits and actual replica counts.

There is no need to log it repeatedly on every request. This is runtime configuration data, so log it at startup and whenever relevant configuration changes.

## 10. Viewing System Settings and JVM Flags

On HotSpot, the following commands can be used depending on the JDK:

~~~text
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.info
jcmd <pid> VM.flags
~~~

`-XshowSettings:system` can display system/container info if the JDK build supports it. `PrintFlagsFinal` helps verify flags like `UseContainerSupport` and `ActiveProcessorCount`. `jcmd` requires appropriate permissions and the ability to attach to the target JVM.

In production containers, run checks inside the exact image and process. Output from a developer machine or host shell does not prove the JVM inside the container sees the same processor count.

## 11. `ActiveProcessorCount` Override

Some HotSpot JDKs support the `-XX:ActiveProcessorCount=N` flag to specify the processor count the JVM uses for internal parallelism decisions.

Example:

~~~text
-XX:ActiveProcessorCount=2
~~~

This flag is useful when you need to control the processor count the JVM uses, such as in older environments that misdetect container limits or workloads requiring a measured and validated value.

This is a JVM override; it does not change the container's CPU quota and grants no additional CPU time. Setting 8 inside a container with only a 2-CPU quota causes the JVM to size pools for 8 while the container remains restricted to its allocated CPU budget.

Do not use overrides to mask misconfigured container settings. Document the rationale, run load tests, and re-verify after changing JDKs or deployment limits.

## 12. `UseContainerSupport` and Container Limits

On supported HotSpot JDKs, `UseContainerSupport` controls whether the JVM detects certain container limits. In modern releases, this feature is typically enabled by default, though it must be verified for the specific vendor/build.

If container support is disabled or cgroups cannot be read, the JVM may see more host resources than the container is allocated. In that case, `availableProcessors()` and certain runtime defaults may mismatch actual limits.

If container support is enabled yet the processor count remains unexpected, check:

- JDK vendor and update level.
- Cgroup v1 vs. v2.
- Container runtime and cgroup mounting.
- Actual CPU quota/period and cpuset.
- JVM override flags.
- Process permissions to read cgroups.

## 13. Processor Count Is an Integer While CPU Quota Can Be Fractional

CPU quota can equal 0.5, 1.5, or 2.5 CPUs. `Runtime.availableProcessors()` only returns an integer, so it cannot precisely represent every fractional CPU time allocation.

How the JVM translates quota into processor count depends on implementation and version. Do not assume all JDKs round by the same rule.

For example, a container has a 1.5 CPU quota while the JVM returns 2. This does not mean the container can run two full CPUs continuously; the total budget remains roughly 1.5 CPUs per quota. When sizing pools, account for throttling and benchmarks rather than treating 2 as absolute capacity.

## 14. When Pools Read `availableProcessors()`

Some pools or libraries read `availableProcessors()` at initialization and cache the result. If the container CPU limit changes later, pools may not automatically resize.

Scenarios to watch:

- The JVM starts before CPU limits are applied.
- Container orchestration changes the CPU limit.
- The runtime updates processor count, yet a library only read it once.
- Pools are created before application configuration finishes.
- Frameworks initialize common pools or event loops before custom settings apply.

Record when pools are created and their actual configuration. Do not assume a changing runtime value automatically updates every executor.

## 15. `ForkJoinPool` Common Pool

`ForkJoinPool.commonPool()` is a shared pool within the JVM used for certain fork/join tasks and default async APIs. Parallel streams typically use the common pool in common Java implementations; `CompletableFuture` async methods also typically use the common pool when no explicit executor is passed.

The default parallelism of the common pool is typically derived from the processor count, targeting roughly `availableProcessors()` minus one, subject to a minimum per contract/runtime. It can be configured via the system property `java.util.concurrent.ForkJoinPool.common.parallelism` before the pool is initialized.

Default values and exact behaviors must be verified per JDK. Do not use the common pool as a dumping ground for arbitrary blocking I/O.

## 16. `CompletableFuture` and the Common Pool

Methods such as `supplyAsync()` or `runAsync()` without an executor typically use the common pool under standard conditions:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::compute);
~~~

If `compute()` is CPU-bound, the common pool can be a reasonable choice for short, non-blocking work. If `compute()` calls JDBC, blocking HTTP, or waits on long locks, common-pool workers can get tied up and slow down unrelated tasks.

For blocking operations, pass a dedicated executor with bounded worker count and explicit queue:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                this::callBlockingDependency,
                blockingExecutor
        );
~~~

The dedicated executor must have capacity, a rejection policy, timeouts, and a shutdown lifecycle. Do not replace the common pool with an unbounded cached thread pool.

## 17. Parallel Streams and Processor Count

Parallel streams typically use the common `ForkJoinPool` to split work. Processor count influences default parallelism, yet actual speed also depends on:

- Spliterator size and splitting behavior.
- Per-element cost.
- Allocations and GC.
- Memory bandwidth and cache locality.
- Locks/contention.
- Blocking inside the pipeline.
- Other tasks sharing the common pool.

A small stream can run slower in parallel due to task-splitting and result-merging overhead. Use parallel streams only when the workload splits independently and benchmark under the exact CPU quota.

## 18. `ThreadPoolExecutor` Does Not Automatically Derive Worker Count from `availableProcessors()`

`ThreadPoolExecutor` takes `corePoolSize`, `maximumPoolSize`, queue, and rejection policy configured by the application. It does not automatically resize merely because `availableProcessors()` changes.

Applications often use `availableProcessors()` as an input to a configuration formula:

~~~java
int processors =
        Runtime.getRuntime().availableProcessors();

int cpuWorkers = Math.max(1, processors);

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        cpuWorkers,
        cpuWorkers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

This is a starting point for CPU-bound workers, not a universal formula for every workload. Tune using benchmarks, queue wait, CPU throttling, and service latency.

## 19. Sizing Pools for CPU-Bound Work

CPU-bound tasks primarily consume CPU rather than waiting on I/O. A common starting point is a worker count near the JVM's available processor count.

Some workloads may benefit from `N+1` to hide brief waits or scheduling overhead, yet extra workers can also cause context switching and cache contention. There is no single formula valid for every CPU-bound operation.

Measure:

- CPU utilization and throttled time.
- Throughput as worker count varies.
- p95/p99 execution time.
- Context switches and run queue.
- Allocation rate and GC pauses.
- Queue wait and rejections.

If container quota is low, having more workers than the CPU budget allows can leave tasks simultaneously runnable yet throttled, raising latency.

## 20. Sizing Pools for Blocking I/O

Blocking I/O tasks may spend most of their time waiting on databases, HTTP, or file systems. Consequently, worker counts can exceed processor counts, yet must be bounded by downstream capacity and waiter budgets.

A common estimation heuristic:

~~~text
threads ~= CPU cores x (1 + wait time / compute time)
~~~

This is merely a heuristic for initial experiments. It does not fully account for connection pools, queues, memory per task, deadlines, bursts, or multiple concurrent dependencies.

If each worker waits on a database connection, raising workers to 500 when the pool has 30 connections only creates more waiters. Use semaphores/bulkheads and bounded queues to cap total in-flight work.

## 21. Separating CPU-Bound and Blocking I/O Pools

A long CPU task can occupy blocking I/O workers; conversely, stalled I/O tasks can occupy workers intended for CPU work.

Separating executors by workload class helps isolate failure domains:

| Pool | Sizing target | Examples |
|---|---|---|
| CPU-bound | Near CPU budget, benchmark-adjusted | Compression, hashing, heavy parsing |
| Blocking I/O | Per downstream capacity and waiter budget | JDBC, legacy HTTP clients |
| Scheduled | Few threads, short non-blocking tasks | Timeouts, periodic maintenance |
| Event loop | Per library/runtime contract | Network I/O callbacks |

Each pool needs a bounded queue, rejection policy, and shutdown behavior. Separate pools do not mean infinite capacity; total workers and pending tasks must still fit within the process budget.

## 22. GC Threads and Processor Count

The garbage collector may use parallel workers based on processor count and GC configuration. GC threads compete for CPU with application workers, the JIT compiler, and other runtime tasks.

If the JVM detects too many processors relative to container quota, certain GC phases can spawn many runnable workers and get throttled. If it detects too few, GC parallelism may underutilize available capacity.

Flags such as `ParallelGCThreads` and `ConcGCThreads` can affect GC worker counts in corresponding collectors. Do not tune them independently of collector, JDK version, and CPU quota; measure GC logs, pauses, concurrent cycles, and throttling before making changes.

## 23. JIT Compiler and Other Runtime Threads

The JVM also runs threads for JIT compilation, services, reference processing, cleaners, signal handling, and frameworks. Not all of the CPU budget belongs to application executors.

If you size total application workers equal to the entire CPU quota and then add other pools, GC, and runtime threads, total runnable threads can exceed CPU capacity.

Measure the whole process rather than counting a single executor. When CPU quota is small, prioritize bounding application pools and avoid creating multiple pools with independent default parallelism.

## 24. Event Loops and Libraries Using Processor Count

Some network libraries use processor count to pick default event-loop worker counts. Other frameworks use it to choose scheduler parallelism or worker counts.

Defaults depend on library version and configuration. Do not assume all libraries use the same formula or resize automatically when container limits change.

In systems using Netty or reactive frameworks, check:

- Actual number of event-loop threads.
- Number of worker groups created.
- Whether event loops are blocked by application code.
- Number of connections/streams per event loop.
- Which library properties override default worker counts.

Event loops should run short, non-blocking callbacks. Do not increase event-loop counts to compensate for blocking handlers; offload blocking work to a bounded worker executor.

## 25. Connection Pools Should Not Be Sized Directly by CPU Count

Database connection pools and HTTP connection pools serve downstream limits, not solely CPU parallelism limits.

Database pools must consider:

- Database maximum connections.
- Total replicas and other pools of the service.
- Connections reserved for migrations, admin, and monitoring.
- Query concurrency and transaction duration.
- Database CPU, lock contention, and I/O capacity.

HTTP clients must consider protocol and multiplexing. HTTP/1.1 often needs more connections for concurrent requests; HTTP/2 can multiplex many streams over one connection yet still has stream limits and server capacity constraints.

Do not set `maximumPoolSize = availableProcessors()` out of habit. Excessive connection counts can overload databases or downstream services.

## 26. Pool Sizing Must Be Calculated Across the Entire Deployment

One replica might have a CPU quota of 2 and a database pool of 20. If autoscaling scales to 10 replicas, total pool capacity can reach 200 connections.

Calculate the total:

~~~text
deployment connection budget
    = max pool size per replica x maximum replica count
      + other clients and operational reserve
~~~

Similarly, total CPU requests/limits and worker counts scale with replicas. Local quotas do not automatically create global quotas.

When autoscaling, set per-replica pool limits based on maximum replica count or use a quota coordinator/downstream enforcement for globally constrained resources.

## 27. Virtual Threads Do Not Increase CPU Capacity

Virtual threads allow creating many blocking tasks with lower thread overhead in many cases. They do not give the container more CPU time and do not allow CPU-bound tasks to run in parallel beyond quota.

With virtual threads:

- Bound concurrency to databases/HTTP using semaphores or pools.
- Bound the number of waiters and pending tasks.
- Preserve deadlines/cancellation.
- Monitor pinned carrier threads according to JDK and code paths.
- Do not use virtual thread count as a measure of CPU capacity.

You can have thousands of virtual threads while only a handful of operations are permitted to touch a dependency concurrently. CPU quota still governs the total CPU time the process receives.

## 28. Oversubscription and CPU Throttling

Oversubscription occurs when more threads are runnable than the CPU can physically process in that interval. Some oversubscription can help I/O-wait workloads, yet too many CPU-bound workers typically increase:

- Context switching.
- Run queue length.
- CPU cache misses.
- Lock contention.
- GC pressure from pending tasks.
- Tail latency and completion times.

In quota-constrained containers, watch throttled periods and throttled time. If queues and latency grow alongside CPU throttling, reducing workers or admission may be more effective than increasing pool sizes.

## 29. CPU Quota, Kubernetes Requests, and Limits

In Kubernetes, CPU requests and CPU limits have distinct meanings:

- CPU request is used for scheduling and can affect relative CPU weight when a node is under contention.
- CPU limit is typically enforced via quota/throttling on Linux.
- CPU affinity/cpuset may depend on node policy, QoS class, and CPU Manager configuration.

A container with a `500m` request and a `2 CPU` limit does not mean the JVM always sees 0.5 processor or can always run on two full CPUs. The JVM detects limits exposed by the runtime/cgroup; inspect the effective configuration.

Do not use CPU request as processor count when CPU limit and cgroup behavior are the enforced bounds. When no CPU limit is set, the process may see or use CPUs per node/container policy depending on the environment.

## 30. Checking CPU Throttling in Containers

On Linux, cgroup `cpu.stat` typically includes throttling figures such as throttled periods and total throttled time. Field names can vary by cgroup version/kernel.

Metrics to correlate:

- Container CPU usage.
- CPU quota and period.
- CPU throttled periods.
- Throttled time.
- CPU pressure if the system exposes PSI.
- Application worker count and runnable threads.
- Request latency and queue age.

Average CPU utilization can hide burst throttling. A container can exhaust quota early in a period and be paused for the rest of the cycle.

## 31. Changing Processor Count Does Not Automatically Resize Pools

`Runtime.availableProcessors()` may change in some JVMs/environments, yet many pools read the value at initialization and keep parallelism fixed.

If the CPU limit changes after startup:

- The common pool may already be initialized with the old parallelism.
- Application-created executors have fixed core/max sizes.
- Netty/event-loop workers may already be created.
- GC thread configuration may have been determined at JVM startup.

If dynamic capacity changes are needed, use pools with explicit resizing mechanisms or controlled pool recreation. Do not replace an executor with active tasks without managing drain, shutdown, and ownership.

## 32. Example of Logging CPU Visibility and Pool Configuration

~~~java
int processors = Runtime.getRuntime().availableProcessors();

int cpuWorkers = Math.max(1, processors);
int queueCapacity = 200;

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        cpuWorkers,
        cpuWorkers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy()
);

logger.info(
        "cpu visibility: availableProcessors={}, cpuPoolSize={}, queueCapacity={}",
        processors,
        cpuPool.getCorePoolSize(),
        queueCapacity
);
~~~

This example merely illustrates logging the detected value and creating a bounded pool. Production requires lifecycle-managed pool shutdown, tracking active count/queue/rejections, and benchmarking worker count under the exact CPU quota.

Do not log sensitive request data. Startup diagnostics should report processor count, pool sizes, and JDK version to simplify comparisons across replicas.

## 33. Testing Pool Sizing in the Exact Container

Benchmarks on a laptop or host do not represent production containers if CPU quota, cpuset, memory limit, and replica count differ.

A test plan should:

1. Use the exact JDK image and vendor.
2. Apply production-like CPU requests/limits and cpuset.
3. Verify `availableProcessors()` from inside the JVM.
4. Record common pool and executor sizes.
5. Run CPU-bound and blocking I/O workloads separately.
6. Step worker counts up/down incrementally.
7. Measure throughput, p95/p99, queue wait, and rejections.
8. Measure CPU throttling, GC, and context switching.
9. Check database/HTTP pools and downstream saturation.
10. Repeat at maximum replica count and burst traffic.

Benchmarks must hold other variables constant to isolate the impact of changing worker counts.

## 34. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using host CPU count to size containers | Oversized pools, CPU throttling | Check processor count inside the JVM |
| Treating 1.5 CPU quota as 2 full cores | Oversubscription | Measure throttling and benchmark |
| Disabling container support without checking | JVM may see host capacity | Verify `UseContainerSupport` and cgroups |
| Overriding `ActiveProcessorCount` too high | Runtime spawns parallelism beyond quota | Pick per actual capacity and measure |
| Treating `availableProcessors` as CPU utilization | Wrong scaling decisions | Monitor usage/throttling separately |
| Every pool taking the same processor count | Total workers exceed budget | Allocate budget across pools |
| Setting connection pool equal to CPU count | Database/downstream overload or starvation | Size per dependency capacity |
| Running blocking I/O on the common pool | Shared workers tied up, starvation | Dedicated bounded blocking executor |
| Adding workers when throttling is high | Latency and context switching rise | Reduce concurrency or adjust quota |
| Assuming pools resize automatically | Parallelism keeps old value | Manage controlled resize/recreate |
| Benchmarking outside containers | Results do not reflect production | Test exact image and limits |
| Ignoring replica count | Total connections/workers exceed global budget | Calculate total deployment capacity |

## 35. Procedure for Determining Processor Count and Sizing Pools

1. **Measure host:** record logical CPUs and affinity configuration.
2. **Measure container:** inspect cpuset, CPU quota/period, shares/weight, and throttling.
3. **Measure JVM:** record `availableProcessors()`, JDK vendor/version, and container flags.
4. **Check overrides:** determine `ActiveProcessorCount` and `UseContainerSupport`.
5. **Map pools:** common pool, application executors, event loops, GC/JIT, and connection pools.
6. **Classify workloads:** CPU-bound, blocking I/O, scheduled, network callbacks.
7. **Set budgets:** worker counts, queue capacities, downstream concurrency, and replica counts.
8. **Benchmark:** run under exact container limits and workload distribution.
9. **Observe:** CPU throttling, queue wait, p95/p99, GC, and downstream saturation.
10. **Adjust:** change one configuration group at a time and verify actual pools after rollout.

## 36. Review Checklist

- [ ] Physical cores, logical processors, and JVM available processors are distinguished.
- [ ] `cpuset`/CPU affinity and CPU quota/period have been checked.
- [ ] Quota is distinguished from shares/weight.
- [ ] Cgroup v1/v2 and JDK container support have been verified.
- [ ] `availableProcessors()` has been recorded from the actual process/container.
- [ ] `UseContainerSupport` and `ActiveProcessorCount` have been checked.
- [ ] Processor count is not treated as CPU utilization or a CPU time guarantee.
- [ ] Fractional CPU quota and throttling potential have been accounted for.
- [ ] Pools that read processor count at startup have been identified.
- [ ] Common pool and parallel streams do not run uncontrolled blocking workloads.
- [ ] CPU-bound and blocking I/O have separate, appropriately budgeted executors.
- [ ] GC, JIT, and event-loop threads fit within the total CPU budget.
- [ ] Connection pools are sized for dependencies, not mechanically by CPU count.
- [ ] Total workers/connections are calculated across maximum replica count.
- [ ] Virtual threads are not treated as adding CPU capacity.
- [ ] Pools have bounded queues, rejection policies, and clear lifecycles.
- [ ] Benchmarks run under exact container CPU limits.
- [ ] Metrics include CPU throttling, pool active count, queue age, rejections, and latency.

JVM processor count is an important configuration signal, yet only one part of the resource budget. Distinguish CPU affinity, quota, and weight; verify what the JVM detects inside the exact container; then size each pool by workload type and dependency capacity. The common pool, executors, GC, event loops, and connection pools all compete for process resources, so measure holistically under real CPU quotas rather than merely multiplying workers by `availableProcessors()`.
