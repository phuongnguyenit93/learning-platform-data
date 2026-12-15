# Password Policy Validation and Verification in IAM

**Password policy validation and verification** is the practice of defining, enforcing, and verifying password protection rules across the entire account lifecycle. A sound policy does more than ask whether a password is long enough; it must reduce the risk of password guessing, use of compromised passwords, account takeover, password-change bypasses, and inconsistent enforcement across systems.

This lesson belongs to the **Passwords** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. In the **Joiner–Mover–Leaver (JML)** model, users are proofed and provisioned upon joining, may have permissions adjusted on role changes, and have access revoked upon departure. Password policy connects with **IdP/SSO**, MFA, account syncing via **SCIM**, **RBAC/ABAC**, service accounts, session management, and auditing to reduce **residual access**.

**Introductory scenario:** An employee registers a long password that appears in a breached-password list; the web UI rejects it, yet a legacy app's password-change API accepts it. Or a departing employee has SSO disabled yet still signs in with a SaaS local password. Both examples show policy verification must cover the **right rules, right enforcement points, and right lifecycle**, not just one input box on a web page.

## 1. Goals of Password Policy Validation

A password management program must satisfy these goals concurrently:

1. **Block predictable or compromised passwords** immediately at setup or password change.
2. **Encourage sufficiently long, unique passwords**, creatable and storable via password managers.
3. **Avoid harmful mandates**, such as unconditional periodic password rotation or forced complex character patterns that are hard to remember yet easy to guess.
4. **Protect passwords during processing and storage**, never writing plaintext into systems, logs, analytics, or source code.
5. **Prevent brute force, credential stuffing, and account enumeration** at sign-in time.
6. **Protect change/reset/recovery flows**, which can be abused for account takeover.
7. **Enforce consistently across channels**: IdP, web portals, mobile apps, APIs, AD/LDAP, and admin tools where relevant.
8. **Maintain test and audit evidence** for mandatory conditions, exceptions, sync failures, and JML events.

Three activities must be distinguished:

| Activity | Question | Example Verification Conditions |
|---|---|---|
| **Password policy validation** | Does a new password meet rules at create/change/reset? | Length, blocklist, input data validity. |
| **Password authentication verification** | Does the user-submitted password match the stored credential? | Verifying password hash via KDF, attempt limits. |
| **Policy compliance verification** | Do systems genuinely enforce the same policy without bypass paths? | Testing APIs, admin resets, IdP, target systems, and logs. |

**Password strength is not an access grant.** A user entering the right password must still satisfy MFA, session, and resource **authorization** policies; conversely, an employee with a strong password who changes roles or leaves must have corresponding permissions revoked.

## 2. Modern Policy Principles

Guidance frameworks such as **NIST SP 800-63B** emphasize prioritizing length, blocking common/compromised passwords, protecting authentication, and reducing unnecessary user burden. When applying a specific standard, identify the **edition and assurance level** approved by the organization; examples below are design templates, not compliance certification claims for a specific standard edition.

| Aspect | Preferred Practice | What Not to Assume by Default |
|---|---|---|
| **Minimum length** | Long enough per policy and whether the password is single-factor or paired with MFA; some modern frameworks set higher bars for password-only login. | A short limit solely because an old UI lacked support for long strings. |
| **Maximum length** | Allow long passwords and passphrases; support at least dozens of characters per the chosen standard. | Silently truncating passwords before storage or hashing. |
| **Blocklist** | Check common, breached, and contextually predictable variants per policy. | Allowing a password just because it has uppercase, digits, and special characters. |
| **Composition rules** | Prioritize length and weak-password checks; allow diverse characters, spaces, and Unicode per system capability. | Requiring uppercase, lowercase, digits, and symbols simultaneously as a primary safeguard. |
| **Periodic changes** | Require changes on signs of exposure, suspected intrusion, or defined security reasons. | Forcing rotation every 30/60/90 days without risk justification. |
| **Password history** | Use when policy/conditions require to curb risky credential reuse, stored securely. | Believing banning a few old passwords stops predictable variants. |
| **Input experience** | Allow paste/autofill and password managers; support secure show/hide password toggles. | Blocking paste, forcing repeated manual re-typing, or mandating guessable security questions. |
| **Login verification** | Rate limiting, credential stuffing defense, anomaly monitoring. | Relying solely on creation-time rules to defend against brute force. |
| **Storage** | Hash with an appropriately designed password KDF, unique random salt per record, and upgradable parameters. | Unsalted fast hashes, reversible encryption as primary storage, or plaintext. |

For example, an enterprise policy might set a minimum length of **15 characters when a password serves as the sole factor** and **8 characters when used with MFA**, while allowing passwords **at least 64 characters** long, aligned with modern frameworks. These are **reference thresholds for design and testing**, not substitutes for reviewing regulations, standard editions, and organizational exceptions.

**A long yet common password remains weak.** A long phrase already leaked or in common password lists must be rejected, whereas a long, unique passphrase absent from blocklists can suit better than a short password forced to mix character classes.

## 3. Designing a Testable Password Policy

Policy should specify **input conditions**, **mandatory rules**, **blocklist sources**, **enforcement channels**, **error handling**, and **ownership**.

~~~yaml
policyId: workforce-password-v4
accountScope: HUMAN
ownerTeam: iam-security
enforcedBy:
  - workforce-idp
  - trusted-password-reset-service
  - delegated-administration-api
