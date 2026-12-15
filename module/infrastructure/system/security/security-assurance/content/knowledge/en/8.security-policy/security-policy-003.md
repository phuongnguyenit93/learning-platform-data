# Password Policy in Security Assurance

## 1. What Is a Password Policy and Why Does It Need Evidence?

A **password policy** is a set of principles, requirements, responsibilities, and operational rules governing **the creation, usage, verification, storage, recovery, and handling of passwords** in a system. Policy does not merely tell users to "pick a strong password"; it specifies **what the system must do**, **who is accountable**, and **what evidence** suffices to confirm those controls operate.

In the **Security policy** chapter of the **SECURITY_SECURITY_ASSURANCE** module, this topic connects risk analysis, translating security objectives into requirements and security controls, testing/auditing, handling findings, and sustaining continuous security assurance across development and operations.

For example, a learning platform built with Java/Spring Boot serves students, instructors, administrators, and integrated services. Users may sign in with local passwords, through an Identity Provider (IdP), or both. If documentation merely states "Passwords must be secure" without knowing whether registration blocks compromised passwords, whether the database stores proper hashes, whether login APIs rate-limit guessing, or whether forgot-password flows can be abused, then **we cannot conclude that security objectives are met**.

### Learning Outcomes

After this lesson, learners can:

1. Explain the objectives, scope, and roles related to a password policy.
2. Build a policy baseline grounded in **risk** and modern authentication guidance rather than burdensome rules with little security payoff.
3. Distinguish password policy from **password hashing**, **MFA**, **session security**, **account recovery**, and **machine secrets management**.
4. Translate a policy rule into **requirement → control → test/evidence → finding → risk decision**.
5. Implement and verify core controls in a Java/Spring Boot application.
6. Maintain policy effectiveness across changes, incidents, audits, and exceptions.

> **Conclusions must stay within scope:** "For release X and the tested registration, login, and password reset flows, evidence E1–E5 shows requirements P1–P5 meet approved criteria." Never conclude "accounts cannot be compromised" simply because the registration form checks password length.

## 2. Scope: Which Passwords and Who Is Accountable?

Not every secret string is a "user password," and not every authentication system is managed directly by the application.

| Target or Mechanism | How Policy Should Apply | Accountability Boundary |
| --- | --- | --- |
| **Local account user passwords** | Specify length, blocklist, verification flow, hash storage, change/recovery, and attempt limits. | Application and local authentication platform bear direct responsibility. |
| **Admin / privileged staff passwords** | Password baseline plus stronger risk-based authentication, MFA/phishing-resistant MFA where appropriate, and reauthentication for sensitive actions. | IAM, system owners, and operations define administrative paths. |
| **SSO / IdP login accounts** | Password creation and verification policies are primarily enforced by the IdP; the app must validate tokens/assertions, role mapping, and session lifecycle. | Requires a **shared responsibility matrix** and evidence from both IdP and application. |
| **Support / emergency accounts** | Define special controls, least privilege, approved access, and auditing. | Requires an owner and periodically tested break-glass procedures. |
| **Service accounts / API keys / client secrets** | Do not mechanically apply human password rules; use secrets managers, workload identity, rotation/revocation, and scope limits. | Should have a dedicated **secrets management policy**. |
| **Passkeys / WebAuthn** | Do not apply traditional password mandates to passwordless authenticators; govern authentication, enrollment, and recovery policies. | Password policy alone cannot govern passwordless authentication. |
| **Device authenticator unlock PINs** | May unlock a local key on the device; not automatically equivalent to a server-verified password. | Apply distinct criteria matching the technology and authentication model. |

### Why Defining the System Boundary Matters

Suppose `learning-web` redirects users to an IdP to enter their password. The application **should neither receive nor store the IdP password**, yet it must still protect:

- Properly configured OIDC/SAML login flows.
- Token validation covering signature, issuer, audience, timestamps, and protocol context.
- Session creation and invalidation commensurate with risk.
- Mapping and revoking student/instructor roles when permissions change.
- Appropriate evidence for account recovery and policy enforcement **on the IdP side**.

Saying "the IdP is certified" does not prove password or session policies **in the organization's tenant** are configured properly. Conversely, if a system uses no local passwords, do not file a false finding claiming the application lacks a `PasswordEncoder`.

## 3. Assets, Threats, and Security Objectives

Password policy must be justified by **risk assessment**. A password is one authentication factor; by itself, it cannot stop every form of account takeover.

| Asset / Objective | Threat Scenario | Consequence | Control Direction |
| --- | --- | --- | --- |
| **Student accounts** | Credential stuffing using passwords leaked from other services. | Exposure of personal details, viewing coursework, altering account data. | Compromised-password blocklist, rate limiting, anomaly detection, appropriate MFA. |
| **Instructor accounts** | Phishing steals the password, enabling unauthorized access to class records. | Exam leaks, grade tampering. | Phishing-resistant MFA where needed, session controls, auditing, object-level authorization. |
| **Passwords in database** | Attacker obtains a database dump containing plaintext or weakly hashed passwords. | Offline password cracking, mass account compromise. | Salted password hashing with strong parameters; protect DB and backups. |
| **Login endpoint** | Trying many passwords against one or multiple accounts. | Account takeover, overload, locking out legitimate users. | Risk-based throttling/rate limiting, password spraying detection, anti-abuse. |
| **Forgot-password flow** | Attacker exploits email enumeration or weak recovery tokens. | Account takeover without knowing the old password. | Random, short-lived, single-use tokens, attempt limits, non-enumerating responses. |
| **Authenticated sessions** | Session/token stolen despite a strong password. | Session hijacking and unauthorized actions. | Session protection, revocation, reauthentication for sensitive operations. |
| **Admin accounts** | Privileged account phished or reusing passwords. | Broad impact across students, configuration, and sensitive data. | Strong authentication, privilege restrictions, logging/auditing, and approvals. |

### Example Risk Scenarios

> **RISK-PWD-01:** A student reuses a password leaked from another service. An attacker obtains a credential list, attempts login via `POST /auth/login`, and gains access if not blocked or detected, exposing personal data and course records.

Another scenario:

> **RISK-PWD-02:** An attacker obtains a copy of the `users` table holding password hashes. If the application uses a fast general-purpose hash or overly weak parameters, the attacker can crack passwords offline at high speed, compromising many accounts.

These two scenarios **require different controls**. Requiring special characters in passwords does not fix a fast hash; adding Argon2id does not stop credential stuffing with already-known passwords.

## 4. Distinguishing Policy, Standard, Procedure, and Technical Control

Governance documentation needs clear layers to avoid being either too vague or unmaintainable.

