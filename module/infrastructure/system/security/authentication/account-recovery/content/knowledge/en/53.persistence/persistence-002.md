# Consistency of recovery state

## 1. Why must recovery state be consistent?

An account recovery flow may change a password, disable a lost MFA device, register a new passkey, and revoke old login sessions. Each individual change may be valid, yet their combination can still create a vulnerability if stored at different times.

For example, the system might change the password without consuming the recovery token. A second request using the same token could overwrite the newly changed password. In another scenario, the system reports recovery as successful while an attacker's session continues to be accepted.

**Consistency of recovery state** means that data governing recovery authority and access rights always satisfies the defined invariants, even under concurrent requests, retries, timeouts, or abrupt process termination.

This lesson belongs to the Persistence chapter and focuses on storing and transitioning state in the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module. The scope covers recovery when losing a password, MFA, passkey, or authentication device. The data models and algorithms below are illustrative design options; specific identity verification requirements must be determined according to the product's risk level.

## 2. Define invariants before choosing a database

An invariant expresses what must always be true, rather than merely describing the order of function calls.

| Invariant | Storage implication |
| --- | --- |
| One recovery grant produces at most one successful security change | Checking and consuming the grant must lie within the same consistency boundary as the credential change |
| Evidence is used only for the verified account, tenant, and action | Disallow transferring evidence from password reset to MFA replacement or to another account |
| Stale evidence cannot bypass newer security changes | Current security version must be checked at commit time |
| Completed status reflects committed changes | Do not write `COMPLETED` before credentials and session fences are stored |
| Cancelled, expired, or superseded requests are never resurrected | Every state transition path must check source state and expiration |
| Retrying the same operation does not create additional credentials or business events | Results are durably stored and bound to an operation identifier |
| Authority revocation has a clear effective start point | Session validators must enforce the committed fence |

In this lesson's example, the policy is: completing recovery invalidates all old sessions and all recovery requests based on a prior security version. This is a design choice that must be enforced across all relevant write paths.

Merely creating a new recovery request is not enough to change credentials or increment the session version. If simply submitting a "forgot password" request made users lose their active sessions, attackers could abuse the flow to cause disruption.

## 3. Distinguish different state layers

The entire workflow should not be collapsed into a single boolean column like `recovered = true`. At least four layers must be separated:

1. **Recovery request:** recovery intent for a specific account, purpose, and scope.
2. **Challenges and evidence:** email challenges, recovery codes, additional verification results, or support approvals; each has its own lifecycle.
3. **Recovery grant:** short-lived authorization permitting the exact approved change to be executed.
4. **Account security state:** credentials, authentication devices, security version, and session revocation fences.

A verified email challenge proves only one condition of the workflow. Proceeding to replace MFA or enroll a new passkey also depends on the required assurance level, approved scope, and other risk checks.

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROOF_VERIFIED: Sufficient evidence per policy
    PROOF_VERIFIED --> COMPLETED: Commit security changes
    REQUESTED --> CANCELLED: Cancel
    PROOF_VERIFIED --> CANCELLED: Cancel
    REQUESTED --> EXPIRED: Expire
    PROOF_VERIFIED --> EXPIRED: Expire
    REQUESTED --> SUPERSEDED: Request superseded
    PROOF_VERIFIED --> SUPERSEDED: Request superseded
    COMPLETED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