rules:
  minimumLengthWithoutMfa: 15
  minimumLengthWithMfa: 8
  supportedLengthAtLeast: 64
  allowSpaces: true
  allowUnicode: true
  allowPasteAndAutofill: true
  requireCompositionClasses: false
  prohibitCommonOrCompromisedPasswords: true
  prohibitContextSpecificObviousPasswords: true
  prohibitRoutineExpiryWithoutRisk: true
security:
  rateLimitAuthenticationAttempts: true
  passwordStorage: ADAPTIVE_SALTED_PASSWORD_KDF
  auditPolicyDecisionsWithoutSecrets: true
  requireProtectedResetFlow: true
governance:
  version: 4
  exceptionApprovalRequired: true
  revalidateOnPasswordSetAndReset: true
~~~

**This is illustrative pseudoconfiguration**, not an immediately runnable schema for an IdP. The `WithMfa` fields must reflect **actual authentication design**: never let a user simply tick a "I have MFA" checkbox on the frontend to qualify for a weaker threshold; policy must know whether the account and its sign-in paths genuinely enforce suitable MFA.

### Defining Policy Scope

An organization may need multiple profiles:

- **Workforce account:** employees, contractors, dedicated human accounts.
- **Privileged human account:** admin accounts with phishing-resistant MFA and strong recovery procedures.
- **Customer account:** external users with different support needs and risk assessments.
- **Legacy/local account:** older systems lacking IdP support; requires compensating controls and modernization plans.
- **Non-human/service identity:** prioritize workload federation, managed identity, mTLS, or technical credentials; do not mechanically apply human memorization rules to all workloads.

Rules must remain consistent within a defined scope, without forcing every identity type onto the exact same password policy.

## 4. Validating Length and Input Formatting

Length is a visible requirement yet easy to implement incorrectly:

1. **Measure using a consistent convention** per standard and platform, typically characters/code points rather than UTF-8 byte counts.
2. **Support long strings** so users can adopt passphrases and password managers.
3. **Never silently truncate** characters exceeding a limit. If a reasonable technical limit exists, reject with an explanation instead of hashing a prefix.
4. **Allow spaces and diverse characters** when authentication components genuinely support them consistently.
5. **Do not silently trim** leading/trailing spaces unless policy dictates: `" passphrase "` differs from `"passphrase"` if the system defines it so.
6. **Standardize Unicode normalization** where needed, avoiding client/server mismatches that lock users out.
7. **Test across all data-transport layers**: frontend, JSON parsers, API gateways, IdP, database, KDF, and legacy apps may enforce differing limits.

### Unicode Notes

One visible character can be represented by multiple code points. For instance, an accented character can be encoded as a combining sequence or precomposed form. If the system applies Unicode normalization (such as NFC), processing must be **consistent at both creation and authentication**, evaluated against standard requirements, and must never turn into unexpected character stripping.

In Java, `String.length()` counts **UTF-16 code units**, not Unicode code points in all cases. Example checking code point count:

~~~java
// Illustrates measurement only; not a complete password validator.
int codePointLength = password.codePointCount(0, password.length());
if (codePointLength < minRequiredLength) {
    return PasswordDecision.reject("TOO_SHORT");
}
~~~

**Never send real passwords to logs** when recording length errors. Logs should hold error codes, policy version, and originating channel; even logging exact lengths warrants evaluating necessity.

### Edge Cases That Must Be Tested

| Input | What to Check |
|---|---|
| Empty or null | Safe rejection; no exception leaking stack traces. |
| One character below minimum | Exact boundary rejection. |
| Equal to minimum | Accept **if** all other rules pass. |
| 64 characters or configured long length | No silent truncation; consistent handling from creation to login. |
| Internal or leading/trailing spaces | Processed per rules, no silent trimming. |
| Emoji and non-BMP characters | Do not confuse bytes/UTF-16 code units with code points. |
| Combining diacritic characters | Consistent normalization/verification if applied. |
| Control or unsupported characters | Clear error code backed by protocol/technical grounds; no vague rules. |
| Very large strings exceeding system processing limits | Resource-bounded rejection, DoS resistance, no truncation. |

## 5. Blocklist: Checking Common and Compromised Passwords

One of the most important checks at password setup is comparing against **lists of values that should not be used**, typically including:

- Passwords appearing frequently in real-world datasets or attack dictionaries.
- Passwords published in credential breach dumps.
- Contextually predictable strings: company name, product name, service name, account name, or simple variants when backed by policy.
- Extremely common patterns such as keyboard walks or predictable character-to-digit substitutions.

### Verification Flow

~~~mermaid
flowchart LR
    P["User submits new password over protected channel"] --> V["Check length/format"]
    V --> B["Check trusted blocklist"]
    B --> D{"Prohibited or fails policy?"}
    D -->|Yes| R["Reject + response without leaking secret"]
    D -->|No| H["Hash with password KDF + unique salt"]
    H --> S["Store verifier and metadata safely"]
~~~

**Never send plaintext passwords to an unvetted, unapproved external checking service.** A system can use an internal blocklist or a lookup protocol with appropriate privacy protections, backed by data-processing agreements, transport security, and minimized identity/password exposure.

### Handling Failure States

If the blocklist service is unavailable, policy must explicitly mandate **fail closed**, deferring credential setup, using a verified local blocklist replica, or handling via approved exceptions. Never silently skip the check and report that the password passed full policy.

