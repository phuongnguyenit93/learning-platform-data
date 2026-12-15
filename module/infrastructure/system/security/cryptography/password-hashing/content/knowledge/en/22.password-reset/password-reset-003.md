# Reset Token Entropy: Creating Unpredictable Secrets for Password Reset

## 1. What Is a Reset Token and Why Does Entropy Determine Security?

When a user forgets their password, the server **cannot decrypt the password hash to recover the old password**. Instead, the service lets the user prove control over a registered recovery channel, such as an email inbox, and then choose a **new password**. One common method is sending a link containing a **reset token**: a time-limited, single-use secret string that opens the reset workflow.

If the token is too easy to guess, an attacker can try values until finding a valid token and change the password without knowing the old password. For example, a recovery link containing `?token=123456` or `?token=user_1001_2026` is not secure merely because it looks like a "verification code."

**Entropy** describes the uncertainty of a random value. For reset tokens, what matters specifically is **unpredictability to an attacker**: the token must be drawn from a sufficiently large space using a cryptographically strong randomness source, never derived from user IDs, timestamps, or reproducible patterns.

This lesson **"Reset Token Entropy"** belongs to the **Password Reset** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. It connects account recovery to the entire password storage and verification lifecycle: Argon2id, bcrypt, scrypt, PBKDF2, salts, work factors, hash upgrades, and login flow protection.

By the end of this lesson, you should be able to:

1. Distinguish **string length**, **entropy in bits**, and **practical unpredictability**.
2. Generate reset tokens using a **CSPRNG** with a sufficiently large number of random bytes.
3. Estimate the probability of guessing a token under clear assumptions.
4. Store a **token digest** server-side instead of the plaintext token, and understand why random tokens differ from human-chosen passwords.
5. Design tokens with **a dedicated purpose, expiration, single-use semantics, protection against log/URL leakage**, and safe revocation upon password change.

**Starting rule:** for a server-generated *bearer token* reset link, use a strong random value such as **32 bytes from a CSPRNG (256 bits)**; URL-safe encoding is only for transport. This number is a conservative practical choice, not proof that the system is secure if token delivery, storage, or consumption is flawed.

## 2. Three Concepts Not to Confuse

### 2.1. String Length Does Not Equal Entropy

A 64-character token can still be trivial to guess:

```text
reset-000000000000000000000000000000000000000000000000000000000001
```

The string is long, yet the only varying part is a counter. An attacker can predict subsequent values.

By contrast, if you draw **32 independent, uniform bytes** from a CSPRNG, the value space has `2^256` possibilities. When those 32 bytes are represented in Base64URL, the string is typically **43 characters** without trailing `=` padding, yet its entropy comes from the **original 256 random bits**, not from looking complicated.

### 2.2. Ideal Entropy and Min-Entropy

If a value has `n` independent, uniformly distributed random bits, each specific value has probability `1/2^n`. In that case, the token has `n` bits of entropy.

In practice, tokens created by a buggy generator, a predictable seed, or heavily truncated outputs **do not achieve their nominal entropy**, even when the function returns the expected character count. A useful metric is **min-entropy**:

```text
H_min(X) = -log2(max_x Pr[X = x])
```

It focuses on the **most probable** outcome in the distribution. If a generator is heavily biased toward a few outputs, an attacker can prioritize them; real-world entropy is lower than the nominal bit count on paper.

You do not need to compute the operating system's min-entropy on every request. The right application-layer action is to **use a trusted CSPRNG API**, avoid custom seeds, and never discard entropy by carelessly truncating or transforming the output.

### 2.3. Encoding Does Not Create Additional Secrecy

| Representation | Purpose | Does it make the token harder to guess? |
| --- | --- | --- |
| **Hex** | Represents each byte as two hex characters | No; 32 random bytes become 64 hex chars, still 256 bits of entropy |
| **Base64URL** | Compact byte representation safe for URLs | No; 32 bytes become about 43 chars, entropy unchanged |
| **Standard Base64** | Transports bytes as text | No; may contain `+`, `/`, `=` which require URL handling |
| **SHA-256 of token** | Produces a one-way digest for server storage | Does not create entropy from a predictable input; useful only when input already has high entropy |
| **Keyed encryption** | Protects data that must be recovered | Does not replace random token generation; adds key-management complexity |

Never take a weak input like `user_id + timestamp`, hash it with SHA-256, and claim it has 256 bits of entropy. A hash function cannot manufacture uncertainty that does not exist in its input.

