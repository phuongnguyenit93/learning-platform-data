# Tenant Isolation to Mitigate Noisy Neighbors

In multi-tenant systems, multiple tenants share a single process, thread pool, connection pool, cache, heap, direct memory, and network stack. A tenant sending a traffic burst or running overly heavy tasks can consume most of the shared resources, causing other tenants to experience higher latency or rejections even though their own workloads remain normal. The phenomenon where one tenant degrades service for other tenants is commonly called a **noisy neighbor**.

Tenant isolation is the practice of allocating and limiting resources per tenant so that no single tenant can consume all shared capacity. It requires combining per-tenant quotas with service-wide quotas, bounding pending work, fair scheduling, deadlines, cancellation, and per-tenant observability. Within the **RUNTIME_RESOURCE_MANAGEMENT** module, the goal is to keep threads, CPU, heap, off-heap memory, sockets, connection pools, and queues within budget when load across tenants is uneven.

## 1. How Does a Noisy Neighbor Form?

Suppose a service has 100 workers and shares a 40-connection database pool. Tenant A sends a large batch, generating 80 operations waiting on the database. If the service has no tenant quotas, most workers and connections can be occupied by A's workload. Interactive requests from tenants B and C are forced to wait even though they send few requests.

Noisy neighbors can appear at many layers:

- A tenant generates too many concurrent requests or tasks.
- A tenant sends large payloads that grow heap and direct memory.
- A tenant runs CPU-heavy operations that occupy workers.
- A tenant holds connections or streams for too long.
- A tenant creates excessive cache keys or long-TTL data.
- A tenant generates many retries when a dependency fails.
- A tenant builds a large backlog in a shared queue.

Not every load imbalance is a noisy neighbor. The problem occurs when a tenant consumes resources beyond its planned budget and degrades quality of service for other tenants.

## 2. Tenant Isolation Must Apply Per Resource Type

A single requests/second quota is not enough to protect every resource. A small request and a video-processing request can have vastly different CPU, memory, and I/O costs.

| Resource | Enforceable Limit |
|---|---|
| Request rate | Per-tenant token bucket or rate limiter |
| Concurrent operations | Per-tenant semaphore or concurrency gate |
| Pending tasks | Per-tenant bounded queue |
| CPU | Worker budget, task class, and OS/container CPU quota |
| Heap | Payload/in-flight byte limits, page size, cache weight |
| Direct/off-heap memory | Byte budget and in-flight buffer limits |
| Sockets/connections | Concurrent connections/streams and pool acquisition limits |
| File descriptors | Per-tenant file operation and handle limits |
| Cache | Per-tenant entry/weight quota, TTL, and eviction |
| Retries | Per-tenant retry budget and concurrency cap |

Limits must reflect the true cost of operations. A tenant can stay under its request-rate limit and still cause overload if each request spawns many tasks or holds connections for a long time.

## 3. Distinguishing Tenant Identity from Caller-Supplied Data

Quotas only mean something when requests are attributed to the right tenant. Tenant identity must come from an authenticated identity checked by the authorization layer.

Do not trust a header or query parameter supplied directly by the caller if it can be altered to select another tenant. A safe flow typically looks like:

1. Authenticate credentials/tokens.
2. Extract tenant identity from trusted claims or mappings.
3. Verify the principal is authorized to access that tenant.
4. Attach the tenant context to the request.
5. Use the verified tenant context for rate limits, concurrency gates, cache namespaces, and logs.

If tenant identity can be spoofed, callers can use another tenant's quota or access the wrong data. Resource isolation and data isolation must rely on the same trusted tenant identity.

## 4. Choosing the Right Isolation Level

There are multiple isolation models:

| Model | Organization | Characteristics |
|---|---|---|
| Shared pool with quotas | All tenants share a pool, with per-tenant caps | Resource-efficient, requires fair scheduling |
| Partitioned pool | Pools/queues split by tenant group or workload class | Reduces cross-impact, increases complexity |
| Dedicated resources | Large tenants get dedicated pools, workers, or instances | Strong isolation, high cost |
| Dedicated deployment | Separate processes/containers or clusters | Clearer failure domains, expensive to operate |

You do not need a dedicated pool for every tenant. With many tenants, creating separate thread pools and connection pools per tenant multiplies thread counts, sockets, idle connections, and memory. A shared pool with hierarchical quotas is usually more practical; large tenants or those with special SLA requirements can be placed in dedicated partitions or deployments.

