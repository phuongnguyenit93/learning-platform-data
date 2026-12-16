# Networks, External Resources, and the Limits of Fixed Waits

> **Stability and Reliability** — A lesson in the **VALIDATION_TESTING_FUNDAMENTALS** module. Modern tests often depend on networks, databases, message brokers, third-party services, background workers, and dynamically allocated resources. These components exhibit variable latency, readiness timing, and state changes; consequently, a test that uses a fixed wait and assumes everything is done can become slow, flaky, or draw wrong conclusions. This lesson presents how to test external dependencies, observe actual conditions, design bounded timeouts and retries, handle eventual consistency, and distinguish product bugs from environmental issues.

## Learning Objectives

After this lesson, you can:

1. Explain why networks and external resources cause test outcomes to vary over time.
2. Distinguish fixed waits from condition-based waits/polling.
3. Identify flaky test causes related to networks, services, queues, and shared resources.
4. Design readiness checks and completion conditions based on observable state.
5. Choose timeouts for connections, operations, and overall tests within reasonable time budgets.
6. Design polling with clear deadlines, intervals, and stopping conditions.
7. Apply retries, exponential backoff, and jitter when allowed by contract.
8. Distinguish safe retries from retries risking duplicate side effects.
9. Test asynchronous systems and eventual consistency without relying on arbitrary sleeps.
10. Manage sandboxes, mocks, fakes, and external resources by test level.
11. Collect logs, metrics, traces, and evidence to classify product errors, dependency errors, or test infrastructure errors.
12. Design network-fault and recovery tests that remain reproducible, controlled, and accurately reported.

## 1. Opening Scenario: Waiting Five Seconds Yet Outcomes Remain Unstable

An end-to-end test creates an order and checks for a confirmation email. After clicking the Place Order button, the test sleeps for five seconds and opens the sandbox mailbox.

On developer machines, the email typically appears after about two seconds, so the test passes. In CI, workers are busy and queues run slower; the email has not arrived after five seconds, so the test fails. The team increases the wait to 20 seconds. False failures decrease, yet the suite slows down significantly. Occasionally the email arrives after 20 seconds, and the test still fails even though the product eventually processed everything properly.

Another test checks a payment service. After calling the API, the test waits three seconds and queries the transaction. If the callback arrives early, the test wastes time. If the callback arrives later, the test fails. If the initial response times out after the gateway already processed the transaction, immediately re-running can create extra side effects unless idempotency is used properly.

These scenarios are not solved well merely by increasing wait seconds. We must ask:

- What condition proves the operation has completed?
- Does the system expose a status or signal to observe?
- What time threshold is a reasonable wait limit?
- When time expires, what must the test conclude?
- Can the action be retried without creating duplicate effects?
- Does the failure lie in the application, network, dependent service, or test harness?

**A stable test waits for the required condition to appear within a defined bound; it does not guess that the condition has appeared after an arbitrary period.**

## 2. Why Do Networks and External Resources Make Tests Variable?

### 2.1. Non-Constant Latency

The time to complete a request can vary due to:

- CPU and memory load.
- Concurrent request count.
- Network latency and packet loss.
- DNS lookup.
- TCP/TLS connection establishment.
- Queue backlog.
- Container or function cold starts.
- Provider processing time.
- Reconnections or failovers.
- Lock or connection pool wait times.

An operation taking 100 ms locally can take several seconds in CI or staging. A duration observed in one run is not a guarantee for every run.

### 2.2. External Resources Have Their Own Lifecycle

Resources used by tests may be created or managed by other systems:

- Database instances.
- Containers or pods.
- Queues, topics, and consumers.
- Email/SMS sandboxes.
- Object storage buckets.
- Payment sandbox transactions.
- Test accounts or quotas.
- Browser sessions.
- DNS records or certificates.
- Third-party APIs.

A resource-creation command returning success does not necessarily mean the resource is ready for traffic. For example, a container may be created while the app inside has not yet opened its port; a queue may exist while no consumer is connected yet.

### 2.3. Asynchrony and Eventual Consistency

A request may simply record work for later processing:

1. API receives request.
2. API saves `PENDING` status.
3. Message is enqueued.
4. Worker receives message.
5. Worker calls external service.
6. Result is persisted.
7. Status transitions to `COMPLETED`.

Between steps 2 and 7, a query may still observe `PENDING`. This can be normal behavior when the contract specifies asynchronous processing.

**Eventual consistency** means replicas or related components may not see the same state immediately, yet the system is expected to converge under defined conditions and time bounds. Tests must know which intermediate states are allowed and which condition proves the final outcome.

### 2.4. Shared Resources Cause Interference

