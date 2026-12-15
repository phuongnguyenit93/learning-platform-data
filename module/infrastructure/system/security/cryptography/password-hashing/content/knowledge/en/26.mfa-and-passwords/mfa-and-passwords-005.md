# Password Fallback: Maintaining Assurance When MFA or Passkeys Are Unavailable

**Chapter:** MFA and passwords  
**Topic:** Password fallback  
**Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing; distinguishing password hashing from two-way encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salt usage, work-factor tuning, hash upgrades, and protecting login flows.

## Learning Objectives

After this lesson, learners can:

1. Explain **password fallback** in systems with passkeys, MFA, and recovery methods, distinguishing it from **bypassing MFA**.
2. Determine when to allow **password + additional factor**, when to route through a **recovery flow**, and when to deny a request.
3. Analyze **authentication downgrade**, phishing, credential stuffing, and online/offline brute force when a weak login path exists.
4. Design **server-side authentication state**, session assurance levels, attempt limits, re-verification steps, and MFA factor changes.
5. Apply Argon2id/scrypt/bcrypt/PBKDF2, salts, work factors, and migrations to protect the **backup password path**, even if passwords are rarely used.
6. Build a test checklist against bypass, replay, account enumeration, assurance downgrades, and attack-induced lockouts.

## 1. What Is Password Fallback?

In an application supporting multiple sign-in options, **password fallback** occurs when a user switches to a password-based authentication branch because a primary method, typically a **passkey**, is unavailable or absent on the current device.

For example, a user normally signs in with a passkey on their phone. When using a new computer without synced passkeys, the app offers a fallback option: **password + enrolled MFA**. After completing all required steps, the user gains access at the assurance level permitted by the system.

The core point is:

> **Fallback changes the authentication method; it does not automatically permit reducing the number of authentication steps or dropping security assurance requirements.**

At least three distinct cases are often conflated under the same name:

- **From passkey to password:** replacing one login method with another path. The alternative path may require a password **plus** an independent factor.
- **From TOTP/MFA to password-only:** dropping a mandatory factor because the MFA device is unavailable. This is a **dangerous downgrade** without an approved recovery mechanism.
- **From losing all methods to account recovery:** an ownership-proofing workflow with restrictions, alerts, and re-issuance of authentication methods; not synonymous with "normal password sign-in."

Therefore, a UI button labeled "Use password instead" must map to an explicit **server-side policy**, never just another URL endpoint with fewer checks.

## 2. Why Can the Fallback Path Be the Weakest Link?

A system with strong phishing-resistant passkeys can still suffer account takeover if attackers only have to click "Sign in with password" and enter a leaked password.

```text
Primary login path:
  Passkey properly verified via WebAuthn
  + appropriate user verification / policy checks
  -> issue session

Poorly designed fallback path:
  Username + valid password
  -> skip MFA because "device unavailable"
  -> issue the exact same session and privileges
```

Adversaries rarely need to break WebAuthn. They simply **choose the weaker path** still left open on the server. This is **authentication downgrade** or **fallback bypass**.

### Threat Model

| Risk | Exploitation Path | Consequence |
| --- | --- | --- |
| Password leaked from another service | Credential stuffing against the fallback endpoint | Account takeover if MFA is missing |
| Phishing | Tricking user into entering password and OTP on a fake site | Defeats a non-phishing-resistant fallback path |
| Lost MFA device | Client self-reports "device broken" | If server trusts client, second factor is bypassed |
| Compromised recovery email | Resetting password then altering MFA too easily | Adversary turns fallback into a takeover vector |
| Mobile/legacy API | Older endpoint verifying only password | Bypasses web MFA policy |
| Backup code recovery | Codes reusable multiple times or lacking account binding | Replay / cross-account abuse |
| Password hash DB leaked | Offline guessing on attacker hardware | Requires password KDF and salts; API rate limits do not suffice |
| KMS/MFA provider outage | System silently "temporarily skips MFA" | Availability incident turns into a security vulnerability |
| Hard lockout | Attacker intentionally submits bad guesses to lock victim | Denial of service for legitimate users |

Fallback paths must be treated as **first-class authentication methods held to the same review standards** as primary login, not rarely tested UX exceptions.

## 3. "Password" Does Not Automatically Mean "MFA"

MFA requires combining **independent factor categories** per policy, typically:

1. **Something you know:** password or PIN functioning as a knowledge factor in an appropriate protocol.
2. **Something you have:** device/security key/authenticator capable of producing possession proof.
3. **Something you are:** biometric trait when properly used within an authentication mechanism.

Password + security question ("pet's name") usually remains **two knowledge secrets**, not two independent factor categories. Similarly, password + an OTP sent to an already-compromised email may provide **limited independence and phishing resistance**, requiring evaluation against your architecture and threat model.

**Passkeys/WebAuthn** use public-key cryptography bound to web origins (origin/RP ID). They provide protocol-level phishing resistance when challenges, origins, RP IDs, and required attributes are verified properly. However, **not every passkey usage automatically carries identical MFA assurance**: the system must evaluate user verification flags, authenticator type, and policy.

### Assurance Is More Than Counting Screens

Consider two flows that both have "two steps":

```text
Flow A: password + TOTP entered from an app
Flow B: password + a static knowledge question
```

A and B cannot be considered equivalent assurance merely because both show two forms. Likewise, a password + OTP fallback may satisfy two-factor requirements in one context yet **fail to preserve the phishing resistance** of passkey/WebAuthn. Sensitive operations may still demand **step-up with a stronger method**.

## 4. Fallback Decision Matrix

A sound policy separates **what the user still has**, **the sign-in intent**, and **what privilege level to grant**.

