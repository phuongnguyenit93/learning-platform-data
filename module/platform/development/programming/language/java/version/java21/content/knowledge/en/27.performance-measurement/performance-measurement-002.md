# Classifying CPU-Bound, I/O-Bound, and Mixed Workloads

When measuring the performance of a Java application, you need to identify which resource limits processing capacity. A **CPU-bound** workload is limited primarily by CPU compute capacity; an **I/O-bound** workload spends most of its time waiting on the network, database, filesystem, or other services; a **mixed** workload has both significant computation phases and significant I/O wait phases.

Proper classification helps you choose the right optimization strategy and concurrency model. Increasing the thread count usually does not make a CPU-bound workload run faster once the CPU is saturated; conversely, for I/O-bound workloads, many tasks can coexist while waiting. Virtual threads in Java 21 are particularly useful for the blocking thread-per-task model, but they do not make the CPU faster or remove the limits of dependent services.

## 1. What Is CPU-Bound?

A CPU-bound workload consumes most of its time executing compute instructions. The CPU is the resource limiting throughput; when CPU cores are near full utilization, adding concurrent tasks usually only increases the runnable queue and context switching.

Common examples:

- Encryption, decryption, hashing, or compression over large data volumes.
- Numerical computation, simulation, image processing, or in-memory data analysis.
- Parsing, validating, or transforming large data structures when CPU cost accounts for most of the time.
- Complex business calculations that do not wait on external services.

Common symptoms include high process CPU or high utilization on specific cores, many runnable threads, CPU time accounting for a large share of processing time, and throughput failing to increase as concurrency rises.

## 2. What Is I/O-Bound?

An I/O-bound workload spends most of its time waiting for data or a response from an external resource. While waiting, the thread does not perform much useful computation.

Common examples:

- Making HTTP calls to another service and waiting for the response.
- Querying a database, waiting for a connection, or waiting for query results.
- Reading/writing files, object storage, or network filesystems.
- Receiving data from sockets, message brokers, or queues.

Common symptoms include remaining CPU headroom while request latency is high; large network/database/file wait times; many waiting tasks; or throughput limited by connection pools, quotas, remote servers, or bandwidth.

A thread in the `WAITING` or `TIMED_WAITING` state does not automatically prove an I/O-bound workload. The thread might be waiting on a lock, timer, queue, or another synchronization condition. You must pinpoint the exact resource it is waiting for.

## 3. Mixed Workloads

A mixed workload has multiple stages with different characteristics. For instance, a request might read data from a database, make an HTTP call, and then decrypt, validate, and aggregate results on the CPU.

```text
Receive request
    |
    v
Read database / call HTTP    -----> I/O wait
    |
    v
Parse and validate           -----> CPU work
    |
    v
Write result / publish event -----> I/O wait
    |
    v
Return response
```

Do not label an entire system as CPU-bound or I/O-bound based on a single piece of code. Analyze by endpoint, task type, or individual stage. A bottleneck can shift from the database to the CPU after optimizing an earlier stage.

## 4. Comparing the Three Workload Types

| Characteristic | CPU-bound | I/O-bound | Mixed |
|---|---|---|---|
| Typical limiting resource | CPU cores and compute capacity | Network, database, disk, connections, or external services | Varies by stage |
| Primary time spent | Executing CPU instructions | Waiting on I/O or resources | Both computing and waiting |
| CPU utilization | Typically high under sufficient load | Can be low even when latency is high | Fluctuates across stages |
| Increasing concurrency | Usually does not help when CPU is saturated | Can raise throughput up to dependency limits | Can help waiting stages, but CPU stages must be bounded |
| Optimization direction | Algorithms, data structures, allocations, parallelism level | Reduce round trips, connection reuse, batching, controlled concurrency | Separate stages and measure each bottleneck individually |
| Java models typically considered | CPU-bounded pool | Virtual threads for blocking I/O or appropriate async APIs | Combine executors by work type |

This classification model is based on the primary bottleneck. A workload can change category when load, data, or the deployment environment changes.

## 5. Measure Before Classifying

Do not classify a workload by intuition or a single run. Measure under representative load and collect at least the following metric groups:

| Metric group | What to observe | Question answered |
|---|---|---|
| Throughput | Requests/operations completed per second | How much work does the system process? |
| Latency | p50, p95, p99, and meaningful maximums | How long must users wait? |
| CPU | Process CPU, per-core usage, runnable queue, CPU time | Is CPU the saturated resource? |
| I/O | Socket, database, filesystem, and external service time | Where is time being lost? |
| Concurrency and queues | In-flight requests, queue depth, connection pool usage | At which layer is work waiting? |
| Memory and GC | Allocation rate, live set, GC pauses, allocation stalls | Are GC or memory pressure skewing results? |
| Errors and timeouts | Error rate, retries, cancellations | Does raising load cause failures before increasing throughput? |

Measure in steady state, use production-like data, and record JVM configuration, CPU quota, heap, JDK, connection counts, and dependent service limits. If the load generator shares CPU with the application, it can become the bottleneck and skew results.

## 6. Reading CPU Utilization Correctly

