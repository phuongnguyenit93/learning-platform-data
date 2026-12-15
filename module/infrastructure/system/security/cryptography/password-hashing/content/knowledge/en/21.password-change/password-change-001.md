# Requiring the Current Password

In a system that allows password-based login, **changing a password while already logged in** is a sensitive operation: it changes the secret used to authenticate the account in subsequent sessions. Someone holding a valid cookie or access token **is not necessarily the legitimate account owner**. A session can be stolen, a device can be left unattended without a screen lock, or a browser can be used by someone else. Therefore, a password-change design typically requires the user to **re-enter their current password** (*current password*, *reauthentication*) right before accepting the new password.

The lesson **"Requiring the Current Password"** belongs to the **Password Change** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. This lesson focuses on the purpose and limits of the old-password verification step; how it integrates with **Argon2id, bcrypt, scrypt, PBKDF2**, salt, and work factors; and designing a change flow that is resilient against session hijacking, online password guessing, database errors, and concurrent change requests.

> **Principle:** For a **standard password-change flow on an account that already has a password**, verify the current password against the **stored hash** before writing the new password. However, **never use this requirement to block the forgot-password flow**: when a user does not know the old password, they need an independent **account recovery** flow with appropriate proof and controls.

## 1. Why Is a Logged-In Session Not Enough?

A logged-in session is evidence that **an authentication process occurred** at an earlier point in time. It does not guarantee that the sender of the current request is the person who originally authenticated. Consider three scenarios:

1. **Stolen session cookie:** An adversary uses the account owner's cookie and opens the settings page. If changing the password only requires a valid session, the adversary can change the password to lock the legitimate user out of the account.
2. **Shared logged-in device:** Someone else sits down at an open browser without an OS password or proper screen-locking controls.
3. **Long-lived session:** The user logged in days ago; the confidence level of an old session may be lower than required for changing authentication credentials.

Requiring the current password to be re-entered adds **proof that the sender knows the current secret**. It makes certain account-takeover attacks via exposed sessions harder, though it is not an absolute defense: keylogging malware, phishing pages, or XSS can capture what the user types; an adversary who already knows the old password can still pass this step if other controls are missing.

### 1.1. Distinguishing Related Flows

| Flow | Does the user know the current password? | What must be verified before changing? |
| --- | --- | --- |
| **Password change in account settings** | Typically **yes** | Valid session/account; current password or strong reauthentication per policy; valid new password |
| **Forgot password** | Possibly **no** | Recovery proof from an allowed channel/device, single-use token, and risk controls |
| **Administrator-assisted password change** | Not necessarily | Explicit authorization, privileged workflow, logging/audit, usually providing a mechanism to set a new password rather than knowing the old password |
| **SSO or passkey login with no local password ever set** | No applicable "current password" | Reauthentication via the identity provider/passkey mechanism or a registered strong method |
| **Mandatory post-incident password change** | May or may not | Process defined by risk level; may require an additional recovery/step-up step |

**Do not set weak security questions** or ask only for date of birth, email, or easily guessable codes as a default substitute for the current password. If the user does not know the current password, they must be routed to a risk-assessed recovery process rather than silently skipping verification just because they have a session.

## 2. Security Goals and Limitations of the Current Password

Requiring the current password helps:

- **Reduce the risk of password changes performed using only a compromised session cookie**.
- **Increase authentication assurance immediately before a sensitive operation** without relying solely on when the initial login occurred.
- **Detect when a user no longer remembers the current secret** and direct them to the recovery channel instead of arbitrarily overwriting credentials.
- **Create an enforcement point for risk controls** such as additional multi-factor authentication (*MFA*), device checks, or security notifications.

It does **not**:

- Fully protect against **phishing**, malware/keyloggers, or XSS reading the password field.
- Replace **CSRF protection** for cookie-based password-change requests.
- Replace using **Argon2id/scrypt/bcrypt/PBKDF2 with a unique salt** to store hashes; even with a current-password check, weak leaked hashes can still be cracked offline.
- Eliminate the need for session management, change notifications, password resets, and account recovery workflows.
- Guarantee that **the account cannot be taken over** if an adversary already knows both the password and other authentication factors.

### 2.1. Risks to Model

