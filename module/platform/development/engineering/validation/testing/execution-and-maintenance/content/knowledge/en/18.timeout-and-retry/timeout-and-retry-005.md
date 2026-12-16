# Classifying Retryable Failures vs. Failures Requiring Immediate Investigation

Retries are part of test operations and error handling in CI/CD, yet retrying is not a cure for every failure. A request may fail because the network briefly blipped, a database is electing a new leader, or a service is overloaded; such cases may recover if retried after a pause. Conversely, requests with invalid data, missing permissions, incompatible schemas, or failing assertions will keep failing under the same conditions. Retrying those failures only wastes time and obscures root causes.

The retry decision should rest on three questions: **is the error likely to resolve on its own without changing inputs, is the operation safe to repeat, and does enough time/resource budget remain to retry?** If the outcome of the previous attempt is undetermined, reconcile state or apply idempotency before resending a write command.

This article presents how to classify transient, permanent, and ambiguous failures; build bounded retry policies; handle timeouts, backoff, and idempotency; distinguish application retries from test-runner retries; and gather evidence to decide between investigating immediately or retrying.

## 1. Retrying Is a Conditional Decision

Retrying means executing an operation again after the previous attempt failed. It helps when the error is temporary and the operation can be repeated safely.

A retry policy should specify at minimum:

- Which error types are eligible for retry.
- Which operation or transaction will be retried.
- Maximum number of attempts.
- Overall deadline and per-attempt timeout.
- Wait interval between attempts.
- How to handle undetermined outcomes from the prior attempt.
- Stop conditions and required evidence.
- Behavior when the task is cancelled or the thread is interrupted.

No single policy fits every dependency. Retrying a read query, retrying a write transaction, retrying a message consumer, and retrying an entire test suite carry different risks.

### 1.1. Three Preconditions Before Retrying

1. **Reason to believe the error is transient:** e.g., a connection reset during dependency restart or a time-bounded throttling signal from the server.
2. **Replay safety:** the operation produces no duplicate side effects, or idempotency/deduplication protects it.
3. **Remaining budget:** the next attempt can finish before the deadline without exhausting system resources.

If any of the three conditions is unmet, stop retrying and move to investigation, reconciliation, or returning the error to the caller.

### 1.2. Retries Do Not Replace Fixing Bugs

Retries can help a system weather a brief disruption. They cannot fix:

- Misconfigured endpoints.
- Expired credentials.
- Unapplied migrations.
- Deterministic bugs reproducing on every attempt.
- Deadlocks caused by transactions acquiring locks in inconsistent order.
- A consumer unable to process a poison message.
- A test assertion expecting wrong behavior.

If an error repeats with the same cause, shift from temporary recovery to diagnosis and repair.

## 2. Classify Failures Before Deciding

Failures can be divided into three main groups:

| Group | Characteristics | Action |
|---|---|---|
| Transient | External conditions likely to self-recover shortly. | Bounded retry if the operation is safe. |
| Permanent | Wrong input, permissions, config, or contract; retrying under identical conditions will not help. | Stop and investigate/fix the cause. |
| Ambiguous outcome | Unknown whether the previous operation was executed. | Reconcile state or retry using an idempotency key. |

Additionally, an **unknown** group exists when evidence is insufficient to conclude. Never default unknown errors to transient. Stop or apply a conservative policy, record evidence, and analyze further.

### 2.1. Distinguishing Technical and Business Errors

An HTTP 500 may stem from a transient dependency blip or an application bug. An HTTP 409 may be a business conflict or an optimistic lock conflict safe to retry after re-reading the version. A status code alone is insufficient to dictate policy.

Combine:

- Error code and response body per contract.
- Phase where the error occurred.
- Operation type: read, write, publish, commit, acknowledge.
- Dependency and its state.
- Transaction/operation ID.
- Idempotency support.
- Retry history and previous outcomes.

### 2.2. Classifying by Operation Phase

A request typically passes through several phases:

1. Resolve endpoint and open connection.
2. Send request or statement.
3. Server receives and processes.
4. Commit side effects.
5. Send response/acknowledgement.
6. Client receives and verifies result.

An error during connection setup before sending the request differs from an error after the server committed yet the response was lost. The very same `SocketTimeoutException` carries different implications depending on when it occurred.

## 3. Transient Failures: Recoverable Errors

Transient failures occur when error conditions are likely to clear without altering inputs or code. Retrying may be appropriate if bounded and backed by evidence.