| Layer | Role | Example |
| --- | --- | --- |
| **Security policy** | Establishes objectives, principles, accountability, and mandatory conditions. | "Passwords must be protected in transit, at rest, during verification, and during recovery." |
| **Password standard / baseline** | Translates policy into testable, uniformly applied criteria. | "Single-factor passwords require at least 15 characters; systems support at least 64 characters." |
| **Procedure** | Guides execution for account creation, forgot-password handling, incidents, and exceptions. | "Upon valid reset request, issue a single-use, time-bounded token over a verified approved channel." |
| **Technical control** | Specific implementation in the app, IdP, or infrastructure. | `PasswordEncoder`, blocklist, rate limiter, reset-token store. |
| **Assessment criteria** | Explicitly states what passes verification. | "Blocklisted passwords are rejected server-side; password hashes are never plaintext." |
| **Evidence** | Recorded and traceable proof. | Test reports, config snapshots, reviews, controlled logs, retest results. |

A governance rule like "require MFA for admins" may live in an overarching **authentication policy** referenced by the password policy. Avoid cramming every identity control into a password composition checklist.

## 5. Password Creation Principles Aligned with Modern Practice

Modern guidance—notably the **NIST SP 800-63B** and **OWASP** series—prioritizes sufficient length, blocking common/compromised passwords, throttling online guessing, supporting password managers, and eliminating arbitrary composition rules with poor security return. **In formal deployment**, governance teams must verify current guidance versions, applicable obligations, and organizational risk rather than treating the illustrative figures below as universal regulations.

### 5.1. Prioritize Length Over Arbitrary Complexity Formulas

Length increases the guessing space, especially for passphrases with unpredictable components. An illustrative baseline aligned with current guidance trends:

- **Single-factor passwords:** set a **minimum of 15 characters** for new passwords.
- **Passwords used with multi-factor authentication:** guidance may permit a lower minimum, such as **8 characters** under corresponding conditions; an organization may still mandate a longer uniform baseline. Verify whether MFA is truly enforced across **every login and recovery path** before relying on that condition.
- **Allow a maximum length of at least 64 characters**; never silently truncate long passwords or impose arbitrary small caps that break passphrases.
- **Allow spaces and valid printable characters**; support Unicode per design and applicable standards, consistently between registration and verification.

These thresholds are **illustrative learning baselines**. They must not be misread as "any 15-character string is guaranteed safe" or "with MFA, 8 characters is always enough for any system." Quality also depends on predictability, reuse, breach exposure, and recovery paths.

**Example:** A long passphrase that is a famous quote or appears in breach lists can still be guessed quickly. A short complex string that is reused still fails against credential stuffing. Therefore, **length + blocklist + rate limiting + risk-based MFA** outperforms forcing every user to include one uppercase letter, one digit, and one symbol.

### 5.2. Do Not Impose Arbitrary Composition Rules

Avoid forcing rigid combinations of uppercase, lowercase, digits, and special characters without a clear risk rationale. Such rules encourage predictable patterns like appending `1!` at the end while hindering password managers and passphrases.

Instead, check **length**, a **banned password blocklist**, well-founded technical constraints, and optionally display helpful guidance. If organizational policy imposes other mandatory rules, document the rationale, scope, authority, and verification method rather than silently bypassing them.

### 5.3. Do Not Mandate Periodic Password Changes Without Cause

Forcing password rotation every 30/60/90 days mechanically encourages predictable sequential variations and raises support overhead. Prefer **changing or revoking credentials upon evidence or reasonable likelihood of exposure, signs of compromise, anomalous activity, or approved special requirements**.

This **does not** mean passwords remain valid forever regardless of incidents. Upon credential leaks, role changes, suspicious account recovery, or authentication compromise, trigger response procedures, reset/revocation, and active session review.

### 5.4. Support Password Managers and Pasting

- Allow **pasting** into password fields; never block password manager autofill.
- Support usable password entry/confirmation; a show/hide toggle can help when device privacy is respected.
- Avoid password hints that reveal structure or security questions with easily researched answers.
- Never store passwords in URLs/query strings, analytics events, logs, crash reports, or emails.
- Never silently "alter" passwords by trimming leading/trailing spaces, changing case, truncating, or stripping characters without a published, consistently applied rule.

### 5.5. Unicode and Technical Limits

In Java, `String.length()` counts **UTF-16 code units**, which do not always match user-perceived characters. When enforcing length thresholds, **define the counting method**, validate server-side, and test emoji/combining characters. If using Unicode normalization (e.g., NFC), apply it consistently per the chosen standard to avoid unexpected transformations that lock users out.

Systems also need an upper input bound large enough to prevent **CPU/memory abuse/DoS** during expensive hashing while still **accepting at least the published maximum**. Never silently truncate long passwords and authenticate a different string than the user entered.

## 6. Password Blocklists: Blocking Easily Attacked Passwords

A **password blocklist** is a set of passwords rejected during **creation or change**, typically covering common passwords, breached passwords, context-predictable strings, or unsafe patterns. The goal is not scoring password "beauty," but rejecting choices with clear exposure risk.

| Category to Check | Illustrative Type (Not Real Passwords) | Rationale |
| --- | --- | --- |
| Common passwords | Familiar strings appearing in top breach lists. | Tried first in online/offline attacks. |
| Breached passwords | Passwords observed in credible compromise datasets. | Attackers replay them across services. |
| Service-predictable strings | Product/org name + year + symbol. | Easy contextual guessing. |
| Default values | Installer or test-environment default passwords. | Attackers know them from public docs. |
| Simple variants of username/account info | Repeated username or common suffixes. | Easily guessed from known account data. |

**Enforce server-side** on registration and password change/reset. Client-side feedback helps UX but is not a security barrier: clients can bypass JavaScript and call APIs directly.

### Data Protection Rules When Checking Blocklists

- Never send **plaintext passwords** to arbitrary third parties to ask "is this leaked?" Use an internal list or a properly evaluated privacy-preserving lookup protocol.
- If using k-anonymity or hash-prefix lookup APIs, assess the **lookup channel's threat model**, exposed metadata, and result authenticity.
- Never log rejected password values to "analyze user behavior."
- Keep the blocklist updated, protect its integrity, and define fallback behavior if the checker service is temporarily unavailable.
- Never treat a blocklist as a substitute for MFA, throttling, anomaly detection, or credential-stuffing incident response.

Policy should distinguish **evidence that the blocklist is up to date** from **evidence that all existing passwords are safe**. Checking blocklists only on password change does not prove multi-year-old accounts are free of weak passwords; legacy accounts require a separate risk-governance plan.

## 7. Password Storage and Verification: Server Accountability

Even a long password is unsafe if the database stores **plaintext** or unnecessary reversible encryption. For local password verification systems, foundational principles are:

1. **Never store passwords in plaintext** or in reversible encrypted form solely for login verification.
2. Use a **dedicated password hashing/KDF algorithm** with per-password salt and strong parameters (e.g., Argon2id where supported; scrypt, bcrypt, or PBKDF2 when dictated by requirements, libraries, and context).
3. Use a **unique random salt per password** per algorithm design, never one static application-wide salt.
4. Select **work factor / memory and time cost** based on current guidance, threat model, and real infrastructure benchmarks—never treat an old constant as permanent.
5. Store **algorithm identifier and parameters** with the hash in a supported format; design an upgrade path when algorithms or parameters become insufficient.
6. Restrict access to databases, backups, and supporting systems; hashes remain sensitive data and must not appear in logs or dashboards.

