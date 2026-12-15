# Password Lifecycle in IAM: From Initialization to Password Revocation

**Password lifecycle** is the lifecycle of a password used for identity authentication: **setting or issuing**, **using and verifying**, **changing**, **recovering when forgotten or control is lost**, and **invalidating when it is no longer permitted to be used**. In an **Identity and Access Management (IAM)** system, managing the password lifecycle is not just requiring users to set a sufficiently strong password. It is how an organization protects authentication secrets from the moment an identity is created until the account is disabled, while controlling sessions and permissions that may remain active after a password changes.

This lesson belongs to the **Passwords** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The content connects password management with **Joiner–Mover–Leaver (JML)**, IdP, SSO, MFA, RBAC/ABAC, SCIM, service identities, and auditing. The goal is to reduce the risk of passwords being guessed, reused, stolen, or stored improperly, while still supporting legitimate users in signing in and recovering accounts conveniently.

After this lesson, you will be able to describe each stage of the password lifecycle; distinguish passwords from accounts, sessions, and permissions; design secure initial password issuance and reset workflows; understand basic server-side password hashing requirements; handle password exposure incidents; and explain how password deactivation relates to the Joiner, Mover, and Leaver processes.

## 1. Where Does a Password Fit in IAM?

A **password** is an *authentication secret* that a subject knows and uses to prove control of an account. A **username** or email usually only helps locate an account; they are not secrets. After successful authentication, the system must still decide what actions the user is allowed to perform on which resources.

| Component | Role | Must Not Be Confused With |
| --- | --- | --- |
| **Identity** | The identity of an employee, contractor, partner, or other subject | A username string or a specific password |
| **Account** | An account object at an IdP or application | A single identity across all systems |
| **Password** | A secret factor used in an authentication method | Proof that the subject has access to every application |
| **MFA / passkey** | An additional or alternative authentication method or factor | RBAC/ABAC business permissions |
| **Session / token** | State or proof of an authenticated session | The password itself; changing a password does not automatically invalidate every token |
| **Role / entitlement** | Permissions allowing actions on applications, APIs, or resources | Success of the sign-in step |

For example, an employee signs in with a password and MFA at an Identity Provider (**IdP**), then accesses a CRM via **Single Sign-On (SSO)**. Successful sign-in shows that the IdP authenticated the user according to policy; the CRM must still check the roles, attributes, and data scope that person is permitted to use. A strong password **does not fix** mistakenly granted administrative permissions.

An organization can gradually transition to **passkeys or phishing-resistant methods**, but during the transition period it must still manage remaining passwords, including passwords for legacy application accounts, emergency accounts, and certain technical systems.

## 2. Stages of the Password Lifecycle

| Stage | Common Events | Key Controls | Verifiable Outputs |
| --- | --- | --- | --- |
| **Initialization / enrollment** | A Joiner has a verified identity | Correct subject; no shared default passwords | Account and secret setup method are bound to the right person |
| **Password setup** | User creates a password for the first time | Length rules, compromised-secret blocklist, TLS channel | System stores a secure verifier, not plaintext |
| **Usage / verification** | Sign-in or re-authentication | Secure hashing/verification, brute-force protection, risk-based MFA | Session is issued only after all conditions are met |
| **Change** | User wants to change it or a security directive requires it | Appropriate re-authentication, validation of the new password | New verifier is updated; sessions are handled per policy |
| **Forgot password / recovery** | User no longer knows the password | Requester verification, single-use recovery token | Recovers the right subject without opening an account takeover path |
| **Suspected compromise / compromise response** | Signs of exposure or unauthorized use | Block abuse, rotate/replace secret, review sessions and MFA | Exposed secret is no longer accepted; related access paths are controlled |
| **Deactivation / retirement** | Leaver, expired account, or authentication method migration | Lock account/method, revoke sessions/tokens where possible | Old secret cannot be used to authenticate within the blocked scope |
| **Evidence preservation / audit** | Throughout the entire lifecycle | Event logs containing no secrets | Explains who requested, when, and what the outcome was |

These steps **do not necessarily occur linearly**. A person may change their password multiple times, request recovery, be temporarily locked out, and then continue using the account. A disabled account must not be restored simply because someone enters the old password correctly again.

### Conceptual State Diagram

