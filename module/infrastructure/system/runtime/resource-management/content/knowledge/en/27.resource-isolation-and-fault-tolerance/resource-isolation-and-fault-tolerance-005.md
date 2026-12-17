# Circuit Breakers and Resource Limits When Downstream Dependencies Fail

## 1. Why Can a Failing Downstream Take Down the Caller?

A service rarely operates in isolation. A request may pass through an API gateway, business services, databases, caches, message brokers, and multiple HTTP dependencies. When a downstream dependency becomes slow or unreachable, callers often continue holding requests, threads, sockets, buffers, and connections while waiting. If the caller keeps admitting new traffic, in-flight operations pile up even though the downstream can no longer complete them.

A failure cascade typically unfolds like this:

1. The downstream increases in latency or returns errors.
2. The caller holds workers and connections longer than normal.
3. Queues and in-flight request counts grow.
4. Connection pools exhaust, threads block, or event loops stall.
5. New requests time out across multiple layers.
6. Client/gateway retries amplify request volume.
7. Other services sharing the same resources are also impacted.

A circuit breaker stops calling an unhealthy dependency for a period of time so the caller can fail fast or use a fallback. However, a circuit breaker is only one part of resource protection. It must be combined with timeouts, deadlines, bulkheads, bounded queues, retry budgets, admission control, and bounded fallbacks.

Within the RUNTIME_RESOURCE_MANAGEMENT module, the goal is to limit the number of threads, connections, sockets, buffers, and requests retained when a downstream fails, while preserving the ability to recover once the dependency becomes healthy again.

## 2. What Is a Circuit Breaker?

A circuit breaker monitors the outcomes of dependency calls and transitions states when the failure rate or slow-call rate exceeds thresholds. When the breaker is open, new requests are rejected immediately without calling the downstream.

The model typically has three states:

- CLOSED: allows requests through and records outcomes.
- OPEN: blocks new requests, fails fast, or routes to a fallback.
- HALF_OPEN: allows a bounded number of probes to check whether the dependency has recovered.

A circuit breaker does not fix the dependency, does not guarantee request success, and does not automatically release resources already held. It reduces new calls to a failing dependency, giving it time to recover and preventing callers from accumulating uncompletable work.

## 3. State Machine: CLOSED, OPEN, and HALF_OPEN

    CLOSED
       |
       | failure rate or slow-call rate exceeds threshold
       v
    OPEN
       |
       | wait duration elapses
       v
    HALF_OPEN
       |
       +---- sufficient probes succeed ----> CLOSED
       |
       +---- probe fails/slow -------------> OPEN

### 3.1. CLOSED

In CLOSED, requests are allowed to call the downstream. The breaker records outcomes in a sliding window. When enough calls are recorded and the failure/slow-call rate exceeds thresholds, the breaker transitions to OPEN.

### 3.2. OPEN

In OPEN, the breaker rejects new calls immediately. Depending on the API, the caller receives an exception like `CallNotPermittedException` or an equivalent status result.

A call blocked by the breaker is not a downstream failure; the downstream was never even called. Do not count breaker rejections as if the server continued returning errors, or metrics will obscure the true error source.

### 3.3. HALF_OPEN

After the wait duration, the breaker allows a limited number of probes. Probes are real requests or selected health operations used to test the dependency. Do not let all traffic return at once.

If enough probes succeed and meet latency criteria, the breaker closes. If probes fail or are too slow per policy, the breaker reopens and starts a new wait interval.

Probe count, closing conditions, and handling of in-flight probes depend on the library. Configure and observe the exact semantics of your implementation.

## 4. Failure Rate and Slow-Call Rate

Breakers typically use one or both signals:

- Failure rate: percentage of calls classified as failures.
- Slow-call rate: percentage of calls exceeding the duration threshold considered too slow.

For example, a window has 100 calls, 55 fail, and the failure rate threshold is 50%; the breaker can open once evaluation criteria are met. If 70 calls complete but take over 2 seconds and the slow-call threshold is 2 seconds, the slow-call rate can also trip the breaker.

These numbers are only illustrative. Choose thresholds based on SLOs, latency baselines, request volume, and the impact of blocking the dependency.

### 4.1. Minimum Number of Calls

