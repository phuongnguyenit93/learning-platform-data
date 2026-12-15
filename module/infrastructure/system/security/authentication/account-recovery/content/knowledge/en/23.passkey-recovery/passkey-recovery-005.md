# Credential Replacement Ceremony — Secure Passkey Replacement Workflow

## 1. Replacing a Credential Is Replacing a Trust Relationship

When a user loses a phone, breaks a security key, or can no longer access a passkey, the system needs to do more than just help them sign back in. The system must decide who is authorized to bind a new public key to the account, which keys must be revoked, and what existing sessions are still allowed to do. A mistake in any of these decisions can let an attacker turn a single recovery into long-term access.

**Credential replacement ceremony** is the full controlled process for replacing an authentication credential: establishing replacement authority, creating the new credential, verifying usability, updating the trust relationship, and terminating recovery authority. Within the **Passkey Recovery** chapter, this lesson focuses on the transition from an evaluated recovery case to an account state using the new passkey.

Framing the problem within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` service: the same user may lose a password, MFA, passkey, or authentication device. Remaining evidence varies, yet binding a new passkey must always pass through an explicit authorization decision. An old login cookie, an email link, or a support call does not automatically become authority to replace all authentication methods.

After this lesson, learners should be able to:

- Distinguish account recovery, adding an extra passkey, and replacing a lost or suspected-exposed credential.
- Design recovery authority that is narrowly scoped, time-limited, and single-use.
- Combine WebAuthn registration with a new-key confirmation step before activation.
- Handle credential revocation, login sessions, concurrent requests, and mid-flow failures.
- Identify the data that must be logged to detect and investigate account takeovers.

The states, APIs, timeouts, and pseudocode below are **an application reference design**, not a replacement protocol defined by WebAuthn. Protocol requirements are cited separately; meeting an authentication assurance level requires evaluating the complete system.

## 2. Classifying the Situation Before Allowing Replacement

### 2.1. Three Operations with Different Outputs

| Situation | Input authority to evaluate | How existing credentials are handled |
|---|---|---|
| User still has a trusted key and wants to add a passkey | Re-authenticate close to the operation time using an appropriate method | Keep existing credentials if there are no signs of exposure |
| Planned device replacement | Re-authenticate and confirm transition plan | Old key may be kept until the new key is confirmed |
| Loss of all required methods or suspected account compromise | Complete recovery policy and risk evaluation | Suspend or revoke suspected-exposed keys; change privileges of existing sessions |

NIST distinguishes adding an additional authenticator from account recovery when a user loses the ability to authenticate at the required level. NIST also requires notification upon recovery; compromised authenticators must be handled promptly. This is the basis for separating planned migration from lost-key incident response. See [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

Do not apply the same “delete old key after new key works” policy to every case. That approach avoids lockouts during normal device switches, but widens the attack window if the old key was stolen.

### 2.2. Minimum Decision Table

| Facts verified by the system | Recommended handling in this design |
|---|---|
| A trusted backup passkey remains | Re-authenticate with the backup key then grant scoped replacement authority |
| An active login session remains, but no suitable authentication method remains | Allow opening a case; require additional evidence before granting authority |
| Only email control is proven while the account has high protection requirements | Route through stronger verification policy or review; do not yet grant key-replacement authority |
| Lost-key report authenticated per incident-reporting policy | Suspend or revoke affected key immediately, independent of new-key creation progress |
| Passkey sync account is also suspected compromised | Require the new-key creation environment to satisfy incident-response policy |
| Evidence is insufficient to link requester to the account | Keep case pending or reject; do not yet issue replacement authority |

Policy must distinguish **evidence of account ownership** from **risk signals**. Familiar IP addresses and device names can assist evaluation, but cannot replace proof of possessing an authentication method or a defined verification workflow.

## 3. Components and Trust Boundaries

### 3.1. Objects That Must Not Be Used Interchangeably

| Object | Role | Must not be mistaken for |
|---|---|---|
| Recovery case | Record holding target account, evidence, decisions, and history | Login authority or authentication secret |
| Recovery grant | Narrowly scoped authority to perform one credential replacement | Full-privilege access token |
| Registration challenge | Challenge for one new-key registration | Proof that the operator is the account owner |
| Pending credential | Public key that passed registration checks, not yet usable for normal sign-in | Active credential |
| Confirmation assertion | Authentication response using the newly registered key | Fresh proof of the requester's legal identity |
| Completion receipt | Result receipt to handle page reloads or lost responses | Token to continue replacing credentials or issue sessions |

A valid passkey registration only solves the protocol part of credential creation. If the server binds that key to the wrong account or grants replacement authority to someone with insufficient evidence, the protocol can still succeed while the account gets taken over.

### 3.2. Design Invariants

1. Target account and tenant are taken from the server-side case; requests cannot switch subjects.
2. Each grant serves only one case and one committed credential replacement.
3. Registration challenges and confirmation challenges have distinct values bound to each phase.
4. A pending credential may only be used at the confirmation endpoint of its corresponding case.
5. Activating the new key, planned revocation, consuming recovery authority, and updating sessions form a single consistent decision.
6. Any related security-modifying operation must cause stale cases to be re-evaluated or invalidated.
7. Confirming the new key must not erase the audit trail showing replacement authority originated from recovery.

## 4. Issuing a Purpose-Specific Recovery Grant

Suppose reviewers determined the requester is eligible to proceed. The server generates a random grant and stores its association with the case, rather than setting a `recovered=true` flag in a normal session.

A grant in this design might have the attributes:

```text
caseId                 = rc_91
accountId              = u_42
tenantId               = tenant_a
purpose                = REPLACE_PASSKEY
scope                  = replacement:register, replacement:confirm
proofRef               = proof_308
proofVerifiedAt        = timestamp when evidence was verified
expectedSecurityVersion = 12
browserSessionBinding  = reference to server-issued recovery session
expiresAt              = timestamp when replacement authority expires
consumedAt             = null
revokedAt              = null
```

`proofRef` only references evidence protected in an appropriate store. Never stuff ID photos, recovery codes, or sensitive data into browser-side tokens.

In an opaque token model, a grant can be generated with 32 cryptographically random bytes, delivered over a protected channel, and stored only as a hash on the server. This is an illustrative choice, not a mandatory length for every system. Compare secrets with an appropriate mechanism and limit attempt counts. Principles for random, time-bounded, single-use tokens are outlined by OWASP in the [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

If the grant is carried in a cookie, use HTTPS, `Secure`, `HttpOnly`, an appropriate `SameSite` policy, and CSRF protection for state-changing operations. Do not treat `HttpOnly` as complete protection against malicious JavaScript performing actions through a compromised browser.

**Single-use** here means the grant can only lead to one committed replacement outcome. It may still allow calling the registration and confirmation steps within the same case. The number of challenges, attempts, and active registrations must be bounded; the grant must not be used to register arbitrarily many credentials.

If the workflow has a review waiting period, only issue the execution grant after the waiting condition completes. A finished timer does not automatically add trustworthiness to weak evidence.

## 5. Ceremony State Model

```mermaid
stateDiagram-v2
    [*] --> REVIEW
    REVIEW --> AUTHORIZED: Evidence and policy satisfied
    REVIEW --> REJECTED: Ineligible
    AUTHORIZED --> REGISTERING: Issue registration challenge
    REGISTERING --> PENDING_CONFIRMATION: Registration verified, store pending key
    PENDING_CONFIRMATION --> COMMITTED: New-key assertion verified and committed
    AUTHORIZED --> CANCELLED: Valid cancellation
    REGISTERING --> CANCELLED: Valid cancellation
    PENDING_CONFIRMATION --> CANCELLED: Valid cancellation
    AUTHORIZED --> EXPIRED: Authority expired
    REGISTERING --> EXPIRED: Authority expired
    PENDING_CONFIRMATION --> EXPIRED: Authority expired
    COMMITTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
