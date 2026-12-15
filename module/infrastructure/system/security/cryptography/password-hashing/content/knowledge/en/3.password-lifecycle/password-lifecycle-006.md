# Account Recovery Behavior in the Password Lifecycle

## 1. Account recovery is part of the authentication system

Users may forget passwords, lose authentication devices, lose access to email, or discover an account compromise. A service needs a sensible recovery path so legitimate users can regain access. Yet that very path can become **a way to bypass normal authentication controls** if designed too permissively.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, passwords must be stored using dedicated password hashing such as Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate salts and costs. The system **does not store and cannot resend the old password** to the user. When a user forgets their password, the right behavior is **verifying recovery authority and letting them set a new password**, not "decrypting the hash".

Account recovery has three cases that must be separated:

| Scenario | What does the user still have? | Typical action |
| --- | --- | --- |
| **Password change** | Currently signed in and able to reauthenticate | Verify current password or equivalent strong auth, then change to a new password |
| **Forgot password / password reset** | Does not remember password, yet still controls a verified recovery channel such as email | Send a time-limited recovery link/code, verify proof, then set a new password |
| **Lost authentication factors or lost recovery channel** | May have lost email, passkey, MFA app, and backup codes | Apply a dedicated identity recovery process, considering waiting periods and additional risk-based checks |

**Design principle:** recovery evidence must be sufficiently strong because anyone who passes this step can alter the account's login credentials. Recovery mechanisms must never disable MFA or identity checks merely because someone clicked "Forgot password".

## 2. Threat model of the recovery flow

Assume a service has verified emails, an account database, and a login UI. An attacker can invoke public APIs, send high volumes of requests, inspect responses, and try to intercept tokens sent to users.

| Attacker goal | Common exploitation | Core defense |
| --- | --- | --- |
| Find which emails have accounts | Compare error messages, HTTP codes, response times | Generic responses, consistent timing policy, and request limits |
| Harass or exhaust resources | Send thousands of recovery emails/SMS | Rate limits by IP/account/device, sending quotas, and monitoring |
| Guess reset codes | Short codes, sequential tokens, or weak RNG | High-entropy random tokens, attempt caps, short lifetimes |
| Capture tokens | Read email, logs, URLs, Referer, third-party scripts/pages | HTTPS, fixed host, strip sensitive logs, no third-party resources on token-handling pages |
| Reuse tokens | Reusable endpoints, unrevoked tokens | Single-use tokens, purpose binding, atomic consumption |
| Change password without authorization | Flawed token checks, IDOR, race conditions | Server-side token validation and transactional updates |
| Bypass MFA or hijack recovery channel | Email takeover, SIM swap, social engineering support | Separate MFA revocation/verification process, alerts, and extra checks |
| Abuse old sessions after password change | Existing sessions/tokens stay unrevoked | Session invalidation policy, refresh token revocation, session risk evaluation |

**Example:** a user enables MFA with a security key, yet "forgot password" only requires an email to auto-login and disable MFA. If the inbox is compromised, an attacker can take over the account without ever passing MFA. Therefore, **password reset** and **full account access recovery for MFA-protected accounts** are two separate security decisions.

## 3. Secure forgot-password flow from the user's perspective

A typical workflow has these states:

```mermaid
flowchart TD
    A["User selects Forgot password"] --> B["Enter email or identifier"]
    B --> C["System returns generic notice"]
    C --> D{"Matching account eligible to send?"}
    D -->|No| X["End without revealing account existence"]
    D -->|Yes| E["Generate single-use token, send to verified channel"]
    E --> F["User opens recovery link"]
    F --> G{"Token unexpired, right purpose, unused?"}
    G -->|No| H["Report invalid/expired link, invite new request"]
    G -->|Yes| I["Enter new password and confirm"]
    I --> J{"Meets password policy?"}
    J -->|No| I
    J -->|Yes| K["Hash new password, consume token in transaction"]
    K --> L["Handle sessions, send security notice"]
    L --> M["Require re-login per policy"]
```

Key UI considerations:

1. **Before sending email:** show a neutral notice, such as "If your details match an account, we will send recovery instructions." Never show "This email is not registered" on a public API.
2. **Inside the email:** state clearly that it is a password reset request, timestamp, expiration, how to ignore if unrequested, and a trusted support channel. Never include a new or old password in the email.
3. **On the password-setting page:** display clear password requirements, let password managers autofill/generate long passwords, and avoid forcing unfounded composition rules.
4. **After completion:** confirm the change, notify via verified channels, and instruct the user to log in again; never silently turn a password reset into full authenticated access.
5. **When a token is invalid or expired:** handle cleanly and allow requesting again while maintaining limits. Never display information about the account owner.