High CPU utilization is a sign of being CPU-bound, but it must be combined with throughput and latency. If CPU is near saturation, throughput stops rising with concurrency, and the runnable queue grows, CPU is likely the bottleneck.

Conversely, low CPU utilization is not enough to conclude an application is I/O-bound. The application might be limited by lock contention, an undersized connection pool, rate limits, a single thread, or a dependent service. A single thread can saturate one core while total machine CPU remains low.

On multi-core machines, examine per-core utilization as well as container CPU quotas. The JVM may see a different processor count than the host's physical cores; `Runtime.getRuntime().availableProcessors()` is a starting point to see how many processors the JVM detects, not a guarantee that the application is always granted that full CPU capacity.

## 7. CPU-Bound: Choosing Parallelism Based on CPU Capacity

For CPU-bound tasks, the useful number of concurrently executing tasks is typically close to the number of CPU cores available to the process. A fixed thread pool sized around `availableProcessors()` is a starting point for benchmarking; the optimal value also depends on the algorithm, GC time, background tasks, and CPU quota.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Callable;
import java.util.concurrent.Future;
import java.util.ArrayList;
import java.util.List;

static void runCpuTasks() throws Exception {
    int parallelism = Runtime.getRuntime().availableProcessors();

    try (ExecutorService executor =
            Executors.newFixedThreadPool(parallelism)) {
        List<Future<Long>> results = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            final int input = i;
            Callable<Long> task = () -> calculate(input);
            results.add(executor.submit(task));
        }
        for (Future<Long> result : results) {
            System.out.println(result.get());
        }
    }
}

static long calculate(int input) {
    long result = 0;
    for (int i = 1; i <= 1_000_000; i++) {
        result += (long) input * i;
    }
    return result;
}
```

This example illustrates a pool bounding the number of threads executing CPU tasks. In real applications, collect and handle `Future` results or task failures rather than ignoring outcomes. If the queue can grow unboundedly, add admission limits or a bounded queue to control memory and latency.

Do not increase pool size indefinitely to try to improve throughput. Once CPU is saturated, more threads usually increase context switching, queueing, and latency without increasing completed work.

## 8. I/O-Bound: Virtual Threads in Java 21

Virtual threads let you write blocking code in a sequential style while still serving many concurrent tasks. When a virtual thread waits on a JVM-supported blocking operation, it can usually unmount from its carrier; the carrier is then used for another virtual thread.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static void loadManyAccounts() throws Exception {
    try (ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor()) {
        Future<String> first = executor.submit(() -> loadAccount("A-101"));
        Future<String> second = executor.submit(() -> loadAccount("B-202"));

        System.out.println(first.get());
        System.out.println(second.get());
    }
}

static String loadAccount(String id) {
    // Replace with a blocking HTTP or database call.
    return "account-" + id;
}
```

Virtual threads fit when there are many independent tasks that primarily wait on I/O. They do not make database or HTTP server requests complete faster; the benefit is reducing the cost of holding a platform thread while waiting and making the thread-per-task model scale further.

Do not pool virtual threads for reuse. Use one virtual thread per task; limit database connections, external service requests, or quotas using connection pools, semaphores, or rate limiters.

## 9. When to Choose Asynchronous APIs?

Virtual threads do not replace all asynchronous APIs. Async APIs remain appropriate when a library or framework already provides an asynchronous pipeline, when composing many tasks via `CompletableFuture`, or when dedicating one thread per operation does not fit the existing architecture.

For blocking I/O with readable sequential code, virtual threads are often the simpler choice. For non-blocking I/O, streams, or event-driven pipelines, continue using suitable async APIs. Compare using end-to-end benchmarks rather than assuming one model is always faster.

When using virtual threads, still watch for operations that can pin the carrier on JDK 21, such as blocking inside a `synchronized` block or native calls. Monitor pinning behavior was improved starting in JDK 24 via JEP 491; evaluate according to the exact runtime in use.

## 10. Mixed Workloads: Separating Stages by Resource Type

