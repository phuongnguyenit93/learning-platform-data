# Rate limiting and concurrency limiting

## Objectives

When traffic surges suddenly or a dependency degrades, pending requests and tasks can grow faster than processing capacity. The system then consumes connections, threads, memory, and downstream quotas; latency rises, timeouts trigger retries, queue backlogs swell, and local incidents can cascade broadly. Rate limiting and concurrency limiting are two critical admission-control mechanisms that keep load within what the system can safely serve.

**Rate limiting** caps the rate of requests or operations over a time interval. **Concurrency limiting** caps how many work items are being processed simultaneously. Both mechanisms address different dimensions: a system may receive requests at a moderate rate while each request takes a long time, causing in-flight operations to pile up; conversely, requests may finish quickly while a sharp burst still overwhelms intake capacity over a brief period.

This lesson belongs to the **Isolation and Circuit Breaking** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers how to select rate-limit and concurrency-limit policies, apply them by tenant or dependency, combine queues and backpressure, handle retries, test in distributed setups, and verify impact using SLIs/SLOs. The goal is protecting services and dependencies during traffic spikes while preserving fairness and predictable behavior for callers.

## 1. Distinguishing rate limiting, concurrency limiting, and backpressure

These three concepts are related but not interchangeable.

- **Rate limiting:** caps how many times an action is accepted per unit of time, e.g., 100 requests per second for a tenant.
- **Concurrency limiting:** caps how many operations are active at the same moment, e.g., at most 40 concurrent queries to a database.
- **Backpressure:** propagates signals or applies behaviors so work producers slow down when downstream systems cannot keep up, e.g., pausing message reads, throttling producers, or failing early.

| Mechanism | What it limits | Protects against | Common signals |
|---|---|---|---|
| Rate limit | Requests/operations over time | Bursts, quota abuse, excessive intake rates | Request rate, tokens, quota usage |
| Concurrency limit | In-flight requests/tasks | Exhausting threads, connections, memory, and long-held resources | In-flight count, active permits |
| Queue limit | Waiting work items | Unbounded backlogs and memory growth | Queue depth, oldest age |
| Backpressure | Rate of producing or admitting work | Producers faster than consumers | Pause/resume, demand, retry-after |
| Circuit breaker | Calling a failing dependency | Continuing to flood degraded dependencies | Failure ratio, timeouts, state |
| Bulkhead | Dedicated resource partitions | One request group exhausting another's resources | Pools, semaphores, worker partitions |

For example, an API may cap each tenant at 100 requests/second while limiting concurrent in-flight requests for that tenant to 20. The whole service might have limits of 500 requests/second and 100 concurrent requests. When the database dependency supports only 40 concurrent queries, a separate semaphore for the database keeps running queries under that bound.

Placing a rate limit only at the gateway may fail to protect the database if each request triggers multiple internal queries or holds connections for a long time. Limits must be placed at the exact resource layer at risk of saturation.

## 2. Why load limiting matters in reliability testing

Overload often triggers an amplifying feedback loop:

~~~text
Traffic surges or dependency slows
              |
              v
Requests/tasks stay in-flight longer
              |
              v
Concurrency and queue backlog rise
              |
              v
Connections/threads/memory remain held
              |
              v
Latency and timeouts increase
              |
              v
Clients retry or resend
              |
              v
New load rises and dependency degrades further
~~~

Rate limiting and concurrency limiting stop intake from exceeding serviceable capacity, while backpressure helps layers slow down together. They also allow the system to prioritize critical transactions and reserve capacity for health checks, administrative actions, or recovery.

### Reliability goals

A sound limiting policy should achieve:

- Keeping latency and error ratio within SLO when load stays within committed bounds.
- Capping the maximum resources a single caller, tenant, or workload type can occupy.
- Protecting shared dependencies from an overloading caller.
- Returning early, clear rejection responses that can be retried safely.
- Maintaining fairness across tenants or priority groups.
- Preventing unbounded backlogs or losing accepted work.
- Letting traffic recover gradually once dependencies become healthy again.
- Providing metrics and logs sufficient to explain which requests were limited and why.

Load limits should not be treated as isolated configuration numbers. They must tie to actual capacity, dependencies, request sizes, processing times, and business priorities.

