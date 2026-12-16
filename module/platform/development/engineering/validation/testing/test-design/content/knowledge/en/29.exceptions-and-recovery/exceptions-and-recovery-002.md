# Designing Input Errors, Business Errors, and Dependency Errors

In **VALIDATION_TESTING_TEST_DESIGN**, successful testing is not just checking the happy path. A system must reject invalid data, protect business rules, and handle dependency failures without corrupting state. If every failure turns into a generic message, the team cannot easily tell whether to fix the request, change state, retry, or investigate infrastructure.

Input errors can usually be fixed by sending a valid request. Business errors result from an operation that is disallowed in the current state. Dependency errors arise when an external system or infrastructure component fails to respond. These three groups differ in response format, retryability, and side-effect expectations.

This lesson guides you in turning these error categories into test cases with initial state, trigger conditions, expected errors, post-error data state, and permitted side effects. Topics include error classification, error contracts, exception mapping, retryability, timeouts, circuit breakers, fault injection, partial failures, compensation, and recovery testing.

## 1. Distinguishing the three main error categories

| Error category | Origin | Example | Typical appropriate action |
|---|---|---|---|
| Input error (input/validation) | Request or data violates schema or valid domain | Missing required field, wrong type, negative quantity | Reject and specify the field/rule |
| Business error (business/domain) | Structurally valid request, but operation is disallowed | Cancel a shipped order, exceed limit | Reject per business rules |
| Dependency error | Service or infrastructure the system depends on fails | Database unavailable, provider timeout | Conditional retry, fallback, circuit breaker, or temporary error |

Classifying by cause helps determine:
- Should the client be asked to fix the request?
- Could a retry produce a different outcome?
- Has the system already executed any side effects?
- Is rollback or compensation needed?
- Should the error be returned to the user, kept in a queue, or escalated to operations?

Do not classify based solely on exception class. A database error could be a duplicate key caused by business data, a transient connection failure, or a schema mismatch. Tests must verify how adapters and services interpret the underlying cause.

## 2. Separating syntax, schema, and input semantics

Input errors have multiple layers:

1. **Syntax:** unparseable body, malformed JSON, improperly formatted date.
2. **Schema:** missing field, wrong type, unsupported enum, forbidden extra field.
3. **Value domain:** negative quantity, overly long string, out-of-range date.
4. **Cross-field relationships:** start time not before end time, currency incompatible with amount.
5. **Contextual semantics:** product ID does not belong to current tenant, shipping address cannot be used with selected method.

Tests should identify which layer is responsible. The parser may reject malformed JSON before the validator runs. A domain validator may check multi-field rules. Authorization may check resource access permissions. Do not lump all cases into "invalid request" if the client needs to know different ways to fix them.

### Illustrative input matrix

| Input | Error layer | Expected |
|---|---|---|
| Body is not valid JSON | Syntax | Reject parse; do not invoke business service |
| Missing customerId | Schema | Required field error |
| quantity is a string instead of a number | Schema/type | Data type error |
| quantity = -1 | Value domain | Range error |
| startAt >= endAt | Cross-field relationship | Time-interval rule error |
| product does not belong to tenant | Semantics/permission | Reject per security and business policy |

For each field, apply equivalence partitioning and boundary values: empty, missing, null, minimum value, just below boundary, at boundary, just above boundary, maximum value, and unusual formats.

## 3. Distinguishing input validation from business rule rejection

A request may be completely valid structurally yet the operation is still not allowed.

Examples:
- Order cancellation request has a valid order ID, but the order has already been delivered.
- Withdrawal request has a positive amount, but available balance is insufficient.
- Order request has a valid product, but the product has been discontinued.
- Password change request matches schema, but current password is incorrect.

These are business outcomes, not necessarily technical errors. Tests must verify:
- Stable business error code.
- Explanatory information sufficient for the client to decide next steps.
- Data state is not altered outside policy.
- No unauthorized side effects are emitted.
- A similar request can succeed when business conditions change.

For example, when balance is insufficient, the test does not only assert the INSUFFICIENT_FUNDS error, but also reads back the balance and transaction history to verify there is no partial debit.

## 4. Dependency errors are not synonymous with business errors