Multiple tests sharing one account, mailbox, queue, or single-use code can interfere with each other:

- Test A deletes an email Test B is waiting for.
- Test A consumes a promo code Test B needs.
- An old worker processes a message from an earlier test run.
- Cleanup from one test deletes another test's data.
- Two tests update the same record concurrently.

This is a resource isolation and ownership issue. Increasing timeouts alone will not fix it.

## 3. Fixed Waits and Their Limitations

### 3.1. What Is a Fixed Wait?

A **fixed wait** pauses test execution for a predetermined duration and then proceeds regardless of whether the desired condition has occurred.

Example:

~~~text
submit_order()
sleep(5000 milliseconds)
assert order_status() == "CONFIRMED"
~~~

This is easy to write and occasionally useful for a very specific stabilization interval, yet it does not prove the operation completed.

### 3.2. Waiting Too Short

If the wait duration is shorter than actual completion time:
- The test can fail even though the product works correctly, just slower.
- Outcomes depend on load and environment.
- The test becomes flaky between local and CI.
- The team may investigate phantom defects.

### 3.3. Waiting Too Long

If the wait duration is always longer than needed:
- The test wastes time even when the condition is met early.
- The suite becomes slow and resource-intensive.
- Developer feedback is delayed.
- Running repeated iterations becomes costly.

### 3.4. Fixed Waits Cannot Check Conditions

After waiting five seconds, the test does not know:
- Whether the worker ran.
- Whether the request was accepted.
- Whether the queue held a message.
- Whether the external service responded.
- Whether the state is valid.
- Whether the system is hung or finished with an error.

It only knows five seconds elapsed.

### 3.5. When Is a Fixed Wait Acceptable?

A fixed wait interval can be appropriate when:
- Simulating time in a clock/scheduler test.
- Waiting a minimum period mandated by physical or protocol requirements.
- Intentionally verifying a debounce, rate limit, or specific delay.
- No better state signal exists and the wait period is an explicit part of the requirement.

Even then, bound its scope, state the reason, and never treat elapsed time alone as proof of completion. For most asynchronous operations, condition-based waits are more appropriate.

## 4. Condition-Based Waits and Polling

### 4.1. What Is a Condition-Based Wait?

A **condition-based wait** repeatedly checks an observable condition and continues only when:
- The expected condition holds; or
- The deadline expires; or
- An unrecoverable stopping condition appears.

Example:

~~~text
submit_order()

wait_until(
    condition = order_status(order_id) == "CONFIRMED",
    timeout = 20 seconds
)

assert order_status(order_id) == "CONFIRMED"
~~~

This example is pseudocode; real APIs depend on the test framework.

### 4.2. How Does Polling Work?

Polling queries the condition periodically:

1. Check the current state.
2. If met, return success.
3. If not met and time remains, wait a short interval.
4. Check again.
5. If the deadline expires, return timeout with the last evidence.

~~~mermaid
flowchart TD
    A["Start waiting"] --> B["Read state / condition"]
    B --> C{"Condition met?"}
    C -- "Yes" --> D["Return success"]
    C -- "No" --> E{"Deadline expired?"}
    E -- "No" --> F["Wait polling interval"]
    F --> B
    E -- "Yes" --> G["Timeout, save final state"]
~~~

### 4.3. Conditions Must Be Meaningful

Never poll an unrelated signal just to let the test proceed. Examples:
- Checking web server health does not prove an email was sent.
- A queue existing does not prove a consumer processed the message.
- An API returning 202 does not prove work is finished.
- A file appearing does not prove its contents were fully written.

Choose an observation condition close to the expected result:
- Transaction status is `PAID`.
- Email sandbox records a message with the correlation ID.
- Job status is `COMPLETED`.
- Reservation count has been released.
- Callback reference has been recorded.

### 4.4. Stable Conditions vs. Transient Conditions

Some signals can hold briefly and then disappear:
- A pod becomes Ready and immediately restarts.
- Queue depth temporarily hits 0 before another message arrives.
- An API returns stale status from an unsynchronized replica.
- A temporary file appears before writes finish.

If requirements demand a sustained state, you may need to verify stability over a brief window or also inspect version/timestamp. Do not require every signal to persist long if the contract requires only a single transition.

### 4.5. Polling Interval

The gap between checks impacts:
- Load placed on dependencies.
- Detection latency for state changes.
- Test execution time.
- Total number of generated requests.

Too-short intervals generate unnecessary load; too-long intervals delay detection. Choose based on signal sensitivity, API limits, and expected completion time. No single number fits every system.

## 5. Deadlines and Timeouts

### 5.1. Timeout Is an Upper Bound, Not a Target Duration