For large lists, manage versions, update timestamps, data sources, update integrity, and SLAs. A password absent from lists at creation may appear in leaks later; organizations need risk-based detection and response mechanisms without storing plaintext passwords to re-scan.

## 6. Why Not Rely on "Four Character Classes" Regexes?

Traditional policies often require at least one uppercase letter, one lowercase letter, one digit, and one special character. These can nudge users toward predictable patterns like `TenCongTy2026!`, shifted to `TenCongTy2027!` under forced periodic rotation.

A composition regex can mark a predictable password **PASS** and a long, unique passphrase **FAIL**. Therefore:

- Use **length and blocklists** as primary controls at creation time.
- Encourage password managers generating long, random, unique passwords per service.
- Apply composition rules only when mandated by an identified standard/compatibility requirement, with impact assessment.
- Never use a custom "entropy score" computed solely from character-class counts to claim a password is unguessable.
- Never turn a UI strength meter into an audit conclusion: meters only assist users when properly designed.

### Illustrative Examples

| Hypothetical Password | Length Check | Blocklist Check | Notes |
|---|---|---|---|
| `Password123!` | May pass a low length floor. | Should be blocked if in blocklist. | Having all classes does not equal strength. |
| `CompanyName2026!` | May be long enough. | May be blocked contextually. | Org name + year is a predictable pattern. |
| Long, unique user-created passphrase | May pass. | Must check in practice. | Should not be rejected merely for lacking special characters. |
| Long random password from password manager | Usually passes. | Still checked. | Must support paste/autofill and secure storage. |

Never put sample passwords from here into real systems. They are **test/educational data**, not recommended passwords.

## 7. Verifying Password Storage: KDF, Salt, and Parameters

Password policy validates more than user input. It must ensure the verifier **never stores readable passwords** and resists offline attacks if the database leaks.

### Storage Model

~~~text
password input (exists only inside protected processing)
    |
    +-- validate policy for new password
    |
    +-- generate unique random salt for credential
    |
    +-- password KDF with approved parameters
    |
    +-- store {algorithm, version, params, salt, derived hash}
    |
    +-- zero/minimize plaintext lifetime within platform capability
~~~

Common options include **Argon2id**, **scrypt**, **bcrypt**, or **PBKDF2** depending on platform and compliance mandates. Selection and parameters must follow current organizational guidance, evaluating offline-attack resistance, operability, and upgradeability. An algorithm acceptable in one context is not automatically optimal for every system.

**Salts** must be sufficiently random and unique per credential; they do not need to be secret. **Peppers**, if used, are system-level secrets stored in a vault/HSM or separate key management boundary, never pointlessly colocated in the hash store.

Never use a single pass of **MD5, SHA-1, or SHA-256 directly** for password storage, as they run far too fast to resist bulk offline guessing if hash data leaks. Also never encrypt passwords with a shared decryption key and treat it as a substitute for password hashing.

### Rehashing as Technology Evolves

When policy raises KDF parameters or changes algorithms, the system can rehash after a **successful authentication** under safe conditions, alongside a plan for dormant accounts. Never record plaintext passwords in the database just to migrate.

Benchmark KDF duration and cost on real infrastructure, enforcing load controls and DoS protection at login endpoints. **Strong KDFs and rate limiting are complementary layers**, not substitutes.

## 8. Verification at Sign-In Time: Rate Limiting and Anti-Enumeration

A valid password can still be guessed or stolen. Authentication systems must therefore check multiple factors **at runtime**:

1. Normalize and resolve the right account from authoritative sources, avoiding accidental identity merges.
2. Check whether the account is allowed to sign in per HR/IdP status.
3. Match the password via a secure KDF verifier, never plaintext comparison.
4. Apply **rate limiting/throttling** on accounts, access sources, and appropriate risk signals.
5. Minimize **enumeration** via responses and processing times that do not disclose unnecessary info.
6. Detect credential stuffing, password spraying, and anomalous sign-ins.
7. Even if password auth succeeds, verify MFA, session policy, and authorization before granting access.

### Rate Limits Must Be Carefully Designed

| Attack Type | Characteristics | Useful Controls |
|---|---|---|
| **Single-account brute force** | Trying many passwords on one user. | Per-account limits, backoff, monitoring, and MFA. |
| **Password spraying** | One password tried against very many users. | Monitor patterns across sources/inferred campaigns, distributed limits, and org signals. |
| **Credential stuffing** | Automated replay of leaked user/password pairs. | Blocklists, breached-password checks, MFA, and risky-traffic analysis. |
| **Account lockout abuse** | Deliberately triggering lockouts across many accounts to cause disruption. | Adaptive throttling/limits instead of indefinite hard locks. |
| **User enumeration** | Distinguishing valid users via errors, timing, or APIs. | Uniform responses, timing controls, and information minimization. |

Avoid coarse global IP blocks where users share NATs; also do not limit solely by IP since attackers distribute sources. Policies must measure false positives, support legitimate recovery, and track attack mitigation effectiveness.

## 9. Verifying Password Change, Reset, and Recovery Flows

**Changing password while signed in**, **resetting when forgotten**, and **admin reset** are three paths with distinct trust models; all must be protected and enforce consistent password policies.