Dependency failures occur when the system cannot complete a step because another component does not respond or returns an error. Examples:
- Database loses connection.
- Payment provider returns 503 or times out.
- Identity provider is unavailable.
- Object storage refuses connection.
- Message broker fails to accept publish.
- DNS or TLS handshake fails.

A dependency error does not prove the business operation failed completely. A timeout calling a payment provider may happen after the provider already captured the funds, with the response failing to return. In that case, a blind retry could create a second charge.

Tests must distinguish:
- Definitely has not sent the request.
- Request has not reached the dependency.
- Dependency received the request, but has not processed it.
- Dependency processed the request, but the response was lost.
- Dependency returned an explicit rejection.

These are distinct states with different expected recovery behaviors.

## 5. Designing a stable error contract

An error contract describes how the system represents errors to callers. A good contract typically includes:

- Stable error code, independent of internal exception classes.
- Error type or category.
- Safe, understandable message.
- Related field or resource, if applicable.
- Correlation/request ID for tracing.
- Retryable flag or retry guidance, if appropriate.
- Structured validation details.

Example response:

~~~json
{
  "error": {
    "code": "ORDER_CANNOT_BE_CANCELLED",
    "category": "BUSINESS_RULE",
    "message": "Delivered orders cannot be cancelled.",
    "requestId": "req-7f21",
    "retryable": false
  }
}
~~~

This is an illustrative example. Field names and formats must follow the actual API contract.

Tests should assert the error code, category, field path, and committed properties. Avoid asserting exact full message wording if messages may be edited or localized. Do not expose stack traces, SQL, internal hostnames, tokens, or sensitive data in public responses.

## 6. Mapping exceptions at the right boundary

Internal exceptions should be translated into appropriate outcomes at the application boundary:

~~~text
HTTP/controller boundary:
  request parse error       -> input error response
  domain rule violation     -> business error response
  dependency unavailable    -> temporary service error response
  unexpected defect         -> generic internal error response

Message consumer boundary:
  invalid permanent event   -> reject or DLQ
  transient dependency      -> retry/NACK
  duplicate already applied -> acknowledge as duplicate
  unexpected defect         -> bounded retry, then quarantine/DLQ
~~~

HTTP statuses such as 400, 409, 422, 502, 503, or 504 are only common examples; choose statuses according to the API contract and semantics. Tests must check the system's actual mapping rather than imposing one universal status table on every application.

In a message consumer, there is no HTTP response to a caller. Outcomes may be ACK, NACK, retry, buffer, or DLQ. Each branch must be tested separately.

## 7. Checking against internal information leaks

When an error occurs, the system must provide enough information for the caller to act without disclosing sensitive contents.

Response/log tests should verify:
- No public stack traces.
- No SQL statements or connection strings.
- No access tokens, secrets, or passwords.
- No unnecessary personal data exposed.
- Request ID or correlation ID is present.
- Internal logs contain error category and technical cause sufficient for investigation.
- Logs do not record full sensitive payloads without justification.

Do not mechanically assert that a response contains no technical keywords at all. Clearly define which fields are sensitive and which information is permitted to be public.

## 8. Classifying errors by retryability

Not every error should be retried.

| Type | Example | Default retry |
|---|---|---|
| Input invalid | Schema mismatch, negative amount | No |
| Business rejection | Insufficient stock, cancelled order | No, unless conditions change and client initiates a new operation |
| Dependency transient | Connection reset, 503, deadlock | Possibly, bounded |
| Dependency permanent | Wrong credential, non-existent endpoint | Do not loop indefinitely |
| Outcome unknown | Timeout after sending payment request | Requires lookup/idempotency before retrying |
| Internal defect | Null dereference, code invariant violated | Do not retry indefinitely; record and investigate |

Retryability depends on both cause and timing of failure. For example, a timeout before sending a request may be safe to retry. A timeout after the provider received the request may require status lookup or an idempotency key.

Tests should verify both the retry decision and the side-effect count—not just assert that an exception is thrown.

## 9. Testing retries with limits and backoff

A retry policy must state:
- List of retryable errors.
- Maximum number of attempts.
- Wait interval between attempts.
- Fixed or exponential backoff.
- Whether jitter is used.
- Maximum total duration.
- Behavior after the final attempt.

