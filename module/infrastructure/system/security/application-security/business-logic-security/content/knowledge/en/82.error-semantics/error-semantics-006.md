# Retryable failure response

## 1. What must a retryable failure response make clear?

A **retryable failure response** indicates that an execution attempt did not complete as intended and guides the caller on how to proceed under defined conditions. It should help the client distinguish resending the same command, reading the old command's status, revising the request after review, or stopping altogether.

In the **Error Semantics** chapter of the business logic security module, this is part of the safety contract. An unconditional “please retry” message can cause the client to refund twice, create two orders, bypass a fresh approval, or apply an expired authorization decision.

For example, a client submits a refund request. The provider may already have issued the refund, yet the response is lost. If the client sees a timeout and submits a new request with a new key, the next attempt can create an additional monetary effect. Communication failure only tells the client it did not receive a response; it does not prove the business action never occurred.

Therefore, separate three assessments:

- **The cause may be transient:** waiting longer may allow infrastructure to recover.
- **The same command can be resent safely:** the system has mechanisms to recognize it and prevent duplicate effects.
- **The client is still permitted to proceed:** permissions, state, version, approvals, and validity windows still satisfy business rules.

Automatic retries should only be advised when all relevant preconditions hold. Friendly prose or a `retryable` boolean does not replace those guarantees.

## 2. Classify by business effect before choosing how to proceed

### 2.1. Define the scope of the assertion

Effect state must have a clear scope: a single command, a workflow step, or an effect at a provider. Never use a local transaction rollback to infer that an external provider did not issue a refund.

This lesson uses the following illustrative states:

| State | Meaning within defined scope | Typical next handling |
|---|---|---|
| `NOT_APPLIED` | Evidence confirms the command's business effect was not applied and no prior execution continues producing uncontrolled effects | May consider retrying the same command if the cause is transient and conditions still hold |
| `APPLIED` | Evidence confirms the effect was applied | Read or return the existing outcome; do not re-execute as a new command |
| `UNKNOWN` | Insufficient evidence to conclude whether the effect occurred | Query status and reconcile; do not assume not executed |

`NOT_APPLIED` does not require all technical metadata to remain immutable. The system may still persist a command record or audit entry for the attempt. It asserts the business effect within contract scope, not that the server did zero work.

A command currently being processed by a worker must not be labeled `NOT_APPLIED` merely because no transaction row is visible yet at check time. The old worker may still be running. You must account for processing ownership, locks, leases/fencing, or durable state before letting another attempt run.

For multi-step workflows, represent progress per step or saga state. If inventory was reserved without charging yet, do not describe the entire workflow as having no effect solely because payment has not been captured.

### 2.2. Semantics-based decision table

| Situation | What can be known | Appropriate guidance |
|---|---|---|
| Load shedding blocks before dispatching command | No effect from that attempt per contract | Wait and resend the same command if still within deadline |
| Local transaction rollback confirmed, no external effects | Business changes in transaction were not applied | May retry the same command if failure reason permits |
| Connection dropped waiting for commit result | Unknown whether commit succeeded | Query command status; do not assert rollback occurred |
| Provider timed out after receiving an effect-capable instruction | External effect unknown | Reconcile using stable reference and key |
| Commit succeeded, response lost | Effect was already applied | Retrieve stored outcome when client queries or resends same command |
| Missing permissions, self-approval, or amount over authority | Request blocked by policy | Do not retry verbatim to bypass controls |
| Record version changed | Prior command's preconditions no longer hold | Re-read, review, and decide a new action if appropriate |

Do not turn every error into “transient” just to reduce the number of client error cases. In particular, workflow and authorization failures must never be presented as server overload.

### 2.3. HTTP methods are a separate contract layer

HTTP defines idempotent methods, yet a business API using POST can still provide its own anti-duplication mechanism. Conversely, naming an endpoint “update” does not prove it cannot grant extra benefits twice.