```mermaid
flowchart TD
    A[Identity verified] --> B[Set up authentication method]
    B --> C[Active credential]
    C --> D{Event?}
    D -- Sign-in --> E[Verify password and MFA policy]
    E -- Success --> F[Issue session by permissions and context]
    E -- Failure --> G[Rate limit / alert]
    F --> C
    G --> C
    D -- Change password --> H[Re-authenticate and set new secret]
    H --> C
    D -- Forgot password --> I[Verified recovery flow]
    I --> H
    D -- Suspected compromise --> J[Incident response, necessary block/revocation]
    J --> H
    D -- Leaver / account termination --> K[Disable and revoke access paths]
    K --> L[Reconciliation, audit, and policy-based retention]
```

The diagram illustrates only common branches. An organization may have specific states such as `PENDING_ACTIVATION`, `RESET_REQUIRED`, `LOCKED`, or `DISABLED`. **Do not assume** that the state names or behavior of one IdP vendor apply to every platform.

## 3. Joiner Stage: Secure Initial Password Setup

When an HRIS or authoritative source confirms a Joiner, the IAM system can pre-provision the user in the IdP. However, **account creation**, **recipient verification**, **sign-in method setup**, and **permission activation** must be kept separate.

### 3.1. Do Not Issue Shared or Predictable Passwords

Practices such as `Welcome123!`, combining a name with a date of birth, sending the same password to all new hires, or requiring the support team to know each person's password all create risk. If one initial secret is exposed, outsiders can sign in to multiple accounts or target users who have not yet changed their password.

A sound workflow can:

1. Receive the approved Joiner record, correlating by a **stable employee/person ID** rather than relying solely on full name/email.
2. Create the account in a disallowed or restricted state until the effective time defined by policy.
3. Send an **initialization invitation** over an appropriate channel; use a random, time-limited, single-use code/token if the product supports it.
4. Verify that the person performing initialization is the **correct subject**, not merely someone who knows the email address; increase verification strength according to account sensitivity.
5. Allow the user to choose a secure password themselves or enroll a passkey/MFA according to policy.
6. Activate application permissions only when eligibility conditions are met, then verify the provisioning result.

**An activation link must not be treated as a permanent password.** An initialization token needs a specific purpose, must be protected in transit, have an appropriately short expiration, be invalidated after use, and not appear in public logs. If a URL contains a token, watch out for leakage via browsing history, logs, referrer headers, or analytics software.

### 3.2. Early Preparation Is Allowed, Early Permission Granting Is Not

For example, an employee starts work at 09:00 on December 1. The IAM team may create the account a few days earlier so the person can complete enrollment within policy limits. However, having a valid password **does not mean** being allowed to access CRM or customer data before the start date. The IdP, groups, RBAC/ABAC, and target applications must all check account status and effective time.

If the start date is postponed, previously scheduled activation tasks must be updated. If an account is linked to the wrong person, related steps must be halted/locked and re-verified rather than issuing another new password for an improperly correlated account.

## 4. Password Selection Policy: Increasing Guessing Resistance Without Pointless Friction

A modern password policy typically prioritizes **length and unpredictability**, the ability to use a **password manager**, checking against compromised passwords, and preventing brute-force guessing. Requirements aimed merely at creating the appearance of complexity can drive users to write passwords on paper or reuse the same pattern.

| Policy Area | Approach to Consider | What to Avoid |
| --- | --- | --- |
| **Length** | Allow long passwords/passphrases, set reasonable limits based on applicable standards and system capabilities | Input fields that are too short and truncate passwords without notifying the user |
| **Unpredictability** | Encourage random strings generated by a password manager or long, uncommon passphrases | Using company name, username, date of birth, or patterns like `Password1!` |
| **Compromised password list** | Check against common/breached password lists using an appropriate data-protection mechanism | Accepting a password just because it has uppercase letters, numbers, and special characters |
| **Character rules** | Support spaces and valid characters per platform; consistent rules with clear guidance | Forcing unnecessary complex combinations or character substitutions to bypass checkers |
| **Paste and autofill** | Allow password manager operations, paste, and safe autofill | Blocking paste, making long random passwords hard to use |
| **Reuse** | Encourage a unique secret per service; block secrets that fail policy | Encouraging sharing a single password across email, IdP, and local applications |
| **Change cadence** | Require changes upon evidence of compromise, initial passwords, or specific risk-based policy | Forcing overly frequent periodic changes without a security trigger, leading to predictable patterns |
| **User assistance** | Explain why a password was rejected and how to create a compliant one | Asking employees to provide their password to the support team |

