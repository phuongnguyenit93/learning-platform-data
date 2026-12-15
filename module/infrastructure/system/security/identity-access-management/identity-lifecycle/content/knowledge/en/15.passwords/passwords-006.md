# Password Reset in IAM: Verification, Recovery, and Account Lifecycle Protection

An employee forgets their work account login password. The system allows clicking **"Forgot password"**, sends a link to email, and lets them set a new password. From a user-experience standpoint, that is a simple operation. From a security standpoint, however, it is a **control-transfer point for the account**: if the requester is not the legitimate account owner, the recovery feature can become an identity takeover path, even when regular sign-in already has MFA enabled.

In **Identity and Access Management (IAM)**, **password reset** is a controlled workflow to **replace an account's authentication secret** when the subject cannot or should not continue using the current password. The workflow must verify request authority, provide recovery verification commensurate with risk, replace the credential at the proper authoritative store, handle related sessions and tokens, notify, record audits, and ensure revoked-identity permissions are never revived.

This lesson belongs to the **Passwords** section of the **Identity Lifecycle** module, linking password reset with **Joiner–Mover–Leaver (JML)**, **IdP, SSO, SCIM, RBAC/ABAC**, privileged account governance, service accounts, auditing, and reducing **residual access**.

## 1. What Is a Password Reset?

**Password reset** is the operation of replacing the secret value used to authenticate an account, via an approved recovery or administrative workflow, **without relying on the user remembering the old password**.

A successful reset may consist of:

1. Identifying the exact **identity and account** needing assistance.
2. Checking whether the account **is eligible for reset**.
3. Verifying the requester via an applicable recovery method and risk level.
4. Granting authority to set a new secret within a **narrow scope and short time window**.
5. Storing the new password via an appropriate protection mechanism.
6. Invalidating the consumed recovery proof and handling old credentials/sessions per policy.
7. Notifying, logging audit records, and allowing the user to continue signing in securely.

**Reset does not equal granting access permissions.** If an account was locked because an employee left the company, a reset request must never automatically re-enable the account or re-grant revoked roles.

### 1.1. Distinguishing Reset, Change, Recovery, and Unlock

| Operation | Typical State of the Requester | Goal and Controls |
|---|---|---|
| **Change password** | Has a valid active session and can prove current control. | Change password on demand; may require re-authentication for sensitive operations. |
| **Forgot-password reset** | Cannot sign in or does not remember the current password. | Restore control through an alternative pre-registered, verified method. |
| **Administrative reset** | Helpdesk/Administrator acts under an authorized workflow. | Assist the user, with verification, approval, audit, and restricted admin privileges. |
| **Forced reset** | System requires credential replacement due to risk or policy. | Handle exposed passwords, compromised devices, or untrusted states. |
| **Account unlock** | Account locked due to repeated attempts or operational policy. | Clear the lock state if eligible; **does not necessarily change the password**. |
| **MFA recovery/reset** | User lost or can no longer use an additional authentication factor. | Recover or re-enroll an authenticator; a separate high-risk workflow. |
| **Service credential rotation** | Workload or technical team needs to replace secret/token/certificate. | Rotate non-human credentials, distinct from an employee "forgot password" flow. |

An in-session "Change Password" form must not be assumed to serve as a recovery solution when a user loses both their password and authentication device. **Account recovery weaker than normal login** can undermine the effectiveness of the entire authentication system.

### 1.2. Identity, Account, Credential, and Session Terminology

| Concept | Meaning | Impact During Reset |
|---|---|---|
| **Identity** | Organizational identity record of a person or workload. | Do not create a new identity merely because a password was forgotten. |
| **Account** | Login object at an IdP or application. | Must select the exact account and check its current lifecycle state. |
| **Password credential** | Authentication secret belonging to an account. | Replaced with a new password after checking reset eligibility. |
| **Authenticator** | Authentication means such as passkey, OTP, security key, or password by design. | May need to be used during recovery or managed separately if lost. |
| **Session** | Established login session. | May need termination or forced re-authentication. |
| **Access/refresh token** | Issued proof or capability to obtain permissions. | Evaluate revocation and expiration; resetting a password does not guarantee revoking every token. |
| **Entitlement** | Role, group, or policy permitting access. | Must never expand automatically simply because the password changed. |

## 2. Security Goals and Threats

Reset is a sensitive operation because attackers may attempt to **replace someone else's credential**. Risks to analyze include:

- **Account enumeration:** using differing error messages to infer which emails/usernames exist.
- **Recovery-channel takeover:** recovery email or phone number has been compromised.
- **Reset-token theft:** links/tokens leaked via logs, browsers, Referer headers, analytics systems, or shared devices.
- **Brute force or token guessing:** testing many short or predictable reset codes.
- **Replay:** reusing an already consumed token, or using it twice concurrently before state updates.
- **Helpdesk social engineering:** impersonating an employee to ask support to change the password.
- **Session persistence:** an attacker holding an old session continues access after the password changes.
- **Privilege reactivation:** resetting a Leaver account inadvertently reactivates permissions.
- **Password reset flooding:** sending excessive emails/messages to harass users or cause denial of service.
- **Credential stuffing:** attackers exploit passwords leaked from elsewhere after a user resets to that same secret.

The threat model must account for **account sensitivity**. A general information-viewing account and a production IAM admin account should not default to the same recovery workflow.

### 2.1. Security Properties to Achieve

A sound reset flow ensures:

