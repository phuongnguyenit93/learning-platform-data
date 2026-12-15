# Recovery factor: Account recovery factors and how to design them securely

## 1. What is a recovery factor?

A **recovery factor** is an evidence item, channel, or mechanism accepted by a system to **restore account access** when a user can no longer use a normal authentication method. Examples include forgetting a password, losing an MFA code-generating device, misplacing a security key, or losing access to an authenticator app.

A recovery factor can be pre-issued **backup/recovery codes**, **another registered authenticator**, a **verified email/phone channel**, or a controlled **support/identity-proofing workflow**. These options **do not carry the same level of assurance**. Possessing a previously registered email address does not automatically prove someone has sufficient authority to replace all strong authentication factors on an account.

The **"Recovery factor"** lesson belongs to the **Account recovery** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salting, tuning costs, upgrading hashes, and protecting login flows. Account recovery is a critical link: **strong password hashing will not stop an attacker if the recovery channel allows resetting passwords or removing MFA too easily**.

### Learning outcomes

After this lesson, you will be able to:

- Distinguish **recovery factor**, **authentication factor**, **recovery channel**, and **proofing workflow**.
- Evaluate the strengths and weaknesses of backup codes, backup authenticators, email, SMS, and manual support.
- Design the recovery factor lifecycle: enrollment, verification, storage, single-use consumption, revocation, replacement, and auditing.
- Generate high-entropy random recovery codes, store verifiers rather than plaintext, and consume them **atomically** to block replay.
- Design flows for forgotten passwords, lost MFA, and losing all factors without creating a bypass weaker than normal login.
- Combine recovery with Argon2id/scrypt/bcrypt/PBKDF2, rate limiting, security notifications, session management, and incident response.

## 2. Distinguishing authentication factors and recovery factors

Authentication factors are commonly categorized into **something the user knows** (password), **something the user has** (device/security key), and **biometric characteristics** within a suitable authenticator. A recovery factor is something **accepted by the system's recovery policy to restore or replace those authenticators**.

| Term | Meaning | Example |
| --- | --- | --- |
| **Password (memorized secret)** | A secret the user knows for authentication. | A password verified against an Argon2id hash. |
| **Authenticator** | A means of proving control during authentication. | Passkey, FIDO2 key, OTP app. |
| **Recovery factor** | Evidence or means used in a recovery workflow. | Single-use recovery code, registered backup authenticator. |
| **Recovery channel** | A channel for delivering/forwarding recovery requests or evidence. | Email mailbox, SMS, signed-in app. |
| **Identity proofing / manual support** | A workflow evaluating additional proof of ownership/identity when factors are missing. | A support process verifying multiple signals with approval controls. |

A channel like email can support recovery, but it **does not turn into a phishing-resistant authenticator on its own**. Similarly, a "birth city" question looks like information only the account owner knows, yet it is often easy to guess, look up, or leak, and **should not serve as sole evidence for recovering sensitive accounts**.

### Recovery does not necessarily mean password reset

- **Forgot password:** the user still controls one or more other factors; the system lets them set a new password after a valid recovery process.
- **Lost MFA:** the user knows the password but no longer has the MFA device; they need **authenticator recovery/re-enrollment**, not just a password change.
- **Lost both password and MFA:** higher risk; email or public information cannot be treated as equivalent to both lost factors.
- **Lost email access:** email is no longer a useful recovery channel; another pre-established recovery factor or an evaluated process is required.

For high-assurance systems, the recovery process should be treated like a **privileged credential/authentication change**, potentially requiring multiple independent proofs, waiting periods, or manual review.

## 3. Threat model: backdoors via recovery

Suppose an application stores passwords properly using Argon2id, a 16-byte salt, and a benchmarked work factor; the account also requires MFA at every login. If the "Lost MFA" button only asks for the answer to an easily searchable security question, an adversary can bypass MFA **without cracking Argon2id or stealing the authenticator**.

```mermaid
flowchart TD
    A["Account has strong password KDF + MFA"] --> B["Normal login flow"]
    A --> C["Recovery flow"]
    B --> D["Requires valid password and authenticator"]
    C --> E{"Is recovery factor sufficiently trusted?"}
    E -- "No" --> F["Risk: account takeover via bypass"]
    E -- "Yes" --> G["Rate-limit and verify right to replace factor"]
    G --> H["Change password or re-enroll authenticator"]
    H --> I["Session management, notifications, and audit"]
```

