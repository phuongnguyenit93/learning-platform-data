# Temporary password

A new employee has an account created for them. An administrator issues a temporary password so they can log in for the first time and set their own new password. A few days later, another user forgets their password and support sends a "temporary password" via email. The two situations look similar, yet their risks differ greatly: **anyone who receives the temporary secret can try using it, even if they are not the account owner**. If a system treats a temporary password like a regular password—with no time limit, no access restriction, and no session revocation—a support mechanism can become an account-takeover path.

A **temporary password** is a secret issued for logging in or restoring access during **a short, conditional period**. It must be generated with a cryptographic random number generator, protected in transit and in storage, permitted only an appropriate scope of operations, and replaced or invalidated in a verifiable manner. **In many systems, an activation link or a single-use reset token is a better choice than issuing a temporary password.**

The **"Temporary password"** lesson belongs to the **Random passwords** chapter, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. The module focuses on storing and verifying passwords safely against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; and practicing salts, work factors, hash upgrades, and login protection. This lesson focuses on **creating, issuing, verifying, single-use consumption, replacing, and revoking temporary passwords**, in connection with cryptographic storage and account recovery design.

## 1. Distinguishing temporary passwords from reset tokens, OTPs, and recovery codes

The secrets below **do not share the same purpose or storage mechanism**:

| Secret type | Typical purpose | Usage and expiration | Recommended storage |
| --- | --- | --- | --- |
| **User-chosen or password-manager-generated password** | Long-lived password authentication until changed or revoked | Reusable, paired with MFA and rate limiting | Dedicated password KDF with salt and cost |
| **Temporary password** | Account activation or controlled recovery | Short-lived; used only to perform the password setup/change step per policy | **Password verifier with KDF**, plus status, expiry, and version |
| **Long random reset/enrollment token** | Proves authorization for a single password-setting transaction | Narrow scope, TTL, **single-use**, usually not a full login factor | Digest or HMAC bound to account/purpose; never store raw token |
| **Short OTP** | Verifying a single step or short transaction | Very short lifetime, bounded attempt count, replay protection | Challenge state; strict rate limiting; hash/HMAC mechanism per design |
| **Backup recovery code** | Recovery when losing a normal authentication factor | Pre-issued; each code consumed once | HMAC/digest or secure mechanism matching entropy |

**Key distinction:** a *sufficiently high-entropy random token* can store a fast HMAC/digest and still remain hard to guess if a DB copy leaks. A *human-chosen password* usually has low entropy and must be stored using properly configured Argon2id, scrypt, bcrypt, or PBKDF2-HMAC. A CSPRNG-generated temporary password may have high entropy, yet when used as a **password credential**, aligning it with the current password verifier, salt, and KDF model avoids weak or untested special-case verification paths.

Adding a column named `temporary_password` does not automatically make a secret safe, short-lived, or single-use. **These properties must be enforced server-side**, not solely in the UI.

## 2. When to use and when to avoid?

| Scenario | Usually better alternative | Reason |
| --- | --- | --- |
| Provisioning a new employee with a verified corporate email | Single-use **invitation/enrollment link** + password/passkey setup step | Avoids distributing plaintext passwords; easy to bind TTL and purpose |
| User forgets password of an existing account | **Reset token** or approved recovery workflow | Never replaces credentials on an anonymous request |
| Legacy system only supports first-login via password | Sufficiently random temporary password via controlled channel, **forced change immediately** | Maintains conditional compatibility with a migration plan |
| In-person helpdesk with trusted identity proofing | Temporary credential acceptable if business need is clear | Still must restrict privileges, audit, and keep staff from knowing it long-term |
| Admin wants to "email a new password for convenience" | **Do not**; use reset/enrollment flow | Email, mail copies, and support teams can leak passwords |
| Lost MFA while password still works | Dedicated **MFA recovery** flow with adequate proofing | Knowing a password alone does not grant authority to disable/skip MFA |
| Passkey-only account | Passkey/authenticator recovery per policy | Never silently add a password credential just for recovery |
| Bootstrap secret for a service/server | Dedicated secret provisioning | Never use a human temporary password as an API secret |

**Never use a temporary password as a "shortcut" to bypass MFA, skip account ownership verification, or circumvent reset procedures.** For an active account, issuing a new password to a requester requires proving they are authorized to change the credential; knowing an email or username is not enough.

## 3. Threat model for temporary passwords

A temporary password can be captured **before issuance**, **in transit**, **in storage**, **during login**, or **after it should have expired**.

| Threat | Example | Key defenses |
| --- | --- | --- |
| **Weak or predictable RNG** | Generating password from time, ID, or `random.random()` | CSPRNG, sufficient entropy, no predictable rules |
| **Channel exposure** | Email/chat/SMS containing plaintext password, forwarded elsewhere | Prefer one-time tokens; if forced to issue a password, secure channel and recipient verification |
| **Leak in logs and side systems** | Request body, queue, APM, helpdesk ticket contains password | Redact at source; never persist plaintext outside verifier |
| **Use after expiration** | Only UI says "expired" while API still verifies | Server checks expiry and state before granting access |
| **Multiple uses** | Two requests with the same temp password create two sessions | CAS/transaction and restricted grant, version binding |
| **Self-takeover with leaked secret** | Anyone holding the email sets a new password before the owner | Independent proof, onboarding/recovery binding, and MFA/step-up as needed |
| **Account enumeration** | Returning "this account has a temp password" for real emails | Generic pre-auth responses; never expose internal state |
| **Targeted lockout** | Attacker spams re-issue requests to invalidate valid passwords | Verify authorization before rotating; rate limits and controlled re-issuance |
| **CPU/RAM exhaustion** | Bots trigger massive concurrent Argon2id verifications | Admission control before KDF, bounded queues and worker pools |
| **Old sessions retain access** | Temp password issued while a stolen session still works | Revocation/auth-epoch policy, session monitoring |

