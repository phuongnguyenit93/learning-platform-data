# Password policy — Building a secure and usable password policy

A **password policy** is the set of rules and controls that define how users create, choose, store, use, change, and recover passwords. A good policy must reduce the likelihood of password guessing, reuse, and theft while supporting users in using long, unique passwords and password managers. Simply requiring uppercase letters, digits, and special characters is not enough to protect accounts.

In an authentication system, a password is a credential in the **something you know (knowledge)** category. The server checks the password to authenticate the account, then creates a session or token according to policy. A password does not prove legal identity on its own, does not determine authorization, and does not resist phishing. The policy must combine controls at password creation, verifier storage, login, password change, abuse detection, MFA, and recovery.

## 1. Learning objectives

After this lesson, learners can:

1. Design length rules, banned password lists, breached-password checks, and password manager support.
2. Explain why length and uniqueness matter more than rigid composition rules.
3. Choose how to store password verifiers using a password derivation algorithm with salt and appropriate cost.
4. Design registration, login, password change, password reset, and session revocation flows.
5. Defend against brute force, password spraying, credential stuffing, phishing, and account information disclosure.
6. Distinguish password policies for SFA from passwords used as one part of MFA.
7. Write test and operational criteria for password policies without locking out legitimate users.

## 2. What problems does a password policy solve?

Passwords are widely used because they are easy to deploy and require no specialized hardware. However, users often have to remember too many passwords, leading to predictable behaviors:

- Reusing a single password across many services.
- Choosing short, common strings, proper names, or keyboard patterns.
- Appending one character or rotating seasonal numbers when forced to change periodically.
- Writing passwords down in insecure places or sharing them via messaging apps.
- Being tricked into entering passwords on fake websites.
- Using passwords already exposed in a breach at another service.

Attackers also have many ways to probe: online guessing, using leaked password lists, testing one common password across many accounts, or obtaining password verifiers from a database for offline guessing. The policy must define **which threat is addressed at each layer**.

| Threat | Policy objective |
| --- | --- |
| Weak/guessable passwords | Encourage long passwords and block common, predictable passwords. |
| Password reuse | Support password managers and check against breached passwords. |
| Brute force/password spraying | Rate limiting, behavioral detection, and login endpoint protection. |
| Credential stuffing | Detect compromised credentials, reduce reuse, and enforce MFA. |
| Stolen database | Store verifiers with an appropriate KDF, unique salt, and high cost parameters. |
| Phishing | Encourage passkeys/phishing-resistant methods; a standalone password cannot resist phishing. |
| Recovery abuse | Protect reset tokens, verify requests, and revoke sessions appropriately. |

## 3. Core principles: long, unique, and usable

### 3.1. Prioritize length

Long passwords increase the search space when chosen with sufficient randomness. A short string with many character classes can still be easy to guess if it follows a common pattern, such as a dictionary word plus a birth year and an exclamation mark.

**Length does not automatically mean absolute unpredictability.** A long sentence taken from song lyrics or public information can still appear in dictionary lists. Combine length with blocklists, breached-password checks, and guidance encouraging users to pick unique passwords.

According to **NIST SP 800-63B-4 (2025)**, when a system applies this guideline, verifiers must require passwords of at least **15 characters** if the password is the sole factor; verifiers **may** allow a minimum of **8 characters** if the password is used only as part of MFA. Verifiers must also support a maximum length of at least **64 characters**. The 8-character threshold is a permission in the MFA context, not a recommendation to lower all passwords to that level. Stricter requirements can be set based on risk and applicable regulations. **Always verify the exact standard version and scope before claiming compliance.**

### 3.2. Allow long passwords and passphrases

Allow users to create passphrases made of multiple words, spaces, and Unicode characters if the platform supports them safely. Systems should not reject a long password just because it exceeds an arbitrary short UI limit.

Clearly define how length is measured:

- Use the same measurement rule across the UI, API, and verifier; avoid having one component count UTF-8 bytes while another counts code points.
- Do not truncate passwords at a fixed length without notice; verify the entire received value.
- The upper limit must be large enough to prevent oversized requests or resource abuse, without turning into a low cap that degrades password quality.
- If Unicode normalization is performed, apply it consistently during registration, verification, change, and reset; do not arbitrarily alter legacy passwords without a compatibility plan.
- Do not trim or change the case of passwords unless a documented normalization rule is published and applied consistently. Passwords are generally case-sensitive.

