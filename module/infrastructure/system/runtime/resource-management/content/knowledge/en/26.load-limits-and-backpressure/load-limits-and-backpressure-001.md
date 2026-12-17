# Rate limit, concurrency limit, and bounded queue

A service can become overloaded even when every individual request is valid. When the incoming request rate exceeds processing capacity, waiting work grows, threads and connections are held longer, the heap retains additional payloads and callbacks, and rising latency causes many callers to time out and retry. If the system continues accepting every request, the queue can swell until the JVM or a dependency runs out of resources.

Three fundamental mechanisms help control load:

- **Rate limit:** limits the number or cost of work accepted within a time interval.
- **Concurrency limit:** limits the number of tasks executing simultaneously.
- **Bounded queue:** limits the number of tasks allowed to wait before execution.

These three limits protect different parts of the system. A rate limit controls the arrival rate; a concurrency limit controls the number of resources currently occupied; a bounded queue limits the amount of work and memory held when incoming load exceeds instantaneous processing capacity. Byte budgets, deadlines, backpressure, and load shedding are also needed to protect against both large payloads and slow dependencies.

Within the scope of **RUNTIME_RESOURCE_MANAGEMENT**, this lesson connects these limits to CPU, heap/off-heap memory, threads, sockets, connection pools, and queues. The goal is to sustain useful throughput while keeping latency and resource usage within budget.

## Learning objectives

After this lesson, learners will be able to:

- Distinguish between rate limit, concurrency limit, and queue capacity.
- Choose between fixed window, sliding window, token bucket, or leaky bucket.
- Design quotas by service, tenant, user, and dependency.
- Limit running tasks using a semaphore or bulkhead.
- Use a bounded executor instead of an unbounded queue.
- Calculate queue capacity from throughput and latency budgets.
- Choose a policy when a queue is full and understand the risks of each rejection policy.
- Propagate backpressure across HTTP, reactive streams, message brokers, and worker pools.
- Apply deadlines, timeouts, retry budgets, and load shedding.
- Tune limits according to downstream capacity and resource budgets.
- Understand the limitations of virtual threads and adaptive concurrency.
- Monitor rejections, queue wait, in-flight work, heap, and dependency pools.

## 1. Three layers of limits

Imagine an API that receives requests, submits work to a worker pool, and calls a database:

~~~mermaid
flowchart TD
    A["Incoming request"] --> B["Rate limiter"]
    B -->|Quota exceeded| X["Reject early"]
    B -->|Allowed| C["Bounded admission queue"]
    C -->|Queue full| Z["Backpressure / load shedding"]
    C -->|Space available| D["Worker ready"]
    D --> E["Acquire concurrency permit"]
    E -->|No permits left| Y["Wait with deadline or reject"]
    E -->|Permit acquired| F["Execute operation"]
    F --> G["Downstream bulkhead"]
    G --> H["Database / HTTP service"]
    H --> I["Complete, release permit"]
~~~

The rate limiter decides whether a request is admitted into the system. The queue holds a bounded amount of waiting work. A worker only acquires a concurrency permit when it starts executing the operation; it does not hold a permit while the task is still sitting in the queue. When the queue is full, the system must signal overload or propagate backpressure to the caller.

### 1.1. Four budgets to track

| Budget | Unit | Protects |
|---|---|---|
| Rate | Requests/second, operations/second, or cost units/second | CPU, downstream throughput, and quota |
| Concurrency | Number of running operations | Threads, sockets, connections, CPU, and dependencies |
| Queue | Number of waiting tasks | Heap, latency, and callbacks/tasks holding references |
| Memory/bytes | Bytes currently retained or in transit | Heap, direct memory, network buffers, and container memory |

One limit does not replace another. For example, 100 requests/second can still overload a service if each request takes 30 seconds and holds a connection. Conversely, a concurrency of 10 can still serve millions of requests/hour if processing is very fast.

### 1.2. Overload is an imbalance between arrival and service rate

Let:

- \(\lambda\): rate of incoming work, in operations/second.
- \(\mu\): rate at which the system can complete work, in operations/second.
- \(L_q\): number of waiting tasks.

If \(\lambda > \mu\) for a sustained period, the queue will grow. No finite queue capacity can turn overload exceeding capacity into stability; a queue only absorbs short bursts.

When the queue reaches its limit, the system must reject, slow down the producer, or reduce newly accepted work. Waiting indefinitely only turns overload into latency and memory retention.

