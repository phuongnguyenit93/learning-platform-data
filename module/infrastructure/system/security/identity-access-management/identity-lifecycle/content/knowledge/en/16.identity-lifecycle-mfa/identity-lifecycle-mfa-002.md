# Knowledge Factor in MFA: What Users Know and How to Manage It Safely

**Knowledge factor** is an authentication factor category based on **secret information that the principal knows**, commonly expressed as *something you know*. Typical examples include **passwords**, **passphrases**, and **PINs** in appropriate contexts. In **Multi-Factor Authentication (MFA)**, a knowledge factor can be combined with a factor from another category—such as a cryptographic authenticator the user possesses—to reduce the likelihood of an attacker logging in solely with exposed secret information.

However, **two secret questions do not create two MFA factors**, and **a password plus a separate PIN also do not automatically become MFA** if both are merely information to memorize. The quality of MFA depends on **factor types, authenticator independence, binding to the principal, phishing resistance, and the security of the recovery process**.

This lesson belongs to the **MFA** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, which covers IAM identity lifecycle management under the **Joiner–Mover–Leaver** model. During Joiner, users undergo identity proofing, account creation, and authentication method enrollment. During Mover, authentication policies and requirement levels may change according to role or privilege. During Leaver, accounts and access paths must be appropriately revoked, including issued sessions and tokens. Components such as **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** form the operational context for knowledge factors.

**Core point:** A knowledge factor is a way of proving account control, **not sufficient evidence to verify legal identity, nor an authorization decision**. One must distinguish **identity proofing**, **authentication**, and **authorization** across the entire IAM lifecycle.

## 1. Learning objectives

After this lesson, you will be able to:

1. Define the knowledge factor and distinguish it from the **possession factor** (*something you have*) and the **inherence factor** (*something you are*).
2. Recognize passwords, passphrases, PINs, and security questions; evaluate the role and limitations of each type.
3. Explain why **two steps requesting the same knowledge category** are not considered true MFA.
4. Describe a login flow involving a knowledge factor at an **IdP/SSO** and adding another factor when policy requires.
5. Analyze risks of phishing, credential stuffing, password spraying, password database leaks, and reset-process hijacking.
6. Present principles for choosing, transmitting, storing, verifying, and changing passwords without exposing secrets.
7. Connect authenticator lifecycle with **Joiner–Mover–Leaver**, service accounts, RBAC/ABAC, and session/token management.
8. Design error messages, support channels, and audit metrics that are both useful and avoid leaking sensitive data.

## 2. What is a knowledge factor and what does it prove?

Suppose a system has an account belonging to employee An. When An enters a password, the authentication system checks **whether the acting person supplies the exact secret bound to the account**. If the check succeeds, the system receives a signal of account control, yet cannot definitively conclude that the person typing the password is An: passwords can be stolen, shared, or tricked out of a user.

Concepts must be separated:

| Concept | Question to answer | Examples |
|---|---|---|
| **Identity proofing** | Who is the registrant and how trustworthy is the verification basis? | Identity verification during onboarding |
| **Identity/account** | Which account is the secret or authenticator bound to? | `personId=P-1042` mapped to an IdP account |
| **Knowledge factor** | Does the authenticating person know the registered secret? | Password or context-appropriate PIN |
| **MFA** | Is there evidence from more than one appropriate factor category? | Password + security key used via proper protocol |
| **Authorization** | What is the authenticated account permitted to do? | Reading reports per role and project |
| **Session/token** | After authentication, how is access maintained? | Session cookie, time-limited access token |

**Knowing the right password does not automatically permit access to every resource.** Applications must still enforce RBAC/ABAC at the business/API layer. Similarly, when a Leaver's account has been disabled, the fact that they still remember the password must never become a reason to allow login.

### 2.1. Authentication factor categories

| Category | Meaning | Examples | Points to note |
|---|---|---|---|
| **Knowledge** | Secret information the user knows | Password, passphrase, PIN | Can be guessed, reused, tricked into disclosure |
| **Possession** | Device or authenticator the user controls | Physical security key, private-key device, OTP-generating app | Must be protected against loss/theft, copying, or relay depending on mechanism |
| **Inherence** | Biometric characteristic of an individual | Fingerprint, face in permitted designs | Has error rates, privacy risks; often used to unlock an authenticator locally |

A one-time code **generated from a possessed authenticator** typically serves as possession evidence, even though the user must *read and enter the code*. Manually typing digits does not turn that code into a knowledge factor; **the origin and verification mechanism** determine the factor category.

## 3. Common types of knowledge factors

### 3.1. Password

A password is a secret string memorized by the user or stored in a **password manager**. It is typically checked by an IdP or appropriate authentication service.

Advantages are ease of deployment and broad system support. Limitations are that users may reuse passwords across services, be tricked into entering them on fake pages, have them captured by keyloggers, or have them exposed via stolen data.