## 3. Token Strength from a Probabilistic Perspective

Given a uniformly distributed token with `H` bits of entropy, if an attacker tries `q` **distinct** values, the probability of guessing a specific target token is approximately:

```text
P(guess) = min(q, 2^H) / 2^H

When q << 2^H:
P(guess) ≈ q / 2^H
```

This is a simplified model assuming the token is truly random and has not leaked via email, logs, browsers, or third-party tools. Attacking a leaked token source **requires no guessing**, so negligible brute-force probability does not protect a compromised delivery channel.

### 3.1. Illustrative Examples

Suppose an endpoint allows at most **1 million independent attempts** against *one target token*. Then:

| Assumed token space | Ideal entropy | Guessing probability within 1 million attempts |
| --- | ---: | ---: |
| 6-digit code from 000000 to 999999 | `log2(10^6) ≈ 19.93` bits | Trying all one million codes covers **100%** of the space |
| 64-bit random token | 64 bits | Roughly `5.4 × 10^-14` |
| 128-bit random token | 128 bits | Roughly `2.9 × 10^-33` |
| 256-bit random token | 256 bits | Roughly `8.6 × 10^-72` |

These probabilities only illustrate **guessing one uncompromised token**, ignoring other active tokens, request creation privileges, rate limits, lifetimes, or generator bugs. If `M` independent valid tokens exist and an attacker is satisfied guessing *any of them*, a rough small-probability approximation is `q × M / 2^H`. Define the attack model clearly before applying the formula.

### 3.2. Link-Based Reset Tokens and Short OTP Codes Are Different Designs

A **long secret reset link** can carry 128–256 bits or more, suited for URLs handled by browsers and email. A **six-digit OTP code** has only about 20 bits of ideal entropy; if used for recovery, it strictly requires very tight attempt limits, short lifetimes, account/session binding, and proper abuse controls.

Never advertise a six-digit code as "256-bit" simply because the server stores `SHA256(code)`. Hashing a short code does not increase source entropy; database leaks and online guessing carry distinct risks.

### 3.3. UUIDs and Structured Strings

Random version-4 UUIDs contain roughly **122 random bits** because some bits encode the version and variant. In many contexts that can be hard to guess, yet **there is no need to rely on UUID formatting for reset tokens** when CSPRNG APIs can directly generate 32 bytes. Time- or identifier-based UUID versions have different properties; never treat all UUIDs as unpredictable secrets.

## 4. Generating Reset Tokens with a CSPRNG

### 4.1. Cryptographic Randomness Sources

A **CSPRNG** (*cryptographically secure pseudorandom number generator*) is a randomness source designed for cryptographic purposes. Languages and operating systems provide dedicated security APIs:

| Environment | Commonly used API | What to avoid |
| --- | --- | --- |
| Python | `secrets.token_bytes`, `secrets.token_urlsafe` | `random.random()`, `random.randint()` for generating secrets |
| Node.js | `crypto.randomBytes` | `Math.random()` |
| Modern browsers | `crypto.getRandomValues` when client randomness is truly needed | `Math.random()` |
| Java | `java.security.SecureRandom` used properly | `java.util.Random` for security tokens |

For **server-side reset tokens**, prefer generating tokens on a **trusted backend**. Never rely on the client to pick the token, and never let the client submit a self-chosen "random" token to create a reset record.

### 4.2. Python Example Creating a 256-Bit Token

```python
import secrets

# 32 CSPRNG random BYTES = 256 BITS before encoding.
reset_token = secrets.token_urlsafe(32)

print(len(reset_token))  # Usually 43 unpadded Base64URL characters.
# DO NOT print/log reset_token in production.
```

Although `token_urlsafe(32)` returns a **string**, the argument `32` specifies **random bytes**, not characters. Avoid confusing `token_urlsafe(32)` with a custom generator producing "32 random characters" from a weak alphabet.

An equivalent option in terms of source entropy is:

```python
import base64
import secrets

raw = secrets.token_bytes(32)
reset_token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
```

Use only a single tested generation/encoding path; **never** alter the token by taking the last few characters, coercing it into a short number, substituting characters arbitrarily, or mixing in a timestamp to "add entropy."

## 5. No Need to Store Plaintext Tokens in the Database

A bearer reset token lets anyone holding it perform a sensitive action. If the database holds **plaintext tokens**, anyone with read access to the reset table can immediately use active tokens to change passwords.

