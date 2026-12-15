# Password Policy in IAM Identity Lifecycle Management

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **password policy** and distinguish password checks from identity proofing, authentication, authorization, and account lifecycle.
2. Design password requirements focused on **length, blocking common/compromised passwords, usability, and login attempt throttling**, rather than merely forcing users to add special characters.
3. Describe how a verifier processes, stores, and verifies passwords securely; understand why plaintext storage or ordinary fast hashes must not be used.
4. Apply policy during **Joiner**, **Mover**, **Leaver**, reset/recovery, rehire, and suspected account compromise scenarios.
5. Define the boundaries among IdP, SSO, SCIM, MFA, passkeys, password managers, RBAC/ABAC, and application-local accounts.
6. Distinguish human password policies from how **service accounts, workload identities, API keys, and machine-to-machine secrets** are managed.
7. Build operational controls, auditing, reconciliation, and metrics to reduce credential exposure and residual access.

## 1. What Is a Password Policy?

In **Identity and Access Management (IAM)**, a **password policy** is the set of requirements and controls governing how passwords are created, used, protected, changed, reset, and retired for accounts within a defined scope.

A policy typically has two parts:

- **Rules for users:** how to choose a password, when it must be changed, how to manage it, and how to recover access when unable to sign in.
- **Rules for the authentication system:** how to verify and store password verifiers, detect weak/compromised passwords, throttle guessing attempts, handle sessions, and record audits.

A good policy does more than validate a password at registration. It must define what the system does **when a password is suspected of exposure, when a user changes roles, when an employee leaves, when a password is forgotten, and when an application is out of sync with the IdP**.

For example, employee Ha uses an IdP account to sign in to an internal application via SSO. The IdP's password policy governs Ha's password when signing in to the IdP. After sign-in, whether Ha is allowed to view financial reports is still determined by the application's **authorization policy**, not by how long her password is.

### 1.1. Distinguishing Control Layers

| Layer | Question | Example |
|---|---|---|
| **Identity proofing** | Is the person enrolling truly the claimed identity? | Verifying HR records during Joiner |
| **Authentication** | Does the party signing in control a valid authentication method? | Password, passkey, MFA |
| **Password policy** | How are passwords created, checked, stored, changed, and revoked? | Blocking compromised passwords, rate limiting |
| **Authorization** | What is the authenticated account allowed to do? | RBAC/ABAC, entitlements, resource scope |
| **Lifecycle management** | When should an account be created, maintained, changed, or disabled? | Joiner–Mover–Leaver |
| **Session management** | How do post-authentication sessions remain valid, expire, or get revoked? | Session cookies, refresh tokens, sign-out |

Someone entering the correct password **does not prove** initial identity proofing was sufficient. An account with a strong password **does not automatically receive** administrative permissions. During Leaver, locking the account and revoking sessions matter more than merely changing the password.

### 1.2. Accounts May Not Use Passwords

Not every account needs a password:

- **Passkeys** use public-key mechanisms; users can unlock the credential with a local PIN or biometrics.
- **Federated SSO** allows applications to rely on an IdP without storing separate application passwords.
- **Workload identities** can use certificates, managed identities, or OIDC federation to obtain short-lived tokens.
- **Legacy service accounts** may still use passwords or client secrets and require separate policies.

Therefore, in IAM design, a password policy must specify **which account types and authentication methods fall within scope**, rather than applying all human password rules to passkeys or API tokens.

## 2. Threats a Password Policy Must Mitigate

| Threat | Scenario | Primary Controls |
|---|---|---|
| **Password guessing** | Guessing many passwords for one account | Unpredictable passwords, attempt limits, anomaly detection |
| **Password spraying** | Trying a few common passwords across many accounts | Common-password blocklist, IP/device/campaign monitoring, and controlled rate limiting |
| **Credential stuffing** | Using email/password pairs leaked from another service to sign in | Encourage unique passwords, breached-password blocklist, MFA/passkeys, risk monitoring |
| **Phishing** | Fake page capturing passwords or OTP codes | Phishing-resistant MFA where appropriate, passkeys, training, session protection |
| **Offline cracking** | Attacker obtains the password hash database | Dedicated salted hash, sufficiently strong parameters, database protection |
| **Shoulder surfing / exposure** | Someone sees the password while typed or finds it in documents | Password manager, secure UI, no logging, secret storage policy |
| **Account recovery abuse** | Attacker hijacks the password reset channel | Verified recovery, single-use tokens, rate limiting, alerts |
| **Session/token theft** | Cookies or refresh tokens copied after login | Session security, TTL, revocation, device and app protection |
| **Legacy/shared account** | Multiple people know the same password | Individual accounts, PAM, secret rotation, reducing/eliminating shared accounts |
| **Policy bypass** | An application has a weaker local login than the IdP | Inventory authentication paths, reconcile, and eliminate bypasses |

Policy cannot eliminate every risk. A very long password can still be phished; good hashing does not help if a user enters their password into a fake page. Hence **defense in depth** is required: password policy, MFA/passkeys, monitoring, session management, authorization, and lifecycle controls.