**A password manager does not make a password "no longer a knowledge factor"** in the system's authentication classification; it helps users generate and use long, unique secrets without memorizing all of them. However, the security of the manager, device, and recovery process still needs evaluation.

### 3.2. Passphrase

A passphrase is a type of password that may consist of multiple words or a long phrase. When chosen from a sufficiently random source without using predictable phrases, a passphrase can provide **good length** and be easier for some users to type.

**Length does not automatically guarantee strength** if the phrase is a famous quote, organization name, or common string. Strength depends on generation method, popularity, continued secrecy, and brute-force resistance.

### 3.3. PIN – personal identification number

A PIN usually consists of a short string of digits, but **the verification context of a PIN is critical**:

- **PIN verified remotely like a password:** If the system takes a PIN directly for login, the PIN is a knowledge factor and needs guess-rate limits, protected channels, and appropriate policies.
- **PIN unlocking a local authenticator:** For example, a PIN on a security key or passkey-holding device can activate the device-protected private key. In that case, the server typically verifies the **cryptographic response of the authenticator**, without receiving the PIN. The PIN is a local *user verification/activation* step on the device, while the secret key and possession mechanism play their distinct roles.

"PIN + password on the same form" should not be interpreted as MFA simply because the user enters two values. If both are memorized secrets sent to the same server, the system is still using **two knowledge secrets**, not two independent factor categories.

### 3.4. Security questions

Questions like "first pet's name," "elementary school," or "birthplace" are commonly referred to as **knowledge-based authentication (KBA)**. However, answers can be public, guessable, shared on social media, or unstable over time.

**Self-declared security questions should not be treated as an independent factor elevating password-only to MFA.** They should also not be the default recovery path for important accounts: someone who knows or discovers the answers can take over the account even without the password.

### 3.5. Should recovery codes be classified carefully?

A **recovery code** issued randomly to a user can serve as a secret or recovery mechanism by design, yet **must not automatically be labeled a knowledge factor or MFA** simply because it is a character string. Assurance depends on how codes are generated, stored, protected, restricted to single use, and paired with additional verification workflows.

Recovery codes, PINs, and OTPs can all "look like digit/character strings," yet their **security roles differ**. Classification must be based on mechanism rather than appearance.

## 4. Two steps do not mean MFA

**Two-step verification** describes the number of steps, whereas **multi-factor authentication** describes the number of **independent factor categories** used in authentication by design.

| Combination | Automatically forms MFA? | Reason |
|---|---|---|
| Password + secret question | **No** | Both rely on information the user knows |
| Password + remotely entered PIN | **No** | Two knowledge secrets |
| Password + another password | **No** | Still the same category |
| Password + OTP from independent possessed authenticator | **Potentially yes** | Knowledge and possession if enrollment, binding, and verification are sound |
| Password + security key with cryptographic challenge | **Potentially yes** | Knowledge and possession in an appropriate design |
| Key/passkey protected by on-device user verification | **Can satisfy MFA** | Possessed key mechanism + activating PIN/biometric per authenticator capabilities and policy |
| Password + code sent via email on the same logged-in session | **Should not default to strong MFA** | Channel independence and compromise resistance may fail to meet goals |
| Password + SMS OTP | **Can be two categories** | However, phishing resistance, SIM swap, and assurance must be evaluated separately |

**Distinguish independent factors from phishing resistance:** Password + TOTP is typically MFA by factor categories, yet codes can still be tricked out of users via fake login pages. Phishing-resistant MFA such as proper FIDO2/WebAuthn mechanisms generally protects better against that attack.

### 4.1. Clear example

An application asks to:

1. Enter a password.
2. Answer "What is your childhood best friend's name?".

Two steps may make the user feel there are more checks, yet **they do not give the system two factor categories**. An attacker who knows or harvests both secrets can pass this flow without controlling another authenticator.

### 4.2. When a PIN participates in a passkey

In a WebAuthn flow, the authenticator may require a PIN for local unlock and then sign a challenge bound to the **origin/RP ID** using a private key. The service does not verify the PIN as a separate login secret; instead, it checks **cryptographic evidence from the authenticator**. Therefore, user verification capabilities and authenticator attributes must be evaluated rather than naively counting "PIN + signature = two forms."

## 5. Login flow with a knowledge factor at the IdP

In an enterprise using **SSO**, applications typically redirect users to an IdP. The IdP verifies the account, authentication method, and policy, and then returns the result to the application via an appropriate OIDC or SAML protocol.