1. **Right subject:** the requester has satisfied the required verification level.
2. **Right account:** the identifier linked to the target account is strictly controlled.
3. **No unnecessary disclosure:** public responses curb account enumeration.
4. **Secure tokens:** unpredictable, strictly scoped to reset, time-limited, and non-reusable.
5. **No erroneous re-provisioning:** account status, JML, and entitlements are respected.
6. **Appropriate session handling:** revoke or restrict old access paths per risk and product capability.
7. **Traceability:** audits sufficiently explain who requested, verification mechanism, outcome, and post-reset actions.
8. **Legitimate recoverability:** real users have a way to recover without resorting to weak workflows or disclosing secrets to support staff.

## 3. Identifying Where Passwords Are Managed and Reset Scope

In an enterprise, one person may sign in across multiple systems:

- **IdP/directory** manages passwords for corporate accounts.
- **SSO** lets multiple applications trust authentication from the IdP.
- **Applications with local accounts** maintain separate passwords outside the IdP.
- **Cloud/legacy systems** have separate admin accounts or independent authentication paths.
- **Service accounts** have passwords/secrets for automated connections.

First determine **which system actually owns the credential** and **which systems merely consume the login result**.

### 3.1. Example Distinguishing IdP and Application

An employee signs in to a reporting application via SSO. If the application does not store its own passwords, clicking "Forgot password" in the app should route the user to the **IdP's recovery workflow** rather than creating an ungoverned new local password.

Conversely, if the app supports local login for legacy accounts, changing the password at the IdP **does not automatically change the local password**. Organizations must know which authentication paths exist and can be used.

### 3.2. Checklist Before Designing

| Question | Why Important? |
|---|---|
| Does the account use SSO or a local password? | To reset at the true credential authority. |
| Is the IdP the sole control point? | Avoid missing local logins or separate admin accounts. |
| Are MFA, passkeys, or recovery factors registered? | Choose a sufficiently strong verification method. |
| Does the account hold privileged access? | May need step-up, manual review, and extra controls. |
| Are sessions, refresh tokens, or API tokens active? | Choose revocation strategy post-reset. |
| What is the JML state? | Prevent resets from reactivating Leavers or security-suspended accounts. |
| Is there a verified notification channel? | Avoid sending reset links to an address an attacker just changed. |

## 4. Step 1 — Receive Requests Without Exposing Accounts

A common UI asks the user to enter a username or work email. The application then checks the account and sends instructions to a **registered channel** if eligible.

### 4.1. Preventing Account Enumeration

Do not respond with:

- "This email does not exist" for invalid accounts.
- "Reset link sent" only when the account exists while returning errors otherwise.
- Clearly differing HTTP statuses or processing times based solely on account existence.

A better message:

> If the information matches an eligible account, we will send recovery instructions via the registered channel.

In APIs, a uniform response such as `202 Accepted` can be returned for syntactically valid requests regardless of whether the account exists, while minimizing timing and response-size differences where reasonable. **No single control eliminates all inference channels**; combine with rate limiting and monitoring.

### 4.2. Rate Limiting and Anti-Abuse

Apply multi-dimensional controls:

- Limit **request counts** by account, IP, device, or risk context.
- Limit **invalid code/token attempts**.
- Use slowdowns or additional challenges based on risk, without letting CAPTCHAs substitute for identity verification.
- Detect anomalous email/SMS bursts and prevent spam.
- Ensure attackers cannot easily permanently lock out legitimate users' recovery ability via continuous requests.

Throttling messages must be careful not to inadvertently reveal whether a username exists. Specific limits and windows should align with risk level, traffic patterns, and legitimate service capacity.

## 5. Step 2 — Verify the Recovery Requester

**Identity proofing** and **authentication** are related but not identical. An account proofed at Joiner can still be targeted by impersonators seeking recovery later.

### 5.1. Recovery Methods

| Method | When Potentially Appropriate? | Limitations and Risks |
|---|---|---|
| **Link sent to registered, controlled email** | Certain risk-appropriate cases per policy. | Proves inbox access, not always full identity ownership. |
| **Active remaining authenticator** | User forgot password but still holds a security key/passkey or other factor. | Requires proper recovery mechanism and anti-reuse protection. |
| **Pre-issued recovery codes** | User safely stored backup codes per guidance. | Codes can leak; must be single-use and lifecycle-managed. |
| **Controlled Helpdesk verification** | User lost self-service recovery channels. | Vulnerable to social engineering if relying solely on public info. |
| **Re-proofing at required assurance level** | Lost all factors or sensitive accounts. | High operational cost, but may be needed to avoid lowering security bars. |
| **SMS/phone call** | Used by some systems as a recovery channel under fitting policy. | Risks of SIM swap, number hijacking, forwarding, or device loss. |

Do not rely on **security questions like "pet's name," "birthplace," or "school"** as strong proof: answers can be guessed, harvested, or leaked. Also never allow Helpdesk staff to ask users to reveal current passwords, active MFA codes, or recovery codes over a call.

### 5.2. Recovery Channels Also Have a Lifecycle

A recovery email or phone number may have changed, expired, or been compromised. Upon a reset request:

1. Read the **previously verified address/channel** per policy.
2. Never trust a newly typed address from an unauthenticated user as a recovery channel.
3. If recovery details changed recently, apply additional risk-based controls.
4. If the user lost both password and MFA/backup channels, escalate to **enhanced account recovery** with proper evidence and authority.
5. Notify registered/monitored channels upon significant changes if doing so does not leak information.

**Strong MFA login paired with easily hijacked email recovery** can turn recovery into the weakest link. The process must be evaluated as a mechanism that re-grants account control.

