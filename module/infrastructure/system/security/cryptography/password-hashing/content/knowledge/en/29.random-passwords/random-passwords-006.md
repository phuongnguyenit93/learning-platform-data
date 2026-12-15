# Initial credential

An **initial credential** is authentication material issued or established **for the first time** so a user can begin using an account before they have a personal password or long-lived sign-in method. Examples include an administrator pre-creating an account for a new employee, a system sending a password-setup invitation, or a device/service requiring an initial access-provisioning flow.

This is an especially sensitive moment. The system must answer two questions simultaneously: **Who is authorized to activate this account?** and **How will the initial secret be generated, delivered, verified, consumed, and replaced?** Even a highly random initial password becomes insecure if sent over an eavesdroppable channel, shared across accounts, or allowed to log in indefinitely.

The **"Initial credential"** lesson belongs to the **Random passwords** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. We will design the lifecycle of temporary passwords, password-setup invitations, and activation proofs; practice using CSPRNGs, salts, Argon2id, and consistent database updates; and compare with bcrypt, scrypt, and PBKDF2 while protecting logins against both online and offline guessing.

> **Design principle:** Prefer a **private secret-setup invitation** or identity-provider authentication over issuing a **shared default password**. If a temporary password must be issued, it must be **uniquely randomized per account**, limited in validity, restricted in privileges, safely replaced after first verification, and never stored in plaintext in databases or logs.

## 1. What an initial credential is and is not

The word "credential" covers several kinds of authentication evidence. During onboarding, distinguish:

| Type | Function | Storage and management | Long-lived password? |
| --- | --- | --- | --- |
| **Random temporary password** | Lets the recipient enter the account-setup step | Stored via password KDF with salt; TTL, temporary state, session controls | **No** |
| **Invitation / activation token** | Proves authority to redeem **an invitation** or complete a specific setup step | Long CSPRNG token, stored as digest/HMAC, bound to account/purpose/TTL/single-use | **No** |
| **User-chosen password** | Ongoing logins | Argon2id/scrypt/bcrypt/PBKDF2 with unique salt, cost, and metadata | **Yes**, until changed/reset |
| **Passkey or IdP credential** | Asymmetric or SSO authentication | Bound public key/identifier and metadata; private secret managed by device/IdP | Not an internal password |
| **Short OTP code** | Verifying a specific step, such as email or MFA | Short lifetime, attempt limits, scope, protected stored value | **No** |
| **Identical default password for all accounts** | "Convenient" for bulk provisioning | Creates a shared secret, hard to revoke per individual | **Should not be used** |

A URL containing an activation token is **not** a regular login password, even though both act as *bearer secrets* during certain steps. Systems must never pass activation tokens to the login endpoint as active passwords, nor treat short OTPs as permanent passwords.

### 1.1. Real-world use cases

1. **New employee:** HR verifies the employee and provisions an account; the employee needs a way to set up a password or SSO without admins knowing the final secret.
2. **Invited customer:** An organization owner invites someone to a workspace; email receives the activation link, while the system controls who gets access and when.
3. **Accounts created via admin API:** An integration bulk-provisions accounts and must not be able to read every user's password.
4. **Recovery after mis-issued credentials:** An invitation or temporary password leaks and must be revoked and re-issued.
5. **Migrating from legacy systems:** Previously used default passwords or non-expiring temporary passwords; the new system must enforce personal secret setup and retire legacy mechanisms.

Not every system needs an initial password. With SSO or passkeys, forcing an internal password can **expand** the attack surface for no benefit.

## 2. Security problem: "bootstrap trust"

Once a user has a valid password, the server verifies it against a stored hash. However, when an account **has no personal password yet**, the server must rely on other proof to determine who has the right to set the first secret.

```text
Unactivated account
        |
        v
  Prove invitation / initial authorization
        |
        v
  Set personal password or bind passkey/IdP
        |
        v
  Protect sessions, MFA, and subsequent authentications
```

Note carefully: **the invitation channel does not automatically prove every identity attribute**. Receiving an email may prove control over that mailbox at that moment, yet does not always prove the person is the named employee, device owner, or organization-approved user. High-privilege accounts require proper **identity proofing** or verification through an independent channel.

### 2.1. Threat model

| Adversary / condition | Risk | Key control |
| --- | --- | --- |
| Knows shared default password | Gains access to many accounts before passwords are changed | Never use shared secrets; unique per account |
| Intercepts email or invitation link | Uses token before the legitimate recipient | Short TTL, one-time use, extra verification for high risk |
| Admin knows temporary password | Could log in as the user without controls | Prefer invitation tokens/SSO, auditing, and restricted provisioning privileges |
| Guesses temporary password via API | Online brute force, especially if password is short | CSPRNG, rate limiting, MFA/step-up, backoff |
| Steals hash table | Offline password guessing | Password KDF, unique salt, and reasonable cost |
| Two concurrent activation requests | Both race to set the password | Atomic consume/CAS, transaction, credential version |
| Logs contain init token/password | Secret copied into observability stack | Redaction; never log requests/URLs/tokens |
| Email scanner pre-fetches link | Token consumed before the user opens it | **GET must never activate or consume** |
| Pending account holds broad privileges | Adversary exploits unfinished invitation for access | Pending state grants no full sessions |

## 3. Choosing an initial provisioning model

The three common models do not provide equivalent assurance.

### 3.1. Model A: Invitation for the user to set their own password

The server creates an **unactivated** account, issues an unpredictable random token, and sends the invitation to an approved channel. The recipient opens the activation page, satisfies policy-required proof, enters **their own new password**, and the server consumes the token **in the same transaction** that stores the new hash and updates account state.

```mermaid
flowchart TD
    A[Admin creates pending account] --> B[Generate invitation token via CSPRNG]
    B --> C[Store digest, account, purpose, expiry]
    C --> D[Deliver invitation via approved channel]
    D --> E[GET opens page: do not consume]
    E --> F[POST token + new password]
    F --> G{Proof and policy pass?}
    G -->|No| H[Reject safely; do not write credential]
    G -->|Yes| I[Hash new password with Argon2id + fresh salt]
    I --> J[Transaction claims token + CAS credential]
    J -->|Commit| K[Activate per policy, revoke old links]
    J -->|Fail| L[Rollback/reconcile; never issue session]
```

