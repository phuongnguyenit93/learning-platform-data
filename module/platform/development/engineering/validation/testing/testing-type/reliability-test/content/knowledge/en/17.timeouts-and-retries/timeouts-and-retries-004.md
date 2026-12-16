# Retrying by Error Type Instead of Retrying Every Failure

Retries can help a request overcome transient errors, but retrying every failure usually makes a system less reliable. Validation errors do not magically disappear when resending the same payload; permission errors require fixing credentials; a write request that committed while its response was lost can create duplicate transactions if retried without idempotency; and continuous retries when a dependency is overloaded can amplify an incident into a cascading failure.

Retry decisions must depend on **error type, operation processing state, operation semantics, and remaining time budget**. The same HTTP status or exception may require different handling depending on the endpoint and timing of the error. The goal is not to retry as many times as possible, but to retry only with technical justification, strict limits, and verifiable final outcomes.

This lesson belongs to the **Timeouts and Retries** chapter of the **reliability testing** module, focusing on **Retrying by error type instead of retrying every failure**. It covers classifying transient/permanent/ambiguous errors, deciding by failure point, handling HTTP/gRPC and network errors, and applying idempotency, deadlines, backoff, jitter, retry budgets, and circuit breakers. Test scenarios will verify SLIs/SLOs, data correctness, dependency load, and post-failure recovery.

## 1. Retries Are a Conditional Decision

Retrying means resending an operation after a previous attempt did not finish as the caller expected. However, the caller does not always know whether the prior attempt actually failed.

Three states must be distinguished:

- **Known not executed:** evidence proves the operation was not executed. Can retry if the error is transient and deadline remains.
- **Known failed without commit:** the operation ran but definitely produced no durable side effect. Can retry if policy permits.
- **Outcome unknown:** the caller lost the response or timed out after sending the request; the server/dependency may have committed. Must look up status or use idempotency before resending.

An HTTP timeout does not prove the server did not process the request. A connection reset does not always mean the request never reached the server. Retry decisions must examine how far the request progressed and whether repeating the operation is safe.

### 1.1. Goals of Retries

Retries can serve these goals:
- Overcome brief packet loss or connection glitches.
- Retry when a dependency is temporarily unavailable.
- Respect quotas by waiting per Retry-After.
- Recover after failover or endpoint switching.
- Resolve conflicts solvable by re-reading state.
- Increase completion probability of an idempotent operation within its deadline.

Retries cannot:
- Fix malformed payloads.
- Grant missing permissions.
- Make a dependency with zero capacity healthy.
- Make a non-idempotent operation safe.
- Determine the outcome of a commit that occurred before a lost response.
- Replace circuit breakers, backpressure, or load shedding.

## 2. Classifying Errors Before Deciding to Retry

A practical taxonomy should classify errors by self-recovery likelihood and certainty regarding side effects.

### 2.1. Transient Errors

Transient errors can resolve on their own after a brief interval or once system conditions change.

Examples:
- Connection refused while a service is starting up or switching endpoints.
- Temporary DNS resolution failure.
- Connection reset before the request was sent.
- HTTP 502/503/504 during a brief disruption, if the operation has safe retry semantics.
- HTTP 429 when quota can recover and the server provides wait guidance.
- Temporary database failover closing old connections.
- gRPC UNAVAILABLE while a service transitions nodes.
- Certain serialization/deadlock conflicts retryable after full transaction rollback.

Transient does not automatically mean retryable. Operation semantics, side effects, deadlines, retry budgets, and overload signals must still be evaluated.

### 2.2. Permanent or Deterministic Errors

Permanent errors generally cannot be resolved by resending the same request under the same conditions.

Examples:
- Invalid payload.
- Missing required fields or schema mismatch.
- Invalid credentials or expired tokens the caller cannot auto-refresh.
- Caller lacks permission for the operation.
- Resource does not exist per contract.
- Business rule rejects the operation.
- Value exceeds business limits.
- API version does not support the request.
- Invalid signature or checksum.

Retrying with the same input only adds load and log noise. Input, credentials, permissions, or business state must be fixed before trying again.

### 2.3. Conflict Errors Requiring State Changes Before Retry

Some errors are neither simply transient nor strictly permanent. The caller may need to re-read state, fetch a new version, or recompute a business decision.

Examples:
- HTTP 409 Conflict because the resource was updated.
- HTTP 412 Precondition Failed when If-Match/version is no longer valid.
- Optimistic concurrency conflict.
- Database serialization failure.
- Deadlock victim after full transaction rollback.