### 5.3. Privileged Accounts

For Administrators, security personnel, or subjects with production privileges, a reset request may require:

- Re-authentication with a still-trusted factor or a higher-assurance verification workflow.
- Confirming identity and employment status from an authoritative source.
- Independent approval/verification aligning with **Separation of Duties (SoD)**.
- Temporarily restricting sensitive privileges while investigating takeover risk.
- Post-reset notifications and monitoring.
- Re-checking privileged sessions and **PAM/JIT** activation capability.

Never use the same low-risk self-service flow for all admin accounts if it can bypass strong authentication.

## 6. Step 3 — Generate and Protect the Reset Token

In self-service flows, the system typically sends a **reset token** or a link containing a secret value to a verified channel. The token is proof authorizing **one narrowly scoped sensitive action**.

### 6.1. Mandatory Token Properties

- **Unpredictable:** generated by a cryptographically secure random number generator with sufficient entropy; never use timestamps, employee IDs, or sequential numbers.
- **Bound to the right account:** the server knows which account the token was issued for and never accepts an arbitrary account ID from the caller to switch targets.
- **Purpose-limited:** a password reset token is not an access token and cannot be used on other APIs.
- **Short lifetime:** limit validity based on risk level and practical usability.
- **Single-use:** after a successful reset, the token cannot be reused.
- **Invalidated when no longer eligible:** Leaver accounts, security-locked accounts, or superseded tokens per policy must not grant improper reset capability.
- **Exposure-resistant:** never write raw tokens to logs, analytics, crash reports, or error trackers.

Sufficiently high-entropy tokens can be stored as a **digest/HMAC for comparison** rather than keeping plaintext in the database. This is a protection mechanism for random tokens; **it does not mean user passwords can be hashed with plain SHA-256**.

### 6.2. Token Record Model

```json
{
  "requestId": "reset-2026-0042",
  "accountId": "idp-user-1045",
  "tokenDigest": "<derived-value-not-a-real-token>",
  "purpose": "PASSWORD_RESET",
  "issuedAt": "2026-11-23T10:00:00+07:00",
  "expiresAt": "2026-11-23T10:15:00+07:00",
  "consumedAt": null,
  "accountSecurityVersion": 17
}
```

The JSON is an **illustrative schema**; the 15-minute expiration is just an example, not a mandatory value. `accountSecurityVersion` can help invalidate old tokens when an account's security conditions change, if designed consistently across the system.

### 6.3. Single-Use Token Handling Principles

The token consumption workflow should:

1. Receive the token over a trusted HTTPS channel.
2. Compute the digest or perform appropriate verification and locate the exact record.
3. Check purpose, expiration, account status, and security version.
4. Check that the token has not been used or invalidated.
5. Let the user set a new secret compliant with password policy.
6. **Ensure credential replacement and token consumption are atomic**, or backed by an equivalent safe transactional mechanism.
7. Invalidate remaining reset tokens per policy.
8. Handle sessions/refresh tokens, notifications, and auditing.

If two requests arrive simultaneously, only one may successfully consume the token. Never implement "read `consumed=false`, change password, then mark used" without concurrency controls.

### 6.4. Server-Side Pseudocode

```text
completePasswordReset(rawToken, proposedPassword):
    requireSecureTransport()
    token = lookupBySecureDigest(rawToken)

    if token is missing or expired or consumed:
        return genericInvalidOrExpiredResponse()

    account = loadAccountForUpdate(token.accountId)

    if not isResetEligible(account, currentAuthoritativeLifecycleState):
        recordRejectedAttemptWithoutSecrets()
        return genericInvalidOrExpiredResponse()

    if token.purpose != PASSWORD_RESET:
        return genericInvalidOrExpiredResponse()

    if token.accountSecurityVersion != account.securityVersion:
        return genericInvalidOrExpiredResponse()

    validateNewPasswordAgainstPolicy(proposedPassword)

    beginAtomicTransaction()
        consumeTokenIfUnusedAndValid(token)
        setPasswordVerifier(account, hashPasswordWithApprovedKDF(
            proposedPassword, freshSalt, configuredParameters))
        incrementAccountSecurityVersion(account)
        invalidateOtherOutstandingResetTokens(account)
    commitTransaction()

    applySessionAndTokenRevocationPolicy(account)
    sendSecurityNotification(account)
    writeAuditWithoutPasswordOrRawToken()
    return success()
```

This is **educational pseudocode**, not a complete program. Production implementations must handle transaction rollbacks, notification delivery errors, concurrency locks, session revocation across IdP/applications, and endpoint protection. Sending email retries must never cause the password to be reset twice.

### 6.5. Preventing Token Leakage via URLs and Third-Party Apps

Reset links frequently carry tokens in the URL. Controls to consider:

- HTTPS across the entire journey.
- Do not embed advertising/analytics scripts or unnecessary third-party resources on token-handling pages.
- Configure an appropriate **Referrer-Policy**, such as `no-referrer`, to curb URL leakage on outbound requests.
- Keep tokens out of access logs, proxy logs, error trackers, or automated screenshots.
- Avoid passing tokens across multiple uncontrolled redirects.
- Once the token is verified, use appropriate server-side state mechanisms to limit keeping the token in the URL; strip it from the URL where possible.
- Use POST and CSRF protection for the password-change action if session/cookie design requires; never execute resets via GET alone.

Do not let email link scanners **auto-consume tokens** simply by fetching the URL via GET. An explicit password-setting submission from the user is required.

## 7. Step 4 — Setting the New Password and Proper Storage