For sensitive systems, add risk verification or strong authentication steps; never force users to keep using an old password they have forgotten.

## 4. Reset token design

A reset token is a **bearer secret**: anyone holding a valid token can execute the permitted recovery action. Treat the token as a time-bounded authentication credential.

### Minimum requirements

- **Cryptographic randomness:** generated with a CSPRNG, e.g., 32 random bytes (256 bits of entropy); never derive tokens from timestamps, emails, IDs, or non-cryptographic `random`.
- **Unpredictability:** tokens must not be inferable from public data or prior tokens.
- **Single-use and short-lived:** set lifetimes suited to risk and UX, e.g., 15–30 minutes for email links; this is an illustrative range that must be tuned per service.
- **Strict binding:** the server records the account, purpose `password_reset`, creation/expiration timestamps, usage status, and credential version/issuance batch if needed.
- **Hashed storage:** store a hash of the token, never the raw token in databases or logs. When verifying, hash the user-supplied token and compare against the stored record.
- **Revocation:** when issuing a new token, optionally invalidate prior reset tokens for the same account; after successful use, prevent reuse.

A sufficiently long random token **is not like a human-chosen password**. Using SHA-256 to store a fingerprint of a 256-bit-entropy reset token is appropriate because attackers have no small, guessable candidate space like user passwords. **Passwords must still use properly configured Argon2id/scrypt/bcrypt/PBKDF2**, not raw SHA-256.

Python snippet illustrating token generation and hashing only:

```python
import hashlib
import secrets


def issue_reset_token() -> tuple[str, str]:
    # 32 bytes from CSPRNG; the email token is sent once.
    raw_token = secrets.token_urlsafe(32)
    return raw_token, digest_reset_token(raw_token)


def digest_reset_token(raw_token: str) -> str:
    # Domain-separation prefix avoids digest collisions across token types.
    payload = b"password-reset:v1:" + raw_token.encode("ascii")
    return hashlib.sha256(payload).hexdigest()
```

Only `token_digest` alongside `user_id`, `purpose`, `expires_at`, and `consumed_at` is stored in the database. The raw token is used solely to build the link sent to the verified email. A complete schema may include `created_at`, `requested_ip` processed per data-protection policy, and a unique constraint on `token_digest`.

### Protecting tokens in links

An illustrative link:

```text
https://accounts.example.test/reset-password?token=<random-token>
```

To avoid losing tokens through web infrastructure:

- Construct links only from a **statically configured origin**; never assemble hosts from untrusted `Host`/`X-Forwarded-Host` headers to prevent host header poisoning.
- Serve solely over HTTPS; protect related cookies/sessions with proper attributes.
- Never log full URLs containing tokens in access logs, analytics, error reports, application event histories, or monitoring systems.
- Set `Referrer-Policy: no-referrer` on the token-receiving page, load no third-party scripts/images/analytics, and never send tokens to other domains. Consider moving the token into short-lived processing state and removing it from the address bar.
- Never accept unconstrained redirect parameters pointing to attacker-controlled websites, avoiding open redirects in recovery flows.
- If the system sends short codes instead of high-entropy links, add strict attempt caps, brute-force defenses, and expiration policies; never apply 256-bit token security assumptions to six-digit codes.

## 5. Server-side processing steps

### 5.1. Requesting recovery delivery

Illustrative endpoint `POST /auth/password-reset/request`:

1. Receive the identifier and normalize per account policy. Never rely solely on user-supplied fields to choose the delivery destination; send only to a **registered and verified** channel.
2. Enforce quotas by IP, account, device, or anomaly signals; cap total emails sent to prevent harassment and protect infrastructure.
3. If eligible, generate a token and store the token **digest**, purpose, account, and expiration. Dispatch the link via a secure queue; handle delivery errors per service policy.
4. Return the exact same generic message for existing and non-existing accounts. Design so differences in HTTP status, payload shape, and response time cannot become an enumeration channel.

An appropriate response:

```json
{
  "message": "If an eligible account exists, recovery instructions will be sent."
}
```

Ensure rate limits do not inadvertently reveal which accounts exist—for example, by returning 429 only for valid emails or introducing noticeable delays only when an account is present.

