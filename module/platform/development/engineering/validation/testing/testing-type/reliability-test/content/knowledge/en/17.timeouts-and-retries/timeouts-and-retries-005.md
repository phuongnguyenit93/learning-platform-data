# Backoff, Jitter, and Attempt Limits

## Objective

Retries help an operation overcome transient failures such as brief timeouts, connection resets, or throttling. However, when many clients retry immediately or without limits at the same time, they can further overload a degraded dependency. A small burst of errors can therefore escalate into a retry storm, queue backlog, connection pool exhaustion, and cascading outage.

Backoff defines an increasing wait interval between attempts. Jitter adds randomness to the wait interval so multiple clients do not resend simultaneously at the same instant. Attempt limits and deadlines bound the total retry work a logical operation is allowed to consume. These three mechanisms must be designed together with timeouts, idempotency, rate limits, and circuit breakers.

This lesson belongs to the **Timeouts and Retries** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers how to classify retryable errors, select exponential backoff and full/equal/decorrelated jitter, set attempt limits and retry budgets, respect Retry-After, control multi-layer retries, protect side effects with idempotency, and test behavior when a dependency is slow or unavailable. The goal is for retries to improve resilience against transient failures without amplifying load or corrupting data.

## 1. What Problems Do Retries Solve?

A request can fail due to transient causes:
- Network packet loss.
- Connection reset.
- An instance just restarted.
- Dependency returning HTTP 503 during a leader transition.
- Database rejecting a transaction due to a deadlock or serialization conflict.
- API returning 429 due to rate limits.
- A node being replaced during failover.

If the failure is short-lived, retrying can succeed. However, retries are only useful when the operation can be safely repeated and enough time remains to complete.

### Retries Cannot Fix Permanent Errors

Cases that generally should not be retried:
- Invalid input.
- Rejected authentication/authorization.
- Resource does not exist per contract.
- Business rule rejects the operation.
- Incompatible schema or version.
- Request exceeds a fixed quota without a wait signal.
- Operation failed permanently with no change in conditions.

Retrying a permanent error only increases load and prolongs error responses. Classify errors before applying a retry policy.

### Retries Must Serve a Logical Operation

One logical operation can generate multiple network attempts. For example, a caller sends an order creation request, receives a timeout, and sends it again. The system must know this is still the same business intent, not two independent orders.

Distinguish between:
- Logical operation: the work the user intends to complete.
- Attempt: a single request transmission.
- Retry: a subsequent attempt for the same logical operation.
- Side effect: a durable change or external effect produced.

Retry metrics must count attempts separately while tracking logical completion and duplicate effects.

## 2. Classifying Errors Before Retrying

A practical retry policy starts with an outcome classification table. Decisions should not rely solely on an exception being named TimeoutException or a response being 5xx.

| Error/Outcome | Retryable? | Conditions |
|---|---|---|
| Connection refused while opening connection | Usually yes | Dependency may be temporarily unready |
| Connection reset | Conditional | Must determine side-effect outcome if request was already sent |
| HTTP 429 | Yes | Respect Retry-After or quota reset |
| HTTP 502/503/504 | Conditional | Limit attempts and deadline; operation must be safe |
| Temporary DNS resolution failure | Conditional | Must have deadline and retry limit |
| Validation 400/422 | No | Fix input before resending |
| Authentication 401/403 | Usually no | Retry only after credentials are refreshed per policy |
| Business conflict | Conditional | Re-read state and recompute operation if contract permits |
| Deadlock/serialization abort | Yes | Database confirms transaction rolled back; retry full transaction |
| Commit timeout/lost response | Outcome unknown | Look up status before retrying side effect |
| Fixed rate limit/quota exhausted | Not immediately | Retry only after quota replenishment and while deadline remains |
| Circuit breaker open | Do not call immediately | Wait for probe/half-open per breaker policy |

### Three Outcome Categories

- **Retryable failure:** evidence exists that the operation has not created a side effect or the error can be retried safely.
- **Permanent failure:** resending under unchanged conditions will not help.
- **Unknown outcome:** the operation may have succeeded, but the caller did not receive the result.

