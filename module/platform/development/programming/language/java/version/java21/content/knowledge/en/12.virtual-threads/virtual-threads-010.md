# Distinguishing concurrency, parallelism, throughput, and latency

When designing Java 21 applications, especially applications using virtual threads, it is important to distinguish four frequently confused concepts: **concurrency**, **parallelism**, **throughput**, and **latency**. They describe different aspects of a system: how multiple tasks make progress, how many tasks actually execute at the same instant, the rate at which tasks complete, and the time a single task takes to complete.

Virtual threads help applications handle many tasks that involve waiting, particularly blocking I/O, with lower thread management overhead. They do not inherently make the CPU run faster and do not increase the number of processing cores. To evaluate real benefits, you must measure throughput and latency under suitable load conditions while identifying the concurrency and parallelism of the workload.

## 1. What is concurrency?

**Concurrency** is the ability to structure multiple tasks so that their progress can overlap in time. One task may run for a bit, pause to wait for I/O, and resume later; during the wait, another task can make progress.

Concurrency describes how a system manages multiple tasks in progress; it does not require them to execute at the exact same instant across multiple CPU cores.

For example, a server receives three requests:

1. Request A reads data from a database.
2. Request B calls an external HTTP service.
3. Request C processes another task.

While A waits for the database to reply, B or C can continue being processed. The tasks have overlapping lifetimes, so the system is handling them concurrently.

Concurrency is commonly observed through the number of tasks existing or awaiting completion during the same time window. In request-serving systems, this quantity is often called *in-flight requests* or the number of requests currently being processed.

## 2. What is parallelism?

**Parallelism** is the actual simultaneous execution of multiple tasks at the same point in time, typically on different CPU cores.

If a machine has multiple cores and the runtime can schedule tasks appropriately, multiple pieces of code can run physically at the same time. With a single core, the operating system can time-slice CPU time across multiple threads; that creates concurrency, not true parallel execution.

For example:

```text
Concurrency on a single core:
Time       --->
Core 1:    [ A ] [ B ] [ A ] [ C ] [ B ]

Parallelism on multiple cores:
Time       --->
Core 1:    [       A       ]
Core 2:    [       B       ]
Core 3:    [       C       ]
```

The diagram illustrates the idea only: concurrency allows tasks to make interleaved progress; parallelism has multiple tasks actually running at the same instant.

Concurrency and parallelism are related but not synonymous. An application can have thousands of concurrent tasks, yet at a single moment only a small number of tasks execute in parallel on the CPU, depending on core count and scheduler.

## 3. What is throughput?

**Throughput** is the amount of work a system completes in a unit of time. For web applications, it is commonly measured in requests completed per second (requests/second or RPS). For data processing systems, it may be measured in records, messages, or jobs completed per second.

For example, if a service completes 900 requests in 10 seconds, the average throughput over the measurement window is:

\[
\text{Throughput} = \frac{900\ \text{requests}}{10\ \text{seconds}} = 90\ \text{requests/second}
\]

When measuring throughput, clearly specify whether you are counting submitted, accepted, or actually successfully completed work. For production services, track successful requests, failed requests, and timed-out requests separately; counting only incoming requests can make throughput look high even when the system fails to complete work.

Throughput is a property of the system under a specific load and condition, not a fixed number independent of workload. Request size, database latency, cache hit rate, connection limits, CPU, and load configuration can all change the result.

## 4. What is latency?

**Latency** is the time a task or request takes to go from a defined start point to obtaining a result. For request/response flows, latency is typically measured from when the request is sent or received by the service until the response is complete.

For example, a client sends a request at 10:00:00.000 and receives the response at 10:00:00.180. The end-to-end latency of that request is 180 ms.

Latency can include several components:

- Time spent waiting in a queue before being processed.
- CPU processing time.
- Time waiting on a database, file system, or external service.
- Time transmitting data over the network and building the response.

Therefore, clarify where latency is being measured. *Service time* may measure only the time the service spends processing; *end-to-end latency* includes waiting and transport time along the request path. These two metrics are not interchangeable.

Lower latency generally makes a system feel more responsive. However, optimizing a single request's latency does not necessarily increase throughput, and high throughput does not guarantee every request has low latency.

## 5. Comparing the four concepts

| Concept | Question it answers | Common units/expressions |
|---|---|---|
| Concurrency | How many tasks coexist and are making progress? | Number of tasks or in-flight requests |
| Parallelism | How many tasks are actually executing at the exact same time? | Number of threads executing simultaneously on CPU cores |
| Throughput | How much work does the system complete in a time interval? | Requests/second, jobs/second, records/second |
| Latency | How long does a single task take to complete? | Milliseconds, seconds; often reported by percentiles |