Detailed policy must be grounded in **applicable security standards**, service sensitivity, organizational regulations, and technical capabilities. Do not turn a sample character count in a lesson into a universal rule for every IdP.

### Why Periodic Password Rotation Is Not Always Effective

If users are forced to change passwords too frequently without signs of exposure, they easily shift from `MauKhauThang11!` to `MauKhauThang12!`. Length and digits may satisfy formal rules, while resistance to guessing does not increase proportionally. Modern guidance generally **does not recommend forcing arbitrary periodic changes**; changes are prioritized when there are signs of exposure, account compromise, or a specific authentication event requiring action.

That **does not mean** ignoring secret lifecycle management for service accounts, shared keys, or environments with specific mandates: for those, rotating credentials based on policy and risk level remains critical.

## 5. Server-Side Password Storage and Verification

This is a foundational technical distinction: an authentication system **should not store user passwords in plaintext** and should not use reversible encryption as the primary mechanism for checking passwords. Instead, the server stores a **password verifier** generated by a dedicated password hashing algorithm with a salt and appropriately chosen parameters.

### 5.1. Hash, Salt, and Pepper

| Component | Purpose | Notes |
| --- | --- | --- |
| **Password hashing / KDF** | Converts a password into a verification value using an intentionally resource-intensive computation | Prefer dedicated algorithms like Argon2id; scrypt or PBKDF2 when appropriate for platform/compliance requirements |
| **Unique random salt** | Ensures the same password on two accounts does not produce the same verifier | Generated from a cryptographic random source; good password hashing libraries typically manage salts |
| **Cost parameters** | Govern CPU/memory cost when testing a password | Balance offline-cracking resistance with system capacity; adjust as hardware and risks evolve |
| **Pepper (optional)** | Adds a system-level secret outside the database to reduce the impact of certain DB leaks | Protect separately in a secret manager/HSM; requires a replacement procedure if exposed; never replaces a salt |
| **Verification comparison** | Checks the user-submitted password against the stored verifier | Use the library's verification API; avoid hand-rolling comparisons or hashing algorithms |

**SHA-256(password)** alone, even with a static string appended, is not a recommended password storage mechanism: it is designed to compute quickly, which helps attackers test many passwords after obtaining a database copy. **Argon2id** and dedicated password hashing algorithms increase the cost of offline guessing through appropriate mechanisms.

### 5.2. Verifier Creation and Verification Flow

```mermaid
sequenceDiagram
    participant User as User
    participant App as Application / IdP
    participant Vault as Verifier Store
    User->>App: Choose password over TLS
    App->>App: Check policy and compromised passwords
    App->>App: Dedicated hash with appropriate salt and cost
    App->>Vault: Store only verifier and necessary metadata
    Vault-->>App: Confirm storage
    User->>App: Sign in over TLS
    App->>Vault: Read verifier by account ID
    Vault-->>App: Return verifier
    App->>App: Password verification library; apply MFA/rate limit
    App-->>User: Authentication result and policy-based session
```

Pseudocode example for a backend:

```text
setPassword(accountId, newPassword):
    require(identityAndAuthorizationChecksPassed(accountId))
    require(passwordPolicyAccepts(newPassword))
    require(notKnownCompromised(newPassword))

    verifier = passwordHasher.hash(newPassword)
    // passwordHasher uses a dedicated algorithm, salt, and appropriate cost.
    securelyStore(accountId, verifier, credentialVersion + 1)
    clearSensitiveInputAsPractical()
    audit("PASSWORD_SET", accountId, success=true)

verifyLogin(accountId, submittedPassword):
    applyRateLimitAndAbuseControls(accountId, requestContext)
    verifier = readVerifier(accountId)
    valid = passwordHasher.verify(submittedPassword, verifier)

    if not valid or not accountIsAllowedToAuthenticate(accountId):
        recordSafeFailureWithoutPassword()
        return genericAuthenticationFailure()

    requireApplicableMfaAndRiskChecks()
    return issueSessionWithinPolicy()
```

This is **conceptual pseudocode illustrating principles**, not a complete implementation. A production API must also address concurrency when updating credentials, login sessions, CSRF for web apps, session/account management, resistance to online guessing, KDF resource limits, and transport encryption. Never invent a hashing algorithm or write custom password handling functions instead of using a security-reviewed library.

### 5.3. Places Where Passwords Can Be Accidentally Exposed