## 5. Using Hierarchical Quotas: Tenant Cap and Global Cap

A tenant quota limits one tenant's consumption. A global cap limits the total load the service can accept across all tenants.

Example:

- Global concurrency: 200 operations.
- Tenant A: at most 30 operations.
- Tenant B: at most 20 operations.
- Tenant C: at most 10 operations.
- Other tenants: default policy.

Tenant caps must never add up to a right to exceed the global cap. Even if each individual tenant still has remaining quota, the service must still reject when global capacity is full.

An admission model usually needs to check both limits. If the tenant cap has no room, do not hold a global permit while waiting for a tenant permit; if the global cap has no room, the caller should not be admitted just because the tenant still has quota.

## 6. Example Global and Per-Tenant Concurrency Gate

The following example uses fail-fast admission: a caller is admitted only if it immediately acquires both a global permit and a tenant permit.

~~~java
final class TenantAdmission {
    private final Semaphore globalPermits =
            new Semaphore(200);

    private final Map<String, TenantLimit> tenantLimits;

    TenantAdmission(Map<String, TenantLimit> tenantLimits) {
        this.tenantLimits = Map.copyOf(tenantLimits);
    }

    Lease tryAcquire(String tenantId) {
        TenantLimit tenant = tenantLimits.get(tenantId);
        if (tenant == null) {
            throw new RejectedExecutionException(
                    "Tenant has no configured resource policy");
        }

        if (!globalPermits.tryAcquire()) {
            throw new RejectedExecutionException(
                    "Service concurrency capacity is full");
        }

        if (!tenant.permits().tryAcquire()) {
            globalPermits.release();
            throw new RejectedExecutionException(
                    "Tenant concurrency capacity is full");
        }

        return new Lease(globalPermits, tenant.permits());
    }
}

record TenantLimit(Semaphore permits) {}

final class Lease implements AutoCloseable {
    private final Semaphore global;
    private final Semaphore tenant;
    private final AtomicBoolean closed = new AtomicBoolean();

    Lease(Semaphore global, Semaphore tenant) {
        this.global = global;
        this.tenant = tenant;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            tenant.release();
            global.release();
        }
    }
}
~~~

This example assumes tenant policies are loaded from a bounded registry and `tenantId` is already authenticated. If acquiring the tenant permit fails after acquiring the global permit, the code immediately releases the global permit. `Lease` ensures both permits are released exactly once.

This is fail-fast admission with no waiting queue. If waiting is needed, enqueue the task into a bounded per-tenant queue and use a dispatcher to acquire global capacity when a worker is ready. Do not block the caller while holding a global permit to wait for a tenant permit.

## 7. Do Not Build Unbounded Tenant Registries

A common mistake is using `ConcurrentHashMap.computeIfAbsent()` to create `Semaphore`, queue, and metrics state for every tenant ID seen in requests.

If tenant IDs can come from unauthenticated input or if the number of tenants is very large, the map can grow without bound. Each entry may retain a `Semaphore`, queue, counters, timers, and metadata.

Maintain a managed tenant registry:

- Only provisioned or authenticated tenants have policies.
- Provide a bounded default policy for small tenants if appropriate.
- Cap the number of active policies in the process.
- Remove state only when there are no active leases, waiters, or pending tasks.
- Never evict state that still has active borrowers/operations.
- Do not emit per-tenant metric labels if cardinality is too large.

Never remove a `TenantLimit` from the map while an operation still holds its semaphore and then create a new `Semaphore` for the same tenant. Two separate gates could simultaneously issue permits and let the tenant exceed its quota.

## 8. Per-Tenant Rate Limits Differ from Concurrency Limits

Rate limits cap how many operations can start per unit of time. Concurrency limits cap how many operations can run simultaneously.

For example, a tenant has a rate limit of 100 requests/second, but each request takes 5 seconds. In-flight operations can climb into the hundreds without a concurrency cap.

Conversely, a concurrency cap of 10 does not limit requests/second if each operation completes in a few milliseconds.

Both are usually needed:

- Rate limits protect work intake speed.
- Concurrency limits protect how many operations hold resources.
- Queue limits protect backlog.
- Deadlines protect request lifetime.