## 2. Rate limit

Rate limiting controls the rate at which work is accepted. It is commonly used for API quotas, tenant quotas, login attempts, sending emails, calling paid services, or CPU-intensive operations.

### 2.1. Fixed window counter

Fixed window divides time into fixed intervals, for example allowing 600 requests per minute. The counter resets when moving to a new window.

Advantages:

- Easy to implement and explain.
- Minimal state.
- Suitable for simple per-minute/hour/day quotas.

The drawback is boundary bursts. A client can send 600 requests at the end of one minute and 600 requests right at the start of the next minute, generating nearly 1,200 requests in a very short span.

### 2.2. Sliding window log

Stores the timestamp of each request and removes timestamps older than the current window. This accurately limits the number of requests in any sliding window.

The drawback is per-request state storage; memory and update operations grow with traffic volume. It is suitable when high accuracy is required and volume is moderate.

### 2.3. Sliding window counter

Combines the counters of the current window and previous window, estimating the number of requests in the sliding window using time weights. This reduces state compared to a sliding log and reduces boundary bursts compared to a fixed window.

This is an approximation; you need to understand its accuracy and atomic update mechanism if deployed in a distributed manner.

### 2.4. Token bucket

Token bucket allows bounded bursts. A bucket has a capacity of B tokens and is refilled at a rate of r tokens/second. Each request consumes one or more tokens according to its cost.

- If enough tokens are available, the request is accepted.
- If tokens are insufficient, the request is rejected or waits until a deadline.
- If the bucket is full, added tokens are discarded.

Token bucket controls the average rate and caps maximum burst using bucket capacity. It is a common choice for API rate limiting.

Example: a capacity of 100 tokens with a refill of 20 tokens/second allows a burst of up to 100 operations after an idle period, then sustains an average of 20 operations/second.

~~~java
final class TokenBucket {
    private final double capacity;
    private final double tokensPerNano;
    private double tokens;
    private long lastRefillNanos;

    TokenBucket(double capacity, double tokensPerSecond) {
        if (capacity <= 0 || tokensPerSecond <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }
        this.capacity = capacity;
        this.tokensPerNano = tokensPerSecond / 1_000_000_000.0;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    synchronized boolean tryAcquire(double cost) {
        if (cost <= 0 || cost > capacity) {
            throw new IllegalArgumentException("Invalid request cost");
        }

        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastRefillNanos);
        tokens = Math.min(capacity, tokens + elapsed * tokensPerNano);
        lastRefillNanos = now;

        if (tokens < cost) {
            return false;
        }

        tokens -= cost;
        return true;
    }
}
~~~

This is an in-JVM limiter. It uses a monotonic clock to measure elapsed time and `synchronized` to protect state. Do not create a bucket per request; buckets must have controlled lifecycle and cardinality.

### 2.5. Leaky bucket

Leaky bucket emits work at a steadier rate. Requests can be queued and processed at a fixed rate. This smooths bursts but requires a finite queue capacity and a deadline for wait time.

If the queue is full, it must reject or propagate backpressure. A leaky bucket with an unbounded queue can still retain heap until the service runs out of memory.

### 2.6. Choosing an algorithm

| Algorithm | Burst | Accuracy | State/cost | Best suited for |
|---|---|---|---|---|
| Fixed window | Can be large at boundaries | Per fixed window | Low | Simple quotas |
| Sliding log | Bounded by sliding window | High | High per request | Precise limiting |
| Sliding counter | Smoothed | Approximate | Low-medium | High-volume APIs |
| Token bucket | Allows capped bursts | Average rate + burst | Low | API and dependency quotas |
| Leaky bucket | Smooths output | Steady emission rate | Queue + scheduler | Shaping workloads that can wait |

## 3. Rate limits by scope

An API often needs multiple layers of quotas:

- **Global:** protects the entire service or backend.
- **Per dependency:** protects the database, payment gateway, search service, or external API.
- **Per tenant/customer:** prevents a single tenant from consuming all capacity.
- **Per user/API key:** limits the behavior of a single caller.
- **Per operation class:** distinguishes reads, writes, exports, reports, or CPU-heavy tasks.

### 3.1. Hierarchical limits

A request may have to pass through multiple buckets:

1. Global service budget.
2. Tenant quota.
3. User quota.
4. Operation-specific budget.
5. Dependency rate budget.