### 3.3. Avoid rigid composition rules

Requiring every password to contain at least one uppercase letter, one lowercase letter, one digit, and one special character often drives users toward predictable patterns like `Password1!` or systematic character substitutions. These rules do not guarantee entropy and can interfere with password managers generating strong random strings.

Focus instead on:

- Minimum length aligned with risk and applicable standards.
- Blocklists of common, guessable, or breached passwords.
- Support for passphrases, spaces, and password managers.
- Checking whether the new password matches the current password or history per policy.
- Appropriate login controls and MFA.

### 3.4. Do not force periodic password rotation without cause

Forcing password changes every 30/60/90 days can lead users to make minimal variations, write passwords down on paper, or repeat predictable cycles. Require changes when there is evidence or valid cause, such as:

- Signs that the password was exposed or used without authorization.
- The password appears in a compromised credential list.
- The user proactively changes it or suspects account takeover.
- An administrator needs to handle a substantiated incident.
- Specific legal/contractual policies require it.

When a change is required due to an incident, guide the user to create a new unique password and consider revoking existing sessions/tokens. Changing a password does not automatically revoke all issued access tokens if the architecture does not support it.

## 4. Defining concrete policy rules

A policy should be written as testable rules rather than vague statements like "passwords must be strong."

| Attribute | Suggested design rule | Rationale |
| --- | --- | --- |
| Minimum length | Per NIST SP 800-63B-4: 15 characters when sole factor; may be 8 when part of MFA; also evaluate legal and risk requirements. | Length raises the cost of guessing. |
| Maximum length | Support a maximum of at least 64 characters per NIST SP 800-63B-4, while setting reasonable request limits against DoS. | Avoids blocking password managers and long random strings. |
| Character set | Support Unicode and spaces if the stack handles them consistently. | Allows users to choose natural passphrases. |
| Composition rules | Avoid enforcing rigid uppercase/number/special-character templates. | Avoids predictable patterns and poor UX. |
| Blocklist | Block common, predictable, organization-default, and breached passwords. | Reduces weak passwords even when length is met. |
| Password reuse | Encourage unique passwords; consider history checks per organizational requirements. | Reduces credential stuffing impact. |
| Password manager | Allow paste, autofill, and password generators. | Helps users create and manage unique secrets. |
| Periodic rotation | Do not force scheduled rotation without cause. | Avoids token changes and insecure note-taking. |
| Reset | Random token, short lifetime, single-use, send/attempt limits. | Prevents recovery from becoming an account takeover shortcut. |
| Storage | Dedicated KDF, unique salt, appropriate cost, and parameter upgrades. | Slows offline guessing if the database is leaked. |
| Login | Multi-dimensional rate limiting, abuse detection, errors that do not reveal accounts. | Reduces online attacks and enumeration. |

### 4.1. Password blocklist

A blocklist should include:

- Common passwords, such as frequently encountered default strings.
- Passwords easily guessed from the service name or organization name.
- Passwords containing the login name, domain name, company name, or easily associated public information.
- Passwords appearing in known breach data, if checkable in a privacy-preserving manner.
- Minor variations of common passwords, such as appending the current year or a punctuation character.

There is no need to download the entire breached-password list to the client. Checks can be performed server-side or via a privacy-preserving lookup mechanism, while evaluating leaks through APIs, logs, caches, and providers. Never send plaintext passwords arbitrarily to third-party services.

### 4.2. Checking breached passwords

When a user chooses a new password, the system can check whether it appears in compromised lists. The goal is to prevent secrets already common in breaches from being reused.

If using a prefix/hash lookup service or similar solution, understand the privacy model clearly: do not transmit plaintext passwords; minimize inferable data; do not log sensitive lookup data; and handle external service failures per policy. Do not reject every password simply because an external lookup service is temporarily unavailable, unless risk policy requires fail-closed behavior.

### 4.3. Unique passwords and password managers