### Common attack patterns

| Attack | Target | Scenario |
| --- | --- | --- |
| **Mailbox compromise** | Email reset link/OTP. | Attacker accesses email and requests a service password change. |
| **SIM swap / phone takeover** | SMS OTP or link. | Phone number is ported to an adversary-controlled SIM. |
| **Phishing** | Recovery link, backup code, OTP. | Spoofed website asks for a "recovery code" to hijack the real account. |
| **Helpdesk social engineering** | Manual verification and MFA removal. | Adversary spoofs voice/documents/staff info to persuade support. |
| **Token replay** | Recovery code not invalidated upon use. | A previously leaked code is reused after the owner used it. |
| **Short-code brute force** | Low-entropy recovery codes without rate limits. | Bots try many codes or tokens for the same account. |
| **Account enumeration** | API reveals whether an account exists. | Adversary uses the forgot-password form to build an account list. |
| **Recovery factor swap abuse** | Changing email/phone right before reset. | Attacker uses a stolen session to redirect recovery to a channel they control. |

**Core takeaway:** a weak recovery factor can dictate the **effective security of the entire account**, no matter how strong the password KDF in use may be.

## 4. Recovery factor options and assurance levels

| Option | How it is used | Benefits | Limitations to evaluate |
| --- | --- | --- | --- |
| **Single-use random recovery codes** | User keeps pre-generated codes created during account/MFA setup. | Independent of email/SMS during recovery; proves possession of a secret. | Losing or leaking codes can enable takeover; must have high entropy, single-use, and rate limits. |
| **Registered backup authenticator** | Uses another security key/passkey or authenticator still under control. | Can maintain stronger assurance than simple email fallback. | User must enroll beforehand; backup devices can also be lost or stolen. |
| **Verified email** | Sends a reset link or code to a mailbox bound to the account. | Widely adopted and easy to use for password recovery. | Depends on email security; not automatically sufficient to strip MFA on high-assurance accounts. |
| **SMS / phone number** | Sends a code to a registered number. | Accessible for users lacking other authenticators. | SIM swap, porting, and interception risks; typically lower assurance than phishing-resistant options. |
| **Signed-in app/device** | Requires confirmation on an active trusted device. | Convenient when the user still controls the device. | Login sessions can be stolen; requires reauthentication and strong device binding. |
| **Manual support / proofing** | Multi-step workflow evaluating independent evidence and approvals. | Fallback path when no backup factors remain. | High cost, social engineering risk, and PII exposure; requires strict support privilege limits. |

**There is no universal ranking** for all systems. A passkey synced across multiple devices has different recoverability properties and risks than a standalone hardware key; a well-protected personal email differs from a shared mailbox. Recovery policy must consider the **protected assets, authentication assurance level, user base, and actual channels**.

### Prepare multiple independent recovery paths

While users still hold strong login access, the system should encourage them to:

1. Enroll **more than one authenticator** when technology and policy permit.
2. Generate and store **backup codes** safely, never in email drafts or public documents.
3. Verify and maintain control over verified recovery channels.
4. Know the official support/recovery workflow ahead of time when a device is lost, avoiding unknown links sent by adversaries.

Do not force everyone into having **a single phone number** as the sole restoration point, because losing a SIM can lock them out or incentivize SIM swapping.

## 5. Recovery factor lifecycle

A recovery factor does not simply have an "exists/doesn't exist" status; it has a **lifecycle**:

```mermaid
flowchart LR
    A["Enroll factor"] --> B["Verify control"]
    B --> C["Active factor"]
    C --> D["Use in recovery"]
    D --> E["Single-use consumption / state update"]
    E --> F["Issue new factor or end recovery"]
    C --> G["Revoke / replace"]
    G --> A
```

### Enrollment phase

Users should only add or modify recovery factors after **appropriate authentication**. For sensitive changes (recovery email, phone number, MFA device, backup codes), consider **reauthentication**, MFA/step-up, notifications to the old channel, and risk-controlled delays.

For example, do not let a freshly stolen browser session change the email and **immediately** use that new email to strip all MFA without an independent verification layer.

### Storage phase

- **Recovery codes**: display plaintext **only once at issuance** over a secure session/channel, advising users to store them in a password manager or secure offline location.
- **Email/phone**: store the channel identifier and verification status; never treat "address entered" as "address controlled."
- **Backup authenticators**: store public keys/protocol metadata; never store private keys server-side.
- **Service pepper/secret**: if used to protect recovery code digests, store it **outside** the database holding the code verifiers, with rotation and recovery controls.

