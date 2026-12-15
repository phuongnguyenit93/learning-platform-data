# Idempotent distributed commands

## 1. What can retrying a recovery command cause?

In an account recovery flow, a client, API gateway, worker, or coordinator may all retry sending a request when no response is received. The previous call might not have reached the target service, might still be processing, or might have committed with the response lost. The caller typically cannot distinguish these cases from a timeout error alone.

If every received command executes again, the system could change credentials multiple times, issue multiple MFA enrollments, generate multiple sets of recovery codes, or send different security links. These effects are especially dangerous when the original grant only permits a single action.

**Idempotent distributed commands** is a design ensuring that resending the same business intent does not create additional effects outside the defined contract. The system identifies the command, binds its content, and returns the appropriate state of the existing operation rather than creating a new one.

For `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the goal is to protect actions such as resetting a password, re-enrolling MFA, or replacing a passkey or authentication device, while preserving conditions around identity, risk, single-use tokens, and session controls.

### Opening example

A user submits a command to set a new password with key `recovery-command-demo-19`. The backend changes the password and consumes the recovery grant, but the connection drops before returning the result. The user clicks the complete button again.

The desired outcome is to look up the committed operation and return the viewable status. The backend should neither treat the used token as a reason to reopen the grant, nor perform another credential change just because a second call arrived.

## 2. Define idempotency by business effect

Conceptually, an operation is idempotent if applying the same operation again does not further alter the business outcome after the first application.

```text
apply(command)
apply(the same command again)
    → one business effect recorded per contract
```

This does not mean every technical detail must be identical. A repeat call may create an additional access log or attempt record, but it must not consume another grant or issue additional credentials beyond the permitted scope.

Distinguish the concepts:

| Concept | Meaning | Limitation |
|---|---|---|
| Determinism | Same inputs produce the same computed output under defined conditions | Does not by itself prevent a side effect from executing multiple times |
| Duplicate detection | Recognizing two deliveries with the same identifier | Does not ensure business change and deduplication record are stored consistently |
| Idempotency | Same command reprocessed without increasing effects beyond contract | Requires appropriate scope, content binding, and durable state |
| Single-use | A grant allows only one accepted execution | Does not automatically help the client retrieve results when a response is lost |
| Exactly-once delivery | A property of a delivery or processing mechanism within a specific scope | Does not implicitly cover all side effects in other services |

For example, a command to "set contact email to X" might look idempotent in terms of final column value, yet each run could emit additional tokens, send extra notifications, or trigger session changes. All security effects must be considered, not just a single column's value.

## 3. Identify a business intent

A sensitive command should carry a stable identifier used across retries. Illustrative fields:

```text
commandId
idempotencyKey
tenantId
initiatorScope
commandType
accountId
recoveryRequestId
requestVersion
recoveryGrantId
actionPayloadReference
payloadFingerprint
createdAt
executionDeadline
```

`commandId` or the idempotency key identifies the business intent. `attemptId`, if present, only identifies a technical send or execution attempt. Retries must not create a new command just to give each attempt a different ID.

A user intentionally performing a new action may require a new command, but that new command must still hold a valid grant. Changing the key must not become a way to bypass the single-use limit of the same recovery grant.

### Key scoping

An illustrative uniqueness constraint:

```text
(tenantId, initiatorScope, commandType, idempotencyKey)
```

This scope prevents mistakenly returning results across different tenants or initiators. The target and action content must be included in content verification to detect the same key being used for another account or request.

If the command passes through multiple services, the initiator identity must be propagated through an authoritative mechanism. Do not take a self-declared `initiatorScope` field from the payload as proof that the sender is allowed to read someone else's result.

## 4. Bind the key to content, not just time

When an operation already exists for a key, the backend must verify whether the new call has the same business content.

```text
Same scope + same key + same content
    → look up or continue existing operation

Same scope + same key + different content
    → conflict; do not overwrite old operation