If a downstream bucket rejects, tokens acquired from earlier buckets must not remain held. You can use reservation/rollback or design an atomic admission coordinator when quotas must be strictly consistent.

If buckets reside across different systems, rollback operations can also fail. Choose the check order to minimize wasted reservations and determine which quota levels are hard limits.

### 3.2. Cost-based rate limiting

Not all requests have equal cost. An endpoint returning 1 KB is lighter than an endpoint exporting 200 MB or querying multiple tables.

Assign cost units based on:

- CPU estimate.
- Number of rows/documents to read.
- Payload bytes.
- Number of downstream calls.
- Operation type or priority level.

For example, a metadata read request consumes 1 token, while a large report consumes 20 tokens. The cost model must be measured and updated according to the workload; do not assign weights based solely on intuition.

### 3.3. Multi-replica rate limit

A local token bucket on each replica does not create a global limit. If each replica is configured for 100 requests/second and the service has 10 replicas, the theoretical total can reach 1,000 requests/second.

Options:

- Divide the global quota into local quotas by replica count, accepting that unused quota may be wasted.
- Use a centralized/distributed atomic counter or token bucket.
- Use quota leases: grant each replica a batch of tokens for an interval, then replenish.
- Accept bounded overshoot and design the backend to withstand it.

A centralized limiter improves consistency but adds a network hop and a new dependency. There must be timeouts, fallbacks, and a policy when the limiter backend fails: fail-open, fail-closed, or a local emergency budget.

### 3.4. Fairness and tenant isolation

A global limit protects the service but does not prevent a large tenant from exhausting the quota. Combine per-tenant quotas, weighted fair queues, or reserved capacity for critical tenants.

Do not create an unbounded limiter object per user ID. Use a store with eviction/TTL, cap the number of keys, or enforce group-based quotas. Avoid letting caller-controlled keys cause unbounded cardinality growth.

## 4. Concurrency limit

Concurrency limiting caps the number of operations executing at any point in time. It is useful when each operation holds threads, sockets, database connections, native handles, or a significant amount of memory.

### 4.1. Semaphore

A semaphore has N permits; each operation acquires a permit before using the resource and releases it upon completion.

~~~java
Semaphore permits = new Semaphore(12);

Result execute(Request request) throws Exception {
    if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new OverloadedException("Concurrency limit reached");
    }

    try {
        return callDependency(request);
    } finally {
        permits.release();
    }
}
~~~

Using `tryAcquire` with a deadline avoids holding the request thread indefinitely. The permit must be released in `finally` across success, exception, and cancellation cleanup paths.

Do not release a permit immediately upon caller timeout if the background operation is still holding a connection or continuing to run. Permits are tied to the actual lifecycle of the operation, not just the HTTP request lifecycle.

### 4.2. Placing concurrency limits at the right resource boundary

Examples:

- Permits around database queries to limit concurrent queries.
- Permits around HTTP calls to limit requests to a dependency.
- Permits around CPU-heavy operations to limit tasks competing for CPU.
- Permits around large native allocations to limit total active allocations.

Do not hold a global permit while an operation waits on another resource longer than necessary if doing so reduces capacity for independent workloads. Place the permit around the section that actually consumes the resource being protected.

### 4.3. Per-dependency bulkheads

Bulkheads isolate the capacity of different dependencies or operation classes. If the payment service is slow, payment requests only occupy payment permits; they are not allowed to exhaust the worker/connection budget reserved for health checks or other data reads.

Each bulkhead needs:

- Max concurrent operations.
- Acquire timeout/deadline.
- Queue policy if waiting is allowed.
- Dedicated metrics.
- Clear cancellation/cleanup.

Do not put all dependencies behind a single global semaphore if their capacities and latencies differ.

### 4.4. Fair semaphores and fairness

Semaphores can use fair mode to prioritize threads waiting longer, but fairness can reduce throughput and does not solve per-tenant quotas. Request-level fairness typically requires a queue or scheduler with an explicit policy.

If requests have short deadlines, strict FIFO can cause short requests to get stuck behind long ones. You can group by priority/deadline, but you must avoid starvation and enforce per-group limits.

## 5. Bounded queue

Queues absorb short bursts between arrival rate and processing rate. Finite queue capacity ensures waiting tasks do not exceed memory and latency budgets.

### 5.1. Why are unbounded queues dangerous?

When the backend slows down, workers process fewer tasks than the incoming request rate. An unbounded queue continues accepting tasks, retaining:

- Request objects and payloads.
- `CompletableFuture` instances, callbacks, and tracing contexts.
- Sessions, security contexts, and metadata.
- Buffers, streams, and connection references.
- Timers, deadlines, and cancellation tokens.

Heap usage grows, GC runs more frequently, and queue wait latency lengthens. Requests may expire before a worker starts them, yet tasks remain in the queue unless evicted.

### 5.2. Bounded ThreadPoolExecutor

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());
~~~

This pool has at most 8 workers and 64 waiting tasks. When both workers and the queue are full, `AbortPolicy` throws `RejectedExecutionException` so the caller can handle overload.

Do not use an unbounded `LinkedBlockingQueue` without specifying a capacity for unbounded workloads. A virtually unbounded default queue can turn overload into heap exhaustion.

### 5.3. Sizing queue capacity from latency budgets

A large queue does not automatically increase throughput. It only allows longer waiting.

By Little's Law:

\[
L_q = \lambda W_q
\]

Where:

- \(L_q\): average number of waiting tasks.
- \(\lambda\): accepted throughput in steady state.
- \(W_q\): average wait time in the queue.

If a service can complete 200 tasks/second and the queue wait budget is 100 ms:

\[
Q \approx 200 \times 0.1 = 20
\]

20 tasks is a reference point for the average number of waiting tasks at steady load, not a mandatory hard cap. Actual capacity must be based on bursts, p95/p99 wait times, task size, and the number of tasks that have exceeded their deadline.

Another estimate: with C workers and average processing time S seconds, theoretical service capacity is roughly \(C/S\) tasks/second if there are no other bottlenecks. Queue capacity for latency budget Wq can start from:

\[
Q_{\max} \le \frac{C}{S} \times W_q
\]

Then verify with load tests and adjust according to the service time distribution rather than relying solely on the average.

### 5.4. Byte-bounded queues

A queue capacity of 100 tasks is insufficient if tasks have varying payload sizes. You must limit:

- Number of tasks.
- Total payload bytes.
- Total estimated retained bytes after deserialization.
- Number of open streams/buffers.
- Maximum time a task is allowed to wait.

For large payloads, use a weighted semaphore or byte budget. Reserve before accepting/enqueuing a task and release after all consumers have stopped holding the data.

## 6. Policies when the queue is full

A full queue signals that the system has exhausted its ability to absorb further bursts. The rejection policy decides where the pressure is pushed.

| Policy | Behavior | Risks/usage |
|---|---|---|
| Abort/reject | Reject immediately | Caller must handle 429/503 and retry with backoff |
| Caller runs | Submitting thread runs the task itself | Can propagate backpressure to producer; dangerous on event loop/callback threads |
| Block submitter | Wait for space in queue | Can hold request threads and cause thread starvation |
| Drop newest | Discard the incoming task | Only suitable for loss-tolerant data with clear policy |
| Drop oldest | Discard the oldest task | Can lose critical work or break ordering |
| Coalesce | Merge equivalent tasks | Suitable for refreshes/cache updates for the same key |
| Persist/defer | Write to a durable queue | Adds I/O and lifecycle; requires disk/broker capacity limits |

### 6.1. CallerRunsPolicy

`CallerRunsPolicy` executes the task on the thread calling `execute()`. It can slow down the producer and create natural backpressure.

Do not use indiscriminately on:

- Netty/event-loop threads.
- Critical servlet/container callback threads.
- RabbitMQ callback threads receiving deliveries.
- Threads holding locks or resources needed by other workers to make progress.

If a task runs synchronously on these threads, a slow operation can block the entire event loop or channel delivery.

In Java, `CallerRunsPolicy` also does not run tasks if the executor has been shut down; tasks can be silently skipped without throwing a rejection. If you need to guarantee the caller always knows a task was not accepted, use `AbortPolicy` or a custom rejection handler that checks shutdown state.

### 6.2. Do not use Discard silently

`DiscardPolicy` and `DiscardOldestPolicy` can drop tasks without the caller knowing. If dropping is allowed, determine which tasks are safe to lose, emit metrics, log in a controlled manner, and respond appropriately to the caller.

### 6.3. Rejection must clean up

If a task reserved a semaphore permit, byte budget, buffer, or lease before submission, rejection must release all reservations. Do not let a rejected task hold resources as if it were still running.

## 7. Backpressure