### 3.1. Network and Connection

Examples eligible for policy-controlled retry:

- Connection reset during service restart.
- Connection refused during a brief deploy window, if the endpoint is verified correct.
- Temporary DNS resolution failure.
- Network timeout from packet loss or a transient blip.
- Connection pool leasing a connection already closed by the server, after the pool evicts the bad connection.

Distinguish temporary network faults from wrong DNS names, missing firewall rules, or certificate validation failures. Configuration errors typically do not clear on their own.

### 3.2. Service Overload and Throttling

Signals such as HTTP 429 or certain 503 responses indicate throttling or overload. If the response includes `Retry-After`, the client must honor that value within deadline and policy limits.

Never hammer an overloaded service continuously. Backoff, jitter, concurrency limits, and retry budgets reduce pressure on dependencies.

### 3.3. Database Concurrency

Some database errors allow retrying the entire transaction:

- Deadlock victim chosen for rollback by the database.
- Serialization failure from concurrent transactions.
- Certain lock timeouts if the contract permits waiting and retrying.

When a transaction rolls back completely and the operation is replayable, retrying the transaction from the start makes sense. Never re-run only the final SQL statement if earlier steps read stale state or caused external side effects.

### 3.4. Broker and Distributed Coordination

Recoverable examples:

- Consumer temporarily loses broker connection.
- Partition rebalance or leader election.
- Broker temporarily rejects publishes.
- Dependency restart while consumer is running.

Verify offset/acknowledgement and delivery semantics. Messages may be redelivered; consumers must implement idempotency or deduplication.

### 3.5. Transient Errors Can Still Signal Incidents

If retries succeed after several attempts, the operation finished yet the system still suffers from capacity, availability, or connection-pool issues. Track retry rates and first-attempt failures rather than looking only at final status.

## 4. Permanent Failures: Stop Retrying and Investigate

Permanent failures generally persist as long as inputs, permissions, and configuration stay unchanged.

### 4.1. Input and Validation

Examples:

- Request missing a required field.
- Malformed value or out-of-range input.
- Unsupported file format.
- SQL syntax error.
- Invalid JSON/schema.
- Business rule rejecting the operation.

Retrying the same payload will not change the outcome. Fix the data or contract.

### 4.2. Authentication and Authorization

Errors like 401/403, invalid credentials, expired tokens, or missing roles usually require refreshing credentials or fixing permissions. Never retry infinitely with identical credentials.

A token may temporarily expire during a refresh window, so retry only after verifying a supported refresh mechanism and bounding attempts. Never log tokens or secrets for diagnostics.

### 4.3. Configuration and Compatibility

Examples:

- Wrong hostname or port.
- Invalid TLS certificate.
- Unsupported database engine/version.
- Unapplied migration.
- Missing extension.
- Non-existent queue/topic due to misconfiguration.
- Wrong feature flag or environment variable.

These errors require configuration or environment fixes. Retries only delay detection.

### 4.4. Assertions and Contract Violations

In tests, assertion failures usually signal a need for investigation:

- Actual value mismatches expected.
- Resource not created per contract.
- Duplicated side effects.
- Changed response schema.
- UI displays wrong state.
- Test reads the wrong resource or uses a bad fixture.

Never automatically retry assertion failures as if they were network glitches. If timing or eventual consistency is suspected, the test must await an observable condition per contract and deadline; an assertion failing after the deadline remains a failure to analyze.

### 4.5. Poison Messages and Unprocessable Data

A message with a malformed payload, unsupported schema, or invariant violation may fail on every delivery. Unlimited retries block partitions/queues and build backlogs.

After bounded attempts, apply dead-lettering or quarantine per policy, retain the message ID and failure reason, and investigate. Never silently drop messages.

## 5. Ambiguous Outcomes: Unclear If the Previous Attempt Succeeded

This is the riskiest category for side-effecting operations. A client timeout does not prove the server did not execute the operation.

### 5.1. Timeout After Sending the Request

For example, a client sends a payment creation command, the server processes and commits it, and the response drops on the network. The client sees a timeout. Resending as a brand-new payment risks double charging.

Same applies to:

- Creating orders.
- Sending emails or notifications.
- Creating users.
- Transferring funds.
- Publishing events.
- Submitting jobs or export requests.

Before retrying, determine whether the operation committed.

### 5.2. Reconciling with an Operation ID