**"Temporary" is not a cryptographic algorithm.** Security depends on the **entire lifecycle** and control layers beyond merely generating a random string.

## 4. Proposed lifecycle and security invariants

A design may use the following states:

| State | Meaning | Permitted actions |
| --- | --- | --- |
| `NOT_ISSUED` | No temporary credential exists | Initialize once approved |
| `TEMPORARY_ACTIVE` | Temp password generated, verifier stored, TTL valid | Verify and perform password-setup flow only with extra proof per policy |
| `TEMPORARY_CLAIMED` (design-dependent) | One transaction has claimed password-setup authority | Restricted transaction only, short TTL; no full session |
| `PERMANENT_ACTIVE` | New password saved successfully | Standard authentication per MFA/policy |
| `TEMPORARY_EXPIRED` | Past expiration | No verification / no grant issued |
| `TEMPORARY_REVOKED` | Revoked by re-issue, incident, or completion | Never reuse; handle recovery if needed |

```mermaid
flowchart TD
    A[Approved registration or recovery] --> B[Generate random secret via CSPRNG]
    B --> C[Hash + salt, store state and expiration]
    C --> D[Deliver via controlled channel]
    D --> E{Receive temporary password request}
    E --> F[Rate limit + check TTL/state]
    F --> G{Still valid?}
    G -->|No| X[Reject; re-issue via verified workflow]
    G -->|Yes| H[Verify password KDF]
    H --> I{Matches and sufficient extra proof?}
    I -->|No| X
    I -->|Yes| J[Restricted grant or password-change action]
    J --> K[Validate new password + blocklist]
    K --> L[Hash new password with fresh salt]
    L --> M[Atomic commit: replace verifier, consume grant, bump version]
    M --> N[Revoke risky sessions/tokens, notify, audit]
```

**Invariants** to verify in code and tests:

1. **No plaintext temporary passwords in the database, logs, queues, or backups**; the only place holding plaintext is the policy-approved secure delivery path.
2. **Never accept a temporary password indefinitely**. Expiration is checked **on the server**, including at commit time.
3. **Never grant full privileges from a temporary password alone**. Setup or recovery steps must have proper scope and independent proof.
4. **Never report "change succeeded" unless the new password verifier actually committed**; the temporary flag and grant must change atomically with the verifier.
5. **Never re-enable an old temporary credential on request retries, node failures, or after the account changed its password**.
6. **Never treat a temporary password as independent proof of account ownership**, especially when the delivery channel can be compromised.

## 5. Generating temporary passwords with a CSPRNG

A **CSPRNG** (*cryptographically secure pseudorandom number generator*) is an appropriate randomness source for security secrets. In Python, the standard library's `secrets` module is designed for generating tokens and passwords, unlike `random` which is meant for simulation/statistics.

### Calculating entropy of uniformly random passwords

With an alphabet `A` of `|A|` characters and **independent, equiprobable** generation per position, a password of length `L` has:

```text
Number of possibilities = |A|^L
Entropy (bits) = L × log2(|A|)
```

For example, using 64 characters comprising uppercase, lowercase, digits, and `-`, `_`:

```text
26 uppercase + 26 lowercase + 10 digits + 2 symbols = 64
L = 20 characters

Entropy = 20 × log2(64) = 20 × 6 = 120 bits
Space = 64^20 = 2^120 values
```

**This is the entropy of the uniform generation algorithm, not the entropy of a human-invented 20-character password.** A password like `Summer2026!!...` follows a pattern and does not get 120 bits merely because it is 20 characters long.

To generate uniformly, use `secrets.choice(alphabet)` or `secrets.randbelow(n)` instead of drawing random bytes and doing `byte % n` with an alphabet size that does not evenly divide 256, as remainder division can introduce *modulo bias*. With an exact 64-character alphabet, 8-bit byte modulo avoids skew in that specific case, yet **never hand-roll cryptographic sampling** when standard APIs exist.

## 6. Python: creating a temporary password properly without logging plaintext

```python
import math
import secrets
import string
from dataclasses import dataclass


TEMP_ALPHABET = string.ascii_letters + string.digits + "-_"
TEMP_LENGTH = 20


def generate_temporary_password() -> str:
    # 64 chars x 20 positions = 120 bits when drawn uniformly via CSPRNG.
    assert len(TEMP_ALPHABET) == 64
    return "".join(
        secrets.choice(TEMP_ALPHABET) for _ in range(TEMP_LENGTH)
    )


def theoretical_entropy_bits(alphabet_size: int, length: int) -> float:
    return length * math.log2(alphabet_size)


@dataclass(frozen=True, repr=False)
class TemporaryPasswordDelivery:
    # Plaintext is kept in memory solely for ONE-TIME secure delivery.
    # Never log, never serialize to analytics or DB.
    plaintext: str


def issue_for_approved_delivery() -> TemporaryPasswordDelivery:
    return TemporaryPasswordDelivery(
        plaintext=generate_temporary_password()
    )


assert theoretical_entropy_bits(64, 20) == 120.0
# Never print(return_value.plaintext) in production.
# The issuing layer must verify authorization and avoid unnecessary copies.
```

**Production notes:**