Typical handling:
1. Determine whether the prior transaction rolled back.
2. Re-read current state/version.
3. Recompute the operation using the new state.
4. Retry within limits and deadline.
5. Preserve logical operation ID and appropriate idempotency semantics.

Do not retry the old payload unchanged if business conditions changed. For conflicts, retries must include conflict resolution rather than blindly repeating the request.

### 2.4. Unknown-Outcome Errors

This is the highest-risk category for operations with side effects.

Examples:
- Caller sends a payment command; provider charges the card, but the response is lost.
- Database commit succeeds; connection breaks before client receives ACK.
- Server creates a reservation then times out at the gateway layer.
- Message consumer finishes writing data but dies before ack; broker redelivers.
- Write request goes through a proxy; proxy returns 504 while backend keeps processing.

Do not immediately issue a new operation. First:
- Look up by transaction ID or operation ID.
- Resend with the same idempotency key if the endpoint guarantees deduplication.
- Inspect commit/audit records.
- Reconcile state in related systems.
- Retry only after verifying the prior attempt produced no side effect or that repetition is protected.

## 3. Retry Decision Matrix

| Error Type | Examples | Recommended Action | Mandatory Conditions |
|---|---|---|---|
| Validation | HTTP 400, invalid schema | Do not retry | Fix request |
| Authentication | HTTP 401 | Refresh credentials per flow then retry if appropriate | Valid refresh mechanism exists |
| Authorization | HTTP 403 | Do not auto-retry | Permissions must be changed |
| Business rejection | Insufficient balance, out of stock | Do not blindly retry | Wait for business state change |
| Not found | HTTP 404 | Usually do not retry | Retry only if contract supports eventual creation |
| Rate limit | HTTP 429 | Retry after waiting | Obey Retry-After, budget, and deadline |
| Temporary unavailable | HTTP 503, gRPC UNAVAILABLE | Can retry | Safe operation, budget remains |
| Gateway failure | HTTP 502/504 | Classify by processing point | Outcome may be unknown |
| Connection failure before send | DNS/connect refused before sending | Can retry | Deadline remains, bounded attempts |
| Connection loss after send | Reset/timeout after sending | Check outcome | Idempotency or reconciliation |
| Version conflict | HTTP 409/412 | Re-read and recompute | Do not repeat stale state |
| Deadlock/serialization abort | Database reports transaction rollback | Can retry transaction | Confirmed rollback, retry with backoff |
| Circuit open | Breaker is OPEN | Do not retry immediately | Wait for probe/half-open per policy |
| Local overload | Bulkhead full, queue full | Usually reject or backpressure | Do not push unbounded retries to caller |
| Unknown exception | Unclassified error | Do not retry indefinitely | Log, triage, and fallback policy |

This matrix is a starting point. Each API must document its own semantics. HTTP 500 is not always retryable; some servers return 500 after a side effect already committed. HTTP 404 can also be retryable in an eventual-provisioning system if the contract explicitly defines resource creation timing.

## 4. HTTP Status Codes Alone Are Insufficient to Decide

Status codes describe HTTP-layer outcomes, not necessarily transaction states.

### 4.1. 4xx

- **400 Bad Request:** invalid request; do not retry the same payload.
- **401 Unauthorized:** authentication failed; may refresh token per flow and retry once in a controlled manner.
- **403 Forbidden:** missing permissions; do not auto-retry with the same identity.
- **404 Not Found:** typically permanent for the current request; retry only if the resource can appear later per contract.
- **409 Conflict:** requires re-reading state or resolving conflict.
- **412 Precondition Failed:** precondition/version no longer valid; refresh state before retrying.
- **422 Unprocessable Content:** invalid data or business semantics; generally do not retry.
- **429 Too Many Requests:** respect Retry-After, quotas, and retry budgets.

### 4.2. 5xx

- **500 Internal Server Error:** must determine whether failure happened before or after side effects. Do not assume safe by default.
- **502 Bad Gateway:** gateway did not receive a valid upstream response; upstream may have processed the request.
- **503 Service Unavailable:** may indicate overload, maintenance, or failover. Retries need backoff, jitter, and deadlines.
- **504 Gateway Timeout:** gateway timed out waiting; backend may still be running.

A client cannot infer from status codes alone whether the backend committed. For write operations, transaction IDs and idempotency are essential parts of the retry contract.

### 4.3. Useful Headers and Metadata