| Situation | Path to Evaluate | What Must Never Happen Automatically |
| --- | --- | --- |
| Active passkey available | Prioritize WebAuthn checking origin/challenge/UV per policy | Do not force weak password creation "just in case" |
| Passkey unavailable, has password + MFA | Verify password and enrolled MFA factor | Never issue a full session after password alone |
| Lost TOTP, knows password and has recovery code | Password + unused recovery code per policy; may issue a **restricted session** to re-enroll MFA | Never treat recovery codes as tickets bypassing all controls |
| Knows password, lost all MFA and recovery codes | Account recovery with independent assurance | Never provide a "Skip MFA this time" button |
| Forgot password, still has valid passkey | Depending on policy, use passkey/step-up to set a new password | Never assume old passwords can be "decrypted" from hashes |
| Lost both password and passkey/MFA | Vetted, monitored, and restricted account recovery | Never grant access from an email/username alone |
| Passkey-only account, no password | Only registered methods or compliant recovery | Never enable default password login |
| Privileged account or high-risk action | Require commensurate assurance/step-up; may forbid password fallback | Never weaken requirements just to cut support tickets |
| Widespread MFA provider/KMS outage | Approved incident mode; may pause sensitive auth | Never "fail open" to password-only |
| Disabled account | Reject all disallowed branches | Never treat fallback as a way to reactivate accounts |

**No single default matrix fits every service.** This table guides how to think; engineering teams must define assurance levels, account classes, risks, and applicable regulatory requirements.

## 5. Three Concrete Scenarios

### 5.1. From Passkey to Password + MFA

A user cannot yet use their passkey on a new device.

```text
1. User clicks "Use another method".
2. Server lists/offers methods permitted by policy.
3. User enters password.
4. Server verifies stored password verifier.
5. If password matches, server issues a short-lived pre-auth session.
6. User completes registered independent MFA.
7. Server checks account status, risk policy, and credential version.
8. Only when all conditions pass does it issue a full session.
```

This path is acceptable in apps whose policy allows password + MFA. **However**, if the user needs access requiring **phishing-resistant authentication**, password + TOTP does not satisfy that requirement automatically; restrict access or require a passkey/security key.

### 5.2. Lost MFA Device, Still Knows Password

A dangerous design:

```text
if password_correct and user_clicked("I lost my MFA device"):
    login_success()     # WRONG: client bypasses MFA
```

The proper path must demand **permitted recovery proof**: an unused recovery code, a backup authenticator, or a separately authorized account recovery workflow. If the user holds only a password, **never automatically issue a full session just because they report losing MFA**.

For backup recovery codes, the system must generally bind codes to the account and purpose, limit attempts, check unused status, and **consume atomically** before proceeding. Then prompt the user to re-enroll MFA and inspect suspicious devices/sessions.

### 5.3. Neither Password Nor Passkey Available

This is **account recovery**, not regular login.

Policy may require sufficiently strong random reset links, one or more independent proofs, cooldowns for sensitive changes, alerts to previously verified channels, audited support workflows, or equivalent controls. These choices must be evaluated against takeover and privacy risks.

An email reset token may authorize **setting a new password**, yet must not automatically authorize **disabling MFA**, changing email, and granting a full session in the same request. Those are distinct privileges requiring separate verification.

## 6. Designing Authentication State on the Server

A common mistake is storing only two booleans: `is_logged_in` and `mfa_disabled`. Those booleans fail to express differences between:

- Entering the right password without verifying the second factor.
- Verifying a passkey with user verification.
- Consuming a recovery code without finishing MFA re-enrollment.
- Resetting a password without meeting privileges for a full session.
- Signing in prior to an account lock or authenticator revocation.

An explicit **state machine** prevents bypasses.

```mermaid
flowchart TD
    A["Anonymous"] --> B{"Method permitted?"}
    B -->|Passkey| C["Verify WebAuthn challenge/origin/RP ID"]
    B -->|Password fallback| D["Validate input + rate limit + password KDF verify"]
    B -->|Account recovery| E["Separate evidence-backed recovery flow"]
    C --> F{"Passkey meets policy?"}
    F -->|No| X["Reject/route to controlled recovery"]
    F -->|Yes| G["Evaluate assurance + account status"]
    D --> H{"Password matches?"}
    H -->|No| X
    H -->|Yes| I["Short-lived pre-auth session, restricted privileges"]
    I --> J{"Additional evidence?"}
    J -->|Enrolled MFA| K["Verify MFA"]
    J -->|Recovery code| L["Verify + atomic consume recovery code"]
    J -->|None| E
    K --> M{"Meets policy?"}
    L --> M
    E --> N["Recovery-limited session or controlled reset"]
    M -->|No| N
    M -->|Yes| G
    G --> O{"Sufficient privilege for target?"}
    O -->|Yes| P["Full session + appropriate limits/step-up"]
    O -->|No| N
```

### How Should Session States Be Represented?

| State | Meaning | Privileges to Restrict |
| --- | --- | --- |
| `anonymous` | No authentication evidence | Public routes and initiating flows only |
| `password_verified` | Password known, MFA incomplete | Only completing/routing MFA; no account API access |
| `recovery_in_progress` | Holds evidence within recovery flow | Only approved recovery tasks; no standard API calls |
| `mfa_verified` | Passed MFA factors per corresponding scheme | Can grant access per assurance and risk |
| `phishing_resistant_verified` | Verified phishing-resistant method per policy | Can authorize operations requiring high assurance |
| `restricted_session` | Scoped only to re-configuring/securing account | Never treated as a full session |
| `full_session` | Meets current login requirements | Still requires step-up for sensitive actions |

These are **illustrative state names**, not mandatory standards. Production systems should persist **verified evidence and the actual methods used**, not merely a client-supplied `assurance=high` string.

### Non-Negotiable Constraints

- Pre-auth sessions must be **short-lived**, bound to one account/flow/challenge, and barred from standard APIs.
- After MFA/recovery succeeds, **rotate the session identifier** and enforce session fixation protections.
- Check `credential_version`, `authenticator_version`, or revocation state when upgrading from pre-auth to a full session.
- If a user changes passwords, resets MFA, or the account is locked mid-flow, **never issue a session from a stale snapshot**.
- Authentication evidence must be **generated and updated server-side**; never accept `mfa_completed=true` from requests.
- MFA, passkey, or recovery challenges must bind **purpose**, TTL, attempt caps, and usage status.

