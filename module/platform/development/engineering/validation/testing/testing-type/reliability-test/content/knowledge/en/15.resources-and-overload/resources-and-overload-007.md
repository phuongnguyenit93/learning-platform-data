# Testing Controlled Work Rejection When Exceeding Capacity

## Learning Objectives

After this lesson, learners will be able to:

- Explain why early rejection of a portion of work protects the whole system when demand exceeds capacity.
- Distinguish admission control, load shedding, backpressure, rate limiting, and queue bounding.
- Select overload signals and limits aligned with the resource actually saturating.
- Design rejection policies by priority, tenant, request type, and recovery capability.
- Define response contracts for rejected requests, including status codes, retry guidance, and idempotency.
- Build controlled overload tests verifying the system preserves critical workloads and recovers once load drops.
- Evaluate SLIs/SLOs, fairness, business data, and evidence that rejections cause no unintended side effects.

## 1. Why Controlled Work Rejection Is Necessary

Every service has limits on CPU, memory, threads, connections, queues, network, databases, or dependency quotas. When incoming work exceeds completion capacity for long enough, queues grow, requests hold resources longer, and timeouts and retries appear. If the system keeps accepting every request, it can enter cascading overload: new requests steal resources from running ones, dependencies get hammered, latency spikes, and eventually even critical work fails.

**Controlled rejection** proactively turns away or defers a subset of work per policy when the system lacks safe remaining capacity. The goal is giving accepted work a chance to finish properly while bounding queues, latency, and blast radius.

For instance, an API can safely handle 800 requests/second under its current workload. During a burst to 1,500 requests/second, accepting all requests into an unbounded queue can exhaust memory and connections. An admission control policy can admit only within concurrency/queue bounds, return `429` or `503` for the excess per contract, and preserve capacity for payment and order-status flows.

Controlled rejection is not a sign of malfunction. When demand exceeds capacity, failing fast and clearly indicating work was not accepted is safer than accepting it only to time out much later. What must be tested is that the system rejects the right traffic at the right moment, never loses acknowledged work, and recovers automatically once demand returns to manageable levels.

## 2. Distinguishing Overload Protection Mechanisms

Mechanisms often work together while solving different parts of the problem.

| Mechanism | Purpose | Example |
| --- | --- | --- |
| Admission control | Decides whether to accept new work based on current capacity | Capping in-flight requests or permitted active jobs. |
| Load shedding | Drops incoming or queued work to reduce load | Rejecting non-essential requests when queue age crosses threshold. |
| Backpressure | Signals upstream to slow or pause sending rate | Consumers slow down, producers cut publish rate, or streams lower demand. |
| Rate limiting | Caps request rate over time and scope | Token bucket per client, tenant, or API key. |
| Concurrency limiting | Caps simultaneous active work | Dedicated bulkhead per dependency or endpoint. |
| Bounded queue | Caps waiting work | Queue limited to 2,000 jobs; rejects or applies policy when full. |
| Circuit breaker | Stops calling failing or slow dependencies | Opens breaker when error/timeout ratio exceeds threshold. |
| Graceful degradation | Reduces non-essential features to protect core ones | Disables recommendations or stale-tolerant reports under overload. |

Rate limiting usually enforces rates over a time window; admission control can react to instantaneous state such as queue age, active work, and resource pressure. Backpressure attempts to throttle upstream; load shedding refuses excess demand the system cannot safely take on. A resilient system usually layers multiple controls rather than relying on one threshold.

## 3. Determining Safe Capacity Before Setting Thresholds

Do not pick concurrency or RPS limits from a single peak test. Capacity depends on workload mix, payloads, tenant distribution, dependencies, and latency goals.

### 3.1 Capacity Is Not a Single Fixed Number

For example, the same API might handle:

- 1,200 RPS when most requests read from cache.
- 500 RPS when most requests write to the database.
- 250 RPS when each request calls three slow dependencies.
- Even less when one tenant produces a hot key or large payloads.

Therefore, capacity must be established per representative profile and per bottleneck. Document:

- Operation mix and payload distribution.
- Arrival rate, concurrency, and burst duration.
- p95/p99 latency and error rate.
- CPU, memory, thread, connection, and queue pressure.
- Database/dependency throughput and quotas.
- Headroom reserved for failover, batches, or recovery.

### 3.2 Identifying the Safe Operating Region

