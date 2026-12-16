# Backpressure and Signals Returned to Callers

When requests or work arrive faster than processing capacity, the system begins accumulating work. If it keeps accepting every request, queues, connections, memory, and wait times grow. Requests that could otherwise finish quickly gradually slow down, time out, and retry; additional load from retries overloads the system even more. Backpressure is a way of signaling insufficient processing capacity so the sender slows down, waits, adjusts concurrency, or rejects work in a controlled manner.

A backpressure mechanism is only useful when the signal reaches the caller and the caller knows what to do. A server can return 429 or 503, a stream can pause data delivery, a broker consumer can reduce fetched messages, or an async API can return a non-accepted status with a retry time. If callers ignore the signal and retry immediately, backpressure turns into another wave of load.

In reliability testing, the entire feedback loop must be verified: the system detects saturation, limits pending work, emits appropriate signals, callers throttle down, and the system recovers without losing or duplicating work. This lesson covers designing backpressure, choosing return signals, controlling retries and load shedding, measuring SLI/SLO impact, and building test scenarios from normal load to overload.

## 1. What Is Backpressure?

Backpressure is a mechanism for regulating the rate or volume of work entering a component based on that component's current processing capacity. When a consumer cannot keep up with a producer, the consumer or an intermediary sends a signal telling the producer to slow down, pause, or send more only when capacity is available.

The goal is not to hold onto every request at all costs. The goal is to protect the system from unbounded accumulation, keep latency within controllable bounds, and preserve capacity for critical work.

A basic backpressure loop:

1. Producer sends a request or message.
2. Consumer processes and measures busyness, queues, wait times, or resources.
3. When approaching limits, consumer reduces intake or emits rejection/deferral signals.
4. Producer slows down, lowers concurrency, waits, or reschedules.
5. When capacity recovers, both sides ramp traffic gradually per policy.

~~~mermaid
flowchart LR
    P[Producer / Caller] --> A[Admission control]
    A --> Q[Bounded queue]
    Q --> C[Consumer]
    C --> M[Metrics: queue, latency, capacity]
    M --> A
    A -->|Accept| Q
    A -->|Slow down / Reject| P
~~~

Backpressure must be designed at the right boundaries. If rate limiting is only at the gateway while an internal service creates unbounded queues, pressure is merely pushed deeper into the system. If only the consumer lowers concurrency while the producer keeps thousands of pending requests in memory, the system can still exhaust resources.

## 2. Distinguishing Backpressure from Related Mechanisms

The following mechanisms often work together but solve different problems:

| Mechanism | Purpose | Example |
|---|---|---|
| Backpressure | Adjust producer rate to consumer capacity | Consumer reduces demand or returns deferral signals |
| Rate limiting | Limit request rate per quota or policy | Maximum 100 requests/second for a client |
| Concurrency limiting | Limit simultaneous in-flight tasks | Maximum 40 active requests processing |
| Admission control | Decide whether to accept new work | Accept only while queues and pools have headroom |
| Load shedding | Drop lower-priority work under overload | Reject heavy reports to preserve checkout |
| Circuit breaker | Stop calling failing dependencies to prevent amplification | Open circuit when dependency error rate is high |
| Transport flow control | Regulate byte flow on a connection | TCP receive window or HTTP/2 stream window |

Rate limits can be fixed by quota even when a service has spare capacity. Backpressure usually reflects dynamic processing capacity. Concurrency limits protect active execution counts; rate limits protect arrival rates. Admission control uses one or more signals to accept or reject. Load shedding is the action of dropping load when part of the workload must be prioritized.

Do not use these names interchangeably on dashboards or in API contracts. Operators need to know whether a request was rejected due to a caller's quota, service saturation, or an unavailable dependency.

## 3. Why Queues Must Be Bounded

Queues absorb short-term fluctuations, not add processing capacity. If long-term arrival rate exceeds completion rate, backlog grows until hitting resource limits or business deadlines.

Let:

- \(\lambda\): work arrival rate.
- \(\mu\): work completion rate.
- \(Q\): number of waiting tasks.

