# Password Reset Policy

## 1. Objectives and Scope

In the **Password Reset** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson explains how to design a password reset policy so users regain access without creating shortcuts for account takeover.

A reset policy must answer: **who is permitted to reset which password, based on what proof, how long does that authority last, and what must the system revoke afterward?**

Policy is not merely password length and link lifetime. It is a contract among product, authentication service, support, and operations.

After this lesson, learners will be able to:

- Classify password change, forgotten password, and compromised-account recovery.
- Determine required proof by account type and risk posture.
- Define requirements for the new password, reset authority, and request lifecycle.
- Design session revocation, MFA preservation, and error handling.
- Represent decisions as versioned data for implementation and auditing.

The tables, parameters, and pseudocode in this lesson are **reference policy for an illustrative product**, not mandatory defaults from NIST or OWASP. When applying them, align with the threat model, required assurance level, and enforcement capabilities of the entire system.

## 2. Distinguishing Flows Before Writing Policy

| Flow | What Does the User Still Have? | Goal | Boundary to Preserve |
| --- | --- | --- | --- |
| Proactive password change | Valid session and ability to re-authenticate | Change password under normal conditions | An open session alone is insufficient to change secrets |
| Forgotten password | Forgot password, still has an accepted method | Grant permission to set a new password | Do not require entering the forgotten password; use alternative proof |
| Replace password using remaining authenticator | Can authenticate with another eligible method | Bind a replacement password per policy | Do not lower verification checks just because the target is a password |
| Post-compromise recovery | May have lost sessions, recovery channels, or MFA | Restore actual control | Changing the password alone may not evict the attacker |
| Administrator support | Has assigned case and handling permissions | Guide or authorize a verification workflow | Must not know or send a new password on the user's behalf |
| SSO-only account | Password belongs to identity provider | Route to the credential-managing authority | Application must not create a local password |
| Passkey-only account | No local password exists | Use a passkey-appropriate flow | Do not silently add a weaker password login path |

NIST distinguishes changing a password when still able to authenticate via another authenticator from account recovery when insufficient means remain to reach the desired assurance level. This classification affects credential-binding requirements and the proof required. [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery)

In this lesson, the term **reset** refers strictly to granting authority to set a new password. It does not implicitly include changing email, deleting TOTP, removing passkeys, or reopening an account suspended by an administrator.

## 3. Foundational Principles for Policy

### 3.1. Identify Where Password Ownership Resides

The service must determine whether an account has a local password or is managed by an external system. For SSO accounts, the UI may guide users to the IdP per trusted configuration; never accept a URL supplied by the requester.

One tenant may support both SSO and local accounts. Classification must rely on account records and tenant policy, not merely guessing from email suffixes.

### 3.2. Separate Proof from Risk Signals

Proof demonstrates control through an accepted method. Risk signals indicate whether to investigate, increase verification, or restrict operations.

For example:

- An authenticator already bound to the account, properly re-authenticated, serves as proof in a configured branch.
- A recovery code verified through the workflow can serve as proof within the accepted set of methods.
- Familiar IP, usual location, and device cookies are context.
- Knowing a name, date of birth, or recounting work history does not by itself create reset authority.

A low risk score does not compensate for lacking minimum proof. Two emails inside the same mailbox are also not two independent sources.

### 3.3. Grant Narrow Authority, Never Immediate Application Sessions

A reset grant should only permit setting the password for the exact account in the exact flow. It must not be usable to read personal data, create API keys, or change recovery methods.

Successfully setting a password does not automatically satisfy MFA for the requester. For accounts requiring a second factor, the next sign-in must still meet that requirement.

### 3.4. Do Not Alter the Account from Unverified Requests

Someone entering an email into a form is not enough to:

- Lock normal sign-in.
- Revoke passwords or active sessions.
- Change the delivery address for codes.
- Set a forced password-change flag.
- Delete the account owner's valid recovery requests.