## 7. Keeping Password Verifiers Secure Even When Passkeys Are Preferred

A common fallacy: "Users mostly use passkeys, so passwords are just a backup; we can hash faster." In reality, **the backup path is the exact path attackers pick**.

If local passwords exist, verifiers must be stored securely:

| Option | Characteristics | Notes for Fallback |
| --- | --- | --- |
| **Argon2id** | Memory-hard, tunable memory/time/parallelism | Usually preferred for new hashes if library and capacity permit |
| **scrypt** | Memory-hard with `N/r/p` parameters | Suitable alternative when Argon2id is unavailable |
| **bcrypt** | CPU work factor, long deployment history | Mind the 72-**byte** limit, pre-processing, and legacy migration |
| **PBKDF2-HMAC** | CPU cost via iterations, not memory-hard | Fits required library/compliance constraints |
| **Single-pass SHA-256/512** | Too fast against candidate testing | **Never store passwords this way** |
| **Two-way password encryption** | Decryptable with a key | Never use for standard password verifier storage |

All password KDFs require policies covering **unique random salts**, benchmark-driven parameter choices, storage formats containing scheme/version/cost, and rehashing upon successful verification.

### Why Is Rate Limiting Not Enough?

If the password-hash DB leaks, attackers can run dictionary attacks **offline**. No rate limiter on `/login` can see that process. Using Argon2id/scrypt/bcrypt/PBKDF2 makes **each guess** expensive, while MFA/passkeys limit the damage of a guessed password.

However, if fallback requires only a password, attackers can exploit any guessed password directly. **A strong password KDF cannot turn password-only into MFA.**

### What About Passkey-Only Accounts Without Passwords?

Never create `password_hash=SHA256("")`, set default passwords, derive passwords from emails, or silently enable a password fallback. If users are permitted to **add a password later**, registering that new credential is a **sensitive action** requiring re-verification via a sufficiently assured registered method, risk checks, auditing, and alerts.

## 8. Password Creation and Verification Policy for Fallback Branches

A fallback password branch must enforce the **entire password policy**:

1. Accept sufficiently long passphrases and handle Unicode consistently; never silently trim or truncate characters outside documented rules.
2. Screen against common or breached passwords using appropriate checks; avoid ritualistic complexity rules that add little security.
3. Hash new passwords using Argon2id or an approved KDF, fresh CSPRNG salts, and benchmarked parameters.
4. Store scheme/version, salt, and work factor alongside the verifier; **never store plaintext** or two-way encrypted passwords.
5. Verify according to the stored algorithm; never trust an `algorithm` field from the request.
6. If legacy hashes are permitted, verify validly and **rehash from the verified password** into the current configuration using conditional updates.
7. Protect peppers (if used) outside the database; **never omit the pepper** when the secret manager fails.
8. Never send passwords, hashes, salts, peppers, or recovery codes in email alerts.

**Legacy bcrypt:** if an older library silently truncated passwords at 72 bytes, a successful verification on a long string **does not prove the suffix was checked**. Do not automatically rehash the full long candidate into Argon2id as though every byte had been verified; define clear migration/step-up/reset policies.

### Passkey Sign-In Does Not "Upgrade" Password Hashes

When a user signs in via passkey, the server never receives the plaintext password and therefore **cannot compute `Argon2id(password)`** to upgrade an old hash. Upgrading password hashes occurs when the user next signs in with a valid password or sets a new password via a strongly authenticated flow. Never wrap `Argon2id(old_hash)` and treat it as a direct password hash.

## 9. Never Let Fallback Become an MFA-Bypass Path

A frequent buggy pattern:

```python
# BAD EXAMPLE: do not use in real applications.
def insecure_login(password_ok, mfa_available):
    if not password_ok:
        return False
    if not mfa_available:
        return True  # WRONG: missing factor -> drops MFA requirement
    return verify_second_factor()
```

The bug is allowing **client-reported factor availability** to downgrade policy. Knowing a leaked password, an adversary simply claims "no MFA available" to log in.

Another broken pattern:

```text
/password-login: password + TOTP
/legacy-login:  password-only
/mobile-login:  password-only
/support-login: "asked date of birth" -> bypass MFA

=> Web button may look safe, yet the same account is compromised via other endpoints.
```

**Policy must live in a shared authentication service**, governing web, mobile, APIs, admin panels, SSO bridges, and legacy deployments alike. Never carve out unchecked exceptions simply because one client struggles with MFA.

## 10. Python-Like Example: Server-Side Policy for Fallback

This is **typed illustrative pseudocode**, not a complete authentication system. `identity_store`, `password_kdf`, `mfa_service`, `recovery_store`, `session_service`, and `risk_policy` each require secure implementations.