Approximate backlog growth rate:

\[
\text{Net queue growth} = \lambda - \mu
\]

If a producer sends 180 messages/second and a consumer finishes 150 messages/second, net backlog grows by about 30 messages/second. An unbounded queue turns this gap into ever-increasing wait times and memory usage.

Little's Law relates average work in the system to arrival rate and dwell time:

\[
L = \lambda W
\]

Where \(L\) is the average number of items in the system, \(\lambda\) is the average arrival rate, and \(W\) is the average time an item spends in the system. As wait time rises, in-system request counts also rise if arrival rate stays constant. Thus, bounding queues and concurrency protects resources, rather than merely lowering a dashboard number.

### 3.1. Choosing Queue Bounds

Queue limits should be based on:

- Average and maximum memory per request/message.
- Business deadlines and latency budgets.
- Processing rate at safe capacity levels.
- Burst size to absorb.
- Number of consumers and scaling capability.
- Number of queues/partitions and total available memory.

A queue of 10,000 small messages differs drastically from a queue of 10,000 large payloads. Bound both item count and byte size where supported. For work with deadlines, also bound maximum age; an expired message may hold no value even if queue space remains.

### 3.2. Full Queues Must Have Clear Policies

When a queue reaches its limit, the system can:

- Reject new work immediately.
- Pause producer or consumer intake.
- Wait briefly within deadline limits.
- Persist work to durable storage with a dedicated quota.
- Drop lower-priority work per published policy.

Never silently drop critical work. If dropping is chosen, define which work types may be dropped, record metrics, and provide notification or catch-up mechanisms.

## 4. Where Does Admission Control Live?

Admission control decides whether work enters expensive processing paths. It can sit at multiple layers:

| Location | Available signals | Action |
|---|---|---|
| API gateway | Quota, request rate, tenant, upstream health | 429, 503, concurrency limit |
| Application server | In-flight count, thread pool, memory, deadline | Early rejection or bounded queueing |
| Internal service | Dependency latency, pool wait, queue age | Reduce concurrency or reject new calls |
| Message producer | Broker quota, partition pressure, ack latency | Pause, shrink batches, or wait for confirmation |
| Consumer | Queue lag, processing time, downstream capacity | Reduce polling, pause partitions, or reduce demand |
| Database access layer | Connection pool, lock wait, query queue | Limit queries and reject early |

The closer admission control sits to the work source, the better it avoids wasting resources in earlier layers. However, gateways do not always know real database or partition capacity. Aggregated signals from inner layers may be needed, while avoiding overly sensitive control loops or stale metrics.

### 4.1. Conditional Acceptance

A system can accept lightweight requests while rejecting heavy ones as capacity shrinks. For instance, keep serving order status lookups while temporarily rejecting large report exports. This requires categorizing operations and defining priorities before overload occurs.

### 4.2. Deadline-Aware Admission

If expected wait time plus processing time exceeds a request's deadline, accepting it into a queue only wastes resources. Admission control can reject early with proper retry signals or switch to async processing if the contract supports it.

Do not promise completion times if the system lacks a reliable basis for prediction. If returning `accepted` for an async job, persist the job durably before confirming.

## 5. Ways to Create Backpressure

### 5.1. Bounded Queues

Limit the count or bytes allowed to wait. When full, producers must wait or receive a rejection. This prevents backlogs from consuming all memory.

### 5.2. Pull-Based Consumption

Consumers actively pull work when capacity exists. For example, workers poll for more messages only when active tasks fall below the concurrency limit. Pull-based approaches do not automatically solve everything if consumer prefetch is too high or broker/client buffers are unbounded.

### 5.3. Demand Signaling

In reactive stream models, consumers request a specific number of elements. Producers emit only within that demand. When a consumer drops demand to zero, the producer pauses emission until new demand arrives.

### 5.4. Pause/Resume

Consumers can pause partitions or subscriptions when downstream saturates, then resume when capacity recovers. Track lag while paused and ensure message retention or deadlines are not breached.

### 5.5. Bounded Blocking

