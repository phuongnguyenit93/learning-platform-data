# Analyzing bottlenecks in dependent services under increasing concurrency

When increasing the number of concurrent tasks in a Java 21 application, throughput does not necessarily scale along with it. An application can spawn vast numbers of virtual threads and still remain constrained by a database, HTTP service, message broker, connection pool, or external system quota. When a dependent service hits its limit, waiting tasks and response times typically rise sharply while throughput stays nearly flat.

Bottleneck analysis requires measuring both the calling application and the called service. Looking solely at the application's CPU or active virtual thread count is insufficient to pinpoint the cause. You must identify whether time is spent waiting for connections, waiting for permits, transmitting data, processing at the target service, or waiting for responses to return.

## 1. Understanding the relationship between concurrency, latency, and throughput

Three metrics to track:

- **Concurrency**: number of tasks or calls being processed simultaneously.
- **Latency**: elapsed time from start to completion of an operation.
- **Throughput**: number of operations completed per unit of time, e.g., requests/second.

In a stable system, Little's Law describes the relationship:

**L = λ × W**

Where:

- **L** is the average number of requests in the system, including waiting requests.
- **λ** is the average throughput, in requests per second.
- **W** is the average time a request spends in the system, in seconds.

For example, if an average of 80 requests are waiting or in progress and the average time in the system is 0.4 seconds, steady-state throughput is around 200 requests/second. This formula describes a stable system; it does not mean increasing L infinitely will increase throughput infinitely.

Once a dependent service reaches capacity, increasing concurrency generally increases queued requests. Throughput is capped by the target service's processing capacity, while W increases due to wait time. This explains why a benchmark can show virtual thread counts surging while completed requests per second barely move.

## 2. Recognizing the saturation curve

As load increases in steps, a system typically exhibits three regions:

| Load region | Throughput | Latency and queuing |
|---|---|---|
| Below saturation | Scales with load | Latency relatively stable, small queues |
| Near saturation | Growth slows down | p95/p99 start rising, resources approach limits |
| Beyond saturation | Nearly flat or drops | Queues, timeouts, and errors spike rapidly |

The point where latency starts rising steeply while throughput stops growing proportionally is often called the saturation knee. The operational goal is to keep load in the region with acceptable latency and error rates while leaving headroom for brief traffic bursts.

Do not look only at average latency. Track **p50, p95, and p99**. The average may still look fine while a subset of requests waits on connections or undergoes repeated retries.

## 3. Measuring at each boundary of a dependency call

A request may pass through several steps: receiving the request, acquiring a connection, sending data, waiting for the target service, reading the response, and releasing resources. Placing timers and counters around each step identifies precisely where time is spent waiting.

| Metric | Meaning as concurrency increases |
|---|---|
| Request rate and completed throughput | Incoming load vs. actual processing capacity |
| In-flight requests | Number of running or waiting requests |
| p50/p95/p99 latency | Latency level and tail distribution |
| Semaphore wait time and rejection count | Whether the caller is throttled by a bulkhead |
| Connection pool wait time | Pool bottleneck before requests reach the target service |
| Active connections and pending borrowers | Whether the pool is hitting its limit |
| Downstream call duration | Target service, network, and response processing |
| Timeouts, HTTP 429, HTTP 5xx, and connection errors | Overload, rate limiting, or dependency failures |
| Retry attempts per request | Load amplification caused by retries |
| Application CPU, heap, GC, and thread pinning | Caller-side internal bottlenecks |
| Target service queue depth, CPU, and latency | Downstream capacity and queuing |

Place timers around each boundary rather than measuring only the whole request. For instance, with JDBC, separate connection acquisition wait time from query execution time. With HTTP, separate waiting on internal concurrency limits from sending and receiving the response.

Metrics should carry labels with bounded cardinality such as service name, operation, or outcome. Avoid using request IDs, user IDs, or URLs containing IDs as metric labels because high cardinality inflates storage and query costs. Use traces or structured logs to follow individual requests.

## 4. Distinguishing bottlenecks in caller, pool, and target service

Common diagnostic patterns:

| Observation | Likely cause to investigate |
|---|---|
| High caller CPU, low downstream CPU | Caller is spending CPU on serialization, validation, encryption, or data processing |
| Low caller CPU, many waiting virtual threads, pool exhausted | Pool or connection limit is causing queue buildup |
| High connection acquisition time, but fast queries once acquired | Pool is too small, connections are held too long, or long transactions exist |
| Query duration rises alongside database CPU/queue | Database is near processing capacity; check queries or lock contention |
| Increasing HTTP 429 | Target service is enforcing rate limits or quotas |
| Increasing HTTP 5xx and timeouts alongside downstream latency | Target service or a deeper dependency is overloaded |
| Latency rises while downstream stays healthy, with heavy caller-side wait | Application-side queues, semaphores, or scheduler may be the limit |
| Low caller CPU, but JFR shows many pinned virtual threads on JDK 21 | Blocking inside synchronized monitors or native calls may be holding carriers |

No single metric proves root cause on its own. Correlate load spikes on the caller with downstream metrics and traces, then verify whether the bottleneck shifts when adjusting a specific limit.

## 5. Virtual threads do not increase dependency capacity

Virtual threads enable an application to keep many I/O-waiting tasks alive without holding a platform thread for each task. During JDK-supported blocking operations, virtual threads can yield carriers while waiting and resume afterward.

However, virtual threads do not increase:

- The number of connections a database allows.
- The throughput or quota granted by an HTTP service.
- Network bandwidth or OS file descriptor limits.
- CPU and memory capacity of dependent services.

**Executors.newVirtualThreadPerTaskExecutor()** creates a new virtual thread per task; it is not a pool that bounds waiting tasks. Thus, forwarding every request to an overloaded service can generate huge numbers of waiting virtual threads. Lower per-thread cost does not mean zero queuing cost.

Constrain calls entering dependencies using connection pools, semaphores, or appropriate admission control. Base these limits on measured dependency capacity and resource hold durations, not simply on carrier or CPU counts.

Note that a semaphore limits calls that have acquired a permit, not the virtual threads waiting for a permit. If arrival rate exceeds processing capacity over a sustained period, combine permit wait timeouts with ingress admission control or a bounded queue. Avoid accepting unbounded work and leaving all virtual threads queued in memory.

## 6. Limiting concurrent calls with Semaphore

A **Semaphore** can implement a simple bulkhead for a dependent service. Each call must acquire a permit before executing; the permit is released in `finally`. When permits are exhausted, the caller waits for a bounded duration or rejects the request.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

class DownstreamClient {
    private static final Semaphore SLOTS = new Semaphore(40);

    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    static HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException, TimeoutException {
        if (!SLOTS.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new TimeoutException("Dependent service is busy");
        }

        try {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();

            return CLIENT.send(
                    request,
                    HttpResponse.BodyHandlers.ofString()
            );
        } finally {
            SLOTS.release();
        }
    }
}
~~~

In this example:

- The semaphore permits at most 40 calls to hold permits simultaneously.
- **tryAcquire(100, MILLISECONDS)** bounds permit wait time; if unavailable, the caller receives a `TimeoutException`.
- **connectTimeout** bounds time to establish a new connection.
- **HttpRequest.timeout** bounds response wait time for the request.
- `finally` ensures the permit is released even if the call fails or is interrupted.

The number 40 is illustrative only. Derive the limit from load tests and agreements with the target service. If set too low, the caller creates an artificial bottleneck; if too high, downstream can still overload.

A semaphore limits concurrent calls inside the protected section; it does not limit total created virtual threads or requests per second. To cap arrival rate, add a rate limiter or suitable quota mechanism.

## 7. Distinguishing concurrency limit, rate limit, and connection pool

These three mechanisms address different constraints:

| Mechanism | What it limits | Example |
|---|---|---|
| Concurrency limit | Number of simultaneous in-flight operations | Semaphore allowing at most 40 calls |
| Rate limit | Number of operations started within a time window | Maximum 200 requests/second |
| Connection pool | Number of physical connections held or borrowed | JDBC pool with maximum 30 connections |

A service may handle 100 concurrent requests yet permit only 200 requests per second. A database may execute many queries yet allow only a small number of connections. Simply enlarging a connection pool can inflict extra context switching, lock contention, and memory overhead on the database without increasing throughput.

Place limits on the exact resource needing protection. If the database is the bottleneck, inspect connection hold times, query latency, and pool waits before raising max pool size. If an HTTP service enforces a per-second quota, a semaphore alone does not replace a rate limiter.

## 8. Setting timeouts within the request budget

Timeouts prevent a request from holding resources for too long. Define a time budget at the request level and allocate it across dependent steps so total elapsed time stays within the deadline.

With HttpClient in Java 21:

- **HttpClient.Builder.connectTimeout(Duration)** applies to connection establishment time.
- **HttpRequest.Builder.timeout(Duration)** applies to waiting for the request's response.
- **HttpClient.send()** is a synchronous API; it can be called sequentially in a virtual thread without rewriting logic into callbacks. When the blocking operation is supported by the runtime, the virtual thread can yield its carrier while waiting.