~~~mermaid
flowchart TD
    A["User opens application"] --> B["Redirect to IdP / SSO<br/>per configured protocol"]
    B --> C{"Account and engagement<br/>still eligible?"}
    C -->|No| X["Deny, log audit trail,<br/>and provide appropriate guidance"]
    C -->|Yes| D["Receive knowledge factor<br/>over protected auth channel"]
    D --> E{"Secret verified<br/>and not blocked?"}
    E -->|No| Y["Generic message,<br/>rate limit, and monitor"]
    E -->|Yes| F{"Policy requires<br/>possession / step-up?"}
    F -->|Yes| G["Verify authenticator<br/>from another category"]
    G --> H{"Additional factor passes?"}
    H -->|No| X
    H -->|Yes| I["IdP issues valid<br/>authentication result"]
    F -->|No| I
    I --> J["Application verifies<br/>token/assertion"]
    J --> K["Establish protected session"]
    K --> L["App/API checks<br/>RBAC/ABAC per action"]
    L --> M{"Sufficient permissions and conditions?"}
    M -->|Yes| N["Allow within scope"]
    M -->|No| O["Deny action"]
~~~

**Conceptual diagram:** Not every session prompts for a password. The IdP may accept an already valid authenticated session, require a passkey instead of a password, or perform step-up according to policy. The figure illustrates only the **knowledge factor** branch and how it combines with other controls.

### 5.1. What must be checked besides the password

- **Account status:** Active, disabled, locked, effective dates, Leaver status.
- **Risk policy:** Login source, device, sensitive application, anomaly indicators.
- **Permitted authenticators:** Which methods the user has enrolled, and whether the additional factor provides sufficient assurance.
- **Federation protocol:** RP/SP verifies signature, issuer, audience, expiration, and transaction binding of the token/assertion.
- **Application session:** Protected cookies/tokens, with timeouts and revocation capability per policy.
- **Authorization:** RBAC/ABAC checks roles, attributes, scopes, and current status.

Even when the password has been verified, an application may still return **403 Forbidden** for an unauthorized operation. That is not inherently a password failure.

## 6. What does the strength of a knowledge factor depend on?

A password does not merely have a "right/wrong" property; multiple dimensions affect its likelihood of being guessed or exposed:

| Evaluation dimension | Questions to examine |
|---|---|
| **Length and generation** | Is the secret sufficiently hard to guess, not a common string/expression? |
| **Uniqueness** | Is it used exclusively for this service, avoiding reuse? |
| **Exposure** | Has it appeared in breach lists or been exposed via devices or logs? |
| **Storage mechanism** | Does the verifier store it as a salted hash using an appropriate algorithm? |
| **Guessing limits** | Are rate limiting, attack detection, and safe lockout handling present? |
| **Input/transmission channel** | Is the secret sent over a protected connection to the genuine IdP? |
| **Phishing resistance** | Can users be directed to fake sites or subjected to relay attacks? |
| **Enrollment and recovery** | Could someone else reset the password through a weak workflow? |
| **Lifecycle state** | Upon Leaver, are the account/sessions blocked even if the secret remains correct? |

**Do not judge a password strong solely because it has uppercase letters, digits, and special characters.** A predictable pattern such as `CompanyName2026!` may appear to have "all character types" while remaining very common or easily guessable.

## 7. Principles for password policy design

Policies must match risk levels and the standards adopted by the organization. Commonly helpful practices include:

### 7.1. Prioritize length and hard-to-guess secrets

- Allow **long passwords and passphrases**; avoid low maximum length limits that force users into short strings.
- Support interface-appropriate characters; handle encoding and normalization clearly and consistently.
- Check new passwords against **lists of common, breached, or easily guessed secrets**, using appropriate data protection methods.
- Encourage generating unique secrets with a **password manager**; allow pasting passwords and support proper autofill integration.
- Do not encourage secrets overlapping with names, birth years, company names, or easily deduced info.

### 7.2. Avoid rules that add friction with little benefit

Rigid periodic password rotation requirements or overly complex mandatory character patterns can push users from `Winter2026!` to `Spring2027!` without actually reducing risk.

A modern policy should **change/reset when there is evidence of exposure, suspected compromise, authenticator changes, or specific policy grounds**; do not treat routine password rotation as a substitute for MFA or monitoring. Regulations in some environments may differ, so organizations must confirm applicable obligations.

### 7.3. Protect at entry and transmission

- Enter passwords only on **trusted authentication pages/apps** over protected channels.
- Never send passwords over chat, email, project documents, or support tickets.
- Never ask users to read passwords or OTPs to the helpdesk.
- Never place secrets into URLs, query parameters, analytics, or logs.
- Consider input designs that help users check typing errors and support accessibility without inadvertently exposing secrets.

### 7.4. Do not use password hints as an information leak path

A hint containing a name, birthdate, or half a password can help attackers narrow the search space. If a user forgets their password, provide a **secure reset process** instead of displaying hints that disclose secrets.

## 8. Securely verifying and storing passwords in the authentication system