A better approach is to store only a **one-way digest** of the random token:

```text
Server issues:
  token = CSPRNG(32 bytes) -> encode Base64URL
  token_hash = SHA256(ASCII(token))
  Store: account_id, purpose, token_hash, expires_at, used_at, metadata
  Send: reset link containing plaintext token via registered recovery channel

Server receives token:
  candidate_hash = SHA256(ASCII(submitted token))
  Look up valid reset record matching candidate_hash
  Allow single use only, within expiration and matching purpose
```

### 5.1. Why Is SHA-256 Appropriate Here but Inappropriate for Storing Passwords?

Human-chosen **passwords** have uneven entropy and often appear in common wordlists. Storing `SHA256(password)` allows an attacker with the database to guess offline very rapidly. That is why you must use **dedicated password hashing** such as Argon2id, scrypt, bcrypt, or PBKDF2 with a salt and work factor.

A **reset token** generated by a server CSPRNG has high entropy (e.g., 256 bits) and is not chosen by humans. If only `SHA256(reset_token)` leaks, finding a 256-bit random preimage is a completely different problem from guessing common passwords. **A standard SHA-256 digest is usually sufficient to store the verifier of a strong token**, without forcing Argon2id onto every reset token.

This assumes the **source token truly has high entropy**. If it is a six-digit code, fast hashing followed by a database leak **does not** yield a strong secret. Low-entropy codes must be handled with dedicated mechanisms, strict attempt limits, and appropriate protections.

### 5.2. Should You Use HMAC to Store Tokens?

Some designs use `HMAC-SHA256(server_secret, token)` instead of `SHA256(token)`. HMAC adds dependency on a **secret key stored outside the database**, which can help in threat models needing extra protection when only stored data leaks.

However, HMAC requires key management and versioning, KMS/HSM access control, key rotation, and handling unavailable keys. With a 256-bit random token, a SHA-256 digest already strongly resists preimage guessing; do not treat HMAC as universally mandatory for every system.

If using HMAC, **separate keys/purposes** between reset tokens and other features; never arbitrarily reuse a password-hashing pepper. Never store the HMAC key in the reset table, and never allow a fallback branch that "skips the secret" when KMS fails.

## 6. Python Example: Issuing Tokens and Storing Digests

The illustrative code below provides only **cryptographic logic and record structure**. It does not send email, run transactions, or constitute a complete endpoint.

```python
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

RESET_PURPOSE = "password_reset"
RESET_TTL = timedelta(minutes=15)  # Example value; requires real policy.
MAX_TOKEN_CHARS = 128


def token_digest(token: str) -> str:
    # Issued tokens are ASCII Base64URL.
    # Other formats require explicit encoding/validation specs.
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def create_reset_grant(account_id: str) -> tuple[str, dict[str, object]]:
    raw_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)

    record: dict[str, object] = {
        "account_id": account_id,
        "purpose": RESET_PURPOSE,
        "token_sha256": token_digest(raw_token),
        "created_at": now,
        "expires_at": now + RESET_TTL,
        "used_at": None,
    }
    # Send raw_token via reset channel; DO NOT store plaintext token.
    return raw_token, record


def digest_presented_token(candidate: str) -> str | None:
    if not isinstance(candidate, str):
        return None
    # Bound input before hashing and DB operations.
    if not (1 <= len(candidate) <= MAX_TOKEN_CHARS):
        return None
    try:
        return token_digest(candidate)
    except UnicodeEncodeError:
        return None
```

Example usage:

```python
token, record = create_reset_grant("account-internal-id")
candidate_hash = digest_presented_token(token)

assert candidate_hash == record["token_sha256"]
assert record["purpose"] == "password_reset"
assert record["used_at"] is None

# DO NOT log token and do not store both "token" and "record" in the same DB.
```

For production use, add **strict token format validation** (such as the Base64URL character set and expected length), oversized-input protection, persisted-data validation, database transactions, attempt rate limits, reliable channel delivery, and safe error handling.

**Note:** the application-level digest comparison above illustrates the concept. When looking up a token via a **uniquely indexed** digest in the database, you query by digest directly and process the matched record—never load every digest into memory to compare in a manual loop. When comparing two sensitive values in memory, use an appropriate API like `hmac.compare_digest`, though constant-time comparison does not replace token/expiry/usage checks or anti-enumeration controls.

## 7. Complete Password Reset Workflow

