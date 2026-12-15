# Limitations of virtual threads for CPU-bound tasks

Virtual threads help Java applications handle many concurrent tasks when those tasks frequently wait on I/O. They do not make an individual computation run faster and do not create extra CPU processing capacity. For CPU-bound tasks, runtime is spent mainly executing computational instructions; the machine's CPU core count and parallel processing capability remain the primary limit.

In Java 21, Virtual Threads became a finalized feature under JEP 444. Oracle recommends using them for tasks that spend most of their time blocked, typically waiting on I/O, and not treating them as a choice for long-running CPU-intensive calculations. This lesson explains why, the limitations of creating many virtual threads for compute work, and how to combine virtual threads with dedicated CPU executors.

## 1. Distinguishing CPU-bound and I/O-bound tasks

The two task types have different waiting characteristics:

| Task type | Most time spent | Examples |
|---|---|---|
| CPU-bound | CPU actively executing computations | Data encryption, image compression, numerical computation, large data analysis, graph processing |
| I/O-bound | Waiting for external resources or I/O operations to finish | HTTP calls, database queries, socket reads, waiting for messages or files |

A web request can contain both parts: fetching data from another service is I/O-bound; decrypting, scoring, or generating a report on the received data is CPU-bound. You do not have to use the same executor type for the entire request lifecycle.

Example of a task counting prime numbers up to a limit that primarily uses the CPU:

```java
static long countPrimes(int limit) {
    long count = 0;

    for (int number = 2; number <= limit; number++) {
        boolean prime = true;

        for (int divisor = 2; divisor <= number / divisor; divisor++) {
            if (number % divisor == 0) {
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
```

In the loop above, the program continuously performs division, multiplication, and conditional checks. Without significant I/O or blocking operations, the virtual thread has no opportunity to yield its carrier so the carrier can run another task while waiting.

## 2. Virtual threads do not speed up computations

A virtual thread is a lightweight `Thread` object scheduled by the Java runtime. When running, it is mounted onto a platform thread called a *carrier thread*. The CPU executes Java code on that carrier; the virtual thread does not own a dedicated CPU core.

When a virtual thread performs a blocking operation supported by the runtime, it can unmount from its carrier. The carrier can then run another virtual thread while the original task waits on I/O. This is why many I/O tasks can coexist without needing a separate platform thread for each task.

For long-running CPU-bound calculations, the virtual thread keeps running on the carrier and consuming CPU. It does not automatically unmount simply because it has consumed a slice of CPU time. Therefore:

- A single computational task does not run faster just because it was created with `Thread.ofVirtual()`.
- Multiple virtual threads computing simultaneously still share the available CPU cores.
- Creating more virtual threads than CPU cores does not increase total computational capacity proportionally.
- When all carriers are running CPU-bound tasks, other virtual threads may have to wait to be run.

In JDK 21, the virtual thread scheduler does not perform time-slicing to forcibly preempt a virtual thread just because it has used CPU for a long time. A virtual thread typically leaves its carrier when it finishes or hits an unmount-capable blocking point. Thus, a long compute task can occupy a carrier for a long time and increase latency for other tasks waiting on the scheduler.

By default, the virtual thread scheduler's target parallelism is based on the number of processors the JVM sees via `Runtime.getRuntime().availableProcessors()`. This is the target number of platform threads used to run virtual threads, not a number of newly created CPUs. Increasing target parallelism does not add physical cores and generally does not help a CPU-bound workload achieve higher throughput.

## 3. Why is creating very many virtual threads for CPU-bound work ineffective?