Producers may wait briefly for queue space. Waiting must have a deadline and not hold threads/connections too long. On timeout, return a rejection signal or reschedule per contract.

### 5.6. Early Rejection

When capacity is absent or a request cannot finish within its deadline, reject before doing expensive work. Early rejection typically protects systems better than accepting requests and letting them time out much later.

## 6. Concurrency and Connection Limits

Concurrency limits protect resources being used simultaneously. A service can set separate limits for:

- Overall requests.
- Requests by route or operation type.
- Calls to each dependency.
- Database connections.
- Workers or message handlers.
- Heavy jobs and background tasks.

Limits should be grounded in benchmarks and headroom, not simply maximum configurable thread or connection counts. Raising concurrency too high can increase database locks, memory usage, and context switching, lowering actual throughput.

### 6.1. Bulkheads

Bulkheads split resources into separate pools or quotas so one workload cannot consume another's capacity. For example, checkout has a separate pool from reporting; large tenants have dedicated quotas; slow dependencies cannot hold all service workers.

### 6.2. Sizing Limits per Dependency

An API may handle 500 concurrent requests while the database only sustains 80 concurrent queries at target latency. Bounding total requests is insufficient; bound concurrency on the database call path and place a small, finite queue in front of it.

### 6.3. Avoid Holding Resources While Waiting

If a request waits a long time for a pool slot, it may still hold HTTP connections, memory, contexts, or locks. Admission control should happen before acquiring expensive resources wherever possible.

## 7. Rate Limits, Token Bucket, and Leaky Bucket

Rate limiting caps request arrival rates. Two common algorithms:

### 7.1. Token Bucket

A bucket accumulates tokens at a fixed rate up to a maximum capacity. Each request consumes a token; if none remain, the request waits or is rejected. This allows short bursts within bucket capacity while controlling long-term average rate.

For example, a bucket with capacity 60 tokens refilling at 10 tokens/second allows bursts up to 60 requests when full, then sustains roughly 10 requests/second long term.

### 7.2. Leaky Bucket

Requests enter a queue and drain at a steady rate. If the queue fills, new requests are rejected or wait per policy. This smooths out bursts but requires bounded queues and deadlines.

### 7.3. Quota-Based vs. Capacity-Based Rate Limits

Fixed quotas can apply per API key, tenant, user, or plan tier. Capacity-based backpressure varies with service state. If combining both, return signals must make clear whether the caller hit its quota or the service is temporarily overloaded.

Do not rely solely on gateway rate limits if a tenant can send different request types with vastly different costs. Cost units or per-operation quotas can be used, provided they are explainable to callers and measurable in the system.

## 8. Adaptive Concurrency and Latency Signals

Some systems adjust concurrency based on latency or queue signals. When dependency latency climbs, lowering concurrent calls prevents creating more waiting requests. As latency stabilizes, limits can gradually rise.

An adaptive controller needs:

- Sufficiently fresh signals with appropriate resolution.
- Minimum and maximum bounds.
- Controlled ramp-up/down rates.
- Observation windows and hysteresis to prevent oscillation.
- Separation by dependency or request type when costs differ.
- Fallback behavior when metrics are missing.

Avoid changing concurrency too fast in response to a single spike. If limits drop sharply and rebound repeatedly, throughput and latency will oscillate. Tests should inject fluctuating latencies, telemetry failures, and slow dependency recoveries to evaluate controller stability.

## 9. Load Shedding and Work Prioritization

When a system cannot process every request, load shedding drops or defers some work to protect critical functions.

Categorization options:

- Critical: core operations to keep, such as transaction confirmation or vital state updates.
- Important: necessary operations that can tolerate delay, such as history lookups.
- Best effort: recommendations, analytics, or retryable tasks.
- Background: reports, aggregations, or batch jobs that can be deferred.

Priorities must be predefined, bounded, and protected against starvation. If every tenant marks requests as critical, prioritization loses meaning. Also ensure rejected best-effort operations can be rescheduled if business rules require it.

### 9.1. Graceful Degradation

