# Measuring CPU Hot Paths and Bounding Concurrency for Compute Tasks

## 1. Lab Objectives

A compute task can consume CPU longer than expected, forcing other requests to wait, growing executor queues, and degrading p95/p99 latency. Adding more threads usually does not solve the problem if the CPU is already saturated; it can further increase runnable threads, context switches, and queueing.

This lab walks through the workflow:
1. Build a representative compute workload and measure a baseline.
2. Use a profiler to locate CPU-consuming hot paths.
3. Distinguish CPU time from wall-clock wait.
4. Confirm the bottleneck with a controlled benchmark.
5. Calculate initial concurrency based on the container's actual CPU capacity.
6. Enforce a parallelism bound using a bounded executor or admission control.
7. Compare throughput, latency, and resource usage before and after.

In the RUNTIME_RESOURCE_MANAGEMENT module, the goal is to manage CPU alongside threads, heap, queues, and deadlines. The outcome should be a bounded, observable configuration that can be verified under representative load.

## 2. What Is a CPU Hot Path?

A hot path is a code path executed frequently or consuming the majority of CPU in a workload. A method may not consume much CPU per call but become a hot path if called millions of times.

Examples:
- Repeated JSON parsing/serialization.
- Computing hashes, checksums, or signatures.
- Regex over large payloads.
- Compression/encryption.
- Object mapping and buffer copying.
- Sorting/filtering large collections.
- Compute loops with unnecessary allocations.
- Lock or atomic contention driving up CPU usage.

Do not conclude a hot path based solely on call count. Inspect self CPU (CPU time directly inside the method) and total/inclusive CPU (the method plus its callees). A parent method with high total CPU but low self CPU may simply be calling a hot dependency underneath.

## 3. Distinguishing CPU Time and Wall-Clock Time

The two time measurements answer different questions:

- **CPU time:** the time a thread actually spends executing on a CPU.
- **Wall-clock time:** elapsed time from start to finish, including time spent waiting or descheduled by the scheduler.

For example, a task takes 500 ms wall time but uses only 40 ms CPU and spends 460 ms waiting on the database. That is not a CPU hot path; adding CPU workers will not solve pool wait.

Conversely, a task taking 500 ms wall time and nearly 480 ms CPU is likely CPU-bound.

Measure both:
- Thread CPU time or profiler CPU samples.
- Task wall duration.
- Queue wait.
- Lock wait/I/O wait if present.
- Container CPU utilization and throttling.

Do not use wall latency alone to decide whether to increase or decrease CPU parallelism.

## 4. Creating a Representative Workload

The workload must resemble real work in:
- Input sizes and size distribution.
- Request/task mix.
- Method invocation counts.
- Algorithm types and data shapes.
- Warm/cold cache state.
- Success/error ratios.
- Concurrent task count.
- Payloads and object graphs retained during processing.

A benchmark loop over a tiny input can fit entirely in CPU cache and fail to represent production. Use a sufficiently large dataset, a fixed seed, and varied data cases.

Example of a simple CPU-bound task to test the pipeline:

    long checksum(byte[] input) {
        long value = 0xcbf29ce484222325L;
        for (byte b : input) {
            value ^= (b & 0xff);
            value *= 0x100000001b3L;
        }
        return value;
    }

This is only a sample workload. When investigating a real application, profile actual operations such as payload transformation, validation, compression, or business computations.

## 5. Measuring a Baseline Before Optimizing

Record before making changes:
- Build/commit and JVM version.
- Container CPU quota, memory limit, and replica count.
- Current worker count and queue capacity.
- Offered/accepted/completed task rates.
- CPU usage and throttled time.
- Task wall duration and CPU time.
- Queue wait p50/p95/p99.
- Request latency p50/p95/p99.
- Error, timeout, and rejection rates.
- Allocation rate, GC pauses, and heap usage.
- Thread count and context switches if available.

Run warmup before capturing measurements because class loading, JIT compilation, and cache initialization make initial results differ from steady state.

Save raw results and configuration. Do not just note "90% CPU" or "20% faster"; include incoming load, outgoing throughput, and corresponding latency.

## 6. Using JFR to Observe CPU

Java Flight Recorder (JFR) can collect execution samples, thread scheduling, locks, allocations, and many runtime events. You can start a recording:

    jcmd <pid> JFR.start name=cpu-lab settings=profile duration=60s filename=cpu-lab.jfr