**Benefits:** neither the account creator nor the mail carrier needs to know the long-lived password. The token is scoped strictly to **activation**, with TTL and one-time semantics. This is usually much cleaner than emailing temporary passwords.

**Limitations:** whoever captures the token before use can try activating instead of the recipient. Therefore, invitations must bind tightly to the account, purpose, delivery channel, and extra verification commensurate with privileges. Using an invitation link alone does not completely solve recipient identity proofing.

### 3.2. Model B: Random temporary password, forced change on first use

Some systems cannot support invitation links immediately, or require entering credentials on a legacy UI. In that case, use a **unique temporary password**:

1. Generate a sufficiently random password from a **CSPRNG**, unique per account.
2. Deliver to the recipient over a **security-reviewed channel** with limited retention.
3. Store only the **encoded password hash** in the DB—never store plaintext for admins to look up.
4. Mark account/credential state `TEMPORARY`, with `expires_at` and attempt limits.
5. Upon correct temporary password entry, grant only a **restricted authentication state** to set a new password, never a full-access session.
6. Hash the new password with a fresh salt, update conditionally, and invalidate the temporary credential.
7. Apply MFA/step-up and session policies before enabling full access.

**Note:** if a temporary password lets a user reach the full application before changing it, "force change at next login" easily degrades into a **UI flag** rather than a real security boundary. Access must be blocked at the **server**, not merely by redirecting the frontend to a change-password page.

### 3.3. Model C: SSO/passkey without internal passwords

If identities are managed by an IdP or users have passkeys, the system can provision an account and require authentication at the IdP or completing passkey registration. There is no default reason to create an extra shared password. Bind the external subject to the internal account securely; handle email changes, offboarding, and lost devices.

### 3.4. Decision comparison

| Criterion | Invitation token | Random temporary password | SSO/passkey |
| --- | --- | --- | --- |
| Operator knows long-lived password? | No | No, if forced to set personal password | No internal password |
| Initial secret | Scoped, one-time random token | Random password, temporary state | IdP/passkey proof |
| Must store password hash at account creation? | Not yet | **Yes** | No internal password hash |
| Anti-replay mechanism | Atomic token consumption | Invalidate temp hash via CAS/version and restrict sessions | Per IdP/passkey protocol |
| Integration complexity | Needs invitation/activation endpoints | Needs state machine and first-use flow | Depends on IdP/device |
| Initial channel risk | Link may leak | Temp password may leak in transit | Phishing/identity binding/device depending on mechanism |

## 4. Generating initial credentials: CSPRNG required

Never generate initial secrets using:

- `random.random()` or RNGs not designed for cryptography;
- timestamps, emails, employee IDs, or `username + year`;
- a shared template like `Welcome2026!`;
- predictable strings derived from auto-incrementing IDs;
- password hashes or session tokens repurposed as temporary passwords.

A **CSPRNG** supplies unpredictable bytes. In Python, the `secrets` module is appropriate for generating application-level cryptographic random values.

### 4.1. Generating random temporary passwords with `secrets.choice`

If a legacy interface requires typing passwords manually, you can use an unambiguous alphabet avoiding `0/O` or `1/l/I`. For example:

```python
import secrets

HUMAN_FRIENDLY_ALPHABET = (
    "ABCDEFGHJKLMNPQRSTUVWXYZ"
    "abcdefghijkmnpqrstuvwxyz"
    "23456789"
)


def generate_temporary_password(length: int = 24) -> str:
    if not 20 <= length <= 64:
        raise ValueError("Unsupported temporary password length")
    return "".join(
        secrets.choice(HUMAN_FRIENDLY_ALPHABET)
        for _ in range(length)
    )


temporary_password = generate_temporary_password()
# Return only via protected delivery channel. Never print/log real values.
assert len(temporary_password) == 24
```

**`secrets.choice` avoids naive hand-rolled modulo**, reducing bias when picking characters. This alphabet has 24 uppercase + 24 lowercase + 8 digits, i.e., **56 choices** per position. Over 24 independent positions, nominal entropy is:

\[
H=24\log_2(56)\approx139.4\text{ bits}.
\]

This calculation applies to a **genuinely random generator**, not human-invented passwords. Character count and alphabet can vary with UI constraints, provided sufficient random space is maintained without forcing predictable structural rules.

### 4.2. Generating invitation tokens as Base64url

When a user simply clicks a link, using a long random token is often simpler:

```python
import secrets


def generate_invitation_token() -> str:
    # 32 random bytes => 256 bits of nominal entropy.
    # token_urlsafe encodes as Base64url; it does not encrypt the token.
    return secrets.token_urlsafe(32)


invitation_token = generate_invitation_token()
assert len(invitation_token) == 43  # 32 bytes Base64url without padding
```

**Token entropy** comes from the 32 random bytes, not the 43-character encoded length. Base64url merely encodes the secret for text/URLs. Anyone obtaining a copy of the token before expiration or consumption can attempt to use it.

### 4.3. Do not confuse initial tokens with user passwords

For a **user-chosen password**, input entropy is often low, requiring a dedicated password KDF. For a **256-bit CSPRNG invitation token**, the database can store a **SHA-256 digest** for lookup instead of plaintext, since preimages from such a huge random space are infeasible. These are two distinct threat models:

| Data | Recommended storage | Why |
| --- | --- | --- |
| User password | Argon2id/scrypt/bcrypt/PBKDF2 + salt and work factor | Slows down offline guessing of predictable secrets |
| Temporary password used via password verifier | Password KDF + salt, scheme version, and `TEMPORARY` state | Shares a controlled verification path, avoiding a plaintext store |
| 32-byte random invitation token | SHA-256 digest or HMAC with a properly managed key | Fast digest lookup; raw token still kept confidential |
| 6-digit OTP | Protected storage, attempt limits, TTL, and scope; consider HMAC | Space is only one million values; unsalted fast hash is inadequate if DB leaks |

