# Limiting Queues, Memory, and Pending Requests

A Java application can create very many threads or virtual threads, but that does not give the CPU, heap, connection pools, remote services, or network bandwidth infinite capacity. When request arrival rate exceeds processing rate, work accumulates in queues, retaining request bodies and associated objects, driving up latency, and eventually risking memory exhaustion.

Concurrency limits must be designed across multiple layers: accepted requests, running tasks, queue sizes, per-request data volume, and concurrent calls to finite resources. This article presents how to apply those limits in Java 21 applications, covering both platform-thread and virtual-thread applications.

## 1. Why are concurrency limits necessary?

Suppose a service receives 500 requests per second but only completes 300 requests per second under peak load. If it keeps accepting all requests without limits, pending requests grow over time. Each request can retain:

- The request object, headers, authentication context, and tracing metadata.
- Bodies already read into the heap or direct buffers.
- Tasks, lambdas, `Future` instances, and data captured in closures.
- Scratch memory, response buffers, and resources allocated before execution.
- A slot in a connection pool or a thread waiting on another resource.

An unbounded queue can turn a brief traffic spike into prolonged overload. As heap usage grows, garbage collection runs more frequently; rising latency keeps requests alive longer; meanwhile new requests keep arriving. This feedback loop degrades the system rapidly.

The goal of concurrency limits is to keep in-flight and pending work within a range the system can handle, while responding early when no more capacity remains.

## 2. Distinguishing types of limits

Do not use a single number to represent every limit. Each limit protects a different kind of resource:

| Limit | What is being bounded? | Common mechanism |
|---|---|---|
| Accepted (in-flight) requests | Total accepted requests not yet completed | Semaphore, admission control at ingress/server |
| Running tasks | Workers executing simultaneously | `ThreadPoolExecutor` with core/max pool size |
| Queued tasks | Accepted work not yet picked up by a worker | Bounded `BlockingQueue` |
| Dependency operations | Concurrent load on databases, APIs, or other services | Semaphore, bounded connection pool |
| Request rate | Requests per unit of time | Rate limiter or quota |
| Data size | Maximum memory for bodies, files, messages, or responses | Payload caps, streaming, bounded buffers |
| Wait time | Time a request may stay in a queue or wait on a dependency | Deadlines, timeouts, and cancellation |

Limiting concurrent requests differs from limiting request rate. A rate limit might permit 100 requests per second yet fail to prevent all 100 from piling up inside a slow service simultaneously. Conversely, a semaphore capping active requests at 20 can still allow thousands of requests per minute if each finishes quickly.

A system typically needs both: a rate limit to control incoming traffic and a concurrency limit to protect resources in active use.

## 3. Using bounded queues instead of unbounded queues

`ThreadPoolExecutor` lets you configure worker counts and a `BlockingQueue` holding waiting tasks. Using a bounded queue gives the system a clear point to reject new work once capacity is reached.

Example creating a pool with up to 8 workers and a queue of at most 200 tasks:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Key parameters:

- `corePoolSize = 4`: core worker count.
- `maximumPoolSize = 8`: maximum workers when the queue is full and the pool needs to expand.
- `keepAliveTime = 30 seconds`: how long excess workers above core wait for new tasks before being reclaimed.
- `ArrayBlockingQueue<>(200)`: at most 200 waiting tasks.
- `AbortPolicy`: rejects new tasks with `RejectedExecutionException` when the executor cannot accept more.

With `ThreadPoolExecutor`, as tasks are submitted, the executor normally creates workers up to core size first. After that, it prefers placing tasks into the queue. Only when the queue is full does it create extra workers up to `maximumPoolSize`. If both queue and pool reach their limits, the rejection policy takes effect.

Common queue choices:

- `ArrayBlockingQueue<>(capacity)`: bounded array-backed queue with fixed capacity; suitable when you want an explicit bound.
- `LinkedBlockingQueue<>(capacity)`: linked queue bounded when capacity is passed; the no-arg constructor uses a very large bound (`Integer.MAX_VALUE`) and is effectively treated as unbounded in practice.
- `SynchronousQueue`: stores no elements; each handoff requires a consumer ready to receive directly. It fits certain direct-handoff models, but provides no waiting queue.

At the `BlockingQueue` level, `offer()` returns `false` if unable to insert immediately, `put()` waits until space opens, and `add()` throws an exception if insertion fails. Choose blocking insertion only when producers are bounded and timeouts/cancellation exist; if many request threads call `put()` indefinitely, the queue has simply moved into a set of blocked threads still holding memory.