### How Do Hashing, Encryption, Salt, and Pepper Differ?

| Term | Role | Note |
| --- | --- | --- |
| **Password hash / KDF** | Converts a password into a verification value via intentionally resource-intensive computation. | Never use fast hashes like plain SHA-256 to store passwords. |
| **Salt** | Per-password random value reducing gains from identical user passwords and precomputed tables. | Not secret; typically managed alongside the hash by the algorithm/library. |
| **Pepper** | Additional shared secret kept at the app/KMS/HSM tier in certain hashing designs. | Optional control requiring lifecycle governance; stored separately from DB with rotation/recovery planning. |
| **Encryption** | Transforms data so it can be decrypted with a key. | Appropriate for data needing decryption, **not a substitute** for password hashing in local authentication. |
| **Password manager** | Tool that generates, stores, and fills passwords for users. | Should be supported; distinct from the server password store. |

### Choosing Safe Algorithms and Parameters

**Argon2id** fits many modern systems well due to memory-hard and compute-cost defenses against offline cracking. Where compatibility or compliance mandates otherwise, PBKDF2 or another standard-approved option may be required. **Bcrypt** remains common and has byte-length input limits in many implementations; never silently truncate long passwords. When upgrading legacy systems, verify those limits and choose a sound migration strategy rather than inventing an unvetted multi-layer hash chain.

You cannot declare "bcrypt is safe because it uses 10 rounds" or "Argon2id is safe because the library returned a hash" without measuring **actual parameters**, load capacity, upgrade policy, and offline risk. Defend against **CPU/RAM exhaustion on login endpoints** while keeping the KDF costly enough to resist offline cracking.

### Upgrading Hashes Over Time

A storage design can embed prefix/version metadata and evaluate it on login:

- Verify using the algorithm/parameters matching the stored hash.
- If verification succeeds and approved config requires an upgrade, **re-hash the verified plaintext password** with the new parameters and safely replace the stored verifier.
- Never "upgrade" by wrapping an old hash in a second KDF and claiming equivalence to re-hashing the password.
- If credentials may be compromised or can no longer be safely verified, use an appropriate **reset/reauthentication** flow instead of retaining them.

Migration logic must have **migration and rollback tests**; a password encoder config change must not inadvertently lock out users en masse.

## 8. Login: Resisting Guessing and Account Takeover

A securely stored password can still be attacked via **online guessing**, **credential stuffing**, **password spraying**, **phishing**, or reuse after a breach. Therefore, password policy must be backed by **authentication controls**.

| Control | Purpose | What to Evaluate |
| --- | --- | --- |
| **Rate limiting / throttling** | Slow down rapid password guesses. | Limits per account, IP/device/risk; prevent bypass via distributed requests. |
| **Anomaly detection** | Spot mass login failures, password spraying, unusual logins. | Detection rate, false positives, escalation path, and telemetry. |
| **MFA** | Reduce reliance on a compromised password alone. | Are factors genuinely independent? Do recovery/legacy paths bypass MFA? |
| **Phishing-resistant authentication** | Mitigate credential theft via fake login pages. | WebAuthn/passkey or suitable method for high-risk accounts. |
| **Session management** | Protect access after login, not only before login. | Cookie flags, expiration, revocation, CSRF protection per model, reauthentication. |
| **Generic error & timing hygiene** | Limit account enumeration via responses/timing. | Login and recovery avoid obvious enumeration signals. |
| **Authentication event logs** | Trace suspicious activity without leaking secrets. | Actor/reference, outcome, timestamp, source, redaction, and retention. |

**Permanently locking accounts after a few failed attempts** creates a denial-of-service risk where attackers deliberately lock out legitimate users. Policy should consider **bounded throttling, backoff, risk-based checks, and self-recovery** rather than relying solely on hard lockouts.

### Distinguishing Attack Techniques

- **Online brute force:** testing many candidates against one or more accounts at the login endpoint.
- **Password spraying:** trying a few common passwords across many accounts to evade per-account thresholds.
- **Credential stuffing:** replaying username/password pairs leaked elsewhere.
- **Offline cracking:** attacker possesses the hashes and tests candidates locally; login rate limits **do not apply** to offline cracking.
- **Phishing / session theft:** stealing credentials or active sessions directly; password length or strong hashing **does not solve this alone**.

Consequently, a report stating "login is rate-limited" is not evidence that database hashes are strong; and "hashed with Argon2id" is not evidence against credential stuffing.

## 9. Password Lifecycle: Creation, Change, Reset, Revocation

Each stage carries distinct goals and vulnerabilities. Policy must cover public APIs as well as support/operational workflows, not just the primary web UI.

### 9.1. Account Creation and Initial Password Setup

- Provide clear guidance on length, blocklists, and password managers.
- Validate **server-side**, not just in UI; never store password values in request logs or analytics.
- When onboarding via invitation, issue a **random, short-lived, purpose-bound invitation token** rather than emailing a long-lived default password.
- Avoid giving all new accounts an identical default password usable directly in production.
- Verify control of recovery addresses/channels before permitting resets through those channels.

### 9.2. Changing Password While Signed In

For appropriate risk levels, require **reauthentication** or additional verification per policy. New passwords must pass the same length/blocklist checks; send a safe confirmation notice with instructions to report unauthorized changes. Distinguish password changes from email/MFA changes; each carries different risk and controls.

### 9.3. Forgot Password (Account Recovery)

A secure reset flow verifies **whether the requester controls the account**, rather than trusting knowledge of a username/email:

1. Return sufficiently generic responses so attackers cannot easily enumerate existing accounts.
2. Rate-limit reset requests and verifications to prevent email/SMS channel abuse.
3. Issue a **random, unpredictable, single-use, short-lived reset token bound to the user and purpose**; store it safely (e.g., hashed) to limit damage if the token store is accessed.
4. Deliver resets only through channels verified under organizational process; keep tokens out of logs, analytics, referers, or publicly shared URLs.
5. On valid token submission, enforce password policy on the new password, store its dedicated hash, and **consume the token atomically** to prevent concurrent replay.
6. Notify the user of the change and handle active sessions per policy, prioritizing revocation of potentially compromised sessions/credentials.
7. Design support workflows for users who lose both recovery channels and MFA without creating a **backdoor** based on easily researched security questions.

An **email reset link** is common for recovery, yet it is not automatically equivalent to phishing-resistant MFA; assess email compromise risk and tailored protections for privileged accounts.

### 9.4. Suspected Password Exposure

Procedures must define **triggers** (breach notice, anomalous logins, confirmed compromise), incident commander, targeted reset/session revocation steps, credential-reuse checks, post-login activity investigation, applicable notifications, and closure evidence.

