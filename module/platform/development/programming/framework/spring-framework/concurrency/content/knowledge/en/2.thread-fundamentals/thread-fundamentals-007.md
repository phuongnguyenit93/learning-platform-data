# Blocking on Resources vs. CPU Consumption

A request taking 800 ms does not necessarily consume 800 ms of CPU time. It might compute for only 20 ms and spend most of its time waiting on a database query or an HTTP response. Treating the entire 800 ms as CPU work leads to choosing the wrong thread count and usually fixing the wrong bottleneck.

In the **Thread Foundations** chapter of **Spring Concurrency (`SPRING_CONCURRENCY`)**, this distinction underpins `TaskExecutor`, `@Async`, `CompletableFuture`, scheduling, and virtual threads. Before choosing a concurrency mechanism, you must know whether a task needs CPU, what it is waiting on, and which resource bounds how many units of work can progress at the same time.

After this lesson, you will be able to:

- Distinguish elapsed time, CPU time, and waiting time.
- Identify compute-bound, wait-bound, and mixed workloads.
- Explain why adding threads helps one system yet slows another down.
- Choose appropriate observation points and concurrency limits for a Spring processing flow.

## 1. Three Metrics That Must Not Be Equated

### 1.1. Elapsed Time

**Elapsed time**, often called wall-clock time, is the duration from when an operation starts until it finishes. For measuring intervals in Java, `System.nanoTime()` is more suitable than subtracting calendar clock readings because it is designed for elapsed durations.

Users perceive this time. It can include:

- Waiting to be accepted and waiting in an executor queue.
- Waiting for the OS to schedule CPU time for the thread.
- Executing Java or native code.
- Waiting on locks, connections, network data, or storage devices.
- Pauses affecting execution, such as JVM pauses.

Measurement boundaries determine what gets counted. If timing starts inside a `Runnable`, time the task spent queued beforehand will not show up in the measurement.

### 1.2. CPU Time

**CPU time** is the amount of time a processor actually spends executing work attributed to a thread or process. When a thread blocks waiting for network data, that waiting duration is not counted as if the thread were continuously executing instructions on the CPU.

Examples of work that typically consumes CPU:

- Arithmetic calculations, algorithmic processing, and in-memory searches.
- Data compression, hashing, or image processing.
- Parsing, transforming, and serializing large payloads.

A single request can span multiple threads. Therefore, CPU time of the request-receiving thread alone does not represent the request's full CPU cost if it delegates work to another executor.

### 1.3. Waiting Time

Waiting time occurs when work cannot proceed even though there are no useful instructions to execute at that moment. The cause may sit inside or outside the process:

| What Is Being Awaited? | Example | Resource or Condition to Inspect |
|---|---|---|
| External data | JDBC reading query results, HTTP client awaiting a response | Database, network, target service, timeouts |
| Resource slot | Waiting to borrow a connection from a pool | Pool limit, connection hold duration |
| Access to shared state | Waiting on a `synchronized` monitor or a lock | Critical section, lock ordering, contention level |
| Future point in time | `Thread.sleep`, scheduled task not yet due | Schedule design, deadlines, wakeup mechanism |
| Result of other work | `Future.get()`, `CompletableFuture.join()` | Task dependencies, executing executor |
| CPU to run | Runnable thread not yet chosen by OS scheduler | CPU contention, number of runnable threads |

A thread can wait while using virtually no CPU. However, **waiting is not free**: it can still hold memory, connections, transactions, locks, or a slot in the application's concurrency limit.

## 2. Same Latency, Two Different Resource Demands

Consider two tasks both having ~500 ms elapsed time when run alone:

```text
Task A: [================ CPU 500 ms ================]
Task B: [CPU 10 ms][-------- HTTP wait 480 ms --------][CPU 10 ms]
```

If the machine has only one effective CPU and there are two Task A instances, they cannot both receive 500 ms of compute capacity within the same 500 ms window. Two threads only interleave execution; they still share the same CPU capacity.

With two Task B instances, one task's HTTP wait window can overlap with the other's. The CPU can process another task while one thread waits. Allowing multiple Task B instances to coexist can raise throughput if the HTTP server and related resources still have capacity.

Common classification:

| Workload Type | Key Characteristic | When Adding Threads |
|---|---|---|
| CPU-bound | Time is spent primarily computing | Quickly hits CPU limit; extra threads may just increase contention |
| Wait-bound, often I/O-bound when waiting on I/O | Most time is spent waiting for data or services | Can overlap wait times until another limit is reached |
| Mixed | Interleaves computation, I/O, and shared-state access | Must measure each stage and inspect downstream resources |

This describes workload behavior under specific conditions, not a permanent label on a method. A file read may shift from device-wait to mostly in-memory processing once cache warms up. An HTTP client can also consume significant CPU decrypting, decompressing, and parsing responses.

## 3. A Spring Request Often Passes Through Multiple Stages

Suppose a report-generation API performs these steps:

```text
Receive request
    -> wait in executor
    -> validate input: CPU
    -> wait to acquire connection
    -> run query and wait for results
    -> build report: CPU
    -> call storage service and wait for response
    -> return result
```

Do not conclude "this API needs a huge pool" merely because it makes an HTTP call. You must know:

1. How much time is spent in each stage?
2. Which thread executes each stage?
3. While waiting, what resources does the task still hold?
4. How many tasks can concurrently access those resources?
5. When capacity is exhausted, is work rejected or where does it pile up?

For example, a task holding a transaction and database connection while waiting on a storage service can exhaust the connection pool even while CPU is idle. Adding executor threads causes more tasks to wait on connections; it does not directly speed up queries or the storage service.

With Spring singleton beans, methods on the same bean can also be invoked concurrently by multiple threads. If every request must pass through a long `synchronized` block, shared state becomes a serialization point. Expanding the executor will not parallelize that critical section; you must examine lock scope and state organization.

## 4. Observing the Difference with a Small Java Program

The example below compares elapsed time with CPU time of **the thread running the measurement**. It uses `Thread.sleep` to simulate a pause; `sleep` is no substitute for real HTTP or JDBC tests.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.function.LongSupplier;

public class CpuVsWaitDemo {
    private static final ThreadMXBean THREADS =
            ManagementFactory.getThreadMXBean();

    public static void main(String[] args) {
        if (!THREADS.isCurrentThreadCpuTimeSupported()) {
            System.out.println("This JVM does not support current-thread CPU time");
            return;
        }
        if (!THREADS.isThreadCpuTimeEnabled()) {
            THREADS.setThreadCpuTimeEnabled(true);
        }

        measure("count-primes", () -> countPrimes(400_000));
        measure("pause", CpuVsWaitDemo::pause);
    }

    private static void measure(String name, LongSupplier work) {
        long cpuStart = THREADS.getCurrentThreadCpuTime();
        long elapsedStart = System.nanoTime();

        long result = work.getAsLong();

        long elapsedNanos = System.nanoTime() - elapsedStart;
        long cpuNanos = THREADS.getCurrentThreadCpuTime() - cpuStart;
        System.out.printf(
                "%s: elapsed=%.2f ms, cpu=%.2f ms, result=%d%n",
                name,
                elapsedNanos / 1_000_000.0,
                cpuNanos / 1_000_000.0,
                result);
    }

    private static long countPrimes(int limit) {
        long count = 0;
        for (int n = 2; n <= limit; n++) {
            boolean prime = true;
            for (int divisor = 2; divisor <= n / divisor; divisor++) {
                if (n % divisor == 0) {
                    prime = false;
                    break;
                }
            }
            if (prime) {
                count++;
            }
        }
        return count;
    }

