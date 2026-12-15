# Backpressure at Work Ingress

Backpressure is how a system throttles incoming work when downstream processing capacity is limited. At the request ingress point, the application must decide whether to accept immediately, place work into a bounded queue, wait briefly, or reject early. If every request is accepted and allowed to wait indefinitely, queues consume memory, latency climbs, and timeouts can cascade across services.

In Java 21, backpressure can be implemented with standard mechanisms such as **Semaphore**, **ThreadPoolExecutor** with a bounded queue, and an explicit rejection policy. Virtual threads help handle many I/O-waiting tasks, but they do not replace admission limits: accepted requests must align with downstream capacity and the system's time budget.

## 1. Where does backpressure start?

A request typically passes through several layers:

1. The server accepts a connection or request.
2. The application checks authentication, quotas, and admission capacity.
3. The request is processed directly or placed in a queue.
4. Workers call a database, HTTP service, or message broker.
5. Results are returned and resources are released.

If layer 4 can only handle 100 concurrent operations while layer 1 accepts 2,000 requests at once, the difference must be handled via queuing, concurrency limits, or rejection. Nothing makes downstream capacity grow automatically just because callers accept more requests.

Good backpressure propagates overload signals back to the caller early enough for the caller to slow down, retry later, or fail in a controlled way. It keeps pending work within serviceable bounds.

## 2. Distinguishing concurrency limit, queue limit, and rate limit

These three limits are often combined, but solve different problems:

| Mechanism | What does it limit? | Question to answer |
|---|---|---|
| Concurrency limit | Operations executing or holding a resource simultaneously | How many requests may call the dependency concurrently? |
| Queue limit | Work accepted but not yet being processed | At most how many pending items will the system retain? |
| Rate limit | Work accepted or started per unit of time | How many requests per second does the system allow? |

For example, a service might limit 40 concurrent database calls, hold at most 100 items in a queue, and allow each tenant at most 50 requests/second. The three numbers should be tuned independently based on resources and service contracts.

**Semaphore** typically bounds concurrency. **ArrayBlockingQueue** or a bounded queue on ThreadPoolExecutor bounds pending work. Rate limiters require a dedicated algorithm such as token bucket or leaky bucket; Semaphore does not inherently cap requests per second.

## 3. Why avoid unbounded queues?

An unbounded queue makes a system appear to accept load smoothly at first, but when arrival rate exceeds processing rate, the backlog grows continuously. Requests may wait longer than their own deadlines, retaining payloads and contexts on the heap, and eventually time out or get canceled by clients.

For a stable queue, Little's Law states:

**L = λ × W**

Where L is the average number of items in the entire system, λ is average throughput, and W is average time an item spends in the system. When looking only at the queue, use **Lq = λ × Wq**, where Lq is average queued items and Wq is average queue wait time. When throughput cannot increase further, a larger queue usually just increases wait time.

Size queue capacity from an actual wait-time budget. If a service processes roughly 200 tasks/second and accepts at most 0.25 seconds of extra wait time, Little's Law estimates an average of around 50 queued tasks under steady state. This is not a formula for maximum queue capacity; use it as a starting point, validate with percentile latencies and realistic load, and leave headroom for variance.

Do not pick queue capacity solely based on available RAM. A queue can fit in memory and still cause requests to wait too long and violate SLOs.

## 4. Using Semaphore to limit requests entering a dependency

In applications using virtual threads, one direct approach is checking a permit at the ingress point before calling a dependent service. If no permit remains, reject early or wait for a bounded duration.

~~~java
import java.util.concurrent.Semaphore;

enum AdmissionResult {
    COMPLETED,
    OVERLOADED
}

class ReportEndpoint {
    private final Semaphore slots = new Semaphore(40);

    AdmissionResult handle(ReportRequest request) {
        if (!slots.tryAcquire()) {
            return AdmissionResult.OVERLOADED;
        }

        try {
            generateReport(request);
            return AdmissionResult.COMPLETED;
        } finally {
            slots.release();
        }
    }

    private void generateReport(ReportRequest request) {
        // May call database or dependent service using blocking APIs.
    }
}

record ReportRequest(String reportId) {
}
~~~

The Semaphore allows at most 40 calls to hold permits at the same time. The 41st call does not wait indefinitely; it receives OVERLOADED so the HTTP layer can return an appropriate response, such as **503 Service Unavailable**. If this limit is tied to a specific client's quota, **429 Too Many Requests** may be more appropriate.

**tryAcquire()** does not enqueue an additional waiter on the Semaphore. If choosing **tryAcquire(timeout, unit)**, the caller waits at most the specified duration; that wait time must still fit inside the overall deadline. With virtual threads, waiting can yield the carrier when supported by the runtime, but waiting virtual threads still consume memory and state.

