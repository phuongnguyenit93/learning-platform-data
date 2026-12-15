# Account recovery: Securely recovering an account when access is lost

## 1. What is account recovery and why is it part of password security?

In the **Account recovery** chapter, the **"Account recovery"** lesson focuses on situations where a legitimate user **can no longer use their normal authentication methods**: forgetting their password, losing a device storing a passkey or MFA app, losing access to their registered email, having their account taken over, or finding all backup methods unavailable.

**Account recovery** is the set of procedures that allows a person to **prove sufficient control over an account** to restore access **without turning the support mechanism into a backdoor for attackers**.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to store and verify passwords securely against offline guessing; distinguish password hashing from general encryption; compare **Argon2id, bcrypt, scrypt, and PBKDF2**; use salts, tune computational cost, upgrade hashes, and protect login flows. Recovery adds a crucial piece: **an account with a very strong password hash can still be compromised through a weak password reset flow**.

One fundamental truth: **you cannot "read back" the original password from a properly generated password hash**. When a user forgets their password, the service must help them **set a new password** after they have proved access rights; never email the old password, never decrypt a password, and never store a plaintext copy "in case they forget."

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **password change**, **password reset**, **MFA recovery**, and **full account recovery**.
2. Build a threat model for recovery, including mailbox compromise, SIM swap, social engineering, and support abuse.
3. Choose recovery methods based on **the assurance level of the evidence**, not merely convenience.
4. Design reset tokens that are **cryptographically strong, short-lived, single-use**, stored as hashes, and consumed atomically.
5. Defend against **user enumeration, email bombing, token leakage, CSRF, race conditions**, and DoS.
6. Generate a new password hash using an appropriate KDF and a **new salt**, and revoke old sessions/refresh tokens.
7. Design handling when both the password and the second factor are lost, or when no valid recovery method remains.
8. Build auditing, notifications, testing, and secure support procedures without exposing credentials.

## 2. Distinguishing recovery scenarios

| Process | What does the user currently have? | Primary evidence and action |
|---|---|---|
| **Password change** | A valid login session, usually still knows the current password | Reauthentication/step-up; verify old password, then hash the new password |
| **Password reset** | Does not remember or cannot enter the current password | Prove ownership via a registered recovery channel, then set a new password |
| **MFA recovery** | May know the password but lost the authenticator/passkey/security key | Use a backup factor or commensurate assurance procedure; update MFA enrollment |
| **Full account recovery** | Lost multiple or all registered factors | Evaluate stronger evidence, apply delays/additional checks, or deny if evidence is insufficient |
| **Account takeover handling** | Signs that someone else controls the account, email, or session | Block unauthorized access, restore identity, fix recovery methods, revoke sessions/grants |
| **Locked account restoration** | May know credentials but fails a policy check | Check status and root cause; do not turn recovery into a way to bypass access blocks |

Do not use a single "forgot password" endpoint to solve everything. Resetting a password via email **does not necessarily recover MFA**; conversely, possessing an MFA recovery code **does not implicitly grant permission to disable the password** unless policy explicitly allows it.

### 2.1. Recovery must not be an excessively weaker path

A system that requires a passkey or strong MFA during login, yet allows anyone who knows a **date of birth and security questions** to reset all factors, has its vulnerability right in recovery.

The design principle is that **the assurance level of the recovery process must be commensurate with the value of the account and the risk of the permitted action**. When evidence is insufficient, the system should require additional verification steps, restrict actions, or deny automated recovery rather than guessing that the requester is the account owner.

For privileged accounts or sensitive data, multiple independent pieces of evidence, organizational approval workflows, waiting periods, and notifications to still-secure existing channels may be required.

## 3. Threat model in account recovery

Recovery is an attractive attack target because it is designed to **replace credentials that the user can no longer use**.

```mermaid
flowchart TD
    A["Attacker wants to take over an account"]
    B["Knows victim's email/username"]
    C["Submits recovery request"]
    D{"What evidence is accepted?"}
    E["Compromised mailbox or leaked link"]
    F["SIM swap / recycled phone number"]
    G["Helpdesk social engineering"]
    H["Stolen recovery code"]
    I["Sets new password/MFA"]
    J["Hijacks session and data"]
    A --> B --> C --> D
    D --> E --> I
    D --> F --> I
    D --> G --> I
    D --> H --> I
    I --> J
```

### 3.1. Adversary capabilities to consider

- **Knowing the identifier:** email/username may be public information. Never treat knowing an identifier as sufficient proof of identity.
- **Controlling the email:** can read reset links or delete alert emails.
- **Controlling the phone number:** SIM swap, number porting, recycled numbers, or shared devices can make SMS unreliable as proof.
- **Possessing a session or device:** a hijacked session may request changing the recovery email or generating new recovery codes.
- **Attacking the helpdesk:** using personal information scraped from social media to persuade staff to bypass policy.
- **Token brute-forcing and flooding:** sending many reset requests, probing account existence, guessing short codes, or causing email bombing.
- **Website exploitation:** stealing tokens via logs, referer, analytics, open redirects, XSS, or third-party scripts.
- **Concurrency attacks:** two requests using the same reset token, or changing email/password while recovery is in progress.

### 3.2. Security invariants

A sound design should guarantee:

1. **No valid evidence → credentials cannot be changed.**
2. A reset token or recovery code that has been successfully used **cannot be reused**.
3. A token bound to **one account, one purpose, within one time window** must not be used to perform anything else.
4. There is no way to reverse a password hash back into the original password.
5. A successful password change must generate a **new hash and new salt**, storing no plaintext.
6. After recovery per policy, old **sessions/refresh tokens are no longer accepted**.
7. Only one request may consume a given single-use proof; competing requests must not overwrite each other.
8. DB errors, email failures, or insufficient recovery verification **must never result in granting access**.
9. Critical states and events are minimally audited without logging secrets.
10. The user is notified through an appropriate channel, though notification **does not itself re-grant access**.

## 4. Recovery methods and assurance limits

| Method | Strengths | Risks or conditions |
|---|---|---|
| **Pre-issued, securely stored recovery codes** | Enables recovery when MFA device is lost; each code is single-use | Codes can be copied; requires sufficient entropy, rate limits, and revocation |
| **Backup passkey/security key** | Can maintain high assurance, especially with phishing-resistant credentials | User must register in advance; requires rules to revoke lost devices |
| **Email reset link to a verified channel** | Easy to implement for traditional password accounts | Security depends on mailbox control; does not inherently prove MFA possession |
| **Backup authenticator app** | User has an additional registered factor | Backup device must be protected; do not use OTP codes like long-term passwords |
| **SMS/phone call** | Widely available and convenient in some contexts | SIM swap, porting, message interception/reading; unsuitable as sole strong proof for high-risk accounts |
| **Controlled support workflow** | Handles rare cases where the user loses all methods | Highly susceptible to social engineering; needs assurance workflow, auditing, and staff permission limits |
| **Identity documents or proofing workflow** | Can be an option for services requiring real identity | Costly/privacy-sensitive; documents or photos can be forged and do not inherently prove account ownership |
| **Security questions, biographical info** | Seems easy to remember | Information can be public/guessed; should not be used as an independent proof factor |

**Do not assume email and SMS are always two independent pieces of evidence.** An email account itself can often be recovered via phone number; an attacker who performs a SIM swap may simultaneously compromise both the mailbox and the recovery flow.

Choices must be based on the threat model, how users enroll factors, identity sources, and assurance levels—not merely the number of UI steps.

### 4.1. Encouraging preparation before an incident occurs

Prevention is better than a weak recovery flow:

- Allow enrolling **multiple passkeys or security keys** on separate devices.
- Issue single-use **recovery codes** with sufficient entropy and instructions for safe offline storage.
- Maintain independent notification methods and verify ownership when changing email/phone.
- Display the list of devices, sessions, and MFA methods with verified revocation actions.
- Notify promptly when factors are added/removed, recovery channels change, or MFA is disabled.

Never leave users with only a single factor and then ask them for a server-stored plaintext "backup password" when they lose it.

## 5. Email password reset flow: standard conceptual design

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web/App
    participant A as Recovery service
    participant DB as Credential DB
    participant M as Email service
    U->>W: Request reset with identifier
    W->>A: POST /recovery/start
    A->>A: Rate limit, generic response policy
    A->>DB: Look up account and verified channel
    opt Account eligible and not rate-limited
        A->>A: Generate CSPRNG reset token
        A->>DB: Store token hash, TTL, scope, state
        A->>M: Send link to registered email
        M-->>U: Reset email
    end
    A-->>W: Generic message, do not reveal account existence
    U->>W: Open link and enter new password
    W->>A: POST token + new password
    A->>DB: Verify token scope/TTL/single-use
    A->>A: Check password policy, compute new KDF hash + salt
    A->>DB: Transaction: consume token + update hash + increment auth epoch
    DB-->>A: Commit/Conflict
    A->>A: Revoke sessions/grants and log audit
    A-->>W: Appropriate result, do not issue out-of-policy session
```

### 5.1. Request initiation step

The client sends only the identifier over HTTPS. The server:

1. Limits request size, normalizes/validates the identifier per policy, and applies anti-spam controls.
2. Looks up an account with a **previously verified** recovery channel.
3. Generates a sufficiently strong random token if the request is eligible.
4. Persists a token record with expiration timestamp, unused status, account ID, and purpose `password_reset`.
5. Sends the link via a trusted email service; **never returns the token in the HTTP response** to the requester.
6. Returns a generic message so account existence is not disclosed.

Email delivery latency varies, and mail can be delayed or fail. Never treat "HTTP returned 200" as proof that the message definitely reached the recipient.

### 5.2. Link opening step

The browser can render a form to choose a new password, but **opening the link via GET should not itself consume the token or change the password**. Email clients and security tools often scan/pre-fetch URLs before the user opens them.

The token can be validated against policy when preparing the form; token consumption and credential update must happen only when **the user actively submits a POST** with the new password, accompanied by appropriate CSRF/Origin protections.

### 5.3. Completion step

The recovery service must:

- Verify the token is valid, unused, unexpired, and matches the exact purpose/account.
- Enforce new password policy, including length, checking common/breached passwords as supported by the system, and passphrase usability.
- Compute the password hash using an approved library, with a **new salt** and current parameters.
- Within a single transaction boundary, **consume the token once**, update the hash, and increment the auth epoch.
- Invalidate other old reset tokens per policy; revoke sessions/refresh grants that must be revoked.
- Log a secure audit event and send a change notification via appropriate channels.
- Direct the user back to login/step-up or a protected new session workflow; **do not automatically grant a full-privilege session merely for possessing a reset link**.

## 6. Reset tokens: entropy, scope, lifetime, and storage

### 6.1. Tokens must be unpredictable

Use a cryptographic pseudorandom number generator (**CSPRNG**), for example:

```python
import secrets