    private static long pause() {
        try {
            Thread.sleep(300);
            return 0;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Measurement was interrupted", ex);
        }
    }
}
```

Run on a JDK supporting platform-thread CPU time APIs:

```shell
javac CpuVsWaitDemo.java
java CpuVsWaitDemo
```

What matters is the **shape of the output**, not fixed numbers:

- The prime-counting task uses substantial CPU; elapsed time is also affected by CPU contention and runtime conditions.
- The pause task has elapsed time at least roughly equal to the sleep request, typically far larger than CPU time. Exact wakeup timing depends on the scheduler.
- A thread's CPU time and elapsed time are sampled at slightly different instants, so do not draw conclusions from tiny differences.

This is a conceptual demonstration, not a reliable benchmark for sizing pools. JIT, warm-up, machine load, and measurement overhead all affect numbers. With virtual threads, do not assume this per-thread CPU-time API provides an equivalent measurement; choose appropriate tools and verify what your JVM supports.

## 5. Why Adding Threads Sometimes Helps and Sometimes Hurts

### 5.1. For CPU-Heavy Work

If effective CPU cores are already busy performing useful computation, adding threads creates no extra compute capacity. Threads compete for CPU time and can increase:

- Context switching between threads.
- Memory, cache, and memory-bandwidth contention.
- Lock or shared-data-structure contention.
- Latency of other requests sharing the CPU.

A worker count close to available CPU capacity is a reasonable starting point for testing relatively independent CPU work. This is not a rigid rule. Container CPU quotas, GC, other JVM threads, and external process load all affect the choice.

Having many cores does not guarantee a single task speeds up proportionally. The task must be divisible into parallelizable parts with sufficiently small coordination cost.

### 5.2. For I/O-Waiting Work

When one worker waits on HTTP, another worker can execute the CPU portion of a different task. Hence, concurrent tasks in flight can exceed core counts before CPU saturates.

Every system still has additional capacity ceilings:

- Connections to databases or HTTP servers.
- Concurrency limits, quotas, or rate limits on target services.
- File descriptors, memory, and socket limits.
- Throughput capacity of the database, disk, or network.
- Acceptable task deadlines and queue capacities.

If a database only serves reliably at current concurrency, raising threads from 20 to 200 can cause queries to contend and slow down. Longer waits then create more queued work, which in turn puts even heavier pressure on the system.

### 5.3. Waiting on Locks Differs from Waiting on the Network

One task waiting on HTTP can progress independently of another if the target service has capacity. By contrast, 100 threads waiting on the same lock must still pass through that critical section one at a time.

Also distinguish **yielding waits** from **busy waiting**. A loop continuously polling a condition can burn CPU even though functionally it is merely "waiting":

```java
// State must be safely published between threads.
// Even assuming ready is volatile, this loop can still burn CPU.
while (!ready) {
    // No useful work.
}
```

`volatile` relates to state visibility, not turning this loop into a CPU-efficient wait. In normal applications, use proper coordination mechanisms such as blocking queues, latches, or futures instead of writing unbounded polling loops. Coordination design must ensure both correctness and how threads wait.

## 6. Use Measurements to Estimate, Not Formulas in Place of Verification

A common starting model for workloads with both CPU and wait portions is:

```text
N ≈ P × U × (1 + W / C)
```

Where:

- `N`: estimated concurrent workers.
- `P`: effective CPUs allocated to the workload.
- `U`: target CPU utilization, expressed as a ratio from 0 to 1.
- `C`: average CPU time of one task.
- `W`: average wait time of one task in the model.

Suppose `P = 4`, `U = 0.75`, and each task uses `C = 10 ms` CPU and `W = 90 ms` I/O wait:

```text
N ≈ 4 × 0.75 × (1 + 90 / 10) = 30
```

The number 30 only indicates the concurrency level that might overlap waits under the chosen assumptions. It **does not confirm** that the database, HTTP server, or memory can sustain 30 concurrent tasks.

Assumptions easily break down when:

- Increasing concurrency increases I/O latency, so `W` does not stay constant.
- Waiting comes primarily from lock contention or an already saturated resource.
- Multiple workloads share the same CPUs and connection pools.
- `C` or `W` varies widely across request types.
- Queue wait time caused by overload is folded into `W`, and thread counts are raised based on that queueing delay.

That last mistake creates a harmful feedback loop: the system is slow because resources are full, yet that slowness is used as justification to admit even more work.

### Relationship Between Throughput and In-System Work

In a stable system, within the same measurement boundary, Little's Law states:

```text
Average items in system
    = Average throughput × Average residence time
