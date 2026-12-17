# Admission control before allocating expensive resources

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to troubleshoot bottlenecks or leaks. A request may require allocating large buffers, opening sockets, borrowing connections, creating threads/tasks, decompressing payloads, or calling downstream services. If an application checks capacity only after creating these resources, overload has already occurred before admission control can reject it.

Admission control decides **whether to accept a new piece of work before that work occupies expensive resources**. It evaluates cost estimates, deadlines, quotas, and current capacity; if accepted, it reserves capacity and transfers reservation ownership to the operation; if rejected, it returns a fast response without letting payloads or resources continue to be held. Admission control works alongside rate limits, concurrency limits, bounded queues, backpressure, and load shedding to protect the entire pipeline.

## 1. What is admission control?

Admission control is the gate that decides whether to accept or reject an operation before allocating primary resources. The decision may evaluate:

- Is the request valid, authenticated, and authorized?
- Is the estimated payload/cost within limits?
- Are byte budgets, worker slots, connection slots, file descriptors, and downstream capacity available?
- Is enough useful time left before the deadline?
- Does the tenant or workload class still have quota?
- Is the dependency unhealthy or is its circuit breaker open?

The outcome should be explicit: accepted with a reservation token, rejected with a reason, or deferred if the system supports bounded waiting. Never return `accepted` before the reservation has actually succeeded.

### Admission control stands before allocation

```text
Request headers / small metadata
          |
          v
Cheap validation + authentication
          |
          v
Estimate cost + check deadline
          |
          v
Admission / reserve budgets
          |
          +---- reject / defer / shed
          |
          v
Allocate buffers, task, socket, connection
          |
          v
Execute work with bounded concurrency
          |
          v
Complete / cancel / release reservation
```

The admission gate still needs a small amount of resources to parse metadata and perform basic authentication. The goal is to avoid creating large resources or holding resources for a long time before knowing whether the operation has capacity.

## 2. What are expensive resources?

Costs depend on the workload and runtime, but typically include:

| Resource | Cost when allocated or held | Example admission guard |
|---|---|---|
| Heap buffer/object graph | Heap, allocation rate, GC pressure | Max body bytes, retained-byte budget |
| Direct/off-heap buffer | Native memory, allocator arena | Direct-memory quota, max in-flight buffers |
| Thread/task | Stack/state, scheduler and executor capacity | Worker/concurrency cap, bounded task queue |
| Socket/connection | FD, kernel buffer, ephemeral port, TLS state | Connection creation rate, pool capacity |
| Database/HTTP lease | Downstream slot and connection hold time | Per-destination semaphore, acquire timeout |
| File/temp storage | File descriptor, disk bytes, inode | Max open files, temp-disk quota |
| Decompression/parse | CPU, output bytes, object count | Expanded-byte, parser-depth, CPU budget |
| Retry/hedge | Duplicate network work and resource usage | Attempt/retry budget, hedge cap |

Not every resource needs a separate pool. Admission control needs to protect actual bottlenecks, especially resources with limits external to the JVM such as database connections, sockets, broker sessions, and disk.

## 3. Distinguishing admission control from related mechanisms

| Mechanism | Primary question | Limit |
|---|---|---|
| Rate limiting | How many requests are accepted over a period of time? | Requests/second or tokens/time |
| Concurrency limiting | How many operations can run simultaneously? | Active operations/leases |
| Queue bounding | How many operations are allowed to wait? | Queue items/bytes |
| Admission control | Can this operation be accepted at its current cost? | One or more resource budgets |
| Backpressure | How to signal upstream to slow down? | Demand/flow rate |
| Load shedding | Under overload, which workloads are dropped first? | Priority policy and overload state |
| Circuit breaker | Should a failing dependency be called? | Dependency health/failure window |

They complement each other. Rate limits protect against request bursts, concurrency limits protect active operations, queue caps bound backlogs, and admission control combines these signals with cost and resource budgets prior to allocation.