High entropy is necessary, yet **purpose, expiration, and one-time use** are what turn a random value into an operationally safe reset mechanism.

```mermaid
flowchart TD
    A["User requests password reset"] --> B["Generic response, prevent account enumeration"]
    B --> C["If eligible account exists: generate CSPRNG token"]
    C --> D["Store digest, purpose, expires_at, unused status"]
    D --> E["Send link via verified recovery channel"]
    E --> F["Recipient opens reset page via GET"]
    F --> G["Render form, do not consume token on GET"]
    G --> H["POST token + new password over TLS"]
    H --> I["Validate token: digest, purpose, expiry, unused"]
    I --> J{"Still valid?"}
    J -->|No| K["Generic error, do not change password"]
    J -->|Yes| L["Validate new password against policy"]
    L --> M["Compute new password hash, fresh salt, current cost"]
    M --> N["Transaction: consume token once and update hash"]
    N --> O["Revoke sessions per policy; notify of change"]
```

### 7.1. Requesting a Token

An endpoint like `POST /password-reset/request` typically accepts an identifier such as an email. Whether or not a matching account exists, the public response should be generic, such as **"If an eligible account exists, instructions will be sent."** Never let HTTP status codes, messages, or obvious timing differences enumerate accounts.

Enforce issuance and email limits across multiple dimensions: identifier, IP/source, global traffic, and anomalous behavior. Do not turn the reset feature into an **email spam** vector that floods users with notices or exhausts CPU/RAM.

An email existing in the database **does not mean** the caller owns that email. Reset tokens must only be sent to a **verified/policy-approved recovery channel**, never to a new unverified address supplied by the requester.

### 7.2. The Landing Page Must Not Consume the Token via GET

Many email systems run automated link scanners, URL previewers, or security tools that visit links before the user opens them. If a `GET /reset?token=...` request consumes the token, the user may see a "link already used" error before doing anything.

Good design requires:

- GET renders the new-password form or performs lightweight checks; **never change the password and never mark the token used**.
- The actual action happens on **POST** after user confirmation, with CSRF protections suited to the page's cookie/session model.
- Keep the token out of logs, analytics history, secondary URLs, third-party images, and `Referer` headers. An intermediate page can move the token into secure short-lived session state and strip it from the URL; evaluate the XSS/CSRF threat model carefully.

### 7.3. Expiration, Purpose, and Single Use

A minimal reset record typically contains:

| Field | Meaning | Notes |
| --- | --- | --- |
| `account_id` | Account authorized to change password | ID determined server-side from issuance request |
| `purpose` | `password_reset` | Never accept reset tokens for email verification or MFA changes |
| `token_digest` | SHA-256 or HMAC of the random token | Store only the verifier, never plaintext |
| `created_at` | Issuance timestamp | UTC, using a managed system clock |
| `expires_at` | Expiration deadline | E.g., 15 minutes; tune for risk and UX |
| `consumed_at` | Whether it has been consumed | Enforces one-time semantics |
| `issued_context` (if needed) | Metadata for audit/risk evaluation | Collect minimally, excluding tokens/secrets |

Tokens must be bound to the exact **account and purpose**. Never accept an arbitrary `account_id` from the POST form to pick which account to update; the server record matching the token determines the account.

### 7.4. One-Time Use Must Be Enforced Atomically

This is an easily missed bug: two requests carrying the same token can arrive nearly simultaneously. If both `SELECT used_at=NULL` and then run `UPDATE` without transactional protection, a **race condition** occurs.

Transaction pseudocode example:

```sql
-- Illustrative logic; exact syntax depends on the DBMS.
BEGIN;

-- Atomically claim a valid token; only one request can claim it.
UPDATE password_reset_tokens
SET used_at = :now
WHERE token_digest = :digest
  AND purpose = 'password_reset'
  AND used_at IS NULL
  AND expires_at > :now
RETURNING account_id;

-- If no row returned: ROLLBACK and reject.
-- If returned: use the claimed row's account_id; never trust client account_id.
-- Validate password policy before writing hash; create new hash/fresh salt.
-- Update account password_hash, password-changed time, and related sessions
-- per policy. Commit only when all mandatory updates succeed.

COMMIT;
```

If your database does not support `RETURNING`, use equivalent transaction/locking primitives. **CPU/RAM-heavy Argon2id work does not have to sit inside a long transaction**: you can validate the password and compute the new hash beforehand, then enter the transaction to claim the token and update the password, provided conditions are re-checked and all constraints stay atomic. The invariant is that **one token can never successfully change the password twice**.

