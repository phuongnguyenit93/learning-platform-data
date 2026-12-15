# Password Reset Flow: Designing a Secure Password Reset Flow

A system can store passwords properly using **Argon2id**, scrypt, bcrypt, or PBKDF2 with a per-password salt and appropriate cost parameters, yet still suffer account takeover if the **password reset flow** is not protected. An attacker does not necessarily need to guess the current password when they can exploit a reset link that is predictable, reusable, overly long-lived, or leaked through logs.

Password reset is an **access recovery path** for someone who no longer knows the old password. Therefore, it must be treated as a sensitive authentication mechanism, not merely "send an email and update the `password` column." This flow must control who is allowed to reset the password, what privileges the token grants, how long the token lives, what one-time use means, how the new password is stored, and how existing login sessions are handled.

The goal of this lesson is to build a complete workflow, from the moment a user selects **Forgot password** to successfully switching to a new password verifier, while reducing the risk of **account enumeration**, token leakage, token replay, race conditions between concurrent requests, offline guessing attacks, and session hijacking.

## 1. Distinguishing "Change Password" and "Reset Password"

Both operations may end with a new password hash, but their **initial authentication mechanisms differ**:

| Criterion | Change password | Reset password |
| --- | --- | --- |
| User state | Typically has a valid active session | May be logged out, has forgotten the password |
| Evidence to verify | Valid session; may require the old password or re-authentication based on risk level | Recovery token or a protected alternative identity verification workflow |
| New secret | Password chosen by the user | Password chosen by the user |
| Storage method | Dedicated password hash with a fresh salt | **Same password hashing standard** with a fresh salt |
| Impact on sessions | Per product security policy | Typically requires revoking or invalidating old sessions |
| Primary risks | Session hijacking, missing re-authentication | Token leakage, email takeover, token replay, enumeration |

**Do not require the old password in a reset flow** when the reason for recovery is that the user does not remember their password. Instead, the recovery proof must be strong enough. Conversely, if a user with an active login session wants to change their password, do not automatically redirect them to a weaker recovery flow just to bypass re-authentication.

In particular, **resetting a password does not automatically reset MFA**. Losing an MFA device or having an email account compromised requires separate recovery workflows with appropriate assurance levels; do not automatically disable MFA merely because someone possesses a password reset token.

## 2. Threat Model for Password Reset

Before writing the API, determine what an adversary can do and which defensive layer must stop them.

| Adversary capability | Scenario | Primary defense |
| --- | --- | --- |
| Sending "forgot password" requests for many identifiers | Probing which emails have accounts | Identical public response, timing difference control, rate limiting |
| Repeatedly sending reset requests for someone else | Flooding the mailbox, causing disruption | Request rate limits, abuse prevention, avoiding unwarranted account lockouts |
| Trying to guess tokens | Generating random links to find a valid token | CSPRNG-generated token, high entropy, TTL, limited attempts |
| Reading logs, analytics, or browsing history | Extracting the token from the URL or request body | Strip tokens from logs/referrer/third-party analytics, protect the reset page |
| Stealing the database | Reading active tokens or password verifiers | Store only the **reset token digest**, hash passwords with a slow KDF |
| Reusing an already completed link | Replaying the token to change the password again | One-time-use token, atomic consumption inside a transaction |
| Racing two requests with the same token | Both requests pass the check before being marked used | Row locking / atomic conditional update, only one transaction succeeds |
| Compromising email access | Receiving and using the recovery link | Protect email accounts, MFA, and higher-assurance recovery flows when appropriate |
| Holding onto a stolen old session | Continuing access after the victim resets their password | Revoke refresh tokens and old sessions, enforce session-version/epoch |

**A reset token is a bearer credential**: any party holding a valid token can perform the action it authorizes. Therefore, do not store or send tokens like ordinary diagnostic data. If a token is exposed, you can no longer rely solely on "an unguessable link" to protect the account.

## 3. Standard Flow from Request to Completion

A common flow has two endpoints or two logical phases:

1. **Recovery request:** the user submits an identifier such as an email to `POST /password-resets/request`.
2. **Abuse checks and account lookup:** the service canonicalizes the identifier using registration rules, enforces rate limits, and looks up the account without **confirming its existence externally**.
3. **Token issuance:** if an eligible account exists for that workflow, generate a token with a CSPRNG; store the **token digest**, bound to the exact account, reset purpose, expiration time, and status.
4. **Deliver the link over a registered recovery channel:** send to the stored, policy-verified address—never send to a new address supplied by an unauthenticated request.
5. **Open the reset page:** the browser opens the HTTPS link. The GET step only renders the UI and **does not consume the token** or change the password.
6. **User submits the new password:** verify the token is still valid, enforce password policy, screen against breached passwords if required, and compute a **new password hash** using an appropriate KDF with a fresh salt.
7. **Atomic write of changes:** within a single transaction, confirm the token is unexpired/unused/unrevoked, update the verifier, and **mark the token as used**; invalidate other reset tokens if applicable.
8. **Post-reset security actions:** revoke old sessions/refresh tokens per policy, send a security notification to the account owner, and require logging in again and completing MFA when needed.

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web / API
    participant D as Database
    participant M as Mail service
    U->>W: POST reset request with email
    W->>W: Rate limit and canonicalize identifier
    W->>D: Look up account
    alt Eligible account exists
        W->>W: CSPRNG generates reset token
        W->>D: Store token digest + TTL + user_id
        W->>M: Send link to registered email
    end
    W-->>U: Generic response, no account disclosure
    U->>W: GET reset page via link
    W-->>U: Render form, do not consume token
    U->>W: POST token + new password
    W->>W: Check policy, compute Argon2id hash
    W->>D: Transaction lock/consume token + update hash
    D-->>W: Success or invalid token
    W->>W: Revoke sessions per policy
    W-->>U: Return result and login instructions
    W->>M: Send security notice without token
```

The diagram only describes a **logical flow**. In deployments with email queues, multiple replicas, or separate session stores, sending and revocation must be coordinated with transactions, an outbox, idempotency, and monitoring to avoid half-completed states.

## 4. Responding to Reset Requests Without Disclosing Accounts

When an email with an account and an email without an account receive different responses, the API can become an **account enumeration** oracle.

**Generic message template:**

> If the information matches an account, we will send password reset instructions through your registered channel.

Return the same type of public response whether the account exists or not; do not send `user_id`, lock status, MFA method, password hash type, or specific recovery address to an unauthenticated caller.

```json
{
  "code": "RESET_REQUEST_RECEIVED",
  "message": "If the information matches an account, we will send recovery instructions.",
  "request_id": "req_example_31"
}
```

**Having the same message is not enough.** If a real email takes 300 ms due to database writes and sending email while a nonexistent email returns immediately in 3 ms, an adversary can still detect the difference by sampling statistically. Use queues, structurally similar processing, traffic limits, and timing tests to **reduce exploitable differences**. Do not claim that you can guarantee every response will always take the exact same time over a distributed network.

### Preventing Reset Requests from Becoming a Spam Tool

- Rate limit requests by source, canonicalized identifier, and risk signals; account for multiple legitimate users sharing an IP.
- You can enforce a cooldown between emails for the same account, but **do not make the HTTP response noticeably different** between existing and nonexistent accounts.
- Do not permanently lock an account simply because someone else repeatedly sends reset requests.
- Do not send links to an email supplied by the requester instead of the account's verified address.
- Set global caps and queueing mechanisms when the mail provider is unavailable.
- Monitor costs and abnormal request rates without placing email addresses or tokens in public logs.

## 5. Reset Tokens Must Be Random, Short-Lived, and Single-Purpose

A password reset token **is not a user password**. It is generated by the server, has high entropy, and is used to prove authorization to perform **one specific recovery action**.

Core requirements:

| Property | Rule | Why it matters |
| --- | --- | --- |
| Randomness source | CSPRNG such as `secrets.token_bytes()` | Prevents guessing and predicting tokens |
| Entropy | For example, **32 random bytes (256 bits)** | Infeasible to brute-force within a short window |
| Scope | Password reset only, bound to one `user_id` | Cannot be used as a general access token |
| Expiration | Limited TTL, e.g., **15–30 minutes** per policy | Shrinks the window during which a leaked token remains useful |
| One-time use | Only one transaction may successfully mark it used | Prevents replay and race conditions |
| Storage | Store the **SHA-256 digest of the random token**, not the plaintext token | If the token database is read, active links are not immediately exposed |
| Delivery channel | Fixed configured HTTPS URL, via a verified recovery channel | Prevents tokens from being sent to the wrong place or over insecure paths |
| Lifecycle | Delete/expire/revoke after use or upon replacement per policy | Narrows the token exposure surface |

A TTL of **15–30 minutes is a design example**, not a mandatory rule for every environment. Choose the lifetime based on risk level, delivery channel reliability, user recovery ability, and organizational policy.

### Why Can SHA-256 Be Used to Store Reset Token Digests?

Here the value being stored is a **256-bit random token generated by a CSPRNG**, not a human-chosen password. An attacker who only obtains the SHA-256 digest of a random token cannot practically search the entire space; therefore, **SHA-256 is suitable for indexing and matching high-entropy tokens**.

Meanwhile, a user's password might be `123456` or another easily guessed string; storing `SHA256(password)` lets an adversary guess very quickly if the database leaks. **The new password must be stored using Argon2id/scrypt/bcrypt/PBKDF2 with a salt and appropriate cost**, completely independent of the reset token digest.

**Do not use a self-contained JWT as a reset token without replay-control state.** A validly signed, unexpired JWT can still be used multiple times unless there is state tracking one-time use, revocation, and purpose verification. An opaque random token backed by a server-side record is usually simpler for this problem.

## 6. Python: Generating Tokens and Storing Digests Without Plaintext

The following example uses only the **Python standard library** and does not send emails or write to a database. It illustrates how to generate a token, encode it as unpadded Base64url, compute its digest, and decode it with canonical validation.

```python
import base64
import binascii
import hashlib
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

