# Circuit breaker with closed, open, and half-open states

A circuit breaker is a mechanism that protects a service when calls to a dependency continuously fail or respond too slowly. Instead of continuing to send every request to a degraded dependency, the circuit breaker temporarily blocks calls, returns a controlled error, or switches to a fallback. After a waiting period, the mechanism allows a small number of probe requests to determine whether the dependency has recovered.

A circuit breaker typically has three states: **closed**, **open**, and **half-open**. Closed allows requests to pass through and tracks results; open blocks calls during a cooldown period; half-open allows only a limited number of requests through to test recovery capability. Proper state transitions prevent errors from cascading, reduce load on the dependency, and limit the time users have to wait.

In reliability testing, it is necessary to verify not only the tripping threshold, but also how counters are calculated, behavior under concurrent requests, duration in the open state, the number of probe requests in half-open, fallback behavior, and recovery evidence.

## 1. Why is a circuit breaker needed?

A service typically calls databases, external APIs, identity systems, payment services, or queues. When a dependency is slow or unresponsive, requests calling it may hold threads, connections, and memory longer than normal. If the application continues calling at a high rate, the failure can spread to components that are still healthy.

A common failure chain:

1. The dependency begins responding slowly or returning errors.
2. Requests of the main service wait on the dependency, increasing the number of in-flight operations and holding the connection pool.
3. Clients time out and retry, generating additional requests to the main service.
4. The main service keeps calling the degraded dependency, increasing load and the number of queued requests.
5. Worker threads, pools, or queues of the main service exhaust resources; failures cascade to other functions.

A circuit breaker detects when the error rate or slow-call rate exceeds a threshold and temporarily pauses new calls to the dependency. This mechanism helps:

- Limit the number of requests continuing to enter a failing dependency.
- Release resources of the calling service, avoiding unbounded waiting.
- Give the dependency time to recover without having to process unnecessary additional load.
- Fail fast or use an appropriate fallback to protect business flows.
- Produce clear observability signals about the incident and the recovery process.

A circuit breaker does not fix bugs in the dependency, does not guarantee data was written correctly, and does not replace timeouts, bounded retries, bulkheads, or business error handling. It only controls calling across a dependency boundary based on observed outcomes.

## 2. The three main states

| State | Behavior with new requests | State transition condition |
| --- | --- | --- |
| CLOSED | Allows calls to reach the dependency; records results to evaluate health | When the failure rate or slow-call rate exceeds the threshold within the measurement window, transitions to OPEN |
| OPEN | Blocks calls to the dependency; fails fast or executes a fallback | After the configured wait duration, transitions to HALF-OPEN |
| HALF-OPEN | Allows only a limited number of probe requests through; other requests continue to be blocked or use fallback | If probes succeed according to criteria, transitions back to CLOSED; if they fail or are too slow, returns to OPEN |

### CLOSED — allow and monitor

In the closed state, the circuit breaker acts as a monitoring layer around dependency calls. Requests are allowed to pass through according to the application's resource limits and timeouts. The circuit breaker records outcomes such as success, classified failures, timeouts, or overly slow calls.

Not every error response should be counted as a dependency health failure. For example, an HTTP 400 due to invalid input data may be a normal business outcome; an HTTP 500 or timeout may reflect a service failure. Classification rules must match the protocol and contract of the dependency.

If the failure rate exceeds the threshold while the number of calls is still too small, tripping the circuit immediately can cause an overly sensitive reaction. Therefore, many implementations combine a rate threshold with a minimum number of calls in the evaluation window.

### OPEN — block calls

Upon transitioning to open, the circuit breaker fast-rejects new calls to the dependency for a period of time. The application can return an appropriate error, use a cache or substitute data if business logic permits, enqueue work safely, or display a temporary status.

Open prevents continuing to consume threads and connections for a failing dependency. However, fallback must be bounded and must not pretend that an operation succeeded if the data has not been written. For example, a catalog page may display stale cached data with an appropriate status; a payment transaction must not report as paid when the dependency has not confirmed the outcome.

The open waiting period is often called the open duration or reset timeout. When the duration expires, the circuit breaker transitions to half-open to test. Some systems use an increasing wait duration or add jitter after consecutive failures to avoid many instances probing simultaneously.

