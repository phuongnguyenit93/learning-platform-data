# MFA Recovery in IAM Identity Lifecycle Management

## Learning objectives

After this lesson, learners can:

1. Explain what **MFA recovery** is, distinguishing account control recovery, authenticator replacement, MFA reset, and application permission granting.
2. Analyze causes requiring recovery: lost phone, broken security key, device replacement, lost passkey, locked account, suspected compromise, or data mismatch.
3. Design **recovery paths of appropriate assurance** via backup authenticators, recovery codes, re-proofing, or controlled manual review.
4. Prevent attacks against recovery channels such as social engineering, SIM swapping, employee impersonation, email theft, and unauthorized enrollment of new authentication factors.
5. Describe how recovery connects with **IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, and Joiner–Mover–Leaver** to avoid mistakenly recovering departed accounts or granting out-of-policy permissions.
6. Safely handle recovery for privileged accounts, contractors, BYOD devices, and non-human identities.
7. Establish audit evidence, post-recovery verification steps, appeals mechanisms, and monitoring metrics to reduce residual access.

## 1. What is MFA recovery?

**Multi-Factor Authentication (MFA)** combines authentication evidence from different categories, such as something a user knows, something they possess, or biometric attributes verified through an appropriate device/method. In an IAM system, a person may need to use a password combined with a security key, an authenticator app generating codes, a push authenticator, or stronger methods per policy.

**MFA recovery** is the process of **restoring legitimate authentication capability when a user can no longer use their enrolled MFA method**, while preserving the required confidence that the requester genuinely controls that identity/account.

For example: Lan replaces her phone, the old TOTP app is gone, and Lan cannot log into the IdP. Recovery can help Lan verify via a backup security key or an approved check channel to **enroll a new authentication method**. Only then can Lan continue logging in and using applications according to her currently approved permissions.

**MFA recovery is not a "temporarily disable MFA so someone can log in" button.** If the recovery channel is far weaker than daily login, attackers will target recovery instead of attacking the primary MFA method.

### 1.1. Distinguishing what is being recovered

| Concept | Question | Illustrative action |
|---|---|---|
| **Account recovery** | Does the user regain account control when losing login paths? | Re-verify identity, establish login capability |
| **MFA recovery** | How to replace/restore a lost MFA factor? | Use recovery code, backup factor, or re-proofing |
| **Authenticator enrollment** | How to enroll a new authenticator onto the right account? | Bind a new security key, passkey, or TOTP |
| **Factor revocation** | Is the untrusted old factor disabled? | Unbind the lost TOTP device/key |
| **Password reset** | Does the user need to reset their password? | Reset via independent workflow when password is also lost |
| **Session recovery** | Should login sessions be kept or recreated? | Re-authentication, revoke sessions per risk level |
| **Authorization** | After authentication, what is permitted? | RBAC/ABAC determines permissions; recovery grants no extra roles |

If a user forgets their password while their security key still works, that can be **password recovery**. If only the phone is lost while a backup authenticator still works, that is usually **MFA recovery**. If the organization cannot confidently determine who the requester is, an **identity re-verification** flow is required rather than inferring authority from the requester supplying a name/email.

### 1.2. Where does MFA recovery sit in the identity lifecycle?

An account is created at Joiner, has permissions updated at Mover, and is disabled at Leaver. An MFA authenticator has its own lifecycle: **enroll -> use -> replace/recover -> revoke/retire**.

```mermaid
flowchart LR
    J["Joiner: proofing and<br/>enroll MFA"]
    U["Active: use<br/>valid MFA"]
    R["MFA recovery:<br/>verify + replace factor"]
    M["Mover: update permissions,<br/>auth strength"]
    L["Leaver: disable account,<br/>revoke factor/session"]
    J --> U
    U --> R
    R --> U
    U --> M
    M --> U
    U --> L
```

MFA recovery is valid only if **the identity and account remain eligible per lifecycle**. A `TERMINATED` account must never automatically be reactivated merely because the requester holds a recovery code.

## 2. When is MFA recovery needed?

| Scenario | Observed signal | Remediation |
|---|---|---|
| **Lost phone** | No longer has TOTP/push app | Verify via backup method; revoke factor on lost device |
| **Broken or lost security key** | Key unusable or no longer possessed | Check other factors, re-proof if needed, remove old credential |
| **Planned device upgrade** | Old device still works | Enroll new method while still strongly logged in, test, then remove old factor |
| **Passkey no longer available** | Device or passkey sync store lost | Use appropriate backup/recovery passkey; rebind per policy |
| **Recovery codes exhausted** | No valid recovery code remaining | Re-verify before issuing new codes; invalidate old code set |
| **Stolen phone, suspected unauthorized access** | Risk that authentication factors are compromised | Prioritize protecting account, revoke sessions/factors, and investigate |
| **Not receiving push/codes** | Device offline, clock drift, or service error | Troubleshoot technical issue; do not rush to reset MFA |
| **User unable to use current method** | Accessibility difficulty or special device change | Provide alternative method with commensurate assurance |
| **Contractor changes sponsoring unit** | Account owner/contact path changed | Verify sponsor and contract conditions before re-enrollment |
| **Account locked or already Leaver** | Lifecycle no longer allows login | Never self-recover; handle via authoritative source |

Many "MFA is not working" tickets are actually system outages, skewed device clocks, missing network connectivity, or misconfigurations. **Do not reset a trusted factor if troubleshooting can resolve the issue without altering bindings.**

## 3. Why is recovery a sensitive attack surface?

An attacker may lack the victim's passkey or MFA key, yet try persuading the help desk to **remove the MFA requirement and enroll the attacker's device**. Therefore, recovery policy must be treated as part of authentication policy rather than merely a user support convenience.

### 3.1. Threat model

