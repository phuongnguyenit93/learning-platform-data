# Password Change Behavior

> **Chapter:** Password Lifecycle
>
> **Module:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords against offline guessing threats; distinguishing password hashing from general encryption; using Argon2id, bcrypt, scrypt, PBKDF2, salts, cost parameters, hash upgrade mechanisms, and login-flow protections.

## 1. Password change is a sensitive security operation

**Password change** is the action where a logged-in user proactively replaces their current password with a new one. The desired outcome is not merely updating the `password_hash` column. The system must ensure **the requester is authorized to perform the action**, **the new password meets policy**, **the new hash is generated properly**, **old sessions are handled**, and **the user receives confirmation**.

Example: Lan discovers she reused the same password across multiple websites. Lan opens **Settings → Security → Change Password**, reauthenticates with her current password, enters the new password, confirms, and saves. Upon success, Lan's account must verify the new password and reject the old one. Login sessions already open on other devices must be handled according to account security policy.

In the **Password Lifecycle** chapter, password change connects these stages:

`Current password → Verify permission to change → Accept new password → Generate new hash → Safe update → Session handling → Notification`.

**Terminology distinction:** password change normally requires the user to know their current password; **password reset** is the recovery flow when they have forgotten their password or cannot authenticate with the old one. Both flows share a similar step for creating a new hash, yet how account control is proven differs.

## 2. When should users change their passwords?

Periodic password changes on a rigid schedule should not be treated as a default security measure. Forcing users to rotate passwords continuously without signs of risk can lead them to pick easily guessed passwords or merely change a trailing character. Instead, systems should support changing passwords at any time and require a change when justified by security signals.

| Scenario | Expected behavior |
| --- | --- |
| User proactively improves security | Can change in account settings after appropriate reauthentication. |
| Evidence or suspicion of password exposure | Change promptly, review active sessions, revoke risky sessions, and consider MFA. |
| Account compromise | Disable suspicious access, require setting a new password through a secure flow, review incident and old sessions. |
| User forgot current password | Use the **reset** flow; do not create exceptions bypassing verification inside the normal change flow. |
| System raises Argon2id parameters or migrates from bcrypt/PBKDF2 | Typically **rehash on successful login**, not necessarily forcing users to change passwords themselves. |

Changing hashing algorithm configuration and changing the password itself are two distinct events. **Rehashing** can happen without the user's password changing; **password change** must hash a new secret and handle session impact.

## 3. Threats to account for

A password change feature can be abused even when the password hashing algorithm itself is very strong:

- **Session hijacking:** an attacker holding a valid login cookie could try to change the password for persistent takeover. An active session alone is not always enough to permit changes.
- **CSRF:** if the endpoint relies solely on browser cookies, a malicious website could trigger a request from the victim's session. Server-side CSRF protection is required.
- **Guessing the current password:** the password change endpoint becomes a password-guessing oracle if rate limiting is absent.
- **Weak or reused new password:** changing `MatKhauCu#1` to `MatKhauCu#2` usually provides little security improvement.
- **Concurrent update races:** a login upgrading the hash or two simultaneous password-change requests can overwrite each other.
- **Old sessions remain valid:** an attacker holding a stolen session or refresh token retains access even though the login password changed.
- **Secret leakage:** request bodies, logs, exceptions, telemetry, URLs, or analytics events might inadvertently retain plaintext passwords.

Therefore, the design must combine **reauthentication, request protection, password hashing, data consistency, and session management**.

## 4. User-facing password change flow

The UI typically provides three fields: **Current password**, **New password**, and **Confirm new password**. The confirmation field catches client-side typos; the server must still validate all conditions. Password managers must be allowed to generate, paste, and autofill long passwords; pasting should not be disabled.

~~~mermaid
sequenceDiagram
    actor U as User
    participant UI as Browser
    participant API as Auth service
    participant DB as Database
    participant S as Session manager
    U->>UI: Enter current password and new password
    UI->>API: POST over HTTPS with CSRF protection
    API->>API: Validate session and reauthentication
    API->>DB: Read current hash and version
    DB-->>API: Hash + version
    API->>API: Verify current password, validate new password
    alt Invalid
        API-->>UI: Return appropriate error, apply attempt limits
    else Valid
        API->>API: Hash new password with fresh salt
        API->>DB: Conditional update and increment version
        alt Update conflict
            DB-->>API: 0 rows updated
            API-->>UI: Ask user to verify again
        else Update succeeded
            API->>S: Revoke or refresh sessions
            API-->>UI: Confirm successful change
            API-->>U: Security notification
        end
    end