Do not trip a breaker on a single failure in a window with very few requests, unless critical failures are detected separately. A minimum number of calls makes rates statistically meaningful.

Conversely, under low traffic, waiting for too many calls can make the breaker react too slowly. Combine timeouts, health signals, and policies tailored to the dependency type.

### 4.2. Count-Based and Time-Based Sliding Windows

A count-based window retains outcomes of the last N calls. A time-based window aggregates outcomes over a fixed time span. Each has trade-offs:
- Count-based windows are stable in sample size, though the covered time span varies with traffic.
- Time-based windows reflect a fixed time interval, though sample sizes can be small under low traffic.

Do not compare failure rates across breakers with different window types or minimum-call settings without accounting for semantics.

### 4.3. Classifying Failures Properly

Not every exception indicates a downstream failure:
- Connection refused, timeouts, and HTTP 5xx can typically count as failures.
- Validation errors or 4xx business errors usually do not reflect infrastructure health.
- Authentication/configuration errors may need dedicated alerts rather than tripping the breaker as transient faults.
- Caller cancellations should generally not count as downstream failures.
- Circuit-open rejections must not be counted as dispatched calls.

Overly broad exception predicates can trip the breaker due to caller input errors. Overly narrow predicates can miss real outages.

## 5. What Scope Should a Breaker Have?

Do not use one global breaker for all dependencies. If the payment provider fails, that breaker should not block cache or search services.

Typical scopes include:
- A downstream service or endpoint.
- An operation class such as read/write when latencies and failure modes differ.
- A region/cluster when the dependency spans multiple failure domains.
- A specific pool or route when they have independent capacities.

Never create a separate breaker per user/request ID, as instance counts can grow unboundedly and individual breakers lack sufficient statistical samples.

### 5.1. Separating Read and Write When Semantics Differ

Read requests may fall back to stale cache; write requests may not be allowed to fall back because business commits are required. Sharing a single breaker can let read failures block writes or vice versa.

Separate when two operations have different timeouts, failure classifications, fallbacks, and SLOs. Do not split so finely that each breaker sees only a few calls.

### 5.2. Multi-Instance Deployments and Aggregate Probes

Breakers usually maintain local state per process. With 20 replicas, each replica allowing 3 probes in HALF_OPEN creates 60 aggregate probes hitting the dependency.

If the downstream can only tolerate a few system-wide probes, add global rate limiting, shared admission control, or jitter to stagger retry timings. Distributed breaker state can reduce total probes, but introduces extra dependencies and consistency complexity; do not assume state must be shared by default.

## 6. OPEN Duration and Controlled Recovery

When a breaker opens, it needs a wait period before retrying. This duration must be long enough for the dependency to recover, yet short enough not to reject requests longer than the business tolerates.

If all replicas open together and transition to HALF_OPEN at the exact same moment, they can create a probe burst. Add jitter or stagger probe timings across instances.

Never repeatedly force-reset a breaker manually while the dependency is still failing. Forcing the breaker closed can send full traffic back to the downstream and worsen the outage.

### 6.1. HALF_OPEN Is Not an Unlimited Health Check

Probes should have:
- Small concurrency.
- Short, realistic timeouts.
- Safe payloads/operations.
- No irreversible side effects.
- Frequency caps.
- Clear success criteria.

Calling only a cheap health endpoint while real queries still time out can close the breaker too early. Probes should represent critical dependency paths without imposing heavy load.

### 6.2. Preventing Flapping

If a dependency fluctuates around the threshold, the breaker can oscillate rapidly between OPEN and CLOSED. This is called flapping.

It can be reduced with:
- Minimum call counts.
- Appropriately sized sliding windows.
- Sufficiently long wait durations.
- Probe success thresholds.
- Jitter and cooldowns.
- Hysteresis between opening and closing conditions.
- Accurate error/slow-call classification.

Monitor state transition counts and time spent in each state.

## 7. Circuit Breakers Do Not Replace Timeouts

Timeouts limit how long an operation may wait. Circuit breakers decide whether new calls are permitted based on recent history.

A call may already be running when the breaker transitions to OPEN. Breakers typically do not cancel in-flight calls that were previously admitted. Timeouts and cancellation must still manage those calls.

