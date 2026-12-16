# Relationship Between Latent Faults, Runtime Incidents, and User Impact

In reliability testing, a bug in source code or configuration is only the starting point of risk. What must be determined is under what conditions that fault can be triggered, which components it propagates through, whether guardrails intercept it, and ultimately whether users experience service degradation or data loss. This lesson places those concepts into a single causal chain to help design measurable test scenarios.

The scope belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module: evaluating system reliability through SLIs/SLOs, long-running tests, fault injection, failover, and post-incident recovery capability. When building scenarios, it is necessary to consider dependency failures, overload, data consistency, and recovery evidence against RTO/RPO.

## 1. Distinguishing Latent Faults, Error States, and Service Failures

In reliability engineering, the chain is often described using three related but non-synonymous concepts:

- **Fault (latent defect/cause):** a cause residing in software, configuration, infrastructure, data, or a dependency. Examples: timeout set too long, connection pool too small, a code branch missing an authorization check, or a replica falling behind the write stream.
- **Error (erroneous internal state):** an internal system state that has deviated from the correct state expected by design. Examples: a queue growing continuously, memory leaking, data in a replica lagging, or a request holding resources longer than expected.
- **Failure (service malfunction):** the service no longer satisfies the contract committed to callers or users. Examples: requests returning errors, responses exceeding latency thresholds, returning wrong data, or an acknowledged operation not being durably persisted.

A fault can exist for a long time without producing an error. An error can be detected and isolated before becoming a failure. A failure might affect only one feature or one user segment, without necessarily bringing down the entire system.

**Incident (operational event):** an event requiring investigation and response by the operations team. An incident may encompass multiple related failures, or a severe degradation that has not yet caused every request to fail. Therefore, the terms fault, error, failure, and incident should not be used interchangeably when recording test results.

```mermaid
flowchart LR
    F[Fault: latent root cause] -->|triggering condition| E[Error: erroneous internal state]
    E -->|bypasses isolation mechanism| S[Failure: service contract violation]
    S -->|affects user journey| U[User impact: degraded experience or affected data]
    F --> G[Guardrails: timeouts, limits, redundancy, checks]
    G -. prevents or limits .-> E
    G -. isolates .-> S
```

The diagram illustrates a possible propagation path, not a mandatory rule. Guardrails can intercept the chain at multiple points. A good reliability test scenario must clearly identify the trigger point, expected propagation path, and evidence showing that guardrails worked.

## 2. Why a Latent Fault Can Become an Incident

A fault only manifests when it encounters a suitable triggering condition. That condition might be increased load, abnormal data, a slow dependency, a node restart, a network partition, an expired certificate, or a rare operation. Tests run only at low load and for short durations often do not generate sufficient conditions to uncover these faults.

Once triggered, the deviation can propagate through shared resources. For instance, a slow dependent service causes requests to hold workers longer. Occupied workers cause queues to grow; growing queues push latency higher; client retries increase request counts further. An initial fault in one dependency can thus become cascading overload across multiple services.

Mechanisms such as timeouts, bounded retries, circuit breakers, bulkheads, backpressure, caching, replicas, and failover help cut or narrow this chain. However, guardrails themselves can also be misconfigured. Unbounded retries can amplify load; overly long timeouts hold resources; failover without fencing can leave two nodes accepting writes simultaneously; caches can serve stale data for too long.

When analyzing a fault, ask sequentially:

1. Where does the latent cause reside and what condition triggers it?
2. Which component exhibits the first erroneous state?
3. Which resource, request, or data carries the deviation to the next component?
4. Which guardrail must stop propagation, and does it have clear bounds?
5. If a failure occurs, which user journeys and data are affected?
6. How does the system detect, fail over, and recover?

## 3. Measuring Impact Instead of Counting Only Technical Errors

Logs with many exceptions do not automatically prove users are severely affected. Conversely, a system may raise no exceptions yet still return stale data or respond too slowly. Therefore, testing must link internal signals to metrics reflecting the service contract.

| Dimension | Question to Answer | Example SLI or Evidence |
|---|---|---|
| Availability | Can users complete valid operations? | Percentage of valid requests completing successfully; transaction completion rate |
| Latency | Do operations complete within an acceptable time? | p95/p99 latency by user journey or endpoint |
| Correctness | Do returned results match business rules? | Rate of correct results; invariant checks and reconciliation |
| Data freshness | Is read data fresh enough per commitment? | Replication lag, data age, time until update becomes visible |
| Data durability | Do acknowledged writes survive restarts or failovers? | Comparing ACKed records against data after recovery |

