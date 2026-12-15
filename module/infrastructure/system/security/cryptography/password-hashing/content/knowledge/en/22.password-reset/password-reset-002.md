# Reset Token

A **reset token** is a secret value with a bounded lifetime and narrow scope, issued for a **password reset** flow when a user cannot or does not wish to use their current password. Anyone possessing a **valid** reset token can typically perform a sensitive action: setting a **new password** for the account the token represents. Consequently, a reset token must be protected as a **temporary credential**, not merely a harmless identifier or URL parameter.

This lesson belongs to the **Password Reset** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its focus is securely generating, issuing, storing, distributing, verifying, consuming, and revoking reset tokens. Once a token is verified as valid, the new password must be stored using a **password KDF** such as Argon2id, bcrypt, scrypt, or PBKDF2 with a per-password salt and appropriate cost; never store plaintext and never use reversible encryption instead of password hashing. Both token issuance and password reset steps must resist abuse and avoid becoming an account-enumeration oracle.

> **Core principle:** a reset token must be **unguessable, bound to a single account and single purpose, expiring, single-use, delivered only over a trusted channel, and kept out of logs/third-party URLs**. Changing the password and marking the token used must be coordinated atomically to prevent replay and race conditions.

## 1. What Authority Does a Reset Token Represent?

In normal login, the user proves they know the password; the server verifies it against the stored password hash. In a password reset, the user **does not need to prove knowledge of the old password**: they are given another way to prove identity, usually access to a previously registered and verified recovery channel.

```text
Normal login:
  Candidate password -> verify password KDF -> MFA/risk check -> session

Forgot password:
  Reset request -> prove access via recovery channel
                -> receive reset token -> submit token + new password
                -> verify/consume token -> store new password hash
```

A reset token is a form of **bearer credential**: in many designs, **whoever presents a valid token** can initiate or complete a password reset unless the flow requires additional verification steps. Do not call it a "notification link" without authority; it can become the key to taking over an account.

### Distinguishing from Other Values

| Value | Purpose | Can it be used to reset a password? |
| --- | --- | --- |
| **Reset token** | Authorizes setting a new password within a recovery flow | **Yes**, within the flow's scope and lifetime |
| **Password hash** | Verifies candidate passwords without recovering plaintext | No; a hash is not a reset token |
| **Session cookie/refresh token** | Maintains logged-in state after authentication | Should not automatically grant reset authority without appropriate authentication policy |
| **Email verification token** | Verifies control over an email address | Must not be interchangeable with a reset token |
| **MFA/OTP code** | Proves an additional factor, typically very short-lived | Does not replace a full recovery flow by default |
| **API key** | Calls APIs within granted permissions | No; a secret serving a different purpose |

**Purpose separation** is a critical requirement. An email verification token must not be accepted by the password reset endpoint simply because both are random strings or live in the same table.

## 2. Threat Model: Where Can Tokens Be Stolen?

Consider the following scenarios:

1. **Token guessing:** an attacker tries many values for an account, or exploits a low-entropy generator.
2. **Reading tokens from the database:** the reset table stores plaintext, or backups/logs are exposed.
3. **Email/SMS interception:** an outsider has access to the mailbox, SMS device, forwarding rules, or a compromised email account.
4. **Leakage via browser and URLs:** tokens appear in browsing history, proxy logs, analytics, `Referer`, screenshots, or links to external domains.
5. **Link abuse or request flooding:** bots repeatedly request resets to harass users or check which emails have accounts.
6. **Replay:** an already-used or expired token is still accepted by the server.
7. **Race condition:** two requests carrying the same token are processed concurrently and both succeed.
8. **Attacking the reset link:** altering `Host` or proxy headers so the email contains a URL pointing to an attacker-controlled domain (*reset link poisoning*).
9. **Purpose validation failure:** a token for account A or feature B is used to modify a different account.

No single control handles every scenario. **High entropy** resists guessing, **storing digests** limits the blast radius if the token table leaks, **TTL and one-time use** bound duration and authority, **HTTPS and URL-leak prevention policies** reduce distribution risk, and **abuse controls plus atomic writes** protect the entire workflow.

## 3. Standard Lifecycle of a Reset Token

A lifecycle should have clear stages:

```mermaid
flowchart TD
    A["User requests password reset"] --> B["Return neutral message"]
    A --> C{"Account eligible?"}
    C -->|No| D["Do not send token; do not disclose existence"]
    C -->|Yes| E["Generate CSPRNG token, create record with digest, TTL, purpose"]
    E --> F["Send link via verified recovery channel"]
    F --> G["User opens reset form over HTTPS"]
    G --> H["POST token + new password"]
    H --> I{"Token valid, right purpose, unexpired/unused?"}
    I -->|No| J["Reject safely; instruct to request a new token"]
    I -->|Yes| K["Transaction: consume token + replace password hash"]
    K --> L["Invalidate other tokens / handle sessions per policy"]
    L --> M["Send password change notice without secrets"]
```

