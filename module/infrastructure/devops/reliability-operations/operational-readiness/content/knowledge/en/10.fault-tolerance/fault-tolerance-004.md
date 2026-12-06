# Applying Circuit Breakers When Dependencies Are Unresponsive

A service may run normally until a dependency begins responding slowly or returning errors. If every incoming request keeps calling that dependency, threads and connections are held open longer, queued requests pile up, retries add load, and failures can spread to otherwise healthy components. When multiple services rely on the same degrading system, a localized fault can escalate into a broad outage.

A **circuit breaker** is a mechanism that protects a service from continuously calling a failing or overly slow dependency. Once failure conditions cross a threshold, the breaker trips to an open state and fails new calls fast for a cooldown period. After that wait duration, it allows a small number of trial calls to check whether the dependency has recovered. If the probes succeed, the breaker closes; if they fail, it opens again.

In Operational Readiness, circuit breakers are part of fault-tolerant design whenever a service depends on databases, external APIs, message brokers, or shared platforms. Teams must explicitly define which errors trip the breaker, how the service behaves while open, how recovery is probed, and how operators observe degradation.

## 1. Why Circuit Breakers Are Needed

Timeouts bound how long a single call may wait, yet if requests keep arriving for a broken dependency, the system still wastes resources on calls certain to fail. Retries help overcome brief glitches, but unbounded or synchronized retries overload the dependency even further.

A circuit breaker adds a layer of protection:

- Stops sending new requests to a dependency when error rates or latency exceed thresholds.
- Fails fast to free caller threads, connections, and resources.
- Cuts useless traffic hitting a struggling dependency.
- Gives the dependency breathing room to recover.
- Enables controlled recovery testing instead of sending all traffic back at once.
- Pairs with fallbacks or graceful degradation to preserve safe partial functionality.

A circuit breaker does not fix the dependency itself and does not guarantee the entire service stays fully operational. It controls how the caller reacts when a dependency is unresponsive. Without a fallback, requests rejected by the breaker may still fail for users; the benefit is that failures remain contained rather than exhausting system-wide resources.

## 2. The Three States of a Circuit Breaker

A circuit breaker typically has three states:

| State | Behavior | State Transition Condition |
|---|---|---|
| **Closed** | Allows calls through to the dependency and records outcomes | Transitions to Open when error or slow-call rate exceeds threshold in the measurement window |
| **Open** | Fails new calls fast without calling the dependency | Transitions to Half-Open after the wait duration expires |
| **Half-Open** | Allows a small number of trial calls to evaluate recovery | Transitions to Closed if trials succeed; returns to Open if they fail |

State transition flow:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure rate or slow-call rate exceeds threshold
    Open --> HalfOpen: Wait duration expires
    HalfOpen --> Closed: Trial calls succeed
    HalfOpen --> Open: Trial call fails or is slow
~~~

### Closed

In the Closed state, the breaker acts as a monitor. Calls are forwarded to the dependency, and outcomes feed into calculating failure rates, slow-call rates, or other configured metrics.

Avoid tripping the breaker on a single failed request during low traffic or for errors that do not reflect dependency health. Typically, a minimum call volume and an appropriate rolling window are required before evaluating thresholds.

### Open

In the Open state, new calls are blocked immediately at the caller and typically receive a specific error (such as circuit-open) or a defined fallback. Response latency here is very low because the caller does not wait on dependency timeouts.

In this state, decide:

- Whether to return a clear error to the client or provide a fallback.
- Whether to enqueue the work for later processing.
- Whether cached or most-recent data may be used.
- Whether the request can be retried later or requires user action.
- Whether to notify users or hide degraded features in the UI.

### Half-Open

Once the wait duration elapses, the breaker permits a limited number of trial calls. Probe volume must be tightly capped so a flood of requests does not slam a dependency the moment it begins recovering.

If probes succeed and meet latency criteria, the breaker closes. If failures or slowness persist, the breaker reopens and starts another cooldown cycle.

Half-Open must not turn into an accidental load test. Limit probe count, concurrency, and which request types are eligible to probe.

## 3. Choosing Breaker Trip Conditions

Breakers should rely on signals showing the dependency is no longer performing acceptably. Common triggers:

- **Failure rate:** proportion of failed calls in the measurement window exceeds threshold.
- **Slow-call rate:** proportion of calls exceeding a slow-duration threshold.
- **Minimum number of calls:** minimum sample size to prevent tripping on tiny sample noise.
- **Rolling window:** sliding window by call count or elapsed time.
- **Consecutive failures:** streak of consecutive errors, useful for certain low-traffic workloads.
- **Dependency-specific signals:** connection failures, timeouts, throttling, or dependency quota exhaustion.

Illustrative example: over a 20-second window, evaluate only when at least 20 calls occur; open the breaker if more than 50% fail or more than 60% take longer than 800 ms. These numbers are not universal defaults. Teams must tune them to target latency, traffic volume, timeouts, and dependency characteristics.

### Classifying Errors Accurately

Not every exception means the dependency is unhealthy. Input validation errors, business errors like "order not found," or user authorization errors must not trip a breaker.

Classify outcomes carefully:

| Outcome Type | Count as Breaker Failure? | Rationale |
|---|---|---|
| Connection timeout, connection refused | Usually yes | Dependency or network path is unresponsive |
| HTTP 5xx from dependency | Usually yes | Likely indicates dependency-side failure |
| HTTP 429 / throttling | Depends on contract | May stem from quota or load limits; throttle appropriately |
| HTTP 4xx due to bad input | Usually no | Caller sent invalid input; does not prove dependency degradation |
| Expected business errors | Usually no | Valid outcome per business contract |
| Caller-cancelled request | Depends on cause | Distinguish deliberate cancellation from system timeout |
| Circuit-open exception | Do not count as new dependency failure | Represents the breaker's block decision, not a dependency call |

Counting caller-caused errors trips the breaker even when the dependency is healthy. Excluding too many errors prevents the breaker from reacting when the dependency degrades. Classification rules must align with the API contract and be tested.

## 4. Configuring Windows, Thresholds, and Cooldowns

A circuit breaker configuration typically defines:

| Parameter | Meaning | Tuning Question |
|---|---|---|
| Failure rate threshold | Error percentage that trips the breaker | What error level proves the dependency is unreliable? |
| Slow-call duration threshold | Duration above which a call counts as slow | What latency threatens the request's budget? |
| Slow-call rate threshold | Slow-call percentage that trips the breaker | How much slowness, for how long, warrants tripping? |
| Minimum number of calls | Minimum sample requirement | Is traffic high enough to evaluate cleanly in the window? |
| Sliding window size | Sample count or time span | Do you need fast reaction or stability against noise? |
| Wait duration in open state | How long to remain Open | How long does the dependency typically need to recover? |
| Permitted calls in half-open | Number of trial probes | How many probes test recovery without adding load? |
| Automatic transition | Whether Open moves to Half-Open automatically | Is explicit control or separate probing needed? |

Count-based windows suit workloads with relatively steady request rates. Time-based windows help when you need guaranteed reaction within a fixed interval. At low traffic, count-based windows can take very long to fill; under bursty traffic, overly short windows can trip on brief noise.

An Open duration that is too short makes the breaker probe repeatedly before the dependency heals. One that is too long keeps functionality blocked after the dependency recovers. Adjustable cooldowns or backoff strategies can help, provided probes never add pressure.

## 5. Coordinating Circuit Breakers with Timeouts

Timeouts bound how long a call waits. Circuit breakers decide whether to keep sending calls to the dependency at all. The two work together.

If timeouts are too long, the breaker only learns of failures after many requests have tied up threads and connections. If timeouts are too short, valid calls get marked as failures and trip the breaker prematurely.

Design principles:

- Set per-dependency timeouts based on latency distributions and the end-to-end budget.
- Ensure a dependency's timeout never exceeds the caller's remaining time.
- Use deadline propagation across multi-layer call chains.
- Distinguish connect timeouts, read timeouts, and overall request deadlines where supported.
- Track timeouts per dependency and operation type.
- Verify cancellation frees resources on both client and server.

For example, if the API gateway allows at most 2 seconds per request, a service must not give a payment call 3 seconds before returning. The time budget must be partitioned across auth, business logic, dependencies, and serialization.