Example pseudocode:

~~~text
attempt request
if transient failure and attempts remain:
  schedule retry using backoff
else:
  return final failure or move message to DLQ
~~~

Tests must cover:
- First attempt fails, second succeeds.
- All attempts fail.
- Permanent error on first attempt.
- Retry budget exhausted.
- Cancellation occurring while waiting to retry.
- Multiple simultaneous failing requests do not cause a retry storm.

Use a fake clock or scheduler to verify retry timing without waiting in real time. Assert call count, scheduled intervals, and final state.

## 10. Timeouts and unknown outcomes

A timeout only indicates that the caller did not receive a response within the time limit. It does not prove the dependency did not execute the operation.

For read operations, retries are generally less risky if the request has no side effects. For writes or payments, determine:
- Could the request have reached the server?
- Could the provider have committed?
- Is there an idempotency key?
- Is there a status lookup endpoint?
- Is there a reconciliation process?

### Timeout matrix

| Timeout point | What may have happened | How to test |
|---|---|---|
| Before sending | Dependency has not received request | Retry per policy |
| During sending, unknown if server received | Outcome unknown | Use stable key or lookup |
| Server committed, response lost | Side effect already occurred | Retry must not create a second operation |
| Client receives response after deadline | Caller already timed out | Handle late response per contract |

Tests must simulate these failure points separately. A mock that simply throws TimeoutException is not enough if it does not represent whether the provider already received the request.

## 11. Idempotency when retrying write operations

Idempotency ensures that resending the same logical operation does not create duplicate business effects. Common mechanisms:
- Idempotency key stable per operation.
- Unique constraint on the key within a defined scope.
- Storing request fingerprint or payload hash.
- Storing operation state and outcome.
- Returning the previous result when the same key and payload are resent.
- Rejecting with conflict when the same key is sent with a different payload.

Test:
1. Send request with key K and payload P.
2. Simulate timeout after the provider has processed it.
3. Resend key K and payload P.
4. Verify only one transaction was created and the same result is returned.
5. Send key K with payload P2.
6. Verify conflict is returned per contract and old data is not overwritten.

The idempotency key must stay stable across retries. Generating a new key for each attempt defeats duplicate protection.

## 12. Circuit breaker and open/closed states

A circuit breaker prevents the system from continuing to call a dependency that is failing repeatedly. A common model has three states:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: failure threshold reached
    Open --> HalfOpen: recovery timeout elapsed
    HalfOpen --> Closed: probe succeeds
    HalfOpen --> Open: probe fails
~~~

- **Closed:** requests are allowed through; failures are recorded.
- **Open:** requests fail fast during the cooldown period.
- **Half-open:** allows a limited number of probes to evaluate whether the dependency has recovered.

Tests must verify:
- Below the failure threshold, the breaker remains closed.
- At threshold, the breaker opens per configuration.
- When open, the dependency is not called further.
- Before cooldown expires, probes are not permitted if specified by contract.
- After cooldown expires, probes are permitted.
- Successful probe closes the breaker.
- Failed probe re-opens the breaker.
- Concurrent requests do not exceed the allowed probe count.

Do not use real sleep to wait out cooldown. Inject a clock or scheduler and verify transitions in virtual time.

## 13. Bulkheads and resource limits

Bulkheads isolate resources so that a slow dependency does not exhaust threads, connections, or queues across the whole system.

Tests can verify:
- Concurrent requests to a dependency do not exceed the limit.
- When the pool is full, new requests are rejected or queued per policy.
- Dependency A hanging does not stop Dependency B from serving.
- Resources are released after timeout/cancellation.
- An error does not leak connections or semaphore permits.

When testing concurrency, use a latch/barrier to hold in-flight requests and observe limits. Do not rely on arbitrary wait durations.

## 14. Fallbacks and degraded mode

Fallbacks provide alternative behavior when a dependency fails, for example:
- Returning stale cached data.
- Using the most recently computed result.
- Allowing operations in read-only mode.
- Enqueuing requests for later processing.
- Returning a "processing" status rather than pretending success.

