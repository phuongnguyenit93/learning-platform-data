# Concurrent recovery attempts

Two button clicks, two tabs, two devices, or two different people can act on an account at the same time. In account recovery, this is not merely a UI double-submit issue: two requests can both observe an unused token and both change the password, MFA, or passkey.

This lesson belongs to the SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY module. The focus is on how persistence protects invariants when multiple recovery flows run concurrently. The tables and policies below are illustrative models, not a mandatory module schema or a universal rule for every product.

## 1. Identifying concurrency patterns

| Scenario | Point of contention |
| --- | --- |
| One token submitted twice | One-time usage right of the token |
| Two different tokens belonging to one request | Completion state of the request |
| Two requests concurrently recovering one account | Authority to change credentials and account security state |
| Resending a code while verifying the old code | Challenge version and validity policy |
| Cancelling during completion | Final state transition of the request |
| Concurrent wrong code guesses | Attempt counter and retry limit |
| Lost response after commit | Distinguishing a retry from a new mutating operation |
| Two application instances processing concurrently | Synchronization mechanism must span beyond one process |

Locking a single token row does not resolve contention across all rows in the table. If two requests use two different tokens, they may not contend on the token row yet still update the same account concurrently.

First determine **which resource may have only one winner at a time**.

## 2. Write invariants before choosing locks

In the illustrative design, the system maintains the following conditions:

1. A one-time secret can produce at most one valid state transition.
2. A request cannot both complete and be cancelled as two valid outcomes.
3. A grant for one request must not be used for another request or action.
4. One successful completion invalidates stale recovery contexts for the same account.
5. Consuming authority and changing credentials must share an appropriate atomic boundary.
6. Retrying an old operation must not turn into setting a new credential.
7. Success notifications reflect only recorded outcomes, not the number of requests submitted.

Condition 4 is a choice for this lesson: multiple requests may be pending, but only one completion is allowed against the same security version. Another product may choose a different policy; it must still specify the intended behavior clearly.

