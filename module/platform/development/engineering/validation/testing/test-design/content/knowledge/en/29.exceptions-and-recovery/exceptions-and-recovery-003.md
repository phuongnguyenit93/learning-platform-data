# Timeout, Retry, Fallback, and Outcomes When Retries Are Exhausted

In **VALIDATION_TESTING_TEST_DESIGN**, operations depending on networks, databases, message brokers, or external services may fail to complete within the expected time. A request may be slow, lose its response, receive a temporary error, or fail repeatedly. The system needs clear timeout, retry, and fallback policies to handle these situations while protecting data and business contracts.

Timeout defines how long an operation is allowed to wait. Retry determines whether to try again after a failure, how many times, and how long to wait between attempts. Fallback defines the alternative behavior when the primary operation is unavailable or has failed. When retries are exhausted, the system must produce an understandable, testable terminal outcome—such as returning an error, transitioning to a pending state, sending a message to a dead-letter queue, or triggering a compensation process.

These mechanisms can make failures worse if poorly designed. Retrying a non-idempotent operation can create duplicate transactions; a client-side timeout does not mean the server stopped processing; a fallback may return stale data or drop important functionality. Therefore, tests must verify returned results, data state, side effects, and execution timelines.

After this lesson, learners will be able to:

- Distinguish timeout, deadline, retry, fallback, and terminal outcome.
- Determine which error types are retryable and which must stop immediately.
- Design retry limits, backoff, jitter, and retry budgets.
- Verify idempotency when clients or workers resend requests.
- Distinguish timeouts across client, gateway, application, database, and queue layers.
- Verify that fallbacks return results conforming to the contract and permitted data freshness.
- Define behavior upon retry exhaustion: final error, pending, dead letter, or compensation.
- Design deterministic tests for timeouts and retries using clocks, schedulers, and simulated dependencies.
- Verify no duplicate side effects, lost data, or ambiguous states occur.
- Collect evidence and trace from recovery policies to test cases.

## 1. What problems do timeout, retry, and fallback solve?

A distributed system cannot assume every call will succeed. Services can be slow, networks can drop, workers can stop, or responses can be lost after effects have already occurred.

### Timeout

A timeout is a wait time limit for an operation or part of a workflow. When the limit is exceeded, the caller stops waiting and handles the situation according to policy.

A timeout does not prove the server-side operation was cancelled. The request may have been processed and committed, with the response arriving late or getting lost.

### Retry

Retry means repeating an operation after an error considered likely to be transient. Retrying is only useful when a subsequent attempt has a chance of succeeding and resending does not cause incorrect side effects.

### Fallback

Fallback is alternative behavior when the primary operation cannot complete:

- Using the most recent cached data.
- Returning a business-approved default value.
- Switching to a backup provider.
- Reducing functionality while preserving the main flow.
- Recording the request for asynchronous processing.
- Returning a handleable error to the user.

Fallback does not always mean returning success. For financial actions or critical data mutations, safe rejection may be the right fallback.

### Outcomes when retries are exhausted

When the retry limit is reached, the system must stop retrying and transition to a defined outcome:

- Return a final error to the caller.
- Save state as PENDING_RETRY or MANUAL_REVIEW.
- Move the message to a dead-letter queue.
- Trigger compensation if the workflow executed partially.
- Record the failure and emit an alert.

Requests must not be left in an undefined state or continue retrying endlessly beyond budget.

## 2. Distinguishing timeout, deadline, and processing time

A request may traverse multiple layers. Each layer has its own timeout, and they must be coordinated to prevent a step from continuing after the caller has given up.

### Types of timeouts

| Type | Meaning | Example |
|---|---|---|
| Connect timeout | Maximum time to establish a connection | Opening a connection to a payment gateway |
| Read/response timeout | Time waiting for response data | Waiting for an API response |
| Request timeout | Total time limit for a single request | Order creation API must finish within 5 seconds |
| Database query timeout | Time limit for a single query | Reporting query |
| Queue visibility/processing timeout | Time a message is held or processed before redelivery | Consumer fails to acknowledge |
| Job timeout | Time limit for a background task | Generating a report |
| Overall deadline | Final cutoff for the entire workflow | Completing checkout within a time window |