```python
from dataclasses import dataclass
from enum import Enum

class AuthMethod(Enum):
    PASSKEY = "passkey"
    PASSWORD_MFA = "password_plus_mfa"
    PASSWORD_RECOVERY_CODE = "password_plus_recovery_code"
    ACCOUNT_RECOVERY = "account_recovery"

class AccessLevel(Enum):
    DENIED = "denied"
    RECOVERY_ONLY = "recovery_only"
    STANDARD = "standard"
    PHISHING_RESISTANT = "phishing_resistant"

@dataclass(frozen=True)
class VerifiedEvidence:
    # Evidence GENERATED BY THE SERVER after verification, never from the client.
    account_id: str
    method: AuthMethod
    password_verified: bool
    factor_verified: bool
    webauthn_origin_verified: bool
    user_verification_satisfied: bool
    credential_version: int
    authenticator_version: int
    recovery_code_consumed: bool = False

def evaluate_access(
    evidence: VerifiedEvidence,
    account_policy,
    current_credential_version: int,
    current_authenticator_version: int,
) -> AccessLevel:
    if evidence.credential_version != current_credential_version:
        return AccessLevel.DENIED
    if evidence.authenticator_version != current_authenticator_version:
        return AccessLevel.DENIED

    if account_policy.disabled_or_locked:
        return AccessLevel.DENIED

    if evidence.method == AuthMethod.PASSKEY:
        if not evidence.webauthn_origin_verified:
            return AccessLevel.DENIED
        # Real WebAuthn must also verify challenge, RP ID,
        # signature, authenticator data, and related policy.
        if not evidence.user_verification_satisfied:
            return AccessLevel.RECOVERY_ONLY  # Or DENIED per policy.
        return AccessLevel.PHISHING_RESISTANT

    if evidence.method == AuthMethod.PASSWORD_MFA:
        if evidence.password_verified and evidence.factor_verified:
            return AccessLevel.STANDARD
        return AccessLevel.DENIED

    if evidence.method == AuthMethod.PASSWORD_RECOVERY_CODE:
        if (
            evidence.password_verified
            and evidence.recovery_code_consumed
            and evidence.factor_verified
        ):
            # Illustrates a conservative choice: use this flow to
            # re-enroll MFA, not to auto-grant the highest privilege.
            return AccessLevel.RECOVERY_ONLY
        return AccessLevel.DENIED

    if evidence.method == AuthMethod.ACCOUNT_RECOVERY:
        # Independent recovery policy; never grants full login here.
        return AccessLevel.RECOVERY_ONLY

    return AccessLevel.DENIED
```

### Pitfalls to Avoid Interpreting Wrongly in This Example

- `VerifiedEvidence` must be constructed by the **backend** after real verification. If clients can submit an object with every flag `True`, the design is useless.
- `PASSKEY` here receives high access only when external logic completed **full WebAuthn verification**, not merely `origin` and `user_verification`. This function is a **policy gate**, not a WebAuthn verifier.
- `RECOVERY_ONLY` must be a **genuinely restricted session**, not a full session carrying a display label.
- The recovery code branch may grant a different level depending on your threat model, but must never be assumed equivalent to phishing-resistant passkeys.
- `disabled_or_locked` in pseudocode must distinguish **risk locks**, **account suspension**, and **temporary login throttling** per real policy.
- `STANDARD` and `PHISHING_RESISTANT` alone do not capture every assurance standard; real implementations must carry method attributes and verification timestamps.

### Login Orchestration Pseudocode

```text
start_password_fallback(login_identifier, password):
    enforce_request_size_and_source_rate_limit()
    account = server_resolve_identity(login_identifier)
    enforce_account_attempt_limit_before_expensive_KDF(account)

    if no_local_password_credential(account):
        return generic_auth_response()

    record = validate_password_verifier_scheme_and_cost(account.record)
    password_ok = verify_password_by_record_scheme(record, password)

    if not password_ok:
        record_failure_and_return_generic_error()

    pending = create_short_lived_preauth_session(
        account_id=account.id,
        evidence="password_verified",
        credential_version=account.credential_version,
        authenticator_version=account.authenticator_version,
        allowed_next_steps=server_policy_allowed_factors(account),
    )
    return next_challenge(pending)

finish_password_fallback(preauth_session, factor_proof):
    require_valid_and_unexpired_preauth(preauth_session)
    enforce_factor_attempt_limit()
    require_factor_is_registered_and_allowed_for_account()
    verify_factor_and_consume_replay_sensitive_proof_if_needed()
    require_credential_and_authenticator_versions_unchanged()
    access = evaluate_server_evidence_against_policy()

    if access == RECOVERY_ONLY:
        rotate_session_and_issue_limited_recovery_grant()
    elif access == STANDARD:
        rotate_session_and_issue_normal_session()
    else:
        reject_without_full_session()
```

**Important:** nowhere in this flow does "user claims they lack MFA so skip the step" appear. If no suitable factor remains, the system routes to **account recovery** with independent proof or rejects the request.

## 11. Recovery Codes Are MFA Backups, Not a Second Password

Backup recovery codes are typically CSPRNG-generated and issued to users in advance when enabling MFA. When designed for this role, a code serves as a **single-use** substitute for a lost MFA factor **after the password is verified**.

Core requirements:

- Codes have **high entropy**, generated randomly; never six-digit codes derived from DOB or email.
- Server stores a **digest/HMAC or verifier** rather than the raw code, bound to the account, purpose, and active code set.
- Rate-limit by account, source, and flow; never reveal "already used," "wrong code," or "belongs to another account" via differing error messages.
- **Atomic consumption:** if two concurrent requests submit the same code, at most one succeeds.
- Encourage users to store codes in a password manager or secure offline copy; never email the full set by default.
- After use, write audit logs and consider notifying verified channels; allow generating a new code set / re-enrolling MFA after strong step-up.
- Never allow codes with `purpose=mfa-recovery` to satisfy `purpose=password-reset` unless explicitly designed under a separate authorization scheme.

### Why Does Single-Use Require an Atomic Operation?

```text
Request A: check recovery_code_X unused -> yes
Request B: check recovery_code_X unused -> yes
Request A: grant MFA pass
Request B: grant MFA pass
Then both mark the code as used
```

This "read-then-write" pattern allows **replay inside the race window**. Use a DB transaction / conditional `UPDATE` or equivalent atomic primitive:

```sql
-- Illustrative SQL, not a mandatory schema.
UPDATE recovery_codes
SET used_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND code_set_version = :active_version
  AND purpose = 'mfa-recovery'
  AND verifier_digest = :candidate_digest
  AND used_at IS NULL
  AND revoked_at IS NULL
RETURNING id;
```

Treat the operation as successful only when **exactly one row** is updated, alongside checking active set/version within the transaction. If the database lacks `RETURNING`, use transactions and affected-row counts equivalently.

### Does SHA-256 for Recovery Codes Contradict Password Hashing Guidance?