## 3. Modern Password Policy Design Principles

### 3.1. Prioritize Length and the Ability to Choose Unpredictable Passwords

A short password with special characters following a predictable pattern is not necessarily safer than a long, uncommon passphrase. Policy should:

1. Set a **minimum length** aligned with the assurance standard the organization applies and with/without-MFA scenarios.
2. Allow **long passwords**, supporting passphrases and password managers.
3. Not cap passwords at overly short lengths or silently truncate characters.
4. Accept spaces and supported characters; clearly define how the system handles Unicode.
5. Check new passwords against lists of overly common, predictable, or compromised passwords.
6. Avoid rigid composition checks—such as requiring uppercase, lowercase, digits, and special characters simultaneously—if those constraints only encourage predictable patterns.

For example, a password like `Welcome2026!` satisfies all four character classes yet is easily predictable. A long string randomly generated by a password manager or a long, uncommon, unique passphrase is usually more appropriate.

**There is no single fixed length threshold right for every service.** Policy must be calibrated to current standards/guidance chosen by the organization, risk level, MFA deployment capability, and system capacity. Numbers in the sample configuration below are illustrative examples, not default mandates for every organization.

### 3.2. Do Not Force Mechanical Periodic Password Changes

Requirements like "change every 30/60/90 days" can lead to choosing predictable passwords, incrementing a single character, or writing passwords in unsafe places. For ordinary user passwords, modern practices generally **discourage forcing periodic rotation without signs of compromise**, focusing instead on login protection and changing when warranted.

Valid situations to force a credential change or invalidation:

- Evidence that the password was exposed or appears in a compromised credential list.
- Account shows signs of takeover, phishing, or high-risk sign-in.
- Reset via a recovery workflow.
- Temporary Joiner credential reaching the stage where the user must set their own password.
- Shared password/service credential where someone who knew it leaves the managed scope, per secret rotation procedures.
- Explicit requirements from mandatory standards/regulations applying to a specific system.

**Do not apply interactive user rules indiscriminately to every service secret.** For machine-to-machine secrets, frequent or automated rotation may be necessary because distribution and usage risks differ.

### 3.3. Do Not Apply Password Rules That Undermine Safe Usability

A password policy should allow:

- Pasting passwords from a password manager and autofill functionality.
- Using long randomly generated strings.
- Controlled "show/hide password" toggles to reduce input errors.
- Clear messages regarding length, blocked passwords, or unmet policy criteria, without exposing sensitive data.
- Using languages and characters users can type, with a consistent Unicode handling policy.

Do not prohibit paste or restrict users to a few ASCII characters without an actual compatibility reason. Such restrictions push users toward simpler, easier-to-remember passwords that are easier to guess.

### 3.4. Block Common or Compromised Passwords

When setting or changing a password, the verifier can check the candidate password against:

- Common and easily guessed password lists.
- Lists of passwords known to have been breached.
- Passwords containing obvious patterns of username, organization name, or service name if policy deems them predictable.
- Sets of passwords incompatible with organizational assurance requirements.

The workflow must **protect the candidate value**. Do not send plaintext passwords to an untrusted checking service. If using external data sources, evaluate privacy-preserving mechanisms, lookup methods, transport, and logging. Never put candidate passwords into telemetry or support tickets.

A "not in blocklist" result **does not prove a password is strong enough in all cases**; it is only an additional control.

## 4. Login Attempt Throttling and Mitigating Credential Attacks

### 4.1. Rate Limiting Is a Verifier-Side Requirement

The authentication system should prevent attackers from trying passwords without limit. Controls can combine:

- Limiting failed attempts within a time window or via an appropriate strategy.
- Progressive delays, additional challenges, or temporary conditional blocks on risk signals.
- Detecting password spraying across many users, IPs, ASNs, devices, or applications.
- Detecting anomalous logins from unfamiliar locations/contexts.
- Separate rate limits for login, reset, code verification, and recovery endpoints.
- Safe recovery mechanisms for users locked out by mistake.

**Permanently locking accounts after just a few wrong attempts is not always a good design**: attackers can deliberately lock out large numbers of employees via password spraying. Combine controls by account, source, device, behavior, and service sensitivity.

### 4.2. Preventing Account Enumeration

If login or reset endpoints return overly distinct errors between "account does not exist" and "wrong password," attackers can enumerate valid accounts.

Public messages can use a consistent template, for example:

> "Sign-in information is invalid or the request could not be completed. Please try again as instructed."

For reset, it can state "If a matching account exists, instructions will be sent through the registered channel." Internal systems still log exact reason codes for auditing, without revealing account existence probability via predictable responses or timing.

### 4.3. MFA and Phishing Resistance

MFA adds an authentication factor beyond the password; **MFA does not make a predictable password harmless**. Some forms of MFA, such as OTP codes, can still be phished or abused through push fatigue.

