# Fallbacks with CPU, Memory, and Time Budgets

## 1. A Fallback Is Another Execution Path That Also Consumes Resources

A fallback is an alternative behavior when the primary operation cannot complete. For example, a service may return stale cached data, a reduced response, a business-approved default result, or switch to a backup source. Fallbacks keep partial functionality alive when a dependency fails or overloads.

However, fallbacks are not free. They can perform extra computation, read caches, call other services, build new responses, hold buffers, and occupy workers. When a primary dependency fails, requests needing fallbacks often surge simultaneously. If fallbacks are unbounded, they can trigger a secondary load spike and exhaust the very CPU, heap, or threads the service needs to recover.

A safe fallback must have dedicated budgets for:

- **CPU/work:** bound complexity, item counts, operations, or allowed concurrency.
- **Memory:** bound payloads, buffers, allocated objects, and total active fallbacks.
- **Time:** bound wait times, execution durations, and remaining deadlines.

These budgets must apply both per request and across the entire service. Per-request limits alone can still exceed capacity when thousands of requests fall back at once.

## 2. Fallbacks Must Have Explicit Business Conditions

Not every failure suits a fallback. Before choosing an alternative path, classify the cause:

| Situation | Is a Fallback Usually Appropriate? | Handling Approach |
|---|---|---|
| Timeout or transient failure of a read dependency | Possibly | Return stale cache within freshness window or reduced response |
| Circuit breaker is open | Possibly | Skip primary call and run a bounded fallback |
| Rate limit/quota exceeded | Possibly | Return degraded result or fail fast; avoid calling an equivalent overloaded dependency |
| Cache miss and source of truth unreachable | Depends on business rules | Return unavailable if no valid substitute exists |
| Validation/input error | Usually no | Return input error; fallback cannot fix invalid requests |
| Authentication/authorization failure | Never bypass checks | Fail closed; never return defaults that could leak data |
| Caller cancelled or deadline expired | No | Stop work and clean up |
| Transaction with side effects and unknown outcome | No blind retry/fallback | Use idempotency, status lookup, or reconciliation |

Fallbacks must preserve semantics. For instance, returning a default `0` for a financial calculation could be mistaken for a real figure; returning stale inventory could cause overselling; bypassing authorization could expose data. When no safe alternative exists, returning a clear error is better than fabricating a false result.

## 3. Distinguishing Fallback, Retry, and Failover

- **Retry:** re-execute the same operation after an error, usually with backoff and a retry budget.
- **Fallback:** return an alternative result or behavior when the primary operation cannot complete.
- **Failover:** switch to another instance/replica/region of the same capability.
- **Degraded response:** reduce detail or freshness while still fulfilling part of the business need.
- **Fail fast:** reject early when no capacity remains or correctness cannot be ensured.

Failover can be a form of fallback, yet calling another replica still consumes network, connections, and that replica's capacity. Never treat failover as free or automatically safe when replicas share the same database or network path.

Do not chain retry -> fallback -> retry again without an overall budget. Every attempt, queue wait, fallback computation, and cleanup consumes deadline and resources.

## 4. Overall Budget and Fallback Budget

A request has an overall deadline and resource budget. The primary path consumes part of it; the fallback may only use what remains. This can be modeled as:

\[
T_{fallback} \le T_{remaining} - T_{cleanupReserve}
\]

\[
M_{fallback} \le M_{requestRemaining}
\]

\[
W_{fallback} \le W_{requestRemaining}
\]

Where:

- `T_remaining`: time remaining before the overall deadline.
- `T_cleanupReserve`: time reserved to close resources, return leases, and finish the response.
- `M_requestRemaining`: remaining memory budget for the request or operation.
- `W_requestRemaining`: remaining work budget, expressed in permitted work units or concurrency.

Beyond per-request budgets, the service must bound total in-flight fallbacks, total bytes, and fallback rates. Per-request limits alone can still be multiplied many times by concurrent requests.

A request must not receive a fresh full budget when switching from primary to fallback. The fallback continues under the same operation's deadline and quotas.

## 5. CPU Budget: Bound Work Instead of Assuming Arbitrary CPU Preemption

Java does not provide a portable mechanism to assign an exact per-request CPU time limit and forcibly halt computation when exceeded. `ThreadMXBean` can measure a thread's CPU time if the JVM supports and enables it, but measurement is not admission control and cannot replace algorithmic bounds.