Not necessarily. A random **128-bit CSPRNG** code has a completely different entropy source than a human-chosen password. SHA-256 digests or server-keyed HMAC-SHA256 can be appropriate for storing verifiers of **high-entropy tokens**, whereas single-pass `SHA256(password)` remains **unsuitable** for passwords due to offline dictionary attacks.

If codes are short, low-entropy, or user-chosen, never apply the "SHA-256 is fine for random tokens" argument. Evaluate them as low-candidate secrets and apply corresponding controls.

## 12. Forgot Password Differs from Lost MFA

Keep these workflows independent:

| What the User Lost | What Remains Usable | Workflow and Limits |
| --- | --- | --- |
| Lost passkey on current device | Registered password + MFA | Password fallback if policy permits |
| Lost TOTP device | Password + unused recovery code | MFA recovery, potentially restricted session |
| Forgot password | Registered passkey verified at sufficient assurance | Can **set a new password** after step-up per policy |
| Forgot password | Protected email reset token | Time-bound, single-use password reset; **never disables MFA by default** |
| Lost password and all MFA/passkeys | No standard login method left | Independent account recovery with anti-takeover controls |
| Lost contact email only | Password + MFA/passkey | Change contact via verified sensitive-action flow |
| No methods left and insufficient recovery proof | Cannot prove ownership | May remain unrecoverable; never create a bypass |

**Never silently disable MFA simply because a password reset succeeded.** If policy allows resetting both password and MFA simultaneously, that workflow must be designed and vetted as **full account recovery**, not an unchecked side effect of password reset.

### Changing Email + Password + Resetting MFA

If a fallback path permits all three operations in one low-assurance session, an attacker can **completely hijack every recovery mechanism**. Classify these as high risk, require fresh step-up or trusted methods, send notifications to previously verified channels before changes take effect where appropriate, and bound impact during anomalies.

Never notify only the **newly submitted, unverified email address**, as doing so prevents the legitimate owner from detecting the takeover. Also respect privacy and old-email ownership lifecycles.

## 13. Preventing Algorithm Confusion and Downgrades in Password Verification

Another fallback flaw is **trying alternative hash algorithms** when verification fails, creating a vulnerability:

```text
WRONG:
  try Argon2id(password)
  if mismatch -> try SHA256(password)
  if mismatch -> try MD5(password)
  if mismatch -> allow unlimited retries
```

The server must determine the scheme/version from the **stored record** and invoke only the matching verifier, enforced by an allowlist and resource bounds. Never read `algorithm=sha256` from the request to decide how to verify.

Likewise, fallback authentication methods must follow the **account's registered policy**. Never let clients submit `amr=["mfa"]`, `acr="high"`, `skip_factor=true`, or `passkey_unavailable=true` and have the server honor them.

### Rehashing During Password Login

If an old password verifier uses bcrypt/PBKDF2, after verifying the password and passing policy checks, the system can compute a new Argon2id hash with a fresh salt and current cost. When writing to the DB, use **compare-and-swap / credential version** so concurrent password changes are not overwritten.

If legacy records still contain single-pass SHA-256, establish an explicit migration policy, bound its lifetime, and trigger incident response if old hashes leaked. **Never leave a SHA-256 branch open to rescue any failing login.**

## 14. Rate Limiting Must Surround Every Fallback Path

Fallback paths see less traffic, making them easy to overlook during rate-limiter configuration. Attackers naturally target those very paths.

Protective layers include:

| Layer | Target |
| --- | --- |
| Per-account login attempts | Total password guesses targeting an account across all IPs |
| Per-source / IP / device risk | Blocks sources probing many accounts or automating attacks |
| Per-tenant / global quota | Stops password-spraying campaigns or infrastructure exhaustion |
| MFA/recovery challenge attempts | Limits OTP, backup code, and challenge guesses per flow |
| KDF concurrency limit | Caps CPU/RAM spent running Argon2id/scrypt/bcrypt/PBKDF2 |
| Re-enrollment/reset rate limit | Prevents spam, email flooding, and forced factor churn |
| Session and token limits | Blocks replay, session fixation, and pre-auth session abuse |

**Admission before the KDF:** if counters increment only **after** a password mismatch, hundreds of concurrent requests can rush past and all invoke Argon2id at once. Enforce an atomic attempt quota **before running expensive hashing/verification**, alongside failure-risk counters.

**Avoid permanent hard account lockouts** after a few wrong guesses so attackers cannot lock out victims deliberately. Prefer throttling, step-up, and legitimate recovery; evaluate privileged accounts separately.

### The Argon2id Resource Math

If one Argon2id verify uses ~64 MiB of working memory, 40 concurrent verifications require roughly **2.5 GiB**, before overhead. Per-account rate limits do not prevent 40 requests hitting **40 different accounts**. Thus, a KDF worker pool/semaphore and bounded queue are required.

**MFA does not replace password hashing.** On DB leaks, API rate limits cannot block offline guessing; Argon2id/scrypt/bcrypt/PBKDF2 with salts and tuned work factors remain mandatory.

## 15. Preventing Account Enumeration Through Method-Selection Screens

A UI displaying:

```text
Enter email:
  "This account has a passkey and TOTP"
  "This email does not exist"
  "This account uses password only"
```

lets attackers **enumerate accounts and enrolled MFA methods**. Authentication configuration is sensitive metadata.

To reduce leakage:

1. For unverified identities, avoid revealing account/factor status through response bodies, status codes, messages, or timing when required by your threat model.
2. Certain passkey discovery flows have specific UX and privacy properties; follow **WebAuthn protocol rules** instead of dumping credential lists for any typed email.
3. Show detailed fallback options only after **appropriate evidence** or within server-controlled flows.
4. Do not rely on message masking alone: rate limits, auth challenges, cache/timing differences, and recovery-email side effects can also leak information.
5. For non-existent users, enforce source/global abuse controls so an entirely unthrottled branch does not exist; do not run unbounded password KDFs purely to equalize timing.
6. Audit access logs, telemetry, and UI analytics; never attach raw emails/usernames or factor identifiers as metric labels.