```

During `REGISTERING`, the user may close the dialog or hit a timeout. The server can allow retries within the grant's limits. When issuing a new challenge, the previous challenge must be invalidated; an old response must not complete the new attempt.

Do not use the browser returning a `PublicKeyCredential` object as the state transition condition. Only the server may transition to `PENDING_CONFIRMATION` after registration verification succeeds and data is durably written.

Expiration must be checked inline on the request-handling path. Background cleanup jobs only reclaim storage; if that job runs late, expired grants and challenges must still be rejected.

### 5.1. Credentials Have Their Own Lifecycle

```text
PENDING_CONFIRMATION -> ACTIVE -> REVOKED
PENDING_CONFIRMATION -> ABANDONED
ACTIVE               -> SUSPENDED -> REVOKED
```

`SUSPENDED` is not accepted for sign-in. Restoring a credential from this state, if supported by the product, must be a separately authorized security operation.

An abandoned pending credential must never become `ACTIVE` when the case expires. A `REVOKED` credential must also never reactivate due to UI rollback, email delivery failure, or retry requests.

## 6. Flow from Authorization to Completion

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant R as Recovery service
    participant A as Authenticator
    participant D as Data store
    participant N as Notifier

    U->>R: Complete recovery evidence
    R->>D: Store decision, revocation plan, and grant
    R-->>B: Narrowly scoped recovery session
    B->>R: Request registration options
    R->>D: Store registration challenge bound to case
    R-->>B: Creation options
    B->>A: navigator.credentials.create()
    A-->>B: Registration response
    B->>R: Submit registration response
    R->>R: Verify using WebAuthn library
    R->>D: Store pending key, consume registration challenge
    B->>R: Request confirmation options
    R-->>B: Fresh challenge, only for pending key
    B->>A: navigator.credentials.get()
    A-->>B: New-key assertion
    B->>R: Submit confirmation assertion
    R->>R: Verify assertion
    R->>D: Commit new key, revoke per plan, close grant, advance epoch
    D-->>R: Commit succeeded
    R-->>B: Receipt, terminate recovery authority
    D-->>N: Outbox event awaiting delivery
    N-->>U: Notify via pre-existing address
```

