# One-Time Use

In a **password reset** flow, a user may have forgotten their current password. The server requires alternative recovery proof, typically a **link containing a reset token** sent to a registered channel. Because whoever holds this token can set a new password, it carries highly sensitive authority and **must not remain reusable after completing one reset**.

**One-time use** means the same reset proof **can lead to at most one successful credential change**. Any second request—whether sent concurrently, replayed seconds later, or submitted after the user finishes resetting—must never update the password again.

This lesson **"One-Time Use"** belongs to the **Password Reset** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. It explains token lifecycles, atomic token consumption, storage design, handling replay/races/timeouts, integration with Argon2id, bcrypt, scrypt, and PBKDF2, and endpoint protection. This lesson is about **securing the recovery proof and the credential-change operation**, not merely generating a random string.

> **Core principle:** a token must be **unguessable, time-limited, bound to the right account and purpose, and single-use**, and marking the token consumed must be **consistent with writing the new password hash**. A valid token does not automatically imply it is authorized for every context.

## 1. What Risk Does One-Time Use Solve?

If a reset token stays usable after the first reset, anyone holding a copy of the token can use it to **change the password again**, even when the legitimate user believes recovery is finished. Tokens can be copied from emails, browser history, access logs, clipboards, or compromised devices.

### 1.1. Replay Scenario

```text
T0: Server issues token R for account A
T1: User opens link and sets new password P1 using R
T2: System updates password_hash(P1)
T3: Attacker holding a copy of R submits a request to set password P2

FLAWED SYSTEM:
  R stays valid until expiration -> password gets changed to P2

CORRECT SYSTEM:
  R was consumed when P1 change committed -> request at T3 is rejected
```

**Expiration** and **single-use** are two **independent** conditions:

- An **unexpired** token must still be rejected if already consumed.
- An **unused** token must still be rejected if expired or revoked.
- A token opened in a browser **does not automatically count as used**: only a confirmed, fully verified action should consume the token.
- An expired or used token **must never be reactivated** merely by extending `expires_at` or resetting `used_at = NULL`.

### 1.2. Threat Model

| Adversary / condition | What they can do | Role of one-time use |
| --- | --- | --- |
| Someone who saw a copy of the reset link | Resubmit the token after the user finishes | Consumed tokens are never accepted again |
| Two requests with the same token sent in parallel | Both try to change the password | Only **one transaction** may succeed |
| Link saved in logs/analytics | Anyone reading logs can steal the token before use | Single-use limits replay after consumption, yet **cannot save a leaked active token** |
| Brute-force token guesser | Try many candidate tokens | Requires **high entropy, rate limiting, expiration**; one-time use is not enough |
| User refreshes page / resubmits form | Accidentally POSTs the same token again | Second request must not change the password again |
| Email security scanner opens link | Automatically sends a GET request | **GET must not consume the token**; explicit confirmation is required |
| DB or network fails at commit | Client does not know whether reset succeeded | Requires transactions, reconciliation, and safe responses |

One-time use cannot protect by itself if an adversary **steals the token before the owner uses it and gets there first**. Hence, tokens must be treated as high-privilege **bearer credentials**, kept secret through issuance, transport, submission, and disposal.

## 2. Lifecycle of a Reset Token

A simple model defines these states:

| State | Definition | Can complete a reset? |
| --- | --- | --- |
| **ISSUED / ACTIVE** | Issued, unused, unrevoked, within expiration | Yes, if all other conditions pass |
| **CONSUMED** | Used in a successful password reset transaction | **No** |
| **EXPIRED** | Expiration timestamp has passed | **No** |
| **REVOKED** | Cancelled per policy: new reset, password change, incident response, etc. | **No** |

`EXPIRED` is sometimes an **inferred state** from `expires_at` without updating a database row the instant the clock crosses the boundary. Some systems add a `PENDING` state for multi-step verification, yet transitioning to completion still requires an **atomic consumption point**.

```mermaid
flowchart TD
    A[Issue random token] --> B[ACTIVE]
    B --> C{Reset requested?}
    C -->|No, expired| D[EXPIRED]
    C -->|Revoked per policy| E[REVOKED]
    C -->|Yes, checks pass| F[Transaction consumes token and writes new hash]
    F -->|Commit succeeds| G[CONSUMED]
    F -->|Rollback| H[Return to pre-transaction state if still valid]
    G --> I[Replay rejected]
    D --> I
    E --> I
```

A key **invariant**:

\[
\text{Number of successful password changes authorized by one token} \leq 1.
\]

It is insufficient for the application to run `SELECT token`, observe `used_at IS NULL`, and then separately run `UPDATE password_hash`. Between those two statements, another request can do the exact same thing. Checking and **marking consumed** must be protected by a transaction or atomic conditional update.

## 3. How to Generate Tokens Hard Enough to Guess