For high-risk accounts, organizations should prioritize **phishing-resistant methods** where feasible, such as passkeys/WebAuthn/FIDO2 based on public-key cryptography. MFA enrollment and recovery must be protected as strictly as sign-in, since attackers may target the recovery channel instead of the primary password.

## 5. How Must the Server Protect Passwords?

A password policy is not just validation text shown on a form. If a system stores passwords in plaintext or uses overly fast hashes, checking "password is long enough" does not protect users after a database breach.

### 5.1. Dedicated Password Hashing and Unique Salts

The password verifier should store the output of a **purpose-built, computationally expensive password hashing algorithm** such as Argon2id, scrypt, bcrypt, or PBKDF2 within ranges and configurations approved by standards/platforms. Choose the algorithm and parameters based on security needs, performance, and operability; review periodically as hardware and threats evolve.

Principles:

- **Never store plaintext passwords** or raw passwords in logs, message queues, or unnecessary backups.
- Use a **unique random salt per password** according to algorithm requirements.
- Store metadata on algorithm/parameters and version to enable upgrades.
- Use vetted security libraries rather than writing custom hashing mechanisms.
- Do not directly use fast hashes like SHA-256/MD5 as a complete password storage scheme.
- Do not confuse password hashing with two-way encryption; applications normally do not need to decrypt original passwords.
- If using an additional **pepper**, protect it separately via a secret/key management system and design appropriate recovery/rotation procedures.

An **illustrative** representation example:

```json
{
  "accountId": "USR-4821",
  "passwordVerifier": {
    "algorithm": "argon2id",
    "parametersVersion": "password-kdf-v3",
    "encodedHash": "<PHC-encoded-hash>",
    "createdAt": "2026-11-23T01:00:00Z"
  }
}
```

The data above is not a real password hash. In a real system, an appropriate PHC string can encode parameters, salt, and hash output. Do not place real hash values in public documentation or application logs; hashes remain sensitive data because they are vulnerable to offline guessing attacks.

### 5.2. Common Mistakes in Verifier Design

| Mistake | Why It Is Risky | Appropriate Approach |
|---|---|---|
| Storing plaintext or encrypting to "resend old password" | Exposes real passwords upon system compromise | Salted password hash; reset instead of resending |
| Hashing with SHA-256 without a KDF | Too fast against offline guessing attacks | Properly configured password hashing KDF |
| Shared salt across all users | Weakens verifier separation | Unique salt per algorithm |
| Silently truncating passwords at a fixed length | Users believe long passwords are fully protected | Appropriate maximum limit, transparent rejection |
| Comparing or logging sensitive details | Increases leak risk via logs/errors | Restrict logging, use library-provided comparison functions |
| Hand-rolling a "password encryption algorithm" | Prone to design and implementation flaws | Use vetted tools/libraries |
| Hash parameters never updated | Offline guessing cost drops over time | Benchmark and plan parameter upgrades |
| Passwords sent over unencrypted HTTP | Can be eavesdropped in transit | Valid TLS, secure transport and session configuration |

### 5.3. Unicode and Length Limits

Length may be counted in **characters, code points, or bytes**, depending on framework and policy. Passwords with Vietnamese diacritics, emojis, or combining Unicode characters can have multiple representations; inconsistent handling between frontend and backend can cause hard-to-diagnose login failures.

Consistently define accepted character policies, normalization (if any), input length limits, and how input is passed to the KDF. Do not arbitrarily normalize in ways that collapse distinct passwords into the same value without evaluation. With bcrypt, pay special attention to byte-level input limits in many implementations to avoid silent truncation.

**Users do not need to understand password storage algorithms**, but must be assured that the password they set is processed completely according to the published policy.

## 6. Password Policy During Joiner

During the **Joiner** stage, the organization receives new-hire data from the HRIS/contractor management system, verifies identity, creates or correlates the account, and lets the user set up appropriate sign-in methods.

### 6.1. Do Not Email Fixed Default Passwords

Risky practices:

- Giving every new hire the same password like `Welcome@123`.
- Sending plaintext passwords via uncontrolled email or chat.
- Basing passwords on date of birth, employee ID, or username.
- Allowing production logins before completing identity proofing and activation conditions.

A better approach is sending a **credential setup invitation or a short-lived, single-use activation link** over an ownership-verified channel with appropriate expiration and verification conditions. The user creates their own password/passkey, enrolls MFA per policy, and receives baseline permissions once Joiner conditions are met.

### 6.2. Illustrative Joiner Flow

```mermaid
sequenceDiagram
    participant HR as HRIS / HR Source
    participant IAM as IAM / IGA
    participant IDP as IdP
    participant U as New Hire
    participant APP as Target App
    participant AUD as Audit

    HR->>IAM: Joiner + personId + effectiveDate
    IAM->>IAM: Proofing, identity-account correlation
    IAM->>IDP: Pre-provision account per policy
    IDP-->>IAM: Account ID / state
    IAM->>U: Send activation invite via approved channel
    U->>IDP: Verify and set password/passkey, enroll MFA
    IDP->>IDP: Check password policy and account status
    IAM->>APP: Provision account/permissions when eligible
    APP-->>IAM: Provisioning outcome
    IAM->>AUD: Readback account, MFA, and permissions
```