If database hashes may have been exposed, beyond issuing resets as needed, assess the **hash algorithm and parameters** active at exposure time, affected scope, backups, offline brute-force feasibility, and MFA coverage. Never declare "hashed so there is no risk" without sufficient configuration and data evidence.

## 10. Dedicated Policies for Privileged and Machine Accounts

Accounts capable of high impact when compromised require **higher authentication assurance**, not just adding a few extra characters to a password.

### Admin and Support Accounts

| Risk | Policy-Aligned Measures | Collectibles / Evidence |
| --- | --- | --- |
| Phishing or password reuse | Phishing-resistant MFA where feasible, device and session governance. | IAM policies, login test results, access reviews. |
| Excessive privileges | Least privilege, separating admin accounts from daily-use accounts. | Role inventory, production privileges, approval records. |
| Sensitive action abuse | Reauthentication, dual approval where appropriate, auditing. | Negative/privileged path tests, audit trails. |
| Forgotten emergency accounts | Restricted custody/access controls, drills, and alerting. | Break-glass register, exercise reports, alerts. |
| Unrevoked access on departure | Lifecycle IAM: disable/deprovision and revoke sessions. | Offboarding records, access reviews, revocation tests. |

### Service Accounts, API Keys, and Automation

Do not force machine-to-machine systems to "manually rotate passwords every 90 days" when better alternatives exist such as **workload identity**, short-lived credentials, and automated rotation. These accounts require a dedicated policy covering provisioning, secret scope, storage in a **secrets manager**, access controls, auditing, secret-leak response, and decommissioning.

If a database still requires a service-account password, generate it with sufficient entropy and manage it as a system secret. Never use human recovery methods like security questions or email resets for machine secrets.

## 11. Building a Password-Policy Baseline for a Learning Platform

The table below is an **illustrative internal baseline for learning**, not an organizationally approved default policy. Labeling rules `PWD-01`…`PWD-12` aids assessment traceability. Real adoption requires tailoring to actual features, IdP, risks, chosen guidance, and specific obligations.

| ID | Illustrative Standard Requirement | Verification Criteria |
| --- | --- | --- |
| **PWD-01** | Single-factor local passwords have **at least 15 characters**; if policy permits another threshold with MFA, document the decision and verify no bypass paths exist. | Server-side length tests at registration/change/reset, plus MFA evidence when exceptions apply. |
| **PWD-02** | Support maximum lengths of **at least 64 characters**, allow paste/password managers; no silent truncation. | Boundary-length tests and re-authentication with the exact long password. |
| **PWD-03** | No arbitrary uppercase/digit/symbol composition rules; support passphrases/spaces and Unicode per published rules. | Valid character tests and consistent client/server length counting. |
| **PWD-04** | New passwords are checked against common, predictable, or breached password lists via an approved method. | Blocked/allowed tests, blocklist source/update review, password protection during lookup. |
| **PWD-05** | No periodic rotation purely on elapsed time unless justified/mandated; mandatory response on signs of compromise. | Reconcile IAM policy, reset triggers, and change records. |
| **PWD-06** | Server stores password verifiers using a **dedicated salted password hash/KDF** with approved baseline parameters; no plaintext. | Review encoder config, synthetic hash samples, schema, code paths, migration tests. |
| **PWD-07** | Login implements guessing limits and credential-stuffing/spraying detection aligned with risk. | Rate-limit/abuse tests, telemetry, and alert exercises. |
| **PWD-08** | Admin paths and sensitive actions use additional authentication, MFA, and authorization checks per threat model. | Access-control tests, policy configs, negative MFA/recovery tests. |
| **PWD-09** | Reset tokens are unpredictable, bound to purpose/account, time-limited, single-use; recovery avoids unnecessary enumeration. | Token lifecycle tests, concurrency tests, enumeration review. |
| **PWD-10** | Passwords/reset tokens never appear in app logs, analytics, tickets, or improper URLs; transport is protected. | Redaction tests, access log reviews, TLS config assessment. |
| **PWD-11** | After compromise/password change, handle sessions/tokens and notifications per approved policy. | Revocation/reauthentication tests, audit samples, incident playbook. |
| **PWD-12** | Every requirement has an owner, evidence tied to build/IdP version, authorized findings/exceptions, and review schedule. | Traceability matrix, risk decisions, evidence register, review records. |

### Short Policy Statement Sample

> **POL-PWD (illustrative):** Every password-based authentication component in organizational scope must enforce approved password quality criteria; passwords must be protected during entry, transit, storage, verification, and recovery. Passwords must never be stored in plaintext or disclosed via logs or user support. Guessing prevention and detection must be commensurate with risk. Exceptions require justification, authorized approval, an expiration date, and monitoring. Control owners are responsible for supplying verification evidence at release and after significant changes.

This paragraph provides **direction**—it cannot stand alone without baselines and procedures. Assessors must see **policy, actual configuration, and test results** together.

## 12. DFD: Trust Boundaries of Login and Recovery

A data flow diagram helps pinpoint where passwords might leak or authentication decisions might be bypassed:

```mermaid
flowchart LR
    U["E1: User"] -->|"F1: HTTPS login / reset request"| WEB["P1: Auth API"]
    subgraph TBAPP["TB-APP: Internal application auth boundary"]
        WEB -->|"F2: Verify credential"| AUTH["P2: Auth service"]
        AUTH -->|"F3: Read password hash, account state"| DB[("D1: Account DB")]
        DB -->|"F4: Hash + status"| AUTH
        AUTH -->|"F5: Counter / abuse signal"| RL["P3: Rate limiter"]
        AUTH -->|"F6: Audit event (no secrets)"| AUD[("D2: Security event store")]
        WEB -->|"F7: Create reset request"| RESET["P4: Reset workflow"]
        RESET -->|"F8: Store token hash and expiry"| TOKEN[("D3: Reset token store")]
    end
    AUTH -->|"F9: Auth result"| WEB
    WEB -->|"F10: Response or session"| U
    RESET -->|"F11: Controlled reset notice"| MAIL["E2: Mail provider"]
    MAIL -->|"F12: Link to user"| U
```

The diagram is **simplified** for illustration. Real session/token flows, mail providers, rate limiters, and reset stores may differ. Points to evaluate:

- **Client → Auth API:** HTTPS, no password logging, reasonable input bounds.
- **Auth service → Account DB:** least-privilege DB permissions, hashes and parameters only, no plaintext or password-read APIs.
- **Auth service → Rate limiter:** prevent multi-instance bypass and lockout DoS; signals spanning multiple usernames/IPs.
- **Reset workflow → Token store:** secure tokens, single-use, expiration; atomic consumption.
- **Application → Email provider:** secure email/link content, data scope, obligations, and provider assessment.
- **Post-login/reset sessions:** must be modeled separately where critical, as password policy alone does not govern sessions.