If the API returns an operation ID or resource ID, query state with that ID. If no response reached the client, look up the result using the submitted idempotency key per contract.

Reconciliation outcomes include:

- Already completed: return the existing result without repeating side effects.
- In progress: wait on the existing operation per deadline.
- Not received: resend with the same idempotency key if allowed by the API.
- Undetermined: stop and escalate to handling/reconciliation procedures.

### 5.3. Idempotency Keys

An idempotency key identifies a single business intent. When a client resends the same request with the same key, the server returns the recorded outcome or resumes handling the existing operation per contract.

Keys should be:

- Unique within the defined operation/client scope.
- Reused across retries of the same intent.
- Never reused for a new operation.
- Retained longer than the valid retry/reconciliation window.
- Bound to payload or request fingerprint to catch mismatched payload reuse.

Never generate a fresh key for each attempt of the same operation; doing so defeats deduplication.

### 5.4. Interpret "Exactly-Once" Carefully

In distributed systems, "exactly once" usually guarantees within a specific scope such as a transaction, broker processing, or idempotent effects. It does not automatically cover every external side effect.

Designs typically combine at-least-once delivery with idempotent consumers, unique constraints, outbox/inbox patterns, or deduplication records. Tests must verify end invariants—e.g., only one payment record or one notification intent—even when messages are redelivered.

## 6. Retry Decisions by Operation Type

The same transient error warrants different retry actions depending on operation semantics.

| Operation | Retry risk | Typical requirements |
|---|---|---|
| GET / read-only query | Increased load or stale reads | Retry transient errors with clear deadline and rate limits. |
| PUT replacing resource | Safe if semantics are idempotent | Verify same resource/version and preconditions. |
| DELETE | Final state idempotent, response may differ | Contract defines deleted-resource handling clearly. |
| POST creating resource | Can create duplicates | Idempotency key or operation ID reconciliation. |
| Database transaction | Partial side effects if external | Confirm rollback/commit; retry whole transaction. |
| Publish message | Duplicate publishes | Message ID/deduplication/outbox and idempotent consumers. |
| Acknowledge message | Lost or redelivered messages | Understand side-effect order and ack/offset commit. |
| UI action | Repeated clicks can double-submit | Check current state and server-side idempotency. |

HTTP methods hint at semantics, not absolute proof. A poorly designed GET endpoint can have side effects; a POST can cleanly support idempotency. Always rely on the actual contract.

## 7. Retrying at the Right Boundary

Retrying at the wrong layer can repeat operations multiple times or make state hard to reconcile.

### 7.1. Retry the Whole Transaction on Transaction Failure

If the database rolls back an entire transaction due to deadlock or serialization failure, re-run the transaction from the start with appropriate input and idempotency context. Do not rerun just the failing statement if prior reads became stale.

### 7.2. Retry Individual Steps Only When Independent

A workflow might create a record, publish an event, and update a projection. If the record committed, retrying the entire workflow creates duplicates. Retry at the incomplete stage or use a state machine/outbox to resume safely.

### 7.3. Avoid Nested Retries

If the HTTP client retries 3 times, the service retries dependencies 3 times, and the test runner retries scenarios 2 times, an operation can execute far more times than expected.

Designate one layer responsible for retrying each failure class. Other layers should propagate errors and metadata upward, unless lower-level retries are an explicit part of the contract.

### 7.4. Never Retry Test Setup Failures

If a database container is not ready, fixtures failed to load, or credentials are wrong, retrying individual assertions will not fix setup. Use preflight/readiness checks and classify setup failures separately to block dependent tests.

## 8. Attempt Limits, Retry Budgets, and Overall Deadlines

Attempt count and time are two separate constraints. A policy might allow few attempts while each request hangs too long, or allow many fast attempts that overload dependencies.

### 8.1. Bounding Attempt Counts

Specify whether `maxAttempts` includes the initial call or only retries. For example, `maxAttempts = 3` typically means at most three total executions: one initial attempt and two retries.

Avoid setting retry counts high just to turn CI green. Every attempt needs justification and bounds.

### 8.2. Overall Deadline

The deadline caps total time the operation may consume. It covers:

- Execution time of every attempt.
- Backoff between attempts.
- Reconciliation time if needed.
- Time needed for cancellation and evidence capture.

Each retry must use remaining time. Never grant a fresh full timeout per attempt if doing so blows past the SLA or job deadline.

### 8.3. Retry Budgets

