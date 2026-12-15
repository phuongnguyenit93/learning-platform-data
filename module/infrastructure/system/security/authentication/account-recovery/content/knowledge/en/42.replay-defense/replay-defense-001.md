# Recovery request replay — Preventing replay of account recovery requests

A password reset request can be re-sent because the user clicks twice, the browser retries after a connection drop, or an attacker obtains a copy of the token. If the server only checks that the token is not expired and then applies the change, the same proof can unlock multiple password changes, MFA removals, or new authentication method enrollments.

**Recovery request replay** is the resubmission of a previously issued recovery request or proof to cause the system to perform an additional effect. The problem is not merely detecting two identical HTTP requests. The system must ensure that a recovery privilege can only be used within the right scope, in the right state, and for the exact number of times specified.

This lesson uses the password reset flow as an illustration. The principles regarding state transitions, race conditions, and privilege binding also apply when recovering MFA, passkeys, or authenticator devices; the required proof for each type of recovery must still be determined separately based on risk.

## 1. Distinguishing replay from related issues

| Phenomenon | Example | Mechanism to address |
| --- | --- | --- |
| Post-success replay | Resubmitting an already-used token to set another password | Consumed state and proof validity |
| Concurrent replay | Two servers processing the same still-valid token simultaneously | Conditional updates, locks, and transactions |
| Legitimate retry | The server committed, but the client did not receive the response | Idempotency semantics and result determination capability |
| Resending the initiation request | Repeatedly calling the forgot-password function | Abuse prevention, send limits, and re-issuance policy |
| Token guessing | Trying many values that were never issued | Entropy, attempt limits, and secret protection |
| CSRF | Forcing a browser to send an unintended action | Session binding and request origin controls |

One control does not replace all others. HTTPS does not turn a token into single-use. A CSRF token does not prevent someone who already holds a recovery token from sending a request themselves from another client. Rate limiting does not guarantee that only one of two parallel requests succeeds.

In particular, an HTTP status code or the POST method does not automatically create replay resistance. That property must be enforced by server-side state and business rules.

## 2. Typical mistake: checking first, recording usage later

An error-prone approach is:

```text
1. Read the token and see used = false.
2. Check the expiration time.
3. Change the password.
4. Write used = true.
```

If two requests A and B interleave:

| Time | Request A | Request B |
| --- | --- | --- |
| T1 | Reads token as unused | |
| T2 | | Reads token as unused |
| T3 | Writes new password A | |
| T4 | | Writes new password B |
| T5 | Marks token as used | |
| T6 | | Marks token as used |

Both checks were true at the time of reading. The flaw lies in the fact that the condition check and the state mutation are not coordinated atomically.

If A is the account owner and B is the attacker, the final password may be the one chosen by B. Marking the token as used at the end does not undo the impact that already occurred.

A lock on a Java object or a `synchronized` variable only coordinates threads sharing that same object. It does not protect a system with multiple processes, multiple instances, or multiple request ingestion points.

## 3. Defining precisely what must be guaranteed

For the password reset example, the following invariants can be established:

1. A recovery grant allows at most one successfully committed credential change.
2. The grant must belong to the right account and the right purpose.
3. An expired, cancelled, or stale-security-version grant must not authorize access.
4. Grant consumption and credential modification must either succeed together or roll back together.
5. A successful recovery does not leave behind an intermediate privilege that can continue changing credentials.
6. A retry does not create an additional business effect or re-issue an already-ended privilege.

"Single-use" here is defined in terms of **committed effect**, not the number of times the server receives a packet. If a transaction fails before commit and there are no irreversible external side effects, a subsequent attempt may still be valid according to policy.

The first invariant does not guarantee the account owner will win the race. If an attacker uses a stolen token first, replay defense may simply cause the account owner to be rejected on the next attempt. Protecting the delivery channel, preventing phishing, and appropriate verification remain necessary.

## 4. Modeling the lifecycle of a recovery privilege

In this lesson, a **recovery request** is the record of the workflow, while a **recovery grant** is the limited privilege issued after a verification step. A request can have multiple steps; a token in an email does not necessarily grant immediate permission to complete every step.