### HALF-OPEN — bounded probing

Half-open is the phase for testing whether the dependency has recovered. The circuit breaker grants only a fixed number of permits or limits the number of concurrent probe calls. Probe outcomes are used to decide:

- If enough probes succeed and meet latency conditions, the circuit closes (closed).
- If a probe fails or is too slow, the circuit reopens (open) and starts a new waiting period.
- If results are not yet sufficient or probes are still running, the state must be maintained according to the configured policy; do not open full traffic just because a single probe succeeded.

Limiting probes prevents a newly recovered dependency from being flooded with a large volume of requests immediately. When returning to closed, it may be necessary to ramp up traffic gradually or coordinate with rate limiting to avoid creating a traffic spike.

## 3. State transition flow

A common lifecycle:

1. Start in CLOSED and record call outcomes.
2. When failure conditions reach the threshold, transition to OPEN and store the opening timestamp.
3. In OPEN, block new calls; once the wait duration elapses, transition to HALF-OPEN.
4. HALF-OPEN grants permits for a limited number of probes.
5. If probes meet the criteria, transition back to CLOSED and start a new measurement window according to policy.
6. If probes fail to meet the criteria, transition to OPEN and reset the wait duration.

Basic transitions can be described as follows:

    CLOSED --failure or slow-call threshold exceeded--> OPEN
    OPEN --wait duration elapsed--> HALF-OPEN
    HALF-OPEN --probes meet criteria--> CLOSED
    HALF-OPEN --probe fails or too slow--> OPEN

State transitions must be safe when multiple requests complete concurrently. For example, multiple threads simultaneously observing that errors exceeded the threshold must not trigger multiple competing circuit openings. Similarly, in half-open, the permit counter must ensure concurrent probes do not exceed the limit.

## 4. Choosing tripping conditions

A circuit breaker typically uses one or a combination of multiple signals:

- **Failure rate:** the percentage of failed calls in a sliding window or count-based sample window.
- **Slow-call rate:** the percentage of calls exceeding a processing duration threshold, even if they eventually succeed.
- **Consecutive failures:** the number of consecutive errors, suitable for some low-traffic flows but potentially sensitive to noise.
- **Minimum number of calls:** the minimum number of calls before evaluating rates, avoiding conclusions from only a few samples.
- **Slow-call duration threshold:** the duration for classifying a call as slow, usually tied to the deadline or SLO of the business flow.

Illustrative configuration example: in a window of the last 20 calls, if there are at least 10 calls and the failure rate reaches 50%, the circuit breaker transitions to open. Additionally, if at least 10 calls are evaluated and the slow-call rate exceeds 60%, the circuit may also open. These are hypothetical thresholds to explain the calculation; real systems must select values based on traffic, SLO, and fault tolerance.

When choosing thresholds, answer:

1. Which errors are counted as dependency failures? Are input errors or business errors excluded?
2. How are timeouts at the client, gateway, and dependency call distinguished?
3. Is the measurement window sample-count-based or time-based? How is old data evicted?
4. How many minimum calls are required for evaluation?
5. Are slow calls counted independently or also counted as failures?
6. Is there differentiation by endpoint, region, tenant, or dependency type?

Do not use a single shared circuit breaker for dependencies or business flows with different characteristics. A cache-read endpoint may accept a fallback; a payment write operation may need to fail fast and look up transaction status. Separating circuit breakers along appropriate dependency boundaries and objectives helps prevent one group of failures from blocking unrelated functions.

## 5. Combining circuit breaker with timeout, retry, and bulkhead

Protection mechanisms complement each other:

| Mechanism | Role | Points to control |
| --- | --- | --- |
| Timeout/deadline | Limits how long a call is allowed to wait | Set according to end-to-end time budget; cancel or terminate work when appropriate |
| Retry | Retries transient errors | Limit attempt count, use backoff and jitter, retry only safe operations |
| Circuit breaker | Temporarily blocks calls when a dependency is unhealthy | Classify errors and set thresholds, open duration, and probes |
| Bulkhead | Isolates resources between dependencies or workload groups | Separate thread, connection, concurrency, or queue limits |
| Rate limit | Limits the rate of requests entering a component | Set limits according to capacity and priority |
| Fallback | Provides substitute behavior when the dependency cannot be called | Do not report false success; define freshness and correctness of substitute data |