Tests must verify:
- Fallback is used only for defined errors.
- Old data is marked stale if required.
- Stale results are not returned as fresh data.
- Side effects are not silently skipped.
- When the dependency recovers, backlogged data is synchronized properly.

Do not fall back on every error. For example, authorization or validation errors should not be masked by a successful cache hit.

## 15. Testing partial failures

A workflow may complete several steps and then fail at a later step.

Order creation example:
1. Save Order.
2. Reserve inventory.
3. Create Payment Intent.
4. Emit OrderCreated event.

If step 3 fails after reserving stock, the system must roll back or release the reservation per contract. If step 4 fails after the database committed, an outbox can ensure the event is eventually delivered.

Tests must determine:
- Which steps committed.
- Which side effects occurred.
- Which step failed.
- Whether the entire workflow or only the failed step can be retried.
- What compensation is required.
- What the final workflow state is.

Do not assert only that the API returned an error. Read back Order, Reservation, PaymentIntent, and Outbox to verify there is no partial state violating the contract.

## 16. Transaction rollback vs. compensation

Rollback undoes changes within the same database transaction. Compensation is a new business operation intended to offset a side effect that already occurred in another system.

Examples:
- A database transaction writing order and order lines fails midway: rollback can erase all uncommitted changes.
- Payment provider already captured funds, then the inventory service reports out of stock: the provider's transaction cannot be rolled back from the local database; a refund/void process is required.

Tests must distinguish:
- Atomic rollback within a single transaction.
- Compensation across multiple services.
- Compensation failing and requiring retry/reconciliation.

Do not call compensation a rollback if external side effects have already been committed.

## 17. Sagas and compensation testing

A saga breaks a distributed workflow into steps with corresponding compensating actions.

Example:

~~~text
CreateOrder
  -> ReserveInventory
  -> AuthorizePayment
  -> ConfirmOrder

If AuthorizePayment fails:
  -> ReleaseInventory
  -> MarkOrderPaymentFailed
~~~

Saga tests should include:
- All steps succeed.
- Each step fails individually.
- Timeout with unknown outcome.
- Compensation succeeds.
- Compensation fails transiently then succeeds on retry.
- Compensation fails permanently and transitions to an investigation state.
- Duplicate messages arrive while the saga is running.
- Saga restarts from checkpoint.

Assertions should inspect saga state, completed steps, executed compensations, side-effect counts, and final state of each aggregate. A saga may end in NEEDS_RECONCILIATION; tests should not assume every failure can immediately self-heal.

## 18. Designing fault injection

Fault injection actively induces an error at a boundary to test system response. You can inject:
- Connection refused.
- Connection reset.
- Timeout before/after server commit.
- HTTP 429/500/502/503/504.
- Database deadlock or serialization conflict.
- Disk full or object storage unavailable.
- Broker publish failure.
- Malformed message.
- Dependency returning missing or wrong-schema response.

Each fault must specify its exact location and timing. For example, "payment timeout" is too vague; distinguish timeout before the provider receives the request from a lost response after capture.

### Fault injection matrix

| Fault | Injection point | Expected |
|---|---|---|
| Connection refused | Before request | Bounded retry or return unavailable |
| 503 | Provider responded with temporary error | Retry per policy |
| 401/credential invalid | Provider returns auth error | Do not retry indefinitely; report configuration error |
| Timeout after commit | Response lost | Lookup/idempotency; do not charge twice |
| DB deadlock | Transaction | Retry transaction per policy |
| Invalid response schema | Adapter receives response | Do not treat as success; classify error |
| Broker unavailable | Publish event | Outbox retains event for re-sending if design supports it |

## 19. Testing database deadlocks and serialization failures

Deadlocks and serialization conflicts are usually transient errors where the entire transaction can be retried. However, retries must be bounded and must not repeat external side effects outside the database.

Tests should:
- Create two transactions accessing resources in a controlled conflicting order.
- Verify one transaction is aborted per engine/policy.
- Retry the failed transaction with the latest data.
- Verify invariants after both workflows finish.
- Verify external calls are not unintentionally repeated.

Do not rely on scheduler luck. Use two independent connections and a barrier to create deterministic contention. Explicitly note the database engine and isolation level because semantics may differ.

