# Backup code regeneration for account recovery

## 1. What problem does backup code regeneration solve?

Within the **Backup Code Recovery** chapter, a backup code is a pre-issued secret allowing a user to authenticate when they lose a regular method, such as a phone with an MFA app or a device holding a passkey. Each code can only be used once under the system's authentication policy.

**Backup code regeneration replaces an existing code set with a new code set and invalidates all remaining codes from the old set.** This is a credential rotation operation, not merely re-downloading a file.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this flow must protect the account even when the user loses their password, MFA, passkey, or authentication device. It is essential to distinguish two things: verifying that the requester is authorized to replace codes, and executing the replacement consistently. A flawless database transaction can still serve an attacker if input authorization is too weak.

For example, Lan has three codes left in her old set and just used one to sign in after losing her phone. When generating a new set of ten codes, the system must invalidate the two unused old codes. If both sets remain active, a leaked copy of the old set still allows someone else to recover the account.

Situations commonly requiring regeneration:

- The user has nearly used up or exhausted their backup codes.
- The user lost their printed copy, lost their code file, or suspects someone copied their codes.
- The user resolved a lost-device incident and wants to rotate recovery secrets that may be exposed.
- Security policy requires rotating the code set after a high-risk recovery.

After this lesson, learners will be able to design regeneration authorization conditions, code set storage, atomic set switching, duplicate request handling, and session impacts.

## 2. Distinguishing using, viewing, and regenerating codes

| Operation | Outcome | Security conditions to note |
| --- | --- | --- |
| Using a backup code | Consumes one code from the active set | Verify code is valid, unused, in the current set; mark single-use atomically |
| Viewing remaining code count | Displays count without displaying secrets | Read count from the active set and check account owner authorization |
| Re-viewing all issued codes | Requires the system to retain secrets or decryptable copies | Unavailable in designs that store only verifiers |
| Regenerating a code set | Issues a new set and invalidates the old set | Re-authentication, risk checks, atomic switchover, and change notification |
| Recovering when all factors are lost | Re-verifies account ownership through another workflow | Never let a regenerate button bypass identity recovery procedures |

The design in this lesson stores only code verifiers on the server and delivers plaintext codes to the browser in the initial issuance response. Therefore, the management UI has no feature to read back old code sets. Users who lost their saved copy must go through regeneration with re-authentication.

Regenerating codes also does not automatically reset passwords, enroll new passkeys, change recovery emails, or terminate all login sessions. Those actions have their own preconditions and revocation scopes, which must be coordinated during incident response.

## 3. Threat model and invariants

### 3.1. Attackers may already have partial access

Do not consider only unauthenticated outsiders guessing codes. More concerning scenarios include:

1. An attacker hijacks a session cookie without controlling a strong authentication factor.
2. A backup code is copied from a screenshot or printout.
3. The attacker uses that code to recover the account, then regenerates codes to lock the owner out of the old set.
4. A regeneration request is submitted twice due to double-clicking, proxy retries, or dropped connections.
5. Two devices regenerate simultaneously, or a code redemption runs concurrently with regeneration.
6. Plaintext codes leak into logs, UI analytics, emails, caches, or support tooling.

### 3.2. Properties the system must always uphold

- An account has only one active code set at a time under the primary model of this lesson.
- Only codes belonging to the active set are accepted; checking `consumed_at` alone is insufficient.
- A code never produces two successful authentications, even under concurrent requests.
- Switching to the new set and invalidating the old set succeed or fail together inside the regeneration transaction.
- Only sessions and authentication proof permitted by policy are authorized to regenerate.
- Resending the same completed request does not create an extra code set.
- Plaintext codes never enter long-term server storage, logs, or security notifications in this design.

Additionally, the system must clearly define when code verification is considered complete. If a code is checked first and a session is issued in a later step without rechecking the recovery version, a stale verification result could be used after the code set has already been revoked.