### Timeout is not synonymous with deadline

A timeout usually applies to one specific operation. A deadline is the final point in time by which the entire workflow must complete. If each dependency has its own timeout, total time can exceed the deadline unless remaining time budget is propagated.

Example:

~~~text
overall deadline = 5 seconds

inventory call budget = 2 seconds
payment call budget = 2 seconds
notification call budget = remaining time only
~~~

After inventory consumes 1.8 seconds, payment should not receive another full 2 seconds if only 3.2 seconds remain on the overall deadline.

### Testing deadline propagation across layers

Tests should verify:

- The caller propagates the deadline or remaining budget.
- Dependencies do not receive time exceeding the budget.
- Retries do not reset the overall deadline.
- Once the deadline expires, no new operations are started.
- Timeout results map according to the contract.

### Using a monotonic clock for durations

Measure wait durations using a monotonic clock so system clock changes do not produce negative or incorrect durations. Wall-clock time is suitable for recording business timestamps; monotonic time is suitable for measuring elapsed duration.

## 3. Classifying retryable errors

Not every error should be retried. Rules must be based on error type, transience, idempotency, and the dependency's contract.

### Usually retryable errors

Examples:

- Temporary connection reset.
- Transient DNS or network failure.
- Service returns overload or unavailable code per contract.
- Rate limit returns retry-after.
- Deadlock or serialization conflict where the entire transaction can be retried.
- Timeout when outcome is unknown and the operation has a safe idempotency mechanism.

### Errors that usually should not be retried automatically

Examples:

- Request fails schema validation or misses required fields.
- Lack of access permissions.
- Value outside business domain.
- Resource does not exist and there is no eventual-creation rule.
- Explicit business rule rejection.
- Wrong or expired credentials without a refresh mechanism.

Retrying these errors usually just repeats the same result and increases load.

### Errors with unknown outcome

A tricky case is when the caller times out after the server already committed but the response was lost. The caller does not know whether the operation occurred.

For operations with side effects, you need:

- Stable idempotency key or request ID.
- Outcome lookup by key.
- Retry protocol capable of returning the previously recorded result.
- Invariants preventing duplicate effects.

Do not retry a payment, refund, or order creation command with a new key simply because the caller did not receive a response.

### Retry decision table

| Result | Retry? | Condition |
|---|---|---|
| Network reset before sending request | Possibly | Deadline and retry budget remain |
| Timeout after sending request | Conditional | Idempotency or outcome verification exists |
| HTTP 429 | Per contract | Respect Retry-After and budget |
| HTTP 503 | Usually yes | Transient error, bounded |
| HTTP 400 due to bad data | No | Fix input before resending |
| HTTP 401 due to expired token | Conditional | Token refresh succeeds and request is safe |
| HTTP 403 | Usually no | Do not retry when permissions have not changed |
| Business rule declined | No | Business conditions must change |
| Conflict/version mismatch | Conditional | Re-read state and recompute operation |

Status codes alone are insufficient to decide. Use error codes and semantics from the API contract; a 500 code may represent either a permanent or transient failure depending on the service.

## 4. Retry limits and counting attempts

A retry policy must clearly define the number of attempts. Some systems use `maxAttempts` including the initial call; others use `maxRetries` counting only repeat calls.

### Distinguishing attempts and retries

Examples:

- `maxAttempts = 3`: maximum of three total calls, including the first one.
- `maxRetries = 3`: one initial call plus up to three retries, totaling four calls.

Do not use these two names interchangeably in configuration or documentation.

### Counting table

| Configuration | Initial call | Retries | Total attempts |
|---|---:|---:|---:|
| maxAttempts = 1 | 1 | 0 | 1 |
| maxAttempts = 2 | 1 | 1 | 2 |
| maxAttempts = 3 | 1 | 2 | 3 |
| maxRetries = 3 | 1 | 3 | 4 |

### Boundary tests for retry limits

With `maxAttempts = 3`:

- Succeeds on first try: only one attempt.
- Succeeds on second attempt: two attempts.
- Succeeds on third attempt: three attempts.
- Fails all three attempts: stop and return terminal outcome.
- There must be no fourth attempt.

### Checking for off-by-one errors

Tests must verify the exact call count, especially where configuration names might cause confusion. Record actual call counts and retry counts separately in evidence.

### Retry budget

Beyond per-request limits, systems may cap total retries per service, tenant, or time window. A retry budget prevents many concurrent retrying requests from creating a retry storm.

Tests can verify:

- While budget remains, requests retry per policy.
- When budget is exhausted, requests fall back or fail terminally.
- One overloaded tenant does not exhaust another tenant's budget if policy requires isolation.
- Budget resets or refills on the proper schedule.

## 5. Backoff, exponential backoff, and jitter

Retrying immediately can overload an already struggling service even further. Backoff increases the wait interval between attempts.

### Fixed delay

Each retry waits the same interval:

~~~text
attempt 1 -> fail
wait 500 ms
attempt 2 -> fail
wait 500 ms
attempt 3
~~~

Fixed delay is simple, but multiple clients may synchronize retries at the exact same moment.

### Exponential backoff

Wait intervals grow exponentially:

\[
delay_n = min(maxDelay,\ baseDelay \times 2^{n-1})
\]

Example with `baseDelay = 200 ms` and `maxDelay = 2,000 ms`:

| Wait # | Delay |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 2,000 ms |

### Jitter

Jitter adds randomness to delays so multiple clients do not retry simultaneously. Full jitter can be used:

\[
delay_n = random(0,\ min(maxDelay,\ baseDelay \times 2^{n-1}))
\]

Tests should verify that delays fall within the allowed range, without demanding an exact value when jitter is random.

### Retry-After

If a dependency returns `Retry-After`, the client may need to honor it per contract. Tests should verify:

- Seconds or HTTP-date values are parsed correctly.
- Retries do not occur earlier than the limit if forbidden by contract.
- Delays still fit within the overall deadline and retry budget.
- Excessively large values are handled per policy without blocking workers indefinitely.

### Testing backoff without slowing down tests

Use a fake clock or simulated scheduler to observe retry timestamps. There is no need to sleep for real seconds in unit tests. For integration tests, use appropriate real-time bounds and state the objective clearly.

## 6. Idempotency and side effects during retries

Idempotency ensures that resending the same request does not create unexpected additional business effects.

### Payment example

Client sends:

~~~text
POST /payments
Idempotency-Key: PAY-ORDER-42
amount = 195000
~~~

The server may have created the payment while the response was lost. The client retries with the same key. Expected:

- No second payment is created.
- The recorded outcome or processing status is returned per contract.
- Funds are not captured twice.
- Same key with a different payload is handled per conflict policy.

### Required tests

- Same key, same payload, sequential duplicate requests.
- Same key, same payload, concurrent duplicate requests.
- Same key, different payload.
- Different key, same business operation.
- Retry after timeout when the first attempt committed.
- Retry after failure before side effects occurred.
- Key expired or evicted from store per TTL.

### Key scoping

Keys may be scoped by user, merchant, tenant, or endpoint. Tests must verify that two entities cannot accidentally share a namespace or access each other's idempotency results.

### Do not assume operations are naturally idempotent

Reads generally do not create business side effects, though they still consume resources. Order creation, email sending, capture, refund, and message publishing require dedicated idempotency or deduplication design.

## 7. Fallback: choosing the right alternative behavior

Fallbacks must be specified by contract. A fallback that succeeds technically but returns wrong or misleading data is still a defect.

### Fallback types

| Type | Behavior | Example |
|---|---|---|
| Cached/stale response | Return most recent data | Read profile page |
| Default value | Return an acceptable default | Optional display setting |
| Secondary provider | Switch to backup dependency | Routing provider |
| Reduced functionality | Disable non-essential parts | Hide recommendations when recommender fails |
| Deferred processing | Record for later processing | Enqueue request |
| Safe rejection | Reject instead of producing unsafe results | Do not confirm payment when status is unknown |