A new password must be protected at input, in transit, and at rest.

### 7.1. Practical Quality-Oriented Password Policy

Useful principles:

- Allow **long passwords or passphrases**, supporting password managers, pasting, and autofill appropriately.
- Set reasonable length requirements aligned with policy and risk; avoid overly short maximum limits.
- Check against overly common or known-breached passwords using data-safe lookup methods.
- Avoid formal complexity rules that push users toward predictable variants, when policy can rely on better controls.
- Avoid arbitrary periodic password changes without risk/policy reasons; prioritize resets upon signs of exposure and complementary controls.
- Reject passwords matching usernames or extremely predictable values per appropriate rules.
- Never display or resend the **new password via email**.

Passwords should be generated and managed via a password manager whenever possible. MFA/passkeys provide complementary protection yet **do not replace** proper password credential handling if the account still supports passwords.

### 7.2. Never Store Plaintext, Never Use Arbitrary Reversible Encryption

The server must store a hashed **password verifier** using a **dedicated password-hashing/KDF algorithm with suitable parameters**, such as Argon2id or an option aligned with platform standards/policies. Each password needs a **unique random salt** and a mechanism to upgrade parameters according to system capacity.

Do not use:

```text
storedPassword = plaintextPassword
storedPassword = SHA256(password)     # too fast if used directly
storedPassword = MD5(password)        # unsuitable for password storage
```

Conceptual example of a sound pattern:

```text
salt = secureRandomSalt()
verifier = passwordKDF(
    password = newPassword,
    salt = salt,
    parameters = reviewedCostConfiguration
)
store(accountId, algorithmId, parameters, salt, verifier)
```

This is an illustration, not a specific library API. Parameter selection must consider hardware capacity, risk level, and organization-approved security guidance. If using a **pepper** as a hardening layer, govern the separate key, lifecycle, and rotation plan properly.

### 7.3. Password Changes Must Never Alter Permissions

An account may be restricted, suspended, or belong to a Leaver identity. After reset:

- Never automatically set `employmentStatus=ACTIVE`.
- Never automatically re-add revoked groups or roles.
- Never bypass MFA/conditional access simply because email was just verified.
- Never clear incident-control flags unless resolved by an authorized person.
- Never restore deprovisioned administrative accounts.

A password is a **credential**, not an **entitlement**.

## 8. Step 5 — Handling Sessions, Refresh Tokens, and Notifications

This is the step most easily overlooked after a credential change.

### 8.1. Reset Does Not Automatically Revoke Every Session

A system may:

- Have issued session cookies in SaaS apps.
- Have issued time-limited self-contained access tokens.
- Hold refresh tokens for mobile devices.
- Allow local logins independent of the IdP.
- Have privileged sessions created via PAM/bastion.

Changing a password hash at the IdP **does not inherently invalidate all sessions or tokens across every application immediately**. Know how each target supports logout, revocation, or invalidation.

### 8.2. Post-Reset Session Policy

| Scenario | Handling to Consider |
|---|---|
| User proactively changes password in authenticated session | Per policy, may keep the strongly re-authenticated session, while evaluating other sessions. |
| Forgot-password reset due to lost access | Usually consider invalidating old sessions and refresh tokens based on risk level. |
| Reset due to suspected credential compromise | Prioritize blocking old sessions/refresh tokens and monitoring anomalies; inspect recovery factors too. |
| Admin account reset | Review privileged sessions, eligible/active PAM, API/CLI paths, and alternate grants. |
| Sessions/tokens cannot be revoked immediately | Enforce short TTLs, gateway/resource-server blocking mechanisms, and monitoring until risk clears. |

With self-contained JWTs validated locally by APIs, clearing an IdP session may **not suffice** if resource servers do not check current state. Design appropriate TTLs, revocation/introspection, or resource-side policy checks where supported.

### 8.3. Post-Reset Notifications

After a successful reset, send a notice to a registered/evaluated secure channel, e.g.:

- The account password was changed.
- Timestamp and non-sensitive context if policy allows.
- Instructions to contact support through official channels if the user **did not perform** the operation.
- Warning never to share reset codes or links.

**Never attach the new password, reset token, or session token.** Notifications do not replace auditing and should not disclose unnecessary sensitive data.

## 9. End-to-End Self-Service Reset Flow

### 9.1. Sequence Diagram

```mermaid
sequenceDiagram
    participant U as User
    participant WEB as Recovery Portal
    participant IAM as IAM / IdP
    participant CH as Registered Channel
    participant AUD as Audit

    U->>WEB: Request forgot password
    WEB->>IAM: Submit username/email
    IAM->>IAM: Check rate limit, lifecycle, eligibility
    IAM-->>WEB: Generic response, no account disclosure
    IAM->>IAM: Generate random token, store digest & TTL
    IAM->>CH: Send secure instructions if eligible
    CH-->>U: Recovery link
    U->>WEB: Open link, enter new password
    WEB->>IAM: Token + new password over HTTPS
    IAM->>IAM: Verify one-time token, account, password policy
    IAM->>IAM: Atomically replace verifier and consume token
    IAM->>IAM: Enforce session/token revocation policy
    IAM->>CH: Send credential change alert
    IAM->>AUD: Log event and outcome without secrets
    IAM-->>U: Outcome and sign-in instructions
```

The diagram is a **conceptual flow**; a sensitive account may require another verification/approval step before issuing a token. Not every flow uses email; recovery codes or remaining valid authenticators may be used.

### 9.2. Separating Recovery from Normal Sign-In