```

`PROOF_VERIFIED` means there is sufficient evidence for the approved action within the stored context. Before committing, the system must still verify that this context remains valid.

`EXPIRED` can be a time-derived state. A background job may update this label for operational purposes, but authorization checks must not depend on whether the job has run.

## 4. Data model to bind context

### 4.1. Account security state

```sql
-- Illustrative PostgreSQL SQL.
CREATE TABLE account_security (
    tenant_id         UUID NOT NULL,
    account_id        UUID NOT NULL,
    security_version  BIGINT NOT NULL DEFAULT 0,
    session_epoch     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, account_id),
    CHECK (security_version >= 0),
    CHECK (session_epoch >= 0)
);
```

- `security_version` increments when a change affects the basis for granting recovery authority, such as changing credentials, changing recovery methods, or handling a takeover incident.
- `session_epoch` increments when policy requires prior sessions to be invalidated.

The two columns serve different purposes. A change may render old recovery evidence insufficiently trustworthy without necessarily requiring all sessions to be revoked. In the example, however, the completion transaction increments both.

A critical requirement is that **all relevant writers follow the same locking and version-increment protocol**. A support tool that modifies recovery methods directly while skipping `security_version` can undermine the entire design.

### 4.2. Recovery request

```sql
CREATE TABLE recovery_request (
    tenant_id                 UUID NOT NULL,
    recovery_id               UUID NOT NULL,
    account_id                UUID NOT NULL,
    purpose                   TEXT NOT NULL,
    status                    TEXT NOT NULL,
    base_security_version     BIGINT NOT NULL,
    policy_version            TEXT NOT NULL,
    approved_change_ref       UUID,
    grant_digest              BYTEA,
    expires_at                TIMESTAMPTZ NOT NULL,
    proof_valid_until         TIMESTAMPTZ,
    grant_expires_at           TIMESTAMPTZ,
    consumed_at               TIMESTAMPTZ,
    completed_at              TIMESTAMPTZ,
    version                   BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, recovery_id),
    FOREIGN KEY (tenant_id, account_id)
        REFERENCES account_security (tenant_id, account_id),
    UNIQUE (tenant_id, grant_digest),
    CHECK (purpose IN (
        'RESET_PASSWORD',
        'REPLACE_MFA',
        'ENROLL_PASSKEY'
    )),
    CHECK (status IN (
        'REQUESTED',
        'PROOF_VERIFIED',
        'COMPLETED',
        'CANCELLED',
        'EXPIRED',
        'SUPERSEDED'
    )),
    CHECK (status <> 'PROOF_VERIFIED' OR (
        grant_digest IS NOT NULL
        AND approved_change_ref IS NOT NULL
        AND proof_valid_until IS NOT NULL
        AND grant_expires_at IS NOT NULL
    )),
    CHECK (status <> 'COMPLETED' OR (
        consumed_at IS NOT NULL
        AND completed_at IS NOT NULL
    ))
);
```

In this model, `grant_digest` belongs to the **final grant used to commit**, distinct from email tokens or verification codes in earlier steps. Separate challenges must be consumed under their own protocol. If a challenge may only be exchanged for a single grant, consuming the challenge and creating the grant must also be atomic.

`approved_change_ref` points to a prepared change bound to this exact request. That object must be immutable or version-checked. For example, it may contain a generated password hash or verified new passkey registration data. Never store plaintext passwords in this object.

SQL constraints prevent only part of invalid states. They do not prove that evidence is strong enough, that the grant matches the purpose, or that the new credential matches what was approved. Those belong to the application's write protocol.

## 5. Choosing transaction boundaries for completion

For data residing within a single transaction-capable database, the following changes should be placed in the same transaction:

- Consuming the recovery grant.
- Applying the exact approved credential or authentication method.
- Incrementing the security version.
- Updating the session revocation fence per policy.
- Writing completion status and the operation receipt.
- Writing the business event to the outbox.

```mermaid
flowchart TD
    A[Completion request] --> B[Validate syntax and prepare change]
    B --> C[BEGIN]
    C --> D[Lock account then recovery request]
    D --> E[Check grant, expiration, purpose, and version]
    E --> F[Apply credential and session fence]
    F --> G[Consume grant, store result, and outbox]
    G --> H[COMMIT]
    H --> I[Return stored result]
    H --> J[Dispatcher sends post-commit notifications]
```

**Commit is the decision point of the operation.** Before commit, the system must not acknowledge recovery as completed. After commit, a dropped HTTP connection must not cause the server to re-execute the change as a new operation.

Do not hold account locks while waiting for email, SMS, support staff, or external verification providers. Complete those steps first, store the necessary evidence, and then re-verify their validity inside a short transaction.

If computing the password hash is expensive, the hash can be prepared before opening the transaction. Before commit, permissions and state must still be re-checked; having computed a hash does not grant authority to modify the account.

## 6. Preventing two completion requests from both succeeding

### 6.1. Separate read-then-write bug

```text
A reads grant: still valid
B reads grant: still valid
A changes credential
B changes credential
A marks grant used
B marks grant used
```

The final result contains only a single "used" label, yet the account was modified twice. A correct status column at the end of a flow does not prove that the invariant held throughout the flow.

### 6.2. Lock account and request in a consistent order

For a single-database model, security operations on the same account can be serialized by:

1. Locking the `account_security` row by tenant and account.
2. Locking the corresponding `recovery_request` row.
3. Re-reading authorization conditions under the locks.
4. Applying changes and committing.

Operations to cancel, supersede a request, change recovery methods, and complete recovery must use the same lock order. If multiple credentials or multiple accounts must be locked, define a deterministic ordering for them as well.

Locking the account also handles **two different requests** attempting to modify the same account simultaneously. Once the first request commits and increments `security_version`, the second request observes a current version different from `base_security_version` and must re-verify.

### 6.3. Conditional updates and row-count checks

A grant-consumption statement can embed the necessary conditions directly into the write operation:

```sql
-- Execute inside a transaction that has locked account and request.
-- trusted_now comes from a server-side time source after acquiring locks.
UPDATE recovery_request
SET status       = 'COMPLETED',
    consumed_at  = :trusted_now,
    completed_at = :trusted_now,
    version      = version + 1