Even when the database stores only hashes, passwords can still appear in **HTTP request logs, traces, error monitoring tools, telemetry, memory dumps, emails, screenshots, or support messages**. Logs must be controlled, access restricted, retention limited, and secret fields stripped from observability systems.

If an application uses an IdP/SSO, let the **dedicated IdP authenticate the password**; the application does not need to collect or store user passwords just to trust a login outcome. Avoid asking users to re-enter their IdP password on an application page that is not an approved authentication channel.

## 6. Daily Authentication: Passwords Are Only One Layer

Attackers can try common passwords, use passwords from prior leaks (*credential stuffing*), or trick users into entering secrets on fake pages. Systems require defense in depth rather than expecting a single length rule to suffice.

### Key Controls

1. **Channel protection:** use TLS; never send passwords over unprotected HTTP.
2. **Attempt throttling:** rate limiting, anomaly monitoring, and anti-automation controls, while avoiding easily abused denial-of-service points.
3. **MFA or phishing-resistant authentication:** apply stronger methods for sensitive resources, especially administrative and IdP accounts.
4. **Appropriate sign-in responses:** limit disclosing whether an account exists via public messages and easily exploitable processing differences.
5. **Session management:** sessions/tokens with appropriate TTL, bindings, and revocation mechanisms; sign-out is not merely removing a UI button.
6. **Risk monitoring:** detect anomalous sign-ins, untrusted devices, multi-account attempts, or signs of takeover.

**MFA does not replace authorization.** A user signing in with both a correct password and valid MFA may still access only the resources, actions, and scopes permitted by RBAC/ABAC.

### Why Consider Passkeys?

Passkeys based on public-key cryptography can help users **avoid entering a shared secret into websites**, thereby reducing password exposure risk and better defending against certain types of phishing. Organizations still need to manage the lifecycle of **authenticators, recovery methods, account identifiers, sessions, and application permissions**. Deploying passkeys does not automatically resolve lingering permissions for a Leaver.

## 7. Distinguishing Password Change, Reset, and Identity Recovery

Three operations are easily lumped together as "changing a password" yet carry different security requirements:

| Scenario | What Does the Requester Know? | Verification Method | Special Risks |
| --- | --- | --- | --- |
| **Change password** | Usually has a valid session and may know the current password | Re-authenticate or check appropriate assurance level before the sensitive action | A hijacked session could change the password to lock out the true owner |
| **Forgot password / reset** | May not remember the current password | Separate recovery workflow, single-use token, and subject verification | Compromised email/phone can become an account takeover path |
| **Account recovery** | May have lost both password and MFA or device | Stronger identity verification, controlled support, evidence per policy | Weak support channels bypass all MFA controls |
| **Administrative reset** | Support team has a verified request | Action authorization, approval, audit logging; user sets the new secret themselves | Administrators know or retain users' long-term passwords |

**Never send back the old password in plaintext.** A system storing verifiers properly does not need—and should not have the ability—to read back a user's password. When a user forgets it, the system must help them **set a new secret after verifying the right person**.

### 7.1. Secure Forgot-Password Workflow

A common flow:

1. The user requests a reset through an official authentication channel.
2. The system generates a recovery token from a **cryptographically secure random source**, scoped strictly to the specific account and purpose, with a short policy-defined expiration.
3. The system sends the notification to the registered recovery channel; public responses should not clearly reveal whether the account exists.
4. The user presents the token and completes additional verification steps if risk level requires.
5. The system **atomically consumes the token**, sets the new password's verifier, and invalidates other reset tokens per policy.
6. The system evaluates terminating active sessions/refresh tokens, sends a security notification to an appropriate contact channel, and logs an audit record **without passwords or tokens**.

Recovery tokens should generally be stored as hashes or an equivalent protected verifier, rather than plaintext that could be abused if the database is leaked. Avoid letting tokens appear in logs, analytics tools, shared URLs, or unintended third parties.

### 7.2. Recovery Must Not Undermine MFA

Suppose a production admin account uses a passkey or phishing-resistant security key, but the support team only needs a self-reported phone number to reset the password and disable MFA. In that case, an attacker can target the support workflow instead of attacking the strong authentication method.

**Recovery assurance must be commensurate with access assurance**, with identity verification, privileged action controls, procedures for lost devices, and post-recovery alerts. Merely possessing an email address or answering easily discoverable personal questions should not be treated as sufficient sole proof for high-risk accounts.

### 7.3. Should Changing a Password Sign Out All Devices?