For **reset links**, prefer unstructured random tokens generated by a **CSPRNG** (*cryptographically secure pseudorandom number generator*). For example, a **32-byte random** token provides a nominal 256-bit random space before link encoding.

\[
\text{Value space of a 32-byte random token}=2^{256}.
\]

This figure is the width of the token space, **not user password entropy**. Simply ensure the token is a random byte sequence—never derived from email, username, timestamp, counter, or `random.random()` output.

### 3.1. Python: Generating Reset Tokens and Base64url Encoding

```python
import base64
import secrets


def new_reset_token() -> tuple[str, bytes]:
    raw = secrets.token_bytes(32)
    encoded = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    return encoded, raw


token_for_delivery, raw_bytes = new_reset_token()
assert len(raw_bytes) == 32
assert len(token_for_delivery) == 43  # 32 bytes -> 43 unpadded chars
```

`Base64url` only **encodes** the token into URL-friendly characters; it provides no cryptographic encryption. **Never** place `token_for_delivery` in logs, analytics, traces, execution demos, or public URL variables. The actual token value must travel **only over an authorized recovery channel** and act solely as the authentication proof for the reset operation.

### 3.2. Comparing Reset Links with Short OTP Codes

| Proof type | Characteristics | Additional requirements |
| --- | --- | --- |
| **Long random reset token** | Huge guessing space; well suited for links | Keep secret in transit, short TTL, single-use, token hashing at rest |
| **6-digit code** | Roughly one million possibilities; susceptible to online guessing | Strict attempt limits, bound to account/action, short TTL, single-use; consider HMAC storage / offline-guessing defenses |
| **Timestamp/email-based code** | Predictable without secret key and proper structure | **Never use as a reset token** via homemade formulas |

A short OTP and a 256-bit reset token **do not provide equivalent protection**. With a short code, storing plain `SHA256(code)` in the DB can still allow trying the entire space if the DB leaks; server-side secrets and strict attempt caps are needed. With a truly random high-entropy reset token, storing a fast hash is much more suitable, as shown next.

## 4. Storing Reset Tokens Differs from Storing Passwords

A **human-chosen password** typically has low entropy, so it must never be stored with plain MD5/SHA-256—it requires **Argon2id, scrypt, bcrypt, or PBKDF2-HMAC** with a salt and configured cost.

A **32-byte random reset token**, by contrast, has very high entropy. In this model, you can store the **SHA-256 digest of the token** (or HMAC per system design) for lookup and comparison instead of storing the plaintext token. If only the digest DB leaks, an adversary would still have to find a preimage of a random token from a massive space.

**Keep the distinction absolute:**

- `SHA256(user_password)` for storing passwords: **inappropriate**, far too fast for guessable passwords.
- `SHA256(random_256_bit_reset_token)` for storing a **high-entropy random bearer token**: can be appropriate, because token guessing is fundamentally different from password guessing.
- `SHA256(six_digit_code)` when the code is only 6 digits: **insufficient if the DB leaks without extra controls**.

### 4.1. Using a Digest as the Lookup Key

```python
import hashlib


def token_digest(raw: bytes) -> bytes:
    if len(raw) != 32:
        raise ValueError("Invalid reset token format")
    return hashlib.sha256(raw).digest()


raw_secret = secrets.token_bytes(32)
digest_for_database = token_digest(raw_secret)

assert len(digest_for_database) == 32
```

The database can place a unique index on `token_digest`. When the user submits a token, the server decodes it per the defined format, computes the digest, and looks up the matching record. There is no need to store **plaintext tokens** in the active token table.

If the system uses HMAC for lookup instead of SHA-256, the HMAC key must live in a proper secrets manager—never next to the token digest—and must have a key rotation and key-loss plan. Never ad-hoc add a pepper without a lifecycle design.

### 4.2. Hashing Tokens at Rest Does Not Save Every Leak Scenario

Because a token is a **bearer credential**, anyone who captures the **original token string** before expiry or consumption can submit a reset request. Hashing tokens in the DB mitigates a breach of **only the token hash table**, yet does not protect against logs recording token URLs, compromised mailboxes, or scripts on the reset page reading the URL.

Therefore you need both **confidentiality in transit** and **one-time use**, rather than treating token hashing as a silver bullet.

## 5. Binding Tokens to Account, Purpose, and Expiration

Every token needs an explicit **scope**:

- **Purpose:** valid solely for `password_reset`, never accepted by email verification, login, phone-number change, or refresh-token issuance APIs.
- **Account:** token is bound server-side to one specific `account_id`; clients must never swap the account ID in the request to target a different account.
- **Expiration:** check `expires_at` **at the moment of consumption**, not merely when opening the link.
- **Status:** unconsumed, unrevoked, adhering to current policy.
- **Credential version (if designed):** bound to the password state at issuance so an older token cannot be used after the password changes via another path.