### 7.5. Does Issuing a New Token Invalidate Old Ones?

Two common policies exist: allowing **only one active reset token per account**, or allowing multiple tokens to coexist while each remains single-use. The first minimizes the number of live recovery credentials; the second reduces UX errors when emails arrive slowly.

Whichever you choose, explicitly define **that a successful reset invalidates remaining reset tokens for the account** and whether repeated issuance is rate-limited. "Resend email" must not create unlimited valid tokens over long spans.

## 8. Where Reset Tokens Leak Despite High Entropy

Even a 256-bit entropy token is immediately compromised if someone **reads the plaintext token**. Common leak surfaces:

| Surface | Risk | Mitigation |
| --- | --- | --- |
| **Reverse proxy/server logs** | Query string `?token=...` gets recorded | Redact tokens from logs; never pass tokens in analytics events |
| **Referer to third-party sites** | Browsers may send the token URL in headers when loading assets or navigating | `Referrer-Policy: no-referrer`, avoid third-party assets on the reset page |
| **Third-party JavaScript/XSS** | Scripts read tokens from URL/DOM or reset session | Appropriate CSP, XSS prevention, minimize third-party scripts, avoid broad storage |
| **Compromised mailbox/email forwarder** | Anyone with email/link access can use the reset token | Secure email, MFA, short lifetimes, password-change alerts |
| **Browser history/clipboard** | Token remains on shared machines, in screenshots, or copied links | Short expiry, single use, strip token from URL after needed step |
| **Support tickets/screenshots** | Users inadvertently share the full link | Instruct masking tokens; never ask users to send full reset links |
| **Email marketing/analytics systems** | Links get rewritten for click tracking and stored externally | Prefer secure transactional channels, avoid tracking reset links, control processors |

For reset links, also account for **link previews** and mail scanners: GET requests must not change passwords or consume tokens; avoid designs that automatically mutate state simply when a link is opened.

Example reset page headers:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
```

This is only an illustrative configuration. CSP and asset policies must match your actual frontend; never copy blindly without testing. Also enforce TLS/HTTPS and protect cookies/sessions per policy.

## 9. How Should the New Password Be Stored Once the Token Is Valid?

Reset tokens and password hashes are **two different kinds of secrets at different stages**:

- **Reset token:** a strong random value generated by the server to grant temporary, single-use authority. Storing its **SHA-256 digest** works when token entropy is high.
- **New password:** a user-chosen value that may be guessable. Must use **dedicated password hashing** with a unique random salt and appropriate work factor.

Once the token is verified valid:

1. Validate the new password against policy: sufficient length, passphrase support, common/breached password checks, input size caps, and consistent Unicode handling.
2. Generate a **new hash and fresh salt** using Argon2id when available, or scrypt/bcrypt/PBKDF2 suited to system requirements.
3. Store the hash along with **algorithm, salt, and cost parameters**. Never store plaintext or "encrypt it to email back later."
4. Update the password and consume the reset token **within a valid atomic transaction**, handling active sessions/tokens per policy.
5. Notify the account owner that the password was changed; the notice must contain neither password nor reset token.

Example using `argon2-cffi` for creating the new password hash:

```python
from argon2 import PasswordHasher

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; example requiring CPU/RAM benchmarking
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def hash_new_password_after_reset(new_password: str) -> str:
    # Validate new password against policy before calling.
    # Every hash() call generates a new CSPRNG salt.
    return password_hasher.hash(new_password)
