# Limits by request, user, tenant, and downstream

## Objectives

A service can receive moderate overall traffic and still become overloaded when a single request generates too much work, a single user sends a large burst, a single tenant monopolizes capacity, or a slow dependency causes requests to hold resources longer. Therefore, load limits must be applied across multiple dimensions and placed precisely where resources are consumed.

Rate limiting only caps the incoming request rate. It does not automatically limit the number of running requests, payload sizes, fan-out counts, connection hold times, or queued backlog. A safe system typically combines request budgets, per-user quotas, per-tenant fairness, global service capacity, and downstream bulkheads.

After this lesson, learners will be able to:

- Distinguish between rate limits, concurrency limits, queue limits, and request work limits.
- Configure limits by request, user, tenant, route, and dependency.
- Choose between token bucket, leaky bucket, fixed window, or sliding window.
- Combine rate quotas with active work concurrency limits.
- Design fairness and reserved capacity across tenants.
- Protect downstream services using bulkheads, timeouts, and bounded queues.
- Coordinate local limits with cluster-wide quotas.
- Handle admission rejections, `Retry-After`, and retry amplification.
- Bound key cardinality and rate limiter state.
- Monitor saturation, rejections, queue wait, and resource utilization.

The examples use Java and pseudocode. Specific algorithms, atomicity guarantees, and timeout semantics depend on the chosen library or datastore. All thresholds in this lesson are illustrative; validate them with load tests and your system's resource budgets.

## 1. Why isn't a single limit enough?

Suppose an API allows 100 requests per second. Ten large requests could spawn thousands of subrequests, retain large buffers, and hold connections for a long time. Conversely, a single user could send a burst of 100 simultaneous requests even though their per-minute average rate is low.

Different limits protect different aspects:

| Limit type | Controls | Example |
| --- | --- | --- |
| Request work limit | Maximum cost of a single request | Page size, payload bytes, fan-out |
| Rate limit | Rate of new requests | 50 requests/second/user |
| Concurrency limit | Number of concurrent operations | Max 8 running requests/tenant |
| Queue limit | Amount of waiting work | Max 200 tasks in queue |
| Resource limit | Resources currently occupied | 20 connections to downstream |
| Tenant quota | Tenant's share of capacity | 30% of total capacity |
| Global limit | Total service load | 500 concurrent requests |

A request is admitted only if allowed by all applicable limiters and if sufficient deadline/resource budget remains.

## 2. Identifying resources to protect

Before setting numbers, identify the bottlenecks:

- CPU: computation count, batch sizes, high-cost algorithms.
- Heap: object count, payload bytes, queues, and caches.
- Off-heap/direct memory: buffers, TLS, native allocators.
- Threads: running workers, waiting tasks, and blocked threads.
- Files/sockets: descriptor counts and concurrent connections.
- Connection pools: connections to HTTP upstreams or databases.
- Downstream: dependency concurrency, request rate, quota, or throughput.

Not every request has the same cost. A search endpoint may consume far more CPU and memory than an endpoint reading a small object. One tenant may run long batch workloads while another runs interactive workloads.

Set limits based on actual resources consumed, then verify that combined limits do not create a new bottleneck at another layer.

## 3. Distinguishing rate, concurrency, and queue

Rate is the number of requests accepted per unit of time. Concurrency is the number of requests executing at a given instant. Queue is the number of requests accepted but not yet executing.

Little's Law for a stable system:

\[
L = \lambda \times W
\]

Where L is the average number of items in the system, lambda is average throughput, and W is average time spent in the system.

If a service processes 100 requests/second and each takes 200 ms on average:

\[
L = 100 \times 0.2 = 20
\]

On average, roughly 20 requests are in the system. If processing time increases to 1 second while incoming throughput remains 100 requests/second, average concurrency demand rises to 100.

Rate limiting is insufficient when service time increases. Concurrency limiting caps held resources; queue limiting caps accumulated work once capacity is full.