A reset token should allow only setting a **new credential** per policy. It **must never act as an access token** for business apps or allow reading sensitive data before completing proper authentication.

After reset, require the user to **sign in again** through the normal flow, including MFA/conditional access if required. Never issue a high-privilege session merely because the user possessed a reset link.

### 9.3. When a Link Has Expired or Already Been Used

Responses should:

- Avoid disclosing account details beyond necessity.
- State that the link is no longer valid or has expired.
- Allow restarting the workflow subject to rate limits.
- Never automatically extend an old token's expiration.
- Log suspicious activity if repeated reuse attempts occur.

Never permit password changes on an expired token simply because the browser still has the form open.

## 10. Helpdesk Workflow and Administrator-Initiated Reset

Not everyone still has access to email or authenticators. Helpdesk assistance may then be needed, yet support channels are a frequent target of **social engineering**.

### 10.1. Verify the Caller via Authoritative Mechanisms

Before resetting on someone's behalf:

1. Identify the **identity/account** and status in the HR or contractor source.
2. Verify the request via organization-approved channels and methods.
3. Do not treat public facts like name, title, or directory phone number as sufficient standalone proof.
4. If the account holds admin privileges or shows signs of compromise, apply enhanced verification and independent approval.
5. Never ask employees to reveal passwords, active OTP codes, private keys, or recovery codes over phone/chat.
6. Record request ID, verifier, decision, and reason for the action.

Never turn "manager confirmed over chat" into the sole basis for every reset, as managers too can be impersonated or their messaging accounts hijacked.

### 10.2. Helpdesk Privileges Must Be Restricted

A Helpdesk Administrator may be permitted to **initiate resets for regular users** within an organizational scope. That does not mean they may:

- Reset Global Admin passwords or their own password without additional controls.
- Disable MFA for anyone.
- Arbitrarily alter users' recovery emails.
- Delete reset logs or self-approve high-risk exceptions.
- Impersonate user sessions without controlled mechanisms.

RBAC/ABAC must restrict **who can reset which accounts**, action types, organizational scope, environments, and approval conditions. SoD may require a different approver than the operator in sensitive cases.

### 10.3. Are Temporary Passwords a Good Approach?

Some legacy systems support admins setting a temporary password requiring change at next login. If unavoidable:

- Never send temporary passwords over unprotected channels or display them to many staff.
- Restrict lifetime and abuse potential; mandate change on the first session.
- Verify the recipient through an appropriate workflow.
- Reduce privileges during the transition window if needed.
- Prefer a **self-service password setup flow via one-time token** where supported so Helpdesk never knows the user's secret.

A temporary password is not a strong recovery control merely because it is system-generated randomly; distribution and recipient verification determine the risk.

## 11. Password Reset in Joiner–Mover–Leaver

### 11.1. Joiner: Setting Up the First Credential

Once a new employee is verified and identity-registered, the system may issue an **initial password setup** invitation. Technically it resembles reset (single-use token, TTL, recipient verification), though its purpose differs: **first credential enrollment**.

Requirements:

- Verify identity and authoritative onboarding status.
- Activate accounts only on the approved date and conditions.
- Never push a fixed plaintext password from HRIS to multiple applications.
- Encourage enrolling appropriate MFA/passkeys during onboarding.
- Record credential setup completion without automatically granting roles beyond baseline permissions.

### 11.2. Mover: Changing Jobs Does Not Automatically Require a Reset

When an employee transfers departments, IAM generally needs to **re-evaluate access permissions**, not necessarily change the password. Certain cases may warrant rotation or reset—for instance, if the employee should no longer hold shared secrets of the old team, or if credential exposure risk exists.

Key priorities:

- Compute **target permissions per new role/department**.
- Revoke old department permissions, including admin accounts and PAM eligibility no longer valid.
- Transfer ownership of service accounts/secrets previously managed.
- If a password reset occurs per policy, never confuse it with removing entitlements.

**Password reset does not solve privilege creep**: a new password still grants access under old roles if they have not been revoked.

### 11.3. Leaver: Reset Must Never Reactivate Accounts

A former employee may try using "Forgot password" to regain an account. The system must check the **current lifecycle source** and account policy:

- If the account is ineligible for recovery, issue no reset path allowing re-login.
- Disabled/terminated accounts must retain that state even after any credential actions permitted for administrative reasons.
- Reset tokens issued before Leaver must be invalidated or rejected past the effective timestamp by design.
- Permissions, groups, and sessions are handled via **deprovisioning** independent of password reset.
- Retain audits/records per retention policy without retaining sign-in capability.

A delayed reset or account-update event arriving after a Leaver event must never revive revoked permissions. Check event ordering, versions, and latest source state before completing.

### 11.4. Contractors and External Users

Contractors may use accounts during a contract term. Reset flows must consider:

- Authoritative sponsor/owner and contract end date.
- Recovery channels that may lie outside corporate email.
- Identity verification proof matched to the sensitivity of accessed data.
- Account status once the contract expires.
- Partner SSO vs. local accounts and which party actually owns the credential.

Do not force rigid HRIS workflows onto every external identity, yet never allow indefinite self-service recovery once the collaboration relationship has ended.

## 12. How Do IdP, SSO, and SCIM Relate to Reset?

