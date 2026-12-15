# End-to-End Load Testing for Virtual Threads and Resource Limits

Virtual threads in Java 21 help applications serve many concurrent tasks when most of each task's time is spent in blocking I/O. They do not make CPU-bound computation run faster, nor do they create additional CPUs, database connections, sockets, or rate limits on dependent services. Therefore, a load test must measure the full request path and determine which resource becomes the bottleneck as concurrency increases.

A reliable test must keep workload, data, runtime, and environment identical when comparing platform threads against virtual threads; measure throughput, latency percentiles, errors, and resource usage; and then increase load until the saturation point is found. In particular, you must bound active requests and concurrent access to scarce resources. Creating virtual threads being cheaper than platform threads does not mean an unbounded backlog of waiting work can be accepted.

## 1. Identify Workloads Where Virtual Threads Fit

Virtual threads fit the thread-per-task model when many concurrent tasks frequently wait on I/O such as HTTP calls, JDBC, sockets, or files. When a virtual thread waits on a compatible blocking operation, the JVM can unmount it from its carrier so the carrier can execute another virtual thread.

Virtual threads are not a default speedup choice for every workload:

| Workload | Expectation when using virtual threads |
| --- | --- |
| Many requests waiting on HTTP/database/sockets | Can increase concurrency and throughput if dependent resource limits are designed properly. |
| Tasks waiting on I/O for long durations | Reduces the need to maintain a dedicated platform thread for each waiting task. |
| Continuous CPU-bound computation | Usually not faster; concurrently executing tasks remain limited by CPU and scheduler. |
| Work needing scarce resources like DB connections | Only increases the number of tasks that can wait; needs pools, semaphores, or admission control to protect resources. |
| Work holding large data per task | Can increase heap pressure because each virtual thread and context still consumes memory. |

Do not create a small pool of virtual threads to reuse like a platform thread pool. The recommended model is creating one virtual thread per task using `Executors.newVirtualThreadPerTaskExecutor()` or a corresponding virtual-thread-per-task executor. Bound concurrency at the work/resource boundary rather than using a virtual thread pool size as an artificial limit.

## 2. Design a Fair Comparison

When comparing platform threads and virtual threads, change one variable at a time. Keep the following conditions consistent:

- Same JDK 21 version and JDK update build.
- Same heap, GC, CPU quota, memory limit, and container configuration.
- Same application, business logic, payload, data, and cache state.
- Same timeouts, retries, connection pools, rate limits, and downstream limits.
- Same number of concurrent requests or same arrival rate, depending on the load test model.
- Same load-generating machine, network path, TLS, and HTTP client/server settings.
- Run multiple trials and record both configuration and results rather than keeping only a single best number.

If the load-generating client and server run on the same machine, both sides can contend for CPU, memory, and network. For production-representative measurements, separate the load generator from the machine running the service. Also verify that the load generator itself does not become the bottleneck before the service.

Measure at least two separate workloads:

1. **I/O-bound:** each request performs one or more wait operations with realistic latency, such as calling a downstream HTTP service or database.
2. **CPU-bound:** each request performs a defined amount of computation. This test demonstrates that virtual threads do not add CPU capacity and helps avoid false conclusions from I/O-only workloads.

A more production-like mixed workload can combine CPU data processing, downstream calls, connection pool waits, and writing responses. Start from isolated parts before increasing complexity.

## 3. Build an End-to-End Load Test Cycle

A test run should have clear phases:

| Phase | Goal | What to do |
| --- | --- | --- |
| Baseline | Understand how the system behaves under low load. | Record latency, throughput, errors, and resources with few requests. |
| Warm-up | Let JIT, class loading, connection pools, and caches stabilize. | Send ramping load; exclude this phase from steady-state results. |
| Ramp-up | Increase concurrency or arrival rate step by step. | Locate where latency begins climbing steeply and resources approach limits. |
| Steady-state | Measure while target load is sustained. | Hold long enough to observe GC, connection reuse, queueing, and memory retention. |
| Stress / overload | Determine behavior beyond capacity. | Increase load in a controlled way, monitoring timeouts, rejections, queues, and recovery. |
| Ramp-down / recovery | Verify the system returns to a stable state. | Reduce load, wait for backlog to drain, and check that resources are released. |

Do not run only once at very high concurrency. Increase load in steps—for example, 50, 100, 200, 400, and 800 active requests—and adjust based on system capability. Specific numbers must reflect environment limits and test goals.

Define stop criteria upfront: error rate exceeding threshold, p99 latency exceeding SLA, memory approaching limits, connection exhaustion, or sustained CPU saturation. Do not keep raising load if the system enters an unsafe state for shared environments.