Under capacity shortages, systems can skip optional features while preserving main flows. For instance, checkout keeps working while temporarily hiding recommendations; status lookups continue while exports are deferred.

Responses to callers must show what completed, what was skipped, and what is pending. Never return generic success if a critical business piece did not happen.

### 9.2. No Arbitrary Drops

For payments, orders, committed events, or audit-required data, silent drops can cause business loss. Store durable intent, return a job ID, or route to a dead-letter queue with a handling process. Load shedding only drops work permitted by contract.

## 10. Signals Returned to Callers

A backpressure signal must tell the caller:

1. Whether the request was accepted.
2. If rejected, whether the cause is quota, service overload, or dependency unavailability.
3. Whether retries are permitted.
4. How long to wait or what policy to follow.
5. Which operation ID or idempotency key to retain for retries.
6. Whether a status lookup endpoint exists if the outcome is uncertain.

Messages should be stable, include machine-readable error codes, and provide operator guidance—never rely purely on free-form text.

### 10.1. HTTP 429 and 503

- **429 Too Many Requests:** typically used when the caller exceeds its request limit or quota.
- **503 Service Unavailable:** used when the service is temporarily unable to serve, such as being overloaded or unready.
- **Retry-After:** can specify wait time in seconds or an HTTP-date when the server has a basis for guidance.

Do not use 429 for every internal overload when the caller has not breached a quota; 503 better expresses temporary lack of service capacity. Status selection must stay consistent across the API contract and gateway.

Illustrative response example:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 3

{
  "type": "https://api.example.test/problems/temporary-overload",
  "title": "Service temporarily overloaded",
  "status": 503,
  "code": "TEMPORARY_OVERLOAD",
  "retryable": true,
  "requestId": "req-7f21",
  "operationId": "op-91a2"
}
~~~

This is an example contract. Do not set `Retry-After` arbitrarily if the server cannot estimate when capacity will recover. Without an estimate, callers can still use exponential backoff with jitter as documented by the API.

### 10.2. gRPC

gRPC can use `RESOURCE_EXHAUSTED` for resource or quota limits and `UNAVAILABLE` when a service is temporarily unreachable. Retry policies can leverage platform metadata or retry info. Callers must separate retryable from non-retryable errors and respect deadlines.

### 10.3. Message Brokers

For message processing, backpressure can take the form of pause/resume, lowering prefetch, reducing consumer concurrency, or withholding ACKs until processing finishes. Broker-specific flow control and redelivery must be tested against the broker's contract.

Never ACK messages just to shrink queue depth if side effects have not committed. If a consumer must reject a message, clearly define nack/requeue, dead-lettering, and retry limits.

### 10.4. Streaming and Reactive Protocols

In streams, consumers can request the next N items or bytes. Producers must respect demand and stop emitting when capacity runs out. In HTTP/2, TCP, or stream APIs, transport-layer flow control bounds transfer buffers but does not replace business-level admission control.

## 11. How Callers Must Respond

The server emits signals, yet callers must execute the corresponding policy. A well-behaved caller:

- Classifies errors by status/code, not generic exceptions alone.
- Respects `Retry-After` when present.
- Uses exponential backoff and jitter on retries.
- Retains the same idempotency key for the same logical operation.
- Caps retry attempts and total deadline.
- Lowers concurrency when receiving repeated overload signals.
- Does not retry validation errors or unrecoverable business errors.
- Uses circuit breakers or pauses dependency calls when needed.
- Records request IDs and states to support reconciliation.

Illustrative backoff formula:

\[
\text{delay}_n = \min(\text{maxDelay},\text{baseDelay}\times 2^n) + \text{jitter}
\]

Jitter must be bounded so total delay stays within deadlines. If the server returns `Retry-After`, callers must combine that guidance with retry budgets and deadlines—avoid synchronized retries across thousands of clients at the exact same instant.

### 11.1. Never Blindly Retry Operations with Side Effects

If a caller hits a timeout or 503 after the server may have committed, retry with the same key or query the operation ID before initiating a new operation. An overload signal alone does not prove the request was not executed.