### Handling a full queue

With `AbortPolicy`, callers can translate rejections into overload responses at the HTTP or messaging layer:

```java
try {
    executor.execute(() -> processRequest(request));
} catch (java.util.concurrent.RejectedExecutionException e) {
    // Example at HTTP layer: return 503 Service Unavailable.
    rejectAsOverloaded(request);
}
```

Do not catch `RejectedExecutionException` and silently ignore it. The caller needs to know the task was not accepted so it can respond, record metrics, or retry under a bounded policy.

### Common rejection policies

| Policy | Behavior | When to consider |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | When callers should actively reject or handle overload |
| `CallerRunsPolicy` | Runs the task on the thread calling `execute`, if the executor is not shut down | Provides simple producer backpressure; ensure the calling thread can safely run the task |
| `DiscardPolicy` | Drops the new task without reporting an error | Only suitable when dropping tasks is acceptable to business logic and separately observed |
| `DiscardOldestPolicy` | Drops the head of the queue and retries submitting the new task | Use cautiously; can discard older waiting work and disrupt ordering/business rules |

`CallerRunsPolicy` can slow down producers because the submitting thread itself executes the task. That is a form of backpressure, but unsuitable if the calling thread is an event loop, request dispatcher, or thread needing fast response. For HTTP systems, `AbortPolicy` followed by explicit overload status codes is usually easier to control.

## 4. Watch out for executor factories with unbounded queues

Several convenient `Executors` factories have behaviors that must be understood before using under uncontrolled load:

| Factory | Characteristics | Risk as load grows |
|---|---|---|
| `newFixedThreadPool(n)` | Fixed worker count, uses a shared unbounded queue | Waiting tasks can accumulate and retain unbounded memory |
| `newSingleThreadExecutor()` | Single sequential worker, unbounded queue | One slow task backs up all subsequent tasks |
| `newCachedThreadPool()` | Can create new platform threads when no worker is idle, direct handoff | Platform thread count can grow very large under load |
| `newVirtualThreadPerTaskExecutor()` | Creates one virtual thread per task | Lower thread cost, but held tasks and retained data can still grow unboundedly |

`newFixedThreadPool` does not automatically create backpressure just because worker count is fixed; its default queue has unbounded capacity. If you need a bounded queue, configure `ThreadPoolExecutor` directly or apply an equivalent admission control mechanism.

`newVirtualThreadPerTaskExecutor()` is not a request limiter either. Virtual threads reduce the cost of waiting, yet each task still holds its request, context, buffers, and possibly external resources. Limits on accepted requests and dependency calls remain necessary.

## 5. Limiting active requests with Semaphore

`Semaphore` can cap the number of tasks concurrently entering a processing section. For instance, allowing at most 40 requests to execute a resource-intensive job simultaneously:

```java
import java.util.concurrent.Semaphore;

final class RequestAdmission {
    private final Semaphore permits = new Semaphore(40);

    boolean tryProcess(Request request) {
        if (!permits.tryAcquire()) {
            return false; // No slots left; caller can return 503.
        }

        try {
            process(request);
            return true;
        } finally {
            permits.release();
        }
    }

    private void process(Request request) {
        // Process request.
    }
}
```

`tryAcquire()` does not wait for a permit. When slots are full, callers can reject immediately instead of building another queue of threads waiting on the semaphore. `release()` must sit in `finally` so permits are not lost if processing throws an exception.

If a short wait is desired, `tryAcquire(timeout, unit)` can be used. However, callers waiting on a permit still consume threads, request contexts, and memory. Use bounded waiting only when upstream layers already cap caller counts and the timeout fits within the overall request deadline.

### Separate limits per dependency

One request may call multiple services. Do not share one semaphore across all of them if each dependency has different capacity:

```java
private final Semaphore databaseSlots = new Semaphore(30);
private final Semaphore paymentApiSlots = new Semaphore(10);
private final Semaphore searchApiSlots = new Semaphore(50);
```

Each semaphore protects a distinct resource. When calling a dependency, acquire a permit before starting the operation and release it in `finally` afterward. If no permit is available, reject, defer with a bound, or fall back per business rules.

Do not hold a permit longer than the resource is actually in use. For example, if a semaphore only guards database queries, release it right after querying and reading results; do not hold it during unrelated CPU processing.