For recovery emails, lifetimes are typically short depending on risk and UX; a range like **15–60 minutes is only an analytical example**, not a mandatory figure for every system. Policy must factor in mail delivery time, devices, and abuse potential. Never issue non-expiring tokens.

### 5.1. Should Old Tokens Be Invalidated When Requesting a New One?

You can adopt a **single active token per account** policy, or allow several short-lived tokens concurrently for UX reasons. The invariants that must hold are:

1. **Each individual token can succeed at most once.**
2. **When a password changes successfully**, invalidate all pending reset tokens tied to the old credential state.
3. Requesting another email **must not let an adversary continuously sabotage** a user's recovery flow without abuse controls.

No single re-issuance policy fits every product; however, token invalidation and incrementing `credential_version` must be defined, tested, and coordinated with the password update transaction.

## 6. Illustrative Database Schema for Single-Use

A minimal PostgreSQL-style schema:

```sql
CREATE TABLE account_credentials (
    account_id          UUID PRIMARY KEY,
    password_hash       TEXT NOT NULL,
    credential_version  BIGINT NOT NULL DEFAULT 1,
    changed_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE password_reset_tokens (
    reset_id                   UUID PRIMARY KEY,
    account_id                 UUID NOT NULL
                               REFERENCES account_credentials(account_id),
    token_digest               BYTEA NOT NULL UNIQUE,
    issued_credential_version  BIGINT NOT NULL,
    issued_at                  TIMESTAMPTZ NOT NULL,
    expires_at                 TIMESTAMPTZ NOT NULL,
    consumed_at                TIMESTAMPTZ,
    revoked_at                 TIMESTAMPTZ,
    purpose                    TEXT NOT NULL DEFAULT 'password_reset',

    CONSTRAINT reset_token_purpose_chk
        CHECK (purpose = 'password_reset'),
    CONSTRAINT reset_token_expiry_chk
        CHECK (expires_at > issued_at)
);

CREATE INDEX password_reset_tokens_account_idx
    ON password_reset_tokens (account_id);
```

This is a **learning schema**; it omits account governance, audit history, token-creation quotas, cleanup/retention, sensitive-data encryption in an outbox, and full session revocation mechanisms.

| Column | Verification meaning |
| --- | --- |
| `token_digest` | Hash of the 32-byte random token for lookup; not the raw token |
| `account_id` | The sole account this token may reset |
| `issued_credential_version` | Password credential version when the token was issued |
| `expires_at` | Expiration deadline strictly checked server-side |
| `consumed_at` | Timestamp recording successful token consumption |
| `revoked_at` | Timestamp when cancelled by policy or password change |
| `purpose` | Restricts scope; blocks cross-endpoint use |

**Never** keep an `is_used` flag solely in an application instance's memory when running multiple workers: other instances will see stale state, and restarts wipe it. Usage state must reside in a durable data store providing atomicity aligned with credential changes.

## 7. Check-Then-Mark-Used: The Classic Race Bug

The following pseudocode is **unsafe**:

```text
token_record = db.find_reset_token(digest)
if token_record is not None and not token_record.used:
    db.update_password(account, new_hash)
    db.mark_token_used(token_record.id)
```

Two requests can interleave:

```text
Request A                  Request B
---------                  ---------
SELECT token -> unused
                           SELECT token -> unused
UPDATE password = P_A
                           UPDATE password = P_B
UPDATE token.used = true
                           UPDATE token.used = true

Both A and B may think they succeeded.
```

Even if `mark_token_used()` is atomic, **placing it after `UPDATE password`** is too late to stop both requests from changing the password. You need a database-enforced **claim point** for token usage, and all related credential updates must belong to **the same transaction**.

### 7.1. Atomic Consume in PostgreSQL

One solution uses `UPDATE ... WHERE consumed_at IS NULL ... RETURNING`:

```sql
-- Execute inside ONE transaction.
UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :token_digest
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING reset_id, account_id, issued_credential_version;
```

If this statement returns **exactly one row**, the transaction has claimed consumption rights. When two transactions try the same token, the DB serializes row updates; only one transaction can satisfy and commit the "unused" condition. If **no row returns**, the token is invalid, already used, cancelled, or expired: **never write a new password**.

**Important:** running this statement alone is not enough. It must live inside the **same transaction** as updating the credential, writing required security events, and invalidating other tokens. If writing the password fails, **ROLLBACK the token consumption too** so a user never loses their token without updating their password.

### 7.2. Blocking Tokens Issued Before the Latest Password Change

After claiming the token, use `issued_credential_version` as an update condition:

```sql
UPDATE account_credentials
SET password_hash = :new_encoded_password_hash,
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :issued_credential_version
RETURNING credential_version;
```