**Important:** do not mark a token as used **simply because the reset page was opened with GET**. Email link scanners, anti-phishing systems, or browsers may **prefetch** the URL. Opening the page must neither change the password nor consume the token; the actual change requires an intentional user action, typically a **POST** after entering the new password.

| Stage | Data to protect | Success condition |
| --- | --- | --- |
| Reset request | Identifier, anti-abuse signals | No account existence leakage |
| Token generation | Random bytes from CSPRNG | High-entropy, unpredictable token |
| Token storage | Digest/token ID, account ID, purpose, expiration | No plaintext token stored in the database |
| Token delivery | Raw token and trusted URL | Delivered only to an authorized recovery channel |
| Password change | Raw token, new password | Eligible token, atomic operation |
| Completion | New password hash, sessions, remaining tokens | No replay, sessions and notification handled |

## 4. Generating Tokens: Entropy and CSPRNG

A secure token must not be built from timestamps, sequential numbers, usernames, emails, hashes of emails, `random.random()`, or a UUID/PRNG output whose **actual entropy the application cannot evaluate**. Use a cryptographically secure pseudorandom number generator (**CSPRNG**) API to draw **many independent random bytes**.

Python example:

```python
import secrets

raw_token = secrets.token_urlsafe(32)
# secrets draws 32 random bytes; the result is a Base64url string
# convenient for URLs (about 43 characters).
```

**32 random bytes** correspond to **256 bits of entropy** if the generator works properly and the output is genuinely uniform. Base64url is only an **encoding representation**; it makes the token neither more nor less secret than the underlying random bytes.

Suppose an attacker makes `q` independent guesses at a uniformly random token in a space of `2^b` values; the probability of guessing correctly is approximately:

\[
P(\text{guess}) \lesssim \frac{q}{2^b}
\]

for `q` much smaller than `2^b`. This is a theoretical estimate, not a reason to skip rate limiting or delivery-channel protection. Adversaries usually try to **steal tokens** rather than brute-forcing a 256-bit space.

### Sufficiently Random Tokens Differ from User Passwords

Human-chosen passwords usually have low entropy and require computationally expensive KDFs like Argon2id, scrypt, bcrypt, or PBKDF2. Reset tokens **are automatically generated by a CSPRNG** and can have very high entropy. This difference determines how **token verification values are stored** in the next section.

## 5. Storing Tokens: Why Can SHA-256 of a Random Token Be Stored?

Do not store plaintext tokens in the database alongside authentication tables if avoidable. A common design stores a **one-way digest**:

\[
d=\mathrm{SHA256}(\text{raw\_token})
\]

When the user submits a token, the server recomputes the digest and looks up the matching record. An attacker who steals only the digest table does not directly obtain the **raw reset token** needed to call the endpoint.

This is **completely different** from storing passwords with `SHA256(password)`:

| Input | Predictability | Appropriate storage |
| --- | --- | --- |
| User-chosen password | Can be weak, common, reused | **Salted and cost-tuned password KDF** (prefer Argon2id when suitable) |
| Random reset token from 32-byte CSPRNG | Space of about `2^256` if generated properly | A **one-way cryptographic digest** such as SHA-256 can be appropriate |

For a high-entropy token, exhaustive search is infeasible even though SHA-256 is fast. For weak passwords, fast hashing is a **serious vulnerability**, because attackers can prioritize common strings.

### Suggested Minimum Fields

```text
password_reset_tokens
---------------------
id                 # Internal identifier, not reset authority
user_id            # Target account selected by server at issuance
token_digest       # SHA-256 or HMAC of the random token
purpose            # password_reset
created_at_utc
expires_at_utc
consumed_at_utc    # NULL if unused
revoked_at_utc     # NULL if not revoked
credential_version # Design-dependent; binds password state
```

**Note:** this table only illustrates the data model. The SHA-256 digest can be stored as 32 `bytes` or a 64-character hex string. Never confuse the **record ID** or `user_id` with the secret token. Tokens must be stored for efficient lookup and handled safely under concurrent requests.

### Do Reset Tokens Need a Salt or Pepper?

- A sufficiently strong random token **does not need a per-token salt against password dictionaries**, because it does not come from a human-guessable choice space. Using a salt/HMAC is acceptable by design, provided metadata is preserved and lookup still works.
- **HMAC-SHA-256 with a server-side secret** can be used to compute the stored value, requiring knowledge of that secret during lookup; this requires key management, key versioning, and a rotation plan. Not every system needs this if the reset token is already sufficiently random.
- A digest does not replace expiration, one-time use, or email/URL protection. If the **raw token leaks**, an attacker can use it even though the database only stores the digest.