## 3. Determining limits from capacity and processing time

Before setting limits, understand how much work the system can process while meeting SLOs. One foundational estimate is Little's Law:

\[
L = \lambda \times W
\]

Where:
- \(L\) is the average number of work items in the system.
- \(\lambda\) is the average completion rate, e.g., requests/second.
- \(W\) is the average time a work item spends in the system.

For instance, if a service completes an average of 200 requests/second and average processing time is 0.25 seconds, average in-flight requests are roughly 50. This is a steady-state average relationship, not an automatic safe limit. If latency doubles, concurrency can climb even if arrival rate stays constant.

### Do not set concurrency by arbitrary multiplication

Limits need to account for:
- Thread/worker counts and scheduler behavior.
- Connection pools of the database and dependencies.
- CPU, memory, file descriptors, and network limits.
- Downstream calls generated per request.
- Resource hold times and tail latency distributions.
- Proportion of requests with large payloads or expensive queries.
- Headroom reserved for background traffic and recovery.

If each request can open 3 concurrent database queries, a limit of 100 concurrent requests can produce up to 300 in-flight queries. If the database only supports 60 concurrent queries within its latency budget, a separate database concurrency limit or lower caller limit is needed.

### Leave headroom

Do not set limits right at the maximum measured in a single benchmark. Production requires headroom for bursts, workload shifts, background tasks, node losses, and measurement error. Benchmarks can locate the region where throughput still grows before latency and saturation spike, and an operational limit can then be set below the instability zone.

Document clearly:
- Tested load levels.
- Load meeting SLOs.
- Point where saturation or tail latency climbs sharply.
- Selected limit.
- Remaining headroom and background-load assumptions.
- Triggers for re-evaluating when topology or workloads change.

## 4. Common rate-limiting algorithms

Each algorithm differs in burst handling, precision, and overhead.

### Fixed window counter

Divides time into fixed windows and counts requests in each window, e.g., at most 100 requests per minute.

Strengths:
- Easy to understand and implement.
- Low state storage cost.
- Easy to explain per-minute/hour quotas.

Limitations:
- Can allow bursts across window boundaries.
- Callers can spend nearly an entire quota at the end of a window and immediately spend another at the start of the next.

For example, a 100 requests/minute limit can allow almost 200 requests within a few seconds if 100 arrive right before the window ends and 100 arrive right after the new window starts.

### Sliding window log

Stores timestamps of recent requests and counts requests within a rolling time span.

Strengths:
- Accurate counting across a sliding window.
- No boundary burst effect like fixed windows.

Limitations:
- Requires storing many timestamps.
- Memory and operation overhead grow with request count.
- Requires handling update contention under concurrent requests.

### Sliding window counter

Combines current and previous window counters, estimating requests in the rolling span based on the remaining overlap ratio of the previous window.

Strengths:
- Lighter than sliding log.
- Reduces boundary bursts.
- Fits many standard quotas.

Limitations:
- It is an approximation rather than exact timestamp counting.
- Requires understanding rounding and clock handling.

### Token bucket

A bucket has maximum capacity \(B\) tokens. Tokens refill at rate \(r\) tokens/second. Each request consumes one or more tokens; if tokens are insufficient, the request is rejected or delayed.

\[
T(t) = \min(B,\; T(t_0) + r(t-t_0)) - C
\]

Where \(T\) is remaining tokens, \(B\) is bucket capacity, \(r\) is refill rate, and \(C\) is tokens consumed by the request. The formula illustrates state after refilling and processing a request; implementations must ensure atomic updates.

Token bucket permits bursts up to bucket capacity while keeping the average rate near \(r\). It is a common choice when short bursts must be allowed alongside long-term rate caps.

### Leaky bucket

Requests enter a queue and are processed or emitted at a nearly constant rate. If the queue fills, new requests are rejected.

Strengths:
- Smooths bursts and keeps output rate steady.
- Useful when downstream dependencies require uniform load.

Limitations:
- Can increase queue wait times and latency.
- Requires bounded queue size and wait times.
- If a request hits its deadline in the queue, it must be cancelled or evicted safely.

### Quick comparison