Each service should have its own password. Password managers help generate random strings, store them, and autofill them. Therefore, the application should:

- Allow pasting into password fields.
- Not block autofill using unnecessary attributes or JavaScript.
- Provide a show/hide password toggle when users need to inspect input.
- Use proper field labels and `autocomplete` values such as `current-password` and `new-password`.
- Not force users to re-enter passwords repeatedly in unnecessary workflows.
- Not require memorizing or answering secret questions as a weak alternative method.

## 5. Distinguishing SFA and MFA policies

A password can be the **sole factor** in SFA or one part of MFA. This affects how minimum length and target assurance levels are set, but **does not make a password inherently phishing-resistant**.

| Scenario | Role of password | Policy implication |
| --- | --- | --- |
| Password-only login | Sole knowledge factor | Requires strong password policy and tight endpoint controls; consider upgrading to MFA. |
| Password + TOTP | One factor in MFA | Password must still be protected; TOTP can be phished in real time. |
| Password + passkey/security key | May be multiple factors or a multi-factor authenticator depending on verification | Clarify UV, authenticator policy, and evidence verification. |
| Passwordless passkey | Passwordless | Do not infer SFA/MFA from the absence of password entry; evaluate the actual authenticator. |
| Password + CAPTCHA | Still a single factor | CAPTCHA reduces automation; it is not an independent identity factor. |

For administrative accounts or sensitive data, a standalone password is usually insufficient. Consider phishing-resistant passkeys/WebAuthn or appropriate MFA methods. Adding MFA does not remove the need for password controls: passwords can still be used to take over accounts, initiate transactions, or abuse recovery.

## 6. Secure password storage: store only a password verifier

The server needs to verify a password without storing the plaintext. Do not encrypt passwords in a reversible way, and do not simply use a general-purpose fast hash function.

### 6.1. Salt and password KDF

A **salt** is a random value unique to each password, stored with the verifier. Salt ensures two accounts using the same password still have different verifier values and reduces the effectiveness of precomputed lookup tables.

Use a **password-based key derivation function (password KDF)** whose computational/memory cost is tuned to slow offline password guessing. Common choices depending on platform:

- **Argon2id:** a strong choice for many new systems when supported by libraries and environments.
- **scrypt:** a memory-hard KDF suitable when properly supported and configured.
- **bcrypt:** still found in existing systems; choose an appropriate cost and note the implementation's input length limit.
- **PBKDF2:** may be needed in environments requiring approved/FIPS algorithms; choose PRF and iteration counts per current standards.

Do not write your own cryptographic algorithm. Use a maintained library and a versioned storage format so the algorithm, salt, and parameters are known.

### 6.2. Registration and verification flow

~~~mermaid
flowchart TD
    A["User sends new password over HTTPS"] --> B["Check policy and blocklist"]
    B --> C{"Meets policy?"}
    C -->|No| D["Return password correction guidance"]
    C -->|Yes| E["Generate unique random salt"]
    E --> F["Run password KDF with configured parameters"]
    F --> G["Store verifier + salt + algorithm + parameters"]
    G --> H["Do not store plaintext password"]
~~~

Conceptual schema example:

~~~text
account_id
password_verifier
kdf_algorithm
kdf_parameters
salt
created_at
updated_at
credential_version
~~~

In practice, many libraries store the algorithm, salt, and parameters inside a single standardized verifier string. What matters is having sufficient data to verify and upgrade without storing the plaintext password.

### 6.3. Pepper and database protection

**Pepper** is an additional shared or scoped secret stored separately from the database (e.g., in a secret manager/HSM). Pepper can add a defense layer when the database is leaked, but introduces operational requirements for management, rotation, backup, and recovery. If the pepper is lost, verifiers may fail to verify; if the pepper is leaked alongside the database, its benefit drops significantly. Do not treat pepper as a substitute for salt or a KDF.

Restrict database read permissions, encrypt disks/backups, audit access, protect the environment running the KDF, and avoid writing input data to logs, crash dumps, or telemetry.

### 6.4. Upgrading parameters over time

Hardware grows faster; a cost that is appropriate today may become weak in a few years. Store the algorithm and parameters so the system can **rehash when the user logs in successfully**:

1. Verify the password against the current verifier.
2. Check whether the verifier uses an outdated algorithm/cost.
3. If needed, compute a new verifier with a new salt and updated parameters.
4. Update atomically without breaking login capability if an error occurs mid-process.

A migration process can be run for inactive accounts, but users should not be asked to resend plaintext passwords via email or support.

## 7. Registration, login, and password change flows

### 7.1. Registration

~~~text
POST /accounts
  validate identifier and account creation policy
  receive password only over HTTPS
  enforce length and maximum request size
  check blocklist and breached-password policy
  generate unique salt
  derive password verifier using configured KDF
  store verifier metadata
  create account in pending/active state per verification policy
  never log request body or password
~~~

Registration must handle duplicate identifiers, verify contact addresses if required by the product, and prevent bots. Do not allow email verification alone to become the sole proof for sensitive accounts if policy requires higher assurance.

### 7.2. Login

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant A as Authentication service
    participant DB as Credential store
    participant S as Session manager
    U->>C: Enter identifier and password
    C->>A: POST /login over HTTPS
    A->>A: Rate limit and check abuse signals
    A->>DB: Look up verifier by account
    DB-->>A: Verifier + salt + KDF parameters
    A->>A: Verify using password KDF
    alt Incorrect or account ineligible
        A-->>C: Generic login error
    else Password correct
        A->>A: Check MFA/step-up requirement
        A->>S: Create new session once requirements are met
        S-->>A: New session ID
        A-->>C: Protected session cookie
    end
~~~

Mandatory points:

- Use HTTPS/TLS; never accept passwords in query strings or URLs.
- Limit requests and protect the KDF from abuse causing CPU/memory exhaustion.
- Avoid distinct messages that can be exploited to probe account existence.
- Do not issue a full session if MFA is not complete.
- Rotate the session ID after login or privilege level changes.
- Do not store passwords in local storage, analytics, crash reports, or logs.
- After successful login, upgrade the password verifier according to policy.

### 7.3. Password change while the user still has access

The password change flow must require reauthentication commensurate with risk, especially when the session is old or from a new device. After verification, check the new password against policy, update the verifier atomically, notify the account owner, and decide whether to revoke old sessions/tokens.

Do not rely solely on a cookie-authenticated request to allow changing a password if the operation can establish long-term takeover. For accounts using MFA/passkeys, require reauthentication with an appropriate method; re-entering the current password does not address cases where the password has already been phished.

## 8. Defending against login endpoint attacks

### 8.1. Brute force

Attackers try many passwords against one account. Apply rate limiting by account and multiple signals, with progressive delays or appropriate challenges. Hard account lockouts after a few failures can be abused to cause DoS for victims; designs must balance reducing guessing with maintaining availability.

### 8.2. Password spraying

Attackers try a few common passwords across many accounts to evade per-account thresholds. Monitor by IP/ASN/device/account cohort and behavioral signals, while avoiding reliance on a single IP because legitimate users may share NAT or corporate networks.

### 8.3. Credential stuffing

Attackers use username/password pairs leaked from other services. Defenses include unique passwords, breached-password checks, MFA, anomalous login detection, rate limiting, and alerts when indicators appear. CAPTCHA or IP reputation can serve as secondary signals, not the core solution.

### 8.4. Enumeration

Returning "account does not exist" differently from "wrong password" can help probe account lists. Use generic error messages and control observable processing time differences. It is not necessary to make every code path strictly identical, but avoid creating clear differences useful to attackers.

### 8.5. KDF exhaustion / denial of service

Password KDFs are intentionally resource-intensive. Attackers may send large volumes of login requests to force the server to consume CPU/RAM. Limit requests before the KDF step, control concurrency, set timeouts, monitor queues, and run load tests. Do not lower the system-wide KDF cost just to absorb spikes without evaluating risk.

### 8.6. Credential stuffing and MFA fatigue

MFA reduces risk when a password is exposed, yet can be attacked via OTP phishing, push fatigue, or weak recovery. Use phishing-resistant methods for high-risk accounts, limit push requests, display login context, and monitor events. Do not automatically treat a single successful OTP entry as phishing-resistant proof.

