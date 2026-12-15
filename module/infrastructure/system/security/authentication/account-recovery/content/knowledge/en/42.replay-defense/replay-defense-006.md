# Replay detection state

## 1. Why does replay defense need to remember what happened?

**Replay detection state** is the state a verifier uses to distinguish proof that still has permission to be used from proof that has already been accepted, revoked, or invalidated. In account recovery, this state prevents a password reset link, recovery code, or approval from being used to make multiple access changes.

A token with a valid signature that has not expired is not necessarily still usable. For example:

1. Token T is issued at 09:00 and expires at 09:10.
2. The account owner uses T to change their password at 09:02.
3. A copy of T is resubmitted at 09:03.
4. If the server only checks signature and expiration, T still passes both checks.

Expiration limits **the time window** during which it can be used. Consumed state limits **the number of times** the proof can be accepted. The two mechanisms solve different problems.

NIST describes replay resistance as the ability to resist recording and replaying authentication messages; transport protection does not automatically cover every case where proof is captured before entering the protected channel. See [NIST — Replay Resistance](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#replay).

For password resets, OWASP requires tokens or codes to have an appropriate expiration and be single-use. This lesson turns that idea into a server-side state model; the tables and flows below are illustrative designs, not mandatory OWASP schemas. See [OWASP — Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 2. Define precisely what may only be used once

Before choosing where to store state, define the unit the system will consume:

- A password reset token.
- A recovery code in a backup code set.
- A confirmation challenge on a trusted device.
- A privilege to re-enroll MFA.
- A temporary privilege to complete registering a new passkey.

Do not use a generic flag like `account.recoveryUsed`. An account owner may perform multiple legitimate recoveries over the lifetime of an account; what must be blocked is reusing **the same privilege** for one or more operations.

A consumption identifier needs a clear namespace:

~~~text
tenant / issuer / purpose / tokenId
~~~

If multiple tenants or services share a state store, colliding `tokenId` values must not allow different privileges to overwrite or invalidate one another. Even if `tokenId` is guaranteed globally unique, issuer, account, and purpose must still be verified before use.

Server-side bindings must determine:

| Binding | Question resolved |
| --- | --- |
| accountId | Which account does the token apply to? |
| purpose | Does it allow setting a password or replacing MFA? |
| recoveryRequestId | Which recovery transaction does it belong to? |
| changeSetDigest if needed | Which set of changes was approved? |
| recoveryEpoch | Does it still belong to the current recovery generation? |
| expiresAt | Is it still within the acceptance window? |

Do not let the client change `accountId` or `purpose` after checking the token. Fields sent by the client are merely data to match against; the verified record or verified content is the source of authority.

### Public identifiers are not secrets

Knowing `tokenId` does not mean possessing the token. If a token consists of an identifier part and a secret part, the server must verify the secret part before consumption.

If submitting only `tokenId` were enough to mark `CONSUMED`, an outsider could burn the account owner's recovery privilege without knowing the secret. Conversely, checking the secret first and then updating state still must defend against two valid requests running concurrently.

For high-entropy random tokens, a digest of the token can be stored instead of the raw value. Short codes like OTPs require additional brute-force and storage protections; merely hashing a six-digit code does not make the guessing space large.

## 3. Two state-storage models and what "not found" means

### Issued-privilege list model

The server stores every issued token. Only a token with an `ISSUED` record, matching bindings, and valid expiration is accepted.

~~~text
No record -> reject
Valid ISSUED record -> attempt atomic consumption
CONSUMED or REVOKED record -> reject
~~~

The advantage is per-token revocation and centralized state control. When a record is deleted, the token does not automatically become valid.

### Used-proof list model

Tokens may carry signed information themselves. The server verifies token validity and checks a list of already-consumed tokens.

~~~text
Token cryptographically and temporally valid
    + not present in used list
    + atomically recorded as used successfully
    -> only then proceed
~~~

In this model, "no record found" might mean unused, but it can also mean data was deleted, lost, or not yet synchronized. Therefore, durability and retention duration of the used list are part of the security condition.

A `jti` field in a JWT is only an identifier. It does not automatically store usage history, prevent two password changes, or detect replay.

| Scenario | Issued-privilege list | Used-proof list |
| --- | --- | --- |
| Token not found | Reject | Can only be treated as unused after verifying token and trusting state store |
| Consumed record deleted | May lose ability to classify replay, but grants no new privilege if missing means reject | Can reopen tokens still within the acceptance window |
| State store unreachable | Insufficient basis to grant privilege | Insufficient basis to conclude token is unused |
| Token never issued by system | No corresponding privilege | Must be rejected at verification step, before creating state |

This lesson uses the issued-privilege list model as its primary example.

## 4. State transitions must be one-way

A minimal lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> CONSUMED: Valid proof and operation committed
    ISSUED --> REVOKED: Request cancelled or policy changed
    ISSUED --> EXPIRED: Acceptance window elapsed
    CONSUMED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

Never transition `CONSUMED` back to `ISSUED` to handle a user losing connectivity. If a retry is needed for user experience, return the committed operation's outcome or issue a new privilege per policy.

`EXPIRED` can be persisted as a state or derived from `expiresAt`. Even if cleanup jobs have not run, the `expiresAt` condition must still be checked at consumption. Never assume a record still bearing `ISSUED` is unexpired.

An illustrative record:

~~~text
tokenId
tokenDigest
accountId
purpose
recoveryRequestId
recoveryEpoch
state
issuedAt
expiresAt
consumedAt
operationId
version
~~~

`operationId` identifies the business operation that used the token. It aids investigation and retry handling, but knowing `operationId` must not itself grant permission to view data or obtain a new session.

If a `PROCESSING` phase is needed for asynchronous work, owner, durable outcome, and continuation rules must be defined. Never automatically revert a token to `ISSUED` just because a lease expired: the old task may have already created effects in another service.

## 5. Atomic consumption instead of "read then write"

The following approach has a race condition:

~~~text
If token unused:
    change password
    mark token used
~~~

Two workers can both read the unused state before either writes. Both think they are authorized to change the password.

Even reversing the order is not enough:

~~~text
mark token used
call MFA-change service
~~~

If the first step succeeds and the second fails, the user loses the token without the operation completing. If changing MFA finishes but writing state fails, the token can be reused.

In a transactional database, **token consumption and business mutation can be placed inside the same commit scope**. After commit, both the consumed privilege and the account change exist; on rollback, neither is considered completed.

### Conditional update example

The SQL below illustrates PostgreSQL. Parameters must be bound; `accountId`, `purpose`, and `epoch` must not be trusted from unverified requests.

~~~sql
BEGIN;

-- Lock account state first; issuance/cancellation/consumption flows
-- must follow the same locking convention.
SELECT recovery_epoch
FROM recovery_account_state
WHERE account_id = :server_account_id
FOR UPDATE;

-- :locked_epoch is the value the server just read under the lock.
UPDATE recovery_token
SET state = 'CONSUMED',
    consumed_at = clock_timestamp(),
    operation_id = :server_operation_id,
    version = version + 1
WHERE token_id = :token_id
  AND token_digest = :verified_digest
  AND account_id = :server_account_id
  AND purpose = :expected_purpose
  AND recovery_epoch = :locked_epoch
  AND state = 'ISSUED'
  AND expires_at > clock_timestamp()
RETURNING account_id, recovery_request_id, operation_id;

-- Proceed only if exactly one row was updated.
-- Apply the validated account change in the same transaction.
-- An outbox event can be recorded here.

COMMIT;
~~~

`tokenId` or `tokenDigest` needs an appropriate unique constraint so the statement cannot unintentionally consume multiple privileges. If it does not update exactly one row, do not run the protected operation and classify the error afterward.

In PostgreSQL, `RETURNING` provides data from the rows actually updated. Under Read Committed, concurrent updates on the same row must wait, and the `WHERE` condition is re-evaluated against the updated row version from the prior transaction. These properties support the conditional update pattern; they do not automatically resolve business conditions residing in other rows. See [PostgreSQL — UPDATE](https://www.postgresql.org/docs/current/sql-update.html) and [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

Locking the account state in the example coordinates epoch increments with token consumption. This measure only works if all related update paths adhere to the same protocol. Reading the epoch from a cache and updating the token in the database does not provide the same guarantee.

Time must be checked at the authoritative decision point. For requests that wait long on locks, do not rely solely on a timestamp captured at the start of the HTTP request to conclude the token is still valid.

## 6. Transaction boundaries in the service

The hypothetical Java code below illustrates service responsibilities, not a complete implementation:

~~~java
RecoveryResult completeRecovery(
    PresentedToken presented,
    RecoveryCommand command
) {
    TokenLookup lookup = tokens.lookupByDigest(
        tokenDigester.digest(presented)
    );

    if (lookup == null) {
        throw new InvalidRecoveryProof();
    }

    return transactions.required(() -> {
        RecoveryAccount account =
            accounts.lockForRecovery(lookup.accountId());

        // Pre-transaction lookup is not an authorization decision.
        RecoveryToken token =
            tokens.lockCurrentVersion(lookup.tokenId());

        policy.requireValidAndAllowed(account, token, command);
        bindings.requireSamePurposeAndRequest(token, command);
        proofs.requireValidSecret(token, presented);

        String operationId = operationIds.newId();

        tokens.consumeOnceOrThrow(
            token, account.recoveryEpoch(), operationId
        );

        // Include only changes that can commit with this data store.
        RecoveryResult result =
            accountChanges.apply(account, token, command);

        outbox.recordRecoveryCompleted(operationId, account.id());
        return result;
    });
}
~~~

`consumeOnceOrThrow` must still verify state and expiration at the authoritative write operation, not rely solely on the token object already loaded in memory.

The transaction layer in the example must roll back if any check or mutation fails. Calling a remote service does not automatically become part of the transaction merely because it sits inside the callback.

If session revocation or MFA replacement happens in another service, a durable operation model is needed:

1. Record consumption and the pending operation in the same commit.
2. Dispatch the work through a mechanism capable of resuming after failure.
3. The receiving service persists `operationId` alongside the business effect atomically or equivalently.
4. Resending the same `operationId` produces no additional mutation.
5. Announce completion only once mandatory security conditions are met.

This coordinates replay state with receiver-side idempotency. An outbox prevents losing the intent to send after commit, but does not by itself make remote effects happen exactly once.

## 7. Multiple servers must reach the same decision

Suppose instances A and B both process token T:

~~~text
A reads: ISSUED
B reads: ISSUED
A consumes and commits
B tries to consume: ISSUED condition is no longer true
B refuses to create a new operation
~~~

The key is that A and B must contend on the same authoritative state. Two separate in-memory copies do not create a shared decision point.

| Storage location or read mode | What can it be used for? | Limitations |
| --- | --- | --- |
| In-memory within one JVM | Local optimization, coalescing duplicate requests | Restarts or other instances do not know the history |
| Shared cache | Reducing queries, distributing secondary decisions | Must not lose decision data and treat token as unused |
| Database with conditional writes | Consumption decision and mutation in the same transaction | Requires appropriate durability, topology, and failover handling |
| Potentially lagging read replica | Reporting and observability when stale data is acceptable | Never use stale `ISSUED` state to grant privileges |
| Audit logs | Investigation and statistics | Post-event logging does not replace blocking duplicate consumption |

An atomic update only resolves contention within the scope it actually protects. It does not automatically ensure data is durably replicated across all replicas, nor ensure failover does not lose a just-confirmed consumption.

In multi-region deployments, pick one authoritative write point per token or use a data store with sufficiently strong consistency for that decision. If two independent regions are both allowed to conclude "unused" during a partition, a token can be accepted in both.

When the state store is unreachable, do not fall back to checking only signature or expiry to let recovery continue. Return an appropriate temporary error and keep the privilege unconsumed if no commit occurred. If commit outcome is unknown, query the authoritative operation before deciding to retry.

### Why local mutexes are insufficient

`synchronized` or an in-process lock can serialize threads within that process. With two instances, each instance still has its own separate lock.

A distributed lock also does not replace consumption state. If a lock's lease expires while the old operation is still running, a new worker can proceed. Authority to apply the final mutation still needs protection via atomic conditions, versioning, or rejecting stale owners.

## 8. Retention time differs from validity time

There are three distinct timeframes:

- **Acceptance deadline:** after this point the token must not be used.
- **Anti-replay data retention:** must be kept long enough not to reopen the privilege.
- **Investigation data retention:** depends on operational needs and data policies.

In the used-proof list model, the cleanup condition can be expressed as:

~~~text
used-marker deletion time
    > latest time any verifier could still accept the token
      + defined operational safety margin
~~~

The acceptance deadline must account for clock skew and any supported windows. The safety margin must tie to a concrete operational model; never use it to mask a verifier that can extend validity indefinitely.

Illustrative example:

- Token has `expiresAt = 09:10:00`.
- A verifier allows an extra 30 seconds of skew.
- The used marker is deleted at 09:10:00.
- At 09:10:10, a copy of the token can still pass the time check, with no used marker left to block it.

The flaw is using a cleanup boundary shorter than the actual acceptance window. The TTL of a used marker must not default to a short interval from consumption time if the token can still be accepted later.

In the issued-privilege list model, missing records are always rejected, so deleting a used record does not automatically revive the token. However, the system may lose the ability to distinguish replay from an unknown token, as well as data supporting retries. Those needs must be weighed separately.

Never recreate an `ISSUED` record from a stale cache or issuance history just because the current record no longer exists. Such reconstruction could reverse the meaning of deletion or revocation.

### Avoid sliding TTLs for recovery privileges

A page view, polling request, or resend must not automatically extend the consumption deadline. If policy allows issuing a new privilege, the new privilege must have its own identifier and clear relationship to the old one.

For short codes whose values can collide across issuances, state must bind to the corresponding issuance or challenge. Never use the code string itself as a permanent global identifier.

## 9. Legitimate retries and replay can look alike

A user may resend a request because they saw no response:

~~~text
Client sends request
Server consumes token, changes password, commits
Connection drops before client receives result
Client resends the same request
~~~

The second submission must not trigger another password change. Yet one must not automatically conclude the user had malicious intent.

It can be handled in one of two explicitly designed ways:

- Reject reusing the token and guide the user to sign in with the new credentials or start an appropriate flow.
- Return a minimal outcome of the completed operation if the request context is authorized to view that result.

Idempotency keys must bind to the account, operation, and command payload. Reusing a key with a different target password or change set must not inherit the old result.

Never return a new session, new recovery grant, or old secret to anyone who merely knows an idempotency key or consumed token. An "operation already processed" response is completely different from re-issuing access privileges.

Do not resolve failures by clearing `CONSUMED` and retrying. If commit succeeded but the response was lost, that turns a communication error into the ability to re-execute a security operation.

Also do not use a GET link-open as the moment sensitive changes complete. Email scanners, previews, and prefetchers can open URLs before the user. If the flow exchanges the token for a temporary recovery context, that exchange must also consume atomically and manage the privileges of the new context; do not simply omit one-time checks in the later step.

## 10. Revocation, re-issuance, and recovery epochs

Merely blocking reuse of token T does not address other privileges already issued for the same account.

For example, a user has T1 from yesterday and T2 just received. After completing with T2, the system needs a clear policy on T1:

- Keep T1 valid until expiration.
- Revoke all tokens with the same purpose.
- Revoke all pending recovery privileges for the account.

For operations with takeover risk, leaving old privileges active can give an attacker a way back in. The choice must align with the risk model, not merely database convenience.

**Recovery epoch** is one way to represent generational invalidation. The token records the generation at issuance; the server compares it against the current generation at consumption. When policy requires cancelling all old privileges, the generation is changed.

Points to maintain:

1. Issuance, epoch increments, and consumption must be coordinated on authoritative state.
2. Never take a client-supplied epoch as the current value.
3. Incrementing the epoch does not replace per-token one-time state checks.
4. Every endpoint using recovery privileges must check the generation, including internal endpoints and MFA enrollment continuation paths.
5. Revoking authenticators or sessions is a separate decision, not an automatic side effect solely because a token became `CONSUMED`.

If a new request immediately invalidates all old requests, an outsider could repeatedly click "forgot password" to void the account owner's links. Abuse limits and deliberate invalidation timing are required; do not default to letting unauthenticated initiations cancel the user's privileges.

### Database restores can resurrect used privileges

A backup may hold T in `ISSUED` state whereas before the incident T was already consumed. Restoring the backup rolls database history backward; an old token still held by a user or attacker can appear unused.

Recovery plans must invalidate affected recovery privileges before reopening consumption. With an issued-privilege list model, active privileges in the restored data can be revoked. With self-contained tokens, key rotation or scoped issuance generations may be required.

Do not merely increment a counter from an old snapshot and assume it was never used before the incident. A generation that already existed in the lost portion of history could accidentally be reused. Post-restore invalidation mechanisms must avoid colliding with old generations and be checked across all relevant verifiers.

## 11. Observing replay without leaking proof

Public responses generally do not need to reveal whether a token was used, revoked, or which account it belongs to. A generic message like "This request is no longer valid" can reduce state enumeration; response timing and queryability should also be considered.

Internally, outcomes can be distinguished:

| Internal outcome | Operational meaning |
| --- | --- |
| `CONSUMED_SUCCESS` | Consumption and operation committed |
| `ALREADY_CONSUMED` | Already-used state; no new operation executed |
| `EXPIRED` | Outside acceptance window |
| `REVOKED` | Privilege was revoked |
| `BINDING_MISMATCH` | Wrong purpose, transaction, or generation |
| `INVALID_PROOF` | No valid proof |
| `STATE_UNAVAILABLE` | Unable to make an authoritative decision |
| `OUTCOME_UNKNOWN` | Uncertain whether the prior transaction committed |

Do not infer `ALREADY_CONSUMED` from a public `tokenId` alone if the sender has not proven possession of the proof. Diagnostic details must not turn into a token-history lookup API for outsiders.

Logs should use internal identifiers, result codes, timestamps, and necessary `operationId`. Never log raw tokens, OTPs, URLs containing secrets, or full request bodies. Even digests of short codes can assist offline brute-forcing if leaked, so do not treat every hashed value as safe to write to logs.

A single duplicate may be a legitimate retry. Multiple duplicates across contexts or following a sensitive change warrant monitoring, but do not automatically lock accounts based solely on requests outsiders can generate.

Logging budgets and error-state creation must be bounded. Do not let outsiders feed unlimited fake `tokenId` values into the replay store and exhaust memory or storage capacity.

## 12. Applying to account recovery types

**Password reset:** the token may produce only one password-change operation. Consumed state must accompany the authoritative mutation; issuing sessions afterward requires separate policy.

**Replacing MFA after device loss:** beyond token state, bind to the verified transaction. A password reset privilege does not automatically become authority to delete all MFA methods.

**Enrolling a replacement passkey:** recovery approval and completing new key registration may be two steps. Single-use privileges at each step must be managed, and the target key must match the authorized data. Never reuse one approval to register multiple keys.

**Using backup recovery codes:** consume the exact code or exact record in the code set. Do not mark the entire set used if policy permits individual codes independently, and do not allow one code to be used concurrently across two instances.

The overarching design rule is: **every recovery privilege has a clear identity, is consumed at a shared decision point, and produces no repeated effects after commit**. Expiration, revocation, retries, failover, and restores must all preserve that meaning.