A timeout sets the maximum time a test or operation waits before stopping. If the operation finishes early, the test should proceed immediately.

Distinguish:
- **Connect timeout:** limit for establishing a connection.
- **Read/response timeout:** limit for waiting on data or a response.
- **Operation timeout:** limit for a business operation.
- **Test timeout:** limit for the entire test case.
- **Suite/job timeout:** limit for the suite or pipeline.

Inner timeouts must not exceed outer deadlines in a way that causes the test runner to time out before receiving useful failure diagnostics.

### 5.2. Use a Shared Deadline Instead of Stacking Waits

If each poll is permitted a full timeout, total time can exceed expectations. A shared deadline bounds the entire wait loop.

Pseudocode:

~~~text
deadline = monotonic_now() + 20 seconds

while monotonic_now() < deadline:
    state = query_status()

    if state == "COMPLETED":
        return success

    if state in terminal_failure_states:
        return failure_with_state(state)

    remaining = deadline - monotonic_now()
    sleep(min(poll_interval, remaining))

return timeout_with_last_observation()
~~~

This is pseudocode. Use a monotonic clock for measuring intervals because system clocks can be adjusted; business timestamps can still use wall clock/UTC per contract.

### 5.3. Overall Timeout and Sub-Budgets

A test may comprise multiple steps:
- Provision resources.
- Wait for service readiness.
- Send request.
- Wait for worker.
- Query result.
- Clean up.

If each step has an overly large independent timeout, the whole test can exceed the test timeout. Maintain an overall budget and allocate sub-budgets per step, reserving enough time for cleanup and evidence capture.

### 5.4. Choose Timeouts Based on Evidence

Bases can include:
- Dependency SLA or SLO.
- API contract.
- Observed latency distributions.
- Cold-start duration.
- Queue processing duration.
- Test environment load levels.
- CI feedback requirements.

Do not take the slowest single run and turn it into an unbounded timeout. Examine distributions and risk while keeping timeouts finite so tests can stop.

### 5.5. Timeouts Must Produce Diagnosable Errors

Upon timeout, save:
- Condition waited for.
- Deadline and elapsed time.
- Poll count.
- Last observed state.
- Request/correlation ID.
- Build and environment.
- Most recent network error or response.
- Related resources.

A bare "timeout" message cannot distinguish a slow worker, a disconnected dependency, or a test querying the wrong object.

## 6. Controlled Retries

### 6.1. What Is Retry?

Retry is re-executing an operation after a prior failure or undetermined outcome. Retries can overcome transient errors, yet if misused they will:
- Create duplicate side effects.
- Increase load when a service is overloaded.
- Mask deterministic failures.
- Prolong test execution.
- Make outcomes hard to reproduce.

### 6.2. Distinguish Retryable Errors from Non-Retryable Errors

Consider retrying for:
- Temporary connection resets.
- Certain 429 errors following retry guidance.
- Certain transient 5xx errors.
- Bounded lock contention.
- Temporarily unready dependencies.

Normally avoid blind retries for:
- Validation errors.
- Authorization failures.
- Resource not found due to invalid ID.
- Schema-invalid requests.
- Business rule rejections.
- Fixed configuration errors.
- Side-effectful requests whose outcome has not been reconciled.

Actual policy must follow service contracts, error codes, and operation types.

### 6.3. Exponential Backoff

Exponential backoff increases wait intervals after each retry:

~~~text
delay_1 = base_delay
delay_2 = base_delay * 2
delay_3 = base_delay * 4
delay_4 = base_delay * 8
~~~

Usually capped at a maximum delay so waiting is not unbounded. This is a general model; parameters must fit the dependency and total budget.

### 6.4. Jitter

If many clients retry on the exact same cadence, they can create a synchronized load spike. **Jitter** adds randomness to wait times to spread retries out.

Conceptual steps:
- Compute delay from backoff.
- Pick a random offset within an allowed range.
- Do not exceed the deadline or retry limit.

In tests, control the random source or assert within valid bounds rather than expecting an exact random delay.

### 6.5. Retry Limits and Total Deadline

Retries require:
- Maximum attempt count.
- Overall deadline.
- Allowlist of retryable errors.
- Bounded wait intervals.
- Stopping condition on unrecoverable errors.
- Logging of each attempt.

Never write an infinite retry loop or retry until the test passes. If a dependency fails continuously, the test must terminate with a diagnosable status.

### 6.6. Test Retries vs. Product Retries

Distinguish:
- **Application retries:** product behavior requiring testing.
- **Test harness retries:** how a test runner retries requests or test cases.