## 4. Limiting work within a single request

Request work limits prevent a validly authenticated request from generating an unreasonable amount of work.

Examples:

- Limit body size and element counts in payloads.
- Limit page size and maximum pages per export.
- Limit the number of IDs queried in a batch.
- Limit the number of downstream fan-out calls.
- Limit depth or node count when traversing trees/graphs.
- Limit files, lines, or decompressed bytes.
- Limit CPU time or algorithmic deadlines.

For example, a search API might enforce:

| Parameter | Illustrative limit |
| --- | ---: |
| Page size | 100 records |
| Filter conditions | 20 |
| Sort fields | 5 |
| Search depth | 3 |
| Downstream fan-out | 4 services |
| Response bytes | 2 MiB |

Numbers must reflect actual query plans, payloads, and SLAs. Validate early before allocating large buffers or launching fan-out calls.

## 5. Limiting by request cost instead of just request count

When requests have differing costs, assign cost units:

- Read one record: 1 unit.
- Multi-condition search: 5 units.
- Export: 20 units.
- Large batch: cost proportional to item or byte count.

Example:

\[
C_{\text{request}} =
C_{\text{base}} +
N_{\text{items}} \times C_{\text{item}}
\]

Admission accepts a request only if its cost does not exceed the remaining budget.

Cost units are an approximation model, not a substitute for measuring CPU, memory, or downstream usage. Calibrate costs with profiling and telemetry; if an endpoint's implementation changes, review the cost model too.

Never trust a cost value sent by the client. The server calculates cost from validated routes, validated payloads, and internal policies.

## 6. Per-user rate limits

Per-user rate limits prevent a single identity from flooding requests and protect shared quotas.

Keys should be based on verified identity, such as:

- Subject/user ID from a verified access token.
- Authenticated API key mapped to a principal.
- Service account ID.

Do not trust arbitrary headers like `X-User-Id` if clients can spoof them. Do not use email addresses or PII as metric labels.

Example policy:

| User tier | Rate | Burst |
| --- | ---: | ---: |
| Basic | 10 requests/second | 20 |
| Standard | 30 requests/second | 60 |
| Premium | 100 requests/second | 200 |

Rates and bursts must be configured according to SLAs and capacity. A user can comply with rate limits and still hog concurrency if requests run very long; combine with a per-user in-flight cap.

## 7. Per-user concurrency limits

Per-user concurrency caps limit how many requests execute simultaneously for one user.

Examples:

- Basic user: max 2 concurrent requests.
- Standard user: max 5.
- Premium user: max 10.

When the cap is reached, new requests can be rejected immediately or wait briefly within a tight bound. Do not queue unboundedly per user.

Concurrency limits are useful for report generation, exports, heavy searches, or long-lived resource-holding operations. They also prevent a user from opening hundreds of parallel requests even if a windowed rate limiter still permits bursts.

If enforced inside each JVM, a user might obtain extra quota when requests route across multiple replicas. Clarify whether a limit is local or global.

## 8. Per-tenant limits and fairness

A tenant is a business unit for capacity allocation. A large tenant can create many users and service accounts; limiting only per user will not stop the tenant's aggregate traffic from exhausting capacity.

Per-tenant policies can include:

- Request rate.
- Concurrent requests.
- Total bytes or cost units.
- Running background jobs.
- Downstream operations.
- Queue depth and wait time.

Example total budget of 100 concurrency:

| Tenant class | Illustrative quota |
| --- | ---: |
| Shared/basic tenants | 40 |
| Business tenants | 40 |
| Reserved/priority capacity | 15 |
| Operational headroom | 5 |

Do not let each tenant assume it can use the entire global quota. Tenant quotas must sum within the service budget, excluding explicitly defined reserves.

## 9. Fairness across tenants

Fairness prevents one tenant from consuming all resources and starving others.

Strategies:

- Fixed quota: each tenant has a dedicated limit.
- Weighted fair sharing: quotas proportional to weights or tiers.
- Reserved capacity: capacity set aside for critical workloads.
- Work-conserving sharing: idle tenants can yield unused capacity to others.
- Priority queuing: critical work is processed first per policy.

Fixed quotas are predictable but can leave capacity idle. Work-conserving sharing improves utilization but requires a global scheduler or bounded borrow/return mechanisms.

Do not let tenants borrow reserved capacity indefinitely. Set leases, expirations, or borrow limits and ensure priority capacity can be reclaimed under clear rules.

## 10. Tenant keys must be authenticated and stable

Tenant IDs typically come from tokens, API keys, or gateway context. Verify tenant membership before applying quotas.

Do not directly use a tenant value provided in the request body if callers can forge it. If a user has access to multiple tenants, determine quota using the tenant context authorized for that request.

Key normalization:

- Use a stable internal tenant identifier.
- Limit key length and format.
- Do not use mutable display names.
- Do not put raw tenant IDs into metric labels if cardinality is high.
- Define a policy for disabled or deleted tenants.

If a tenant ID is invalid, reject before creating rate-limiter state to avoid key churn.

## 11. Token bucket

Token bucket allows an average rate alongside bounded bursts.

A bucket has:

- Capacity B: maximum number of tokens.
- Refill rate r: tokens added per second.
- Current tokens T: current token count.
- Last refill time: monotonic timestamp used to compute elapsed time.

For a request with cost c:

1. Compute elapsed time since the last refill.
2. Add tokens per the refill rate, capped at capacity.
3. If at least c tokens remain, subtract c and accept.
4. If insufficient, reject or compute wait time per policy.

If request cost exceeds bucket capacity B, the request can never be accepted regardless of wait duration. Reject immediately or route to a separate quota for large workloads; never return `Retry-After` assuming tokens will accumulate past B.

~~~text
                 refill r tokens/sec
                         |
                         v
                 +---------------+
                 | Token bucket  |
                 | capacity = B  |
                 | tokens = T    |
                 +-------+-------+
                         |
                  request cost c
                         |
             +-----------+-----------+
             |                       |
          T >= c                   T < c
             |                       |
          accept                  reject/wait
             |                       |
         T = T - c              Retry-After
~~~

Token bucket is well suited when short bursts are allowed while constraining long-term rate.

## 12. Token bucket refill formula

If the refill rate is r tokens/second and elapsed time is delta:

\[
T_{\text{new}} =
\min(B,\ T_{\text{old}} + r \times \Delta t)
\]

Then the request is accepted if:

\[
T_{\text{new}} \geq C_{\text{request}}
\]

Approximate wait time when tokens are insufficient:

\[
T_{\text{wait}} =
\frac{C_{\text{request}} - T_{\text{new}}}{r}
\]

If the refill rate is 0 and tokens are insufficient, the request can never be admitted by waiting; reject or change policy.

In real implementations, avoid uncontrolled floating-point arithmetic for tokens if rounding errors could permit quota overruns. Use fixed-point integers or a well-tested limiter library.

## 13. Fixed window and boundary bursts

Fixed window counts requests within fixed time intervals:

- Max 100 requests from 10:00:00 to 10:00:59.
- Counter resets at 10:01:00.

The downside is boundary bursts. A client can send 100 requests right at the end of a window and 100 right at the start of the next, creating nearly 200 requests in a very short period.

Fixed window is simple and cheap, suitable when policies tolerate boundary bursts. For stricter burst control, use token bucket or sliding window.

## 14. Sliding window

Sliding window counts requests over a rolling time interval rather than hard resetting on the minute.

Implementations:

- Log every timestamp: accurate, but memory scales with request count.
- Sub-window counters: more compact, approximate.
- Sliding window counter: combines current and previous windows weighted by elapsed time.

Sliding windows reduce boundary bursts but incur higher state storage and synchronization costs than fixed windows. At high cardinality, logging every timestamp per key can grow memory proportionally to traffic.