| Flow | Core Protection Conditions | Vulnerability Indicators |
|---|---|---|
| **Change password** | Valid session; re-authentication/step-up if sensitive; check new password. | Hijacked session can change password without extra checks. |
| **Forgot password** | Random, single-use, time-limited recovery token; verify request for right account. | Reusable reset links, non-expiring tokens, or unintended leaks in logs/URLs. |
| **Admin-assisted reset** | Authorized support role; ticket/reason, requester verification, and audit. | Helpdesk asks only name/birthdate and issues a temporary password. |
| **Post-compromise recovery** | Handle sessions/tokens, MFA, authenticators, and account status before reopening. | Password changed yet attacker's session stays usable. |
| **First password/bootstrap** | Restricted, single-use initialization credential bound to right subject and enrollment flow. | Shared default passwords or delivery via untrusted channels. |

### Secure Reset Workflow

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Reset Portal
    participant IAM as IdP / Recovery Service
    participant AUD as Audit
    U->>UI: Request reset
    UI->>IAM: Initiate controlled request
    IAM-->>UI: Response not revealing user existence
    IAM->>U: Send reset link/code via verified channel
    U->>IAM: Present reset token + new password
    IAM->>IAM: Verify token, account, TTL, one-time use
    IAM->>IAM: Check policy, blocklist, and hash new password
    IAM->>IAM: Consume token; apply session/token policy
    IAM->>AUD: Log event and notify of change
    IAM-->>U: Outcome
~~~

Recovery tokens must be unpredictable, **protected in storage**, short-lived, single-use, and bound to the right account and purpose. If parallel reset requests occur, manage state and concurrency so superseded tokens cannot be abused out of policy.

Never rely on **security questions** built from easily looked-up data like birthdates or relatives' names as a sole trusted bypass around MFA. For privileged accounts, recovery assurance must match access risk, potentially requiring independent approval.

**Changing a password does not automatically sign out every session.** Systems must explicitly define revocation policies for refresh tokens, old sessions, remembered devices, API tokens, and SaaS sessions. When compromise is suspected, handle these paths via incident response and verify target outcomes.

## 10. One Policy, Many Enforcement Points

In enterprises, passwords may be set across many channels:

- User registration and self-service reset UIs.
- Application password creation/change APIs.
- IdP, AD/LDAP, or SSO systems.
- Admin consoles, helpdesk, batch imports, and internal scripts.
- Legacy applications with separate local logins.
- Account sync/migration flows between systems.

If each channel enforces different rules, attackers or staff can inadvertently take the weakest path. Therefore **server-side policy enforcement at the credential authority** is mandatory; frontend checks serve only user experience.

### Recommended Architecture

~~~mermaid
flowchart TD
    WEB["Web / Mobile / Self-service"] --> API["Credential Management API"]
    HELP["Helpdesk / Admin UI"] --> API
    MIG["Migration / Legacy adapter"] --> API
    API --> AUTH["Verify credential change authority"]
    AUTH --> POL["Password Policy Service"]
    POL --> BL["Blocklist / Risk controls"]
    POL --> STORE["IdP credential store + password KDF"]
    STORE --> LOG["Audit without secrets"]
    API --> LOG
~~~

**Avoid letting apps store their own passwords when an IdP exists** unless genuinely needed with clear governance. SCIM primarily syncs Users/Groups and **is not a strength-checking or password-verification protocol**. Never bulk-sync plaintext passwords to every SaaS app merely for account provisioning.

### Admin Bypasses Must Be Governed

An admin console may hold permissions to **reset** or issue temporary credentials, yet should not bypass blocklists/length rules by default. Exceptions (such as legacy apps incompatible with new policies) require an owner, justification, scope limits, expiration date, and remediation plan.

## 11. Java Example: PasswordPolicyValidator

The code below illustrates **rule-checking structure when setting a new password**. This is Java-like pseudocode, not a complete security library; use vetted IAM/IdP components and standard password hashing.

~~~java
enum PasswordRejection {
    TOO_SHORT,
    TOO_LONG_FOR_SUPPORTED_INPUT,
    COMMON_OR_COMPROMISED,
    CONTEXT_SPECIFIC_WEAK,
    POLICY_UNAVAILABLE
}

record PasswordValidation(boolean accepted, PasswordRejection reason) {
    static PasswordValidation pass() {
        return new PasswordValidation(true, null);
    }
    static PasswordValidation deny(PasswordRejection reason) {
        return new PasswordValidation(false, reason);
    }
}

// Illustrative interface: checks blocklist without exposing password to logs.
interface ProtectedBlocklist {
    boolean isProhibited(CharSequence password, PasswordContext context);
}

class PasswordPolicyValidator {
    private final ProtectedBlocklist blocklist;
    private final PolicyConfig config;

    PasswordValidation validateNewPassword(
            CharSequence candidate, PasswordContext context) {

        if (candidate == null) {
            return PasswordValidation.deny(PasswordRejection.TOO_SHORT);
        }

        // Character counting / normalization must be clearly defined in production.
        String value = candidate.toString();
        int length = value.codePointCount(0, value.length());
        int minLength = config.requiredLengthForVerifiedPolicy(context);

        if (length < minLength) {
            return PasswordValidation.deny(PasswordRejection.TOO_SHORT);
        }
        if (length > config.maximumSupportedLength()) {
            return PasswordValidation.deny(
                PasswordRejection.TOO_LONG_FOR_SUPPORTED_INPUT);
        }

        if (!blocklist.isAvailable()) {
            return PasswordValidation.deny(PasswordRejection.POLICY_UNAVAILABLE);
        }
        if (blocklist.isProhibited(value, context)) {
            return PasswordValidation.deny(
                PasswordRejection.COMMON_OR_COMPROMISED);
        }
        if (config.contextRules().isObvious(value, context)) {
            return PasswordValidation.deny(
                PasswordRejection.CONTEXT_SPECIFIC_WEAK);
        }
        return PasswordValidation.pass();
    }
}
~~~