Timeout configuration should cover:
- Connection acquisition timeout.
- DNS/connect timeout.
- TLS handshake timeout.
- Request/write timeout.
- Response/read timeout.
- Database query/statement timeout.
- End-to-end deadline.

If timeouts are too long, the breaker may take a very long time to observe outcomes and open. If timeouts are too short, healthy but slower requests may be misclassified as failures.

### 7.1. Propagating Deadlines Across Layers

Callers should pass deadlines or remaining budgets to downstream calls. Each layer reserves a portion of budget for internal processing and cleanup; never assign a new timeout longer than the parent request's remaining deadline.

For instance, if a request has 2 seconds remaining, do not start a downstream call with a 5-second timeout. Timeouts must be less than or equal to the remaining time minus any separately reserved cleanup budget.

### 7.2. Timeouts Must Release Resources

When a call times out:
- Cancel the request if the client supports it.
- Close the response body/stream.
- Return the connection to the pool or invalidate it if protocol state is unsafe.
- Return buffer leases once I/O has actually stopped.
- Release semaphore permits.
- Avoid holding threads waiting for results that are no longer useful.

A `Future` timeout does not necessarily halt socket I/O or remote execution. Configure timeouts on the actual client/driver and verify cancellation semantics.

## 8. Bulkheads: Isolating Concurrency and Resources

A bulkhead limits how much resource a dependency or operation group can occupy. Like watertight compartments on a ship, a failing dependency cannot consume all workers, connections, or queues from the rest of the system.

Common forms:
- Semaphore bulkhead: bounds concurrent calls.
- Thread-pool bulkhead: uses a dedicated worker pool and bounded queue.
- Dedicated connection pools or per-route connection limits.
- Per-dependency queues and admission limits.
- Per-tenant concurrency quotas.

A circuit breaker blocks calls when a dependency has a history of failures; a bulkhead limits call counts even while the breaker is CLOSED.

### 8.1. Semaphore Bulkhead

A semaphore allows at most N concurrent calls. If a permit cannot be acquired immediately or within a very short wait, the caller is rejected or receives an overload response.

    if (!permits.tryAcquire()) {
        return overloaded();
    }

    try {
        return downstream.call();
    } finally {
        permits.release();
    }

This is a synchronous example. If the call is asynchronous, do not release the permit immediately when the method returns a `Future`; release only when the operation actually completes/cancels and no longer holds resources.

Never call blocking `acquire()` on an event loop. Use `tryAcquire` or a non-blocking admission API.

### 8.2. Thread-Pool Bulkhead

A dedicated pool ensures a slow dependency only consumes its own workers. The queue must be bounded; if unbounded, the bulkhead can still accumulate unbounded tasks and heap.

Java example using `ThreadPoolExecutor` and `ArrayBlockingQueue`:

    ThreadPoolExecutor paymentExecutor = new ThreadPoolExecutor(
        12, 12, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
    );

When all 12 workers are busy and 100 tasks are queued, the next task is rejected so the caller can apply its overload policy. Do not size queue capacity by count alone; account for retained bytes and task deadlines.

Configure:
- Worker count.
- Queue capacity.
- Queue wait timeout.
- Rejection policy.
- Maximum task retained bytes.
- Shutdown behavior.

Do not use `CallerRunsPolicy` from an event loop because tasks may run blocking work directly on the coordinating thread.

### 8.3. Connection Pools Are Socket-Layer Bulkheads

Capping max connections per dependency or route prevents one remote service from consuming all sockets/FDs. Bound pending acquisitions and set connection acquisition timeouts.

If an HTTP client shares a pool across multiple hosts, one slow host can occupy connections or pending queues and affect other hosts. Consider per-route caps or separate clients/pools per failure domain.

## 9. Coordinating Breakers, Bulkheads, and Timeouts

A protected call typically follows this flow:

1. Check request deadline and admission policy.
2. Check if the circuit breaker permits the call.
3. Acquire a bulkhead permit within non-blocking bounds.
4. Acquire a connection from the pool within the acquisition timeout.
5. Execute the call with the remaining timeout.
6. Classify the outcome for the breaker.
7. Return/close resources and release the permit when the operation finishes.

Decorator ordering in libraries can alter semantics, especially with retries. Explicitly decide whether the breaker measures individual attempts or the entire logical operation.

### 9.1. Breaker Before or After Retry?