## 9. Per-Tenant Token Buckets

A token bucket grants a tenant a defined average rate and a finite burst. Each request consumes a token; tokens are refilled at a configured rate.

A policy can specify:

- Refill rate: tokens added per second.
- Burst capacity: maximum tokens that can accumulate.
- Cost: tokens consumed per request.
- Retry behavior: reject, return `Retry-After`, or defer when out of tokens.

For workloads with varying costs, heavy requests can consume more tokens than light ones. Cost calculation should rely on trustworthy signals and upper bounds; do not let callers self-report a lower cost than actual usage.

Token buckets should live in a registry with an explicit lifecycle. With multiple replicas, a local token bucket only limits a single process; total rate can scale with replica count.

## 10. Per-Tenant Queues Must Be Bounded

If you only limit active concurrency while enqueueing all tasks into a single shared queue, one tenant can still occupy most of the pending slots.

Options include:

- Separate bounded queues per tenant.
- Separate queues by tenant class or workload class.
- A shared queue with per-tenant item quotas.
- A scheduler with per-tenant pending budgets that selects tasks fairly.

Per-tenant queues must have finite capacity, maximum age, and an overflow policy. When a tenant queue is full, reject or drop only according to work semantics. Never use an unbounded queue per tenant, as total memory remains unbounded.

## 11. Separate Queues Do Not Automatically Guarantee Fairness

Suppose tenants A and B have two separate queues, but the dispatcher always drains all tasks from A before pulling from B. A can still monopolize workers even though the queues are separated.

You need a scheduler that selects the next tenant by policy:

- Round robin: serves tenants with waiting tasks in turn.
- Weighted round robin: higher-weight tenants receive more turns.
- Deficit round robin: accounts for task cost and distributes service using credits.
- Priority classes: distinguishes interactive, batch, and background while keeping quotas within each class.

Fairness must consider both task count and processing cost. A 2-minute batch task is not equivalent to a 2-ms cache read.

## 12. Weighted Fair Scheduling

Weighted fair scheduling allocates capacity by weight. For example, tenant A has weight 2 and B has weight 1; when both have backlogs, A can receive roughly twice as many service turns according to policy.

Weights are not an unlimited entitlement. Global capacity remains the upper bound, and each tenant still has its own concurrency cap.

If tasks have differing costs, use weighted fair queueing or deficit round robin to account for service cost rather than merely counting tasks. For tasks whose cost is hard to estimate upfront, you can use historically measured CPU/I/O time to adjust cost, while preventing tenants from self-declaring a low cost.

## 13. Reserving Capacity for Critical Traffic

A large tenant can consume global permits up to its cap, and if all other tenants send load simultaneously, no capacity may remain for critical traffic.

Options include:

- Reserved capacity for interactive requests.
- Dedicated workers or queues for control-plane/health operations.
- Separate limits for batch and background tasks.
- Per-tenant caps set low enough relative to the global cap to preserve headroom.
- Class-based priority admission with starvation protection.

Do not use reserved capacity to mask misconfigured tenant quotas. Measure utilization and tune reservations to SLAs without leaving excessive capacity idle.

## 14. Thread-Pool and Executor Isolation

A shared thread pool is a shared failure domain. If one tenant's task blocks for a long time, it can occupy workers and delay other tenants' tasks.

Options:

- Separate executors by workload class or tenant group.
- Shared executor with per-tenant admission and fair scheduling.
- Separate pools for CPU-bound and blocking I/O.
- Bounded queues, bounded worker counts, and rejection policies.
- Timeouts/cancellations for tasks waiting on dependencies.

Do not create a dedicated thread pool for every tenant if the tenant count is large. Thread count, stack memory, scheduler overhead, and context switching can outweigh the isolation benefit. For very large tenants, dedicated pools or deployments can be used based on clear thresholds.

## 15. CPU Isolation

CPU-heavy tasks require a concurrency budget matching CPU quotas and workload profiles. If tenant A can submit unlimited compression, encryption, or image-processing tasks, it can drive up CPU utilization and stretch latencies for other tenants.

In the JVM, semaphores and executors bound concurrent task counts, not hard per-tenant CPU quotas. OS schedulers, cgroups/container CPU quotas, or process isolation provide stronger CPU enforcement.

At the application layer:

- Separate CPU-bound workers from blocking I/O workers.
- Set per-tenant concurrency caps.
- Bound task cost or input size.
- Use bounded queues and deadlines.
- Measure CPU time by workload/tenant if appropriate instrumentation exists.
- Cancel tasks that have missed deadlines or are no longer needed.

Do not raise worker counts when CPU quota is already saturated. Doing so increases context switching and queueing without increasing throughput.

## 16. Heap Isolation via In-Flight Data Limits

The JVM heap is generally a shared memory space inside a process. There is no automatic independent per-tenant heap limit simply because an application tracks tenant IDs.

You can control heap indirectly with:

- Maximum request/body size per tenant.
- Concurrent parsing limits.
- In-flight bytes per tenant.
- Page size and batch size limits.
- Cache weights and entry counts.
- Limits on objects retained in queues.
- Streaming instead of buffering entire payloads on the heap.

A tenant sending few requests with huge payloads can still consume significant heap. Therefore, count-based quotas must be paired with byte-based budgets.

## 17. Weighted Byte Permits

When payloads vary in size, one permit per request is insufficient. Memory budgets can be expressed in bytes or chunks.

For example, a gate permits at most 64 MiB of in-flight payloads. A request with an 8 MiB body consumes 8 MiB of budget; a 1 MiB request consumes 1 MiB.

Ensure:

- Measure size before allocating the full payload whenever possible.
- Reject bodies exceeding individual maximums.
- Reserve budget before reading or buffering data.
- Release the exact byte count when the body lifecycle ends.
- Handle cancellations and partial reads.
- Avoid integer overflow when summing bytes or converting units.

If bodies are streamed, budget can be acquired and released per chunk rather than held for the entire body in memory.

## 18. Direct Memory and Pooled Buffers

Direct memory, Netty `ByteBuf`, or buffer pools may reside off-heap, yet remain shared process resources. Request-count tenant quotas do not reflect how much direct memory each request holds.

Control:

- Number of in-flight buffers.
- Total retained bytes.
- Maximum frame/body size.
- Buffer retention duration.
- Queues holding pooled buffers.
- Ownership and release on discard/cancel.
- Allocator/direct memory metrics.

Do not use a simple buffer counter if buffers vary in size. Byte budgets and ownership cleanup must go together.

## 19. Socket and Connection Isolation

Sockets and connections are usually bounded at the process, OS, or pool level. A tenant can open many long-lived streams or hold numerous connections, preventing other tenants from acquiring slots.

Enforce:

- Per-tenant concurrent connection/stream caps.
- Global socket/connection caps.
- Idle timeouts and maximum lifetimes.
- Maximum request/stream durations.
- Per-tenant rate limits on reconnects.
- Cleanup when clients cancel or disconnect.

Do not create a dedicated connection pool for every tenant when tenant counts are large. Pool count, idle connections, maintenance threads, and socket descriptors scale with tenant count.

## 20. Shared Connection Pools with Tenant Quotas

A connection pool has a global maximum of 40. If tenant A is allowed to borrow all 40 connections, tenant B may have no slots left.

You can place a per-tenant active lease cap in front of the pool—for instance, A gets at most 12, B at most 8, and remaining capacity is shared by policy. The global pool still enforces the maximum of 40.

Per-tenant caps should be less than or equal to their allocated budgets and must account for connections held by batch jobs, health checks, and internal operations. When a caller returns a lease, both the tenant permit and the pool connection must be released according to lifecycle.

Do not hold a connection while waiting on another dependency or during retry backoff. Return connections promptly once the database/network phase ends.

## 21. Isolating Database Workloads

A shared database can be impacted by a noisy neighbor via heavy queries, large scans, or long-held transaction locks.

At the application layer:

- Bound concurrent queries per tenant.
- Bound query timeouts and transaction deadlines.
- Set maximum page sizes and batch sizes.
- Bound transaction durations.
- Separate read-heavy and write-heavy workloads if needed.
- Monitor connection waits, query latency, and lock waits by tenant/workload class.
- Do not retry unsafe queries or transactions with unknown outcomes.

The database also needs its own mechanisms such as resource groups, workload management, or connection limits if supported. Application-level semaphores do not replace quotas and isolation on the database server.

## 22. Isolating HTTP Downstreams

A tenant may generate heavy calls to a shared downstream or to a slow tenant-specific downstream. Use per-tenant and global gates to limit concurrency, alongside timeouts for pool acquisition, connect, response, and body reading.