| Adversary or Condition | Impact on Password Change | Complementary Measures |
| --- | --- | --- |
| Holds only the session cookie | Can send requests as the logged-in user | Reauthentication, CSRF control, check on most recent authentication time |
| Knows the password but lacks MFA | Can attempt login/change if a session is hijacked | MFA, login controls, rate limiting, notifications |
| Has JavaScript execution via XSS | Can read/exfiltrate sensitive data or act as the user | XSS prevention, appropriate CSP, injection prevention, and session design |
| Has leaked database hashes | Can test passwords offline | Dedicated password KDF, salt, work factor, incident response |
| Has access to the recovery email | Can abuse the reset flow if insufficiently controlled | Short-lived, single-use tokens, channel verification, and additional risk-based steps |
| DB failure or race between change operations | Can corrupt credential version or return ambiguous results | Transactions, conditional updates, auditing, and reconciliation |

## 3. Proper Order of the Password-Change Flow

A basic design has three user inputs: **current password**, **new password**, and, if required by the UI, **confirm new password**. However, the server must never trust that the frontend has completed validation; all critical conditions must still be verified server-side.

```mermaid
flowchart TD
    A[Password change request over TLS] --> B[Check session and CSRF]
    B --> C[Rate limit and validate input size]
    C --> D[Read account and current hash]
    D --> E{Does account have a local password?}
    E -->|No| F[Route to appropriate step-up/recovery flow]
    E -->|Yes| G[Verify current password against stored hash]
    G --> H{Match?}
    H -->|No| I[Reject, do not change credential]
    H -->|System error| J[Fail closed and return safe service error]
    H -->|Yes| K[Check new password and MFA/risk policy]
    K --> L[Hash new password, fresh salt, current cost]
    L --> M[Conditionally update credential in transaction]
    M --> N{Write succeeded?}
    N -->|No| O[Do not claim success, handle race/error]
    N -->|Yes| P[Revoke or update sessions, send secure notification]
```

The detailed order can be tuned to avoid unnecessary KDF work. For example, request length and format checks, rate limiting, and CSRF checks should run **before** CPU/RAM-intensive hash operations; it is also necessary to restrict invoking the KDF when input is oversized. However, the server must only **write the new hash** once all conditions and the current account state have been verified.

### 3.1. Invariants

\[
\begin{aligned}
\text{Cannot verify current password}&\Rightarrow\text{do not change credential};\\
\text{Current password verification fails}&\Rightarrow\text{do not create a new hash record};\\
\text{New password accepted}&\Rightarrow\text{hash with a fresh salt and current cost};\\
\text{Credential changed concurrently}&\Rightarrow\text{do not overwrite the newer record};\\
\text{Commit outcome uncertain}&\Rightarrow\text{do not claim password change succeeded}.
\end{aligned}
\]

These are **design conditions that must be enforced** across the application, repository, transaction, and session layers—they do not hold automatically just because a `PATCH /password` endpoint exists.

## 4. Verifying the Current Password Against the Stored Hash

The application must not have a `current_password_plaintext` column in the database. For a system using Argon2id, the proper flow is:

```text
Account creation:
  current_password
      + random_salt_1
      + Argon2id(m, t, p)
      -> encoded_hash_1
  database stores encoded_hash_1

Password change:
  entered_current_password
      + stored encoded_hash_1
      -> verification library -> MATCH or MISMATCH

If MATCH and other policies pass:
  new_password
      + random_salt_2
      + Argon2id(new_m, new_t, new_p)
      -> encoded_hash_2
  database conditionally replaces encoded_hash_1 with encoded_hash_2
```

**Salt is not a secret**; having a distinct random salt for each hash generation makes two hashes of the same password differ. The salt used for verification **is the salt embedded in the old hash**—do not generate a new salt and compare hash strings using `==`.

### 4.1. Distinguishing Password Errors from Execution Errors

| Situation | Internal Meaning | Appropriate Action |
| --- | --- | --- |
| Old password does not match a valid hash | `CURRENT_PASSWORD_MISMATCH` | Reject change; apply rate limiting and appropriate response |
| Corrupted or truncated hash | `INVALID_STORED_HASH` | Do not repair hash from unverified input; handle data/recovery |
| Unsupported legacy format | `UNSUPPORTED_SCHEME` | Do not fall back to a fast hash; controlled migration or recovery |
| KDF error / insufficient RAM | `PASSWORD_VERIFY_ERROR` | Do not change; flag service incident |
| Database unavailable | `CREDENTIAL_STORE_UNAVAILABLE` | Do not guess password state; handle error, safe retry/reconciliation |
| Old password correct but new policy fails | `NEW_PASSWORD_REJECTED` | Do not write hash; explain new requirement at an appropriate level |
| Old password correct but changed in another flow | `CREDENTIAL_VERSION_CONFLICT` | Do not overwrite; require reauthentication against current record |