## 4. Designing a multi-layer admission pipeline

A request can pass through layers in order:

1. **Ingress guard:** limits connection/request rates and header sizes at the gateway/server.
2. **Cheap validation:** checks method, route, content type, declared length, and metadata format.
3. **Identity and policy:** authentication, authorization, and tenant quotas.
4. **Cost estimation:** estimates bytes, CPU, downstream calls, files, or connections needed.
5. **Deadline check:** verifies remaining time is sufficient for queuing, execution, and response.
6. **Capacity reservation:** reserves counts/bytes/concurrency for the operation.
7. **Resource acquisition:** only after acceptance, allocates large buffers, opens files, acquires connections, or submits tasks.
8. **Execution and cleanup:** monitors deadlines/cancellations and releases reservations when ownership ends.

The order can change depending on the security contract. For instance, a lightweight IP-based rate limit can run before authentication to protect the auth endpoint itself; tenant quotas apply only after identity is known. Do not call an expensive remote dependency just to decide whether there is enough capacity to call another remote dependency.

## 5. Cheap validation before allocation

Before reading the full body or building an object graph, parse only what is necessary:

- HTTP method, route, content type, and content encoding.
- Header length/format and declared content length if present.
- Tenant identity, authentication state, and permissions.
- Idempotency key or operation type.
- Deadline/timeout metadata and maximum allowed limits.
- Small fields used to estimate cost.

`Content-Length` is a hint, not proof of actual body size. Requests may use chunked transfer, HTTP/2 framing, or untrusted headers. You must still count actual bytes while streaming and stop if the cap is exceeded.

Do not parse large JSON/XML or decompress payloads before reserving budgets for expanded bytes, parser complexity, and concurrency. If you need to read part of the body to determine cost, cap the prefix bytes and the read duration for that part.

## 6. Authentication and identity-based quotas

Admission needs to know who is consuming capacity. Quota dimensions can include:

- Global service quota to protect the whole process/fleet.
- Per-tenant quota so one tenant cannot exhaust capacity.
- Per-user or API-key quota when required by contract.
- Per-route/workload quota because endpoints have different costs.
- Per-destination quota for databases, caches, brokers, or HTTP services.

Do not rely on IP as the sole identity when many users sit behind NAT or proxies. For unauthenticated requests, apply a lightweight ingress limit by IP/network identity to protect parsers/authentication; after authentication, switch to principal/tenant quotas.

Quotas do not replace authorization. Requests within quota must still be checked for permissions before executing the operation.

## 7. Estimating operation cost

Admission control needs a conservative cost estimate to avoid accepting work beyond budget. Cost can be a vector rather than a single number:

\[
cost(request) = (heapBytes, directBytes, cpuUnits, workerSlots, connectionSlots, fileSlots)
\]

Examples:

| Operation | Cost to estimate |
|---|---|
| Small metadata GET | One request slot, low CPU, few bytes |
| File upload | Raw bytes, expanded bytes, temp disk, file handle |
| Image resize | Input bytes, decoded pixels, CPU, worker slot |
| Report export | Query concurrency, output bytes, disk, deadline |
| Fan-out API | Downstream call count, connection/stream slots, response buffers |

Cost estimates do not need absolute precision, but they must have a max bound and be calibrated with telemetry. For untrusted inputs, use conservative bounds and count actual usage during streaming.

### Static cost and dynamic cost

- Static cost can be inferred from route, operation type, or declared size.
- Dynamic cost is only known after reading/parsing part of the data or receiving a downstream response.
- When dynamic cost grows, the operation must reserve additional capacity before allocating more resources; if reservation fails, stop or switch to bounded streaming.

Do not rely on a low initial estimate and then let the operation allocate unbounded resources. Estimates are the starting point; hard limits at each stage are the final guardrail.

## 8. Per-request limits and aggregate limits

Per-request limits prevent a single operation from consuming too many resources. Aggregate limits prevent many individually valid operations from exhausting resources simultaneously.