In practice, control CPU with predictable bounds:

- Cap the number of records, items, rows, or elements processed in a fallback.
- Cap fan-out branches and recursion depth.
- Use bounded algorithms; avoid sorting/scanning entire datasets when only a summary is needed.
- Limit concurrent fallback tasks with a dedicated bulkhead.
- Use executors with finite worker counts and bounded queue capacities.
- Reject or return a reduced response when the work budget runs out.
- Leave CPU headroom for critical requests, health checks, and cleanup.

For example, a statistics fallback might sum records from a sample of at most 1,000 items instead of scanning millions of records. If business rules forbid sampling, the fallback should return unavailable rather than computing beyond budget.

Container or cgroup CPU quotas bound the process/container overall. They do not carve out a separate quota for fallbacks; application-level bulkheads, priorities, or worker pools are needed to keep fallbacks from starving the primary path of CPU.

## 6. Memory Budget: Bound Both Single Responses and Aggregate In-Flight Data

Fallbacks are typically triggered while the system is under stress, so avoid creating extra copies of large payloads. For instance, if the primary response already holds a 20 MiB `byte[]`, and the fallback re-serializes it to a `String` and then builds another byte array for the HTTP response, temporary memory can multiply several times beyond the original payload.

Set limits on:

- Maximum bytes of a single fallback response.
- Maximum bytes or items read from cache/storage by the fallback.
- Maximum buffer count and chunk size.
- Maximum concurrent fallback operations.
- Total weighted bytes retained across all active fallbacks.
- Maximum queue bytes if fallbacks must wait for workers.

For large data, stream in fixed-size chunks instead of materializing everything onto the heap. If returning stale cache, prefer immutable values and avoid copying whole object graphs. If transformation is required, count both source and destination buffers simultaneously in the peak budget.

Cache weight is an estimate, not exact retained heap size. Calibrate with a profiler and reserve headroom for object metadata, allocators, and requests holding references after cache entries are evicted.

## 7. Weighted Memory Budgets for Fallbacks

When payloads vary in size, counting operations is insufficient. You can reserve a byte budget before building responses or buffers. Example fail-fast counter:

```java
final class FallbackByteBudget {
    private final long limit;
    private final AtomicLong reserved = new AtomicLong();

    FallbackByteBudget(long limit) {
        if (limit <= 0) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    Lease tryReserve(long bytes) {
        if (bytes <= 0 || bytes > limit) return null;
        for (;;) {
            long current = reserved.get();
            if (bytes > limit - current) return null;
            if (reserved.compareAndSet(current, current + bytes)) {
                return new Lease(this, bytes);
            }
        }
    }

    private void release(long bytes) {
        long remaining = reserved.addAndGet(-bytes);
        if (remaining < 0) throw new IllegalStateException("Budget released twice");
    }

    static final class Lease implements AutoCloseable {
        private final FallbackByteBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(FallbackByteBudget owner, long bytes) {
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

Usage:

```java
FallbackByteBudget.Lease lease = byteBudget.tryReserve(estimatedBytes);
if (lease == null) {
    throw new RejectedExecutionException("Fallback byte budget exhausted");
}

try (lease) {
    Response response = buildFallbackResponseWithinLimit();
    writeResponseToClient(response); // Consume payload before releasing the lease.
}
```

This is application-level admission budgeting. `estimatedBytes` should reflect expected allocation/retained charge with a headroom factor; if an allocator rounds to size classes, reserve the rounded amount or include overhead. The example writes the response inside the scope so the lease stays alive while the payload is consumed. If a method returns a response object retaining the payload outside the scope, transfer lease ownership with the response wrapper and release it when the response is written/closed—never close it immediately on method return. For async streams, the stream owner releases the lease when the stream closes or is cancelled.

Using `degradedSmallResponse()` when the budget runs out is safe only if that reduced response has valid semantics and does not itself require the exhausted quota. If no smaller fallback exists, fail fast.

## 8. Dedicated Concurrency Budgets and Bulkheads for Fallbacks

Fallbacks should have concurrency limits separate from the primary path so an error wave does not consume all workers/connections. Example:

```java
final class FallbackGate {
    private final Semaphore permits;

    FallbackGate(int maxConcurrent) {
        if (maxConcurrent <= 0) throw new IllegalArgumentException();
        this.permits = new Semaphore(maxConcurrent);
    }