### Fallback conditions

Define:

- Which errors trigger the fallback.
- Whether retries must run first.
- Maximum permitted age of fallback data.
- Whether a degraded/stale label is required.
- Whether fallback applies to all users or tenants.
- How the system returns to the primary path upon dependency recovery.

### Stale data fallback

If returning stale cached data:

- Verify the timestamp/version of the data.
- Do not return data past the freshness limit.
- Distinguish stale data from fresh data.
- Do not use stale data for financial or access-control decisions unless policy permits.

### Fallback to another provider

Check:

- Backup provider receives the properly normalized request.
- Do not duplicate side effects if the first provider already processed it and only the response was lost.
- Results map to the same contract.
- Backup provider does not exceed data or permission boundaries.
- Record which provider actually handled the request for investigation.

### Unsafe fallback

For instance, if it is unknown whether a payment succeeded, automatically creating a new payment on a second provider could double-charge. A safe expected behavior might be holding `PENDING_RECONCILIATION`, querying the transaction, or routing to manual review.

## 8. Outcomes when retries are exhausted

Retry exhaustion is a business branch that must be specified, not merely the final exception thrown.

### Terminal failure

Return a final error to the caller:

- Stable error code.
- Actionable message.
- Correlation ID for lookup.
- Do not allow the request to keep retrying silently outside policy.
- Do not leak stack traces or secrets.

### Pending or deferred

Some workflows accept recording the request for later processing:

- `PENDING` or `RETRY_SCHEDULED` status.
- `NextAttemptAt` stored.
- Retry count and error category recorded.
- Client receives a lookup code or operation ID.
- Worker continues processing under a separate budget.

### Dead-letter queue

Messages that cannot be processed after allowed delivery attempts can move to a dead-letter queue:

- Retain payload or safe reference.
- Retain error and delivery count.
- Retain correlation ID and timestamp.
- Do not continue an infinite retry loop.
- Provide a redrive or manual handling process.

### Compensation

If the workflow executed partially, the system may need to compensate:

- Cancel reservations.
- Undo temporary states.
- Create refund or compensation records.
- Mark `MANUAL_REVIEW` if automatic compensation is impossible.

Compensation does not necessarily restore the exact initial state; it creates a new business action to bring the system to a consistent state.

### Post-exhaustion invariants

Depending on the workflow, verify:

- No duplicate side effects.
- Status is not reported as succeeded before confirmation.
- Requests needing later processing are not lost.
- Retry count does not exceed limits.
- Message or operation has a clear terminal state.
- Data can be reconciled or handled manually.

## 9. Coordinating circuit breakers and retries

A circuit breaker prevents continuous calls to a failing dependency. It typically has these states:

- CLOSED: allows requests through.
- OPEN: blocks calls for a period of time.
- HALF_OPEN: allows a number of probes to check recovery.

### Do not retry when the circuit is OPEN

If the breaker is OPEN, the retry loop should not continue calling the blocked dependency. Expected behavior may be fallback or failing fast per contract.

### State transition tests

- Enough errors or threshold reached opens the breaker.
- While OPEN, requests do not call the dependency.
- After reset time, transitions to HALF_OPEN.
- Successful probe closes the breaker.
- Failed probe re-opens the breaker.

### Preventing retry storms

Retries and circuit breakers must coordinate:

- Low retry limit with a budget.
- Backoff and jitter.
- Breaker opens when dependency is unhealthy.
- Bulkhead or concurrency limits if needed.
- Deadlines respected end-to-end.

Tests should verify total dependency calls and wait durations, not just the final result.

## 10. Example: calling a payment gateway with timeout and retry

Suppose the policy is:

- Overall deadline is 4 seconds.
- Maximum 3 attempts, including the initial one.
- Retry only transient network errors and HTTP 503.
- Use the same idempotency key for every attempt.
- Backoff is 200 ms then 400 ms, with jitter within configured bounds.
- If attempts are exhausted without determining outcome, status is `PENDING_RECONCILIATION`.
- Do not create a new payment with a different key.

### Test succeeding on the second attempt