### 11.2. Retry Budgets

Set retry budgets per operation, dependency, or client. Once the budget is exhausted, return a terminal error or move to an async workflow. Track original attempts versus retry attempts; if retries dominate traffic, the system may be self-amplifying overload.

### 11.3. Reducing Concurrency

Callers can reduce concurrent requests after multiple backpressure signals, then ramp back up steadily as successes stabilize. Ramping back too fast can induce oscillation. Define recovery speed and coordination across multiple callers.

## 12. Backpressure Across Multi-Service Chains

A request may traverse gateway, service A, service B, database, and broker. If B slows down, A may accumulate requests waiting on B. If A keeps accepting traffic from the gateway, internal queues swell; the gateway only sees A still responding and remains unaware of pressure building deep inside.

Backpressure must propagate backward along the chain:

1. B notifies A of reduced capacity or rejects new calls.
2. A reduces concurrency to B and caps queues waiting on B.
3. A returns appropriate signals to the gateway or caller.
4. Gateway/caller throttles down or returns guided errors.
5. When B recovers, A ramps traffic gradually within limits.

~~~mermaid
flowchart LR
    U[Caller] --> G[Gateway]
    G --> A[Service A]
    A --> B[Service B]
    B --> D[(Database)]
    D -. pressure .-> B
    B -. backpressure .-> A
    A -. backpressure .-> G
    G -. 429 / 503 / retry guidance .-> U
~~~

Do not allow every service to retry independently. Multi-layer retries multiply requests exponentially. Designate which layer owns retries and propagate deadlines, correlation IDs, and idempotency keys end to end.

### 12.1. Timeout Budgets

The caller's overall deadline must be passed down to services. Each hop consumes only part of the budget and stops work once the deadline expires, unless work was durably accepted for async processing.

### 12.2. Backpressure and Circuit Breakers

Backpressure regulates workload volume; circuit breakers stop calling failing dependencies. When dependencies recover, half-open probes can test readiness before raising traffic. Both mechanisms should coordinate to avoid both flooding an unhealthy dependency and growing large internal queues.

## 13. Priority and Fairness Across Callers

If one caller consumes most capacity, other callers can starve. Dedicated quotas or concurrency limits can be enforced per tenant, client, operation class, or priority.

A fair policy requires:

- Maximum caps per caller or group.
- Guaranteed minimum capacity for critical flows.
- Preventing any tenant from building an unbounded queue.
- Priority mechanisms that do not starve lower-priority groups indefinitely.
- Tracking rejection rates and latencies by group.

Avoid putting arbitrary individual user IDs into metric labels if it creates excessive cardinality. Use bounded tenant groups or tiers, placing specific IDs in access-controlled logs/traces.

## 14. Designing Consistent API Signals

A good API contract defines:

| Field | Meaning |
|---|---|
| HTTP/gRPC status | Protocol-level outcome group |
| Error code | Stable code for client classification |
| Retryable | Whether retrying is permitted per contract |
| Retry guidance | `Retry-After` or backoff policy |
| Request ID | Lookup for logs and traces |
| Operation ID | Lookup for logical operation status |
| Idempotency key | Identifies retries of the same operation |
| Scope | Quota, tenant, route, dependency, or service overload |
| Detail | Safe explanation without leaking sensitive internal info |

Never expose internal details like private hostnames, stack traces, topology, or security state to unauthorized callers. Error codes must remain stable across versions so clients do not depend on wording.

### 14.1. Accepted Does Not Mean Completed

Async APIs can return `accepted` once a job is durably persisted. Responses require a job/operation ID and a way to query status. If queues are full and jobs cannot be saved, never return `accepted` and silently drop work.

### 14.2. Retry Guidance Is Not an Absolute Guarantee

`Retry-After` advises when to try again, not a guarantee that the service will definitely be healthy then. Callers still need deadlines, retry budgets, and further error handling.

## 15. Observing Backpressure

Measure both pressure on the receiving side and reactions on the sending side.