Can use:
- Retry-After: timestamp or seconds the server asks the client to wait.
- Idempotency-Key: stable identifier for the logical operation.
- ETag/If-Match: version protecting conditional updates.
- Request/operation ID: outcome lookup.
- Deadline metadata: remaining time budget.
- Structured error code: distinguishes quota, overload, conflict, and validation.

Do not invent non-contract headers. Client and server must agree on semantics, idempotency key retention, and how duplicate request results are returned.

## 5. Network Errors: Determining How Far the Request Progressed

Network errors must be classified by stage.

| Stage | Examples | Likelihood Request Was Processed |
|---|---|---|
| DNS lookup | Cannot resolve hostname | Not sent to endpoint |
| TCP connect | Connection refused before connecting | Usually request not sent |
| TLS handshake | Certificate/handshake failure | Usually HTTP payload not sent |
| Request write | Socket reset while sending | May have sent partially or fully |
| Server processing | Client waiting for response | May have committed |
| Response read | Response lost or client timeout | Backend may have completed |
| Proxy response | Gateway returns 502/504 | Upstream may still be running |

Client libraries may hide some details. Inspect error types, request write state, proxy behavior, and server-side telemetry. If you cannot tell how far the request progressed, treat the outcome as unknown.

### 5.1. Connection Refused and Connection Reset

Connection refused before sending a request is typically retryable if the endpoint is starting up or failing over. Connection reset can occur before, during, or after sending a request; classify by transport state.

Do not lump all exceptions like IOException, SocketException, or ECONNRESET into a single retry rule without examining operation semantics.

### 5.2. DNS and Service Discovery

DNS failures can be transient during record updates, or permanent due to wrong hostnames or misconfiguration. Retrying DNS with the wrong hostname solves nothing. When an endpoint just failed over, respect TTLs and service discovery mechanisms; avoid hammering the old endpoint with retries.

## 6. gRPC and Structured Errors

With gRPC, status codes aid classification but must still be paired with method semantics.

| gRPC Status | Considerations |
|---|---|
| INVALID_ARGUMENT | Do not retry with same input |
| UNAUTHENTICATED | Refresh credentials if flow supports |
| PERMISSION_DENIED | Do not retry unless permissions change |
| NOT_FOUND | Usually do not retry, except eventual resource creation |
| ALREADY_EXISTS | Look up resource or treat as idempotent result if contract allows |
| ABORTED | Can retry transaction after re-reading state |
| FAILED_PRECONDITION | Fix precondition first |
| RESOURCE_EXHAUSTED | Backpressure; retry only per quota/resource policy |
| UNAVAILABLE | Can retry if operation is safe |
| DEADLINE_EXCEEDED | Outcome may be unknown if server already processed |
| CANCELLED | Determine who cancelled and whether side effects occurred |
| INTERNAL | Must inspect method and server semantics; do not retry by default |
| UNKNOWN | Insufficient info; triage or bounded policy |

gRPC services can declare retry policies per method and status code. Avoid applying the exact same policy across read, write, streaming, and transaction methods. For streaming RPCs, retries may need resume tokens, sequence numbers, or application-level checkpoints.

## 7. Retries by Operation Type

The same error can be safely retried for a read yet dangerous for a write.

### 7.1. Read-Only Operations

GET or pure read queries can usually be retried on transient errors, provided:
- The request has no hidden side effects.
- Deadline and budget remain.
- Stale reads are permitted by contract.
- Retries do not pile load onto a struggling replica.

If a read API has side effects—such as updating last-access timestamps or consuming a token—do not treat it as read-only just because it uses HTTP GET.

### 7.2. Idempotent Writes

An idempotent operation produces the same business effect when executed multiple times with the same identity and input.

Examples:
- PUT setting a resource state to a deterministic value.
- Conditional update by version.
- Upsert with a unique business key.
- Recording a specific state with an idempotency key.

Idempotency must be defined at both the business and storage layers. Two requests with the same idempotency key but different payloads must be rejected or handled per contract, never silently returning the old result for new input.

### 7.3. Non-Idempotent Writes

Examples:
- Charging a monetary amount.
- Decrementing inventory.
- Creating a new order.
- Sending an email or notification.
- Incrementing a counter via an increment command.
- Issuing a payout.

Do not blindly retry when outcome is unknown. Requires idempotency keys, deduplication, transaction records, or reconciliation.

### 7.4. Multi-Step Transactions and Workflows