If zero rows are updated, the password/credential may have changed after the token was issued, or the account no longer meets conditions. You must **ROLLBACK**—never drop the version check or blindly overwrite the password. If it succeeds, revoke remaining active tokens for the account and record outbox/audit events before `COMMIT`.

This is **optimistic concurrency control**: a token is only authorized to modify the credential at the **version** for which it was issued. Other systems may use versions, epochs, revocation nonces, or equivalent mechanisms; the condition must be enforced at the DB or authoritative state store, never merely in the browser.

## 8. A Complete Password Reset Transaction

Sequential SQL pseudocode:

```text
Pre-validated inputs:
  supplied_token, new_password

1. Decode token strictly (e.g., Base64url), enforce size bounds.
2. Compute SHA-256(raw token) for lookup.
3. Enforce rate limits and new-password policy.
4. Derive new_encoded_password_hash with Argon2id, fresh salt,
   current work factor; bound KDF concurrency.
5. BEGIN TRANSACTION.
6. UPDATE token ... WHERE unused, unrevoked, unexpired RETURNING ...
   If zero rows: ROLLBACK, return generic failure.
7. UPDATE account_credentials ... WHERE version = issued_version
   RETURNING ...; if 0 rows: ROLLBACK.
8. UPDATE other unused tokens for account -> set revoked_at.
9. Record audit/outbox event in the same transaction.
10. Only after COMMIT succeeds, announce reset completed.
11. Enforce/finalize session revocation policy and send security
    notification post-commit; never include password/hash in email.
```

### 8.1. Why Compute the Hash Before the Transaction?

Argon2id/scrypt can consume significant time and RAM. Computing the new hash **before a short write transaction** reduces how long DB locks are held. The trade-off is that if the token is already expired or used, hashing may have spent resources needlessly.

You can add a **read-only preflight check** (without consuming) before hashing to avoid wasted work, yet **never rely on that preflight read** when writing: inside the transaction, you still must execute the atomic `UPDATE ... WHERE unused ... RETURNING`. Block token guessing with limiters and access controls before heavy KDFs run.

### 8.2. Python Service-Layer Example

The example below uses `argon2-cffi` and abstract repository methods to clarify ordering. `repository.*` functions are **pseudocode interfaces**, not actual library APIs; transactions, retries, locking, and error mapping must be implemented and tested for your specific database.

```python
import base64
import binascii
import hashlib
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.low_level import Type


class ResetOutcome(Enum):
    COMPLETED = auto()
    INVALID_OR_EXPIRED = auto()
    CREDENTIAL_CHANGED = auto()
    TEMPORARILY_UNAVAILABLE = auto()


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB, ILLUSTRATIVE ONLY
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def decode_reset_token(encoded: str) -> bytes:
    if not isinstance(encoded, str) or len(encoded) != 43:
        raise ValueError("Invalid reset token")
    if any(ch not in
           "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
           for ch in encoded):
        raise ValueError("Invalid token alphabet")

    try:
        raw = base64.urlsafe_b64decode(encoded + "=")
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid token encoding") from exc
    if len(raw) != 32:
        raise ValueError("Invalid token length")
    # Require canonical Base64url to prevent multiple strings for one token.
    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != encoded:
        raise ValueError("Noncanonical token")
    return raw


def reset_password_once(
    encoded_token: str, new_password: str, repository
) -> ResetOutcome:
    try:
        raw = decode_reset_token(encoded_token)
    except ValueError:
        return ResetOutcome.INVALID_OR_EXPIRED

    digest = hashlib.sha256(raw).digest()

    # Limiters, CSRF protection per design, password policy, and
    # admission control must run before KDF at HTTP/service layer.
    # Repository may preflight token to avoid wasted KDF work,
    # but the subsequent transaction MUST still check atomically.
    try:
        new_encoded_hash = hasher.hash(new_password)
    except (MemoryError, OSError):
        return ResetOutcome.TEMPORARILY_UNAVAILABLE

    try:
        with repository.transaction() as tx:
            # Atomic UPDATE ... WHERE unused/unexpired ... RETURNING
            token_record = tx.claim_unused_token(digest)
            if token_record is None:
                tx.rollback()
                return ResetOutcome.INVALID_OR_EXPIRED

            updated = tx.update_credential_if_version_matches(
                account_id=token_record.account_id,
                expected_version=token_record.issued_credential_version,
                new_encoded_hash=new_encoded_hash,
            )
            if not updated:
                tx.rollback()
                return ResetOutcome.CREDENTIAL_CHANGED

            tx.revoke_other_reset_tokens(
                account_id=token_record.account_id,
                excluding_reset_id=token_record.reset_id,
            )
            tx.append_password_reset_event(token_record.account_id)
            # Commit happens when transaction context manager exits.

        return ResetOutcome.COMPLETED
    except Exception:
        # Service boundary: fail closed. Production must log error codes
        # safely and handle ambiguous commit outcomes separately.
        return ResetOutcome.TEMPORARILY_UNAVAILABLE
```

