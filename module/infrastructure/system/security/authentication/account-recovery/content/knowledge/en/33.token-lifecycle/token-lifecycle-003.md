# Token consumption event

## 1. What does a token consumption event record?

In account recovery, a **token consumption event** is a domain event recording that a token has been successfully used for the exact action for which it was authorized, and that the token's usage permission has ended. This event connects three parts of the system: the security decision, the account state change, and operational evidence.

For example, a user loses their password, receives a recovery link, and submits a new password. When the password-change transaction commits together with marking the token as used, the system can record a `RecoveryTokenConsumed` event. Clicking the link or entering the correct token is not enough to conclude that action occurred.

Recovery tokens need an expiration time and must be invalidated after use. This requirement is stated in the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). In this lesson, we build an illustrative design to enforce that requirement while recording reliable events; the event names and schemas below are design choices, not a protocol standard.

Distinguish the following concepts:

| Concept | Meaning | Does it prove the token was successfully consumed? |
| --- | --- | --- |
| Token presented | The server receives the token from a request | Not yet |
| Token validated | The token passes applicable checks at check time | Not yet; state may change before update |
| Consumption attempted | The system begins the operation to use the token | Not yet; the transaction may fail |
| Token consumed | Token usage permission moved to a terminal state and the corresponding transaction committed | Yes, within the event's contract |
| Recovery completed | The entire recovery flow has met completion conditions | Only when this consumption step is the final step of the flow |

A token consumption event also does not by itself prove the sender is the legitimate account owner. If an attacker steals the token, the consumption operation can still succeed technically. Identity assurance comes from the overall recovery policy: verified evidence, risk checks, token permissions, and additional conditions.

## 2. Defining the consumption boundary by purpose

Before writing code, answer: **which action does the token authorize completing?** The consumption moment must be tied to that action.

| Token purpose | Consumption boundary in an illustrative design | What must not be inferred |
| --- | --- | --- |
| Password reset | New password is saved and token is invalidated in the same transaction | The user is signed in or old sessions are revoked everywhere |
| Exchange token for recovery grant | Token is invalidated simultaneously while a limited grant is durably created | Password has changed or the recovery flow is finished |
| Confirm evidence in lost-MFA workflow | Evidence is recorded in the right recovery flow and token cannot be reused | Sufficient permission to remove MFA or skip a waiting period |
| Confirm passkey or device recovery step | The token-authorized step has completed per policy | A new key is validly registered, unless that is the committed action itself |

A **recovery grant** in the example is a temporary server-managed authorization usable only for specific recovery operations. If choosing an exchange-token-for-grant model, govern the grant's own lifecycle: lifetime, scope, flow binding, and reusability. Simply transferring permission from a token to a grant without these controls creates another bearer credential prone to abuse.

Never consume a token simply because a `GET` request opens the password reset page. Email scanners, link previewers, or browsers may fetch the URL before the user acts. The landing page should lead to a confirmation step; the state-changing action uses an intentional request with CSRF protection matching the authentication or cookie mechanism in use.

Choosing `POST` does not by itself prove user intent. The server must still validate input data, token permissions, recovery flow state, and security conditions.

## 3. State model and invariants

A simple model can persist explicit states:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issue token
    ACTIVE --> CONSUMED: Authorized action commits
    ACTIVE --> REVOKED: Revoked or superseded
    ACTIVE --> EXPIRED: Lifetime elapsed