## 9. Password reset and recovery

Password reset is a sensitive authentication flow because it can replace the current credential. Weak design can nullify all controls on the login screen.

### 9.1. Reset tokens

A reset token should:

- Be generated with a cryptographic random number generator, with high entropy.
- Be bound to the specific account and reset purpose; never shared with session tokens or email verification tokens for other purposes.
- Have a short lifetime per policy and be single-use.
- Store a secure verification representation (e.g., token hash) rather than plaintext token where appropriate.
- Be invalidated upon use, expiration, or when a new reset request supersedes it per policy.
- Never be logged or leaked to analytics or referrers.
- Have send and attempt limits to prevent spam, enumeration, and brute force.

### 9.2. Reset workflow

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant E as Registered contact channel
    participant DB as Credential store
    U->>A: Request reset
    A->>A: Generic response, rate limit
    A->>E: Send time-limited random token
    E-->>U: Receive reset link
    U->>A: Present token and new password
    A->>A: Verify token, TTL, single-use state
    A->>A: Check policy and blocklist
    A->>DB: Create new verifier, update atomically
    A->>A: Consume token, handle old sessions, send notification
    A-->>U: Complete per policy
~~~

On a reset request, the response should be generic so it does not reveal whether the account exists. With email/SMS, receiving the message proves control of the channel at that time; it does not automatically satisfy every assurance level. Admin or sensitive accounts may require stronger recovery.

### 9.3. Post-reset actions

After changing a password through recovery:

- Notify the account owner via registered channels.
- Revoke or require re-evaluation of active sessions and refresh tokens per policy.
- Consider requiring fresh login and MFA verification as needed.
- Record a security event without logging the token or password.
- Monitor changes to email, MFA, passkeys, or permissions occurring immediately after recovery.
- Do not automatically link a new IdP account solely based on matching email.

## 10. Passwords in multi-service systems

In a multi-service architecture, define **which component actually receives passwords**. Typically only the authentication service handles passwords and the credential store; resource services accept sessions or access tokens issued through trusted mechanisms.

Do not forward passwords from the frontend across multiple APIs or store them in business services. Do not use a user's password as a shared secret between services. For machine-to-machine communication, use appropriate credentials/workload identities such as certificates, keys, or lifecycle-managed tokens; manage secrets separately.

When integrating an external IdP, the RP must not collect the user's IdP password. The RP must verify OIDC/SAML results against configuration, issuer, audience, signature, expiration, and identity mapping; never build a fake form to capture another provider's password.

## 11. Operating and monitoring the policy

A good policy must be operable and adaptable based on evidence.

### 11.1. Metrics to monitor

- Registration failure rate due to passwords failing policy.
- Login failure rate by reason category and source.
- Signals of brute force, spraying, and credential stuffing.
- Reset rate, token send counts, and expired/reused token rates.
- Rate of logins requiring MFA/step-up and their outcomes.
- Rate of legitimate users falsely blocked or contacting support.
- KDF verification duration, CPU/RAM usage, and login endpoint latency.
- Number of verifiers upgraded to newer algorithms/parameters.
- Events for password changes, recovery channel updates, and session revocations.

Do not log passwords, unnecessary password verifiers, reset tokens, OTPs, session IDs, or sensitive request payloads. Logs should include a correlation ID, internal account ID when identified, timestamp, event type, outcome, and minimum necessary source details; restrict read access and retention.

### 11.2. Governing policy changes

When changing minimum length, blocklists, or KDF parameters:

1. Assess impact on existing accounts and older clients.
2. Test on a small cohort or staging environment.
3. Monitor rejection rates and support inquiries.
4. Have a migration/re-hash plan for legacy verifiers.
5. Update documentation and issue appropriate notices.
6. Have a configuration rollback plan without silently weakening controls.

Do not change normalization or truncation behavior without compatibility review, as it can prevent users from logging in with already registered credentials.

## 12. Lab exercise: designing a Password policy for StudyHub

**Context:** StudyHub has students, instructors, and administrators. Students use passwords and can enable TOTP/passkeys. Instructors access grade data; administrators manage permissions and system configuration. The authentication service stores password verifiers; business APIs accept only sessions/tokens.