## 20. Testing dependency errors with invalid responses

A dependency may respond with HTTP 200 yet return a wrong-schema payload, missing fields, or invalid values. This is still an integration failure.

Examples of a payment provider returning:
- Missing transaction ID.
- Amount or currency mismatching the request.
- Status not in supported enum.
- Response containing another transaction's payment ID.
- Unparseable body.

Adapter tests should verify:
- Invalid responses are not treated as success.
- PAID state is not recorded without valid evidence.
- Error is classified as an integration/protocol error.
- Correlation ID is present for investigation.
- Retry occurs only if permitted by contract; schema errors usually do not resolve on their own.

## 21. Testing cancellation and timeout propagation

When a caller cancels a request or a deadline expires, the system must propagate cancellation to stoppable work. Otherwise, background tasks may continue running and produce side effects after the caller already timed out.

Test:
- Caller cancels before dependency is called.
- Cancellation while request is waiting.
- Dependency ignores cancellation and returns late.
- Worker continues after timeout.
- Resource cleanup after cancellation.

Expected results must state whether the operation is allowed to complete after cancellation. For payments or data writes, client-side cancellation does not mean the server-side transaction was cancelled. Status lookup or idempotency is needed if the outcome is unknown.

## 22. Testing errors in message consumers

Consumers usually need to classify errors to decide ACK, retry, or DLQ:

| Error | Common behavior |
|---|---|
| Unparseable payload | Reject/DLQ |
| Unsupported event schema | DLQ or quarantine |
| Business rule rejection | ACK after recording result if no retry needed |
| Transient dependency | NACK/retry |
| Duplicate already processed | ACK as duplicate |
| Sequence gap | Buffer/retry/recovery per policy |
| Unexpected bug | Bounded retry then quarantine/DLQ and alert |

Tests must verify whether messages are ACKed too early. If a consumer ACKs an event before persisting the result or recording processing evidence, messages can be lost on process crash.

For business rejections, deciding between ACK and DLQ depends on intent: if rejection is a normal business outcome, DLQ may add noise. If an invalid event requires investigation, quarantine is more appropriate.

## 23. Checking post-error state and side effects

Each error test should have three assertion layers:

1. **Error assertion:** error code, category, retryability, and metadata.
2. **State assertion:** records, aggregates, transactions, or workflows after failure.
3. **Side-effect assertion:** how many times emails, charges, events, reservations, files, or external requests occurred.

For example, when a payment provider times out after capture:
- Error: unknown outcome or pending reconciliation, not returning a false success.
- State: payment intent marked UNKNOWN/PENDING_CONFIRMATION per contract.
- Side effect: only one idempotency key/charge; no second payment created.

If you assert only a timeout exception, the test may miss cases where funds were charged twice.

## 24. Using test doubles and real dependencies in the right places

Unit tests can use stubs to return predefined errors:
- PaymentGatewayStub returns 503.
- InventoryStub returns timeout.
- ClockStub controls deadlines.

However, integration tests are required for real semantics:
- HTTP client timeout/cancellation.
- Database transactions and deadlocks.
- Broker ACK/NACK and redelivery.
- Circuit breaker integration.
- Outbox publisher.

Do not mock every layer and conclude the system recovers. Test doubles only simulate defined behavior; they do not prove real adapters, transactions, or brokers operate correctly.

When using fake dependencies, document their limitations and add boundary tests where fakes do not cover real behavior.

## 25. Building Given–When–Then test cases

An error test template should include:

- Given: initial data, state, dependencies, and configuration.
- When: operation and fault injection point.
- Then: error contract, final state, side effects, and recovery.

Example:

~~~text
Test ID: PAY-DEP-TIMEOUT-004

Given:
  Order is PENDING_PAYMENT.
  Payment provider accepts the request and commits capture.
  The response is lost before reaching the application.

When:
  The application reaches its request timeout.
  The client retries with the same idempotency key.

Then:
  Only one provider capture exists.
  The application resolves the existing payment result.
  The order is not charged twice.
  The request has a traceable correlation ID.
~~~

This example tests an unknown outcome. It differs from testing an explicit provider payment decline.

## 26. Comprehensive test matrix for Order workflow