## 4. Who is permitted to regenerate?

### 4.1. Having an active session is not enough

Regeneration requires **re-authentication for sensitive actions**, commonly called step-up authentication. The server checks authentication recency, method, risk level, and granted action scope. Whether re-entering a password is appropriate depends on account type and policy; passkey-only accounts should not be forced to create a password just to use this feature.

| User state | Appropriate handling |
| --- | --- |
| Still has a registered strong method and normal active session | Require re-authentication with a sufficiently strong method, then issue a short-lived regeneration grant |
| Just signed in with a backup code | Maintain recovery session context; apply dedicated policy before allowing credential changes |
| Still has password but lost MFA and out of codes | Transition to the designed recovery process for lost MFA |
| Lost all methods, provides only email or username | Do not allow direct regeneration; require a dedicated identity verification flow |
| Signs of compromise or recently changed recovery channel | Escalate verification, delay the action, or handle via a controlled support flow |

There is no universal rule banning all recovery sessions from regenerating. If a system allows using the last backup code to continue re-establishing access, policy must state required additional proof, session restrictions, waiting periods if any, and owner notifications. Never assume using one backup code automatically satisfies every security-change requirement.

### 4.2. Short-lived action grants

After re-authentication, the server can create an action grant record with attributes such as:

```text
action_grant:
  account_id
  session_id
  action = REGENERATE_BACKUP_CODES
  authenticated_at
  authentication_method
  recovery_version
  expected_generation_id
  expires_at
  consumed_at
```

This is an illustrative data model, not a requirement to send all fields to the browser. The browser only needs an unguessable reference; the server holds and checks the authoritative data.

The grant must be bound to the right account, right session, right action, and verified code set or recovery version. Expired, used, revoked grants, or grants issued prior to a relevant security change must be rejected. If using self-contained tokens, server-side mechanisms are still needed to enforce single-use and revocation when necessary.

If a backup code was used to obtain this action grant, code consumption and grant issuance must be protected by an appropriate transaction. If the user abandons the flow before regeneration, the consumed code must not automatically come back to life. The UI should help users understand that authenticating with a backup code is genuinely single-use.

### 4.3. Avoid creating uncompletable dependency loops

A design requiring a lost MFA device to regenerate backup codes leaves users trapped. The solution is a risk-appropriate recovery flow, not stripping all verification checks from the regeneration endpoint.

Support staff should also never read or send the existing code set. If support assists recovery, separate role permissions and verification are needed; once the user regains access, they receive a new set through a controlled flow.

## 5. Generating codes and storing verifiers

### 5.1. Generating independent secrets

Codes must be generated using a cryptographic random number generator. Never derive codes from email addresses, timestamps, account sequence numbers, old codes, or simulation PRNGs.

An illustrative configuration is ten codes, each drawn from 128 random bits and encoded into an easy-to-store string. That count and length are illustrative choices for this example, not a mandatory threshold for every product. Grouping characters with hyphens aids human reading and entry, but adds no entropy. Never move part of the entropy into a fixed prefix and still count that prefix as random data.

Codes within a set must be distinct. If the random generator fails, the operation must fail; never fall back to a weaker random source. The system cannot know how many printouts or copies the user still holds, so replacing a set must revoke the entire old set.

### 5.2. Do not store plaintext codes like viewable passwords

For high-entropy codes like the example above, verifiers can be stored using HMAC with a server key managed separately from the database:

```text
verifier = HMAC-SHA-256(
    server_key[key_id],
    encode(
        "backup-recovery-code:v1",
        tenant_id,
        account_id,
        generation_id,
        canonical_code
    )
)
```

`encode` must have a deterministic format with clear field boundaries, such as a length-prefixed binary structure. Never concatenate strings arbitrarily using a delimiter that might appear in the data.