WHERE tenant_id             = :tenant_id
  AND recovery_id           = :recovery_id
  AND account_id            = :account_id
  AND purpose               = :purpose
  AND status                = 'PROOF_VERIFIED'
  AND base_security_version = :locked_security_version
  AND grant_digest          = :presented_grant_digest
  AND expires_at            > :trusted_now
  AND proof_valid_until     > :trusted_now
  AND grant_expires_at      > :trusted_now
RETURNING recovery_id;
```

The application requires exactly one row to be updated. Zero rows returned means the operation is not authorized to proceed; it must not ignore the result and still update credentials. Any error in the remaining steps must roll back the entire transaction.

Fetching the check timestamp after locks are acquired avoids evaluating a request that waited a long time for a lock against a stale timestamp. The time source and expiration evaluation logic must be consistent across instances.

In PostgreSQL, Read Committed allows two consecutive SELECTs to see different data if another transaction commits in between. When an UPDATE has to wait for another writer, its WHERE conditions are re-evaluated against the new row version. Therefore, simply reading state via a plain SELECT is not enough to enforce the "once-only" rule; proper locking or conditional updates are required. See [PostgreSQL Transaction Isolation documentation](https://www.postgresql.org/docs/current/transaction-iso.html).

`version` can support optimistic locking via `WHERE version = :expected_version`. When an invariant spans multiple rows, a CAS on a single request row is insufficient; the account version and related records must still be protected.

## 7. Illustrative completion algorithm

The following snippet is pseudocode illustrating the consistency boundary. It assumes account security, recovery request, credentials, receipt, and outbox are managed within the same transaction.

```text
completeRecovery(command):
    validateInputShapeAndSize(command)
    presentedDigest = digestHighEntropyGrant(command.grant)

    return transaction:
        account = lockAccount(command.tenantId, command.accountId)
        request = lockRecoveryRequest(
            command.tenantId, command.recoveryId
        )

        require request.accountId == account.accountId
        require request.tenantId == account.tenantId

        if request.status == COMPLETED:
            return minimalSavedReceiptOnlyIfSameAuthorizedOperation(
                command, presentedDigest, request
            )

        require request.status == PROOF_VERIFIED
        require request.purpose == command.purpose
        require grantMatches(presentedDigest, request.grantDigest)
        require request.baseSecurityVersion == account.securityVersion

        now = authoritativeTimeAfterLocks()
        require now < request.expiresAt
        require now < request.proofValidUntil
        require now < request.grantExpiresAt

        change = loadImmutableApprovedChange(request.approvedChangeRef)
        require change.belongsTo(request)
        require change.matches(command.operationFingerprint)
        require proofAndChangeStillSatisfyCurrentPolicy(request, change)

        require acquireOperationIdentityOrMatchExisting(command, request)
        applyApprovedCredentialChange(account, request, change)

        account.securityVersion += 1
        account.sessionEpoch += 1
        saveAccountSecurity(account)

        require consumeGrantConditionally(request, presentedDigest, now) == 1
        saveCompletionReceipt(request, command.operationIdentity)
        insertOutboxEventOnce(
            eventId = eventIdFor(request.recoveryId, "COMPLETED"),
            accountId = account.accountId,
            securityVersion = account.securityVersion,
            sessionEpoch = account.sessionEpoch
        )

        return savedMinimalReceipt(request)