A retry budget limits total retry volume toward a service or dependency within a time window—for instance, capping retried requests as a percentage of first-attempt requests.

When the budget depletes, surface the error to the caller or open a circuit breaker. This prevents a failing dependency from dragging the entire system into a retry storm.

### 8.4. Per-Attempt Timeout

Each attempt's timeout must be short enough to leave time for retries and cleanup. With a 20-second total deadline, do not let a single request hang for 20 seconds and still expect useful retries.

Distinguish connect timeouts, response/read timeouts, and operation deadlines. Each measures a different phase.

### 8.5. Decision Flow for a Retry Loop

The pseudocode below shows how the classifier, replay safety, and deadline are checked before starting the next attempt:

~~~text
deadline = monotonicNow() + totalBudget

for attempt from 1 to maxAttempts:
    remaining = deadline - monotonicNow()
    if remaining <= 0:
        stop with DEADLINE_EXCEEDED

    try:
        return execute(operation,
                       timeout = min(perAttemptTimeout, remaining))
    catch error:
        decision = classify(error, operationPhase, operationSemantics)
        if decision is not RETRY_SAFE:
            stop and report error with its classification
        if attempt == maxAttempts:
            stop with RETRY_EXHAUSTED

        delay = retryAfter(error) or fullJitter(backoff(attempt))
        remaining = deadline - monotonicNow()
        if delay >= remaining:
            stop with DEADLINE_EXCEEDED
        sleep(delay)  // cancellation or interruption stops the loop
~~~

This is a structural skeleton, not a complete classifier. Each dependency must define its own error codes, phases, and semantics; operations with undetermined outcomes must be reconciled or protected by idempotency before being marked `RETRY_SAFE`.

## 9. Backoff, Jitter, and Retry-After

If many clients retry at once, they can trigger a fresh load spike right as the service tries to recover.

### 9.1. Exponential Backoff

Exponential backoff increases wait intervals with attempt count, typically as:

delay = min(cap, base × 2^(attempt - 1))

For example, with a 200 ms base and a 3-second cap, waits grow through 200 ms, 400 ms, 800 ms, 1.6 seconds, then cap at 3 seconds.

Pick parameters based on latency, retry windows, and dependency capacity.

### 9.2. Jitter to Spread Out Retries

Adding random jitter prevents clients from retrying in lockstep. A common variant is full jitter:

actualDelay = random(0, calculatedBackoff)

Record actual delays for investigation and replay. When testing policies, inject a random source or fixed seed for deterministic tests.

### 9.3. Honoring Retry-After

HTTP responses may send `Retry-After` as integer seconds or an HTTP-date. Clients should honor this value when the endpoint contract calls for it.

If the server-requested wait exceeds remaining deadline time, stop and return an error rather than ignoring `Retry-After` to retry early. Never allow malformed `Retry-After` values to make a client wait indefinitely.

### 9.4. Never Use Backoff to Mask Permanent Errors

Backoff only adjusts retry timing. It does not turn an invalid request into a valid one. The classifier must run before computing delay.

## 10. Timeouts, Cancellation, and Interruption

A timeout should describe what expired and the operation's state at that time.

### 10.1. Timeout Types

| Timeout | Scope | Question |
|---|---|---|
| Connect timeout | Connection setup | Could a connection be opened? |
| Read/response timeout | Waiting for response data | Did the server reply in time? |
| Attempt timeout | One execution | How long can one attempt run? |
| Operation deadline | Entire workflow | By what timestamp must the operation finish? |
| Test timeout | One test case or suite | Has the test runner waited too long? |

Do not use one timeout number across all layers without understanding what each measures.

### 10.2. Use Monotonic Clocks for Elapsed Time

In-process, use monotonic clocks to compute deadlines and durations. Wall clocks can be synced or adjusted, making timestamp subtraction unreliable for timeouts.

When deadlines cross service boundaries, represent them per network contract or pass remaining budget; receivers convert that into a local monotonic deadline.

### 10.3. Cancellation Must Stop Retries

When a caller cancels an operation, a test times out, or a thread is interrupted, the retry loop must stop. Never keep firing background requests after the test has ended.

In Java, upon catching `InterruptedException`, restore the interrupt flag via `Thread.currentThread().interrupt()` and propagate the error or exit per contract. Never swallow interrupts and continue retrying.

### 10.4. Client Cancellation Does Not Guarantee Server Cancellation