## 6. Coordinating Retries with Circuit Breakers

Retries help survive transient issues like brief connection drops or recoverable throttling, yet they also increase load on struggling dependencies.

Principles:

- Cap retry counts.
- Use exponential backoff and jitter to avoid synchronized retries.
- Retry only recoverable errors.
- Retry only idempotent operations or requests with an idempotency key.
- Account for total retry duration within the request deadline.
- Avoid retrying at multiple layers simultaneously without calculating total attempts.
- Let the circuit breaker halt calls once the dependency shows sustained failure.

A common ordering applies a timeout per attempt, bounded retries for transient errors, and a circuit breaker tracking overall outcomes. However, placing the breaker inside vs. outside the retry loop depends on intent: the breaker may evaluate individual attempts or the entire logical call. Understand your library's semantics so one logical call does not record multiple failure samples unexpectedly.

Never retry a request simply because the breaker is Open. That wastes caller capacity and does nothing to help the dependency recover. Return a retry-later error, enqueue work if safe, or invoke a designed fallback.

## 7. Fallbacks and Graceful Degradation

When a breaker opens, the service needs predefined behavior. Fallbacks can preserve user experience in some flows, though not every action can be safely substituted.

Fallback patterns:

- **Cached response:** return recent data if its age still meets freshness rules.
- **Default value:** use a safe default for non-critical features.
- **Queue for later:** accept the work and process asynchronously if business rules allow, reporting status clearly.
- **Feature degradation:** disable recommendations, analytics, or enrichment to protect the core path.
- **Alternative provider:** switch to a backup dependency if data sync and failover have been tested.
- **Explicit failure:** return a clear, actionable error when the operation cannot be completed safely.

For instance, a product page can display basic details when the recommendation engine fails. By contrast, a payment transaction must never pretend to succeed just because the payment provider is unreachable. For writes, verify whether side effects occurred before retrying or switching paths.

A fallback specification should state:

- Activation conditions.
- Data sources used and freshness bounds.
- Business impact and user messaging.
- Risk of duplicate or lost data.
- How reconciliation or catch-up runs when the dependency recovers.
- Maximum allowed duration in degraded mode.

## 8. Distinguishing Circuit Breakers from Bulkheads and Rate Limiters

These fault-tolerance patterns are often combined but solve distinct problems:

| Mechanism | Goal | Example |
|---|---|---|
| Circuit breaker | Stop calling a failing or slow dependency | Temporarily block Payment API when failure rate exceeds threshold |
| Timeout | Bound wait duration | Avoid waiting indefinitely on a database |
| Retry with backoff | Controlled retry of transient errors | Retry once after an increasing delay |
| Bulkhead | Isolate resources across request classes or dependencies | Dedicated pools for payments vs. reporting |
| Rate limiter | Cap request rate | Avoid exceeding provider quotas |
| Load shedding | Drop non-essential work under overload | Reject low-priority requests |
| Health check | Report process state or readiness to take traffic | Fail readiness when a critical dependency is unavailable |

A circuit breaker does not replace a bulkhead. If multiple dependencies share one thread pool, calls to one slow dependency can exhaust the pool before the breaker trips. Bulkheads bound how much resource a flow can consume; circuit breakers stop continued calls to an unhealthy dependency.

Rate limiters control load proactively, whereas breakers react to observed failures or slow calls. Using both protects dependencies more effectively.

## 9. Breaker Scope and Avoiding Inconsistent State

Breakers are typically scoped around a single dependency or group of similar operations. Avoid one global breaker for unrelated dependencies, as one system's outage would block healthy systems unnecessarily.

Key design choices:

- Should each dependency have its own breaker, or be split further by endpoint/operation?
- Is breaker state maintained per process, instance, tenant, or cluster-wide?
- Does each instance track state independently, or is there a central controller?
- Should breakers be separated by region or credential?
- How is breaker state initialized on deployment or restart?
- Could instances transition to Half-Open simultaneously and create a probe spike?

Per-instance breakers are simple and avoid adding a central control plane, though instances can hold divergent states—some still calling a dependency while others are Open. Centralized breakers coordinate better, at the cost of a new dependency and failure point.