TOKEN_BYTES = 32
TOKEN_CHARS = 43  # 32 bytes -> 43 unpadded Base64url characters
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
RESET_TTL = timedelta(minutes=20)  # Policy example, not fixed


@dataclass(frozen=True)
class NewResetToken:
    # Only use token_text for sending the link; do not write to logs or DB.
    token_text: str = field(repr=False)
    token_digest: bytes = field(repr=False)
    expires_at: datetime


def new_reset_token() -> NewResetToken:
    raw = secrets.token_bytes(TOKEN_BYTES)
    token_text = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    token_digest = hashlib.sha256(raw).digest()
    return NewResetToken(
        token_text=token_text,
        token_digest=token_digest,
        expires_at=datetime.now(timezone.utc) + RESET_TTL,
    )


def digest_presented_token(token_text: str) -> bytes:
    if not isinstance(token_text, str):
        raise ValueError("Reset token must be a string")
    if not TOKEN_PATTERN.fullmatch(token_text):
        raise ValueError("Invalid reset token format")

    # Unpadded Base64url; reject whitespace or '=' padding.
    padded = token_text + "=" * ((-len(token_text)) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
    except (binascii.Error, ValueError, UnicodeError) as exc:
        raise ValueError("Invalid reset token encoding") from exc

    if len(raw) != TOKEN_BYTES:
        raise ValueError("Invalid reset token length")

    # Prevent non-canonical strings from decoding to the same token.
    canonical = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    if canonical != token_text:
        raise ValueError("Non-canonical reset token")

    return hashlib.sha256(raw).digest()


issued = new_reset_token()
assert len(issued.token_text) == TOKEN_CHARS
assert digest_presented_token(issued.token_text) == issued.token_digest
assert issued.expires_at > datetime.now(timezone.utc)
```

**Integration guidance:** when a valid account exists, store `token_digest` as binary bytes, `user_id`, `expires_at`, and used/revoked state. Only use `token_text` to construct the URL sent via email; do not output it in API responses, logs, traces, product analytics, or the database. `NewResetToken` holds temporary in-process memory values; `repr=False` helps prevent accidental printing via `repr`, **not a security boundary against RAM inspection**.

For a production system, you must explicitly handle UTC time, token generation errors, issuance transactions, asynchronous email delivery, and policies on how many active tokens an account may have. Do not run this script as a complete reset service; it only demonstrates token generation and representation.

## 7. Storing and Managing Token State in the Database

A logical schema can include a `password_reset_tokens` table:

```sql
CREATE TABLE password_reset_tokens (
    id             BIGINT PRIMARY KEY,
    user_id        BIGINT NOT NULL,
    token_digest   BYTEA NOT NULL UNIQUE,
    created_at     TIMESTAMPTZ NOT NULL,
    expires_at     TIMESTAMPTZ NOT NULL,
    used_at        TIMESTAMPTZ NULL,
    revoked_at     TIMESTAMPTZ NULL
);
```

This is a **structural example using PostgreSQL syntax**, not a migration meant to run verbatim on every database. The application also needs foreign keys, an indexing strategy, cleanup, an ID generator, and appropriate access controls. Do not create a `token_plaintext` column "for easier debugging."

The stored fields answer:

- **Whose token is it?** `user_id` identifies the account permitted to reset.
- **What is it for?** if the system uses multiple token types, include a `purpose` column or separate tables so an email verification token cannot be used as a reset token.
- **Is it still valid?** `expires_at > current_time`, checked against a consistent server/DB clock.
- **Has it been used?** `used_at IS NULL`.
- **Has it been revoked?** `revoked_at IS NULL`.

Digests of randomly generated tokens should almost never collide; a `UNIQUE` constraint is still useful for data integrity. Used and expired records can be purged per retention and audit policies; do not let the table grow unbounded.

### Should Previous Tokens Be Revoked Before Issuing a New One?

A common policy is to **keep only one active reset request per account**: when issuing a new link, revoke previous links. This policy reduces the number of active bearer tokens, but you must consider UX when emails arrive out of order or users submit multiple requests.

What matters is that **the rule is explicit and atomic**. Do not let two concurrent email sends create a state where the system assumes only one token exists while multiple tokens are actually valid unexpectedly.

## 8. Sending Recovery Links Without Leaking Tokens

The link typically has the form:

```text
https://accounts.example.org/reset-password?token=<random-opaque-token>
```

In production, **the domain and route are statically configured in the email-sending system**. Do not build URLs from the `Host` header, `X-Forwarded-Host`, or any host value controlled by an unauthenticated request; otherwise, an adversary can exploit *host header injection* to generate recovery emails pointing to their own domain.

### Protecting the Link and the Reset Page

1. **HTTPS is mandatory** on the official domain; never send tokens over HTTP.
2. Do not place tokens in external service URLs, arbitrary redirects, or marketing tracking parameters.
3. **Do not load third-party scripts/images/analytics** on pages carrying a reset token unless strictly protected; URLs can leak through referrers, telemetry, or session replay tools.
4. Set `Referrer-Policy: no-referrer` (or an appropriate equivalent policy), a strict CSP, and related security headers.
5. **Filter tokens out of access logs, CDN logs, proxy traces, error trackers, and APM**; URLs with query strings are sometimes recorded verbatim in observability systems.
6. Do not send the reset token to frontend analytics or let the token become part of a `page_view` event.
7. After extracting the token for the POST submission, consider **removing the token from the address bar and navigation history** according to your application architecture; avoid putting tokens into persistent storage like localStorage.
8. Do not add links or redirects that could carry the token across to another domain.

These are **leak-reduction** measures; nothing makes a URL containing a bearer token safe as public data. Another pattern passes the token via a URL fragment to a tightly controlled client-side application and then submits it via POST; fragments are not sent to the server in the initial HTTP request, but risks still remain in JavaScript, browser extensions, and telemetry. Choose that architecture only after threat modeling and testing.

### Opening the Page via GET Must Not Mutate State

Email security systems, browsers, or anti-phishing software may **automatically open and scan links** before the user clicks. If the server treats `GET /reset-password?token=...` as "using the token," the user may receive an already-expired link before they can enter a new password.

**GET should only render the form or perform minimal read-only checks per design; the password change action must happen only on POST with the new password and valid token verification.** Even when the UI displays "invalid link," avoid triggering a side effect that turns an unused link into a used one.

## 9. Verifying the Token and Replacing the Password Hash Atomically

A common mistake:

```text
1. SELECT token -> looks unused.
2. Request A and Request B both pass step 1.
3. Both update the password as they choose.
4. Only afterward is the token marked used.
```

This is a **race condition**: checking that a token is unused and consuming it must occur inside one atomic unit. If two requests use the same token, **only one request may change the password**.

### Recommended Operational Order

1. Receive the token and new password over an HTTPS request, check overall size and format, and do not log the request body.
2. Decode the token and compute its digest as in `digest_presented_token()`; validate format before hitting the database.
3. Enforce the new password policy: length/Unicode rules, breached password blocklist, and reuse policy if the system supports appropriate checks.
4. Compute the **new Argon2id hash with a random salt** outside any long-held lock transaction, if needed, to avoid holding database locks during expensive KDF computation. Handle the password only within a protected scope.
5. Open a transaction; locate the token by digest and lock the row, or use an atomic conditional update statement. Verify the token is unused, unrevoked, unexpired, and bound to the right account.
6. Within the **same transaction**, mark the token used and update the password verifier. If any step fails, roll back so a token is never consumed without updating the password.
7. Revoke other reset tokens and update related session state per policy. Off-database side effects such as clearing Redis sessions or sending emails need post-commit consistency mechanisms.
8. Only after the commit succeeds should you return "Password reset successful."

**A new hash computed before the transaction does not mean the password has been changed.** If the token expired or was used before the transaction started, discard that hash, reject the request, and do not update the account.

### SQL Pseudocode with Row Locking

```sql
BEGIN;

-- Fetch the single token by digest; lock the row so two requests
-- using the same token cannot pass the check simultaneously.
SELECT id, user_id, expires_at, used_at, revoked_at
FROM password_reset_tokens
WHERE token_digest = :token_digest
FOR UPDATE;

-- In the application layer, if not found or:
-- expires_at <= CURRENT_TIMESTAMP
-- OR used_at IS NOT NULL OR revoked_at IS NOT NULL
-- => ROLLBACK, do not change the password.

-- Only when the token is valid per policy:
UPDATE users
SET password_hash = :new_argon2id_hash,
    credentials_updated_at = CURRENT_TIMESTAMP,
    session_version = session_version + 1
WHERE id = :user_id;

-- Verify UPDATE users affected exactly 1 row; otherwise ROLLBACK.
UPDATE password_reset_tokens
SET used_at = CURRENT_TIMESTAMP
WHERE id = :token_id AND used_at IS NULL;

-- Revoke other still-active reset tokens for the same account.
UPDATE password_reset_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND used_at IS NULL
  AND revoked_at IS NULL;

COMMIT;
```

This is **SQL pseudocode to explain the transaction**, not a sequence of statements to run verbatim: branching checks and rollback live in the application layer; `users.session_version` is an illustrative field that must be properly designed in practice. Row locking, time consistency, update ordering, and affected row counts must be tested against your actual database. If using a database other than PostgreSQL, syntax and locking behavior may differ.

In particular, **knowing `:token_digest` alone is sufficient to identify `user_id`**—never accept a `user_id` sent by the client to arbitrarily change another account's password. The binding between token and account must be server-managed. In multi-service or multi-database environments, do not assume a transaction in one place automatically revokes all sessions elsewhere.

## 10. Password Hashing After a Valid Token: Do Not Introduce a New Vulnerability

Once the request is authorized to proceed, the new password must follow the **same or newer standard** as registration:

- Check that the password is not overly common or breached per policy.
- Use consistent Unicode/UTF-8 rules and reasonable input size limits; do not silently `trim` or truncate.
- Let the password hashing library generate a **fresh random salt**; never use the reset token or email as the salt.
- Use **Argon2id** when suitable for new systems, or scrypt, bcrypt, or PBKDF2 according to compatibility requirements, standards, and benchmarks.
- Store the verifier format containing the algorithm, salt, cost parameters, and policy version if needed.
- Never store plaintext passwords, never send the new password in a "reset successful" email, and never generate predictable temporary passwords to email.

Python example using `argon2-cffi`:

```python
from argon2 import PasswordHasher, Type

MAX_PASSWORD_BYTES = 1024

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB, example for benchmarking
    time_cost=3,
    parallelism=1,
)