Once the recording finishes, open the file with Java Mission Control or a compatible tool to inspect:
- Hot methods by CPU samples.
- Call trees and stack traces.
- Which threads consume CPU.
- Lock contention and thread parks.
- Related allocation pressure/GC.
- Compilation and runtime events.

Event names and detail levels depend on the JDK/version. Profile settings have overhead; evaluate overhead and protect recording files as they may contain stack traces or sensitive information.

## 7. Using a Sampling Profiler and Flame Graphs

A sampling profiler periodically samples stack traces rather than instrumenting every method call. For CPU profiling, samples reflect threads running on CPU at the moment of sampling.

A flame graph is typically read as follows:
- The horizontal axis represents the total sample count of a stack path, not a timeline.
- Wide blocks indicate paths appearing in many samples.
- The vertical axis is the call stack.
- Self time is at the direct frame; inclusive time includes children.

Tools like async-profiler can generate CPU flame graphs. Choose the CPU event when hunting hot paths; choose wall/lock/allocation events when the question is waiting, contention, or allocation.

Do not optimize a method solely because it appears on a flame graph. Check self time, frequency, input size, and impact on request SLOs.

## 8. Thread CPU Time and JVM Tooling

`ThreadMXBean` can be used to read a thread's CPU time if supported by the JVM/OS and enabled:

    ThreadMXBean bean = ManagementFactory.getThreadMXBean();
    if (bean.isThreadCpuTimeSupported()
            && !bean.isThreadCpuTimeEnabled()) {
        bean.setThreadCpuTimeEnabled(true);
    }

    long cpuNanos = bean.getThreadCpuTime(threadId);

The value may be -1 if unsupported or unavailable. Read CPU time before and after a task to estimate CPU consumed, keeping in mind that thread pool workers are reused so measurement boundaries must be placed around each task.

Other tools:
- `jcmd <pid> Thread.print` to inspect thread stacks.
- JFR to inspect execution/lock/allocation events.
- async-profiler or a compatible profiler to produce CPU flame graphs.
- `top -H`, `pidstat -t`, or the equivalent OS tool to inspect per-thread CPU.
- Container metrics to inspect CPU quota and throttling.

## 9. Distinguishing CPU Hot Paths from Other Bottlenecks

| Symptom | Possible Cause | Next Evidence |
|---|---|---|
| High CPU, many runnable threads | CPU saturation | CPU profile, cgroup throttling |
| Low CPU, high wall latency | I/O or pool wait | Trace spans, thread dump |
| High CPU, throughput not increasing | Lock contention or oversubscription | Lock profile, context switches |
| CPU rising alongside allocation/GC | Allocation hot path | Allocation profile, GC logs |
| Single thread dominates CPU | Hot loop or shard skew | Per-thread CPU, flame graph |
| Many RUNNABLE threads but CPU quota throttled | Container CPU limit | cpu.stat, throttled periods |
| High task wall duration, low thread CPU | Task waiting on resource | DB/HTTP acquire, locks, queue wait |

Thread state RUNNABLE does not mean a thread is continuously running on a CPU; it may be ready to run while waiting for the scheduler. Combine profilers with OS/container metrics.

## 10. Determining Actual Container CPU Capacity

The number of host CPUs visible is not necessarily the number of CPUs the container is allowed to use. With Linux cgroup v2:
- `cpu.max` shows quota and period.
- `cpu.stat` contains usage and throttling counters.
- `cpuset.cpus.effective` shows the allowed CPU set if cpuset configuration applies.

For example:

    150000 100000

means a quota of 150,000 microseconds per 100,000-microsecond period, equivalent to roughly 1.5 CPUs over the long term. This is an average quota; the container can still run concurrently across multiple cores for part of a period and then get throttled.

Cgroup v1 has different files and semantics. The runtime, orchestrator, and JVM version can affect how CPU limits are detected.

## 11. availableProcessors and Container Awareness

`Runtime.getRuntime().availableProcessors()` returns the number of processors perceived by the JVM. On modern JDKs with container support, this value may reflect quota/cpuset rather than the entire host, though it must be verified on the exact vendor/version and runtime.

Do not assume this value equals the exact integer CPU quota in all environments. Record:
- availableProcessors.
- container cpu.max or CPU limit.
- effective cpuset.
- CPU throttling.
- JVM flags related to container support.
- Replica count and other workloads on the same node.

If the quota is 1.5 CPUs and availableProcessors returns 2, that is not necessarily wrong; it can represent the logical processor count chosen by the JVM for sizing. Benchmark pool sizes around this range.

## 12. Estimating Concurrency for CPU-Bound Tasks