An SLI (Service Level Indicator) is the actual measurement of service quality. An SLO (Service Level Objective) is the target set for an SLI over a specified time window. For example, the team may choose the rate of valid payment transactions completing successfully and p99 latency as SLIs, then establish SLOs matching product commitments. CPU utilization or exception counts should not be treated as the sole proxy for user experience.

Impact must also be defined by **blast radius** and **severity**: one tenant or all tenants, one zone or the entire system, reads or writes, a secondary feature or a core revenue flow. Distinguish transient errors, prolonged degradation, correctable wrong data, and irrecoverable lost data.

## 4. Examples of Propagation Paths from Fault to Impact

| Latent Fault | Triggering Condition and Error State | Observable Failure | Impact to Verify |
|---|---|---|---|
| Connection pool sized too small | Concurrent load increases; all connections are held long | Requests time out or return 5xx | Users cannot complete actions; p95/p99 rises |
| Slow dependency, unbounded retries | Dependency slows down; call count rises and workers are occupied | Multiple services overload together | A localized fault spreads into widespread outage |
| Replica falling behind writes | Write traffic rises or network fluctuates; replication lag accumulates | Reads from replica return stale data | Users see stale state; subsequent actions may rely on wrong data |
| Failover lacking fencing mechanism | Old node has not had write authority revoked when new node is promoted | Two nodes can accept writes simultaneously | Conflicts, overwrites, or loss of data consistency |
| Resources growing steadily over long duration | Memory leak, file descriptors, or uncleaned logs | Process slows down, gets OOM-killed, or runs out of disk | Service degrades after many hours or days |

For example, a small connection pool does not necessarily cause errors when there are only a few requests. When load rises, the pool exhausts and requests begin waiting. If application-layer timeouts are long, workers remain occupied; if clients retry automatically, load grows further. The immediate failure is failed or slow requests, while the final impact is users being unable to complete transactions. Testing must measure both transaction success rate, latency, and recovery level after load returns to normal.

## 5. Translating the Causal Chain into a Reliability Test Scenario

A scenario should start from the user journey and SLIs/SLOs to protect, and only then select faults to inject into the system. This approach avoids a test that merely proves one can spike CPU or stop a node without knowing what that means for the service.

**Step 1 — Select the journey and baseline conditions.** Identify the function to protect, valid request types, input data, background load, topology, and participating dependencies. Record a baseline for success rate, latency, errors, and data state.

**Step 2 — State a falsifiable hypothesis.** Example: "When the inventory service is slow, checkout must stop waiting within the timeout limit, not create orders in an indeterminate state, and unrelated requests must remain within SLO." The hypothesis must describe both expected behavior and impact bounds.

**Step 3 — Select the fault and injection point.** You can inject latency, error responses, disconnects, packet loss, DNS failures, node termination, CPU/memory limits, or replica slowdowns. Change only one primary factor per run when root-cause isolation is needed; only afterward combine multiple faults to test interactions.

**Step 4 — Define guardrails and pass/fail criteria.** Specify timeouts, retry budgets, circuit breakers, queue limits, fallback behavior, failover conditions, and data invariants. Criteria must tie to SLIs/SLOs and business outcomes, such as no duplicate transactions, no lost confirmed records, read data not exceeding allowed staleness thresholds, and service recovery within defined targets.

**Step 5 — Collect end-to-end evidence.** Use correlation IDs or trace IDs to link requests from the gateway across dependencies. Collect metrics, logs, traces, orchestration events, queue/replica states, and data reconciliation reports. Synchronize clocks across components to construct an accurate timeline.

**Step 6 — Recover and verify post-test.** Stop the fault, observe queue draining and resource stabilization, check failback if applicable, and then reconcile data. A test is not complete simply because an endpoint returns 200 again if data is missing, duplicated, or out of order.

A scenario description template can be used as follows (this is a documentation structure, not the syntax of a specific tool):

```yaml
scenario: inventory-dependency-latency
user_journey: checkout
precondition:
  - baseline_sli_recorded
  - test_data_and_cleanup_ready
injected_fault:
  component: inventory-service
  condition: elevated_latency
expected_controls:
  - bounded_timeout
  - bounded_retry
  - no_duplicate_order_or_charge
measurements:
  - checkout_success_rate
  - p95_and_p99_latency
  - dependency_error_rate
  - order_and_payment_consistency
recovery_evidence:
  - service_returns_to_slo
  - queued_work_drains
  - business_invariants_hold
```

## 6. Roles of Long-Running Tests, Fault Injection, Failover, and Recovery