token = secrets.token_urlsafe(32)
# 32 random bytes provide 256 bits of entropy before encoding.
# The token is sent only via a verified channel, never logged or returned in an API response.
```

**Do not use** current time, user ID, email, auto-incrementing counters, `Math.random()`, or predictable UUIDs as reset tokens. A token does not need to be memorable: it is a **bearer secret** generated for single use.

For short codes that users must type manually (OTP), entropy is much lower and therefore requires **strict attempt limits, tight TTLs, and risk controls**. Never reuse the policy of a high-entropy reset link for a six-digit code.

### 6.2. Store the hash of the token, not the raw token

Because random tokens have high entropy, you can store the **SHA-256 digest of the token** as the lookup key instead of storing the raw token:

```python
import hashlib

def reset_token_digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()
```

This **does not mean plain SHA-256 is suitable for storing user passwords**. User-chosen passwords typically have low entropy and require a slow password KDF like Argon2id/scrypt/bcrypt/PBKDF2. A 256-bit CSPRNG-generated reset token has a completely different guessing model.

HMAC with a server-side key can be used for token fingerprinting if the design requires it, provided key management/versioning is handled properly; TTL, single-use, purpose binding, and DB access controls are still required.

### 6.3. Required fields to store

```text
recovery_requests (
    id,
    user_id,
    purpose,                 # password_reset / mfa_recovery / ...
    token_digest,            # DO NOT store raw token
    issued_at,
    expires_at,
    consumed_at,
    auth_epoch_at_issue,
    delivery_channel_id,
    attempt_count,
    ...
)
```

Conceptual **validity condition**:

```text
valid =
    token_digest_matches
    AND purpose == "password_reset"
    AND consumed_at IS NULL
    AND now < expires_at
    AND account_is_eligible
    AND issued_epoch == current_account_epoch
    AND other_policy_checks_pass