| Algorithm | Burst | Window accuracy | State required | Best suited when |
|---|---|---|---|---|
| Fixed window | Can spike at boundaries | By fixed window | Counter and window key | Simple quotas |
| Sliding log | Well controlled | High | Request timestamps | High precision needed, moderate volume |
| Sliding counter | Dampens boundary bursts | Approximate | Two window counters | Balancing overhead and accuracy |
| Token bucket | Allows bounded bursts | Average rate | Tokens and last-updated time | APIs needing controlled short bursts |
| Leaky bucket | Smooths output | Steady processing rate | Queue and schedule | Downstream needs uniform rate |

No algorithm is best for every situation. Select based on quota semantics, allowed bursts, latency requirements, volume, state distribution, and behavior when the state store fails.

## 5. Designing concurrency limits and semaphores

A concurrency limit controls how many tasks hold resources simultaneously. A common implementation is a semaphore: each task must acquire a permit before entering the protected processing section and release it upon completion.

~~~text
Incoming request
      |
      v
Permit available?
   /      \
 Yes       No
  |         |
  v         v
Acquire   Reject / Bounded queue
  |         |
  v         v
Process   Retry-After / Backpressure
  |
  v
Release permit on all exit paths
~~~

### Permit lifecycle

A permit must be released in every case:
- Success.
- Exception.
- Timeout.
- Client cancellation.
- Dependency failure.
- Worker shutdown.
- Retry or task handoff.

If permits are released only on the success branch, failures gradually drain available permits and lock up the system even when the dependency is healthy.

Illustrative pseudocode:

~~~text
if not semaphore.try_acquire(timeout):
    return overloaded_response()

try:
    return execute_operation()
finally:
    semaphore.release()
~~~

This is a conceptual structure; exact APIs depend on language and library. If a request is cancelled yet server-side work keeps running, do not release the permit prematurely while resources remain occupied. Permits must bind to actual work lifecycle, not merely the caller's HTTP connection lifecycle.

### Global and per-dependency concurrency

Multiple limit tiers may be needed:
- Global limit for the entire service.
- Per-tenant limit so one tenant cannot consume all capacity.
- Per-route limit for expensive endpoints.
- Per-dependency limit for database, payment, or broker.
- Per-worker limit for background tasks.
- Reserved capacity for health checks or recovery operations.

Avoid nesting too many semaphores in inconsistent orders, as that can cause deadlocks or hold one permit long while waiting on another. Design explicit acquisition order, acquisition timeouts, and proper release order.

### Weighted concurrency

Not all requests consume equal resources. A small lookup and a heavy analytical report should not always consume the same single permit if costs differ significantly. Weighted semaphores or class-based limits can charge heavier requests more capacity units.

Weights should be grounded in measurements and capped to prevent callers from self-declaring lightweight requests. Classification should rely on routes, operations, or trusted server-side metadata.

## 6. Combining rate limits with bounded queues and backpressure

If a rate limiter rejects every request above the threshold, callers get immediate feedback. In some systems, part of the work can be queued for later processing. Queues require explicit limits.

An unbounded queue merely shifts overload from the processing layer to memory and wait time. It does not eliminate overload.

### Queue policy

Define:
- Maximum depth or byte size.
- Maximum queue wait time.
- Task TTL/deadline.
- Priority policy.
- Behavior when full.
- Handling of expired tasks.
- Backlog drain behavior after dependency recovery.
- Deduplication on redelivery.

When the queue is full, fail fast, return an overload status, or ask producers to slow down. Do not accept a task only to leave it waiting indefinitely past its business deadline.

### Backpressure in asynchronous systems

With message brokers or streams, consumers can lower prefetch counts, pause partitions, or adjust demand. Producers can be rate-limited or receive rejection signals.

Monitor:
- Enqueue rate and completion rate.
- Queue depth and oldest message age.
- In-flight messages.
- Consumer lag and partition skew.
- Retries and dead-letters.
- Backlog drain time.

Stable queue depth with rising oldest message age is still a warning sign. Task SLIs should measure time from receipt to completion, not just message count in the queue.

## 7. Limit scopes: global, per-tenant, and per-dependency