**Never draw plaintext passwords into data stores**—depict only the input flow into the verifier. When threat modeling, add assumptions about networks, token stores, logs, support tools, and non-standard recovery paths.

## 13. Java/Spring Boot Example: Server-Side Enforcement

Suppose `learning-platform-auth` protects local accounts with Spring Security. Separate **validation policy**, **password encoder**, **data store**, **throttling**, and **recovery** so each control can be tested independently.

### 13.1. Configuring Password Hashing

In Spring Security, `PasswordEncoder` provides `encode(...)` and `matches(...)`. Example:

```java
@Service
public final class LocalCredentialService {
    private final PasswordEncoder passwordEncoder;
    private final AccountRepository accounts;
    private final NewPasswordPolicy newPasswordPolicy;

    public LocalCredentialService(
            PasswordEncoder passwordEncoder,
            AccountRepository accounts,
            NewPasswordPolicy newPasswordPolicy) {
        this.passwordEncoder = passwordEncoder;
        this.accounts = accounts;
        this.newPasswordPolicy = newPasswordPolicy;
    }

    @Transactional
    public void createLocalAccount(String username, String rawPassword) {
        newPasswordPolicy.checkOrThrow(rawPassword);

        // Persist only a password verifier, never rawPassword.
        String encoded = passwordEncoder.encode(rawPassword);
        accounts.save(new Account(username, encoded));
    }

    public boolean matchesStoredCredential(Account account, String rawPassword) {
        return passwordEncoder.matches(rawPassword, account.getPasswordHash());
    }
}
```

This is an **illustrative snippet**, not a complete account-creation flow. `AccountRepository`, `Account`, and `NewPasswordPolicy` are project-defined types. Production code must handle identity checks, username uniqueness, account state, transactions, email verification, KDF configuration, login limits, and error handling.

**Assurance point:** `passwordEncoder.encode(...)` is meaningful only if the `PasswordEncoder` bean uses an **appropriate password-hashing algorithm**, strong parameters, versioned hash storage, and tests confirming the database never stores plaintext. Never assume every interface implementation is safe; for instance, `NoOpPasswordEncoder` exists only for special/test contexts and **must never be used for production passwords**.

### 13.2. Separating Password Quality Validation

A server-side policy validator can separate length, input bounds, and blocklist checks:

```java
public final class NewPasswordPolicy {
    private static final int MIN_CODE_POINTS = 15; // Example: password-only path
    private static final int MAX_CODE_POINTS = 1024; // Resource-abuse bound, not a truncation
    private final BlockedPasswordChecker blocklist;

    public NewPasswordPolicy(BlockedPasswordChecker blocklist) {
        this.blocklist = blocklist;
    }

    public void checkOrThrow(String password) {
        if (password == null) {
            throw new PasswordPolicyException("Invalid password");
        }

        int length = password.codePointCount(0, password.length());
        if (length < MIN_CODE_POINTS || length > MAX_CODE_POINTS) {
            throw new PasswordPolicyException("Password length outside policy");
        }

        if (blocklist.isBlocked(password)) {
            throw new PasswordPolicyException("Password is not allowed");
        }
    }
}
```

`BlockedPasswordChecker` and `PasswordPolicyException` are also **illustrative types**. The code represents only **two requirements** in a password policy and is not a complete password verifier. Additional implementation points to evaluate:

- `MIN_CODE_POINTS` is the baseline **for the single-factor path in this example**, not an automatic default for all SSO/MFA flows.
- Counting **Unicode code points** is a technical rule that must be **published and applied consistently**; combining characters can make code-point counts differ from perceived characters.
- `MAX_CODE_POINTS=1024` is an illustrative abuse cap exceeding the 64-character minimum support floor; assess memory, transport size, and KDF cost.
- If applying Unicode normalization, apply a consistent rule prior to blocklist/hashing/verification so registration and login behave identically.
- Never include passwords in exception messages, logs, metric labels, or tracing spans.
- Blocklist checks must not send plaintext to arbitrary services; define proper fallback behavior when the checker is unavailable.
- Never place hardcoded test passwords in docs as real credentials and reuse them in production.

### 13.3. Login Is Not Just `matches()`

Secure authentication places password verification inside an **authentication pipeline** managing account state, attempt limits, security event logging, policy-driven MFA, and secure session creation. Never invoke `matches()` directly on arbitrary input in a public endpoint lacking rate limiting, generic errors, and monitoring.

In many Spring Security applications, configure the **standard authentication framework/provider flow** rather than reimplementing authentication inside controllers. Inspect legacy API and mobile paths so no endpoint bypasses part of the policy.

### 13.4. Migrating Legacy Hashes

If a system holds multiple hash formats, store an algorithm/version prefix and select the corresponding verification strategy. Once `matches(...)` succeeds under an older configuration, upgrade the hash using the verified password available during that login via a designed mechanism. Migration requires tests on old and new accounts with synthetic data; never extract plaintext in production for "bulk conversion."

## 14. Traceability Matrix from Policy to Security Assurance

Instead of claiming "password policy is implemented," specify **claims, criteria, controls, tests, and evidence**:

| Policy / Requirement | Related Risk | Control Owner / Control | Verification | Needed Evidence |
| --- | --- | --- | --- | --- |
| `PWD-01/02`: length & no silent truncation | Guessable passwords, verification mismatch | Auth engineering: server validation | Boundary tests at 14/15/64/65 chars and long inputs per baseline | Build-linked report, policy/config snapshot |
| `PWD-03`: consistent valid characters | User lockouts from bad Unicode handling | Auth engineering: input handling | Test spaces, Unicode, normalization, paste paths | API tests, UX review |
| `PWD-04`: blocklist | Credential stuffing, common passwords | Security/auth: blocklist checker | Test breached & valid passwords, checker availability | Test report, blocklist update source, error handling |
| `PWD-06`: salted hash/KDF | Offline cracking after DB leak | Auth engineering: encoder, DB controls | Code/config review, hash format, unique salt, migration, work factor | Secure review, synthetic hash tests, configs |
| `PWD-07`: guessing resistance | Brute force/spraying | IAM/platform: rate limiter & alerts | Distributed request tests, multi-account tests, limits/backoff | Load/security tests, alert exercises |
| `PWD-08`: MFA where required | Phishing/admin takeover | IAM/security: MFA policy | Negative bypass tests, admin login, recovery | IAM policies, access reviews, test artifacts |
| `PWD-09`: secure reset | Account takeover via recovery | Auth engineering: reset workflow | Token expiry/replay, concurrency, enumeration, rate limits | Reset test report, token design review |
| `PWD-10`: no secrets in logs | Token/password disclosure | SRE/security: logging/redaction | Log tests on failed login, reset, exceptions, tracing | Redacted log samples and configs |
| `PWD-11`: revoke on compromise | Attacker retains session | IAM/auth: session revocation | Reset/compromise scenarios, session invalidation | Integration tests, incident runbook |
| `PWD-12`: governance | Control drift/exceptions | Risk owner/GRC: assurance process | Inspect risk register, owners, exceptions, freshness | Decision records and reassessment logs |