The client stopping its wait does not mean the server stopped processing. For side-effecting operations, post-cancellation state reconciliation via operation ID or idempotency key may still be necessary.

## 11. Classification by Protocol and Dependency

The table below provides initial guidance. Specific error codes and semantics must come from each system's contract.

| Dependency / signal | Retryable when | Stop / investigate when |
|---|---|---|
| HTTP 429 | Valid `Retry-After` or clear throttling policy. | Input exceeds fixed quota or caller keeps over-sending. |
| HTTP 502/503/504 | Gateway/service shows transient signs and operation is replay-safe. | Sustained failure, bad route, or nonexistent dependency. |
| HTTP 400/422 | Only after fixing payload per validation results. | Keeping request unchanged. |
| HTTP 401/403 | After refreshing credentials or fixing permissions per policy. | Same credentials/permissions unchanged. |
| HTTP 404 | Contract states resource may appear with delay. | Wrong ID or resource never created. |
| HTTP 409 | Optimistic/concurrency conflict and state will be re-read before retrying. | Business conflict needing user or logic changes. |
| DNS/network | Temporary resolution/connect failure. | Wrong host, persistent NXDOMAIN, firewall, or bad route. |
| TLS | Only when valid rotation/refresh mechanism exists. | Untrusted certificate, hostname mismatch, or misconfiguration. |
| Database deadlock | Transaction rolled back and fully replayable. | Repeated deadlock from design or unsafe transaction. |
| Database constraint violation | Usually never retry with same input. | Unique/FK/check violation needing data or logic fix. |
| Broker rebalance/disconnect | Consumer/publisher can reconnect per protocol. | Poison message or unsupported schema. |
| Filesystem | Recoverable temporary lock/IO interruption. | Wrong path, permission denied, or disk full until resolved. |

Never classify solely by HTTP status code. For instance, 500 can be a temporary glitch or a permanent bug; 404 can be eventual visibility or a bad ID. Combine response code, internal error code, and operation state.

## 12. Circuit Breakers, Bulkheads, and Rate Limits

Retries handle isolated glitches. When a dependency fails persistently, mechanisms are needed to stop requests from piling onto it.

### 12.1. Circuit Breakers

A circuit breaker typically has three states:

- **Closed:** lets requests through and tracks failures.
- **Open:** blocks requests for a period once failures cross a threshold.
- **Half-open:** allows a few probe requests to check whether the dependency recovered.

Circuit breakers prevent hammering persistently failing dependencies. They do not replace retries and do not determine whether an operation is idempotent.

### 12.2. Bulkheads

Bulkheads limit how many tasks or connections can consume resources for one dependency. If one dependency slows down, it should not exhaust thread pools across the whole application.

### 12.3. Rate Limits and Concurrency Limits

Rate or concurrency limits keep load within capacity. Upon receiving 429, clients should slow down and obey `Retry-After` instead of accelerating retries.

### 12.4. Avoiding Retry Storms

Signs of a retry storm:

- Request rate rises while success rate falls.
- Retry attempts make up the bulk of traffic.
- Queue backlog and latency climb.
- Connection pools exhaust.
- Multiple services retry the same dependency simultaneously.
- Recovery lags even after the dependency comes back online.

Monitor retry budgets and circuit breaker states. If multiple layers retry, calculate the maximum compounded attempts per business operation.

## 13. Testing the Application's Retry Policy

Retry logic should be tested like a state machine with explicit inputs, decisions, and bounds.

### 13.1. Core Scenarios

- Single transient error then success: operation succeeds with exact attempt count.
- Permanent error: stops immediately without waiting for backoff.
- Continuous transient errors: stops at max attempts.
- Deadline expires before next attempt: no further requests sent.
- `Retry-After` exceeds remaining budget: stops.
- Thread interrupted: stops and preserves interrupt status.
- Caller cancellation: no new attempts after cancellation.
- Ambiguous write: uses same idempotency key or reconciles before retry.
- Duplicate response: final result creates no duplicate side effects.
- Retry classifier hits unknown exception: follows defined fail-safe behavior.

### 13.2. Using Fake Clocks and Fake Sleepers

Do not wait tens of real seconds to verify backoff. Inject clocks, sleepers, and random sources to assert:

- Delays compute accurately.
- Delays are capped.
- Jitter stays in range.
- Deadlines are checked before sleeping and before new attempts.
- Cancellation breaks the loop.