### Usage phase

The system checks the code/channel, expiration, permission scope, and **atomically consumes the single-use code**. Once recovery is accepted, permit only the **authorized action**—such as resetting the password or re-enrolling an authenticator—rather than automatically unlocking all account functions.

### Revocation and replacement phase

Recovery codes that are used, reported lost, suspected leaked, or superseded by a new set must be **revoked**. Generating a new set of recovery codes should generally invalidate the old set under an explicit policy with a security notification. For email/phone, changes must verify the new channel and mitigate the risk of a compromised old channel.

## 6. How do recovery codes differ from passwords?

Both are secrets, yet they have crucial differences in entropy and storage:

| Property | Human-chosen password | Random recovery code |
| --- | --- | --- |
| Generation source | Chosen by user or created by password manager. | Server-side **CSPRNG**. |
| Predictability | Can be low; contains common words and personal info. | Designed for high entropy, uniformly random distribution. |
| Purpose | Frequent or per-session authentication. | Infrequent recovery; typically single-use. |
| Verifier storage | Use a **costly password KDF** like Argon2id/scrypt/bcrypt/PBKDF2 with unique salt. | Can use **SHA-256 digest or HMAC** if the code is genuinely random with high entropy; requires replay/rate-limit controls. |
| Verification | Uses stored salt and KDF parameters. | Checks exact verifier, scope, expiration, and atomic consumption. |

For a recovery code generated from **24 random bytes (192 bits)**, brute-force guessing is practically infeasible if the random source is secure, the code is unexposed, and the verifier is implemented properly. Hence **HMAC-SHA256** with a server-side key can be a sound option for this type of code; do not copy that rationale to **human-chosen passwords**. Weak passwords still strictly require a dedicated KDF with a work factor.

Never construct recovery codes from usernames, timestamps, `random.random()`, sequential numbers, or 6-digit codes without strict attempt limits. Short OTPs can exist inside a time- and attempt-bounded protocol, but they are not equivalent substitutes for long-term stored recovery codes.

### Recovery code format

Codes need to be easy to copy while retaining enough entropy. For example:

```text
recovery_code = base64url(CSPRNG(24 bytes))
             = 32-character string, without "=" padding
```

This is an **illustrative pattern**. Base64url is merely **text encoding**; it adds no entropy and is not encryption. Practical secret codes may include a non-secret identifying prefix or grouped characters for readability, provided hyphen/whitespace normalization rules are clearly defined and applied consistently at both issuance and verification.

## 7. Python example: generating and verifying recovery codes

The code below illustrates the **secret-handling core** for a random recovery code set. It uses `secrets` to generate codes and **HMAC-SHA256** to store verifiers. The HMAC key must come from secrets/KMS infrastructure and must not be stored in the recovery codes table.

```python
import base64
import hashlib
import hmac
import re
import secrets

# 24 random bytes -> 32 unpadded Base64url characters.
CODE_RE = re.compile(r"\A[A-Za-z0-9_-]{32}\Z")


def new_recovery_code() -> str:
    return secrets.token_urlsafe(24)


def recovery_code_digest(code: str, secret_key: bytes) -> bytes:
    # Validate format before performing lookup.
    if type(code) is not str or CODE_RE.fullmatch(code) is None:
        raise ValueError("invalid_recovery_code_format")
    if type(secret_key) is not bytes or len(secret_key) < 32:
        raise ValueError("invalid_server_key_configuration")
    return hmac.new(
        secret_key,
        code.encode("ascii"),
        hashlib.sha256,
    ).digest()


def issue_recovery_codes(count: int, secret_key: bytes):
    if type(count) is not int or not 1 <= count <= 10:
        raise ValueError("invalid_code_count")
    # Return plaintext ONLY to display ONCE to an authenticated user.
    # The DB stores digests and metadata, not plaintext codes.
    codes = [new_recovery_code() for _ in range(count)]
    digests = [recovery_code_digest(code, secret_key) for code in codes]
    return codes, digests


def digest_matches(code: str, stored_digest: bytes, secret_key: bytes) -> bool:
    if type(stored_digest) is not bytes or len(stored_digest) != 32:
        return False
    try:
        actual = recovery_code_digest(code, secret_key)
    except ValueError:
        return False
    return hmac.compare_digest(actual, stored_digest)


# Local demo: in production, the key must come from a secret manager,
# remain stable across restarts, and carry a key ID for rotation management.
demo_key = secrets.token_bytes(32)
one_time_plaintexts, record_digests = issue_recovery_codes(2, demo_key)
assert digest_matches(one_time_plaintexts[0], record_digests[0], demo_key)
assert not digest_matches(one_time_plaintexts[1], record_digests[0], demo_key)
```