**Notes on the illustrative code:**

- `config.requiredLengthForVerifiedPolicy()` must derive from server/IdP policy, **never accepting an MFA flag from the client**.
- `blocklist.isAvailable()` and `contextRules().isObvious()` are conceptual methods requiring real implementations; the sample cannot compile verbatim without those types.
- Using `String` improves readability yet extends secret lifetime in JVM memory and resists immediate zeroing. Production systems should minimize password copies, harden process memory, and use dedicated APIs where feasible.
- Checks **must never log `candidate`, `value`, or sensitive context**.
- Unicode normalization, invalid characters, and resource limits must match the IdP verifying the password.
- After the validator PASSES, the password must be hashed with a properly parameterized KDF before storage; **passing policy never justifies storing plaintext**.

### Pseudocode for a Password Change Endpoint

~~~java
// Pseudocode: identity and password-change authority verified by backend.
void changePassword(TrustedSession session,
                    SecretInput currentPassword,
                    SecretInput newPassword) {
    Account account = identityRepository.requireAccount(session.subjectId());

    if (!session.isValid() || !account.isAllowedToChangePassword()) {
        throw new AccessDeniedException("credential_change_not_allowed");
    }
    if (!session.meetsRecentReauthenticationRequirement()) {
        throw new StepUpRequiredException();
    }
    if (!passwordVerifier.matches(account.passwordHash(), currentPassword)) {
        throttler.recordFailure(account.id());
        throw new AuthenticationException("invalid_credential");
    }

    PasswordValidation decision = passwordPolicy.validateNewPassword(
        newPassword.asProtectedChars(), serverContextFor(account));
    if (!decision.accepted()) {
        throw new PasswordPolicyException(decision.reason());
    }

    // Update credential version + revoke reset tokens atomically.
    credentialStore.replaceWithAdaptiveHash(account, newPassword);
    recoveryService.invalidateOutstandingResetTokens(account.id());
    sessionService.applyPostPasswordChangeSessionPolicy(account.id());
    audit.recordCredentialChangedWithoutPassword(account.id());
}
~~~

The code illustrates only control ordering. Production code requires transaction/concurrency protection, anti-CSRF, in-memory secret handling, non-disclosing responses, and error recovery.

## 12. Automated Test Suite for Password Policy

A sound test suite covers **valid cases, rejected cases, and bypass attempts**. Below is a sample matrix; outcomes must be interpreted against actual policy configuration rather than copied mechanically.

| ID | Scenario | Expected Result |
|---|---|---|
| P01 | Empty or null password. | Reject with safe error code. |
| P02 | One character shorter than minimum. | Reject `TOO_SHORT`. |
| P03 | Exactly minimum length, absent from blocklist. | Accept if remaining conditions pass. |
| P04 | 64-character password / supported long string. | No truncation; behaves consistently from setup to login. |
| P05 | Blocklisted password despite uppercase/digits/special chars. | Reject. |
| P06 | Password containing obvious account/org terms per rule. | Reject if matching defined policy. |
| P07 | Long, unique passphrase with spaces and no digits. | Not rejected solely for missing character classes if policy omits composition mandates. |
| P08 | Unicode, emoji, combining sequences. | Consistent across UI, API, KDF, and login. |
| P09 | Browser pasting/autofilling from password manager. | Allowed; not blocked due to paste behavior. |
| P10 | Length exceeding published resource limit. | Clear rejection, no silent truncation, no system hang. |
| P11 | Blocklist service unavailable. | Apply approved fail-mode; never falsely report PASS. |
| P12 | Password change from expired session or wrong subject. | Reject without altering credential. |
| P13 | Password change lacking recent authentication. | Require step-up per policy. |
| P14 | Already-used or expired reset token. | Cannot be reused. |
| P15 | Account A's reset token used to change B's password. | Reject and audit. |
| P16 | Direct API call bypassing frontend checks. | Backend still rejects policy-violating input. |
| P17 | Helpdesk password reset via admin channel. | Policy still enforced; requires authority, reason, and audit. |
| P18 | Repeated wrong passwords from one account or distributed sources. | Throttling/risk controls trigger per policy. |
| P19 | Non-existent user vs. real user with wrong password. | Response does not disclose account existence unnecessarily. |
| P20 | Leaver employee submits valid old password. | Cannot sign in to revoked account. |
| P21 | User changes password in IdP while SaaS has local credential. | Local login path detected/controlled per inventory. |
| P22 | System upgrades password KDF version. | New hashes use new parameters; legacy accounts have safe rehash path. |

### Boundary Testing

Tests should use **randomly generated values in test environments** or strings crafted to exercise rules. Never use real employee passwords. For each policy profile, test **min-1**, **min**, **min+1**, near-max values, blocklist hits, and blocklist misses.