Fake clocks must pair with fake sleepers/schedulers. Swapping only the clock while still calling real `Thread.sleep` keeps tests slow.

### 13.3. Verifying Side-Effect Counts

For write operations, count actual resulting resources or side effects. A test can receive a final success response yet still create two records because the first attempt committed and its response dropped.

Assert return values, idempotency records, and final data invariants.

### 13.4. Testing the Classifier by Error Code

Use simulated exceptions or responses per category. Confirm the classifier does not retry validation/auth/config errors and retries only allowlisted transient failures.

Avoid matching exception message strings, as wording varies across runtimes and drivers. Prefer typed exceptions, protocol codes, or structured error fields.

## 14. Test-Runner Retries vs. Flaky Tests

Test-runner retries differ from application-level operation retries. A test runner re-executes the entire test method or scenario, potentially repeating all test side effects.

### 14.1. Do Not Treat Test-Runner Retries as Bug Fixes

If a test fails first and passes second, that is evidence of test flakiness or environmental instability. Record the first-attempt failure rather than reporting only a final Pass.

### 14.2. Retry Tests Only with Clear Purpose

Temporary retries may gather extra diagnostics or soften the impact of a known infrastructure glitch. Requirements:

- Preserve the initial failure.
- Record attempt number and retry reason.
- Ensure tests have isolated fixtures or idempotency.
- Never retry assertion/business failures as a default policy.
- Set count and duration limits.
- Track frequently retried tests to fix root causes.

### 14.3. Distinguishing Setup Failures from Product Failures

If a database isn't ready, a browser fails to start, or fixtures aren't created, mark it a setup/infrastructure failure. If dependencies are ready yet the API returns wrong results, that is a behavioral failure needing investigation.

Preflight and readiness checks help classify issues before test assertions execute.

### 14.4. Quarantines Require Owners and Expiry Dates

If a flaky test must be temporarily quarantined, record an owner, issue link, impact scope, exit criteria, and review date. Never let quarantine become a permanent state where regressions go unnoticed.

## 15. Evidence and Telemetry for Retries

Every attempt needs enough metadata to answer: what failed, where, why it retried, how much time remained, and what happened ultimately.

### 15.1. Logging per Operation and Attempt

Log relevant fields:

- Run ID, test ID, and operation ID.
- Dependency/service and operation type.
- Attempt number and max attempts.
- Error class, protocol status, and structured error code.
- Phase: connect, send, server processing, commit, response, or ack.
- Elapsed time and remaining deadline.
- Backoff delay and `Retry-After` source.
- Hashed/safe idempotency key identifier if needed.
- Circuit breaker / retry budget state.
- Reconciliation result and final outcome.

Never log credentials, tokens, raw payment data, or sensitive payloads.

### 15.2. Metrics to Track

- Request first-attempt success rate.
- Retry attempt rate.
- Success-after-retry rate.
- Retry exhaustion rate.
- Retry delay distribution.
- Timeout rate by dependency and phase.
- Circuit breaker open duration.
- Queue backlog and dead-letter count.
- Duplicate/deduplication count.
- Test first-attempt failure rate and test retry rate.

A high success-after-retry rate may indicate an unstable dependency, not necessarily a well-tuned policy.

### 15.3. Tracing Individual Attempts

Each attempt can be its own span while sharing the same operation/correlation ID. This reveals how many times a request was tried and which attempt had a lost commit/response.

If a retry generates a new operation ID, preserve a link to the original operation to avoid misdiagnosing it as separate business requests.

## 16. Decision Matrix: Retry or Investigate?

| Question | If Yes | If No |
|---|---|---|
| Is there evidence the error belongs to a defined transient group? | Proceed to next step. | Stop and classify/investigate. |
| Is the operation replay-safe or idempotent? | Proceed to next step. | Reconcile before resending. |
| Is it certain the prior attempt did not commit or rolled back? | Consider retrying. | Inspect operation ID/idempotency state. |
| Do attempts and deadline remain? | Proceed to next step. | Stop, record exhausted/deadline. |
| Will retrying stay within budget without creating dangerous load? | Retry with backoff/jitter. | Stop, return error or open circuit breaker. |
| Are unusual outcomes repeating? | Record evidence and open investigation. | Monitor final outcome. |

### 16.1. Decision Examples

**Example A: GET hits connection reset before sending request**

Endpoint verified, request has no side effects, deadline and retry budget remain. Safe to retry with backoff.

**Example B: Order-creation POST times out after server may have committed**