In load/capacity tests, find where latency begins rising sharply, queues stop stabilizing, or dependencies hit limits. Do not place the admission limit right at the collapse point. Leave headroom to absorb variance and allow the service to finish accepted work.

A practical approach defines:

1. Normal load zone, where SLIs/SLOs hold steadily.
2. High load zone, still servable with headroom.
3. Warning zone, where signals approach guardrails.
4. Overload zone, where admission must throttle or shed work.
5. Unsafe zone, requiring fast rejection, dependency isolation, or stronger protection.

Re-validate thresholds whenever workload, topology, quotas, or SLOs change. Do not apply one uniform RPS cap across endpoints with differing processing costs.

### 3.3 Queueing and Wait Time

With arrival rate \(\lambda\) and completion rate \(\mu\), sustained \(\lambda > \mu\) grows backlog. When queues grow, wait times rise even if individual request service times stay constant.

Little's Law describes the relationship in a stable system:

\[
L = \lambda W
\]

Where \(L\) is the average work items in the system, \(\lambda\) is average throughput, and \(W\) is average residence time in the system. The formula illustrates that large queues/in-flight counts correspond to long wait times at fixed throughput. When a system is unstable because backlog climbs continuously, do not use the formula as a steady-state predictor; measure backlog slope and age directly.

## 4. Selecting Trigger Signals for Admission Control and Load Shedding

A policy relying solely on CPU may trigger too late or miss other bottlenecks. For example, a database connection pool can saturate while service CPU stays low. Choose signals tied to the threatened resource or SLO.

| Signal | What it indicates | Notes |
| --- | --- | --- |
| In-flight requests/concurrency | Work items currently holding resources | Limit per endpoint or dependency when costs differ. |
| Queue depth and oldest age | Queued volume and wait duration | Low depth can still hide a single stuck message. |
| Thread pool active/queue/rejections | Executor saturation | Do not just add threads if downstream is saturated. |
| Connection pool wait/pending | Pressure on database/cache pools | Often an earlier signal than CPU. |
| Dependency latency/errors/quotas | Downstream responsiveness | Separate by dependency and operation. |
| CPU throttling/run queue | Compute or quota shortage | Low CPU utilization does not rule out container throttling. |
| Memory/GC/heap pressure | Risk of pauses or OOM | Unbounded queues can steadily grow memory. |
| Disk/network saturation | I/O becoming a bottleneck | Track both latency and throughput. |
| SLO/error budget burn | User-facing impact | Use agreed business boundaries and measurement windows. |

### 4.1 Combined Signals and Hysteresis

A single signal can fluctuate. Use multiple signals or time windows to avoid oscillating admission toggles. For example, begin throttling admission when both queue age and pool wait exceed thresholds over a short interval; relax gradually only after both drop below lower thresholds across a stability window.

Hysteresis introduces two distinct thresholds: one to engage protection and a lower one to disengage. This reduces oscillation when load hovers near a boundary.

### 4.2 Reaction Must Be Fast Enough

If metrics update once per minute while queues fill in seconds, the controller reacts too late. Evaluate sampling interval, propagation delay, control loop latency, and policy enforcement time. Fast local admission limits can pair with slower autoscaling or global controllers.

## 5. Designing Admission Control

Admission control decides whether new work may enter the system. Decisions should happen before work consumes large unrecoverable resources.

### 5.1 Concurrency Limits

Concurrency limits work well when each request holds threads, connections, or memory during execution. For example, allow at most 300 concurrent requests onto a dependency path. Once reached, new requests are rejected or wait in a very small, time-bounded queue.

Advantages:

- Directly caps work items occupying resources.
- Maps cleanly to pool/thread capacity.
- Can be split per endpoint, tenant, or dependency.

Risks:

- One slow request can occupy a slot long and lower throughput.
- A global limit can let one tenant monopolize slots.
- Setting it too low underutilizes resources and causes needless rejections.
- Setting it too high may just push the bottleneck to the database.

### 5.2 Token Buckets and Rate Limits

Token buckets cap average rate while absorbing brief bursts. A bucket has capacity \(C\) and refill rate \(r\) tokens/second; each request consumes tokens according to its cost. Without tokens, requests are rejected or queued per policy.

For operations of varying cost, charge weighted tokens instead of one token per request. For instance, a cache read costs 1 while a heavy report query costs 10. Weights must be calibrated through measurement; otherwise limits can be unfair or fail to reflect real resource usage.

