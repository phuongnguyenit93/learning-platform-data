# Backup code exhaustion — When backup codes run out

## 1. The problem to solve

Within the **Backup Code Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, a backup code is a pre-prepared fallback code so users still have a recovery path when they lose access to their primary authentication method. Codes can assist when losing a phone containing TOTP, losing a security key, or losing access to a passkey. Every system must define exactly which proof a code replaces; never assume a single backup code simultaneously replaces password, MFA, and all identity verification requirements.

**Backup code exhaustion** is the condition where the currently permitted code set has no valid unused codes left. A common case is a user consuming the final code in an issued set. Without a proper replenishment workflow, the next loss of an authentication method can leave them unable to recover their account on their own.

For example, Lan has a set of 10 codes. After switching devices several times, Lan has only one unused code left. Her phone is lost again; Lan enters her valid password and the final code. The system must solve two separate things:

- Handle the current recovery using verified proof and the corresponding policy.
- Restore future fallback capability by re-establishing authentication methods and issuing replacement codes in a controlled manner.

A value of `remaining = 0` is neither identity proof nor a reason to automatically disable MFA. It merely describes an account's fallback readiness.

After this lesson, learners will be able to distinguish causes of having no usable codes left, design the last-code consumption flow, select the next recovery branch, and handle data concurrency without expanding privileges beyond existing proof.

## 2. Distinguishing exhausted codes, lost copies, and wrong inputs

A single number cannot explain why a user cannot use a code. Distinguish the state of **individual codes**, **the code set**, and **the account's recovery capability**.

| Situation | System-observable data | Meaning for the recovery flow |
| --- | --- | --- |
| Exhausted through use | Active set has no valid `UNUSED` codes left | Must replenish via an authorized action or use another method |
| Lost saved copy | Server still has unused codes, but the user cannot find them | Server-side count does not reflect actual usability |
| Old set replaced | Set is `REVOKED`, account points to a new set | Unused codes in the old set are still rejected |
| Codes expired | Codes passed the product-defined expiration window | Do not extend expiration merely because the user has no other option |
| Wrong code or reusing a used code | Failed to verify a valid code for the current transaction | Increment failure count appropriately; never consume another unused code |
| Temporarily rate-limited | Codes may still remain, but requests are throttled | This is a verification limit, not code exhaustion |
| Unable to read auth store | Service or database failure | State is indeterminate; never report it as `remaining = 0` |

In a set-managed design, usability can be defined as:

```text
usable(code, now) =
    code belongs to the account being verified
    AND code belongs to the current ACTIVE set
    AND code.state = UNUSED
    AND code is unexpired, if an expiration applies

remaining(account, now) = count of codes satisfying usable(code, now)
```

The "unexpired" condition is a design option, not an implication that all backup codes have short lifetimes like email-sent OTPs.

Loss of fallback capability can also stem from revocation or misplacement even when not all codes were consumed. Record causes such as `CONSUMED_ALL`, `REVOKED`, `EXPIRED`, or `USER_REPORTED_LOST` rather than calling everything "exhausted." This helps explain incidents and select handling branches without relaxing verification standards.

### Two counters with different purposes

`remainingCodes` measures how many codes are usable; `failedAttempts` measures failed verifications within a defined scope and window. Never decrement `remainingCodes` when a user enters a wrong code. If each wrong guess forfeited a real code, an outsider could exhaust codes without knowing any secret.

Conversely, never increment `remainingCodes` back when a user reports a connection error. Determine whether the transaction committed before deciding which flow can continue.

## 3. Choose a replenishment policy before designing screens

This lesson uses an illustrative model of a finite set of multiple single-use codes. Two replenishment policies commonly need to be distinguished:

| Policy | How it works | What must be solved |
| --- | --- | --- |
| Replace or replenish after each use | When a code is used, the flow includes a step to issue a replacement code | Delivering new code, save confirmation, and preventing uncontrolled secret creation |
| Regenerate the entire code set on demand | Remaining count decreases; user requests replacement in security settings | Early warning, regeneration authorization, and revoking the entire old set |