**Never use `SHA256(password)` as password storage** merely because SHA-256 is used to store invitation tokens.

## 5. Delivering initial credentials safely

This is typically the weakest link in the workflow. Generating a 256-bit random string will not help if the backend sends it to the wrong person or writes it to logs.

### 5.1. Delivery channels and assurance levels

| Channel / measure | Risk assessment | Notes |
| --- | --- | --- |
| Invitation link to verified organizational email | Usable for many ordinary systems | Mailboxes can be compromised; add proofing for sensitive accounts |
| Temporary password sent over ordinary email | Risky because secret is stored and forwarded in mail | **Not preferred**; if forced, evaluate risk, enforce short TTL, and grant only temp rights |
| Temporary password delivered via managed secure channel | Can reduce risk | Verify exact recipient and avoid long-term plaintext retention |
| Sending username and temp password in one unprotected message | Easily exploited if message leaks | Avoid |
| SSO/passkey at IdP or trusted device | Eliminates temporary passwords entirely | Needs account linking and lost-device handling |
| Initial password recorded in tickets, public chat, or spreadsheets | Creates hard-to-revoke secret copies | Avoid |

An "out-of-band" channel increases security only if it is **truly independent and controlled**. Sending two halves of a secret over two channels that both land in the same compromised mailbox does not create two independent factors.

### 5.2. Activation links and browser/email scanners

Email security scanners, link-previewers, or browsers may send **GET** requests to an invitation before the user clicks it. Therefore:

- **GET** must only render the page or run preliminary checks—**never consume the token** or auto-activate the account.
- Only an explicit **POST confirmation** passing policy checks may mutate credentials.
- Tokens must not leak via `Referer`, third-party analytics, reverse-proxy access logs, or full URL traces.
- Use HTTPS, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` for sensitive pages, and restrict third-party scripts.
- You may strip the token from the visible URL after safe ingestion, without moving it into `localStorage` or unprotected telemetry.

An invitation should represent **one purpose only**: creating an initial credential for a specific account. Never reuse it as a reset token, email verification token, and session token.

## 6. Account state and initial credential lifecycle

Never rely solely on a `password_hash` column without knowing whether the record is **temporary** or **activated**. Systems need an auditable state model.

```mermaid
flowchart TD
    A[PROVISIONED / unactivated] --> B{Onboarding model}
    B -->|Invitation| C[INVITED / active token]
    B -->|Temporary password| D[TEMPORARY_CREDENTIAL]
    C --> E[Verify invitation and choose new password]
    D --> F[Verify temporary password, restricted session]
    F --> E
    E --> G[Transaction commits new credential]
    G --> H[ACTIVE after required policies/MFA]
    C --> I[EXPIRED or REVOKED]
    D --> I
    I --> J[Re-issue via proofed workflow]
```

Account state and credential state can be **two independent attributes**; for example, an account can be `PENDING_ACTIVATION` while its invitation has expired. Never assume an account is `ACTIVE` merely because an invitation page was opened or a temporary password was entered.

### 6.1. Key invariants

\[
\begin{aligned}
\text{Expired/used initial credential}&\Rightarrow\text{cannot activate again},\\
\text{Onboarding incomplete}&\Rightarrow\text{no full session},\\
\text{New credential stored}&\Rightarrow\text{hash + fresh salt + appropriate cost},\\
\text{Two requests using same proof}&\Rightarrow\text{at most one commit},\\
\text{DB commit unconfirmed}&\Rightarrow\text{never report success}.
\end{aligned}
\]

These invariants must be enforced at the **server, database, and session layers**, not merely with a frontend "Continue" button or force-change screen.

### 6.2. First-use differs from "normal password change"

When changing a password on an `ACTIVE` account, the user proves their **current password** and picks a new one. During first-use:

- With an invitation token, they **have no current password yet**; never ask for a nonexistent password.
- With a temporary password, the server **verifies the temporary password**, yet grants only **permission to set a new password**, never treating it as a standard login session.
- With passwordless/SSO, proof is the corresponding method; never pretend an invitation token is an internal password.

## 7. Storing initial password hashes and metadata

For a **temporary password**, the system should still store a self-describing password hash such as an Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

This string illustrates **structure** only, not a usable record. The hash carries scheme, version, parameters, salt, and digest; it **does not inherently carry** `TEMPORARY` state, expiration, or session privileges. Those properties belong in server-managed metadata.

### 7.1. Minimalist table model

```sql
-- PostgreSQL-like pseudocode to illustrate constraints.
CREATE TABLE account_credentials (
    account_id          UUID PRIMARY KEY,
    password_hash       TEXT,
    credential_version  BIGINT NOT NULL DEFAULT 0,
    credential_state    TEXT NOT NULL
                        CHECK (credential_state IN (
                            'NONE', 'TEMPORARY', 'ACTIVE'
                        )),
    temporary_expires_at TIMESTAMPTZ,
    changed_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT credential_state_consistency CHECK (
        (credential_state = 'NONE'
            AND password_hash IS NULL
            AND temporary_expires_at IS NULL)
        OR (credential_state = 'TEMPORARY'
            AND password_hash IS NOT NULL
            AND temporary_expires_at IS NOT NULL)
        OR (credential_state = 'ACTIVE'
            AND password_hash IS NOT NULL
            AND temporary_expires_at IS NULL)
    )
);