If both retry, actual attempts multiply. Test harness retries on whole tests can mask flaky behavior and create duplicate data. When testing product retry correctness, control harness retries so measurements are not skewed.

## 7. Idempotency and Side Effects Under Retries

### 7.1. Why Do Timeouts Create Uncertainty?

A client sends a payment request. The gateway processes it successfully, yet the response is lost. The client sees a timeout and cannot tell whether:
- The request never reached the gateway.
- The gateway received it but has not processed it.
- The gateway processed it but the response was lost.
- The gateway is still processing it.

Resending without protection can create a second transaction.

### 7.2. Idempotency Keys

An idempotency key identifies a single logical operation. If the same request is resent per contract, the system can return the previously recorded result instead of creating a new side effect.

Tests must verify:
- Same key and same payload create no duplicate logical transaction.
- Same key with different payload is handled per contract.
- Key has a defined scope and lifetime.
- Outcome can be queried after a timeout.
- Retries do not corrupt business state.

### 7.3. Never Generate a New Key on Retry

If each retry generates a new key, the system treats it as a new operation. Tests must retain the same key and reference across the entire sequence.

### 7.4. Reconcile Before Retrying Unsafe Operations

For non-idempotent side-effectful operations:
1. Stop blind retries.
2. Look up status by reference or correlation ID.
3. Determine whether the operation already executed.
4. Retry only per contract or reconciliation procedure.
5. Record evidence and final state.

## 8. Network Resources and External Services

### 8.1. DNS and Name Resolution

DNS can fail due to:
- Wrong hostname.
- Unpropagated records.
- Stale caches.
- Unavailable resolvers.
- Network policies blocking access.

Tests must distinguish DNS errors from application errors. Record the logical host, resolver result, and timestamp; avoid writing secrets or sensitive infrastructure details into public reports.

### 8.2. TCP, TLS, and Certificates

Connections can fail at several stages:
- Unable to establish TCP.
- Connection refused.
- TLS handshake failure.
- Expired or untrusted certificate.
- Hostname mismatch.
- Missing or invalid client certificate.

Connect timeouts, TLS errors, and response timeouts have distinct causes. Test reports should retain the error category and step where it occurred.

### 8.3. Connection Pools and Resource Limits

Parallel tests can exhaust:
- Database connection pools.
- HTTP connection pools.
- Worker threads.
- File descriptors.
- Browser sessions.
- API quotas.
- Container or CPU/memory limits.

If a test suite sends too many concurrent requests, the tests themselves can trigger resource errors. Control concurrency and collect relevant metrics.

### 8.4. Rate Limits and Quotas

External services may return 429 or reject requests when quotas are exceeded. You must:
- Know sandbox quotas.
- Use dedicated data and accounts when needed.
- Honor `Retry-After` if required by contract.
- Avoid unbounded concurrency increases.
- Record clearly whether a test was blocked by quota or the product mishandled it.
- Plan quota resets or waiting per policy.

### 8.5. Sandboxes and Test Environments

Prefer sandboxes/mocks/fakes for side effects:
- Payments.
- Email/SMS.
- Shipping.
- Identity verification.
- Webhooks.
- Storage.

Verify endpoints and account modes before running. Sandboxes can differ from production in latency, limits, and behavior; supplement with appropriate contract/integration tests to assess differences.

## 9. Testing Asynchronous Systems

### 9.1. Distinguish Acceptance from Completion

An API returning `202 Accepted` may confirm only receipt of the request. Tests should not treat it as the final outcome if business processing continues.

Identify:
- Reference ID.
- Initial state.
- How to query status.
- Terminal states.
- SLA or timeout.
- Error handling.

### 9.2. Poll Status by Reference

Example:

~~~text
response = submit_report(report)
job_id = response.job_id

final = wait_until(
    timeout = report_processing_budget,
    poll = query_job(job_id),
    condition = state in ["COMPLETED", "FAILED"]
)

assert final.state == "COMPLETED"
assert final.output_reference is not empty
~~~

The test waits for a terminal condition rather than waiting a fixed interval. If `FAILED` appears early, the test can stop and report the specific error instead of polling until timeout expires.

### 9.3. Eventual Consistency

When reading from replicas or search indices, updates may appear with delay. Tests must specify:
- Which data source is authoritative.
- Which states may lag.
- Acceptable lag bounds.
- Whether a version or `updated_at` indicates fresher data.
- How to distinguish stale reads from data that never updates.

Never poll infinitely waiting on a replica. If contract bounds are exceeded, the test should Fail or be marked Inconclusive depending on evidence and objective.

### 9.4. Message Queues