Permits must be released in **finally** so they do not leak if downstream throws an exception or the thread is interrupted. Only call release after acquiring successfully.

## 5. Building bounded queues with ThreadPoolExecutor

For work needing fixed workers—such as CPU-bound processing or a pipeline with a controlled worker count—you can use **ThreadPoolExecutor** with **ArrayBlockingQueue**. A bounded queue causes the executor to reject new tasks once both workers and the queue are full.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

class BoundedWorkQueue implements AutoCloseable {
    private final ThreadPoolExecutor executor;

    BoundedWorkQueue() {
        ThreadFactory factory = Thread.ofPlatform()
                .name("report-worker-", 0)
                .factory();

        executor = new ThreadPoolExecutor(
                8,
                8,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(64),
                factory,
                new ThreadPoolExecutor.AbortPolicy()
        );
    }

    boolean submit(Runnable task) {
        try {
            executor.execute(task);
            return true;
        } catch (RejectedExecutionException overloaded) {
            return false;
        }
    }

    @Override
    public void close() {
        executor.close();
    }
}
~~~

In this example, at most 8 tasks run concurrently and at most 64 tasks wait in the queue. When both limits are reached, **AbortPolicy** throws RejectedExecutionException immediately from execute(). The ingress layer can convert this into an overload response instead of accepting more work.

The numbers 8 and 64 are only examples. Worker count must fit the workload type and resources; queue capacity must fit the wait-time budget. For CPU-bound tasks, worker counts are normally tuned around CPU capacity. For I/O-bound tasks, evaluate wait times and downstream limits rather than core counts alone.

The executor in the example should be closed along with the application lifecycle. Because Java 21 supports ExecutorService in try-with-resources, callers can manage BoundedWorkQueue with try-with-resources; close() waits for accepted tasks to complete. Do not create a new executor per request.

## 6. Choosing a RejectedExecutionHandler intentionally

When an executor is full, the rejection policy decides what happens to new tasks:

| Policy | Behavior | Considerations |
|---|---|---|
| **AbortPolicy** | Throws RejectedExecutionException | Caller knows immediately the task was not accepted; good for mapping to overload responses |
| **CallerRunsPolicy** | Calling thread runs the task if executor is not shut down | Exerts backpressure on caller, but can block request threads or event loops |
| **DiscardPolicy** | Drops the new task without reporting an error | Only suitable when losing tasks is acceptable and tracked via separate metrics |
| **DiscardOldestPolicy** | Drops the head of the queue and retries submitting the new task | Can drop older work; requires explicit business rules |

At an HTTP or event-loop boundary, **CallerRunsPolicy** can cause request-receiving threads to execute blocking work, degrading latency for many other requests. If the caller is an event-loop thread, this can stall the entire loop.

For requests requiring explicit responses, AbortPolicy is usually easier to control: acceptance or rejection is an explicit decision. If tasks can be dropped, record the drop count and ensure callers do not assume the work was accepted.

## 7. Combining virtual threads with admission control

Virtual threads suit I/O-bound tasks because they can wait on blocking I/O without holding a platform thread per request. However, **Executors.newVirtualThreadPerTaskExecutor()** creates a virtual thread per task and does not bound waiting tasks.

Do not create a small pool to reuse virtual threads. Limit tasks entering scarce resources using Semaphores, connection pools, or rate limiters:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

class VirtualTaskIngress implements AutoCloseable {
    private final Semaphore databaseSlots = new Semaphore(30);
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    boolean submit(String customerId) {
        if (!databaseSlots.tryAcquire()) {
            return false;
        }

        try {
            executor.execute(() -> {
                try {
                    loadCustomerFromDatabase(customerId);
                } finally {
                    databaseSlots.release();
                }
            });
            return true;
        } catch (RejectedExecutionException submissionFailure) {
            databaseSlots.release();
            throw submissionFailure;
        }
    }

    private void loadCustomerFromDatabase(String customerId) {
        // Perform blocking database operation.
    }

    @Override
    public void close() {
        executor.close();
    }
}
~~~

This example acquires a permit before submitting so it rejects immediately once the database already has 30 operations running or entering the protected region. If submission fails, the catch block returns the permit. When the task starts and completes, finally releases the permit.

In real applications, handle the case where a task is canceled after submission but before starting: its in-task finally has not run yet. If the API allows canceling queued tasks, design permit ownership and task state so the permit is released exactly once when the task completes, is canceled before running, or is rejected. Never call release from multiple completion paths without an exactly-once guarantee.

The Semaphore in this example bounds work accepted for the dependency, yet a per-task executor could still spawn many virtual threads for other work. Combine limits at each resource's ingress with a limit on total requests held by the server.