These choices do not automatically satisfy the same standard. NIST SP 800-63B-4, Section 4.2.1.1, requires saved recovery codes to have at least 64 bits of randomness, be stored hashed, be attempt-limited, be invalidated after use, and have a replacement code issued. If claiming compliance with that section, waiting until the set runs out and then prompting regeneration is insufficient. This requirement applies to the code type NIST describes and must be checked against how the product classifies its own mechanism. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html).

In the subsequent design, low thresholds, code counts, session lifetimes, and activation mechanics are **illustrative application assumptions** that must be selected based on real risk.

For instance, an app might issue 10 codes and warn when 2 or fewer remain. Values 10 and 2 describe behavior, not universal security thresholds.

## 4. Security invariants

An exhaustion-handling flow should preserve these conditions:

1. A code is successfully consumed only once, even across multiple servers or concurrent requests.
2. Wrong entries do not forfeit other valid codes.
3. Only transactions with sufficient policy-compliant proof receive recovery grants; knowing an account is out of codes creates no privilege.
4. Generating a new set is a sensitive action requiring explicit, still-valid authorization.
5. Used codes or codes from revoked sets never resurrect after retries, data restores, or sync errors.
6. Using the last code never automatically removes MFA, changes recovery addresses, or turns all existing sessions into trusted sessions.
7. Storage failures must halt verification-dependent operations rather than becoming an authentication bypass.
8. Replacing sets, replacing authenticators, and concluding recovery must leave audit events without logging secrets.

In particular, an open login session only shows the client holds session credentials. Before issuing a new code set, check authentication method and recency, privilege scope, current risk, and subsequent security changes.

## 5. Early detection when codes run low

The best time to act is while the user still has a usable authentication method.

On the authenticated security page, display remaining code count, current set creation time, and a "Generate new code set" action. When the count hits a low threshold, display a reminder after a successful verification or on the next visit to the security page.

Illustrative notice:

> You have 2 unused backup codes left. Create a new set and store it safely before losing access to your current authentication method.

When the user just consumed the final code, the notice can change to:

> Your last backup code has been used. Complete restoring your authentication method and save new backup codes in this security flow.

Notices should state the next step and action preconditions clearly. If the session lacks permission to regenerate the set, the UI must guide the user through appropriate verification rather than letting the action fail without explanation.

Remaining code counts should not appear in public account-lookup APIs or pre-authentication error messages. That detail can help outsiders identify accounts and tell when an owner's recovery posture is weakening. Email or push notifications only need to describe the event and link back to the app; never attach the code set.

## 6. Choosing the handling branch when no usable codes remain

Decisions rest on remaining usable proof, not merely code count.

| Remaining proof or capability | Designable branch | Conditions and limits |
| --- | --- | --- |
| Still has another registered authenticator, such as another passkey or security key | Re-authenticate, then issue a new set | Verify the authenticator actually meets the action's policy |
| Just completed transaction using the last code and accompanying proof | Continue with a narrowly scoped recovery grant | Do not require re-entering the already-consumed code |
| Only an old session remains | Check and require re-authentication or transition to recovery | Never rely on cookie presence alone to issue new secrets |
| Only password remains in an MFA-required model | Use the recovery branch designed for losing the remaining factor | Never treat code exhaustion as an exception allowing password-only login |
| Forgot password but still has another sufficiently strong method | Execute the corresponding password reset flow | Never assume backup codes are mandatory for all password-loss cases |
| No authenticators, codes, or sufficiently proven sessions remain | Transition to registered alternative recovery or appropriate verification workflow | May require waiting or fail recovery if evidence is insufficient |

A new email address entered by a requester does not become a trusted channel merely because the system can deliver mail there. Similarly, an identity document bearing a name matching a display name does not reliably prove ownership of an account never bound to that identity.