## 4. Distinguish Closed-Loop and Open-Loop Load

The two load-generation models answer different questions:

| Model | How requests are issued | Strengths | Interpretation risks |
| --- | --- | --- | --- |
| Closed-loop / fixed concurrency | Each worker sends the next request after the previous one completes. | Easy to set concurrent request count and simulate active clients. | When the server slows down, emission rate drops automatically; can mask queueing and latency under a fixed arrival rate. |
| Open-loop / fixed arrival rate | The generator sends requests on a schedule independent of response time. | Measures the system under a target arrival rate and exposes backlogs when the service slows down. | Requires a sufficiently powerful load generator; pending requests must be controlled so the generator itself does not exhaust resources. |

*Coordinated omission* occurs when the load generator only issues a new request after the previous request finishes. If the service stalls or latency rises, the generator stops issuing requests during that interval as well; the histogram may miss requests that should have been sent while the service was slow. Latency results then appear more optimistic than the experience of a system receiving a fixed arrival rate.

To test SLAs against real traffic, include an open-loop test with a defined arrival rate. If using closed-loop, explicitly state it is a fixed-concurrency test and do not interpret it as a fixed-RPS test.

## 5. Measure Throughput, Latency, and Errors

Do not look only at average duration. At a minimum, record:

- **Offered rate:** requests per second the load generator intends to send.
- **Completed throughput:** requests completed per second, separating successes and errors.
- **Latency p50, p90, p95, p99, and max:** distribution of duration from send start to response completion.
- **Error rate:** non-success HTTP statuses, timeouts, connection failures, exceptions, and rejected requests.
- **Queue/wait time:** time spent waiting on admission permits, connection pools, executors, or downstreams.
- **Saturation:** CPU utilization, heap, GC, connection counts, file descriptors, network, and downstream limits.

p50 describes the typical request, while p95/p99 reveal tail distribution experience. A system with low p50 yet very high p99 may be experiencing queueing, pool exhaustion, GC, or slow downstreams. Use histograms with sufficient resolution and identical percentile calculation methods across test runs.

Throughput must be calculated over the defined steady-state interval. Do not divide total requests by duration including startup and warm-up if the goal is measuring steady-state capacity. Also compare offered rate against completed rate: if offered rate increases while completed throughput stays flat and latency rises, the system has reached or exceeded its saturation point.

## 6. Burst Probe Example with HttpClient and Virtual Threads

The following code creates one virtual thread per request, uses a shared `HttpClient`, and fires a concurrent burst of requests. It measures client-side latency, failed responses, and basic percentiles. This is a useful **burst/fixed-concurrency probe** for quick endpoint checks; it does not replace an open-loop load generator for long-running SLA testing.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.LongAdder;

public class VirtualThreadBurstProbe {
    record Sample(long latencyNanos, int statusCode) {}

    public static void main(String[] args) throws Exception {
        URI target = URI.create(args[0]);
        int concurrency = Integer.parseInt(args[1]);
        if (concurrency <= 0) {
            throw new IllegalArgumentException("concurrency must be positive");
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        var samples = new ConcurrentLinkedQueue<Sample>();
        var failures = new LongAdder();
        var ready = new CountDownLatch(concurrency);
        var start = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>();

        long elapsedNanos;
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < concurrency; i++) {
                futures.add(executor.submit(() -> {
                    ready.countDown();
                    try {
                        start.await();
                        long startedAt = System.nanoTime();
                        HttpResponse<Void> response = client.send(
                                request,
                                HttpResponse.BodyHandlers.discarding()
                        );
                        long latency = System.nanoTime() - startedAt;
                        samples.add(new Sample(latency, response.statusCode()));

                        if (response.statusCode() / 100 != 2) {
                            failures.increment();
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        failures.increment();
                    } catch (IOException e) {
                        failures.increment();
                    }
                }));
            }

            ready.await();
            long testStartedAt = System.nanoTime();
            start.countDown();

            for (Future<?> future : futures) {
                future.get();
            }
            elapsedNanos = System.nanoTime() - testStartedAt;
        }

        List<Long> latencies = samples.stream()
                .map(Sample::latencyNanos)
                .sorted()
                .toList();

        if (latencies.isEmpty()) {
            System.out.println("No response completed");
            System.out.println("Failures: " + failures.sum());
            return;
        }

        double seconds = elapsedNanos / 1_000_000_000.0;
        double throughput = samples.size() / seconds;

        System.out.printf("Completed: %d%n", samples.size());
        System.out.printf("Failures: %d%n", failures.sum());
        System.out.printf("Throughput: %.2f responses/s%n", throughput);
        System.out.printf("p50: %.2f ms%n", percentileMillis(latencies, 0.50));
        System.out.printf("p95: %.2f ms%n", percentileMillis(latencies, 0.95));
        System.out.printf("p99: %.2f ms%n", percentileMillis(latencies, 0.99));
    }