- This is an illustrative generator. `TEMP_LENGTH` and the alphabet must satisfy UX and target-platform constraints; **there is no single mandatory configuration for all systems**. A 20-character random password from this alphabet is generally hard to guess, yet policy must still account for lifetime and delivery channels.
- Never alter it "to be memorable" into strings containing timestamps, employee IDs, or fixed segments. If forced to satisfy per-class rules, design an algorithm that samples uniformly from the valid output set or analyze entropy—never inject a fixed character into a fixed position and claim 120 bits intact.
- `repr=False` only reduces accidental object printing; it **does not stop** debuggers, crash dumps, or other code from reading plaintext. Keep lifetime short, avoid passing through logs/contexts, and never persist in long-lived queues.
- Python `str` is immutable; you cannot guarantee immediate erasure of all secret copies from memory by setting a variable to `None`. Minimize copies and lifetimes, combined with environment dump/memory controls.
- Random outputs must be **generated in a trusted execution environment**, not generated by a browser to bypass server policy or picked as guessable patterns by helpdesk staff.

Another option is `secrets.token_urlsafe(24)`, which produces a Base64url string from **24 random bytes (192 bits)**. It works well as a long token, though for enrollment/reset flows it is better to design a **purpose-bound one-time token** rather than stuffing that token into a regular password field.

## 7. Creating a verifier before storage: Argon2id and a fresh salt

Even though the initial secret comes from a CSPRNG, when used as a password credential, a consistent design **creates a verifier from the temporary password before writing to the DB**. `argon2-cffi` provides `PasswordHasher` to automatically generate a salt, hash with Argon2id, and return a PHC verifier string.

```python
from argon2 import PasswordHasher
from argon2.low_level import Type


password_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,   # KiB (64 MiB), illustrative only.
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


temporary = generate_temporary_password()
stored_verifier = password_hasher.hash(temporary)
# Store ONLY stored_verifier along with status, expiry, issuance_id, version.
# Never insert plaintext temporary into any staging table.
# Deliver temporary over an approved channel; never log or print to screen.
```

A verifier typically has the structure:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

The `<...>` components are **illustrative placeholders**, not real hashes. `m=65536` is memory cost in KiB; you must **benchmark on real servers**, bound concurrent KDF operations, and follow applicable security guidelines. Never downgrade Argon2id to single-round SHA-256 to make "first login faster."

### How do password hashing and encryption differ?

| Storage method | Risk |
| --- | --- |
| `plaintext_temp_password` | Anyone reading the DB/backup can log in directly |
| AES-encrypted temporary password | If the decryption key or app is compromised, passwords can be recovered; verification does not require decryption |
| `SHA-256(temp_password)` | Inconsistent with password hashing policy and risks creating a weak verification path |
| **Argon2id verifier + salt/cost/metadata** | Protected per verifier policy; still requires TTL, authorization, and delivery-channel controls |

A 120-bit CSPRNG password is inherently harder to guess than a human-chosen password. Yet **that is no excuse to skip rate limiting, salts, or data-handling controls**, especially when the system also supports normal/legacy passwords and secrets can leak via delivery channels.

## 8. Accompanying metadata matters just as much as the verifier

A PHC string only records algorithm/salt/cost/hash. **It does not know this is a temporary password**, when it was issued, who approved it, which account it belongs to, or whether it can be used after the first login.

A logical structure might include:

| Field | Illustrative example | What to do? |
| --- | --- | --- |
| `account_id` | Internal ID | Derived solely from an authenticated/authorized account |
| `password_verifier` | PHC string | Never return to client or log |
| `credential_kind` | `TEMPORARY` / `PERMANENT` | Checked by the server in every flow |
| `issued_at` | DB timestamp | For auditing and TTL |
| `expires_at` | DB timestamp | Reject after expiration; never rely on browser clock |
| `issuance_id` | Opaque ID | Distinguishes re-issuances and blocks stale requests from overwriting |
| `credential_version` | Monotonically increasing integer | CAS for rotate/change/login rehash |
| `auth_epoch` | Version counter | Revokes old sessions if the backend actually verifies it |
| `last_transition_reason` | Internal event code | Auditing without plaintext |

**Never encode "temporary" status inside a prefixed plaintext string** like `TEMP:password123` and strip the prefix during verification. That is account metadata and must be enforced server-side.

If a temporary password has expired, someone entering it correctly still **must not receive access**. Once `credential_kind=PERMANENT`, never allow falling back to a temporary verifier from an earlier issuance.

## 9. Delivering temporary passwords: the easiest weak link

A password with huge entropy is useless if it sits in a forwarded email, support ticket, or SMS delivery log. Therefore, **prefer not sending plaintext passwords**: use a high-entropy, narrow-scope, single-use random invitation/reset link so the user chooses their own password.

If a legacy system **is forced to issue temporary passwords**:

1. **Issue only after verifying the recipient/ownership** per onboarding or recovery policy; never let an anonymous request generate and send a password.
2. **Use a security-reviewed channel** with recipient verification; avoid standard email/SMS/chat when safer alternatives exist.
3. **Enforce a short expiration and restricted state**; recipients submit it on the official app/website over HTTPS/TLS.
4. **Never send all factors required to recover a sensitive account in one message**; splitting across two channels only helps if they are genuinely independent against common compromise.
5. **Never place passwords in URLs** or query parameters; browsers, proxies, and referrers can record them. Never embed in unmanaged QR codes.
6. **Never resend a stored temporary password**: the server holds only a verifier and cannot and should not "read it back." If lost, revoke and **issue a new secret** after authorization checks.
7. **Never put plaintext into helpdesk tickets, CRMs, analytics, email outboxes, or persistent message queues**. If you cannot secure the delivery channel to policy standards, **choose a reset token instead of a temporary password**.

### Why is sending temporary passwords via email usually a poor choice?

Emails can be retained long-term, forwarded, synced across devices, included in backups, or exposed if a mailbox is breached. A sent email **cannot guarantee revocation of all copies**. Setting a TTL reduces how long the password works, yet **does not make email a confidential channel**.