Rate limits can apply at multiple scopes. Choosing the wrong scope can allow one caller to impact the whole system or render quotas ineffective across multiple instances.

### Global limit

Caps total traffic accepted by a service or dependency. Useful to protect shared capacity, though one large tenant can consume most of the quota and starve others.

### Per-tenant or per-client limit

Each tenant/client gets its own quota. This supports fairness and prevents one caller from consuming all capacity. Authenticate identity before applying quotas; do not rely solely on IP addresses if multiple users share NAT or clients rotate IPs.

### Per-route or per-operation limit

Endpoints with different costs need separate quotas. For instance, a cache-read API can tolerate higher rates than a report-generation or write API.

### Per-dependency limit

Caps requests or concurrency flowing to a dependency. Crucial when a service calls multiple downstreams with differing capacities.

### Multi-dimensional quotas

A single request may be subject to multiple limits simultaneously:
- Global service rate.
- Per-tenant rate.
- Per-route rate.
- Per-dependency concurrency.
- Per-tenant in-flight count.
- Queue capacity.

A request proceeds only if all mandatory limits allow it. Design multi-limit acquisition so one quota is not held long while waiting on another. Atomic checks, timed reservations, or permit rollbacks on subsequent failures can be used.

## 8. Fairness, priority, and protecting critical tasks

If all callers share a single bucket, a high-traffic tenant can exhaust the quota. Fairness allocates capacity reasonably across tenants or workload groups.

### Common policies

- **Equal share:** every tenant receives equal quota or concurrency.
- **Weighted share:** tenants or groups receive different weights per contract.
- **Priority class:** critical tasks take priority over background or best-effort tasks.
- **Reserved capacity:** reserves a slice of capacity for health checks, control plane, or recovery.
- **Fair queueing:** serves tenants or groups in turns instead of letting one huge queue block smaller queues.

Priority must not become a bypass around all limits. If priority traffic is unbounded, it can still exhaust the dependency. Keep separate budgets and hard ceilings per class.

### Testing starvation

A tenant or task type can starve if another tenant continuously holds permits or queue slots. Tests should verify:
- Every group gets served according to policy.
- Low-priority requests are not blocked indefinitely.
- Priorities do not invert unexpectedly.
- Quotas are not reset or misallocated across instances.
- New tenants do not receive overly large default quotas.

## 9. Rate limiting in distributed environments

When a service runs multiple instances, the limiter must decide whether state is local or shared.

### Per-instance local limiters

Strengths:
- Low latency.
- No dependency on an external state store.
- Easy to deploy and fault-isolate.

Limitations:
- Total quota can multiply by instance count.
- Uneven load balancing makes effective quotas vary.
- Autoscaling changes total allowed volume.
- A caller may experience different quotas depending on which instance serves it.

For example, each instance allows 100 requests/second. With 5 instances, total quota can reach around 500 requests/second if traffic balances evenly and each instance tracks state independently. If the service-wide requirement is 100 requests/second, local counters alone will not satisfy it without dividing quotas or synchronizing state.

### Shared-state limiters

State can live in a shared datastore or coordination service. This keeps quotas consistent across instances, at the cost of an extra dependency and latency.

Consider:
- Atomic increments or token updates.
- Race conditions when concurrent requests consume quota.
- Network partitions and timeouts.
- Synchronization lag.
- Hot keys when one tenant sends heavy traffic.
- Key TTLs and cleanup.
- Clock skew across nodes.
- Fault tolerance of the state store.

If counter updates are non-atomic, concurrent requests can read the same remaining quota and exceed the limit. Concurrency tests must verify total accepted requests stay within defined tolerance bounds.

### Approximate vs. strict quotas

Some systems accept approximate quotas to reduce latency and avoid central dependencies. Others need strict quotas, such as capped transactions or cost controls.

Reports must record:
- Whether the quota is a hard limit or approximate limit.
- Maximum possible overshoot.
- Window and sync lag.
- Behavior when the state store is unavailable.
- Impact of scale-out/scale-in.
- How quotas are split across instances.

Do not claim exact global quotas if the implementation relies on local counters or eventual synchronization.

## 10. Handling failures in the rate limiter or state store