| Attack | How failure can occur | Required controls |
|---|---|---|
| **Impersonation call to help desk** | Support agent trusts name, employee ID, or voice | Independently grounded re-verification; never treat caller ID as proof |
| **Social engineering via chat/email** | Urgent request appearing to come from leadership | Official channels, source confirmation, audited approval steps |
| **SIM swap / hijacked phone number** | SMS recovery goes to number hijacker | Do not rely solely on SMS for high-risk accounts |
| **Email takeover** | Reset link goes to a compromised mailbox | Independent verification, risk check, never treat email as sole proof |
| **Exposed recovery codes** | Backup codes stolen from cloud/unprotected file | Random, single-use codes, attempt limits, revoke/rotate |
| **Recovery link phishing** | User enters info on a fake website | Official channels, URL/token protection, recognition guidance |
| **MFA fatigue** | Attacker spams push prompts until victim approves | Number matching / anti-fatigue measures in support, detect and block anomalies |
| **Unauthorized enrollment of new factor** | Attacker abuses newly hijacked session to add authenticator | Recent step-up at operation time, independent alerts, audit |
| **Callback replay / stale event** | Old verification result gets reused | Case/attempt/version binding, nonce, expiry, and idempotency |
| **Recovery for Leaver** | Factor reset turns departed account active again | Guard against latest authoritative HR state; never auto re-enable |
| **Insider abuse** | Operator self-resets MFA then grants permissions | Least privilege, dual control on sensitive cases, reviewer logs |

A call saying "I need urgent access to finalize payroll" is insufficient to bypass recovery policy. **Urgency may raise processing priority, never lower verification evidence.**

### 3.2. Weakness of static personal information

Birthdates, manager names, job titles, employee IDs, phone numbers, and email addresses may already appear online or in leaked datasets. These attributes can help **locate the right record**, yet are insufficient as **proof that the requester controls the identity**.

Secret questions ("first school," "pet's name") are likewise guessable, searchable, and frequently reused. Critical recovery workflows should therefore never rely solely on easily exploited knowledge-based verification.

## 4. MFA recovery methods

Organizations may support multiple methods. One must evaluate **trustworthiness, resilience, accessibility, and takeover risk** for each method.

### 4.1. Using an enrolled backup authenticator

This is usually the preferred option if the user still possesses an independent, trustworthy authenticator:

- A second security key already bound to the same account.
- A valid passkey on another device or within an organization-approved passkey sync ecosystem.
- Another enrolled MFA method that still satisfies authentication policy.
- A policy-compliant corporate managed device combined with an extra auth step when needed.

Typical flow:

1. User logs in or steps up using the backup authenticator.
2. System checks the account is still active, the method matches risk, and it has not been revoked.
3. User starts the **add new authenticator** workflow.
4. IdP requires proof of possession of the new authenticator (e.g., WebAuthn challenge or TOTP check).
5. After saving the new binding and verifying operation, revoke the old untrusted authenticator.
6. Notify of the event and write audit.

**Do not equate "I know the password" with sufficient evidence to replace MFA**: if the password was already the first factor, that password alone provides no assurance equivalent to MFA.

### 4.2. Recovery codes

Recovery codes are backup secrets issued to the user at enrollment or when regenerating a code set. They allow recovery when the primary MFA device is lost, **within policy scope and conditions**.

Design requirements:

- Generate codes from an appropriate cryptographic random source, never derived from usernames or phone numbers.
- Each code is **single-use**; track used state and prevent replay.
- Protect code data server-side; never log plaintext in logs or tickets.
- Limit attempts, monitor brute force, and avoid disclosing which codes remain valid.
- Instruct users on safe backup storage, separated from the primary device when appropriate.
- When exposure is suspected or after a recovery event, assess invalidating and issuing a new set.
- Never generate codes and send them to anyone solely over unverified email/tickets.

**Recovery codes are not regular TOTP OTPs.** TOTP changes with time and device; recovery codes are backup material requiring their own issuance, storage, and consumption model. Avoid confusing "a recovery code to re-enter enrollment" with "unlimited passwordless/MFA-less login."

### 4.3. Passkeys and multiple devices

Passkeys use public-key cryptography and may live on security keys or in properly designed sync stores. Recoverability depends on passkey type, sync mechanism, device, and organizational policy.

- **Device-bound credential:** Cannot necessarily be copied to a new device; backup authenticators should exist.
- **Synced passkey:** Can be recovered when the user validly recovers the sync store, though assurance depends on the security of that sync account/channel.
- **Security key:** Requires replacement/revocation procedures when a key is lost, even when multiple keys are enrolled.
- **Enterprise policy:** May restrict sync methods or accept only credentials meeting specific governance requirements.

Never assume "having passkeys" means recovery is unnecessary. One must manage **enrollment and recovery of passkey storage**, especially when an employee loses all devices.

### 4.4. Re-proofing and manual support

If a user loses all authenticators and recovery codes, an authoritative **identity re-verification** or in-person support flow is needed. This process can use HR sources, established records, independent verification workflows, or physical service desks depending on rules.

Manual review must include:

- Clear reason code and case ID.
- Authorized reviewers with restricted access to evidence.
- Proofing criteria commensurate with account risk.
- Additional approval for privileged accounts or suspected fraud when policy requires.
- Temporary hold on recovery actions if unresolved data discrepancies exist.
- Audited outcome before permitting new factor binding.

**Reviewers should never have a "VERIFIED" button requiring no evidence.** An override operation is valid only with a clear reason, authority, additional controls, and bounded scope.

### 4.5. SMS or email recovery

SMS and email are convenient, yet vulnerable to SIM swap, email takeover, mail forwarding, and social engineering. If an organization uses them for any recovery scenario, it must classify **risk levels and allowed conditions**.

For privileged accounts, sensitive transactions, or suspected takeover, never rely on **a single email/SMS channel** to prove account ownership. Backup authenticators, heightened re-proofing, dual approval, or higher-assurance channels may be required.

## 5. Risk tiering and assurance levels in recovery

No single method suits every account. Recovery for an employee reading internal handbooks differs from recovery for someone administering the IdP, payment systems, or production infrastructure.