Messages saying "Your password was reset, your new password is..." also condition users to accept credentials via email, increasing phishing risk. It is better to instruct them to **open the official website/app directly** to complete a verified workflow, never asking them to reply with passwords or MFA codes.

## 10. First-time temporary password entry is not a normal login

When a user submits a temporary password, the server should:

- **Enforce rate limits before the KDF**, across trusted-proxy IP/prefixes, account/attempted identifiers, and service-wide budgets.
- Read the credential record, verify `TEMPORARY` and expiration; never run hashing for invalid states or dangerous costs.
- Call `verify(stored_verifier, submitted_password)` with the stored salt and cost.
- **Do not treat a temporary password as sufficient standalone authority** to change credentials on a potentially compromised account; require onboarding/recovery evidence or appropriate step-up.
- Permit only **setting a new password** or completing approved enrollment steps via a narrow-scope, short-TTL grant.
- Upon success, **invalidate the temporary verifier** and temporary grants; transition to standard authentication per MFA/policy.

```mermaid
flowchart TD
    A[POST temporary credential over TLS] --> B[Rate limit + check state/expiry]
    B --> C{TEMPORARY and unexpired?}
    C -->|No| X[Generic rejection and guide re-issuance]
    C -->|Yes| D[Verify via appropriate KDF]
    D --> E{Temporary password matches?}
    E -->|No| X
    E -->|Yes| F{Sufficient independent onboarding/recovery proof?}
    F -->|No| G[Step-up/recovery; do not grant full session]
    F -->|Yes| H[Grant scoped solely to changing password]
    H --> I[New password != temp + blocklist + policy]
    I --> J[Hash new password, fresh salt]
    J --> K[Transaction + CAS: TEMPORARY -> PERMANENT]
    K --> L[Revoke risky grants/tokens/sessions]
    L --> M[MFA/re-login per policy]
```

**Important:** the state "first-step login with temporary password succeeded" must not produce a full-access session. The client must never decide scope; the **backend** must check credential state and assurance level on every privileged endpoint.

### When should it count as "used once"?

There are two models:

- **Grant issued on first verification:** atomically transition `TEMPORARY_ACTIVE` to `CLAIMED` and issue a short-TTL, narrow-scope grant. The temporary password cannot request another grant; if interrupted, require authorized re-issuance/recovery.
- **Consumed when password change commits:** do not issue a broad grant; verifying the temporary password and setting the new password form a single logical transaction with conditional DB updates. Once one request commits, all requests using the old credential must be rejected.

Both models must handle **concurrent requests** and retries. Never check `used=false` at the start of a handler and let multiple requests create sessions or overwrite passwords arbitrarily.

## 11. SQL: atomic temporary-password replacement against overwrites

Suppose an account is stored with `credential_kind=TEMPORARY`, `expires_at`, `issuance_id`, and `credential_version`. Once valid change proof is established and the new password is hashed, the transaction must **re-check state at commit time**.

```sql
-- Example PostgreSQL structure and syntax; not production-ready standalone.
CREATE TABLE password_credentials (
    account_id BIGINT PRIMARY KEY,
    verifier TEXT NOT NULL,
    credential_kind TEXT NOT NULL
        CHECK (credential_kind IN ('TEMPORARY', 'PERMANENT')),
    expires_at TIMESTAMPTZ NULL,
    issuance_id TEXT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    auth_epoch BIGINT NOT NULL DEFAULT 1,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Executed INSIDE a transaction after server-side grant/proof verification:
UPDATE password_credentials
SET verifier = :fresh_permanent_verifier,
    credential_kind = 'PERMANENT',
    expires_at = NULL,
    issuance_id = NULL,
    credential_version = credential_version + 1,
    auth_epoch = auth_epoch + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :authorized_account_id
  AND credential_kind = 'TEMPORARY'
  AND expires_at > CURRENT_TIMESTAMP
  AND credential_version = :expected_credential_version
  AND issuance_id = :expected_issuance_id
RETURNING credential_version, auth_epoch;
```

This **illustrates a conditional UPDATE**, omitting **single-use grant consumption**, audit/outbox writes, or other account-status checks. Those operations must occur **within the same transaction or an equivalent consistency mechanism**. Only when **exactly one row** is updated and the transaction commits may the server report "change succeeded."

### Two requests using the same temporary password

```text
T0: verifier H_temp, kind TEMPORARY, version = 7, issuance = X.

Request A reads version 7, verifies H_temp, and holds valid proof.
Request B also reads version 7, verifies H_temp, and holds valid proof.

A hashes new password PA -> HA.
B hashes new password PB -> HB.

A executes UPDATE ... WHERE version=7 AND issuance=X -> 1 row,
  kind becomes PERMANENT, version=8.
B executes UPDATE ... WHERE version=7 AND issuance=X -> 0 rows.

Outcome: only password PA commits; B does not overwrite HA.
```

If an operator **re-issues** a temporary password while the user is finishing a change, `issuance_id` and `credential_version` must change under the same mechanism so the stale grant fails. There must be no "temporarily reuse the previous password" fallback once a new issuance takes effect.

## 12. Python: illustrating verification followed by atomic temporary-credential replacement

The example below combines three goals: **classifying verification errors accurately**, **denying access without independent proof**, and **reporting success only after conditional commit**. The `auth`, `repo`, `limiter`, and `policy` interfaces are hypothetical; this code is **not a runnable production endpoint**.