There is no single default behavior suited to every application. When a user proactively changes their password in a trusted session, policy may allow managing sessions by choice or risk level. When there are signs of **account compromise**, consider revoking active sessions/refresh tokens, requiring re-authentication and MFA, and assessing whether the attacker altered recovery methods or granted additional permissions.

Key point: **updating a password hash does not automatically invalidate already issued access tokens or application sessions.** This must be enforced by the session/token management mechanisms of the IdP and each application.

## 8. When Password Compromise Is Suspected: Risk-Based Response

A password should be considered for replacement or invalidation when there are signs of exposure, for example:

- The user entered the password on a phishing site or reported sharing it by mistake.
- A leaked-credential detection tool finds the password in corroborated breach data.
- There are signs of credential stuffing, logins from anomalous contexts, or account takeover.
- An initial, default, or shared password was disclosed.
- A former administrator knew the account's credential, or unauthorized access to a secret store is suspected.

A response workflow can include:

1. **Determine scope:** which accounts, which systems, which secrets, and the confidence level of the signal.
2. **Contain risky access:** temporarily lock or block logins based on risk, especially for privileged accounts.
3. **Replace/reset the secret via a trusted channel:** verify the true account owner and recovery methods.
4. **Handle sessions, tokens, MFA, and recovery methods:** if takeover is suspected, review all paths that maintain access.
5. **Audit actions after the suspected exposure time:** new permissions, issued tokens, configuration changes, data exports, and related traces.
6. **Record evidence, notify, and remediate root cause:** improve policies, training, detection, or tool configuration.

Do not just change the password and declare the account safe. If an attacker created a **personal API token**, added an MFA method they control, or granted direct permissions inside an application, changing the password does not close those access paths.

## 9. Password Lifecycle in Joiner–Mover–Leaver

### 9.1. Joiner — Setting Up the First Secret for the Right Person

**Scenario:** HRIS confirms a new employee starting on December 1. IAM pre-provisions the IdP account and sends a password/MFA enrollment invitation over an approved channel. The workflow must correlate on a stable identity ID, verify the recipient, avoid default passwords for an entire cohort, and prevent access to sensitive resources before the start date.

For SSO-enabled applications, target accounts can be provisioned via SCIM/API; users **do not need to automatically receive an extra local password** if the application supports federated login. This reduces the number of secrets users must maintain and simplifies Leaver offboarding later.

### 9.2. Mover — Permissions Change, Passwords Do Not Necessarily Change

When an employee transfers departments, the most important task is **removing old permissions and granting new ones** according to RBAC/ABAC, especially when **Separation of Duties (SoD)** conflicts arise. Changing roles **does not inherently require changing the password** unless there is evidence affecting credential trustworthiness.

However, if the user previously knew **shared passwords**, held technical keys, or possessed administrative secrets of the former team, those credentials must be reviewed and rotated. Removing an IdP group must not be treated as sufficient if a shared service password still unlocks the old system.

### 9.3. Leaver — Blocking Sign-In and Revoking Independent Access Paths

When employment ends, IAM must rely on an authoritative event and `effectiveAt` to:

1. **Disable the account or sign-in method** in the IdP/directory per policy, preventing new authentication.
2. **Revoke application permissions** via groups, roles, SCIM/API, or appropriate local workflows.
3. **Handle sessions and refresh/access tokens** according to platform capabilities, without assuming locking the password terminates every session.
4. **Review other secrets** the departing user knew or managed: shared passwords, admin keys, API keys, CI/CD secrets.
5. **Reconcile actual target state** and record revocation evidence, alerting on targets not yet completed.

**Do not simply change the departing user's password while leaving the account enabled.** Doing so can miss active sessions, local accounts, or recovery paths. At the same time, hastily deleting an account can sever links to business data or audit trails that must be retained; disabling and archiving must follow appropriate policy.

### 9.4. Rehire and Status Changes

If a former employee returns, verify their identity and new relationship properly. The organization may restore or issue a new account per policy, but **must establish compliant authentication methods and recompute permissions for the current role**. Never automatically reactivate old passwords, privileged roles, or sessions from a prior tenure simply because the username matches.

## 10. SSO, SCIM, and Multiple Password Stores

A person can use many applications while remembering only one IdP password thanks to **SSO**. However, **SSO does not mean every application shares the same password database**:

| Model | Password Management | Password Lifecycle Impact |
| --- | --- | --- |
| Application using SSO via IdP | IdP performs primary authentication; app trusts the result via federation protocol | Password change/reset occurs mainly at the IdP; app sessions and roles must still be managed |
| Application with local accounts | Application maintains its own password/verifier store | Needs separate change/reset/disable policy or migration to SSO |
| Application provisioned via SCIM | SCIM syncs users and attributes/permissions per target capability | SCIM does not inherently change passwords across all targets or revoke all sessions |
| Emergency (*break-glass*) account | Has special credentials and protection procedures for when primary services fail | Must be strongly protected, monitored, and tested; never used as a routine shortcut |

In a well-designed architecture, **applications relying on an IdP for authentication do not need to know the user's IdP password**. When an employee leaves the organization, disabling the user at the IdP blocks new SSO logins but does not guarantee every application has ended its sessions, especially if an application retains a local login mechanism or separate API tokens.

## 11. Passwords and Secrets of Service Accounts

Service accounts, workload identities, and applications typically use **API keys, client secrets, certificates, or tokens** rather than interactive username/password entry. They share a similar credential lifecycle in terms of issuance, storage, usage, rotation, compromise detection, and revocation, but **the employee forgot-password workflow cannot be copied directly onto machine identities**.

A machine identity governance design should include:

| Attribute | Principle |
| --- | --- |
| **Owner** | Has an accountable team or owner, not solely dependent on the original creator |
| **Purpose / environment** | Clear purpose, application, and dev/test/prod environment |
| **Least privilege** | Narrow, resource-scoped API permissions; separate credentials across environments |
| **Secure storage** | Use a secret manager, vault, or supported workload identity mechanism; never commit secrets to source code |
| **Rotation / expiry** | Has an expiration and replacement workflow prior to expiry, verifying cutover to the new credential |
| **Incident response** | Revoke or rotate immediately upon compromise risk; assess dependent services |
| **Decommission** | Revoke credentials and roles when the workload is no longer in use |

### Example of Zero-Downtime Secret Rotation

Suppose the `order-sync` service uses a client secret to call a reporting API. If the target system temporarily supports two valid secrets, the workflow can:

1. Issue a new secret in the vault with the same restricted permissions as the old secret.
2. Update the service to use the new version via a secret-protected deployment channel.
3. Verify the service authenticates and completes tasks normally with the new secret.
4. Revoke the old secret within the approved cutover window.
5. Verify no requests are still using the old secret and record evidence.

Not every system allows two active credentials in parallel; when unsupported, a dedicated schedule and cutover strategy are needed. **The new secret working does not mean the old secret has been revoked.**

When an employee who owns an integration leaves, do not automatically delete every service account if the service is still needed. Instead, transfer ownership, review permissions, rotate any secrets that person could have known, and complete Leaver offboarding for the **departing employee's personal access**.

## 12. Events, States, and Auditing in the Password Lifecycle

An IAM system should log **authentication and credential management events**, not the passwords themselves. Example:

```yaml
eventId: cred-event-2041
identityId: iam-user-0742
accountId: idp-user-310
eventType: PASSWORD_RESET_COMPLETED
occurredAt: "2026-11-23T03:00:00Z"
initiatedBy: self-service-recovery
policyVersion: pwd-policy-v4
credentialVersion: 8
result: SUCCESS
sessionReviewRequired: true
correlationId: recovery-74df
```

The fields above are an **illustrative schema**, not a mandatory standard of any IAM product. Logs can include event type, identity ID, verification method, processing system, timestamp, policy, and outcome. **Never store old/new passwords, recovery tokens, security answers, or API secrets.**

### Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| On-time Joiner enrollment completion rate | Detects accounts that exist without a valid sign-in method |
| Weak/compromised password rejection rate at setup | Verifies effectiveness of policy blocking unsafe secrets |
| Failed login, rate-limited, and stuffing signal rates | Detects attacks and login friction needing tuning |
| Recovery success rate and support request rate | Evaluates security and usability of the recovery workflow |
| Time from compromise detection to credential revocation | Measures effectiveness of response to takeover risk |
| Rate of sessions/tokens handled per policy after reset/Leaver | Detects gaps between password changes and access termination |
| Unowned or overdue machine credentials | Detects lingering technical secrets |
| Rate of Leaver accounts still authenticating after effective time | Tracks critical discrepancies requiring investigation |