For a grant used directly for password reset, a simple model is:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Issue grant
    PENDING --> CONSUMED: Complete change in transaction
    PENDING --> EXPIRED: Exceed expiration time
    PENDING --> CANCELLED: Cancel or invalidate by policy
    CONSUMED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

There is no state transition from `CONSUMED` back to `PENDING`. Resending the email also does not revive an already-consumed grant.

A cleanup job may update the state to `EXPIRED` after the actual expiration time. The completion endpoint must still compare `expiresAt` itself; a grant must not be considered valid merely because the job has not run yet.

If the flow has a step to "exchange an email token for a recovery session," that exchange is a separate privilege transfer. The source token must not continuously spawn multiple sessions, and the created session must also be scoped and bounded so it does not become a reusable entry point.

## 5. Data to bind to the grant

An illustrative model:

```text
RecoveryGrant
  id
  accountId
  purpose
  tokenDigest
  state
  issuedAt
  expiresAt
  consumedAt
  securityEpochAtIssue
  recoveryRequestId
```

The fields serve different roles:

| Field | Role |
| --- | --- |
| accountId | Restricts which account can be affected |
| purpose | Distinguishes password reset, MFA recovery, or other operations |
| tokenDigest | Looks up the proof without storing the raw token in the grant table |
| state | Indicates whether the grant can still be consumed |
| expiresAt | Limits the time window of use |
| securityEpochAtIssue | Binds to the account's security version |
| recoveryRequestId | Links the workflow and internal audit trail |