Abuse-prevention barriers may limit submitting new requests. Broader actions on an account require proper grounds and authority.

## 4. Reset Decision Matrix

### 4.1. Decision Inputs

The reference policy evaluates these information groups:

| Group | Examples |
| --- | --- |
| Subject | Tenant, account, where credentials are managed, privileged roles |
| State | Active, disabled, disputed, restricted by incident response |
| Proof | Method, outcome, timestamp, expiration, binding to request |
| Security configuration | Required MFA, recovery channels, configuration version |
| Threat | Recent channel changes, anomalous behavior, request history |
| Enforcement capability | Can sessions be revoked and credentials updated consistently? |

Collect only data needed for the decision. Do not collect extra identity documents or device data merely because a form can contain them.

### 4.2. Illustrative Handling Table

| Case | Policy Outcome | Condition or Next Step |
| --- | --- | --- |
| Normal local account, established recovery channel, sufficient proof per profile | Grant scoped `PASSWORD_RESET` authority | Short lifetime, exact account, no blocking conditions |
| Other eligible authenticator available | Route to re-authentication branch to change password | Check method and binding-branch requirements |
| Has MFA but only forgot password | Preserve MFA configuration | Proof for reset per profile; do not auto-delete second factor |
| Lost both password and all MFA | Route to account recovery | Requires that flow's proof bundle; single email is not assumed sufficient |
| Password or session shows compromise indicators | Incident-handling branch | Review recovery channels, sessions, tokens, and unauthorized changes |
| Privileged account | Privileged branch | Appropriate proof and approval under separation of duties |
| Recovery email recently changed under suspicious circumstances | Pause or require additional verification | Do not blindly trust the new address currently in DB |
| IdP-managed account | Route to trusted IdP | Do not create out-of-policy local credentials |
| Administratively disabled account | Keep disabled state | Password reset is not permission to restore access eligibility |
| No accepted methods remain | Do not grant reset authority yet | Guide to an approved alternative workflow, if one exists |

"Grant" in the table means permitting a bounded operation, not that recovery is complete.

A profile relying solely on an email link for standard accounts must explicitly accept the risk of mailbox compromise. Do not apply that profile to every account type and never claim it satisfies AAL2 merely because the token is long or the email was verified.

### 4.3. Assurance Levels and Exceptions

If the system has AAL or IAL requirements, each recovery method must map to its corresponding requirement. Two staff members approving together do not automatically constitute two authentication factors and do not automatically raise the assurance level.

Identity re-verification workflows also cannot be assumed to exist for every account. There must be an appropriate link to established identity, accepted methods, and necessary data.

NIST specifies different recovery requirements by IAL and AAL, and requires recovery notifications. A product policy must verify those conditions if claiming standards alignment, rather than inferring from a "high risk" label. [NIST SP 800-63B-4, Recovery Requirements by IAL/AAL](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery-requirements)

Exceptions must have a scope, an authorized approver, an expiration, and an auditable reason. Urgency or the caller's job title does not automatically waive proof.

## 5. Policy for the New Password

### 5.1. One Shared Contract Across Registration, Change, and Reset

The reset path must invoke the same password-checking policy used for credential setup. Never maintain a simpler regex just because the user is on the forgot-password page.