You can create a virtual thread for every compute task:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (int i = 0; i < 100_000; i++) {
        int input = i;
        executor.submit(() -> countPrimes(input + 100_000));
    }
}
```

This code can create and manage very many virtual threads, but this executor is not a bounded CPU pool. `newVirtualThreadPerTaskExecutor()` creates a new virtual thread for each task, and the number of threads that can be created is unbounded by the executor.

When tasks are primarily computational:

1. Virtual threads must be placed by the scheduler onto a finite number of carriers.
2. A virtual thread running a long computation continues occupying its carrier.
3. The remaining tasks must wait until a carrier becomes available.
4. Creating more virtual threads increases the number of tasks and resources to manage, without increasing the number of CPU computations that can complete concurrently beyond hardware capacity.

This can increase memory usage, scheduler wait times, and total batch completion latency. Virtual threads are lighter than platform threads, but they are not free and are not a load-limiting mechanism.

`newVirtualThreadPerTaskExecutor()` is suitable when each task frequently waits on I/O. If used to accept an unbounded amount of external CPU work, the application still risks accumulating too much queued work and causing overload.

## 4. Using an executor with an appropriate worker count for CPU-bound work

For a set of independent compute tasks, a common choice is a fixed thread pool of platform threads. You can use the processor count seen by the JVM as a starting point, then measure and tune for the actual workload:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class CpuBoundTasks {
    static long countPrimes(int limit) {
        long count = 0;

        for (int number = 2; number <= limit; number++) {
            boolean prime = true;

            for (int divisor = 2; divisor <= number / divisor; divisor++) {
                if (number % divisor == 0) {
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

    public static void main(String[] args) throws Exception {
        int workers = Runtime.getRuntime().availableProcessors();
        List<Integer> inputs = List.of(500_000, 600_000, 700_000, 800_000);

        try (ExecutorService cpuExecutor =
                     Executors.newFixedThreadPool(workers)) {
            List<Future<Long>> results = new ArrayList<>();

            for (int limit : inputs) {
                results.add(cpuExecutor.submit(() -> countPrimes(limit)));
            }

            for (Future<Long> result : results) {
                System.out.println(result.get());
            }
        }
    }
}
```

Here, the number of tasks executing concurrently is bounded by the executor's worker count. The remaining tasks wait in a queue. `availableProcessors()` is a reasonable starting point, not an optimal number for every application: performance also depends on per-task duration, memory bandwidth, CPU usage of the rest of the application, and container CPU limits.

Note that `Executors.newFixedThreadPool()` uses an unbounded shared queue. It bounds the number of running workers, not the number of waiting tasks. For systems receiving work continuously or from uncontrolled sources, add backpressure, cap waiting tasks, or use `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy.

For divide-and-conquer algorithms or CPU tasks that can split into subtasks, `ForkJoinPool` or `Executors.newWorkStealingPool()` are also suitable choices. Work-stealing helps idle workers pick up tasks from other queues; it still does not create CPU capacity beyond the hardware.

## 5. Combining virtual threads for I/O and a CPU executor for computation

In real applications, a request may need to load data first and then run computational processing. You can use virtual threads for the I/O phase and hand off the CPU phase to a dedicated executor:

```java
int cpuWorkers = Runtime.getRuntime().availableProcessors();