**Limitations of the example:** in Python, the outer `except Exception` expresses **fail closed**—**never** turning infrastructure errors into "invalid token" or false success. This sample does not handle **commit outcome unknown**, where the DB may have committed while the client lost the ACK; production implementations need separate operation-state reconciliation. Do not execute hypothetical repository APIs without real implementations.

Never put `new_password`, `encoded_token`, `digest`, or `new_encoded_hash` into exception traces or logs. Production systems must also bound password length, normalize/encode Unicode consistently, and ensure hashes are not altered by the database or ORM.

### 8.3. How Should the New Password Be Hashed?

For user passwords, **never** store plain SHA-256. Prefer approved password hashing algorithms and high-level library APIs:

| Algorithm | Salt/work factor to preserve | Reset notes |
| --- | --- | --- |
| **Argon2id** | Unique salt, `m/t/p`, version/PHC encoding | Balance RAM and latency when many resets run concurrently |
| **scrypt** | Unique salt, `N/r/p`, output length | Storage format must keep full metadata if using raw APIs |
| **bcrypt** | Salt and cost inside encoded hash | Watch the **byte** password limit of many implementations |
| **PBKDF2-HMAC** | Salt, PRF, iterations, digest | Pick iteration count per current policy and benchmarks |

Every completed reset must generate a **fresh salt** when hashing the password. Even if the user resets to the **same old password**, the new hash will normally differ because of the new salt, though policy may also check breached passwords, password history, or disallow reuse in an approved manner.

## 9. GET Page Load Must Not Consume the Token

A common bug is marking the token used as soon as a browser opens the URL:

```text
GET /reset?token=R  -> server marks R used
```

This flow breaks things:

- Organizational **email scanners** and link-protection services may visit the URL before the user.
- **Link preview** features in messaging apps may fetch the link to inspect it.
- Browsers may prefetch certain resources.
- A user opens the link on mobile intending to finish on desktop; the token is already consumed before they pick a password.

**Correct design:**

```text
GET /reset?token=R
  -> render appropriate form/status
  -> DO NOT change password and DO NOT consume token

POST /reset
  body: token=R, new_password=...
  -> perform full validation
  -> transaction consumes token + writes new hash
```

You can perform a lightweight preliminary token check when loading the form for better UX, but GET must never trigger the side effect of consuming the token. Also avoid turning "token valid/invalid" responses into a token-probing oracle or leaking unnecessary account details.

### 9.1. Where Can Tokens in URLs Leak?

Tokens embedded in a path or query string can appear in:

- Access logs of proxies, CDNs, web servers, or APMs if full URLs are recorded.
- Browser history, device sync, screenshots, or clipboard.
- `Referer` headers when the reset page loads external assets or navigates.
- Third-party JavaScript, analytics, or trackers embedded on the page.
- Previewers and automated link-scanning tools.

Reduce risk by enforcing **HTTPS**, stripping unnecessary third-party scripts/trackers from the reset page, setting **Referrer-Policy: no-referrer** and **Cache-Control: no-store** on sensitive pages/responses, redacting queries/paths from logs, and applying CSP/XSS protections. You may consider capturing the token into a secure page channel and redirecting to a clean URL, without writing tokens to persistent browser storage or telemetry.

Browsers may still retain the initial URL in history; **one-time use** renders a consumed token worthless afterward, though it does not eliminate your responsibility to protect the URL token **before use**.

## 10. Expiration, Revocation, and Sessions After Reset

Marking one token consumed is not the whole account-protection lifecycle. After writing the new password successfully, review:

1. **Revoke all other reset tokens** still valid for the account, or ensure they fail because `credential_version` increased.
2. **Invalidate old sessions and refresh tokens** per policy, especially when reset followed suspected account compromise.
3. **Evaluate other authentication methods** if an incident involved devices or recovery channels; never automatically delete passkeys/MFA without proper review.
4. **Send a security notification** to a verified channel after commit: "Your password has been reset." Never send the new password.
5. **Write safe audit events** containing no reset token, password hash, full URL, or other secrets.
6. **Purge used/expired token data** per retention policy; deletion must never allow old tokens to be re-accepted or reissued.

**Updating `password_hash` in the DB does not automatically revoke already-issued access tokens.** With server-side sessions, old sessions can be invalidated directly. With self-contained JWTs, tokens stay valid until expiry unless backends check revocation or credential version; design real session policy enforcement and revocation mechanisms.

### 10.1. Can a Reset Token Log the User In Immediately?