Do not measure only **how many times users are forced to change passwords**: frequent changes may reflect a high-friction policy rather than strong security. Risk levels, safe recovery rates, exposure incidents, and effectiveness in blocking unauthorized access should be evaluated together.

## 13. End-to-End Scenario: Password Changed, Yet Risk Remains

Suppose a customer support employee works through IdP/SSO, CRM, VPN, and an internal reporting tool.

| Milestone | Event | Verifiable IAM Outcome |
| --- | --- | --- |
| **Joiner — Day 1** | Employee verifies identity and sets password/MFA | Account is bound to the right identity ID; no initial password exposure; permissions granted per role |
| **During employment** | User reports entering password on a fake page | Secret changed via trusted channel; sessions/tokens, MFA, and anomalous activity reviewed |
| **Mover — transfers to analytics team** | CRM role is no longer valid; new reporting permissions granted | Old CRM role removed, new permissions granted; no default forced password change without an authentication reason |
| **Leaver — contract ends at 17:00** | HR emits authoritative event | IdP rejects new logins; app/VPN and sessions/tokens are handled and reconciled |
| **Post-Leaver** | Reporting service still uses an API key previously managed by this user | Ownership transferred and key rotated/revoked per risk; no personal permissions retained |

At the Mover milestone, changing only the password without removing CRM permissions leaves **excess privileges intact**. At the Leaver milestone, locking only the password at the IdP while a CRM session remains valid or the VPN retains a separate account means **Leaver offboarding is not proven complete**. Both examples show that the credential lifecycle must coordinate with the account, session, and entitlement lifecycles.

### Tests Needed in a Real System

1. Can new hires complete enrollment via a secure verification mechanism without receiving a shared default password?
2. Are long, password-manager-generated passwords accepted within reasonable bounds without silent truncation?
3. Are common or compromised passwords rejected according to policy?
4. Is the backend guaranteed not to log passwords in logs, traces, or support messages?
5. Do reset tokens expire, enforce single use, bind to the right account, and stay out of logs?
6. Can the reset or recovery workflow be abused to bypass MFA on privileged accounts?
7. After a password change due to suspected compromise, are sessions/tokens handled according to policy?
8. When an account is disabled, can a correct password still be used to create a new session?
9. When a Mover loses access to an application, is the entitlement revoked without mistakenly locking the entire account?
10. On Leaver, does the system detect local passwords, VPN accounts, and related machine credentials as well?

## 14. Self-Check Questions

**Question 1.** Why should the server store a dedicated password hash instead of plaintext or plain SHA-256?

**Answer:** Storing plaintext creates direct exposure risk, while fast hashing algorithms allow testing many passwords if data is stolen. Dedicated password hashing with a salt and appropriate cost increases the cost of offline guessing.

**Question 2.** An employee just transferred from Sales to Accounting. Should they be forced to change their password to remove Sales permissions?

**Answer:** No. Permissions must be adjusted via roles/entitlements, RBAC/ABAC policies, and target systems. Only change the password when there is a reason related to the authentication secret or risk policy.

**Question 3.** When a user forgets their password, should IT read the old password from the database and email it back?

**Answer:** No. The system should not be able to read back the old password. It must verify the requester and let them set a new password through a secure recovery workflow.

**Question 4.** If the password of a suspected-compromised account has been reset, is the attacker guaranteed to be signed out of every application?

**Answer:** Not necessarily. Sessions, refresh tokens, access tokens, MFA methods, API keys, and previously made permission changes must all be reviewed; changing a hash does not automatically revoke all of them.

**Question 5.** A service account continues running after its creator leaves the company. Should it be deleted immediately to complete Leaver offboarding?

**Answer:** A new owner and operational dependencies must be identified first, followed by rotating or revoking credentials/permissions according to risk. Do not leave old secrets indefinitely, but also do not arbitrarily disrupt a required service.

## Conclusion

**Password lifecycle** is the secure governance of an authentication secret from initialization through change, recovery, or invalidation. A sound IAM design verifies the right person at Joiner, protects passwords with sensible policies and dedicated password hashing, provides MFA and secure recovery, responds to compromise signals, adjusts permissions for Movers, and blocks all necessary access paths at Leaver. **Passwords, accounts, sessions, and entitlements are related but distinct objects**: completing an operation on a password does not mean all permissions have been revoked. Only combining IdP, SSO, RBAC/ABAC, SCIM, machine credential management, reconciliation, and auditing helps organizations reduce residual access across the entire identity lifecycle.