Accepted proof types and how they bind to the account must be defined upfront. Waiting periods, familiar IPs, or low risk scores can inform decisions, but cannot replace mandatory authentication proof.

Not every combination of "any code + a favorable signal" satisfies recovery requirements for a given assurance level. When evaluating against AAL/IAL, consult Section 4.2.2 of the standard directly. [NIST SP 800-63B-4 — Recovery Requirements by IAL/AAL](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 7. Last-code consumption flow

Recovery can be modeled as a multi-step transaction with an expiration and explicit state.

```mermaid
flowchart TD
    A[Receive recovery request] --> B[Check challenge and attempt limits]
    B --> C{Proof meets policy?}
    C -- No --> D[Reject; do not consume unused code]
    C -- Yes --> E[In transaction: consume code and create recovery grant]
    E --> F{Valid codes remain?}
    F -- Yes --> G[Continue recovery; prompt replenishment per policy]
    F -- No --> H[Mark exhausted; require completing fallback setup]
    G --> I[Enroll and verify authenticator if needed]
    H --> I
    I --> J[Issue and deliver replacement codes per granted authority]
    J --> K[Complete recovery; handle sessions and send notification]
```

This diagram shows one application option; it does not claim every backup code use requires replacing an authenticator. If a user only lacks their device temporarily without loss or compromise, required actions may differ from a stolen-device scenario.

### 7.1. Checks before consuming a code

The server must determine the account from trusted context, check the recovery challenge, accompanying proof, attempt limits, and code set validity. Clients must never send `mfaSatisfied=true`, remaining code counts, or permission lists that the server trusts blindly.

At this step, a matching code is not necessarily enough to finish recovery. Policy might, for example, also require a valid password or another independent proof. Never consume a code merely because syntax is valid or a matching record exists.

### 7.2. Consuming the code and granting continuation

Once the transaction is permitted, transition the code from `UNUSED` to `CONSUMED` and record continuation in the same durable transaction. Continuation authority can be represented by a **recovery grant**: a short-lived privilege dedicated to the recovery transaction.

The grant should bind to:

- Account, recovery transaction, and client context authenticated for the transaction.
- Verification timestamp, expiration timestamp, and types of proof used.
- Permitted actions, such as `ENROLL_REPLACEMENT_AUTHENTICATOR` and `ISSUE_BACKUP_SET`.
- Security state version so the grant can be invalidated if a revocation-requiring event occurs.
- Per-action usage state or progress state to prevent repeating sensitive operations.

Internal fields do not need to be returned verbatim to the browser. In particular, never put backup codes or hashes inside tokens sent to the client.

An illustrative TTL might be 10 minutes; this is an application parameter. Account for grants expiring mid-flow and how users resume with valid proof, rather than silently extending indefinitely.

### 7.3. Replacing authentication methods within scope

If replacing a lost authenticator, verify that the new method actually works before concluding recovery. For example, complete an authentication ceremony with the new passkey credential or verify a TOTP code during system enrollment.

Never put "change any security setting" into a grant out of convenience. If the flow is scoped only to MFA recovery, changing recovery emails, adding API keys, or executing high-value transactions still requires separate policies.

OWASP recommends re-authentication when changing MFA factors rather than relying solely on an active session, along with risk checks and out-of-band notifications. In a lost-factor branch, replacement authority must come from an accepted recovery workflow. [OWASP — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

## 8. Data model and atomicity

An illustrative model might include:

```text
RecoveryState
  accountId
  activeSetId
  securityEpoch

BackupCodeSet
  id, accountId, generation
  state: STAGED | ACTIVE | REVOKED
  createdAt, activatedAt, revokedAt

BackupCode
  id, setId
  verifier, verifierParameters
  state: UNUSED | CONSUMED | REVOKED
  consumedAt, consumedByTransactionId
  expiresAt, if applicable

RecoveryTransaction
  id, accountId, state, expiresAt
  verifiedEvidence, boundClientContext
  grantId

RecoveryGrant
  id, transactionId, accountId
  allowedActions, progressState, expiresAt
  securityEpochAtAuthorization
```

`STAGED` means a set is prepared but not yet accepted for recovery verification. `generation` distinguishes issuances; `securityEpoch` detects stale privileges after security changes. When a valid step inside the transaction itself increments the epoch, the system must advance or carry forward that transaction's state under explicit rules rather than letting the grant self-invalidate mid-flow with no completion path.

Code records store only appropriate one-way verification data and required parameters, never retaining original codes long-term to support "re-viewing." Hash design, entropy, salts, and attempt limits must align with code policy; never assume every string called a backup code has enough entropy to share the same storage mechanism.

`remaining` can be queried from the active set. If storing a cached counter alongside, update it inside the same transaction as consumption or revocation and provide drift detection. UI-side caches serve display only, never code acceptance decisions.

### 8.1. Preventing two requests from using the last code

A common bug is reading an unused code, granting privilege, and only later marking it used. Two threads reading together can both pass the check.

Database writes must be conditional. For example, given a verified code in the active set:

```sql
UPDATE backup_code
SET state = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP,
    consumed_by_transaction_id = :transaction_id
WHERE id = :code_id
  AND set_id = :active_set_id
  AND state = 'UNUSED'
  AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP);
```

Only `affected_rows = 1` counts as successful consumption. This statement **is not the entire transaction**: check that the set is still `ACTIVE`, the challenge is still valid, privileges are unrevoked, and account state still permits recovery. None of those checks may rely solely on data read before a concurrent modification.

A simple strategy has all consumption, set activation, and set revocation paths lock the account's `RecoveryState` record first, then lock the recovery transaction in a consistent order. Java pseudocode example:

```java
// Pseudocode: tx.required means real database commit/rollback.
// Helpers verify state rather than merely reading properties from the request.
RecoveryResult consumeBackupCode(VerifiedAttempt attempt) {
    return tx.required(() -> {
        var recoveryState = repository.lockRecoveryState(attempt.accountId());
        var recovery = repository.lockRecoveryTransaction(attempt.transactionId());

        requireBoundClient(recovery, attempt.clientContext());

        if (recovery.hasCommittedResultFor(attempt.requestId())) {
            return resumeForSameAuthorizedClient(recovery);
        }

        requireOpenAndUnexpired(recovery);
        requireCurrentAccountPolicy(recoveryState, recovery);
        requireEvidenceStillValid(recovery, attempt);

        var activeSet = repository.requireActiveSet(recoveryState.activeSetId());
        var verifiedCode = verifier.verifyAgainstActiveSet(activeSet, attempt.code());

        int affected = repository.consumeIfUnusedAndUnexpired(
            verifiedCode.id(), activeSet.id(), recovery.id());
        if (affected != 1) {
            throw new RecoveryRejected();
        }

        var remaining = repository.countUsableCodes(activeSet.id());
        var grant = repository.insertScopedGrant(recovery, recoveryState);
        repository.completeVerification(recovery, attempt.requestId(), grant.id());
        repository.insertAuditEvent("BACKUP_CODE_CONSUMED", recovery, remaining);
        repository.insertOutboxEvent("RECOVERY_VERIFIED", recovery.id());

        return RecoveryResult.continueWith(grant.id(), remaining);
    });
}
```

This example omits HTTP routing, in-memory secret handling, cookie CSRF checks, and verifier implementation details. It illustrates transaction boundaries, not copy-paste production code.

Implementation points to uphold:

- A `VerifiedAttempt` prefix does not mean skipping fresh state rechecks inside the transaction.
- Attempt limits and failure recording need a separate durable mechanism; never let a rejecting transaction's rollback erase the anti-guessing counter.
- Resuming a committed result must also verify the grant is unexpired, unrevoked, and in the right state; retries must never resurrect expired grants.
- A new set must have all code records persisted before becoming `ACTIVE`.
- Every related write path must follow the same locking or version control; locking in only one function is insufficient.
- Return acceptance only after commit succeeds. Never send a usable grant mid-transaction.
- Outbox stores post-commit notification events without plaintext backup codes.

In-memory locks within a single Java process do not protect operations across multiple instances. If using optimistic locking instead of row locks, check versions and retry the entire appropriate unit of work, not just the grant-insert statement alone.

### 8.2. Two other concurrency scenarios

**Two different codes used for the same challenge:** lock the transaction and transition the challenge out of the open state after the first success. Otherwise, a retry or two tabs could consume two codes for one single goal.

**Creating a new set while using an old set's code:** `activeSetId` updates and consumption must have consistent ordering. If the new set activates first, old-set codes are rejected. If consumption commits first, it records cleanly on the old set; subsequent set switching must never corrupt state or resurrect codes.

## 9. Code consumed but response lost

This failure is especially noteworthy when the code just used was the final code:

1. The server verifies the code and commits consumption along with the recovery grant.
2. The connection drops before the browser receives the response.
3. The user resubmits the request thinking the first attempt failed.

If the resend is treated as a fresh recovery, the system sees only an already-used code and rejects it, even though the earlier verification succeeded.

The solution is identifying the transaction via a request ID or idempotency key bound to the account, recovery transaction, and client context. For a retry of **the same committed transaction**, return the saved continuation state or reissue an equally scoped continuation artifact within the authenticated context. Do not create an independent grant and do not consume another code.

An idempotency key is not identity proof. Someone knowing the key or old code must not look up the owner's grant from a new client. If continuation authority can no longer be proven, route to another recovery option; never re-enable a consumed code.

If the database transaction actually rolled back, the code was not consumed and may be retried per policy. If the client merely timed out, rollback cannot be assumed. The API must reconcile authoritative durable state rather than relying on user perception or HTTP access logs.

## 10. Issuing a new code set without adding a backdoor

### 10.1. Authority to issue a new set

Separate "viewing how many codes remain" from "issuing new codes." The second action requires appropriate re-authentication or an unexpired recovery grant explicitly permitted to do so.

A recovery design may require users to complete enrollment and verification of a new authenticator, then allow issuing a new code set using that transaction's grant. At that point, do not ask the user for another backup code: the old set is exhausted and prior proof has been replaced by controlled continuation authority.

If account policy disallows that branch, provide another predefined proof path. Never resolve the conflict by removing checks from the issuance endpoint.

### 10.2. Staging, delivery, and activation

A two-phase flow can be used when the old set is not suspected compromised:

1. After checking authorization, create the new set in `STAGED` state, unusable for recovery yet.
2. Display codes over a protected channel to the newly authorized user; allow user-side saving or printing.
3. Require confirmation of saving, binding the confirmation to the exact set and expected version.
4. In one transaction, activate the new set, update `activeSetId`, revoke the old set, and conclude the transaction's issuance authority.
5. Send a set-replacement notification after commit and advise destroying old copies.

An "I have saved these" button only acknowledges the user's action; it does not prove the copy was saved properly or will remain accessible. Even with this confirmation step, clearly explain that all codes from the prior set will cease to be valid.

Another system might activate immediately upon issuance instead of using `STAGED`. It must then explicitly handle delivery failures. Both approaches carry trade-offs; never assume successful database writes mean the user received and saved the codes.

If the old set is suspected stolen, incident revocation must happen immediately per policy. Never keep a suspected-compromised set active merely because the user has not confirmed saving the new set. Convenience during rotation must not extend the usability of a secret considered unsafe.

### 10.3. Limiting secret exposure and retries

In a display-once design, plaintext codes are generated and delivered within the authorized flow; long-term storage holds only verification data. The display page must restrict caching, never send codes via query strings, and prevent analytics or session replay tools from capturing content.

If the user loses the response before seeing the `STAGED` set, plaintext cannot be retrieved from hashes. One option is cancelling the unactivated set and creating a new set under still-valid authority. Bind the operation to the same transaction and limit creation attempts to avoid spawning many concurrent staged sets.

If the new set is already `ACTIVE` yet the user failed to save it, reissuing is a fresh controlled replacement operation. Never return plaintext sets from audit logs and never restore a revoked set. Retries of the activation API must return the outcome for the exact committed set without activating another set.

The issuance path also needs CSRF protection when cookies are used, rate limiting, and server-side authority checks. Otherwise, a session hijacker could repeatedly rotate sets to destroy the account owner's saved backup.

## 11. Session controls and abuse prevention

### 11.1. Do not turn backup codes into default sign-in

Repeatedly consuming codes may indicate a user is treating them as daily sign-in or never fixed their primary authenticator. When detecting this trend, guide them to enroll a stable method and review unusual activity.

Never auto-generate a new set and email it after failed entries. That delivery path can become a secret leak or a harassment tool against the account owner.

### 11.2. Attempt limits without creating an account-sabotage vector

Combine limits per account, recovery transaction, and request source to stop distributed code guessing. IP-only limits fail in multi-address environments; hard account lockouts are easily abused by outsiders for denial of service.

When applying delays or throttling, never consume unverified codes. Another valid authenticator branch may be offered, yet that branch must still satisfy its own authentication policy.

Pre-authentication responses do not need to disclose "this account has exactly one code left" or distinguish nonexistent accounts from exhausted code sets. Internally, keep exact reason codes for investigation.

### 11.3. Revocation and concluding recovery

Recovery grants must expire or close when the flow finishes, is cancelled, or when a security event demands invalidation. If using signed tokens, valid signatures do not handle early revocation; a state or version check matching revocation requirements is necessary.

Code exhaustion by itself does not require terminating all account sessions. However, if recovery stems from a lost device or suspected takeover, handle related sessions, refresh tokens, and authenticators so anyone holding the old device cannot keep accessing the account.

Depending on the risk model, revoke all other sessions or selectively revoke by device and time. Post-recovery sessions should be created or have their identifiers rotated appropriately, record the actual proof used, and carry only privileges proven by the flow. Never label a session authenticated via backup code as "passkey-authenticated."

If a session previously held only recovery scope, provide an explicit state transition before treating it as a regular application session. Actions like changing recovery channels or granting admin privileges may continue to require separate verification.

## 12. System observability without leaking codes

Useful events include:

| Event | Recommended fields | Purpose |
| --- | --- | --- |
| `BACKUP_CODE_CONSUMED` | Internal account ID, set ID, transaction ID, timestamp, remaining count | Track usage and exhaustion accuracy |
| `BACKUP_CODE_LOW` | Account, set generation, crossed threshold | Prompt once appropriately without spamming |
| `BACKUP_CODE_EXHAUSTED` | Account, set, cause, related transaction | Detect loss of fallback capability |
| `BACKUP_SET_REPLACED` | Old set, new set, authorizing privilege type, timestamp | Audit set replacement |
| `RECOVERY_FALLBACK_STARTED` | Branch type, transaction ID, reason code | Track recovery branches when codes are unusable |
| `RECOVERY_COMPLETED` | Outcome, authenticator changes, session decision | Incident investigation and completion metrics |

Never log plaintext codes, downloaded code file contents, TOTP secrets, recovery grant tokens, or cookies. Code hashes also have no need to appear in business logs. Read access to remaining counts and recovery history must be restricted as account security data.

Aggregate rates worth tracking: accounts with an `ACTIVE` set yet zero remaining codes, users hitting low threshold and successfully replenishing, recoveries stalling after the last code, successful resume retries, and set replacements rejected due to expired grants. Avoid using account IDs as high-cardinality metric labels or leaking data through broad-access dashboards.

User notifications should include timestamp, change type, and how to report unrecognized activity. Post-commit notification delivery needs durable retries and deduplication; email provider errors must never resurrect used codes.

## 13. End-to-end walkthrough: Lan uses her last code

Suppose the app allows an MFA recovery branch based on a verified password plus a backup code, and this specific policy was pre-evaluated for Lan's account tier.

1. Lan loses her TOTP phone, opens recovery transaction `R1`, and completes the required proof.
2. Lan enters the final code of set `S4`. The server consumes the code and creates grant `G1` in the same transaction. Usable codes remaining in `S4` become 0.
3. The response drops. The browser retries the same request within the context bound to `R1`. The server returns `G1`'s continuation state without asking for the used code again.
4. The grant permits only replacing the authenticator and issuing a fallback set. Lan does not yet have permission to change her recovery address through this grant.
5. Lan enrolls a new authenticator and verifies it works. The authenticator on the lost phone is revoked per policy.
6. The server creates set `S5` in `STAGED` state; Lan saves and confirms the exact set. A transaction activates `S5` and revokes `S4`.
7. Recovery completes; the grant closes, sessions are handled per lost-device risk, and notifications go out over established channels.

If in step 3 Lan also loses her recovery context and has no proof left to continue, the system does not re-enable the last code. Lan must follow another designed branch.

If in step 6 the code display page errors before activation, `S5` is not yet accepted for recovery. The next replacement set is created only under still-valid authority; never let old `STAGED` sets become usable secrets later.

This example shows exhaustion spans the entire lifecycle: verification, commit, resuming after network errors, replacing authentication methods, delivering new codes, and concluding temporary privileges.

## 14. Scenarios to include in implementation testing

The table below lists design criteria for implementations, not executed test results from a specific application.

| Scenario | Expected observable outcome |
| --- | --- |
| Valid last code with sufficient proof | One consumption, one recovery result, remaining count equals 0 |
| Multiple wrong entries | Unused codes are not lost; attempt limiter operates |
| Two requests using the last code concurrently | At most one successful consumption; never grants two independent privileges |
| Two different codes for the same challenge | Challenge completes only once; no extra code consumed after closing |
| Set replacement concurrent with old code usage | Outcome follows commit order; replaced set is never accepted again |
| Lost response after commit | Retry in right context resumes prior result without consuming a new code |
| Retry from an unbound client | Does not receive a grant merely by knowing request ID or old code |
| Rollback before commit | No state exists where code is used without its corresponding recovery outcome |
| Code store error or stale cache | Fails verification safely; never falsely reports exhaustion |
| Grant expired or revoked | Issuance endpoint rejects even if UI still shows action button |
| Lost response when delivering new set | Applies `STAGED` or replacement rules properly; never reads original codes from hashes |
| Using code from a revoked set | Rejected even if the code was never consumed |
| Notification delivery fails | Event is retried; consumption and revocation states remain intact |
| System restored from an old backup | Never opens recovery endpoints before reconciling newer consumption, revocation, and security version events |

Database backup restores must be treated as a dedicated risk. Restoring only an old database can make codes used or sets revoked after the backup timestamp appear valid again. A reconciliation workflow against a durable event source or invalidation of affected secrets is required before resuming service; never rely solely on `CONSUMED` flags inside an old backup.

## 15. Decisions that must be documented in design

An implementation spec must answer: what defines a usable code, when low-code warnings appear, which proof authorizes regeneration, how the last code is handled, and how recovery privileges terminate. Rules must cover network failures, concurrent actions, and data recovery incidents.

Exhausting backup codes reduces future self-recovery capability. The remedy is replenishing fallback options under verified authorization, keeping single-use codes genuinely single-use, and controlling sessions end-to-end. When policy-compliant proof no longer exists, the right outcome may be switching verification branches or denying recovery, rather than silently lowering account protection.