Token buckets at the gateway alone do not protect downstream dependencies if one admitted request fans out into many calls. Service/dependency-boundary limits may also be needed.

### 5.3 Bounded Queues and Wait Deadlines

When queueing instead of rejecting immediately, queues must enforce bounds:

- Maximum depth.
- Maximum queue age or wait deadline.
- Maximum memory/bytes, not just message count.
- Priority and fairness policies.
- Full-queue behavior: reject, shed low-priority work, or route to a durable queue if appropriate.

A durable queue does not mean infinite intake. Disk, retention, quotas, and downstream processing remain finite. An overly deep queue can turn overload into unacceptable business delays.

### 5.4 Deadline-Aware Admission

If a request's remaining deadline is shorter than expected minimum wait plus processing time, admitting it wastes resources only to time out. An admission controller can fail fast when completion within deadline is impossible, though estimates must be well-grounded and never drop critical work based on noisy predictions.

Propagate deadlines end-to-end to dependencies, queues, and workers. Never configure standalone timeouts longer than the overall deadline.

## 6. Designing Priority-Based Load Shedding

Under excess demand, not all work carries equal importance. Load shedding drops or defers lower-priority work first to preserve critical journeys.

### 6.1 Work Classification

An illustrative classification:

| Class | Examples | Overload policy |
| --- | --- | --- |
| Critical | Payment confirmation, order state updates, access control | Reserve dedicated capacity; reject only under strict safety conditions. |
| Important | Order lookups, key profile updates | Limit rate/concurrency; prioritize behind critical. |
| Deferrable | Emails, analytics, background reports | Bounded queue, defer, or throttle down. |
| Optional | Recommendations, previews, non-essential enrichment | Disable or return fallbacks under overload. |

Classifications must be agreed with business owners. Never assume a low-traffic endpoint is unimportant; rare operations can be business-critical.

### 6.2 Capacity Reservation and Bulkheads

Dedicate a slice of concurrency/connections to critical workloads so background jobs or heavy tenants cannot consume all capacity. Bulkheads isolate pools, queues, or quotas by class of service or dependency.

Over-reserving leaves capacity idle and cuts utilization; under-reserving fails to protect critical flows. Measure peak demand per class and test when one class spikes suddenly.

### 6.3 Multi-Tenant Fairness

One tenant can generate massive load and consume all capacity. Per-tenant rate limits, weighted fair queueing, or quotas prevent noisy neighbors. Verify:

- Large tenants cannot monopolize workers/connections.
- Small tenants retain minimum progress.
- Limiting one tenant does not affect other tenants' data.
- Quotas and burst allowances apply consistently across instances.
- Responses when a tenant exceeds quota are clear and do not trigger system-wide retry storms.

## 7. Response Contracts for Rejections

Controlled rejection requires clear responses so callers do not retry improperly.

### 7.1 Status Codes and Semantics

In HTTP, commonly used codes include:

- `429 Too Many Requests` when a caller/tenant exceeds a rate limit or quota.
- `503 Service Unavailable` when the service temporarily cannot accept more work due to capacity/dependencies or maintenance.

Choose codes per contract and distinguish causes. Never return `200` with a failure body if clients, monitoring, and SLOs treat `200` as success. Nor return generic `500` when callers could adjust retries using an explicit overload status.

### 7.2 Retry Guidance

If retrying later is valid, provide `Retry-After` or equivalent retry guidance. Values should reflect realistic wait times rather than one fixed number causing synchronized retries across clients. Clients need exponential backoff and jitter; servers should not encourage retrying faster than recovery speed.

If rejected prior to acceptance, responses should explicitly state the operation was not accepted per contract. If the request was already queued or committed yet the response was lost, that is a separate unknown-outcome case; callers must check status via operation ID/idempotency key before resending.

### 7.3 Idempotency and Side Effects

For write operations, admission decisions must happen before side effects if the system intends to report "not accepted." If the system already committed or emitted a side effect before noticing overload, it cannot simply return `429` assuming the caller can safely resend.

Ensure you:

- Keep idempotency keys stable across retries.
- Persist operation IDs once durable work is accepted.
- Expose queryable status for unknown outcomes.
- Never create charges, orders, or events before admission succeeds.
- Use outbox/inbox or deduplication for asynchronous side effects.

## 8. Backpressure and Upstream Coordination