### 12.1. Write a testable policy

Fill in concrete decisions for the hypothetical system:

| Question | Decision to document |
| --- | --- |
| Minimum length for SFA passwords? | Choose a character count and explain standard/risk rationale. |
| Minimum length when password is part of MFA? | Specify whether it differs from SFA and what basis permits it. |
| Maximum length and Unicode? | Choose a sufficiently large limit, counting rule, and normalization handling. |
| What is in the blocklist? | Data sources, updates, and privacy protection method. |
| Is periodic rotation enforced? | State justified exception cases. |
| KDF and parameters? | Choose algorithm, salt, cost, and upgrade approach. |
| Rate limiting? | Distinguish limits by account, source, and system-wide. |
| Recovery? | Token type, TTL, single-use, notifications, and session revocation. |
| Admin accounts? | MFA level/phishing-resistant methods and step-up. |

### 12.2. Acceptance test cases

| Scenario | Expected outcome |
| --- | --- |
| Password shorter than minimum | Registration/change rejected with clear guidance. |
| Common or blocklisted password | Rejected, no verifier stored. |
| Valid long password with spaces/Unicode | Handled consistently per published rules. |
| Password exceeding request limit | Safely rejected before consuming excessive resources. |
| Password manager paste/autofill | Works normally; not unreasonably blocked. |
| Two accounts using the same password | Unique salts produce different verifiers. |
| Verifier database leaked in test environment | No plaintext passwords; KDF parameters and salts properly stored. |
| Correct password on MFA-enabled account | Full session not issued until MFA completes. |
| Multiple wrong password attempts | Rate limit/monitoring triggers; does not expose account existence. |
| Password spraying across many accounts | System detects across multiple signals, not just per-account thresholds. |
| Expired or reused reset token | Rejected; credentials remain unchanged. |
| Valid reset token with altered account ID in request | Rejected because the token is bound to the specific account. |
| Successful reset | New verifier saved; old sessions/tokens handled per policy with notification. |
| User changes password on an old session | Reauthentication/step-up required per risk; do not trust old cookie alone. |
| Outdated KDF parameters | Verifier upgraded per process after successful authentication. |
| Logs/analytics capturing login requests | Contain no passwords, tokens, or secrets. |

### 12.3. Self-assessment questions

1. Why is length usually more useful than requiring every character class?
2. When should users be required to change their password?
3. How do salt and pepper differ? Why not use a single shared salt?
4. Why is standalone SHA-256 not an appropriate password storage scheme?
5. What key differences among Argon2id, scrypt, bcrypt, and PBKDF2 need consideration?
6. Why is IP-only rate limiting insufficient against password spraying?
7. Does CAPTCHA turn a password into MFA?
8. Why is password reset a trust boundary and why must tokens be single-use?
9. After a reset, how should existing sessions and refresh tokens be handled?
10. If an application supports passkeys, in which paths is a password policy still needed?

**Completion criteria:** Learners can write a policy with concrete numbers and rules, explain its rationale, diagram the credential lifecycle, specify how verifiers are stored, and prove via tests that weak passwords, replay, login abuse, and insecure recovery are handled properly.

## 13. Further reading

- **NIST SP 800-63B** (Digital Identity Guidelines — Authentication and Authenticator Management): current requirements for passwords, authenticators, and assurance levels; verify the exact version and scope.
- **OWASP Authentication Cheat Sheet**: login design, errors, rate limiting, and reauthentication.
- **OWASP Password Storage Cheat Sheet**: KDF selection, salt, pepper, and parameter upgrades.
- **OWASP Forgot Password Cheat Sheet**: reset tokens and recovery workflows.
- **OWASP ASVS**: translating password, session, and authentication requirements into verification criteria.
- **Official documentation for Argon2, scrypt, bcrypt, or PBKDF2** and maintained implementation libraries: to configure parameters properly for the target environment.

When applying to a real product, check current standard versions, legal/contractual requirements, platform capabilities, and real attack data. Policies must be reviewed periodically based on incidents, usability, and control quality across the entire credential lifecycle.
