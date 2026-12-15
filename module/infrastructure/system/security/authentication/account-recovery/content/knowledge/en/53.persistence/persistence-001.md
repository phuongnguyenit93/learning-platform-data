# Transactional recovery writes

## 1. Why do recovery write operations need transactions?

An account recovery operation typically modifies multiple records: consuming a token, storing a new password, revoking old authentication methods, updating the request, and recording a security event. If each step is committed separately, a failure partway through can leave the system in a dangerous state.

For example, the system may have stored the new password without marking the token as used. Another request could still use that token to modify the account again. Conversely, if the token has been consumed without the password being updated, the user loses the ability to complete recovery with the very link they just used.

The [PostgreSQL documentation on transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html) describes grouping multiple operations into an atomic unit: changes are either committed together or rolled back. In a recovery flow, the exact set of changes that must have this property needs to be chosen carefully.

A transaction protects consistency within the scope of the data it manages. It does not verify identity on its own, does not enforce recovery policy on its own, and does not turn an external email call into an operation that can be rolled back.

## 2. Define the business unit before choosing write commands

Not every multi-minute journey belongs in a single transaction. Each state transition can be its own write unit, with clear preconditions and outcomes.

| Business unit | Changes that may need to be written together |
| --- | --- |
| Challenge creation | Related request or step, challenge verifier, expiration, and notification intent |
| Backup code acceptance | One-time state of the source code, verified evidence, and corresponding event |
| Password reset | Action-scoped token, new password, request state, and policy-driven access invalidation data |
| MFA or passkey replacement | Linking the new method, handling the lost method, step state, and event |
| Recovery completion | Required preconditions satisfied, final state, and security effects within the same storage scope |

The specific list depends on the product model. What matters is stating invariants explicitly, such as:

> Once a password reset operation is recorded as completed, the new password has been stored and the token for that operation can no longer be used to perform another change.

Do not conflate an action-completion token with a backup code that was consumed in an earlier verification step. They may have different one-time boundaries and must be described separately.

## 3. Prepare outside the transaction, decide inside the transaction

A practical design typically divides the work into three parts:

1. Prepare data and perform computations that do not require holding locks.
2. Inside a short transaction, re-read the authoritative state, verify conditions, and apply changes.
3. After commit, return the result and process side effects through a reliable mechanism.

Format validation and hashing the new password can be performed before holding database locks. However, earlier reads of a token, account, or policy must not be assumed to remain true at write time.

Inside the transaction, conditions that can change must be re-checked:

- The request is still active and belongs to the right account, tenant, and purpose.
- The token or evidence is still valid and has not been consumed or revoked outside the permitted scope.
- The recovery session still has permission to perform that exact action.
- The account's security version and policy conditions still match.
- Any required additional conditions have been satisfied.

The timestamp used to evaluate expiration must come from an authoritative source. If the transaction had to wait for locks, do not use a client-supplied timestamp or a stale value captured before waiting. Clearly define that expiration is evaluated when the operation is accepted and keep the write step short enough.

Do not open a transaction and wait for the user to enter an OTP, wait for manual approval, or wait for a remote verification provider. Those activities must be bound to the request through appropriate data and state transitions.

## 4. Password reset transaction example

Suppose request R is in a step permitted to reset the password, token T was issued specifically for this purpose, and the related data resides in the same database.

The following sequence is business pseudocode, not a complete implementation function:

```text
passwordHash = prepare_new_password_hash()

BEGIN
  Lock account, request, and token in a consistent order
  Re-read the current state of the records
  Check account, tenant, purpose, and recovery session permissions
  Check token, expiration, and expected security version
  Check remaining policy conditions

  Consume token with a conditional operation
  Require exactly one token to transition state

  Store passwordHash under appropriate update conditions
  Apply access invalidation changes according to policy
  Transition request to the corresponding completed state
  Write security event and required outbox record
COMMIT

Return confirmed result
```

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) states that recovery tokens must be stored securely, have an expiration, and be invalidated after use. Transaction boundaries must ensure those properties hold even under concurrent requests or mid-flight failures.