Do not write `except Exception: return "Current password is incorrect"`. A resource failure or corrupted hash does not prove the user entered the wrong password. The HTTP layer can restrict details to avoid leaking data; internal observability still needs accurate error codes.

## 5. Python Example: Adapter for Checking Current Password with Argon2id

This example uses `argon2-cffi` in a Python environment. It can be installed via `python -m pip install argon2-cffi`. The parameters here are solely to **illustrate the API** and must be benchmarked on real infrastructure before production use.

```python
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class VerifyOutcome(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    ERROR = auto()


password_hasher = PasswordHasher(
    type=Type.ID,       # Argon2id
    memory_cost=65536,  # KiB; 64 MiB per hash, illustrative
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def verify_current_password(
    current_password: str,
    encoded_hash: str,
) -> VerifyOutcome:
    if not isinstance(encoded_hash, str) or len(encoded_hash) > 512:
        return VerifyOutcome.INVALID_HASH

    # Syntax pre-check only; metadata integrity and allowed
    # cost/format bounds MUST be protected BEFORE RAM-heavy KDF execution.
    if not encoded_hash.startswith("$argon2id$"):
        return VerifyOutcome.INVALID_HASH

    try:
        password_hasher.verify(encoded_hash, current_password)
        return VerifyOutcome.MATCH
    except VerifyMismatchError:
        return VerifyOutcome.MISMATCH
    except InvalidHashError:
        return VerifyOutcome.INVALID_HASH
    except VerificationError:
        return VerifyOutcome.ERROR
    except (MemoryError, OSError):
        return VerifyOutcome.ERROR


def make_new_password_hash(new_password: str) -> str:
    # The library generates a fresh random salt each time.
    return password_hasher.hash(new_password)
```

**Exception catching order matters:** in common versions of `argon2-cffi`, `VerifyMismatchError` is a subclass of `VerificationError`. Catching `VerificationError` first would swallow the mismatch branch and misclassify errors. In production, pin the library version, test the exception contract, and handle unexpected errors at the service/request boundary so **no session is issued and no credential is written**.

The example function handles Argon2id strings. If an old record uses **bcrypt, scrypt, or PBKDF2**, dispatch to the right verifier according to an **approved** legacy scheme allowlist; do not alter the hash prefix, do not guess the algorithm from character length, and never automatically fall back to MD5.

### 5.1. Why Not Write the Old Password as the New Hash?

During a password change, there are two distinct operations:

- **Verify** the old password against the stored hash to prove the user knows the current secret.
- **Hash** the new password to replace the record after full validation.

Do not store both passwords, do not hash the old password and overwrite the record instead of using the new password, and do not edit cost parameters inside an old PHC string to fake an upgrade. Every time a **new hash is created**, it requires a fresh salt and policy-compliant KDF work.

## 6. Policy for Accepting a New Password

Checking the current password is a condition to **permit the change**, not a criterion for evaluating the **strength of the new password**. A sound design applies an independent password policy:

1. **Length and passphrases:** support long passwords, password-manager-generated passwords, and passphrases; do not force users into character composition rules that hurt memorability without proportional benefit.
2. **Breached passwords:** check against breach/safety datasets using an appropriate privacy-preserving design; avoid sending plaintext passwords to an external service without an approved security design.
3. **Reasonable size limits:** block oversized requests before the KDF; never silently truncate passwords, especially with bcrypt and the byte limit of many implementations.
4. **Consistent Unicode handling:** if normalization is applied, keep it consistent across registration, login, and password change. Do not silently `trim()` or lowercase a password without the user knowing.
5. **New password differs from current password:** may be required by policy, but verify this using the **API that verifies the old hash against the new password** or an equivalent secure mechanism; do not compare the new hash string with the old hash string because their salts differ.
6. **New password confirmation:** if a `confirm_new_password` field is present, verify it on the server; encourage password manager usage and support pasting.