For example, suppose each upload is allowed up to 64 MiB of expanded bytes. If 100 concurrent uploads all hit the cap, the service could need over 6 GiB just for expanded payloads. You need simultaneously:

- Max bytes per single request.
- Max concurrent uploads.
- Aggregate in-flight expanded bytes.
- Per-tenant upload quota.
- Temp disk quota and max open files.
- Deadlines and idle-read timeouts.

Do not multiply the per-request cap by max concurrency without checking heap/container headroom. Account for buffer copies, parsed object graphs, active work, and baseline memory.

## 9. Reserving capacity before allocation

The reservation flow should have clear ownership:

1. Compute the cost estimate.
2. Attempt to reserve all required budgets.
3. If any budget is insufficient, roll back already acquired reservations and reject/defer.
4. If successful, return an admission token.
5. Pass the token along with the operation/task across layers.
6. Release the token when resources are no longer held, including on errors, timeouts, cancellations, or rejections.

Do not just read a `usedBytes` metric, compare it to a limit, and increment a counter afterward. Two concurrent requests could both observe available capacity and both allocate beyond the limit. Check-and-reserve must be an atomic operation.

## 10. Byte budget with reservation tokens

A simple budget example using `synchronized` for atomic check-and-reserve and idempotent closeable tokens:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class ByteBudget {
    private final long limit;
    private long used;

    ByteBudget(long limit) {
        if (limit <= 0) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    synchronized Reservation tryReserve(long bytes) {
        if (bytes <= 0) throw new IllegalArgumentException("bytes must be positive");
        if (bytes > limit - used) return null;
        used += bytes;
        return new Reservation(this, bytes);
    }

    private synchronized void release(long bytes) {
        if (bytes > used) throw new IllegalStateException("budget underflow");
        used -= bytes;
    }

    static final class Reservation implements AutoCloseable {
        private final ByteBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Reservation(ByteBudget owner, long bytes) {
            this.owner = owner;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) owner.release(bytes);
        }
    }
}
```

`tryReserve()` returns `null` when the budget is insufficient. The token represents reserved capacity; the owner closes the token exactly once when the payload/resource is no longer held. Checking `bytes > limit - used` avoids integer overflow in `used + bytes`. This is an in-process budget; it does not automatically cap the aggregate across multiple replicas.

### Resizing reservations during streaming reads

If actual size exceeds the estimate, reserve the incremental bytes before reading/allocating the next chunk. If reservation fails, stop the stream and clean up. Do not update the counter only after allocating a large chunk without available capacity.

## 11. Atomic admission across multiple resource types

An operation may simultaneously need a byte budget, a worker slot, and a connection slot. If reserved individually, rollback is required when a later step fails.

```text
estimate cost
    |
    v
reserve byte budget
    | failure -> reject
    v
reserve worker permit
    | failure -> release bytes -> reject
    v
reserve destination permit
    | failure -> release worker + bytes -> reject
    v
return composite admission token
```

Maintain a consistent acquisition order across callers to reduce deadlock risk. If budgets have separate locks, do not hold locks across network calls or resource creation. For strong atomicity across multiple budgets, use a single coordinator/lock managing the decision or a reservation object with complete rollback; do not pretend separate reservations form an atomic transaction.

Pseudocode example:

```java
AdmissionToken tryAdmit(Cost cost) {
    ByteBudget.Reservation bytes = byteBudget.tryReserve(cost.heapBytes());
    if (bytes == null) return null;

    if (!workerSlots.tryAcquire()) {
        bytes.close();
        return null;
    }

    if (!destinationSlots.tryAcquire()) {
        workerSlots.release();
        bytes.close();
        return null;
    }

    return new AdmissionToken(bytes, workerSlots, destinationSlots);
}
```

This is pseudocode; `AdmissionToken.close()` must release the destination permit, worker permit, and byte reservation exactly once. If task submission is rejected, the caller closes the token. When the task runs, token ownership transfers to the worker and is closed in `finally` after the operation truly completes.

### Resource acquisition failure after acceptance

Reservation only guarantees reserved capacity, not that a socket/connection/file will be created successfully. If a post-admission acquisition step fails, close the admission token and clean up any previously created resources. Do not hold worker slots or byte quotas while sleeping during retry backoff; if a retry needs new capacity, check the deadline and re-reserve according to policy. Do not hold a connection lease while an operation is merely waiting to retry.

## 12. Concurrency limits with semaphores

Semaphores cap the number of operations holding a resource class:

```java
import java.util.concurrent.Semaphore;