For instance, a service has 500 in-flight requests, 8 cores able to execute CPU work in parallel, completes 1,000 requests per second, and has a p95 latency of 120 ms. These four numbers describe four distinct aspects; you cannot directly deduce one solely from another without knowing the workload and system limits.

## 6. Relationship between concurrency, throughput, and latency

In a stable system, **Little's Law** can relate the average number of items in the system, throughput, and the average time an item spends in the system:

\[
N = \lambda \times W
\]

Where:

- \(N\): average number of tasks in the system (e.g., in-flight requests).
- \(\lambda\): average throughput, in tasks completed per unit time.
- \(W\): average time a task spends in the system, i.e., average latency over the same measurement boundary.

For example, if a service completes an average of 200 requests/second and each request spends an average of 0.25 seconds in the system, the average number of in-flight requests is:

\[
N = 200 \times 0.25 = 50\ \text{requests}
\]

The result 50 is an average under steady-state conditions, not a concurrency limit, the number of threads to create, or the maximum requests permitted. Little's Law also does not state that arbitrarily increasing concurrency will increase throughput indefinitely.

As load rises, throughput typically rises until a resource becomes a bottleneck. Past saturation, throughput may barely increase while queues grow longer and latency climbs sharply.

```text
Incoming load increases
      |
      v
Throughput rises -------> nears saturation
                              |
                              +-- more load: throughput barely grows
                                  while queues and latency rise
```

This is why you should not optimize solely for concurrent request count. You need to know which resource constrains the system and monitor both completion rate and response time.

## 7. Average latency and percentiles

Looking only at average latency can hide very slow requests. A service can have a good average latency while a small percentage of users still wait a long time.

Commonly used percentiles:

- **p50**: 50% of requests complete in this time or less; often called the median.
- **p95**: 95% of requests complete in this time or less.
- **p99**: 99% of requests complete in this time or less.

Example:

| Metric | Latency |
|---|---:|
| p50 | 35 ms |
| p95 | 120 ms |
| p99 | 420 ms |

Most requests respond quickly, but the slowest 1% of requests take at least roughly 420 ms per the measured distribution. When assessing service quality, inspect p95/p99 alongside average, throughput, error rate, and timeout rate.

Percentiles must be computed over a meaningful sample set and time window. Too few requests, an unrepresentative workload, or mixing endpoints with different characteristics can make percentiles hard to interpret. Separate metrics by endpoint or workload group when diagnosing causes.

## 8. How do virtual threads affect concurrency and parallelism?

Virtual threads are lightweight threads managed by the JVM, officially supported starting in Java 21. They help the thread-per-task programming model scale to large numbers of tasks, especially when tasks frequently wait on I/O.

Example creating one virtual thread per task:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.IntStream;

public class VirtualThreadConcurrencyDemo {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var futures = IntStream.range(0, 100)
                    .mapToObj(id -> executor.submit(() -> {
                        // Simulates an I/O wait operation.
                        Thread.sleep(100);
                        return "Completed task " + id;
                    }))
                    .toList();

            for (Future<String> future : futures) {
                System.out.println(future.get());
            }
        }
    }
}
```

Tasks can coexist as virtual threads. When a task performs a blocking operation supported by the JVM, the virtual thread can be unmounted from its carrier thread while waiting, allowing the carrier to perform other work. This increases the ability to handle many I/O-bound tasks without creating a platform thread per task.

`Thread.sleep(100)` in the example only illustrates wait time, not a performance benchmark or full simulation of a real I/O call. The task count was chosen to illustrate concurrency, not as a recommendation to set production load limits to that figure.

Virtual threads **do not automatically increase CPU parallelism**. At any instant, the number of tasks executing CPU work in parallel remains bounded by available cores and the scheduler. If each task mainly performs CPU-bound calculations, switching from platform threads to virtual threads usually does not make calculations complete faster; creating too many tasks can even increase scheduling overhead and resource contention.

Therefore:

- For I/O-bound workloads with significant wait time, virtual threads can support high concurrency and improve overall throughput if thread management was previously the bottleneck.
- For CPU-bound workloads, focus on algorithm efficiency, core count, work partitioning, and sensible parallelism levels.
- For all workloads, final throughput still depends on databases, connection pools, external services, CPU, network, and other resource limits.

## 9. Many virtual threads do not mean unlimited resources

Virtual threads reduce the cost of creating and waiting on threads, but they do not increase database connection pool capacity, external API limits, memory, or the number of network connections the system can sustain.

For example, a service might create many virtual threads to handle requests, while the database allows only 40 concurrent connections. If hundreds of tasks need the database simultaneously, the rest must still wait for a connection. Queuing at the connection pool can become the reason latency increases.

Limit scarce resources right at the appropriate boundary—for example, using an appropriately sized connection pool or a `Semaphore` to cap concurrent calls to a service. Do not use a platform thread pool as the default way to manage virtual threads; the standard pattern is creating one virtual thread per task and separately bounding truly scarce resources.

Example limiting concurrent calls to an external service:

```java
import java.util.concurrent.Semaphore;