    private static double percentileMillis(List<Long> sorted, double percentile) {
        int index = Math.max(0, (int) Math.ceil(percentile * sorted.size()) - 1);
        return sorted.get(index) / 1_000_000.0;
    }
}
```

Run the example with a URL and concurrent request count:

```shell
java VirtualThreadBurstProbe https://service.example/api 200
```

This load probe issues one request per virtual thread, so it is only suitable for bounded concurrency. It has no independent arrival-rate schedule, does not simulate retries or think time, and latency excludes the pre-barrier wait time. `HttpClient` is shared to avoid creating a new client/connection pool per request. For a platform-thread comparison, replace the executor with a fixed thread pool having the same worker count while keeping everything else unchanged.

In production load tests, prefer dedicated tools supporting open workload models, histograms, pacing, data distribution, and coordinated omission reporting. Run the load generator on a separate machine and monitor the generator's own CPU/network.

## 7. Limit Active Requests with Admission Control

`Executors.newVirtualThreadPerTaskExecutor()` creates a virtual thread for every submitted task. This executor is not a bounded queue or concurrency limiter. If ingress submits unbounded tasks and each task waits on a semaphore, the number of waiting virtual threads can still grow and hold request data in the heap.

Place limits at the work-intake boundary. If active requests hit the limit, reject early or return an overload status instead of holding an unbounded backlog:

```java
import java.util.concurrent.Semaphore;

public final class RequestAdmission {
    private final Semaphore inFlight = new Semaphore(500);

    public Response handle(Request request) throws Exception {
        if (!inFlight.tryAcquire()) {
            return Response.tooManyRequests();
        }

        try {
            return processRequest(request);
        } finally {
            inFlight.release();
        }
    }

    private Response processRequest(Request request) throws Exception {
        // Business processing, may block on I/O.
        return Response.ok();
    }
}
```

Here `Request` and `Response` are application types; `Response.tooManyRequests()` represents an overload response according to the service protocol. The semaphore limits concurrent requests entering the protected processing section; `tryAcquire()` rejects immediately when permits are exhausted. In a web framework, place the admission gate as early as possible at the ingress/handler boundary to avoid building a large task backlog before checking permits.

A semaphore limits concurrency, not requests per second. If you need to limit arrival rate, use a separate rate limiter (such as a token bucket). If waiting briefly before rejecting is desired, use `tryAcquire(timeout, unit)` with a small timeout and measure queue wait; do not wait indefinitely.

## 8. Protect Downstream Resources Independently

Overall request limits and downstream resource limits are two separate scopes. A service may handle 500 concurrent requests while allowing only 40 simultaneous requests to a payment system. Use a connection pool or semaphore matching the downstream's actual limit.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class PaymentGateway {
    private final Semaphore permits = new Semaphore(40);

    public PaymentResult authorize(Payment payment) throws InterruptedException {
        if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new DownstreamBusyException("Payment capacity is exhausted");
        }

        try {
            return callRemoteGateway(payment);
        } finally {
            permits.release();
        }
    }

    private PaymentResult callRemoteGateway(Payment payment) {
        // Call downstream API with configured connect/read/request timeouts.
        return PaymentResult.approved();
    }
}
```

`Payment`, `PaymentResult`, and `DownstreamBusyException` are application-defined types representing the request, outcome, and overload error. The essential rule is that the permit is always released in `finally`, even if the downstream call throws an exception.

If tasks run on virtual threads, waiting for a permit can yield the carrier in compatible blocking operations. However, many virtual threads waiting on a permit still consume heap and retain request context. Combine request-level admission control with downstream limits so waiters do not accumulate without bound.

Do not wrap JDBC with a second semaphore if the connection pool is already the sole connection-limiting mechanism and provides suitable queueing and timeouts. Two unsynchronized limiting layers can reduce throughput or create two hard-to-diagnose queues. Add a semaphore only when it protects a business limit distinct from pool connection limits.

## 9. Monitor Resource Saturation Points

As concurrency rises, monitor at least these groups:

| Resource | Metrics to observe | Saturation signs |
| --- | --- | --- |
| CPU | Process CPU, host CPU, container CPU throttling. | CPU continuously near quota, throughput flat despite rising arrival rate. |
| Heap/GC | Heap used/committed, allocation rate, GC frequency/duration, live set. | Heap grows continuously, GC becomes more frequent, GC pause/CPU rises. |
| Virtual tasks | In-flight requests/tasks, tasks waiting on permits, task duration. | Pending tasks grow while completed throughput stops rising. |
| Platform/carrier threads | OS thread count, carrier utilization, thread dumps/JFR. | Carriers blocked/pinned or native threads approaching limits. |
| Database | Active/idle connections, pending borrowers, acquisition latency. | Pool exhausted, connection wait time climbs, high DB CPU/lock contention. |
| HTTP/downstream | Connection pools, in-flight requests, response latency, rate limits. | Connections waiting, timeouts, 429/503 responses, or rising downstream latency. |
| OS/network | File descriptors, socket count, ephemeral ports, bandwidth, retransmits. | Socket open errors, FD/port exhaustion, network saturation. |
| Admission/queues | Permits in use, rejected requests, queue depth, and wait time. | Rejections rise or queues grow continuously. |

Platform thread count or OS thread count does not tell you the number of virtual threads. Virtual threads do not own a dedicated native thread throughout their lifecycle; therefore, application-level metrics are required for active, waiting, and rejected requests/tasks. `ThreadMXBean` and OS process metrics are useful for observing platform/native threads, but do not replace in-flight virtual task metrics.

## 10. Detecting Pinning in Java 21

In JDK 21, a virtual thread can become *pinned* to its carrier when it performs a blocking operation inside a `synchronized` block or during a native/foreign call. When pinned, the JVM cannot unmount the virtual thread from its carrier during that time; frequent or long pinned blocking operations can exhaust carriers and limit scalability.

You do not need to replace every `synchronized` block with another lock. Look for synchronized blocks that can be held for a long time or perform blocking I/O inside them; keep critical sections short and avoid calling network or database services inside a monitor. When a lock must span a blocking operation, evaluate `ReentrantLock` or refactor synchronization boundaries once code correctness is understood.

To diagnose on Java 21, you can enable:

```shell
-Djdk.tracePinnedThreads=full
```

The JVM can print a stack trace when a virtual thread is pinned while attempting a blocking operation. Use this in a controlled diagnostic window since output can be voluminous.

Java Flight Recorder provides the `jdk.VirtualThreadPinned` event. You can start recording at launch:

```shell
java -XX:StartFlightRecording=filename=virtual-thread-load.jfr,settings=profile,dumponexit=true -jar application.jar
```

After the test finishes, filter events:

```shell
jfr print --events jdk.VirtualThreadPinned virtual-thread-load.jfr
```

This event is helpful for finding notable pinning durations; JDK 21 uses a default duration threshold of 20 ms, so very short pins are not necessarily recorded. If no events appear in the recording, do not conclude there is zero pinning if the event was disabled or the threshold/recording was inappropriate.

## 11. Using JFR, GC Logs, and Metrics to Explain Results

Latency percentiles show symptoms, not root causes. Combine multiple data sources over the same time interval:

```shell
java -Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M -XX:StartFlightRecording=filename=load-test.jfr,settings=profile,dumponexit=true -jar application.jar
```

During the load test, collect:

- JFR: CPU hot methods, allocation, lock contention, socket/file I/O, thread scheduling, and virtual-thread pinning.
- GC logs: allocation pressure, collection frequency, heap occupancy, and GC duration.
- Application metrics: request rate, p50/p95/p99, errors, active requests, semaphore waits/rejections, and pool wait time.
- Infrastructure metrics: CPU quota/throttling, memory, file descriptors, network, and database saturation.

Synchronize timestamps or use the same time window to correlate. For example, if p99 rises at the same time connection acquisition latency climbs while CPU remains low, the bottleneck may be the database pool or downstream. If p99 rises alongside CPU throttling and elongated CPU-bound spans, increasing virtual threads will not resolve the bottleneck.

The JFR `profile` configuration has overhead; use identical recording configurations when comparing two models, or run an additional unrecorded pass to gauge tool overhead. Do not compare one run with a profiler against one run without a profiler and attribute the entire difference to virtual threads.

## 12. Analyzing Results and Finding the Saturation Point

For each load level, record one row containing offered rate, completed throughput, p50/p95/p99, error rate, CPU, heap, GC, in-flight tasks, pool wait, and downstream latency.

Common interpretation patterns:

- **Throughput rising, latency stable, low errors:** headroom remains; keep stepping up load.
- **Throughput nearly flat, p95/p99 rising fast:** saturation point reached or a queue is growing.
- **Low CPU but high pool wait:** likely constrained by database, downstream, semaphore, or network.
- **High CPU and CPU-bound latency rising:** compute capacity is saturated; optimize code/CPU or add capacity rather than just changing thread types.
- **In-flight tasks growing continuously:** arrival rate exceeds completion capacity; add admission control/backpressure and locate the slow downstream.
- **Heap growing with waiting tasks:** each task holds request/context/buffers; reduce backlog, bound admission, and inspect object retention.
- **Carriers pinned during blocking operations:** investigate `synchronized` blocks or native/foreign calls on JDK 21.

The saturation point is not necessarily when CPU hits 100%. A 40-connection pool can become the limit before CPU becomes significant; conversely, a CPU-bound workload can saturate CPU even at low concurrency. Identify the first resource hitting its threshold and link it to p99/error rate.

## 13. Common Mistakes When Load Testing Virtual Threads

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Measuring only how many virtual threads can be created | Does not reflect latency or downstream limits. | Measure end-to-end requests, throughput, errors, and resources. |
| Comparing different workloads or configurations | Differences cannot be attributed to thread model. | Keep environment, payloads, pools, and arrival models identical. |
| Using only closed-loop then concluding fixed RPS | When the service slows down, the generator throttles itself. | Add open-loop tests and record offered rate. |
| Reporting only average latency | Hides tail latency. | Report p50/p95/p99/max and histograms. |
| Creating unbounded tasks that wait on a semaphore | Waiting virtual threads and heap can grow unboundedly. | Early admission control, bounded queues, or reject/backpressure. |
| Using a virtual thread pool to limit concurrency | Confuses thread reuse with resource control. | Use thread-per-task; limit via semaphores/pools/rate limiters. |
| Assuming virtual threads increase CPU capacity | CPU-bound workloads remain CPU-limited. | Measure CPU-bound and I/O-bound workloads separately. |
| Creating an HttpClient or DB connection per request | Measures initialization cost and creates unrepresentative pressure. | Reuse HttpClient; use DataSource/connection pools. |
| Monitoring only OS thread count | Misses active/waiting virtual tasks. | Add application-level in-flight metrics and JFR. |
| Ignoring pinning in JDK 21 | Carriers can be held by blocking inside monitors/native calls. | Use JFR `jdk.VirtualThreadPinned` and `jdk.tracePinnedThreads`. |
| Running load generator on the same host then attributing CPU | Client and server compete for resources. | Separate the load-generating host and check generator capacity. |
| Using JMH to conclude end-to-end HTTP throughput | Microbenchmarks do not simulate distributed systems and real queueing. | Use dedicated load tests; keep JMH for isolated microbenchmarks. |

## 14. Checklist for a Repeatable Test Run

1. Define the objective: throughput, latency SLA, concurrency, capacity, or overload behavior.
2. Separate I/O-bound, CPU-bound, and mixed workloads.
3. Document JDK build, JVM flags, heap/GC, CPU/memory quotas, and connection pool settings.
4. Keep payloads, data, TLS, timeouts, retries, and downstreams constant across compared runs.
5. Choose closed-loop or open-loop appropriately; record offered rate and concurrency.
6. Execute warm-up, ramp-up, steady-state, stress, and recovery phases.
7. Measure p50/p95/p99, completed throughput, error rate, queue wait, and resource saturation.
8. Bound in-flight requests and concurrency on scarce resources; never allow waiters to grow unboundedly.
9. Collect JFR, GC logs, and infrastructure metrics within the same time window.
10. Check for pinning, especially blocking inside `synchronized` or native/foreign calls on Java 21.
11. Repeat multiple times and report result distributions rather than picking one best run.
12. Save scripts, datasets, configurations, and stop criteria so future runs are reproducible.

## 15. Official References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): goals, scheduler, blocking, pinning, thread-per-task, and guidance against pooling virtual threads.
- [Java SE 21 API — `Executors`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor()` and virtual-thread executors.
- [Java SE 21 API — `Semaphore`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): bounding concurrent operations using permits.
- [Java SE 21 Guide — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): using and diagnosing virtual threads.
- [Java SE 21 `java` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): configuring JFR and JVM options.
- [Java SE 21 `jfr` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html): reading and filtering Flight Recordings.
- [Java SE 21 `jcmd` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): diagnostic commands for a running JVM process.
- [JMH — Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/): microbenchmarking tool; does not replace end-to-end load testing.