When rejecting a new password due to policy, do not disclose sensitive details about the current hash, do not log the new password, and do not modify the old credential. Handle `NEW_PASSWORD_REJECTED` separately from `CURRENT_PASSWORD_MISMATCH` so the user receives accurate guidance.

### 6.1. Distinguishing New Password Confirmation from Current Password

`confirm_new_password` only helps catch typos in the **new password**; anyone who can operate the UI can type the same string into both fields. It **does not prove** the operator knows the current password. Therefore, never substitute `confirm_new_password` for `current_password`.

### 6.2. Do Not Use Password History Arbitrarily

Some organizations prohibit reusing recent passwords. If truly required, history must store **hashes with individual salts and parameters**, never plaintext or fast digests like SHA-256/MD5. The check mechanism must be designed not to leak or recover old passwords, account for the additional KDF cost, and comply with privacy/retention policies. Do not accumulate unbounded password history by default just for "extra safety."

## 7. Atomic Database Updates and Race Prevention

A major bug in password change is **TOCTOU** (*time-of-check to time-of-use*): the server verified against the hash as read at check time, but by the time it writes, the account's password may already have been changed by another request.

Example:

```text
T0: Request A reads hash of password X, credential_version = 7
T1: Request B reads hash of password X, credential_version = 7
T2: A verifies X successfully, prepares to replace with Y
T3: B verifies X successfully, prepares to replace with Z
T4: A UPDATE -> hash(Y), version = 8
T5: B UPDATE without version check -> hash(Z), version = 8 or 9

Consequence: Request B overwrites A's result even though B only
             verified against the stale state.
```

**Solution:** update the credential record using **compare-and-swap** (CAS) or an equivalent transactional mechanism, conditioned on the account/credential still being at the exact version that the server read and verified.

### 7.1. Illustrative SQL for Conditional Update

```sql
-- PostgreSQL-style SQL pseudocode; parameters are always bound.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    credential_version = credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_credential_version
  AND password_hash = :expected_old_encoded_hash
RETURNING credential_version;
```

If the update affects **0 rows**, treat it as a **conflict or state mismatch**. Do not automatically retry by reading the new version and writing `new_encoded_hash` **without re-verifying the current password** against the new record. If another change request won the race, the remaining request must reauthenticate against the current state or be handled via an evaluated synchronization mechanism.

If using a case-insensitive DB collation, ensure the CAS predicate on the encoded hash performs **exact byte/character comparison**; Base64 in hashes is case-sensitive. A DB-level `credential_version` provides an additional useful concurrency lock and can be used in session revocation mechanisms.

### 7.2. Transactions and Hash Generation Timing

Argon2id/scrypt can consume tens of MiB of RAM and take noticeable time. Typically one should:

1. Read the credential snapshot and verify the old password in a load-limited path.
2. Check the new password policy, then generate the new hash **before opening a long write transaction**.
3. Use a short transaction to check the CAS condition, update the credential, increment the version, and record appropriate outbox/audit events.
4. Only announce success once **commit confirmation** exists and all business invariants hold.

If the request times out right after sending `COMMIT`, the application may **not know for sure whether the transaction persisted**. Never simultaneously declare a definite password-change failure and perform an un-reconciled fallback write; handle unknown commit outcomes via an operation ID/idempotency model or server-side reconciliation following a safe procedure that avoids leaking account state.

### 7.3. Do Not Blindly Synchronize External Side Effects

A credential change may trigger session revocation, alert emails, and audit logging. If an email is sent **before commit**, the user may receive a "password changed" notice when the database actually rolled back. For asynchronous events, write an **outbox event within the same transaction**, then let a worker process it post-commit.

If policy requires **immediate session revocation**, an asynchronous outbox alone may not suffice. Design a `credential_version`/session-state check layer or a revocation mechanism enforced on the next request verification, while recognizing that already-issued self-contained access tokens can remain valid until expiration if the system has no revocation check.

## 8. Illustrative Service Model: Clear State Classification

The following pseudocode combines current-password verification with atomic replacement. It describes the responsibilities of the business layer and **is not an endpoint ready to copy-paste into production**.