Unknown outcomes require status lookup, idempotency, or reconciliation. Do not turn unknown into retryable simply because the caller timed out.

## 3. What Is Backoff?

Backoff is the wait interval before sending the next attempt. Its purpose is to reduce request rate when a dependency shows signs of failure and give the system time to recover.

If retries happen immediately:
- Clients send extra load to a failing dependency.
- Many clients may retry at the exact same instant.
- Queues and connection pools stay occupied longer.
- The dependency has little chance to recover.
- A single request can generate many attempts within a short span.

Backoff reduces retry frequency over time. It must be combined with attempt limits and deadlines because unboundedly increasing wait times can still keep an operation alive too long.

## 4. Exponential Backoff

Exponential backoff increases wait time exponentially or by a multiplicative factor after each failure.

A simple form:

\[
delay_n = \min(cap,\ base \times 2^{n-1})
\]

Where:
- base is the initial wait time.
- n is the retry sequence number.
- cap is the maximum wait time.
- delay_n is the wait interval before the next nth attempt per policy convention.

Example with base 200 ms and cap 5 s:

| Retry number | Pre-jitter Delay |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6 | 5,000 ms |
| 7 | 5,000 ms |

Exponential backoff rapidly reduces retry rate during prolonged failures. However, if all clients share the same base and formula, they can still retry in lockstep. Jitter solves this synchronization problem.

### Choosing Base and Cap

Consider:
- Normal latency and tail latency of the dependency.
- Time the dependency typically needs to recover.
- Deadline of the logical operation.
- Load capacity the dependency can absorb.
- Number of clients/workers that may retry simultaneously.
- Server-advertised Retry-After or rate limits.
- Maximum duration users can wait.

Too low a cap may sustain dense load. Too high a cap can push the operation past its deadline. Measure using fault injection and production telemetry.

## 5. Jitter Solves Synchronized Retries

Jitter adds randomness to delays. If thousands of clients fail at the same instant and all use a 1-second delay, they can resend nearly simultaneously 1 second later. Jitter spreads attempts across a time interval.

### Full Jitter

Pick uniformly at random between 0 and the computed exponential delay:

\[
delay = random(0,\ exponentialDelay)
\]

Advantages:
- Strong request dispersion.
- Reduces simultaneous retry spikes.
- Simple to implement and often suitable for many independent clients.

Limitations:
- Some attempts may wait very briefly.
- Actual average delay is lower than the maximum exponential delay.
- Requires attempt limits/deadlines to avoid trying too many times.

### Equal Jitter

Split the exponential delay into a fixed part and a random part:

\[
delay = \frac{exponentialDelay}{2}
+ random(0,\frac{exponentialDelay}{2})
\]

Advantages:
- No zero delays.
- Preserves a minimum wait floor.
- Still disperses clients.

Limitations:
- Dispersion is typically lower than full jitter.
- May wait longer on some attempts compared to full jitter.

### Decorrelated Jitter

The new delay is computed from the previous delay and a random range, then bounded by the cap. A common form:

\[
delay_n = \min(cap,\ random(base,\ previousDelay \times 3))
\]

Advantages:
- Delays vary across attempts.
- Avoids multiple clients sticking to the same fixed delay schedule.
- Can be useful for prolonged retries.

Limitations:
- Requires storing the previous delay.
- Distribution behavior is harder to predict.
- Cap, base, and deadline must be checked carefully.

### Quick Comparison

| Strategy | How Delay Is Chosen | Characteristics |
|---|---|---|
| No jitter | Fixed exponential | Easy retry synchronization |
| Full jitter | Uniform from 0 to exponential delay | Strong dispersion |
| Equal jitter | Half fixed, half random | Has a minimum wait |
| Decorrelated jitter | Based on previous delay and random range | Delay varies across attempts |

No single strategy is always best. Choose based on workload, client count, deadlines, and dependency capacity; then verify via retry arrival distributions.

## 6. Backoff and Jitter Calculation Example

Suppose:
- Base delay: 500 ms.
- Exponential cap: 8 s.
- Full jitter.
- Maximum retries: 5, excluding the initial attempt.
- Overall deadline: 20 s.