The Semaphore here is scoped to one application instance. With 5 replicas each holding 30 permits, total concurrent calls can reach roughly 150. If downstream has a cluster-wide quota, partition the budget across replicas or enforce centralized limiting at the gateway/target service; do not assume a local semaphore automatically creates a system-wide quota.

## 8. Avoid unbounded waiters in front of a Semaphore

The following code limits tasks that have acquired a permit, but allows arbitrary virtual threads to wait for a permit indefinitely:

~~~java
slots.acquire();
try {
    callDownstream();
} finally {
    slots.release();
}
~~~

If requests keep arriving while downstream is slow, the number of virtual threads waiting on acquire can grow unboundedly. For real backpressure, choose one of these approaches:

- Use **tryAcquire()** to reject immediately when capacity is exhausted.
- Use **tryAcquire(timeout, unit)** with a short wait time within the request deadline.
- Limit concurrent requests accepted by the server before spawning tasks.
- Place work in a bounded queue and reject when full.
- For message brokers, reduce consumed message count or in-flight message count to match processing capacity.

Do not turn a semaphore into an unbounded queue just because each waiter is a virtual thread. Virtual threads lower platform-thread cost, but every waiter still retains state, continuation stacks, and request data.

## 9. Returning overload responses and retry guidance

When work cannot be accepted, the HTTP layer should return results reflecting the exact cause:

| Situation | Common response |
|---|---|
| Client exceeds own quota or rate limit | **429 Too Many Requests** |
| Service temporarily out of shared capacity | **503 Service Unavailable** |
| Malformed or invalid request | Appropriate 4xx for input error; do not mask validation with overload |

If a suitable retry window is known, the server can include **Retry-After**. Clients should use backoff and jitter while respecting overall deadlines. Do not retry continuously right after receiving 429/503, as that increases load at the exact moment the system is overloaded.

For write operations, retries require idempotency or idempotency keys. A timeout or connection error does not prove the server did not execute the operation; the request may have been processed while the response was lost.

If work cannot be lost and senders require acceptance confirmation, persist messages durably to a broker or durable queue before returning accepted. ThreadPoolExecutor's in-memory queue is not durable storage: process termination loses queued tasks.

## 10. Monitoring backpressure signals

To verify limits are working properly, monitor:

| Metric | What to watch |
|---|---|
| In-flight tasks | Tasks currently holding capacity |
| Available semaphore permits | Utilization of concurrency limit |
| Queue size and remaining capacity | Backlog and remaining headroom |
| Queue wait time | How long requests wait before starting |
| Rejected submissions | Tasks rejected due to exhausted capacity |
| 429/503 response rate | Overload as observed by clients |
| Downstream latency and error rate | Whether the protected service is improving |
| Timeouts and cancellations | Work exceeding deadlines or canceled by clients |
| Heap and live virtual threads | Whether queues/waiters are retaining excessive state |

Monitor both counts and wait times. Queue size can look low at sampling instants while queue wait time remains high if workers are blocked for long periods. Metric labels should have bounded cardinality; use structured logs or traces for per-request detail.

## 11. Process for choosing initial limits

1. Identify the resource to protect: database connections, HTTP quota, CPU workers, broker, or a critical resource region.
2. Measure steady-state throughput and p95/p99 latency of the resource under representative workloads.
3. Choose a concurrency limit that does not exceed verified capacity, with headroom for fluctuations.
4. Set queue capacity from the wait budget; do not hold requests longer than their useful deadline.
5. Choose an overload policy: reject immediately, wait briefly, slow down consumers, or degrade less critical features.
6. Test load above threshold to verify queues do not grow unboundedly and clients receive proper responses.
7. Verify retries do not amplify traffic and capacity is released when tasks fail, time out, or are canceled.

Limits must be tuned per dependency. A semaphore protecting a database should not automatically be shared with an external HTTP service if the two have different capacities and latencies.

## 12. Backpressure at ingress checklist

- [ ] Limit the number of concurrently accepted requests or tasks.
- [ ] Every in-memory queue has a finite capacity.
- [ ] Do not use unbounded queues to hide a slow downstream.
- [ ] Choose Semaphore for in-flight limits and a rate limiter for rate limits.
- [ ] Release permits in finally and handle submission failures or pre-execution cancellation properly.
- [ ] Choose a suitable RejectedExecutionHandler; avoid accidentally running blocking work on event loops.
- [ ] With virtual threads, avoid creating unbounded waiters on permits.
- [ ] Map overload to 429 or 503 according to cause.
- [ ] Client retries include backoff, jitter, deadlines, and idempotency where needed.
- [ ] Monitor queue age, wait time, rejections, in-flight counts, and downstream latency.
- [ ] Load test beyond thresholds to confirm controlled rejection.

## References

- [Java SE 21 API: Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 21 API: ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE 21 API: ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html)
- [Java SE 21 API: RejectedExecutionHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html)
- [Java SE 21 API: Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