### 15.1. Receiving-Service Metrics

- Queue depth, queue bytes, and oldest item age.
- Ingress rate, completion rate, and net growth.
- In-flight requests and active concurrency.
- Admission accepted/rejected/deferred counts.
- Rates of 429, 503, or `RESOURCE_EXHAUSTED` by error code.
- Admission wait time and queue wait time.
- Thread pools, connection pools, memory, CPU, and throttling.
- Downstream retries and attempts per operation.
- Load shedding by priority and tenant group.

### 15.2. Caller-Side Metrics

- Count of backpressure signals received.
- Retry rate and retry budget consumed.
- Wait time from `Retry-After`/backoff.
- Current concurrency and adjustment rate.
- Final succeeded/failed request counts.
- Pending or unknown operation counts.

### 15.3. End-to-End Metrics

- Success SLI and end-to-end latency.
- p50/p95/p99 by operation.
- Queue-to-completion time.
- Error budget burn rate.
- Backlog drain time after load drops.
- Lost, duplicate, or expired data counts.

Rising rejection rates are not necessarily a failure if the system is protecting core functions and callers receive proper signals. Evaluate alongside SLIs, fairness, recovery time, and dropped work counts.

## 16. Designing Backpressure Test Scenarios

Each scenario needs a hypothesis, workload, capacity bounds, expected signals, caller behavior, and exit criteria.

| Scenario | Execution | What to verify |
|---|---|---|
| Short burst | Raise arrival rate past capacity briefly | Queue stays bounded; burst is absorbed or rejected cleanly |
| Sustained overload | Hold arrival rate above completion rate | Backlog does not grow unbounded; callers slow down or get signals |
| Slow dependency | Increase latency of database or provider | Caller-side concurrency and queues stay bounded |
| Stopped consumer | Pause workers while producers continue | Pause/reject, queue limits, and redelivery |
| Misbehaving caller ignoring signals | Configure client to retry immediately on 503/429 | Detect retry storm and verify budget protection |
| Multi-tenant | One tenant emits a large burst | Quotas/fairness protect other tenants |
| Work prioritization | Mix critical and best-effort workloads | Critical path protected, best effort clearly deferred |
| Delayed/lost telemetry | Delay metrics used for adaptive control | Controller has a safe fallback |
| Capacity recovery | Restore dependency and raise completion rate | Callers ramp gradually; queue drains within target |
| Synchronized retries | Many callers get signals and retry together | Jitter spreads retries, preventing a second spike |

### 16.1. Baseline

Record request rate, completion rate, latency, queues, in-flight counts, pool usage, and error rates at representative load. Establish safe capacity and headroom before creating overload.

### 16.2. Applying Controlled Pressure

Step up arrival rates or slow down a dependency. Confirm queues and concurrency hit expected thresholds, then observe admission control. Do not raise load infinitely; set stop thresholds on memory, disk, queue age, and SLIs.

### 16.3. Checking Caller Reactions

Callers must classify signals, obey `Retry-After` or backoff, retain idempotency keys, and lower concurrency per policy. Record offered load versus achieved load to see whether callers actually throttled back.

### 16.4. Recovery

Restore dependencies or add capacity in steps. Monitor queue drain, oldest age, retry rate, and SLIs. If all callers raise concurrency right after one request succeeds, load oscillation can occur; verify gradual ramp-up and hysteresis.

## 17. Pass Criteria

Criteria must be set upfront and match service SLOs:

- Queues and buffers are bounded by count or bytes.
- Admission control rejects or defers before resources exhaust.
- Callers receive consistent status/codes and retry guidance.
- Callers do not retry unrecoverable errors or exceed retry budgets.
- Retries of the same operation keep idempotency keys and cause no duplicate side effects.
- Concurrency and connection pools stay within safe limits.
- Critical flows meet SLIs while best-effort work sheds load.
- Backlogs do not grow infinitely and drain within deadlines.
- When capacity recovers, callers ramp up gradually without causing retry storms.
- No confirmed `accepted` work is lost.
- Metrics, logs, and traces suffice to explain admission decisions and caller reactions.