```python
from enum import Enum

from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class CompleteOutcome(str, Enum):
    CHANGED = "changed"
    DENIED = "denied"
    STEP_UP_REQUIRED = "step_up_required"
    CONFLICT = "conflict"
    UNAVAILABLE = "unavailable"


def complete_temporary_password(
    onboarding_context,
    submitted_temporary_password: str,
    new_password: str,
    *,
    auth,
    repo,
    limiter,
    password_policy,
) -> CompleteOutcome:
    # Server must resolve account from a verified onboarding/recovery context.
    # Never accept an arbitrary client-supplied account_id as change authority.
    account_id = auth.resolved_account_id(onboarding_context)
    if account_id is None:
        return CompleteOutcome.DENIED

    # Rate limit before spending KDF work.
    if not limiter.allow_temporary_password_attempt(
        onboarding_context, account_id
    ):
        return CompleteOutcome.DENIED

    credential = repo.read_password_credential(account_id)
    if credential is None or credential.kind != "TEMPORARY":
        return CompleteOutcome.DENIED

    # DB/server time is authoritative; repo must re-check at COMMIT.
    if not repo.is_current_unexpired_temporary(credential):
        return CompleteOutcome.DENIED
    if not repo.is_approved_argon2id_verifier(credential.verifier):
        # Validate format + m/t/p bounds before KDF.
        return CompleteOutcome.UNAVAILABLE

    try:
        password_hasher.verify(
            credential.verifier, submitted_temporary_password
        )
    except VerifyMismatchError:
        return CompleteOutcome.DENIED
    except (InvalidHashError, VerificationError):
        # Verifier/library errors are logged via safe internal codes.
        # Never treat as wrong password or fall back to fast hashes.
        return CompleteOutcome.UNAVAILABLE

    # Temporary password matched, but insufficient alone to clear temporary state.
    if not auth.has_required_independent_proof(
        onboarding_context, account_id, purpose="set_permanent_password"
    ):
        return CompleteOutcome.STEP_UP_REQUIRED

    # Check policy before new hash: length, blocklist, encoding.
    if not password_policy.accepts(new_password):
        return CompleteOutcome.DENIED
    if new_password == submitted_temporary_password:
        return CompleteOutcome.DENIED

    fresh = password_hasher.hash(new_password)  # Fresh CSPRNG salt.

    # Repo must commit atomically:
    # - proof/grant matches account/purpose, unused, valid TTL;
    # - credential still TEMPORARY, expected version/issuance, unexpired;
    # - replace verifier, set PERMANENT, clear expiry/issuance;
    # - consume grant, bump credential_version/auth_epoch;
    # - write audit/outbox, roll back if any step fails.
    changed = repo.atomic_complete_temporary_change(
        account_id=account_id,
        expected_version=credential.credential_version,
        expected_issuance_id=credential.issuance_id,
        proof_id=auth.proof_id(onboarding_context),
        fresh_verifier=fresh,
    )
    return CompleteOutcome.CHANGED if changed else CompleteOutcome.CONFLICT
```

**Checks when applying this pattern:**

- `password_hasher` reuses the Argon2id `PasswordHasher` configured earlier; this is a **partial illustrative snippet**, incomplete on its own.
- `VerifyMismatchError` is a subclass of `VerificationError`. Catch mismatch **before** the general exception; never log malformed hashes as wrong passwords in internal telemetry.
- `repo.is_approved_argon2id_verifier` must validate **algorithm, version, length, salt/hash lengths, and resource bounds** before invoking the KDF. For legacy bcrypt/scrypt/PBKDF2, use a dedicated dispatcher and policy.
- `auth.has_required_independent_proof` must truly require **independent evidence** not supplied by the temporary password alone—such as an uncompromised onboarding invitation or a bound authenticator. Never trust client-supplied `account_id`.
- If password inputs have a Unicode normalization policy, apply the **same policy** at creation and verification. New passwords should be checked against blocklists using the exact value passed to the KDF.
- Comparing `new_password == submitted_temporary_password` checks the two values submitted in the request; real policies may need consistent input normalization. Never compare old and new **PHC strings**, because salts differ.
- `atomic_complete_temporary_change` must verify grant/proof at commit time, not rely solely on prechecks. Constraint checks, quotas, and audits must not update out of sync.
- `CHANGED` only confirms the credential transaction committed; session/token revocation and notifications must rely on auth epochs/outbox/safe retries.

## 13. Expiration, single-use, and misconceptions about "one-time login"

The phrase "single-use" can mean two different things:

1. **One successful temp password entry to receive a setup grant**: only one grant is issued, with no further grants; the grant is scoped, has a TTL, and is not a full session.
2. **One transition of the credential to PERMANENT**: only one transaction succeeds in replacing the verifier; all other requests fail because state/version changed.

In a multi-screen workflow, users might hit Back/Refresh, lose connectivity, or open multiple tabs. Never implement this with just an in-memory `used = true` variable on one node. You need consistent DB/store state plus:

- **Server-time expiration checks** on access and at commit time. Never let it run past expiration "because the frontend form is still open."
- **Short-lived, narrow-scope grants** if split across steps; never use a cookie holding the temporary password to access general APIs.
- **Bounded idempotency** for committed actions: never re-run a password change from an old temporary credential if a response was lost.
- **Never mark permanent before hashing/updating succeeds**; if the KDF, DB, or policy fails, the user needs a safe re-issuance path.
- **Re-issuance never restores the old temporary password**; issue a fresh secret and bump issuance/version after verifying authorization.

### How long should the TTL be?

A hypothetical TTL like **15 minutes, 30 minutes, or a few hours** is only an **example**; no single value fits every organization. Choose based on account sensitivity, delivery-channel reliability, forwarding risk, realistic onboarding duration, and re-issuance capabilities. With high-entropy reset links, TTLs and one-time restrictions are typically easier to manage than typed temporary passwords.