OWASP recommends that recovery tokens be generated with a secure random generator, be sufficiently unpredictable, be stored securely, be time-limited, and be single-use. These are complementary properties. See [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

In the illustrative design, the random token has high entropy and `tokenDigest` has a unique constraint. A record ID must not be treated as a privilege-granting secret. For short OTP codes, storing a plain hash does not by itself prevent brute-forcing the entire code space if data is leaked; appropriate protection such as a server-keyed MAC along with attempt controls is required.

A signed token can still be replayed intact. A signature proves the data has not been tampered with under assumptions about the key; it does not remember that the privilege has already been used. If self-contained tokens are used, there must still be a mechanism to enforce consumption or invalidation of the corresponding privilege.

Do not take `accountId` or `purpose` sent by the client and treat them as trusted information. The server must verify them against the issued grant. A password reset token must not be usable at an MFA removal endpoint merely because it belongs to the same account.

## 6. Atomic consumption: conditional update

The SQL below illustrates an operation in PostgreSQL 16. It is one part of a business transaction, not a complete endpoint:

```sql
UPDATE recovery_grant
SET state = 'CONSUMED',
    consumed_at = clock_timestamp()
WHERE token_digest = :token_digest
  AND account_id = :account_id
  AND purpose = 'RESET_PASSWORD'
  AND state = 'PENDING'
  AND expires_at > clock_timestamp()
  AND security_epoch_at_issue = :current_security_epoch
RETURNING id, recovery_request_id;
```

Parameters are bound via the data access library. `:account_id` must be established from the server-side grant record; `:current_security_epoch` is read from the account record locked within the same transaction.

If the statement returns **no rows**, the service must not proceed with changing the password. Only if one row is returned does the transaction have the authority to perform the corresponding change step. A unique constraint on `token_digest` helps ensure multiple grants cannot be matched by the same token.

In PostgreSQL under Read Committed isolation, a concurrent UPDATE may wait for the transaction currently modifying the row; after that transaction commits, the WHERE condition is re-evaluated against the newly updated row version. Therefore, the `state = 'PENDING'` condition is a critical part of this pattern. See [Transaction Isolation](https://www.postgresql.org/docs/16/transaction-iso.html).

After A commits the `CONSUMED` state, B no longer matches the condition. If A rolls back, A's consumed state also rolls back. B can only proceed if the remaining conditions are still valid.

This pattern does not mean every database management system behaves identically to PostgreSQL. When using another data store, clearly determine the conditional write primitives and consistency guarantees that store provides.

### Where is time checked?

The example uses database time at the consumption step. PostgreSQL distinguishes `CURRENT_TIMESTAMP`, which is tied to the start time of the transaction, from `clock_timestamp()`, which reflects the actual time when called. See [Date/Time Functions — Current Date/Time](https://www.postgresql.org/docs/16/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

The illustrative policy is that the grant must still be valid at the time the consumption update executes after acquiring the account lock. This is not a guarantee that the commit occurs before the exact millisecond of expiration. Transactions should be short and must not contain calls to external providers.

## 7. The transaction must cover the business effect

Atomic token consumption alone is not enough if the password change happens in a different transaction. Two failure states can occur:

- The token is consumed, but the password has not changed.
- The password has changed, but the token is still usable.

An illustrative organization is:

```text
Before transaction:
    Validate input structure and password policy.
    Prepare password hash using the service's password storage mechanism.
    Do not log the token or password.

Within a single transaction:
    Look up accountId from tokenDigest.
    Lock the account record.
    Read current securityEpoch.
    Consume the grant via conditional UPDATE.
    If no valid grant: roll back.
    Update password hash.
    Increment securityEpoch.
    Cancel old recovery grants per policy scope.
    Write audit and outbox events.
    Commit.

After commit:
    Return appropriate result to client.
    Outbox worker sends change notification.
```

Policy checks that depend on account state must be re-verified inside the transaction when necessary. Do not hold the account lock while running a slow hashing operation or waiting on an email-sending API.

Locking the account with `SELECT ... FOR UPDATE` is one option to coordinate related changes. Row locks are held for the duration of the transaction; transactions requiring conflicting locks must wait. See [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/16/explicit-locking.html#LOCKING-ROWS).

All code paths that modify security state must follow the same locking convention, such as **account first, grant second**. If another path acquires locks in reverse order, deadlocks may occur. When encountering concurrency or deadlock errors, roll back and apply a bounded retry policy; do not remove validation conditions just to "let the request go through."

Do not send a confirmation email before commit and then rely on the email to decide the transaction is done. Writing an outbox record in the same transaction decouples external side effects from the credential change decision. Message delivery can still be duplicated; consumers must handle events by event ID if duplicate effects need to be constrained.

## 8. Two different tokens can still cause business replay

Suppose a user has two grants T1 and T2 for the same account:

```text
09:00  T1 is issued when securityEpoch = 18.
09:02  T2 is issued when securityEpoch = 18.
09:05  T1 changes password successfully; securityEpoch increments to 19.
09:06  T2 is submitted to change password again.
```

T2 has never been used. If only per-token `CONSUMED` flags are checked, T2 might still be valid. This is a stale leftover privilege after a security state change.

In the illustrative policy, a successful recovery terminates recovery privileges belonging to older epochs. Therefore T2 is rejected because `securityEpochAtIssue = 18` no longer matches the account.

Two completion requests using T1 and T2 must also coordinate through the same account lock. The winning request increments the epoch; the waiting request reads the new epoch and is no longer eligible. Updating two separate token rows without account-level coordination does not guarantee this.

The grant issuance flow must also read the epoch consistently with account changes. A grant issued after recovery completes can belong to the new epoch and be a valid new request under policy; one cannot block all future requests merely by terminating old grants.

Whether to use one global epoch or separate versions for password, MFA, and recovery is a design choice. A single shared epoch is easier to reason about but may invalidate more privileges than necessary. Separate versions require clearly specifying which changes invalidate which privileges.

## 9. Safe retries and idempotency

After commit, the connection may drop before the response reaches the client:

```text
Client sends completion request.
Server changes password and commits.
Response is lost in transit.
Client does not know the outcome and resends.
```

From a replay-defense perspective, the second request must not trigger another password change. From a user-experience perspective, the user needs a way to know the previous action already completed.

RFC 9110 defines idempotency in terms of the intended effect of repeated requests and notes that automatically retrying non-idempotent methods requires an appropriate basis. A POST does not inherently carry that semantics. See [HTTP Semantics, section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

### Simple approach: do not re-execute the effect

The endpoint can reject an already-used grant with a generic message, then guide the user to sign in normally or start over if needed. This approach easily preserves invariants, even though the client may not know for certain why the subsequent attempt was rejected.

Do not specifically return "account X's token was used at time Y" to anyone holding the token string, as that may disclose internal information.

### Approach with an idempotency record

A system that needs clearer retry confirmation can use a record:

```text
OperationRecord
  operationId
  scope
  idempotencyKeyDigest
  requestFingerprint
  recoveryRequestId
  state
  safeResult
  expiresAt
```

Illustrative rules:

- The idempotency key is bound to the exact operation and recovery context, without an arbitrary global scope.
- There is a unique constraint on scope and key; two concurrent requests cannot create two operations.
- The same key with matching data may receive back the committed safe result.
- The same key with different data is rejected and must not re-run with a new password or credential.
- The operation and credential change are committed together in the same transaction or a defined consistency protocol.
- The stored result does not contain tokens, passwords, full login sessions, or still-active recovery privileges.

If the fingerprint covers sensitive data, do not store a plain hash of the password as a retry fingerprint. A keyed MAC over a canonicalized representation with a bounded retention period can be used, while still protecting the key and data; the fingerprint must never be used as an identity verification mechanism.

An idempotency key is only a tool to prevent duplicate execution. A caller must not receive another person's operation data merely by guessing a key.

More importantly, an expired idempotency record does not make an already-consumed grant valid again. Privilege and security state information still govern authorization.

## 10. Distinguishing message resends from issuing new privileges

The recovery initiation endpoint typically receives only an account identifier. Users cannot be required to have fully proven their identity before requesting recovery, so this endpoint needs dedicated abuse controls.

There are two distinct behaviors:

| Behavior | Meaning |
| --- | --- |
| Resending the message of a pending request | Repeating the same workflow according to delivery policy |
| Issuing a new grant | Creating a privilege with a new lifecycle and secret |

If every retry of a "resend" button generates a new token and extends the expiration, an attacker can keep a recovery flow open indefinitely or flood the user with indistinguishable messages.

An illustrative design may:

- Use cooldowns between sends and budgets per account, channel, and request source.
- Preserve the original grant expiration when only resending the same message.
- When actually issuing a new grant, clearly specify whether the old grant remains valid or is cancelled.
- Avoid locking the account solely because of multiple initiation requests.
- Return appropriate responses to limit account enumeration.
- Limit the number of pending workflows and provide a way to proceed when emails arrive late.

If a "only the latest token is valid" policy is chosen, an outsider who knows the email address can repeatedly generate new tokens to invalidate the account owner's token. Therefore, the grant replacement policy must be designed alongside abuse controls; invalidating old tokens after every unauthenticated public call cannot be treated as a complete solution.

Idempotency for legitimate client retries can reduce duplicate sends. It does not stop an attacker from generating endless new idempotency keys; resource limits remain necessary.

## 11. Multi-instance systems and multiple data stores

Consumption state must take effect across every instance accepting the operation. A local cache recording "used" does not protect other instances.

Common pitfalls:

| Design | Gap |
| --- | --- |
| Reading grants from a lagging replica | May read a stale PENDING state |
| Locking in Redis then writing credentials in a separate database | A failure between the two can leave token and credential out of sync |
| Keeping the list of used tokens only in RAM | Restarting loses history |
| Multiple regions accepting writes independently | The same token may be accepted before data converges |
| Temporarily bypassing checks when the state store is down | Outage becomes a bypass path for replay defense |

A simple option is to co-locate the consumption decision and the credential change in a single place with consistent transactions. If multiple services or multiple regions are used, the authoritative decision point for the account and the coordination protocol must be defined before promising a "single-use" property.

Do not assume a time-bounded distributed lock is sufficient. A process may stall, the lock may expire, and another process may proceed while the old process is still running. If the architecture requires leases, writes from a stale lease holder must be prevented, such as via fencing enforced by the target store.

When authoritative state cannot be checked or updated, the safe choice for credential-changing operations is not to apply the change and to return a retryable error. Read-only mode or guidance pages can still operate within a scope that grants no additional privileges.

### Backup restores can also resurrect old privileges

If a backup contains a grant in `PENDING` state while in reality that grant was used after the backup timestamp, restoring the backup can restore both the old grant and the old epoch.

Therefore, disaster recovery procedures must consider cancelling pending grants, invalidating related sessions, or using a recovery generation managed outside the rolled-back state. This is a data freshness problem and cannot be solved solely by signatures on tokens.

## 12. Recovery sessions are also replayable privileges

A single-use token may be exchanged for a recovery session cookie. If that cookie can be reused indefinitely to register passkeys, single-use enforcement on the source token only protects part of the flow.

A recovery session needs a clear scope:

- Belongs to the right account, request, and purpose.
- Has an expiration enforced on the server.
- Only permits the authorized recovery steps.
- Is terminated or invalidated upon workflow completion.
- Does not automatically become a full login session merely because an email was received.

OWASP emphasizes that session invalidation must be enforced server-side, and the session ID must be rotated when privilege levels change. See [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

For sessions or access tokens containing an epoch, the authorization check must actually compare against current state as required by the service. If an API only verifies a JWT's signature and expiration, incrementing a number in the database does not automatically reject old JWTs.

When recovering due to suspected account compromise, policy must also address old sessions and exposed authentication methods. Changing a password while leaving an attacker's session able to change recovery channels can result in losing control again.

Any revocation delay caused by caching must be described honestly. If the system requires immediate blocking of sensitive actions, that step must check sufficiently fresh state; immediate revocation must not be claimed while APIs still accept stale data.

## 13. Partial failures and desired outcomes

| Failure point | Correct state in illustrative design |
| --- | --- |
| Invalid input before transaction | Credential unchanged, grant not consumed successfully |
| Grant updated but transaction rolls back | Both credential and grant return to pre-transaction state |
| Commit succeeds but response is lost | Effect remains single-time; retry does not change credential again |
| Post-commit email send fails | Do not revert credential solely due to email failure; outbox continues processing |
| Two requests with same token | At most one transaction completes validly |
| Two grants in same epoch for one account | Locking convention and epoch increment block old privilege after success |
| Source token exchanged for scoped session | Cannot be re-exchanged for more privileges; target session also has its own lifecycle |

These outcomes are goals of the illustrative architecture, not automatic properties of every database or framework.

Special attention is required for calls to external systems. If the service already changed an authenticator at an external provider and the local transaction then rolls back, the system is no longer within an "all effects in one transaction" model. In that case, an intermediate state protocol, business locks, or coordination with the provider's idempotent API is required; external effects must not be hidden merely by resetting a local flag.

## 14. Operational trail and response handling

An internal event can record:

```json
{
  "event": "RECOVERY_GRANT_REJECTED",
  "requestId": "internal-request-id",
  "accountRef": "pseudonymous-account-reference",
  "purpose": "RESET_PASSWORD",
  "internalReason": "ALREADY_CONSUMED",
  "operationRef": "internal-operation-id"
}
```

Do not log tokens, recovery codes, passwords, or URLs containing secrets. Correlation IDs must also have access controls and defined retention periods.

Detailed reasons can be distinguished internally such as `EXPIRED`, `ALREADY_CONSUMED`, `EPOCH_MISMATCH`, or `PURPOSE_MISMATCH`, while public responses use appropriate generic wording.

Multiple rejections immediately after a success can be caused by legitimate retries, multiple browser tabs, or intentional replay. Do not infer an attack from a single signal alone. Conversely, a token being used successfully only once does not prove the successful user was the legitimate owner.

Messages to users should state how to proceed: sign in via the normal flow, submit a new request, or contact official support. Never ask users to send their token to staff to "check for replay."

A sound anti-replay design preserves both properties: old proof cannot generate additional privileges, and legitimate users still have a way to determine the outcome or continue after a network error.

## References

- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): properties of recovery tokens.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and invalidation.
- [RFC 9110, section 9.2.2 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): idempotency semantics and HTTP retries.
- [PostgreSQL 16 — Transaction Isolation](https://www.postgresql.org/docs/16/transaction-iso.html): behavior of concurrent updates.
- [PostgreSQL 16 — Explicit Locking](https://www.postgresql.org/docs/16/explicit-locking.html): row locking and transaction coordination.
- [PostgreSQL 16 — Current Date/Time](https://www.postgresql.org/docs/16/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT): semantics of date/time functions.