Not every organization uses passwords: onboarding can start with passkeys. And not every step activates immediately upon an HR event; many enterprises **pre-provision without enabling sign-in** until the start date.

### 6.3. Temporary Passwords When Legacy Systems Require Them

Some legacy systems do not support activation links or passwordless onboarding. If issuing a temporary password is unavoidable:

1. Generate a sufficiently random password using a secure mechanism, not a predictable pattern.
2. Deliver via a controlled, recipient-verified channel with minimal retention.
3. Limit validity and permissions, enforcing a policy-compliant change on first login.
4. Never reuse a temporary password across multiple accounts.
5. Monitor activation; if expired, invalidate the temporary credential and handle via support.
6. Do not grant sensitive permissions before proofing, MFA/step-up, and approvals are complete.

A "default password" should never become a long-term shared password for a group of users.

## 7. Password Policy During Mover, Leaver, and Rehire

### 7.1. Mover: Changing Permissions Does Not Mean Forcing a Password Change

When an employee transfers from Sales to Finance, IAM typically needs to recompute **roles, groups, and entitlements** per RBAC/ABAC. A normal department transfer **does not automatically trigger a password change** unless there is a risk event or a special credential scope change.

Assess:

- Are old permissions and groups still appropriate?
- Is there a separate administrative account, or does a new app require strong MFA/step-up?
- Did the user know shared passwords of the old team?
- Are there secrets, SSH keys, API tokens, or machine-to-machine passwords that must be rotated upon role change?
- Do active sessions still retain old permissions after the Mover event?

For example, moving out of a production admin team may require **rotating shared secrets and revoking PAM access**, rather than merely forcing a password change on a standard IdP account.

### 7.2. Leaver: Disabling and Revoking Matter More Than Just Changing Passwords

When the HRIS/authoritative source confirms a Leaver, IAM must block access paths on time. **Resetting the password alone is not complete Leaver offboarding**, because the account may still authenticate via sessions, tokens, certificates, app passwords, or passwordless methods.

Tasks can include:

- Disabling the IdP account and necessary local/application accounts.
- Revoking group memberships, roles, entitlements, or PAM access.
- Revoking sessions, refresh tokens, and credentials where supported by systems.
- Revoking personal access tokens, API keys, SSH keys, certificates, or shared passwords known by the departing user.
- Verifying both SSO-enabled applications and local login paths.
- Reconciling actual target states and resolving exceptions within SLA.
- Preserving data, ownership, and audit records per policy; never reactivating an old account merely for handover convenience.

An already issued access token may live until expiration if an application checks signatures locally without querying revocation. Understand each API/IdP's limits and apply suitable controls.

### 7.3. Rehire: Do Not Unconditionally Reuse Old Credentials

When an employee returns, HR may reuse the old personnel record or issue a new contract. IAM must verify identity correlation, proofing, and valid permissions; if the old account was kept disabled, re-enabling it **should not automatically retain all old groups and credentials**.

A sound workflow will:

1. Confirm the latest Joiner/rehire status from an authoritative source.
2. Reconcile the old account, data retention purpose, and retention requirements.
3. Renew credentials/enrollment via the corresponding secure workflow.
4. Recompute roles and entitlements based on the new duties.
5. Verify old sessions/tokens are not restored.
6. Audit the decision to restore or create a new account.

## 8. Password Reset and Account Recovery

Password reset is one of the most heavily attacked areas of IAM because it can **replace proof of a password the attacker does not know**. Therefore it must be tightly designed from request initiation to completion.

### 8.1. Secure Reset Steps

1. User initiates reset through an official channel.
2. System returns a neutral response to avoid disclosing which accounts exist.
3. Apply rate limiting and endpoint abuse protection.
4. Verify the requester via a registered recovery method with risk-appropriate assurance.
5. Issue a **short-lived, random, single-use** reset token/challenge bound to the account and purpose.
6. User sets a new password; system enforces password policy checks.
7. Invalidate the reset token after use; consider revoking old sessions/tokens based on policy and risk.
8. Notify of the password change event on an appropriate contact channel and write an audit log.
9. If account takeover is suspected, escalate via security workflows rather than merely reporting a successful reset.

In production implementations, reset tokens must be protected in storage and transit; URLs containing tokens can leak via referrers or logs if mishandled. Keep real tokens out of analytics and avoid multi-use links.

### 8.2. Recovery State Model

```mermaid
flowchart TD
    A["Reset request"]
    B["Abuse controls, neutral response"]
    C{"Recovery proof sufficient?"}
    D["Generate single-use reset challenge/token"]
    E["User sets new password"]
    F{"New password satisfies policy?"}
    G["Store verifier, consume token"]
    H["Handle old sessions and notify"]
    I["Audit + verify"]
    X["Try another channel / secure support"]
    A --> B
    B --> C
    C -->|"Yes"| D
    C -->|"Not yet"| X
    D --> E
    E --> F
    F -->|"No"| E
    F -->|"Yes"| G
    G --> H
    H --> I
```