~~~

Server-side steps:

1. **Identify the target account via session:** do not trust a client-supplied `userId` as the authority for which account to modify; check that the session is valid and not revoked.
2. **Protect the request:** HTTPS, CSRF defense if using cookies, rate limits, input size caps, and concurrent hashing limits.
3. **Reauthenticate:** verify the current password or an accepted reauthentication mechanism; require MFA/step-up when commensurate with risk.
4. **Validate the new password:** enforce length, weak/breached password policy, confirmation match, and ensure it differs from the current password.
5. **Compute new hash:** dedicated algorithm with a fresh random salt and current cost parameters; store the full hash string.
6. **Conditional update:** replace the password only if the hash/version read during verification is still the current version.
7. **Handle sessions and notify:** invalidate or rotate sessions per policy, send a notice over a verified channel, and display a clear result.

Never send the new password via email/SMS; the notification should only state that credentials changed, when it occurred, and how to report if the account owner did not initiate the action.

## 5. Verifying the current password and reauthentication

The system does not compare the entered password against plaintext in the DB, nor does it "decrypt" the hash. The service fetches the **stored hash** and calls the corresponding library's `verify` function. Example using Python and `argon2-cffi`:

~~~bash
pip install argon2-cffi
~~~

~~~python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Argon2id example: memory_cost is in KiB, corresponding to 64 MiB RAM.
# Production parameters must be benchmarked on real infrastructure.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def is_correct_password(password: str, stored_hash: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def hash_new_password(new_password: str) -> str:
    # The library automatically generates a fresh salt on each call.
    return hasher.hash(new_password)
~~~

`verify` uses the salt and cost parameters encoded inside `stored_hash`; generating a new salt during verification will cause the check to fail. If the system holds legacy bcrypt, scrypt, or PBKDF2 hashes, the verification layer must select the right verifier based on the stored format rather than guessing the algorithm from string length. New passwords should use an algorithm approved by current policy; **Argon2id** fits many new systems due to its memory usage raising offline guessing costs. Watch the **72-byte** input limit in many bcrypt libraries; scrypt and PBKDF2 carry their own cost/compatibility considerations.

### Recent authentication and MFA

A session might have been issued days earlier. Because changing a password is a sensitive operation, the application can require re-entering the password, completing an additional authentication factor, or performing risk-based reauthentication. If a "ticket" grants permission to modify security settings after reauthentication, that ticket must be **short-lived, bound to the account/session and intended purpose**, and protected against replay.

Failed attempts on the current password must be controlled by account and request-source signals; avoid permanent lockouts that allow attackers to cause denial of service. Record failure counts and event types, **never log password values**.

## 6. Accepting the new password properly

Password policy should focus on resistance to guessing rather than forcing hard-to-remember composition rules. Encourage long passwords, passphrases, and password managers; check common or breached passwords using trustworthy sources. Avoid arbitrary periodic rotation.

| Check | Do | Avoid |
| --- | --- | --- |
| Length | Policy minimum, generous upper bound that remains resource-safe. | Silently truncating overly long passwords. |
| Characters | Allow spaces, Unicode, and passphrases when supported by libraries. | Silently trimming, changing case, or normalizing inconsistently. |
| Non-reuse | Reject a new password matching the current password; handle password history if policy requires. | Hashing the new password and comparing strings to the old hash (salts make strings differ). |
| Quality | Reject overly common/breached passwords; explain clearly so users pick another. | Relying solely on uppercase, digit, and special-character rules. |
| Confirmation | Support re-entry and a show/hide password toggle. | Treating client-side validation as sufficient. |
| Transit | HTTPS, request body, minimize logs/telemetry. | Placing passwords in URLs/query strings/analytics. |

### A new salt is mandatory for a new hash

A salt is a random byte string, typically generated automatically by the library and stored inside the hash string alongside the algorithm name and parameters. The salt **does not need to be secret**, but must be unique for every new hash. Hashing the same password twice with different salts produces different hash strings. Never reuse an old salt or use email or username as a static salt.

Salts and work factors serve two separate roles: salts prevent precomputation and cross-record reuse, while CPU/RAM-intensive hashing makes each individual password guess more expensive for attackers. A salt cannot turn a weak password into a strong one.

### Should password history be stored?