Testing techniques contribute different perspectives on the same causal chain:

- **Fault injection** actively creates triggering conditions to examine system response. Increasing dependency latency tests timeouts and retries; severing connectivity tests network error handling; stopping nodes tests detection and failover. Experimental scope must be bounded, with stop conditions and recovery plans prepared.
- **Long-running/soak tests** maintain load long enough to expose cumulative faults such as memory leaks, growing file descriptors, full logs or disks, expired tokens/certificates, growing queues, and replication lag that does not self-resolve. Track trends over time, not just start-vs-end metrics.
- **Failover tests** examine the full process of failure detection, switchover decision, routing to standby nodes, and write-authority protection. Check outage duration, standby node capacity, in-flight requests, client retries, and split-brain risks.
- **Recovery tests** examine the system after a failure has occurred: how far data is recovered, when the service returns to an acceptable level, and how incomplete operations are handled. Process recovery does not equate to business-state recovery.

Two metrics must be measured separately:

- **RTO (Recovery Time Objective):** the target duration to restore the service to an acceptable operating level after a disruption. During testing, record when the incident starts and when the user journey actually works again according to defined criteria.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically expressed as a time interval of data. During testing, identify the last consistent data point recovered and compare it against writes acknowledged before the incident.

Illustrative example: an incident starts at 10:00 and checkout meets operational criteria again at 10:08, so observed RTO is 8 minutes. If the last consistent data point after recovery corresponds to 09:57, observed RPO is 3 minutes. These numbers are meaningful only when the start timestamp, service recovery criteria, and method for determining consistent data are agreed upon before the test. RTO is not the duration of running a manual restore command; neither is RPO the time required to copy data to a server.

## 7. Practical Example: Slow Dependency in the Checkout Flow

Suppose the checkout flow calls inventory to reserve stock, payment to collect funds, and the order service to record the order. A latent fault might be retries in the checkout layer lacking a shared budget. When inventory is slow, many requests are retried; workers and connections become occupied, while payment or order also begin receiving increased load. Users may see checkout spin for a long time, receive errors, or retry multiple times. The business risk is creating duplicate orders or charging money without a corresponding order.

Design the test in the following sequence:

1. Create isolated test data, define idempotency keys, and record baselines for checkout success rate, latency, order count, and payment transaction count.
2. Inject controlled latency into inventory while maintaining representative load. Track when requests begin waiting, timeouts trigger, and retries occur.
3. Check whether checkout stops within bounds, reports clear status, and does not confirm an uncertain outcome. Verify circuit breakers or retry limits prevent load from cascading to payment and order.
4. Restore inventory, observe queues and pending requests draining. Reconcile orders against payment transactions by idempotency key; look for duplicate orders, orphan transactions, or invalid order states.
5. Evaluate SLIs/SLOs throughout the entire test duration and recovery period. Record the time for the service to return to thresholds, time for queues to normalize, and any data discrepancies.

The test passes only when all defined criteria are met simultaneously: impact stays within acceptable bounds, SLIs do not violate SLOs beyond allowed thresholds, operations produce no erroneous business data, and the system recovers completely. If an endpoint works again but duplicate transactions exist, the result is still a fail.

## 8. Evaluating Results and Avoiding False Conclusions

A reproducible report must record the application version, configuration, topology, data, and background load; where, when, at what intensity, and for how long the fault was injected; stop conditions; detection, failover, and recovery timeline; SLIs before, during, and after the experiment; and data reconciliation results. Include traces/logs/metrics with correlation IDs so others can retrace request paths.

Avoid the following conclusions:

- **"No errors occurred, so the system is reliable."** Perhaps the fault was never triggered or measurement signals do not cover the user journey.
- **"The standby node came up, so failover succeeded."** You must prove traffic shifted, the service met criteria, write authority was not duplicated, and data remained consistent.
- **"Requests returned success, so data is safe."** You must check durability and reconcile acknowledged operations.
- **"Recovered within RTO, so the test passed."** RTO does not replace RPO, SLIs/SLOs, correctness checks, and blast radius assessment.
- **"One passing run proves the system is always safe."** Results are valid only for the tested conditions, configuration, load, and scope; tests must be repeated across representative scenarios and after significant changes.

When discrepancies are found, the report should link the root cause to the error state, failure, user impact, and which guardrails worked or failed. From there, the team can decide to fix the root cause, add limits, improve observability, adjust SLOs, or redesign failover and recovery procedures. The ultimate goal of reliability testing is to prove with metrics and data evidence that the system can tolerate faults, bound impact, and recover to committed service levels.