```

Every failing `require` check aborts and rolls back the transaction. The branch returning a receipt for an already completed operation may return only minimal information after verifying matching evidence and the exact same operation; this branch must neither issue a new session nor re-apply credentials.

`operationFingerprint` must bind the approved action to the actual content. Do not put plaintext passwords or fast offline-guessable password hashes into logs, receipts, or idempotency stores. For sensitive data, bind via an immutable internal change object and appropriate protections.

If policy is read from an external service, calling that service before the transaction does not guarantee the decision remains current at commit time. There must be a version contract, lease, or fencing mechanism honored by the enforcing side. When the decision cannot be proved still valid, the operation must stop for re-verification.

## 8. Safe retries and unknown commit outcomes

A timeout does not mean a rollback. The server may have committed while the response failed to reach the client.

For example:

```text
Client submits operation K
Database commit succeeds
HTTP connection drops
Client resubmits operation K
Server finds receipt and returns stored result
```

An idempotency key achieves this outcome only when properly designed:

- The identifier must be scoped to tenant, request, and operation type.
- It must be bound to the operation payload or prepared change object.
- There must be a unique constraint or atomic mechanism so two concurrent requests cannot create separate results.
- The receipt and security changes must commit together.
- The same key with different content must be rejected.
- Receipt retention must match the retry window.

**An idempotency key is not proof of identity.** Knowing only the key or recovery ID must not grant access to view account details, change credentials, or obtain a login session.

When the database connection drops right at COMMIT, the application must treat the outcome as unknown until it reads the receipt from the authoritative data source. Do not automatically create another recovery request to "retry."

Deadlocks or serialization failures can be handled by retrying the entire transaction a bounded number of times. Each retry must re-read state and deadlines. Never retry indefinitely on an expired grant, a changed security version, or a cancelled request.

If the idempotency record has been purged while the request still holds completed status, the server must still refuse to re-execute the change. One-time enforcement must not depend solely on the TTL of an idempotency table.

## 9. Consistency between recovery and sessions

Changing credentials solves only part of access control. A previously issued session may still exist.

With a `session_epoch` design, the session stores the epoch at issuance time. On each use, the authorization check compares:

```text
session.accountId == currentAccount.accountId
AND session.tenantId == currentAccount.tenantId
AND session.epoch == currentAccount.sessionEpoch
AND other session conditions remain valid
```

When recovery completes, the new `session_epoch` is committed alongside the credential and grant. Sessions carrying an older epoch no longer satisfy the condition.

This guarantee holds only if **every place accepting a session enforces the necessary check**. Cases that must be handled explicitly include:

| Component | Potential issue | Design requirement |
| --- | --- | --- |
| Gateway caching epoch | Stale value continues permitting old sessions | Specify maximum staleness or query a stronger source for sensitive actions |
| Self-contained access token | Signature remains valid even after session revocation | Enforce version check, introspection, or accept a clearly defined lifetime window |
| Refresh token | Could mint new access tokens after recovery | Check current fence on refresh and invalidate old refresh authority |
| WebSocket or long-lived connection | Does not pass through standard HTTP check flow | Re-validate, disconnect, or check authorization on each critical action |
| Background job acting on user's behalf | Authority was captured before the recovery event | Re-check authorization when executing sensitive operations |

If the product requires old sessions to become invalid immediately upon recovery commit, a cache allowing stale epochs for several minutes does not meet that requirement. Sending a "cache invalidation" event reduces latency, but an asynchronous event alone does not provide an immediate revocation guarantee.

A request accepted before the revocation timestamp may still be in flight. For sensitive operations, decide whether to re-check the epoch at data-write time, and align that boundary with the epoch change.

## 10. Outbox and side effects outside the database

Sending an email and committing a database transaction are two independent operations. Both of these orders have failure modes:

- Send email first, then transaction rolls back: the user receives a false success notification.
- Commit first, then process crashes before sending email: the change is real, but the notification is lost.

One option is writing an outbox record in the same transaction as recovery. A dispatcher reads committed events and sends notifications afterward.

```text
Transaction:
    change credential
    consume grant
    increment security_version and session_epoch
    store receipt
    INSERT outbox with stable event_id
COMMIT

Dispatcher:
    read committed event
    send notification or invoke consumer
    record processing progress