For a pipeline with both I/O and CPU work, you can use virtual threads for the I/O waiting part and a bounded executor for heavy computation. This separation controls the number of running CPU tasks without restricting the number of virtual threads waiting on services.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static void processRequests() throws Exception {
    int cpuParallelism = Runtime.getRuntime().availableProcessors();

    try (ExecutorService ioExecutor =
                 Executors.newVirtualThreadPerTaskExecutor();
         ExecutorService cpuExecutor =
                 Executors.newFixedThreadPool(cpuParallelism)) {

        Future<Report> report = ioExecutor.submit(() -> {
            Input input = fetchFromRemoteService();
            Callable<Report> cpuTask = () -> analyze(input);
            Future<Report> calculation = cpuExecutor.submit(cpuTask);
            return calculation.get();
        });

        System.out.println(report.get());
    }
}
```

This example shows how to divide stages. In high-load systems, add backpressure or bound the work fed into the CPU stage; a fixed thread pool has an unbounded queue by default. You can use a semaphore to limit running and waiting CPU tasks, or use an executor with a bounded queue and an explicit rejection policy.

Do not let tens of thousands of virtual threads submit unbounded CPU tasks into a queue. When the CPU stage is slower than the I/O stage, the queue grows, increasing memory usage and latency. Backpressure aligns intake rate with processing capacity.

## 11. Little's Law and the Relationship Between Concurrency and Latency

In a stable system, Little's Law describes the relationship between the average number of items in the system (L), average throughput (λ), and average time in the system (W):

\[L = \lambda \times W\]

For example, if a system completes an average of 200 requests per second and each request stays in the system an average of 0.1 seconds, the average number of requests currently being processed or waiting is about 20.

This relationship explains why increasing concurrency can increase throughput when spare resources exist, yet also increases waiting requests once the bottleneck is saturated. Raising concurrency without raising processing capacity can sharply increase latency and queue depth.

## 12. Using JMH and Load Tests for Their Intended Purposes

JMH is suited for measuring a piece of code or algorithm under controlled JVM conditions, such as parsing, hashing, transforming, or collection operations. It handles warm-up, forks, and JIT compiler optimizations better than a simple hand-written loop.

Load tests or application-level benchmarks are suited for measuring end-to-end requests involving network, databases, queues, serialization, and multiple dependencies. Do not use a standalone JMH microbenchmark to draw conclusions about the response time of a distributed API.

When measuring:

- Warm up the application so the JIT compiler and runtime reach steady state.
- Use sufficient duration and iterations to reduce noise.
- Hold data, configuration, concurrency, and environment constant when comparing two options.
- Measure throughput together with latency percentiles and error rate.
- Separate startup time from steady-state time if operational performance is the goal.
- Run a sufficiently capable load generator and monitor the load-generating machine's resources as well.

## 13. Observation Tools in Java 21

Multiple data sources can be combined to identify bottlenecks:

| Tool | Useful for | Notes |
|---|---|---|
| Java Flight Recorder (JFR) | CPU execution samples, socket/file I/O, thread parking, monitor contention, allocation, and GC | Configure events and recording duration to match the question being answered |
| `jcmd` and thread dumps | Thread stacks at a point in time, wait states, and locks | A thread dump is a snapshot; use JSON dumps when observing large numbers of virtual threads |
| `ThreadMXBean` | CPU time and management info for platform threads | In Java 21, do not use this bean to count or fetch CPU time per virtual thread |
| OS/container metrics | Per-core CPU, CPU quota/throttling, disk/network throughput | Cross-check against the actual limits granted to the process |
| Application metrics/tracing | Per-stage latency, queues, in-flight requests, errors, and timeouts | Tag by endpoint/work type, avoiding excessive cardinality |

JFR events such as `jdk.ExecutionSample`, `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, `jdk.FileWrite`, `jdk.ThreadPark`, and `jdk.JavaMonitorEnter` help distinguish execution time from wait time. Check whether the events are enabled in the recording profile being used.

## 14. A Practical Classification Workflow

1. Choose a specific operation or endpoint and define target throughput, p50/p95/p99 latency, and error rate.
2. Run the workload with production-like data and concurrency; record CPU, I/O, queues, pools, heap, and GC.
3. If CPU is saturated and execution samples concentrate in compute code, check for CPU-bound behavior.
4. If CPU has headroom but socket/database/file wait time or queues are large, determine whether it is I/O-bound or limited by a dependency.
5. If each request has both significant I/O waiting and significant computation, measure each stage's time and classify it as a mixed workload.
6. Change one factor at a time: algorithm, pool size, concurrency, batching, caching, or connection limits.
7. Rerun the same workload and compare throughput, latency percentiles, error rate, and resource consumption.
8. Reclassify after each optimization because the bottleneck may shift to another stage.

## 15. Common Mistakes When Evaluating Workloads

- **Increasing thread count to fix CPU saturation:** usually increases queues and context switching without improving throughput.
- **Using virtual threads as a concurrency limiter:** virtual threads are lightweight, but they do not limit database connections, API quotas, or memory.
- **Concluding I/O-bound just because threads are WAITING:** you must verify whether the wait is on network, locks, queues, or timers.
- **Looking only at machine-wide average CPU:** a single core or container CPU quota may already be saturated.
- **Measuring only throughput:** p99 latency and error rate can degrade as load increases.
- **Using JMH to represent a distributed system:** microbenchmarks do not fully simulate production networks, databases, and contention.
- **Not re-measuring after optimizing:** once one bottleneck is removed, another resource can become the new limit.

## 16. Compiling and Running with Java 21

The examples use `ExecutorService`, virtual threads, `Runtime.availableProcessors()`, and measurement APIs available in Java 21. They can be compiled with release 21 without enabling Preview:

```bash
javac --release 21 -d out src/WorkloadClassificationDemo.java
java -cp out WorkloadClassificationDemo
```

When measuring in a deployment environment, also record the actual runtime version, CPU quota, memory, and GC configuration. `--release 21` only sets the API/language level at compile time; it does not fix the runtime or resources the application receives.

## 17. References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — Runtime.availableProcessors()](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Runtime.html#availableProcessors())
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh)
- [Oracle — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf)
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