Limiters may depend on Redis, databases, gateways, or control planes. When the limiter itself fails, the system needs an explicit policy.

### Fail-open and fail-closed

- **Fail-open:** when quota cannot be checked, requests proceed anyway. Prioritizes availability but risks overloading the dependency.
- **Fail-closed:** when quota cannot be checked, requests are rejected. Protects the dependency but may disrupt valid traffic.
- **Degraded/local fallback:** uses temporary local quotas or conservative limits when the state store fails. Reduces dependency risk, though global quotas become approximate.

No single choice fits every API. Decide based on business impact, overload risk, and the protected dependency's fault tolerance. For instance, a non-critical lookup API might accept local fallback; costly writes or mandatory quotas may require fail-closed.

### Testing limiter failures

- Stop or slow down the state store.
- Partition the network between some instances and the store.
- Exhaust the connection pool to the limiter.
- Delay responses or return indeterminate errors.
- Restart instances while buckets hold tokens.
- Scale-out/scale-in under load.
- Verify quotas do not reset unexpectedly.
- Confirm the system still protects the dependency under its fallback policy.

Limiters need timeouts. If every request hangs waiting on an unresponsive state store, the limiter itself becomes the bottleneck. Timeouts must fit within total deadlines and trigger defined fallback behavior.

## 11. Retries, Retry-After, and avoiding load amplification

When requests are limited, callers may retry. If all clients retry immediately, the limiter continues absorbing bursts and the dependency stays under heavy load.

### Rejection responses

For HTTP APIs, use appropriate statuses such as **429 Too Many Requests** for caller quotas or **503 Service Unavailable** when the service temporarily cannot accept more load, depending on semantics. The **Retry-After** header can guide when to retry. Responses should help callers distinguish:
- Client/tenant quota exceeded.
- Service-wide overload.
- Concurrency limit full.
- Dependency blocked by circuit breaker.
- Request could not be queued because the queue is full.

Do not return the same generic message if callers need distinct retry behaviors.

### Retry policy

A safe retry typically needs:
- Increasing backoff.
- Jitter to avoid synchronization.
- Bounded retry count.
- Total deadline and per-attempt timeout.
- Idempotency for operations with side effects.
- Respecting `Retry-After` if present.
- Not retrying permanent errors or invalid requests.

Retries must not push total load beyond capacity. If a request already holds a permit or connection, retries must not open parallel attempts without explicit policy. Hedged requests or speculative retries must be accounted for in the concurrency budget.

### Retry amplification

For example, 100 initial requests time out; each retries 3 times. The dependency can receive up to 400 attempts if retries are not bounded across layers. When client, gateway, and service each retry independently, call counts multiply. Assign a single retry owner or coordinate budgets across layers.

## 12. Combining rate/concurrency limits with circuit breaker and bulkhead

These mechanisms complement each other:

- Rate limit controls intake speed.
- Concurrency limit controls active work items.
- Bulkhead separates resources across request groups or dependencies.
- Circuit breaker stops calling a dependency when errors cross a threshold.
- Backpressure slows or pauses intake when downstream falls behind.

Example composite API with three dependencies:
- Database serving order data.
- Payment provider processing transactions.
- Recommendation service supplying suggestions.

You can configure:
- Global request rate limit for the API.
- Per-tenant quotas.
- Separate concurrency limit for database queries.
- Dedicated bulkheads for payment and recommendation.
- Separate circuit breakers per dependency.
- Bounded queue or fallback for recommendations.
- Reserved capacity for transaction status queries.

If recommendations fail, recommendation requests must not occupy all payment threads or connections. If payments time out, the circuit breaker halts further calls while the concurrency limiter bounds in-flight transactions.

### Check order

Application order depends on architecture, yet expensive resources should not be held while waiting on another limiter. A typical flow considers:
1. Authenticate caller and identify quota key.
2. Check rate quota.
3. Check concurrency/permits at the layer requiring protection.
4. Check breaker state before the dependency call.
5. Execute operation within deadline.
6. Release permits and update outcomes on all exit paths.

If limiters or breakers sit in different layers, document the actual ordering and verify it neither introduces races nor holds permits pointlessly.

## 13. Designing rate-limiting and concurrency test scenarios