If retry wraps inside the breaker, one logical call may make multiple attempts while the breaker only sees the final outcome depending on composition. If the breaker sits inside retry, each attempt is recorded individually and the breaker can trip mid-retry sequence.

There is no single ordering right for every system. Choose based on what you want to measure:
- Is the dependency failing per attempt?
- Or did the logical operation ultimately succeed after retries?
- Should retries continue after the breaker opens?
- Are circuit-open rejections uselessly retried?

Normally, do not retry `CircuitOpen`/`CallNotPermitted` errors. If the breaker is open, fail fast or fall back rather than waiting and retrying repeatedly.

### 9.2. Bulkhead Permits Across Retries

You can hold one permit for the entire logical operation or acquire/release per attempt. Holding permits throughout backoff reduces capacity even when no call is executing; releasing between attempts usually utilizes resources better, while ensuring subsequent attempts still pass admission control.

Never hold connections or buffers during backoff.

## 10. Retry Budgets and Preventing Retry Storms

Retries increase request volume sent to a dependency. When a dependency is already overloaded, retries can drive failure rates higher and prolong the incident.

A retry policy needs:
- Retry transient errors only.
- Idempotent operations or stable idempotency keys.
- Maximum attempts.
- Total retry time budget.
- Exponential backoff and jitter.
- Per-dependency retry budgets.
- Service-wide global retry budget.
- Respect `Retry-After` where appropriate.
- Never retry `CircuitOpen` rejections.
- Never retry validation/permanent errors.

Example:

    delay = min(baseDelay * 2^attempt, maxDelay)
    delay = applyJitter(delay)

This is pseudocode; cap attempts before exponentiation to avoid overflow. Every retry must reuse the same logical operation identity if side effects could repeat.

### 10.1. Retry Amplification

If the client retries 3 times, the gateway retries 3 times, and the service retries downstream 3 times, a single original request can generate up to 27 attempts at the final tier. Define which layer owns retries per dependency and propagate remaining retry budgets across layers.

### 10.2. Do Not Hold Resources During Backoff

Between attempts, close responses, return connections, and release semaphores and buffer leases. Delayed retries should retain only tiny metadata such as operation ID, attempt number, and next-attempt time.

Do not hold threads via sleep during backoff; use bounded schedulers or durable queues depending on semantics.

## 11. Fallbacks and Degraded Mode

When a breaker is OPEN, callers can return a fallback if business rules permit. Fallbacks must have explicit limits and semantics.

Examples:
- Return the most recent cache entry within an allowed freshness window.
- Hide a secondary widget or non-essential recommendation.
- Return a degraded response with optional fields omitted.
- Enqueue work into a durable queue for later processing if the request contract allows async completion.
- Use approved default configuration data.

Never use a fallback to pretend a mandatory transaction succeeded. Payments, inventory reservations, or authorization cannot return default success without dependency confirmation.

### 11.1. Fallbacks Can Also Overload

If all requests hitting an OPEN breaker read from cache, the cache/database can become the next bottleneck. Fallbacks need:
- Dedicated caches or sufficient capacity.
- Independent timeouts.
- Bounded concurrency.
- Stale data policies.
- Rate limits.
- Simple fallback failure paths.

Never call another dependency sharing the same failure domain just to build a fallback.

### 11.2. Conditional Stale Cache

Stale-while-revalidate can fit catalogs or slowly changing content. It is unsuitable for permissions, balances, transaction states, or data where stale values cause harm.

Set an explicit max stale age and mark responses served in stale mode.

## 12. When to Fail Fast

Failing fast is appropriate when:
- The dependency breaker is OPEN.
- Remaining request deadline is insufficient for a useful attempt.
- The bulkhead has no permits left.
- The connection pool lacks capacity within the acquisition timeout.
- Queues exceed limits.
- The caller has cancelled the operation.
- The dependency is in maintenance/circuit state per policy.

Failing fast frees threads and avoids holding doomed requests. Responses should indicate overload/unavailability per contract, including `Retry-After` if safely estimable.

Do not fail fast based solely on a request validation error; that is not a dependency health signal.

## 13. Isolating by Dependency and Tenant

A service may call multiple downstreams with distinct profiles. Maintain separate budgets for:
- Primary database.
- Search cluster.
- Payment provider.
- Email provider.
- Object storage.
- Internal HTTP services.
- Cache cluster.