The pre-jitter exponential levels are 0.5, 1, 2, 4, and 8 seconds. Full jitter picks a delay between 0 and each level. Total actual wait time is the sum of chosen delays plus the processing time of each attempt.

You cannot simply sum the maximum delays and conclude the deadline is always enough. Each attempt also consumes:
- Connection establishment.
- Request transmission.
- Server processing.
- Response wait.
- Cancellation/cleanup.
- Scheduler and queue wait.

A policy must check the remaining deadline before starting a new attempt. If the next delay plus the minimum attempt budget could exceed the deadline, do not start that attempt.

### Pseudocode

~~~text
attempt = 0
delay_cap = base_delay

while operation_deadline_not_reached:
    result = execute_with_remaining_timeout()

    if result.success:
        return result

    if result.is_permanent:
        return failure

    if result.outcome_unknown:
        return lookup_or_reconcile_same_operation()

    if attempt >= max_retries:
        return retry_exhausted

    wait = random(0, delay_cap)

    if wait + minimum_attempt_budget > remaining_deadline:
        return deadline_exceeded

    sleep(wait)
    attempt = attempt + 1
    delay_cap = min(max_delay, delay_cap * 2)
~~~

This is illustrative logic. Production code must handle cancellation, monotonic clocks, server hints, retry budgets, exception classification, and telemetry.

## 7. Attempt Limits

Attempt limits prevent a logical operation from generating infinite load when a dependency fails to recover.

Distinguish between:
- Maximum attempts: total number of sends, which may include the initial attempt.
- Maximum retries: number of resends after the initial attempt.
- Retry budget: total amount of retries permitted within a time window or relative to baseline traffic.
- Deadline: maximum duration of a logical operation.
- Per-attempt timeout: maximum duration a single attempt is allowed to wait.

For example, a policy with 4 maximum attempts means an operation is sent at most 4 times, comprising the initial attempt and 3 retries. Configuration field names must state counting semantics clearly to avoid confusing attempts with retries.

### Attempt Limits Do Not Replace Deadlines

If each attempt has a 10-second timeout and there are 5 attempts, total time can exceed 50 seconds plus backoff. If the caller only waits 15 seconds, the final retries may no longer be valuable.

Conversely, a long deadline without an attempt limit can generate very many requests when delays are small or errors return quickly. Use both.

## 8. Deadline Propagation and Timeout Budgets

A request may pass through multiple services. If each layer sets its own timeout and retries, total duration can exceed the caller's deadline.

Example:
- API gateway has a 5-second deadline.
- Service A times out the dependency after 4 seconds.
- Service A retries 3 times.
- Service B also retries 2 times.
- A request can keep running after the caller has given up.

### Principles

- Propagate the deadline or remaining budget down to dependencies.
- Each attempt uses a timeout not exceeding remaining time.
- Do not start a retry if insufficient useful time remains.
- On caller cancellation, stop cancellable work.
- Check whether requests in queues/workers have expired before processing.
- Do not allow background retries to outlive the business deadline without a contract.

Use a monotonic clock to measure remaining duration within a process. UTC timestamps are useful for logs and correlation, but should not be relied upon alone for internal duration measurements if clocks can be adjusted.

## 9. Retry Budgets and Aggregate Load Limits

Attempt limits constrain individual operations. A retry budget constrains total retry volume from a client, service, or dependency within a time window.

Examples:
- Allow retries up to 10% of original requests in a window.
- Cap at 100 retries/second to a dependency.
- Give each tenant a separate retry quota.
- Reserve part of capacity for new requests instead of letting retries consume everything.

Retry budgets prevent scenarios where all operations exhaust their attempt limits simultaneously.

### Example

If a service receives 1,000 logical requests/second and the budget is 10%, the service may generate at most 100 extra retries/second under the defined budget calculation. When the budget is exhausted:
- New requests can proceed per policy.
- Retries may be rejected or deferred.
- The dependency is not fed load beyond the limit.
- Budget exhaustion metrics must be recorded.

Define budgets per attempt, operation, tenant, and dependency. Do not give each instance an independent budget such that aggregate budgets exceed downstream capacity during scale-out.

## 10. Choosing the Retry-Owning Layer