Choose accuracy matching your policy. Avoid storing every timestamp if small-bucket counters already meet requirements.

In-JVM limiters should use a monotonic clock to measure refill intervals. Distributed sliding windows require a consistent time source for updates; never compare raw `nanoTime` across different processes. When using datastore timestamps, reading time and updating counters should happen inside the same atomic transaction/script, while handling backward clock jumps per policy.

## 15. Leaky bucket and smoothing

Leaky bucket processes requests at a steady output rate. Work arriving faster than processing capacity is queued or rejected when the queue is full.

Token bucket generally allows bounded bursts; leaky bucket focuses on smoothing processing rate.

Queues must be bounded. A leaky bucket with an unbounded queue merely converts overload into latency and memory growth.

Use smoothing when downstreams require steady rates or when batch producers emit large bursts. For interactive requests with short deadlines, early rejection is often better than queuing.

## 16. Rate limits do not replace concurrency limits

Suppose a service allows 20 requests/second. If each request takes 10 seconds, concurrency can approach roughly:

\[
L = 20 \times 10 = 200
\]

Rate complies with policy, yet 200 operations simultaneously hold connections, buffers, or threads.

Combine:

- Rate limit to cap admission velocity.
- Concurrency limit to cap running operations.
- Queue limit to cap waiting work.
- Deadlines to bound how long work is retained.

Accept a request only when all applicable limits permit it.

## 17. Global service concurrency cap

Services need an overall cap to protect the process and dependencies.

Java example using `Semaphore`:

~~~java
Semaphore serviceSlots = new Semaphore(200);

if (!serviceSlots.tryAcquire()) {
    throw new ServiceOverloadedException();
}
try {
    handleRequest();
} finally {
    serviceSlots.release();
}
~~~

This example caps concurrency within a single JVM. With 5 replicas, the potential total is 1,000 permits. To maintain a global cap of 200, partition quotas across replicas or use a distributed coordinator/limiter.

Permits must be released exactly once when the operation genuinely ends. If a caller times out while the task keeps running, do not release the permit early while the task still holds resources or executes.

## 18. Downstream bulkheads

A service may depend on multiple downstreams:

- Database.
- Payment provider.
- Search service.
- Object storage.
- Identity provider.

If all share one executor or semaphore, a slow dependency can consume all workers and starve the other dependencies.

Create separate bulkheads per dependency or route group:

~~~text
Incoming requests
       |
       v
Service admission
       |
       +------> Database bulkhead ----> Database
       |
       +------> Search bulkhead ------> Search service
       |
       +------> Payment bulkhead -----> Payment provider
~~~

Each bulkhead has its own concurrency cap, queue policy, timeout, and metrics. Total capacity must still stay within the service's thread, connection, and memory budgets.

## 19. Limits by downstream request rate and concurrency

Dependencies can enforce two quota types:

- Rate quota: e.g., 500 API calls/second.
- Concurrent quota: e.g., max 40 simultaneous requests.

Services must respect both. If a downstream enforces limits per API key, apply limiters scoped to the exact credential/quota scope. If multiple services share a key, divide the quota across services.

Local limiters on each replica multiply quotas. If 4 replicas each allow 100 calls/second, the downstream can receive 400 calls/second.

When downstream quotas are global, use a centralized rate limiter, static partitioning with headroom, or a gateway supporting global quotas.

## 20. Limiting fan-out within a request

An aggregator request may call multiple dependencies or call the same dependency multiple times. External request rate limits do not control fan-out.

Configure:

- Max downstream calls per request.
- Max parallel calls.
- Max total response bytes.
- Max total work cost.
- Shared deadline for the entire fan-out.

For example, a dashboard request calling 4 services may issue 4 parallel downstream calls. Allowing 100 requests/second can generate up to 400 downstream calls/second.

Fan-out should be bounded in both count and concurrency. Do not spawn `CompletableFuture`s for thousands of items at once hoping the executor will throttle them; batch work or use bounded concurrency.