```

Content to compare may include account, request, version, action type, grant, and related payload. Do not compare only an email or a generic `action` field.

Canonicalization must follow stable rules. Do not arbitrarily ignore security-relevant fields such as the target destination or authentication method to enroll. If using a fingerprint, store the method version so it can be verified accurately later.

### Special care with passwords and secrets

Do not store the raw payload of a password-setting command in an idempotency table or logs. Also do not assume hashing a password with a fast hash function and storing it openly is a safe way to compare retries; that value can provide material helpful for guessing secrets.

A design may use a protected immutable payload reference or a server-side fingerprint mechanism protected according to the threat model, with proper key management and access control. Avoid returning the fingerprint or secret data to the client when reporting a conflict.

Official credential storage must still use the system's credential protection mechanism. An idempotency fingerprint does not replace proper password hashing or authentication secret management.

## 5. An idempotency key is not an authentication credential

A key may be hard to guess, yet knowing the key does not mean having permission to execute the command or view the result.

Every call must pass appropriate authentication and authorization checks before returning operation data. If the caller has lost permission, the backend should not return sensitive results simply because they sent the right key from a previous operation.

Distinguish two paths:

- **Execute a new action:** must satisfy current authorization and execution conditions per contract.
- **Look up a committed result:** does not repeat the action, but must still be permitted to view the status or returned data.

A consumed recovery grant may no longer permit a new action. If the client loses the response, the system needs a securely bounded lookup mechanism, such as a restricted transaction context or a dedicated operation-viewing permission. Do not reopen the grant to make retries work.

Do not reuse an action token as an indefinite bearer token capable of reading every result. Scope, expiration, and sensitivity of the lookup path must be clearly defined.

## 6. Operation state model

An illustrative model may include:

```text
RECEIVED
    → RUNNING
        ├─ SUCCEEDED
        ├─ REJECTED
        └─ OUTCOME_UNKNOWN
```

These branches do not mean every state can transition arbitrarily. State transitions must be defined for each command type.

| State | Meaning | How to handle repeat calls |
|---|---|---|
| `RECEIVED` | Command recorded, effects not yet started | May acquire processing rights per concurrency mechanism |
| `RUNNING` | One processor owns the execution step | Return pending status or continue per contract; do not run arbitrarily in parallel |
| `SUCCEEDED` | Effect committed with a durable result | Return viewable status; do not execute again |
| `REJECTED` | Command rejected with a recorded business outcome | Return corresponding result for the same content |
| `OUTCOME_UNKNOWN` | Unknown whether external side effects completed | Reconcile with the source before deciding to retry |

An infrastructure error prior to any effect is not necessarily a final business rejection. Conversely, a timeout error after an external call must not automatically be labeled "nothing done."

Do not downgrade `SUCCEEDED` to `RUNNING` because a response was lost or a subsequent notification step failed. The state of the primary action and the notification delivery state must be managed separately.

## 7. Coordinate idempotency records with credential changes

One implementation within the same database uses a transaction to coordinate:

1. Identify and control the operation via a unique key.
2. Verify matching content and execution authority.
3. Verify the recovery grant is in scope, valid, and unused.
4. Change the credential or record factor enrollment rights per the allowed action.
5. Consume the grant, store the operation result, and write an outbox event.
6. Commit all changes within the transaction scope.

```text
Operation + grant consumption + credential change + outbox
    → one transaction in the authoritative domain
```

If these parts reside in independent services, a local transaction is insufficient. A cross-service execution contract, queryable operations, and clear reconciliation rules are required. Do not call a sequence of HTTP requests an atomic operation.

### Illustrative processing skeleton

```text
executeRecoveryCommand(command, caller):
    authenticate caller and tenant scope
    resolve authoritative content
    determine idempotency scope and protected fingerprint

    begin appropriate transaction:
        find or create operation by unique key
        if operation already exists:
            if content differs: return conflict
            if final result exists: return viewable status
            if currently owned by a processor: return in-progress status

        check permissions, version, expiration, and grant status
        execute exact authorized action
        consume grant once
        store operation result
        write outbox event
    commit
```

This skeleton illustrates principles, not complete runnable code. Return branches must be implemented with transaction, locking, and authorization mechanisms appropriate for the actual system.

## 8. Concurrent calls and the check-then-write gap

A common mistake:

```text
If key not seen yet:
    perform change
    save processed key