**Passing one test does not prove the entire policy.** Blocking 7-character passwords in UI does not prove the API blocks them; using Argon2id does not prove reset tokens are single-use; having MFA does not prove recovery flows cannot bypass MFA.

### Abbreviated Assurance Case

**Claim:** Local account passwords are never stored or exposed in plaintext and cannot be guessed online at arbitrary speed under approved test conditions.

**Argument:** At registration/reset, the server stores only dedicated salted KDF hashes with appropriate parameters; authentication endpoints enforce throttling and telemetry; secrets are excluded from logs. **Evidence:** encoder configs, code reviews, synthetic hash and unique-salt tests, rate-limit tests, log redaction tests, plus build and environment references.

**Limitations:** Results do not prove every password has high entropy, do not eliminate phishing, do not guarantee future resistance against offline cracking if DB hashes leak under advancing hardware, and do not verify out-of-scope IdP services.

## 15. Acceptance Test Suite for Password Policy

### 15.1. Password Creation and Change

| Test ID | Scenario | Expected Outcome |
| --- | --- | --- |
| `TC-PWD-01` | Password-only registration with a **14-character** password per published counting rule. | Server rejects per `PWD-01`. |
| `TC-PWD-02` | Registration with a 15-character passphrase not on the blocklist. | Processed normally when other registration conditions are valid. |
| `TC-PWD-03` | Passwords of **64 characters** and longer within supported bounds. | Not silently truncated; subsequent login works with exact password. |
| `TC-PWD-04` | Spaces and Unicode/combining characters per policy. | Accepted or rejected consistently with published rules, without silent mutation. |
| `TC-PWD-05` | Blocklisted password regardless of length/complexity. | Rejected; secret is not written to logs. |
| `TC-PWD-06` | Bypass UI and call create/change password APIs directly. | Server enforces the exact same policy. |
| `TC-PWD-07` | Inspect DB after registration/change with synthetic password. | Only proper verifier stored, no plaintext; distinct hashes when salts differ. |
| `TC-PWD-08` | Legacy user with valid legacy hash. | Verifies/migrates per policy without exposing passwords or locking out accounts unexpectedly. |

**Note on character-count tests:** Use controlled synthetic data and explicitly count code points if that is the baseline rule; never rely on `String.length()` to infer user-perceived Unicode length.

### 15.2. Login and Abuse Prevention

| Test ID | Scenario | Expected Outcome |
| --- | --- | --- |
| `TC-PWD-09` | Multiple wrong-password requests against one account. | Throttling/backoff per approved thresholds, no secret leakage. |
| `TC-PWD-10` | Testing a few passwords across many accounts (controlled spraying simulation). | Appropriate multi-account limits/detection, not solely per-username limits. |
| `TC-PWD-11` | Existing versus nonexistent username. | Responses do not easily leak status via body/error codes; evaluate timing where feasible. |
| `TC-PWD-12` | Admin account logs in with right password but missing required MFA. | Access denied on that flow; inspect legacy/recovery paths. |
| `TC-PWD-13` | Successful login, logout, password change, or compromise report. | Sessions/tokens are handled per policy and lifespan rules. |

When testing guessing resilience, execute only within **authorized environments and scope** to avoid locking out real users or causing a production DoS.

### 15.3. Reset and Incident Handling

| Test ID | Scenario | Expected Outcome |
| --- | --- | --- |
| `TC-PWD-14` | Request reset for existing and nonexistent accounts. | Avoid enumeration via response/notifications; preserve anti-abuse controls. |
| `TC-PWD-15` | Submit invalid, expired, already-consumed, or wrong-purpose reset token. | Rejected; password remains unchanged. |
| `TC-PWD-16` | Send two concurrent reset requests with the same token. | At most one request succeeds; no race condition permits reuse. |
| `TC-PWD-17` | Valid reset submitting a blocklisted new password. | Invalid password rejected; token/state behaves per verified design. |
| `TC-PWD-18` | Inspect app logs/traces/emails and reset errors. | Neither password nor reset token appears where prohibited; delivery channel protected. |
| `TC-PWD-19` | Drill for suspected credential compromise. | Owner, notifications, revocation, evidence, and closure decision are demonstrated. |

### Evidence Criteria

Each test should record **requirement ID, build/commit, IAM/encoder/rate-limit config, environment, method, synthetic data, timestamp, result, and executor/tool**. Never retain real user plaintext passwords or live reset tokens in artifacts. A report saying `18/19 PASS` is inadequate if the single FAIL involves admin account recovery.

## 16. Auditing and Observing Operational Effectiveness

When verifying **operating effectiveness**, assessors must inspect not only code/configs, but also execution workflows, logs, and operational responses.

| Audit Area | Question | Suitable Evidence |
| --- | --- | --- |
| **Policy ownership** | Which baseline is active? Who approved it? Where do local vs. IdP rules apply? | Policy/version, scope, approvals, exception register. |
| **Password hashing** | Are algorithms, parameters, and migrations controlled? | Code/config reviews, tests, restricted config inventory. |
| **Registration/reset** | Do all API paths share consistent validation? | Route inventory, negative tests, legacy/mobile reviews. |
| **Login defense** | How is rate limiting enforced across instances, against spraying, and without harmful lockouts? | Configs, tests, alert coverage, incident exercises. |
| **MFA/privileged** | Can admins bypass MFA? Who governs break-glass? | IAM configs, access reviews, drill results. |
| **Log hygiene** | Are passwords, reset tokens, or access tokens leaking into SIEM/tickets/logs? | Controlled log samples, redaction tests, access reviews. |
| **Incident handling** | Have compromise incidents been logged, handled, and retested? | Incident tickets, decision records, closure evidence. |
| **Provider assurance** | Are IdP/email providers fulfilling their share of responsibility? | Due diligence, report scope, shared responsibility, contract requirements. |

Evaluations **must specify observed samples and timeframes**. An independent scoped audit increases confidence but does not prove no credential can ever leak in the future. Reports must explicitly state **exceptions, residual risks, and unassessed components**.

## 17. Accountability and Policy Exception Governance

| Role | Responsibility in Password-Policy Assurance |
| --- | --- |
| **Security policy owner / IAM owner** | Establish baseline, scope, approve standard updates within authority, monitor enforcement. |
| **Risk owner / business owner** | Assess account-takeover impact, decide treatment or accept risk within delegated authority. |
| **Application / auth engineering** | Implement validation, hashing, reset, login flows, session integration, testing, and fixes. |
| **Platform / SRE** | Manage IdP/rate limiting/secrets/telemetry and owned production configs; support incidents. |
| **Security assessor / GRC** | Verify requirements and controls, gather evidence, file findings, track exceptions and assurance program. |
| **Support / helpdesk** | Execute approved identity-support workflows, avoiding identity checks using easily researched details. |
| **Privacy / legal / third-party owner** | Review data obligations, provider responsibilities, and contractual/assessment artifacts where relevant. |
| **Internal audit** | Independently evaluate within assigned scope, reporting effectiveness and deviations without operating controls directly. |