Applications should not store **plaintext passwords** or reversibly encrypted passwords as a standard verification mechanism. Authentication systems should store a **password verifier generated by a dedicated salted password hashing function**, appropriately configured for the environment and upgradable over time.

### 8.1. Why is password hashing different from general data hashing?

Fast hash functions like plain SHA-256 are not designed to make password guessing expensive. When a database is stolen, attackers can test vast numbers of candidate passwords. **Password hashing/KDF** is designed to raise guessing cost; examples of environment-dependent choices include **Argon2id, scrypt, bcrypt, or PBKDF2** with appropriate parameters and usage.

- **Salt:** A per-verifier unique value that mitigates certain precomputed search reuse and prevents identical passwords from yielding identical verifiers when properly used.
- **Cost parameters:** Configurations that increase computational cost according to operational capacity and desired protection level.
- **Pepper (if used):** An additional secret managed separately from the database, which can reduce certain risks if only the database is exposed; does not replace salt or KDF.
- **Migration:** Controlled upgrades of algorithms/parameters upon user login or via appropriate change workflows.

### 8.2. Verification pseudocode

~~~python
# Pseudocode: illustrates responsibilities only; DO NOT self-implement KDFs.
def verify_knowledge_factor(account, supplied_password, verifier_service):
    if account is None or not account.login_eligible:
        return "AUTHENTICATION_DENIED"

    if verifier_service.rate_limit_exceeded(account.id):
        return "AUTHENTICATION_DENIED"

    # Dedicated password verifier; secret data is never logged.
    is_valid = verifier_service.check_memorized_secret(
        supplied_password,
        stored_verifier=account.password_verifier
    )

    verifier_service.record_result_without_secret(
        account.id,
        success=is_valid
    )

    if not is_valid:
        return "AUTHENTICATION_DENIED"

    # Do not create a resource-access session yet if MFA/policy
    # still requires other authentication conditions.
    return "KNOWLEDGE_FACTOR_VERIFIED"
~~~

This snippet is **not production code**: preventing account enumeration, resisting timing side-channels, managing errors and lockouts, MFA, session binding, transaction correlation, transport security, and risk policies must be implemented and thoroughly evaluated via vetted authentication libraries/systems.

**Never log the value of `supplied_password`**, reusable verifier information, or recovery codes. Support teams only need status, error category, and a protected correlation ID.

## 9. Attacks targeting knowledge factors

| Attack type | Conceptual mechanism | Mitigation measures |
|---|---|---|
| **Phishing** | User enters secret on fake page or is tricked into providing it | Phishing-resistant MFA, recognizing real IdP, detecting malicious links |
| **Credential stuffing** | Using credentials leaked from other services | Unique passwords, leaked-secret blocklists, MFA, automated detection |
| **Password spraying** | Trying a few common passwords across many accounts | Rate limiting and detection across account sets/sources, anomaly investigation |
| **Online brute force** | Trying many candidates on an account | Rate limiting, DoS-resistant balanced lockout policy |
| **Offline guessing** | Guessing from a stolen verifier database | Properly salted/costed KDF, database protection, incident detection |
| **Keylogging/malware** | Malware reading keystrokes or device memory | Trusted devices, reduced privileges, anti-malware, suitable MFA |
| **Shoulder surfing** | Someone watching or recording PIN/password entry | Device and entry-environment protection, limiting display |
| **Social engineering** | Tricking helpdesk into resetting or obtaining secrets | Verified support and recovery workflows, training |
| **Password reuse** | Same secret used across multiple systems | Password manager, unique-password policy, breach checks |
| **Insider sharing** | Passwords shared with colleagues/contractors | Individual identities, PAM, auditing, proper provisioning workflows |

**MFA does not completely eliminate these risks.** A phishing site can trick users into entering both password and OTP code, or attack the authenticated session directly. Login, device, session, token, and authorization protections must all work together.

### 9.1. Rate limiting does not mean permanent lockout

Limiting attempts reduces online password guessing, yet locking accounts too easily can be abused to cause **denial of service (DoS)**. Design must account for limits per account, source address, context, unlock policies, and attack monitoring, rather than simply letting an outsider permanently lock large numbers of accounts.

### 9.2. Preventing account existence disclosure

Messages like "This email has never existed" or "Password is correct, but account is locked" can help attackers enumerate users. On public surfaces, use messages that are **helpful enough without leaking sensitive state**; internal logs accessible to authorized personnel can contain more detail.

## 10. Combining a knowledge factor with a possession factor