```

This function **does not check the reset token**; it is solely responsible for computing the new password hash after reset authority is verified. Never let the client invoke a standalone password-hash update without the proper token/transaction step.

### What About MFA and Sessions?

A reset token proves access to a **specific recovery channel**, not automatically every other authentication factor. If the account has MFA enabled, MFA recovery policy must be designed separately with proper verification; never auto-delete MFA after a password reset.

Consider revoking existing sessions or requiring re-authentication after reset depending on product risk. If compromise is suspected, handle refresh tokens, old device sessions, and security alerts. **Changing the password while leaving stolen sessions active** may fail to resolve an incident.

## 10. Common Attacks and Implementation Pitfalls

| Mistake | Why is it dangerous? | Fix |
| --- | --- | --- |
| Token is user ID plus timestamp | Easy to predict structurally | Generate with CSPRNG, sufficient entropy bits |
| Using `random.randint()` for tokens | Standard PRNGs are not built for secrets | `secrets` / runtime crypto API |
| 6-digit token with no attempt limits | Space of only one million candidates | Use long secret tokens or strict OTP rate limits |
| Hashing a weak token and calling it 256-bit | A digest adds no entropy to weak inputs | Increase source entropy, not just the hash function |
| Storing plaintext tokens in database | Reset table leak lets attackers use unexpired links immediately | Store only token digest/HMAC |
| Non-expiring tokens | Leaked secrets remain valuable indefinitely | `expires_at`, verified against server time |
| Reusable tokens | One leaked link keeps granting reset authority | Atomic one-time claim |
| Accepting email verification token for password reset | Crosses purpose and authorization boundaries | Enforce `purpose`, audience/account binding |
| Checking `used_at` then updating separately | Race condition under concurrent requests | Transaction / conditional update |
| Consuming token on GET page open | Mail scanners or previews invalidate the token | GET is read-only; POST confirms |
| Logging reset tokens or passing to trackers | Anyone with log/analytics access can use the token | Redaction, never log secret query params, restrict third parties |
| Returning "email not registered" | Enables account enumeration | Generic public response |
| Reset succeeds while risky sessions stay open | Session hijacker keeps access | Revoke / re-authenticate per policy |
| Hashing reset password directly with SHA-256 | Easy to crack offline if DB leaks | Argon2id/scrypt/bcrypt/PBKDF2 with salt and cost |

### 10.1. Should Tokens Be Bound to IP or User-Agent?

Hard-binding reset tokens to **IP addresses** is usually problematic: a user who opens the email on their phone and finishes on a laptop, switches from Wi-Fi to cellular, or traverses a VPN would lose recovery access. User-Agents also change and are trivial to spoof.

These attributes can serve as **risk signals** or forensic evidence when collected appropriately, but should not replace CSPRNG tokens as authentication secrets or automatically block every IP change.

### 10.2. Can Short Token Lifetimes Compensate for Low Entropy?

No. Short lifetimes shrink the **usage window**, but without strict attempt rate limits or if tokens are predictable, an attacker can still try many values within the valid window. You need all of:

- **Sufficiently high-entropy** tokens.
- Lifetimes matched to delivery channel and UX.
- Rate limits on requests, issuance, and attempts.
- One-time use and purpose verification.
- Protection of every plaintext token exposure channel.

## 11. Security Testing for Reset Tokens

Testing system **correctness** matters more than merely counting characters in a token.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| R-01 | Issue two tokens across two requests | Distinct values, both from CSPRNG |
| R-02 | Same account requests again | Follows clear old-token invalidation or multi-token policy |
| R-03 | Correct, unexpired, unused token | Permitted to perform reset per policy |
| R-04 | Token off by one character | Reset denied |
| R-05 | Expired token | Reset denied, no session created |
| R-06 | Already-used token | Cannot be reused |
| R-07 | Two concurrent POSTs with same token | **At most one** reset accepted |
| R-08 | Using reset token for email verification/MFA change | Rejected due to wrong purpose |
| R-09 | Token with invalid characters or excessive length | Safely rejected before expensive queries |
| R-10 | GET link opened first by email scanner | Token unconsumed; user can still reset |
| R-11 | Email not in system | Public response does not enumerate account |
| R-12 | Bulk attempts with invalid tokens | Rate limits, quotas, and monitoring trigger |
| R-13 | Successful password change | New hash stored with fresh salt, current cost |
| R-14 | Password reset on account with MFA | MFA not auto-deleted; follows recovery policy |
| R-15 | Read leak on reset database table | Only digests visible; raw tokens cannot be extracted |
| R-16 | Browser loads external assets on reset page | Token not leaked via Referer/analytics |
| R-17 | Token expired while DB/app clocks differ | Consistent time policy; never accidentally extends validity |
| R-18 | Reset succeeds while second request still in flight | Second request does not overwrite password or reuse authority |

### Unit Test Example for Issuance

```python
def test_reset_token_generation():
    token_a, record_a = create_reset_grant("account-1")
    token_b, record_b = create_reset_grant("account-1")

    assert token_a != token_b
    assert record_a["token_sha256"] != record_b["token_sha256"]
    assert "token" not in record_a  # Do not store plaintext token in record.
    assert digest_presented_token(token_a) == record_a["token_sha256"]
    assert digest_presented_token("not-a-valid-real-token") != record_a["token_sha256"]