## 6. Binding Tokens to Account, Purpose, and Lifetime

A reset token must not be a "blank check" across features. The record should bind:

- **Target account** (`user_id`) determined at **issuance**; never trust a `user_id` or email submitted by the client during the password change step to target a different account.
- **Purpose** `password_reset`; email verification, user invitation, or session tokens must not be accepted at the reset endpoint.
- **Issuance and expiration timestamps**, checked against the **server clock**.
- **Unused/unrevoked status**; an already-used token must be rejected even if its TTL has not elapsed.
- **Credential version** or related context if you want old tokens automatically invalidated after a password, recovery email, or account status change.

### What Should the TTL Be?

A reset token needs a **short usable lifetime**, such as a window on the order of **tens of minutes** for many web applications. The exact number must reflect risk, email/SMS delivery latency, and user support policies; there is no single right TTL for every system.

**Do not choose a TTL of several months or never expire.** The longer a token lives, the more time someone who finds an email, URL copy, or log containing the token has to use it. For high-risk systems, lifetimes and additional verification requirements may need to be stricter.

Compare `expires_at_utc` against the trusted server current time at **consumption time**. Never accept time from the client or use the user's display timezone as the source of validity.

### Does Re-Issuing a Token Cancel Old Tokens?

A common policy **revokes previous unused reset tokens** when issuing a new token for the same account/purpose, reducing the number of links carrying reset authority. However, consider the scenario where bots spam resets so the legitimate user keeps receiving already-invalidated links. Re-issuance policy should combine **cooldowns, rate limits, caps on active tokens, and generic responses**.

After a password is successfully changed, **invalidate any remaining reset tokens** for the account and consider binding `credential_version` to prevent old tokens from modifying the new password.

## 7. One-Time Use Must Be Enforced Atomically

**"One-time use" is a server-side guarantee**, not clearing the token from the UI after a redirect. If two requests using the same token arrive nearly simultaneously, code like the following can race:

```python
# INCORRECT PSEUDOCODE REGARDING ATOMICITY
record = db.find_reset_token(digest)
if record is not None and record.consumed_at is None:
    update_password(record.user_id, new_password)
    record.consumed_at = now()
    db.save(record)
```

Both requests can read `consumed_at = NULL` before either saves its change, and both set the password. The second request may even **overwrite the new password** set by the first.

### Conditional Transaction Design

One approach uses a **transaction and a conditional update** on the token record:

```sql
-- ILLUSTRATIVE, not SQL runnable across all DBMSs.
BEGIN;

UPDATE password_reset_tokens
SET consumed_at_utc = CURRENT_TIMESTAMP
WHERE token_digest = :digest
  AND purpose = 'password_reset'
  AND consumed_at_utc IS NULL
  AND revoked_at_utc IS NULL
  AND expires_at_utc > CURRENT_TIMESTAMP
RETURNING user_id;

-- Proceed only if exactly ONE record was updated.
-- The new password hash must be derived from the newly submitted password,
-- with a fresh salt and current policy parameters.
UPDATE users
SET password_hash = :new_encoded_password_hash,
    credential_version = credential_version + 1
WHERE id = :returned_user_id;

-- Invalidate remaining unused reset tokens for this account.
UPDATE password_reset_tokens
SET revoked_at_utc = CURRENT_TIMESTAMP
WHERE user_id = :returned_user_id
  AND purpose = 'password_reset'
  AND consumed_at_utc IS NULL
  AND revoked_at_utc IS NULL;

COMMIT;
```

**Mandatory conditions beyond the illustrative SQL:**

1. If exactly **one eligible token** was not updated, **ROLLBACK** and reject. Do not modify the password.
2. If updating the user fails, **ROLLBACK everything** so a token is never consumed without changing the password, or vice versa.
3. Use locking/conditions/transaction isolation appropriate for your database so **two requests cannot both win**. Test actual concurrent requests.
4. The new password must be **policy-checked and hashed with a KDF** before writing; handle resource errors so partial updates never occur. Usually the KDF can run before the transaction to avoid holding locks long, followed by a short conditional transaction to decide who wins the write.
5. If password state can change concurrently via **in-session password change**, check `credential_version` or an appropriate lock so an older token cannot overwrite a newer update.
6. Notification emails and post-actions should use a **post-commit outbox/event** or consistent coordination; do not make SMTP success decide whether the password transaction commits.

**Do not use GET to consume tokens.** The password change must be an intentional request, such as a POST carrying the token and new password, with CSRF/Origin protections appropriate to the application's cookie handling.

## 8. Delivering Tokens Over a Recovery Channel Without Further Exposure

An email containing a reset link is a common approach:

```text
https://accounts.example.test/reset-password?token=<opaque-secret>
```