| Component | Role in Reset | Limits to Understand |
|---|---|---|
| **IdP** | Can manage password credentials, account recovery, MFA, and login status. | Must determine session/token mechanics, Leaver states, and separate admin accounts. |
| **SSO / SAML / OIDC** | Applications rely on the IdP for sign-in. | SSO does not automatically reset local passwords or immediately revoke all app sessions. |
| **SCIM** | Syncs User/Group and certain attributes/accounts per integration capability. | SCIM **is not a general recovery protocol** and does not guarantee password reset, MFA, or token revocation across all apps. |
| **RBAC** | Defines which admins may initiate resets for which accounts. | A Helpdesk role does not inherently grant authority to reset Global Admins. |
| **ABAC** | Restricts by account type, unit, lifecycle status, risk level, and context. | Attributes must come from trusted, fresh sources. |
| **PAM/PIM** | Governs privileged credential resets, sessions, and elevation capability. | Must check active/eligible permissions and credentials used outside the IdP. |
| **Audit / SIEM** | Tracks requests, verifications, credential changes, errors, notifications, and aftermath. | Never log raw secrets or raw reset tokens. |

### 12.1. Does SCIM Have a Password Field?

Some SCIM data models/implementations represent password-related attributes, yet **vendor support, semantics, and policies vary**. Never build a recovery workflow merely because a field named `password` appears in schema documentation.

Resetting via an IdP or target system API must follow **vendor-supported interfaces**, verification/authorization requirements, and no-exposure rules. A SCIM connector succeeding on a User update does not suffice to prove all authentication paths changed.

### 12.2. Reset in Federation Environments

Suppose an enterprise uses IdP A to authenticate employees while SaaS B trusts OIDC from A:

1. Employee forgets password and resets it at **A** per workflow.
2. SaaS B does not need to store A's password.
3. Subsequent logins to B via A use the new authentication state.
4. If B holds previously created sessions, handle them per B's session mechanisms.
5. If B allows local login, those local accounts need their own policy.

Thus **a password reset operation does not equal global logout or global deprovisioning**.

## 13. Service Accounts: Never Use Human "Forgot Password" Flows

A **service account/workload identity** may use secrets, client credentials, API keys, or certificates. When replacement is needed, the appropriate workflow is **credential rotation** or **re-issuance**, not emailing a "forgot password" link to the employee who created the account.

### 13.1. Rotation Workflow for Workloads

1. Confirm service identity, workload, owner team, and continuing valid purpose.
2. Inventory current credentials, storage locations, target systems, and all known copies.
3. Choose replacement method: new secret, new certificate, or workload federation/short-lived tokens.
4. Provision the new credential via an appropriate secret management channel; never put it in source code or logs.
5. Update the workload and verify connectivity.
6. Revoke the old credential promptly per risk plan; verify old credentials are no longer accepted.
7. Update inventory, review schedule, and audit records.

Where supported, accepting both old and new credentials during a short cutover window reduces outages. That window must be defined, monitored, and **closed by disabling the old credential**.

### 13.2. When the Service Account Creator Leaves

If an engineer managing a service account becomes a Leaver:

- Revoke **personal** permissions to secrets, vaults, and cloud roles.
- Transfer service account ownership to an authoritative team.
- Assess rotation for credentials the departing person may have known or copied.
- Never auto-delete a valid workload just because the prior owner left.
- Never re-enable a Leaver's personal rights to "save" a job.
- Track unowned or orphaned service principals for separate remediation.

The lifecycles of **human users** and **machine identities** connect through ownership, not identity equivalence.

## 14. UI, API, and Anti-Abuse Capabilities

### 14.1. Reset Initiation Endpoint

Conceptually, an API can be designed as:

```http
POST /account-recovery/password-reset-requests HTTP/1.1
Host: example.invalid
Content-Type: application/json

{"loginHint":"employee@example.invalid"}
```

Generic response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"message":"If the account is eligible, instructions will be sent via the registered channel."}
```

This is an **illustrative API example**, not a specification to copy verbatim. Required protections include HTTPS, rate limiting, validation, no account-existence disclosure, and secure auditing.

### 14.2. Reset Completion Endpoint

```http
POST /account-recovery/password-resets/complete HTTP/1.1
Host: example.invalid
Content-Type: application/json