When upstream can throttle down, backpressure is usually preferable to filling queues and rejecting late. For instance, consumers can reduce demand requests, broker producers can wait on quotas, or stream processors can lower emission rates.

Effective backpressure must propagate end-to-end. If service A signals slow down to B yet B keeps accepting client requests into an unbounded queue, overload simply shifts to B.

Verify:

- Does upstream actually lower arrival rate upon receiving signals?
- Are signals dropped across proxies, gateways, or retry layers?
- Can backpressure cause deadlocks or starvation?
- Are queues between layers bounded?
- When downstream recovers, does upstream ramp up too fast and create bursts?

Not all callers support backpressure. For external clients or mobile apps, controlled rejection and retry guidance are often more suitable.

## 9. Graceful Degradation and Protecting Critical Paths

Under overload, systems can disable or lower quality on non-essential features to preserve primary flows.

Examples:

- Temporarily disable synchronous recommendations and analytics.
- Serve cached/stale data within allowed freshness bounds.
- Lower dashboard refresh rates.
- Defer emails/notifications to durable queues.
- Serve simpler responses instead of fanning out to multiple dependencies.
- Quota-limit large reports or exports.

Graceful degradation requires an explicit contract. Never serve stale data for operations demanding exact state such as account balances or access permissions unless business rules allow it. Never drop mandatory side effects without persisting a pending state and a mechanism to complete them later.

## 10. Autoscaling Does Not Replace Controlled Rejection

Autoscaling adds capacity, yet carries lag: detection, decision, provisioning, startup, warm-up, and load balancer registration. Overload can strike before new instances become ready. If a downstream dependency is the bottleneck, adding service replicas can overload databases or providers further.

A safe design combines:

- Fast-reacting local admission limits.
- Bounded queues and backpressure.
- Autoscaling with cooldowns and caps.
- Capacity reservations for critical workloads.
- Circuit breakers/bulkheads for dependencies.
- Load shedding when demand still exceeds safe capacity.

Testing must include cold starts and autoscaling delays rather than assuming new capacity appears instantaneously.

## 11. Designing Reliability Tests for Controlled Rejection

### 11.1 Test Hypothesis

Example:

> When arrival rate exceeds safe capacity, the service rejects excess requests before exhausting threads/connections/queues; critical workloads stay within SLO, rejected requests produce no side effects, and the system automatically returns to normal once demand drops.

### 11.2 Preparing the Baseline

Record:

- Workload mix, arrival rate, concurrency, and payloads.
- Current capacity/limits per endpoint, tenant, and dependency.
- p50/p95/p99, success/rejection/error rates.
- Thread, connection, queue, memory, CPU, and dependency pressure.
- Business transaction ledger and idempotency keys.
- SLOs for critical and deferrable workloads.

The load generator must have enough capacity to sustain the arrival schedule. Monitor configured vs. actual rate; if the generator slows down, overload measurements become invalid.

### 11.3 Scenario Matrix

| Scenario | Purpose | Evidence to collect |
| --- | --- | --- |
| Stepped load ramp | Find when admission starts rejecting | Arrivals, accepted/rejected, latency, resource pressure. |
| Short burst | Verify token buckets and burst allowances | Burst size, rejection timing, queue age, recovery. |
| Sustained overload | Verify bounded queues and load shedding | Queue ceiling, memory, p99, rejection ratio. |
| Slow dependency | Verify per-dependency limits | Pool wait, breaker state, per-dependency concurrency. |
| Noisy neighbor tenant | Verify fairness/quotas | Per-tenant rejections and latency of other tenants. |
| Critical + optional mix | Verify priority/capacity reservation | Critical success, optional rejection/degradation. |
| Delayed autoscaling | Verify protection before new capacity is ready | Startup delay, admission behavior, SLOs. |
| Caller retries | Verify retry storms and `Retry-After` | Retry rate, jitter, physical/logical attempt ratio. |
| Crash post-admission | Verify accepted work and unknown outcomes | Operation ledger, idempotency, queue durability. |
| Demand drop post-overload | Verify recovery/hysteresis | Rejection rate, backlog drain, resource normalization. |

### 11.4 Execution Sequence

1. Run baseline at normal load and confirm SLIs/SLOs.
2. Step up arrival rate, holding each step long enough to observe queues and resources.
3. Record when admission begins rejecting and which signal triggered it.
4. Continue to the planned overload target without exceeding safety guardrails.
5. Check critical workloads, tenant fairness, and side effects of rejected requests.
6. Stop ramping or drop arrival rate per scenario.
7. Observe queues, retries, resources, and rejection controllers returning to normal.
8. Reconcile ledgers to confirm accepted work completed and rejected work was not processed unintentionally.
9. Repeat with dependency faults or burst profiles if the hypothesis requires it.