Binding to account and code set prevents scope confusion. `key_id` identifies which key to use; never store the secret key in the same row as the verifier. Key rotation must plan for still-valid sets: retain old verification keys for an appropriate window or require controlled reissuance. New verifiers cannot be computed from old verifiers without plaintext codes.

HMAC does not make short, guessable codes secure. If using low-entropy codes, re-evaluate storage design, guessing resistance upon data breach, and attempt-limiting policies. Never use the example above to justify codes consisting of only a few digits.

Normalize codes using a single rule at both issuance and verification. UI-inserted hyphens may be stripped or case ignored if the alphabet supports it. Never silently convert visually similar Unicode characters, truncate codes, or accept multiple ambiguous interpretations.

### 5.3. Minimal data model

| Entity | Key fields | Role |
| --- | --- | --- |
| `recovery_state` | `account_id`, `active_generation_id`, `recovery_version` | Coordinates active set and per-account concurrency locking |
| `recovery_generation` | `id`, `account_id`, `status`, `created_at`, `revoked_at`, `key_id` | Tracks lifecycle of a code set |
| `recovery_code` | `generation_id`, `verifier`, `consumed_at` | Verifies and consumes individual codes |
| `action_grant` | Subject, session, action, version, expiration, state | Authorizes exactly one sensitive operation |
| `regeneration_operation` | `account_id`, `idempotency_key`, request fingerprint, non-secret result | Prevents regenerating duplicate sets on retried requests |
| `security_outbox` | Event type, account, operation ID, timestamp | Emits notifications after changes commit |

Appropriate unique constraints should exist, such as `(account_id, idempotency_key)` per operation and `(generation_id, verifier)` per code within a set. Foreign keys and queries must ensure codes belong to the right account; never trust a client-supplied `generation_id` as authorization proof.

## 6. Primary regeneration flow: switching sets in one transaction

### 6.1. User agreement before sending the request

The UI must state clearly: **"Creating a new code set will invalidate all old codes immediately upon success."** Users should prepare a safe storage location before confirming. Browsers must never trigger this change via a `GET` request, merely by opening a page, or via automatic reload.

The primary flow in this lesson switches sets at commit time. If an "I have saved these codes" button appears on the result screen, that button only records user acknowledgment; it does not determine whether the old codes are still valid.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Auth service
    participant D as Database
    participant N as Notification worker
    U->>B: Choose to generate new code set
    B->>A: Re-authenticate for regeneration action
    A-->>B: Short-lived action grant reference
    B->>A: POST regenerate + idempotency key + expected set
    A->>A: Check session, CSRF if needed, risk, and rate limits
    A->>D: Begin transaction, lock account recovery state
    A->>D: Check duplicate operation, grant, and current version
    A->>D: Store new set verifiers, revoke old set, swap pointer
    A->>D: Consume grant, save operation outcome, and outbox event
    A->>D: Commit
    A-->>B: Return plaintext codes of new set, forbid caching
    B-->>U: Display codes and explicit save options
    N->>D: Read committed event
    N-->>U: Notify change, without codes
```

### 6.2. Illustrative API contract

```http
POST /me/recovery-codes/rotate
Idempotency-Key: <random-value-for-one-operation>
Content-Type: application/json