CREATE TABLE onboarding_invitations (
    invitation_id          UUID PRIMARY KEY,
    account_id             UUID NOT NULL
                           REFERENCES account_credentials(account_id),
    token_digest           BYTEA NOT NULL UNIQUE,
    issued_version         BIGINT NOT NULL,
    purpose                TEXT NOT NULL DEFAULT 'initial_setup'
                           CHECK (purpose = 'initial_setup'),
    issued_at              TIMESTAMPTZ NOT NULL,
    expires_at             TIMESTAMPTZ NOT NULL,
    consumed_at            TIMESTAMPTZ,
    revoked_at             TIMESTAMPTZ,
    CONSTRAINT invitation_expiry_valid
        CHECK (expires_at > issued_at)
);
```

**This is an illustrative schema**, omitting the accounts table, enterprise onboarding constraints, outbox, rate limiting, sessions, org/role management, and full audit policies. For invitation-only accounts, `password_hash` starts as `NULL` in state `NONE`; thus you never need a **dummy password** or hash of an empty string.

### 7.2. Fields requiring enforcement

| Metadata | Why is it needed? |
| --- | --- |
| `credential_state` | Distinguishes accounts without passwords, with temporary passwords, and activated |
| `credential_version` | Prevents concurrent requests from overwriting a newly set credential |
| `temporary_expires_at` | Blocks expired temporary passwords without relying on cleanup jobs |
| `token_digest` | Looks up invitations without storing plaintext tokens |
| `purpose` | Prevents password-creation tokens from being used on other APIs |
| `consumed_at` / `revoked_at` | Prevents replay and enforces single-use/revocation |
| `issued_version` | Invalidates invitations if the credential changed after issuance |

**Encoded hashes** must be stored intact; never reuse a legacy bcrypt `VARCHAR(60)` column that truncates Argon2id PHC strings. New hashes use fresh random salts; for optional peppers/HMACs, keys must be managed separately from the DB with a rotation policy.

## 8. Python example: issuing a temporary password with Argon2id

This example uses `argon2-cffi` (`python -m pip install argon2-cffi`). Illustrative parameters must be **benchmarked in the real deployment environment**, balancing RAM/CPU, latency, and concurrent KDF calls. The snippet creates credentials at the service layer only, omitting delivery or DB writes.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.low_level import Type


password_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB; illustrative only
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


@dataclass(frozen=True)
class NewTemporaryCredential:
    secret_for_one_time_delivery: str
    encoded_hash_for_database: str
    expires_at: datetime


def issue_temporary_credential(
    now: datetime,
) -> NewTemporaryCredential:
    if now.tzinfo is None:
        raise ValueError("Expected timezone-aware datetime")

    secret = generate_temporary_password(length=24)
    encoded_hash = password_hasher.hash(secret)
    return NewTemporaryCredential(
        secret_for_one_time_delivery=secret,
        encoded_hash_for_database=encoded_hash,
        expires_at=now + timedelta(minutes=20),
    )


example = issue_temporary_credential(datetime.now(timezone.utc))
# secret_for_one_time_delivery lives briefly in memory
# for delivery over a controlled channel; NEVER log/print/save to DB.
assert example.encoded_hash_for_database.startswith("$argon2id$")
```

**Important:** this DTO temporarily holds plaintext because the system must perform **one-time delivery**. In real apps, restrict the lifetime and access of this variable; avoid serializing the entire DTO into logs, message queues, event buses, or error reports. Never reconstruct a temporary password from its hash if a user reports losing it; **revoke and issue a new one** via a verified flow.

### 8.1. Verifying temporary passwords

```python
from enum import Enum, auto

from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class TemporaryVerifyResult(Enum):
    MATCH = auto()
    MISMATCH = auto()
    UNAVAILABLE = auto()


def verify_temporary_password(
    supplied_password: str,
    *,
    encoded_hash: str,
    expires_at: datetime,
    credential_state: str,
    now: datetime,
) -> TemporaryVerifyResult:
    if credential_state != "TEMPORARY" or now >= expires_at:
        return TemporaryVerifyResult.UNAVAILABLE

    if not encoded_hash.startswith("$argon2id$"):
        return TemporaryVerifyResult.UNAVAILABLE

    try:
        password_hasher.verify(encoded_hash, supplied_password)
        return TemporaryVerifyResult.MATCH
    except VerifyMismatchError:
        return TemporaryVerifyResult.MISMATCH
    except (InvalidHashError, VerificationError, MemoryError, OSError):
        return TemporaryVerifyResult.UNAVAILABLE
```

In common versions of `argon2-cffi`, `VerifyMismatchError` is a subclass of `VerificationError`. Thus you must catch **mismatch before** general verification errors. `UNAVAILABLE` here groups expired/invalid-state/invalid-hash/KDF-failure to emphasize **denying access**; production code must distinguish internal causes accurately rather than counting all failures as wrong passwords or incrementing mismatch counters.

**This is not yet a production endpoint:** you still need input-size limits before the KDF, hash-metadata parsers/allowlists, rate limiting, anti-enumeration, account/session checks, and **atomic state updates in the DB**. Checking `now < expires_at` in application code does not replace expiration predicates at write time.

### 8.2. Why still use Argon2id for highly random temporary passwords?

A temporary password may have high entropy, yet it is processed as a **password verified through an API**; sharing the same password-hashing standard keeps design, DB access, and migration logic consistent. Never carve out an exception to **store plaintext** or use plain SHA-256 for passwords just because a temporary password is random.

For 256-bit random invitation tokens needing only lookup, a SHA-256 digest can fit as distinguished in section 4. **Never use that distinction to mix both secret types into one table and one verifier without scheme/version separation.**

## 9. Invitation tokens: storing digests and single-use consumption

Example digest creation for a random token:

```python
import hashlib
import secrets


def create_invitation_material() -> tuple[str, bytes]:
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode("ascii")).digest()
    return token, digest


delivered_token, stored_digest = create_invitation_material()
assert len(stored_digest) == 32
# Only stored_digest goes into the DB; delivered_token is solely for delivery.
```

Tokens must bind to the **exact account, exact purpose, TTL, state, and credential version**. Even though the digest does not allow recovering a 256-bit random token, the **raw token** in the URL/email remains a secret to protect prior to consumption.

### 9.1. Atomic claim inside a transaction

Do not do:

```text
SELECT invitation WHERE consumed_at IS NULL
UPDATE credential SET password_hash = new_hash
UPDATE invitation SET consumed_at = now
```

Without a single transaction and atomic update predicates, two requests could both observe an unused invitation and attempt to set separate passwords. SQL pseudocode:

```sql
BEGIN;

-- 1. Claim the token only while still valid.
UPDATE onboarding_invitations
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :token_digest
  AND purpose = 'initial_setup'
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING invitation_id, account_id, issued_version;

-- If not exactly one row: ROLLBACK; do not create credential.

-- 2. Use DB-returned account_id/issued_version; never trust
--    client-supplied account_id.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    credential_state = 'ACTIVE',
    temporary_expires_at = NULL,
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :issued_version
  AND credential_state = 'NONE'
RETURNING credential_version;

-- If not exactly one row: ROLLBACK step 1's claim as well.
-- Revoke other invitations and write audit/outbox if policy requires.

COMMIT;
```

This is **multi-statement pseudocode**; the application must inspect `RETURNING` results and roll back if conditions fail. Never run statements separately and assume they form a transaction. Real account/role privileges may require extra verification before transitioning to `ACTIVE`, instead of immediately enabling full permissions as in this example.

### 9.2. How must the new password be created?

The activation flow needs to:

1. Validate new-password policy: length, no truncation, consistent Unicode, common/breached password lists.
2. Compute an **Argon2id encoded hash** with a **fresh salt** and benchmarked cost—or another policy-approved KDF.
3. Claim the valid invitation token and update the credential by version **in the same transaction**.
4. Post-commit, revoke remaining invitations, apply session/MFA controls, and emit a secure notification.

If the new password is rejected for being too short or breached, **do not consume** the invitation as a completed setup. If the transaction fails before commit, roll back both the token claim and the password update.

## 10. First-use of a temporary password: blocking replay and over-broad privileges

Temporary passwords can be submitted to a dedicated endpoint, e.g., `POST /auth/temporary-credential`. After the verifier matches, the server should not return a full access token yet. It can create a **limited onboarding session** bound to:

- the account and current credential version;
- the sole purpose of setting a new password / completing mandatory MFA steps;
- a very short lifetime;
- permitted attempt counts and actions;
- `TEMPORARY` state still requiring re-verification upon completion.

```text
TEMPORARY hash + TTL
        |
        v
temporary password verified successfully
        |
        v
ONBOARDING-ONLY context (no standard app privileges)
        |
        v
enter new personal password + policy + MFA if needed
        |
        v
new Argon2id hash + fresh salt
        |
        v
CAS UPDATE on version/state/TTL
        |
        v
invalidate temp password, bump credential_version,
revoke old onboarding sessions, and finish activation
```

### 10.1. CAS transition from TEMPORARY to ACTIVE

```sql
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    credential_state = 'ACTIVE',
    temporary_expires_at = NULL,
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_state = 'TEMPORARY'
  AND temporary_expires_at > CURRENT_TIMESTAMP
  AND credential_version = :expected_version
  AND password_hash = :expected_temporary_hash
RETURNING credential_version;
```

If the updated row count is **0**, the account may already have been activated, canceled, expired, or modified by another request. **Never remove the version predicate** to "retry until it succeeds"; evaluate current state and require re-authentication if necessary.

**One-time semantics:** post-commit, the temporary hash is **replaced by the personal password's hash** and the state is no longer `TEMPORARY`. Repeated requests using the temporary password cannot enter the active flow. If a limited session was created before commit, it must not automatically elevate to a full session without verifying state and credential version.

### 10.2. Should normal login with a temporary password be allowed?

No. If forced to support it for compatibility, restrict privileges via **server-side authorization**, enforce TTL, require appropriate MFA/step-up, and block sensitive endpoints until the password is changed. A "must change" flag checked only in the UI and ignored by other APIs is insufficient.

## 11. Expiration, revocation, re-issuance, and recovery

### 11.1. TTL is a usage condition, not just a cleanup job

Storing `expires_at` in the DB without checking it during use is a bug. Expiration cleanup jobs can lag, workers can crash, or rows may remain cached; the **server must check expiration at claim/verify time**.

Exact lifetimes depend on delivery channel, account sensitivity, and UX. For instance, a temporary password TTL of tens of minutes is an **illustrative configuration**, not a universal rule across all organizations. For longer-lived invitations, consider extra proofing/step-up and minimal pending privileges.

### 11.2. Re-issuance does not mean viewing the old secret

Because the database holds only hashes or digests, support teams cannot **read back** old temporary passwords or tokens. When re-issuance is needed:

1. Verify the requester via an independent, properly authorized procedure.
2. Revoke active credentials/invitations per policy.
3. Generate a **new value via CSPRNG** and store the new hash/digest.
4. Increment credential version or apply an equivalent invalidation mechanism for older issuances.
5. Deliver over an approved channel; write an audit log without plaintext.
6. Rate-limit re-issuance requests to prevent spam and harassing victims.

Never allow unauthenticated callers to repeatedly resend invitations to **indefinitely invalidate** a legitimate user's active link. Responses for nonexistent vs. pending emails must prevent account enumeration.

### 11.3. Post-activation: temporary credentials must lose all validity

Deleting files/memos containing temporary passwords is only part of it. The system must ensure the temporary password **can no longer verify for access**, onboarding sessions are revoked, older invitation links cannot overwrite the active password, and audits record the transition.

Never retain temporary passwords as a `backup_password`, `emergency_password`, or non-expiring secondary hash, as that creates an unmanageable backdoor login path.

## 12. Why not treat a temporary password like a reset token?

Both mechanisms may guide a user to a password-creation page, yet their **contracts** differ:

| Property | Temporary password | Invitation / reset token |
| --- | --- | --- |
| User types it in a password form? | Usually yes | Usually in a link or dedicated code |
| Verification method | Password KDF verify against stored hash | Digest lookup/claim by random token |
| Attempt-based rate limiting | Required since password-guessing endpoint exists | Needed against token guessing, spam, and DoS |
| Scope | Onboarding/first-use only, no full session | Purpose-bound credential setup/reset only |
| Atomicity at completion | CAS replaces hash and state/version | Consume token + update credential in transaction |
| Reusable after completion? | **No** | **No** |

Never build an endpoint that says "if login password fails, check if the string is a reset token." Mixing multiple secret types inside one verifier creates **downgrade, logic bypass, and auditing risks**.

## 13. What does a password KDF still protect when initial credentials are very random?

Hash storage systems must assume the database could be stolen. An adversary then holds **hashes, salts, and metadata**, and can test candidates offline free of API rate limits.