Zero error rates are not required in every overload test. A system can reject in a controlled way and still meet reliability objectives if critical functions are protected, callers understand signals, and work can be safely retried or reprocessed.

## 18. Complete Example: Checkout and Reporting Sharing One Dependency

Suppose checkout and reporting share the same database. When large reports run concurrently, database connection pool usage and I/O spike, slowing down checkout.

### 18.1. Design

- Checkout is assigned high priority.
- Reporting is best effort and deferrable.
- Separate concurrency limit for reporting queries.
- Bounded reporting queue with job IDs.
- Checkout API has admission control driven by pool wait and latency.
- Reporting callers understand 429/503 or `deferred` states per contract.

### 18.2. Applying Pressure

1. Run checkout workload at representative levels.
2. Increase reporting job counts and query complexity.
3. Monitor pool wait, database latency, checkout p95/p99, and reporting queue.
4. At threshold, cap reporting concurrency and reject/defer new jobs.
5. Verify checkout stays within SLO.
6. Restore database capacity and let the reporting queue drain gradually.

### 18.3. Illustrative Pass Criteria

- Checkout does not starve due to reporting.
- Reporting queue does not exceed limits.
- Reporting callers receive job IDs or clear rejection signals.
- Retries do not create duplicate jobs.
- Database pool wait and latency return to baseline.
- Accepted jobs eventually complete or have clear failure states.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Unbounded queues | Memory and latency climb until system crashes | Bound count, bytes, and work age |
| Rate limiting only at gateway | Pressure accumulates in internal services | Propagate backpressure across dependency chains |
| Returning 503 while callers retry immediately | Retry storm | `Retry-After`, backoff, jitter, and budgets |
| Using 429 for every overload | Callers misread quotas and react wrongly | Distinguish quotas from service capacity |
| Acking messages before commit | Work lost if consumers crash | Ack after commit or within proper transaction boundaries |
| Waiting in queues past deadlines | Wastes resources on uncompletable requests | Deadline-aware admission |
| Raising concurrency to clear backlog | Increases contention and lowers throughput | Measure capacity and ramp carefully |
| Load shedding without priority | Critical tasks can be dropped | Classify business value and test fairness |
| Retrying at multiple layers | Attempt count multiplies | Unified retry policy |
| Not measuring caller response | Only know server rejected | Track offered/achieved load and retries |
| Ramping full load immediately on recovery | System oscillates and overloads again | Hysteresis and gradual ramp-up |

## 20. Pre-Conclusion Checklist

- [ ] Producers, consumers, and backpressure boundaries identified.
- [ ] Queues/buffers have appropriate item, byte, and age limits.
- [ ] Admission control uses meaningful capacity signals.
- [ ] Concurrency and connections bounded per dependency.
- [ ] Per-caller/tenant quotas or fairness enforced where needed.
- [ ] Load shedding applies only to permitted work types.
- [ ] HTTP/gRPC/message signals have stable codes and meanings.
- [ ] `Retry-After` or backoff policies documented.
- [ ] Callers use jitter, retry budgets, deadlines, and idempotency.
- [ ] Never ack or report accepted before work is durably stored.
- [ ] Backpressure propagates across services, not just at the gateway.
- [ ] Circuit breakers, bulkheads, and backpressure coordinate properly.
- [ ] Metrics cover receiver, caller, and end-to-end outcomes.
- [ ] Tested bursts, sustained overload, slow dependencies, and misbehaving caller retries.
- [ ] After recovery, backlog drains and callers ramp up gradually.
- [ ] Critical work is not lost, not duplicated, and SLIs/SLOs are restored.

Backpressure helps systems match incoming workload to actual processing capacity. Finite queues, admission control, concurrency limits, and load shedding protect resources; return signals tell callers whether to wait, slow down, retry, or query status. The mechanism is complete only when callers obey signals, retries are bounded, and side effects are safe. Testing must observe both sides, measure backlogs and SLIs/SLOs under overload, and verify the system recovers without losing or duplicating work.