```text
function change_password(authenticated_session, current_password, new_password):
    enforce_TLS_and_request_size_limits()
    enforce_CSRF_protection_if_cookie_authenticated()
    rate_limit_sensitive_action(authenticated_session, request_context)

    account_id = authenticated_session.server_verified_account_id
    if account_id is None:
        return UNAUTHENTICATED

    try:
        credential = repo.load_current_credential(account_id)
    except database_unavailable:
        internal_event("CREDENTIAL_STORE_UNAVAILABLE")
        return TEMPORARILY_UNAVAILABLE

    if credential is None or credential.scheme not in APPROVED_SCHEMES:
        internal_event("CREDENTIAL_UNAVAILABLE_OR_UNSUPPORTED")
        return SECURE_RECOVERY_REQUIRED

    result = verify_using_exact_scheme(
        credential.scheme,
        credential.encoded_hash,
        current_password
    )

    if result == MISMATCH:
        record_failed_current_password_attempt_safely()
        return INVALID_CURRENT_PASSWORD

    if result != MATCH:
        internal_event("CURRENT_PASSWORD_VERIFICATION_FAILURE")
        return TEMPORARILY_UNAVAILABLE

    if not additional_step_up_policy_satisfied(authenticated_session):
        return FURTHER_AUTH_REQUIRED

    if not password_policy_accepts(new_password):
        return NEW_PASSWORD_REJECTED

    if verify_new_password_against_current_hash(new_password, credential):
        return NEW_PASSWORD_MUST_DIFFER

    try:
        new_encoded_hash = current_password_hasher.hash(new_password)
    except kdf_resource_or_execution_error:
        internal_event("NEW_PASSWORD_HASH_FAILURE")
        return TEMPORARILY_UNAVAILABLE

    updated = repo.update_if_credential_unchanged(
        account_id,
        expected_version=credential.version,
        expected_hash=credential.encoded_hash,
        replacement_hash=new_encoded_hash,
        next_scheme=CURRENT_PASSWORD_SCHEME,
        append_audit_and_revocation_event=True
    )

    if updated == CONFLICT:
        return REAUTHENTICATION_REQUIRED
    if updated != COMMITTED:
        return TEMPORARILY_UNAVAILABLE_OR_RECONCILE

    enforce_session_revocation_policy()
    return PASSWORD_CHANGED
```

**Points to keep in mind when turning this into real code:**

- `verify_new_password_against_current_hash` is a **separate verify call** with the new password to check for reuse of the old password; it can fail with a system error, not just return a Boolean. If policy does not forbid password reuse, this step can be omitted.
- `record_failed_current_password_attempt_safely` must not log the password; prevent an adversary from locking out an account by repeatedly submitting wrong passwords.
- `updated == COMMITTED` is only true when the transaction/DB has confirmed the commit; if the connection drops right at commit time, route to reconciliation.
- When additional MFA/reauthentication is required, do not grant change privileges before that step finishes.
- Session revocation must be designed consistently with account/version state; not every cookie, token, or mobile session automatically expires just because a hash column changed.

## 9. Protecting the Endpoint Against Brute Force and Abuse

The `current_password` field can become an **online password-testing oracle**. If an adversary holds a session but does not know the password, they can try many candidates to change the password. Each Argon2id verification also consumes server resources.

### 9.1. Rate Limiting Based on Appropriate Signals

Apply rate limiting and risk controls using multiple signals:

- The account and session performing the operation.
- Traffic source, device characteristics, and anomalous behavior.
- Number of incorrect current-password attempts under a bounded policy, avoiding easily abused lockouts.
- Concurrency level of KDF operations, RAM/CPU budget, and per-instance queues.
- Frequency of successful password changes, as repeated successful requests can also indicate a hijacked session.

**Offline guessing** cannot be prevented solely by endpoint rate limiting; once an attacker obtains a copy of the hashes, they no longer call the API. Hashes must be stored with Argon2id/scrypt or an approved KDF with proper salts and cost.

### 9.2. CSRF and Request Integrity

For cookie-based authentication, the password-change endpoint must have appropriate **CSRF** protection: anti-CSRF tokens, Origin/Referer checks where applicable, SameSite, and session-protection cookie policies. **SameSite is not a standalone control** for all scenarios and does not replace server-side verification.

Do not rely on the frontend only showing a form after a button click. Sensitive decisions belong on the server. Password change should use a request method/endpoint that cannot be triggered by a standard GET page load.