| Algorithm | Key point | Role in initial credentials |
| --- | --- | --- |
| **Argon2id** | `m/t/p`, memory-hard; generally preferred for new password storage | Hashes both temporary and long-lived passwords with unique salts and benchmarked cost |
| **scrypt** | Parameters `N/r/p`, memory-hard | Approved choice in suitable systems; store full metadata |
| **bcrypt** | Cost and salt in format; note many implementations have an effective ~72-byte limit | Can handle legacy accounts; prevent silent truncation/verify byte limits |
| **PBKDF2-HMAC** | PRF, iterations, and salt; mainly CPU cost | Usable in matching environments/policies with sufficiently strong parameters |
| **Raw MD5/SHA-1/SHA-256** | Fast hashes not designed as password KDFs | **Never use to store passwords**, including temporary passwords |

A unique random **salt** per hash makes identical passwords across two accounts yield different hashes, defeating precomputation reuse. **Work factor** raises the cost per guess. A **random initial password** shrinks the odds of guessing a candidate upfront. These three factors solve **distinct problems**.

### 13.1. Fresh hash when the user completes first-use

Once the user sets their personal password:

- Generate a **fresh salt**—never reuse the temporary password's salt.
- Use the **current password hashing policy**, rather than blindly copying a legacy account's old scheme/cost.
- Store the self-describing encoded hash and Unicode/input profile metadata per policy.
- Increment credential version, update state via CAS, and enforce session revocation.
- Do not allow a weak personal password merely because it is long; screen against breached-password lists or matching policies.

### 13.2. Work factors and DoS risk during onboarding

For example, Argon2id configured with `memory_cost=65536 KiB` equates to **64 MiB** of working RAM per KDF call. With 16 concurrent verify/hash calls, parameter RAM approaches:

\[
16\times64\text{ MiB}=1024\text{ MiB}=1\text{ GiB}.
\]

This excludes runtime, buffers, and other workers. It is a **learning estimate**, not a blanket recommended configuration. Invitation/temporary-login endpoints need **input-size bounds, rate limiting, and concurrency/admission control**, never allowing unbounded hashing merely because an account is unactivated.

Never solve overload by **automatically lowering the work factor**, storing new passwords as raw SHA-256, or accepting temporary plaintext. When hashing/verifying cannot proceed reliably, **fail closed** and return a safe service error.

## 14. Common mistakes in initial-credential flows

| Design flaw | Consequence | Fix |
| --- | --- | --- |
| Every account gets `Welcome2026!` | One leaked secret opens many accounts | CSPRNG and unique secrets; better yet, invitations/SSO |
| Generating secrets from timestamp/user ID or `random.random()` | Guessable | `secrets` or a trusted CSPRNG |
| Sending temp passwords via ordinary email unvetted | Plaintext sits in mailboxes and copies | Prefer invitations, secure channels, and short lifetimes |
| Storing plaintext temp passwords for admin lookup | DB/support tool leak directly exposes credentials | Store Argon2id/salt; re-issue if lost |
| No TTL or one-time enforcement | Temporary secret becomes a backdoor login | Expiry, revocation, CAS, and state machine |
| GET invitation activates immediately | Scanners/previewers accidentally consume it | GET never consumes; POST confirms |
| Temporary password accepted by all APIs | Holder of temp secret gets full rights | Server-side limited onboarding authorization |
| Only redirecting UI to a change-password screen | Direct API calls bypass the restriction | Enforce account/credential state in the backend |
| Using plain SHA-256 for human-chosen passwords | Fast offline cracking if DB leaks | Password KDF with salt and work factor |
| Using Argon2id per lookup of a long token with no limits | Needless RAM/CPU usage, DoS vector | Fast digest lookup for high-entropy tokens plus rate limits |
| Claiming token and writing hash in separate transactions | Token lost without credential update or races | Atomic transaction + rollback |
| Skipping version check at first-use | Concurrent requests overwrite new password | CAS on state/version/hash or token |
| Invitations issued before password change stay valid | Old link can reset the new password | Invalidate by credential version and revoke |
| Treating Redis/DB outages as wrong secret | Wrongly locks accounts and hides ops issues | Separate mismatches from infrastructure errors |
| Logging tokens, passwords, or encoded hashes | Creates an uncontrolled second secret store | Redact at source, least-privilege access |
| Granting full session before MFA completes | Bypasses product authentication requirements | Step-up/MFA and session policy after activation |

## 15. Safe responses and account enumeration

Adversaries can probe emails/usernames to ask "is this account awaiting activation?" Returning different messages for "already invited," "has temporary password," or "email does not exist" leaks user state.

For invitation-resend or recovery-init requests, a public response might be:

> "If the account is eligible, further instructions will be sent via the registered channel."

Internally, operations still distinguish `ACCOUNT_NOT_FOUND`, `INVITATION_ACTIVE`, `INVITATION_EXPIRED`, `TEMP_PASSWORD_MISMATCH`, `HASH_INVALID`, `KDF_FAILURE`, and `CREDENTIAL_STORE_UNAVAILABLE`. Never collapse everything into a single `False` and log every failure as "wrong password."

### 15.1. Beyond uniform messages

Account enumeration can also leak via:

- **HTTP status codes**: 404/409/429 only for real accounts.
- **Response timing**: real accounts trigger KDF verification while fake ones return immediately.
- **Automated emails/messages**: sending extra invitations only for real accounts.
- **Rate-limit thresholds**: real accounts throttled differently by state than nonexistent ones.
- **Redirects/headers**: URLs or status codes revealing `pending`, `temporary`, `active`.

Evaluate full application behavior; if performing dummy verification to balance timing, note it still consumes RAM/CPU and must be DoS-protected.

### 15.2. Messaging when a credential has expired

Guide the user toward a **re-issuance or support flow** without publicly confirming whether the account exists or its exact state. Never expose hash schemes, account-specific TTLs, table names, IdP details, or DB errors in responses. Once a user has proven control of the account, UX can provide more detail per policy.

## 16. Transactions, race conditions, and ambiguous commits

**Races** typically occur when two browsers open an invitation simultaneously or a user submits a form multiple times:

```text
Request A                       Request B
---------                       ---------
Reads valid invitation
                                Reads valid invitation
Prepares hash for password P1
                                Prepares hash for password P2
Writes password_hash(P1)
                                Writes password_hash(P2)
Marks invitation used
                                Marks invitation used
```

Separate precheck-then-write steps let both requests believe they succeeded. **Atomic claim + CAS** in one transaction ensures **at most one request** completes credential setup. For temporary passwords, compare-and-swap on `credential_state`, `credential_version`, and old hash stops late requests from overwriting.

### 16.1. Timeouts around COMMIT

An application sends `COMMIT`, the DB commits, yet the network drops before the ACK returns. In that case:

- Do not claim "activation succeeded" without confirmation.
- Do not assume "password wasn't changed" and blindly retry with a new token/credential.
- Use an **operation ID/idempotency record** or designed reconciliation check to determine state.
- Never let the same token perform a **second credential change** just because the client missed the first response.
- Never issue a full session on an ambiguous commit state.

**Safely replaying the response** for the same reconciled operation does not mean **repeating the side effect**. That is the essence of one-time semantics.

### 16.2. Email and outbox

If an "account activated" notification goes out **before the DB commits**, the user receives an email even if the transaction rolls back. A common pattern is a **transactional outbox**: write account state, credential, and event in the same transaction; a worker sends email post-commit with idempotent retries. An outbox alone does not guarantee exactly-once email delivery, so notifications must not assume a 1:1 correspondence with credential changes.

## 17. Observability and incident response

An onboarding system needs visibility into **how many accounts actually complete setup** and **why others fail**, without collecting secrets.

### 17.1. Useful metrics

| Category | Example | Purpose |
| --- | --- | --- |
| Initial credential issuance | Invitations/temporary passwords issued | Monitor velocity, detect abuse |
| Onboarding completion | Pending-to-active conversion rate, completion latency | Evaluate UX effectiveness |
| TTL and revocation | Expired/revoked/consumed tokens, re-issuance counts | Spot delivery bugs or spam |
| Security | Temp mismatches, token replays, concurrency conflicts | Detect brute force or takeover attempts |
| Hashing | Argon2id latency, KDF OOM, concurrency, memory usage | Protect capacity and tune costs |
| Infrastructure | Ambiguous DB commits, deadlocks, outbox backlog | Troubleshoot operations |
| Data quality | Unsupported hash formats, profile mismatches | Ensure clean migrations |

**Never** use emails, usernames, passwords, or tokens as high-cardinality metric labels. To correlate events to accounts, use access-controlled internal IDs or pseudonymous identifiers per policy.

### 17.2. Safe event log example

```json
{
  "event": "initial_credential_setup",
  "outcome": "ACTIVATION_CONFLICT",
  "credential_kind": "INVITATION_TOKEN",
  "reason_code": "VERSION_CHANGED",
  "correlation_id": "example-request-81",
  "latency_ms": 173
}
```

The payload above is **fictional**. Never log `temporary_password`, `invitation_token`, `token_digest`, password hashes, salts, peppers, session cookies, request bodies, or URLs containing tokens in logs, traces, or crash reports. Audit middleware, SDKs, and APM too—not just your own `logger.info` calls.

### 17.3. Responding to an initial-credential leak

If evidence shows a temporary password or invitation leaked:

1. **Revoke active credentials/invitations** via version/state/revocation—do not just delete an email.
2. Check whether the account was activated or any sessions were created during the suspicious window.
3. Revoke sessions/refresh tokens per policy; require re-authentication and MFA/step-up as needed.
4. Issue a fresh invitation **over a secure, proofed channel**, never restoring the old secret.
5. Investigate the leak vector: email, URL/referrer, logs, support tickets, devices, IdP.
6. Notify the account owner/relevant teams based on impact; never include new secrets in notifications.

If the system's own password hash table leaks, attackers can **guess offline** despite API rate limits. Assess KDF, salt/cost, and scope of exposure, and mandate resets; raising the work factor only for new hashes **does not invalidate old hashes** already in the attacker's possession.

## 18. Practice scenarios

### Scenario A: accounts initialized with a shared password

An app provisions 200 new employee accounts with the same password `Welcome2026!`, forcing a change at first login. Unopened accounts still have access to normal APIs.

**Analysis:** A shared secret opens access to many accounts, and a frontend "must change" flag does not block other APIs. Replace with invitations/SSO or **per-account unique** temporary passwords, enforce TTL/attempt limits, and block all regular privileges **server-side** prior to activation.

### Scenario B: temporary password generated from time

A developer builds an initial password from `email + current_timestamp` and hex-encodes it.

**Analysis:** Inputs are predictable, and hex encoding adds zero entropy. Use `secrets`/CSPRNG with appropriate length; never mix predictable metadata as a secret source.

### Scenario C: reset token accepted as a password

An app accepts an invitation token at `/login` as a password, issuing a full session without setting a personal password.

**Analysis:** Violates token scope and onboarding privilege boundaries. Tokens belong strictly at the onboarding endpoint, bound to account/purpose/TTL/one-time, and **must not grant full sessions**.

### Scenario D: GET activation triggered by email scanner

A system marks an invitation "used" as soon as its URL is fetched. An email security service scans the link before the employee opens it.

**Analysis:** The user can no longer activate despite never setting a password. GET must never consume; only a policy-checked POST confirmation may claim the token and commit credentials.

### Scenario E: two browsers submit the setup form concurrently

Two requests submit the same token, both see it unused; request A writes `hash(P1)`, request B writes `P2`, and both return success.

**Analysis:** Pre-checking `used_at` and updating separately fails under races. Use atomic `UPDATE ... WHERE unused ... RETURNING` and credential-version CAS within **one transaction**. Only one commit may succeed.

### Scenario F: expired temporary password still allows login

The server purges temporary passwords only via a nightly batch job. Because the row isn't deleted yet after TTL expires, the verifier still accepts it.

**Analysis:** Cleanup jobs do not replace checking `expires_at > now`. First-use gates and DB predicates must reject expired entries even while rows remain in the DB.

### Scenario G: support wants to "look up" a temporary password