final class DestinationGate {
    private final Semaphore permits;

    DestinationGate(int maxConcurrent) {
        if (maxConcurrent <= 0) throw new IllegalArgumentException();
        permits = new Semaphore(maxConcurrent);
    }

    boolean tryEnter() {
        return permits.tryAcquire();
    }

    void leave() {
        permits.release();
    }
}
```

Use `tryAcquire()` to decide fast and signal overload if no permits remain; or use a bounded timeout if waiting is part of the contract. Do not block event loops or request threads that are not allowed to block. Permits must be held until the operation truly completes, not released merely because the caller stopped waiting.

Only call `leave()` if the operation actually acquired a permit. In production code, wrap the permit in an `AutoCloseable` token or keep an ownership flag to avoid releasing without acquiring or double-releasing.

For different destinations, use separate per-dependency gates. A single global gate allows one slow dependency to consume all permits and block healthy dependencies.

## 13. Rate limiting with token buckets

Token buckets limit the rate of accepting new operations:

- A bucket has capacity `B` tokens.
- Tokens refill at rate `R` tokens/second.
- Each request consumes one or more tokens based on cost.
- If insufficient tokens exist, reject or wait within an explicit bound.

The bucket allows bursts up to roughly `B`, while long-term rate is bounded by `R`. For operations with varying costs, use weighted tokens: large uploads or heavy reports consume more tokens than small GETs.

An in-JVM token bucket only limits that single process. With `N` replicas, total rate can approach `N × R`; partition quotas per replica or use a global limiter/gateway/dependency enforcement when a fleet-wide cap is required.

## 14. Rate, concurrency, and queues solve different problems

Suppose a dependency handles 100 operations/second, but each operation takes 2 seconds. At a steady 100/second, average active operations will approach 200 by Little's Law. A rate limit of 100/second does not stop concurrency from growing when latency rises.

Conversely, a concurrency cap of 50 protects active operations, but if requests arrive faster, an unbounded queue still accumulates. Therefore, you typically need:

- Rate cap to regulate burst/arrival rates.
- Concurrency cap to protect active resources.
- Queue cap to bound waiting work.
- Byte budget to limit retained payloads/objects.
- Deadlines to shed expired work.

## 15. Deadline-based admission

Do not accept an operation just because capacity exists if the remaining deadline is too short to complete it. Admission should check:

- Expected queue/acquire time.
- Minimum useful processing time.
- Downstream latency budget.
- Retry/response/cleanup reserve.

If `remainingDeadline <= estimatedQueueWait + minimumUsefulExecution + responseReserve`, reject/defer early. After acceptance, each hop continues using the remaining deadline; do not reset timeouts at each layer.

Caller-provided deadlines must be validated and clamped to the maximum service budget. Use a monotonic clock within the process; do not send `System.nanoTime()` over the network. When an operation expires, cancel the work and release resources only after the consumer has genuinely stopped.

## 16. Tenant fairness and noisy-neighbor protection

Global budgets protect the service but do not guarantee fairness. A tenant sending many large requests can consume the entire byte budget and all worker slots.

Apply:

- Per-tenant request rate and concurrency.
- Per-tenant in-flight bytes.
- Per-tenant maximum payload/cost.
- Reserved capacity for critical tenants/workloads if required by contract.
- Weighted fair scheduling or separate bounded queue classes.
- Aging so low-priority tasks do not suffer prolonged starvation.

Do not create an unbounded queue/limiter per tenant. Large tenant counts are themselves a resource; use shared accounting with controlled key eviction or a centralized quota system.

## 17. Priority and workload classes

Categorizing workloads by cost/criticality enables orderly load shedding:

| Class | Examples | Behavior near overload |
|---|---|---|
| Critical synchronous | Transaction confirmation, core user actions | Preserve headroom; controlled reject if capacity exhausted |
| Normal synchronous | Standard API reads/writes | Apply standard quotas and deadlines |
| Bulk/background | Exports, batches, reindexing, thumbnails | Low concurrency cap, defer when needed |
| Best effort | Cache refresh, prefetch, speculative work | Drop/coalesce before impacting primary requests |

Priorities must have clear policies and must not let critical work bypass all hard limits. Reserve headroom for critical traffic while still protecting CPU, heap, and dependencies from any single uncontrolled workload.

## 18. Load shedding and overload responses

When capacity is exhausted, reject early instead of accepting requests and letting them time out late:

- HTTP 429 is typically appropriate for client or tenant quota/rate limits.
- HTTP 503 is typically appropriate when the service temporarily lacks capacity.
- HTTP 413 is appropriate when payloads exceed size limits.
- Corresponding RPC statuses must follow the API contract; do not map all admission failures to one generic status.

`Retry-After` should only be sent when a safe retry time can be estimated. Do not encourage callers to retry immediately; API documentation should mandate exponential backoff and jitter. Avoid returning internal details like pool sizes, heap usage, or dependency credentials.

### Rejecting fast is also a valuable outcome

Early rejection frees callers from useless waiting and preserves capacity for requests that can actually complete. However, rejections must be observable via metrics and have clear semantics: whether the client can retry, must reduce payload size, or should switch to an async workflow.

## 19. Backpressure from downstream to upstream

If consumers cannot keep up with producers, slowdown signals must propagate:

- HTTP ingress: stop reading body, limit concurrent requests, or return 429/503.
- Reactive Streams: request more elements only when downstream demand exists.
- Message brokers: reduce prefetch, pause partitions/consumers, or cap in-flight messages.
- Executors: `offer()` into a bounded queue and reject when full.
- Streaming uploads: stop reading when a byte budget cannot be reserved.

Backpressure is effective when propagated early. If a gateway buffers the entire body before discovering the service is out of capacity, the memory cost has already been incurred at the gateway.

Do not block event loops while waiting for capacity. Use async admission, bounded waits, or rejection. Only block on worker threads designed for blocking operations.

## 20. Resource pools and downstream admission

Before opening sockets or borrowing connections, check per-destination capacity:

- Pool active/idle/pending counts and acquisition wait.
- Maximum server-side connections/streams.
- Connection creation rate and handshake concurrency.
- Remaining timeout/deadline.
- Circuit breaker state and dependency error rate.

Do not create a new client/connection per request if the library is designed for client reuse. An admission token can hold the destination permit until the request completes; the connection lease is acquired only after the operation is accepted.

For HTTP/2/gRPC, a single TCP connection can multiplex multiple streams; stream concurrency limits and connection counts are two separate budgets. For broker clients, the lifecycle is usually a shared client where the library manages connections internally; follow the library's contract.

## 21. CPU admission and container CPU throttling

CPU-bound work requires admission aligned with worker/CPU capacity. Creating more tasks than cores does not increase throughput indefinitely; it can increase context switching, queue wait, and GC.

Consider:

- CPU utilization and container CPU throttling.
- Worker utilization and runnable queues.
- Task service time and CPU time.
- GC pauses/allocation rates.
- Actual container core quota, not just host core count.

Do not rely solely on instantaneous CPU percentage: low CPU can occur when threads are waiting on I/O or connection pools while queues continue growing. Combine CPU with queue age, downstream latency, and active resource counts.

## 22. Adaptive admission from load signals

Admission policies can scale down capacity as the system approaches saturation:

- Lower concurrency when downstream p95/p99 increases.
- Reduce upload/parse admission when heap headroom or GC pressure worsens.
- Slow connection creation when handshake latency/errors rise.
- Pause background work when request queues/latency cross thresholds.
- Recover gradually after a cooldown once metrics stabilize.

Controllers require hysteresis, smoothing, and min/max bounds to avoid rapid oscillation. Do not adjust permit counts too aggressively on a single noisy sample. Keep fixed hard safety limits even if the adaptive controller fails.

### Avoiding feedback loops with autoscaling

An autoscaler may spin up new replicas as CPU/queues rise. Each new replica warms up pools, opens connections, and increases downstream load. Admission budgets must account for aggregate fleet size, rollout surges, and autoscaling maximums; never assume each replica can independently consume the entire dependency quota.

## 23. Distributed admission and fleet-wide quotas

Per-process limits are easy to implement, but aggregate capacity scales with replica count. For example, 20 replicas each allowing 10 concurrent connection creations can trigger up to 200 fleet-wide connection attempts.

Fleet-wide strategies:

- Partition dependency quotas into per-instance shares based on replica count and headroom.
- Use gateway/proxy or dependency-side quotas if available.
- Use a distributed token bucket/coordinator when near-exact quotas are needed.
- Adjust quotas by replica count during autoscaling/deployments.
- Use deployment pacing and startup jitter to spread out warm-up.

A distributed limiter is a new dependency: it needs timeouts, fallback policies, observability, and behavior when the limiter is unavailable. Fail-open can cause overload; fail-closed can block legitimate traffic. Decide based on criticality and bound local fallbacks.

## 24. Admission when request size is unknown

Not all requests declare accurate costs. For streaming bodies or archives, use progressive admission:

1. Reserve a minimum baseline before starting to read.
2. Count actual bytes chunk by chunk.
3. Before accepting the next chunk, reserve the incremental bytes.
4. If reservation fails, pause upstream or reject and close the stream.
5. Upon decompression/decoding, enforce a separate expanded/decoded budget.
6. When the parser creates objects or output files, enforce corresponding count/disk budgets.

Do not use a single reservation for compressed input and assume it covers expanded output. Each representation needs its own budget; if multiple stage buffers coexist, account for concurrently retained memory.

## 25. Idempotency and duplicate admission

Callers may retry when an admission response is lost in transit. If an operation was already accepted but the caller missed the response, a resubmitted request can create duplicate work.

For operations with side effects:

- Use an idempotency key or operation ID.
- Store accepted/running/completed states per contract.
- Duplicate requests return existing status or join the same operation without reserving capacity again.
- Expire idempotency records under a bounded retention policy.
- Never accept client-supplied keys lacking scope/tenant binding.

Idempotency records also consume storage; configure TTLs, cardinality limits, and byte quotas. Admission should detect duplicates before reserving large resources whenever possible.

## 26. Combining circuit breakers with admission

Circuit breakers protect a failing dependency; admission control protects overall capacity. Before acquiring a connection/submitting a request:

1. Check deadline and local capacity.
2. Check destination breaker state.
3. If the breaker is open, fail fast or defer per contract.
4. If half-open, allow only a small number of probes.
5. Reserve destination concurrency/rate permits.
6. Execute the call and update breaker state based on outcome.

Do not let all replicas transition to half-open and send probes simultaneously. Probes also need rate/concurrency budgets. Circuit breakers do not replace connection pool limits or global admission caps.

## 27. Cancellation and cleanup after acceptance

Accepted operations must have an owner for every reservation/resource:

- Byte reservations released when payloads are no longer retained.
- Worker permits released when tasks truly finish.
- Connection leases returned/evicted after downstream calls stop.
- Sockets/files/temp resources closed according to lifecycle.
- Timers/futures/callbacks cleaned up upon completion/cancellation.
- Tasks rejected after reservation must roll back immediately.

Request timeout/cancellation does not mean the operation has stopped. Never release permits or buffers while a worker is still using them. For async tasks, the reservation token must travel with the task; if the executor rejects or shutdown drains tasks from the queue, the cleanup path must release tokens for unstarted tasks.

## 28. Observability for admission control

Track decisions and resource budgets by route, workload class, tenant tier, and destination; avoid unbounded-cardinality labels like raw user IDs or full URLs.

| Metric | Meaning |
|---|---|
| Admission accepted/rejected | Decision rates by reason |
| Rejection reason | Rate, bytes, concurrency, deadline, breaker, tenant quota |
| Resource budget used/limit | Bytes, workers, sockets, connections, file slots |
| Reservation age | Reservations held abnormally long |
| Active/queued operations | Running and waiting work |
| Estimated vs actual cost | Accuracy of the cost model |
| Queue wait and oldest age | Backlog pressure |
| Pool acquire wait/pending | Shortage of connection/stream slots |
| CPU, heap, GC, RSS/direct memory | Runtime headroom |
| Downstream latency/error | Dependency capacity and health |
| Cancellation/release failures | Abnormal cleanup and ownership |

### Useful alerts

- Rejections rising persistently alongside rising queue age or p99 latency.
- Byte budget nearly full despite low queue count.
- High reservation age or used budget failing to drop after completion.
- High admission accepted count alongside rising downstream timeouts/retries.
- CPU throttling/GC pressure rising with active concurrency.
- Connection pool pending rising or file descriptors approaching limits.
- A single tenant consuming a disproportionate share of global budget.
- Adaptive controller oscillating continuously or distributed limiter unavailable.

## 29. Investigation workflow when admission rejects heavily

1. Identify the rejection reason and affected workload classes.
2. Check which budget hit its limit: bytes, workers, connections, files, CPU, or deadline.
3. Compare accepted/rejected counts against queue wait, active work, and downstream throughput.
4. Check reservation age and release paths for quota leaks.
5. Inspect per-tenant fairness and request cost distributions.
6. Check whether autoscaling/rollouts increased aggregate connection creation.
7. Distinguish dependency saturation from overly low local admission caps.
8. Before raising caps, calculate heap/container headroom and downstream max connections.
9. Load test burst, steady-state, and dependency-degraded scenarios.
10. Adjust only one budget group at a time and observe latency/error/resource usage.

Do not raise limits just to make rejections disappear. Admission may be protecting an already saturated dependency or container; identify the bottleneck and sustainable throughput before making changes.

## 30. Testing admission and overload

Tests should cover:

1. Small and large requests just below/above per-request caps.
2. Many valid concurrent requests reserving capacity to verify aggregate budgets are not exceeded.
3. Two callers racing for permits simultaneously to verify atomicity.
4. Multi-resource reservation failing at each step and verifying rollback.
5. Executor rejection/shutdown after reservations are granted.
6. Timeouts/cancellations while operations hold resources.
7. Clients retrying duplicate requests with the same idempotency key.
8. Large tenant sending bursts while small tenants need capacity.
9. Slow downstream, 429/503 responses, open circuits, and half-open probes.
10. Autoscaling up/down replicas and fleet-wide quotas.
11. Chunked bodies or incorrect declared lengths; streams stopping when byte budgets fill.
12. CPU throttling, GC pressure, direct memory, and low FD headroom.
13. Adaptive controller receiving noisy or missing metrics.
14. Distributed limiter timeouts/unavailability and fallback behavior.

Measure accepted/rejected counts, throughput, p95/p99, peak memory, active concurrency, queue age, pool wait, and cleanup. Verify reservation counts/bytes return to baseline after success, error, rejection, timeout, cancellation, and shutdown.

## 31. Comprehensive example: upload processing and downstream API

An endpoint receives files, decompresses them, parses metadata, and sends results to object storage and an indexing service. Admission design:

1. Gateway limits request rate, headers, and maximum raw body size.
2. Service authenticates principal and checks tenant upload quota using small metadata.
3. Estimates cost from declared size while treating it as a hint; creates a raw-byte streaming guard.
4. Reserves expanded-byte budget, parser worker slot, and temp-disk quota before decompressing.
5. Reads/decompresses in chunks; reserves incrementally before each chunk and stops if limits are exceeded.
6. Once parsed, releases byte reservations no longer held; retains worker slot until processing finishes.
7. Before object storage/indexing calls, reserves destination concurrency and checks deadlines/circuit breakers.
8. If downstream capacity is exhausted, applies backpressure or defers to a quota-bounded durable job; does not hold connection leases while waiting.
9. If any step fails/cancels, closes streams, deletes temp files, and releases tokens by the right owner.
10. Monitors expanded bytes, parser duration, admission reasons, storage pool wait, indexing latency, and tenant usage.

The endpoint returns accepted only when all mandatory capacity is reserved or the operation is durably recorded per contract. If only an auxiliary best-effort downstream is overloaded, policy may allow proceeding with partial state; this must be clearly defined and must not hold resources indefinitely.

## 32. Review checklist

When reviewing admission control, check:

1. Does the admission decision happen before large buffers, sockets, connection leases, tasks, and parser allocations?
2. Is there cheap validation/authentication prior to expensive operations?
3. Do cost estimates cover heap, direct memory, CPU, workers, connections, files, and downstream work?
4. Are there both per-request caps and aggregate caps?
5. Are count, byte, rate, concurrency, and queue limits clearly distinguished?
6. Is check-and-reserve atomic, and do multi-resource failures roll back?
7. Do reservation tokens have clear owners and release exactly once across success/error/reject/cancel/shutdown paths?
8. Can dynamic costs reserve additional capacity before further allocations?
9. Are deadlines and queue/pool waits checked before acceptance?
10. Are per-tenant quotas, fairness, and workload priorities enforced?
11. Do overload responses have clear semantics and safe retry guidance?
12. Does backpressure propagate upstream before payloads are fully buffered?
13. Do destination pools, circuit breakers, and fleet-wide quotas coordinate?
14. Does adaptive admission include hysteresis and hard safety bounds?
15. Do metrics capture accepted/rejected reasons, budget usage, reservation age, and cleanup failures?
16. Do tests verify atomicity, rollback, cancellation, and overload behavior?

## 33. Key takeaways

- Admission control decides whether to accept an operation before allocating expensive resources.
- Place the gate after necessary cheap validation but before large buffers, tasks, sockets, connection leases, and heavy CPU work.
- Cost is usually a vector: heap/direct bytes, CPU, workers, connections, files, and downstream capacity.
- Per-request caps do not replace aggregate caps; many valid requests can still exhaust resources.
- Check-and-reserve must be atomic to prevent races; multi-resource reservations need rollback if any step fails.
- Reservation tokens must follow operation ownership and release exactly once upon completion/cancellation/rejection.
- Rate limits, concurrency limits, queue caps, byte budgets, and deadlines solve distinct problems.
- Use tenant quotas/fairness to prevent noisy neighbors; use workload classes to shed best-effort before critical work.
- Early rejection/backpressure is better than accepting payloads and timing out late.
- Per-process limits multiply by replica count; critical dependencies may require fleet-wide quotas.
- Circuit breakers protect failing dependencies but do not replace admission/resource caps.
- Monitor admission reasons, budget usage, reservation age, queue/pool wait, CPU/heap/FD, and downstream health.

Admission control works when decisions are made prior to allocation based on real cost and capacity, and reservations are held throughout operation ownership. Combining rate/concurrency/byte budgets, deadlines, fairness, and backpressure enables services to absorb bounded bursts, reject uncompletable work, and protect CPU, heap, sockets, connection pools, and downstream dependencies.