{
  "resetToken": "<one-time-token>",
  "newPassword": "<provided-directly-by-user>"
}
```

Angle-bracket values are **placeholders**, not real credentials. Sending the new password inside an HTTPS request body can be necessary for authentication systems; servers must never log raw request bodies containing passwords or tokens.

### 14.3. Browser-Side Controls

A reset page should:

- Be served solely over HTTPS and restrict caching of sensitive data.
- Enforce anti-framing/anti-phishing policies, form protection, and CSRF protection where required.
- Limit third-party resources on token-bearing pages.
- Never attach tokens to analytics API queries.
- Never complete a reset solely upon opening the link.
- Provide clear feedback without exposing internal account state.
- Support password managers and appropriate accessibility.
- Never auto-send passwords over support channels or email.

### 14.4. Recovering When Emails/Messages Arrive Slowly

Users may click "Resend" repeatedly and receive multiple links. Systems need consistent rules:

- Either invalidate old tokens when issuing new ones, or allow multiple unexpired tokens per policy while preventing confusion and race conditions.
- Already-used or canceled tokens must always be rejected.
- Verify expiration server-side; never trust browser clocks.
- Inform users clearly to use the latest link per product behavior.
- Ensure resending cannot bypass rate limits.

## 15. Reset Due to Suspected Account Compromise

A standard forgot-password flow may be insufficient when the system detects **credential compromise**.

### 15.1. Notable Signals

- Password appears in an appropriately verified breach dataset.
- Anomalous logins linked to new sessions or devices per detection systems.
- User reports receiving unsolicited reset emails.
- Unauthorized changes to recovery email or authentication factors.
- Signs of logins from multiple unusual locations or unauthorized API token creation.
- Unexplained usage of a privileged account.

These signals **do not independently prove successful intrusion**, yet can trigger risk evaluation and incident response workflows.

### 15.2. Sequence of Actions When Takeover Is Suspected

1. Verify and triage the alert per incident response policy.
2. When appropriate for the risk level, block or restrict suspicious logins/sessions before or alongside the reset.
3. Inspect and secure the recovery channel; avoid sending links to an inbox newly controlled by someone else.
4. Require setting a new credential via an appropriately verified workflow.
5. Handle MFA/passkeys, recovery codes, and sessions/tokens if compromise is indicated, per dedicated procedures.
6. Review changes to roles, groups, tokens, forwarding rules, or related accounts near the suspected timeframe.
7. Notify the user and preserve evidence, coordinating with security operations as needed.

**Changing only the password** may not suffice if an attacker created **new sessions, API tokens, or recovery methods**. Remediation must cover all remaining active access paths.

## 16. Auditing and Password Reset Quality Metrics

### 16.1. Events That Should Be Logged

A useful audit record can include:

| Field | Meaning |
|---|---|
| `eventId` | Unique event identifier. |
| `subjectId` / `accountId` | Identity and account after safe resolution. |
| `eventType` | Reset requested, challenge issued, completed, rejected, etc. |
| `initiatorType` | Self-service, Helpdesk, admin policy, or security action. |
| `verificationMethod` | Categorized verification method code without secrets. |
| `lifecycleState` | Account/identity state at the time of action. |
| `outcome` | Succeeded, rejected, expired, or escalation needed. |
| `policyVersion` | Policy version evaluating the request. |
| `sessionAction` | Revocation requested, verified, or exception remaining. |
| `observedAt` | Observation/result timestamp from target. |
| `riskReference` | Ticket/incident reference if applicable. |

Example:

```json
{
  "eventId": "audit-reset-0442",
  "accountId": "idp-user-1045",
  "eventType": "PASSWORD_RESET_COMPLETED",
  "initiatorType": "SELF_SERVICE",
  "verificationMethod": "REGISTERED_AUTHENTICATOR",
  "lifecycleState": "ACTIVE",
  "result": "SUCCEEDED",
  "policyVersion": "password-recovery-v4",
  "sessionRevocation": "REQUESTED_AND_PARTIALLY_VERIFIED",
  "occurredAt": "2026-11-23T10:11:00+07:00"
}
```

This is **fictitious** data. Never log passwords, raw tokens, OTP codes, recovery answers, or unnecessary personal data. For initiation requests where account existence is unknown, auditing must still protect against enumeration and restrict who can view detailed outcomes.

### 16.2. KPIs and Alerts

| Metric | Question to Answer |
|---|---|
| **Reset success rate** | How many valid requests complete without unexpected support? |
| **Recovery abandonment rate** | How many flows stall mid-way due to missing links, expired tokens, or poor UX? |
| **Token misuse/replay detections** | Are there many attempts using invalid, expired, or consumed tokens? |
| **Helpdesk escalation rate** | Percentage of users losing self-service channels and needing manual verification? |
| **Privileged reset review coverage** | How many privileged account resets complied with extra verification policy? |
| **Session revocation coverage** | How many mandatory sessions/targets were confirmed blocked post-reset? |
| **Reset-after-Leaver rejects** | Are recovery requests targeting ineligible departed accounts? |
| **Reset request flooding** | How many accounts/channels suffer abnormal request rates? |
| **Mean time to safe recovery** | How long does it take a legitimate user to recover while meeting security controls? |
| **Post-reset suspicious activity** | Is there anomalous access post-reset requiring investigation? |

Distinguish **successful recovery for legitimate users**, **resets properly denied per policy**, and **attack-flagged requests**. A low completion rate is not necessarily a UX flaw if many requests are blocked for ineligibility; analysis must rely on data and verification capability.

## 17. Common Design Mistakes

| Mistake | Risk | Improvement |
|---|---|---|
| Returning "email does not exist" on some requests. | Enables account enumeration. | Generic response, rate limiting, minimize processing differences. |
| Tokens based on timestamps or sequential strings. | Predictable and abusable. | Cryptographically random tokens with sufficient entropy. |
| Multi-use reset tokens. | Replayed after password change. | Single-use consumption via atomic mechanism. |
| Overly long-lived or purposeless tokens. | Expands takeover window, prone to misuse. | Short fitting TTL, bound to account and purpose. |
| Logging links/tokens or sending to analytics. | Exposes account reset authority. | Redaction, separate logging pipelines, limit third-party assets. |
| Email recovery without assessing inbox compromise risk. | Recovery bypasses strong MFA. | Risk-appropriate verification, remaining trusted recovery codes/authenticators. |
| Helpdesk asking only public info. | Vulnerable to social engineering. | Re-proofing procedures and controlled Helpdesk privileges. |
| Emailing the new password. | Secret readable via mailbox/forwarding. | Let user set it directly over a secure channel. |
| Storing direct SHA-256 as password hash. | Too fast against offline guessing. | Dedicated password KDF, unique salt, appropriate parameters. |
| Reset auto-enables a disabled account. | Can revive Leaver privileges. | Verify lifecycle state and separate credentials from entitlements. |
| Assuming reset ends all sessions automatically. | Old sessions/tokens continue access. | Revocation policy and target readback. |
| Using human reset for service accounts. | Long-lived credentials, unclear owners, outage risk. | Managed rotation, workload identity/federation. |
| Ignoring admin/PAM/JIT paths. | Privileged access remains abusable. | Govern privileged resets and sessions by risk. |
| Using GET to change password immediately on link open. | Email scanners/link previews trigger it inadvertently. | Verify token and require password submission via POST. |
| Relying solely on API success response. | Target tokens/sessions or accounts may remain unchanged. | Reconcile target state and log exceptions. |

## 18. Case Study Exercises

### Case A — Reset Link on a Departed Employee Account

An employee became a Leaver. Before their last day, they received a still-valid reset link. After departure, they click the link, set a new password, and try signing in.

**Question:** What must the workflow check when consuming the token to avoid restoring access?

**Hint:** Check the latest lifecycle state, effective date, account security version, token validity, and account policy; never allow reset to reactivate a disabled account.

### Case B — Lost Phone and Compromised Email

An Administrator lost the phone containing MFA. They also report unauthorized access to their recovery email. Helpdesk suggests sending a reset link to that email for quick resolution.

**Question:** Why is this high risk? What is a more suitable solution?

**Hint:** Email is no longer a trusted channel. An enhanced recovery workflow, appropriate identity proofing, and independent privileged controls are required; evaluate existing sessions/tokens too.

### Case C — Two Requests Using One Token

Two browser tabs submit the same token nearly simultaneously. Both processes read `consumed=false` and change the password.

**Question:** Where is the flaw?

**Hint:** Missing atomic/concurrency control; ensure only one request consumes the token and updates the credential successfully while the other is rejected.

### Case D — SSO Reset While SaaS Session Persists

An employee discovers their password may have leaked and resets it successfully at the IdP. A SaaS application stays open on an old computer without requiring re-login.

**Question:** Has the reset completely eliminated the risk?

**Hint:** Cannot conclude so yet. Inspect session and token mechanisms in the SaaS app, logout/revocation capabilities, and how the app evaluates authorization post-change.

### Case E — Service Account Exposed Client Secret

A pipeline had a static client secret leaked in a config file. Operations proposes performing a "forgot password" action using the email of the engineer who created the pipeline.

**Question:** What is a better workflow?

**Hint:** Identify the valid owner and workload, issue/deploy a new credential via secret management, revoke the old secret, check for anomalous usage; consider short-lived workload federation if possible.

### Case F — Helpdesk Resets Privileged Account

A Helpdesk staff member has permissions to reset passwords for every account in the tenant and sets a new password for a Global Admin account.

**Question:** What are the RBAC/ABAC and SoD issues?

**Hint:** Helpdesk privileges are overly broad without target/privilege classification. Restrict which account types can be reset, verify the requester, enforce independent approval for sensitive cases, and audit.

## 19. Checklist for Evaluating a Password Reset Flow

Before deploying or reviewing a workflow, confirm:

1. Have you identified the **authoritative IdP or system owning the password credential**?
2. Are **change password**, **forgot-password reset**, **admin reset**, **MFA recovery**, and **account unlock** clearly separated?
3. Do reset requests avoid revealing **account existence** via messages/HTTP/timing where reasonable?
4. Are there rate limits by account/IP/context and protections against recovery spam?
5. Do verification methods provide enough trust for the **account type and privileges** protected?
6. Are recovery emails/phones verified and protected from unauthorized changes?
7. Is there an enhanced verification flow when both MFA and recovery factors are lost?
8. Are tokens cryptographically random, sufficiently high-entropy, bound to purpose/account, and time-limited?
9. Are tokens stored/compared securely and kept out of plaintext logs/analytics?
10. Are tokens strictly **single-use**, handled atomically under concurrent requests?
11. Does the reset page use HTTPS, protect tokens in URLs/Referrer, and avoid changing passwords via GET?
12. Do new passwords comply with policy, pass weak/breached checks, and store using a **dedicated KDF + salt**?
13. Does the flow check **account status/JML** before completion, never reactivating a Leaver?
14. Do password changes avoid automatically adding roles, groups, entitlements, or PAM rights?
15. Is there a policy to **revoke sessions/refresh tokens** aligned with risk and target capability?
16. Are post-reset notifications sent **without passwords or tokens**?
17. Is Helpdesk scoped by RBAC/ABAC and prevented from arbitrarily resetting privileged accounts?
18. Are separate admin accounts, local passwords, and non-SSO login paths accounted for?
19. Is **rotation**—not human password reset—used for service accounts/workloads?
20. Are actors, methods, timestamps, states, outcomes, and exceptions fully audited without secrets?
21. Are metrics monitoring reset flooding, replay, recovery failures, and suspicious post-reset access?
22. For systems unable to revoke sessions immediately, are **limitations and risk-mitigation plans** documented?

## Conclusion

**Password reset** in IAM is a **controlled credential recovery or replacement workflow**, not just sending a link and letting someone type a new password. Sound design verifies the requester by risk, uses **time-limited single-use random tokens**, protects credentials with an appropriate password KDF, curbs account enumeration, handles **sessions/tokens** realistically, and audits without secrets.

Placed within **Joiner–Mover–Leaver**, reset serves credential setup/recovery for eligible identities yet **never recreates accounts or restores revoked entitlements**. **IdP/SSO** determines where users sign in and where credentials are managed, **SCIM** supports object synchronization within integration limits, **RBAC/ABAC** governs who can initiate resets for whom, and **PAM/JIT** plus dedicated rotation workflows protect privileged accounts and machine identities. When recovery ties into current lifecycle state and verified revocation mechanisms, organizations both help legitimate users regain sign-in access and reduce account takeover and **residual access** risks.