Do not send a new POST with a new key. Query operation via idempotency key or resource ID; if resending, use the same key per contract.

**Example C: HTTP 422 from invalid field**

Stop retrying. Preserve request ID and validation details; fix payload or test expectations.

**Example D: Database reports serialization failure**

If the transaction rolled back, input data is valid, and the whole transaction is replay-safe, retry the full transaction within bounds.

**Example E: Assertion fails after waiting full deadline**

Do not retry the assertion. Capture final response, trace, version, fixture, and environment manifest, then investigate behavior.

## 17. Operational Workflow When Failures Occur

A consistent triage workflow prevents gut-feel retries.

1. **Preserve initial evidence:** exception, status, redacted response body, request/operation ID, and timestamp.
2. **Identify phase:** error occurred before sending, during processing, after commit, or receiving response/ack.
3. **Classify:** transient, permanent, ambiguous, or unknown.
4. **Check operation semantics:** read/write, transaction boundaries, idempotency, and side effects.
5. **Reconcile if needed:** query status by operation ID, idempotency key, or event ID.
6. **Check budgets:** attempts, deadline, retry budget, `Retry-After`, and circuit breaker.
7. **Execute or stop:** retry at the proper boundary or escalate to investigation.
8. **Record outcome:** success, exhausted, permanent failure, ambiguous outcome, or cancelled.
9. **Create follow-up:** if first-attempt failures repeat, open a defect/incident or fix the test.

### 17.1. When Must You Investigate Immediately?

Stop automatic retries and investigate when:

- There is risk of duplicate payments/orders/notifications.
- Commit outcome is unknown without idempotency/lookup support.
- Validation, authorization, or schema contracts fail.
- Certificates, endpoints, or permissions are wrong.
- Assertions fail after meeting contract wait conditions.
- The same message keeps failing and threatens to become poison.
- Retry rate spikes or circuit breakers open.
- Signs of data corruption, duplicate side effects, or lost events appear.

### 17.2. When Can Controlled Retries Continue?

Retries can proceed when:

- The error is on the approved transient list.
- The operation is proven replay-safe or idempotent.
- Attempts and deadline remain.
- Backoff/jitter and server `Retry-After` are honored.
- Retry budget remains.
- Evidence for every attempt is retained.

## 18. Operational Checklist and Verification Matrix

### Before enabling retries

- [ ] Transient/permanent/ambiguous/unknown taxonomy exists.
- [ ] Classifier relies on structured errors, phase, and operation context.
- [ ] Read/write/transaction/message semantics are defined.
- [ ] Write operations have idempotency or reconciliation workflows.
- [ ] Max attempts, per-attempt timeout, and total deadline are set.
- [ ] Backoff has a cap and jitter.
- [ ] `Retry-After` is handled per contract.
- [ ] Retry budgets and circuit breakers are configured where needed.
- [ ] No unintended overlapping retry layers exist.

### During retries

- [ ] Every attempt carries operation/correlation ID and attempt number.
- [ ] Same business intent reuses the same idempotency key.
- [ ] Permanent failures are not retried.
- [ ] No new attempts start after cancellation or interrupt.
- [ ] Remaining deadline is propagated and checked.
- [ ] Server throttling is respected.
- [ ] Side effects and duplicates are monitored.

### After retries

- [ ] First-attempt failure is preserved.
- [ ] Final outcome is cleanly classified.
- [ ] Retry exhaustion and timeouts have evidence.
- [ ] Ambiguous operations are reconciled or escalated to investigation.
- [ ] Retry rate and success-after-retry are tracked.
- [ ] Test-runner retries do not mask assertion failures.
- [ ] Flaky tests have owners and remediation plans.
- [ ] Incidents/defects are opened when errors repeat or impact data.

## Conclusion

Classifying failures before retrying protects data integrity and reduces system load. Transient failures may be retried when operations are replay-safe and budget remains; permanent failures require fixing inputs, permissions, configuration, or code; ambiguous outcomes require reconciliation via operation IDs or idempotency keys before resending side-effecting actions.

A sound retry policy combines an explicit classifier, attempt caps, an overall deadline, jittered backoff, respect for `Retry-After`, and cancellation-triggered termination. In test operations, runner retries should only aid flakiness diagnosis while preserving initial failures. When every attempt has its own logs, traces, and outcome, teams can distinguish transient recovery from failures needing immediate investigation and keep CI/CD trustworthy.