If the payment provider slows down, prevent it from consuming workers and connections needed for search. If one tenant generates heavy traffic, tenant quotas stop that tenant from exhausting all concurrency.

### 13.1. Avoid Unbounded Per-Key Bulkheads

Creating a semaphore/pool for every user ID or request ID can cause metadata and object counts to grow without bound. Use tenant cohorts, classes, or dependencies with controlled cardinality; store quotas in bounded structures or a managed system.

### 13.2. Fairness and Reserved Capacity

You can reserve a portion of workers/connections for critical traffic or the control plane. Use weighted fair queues or quotas so background tasks cannot consume all capacity meant for interactive requests.

Do not over-reserve capacity such that resources sit idle while normal workloads need them. Measure actual utilization and starvation.

## 14. Resource Limits for Downstream Calls

Limits apply to more than thread counts. A single call can hold several resource types:

| Resource | Limit to Consider | When Exhausted |
|---|---|---|
| Worker thread | Max active per dependency | Reject/offload/backpressure |
| Executor queue | Max task count/bytes | Reject or pause producers |
| HTTP connection | Max per host/route | Acquire timeout, fail fast |
| Pending connection acquire | Max waiters | Reject |
| Database connection | Pool size and acquisition timeout | Timeout, shed load |
| Socket/file descriptor | Process/container limit | Reject and investigate leaks |
| Buffer/off-heap | Byte budget | Reject, reuse, or spill |
| In-flight request | Global/per-tenant cap | 429/503 or pause reads |
| Retry attempt | Attempt/time budget | Stop retries, reconcile |
| Fallback cache | Size/stale-age/concurrency | Degraded response or reject |

Calculate totals across replicas. If each replica has a 100-connection pool and 20 replicas are deployed, the downstream can receive up to 2,000 connections. Pool sizes must be budgeted fleet-wide, not just per process.

## 15. Calculating Concurrency from Latency and Capacity

Little's Law for a stable system:

    L = lambda × W

`L` is average in-flight operations, `lambda` is throughput, and `W` is average time an operation spends in the system.

If a dependency serves 200 requests/second with an average latency of 0.25 seconds, average in-flight calls are roughly 50. This is a baseline, not a max safe concurrency.

When latency rises to 5 seconds while arrivals stay at 200/second, in-flight calls can climb toward 1,000 if unbounded. Hence, timeouts and concurrency caps must stop requests from piling up when a downstream slows down.

### 15.1. Do Not Scale Blindly with In-Flight Count

If a downstream is saturated, adding workers or connections to push more calls can worsen internal queues, lock contention, and database load. Scale only when the dependency has spare capacity; otherwise reduce admission and protect callers.

### 15.2. Queue Wait Also Consumes Deadlines

A request that waits 2 seconds in an executor before calling downstream may already be out of deadline. Check remaining deadline before starting; drop expired work instead of sending useless requests.

## 16. Circuit Breakers in Multi-Replica Systems

Local breakers have the advantage of simplicity and require no network coordination. However, each replica has its own sliding window and state:
- Low-traffic replicas may not accumulate enough minimum calls to open.
- Other replicas may trip earlier due to receiving bad traffic.
- Total HALF_OPEN probes equal replica count times probes per instance.
- Rolling deployments spin up fresh replicas starting in CLOSED.

If fleet-wide coordination is needed, use rate limits or shared admission control at gateways/dependencies rather than synchronizing all breaker state by default. Shared state becomes a new dependency requiring partition/consistency handling.

Add jitter to open durations or probe schedules to avoid synchronized retries across replicas.

## 17. Practical Configuration and Tuning

No single threshold set fits every downstream. Tuning process:

1. Measure baseline p50/p95/p99 latency when the dependency is healthy.
2. Set timeouts based on request deadlines and SLOs.
3. Set the slow-call threshold above baseline, yet below the level that holds resources too long.
4. Pick sliding window and minimum call counts suited to traffic volume.
5. Set failure/slow-call thresholds according to fault tolerance.
6. Set OPEN wait duration and HALF_OPEN probe count.
7. Bound bulkhead concurrency to downstream capacity.
8. Bound queues and pending acquisitions.
9. Configure retry budgets, backoff, and idempotency.
10. Choose fallback/degraded responses per business rules.
11. Test with latency injection, error injection, and load tests.
12. Tune using production metrics and real incident data.