```

In an alternative implementation, `EXPIRED` is derived from `expires_at`, without needing a job to update each row as the clock passes the deadline. Either way, acceptance conditions must check server-side time.

Core invariants of the design:

1. A token produces at most one successful consumption state transition.
2. The token is bound to the exact account, tenant if any, recovery flow, and purpose.
3. The token-authorized action and the consumed state are committed together when in the same transactional database.
4. A rolled-back transaction must not leave an externally valid success event.
5. Event redelivery must not cause consumers to repeat side effects.
6. A consumed token must not be restored to `ACTIVE` to handle email delivery failures, broker errors, or user retries.

Token acceptance conditions can be expressed as:

```text
token exists and matches presented secret
AND matches tenant, account, recovery flow, and purpose
AND not consumed
AND not revoked
AND not expired at chosen decision time
AND recovery flow still allows the action
AND mandatory verification/risk conditions are met
```

Do not take `account_id`, `purpose`, or approval status sent by the client as truth. The server must derive or verify them against the token record and verified context. A `PASSWORD_RESET` token must not be accepted at an MFA-removal endpoint merely because it belongs to the same account.

For short codes like OTPs, attempt limits and brute-force protections are also required. A `consumed_at` field does not replace those controls.

## 4. Preventing two requests from consuming the same token

An error-prone approach is checking and then updating in two unprotected operations:

```text
Request A reads token: unused
Request B reads token: unused
Request A changes password
Request B changes password
Both mark the token used
```

That a request read a valid state does not mean it won the right to use it. The winning decision must lie in an atomic update operation or a row-locking transaction.

In PostgreSQL under `READ COMMITTED`, an `UPDATE` encountering a row being updated by another transaction may wait; once the other transaction commits, the `WHERE` condition is re-evaluated against the new row version. This mechanism supports conditional updates such as `consumed_at IS NULL`; it does not automatically protect all business conditions located in other tables. See [PostgreSQL Transaction Isolation documentation](https://www.postgresql.org/docs/18/transaction-iso.html).

### 4.1. Illustrative transaction for password reset

Suppose the token, account, recovery flow, and outbox live in the same database. The server has already validated password format and computed the password hash before opening the transaction to avoid holding locks during CPU-intensive work. Checks that may vary with account state must still be re-confirmed inside the transaction.

A possible processing order:

```text
BEGIN
  Lock account by server-verified account_id.
  Lock corresponding recovery flow.
  Lock corresponding token record.

  Confirm account and recovery flow still allow password reset.
  Re-evaluate relevant mandatory risk conditions.

  Conditionally update to consume the exact token.
  If not exactly one row updated: ROLLBACK, reject.

  Save new password hash and increment account credential_version.
  Mark recovery flow completed per expected state/version.
  If any mandatory update fails: ROLLBACK.

  Write success audit and outbox record.
COMMIT

Return success only after COMMIT.
```

Lock ordering must be consistent across related consumption, token revocation, and recovery completion paths. Locking only the token does not prevent another flow from changing policy, locking the account, or cancelling the recovery flow elsewhere. If using optimistic locking instead of row locks, include the versions of related objects in update conditions and roll back everything on version mismatch.

Example consumption statement after acquiring required locks:

```sql
UPDATE recovery_token
SET consumed_at = clock_timestamp(),
    consumption_id = :consumption_id
WHERE id = :token_id
  AND tenant_id = :tenant_id
  AND account_id = :account_id
  AND recovery_flow_id = :recovery_flow_id
  AND purpose = 'PASSWORD_RESET'
  AND token_digest = :token_digest
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > clock_timestamp()
RETURNING id, account_id, recovery_flow_id,
          consumed_at, consumption_id;
```

This is part of the transaction, not the entire endpoint:

- Identifier parameters have been server-verified against the token and flow; `token_digest` is computed from the received token, never taken directly from the client.
- `consumption_id` is an identifier for the successful state transition; it is not a secret authorizing recovery.
- All operations use the same connection/transaction. Never update the password in an independent transaction.
- Zero rows returned means the request did not win consumption rights. Do not proceed to change the password and do not emit `RecoveryTokenConsumed`.
- Expiration is checked at the consumption decision after locks are acquired. Do not use a cached timestamp from request arrival if lock waiting may take time.
- The returned `consumed_at` is used as the event occurrence time; do not substitute the time the broker receives the message.

In this model, once the transaction commits, the token is unusable, the password hash has changed, and the event is durably recorded. If saving the password, completing the flow, or writing the outbox fails, all changes must roll back. The token may remain valid after a rollback if it still meets expiration and policy; a failed request must not be described as a successful consumption.

Unique constraints can be placed on non-null `consumption_id` and on `(event_type, token_id)` in the outbox if the contract specifies one consumption event per token. These constraints help catch programming bugs but do not replace update conditions and transactions.

### 4.2. Two valid requests arriving close together

Suppose A and B submit the same token:

1. A acquires locks first, performs the change, and commits.
2. B acquires locks afterward, sees the token already consumed or the conditional update returns zero rows.
3. B does not change the password and does not create a new consumption event.

If A rolls back, B can proceed and succeed after re-checking conditions. Single-use applies to **committed consumptions**, not every request that begins processing.

If the database reports a deadlock or serialization failure, roll back the transaction and retry only with bounds when the error type permits. Never bypass token checks to force a retry to succeed.

## 5. Recording the event in the same transaction via outbox

Another failure mode arises when database writes and message sending are two independent operations:

| Execution order | Failure scenario | Consequence |
| --- | --- | --- |
| Commit token first, send message later | Process crashes after commit but before sending | Token is used, but downstream misses the event |
| Send message first, commit token later | Commit fails | Consumers receive a success notice for an action that never happened |

**Transactional outbox** closes this gap by persisting business changes and the event record in the same transaction. A relay reads committed records to dispatch them. Messages can still be redelivered, so consumers must handle them idempotently. This mechanism is described in [AWS Prescriptive Guidance on transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

```mermaid
sequenceDiagram
    participant U as User
    participant S as Recovery Service
    participant D as Database
    participant R as Outbox Relay
    participant C as Consumer

    U->>S: Submit token and new password
    S->>D: BEGIN, lock and verify conditions
    S->>D: Consume token, change password, write outbox
    D-->>S: COMMIT succeeds
    S-->>U: Notify completion
    R->>D: Read committed event
    R->>C: Send RecoveryTokenConsumed
    C->>C: Check event_id and process