For pure CPU-bound tasks, the number of concurrent workers should generally be close to the CPU capacity the process is permitted to use, adjusted for:
- CPU quota/cpuset.
- CPU needed for request handling, GC, JIT, and runtime.
- Other workloads in the same container.
- Target CPU utilization level.
- Task variance and latency SLO.
- Replica density on the node.

A starting formula to experiment with:

    cpuWorkers ≈ max(1, round(effectiveCpuCores × targetUtilization))

This is a starting point for benchmarking, not a formula guaranteed to be optimal. If the service performs request handling on the same CPUs, you may need to reserve capacity. If the quota is fractional or the workload has highly variable task costs, test a few neighboring values and choose based on throughput and tail latency.

Do not use the number of concurrent requests as the number of CPU workers. One request can spawn multiple child tasks; total concurrency must be bounded at the compute boundary.

## 13. Oversubscription and Context Switching

Oversubscription occurs when there are more runnable CPU-bound threads than actual CPU capacity. For example, 32 CPU-bound workers in a container with a 2-CPU quota.

Consequences can include:
- Increased context switches.
- Long runnable queues.
- Increased CPU throttling.
- Poor cache locality.
- Increased lock contention.
- Higher task wall time even though CPU time is unchanged.
- Worse p95/p99 latency.
- Flat or declining throughput.

Not every thread count larger than core count is wrong; I/O-bound tasks may need many threads waiting on I/O. However, CPU-bound workers should be bounded based on CPU capacity and empirical benchmarks.

## 14. Bounding Parallelism with ThreadPoolExecutor

A CPU executor should have:
- A finite worker count.
- A bounded queue.
- An explicit rejection policy.
- Active/queue/completed/rejected metrics.
- Task deadlines and cancellation.
- A shutdown lifecycle.

Example:

    int workers = configuredCpuWorkers;

    ThreadPoolExecutor cpuExecutor =
        new ThreadPoolExecutor(
            workers,
            workers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(200),
            new ThreadPoolExecutor.AbortPolicy()
        );

A fixed worker count limits CPU concurrency; a bounded queue limits waiting tasks and retained memory. AbortPolicy makes overload visible to callers so they can reject, retry within budget, or shed load per contract.

Do not use an unbounded queue. Do not use CallerRunsPolicy on an event loop or latency-sensitive request thread because CPU-bound tasks may run directly on the submitting thread.

## 15. Admission Control with a Semaphore