```

These fields must be checked inside an **appropriate transaction** upon consumption; doing `SELECT` first and an unconditional `UPDATE` later is vulnerable to race conditions.

### 6.4. TTL and lifecycle

Tokens need a short lifetime suited to email delivery latency and UX. For instance, **15–30 minutes** can be used to illustrate a policy, though it is **not a fixed threshold for every service**. Exact TTL depends on risk, delivery channel, operation type, and organizational requirements.

When a new request arrives, decide whether to invalidate previous tokens. Invalidating every token whenever someone enters an email can turn the reset request feature into a **DoS vector against legitimate users**. One approach is to rate-limit requests and allow a bounded number of unexpired tokens, but upon **one successful reset**, invalidate all old tokens and increment the epoch.

## 7. Preventing token leakage via URL, email, and browser

A reset link containing a token is a **credential-bearing URL**, so everything that touches the URL can become a secret-exposure surface.

### 7.1. Commonly overlooked leak vectors

- Reverse proxy or web server access logs recording the full query string.
- Analytics tools, tag managers, session replay, or error reporting sending URLs to third parties.
- HTTP `Referer` when the reset page loads external images/scripts/links.
- Browser history, clipboard, screenshots, or browser sync software.
- Link previews, mail gateways/security scanners, and anti-phishing systems.
- Open redirects allowing the token or path to be forwarded to an attacker-controlled domain.
- XSS extracting the token from the DOM/URL or from a form.
- Email forwarding to a mailbox no longer controlled by the account owner.

### 7.2. Controls on the reset page

- Use HTTPS only and a fixed, controlled recovery domain.
- Configure `Referrer-Policy: no-referrer` for pages carrying tokens.
- Avoid third-party scripts, analytics, and external resources on screens containing tokens.
- Do not let the client arbitrarily specify `returnUrl`/redirect targets or the reset domain.
- Never construct URLs from an unverified HTTP `Host` header; use a **trusted configured base URL**.
- Scrub logs/proxies/APMs so tokens are never stored in URLs or bodies.
- An intermediate page can securely move the token from the URL into a **single-use POST** and clean the address bar, though XSS/cookie/CSRF risks must still be analyzed; do not treat this as "the token can never leak."

**GET must never change the password.** If a link scanner automatically visits the URL, merely opening the link must not corrupt account state or consume the reset right. The confirmation POST is the credential-change boundary.

### 7.3. Recovery emails

The email should instruct the user:

- Act only if they themselves requested it.
- Never share the link/token with anyone, including someone claiming to be support staff.
- Verify the official domain and avoid suspicious links.
- If they did not request a reset, they can ignore the email, though upon seeing unusual activity they should check account security through official channels.

Never send a **new password in email**, never put a password in a URL, and never include the raw reset token in a post-reset audit notification email.

## 8. Preventing user enumeration and recovery request abuse

### 8.1. Do not let strangers probe whether an email is registered

The reset request endpoint should return the same public message, for example:

> "If the information matches an eligible account, we will send recovery instructions."

An identical message alone is not enough: differences in HTTP status, body length, redirects, response timing, rate-limit behavior, or clues from "resend" can also leak account status.

However, **there is no guarantee every response takes the exact same number of milliseconds**. Evaluate user enumeration against your threat model and measurements, eliminating easily avoided differences without turning the server into a self-inflicted DoS.

### 8.2. Rate limiting beyond IP alone

Multiple coordinated limits are needed:

| Control | Purpose | Trade-off to balance |
|---|---|---|
| Per IP/source | Reduce basic spam and bots | NAT users may share IPs; bots distribute across many IPs |
| Per target identifier | Curb email flooding to one account | Must not allow an adversary to lock a victim's recovery channel indefinitely |
| Per internally resolved account | Throttle token issuance rate | Must not leak target information to the sender |
| Global throughput | Protect mail queue/DB/KDF | Apply backpressure and cost limits |
| Per device/event risk | Increase verification steps in suspicious situations | Do not turn CAPTCHA into proof of identity |
| Per short-token attempts | Prevent code guessing when entropy is low | Requires TTL, attempt caps, and careful lockout |

**Do not let an unauthenticated actor force an account lockout simply by sending too many reset requests.** Under overload, throttle and shed load per policy, preserve valid recovery paths, and monitor anomalies.

### 8.3. Do not run expensive KDFs merely for a reset request

A **send-link** request generally does not need to run Argon2id/scrypt to verify a password. Expensive KDF steps should occur when hashing a new password or when verifying an existing password. Apply admission control and concurrency limits so bots cannot exhaust RAM/CPU via recovery requests.

## 9. MFA recovery and recovery codes

### 9.1. Losing a second factor is not "forgot password"

If a user remembers their password but lost the phone holding their TOTP app, resetting the password **does not solve the right problem** if the account still enforces MFA. The recovery flow must manage **MFA enrollment/keys**, not just the `password_hash` column.

The preferred path is using another validly registered backup factor, such as a second passkey/security key or a valid recovery code. After proving sufficient authority, the user re-enrolls MFA and receives a security alert.

### 9.2. Single-use recovery codes

A set of recovery codes should:

- Be generated by a CSPRNG with sufficient entropy per design.
- Be displayed in plaintext to the user only once at issuance, with safe storage guidance.
- Be stored on the server as a **hash/representation that does not expose the raw code**; the protection method depends on the code's entropy.
- Track **unused/consumed** state and be consumed atomically.
- Be invalidated or reissued after a significant recovery event per policy.
- Have rate limiting, auditing, and notification upon use.

If codes are short for manual entry, pay special attention to attempt limits because you cannot assume entropy equivalent to a 256-bit URL token. Never let support staff read raw recovery codes or send codes by email without a sufficiently trusted procedure.

### 9.3. Enrolling a new factor

After successful recovery, when adding a new authenticator/passkey:

1. Verify the enrollment operation belongs to the exact recovery session and purpose.
2. Bind challenge/origin/RP according to the respective protocol rather than merely saving a client-asserted value.
3. Revoke lost or suspected compromised credentials per policy.
4. Notify via still-secure existing channels (if any), log audits, and evaluate existing sessions.
5. For privileged accounts, require additional verification steps or a waiting period before allowing sensitive actions.

**Never disable MFA indefinitely** just because a user called the helpdesk. Any exception state must have an expiration, scoped permissions, and monitoring mechanisms.

## 10. Losing both email and MFA device

This is usually the highest-risk scenario. A requester may supply a great deal of information about the account, yet **knowing information does not prove control**.

### 10.1. Lack of adequate evidence may mean self-recovery is impossible

A system is not obligated to allow automated account recovery in every case. If all registered methods are lost and no commensurate verification path exists, letting support reset access based solely on verbal claims or public documents **can be more dangerous than not recovering immediately**.

Product-dependent options:

- Using an offline-stored recovery code.
- Using a registered backup passkey/hardware key.
- Restoring access through the owning IdP/organization using an audited procedure.
- Multi-step review workflow with specialized staff, separating the verifier from the approver.
- Waiting periods and notifications to old channels so the owner can contest suspicious requests.
- Temporary privilege restrictions when identity is not yet strongly established.

Do not treat **uploading an ID photo + selfie** as always sufficiently secure evidence. Those methods carry forgery, privacy, biometric storage, and legal risks, and should only be used when the service genuinely requires them with appropriate design and compliance.

### 10.2. The helpdesk is part of the authentication surface

Support staff can be persuaded using data from social media profiles, old emails, security questions, or billing details. Therefore:

- Support scripts must distinguish **what the requester knows** from **what they actually control**.
- Staff must never view or send plaintext passwords, reset tokens, or recovery codes.
- Privileged recovery actions should require appropriate approvals/auditing.
- A call from a phone number on file cannot serve as sole proof if there are signs of SIM swap.
- Restrict direct permissions to issue links, change recovery emails, or disable MFA.
- Maintain procedures to report, review, and revert if unauthorized recovery is detected.

## 11. Password hashing during reset

Changing a password through recovery must still meet **the exact same password storage standards** as registration or an authenticated password change.

### 11.1. Do not use a fast hash to "save work" during reset

```text
# WRONG PSEUDOCODE
password_hash = SHA256(new_password)
```

User-chosen passwords generally lack sufficient entropy to withstand massive offline guessing against a fast hash function. Use a dedicated password KDF library with a unique salt and appropriate cost.

| Algorithm | Suitable role | Recovery notes |
|---|---|---|
| **Argon2id** | Usually the preferred choice for new password hashing if infrastructure supports it | Generate new hash with new salt; throttle RAM/CPU and KDF worker pool |
| **scrypt** | Memory-hard password KDF supported across many runtimes | Store N/r/p, salt, digest; bound concurrent memory |
| **bcrypt** | Legacy/compatibility systems | Typically has a 72-byte input limit; do not silently truncate new passwords |
| **PBKDF2** | Certain specific compliance/compatibility requirements | Store PRF/HMAC, iterations, salt; benchmark CPU/cost |

Do not extrapolate a single cost parameter for all hardware. During reset, the application has the opportunity to **create credentials using the latest approved profile**, without keeping the weak cost of an old record to hash the new password.

### 11.2. Salt and metadata

Generate a fresh random salt via CSPRNG **every time a new password hash is created**. A self-describing Argon2id PHC string can contain version, memory/time/parallelism, salt, and digest; bcrypt also typically encodes cost/salt/digest in its string. If using scrypt/PBKDF2 with a custom schema, store complete algorithm/version/cost/salt/digest metadata.

**Pepper**, if used, is a server-side secret kept outside the DB requiring proper key management; it does not replace salt or KDF. Never alter preprocessing, Unicode normalization, or password encoding between creation and verification without versioning/compatibility policies.

### 11.3. New password policy

- Encourage sufficiently long passphrases and avoid accidentally truncating user secrets.
- Restrict very common or known-breached passwords per organizational policy.
- Do not automatically trim, strip accents, or lowercase passwords.
- Enforce a reasonable input size cap to prevent DoS while preserving passphrase usability.
- Never send passwords in email, telemetry, query strings, or logs.
- Never auto-generate identical fixed passwords across multiple accounts.

**Merely changing the hash or increasing cost does not fix a password already known to an attacker.** After an account takeover incident, a genuinely new password must be set and pre-existing access grants addressed.

## 12. How must sessions and tokens be handled after recovery?

A password reset is typically considered a critical security event. Updating only `password_hash` can leave previously issued sessions/access/refresh tokens **continuing to work**.

Items to review:

- Session cookies and server-side session stores.
- JWT access tokens or tokens verified via introspection.
- Refresh token families/grants and remember-me tokens.
- Unused password reset links, magic links, and recovery codes per policy.
- Trusted devices, recovery email/phone, and MFA enrollments suspected of compromise.
- API keys/OAuth grants if the threat model requires separate revocation.

### 12.1. Auth epoch

One approach is storing a monotonically increasing `auth_epoch` per account. Upon successful reset, increment the epoch in the same transaction that updates the hash. Tokens/sessions carrying an older epoch are rejected when middleware **reads the current epoch**.

```text
accept_token =
    signature_or_server_session_valid
    AND token_not_expired
    AND token.auth_epoch == current_user.auth_epoch
    AND account_active
    AND token_not_individually_revoked