In a common model, the IdP verifies the password first and then requests a possession authenticator. The system must ensure the additional factor **has been validly enrolled for the right identity**, is verified over a protected protocol, and cannot be newly self-registered in the same risky session without controls.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant I as IdP
    participant T as Possession Authenticator
    participant A as Application

    U->>B: Open application
    B->>A: Request access
    A-->>B: Redirect to IdP
    B->>I: Start authentication transaction
    I->>U: Request password if policy applies
    U->>I: Submit knowledge factor over protected channel
    I->>I: Verify secret and assess risk
    I->>T: Start possession factor challenge
    T->>U: Request appropriate interaction/verification
    U->>T: Complete authenticator prompt
    T-->>I: Possession factor result
    I->>I: Verify, evaluate MFA and policy
    I-->>B: Verifiable SSO result
    B->>A: Return result per protocol
    A->>A: Verify and create session
    A-->>B: Valid application session
~~~

This diagram is illustrative and does not mandate direct network APIs between the IdP and authenticator. Depending on WebAuthn, TOTP, or other mechanisms, actual components and channels vary.

### 10.1. Distinguish "password verified" from "MFA completed"

A sound system tracks distinct states:

| State | Meaning |
|---|---|
| `PASSWORD_REQUIRED` | Knowledge factor needed before proceeding |
| `KNOWLEDGE_VERIFIED` | Secret is valid, though policy may not yet be satisfied |
| `SECOND_FACTOR_REQUIRED` | Authenticator from another category required |
| `MFA_VERIFIED` | Multi-factor conditions satisfied |
| `STEP_UP_REQUIRED` | Action/application needs fresher or stronger authentication |
| `LOGIN_DENIED` | Authentication conditions or account state not met |
| `SESSION_ESTABLISHED` | Application verified the result and created a valid session |

State names are **design examples only**; they are not a mandatory schema of any specific IdP. Sensitive actions must never be allowed based solely on `KNOWLEDGE_VERIFIED` if policy requires MFA.

## 11. Knowledge factor and passkeys: do not confuse local PIN with account password

**Passkeys/WebAuthn** are based on public-key cryptography: the authenticator holds a private key and signs a challenge bound to the appropriate application/origin. Users may use a PIN or biometric to **unlock the authenticator**. The service verifies the signature and WebAuthn conditions without needing to receive the secret PIN as an account password.

| Login method | Role of knowledge factor | What the server primarily verifies |
|---|---|---|
| Password-only | Account password is the authentication secret | Password verifier |
| Password + TOTP | Password is knowledge; TOTP from authenticator is an appropriate additional factor | Both password verifier and evidence from authenticator |
| Password + FIDO2 security key | Password is knowledge; key is possession | Password + cryptographic response / WebAuthn policy |
| Passkey + local PIN | PIN activates or verifies user at the authenticator | WebAuthn response and flags/attributes per policy |
| Two passwords | Two memorized secrets | Two knowledge verifiers, **not MFA** |

Some types of passkeys support cross-device syncing. Assurance policies must evaluate sync capability, sync-account protection, user verification, origin, and recovery methods. **One should not automatically assert that all passkeys always carry the same assurance level or always require a password beforehand.**

## 12. Password recovery and changing knowledge factors

The **password reset/account recovery** workflow is an especially sensitive access path: if an attacker can easily set a new password, MFA during normal login can effectively be undermined.

### 12.1. What must the reset flow do?

1. The user initiates the request via an official channel; the system avoids disclosing whether the account exists.
2. The system applies anti-abuse policies, rate limiting, and risk controls.
3. The requester must **prove recovery eligibility** through a workflow of appropriate assurance, potentially requiring an enrolled authenticator, a trusted support process, or re-proofing when needed.
4. If eligible, the user sets a new password meeting policy; the verifier is updated securely.
5. Related sessions, tokens, and authenticators are evaluated for revocation, replacement, or retention per policy—especially when compromise is suspected.
6. The system writes secret-free logs, notifies via a trusted channel, and provides a support path if the user did not initiate the request.

**Never require helpdesk staff to receive the user's current password or OTP.** Recovery paths should not rely solely on easily discoverable security questions if risk requires higher assurance.

### 12.2. Losing an authenticator is not a reason to unconditionally drop MFA

When a user changes phones, loses a security key, or experiences device failure, the organization needs a **verified re-enrollment option**. Backup authenticators, properly managed recovery codes, or support-verified workflows can be prepared. Depending on risk, old authenticators must be disabled and account-takeover indicators checked.

Creating a new MFA method merely because a user knows the password can weaken MFA if the password has already been exposed. Protecting enrollment and recovery paths must at least match the risk of the access they unlock.

## 13. Knowledge factors in the Joiner–Mover–Leaver lifecycle