A reset token is proof for **password reset**, not automatically a session ticket. A system may have a post-reset login policy, yet must design authentication assurance, MFA/step-up, and session handling carefully. As a safe default, **do not grant a full session solely because a token existed**; only consider login after reset commits and all product authentication requirements are satisfied.

### 10.2. Notification Emails Do Not Replace Single-Use

Emails only inform the account owner of the change so they can react if unauthorized. If a token remained reusable, an attacker could replay it **before the user even reads the alert**. Atomic token consumption must happen **inside the credential write logic**, never relying on emails or periodic cleanup jobs.

## 11. Connection Lost Right at Commit: Used or Not?

Suppose the application sends `COMMIT` and loses the connection before receiving the ACK:

```text
Application                     Database
    |                               |
    | UPDATE token -> consumed      |
    | UPDATE credential -> new hash |
    | COMMIT                        |
    |------------------------------>|
    |                               | may have committed
    |         X network drop        |
    |<--------- no ACK -------------|
    |
    +-- Cannot tell from network error alone
```

The application **must not**:

- Claim "reset succeeded" without commit confirmation.
- Claim "password unchanged" and blindly retry along an unguarded write path.
- Treat an already-used token as fresh and allow setting a password a second time.
- Mint a login session based on an uncertain outcome.

### 11.1. Reasonable Response When the Outcome Is Uncertain

One option is returning a generic message stating that **change status could not be confirmed**, advising the user to check safely (for instance, trying to log in with the new password via the standard login endpoint, or initiating a fresh reset request). Server-side, use a designed **operation ID / idempotency record** to reconcile commit outcomes without disclosing account state to arbitrary URL holders.

Never simply make the same token **succeed a second time** because the client missed the first response. You may design an **idempotent response** for the same operation after safely verifying the prior result, yet **must never execute a second password change**. Distinguish **replaying a response** from **replaying a side effect**.

### 11.2. Transaction Rollback Must Truly Roll Back

If `consumed_at` was set but updating `password_hash` failed before commit, rollback must leave the token unused (if still unexpired/unrevoked). If code commits token consumption separately and then fails while writing the credential, the user **loses their token while keeping the old password**. Thus, token updates and credential updates must share one atomic transaction or an audited equivalent.

## 12. Preventing Tokens from Becoming a DoS Vector

Reset tokens are usually checked on public endpoints. Even though 256-bit random tokens are practically unguessable, attackers can still:

- Flood reset requests to fill users' inboxes.
- Flood POST requests with fake tokens so the server repeatedly computes Argon2id on new passwords.
- Trigger heavy DB transactions/reads to exhaust the connection pool.
- Send huge inputs or malformed Base64 to burn CPU/RAM, logs, and memory.

Required controls:

| Stage | Control | Why |
| --- | --- | --- |
| Reset email request | Multi-signal rate limits; generic response | Curb spam and account enumeration |
| Token decoding | Length and alphabet limits, canonical Base64url check | Reject garbage input early |
| Token lookup | Index by digest, bounded query, identical generic failure | Avoid table scans and status probing |
| New password check | Size limit; enforce policy before heavy KDF | Avoid wasted resources |
| Argon2id/scrypt hashing | Admission control and concurrency limits per CPU/RAM budget | Prevent OOM/DoS |
| Transaction | Short transactions, targeted row locks, bounded retries | Prevent contention and races |
| Audit/logging | Never log tokens or passwords; low-cardinality metric labels | Avoid extra leak paths and telemetry overload |

**Optimal practice:** run a lightweight preflight check that the token looks valid before hashing the new password, while still enforcing token consumption **atomically inside the transaction**. Preflight helps performance; it **never replaces** atomic consume.

## 13. Distinguishing Errors and Public Responses

| Internal error / situation | Does password change? | Recommended public response |
| --- | --- | --- |
| Token does not exist | No | Generic message "Link is invalid or has expired" |
| Token expired | No | Same generic message; allow requesting a new link |
| Token already used | No | Same generic message; reject replay |
| Token revoked | No | Same generic message |
| Credential version changed | No | Link no longer valid; initiate a new reset |
| New password fails policy | No | Explain password policy as needed, without leaking account/token |
| KDF failed to compute hash | No | Temporary service error; alert operations |
| DB transaction rolled back | No | Appropriate service error; retryable if token still valid and policy permits |
| COMMIT outcome unknown | **Undetermined** | Claim neither success nor failure; instruct safe verification |
| Reset committed successfully | Yes, **exactly once** | Completion notice and login guidance per policy |

Do not expose overly granular public token-status messages if they let attackers probe leaked tokens or infer accounts. Differences between "not found," "used," and "expired" can still be tracked via **internal error codes** and security metrics.

### 13.1. Account Enumeration at the "Forgot Password" Step

When a user enters an email to request a link, do not return "this email is not registered" to arbitrary callers if that discloses account records. A generic response:

> "If this address can receive recovery instructions, we will send a follow-up email."