```

If a stage stably processes 100 tasks/second and each task spends an average of 0.2 seconds inside that stage, roughly 20 tasks are present there on average.

This is the number of tasks inside the measured boundary, including waiting tasks. It does not automatically mean 20 threads actively using CPU, 20 connections, or that an executor must have exactly 20 workers. If queues grow unboundedly because arrival rate exceeds service capacity, steady-state assumptions cannot be used to derive a safe configuration.

## 7. Applying This When Configuring TaskExecutor in Spring

`@Async` dispatches execution through a configured executor. It does not turn JDBC or a blocking HTTP client into non-blocking I/O, and it does not eliminate the delegated task's CPU demand.

An illustrative configuration separating two workload groups:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class WorkExecutors {
    @Bean("cpuExecutor")
    public ThreadPoolTaskExecutor cpuExecutor() {
        return executor("cpu-", 4, 4, 16);
    }

    @Bean("remoteIoExecutor")
    public ThreadPoolTaskExecutor remoteIoExecutor() {
        return executor("remote-", 12, 24, 48);
    }

    private ThreadPoolTaskExecutor executor(
            String prefix, int core, int max, int queueCapacity) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix(prefix);
        executor.setCorePoolSize(core);
        executor.setMaxPoolSize(max);
        executor.setQueueCapacity(queueCapacity);
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

These numbers are configuration examples, not capacity recommendations. Spring manages the lifecycle of these executor beans. When using `@Async("remoteIoExecutor")`, calls must pass through the Spring proxy to be handled asynchronously under the standard proxy mechanism; directly calling another method on the same instance bypasses that executor dispatch.

Three points to understand in this configuration:

1. **The pool has a bounded queue.** Under the underlying `ThreadPoolExecutor` mechanics, once core workers exist, new tasks are offered to the queue before the pool grows toward max. Thus `maxPoolSize = 24` does not mean the executor immediately spawns 24 workers.
2. **When full, admitting more work can fail.** With `AbortPolicy`, submission fails with an exception; `ThreadPoolTaskExecutor` surfaces Spring's rejection exception. Calling code must handle this failure path, such as returning busy status or using a durable queue suited to business needs. Catching exceptions only inside the `@Async` method body will not handle tasks that were never accepted to run.
3. **Separating executors sets independent limits.** It can prevent waiting HTTP tasks from exhausting workers needed by CPU tasks. However, both executors still share CPU, memory, and potentially the database; separate pools do not create complete isolation.

If choosing `CallerRunsPolicy` for backpressure, a task may run on the calling thread under overload as permitted by the policy. When the caller is a request thread, request latency increases and execution characteristics shift. Choose a policy because you understand that impact, not merely to suppress exceptions.

Similar issues arise with scheduled tasks: a long blocking task can occupy the scheduler thread and delay other jobs. When offloading long work to another executor, you must still bound overlapping runs and task accumulation.

## 8. What Do CompletableFuture and Virtual Threads Change?

### 8.1. CompletableFuture Describes Coordination, Not Elimination of Work

`CompletableFuture` expresses dependencies and combines results. Tasks still require an execution venue:

- `supplyAsync` requires an executor; if omitted, it uses the API's default mechanism.
- Calling `join()` or `get()` before completion blocks the calling thread.
- Sharing one bounded pool for both waiting parent tasks and the child tasks they await can exhaust workers or even stall progress completely if every worker is held by waiting parents.

Thus, a future chain that looks asynchronous can still contain blocking I/O and critical wait points. Inspect both the dependency graph and the executor running each stage.

### 8.2. Virtual Threads Reduce Thread Cost for Appropriate Waits

Virtual threads fit sequential-style code for many concurrent tasks spending most of their time in runtime-supported I/O waits. During supported waits, the runtime can release the carrier thread to run other work.

However, virtual threads do not:

- Add CPU cores for compute algorithms.
- Increase database connection pool capacity or downstream quotas.
- Parallelize critical sections guarded by the same lock.
- Guarantee identical cost for blocking operations across every library.

Exact blocking behavior and observability depend on the JDK version and libraries in use. Never finalize a design based solely on how many virtual threads an application can spawn. When the scarce resource is a connection or remote API, place concurrency limits around that resource or operation, such as via a semaphore or an in-flight call limiter.

## 9. Reading Operational Signals Accurately

A thread snapshot is only evidence from one instant. In particular, `RUNNABLE` in Java does not guarantee a thread is actively using CPU at that instant; a thread waiting on an OS resource can appear in that state. `WAITING` and `TIMED_WAITING` likewise do not prove a system is healthy.

Combine multiple signals:

| Signal | Hypothesis to Check | Next Observation |
|---|---|---|
| High CPU, growing queue | Compute capacity saturated or a busy loop exists | CPU profile, active methods, CPU quota |
| Low CPU, high latency | Waiting on I/O, connections, locks, or external limits | Pool wait times, HTTP/JDBC traces, multiple thread dumps over time |
| Many busy workers, flat throughput | Workers may be blocked on the same bottleneck | Held resources, lock contention, downstream services |
| Long queue yet workers below max | Queue-before-scaling policy may be active | Core, max, queue capacity, and task age in queue |
| Full connection pool | Connections held too long or demand exceeds capacity | Acquire time, hold time, transactions, slow queries |
| Adding threads worsens p99 | Resource contention or queueing increased | Compare concurrency, timeouts, errors, and throughput at equal load |

An executor's "active workers" count typically means workers executing a task within the executor's lifecycle. It does not mean those workers are consuming CPU throughout that entire window.

Also avoid labeling all `elapsed - CPU` as "I/O time." That difference can include lock waits, OS scheduling delays, pauses, and other stalls. Use traces or profilers to attribute specific causes.

## 10. A Practical Decision Workflow

When a Spring endpoint is slow, follow this order:

1. **Define measurement boundaries.** Separate user-perceived wait time, queue wait time, and stage execution durations.
2. **Measure CPU alongside downstream resources.** Record CPU, throughput, latency, errors, queue depth, active workers, and connection wait times under the same load window.
3. **Locate what limits progress.** Distinguish CPU saturation, slow I/O, lock contention, connection exhaustion, or interdependent tasks.
4. **Place limits at the resource needing protection.** Size pools, queues, or concurrent call limits based on real capacity and latency targets.
5. **Load test with increasing concurrency.** Watch for the point where throughput plateaus while latency or errors climb rapidly.
6. **Design overload paths and timeouts.** Work that has lost its value must have a way to terminate or be dropped per system contract. A timeout on a future does not guarantee underlying I/O stopped; clients and resources need their own timeouts.

When moving work to another thread, also account for context such as log correlation, security, and transactions. A new thread does not inherit every context from the caller automatically. This requirement is independent of whether the task uses CPU or waits on I/O, yet it surfaces immediately once optimizing with executors or `@Async`.

## 11. Self-Check Scenarios

### Scenario A: CPU Near Saturation During Report Generation

A pool has 8 workers on a machine with 4 effective CPUs, and most CPU profile time sits in report assembly and compression code. Raising the pool to 40 leaves throughput nearly flat while p99 latency worsens.

**Interpretation:** work shows signs of being CPU-bound. Inspect algorithms, useful parallelism, and admitted workload. Adding workers alone does not create compute capacity.

### Scenario B: Low CPU Yet Slow Requests

80 workers are executing tasks, the 10-connection pool is 100% utilized, and many tasks wait to acquire a connection.

**Interpretation:** 80 workers do not equal 80 queries progressing. Inspect connection hold times, queries, transactions, and database capacity. Adding threads may simply lengthen the acquire queue.

### Scenario C: Virtual Threads Enabled Yet Downstream API Returns Overload Errors

The application spawns more tasks with lower thread memory overhead, but the target service tolerates far fewer concurrent calls.

**Interpretation:** one application-side cost was reduced, yet the downstream resource remains unprotected. Bound concurrent calls and choose appropriate timeouts and rejection policies.

### Scenario D: A Task "Just Waiting" Spikes CPU

A method loops continuously polling another task's completion status without any blocking mechanism.

**Interpretation:** functionally it is waiting, yet at execution time it runs instructions and burns CPU. Replace the coordination mechanism instead of misclassifying it as I/O-bound simply because it has not produced a result yet.

## 12. Key Takeaways

- Elapsed time reflects how long work lives within the measurement boundary; CPU time reflects actual CPU execution attributed to the measured target.
- A waiting task may consume little CPU while still holding critical resources.
- Adding threads can overlap wait times when resources still have headroom; it never creates extra CPU or speeds up saturated dependencies.
- `@Async`, futures, schedulers, and virtual threads change how execution is organized. They still require concurrency bounds, queue limits, timeouts, and overload paths.
- Base configuration on end-to-end flow and downstream measurements, not solely on thread counts or a single CPU snapshot.
