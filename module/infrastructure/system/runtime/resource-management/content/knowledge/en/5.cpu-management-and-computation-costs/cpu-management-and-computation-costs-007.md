# Context Switch Costs When Thread Counts Exceed Processing Demand

In multithreaded applications, many threads may be ready to run simultaneously while available CPUs remain finite. When runnable threads exceed the CPUs able to execute them concurrently, the scheduler must time-slice CPU access across threads. Every switch from one thread to another carries costs to save and restore execution state, run scheduling logic, and potentially degrade CPU cache efficiency.

Context switching is necessary for the operating system to share CPUs across tasks. Problems arise when an application spawns too many threads competing for CPU: time spent scheduling and switching climbs, cache locality drops, lock contention worsens, and throughput can stagnate despite rising thread counts. Latency—especially p95 and p99—can also deteriorate.

This lesson focuses on context switch costs when thread counts exceed processing demand. It helps learners distinguish total threads from genuinely runnable threads, understand direct and indirect costs, choose concurrency appropriately for CPU-bound and I/O-bound tasks, and measure context switches, run queues, CPU throttling, throughput, and tail latency to find saturation points rather than guessing settings.

## Learning Objectives

After this lesson, learners can:

- Explain OS-level context switches and distinguish them from runtime-managed task switching.
- Distinguish total threads, runnable threads, and effective CPUs.
- Describe direct costs, indirect costs, and the impact of oversubscription.
- Estimate initial worker counts for CPU-bound and I/O-bound workloads.
- Configure bounded thread pools, bounded queues, and appropriate rejection policies.
- Understand why virtual threads lower the cost of managing many blocking tasks without increasing CPU capacity.
- Measure context switches, run queues, CPU throttling, throughput, and tail latency to select sound configurations.

## 1. What Is a Context Switch?

A context switch is the process where the CPU stops executing one thread and switches to another. For the suspended thread to resume accurately later, the system must preserve and restore required execution state.

This state can include:

- Program counter or instruction pointer indicating the next instruction to execute.
- CPU registers and relevant processor state.
- Stack pointer and thread stack state.
- Scheduling metadata, thread state, and kernel bookkeeping.
- Address-space information when switching between different processes.

On operating systems with preemptive scheduling, the kernel may suspend a running thread so another can use the CPU. This happens when a time quantum expires, a higher-priority thread becomes runnable, or load balancing occurs. Threads also yield the CPU when waiting on I/O, locks, timers, or other events.

Switching between two threads in the same process typically avoids changing the entire virtual address space required when switching processes. Even so, the kernel still swaps execution state and the scheduler still selects the next thread. Thus, intra-process thread switches are lighter than process switches, yet not free.

Distinguish a context switch from a user-mode to kernel-mode transition. A system call or interrupt may enter kernel mode and return to the same thread without switching threads. Conversely, a thread switch can happen during interrupt handling or kernel scheduling. Not every kernel entry is a context switch.

## 2. Why Do Context Switches Occur?

Common causes include:

1. **Preemption:** a running thread is paused so the scheduler grants CPU to another thread.
2. **Blocking:** a thread waits on I/O, locks, conditions, semaphores, timers, or events and cannot proceed.
3. **Wake-up:** a waiting thread becomes runnable and competes with other threads for CPU.
4. **Yield:** a thread voluntarily yields the CPU.
5. **Interrupts and kernel scheduling:** kernel activity may trigger a switch if another thread needs to run.

Not every block triggers an immediate switch to another thread; the scheduler may pick another runnable thread or the CPU may briefly lack suitable work. Similarly, a timer interrupt does not always change the active thread.

A Java thread in `BLOCKED` or `WAITING` state usually does not burn CPU running application code continuously. `BLOCKED` in Java means waiting to enter an intrinsic monitor; `WAITING` or `TIMED_WAITING` may mean waiting on a condition, semaphore, future, or timer. Blocking I/O can still appear as `RUNNABLE` in Java `Thread.State` even while the native thread blocks inside the kernel. Once its wait condition clears, the thread becomes runnable again and competes for CPU. Therefore, total JVM thread count alone is insufficient to diagnose oversubscription.

### Distinguishing Total Threads and Runnable Threads