Retrying at multiple layers can multiply attempts exponentially. Example:
- Client tries 3 times.
- API service tries 3 times.
- Database SDK tries 3 times.

One logical operation can generate up to 27 attempts to the final dependency if each layer retries independently without sharing deadlines/budgets.

### Design Principles

- Pick one primary retry-owning layer per dependency call.
- Other layers retry only with clear justification and without multiplying load past budget.
- Propagate operation ID, deadline, and retry context.
- Record attempt counts across services.
- Avoid retrying an error already exhausted by a lower layer.
- Distinguish transport retries from business workflow retries.

Transport retries can handle connection resets; business workflow retries must understand commit state and idempotency.

## 11. Idempotency and Safe Retries

Retries are only safe if the operation is idempotent or has a mechanism to detect duplicate logical operations.

### Idempotent Operations

Executing the same operation multiple times yields the same final state as executing it once, per defined semantics.

Examples:
- Setting a feature flag state to enabled can be idempotent.
- Increasing a balance by 100 is not idempotent if each increment is applied.
- Creating a new payment is typically not idempotent without an idempotency key.
- PUTting a resource to the same representation can be idempotent under HTTP semantics, though secondary side effects still need checking.

### Idempotency Keys

- Generate a stable key for the logical operation.
- Preserve the same key across all retries.
- Store a request fingerprint to detect key reuse with a different payload.
- Durably persist the result and business reference.
- Use a unique constraint or atomic claim.
- Set retention matching the retry/replay horizon.
- Look up status before repeating an unknown-outcome side effect.

If a new key is generated on every attempt, the server cannot recognize it as the same operation. Each retry becomes a new operation.

## 12. Post-Side-Effect Timeouts and Unknown Outcomes

A request can time out after the server has executed the side effect. For instance, a payment provider charged the card, but the response was lost. Retrying with a new request can create a second charge.

Safe behavior:
1. Send the request with a stable idempotency key.
2. If a timeout occurs after the request may have reached the provider, mark the outcome unknown.
3. Look up status via the key or provider reference.
4. If already succeeded, persist and return the result.
5. If the provider confirms it was not executed, retry per policy.
6. If still undetermined, keep pending/unresolved and reconcile.
7. Do not generate a new key for the same logical intent.

An unknown outcome is not an ordinary retryable error. It requires status lookup and a reconciliation process.

## 13. Respecting Retry-After and Rate Limiting

A dependency can return 429 or 503 with a Retry-After header indicating when the client should try again.

The retry policy should:
- Parse both delay-seconds and HTTP-date formats if supported by the server.
- Not retry earlier than the server-requested time.
- Apply appropriate jitter after that time if the contract permits.
- Maintain the operation's overall deadline.
- Not blindly exceed internal maximum delays.
- If Retry-After exceeds the deadline, return an appropriate status instead of holding the request uselessly.

If the server returns quota reset or rate-limit metadata, use it to throttle traffic. Do not let clients retry simultaneously right at the reset instant; client-side jitter or token buckets may be needed.

## 14. Retries and Circuit Breakers

Retries and circuit breakers solve two different problems:
- Retries handle transient failures by trying again.
- Circuit breakers stop requests from reaching a dependency during prolonged failures.

If a breaker is open, retry loops should not keep calling the dependency. Return a fallback or fail fast per contract. When the breaker is half-open, only a limited number of probes are permitted.

### Policy Coordination

- Do not retry errors caused by an open breaker.
- Perform bounded retries before the breaker evaluates outcomes at the appropriate layer.
- Do not let all clients probe simultaneously.
- Use jitter for retry and probe schedules where appropriate.
- Monitor breaker state, retry counts, and dependency health together.
- Do not close the breaker on a single successful response if the dependency is not yet stable.

## 15. Queue Retries, Redelivery, and Dead-Lettering

In asynchronous systems, a broker can redeliver a message when a consumer fails to ACK. This is also a form of retry, though its lifecycle and attempt counters may differ from HTTP retries.

Distinguish between:
- Producer publish retries.
- Broker redelivery.
- Consumer processing retries.
- Application retries of dependency calls.
- Dead-letter/replay.

### Message Policies