Semaphores in these examples are limits within a single JVM. If the service runs across 5 instances and each has 30 permits, total concurrent operations can reach 150. If a dependency requires a cluster-wide limit, coordinate at a shared layer such as a gateway, distributed limiter, or the connection pool/target service itself; never mistake local limits for system-wide limits.

## 6. Combining virtual threads with resource limits

Virtual threads suit many blocking tasks because large numbers can be created at lower cost than platform threads. However, do not use virtual thread count as a load limit. Limit requests at ingress and limit each resource inside tasks.

For example, an executor creates a virtual thread per task, while allowing at most 30 database operations to run concurrently:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

final class OrderService {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();
    private final Semaphore databaseSlots = new Semaphore(30);

    void submit(Order order) {
        executor.submit(() -> {
            if (!databaseSlots.tryAcquire()) {
                rejectDatabaseOverload(order);
                return;
            }

            try {
                saveOrder(order);
            } finally {
                databaseSlots.release();
            }
        });
    }

    void close() {
        executor.close();
    }

    private void saveOrder(Order order) {
        // Persist data to the database.
    }

    private void rejectDatabaseOverload(Order order) {
        // Route to appropriate overload response or fallback.
    }
}
```

The example above illustrates a database limit, but `submit()` itself can still spawn very many virtual threads if called unboundedly. In HTTP applications, add a separate admission limit at the request-receiving layer or a bounded queue before submission. If you must reject before creating a task, acquire the admission permit on the caller, transfer ownership of the permit to the task, and ensure the permit is released if submission fails.

Do not create pools to reuse virtual threads; the standard model is creating a virtual thread per task. Limit what tasks consume—such as database connections, API quotas, in-flight requests, and body memory.

## 7. Queues are also a memory budget

Limiting task count alone is insufficient if each task holds a very large payload. Estimate the memory a queue can retain:

\[
M_{queue} \approx Q \times B_{avg}
\]

Where:

- `Q` is the maximum number of tasks in the queue.
- `B_avg` is the average memory retained per queued task, including request body, objects, closures, and related context.

For instance, if each request retains an average of 256 KiB of data and the queue holds 1,000 requests, payloads alone can retain around 250 MiB, before counting object overhead, buffers, running tasks, responses, and other data.

Therefore, pair concurrency limits with:

- Maximum request body sizes.
- File upload size limits and concurrent upload caps.
- Message/batch size caps when processing queues.
- Bounds on response buffers and decompressed data kept on the heap.
- Open connection limits and waiting connection counts in pools.
- Maximum duration a request is allowed to sit in a queue.

When possible, use streaming to process data incrementally instead of buffering entire bodies in memory. Streaming also requires limits on active streams and per-stream buffers; it does not make memory free.

## 8. Using Little's Law to estimate concurrency

In a stable system with finite averages, Little's Law describes the relationship between average items in the system, throughput, and the average time an item spends in the system:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of requests in the system.
- `λ`: average throughput, in requests per second.
- `W`: average time a request spends in the system, in seconds.

For example, a service completes an average of 120 requests/second and each request spends an average of 0.25 seconds in the system:

\[
L = 120 \times 0.25 = 30
\]

Thus, there are roughly 30 requests in the system on average. When examining queue wait time alone, use the corresponding form:

\[
L_q = \lambda \times W_q
\]

With a throughput of 120 requests/second and an average queue wait time of 0.1 seconds, the queue holds about 12 requests on average.

Little's Law helps estimate concurrency from observed numbers, but does not by itself specify optimal queue capacity or safe maximum load. Measure high-percentile latency, processing times, burst traffic, memory consumption, and dependency limits to pick thresholds. Never use average throughput as an excuse to configure huge queues.

## 9. Deadlines, timeouts, and expired requests

A request can sit in a queue so long that by the time a worker starts processing it, the result is no longer useful. For example, the client may have closed the connection or the request deadline may have expired.

Use an overall request deadline and allocate time budgets across stages:

```text
Overall request deadline
  ├── Admission/queue wait time
  ├── Internal processing time
  ├── Database wait time
  └── Remote service call time