```

Two workers may both see no key and both execute. Checking in memory or local cache does not protect across all instances.

A durable arbitration mechanism is needed where state is managed, such as a unique constraint combined with a transaction or conditional update. The losing worker in the race must read the existing operation and apply the corresponding contract, rather than choosing another key.

An illustrative SQL constraint for the operation table:

```sql
UNIQUE (
    tenant_id,
    initiator_scope,
    command_type,
    idempotency_key
)
```

This constraint only protects the command identifier. It does not automatically prevent a grant from being used by two commands with different keys. Single-use authority also requires a conditional update or appropriate constraint at the same decision point.

For example, two commands C1 and C2 have different keys but both use grant G. Even though each key is processed only once, G must still permit only one accepted action. This is an independent control layer from key deduplication.

## 9. Stopped workers, expired leases, and fencing

A long-running operation may be claimed by a worker via a lease. If the worker loses contact, the system may assign the work to another worker. However, an expired lease does not prove the old worker has stopped running.

If both can still write, they may duplicate side effects or overwrite newer state. A mechanism is needed to ensure the old processor is no longer accepted where state changes occur.

A design may use an increasing ownership version:

```text
worker-1 owns operation at executionVersion=5
lease expires
worker-2 acquires operation at executionVersion=6
write from worker-1 with version=5
    → rejected by the authoritative write path
```

The version must be checked where the effect actually occurs, not only in the coordinator. If an external service does not support a corresponding mechanism, fencing in an internal database does not automatically stop an old request already sent to that external party.

Taking over an operation also requires knowing what the previous step did. Do not reset the operation to a fresh state and rerun everything just because the lease expired. For unknown outcomes, prioritize lookup or reconciliation by stable identifier.

## 10. Propagating idempotency across services

Suppose the coordinator sends a command to the identity service and then to the session service. Each step needs an appropriate identifier, linked to the original operation, without necessarily using the same key for every action type.

```text
recoveryOperationId = operation-demo-19
    → credentialStepId = credential-step-demo-1
    → sessionStepId = session-step-demo-1
    → notificationStepId = notification-step-demo-1