## 21. Bounded queues and admission control

Queues absorb short bursts when arrival rate temporarily exceeds service rate. However, queues retain objects, payloads, and request contexts on the heap.

If a queue holds Q tasks with average retained size M per task:

\[
B_{\text{queue}} \approx Q \times M
\]

For a queue of 2,000 tasks each retaining an average of 32 KiB:

\[
B_{\text{queue}} \approx 62.5\text{ MiB}
\]

This excludes object overhead, closures, trace contexts, and auxiliary buffers. Queue size must be derived from memory budgets and deadlines.

When the queue is full:

- Reject early.
- Shed low-priority work.
- Use caller-runs only when it cannot dangerously block an event loop.
- Return backpressure signals.
- Pause producers if the protocol supports pull/demand.

Do not use unbounded queues to avoid rejections. Doing so converts overload into unbounded memory pressure and latency.

## 22. Backpressure in streaming and message processing

In streaming, producers should not read or emit data faster than consumers can process.

Mechanisms:

- Reactive Streams demand.
- Bounded channels/queues.
- Capping in-flight messages.
- Capping outstanding bytes.
- Consumer acknowledgments before producers send more.
- Pausing/resuming socket or broker reads when downstreams slow down.

Limiting message count alone is insufficient if message sizes vary widely. Enforce byte budgets or max message sizes.

For message brokers, verify prefetch, acknowledgment, and redelivery semantics. High prefetch can buffer many messages in consumer memory and let one slow consumer hold many unprocessed messages.

## 23. Multi-dimensional admission order

A request may pass through several limiters:

1. Authenticate identity and tenant.
2. Check payload size and request work cost.
3. Check per-user rate/concurrency.
4. Check per-tenant rate/concurrency.
5. Check global service capacity.
6. Check downstream quota/bulkhead before calling dependencies.
7. Check sufficient remaining deadline.

Place cheap, non-consuming checks before expensive steps. However, ordering must account for fairness and atomicity.

If limiter A deducts tokens and limiter B rejects, are A's tokens refunded? If not, requests rejected at B still consume quota at A. This may be acceptable in simple policies, but its impact must be understood.

## 24. Quota reservation, commit, and rollback

When multiple limiters must agree, reservations can be used:

1. Reserve quota across required dimensions.
2. If all succeed, commit admission.
3. If one step fails, release acquired reservations.
4. If an accepted request is later cancelled, release the concurrency permit; rate tokens are normally not refunded unless defined by policy.

Rate tokens and concurrency permits have different lifecycles:

- Rate tokens represent permission to introduce load within a window; usually consumed upon admission.
- Concurrency permits represent occupied resources; must be returned when the operation completes.

Do not automatically refund rate tokens on downstream failures if doing so lets clients continuously generate load and retry without throttling. Choose policy according to protection goals.

## 25. Local limiters and distributed limiters

Local limiters run inside one JVM:

- Low latency.
- No network dependency.
- Easy to deploy.
- Separate state per replica.

Distributed limiters share quotas via Redis, databases, gateways, or control planes:

- Can enforce cluster-wide quotas.
- Require atomic updates.
- Introduce network latency and failure modes.
- Must handle key expiration, failover, and consistency.

Choose by quota scope:

| Scope | Suggested implementation |
| --- | --- |
| Single event loop/process | Local semaphore or token bucket |
| Single replica | Local limiter with clear metrics |
| Multi-replica service-wide | Distributed limiter or quota partitioning |
| Multiple services sharing a dependency | Gateway/shared quota coordinator |
| Multi-region | Per-region quota partitioning or coordinator with clear semantics |

Never label a local limit as a global limit without multiplying by replica count and rollout surge.

## 26. Static quota partitioning across replicas

If a global rate budget is 1,000 requests/second and there are at most 5 replicas, even partitioning grants 200 requests/second per replica.

Advantages:

- No distributed check per request.
- Predictable upper bound when max replicas are controlled.
- Keeps working when a limiter service is temporarily unavailable.

Drawbacks:

- Underloaded replicas hold unused quota.
- Hot replicas get throttled even while other replicas sit idle.
- Autoscaling changes allocations and requires coordination.
- Rolling deployments can raise total quota if surge is miscalculated.

Calculate quotas against the maximum number of simultaneously active replicas, including rollout overlap. Never divide by desired replica count if actual surge can be higher.

## 27. Distributed limiters and atomicity

Distributed token buckets must update token count and last-refill time atomically. Reading then writing with two separate commands allows concurrent requests to see sufficient tokens and both get admitted.

In local limiters, last-refill time should come from the process monotonic clock. In distributed limiters, use an authoritative time source at the datastore or coordinator inside the atomic operation. Never send `System.nanoTime()` from clients to Redis or other nodes since origins are not shared. If the distributed time source jumps backward, do not mint tokens from a negative delta and do not pull last-refill backward; keep the old timestamp, wait for the clock to catch up, and record metrics to detect clock anomalies.

Options include:

- Redis Lua scripts to read, refill, and deduct tokens in a single operation.
- Datastore transactions/atomic operations.
- Rate limiter APIs with built-in distributed semantics.
- Centralized quota-managing gateways.

Set TTLs on key state to reclaim inactive limiters, though TTL only cleans up after an idle period; you still need to bound key creation and store memory.

If the distributed store is slow or unavailable, policies must be explicit:

- Fail closed: reject when quota cannot be verified.
- Fail open with a local emergency cap: proceed within conservative bounds.
- Fall back to pre-allocated quota partitions: replicas use their assigned share.

No single choice fits every system. Weigh downstream sensitivity against availability tolerance.

## 28. Key cardinality and preventing unbounded limiter state

If every request creates limiter state for a new key, maps or Redis keyspaces can grow unboundedly.

Risky keys:

- Raw IPs with spoofed addresses or high churn.
- Request IDs.
- Full URLs.
- Unauthenticated user IDs.
- Arbitrary caller-supplied tenant IDs.
- Arbitrary headers or query parameters.

Mitigations:

- Authenticate before creating state.
- Constrain key length and format.
- Set TTLs on idle state.
- Cap maximum active keys.
- Enforce an admission policy for unknown keys.
- Aggregate by subnet/tier where appropriate and lawful.
- Monitor key creation and eviction rates.

Do not rely on TTL alone as a hard memory cap. A large burst can create vast numbers of keys before TTLs expire.

## 29. Retries can amplify overload

When a downstream slows down, clients may retry. If the service also retries internally, one original request spawns multiple attempts:

\[
R_{\text{downstream}} =
R_{\text{incoming}} \times A_{\text{average}}
\]

If incoming rate is 100 requests/second and each averages 3 attempts, the downstream receives roughly 300 attempts/second.

Constrain retries:

- Per-request and per-service retry budgets.
- End-to-end deadlines.
- Exponential backoff with jitter.
- Retry only transient errors and idempotent operations.
- Do not retry concurrently when a circuit breaker is open.
- Limit total attempts and retry concurrency.

Do not let retries consume the entire downstream bulkhead. Reserve separate permits or cap retries lower than initial traffic.

## 30. Responding to rate limits or overload

Choose HTTP status codes by cause:

| Case | Typical response |
| --- | --- |
| User/tenant exceeded policy quota | 429 Too Many Requests |
| Service temporarily lacks capacity | 503 Service Unavailable |
| Payload too large | 413 Content Too Large |
| Request cost or parameters exceed limits | 400 or 422 per API contract |
| Dependency overloaded and unable to process | 503 or appropriate gateway error |

If a retry time can be computed, send `Retry-After` following HTTP semantics. Do not return values precise enough to leak unnecessary internal details.

Error messages should state the limit type and how the caller can adjust. Never expose raw limiter keys or internal tenant state.