**Important notes on code scope:**

- This example **lacks a database, TTL, attempt limits, factor scoping, replay protection, or principal authentication**; never use `digest_matches` alone to authorize a reset.
- `demo_key` is valid only for a **single-process illustration**. Generating a new key on every production startup renders old digests **unverifiable**. You need a persistent key managed outside the DB, a key version ID, and a rotation plan.
- Never `print`, log, trace, or send plaintext codes to analytics. When returning codes to the issuance screen, use TLS, an appropriately authenticated session, and controls to prevent caching/retaining secret values.
- `HMAC-SHA256` here is for **high-entropy random codes**, not a replacement for password hashing of user-chosen passwords.
- If a recovery code type previously used a different algorithm, include an explicit format version in the record; never try to verify old records holding another verifier type with the new HMAC.

### Which record should be stored in the database?

An illustrative PostgreSQL schema:

```sql
CREATE TABLE account_recovery_codes (
    code_id        UUID PRIMARY KEY,
    user_id        UUID NOT NULL,
    purpose        TEXT NOT NULL,
    key_id         TEXT NOT NULL,
    code_digest    BYTEA NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at     TIMESTAMPTZ,
    consumed_at    TIMESTAMPTZ,
    revoked_at     TIMESTAMPTZ
);
```

The application must bind the table to accounts, constrain `purpose` values, manage `key_id` via an allowlist, and restrict DB privileges. Depending on backup code type, `expires_at` may be optional, but **codes must be single-use, revocable, and governed by a replacement policy**. Email reset tokens typically have much shorter TTLs than long-lived stored backup codes.

**Never store** plaintext `code` in the table, even if the column is encrypted at rest. On systems with an HMAC key, `code_digest` is the verifier used for lookup and atomic consumption.

## 8. Single-use must be enforced atomically, not just checked with an `if`

A common mistake:

```text
Request A: SELECT is code unused? -> Yes
Request B: SELECT is code unused? -> Yes
Request A: reset MFA
Request B: reset MFA
Request A: UPDATE code to consumed
Request B: UPDATE code to consumed
```

If state is checked first and updated afterward, **the same recovery code can be used twice** under concurrent requests.

An atomic consumption SQL pattern:

```sql
-- Execute inside a transaction after resolving a valid user_id,
-- purpose, and key_id, and after passing rate limits.
BEGIN;

UPDATE account_recovery_codes
SET consumed_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND purpose = :purpose
  AND key_id = :key_id
  AND code_digest = :provided_digest
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
RETURNING code_id;

-- Proceed with the recovery operation inside the same transaction or
-- binding workflow ONLY if exactly one code_id is returned.
-- If 0 rows: ROLLBACK and return a generic error.

-- Example: update factor/credential state per granted authority.
-- Must ensure rollback if a subsequent operation fails.
COMMIT;
```

This is a **logic pattern**, not a complete migration. Proper uniqueness constraints are needed so multiple records cannot share the same digest/purpose/key ID for a user; **at most one row** may be consumed. Tie factor/password updates to code consumption in the same transaction or a durable workflow whose state **cannot be replayed**. If the `UPDATE` succeeds but the recovery action fails and rolls back, the code should not be silently burned; if committed, retries must rely on properly designed state/idempotency rather than reusing the code.

**There is no single-use guarantee** merely because the application calls `DELETE` at some point after allowing a reset. Across multiple instances, the decision point must synchronize through the DB or a state store offering atomic primitives.

### Attempt limits and mismatch behavior

- Rate-limit code attempts by **account, request origin, and risk signals**; do not rely solely on regex validation.
- Never return "code belongs to another account," "code already used," or "account does not exist" to an unauthenticated client.
- Never log user-submitted codes, full digests, bodies, URL queries, or local variables holding tokens.
- If the data store or HMAC key fails, **fail closed** and record an internal infrastructure error; never treat it as a mismatch and fall back to a weaker method.
- After successful code use, consider **invalidating remaining codes and issuing a new set** based on risk policy; never print/send new codes over an insecure channel.