For queues:
- Confirm messages are published.
- Attach correlation IDs.
- Wait for consumer processing or verify side effects.
- Handle duplicate delivery per contract.
- Monitor dead-letter queues.
- Clean up messages belonging to the test run.
- Never purge shared queues.

A queue depth of 0 does not always prove a specific message succeeded; it may be in-flight or moved to a dead-letter queue.

### 9.5. Callbacks and Webhooks

Webhooks can arrive late, duplicated, or out of order. Tests need:
- A sandbox endpoint capable of receiving callbacks.
- Signature verification.
- Callbacks matched to the right transaction.
- Bounded provider retries and policy.
- Duplicates producing no duplicate side effects.
- Test harness waiting for the right callback by reference.

Do not merely wait for "any incoming request"; verify the callback matches the transaction and adheres to the payload contract.

## 10. Choosing Strategies by Test Level

| Test Type | Typically Appropriate Dependency Management | Objective |
| --- | --- | --- |
| Unit test | Fakes, stubs, mocks; controlled clock | Deterministic logic without real network dependence |
| Component test | Local/containerized dependencies or sandbox | Test component across integration boundaries |
| Contract test | Provider sandbox or contract verification | Verify communication structure and semantics |
| Integration test | Real services in isolated environments | Verify integration and configuration |
| End-to-end test | Representative environment, sandbox, condition waits | Verify cross-system user journeys |
| Resilience test | Controlled fault injection | Verify timeouts, retries, recovery, and degraded modes |
| Performance test | Controlled environment and load | Measure latency, throughput, and saturation |

Not every test needs to call real external services. Unit tests focus on logic; integration tests check compatibility; end-to-end tests verify journeys; resilience tests verify behavior when dependencies fail.

## 11. Controlled Network Fault Testing

### 11.1. Scenarios to Simulate

- DNS lookup failure.
- Connection refused.
- Connect timeout.
- Slow responses.
- Connection resets.
- Packet loss or elevated latency.
- HTTP 429.
- HTTP 5xx.
- TLS handshake failure.
- Truncated or schema-invalid responses.
- Dependency recovery after outage.

Simulate only in authorized environments with tight bounds. Never inject faults into production systems or shared networks outside approved plans.

### 11.2. Expected Behavior Must Be Clear

For each fault, define:
- What response does the system return?
- Does it retry?
- How many times does it retry?
- Is there a circuit breaker or degraded mode?
- Does data state stay consistent?
- Are notifications or events emitted?
- When the dependency recovers, can the system resume?
- Can users retry safely?

### 11.3. Circuit Breakers

A circuit breaker prevents repeatedly calling a failing dependency:
- Closed: requests are allowed through.
- Open: requests are temporarily blocked once the error threshold is hit.
- Half-open: a limited number of probe requests test recovery.

Tests can verify state transitions, responses while open, and recovery capability. Thresholds must come from system config or contracts; do not assume universal defaults.

### 11.4. Fault Injection and Boundaries

Fault injection helps verify resilience, but requires:
- Explicit target dependency and scope.
- Start and end times.
- A kill switch to stop faults.
- Impact monitoring.
- Baseline and recovery checks.
- Saved simulation configuration for reproducibility.

An intentional fault-injection failure must not be reported as an unexpected environmental outage.

## 12. Flaky Tests and Analysis

### 12.1. What Is a Flaky Test?

A flaky test can yield varying outcomes across runs when code and objective are unchanged—typically due to uncontrolled time, environment, ordering, or state dependencies.

Common causes:
- Inappropriate fixed sleeps.
- Parallel runs with shared resources.
- Unstable networks.
- Race conditions.
- Leftover data.
- Clocks/timezones.
- Uncontrolled randomness.
- Test harness retries masking failures.
- Wrong UI selectors or state waits.
- Dependencies with quotas or rate limits.

### 12.2. Evidence-Based Analysis

When a test flakes:
1. Save every run and test run ID.
2. Compare builds, configs, and environments.
3. Compare timings, poll counts, and final states.
4. Inspect logs/traces/correlation IDs.
5. Check whether data and resources were shared.
6. Distinguish test harness bugs, dependency issues, and product bugs.
7. Build a controlled reproduction.
8. Fix the root cause and re-run across the necessary scope.

Do not simply increase timeouts or add retries without identifying the root cause.

### 12.3. Do Not Use Test Retries to Mask Flakiness

Some pipelines automatically re-run failing tests. While this can reduce disruption from transient infrastructure issues, reporting only Pass after a retry can cause teams to overlook intermittent defects.

Preserve:
- First-attempt result.
- Retry count.
- Per-attempt outcomes.
- Retry reason.
- Final outcome.
- Flaky classification rules.