{
  "expectedGenerationId": "<currently-active-set>",
  "actionGrant": "<regeneration-grant-reference>"
}
```

The server resolves the account from authenticated context rather than selecting an account from an arbitrary `accountId` in the body. For cookie-authenticated apps, appropriate CSRF protection is required. An idempotency key does not replace authentication, authorization, or CSRF protection.

A successful response may contain `generationId`, creation timestamp, code count, and the plaintext code list. Returned data must be excluded from response logs, error logs, trace collectors, and UI session replay tools.

Outcomes should carry distinct semantics:

| Business outcome | Client handling |
| --- | --- |
| Re-authentication required | Complete the required authentication step before resending |
| Expected code set changed | Reload state and ask the user to decide; do not automatically keep rotating |
| Completed, but plaintext codes cannot be returned again | Clearly inform the user and guide them to regenerate with re-authentication if unsaved |
| Rate limit exceeded | Display retry-after timing if available; do not loop retries |
| Request ineligible per policy | Direct the user to the appropriate verification or recovery step |

These are illustrative business states. Concrete HTTP status codes must align with the system's API contract.

### 6.3. Transaction handling pseudocode

```text
rotateBackupCodes(authenticatedSession, request):
    requireAuthorizedAccountSession(authenticatedSession)
    enforceCsrfWhenApplicable(request)
    enforceRiskPolicyAndRateLimits(authenticatedSession, request)

    # Generate via CSPRNG; keep plaintext codes transiently in handler memory.
    candidate = generateNewGenerationAndPlaintextCodes()

    result = transaction:
        state = lockRecoveryStateForUpdate(authenticatedSession.accountId)

        prior = findOperation(state.accountId, request.idempotencyKey)
        if prior exists:
            requireSameRequestFingerprint(prior, request)
            return prior.nonSecretOutcome

        require(state.activeGenerationId == request.expectedGenerationId)
        grant = lockActionGrant(request.actionGrant)
        requireValidSingleUseGrant(
            grant,
            authenticatedSession,
            action = REGENERATE_BACKUP_CODES,
            expectedGenerationId = state.activeGenerationId,
            recoveryVersion = state.recoveryVersion,
            now = authoritativeServerTime()
        )

        insertNewGenerationAndVerifiers(candidate, state.accountId)
        revokeGeneration(state.activeGenerationId)
        setActiveGeneration(state.accountId, candidate.generationId)
        incrementRecoveryVersion(state.accountId)
        markGrantConsumed(grant)
        saveOperationWithoutPlaintextCodes(request, candidate.generationId)
        insertSecurityOutboxEvent(state.accountId, candidate.generationId)

        return newlyCommittedOutcome(candidate.generationId)

    if result identifies candidate as the newly committed generation:
        return oneTimePlaintextResponse(candidate)
    else:
        discardCandidateAndReturnNonSecretOutcome(result)
```

This pseudocode illustrates ordering and transaction boundaries, not a complete library. Session, policy, and grant checks must protect against acting on stale results if security state changes concurrently. Grant expiration must be checked inside the transaction after waiting on locks.

Notably, check whether the operation already completed before requiring an unused grant or matching expected generation. Reversing the order would cause a retry after a successful run to fail because that very success consumed the grant and rotated the set. Still, every retried request must be authenticated and bound to the right principal before seeing the operation result.

Workflows sharing data must follow the same lock order, such as locking the account's `recovery_state` first before locking grants or codes. In-memory locks within one process are insufficient when running multiple service instances.

## 7. Concurrency: locking only during regeneration is not enough

### 7.1. Code verification paths must share the same coordination mechanism

Suppose request A regenerates the code set while request B uses an old code. If only A locks state, B can still verify against stale data and issue a session after the code set was revoked.

One way to implement this is having both paths lock the account's `recovery_state` row, then check the active set on a data source with appropriate consistency:

```sql
-- Illustrative SQL in PostgreSQL syntax.
BEGIN;

SELECT active_generation_id, recovery_version
FROM recovery_state
WHERE account_id = :account_id
FOR UPDATE;

-- Within the same transaction, verify active set is still ACTIVE,
-- compute verifier for account and that exact set before updating.
UPDATE recovery_code
SET consumed_at = CURRENT_TIMESTAMP
WHERE generation_id = :locked_active_generation_id
  AND verifier = :computed_verifier
  AND consumed_at IS NULL
RETURNING generation_id;