Do not inspect only text wording: latency, HTTP status codes, email volume, or rate-limiting behavior can also leak differences. Also avoid issuing tokens for accounts ineligible under your authentication policy.

## 14. Common One-Time-Use Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Low-entropy tokens or tokens from timestamp/email | Predictable or brute-forceable | CSPRNG, long random tokens, limiters |
| Storing plaintext tokens in DB | DB breach directly enables account reset | Store digest/HMAC of high-entropy random token; protect delivery channel |
| Treating `expires_at` as sufficient without `consumed_at` | Token remains reusable until expiry | Consumed state and atomic verification |
| `SELECT unused` then separate `UPDATE` | Two requests can both succeed | Atomic `UPDATE ... RETURNING` in transaction |
| Marking used after changing the password | Race allows multiple writes | Claim token before updating, in the same transaction |
| Consuming on GET link open | Scanners/previews invalidate the token | Consume only on POST completing the change |
| Committing token consumption before writing hash | Token lost even if password update fails | Single transaction for consume + credential |
| No account/purpose binding | Token abused across targets/features | Bind account and purpose server-side |
| Not invalidating old tokens on password change | Older links remain effective | Credential version / revoke remaining tokens |
| Changing password without revoking sessions per policy | Old sessions remain usable | Versioning/revocation and refresh/access token management |
| Unnecessarily storing reset tokens with ultra-heavy password KDFs | Hard to index; creates excess load | For high-entropy random tokens, use an appropriate lookup digest |
| Storing passwords with SHA-256 because reset tokens use SHA-256 | Human passwords easily cracked offline | Salted and costed password KDF (Argon2id/scrypt/bcrypt/PBKDF2) |
| Logging token URLs, passwords, hashes, or OTPs | Creates extra secret copies | Redact paths/parameters, never collect secrets |
| Reusing the token to set a different password after lost commit ACK | Breaks one-time semantics | Reconcile operation state; never repeat side effects |

## 15. Single-Use Test Matrix

Do not test only a single normal reset request. Create **concurrency and fault-injection cases** to verify a token truly works only once.

| Scenario | Expectation |
| --- | --- |
| Valid token, policy-compliant new password | One transaction commits; new hash with fresh salt; token `CONSUMED` |
| Resubmitting token after commit | Password hash / credential version does not change a second time |
| Two near-simultaneous POSTs with same token | Only **one** transaction commits; the other fails safely |
| Two different tokens for same account and credential version | Only one credential change succeeds; the other token is invalidated |
| GET from email scanner followed by user POST | GET does not consume; valid POST still succeeds |
| Token expires right at POST time | Claim predicate checks server time; rejects past cutoff per policy |
| Token revoked before POST | Cannot claim; password not updated |
| Valid token, new password rejected | Token not consumed if reset did not complete |
| Password update fails after claiming token | Both token and credential roll back |
| Connection lost before sending COMMIT | Success not announced; transaction rolled back or reconciled against known state |
| ACK lost after COMMIT | Client sees uncertain outcome; side effect never re-executed |
| Malformed/non-canonical/oversized Base64url token | Rejected before heavy KDF/DB work |
| DB returns truncated or oversized credential hash | Storage/verify error detected; weak hash never written |
| KDF cannot allocate RAM | Fails closed; never falls back to plain SHA-256 |
| Reset succeeds while email worker is down | Credential committed; controlled outbox retries |
| Old sessions after reset | Enforces real revocation/credential-version policy, not merely on paper |

### 15.1. Race Test in Pseudocode

```text
GIVEN token R is ACTIVE and account has credential_version = 9
AND two valid new passwords P1, P2
WHEN two transactions execute atomic claim(R) concurrently
THEN exactly one transaction commits
AND token R is CONSUMED exactly once
AND credential_version increments exactly once
AND stored hash matches either P1 or P2, never overwritten again
AND the failed request issues neither a session nor a success message
```

You do not need real passwords to test. Coordinate two workers in an integration test with a barrier so both requests hit the claim point together; verify DB state after commit/rollback rather than checking HTTP status alone.

### 15.2. Transaction Failure Test

```text
GIVEN token R is ACTIVE
WHEN transaction claims R and then UPDATE credential fails
THEN transaction ROLLS BACK
AND password_hash remains unchanged
AND token R is NOT marked CONSUMED by the failed transaction
AND no "password changed" email is sent
AND service emits a DB error metric without token/password
```

When errors happen around `COMMIT`, the outcome may be undetermined: tests must verify **reconciliation or uncertain-outcome responses**, never falsely assuming every timeout rolled back.

## 16. Scenario Exercises

### Scenario A: 30-Minute Token Lifetime

A system issues random tokens valid for 30 minutes without storing used state. A user sets a new password at minute 5.