## 9. Designing three common recovery flows

### 9.1. Forgot password while still holding email or a valid recovery factor

```mermaid
flowchart TD
    A["Forgot password request"] --> B["Generic response, do not disclose account"]
    B --> C["Apply rate limit and risk assessment"]
    C --> D["Send random token to verified channel if eligible"]
    D --> E["User submits token"]
    E --> F{"Token valid, right purpose, unused, unexpired?"}
    F -- "No" --> G["Generic rejection and monitoring"]
    F -- "Yes" --> H["Check policy for additional factors"]
    H --> I["Allow choosing new password"]
    I --> J["Hash with Argon2id or current KDF with new salt"]
    J --> K["Consume token and update credential atomically"]
    K --> L["Session management, password change notification"]
```

Notes:

1. **Generic message** on request to avoid account enumeration; cap sends to prevent email/SMS spam.
2. Tokens should be generated via **CSPRNG**, have high entropy, and be **bound to account, purpose, expiration, and single-use state**; send only via verified channels.
3. Never send a **new password** via email. Users enter their new password on an official website/app protected by TLS and anti-phishing policies.
4. The new password must pass policy checks and be hashed with the **current KDF** and a fresh salt; **never reuse the cost/salt of the old hash**.
5. After commit, evaluate revoking sessions/refresh tokens and send notifications to registered channels, considering risk factors.

An email link containing a token in the URL is a **bearer secret**. URL tokens can leak via browser history, referrer, proxy logs, analytics, or third-party scripts. Mitigate with HTTPS, `Referrer-Policy: no-referrer`, zero third-party embeds on the reset page, omitting full URLs from logs, and exchanging the token into a restricted-privilege reset session. Never rely on "hard-to-guess URLs" if tokens are still being logged.

### 9.2. User remembers password but lost MFA device

This is not just `forgot-password`. If a system lets **a simple email link** strip MFA, an attacker who compromises the mailbox can bypass the account's MFA layer.

A sensible flow depending on assurance level:

- Evaluate current password, account state, and risk, keeping in mind that **a correct password does not itself replace lost MFA**.
- Prefer a pre-registered **backup authenticator** or **recovery code**.
- Enforce single-use recovery codes, attempt limits, and scope checks for **re-enrolling a factor**; require additional verification steps if risk is elevated.
- When adding a new authenticator, verify that the user **genuinely controls** the new authenticator before binding it.
- Notify existing channels of the factor change, and consider a short lock/waiting period or review workflow on special accounts.

Never treat a recovery code as **unlimited authority** to change email, change password, disable all MFA, and export sensitive data. A code's permissions must be strictly bounded by `purpose` and risk-based policy.

### 9.3. Losing password, email, MFA, and backup codes

When no independent proof remains, a system cannot "recover with absolute security" based solely on what the user verbally claims. A process is needed that can:

- Require additional independent evidence, controlled waiting periods, and notification channels.
- Verify via an identity-proofing process suited to the account's sensitivity, avoiding unnecessary document collection.
- Restrict support staff authorized to reset authenticators; consider **dual approval**, auditing, and risk limits.
- Provide an official refusal and support path when evidence is insufficient. **The possibility of being unable to recover** in some scenarios is a trade-off that must be stated honestly.