## 31. Retry-After and client behavior

Clients should:

- Respect `Retry-After`.
- Add jitter so clients do not retry simultaneously.
- Not retry validation errors or hard quota violations.
- Reduce concurrency upon receiving consecutive 429/503 responses.
- Enforce overall deadlines and attempt caps.

If a server returns `Retry-After` of 2 seconds, clients should not retry after 10 ms. If many clients retry right at the 2-second mark, jitter spreads out the burst.

Servers cannot fully control client behavior, so server-side limiters and admission control remain mandatory.

## 32. Adaptive concurrency limits

Static concurrency caps are simple to run but do not react to shifting latencies. Adaptive limiters adjust limits using signals such as latency, queuing, or round-trip time.

Common strategies use:

- Additive increase / multiplicative decrease.
- Gradient-based concurrency control.
- Vegas-style queuing signals.
- Latency targets and in-flight request counts.

General idea:

- When latency is stable without queuing, slowly raise the limit.
- When rising latency indicates queuing, lower the limit faster.
- Enforce hard min/max caps.
- Smooth signals to prevent oscillation.

Adaptive limiters do not replace hard resource budgets. If signals are wrong or workloads shift sharply, limiters can overshoot; always enforce a safe maximum and monitor changes.

## 33. Measuring every dimension

Metrics must distinguish where requests were rejected:

| Metric | Meaning |
| --- | --- |
| `admission_allowed_total` | Admitted request count |
| `admission_rejected_total` | Total rejected requests |
| `rate_limited_total` | Rejected due to rate quota |
| `concurrency_limited_total` | Rejected due to in-flight cap |
| `tenant_quota_rejected_total` | Rejected due to tenant budget |
| `downstream_bulkhead_rejected_total` | Rejected due to dependency cap |
| `queue_depth` | Waiting work |
| `queue_wait_seconds` | Queue wait duration |
| `in_flight_requests` | Running requests |
| `limiter_tokens` | Currently available tokens if applicable |
| `limiter_key_count` | Number of active limiter states |
| `downstream_in_flight` | Running operations to dependency |
| `downstream_latency_seconds` | Dependency latency |

Use low-cardinality labels like route template, limit dimension, tenant tier, and dependency name. Never put raw user IDs, tenant IDs, or request IDs into labels.

## 34. Dashboards and alerts

Dashboards should display:

- Arrival rate and accepted rate.
- Rejection rate by reason.
- In-flight requests and concurrency caps.
- Queue depth and queue wait p95/p99.
- Per-tenant quota usage by tier or sampled top-N.
- Downstream concurrency, latency, and error rates.
- CPU, heap, direct memory, threads, and connection pools.
- Limiter key counts, state creation, and eviction rates.

Example alerts:

| Severity | Signal | Action |
| --- | --- | --- |
| Warning | Rejection rate rising steadily | Identify which dimension is hit |
| Critical | Global concurrency at cap and queue growing | Shed load or throttle producers |
| Dependency risk | Downstream latency and in-flight rising together | Lower bulkhead concurrency |
| Memory risk | Queue depth or limiter key count rising fast | Check bounds and key churn |
| Fairness risk | One tenant saturating quota for prolonged periods | Review tier, burst, and reserved capacity |
| Retry storm | Attempt rate rising faster than incoming rate | Cut retries and open circuit breaker |

Do not alert solely on absolute rejection counts. Some rejections may be expected limiter behavior; observe ratios, trends, and SLA impact.

## 35. Runbook when the service is overloaded

When CPU, heap, threads, or connection pools approach limits:

1. Check request rate, accepted rate, and in-flight concurrency.
2. Inspect queue depth, queue wait, and rejections by dimension.
3. Identify high-load routes or request costs.
4. Check per-user and per-tenant fairness.
5. Inspect downstream latency, in-flight counts, and bulkhead saturation.
6. Reduce batch/fan-out sizes or pause background workloads.
7. Enable priority-based load shedding if necessary.
8. Maintain deadlines and retry budgets; never increase retries.
9. Verify resource utilization after load reduction.
10. Only raise limits once capacity is measured and confirmed.