Suppose order creation involves validating the request, checking stock, saving the order, calling the payment provider, and emitting an event.

| ID | Condition | Expected error/result | State/side effects to verify |
|---|---|---|---|
| E1 | Missing customer ID | INPUT_REQUIRED_FIELD | No order created |
| E2 | Negative quantity | INPUT_OUT_OF_RANGE | No inventory reserved |
| E3 | Delivered order but cancellation requested | ORDER_CANNOT_BE_CANCELLED | State unchanged |
| E4 | Insufficient stock | INSUFFICIENT_STOCK | No reservation created |
| E5 | Database unavailable before commit | DEPENDENCY_UNAVAILABLE | No partially committed order |
| E6 | Payment provider returns declined | PAYMENT_DECLINED | Order does not become PAID |
| E7 | Payment timeout after capture | PAYMENT_OUTCOME_UNKNOWN | Retry does not charge a second time |
| E8 | Broker publish fails after commit | EVENT_PUBLISH_PENDING | Outbox retains event to resend |
| E9 | Notification provider 503 | NOTIFICATION_TEMPORARILY_UNAVAILABLE | Retry per policy, no duplicate order |
| E10 | Unexpected bug in consumer | INTERNAL_PROCESSING_ERROR | Bounded retry then DLQ/alert |

Error codes in the table are examples. Replace with your system's contract and specify exact HTTP status or ACK/NACK at the right boundary.

## 27. Testing recovery after dependency restoration

Recovery testing does not stop at the moment of failure. It must prove the system returns to normal operation after the dependency recovers.

Example:
1. Provider unavailable.
2. Request is queued or returns temporary error per contract.
3. Provider recovers.
4. Retry or worker resumes processing.
5. Final state is updated.
6. No duplicate side effects are created.
7. Backlog is processed and no requests are lost.

Tests should verify:
- Circuit breaker transitions half-open/closed properly.
- Retry queue drains.
- Outbox/DLQ is processed according to procedure.
- No stale request overwrites a newer state.
- Idempotency remains valid after restart.

Recovery must check both correctness and observability: do operators know the backlog, errors, and items needing intervention?

## 28. Verifying fallbacks do not mask errors

Fallbacks can keep a service running, but can also mask serious bugs if misused.

Tests should verify:
- Fallback triggers only on permitted dependency failures.
- Validation/business rejections do not trigger fallback.
- Cached data includes an updated timestamp.
- Fallback does not return sensitive data or wrong tenant data.
- Write operations are not reported as succeeded when only cached.
- When the dependency recovers, data is synchronized or reconciled.

For example, stale inventory cache may be used for display, but should not serve as final proof to confirm stock reservation if exact quantities are required.

## 29. Testing invalid data and error precedence

A single request may simultaneously violate multiple rules. The contract must specify:
- Return the first error in validation order?
- Return a list of all independent errors?
- Do security rules take priority to hide non-existent resource details?
- Fail fast on parse error?

For example, a request both missing customer ID and having a negative amount. If the API returns multiple validation errors, tests verify both fields. If the contract stops at the first parse error, tests verify the domain service is not called.

Do not rely on error order unless the contract guarantees it. Assert sets of error codes or error fields when order is not significant.

## 30. Checking that error mapping preserves cause

When an adapter converts a provider error into an internal error, it must preserve enough context for handling:
- Error category.
- Provider code if permitted to store.
- Retryability.
- Request/correlation ID.
- Dependency name or operation.
- Outcome known/unknown.

Do not expose internal details to the caller. Technical causes can be stored in controlled logs while returning a stable external error code.

Tests should verify:
- Provider declined errors are not mapped to dependency unavailable.
- Timeouts are not mapped to business rejections.
- Credential errors are not retried like network errors.
- Database duplicate keys are mapped to conflict or an appropriate domain result.
- Unknown exceptions are mapped to a safe generic error with a trace.

## 31. Testing logging, metrics, and traces for errors

A system may return the right error response yet lack diagnosability. For critical failures, verify:
- Request ID/correlation ID flows across services.
- Dependency operation is recorded.
- Retry attempts and final outcomes have metrics.
- Circuit breaker state transitions have metrics.
- DLQ count and backlog are observable.
- Logs contain error category and appropriate internal stack traces.
- Secrets or sensitive payloads are not logged.