`<opaque-secret>` is a placeholder, not a real token. **The domain and path must come from controlled server-side configuration**, not inferred from an arbitrary `Host` or `X-Forwarded-Host` header on the request.

### Key Protections When Sending Links

- **Send only to a registered and verified recovery channel**; never use a new email entered at the reset step by the requester to deliver a token for someone else's account.
- **HTTPS/TLS** end-to-end; use a canonical domain, never construct links from a client-supplied address. Consider HSTS and proper proxy/reverse-proxy configuration.
- **Do not let `next`/`redirect` parameters forward the token to arbitrary domains**; redirects must be allowlisted or removed.
- **Do not include the token in email subjects**, analytics, or third-party tracking URLs. If an email sender or queue service must handle the token for delivery, its access permissions, retention, and logs must be controlled like secrets.
- Links should lead to an official reset page/flow; the UI should clarify the action originated from the user and must not send back the old password.
- When using SMS, assess the risks of **SIM swap, SMS forwarding, shared devices, and code interception**. SMS is not inherently stronger than email.

### The Risk of "Reset Link Poisoning"

If the server builds URLs from the request's `Host` header, an attacker can try to cause the victim's email to contain:

```text
https://attacker-controlled.example/reset-password?token=<secret>
```

When the user clicks the link, the token is sent to an untrusted domain. Therefore, **the public origin must be hardcoded per environment** or selected from a trusted allowlist with properly controlled proxy headers. Do not "fix" this by adding a final redirect back to the real domain after the token has already traversed an external domain.

## 9. Browsers, URLs, and Token Leak Paths

Putting tokens in a query string is practical but brings several risks:

| Where the URL may appear | Risk | Control |
| --- | --- | --- |
| **Web server/reverse proxy access logs** | Records full `?token=...` | Redact sensitive query params, avoid logging raw URLs |
| **Referrer when loading assets or opening external links** | Token can travel in the `Referer` header | `Referrer-Policy: no-referrer`, load no third parties on the reset page |
| **Analytics/tracking/pixels/chat widgets** | URL with token sent to external services | Disable unnecessary scripts/resources on the reset page |
| **Browser history, clipboard, screenshots** | Token persists where other users or software can read it | Short TTL, one-time use, avoid re-displaying, clean URL after capture |
| **Error reporting and APM tools** | Request URL, body, or token gets logged | Scrub secrets across server, proxy, client telemetry, and crash reports |
| **Email security scanners/prefetchers** | Links may be opened automatically | GET does not consume the token; POST on intentional action |
| **Redirects to other domains** | Token may be forwarded to third parties | Prevent open redirects, restrict navigation targets |

### Reset Page Policies

The password reset page should set:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
Content-Security-Policy: default-src 'self'; ...
```

This is an **illustrative skeleton**, not a complete CSP. The CSP must be tailored to the application and avoid loading unnecessary external scripts on the token-handling page. `Cache-Control: no-store` reduces browser/proxy caching of sensitive content, though it does not replace protecting logs or URL history.

A design may **extract the token from the URL into temporary application state**, strip the token from the address bar via an appropriate mechanism, and send the token to the server in a POST strictly to the trusted origin. Holding tokens in browser memory or cookies also involves trade-offs requiring XSS/CSRF defenses; nothing stored where client code can read it is immune to same-origin malicious code.

**Never assume "a token in a URL fragment is completely safe."** Fragments are not sent automatically in HTTP requests, yet JavaScript on the page can still read them; if the page has XSS or third-party scripts, the token can still leak. Choose an approach suited to your architecture and test it.

## 10. Reset Requests Must Not Disclose Account Existence

`POST /forgot-password` is a prime target for **account enumeration**. Do not return:

```text
unregistered email -> "Account not found"
registered email   -> "Password reset email sent"
```

Instead, for syntactically valid requests, return a **neutral message**:

> "If this information matches an eligible account, we will send password reset instructions through your registered channel."

The message and response codes for **existing/nonexistent account** cases should be designed equivalently, without adding fields like `user_exists` or `email_sent` to public JSON. The system only sends an actual notification when an eligible account exists.

### Controlling Other Leakage Channels

- **HTTP status/headers/redirects:** do not return `404` for nonexistent emails and `200` for real ones when the goal is hiding existence.
- **Timing:** synchronously sending email for real accounts while returning immediately for nonexistent ones creates a measurable delta. Use queueing and measure load; do not claim every request is strictly constant-time.
- **Rate limits:** apply across multiple signals (canonicalized identifier, network address, request rate, behavior) without creating an oracle tied exclusively to real accounts.
- **Harassment:** cap the number of reset emails/SMS sent, enforce cooldowns, and provide abuse reporting; prevent attackers from spamming victims.
- **Registration/SSO/other recovery paths:** other endpoints can also disclose account existence. Audit the full lifecycle, not just a single sentence on the forgot-password page.

A **`429 Too Many Requests`** response can be appropriate when rate-limited, provided the trigger condition does not itself reveal whether an identifier has an account. Backend errors such as `503 Service Unavailable` can be distinguished from authentication errors as long as they do not leak internal data or the status of a specific account.

## 11. Verifying and Consuming Tokens: Never Trust Client Data as Authority

Upon receiving a password reset submission, the server must check at least:

1. **Method/format:** POST to the official endpoint, valid token characters/length, new password within input bounds.
2. **Token digest:** computed using the chosen scheme; never let the client submit the digest or override the algorithm version.
3. **Record lookup:** token exists, matches purpose, and binds to the server-side account ID.
4. **Expiration and status:** unexpired per server clock, unconsumed, unrevoked, and matching credential version if used.
5. **Account policy:** the account is still permitted to recover via this flow; risk checks or additional evidence may be required.
6. **New password:** meets length policy, checked against common/breached passwords as appropriate, consistent Unicode/byte handling, never logged.
7. **Atomic write:** update password hash with a KDF/fresh salt and consume the token, invalidating related reset tokens.
8. **Post-processing:** revoke or re-evaluate sessions, send security notice, record safe audit events.

Never trust email, `user_id`, `account_id`, or `purpose` in the request body as authority to change a password. Even if the client sends extra fields for UI convenience, the server must **resolve the target account from the verified token record**.

### How Should Token Errors Be Reported?

For nonexistent, invalid, expired, or already-used tokens, you may return:

> "The password reset link is invalid or has expired. Please request a new link."

This message does not reveal whether a token **was ever valid**, **which account it belonged to**, or **when it was used**. Internal error codes can classify events for monitoring, without sending secrets or detailed state to the frontend.

## 12. Python Practice: Generating Tokens and Storing Digests

The following example only illustrates the **primitives** of a random reset token. It does not replace a database, email delivery, or transaction handling.

```python
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