| Phase | Event | Knowledge factor operations | Related controls |
|---|---|---|---|
| **Joiner** | Individual is verified and eligible for account creation | Set initial method via secure channel if passwords are used; encourage strong authenticators | IdP, SSO, MFA enrollment, effective date |
| **Mover** | Role/project/location changes, risk increases | Consider requiring stronger MFA or step-up; not necessarily rotating password just for department transfer | RBAC/ABAC, entitlements, sessions |
| **Leaver** | Relationship or contract ends | Block account and access paths per policy; do not merely change password | Deprovisioning via IdP/SCIM/API, session/token revocation |
| **Rejoiner** | Individual returns to the organization | Verify right principal, re-evaluate authenticators/recovery and account status | Do not unconditionally restore old permissions and credentials |
| **Suspected compromise** | Password exposure / account compromise suspected | Reset/revoke credentials and sessions, investigate MFA methods per process | Incident response, audit, alerts |
| **Account recovery** | Forgotten secret, lost device | Re-verify control, secure enrollment, update verifier | Anti-social-engineering and anti-MFA-bypass |

### 13.1. Joiner: do not send weak passwords to "speed up onboarding"

For example, HR confirms employee Lan starts on 05/12. IAM may create the account before the start date, but must manage activation timing and ensure Lan receives login instructions from an official channel. If the organization uses an initial password, the activation process must protect the secret, restrict usage, and require changing it or enrolling an authenticator per policy.

Verify that the **right person** receives the account: someone opening a notification email does not itself prove they passed appropriate identity proofing.

### 13.2. Mover: changing permissions does not mean passwords must change

An transfers from Sales to Finance. An can continue using the same password/passkey to prove identity control. IAM must **recalculate permissions**, grant what is needed for Finance, and revoke Sales permissions that are no longer valid.

If Finance holds sensitive data, policy may require phishing-resistant MFA or fresh step-up for critical actions. However, **merely changing a password does not automatically revoke old roles, tokens, or shared permissions**.

### 13.3. Leaver: remembering the password must not enable continued access

When a contractor finishes their contract, login capability and entitlements must be disabled at the scheduled time. Disabling at the IdP blocks new logins, yet **application sessions, refresh tokens, personal access tokens, or local accounts** may persist depending on architecture.

Leaver cannot be declared complete simply because the old password was changed or the user "does not know the new password." Systems must check **effective access**, effective permissions at applications, and credentials/sessions requiring cleanup.

### 13.4. Rejoiner: do not mechanically restore old passwords/groups

Someone returning after a year may have a disabled account. The organization may reuse the identity record or account per policy, but must check proofing status, authenticators, recovery contacts, permission groups, and old access paths. Authentication methods must be re-established if trusted sources are no longer sufficient.

## 14. IdP, SSO, SCIM, RBAC/ABAC, and knowledge factors

The following map helps show that the knowledge factor is only **one component** of identity management:

~~~mermaid
flowchart LR
    H["HR / VMS<br/>Joiner-Mover-Leaver"] --> I["IAM / IGA<br/>Identity, status, permissions"]
    I --> D["IdP<br/>Account + authenticator"]
    D --> K["Knowledge verifier<br/>when method applies"]
    D --> F["MFA + SSO<br/>authentication result"]
    I --> S["SCIM / API<br/>Provisioning and revocation"]
    S --> A["Applications / APIs<br/>RBAC/ABAC Authorization"]
    F --> A
    A --> R["Reconcile effective access<br/>sessions and tokens"]
    R --> I
~~~

| Component | Relationship to knowledge factor | Does not replace |
|---|---|---|
| **IdP** | Verifies passwords or manages authenticators per policy | Initial proofing, business authorization |
| **SSO/OIDC/SAML** | Transmits authentication results to trusted apps | Granting/revoking all app permissions automatically |
| **SCIM/API** | Syncs accounts, statuses, and groups | Automatically revoking all tokens or verifying passwords |
| **RBAC** | Determines permissions by role | Authenticating the logging-in principal |
| **ABAC** | Determines permissions by attributes/context | Proving a valid password or device |
| **Audit** | Logs factor types, results, and policy decisions | Allowed to log plaintext passwords, OTPs, or secret codes |

### 14.1. SSO reduces password count, does not automatically create MFA

SSO lets multiple applications rely on a single valid IdP session, reducing separate logins and the number of secrets to manage. Even so, if the IdP uses only a password and requires no other factor, **accessing three apps via SSO does not turn it into MFA**.

One reason to design MFA at the IdP is to establish a consistent control point for multiple apps, while letting applications request step-up when sensitive actions require higher assurance.

### 14.2. SCIM should not arbitrarily sync passwords

Some systems and protocols have password-related fields, but **IdP passwords should not by default be copied down to every application**. Federated access via SSO or properly designed provisioning mechanisms generally limits where secrets must appear. Field support and authentication methods at target applications must be assessed individually.

## 15. Knowledge factors and service accounts

**Service accounts / workload identities** are identities that do not belong to a human interacting via a keyboard. Systems should not design nightly jobs by storing an employee's password in a configuration file or requiring an on-call engineer to type an OTP each time a job starts.