- Messages have stable IDs.
- Consumers process idempotently.
- Retry delays and maximum delivery counts are configured.
- Poison messages do not loop infinitely.
- Dead-letter queues have owners and retention.
- ACK only after business effects are durable per contract.
- Replays are audited and create no duplicate effects.
- Queue age and delivery attempts are observed.

If a consumer commits a business effect but crashes before ACK, the broker may redeliver. Inboxes/deduplication must protect logical events.

## 16. Cancellation and Retries After the Caller Gives Up

A caller may cancel a request or exceed its deadline while a retry is sleeping. If the retry loop does not observe cancellation, it continues consuming resources.

Requirements:
- Pass cancellation tokens into sleep and network calls.
- Do not start new attempts after cancellation.
- Cancel safely cancellable operations.
- For already-sent side effects, look up outcomes instead of assuming cancellation.
- Record cancellation reason and last attempt.
- Do not let background tasks retry indefinitely after the request expires.
- If work moves to an async queue, return an accepted/pending status per contract.

Cancellation does not guarantee the server or external provider stopped processing. Fencing, idempotency, and reconciliation remain necessary.

## 17. Retry Storms and Cascading Failures

A retry storm occurs when many clients simultaneously generate extra attempts while a dependency is degraded. Retry load can exceed original load.

Typical failure sequence:
1. Dependency latency rises.
2. Requests time out.
3. Clients retry immediately.
4. The dependency receives extra requests while already overloaded.
5. Queues and connection pools grow.
6. Latency rises further.
7. More requests time out.
8. Retry amplification prevents the dependency from recovering.

### Symptoms

- Rising retry/initial request ratio.
- Rising attempt throughput alongside falling goodput.
- Simultaneous spikes in 429/5xx/timeouts.
- Connection pool and thread pool saturation.
- Rising queue oldest age.
- Circuit breakers tripping repeatedly.
- Dependency recovery probes failing.
- Certain clients/tenants generating most retries.

### Mitigations

- Exponential backoff and jitter.
- Maximum attempts and deadlines.
- Per-dependency retry budgets.
- Admission control and rate limiting.
- Circuit breakers and bulkheads.
- Reducing concurrency when dependencies are overloaded.
- Respecting Retry-After.
- Limiting retries to a single layer.
- Shedding load for non-essential functionality.

Do not simply increase timeouts to reduce error counts. Longer timeouts hold resources longer and worsen overload.

## 18. Designing Fault Injection for Backoff and Jitter

Test multiple fault types and varying client counts. A single-client test cannot prove jitter disperses retries across thousands of clients.

| Scenario | Fault Injection | What to Verify |
|---|---|---|
| Brief timeout | Delay response near timeout | Retry succeeds within deadline |
| Prolonged timeout | Dependency unresponsive | Attempt limit/deadline stops accurately |
| 429 | Return Retry-After | Client does not retry prematurely |
| 503 burst | Windowed failures | Backoff reduces request rate |
| Network reset | Reset connection after request | Unknown outcome handled safely |
| Dependency flapping | Continuous up/down | Retries do not create synchronized bursts |
| Multiple concurrent clients | Trigger failures simultaneously at T0 | Jitter disperses retry arrivals |
| Retry budget exhausted | Inject errors exceeding budget | Retries capped; new requests follow policy |
| Multi-layer retries | Enable retries across layers | Attempts do not multiply past budget |
| Near-expired deadline | Prolonged fault | No futile attempts started |
| Caller cancellation | Cancel during backoff | Sleep and next attempts stop |
| Queue redelivery | Consumer crashes before ACK | Dedup prevents duplicate effects |
| Ambiguous commit | Drop response after commit | Lookup before retrying side effect |
| Recovery burst | Dependency just recovered | Ramp-up does not cause secondary overload |

### Sample Test Case: Multiple Synchronized Retrying Clients

**ID:** RETRY-JITTER-CLIENT-BURST-01

**Objective:** prove jitter disperses retry arrivals and avoids a retry storm when the dependency recovers.

**Preconditions:**
- N simulated clients/workers.
- Identical workload profile and fault trigger timing.
- Configurable no-jitter and full/equal/decorrelated jitter.
- Request arrival metrics bucketed by time.
- Dependency sandbox and stop conditions.
- Idempotent operations or idempotency keys used.