TOKEN_RANDOM_BYTES = 32
TOKEN_TTL = timedelta(minutes=20)  # Illustrative value.
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")


def create_reset_token():
    raw_token = secrets.token_urlsafe(TOKEN_RANDOM_BYTES)
    # 32 bytes become 43 unpadded Base64url characters.
    assert TOKEN_PATTERN.fullmatch(raw_token) is not None
    digest = hashlib.sha256(raw_token.encode("ascii")).digest()
    now = datetime.now(timezone.utc)

    return {
        "raw_token_for_delivery": raw_token,  # For delivery only.
        "token_digest_for_database": digest,  # Stored in DB.
        "purpose": "password_reset",
        "created_at": now,
        "expires_at": now + TOKEN_TTL,
    }


def digest_presented_token(presented_token: str):
    # Reject malformed input before querying the DB.
    if not isinstance(presented_token, str):
        return None
    if TOKEN_PATTERN.fullmatch(presented_token) is None:
        return None
    return hashlib.sha256(presented_token.encode("ascii")).digest()


issued = create_reset_token()
assert digest_presented_token(
    issued["raw_token_for_delivery"]
) == issued["token_digest_for_database"]
```

### Explanation and Limitations

- `secrets.token_urlsafe(32)` generates a token from **32 CSPRNG bytes**, not 32 weak random characters.
- `SHA-256` here stores the **digest of a high-entropy random token**. **Never use `SHA256(password)` to store user passwords.**
- `TOKEN_TTL` is an **illustrative** lifetime. Select it by policy, enforce it using server time, and handle delayed emails.
- The 43-character Base64url string is specific to this issuance scheme, **not mandatory for every reset token protocol**. If you change the format, update both generator and validator.
- Never return `raw_token_for_delivery` in public APIs, or write it to databases, logs, telemetry, or debug dumps. It must only travel inside the trusted delivery pipeline.
- `assert` illustrates relationships in the lesson and must not serve as production error handling; Python can strip assertions in optimized mode.

## 13. Architecture Practice: Safe Password Change with a One-Time Token

The handler below is **pseudocode**, focusing on check ordering and atomicity:

```python
def reset_password(presented_token, new_password, request):
    # 1. Validate format and public request limits.
    token_digest = digest_presented_token(presented_token)
    if token_digest is None:
        return generic_invalid_or_expired_token()

    if not password_policy.valid(new_password):
        return password_policy.public_validation_error()

    if not abuse_controls.allow_reset_attempt(request):
        return public_retry_later()

    # 2. Hash the NEW PASSWORD with Argon2id and a fresh salt.
    # Running the KDF before the transaction avoids holding long locks.
    new_encoded_hash = current_password_hasher.hash(new_password)

    # 3. DB transaction: only one token consumption can win.
    with database.transaction() as tx:
        matched = tx.consume_reset_token_if_eligible(
            digest=token_digest,
            purpose="password_reset",
            not_expired_at=tx.database_now(),
            require_unconsumed=True,
            require_unrevoked=True,
        )
        if matched is None:
            tx.rollback()
            return generic_invalid_or_expired_token()

        # User ID comes from the token record, NOT from the client.
        updated = tx.replace_password_if_version_matches(
            user_id=matched.user_id,
            expected_version=matched.credential_version,
            new_encoded_hash=new_encoded_hash,
        )
        if not updated:
            # A concurrent password change may have occurred.
            tx.rollback()  # Also undo marking the token consumed.
            return generic_invalid_or_expired_token()

        tx.revoke_other_reset_tokens(user_id=matched.user_id)
        tx.record_password_reset_event(user_id=matched.user_id)
        tx.commit()

    # 4. Post-commit: manage sessions and send alert reliably.
    security_events.handle_password_reset(matched.user_id)
    return public_password_reset_success()