def hash_new_password(new_password: str) -> str:
    if not isinstance(new_password, str):
        raise ValueError("Password must be a Unicode string")

    # Example: raw UTF-8 policy; production must combine
    # length policies and common/breached password checks.
    raw = new_password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds byte limit")

    # PasswordHasher automatically generates a salt on every hash() call.
    return hasher.hash(new_password)


first_hash = hash_new_password("Example passphrase being replaced")
second_hash = hash_new_password("Example passphrase being replaced")
assert first_hash != second_hash
```

**Values of 64 MiB and three iterations are only an illustrative configuration**; they are not optimal parameters or a compliance guarantee for every platform. When many users reset passwords concurrently, new hash operations can spike CPU/RAM load. Benchmark p95/p99 and enforce capacity limits rather than lowering cost per request under overload.

If the old record used bcrypt or PBKDF2, a valid reset flow can compute a **new Argon2id hash directly from the new password** without knowing the old password. This is an opportunity to migrate algorithms, provided **reset authorization** is fully verified before committing.

## 11. After Reset: Session Revocation and Security Notification

A new password does not guarantee an attacker has been kicked out if they still hold an **old access token or refresh token**.

After a successful reset, define and enforce:

1. **Invalidate old sessions per policy**, especially sessions on untrusted devices.
2. **Revoke refresh tokens** and other related recovery tokens as needed.
3. **Increment `session_version` or `credentials_epoch`** if the architecture uses that mechanism, and ensure every sensitive API actually checks the version when receiving a token.
4. For unexpired self-contained access tokens, you may need a denylist, token versioning, short lifetimes, or server-side checks; **merely incrementing a database column that no service checks will not revoke tokens**.
5. Send a **security notification** over a registered channel, without including the new password or reset token.
6. Require the user to log in again through the normal flow and complete MFA when required by policy, rather than automatically issuing a full session solely because a reset token was used.

### Post-Reset Notification Content

Example:

> The password for your account has been reset. If you did not perform this action, please contact support through our official channel to secure your account.

Do not attach the **just-used reset link**; do not include the new password or other secrets in the email. The notice may include an appropriate timestamp/event, while avoiding excessive personal data or device details.

### What If the Email Account Is Compromised?

If an adversary already controls the recovery email, they can intercept a valid reset link. For privileged or high-risk accounts, email alone may not meet assurance requirements; consider multi-factor recovery mechanisms, trusted devices, or controlled identity verification processes.

**Do not automatically remove MFA configurations when a password reset succeeds.** MFA recovery is a separate security workflow, as MFA may be the last barrier preventing an attacker who compromised the email account from taking over the account.

## 12. Invalid, Expired, or Already Used Tokens

The user experience should be clear without disclosing account information:

| Situation | Correct action | Example public message |
| --- | --- | --- |
| Malformed token | Reject before expensive queries | "The reset link is invalid or has expired." |
| Digest not found | Do not allow reset | **Same generic message** |
| Token TTL expired | Do not allow reset; instruct user to request a new link | **Same generic message** |
| Token already used or revoked | Do not allow reuse | **Same generic message** |
| New password fails policy | Do not consume token; allow fixing input while token remains valid | State public requirement, e.g., "Please choose a different password that has not been compromised." |
| Database or hashing service failure | Do not conclude token/password validity; do not report success | "Unable to complete at this time. Please try again later." |
| Password written and token marked committed | Token becomes invalid by design | "Password has been reset. Please log in again." |

Avoid specific responses like "Token is valid, but the account is disabled" to an unauthenticated caller if that leaks status. For configuration errors or database connectivity issues, do not falsely claim the token is invalid; operations teams must distinguish **verification mismatch errors** from **service inability to verify**.

### Valid Token, but User Submits a Policy-Failing New Password

Do not consume the token merely because the user entered a new password that is too common or fails minimum requirements. Allow the user to edit their input while the token remains valid, while still enforcing **attempt limits and processing load limits**.

**An important exception:** if risk policy considers the token compromised or detects severe abuse, the system may proactively revoke the token instead of allowing retries. This is a security control decision, not the default behavior after ordinary validation errors.

## 13. Implementation Pitfalls and How to Avoid Them

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Using predictable tokens such as timestamp + user ID | Adversaries can forge or guess links | Generate with a CSPRNG with sufficient entropy |
| Storing plaintext tokens in the DB | A DB leak immediately exposes active links | Store the SHA-256 digest of a high-entropy token |
| Using SHA-256 directly to store the new password | Easy to guess offline if hashes leak | Use Argon2id/scrypt/bcrypt/PBKDF2 with salt and cost |
| Tokens with no expiration or overly long lifetimes | Leaked links in history/email remain usable for too long | Bounded TTL, controlled issuance and revocation |
| Reading token and updating password in two separate transactions | Two requests can use the same token | Consume token and update verifier in one atomic transaction |
| Marking token used on GET page open | Email scanners auto-open links and lock out the user | GET only renders; POST performs the state change |
| Returning "No such account" on the request form | Account enumeration | Use a generic response and measure timing |
| Building URLs from `Host` or client-supplied headers | Host header injection sending links to a malicious domain | Statically configured trusted base URL |
| Logging URLs containing tokens in access logs/analytics | Anyone with log access can steal bearer tokens | Redact tokens, restrict third parties on the reset page |
| Sending tokens/new passwords to an attacker-supplied address | Transfers reset authority to an outsider | Only use recovery channels bound/verified per policy |
| Completing reset without invalidating old sessions | Attacker keeps old tokens and retains access | Revoke sessions, refresh tokens, enforce session version |
| Password reset also bypassing MFA | Email compromise suffices to take over the entire account | Keep MFA or require equivalent-assurance recovery |
| Allowing reset when mail provider fails and claiming sent | User receives false confirmation and no link | Monitor delivery queue and handle retries/recovery by design |
| Verifying token then doing long work outside transaction without rechecking | Token may expire/be used before commit | Re-check with lock or atomic condition at write time |
| Writing passwords into a queue for async hashing | Creates a new plaintext password store | Hash within a protected processing scope; avoid persistent plaintext |

## 14. End-to-End Testing Plan

### Functional and Security Test Matrix

| Test case | Expectation |
| --- | --- |
| Email with account vs. email without account requests reset | Same public response, no account disclosure via status or explicit body |
| Sending many requests in a short period | Rate limiting and email throttling, no unwarranted account lockouts |
| 32-byte random token | Canonical encode/decode; digest stored, raw token not stored |
| Nonexistent, malformed, expired, or used token | Password not updated; generic message |
| Link fetched via GET by an email scanning bot | Token not consumed, password not updated |
| POST valid token + policy-compliant password | New password verifier with fresh salt, token consumed |
| POST valid token + breached/invalid password | Verifier not updated; token typically remains valid until TTL |
| Using the same token twice consecutively | Only the first attempt succeeds; the second is rejected |
| Two concurrent requests using the same token | Only **one** transaction commits successfully |
| DB failure between password update and token consumption | Rollback; no half-completed state |
| Token issued for user A, request sends user B | Cannot modify user B; server uses the `user_id` bound to the token |
| Link with query token passing through analytics/CDN | Token does not appear in logs or third-party referrers |
| Tampering with `Host` in forgot-password request | Reset email still uses the trusted static domain |
| After reset, trying old access/refresh tokens | Invalidated per the deployed session policy |
| User with mandatory MFA | Password reset does not automatically disable MFA |
| Mail provider down or slow | No account disclosure; queue/retry handling and monitoring work |
| Two replicas handling resets concurrently | Consistent token/session state, no reuse |
| Unicode and long passwords | Same encoding rules as registration; no silent truncation |

### Testing Timing and Metadata Leakage

Measure multiple request samples for identifiers **with and without accounts** to compare HTTP status, body, headers, cookies, response times, and rate-limiting behavior. Do not merely change the wording; inspect the entire execution path.

For reset links, check access logs, reverse proxies, CDNs, session replay, APM, referrers, error pages, and the email pipeline to confirm **tokens do not inadvertently enter data-collection systems**. Use only synthetic test accounts/tokens; never pull real user recovery links for debugging.

### Atomicity Testing

Concurrency testing is especially critical:

1. Issue a valid token for a test account.
2. Send **two parallel POST requests** with the same token but different new passwords.
3. Assert that **exactly one** request succeeds and **exactly one** password verifier is written.
4. Assert that the token is no longer usable, old sessions are handled per policy, and there is no token-used/password-old state caused by splitting the transaction.

Security cannot be concluded from sequential unit tests alone. You must test against the actual transaction and isolation behavior of your database.

## 15. Scenario Exercises

### Scenario A — Nonexistent Email Disclosed

The forgot-password API returns "Email does not exist" for unknown accounts, while registered emails receive "We have sent instructions."

**Question:** What is the risk?

**Suggested answer:** This is **account enumeration**. Return a generic response that does not distinguish accounts, and check HTTP status, timing, headers, and other observable effects.

### Scenario B — Token Generated from Timestamp

The application concatenates `user_id` and timestamp and Base64-encodes it as the reset token because "the string looks very random."

**Question:** Why is this insecure?

**Suggested answer:** Base64 is only an encoding, not a source of entropy. Predictable inputs can be reconstructed; tokens must come from a CSPRNG, such as 32 random bytes, with a TTL, scoped purpose, and one-time-use state.

### Scenario C — Link Already Consumed by Email Scanner

Users receive the reset email, but when they click the link it says "Already used." Logs show a mail-scanning system previously opened the link with GET.

**Question:** Where is the design flaw?

**Suggested answer:** GET caused a state mutation. Only a POST with a valid token and new password should consume the token. The GET page must not reset the password or mark the token as used.

### Scenario D — Two Requests with the Same Token

Two browsers send a POST with the same token within a very short window. Both read `used_at = NULL` before either process updates it.

**Question:** How do you ensure only one request succeeds?

**Suggested answer:** Use a transaction with row locking or an atomic conditional update. Re-check token state inside the transaction, update the hash and mark the token used together, and verify the affected row count.

### Scenario E — Token Database Leak

An adversary reads the password reset table, which stores `SHA256(token_random_32_bytes)`, user ID, and expiration, without the raw token.

**Question:** Can the digest be used directly to open the link?

**Suggested answer:** No, if the API expects the original token and computes the digest itself before lookup, and the random token has sufficient entropy. A token digest is not a usable reset credential directly; never design an API that accepts a raw digest in place of the token.

### Scenario F — Access Persists After Reset

A user changes their password via email reset, yet an attacker holding an old refresh token keeps minting new access tokens.

**Question:** Which protective layer is missing?

**Suggested answer:** Sessions/refresh tokens were not revoked, or the system does not check session version/epoch. Resets must be paired with session invalidation, access refresh revocation, and appropriate security notifications.

### Scenario G — Using SHA-256 in the Wrong Place

The development team stores the SHA-256 digest of reset tokens and decides to use SHA-256 for the new password too "to reduce latency."

**Question:** What is wrong?

**Suggested answer:** Reset tokens are CSPRNG-generated with high entropy, making SHA-256 digests suitable for verification lookup. Human-chosen passwords typically have low entropy and require password hashing such as Argon2id with a per-password salt and benchmarked computational cost.

## 16. Pre-Release Checklist for Password Reset Flows

1. **Authentication scope:** separate logged-in password change from recovery-proof password reset; do not automatically disable MFA.
2. **No account disclosure:** generic response when submitting reset requests; test timing, status, and body.
3. **Abuse prevention:** rate limiting, limits on repeated emails, queues, and monitoring; do not turn reset requests into a spam tool.
4. **Strong random tokens:** CSPRNG, high entropy, opaque, bound to a specific account and purpose.
5. **Secure storage:** store only the token digest plus TTL/used/revoked metadata; never store raw tokens in DB/logs.
6. **Lifecycle limits:** short expiration, one-time use, policy for invalidating older tokens.
7. **Trusted links:** HTTPS URLs from static configuration; never use the request's `Host` header as the domain.
8. **Reset page protection:** avoid leaking tokens via referrer, analytics, CDN logs, or third-party redirects.
9. **GET never mutates state:** only a confirmed POST with the new password may consume the token.
10. **Atomic transactions:** verify unexpired/unused token, update verifier, and consume in one transaction; prevent races.
11. **Proper password storage:** Argon2id/scrypt/bcrypt/PBKDF2 per policy, fresh salt, and appropriate cost; never store SHA-256 of passwords.
12. **New password validation:** consistent Unicode/UTF-8 handling, reasonable byte limit, breached-password blocklist, and no silent truncation.
13. **Session management:** revoke old sessions and refresh tokens per policy; ensure session version is actually enforced.
14. **Security notification:** send post-reset confirmation without token/password, providing official support channels.
15. **Safe error handling:** distinguish invalid tokens from DB/KDF/mail failures; do not fail open or report success prematurely.
16. **Comprehensive testing:** token replay, concurrent POSTs, timeouts, email scanner GETs, Host tampering, reset with MFA, and log leakage checks.

**A secure password reset flow is a continuous chain of controls**, not merely an unguessable email link. The system must minimize identity leakage at request time, issue short-lived single-use CSPRNG tokens, protect tokens in transit, execute password updates in atomic transactions, create new verifiers using salted and cost-tuned password hashing, and revoke old sessions. Together, these steps let users recover access without creating an account-takeover path weaker than primary login.