**UX note:** you do not always have to hide every option on public screens if your architecture requires method discovery. The goal is minimizing **abusable differentials** per your threat model while keeping workflows usable.

## 16. Identical External Errors, Classified Internal Errors

Not every fallback failure means "wrong password."

| Internal State | What Happened | Handling |
| --- | --- | --- |
| `BAD_PASSWORD` | Valid password verifier, candidate mismatched | Reject, record failed attempt |
| `MFA_REQUIRED` | Valid password, insufficient factors | Issue pre-auth session only |
| `MFA_PROOF_INVALID` | Invalid MFA proof | Limit attempts, no full session |
| `RECOVERY_REQUIRED` | No suitable factors left | Route to independent recovery, no bypass |
| `RECOVERY_CODE_USED` | Code already consumed | Reject reuse; generic message |
| `POLICY_LEVEL_INSUFFICIENT` | Logged in, insufficient assurance for action | Require matching step-up |
| `INVALID_HASH_RECORD` | Unknown scheme/cost or corrupted record | Fail closed; raise data alert |
| `PEPPER_OR_KMS_UNAVAILABLE` | Cannot verify peppered scheme | Fail closed; never strip pepper |
| `MFA_PROVIDER_UNAVAILABLE` | Cannot verify factor | Follow incident policy; never auto-login password-only |
| `ACCOUNT_DISABLED` | Account disabled | Reject; recovery does not auto-enable |
| `CONCURRENT_CREDENTIAL_CHANGE` | Password/factor changed mid-flow | Abort or re-verify flow per policy |

HTTP responses must not leak granular reasons aiding enumeration or bypasses. However, **internal telemetry must distinguish** wrong passwords, MFA provider outages, corrupted hash records, and resource exhaustion to support investigation.

Never log plaintext passwords, OTPs, recovery codes, hashes, peppers, or WebAuthn private keys. Strip sensitive request values from traces, APMs, and audits.

## 17. When an MFA Provider or KMS Is Unavailable

A seemingly pragmatic decision:

> "If the MFA server is down, temporarily let users pass with just a password so nobody gets stuck."

This is a severe **fail-open security** risk. Adversaries can induce outages or exploit degraded periods to sign in using known passwords.

### Safe Approach

- **Never silently lower security requirements** due to timeouts, network faults, or provider errors.
- Support **pre-registered backup methods** (e.g., backup security key, offline TOTP, or recovery codes) permitted by policy.
- Without reliable verification evidence, **never issue a full session**; a separately verified recovery-limited flow may be offered if appropriate.
- Throttle requests in degraded mode and avoid unbounded MFA/KDF retries that amplify outages.
- Maintain clear outage runbooks, monitor failure rates, and publish accurate service status notices.
- For break-glass emergency accounts, use a **separate, tightly controlled, audited, and reviewed workflow**, never a global `bypass_mfa=true` flag.

Similarly, if a pepper lives in a KMS and the KMS errors out, **never drop the pepper** or fall back to another scheme to verify passwords. A password fallback branch never means falling back to **weaker cryptography**.

## 18. Changing or Deleting MFA Methods Is a Sensitive Action

After completing fallback, a user may want to enroll a new passkey or replace a lost TOTP device. This step is dangerous: an attacker could exploit a **low-assurance recovery session** to delete strong factors and lock in long-term control.

A sound workflow should cover:

1. Verify **fresh authentication/step-up** or recovery proof sufficient for the exact operation.
2. Restrict privileges within recovery sessions: e.g., allow enrolling a new factor only, prohibiting simultaneous email changes, MFA disabling, and sensitive data exports.
3. Notify verified channels whenever **authenticators are added/removed**, passwords change, emails change, or recovery codes are used.
4. When multiple authenticators exist, never delete old methods before **successfully verifying** the new one and committing atomically.
5. Manage `authenticator_version` and session revocation so stale pre-auth sessions cannot continue after changes.
6. For high-risk actions, consider delays, additional approvals, or manual review per policy without creating unrecoverable lockouts.
7. Audit actor, event, timestamp, and source at appropriate detail; never log private keys, secret codes, or passwords.

**Changing a password does not automatically revoke all sessions or disable MFA.** Those policies must be enforced explicitly and consistently across web, mobile, and APIs.

## 19. Testing Downgrade and Bypass Defenses

A solid test suite must cover **every** initiation, transition, verification, and session-issuance path.

| Scenario | Expected Outcome |
| --- | --- |
| Valid passkey, permitted by policy | Properly verifies WebAuthn, grants session at matching assurance |
| Passkey challenge replayed | Rejected; challenge is single-use and time-bound |
| WebAuthn origin/RP ID mismatch | Assertion rejected |
| Passkey fails required user verification | Never grants UV-required assurance level |
| User selects password fallback | Server enforces all policy-required factors |
| Valid password, missing MFA | Pre-auth only; cannot read/modify account resources |
| Wrong password | Rejected; rate-limited; hides account status |
| Client sends `skip_mfa=true` | Zero impact on policy |
| Client tampers with `acr=high` or `amr=["mfa"]` | Server ignores; relies solely on server-verified evidence |
| Client sends `passkey_not_available=true` | Does not drop MFA |
| Password-only mobile/legacy endpoint | Blocked from issuing full session if account requires MFA |
| Same account accessed via email/username alias | Unified per-account limit enforced after identity lookup |
| Valid password, wrong TOTP | No full session issued |
| Valid TOTP, challenge from another account | Rejected |
| TOTP/recovery proof reused | Anti-replay rejects per method rules |
| Valid, unused recovery code for right account/purpose | Atomically consumed once |
| Two requests submit the same recovery code | At most one request succeeds in consuming it |
| Used/revoked recovery code | Rejected |
| Password + recovery code when policy permits restricted recovery only | Does not grant full API access |
| Lost all MFA, password only | No skip button; routes to formal recovery |
| Already-used password reset token | Cannot be reused or auto-disable MFA |
| Passkey-only account without password | Never creates or allows a default password |
| Adding password to passkey-only account | Requires reauthentication and alerts per policy |
| Legacy bcrypt truncated at 72 bytes | Never rehashes unverified suffix as though verified |
| Excessive Argon2id `m/t/p` or abnormal PBKDF2 iterations | Resource bounds validated prior to KDF |
| KMS/pepper failure | Fails closed; never falls back to SHA-256 / no-pepper |
| MFA provider failure | Never issues password-only full session |
| Account disabled while pending | Refuses session after state change |
| Credential/authenticator version changed mid-flow | Flow aborted/re-verified; ignores stale snapshot |
| Two concurrent MFA replacements | Transaction/CAS prevents inconsistent state |
| Fallback logins from hundreds of IPs targeting one account | Per-account limiter aggregates across sources |
| Password spraying across many accounts | Source/global budgets and campaign detection trigger |
| Concurrent Argon2id verifications | KDF concurrency and RAM budget protected |
| Unknown vs. known account | Undistinguishable via status/body/timing or MFA list |
| Fallback/recovery notifications | Correct event sent without passwords/codes/OTPs |
| Logs/tracing/analytics | Contain no secrets or unnecessary MFA data |
| Step-up on sensitive actions | Rejects fallback sessions with insufficient assurance |