A workflow can produce side effects across multiple services. If step 1 succeeds and step 2 times out, retrying the entire workflow can duplicate step 1.

Requirements:
- Stable logical operation ID.
- State machine and checkpoints.
- Dedicated idempotency for each side effect.
- Retrying only the failed step if state permits.
- Reconciliation when outcomes are unclear.
- Compensation if the workflow needs undoing.

Do not retry the entire saga simply because a final step timed out.

## 8. Idempotency and Deduplication

Idempotency lets a client resend the same logical operation without the server creating additional side effects.

A typical mechanism includes:
1. Client generates a stable idempotency key for the business operation.
2. Server records the key along with processing state.
3. Server enforces key uniqueness within the appropriate scope.
4. If the key already completed, return the stored result.
5. If the key is still processing, return pending status or allow client polling.
6. If the key is resent with a different payload, apply a clear contract.
7. Keys are retained long enough for the retry window and potential redelivery.

### 8.1. Idempotency Record

A record may contain:
- Key hash.
- Logical operation ID.
- Payload hash.
- Processing state.
- Result/reference.
- Created/updated timestamps.
- Expiry time.
- Version.

Keys need a clear scope: by tenant, endpoint, account, or business transaction. If too broad, independent operations collide; if too narrow, retries hitting another instance may miss deduplication.

### 8.2. Races Between Concurrent Requests with the Same Key

Two requests with the same key can arrive at two instances simultaneously. The server needs an atomic claim or unique constraint so only one request becomes the owner. The other must read the owner's state or wait within deadline.

Storing keys only in local process memory is insufficient during load balancing, restarts, or failovers. Deduplication state must be durable with appropriate consistency.

### 8.3. Key Retention

If an idempotency key expires before the client retries or the broker redelivers, the side effect can occur again. Retention must exceed:
- Client retry window.
- Queue redelivery window.
- Workflow recovery window.
- Expected reconciliation duration.

Do not keep keys forever if storage cost is high; define archival or compaction policies aligned with audit requirements.

## 9. Retry Budgets and Overall Deadlines

Retry budgets bound the load generated by retries. Deadlines bound the time remaining to complete the logical operation. Both must be enforced together.

### 9.1. Attempt Limits

Explicitly specify whether max_attempts includes the initial try. For example:
- max_attempts: 3 means at most 3 total transmissions.
- max_retries: 3 typically means 1 initial attempt plus 3 retries, totaling 4 attempts.

Inconsistent semantics cause actual load to diverge from design.

### 9.2. Deadline Propagation

A request has a 2-second total deadline. If the first attempt takes 1 second and backoff is 500 ms, the next attempt cannot keep using a 2-second timeout like a fresh request. It only has roughly 500 ms left, minus overhead.

Each hop should:
- Receive the deadline or remaining budget.
- Calculate remaining time using a monotonic clock.
- Not start a new attempt if insufficient useful time remains.
- Respect cancellation.
- Record deadline remaining in traces.

Caller timeouts do not automatically cancel server-side work. Cancellation propagation or queryable operation status is needed.

### 9.3. Per-Dependency Retry Budgets

You can cap the retry ratio relative to original requests in a window, or cap total in-flight retries. If each pod has an independent budget, scaling out can multiply total retries by pod count. Understand the budget scope: process, service, dependency, or cluster-wide.

When budget is exhausted:
- Reject new retries.
- Return a structured error or fallback.
- Record a reason code.
- Preserve capacity for requests not needing the degraded dependency.
- Prevent callers from immediately retrying without budget.

## 10. Backoff, Jitter, and Retry-After

Immediate retries can synchronize thousands of clients to return simultaneously.

Exponential backoff increases the wait between attempts:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Full jitter picks a random wait within bounds:

\[
wait_n \sim U(0,d_n)
\]

Example:
- Base delay: 100 ms.
- Cap: 2 seconds.
- Attempt 1: random 0–100 ms.
- Attempt 2: random 0–200 ms.
- Attempt 3: random 0–400 ms.

Jitter reduces synchronized retries but does not replace attempt limits, deadlines, or retry budgets.

### 10.1. Retry-After

When a server returns 429 or 503 with Retry-After, the client should:
- Parse both delay-seconds and HTTP-date formats per contract.
- Not retry earlier than the server requested.
- Check whether sufficient deadline remains.
- Apply a maximum bound so requests are not held indefinitely.
- Add jitter after the allowed timestamp if many clients might synchronize.
- Not retry if the operation is unsafe.