More appropriate mechanisms may include:

| Context | Mechanism to consider | Responsibility |
|---|---|---|
| Service running on a platform supporting managed identities | Platform-provided workload identity | Define owner, permissions, and environment |
| Service calling APIs via OAuth | Client credentials with appropriate client authentication | Limit scopes, audience, and manage credentials |
| Service proving a private key | mTLS/certificates or key-bound tokens | Manage keys, certificates, and revocation |
| Legacy job needing a secret | Secret manager, workload-specific credential | Rotate, minimize permissions, log, and plan removal of static secrets |

A machine credential **is not an employee's knowledge factor** simply because it is written as a string in config. One must properly classify workload identity, technical owner, API scope, and credential lifecycle.

When the administrator of a service account leaves the organization, verify whether they ever knew or downloaded the secret; **revoke management privileges and rotate credentials when risk/policy requires**, while protecting workload continuity. Never delete a machine account serving production without assessing dependencies.

## 16. Practical scenario 1: password and security question

**Context:** An internal system requires employees to log in with a password. After valid entry, the system asks "What is your first pet's name?" and advertises it as "two-layer MFA."

**Analysis:**

1. Password is a knowledge factor.
2. The secret question answer is also knowledge, and typically not a high-quality secret.
3. Two steps do not automatically create two factor categories; the "MFA" label is misleading.
4. Attackers can gather personal background details or data from other sources to find the answer.
5. One should evaluate moving to an authenticator from a different category with risk-appropriate mechanisms, prioritizing phishing resistance where possible.

**Lesson:** MFA is a matter of **factor structure and verification quality**, not the number of screens asking for information.

## 17. Practical scenario 2: password reset becomes the weak point

**Context:** An enterprise system requires password + security key to log in. When forgetting a password, users only answer a secret question and receive a new password via an email they previously self-declared. A contractor who left the project still knows the account's question answer.

**Risk:** The recovery workflow can **bypass many MFA controls of the normal login flow**. If the email or KBA data is compromised, the account can be reset without authorization. For a Leaver, the account itself is no longer eligible for access, so recovery must **never reopen** working access.

**Remediation:**

- Ensure the account and engagement are eligible **before allowing recovery**.
- Use a recovery workflow with appropriate verification and protected channels; do not rely solely on a secret question.
- Rate-limit reset requests, log, and alert on risky events.
- Evaluate revoking previously issued sessions, authenticators, and tokens if account takeover is suspected.
- Separate knowledge factor reset from permission assignment and account activation decisions.

## 18. Practical scenario 3: role change but old session retains permissions

**Context:** Thu transfers from Sales to Finance. Thu still knows the password and completes MFA properly; the application still holds a session containing permissions to view Sales customer data.

**Where is the problem not?** Not necessarily in the password. The user can validly authenticate as Thu, yet business permissions were not updated.

**What needs to be done?**

1. Confirm the Mover event from an authoritative source.
2. Update RBAC/ABAC, remove invalid Sales permissions; add justified Finance permissions.
3. Sync via IdP, SCIM/API, or per-application mechanisms.
4. Check sessions, tokens, and caches holding stale claims; enforce revocation limits per policy.
5. Perform readback of effective permissions in apps and APIs, not merely checking login results.
6. If Finance requires higher assurance, require appropriate step-up/authenticators without using MFA as a substitute for authorization.

**Conclusion:** **Correct knowledge factor + correct MFA** can still coexist with **wrong authorization** if Mover does not handle old permissions.

## 19. Auditing and quality metrics related to knowledge factors

Passwords or PINs must not be stored "as evidence." Logs should show only **which factor was requested, success/failure result, which policy applied, and the identity data source**.

| Category | Useful evidence | Must not be stored by default |
|---|---|---|
| Login events | Correlation ID, timestamp, client, status | Plaintext password, OTP, PIN |
| Factor verification | Knowledge verified/failed, authenticator type per policy | Secret values or abusable password verifiers |
| MFA/step-up | Requirement and result, assurance level if applicable | Unnecessary raw biometric data |
| Risk | Attack signals, rate limits, anomaly alerts | Excessive device/location details |
| Recovery | Who requested, verification method, result, approver | Plaintext recovery codes |
| JML | Effective account/engagement, permission changes, Leaver milestone | Full HR files or personal ID documents |
| Session/token | Status, protected reference ID, revocation time | Directly usable tokens |

Suggested metrics:

- **MFA coverage:** Percentage of in-scope required accounts/apps meeting factor policy.
- **Phishing-resistant coverage:** Percentage of sensitive accesses using phishing-resistant authenticators when required by policy.
- **Password reset rate:** Reset count and reasons; distinguish legitimate need from attack indicators.
- **Account recovery exception rate:** Rate of cases needing manual support or additional verification, by risk.
- **Credential compromise incidents:** Exposed secret events, password spraying/stuffing, and response measures.
- **Time to revoke after Leaver:** From termination effective time until all required access paths are no longer valid.
- **Authentication failure analysis:** Analysis by cause without exposing account existence or secrets.
- **User support impact:** Login friction, lost authenticators, accessibility, and safe remediation time.

**There is no single threshold suitable for every environment.** Evaluating success must combine **authentication assurance, recovery security, legitimate accessibility, and actual permission state**.

## 20. Self-check questions

**Question 1.** An application requires a password and a separate PIN to log in. Is this already MFA?

**Hint:** No. If both are merely information the user knows, the system is using two knowledge secrets.

**Question 2.** A user enters a TOTP code from an authenticator app. Why is the code not simply classified as "knowledge" just because the user sees it?

**Hint:** Factor category depends on **the authenticator generating the code and the verification mechanism**, not just how the code is entered.

**Question 3.** How does a PIN used to unlock a passkey differ from a PIN sent directly to the server?

**Hint:** A local PIN activates/verifies the user at the authenticator; the server usually verifies a cryptographic response. A remote PIN may be used as a knowledge secret at the verifier.

**Question 4.** An attacker knows the password but lacks the security key. How does MFA help?

**Hint:** An independently verified possession factor can block password-only logins; protection level depends on the method and recovery/session paths.

**Question 5.** Should every employee be forced to change their password when moving from Sales to Finance?

**Hint:** Not by default. RBAC/ABAC permissions must be updated and authenticator/step-up requirements evaluated for the new role; rotate passwords when justified by policy or risk.

**Question 6.** A departed employee still remembers the right password, but the account is disabled. Should login be allowed?

**Hint:** No. Leaver status and access policies must be enforced; residual sessions/tokens and target accounts must also be addressed.

**Question 7.** An employee forgets their password, and the helpdesk asks for an OTP code for "quick verification." Is this appropriate?

**Hint:** Users must never be asked to disclose OTPs or passwords to support staff. Formal protected recovery workflows must be used.

**Question 8.** A service account running a nightly job needs to call an API. Should the team lead's personal password be used?

**Hint:** No. A dedicated workload identity, managed credential and technical owner, least privilege, and a revocation plan are required.

## 21. Checklist for designing knowledge factors in IAM

- [ ] **Proper classification:** Password, passphrase, and PIN are understood by mechanism; never mistake two memorized secrets for MFA.
- [ ] **Identity:** Accounts bind to the right proofed subject and authoritative management source.
- [ ] **Passwords:** Allow hard-to-guess, unique secrets; support password managers and restrict common/breached secrets.
- [ ] **Transmission and storage:** Never log plaintext passwords; use protected channels and salted KDF/password verifiers with appropriate parameters.
- [ ] **Login:** Include online guessing protection, enumeration resistance, and safe lockout handling.
- [ ] **MFA:** When required by policy, enroll/verify authenticators from other categories properly; consider phishing resistance.
- [ ] **PIN/passkey:** Distinguish local device PINs from knowledge secrets sent to the server; avoid "double counting" factors.
- [ ] **Recovery:** Password resets / authenticator changes are verified according to risk, not solely via secret questions.
- [ ] **IdP/SSO:** Applications verify OIDC/SAML results without confusing authentication with provisioning or authorization.
- [ ] **RBAC/ABAC:** APIs check current entitlements even when knowledge factor and MFA pass.
- [ ] **Joiner:** Activate accounts only at the right time, with enrollment and login instructions via official channels.
- [ ] **Mover:** Re-evaluate roles, scopes, step-up, and sessions carrying stale permissions; do not merely change passwords.
- [ ] **Leaver:** Disable/deprovision, handle sessions/tokens and local accounts, reconcile residual access.
- [ ] **Service accounts:** Do not use human credentials for workloads; maintain clear owners, permissions, and secret lifecycles.
- [ ] **Auditing:** Capture authentication results, policy version, and correlation IDs without collecting secrets.
- [ ] **Accessibility:** Provide users safe login/recovery options when devices are lost or default methods are hard to use.

**Key takeaway:** **Knowledge factor** is an authentication factor category based on **secret information a principal knows**, typically a password, passphrase, or context-appropriate PIN. Two knowledge secrets **do not automatically create MFA**; MFA requires appropriate factor categories and secure verification mechanisms. In IAM lifecycle management, knowledge factors must be protected from **Joiner** (enrollment), through **Mover** (adjusting requirements to risk), to **Leaver** (disabling accounts and revoking sessions/tokens). Only by combining **IdP/SSO, SCIM, RBAC/ABAC, auditing, and service account governance** can valid access be protected without retaining excessive permissions.