Do not test logs by matching brittle full prose sentences. Prefer structured fields or a test recorder.

## 32. Avoiding anti-patterns in error testing

1. **Returning 500 for every exception.** Callers cannot distinguish request, business, and dependency errors.
2. **Retrying every error.** Invalid requests or bad credentials are repeated uselessly.
3. **Retrying write operations with a new key.** Can create duplicate side effects.
4. **Treating timeout as definite failure.** Provider may have committed.
5. **Asserting only the exception.** Misses partially committed data.
6. **Mocking every dependency.** Does not test real adapters, transactions, or brokers.
7. **Using sleep to test retry/circuit breaker.** Tests become flaky and slow.
8. **Unbounded retries.** Can cause retry storms.
9. **Falling back on authorization errors.** Can bypass access control.
10. **Not testing compensation.** Executed side effects go uncompensated.
11. **DLQ lacking metadata.** Impossible to investigate or replay.
12. **Response containing stack traces/secrets.** Leaks internal information.
13. **Mapping all provider errors to a single code.** Loses classification and handling ability.
14. **Not testing dependency recovery.** System can stay stuck after an outage.
15. **Tests not checking side effects.** Emails, charges, or events may be duplicated.

## 33. Error and recovery test design checklist

- [ ] Distinguish syntax, schema, value domain, and semantic errors.
- [ ] Distinguish input validation from business rule rejection.
- [ ] Classify dependency failures into transient, permanent, and unknown outcome.
- [ ] Error contract has stable codes, categories, and appropriate metadata.
- [ ] Exceptions are mapped at the right boundary.
- [ ] Responses do not leak stack traces, secrets, or sensitive data.
- [ ] Retryability and retry budgets are defined.
- [ ] Backoff, jitter, and timeouts are tested using virtual time.
- [ ] Post-side-effect timeouts have idempotency or reconciliation.
- [ ] Circuit breaker transitions and probes are verified.
- [ ] Bulkheads limit resources and release after errors.
- [ ] Fallbacks apply only to permitted cases.
- [ ] Partial failures are tested at each commit/side-effect point.
- [ ] Rollback is distinguished from compensation.
- [ ] Saga compensation and post-restart recovery are tested.
- [ ] Consumers classify ACK, retry, buffer, and DLQ.
- [ ] Post-error state is read back through appropriate observation points.
- [ ] Side effects are counted and not repeated outside the contract.
- [ ] Dependency recovery and backlog draining work properly.
- [ ] Logs/metrics/traces are sufficient for investigation without leaking secrets.

## 34. Practice exercise

A ticket booking service executes the following steps:
1. Validate request and passenger details.
2. Check available seats.
3. Hold seats for a limited duration.
4. Call the payment provider.
5. Confirm ticket and publish TicketIssued event.
6. Send confirmation email.

Design tests for the following scenarios:

- Request missing passenger name or having malformed email.
- Tickets sold out when the request arrives.
- Seat already held by another request.
- Payment provider explicitly declines.
- Payment provider times out before receiving request.
- Payment provider times out after capture.
- Database fails after holding seat but before confirming ticket.
- Broker fails to accept event after ticket has committed.
- Email provider returns 503 several times then recovers.
- Compensation to release the seat fails.

For each scenario, document:
- Error category and cause.
- Error code/category or ACK/NACK.
- Whether to retry, how many times, and which key is used.
- Reservation, payment, and ticket state after failure.
- Side effects that occurred and allowed count.
- Required compensation or reconciliation.
- Condition for the workflow to be considered fully recovered.

**Self-assessment criteria:** Errors are classified accurately; error contract is stable; retries apply only to appropriate errors; timeouts do not cause duplicate operations; partial failures do not leave states violating invariants; compensation is retryable; tests verify state, side effects, and recovery capability.

Test design for exceptions must specify both what the system rejects and what the system must preserve after rejection. By accurately classifying input errors, business errors, and dependency errors—and testing retries, rollbacks, compensation, and recovery at real boundaries—the test suite proves the system fails gracefully and can safely return to operation.