### Testing API State Instead of Just the UI

Simply hiding a "Skip MFA" button **does not prove** the backend is safe. Test directly with forged requests to session-completion, factor-change, email-change, password-reset, and token-issuance endpoints. State transitions may occur only with **server-side verified evidence**.

### Concurrency Race Testing

Especially important:

- **Passkey challenge vs. replay:** two submissions of the same challenge; only the first valid one succeeds.
- **Recovery code consume vs. consume:** two requests using the same code; only one update commits.
- **Factor removal vs. pending login:** authenticator revoked while a pre-auth flow is active; stale flow cannot mint a full session.
- **Password reset vs. rehash:** older login must not overwrite the new password.
- **Session issuance vs. account disable:** verify current status right before granting access.

Tests must use **synthetic** accounts, OTPs, and recovery codes within authorized environments.

## 20. Monitoring the Fallback Path

An infrequently used fallback path can become the primary target for credential stuffing. Measure **frequency and risk ratios**, not just aggregate error counts.

| Metric / Event | Purpose |
| --- | --- |
| `auth_fallback_started_total` | Detects spikes in users/adversaries picking fallback |
| `auth_fallback_password_verified_total` | Tracks requests passing the password step without logging passwords |
| `auth_fallback_mfa_failed_total` | Detects second-factor guessing |
| `auth_fallback_recovery_consumed_total` | Tracks recovery code usage |
| `auth_fallback_full_session_issued_total` | Audits that full sessions occur only when policy allows |
| `auth_downgrade_policy_denied_total` | Flags clients requesting invalid privilege levels |
| `auth_recovery_flow_started_total` | Detects abnormal bursts in recovery flows |
| `auth_account_factor_changed_total` | Audits adding/removing passkeys/MFA |
| `auth_kdf_inflight` | Monitors password-path CPU/RAM pressure |
| `auth_mfa_provider_error_total` | Separates provider outages from bad OTPs |
| `auth_enumeration_signal_total` | Tracks identity-probing patterns |
| `auth_session_assurance_denied_total` | Measures step-up triggers and blocked under-privileged calls |

**Never attach emails, user IDs, raw IPs, OTPs, recovery codes, or digests as metric labels.** For incident correlation, use access-controlled internal audits with appropriate pseudonyms/IDs, explicit retention, and zero secret logging.

Warning signs worth alerting on:

- Sharp drop in passkey logins alongside a sudden spike in password fallback.
- Many users simultaneously hitting "MFA device unavailable" right after a deploy.
- Surge in MFA re-enrollments or email changes right after successful password fallbacks.
- A group of sources executing repeated fallback login campaigns across many accounts.
- Full sessions issued without corresponding MFA/passkey/recovery audit records.
- KDF saturation driven by a botnet even before individual account limits trip.

## 21. Common Mistakes

| Mistake | Why Is It Dangerous? | Remediation |
| --- | --- | --- |
| Passkey fails, so ask only for password and grant usual access | Creates a weak path destroying passkey phishing resistance | Password fallback follows policy, usually with MFA/step-up |
| "No MFA" is a client-sent flag | Adversaries forge the flag to bypass MFA | Server relies on stored factor state and recovery policy |
| Using security questions as "second factor" | Still knowledge secrets, easy to research | Require genuine independent authenticators |
| Treating email OTP as equivalent to passkey in every scenario | May lack phishing resistance and factor independence | Evaluate assurance by actual method |
| Using MFA recovery codes instead of passwords | Escalates a backup secret's authority | Bind purpose, pre-auth, and policy |
| Reusing recovery codes | Replay and account takeover | Atomic consumption |
| Letting a pre-auth flow call standard APIs | Turns password-only into full login | Restricted-scope session, TTL, rotate session after MFA |
| Trusting client-supplied `amr`/`acr` | Spoofed assurance claims | Server generates claims from verified evidence |
| Web app enforces MFA, mobile endpoint skips it | Bypass via alternate client | Unified backend policy |
| MFA provider errors let password-only through | Outages become security holes | Fail closed; allow pre-enrolled backup methods |
| Auto-creating password fallback for passkey-only accounts | Unintentionally widens takeover surface | Add credentials only via controlled step-up |
| Storing fallback passwords with single-pass SHA-256 | Cheap offline guessing on DB leak | Argon2id/scrypt/bcrypt/PBKDF2 + salts and costs |
| Increasing Argon2id without concurrency caps | Bots can DoS CPU/RAM | Admission rate limit + KDF pool |
| Hard-locking victims after 5 failures | Enables denial-of-service | Throttling/step-up and safe recovery |
| Password reset auto-deletes MFA | Single-factor reset breaks two-factor defense | Separate recovery authorities and step-up reviews |
| Skipping `credential_version` check before session issuance | Honors invalidated flows | CAS/version checks and revocation |
| Testing only the fallback UI button | APIs remain directly callable | Test backend state machine |
| Omitting audit logs on authenticator changes | Hard to detect account takeovers | Controlled security events/notifications |