A test that passes on its second run still has a first-run failure history that needs investigation.

## 13. Dependency Observability and Diagnostics

### 13.1. Correlation IDs

Attach an ID to test flows to link:
- Requests.
- Responses.
- Events.
- Worker jobs.
- Callbacks.
- Logs and traces.
- Test resources.

Never use correlation IDs as substitutes for authentication or authorization.

### 13.2. Timestamps and Clocks

Record timestamps in a consistent format—usually UTC for distributed logs. Measure elapsed time with monotonic clocks. Distinguish:
- Client send time.
- Server receive time.
- Worker processing time.
- Dependency response time.
- State persistence time.
- Test observation time.

Clock skew between machines can confuse log ordering. Correlation IDs and trace spans provide crucial context.

### 13.3. Logs, Metrics, and Traces

Useful details:
- Connect/read timeouts.
- Retry attempts.
- Retry reasons.
- Backoff durations.
- Sanitized dependency endpoints.
- Response class/status.
- Queue wait time.
- Processing duration.
- Circuit breaker state.
- Correlation ID.
- Resource reference.

Never log tokens, passwords, secrets, or sensitive payloads. Apply masking and appropriate access controls.

### 13.4. Final State on Timeout

On timeout, try to record the last observed state if querying is safe:
- Job still `PENDING`.
- Job `PROCESSING`.
- Job `FAILED`.
- Reference not found.
- Dependency unreachable.
- Indeterminate outcome.

Never infer that a timeout means the operation failed. For external side effects, reconcile before retrying or cleaning up.

## 14. Process for Designing Tests Without Arbitrary Fixed Waits

~~~mermaid
flowchart TD
    A["Identify behavior and dependencies"] --> B["Choose meaningful completion signal"]
    B --> C["Define timeout/deadline and budget"]
    C --> D["Design poll or event wait"]
    D --> E["Classify retryable errors"]
    E --> F["Control idempotency and side effects"]
    F --> G["Execute, observe, and save evidence"]
    G --> H{"Condition met within deadline?"}
    H -- "Yes" --> I["Assert business outcome"]
    H -- "No" --> J["Record timeout, final state, and classify"]
    I --> K["Clean up and verify restore"]
    J --> K
~~~

### Step 1. Identify Dependencies

List networks, services, queues, workers, databases, sandboxes, and dynamic resources required by the test.

### Step 2. Choose Completion Conditions

Select meaningful states, events, references, or outcomes. Avoid indirect signals that do not prove the behavior.

### Step 3. Determine Timeouts

Use contracts, SLAs, latency data, and total budget. Keep deadlines finite and leave sufficient time for cleanup.

### Step 4. Choose the Wait Mechanism

Prefer condition waits, polling, or event-driven synchronization. Use fixed waits only for explicit, justified reasons.

### Step 5. Design Retries

Define retryable errors, limits, backoff, jitter, idempotency, and reconciliation steps.

### Step 6. Execute and Observe

Record poll/retry counts, timestamps, correlation IDs, responses, and final state.

### Step 7. Conclude

Record Pass/Fail only with sufficient evidence; use Blocked or Inconclusive when dependencies or observations prevent a sound conclusion.

### Step 8. Clean Up

Clean up resources scoped to the test run, check side effects, and confirm the environment is unpolluted.

## 15. End-to-End Example: Waiting for an Order Confirmation Email

### 15.1. Objective

Verify that after an order is created successfully, a confirmation email is recorded in the email sandbox for the right recipient and order reference.

### 15.2. Unstable Approach

~~~text
place_order()
sleep(10000)
assert mailbox.has_email()
~~~

Problems:
- Could read an old email.
- Does not know which order the email belongs to.
- Waiting a full 10 seconds still does not prove it is the right email.
- If the email arrives early, the test wastes time.
- If the worker errors out, the report gives no reason.

### 15.3. Better Design

Setup:
- Use a dedicated test customer and recipient.
- Create correlation ID and order ID.
- Verify the email sandbox endpoint.
- Set timeout per test contract.
- Clean or filter messages by test run.

Execute:
1. Submit the order request.
2. Confirm the API returns an order reference.
3. Poll the sandbox mailbox by recipient and correlation/order reference.
4. When the email appears, assert subject, template version, and key data.
5. If a worker or provider reports a terminal error, stop and record state.

Pseudocode:

~~~text
order = place_order(request)
deadline = monotonic_now() + email_delivery_budget

while monotonic_now() < deadline:
    message = mailbox.find(
        recipient = test_recipient,
        correlation_id = order.correlation_id
    )

    if message exists:
        assert message.order_id == order.id
        assert message.template == "ORDER_CONFIRMATION"
        return pass

    sleep(min(poll_interval, remaining(deadline)))