Distinguish between:

- Tenant cap: limits one tenant's requests.
- Dependency cap: limits total requests to a downstream.
- Connection pool cap: limits transport connections.
- Rate limit: limits request starts over time.
- Retry budget: limits extra attempts.

If all tenants share one HTTP client, keep its connection pool bounded and enforce quotas at the request layer. If a dependency imposes per-tenant quotas, reflect those quotas in policy rather than relying solely on global limits.

## 23. Cache Isolation

A tenant can create millions of cache keys or store large values, evicting other tenants' entries from a shared cache.

Mitigations:

- Namespace keys by authenticated tenant.
- Enforce entry count or weight quotas per tenant.
- Enforce maximum value sizes.
- Configure TTLs and eviction policies.
- Limit cache miss fan-out.
- Coalesce concurrent loads for the same key.
- Monitor hit ratios, evictions, and bytes by tenant class.

Never create unbounded cache maps or schedulers for arbitrary tenant IDs. If a cache stores closeable resources, the removal path must retire/close them under the ownership contract rather than just deleting the key.

## 24. Per-Tenant Retry and Timeout Budgets

A failing tenant can generate numerous retries and consume capacity needed by other tenants. Set:

- Per-tenant max attempts.
- Per-tenant retry budget or retry ratio.
- Global retry budget per dependency.
- Per-tenant retry concurrency cap.
- Overall deadline for the logical request.
- Backoff and jitter.
- Idempotency for operations with side effects.

When tenant A exhausts its retry budget, prevent A's retries from continuing to consume global workers or connections. Retry traffic can use a separate queue/worker class with smaller limits than initial requests.

## 25. Deadlines and Cancellation Free Up Quotas

An expired request should not continue holding a waiter slot, connection lease, or buffer if the operation can be safely stopped.

Propagate deadlines across queues and downstream calls. When a deadline expires:

1. Stop starting new phases.
2. Send cancellation to running operations if the API supports it.
3. Wait for the owner to actually stop accessing resources.
4. Release tenant/global permits.
5. Clean up bodies, buffers, connections, and task metadata.
6. Record timeouts/cancellations by tenant class.

A caller timeout does not prove the underlying task has stopped. Do not release permits just because a `Future` wrapper completed with timeout if the transport operation still occupies capacity.

## 26. Bulkheads by Tenant and Dependency

A bulkhead isolates a slice of capacity so failures or high load in one group do not spread across the system.

Multiple layers can be combined:

- Per-tenant concurrency gate.
- Per-dependency global gate.
- Separate executors for CPU-bound and blocking I/O.
- Bounded queues by tenant or workload class.
- Retry bulkhead.
- Connection pool and stream limits.

If tenant A slows down a dependency, A's gate fills and rejects A early while tenant B still retains quota. If the downstream dependency itself is failing globally, the global gate and circuit breaker protect the service from admitting load from all tenants.

## 27. Per-Tenant or Per-Dependency Circuit Breakers?

A per-tenant circuit breaker can isolate a tenant experiencing specific errors, but creates substantial state and cardinality. A per-dependency circuit breaker reflects shared endpoint health, but can open for every tenant when only one tenant triggers errors.

Scope breakers by failure domain:

- Tenant-specific credential/config failures: per-tenant breaker or health state if tenant counts and lifecycles are bounded.
- Shared downstream endpoint failures: per-dependency breaker.
- Downstream-enforced per-tenant quotas: per-tenant rate limit/breaker key.
- Service-wide failures: global breaker/load shedding.

Do not create unbounded breakers for arbitrary tenants. Breaker registries need bounded cardinality, safe expiry, and must never delete state while operations are active.

## 28. Failure Isolation When a Tenant Sends Malformed or Oversized Payloads

A large or malformed payload can make parsers consume excessive CPU/heap or throw repeated exceptions. Bound inputs before deep parsing:

- Maximum compressed and decompressed sizes.
- Maximum nesting depth or element counts.
- Parse concurrency.
- Per-tenant malformed request rate.
- CPU/time budget for validation.
- Maximum temporary buffer size.

Do not let repeated bad requests emit unbounded logs/stack traces. Record bounded metrics and rate-limit alerts.

## 29. Dynamic Quotas and Adaptive Admission