### 9.3. Protecting Data in Transit and Temporary Storage

- Only transmit current password and new password over **TLS**; never put them in URLs, query strings, redirects, analytics events, or localStorage.
- Do not retain `current_password` in the service longer than necessary; keep it out of queues, events, debug logs, and crash reports.
- Do not print `new_encoded_hash` to logs. Even though it is not plaintext, a leaked hash copy can still be used for offline password guessing.
- If a framework/monitoring agent automatically captures request bodies or local variables, configure **redaction at the source** rather than merely deleting a few `logger.info` lines.
- Use parameter binding when writing to the DB; never concatenate passwords or account IDs into SQL strings.

## 10. Recent Reauthentication and MFA

Requiring the current password is one form of **reauthentication**. Systems with high-risk policies can add MFA or **step-up authentication** (raising authentication assurance immediately before the operation).

| Signal / Control | Role | What to Watch Out For |
| --- | --- | --- |
| Current password | Proves knowledge of the current password secret | Does not stop an adversary who already knows the password |
| MFA with registered factor | Adds proof beyond the password | Factor types and recovery paths must be evaluated; avoid MFA fatigue |
| Recent authentication | Allows change only within a short window after reauthentication | Time must be **server-verified**; never trust client timestamps |
| Device/session risk | Identifies unusual location, device, or session | Do not base conclusions entirely on a single easily spoofed signal |
| Notification email | Helps the account owner spot unauthorized changes | Does **not** replace verification immediately before the change |
| Out-of-band approval | Can increase safety under high risk | Do not send tokens through an adversary-controlled channel and treat them as independent |

**MFA does not automatically mean the current-password requirement can be dropped across all systems.** Allowing another strong authentication step to substitute must be defined as explicit policy based on the account model, operation risk, and recovery capabilities; especially for passwordless accounts or identity-provider-linked accounts, never ask for a nonexistent local password.

### 10.1. Do Not Blindly Trust "Logged In 5 Minutes Ago"

A session can be stolen right after login. Recent authentication time is a **signal**, not necessarily a substitute for current proof. If a product enforces a "reauthenticated within N minutes" policy, that state must be managed server-side, bound to account/session/operation type, protected against replay, and immutable from the client. For high-risk actions, reauthentication may be required even when the session is fresh.

### 10.2. Accounts Without a Local Password

If a user logs in solely via SSO or passkey, a `current_password` field may have no meaning. Forcing them to enter a "current password" creates broken UX and risks having them type their identity-provider password into an application that has no business handling it. Use the identity provider's step-up flow or an appropriate supported reauthentication method, then determine whether setting a local password is allowed per product policy.

## 11. Forgot Password Is Not Password Change

This is essential: requiring the current password **must never leave the account owner permanently locked out** if they forgot their password.

### 11.1. Post-Login Password Change

The user knows the old password, holds a valid session, and wants to choose a new password. The application verifies the current password (and any additional factors), then hashes the new password with a fresh salt and saves it via CAS.

### 11.2. Password Reset When Forgotten

The user does not know the old password or cannot log in. The system **does not verify the current password**, instead relying on proof from a **purpose-built recovery flow**, such as an unpredictable, short-lived, single-use reset token sent over a registered, controlled channel; sensitive accounts may require additional measures.

Upon successful reset:

1. Verify the validity, target, and single-use property of the reset proof via server-side mechanisms.
2. Validate the new password policy and create an encoded hash with a **fresh salt**.
3. Update the credential, invalidate the reset token, and increment the credential version **atomically** within a consistent transaction/design.
4. Revoke or re-evaluate existing sessions per policy; send a notification to the verified channel without including the new password.

Never email the old password, never store decryptable passwords solely to serve "forgot password," and never change the hash when the reset token is invalid. **Forgot password** and **password change** should have separate endpoints, permissions, and telemetry so they do not create a bypass around the current-password check.

### 11.3. Why "Email Access" Is Not Equivalent to Current Password

Email reset is a way to prove control over a registered channel, not proof that the user knows the old password. Security depends on email security, tokens, single-use enforcement, lifetime, and other risk signals. A sound design acknowledges this as a **recovery path with a different threat model**, rather than pretending it verified the current password.

## 12. What Should Happen to Sessions After a Password Change?

A successful password change alters the secret used for authentication. Depending on risk level and policy, the system may:

- **Revoke other sessions**, keeping the session just used for the change if reauthentication was sufficiently strong.
- **Revoke all sessions**, forcing re-login with the new password or appropriate passkey/MFA.
- **Increment `credential_version`** and validate sessions/tokens against the version when handling requests so prior credentials are no longer accepted.
- Revoke refresh tokens, active reset tokens, or related credentials per policy; consider privileged API tokens/sessions.
- Send a change notification to the verified address/channel with an abuse-resistant "I did not do this" remediation path.

**Updating the DB hash does not automatically invalidate issued sessions.** With unexpired self-contained JWTs and no backend revocation check, access tokens can continue to be accepted until expiration. Therefore, design the session lifecycle and revocation scope intentionally rather than just running `UPDATE password_hash`.

### 12.1. When to Send Notifications

Send security notifications **after the DB confirms the change has committed**. If an email goes out before the transaction and the DB rolls back, the user receives a false notice. A transactional outbox can ensure the change event is recorded alongside the credential in the DB; a worker processes it post-commit and must tolerate retries/duplicate delivery within designed bounds. Never include passwords or hashes in emails.

## 13. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Checking only cookie/session without reauthentication | Compromised session allows password replacement | Verify current password or equivalent step-up per policy |
| Using `confirm_new_password` instead of current password | Does not prove knowledge of current secret | Separate the two fields and validation goals |
| Hashing current password with a new salt and comparing strings | Usually fails to match even when password is right | Call `verify` against the stored encoded hash |
| Storing old plaintext password for comparison | Complete secret exposure if DB/logs leak | Store only dedicated password hashes |
| Hashing new password with MD5/SHA-256 under high load | Creates weak records vulnerable to offline cracking | Fail closed; bound load/workers, never downgrade KDF |
| Catching all exceptions as "wrong current password" | Masks DB/KDF failures, causes false lockouts | Separate mismatch from internal execution errors |
| Accepting any legacy scheme when verification fails | Opens downgrade paths / hard-to-control logic | Scheme allowlist and time-bounded migration |
| Updating hash without version check | Concurrent request overwrites new password | Compare-and-swap, transactions, and state checks |
| Not revoking sessions after change | Stolen cookies/tokens can remain active | Design revocation and credential version |
| Requiring current password in "forgot password" flow | Account owner cannot self-recover | Use reset flow with independent proof |
| Logging `current_password`/`new_password` or hashes | Creates secret leak bypassing KDF protection | Redaction across the entire log/APM pipeline |
| Checking CSRF only on the frontend | Forged requests can bypass the UI | Server-side CSRF protection and session boundaries |

## 14. Testing Behavior and Real-World Scenarios

To evaluate thoroughly, do not test only "right old password -> change succeeds." Test failures and resource contention as well.

### 14.1. Test Matrix

| Scenario | Expected Result | Must Not Happen |
| --- | --- | --- |
| Valid session, right current password, valid new password | New hash, fresh salt, commit and session policy applied | Storing plaintext or granting excessive sessions |
| Wrong current password | Rejected, hash/version unchanged | Generating a new hash or incrementing version |
| Stored hash corrupted | Report internal verification error, no change | Treating as normal mismatch and auto-repairing hash |
| DB unable to read credential | Fail closed, return safe service error | Using stale cached data to overwrite |
| KDF out of RAM / fails to run | Account unchanged, report KDF failure | Falling back to SHA-256 |
| Two concurrent change operations reading same version | Only one CAS update succeeds | Later request overwriting earlier request |
| New password matches old password | Handled per defined policy | Comparing encoded hashes (different salts) and concluding wrongly |
| Client sends request missing CSRF token | Rejected per CSRF policy | Changing password simply because cookie exists |
| Change succeeds but email worker fails | Credential stays consistent; appropriate outbox/retry | Rolling back password due to email side effect |
| Old tokens/sessions after change | Revoked per policy and enforcement verified | Assuming all JWTs are invalidated with no revocation mechanism |
| User forgot old password | Routed to appropriate reset/recovery | Skipping authentication or locking user out indefinitely |
| Passwordless/SSO account | Step-up via correct provider/method | Forcing user to enter nonexistent local password |

### 14.2. Scenario A: Hijacked Cookie