**Question:** what happens if an attacker holding a copy of the token tries again at minute 8?

**Analysis:** if only expiration is checked, the token is still accepted and changes the password again. You need **consumed state** updated atomically with the password hash. A 30-minute expiration does not create one-time semantics.

### Scenario B: Email Scanner Opens Link First

A user receives the email, and the email security system automatically sends `GET /reset?token=...` to scan the link. The backend marks the token used on GET.

**Question:** what happens?

**Analysis:** the user loses recovery access without ever choosing a new password. GET must only display the page or run read-only checks; **only the reset-completing POST** may consume the token.

### Scenario C: Is SHA-256 Correct for Tokens?

An engineer remarks "Never use SHA-256 to store secrets" and wants to run Argon2id on both 256-bit random reset tokens and user-chosen passwords.

**Analysis:** the two inputs have **different entropy and attack models**. Passwords require expensive password KDFs. A 256-bit random reset token can use a SHA-256 digest for lookup, provided the raw token stays secret, TTL/single-use are enforced, and no predictable structure exists. This does **not** justify storing user passwords with plain SHA-256.

### Scenario D: SELECT Then UPDATE

Two concurrent requests both see `used_at IS NULL` before updating. Each sets a different password and both report success.

**Analysis:** this is a race bug caused by separating verification from writing. Use atomic `UPDATE ... WHERE unused ... RETURNING` and update the credential **in the same transaction**. Test with two concurrent workers.

### Scenario E: Token Used After Password Changed Elsewhere

Token R is issued when `credential_version=4`. Later, the user changes their password in settings, bumping version to 5, while R has not yet expired.

**Analysis:** R must not overwrite the new password. Check version inside the reset transaction; because it is no longer 4, the CAS update fails and rolls back. You can also revoke remaining tokens immediately on password change for clarity.

### Scenario F: Duplicate Confirmation Emails on Retry

The reset transaction committed, yet the email worker hits a network error and retries, so the user receives two "Password has been reset" notices.

**Analysis:** this can be a **duplicate notification side effect**, not proof the credential was updated twice. Outbox workers need idempotency/retry bounds and delivery tracking; **token single-use** must still be enforced in the password-change transaction.

### Scenario G: Link Leaked via Analytics

The reset page embeds a third-party analytics script that sends the current URL (containing the token) as `page_location`. The token leaks before the owner submits POST.

**Analysis:** one-time use cannot block someone who steals the token and uses it **before** the legitimate owner. Keep tokens out of analytics/Referer/logs, restrict third-party scripts, enforce HTTPS, and apply proper browser headers.

## 17. One-Time-Use Implementation Checklist

- [ ] Reset tokens generated via **CSPRNG**, high entropy (e.g., 32 random bytes), never built from email/timestamp/counter.
- [ ] Tokens bound server-side to **account, purpose, expiration, and state**.
- [ ] For long random tokens, only store an appropriate **digest/HMAC** in the DB; raw tokens never appear in logs, telemetry URLs, or unnecessary backups.
- [ ] Distinguish random token hashing (where SHA-256 can work) from **user password hashing** (requiring a salted, costed KDF).
- [ ] **GET link open does not consume** the token; POST setting the new password is the confirmation step.
- [ ] Use **atomic claim** (such as `UPDATE ... WHERE unused ... RETURNING`) instead of separate `SELECT` then update.
- [ ] Consume the token, update the password hash, bump version, and write audit/outbox events in **one transaction**.
- [ ] New passwords always hashed with approved Argon2id/scrypt/bcrypt/PBKDF2, **fresh salt**, and policy cost.
- [ ] Reject used/expired/revoked tokens; block tokens issued before a credential change via versioning or equivalent policy.
- [ ] Never issue a session or report success when the transaction failed or commit outcome is uncertain.
- [ ] Enforce rate/size/concurrency limits before KDF work to prevent brute force and DoS; throttle reset email requests to stop spam.
- [ ] Reset page avoids third-party trackers, scrubs tokens from logs/Referer, enforces HTTPS, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store`.
- [ ] Post-reset, handle remaining tokens, sessions/refresh tokens, security notifications, and audit logs per policy.
- [ ] Automated tests cover sequential replay, concurrent POSTs, rollback, commit-unknown, scanner GETs, and boundary-time expiry.
- [ ] Public responses for nonexistent/used/expired tokens hide unnecessary details while internal metrics classify failures.

**Conclusion:** *One-time use* is not merely setting `used = true` after a button click. It is an **atomic guarantee**: one recovery proof may authorize **at most one successful password change**, regardless of replays, races, timeouts, or worker retries. Combine unpredictable random tokens, TTLs, strict scope, safe digest storage, atomic token consumption plus credential updates, Argon2id or an approved KDF for the **new password**, session revocation, and secret-free monitoring to protect the entire password reset workflow.