A user loses their temporary password. Support proposes adding `temporary_password_plaintext` to the DB so they can read it back.

**Analysis:** Never create a plaintext store. Hashing is one-way; handle via requester verification, **revoking the old value and issuing a new one** over a protected channel.

### Scenario H: Argon2id overload during bulk provisioning

A batch job creates thousands of temporary passwords and runs unbounded parallel Argon2id hashes, exhausting system RAM.

**Analysis:** Use queues/admission control, bound KDF concurrency, benchmark RAM/CPU, and handle errors; or use token-digest invitations to avoid unnecessary temporary password hashing. Never lower work factors or store plain SHA-256 user passwords to survive load.

### Scenario I: employee activated account, yet old link still works

Once an account is `ACTIVE` with a personal password, an unexpired old invitation lets someone overwrite the hash because the API ignores `credential_version`.

**Analysis:** Initial tokens must never become password-reset backdoors. Bind `issued_version`, permit updates only from `NONE`/pending states, and **revoke older invitations** upon activation; without proper proof, require a dedicated recovery flow.

## 19. Initial credential test matrix

| Scenario | Expectation |
| --- | --- |
| Generate temporary passwords for two accounts | Distinct values from CSPRNG; independent of username/time |
| Generate 32-byte random invitation token | 43 Base64url chars; 32-byte SHA-256 digest stored |
| Unactivated account | Cannot access `ACTIVE` privileges merely from pending state |
| Valid, unexpired temporary password | Receives onboarding/password-setup access only, no full session |
| Wrong temporary password | Rejected, increments appropriate limiter, credential unchanged |
| Expired temporary password | Rejected even if hash row hasn't been cleaned up |
| Malformed hash or KDF OOM | Fails closed; categorized as operational error, no fake mismatch logged |
| GET on invitation from email scanner | Does not consume token or activate account |
| Valid invitation POST with strong new password | Token consumed, new hash with fresh salt, CAS update and commit |
| New password on breached list | Rejected; invitation not consumed as completed |
| Two POSTs for the same invitation | Only one commits; the second cannot overwrite |
| Two sessions using the same temporary password | Credential version/CAS prevents double activation |
| Revoked invitation token or changed version | Cannot be used to overwrite password |
| Lost ACK after COMMIT | Status ambiguous; reconcile rather than repeating side effect |
| Unauthenticated invitation resend | Rate limiting/anti-enumeration and appropriate proofing |
| SSO/passkey account | No pointless internal password forced |
| Passwords/tokens appear in logs/metrics | **Data-protection test must fail**; strip secret capture |
| DB stores only encoded hash/digest | No plaintext credentials; valid salt/params format |

### 19.1. Race-condition test pseudocode

```text
GIVEN account A has no password and invitation R is ACTIVE
AND issued_version = 0
WHEN two requests concurrently POST R with passwords P1 and P2
THEN only one transaction claiming R commits
AND A's credential_version increments exactly once
AND account credential stores the hash of exactly one password
AND R is CONSUMED and older links are invalid
AND the failing request receives no session or success response
```

### 19.2. Temporary-credential test pseudocode

```text
GIVEN account A is TEMPORARY with valid expires_at
WHEN user verifies the correct temporary password
THEN receives only a time-bounded, restricted onboarding context

GIVEN that context and a valid new password
WHEN DB CAS updates hash and state to ACTIVE successfully
THEN temporary password no longer verifies for first-use access
AND pre-activation sessions/tokens are handled per policy
```

Integration tests should also simulate DB rollbacks, timeouts, concurrent updates, and email worker retries; always use dummy data, never production accounts or passwords.

## 20. Implementation checklist

- [ ] Determine whether users genuinely need a **temporary password** or if safer **invitations/SSO/passkeys** work.
- [ ] Never issue **shared** default passwords; generate unique initial secrets via **CSPRNG**.
- [ ] Explicitly define permissions, scope, account binding, purpose, and lifetime for every initial credential type.
- [ ] Prefer letting **users choose long-lived passwords**; admins never learn final secrets.
- [ ] Never send plaintext passwords/tokens over unvetted channels; never store in spreadsheets/tickets/logs/APM.
- [ ] If using temporary passwords, store **Argon2id/scrypt/bcrypt/PBKDF2** with unique salts and suitable work factors; no plaintext.
- [ ] For long random invitation tokens, store an **appropriate digest/HMAC**, TTL, and one-time state—never confuse with password KDFs.
- [ ] **GET never consumes** invitations; only valid POSTs mutate credentials.
- [ ] New passwords are checked for length, Unicode, breached lists, and hashed with a **fresh salt** before commit.
- [ ] Temporary credentials grant only an **onboarding session**, never full access before policy/MFA completion.
- [ ] Token claim + hash update + credential version/state are **atomically synchronized** via transaction/CAS.
- [ ] Post-activation, old temporary passwords and invitations lose all validity; sessions/refresh tokens follow policy.
- [ ] On re-issuance, verify the requester, revoke old secrets, and generate a new secret; never "view" plaintext.
- [ ] Enforce rate limiting, backoff, input-size bounds, and KDF concurrency control against brute force/DoS.
- [ ] Public responses never leak account existence or pending state, while **internal** logs/metrics accurately classify failures.
- [ ] Handle DB/KDF failures, ambiguous commits, email/outbox errors, and worker retries **without mis-granting access**.
- [ ] Store hashes/metadata in proper formats; never truncate PHC strings or edit costs via string manipulation.
- [ ] Test single-use, TTL, replay, concurrent requests, account activation, KDF errors, log redaction, and session revocation.

**Conclusion:** An **initial credential** establishes **bootstrap trust** between a newly provisioned user and the system. A strong random secret is effective only when **delivered to the right person, bounded in purpose/privileges and lifetime, and consumed or replaced exactly once**. Prefer invitations/SSO where appropriate; if temporary passwords are required, generate them uniquely via CSPRNG, store them as **salted password hashes with work factors**, and withhold full sessions until the user sets a long-lived credential. Combine transactions/CAS, anti-replay, rate limiting, MFA, session management, and secret-free observability to secure the full lifecycle from unactivated account to safe login.