If an old key is suspected exposed, suspension and invalidation of dangerous sessions occur in the authenticated incident-reporting workflow, prior to or independent of the flow above. The ceremony must not delay that measure waiting for the user to buy a new device.

### 6.1. Locking the Replacement Plan Before Creating Options

The case must explicitly specify which keys are being replaced. For example, “replace the passkey on the lost phone, keep the backup security key” differs from “all credentials belonging to the suspected-compromised sync domain must be revoked.”

The client can propose a credential from a list it is authorized to view, but the server must verify ownership and determine the revocation set. Never accept an array of credential IDs and delete them directly from the request. In multi-tenant systems, all lookups and unique constraints must consider the exact RP domain and tenant access rights.

Notification addresses and objection channels must also be selected from established account state. Never allow someone requesting recovery to change the alert destination and then use the new address as independent evidence for the same case.

### 6.2. Issuing Registration Options

Before issuing options, the server checks the grant, recovery session, case status, expiration, security version, and attempt limits. It then stores the challenge along with the policy and target account.

The example options below are in **JSON transport format**; values in `<...>` are placeholders:

```json
{
  "rp": {
    "id": "learn.example",
    "name": "Learning Platform"
  },
  "user": {
    "id": "<base64url-existing-user-handle>",
    "name": "<account-display-name>",
    "displayName": "<user-display-name>"
  },
  "challenge": "<base64url-fresh-challenge>",
  "pubKeyCredParams": [
    { "type": "public-key", "alg": -7 },
    { "type": "public-key", "alg": -257 }
  ],
  "authenticatorSelection": {
    "residentKey": "required",
    "userVerification": "required"
  },
  "attestation": "none",
  "excludeCredentials": [
    { "type": "public-key", "id": "<base64url-known-credential-id>" }
  ],
  "timeout": 120000
}
```

The client library must convert binary fields from base64url into the appropriate types before calling `navigator.credentials.create()`, and properly serialize the response. Do not pass the raw JSON transport object into the browser API assuming strings will be interpreted as bytes.