```

**Incrementing the epoch in the DB alone is not enough:** if a resource server only verifies the JWT signature without checking the epoch, old JWTs remain usable until `exp`. Similarly, revoking a refresh token does not immediately invalidate already-issued access JWTs without state checks/denylists/introspection.

If caching the epoch, measure and bound propagation delay; never promise "all sessions revoked immediately" when a stale cache window actually exists.

### 12.2. Why not log the user in automatically after a password reset?

Possessing a reset link proves one specific recovery condition, not necessarily **completing full multifactor authentication**. A safe policy typically sends the user back to login or an appropriate verification/step-up step while revoking old sessions.

If a product intentionally issues a restricted post-reset session, it must explicitly define the scope, lifetime, assurance level, and disallowed actions prior to completing MFA. Never turn a reset link into an unintended bearer credential for the entire account.

## 13. Python lab: random tokens, hash-at-rest, and single-use consumption

The snippet below illustrates a **reset token management core**, using in-memory SQLite and the Python standard library. It **does not send emails, implement HTTP endpoints, or hash passwords itself**: `new_password_hash` must be the output of an **approved password KDF computed from the new password with a fresh salt** in a separately validated step.

Key concepts in the snippet:

- Tokens are generated with `secrets.token_urlsafe(32)`.
- The DB stores the **SHA-256 digest of the token**, never the raw token.
- Reset tokens have a `purpose`, TTL, and `auth_epoch_at_issue`.
- Consumption uses `BEGIN IMMEDIATE` to serialize writes on the SQLite example.
- Password hash and auth epoch are updated in the same transaction as token consumption.
- Remaining tokens for the account are invalidated after a successful reset.

```python
import hashlib
import secrets
import sqlite3
import time

RESET_TTL_SECONDS = 15 * 60  # Illustrates a single policy only.