```

Two CSPRNG tokens have a negligible theoretical chance of colliding; a single test does not prove CSPRNG quality. Use maintained APIs, validate format/length, and place a unique constraint on digests where appropriate.

### Operational Metrics

- Reset request volume over time, by source and account.
- Email delivery success rate, failure/expiration rate, and reset completion rate.
- Replayed token attempts and repeated invalid token attempts.
- Latency of issuance, digest lookup, password update transaction, and Argon2id/scrypt workload.
- Rate-limit false positives, support recovery tickets, and mail system availability.

Never log plaintext tokens or new passwords to compute these metrics.

## 12. Case Study: A Long Reset Link Still Suffers Account Takeover

A learning platform used:

```python
token = secrets.token_urlsafe(32)
```

The development team concluded: "We have 256 bits of entropy, so our reset mechanism is completely secure." On audit, investigators found:

1. The reset link contained `?token=...` and the **reverse proxy logged full query strings**.
2. The reset page embedded a third-party analytics script with no proper Referrer policy.
3. Token records in the database held **plaintext tokens** instead of digests.
4. Tokens had a 30-day lifetime and no `used_at`; users could reuse them repeatedly.
5. After reset, the system kept all existing refresh tokens valid and disabled account MFA.

**Analysis:** high entropy resists blind guessing very strongly, yet does not stop anyone reading logs, emails, or the database from grabbing the **plaintext token**. An overly long lifetime and lack of single-use enforcement keep leaked tokens dangerous far longer. Disabling MFA or keeping stolen sessions active allows account takeover even when the new password hash is strong Argon2id.

### Prioritized Remediation

1. **Stop plaintext token leaks** in logs, analytics, and Referer; audit systems that previously received links.
2. Store digests of new CSPRNG tokens; invalidate and discontinue plaintext tokens in the database.
3. Enforce short lifetimes and transactional one-time consumption; clarify old-token invalidation policy.
4. Protect resets with rate limits, generic responses, recovery-channel verification, and CSRF controls.
5. Hash new passwords with current salt/cost; never auto-remove MFA; revoke risky sessions.
6. Assess incidents involving already-exposed tokens and notify/recover affected users as needed.

### Self-Check Questions

1. Why does a 64-character token string not automatically provide 256 bits of entropy?
2. Does `secrets.token_urlsafe(32)` take 32 **bytes or characters**?
3. Why does Base64URL not add entropy even though it makes the string look longer?
4. How many ideal bits of entropy does a six-digit OTP code have, and why doesn't SHA-256 turn it into a strong secret?
5. If an attacker makes `q` independent guesses against a 128-bit random token, what is the approximate success probability?
6. Why can `SHA256(reset_token)` be stored for a 256-bit CSPRNG token, whereas Argon2id cannot be replaced by `SHA256(password)`?
7. What metadata does a reset token need besides its digest?
8. Why should GET on a reset link not consume the token?
9. How do you prevent two concurrent requests from both successfully using the same token?
10. Which channels beyond the database must be protected so a 256-bit token does not leak?
11. Should password reset bypass MFA or automatically grant a full session?
12. Why must a fresh salt and new password hash be created once a reset token is accepted?

**Key takeaway:** a reset token is a **temporary bearer secret** requiring **high CSPRNG entropy**, scoped to the exact account and purpose, expiring, and single-use. A 32-byte random token encoded with Base64URL carries 256 bits of source entropy; **representation length and re-hashing add no entropy**. Store digests rather than plaintext tokens, protect links from logs/Referer/scripts/email leaks, throttle abuse, and run atomic transactions. After a valid reset, the new password must still be stored using **Argon2id/scrypt/bcrypt/PBKDF2 with a fresh salt and appropriate work factor**, protecting MFA and sessions per policy.

### References

- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — random tokens, verified recovery-channel delivery, expiration, single-use, and anti-enumeration.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, work factors, and password storage algorithms after reset.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication and account recovery guidelines within applicable scope.
- Python, [`secrets` module](https://docs.python.org/3/library/secrets.html) — cryptographic randomness source, `token_bytes` and `token_urlsafe`.
- Python, [`hashlib` module](https://docs.python.org/3/library/hashlib.html) — SHA-256 for high-entropy token digests and key-derivation APIs.
- OWASP, [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — handling sessions when authentication factors change.