### 5.2. Verifying the token and setting a new password

Illustrative endpoint `POST /auth/password-reset/complete` receives `token` and `new_password`. All checks must execute **server-side**, even if the UI pre-checked token validity earlier.

```text
1. Validate token format and new password policy.
2. Compute digest of the user-submitted token.
3. Begin transaction:
   a. Lock the token record matching the digest.
   b. Verify purpose = password_reset, unconsumed, unexpired.
   c. Derive user_id from the token record, NOT a client-supplied user_id.
   d. Compute new password_hash using dedicated password hashing.
   e. Update account password and record change timestamp.
   f. Mark token consumed / delete token; invalidate remaining reset tokens.
   g. Record required security event for post-commit session revocation.
4. Commit transaction; failures at any step must roll back.
5. Revoke sessions/refresh tokens per policy and confirm state.
6. Send password-change notification via verified channel.
```

**Atomic locking and token consumption** prevents two concurrent requests from using the same token to set two different passwords. In distributed systems, ensure post-commit session revocation and event emission cannot lose events, using a transactional outbox or equivalent reliable mechanism.

Python hashing snippet:

```python
from argon2 import PasswordHasher

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB; must be benchmarked on real infrastructure
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def hash_new_password(new_password: str) -> str:
    # Generates a fresh random salt and embeds parameters with the hash.
    return password_hasher.hash(new_password)
```

These parameters are **illustrative only**. Select your configuration after measuring latency, RAM usage, concurrent load, supported password lengths, and applicable security guidance. Never roll your own password hashing algorithm or log new passwords.

### 5.3. Handling sessions and other authentication factors

Password reset typically needs to **revoke active sessions**—at a minimum suspicious ones—and revoke refresh tokens to reduce the risk of attackers retaining access. Depending on the risk model, systems may force re-login across all devices and require MFA.

Password reset **does not automatically disable or change MFA/passkeys**. If a user has lost their MFA method, they must go through a dedicated MFA recovery process with matching assurance. Never auto-login users after reset if doing so bypasses MFA, device binding, or standard session-issuance checks.

## 6. Contact-channel recovery and lost MFA

When users lose both their inbox and their MFA device, the security question becomes harder: **what evidence lets the system trust that the person requesting recovery is the account owner?**

| Option | Benefit | Risks and caveats |
| --- | --- | --- |
| Previously verified recovery email | Familiar, easy to use | Depends on inbox security; an email attacker can receive reset links |
| Single-use recovery codes | Works even if phone/MFA device is lost | Must be CSPRNG-generated, stored safely, invalidated after use; guide users to store offline |
| Registered backup MFA method | Reduces account lockout risk | Enrolling or removing MFA must be protected; re-verify when adding devices |
| Support workflow with identity verification | Needed for exceptional cases | Vulnerable to social engineering; needs evidence policy, privilege bounds, audits, and review |
| Phone number / SMS | Can serve as fallback on some services | SIM swap, porting, and phishing risks; unsuitable as sole factor in high-risk contexts |
| Knowledge questions like "first pet's name" | Easy to implement | Answers are often guessable or discoverable online; **should not be used as standalone recovery proof** |

Long, random, single-use recovery codes must be protected like secrets. For short codes with a small search space, storing only a fast hash is insufficient against offline guessing if the database leaks; design storage and attempt limits accordingly. Never allow one backup code to be reused indefinitely.

For high-value accounts (administrative, financial, sensitive data), changing a recovery email, removing MFA, or adding a new passkey may require **additional strong authentication**, time delays, alerts to prior channels, or multi-step review. Waiting periods alone do not prove account ownership; they only create a window for detection and response.

### When a user reports "my account has been compromised"

If a user believes an attacker took over their email or login session, simply sending a reset link to that email can inadvertently **hand recovery control to the attacker**. Support workflows should include risk locking, independent verification, revoking related sessions, reviewing recent email/MFA changes, and evaluating takeover signs before permitting recovery-method updates.

When changing email or MFA methods, notify older trusted channels without exposing secrets, and provide an emergency response path if the change was unauthorized.

## 7. Distinguishing recovery, password change, and hash upgrade

All three operations can produce a new `password_hash`, yet **authorization conditions differ**:

| Action | Input proof | How hash is updated | Key concerns |
| --- | --- | --- | --- |
| Password change while logged in | Valid session and proper reauth, usually current password or strong factor | Hash new password with Argon2id/scrypt/bcrypt/PBKDF2 per policy | CSRF, stolen sessions, sensitive action verification |
| Forgot password | Single-use, unexpired recovery token sent to verified channel | Hash new password with a fresh salt | Forged, reused, leaked tokens or cross-account access |
| Hash upgrade | User successfully verified current password | Rehash *the exact verified password* with new config | Cannot derive password from old hash for bulk rehashing |

The new hash replaces the old one; never retain plaintext or decryptable ciphertext "for forgot-password support". Never reset passwords to a default string, send a shared "temporary password", or let support view or set static passwords without secure constraints.

If a product uses Argon2id, login verification checks using the parameters stored with the old hash, and can then generate a new hash if the current config is stronger. This process is independent of **account recovery**; never trigger reset emails merely because a hash needs upgrading.

## 8. Security properties to test

Development and QA teams can use the table below when designing, testing, and reviewing recovery flows:

| Test case | Expected result |
| --- | --- |
| Recovery requests for existing and non-existing emails | Neutral response content and structure, not leaking account existence |
| Flooding requests against one account/IP | Throttling and monitoring active; cannot trigger email/SMS storms |
| Token altered by one character or replaced with guessable string | Rejected, password unchanged |
| Expired, already-used, or revoked token | Rejected even if the link remains open in a browser |
| Two concurrent requests using the same token | At most one request succeeds, password state remains consistent |
| Tampering `user_id` on reset completion request | Server derives account from token, never modifies the wrong account |
| Token appearing in Referer, logs, or third-party resources | No secret leaks through these channels |
| New password fails policy or hashing fails | Token is not consumed / no half-baked password state |
| Password reset succeeds while old sessions exist | Sessions and refresh tokens handled per published policy |
| Password reset for MFA-enabled account | Login flow still requires MFA; MFA is not auto-disabled |
| Attacker has read access to recovery email | Channel takeover assessed; high-risk support path requires independent verification |
| Account using legacy hash | Reset creates a new hash under current algorithm/policy, never keeps weak hash |

### Operational observability

Useful signals: reset request volume over time/IP/account, email delivery success rate, invalid/expired token rate, completed reset count, anomalous post-reset logins, and MFA-loss support tickets. Logs should use event codes and pseudonymized identifiers per data-protection policy; **never log raw tokens, passwords, or full reset URLs**. Alert on abnormal reset spikes without exposing signals that aid account enumeration.

## 9. Design analysis example

A learning platform has 30,000 users. One user reports forgetting their password; they still have email access but lost the phone generating MFA codes.

Flawed proposal: send an email link, let them change the password, log them in immediately, and automatically disable MFA. This design turns email into a single factor capable of bypassing all MFA protections. If the email is compromised, the user's learning account, personal data, or administrative privileges can be lost.

Better proposal:

1. Send a random, single-use, short-lived reset link to the verified email; keep request rate limits and account-existence neutrality.
2. Allow setting a new password and store it with proper password hashing; atomically consume the token, revoke/evaluate sessions per policy, and send a change notice.
3. On next login, **still require MFA**. The user can use a backup MFA method or an unused recovery code.
4. If all MFA methods are lost, route to a dedicated MFA recovery workflow with independent verification; using email to reset a password does not automatically permit removing MFA.
5. If signs point to email or account compromise, trigger an incident workflow with independent verification and review of recent sensitive changes.

### Self-check questions

1. Why must the backend send recovery links only to a verified address rather than any address passed by the API caller?
2. How do a 256-bit random reset token and a user password differ in how their hashes are stored?
3. What happens if two requests concurrently redeem an unexpired reset token without atomic locking/consumption?
4. Is resetting a password via email sufficient proof to disable MFA? Why or why not?
5. If access logs record URLs containing tokens, what is the risk even when the database stores only digests?
6. When a user merely forgets their password, why does the system not need to retrieve the original password from its hash?

**Takeaway:** account recovery is an entry path into the authentication system and must be protected as strictly as login. Recovery tokens must be unpredictable, time-bounded, single-use, and never leaked; new passwords must use dedicated hashing with appropriate salts and costs; MFA, sessions, and support channels require independent, consistent policies aligned with account risk.

### References

- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — neutral responses, recovery tokens, password changes, and sessions.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — password hashing algorithms, salts, and cost.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — reauthentication and protecting sensitive actions.
