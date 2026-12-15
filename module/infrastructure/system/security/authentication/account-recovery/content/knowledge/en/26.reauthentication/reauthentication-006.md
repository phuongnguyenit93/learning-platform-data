# Reauthentication after account recovery

## 1. Objectives and scope

In the **Reauthentication** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson addresses the question: after a person recovers a password, MFA, passkey, or authentication device, what must the system do before letting them resume using the account and perform sensitive operations?

By the end of this lesson, you will be able to:

- Distinguish recovery evidence from a fresh authentication event valid for a session.
- Select reauthentication methods suited to remaining factors, newly replaced factors, and signs of account takeover.
- Design restricted recovery sessions, enforce permissions in the backend, and revoke old access paths.
- Bind authentication results to the account, session, recovery case, and intended use.
- Identify circular privilege escalation, evidence replay, and premature permission restoration bugs.

Running example: **Lan lost the phone containing her TOTP app**. Lan still remembers her password and still has previously saved backup codes. After verification per policy, Lan is allowed to re-enroll TOTP. The fact that the system saved a new TOTP secret does not mean Lan completed a login with her password and new second factor. Meanwhile, a refresh token on the lost phone may still be valid if the backend has not revoked it.

In this lesson, states, field names, lifetimes, and APIs are illustrative design models. They must be tuned to actual risks and architecture; not every detail is a requirement of a standard.

## 2. How recovery, reauthentication, and authorization differ

**Account recovery** is the workflow for re-establishing account control when the user can no longer use the required authentication methods. **Reauthentication** is a fresh authentication event that lets the system verify the active operator meets current requirements. **Authorization** decides what they are permitted to do after that event.