## 22. Case Study Exercises

An application has three account cohorts:

- **Group A:** passkey with policy-compliant user verification, plus enrolled password + TOTP.
- **Group B:** password + TOTP, with pre-printed single-use recovery codes.
- **Group C:** passkey-only, with **no** password verifier in the DB.

The product team wants to cut support tickets for lost devices by adding these behaviors:

- **Proposal 1:** When passkey is unavailable, show password fallback; entering the right password grants a full session.
- **Proposal 2:** When TOTP is lost, valid password + checking "No longer have device" removes MFA.
- **Proposal 3:** For Group B, require password + valid recovery code; then place user in a restricted session to re-enroll MFA.
- **Proposal 4:** When a Group C user clicks "Sign in with password," generate a default password and email it.
- **Proposal 5:** When the MFA provider errors out, temporarily allow all accounts password-only login.

### Question 1. Which proposal best fits defense in depth?

**Hint:** **Proposal 3** is the right direction to evaluate: password is still verified, recovery code has an explicit purpose and single-use behavior, and the session grants only MFA re-enrollment rights. Rate limiting, transactions, audits, and clear policies are still required.

### Question 2. Why does Proposal 1 weaken Group A?

**Hint:** Group A has passkeys and TOTP, yet a password-only fallback lets adversaries use a leaked password for full access. Overall assurance cannot rely on the strongest method while a weaker path remains open.

### Question 3. Why is Proposal 2 unsafe?

**Hint:** A checkbox is a **client assertion**, not proof of possession. An attacker holding the password will simply report losing MFA to bypass it. Require recovery codes, backup authenticators, or independent account recovery.

### Question 4. Should default passwords be generated for Group C?

**Hint:** No. Group C opted out of local passwords; adding an unintended weak authentication path raises takeover risk. If enabling passwords is desired, require strong reauthentication and a proper password KDF.

### Question 5. Why is Proposal 5 dangerous even if outages last only a few minutes?

**Hint:** Attackers can wait for or actively trigger MFA provider degradation; a brief password-only window suffices for account takeover. Rely on **pre-enrolled** backup methods or fail closed per policy.

### Question 6. If Group A uses password + TOTP, should they always access every feature restricted to passkeys?

**Hint:** Not necessarily. Password + TOTP lacks the phishing resistance of WebAuthn passkeys; operations requiring high assurance / phishing resistance still need appropriate step-up.

### Question 7. Why do Group A's password verifiers still require strong Argon2id/scrypt/bcrypt/PBKDF2?

**Hint:** Because password fallback still exists and can be targeted. If the hash DB leaks, attackers crack passwords offline; MFA limits impact but does not replace hash protection.

### Question 8. A Group B user changes MFA concurrently with submitting a recovery code on another device. What must be prevented?

**Hint:** Race conditions, accepting revoked codes, and issuing sessions from stale authenticator versions. Enforce atomic consumption, version checks, and transactional consistency.

## 23. Self-Check Questions

**1. Does password fallback mean skipping MFA?**  
No. It only switches authentication paths. Required factor categories and assurance levels are set by server policy, not UI buttons.

**2. Do passkey accounts need a default backup password?**  
No. Enroll new credentials only via authorized flows with strong authentication; passkey-only accounts can have zero local passwords.

**3. If a user knows their password but lost TOTP, should they get a full session immediately?**  
Not if policy requires MFA. They must use a recovery code/backup authenticator or an appropriate account recovery workflow.

**4. Is password + security question strong MFA?**  
No. Both are normally knowledge secrets, not evidence from two independent factor categories.

**5. Does any passkey login automatically satisfy MFA?**  
Not automatically. You must verify the protocol properly and check user verification / authenticator properties per policy.

**6. Why does password fallback still need a strong password KDF even with MFA enabled?**  
Because hashes can leak and be guessed offline. MFA does not make a fast single-pass password hash secure.

**7. Can a spent recovery code be accepted again if the client timed out?**  
Never allow silent replay. Design idempotent/stateful flow handling safely while preserving atomic consumption.

**8. If the MFA provider fails, can MFA requirements be turned off temporarily?**  
Never silently fail open. Use approved backup methods or controlled incident modes rather than auto-granting full sessions.

**9. Why separate pre-auth sessions from full sessions?**  
So a valid password without MFA cannot call APIs or mutate credentials before authentication requirements complete.

**10. Do rate limits on `/login` prevent offline brute force?**  
No. Adversaries holding the hash DB test candidates on private hardware; Argon2id/scrypt/bcrypt/PBKDF2, unique salts, proper work factors, and sound password policies are required.

## Core Takeaways

**Password fallback must be designed as a strictly governed authentication method, not a "skip MFA" button.** When passkeys are unavailable, passwords can participate in a **server-authorized** alternative path, typically paired with appropriate MFA/step-up. When MFA is lost, rely on recovery codes or independent-evidence account recovery — never treat client assertions as grounds to lower security. Protect password paths with **Argon2id/scrypt/bcrypt/PBKDF2 with salts and work factors**, per-account/source rate limits, KDF concurrency caps, pre-auth state machines, atomic consumption, and session versioning. Never let legacy endpoints, outages, password resets, or recovery become weaker takeover routes than your primary login.

## References

- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA selection, factor replacement, recovery codes, and bypass risks.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication, login, throttling, MFA, and user enumeration.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id/scrypt/bcrypt/PBKDF2, salts, work factors, peppers, and hash upgrades.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — password reset tokens, single-use semantics, and recovery abuse prevention.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — pre-auth/full session protection, session fixation, and revocation.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — assurance levels, authenticators, and account recovery.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/) — public-key credential verification model, origin/RP ID, and user verification.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — foundation of the memory-hard password KDF Argon2id.