```

`consume_reset_token_if_eligible`, `replace_password_if_version_matches`, and `security_events` are **hypothetical interfaces**, not built-in APIs from Python or a cryptography library. Real implementations must **check affected row counts**, roll back on version mismatch, handle controlled deadlock/retries, set proper transaction isolation, and ensure notification/session-revocation consistency. If the database and session store are **separate systems**, a single SQL transaction cannot commit both atomically; use an outbox, idempotent consumer, or suitable coordination mechanism.

### One-Time Tokens Do Not Need to Live in Server Memory

Tokens can generally be verified against **digests stored in the database**; there is no need to keep a map of all raw tokens in RAM. At consumption time, the server relies on the record's state rather than trusting a "used" state from the browser. If issuing tokens as JWTs instead of opaque tokens, you still must solve **revocation and one-time use** via server-side state (see below).

## 14. Setting the New Password: Password KDF and Per-Password Salt

Once the token is valid, the **new password** must be derived using a properly configured password KDF—never stored in plaintext and never encrypted reversibly for later matching.

| Algorithm | Role when storing the new password | Notes |
| --- | --- | --- |
| **Argon2id** | Memory-hard KDF with `memory_cost`, `time_cost`, `parallelism` | Often preferred for new systems when infrastructure/libraries permit; benchmark concurrent RAM/CPU |
| **scrypt** | Memory-cost KDF configured via `N, r, p` | Choose appropriate parameters and cap resource usage |
| **bcrypt** | KDF with per-password salt and `cost` factor | Many implementations enforce a **72-byte** password limit; be careful with legacy truncation |
| **PBKDF2** | Iterated HMAC/PRF by `iterations` | Suitable for compatibility/compliance requirements; not memory-hard like Argon2id |

**A salt for a password hash** is completely different from a **reset token**:

- A salt is a random, **non-secret** input unique to **each password hash**.
- A reset token is a **temporary secret** used to authorize a recovery operation.
- When a user resets their password, generate a **fresh salt** and **new hash**. Never use the reset token as the salt, never store the reset token alongside the password hash, and never use the new password as the token.
- If using a **pepper**, manage it as a server-side secret only under an evaluated scheme. A reset token is not a pepper.

A common mistake is "upgrading" the password to `SHA256(new_password)` because the token already verified reset authority. The token only proves **authorization to change** during the flow; the password hash still must protect the password **after a database breach**. Weak or reused new passwords remain risky, so support password managers/long passphrases, screen common/breached passwords, and offer MFA/passkeys appropriately.

### What If Password Reset Runs Concurrently with Login or Password Change?

The application should use a **credential version**, conditional update, or appropriate lock to handle:

- Old tokens issued **before** the most recent password change.
- Two reset tabs attempting to use **the same token**.
- A user changing their password from a logged-in session while an old reset token still exists.
- A rehash request triggered by an Argon2id policy update running concurrently with a reset.

Do not let a rehash operation from an old session overwrite a **newly reset password hash**, and do not let an old token modify a password after the credential version has changed.

## 15. After Reset: Sessions, MFA, and Security Notifications

Replacing the password hash is an important step, though it may not end security remediation. Define policy for:

1. **Active sessions:** consider **revoking old sessions/refresh tokens** or forcing re-authentication, especially when the reset stems from suspected compromise. In distributed session setups, synchronize revocation state.
2. **Remaining reset tokens:** invalidate other unused reset links for the same account.
3. **MFA/passkeys:** password reset **should not automatically remove MFA/passkeys**. Lost-MFA recovery needs its own properly verified workflow so reset tokens do not become a way to bypass the second factor.
4. **Post-change notice:** send an email or secure notification saying "Password has been reset" to a trusted channel; **never include the new password, reset token, or full session tokens**.
5. **No unconditional auto-login:** some products require re-login after reset to evaluate MFA, location, device, and session. If your policy allows auto-login after reset, explicitly treat it as an **authentication event** with matching risk checks.
6. **Monitoring and response:** audit successes/failures, rejected tokens, and anomalous request rates without logging raw tokens or passwords.

When the recovery email is already compromised, a token sent by email may no longer be reliable proof. Such cases may require additional safeguards, support verification, or a dedicated account recovery workflow. Never promise that high token entropy prevents **mailbox takeover**.

## 16. Using JWTs as Reset Tokens: Is It Truly "Stateless"?

Some systems consider signed JWTs instead of opaque random tokens. A JWT might carry claims such as:

```json
{
  "sub": "internal-user-id",
  "purpose": "password_reset",
  "aud": "password-reset",
  "iat": 1700000000,
  "exp": 1700001200,
  "jti": "random-unique-id"
}
```

This is an **illustrative payload**, not a validly signed JWT. You must verify the **signature, allowlisted algorithm, issuer/audience, purpose, expiration, format, key/`kid`, and authorization bindings** using a trusted library. Never let the client specify `alg=none` or select untrusted verification keys.

**Key takeaway:** a signed JWT with `exp` **does not inherently guarantee "one-time use."** If the server only checks signature and expiration, the same JWT can be replayed before expiry. To enforce one-time use, invalidate tokens upon password change, or revoke other tokens, the system still generally needs **server-side state** such as used `jti` tracking, credential version, or issued/revoked token lists.

Therefore, JWTs are not inherently simpler or more secure than opaque reset tokens whose digests are stored in a database. Without a clear architectural reason, a short-lived CSPRNG opaque token stored as a digest is **easier to audit and easier to enforce one-time use on**.

## 17. Common Reset Token Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Token generated from timestamp, email, or regular PRNG | Predictable or guessable | Generate with a CSPRNG with sufficient entropy |
| Token too short | Higher probability of guessing within request limits | Use a large random space, e.g., 32 bytes |
| Storing plaintext tokens in database and logs | DB/log exposure grants immediate reset access | Store digests, redact raw tokens |
| Using `SHA256(password)` because tokens use SHA-256 | Weak passwords easily cracked offline | Use a dedicated salted/cost-tuned password KDF |
| Non-expiring or overly long-lived tokens | Widens the window of exploitation if leaked | Short TTL checked against server time |
| Reusable tokens | Replay, continued takeover after first reset | Consumed state and atomic updates |
| Two requests with the same token both succeed | Race condition, password overwritten | Conditional transaction and credential version |
| Consuming token on GET page load | Email scanners/prefetch invalidate the link | Consume only on password-change POST |
| Using `user_id` from request body as target account | Can change another account's password | Resolve user ID from the verified token record |
| Sharing one token between reset and email verification | Cross-feature authorization flaw | Bind explicit `purpose` and `audience` |
| Building reset URL from untrusted `Host` | Reset link poisoning, token theft | Use trusted origin from config/allowlist |
| Reset page loads third-party analytics/scripts | Token can leak via Referer/JS | `no-referrer`, restrict scripts, prevent XSS |
| Returning "Email not registered" on reset request | Account enumeration | Neutral response, rate limiting |
| Allowing reset requests to spam email/SMS | Harassment or DoS | Cooldowns, multi-signal rate limits |
| Reset deletes MFA or creates a full session | Bypasses account protections | Separate MFA/recovery flow, session management |
| Not revoking old tokens after password change | Old links can reset the password again | Revoke remaining tokens, version credentials |
| Updating token and password in separate transactions | Inconsistent state after errors | Atomic transaction and reliable post-commit handling |

## 18. Practice Scenario: Old Links and Two Concurrent Requests

**Context:** an application exposes `POST /reset-password` accepting `token`, `email`, and `new_password`. At issuance, the system builds the token as `str(time.time()) + email`, stores the raw token in the DB, and emails the URL. On reset, the server looks up the user by `email` from the body, checks the token in the table, and updates the password. The `used` field is only updated **after** writing the password hash. Meanwhile, the reset page loads analytics capable of reading the URL.

### Flaw Analysis

1. **Low entropy:** tokens based on time and email are predictable; they are not strong random values from a CSPRNG.
2. **Plaintext storage:** if the reset table or logs leak, the token can be used directly.
3. **Wrong account selection source:** client-supplied email is not a trusted source for selecting which account gets updated; the user ID must come from the token record.
4. **Consumption race:** two requests can both see `used=false` and update the password before the token status changes.
5. **Leakage via analytics:** URLs containing tokens can be sent to third parties by scripts or the `Referer` header.
6. **Missing bindings:** without TTL, purpose, and revocation policy, tokens remain valid too long or across unintended features.

### Remediation Design

**Step 1 — Issuance:** generate `secrets.token_urlsafe(32)`, store its digest, `user_id`, `purpose=password_reset`, expiration, and unused status. Construct the URL from the official origin and send it over a verified recovery channel. Return a neutral response to the reset request whether the account exists or not.

**Step 2 — Receipt:** the HTTPS reset page loads no third-party scripts, sets `Referrer-Policy: no-referrer`, and does not consume the token on GET. The user enters a new password and submits POST.

**Step 3 — Verify and write:** validate token/policy, compute digest, and look up the record with matching purpose and expiration. Compute a new password hash using Argon2id and a fresh salt, run a conditional transaction to **consume the token + update the exact user from the record**, and cancel other tokens. If two requests run concurrently, only one may commit successfully.

**Step 4 — Completion:** handle sessions per policy, preserve MFA unless a proper recovery workflow applies, send a security notice without secrets, and record controlled audit events.

### Questions to Ask the Development Team

- If email arrives slower than the TTL, can the user request a new token without enabling account enumeration or spam?
- If a browser or email security scanner opens the link before the user, will the token still be usable?
- If a token is stolen, how much time and how many attempts does an attacker have?
- If a user changes their password in an active session, can an old reset token still overwrite it?
- If the database commit succeeds but sending the notification email fails, does the system retry idempotently or try to revert the password? (Normally you should not roll back a committed password change merely because email delivery is slow.)

## 19. Checklist and Self-Check Questions

### Implementation Checklist

- [ ] Are tokens generated with a **CSPRNG**, high-entropy, and independent of identifiers/timestamps?
- [ ] Are tokens bound to a **server-side user ID**, **`password_reset` purpose**, expiration, and unused state?
- [ ] Does the database store only the **token digest/HMAC** with no plaintext, and are all logs/analytics/queues carrying secrets protected and restricted?
- [ ] Do tokens **expire** per the server clock and get **consumed once** via a conditional transaction?
- [ ] Are two concurrent requests with the same token prevented from **both changing the password**, with race and credential-version tests?
- [ ] Does GET page open leave the token unconsumed, while password change uses POST with appropriate CSRF/Origin protection?
- [ ] Do reset links use **HTTPS + trusted configured origin**, avoiding Host header poisoning and open redirects?
- [ ] Are `Referrer-Policy: no-referrer`, restricted third-party scripts/analytics, XSS defenses, and URL/log token redaction in place?
- [ ] Do reset requests return a **neutral response** without leaking account existence via body/status/headers/timing?
- [ ] Are cooldowns, rate limiting, email/SMS anti-harassment, and KDF resource limits in place?
- [ ] Do new password hashes use **Argon2id/scrypt/bcrypt/PBKDF2** with a **fresh salt and tuned parameters**, never plaintext?
- [ ] After reset, are other reset tokens invalidated, sessions/refresh tokens handled by risk, and MFA preserved without silent deletion?
- [ ] Do confirmation emails report only the event **without password or reset token**, and do audit logs exclude secrets?
- [ ] Are invalid, expired, revoked, or used tokens rejected with an appropriate non-enumerating response?
- [ ] If using JWTs, is there a **one-time/revocation** mechanism rather than relying solely on signature and `exp`?

### Self-Check Questions

1. Why is a reset token a **bearer credential** rather than just a URL parameter?
2. How many random bytes does `secrets.token_urlsafe(32)` draw? Why can SHA-256 store this token while SHA-256 directly should **not** store user passwords?
3. Why does a token record need `purpose=password_reset` and `user_id` on the server instead of trusting the email submitted in the password-change body?
4. How do TTL and `consumed_at` address two different threats?
5. Can two requests with the same token both succeed if code does "read unused token -> change password -> mark used"? What technique is required?
6. Why should GET on the reset page not consume the token, especially with email security scanners?
7. Which channels can leak a token placed in a query string, and how do you mitigate them?
8. How does reset link poisoning happen if an application builds URLs from the request's `Host` header?
9. Why does returning "This email is not registered" on `/forgot-password` help an attacker?
10. If a reset JWT has a valid signature and `exp`, does that guarantee **one-time use**?
11. After a reset, why must you review active sessions, other reset tokens, and MFA/passkeys?
12. Why does a successful reset not make a weak or reused password safe, even if the reset token was very hard to guess?

**Key takeaway:** reset tokens must be generated **strongly and randomly**, stored as a **one-way digest**, scoped by **account/purpose/expiration**, consumed **once via an atomic operation**, and protected throughout delivery, link opening, and POST submission. Authority to change a password via a token does not bypass storing the new password with a **salted and appropriately costed password KDF**. A secure reset workflow must also defend against account enumeration, spam, URL leakage, race conditions, session hijacking, and MFA recovery flaws.