Retry and circuit breaker need a clear coordination order. If retries happen too many times before the circuit breaker evaluates the result, one operation can generate many requests to a failing dependency. If each layer in a service chain retries independently, the total number of calls can multiply. Define retry ownership, total time budget, and maximum attempts.

Bulkhead is especially useful because a circuit breaker may need time to gather enough samples and trip. During that window, a separate concurrency limit for the dependency prevents an exhausted pool from bringing down the entire application. When the circuit breaker is open, blocked requests must also not hold resources waiting on the dependency.

## 6. Fallback and business outcomes

Fallback is the alternative behavior when a dependency call is blocked or fails. Fallback must match the business semantics:

- For less time-sensitive reads, a cache with an age limit can be used while displaying when the data was updated.
- For search or recommendations, degraded results or a notice that the feature is temporarily unavailable can be returned.
- For deferrable work, the request can be written to a durable queue if acceptance has been confirmed according to the contract.
- For financial transactions or critical write operations, an unknown status or retryable failure must be returned; do not fabricate a success confirmation when the outcome is unknown.

If a client times out after the dependency has already completed the transaction, a retry may duplicate the operation. Use an idempotency key or operation ID to look up status and prevent duplicate execution. A circuit breaker does not replace idempotency controls and data reconciliation.

## 7. Testing the CLOSED state

The goal is to verify that the circuit breaker allows normal traffic and opens only when the defined signals reach the threshold.

Test steps:

1. Initialize a healthy dependency and confirm the circuit breaker is closed.
2. Send normal load; verify requests are forwarded, outcomes are classified, and counters increment properly.
3. Inject a number of errors below the threshold; verify the circuit remains closed when conditions are not met.
4. Inject enough errors or slow calls to exceed the threshold; verify the circuit transitions to open.
5. Verify the sliding measurement window, minimum number of calls, and eviction of old samples.
6. Send additional requests after the circuit opens; verify they do not reach the dependency.

Additional cases to check: input errors are not miscounted as dependency health failures; network errors are classified properly; in-flight requests when the circuit opens are handled according to policy; and multiple concurrent requests do not corrupt counters or state transitions.

## 8. Testing the OPEN state

When the circuit is open, the goal is to ensure calls are blocked quickly, resources are not held waiting for the dependency, and fallbacks honor the contract.

Verify:

- New requests are fast-rejected or routed to fallback as configured.
- No new calls are sent to the dependency during the open interval, except specifically designed probes if any.
- Threads, connection pools, and queues of the calling service do not grow due to requests waiting on the dependency.
- Clients receive understandable and actionable errors or fallback results; they never receive false success confirmations.
- The open duration is measured accurately; configuration changes or restarts do not unintentionally close the circuit.
- Metrics and logs record the state, reason for opening, opening timestamp, and count of blocked requests.

If the system runs multiple instances, determine whether the circuit breaker operates locally per instance or shares state. With local state, some instances may be open while others still call the dependency. This can be acceptable if designed and bounded by total load limits; otherwise, a coordination mechanism or rate limit at a shared layer is needed. Do not assume all instances automatically share the same state.

## 9. Testing the HALF-OPEN state

Half-open is where race conditions and overload easily occur as the dependency just begins to recover. Verify:

1. The circuit transitions to half-open only after the configured wait duration elapses.
2. Probe permits and concurrent calls do not exceed the limit.
3. Requests without a permit continue to be blocked or use fallback.
4. Probes use a safe operation whose outcome can be determined and that does not create unintended business data.
5. The circuit closes only when probes meet the success criteria; a single probe does not automatically open full traffic if policy requires multiple samples.
6. A failing or overly slow probe reopens the circuit and resets the wait duration.
7. When multiple instances probe simultaneously, total probe load remains within the dependency's capacity.

Probes should represent the dependency's ability to perform the required function, though they do not necessarily need to be a full transaction. A dedicated health endpoint or lightweight read operation can be used. If a probe only checks that the process is alive without testing critical dependency paths, it may report a false healthy status.

## 10. Example of a circuit breaker cycle

Suppose an ordering service calls a pricing service. Illustrative configuration:

| Parameter | Hypothetical value |
| --- | --- |
| Evaluation window | Last 20 calls |
| Minimum calls | 10 |
| Failure threshold | 50% |
| Slow-call threshold | 60% exceeding 800 ms |
| OPEN duration | 30 seconds |
| HALF-OPEN probes | Maximum 2 concurrent calls |
| Closing condition | 2 probes succeed within the time limit |

In the closed state, the service sends 12 calls and 7 calls fail. The failure rate is 7/12, approximately 58.3%, exceeding the 50% threshold and meeting the minimum of 10 samples. The circuit breaker transitions to open. Subsequent requests are fast-blocked and do not continue calling the pricing service.

After 30 seconds, the circuit transitions to half-open. At most two probes are granted permits. If both complete successfully under 800 ms, the circuit breaker closes and continues monitoring a new window. If a probe times out, the circuit returns to open and waits another 30 seconds or according to an increasing backoff policy. During half-open, regular requests typically continue using fallback or receiving fast failures.

This is an example of how to interpret parameters. In a real system, dependency latency, traffic volume, recovery time, and user impact must be measured to choose appropriate thresholds.

## 11. Observability and evidence

To explain why a circuit breaker transitioned states, collect:

- Current state and transition counts between closed, open, and half-open.
- Counts of permitted calls, blocked calls, probes, and fallbacks.
- Failure rate, slow-call rate, sample count in the window, and configured thresholds.
- Dependency latency p50/p95/p99, timeouts, and error types.
- Opening timestamp, open-duration expiration timestamp, probe timestamps, and closing or reopening timestamps.
- Concurrent requests, pool utilization, queue depth, and retry rate.
- Business outcomes, idempotency, and data reconciliation when clients time out or fall back.

Metrics should use bounded-cardinality labels such as dependency name, circuit state, and outcome type. Avoid attaching request ID or user ID as metric labels. Use correlated logs or traces to investigate a specific state transition.

A test report needs to show: the fault condition, when the threshold was crossed, when the circuit opened, how many requests were blocked, fallback behavior, probe outcomes, and evidence that the dependency recovered. Simply observing a final closed state is insufficient; it is necessary to prove it closed after probes met criteria and normal traffic resumed without triggering a new wave of failures.

## 12. Common design and testing mistakes

- Setting thresholds too low, causing the circuit breaker to open from a few transient errors.
- Setting thresholds too high or omitting minimum samples, causing the circuit to open too late or not at all.
- Classifying all HTTP 4xx responses as dependency failures, tripping the circuit due to invalid input requests.
- Measuring only failure rate while ignoring slow-call rate, allowing a slow dependency to hold resources for a long time.
- Setting open duration too short, causing continuous probing and placing load on an unrecovered dependency.
- Allowing too many requests in half-open, creating a traffic spike right as the dependency resumes operating.
- Multi-layer retries multiplying call counts and skewing the measurement window.
- Fallback returning stale data or falsely confirming success for write operations.
- Failing to account for local breaker state across instances when assessing total load.
- Failing to test in-flight requests, race conditions, and concurrent state transitions.
- Checking only dashboards without reconciling actual requests, data, and user outcomes.

## 13. Circuit breaker testing checklist

- [ ] Closed allows normal requests and records outcomes accurately.
- [ ] Failure rate and slow-call rate are calculated according to the defined window, sample count, and error classification.
- [ ] Circuit opens properly when thresholds are exceeded; does not open on excluded business errors.
- [ ] Open blocks calls quickly and does not exhaust calling service resources.
- [ ] Fallback or returned error matches the business contract.
- [ ] Transitions to half-open only after the open duration expires.
- [ ] Half-open limits concurrent probes and properly handles requests without a permit.
- [ ] Circuit closes only after probes meet success criteria; failing probes reopen it.
- [ ] Multiple instances, concurrent requests, and retries do not generate load exceeding limits.
- [ ] Data and write operations are reconciled, especially after timeouts and retries.
- [ ] Logs, metrics, and traces provide evidence for every state transition.

A circuit breaker protects a service by controlling dependency calls based on observed health state. When closed, open, and half-open are properly configured, tested, and measured, the system can limit the impact of incidents, probe recovery with small load, and restore traffic in a controlled manner.