Distinguish **validator** tests (checking only new-value acceptance) from **end-to-end** tests (set password → sign in → change/reset → revoke). A validator passing while login fails on the same password due to Unicode or truncation remains a critical bug.

## 13. Integration Testing Across IdP, APIs, and Legacy Apps

A system can enforce proper policy at the IdP yet still be bypassed via another endpoint. Integration verification matrix:

| Channel | What to Verify | Common Flaw |
|---|---|---|
| **Self-service web** | Frontend displays rules; backend rejects properly. | Checking regex only in JavaScript, bypassed via direct API calls. |
| **Mobile/API** | Same policy/version, consistent Unicode and limits. | Mobile uses an outdated policy version. |
| **Admin/helpdesk** | Reset authority, request verification, audit, and blocklist. | Admins set weak passwords under "support privileges." |
| **IdP/SSO** | Password rules, MFA, rate limits, and account status. | IdP applies different rules than local accounts. |
| **AD/LDAP** | Fine-grained policies, account lockouts, and password change paths. | Legacy systems use old domain policies or undocumented exceptions. |
| **SCIM/connectors** | Accounts, groups, and statuses sync accurately. | Assuming SCIM means secure password synchronization. |
| **Migration/batch import** | Credentials imported securely; forced resets as needed. | Importing plaintext passwords, skipping policy, leaving default accounts. |
| **Local SaaS accounts** | Whether local login exists and passwords/sessions can be revoked. | Leaver employees still sign in via non-SSO URLs. |

### Never Confuse SCIM with Password Verification

SCIM is designed for managing identity resources like Users and Groups. Some implementations feature a password attribute, yet **having SCIM is no reason to push plaintext passwords to every application**. Integration contracts must specify which system owns credentials and how apps handle login. IdP/SSO centralizes authentication, while local accounts and independent sessions must be inventoried.

## 14. Auditing: Proving Policy Enforcement

A password policy may exist on paper yet lack enforcement at target systems. Preserve **enforcement evidence**, never secrets.

| Event Group | Recommended Metadata | Audit Question |
|---|---|---|
| Policy publish/change | Policy ID, version, owner, approver, target system, timestamp. | Who modified rules and from when did they apply? |
| Password set/change | Subject ID, action, result, policy version, channel, correlation ID. | Which endpoint accepted or rejected? |
| Validation rejection | Generic reason code, target, request ID. | Are any paths failing to block non-compliant passwords? |
| Blocklist update | Version, source, timestamp, and integrity check outcome. | Is the blocklist properly maintained? |
| Authentication failure | Account reference, permitted risk signals, rate-limit decision. | Is password spraying or credential stuffing occurring? |
| Recovery/admin reset | Actor, target account, approval/ticket, verification method, outcome. | Were there unauthorized resets or policy bypasses? |
| Credential storage migration | KDF version, rehash progress, errors, timestamp. | Are legacy credentials receiving upgraded protection? |
| JML deprovision | IdP, app, local account, session/token status, `verifiedAt`. | Did movers/leavers actually lose obsolete access? |

**Strictly never log passwords, TOTP seeds, recovery tokens, session cookies, access/refresh tokens, or peppers.** For error codes, avoid returning overly detailed disclosures to clients about whether an account exists, has MFA, or is locked.

Useful metrics:

- **Policy enforcement coverage:** percentage of create/change/reset channels checked against the approved profile.
- **Blocked password rate:** rejection rate grouped by reason category without logging values.
- **Compromised-password rejection coverage:** percentage of password-setting paths running active blocklist checks.
- **Rate-limit effectiveness:** attacks curbed while legitimate false lockouts stay within acceptable bounds.
- **Reset abuse signals:** abnormal reset counts, replayed tokens, risky helpdesk requests.
- **Legacy/local account exposure:** count of systems storing and verifying passwords outside the IdP.
- **Credential storage migration progress:** percentage of verifiers on target KDF/parameter versions.
- **Residual access after Leaver:** accounts or sessions still usable past revocation timestamp.

Never optimize KPIs by inflating rejections of legitimate users. Policies must balance **security, usability, privacy, and user support**, especially for users needing accessibility accommodations or facing device constraints.

## 15. Passwords in Joiner–Mover–Leaver

| Event | Password & Authenticator Management | Access Permission Link | What to Verify |
|---|---|---|---|
| **Joiner** | Create IdP account, issue secure bootstrap flow, require password setup if password-based and enroll MFA per policy. | Grant baseline only after proofing, approval, and effective time. | No shared default passwords or accounts active before allowed date. |
| **Mover** | May retain password if no compromise signals; re-evaluate MFA/authentication assurance for the new role. | Remove old role permissions, grant new ones per RBAC/ABAC and SoD. | Never force arbitrary password changes as a substitute for revoking roles/ACLs. |
| **Leaver** | Disable login paths, revoke sessions/refresh tokens, inspect local passwords/credentials where present. | Deprovision permissions across IdP, apps, vaults, and SaaS. | Departing user cannot use old passwords or old sessions to access. |
| **Rehire** | Verify new relationship, assess old credentials; re-enroll per policy when needed. | Never auto-restore permissions from prior employment. | Account/email is not mis-linked or reopening old access. |
| **Compromise** | Reset/rotate credentials, handle MFA, sessions, tokens, and investigate. | Temporarily restrict high-risk permissions, recover under control. | No access paths remain from compromised credentials/sessions. |