Illustrative model, not a mandatory reset protocol for a specific IdP.

### 8.3. Recovery Approaches That Should Not Be Relied On

- Using easily guessed security questions or public information such as date of birth, school name, or relatives' names.
- Relying solely on an unverified email or a contact channel that may have been compromised.
- Support staff reading out or resending the original password.
- Allowing admins to set new passwords without a ticket, authority, and audit trail.
- Allowing changing recovery methods and resetting the password in the same suspected-compromised session without step-up.
- Disabling MFA by default after a reset just to make sign-in easier.

If both password and MFA are lost, the organization needs **account recovery with commensurate proofing/authorization**, potentially via trained help desk staff, HR source confirmation, or enhanced verification workflows. Never turn "forgot password" into an exemption bypassing all controls.

### 8.4. Recovery Must Avoid Reactivating a Leaver

An account that is `DISABLED` due to Leaver must not be automatically re-enabled simply because the user still controls a recovery email or an old reset token. The workflow must check the **latest lifecycle state** before issuing a challenge and before executing a password change or account activation.

This is where account recovery connects directly to JML controls and deprovisioning.

## 9. How Do IdP, SSO, and SCIM Relate?

### 9.1. IdP Is the Password Policy Enforcement Point for Federated Sign-In

When applications use SSO, users normally enter their password (if used) at the **IdP**, not in each individual application. As a result:

- Length policies, blocklists, rate limits, and MFA can be more consistent.
- Applications do not need to store user passwords themselves.
- Account revocation can be more centralized.
- Passwords can be replaced with passkeys/strong authentication without modifying every application at once.

However, the IdP does not automatically govern every access path. Applications may still have **local passwords**, emergency logins, API keys, app passwords, or independent sessions. Inventory these paths so policy gaps do not arise.

### 9.2. SSO Does Not Equal Authorization

SAML/OIDC lets an application trust authentication from the IdP. An account that can sign in still requires proper **RBAC/ABAC** and account lifecycle management. If an application maintains local groups/roles, changing a password at the IdP **does not replace permission provisioning/deprovisioning**.

### 9.3. SCIM Helps Manage Accounts But Does Not Replace Password Policy

**SCIM 2.0** is commonly used to create, update, and disable `User` resources or manage `Group`s. The SCIM User schema includes password-related attributes, but **vendor support for password-setting operations, semantics, security conditions, and synchronization is not inherently identical**.

Notes:

- SCIM is not a sign-in or password-verification protocol at an application.
- An SSO-only application may not need a local password even when Users are provisioned via SCIM.
- Do not automatically push plaintext passwords over SCIM merely because an attribute exists in the schema.
- Do not expect an IdP password to automatically sync to every app via SCIM.
- For apps with mandatory local passwords, maintain a separate policy or a plan to retire local logins where feasible.
- `active=false` in SCIM represents that the User is no longer active as defined by the target; sessions/tokens/app-local access must still be checked.
- SCIM Group membership and User active state must be reconciled separately from password/credential state.

### 9.4. MFA/Passkeys and Passwordless

MFA and passwordless approaches can reduce dependence on passwords, especially for users at high risk of phishing. However:

- Passkeys rely on public-key cryptography, **distinct from hashed passwords**.
- A device-unlock PIN does not automatically become an application password.
- Managing passkeys requires controls for enrollment, recovery, lost devices, and credential revocation at Leaver.
- Privileged accounts and legacy applications may require transition policies.

Modern IAM policies therefore govern **authentication methods** more broadly, with passwords being one method rather than the entire authentication system.

## 10. RBAC/ABAC and Password Usage Conditions

A valid password proves the user passed **an authentication step**, not which data they are allowed to view or modify.

Illustrative policy example:

```text
ALLOW(subject, action, resource) WHEN
    subject.identityLifecycle == ACTIVE
    AND subject.accountStatus == ENABLED
    AND subject.authentication.isValid
    AND subject.authentication.meetsRequiredAssurance
    AND subject.hasRoleFor(action, resource)
    AND request.context.withinPolicy
```

This is pseudocode, not the configuration syntax of a specific IAM provider. RBAC decides based on roles/groups; ABAC evaluates subject, resource, action, and context attributes. A particularly sensitive permission may require **step-up authentication** even if the user already signed in with a valid password.

For example, a Finance employee does not gain wire-transfer approval authority merely by choosing a long password and using MFA. Approval still requires the appropriate role, approval workflow, SoD, and data scope.

### 10.1. Authentication Assurance Is an Input, Not an Entitlement

A token may carry information about the authentication method/strength. Applications should rely only on claims signed and verified by a trusted issuer, never accepting client-asserted headers such as `X-MFA: true`.

When a user Moves to a high-risk role, IAM may require a passkey/strong MFA or step-up for new permissions, **while also** revoking old permissions that are no longer appropriate.