NIST distinguishes account recovery from routine authentication. When authentication is still possible using another method, replacing a forgotten password may fall under binding a new authenticator. Naming should reflect remaining account capabilities. See [NIST SP 800-63B-4, Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

| Step | Question to answer | Sound outcome |
| --- | --- | --- |
| Recovery verification | Which evidence permits the requester to repair authentication methods? | Permission to execute approved repair steps |
| Factor re-enrollment | Has the new method been bound to the right account and tested usable? | Credential with clear status, provenance, and version |
| Reauthentication | What did the current person just prove, and by which method? | Fresh authentication event with timestamp and context |
| Access restoration | Which features does the fresh evidence cover, and which restrictions remain? | New session and appropriate permission set |
| Action step-up | Does a specific operation need stronger or fresher evidence? | Scoped, short-lived permission for that operation |

OWASP treats recovery and credential changes as events warranting reauthentication consideration, especially before sensitive features. See [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events).

A key design principle is: **reauthenticating with a newly created credential proves authority to use that credential; the quality of the evidence that authorized creating the credential must still be evaluated separately**.

If an attacker controls email and sets a new password, requiring them to re-enter that new password does not make the email independent evidence. A check can be technically correct yet fail to supply what the security policy is missing.

## 3. Why the post-recovery phase is easily exploited

### 3.1. Circular trust elevation

A weak flow might look like this:

1. The requester proves control of a compromised email channel.
2. The system allows setting a password and enrolling a new passkey.
3. The requester uses the new passkey to reauthenticate.
4. Seeing a phishing-resistant method, the system immediately allows changing email and exporting all data.

Passkeys can protect subsequent logins well, yet cannot fix a flawed initial recovery decision. The system must persist both **credential binding provenance** and active post-recovery restrictions.

### 3.2. Attacker sessions outlive passwords

Changing a password does not automatically clear sessions, access tokens, refresh tokens, remembered devices, or permissions granted to other applications. If those access paths remain active, an attacker can re-add factors or alter recovery details after the owner returns.

### 3.3. Conflating recovery sessions with application sessions

A backend checking only `userId != null` might let a recovery session call APIs to change email, create API keys, or export data. Hiding buttons in the UI does not block direct calls.

### 3.4. Replay and state races

Two tabs might submit the same token together. A device might use evidence created before a credential was revoked. A queued job might finish an operation after a new recovery changed account state. All require version and validity-time checks in the backend.

### 3.5. Re-demanding the lost factor

If a user lost all authentication methods, forcing them to enter the old TOTP creates a dead end. Conversely, an unconditional "skip MFA" button turns a dead end into an account takeover route. Designs need a dedicated recovery branch with suitable evidence, or must keep the account restricted when evidence is insufficient.

## 4. Building policy around remaining capabilities

Before deciding how to reauthenticate, the system should determine:

- Which pre-incident methods does the user still have that are not marked compromised?
- Is this a lost device, a forgotten secret, or suspected account takeover?
- Which channel supplied recovery evidence; does that channel depend on an affected device or provider?
- Does the account hold administrative roles, sensitive data, or ability to mint long-lived access?
- Is the user trying to return to basic screens or immediately make a security change?

The matrix below is a product policy example, not a NIST assurance-level conversion table:

| Scenario | Still-usable evidence | Reauthentication after repair steps | Restrictions to consider |
| --- | --- | --- | --- |
| Forgot password, bound security key remains | Trusted security key and appropriate context | Fresh authentication per policy-accepted combination | Changing email or minting long-lived keys may need separate checks |
| Lost TOTP, password and backup codes remain | Approved recovery evidence combination | Fresh login with password and new TOTP after enrollment completes | Revoke old TOTP, handle backup codes per policy |
| Lost one passkey, independent backup passkey remains | Pre-existing other credential not suspected compromised | Fresh assertion with remaining trusted credential | Revoke lost credential; review sessions on that device |
| Lost all methods | No ordinary factors remain usable | Fresh authentication only after eligible recovery workflow permits credential rebinding | Maintain permission limits or escalate to review if evidence insufficient |
| Suspected account takeover | Both credentials and recovery details need re-evaluation | Use methods verified safe or new methods from approved recovery | Revoke old access paths, audit unauthorized changes, increase monitoring |

Do not count verification screens to infer independent factors. Two codes sent to the same mailbox or two methods depending on the same compromised cloud account may share a single point of failure.

If a system claims compliance with a NIST AAL, verify recovery requirements directly for that level. AAL describes authentication assurance; IAL describes identity assurance. Never infer AAL from UI step counts. See [NIST, Recovery Requirements by IAL/AAL](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery-requirements-by-ialaal).

## 5. Separating recovery state machine from account lifecycle

A recovery request can use the following state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> EVIDENCE_ACCEPTED: Sufficient evidence per policy
    EVIDENCE_ACCEPTED --> REBINDING: Grant limited repair rights
    REBINDING --> REAUTH_REQUIRED: Replacement credential ready
    REAUTH_REQUIRED --> RESTORED_WITH_LIMITS: Valid fresh authentication
    RESTORED_WITH_LIMITS --> CLOSED: Conditions met to end restrictions
    REQUESTED --> EXPIRED: Timed out
    EVIDENCE_ACCEPTED --> CANCELLED: Cancelled or fraud detected
    REBINDING --> CANCELLED: Cancelled or fraud detected
    REAUTH_REQUIRED --> CANCELLED: Cancelled or fraud detected
    RESTORED_WITH_LIMITS --> UNDER_REVIEW: Unusual signals detected
```

This is the state of **a single recovery case**. Permission restriction flags, credential status, and session status can be stored separately. Do not collapse everything into one account-wide enum.

Receiving an email or username at `REQUESTED` does not authorize the system to lock the account, delete MFA, or revoke all sessions. Doing so lets outsiders weaponize forgot-password forms for denial of service. Impactful changes must wait for accepted evidence or protected incident-response controls.

`EVIDENCE_ACCEPTED` permits only the defined repair scope. `REAUTH_REQUIRED` means no eligible new application session exists yet. `RESTORED_WITH_LIMITS` permits certain features post-authentication while high-risk changes may remain blocked.

Timeout expiration alone does not prove the requester owns the account. Transitioning to `CLOSED` requires meeting all remaining conditions, including no open disputes and completed mandatory verification steps.

## 6. Complete flow from recovery to a new session

### Step 1: Create case and verify evidence

The backend creates `recoveryCaseId`, records the applicable policy, and verifies evidence on the appropriate branch. Submitted secrets must have retry limits, account scoping, and matching expiration. Never accept a support case number as a credential.

### Step 2: Grant minimal repair authority

When eligible, issue a short-lived bootstrap session allowing only tasks such as finishing a password change or enrolling a replacement factor. This session has a distinct purpose and must be rejected by ordinary application APIs.

If the bootstrap session expires mid-way, the system needs a secure resumption workflow backed by persisted state. Never restore authority solely from `recoveryCaseId` without valid continuation evidence or secrets.

### Step 3: Invalidate unsafe credentials

Mark lost or compromised factors before letting them participate in subsequent authentication decisions. Do not automatically delete all backup factors if they remain trustworthy and retaining them aligns with policy. Distinguish losing one device from losing all synced copies of a credential.

### Step 4: Complete binding replacement factors

New credentials need suitable operational proof. For example, TOTP enrollment includes confirming a valid code; generating a secret and immediately saving "verified" status is insufficient. Enrollment confirmation must be recorded with its exact purpose, not silently turned into evidence for arbitrary other actions.

### Step 5: Commit changes and cut off old access paths

When committing authorized security changes, increment the account's security version and enforce old session/token invalidation policy. For suspected-takeover recovery, revoking all old application sessions is usually preferable to letting the requester choose which to keep.

If the bootstrap session is needed to continue, reissue or advance it to the new version via a controlled server-side state transition. Never let an old bootstrap session self-upgrade its version merely because the client submitted a new value.

### Step 6: Perform a fresh authentication

The user passes through ordinary authentication verifiers using policy-permitted methods. The authentication event must be created after the relevant repair step, match the new credential version, and satisfy the required combination. For an account using password and TOTP, entering the new password while skipping TOTP does not satisfy that requirement.

An easily controlled implementation ends the repair session and requires logging in again. OWASP recommends signing in through the normal mechanism after resetting a password rather than auto-logging in from the reset step. See [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

### Step 7: Issue a new session per actual permission set

The backend issues a new application session backed by the fresh authentication event and carrying post-recovery restrictions. Rotate the session ID when moving from restricted permissions to application permissions; never merely flip an `authenticated` flag on the same session.

### Step 8: Notify and review

Notify via channels assessed as still safe, including timestamp, change type, and how to report unauthorized activity. Never assume the old address is safe: it may have been changed because it was compromised. Also never send only to the address just added by the requester during recovery.

Verified users should be able to review registered authenticators, sessions, and authorized applications. Viewing or modifying these items must still obey active restrictions.

## 7. What makes a post-recovery reauthentication result eligible?

A `reauthenticated = true` value cannot express the full decision. Results need at least four groups of properties.

### 7.1. Evidence freshness

Distinguish timestamps:

- `createdAt`: when the session or record was created.
- `authenticatedAt`: when the verifier completed active authentication.
- `lastActivityAt`: when the latest request appeared.
- `recoveryCommittedAt`: when the associated recovery change took effect.

A refresh token exchanged at 10:05 does not prove the user reauthenticated at 10:05. A background request also creates no fresh authentication event.

In this model, the proof to leave `REAUTH_REQUIRED` must have `authenticatedAt` not before `recoveryCommittedAt` and within the policy-allowed window. Event versions remain the primary constraint; timestamp comparisons do not replace version checks when multiple changes occur close together.

### 7.2. Actual method and assurance

Record the verifier-checked method, factor status, user verification requirement if any, and policy outcome. Never trust `amr`, `mfaCompleted`, or `assuranceLevel` self-sent by client apps.

If policy requires MFA, prove the exact accepted factor structure. Never assume every passkey satisfies every assurance level, or that every OTP entry is independent of a newly recovered password.

### 7.3. Scope binding

A proof must bind to:

- The right subject and tenant in multi-tenant systems.
- The right bootstrap session or session requesting step-up.
- The right `recoveryCaseId` and case version.
- The account's `securityEpoch` and relevant credential versions.
- The exact purpose, such as `RESUME_AFTER_RECOVERY`.
- Lifetime and consumption status.

Proof meant for completing recovery must not be reused to change email, remove the last factor, or create API keys. When an operation needs separate evidence, create a dedicated step-up request bound to the protected operation payload.

### 7.4. Provenance and active restrictions

Record whether the credential was bound before or during recovery, under which case, and by which approval mechanism. A session using a new credential may be valid for basic access yet remain subject to waiting periods for changing recovery channels or minting long-lived access.

Device, location, or behavioral risk is a supplementary signal. A familiar IP does not replace credentials; a changed IP does not by itself prove an attack, especially on mobile networks or VPNs.

## 8. Handling by authenticator type

### 8.1. Password

New passwords must go through standard verifiers and storage policies. Confirming a password twice in a form helps prevent typos, not create an independent second factor.

If the account still has active MFA, password recovery must not implicitly disable MFA. If the old password was marked compromised, never reuse it as trusted completion evidence.

### 8.2. TOTP and OTP factors

Distinguish enrollment confirmation codes from fresh-login authentication codes. In the illustrative model, the server tracks accepted time steps so one TOTP code cannot serve both purposes. If the next code is needed, the UI must explain clearly so users do not repeatedly retry the used code.

Confirming a new secret does not prove the user still controls the old device. Lost or compromised old secrets must be invalidated per recovery decisions. Used backup codes must be consumed; issuing a new set needs an invalidation policy for the old set and secure retention.

### 8.3. Passkeys and security keys

After registering a new credential, a fresh assertion may be required to complete recovery. Verifiers must check challenge, origin, RP ID, signature, account credential ownership, and required user verification flags. Never let registration results substitute for all subsequent authentication decisions. See [W3C WebAuthn, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

A synced passkey may continue existing on other devices. Revoking a credential at the relying party stops it from being accepted by this service; it does not delete all copies from the sync provider. Incident reviews must determine what scope needs revocation.

### 8.4. When no factors remain

The system must use a defined recovery workflow to decide whether to permit binding new credentials. If a suitable prior identity verification record exists, the organization may have a re-matching branch; for accounts with no prior baseline, never treat a newly submitted ID photo as certain linkage to the old account.

Knowledge questions about birthdays, public details, or a support agent's impression that someone "sounds right" must not become control-bypass routes. Support staff need limited authority, reasoned decisions, and approval trails. When evidence is insufficient, keeping restrictions or escalating to review is a valid outcome.

## 9. Post-recovery session permissions

An authorization example:

| Feature | Bootstrap session | New restricted session | Policy-compliant session |
| --- | --- | --- | --- |
| Complete authorized factor binding step | Only within current case | Per separate credential management workflow | Per policy |
| View guidance and minimal recovery status | Yes | Yes | Yes |
| Access basic learning features | No | May allow | Yes |
| Change recovery email or phone | No | May temporarily block | Requires action-specific step-up |
| Create API keys, add apps, or grant long-lived access | No | May temporarily block | Requires dedicated policy and fresh evidence |
| Export sensitive data or perform high-value actions | No | Block or require review | Per risk and business permissions |
| Delete security traces, wipe audit logs | No | No | Never authorized solely by reauthentication |

Enforcement must reside in the backend, covering REST, GraphQL, mobile, WebSocket, and relevant background jobs. An alternate endpoint name or legacy API version must never serve as a bypass.

In particular, `RECOVERY_BOOTSTRAP` is a session type with its own scope. Do not turn it into a generic application role and hope every service remembers to block that role. Authorization gates should default-deny resources outside bootstrap scope.

## 10. Sessions and tokens: revocation must have real effect

### 10.1. Session IDs and cookies

OWASP requires changing the session ID upon any privilege-level change and invalidating the old ID. This underpins never converting a recovery session directly into a full-privilege session. See [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change).

In the illustrative design, bootstrap cookies and application cookies have distinct purposes; backends verify the exact session type. Cookies carry `Secure`, `HttpOnly`, and suitable `SameSite` policies, while state-changing operations still require corresponding CSRF protection. Clearing browser cookies does not replace server-side session invalidation.

### 10.2. Security epoch

Suppose an account has `securityEpoch = 12`. Sessions and tokens issued before recovery carry version 12. When changes commit, the backend increments it to 13. Access paths must verify epoch or equivalent revocation status before accepting authority.

```text
Version on credential/session/token: 12
Account version after recovery:      13
Result: deny authority based on old version
```

Epochs work only when issuers and consumers actually participate in the mechanism. If a service only verifies a JWT signature without knowing the account moved to epoch 13, a version-12 token may still work until expiration.

Implementations may use centralized session stores, introspection, revocation lists, or cached version checks. When using caches and async events, define maximum staleness bounds. For high-risk operations, perform immediate validity checks rather than relying solely on access token TTL.

### 10.3. Refresh tokens and long-lived access

Session revocation must include refresh-token families so old clients cannot mint new access tokens. Also review remember-device tokens, app passwords, personal access tokens, API keys, and authorized applications within incident scope. Never assume every token type is automatically affected when epoch increments.

If the account was compromised, an attacker may have created another long-lived access path. Reviews must cover those paths, not just sessions visible on a "logged-in devices" page.

### 10.4. Open connections and in-flight jobs

Open WebSockets, requests already past the gateway, and queued jobs do not vanish when a password changes. For sensitive tasks, workers must recheck permissions and versions at execution or commit time. If effects already occurred before revocation, handle the incident or compensate appropriately; revoking tokens does not undo completed effects.

## 11. Reauthentication when using SSO or OpenID Connect

When applications rely on an identity provider, login redirects may return immediately via an existing SSO session. Thus, receiving a new ID token alone does not prove fresh active authentication occurred.

OIDC defines `max_age` to request authentication freshness and returns `auth_time` when that parameter is used. `prompt=login` requests interactive reauthentication; `iat` is token issuance time and does not replace `auth_time`. See [OpenID Connect Core, Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

For example, a relying party can request `max_age=0` and an authentication context agreed with the IdP. On receiving the result, it must still validate the token per protocol, verify the exact subject of the recovery case, confirm `auth_time` is fresh enough, and verify the returned context meets policy. Sending `acr_values` is not proof the IdP satisfied the requirement.

Exact meanings of `acr` and `amr` must be agreed upon with the IdP. If the IdP provides insufficient evidence for the operation, the application must retain restrictions or use pre-designed supplementary methods; never self-assign a higher assurance level.

Local session revocation does not automatically sign out of the IdP or all other applications. Post-recovery, the relying party must prevent stale SSO sessions from restoring local access incompatible with the new policy.

## 12. Data model for decisions

It is not mandatory to create these exact tables, but storage must capture equivalent relationships:

| Object | Illustrative fields | Meaning |
| --- | --- | --- |
| Account security state | `accountId`, `tenantId`, `securityEpoch`, `recoveryRestrictions` | Current version and active restrictions |
| Recovery case | `caseId`, `accountId`, `caseVersion`, `state`, `policyVersion`, `committedAt` | Auditable recovery case and decision |
| Credential | `credentialId`, `bindingVersion`, `status`, `boundAt`, `boundViaCaseId` | Which methods are valid and by what workflow they were bound |
| Bootstrap session | `sessionId`, `accountId`, `caseId`, `securityEpoch`, `expiresAt`, `scope` | Scoped repair permissions |
| Authentication event/proof | `proofId`, `subject`, `sessionId`, `caseVersion`, `securityEpoch`, `authenticatedAt`, `purpose`, `method`, `consumedAt` | Server-created proof after verifier success |
| Application session | `sessionId`, `accountId`, `securityEpoch`, `authenticationEventId`, `restrictions` | Post-authentication application usage rights |

If an authentication event links multiple credentials, store a list of their references and versions. Never force MFA into a single `credentialId` and lose record of the verified combination.

`proofId` is only a lookup identifier, not itself a bearer token. Endpoints must still verify the session owning the proof and all associated bindings. If using bearer-style tokens, add theft and replay protections suited to that token type.

## 13. Java example: finishing recovery with server-created proof

The snippet below is **Java-syntax pseudocode** illustrating transaction boundaries. Repositories and policies are hypothetical domain components, not an existing library. Checking passwords, OTPs, or assertions happens in prior verifiers; only trusted verifiers record successful proofs.

```java
@Transactional
public NewSession finishRecovery(
        TrustedBootstrapHandle handle, UUID proofId) {

    // handle is created by middleware after verifying the session cookie.
    AccountSecurity account = accounts.lock(handle.accountId());
    BootstrapSession bootstrap = bootstraps.lock(handle.sessionId());
    RecoveryCase recovery = recoveries.lock(bootstrap.caseId());
    AuthenticationProof proof = proofs.lock(proofId);
    Instant now = clock.instant();

    require(bootstrap.isActiveAt(now));
    require(bootstrap.accountId().equals(account.id()));
    require(recovery.accountId().equals(account.id()));
    require(recovery.state() == REAUTH_REQUIRED);
    require(bootstrap.securityEpoch() == account.securityEpoch());

    require(proof.subject().equals(account.subject()));
    require(proof.sessionId().equals(bootstrap.id()));
    require(proof.caseId().equals(recovery.id()));
    require(proof.caseVersion() == recovery.version());
    require(proof.securityEpoch() == account.securityEpoch());
    require(proof.purpose() == RESUME_AFTER_RECOVERY);
    require(proof.consumedAt() == null);
    require(proof.isValidAt(now));
    require(!proof.authenticatedAt().isBefore(recovery.committedAt()));

    // Verify combination, freshness, provenance, and credential status
    // at the same snapshot/transaction; reject if bindingVersion changed.
    CredentialSnapshot current = credentials.lockFor(proof);
    RecoveryDecision decision = policy.evaluateResume(
        account, recovery, current, proof, now);
    require(decision.permitsResume());

    // Compare-and-set: only one transaction may consume the proof.
    require(proofs.consumeIfUnused(proof.id(), now) == 1);
    bootstraps.revokeForCase(recovery.id());
    recoveries.markRestoredWithLimits(recovery.id(), decision, now);

    NewSession next = sessions.createFresh(
        account.id(), account.securityEpoch(), proof.eventId(),
        decision.remainingRestrictions(), now);
    outbox.appendRecoveryResumed(account.id(), recovery.id(), now);
    return next;
}
```

Key points to understand:

- `TrustedBootstrapHandle` is not a DTO bound directly from client JSON. Middleware must establish it from a verified session.
- Not-found lookups must terminate in controlled denials. Public error details must not leak account or proof existence.
- Other security-mutation paths must obey the same locking/versioning conventions. A lock is ineffective if another service updates while bypassing it.
- `evaluateResume` must read current policy, check proof freshness, and verify credentials remain valid. Do not rely solely on a previously recorded `success` flag.
- New sessions receive fresh random identifiers; cookie-setting responses are sent only after the transaction commits successfully. External session stores need separate coordination; never assume `@Transactional` spans all systems.
- Outbox ensures post-commit notifications/events are delivered via retries. Systems should not grant permission first and hope a token-revocation job succeeds later.

If a completion request is resent due to network loss, the server should return the completed outcome or guide re-login per idempotency design. Never issue unlimited new sessions from an already-consumed proof.

## 14. Lifetimes, abuse prevention, and user experience

### 14.1. Each lifetime protects something specific

| Example parameter | Illustrative value | What does it protect? |
| --- | --- | --- |
| Bootstrap session | 10 minutes | Limits open repair privileges |
| Proof to complete recovery | 2 minutes, single-use | Shrinks replay window of verification outcomes |
| Freshness for changing recovery channel | 5 minutes | Requires evidence close to operation time |
| High-risk change restriction period | 24 hours in a risk branch | Creates a window for detection and response |

These numbers serve only as examples, not safe defaults for every system. Choose lifetimes based on harm, accessibility, real latency, assurance level, and applicable requirements. Wait periods must have clear server-side start conditions; retry requests must not arbitrarily shorten or restart them.

### 14.2. Attempt limits must track the workflow

Apply rate limits across appropriate dimensions: account, recovery case, challenge, session, and request source. A shared IP address should not be the sole criterion; changing IPs also must not create unlimited retry budgets.

Record failure counts via independent persistence so rolling back an authentication transaction does not erase counters. If every bad submission throws an exception and rolls back the counter too, rate limits may become ineffective.

Do not send continuous emails, SMS, or pushes on every retry. Use spacing intervals and notification quotas to reduce harassment. Never turn an "I didn't do this" link in an email into permission to change passwords or transfer the account to whoever holds the link.

### 14.3. Secrets must not enter observability systems

Recovery tokens and challenges need secure generation, storage, and consumption. High-entropy random tokens can be stored as digests or HMACs for comparison; short codes require protection against guessing and store leaks. Never rely solely on fast unkeyed hashes to protect small-space OTPs.

In this design, recovery pages use HTTPS, restrict third-party resources, keep tokens out of analytics, mask secret-bearing query strings in logs, and prevent referrer leaks. Never write passwords, TOTP secrets, recovery codes, cookies, or full tokens into audit logs.

### 14.4. Explaining clearly to the user

A post-TOTP-enrollment message might say:

> You have set up a new authentication method. Please sign in again with your password and verification code to continue. Some security changes will be temporarily restricted while protecting your account.

If the new method has not synced or the challenge expired, explain how to create a new challenge without losing accepted progress. Never display messages claiming "your account is completely safe" just because the user completed one screen.

## 15. Practical progression with Lan's account

Suppose product policy requires password and TOTP for this account, while blocking recovery-channel changes during a review period after a device-loss incident.

| Time | Event | Server-side outcome |
| --- | --- | --- |
| 09:00 | Lan reports lost phone | Case created; account not auto-locked from public request |
| 09:04 | Password and backup code combination accepted | Bootstrap session issued for replacing TOTP |
| 09:06 | Lan confirms new TOTP | New credential bound, old TOTP invalidated, change committed |
| 09:06 | Revocation policy enforced | Epoch incremented; old sessions and refresh tokens blocked per chosen scope |
| 09:07 | Lan signs in again | Verifier checks password and unused new TOTP code |
| 09:07 | Proof consumed successfully | New session issued, recovery-channel change restriction retained |
| 09:08 | Lan tries to change email immediately | Backend denies per active restriction and explains next steps |
| Once eligible | No disputes, review steps completed | Restriction lifted per policy; sensitive actions still require step-up when applicable |

If an attacker holds a refresh token from the old phone, that token must not be allowed to mint new sessions after the revocation timestamp. If the system detects email was also compromised, re-evaluate evidence and notification channels instead of continuing the TOTP-only loss branch.

## 16. Common design mistakes

| Error-prone approach | Problem | Proper handling |
| --- | --- | --- |
| Auto-issuing a full session on recovery success | Conflates credential repair rights with account usage rights | Separate bootstrap and require an eligible authentication event |
| Re-entering newly set password suffices for MFA account | Fails account's authentication combination | Check remaining factors or approved alternate recovery branch |
| New passkey always clears all restrictions | Ignores passkey binding provenance | Preserve provenance and enforce restrictions independent of strong methods |
| Deleting only the current cookie | Sessions on other devices and refresh tokens remain alive | Revoke server-side and check all authorization paths |
| Incrementing epoch without services checking it | Revocation has no effect at point of use | Coordinate verifiers, caches, gateways, and business services |
| Using `lastActivityAt` as authentication freshness | Background activity makes old evidence look fresh | Rely on verifier-produced authentication events |
| Treating backup codes as reusable tokens | Codes replayed across multiple recoveries | Consume atomically and manage code sets by version |
| Trusting `mfaCompleted` in requests | Client self-declares passing challenges | Trust only proofs created by verified backends or IdPs |
| Blocking actions only in the web UI | Mobile/legacy APIs can bypass | Enforce policy in backend across all channels |
| Demanding lost TOTP on every branch | Legitimate users cannot recover | Pick appropriate recovery branch or review when evidence is missing |

## 17. Behavioral acceptance criteria

The criteria below describe expected implementation behavior, not claims that a specific system has been tested:

1. Bootstrap sessions calling data-export APIs must be denied, even with a valid `accountId`.
2. Two requests completing concurrently with one proof may yield at most one successful state transition.
3. Proofs from another case, tenant, session, or purpose must be denied.
4. Proofs created before the relevant recovery commit must not be used to restore access.
5. Credentials revoked or changing binding version mid-authentication must not be accepted at completion.
6. Old refresh tokens cannot mint new access tokens after revocation takes effect; old access tokens are handled per published mechanisms.
7. Successful authentication does not automatically lift wait periods or open disputes.
8. SSO callbacks with new tokens whose `auth_time` is insufficiently fresh must not pass reauthentication requirements.
9. Repeated failed tries continue to be recorded even if authentication transactions roll back; changing IPs does not clear per-account limits.
10. Resending a request after a timeout neither grants extra permissions nor replays an already-applied security change.
11. Cancelling an in-progress recovery does not automatically restore credentials confirmed compromised.
12. When the policy store or security state is unreachable, privilege-elevating actions must halt safely rather than defaulting to allow.

## 18. Post-recovery auditing and monitoring

A useful event sequence includes `RECOVERY_EVIDENCE_ACCEPTED`, `CREDENTIAL_REBOUND`, `SECURITY_EPOCH_ADVANCED`, `REAUTH_SUCCEEDED`, `RECOVERY_ACCESS_RESUMED`, `POST_RECOVERY_ACTION_DENIED`, and `RECOVERY_DISPUTED`.

Each event should carry server timestamp, internal account ID, case, policy version, decision type, and reason code. Use safe correlation identifiers rather than full session IDs or tokens. Log access controls and retention must fit the recorded personal data.

Monitor patterns such as repeated consecutive recoveries, immediate channel changes post-recovery, adding credentials then creating long-lived access, or abnormally high failure rates on a branch. A high completion rate alone does not prove a workflow is secure; evaluate alongside disputes, alerts, and post-recovery takeover events.

For designers, the deciding questions at every step are: **which evidence was just verified, what authority does it suffice for, and which access paths may still remain after the incident?** Answering these three questions connects recovery, reauthentication, and session control into an enforceable, verifiable workflow.