**A password policy exception** is a specific case failing to meet the standard—for instance, a legacy system not yet supporting hash migration or an old integration imposing character limits. An exception is never valid merely because engineering marked a ticket "accepted."

Minimum exception records contain: affected system/account population, unmet requirement/control, rationale, evidence, risk scenario, risk rating, interim mitigations, owner, authorized approver, remediation deadline, expiration date, re-evaluation triggers, and closure verification criteria.

**Where mandatory laws, contracts, or internal rules disallow exceptions**, implement compliant controls or escalate per policy—never drop a requirement simply because fixing it is hard.

## 18. End-to-End Scenario: Learning Login Service Under Credential Stuffing

### Context

A Spring Boot learning platform uses local accounts for students and instructors, while admin accounts use SSO with MFA. During course registration hours, the SOC observes elevated failed logins targeting many user emails across multiple network sources; several accounts subsequently succeed from unusual contexts.

**Do not jump to conclusions:** elevated login failures could indicate credential stuffing, password spraying, client bugs, or another campaign. Collect and evaluate supporting evidence first.

### Risk Assessment and Controls

| Element | Example Assessment |
| --- | --- |
| **Risk ID** | `RISK-PWD-01` |
| **Asset** | Local student accounts, personal data, and course entitlements. |
| **Threat scenario** | Attackers test leaked credentials across many accounts to gain unauthorized login. |
| **Existing controls** | Salted password hashes, TLS, per-account attempt limits; no updated blocklist on new passwords. |
| **Current evidence** | Failed login audits, username and source distribution patterns, in-scope rate-limit tests. |
| **Unknowns** | How many accounts are compromised? Are limits bypassed across distributed IPs? Were issued sessions abused? |
| **Consequence** | Data exposure, unauthorized actions, heavy support load, and loss of trust. |
| **Suggested treatment** | Audit sessions and activity, protect suspect accounts, deploy multi-dimensional throttling/detection, blocklist, and targeted MFA. |

### Verifiable Action Chain

1. **Triage the event:** SOC and auth owner clarify signal sources; preserve protected evidence without sharing secret-bearing logs.
2. **Contain impact:** apply risk-based throttling/limits, monitor anomalous behavior, trigger targeted step-up auth or resets where warranted.
3. **Investigate accounts:** correlate login signals, sessions, data mutations, roles, and user impact within authorized scope.
4. **Remediate controls:** auth engineering adds blocklist checks and multi-dimensional credential-stuffing monitoring while guarding against lockout DoS.
5. **Verify:** run `TC-PWD-05`, `TC-PWD-09`, `TC-PWD-10`, `TC-PWD-13`, and related session/recovery tests on a specific build.
6. **Evaluate residual risk:** confirm control results and remaining gaps; present to the risk owner for next decisions.
7. **Sustain:** monitor metrics, review policy, and alert on shifting attack patterns or architectural changes.

**Key limitation:** If credential stuffing succeeds because users reused leaked passwords, raising Argon2id work factors **does not directly stop attackers from logging in with the exact valid password**. Every control must map to the risk scenario it actually mitigates.

## 19. Sustaining a Continuous Password Assurance Program

Password policies erode when products add login paths, change IdPs, add tenants, alter Spring Security configurations, or stop updating blocklists.

| Stage | Action | Evidence |
| --- | --- | --- |
| **Design** | Identify account types, threat scenarios, MFA/recovery needs, and baseline. | Risk assessment, policy approval, architecture review. |
| **PR / implementation** | Review validation, encoder, error paths, secret logging, and session handling. | Code reviews, unit/integration tests, threat-model references. |
| **CI / security testing** | Run boundary/negative tests, migration, reset token, and rate-limit checks. | Build-linked test artifacts, triaged security scans. |
| **Release gate** | Check critical requirements, open findings, exceptions, and production-equivalent config. | Assurance matrix, retests, release decision. |
| **Production** | Monitor guessing attacks, reset abuse, login anomalies, session revocation, and config drift. | Security events, SLIs/KRIs, alert tests, incident reviews. |
| **Periodic** | Review KDF algorithms/parameters, blocklists, evidence, providers, criteria, and UX. | Assessment updates, exception recertification, policy versions. |
| **Post-incident/change** | Re-examine assumptions, risk levels, control sufficiency, and evidence. | Reassessment records, remediation/retests, risk decisions. |

### KPIs / KRIs to Track

- **Percentage of create/change/reset password flows** verified against the same server-side baseline.
- **Percentage of local password verifiers** meeting the approved KDF/parameter baseline; backlog of legacy hashes awaiting migration.
- **Number of accounts with credential-stuffing indicators** investigated and handled per procedure (never conflate directly with confirmed compromises).
- **Percentage of privileged accounts with MFA and zero unapproved bypasses**.
- **Overdue password/reset/login findings and exceptions** segmented by risk severity.
- **Telemetry coverage** across logins, resets, session revocations, and critical event response times.
- **Percentage of evidence current for active builds, configs, and IdP policies** and reviewed on schedule.

Avoid KPIs like "100% of passwords are strong" if the organization lacks a trustworthy way to measure entropy across all passwords. Never store plaintext or reverse passwords simply to compute metrics.

### Reassessment Triggers

- Changes to authentication modules, IdP, Spring Security version, KDF library, algorithm, or parameters.
- New login/registration/reset APIs, mobile apps, social logins, or legacy accounts.
- Discovery of MFA bypasses, session bugs, reset-token reuse, credential log leaks, or security incidents.
- Mail/IdP provider updates to terms, recovery flows, or critical controls.
- Major new breach datasets, significant new attack techniques, or changes in asset sensitivity.
- Login abuse campaigns demonstrating existing rate limiting/monitoring is insufficient.
- New administrative features or expanded privileged-account scope.