NIST SP 800-63B-4 requires a minimum of 15 characters when passwords are used as a single-factor mechanism; passwords used only within MFA may be shorter, with a minimum of 8 characters. When counting Unicode length, each code point counts as one character. NIST also recommends allowing a maximum length of at least 64 characters. [NIST SP 800-63B-4, Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#passwordver)

The illustrative product selects a minimum of 15 and a maximum of 128 code points for all local passwords, along with a byte limit large enough for safe processing. This is an internal choice; it is not a rule that every system must use 128.

Rules of the illustrative profile:

- Accept passphrases, Unicode, and spaces per the input contract.
- Do not silently truncate strings, strip diacritics, or lowercase.
- Check the entire password against an approved blocklist.
- Do not enforce a fixed composition pattern of uppercase, lowercase, digits, and special characters.
- Allow password managers, pasting, and autofill.
- Display rejection reasons for the new password without putting the secret in messages or logs.

NIST explains in its Revision 4 implementation guidance not to impose composition rules and not to force arbitrary periodic password rotation. Changing due to evidence of compromise is a different situation from a 90-day rotation schedule. [NIST Digital Identity Guidelines, Implementation FAQ](https://pages.nist.gov/800-63-4-Implementation-Resources/faqs/index.html)

### 5.2. Normalization and Blocklist Checks

If Unicode normalization is supported, store the processing version and use the exact same rule during both credential creation and verification. Never carry security-question comparison rules over to passwords: lowercasing or stripping whitespace can alter the secret the user intended to choose.

The blocklist should cover common, breached, or particularly guessable values in the application's context. Do not reject a long passphrase merely because it contains a single dictionary word.

Never send the full password to a third-party service for checking. An internal blocklist dataset or a lookup mechanism evaluated for privacy suitability can be used. Policy must specify behavior when the checker is unavailable; for instance, using a valid local dataset or temporarily deferring commit.

### 5.3. Password Storage and Reuse Policy

The new password must be protected with an approved password-storage algorithm using a per-password salt; never store plaintext or use only a fast hash. OWASP provides guidance on choosing hashing functions like Argon2id and managing parameters. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

When forcing a change due to compromise, the illustrative profile disallows choosing the exact password being replaced. If a password history requirement exists, clearly define the scope and retention window for old verifiers; never keep them indefinitely or keep plaintext for comparison.

Length, strong hashing, and blocklists cannot fix granting reset authority to the wrong person. Password policy and verification policy must both be satisfied.

## 6. Request Intake and Delivery Policy

### 6.1. Account-Non-Enumerating Responses

An appropriate intake message might be:

> If the information matches an eligible account, password reset instructions will be sent via the registered channel.

Do not return differing messages like "email does not exist," "this account has MFA," or "this is an administrator." Also consider status codes, response sizes, and processing times, not only wording.

OWASP recommends consistent responses to prevent account enumeration, protecting against excessive requests, and using cryptographically random, single-use, time-limited tokens. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Asynchronous processing can help reduce obvious timing differences. Never promise that the entire endpoint will always have identical timing; the mechanism must also be designed to avoid queue exhaustion and delivery-channel spam.

### 6.2. Delivery Channels and Recent Changes

Only use recovery channels established per policy. Never let the client enter a different email and use it as the destination just because that email is "easier to access."

When a channel recently changed, the policy engine must inspect the basis for the change and compromise indicators. A waiting period can create a window for detection, but it does not turn an untrusted address into valid proof.

Never automatically restore an old address without evaluation: it may have been changed because the user lost control of it. Also avoid sending sensitive data to all historical addresses.

### 6.3. Delivery Limits and Resend Policy

The reference design uses multiple quotas: by account, network source, device, tenant, and provider capacity. Quotas must be shared across instances.

For example, the product chooses at most two active reset links per account and three deliveries per hour. These values are illustrative only; evaluate email deliverability, user behavior, and attack risks.

When limits are reached, new requests may be coalesced or delayed. Do not automatically revoke existing valid links solely because an unauthenticated party keeps clicking forgot-password. If every anonymous submission invalidates the previous link, an attacker can prevent the account owner from ever completing recovery.

Resending must not reset attempt budgets or infinitely extend the absolute expiry. After one successful password set, all reset rights tied to the old password version must expire.

CAPTCHA, if present, is only an anti-automation layer. It does not prove account ownership and needs accessibility alternatives for users who have difficulty interacting with it.

## 7. Policy for Tokens and Reset Sessions

### 7.1. Contents of Granted Authority

A reset-grant record should minimally represent:

~~~text
request_id
tenant_id
account_id
purpose = PASSWORD_RESET
credential_version
recovery_config_version
evidence_reference
policy_version
issued_at
expires_at
status
token_digest
~~~

The credential version invalidates old rights once the password changes. The recovery config version detects changes to channels or security configurations that affect the decision.

Never allow a `PASSWORD_RESET` token to be used at endpoints for changing email, registering passkeys, or resetting MFA. Any change in scope requires a new decision.

### 7.2. Illustrative Choices

The reference profile chooses an opaque token generated from 32 cryptographically random bytes, Base64URL-encoded, with a 15-minute absolute TTL. The DB stores the token's digest and status; the raw token appears only in the protected delivery flow.

Because this machine-generated token has high entropy, the digest serves for lookup and does not need the same slow hashing used for user-chosen passwords. Do not generalize that choice to short, guessable OTPs.

Reset URLs are built from a configured trusted origin, never directly from `Host`, `X-Forwarded-Host`, or client-supplied URLs. Tokens must not appear in logs, analytics, support content, or error messages.

If an email queue must hold tokens or links for delivery, that payload is also a secret. Access control, appropriate encryption, short retention, and keeping raw values out of audit logs are required. An outbox storing only an ID is insufficient by itself if workers lack a secure way to distribute the secret; the design must make that choice explicit.

### 7.3. GET Does Not Trigger Reset

A GET from the link should open an explanatory page and suitable form without changing the password, signing in, or automatically completing recovery. Email scanners may access the link before the user.

One option is using an explicit POST step to exchange the token for a scoped **reset session**. That step checks the token, other profile proofs, and current conditions. Token consumption and session creation must be atomic.

The reset session holds only `PASSWORD_RESET` authority, uses a dedicated protected cookie, and has appropriate CSRF protection. For instance, the product bounds the session to 10 minutes without exceeding the original token's absolute expiration:

~~~text
reset_session_expires_at =
    min(token_expires_at, exchange_time + 10 minutes)
~~~

Thus exchanging near expiry does not grant an extra 10 minutes after the original authority expired. If choosing a different policy, specify the lifetime of each authority type and its rationale, avoiding implicit extensions.

The reset page uses HTTPS, restricts caching, sets an appropriate referrer policy, and loads no third-party trackers. Anyone holding a token must still be checked for scope and state; long URLs do not by themselves prevent leaks.

### 7.4. A Valid Token Is Not Always Sufficient

A token may match its digest and still be unusable if:

- It is already used, expired, or revoked.
- It mismatches the account, tenant, or purpose.
- The password changed after the token was issued.
- Recovery configuration changed and has not been re-evaluated.
- Required profile proof is missing or expired.
- The account transitioned to a blocked state.
- Current policy contains a new hold.

Check expiration against the server clock. Define explicitly whether time equal to `expires_at` counts as expired; the illustrative profile uses `now < expires_at`.

Never increase TTL just because email delivery was slow or the user reopened the page. New authority can be issued through a controlled workflow instead of rewriting the history of old authority.

## 8. Lifecycle and When Changes Apply

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PROOF_PENDING: Eligible to send or verify
    PROOF_PENDING --> AUTHORIZED: Proof satisfies policy
    AUTHORIZED --> RESET_SESSION: Issue scoped form authority
    RESET_SESSION --> COMMITTING: New password valid and conditions still hold
    COMMITTING --> COMPLETED: Credential and mandatory fences applied
    COMMITTING --> RECOVERY_REQUIRED: Safe continuation required
    RECOVERY_REQUIRED --> COMMITTING: Resume recorded operation
    PROOF_PENDING --> EXPIRED
    AUTHORIZED --> EXPIRED
    RESET_SESSION --> EXPIRED
    AUTHORIZED --> STALE: Configuration changed
    RESET_SESSION --> STALE: Configuration changed
~~~

The diagram is a simplified model. Before `COMMITTING`, requests may be rejected, canceled, or revoked per authority. `AUTHORIZED` and `RESET_SESSION` may be created in the same transaction when exchanging the token.

Do not consume reset authority merely because the user entered a new password failing policy. Allow correction within appropriate time and rate limits. Conversely, never keep a used grant active after a successful commit.

### 8.1. Conditions Must Be Re-Checked at Commit

Between opening the page and submitting the new password, a recovery email change, another reset, or a fraud alert may have occurred. Thus, checking when opening the form is insufficient.

A valid commit must simultaneously ensure:

1. The reset session is active and properly scoped.
2. Proof, snapshot, and current policy still permit the action.
3. The new password passes the currently effective policy.
4. The credential record has not changed unexpectedly.
5. Reset authority is consumed alongside the password change.
6. Session revocation versions and mandatory events are durably persisted.

The password may be validated and hashed outside a long transaction once valid reset authority and resource budgets are verified. At commit, still re-check policy version and account state. Never hold DB locks while waiting on a network service for blocklist checks.

If the DB rolls back, never leave the token permanently consumed in another store without a safe continuation process. Also never report success when the password has not been saved.

### 8.2. Two Concurrent Completion Requests

Suppose two reset sessions were both issued from `credential_version = 11`.

- Request A changes the password and increments the version to 12.
- Request B may commit only if `version = 11` still holds.
- When the condition no longer holds, B is rejected as stale; it does not overwrite A's password.
- Other tokens sharing version 11 become unusable.

This can be implemented via account-level locks, conditional updates, or an equivalent mechanism. Checking a token in one read query and then updating multiple rows without atomic constraints does not guarantee single use.

Idempotency should only help a valid caller retrieve the outcome of the same operation or safely resume a technical step. The same key with a different payload must be rejected; merely knowing an idempotency key must not yield a reset session.

## 9. Post-Reset Session and Access Policy

### 9.1. What Does the Reference Profile Choose to Revoke?

| Component | After Normal Password Reset | When Account Compromise Is Suspected |
| --- | --- | --- |
| Old password | Invalidated | Invalidated or suspended early per incident response |
| Old reset tokens and reset sessions | Invalidated by version or state | Revoke related recovery rights within incident scope as well |
| Application sessions | Illustrative profile revokes all | Revoke all and maintain restrictions until investigation concludes |
| Refresh tokens | Revoke related families | Review all grants or families within incident scope |
| Remember-MFA and trusted devices | Invalidate trust per profile | Audit and revoke based on actual threat |
| TOTP, passkeys, security keys | Preserved if outside remediation scope | Inventory and revoke compromised authenticators via dedicated workflow |
| Separate API keys or OAuth grants | Per respective credential policy | Evaluate and revoke if warranted; do not assume auto-expiry |

Revoking all sessions in the normal branch is a choice of the illustrative product. Organizations may choose another profile, but must state the choice explicitly and explain the risk of keeping live sessions.

There is no automatic sign-in after reset in this profile. Users go through the normal login flow and complete MFA if the account requires it.

### 9.2. Revocation Must Take Effect at Access Checkpoints

Deleting cookies affects only the current browser. OWASP emphasizes that stolen copies of a session ID do not become invalid just because the client cookie was deleted. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#expire-and-max-age-attributes)

One mechanism is incrementing the account's session epoch and checking the epoch on issuance, refresh, and session use. For JWTs checked only for signature and expiry, old tokens may still be accepted until expiry unless another revocation mechanism exists.

If the system spans multiple APIs, specify where the epoch is checked, the maximum cache duration, and which actions must be blocked immediately. Publishing a revocation event does not prove every API has applied it.

When waiting for confirmations from multiple services, remain in `COMMITTING` and maintain recovery fences for rights that must be blocked. If the architecture uses caches that cannot guarantee immediate blocking, a fencing phase and confirmation wait are needed before considering the reset complete.

Sessions at the IdP and at the application may have separate lifecycles. Policy must consider whether the user can re-enter the application through a still-live IdP session.

## 10. Notifications and Contesting Changes

Notifications should help the account owner detect unintended actions without broadcasting reset authority.

The illustrative profile includes these notification types:

- Action instructions for a delivery-eligible request.
- Alerts when a high-risk branch is verified or requires waiting.
- Confirmation that the password changed, with timestamp and how to report if the owner did not act.
- Handling instructions when an operation is pending or requires support.

Never put the new password, hash, old token, or full identifying data into confirmation emails. Completion notifications must not contain a link that reverses the password or signs in with one click.

Alert delivery addresses must rely on channels evaluated as suitable. If alerts are sent only to a mailbox suspected of compromise, do not expect the alert alone to protect the owner.

A "I did not do this" link can raise an alert or pause the specific flow. It must not become permission to change email or permanently lock the entire account without additional checks.

Not objecting during a waiting period does not mean the requester is verified. A waiting period is an additional control, not a substitute for proof.

If notification delivery fails, the event must be persisted for retry with operational alerts. For profiles requiring notification before a waiting period ends, specify when the wait timer starts and how delivery failures are handled.

## 11. Expressing Policy as a Versioned Contract

### 11.1. What Should Policy Documentation Contain?

A policy version should describe:

| Component | Content |
| --- | --- |
| Owner | Content-responsible team and operations team |
| Scope | Applicable account types, tenants, credentials, and flows |
| Proof conditions | Accepted methods, recency, independence, and binding requirements |
| Blocking conditions | Disabled, disputed, unresolved compromise, or lack of enforcement capability |
| Authority bounds | Purpose, target subject, lifetime, and usage count |
| New password | Validation version, blocklist, storage, and reuse rules |
| Post-change obligations | Token/session revocation, notification, and auditing |
| Exceptions | Authorized actors, bounds, duration, and review process |
| Technical failures | Which states to retain; whether method switching is permitted |
| Effective dates | Active date, compatibility with in-flight requests, and versioning transition |

An allow decision must carry **obligations**—mandatory actions required to finish. For example, "allowed to reset" without any service knowing to revoke refresh tokens is an incomplete contract.

### 11.2. Illustrative Configuration

The YAML below illustrates representation format only; it is not deployment configuration for the module:

~~~yaml
policyId: local-password-reset
version: 4

scope:
  credentialOwner: LOCAL
  requireExistingPasswordCredential: true

evidencePolicyRef: approved-reset-evidence-v4
passwordPolicyRef: local-password-policy-v6

grant:
  purpose: PASSWORD_RESET
  opaqueTokenRandomBytes: 32
  absoluteTtlSeconds: 900
  maximumActiveTokensPerAccount: 2

resetSession:
  ttlSeconds: 600
  boundedByOriginalGrantExpiry: true
  applicationAccess: false

revalidation:
  requireCurrentCredentialVersion: true
  requireCurrentRecoveryConfigVersion: true
  applyCurrentBlockingRules: true

completion:
  invalidateSiblingResetRights: true
  revokeApplicationSessions: ALL
  revokeRefreshTokens: RELATED_FAMILIES
  automaticallySignIn: false
  preserveMfaRequirement: true
  notifyOwner: true

failure:
  missingRequiredEvidence: REQUIRE_MORE_EVIDENCE
  unresolvedPolicyReference: BLOCK
  securityContextChanged: REEVALUATE
  requiredRevocationPending: KEEP_RECOVERY_FENCE
~~~

Both policy references must point to defined, approved contracts covering the criteria in sections 4 and 5. Having the word `approved` in a name guarantees nothing by itself. The service must refuse activating configuration if references are missing or incompatible.

Anti-resend limits by network, tenant, and provider are managed in the abuse-prevention layer, but must not nullify per-account limits. If multiple configuration layers exist, clear precedence rules are required so overrides do not silently drop a mandatory gate.

### 11.3. Decision Ordering

A reference order:

1. Identify credential ownership and the correct flow.
2. Apply active blocking conditions.
3. Check snapshot, versions, and proof validity.
4. Check whether proof suffices for the target profile.
5. Apply step-up verification or approval conditions.
6. Determine lifetime and completion obligations.
7. Return scoped decision and reason code.

Blocking conditions are never overridden by a favorable risk score. Only actors authorized to edit policy may alter that contract, and changes must leave an audit trail.

## 12. Java Pseudocode for Policy Decisions

The example below focuses on the decision logic, not controllers or verification libraries:

~~~java
ResetDecision evaluateReset(ResetContext context) {
    AccountSnapshot account = context.account();
    ResetPolicy policy = policies.currentFor(account.tenantId());

    if (account.credentialOwner() != LOCAL) {
        return routeToTrustedCredentialOwner(account);
    }

    if (!account.hasPasswordCredential()) {
        return deny(NO_LOCAL_PASSWORD_CREDENTIAL);
    }

    if (!account.isEligibleForAccess()) {
        return deny(ACCOUNT_NOT_ELIGIBLE);
    }

    if (incidents.requiresControlledRecovery(account)) {
        return routeToIncidentRecovery(INCIDENT_REVIEW_REQUIRED);
    }

    if (!context.matchesCurrentSecurityVersions(account)) {
        return reevaluate(SECURITY_CONTEXT_CHANGED);
    }

    EvidenceDecision evidence = evidencePolicies.evaluate(
        policy.evidencePolicyRef(), context, clock.instant());

    if (!evidence.isSufficientAndFresh()) {
        return requireMoreEvidence(evidence.missingRequirements());
    }

    RiskDecision risk = riskPolicies.evaluate(context);
    if (risk.hasBlockingCondition()) {
        return review(RISK_REVIEW_REQUIRED);
    }

    if (!approvals.meetsRequiredQuorum(context, policy, risk)) {
        return review(APPROVAL_PENDING);
    }

    Instant deadline = deadlines.minimumOf(
        policy.maximumGrantExpiry(clock.instant()),
        evidence.expiresAt(),
        context.requestAbsoluteExpiry());

    if (!clock.instant().isBefore(deadline)) {
        return deny(RESET_WINDOW_EXPIRED);
    }

    return allowPasswordReset(
        account.tenantId(), account.accountId(),
        account.credentialVersion(), account.recoveryConfigVersion(),
        policy.version(), deadline, policy.completionObligations());
}
~~~

These functions carry explicit contracts:

- Credential ownership and redirect URLs come from trusted configuration.
- Proof must be verified on the server and bound to the exact request.
- An `UNKNOWN` risk state must not be assumed to mean low risk; policy must define how to handle it.
- Quorum verifies the right people, right scope, and unexpired decisions.
- The deadline never exceeds proof expiration or the request's absolute expiry.

Decisions are persisted to explain history, but at commit time current conditions must still be checked. An older policy version must never be used to evade a new emergency hold.

Never accept a client boolean like `verified=true` or a self-declared role name to grant reset authority. Policy inputs must be constructed from authoritative sources.

## 13. When Components Fail or Change Concurrently

| Incident | Appropriate State or Behavior in Reference Design |
| --- | --- |
| Required policy unreadable | Do not grant authority yet; raise configuration alert |
| Proof verification times out | Proof insufficient; do not turn into allow |
| Slow email delivery | Maintain clear grant expiration; do not extend infinitely |
| Blocklist temporarily failing | Use approved fallback or defer commit |
| Password hash generation fails | Password unchanged; user can retry within window |
| DB commit rolls back | Preserve consistency of credential and reset grant |
| Password changed but session revocation unconfirmed | `COMMITTING` or `RECOVERY_REQUIRED`; maintain mandatory fences |
| Completion notification fails to send | Keep event durable and retry per policy |
| Client loses response after commit | Read operation status via valid context |
| Fraud detected during completion | Route to incident handling; do not open normal access |

If the credential store, session store, and notification system are separate, an operation ID with a transactional outbox can continue the work. Consumers must handle duplicate deliveries safely.

An outbox prevents losing the intent to emit events if a process crashes after commit. It does not turn remote systems into a single transaction and does not automatically guarantee revocation has taken effect.

Never roll back by re-enabling a password known to be compromised. A session revocation failure needs appropriate fencing and remediation workflows rather than restoring a dangerous credential to usable state.

Messages to users must distinguish "password changed, finalizing access controls" from "password not changed." Never report full completion while mandatory obligations remain unsatisfied.

## 14. Role of Support, Auditing, and Monitoring

### 14.1. What Do Support Staff Do?

Support staff may guide users, create cases, and perform assigned verification steps. They never need to know the new password, never ask users to read out reset tokens, and never unilaterally change delivery addresses to speed things up.

Privileged branches may require two independent people. The system must detect the same staff member using two accounts, check tenant and active permissions, and require sufficiently fresh internal authentication.

Never provide a single button that bypasses all checks for every staff member. Emergency procedures require time-bounded, scoped permissions under clear governance.

### 14.2. What Should Be Logged

Audit logs should include request ID, operation ID, tenant, internal account ID, policy version, proof type, timestamp, actor, reason code, and completed obligations.

Never record passwords, tokens, URLs containing tokens, or full verification dossiers in ordinary logs. Proof references should point to a separately access-controlled store.

Illustrative reason codes include:

~~~text
NO_LOCAL_PASSWORD_CREDENTIAL
ACCOUNT_NOT_ELIGIBLE
EVIDENCE_REQUIRED
EVIDENCE_EXPIRED
APPROVAL_PENDING
SECURITY_CONTEXT_CHANGED
GRANT_EXPIRED
GRANT_ALREADY_USED
PASSWORD_POLICY_REJECTED
SESSION_REVOCATION_PENDING
~~~

Internal reason codes can be more detailed than pre-authentication messages. APIs should not leak that an account is disabled or holds admin privileges just to help operations read logs.

### 14.3. Measuring Policy Effectiveness

Track completion time, user drop-off/stuck rate, rate-limited submissions, session revocation latency, user objections, and post-reset compromise incidents together.

A high completion rate does not prove security on its own. A high rejection rate also does not prove strong controls; the policy might be blocking legitimate users or the delivery channel might be failing.

When modifying policy, store the version and applicability rules for in-flight requests. Requests affected by new security conditions must be re-evaluated; never silently extend TTLs just to preserve completion metrics.

## 15. End-to-End Example and Decision Branches

User An forgot the password for a local account with MFA.

1. An submits a request; the UI returns a generic intake message and the system applies delivery limits.
2. The server determines the credential belongs to the application, picks the right profile, and records a configuration snapshot.
3. An completes a profile-accepted method; if proof is not met, the system withholds reset authority.
4. The reset session only permits setting a new password, not reading data or modifying MFA.
5. An enters a passphrase satisfying policy. The server checks the blocklist and generates an appropriate verifier.
6. At commit, the server re-checks expiration, proof, credential version, and recovery config version.
7. The password is replaced alongside consuming the reset grant, incrementing versions, and recording revocation obligations.
8. Once mandatory fences take effect, the system reports the outcome and guides signing in again.
9. An must still perform MFA per existing configuration.

Other branches:

- If An no longer has MFA, the flow routes to account recovery; knowing the email does not waive missing requirements.
- If recovery configuration changes while An has the form open, the reset session becomes stale and requires re-evaluation.
- If this is an SSO account, the application routes An to the configured credential authority.
- If the account was compromised, responders review sessions, authenticators, and unauthorized changes; changing the password alone does not close the incident.
- If another reset completes first, the current request must not overwrite the new password using authority from an old version.

A complete policy must connect **sufficient proof -> scoped authority -> compliant password -> consistent commit -> revocation of old authority -> sign-in at the proper assurance level**. Each link requires explicit conditions and accountable components.