| Scope | Impact if attacker recovers successfully | Appropriate control examples |
|---|---|---|
| **Baseline account** | Access to routine info and services | Enrolled backup authenticator or recovery, monitoring, and alerts |
| **Account with sensitive data** | Exposure of customer/financial records | Stronger re-verification, action restrictions, post-recovery step-up |
| **Privileged account** | Can alter permissions, config, or other accounts | Phishing-resistant MFA, PAM, dual control/review per policy, session control |
| **Recovery showing takeover signals** | Might hand access to attacker | Hold, investigate, revoke sessions, and independent verification |
| **Contractor/partner** | Depends on sponsor, contract, and tenant | Verify active engagement and sponsor via registered channel |
| **Leaver account** | Restores revoked access paths | Auto-deny recovery; resolve only via authoritative lifecycle workflow |

Verification level should be commensurate with the **assurance of the account or actions to be resumed**. A low-assurance recovery method must never unlock sensitive administrative paths even if the account previously used phishing-resistant MFA.

### 5.1. Separating login recovery from sensitive access rights

A design may let a user finish enrolling a new factor while requiring **step-up or risk review** before:

- Creating additional new credentials.
- Changing recovery email/phone numbers.
- Creating API tokens or resetting privileged account factors.
- Modifying IAM policies, roles, or financial data.
- Bulk-downloading sensitive data.

If the platform does not support this separation, choose a higher-assurance recovery workflow upfront rather than relying on unenforced "later blocking."

### 5.2. Do not treat internal assurance codes as ad-hoc external standards

Internal documents may use hypothetical levels like `ORG_ASSURANCE_HIGH`. Such values **do not automatically correspond to an external standard's AAL/IAL level**. If an enterprise adopts a specific standard, mappings must be built by security/policy owners evaluating all authenticators, re-proofing, and recovery.

## 6. Designing the MFA recovery case lifecycle

To monitor and resist stale callbacks, manage a **recovery case** separate from the account, with versioning and expiration.

| State | Meaning | Restrictions |
|---|---|---|
| `REQUESTED` | Recovery request received | Does not yet allow enrolling new factor |
| `ELIGIBILITY_CHECK` | Checks lifecycle, account, and policy | Blocks Leaver/suspended against policy |
| `PROOF_PENDING` | Waiting for backup authenticator or other verification | Has TTL and attempt limits |
| `MANUAL_REVIEW` | Requires authorized reviewer | Cannot auto-transition to approved |
| `APPROVED_FOR_REBIND` | Eligible to start new binding | Explicit scope/TTL/attempts |
| `ENROLLMENT_PENDING` | Waiting for user to prove possession of new factor | Not considered recovered |
| `REBOUND_VERIFIED` | New binding saved and verification challenge passed | Must handle old factor and sessions |
| `OLD_FACTOR_REVOKE_PENDING` | Removing untrusted old factor | Record exception if failed |
| `COMPLETED` | Readback and audit completed within scope | Does not equate to granting new roles |
| `REJECTED` | Did not meet conditions | May appeal per policy |
| `EXPIRED` | Session expired | Never reuse old tokens |
| `CANCELLED` | Cancelled by user or Security | Never issue access from late callback |

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ELIGIBILITY_CHECK
    ELIGIBILITY_CHECK --> PROOF_PENDING: Account eligible for recovery
    ELIGIBILITY_CHECK --> REJECTED: Not eligible
    PROOF_PENDING --> APPROVED_FOR_REBIND: Sufficient evidence
    PROOF_PENDING --> MANUAL_REVIEW: Missing / inconclusive
    MANUAL_REVIEW --> APPROVED_FOR_REBIND: Valid decision
    MANUAL_REVIEW --> REJECTED: Insufficient basis
    APPROVED_FOR_REBIND --> ENROLLMENT_PENDING
    ENROLLMENT_PENDING --> REBOUND_VERIFIED: New factor challenge PASS
    ENROLLMENT_PENDING --> EXPIRED: Timed out
    REBOUND_VERIFIED --> OLD_FACTOR_REVOKE_PENDING
    OLD_FACTOR_REVOKE_PENDING --> COMPLETED: Revoke/readback/audit PASS
    PROOF_PENDING --> CANCELLED
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
```

This model only **illustrates workflow states**, not a mandatory SCIM or IdP vendor standard. Some backup methods may not require revoking an old factor (e.g., simply adding a second key); in that case, the revoke step is logged "not applicable" after verification. If the old factor was lost or suspected compromised, handling revocation is mandatory per risk policy.

## 7. End-to-end MFA recovery workflow

```mermaid
sequenceDiagram
    actor U as Requester
    participant IDP as IdP / MFA Service
    participant IAM as IAM / Policy
    participant HR as HRIS / Contractor Source
    participant REV as Help Desk / Reviewer
    participant APP as App / SSO Session
    participant AUD as Audit / Monitoring

    U->>IDP: Start recovery on official channel
    IDP->>IAM: recoveryCaseId + accountId + method
    IAM->>HR: Check lifecycle, sponsor, validity
    HR-->>IAM: Authoritative source state
    IAM->>IAM: Assess risk, remaining trusted factors
    alt Backup factor with sufficient assurance exists
        IDP->>U: Challenge from enrolled method
        U-->>IDP: Authenticate backup method
    else No suitable method exists
        IAM->>REV: Open re-verification/manual review case
        REV-->>IAM: Decision with evidence
    end
    IAM->>IDP: Approve scoped, time-bound enrollment
    IDP->>U: Challenge possession of new authenticator
    U-->>IDP: Complete new factor enrollment
    IDP->>IDP: Verify new binding
    IDP->>IDP: Revoke untrusted old factor
    IAM->>APP: Assess sessions/tokens and needed re-auth
    IDP-->>IAM: Read back factor list and statuses
    IAM->>AUD: Audit, notify, close/exceptions