| Concept | Meaning | Relation to Context Switching |
|---|---|---|
| Total threads | All threads existing in the process/JVM | Can be large while many threads sleep or wait |
| Running threads | Threads executing on a CPU at observation time | Simultaneous count is capped by allocated CPUs |
| Runnable threads | Threads ready to run or running, competing for CPU | Directly drives pressure on the scheduler |
| Blocked/Waiting threads | Threads waiting on locks, I/O, conditions, or events | Typically consume no CPU while waiting, but can create runnable bursts on wake-up |
| Effective CPUs | Actual CPU capacity permitted to the process/container | Bounds how many threads can run simultaneously |

A server with 500 threads where only 8 are runnable and the rest wait on I/O may not experience CPU oversubscription. Conversely, a program with 40 continuously computing threads inside a 4-CPU container has many runnable threads competing for those 4 CPUs.

## 3. Effective CPUs and Oversubscription

Oversubscription occurs when tasks wanting to execute concurrently exceed available CPU capacity. In thread terms, watch runnable threads versus effective CPUs, not merely created thread counts.

A process's CPU capacity can be bounded by:

- Logical CPUs available on the host.
- CPU affinity or cpuset assigned to the process/container.
- Container or cgroup CPU quota.
- Runtime or orchestrator resource limits.
- Other workloads sharing CPU on the node.

If a container has a CPU quota equivalent to 4 CPUs, the application must not assume it can use all physical CPUs on the host. A container given a wide cpuset but a tight quota still gets throttled once its period quota runs out.

Modern JVMs generally detect container limits and report available processors via `Runtime.getRuntime().availableProcessors()`. Still, verify JDK version, container configuration, and how the platform enforces quotas. With fractional quotas or complex setups, an integer return value does not always express true CPU budgets accurately.

For instance, if a container has a 4-CPU budget yet the application spawns 40 CPU-bound threads, many threads wait for scheduler time. Raising to 80 threads does not raise the container's maximum compute capacity above 4 CPUs. The increase mainly adds contending tasks and state to manage.

### Oversubscription Diagram

~~~mermaid
flowchart TD
    A[40 runnable CPU-bound threads] --> B[Scheduler]
    B --> C[CPU 1]
    B --> D[CPU 2]
    B --> E[CPU 3]
    B --> F[CPU 4]
    B --> G[Remaining threads wait their turn]
    C --> H[Quantum expires or preempted]
    D --> H
    E --> H
    F --> H
    H --> B
~~~

This diagram assumes an application granted 4 CPUs with many continuously runnable threads. Threads receive CPU turns from the scheduler. More workers do not create more CPUs; they only increase contention for execution slots.

## 4. Direct Costs of Context Switching

A context switch incurs these direct costs:

**Saving and restoring state.** The kernel saves the paused thread's state and loads the next thread's state. Exact work depends on CPU architecture, kernel, and switch type.

**Running the scheduler.** The kernel updates runnable state, selects the next thread, and manages run queues and scheduling structures. With many runnable threads, queue management and selection grow heavier.

**Execution mode transitions.** Switching between user mode and kernel mode can occur on scheduling paths. While not the entire cost of a context switch, it is part of the surrounding activity.

**CPU pipeline effects.** The CPU may need to refill instructions and data for the incoming thread. Microarchitectural state such as pipelines, branch predictors, and caches may become less favorable for the next workload.

No single fixed nanosecond cost applies universally to every context switch. Cost varies with architecture, kernel, switch type, cache state, load, and concurrent activity. Never multiply a number copied from another machine by context switch counts and treat it as exact time lost by your application.

## 5. Indirect Costs: Cache Locality and Memory Contention

In many workloads, indirect effects outweigh saving and restoring registers.

### 5.1. Reduced Cache Locality

CPUs maintain cache tiers to keep hot data and instructions close to execution cores. A thread typically exhibits locality: iterating over relatively stable data and code paths.

When the CPU switches to another thread, the incoming thread may access a different working set. Cache lines used by the previous thread may gradually be evicted. When the original thread resumes, it may reload data from lower-level caches or RAM, raising memory latency and cutting instructions completed per unit time.

Context switches do not necessarily flush entire caches. Shared caches or preserved lines may still hold useful data. Real impact depends on working set size, cache sharing, interleaving duration, and CPU architecture.

### 5.2. TLB and Address Space