If Retry-After exceeds the request deadline, return a controlled error or transition to an asynchronous workflow; do not hold the connection waiting indefinitely.

### 10.2. Backoff Should Not Hold Resources

During backoff, avoid holding threads, database connections, or bulkhead permits unless required by design. Use schedulers/async delays or enqueue work in bounded queues. If workers sleep while holding connections, the retry policy itself can exhaust the exact resources needed for recovery.

## 11. Coordinating Retries with Circuit Breakers and Overload Control

Retries can overload a dependency further. Circuit breakers and admission control prevent callers from continuously sending requests when a dependency cannot serve them.

- **Circuit breaker:** opens when a dependency exhibits failure signals; blocks subsequent calls for a period.
- **Bulkhead:** limits in-flight requests or resources dedicated to a dependency.
- **Admission control:** rejects early when capacity is exhausted.
- **Backpressure:** throttles producer rate to match consumer capacity.
- **Load shedding:** drops or rejects non-essential workloads per policy.
- **Retry budget:** caps additional load from attempts.

A circuit-open error generally should not be immediately retried at the caller layer. If upper layers keep retrying, the breaker's load protection is defeated.

Verify breaker placement relative to the retry wrapper, as it determines whether the breaker observes individual attempts or only the final chain result. Document actual library semantics.

## 12. Failover Errors and Endpoint Switching

Failover often invalidates current connections or takes old endpoints out of service. Retries may be needed, but reads and writes must be distinguished.

### 12.1. Reads After Failover

Read-only requests can be resent to a new endpoint if:
- Discovery returns a valid endpoint.
- Read consistency contracts are upheld.
- The new replica is sufficiently up to date or stale reads are allowed.
- Deadline remains.
- Retries do not keep hitting the evicted old endpoint.

### 12.2. Writes After Failover

For writes:
- Connection resets may occur after the primary committed.
- Gateways may return 504 while the primary continues processing.
- Clients may not know whether the new leader received the operation.
- Replication lag may cause read-after-write to see stale data.
- Stale writers may still be running after leadership changed.

Requires idempotency keys, transaction IDs, fencing/terms, and reconciliation. Do not send the same write to the new primary with a new operation ID just because the old connection dropped.

### 12.3. Testing Retries After Failover

Measure:
- Attempt counts on old and new primaries.
- Logical operation IDs and idempotency keys.
- Commit positions before/after failover.
- Whether requests were processed twice.
- Whether acknowledged writes survived.
- Retry delay and time to discover the new endpoint.
- RTO and stable recovery window.

## 13. Cases That Should Not Be Automatically Retried

Do not automatically retry when:
- Input or schema is invalid.
- Credentials are wrong and no refresh flow exists.
- Authorization is denied.
- Business rules reject the request.
- Resource does not exist per contract.
- Operation is non-idempotent and outcome is unknown.
- Circuit breaker is OPEN or bulkhead is full and policy requires rejection.
- Deadline has expired.
- Retry budget is exhausted.
- Error is unclassified without an explicit policy.
- Operation requires user or external system state changes first.

These cases can be routed to:
- Returning a clear error to the caller.
- Requesting input or permission fixes.
- Placing into a reconciliation queue.
- Returning a queryable pending status.
- Routing to a dead-letter queue if a message cannot be processed.
- Opening an incident if errors reflect systemic failures.

Not retrying does not mean ignoring errors. Record, surface, and handle them per contract.

## 14. Building Retry Policies per Dependency and Operation

A policy should be defined per dependency-operation pair, not solely globally by exception class.

Examples:
- GET inventory: retry UNAVAILABLE up to two attempts if deadline remains.
- POST reserve: retry only with an idempotency key and durable deduplication.
- POST payment: unknown outcome must query the provider first; never generate a new key.
- UPDATE account: conflicts require re-reading version and recomputing; never repeat stale payloads.
- PUBLISH message: use outbox/inbox or producer idempotence to handle unknown publish outcomes.
- DELETE resource: retry only if semantics are idempotent and response contracts are defined.

A policy should document:
- Error classifier.
- Operation type.
- Retryable error codes.
- Non-retryable error codes.
- Unknown outcome behavior.
- Attempt limit.
- Per-attempt timeout.
- Total deadline.
- Backoff/jitter.
- Retry budget.
- Idempotency requirements.
- Circuit breaker/bulkhead behavior.
- Logging/metrics.
- Fallback or terminal action.