## 12. Pass/Fail Criteria

| Criterion | Pass | Fail |
| --- | --- | --- |
| Bounded resources | In-flight, queues, memory, and pools stay within defined bounds | Queues grow unboundedly or resources exhaust past guardrails. |
| Controlled rejection | Excess requests rejected early per policy | Requests sit long then bulk-timeout or wrong groups rejected. |
| Critical workloads | Critical journeys maintain committed SLOs/guardrails | Optional workloads steal capacity causing critical path failures. |
| Response contract | Status codes and retry guidance match semantics | Callers misread acceptance or retry in lockstep. |
| Correctness | No lost/duplicate side effects; accepted work has deterministic outcome | Acknowledged requests lost or operations executed repeatedly. |
| Fairness | Quotas/priorities enforced per policy | One tenant or class monopolizes resources outside design. |
| Recovery | When load drops, rejections stop cleanly and backlog drains | Controllers get stuck, oscillate, or fail to recover. |
| Observability | Metrics/logs explain decisions and impact | Cannot determine why requests were rejected or how much work was affected. |

Rejection rate does not need to be zero in overload scenarios; the goal is rejecting accurately per policy while keeping accepted work healthy. Conversely, a test with low rejection rates where latency, memory, or queues spiraled out of control still fails.

## 13. Example: Protecting an Order API When the Database Overloads

Suppose an order API handles normal traffic of 400 RPS. Each request creates a database transaction and an outbox event. Measured safe capacity for this workload mix is about 600 RPS with p99 under 300 ms. During a campaign, arrival rate rises to 1,000 RPS.

If the API keeps accepting every request:

- The connection pool fills quickly.
- Requests wait for connections and hold threads.
- Clients time out and retry.
- QPS and lock contention escalate further.
- Queue/outbox backlogs pile up.
- Order-status read operations degrade as well.

A protective policy can:

1. Cap write concurrency to match database capacity.
2. Reserve a portion of connections for critical/read paths.
3. Reject excess requests with `503` or `429` per contract.
4. Return retry guidance with appropriate jitter.
5. Return accepted only after transaction/outbox persistence succeeds.
6. Use idempotency keys so client retries do not create duplicate orders.
7. Throttle or defer analytics/exports.
8. Monitor rejections, p99, DB pool wait, outbox age, and business success.

In testing, generate 1,000 RPS with a representative mix. Verify the system accepts only capacity-bounded work, rejected traffic receives clear responses, critical paths meet targets, no duplicate orders occur, and rejection rates normalize when traffic drops back to 400 RPS. Reconcile an independent transaction ledger rather than relying solely on HTTP statuses.

## 14. Caller Retry Behavior and Amplification Risk

Controlled rejection works only if callers react properly. If every client receives `503` and retries immediately, the system can trigger a retry storm worsening overload.

Check:

- Callers distinguish retryable vs. non-retryable responses.
- Retries have attempt caps and overall deadlines.
- Backoff includes exponential growth and jitter.
- `Retry-After` is honored without synchronizing all clients onto the exact same timestamp.
- Write requests preserve idempotency keys across retries.
- Callers apply circuit breakers or rate reduction when upstream rejects repeatedly.
- Callers do not retry unknown outcomes before checking state.

Servers and clients must agree on contracts. Servers cannot guarantee effective load shedding if upstream ignores responses and keeps sending at the same rate.

## 15. Recovery After Overload Subsides

Once demand returns to normal, the system must exit shedding mode controlledly. Opening admission too fast while backlogs and dependencies are still recovering can trigger a second overload wave.

Check:

- Do queue age/depth drop at the expected rate?
- Does retry backlog create a burst when dependencies recover?
- Does autoscaling scale in prematurely?
- Does hysteresis prevent rapid limit toggling?
- Are capacity reservations restored properly?
- Do caches, connection pools, and workers warm up smoothly?
- Are rejected requests retried per caller policy or dropped per contract?
- Do SLIs/SLOs stay stable across a stability window?

If a request was rejected prior to admission, the server has no obligation to recreate the work unless specified by contract. If work was durably accepted, the system must track it to completion or a reconcilable state.