**Key point:** changing a password at Mover does not replace **revoking old entitlements**; locking a password at Leaver does not automatically end **API tokens, SaaS sessions, or service-account access**.

### Joiner Scenario

Employee An joins Finance. HRIS and IAM verify the right person and effective date. The IdP lets An enroll a password via a single-use bootstrap flow; the server validates length and blocklist, stores a KDF hash, then guides passkey/MFA registration. The Finance account receives approved roles only after the effective timestamp. If An chooses a blocklisted password, every password-setting channel must reject it consistently.

### Mover Scenario

An moves into a financial-approval position. New policy requires phishing-resistant authenticators and recent authentication, yet **there is no default reason to force a password change** simply because the job title changed. IAM must remove old rights, grant new rights after SoD/approval, and ensure step-up satisfies transaction assurance.

### Leaver Scenario

When An leaves, the IdP disables the account, blocks new sign-ins, and revokes sessions/tokens per system support. A SCIM connector updates SaaS, yet local accounts and sessions still need readback because some apps accept separate passwords. The workflow must not report "done" while a non-SSO access path remains open.

## 16. Service Accounts and Password Policy

Service accounts, automated apps, or CI/CD jobs do not normally have a human typing a password on every run. Never impose human **memorized password rotation** mandates onto workloads and end up hardcoding passwords in scripts.

Prioritize within technical feasibility:

1. **Managed identities or workload identity federation**, issuing short-lived tokens bound to the workload.
2. **mTLS**, private-key client authentication, or lifecycle-managed service certificates.
3. If legacy systems require passwords/API keys, store them in a **secret manager** with least-privilege scope, rotation, leak detection, and a replacement plan.
4. Separate credentials per application/environment; never share one password across all jobs.
5. Protect **human administrators** of service accounts with MFA and PAM/IGA controls; never turn workloads into shared employee accounts.

When a service account owner changes roles or leaves the company, review vault, CI/CD, repository, trust policy permissions, and credentials they knew. The service may need to continue running under a new owner; never blindly delete technical identities because one employee left.

## 17. Verification Workflow When Applying a New Policy

Updating a password policy in an IdP requires **verified change management** rather than editing production config and assuming it worked.

~~~mermaid
flowchart TD
    REQ["Policy change request + owner/approval"] --> DESIGN["Define profile, scope, risk"]
    DESIGN --> TEST["Unit, integration, security, accessibility tests"]
    TEST --> PILOT["Monitored pilot / canary"]
    PILOT --> DEPLOY["Deploy versioned configuration"]
    DEPLOY --> READ["Readback policy at each IdP/API/target"]
    READ --> CHECK["Test create, change, reset, and login"]
    CHECK --> DEC{"Criteria met?"}
    DEC -->|Yes| AUDIT["Close change and store evidence"]
    DEC -->|No| FIX["Controlled rollback or fix"]
    FIX --> TEST
~~~

**Step 1 – Analyze current state.** Inventory policy versions, credential authorities, create/change/reset channels, user characteristics, Unicode/length capabilities, and legacy apps. Document ownership scopes and exception rationales.

**Step 2 – Design and review.** Define standard edition, thresholds, blocklists, KDF, throttling, recovery, password manager usability, user notices, and support plans.

**Step 3 – Test.** Run validator, API endpoint, IdP, mobile app, admin reset, MFA account, local account, and JML workflow tests. Exercise Unicode, retry, blocklist-unavailable, and stale-session edge cases.

**Step 4 – Staged rollout.** Run a monitored pilot with a recovery plan ready. If migrating credentials, never re-collect plaintext passwords or force unnecessary mass resets; maintain an appropriate rehash/migration plan.

**Step 5 – Readback and verify.** Read back active policies at every credential authority, run canary test suites from permitted channels, and store results by policy version/target.

**Step 6 – Monitor drift and exceptions.** Alert if new apps expose non-compliant password endpoints or admins create unapproved exceptions. Audit periodically and fix drift.

### Acceptance Criteria

A password policy change meets requirements when:

- Mandatory channels enforce the right policy version with no known bypass paths.
- Blocklisted passwords are rejected at creation, change, and reset.
- Valid long passwords and Unicode handle consistently through subsequent sign-in.
- Passwords are stored via approved password KDFs, with no plaintext in logs or databases.
- Rate limiting and recovery policies operate, with proof of non-disclosure of accounts/secrets.
- IdP, local accounts, and JML state open no out-of-policy access.
- All exceptions carry owners, expiration dates, and approved compensating controls.

## 18. Practice Scenario: Legacy App Bypassing the Blocklist

**Context:** An organization uses a central IdP for authentication. A new password policy blocks common passwords and encourages passphrases. Yet the Warehouse Management app still exposes a `POST /local-password/reset` endpoint managing credentials independently.

### 18.1. Discovery

During integration testing, the IAM team enters a hypothetical blocklisted password via the IdP portal and sees it properly rejected. With the same test password, the warehouse app endpoint returns success. Users still log in locally when SSO fails, so **this weak path genuinely degrades policy effectiveness**.

### 18.2. Root Cause Analysis

- The new UI calls the IdP policy API, whereas the old endpoint checks only an 8-character minimum.
- The local credential store uses an outdated hashing algorithm.
- Admin support holds direct reset rights bypassing approval workflows.
- Offboarding disables only the IdP without syncing local account state.