```

### 7.1. Step 1 — Check source, identity, and account

A recovery request should start from an **official channel** of the IdP/help desk, not a random link in an email. The system needs to know:

- Account ID and target tenant.
- Reliably mapped corresponding Identity ID.
- Current employee/contractor status and effective dates.
- Enrolled MFA methods and revocation states.
- Associated privilege tier: standard or privileged account.
- Whether indicators of account takeover, lost device, or unusual risk exist.

**Never merge accounts automatically using matching emails.** In rehire cases, names and emails may match while lifecycle states or mappings differ.

### 7.2. Step 2 — Choose a valid recovery channel

Prioritize legitimately enrolled, still-usable backup channels. If none exist, transition to a stronger verification flow commensurate with account sensitivity.

Avoid circular loops like "to recover MFA, log in using the lost MFA." Recovery must offer a feasible fallback path without turning that path into an easily exploited bypass.

### 7.3. Step 3 — Grant only temporary binding rights, not app roles

When proofing/recovery succeeds, the system may grant **scope- and time-limited enrollment rights**: only to register a new method, never unlocking financial admin tools or full applications.

For apps with strict login demands, post-enrollment re-authentication/step-up may be needed before continuing. That decision belongs to the organization's authentication policy and platform capabilities.

### 7.4. Step 4 — Verify the new authenticator

For TOTP, the user must prove the new app generates valid codes before completion. For WebAuthn/passkeys, the server must verify the registration challenge, origin/RP ID, and public-key payload per protocol mechanisms—never trusting a client-sent "success" flag.

Only once the binding is confirmed does the system mark recovery at **enrollment verified**.

### 7.5. Step 5 — Revoke old factors, sessions, and risky credentials

If a phone is lost, do not leave the old TOTP enrollment active indefinitely. If a key is stolen, revoke the matching credential. For a controlled upgrade where the old factor remains safe, the replacement schedule must be explicit.

Additionally, when account compromise is suspected, consider:

- Revoking supported IdP sessions and app-local sessions.
- Invalidating potentially affected refresh tokens or API tokens.
- Reviewing passwords, recovery methods, and other factors that may have been altered.
- Checking recently enrolled factors that the account owner does not recognize.
- Notifying via an independent channel; if disputed, place a hold on the account per IR procedures.

**Removing a factor from the IdP does not automatically revoke every JWT or application session.** Check token lifetimes, refresh flows, introspection, and sign-out mechanisms across systems.

### 7.6. Step 6 — Readback and close case

The workflow completes only when evidence shows:

1. The account still maps to the right identity and meets lifecycle eligibility.
2. The new factor is persisted and operational.
3. Untrusted old factors have been revoked per policy.
4. Recovery tokens/challenges have been consumed or expired.
5. Related sessions/credentials were handled per risk and platform capability.
6. Audits, notifications, reviewers/approvals, and exceptions were recorded.

If an API returns 2xx yet the factor list does not reflect the change, maintain an **APPLIED_UNVERIFIED** state rather than reporting success.

## 8. Self-service recovery and Help Desk recovery

### 8.1. Self-service: reduce friction while staying secure

Self-service fits when the user still holds a trusted backup method or valid recovery code. A good experience should:

- Indicate available methods without leaking excessive account details to unauthenticated parties.
- Support users unable to use phones/cameras or needing accessibility accommodations.
- Give clear guidance when backup codes are exhausted or unusable.
- Allow stopping and routing to an official support channel.
- Rate-limit attempts, detect anomalous behavior, and send post-change alerts.

Controlling an old login session must not be deemed sufficient for every MFA modification; consider **recent reauthentication or step-up near the time of change**, especially for privileged accounts.

### 8.2. Help Desk: defeating social engineering with process

The help desk is a frequent impersonation target because support staff want to help users quickly. Checklists should include:

1. Open a case in a governed system; never make decisions solely from direct messages.
2. Verify account ID / identity ID and HR/sponsor sources.
3. Check whether policy allows recovery for that account type.
4. Require independent evidence per policy; avoid easily researched secret questions.
5. Never treat caller ID, voice, or chat display names as authentication.
6. Never use new phone numbers/emails self-declared by the requester without verification.
7. For high-risk accounts, enforce a second reviewer or independent approval when required by policy.
8. Permit only the approved rebind action; never grant app permissions.
9. Log timestamp, actor, reason, decision, factor ID, and readback.
10. Notify post-operation via an appropriate channel and provide a path to report unauthorized changes.

### 8.3. Separation of duties (SoD)

The person viewing identity evidence, the person approving recovery, and the person executing the factor change may be distinct roles in sensitive situations.

| Role | Permitted | Should not be self-permitted |
|---|---|---|
| **Requester** | Create case, provide evidence, test new factor | Choose to skip all checks |
| **Help Desk agent** | Guide, open tickets, check eligibility | Unilaterally approve privileged recovery without evidence |
| **Identity reviewer** | Evaluate proofing/recovery per checklist | Grant out-of-scope production roles |
| **Approver / Risk owner** | Approve exceptions within authority | Skip logs or additional approvals |
| **IdP automation** | Bind case, execute rebind/revoke | Accept commands lacking source authentication |
| **Security monitoring** | Monitor anomalies, investigate takeovers | Modify HR data outside ownership |

Not every case requires two approvers, yet **privileged recovery** or abuse investigations should have explicit heightened risk controls.

## 9. Identity re-verification when all factors are lost

Losing every authenticator is hard because no evidence remains that "this person possesses an enrolled factor." One must **re-establish the requester's link to the identity** via appropriate methods.

### 9.1. Cross-checking authoritative sources

A reviewer may need to verify:

- Is the employee/contractor still active?
- How did HR or the sponsor confirm the assignment and registered contact email?
- Do ID details match or differ from the account requesting recovery?
- Did a name change, Mover, or rehire event alter mappings?
- Are there indicators of identity theft, lost devices, or open disputes?
- What proofing level does policy mandate for this account?

HR data is trustworthy only from a **governed source**, not an unverified HR screenshot sent by the requester.

### 9.2. Do not alter HR records just to "match"

If a name or HR field differs from the requester's details, help desk must never change authoritative attributes in the IdP just to make things pass. Escalate mismatches to the **HR data owner** or an authorized reviewer with appropriate evidence.

A matching name on two records is insufficient to merge identities. In IAM, **identity correlation** must be verified separately from an MFA recovery request.

### 9.3. Fairness and accessibility

Users may lack a phone, be unable to visit an office, or be unable to use a specific biometric method. Provide alternatives of equivalent assurance rather than treating inability to use digital channels as fraud.

Conversely, never lower standards simply because a method is inconvenient. **Accessibility must be designed upfront** via multiple methods and appropriate support.

## 10. Securing tokens/challenges in recovery

When using recovery links, one-time tokens, or challenges, systems must adhere to these principles:

- Generate tokens from a cryptographic random source, sufficiently unpredictable.
- Bind tokens to **account, recoveryCaseId, purpose, scope, and expiration**.
- Single-use only, with anti-replay and race-condition controls.
- Rate-limit code/challenge attempts and monitor anomalous patterns.
- Keep tokens out of logs, analytics, URL referrers, screenshots, or tickets.
- Never build endpoints allowing changing recovery email and enrolling MFA in the same unverified step.
- Require TLS and appropriate cookie/session protection policies.
- Handle expired/cancelled/rejected tokens against current case state.
- Never let a callback from an old case override a newer version decision.

### 10.1. Illustrative schema

```json
{
  "recoveryCaseId": "MFA-REC-2026-0817",
  "identityId": "IDN-1042",
  "targetAccountId": "IDP-U-9921",
  "tenantId": "corp-vn",
  "purpose": "REPLACE_LOST_AUTHENTICATOR",
  "riskClass": "STANDARD",
  "status": "PROOF_PENDING",
  "proofMethod": "BACKUP_AUTHENTICATOR",
  "policyVersion": "mfa-recovery-v5",
  "attemptCount": 1,
  "sourceLifecycleVersion": 32,
  "createdAt": "2026-11-23T02:30:00Z",
  "expiresAt": "2026-11-23T03:00:00Z",
  "currentAttemptId": "ATT-003",
  "recoveryTokenReference": "restricted-token-ref"
}
```

This is an **illustrative schema and values**, not a mandatory IdP or SCIM format. Never store real tokens/challenges in routine logs; `recoveryTokenReference` should be a protected internal reference. Example expiration times illustrate structure only and must be set by the organization per risk.

### 10.2. Pseudocode for handling recovery requests

```text
function requestMfaRecovery(accountId, method, requestContext):
    identity = lookupTrustedIdentityMapping(accountId)
    if identity is unknown or ambiguous:
        return GENERIC_RESPONSE_AND_REVIEW

    lifecycle = getAuthoritativeLifecycle(identity)
    if lifecycle.status not in ALLOWED_FOR_RECOVERY:
        auditBlockedRecovery(accountId, "LIFECYCLE_NOT_ELIGIBLE")
        return GENERIC_RESPONSE_AND_CONTROLLED_ESCALATION

    policy = loadRecoveryPolicy(accountId, identity, requestContext)
    if riskSignalsRequireSecurityReview(accountId, requestContext):
        return OPEN_SECURITY_REVIEW_CASE

    case = createBoundedRecoveryCase(
        identity.id, accountId, lifecycle.version, method, policy
    )

    return beginApprovedRecoveryProof(case)