## 11. Privileged Accounts and Service Accounts

### 11.1. Privileged Accounts

Accounts with administrative rights over infrastructure, cloud, databases, or IAM policies carry higher risk. Beyond baseline password policy, consider:

- Phishing-resistant MFA if supported by the platform.
- Separating regular accounts from privileged accounts where policy requires.
- PAM or **Just-in-Time (JIT)** mechanisms granting time-bound privileges.
- Administrative session controls, action auditing, and anomaly detection.
- Never sharing admin passwords among multiple people.
- Storing break-glass accounts under separately protected and tested procedures.
- Rotating or revoking credentials upon owner changes, detected exposure, or when someone holding admin privileges leaves the organization.

Merely requiring a "more complex" password while omitting MFA, session management, and PAM is insufficient for these accounts.

### 11.2. Service Accounts and Workload Identities

A **service account/workload identity** is a non-human identity. A CI/CD job, microservice, or batch worker cannot normally change its password periodically through an interactive UI like a human user.

Prioritize where feasible:

1. **Managed identities**, federation, mTLS, or short-lived runtime-bound credentials.
2. When legacy systems force password/client-secret usage, store them in a **secret manager/vault**, never hard-coded in Git, container images, or scripts.
3. Scope secret permissions by workload, environment, and owner.
4. Automate rotation/revocation under policies whose system impact has been assessed.
5. Monitor secrets for anomalous usage and unowned credentials.
6. Never use employee accounts to run long-lived background jobs.

Service account passwords should be governed as **machine secrets** with dedicated lifecycle, rotation, and auditing. Do not mechanically apply "user must change password at first login" rules to a workload with no interactive human sign-in.

### 11.3. Shared Accounts and Departing Secret Holders

If a legacy system cannot yet eliminate a shared account, when a Leaver or Mover leaves the team:

- Identify who else knows the secret and which systems use it.
- Rotate the credential during a safe window, planned to avoid outages.
- Block the departing person's other access paths.
- Record owner, inventory, usage logs, and approved exceptions.
- Build a roadmap to replace it with individual accounts or workload identities for accountability.

Changing a shared password without handling active tokens/sessions and copies of the credential can leave residual access.

## 12. Example of a Testable Password Policy

The following YAML is an **illustrative policy model**, not configuration syntax for a specific IdP or mandatory requirements of any standard. Organizations must set thresholds and algorithms according to applicable standards, risks, and products in use.

```yaml
policyId: corporate-human-password-v4
appliesTo:
  - human-interactive-accounts

passwordCreation:
  minimumLength: 15
  maximumLength: 128
  allowSpaces: true
  allowPasteAndAutofill: true
  rejectCommonOrCompromisedPasswords: true
  rejectPredictableContextualPatterns: true
  mandatoryCharacterClasses: false
  silentTruncationAllowed: false

passwordChange:
  periodicChangeWithoutRiskTrigger: false
  forceChangeOnConfirmedCompromise: true
  useOneTimeRecoveryChallenge: true
  preventUnverifiedRecovery: true

verification:
  useAdaptiveSaltedPasswordHash: true
  kdfConfigurationManagedSeparately: true
  rateLimitRepeatedFailures: true
  detectPasswordSpraying: true
  keepCredentialValuesOutOfLogs: true

additionalAuthentication:
  phishingResistantMfaForPrivilegedAccounts: true
  requireStepUpForHighRiskActions: true

lifecycle:
  prohibitActivationBeforeEligibility: true
  disableOnAuthorizedLeaverEvent: true
  revokeSupportedSessionsAndTokens: true
  verifyTargetStateAfterDisable: true

governance:
  ownerTeam: identity-security
  policyReview: periodic-and-on-change
  exceptionsRequireApprovalAndExpiry: true
```

**This is solely an example for learning decision structure**: an application might not support Unicode, maximum lengths, blocklists, or session revocation identically to the sample. Limits must be verified before deployment to avoid silent password truncation.

### 12.1. Example Logic When a User Sets a New Password

```text
function evaluateNewPassword(account, candidate, context):
    if account.lifecycleState in [LEAVER, TERMINATED]:
        return REJECT("ACCOUNT_NOT_ELIGIBLE")

    if not context.isAuthorizedForPasswordChange:
        return REJECT("UNVERIFIED_CHANGE_REQUEST")

    if passwordLength(candidate) < policy.minimumLength:
        return REJECT("TOO_SHORT")

    if passwordLength(candidate) > policy.maximumLength:
        return REJECT("TOO_LONG")

    if passwordAppearsInDisallowedBlocklist(candidate):
        return REJECT("COMMON_OR_COMPROMISED")

    if passwordContainsDisallowedPredictableContext(candidate, account):
        return REJECT("PREDICTABLE_PATTERN")

    return ACCEPT_FOR_SECURE_HASHING_AND_AUDIT
```