    Lease tryAcquire() {
        if (!permits.tryAcquire()) return null;
        return new Lease(permits);
    }

    static final class Lease implements AutoCloseable {
        private final Semaphore permits;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(Semaphore permits) { this.permits = permits; }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) permits.release();
        }
    }
}
```

This gate is fail-fast so it creates no new waiter queues. If waiting is necessary, cap waiter counts separately and use the remaining deadline; a timeout alone does not bound how many threads can wait.

Permits must track the actual operation. If the caller times out while the worker is still running, the caller must not release the permit early. The worker or resource owner holds the lease until the fallback stops and cleanup finishes. For async tasks rejected before starting, the caller/coordinator still owns the lease and must release it because the task will not run `finally`.

A fallback bulkhead should have its own executor/queue without exceeding the global process budget. Splitting pools creates no extra CPU or memory; it only partitions existing capacity and protects the primary path from having fallbacks consume all quotas.

Bulkhead limits usually apply within a single JVM. With 10 replicas each allowing 6 concurrent fallbacks, the fleet can run up to 60 fallback operations. Compute `replicas × perProcessLimit`, including rollout overlap and autoscaling, and compare against the fallback dependency's capacity. If that dependency sustains only 24 concurrent requests, lower each replica's limit or enforce quotas/admission control at a shared gateway/service.

## 9. Time Budget: Use Remaining Deadline

A fallback should run only if enough time remains to execute and return a response. For example, a request has a 1-second deadline and primary took 780 ms. If 80 ms are needed for cleanup and 40 ms to serialize/send the response, at most about 100 ms remain for the fallback.

Rules:

1. Use an overall deadline measured by a monotonic in-process clock.
2. Compute `remaining = deadline - now` after primary failure.
3. Subtract cleanup/response reserves.
4. Choose a fallback timeout that does not exceed the remaining time.
5. Do not enqueue a fallback if queue wait may exceed the budget.
6. When the deadline expires, cancel the fallback and child operations.
7. Return resource permits only after the operation actually stops.

Never set an independent fallback timeout longer than the request deadline. Never schedule another retry/fallback when remaining budget is below minimum useful work.

## 10. Example Deadline Helper and Fallback Timeout

Example helper using `System.nanoTime()` for a finite budget:

```java
final class RequestDeadline {
    private final long endNanos;

    private RequestDeadline(long endNanos) { this.endNanos = endNanos; }

    static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long nanos = budget.toNanos();
        if (nanos <= 0 || nanos > Long.MAX_VALUE / 2) {
            throw new IllegalArgumentException("budget is too large");
        }
        return new RequestDeadline(System.nanoTime() + nanos);
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }
}
```

`Duration.toNanos()` can throw `ArithmeticException` for very large durations; production code should validate/catch. Never transmit `endNanos` over the network because `nanoTime()` is meaningful only in the current process's clock domain. Across service boundaries, pass a deadline timestamp or remaining budget per protocol, then convert to a local monotonic deadline.

Example deciding whether to run a fallback:

```java
long remaining = deadline.remainingNanos();
long cleanupReserve = Duration.ofMillis(40).toNanos();
long maxFallback = Duration.ofMillis(150).toNanos();
long usable = Math.min(maxFallback, remaining - cleanupReserve);

if (usable <= 0) {
    throw new TimeoutException("No time budget left for fallback");
}