The TLB caches virtual-to-physical address translations. Switching processes changes address spaces, affecting the TLB and requiring mechanisms to keep translations valid. Modern CPUs may use ASID/PCID or equivalents to avoid full TLB flushes.

Switching threads within the same process generally preserves the address space, avoiding part of this overhead. Nevertheless, thread switches can still disturb caches and other microarchitectural structures.

### 5.3. Cache Line Contention and False Sharing

Multiple threads can update distinct variables residing on the same cache line. Cache coherence protocols coordinate ownership of that cache line across cores. False sharing forces cores to bounce cache lines back and forth even though application logic shares no logical variable.

As thread count grows, contention frequency can rise. In some workloads, adding threads lowers throughput as cache-line transfers and synchronization delays climb.

### 5.4. Lock Contention and Convoys

When multiple threads need a shared lock, only one (or a few) can enter the critical section at once. Remaining threads may block, wake up, and contend again. This triggers context switches and raises latency.

A lock convoy occurs when threads queue repeatedly behind a lock or serialized resource. A larger thread pool does not parallelize the critical section. It only lengthens lock wait queues and increases wake-up/switch churn.

## 6. Why Can Too Many Threads Reduce Throughput?

With finite CPU, CPU-bound throughput is ultimately capped by usable CPU cycles and work required per request. Once enough workers exist to keep CPUs busy, adding more creates zero compute capacity.

Extra runnable threads can increase:

- Preemptions and context switches.
- Wait time in run queues.
- Scheduling and thread-management overhead.
- Cache misses and memory stalls.
- Lock contention, wake-ups, and back-and-forth switches.
- Thread stack memory and memory pressure.
- Tail latency as a single request waits through multiple CPU scheduling turns.

This explains a familiar pattern: scaling a thread pool from 4 to 8 boosts throughput, whereas scaling from 32 to 64 yields flat or declining throughput. Exact saturation depends on workload and environment.

### Qualitative Example

Suppose an application runs in an 8-effective-CPU container executing pure CPU encryption:

| CPU-Bound Workers | Simultaneously Runnable CPUs | Likely Behavior |
|---:|---:|---|
| 2 | 2 of 8 | May underutilize CPUs |
| 4 | 4 of 8 | Throughput likely increases |
| 8 | 8 of 8 | Likely reaches high CPU utilization |
| 16 | 8 of 8 | Remaining 8 workers regularly wait for turns |
| 64 | 8 of 8 | Run queues and contention overhead likely rise noticeably |

This illustrates capacity relationships, not a benchmark. Real results depend on compute duration, memory bandwidth, critical sections, GC, quotas, and co-located workloads.

## 7. Choosing Thread Counts by Workload Type

No single thread count fits every application. Distinguish CPU-bound from I/O-bound tasks.

### 7.1. CPU-Bound

CPU-bound tasks primarily burn CPU, such as compression/decompression, encryption, image processing, numerical computation, or in-memory analytics.

A common baseline is workers close to effective CPUs. With 8 effective CPUs, starting measurements around 8 workers for a CPU-bound pool is sensible. Then test lower and higher counts to observe GC, memory bandwidth, locks, and background tasks.

Never assume adding one more thread always boosts CPU utilization. Once every core is busy, extra threads mostly fight for runtime.

### 7.2. I/O-Bound

I/O-bound tasks frequently wait on databases, networks, files, or external services. While one thread waits on I/O, the CPU can serve another. Therefore, worker counts above effective CPUs can remain beneficial.

A common heuristic to estimate initial threads for workloads with wait time is:

**N_threads ≈ N_CPU × U_CPU × (1 + W/C)**

Where:

- N_CPU is the effective CPU count.
- U_CPU is target CPU utilization, from 0 to 1.
- W is average wait time per task.
- C is average CPU time per task.

For example, with 8 effective CPUs, target utilization 0.8, 20 ms CPU time, and 80 ms I/O wait per task:

**N_threads ≈ 8 × 0.8 × (1 + 80/20) = 32**

This is an initial estimate, not a mandatory setting. Wait times fluctuate widely; dependencies impose connection caps; oversized queues cause requests to miss deadlines. Validate under realistic load and bound downstream pools.

If I/O uses asynchronous or non-blocking APIs, you do not need one platform thread per waiting operation. That model handles high concurrency with fewer threads, yet still requires bounding load and buffers.