Backpressure slows down or stops the producer when the consumer runs out of capacity. The goal is to keep the system within stable limits rather than accepting everything and failing late.

### 7.1. Synchronous backpressure

For synchronous calls:

- Wait to acquire permits within a finite duration.
- Return 429 if the caller exceeds quota.
- Return 503 if the service/dependency is overloaded.
- Send `Retry-After` when a reasonable retry time can be provided.
- Do not hold request threads waiting on a queue indefinitely.

429 typically indicates the caller or tenant exceeded quota; 503 indicates the service temporarily lacks capacity. An API contract may specify differently, but it must be consistent so clients retry properly.

### 7.2. Asynchronous backpressure

With reactive streams, the consumer requests a number of items via demand. The publisher must not emit beyond the requested demand. When the consumer finishes processing, it requests more items.

~~~java
subscription.request(8);
~~~

This example requests up to 8 initial items. Upon finishing one item, the subscriber can request one more. Do not call `request(Long.MAX_VALUE)` if you want to maintain backpressure.

In an asynchronous pipeline, each operator may have its own prefetch/buffer. Total pending work must be accounted for across all stages, not just the first buffer.

### 7.3. Network backpressure

If the consumer does not read from the socket quickly, the OS receive buffer can fill up and the TCP window shrinks, slowing the sender. However, if the application still reads all data and pushes it into an unbounded queue, TCP backpressure no longer protects the application heap.

Only continue reading when downstream capacity is available or use bounded buffers/streaming. Distinguish kernel socket buffers from application buffers.

### 7.4. Message broker backpressure

RabbitMQ prefetch limits unacked deliveries; a Kafka consumer can pause partitions when in-flight records reach budget; an SQS consumer limits receive batches and visibility lifecycles. Each broker has its own semantics, but the common goal is not receiving more messages than the task and byte budgets can hold.

### 7.5. Backpressure must propagate across the entire pipeline

An API may have:

1. HTTP request queue.
2. Application executor queue.
3. Cache loader queue.
4. Database connection pool.
5. Downstream service queue.

If each layer has its own large queue, a request can wait in multiple places and total latency exceeds the deadline. Size queue budgets according to the end-to-end deadline, avoiding stacking multiple unbounded queues.

## 8. Deadlines and timeouts

Every request should have an overall deadline. Permit acquisition, queue wait, connection acquisition, and downstream calls must consume from the same time budget.

Example:

- Remaining request deadline is 300 ms.
- Expected max queue wait is 50 ms.
- Database connection acquisition max is 40 ms.
- Query and processing take the remaining time.

If a task sits in the queue so long that the deadline expires, drop the task before a worker starts it. Do not spend CPU/connections on work that no longer has value to the caller.

Use a monotonic clock to measure elapsed time within a process. When propagating deadlines across service boundaries, use protocol deadlines or remaining timeouts per contract; avoid comparing unsynchronized wall clocks without accounting for clock skew.

### 8.1. Queue timeout

Tasks should carry an enqueue timestamp/deadline. When a worker dequeues a task, it checks the remaining deadline:

- Enough time remaining: start processing.
- Deadline expired: mark expired, clean up reservations, and do not call dependencies.

The queue may need a mechanism to purge expired tasks or have workers skip expired ones. Only skip if dequeuing properly releases slot/byte reservations.

### 8.2. Acquire timeout is not operation timeout

Acquire timeout limits how long to wait for a permit/connection. Operation timeout limits the duration of the dependency call after acquisition succeeds. Configure them separately and pass the remaining deadline so the total does not exceed the SLO.

## 9. Retries and overload amplification

Retries can increase load right when the system is already overloaded. If 1,000 requests time out and each retries 3 times, the backend can receive up to 4,000 attempts for the same initial work.

Rules:

- Only retry transient errors and idempotent operations or operations with an idempotency key.
- Use exponential backoff and jitter.
- Cap retry attempts and total retry budget.
- Respect `Retry-After`.
- Do not retry once the deadline has expired.
- Do not hold a concurrency permit while sleeping during backoff.
- Place retries at one layer with clear ownership; avoid nested retries at every layer.

### 9.1. Retry budget

A retry budget limits the ratio or count of retry attempts relative to original requests over a time window. When the budget is exhausted, return an error instead of continuing to amplify load.

### 9.2. Circuit breakers and load shedding

Circuit breakers prevent calling a dependency repeatedly when errors/latency spike. Load shedding drops less critical work before the service runs out of resources.