This is **pseudocode**: a real system must standardize length/Unicode counting, protect the reset channel, handle blocklist results securely, and store passwords with a KDF. "ACCEPT" does not mean the password will be logged or sent to target applications in plaintext.

### 12.2. Avoiding Conflicting Policy Rules

For example, a system sets `maximumLength=20` while instructing users to generate 32-character strings with a password manager; or allows passphrases with spaces in the UI while the backend silently trims and hashes a different version. Such conflicts cause login failures and sometimes push users toward weak passwords.

Test the entire journey **registration → sign-in → password change → reset → MFA/SSO → Leaver**, especially when legacy applications exist.

## 13. Enforcing Uniform Policy in a Multi-Application Environment

### 13.1. Inventory Sign-In Paths Before Changing Policy

First determine:

- Which applications already use IdP/SSO?
- Which applications still have local passwords, privileged accounts, or break-glass accounts?
- Do any applications issue independent API keys, app passwords, or PATs?
- Is password reset handled by the IdP or by the application?
- Which system stores and verifies passwords?
- Which flows support MFA/passkeys?
- On Leaver, how are permissions and credentials actually revoked?

A strong IdP policy may still leave a legacy system exposed if it retains weak local logins and default accounts.

### 13.2. Policy Changes Need Impact Control

When raising length requirements or adding blocklists:

1. Inventory incompatible systems or those with input limits.
2. Test with test accounts, long passphrases, Unicode, paste, and password managers.
3. Review recovery flows, account lockouts, and help-desk overload risk.
4. Roll out in observable cohorts, measuring failure/false-lockout rates.
5. Have a remediation plan for users unable to use the new method.
6. Never publish blocked password patterns in ways that help attackers guess.
7. Record policy version, owner, change rationale, and effective time.
8. Reconcile non-compliant accounts/applications post-rollout.

In particular, do not force everyone to change passwords on the same day solely because a policy version changed if no risk assessment and clear mandate justify it. One approach applies new rules to **passwords created/changed from the effective time**, while prioritizing accounts with risk signals.

### 13.3. Time-Bound Exception Governance

A legacy system might support only short passwords or lack SSO integration. Exceptions must document:

- Specific system name and account/scope.
- Technical reason, owner, and approver.
- Compensating controls: network isolation, PAM, MFA at a gateway, secret vault, monitoring.
- Expiration date and upgrade/retirement plan.
- Revocation procedure upon Leaver or incident.

Indefinite exceptions weaken the entire IAM system, especially if a legacy account can sign in directly to sensitive resources.

## 14. Auditing, Reconciliation, and Password Policy Metrics

### 14.1. What Should Audit Events Record?

**Illustrative** event example on password change:

```json
{
  "eventType": "PASSWORD_CHANGED",
  "identityId": "IDN-1042",
  "accountId": "USR-4821",
  "targetSystem": "CORPORATE_IDP",
  "changeMethod": "SELF_SERVICE_RECOVERY",
  "policyVersion": "corporate-human-password-v4",
  "decision": "ACCEPTED",
  "sessionHandling": "REVOCATION_REQUESTED",
  "correlationId": "IAM-RESET-6702",
  "occurredAt": "2026-11-23T02:00:00Z"
}
```

Never log old/new password values, recovery tokens, session cookies, or secrets into audit logs. For sensitive investigative details such as source address, device data, or risk signals, collect and retain them only with an approved purpose and appropriate access controls.

### 14.2. Metrics to Track

| Metric | Meaning |
|---|---|
| **Password reset rate** | Frequency of resets and signs of user friction |
| **Compromised password rejection rate** | Percentage of candidate passwords blocked by the blocklist |
| **Credential stuffing/spraying detections** | Capability to detect broad credential guessing |
| **Failed-login anomaly rate** | Unusual wrong-password events requiring analysis |
| **Account lockout false-positive rate** | Rate of legitimate users mistakenly locked out |
| **MFA/passkey adoption** | Adoption level of authentication stronger than password-only |
| **Legacy local-password coverage** | Systems/accounts still using passwords without centralized control |
| **Service secret ownership coverage** | Percentage of machine secrets with clear owners and lifecycles |
| **Credential revocation latency** | Time from revocation request until verified target state |
| **Leaver residual credential count** | Tokens, keys, sessions, or logins remaining valid out of policy |
| **Recovery escalation rate** | Percentage of resets escalated to enhanced verification/investigation |

Metrics should be evaluated by system group, account type, risk level, and telemetry coverage. Do not treat an increased number of password resets as "success" if legitimate users are repeatedly being locked out by mistake.

### 14.3. Post-Leaver and Post-Incident Reconciliation

A reconciliation workflow can:

1. Retrieve the list of Leaver identities from an authoritative source.
2. Enumerate related accounts and authentication methods from the IdP/applications.
3. Verify disabled/revoked status and allowed latency.
4. Detect tokens, API keys, shared passwords, or sessions with lingering access paths.
5. Create risk-based exceptions/tickets with owners and SLAs.
6. Execute or request revocation, rotate secrets, and re-verify at targets.
7. Close only after appropriate evidence exists, not merely when a `REQUESTED` command was issued.