Illustrative configuration example:

| Setting | Example | Meaning |
|---|---:|---|
| Sliding window | 50 calls | Evaluation window |
| Minimum calls | 20 | Minimum samples before evaluating thresholds |
| Failure threshold | 50% | Tripping error percentage |
| Slow-call threshold | 1.5 s | Latency above which a call is deemed slow |
| Slow-call rate | 60% | Tripping slow-call percentage |
| Open wait | 10 s | Wait before HALF_OPEN |
| HALF_OPEN permits | 3 | Max concurrent probes per library rules |
| Bulkhead permits | 40 | Concurrent call limit |
| Acquire timeout | 50 ms | Permit/connection wait limit |
| Retry attempts | 2 | Additional attempts |

These values are examples to illustrate relationships between settings; benchmark and load-test before production use.

## 18. Metrics and Observability

Monitor circuit breakers:
- Current state: CLOSED/OPEN/HALF_OPEN.
- State transition counts and timestamps.
- Failure rate and slow-call rate.
- Calls permitted, rejected, and not permitted.
- HALF_OPEN probe successes/failures.
- Time spent in OPEN.
- Call duration p50/p95/p99.

Monitor bulkheads and resources:
- Active permits and available permits.
- Rejected acquisitions.
- Executor active/queue/rejections.
- Connection pool active/idle/pending.
- Connection acquisition latency.
- In-flight requests and timeouts.
- Heap/RSS/direct memory.
- Thread counts, CPU throttling, and GC pauses.

Monitor fallbacks/retries:
- Fallback invocations/successes/failures.
- Stale response counts and stale ages.
- Retry attempts by dependency/error class.
- Retry budget exhaustion.
- Circuit-open fast-fail counts.
- End-to-end latency and request outcomes.

Never use raw user IDs, request IDs, or dynamic URLs as metric labels because cardinality can explode. Use bounded-cardinality dependency names, operation classes, regions, and outcomes.

## 19. Diagnosing Incidents from Signal Combinations

| Observation | Likely Cause | Investigation Path |
|---|---|---|
| Breaker OPEN, high failure rate | Downstream is failing | DNS, network, server errors, dependency health |
| Breaker CLOSED but high latency | Insufficient samples or misconfigured thresholds | Slow-call window, timeouts, minimum calls |
| Breaker repeatedly opens then HALF_OPEN fails | Dependency has not recovered | Probe latency, capacity, and recovery time |
| Breaker HALF_OPEN closes then reopens | Flapping or overly optimistic probes | Probe representativeness, thresholds, jitter |
| Bulkhead out of permits, breaker CLOSED | Slow downstream or concurrency cap too low | Service time, capacity, pool wait |
| Executor queue rising, workers active | Worker/dependency bottleneck | Thread dumps, downstream latency |
| Connection pending rising, active at max | Connection pool saturated | Per-route limits, leaks, acquisition timeout |
| Retries rising alongside failure rate | Retry storm | Retry ownership, budget, backoff |
| Fallbacks rising, cache latency also rising | Fallback becoming a bottleneck | Cache capacity, stale policy, separate bulkhead |
| Event loop lag rising | Blocking or bad queue handoff | Callback duration, thread dumps, `CallerRuns` |
| Only one tenant exhausts permits | Tenant noisy neighbor | Per-tenant quotas and fairness |

Do not judge dependency health from breaker state alone. Combine latency, throughput, error classes, pool saturation, and downstream telemetry.

## 20. Common Mistakes

1. Treating a circuit breaker as a replacement for timeouts.
2. Tracking exceptions only while ignoring slow calls.
3. Tripping the breaker on caller validation/4xx errors.
4. Using one global breaker for every dependency.
5. Creating separate breakers per request/user.
6. Letting all replicas probe simultaneously in HALF_OPEN.
7. Using a trivial health endpoint to declare all operations healthy.
8. Not bounding HALF_OPEN probes.
9. Placing an unbounded executor queue behind a breaker.
10. Holding bulkhead permits or connections during retry backoff.
11. Retrying `CircuitOpen`/`CallNotPermitted` errors.
12. Retrying non-idempotent operations with new keys.
13. Using `CallerRunsPolicy` on an event loop.
14. Letting fallbacks call the same failing dependency.
15. Returning default success for unconfirmed transactions.
16. Scaling workers/connections when the downstream is already saturated.
17. Budgeting pools per replica while forgetting total replica counts.
18. Failing to distinguish breaker rejections from downstream failures.
19. Forcing a breaker CLOSED during an incident without verifying capacity.
20. Skipping tests for HALF_OPEN, cancellation, and recovery bursts.