You can prioritize:

- Health/control plane and critical requests.
- Paid traffic or tenants with reserved capacity.
- Simple reads over heavy exports/reports.
- Requests with sufficient deadline remaining over nearly expired ones.

Priority must include fairness or separate quotas so lower tiers do not suffer indefinite starvation.

## 10. Load limits for CPU and I/O

Not every operation needs the same concurrency.

### 10.1. CPU-bound

CPU-bound tasks use significant CPU during execution. Increasing workers beyond useful cores can increase context switching, cache misses, and latency.

Size CPU worker pools according to core count/CPU quota and measure CPU utilization, run queues, and throttling inside containers. Do not use one large pool for both CPU-heavy work and blocking I/O if one group can monopolize all workers.

### 10.2. I/O-bound

I/O-bound tasks typically wait on network or disk. You can have more concurrent operations than cores, but you must still bound sockets, connection pools, file descriptors, remote concurrency, and memory.

Do not set concurrency solely based on how many threads can be created. Dependency capacity is usually the tighter limit.

### 10.3. Connection pools are another concurrency limit

If a service has 20 database connections, 100 workers querying simultaneously will cause 80 workers to wait to acquire a connection. If queues/threads are unbounded, they hold heap and burn deadline while waiting.

Set application concurrency close to the actual capacity of the connection pool and other workloads sharing the pool. Use an acquire timeout shorter than the remaining deadline. Do not increase connection pool size if the database is already saturated.

### 10.4. Virtual threads do not eliminate resource limits

Virtual threads lower the cost of creating and parking threads in many blocking I/O workloads. However, they do not infinitely increase database connections, remote API capacity, heap, sockets, or CPU.

Use semaphores/bulkheads to limit operations to dependencies even when using virtual threads. Avoid creating millions of virtual threads that simultaneously retain payloads or wait on an unbounded queue.

## 11. Adaptive concurrency limits

Static limits are easy to operate but can be too low when the system has spare capacity or too high when a dependency degrades. Adaptive concurrency adjusts the number of concurrent operations based on latency/queue signals.

One approach:

- Track baseline latency and current latency.
- If latency increases persistently at high concurrency, decrease the limit.
- If latency is stable and headroom exists, slowly increase the limit.
- Bound min/max limits and rate of change.
- Do not overreact to a single spike.

### 11.1. AIMD

Additive Increase, Multiplicative Decrease:

- When the system is stable, increase the limit by small steps.
- When congestion is detected, multiply the limit by a factor less than 1.

For example, a limit of 20 increases to 21 after a stable interval; when latency crosses a threshold, it drops to 16. This is an illustration, not a default configuration.

### 11.2. Congestion signals

You can combine:

- p95/p99 latency rising relative to baseline.
- Increasing queue wait.
- Increasing timeouts/rejections.
- Increasing downstream pool wait.
- Increasing CPU throttling or GC pauses.
- Remote service returning 429/503.

Low CPU alone does not mean capacity remains; the service may be waiting on the database or network.

### 11.3. Adaptive limits still need a hard cap

Adaptive controllers can misbehave when metrics are noisy or dependencies shift. Always enforce a hard maximum based on connections, sockets, memory, and remote quotas. Adaptive limits must never exceed the hard cap.

## 12. Queue discipline and fairness

FIFO is simple but can cause head-of-line blocking if the task at the front waits very long. Priority queues help important tasks run earlier but can starve lower-priority tasks.

Options:

- FIFO for uniform workloads.
- Priority queues for groups with different criticality.
- Weighted fair queues for multiple tenants.
- Separate queues/bulkheads for workloads with different latency and resource profiles.
- Coalescing for mergeable tasks with the same key.

Every queue must remain bounded. If there are multiple queues, total capacity and worker budgets must be accounted for together.

### 12.1. Do not let one tenant monopolize the queue

Set per-tenant quotas, in-flight limits, and fair scheduling. If tenant A sends a large burst, tenant B still needs a guaranteed share of capacity.

### 12.2. Queues are not for long-term work storage

If work can wait for minutes/hours, use a durable broker or persistent workflow store with its own retention and quotas. In-memory executor queues are only for short waits and in-process deadlined work.

## 13. Admission control patterns

### 13.1. Reject fast

When no rate tokens or concurrency permits are available, reject immediately. Suitable for low-latency APIs where callers can retry with backoff.