RFC 9110 advises against automatically retrying non-idempotent methods unless safe semantics are known or the prior request is known not to have been applied. See [RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

An application's retry contract must be grounded in actual behavior, especially when an API calls external providers, publishes messages, or enqueues background jobs.

## 3. HTTP status alone is insufficient to decide retries

The table below illustrates how applications in this lesson interpret statuses. It does not mandate that every API share the same business error codes or policies.

| Response group | How clients should handle per application contract |
|---|---|
| `400` or invalid data error | Fix input per guidance; do not resend the same payload in a loop |
| `401` | Re-authentication may be needed; resending unchanged credentials usually fails |
| `403` or resource-concealing unauthorized response | Stop the disallowed action; do not switch actors or tenants to “retry” the same privilege |
| `409` or `412` for conflict/precondition | Distinguish state conflict, fingerprint mismatch, and command in progress; do not retry blindly |
| `429` | Honor limits and wait times; still verify anti-duplication contract |
| `503` | May indicate transient state, yet does not by itself prove the command had no effect |
| `502`, `504`, or lost response | Downstream outcome may be unknown; use command recovery mechanisms |
| `500` | Do not blindly retry all errors; failure may have occurred before or after commit |

If the API uses HTTP preconditions such as `If-Match`, keeping the original precondition is part of resending the same command. Dropping the precondition or swapping in the latest version to force success is no longer retrying the original command.

RFC 6585 defines `429 Too Many Requests` and permits `Retry-After`. That header paces load; it does not provide idempotency for side-effecting actions. See [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Inspect both status and recognized error contract. Avoid the rule “all 4xx are permanent, all 5xx are retryable.” A `429` may allow waiting and retrying, whereas a 5xx after commit requires reading the old outcome rather than re-running.

Gateways can return HTML or JSON outside the application's error contract. In that case, clients must not invent `NOT_APPLIED` from the status code. Unrecognized responses must follow the conservative recovery rule defined for the endpoint.

## 4. Designing a machine-readable response contract

### 4.1. Use stable codes instead of parsing prose

A useful contract should minimally describe:

- Error type and stable machine-decision code.
- Scope and certainty level of the effect, if evidence exists to state it.
- Permitted next action.
- Command identifier or lookup path within authorized scope.
- Wait duration and applicability limits of retry advice.
- Sufficient user-facing context without exposing sensitive internals.

You can use Problem Details per RFC 9457 with `application/problem+json`, including fields such as `type`, `title`, `status`, `detail`, `instance`, and application extensions. Clients should rely on recognized error types and extensions, not parse `detail` text to decide retries. See [RFC 9457, Section 3](https://www.rfc-editor.org/rfc/rfc9457.html#section-3).

The `code`, `effect`, and `nextAction` fields below are **this lesson's custom design**, not standard RFC retry fields.

### 4.2. Example transient error known to be not applied

Assuming the system identified the command, verified no prior execution continues running, and persisted state permitting retrying the same command:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2
```

```json
{
  "type": "https://api.example.com/problems/command-temporarily-unavailable",
  "title": "Unable to process command right now",
  "status": 503,
  "detail": "Wait before resending the same command and the same idempotency key.",
  "instance": "/problems/occurrences/err-72",
  "code": "COMMAND_TEMPORARILY_UNAVAILABLE",
  "commandId": "cmd-refund-61",
  "effect": {
    "scope": "refund-command",
    "state": "NOT_APPLIED"
  },
  "nextAction": "RETRY_SAME_COMMAND"
}
```

Emit this only when the server has evidence for the assertion. Never choose `NOT_APPLIED` merely because an exception named “timeout” or “connection error” was caught.

URIs in examples are illustrative. `instance` identifies the error occurrence, not a token granting permission to read the command. If support pages or status endpoints are provided, they must enforce separate authorization.

### 4.3. Example external outcome unknown

If the API acts as a gateway and fails to receive the provider's result in time, while holding a durable command for reconciliation, it can design:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.com/problems/command-outcome-unknown",
  "title": "Command outcome could not be determined",
  "status": 504,
  "detail": "The command may have been executed. Query the existing command status.",
  "instance": "/problems/occurrences/err-73",
  "code": "COMMAND_OUTCOME_UNKNOWN",
  "commandId": "cmd-refund-61",
  "effect": {
    "scope": "refund-command",
    "state": "UNKNOWN"
  },
  "nextAction": "QUERY_STATUS"
}
```

This is not an invitation to submit a new command. If the first attempt yielded no response at all, the client must already have a documented recovery path—such as a client-supplied stable operation reference and an authenticated lookup API. You cannot rely solely on a `commandId` inside a response that was lost.

For work durably accepted with a commitment to keep processing, the API can also choose an asynchronous `202 Accepted` model with a status resource. In that case, the response represents accepted work, never a completed effect. Never use `202` to mask work that was not actually persisted.

### 4.4. Bounded set of next actions

| `nextAction` | Meaning in the illustrative contract |
|---|---|
| `RETRY_SAME_COMMAND` | Resend only the immutable command with the same idempotency identity within permitted time and attempt limits |
| `QUERY_STATUS` | Read status/reconcile the old command; do not create new effects from this advice |
| `REVIEW_REQUEST` | Must re-read or review data, permissions, and version; do not auto-retry the exact operation |
| `NONE` | No automated action recommended for this error |

Do not add a `retryable` boolean if it introduces potential contradiction with `nextAction`. If retained for compatibility, define its exact relationship and contract versioning clearly.

A client encountering an unknown `nextAction` must not treat it as permission to retry. The safe default is halting new execution and using the endpoint contract's conservative recovery path.

Problem responses must also never leak stack traces, SQL, internal hostnames, access tokens, or other tenants' data. RFC 9457 notes information-disclosure risks in error details; see [Security Considerations](https://www.rfc-editor.org/rfc/rfc9457.html#section-5).

## 5. Server-side prerequisites for retry advice to hold value

### 5.1. Identify the same command with durable data

An idempotency mechanism must define:

| Component | Responsibility |
|---|---|
| Scope | Binds the key to tenant, subject or designed context, and operation type |
| Fingerprint | Binds to immutable business content: target, amount, currency, version, related approvals |
| Unique constraint | Prevents two concurrent requests from both claiming processing ownership of a key |
| Command state | Distinguishes processing, succeeded, final rejection, retryable not-applied, and reconciling |
| Durable outcome | Allows returning the old result after lost responses or restarts |
| Retention period | Covers documented retry and recovery windows, plus meaning after expiration |

An API may use an `Idempotency-Key` header per its contract. Never assume every system using that header name shares the same scope, TTL, error-retention rules, or handling of in-flight commands.

Same key with altered amount, target, or version must be treated as a content conflict. Never let a subsequent body overwrite an older command. Fingerprints should rely on canonical business representations, excluding fields expected to vary across attempts such as trace IDs or refreshed access tokens for the same subject.

Conversely, changing keys must never become an invariant bypass. If an order can be refunded at most up to the collected amount, enforce that control via state and transactions even when the client sends many different keys.

### 5.2. Ordering of authentication, reading old outcomes, and re-execution

Never return data from the idempotency store merely because the caller knows a key. Authenticate, establish trusted scope, and verify permission to access the command/outcome in the current context.

For completed commands, return the stored result after checking current readback permissions. Do not re-run state transitions only to discover the old command already succeeded. For instance, a record already being `APPROVED` is no excuse to run another approval just to reconstruct a response.

For unapplied commands allowed to continue executing, re-verify execution permissions, state, revision, and approval validity under current policy. Permission to read an old result and permission to produce a new effect are two distinct checks.

Clients may refresh credentials, but doing so must never silently switch subjects or tenants to exercise the same benefit. If context genuinely changed, handle it as a newly defined business intent rather than a transparent technical retry.

### 5.3. Persist state and outcomes alongside local mutations

For commands mutating only local data, business changes, idempotency state/outcome, and mandatory audits should share the actual transaction. When commit succeeds, resends read the outcome. When rollback is confirmed, no independent success record may mislead clients.

Do not map every transaction exception to `NOT_APPLIED`. A connection error right at commit can leave the final outcome unknown to the caller. Query durable state or reconcile before classifying.

If a transient failure is persisted, define whether it is final. With a `RETRYABLE_NOT_APPLIED` state, resending the same command can be allowed to re-claim processing ownership. Caching a 503 response forever under that key would prevent “retry same command” from ever making progress.

Other APIs may intentionally keep certain failures as final outcomes. Clients must respect the endpoint contract rather than swapping keys to escape stored outcomes.

### 5.4. Do not confuse transactions with external side effects

A database rollback does not undo an HTTP request that already reached a payment gateway. When external effects exist, persist durable commands, stable provider references, provider idempotency policies, and reconciliation jobs.

A reference state machine:

```mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> EXECUTING
    EXECUTING --> SUCCEEDED
    EXECUTING --> REJECTED_FINAL
    EXECUTING --> RETRYABLE_NOT_APPLIED
    EXECUTING --> RECONCILING
    RETRYABLE_NOT_APPLIED --> EXECUTING: Same command, conditions met
    RECONCILING --> SUCCEEDED: Confirmed applied
    RECONCILING --> RETRYABLE_NOT_APPLIED: Confirmed not applied and no prior processing active
    SUCCEEDED --> [*]
    REJECTED_FINAL --> [*]
```

State names here are defined by this lesson. Leaving `RECONCILING` requires evidence per the integration contract—not merely waiting long enough.

A lookup returning “transaction not found” may reflect replication lag or wrong scope. It does not prove an earlier command can never produce a late effect. Similarly, an expired worker lease does not cancel an outgoing request already sent.

Systems need mechanisms preventing old and new workers from both creating effects, alongside crash recovery. A database unique constraint is one piece of the design; it does not magically deliver exactly-once guarantees across arbitrary providers.

## 6. Retry-After, backoff, jitter, and time budgets

### 6.1. Reading Retry-After properly

`Retry-After` can specify delay seconds or an HTTP-date. With 503, it indicates how long the service is expected to remain unavailable. See [RFC 9110, Section 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).

In the illustrative contract, clients do not resend before the server-requested wait. However, waiting out the delay does not guarantee the next attempt will succeed, permissions remain valid, or no earlier effect occurred.

Handle these edge cases:

- Missing header: apply default backoff only if the endpoint and error type allow retries.
- Invalid value: never degrade into an immediate retry loop; apply a defined conservative policy.
- HTTP-date: account for clock differences and never treat negative deltas as guidance to burst retries.
- Wait exceeds deadline: stop retrying in the current session; never shorten server-requested delays to squeeze in an early send.
- Wait exceeds approval, quote, or idempotency window: do not continue under stale assumptions.

Never forward raw upstream messages or hints to clients if they leak internal data or mismatch the serving API's scope.

### 6.2. Bounded load spreading

An illustrative formula for retry attempt n, starting at n = 0:

```text
localCap_n = min(maxBackoff, baseDelay * 2^n)
localDelay_n = random(0, localCap_n)

wait_n = max(serverMinimumWait, localDelay_n) + random(0, spread)

Wait and resend only if:
  permitted attempts remain
  wait_n and next-attempt time fit within deadline
  command and idempotency remain within guaranteed window
  business conditions still permit continuing
```

`spread` prevents all clients from waking up at the exact instant specified by the server. This is an illustrative policy, not a mandatory formula for every SDK.

Capped backoff does not allow ignoring a `Retry-After` longer than the local cap. When waiting is impossible within the current budget, the right outcome is stopping or switching to an appropriate status-tracking path.

The AWS Builders' Library notes that timeouts do not guarantee absence of side effects, retries can amplify load, and jitter spreads retry bursts. See [Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/). The formulas and command contracts in this lesson are distinct design choices.

### 6.3. One layer owns retry responsibility

If an external client, API, SDK, and worker each independently retry three times, attempts reaching a dependency can multiply rapidly across layers. Pick the responsible layer, bound attempts, propagate deadlines, and monitor retry amplification.

Explicitly define “at most 3 attempts” as the initial call plus at most 2 retries. Never use a variable named “max retries” that the client team reads as 3 total attempts while the backend team reads as 3 extra attempts.

Deadlines should use monotonic clocks for in-process wait intervals. Budget expiration or client cancellation stops caller waiting/continuation; it does not prove a transaction rolled back or a provider stopped.

## 7. Java client response-handling example

Below is **Java-syntax pseudocode**. Helpers belong to the illustrative contract, not a runnable copy-paste SDK. The goal is showing that the immutable command and recovery path are preserved across all branches.

```java
ClientResult submit(
        ImmutableCommand command,
        EndpointRetryContract contract,
        TimeBudget budget
) {
    int maxAttempts = 3; // includes initial attempt

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        if (!budget.canStartAttempt()) {
            return recovery.queryKnownOperation(command, budget);
        }

        Reply reply;
        try {
            reply = transport.sendOnce(
                    command, newAttemptId(), budget.remaining()
            );
        } catch (TransportFailure failure) {
            // Receiving no response does not mean no effect occurred.
            // This helper only queries status; it never emits a new command.
            return recovery.queryKnownOperation(command, budget);
        }

        if (contract.isTerminalSuccess(reply)) {
            return completed(reply);
        }
        if (contract.isAcceptedOrPending(reply)) {
            return pending(reply);
        }

        Advice advice = contract.recognizedAdvice(reply);
        if (advice == null) {
            return recovery.queryKnownOperation(command, budget);
        }

        if (advice.nextAction() == QUERY_STATUS) {
            return recovery.queryKnownOperation(command, budget);
        }
        if (advice.nextAction() == REVIEW_REQUEST) {
            return needsReview(reply);
        }
        if (advice.nextAction() == NONE) {
            return rejected(reply);
        }

        // Only recognized RETRY_SAME_COMMAND branches reach here.
        if (!contract.allowsSameCommandRetry(command, advice)) {
            return recovery.queryKnownOperation(command, budget);
        }

        Duration wait = backoff.computeWait(reply, attempt);
        if (attempt == maxAttempts
                || !budget.canWaitAndAttempt(wait)
                || !contract.retryWindowCovers(command, wait)) {
            return recovery.queryKnownOperation(command, budget);
        }

        scheduler.waitWithinBudget(wait, budget);
    }

    return recovery.queryKnownOperation(command, budget);
}
```

Additional requirements on helpers and callers:

- `ImmutableCommand` keeps the same idempotency key, operation reference, target object, amount, currency, version, and approval evidence. Each attempt carries a fresh attempt ID.
- `recognizedAdvice` accepts only known contracts/error types, valid enums, and valid state combinations. Never parse human-readable `detail` prose.
- Check remaining budget even before the first send. `sendOnce` enforces timeout within remaining budget; no hidden retry layer may exceed limits.
- `scheduler` must support cancellation/deadlines. If interrupted while waiting, return an unfinished state or appropriate recovery path without minting a new command.
- `queryKnownOperation` uses a pre-established stable reference with authorization checks. If status cannot yet be determined, return unknown/tracking rather than falsely reporting definitive failure.
- Status queries have their own finite budget and never hide a command retry loop inside.
- Credentials may refresh per auth rules, without changing subject context or command content.
- Support or status URIs in responses must follow endpoint contracts and target validation; never forward credentials to an arbitrary URL taken from error payloads.

This pattern actively queries status upon missing responses or unrecognized replies. An API with a sufficiently strong idempotency contract may permit resending the exact command to retrieve outcomes or status. Clients must be explicitly configured for that rather than inferring it from header names or a 5xx status.

## 8. Avoiding turning retries into an abuse vector

### 8.1. Do not let transient failures weaken controls

If the authorization service fails to respond, the server may return a transient failure provided no business mutation occurred. That never implies defaulting to `ALLOW` on the next attempt.

Likewise, a failing pricing service does not allow the client to submit a lower price to “keep the transaction moving,” and a failing policy service does not allow skipping approval. Retry guidance must keep invariants intact rather than opening a less controlled API path.

If caches or fallbacks are used, their policy must be pre-defined and still verify scope, validity, revision, and revocation controls. Never extend permissions or approvals simply because the system is experiencing an outage.

### 8.2. Do not use a newer version to silently alter an old command

Suppose approval applied to 100,000 VND at version 6. After a network error, the record moves to version 7 at 150,000 VND. The client must not automatically update `expectedVersion` and resend the same command as if the original approval intent were unchanged.

When material content or conditions change, re-read and review per workflow. If creating a new command, know the old command's state to prevent applying two intents together. Never just swap idempotency keys and ignore history.

With precondition-based APIs, a conflict error may be a control working properly. Making a request “succeed” by dropping preconditions may literally be bypassing that control.

### 8.3. Do not turn keys into access capabilities

A message saying “this key has already been used” can reveal the existence of another subject's command if keys are looked up globally. Scope, responses, and read permissions must prevent probing out-of-scope data.

Avoid re-sending the entire stored response before checking current permissions. In particular, old outcomes may hold sensitive data the caller is no longer authorized to read after privilege changes.

Bound key sizes, payloads, and concurrent pending commands per policy. Client-supplied fields like `attemptCount`, `retryable`, or `skipApproval` are not trusted evidence to relax rate limits, skip checks, or decide retry eligibility.

### 8.4. Keep the error contract consistent across layers

Controllers, middleware, gateways, and workers need unified error mapping. One layer catching all exceptions and returning `503 + RETRY_SAME_COMMAND + NOT_APPLIED` can override the truth that a lower layer already committed.

Error mappers should rely on typed outcomes or verified facts:

- Which transaction scope ended.
- Whether commit outcome is confirmed or still unknown.
- Whether any external instruction was sent or can still produce an effect.
- Which processing owner currently holds the command.
- Whether a durable outcome exists to return.
- Which parts of the info the caller is allowed to see.

Never decide solely from an exception's class name. “Database timeout” can strike at different moments with different meanings; one step failing also does not prove the entire transaction rolled back.

In the application contract, the body's `status` field must stay consistent with the emitted HTTP status. If a client sees conflicting status and body, or an unknown response format, it must take the conservative recovery path rather than picking whichever field suggests an easier retry.

`Cache-Control: no-store` in examples aims to keep error responses out of standard HTTP caches. It does not excuse the server from storing commands, idempotency outcomes, or audits needed for recovery.

## 9. Illustrating a refund flow with a lost response

Suppose a client submits a command with stable attributes:

```json
{
  "clientOperationRef": "op-client-804",
  "refundId": "refund-42",
  "amountMinor": "250000",
  "currency": "VND",
  "expectedVersion": 6,
  "approvalRef": "approval-17"
}
```

The client keeps the same idempotency key across all submissions of this command. The server derives tenant and actor from trusted context rather than taking ownership from the body above.

### Case A: blocked before effect due to overload

Admission control rejects before the command executes. With sufficient evidence per contract, the API returns an error allowing waiting and resending the same command. The client honors the wait time without altering values or dropping `expectedVersion`.

The subsequent submission must still pass permissions, state, approval, and limits. “Last time you told me to retry” does not pre-grant refund authority at a future instant.

### Case B: transaction succeeded, response lost

The server persisted the mutation and command outcome, but the client never saw the response. The client queries the operation using its pre-existing reference or uses the API's same-command resend contract.

The server finds the stored success outcome, verifies read permission, and returns the old outcome. It does not re-run the refund step or count returning the old outcome as a new monetary effect.

### Case C: provider may have executed

The server persisted the command and called the provider using a stable key, but the response timed out. The command transitions to reconciliation per design.

The client receives `QUERY_STATUS` or a pending state. Clicking resend must not silently create a new command. A recovery worker reconciles using the old reference; the outcome may confirm success, confirm non-application safely enough to continue per policy, or remain undetermined.

If the system lacks evidence to conclude, the honest response is unknown. Writing definitive failure just to unblock the UI can lead the user to issue another refund.

### Case D: approval expired while waiting

At retry time, `approval-17` is no longer valid. The server must not let the stale approval pass, even though the idempotency key remains preserved.

If the old command is confirmed not applied, the workflow may require review/re-approval. If the old command's outcome remains unknown, resolve that state before allowing a new intent that could duplicate effects.

These four cases show that what looks like a single “retry” button in the UI can require four completely different handling paths. Error responses must help the client pick the right path rather than guessing.

## 10. Testing the error response contract

The criteria below target a real implementation; they do not claim the pseudocode in this lesson was executed against a specific application.

| Scenario | Behavior to verify |
|---|---|
| Transient failure before dispatch | Advise retry only when known no old processing can still produce an effect |
| Confirmed local rollback, no external effects | Response matches not-applied state; retry preserves command and re-checks conditions |
| Lost response after commit | Lookup or replay returns old result; only one business effect occurs |
| Connection lost right at commit | Do not assert not applied solely from exception |
| Provider executed, response lost | Unknown state leads to reconciliation; no new key or new effect created |
| Provider query temporarily returns “not found” | Do not treat as final proof if contract permits delayed processing |
| Two requests with same key and fingerprint arrive concurrently | One processing owner; other receives matching outcome or pending status |
| Same key, changed amount or target | Conflict; command not overwritten and out-of-scope result not leaked |
| Different keys for the same benefit | Business invariants still block over-refunding or duplicate execution |
| Permissions revoked after first attempt | Retry creates no new effect under stale privileges; reading old result is also authorized |
| Version or approval changed | Do not drop preconditions, bump version, or extend expiry to retry |
| Retry-After longer than remaining deadline | Do not send early by capping to a shorter wait |
| Retry-After missing, malformed, or HTTP-date | Handled by bounded policy; no tight retry loop |
| Idempotency window near or past expiration | Do not promise deduplication beyond guarantees; do not swap keys to continue |
| Gateway returns HTML or unknown error contract | Follow conservative recovery; do not infer NOT_APPLIED from status |
| Old worker still running when lease expires | Prevent new worker from uncontrolled effects; verify fencing/idempotency |
| Client cancels or exhausts retry budget | Stop sending new attempts; do not treat cancellation as rollback proof |
| Authorization or self-approval error | Not turned into transient error by mapper for endless retries |
| Error response with sensitive data | No tokens, stack traces, SQL, or cross-tenant data leaked |
| Multiple layers configuring retries | Total attempts and real deadlines remain within documented contract |

Tests must observe responses, command state, business ledgers, provider call counts, and audit evidence. Checking only “returned 503” or “client retried three times” does not prove absence of duplicate effects.

Useful crash/fault points for recovery testing include before commit, after commit before response, after sending externally, and before persisting provider confirmation. Always test durable persistence across restarts, not only mocks or in-memory state.

## 11. Observability and managing contract changes

Track signals with finite value sets:

| Signal | Purpose |
|---|---|
| Errors by code and next action | Catch mappers misclassifying an error group or abnormal retry spikes |
| Attempts vs. unique commands | Detect retry amplification; never count replays as new entitlements |
| Fingerprint conflicts | Detect clients resending wrong content or abuse attempts |
| Retries exhausting budget | Spot mismatched wait times or prolonged outages |
| Unknown-outcome commands and queue age | Prioritize reconciliation rather than watching HTTP error rate alone |
| Violations like duplicate effect or bypassed approval | Detect business impacts separately from ordinary infra failures |

Command IDs, attempt IDs, and error instances tie evidence together, yet should never become unbounded metric labels. Access-controlled audits/traces can hold proper references, while metrics stick to finite codes, operations, and outcome classes.

Audits must distinguish attempts, rejection decisions, committed mutations, replay deliveries, and confirmed external effects. An error response does not erase an earlier commit; a success response from replay also does not create another execution.

When changing the contract:

- Never silently change `RETRY_SAME_COMMAND` to allow minting a new command.
- Never alter key scope or TTL without evaluating clients still actively retrying.
- Publish how persisted transient failures and in-flight commands are handled.
- Maintain compatibility or version contracts when adding new actions; older clients must stop safely when encountering unknown actions.
- Audit gateways, SDKs, and workers too, as a default retry layer can override the API's intent.

## 12. Mistakes to avoid

| Mistake | Business risk |
|---|---|
| Adding `retryable: true` to every 5xx | Resending actions already committed or sent to providers |
| Treating timeouts as rollbacks | Creating duplicate effects when outcome is merely unknown |
| Swapping keys after every failure | Breaking recognition of the same command |
| Keeping the key while altering body to succeed | Merging distinct intents into one deduplication identity |
| Dropping preconditions or using expired approvals | Retries become a workflow bypass |
| Failing open when authorization dependency errors | Turning an availability incident into privilege escalation |
| Returning idempotency results before authorization | Leaking another subject's or tenant's data |
| Unbounded retries across multiple layers | Amplifying load, delaying recovery, and holding resources |
| Treating 202 or “command accepted” as completed | UI and business ledgers misread actual effects |
| Clearing unknown state so users can try again | Destroying evidence needed for anti-duplication and reconciliation |

Retryable failure responses are trustworthy only when paired with matching execution mechanisms: durable command identification, honest effect classification, bounded retries, re-verification of permissions and state, and reconciliation paths for undetermined outcomes.