Static quotas are simple and predictable, but may not fit well when tenants burst or dependency capacity fluctuates.

Dynamic quotas can be driven by:

- Tenant SLA or plan.
- Current dependency capacity.
- Replica count and global budget.
- p95/p99 latency.
- Error rates and queue age.
- CPU/memory load.
- Reserved capacity for critical traffic.

When adjusting quotas, rate-limit changes and enforce minimums/maximums. Do not raise quotas merely because queues are full; if a dependency is saturated, raising quotas amplifies overload.

When lowering a quota below currently held permits, do not forcibly revoke active permits. Block new acquisitions until active counts drop below the new limit.

## 30. Local Quotas vs. Distributed Quotas

A JVM semaphore only bounds a single process. With 8 replicas where each grants tenant A 20 operations, tenant A can reach 160 total operations.

Three approaches:

- Divide local quotas by maximum replica count to approximate the global budget.
- Use a centralized/distributed rate limiter or quota coordinator.
- Have the downstream enforce the global quota while local gates act as an extra protection layer.

Distributed quotas introduce network latency and another dependency; if the coordinator fails, decide between fail-open and fail-closed by criticality. For highly sensitive resources, downstream enforcement is usually the ultimate reliable safeguard.

## 31. Do Not Use Unbounded Tenant IDs as Metric Labels

Per-tenant metric labels can create huge cardinality. Each tenant can generate multiple time series across metrics and label combinations, consuming excessive memory/CPU in Prometheus or metrics backends.

Instead:

- Use tenant tier, region, workload class, or bounded cohorts as labels.
- Track top-N tenants via logs/traces or bounded summary tables.
- Use sampling for tenant-level diagnostics.
- Cap the number of tenants exported with detailed metrics.
- Never put tenant IDs, user IDs, or request IDs into labels if cardinality is uncontrolled.

Tenant identity can still appear in controlled logs/traces with appropriate access controls, while avoiding logging payloads or sensitive data.

## 32. Metrics to Detect Noisy Neighbors

Track resource usage by tenant or tenant class:

| Metric | Meaning |
|---|---|
| `tenant_requests_total` | Requests received by tenant class |
| `tenant_rate_limited_total` | Rate-limited requests |
| `tenant_active_operations` | Running operations |
| `tenant_pending_tasks` | Waiting tasks |
| `tenant_queue_wait_seconds` | Wait time |
| `tenant_rejected_total` | Rejected admissions |
| `tenant_inflight_bytes` | Retained payload/buffer bytes |
| `tenant_connection_leases` | Borrowed connections/streams |
| `tenant_cpu_time_seconds` | Estimated/measured CPU time |
| `tenant_retry_attempts_total` | Retry attempts |
| `tenant_deadline_exceeded_total` | Requests exceeding deadline |
| `tenant_cache_weight` | Cache weight occupied by tenant |
| `global_capacity_available` | Remaining service-wide capacity |

Metric names are suggestions. For detailed tenant-level metrics, use sampling or bounded top-N; overall dashboards should use low-cardinality labels.

## 33. Analyzing Noisy Neighbors Across Multiple Signals

A tenant with a high request count is not necessarily a noisy neighbor if each request is very lightweight. Combine:

- Request rate and concurrency.
- Average/p95/p99 operation duration.
- CPU time or CPU-heavy task count.
- In-flight bytes and payload size.
- Connection hold time.
- Queue age and rejections.
- Retry rate.
- Cache weight and evictions.
- Dependency error rate.

Compare consumption against quotas and service objectives. A tenant consistently using near 100% of its quota may represent valid demand needing capacity planning; a tenant hitting quota and receiving rejections shows controlled overload; if other tenants' latencies rise concurrently, investigate shared resource saturation.

## 34. Testing Tenant Isolation

Isolation tests must run multiple tenants concurrently, not just one tenant in isolation.

Scenarios:

1. Tenant A hits its concurrency cap while B can still acquire its own quota.
2. Tenant A fills its queue while B is still admitted within its capacity.
3. Combined tenant load hits the global cap and admission rejects per policy.
4. Tenant A sends large payloads and A's byte budget enforces limits.
5. Tenant A retries continuously without consuming B's retry budget.
6. A shared dependency slows down and the global bulkhead/circuit breaker engages.
7. Invalid or unauthenticated tenant IDs do not create policy state.
8. Tenant registry reaching its cap does not grow memory indefinitely.
9. Lowering quota while operations are active does not break existing leases.
10. Autoscaling replicas does not unexpectedly exceed the global budget.
11. Cancellations/timeouts properly return permits and buffers.
12. Fair schedulers prevent small tenants from suffering long-term starvation.