```

This pseudocode is not production code. Operations must verify service authorization, source authenticity, and transactions; public responses must be designed not to disclose which accounts exist.

### 10.3. Recheck lifecycle immediately before persisting new factor

```text
function completeRecoveryAndRebind(caseId, proofResult, newFactor):
    case = loadCurrentCase(caseId)

    if case.status not in [PROOF_PENDING, ENROLLMENT_PENDING]:
        return REJECT_STALE_OR_CLOSED_CASE

    if proofResult.caseId != case.id:
        return REJECT_UNRELATED_PROOF

    latestLifecycle = getAuthoritativeLifecycle(case.identityId)
    if latestLifecycle.version != case.sourceLifecycleVersion:
        return REEVALUATE_POLICY_BEFORE_REBIND

    if latestLifecycle.status not in ALLOWED_FOR_RECOVERY:
        return DENY_AND_AUDIT

    if not proofResult.isVerifiedFor(case.requiredAssurance):
        return HOLD_FOR_PROOF_OR_REVIEW

    if not verifyNewAuthenticatorBinding(case.accountId, newFactor):
        return REJECT_UNVERIFIED_FACTOR

    persistBoundFactorTransactionally(case.accountId, newFactor)
    revokeStaleFactorsAsRequired(case)
    handleSessionsAndNotify(case)
    return READBACK_AND_AUDIT_RESULT