OWASP recommends that recovery tokens be single-use, time-limited, and stored securely. Single-use semantics must hold even when two requests arrive concurrently. [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Do not rely on "normal users won't click twice" as a security assumption. Attackers can deliberately issue parallel requests to exploit the window between check and write.

## 3. Why separate read-then-write is insufficient

An error-prone implementation:

```text
A: read token → unused
B: read token → unused
A: change password to P1
B: change password to P2
A: mark token used
B: mark token used
```

The final outcome may be P2 while both A and B receive success responses. There was one token, yet two changes occurred.

Code patterns with the same flaw:

```java
// Illustrates an approach that is unsafe under concurrency.
Token token = tokenRepository.findById(tokenId);

if (!token.isUsed()) {
    passwordRepository.changePassword(accountId, newPasswordHash);
    tokenRepository.markUsed(tokenId);
}
```

Wrapping these statements in a transaction also does not automatically resolve all contention. You must understand what the isolation level, locks, and update conditions protect.

In PostgreSQL Read Committed, a normal SELECT reads data committed as of when the statement begins; it does not automatically lock rows to protect decisions in subsequent statements. [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)

Do not replace proper synchronization with an in-memory `processing` flag in Java. Such a flag offers no protection across other instances, restarts, or code paths that do not consult the same flag.

## 4. Separating token issuance, requests, and accounts

Condensed data model:

| Component | Concurrency-relevant data |
| --- | --- |
| `account_security` | `account_id`, `recovery_epoch`, `session_epoch`, example credentials |
| `recovery_request` | `id`, `account_id`, `action`, `state`, `expected_recovery_epoch`, `expires_at` |
| `recovery_challenge` | Evidence to verify, version, attempt count, state |
| `recovery_grant` | Issued execution authority, request, purpose, verifier, state, expiration |
| Operation receipt | Completed operation identifier and readable outcome |
| Outbox | Events to emit after changes are committed |

Here, a challenge proves a condition; a grant authorizes executing a specific change after policy accepts it.

If verifying an OTP is only a step toward issuing a grant, the OTP must be consumed and its result recorded within an appropriate boundary. Do not treat "OTP was once correct" as an unbounded authorization for all future completions.

### Recovery epoch

`recovery_epoch` is a server-managed security version number.

For example:

```text
Account: recovery_epoch = 12
Request R1: expected_recovery_epoch = 12
Request R2: expected_recovery_epoch = 12

R1 completes:
    update credential
    recovery_epoch = 13

R2 proceeds:
    12 != 13
    → stale context is no longer allowed to complete
```

Do not increment the epoch merely because a stranger entered an email into a form. Doing so would allow someone else to continuously invalidate the account owner's legitimate requests.

Nor does the epoch revoke authority automatically if endpoints fail to check it. Every path using a recovery context must enforce the same convention.

## 5. Choosing a shared contention boundary

With a single-database model, the `account_security` row can serve as the synchronization point for recovery changes on the same account.

Illustrative lock order:

```text
account_security
    → recovery_request
        → recovery_challenge or recovery_grant
```

Flows for issuance, completion, cancellation, and security state updates must follow a protocol appropriate to the data they mutate.

`SELECT ... FOR UPDATE` in PostgreSQL locks the selected rows and blocks conflicting writers or lockers until the transaction ends. It does not block normal SELECTs. [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)

Limitations to understand:

- Locking request R1 does not lock R2.
- A SELECT that finds no rows creates no row lock for a nonexistent object.
- A local Java lock does not replace locks or conditions at the data store.
- A Redis lock can assist coordination but does not make database writes atomic by itself.
- Another process that bypasses the locking protocol can still break the design's assumptions.

Locking the account helps reason about correctness in the example, though it can create a hotspot. Do not place email calls, waiting on staff, or slow computations while holding that lock.

## 6. Short-transaction password reset completion example

This example is for `RESET_PASSWORD` and a grant already issued by policy with purpose `RESET_PASSWORD_COMMIT`. It does not assume that knowing an email or entering any single code is sufficient on its own.

The tables below are hypothetical tables, not a complete migration. Parameters are bound; credential values and secrets must never be concatenated into SQL or logged.

Before the transaction, the service may:

- Validate input shape and rate limits.
- Look up preliminary identifiers from the grant to identify the account to lock.
- Compute the new password hash via an appropriate mechanism after necessary initial checks.

Those steps do not replace re-validating the grant and state inside the transaction. Never trust a client-supplied `account_id`.

### 6.1. Lock and re-read state

```sql
BEGIN;

SELECT account_id, recovery_epoch, session_epoch
FROM account_security
WHERE account_id = :accountId
FOR UPDATE;

SELECT id, account_id, action, state,
       expected_recovery_epoch, expires_at
FROM recovery_request
WHERE id = :requestId
  AND account_id = :accountId
FOR UPDATE;

SELECT id, request_id, purpose, secret_verifier,
       state, expires_at
FROM recovery_grant
WHERE id = :grantId
  AND request_id = :requestId
FOR UPDATE;

SELECT clock_timestamp() AS checked_at;
```

After acquiring locks, the service checks:

1. The relationships among account, request, and grant match expectations.
2. The caller holds valid context and secret.
3. Action and purpose match.
4. The request is in a state permitting completion.
5. The grant has not been used or revoked.
6. The request's epoch matches the current epoch.
7. The request, grant, and policy conditions remain valid.

In the example, `checked_at` is captured after waiting for locks and bound as `:checkedAt` for subsequent writes.

### 6.2. Consume grant and write credential

```sql
UPDATE recovery_grant
SET state = 'CONSUMED',
    consumed_at = :checkedAt
WHERE id = :grantId
  AND request_id = :requestId
  AND purpose = 'RESET_PASSWORD_COMMIT'
  AND state = 'ACTIVE'
  AND expires_at > :checkedAt;
```

The service requires the updated row count to equal 1. If it is 0, abort and roll back; do not proceed to change the password.

```sql
UPDATE account_security
SET password_hash = :newPasswordHash,
    recovery_epoch = recovery_epoch + 1,
    session_epoch = session_epoch + 1
WHERE account_id = :accountId
  AND recovery_epoch = :expectedRecoveryEpoch;
```

Again, require exactly 1 row. In this example, incrementing `session_epoch` represents a policy that invalidates old sessions. It takes effect only if session verification actually checks the epoch; it does not magically make existing sessions vanish.

```sql
UPDATE recovery_request
SET state = 'COMPLETED',
    completed_at = :checkedAt
WHERE id = :requestId
  AND account_id = :accountId
  AND action = 'RESET_PASSWORD'
  AND state = 'AUTHORIZED'
  AND expected_recovery_epoch = :expectedRecoveryEpoch
  AND expires_at > :checkedAt;
```

The service again requires exactly 1 row. Then it writes the receipt and required events in the same transaction and commits.

```text
INSERT completion operation receipt
INSERT secret-free outbox event
COMMIT
```

Row-count checks are a mandatory part of the example, not optional comments to drop during implementation.

### 6.3. Atomic semantics

If writing the credential or request fails, rollback restores the grant consumption within the same transaction. The user does not lose the grant merely because a later update failed.

If commit succeeds, the grant is consumed, the request is completed, and the epoch is incremented together. There is no committed state where the new credential is active while the grant is still considered unused.

The example defines expiration as of the consumption check time after acquiring locks. If policy requires a different time boundary, enforce it explicitly; do not infer it from when the browser sent the request.

## 7. Two different requests: why is an epoch needed?

Suppose R1 and R2 each have their own grant, both created at epoch 12.

| Sequence | Transaction T1 for R1 | Transaction T2 for R2 |
| --- | --- | --- |
| 1 | Locks account at epoch 12 | Waits for account lock |
| 2 | Checks R1 and grant G1 | Has not decided from stale state |
| 3 | Changes credential, increments epoch to 13, commits | Resumes after acquiring lock |
| 4 | Done | Reads epoch 13 |
| 5 | — | Rejects R2 context based on epoch 12 |

Two tokens may both be individually unused, yet only one prior recovery context is permitted to modify the account.

Old requests may still retain a stored state of `AUTHORIZED` if the system does not bulk-update them. In that case, validity must be evaluated from state, expiration, and epoch combined. A cleanup job can update display status later; it must not be the sole mechanism preventing use.

There is no need to lock and update every old request inside the transaction if the epoch policy is enforced consistently. Bulk updates can increase lock duration and cause additional contention.

If actions are permitted independently, the product may need per-scope versioning instead of a single shared epoch. That is a policy change, not merely a technical optimization; the relationship among password reset, MFA rebinding, and recovery channel changes must be evaluated.

## 8. One request, multiple challenges, and code resends

A "Resend" button may be clicked while the previous code is still being verified.

Multiple valid policies exist, but persistence must know which policy applies:

| Policy | What must be controlled |
| --- | --- |
| Only the latest code works | Current challenge version and atomic replacement |
| Multiple codes remain valid concurrently | Issuance limits, attempt counts, and single completion |
| Resend same instructions within limits | Prevent creating extra secrets or unintended side effects |

If using "latest code only," verifying an older code must check the version after synchronizing with new-code issuance. Do not let a thread verify against cached data and issue a grant after the challenge has been superseded.

Also assess denial-of-service risk: if anyone who knows an email can trigger a new code and immediately invalidate the old one, an attacker can obstruct the user. Do not choose this policy solely because it makes SQL easier to write.

### Account-wide shared backup codes

A saved recovery code can be submitted via R1 and R2 simultaneously. Locking each request separately is insufficient; both are using the same secret.

After verifying the secret via an appropriate mechanism, a conditional state transition can be used:

```sql
UPDATE saved_recovery_code
SET consumed_at = :checkedAt
WHERE id = :codeId
  AND account_id = :accountId
  AND consumed_at IS NULL
RETURNING id;
```

Only the path receiving a row may record evidence of code usage. Consuming the code and recording the verification result must share an appropriate transaction boundary.

The SQL statement does not verify the code value or account authority on its own. Never accept `codeId` from the client and treat that as sufficient to consume and grant evidence.

## 9. Concurrent request creation and unique constraints

A common bug at creation time:

```text
T1: count active requests → 0
T2: count active requests → 0
T1: insert R1
T2: insert R2
```

If policy allows only one open request per account and action, the outcome has violated policy.

A shared synchronization point or appropriate unique constraint can be used. Optional example:

```sql
CREATE UNIQUE INDEX uq_one_open_recovery_request
ON recovery_request (account_id, action)
WHERE state IN ('REQUESTED', 'VERIFYING', 'AUTHORIZED');
```

PostgreSQL supports unique partial indexes to enforce uniqueness for rows matching a predicate. [PostgreSQL: Partial Indexes](https://www.postgresql.org/docs/current/indexes-partial.html)

This index fits **only a single-open-request policy**, not the multiple-pending-requests model in the epoch example above. Do not combine both without reviewing product behavior.

Limitations:

- An unchanged stored state continues occupying the slot even after the deadline passes.
- Do not use a clock-dependent predicate like `expires_at > now()` expecting the index to update itself as time passes.
- Transition expired or superseded state in an appropriate transaction before creating a new one.
- Unique violations must be mapped to appropriate behavior, not always returning a technical error.
- Never use conflict errors as an oracle revealing account existence.

If multiple open requests are allowed, bound their count and apply anti-abuse controls. Do not use "lacks a unique index" as a reason to allow unlimited issuance.

## 10. Failed attempt counters are also contended data

A counter implemented as read-4-then-write-5 can lose updates when two requests run concurrently. The system then allows more attempts than policy permits.

Synchronization is needed across:

1. Reading challenge state and remaining attempts.
2. Deciding whether to permit further checking.
3. Recording a wrong result and incrementing the counter.
4. Locking or terminating the challenge when the limit is reached.
5. Issuing evidence or a grant if the result is correct and conditions remain valid.

Both success and failure branches must follow the consistency mechanism. Do not let a valid request take a path that skips checking the locked state a failed request just recorded.

An easily missed detail: incrementing a counter and throwing an exception that rolls back the entire transaction can erase the record of the failed attempt. A business outcome of "code rejected" does not always mean all protective state writes should roll back.

You can commit the failure-recording branch and then return an appropriate response, or use a separate recording mechanism designed atomically with the limit. Do not split them so carelessly that checking and incrementing the counter introduce a new race.

A per-challenge budget is also insufficient if an attacker creates many challenges to obtain a large total number of guesses. Limits by account, source, and context are needed without turning the endpoint into a tool to lock out someone else's account.

## 11. Cancellation, policy changes, and late tasks

Cancellation and completion must agree on the same synchronization point.

In the account → request → grant model:

- If cancellation takes effect first, completion must observe that the request is no longer permitted.
- If completion committed first, cancellation must not report that credentials were left untouched.
- Verification results arriving after cancellation must not transition the request back to an authorized state.
- Approvals based on an invalidated context or policy must be re-checked at execution time.

There is no need to increment the account-wide epoch merely to cancel a single request if policy only terminates that request. Request state and related authority should suffice to prevent it from continuing.

If an emergency policy requires invalidating multiple contexts, there must be a version or state mechanism checked by all execution paths. Clearing one cache does not prove all instances have stopped using stale results.

Do not mark a request completed in one database while changing credentials in another service and treat them as one transaction. Multi-service boundaries require separate coordination protocols and error states.

## 12. Time, lock wait, and deadlocks

A request can start before a token expires yet wait on a lock until after the deadline.

In PostgreSQL, `CURRENT_TIMESTAMP` and `now()` reflect when the transaction started; `clock_timestamp()` returns the time at the moment it is called. That is why the example re-fetches time after acquiring locks. [PostgreSQL: Current Date/Time](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT)

Never reuse a timestamp captured before a long wait to decide whether a token is still valid. Clock sources and clock-skew policy must also be defined.

To reduce deadlocks and wait times:

- Maintain a consistent lock order across code paths.
- For multiple objects of the same type, enforce a deterministic identifier ordering.
- Prepare expensive computations outside the locked section where possible, then re-check required conditions inside.
- Never wait on email, external networks, or user actions inside a transaction.
- Bound wait durations per operational design.
- Never open an unbounded retry loop.

If using optimistic locking, the version must be compared in the write statement itself:

```sql
UPDATE recovery_request
SET state = 'CANCELLED',
    row_version = row_version + 1
WHERE id = :requestId
  AND state = 'AUTHORIZED'
  AND row_version = :expectedVersion;
```

Zero updated rows means a conflict must be handled; it does not mean the request was cancelled. A version on R1 also does not automatically protect against contention between R1 and R2 at the account level.

Serializable isolation can detect certain anomalies allowed by weaker isolation levels, yet the application must still handle aborted transactions and retry properly. It does not perform scope policy, idempotency, or secret verification for you.

## 13. Retries, idempotency, and unknown commit outcomes

Three cases must be distinguished:

| Situation | What is known | Handling direction |
| --- | --- | --- |
| Database confirms transaction aborted | Writes in that transaction did not commit | May retry the full transaction under appropriate conditions |
| API receives the same already-committed operation | Prior identified outcome exists | Return appropriate receipt; do not write credentials again |
| Connection lost around COMMIT | Unknown whether commit occurred | Look up outcome using authorized context and operation identifier |

Do not catch every exception and blindly re-run the password-change operation. If the first commit succeeded, a retry must not accept a different new password than the original intent just because it shares the same token or request.

A receipt design should bind:

- Exact request and action.
- Exact principal or context permitted to read.
- Exact business operation.
- Matching command content when allowing retries under the same key.
- Committed outcome and allowed response scope.

If using a fingerprint to compare payloads containing passwords, do not store the password or a fast unkeyed hash as an easily guessable copy. Use an appropriate protective design or bind an immutable command server-side before execution. Request ID and idempotency key alone do not prove two payloads carry the same meaning.

Receipt lookup must not turn an ID into a bearer token. When context is insufficient to determine the outcome, return an honest message and an appropriate support path; never fabricate "succeeded."

Idempotency does not make an expired or revoked grant able to issue new authority. Returning an old outcome differs from re-approving a transaction.

## 14. Outbox, caches, and replicas

If email is sent before commit, the user can receive a success notification for a transaction that subsequently rolls back. If sent only after commit without a recovery mechanism, the process can die before sending.

An outbox is one option:

```text
Same transaction:
    consume grant
    update credential and epoch
    complete request
    write receipt
    write outbox event

After commit:
    worker reads outbox
    sends notification via controlled mechanism
```

An outbox does not guarantee a physical email is sent only once. Workers or providers can encounter unknown outcomes; appropriate retry and deduplication design is needed.

Event payloads contain only necessary data. Never put new passwords, raw grants, or recovery codes into technical notifications.

Caches and replicas also require clear boundaries:

- Final consumption checks need a data source with appropriate consistency.
- A lagging replica may still show a grant as active after the writer has consumed it.
- A cached `used=false` must not authorize action after a transaction has changed state.
- Incrementing the epoch takes immediate effect only where checks observe the new version; if a cache introduces lag, state the limit and compensating controls explicitly.
- Updating credentials, grants, and sessions across multiple stores does not become atomic merely because one API calls them.

A "success" response must reflect the actual boundary the system guarantees.

## 15. Scenarios that clarify persistence design

| Scenario | Outcome to guarantee |
| --- | --- |
| Two requests use the same grant | Only one consumption produces a change |
| Two grants for the same request | Request does not complete twice |
| R1 and R2 share the same base epoch | At most one completion under example policy |
| R2 created after epoch incremented | Based on new context and must re-satisfy conditions |
| Same backup code submitted across two requests | Only one secret usage recorded |
| Resend collides with verification | Behavior follows challenge-versioning policy |
| Multiple wrong guesses arrive concurrently | No lost counter updates |
| Cancellation races with completion | One clear effective ordering |
| Token expires while waiting on lock | Evaluated against the defined check timestamp |
| Transaction aborts | No half-consumed state left behind |
| Lost response after commit | Credentials are not reset a second time |
| Delayed email or event processing | Does not resurrect invalidated context |

Correctness during concurrent recovery comes from coordinating invariants, lock scope, write conditions, security versions, and transaction boundaries. A single-use token is meaningful only when every path capable of using it enforces those conditions together.