## 16. Metrics and Evidence to Monitor

| Category | Metrics/evidence | Meaning |
| --- | --- | --- |
| Admission | Offered, accepted, rejected, and deferred rates | How well is the admit/reject policy working? |
| Rejection reasons | Limit, queue full, deadline, dependency, or tenant quota | Why were requests rejected? |
| Latency | p50/p95/p99 of accepted and rejected responses | Are rejections fast; does accepted work still meet SLO? |
| Resources | In-flight, threads, connections, memory, CPU, FDs | Are resources kept within bounds? |
| Queues | Depth, bytes, oldest age, retries, DLQ | Is waiting work piling up or stuck? |
| Dependencies | QPS, latency, errors, quotas, breaker states | Is load shedding protecting downstream? |
| Fairness | Accepted/rejected per tenant and priority class | Is the policy causing noisy neighbors or starvation? |
| Retries | Attempts per logical request, backoff, `Retry-After` compliance | Are callers amplifying load? |
| Correctness | Operation IDs, idempotency outcomes, duplicates/missing | Did rejections and retries corrupt business logic? |
| Recovery | Time to normal admission, backlog drain, SLI stabilization | How long did the system take to normalize? |

Metrics should carry labels by service, endpoint, tenant tier, or class of service at reasonable cardinality. Avoid using raw user IDs, request IDs, or idempotency keys as metric labels; place granular IDs in access-controlled logs/traces.

## 17. Common Design and Testing Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Triggering shedding solely on CPU | Misses pool, queue, or dependency bottlenecks | Combine resource- and SLO-aligned signals. |
| Unbounded queues | Memory/disk and message age grow indefinitely | Bound by count, bytes, and age. |
| Rejecting too late | Requests hold expensive resources before timing out | Enforce admission before expensive work. |
| Rejecting all requests identically | Critical paths suffer alongside optional work | Use priorities, reservations, and bulkheads. |
| Global limits ignoring tenants | Noisy neighbors consume capacity | Enforce per-tenant quotas and fairness. |
| Returning `200` for unaccepted requests | Clients and SLIs misread state | Clear response contracts and queryable operation state. |
| Retries without jitter | Clients retry simultaneously in bursts | Use backoff, jitter, attempt caps, and retry budgets. |
| Scaling consumers/replicas unboundedly | Overloads downstream more severely | Scale per bottleneck and guardrails. |
| Measuring only rejection rate | Can overlook accepted-work latency/correctness | Measure accepted, rejected, data correctness, and recovery. |
| Equating zero queue depth with recovery | Messages may be in DLQ or side effects unfinished | Reconcile end-to-end business completion. |
| Not testing when demand falls | Controllers may stall or oscillate | Test recovery, hysteresis, and stability windows. |

## 18. Pre-Acceptance Checklist

- [ ] Safe capacity defined per workload mix and dependency.
- [ ] Admission signals tied to bottlenecks with adequate sampling/response speed.
- [ ] Concurrency, rate, and queues have explicit bounds.
- [ ] Queue bounds account for count, bytes, and message age as needed.
- [ ] Critical, important, deferrable, and optional classes have approved policies.
- [ ] Tenant fairness and capacity reservations verified.
- [ ] Response contracts distinguish `429`, `503`, accepted, and unknown outcomes.
- [ ] Retry guidance includes backoff, jitter, attempt limits, and deadlines.
- [ ] Idempotency protects side effects when callers retry.
- [ ] Backpressure/autoscaling do not shift overload onto other dependencies.
- [ ] Fault/load scenarios include guardrails and stop conditions.
- [ ] Accepted work preserves SLIs/SLOs and business invariants.
- [ ] Rejected work produces no side effects and is never misreported as accepted.
- [ ] As load drops, admission and backlogs stabilize smoothly.
- [ ] Logs/metrics/traces explain rejection reasons and business outcomes.

## Conclusion

When demand exceeds safe capacity, admission control and load shedding allow systems to reject excess work early, preserve resources for critical flows, and stop cascading overload. Policies must rest on real workloads and bottlenecks, enforce queue/concurrency/rate bounds, maintain priorities and fairness, provide clear response contracts, and enforce safe retry/idempotency semantics. Reliability tests must prove both rejection behavior and accepted-work integrity: resources do not exhaust, critical SLIs/SLOs remain protected, data is neither lost nor duplicated, and the system returns to stability once load drops.