try (ExecutorService ioExecutor =
             Executors.newVirtualThreadPerTaskExecutor();
     ExecutorService cpuExecutor =
             Executors.newFixedThreadPool(cpuWorkers)) {

    List<CompletableFuture<Analysis>> tasks = requests.stream()
            .map(request -> CompletableFuture
                    .supplyAsync(() -> fetchFromRemote(request), ioExecutor)
                    .thenApplyAsync(this::analyze, cpuExecutor))
            .toList();

    CompletableFuture.allOf(tasks.toArray(CompletableFuture[]::new)).join();

    List<Analysis> results = tasks.stream()
            .map(CompletableFuture::join)
            .toList();
}
```

In this example:

- `fetchFromRemote` runs on a virtual thread and can block while waiting for network I/O.
- `thenApplyAsync` hands off the `analyze` portion to the CPU executor with a finite number of workers.
- `CompletableFuture.allOf(...).join()` waits for all pipelines to finish before collecting results.

This separates the two resource types according to workload characteristics. If `requests` can contain a very large number of items, do not create all futures at once without a limit. Process in batches or use a backpressure mechanism to limit active requests and queued CPU tasks.

If the I/O phase accesses a database or external service with connection limits, limit concurrency right at that resource. Virtual threads do not automatically limit connections, requests, or transactions. Connection pools usually already enforce a limit; if not, a `Semaphore` can set the maximum concurrent operations. Do not add a redundant semaphore if the connection pool already enforces that limit.

## 6. Do not use virtual threads as a thread pool to bound CPU

Virtual threads are designed around one thread per task. There is no need to create a fixed virtual thread pool to reuse them. If you need to limit the number of concurrent CPU tasks, use an executor with a finite number of workers or an appropriate admission control mechanism.

| Goal | Approach |
|---|---|
| Run many HTTP/JDBC waiting requests | `Executors.newVirtualThreadPerTaskExecutor()` |
| Limit concurrent CPU computations | Fixed platform-thread executor or suitable `ForkJoinPool` |
| Limit requests accessing an external service | Connection pool or `Semaphore` |
| Limit queued work in the system | Bounded queue, batching, or backpressure |
| Mixed I/O then computation | Virtual threads for I/O, separate CPU executor for compute |

Do not increase virtual thread counts expecting CPU speedups. Likewise, do not increase scheduler target parallelism as a substitute for choosing algorithms, limiting concurrency, and tuning worker counts. Scheduler parameters are implementation-dependent runtime settings, not a mechanism for creating additional compute resources.

## 7. How to evaluate CPU-bound performance

When deciding worker counts or comparing executors, measure on representative workloads rather than reasoning solely from thread counts.

### Metrics to observe

- Throughput: number of tasks completed per unit of time.
- Latency: time for a task to finish, especially p95/p99 percentiles under high request volume.
- CPU utilization: CPU usage of the process and machine.
- Queue depth: number of tasks waiting to be processed.
- Memory/GC: memory allocated to tasks, objects, and garbage collection overhead.

If CPU is already near saturation while queues keep growing, creating more virtual threads generally only increases queued work. In that case, reduce the admission rate, bound queues, optimize algorithms, or distribute workload across more machines/compute capacity.

### Designing meaningful measurements

1. Use the same input set and the same algorithm for each option.
2. Separate JVM startup and warm-up time from steady-state measurements.
3. Compare worker counts around the number of processors allocated by the deployment environment.
4. Measure both throughput and latency; higher throughput can come with worse tail latency.
5. Run benchmarks multiple times in a low-noise environment; for microbenchmarks, use JMH rather than measuring a single `System.nanoTime()` loop.
6. Measure on the actual deployment environment, because the processor count seen by the JVM can differ from a development machine, especially in containers.

There is no fixed virtual-thread-to-platform-thread ratio that makes CPU-bound work faster for every application. Optimizing worker count must be based on algorithm characteristics, hardware, and realistic load.

## 8. Common misconceptions

| Misconception | Reality |
|---|---|
| Virtual threads are lightweight so they run computations faster | They do not speed up CPU instructions; the main benefit is reducing cost when many tasks wait on blocking I/O |
| Creating 100,000 virtual threads means running 100,000 computations in parallel | Concurrent computations remain limited by CPU and scheduler |
| `newVirtualThreadPerTaskExecutor()` automatically limits task count | The executor creates a virtual thread per task and places no limit on thread count |
| Increasing scheduler parallelism creates more CPU cores | It only changes the target number of carrier platform threads used by the scheduler |
| Fixed thread pools solve both worker and backlog limits | `newFixedThreadPool` has a fixed worker count but uses an unbounded queue |
| Virtual threads are only useful for I/O and cannot contain compute sections | A virtual thread can run CPU sections; the issue is there is no throughput advantage for CPU-bound work and it can occupy a carrier for long durations |

## 9. Adoption guidelines

1. Classify each work stage by CPU time and wait time.
2. Use virtual threads for tasks with heavy blocking I/O and high concurrency requirements.
3. Use an executor with a bounded worker count for CPU-bound work; start near available processors and benchmark.
4. For mixed workloads, separate I/O and CPU stages with two appropriate executors.
5. Bound backlogs and downstream resources using bounded queues, batching, connection pools, or semaphores.
6. Evaluate throughput, tail latency, CPU, and memory in the actual deployment environment.

## Official references

- [Oracle Java SE 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [OpenJDK JDK-8295817 — Virtual Threads](https://bugs.openjdk.org/browse/JDK-8295817)