### 13.2. Wait briefly

Wait for a permit for a short interval, bounded by the request deadline. If time runs out, reject. Do not use blocking waits on an event loop.

### 13.3. Queue bounded

Accept small bursts into a bounded queue. When full, reject or propagate backpressure.

### 13.4. Degrade

Return permitted cached/stale data, omit non-essential fields, reduce report quality, or switch to read-only mode if business rules allow.

### 13.5. Shed by priority

Drop heavy or less critical requests first. Dedicated metrics are needed to know which groups are shed and ensure fairness.

## 14. Example combining rate, concurrency, and queue

An API calling a reporting service can configure:

- Token bucket of 30 cost units/second per tenant.
- Global rate of 200 requests/second.
- Maximum 12 running reports.
- Queue of at most 24 waiting reports.
- Each report has a 2-second deadline.
- Maximum payload/input size of 1 MiB.

Admission flow:

1. Authenticate tenant and validate request size.
2. Check global and tenant rate quotas.
3. Check that remaining deadline is sufficient for queue + processing.
4. Reserve a finite queue slot. The concurrency permit is acquired only when the worker starts the operation, not while the task waits in the queue.
5. Submit to the bounded executor.
6. The worker checks the deadline again before calling dependencies.
7. Call downstream with its own bulkhead and timeout.
8. When the worker takes the task off the executor queue, the queue slot is freed to accept the next task. The worker only releases the concurrency permit and byte reservation after the operation finishes and no longer holds payloads/buffers.
9. If rejected, return 429 or 503 with an error code and `Retry-After` when appropriate.

Never hold a queue slot or concurrency permit if submission fails. If a request times out while queued, remove/cancel the task or have the worker skip it and clean up byte reservations; the queue slot must be freed when the task is removed from the queue.

## 15. Observability

Monitor every limit layer to locate bottlenecks:

| Metric | Meaning |
|---|---|
| Accepted/rejected rate | Rate of requests accepted and rejected |
| Tokens available | Remaining tokens per bucket |
| Rate limit decisions | Rejection counts by tenant/operation |
| Active concurrency | Currently running operations |
| Permit wait time | Time spent waiting for a concurrency permit |
| Queue depth/capacity | Waiting task count and limit |
| Queue wait p50/p95/p99 | Time tasks spend in the queue |
| Queue rejection count | Tasks rejected due to full queue |
| Task expiry count | Tasks expiring before execution |
| In-flight bytes | Total payloads/buffers currently held |
| Worker utilization | Worker usage level |
| Downstream pool active/pending | Connections in use and waiting callers |
| CPU, throttling, GC pause | Runtime/container pressure |
| Retry and circuit state | Load generated by retries and dependency state |
| Shed/degraded request count | Work dropped or degraded |

### 15.1. Signs the queue is too large

- Queue depth increases without throughput increasing.
- Queue wait accounts for most of end-to-end latency.
- Many tasks expire before running.
- Heap grows alongside queue depth.
- When the backend recovers, queue draining creates an additional burst.

### 15.2. Signs concurrency is too high

- Downstream pool wait increases.
- Remote services return 429/503 or latency spikes.
- High socket/file descriptor usage.
- CPU context switching or GC increases.
- Throughput does not increase despite more active workers.

### 15.3. Signs the rate limit is too low

- Rejections rise even though workers and dependencies still have headroom.
- Queues stay empty and worker utilization is low.
- Callers are throttled during normal traffic periods.

Tune based on load tests and SLOs, not simply by raising limits whenever rejections appear.

## 16. Testing overload and backpressure

Tests must prove the system maintains limits when the arrival rate exceeds service capacity.

Scenarios:

- Arrival below capacity: no abnormal rejections.
- Short burst exceeding rate: token bucket allows exactly the burst budget.
- Sustained overload: active concurrency does not exceed max.
- Queue full: controlled rejections, heap does not grow unbounded.
- Slow backend: permit wait and queue wait are bounded by deadlines.
- One tenant flooding: other tenants retain reserved/fair capacity.
- Task expires in queue: worker does not call dependencies for expired tasks.
- Executor rejection: semaphore and byte permits are returned.
- Caller cancellation: operation cleans up properly, does not release permits prematurely.
- Retry storm: retry budget and backoff prevent load amplification.
- Virtual threads: operations to dependencies stay within hard concurrency caps.
- Multi-replica: local quotas do not exceed global budgets beyond accepted tolerance.
- Shutdown: queued and running tasks are drained/cancelled according to deadline.