An attacker holds a cookie from a logged-in browser but **does not know the current password**. The system only asks for `new_password` to change the password.

**Analysis:** The cookie alone suffices to take over credential changes. Reauthentication, CSRF protection, rate limiting, and session management policies are needed. Requiring the current password reduces this risk, though it does not prevent cases where the adversary also stole the password.

### 14.3. Scenario B: Salt Causes Two Hashes to Differ

A user enters the correct current password. The code calls `hash(current_password)` to produce a new string, compares it with `==` against the stored hash, and always concludes it is wrong.

**Analysis:** Each hash call generates a new salt, so two strings cannot be compared that way. You must call `verify(stored_hash, current_password)` so the library uses the salt and parameters embedded in the old hash.

### 14.4. Scenario C: Two Tabs Changing the Password Simultaneously

Tab A and Tab B both load hash version 4 and both verify password X. Tab A changes to Y first; Tab B later changes to Z relying only on its stale verification result.

**Analysis:** With an unconditional `UPDATE`, Z can overwrite Y. CAS on `credential_version` and/or encoded hash is required; on conflict, Tab B must not bypass re-verifying the new state.

### 14.5. Scenario D: Corrupted Hash in Database

When reading the hash, the service encounters a truncated Argon2id PHC string because the storage column was too short. The user submits their current password, but the verifier reports an invalid format.

**Analysis:** This is a **data error**, not proof of a wrong current password. Do not grant permission to change, and do not create a hash from unverified input; log an internal safe error code and handle schema/recovery through appropriate channels.

### 14.6. Scenario E: Forced Password Verification After Forgetting

A user lost their password but still has a browser session. The application requires knowing the current password to change it, yet provides no reset/recovery option.

**Analysis:** A valid recovery path is missing. You should not skip the current password just because a session exists, but you must support an independent forgot-password flow with suitable reset proof and risk limits.

### 14.7. Scenario F: Password Changed but Old Tokens Remain Valid

A user successfully changes their password; the application writes the new hash but does not manage issued refresh tokens and sessions. An attacker holding an old token can still call APIs.

**Analysis:** Changing the hash does not trigger automatic session revocation. Session invalidation, token revocation, or appropriate credential-version checks are needed, and you must avoid claiming all tokens were revoked when no enforcement mechanism exists.

## 15. Code Review Checklist: Requiring the Current Password

- [ ] Distinguish **password change** (with current password) from **forgot password/reset** and passwordless/SSO accounts.
- [ ] Endpoint checks server-side session, TLS, CSRF, request size limits, and rate limiting before expensive KDF work.
- [ ] Current password is verified against the **stored hash**, salt, and parameters of that exact record.
- [ ] Adapter layer verifies the exact Argon2id/bcrypt/scrypt/PBKDF2 scheme; legacy schemes only in an allowlist with a migration policy.
- [ ] Distinguish mismatch from invalid hash, KDF error, and DB outage; **fail closed** when verification cannot complete.
- [ ] New password is checked for length, validity, and exposure risk per policy without enforcing weak rules or silent truncation.
- [ ] New password is hashed using an approved KDF, fresh salt, and benchmarked work factor; never fall back to a fast hash.
- [ ] Never use `confirm_new_password` as proof of current password.
- [ ] Use short transactions and CAS/credential version so parallel password changes cannot overwrite each other.
- [ ] Return success only upon clear DB commit; unknown commit outcomes are safely reconciled.
- [ ] MFA/step-up and recent authentication time are enforced server-side commensurate with sensitivity.
- [ ] Have a policy for post-commit session/refresh-token revocation and secure notifications; understand limits of self-contained JWTs.
- [ ] Never log old password, new password, encoded hash, tokens, pepper, or request bodies; use safe event codes.
- [ ] Have tests for wrong/right passwords, corrupted hashes, KDF OOM, DB timeout, concurrent changes, CSRF, session theft, reset flow, and passwordless accounts.

**Conclusion:** Requiring the **current password** during a password change is an important safeguard against someone else holding a valid session. However, real security depends on **verifying against the stored password hash** rather than reversing or re-hashing to compare; **storing the new password with an appropriate salt and work factor**, updating credentials atomically, managing sessions, and supporting a separate recovery path. Whenever verification fails or the write outcome is uncertain, **do not change the credential and do not claim success**, while classifying errors for operations without leaking sensitive information.