-- Only when exactly one row is updated, complete the authentication effect
-- or issue a recovery grant bound to recovery_version here.
COMMIT;
```

Active-set validation and authentication-effect creation are kept in comments to keep the example brief; they must not be omitted in implementation. If verification and session issuance span multiple steps, the final step must recheck `recovery_version` and revocable conditions. Never issue a session based solely on a previously stored `codeWasValid = true` flag.

Expected outcomes by completion order:

- If regeneration commits first, the request using an old code is rejected.
- If code usage completes first, that usage may succeed. Subsequent regeneration cannot alter the past; session management policies must handle the issued session.
- If an intermediate privilege was created first and regeneration occurs next, that privilege must be blocked once the bound version or code set no longer matches.

Never use lagged read replicas or caches as the final source of truth for code validity. Queries showing remaining counts may tolerate defined lag, but secret verification must observe revocations promptly.

### 7.2. Two simultaneous regeneration requests

With the same idempotency key and identical payload, only one set replacement is recorded; the duplicate receives the completed status without creating another set.

With two distinct keys targeting the same `expectedGenerationId`, the request winning first replaces the set successfully. The later request must report a state conflict. Never silently refresh `expectedGenerationId` and continue, as that could immediately invalidate the codes just displayed on the first device.

Expected set binding and single-use grants complement data locks. Locks serialize transactions; business preconditions decide what subsequent operations are still allowed to do.

## 8. Retries and lost responses

### 8.1. Committed does not mean the user received the codes

A common failure mode:

1. The server creates the new set, revokes the old set, and commits successfully.
2. The connection drops before the browser receives the plaintext codes.
3. The user clicks retry.

If each retry generates a new set, the user could keep a code set already invalidated by the next retry. Conversely, if the system stores only verifiers, it cannot recover plaintext codes from stored data to return them again.

The design in this lesson chooses **idempotency for state-changing side effects**, without promising to replay the same secret content. The operation record stores only the set identifier and a non-secret result. When the same key arrives again, the server indicates the operation completed and plaintext codes cannot be returned via this resend.

The system can determine whether the set created by that earlier operation is still active or has since been replaced. Never return an "active" status from historical results without checking current state.

If the user did not receive or save the codes, they must re-authenticate and run a new operation with a new idempotency key against the current active set. The UI must clearly explain that the old codes were invalidated and no stored data exists to recover the just-issued set.

### 8.2. Alternative choices require a different design

A product wanting to return the exact same codes on retry could retain an encrypted secret bundle for a very short period. That adds a recoverable secret store; it requires defining encryption keys, expiration, retrieval permissions, session binding, deletion mechanisms, and backup protection. Never describe that option as if only hashes were stored.

Another variant prepares the new set and switches sets only after the user confirms saving. That variant can improve completion rates, but requires explicitly designing `PENDING` sets, expiration, confirmation authorization, and concurrency handling. A confirmation button also does not prove the user's saved copy is actually safe.

Above all, never mix two rules: telling the user "old codes are invalidated" while actually keeping old codes active until some unclear confirmation step.

## 9. Displaying and safeguarding the new code set

Codes are useful only if the account owner can use them after losing regular sign-in methods. The result screen should clearly state that this is a new set, its creation time, code count, and that the old set is no longer valid.

Measures appropriate for screens displaying secrets:

- Use protected transport and return appropriate cache headers such as `Cache-Control: no-store`; never put codes in URLs, navigation history, or page titles.
- Never write codes to `localStorage`, long-lived synced state, or service worker caches.
- Exclude secret fields from analytics, client logs, error reporters, and session replay tools. `no-store` does not replace controlling these channels.
- Copy to clipboard only on explicit user action; explain that the clipboard may be accessible to other apps or devices depending on environment.
- If offering download or print, do so only via explicit user action and remind users to store copies safely.
- Avoid sending code sets via email or text messages because those channels may themselves be part of a compromise scenario.

Keeping a backup outside the device that could be lost is practical—such as a safely stored printout or a secret vault suited to the user's situation. If choosing a password vault, consider whether the user can still unlock it if they lose their device, and avoid a circular dependency: needing a backup code to unlock the very vault holding the backup code.

The server retains plaintext only for the scope of processing needed. In runtimes with immutable strings and garbage collection, never promise that the app can immediately wipe every copy from memory. Minimize retention duration and copy count, while protecting memory dumps and diagnostic data.

## 10. Set revocation and session controls

### 10.1. Invalidating a code set does not make existing sessions vanish

Backup codes are an authentication input. Once a session is issued, it typically relies on separate tokens or cookies. Changing `active_generation_id` only blocks future uses of old codes unless session verification also enforces a related revocation policy.

Therefore, decide separately:

| Scenario | Session policy to consider |
| --- | --- |
| Routine regeneration from a trusted session | Keep current session per policy; revoke old action grants tied to the code set |
| Lost printout with no signs of use | Review sign-in activity, provide session termination controls, and send change notification |
| Evidence backup codes were leaked or misused | Block old codes; revoke suspicious sessions and refresh tokens per session management model |
| Regeneration right after recovering via a code | Maintain recovery session restrictions until elevation requirements are met |
| Lost device holding both authentication factors and active sessions | Coordinate revoking the device, factors, and sessions; replacing backup codes alone is insufficient |

`recovery_version` can invalidate pending recovery grants. If the system wants to revoke sessions as well, a mechanism like session versions or revocable session lists must be enforced wherever sessions are checked. Incrementing a database column alone does not immediately invalidate self-contained tokens accepted by other services.

Do not clear a "session originated from recovery" marker simply because the user generated a new code set. Possessing a new code set is not independent proof that prior compromise risk has been resolved.

### 10.2. Security alerts aid compromise detection

Notifications should state that backup codes were just replaced, provide the timestamp, and explain how to act if the owner did not perform it. Appropriate device context may be included, but never plaintext codes, action grants, or idempotency keys.

Notification and recovery channels that were recently changed must be factored into risk evaluation. Do not treat successful alert delivery as identity verification; the owner may not have read it yet, or the channel itself may be controlled by an attacker.

Writing the event to an outbox inside the same transaction as set replacement avoids sending success alerts for rolled-back transactions. Delivery workers must handle retries and deduplication. Post-commit notification failures must never silently reactivate old codes.

## 11. Abuse prevention and activity logging

Rate limits should account for account, session, request source, and risk level. Limiting by IP address alone fails against distributed attacks and can affect multiple users sharing a network.

Signals worth monitoring include repeated re-authentication attempts, multiple regeneration requests in a short window, consecutive factor changes after recovery, and frequent set conflicts across devices. Do not automatically conclude every retry is an attack; dropped connections also produce duplicate requests.

Never adopt a rule like "lock recovery permanently after a few bad requests," as outsiders can abuse it to deny service to the account owner. Responses must be bounded with proper recovery paths, such as progressive delays or policy-driven extra verification.

A useful audit event may include:

```text
event_type = BACKUP_CODES_REGENERATED
account_id
operation_id
old_generation_id
new_generation_id
actor_session_id
authentication_method
policy_decision
timestamp
```

Log session and environment attributes only as needed, with read access controls and retention limits. Never log plaintext codes, verifiers, session cookies, auth tokens, action grants, or full request bodies. That data is unnecessary to know who replaced a set and when.

Operational metrics can include completion rate, user-reported lost-response rates after commit, retried requests, set conflicts, transaction latency, and notification failures. Never place codes or secret identifiers into metric labels.

## 12. Partial failures and handling

| Failure point | State to preserve | Appropriate behavior |
| --- | --- | --- |
| Re-authentication fails | Current set remains unchanged | Do not issue regeneration grant; enforce attempt limits |
| Random generation fails | Do not switch sets | Abort operation; never fall back to a weaker RNG |
| Partial write of new set before commit | No new active set | Roll back all changes in the regeneration transaction |
| Grant expires while waiting on lock | Current set unchanged | Recheck expiration inside transaction and require re-authentication |
| Commit succeeds but response lost | New set active, old set invalid | Look up outcome via idempotency key; do not automatically generate another set |
| User closes page before saving | Committed state does not automatically revert | Controlled regeneration if no saved copy remains |
| Notification delivery fails | New set remains active | Retry from outbox; never restore old set |
| Uncertain whether commit succeeded | Do not infer from connection error | Check operation state on authoritative source before permitting a new action |
| Database temporarily unavailable | Do not rely on stale data to authenticate | Fail closed safely and inform user they can retry |

Rolling back a regeneration transaction reverts only changes within that transaction. If a code was already consumed earlier to re-authenticate in a separate transaction, a regeneration failure does not make that code reusable.

Restoring a database from backup can also resurrect consumed codes or old sets if the system reverts to an earlier state. Incident recovery plans must address this risk using reliable revocation sources or forced reissuance after verification; never assume all codes in an old data snapshot remain valid.

## 13. Design verification scenarios

The scenarios below describe behavioral criteria for implementers; they do not replace evaluating a product's recovery policy.

| Scenario | Expected outcome |
| --- | --- |
| Valid regeneration while old set still has several codes | Exactly one new active set; all old codes rejected |
| Regeneration after exhausting codes, with another strong method available | Can re-authenticate using that method per policy |
| Out of codes and lost all remaining methods | Cannot directly issue a new set; routes to ownership verification |
| Only stolen session cookie present | Fails sensitive-action re-authentication requirement |
| Action grant from another account or session | Rejected before modifying data |
| Grant issued before the most recent set rotation | Cannot be used to regenerate again |
| Two requests with same idempotency key and same payload | One set switch; retry receives no extra code set |
| Same idempotency key but different payload | Reports key-usage conflict; does not silently rotate set |
| Two requests with different keys targeting the old set | One succeeds; the other receives a state conflict |
| Same code used concurrently twice | At most one consumption succeeds |
| Old code used concurrently with regeneration | Outcome follows lock and commit order; never issues a session from stale verification |
| Response lost after commit, followed by retry | No further rotation; response contains only non-secret status |
| Failure before commit | Old set remains valid within the scope of the regeneration transaction |
| Signed in using a code before that set was revoked | Session handled per separate session policy; never assumed auto-revoked |
| Full environment logging and monitoring enabled | No plaintext codes or action grants appear in collected data |

## 14. End-to-end walkthrough: lost phone and using the last code

Minh has a password, MFA on his phone, and one remaining backup code. His phone is lost, though he still has access to a trusted device and his saved code copy.

1. Minh enters the required credentials and uses his last code in the recovery flow. The server consumes the code once, issues a recovery session with appropriate restrictions, and records the session origin.
2. The system evaluates the lost-phone incident. If additional verification is needed before replacing factors or regenerating codes, Minh completes it; a recovery session alone does not automatically grant all privileges.
3. Minh handles the MFA method on the lost device and enrolls a replacement method per policy. For accounts with passkeys, the corresponding flow examines each lost passkey or device rather than assuming every passkey was lost at once.
4. The server issues a short-lived grant for code set regeneration. Minh confirms that the old set will be invalidated.
5. In a single transaction, the server activates the new set, revokes the old set, increments the recovery version, consumes the grant, and writes a notification event.
6. Minh saves the new set somewhere accessible if his phone is lost. If a network drop prevents Minh from receiving the codes, the UI checks operation state and guides him to re-authenticate to generate another set; it never says the old set still works.
7. The system notifies of the change and applies revocation policies to sessions, devices, or tokens tied to the lost phone. The current session is elevated only once recovery conditions are complete.

In this scenario, backup code regeneration is one step in regaining secure access. Protective effectiveness comes from binding regeneration authority to appropriate proof, switching sets consistently, and controlling sessions or methods that may have been compromised.