| Attempt | Result | Behavior |
|---:|---|---|
| 1 | Network reset | Retried |
| 2 | CAPTURED | Stop retrying and confirm outcome |

Expected:

- Two attempts.
- Same idempotency key.
- Payment created/captured only once.
- Order transitions according to `CAPTURED`.

### Test exhausting attempts

| Attempt | Result | Behavior |
|---:|---|---|
| 1 | HTTP 503 | Retry |
| 2 | Timeout | Retry if deadline remains |
| 3 | HTTP 503 | Stop |

Expected:

- No fourth attempt.
- Operation recorded as `PENDING_RECONCILIATION` if outcome is unknown.
- Correlation ID and attempt details present.
- No payment created with a new key.
- Subsequent lookup or reconciliation mechanism exists.

### Test timeout after provider processed

1. Provider records payment as succeeded.
2. Response is delayed past client timeout.
3. Client resends with the same key.
4. Provider returns the recorded result.

Expected:

- Only one payment.
- Client receives the saved result.
- No second capture.
- Timeline shows the first attempt timed out while the side effect occurred.

## 11. Example: read data fallback

Suppose a profile page API can use cache when the profile service is temporarily unavailable.

Policy:

- Cache is considered fresh for 5 minutes.
- Data from 5 to 30 minutes old may be returned with `STALE` status.
- Data older than 30 minutes must not be used.
- If no valid data exists, return a temporary error.

### Test table

| Cache age | Dependency | Expected |
|---|---|---|
| 2 minutes | Up | Return fresh data via primary path or cache policy |
| 2 minutes | Down | May return fresh cache |
| 10 minutes | Down | Return cache with `STALE` status |
| 31 minutes | Down | Do not return data; temporary error |
| No cache | Down | Temporary error |
| 10 minutes | Back up | Refresh and return fresh data per policy |

Tests must control the clock and verify cache timestamp/version—not just HTTP 200.

## 12. Deterministic test design for timeouts and retries

Timeout tests should not depend on machine load or long sleeps when time can be controlled.

### Fake clock

Use a fake clock to test deadlines, expirations, and backoff. Document whether wall-clock or monotonic clock is being substituted.

### Fake scheduler

A fake scheduler enables verifying:

- When retries are scheduled.
- Number of tasks created.
- Whether tasks are cancelled when deadline expires.
- Retries do not execute after terminal state.

### Fake dependency

A simulated dependency can return a sequence of outcomes:

~~~text
responses = [
    NETWORK_RESET,
    HTTP_503,
    CAPTURED
]
~~~

Tests verify call order, count, and arguments. For timeouts after side effects, the fake must simulate "processed but response lost", rather than merely throwing a timeout before doing anything.

### Controlling concurrency

Use barriers or latches to:

- Start two requests together.
- Hold the first request's response.
- Send a retry before the first request finishes.
- Verify idempotency and deduplication.

### Do not use fixed sleeps as a clock

Sleeps make tests slow and flaky. Use fake clocks/schedulers for unit tests; integration tests should only use real time when verifying real stack timeouts, with appropriate bounds.

## 13. Test matrix for timeout, retry, fallback, and exhaustion

A test suite must cover the success path, transient errors, permanent errors, and unknown states.

| Category | Scenario | Expected |
|---|---|---|
| Timeout | Connect timeout | Handle per policy; no side effects if unsent |
| Timeout | Response timeout after server commit | Idempotent lookup/retry; no duplicate created |
| Retry | Succeeds on first attempt | One attempt |
| Retry | Succeeds on last allowed attempt | Stops at exact limit |
| Retry | Permanent error | No retry |
| Retry | Retry budget exhausted | Fallback or terminal outcome |
| Backoff | Delay increases per policy | Retry schedule within bounds |
| Jitter | Random delay | Within allowed range |
| Fallback | Fresh cache | Return cache per contract |
| Fallback | Stale-expired cache | Do not return unsafe data |
| Exhaustion | Attempts exhausted, definite failure | Return final error or failed state |
| Exhaustion | Attempts exhausted, unknown outcome | Pending/reconciliation per policy |
| Circuit breaker | Breaker OPEN | Dependency not called |
| Recovery | Dependency recovers | Probe and return to primary path |