```

The outbox makes **sending intent** durable. It does not guarantee that an email is delivered exactly once. The dispatcher can crash after the provider accepts the email but before marking it sent.

Consumers should use `event_id` for deduplication when integration capabilities permit. A consumer updating a projection must apply events in ascending version order or reject stale versions so late events do not restore revoked state.

Payloads should not contain passwords, plaintext recovery codes, or secret grants. If a challenge-issuance flow must pass a secret through a queue, design dedicated secret protection: restricted readers, appropriate encryption, and short retention. Do not assume any outbox is a safe place to store bearer tokens.

## 11. Distributed data and when completion may be announced

If credentials live in an external identity provider while the recovery request lives in an internal database, a local transaction cannot span both.

In that case, a multi-stage workflow is required, such as:

1. Record completion intent and a durable operation identifier.
2. Restrict related access during the transition phase according to risk level.
3. Send the credential-change command using the same operation identifier on retries.
4. Verify the outcome from the credential-managing party.
5. Confirm that the session fence meets contract requirements.
6. Transition to the final state and emit notifications.

If an intermediate state such as `FINALIZING` is needed, add it explicitly to the schema and state transition protocol. Do not use a `COMPLETED` label to mask a critical step that is still pending.

For external commands, know whether the API supports idempotency or querying outcomes by operation identifier. If not, a timeout after a credential-change command must enter a reconciliation state; resending could cause different side effects.

Do not automatically restore an old password or re-enable a suspected compromised device to "compensate" for a failed step. Recovery actions must move toward a defined safe state and may require re-verification.

Read replicas also need a clear contract. A lagging replica may not yet see a consumed grant, cancelled request, or new epoch. Authorization decisions must route through a data source with appropriate guarantees. Replicas may serve progress display if stale data is never used as the basis for granting access.

In multi-region deployments, a single arbitrator or sufficiently strong coordination is needed for the same account. Two regions independently accepting the same token against local copies and resolving conflicts via last-write-wins can still produce two security changes.

## 12. Cancellation, superseding, expiration, and changing verification basis

### Cancellation running concurrently with completion

Both operations must contend on the same account/request under the same locking protocol.

- If cancellation wins and commits first, completion sees the cancelled state and stops.
- If completion commits first, cancellation must not relabel a completed request as "never happened."

If the user reports unauthorized recovery after commit, that is a new security event requiring its own handling flow and evidence.

### Resending challenges or creating a new request

The product must explicitly decide whether old challenges remain valid or are superseded. If policy allows only one active request within a scope, creating a new one must lock the same account, determine the exact scope, and invalidate the old request in the same transaction.

The scope can be account plus purpose, rather than arbitrarily invalidating every flow. Do not let an anonymous password reset request automatically wipe existing credentials or active sessions.

### Expiration while waiting or retrying

Expiration is checked using server time at the decision point. Cleanup jobs and TTL indexes serve only storage hygiene; a row still existing does not mean the grant is still valid.

Keep completion metadata long enough to handle retries and investigations. Sensitive digests or evidence can be purged per retention policy while retaining a minimal record proving that the authority was consumed.

### Recovery method changed after verification

For example, a request relied on a recovery address at version 41. Before commit, the account moves to version 42 because that address was discovered to be compromised. A request carrying evidence from version 41 must be blocked for re-verification, even if the token has not expired.

Similarly, losing a passkey or MFA device can render prior evidence insufficient to grant new authority. Storing both request state and base version handles this change cleanly.

## 13. Analyzing failure points with a concrete scenario

Suppose an account has `security_version = 41`, `session_epoch = 8`. Request R has sufficient evidence for MFA replacement, storing `base_security_version = 41` and an unexpired grant.

| Failure or contention point | Required state |
| --- | --- |
| Process dies before opening transaction | Account and request unchanged |
| Process dies after changing credential but before commit | Transaction rolls back; grant is not durably consumed |
| Grant consumption succeeds but credential write fails in same transaction | Both roll back |
| Commit completes but HTTP times out | Account at version 42, epoch 9; receipt allows returning the same operation's result |
| Two instances concurrently complete R | At most one transaction applies the change; the other returns a valid receipt or rejects replay |
| Another request S also relies on version 41 | After R commits, S cannot apply stale evidence |
| Dispatcher dies after sending notification | May re-send; must not change credentials again |
| Replica has not received epoch 9 | Replica must not serve as basis for accepting session epoch 8 when contract requires immediate revocation |

These scenarios are tools for reasoning about the design. A flow is correct only if invariants hold at every stopping point, not only when all calls succeed.

## 14. Key implementation principles

Start with a sufficiently strong write boundary covering account, grant, and credentials. Bind evidence to the exact tenant, account, purpose, approved change, and security version. Use appropriate locking or version checks so all completion, cancellation, and security-change paths follow one protocol.

Store a receipt in the same transaction so retries do not create new side effects. Move notifications after commit via a durable intent-recording mechanism. Define precisely when old sessions lose validity and ensure every session-accepting component enforces that condition.

OWASP requires recovery tokens to be generated securely, have an expiration, and be single-use; it also notes that recovery after suspected compromise requires handling existing sessions and outstanding recovery grants. Those requirements set the security goals; the transaction, versioning, and outbox models in this lesson are design techniques to enforce them. See [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Consistency is demonstrated by a concrete outcome: once the system acknowledges recovery as complete, the exact verified change is in effect, that recovery authority has been consumed, and prior access is handled according to the published contract.