For most applications, local per-dependency breakers are the simplest choice. If global coordination is needed, account for sync latency, controller availability, and fallback behavior if the control plane becomes unreachable.

## 10. Observability for Circuit Breakers

Operators need visibility into each breaker's current state, why it transitioned, and how users are affected.

Useful metrics:

- State transition counts (Closed, Open, Half-Open).
- Current breaker state by dependency and instance.
- Calls rejected due to an Open breaker.
- Failure rate and slow-call rate within the rolling window.
- Successful vs. failed Half-Open trial calls.
- Time spent in the Open state.
- Fallback invocation rate and fallback failure rate.
- Dependency latency, timeouts, and error rates.
- Retried requests and total attempts.

State-transition logs should include dependency name, breaker name, old/new states, reason, sample count, failure rate, timestamp, and correlation ID where appropriate. Never log sensitive payloads or credentials.

Dashboards should answer:

- Which dependencies are currently tripped?
- How many services or instances are impacted?
- Did the breaker trip on connection errors, HTTP 5xx, or slow calls?
- Is the fallback active and operating safely?
- Has the dependency stabilized enough for the breaker to close?

Alerts should distinguish brief breaker openings from prolonged openings or rapid flapping. A short Open state may mean protection worked as designed; a prolonged Open state on a critical dependency is an incident needing escalation.

## 11. Testing Circuit Breakers

Do not only test that a breaker changes state when a mock returns errors. Verify real caller behavior, resource release, fallbacks, and recovery transitions.

Scenarios to test:

1. Healthy dependency: breaker stays Closed and requests succeed.
2. Single isolated error: breaker does not trip prematurely below minimum call count.
3. Error rate exceeds threshold: breaker transitions to Open as configured.
4. Slow dependency responses: slow-call policy trips as expected.
5. While Open: new calls fail fast without hitting the dependency.
6. After wait duration: breaker enters Half-Open and allows only configured probe volume.
7. Probes succeed: breaker closes and traffic returns to normal.
8. Probes fail: breaker reopens without causing a retry storm.
9. Caller-side errors (validation, authorization) do not trip the breaker.
10. Fallback returns safe output or a clear error as designed.
11. Multi-instance recovery: instances do not create a sudden traffic spike on recovery.
12. Restarts or deployments: breaker state and metrics do not exhibit unexpected behavior.

Test in environments where dependency failures can be safely controlled. For production testing, bound the blast radius, assign a coordinator, and establish abort and recovery plans. Never deliberately break a shared dependency without assessing blast radius.

## 12. Example: Slow Payment API Tripping a Breaker

The Order API calls the Payment API to process payments. Normally, Payment API responds in 250 ms. During a provider incident, p95 climbs to 3 seconds and some requests time out. If the Order API keeps holding threads and retrying repeatedly, its connection pool can saturate, slowing down order-lookup endpoints as well.

The team configures per-call timeouts, at most one retry with backoff, and a circuit breaker tracking failure rate and slow-call rate. Once thresholds are breached, the breaker opens and Order API stops sending new requests to Payment API during the cooldown window.

Business behavior while the breaker is Open is clearly defined:

- If a transaction has not been sent to the provider, return a temporary status allowing a later retry.
- If it is unknown whether the provider processed the transaction, query status using the idempotency key before resending.
- Never mark a payment successful without confirmation.
- Optionally hold orders in an awaiting-payment state if business rules permit.
- Support contacts and on-call engineers know how to inspect pending transactions.

After the Open interval, a small number of probes test the Payment API. If probes succeed and latency returns within bounds, the breaker closes. The team continues monitoring completion rates and reconciles any remaining pending transactions.

## 13. Illustrative Configuration Example

The example below illustrates configuration structure without binding to a specific library:

~~~yaml
circuit_breakers:
  payment-api:
    failure_rate_threshold: 50
    slow_call_rate_threshold: 60
    slow_call_duration: 800ms
    minimum_number_of_calls: 20
    sliding_window:
      type: time
      duration: 20s
    wait_duration_in_open_state: 15s
    permitted_calls_in_half_open: 3
    automatic_transition: true
    record_failure:
      - connection_timeout
      - connection_refused
      - dependency_5xx
    ignore_failure:
      - validation_error
      - business_rejection