### 14.1. Neutral Policy Template

~~~yaml
retry_policy:
  dependency: inventory-api
  operation: reserve-stock

  classification:
    retryable:
      - connect_refused_before_send
      - dns_temporary_failure
      - http_429_with_retry_after
      - http_503
      - grpc_unavailable
    non_retryable:
      - validation_error
      - authentication_error
      - authorization_error
      - business_rejection
    outcome_unknown:
      - timeout_after_request_send
      - connection_reset_after_send
      - gateway_timeout_after_upstream_dispatch

  safety:
    idempotency_key_required: true
    stable_logical_operation_id: true
    lookup_before_retry_when_unknown: true

  limits:
    max_attempts: 3
    per_attempt_timeout_ms: 400
    total_deadline_ms: 1500
    retry_budget_percent: 10

  backoff:
    strategy: exponential
    initial_delay_ms: 80
    max_delay_ms: 300
    jitter: full
    respect_retry_after: true

  overload:
    circuit_breaker: enabled
    bulkhead_max_in_flight: 30
    queue_limit: 0
    exhausted_budget_action: reject_with_reason

  observability:
    record_error_class: true
    record_attempt_number: true
    record_deadline_remaining: true
    record_idempotency_reference: true
~~~

Values are illustrative only. max_attempts, timeouts, retry budgets, queue limits, and retryable codes must be grounded in actual dependency SLOs, capacity, and semantics.

## 15. Error Classification Test Scenarios

A good test must prove both things:
1. Errors are retried when policy permits.
2. Errors are not retried when retrying cannot help or is unsafe.

### 15.1. Validation and Business Rejection Errors

- Send payload missing a field.
- Send out-of-range values.
- Send unauthorized request.
- Send operation violating business rules.
- Verify attempt count equals one.
- Verify zero retries across client, proxy, or service mesh.
- Verify error reason is returned and logged accurately.

### 15.2. Transient Errors Before Sending

- Make endpoint refuse TCP connect before request is sent.
- Inject temporary DNS failure.
- Restore endpoint within retry window.
- Verify client retries within bounds.
- Verify zero duplicate side effects.
- Measure completion time and deadline.

### 15.3. Errors After Sending but Before Response

- Have server receive and commit a write.
- Drop response or reset connection.
- Caller receives timeout.
- Verify caller does not create a new operation ID.
- Look up transaction/idempotency record.
- Verify retrying with the same key returns the old result or pending status.
- Reconcile side effect occurred exactly once.

### 15.4. Rate Limits and Retry-After

- Dependency returns 429 with Retry-After.
- Verify client does not retry early.
- Verify jitter and retry budget.
- Have Retry-After exceed deadline and verify client refuses to wait indefinitely.
- Measure request rate at the dependency.

### 15.5. Dependency Unavailable and Circuit Breakers

- Inject 503 for a window.
- Verify bounded retries.
- Verify breaker opens per policy.
- Verify caller does not keep retrying while breaker is OPEN.
- Restore dependency.
- Verify half-open probes and traffic ramp-up do not create bursts.

### 15.6. Conflicts and Transaction Aborts

- Induce optimistic version conflict.
- Induce controlled deadlock victim in test database.
- Verify prior transaction rolled back completely.
- Verify client re-reads state before retrying.
- Confirm logical operation completes exactly once.
- Measure conflict rate, retry count, and lock wait.

## 16. Fault Injection Matrix

| Scenario | Fault Injection | Expected Behavior |
|---|---|---|
| Validation error | Invalid schema payload | Do not retry |
| Credential expired | Expired token | Refresh only per flow; do not retry infinitely |
| Authorization denied | Return 403 | Do not retry with same identity |
| DNS transient | Temporary hostname resolution failure | Bounded retries if deadline remains |
| Connect refused | Endpoint not listening | Retry per backoff |
| Reset before send | Close socket before sending payload | Retry if operation is safe |
| Reset after send | Close socket after backend receives request | Outcome unknown; lookup/idempotency |
| HTTP 429 | Return quota response | Obey Retry-After |
| HTTP 503 | Dependency unavailable | Bounded retries with budget; breaker protects |
| HTTP 504 | Gateway timeout | Do not infer backend uncommitted |
| gRPC UNAVAILABLE | Failover or node temporarily unavailable | Retry per method semantics |
| gRPC INVALID_ARGUMENT | Invalid request | Do not retry |
| Optimistic conflict | Version changed | Re-read and recompute |
| Database deadlock | Abort one transaction | Retry transaction after rollback |
| Circuit OPEN | Dependency protected | Do not retry immediately |
| Deadline exhausted | Caller out of time | Stop new attempts and cancel where appropriate |
| Retry budget exhausted | Budget depleted | Reject/fallback per policy |
| Failover mid-write | Primary changes after request sent | Reconcile before retry |