If multiple executors or code paths call the same CPU-intensive operation, bound concurrency at the operation boundary using a semaphore:

    if (!cpuPermits.tryAcquire()) {
        throw new RejectedExecutionException("CPU budget exhausted");
    }

    try {
        return cpuExecutor.submit(() -> {
            try {
                return compute(input);
            } finally {
                cpuPermits.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        cpuPermits.release();
        throw rejected;
    }

This example assumes a permit is acquired before submission and released when the task finishes or submission is rejected. If supporting task cancellation before a worker starts, the task wrapper must manage QUEUED/RUNNING/CANCELLED states via atomic transitions: if cancel wins while the task is still QUEUED, remove the task and release the permit; if the worker has already transitioned to RUNNING, only the worker's finally path releases the permit. Both paths must share the same state/guard to avoid double-releasing or leaking permits. Merely calling Future.cancel() and waiting for run() to release is insufficient if the task has been removed from the queue and will never run.

If the permit only bounds running computation, acquire the permit inside the worker; if the permit bounds total accepted work including queued tasks, acquire before submitting as shown. The two policies produce different budgets and must be documented clearly.

## 16. Bounded Queues and Task Deadlines

A bounded queue protects heap, but tasks can still wait too long. Attach deadlines/expiry to tasks:
- If the deadline expires before a worker starts, drop the task and return an expired result.
- Do not start CPU work that the caller is no longer waiting for when the task has no separate background contract.
- Check remaining budget before submitting and before starting.
- Measure queue wait and oldest task age.
- Bound retained bytes, not only task count.

If queue capacity is 200 but each task holds a 5 MiB payload, the queue can still hold around 1 GiB of payloads. Use small payload references, a byte budget, or input size limits if task cost/memory varies widely.

## 17. Breaking Down CPU Tasks and Cooperative Cancellation

A long compute task should be broken into chunks if possible:
- Check cancellation between chunks.
- Check the deadline before the next chunk.
- Return partial results per contract or cancel the whole operation.
- Do not hold locks across the entire long task.
- Release buffers/intermediate data after each chunk.

Example:

    for (int offset = 0; offset < input.length; offset += chunkSize) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException();
        }
        processChunk(input, offset, chunkSize);
    }

Do not interrupt in the middle of a partially updated invariant. Define safe checkpoint boundaries and clean up in `finally`.

## 18. ForkJoinPool and Parallel Streams

ForkJoinPool fits many problems that split into subtasks with work stealing. However:
- The common pool may be shared across multiple libraries and parallel streams.
- Blocking I/O in workers can reduce parallelism.
- A heavy CPU workload can affect other tasks sharing the pool.
- Parallel streams do not automatically provide application-wide admission control.

Use the common pool when workload and ownership fit. For critical CPU workloads, consider a dedicated pool with bounded parallelism and a clear queue/admission policy. Do not use ForkJoinPool to hide long blocking operations; isolate I/O-bound work to an appropriate executor.

Virtual threads do not increase CPU capacity either. They help manage many tasks with I/O wait time, but CPU-intensive work still requires concurrency limits.

## 19. Optimizing the Hot Path After Gathering Evidence

When a profiler points to a hot method:
1. Confirm the method belongs to the representative workload.
2. Inspect self CPU and the call tree.
3. Inspect input sizes, call counts, and allocations.
4. Check algorithm/complexity before micro-optimizations.
5. Eliminate unnecessary repeated work, copying, or parsing.
6. Optimize data structures and memory locality.
7. Reduce inner-loop allocations if confirmed by the profiler.
8. Check lock/atomic contention.
9. Benchmark the change with the same data and JVM config.
10. Run a load test to confirm gains at end-to-end SLOs.

Do not optimize based on intuition or a single flame graph glance. A change that speeds up one method while increasing allocations, lock contention, or memory retention can make the overall system slower.

## 20. Benchmarking Properly with JMH

JMH is suited for JVM microbenchmarks:
- Provides warmup iterations.
- Provides measurement iterations.
- Supports multiple forks to reduce JVM state bias.
- Uses inputs that avoid constant folding.
- Uses Blackhole or returns results to avoid dead-code elimination.
- Controls thread counts and benchmark modes.
- Avoids writing simple `System.nanoTime()` loops as the sole benchmark.

Small-method benchmarks help compare algorithms, but do not replace a service load test. JMH results do not automatically reflect queueing, networking, databases, CPU quotas, or full-application GC behavior.

## 21. Experimenting with Concurrency Limits

Run the same workload and inputs at different worker counts, for example:
- 1 worker.
- 2 workers.
- 4 workers.
- 8 workers.
- 16 workers.

You do not have to test every level by default; pick values around effective CPU capacity plus higher levels to observe oversubscription. Keep queue capacity, dataset, JVM flags, and generator rate consistent.

Record:
- Completed tasks/second.
- CPU utilization and throttled time.
- Task CPU time and wall duration.
- Queue wait p95/p99.
- Active workers, queue depth, and rejections.
- Context switches/runnable threads.
- Request latency and error rate.
- Allocations/GC if the workload creates objects.

Select the worker count where throughput plateaus or SLOs begin to degrade, leaving headroom for the runtime and other workloads. Do not choose a configuration merely because CPU utilization is highest.

## 22. Step-by-Step Lab

**Step 1 — Establish a baseline**

- Pick a realistic CPU-bound operation.
- Prepare a fixed dataset with varied input sizes.
- Run warmup.
- Measure throughput, CPU time, wall time, latency, and allocations.
- Save the JVM/container configuration.

**Step 2 — Profile**

- Capture JFR or a CPU profile in steady state.
- Generate a flame graph.
- Locate methods with high self CPU or call paths with high total CPU.
- Confirm the methods did not appear merely due to skewed synthetic workloads.

**Step 3 — Optimize the hot path**

- Try an algorithmic improvement or reduce work/allocations.
- Run JMH if changing a small method.
- Re-run the service workload with the same inputs.
- Compare CPU/task, throughput, and tail latency.

**Step 4 — Test concurrency**

- Test pool sizes around effective CPU capacity.
- Test one lower level and several higher levels.
- Monitor throttling, queue wait, and context switches.
- Identify the throughput plateau point.

**Step 5 — Apply bounds**

- Use a fixed CPU executor and bounded queue.
- Choose a rejection policy matching the contract.
- Add deadlines/cancellation.
- Bound accepted work with a semaphore if multiple producers share a CPU budget.

**Step 6 — Verify**

- Run a load test at target traffic.
- Run a stress test with a stop condition.
- Check request latency and errors/rejections.
- Confirm queues do not grow unboundedly.
- Confirm CPU throttling and memory stay within budget.
- Repeat after a restart to verify stability.

## 23. Essential Metrics and Dashboards

| Metric | Type | Question |
|---|---|---|
| process/container CPU usage | Gauge/rate | How much CPU is being used? |
| CPU quota/throttled periods | Counter/rate | Is cgroup throttling occurring? |
| per-thread CPU time | Counter/delta | Which threads consume CPU? |
| cpu_executor_active | Gauge | How many computations are running? |
| cpu_executor_queue_depth | Gauge | How many tasks are waiting? |
| cpu_executor_rejected_total | Counter | Are tasks being rejected? |
| task_cpu_seconds | Histogram/counter | How much CPU time does each task take? |
| task_wall_seconds | Histogram | How long until tasks complete? |
| queue_wait_seconds | Histogram | How long do tasks wait for a worker? |
| runnable_threads | Gauge | Are many threads competing for CPU? |
| context_switches | Counter/rate | Is scheduler switching increasing? |
| allocation_rate/GC pause | Rate/histogram | Is CPU impacted by allocation/GC? |
| request_latency/error_rate | Histogram/counter | Are user-visible SLOs holding? |

Metric labels must have bounded cardinality, such as executor name and workload class. Do not use request ID, task ID, or user ID as labels.

## 24. Acceptance Criteria and Alerting

An optimization/concurrency-bounding effort is only considered successful when predefined acceptance criteria are met:
- The hot path is confirmed by a profiler or representative benchmark.
- Business results remain unchanged.
- Target throughput is achieved.
- p95/p99 latency does not exceed SLOs.
- CPU throttling remains within guardrails.
- Queue depth/oldest age do not grow continuously.
- Rejections are intentional and producers handle them properly.
- Thread counts and context switching do not spike abnormally.
- Heap/native memory and allocation/GC stay within budget.
- Cancellation/shutdown do not leak permits or resources.

Alerts can be based on sustained CPU throttling, growing runnable queues, queue age exceeding deadlines, abnormal rejection rates, or p99 latency rising alongside CPU saturation. A single metric such as 90% CPU is insufficient to declare an incident if throughput and SLOs remain healthy.

## 25. Common Mistakes

1. Using wall time instead of CPU time to identify hot paths.
2. Optimizing methods not on the critical workload.
3. Looking only at total CPU without inspecting self CPU.
4. Profiling during warmup or under an unrepresentative workload.
5. Using handwritten microbenchmarks susceptible to dead-code elimination.
6. Assuming availableProcessors always equals actual quota.
7. Setting worker count equal to request threads or virtual users.
8. Adding threads when the CPU is already saturated.
9. Using an unbounded queue for CPU tasks.
10. Using CallerRunsPolicy on an event loop.
11. Letting multiple executors consume a shared CPU budget without admission control.
12. Using parallel streams/the common pool for heavy workloads without accounting for shared usage.
13. Assuming virtual threads increase CPU parallelism capacity.
14. Holding large payloads in queues while bounding only task count.
15. Cancelling tasks without releasing semaphore permits.
16. Measuring CPU utilization while ignoring CPU throttling.
17. Picking worker counts based on highest CPU usage instead of throughput/SLO.
18. Benchmarking methods only without running end-to-end load tests.

## 26. Operational Checklist

Before shipping a CPU-bound executor to production, verify:
- Representative workloads and inputs are defined.
- CPU hot paths are profiled in steady state.
- CPU time is separated from wall time and queue wait.
- JFR/profiler overhead is evaluated.
- CPU quota, cpuset, and availableProcessors are reconciled.
- Worker count is benchmarked around effective CPU capacity.
- The executor has a finite worker count and bounded queue.
- The rejection policy has an explicit contract.
- Event loops do not execute heavy CPU tasks under overload.
- Queue age, task duration, CPU throttling, and rejections are measured.
- Deadlines/cancellation include cleanup and exactly-once permit release.
- Virtual threads are not used as a substitute for CPU concurrency limits.
- Load tests verify throughput, p95/p99, and resource budgets.
- Headroom is reserved for GC/JIT, request handling, and other workloads.

Measuring CPU hot paths must start with a representative workload and a profiler, not by adding threads. Once CPU-consuming code has been identified, optimize algorithms and re-benchmark; then bound CPU-bound concurrency around the container's actual capacity with a finite executor, bounded queue, and clear admission policy. A good result must simultaneously keep throughput, tail latency, CPU throttling, and resource budgets within established limits.