```

Step identifiers help retry the right effect. If a receiving service only knows a generic key without checking command type or content, retrying a session revocation step could be confused with a credential change step.

The receiving service must verify the command source, tenant, account, scope, and authorized content. A payload with a valid operation ID does not automatically authorize issuing commands for any account.

If the target supports idempotency, retries of the same step must keep the identifier and content per its contract. Do not generate a new key on every call due to a timeout.

If the target does not support deduplication or result lookup, exactly-once side effects cannot be promised simply by saving a flag on the caller side. Change the integration approach, explicitly accept the limitations, or route unknown cases into controlled handling.

## 11. Outbox, inbox, and external side effects

An outbox helps close the gap between committing source state and dispatching commands or events. The operation result and outbox entry can be written in the same transaction, letting a relay redeliver when needed.

Consumers can use an inbox or processed-event table to detect duplicate deliveries. For changes in the consumer's own database, recording the inbox entry and applying the business effect should be coordinated consistently.

However, if a consumer calls an external provider, both naive options leave a gap:

```text
Mark processed first → app may stop before calling external party
Call external party first → app may stop before marking processed
```

Target-side idempotency or operation lookup can help handle this. Outbox and inbox do not automatically eliminate this gap for every system.

A duplicate notification does not necessarily repeat a credential change, but can still cause confusion or abuse. If the notification carries a security link, do not automatically issue a different token on every resend without clear lifecycle rules.

Do not log raw tokens or put them in broad event payloads just to make resending easier. Delivering secrets requires a protected mechanism with appropriate scope and expiration.

## 12. Return results and single-display secrets

Not every successful outcome is safe to store and return verbatim. An operation might generate recovery codes or an access grant shown only in a specific context.

A return contract must be defined:

- Metadata such as operation ID, status, and completion time may be returned when the caller is authorized to view it.
- Do not store the entire HTTP response by default if it contains tokens, passwords, or sensitive identity data.
- If retrieving a secret again is allowed, it must have a dedicated protection mechanism and expiration; an idempotency key must not become a secret-reading key.
- If a secret is no longer permitted to be returned, a success status response must not automatically generate a replacement secret.

For example, retrying after new recovery codes were issued should not generate another set of codes just because the prior response was lost. A designed flow for lost results, with appropriate verification and authority, is required if re-issuance is necessary.

HTTP status or response content may differ between the first call and a lookup call, provided the contract is clear and does not mislead the client into thinking an unintended new action is needed.

## 13. Execution expiration vs. deduplication record retention

A command involves multiple time limits:

| Time limit | Role |
|---|---|
| Recovery grant expiration | Limits the ability to execute the granted action |
| Approval decision expiration | Limits using the decision per policy |
| Lease expiration | Limits ownership of a technical processing turn |
| Retry window | Period during which the caller is supported in retrying per contract |
| Operation retention | Period for keeping results and deduplication data |

Retries do not refresh the recovery grant expiration. A job created before the deadline also does not automatically preserve execution rights past the deadline; the authoritative service must check at the decision point per chosen semantics.

After an operation has committed, returning a success status is observing an old outcome, not re-executing the action after expiration. The observation path still requires access control checks and limits on returned data.

Do not delete deduplication records too early and rely on them as the sole barrier against replay. Even when detailed results expire from retention, the consumed or revoked status of the grant and necessary security constraints must still be maintained per policy.

Restoring from backup or cleaning up operational data must not make a used grant executable again. Idempotency must be evaluated alongside data lifecycle and recoverability, not just a cache TTL.

## 14. Result reconciliation and retry operations

When an outcome is unknown, the coordinator must query the right authoritative source using the operation ID or step identifier. Do not infer success from an empty queue, nor infer failure from the absence of an event on a dashboard.

An illustrative flow:

```text
Receive timeout
    → keep unknown state on caller side
    → look up operation at executing service
    → if already committed: synchronize result
    → if not executed: retry under same contract
    → if unknown: continue reconciliation or escalate handling
```

Retries should have backoff, jitter, and operational limits to avoid overloading a struggling service. Exhausting automatic retries does not prove the side effect did not occur; business state must be preserved accurately.

Logs should distinguish command, operation, step, and attempt. Useful signals include a key reused with different content, multiple concurrent attempts, stuck operations, unknown target outcomes, and redelivered events.

Do not change an operation to `SUCCEEDED` just to clear an alert. Reconciliation requires evidence from the system owning the effect. If evidence is insufficient, maintain an explicit state and restrict next steps that could increase risk.

## 15. Design scenarios to clarify

The following scenarios illustrate desired behavior, not reports of executed system tests:

| Scenario | Appropriate behavior |
|---|---|
| Same key, same content after commit | Return viewable status; do not change credential again |
| Same key with different account or payload | Reject conflict; do not overwrite old operation |
| Two instances receive same key concurrently | Durable mechanism arbitrates; only one effect is accepted |
| Two different keys use the same grant | Single-use property of the grant still blocks the second action |
| Response lost after commit | Look up operation; do not reopen recovery grant |
| Old worker continues after losing lease | Write path checks ownership version or equivalent mechanism |
| External party may have finished before timeout | Reconcile by identifier before repeating side effect |
| Event redelivered | Consumer handles duplicate per contract; does not emit new command |
| Result contains secret no longer allowed to return | Do not re-issue or reveal secret merely for knowing the key |
| Recovery grant expired before execution | Retry does not extend or bypass time conditions |
| Deduplication cache record expired | Grant constraint and durable state still prevent replay |

Core mistakes include treating the key as an access credential, deduplicating only in memory, generating a new key on every retry, or storing a processed flag separately from sensitive effects without a consistency mechanism.

An idempotent recovery command requires proper intent identification, content binding, valid execution authority, and result storage where the effect is owned. When distributed failures occur, retries must locate or continue the same operation per contract, rather than creating extra password, MFA, or passkey resets outside the original decision.