### 7.3. Comparing Concurrency Choices

| Characteristic | CPU-Bound | I/O-Bound |
|---|---|---|
| CPU time | Dominates total duration | Small fraction, interleaved with waits |
| Worker baseline | Near effective CPU count | Can exceed CPU count |
| Risk of excess threads | Oversubscription, context switches, cache/lock contention | Connection exhaustion, queue growth, downstream overload |
| Metrics to watch | CPU utilization, run queue, context switches, throughput | Pool wait, I/O latency, pending requests, timeouts |
| Optimization focus | Cut CPU work, improve parallel efficiency, reduce contention | Cut wait times, use async where appropriate, bound concurrency |

## 8. Bounded Thread Pools and Queues

Spawning a new thread per request grows thread counts with traffic and makes behavior hard to control. Thread pools reuse workers, cap concurrent executions, and enforce policies under overload.

For CPU-bound tasks, start with workers matching effective CPUs and a bounded queue:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
    cpuCount,
    cpuCount,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

This assumes the JDK/runtime accurately detects environment processor limits. Inside containers, verify quota and CPU affinity to confirm the baseline. Queue size 256 is illustrative; size it by arrival rate, service time, and business deadlines.

When pool and queue fill, `AbortPolicy` throws `RejectedExecutionException`. The application must handle rejections: return overload errors, throttle acceptance, or apply backpressure. Never ignore the exception and pretend the task ran.

Controlled executor shutdown:

~~~java
cpuExecutor.shutdown();

try {
    if (!cpuExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
        cpuExecutor.shutdownNow();
    }
} catch (InterruptedException exception) {
    cpuExecutor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Executors must have clear component ownership. Never call `shutdown` from inside a single request or task just because its work finished. The application or service lifecycle manager stops intake, awaits workers, and terminates the pool.

### Queues Do Not Replace Processing Capacity

A bounded queue absorbs brief bursts, yet cannot cure arrival rates persistently exceeding processing speed. Oversized queues hold requests too long, causing deadline expirations before execution. Undersized queues reject sooner while keeping latency and memory predictable.

Monitor queue depth, wait times, rejected tasks, and deadlines. Backpressure or admission control aligns intake rates with current capacity.

## 9. Java Virtual Threads and CPU Limits

Virtual threads (formally supported since JDK 21) represent many blocking tasks without allocating one platform thread per task. The JVM scheduler mounts virtual threads onto carrier platform threads. When a virtual thread executes a supported blocking operation, it yields its carrier so another virtual thread can run.

This cuts the cost of maintaining large thread counts for I/O-bound workloads. However:

- Physical CPUs and CPU quotas do not increase.
- CPU-bound tasks still require carrier execution time and compete with other tasks for CPU.
- Creating millions of runnable compute-bound virtual threads does not increase CPU throughput.
- Downstream resources—database connections, sockets, file descriptors, memory—remain finite.
- Bound concurrency to scarce dependencies with semaphores or appropriate pools.

Example using virtual threads for multiple I/O tasks:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<Response>> futures = new ArrayList<>();

    for (URI uri : uris) {
        futures.add(executor.submit(() -> fetch(uri)));
    }

    for (Future<Response> future : futures) {
        consume(future.get());
    }
}
~~~

This illustrates spawning a virtual thread task per URI. In real applications, bound or stream the work list in batches; unbounded submission can still flood downstream dependencies with excessive concurrent requests. This executor also has a lifecycle requiring closure.

When CPU-bound workloads run in parallel, cap concurrent computations near effective CPUs regardless of whether they run on platform or virtual threads. Virtual threads change concurrency management cost, not the CPU budget.

## 10. Signs of Oversubscription

Common symptoms include:

| Symptom | Possible Interpretation | Further Checks |
|---|---|---|
| High CPU, flat throughput | CPU saturated or work fails to scale | Run queue, lock contention, CPU profile |
| High thread count, many RUNNABLE threads | Tasks may be competing for CPU | Separate running vs. runnable and check OS state |
| Context switches climb with latency | Heavy scheduling or frequent block/wake-up cycles | Voluntary/involuntary switches, I/O wait, run queue |
| Low CPU yet high latency | Threads waiting on locks, I/O, or pools | Thread dumps, pending pool counts, dependency latency |
| Rising CPU throttling | Container exhausts period quota | Cgroup CPU stats, quota, and period |
| p95/p99 spikes when adding workers | Queueing, contention, or tail delays rising | Queue wait, locks, GC, and dependencies |
| Rising GC or memory pressure | Extra threads/tasks allocate objects, stacks, or queues | Heap, allocation rate, native memory, thread count |