def token_fingerprint(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()

conn = sqlite3.connect(":memory:")
conn.row_factory = sqlite3.Row
conn.execute("""
CREATE TABLE accounts (
    user_id INTEGER PRIMARY KEY,
    password_hash TEXT NOT NULL,
    auth_epoch INTEGER NOT NULL
)
""")
conn.execute("""
CREATE TABLE reset_tokens (
    token_fingerprint BLOB PRIMARY KEY,
    user_id INTEGER NOT NULL,
    purpose TEXT NOT NULL,
    auth_epoch_at_issue INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    consumed_at INTEGER,
    FOREIGN KEY (user_id) REFERENCES accounts(user_id)
)
""")
conn.commit()

def issue_password_reset(conn, user_id: int) -> str:
    # Call only after policy/rate limiting and when a verified channel
    # is known to deliver the link to the account owner.
    row = conn.execute(
        "SELECT auth_epoch FROM accounts WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        raise ValueError("No eligible account")

    token = secrets.token_urlsafe(32)
    fingerprint = token_fingerprint(token)
    expires_at = int(time.time()) + RESET_TTL_SECONDS

    conn.execute(
        """
        INSERT INTO reset_tokens
            (token_fingerprint, user_id, purpose,
             auth_epoch_at_issue, expires_at, consumed_at)
        VALUES (?, ?, 'password_reset', ?, ?, NULL)
        """,
        (fingerprint, user_id, row["auth_epoch"], expires_at),
    )
    conn.commit()
    # Return token ONLY to the mail-delivery layer over a registered channel;
    # DO NOT return token to an unauthenticated initiation request.
    return token

def consume_password_reset(
    conn, token: str, new_password_hash: str
) -> bool:
    # Note: this is NOT a public API. The caller must enforce password policy,
    # KDF hashing, input size checks, and anti-abuse controls.
    if not isinstance(token, str) or len(token) > 256:
        return False
    if not isinstance(new_password_hash, str) or not new_password_hash:
        return False

    try:
        fingerprint = token_fingerprint(token)
    except UnicodeEncodeError:
        return False

    now = int(time.time())
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute(
            """
            SELECT user_id, purpose, auth_epoch_at_issue,
                   expires_at, consumed_at
            FROM reset_tokens
            WHERE token_fingerprint = ?
            """,
            (fingerprint,),
        ).fetchone()

        if (
            row is None
            or row["purpose"] != "password_reset"
            or row["consumed_at"] is not None
            or row["expires_at"] <= now
        ):
            conn.rollback()
            return False

        updated = conn.execute(
            """
            UPDATE accounts
            SET password_hash = ?, auth_epoch = auth_epoch + 1
            WHERE user_id = ? AND auth_epoch = ?
            """,
            (
                new_password_hash,
                row["user_id"],
                row["auth_epoch_at_issue"],
            ),
        )
        if updated.rowcount != 1:
            conn.rollback()
            return False

        # Invalidate all reset links for the same account, including the one just used.
        conn.execute(
            """
            UPDATE reset_tokens
            SET consumed_at = ?
            WHERE user_id = ? AND consumed_at IS NULL
            """,
            (now, row["user_id"]),
        )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise

# FOR TRANSACTION ILLUSTRATION ONLY; do not run with real passwords.
# Stored password hashes must come from an official password KDF.
conn.execute(
    "INSERT INTO accounts VALUES (?, ?, ?)",
    (101, "old-placeholder-not-a-real-password-hash", 4),
)
conn.commit()

token = issue_password_reset(conn, 101)
fake_new_hash = "new-placeholder-not-a-real-password-hash"
assert consume_password_reset(conn, token, fake_new_hash)
assert not consume_password_reset(conn, token, fake_new_hash)
conn.close()
```

### 13.1. What is missing from the sample code?

The code above is **not a production endpoint**. It omits:

- Account lookup path, rate limiting, and anti-enumeration responses.
- Email delivery system and URL/HTTP header protections.
- Password policy verification, breached-password checking, and Argon2id/scrypt/bcrypt/PBKDF2 hashing.
- Requester identification and MFA/recovery assurance checks.
- CSRF protection, Origin validation, and session management.
- Actual revocation of sessions/refresh/access tokens across other stores.
- Transactional outbox, idempotency, and auditing in a distributed architecture.
- Concurrency/cost throttling of the password KDF under real request load.
- Handling cases where mail was sent but DB token persistence failed, or uncertain transaction states.

In a production DB, proper transaction isolation/row locking or equivalent conditional updates are required to ensure **single-use under concurrency**, along with indexes, TTL cleanup, and complete schema constraints. Storing placeholder hashes in the example has no password verification value.

### 13.2. Why use SHA-256 for tokens but not for passwords?

Tokens are CSPRNG-generated with very high entropy, whereas passwords can be guessable strings. Storing a SHA-256 digest for a **256-bit random reset token** can be an appropriate design because brute-forcing the token from its digest remains infeasible in practice. Storing **SHA256(password)** is dangerous because adversaries can perform fast dictionary attacks.

The two problems differ in **input unpredictability** and lifecycle policies. Tokens still need attempt limits, TTLs, binding, and single-use; hash-at-rest does not replace all those layers.

## 14. Race conditions, idempotency, and consistency

### 14.1. Two requests using the same token

If code executes:

```text
if reset_token.used == false:
    update_password()
    reset_token.used = true
```

without locks/transactions or conditional updates, two concurrent requests both reading `used=false` can both succeed. An attacker's request could overwrite the password just set by the user.

Solution: handle single-use authorization inside a **concurrency-controlled transaction**. In SQL, use row locks or an `UPDATE ... WHERE consumed_at IS NULL AND expires_at > now` statement combined with checking the affected row count. At most one request may complete.

### 14.2. Two valid tokens for the same account

If a user requests a reset twice, tokens A and B may both be unexpired. Once A is used:

- A new hash is generated.
- The auth epoch is incremented.
- Token A is marked consumed.
- Token B must also become invalid if policy revokes all reset tokens upon a successful change.

Binding `auth_epoch_at_issue` prevents token B from being used after the epoch advances, even if a cleanup job has not yet deleted B. In the Python snippet, consuming all tokens for the account happens within the transaction.

### 14.3. Email sent before DB commit and retries

To avoid sending unusable links:

1. Persist the eligible token/grant state within the transaction.
2. Optionally write an **outbox email event** in the same transaction.
3. Have a worker send the mail after commit, with controlled retries and delivery failure tracking.
4. Never write raw reset tokens into broadly accessible outbox/log systems.

This requires careful design because **email needs the raw token to construct the link**. You can use a secure sender component holding the token very briefly, or proper envelope encryption/secret management for an isolated outbox; never claim a generic outbox containing plaintext tokens is safe just because it supports retries.

### 14.4. Separate DB and session stores

After a password reset, the DB may commit the new hash while Redis/the IdP has not yet processed revocation. An **auth epoch checked at token usage time** can act as the decision point, while events/outbox propagate and clean up sessions.

If an API only trusts a valid JWT signature without checking the epoch, revocation events will have no effect until checked where the token is used. Clearly define the SLA between "immediate revocation" and "until TTL expires."

## 15. Helpdesk protection, UX, and privacy

### 15.1. Interfaces must help legitimate users without disclosing account status

Public messages must be consistent regardless of whether an account exists. Internally, the system still needs to distinguish account not found, rate-limited, email not verified, mail delivery error, token expired, token consumed, and KDF failure for operations.

Do not let unauthenticated users abuse the "reset password" screen to discover:
- Which accounts have MFA/passkeys.
- Someone's full recovery email or phone number.
- Which accounts are locked/under investigation.
- Login history or trusted device status.

If partially masking a delivery channel for a user who passed an initial verification step, conduct a dedicated threat model, limit exposed data, and defend against enumeration.

### 15.2. Change notifications and takeover detection

After successful recovery, notify via registered email/other channels (if still trusted), including:

- Timestamp and type of change.
- Instructions on what to do if the recipient did not perform the action.
- Direct path to the official security page.
- Recommendations to review sessions, MFA, passkeys, and recovery contacts.

Never include the new password or raw token in the notification. If the email channel is compromised, alert emails can be deleted; never treat notification as proof that recovery was safe.

### 15.3. Privacy and retention

Recovery can generate sensitive data such as emails, phone numbers, device history, identity documents, and audit events. Collect only what is needed for security goals, enforce role-based access, define retention periods and deletion workflows, and avoid copying sensitive details into uncontrolled support/chat tools.

If using document- or biometric-based identity verification, thoroughly evaluate legal basis, bias/accuracy risks, data protection, and fallback paths for users unable to use that method.

## 16. Case study: valid recovery link yet the account is still compromised

A hypothetical platform has:

- Argon2id with unique salts for passwords.
- A forgot-password endpoint sending a 30-minute reset link.
- 1-hour access JWTs and 30-day refresh tokens.
- No session revocation upon password reset.
- A helpdesk that can bypass MFA if the caller recites three profile details.

A user receives a reset email after suspecting unauthorized login and successfully sets a new password.

### 16.1. What was protected?

- The new password hash prevents the old password from **passing the verifier**.
- A short-lived, single-use reset token prevents reuse if properly enforced.
- A strong KDF defends against offline guessing if the DB is stolen.

### 16.2. What remains insecure?

1. An attacker holding an old refresh token can continue minting access JWTs.
2. Already-issued JWTs may still be accepted by resource servers until `exp`.
3. The helpdesk can be social-engineered using common profile details.
4. If the recovery email is compromised, the adversary can initiate a new reset request.
5. If the reset link appears in logs or analytics, third parties can extract the token.
6. If two reset requests consume the token non-atomically, the new password can be overwritten.

### 16.3. Remediation plan

- Increment auth epoch in the password-change transaction and verify it at every token validation point.
- Revoke refresh token families/grants and bound the validity of old access tokens per policy commitments.
- Replace the helpdesk flow with appropriate evidence, approvals, auditing, and anti-social-engineering controls.
- Re-evaluate recovery channels and re-enroll MFA/passkeys when needed.
- Use safe URLs, omit query tokens from logs, and restrict third-party scripts.
- Use transactions/conditional updates to guarantee single-use and prevent concurrent overwrites.
- Instrument metrics and send change notifications without putting hashes/raw tokens in logs.

**Takeaway:** strong password hashing is an essential foundation, but **the weakest link in authentication can lie in account recovery**.

## 17. Common mistakes

| Mistake | Why is it dangerous? | Remediation |
|---|---|---|
| "Forgot password? Send back the old password" | Proper password hashes cannot be reversed; plaintext storage is a major risk | Set a new password after recovery verification |
| "Knowing an email or phone number is enough" | An identifier is not proof of control | Send proof to a verified channel and evaluate assurance |
| "Security questions prove the account owner" | Information can be public or guessed | Prefer backup factors and stronger procedures |
| "SMS is always independent of email" | SIM swap can compromise both recovery paths | Evaluate channel dependencies and risks |
| Using timestamp/ID-based tokens | Tokens become predictable | Generate with CSPRNG and sufficient entropy |
| Storing raw reset tokens in DB/logs | Data leaks allow immediate token use | Store token digests and protect distribution paths |
| No expiration/single-use | Old tokens can continue resetting accounts | Enforce TTL, consumed state, and atomic transactions |
| Using GET to change password/consume token | Link scanners/prefetchers can trigger unintended actions | GET renders only; POST confirms |
| Exposing reset tokens in analytics/Referer | Credentials can be harvested by third parties | `no-referrer`, no third-party scripts, redaction |
| Using request `Host` to build reset URLs | Host-header poisoning can redirect links to attacker domains | Trusted configured canonical base URL |
| Returning "email does not exist" | Enables easy account enumeration | Generic message and timing enumeration mitigation |
| Invalidating old tokens whenever anyone requests a reset | Strangers can continually break legitimate links | Rate limits and token issuance policies preventing DoS |
| Using plain SHA-256 to store new passwords | Offline guessing is cheap | Use an appropriate password KDF with a new salt |
| Resetting password while keeping old refresh tokens | Attacker sessions persist | Revoke grants/sessions and check auth epoch |
| Bypassing MFA via a support call | Recovery channel is weaker than login | Commensurate assurance and approvals/auditing |
| Assuming an outbox guarantees instant revocation | Events can lag and resource servers still accept old JWTs | State checks/denylists/introspection at point of use |
| Treating a notification email as proof of safety | The receiving email channel may be compromised | Defense-in-depth controls and auditing |

## 18. Implementation checklist and self-check questions

**Checklist:**

- [ ] Clearly distinguish password change, reset, MFA recovery, and full account recovery.
- [ ] Base recovery on proof of account control commensurate with risk, not merely biographical data.
- [ ] Provide recovery codes/passkeys or backup methods enrolled prior to incidents where appropriate.
- [ ] Ensure the reset request endpoint does not disclose account existence via easily avoided content/status/timing differences.
- [ ] Apply multi-dimensional rate limits with backpressure; never let strangers cause DoS/infinite recovery lockouts.
- [ ] Generate reset tokens via CSPRNG with sufficient entropy, short lifetime, single-use, and purpose/account binding.
- [ ] Store digests/fingerprints of reset tokens on the server; never store/log raw tokens.
- [ ] Use HTTPS, canonical host, `Referrer-Policy: no-referrer`, and no third-party scripts or open redirects on reset URLs.
- [ ] Opening a link via GET does not modify credentials; only confirmation POST consumes the token.
- [ ] Verify the token and update the password hash inside a race-resistant transaction/conditional update.
- [ ] After a successful reset, invalidate other old reset tokens.
- [ ] Hash the new password with an approved password KDF and a **new salt**, never plain SHA-256.
- [ ] Completed recovery flows do not accidentally bypass MFA/account policies or issue sessions beyond achieved assurance.
- [ ] Revoke old sessions/refresh grants; handle access JWTs within committed state/TTL bounds.
- [ ] Helpdesk has verification/approval workflows, restricted permissions, and auditing against social engineering.
- [ ] Review email/phone/recovery contacts/MFA enrollments if account takeover is suspected.
- [ ] Ensure logs/metrics/audits contain no passwords, raw tokens, OTPs, full password hashes, or unnecessary sensitive documents.
- [ ] Test expired tokens, reuse, two concurrent requests, epoch changes, mail/DB/cache failures, and session revocation across APIs.
- [ ] Maintain support procedures when recovery evidence is insufficient, including deciding not to allow automated recovery.

**Self-check questions:**

1. Why does proper password hashing prevent a system from sending back a user's old password when forgotten?
2. Distinguish password reset from MFA recovery and full account recovery.
3. Why does knowing an email, phone number, or date of birth fail to prove account ownership?
4. Roughly how many bits of entropy does `secrets.token_urlsafe(32)` provide before encoding?
5. Why is SHA-256 suitable for storing the digest of a random reset token but unsuitable as a simple password hash?
6. What bug can occur when two requests use the same reset token if `used=false` is checked outside a transaction?
7. Why should opening a reset link with GET not automatically consume the token or change the password?
8. Through which paths can a token in a URL leak even when the application uses HTTPS?
9. Why does a generic message on a forgot-password endpoint still require evaluating timing and rate limiting?
10. When an authenticator is lost but the password is still remembered, which factor needs to be recovered?
11. After a password reset, why do old refresh tokens and access JWTs remain a risk?
12. What does `auth_epoch` do, and what must resource servers do for revocation to actually take effect?
13. When should waiting periods or multi-person approvals be required instead of automated recovery?
14. Why can the helpdesk be a bigger weakness than password hashing itself?
15. If an email account is compromised, is a reset notification sent to that email sufficient proof of safe recovery?
16. Why does a transaction updating the hash and auth epoch fail to automatically revoke tokens at a microservice that only verifies JWT signatures?
17. When a customer demands "recovery at all costs" without sufficient evidence, what must security policy prioritize?

**Key takeaway:** **Account recovery is a special authentication flow, not a shortcut to bypass authentication.** Password hashes cannot be decrypted to retrieve old passwords; proper recovery verifies proof of account control, uses strong single-use random tokens, sets a new password using a KDF with a new salt, revokes old access, handles concurrency/distributed safety, and protects users from social engineering. The strength of Argon2id, bcrypt, scrypt, or PBKDF2 only delivers its full value when the account recovery path is also designed with commensurate assurance.