**Execution:**
1. Run a fault-free baseline and record the initial request rate.
2. Simultaneously activate a fault causing the dependency to return 503 or time out.
3. Have clients retry with a no-jitter policy for a control run.
4. Reset the environment and run the candidate with jitter.
5. Keep N, workload, base, cap, attempt limit, and deadline constant.
6. Measure retry arrival distribution by time bucket.
7. Measure dependency CPU, queues, connections, error rate, and goodput.
8. Restore the dependency and observe recovery burst.
9. Reconcile logical operations, duplicates, and unresolved items.
10. Compare peak retry rate, spread, completion, and resource saturation.

**Pass Criteria:**
- Retry arrivals are more dispersed per defined criteria.
- Peak retry rate does not exceed capacity/budget.
- Goodput recovers without increasing duplicates.
- Deadlines and attempt limits are respected.
- Dependency does not re-overload upon recovery.
- Evidence documents client count, policy, and workload.

## 19. Choosing and Testing Attempt Limits

Attempt limits should be grounded in deadlines, per-attempt timeouts, delays, and dependency cost.

A policy must define:
- Whether the initial request counts toward attempt count.
- Maximum retries.
- Per-attempt timeout.
- Maximum total duration.
- Backoff base/cap.
- Jitter type.
- Retryable error list.
- Unknown outcome behavior.
- Retry budget.
- Cancellation behavior.
- Server Retry-After handling.

### Illustrative Policy Example

~~~yaml
dependency: inventory-api
retry:
  max_attempts: 4
  per_attempt_timeout_ms: 800
  total_deadline_ms: 5000
  backoff:
    type: exponential
    base_ms: 150
    cap_ms: 1200
    jitter: full
  retryable:
    - connection_reset
    - timeout_before_processing
    - http_429
    - http_503
  retry_budget:
    ratio: 0.10
    window_seconds: 60
  unknown_outcome:
    action: status_lookup
  idempotency:
    required_for_side_effects: true
~~~

These values are illustrative only. Total duration must be verified against actual processing time and caller deadlines. Production configurations require owners, metrics, and test coverage.

## 20. Observing Retry Policies

Do not just count retries. Determine whether retries improve logical completion or merely inflate attempt traffic.

### Metrics

- Initial request rate.
- Attempt rate.
- Retry/initial ratio.
- Retry count by dependency and error class.
- Backoff delay distribution.
- Retry budget remaining/exhausted.
- Attempt limit reached.
- Deadline exceeded.
- Retry success rate.
- Logical operation completion/goodput.
- Duplicate/idempotency hits.
- Unknown outcome count.
- 429/Retry-After handling.
- Circuit breaker state.
- Queue age and dead-letter count.

### Logs/Traces

Record:
- Logical operation ID.
- Attempt ID and attempt number.
- Dependency and operation type.
- Error class and outcome classification.
- Config/policy version.
- Chosen backoff delay and jitter type.
- Remaining deadline.
- Retry budget decision.
- Retry-After value.
- Redacted idempotency key reference.
- Final outcome and reconciliation reference.

Do not use operation IDs or idempotency keys as high-cardinality metric labels. Use logs/traces to investigate individual operations.

### Distinguishing Attempt Success from Logical Success

An attempt may succeed while the logical operation remains incomplete if a downstream step fails. Conversely, the first attempt may time out even though the operation committed; a status lookup can confirm logical success without retrying the side effect.

Report both:
- Attempt-level success/failure.
- Logical operation success/failure/unknown.
- Side effect count.
- End-to-end latency.
- Deadline compliance.

## 21. Pass/Fail Criteria