```

Real implementations must resist race conditions, verify callbacks/issuers, enforce attempt limits, and ensure **stale results** are never accepted after a case is cancelled or an account reaches Leaver.

## 11. IdP, SSO, and SCIM in MFA recovery

### 11.1. IdP manages authentication factor enrollment

In a common SSO model, the **IdP** manages MFA enrollment, authenticator lists, challenges, login sessions, and recovery policies. IAM/IGA may supply identity lifecycle, approvals, and auditing; help desk uses authorized IdP APIs.

A SaaS application logging in via the IdP usually does not need its own TOTP. However, some apps still hold **local MFA or independent logins**, so recovery at the IdP **does not automatically recover/revoke** those local factors.

### 11.2. SSO and token assurance

Applications can use SAML/OIDC to receive authentication method/strength information from the IdP. Verify issuer, audience, signature, auth timestamp, claim source, and claim-usage policy.

If recovery finishes and the user creates a new session, an application may demand step-up for sensitive actions. A claim in an old token **does not guarantee** the user just proved a new factor, because the token could have been issued before recovery.

### 11.3. SCIM is not an MFA recovery protocol

**SCIM 2.0** primarily manages `User`, `Group`, and attribute resources at target systems. SCIM can help activate/deactivate accounts or update related details, yet **does not by default provide MFA recovery, proofing, or passkey/TOTP enrollment workflows**.

| Component | Primary function | Must not be inferred |
|---|---|---|
| **IAM/IGA** | Lifecycle, policy eligibility, approval, audit | Can replace all authentication factors solely via HR updates |
| **IdP/MFA provider** | Authenticator lifecycle, challenges, rebind/revoke | Adding a new factor means old app sessions were revoked |
| **SSO (SAML/OIDC)** | Federates authentication results | Replaces account provisioning or identity proofing |
| **SCIM** | User/group provisioning, account status | Automatically recovers MFA and verifies device possession |
| **Target application** | Authorization, app-local sessions, and local factors if any | Always instantly synchronized with the IdP |
| **RBAC/ABAC** | Checks permissions and access context | Successful MFA login grants all roles |

### 11.4. MFA recovery must not grant extra entitlements

In JML, **recovering login != recovering all permissions**. IAM must compute permissions from HR, roles, approvals, and lifecycle. A user who just recovered after moving to another unit must be granted permissions matching the new state, not a prior snapshot.

For Leaver, workflows must prioritize deprovisioning: disable accounts, revoke groups/roles, sessions, and credentials. Recovery requests must never resurrect accounts.

## 12. MFA recovery for privileged accounts

IdP, cloud, financial, database, or production admin accounts can cause severe impact if taken over. Recovery workflows need commensurate controls:

- Prioritize organization-approved phishing-resistant authenticators.
- Maintain governed backup methods without total dependence on a single device.
- Re-proof over trusted channels with HR/owner source checks.
- Require independent reviewers/approvers when requests are especially sensitive.
- Grant only short-lived, narrowly scoped enrollment rights.
- Check existing factors and sessions before/after reset.
- Consider temporarily restricting high-risk operations until proper re-authentication.
- Log clearly who requested, who approved, who executed, and which factors were removed/added.
- Alert Security and the account owner through a channel independent of the submitted request.

**Break-glass accounts** are emergency mechanisms to preserve administrative capability when the primary IdP/MFA fails. They require vaults, restricted usage, dual control, monitoring, and dedicated drills. Never treat "an admin lost their MFA" as a reason to hand out break-glass passwords to arbitrary help desk callers.

## 13. MFA recovery in Joiner–Mover–Leaver

### 13.1. Joiner: prepare recovery at enrollment

Joiner is the opportunity to establish secure recoverability:

1. HR/sponsoring source confirms the joiner.
2. IAM links the right identity and account.
3. Proofing reaches the level required to activate login.
4. User enrolls MFA/passkey per policy.
5. System guides enrolling backup methods and safely storing recovery codes if applicable.
6. Verify the factor works before granting permissions to MFA-requiring apps.
7. Audit enrollment state, request source, and policy version.

Never send recovery codes in onboarding emails to unverified addresses or create factors bound to an administrator's device instead of the user's.

### 13.2. Mover: permissions change, auth strength may need to rise

When transferring roles, an account may require stronger MFA. For instance, an employee moving to production operations is required to hold an appropriate passkey/security key and complete step-up.

- Assess whether current factors satisfy the new role's policy.
- Enroll stronger factors before activating privileged entitlements.
- Revoke obsolete groups/roles.
- Check any stale sessions carrying pre-Mover permissions.
- If recovery happens concurrently with a role change, the latest policy must apply.

A Mover event does not necessarily require resetting MFA if existing factors remain compliant; **never disable working methods unnecessarily** and lock users out by mistake.

### 13.3. Leaver: recovery must never bypass deprovisioning

Leaver is a high-priority condition. Once an authoritative source confirms the account is no longer permitted to remain active:

- Block or auto-deny recovery.
- Disable the account/login at the IdP.
- Revoke MFA authenticators and recovery codes per policy.
- Revoke sessions/tokens, local logins, and permissions across relevant applications.
- Log subsequent recovery requests as risk events for review rather than re-issuing accounts.
- Reconcile actual accounts in systems to reduce residual access.

If an HR Leaver event arrives while a recovery case is open, **invalidate active recovery sessions or re-evaluate before rebinding**, never allowing an old "VERIFIED" callback to activate a departed account.

### 13.4. Rehire and identity correlation

Rehiring is no reason to restore all old factors. Organizations must verify the returning individual, old account, tenant, permissions, and new policies. A previously used factor does not prove the principal still controls it today.

If an old account contains data that must be retained, re-enabling can follow a dedicated workflow, yet **authentication methods and entitlements must be reviewed/re-established** under current policy.

## 14. Contractors, BYOD, service accounts, and special cases

### 14.1. Contractors and partner identities

Contractors may use a partner IdP or corporate accounts. Recovery must know which party manages authenticators and which source decides whether they remain authorized.

If a federated partner IdP handles MFA, the organization may not be able to reset their factors directly; partner contact workflows and appropriate trust policies are required. Never trust a self-sent email from a contractor claiming "my contract was extended" to skip sponsor checks.

### 14.2. BYOD and lost devices

When a BYOD phone is lost, IAM should handle server-side tokens, factors, and access rights. Enterprises do not automatically have authority to wipe an entire personal phone; MDM may only manage a work profile and support selective wipe per agreement.

MFA recovery must coordinate with **device lifecycle**: enrolling a new method on replacement phones, revoking factors on old devices, updating device trust if needed, and reading back related registrations.

### 14.3. Shared accounts and privileged emergency access

Shared accounts obscure accountability, especially when multiple people know secrets or register one MFA device together. Prefer individual accounts, PAM, and time-bound privilege grants. Where not yet eliminated, each time someone knowing credentials leaves the team, assess rotating and revoking shared factors.

### 14.4. Service accounts / workload identities

Workload identities should never use **human MFA recovery**. A CI/CD runner, microservice, or batch job can authenticate using managed identities, OIDC federation, mTLS, certificates, or dedicated secrets.

If a workload loses credentials, handle it via **secret/certificate rotation and owner approval**, rather than impersonating an employee to receive SMS/TOTP. When a workload administrator departs, transfer ownership and inspect permissions; never disable active services solely because their creator reached Leaver.

## 15. Operations, monitoring, and auditing

### 15.1. Audit events to record

A recovery case should answer:

1. Which identity/account requested recovery, in which tenant?
2. Who requested via which channel, and when?
3. What was the lifecycle state at case opening and immediately prior to rebinding?
4. Which recovery method was chosen, and which risk tier applied?
5. Who was the reviewer/approver, based on which evidence and policy version?
6. Which authenticator IDs were added, removed, or disabled?
7. How were sessions/tokens/recovery codes handled?
8. Which steps passed **readback** confirmation, and which have open exceptions?
9. Were anomaly alerts, appeals, or incidents opened?

Sample internal JSON audit:

```json
{
  "eventType": "MFA_RECOVERY_COMPLETED",
  "caseId": "MFA-REC-2026-0817",
  "identityId": "IDN-1042",
  "targetAccountId": "IDP-U-9921",
  "tenantId": "corp-vn",
  "lifecycleState": "ACTIVE",
  "method": "BACKUP_AUTHENTICATOR",
  "policyVersion": "mfa-recovery-v5",
  "recoveryDecision": "APPROVED",
  "newFactorType": "FIDO2_SECURITY_KEY",
  "newFactorId": "FCT-284",
  "revokedFactorIds": ["FCT-119"],
  "rebindReadback": "VERIFIED",
  "sessionRiskReview": "COMPLETED",
  "notificationState": "SENT",
  "correlationId": "IAM-JOB-8812"
}
```

This is an **illustrative schema**. Never log recovery codes, OTPs, passwords, private keys, tokens, or raw ID document images in general logs. Sensitive proofing evidence must be stored separately with restricted permissions and a retention policy.

### 15.2. Metrics to monitor

| Metric | Purpose |
|---|---|
| **MFA recovery request rate** | Track demand and anomalous trends |
| **Recovery completion rate** | Share of legitimate requests completed |
| **Median/P95 recovery latency** | Wait time for legitimate users |
| **Manual review backlog** | Volume of cases needing human handling, case age |
| **High-risk recovery attempts** | Frequency of privileged/risky account recoveries |
| **Rejected or challenged attempts** | Detect abuse or misconfigurations causing accidental lockouts |
| **Authenticator revocation lag** | Time from loss report until old factor is verified revoked |
| **Recovery-induced lockout** | Legitimate users completely losing login capability post-operation |
| **Unauthorized factor enrollment incidents** | Count of unauthorized factor bindings |
| **Recovery while Leaver count** | Recovery attempts for ineligible accounts |
| **Sessions remaining after compromise** | Sessions/tokens not yet handled per policy |
| **Audit evidence completeness** | Cases holding complete source, approval, readback, alert, and exception data |

Metrics require denominators, account scope, timing definitions, and incident categories. **A high recovery success rate does not prove security** if the help desk issues new factors too easily.

### 15.3. Notable alerts

- Multiple failed recovery attempts on the same account.
- One source submitting requests across many different accounts.
- Changing recovery email/phone immediately followed by an MFA reset request.
- Adding a new factor right after a high-risk session or from an unusual device.
- Help desk reviewer repeating many bypasses with the same reason.
- Old factor still working after being reported lost/stolen.
- Leaver or suspended account receiving a "successful" recovery result.
- Factor re-enrollment occurring right before creating privileged tokens or downloading large datasets.

These signals must be evaluated with context, avoiding automatically concluding a real user committed fraud simply from upgrading a phone or needing repeated assistance.

## 16. Illustrative recovery policy

The YAML below is a **decision-model sample**, not direct configuration for an IdP or fixed standard requirements. State names, lifetimes, and implementation details must be evaluated by policy owners.

```yaml
policyId: mfa-recovery-v5
scope:
  - human-interactive-identities