## 14. Re-issuing temporary passwords: preventing targeted lockouts

**Re-issuance** issues a new secret and invalidates the previous temporary secret. If every anonymous "resend password" request replaces the active hash, an attacker knowing a victim's email can **continuously lock out their active password**.

A re-issuance workflow must:

1. **Verify ownership or onboarding/recovery conditions** before changing credentials—never rely on email/username alone.
2. **Distinguish accounts with a PERMANENT password** from accounts still completing onboarding; never overwrite a normal password with a temporary password on an anonymous request.
3. **Rate-limit** by source, account, delivery channel, and globally to prevent email/SMS spam and provider costs.
4. **Generate a fresh CSPRNG secret and verifier with a new salt**; bump `issuance_id` and `credential_version` inside a transaction.
5. **Invalidate old temporary secrets/grants** and enforce session/token policies.
6. **Notify via a trusted channel**, audit, and provide a path to handle unauthorized re-issue requests.

If a user loses a temporary password before first use, helpdesk staff **must not look up the old password from the DB**. The DB holds only a verifier; verified re-issuance is the right design rather than adding a reversible-password column.

## 15. MFA, account recovery, and session revocation

**Temporary passwords typically appear when an account is in a sensitive state**, so their interaction with MFA must be explicitly designed:

| State | Rules to consider |
| --- | --- |
| New account with no MFA enrolled yet | Enrollment flow grants permission only to set password and register an authenticator per policy; no access to sensitive assets yet |
| Existing account with MFA, password reset | Never let a temporary password alone disable MFA; require backup factor/recovery with sufficient assurance |
| User lost MFA, password still secure | Use separate MFA recovery; never issue a temporary password to bypass it |
| Account shows signs of compromise | Consider revoking all suspicious sessions/tokens, bumping `auth_epoch`, and notifying |
| Passkey-only account | Never create a password credential; use the corresponding authenticator recovery flow |
| Admin or privileged account | May require multi-party approval, independent proofing, and holding periods per policy |

**A temporary password and MFA are distinct factors, yet not always independent.** If a single compromised mailbox receives both the temporary password and a link to disable MFA, anyone reading that email holds both. Do not call that "two-factor" merely because there are two strings.

After completing new password setup, the system should evaluate:

- Which sessions/tokens created before reset or during onboarding must be revoked?
- Is re-authentication via MFA or passkey required before issuing a full session?
- Are old refresh tokens or stateless JWTs genuinely blocked? **Changing a password does not automatically invalidate unexpired JWTs** unless APIs verify revocation/epoch.
- Could any recovery codes or contact channels be compromised and require separate revocation?
- Who receives password-change alerts, and is there a way to report unauthorized changes?

If using `auth_epoch`, APIs must actually check the epoch at every session acceptance point or via an equivalent trusted state mechanism; updating the DB without gateway verification will not revoke old tokens.

## 16. Temporary password errors must not leak account information

Attackers can probe the temporary-password entry endpoint to discover which accounts are onboarding or have requested resets.

Example of bad design:

```text
Email does not exist            -> "Account not found"
Email is onboarding             -> "Temporary password expired"
Email already changed password  -> "Temporary password already used"
Email has MFA                   -> "Must disable MFA first"
```

These responses reveal account state. On **pre-authentication** endpoints, return generic failure messages and control response timing where reasonable. Only once a **sufficiently trusted** recovery session/transaction is established should user-facing details be shown.

**Distinguish internally without exposing externally:**

| Illustrative internal code | Handling |
| --- | --- |
| `TEMP_MISMATCH` | Reject, update risk signals/rate limit |
| `TEMP_EXPIRED` | Reject, guide re-issuance via valid flow |
| `TEMP_REVOKED` | Reject, block replay or use of stale issuance |
| `TEMP_NOT_PRESENT` | Never auto-create on a login request |
| `TEMP_PROOF_INSUFFICIENT` | Require additional proof; no full session |
| `VERIFIER_INVALID` | Fail closed; alert engineering, never patch hash by guessing |
| `TEMP_CONFLICT` | CAS failed; do not overwrite new password |
| `DEPENDENCY_UNAVAILABLE` | DB/HSM/secret manager/limiter failure; never bypass security |

**Never log** temporary passwords, new passwords, peppers, reset tokens, full verifiers, or OTPs. Even though salt and cost are not secret individually, logging **entire verifiers** creates another target for offline guessing. Log only error codes, timestamps, opaque correlation IDs, and access-controlled account IDs.

## 17. Rate limiting and KDF budget

A CSPRNG temporary password is hard to guess if unexposed, yet the endpoint can still be **flooded with requests** to exhaust CPU/RAM. One Argon2id or scrypt verification can allocate substantial memory; bcrypt/PBKDF2 can consume significant CPU.

Illustrative calculation with `memory_cost=65536 KiB` (64 MiB):

```text
100 concurrent Argon2id calls × 64 MiB
    = 6,400 MiB ≈ 6.25 GiB working memory
```

This excludes application heap, DB connections, and library overhead, and is **not a real-world performance benchmark**. Because completing a temporary password can involve both verifying the temporary password and hashing the new password, measure both **total KDF operations and peak concurrency**.

Operational controls:

1. Rate-limit by IP/prefix **resolved from trusted proxies**, attempted identifier, account/issuance, and globally.
2. Enforce admission control before the KDF; validate input size, status, and expiry before allocating RAM.
3. Bound KDF workers using semaphores/bounded queues; never hold plaintext in queues long-term or persist it in job stores.
4. Validate verifier format, algorithm/version, and cost before invoking the library to prevent resource-exhaustion values.
5. Benchmark in production-like environments, measuring p50/p95/p99, peak RAM, CPU, OOM, timeouts, backlogs, and false positives.
6. When a distributed limiter fails, apply a reviewed degradation policy rather than opening requests indefinitely.
7. Never lower the work factor or fall back to fast SHA-256 to handle bot traffic; improve request/infrastructure controls instead of weakening password verifiers.