Keep `user.id` stable for the same account; choose discoverable credential and UV requirements per passkey policy. `userVerification: required` differs from `preferred`: the latter may allow creating a key when UV is not performed. See [Yubico — Passkey registration requests](https://developers.yubico.com/Passkeys/Passkey_relying_party_implementation_guidance/Passkey_registration_requests.html).

In the example, the two algorithms are illustrative application choices; advertise only algorithms the server actually supports and permits. `timeout` guides client UX; effective expiration is enforced server-side.

`excludeCredentials` helps prevent duplicate registration of known IDs, yet uniqueness and ownership enforcement remain server-side. This list is neither a revocation mechanism nor proof that the new credential resides on a different physical device.

### 6.3. Server-Side Registration Verification

Use a library implementing the full WebAuthn procedure. The table below is only a map of points to configure and verify, not a substitute verification algorithm:

| Check group | Verification condition |
|---|---|
| Client data | `type=webauthn.create`, matching challenge |
| Caller source | Valid origin; handle `crossOrigin`/`topOrigin` |
| RP | `rpIdHash` matches expected RP |
| User interaction | UP and UV per required ceremony |
| Key data | Valid COSE key, algorithm, credential ID |
| Attestation | Verify per format and trust policy |
| Metadata | Handle extensions and backup flags consistently |

See the full procedure at [W3C WebAuthn — Registering a New Credential](https://www.w3.org/TR/webauthn-3/#sctn-registering-a-new-credential).

After protocol checks, the application must also check replacement authority: the grant has not been revoked, the case matches the account, the challenge is unused, no security change rendered the case stale, and the credential ID is not already bound in the RP. Never overwrite an owner via an upsert when encountering an existing ID.

Store the new key in `PENDING_CONFIRMATION`, bound to `caseId`. Storing the pending key and marking the registration challenge used must occur consistently. The normal sign-in path only queries `ACTIVE` credentials.

### 6.4. Confirming Usability of the New Key

In this design, the system issues another authentication challenge and permits only the newly stored credential:

```json
{
  "challenge": "<base64url-fresh-confirmation-challenge>",
  "rpId": "learn.example",
  "allowCredentials": [
    { "type": "public-key", "id": "<base64url-pending-credential-id>" }
  ],
  "userVerification": "required",
  "timeout": 120000
}
```

The server verifies the assertion using the pending public key; checks `webauthn.get`, challenge, origin, RP, credential, signature, UP/UV, and user handle when present. Counters and backup state are handled per policy. See [W3C WebAuthn — Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

This confirmation step is an application choice to prove the newly registered key works before the final change. It is useful when registration lacks sufficient attestation to prove key origin, but does not replace mandatory enterprise attestation policies.

An attacker who was wrongly granted authority can also create a key and perform a successful assertion. Therefore, this step only proves control of the new key; it does not fix mistakes in account-owner verification and does not elevate recovery trust.

### 6.5. Committing the Change

Once the assertion passes, inside a transaction or equivalent consistency mechanism, the server:

1. Locks or checks the account and case versions; re-reads the grant, challenge, and pending credential.
2. Re-verifies expiration, state, recovery session, and active security decisions.
3. Consumes the confirmation challenge and transitions the new credential to `ACTIVE`.
4. Revokes the exact set of server-approved credentials; suspected-exposed credentials may already have been suspended earlier.
5. Consumes the grant and terminates all recovery authority bound to the case.
6. Increments the security version and session epoch; stores the `COMMITTED` case along with a receipt.
7. Writes audit and outbox events for notifications in the same transaction.

The client receives completion only after the commit succeeds. If connectivity drops after commit, the client reads the receipt from a protected status endpoint; doing so does not create another credential, replay the grant, or return secret session tokens.

## 7. Revoking a Credential Does Not Delete the Key on the Device

On the relying party side, revocation means the server stops accepting the credential. The private key or passkey entry may remain visible in the user's credential manager. The UI should explain that they may want to clean up the old entry, yet security must not depend on whether they deleted it.

A synced credential can appear on multiple devices. If those devices use the same credential ID, revoking that ID at the RP stops all corresponding copies from being accepted. Never promise you can disable only “the copy on the lost phone” when the data model cannot distinguish those copies.

Backup eligibility and backup state flags support policy assessment; they do not verify the sync provider or a device's trustworthiness. Sync account protection affects synced passkey risk. See [OWASP — Synced and Device-Bound Credentials](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#synced-and-device-bound-credentials).

If the sync domain was compromised, creating a new passkey in the same domain may not cut off the attacker's control. The recovery plan must specify how to re-secure that domain or move to an accepted key-creation environment. Never infer a safe environment from a user-entered credential name.

Attestation can help verify authenticator characteristics or provenance according to policy. To use it as a condition, the system needs defined trust anchors, metadata, and error handling. Attestation is not proof that the requester is the account owner. See [Yubico — Securing WebAuthn with Attestation](https://developers.yubico.com/WebAuthn/Concepts/Securing_WebAuthn_with_Attestation.html).

## 8. Reference Data Model and APIs

### 8.1. Data for Consistency

| Entity | Key fields in this design |
|---|---|
| Account | `id`, `tenantId`, `userHandle`, `securityVersion`, `sessionEpoch` |
| RecoveryCase | `id`, `accountId`, `status`, `proofRef`, `policyVersion`, `authorizedUntil`, `expectedSecurityVersion`, `approvedRevokeIds`, `pendingCredentialId` |
| RecoveryGrant | `tokenHash`, `caseId`, `sessionBinding`, `scope`, `expiresAt`, `consumedAt`, `revokedAt` |
| CeremonyChallenge | `id`, `caseId`, `phase`, `challengeBytes`, `expectedPolicy`, `expiresAt`, `usedAt` |
| Credential | `rpId`, `credentialId`, `accountId`, `publicKey`, `algorithm`, `state`, `signCount`, `backupMetadata`, `createdByCaseId`, `revokedAt` |
| CompletionReceipt | `caseId`, `result`, `committedAt`, non-secret change references |
| OutboxEvent | `eventId`, `caseId`, `eventType`, `notificationTargets`, `deliveryState` |

Never store authenticator private keys. Credential IDs are not login secrets either, yet their display and logging must be controlled to avoid creating unnecessary tracking data.

The design has a unique constraint on `(rpId, credentialId)`. Revoked credentials are kept as records or markers sufficient to prevent re-registering an old ID from reviving a trust relationship. This constraint does not replace account and tenant access checks.

`securityVersion` reflects changes to security configuration. Passkey replacement, recovery channel updates, credential suspension, and related incident decisions must update the version under the same convention. If only this ceremony updates it while other paths skip it, version checks will fail to detect conflicts completely.

`sessionEpoch` handles session invalidation. Using two separate values avoids treating every internal case change as a reason to terminate all sessions, while still allowing both to be updated when needed.

### 8.2. API Contract

| Illustrative endpoint | Conditions and output |
|---|---|
| `POST /recovery/cases/{id}/replacement/registration/options` | Valid grant; returns options and attempt ID |
| `POST /recovery/cases/{id}/replacement/registration/finish` | Verifies response; stores one pending credential |
| `POST /recovery/cases/{id}/replacement/confirmation/options` | Case has pending key; returns challenge only for that key |
| `POST /recovery/cases/{id}/replacement/confirmation/finish` | Verifies assertion and commits replacement |
| `POST /recovery/cases/{id}/cancel` | Valid cancellation authority; closes grant and pending key |
| `GET /recovery/cases/{id}/status` | Authorized session reads; returns status or receipt |

`caseId` and attempt IDs are identifiers only, not access authority. Every endpoint checks the authorized principal; never rely on ID unpredictability.

At public entry points, avoid revealing whether an account exists or how many passkeys it owns. Once authority over the case is verified, clear actionable errors such as expired or try another device can be returned. Risk evaluation details and credential data must never be returned to unauthorized callers.

## 9. Java Pseudocode: Re-Verifying Before Commit

The snippet below illustrates the boundary between protocol verification and data mutation. It is Java-syntax pseudocode, not a library API or code you can copy and run directly. Helpers must be implemented with the application's access-control policy, data locking, and error handling.

```java
CompletionReceipt finishConfirmation(
        CaseId caseId,
        ConfirmationResponse response,
        RecoveryRequestContext context) {

    // Load snapshot after authenticating recovery session and case authority.
    ConfirmationSnapshot snapshot = repository.loadAuthorizedSnapshot(
            caseId, context);

    // Snapshot holds pending public key, challenge, RP/origin, UV policy,
    // user handle, and expected IDs/versions; never taken from response.
    VerifiedAssertion verified = webAuthnVerifier.verifyAssertion(
            response,
            snapshot.expectedAssertion());

    // Verification above does not yet consume the challenge or activate the key.
    return transactions.required(() -> {
        // All security-modifying paths use the same lock ordering: account, case.
        Account account = accounts.lock(snapshot.accountId());
        RecoveryCase recoveryCase = cases.lock(caseId);
        RecoveryGrant grant = grants.lock(snapshot.grantId());
        CeremonyChallenge challenge = challenges.lock(snapshot.challengeId());
        Credential pending = credentials.lock(snapshot.pendingCredentialId());
        Instant now = clock.instant();

        requireSameAccountAndTenant(account, recoveryCase, context);
        requireState(recoveryCase, PENDING_CONFIRMATION);
        requireCaseAuthorizationStillValid(recoveryCase, now);
        requireGrantActiveAndBound(grant, recoveryCase, context, now);
        requireScope(grant, "replacement:confirm");
        requireSecurityVersion(
                account, recoveryCase.expectedSecurityVersion());

        requireChallengeUnusedAndUnexpired(challenge, now);
        requirePhase(challenge, CONFIRM_NEW_CREDENTIAL);
        requireSameSnapshot(recoveryCase, challenge, pending, snapshot);
        requirePendingCredentialOfCase(pending, recoveryCase);
        requireVerifiedAssertionMatches(verified, challenge, pending);

        // Counter/backup data is taken strictly from verified result.
        pending.applyVerifiedAuthenticationMetadata(verified);
        challenge.markUsed(now);
        pending.activate(now);

        // Target IDs are server-approved, never read from completion request.
        credentials.revokeApprovedTargets(
                account.id(),
                recoveryCase.approvedRevokeIds(),
                pending.id(),
                now);

        grant.consume(now);
        recoverySessions.terminateReplacementAuthority(caseId, now);
        account.incrementSecurityVersion();
        account.incrementSessionEpoch();

        CompletionReceipt receipt = recoveryCase.commit(pending.id(), now);
        receipts.save(receipt);
        audit.recordReplacementCommitted(account, recoveryCase, now);
        outbox.appendReplacementNotification(account, recoveryCase, now);
        return receipt;
    });
}
```

`requireSameSnapshot` must detect if the challenge, pending key, or policy changed after the snapshot was loaded. Checking state and expiration inside the transaction blocks cases cancelled while the signature was being verified. The `verified` result must be an internal object produced by the verifier; clients must never supply “verified” flags.

The example places critical control data in the same transaction domain. If grants live in Redis, credentials in SQL, and sessions in another service, a transaction annotation on a Java method does not automatically guarantee atomicity across systems. Choose one authoritative decision store or design a stateful workflow with explicit retries and compensating actions.

Do not hold database locks while the user interacts with the authenticator. Load the snapshot, verify the response, then open a short transaction to re-verify and commit. Expensive verification steps must also be rate-limited beforehand.

## 10. Session Control After Replacing a Passkey

Revoking a credential only blocks future authentications using that key. It does not inherently revoke previously issued session cookies, access tokens, or refresh tokens.

OWASP recommends re-authentication after risk events like recovery and rotating session IDs upon privilege changes. See [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#reauthentication-after-risk-events).

The reference design applies these steps:

- When a compromise report is authenticated, invalidate affected sessions per the response decision without waiting for the ceremony to finish.
- Upon key-replacement commit, increment `sessionEpoch`, revoke refresh tokens per policy scope, and terminate recovery authority.
- After commit, direct the user to sign in with the new passkey through the normal flow; issue a new session ID after authentication succeeds.
- Record recovery provenance and active restrictions in the account's security state so subsequent sign-in flows continue enforcing them.

A session is invalidated by epoch only when request handlers actually check the epoch. For self-contained JWTs, signatures remain valid until expiration if resource servers do not check revocation state or versions. Therefore, specify where checks happen, cache TTLs, and maximum acceptable propagation delay; never claim “logged out everywhere” merely because a SQL column incremented.

If a distributed system cannot propagate decisions everywhere immediately, window-limiting measures are needed, such as online checks for sensitive operations, short token lifetimes, or revocation enforced at the resource. An outbox delivers events durably but does not automatically create simultaneous enforcement across all services.

Even after signing in successfully with the new key, a recently recovered account may require temporary restrictions on changing recovery channels, exporting data, or high-value operations. Restriction duration and lifting conditions are set by risk policy; a successful assertion does not automatically clear those conditions.

## 11. Abuse Prevention and Concurrent Requests

### 11.1. Preventing Privilege Escalation and Context Mixing

A grant for `REPLACE_PASSKEY` must not call APIs to change email, disable MFA, create API keys, or grant admin roles. Separate permissions in middleware and the business layer so a new endpoint does not accidentally accept any recovery session.

Bind challenges to `caseId`, phase, recovery session, RP, and policy. If a response from account A is submitted into case B, the server must reject it even if the signature is mathematically valid.

Binding the recovery session helps curb moving grants to another browser, though it does not prevent all relay or social-engineering attacks. When supporting passkey creation on another device, a defined handoff flow with account and purpose confirmation is needed; do not solve this by dropping session checks.

### 11.2. Two Tabs or Two Cases Completing Simultaneously

Suppose two cases were both approved when `securityVersion=12`. The first case commits and increments the version to 13. The second case must be re-evaluated or rejected because it was still based on version 12. Never let the second case's new key silently become the next active key.

If the same response arrives twice, challenge consumption must use appropriate conditions or locks. Only one transaction transitions state. The other request can receive instructions to read the stored result; do not re-execute revocation or issue new tokens.

To support idempotency keys, bind the key to the case, caller, operation, and request payload. The same key with a different payload must be rejected. Never use a shared HTTP cache to return responses containing recovery data to another principal.

### 11.3. Resource Limits and Preventing Account Lockout

Rate-limit by case, account, request source, and system-wide, avoiding single-dimension IP limits. Set budgets for issuing challenges, verifying responses, reviews, and sending notifications. Unauthorized requests must never invalidate keys currently used by a victim.

Illustrative configuration for discussion: a 10-minute grant lifetime, a 2-minute challenge lifetime, and a maximum of 5 failed verification responses per case before requiring re-evaluation. These numbers must be calibrated to threat model, device latency, and support capacity; they are not WebAuthn or NIST benchmarks.

Do not reset failure counters simply because the client requested a new challenge. Do not allow unlimited case creation to exhaust account-wide budgets. At the same time, blocks triggered by suspected abuse need a controlled path for legitimate users to proceed.

## 12. Mid-Flow Errors and Appropriate Responses

| Incident | State and recommended recovery |
|---|---|
| Key-creation dialog closed | No active credential yet; allow retry within remaining authority and budget |
| Authenticator created key, but response failed to reach server | Server does not yet trust that key; next attempt may need guidance on local entry |
| Registration succeeded, but confirmation did not complete | Key remains pending; continue controlled confirmation or abandon case |
| Expired before commit | Reject commit; pending key marked abandoned; re-authorization required per policy |
| Case cancelled during signature verification | Re-check inside transaction blocks activation |
| Account had another security change | Version mismatch; re-evaluate before retrying |
| Transaction saving changes failed | Do not report completion; roll back transaction changes |
| Commit succeeded, but response lost | Read receipt from server; do not recreate credential |
| Notification delivery failed | Retry via outbox; do not restore revoked credentials |
| Old credential suspended, user abandoned recovery | Continue appropriate recovery process; do not automatically re-enable suspected-exposed key |

Failures in integrity, target account, or access authority must not be turned into an email/SMS fallback for convenience. If a product allows fallback methods, that must be a separately evaluated policy branch.

## 13. End-to-End Example: Lost Phone, Backup Key Remains

Lan has account `u_42` with passkey `p_phone` and security key `p_backup`. The phone is lost; Lan still keeps the backup key at home.

1. Lan re-authenticates using `p_backup` on a suitable device and reports the phone lost. The server verifies the report, suspends `p_phone`, and invalidates sessions assessed as risky. If copies of a synced credential cannot be distinguished, the UI explains the scope of suspending that ID.
2. The server creates a replacement case aimed solely at replacing `p_phone`; `p_backup` is excluded from the revocation set. The case records the security version after processing the loss report.
3. After checking policy, the server issues a grant to Lan's recovery session. The grant does not allow changing email or disabling backup methods.
4. Lan creates `p_new`. The server verifies registration and stores the key as pending. A normal login request using `p_new` at this time is rejected.
5. Lan performs the confirmation assertion with `p_new`. The server re-checks the case, commits activating `p_new`, revokes `p_phone`, keeps `p_backup`, consumes the grant, and increments the session epoch.
6. The server sends alerts to pre-existing addresses, asks Lan to sign in with the new key, and displays active security restrictions.

If Lan no longer had `p_backup`, the system must transition to an account recovery policy rather than assuming an old cookie suffices to replace keys. The example also does not imply that a single email satisfies every assurance level.

## 14. Auditing, Notifications, and Dispute Capability

An event sequence may include:

```text
RECOVERY_CASE_APPROVED
REPLACEMENT_GRANT_ISSUED
PASSKEY_REGISTRATION_CHALLENGE_ISSUED
PASSKEY_CANDIDATE_STORED
PASSKEY_CONFIRMATION_VERIFIED
CREDENTIAL_REPLACEMENT_COMMITTED
RECOVERY_AUTHORITY_TERMINATED
REPLACEMENT_NOTIFICATION_QUEUED
REPLACEMENT_NOTIFICATION_DELIVERED
```

Events should carry a correlation ID, timestamp, acting principal, case, internal account, policy version, outcome, and reason code. Network or device detail level must serve investigative purposes with appropriate retention. Never log raw grants, recovery codes, cookies, or full payloads containing personal data.

Notifications should help users understand what happened: timestamp, replaced credential, scope of handled sessions, and how to report “I did not do this.” The dispute path must lead to investigation or appropriate emergency measures; never automatically restore a suspected-exposed old key merely upon receiving a click.

An outbox written in the same transaction prevents committing a key replacement while dropping the notification event if the process crashes. The sender must deduplicate by `eventId`, rate-limit, and retry cleanly. Email provider acceptance does not prove the account owner read the alert; support UI should not interpret it that way.

Useful operational metrics include abandonment rate at the confirmation step, expired cases, version-conflict rejections, post-replacement disputes, and session invalidation latency. These figures help identify steps causing user friction and remaining risk windows.

## 15. Design Self-Check

| Question | Required reasoning |
|---|---|
| Why is `create()` succeeding not enough? | Server verification, key-binding authority, consistency, and design-required confirmation remain |
| Why does a new-key assertion not prove the rightful account owner? | Someone controlling a wrongly issued grant can still create and use their own key |
| Should we wait until the new key works before handling a suspected-exposed key? | Apply suspension/revocation via authenticated incident workflows |
| Does deleting a credential immediately sign out an attacker? | Session and token invalidation mechanisms enforced at resource access are needed |
| Where is cancelling a case while the verifier runs protected? | Re-checking state, expiration, and version inside the commit transaction |
| How are two concurrently approved cases handled? | Security version and locks/CAS prevent both from committing on the same stale state |
| Should a notification failure re-enable the old key? | Retry notification; preserve the committed revocation decision |

A completed ceremony must leave an explainable state: which case activated the new key and under what authority; which old keys were revoked; which recovery authorities terminated; which sessions remain valid; and who was notified. Being able to answer those questions is the foundation for operating safe passkey replacement when an account faces an incident.