Timeouts do not increase downstream capacity. They help callers stop waiting indefinitely and free permits/resources when a request cannot complete within budget. Choose timeouts based on percentile service latency, network conditions, and UX requirements; overly short timeouts trigger false errors during normal fluctuations.

If a request calls multiple dependencies sequentially, do not grant each dependency a full timeout equal to the entire deadline. Subtract elapsed time and reserve remaining budget for subsequent steps and sending the response.

## 9. Retries can amplify bottlenecks

When downstream slows down or returns errors, retries multiply calls for the same business request. If many callers retry immediately, load surges precisely when the dependency is weakest.

Retry only when errors are likely transient and operations are safe to repeat. For write operations, ensure idempotency or use idempotency keys to avoid duplicate effects. A timeout does not prove the target service failed to process the request; the server may have completed it while the response was lost in transit.

A retry policy should include:

- A finite maximum attempt count.
- Exponential backoff and jitter so multiple clients do not retry in lockstep.
- An overall request deadline, rather than resetting the full budget on each retry.
- Classification of retryable errors, such as certain connection errors or transient responses; do not retry validation or authorization errors.
- System-wide retry budgets to avoid traffic amplification.

Measure **retry attempts/request** and total actual requests sent to dependencies. If a single business request triggers multiple attempts, HTTP-layer throughput can appear higher than completed business requests.

## 10. Designing load tests to find the saturation point

A useful test must hold other variables constant while increasing concurrency:

1. Select a representative workload: read/write ratio, payload sizes, dependency mix, and data distribution.
2. Warm up the JVM, JIT, connection pools, and caches before recording primary metrics.
3. Increase concurrency in steps, holding each step long enough to observe steady state.
4. Record throughput, p50/p95/p99, error rates, timeouts, pool wait times, and downstream metrics.
5. Verify that the load generator does not become a CPU, network, or connection bottleneck.
6. Repeat while adjusting a single limit, such as semaphore or pool size, to observe whether the bottleneck shifts.

Use both load models when appropriate:

- **Closed-loop**: clients send a new request after the previous completes. This reflects certain user behaviors but can mask arrival load when latency rises.
- **Open-loop**: clients emit requests at a predetermined arrival rate independent of prior completion times. This tests whether the system sustains a target arrival rate and exposes queue growth.

Do not record only maximum concurrency. Identify the load level where p95/p99, error rate, and queues still meet SLOs. Maximum load right before collapse is rarely a safe operating point.

## 11. Observing virtual threads and pinning on JDK 21

When a caller uses virtual threads yet throughput remains low, distinguish time virtual threads spend waiting on dependencies from time carriers cannot run other tasks.

On JDK 21, virtual threads can become pinned when blocking inside synchronized monitors or native/foreign calls. Prolonged pinning can reduce carriers available for other work. JDK Flight Recorder provides the **jdk.VirtualThreadPinned** event to help detect such cases.

If pinning events occur frequently, inspect stack traces and code regions holding monitors or invoking native code. Do not mechanically replace every `synchronized` with another lock; locate prolonged blocking regions and measure impact before changing code. Monitor pinning behavior improved in JDK 24 via JEP 491, so always note the actual runtime version during analysis.

## 12. Bottleneck analysis checklist

- [ ] Measure throughput and p50/p95/p99 on both caller and dependencies.
- [ ] Measure connection/permit wait times separately from downstream processing time.
- [ ] Monitor active connections, pending waiters, queue depth, timeouts, and HTTP 429/5xx.
- [ ] Use Little's Law to understand the steady-state relationship between in-flight, latency, and throughput.
- [ ] Locate the saturation knee instead of only pushing concurrency to its peak.
- [ ] Do not mistake high virtual thread counts for high dependency processing capacity.
- [ ] Use semaphores/bulkheads to cap in-flight calls and rate limiters for requests/second caps.
- [ ] Enforce timeouts within deadlines and release permits/resources in `finally`.
- [ ] Bound retries, apply backoff/jitter, and ensure retries are safe.
- [ ] Test both closed-loop and open-loop models when matching production traffic.
- [ ] Check JFR and virtual thread pinning if the caller stalls despite low CPU usage.
- [ ] Choose concurrency levels based on SLOs and measured dependency capacity.

## References

- [Java SE 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Java SE 21 API: Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 21 API: HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 21 API: HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html)
- [Java SE 21 API: ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