**Rate limiting mitigates online attacks; Argon2id/scrypt/bcrypt/PBKDF2 increase offline guessing cost if the password DB is copied.** The two layers do not replace each other.

## 18. Incidents and real-world scenarios

### Scenario A — Onboarding email contains temporary password

An employee receives an email with a temporary password. Their mailbox silently forwards mail to another address unknown to them.

**Analysis:** a 120-bit random password does not stop someone who receives a copy of the email from knowing the exact secret. Prefer replacing the design with a single-use, bound/TTL invitation link; if forced to use a temporary password, never let that secret alone grant full access or replace MFA, and control the delivery channel.

### Scenario B — Support picks a memorable pattern password

Support staff sets `Welcome2026!` for every new account created during a week.

**Analysis:** this is not uniformly generated and causes multiple accounts to share a guessable secret. Replace with a unique CSPRNG password per issuance and a uniquely salted verifier—or better yet, an enrollment flow where users set their own passwords.

### Scenario C — Expiration enforced only on the frontend

The UI displays "temporary password expires after 30 minutes," yet the backend still verifies and issues a session at minute 31.

**Analysis:** expiration must be checked **on the server** before verification and again at commit/claim time. Never trust the browser clock.

### Scenario D — User loses temporary password

Someone asks support to "read back yesterday's temporary password."

**Analysis:** the server stores only a password verifier and cannot reverse the original secret. Verify identity, then **revoke and re-issue** instead of storing encrypted plaintext for resending.

### Scenario E — Two requests change the password simultaneously

Two browser tabs enter the right temporary password, choose different new passwords, and submit nearly simultaneously.

**Analysis:** use `credential_version`/`issuance_id` with CAS/transactions. Only one request commits; the second cannot overwrite the new verifier or obtain a full session.

### Scenario F — Resetting password on an MFA-protected account

An attacker compromises email, obtains a temporary password, and requests disabling MFA.

**Analysis:** mailbox possession does not confer authority to bypass MFA. Require independent factor/recovery proof, check recent email changes, revoke tokens/sessions, and send alerts; never let a temporary password remove MFA on its own.

### Scenario G — Temporary password re-issuance locks out the victim

Someone repeatedly triggers "Forgot password" for a victim's email, and each time the server overwrites the active password with a new temporary password.

**Analysis:** this is **targeted denial of service**. Never alter an active account's credential from an anonymous request. Send a **recovery token** over an appropriate channel and update the verifier only after valid reset proof is presented.

### Scenario H — Redis rate limiter outage

The shared rate limiter goes down, so the service disables all limits so temporary login is "uninterrupted."

**Analysis:** this invites KDF storms, reset-email floods, and online guessing. Apply a reviewed fallback/deny policy, protect KDF workers, and trigger operational alerts.

### Scenario I — Temporary password changed, old JWT still works

A user sets a new password, yet a JWT issued prior to the incident can still call sensitive APIs.

**Analysis:** updating the verifier alone does not revoke active sessions. Backends must check `auth_epoch`/revocation or use appropriate token lifetimes; never claim "all sessions logged out" without verifying enforcement.

### Scenario J — Passkey-only account forced to get a temporary password

A support script written for legacy password accounts generates temporary passwords for every user, including passkey-only accounts.

**Analysis:** silently adding a new login method can weaken the account. Distinguish credential types and follow appropriate authenticator recovery; never auto-add passwords.

### Scenario K — New password equals temporary password

A user receives a 20-character temporary password and keeps it unchanged for convenience. The app generates a fresh salt so the PHC string differs, and treats it as changed.

**Analysis:** creating a new hash does not mean the secret changed. Check the candidate against the submitted temporary password, blocklists, and new-password policy. Never clear the force-change flag if the password remains the delivered temporary secret.

## 19. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `random.choice` or timestamps | Password is predictable | `secrets.choice` / CSPRNG |
| Fixed suffixes or common patterns | Reduces real entropy | Generate uniformly per policy, no templates |
| Writing plaintext then batch-hashing later | Plaintext leaks into DB/WAL/backups | Hash before any persistent write |
| AES-encrypting temp passwords to resend them | Creates risky decryption path | Store verifier only; re-issue if needed |
| Emailing plaintext passwords via regular mail | Secrets can be forwarded/retained | Prefer one-time reset/invitation links |
| Not binding issuance and account | Secrets used across wrong sessions/issuances | Metadata, version, purpose, and state |
| Checking expiry only in the frontend | Secret stays valid past deadline | Server check at verify and commit |
| Granting full session immediately on temp password | Bypasses MFA or enables takeover via leaked email | Restricted context, independent proof |
| Marking "used" after creating a full session separately | Enables replay or races | Atomic claim/commit |
| Unconditional verifier replacement | Stale request overwrites new password | CAS on version, issuance, and event |
| Anonymous reset overwrites active account password | Targeted lockout | Proof-backed reset token; never overwrite before verification |
| Setting new password equal to old temp password | Fails to rotate the delivered secret | Enforce real change policy |
| Logging passwords, full PHC verifiers, reset tokens | Creates new leak surfaces | Redact at source; restrict audit access |
| Skipping rate limits due to high secret entropy | KDF can still be overloaded | Admission control, concurrency, layered rate limits |
| Downgrading Argon2id to SHA-256 "for speed" | Loses offline protection for passwords | Size capacity properly; never weaken KDF casually |
| Allowing old JWTs after password change | Hijacked sessions retain access | Enforce `auth_epoch`/revocation |
| Creating passwords for passkey-only accounts | Adds unintended weaker login path | Recover matching authenticator type |