class RemoteServiceClient {
    private final Semaphore permits = new Semaphore(30);

    String callRemoteService() throws InterruptedException {
        permits.acquire();
        try {
            return performBlockingRequest();
        } finally {
            permits.release();
        }
    }

    private String performBlockingRequest() {
        // Perform a blocking I/O call to the external service.
        return "response";
    }
}
```

The semaphore in the example caps active permit-holding calls at 30. The number 30 is illustrative only; real limits should be based on quotas, connection pools, latency, and target service capacity. When throttled, virtual threads can wait for a permit without holding a platform thread during normal waiting.

## 10. Measuring throughput and latency properly

To compare platform threads and virtual threads, or compare two implementations, measure the same workload under the same environmental conditions.

A measurement workflow can include:

1. **Define the workload:** request count, data size, read/write ratio, I/O wait times, and error rates.
2. **Generate realistic load:** test multiple concurrency levels, ramping up until the saturation point is found.
3. **Warm up:** give the JVM and application time to start up, load classes, and JIT-optimize before collecting main figures.
4. **Measure long enough:** avoid drawing conclusions from a few requests or too short a window.
5. **Collect multiple metrics:** successful throughput, p50/p95/p99 latency, error rate, timeouts, CPU, heap, GC, in-flight requests, and pool wait times.
6. **Repeat:** run multiple times with the same configuration and compare results under equivalent conditions.

Do not place `System.out.println()` in the measured execution path because console I/O can skew results. `System.nanoTime()` is suitable for measuring elapsed intervals within a process, but a simple hand-written loop cannot replace controlled benchmarking. For CPU microbenchmarks, use tools like JMH; for end-to-end services, use load testing and system metrics.

### Interpreting results

| Observation | May indicate | What to check further |
|---|---|---|
| Throughput rises, p95/p99 stable | System completes more work while response quality holds | Error rates, resources, and load representativeness |
| Throughput barely grows, latency rises fast | System may have hit a bottleneck or queues are growing | CPU, DB pool, downstream latency, queue depth, and timeouts |
| High CPU, throughput flat | CPU may be the bottleneck or work is contending for CPU | CPU profile, algorithms, GC, and parallelism levels |
| Low CPU, many waiting requests | Likely waiting on I/O, connections, or downstream limits | Database/network/pool wait times and in-flight request counts |
| Good average but high p99 | A small fraction of requests experiences high tail latency | Outliers, retries, GC pauses, queues, and specific endpoints |

Do not conclude virtual threads are better simply because more threads can be created. Conclusions must be based on throughput, latency, errors, and resource consumption under equivalent load conditions.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Concurrency and parallelism are the same | Concurrency is multiple tasks making progress together; parallelism is true simultaneous execution |
| More threads always increase throughput | Increasing concurrency can hide wait times, but can also increase queuing and contention |
| Virtual threads give the CPU more cores | Virtual threads do not increase core count and do not increase CPU parallelism by themselves |
| High throughput means low latency | A system can complete many requests per second while some requests still wait very long |
| Average latency represents all requests | Inspect percentiles such as p95/p99 to identify tail latency |
| Increasing virtual thread count solves database limits | Database pools and downstream quotas remain separate limits to manage |
| `Thread.sleep()` is an I/O measurement | Sleep only simulates waiting; benchmarks require realistic workloads and environments |

## 12. Checklist when designing applications using virtual threads

- Classify the workload as I/O-bound, CPU-bound, or mixed.
- Determine the concurrency to serve and the actual CPU parallelism achievable.
- Measure throughput as successfully completed tasks within a clearly defined time interval.
- Measure end-to-end latency and track p50, p95, p99 instead of looking only at averages.
- Monitor in-flight requests, queues, error rates, and timeouts.
- Check finite resources such as database connection pools, HTTP connections, quotas, and memory.
- Use virtual threads to organize many suitable blocking tasks; do not expect them to speed up CPU-bound calculations.
- Limit scarce resources at the right place instead of arbitrarily limiting virtual thread counts.
- Compare performance using equivalent workloads, warm-up times, and environmental conditions.

Concurrency, parallelism, throughput, and latency are four complementary lenses when evaluating an application. Virtual threads in Java 21 primarily help organize concurrency effectively for tasks that frequently wait on I/O; throughput and latency still depend on the entire processing path and backing resources. Measuring these metrics accurately helps decide when virtual threads bring benefits and where the system's real bottleneck lies.