## 21. Testing Fault Tolerance and Resource Isolation

Tests should cover:
- Downstream returning 5xx at rising rates to verify the breaker opens at threshold.
- Slow downstream without errors to test slow-call rates.
- Connection refused, DNS failures, TLS failures, and timeouts.
- Caller validation/4xx errors not falsely opening the breaker.
- OPEN blocking new calls without creating extra sockets/connections.
- HALF_OPEN admitting only configured probe counts.
- Failed probes reopening the breaker; sufficient successful probes closing it.
- Multiple replicas transitioning to HALF_OPEN without exceeding probe budgets.
- Bulkhead exhausting permits and failing fast.
- Full executor queues not blocking event loops.
- Connection pool exhaustion and acquisition timeouts firing.
- Retry budgets stopping on time and not retrying breaker rejections.
- Cancellations returning resources only after underlying operations stop.
- Overloaded fallback caches staying bounded.
- Gradual downstream recovery without thundering herds.
- Aggregate connections across replicas staying within downstream budgets.

Use fault injection, controllable clocks, and test servers for repeatable failures. Measure both request outcomes and resources: active threads, queue depth, connection counts, pending acquisitions, memory, and recovery time.

## 22. Incident Runbook When a Downstream Fails

When a dependency starts slowing down or failing:

1. Identify which dependency/operation is impacted.
2. Check timeouts, failure rates, and slow-call rates.
3. Check whether the breaker is CLOSED, OPEN, or HALF_OPEN.
4. Inspect active calls, in-flight requests, and bulkhead permits.
5. Inspect connection pool active/idle/pending counts and acquisition latency.
6. Stop unnecessary retries; enforce retry budgets and idempotency.
7. Enable degraded mode/fallbacks if business rules permit.
8. Reduce admission or return overload responses when capacity runs out.
9. Do not increase workers/connections if the downstream is saturated.
10. When the dependency recovers, let bounded HALF_OPEN probes confirm health.
11. Monitor state transitions, latency, and resource utilization before ramping traffic.
12. Post-incident, adjust thresholds, timeouts, pool sizes, and alerts using observed data.

Never force a breaker closed just to reduce rejected requests. Before restoring traffic, confirm the downstream has capacity and callers have drained stale backlogs.

## 23. Design Checklist

Before shipping circuit breakers and bulkheads to production, verify:

- Breakers are scoped appropriately per dependency/operation.
- Failure predicates distinguish downstream faults from caller faults.
- Both failure rate and slow-call rate are configured where needed.
- Sliding windows and minimum calls fit traffic levels.
- OPEN duration and HALF_OPEN probe counts are bounded.
- Probes represent real execution paths without dangerous side effects.
- Timeouts and deadlines propagate across layers.
- Timeouts genuinely cancel/close operations and clean up resources.
- Bulkheads cap concurrency per dependency.
- Executor queues, pending acquisitions, and connection pools are all bounded.
- Retries enforce idempotency, deadlines, backoff, jitter, and budgets.
- Circuit-open rejections are not retried.
- Fallbacks have dedicated capacity, freshness rules, and failure policies.
- Tenant fairness and global capacity account for total replicas.
- Metrics include state, failure/slow rates, rejections, permits, pool wait, and fallbacks.
- Tests cover fault injection, half-open, recovery bursts, queue saturation, and resource cleanup.

Circuit breakers stop callers from dispatching more calls when a downstream is failing; bulkheads limit the resources a dependency can occupy; timeouts and deadlines terminate waits that are no longer useful; retry budgets control attempt counts; fallbacks maintain experience within business bounds. Combining these mechanisms with bounded queues, connection limits, and observability prevents a single dependency failure from exhausting threads, sockets, memory, and connection pools across the entire system.