```

Do not set overly long independent timeouts per dependency such that total time exceeds the request deadline. Propagate remaining time down to lower layers; if a request has already expired, drop or cancel the work safely.

With `Future`, you can use `get(timeout, unit)` to limit how long to wait for a result and `cancel(true)` to request task cancellation. However, cancellation remains cooperative: tasks and I/O APIs must respond to interruption or provide separate resource-closing mechanisms.

Do not use timeouts as a substitute for concurrency limits. Timeouts limit how long work is held; semaphores and bounded queues limit how much work is accepted or executed concurrently. Stable systems normally need both.

## 10. Backpressure and choosing overload responses

Backpressure slows down or rejects producers when consumers cannot process additional work. When queues are full or permits run out, common policies include:

| Policy | Behavior | When appropriate |
|---|---|---|
| Reject fast | Reject immediately, e.g., HTTP 503 or 429 per API semantics | Callers can retry later or surface an error |
| Wait briefly | Wait a short duration for a slot | Caller count is bounded and sufficient deadline remains |
| Caller-runs | Producer executes the task itself | Producer is a worker able to absorb load and running the task won't stall an event loop |
| Load shedding | Drop non-essential tasks or stale data | Priorities and business consequences are clearly defined |
| Durable queuing | Write messages to a broker for later processing | Must survive process restarts and higher latency is acceptable |

When returning 429 for client quota/rate-limit breaches or 503 for temporary capacity shortages, provide `Retry-After` when appropriate. Clients should retry with exponential backoff and jitter; immediate retries from all clients can create a new surge right when the system is overloaded.

Do not automatically retry every rejected request. Verify whether the operation is idempotent, whether an idempotency key is present, and whether the client's deadline is still valid.

## 11. Monitoring limits in production

To verify limits are appropriate, observe work counts, wait times, and rejection outcomes. Useful metrics include:

| Metric | Signals to watch |
|---|---|
| Active workers / active requests | Current usage and ratio against the limit |
| Queue depth | Queue growing steadily or frequently hitting capacity |
| Queue wait time | Time tasks spend waiting before starting |
| Task/service duration | Slow dependencies holding workers or permits for long periods |
| Rejected tasks/requests | Rejection count and ratio against total requests |
| Semaphore permits available | Which resource frequently runs out of slots |
| Heap usage and allocation rate | Queues or payloads retaining excessive memory |
| Timeouts/cancellations | Requests hitting deadlines or tasks canceled |
| Connection pool pending/acquired | Pressure on databases or external services |

In particular, distinguish brief high queue depth from bursts versus continuously rising queues. A queue repeatedly hitting its limit indicates consumers cannot keep up with producers or limits are misconfigured; raising capacity merely delays overload and can worsen latency.

## 12. Example combining bounded queue and rejection handling

Here is a platform-thread executor pattern with a bounded queue. The executor is closed when the owning component ends its lifecycle:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class ImageProcessor implements AutoCloseable {
    private final ThreadPoolExecutor executor = new ThreadPoolExecutor(
            4,
            8,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
    );

    boolean submit(ImageJob job) {
        try {
            executor.execute(() -> process(job));
            return true;
        } catch (RejectedExecutionException e) {
            return false;
        }
    }

    private void process(ImageJob job) {
        // Process image; cap image size and buffers separately.
    }

    @Override
    public void close() {
        executor.close();
    }
}
```

The caller receives `false` when the executor rejects a task and can return an overload response. In real applications, record rejection metrics and define the right response per job type. `close()` waits for accepted tasks to finish; the owning component should invoke it during proper shutdown, not after every request.

## 13. Concurrency limit design checklist

- [ ] Limit in-flight requests at the request-receiving layer.
- [ ] Limit active workers or running tasks appropriately for the workload.
- [ ] Queues have finite capacity and an explicit rejection policy.
- [ ] Understand the default queue used by any executor factory in use.
- [ ] Use semaphores or separate limits for databases, external APIs, and finite resources.
- [ ] Cap payload sizes, file uploads, batch sizes, and buffers.
- [ ] Estimate the memory that queues and active requests can retain.
- [ ] Enforce deadlines/timeouts for queue wait times and dependency calls.
- [ ] Do not assume virtual threads automatically bound requests or resources.
- [ ] Have backpressure/rejection and a safe retry policy.
- [ ] Monitor queue depth, queue wait, active count, rejections, memory, and timeouts.
- [ ] Test normal load, bursts, and sustained overload to verify limits.

## References

- [ThreadPoolExecutor — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): pool sizing, work queues, rejection handlers, and task rejection policies.
- [BlockingQueue — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingQueue.html): bounded/unbounded queues and insert, wait, and reject methods.
- [Executors — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): executor factories, fixed/cached pools, and virtual-thread-per-task executors.
- [Semaphore — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): permit limits and resource access coordination.
- [ExecutorService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): executor lifecycle, task submission, and shutdown management.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444): the virtual threads model and guidance on limiting resources rather than pooling virtual threads.