## 17. Common pitfalls

- **Rate limit only:** low request rates with slow operations still drive concurrency up.
- **Concurrency limit only:** unbounded waiting queues still retain heap.
- **Bounded queue only:** producers can keep pushing tasks and keep the queue permanently full.
- **Using large queues to increase throughput:** latency and memory rise while service rate stays unchanged.
- **Blocking acquire on an event loop:** blocks the entire event loop.
- **CallerRuns on callback threads:** slows down I/O reading or broker delivery.
- **No cleanup on rejection:** permits, buffers, or leases leak.
- **Releasing permits on caller timeout:** background operations still occupy resources.
- **Retrying every error:** overload gets amplified.
- **Treating local quotas as global quotas:** multiple replicas multiply total rate.
- **Unbounded limiter key cardinality:** the limiter itself becomes a memory leak.
- **Limiting task count only:** large payloads exceed byte budgets.
- **Assuming virtual threads need no concurrency limits:** downstreams remain finite.
- **Adaptive limits without hard caps:** controllers can exceed resource budgets.
- **No fairness:** one tenant monopolizes all workers/queues.
- **Not measuring queue wait:** looking only at queue depth misses latency.

## 18. Load limit design process

**1. Measure service capacity.** Determine steady throughput and p95/p99 latency while CPU, memory, and dependencies remain within SLO.

**2. Identify hard resource budgets.** Calculate workers, connections, sockets, file descriptors, heap/direct memory, and downstream quotas.

**3. Set concurrency limits.** Place them at resource boundaries and per dependency/operation class.

**4. Set rate limits.** Choose algorithms based on bursts, quota windows, and global/tenant/user scopes.

**5. Set queue capacity.** Calculate from sustainable throughput and queue wait budgets; keep queues short and bounded.

**6. Set byte budgets.** Limit waiting/processing payloads, buffers, and object graphs.

**7. Choose overload policies.** Reject, wait briefly, coalesce, degrade, or shed by priority.

**8. Propagate deadlines and backpressure.** Do not keep requests/tasks after deadlines expire; do not block event loops.

**9. Limit retries.** Backoff, jitter, retry budgets, and circuit breakers.

**10. Test bursts and sustained overload.** Verify limits are not exceeded and recovery does not trigger queue-drain storms.

**11. Monitor and tune.** Use queue wait, rejections, active concurrency, resource usage, and SLOs to adjust incrementally.

## 19. Operational checklist

- [ ] Rate limit, concurrency limit, and queue capacity are configured separately.
- [ ] Rate limiters have appropriate global, tenant/user, or operation scopes.
- [ ] Token buckets have clear burst capacity and refill rates.
- [ ] Local limiters are not mistaken for global quotas across replicas.
- [ ] Limiter state/cardinality is bounded.
- [ ] Concurrency permits are placed at the right resource boundaries.
- [ ] Permits are released after actual cleanup, including on exceptions/cancellation.
- [ ] Executor worker count and queue capacity are both finite.
- [ ] Queue capacity aligns with latency budgets and payload sizes.
- [ ] Byte budgets exist for waiting payloads/buffers.
- [ ] Rejection policies do not silently drop tasks.
- [ ] CallerRuns/Blocking do not run on event-loop or critical callback threads.
- [ ] Backpressure is propagated across pipeline stages.
- [ ] Queued tasks have deadlines and expired tasks are dropped before calling dependencies.
- [ ] Downstream bulkheads do not exceed connection/API capacity.
- [ ] Retries have backoff, jitter, deadlines, and retry budgets.
- [ ] Load shedding/fallbacks exist for overload.
- [ ] Virtual threads remain behind concurrency limits.
- [ ] Adaptive limits always stay within hard resource caps.
- [ ] Metrics cover rate, concurrency, queue wait, rejections, bytes, and downstream pools.
- [ ] Tested for bursts, sustained overload, tenant fairness, cancellation, and shutdown.

Rate limits control arrival speed, concurrency limits control the number of operations occupying resources, and bounded queues limit permitted waiting work. These three mechanisms must be paired with byte budgets, deadlines, and overload policies. When a queue is full, the system needs to reject or propagate backpressure instead of continuing to retain tasks in the heap. Measuring queue wait, active concurrency, rejections, downstream pools, and memory helps tune limits to real capacity while keeping latency within SLO.