Never increase concurrency simply because queues are growing. Long queues often signal that service rate is below arrival rate; raising concurrency can slow downstreams further and retain even more memory.

## 36. Runbook when one tenant monopolizes capacity

When one tenant impacts others:

1. Verify tenant identity and quota policy.
2. Check rate, concurrency, queue, and cost by tenant tier.
3. Identify the endpoint or job generating load.
4. Check request cost and fan-out.
5. Lower admission or concurrency for that tenant per policy.
6. Protect reserved capacity for critical workloads.
7. Confirm latency recovers for other tenants.
8. Review quotas against actual demand and SLAs.

Do not block an entire tenant just because one of their endpoints exceeds quota if policy allows scoping limits by route/workload class.

## 37. Testing limiters and fairness

Tests should cover:

- Token bucket allows bursts up to capacity while bounding long-term rate.
- Fixed window boundary bursts.
- Sliding window counter across boundaries.
- Concurrent requests competing for tokens.
- Concurrency permits released on success, exception, timeout, and cancellation.
- Requests rejected by a later limiter do not leak reservations from earlier limiters.
- High load from Tenant A does not starve Tenant B.
- Replica scale-up/down and rolling surges do not unexpectedly multiply quotas.
- Distributed limiters handle concurrent updates and store timeouts.
- Unavailable limiter stores follow fail-open/fail-closed policies accurately.
- Key churn does not grow state unboundedly.
- Slow downstreams do not grow queues and retries indefinitely.

Use fake clocks for token refills and deadlines. Use barriers/load tests to induce real contention. Avoid long sleeps in unit tests to measure rate limiters when a ticker can be injected.

## 38. Checklist for limits by request, user, tenant, and downstream

- [ ] Resource bottlenecks to protect are identified.
- [ ] Per-request payload, page size, batch size, and fan-out limits are enforced.
- [ ] Request costs are computed from validated data, never trusted from clients.
- [ ] Per-user keys rely on authenticated identities.
- [ ] Both rate caps and concurrency caps exist for workloads holding resources long.
- [ ] Tenant quotas fit within the global service budget.
- [ ] Fairness, reserved capacity, and clear borrowing policies are defined.
- [ ] Token bucket or sliding/leaky window matches burst policy.
- [ ] Queues bound item count and/or total bytes.
- [ ] Separate bulkheads protect critical downstreams.
- [ ] Downstream rate and concurrency quotas account for all callers.
- [ ] Per-request fan-out and parallelism are capped.
- [ ] Multi-limiter admission has clear reservation/rollback semantics.
- [ ] Local quotas are not confused with global quotas.
- [ ] Distributed limiters have atomic updates and failure policies.
- [ ] Key cardinality, TTL, and maximum state are controlled.
- [ ] Retries have deadlines, backoff, jitter, and attempt budgets.
- [ ] 429/503/413 responses match root causes and include `Retry-After` where appropriate.
- [ ] Metrics separate rejection reasons and avoid raw IDs in labels.
- [ ] Dashboards, alerts, and runbooks exist for overload/fairness.
- [ ] Load tests confirm SLAs, resource headroom, and quotas at maximum replica counts.

Limiting by request, user, tenant, and downstream forms a multi-dimensional admission system. Request limits control single-operation cost; rate limits control velocity; concurrency and queue limits control active and waiting work; tenant quotas ensure fairness; and downstream bulkheads protect dependencies. Token buckets handle bounded bursts, while bounded queues and backpressure prevent overload from turning into memory growth. Across multiple replicas, quotas must be computed cluster-wide or partitioned with headroom. Finally, monitor rejection reasons, queuing, downstream latency, and resource utilization to tune limits to proven SLAs and capacity.