High context switches alone do not prove oversubscription. An I/O-bound server naturally switches frequently as threads block and wake up. Combine context switches with runnable threads, run queues, CPU utilization, CPU throttling, and latency.

Read JVM thread dumps carefully. Java's `RUNNABLE` state does not guarantee a thread burns CPU at that exact instant; it may be runnable or executing, and some native I/O shows differently. Correlate with OS-level thread metrics or JFR for clarity.

## 11. Measuring Context Switches and Performance

Evaluating thread pools requires measuring at OS, JVM, and application levels.

### 11.1. OS/Container Metrics

- Context switches over time, split into voluntary and involuntary if supported.
- Run queue depth or tasks waiting for CPU.
- Per-core and per-process CPU utilization.
- Cgroup/container CPU throttling.
- CPU migrations and cache counters if deep profiling is needed.
- Kernel thread/task count of the process.

On Linux, use tools such as the following when installed and permitted:

~~~bash
vmstat 1
pidstat -w -p <PID> 1
pidstat -u -t -p <PID> 1
perf stat -e context-switches,cpu-migrations -p <PID>
~~~

- `vmstat` periodically reports system stats including context switches and run queue.
- `pidstat -w` tracks process/thread context-switching activity.
- `pidstat -u -t` reports per-thread CPU utilization.
- `perf stat` counts hardware/kernel events if permissions allow; stop with Ctrl+C after the observation window.

Column names and availability vary across tool versions, kernels, permissions, and container setups. Normalize absolute counts by time or request volume when comparing runs.

### 11.2. JVM Metrics

- Current, peak, and per-state thread counts.
- Per-thread CPU time when supported.
- Thread contention and monitor/lock wait durations.
- Allocation rate, GC pauses, and GC duration.
- Executor queue depth, active workers, and rejected tasks.
- Active task counts and wait duration before worker execution.

Java Flight Recorder (JFR) provides events for thread parking, monitor contention, and scheduling depending on version and recording settings. Thread dumps via `jcmd` or equivalents show what threads wait on at an instant. JFR and thread dumps complement each other: JFR shows trends over time, while thread dumps capture point-in-time snapshots.

### 11.3. Application Metrics

- Throughput: requests or tasks completed per second.
- Latency: p50, p95, and p99.
- Queue wait time: duration tasks wait for a worker.
- Service time: execution duration once started.
- Rejection rate: share of tasks rejected.
- Error rate and timeouts.
- CPU usage relative to allocated CPU quota.

Do not rely solely on CPU utilization. One setup may run near 100% CPU with poor throughput due to lock contention or cache misses. Another may use less CPU with superior tail latency and better SLA compliance.

## 12. Workflow for Finding the Right Worker Count

A benchmark workflow can follow these steps:

1. Classify workload as CPU-bound, I/O-bound, or mixed.
2. Determine effective CPUs, quota, and CPU affinity in the target deployment environment.
3. Choose a baseline: near effective CPUs for CPU-bound; wait/compute ratio estimate for I/O-bound.
4. Hold data, input load, JVM flags, CPU/memory limits, and dependencies constant across comparisons.
5. Warm up adequately so JIT, caches, and connection pools stabilize.
6. Test a controlled worker range, e.g., 1, 2, 4, 8, 12, 16, 24, 32 if within budget.
7. Record throughput, p50/p95/p99, CPU, run queue, context switches, throttling, queue wait, rejections, GC, and dependency latency.
8. Run each configuration long enough and repeat multiple times to avoid noisy single-run conclusions.
9. Select the operating region meeting throughput demand, hitting tail latency targets, and preserving resource headroom.
10. Re-verify under peak load, slow dependencies, and shutdown.

Avoid changing multiple variables simultaneously. Changing threads, queues, and CPU limits at once hides which change caused the result.

### Interpreting Benchmark Results