Each scenario needs a workload, limit scope, dependency state, expected metrics, and pass/fail criteria.

### Test matrix

| Scenario | How to set up | Behavior to verify |
|---|---|---|
| Load below quota | Send requests below limit | Valid requests accepted |
| Right at quota | Send near threshold within window | Counters/tokens update accurately |
| Over quota | Raise rate above limit | Excess requests handled per policy |
| Burst | Send short burst then drop load | Burst stays within bucket/queue budget |
| Window boundary | Send requests around reset timestamps | No overshoot beyond documented semantics |
| Concurrent race | Multiple clients consume quota together | Atomic updates or overshoot within tolerance |
| Slow dependency | Increase downstream processing time | Concurrency does not grow unboundedly |
| Permit leak | Inject exceptions/timeouts/cancellations | Permits release cleanly across lifecycle |
| Queue full | Produce input faster than consumers | Queue stays bounded and callers get right status |
| Noisy neighbor tenant | One tenant sends large burst | Other tenants retain fairness/capacity |
| Limiter store failure | Time out or disconnect state store | Fail-open/closed/fallback matches policy |
| Scale-out | Add instances under load | Total quota does not grow unexpectedly |
| Retry storm | Clients retry synchronously | Backoff/jitter and retry budgets curb amplification |
| Dependency recovery | Downstream recovers after overload | Traffic ramps back up controllably |

### Sample test case

**ID:** LIMIT-OVERLOAD-01

**Objective:** verify the API does not pass one tenant's overload onto the shared database.

**Preconditions:**
- Two test tenants with separate quotas.
- Database has a defined concurrency budget.
- Metrics for request rate, in-flight, pool waits, queues, and SLIs are collected.
- Retry policy and response contract are documented.

**Execution:**
1. Run baseline workloads for both tenants.
2. Raise tenant A's request rate past its quota.
3. Keep tenant B at a valid load level.
4. Increase database latency in a separate scenario to verify the concurrency cap.
5. Send additional bursts and several timed-out requests to verify retries.
6. Observe accepted/rejected requests, permits, queues, and downstream calls.
7. Reduce load, clear faults, and wait for system stabilization.

**Pass criteria:**
- Tenant A is throttled according to its configured quota.
- Tenant B continues to be served within committed bounds.
- Database in-flight count does not exceed its configured concurrency budget beyond accepted tolerance.
- Queues do not exceed maximum depth/age.
- Permits are released after success, exception, timeout, and cancellation.
- Retries do not amplify load beyond budget.
- Valid traffic SLIs meet targets.
- No duplicate or ambiguous-outcome transactions remain.

## 14. Metrics to monitor

Measure traffic volume, limiter decisions, resource state, and caller outcomes together.

### Rate limiter metrics

- Requests allowed and rejected.
- Rejection ratio by tenant, route, and dependency.
- Token balance or quota usage.
- Window counters and reset times.
- Limiter evaluation latency.
- State store errors/timeouts.
- Local fallback/fail-open/fail-closed counts.
- Quota update frequency and config version.

### Concurrency metrics

- Current in-flight and maximum observed.
- Permits available, acquired, released, and wait time.
- Acquisition timeouts.
- Active request/task duration.
- Semaphore saturation.
- Pool active/idle/pending.
- Requests rejected due to concurrency cap.
- Permits still held after requests/tasks finish.

### Queue and downstream metrics

- Queue depth and oldest age.
- Enqueue/completion rates.
- Consumer lag, retries, and dead-letters.
- Dependency request rate, latency, errors, and timeouts.
- Circuit breaker state.
- Database connection waits, lock waits, and replication lag.
- CPU, memory, threads, and network saturation.

### Caller SLIs

- Request and journey success ratios.
- p95/p99 latency.
- Quota-rejection ratio versus actual failure ratio.
- Task completion within deadline.
- Cross-tenant fairness.
- Retry success ratio and average attempts.

Do not treat a high rejection rate automatically as success. The limiter might be rejecting too much valid traffic due to misconfiguration. Evaluate both dependency protection and caller experience.

## 15. Pass/fail criteria and recovery conditions