prerequisites:
  trustedIdentityCorrelation: true
  authoritativeLifecycleStateRequired: true
  accountStatesAllowed:
    - ACTIVE
  denyAutomaticRecoveryForLeaver: true
methods:
  registeredBackupAuthenticator:
    permitted: true
    requiredAssurance: policy-dependent
  oneTimeRecoveryCode:
    permitted: true
    rateLimited: true
    singleUse: true
  assistedReverification:
    permitted: true
    reviewerAuthorized: true
    evidenceRequired: true
  smsOnlyForPrivileged:
    permitted: false
  emailOnlyForPrivileged:
    permitted: false
enrollment:
  proofPossessionOfNewFactor: true
  recheckLifecycleBeforeCommit: true
  timeBoundRebindAuthorization: true
  revokeLostOrCompromisedFactor: true
  notifyThroughIndependentChannelWhenPossible: true
highRisk:
  requireSecurityReviewWhenSuspectedTakeover: true
  privilegedRecoveryUsesEnhancedControls: true
  considerSessionRevocationAndStepUp: true
audit:
  recordSourcePolicyAndDecision: true
  recordFactorIdentifiersNotSecrets: true
  requireTargetReadback: true
  recordAndAssignOpenExceptions: true
```

Never copy this YAML into production without translating it into executable, tested, approved rules on the specific IdP platform.

## 17. Testing scenarios before deployment

A test suite should check both **legitimate cases** and **attack bypasses**.

| Test | Expected outcome |
|---|---|
| User loses TOTP yet still holds backup security key | Recovery allowed if factor meets policy; bind new factor and read back |
| User has no remaining factors | Route to re-proofing/help desk; never auto-drop MFA |
| User reports device stolen | Revoke old factor, review sessions/tokens, and alert Security |
| User has email yet account is Leaver | Must not re-enable via recovery |
| Recovery callback from EXPIRED case | Rejected, audit logged |
| Two concurrent recovery cases for same account | Version/concurrency control applied; no arbitrary overwrites |
| Recovery code submitted a second time | Rejected, replay alert if needed |
| Help desk tries resetting privileged account MFA without approval | Blocked and audited |
| Provider API returns success yet factor is absent in IdP | Do not mark VERIFIED; continue reconciliation |
| BYOD phone swap, personal data outside MDM scope | Handle only work/credentials per policy |
| User just moved to sensitive role | Recovery follows new assurance level and step-up |
| App has local MFA not managed in IdP | Dedicated reconciliation/recovery workflow exists for app |

Run tests in staging environments with synthetic accounts free of real data prior to broad policy changes. Never use production credentials in documentation or test cases.

## 18. Practical scenario: lost phone and Help Desk impersonation

**Context:** Employee Minh uses password + TOTP app for the IdP. Minh's phone is lost while traveling. Minh lacks a backup authenticator, though he can access personal email. That same day, the help desk receives a call saying "Minh is a finance manager in an urgent meeting and needs MFA turned off to approve payments." The caller accurately provides full name, department, employee ID, and birthdate. An on-call admin suggests turning MFA off for one hour and back on.

### 18.1. Questions

1. Why is the information supplied by the caller insufficient to verify this is Minh?
2. Can personal email be used as sole proof to reset MFA?
3. Which workflow should the system pick when no backup factor remains?
4. If there are signs the phone was stolen, how should old factors and sessions be handled?
5. Why is toggling MFA off for one hour a dangerous bypass?
6. If Minh just moved to a role with financial approval authority, what must recovery consider?
7. When may the case be closed and the user notified?

### 18.2. Solution hints

**Step 1 – Classify risk.** Minh may genuinely have lost his phone, yet a phone call with static personal data is insufficient to prove the caller is Minh. In particular, asking to "disable MFA to approve payments" elevates takeover risk.

**Step 2 – Never drop MFA for speed.** Help desk must open an official case, check lifecycle and account, and apply independent verification of appropriate assurance. If social engineering is suspected, escalate to Security or authorized reviewers.

**Step 3 – Re-proofing when all factors are lost.** Because no backup factor exists, the organization applies its approved heightened verification process. Personal email can only be one contact/communication signal, and should not suffice alone to rebind factors for sensitive financial accounts.

**Step 4 – Scoped new binding.** After approval, grant time-bound enrollment rights, require a challenge proving possession of the new factor, and read back IdP status. Never grant financial roles via recovery operations.

**Step 5 – Revoke old factors.** Revoke the TOTP factor on the lost phone, evaluate revoking sessions/tokens, and check whether unknown new factors were recently enrolled. If device access by others is suspected, coordinate with MDM/Security to address device and related credentials.

**Step 6 – Check roles post-Mover.** If Minh transferred to a sensitive role, required authentication/step-up methods may be higher than before. Check the latest policy and SoD/approvals for financial permissions; never rely on stale permissions.

**Step 7 – Readback and audit.** Close only when the new factor is verified, untrusted old factors are handled, the recovery case and sessions have explicit states, notifications are sent, and exceptions have owners.

### 18.3. True/False self-check questions

1. "MFA recovery allows users to skip all authentication steps when they lose their phone."
2. "A validly enrolled backup authenticator can reduce the need for manual verification."
3. "Recovering MFA equates to re-granting entitlements revoked during Mover."
4. "Recovery codes require single-use and brute-force resistance mechanisms."
5. "Name, department, birthdate, and caller ID alone sufficiently prove the requester owns the account."
6. "After rebinding a new factor, one should verify untrusted old factors were revoked."
7. "An effective Leaver may still have MFA reset to log in if they still have their old email."
8. "An IdP factor reset does not automatically revoke all issued app sessions or tokens."
9. "SCIM is the standard protocol specifically designed for recovering TOTP and passkeys."
10. "Privileged accounts may require independent reviewers/approvals and stronger recovery methods."
11. "A recovery callback from an EXPIRED case may be reused if it returns VERIFIED."
12. "Password reset and MFA recovery are two potentially related flows that are not completely identical."
13. "Service accounts / workload identities should be handled via dedicated secret/credential lifecycles."
14. "Accessibility can be addressed with alternative channels that still satisfy assurance levels."
15. "A 2xx API result is enough to prove MFA was recovered and all risks are closed."

**Answers:** 1 False; 2 True; 3 False; 4 True; 5 False; 6 True; 7 False; 8 True; 9 False; 10 True; 11 False; 12 True; 13 True; 14 True; 15 False.

## 19. Principles to remember

1. **MFA recovery is a controlled process for re-establishing authenticators**, not a temporary MFA-off button.
2. **Verify identity/account control commensurately with risk**, especially when all factors are lost or takeover is suspected.
3. **Prioritize enrolled backup methods**, single-use recovery codes, or authoritative re-proofing; never rely solely on email/SMS/static personal info for sensitive cases.
4. **Recovering login capability does not mean recovering entitlements.** RBAC/ABAC, approvals, SoD, and lifecycle status still govern permissions.
5. **New factors must be verified via actual challenges**, and lost/compromised old factors must be revoked per policy.
6. **Recovery tokens/challenges must be short-lived, scoped, anti-replay, rate-limited, and kept out of logs or URL leaks.**
7. **Help desk must resist social engineering**, maintain decision trails, restrict reviewer privileges, and enforce special controls for privileged accounts.
8. **Joiner designs recovery at enrollment; Mover updates assurance levels; Leaver blocks recovery and revokes accounts/factors/sessions.**
9. **IdP/SSO, SCIM, target apps, and workload identities play distinct roles**; never confuse resetting a factor at the IdP with complete deprovisioning.
10. **Readback, auditing, notifications, and exception handling** prove recovery truly completed without leaving residual access.

An effective MFA recovery process helps legitimate users regain login capability when losing devices or authentication factors, while still defending identities against social engineering and account takeover. When tying recovery to HR/identity proofing, IdP, SSO, RBAC/ABAC, and the **Joiner–Mover–Leaver** lifecycle, organizations simultaneously reduce work disruption and prevent support channels from becoming a bypass around IAM controls.