```

The relay may send a message successfully and crash before recording delivery progress. The next run will resend the same event. Therefore:

- Keep `event_id` unchanged on resend; do not generate a new business event per delivery attempt.
- Consumers record processed markers, such as a unique `(consumer_name, event_id)` key.
- If the side effect updates the consumer's own database, the update and processed marker should be in the same transaction.
- If the side effect calls an email provider or external service, add recipient-side idempotency or a state-managed delivery queue. Recording a marker only before or after the call still leaves a failure window without proper coordination.

Do not conflate "one token state transition" with "one broker message delivery." The design goal is a single business outcome even when delivery may repeat.

## 6. Event data contract

An illustrative payload:

```json
{
  "event_id": "c7d92a44-e987-4c3d-97c0-b17c92a98b51",
  "event_type": "RecoveryTokenConsumed",
  "schema_version": 1,
  "occurred_at": "2026-11-23T08:15:30Z",
  "tenant_id": "tenant_042",
  "account_id": "account_981",
  "recovery_flow_id": "recovery_752",
  "token_record_id": "tokenrec_416",
  "consumption_id": "consume_635",
  "purpose": "PASSWORD_RESET",
  "authorized_action": "PASSWORD_REPLACED",
  "credential_version": 18,
  "correlation_id": "request_209"
}
```

Values are dummy data. `token_record_id` only identifies an internal record, **not the token or part of the token**. Knowing this identifier must not allow performing a recovery operation.

Several fields need clear semantics:

| Field | Role |
| --- | --- |
| `event_id` | Immutable identifier to recognize an event upon duplicate delivery |
| `schema_version` | Tells consumers the payload structure version |
| `occurred_at` | Time the consumption decision was persisted in the committed transaction |
| `recovery_flow_id` | Links to the corresponding verification and approval flow |
| `purpose` | Permission the token was granted |
| `authorized_action` | Action actually committed at the consumption boundary |
| `credential_version` | Credential version after the change, if the design uses this mechanism |
| `correlation_id` | Links request traces with audit and outbox; does not replace `event_id` |

Do not include the following data in payloads, application logs, tracing spans, or metric labels:

- Raw tokens, OTP codes, backup codes, and full recovery links.
- New passwords, password hashes, recovery grants, or session cookies.
- Token digests if consumers have no defined security need for them.
- Identity documents, verification photos, or personal data unnecessary for consumer side effects.

Even account and flow identifiers require access control, retention limits, and tenant scoping. Do not broadcast all sensitive audit events to every consumer merely because they share a message broker.

Consumers must authenticate the producer and accept only event types they are authorized to process. A payload submitted by a client to an endpoint must not be treated as proof of token consumption. Topic or queue permissions, authenticated transport channels, and producer service authorization are part of the trust boundary.

## 7. Retries, replays, and uncertain commit outcomes

Three scenarios easily conflated:

### 7.1. A second request attempts to reuse the token

If the token is already consumed, the new request must not again receive permission to change the password or modify authentication factors. The endpoint returns a safe response and guides the user to start over if needed.

Do not disclose externally whether a specific account exists or at what exact time a specific token was used. Internally, the system can record the rejection reason at an appropriate level of detail for investigation.

### 7.2. Client loses the response after commit

For example, the transaction succeeded, but the HTTP connection dropped. The user resends the same request and encounters an already-used token.

This can be handled under one of two policies:

- Return a message that the token is no longer usable, guiding the user to sign in or restart the flow as appropriate.
- Use an idempotency contract: persist the operation identifier and a protected fingerprint of the request data, binding them to the corresponding token/flow/context within the same transaction. Valid retries receive only confirmation of the saved outcome.

Under the second policy, the same idempotency key with different content must be rejected. Never store plaintext passwords for comparison; if payload binding is needed, use a fingerprinting mechanism designed not to create an offline password-cracking target. Replayed responses must not contain new secrets, login sessions, or reusable recovery permissions.

A client-supplied idempotency key is not proof of identity. The system must still check bindings against the verified operation and context.

### 7.3. Server does not know whether commit succeeded

When database connectivity drops right at commit time, do not assume the transaction rolled back. Once connectivity recovers, look up the durable outcome via the operation identifier, `consumption_id`, token state, and related business data per the designed contract.

Do not perform another password change just to "be sure it worked," do not create a new `event_id` for an old outcome, and do not revert the token to unused. If the outcome cannot yet be determined, return an appropriate status so the client does not accidentally trigger an unintended new operation.

## 8. Relationship to sessions and authentication factors

A token consumption event can trigger security notifications, risk evaluation, or state synchronization. However, mandatory controls to prevent unauthorized access must take effect at the committed boundary, not merely wait for a consumer running in the future.

For example, when changing a password, the transaction can increment `credential_version`. Sessions carrying an old version are rejected if the authentication layer checks against the currently active version. If that layer uses caching, account for propagation lag and refresh policy: incrementing a version in the database does not prove every session on every node is blocked immediately.

Similarly, if revoking refresh tokens in another system via async messaging, a synchronization window exists. Explicitly determine whether that window is acceptable and what centralized checks or access restrictions compensate for it. An event written to an outbox is not proof that remote revocation has completed.

For lost MFA or passkeys, an email verification token is typically only one piece of evidence in the workflow. Consuming that token does not by itself authorize:

- Removing all existing authentication factors.
- Registering a new factor without workflow checks.
- Bypassing mandatory waiting periods or approvals.
- Creating a session with an assurance level equivalent to a prior strong login.

If a flow has multiple steps, emit events reflecting each specific outcome, such as `RecoveryEvidenceConfirmed`, `RecoveryTokenConsumed`, and `AccountRecoveryCompleted`. Do not name an event as account completion for a step that only recorded evidence.

## 9. Using events for operations and anti-abuse

Track successful consumptions, rejections, outbox lag, and duplicate message deliveries. Keep units accurate when reading metrics:

- Count business events by unique `event_id` so relay retries do not artificially inflate recovery counts.
- Distinguish requests rejected for an already-used token from consumers receiving a redelivered old message.
- Never use tokens, account IDs, or flow IDs as unbounded-cardinality metric labels.
- A single retry after network loss can be normal behavior; repeated token reuse attempts across different contexts are a signal worth investigating.
- Monitor outbox backlog because a token may be consumed while the security notification has not yet reached the user.

Failed attempts can be logged as a `RecoveryTokenConsumptionRejected` audit record with a controlled internal reason. This is attempt data and must not be mixed with successful consumption events. Anti-abuse must combine rate limiting, attempt limits, and risk policies—not rely solely on post-success message processing.

For sensitive changes, notifying the user through an appropriate channel helps detect unintended recovery. Notifications must not re-include recovery tokens or new secrets, and notification delivery failures must never reactivate a used token.

## 10. End-to-end example: password change with two requests and a redelivery

Suppose the recovery flow has met required verification conditions. Token `T` authorizes resetting the password once and has not expired.

| Time | Sequence of events | Meaningful state |
| --- | --- | --- |
| 08:15:29 | A and B submit token T nearly simultaneously | Two attempts, not two usage permissions |
| 08:15:30 | A acquires locks, checks conditions, and updates token | Changes remain inside the transaction |
| 08:15:30 | A saves new password, increments version, writes outbox, and commits | One successful consumption; event E1 exists |
| 08:15:31 | B proceeds and fails the unused-token condition | B is rejected; no consumption event E2 |
| 08:15:32 | Relay sends E1; consumer processes and records marker | Side effect recorded per consumer contract |
| 08:15:33 | Relay resends E1 after delivery-ack failure | Consumer recognizes E1 as processed and does not repeat side effect |

If the commit row is replaced by a rollback, A's token, password, and outbox changes do not exist as a successful outcome. B can succeed after re-checking conditions. If E1 only confirmed exchanging a token for a grant, no row in the timeline may imply that the password has changed.

Event boundaries must be precise enough that an operator reading `RecoveryTokenConsumed` knows which permission was used, which action committed, what remains pending, and why that token can no longer grant authorization.