### 18.3. Remediation Plan

1. Define goal: disable local login if unnecessary, or route the local password lifecycle through a trusted credential service.
2. Temporarily restrict access to the risky endpoint and govern support resets while fixing.
3. Integrate server-side password policy into **all** setup/reset paths; ensure uniform blocklist and length rules.
4. Migrate hash data and KDF parameters per security plan; never export plaintext passwords.
5. Add unit/integration tests and deprovision tests: Leavers cannot use local passwords to enter the warehouse system.
6. Read back policy, measure errors, and save evidence; close exceptions once bypass paths are eliminated.

### 18.4. Desired Outcome

The IdP and warehouse app enforce compatible policies, no endpoint creates weak passwords or stores plaintext, and locking an identity at Leaver blocks both SSO and local login. **Never declare compliance solely by updating regex on a web page while an older API still accepts policy-violating passwords.**

## 19. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
|---|---|---|
| Requiring only uppercase, digits, and special characters. | Predictable patterns still accepted. | Prioritize length, blocklists, rate limiting. |
| Forcing scheduled rotation without risk triggers. | Users create predictable sequences, inflating support load. | Require changes only on exposure signals and justified policies. |
| Blocking paste and password managers. | Users pick short/reused passwords. | Allow autofill/paste and long passphrases. |
| Silently truncating passwords beyond limits. | Loses uniqueness; users assume full characters counted. | Reject with clear notice; support large lengths. |
| Relying on frontend regex as sole control. | Direct API calls bypass it. | Enforce server-side at the credential store. |
| Sending plaintext passwords to untrusted blocklist APIs. | Credential leaks during setup. | Use vetted services, privacy-preserving lookups, or internal blocklists. |
| Hashing passwords once with unsalted SHA-256. | Easy offline cracking if hash store leaks. | Dedicated password KDF and unique salt, governed parameters. |
| Logging request bodies of change/reset endpoints. | Secrets appear in logs and monitoring tools. | Redact sensitive data; design metadata-only audits. |
| Locking accounts solely on failed attempts without DoS review. | Attackers lock out masses of employees. | Adaptive throttling, distributed detection, legitimate recovery support. |
| Helpdesk resets using public data alone. | Account takeover, MFA bypass. | Sufficiently assured recovery, approvals, and logs. |
| Using `iat` to treat a token as fresh password/MFA entry. | False step-up via refresh tokens. | Use `auth_time`/trusted sessions per protocol. |
| Removing IdP rights while local passwords remain active. | Residual access after Mover/Leaver. | Inventory local accounts, disable, and verify deprovisioning. |
| Applying human policies to all service accounts. | Jobs hardcode passwords or suffer expiry outages. | Use workload identity/secret management and dedicated lifecycles. |

## 20. Self-Check Questions

**Question 1.** Is a long password containing uppercase, lowercase, digits, and special characters guaranteed safe?

**Answer:** No. If it is common, breached, or contextually predictable, it must be rejected by blocklist/policy checks. Length and character classes do not replace those checks.

**Question 2.** Why is silently trimming or truncating passwords dangerous?

**Answer:** It alters the secret the user thinks they set, creates cross-channel mismatches, and can map distinct values onto the same hash input. Systems must enforce clear rules, consistent handling, and no silent truncation.

**Question 3.** If the frontend checks regex rules, must the API still validate password policy?

**Answer:** Yes. Frontend checks assist user experience only and can be bypassed. Policy must be enforced server-side/at the credential authority across all create/change/reset paths.

**Question 4.** Why should plain SHA-256 not be used directly to store passwords?

**Answer:** SHA-256 is a fast hash function not designed to protect passwords against high-speed offline guessing attacks. An approved password KDF, unique salt, and appropriate parameters are required.

**Question 5.** Does changing a password successfully revoke all sessions and tokens automatically?

**Answer:** No. Behavior depends on IdP and application mechanisms. For credential leaks or Leavers, explicitly handle refresh tokens, old sessions, local accounts/API keys, and verify effectiveness.

**Question 6.** When someone transfers from Sales to Finance, must they change their password to revoke Sales access?

**Answer:** No. Entitlement revocation must occur via RBAC/ABAC, groups, ACLs, applications, and related tokens. Change passwords only for valid security/assurance reasons; it never substitutes for deprovisioning old permissions.

**Question 7.** Why can a legacy app with local passwords remain a vulnerability even after deploying SSO?

**Answer:** Because it maintains an independent authentication path, may accept weak passwords, and is unaffected by IdP disable/revoke commands. It must be inventoried, aligned with policy, and verified at target deprovisioning.

**Question 8.** When a blocklist service fails, should the system automatically accept all new passwords?

**Answer:** It must not silently skip the check. Enforce the policy-approved fail-mode—such as deferring the operation or using a trusted fallback replica—while logging the outcome and resolving the incident.

---

**Key takeaway:** Password policy validation means **checking new password values, protecting verification/storage, and verifying every enforcement channel**. A solid workflow prioritizes **length, unique passwords, blocklists, password KDFs, throttling, and secure recovery**, while supporting password managers and avoiding counterproductive constraints. Within the **Joiner–Mover–Leaver** lifecycle, a password is one authentication means; **IdP/SSO, SCIM, RBAC/ABAC, MFA, sessions/tokens, and deprovisioning** must still work together so access exists only while valid.