FallbackGate.Lease lease = fallbackGate.tryAcquire();
if (lease == null) throw new RejectedExecutionException("Fallback full");
try (lease) {
    Response response = runFallback(Duration.ofNanos(usable));
    writeResponseToClient(response);
}
```

`runFallback()` must have its own timeout/cancellation API and hold the lease until computation genuinely stops. Writing the response inside the scope illustrates gate hold duration. If the method only times out the caller while the task keeps running, replace this synchronous example with an operation handle managing ownership until worker completion. If returning a stream or future that still holds resources, transfer the lease to the async owner and release only after the operation ends.

## 11. Falling Back to Stale Cache

A common option is returning stale cached data when the source of truth is temporarily unreachable. This works when business rules tolerate data staleness and enforce explicit max stale ages.

Every cached value should carry metadata:

- `loadedAt` or `sourceVersion`.
- `freshUntil`: timestamp until which data is considered fresh.
- `staleUntil`: latest timestamp at which serving stale data is allowed.
- `schemaVersion` and data provenance.
- Tenant/authorization scope if the value depends on access rights.

Decision table:

| State | Behavior |
|---|---|
| Fresh | Serve cache normally |
| Stale within `staleUntil` and permitted by business rules | Serve stale, mark stale metadata, and trigger bounded refresh |
| Past `staleUntil` | Do not serve; use another valid fallback or return unavailable |
| Cache miss | Use primary/loader within deadline; if source fails, fail per policy |
| Caller unauthorized to read | Never use cache to bypass authorization; return permission error |

Never treat a cache hit as proof that data is business-valid. Transaction prices, permissions, or payment states may forbid stale reads even when a cache entry exists.

## 12. Fallbacks Must Not Trigger Cache Stampedes

When the primary source fails, many requests may simultaneously request refreshes for stale entries. If every request triggers its own refresh, the fallback creates a burst hitting the degraded source.

Mitigations:

- Per-key single-flight so only one refresh per key runs in the process.
- Global loader bulkhead across different keys.
- Bounded queues and waiter caps.
- Jittered refresh times to avoid synchronized expiration.
- Rate limits on refreshes and total downloaded bytes.
- Serve stale values within the freshness window if business rules allow.
- Stop refreshes when the circuit breaker is open or retry budgets run out.

Single-flight coalesces only identical keys within its scope; many distinct keys can still trigger many refreshes. With multiple replicas, each JVM has its own single-flight, so fleet-wide load can exceed a single-process limit.

## 13. Fallbacks Must Not Call the Failing Dependency Again

A fallback often fails if it depends on the same failing resource. For example, the database connection pool is exhausted, yet the fallback queries another database through the same pool; or primary HTTP times out, yet the fallback calls another endpoint on the same host and connection pool.

Inspect the dependency graph:

- Does the fallback call back into the primary dependency?
- Do both endpoints share a database, network, DNS, credentials, or connection pool?
- Does the fallback use a separate executor/queue while still sharing process CPU/memory?
- Does the fallback add load to a dependency already near saturation?
- When the fallback fails, does the system stop or trigger a second-tier fallback?

Never design unbounded fallback chains. A request should have one clear degraded path and one terminal outcome: return a valid stale/partial/default result or fail fast.

## 14. Multi-Tier Fallbacks and Load Amplification Risk

Suppose primary A times out. Fallback B calls service C; C times out and calls fallback D. A single request ends up spawning multiple operations instead of one. Under heavy load, total calls and workers grow via fan-out.

Safe design:

- Enforce a maximum fallback depth, typically allowing only one alternative tier.
- Share one request deadline across all tiers.
- Give each dependency its own concurrency/rate budget.
- Never retry the same dependency from a fallback if blocked by a circuit breaker.
- Never run speculative/hedged calls when the request is near budget exhaustion or the dependency is overloaded.
- Record the fallback chain and stop reason.

If business requirements mandate multi-tier fallbacks, explicitly model the dependency graph and aggregate work/memory/time budgets before implementation.

## 15. CPU-Bound and I/O-Bound Fallbacks Need Different Policies

CPU-bound fallbacks use CPU to compute—such as summarizing cached items or building a reduced response. Bound them via worker count, work units, input sizes, and algorithms with predictable complexity.

I/O-bound fallbacks wait on another dependency or storage system. Bound them via dedicated connection pools, acquisition timeouts, request timeouts, in-flight caps, and deadlines. Never add unbounded threads just because an operation mainly waits on I/O.

A fallback can combine CPU and I/O—such as downloading a backup file and decompressing/transforming it. Budget network concurrency, downloading bytes, decompressed bytes, CPU transformation, and total time.

## 16. Priority and Reserving Capacity for the Primary Path

Fallbacks should not consume all remaining capacity. A service can reserve most workers/CPU/memory for the primary path and a smaller share for fallbacks, health checks, cleanup, and the control plane.

For example, a service with 40 worker slots might allow up to 28 for primary, 6 for fallbacks, and the remainder for maintenance/health/other work. These are only examples; sizing must rely on load tests and dependency capacity.

A dedicated fallback bulkhead is insufficient if primary and fallback share an unbounded executor, buffer pool, or connection pool. Inspect shared resources as well and enforce global process caps.

Priority scheduling helps critical requests run first, but must avoid starving lower classes. Use quotas/weighted fairness and measure queue wait per class.

## 17. Circuit Breakers and Fallback Budgets

A circuit breaker stops calls to a primary dependency when error rates cross thresholds. When open, requests go straight to fallbacks without issuing more primary calls.

However:

- A circuit breaker does not limit how many fallbacks run concurrently.
- Half-open probes need very small concurrency to test recovery.
- Fallbacks can overload caches or backup replicas.
- Circuit breaker states can differ across replicas.
- When the circuit closes again, primary traffic can surge abruptly.

Combine circuit breakers with fallback gates, byte budgets, deadlines, and rate limits. When the fallback budget runs out, fail fast or return a cheaper degraded response if one exists; never create unbounded waiting queues.

## 18. Distinguishing Fallback Success from Primary Success

Clients or callers must know when a response came from a fallback if that affects semantics. You can use controlled internal metadata or HTTP headers:

- `degraded=true` or response mode.
- `dataAge`/`staleAt` for stale data.
- `source=cache`/`source=replica` in internal telemetry.
- `fallbackReason` as a standardized error code.

You do not necessarily expose internal details or dependency names in public responses. However, logs, traces, and metrics must distinguish primary success, fallback success, fallback rejection, and fallback failure.

Never return HTTP 200 with a default body if the client will interpret it as an exact result with no metadata to tell them apart. Status codes and response contracts must reflect actual data guarantees.

## 19. Fallbacks and Sensitive Data

Fallbacks must never relax authentication, authorization, or tenant isolation. Stale caches must preserve key scoping and access rights; a cache key missing tenant/user dimensions can leak another user's data.

For sensitive data:

- Never use a global default containing personal information.
- Never return cached values if current permissions are not verified per policy.
- Never log payloads or tokens in fallback errors.
- Never pull data from a replica/region with a different classification or residency without authorization.
- Never serve stale values when business logic requires the latest state.

Fallbacks must fail closed when permissions or integrity cannot be verified. Availability must never be traded for returning wrong data.

## 20. Testing Fallback Budgets

A test suite should verify both eligibility conditions and resource limits:

1. Transient primary failure with stale value inside freshness window: returns stale per contract.
2. Stale value past `staleUntil`: does not return old data.
3. Authorization/validation failure: does not run fallback to bypass errors.
4. Caller cancellation/expired deadline: fallback never starts or cancels immediately.
5. Fallback gate full: rejects fast without creating unbounded waiters.
6. Byte budget full: does not allocate large payloads; chooses valid small response or rejects.
7. Oversized payload: rejects before making large copies or decompressions.
8. CPU work limit reached: stops computation at checkpoint or returns partial response per policy.
9. Fallback worker timeout: caller stops waiting while permit releases only when worker genuinely stops.
10. Executor rejects before task starts: reservation is cleaned up by caller/coordinator.
11. Many concurrent fallbacks: concurrency and aggregate bytes never exceed budgets.
12. Many concurrent stale keys: per-key single-flight refreshes and global bulkhead still hold.
13. Circuit open: primary is not called; fallback still obeys budgets.
14. Fallback sharing primary pool: tests detect correlated failure and avoid loops.
15. Fallback chain exceeds depth: request terminates per policy.
16. Stale/default responses are properly marked and not mistaken for fresh.
17. Soak test with continuous primary failure: CPU, heap, queues, threads, and connections remain stable.

Use latches/barriers to create concurrent requests, fake clocks for deadlines, and controllable fallback operations to verify permit lifetimes. Measure peak bytes and in-flight counts during the test rather than checking state only after all requests finish.

## 21. Metrics and Alerting

Track primary and fallback paths separately:

| Metric | Meaning |
|---|---|
| `fallback_requested_total` | Number of times fallback was requested |
| `fallback_started_total` | Number of fallbacks actually started |
| `fallback_success_total` | Number of fallbacks returning valid results |
| `fallback_failure_total` | Number of failed fallbacks |
| `fallback_rejected_total` | Number of fallbacks rejected due to exhausted budget/capacity |
| `fallback_in_flight` | Currently running fallbacks |
| `fallback_queue_depth` | Tasks waiting for fallback workers |
| `fallback_queue_wait` | Wait time for workers/permits |
| `fallback_duration` | Fallback execution duration |
| `fallback_bytes_reserved` | Total byte budget currently reserved |
| `fallback_response_bytes` | Fallback response size |
| `fallback_work_units` | Items/records/operations processed |
| `fallback_deadline_exceeded_total` | Fallbacks missing deadlines |
| `fallback_stale_served_total` | Times stale data was served |
| `fallback_depth_exceeded_total` | Times overly deep fallback chains were blocked |
| `primary_circuit_open_total` | Times the primary circuit was open |

Correlate with CPU utilization/throttling, heap used/committed, direct memory, allocation rate, GC pauses, thread counts, executor queues, connection pool active/pending, and downstream latency.

Alert when fallback rates rise alongside primary failures, fallback in-flight nears its ceiling, byte budgets remain heavily used, fallback rejections increase, response sizes or p99 durations cross thresholds, CPU throttling/GC spikes, or stale age approaches `staleUntil`.

Never use request IDs, user IDs, or arbitrary keys as metric labels. Use bounded-cardinality fallback modes, reason codes, dependency names, and workload classes.

## 22. Common Mistakes

- **Treating fallbacks as free:** they still consume CPU, memory, threads, and I/O. Give them separate budgets.
- **Limiting per request only:** many concurrent requests still push aggregate load past capacity. Add global bulkheads and byte budgets.
- **Fallback calling the failing dependency again:** creates failure loops and adds load. Inspect the dependency graph.
- **Retry then fallback then retry again:** multiplies operations. Share one deadline and retry budget.
- **Fallback without its own timeout:** workers hold resources indefinitely. Use remaining deadline.
- **Releasing permits on caller timeout:** workers may keep running. Have resource owners release after actual cleanup.
- **Using unbounded queues for fallbacks:** backlogs retain payloads and request contexts. Bound queues or fail fast.
- **Counting tasks only:** large payloads can still exhaust heap. Bound bytes and response sizes.
- **Using `ThreadMXBean` as a CPU quota:** it is a measurement tool, not a portable enforcement limit. Use work bounds and bulkheads.
- **Serving stale data with no max age:** indefinitely stale data. Set business-defined freshness/stale windows.
- **Default fallbacks bypassing authorization:** can leak data or cross tenants. Fail closed.
- **Closing resources when the caller stops waiting while workers still use them:** causes concurrency bugs. Track ownership and leases.
- **Unbounded fallback chains:** one request spawns many secondary requests. Cap depth and overall budgets.
- **Not distinguishing fallback successes in metrics:** hides service degradation. Track primary and fallback separately.

## 23. Design Checklist

- Are fallbacks valid in semantics and freshness?
- Are transient, permanent, validation, authorization, and cancellation errors distinguished?
- Are work/CPU proxy limits enforced such as item counts, fan-out, and worker concurrency?
- Are response bytes, buffer bytes, and aggregate in-flight fallback bytes bounded?
- Are a fallback bulkhead and bounded executor queue present?
- Are global/per-tenant quotas enforced when many requests fall back simultaneously?
- Are fallback timeouts bounded by remaining deadlines and cleanup reserves?
- Are permits/byte leases held until workers/consumers genuinely stop?
- Do async tasks rejected/cancelled before start clean up reservations?
- Does the fallback avoid depending on the same failing resources?
- Are retry/fallback recursion and fallback depth capped?
- Does stale cache enforce `freshUntil`, `staleUntil`, versions, and authorization scopes?
- Do responses clearly communicate degraded/stale semantics to callers?
- Does the fallback fail closed when permissions or correctness cannot be verified?
- Do metrics cover fallback rate, in-flight, bytes, work units, duration, and rejections?
- Have overload, source failure, deadline, cancellation, and soak tests been run?

## 24. Conclusion

Fallbacks help a service preserve partial functionality when primary operations fail, yet they constitute a new workload. Fallbacks must have explicit business conditions and separate budgets for work/CPU, memory, concurrency, and time. Per-request limits must pair with global bulkheads, byte budgets, and bounded queues so concurrent fallbacks cannot exhaust the process.

Use remaining deadlines instead of independent timeouts, cap item counts/fan-out and response sizes, reserve memory before building large payloads, and release permits only when operations genuinely stop. Stale caches need freshness windows and authorization scopes; fallbacks must never call back into failing dependencies or create unbounded retry/fallback chains. When budgets run out or no safe alternative exists, fail fast with clear semantics. Monitor fallbacks separately from primary paths to see whether the service is recovering or merely shifting overload elsewhere.