fail_with_diagnostics(
    order_id = order.id,
    correlation_id = order.correlation_id,
    mailbox_observation = last_observation
)
~~~

### 15.4. Remaining Details to Verify

- Is the email sent once per contract, or could it be redelivered?
- What latency and quotas does the provider sandbox have?
- Does the worker retry?
- Can failed emails enter a dead-letter queue?
- Does the test clean up its own mailbox?
- Upon timeout, could an email arrive late after the test ends?

If emails arrive late, old runs can leave stale data. Namespace and clean up by correlation ID so subsequent tests do not misread them.

## 16. Example: Testing Timeouts and Retries Against External Services

### 16.1. Hypothetical Contract

An application calls an inventory service to reserve stock:
- Temporary connection errors may be retried up to configured limits.
- Validation errors must not be retried.
- Each reservation has a unique request ID.
- Retrying with the same request ID does not create duplicate reservations.
- If outcome is unknown after timeout, the system enters a state requiring reconciliation.

### 16.2. Test Cases

| Case | Scenario | Expected |
| --- | --- | --- |
| INV-01 | Immediate success response | One reservation created |
| INV-02 | First attempt connection reset, second succeeds | Retries per policy; one logical reservation |
| INV-03 | Validation error | No retry |
| INV-04 | Dependency continuously times out | Stops at limit; clear status |
| INV-05 | Request processed yet response lost | Retrying with same key creates no duplicate reservation |
| INV-06 | Dependency recovers after circuit opens | Probes per policy and recovers |

### 16.3. Evidence to Collect

- Request ID/idempotency key.
- Retry attempts and reasons.
- Duration of each attempt.
- Response/error class.
- Reservation reference.
- Final state.
- Business side-effect count.
- Circuit breaker state if applicable.

Do not check HTTP call count alone. Verify business outcomes to detect duplicates or abandoned reservations.

## 17. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using fixed sleeps everywhere | Slow or flaky | Wait on conditions with deadlines |
| Increasing timeouts on every Fail | Masks causes and slows suite | Collect latencies and diagnose |
| Polling an unrelated signal | Test continues before behavior finishes | Pick contract-level state/events |
| Polling without a deadline | Test hangs indefinitely | Use finite overall timeout |
| Giving each poll a full timeout | Total duration exceeds budget | Use shared deadline and remaining time |
| Retrying every error | Amplifies load, hides permanent bugs | Allowlist retryable errors |
| Retrying side effects with new keys | Creates duplicate transactions/resources | Use idempotency and reconciliation |
| Automatic test harness retries | Masks flakiness or duplicates data | Save every run and limit retries |
| Sharing mailboxes/queues | Misreads other tests' data | Use namespaces and correlation IDs |
| Confusing 202 with completion | Premature conclusions | Wait for terminal states |
| Ignoring eventual consistency | Reports false failures early | Define convergence windows per contract |
| Fixed sleeps for async workers | Load- and environment-dependent | Await, poll, or use sync points |
| Not saving final state on timeout | Hard to classify root cause | Record last observation and traces |
| Cleaning up before reconciling side effects | Loses trace of transactions/jobs | Reconcile first, clean up per workflow |
| Injecting faults in shared environments | Out-of-scope disruption | Controlled, approved fault injection |

## 18. Practice Exercise: Designing a Test for Background Reports

### Scenario

An application allows users to request large report exports. The API returns a job ID immediately upon acceptance. A worker reads data, builds a CSV file in object storage, and updates job status. Users can download the file when status is `COMPLETED`.

In CI:
- Workers can start slowly.
- Storage sandbox occasionally returns transient 503 errors.
- Jobs can take from a few seconds to tens of seconds.
- Status query API reads from a lagging replica.
- The test suite runs multiple jobs in parallel.

### Tasks

1. Identify which signal proves the job completed.
2. Design deadline-bounded polling for job status.
3. Distinguish `PROCESSING`, `COMPLETED`, and `FAILED` states.
4. Define overall timeout and per-step budgets.
5. Specify which storage errors are retryable and stopping conditions.
6. Define how to ensure retries do not create duplicate files or jobs.
7. Design namespaces for jobs, files, and correlation IDs.
8. Specify evidence to save if the deadline expires.
9. Define cleanup for files and jobs post-test.
10. Explain why waiting a fixed 15 seconds is insufficient to prove the report is ready.

### Suggested Analysis

**1. Completion Signal**

Job status is `COMPLETED` and the output reference exists; optionally verify file metadata/size or download and validate schema if within test scope.

**2. Polling**