Measure p95/p99 latency by tenant class and global resource usage. Single-tenant tests cannot uncover noisy-neighbor problems.

## 35. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Global limit only | Large tenant can consume all capacity | Add per-tenant quotas |
| Per-tenant limits only | Combined load exceeds global capacity | Combine with global cap |
| Tenant ID read from untrusted header | Quota bypass or wrong-tenant access | Derive from authenticated identity |
| Shared queue without fairness | One tenant occupies pending slots | Per-tenant queues/quotas and fair scheduling |
| Dedicated pool per tenant | Threads/sockets/idle connections grow with tenant count | Shared pool with lease caps or bounded partitions |
| Semaphore without waiter cap | Waiting callers grow unboundedly | Bounded waiter admission |
| Count quota for varying payload sizes | Tenant retains excessive memory | Byte-weighted budgets |
| Limiting request rate only | Slow operations inflate in-flight count | Add concurrency caps and deadlines |
| Treating local quota as global | Total quota scales with replicas | Allocate per replica or use distributed enforcement |
| Per-tenant metric labels for all tenants | Cardinality explosion | Bounded cohorts/top-N |
| Evicting active tenant state | Two gates coexist, bypassing quotas | Retire state only after leases/waiters drain |
| Retries without tenant budgets | One failing tenant causes a retry storm | Per-tenant and global retry budgets |
| Raising quotas when dependency is saturated | Overload spreads | Verify downstream headroom first |

## 36. Tenant Isolation Design Process

1. **Authenticate tenant identity:** derive from verified principal/claims.
2. **Map resources:** CPU, heap, direct memory, queues, threads, sockets, pools, and caches.
3. **Define global budgets:** maximum capacity the service is permitted to consume.
4. **Define tenant quotas:** rate, concurrency, pending tasks, and in-flight bytes.
5. **Select isolation level:** shared pool, partitioned pool, or dedicated resources.
6. **Select scheduler:** round robin, weighted fair, or deficit round robin when backlogs occur.
7. **Attach deadlines/cancellations:** prevent expired tasks from holding capacity.
8. **Manage state:** bounded tenant registry, safe lifecycle, and eviction.
9. **Coordinate resilience:** bulkheads, circuit breakers, retry budgets, and load shedding.
10. **Observe and test:** metrics by tenant class, top-N diagnostics, and multi-tenant load tests.

## 37. Review Checklist

- [ ] Tenant identity comes from verified authentication/authorization.
- [ ] Both global capacity caps and per-tenant quotas exist.
- [ ] Rate limits, concurrency limits, queue limits, and byte budgets are distinguished.
- [ ] Pending queues enforce capacity and maximum age.
- [ ] Schedulers prevent high-load tenants from monopolizing workers or queues.
- [ ] CPU-bound and blocking I/O have appropriate worker budgets.
- [ ] Heap/direct memory enforce byte/in-flight budgets.
- [ ] Sockets, connections, and streams have both global and tenant caps.
- [ ] Shared connection pools enforce per-tenant borrower quotas.
- [ ] Caches enforce namespaces, weight/entry limits, and TTLs.
- [ ] Retries enforce per-tenant and global budgets plus deadlines.
- [ ] Timeouts/cancellations clean up by owner and return permits.
- [ ] Tenant registries/breakers/cache state have bounded cardinality.
- [ ] Local quotas account for replica counts; global enforcement has a clear owner.
- [ ] Quota changes do not forcibly close in-use resources.
- [ ] Metrics do not produce unbounded tenant label cardinality.
- [ ] Multi-tenant load tests validate p95/p99 isolation.

Tenant isolation requires both individual limits and service-wide limits. Per-tenant quotas prevent one tenant from claiming too much capacity; global caps protect dependencies and the process; bounded queues with fair schedulers keep backlogs within budget. Bind quotas to authenticated tenant identities, account for bytes and resource hold durations, maintain bounded registries, and load-test multiple tenants concurrently to catch noisy neighbors before they impact other tenants.