A limiting policy can be considered passing when:
- In-quota traffic is served within SLO.
- Over-quota traffic is rejected or deferred per contract.
- Concurrency to dependencies stays within budget.
- Queues are bounded and tasks do not wait past deadlines.
- Tenants or classes are protected per fairness policy.
- Limiter failures follow designed fallback behavior.
- Retries do not cause uncontrolled load amplification.
- Permits are released on all exit paths.
- When load drops, quotas and capacity normalize without out-of-design manual resets.
- Recovering dependencies do not receive the full burst all at once.

### Behavior when limits relax

After overload, do not immediately snap limits back to maximum by default. If a dependency just recovered, stepping load back up gradually can be safer. Monitor latency, error ratio, saturation, and queues at each step.

Some systems use adaptive concurrency limits based on latency or queue signals. Tests must verify:
- Limits decrease when latency or saturation worsens.
- Limits increase gradually when the system stabilizes.
- Limits do not oscillate continuously from noisy signals.
- Explicit min/max bounds exist.
- A single tenant or heavy request cannot skew the algorithm for the entire system.
- Behavior when telemetry drops is defined.

Adaptive limits must be evaluated across multiple load and fault profiles, not just one happy-path run.

## 16. Common mistakes

**Setting only rate limits without concurrency limits.** Low request rates can still hold resources for a long time if a dependency is slow. Track in-flight counts and hold times.

**Limiting only at the gateway.** One request can spawn multiple downstream calls. Place limits at resources actually at risk of saturation.

**Using unbounded queues.** Overload turns into memory growth and expired tasks. Set max depth, max age, and full-queue policies.

**Using local limiters while claiming global quotas.** Total quotas can multiply by instance count. Document semantics and test scale-out.

**Non-atomic quota updates.** Concurrent requests can all overshoot the limit. Test races and atomicity.

**Not releasing permits on exceptions.** Semaphores gradually drain even after work ends. Guarantee cleanup on every exit path.

**Releasing permits on caller timeout while the server keeps running.** Actual concurrency exceeds caps because old work still holds resources. Tie permits to server-side processing lifecycle.

**Retrying immediately upon rejection.** Synchronous retries create fresh bursts. Respect `Retry-After`, backoff, and jitter.

**Unbounded fail-open when the limiter store fails.** Dependencies can overload. Pick policy by risk and use conservative local fallbacks where appropriate.

**One quota for all request types.** Light and heavy requests carry different costs. Consider quotas by route, tenant, or weight.

**Evaluating limiters solely by rejected request counts.** Verify SLIs, fairness, downstream capacity, and affected tasks.

## 17. Design and testing checklist

- [ ] Clearly distinguished rate limits, concurrency limits, queue limits, and backpressure.
- [ ] Identified dependencies and resources needing protection.
- [ ] Measured baseline workload, latency, throughput, and saturation.
- [ ] Selected limits based on benchmarks, SLOs, and headroom.
- [ ] Rate-limiting algorithm fits quota and burst semantics.
- [ ] Configured global, tenant, route, or dependency limits as required.
- [ ] Concurrency permits have lifecycle management and cleanup on all exit paths.
- [ ] Queues have max depth, max age, and full-queue policies.
- [ ] Fairness, priority, and reserved capacity are defined.
- [ ] Distributed quotas have documented atomicity semantics and overshoot bounds.
- [ ] Behavior when limiter store fails is defined and tested.
- [ ] Retries have deadlines, budgets, backoff, jitter, and idempotency.
- [ ] Circuit breakers and bulkheads coordinate with limits in the right order.
- [ ] Scenarios cover bursts, races, slow dependencies, tenant overload, and retry storms.
- [ ] Measured allowed/rejected counts, in-flight, permits, queues, downstream, and caller SLIs.
- [ ] Scale-out/scale-in does not alter quotas unexpectedly.
- [ ] Traffic restores gradually after overload and dependency recovery.
- [ ] Evidence links to Experiment ID, config version, and workload profile.

Rate limiting and concurrency limiting help systems control both intake speed and active resource-holding work. When limits match measured capacity, apply at the right scopes, combine queues/backpressure, and are tested on error paths, services can reject overload cleanly, protect dependencies, and preserve quality for valid traffic during load spikes or post-incident recovery.