| Area | Pass Condition | Fail Condition |
|---|---|---|
| Error classification | Permanent/unknown/retryable are distinguished | Blindly retrying all exceptions |
| Backoff | Delays increase per policy and cap | Dense retries or delays exceeding deadline |
| Jitter | Arrivals are dispersed during bursts | Clients retry in lockstep |
| Attempt limit | Sends do not exceed configured limit | Operations retry indefinitely |
| Deadline | No futile attempts started past deadline | Retries continue after caller expires |
| Retry budget | Total retries stay within budget | Retry amplification exceeds capacity |
| Idempotency | Same logical operation creates no duplicates | Duplicate side effects |
| Retry-After | Respects server hint | Sends earlier than requested time |
| Layer ownership | Retries do not multiply across layers | Attempts grow as the product of layers |
| Recovery | Dependency recovers without overload burst | Retry storm repeats after recovery |
| Observability | Attempts and logical outcomes are traceable | Only total exception counts exist |

Rejecting a request after exhausting the retry budget can be the right behavior if the response is clear and creates no side effects. The goal is not to maximize successful retries, but to maximize safe logical completions within resource limits.

## 22. Common Mistakes

**Retrying every error.** Validation or authorization errors do not self-heal. Classify outcomes before retrying.

**Using exponential backoff without jitter.** Many clients still retry at the same instant. Disperse delays.

**Not limiting attempts.** A failing dependency can hold requests and resources indefinitely. Set attempt limits and deadlines.

**Limiting only per operation.** Millions of operations can all exhaust their attempts at once. Use an aggregate retry budget.

**Retrying at every layer.** Attempts get multiplied many times over. Choose a retry-owning layer and propagate deadlines.

**Retrying side effects after timeouts.** The first attempt may have committed. Use idempotency and status lookups.

**Generating a new idempotency key on every retry.** The server cannot recognize the duplicate logical operation. Keep keys stable.

**Ignoring Retry-After.** Clients worsen throttling. Follow server hints.

**Excluding backoff time from deadlines.** Operations continue after the caller has given up. Check remaining budget.

**Using attempt throughput as a success metric.** Heavy retrying can mask falling goodput. Measure logical completion.

**Not testing with multiple clients.** A single client will not reveal herd behavior. Test concurrent bursts.

**Not checking recovery bursts.** A freshly recovered dependency can be hit by a surge of retries. Ramp up and enforce budgets.

**Treating unknown outcomes as retryable.** Can create duplicates. Look up and reconcile first.

## 23. Design and Testing Checklist for Backoff, Jitter, and Attempt Limits

### Policy

- [ ] Retryable, permanent, and unknown outcomes are classified.
- [ ] Initial attempt and retry counts are clearly defined.
- [ ] Exponential base and cap are justified.
- [ ] Jitter type is selected and verified.
- [ ] Maximum attempts and total deadline are configured.
- [ ] Per-attempt timeout fits within remaining budget.
- [ ] Aggregate retry budget per dependency/tenant/service is defined.
- [ ] Retry ownership across layers is established.
- [ ] Retry-After and rate limits are respected.
- [ ] Cancellation stops sleep and new attempts.

### Correctness and Load

- [ ] Side effects carry a stable idempotency key.
- [ ] Ambiguous outcomes undergo status lookup/reconciliation.
- [ ] Retries do not create duplicate effects.
- [ ] Circuit breakers and bulkheads coordinate with retries.
- [ ] Queue redelivery has attempt limits and a DLQ.
- [ ] Goodput is measured alongside attempt rate.
- [ ] Dependencies do not suffer retry storms during failure or recovery.
- [ ] Deadlines and business completion are distinguished.

### Testing and Evidence

- [ ] Timeouts, resets, 429, 503, and dependency flapping.
- [ ] Multiple concurrent clients with no-jitter and with jitter.
- [ ] Retry budget exhaustion and attempt limits.
- [ ] Multi-layer retry amplification.
- [ ] Caller cancellation during backoff.
- [ ] Commit response loss and unknown outcomes.
- [ ] Queue redelivery and duplicate handling.
- [ ] Recovery bursts and ramp-up.
- [ ] Metrics/logs capture attempt, operation, policy version, and outcome.
- [ ] Target, actual, gap, and limitations are reported.

Backoff, jitter, and attempt limits turn retries into a controlled recovery mechanism. When errors are classified properly, delays increase with jitter, attempt limits and retry budgets fit within deadlines, side effects are protected by idempotency, and multiple clients are tested concurrently, systems can survive transient failures without amplifying incidents or corrupting data.