| Observation When Adding Workers | Interpretation | Action |
|---|---|---|
| Throughput climbs, latency stable, spare CPU | Parallelism not yet fully utilized | Test cautious increases |
| Throughput flat, context switches/run queue rise | Near or past saturation point | Reduce workers or cut CPU-contending work |
| Throughput drops, p95/p99 climbs | Oversubscription or contention likely dominates | Inspect runnable threads, locks, caches, and queues |
| Low CPU, many waiting workers | Likely I/O or dependency bound | Check pools, timeouts, network, and databases |
| Rising CPU throttling | CPU demand exceeds quota | Adjust concurrency or CPU budget per operational goals |

## 13. Ways to Reduce Excess-Thread Overhead

**Bound worker counts.** Use thread pools or executors with concurrency tuned to workload type. Avoid spawning platform threads per CPU-bound task.

**Bound queues.** Finite queues prevent holding unbounded waiting work. Define explicit rejection, backpressure, or fallback policies.

**Cut CPU time per task.** Optimize algorithms, reduce allocations, avoid duplicate calculations, and batch where helpful. Cutting work usually beats adding workers.

**Reduce lock contention.** Shrink critical sections, limit shared mutable state, consider concurrent data structures, or partition by key. Avoid lock-free techniques without proving both benefit and correctness.

**Avoid uncontrolled nested parallelism.** If requests already run on a pool and invoke parallel streams or another executor, total runnable tasks can exceed budgets. Align concurrency budgets across layers.

**Separate workloads.** CPU-bound, I/O-bound, and background tasks may warrant distinct executors or quotas so one category cannot starve another.

**Use async or virtual threads appropriately.** For I/O-bound work, non-blocking models or virtual threads cut idle platform threads. For CPU-bound work, still bound concurrent computation.

**Respect CPU quotas.** Size to actual container capacity, not host physical cores if the application does not own the host.

## 14. End-to-End Example: Image Processing API

Suppose an API receives images, decodes, resizes, and stores results. Decoding and transforming are largely CPU-bound, whereas reading requests and writing to object storage may wait on I/O.

A viable design:

1. Apply admission control to cap concurrently processed images.
2. Use a CPU executor sized near effective CPUs for decoding and transforming.
3. Use a bounded queue to absorb brief bursts; fail fast when full.
4. Use an I/O executor or async API for storage writes where appropriate.
5. Limit concurrent connections and timeouts to object storage.
6. Monitor CPU time, queue wait, context switches, p95/p99, and storage durations.
7. Cap image dimensions and buffer memory to prevent a single request from consuming abnormal resources.

Raising CPU workers from 8 to 64 inside an 8-CPU container does not make 56 extra CPUs appear. Those 56 extra workers lengthen the run queue, inflate context switches, and delay I/O or other requests. Conversely, using only 4 workers when 8 CPUs sit underutilized may leave throughput on the table—raising toward 8 can help. Confirm with benchmarks under identical quota and load.

## 15. Thread Configuration Review Checklist

- [ ] Classified workload as CPU-bound, I/O-bound, or mixed.
- [ ] Obtained effective CPUs from the real deployment environment and checked quota/cpuset.
- [ ] Distinguished total threads from runnable threads.
- [ ] Bounded CPU executor worker counts.
- [ ] Bounded queues and handled rejection policies.
- [ ] Checked for nested parallelism exceeding concurrency budgets.
- [ ] Applied virtual threads to suitable workloads while bounding downstream resources.
- [ ] Tracked context switches, run queues, CPU throttling, thread states, and queue wait.
- [ ] Measured throughput and p95/p99 alongside CPU utilization.
- [ ] Benchmarked under identical workloads and resource limits.
- [ ] Verified stability during peak load, slow dependencies, and shutdown.

## Conclusion

Context switching is essential for operating systems to share CPUs across threads. When runnable threads outnumber effective CPU capacity, applications incur state-save/restore overhead, scheduling work, degraded cache locality, lock contention, and run-queue delays. Large total thread counts alone do not prove oversubscription; examine runnable threads alongside allocated CPU capacity.

For CPU-bound tasks, sizing workers near effective CPUs is a sound benchmark baseline. For I/O-bound tasks, higher concurrency often helps because threads wait, yet must respect pool and dependency caps. Bounded thread pools, bounded queues, backpressure, and measuring throughput with tail latency reveal the right balance. Virtual threads cut concurrency management costs for blocking tasks without creating extra CPU capacity.