~~~

Values are for structural illustration only. Before adopting, confirm your library supports exact parameter semantics, time units, failure-rate calculations, and exception filtering. Never copy example thresholds to production without testing against real workloads.

## 14. Common Design Mistakes

- **Tripping on a single error:** tiny sample sizes trigger false positives, especially at low traffic.
- **Not classifying exceptions:** validation or business errors trip the breaker even when the dependency is healthy.
- **Omitting timeouts:** callers wait long periods before the breaker even sees a failure outcome.
- **Unbounded retries:** retries overload the dependency further and delay responses.
- **Retrying while the breaker is Open:** wastes caller resources without aiding dependency recovery.
- **Too many Half-Open probes:** hits a newly recovering dependency with a burst.
- **No clear fallback:** an open breaker leaves users with cryptic errors or inconsistent data.
- **Unsafe fallbacks:** serving stale data or faking success for critical transactions.
- **Sharing one breaker across multiple dependencies:** one dependency failure blocks unrelated healthy ones.
- **Not monitoring breaker state:** teams cannot tell why calls are rejected or how long the breaker stayed open.
- **Not testing recovery:** validating Open state while ignoring Half-Open and Closed transitions.
- **Ignoring per-instance scope:** multiple instances probe simultaneously and create a traffic spike.

## 15. Bringing Circuit Breakers into Operational Readiness Review

ORR must confirm circuit breakers are placed on the right dependencies, properly configured, degrade safely, and are observable in production.

| Review Domain | Question to Answer | Suitable Evidence |
|---|---|---|
| Dependency scope | Which dependencies need breakers and why? | Dependency map, criticality, and failure analysis |
| Trigger policy | Are failure/slow-call thresholds and windows justified? | Config, workload tests, and tuning results |
| Error classification | Which errors count and which are ignored? | Exception mapping, test cases, and API contract |
| Timeout/retry | Do timeouts and retries fit within the overall deadline? | Timeout budget, retry policy, and test results |
| Open behavior | How are calls blocked and handled while Open? | Integration tests, user-flow tests, and runbook |
| Half-Open | Are probes bounded without causing bursts? | State transition tests and concurrency limits |
| Observability | Do metrics, logs, and alerts expose breaker state? | Dashboards, alert rules, and notification tests |
| Recovery | How does the breaker close once the dependency heals? | Recovery tests, probe results, and SLI evidence |
| Ownership | Who receives alerts and coordinates with the dependency owner? | Service profile, on-call roster, and escalation |
| Business impact | How are users informed and pending transactions handled? | Degradation policy, support guide, and reconciliation procedure |

If a critical dependency lacks timeouts, a breaker, or a blast-radius containment plan, ORR must record the risk and owner. For transactions with side effects, evidence of idempotency or status verification before retries is mandatory.

## 16. Circuit Breaker Implementation Checklist

1. Identified dependencies prone to failure, slowness, or strict quotas.
2. Mapped failure modes and impact on user journeys.
3. Placed breakers per dependency/operation with shared characteristics.
4. Set timeouts aligned with the end-to-end time budget.
5. Documented rationale for failure rate, slow-call rate, minimum calls, and window size.
6. Classified exceptions to prevent caller-side errors from tripping the breaker.
7. Configured Open state to fail fast without sending traffic to the dependency.
8. Bounded Half-Open probes to control recovery load.
9. Configured bounded retries, backoff, jitter, and idempotency appropriately.
10. Defined fallbacks or explicit failures per business requirements.
11. Evaluated bulkheads, rate limiters, or load shedding for additional resource isolation.
12. Verified metrics, logs, dashboards, and alerts for breaker state.
13. Tested Closed, Open, Half-Open, recovery, and caller-side error scenarios.
14. Documented runbook steps for inspecting dependencies, breaker state, and pending transactions.
15. Confirmed owners, on-call rotation, and dependency escalation in the service profile.

Circuit breakers stop services from wasting resources on failing calls, give dependencies room to recover, and contain error propagation. Combined with timeouts, controlled retries, isolation, fallbacks, and proper observability, they provide strong evidence that a service is prepared to handle unresponsive dependencies in production.