Run each fault individually first. Then combine dependency unavailable with peak load to test retry amplification and resource isolation. Each run needs target, duration, fault ID, Run ID, and cleanup verification.

## 17. Required Metrics and Evidence

| Metric/Evidence | Question Answered |
|---|---|
| Logical operation count | How many original business intentions? |
| Attempt count per hop | How many calls did each business intent generate? |
| Retry ratio | How much traffic is generated by retries? |
| Error class count | Which errors were retried or rejected? |
| Unknown outcome count | How many operations have uncertain commit state? |
| Idempotency hit/miss | Were retries deduplicated? |
| Retry delay histogram | Was backoff applied properly? |
| Retry-After compliance | Did clients wait long enough? |
| Deadline remaining | Did new attempts have enough time? |
| Circuit breaker state | Did the breaker block calls during degradation? |
| Bulkhead in-flight/rejections | Were resources bounded? |
| Dependency RPS/latency | Did retries overload the dependency further? |
| Logical success rate | How many business operations actually finished? |
| Duplicate side effects | Did any operation execute multiple times? |
| Recovery stable window | When did the service stabilize after fault removal? |

Do not use attempt success rate as the primary SLI when multiple attempts belong to a single logical operation. Track logical success, end-to-end latency, error budgets, and side-effect correctness.

### 17.1. Log Fields

Each attempt should log:
- run_id, scenario_id.
- logical_operation_id, attempt_id.
- dependency, operation.
- error_class, error_code.
- request_sent_state or transport phase if available.
- Pseudonymized idempotency_reference.
- attempt_number, max_attempts.
- retry_delay_ms, retry_budget_remaining.
- deadline_remaining_ms.
- circuit_state, bulkhead_state.
- transaction/commit reference.
- result and outcome_known.

Do not log secrets, raw tokens, or payment details. Use safe hashes/references for idempotency keys and transaction identifiers.

## 18. Evaluating Results Against SLIs/SLOs and Recovery

A good retry policy must simultaneously satisfy:
- Requests are retried for appropriate error types.
- Permanent errors generate zero extra attempts.
- Unknown outcomes are handled safely.
- Logical operations create zero duplicate side effects.
- Retry traffic stays within budget.
- Dependencies suffer no retry storms.
- Deadlines and cancellation are respected.
- Non-dependent requests keep getting served.
- After dependency recovery, traffic stabilizes.

Measure:
- Error rate per logical operation.
- p95/p99 end-to-end latency.
- Retry ratio and attempts per operation.
- Dependency saturation.
- Queue age and backlog.
- Circuit breaker open duration.
- Time to first successful operation after recovery.
- Stable recovery window.
- RTO and data reconciliation/RPO on failovers.

A single request succeeding after retry does not prove a good policy if it pushes p99 over SLO or generates load that causes other requests to fail.

## 19. Pass Criteria and Stop Conditions

### Pass Criteria

- Error classifier distinguishes transient, permanent, conflict, and unknown outcome.
- Validation/auth/business errors are not blindly retried.
- Retryable errors are only retried when operations are safe and budget remains.
- Write retries use proper idempotency or reconciliation.
- Conflicts are resolved by re-reading state/version.
- Retry-After, backoff, jitter, and attempt limits are respected.
- Deadline propagation and cancellation work accurately.
- Circuit breakers, bulkheads, and admission control bound load.
- Failovers create no duplicate writes or stale side effects.
- Logical success rate, latency, and retry ratio meet SLOs.
- After fault removal, dependency and service reach a stable recovery window.
- Evidence is sufficient to trace every logical operation and attempt.

### Stop Conditions

- Duplicate payment/order/reservation or invariant violation.
- Retries exceed budget or trigger cascading overload.
- Unknown-outcome operations exceed safety limit.
- Deadlines/cancellation fail to release resources.
- Circuit breaker fails to stop a retry storm.
- Dependency or test environment breaches safety thresholds.
- Fault injector fails to clear faults.
- Evidence is too incomplete to determine side effects.

Stop the test before incidents spill out of scope. Never keep retrying merely to achieve a success response when data or load is already in an unsafe state.