## 15. Practice Scenario: Outdated Password Policy Creating Risk

**Context:** An enterprise has a policy of "at least 8 characters, mandatory uppercase/lowercase/number/special character, change every 60 days." The IdP has deployed MFA, but a legacy CRM still has local login. Many employees pick patterns like `Summer2026!` and increment the number each cycle. Some write passwords in spreadsheets. When employee Minh leaves, IT disables his IdP account, but the CRM retains a local password and a personal access token.

### 15.1. Analysis Questions

1. Why can a password satisfying all character classes still be very easy to guess?
2. What counterproductive behaviors can mandatory periodic rotation cause?
3. Why does enabling MFA on the IdP alone fail to protect the CRM's local login?
4. In what direction should password creation/verification policies change?
5. When Minh becomes a Leaver, what actions are needed beyond changing or locking the IdP password?
6. Should the same manual password-change rule apply to a cron service account?

### 15.2. Suggested Solutions

**Step 1 – Threat assessment.** `Summer2026!` looks complex but is a predictable pattern. Credential stuffing, spraying, and phishing attacks are not stopped merely by having four character classes.

**Step 2 – Improve password creation.** Prioritize reasonable length, password managers, unique passwords, common/compromised blocklists, paste/passphrase support, and eliminate unmotivated periodic rotation. Add rate limiting, monitoring, and phishing-resistant MFA where appropriate.

**Step 3 – Close the local login bypass.** Inventory the CRM application, integrate SSO if feasible, or enforce equivalent local credential policies, MFA/conditional access. Govern the CRM's separate password reset and account recovery flows.

**Step 4 – Complete Leaver offboarding.** Disable/revoke the CRM account, revoke the PAT, check sessions, app-local roles, and other credentials. Reconcile actual target state and log exceptions for systems lacking automation.

**Step 5 – Handle machine-to-machine.** For cron/service accounts, prefer managed identities or secret managers with controlled rotation; never use employee passwords, and never require manual human-style password entry for automation.

### 15.3. True/False Exercise

1. "A password containing uppercase, lowercase, digits, and special characters is definitely hard to guess."
2. "A good password policy should allow pasting from a password manager."
3. "A compromised password does not need to be changed or revoked if it is still long."
4. "Plaintext passwords should never be stored in databases or logs."
5. "Using plain SHA-256 directly is equivalent to a salted password hashing KDF."
6. "Not every user password needs forced periodic rotation if there is no risk evidence."
7. "Changing an IdP password means every app session and API key expires immediately."
8. "SCIM User `active=false` can help manage accounts but does not fully replace session/credential revocation."
9. "At Leaver, changing the password while keeping the account active is sufficient."
10. "Passkeys and password managers solve different problems."
11. "Legacy service accounts need dedicated owners, vaults, rotation, and least privilege."
12. "A longer password always lets an account bypass RBAC/ABAC."
13. "Password reset requires rate limiting and anti-enumeration protections."
14. "On rehire, all old credentials and entitlements can be restored without re-evaluation."
15. "Applications with local login must be reconciled because they can bypass IdP policies."

**Answers:** 1 False; 2 True; 3 False; 4 True; 5 False; 6 True; 7 False; 8 True; 9 False; 10 True; 11 True; 12 False; 13 True; 14 False; 15 True.

## 16. Principles to Remember

1. **Password policy governs credentials; it does not replace identity proofing, authorization, or account lifecycle.**
2. **Prioritize length, unique passwords, compromised blocklists, and safe usability**, not just mandatory character-class rules.
3. **Do not force periodic password changes without risk justification**; require changes or revocation on signs of compromise, reset, or mandatory mandates.
4. **Rate limiting, spraying/stuffing monitoring, MFA/passkeys, and secure recovery** are indispensable complementary layers.
5. **Verifiers must use dedicated password hashing with unique salts and appropriate parameters**, never storing plaintext or logging credentials.
6. **Joiners need credentials issued through secure channels after proofing/activation conditions**; avoid shared default passwords.
7. **Movers adjust RBAC/ABAC permissions without necessarily changing passwords**, but shared credentials and privileged accounts must be handled on responsibility shifts.
8. **Leavers must have accounts disabled and sessions/tokens/local logins/secrets revoked**, not merely have their IdP password changed.
9. **IdP/SSO/SCIM have distinct roles** and do not automatically block all legacy application access paths.
10. **Service accounts and workload identities have their own secret lifecycle**; prioritize federation/short-lived credentials and centralized management.
11. **Auditing and reconciliation with readback** prove credentials were handled per policy; exceptions require owners and expiration dates.

An appropriate password policy reduces the risk of credentials being guessed, reused, or stolen, while supporting consistent identity governance across **Joiner–Mover–Leaver**. When integrated with IdP, SSO, SCIM, MFA, RBAC/ABAC, and account deprovisioning, password policy becomes a verifiable protective layer rather than just a set of input validation rules.