- Submit request, receive job ID.
- Poll status by job ID.
- Stop on `COMPLETED` or `FAILED`.
- If deadline expires, record last status, poll count, timestamp, and correlation ID.
- Never poll indefinitely.

**3. Timeouts**

Use an overall deadline; allocate budgets to setup, worker processing, storage verification, and cleanup. Concrete values depend on contracts and CI environments.

**4. Storage Retries**

Retry transient errors per contract with capped counts and backoff. Never retry validation/auth errors. Honor `Retry-After` if required by the provider.

**5. Preventing Duplicates**

Use job request IDs/idempotency keys; namespace output paths by test run; verify one logical job and one output reference per contract.

**6. Parallel Isolation**

Use unique test run IDs, job IDs, and storage prefixes; never read files via shared names; clean up only prefixes owned by the test.

**7. Timeout Evidence**

Build ID, job ID, correlation ID, final state, poll count, per-poll timings, storage responses, worker logs/traces, and sanitized dependency status.

**8. Cleanup**

Reconcile jobs before deleting; stop or wait for workers; delete test outputs; remove job/metadata and verify no run-owned resources remain.

**9. Why Fixed Waits Are Insufficient**

After 15 seconds, the job might have finished at second 2, still be running at second 15, or have `FAILED` at second 3. Sleeping fails to distinguish these three states and provides no evidence of completion.

## 19. Knowledge Self-Check

**Question 1.** Why do fixed waits easily create flaky tests?

**Answer:** Because completion time varies with load, network, and dependencies; a fixed wait can be too short or wasteful when work finishes early.

**Question 2.** How do condition-based waits differ from fixed waits?

**Answer:** Condition-based waits check a meaningful signal and finish when the condition holds or a deadline expires; fixed waits simply pause for a set time and continue.

**Question 3.** Why does polling need a deadline?

**Answer:** So tests do not hang forever, to bound time budgets, and to produce diagnosable timeout results.

**Question 4.** Does a timeout prove an operation failed?

**Answer:** No. The request may have been processed while the response was lost or results have not synchronized yet. Query/reconcile state before retrying side-effectful operations.

**Question 5.** What are exponential backoff and jitter for?

**Answer:** Backoff increases wait intervals between retries; jitter spreads retry timestamps to prevent many clients from creating synchronized load spikes.

**Question 6.** When should you NOT retry?

**Answer:** For permanent errors like validation/authorization, or side-effectful operations with unknown status lacking idempotency or reconciliation procedures.

**Question 7.** Does an API returning 202 mean the job is done?

**Answer:** Not necessarily. 202 usually signifies acceptance; you must query status or wait for completion signals per contract.

**Question 8.** Why are correlation IDs useful?

**Answer:** They link requests, events, workers, callbacks, logs, and traces belonging to the same flow, aiding timeout and retry investigations.

**Question 9.** What risks can test harness retries introduce?

**Answer:** They can mask flaky behavior, duplicate side effects, or erase initial failure history if only the final outcome is kept.

**Question 10.** When can a fixed wait be acceptable?

**Answer:** When the wait interval is an explicit part of the requirement or timing check, no better signal exists, and scope is controlled. It should not replace checking observable completion conditions.

## 20. Summary

Networks and external resources expose tests to variable latency, state, load, quotas, lifecycles, and asynchrony. For stable tests:

- Fixed waits only wait for time to pass; they do not prove conditions occurred. Too short causes flakiness; too long slows suites.
- Condition-based waits/polling check meaningful signals and stop when conditions hold or deadlines expire.
- Timeouts must be distinguished across connect, response, operation, and overall test scopes; use an overall deadline to avoid wait stacking.
- Polling requires sensible intervals, terminal conditions, and last observations for diagnostics.
- Retries apply only to errors identified as transient, with bounds, backoff, and jitter where appropriate.
- Side-effectful operations require idempotency keys or reconciliation before retrying; timeouts do not imply an operation never occurred.
- For queues, workers, callbacks, and eventual consistency, wait on contract states or events instead of arbitrary sleeps.
- Sandboxes, mocks, fakes, and integration environments must be selected according to test level and risk.
- Fault injection requires explicit scope, duration, and recovery plans.
- Correlation IDs, timestamps, logs, metrics, and traces distinguish product defects, dependencies, networks, and test harnesses.
- When a test flakes, investigate the root cause and preserve per-attempt history; never use retries to mask problems.
- Cleanup must handle resources by owner/test run and verify final state.

**Practical Principle:** Wait for an observable condition, bound duration with a deadline, retry only when safe, and record final state when unmet. Reliable tests must know what they are waiting for, why they stop, and what evidence supports their conclusions.