### Attempt limit boundary tests

With `maxAttempts = 3`, include cases for:

- Succeeds on attempt 1.
- Succeeds on attempt 2.
- Succeeds on attempt 3.
- Fails on all 3 attempts.
- Deadline expires before next attempt.
- Retry budget runs out before `maxAttempts`.

### Time boundary tests

If timeout is 2 seconds:

- Response just before deadline.
- Response exactly at deadline per comparison rule.
- Response just after deadline.
- Overall deadline expires while waiting during backoff.
- Dependency returns `Retry-After` longer than remaining time.

Exact-boundary rules must be defined by contract—for example, whether a response is accepted if completed strictly before the deadline or before or at the deadline.

## 14. Triage when retries or fallbacks yield unexpected results

When a test fails, preserve sufficient data to distinguish policy bugs from timing issues.

### Information to retain

- Request and payload.
- Idempotency key.
- Overall deadline and per-layer timeouts.
- MaxAttempts/maxRetries.
- Attempt number and error per attempt.
- Backoff, jitter, and Retry-After.
- Clock source and timeline.
- Dependency response.
- Circuit breaker state.
- Fallback source and data age.
- Final state, side effects, and correlation ID.

### Failure classification

- Retried a permanent error.
- Failed to retry a transient error per policy.
- Retried past the limit.
- Retried after the deadline expired.
- Created duplicate side effects.
- Fallback used overly stale data.
- Exhausted attempts without reaching a terminal state.
- Client reported timeout while server continued uncontrolled side effects.
- Circuit breaker failed to block calls.

### Reproduction

Prefer fake clocks, fake schedulers, and fake dependencies to reconstruct response sequences. For failures occurring only in distributed environments, save traces and timelines from the original failure, then recreate a similar schedule in integration tests.

## 15. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Retrying every exception | Repeats permanent errors and increases load | Classify transient/permanent/unknown |
| Confusing maxAttempts and maxRetries | Off-by-one errors | Explicitly state whether first call counts toward limit |
| Retrying immediately | Retry storm | Backoff, jitter, and budget |
| Giving each retry a fresh full timeout | Exceeds overall deadline | Propagate remaining deadline |
| Changing idempotency key on retry | Creates duplicate side effects | Keep key stable for the same operation |
| Assuming timeout means server cancelled | Retry creates second transaction | Handle unknown outcomes and lookup by key |
| Always falling back to cache | Returns overly stale or unauthorized data | Set clear freshness and scope |
| Exhausting attempts with no terminal state | Hung or lost requests | Record final error, pending, or dead-letter |
| Retrying even when breaker is OPEN | Overloads failing dependency | Coordinate retry with circuit breaker |
| Testing only the response | Misses side effects and final state | Inspect database, events, and dependency calls |
| Using long sleeps in unit tests | Slow and flaky tests | Fake clock/scheduler |
| Not logging individual attempts | Hard to tell if first attempt processed | Record timeline and outcome of each attempt |

## 16. Retry/fallback specification and test case templates

### Retry policy template

| Field | Content |
|---|---|
| Policy ID | Policy identifier |
| Target operation | Protected operation |
| Timeout/deadline | Per-layer timeouts and overall deadline |
| Retryable errors | Errors permitted to retry |
| Non-retryable errors | Errors that must stop |
| Max attempts/retries | Unambiguous counting definition |
| Backoff | Fixed or exponential |
| Jitter | Algorithm and bounds |
| Retry budget | Budget per request/service/tenant |
| Idempotency | Key, scope, TTL, and deduplication |
| Fallback | Trigger conditions and alternative output |
| Exhaustion outcome | Final error, pending, DLQ, or compensation |
| Observability | Attempts, correlation ID, metrics, and logs |

### Test case template

~~~text
Test ID:
Policy ID:
Requirement / Risk ID:
Operation:

Initial state:
Input:
Idempotency key:

Timeout:
- Connect:
- Read:
- Overall deadline:

Retry policy:
- Retryable errors:
- Non-retryable errors:
- Max attempts:
- Backoff:
- Jitter:
- Retry budget:

Dependency response sequence:
1.
2.
3.

Expected interactions:
- Attempt count:
- Arguments:
- Delay/schedule:
- Calls that must not occur:

Fallback:
- Trigger:
- Source:
- Freshness:
- Expected result:

Exhaustion outcome:
- Final status:
- Error/operation ID:
- Pending/DLQ/compensation:

State assertions:
Side-effect assertions:
Evidence:
~~~

### Example traceability matrix

| Requirement / Risk | Test ID | Policy | Evidence |
|---|---|---|---|
| RULE-PAY-01: Do not create duplicate payment | TC-RETRY-PAY-01 | Retry with same idempotency key | Payment record count, attempt log |
| RULE-RETRY-02: Do not retry validation errors | TC-RETRY-VALIDATION-01 | Permanent error | Dependency call count = 1 |
| RULE-FALLBACK-01: Cache within freshness limit | TC-FALLBACK-CACHE-01 | Fresh/stale cutoff | Cache version, age, and response |
| RULE-EXHAUST-01: Exhausted attempts go to reconciliation | TC-EXHAUST-PAY-01 | MaxAttempts = 3 | Operation state, correlation ID |
| RULE-CB-01: OPEN breaker blocks dependency | TC-CB-OPEN-01 | Circuit breaker | Dependency call count and breaker state |

IDs are illustrative examples. Projects must link to actively managed policies, requirements, and risks.

## 17. Test design workflow for timeout, retry, and fallback

1. **Identify the operation:** record dependencies, side effects, and criticality.
2. **Set deadlines:** define per-layer timeouts and overall budget.
3. **Classify errors:** transient, permanent, and unknown outcome.
4. **Define retries:** attempts/retries, backoff, jitter, and retry budget.
5. **Protect side effects:** choose idempotency keys, deduplication, or reconciliation.
6. **Specify fallback:** trigger conditions, alternative data, and freshness.
7. **Specify exhaustion:** final error, pending, DLQ, or compensation.
8. **Design deterministic tests:** fake clocks, schedulers, dependencies, and barriers.
9. **Verify outcomes:** response, state, call count, and side effects.
10. **Collect evidence:** timeline, attempt logs, correlation ID, and dependency responses.
11. **Trace:** link Policy ID, Requirement ID, Risk ID, and Test ID.

## 18. Pre-completion checklist

- [ ] Per-layer timeouts and overall deadline are distinguished.
- [ ] Appropriate clock is used to measure duration.
- [ ] Retryable and non-retryable errors are defined.
- [ ] Unknown outcome after timeout is clearly handled.
- [ ] MaxAttempts or maxRetries counting is unambiguous.
- [ ] Tests cover succeeding on first and last permitted attempts.
- [ ] No attempts exceed the limit.
- [ ] Backoff, jitter, and Retry-After are tested.
- [ ] Retry budget is verified if used by the system.
- [ ] Idempotency key remains stable across retries.
- [ ] No duplicate side effects created when responses are lost.
- [ ] Fallbacks have clear trigger conditions and freshness bounds.
- [ ] Fallbacks do not exceed permission scope or return unsafe data.
- [ ] Exhausted attempts produce an observable terminal outcome.
- [ ] Pending, DLQ, or compensation are tested where applicable.
- [ ] Circuit breaker coordinates properly with retries.
- [ ] Tests use fake clock/scheduler instead of sleep where appropriate.
- [ ] Logs, traces, and attempt timelines are sufficient for reproduction.
- [ ] Tests trace to policies, requirements, risks, and evidence.

## Conclusion

Timeouts limit wait duration; retries should apply only to appropriate errors and stay within deadlines, retry limits, and budgets; fallbacks define alternative behavior; and exhaustion must yield a clear final outcome. Tests must cover transient failures, permanent failures, unknown outcomes after timeout, idempotency, fallback data, and exhaustion behavior. By controlling clocks, schedulers, and dependencies, teams can verify exact attempt counts, retry schedules, final states, and side effects without relying on random execution timing.