## 20. Example: Payment Timeout After Provider Received Request

A client sends POST /payments with logical operation ID pay-482. The payment provider receives the request and creates an authorization, but the response is lost on the return path. The client times out.

Wrong behavior:
1. Client treats timeout as definite failure.
2. Generates a new idempotency key.
3. Sends payment again.
4. Provider creates a second authorization.

Safe behavior:
1. Preserve the same logical operation ID and idempotency key.
2. Look up payment status by transaction reference.
3. If provider confirms authorization was created, return the saved result.
4. If status is pending, wait/poll per deadline.
5. If evidence shows the request was never processed, retry with the same key per contract.
6. Reconcile the payment ledger before concluding.

Tests must verify only one authorization exists per logical operation, even across multiple attempts and response losses.

## 21. Example: 429 and Retry-After Exceeding Deadline

A dependency returns 429 with Retry-After: 5. The caller's request only has 2 seconds of deadline left.

The client should not hold the request waiting 5 seconds and then retry. Reasonable behaviors include:
- Returning a rate-limited error retryable later.
- Moving work to an asynchronous queue if supported by contract.
- Using an approved fallback.
- Rejecting early and recording a reason code.

Do not ignore Retry-After and retry immediately. Nor wait past the deadline just to obey the header. Policy must balance server instructions with caller deadlines.

## 22. Common Mistakes

- **Retrying every exception:** validation and authorization do not self-heal.
- **Retrying every 5xx:** backend may have committed before the error response.
- **Retrying non-idempotent writes:** creates duplicate side effects.
- **Generating a new idempotency key per attempt:** defeats deduplication.
- **Confusing retries with attempts:** miscalculates actual load.
- **Independent timeouts at every layer:** overall deadline gets exceeded.
- **Fixed backoff without jitter:** clients retry in lockstep.
- **Ignoring Retry-After:** continues exceeding quotas.
- **Retrying when circuit is OPEN:** breaker is bypassed by caller.
- **Sleeping while holding connections/permits:** retries self-exhaust resources.
- **Retrying conflicts with stale state:** repeats the exact same conflict.
- **Retrying entire workflows:** duplicates side effects from earlier succeeded steps.
- **Treating timeout as rollback:** unknown outcomes are mishandled.
- **Skipping post-failover reconciliation:** acknowledged writes or transactions are lost/duplicated.
- **Measuring only attempt success:** masks logical operation failures.
- **Unbounded retry budgets:** one failing dependency drags down callers.

## 23. Error-Based Retry Testing Checklist

- [ ] Errors classified into transient, permanent, conflict, and unknown outcome.
- [ ] Determined how far requests were sent/committed.
- [ ] Retry policies defined per dependency and operation.
- [ ] Validation, authorization, and business rejections do not blindly retry.
- [ ] 429/503 and Retry-After handled per contract.
- [ ] 502/504/connection resets evaluated for possible upstream processing.
- [ ] gRPC statuses mapped per method semantics.
- [ ] Write operations have stable idempotency keys or reconciliation.
- [ ] Conflicts require re-reading state/version before retrying.
- [ ] Attempt limits and retry budgets have clear scopes.
- [ ] Deadline propagation, per-attempt timeouts, and cancellation tested.
- [ ] Backoff has jitter and holds no resources while waiting.
- [ ] Circuit breakers, bulkheads, admission control, and backpressure coordinate.
- [ ] Failovers create no duplicate side effects or stale writes.
- [ ] Metrics separate logical operations from attempts.
- [ ] Fault injection covers errors before send, after send, after commit, and before response.
- [ ] Stop conditions and cleanup verification exist.
- [ ] SLIs/SLOs, RTO/RPO, and stable recovery window verified.

## 24. Key Takeaways

Retries are only appropriate when errors are likely recoverable, operations can be safely repeated, caller deadline remains, and retry budget is available. Validation, permission, and business rejection errors typically require fixing preconditions; conflicts require re-reading state; timeouts after sending writes must be treated as unknown outcomes until proven otherwise.

Classify by error semantics and transport phase, preserve logical operation IDs, use idempotency for side effects, and enforce attempt limits, deadlines, backoff, jitter, and retry budgets. Coordinate retries with circuit breakers, bulkheads, and admission control to protect dependencies. Test both cases that must retry and cases that must never retry; conclude a pass only when data is correct, logical operations complete per contract, and SLIs/SLOs alongside recovery evidence meet targets.