Security questions built from public data (pet's name, birth date, school) are not strong enough to replace all authenticators. Such details can often be harvested from social media, data breaches, or social engineering.

## 10. Binding, replacing, and revoking recovery factors

### When adding a new factor

A step to add a new email, phone number, passkey, or backup codes must check:

1. Is the current session fresh enough and at a sufficient assurance level?
2. Is **reauthentication** or another authenticator required to confirm authorization for the change?
3. Has control of the new channel been **verified**?
4. Should notifications go to the **old channel** with a waiting period/lock on sensitive operations?
5. Can suspicious changes be reverted or reported via an official channel without opening a new attack vector?

### After a successful password or MFA replacement

- Create a **new password hash record** using Argon2id (or approved KDF) with a random salt; store no plaintext.
- Per policy, revoke other sessions, refresh tokens, risky sessions, or old device sign-in capabilities.
- Invalidate used/pending reset tokens; handle old backup codes if factors were replaced.
- Send security notifications via verified channels, **never including passwords or recovery codes** in confirmation emails.
- Record audit **event codes and required metadata**, never logging secrets, tokens, full hashes, or document images.

Never automatically **open a full login session** merely because a user clicked a password reset link: successfully changing a password and completing authentication to issue a session are two separate decisions. If continuing to a login flow, enforce MFA/risk policies consistently.

## 11. Recovery factors and password hash protection

A system manages **two distinct types of verifiers**:

| Data | How it is created/stored | How it is verified |
| --- | --- | --- |
| Regular password | `Argon2id(password, salt, m,t,p)` or bcrypt/scrypt/PBKDF2 per policy; store full metadata. | Verifier reads stored salt/cost; never generates a new salt during verification. |
| Long random recovery code | Generated via CSPRNG; store SHA-256/HMAC digest with scope, version, key ID, single-use state. | Safely compare verifiers and **consume atomically** alongside the permitted change. |
| Random email reset token | CSPRNG, server-side verifier, bound to account/purpose/TTL, usage state. | Check token/expiration/scope, rate limits, and transaction. |
| Passkey/FIDO2 authenticator | Store public key and metadata per standard. | Verify cryptographic proof per protocol, not password hash comparison. |
| Short OTP code | Per TOTP/HOTP protocol or designed mechanism. | Limit attempts and prevent replay per protocol; never treat short OTPs as long backup codes. |

Having a **public salt** in a password hash record does not mean the secret of a reset token or recovery code should be public. The difference lies in **entropy and purpose**: passwords are typically human-chosen and guessable, thus needing a resource-intensive password KDF. High-entropy random tokens need protection against direct exposure, scope binding, and reuse.

**Never hash an issued reset token and call it an upgraded password hash**, and never use a recovery code in place of a salt. Each secret category has its own creation, storage, verification, and revocation rules.

## 12. Attempt limits, anti-abuse, and anti-enumeration

Recovery endpoints are attractive targets because they can lead to password changes or MFA removal. Commonly required controls:

- **Multi-signal rate limiting:** by account (once resolved), network source, device, recovery code/flow, and behavior; avoid allocating unbounded state for nonexistent account names.
- **Limit concurrent jobs** and body/token string sizes before performing lookups, digest comparisons, or KDF calls.
- **Generic public responses:** for "send recovery link" requests, never disclose whether the email/account exists.
- **Do not confirm specific token states:** avoid distinguishing a valid code for another account, a used code, or a code for an existing account.
- **Cap notification sends:** prevent email/SMS flooding and do not expose full emails/phone numbers in responses.
- **Defend against CSRF and session fixation** on cookie-backed recovery pages; never use GET requests carrying tokens to auto-execute dangerous state changes.
- **Monitor anomalies:** multiple reset requests, recovery factor swaps, repeated wrong OTPs, logins from new devices, or unusual post-recovery activity.
- **Restrict token privileges:** a token for changing a password must not allow changing email, removing MFA, or reading account data unless policy explicitly grants that scope.

### Preventing user sabotage via recovery

If an outsider can merely enter a victim's email and trigger an **account lock**, **MFA cancellation**, or **forced logout of all sessions**, the recovery feature becomes a denial-of-service tool. Unverified recovery requests should not immediately apply sensitive state changes; distinguish "requesting a code" from "proving ownership and completing a change."

## 13. Secure logging and observability

Log **events and outcomes**, never secrets:

| Event | Observable data | Avoid storing |
| --- | --- | --- |
| `recovery_requested` | Request ID, timestamp, flow type, result category. | Unnecessary raw email, reset token, request body. |
| `recovery_code_attempt` | Aggregate result, rate-limit bucket, internal error code. | Plaintext recovery code or full digest. |
| `recovery_factor_changed` | Protected account ID, factor type, timestamp, policy version. | Private keys, OTP codes, tokens, unnecessary document data. |
| `password_reset_completed` | Timestamp, event code, type of revoked sessions. | New password, full Argon2id PHC string, pepper. |
| `recovery_abuse_detected` | Source/volume group metrics, approved safe signals. | Full URL containing token, cookies, bodies, or secrets. |

Audit **gateways/WAFs, middleware, framework validation, APMs, error trackers, ORMs, and analytics**. Even if the application does not log recovery codes, an access log capturing full reset URLs can expose bearer tokens.

If tokens, recovery codes, or plaintext passwords are discovered in logs, **stop further leakage, assess propagation, and revoke/reset affected secrets** per incident response procedures. Deleting a current log line does not guarantee copies in centralized collectors are gone.

## 14. Common mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Treating knowledge of account email as enough to strip MFA. | Anyone compromising the mailbox can bypass all MFA. | Choose recovery proof matching assurance level; prefer backup factors/backup codes. |
| Using security questions with public answers as sole factor. | Easy to look up, guess, or social-engineer. | Avoid knowledge-based questions as sole path; use proper proofing workflows. |
| Generating backup codes from timestamps or sequence numbers. | Codes are predictable; brute force is trivial. | Generate codes using CSPRNG with high entropy. |
| Storing backup codes in plaintext. | DB leak enables immediate account takeover. | Store appropriate verifiers/digests, never plaintext. |
| Using fast SHA-256 for **user passwords** because recovery codes use SHA-256. | Weak passwords can be guessed very quickly offline. | Passwords strictly require a dedicated KDF with salt and cost; high-entropy tokens are a different case. |
| Checking `used=false` first and updating after reset. | Two concurrent requests reuse the same code. | **Atomically** consume once inside a controlled transaction/workflow. |
| Recovery tokens not bound to purpose or user. | Tokens can be misused for another action/account. | Bind account, action, TTL, and version; enforce server-side. |
| Sending tokens in URLs and logging full query strings. | Tokens leak via referrer, proxies, APM, history. | Minimize URL exposure, never log tokens, set strict referrer policies. |
| Allowing email change and immediate password reset via that new email. | Hijacked session can take over the account through the new channel. | Reauthentication/step-up, verify new channel, and apply risk-based steps. |
| Sending new passwords via email after reset. | Creates plaintext password copies in mailboxes and logs. | User sets password directly over TLS; notify only of the outcome. |
| Collapsing all errors into `invalid code` in internal logs. | Masks lost keys, DB outages, or corrupted records. | Classify failures internally while keeping responses non-sensitive. |
| Failing to revoke sessions/tokens after takeover. | Attacker continues access using old sessions. | Assess and execute session revocation according to risk level. |
| Basing recovery solely on one support agent's judgment. | Vulnerable to social engineering/insider abuse. | Restrict permissions, audit, require independent proof and dual approval when needed. |

## 15. Practical scenarios

**Scenario A — Lost phone but still remembers password.** Account requires TOTP; user has recovery codes saved in a password manager.

*Analysis:* The proper flow verifies the recovery factor belongs to the account/purpose and is unused, rate-limits attempts, **consumes it atomically**, and permits re-enrolling an authenticator per policy. No need to permanently disable MFA or send old codes to email.

**Scenario B — Adversary compromises the email mailbox.** They use "Forgot password" and then "Lost MFA" to try replacing all authentication factors.

*Analysis:* Email may suffice for some password reset flows per policy, but it is **not inherently sufficient** to strip MFA on higher-assurance accounts. Require recovery codes, backup factors, or additional proofing, and send security notifications to independent channels.

**Scenario C — Two requests submit the same recovery code.** The API runs `SELECT consumed_at IS NULL` before resetting; both requests read the code as unused.

*Analysis:* Use `UPDATE ... WHERE consumed_at IS NULL ... RETURNING` inside a transaction; only the request that successfully consumes the row may proceed. For credential changes, a transaction or durable workflow is needed to keep code consumption and factor updates consistent.

**Scenario D — 6-digit reset code with no attempt limits.** The token has one million possibilities; bots send tens of thousands of requests across many IPs.

*Analysis:* Short codes cannot be treated like 192-bit recovery codes. Use high-entropy tokens with TTL/scope/single-use—or if short OTPs are permitted by protocol, enforce very tight attempt caps and distributed controls.

**Scenario E — Application logs full reset URLs.** Users click links with tokens in the query string; access logs, analytics, and referrers loading third-party scripts can all see the token.

*Analysis:* Reset tokens are bearer secrets. Never log full URLs, remove third-party content from reset pages, apply `Referrer-Policy: no-referrer`, shorten token lifetimes, and exchange into a restricted reset session where appropriate.

**Scenario F — User loses all factors and requests support unlock.** Support agent plans to ask only for date of birth and billing info.

*Analysis:* This data may be leaked or sourced elsewhere and should not be considered sufficient proof to replace all authenticators. Use an evaluated proofing workflow suited to the account type, limit support permissions, audit, and require approvals where needed.

**Scenario G — Recovery codes are regenerated, but the HMAC key disappears after deploy.** The application generates a new random key on every startup.

*Analysis:* Old digests can no longer be verified even though users hold valid codes. Service keys must be managed persistently via secret manager/KMS with versioned `key_id`, a rotation plan, and recoverability. Never hard-code keys in repositories or store them alongside the database.

### Required test matrix

| Test case | Expected outcome |
| --- | --- |
| Valid unused recovery code, right account/purpose | Consumed exactly once and grants only designated recovery scope. |
| Reusing an already consumed recovery code | Rejected, no credential changes. |
| Two concurrent requests with the same code | At most one request successfully consumes the code. |
| Malformed, oversized, or wrong code value | Safely rejected, code not logged, rate limit takes effect. |
| Valid code belonging to a different account | Cannot be used and does not disclose owner. |
| Expired, revoked, or wrong-purpose email token | Reset not permitted. |
| DB failure or missing HMAC key | Fail closed; classified as internal infrastructure incident. |
| Successful password reset | New password hashed with current salt/cost; token no longer usable. |
| Successful MFA reset | New authenticator genuinely verified; old factor handled per policy. |
| Changing recovery email from a risky session | Requires reauthentication/step-up; does not immediately bypass MFA. |
| Sending reset for nonexistent account | Does not disclose account existence or allocate unbounded state. |
| Testing canary token in test environment | Never appears in logs, traces, APM, analytics, referrers, or monitoring systems. |
| Unverified recovery request | Never locks the victim's account, removes MFA, or revokes all victim sessions. |

## 16. Recovery factor design checklist

- [ ] Distinguish forgotten password, lost MFA, and losing all factors; **do not use the same weak fallback for every situation**.
- [ ] Select recovery options matching the account's assurance level, prioritizing pre-enrolled backup factors or recovery codes when appropriate.
- [ ] Verify control over recovery channels at enrollment rather than merely storing user-entered emails/phone numbers.
- [ ] Protect factor replacement steps with reauthentication/step-up and notifications to existing channels per risk.
- [ ] Generate recovery codes and reset tokens via CSPRNG with high entropy; never use predictable values.
- [ ] Never store plaintext recovery codes, reset tokens, or peppers in the authentication database or logs.
- [ ] Use appropriate verifiers for high-entropy random tokens, and manage keys/`key_id` if using HMAC.
- [ ] Bind tokens to account, purpose, lifetime (where applicable), single-use state, and narrow permissions.
- [ ] Consume codes **atomically**, defending against replay, concurrent requests, and mid-flight DB failures.
- [ ] Apply multi-signal rate limiting to reset requests, code submissions, and recovery factor changes.
- [ ] Prevent account enumeration and token leakage in URLs, query/access logs, referrers, analytics, and error trackers.
- [ ] On password reset, compute a new password hash using Argon2id/scrypt/bcrypt/PBKDF2 per policy with a fresh salt; never email plaintext passwords.
- [ ] On MFA reset, verify the new authenticator and apply old-factor revocation policies; never permanently disable MFA automatically.
- [ ] Manage sessions/refresh tokens, security notifications, and audit metadata after successful recovery.
- [ ] Plan for key rotation, lost recovery factors, leaked codes, and helpdesk incidents.
- [ ] Test replay, concurrency races, account enumeration, SIM swap/social engineering, and insufficient-evidence states.

## 17. Key takeaways

**A recovery factor is a path to restoring access**, not just a "Forgot password" button. It may be single-use random recovery codes, a backup authenticator, a verified communication channel, or a controlled support process. The trustworthiness of recovery factors determines whether an attacker can **bypass strong passwords and MFA**.

A solid design requires **secure factor enrollment, sufficiently strong evidence, attempt limits, purpose binding, atomic consumption, change notifications, appropriate session revocation, and zero secret logging**. Password KDFs with salts and work factors protect stored passwords; random recovery codes/tokens require dedicated verifiers and replay management. Only by combining both properly can you protect the account lifecycle when users lose access.

### References

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — authenticators, recovery codes, account recovery, and requirements for protecting authentication secrets.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — tokens, TTL, single-use, generic responses, and reset flow protection.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — recovery codes, MFA recovery options, and handling factor changes.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — anti-enumeration, rate limiting, reauthentication, and sessions.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password KDFs Argon2id, bcrypt, scrypt, PBKDF2, salts, and work factors.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — avoiding secret logging and managing audit logs.