An illustrative PostgreSQL token consumption operation:

```sql
UPDATE recovery_token
SET consumed_at = :decision_time
WHERE id = :token_id
  AND recovery_request_id = :request_id
  AND account_id = :account_id
  AND purpose = 'PASSWORD_RESET'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > :decision_time
RETURNING id;
```

Names starting with a colon are bind parameters of the data access layer. `decision_time` is obtained from an appropriate server time source after the locking step; target identifiers are resolved and matched against the authoritative context.

This SQL statement illustrates only one part of the transaction. The server must still verify the token value against a protected verifier, action authorization, tenant scope if applicable, and other business conditions.

If no row is returned, the server must not proceed to store the password and commit normally. An UPDATE affecting zero rows may not raise an SQL error; the application must handle that outcome explicitly. The same applies to other business records: an unexpected affected row count must lead to defined behavior, typically rolling back the entire write unit.

## 5. Transactions do not replace concurrency control

Two transactions can both read an unused token state before either one writes. Merely wrapping a read-then-write sequence in `BEGIN` and `COMMIT` is not enough to eliminate all race conditions.

The [PostgreSQL documentation on isolation](https://www.postgresql.org/docs/current/transaction-iso.html) explains that Read Committed gives each statement a snapshot as of when that statement begins; consecutive reads within a single transaction can still observe different data. The choice of isolation level and write mechanism must match the invariants being protected.

Several mechanisms can be used:

| Mechanism | Role | Things to watch out for |
| --- | --- | --- |
| Conditional update | Only transitions state if conditions still hold | Must inspect the write result |
| Row locking | Serializes writers operating on the same data | All related write paths must follow the protocol |
| Optimistic locking | Detects modified records via a version column | Must include the version condition and handle conflicts |
| Unique constraint | Prevents certain modeled forms of duplication | Does not replace verification or expiration checks |
| Serializable | Detects executions inconsistent with serializability | May require retrying the entire transaction on rejection |

If two different requests use the same source code, locking only the two request rows does not prevent code reuse. One-time state must be protected at the shared source.

If two different tokens are both authorized to modify the same account, the policy must also specify what happens after the first change. An account security version or invalidation of related request/token scopes can be used to prevent an older flow from overwriting a newer change.

Lock ordering should be consistent across processing paths. Do not hold long-lived transactions just to "be extra safe," because prolonged lock holding increases contention and deadlocks.

## 6. Roll back properly, including for rejected outcomes

When storing the new password fails, token consumption within the same write unit must roll back by design. When updating the request fails, the system must not leave credentials changed while the request still appears incomplete.

However, a rejected verification result is a business outcome that must be handled separately from infrastructure errors. For example, an incorrect code may need to increment an attempt counter and record a failure event.

If the application increments the counter and then throws an exception that rolls back the entire transaction, the attempt record can disappear. That would allow a sender to try repeatedly without the counter reflecting the attempts accurately.

One possible design:

- On the verification rejection branch, record the required counter and event, then commit the rejection outcome without changing credentials.
- On the success branch, execute the full sensitive write unit.
- On infrastructure errors, roll back the in-progress unit and return a result consistent with what is known.
- Manage request budgets or anti-abuse controls at the appropriate scope, rather than relying solely on a single transaction succeeding.

Clearly define which counters measure incoming requests, which counters measure actual verification attempts, and how rollback affects them. Do not solve this by committing authorization state separately first and hoping subsequent steps succeed.

Similarly, a "recovery succeeded" event must be tied to the committed change. Operational data about transaction failures can be recorded via another mechanism, but a success history must never be created when the main change was rolled back.

## 7. Email, SMS, and events via transactional outbox

A local SQL transaction cannot automatically roll back an email that has already been sent. If the email is sent before commit, the user may receive a success notification even though the database subsequently rolls back. If the database commits first and the application then calls send directly, the application can crash between the two steps and lose the notification intent.

The [AWS documentation on transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) describes writing business changes and event emission intent in the same transaction, then handling event delivery via a separate component.

Applying this to recovery:

```text
Within the same transaction:
  authentication changes
  request state
  security event
  outbox(event_id, event_type, aggregate_id, minimal_payload)

After commit:
  event dispatcher reads committed outbox entries
  sends to notification system or relevant services
  records progress and retries according to contract
```

An outbox protects against losing recorded intent. It does not by itself guarantee that the user receives an email exactly once. If the process stops after sending but before recording the result, the same event may be sent again.

Use stable event identifiers and appropriate deduplication mechanisms at receiving components. For events affecting the same account, also define ordering or versioning so a delayed notification does not corrupt newer state.

The payload should not contain passwords, OTPs, or tokens merely for resend convenience. Content that genuinely requires secrecy must have its own protection mechanisms and lifecycle; a standard outbox table must not be treated as a secure secret store.

## 8. Sessions and systems outside the transaction boundary

A recovery operation may affect the credential database, session store, caches, or other identity services. They should not all be called "atomic" if only part of them shares a transaction.

For example, incrementing `security_version` on the account can be part of a session invalidation strategy. However, it takes effect only according to the actual mechanism that session acceptance points use to check the version. A stale cache may continue accepting old data if the design does not account for that delay.

Distinguish clearly between:

- Changes committed in the source database.
- Revocation intent recorded for processing.
- Revocation actually taking effect at each point of use.
- Which conditions must be met before the request is considered complete.

If policy requires revocation to finish before granting further access, the request state must reflect that condition. Do not set `COMPLETED` and have the UI claim all sessions have ended while related systems are still pending.

Across multiple data stores, a coordination process with explicit states, retries, and reconciliation is required. Do not default to compensating by restoring suspected credentials or re-enabling used tokens; those operations can create takeover paths.

## 9. Retries after conflicts or lost commit responses

There are two distinct cases:

| Case | What is known | How to handle |
| --- | --- | --- |
| Database confirms transaction rolled back due to conflict | The write unit was not committed | The entire unit can be retried according to policy |
| Connection lost during commit confirmation | Outcome may be unknown to the client | Reconcile the same operation before creating a new change |

When retrying due to deadlock or serialization failure, re-read conditions and re-execute the entire necessary transaction. Do not merely replay the final statement using previously read data.

When the commit outcome is unknown, an operation identifier with an appropriate authorization scope can help return the result of the same intent. A deduplication identifier does not replace a verification token and must not allow access to another user's results.

The retention period for deduplication results must match the retry contract. Do not store raw passwords, entire sensitive requests, or authorization secrets just to detect duplicate operations.

Retries must also have limits. If state has changed, the token has been revoked, or the request is no longer authorized, a new attempt must respect that state rather than trying to "complete at all costs."

## 10. Illustrative scenario

An receives token T for a password reset operation in request R. Two close submissions arrive at two application instances.

The first instance acquires update rights on the relevant records, re-checks conditions, consumes T, stores the new password, updates the request, and writes the outbox record in the same transaction. Upon successful commit, that unit of change becomes the authoritative outcome.

The second instance cannot treat its earlier read of an unused token as still valid. When re-reading or updating under concurrency control, it must handle the current state. If this is a resubmission of the same intent under an idempotency contract, the system can return the recorded result within the appropriate authorization scope; it does not use T to set another password.

If the first instance fails before commit, the entire local write unit rolls back and there is no committed success outbox event to dispatch. If it fails after commit but before returning a response, the outcome can still be reconciled under the same operation. Notifications and revocations in external systems are tracked according to actual state.

Transactional recovery writes help recovery preserve invariants under failures and concurrency. Clear write units, state checks at decision time, and accurate boundaries between the database and external systems form the foundation of this design.