If policy prohibits reusing a number of previous passwords, **do not store plaintext** or create a fast hash such as SHA-256 for lookups. You can retain a bounded number of previous password hashes and invoke the appropriate verifier against candidate passwords. This consumes resources and increases the number of sensitive hashes to protect if the DB leaks; clear retention limits, access controls, and record caps are required. Checking whether a new password matches the current password can be done against the current password supplied by the user after successful verification.

## 7. Password updates must prevent overwrites

Suppose two requests concurrently read `password_hash = H0`:

- Request A changes the password from `P0` to `P1`, intending to store `H1 = hash(P1)`.
- Request B logs in with `P0` and upgrades the old hash parameters, intending to write `H0_new = rehash(P0)`.

If A writes `H1` and then B unconditionally writes `H0_new`, **the new password is lost and the old password becomes valid again**. Therefore, both password-change flows and rehash-on-login flows need conditional updates or an equivalent locking/versioning mechanism.

SQL example using a `credential_version` column:

~~~sql
UPDATE users
SET password_hash = :new_argon2id_hash,
    credential_version = credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE id = :authenticated_user_id
  AND credential_version = :version_read_before_verify
  AND password_hash = :hash_read_before_verify;
~~~

Report success only when the updated row count is **1**. If **0**, the data may have been modified by another request; do not overwrite, do not assume success, and prompt for re-verification as appropriate.

**Distinguishing password change from rehash:** if `credential_version` is used to revoke sessions when a password changes, rehashing the **same password** should not automatically invalidate every session. A rehash can update conditionally on the old hash without incrementing the credential-change version, or use separate versions for password changes and technical hash versions.

After changing from `P0` to `P1`, three invariants must hold:

~~~text
verify(P0, H0) == true        # Old password was valid before the change
verify(P1, H1) == true        # New password is valid after the change
verify(P0, H1) == false       # Old password is no longer accepted
~~~

The new hash must use a new salt, policy-compliant algorithm/cost, and be stored only after change authorization has been verified.

## 8. Session handling and notifications after change

Changing a password only alters verification for **subsequent logins**. Existing session cookies or refresh tokens may remain valid unless revoked.

| Policy | Implementation | Trade-offs |
| --- | --- | --- |
| **Revoke all sessions, including current** | Increment credential version, reject sessions/tokens carrying older versions, revoke refresh tokens; require re-login. | Easy to verify, beneficial on suspected compromise; interrupts the current session. |
| **Keep newly reauthenticated session, revoke others** | Refresh/rotate the current session to the new version, revoke all other sessions. | Smoother UX, yet requires tight consistency across DB/session/token stores. |

For systems needing straightforward implementation, **revoking all sessions and requiring re-login** is easy to audit. With self-contained JWTs, merely updating the hash in the DB does not invalidate already-issued tokens. You need backend version/session-status checks, revocation lists, or appropriate short token lifetimes and refresh token designs.

After a successful update:

- Return an accurate status and direct the user to log in with the new password if the session was revoked.
- Send a notice to a **verified** email/channel, describing only the change, timestamp, and how to report unrecognized activity. Never include passwords or hashes.
- Emit audit events such as `password_changed`, `sessions_revoked`, and `reauth_failed` with ID, timestamp, and outcome; omit passwords, tokens, hashes, and recovery codes from logs.
- Dispatch notifications after commit via a queue/outbox if needed. Email delivery failures must never roll the DB back to the old password.

## 9. How password change and password reset differ

| Aspect | Password change | Password reset |
| --- | --- | --- |
| Starting state | Usually already logged in. | May be logged out or have forgotten password. |
| Proof of control | Session + reauthentication, typically via current password and possibly MFA. | Single-use recovery token or securely designed recovery flow. |
| Main risks | Session hijacking, CSRF, guessing current password. | Token leakage/reuse, account enumeration, recovery channel takeover. |
| Creating new password | Hash with new salt, conditional update. | Similar, but only after reset authority is validly verified. |
| After success | Session management and notification. | Invalidate reset token, session management, and notification. |

Reset links require unpredictable random tokens, short lifetimes, single-use semantics, secure storage (such as storing only token hashes on the server), attempt limits, and binding to the right account. Reset request endpoints should return generic responses regardless of whether the email/account exists. Do not let "forgot password" become a shortcut to change passwords without proving account control.

## 10. Outline of a password change API implementation

The following is **pseudocode** for a `POST /account/password` endpoint using session cookies. Function names represent component responsibilities implemented with trustworthy libraries.