## 20. Implementation and testing checklist

| Question | Passing condition |
| --- | --- |
| Is there a valid reason to use a temp password instead of a reset token? | Alternatives and threat model evaluated |
| Is the secret generated by a CSPRNG? | No IDs, timestamps, or ordinary PRNGs |
| Is entropy explained from alphabet and length? | Estimates match actual output distribution |
| Is a unique secret issued every time? | No shared/default passwords |
| Is it hashed before storage with a password hasher? | Argon2id or suitable KDF, fresh salt |
| Are state, expiry, issuance ID, and credential version tracked? | Server-side checks before KDF and at commit |
| Are delivery channel and recipient binding secure? | No plaintext passwords in email/tickets when better options exist |
| Is plaintext kept out of logs, queues, APM, and backups? | Redaction and data paths verified |
| Are rate limits before KDF and concurrency bounds enforced? | Cannot force unbounded hashing work |
| Are mismatch, malformed verifier, and dependency errors separated? | Fail closed, safe internal telemetry |
| Is a restricted grant issued instead of a full session? | Server-enforced scope/TTL/purpose |
| Is independent proof required for risky accounts? | Temp password alone cannot drop MFA |
| Must the new password differ from temp and pass blocklists? | Not merely rehashing the old secret |
| Are CAS/transactions used for temp -> permanent transitions? | At most one request/issuance commits |
| Is lost response after commit handled properly? | No replay or unintended overwrite |
| Does re-issuance work without reading back old passwords? | Revoke old batch, generate new secret after verification |
| Are targeted lockouts from anonymous reset requests prevented? | Verifier untouched before proving authorization |
| Are sessions/tokens handled post-commit? | Actual auth epoch/revocation and audit |
| Are passkey-only or passwordless accounts supported properly? | No unwanted credentials created |
| Are failure modes for email, KMS, DB, and limiters handled? | No fail-open, no storing plaintext for retries |

### Suggested test suite

```text
01. Generator produces expected alphabet/length via CSPRNG -> PASS
02. Each issuance gets a fresh verifier + fresh salt        -> PASS
03. Zero plaintext stored in DB/logs/queues                -> PASS
04. Valid, unexpired temporary password                    -> VERIFY_MATCH
05. Wrong temporary password                               -> DENIED
06. Expired temporary password                             -> DENIED even if password matches
07. Kind is not TEMPORARY                                  -> blocked from temp flow
08. Corrupted PHC/cost/algorithm                           -> FAIL_CLOSED before KDF
09. Valid temp password without independent proof          -> no full access granted
10. Grant for wrong account/purpose or already used        -> DENIED
11. New password matches temporary password                -> REJECTED
12. New password appears on blocklist                      -> REJECTED
13. Valid commit                                           -> PERMANENT, version incremented
14. Two requests with same issuance/version                -> only one transaction succeeds
15. Re-issuance updates issuance_id                        -> stale grant/secret fails
16. DB transaction rolls back                              -> does not report changed
17. Commit succeeds but response lost                      -> retry does not overwrite
18. Anonymous reset targeting normal account               -> credential unchanged
19. KDF concurrency spike                                  -> bounded queue/throttled
20. Existing vs. non-existent account                      -> no pre-auth state leakage
21. Lost MFA with valid temp password                      -> still requires recovery/step-up
22. Passkey-only account                                   -> does not auto-create temp password
23. Session/token issued before reset                      -> revocation policy enforced
24. KMS/Redis/email delivery failure                       -> no fail-open or bypassing proof
25. Helpdesk asks to read back temp password               -> cannot reverse; re-issue instead
```

## 21. Key takeaways

- **A temporary password is a short-lived secret, not a separate algorithm**. It requires high entropy, expiration, state tracking, scoped authorization, and invalidation.
- **Prefer single-use invitation/reset tokens** for onboarding and recovery whenever possible; never send plaintext passwords via email/chat/tickets merely for convenience.
- **Generate with a CSPRNG and calculate entropy over the real space**. For example, 20 characters drawn uniformly from 64 characters yield 120 bits; human-invented passwords do not get that entropy.
- **When used as a password credential, still hash before storage** using appropriate Argon2id/scrypt/bcrypt/PBKDF2, a random salt, and a benchmarked work factor. KDFs do not replace expiration or proofing.
- **A valid temporary password alone does not grant full account access or disable MFA**. Use restricted grants, independent proof, and new passwords that do not reuse the temporary secret.
- **Verify state/expiry on the server and update atomically with CAS** to defeat replays, races, re-issuances, or stale requests overwriting new passwords.
- **Enforce session/token controls and notifications after changing**, ensuring old JWTs or refresh tokens do not retain unauthorized access.
- **Defend against online abuse and offline guessing at distinct layers**: rate limiting/worker budgets at the API, password KDF + salt/work factor on verifiers, and protecting every plaintext path.

### References

- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, one-time links, handling new passwords, generic responses, and attempt limits.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, scrypt, bcrypt, PBKDF2, salts, work factors, migration, and verifier protection.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, MFA, brute-force resistance, and login flow management.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): restricting MFA recovery paths and controlling authenticator changes.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password/authenticator requirements, recovery, and rate-limiting controls.
- [Python — secrets: Generate secure random numbers](https://docs.python.org/3/library/secrets.html): CSPRNG for tokens, passwords, and `choice`/`token_urlsafe`.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash()`, `verify()`, salt/cost management, and rehash checks.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): algorithmic foundations and memory-hard parameters of Argon2id.