A trigger calls for an **impact assessment** to decide which tests/evaluations must rerun; not every change requires repeating a full audit, yet stale evidence must never be blindly reused.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Passwords require one uppercase, one digit, and one symbol, so they are strong." | Users pick predictable patterns; password reuse persists. | Prioritize length, blocklists, guessing defenses, and risk-based MFA. |
| "Forcing rotation every 30 days is always safer." | Breeds sequential mutations and support burden. | Rotate upon compromise evidence or justified specific obligations. |
| "Salted SHA-256 is enough." | Fast hashes allow high-speed offline cracking. | Use a dedicated password hashing/KDF function with tuned parameters. |
| "AES encryption decrypted on login equals password hashing." | Exposes all passwords to decryption if the key leaks. | Store verifiers with an intentionally non-reversible KDF. |
| "Using bcrypt/Argon2id makes us automatically safe." | Weak costs, misconfiguration, or backup/log leaks remain. | Review algorithms, costs, versions, migrations, and data paths. |
| "Block pasting to stop password leaks." | Breaks password managers, pushing users toward weaker passwords. | Allow paste/autofill and protect forms and transport channels. |
| "The UI checks length, so the API doesn't need to." | Clients can bypass UI validation. | Enforce server-side across all creation/change/reset paths. |
| "Admins have MFA; ignore recovery." | Recovery or legacy paths may bypass MFA. | Threat-model every authentication and recovery path. |
| "Locking accounts after a few tries stops brute force." | Attackers can trigger denial-of-service. | Use balanced throttling/risk controls and check lockout abuse. |
| "Strong passwords eliminate phishing worries." | Passwords and sessions can be stolen directly. | Use phishing-resistant auth where needed and session controls. |
| "Changing passwords definitely kills all sessions." | Sessions/tokens have independent lifecycles. | Test revocation and reauthentication policies explicitly. |
| "Passed an audit once, no need to recheck." | Evidence binds to specific dates, scopes, builds, providers, and configs. | Practice continuous assurance, impact assessment, and periodic reviews. |

## 21. Self-Check Exercises

### Scenario 1: 45-Day Rotation Rule

IT proposes forcing all students to change passwords every 45 days because it is "safer." No specific legal/contractual mandate exists and there is no evidence of password compromise.

**Question:** Should this be accepted by default?

**Guidance:** Do not apply mechanically. Analyze risks of password reuse and predictable patterns, UX friction, and credential stuffing; prioritize blocklists, throttling, risk-based MFA, and targeted resets on compromise. If rotation is still mandated, document its rationale and verify effectiveness.

### Scenario 2: System Accepts 80-Character Passwords Yet Login Fails

Registration accepts 80 characters and stores via a bcrypt implementation with byte-length limits; at login, behavior appears inconsistent with Unicode characters.

**Question:** What risks and evidence need inspection?

**Guidance:** Inspect encoding, Unicode normalization, byte/character boundaries, truncation behavior, hash versioning, and end-to-end registration–login tests with identical inputs. Never silently truncate passwords; select an appropriate KDF and migration strategy.

### Scenario 3: Reusable Reset Token

A password reset succeeds, yet the old link remains usable for a window afterward.

**Question:** Which policy/requirement is violated?

**Guidance:** Violates the **single-use** token requirement in `PWD-09` of the illustrative baseline. Open a finding, inspect token storage and concurrency, fix atomic consumption, retest, and assess risk to accounts possibly altered without authorization.

### Scenario 4: Argon2id Deployed Yet Login Compromised

The database stores Argon2id hashes with approved parameters, yet an attacker replays leaked credentials and logs in successfully.

**Question:** Did password hashing fail?

**Guidance:** Not necessarily. Hashing resists offline cracking after verifier theft; it cannot stop an attacker presenting the **exact right password** at login. Focus on credential stuffing, blocklists, detection, rate limits, MFA, session response, and remediating affected accounts.

### Scenario 5: Relying on an IdP Means the App "Needs No Checks"

An application stores no passwords yet accepts tokens from a different client because it fails to validate `audience` properly.

**Question:** Does the IdP's password policy protect this application?

**Guidance:** No. Password quality and IdP policies may be controlled, yet **application-side token and session verification** remains a shared responsibility. Update the threat model, requirements, and integration tests.

### Scenario 6: Open-Ended Exception

A legacy API uses an insufficiently strong hash algorithm. The risk owner signs "accepted for later remediation," omitting deadline, account scope, or interim controls.

**Question:** Is this record sufficient for assurance?

**Guidance:** No. Document the scenario, scope, risk evaluation, options, exposure-limiting mitigations, migration owner, deadline, retest criteria, authorized approval, review date, and incident triggers—never claim baseline compliance.

## 22. Pre-Conclusion Checklist for Password Policy

1. **Scope:** Have local accounts, SSO, admin, recovery, legacy APIs, mobile, and service credentials been classified?
2. **Risks:** Are scenarios covered for guessing, credential stuffing, phishing, offline cracking, reset, and session theft?
3. **Objectives:** Are criteria protecting critical accounts and data written as clear requirements?
4. **Baseline:** Are length, blocklist, password-manager support, Unicode, rotation, and technical bounds justified?
5. **Server-side validation:** Do all creation, change, and reset paths enforce policy, including direct API calls?
6. **Storage:** Is there evidence of dedicated KDF, unique salts, appropriate cost, versioning/migration, and DB access control?
7. **Login:** Are throttling, telemetry, generic errors, scoped MFA, and lockout-abuse protections verified?
8. **Recovery:** Are reset tokens random, purpose-bound, expiring, single-use, enumeration-resistant, and concurrency-tested?
9. **Sessions:** Are password changes, resets, or compromises tied to session revocation/reauthentication per policy?
10. **Secret hygiene:** Are logs, improper URLs, support tickets, and analytics free of passwords and reset tokens?
11. **Responsibility:** Are control owners and shared responsibilities clear across IdP, providers, apps, and platform?
12. **Assurance:** Does evidence include build, environment, timestamp, method, limitations, and requirement mapping?
13. **Findings:** Do gaps have owners, plans, retests, and valid exceptions where permitted?
14. **Continuous:** Are review schedules set for hash costs, threat models, login/recovery paths, providers, and reassessment triggers?

**Key takeaway:** A good password policy is a **verifiable security decision**, not a checklist that burdens users. It combines sufficiently unpredictable passwords, common/breached password checks, secure storage and recovery, online attack limits, risk-proportional multi-factor authentication, and operational monitoring. **Security assurance** is justified only when each requirement connects to controls, evaluation methods, evidence, findings, and residual-risk decisions.

### Reference Guidance

- **NIST SP 800-63B – Digital Identity Guidelines: Authentication and Authenticator Management:** technical guidance on passwords/memorized secrets, verifiers, rate limiting, and authenticators. When applying, verify the active **version and assurance level**.
- **OWASP Authentication Cheat Sheet:** login controls, credential handling, MFA, and authentication flow protection.
- **OWASP Password Storage Cheat Sheet:** choosing KDFs, salts, peppers, cost factors, and migrations.
- **OWASP Forgot Password Cheat Sheet:** reset tokens, anti-enumeration, account recovery.
- **OWASP Credential Stuffing Prevention Cheat Sheet:** layered defenses against leaked credential replay.
- **OWASP ASVS:** application security verification requirements useful when defining acceptance criteria.
- **NIST SP 800-53 / SP 800-53A:** organizational security controls and effectiveness assessment methods.
- **ISO/IEC 27001 and ISO/IEC 27002:** information security governance and access, identity, and authentication controls within applicable scope.

All thresholds, sample policies, IDs, APIs, and code snippets in this lesson are **illustrative for learning** and do not constitute a claim that any system meets a specific standard or legal obligation. Real implementations must reference authoritative document versions, evaluate exceptions/conditions against risk, and inspect evidence on the actual target system.