~~~text
changePassword(request):
    requireHTTPS(request)
    actor = requireAuthenticatedSession(request)
    checkCsrf(request)
    rateLimitPasswordChange(actor.id, request.riskSignals)
    requireRecentReauthenticationOrStepUp(actor, request)
    validateRequestSize(request)

    oldPassword = request.body.currentPassword
    newPassword = request.body.newPassword
    confirmation = request.body.confirmPassword

    if newPassword != confirmation:
        return error("New passwords do not match")
    if not meetsPasswordPolicy(newPassword):
        return error("New password does not meet requirements")

    record = db.loadCredentials(actor.id)  # hash + version
    if record is None:
        return error("Unable to complete request")

    if not verifyPassword(oldPassword, record.password_hash):
        audit("password_change_failed", actor.id)
        return error("Current password is incorrect")

    if newPassword == oldPassword:
        return error("New password must differ from current password")
    if violatesPasswordHistoryPolicy(actor.id, newPassword):
        return error("Please choose a different password")

    freshHash = hashPassword(newPassword)  # Argon2id, new salt

    updated = db.compareAndSwapCredentials(
        userId=actor.id,
        expectedHash=record.password_hash,
        expectedVersion=record.credential_version,
        newHash=freshHash,
        nextCredentialVersion=record.credential_version + 1
    )

    if not updated:
        return conflict("Credentials changed; please try again")

    revokeAllExistingSessionsAndRefreshTokens(actor.id)
    audit("password_changed", actor.id)
    enqueueVerifiedSecurityNotification(actor.id)
    return success("Password changed; please sign in again")
~~~

In real systems, storing the hash and scheduling session revocation/notifications must guarantee consistency matching the architecture. For instance, storing `credential_version` in the DB and checking the version on **every session use** can invalidate old sessions the moment the password update commits, even if refresh-token cleanup fails. If session revocation relies on a separate session store, implement retries and account-status checks to avoid leaving gaps.

Using reauthentication in place of entering the current password must align with system policy and authentication model. Never waive all authentication proof merely because a session still exists.

## 11. Testing expected and failure behaviors

| Scenario | Expected outcome |
| --- | --- |
| Valid current password, valid new password | Single update succeeds; new password works for login. |
| Incorrect current password | Hash unchanged, failed attempt counts toward limits. |
| New password matches old password | Rejected, hash not updated. |
| New password fails policy | Error returned; input not truncated or silently altered. |
| Two concurrent change requests | At most one request updates successfully against the old version. |
| Rehash on login concurrent with password change | Rehash cannot restore the old password after the change. |
| Expired session or missing reauthentication | Prompt to log in/reauthenticate; DB untouched. |
| Missing CSRF token when using cookies | Request blocked before writing data. |
| Reusing old session/token after change | Rejected per chosen revocation policy. |
| Notification delivery fails after commit | New hash persists; notification can be retried without changing password again. |
| Unicode, spaces, or long string input | Handled consistently per published policy without silently altering secrets. |

An integration test suite should verify **change authorization**, **hash replacement**, **update races**, **session validity**, **rate limiting**, and **absence of secrets in logs**. Evaluate Argon2id/scrypt/bcrypt/PBKDF2 processing times and concurrency caps so the password change endpoint cannot exhaust RAM/CPU.

## 12. Mistakes to avoid

| Mistake | Remediation |
| --- | --- |
| Treating an active session as enough to change password | Perform risk-based reauthentication/step-up and CSRF protection. |
| Storing plaintext, decryptable encryption, or raw SHA-256 | Use dedicated password hashing, per-record salts, and appropriate work factors. |
| Rehashing the old hash to "change" the password | Hash the **new password entered by the user**. |
| Writing to DB without checking version | Use conditional updates and verify affected row count. |
| Changing only `password_hash` and ignoring old sessions/tokens | Enforce a backend session revocation or rotation policy. |
| Forcing scheduled password changes despite no risk | Change on signs of exposure, specific security requirements, or user initiative. |
| Sending the new password in email | Send only an event notice and instructions if unrecognized. |
| Validating only in the UI | Re-enforce all mandatory checks on the server. |

**Completion criteria:** users have a clear way to change passwords; change authorization is re-verified; the new password is hashed with a fresh salt and controlled parameters; data writes prevent races; old sessions are handled; notifications and audits leak no secrets; failure paths preserve the current password.

**References:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Hashing parameters and session policies should be evaluated against your actual deployment environment.
