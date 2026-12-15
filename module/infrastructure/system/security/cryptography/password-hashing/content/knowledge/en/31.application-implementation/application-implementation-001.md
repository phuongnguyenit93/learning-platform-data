# Password Hashing Service

Applications often start with a single line `hash(password)` on registration and a single line `verify(hash, password)` on login. After a few months, other teams add password changes, password resets, legacy accounts, work factor upgrades, and incident recovery. If every endpoint handles password hashing on its own, they may use **different algorithms, salts, Unicode normalization, costs, or exception logic**, degrading security and causing login failures.

A **password hashing service** is a component with a clear responsibility: receiving the password within a trusted processing boundary, generating a **password verifier** using a dedicated password hashing algorithm, verifying candidate passwords against stored verifiers, detecting when a hash needs to be upgraded, and returning strongly typed results. It does **not** replace the entire authentication system: rate limiting, MFA, session management, password change authorization, and DB transactions still have their own responsibilities, and must be integrated at the right places.

The lesson **"Password hashing service"** belongs to the **Application Implementation** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module focuses on storing and verifying passwords securely against offline guessing, distinguishing password hashing from regular encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2; and practicing salting, cost tuning, hash upgrades, and login protection. This lesson turns those principles into **API contracts, illustrative Python code, storage formats, business flows, and an implementation checklist** for a real application.

## 1. Objectives and Responsibility Boundaries

A well-designed password hashing service should provide the following invariants:

1. **Securely create new verifiers:** approved algorithm, per-record random salt, policy-compliant cost parameters, consistent Unicode/byte input.
2. **Verify against stored metadata:** do not generate a new salt to compare hash strings; do not trust client-supplied algorithm/cost values.
3. **Distinguish outcomes:** password mismatch is distinct from a corrupted verifier, unsupported algorithm, or infrastructure error; public API responses must still avoid leaking sensitive information.
4. **Never store plaintext:** the service never writes passwords to the DB, logs, queues, caches, analytics, or debug copies.
5. **Enforce resource limits:** do not take a verifier with an excessively inflated cost and pass it straight to the KDF; bound concurrency and input before the expensive hash step.
6. **Conditional upgrades:** only rehash from a successfully verified password, using compare-and-swap (*CAS*) so concurrent credential changes are not overwritten.
7. **Testable and observable:** centralized configuration, internal error codes, minimal metrics, and test vectors containing no real passwords.

### What the Service Should and Should Not Do

| Task | Password hashing service | Other components |
| --- | --- | --- |
| Generate salt and Argon2id verifier | **Yes** | Do not manually concatenate SHA-256/salt externally |
| Check candidate password against verifier | **Yes** | Controllers do not compare PHC strings manually |
| Detect verifiers that need rehashing | **Yes** | Repository performs CAS |
| Validate format, algorithm, and cost bounds | **Yes** | Policy and operations define thresholds |
| Block common/breached passwords | May call **password policy service** before hashing | Policy owner manages blocklists |
| Decide which account is allowed to log in | **No** | Authentication orchestration |
| Rate limiting and anti-online-guessing lockouts | **Does not decide autonomously** | Gateway/auth controller/abuse service |
| MFA/passkeys, recovery, session management | **No** | Authentication/session services |
| DB INSERT/UPDATE credential transactions | Typically **no** | Repository/DB transaction |
| Record password change audit events | Does not receive plaintext into audit | Orchestration and outbox |

The critical point is distinguishing **password hashing** from **password authentication**. The service may return `MATCH` when it knows the candidate password corresponds to the verifier, but that **does not mean the account has logged in successfully**: account state, MFA, step-up, risk policies, and session issuance still remain.

## 2. Recommended Architecture in an Application

```mermaid
flowchart TB
    U[Web / Mobile over HTTPS] --> API[Auth API]
    API --> G[Request validation, rate limit and abuse checks]
    G --> O[Authentication orchestration]
    O --> P[Password policy: length, blocklist, Unicode]
    O --> S[Password hashing service]
    S --> A[Current Argon2id]
    S --> L[Legacy verifier dispatcher if applicable]
    A --> C[Typed result: MATCH, MISMATCH, INVALID...]
    L --> C
    C --> O
    O <--> R[Credential repository]
    R <--> DB[(DB: verifier, input_policy, credential_version)]
    O --> M[MFA / session / account state]
    O --> E[Sanitized audit and telemetry]
```

Here, the password hashing service can be an **internal module/library inside the auth service**—it does not necessarily have to be deployed as a standalone HTTP microservice. Splitting it into a separate network service sends plaintext passwords across **an extra connection, extra tracing/logging, extra access permissions, and another failure point**. Only split it out when there is a clear organizational, privilege, or infrastructure need, accompanied by TLS/mTLS, inter-service identity controls, no-body-logging policies, and storage restrictions.

The orchestration layer is responsible for keeping passwords in memory only for the time required and **not sending plaintext to a persistent queue** just to hash later. If KDF work needs to be offloaded from an event loop, a trusted worker pool **with bounded concurrency** must be used without placing passwords into durable job stores.

## 3. API Contract: Create, Verify, Recommend Upgrade

A conceptual interface is simple enough:

```text
hash_new_password(password, input_policy) -> CredentialVerifier

verify_password(candidate, stored_credential) -> VerificationResult

VerificationResult:
    status: MATCH | MISMATCH | INVALID_VERIFIER
            | UNSUPPORTED_VERIFIER | COST_REJECTED | VERIFY_ERROR
            | INVALID_INPUT
    needs_rehash: boolean   # meaningful only on MATCH

rehash_verified_password(candidate) -> CredentialVerifier
    # Called by orchestration only after successful verification.
```

**Key contract rules:**

- `hash_new_password` **does not** return decryptable ciphertext and does not write to the database itself.
- `verify_password` checks the **server-stored** verifier and never accepts a hash from the client to make authorization decisions.
- `MATCH` is only the result of a single password verification step, **not a login token**.
- `MISMATCH` is different from `INVALID_VERIFIER`. For unauthenticated users, both may return the same generic message; internally, error codes must be separated for investigation.
- `needs_rehash` must be `false` when the password is wrong or the verifier is invalid. **Never rehash an unverified password** to "fix" data.
- `rehash_verified_password` is called only in a flow with proof of correctness and must still guard writes with CAS.

### API Design Pitfalls

```python
# WRONG: storing a fast hash without proper salt or work factor.
password_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()

# WRONG: hashing twice uses new salts, so string comparison is meaningless.
if hasher.hash(candidate) == stored_phc:
    allow_login()

# RIGHT IN PRINCIPLE:
hasher.verify(stored_phc, candidate)
# Then the controller evaluates MFA, account state, and session issuance.
```

The erroneous examples are only meant to point out anti-patterns; do not implement `allow_login()` as if a single verification check were sufficient to authenticate all factors.

## 4. Storage Format: Verifiers Are Data to Protect

An Argon2id string in PHC format typically looks like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
   |       |      |             |            |
 algorithm version work factor   salt         hash
```

The `<...>` segments are **placeholders**, not runnable verifiers. A self-describing format lets the library know the algorithm, version, cost, and salt used for later verification; **no new salt is generated during verification**.

| Data | Security and role |
| --- | --- |
| Algorithm identifier | Selects the right verifier engine; never taken from the user request |
| Algorithm version | Ensures format/computation rules are interpreted properly |
| Work factor | Argon2id `m,t,p`; must be bounded when read |
| Per-record random salt | Does not need to be secret, but must be exact and sufficiently random |
| Derived hash | Sensitive: a copy enables offline password guessing attacks |
| Input encoding/normalization policy | Often requires separate application metadata; cannot be inferred from PHC alone |
| Credential version | Prevents race updates and lazy rehash overwriting a new password |

**Do not return verifiers in user profile APIs, audit logs, error reports, or analytics.** Salt is not a secret like pepper, but the entire verifier string must be protected via access controls, backup security, and DB access restrictions.

## 5. Choosing Algorithms and Libraries

For new systems, **Argon2id** is generally preferred when a maintained library and appropriate resource budget are available. Older systems may use bcrypt, scrypt, or PBKDF2; a practical password hashing service needs a plan to support verification and migration.

| Algorithm | Key parameters | Implementation characteristics | What to avoid |
| --- | --- | --- | --- |
| **Argon2id** | Memory `m`, passes/time `t`, parallelism `p` | Memory-hard, self-describing library/PHC format | Excessive cost causing OOM, too low cost weakening protection |
| **scrypt** | `N`, `r`, `p`, salt, output length | Memory-hard; memory cost grows roughly as `128·N·r` bytes | Failing to check `N,r,p` when reading verifiers |
| **bcrypt** | Logarithmic cost, salt, variant | Mature ecosystem; format usually recognizable | **Common 72-byte input limit** in traditional implementations, silent truncation |
| **PBKDF2-HMAC** | PRF, iterations, salt, output length | Useful when specific compatibility/compliance is required | Low iteration counts or confusing single-pass fast SHA with PBKDF2 |

Do not compare Argon2id `t=3` with bcrypt `cost=12` or PBKDF2 `iterations=600000` as if they shared the same unit. You must **benchmark on the real runtime environment**, balancing verification latency, RAM, throughput, concurrent load, and offline guessing resistance.

**Do not design your own KDF** by iterating SHA-256 or concatenating salts with a custom formula. Use a high-level password hashing API that has been vetted and manages format/parameters.

### Salt, Pepper, and Secret Keys

- **Salt:** random, unique per hash creation; typically stored alongside the verifier, **not secret**. The `PasswordHasher.hash()` API generates salt automatically.
- **Pepper:** an **optional** additional secret managed by the server outside the DB (e.g., secret manager/HSM). It **does not replace salt or work factor**; key version, rotation, access control, and pepper loss scenarios must be designed explicitly.
- **Encryption key:** used to encrypt/decrypt data that needs to be read back; not a direct substitute for a one-way password verifier.

Injecting pepper into an algorithm via unreviewed string concatenation can cause encoding bugs, ambiguity, and migration issues. If an organization requires pepper, use a reviewed design, document every pre/post-processing step, and test the key rotation plan.

## 6. Choosing Work Factors and Resource Budgets

In the Python examples below, the illustrative Argon2id configuration is:

```text
memory_cost = 65536 KiB  = 64 MiB
time_cost   = 3
parallelism = 1
hash_len    = 32 bytes
salt_len    = 16 bytes
```

**This is a practical illustrative configuration, not an immutable standard.** Choose costs based on current security guidance, RAM/CPU budget, and real benchmarks. Cost policy changes require a rollout, legacy verification support, and a post-verification rehash mechanism.

For example, if **80 concurrent KDF operations** each need 64 MiB of working memory, the theoretical working memory alone is nearly:

```text
80 × 64 MiB = 5120 MiB = 5 GiB
```

That does not yet include Python/runtime memory, web workers, caches, DB connections, and library overhead. When receiving thousands of bogus login requests, a per-account limiter **alone is insufficient** because an attacker can vary thousands of distinct identifiers.

The design needs:

1. Rate limiting **before KDF** by trusted source, attempted identifier, tenant, and globally where appropriate.
2. Bounding **concurrent verify/hash operations** with a worker pool/semaphore, including dummy verification and password history checks.
3. **Bounded queues**, timeouts, and backpressure; never persist plaintext passwords in queues.
4. Validating **input** and **cost from stored verifiers** before invoking the library.
5. Monitoring p50/p95/p99 latency, throughput, peak RAM, CPU throttling, OOMs, false positives, and limiter failures.

When using an async framework, running a synchronous password KDF call directly on the event loop can block other requests. Offloading to a bounded trusted pool is an option, but **offloading alone does not solve RAM exhaustion**; concurrency must be bounded both per instance and across the cluster.

## 7. Unicode and Encoding Are Part of the Password Contract

KDF libraries ultimately operate on **bytes**, while users enter Unicode passwords. Two visually nearly identical representations such as `é` (U+00E9) and `e` + combining acute accent (U+0065 U+0301) can produce two different UTF-8 byte sequences.

A possible policy is:

```text
input_policy = "utf8-nfc-v1"

password_unicode
    -> NFC (if required by policy)
    -> consistent UTF-8 encoding
    -> Argon2id/scrypt/bcrypt/PBKDF2
```

**Do not silently `strip()`, `lower()`, `casefold()`, strip accents, or truncate passwords** as you might when normalizing an email address. NFC handles canonical equivalence; it does **not** implicitly lowercase text or remove whitespace.

If a legacy system previously hashed **raw UTF-8**, immediately applying NFC at login will cause some old passwords to fail to match. Therefore, store `input_policy` per credential: for example, `utf8-raw-v0` and `utf8-nfc-v1`. Only convert after verifying successfully under the old policy and rehashing under the new policy; never edit metadata and assume the hash has been upgraded.

Length limits should be measured in **UTF-8 bytes** with appropriate input protection policies; do not rely solely on visual character count to evaluate cost. Traditional bcrypt has an input limit of around **72 bytes**, so library behavior must be verified and silent truncation avoided.

## 8. Python: Implementing an Argon2id Service with Typed Results

The following code is an **illustrative service core**, with no network or database. It intentionally:

- Uses `argon2-cffi.PasswordHasher`, generating salts automatically.
- Applies NFC according to a versioned input policy.
- Checks **verifier length, algorithm, and `m,t,p` bounds** before the KDF call.
- Returns distinct `MATCH/MISMATCH/...` statuses for orchestration to handle.
- Recommends `needs_rehash` after successful verification.

**Install project dependencies** using a package manager/lockfile and verify approved versions; the import example assumes `argon2-cffi` is already available. No passwords need to be written to disk to run the code.

```python
import re
import unicodedata
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


INPUT_POLICY = "utf8-nfc-v1"
MAX_PASSWORD_UTF8_BYTES = 4096  # LAB limit, must be evaluated per app.
MAX_VERIFIER_CHARS = 512

# Accepts only Argon2id PHC format in this example policy. Illustrative parser,
# does not replace full library parsing/validation.
ARGON2ID_PHC = re.compile(
    r"\$argon2id\$v=(?P<v>\d{1,3})"
    r"\$m=(?P<m>\d{1,8}),t=(?P<t>\d{1,3}),p=(?P<p>\d{1,2})"
    r"\$(?P<salt>[A-Za-z0-9+/]{22,86})"
    r"\$(?P<digest>[A-Za-z0-9+/]{22,86})"
)


class VerifyStatus(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    INVALID_INPUT = "invalid_input"
    INVALID_VERIFIER = "invalid_verifier"
    UNSUPPORTED_VERIFIER = "unsupported_verifier"
    COST_REJECTED = "cost_rejected"
    VERIFY_ERROR = "verify_error"


@dataclass(frozen=True)
class CredentialVerifier:
    verifier: str
    input_policy: str


@dataclass(frozen=True)
class VerificationResult:
    status: VerifyStatus
    needs_rehash: bool = False

    @property
    def matched(self) -> bool:
        return self.status is VerifyStatus.MATCH


class PasswordInputError(ValueError):
    pass


class PasswordHashingService:
    def __init__(self):
        # LAB config. In production load an approved, benchmarked policy
        # managed via trusted deployment configuration.
        self._hasher = PasswordHasher(
            type=Type.ID,
            time_cost=3,
            memory_cost=65536,  # KiB = 64 MiB
            parallelism=1,
            hash_len=32,
            salt_len=16,
        )

    @staticmethod
    def _prepare(password: str) -> str:
        if not isinstance(password, str):
            raise PasswordInputError("invalid password input")

        # Check before normalizing to reject oversized inputs early.
        try:
            raw_byte_length = len(password.encode("utf-8", errors="strict"))
        except UnicodeEncodeError as exc:
            raise PasswordInputError("invalid Unicode") from exc
        if raw_byte_length > MAX_PASSWORD_UTF8_BYTES:
            raise PasswordInputError("input too large")

        prepared = unicodedata.normalize("NFC", password)
        if len(prepared.encode("utf-8", errors="strict")) > MAX_PASSWORD_UTF8_BYTES:
            raise PasswordInputError("normalized input too large")
        return prepared

    @staticmethod
    def _preflight(verifier: str) -> VerifyStatus | None:
        if not isinstance(verifier, str) or len(verifier) > MAX_VERIFIER_CHARS:
            return VerifyStatus.INVALID_VERIFIER
        if not verifier.startswith("$argon2id$"):
            return VerifyStatus.UNSUPPORTED_VERIFIER

        matched = ARGON2ID_PHC.fullmatch(verifier)
        if matched is None:
            return VerifyStatus.INVALID_VERIFIER

        version = int(matched["v"])
        memory = int(matched["m"])    # KiB
        time_cost = int(matched["t"])
        parallelism = int(matched["p"])

        if version != 19:
            return VerifyStatus.UNSUPPORTED_VERIFIER

        # Resource policy for LAB, not a universal standard.
        # Reading legacy records with different costs requires separate policy and dispatcher.
        if not (
            8192 <= memory <= 262144
            and 1 <= time_cost <= 8
            and 1 <= parallelism <= 4
            and memory >= 8 * parallelism
        ):
            return VerifyStatus.COST_REJECTED
        return None

    def hash_new(self, password: str) -> CredentialVerifier:
        prepared = self._prepare(password)
        return CredentialVerifier(
            verifier=self._hasher.hash(prepared),
            input_policy=INPUT_POLICY,
        )

    def verify(
        self, candidate: str, stored: CredentialVerifier
    ) -> VerificationResult:
        if stored.input_policy != INPUT_POLICY:
            # Legacy input policies need a tested verification branch,
            # DO NOT arbitrarily try NFC/RAW until one matches.
            return VerificationResult(VerifyStatus.UNSUPPORTED_VERIFIER)

        preflight = self._preflight(stored.verifier)
        if preflight is not None:
            return VerificationResult(preflight)

        try:
            prepared = self._prepare(candidate)
        except PasswordInputError:
            return VerificationResult(VerifyStatus.INVALID_INPUT)

        try:
            self._hasher.verify(stored.verifier, prepared)
            needs_rehash = self._hasher.check_needs_rehash(stored.verifier)
        except VerifyMismatchError:
            return VerificationResult(VerifyStatus.MISMATCH)
        except (InvalidHashError, VerificationError, ValueError):
            # Do not treat malformed hash or library errors as wrong password.
            return VerificationResult(VerifyStatus.VERIFY_ERROR)

        return VerificationResult(
            status=VerifyStatus.MATCH,
            needs_rehash=needs_rehash,
        )


service = PasswordHashingService()
credential = service.hash_new("MậtKhẩuVíDụ-ĐủDài!")
assert service.verify("MậtKhẩuVíDụ-ĐủDài!", credential).matched
assert service.verify("KhácMậtKhẩu", credential).status is VerifyStatus.MISMATCH
```

**Scope of the example:** the service illustrates Argon2id and a single input policy only. It should not be used verbatim as a complete production module. You must add password strength policies, blocklists, a rate-limiter service, worker limits, error monitoring, transaction handling, legacy support, and load testing. The `MAX_PASSWORD_UTF8_BYTES` and `m,t,p` bounds in the code **are LAB choices**, not universal parameters. Older verifiers falling outside those bounds may need a dedicated controlled legacy path rather than permanent rejection without a plan.

### Why Perform Preflight Checks Before Verify?

A stored verifier can be corrupted by a buggy migration, data corruption, programming bug, or tampering by an actor with DB write privileges. If the `m` field contains a number causing the library to allocate tens of GiB of RAM, a single login request could turn into a denial of service.

Preflight should check **allowed algorithms, PHC structure, length, parameter values, and resource budgets** before running the KDF. The regex in this article only checks the structural frame and character set; **the Argon2id library remains the final authority verifying cryptographic format/values**. For production-grade hardening, also evaluate version, decoded salt/hash byte lengths, canonical encoding, and permitted legacy variants.

**Never return to an unauthenticated caller** details like "valid account, but hash is corrupted" or "this user uses bcrypt cost 10." That is internal information and can enable account enumeration.

## 9. Checking Service Results and Distinguishing Errors

| `VerifyStatus` | Internal meaning | Handling at orchestration |
| --- | --- | --- |
| `MATCH` | Candidate password matches current verifier | Continue checking account state, MFA, rate policy, issue session if satisfied |
| `MISMATCH` | Valid verifier exists, but password is incorrect | Generic rejection, record failed attempt |
| `INVALID_INPUT` | Input invalid or exceeds limits | Reject appropriately, do not log input |
| `INVALID_VERIFIER` | Invalid structure/length | Fail closed, log technical error code and inspect data |
| `UNSUPPORTED_VERIFIER` | Not supported Argon2id/current policy | Dispatch to **permitted** legacy path or recovery |
| `COST_REJECTED` | Cost outside permitted budget | Fail closed, trigger resource alert; do not attempt fast hash |
| `VERIFY_ERROR` | Library, parser, or verifier failure during verification | Fail closed, separate operational incident from wrong password |

**Public API responses do not need to reflect every internal code 1:1.** For example, on unauthenticated login attempts, a generic message such as "Invalid credentials" generally avoids revealing whether an account exists. Infrastructure dependency outages can return an appropriate transient error; internally, the difference must be known so corrupted data is not counted as "wrong password" or mistakenly triggers account lockouts.

### Exceptions in `argon2-cffi`

- `VerifyMismatchError` indicates the password did not match and is a subclass of `VerificationError`.
- `InvalidHashError` indicates invalid verifier/format.
- `VerificationError` is broader than mismatch and may relate to other verification issues.

**Catch specific exceptions before broader ones.** Avoid writing:

```python
try:
    ph.verify(stored, candidate)
except VerificationError:
    # WRONG if you want to distinguish corruption from wrong password:
    return "WRONG_PASSWORD"
```

Failing closed on all errors is good, but **internal classification must be accurate** for incident investigation and to avoid creating a "if the hash errors, skip the password" bypass.

## 10. Registration Flow Integration: Hash Before INSERT

During account registration, the system must check policies and abuse limits **before** running CPU/RAM-intensive KDF operations; store the **verifier**, never store plaintext passwords in a staging table to batch-hash later.

```text
POST /register over HTTPS
  -> validate payload/identifier/password and rate limit
  -> check common/breached passwords per policy
  -> service.hash_new(password)
  -> DB transaction INSERT account + verifier + input_policy
  -> UNIQUE constraint prevents duplicate identifiers
  -> issue email verification token (contains no password)
  -> response contains no verifier
```

**Rely on a database UNIQUE constraint**, not a "SELECT email does not exist" check, to prevent race conditions. If hashing has finished but INSERT fails, do not write plaintext to a queue/cache for retry. You can execute the KDF **before opening a short DB transaction**, avoiding holding locks across the entire hash computation.

### Illustrative Credential Table

```sql
-- PostgreSQL example, not the only possible schema.
CREATE TABLE password_credentials (
    account_id BIGINT PRIMARY KEY,
    verifier TEXT NOT NULL,
    input_policy VARCHAR(40) NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Application INSERT statements use parameter binding.
-- NO plaintext_password, temporary_plaintext, or debug_password columns.
```

In practice, organizations may use a separate accounts table, version fields for factor tracking, or an event-driven schema. What matters is **storing only fields needed for verification and lifecycle**, restricting read permissions on verifiers, controlling exports/backups, and keeping this field out of client-facing serializers.

## 11. Login Flow Integration: Verification Does Not Equal Session Issuance

A properly ordered login path typically consists of:

1. Receive request over HTTPS, validate input, and determine IP from a trusted proxy.
2. Rate limit **before KDF** by source, attempted identifier, and service-wide budget.
3. Look up account/credential by canonicalized identifier. **Do not apply identifier normalization to the password.**
4. Preflight format/cost before verification.
5. Call `verify_password` and handle internal status codes.
6. When the password matches, check account state, forced-change flag, MFA/step-up, and device risk.
7. Issue a session/full token only after **all authentication policies are satisfied**.
8. If eligible for rehash, update the verifier via CAS so rehashing never overwrites a changed password.

```mermaid
flowchart TD
    A[POST login] --> B[Rate limit + input validation]
    B --> C[Lookup account/credential]
    C --> D[Verifier preflight + KDF resource budget]
    D --> E[PasswordHashingService.verify]
    E --> F{Result}
    F -->|MISMATCH| G[Generic rejection, record failure]
    F -->|INVALID/UNSUPPORTED/ERROR| H[Fail closed, internal error code]
    F -->|MATCH| I[Check account state]
    I --> J[MFA / step-up / risk]
    J --> K{Policy satisfied?}
    K -->|No| L[Do not issue full session]
    K -->|Yes| M[Issue session, handle hash upgrade if needed]
```

### Non-Existent Accounts and Timing

If non-existent accounts are rejected immediately while real accounts always run Argon2id, response timing can reveal account existence. Some systems use a **precomputed valid dummy verifier** to reduce the timing discrepancy, however:

- Dummy KDF still consumes CPU/RAM, so it must be subject to **the same rate limiting and concurrency limits**.
- Do not generate a fresh random dummy hash per request.
- Do not promise "absolute constant-time" APIs: DB/cache/network, old/new KDF costs, and schedulers still introduce variance.
- Test for enumeration across messages, status codes, timing, rate-limit keys, and error paths.

MFA does not replace password hashing; a correct password alone is not enough to bypass MFA. If a user logs in with a breached password, a forced-password-change workflow must require independent proof under the threat model rather than letting anyone with the old password take over via forced reset.

## 12. Password Change/Reset: Same Service, Different Authorization

The password hashing service can be reused to generate verifiers in:

- **Change password:** logged-in user with appropriate reauthentication/step-up, potentially requiring verification of the current password.
- **Reset password:** user completes a recovery flow with a token/grant matching the account, purpose, TTL, and single-use constraints.
- **Forced change:** account restricted due to suspected password compromise; do not treat the compromised password as the sole independent proof to clear the forced state.
- **Initial enrollment:** user completes an invitation/enrollment token bound to the account with verifiable proof.

These flows **do not share the same authorization**, even though they all call `hash_new`. Controllers must never let the client pass `purpose="reset"` and skip authorization checks; scope/grant must be determined and verified server-side.

Upon completion:

1. **Correct account and intended purpose** are verified.
2. New password passes policy, blocklist, and Unicode/byte checks.
3. A new verifier and **new salt** are generated by the service.
4. Update verifier along with credential version, reset/forced-change state, and token/grant inside a **transaction/CAS**.
5. Revoke sessions/refresh tokens and emit notifications via outbox/audit.

**Never store plaintext passwords in recovery cases, support tickets, queues, or emails.** Password KDFs cannot be "decrypted" to read back old passwords; if forgotten, use a verified reset flow instead of sending passwords back.

## 13. Rehashing on Work Factor Upgrade or Algorithm Migration

When increasing Argon2id cost or migrating from bcrypt/scrypt/PBKDF2 to Argon2id, stored verifiers **do not change on their own**. A sound *lazy rehash* workflow:

```text
1. Look up stored credential and input_policy.
2. Verify successfully using old algorithm/cost/salt.
3. If password is valid and policy is newer:
   - prepare input according to current policy;
   - compute new hash with new salt and current cost;
   - CAS UPDATE verifier + input_policy conditioned on old version.
4. If CAS fails: DO NOT overwrite; a concurrent change occurred.
5. Do not mark "user changed password" solely due to a rehash.
```

**You cannot "upgrade" salt or cost by editing the PHC string.** A fresh KDF computation must be run on the verified candidate password.

### Conditional SQL Update

```sql
UPDATE password_credentials
SET verifier = :new_verifier,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :old_credential_version
  AND verifier = :old_verifier
RETURNING credential_version;
```

If the UPDATE returns **0 rows**, the rehash flow must not retry blindly or drop the condition: the password may have been changed by another request. If the transaction commits, do not update `password_changed_at` because the user **did not change their password**, only how the verifier is stored.

In systems with `password_change_required` or a security-event version, upgrading the hash **must not clear forced-password-change flags**, alter MFA state, or weaken session revocation mechanisms.

### Concurrent Login and Password Change

```mermaid
sequenceDiagram
    participant Login
    participant DB
    participant Change
    Login->>DB: Read verifier H0, version 10
    Change->>DB: Read verifier H0, version 10
    Login->>Login: Verify password OK and prepare rehash H1
    Change->>Change: Verify change auth, hash new password H2
    Change->>DB: CAS version 10 -> H2, version 11
    DB-->>Change: Commit succeeded
    Login->>DB: CAS version 10 -> H1
    DB-->>Login: 0 rows, conflict
    Note over Login,DB: Do not overwrite new password H2 with H1
```

If the old password was verified before the account changed passwords and the login request continues, **MFA/session orchestration must re-check state/epoch** per policy so a new session is not issued from stale authentication state. CAS protects the verifier record, not the session automatically.

## 14. Legacy Verifier Dispatcher and Multi-Algorithm Migration

Many applications carry user bases across multiple eras:

```text
$argon2id$...          -> Argon2id
$2b$... or $2a$...     -> permitted bcrypt variant
<app-defined scrypt>   -> scrypt params + salt + hash
<app-defined pbkdf2>   -> PRF + iterations + salt + hash
```

Not all scrypt/PBKDF2 formats share a single standardized PHC representation across libraries; **you must document the actual format used**, rather than guessing from field names. For bcrypt, you must know the variant, encoding, and long-input handling in the historical library.

Design an **allowlist-based dispatcher**:

```text
verify(stored_credential, password_candidate):
    algorithm = parse_stored_algorithm(stored_credential.verifier)
    if algorithm not in ALLOWED_LEGACY_AND_CURRENT:
        return UNSUPPORTED_VERIFIER
    if not bounds_ok(algorithm, stored_params):
        return COST_REJECTED
    prepared = apply_record_input_policy(candidate)
    result = verifier_for(algorithm).verify(prepared, stored_verifier)
    if result MATCH and needs_migration:
        recommend rehash with current Argon2id policy
    return result
```

**The algorithm identifier comes from the server-managed record**, not from a client-supplied parameter. Never fall back from a broken verifier to `SHA-256(password)` or try every algorithm until one matches: that is an exploitable downgrade path that also increases KDF/DoS exposure.

### Example PBKDF2-HMAC Verification for an Explicit Legacy Format

The snippet below is an **adapter-layer example**, assuming the application has read a trusted record with PRF=HMAC-SHA256, byte-encoded salt/derived key, and stored iterations:

```python
import hashlib
import hmac


def verify_legacy_pbkdf2_sha256(
    password_bytes: bytes,
    *,
    salt: bytes,
    stored_derived_key: bytes,
    iterations: int,
) -> bool:
    # Parameters are an EXAMPLE allowlist/resource policy.
    # Older/too-low bounds must be evaluated in a separate migration plan.
    if not 100_000 <= iterations <= 2_000_000:
        raise ValueError("unsupported PBKDF2 cost")
    if not 16 <= len(salt) <= 64:
        raise ValueError("invalid salt")
    if len(stored_derived_key) != 32:
        raise ValueError("invalid derived-key length")

    candidate_key = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        salt,
        iterations,
        dklen=32,
    )
    return hmac.compare_digest(candidate_key, stored_derived_key)
```

**Do not treat this snippet as a complete verifier format:** the adapter must properly parse historical data, bound cost before the KDF, apply per-record input normalization, update historical records only if policy permits, and **never** generate a new salt during verification.

For scrypt, `N,r,p` parameters govern memory/CPU; for bcrypt, the common 72-byte limit and library-specific prefix variants must be handled. Verify actual legacy library behavior before migrating; do not silently truncate or prehash inputs in a new way.

## 15. Pepper, Secret Management, and Rotation

Pepper is an optional secret that limits impact when **only the DB verifiers are exposed** while the application server secrets remain uncompromised. However, it introduces operational dependencies:

- **Access control:** pepper lives in a secret manager/HSM, never alongside DB backups, never logged, and never hard-coded.
- **Format:** the service must know which pepper version was used; when using HMAC or pre/post-processing constructions, use a reviewed design with consistent encoding/order.
- **Rotation:** if an old pepper is lost and verification is no longer possible, password resets may be required; old hashes cannot be converted to a new pepper by editing metadata.
- **Availability:** secret manager outages must not cause the system to skip pepper or fall back to fast hashing "to keep login working."
- **Threat model:** if an attacker compromises both the application and the secret manager, pepper does not provide independent unconditional protection.

**Salt must still be unique and random per password** even when pepper is used. Never equate pepper with a client-provided salt or a reversible encryption "secret key."

Unless there is a clear requirement, a sound Argon2id design with per-record salt, benchmarked cost, and protected DB/logs/sessions is usually better than inventing a complex pepper scheme that breaks compatibility.

## 16. Rate Limiting and Account Enumeration Prevention

Password hashing is intentionally resource-intensive; Internet-facing auth endpoints are where attackers can force the server to execute KDFs. A practical policy typically needs:

| Layer | What to achieve |
| --- | --- |
| By **trusted** IP/prefix | Mitigate bursts; do not trust `X-Forwarded-For` from clients bypassing trusted proxies |
| By attempted identifier | Slow guessing against a single account across many IPs; apply to non-existent identifiers too |
| By account/tenant/global | Mitigate spraying and distributed load without overly harsh tenant-wide lockouts |
| In-flight KDF count | Preserve CPU/RAM budgets even if requests pass multiple independent limiters |
| By MFA/reset/recovery | Limit OTP attempts, email sends, and token checks; do not treat valid password as full auth |
| By dependency | Protect Redis, DB, secret manager, and API providers during failures |

**Do not count only wrong passwords after verification**: requests for non-existent accounts, real accounts, or even a **correct** password prior to MFA must still pass admission limits before consuming resources.

Using a dummy verifier to reduce timing enumeration does not guarantee constant-time execution. Test against realistic traffic, control error handling for non-existent accounts and malformed hashes, and avoid returning algorithm/version status in responses.

Avoid prolonged hard account lockouts after just a few failed attempts: attackers can deliberately lock out victims. Prefer controlled backoff, step-up challenges, and secure recovery paths while monitoring false positives for users behind shared NAT.

## 17. Dependency Injection, Configuration, and Secret Protection

Do not let multiple controllers instantiate `PasswordHasher` with ad-hoc parameters. Create **one controlled policy configuration** and inject the service:

```text
AuthCompositionRoot:
    PolicyStore (approved, versioned)
      -> PasswordHashingService
      -> CredentialRepository
      -> Login / Registration / PasswordChange / Reset orchestrators
      -> RateLimiter / KDFWorkerBudget / MFA / SessionManager
```

Key controls:

1. **Cost configuration** requires review and a deployment plan; never let clients send `m,t,p` or `algorithm=md5` to pick the verification path.
2. **Versioning:** every node must know how to verify hashes created by a new policy before rollout. In multi-node deployments, roll out in compatibility order.
3. **Feature flags:** if migrating legacy records, gate rehash capability, track errors, and support orchestration-level rollback; rollback must not break reading newly created verifiers.
4. **Secret manager:** use only for pepper/keys (if applicable); never expose in environment dumps or logs. Normal salts do not need a secret manager.
5. **DB privileges:** the auth service gets appropriate access to credentials; profile/reporting services do not need to read verifiers.
6. **Never cache plaintext passwords** in Redis/sessions; if caching credentials, assess TTL/consistency/security risks and avoid needlessly expanding hash exposure.
7. **Libraries:** pin versions, monitor security advisories, and test API/format and policy upgrades before deploying.

Do not put all logic into a single "god service." The password hashing service should stay **as purely cryptographic logic** as possible, while authorization/session decisions live in orchestration and transactions live in the repository.

## 18. Observability: Measuring Success Without Leaking Passwords

Metrics and logs help evaluate cost, library errors, and migration incidents. However, improper logging can undo all efforts to avoid storing plaintext.

| Internal metric/event | Useful for | Data **never** to log |
| --- | --- | --- |
| `password_verify_duration_ms` p50/p95/p99 | Benchmarking and SLOs | Password or input bytes |
| `password_hash_duration_ms` | Cost rollouts | Plaintext and full verifier |
| `verification_status_count` by error code | Identifying malformed/cost issues | Raw usernames broadly if unnecessary |
| `needs_rehash_total` / `rehash_cas_conflict` | Migration progress and race detection | Old/new hashes in logs |
| `kdf_concurrency` / `queue_depth` | OOM and timeout protection | Payloads containing passwords |
| `unsupported_algorithm_count` | Unexpected legacy records | Full verifier contents |
| `rate_limit_denied_total` | Detecting brute force/stuffing | OTPs, reset tokens |
| `credential_change_event` | Auditing change and recovery auth | Old/new passwords, pepper |

**Never log** `repr(password)`, login request bodies, password verifiers, full PHC salt+hash strings, OTPs, or reset tokens. When account correlation is needed, use an access-controlled internal account ID or pseudonymized key (e.g., HMAC) with explicit retention and access policies.

Avoid passing raw exception strings from KDF libraries directly into responses or unredacted monitoring tools; depending on wrapper layers, they could contain verifier/payload details. Use **standardized error codes** and a correlation ID.

## 19. Testing the Service: Properties, Integration, and Load

The fact that two `hash()` calls return different strings **does not indicate a bug**: random salts make verifiers differ even for identical passwords. What needs testing is that **the same password verifies successfully against its stored verifier**, wrong passwords fail, and error states create no bypasses.

### Python Unit Tests for the Illustrative Core

```python
def test_same_password_creates_distinct_verifiers():
    svc = PasswordHashingService()
    first = svc.hash_new("MậtKhẩuDàiDùngChoTest123!")
    second = svc.hash_new("MậtKhẩuDàiDùngChoTest123!")
    assert first.verifier != second.verifier
    assert svc.verify("MậtKhẩuDàiDùngChoTest123!", first).matched
    assert svc.verify("MậtKhẩuDàiDùngChoTest123!", second).matched


def test_wrong_password_and_invalid_format():
    svc = PasswordHashingService()
    valid = svc.hash_new("AnotherLongPassword123!")
    assert svc.verify("wrong", valid).status is VerifyStatus.MISMATCH
    corrupted = CredentialVerifier(
        verifier="$argon2id$not-a-valid-phc",
        input_policy=INPUT_POLICY,
    )
    assert svc.verify("anything", corrupted).status is VerifyStatus.INVALID_VERIFIER


def test_cost_limit_before_kdf():
    svc = PasswordHashingService()
    forged = CredentialVerifier(
        verifier=(
            "$argon2id$v=19$m=99999999,t=3,p=1$"
            "AAAAAAAAAAAAAAAAAAAAAA$BBBBBBBBBBBBBBBBBBBBBB"
        ),
        input_policy=INPUT_POLICY,
    )
    assert svc.verify("anything", forged).status is VerifyStatus.COST_REJECTED


def test_unicode_nfc():
    svc = PasswordHashingService()
    first = svc.hash_new("MotKhau_\u00e9_DuDai")
    assert svc.verify("MotKhau_e\u0301_DuDai", first).matched
```

**Do not run load benchmarks using real password data.** The tests above use synthetic strings. During integration, also test database states, legacy libraries, HSM/Redis outages, forced-change flags, MFA, and rollbacks.

### Integration Test Matrix

```text
01. Valid registration -> DB contains only verifier + input_policy, no plaintext.
02. Concurrent registration with same email -> UNIQUE constraint blocks duplicate record.
03. Hashing same password twice -> verifiers differ in salt, both verify successfully.
04. Wrong password -> MISMATCH, no session issued, no rehash.
05. Malformed PHC verifier -> INVALID, fail closed, internal alert.
06. Verifier with extreme m/t/p -> COST_REJECTED before KDF call.
07. Unsupported algorithm -> UNSUPPORTED, no SHA-256 fallback.
08. Unicode NFC equivalent -> verifies per stored input policy.
09. Legacy raw credential -> verifies under raw, migrates via CAS after match.
10. bcrypt password > 72 bytes -> handled per legacy policy, no silent truncation.
11. Abnormal PBKDF2 iterations -> rejected before KDF or handled by legacy policy.
12. Non-existent account -> does not leak existence via clear response/timing differences.
13. Correct password but incomplete MFA -> NO full session.
14. Concurrent login rehash and password change -> CAS does not overwrite new password.
15. Forced-change flag active -> lazy rehash does not clear the flag.
16. Wrong account/purpose/expired recovery grant -> verifier unchanged.
17. Used reset token, two competing requests -> at most one transaction commits.
18. Redis rate limiter outage -> load shedding does not open unlimited KDFs.
19. Many concurrent verifications -> bounded worker pool, no OOM.
20. Full verifier, password, OTP, pepper in logs -> strictly absent.
21. Argon2id cost upgrade -> needs_rehash true after successful verification.
22. Repo CAS failure -> no unconditional retry write.
23. Password change -> old sessions/tokens revoked per policy.
24. Multi-node rollout -> older nodes can verify new format if permitted.
25. Transient secret manager/DB outage -> no KDF/pepper/proof bypass.
26. API responses -> do not return password, verifier, or sensitive metadata.
```

## 20. Real-World Application Scenarios

### Scenario A — Each Endpoint Uses a Different Algorithm

Registration uses bcrypt cost 10, password change uses single-pass SHA-256, and reset uses Argon2id. Some accounts get downgraded after changing their password.

**Remediation:** every flow creating new verifiers must call one current password hashing service/config; only the legacy verify adapter is permitted to read old formats. Never let controllers pick a "cheaper algorithm" from the request.

### Scenario B — Raising Argon2id Cost Overloads Login

Operations increases memory cost without benchmarking concurrent request capacity. Servers OOM during login spikes.

**Remediation:** benchmark single-request and concurrent workloads, cap KDF concurrency and queues, perform data-driven rollouts, and keep old-hash verification intact. Never switch to SHA-256 to rescue performance.

### Scenario C — Corrupted Hash Still Allows Login for "Good UX"

A verifier becomes corrupted. The code catches all exceptions, treats the account as having no password, and creates a session so the user can fix it.

**Remediation:** fail closed; distinguish `INVALID_VERIFIER` from `MISMATCH` in telemetry, guide the user through properly authenticated recovery, and never grant login access from corrupted data.

### Scenario D — Legacy bcrypt Truncated at 72 Bytes

A user has a very long passphrase. The new system uses Argon2id, while the legacy bcrypt adapter accepts/truncates input differently than before.

**Remediation:** verify legacy library behavior and actual encoding policy; do not silently swap pre-hashing or truncation. After valid verification, migrate to Argon2id with an explicit input policy.

### Scenario E — Login Rehash Overwrites Password Reset

Login reads H0 and starts computing a new hash H1 to upgrade cost. Concurrently, the user resets their password and saves H2.

**Remediation:** login rehash uses CAS conditioned on credential version and the old verifier; if the reset already committed, the rehash is rejected. Never force-write H1 with an unconditional UPDATE.

### Scenario F — Hashes Logged Because "They Aren't Plaintext"

A developer logs the entire PHC string for debugging; logs are broadly accessible and retained long-term.

**Remediation:** PHC verifiers are still valuable for offline guessing attacks. Log only error codes and algorithm family if truly necessary, without binding them to clear account identifiers in broadly readable stores. Never log full salt+hash values.

### Scenario G — Password Hashing Split Into a Microservice

The system adds an HTTP hashing service and inadvertently enables request-body tracing; plaintext now traverses multiple layers.

**Remediation:** re-evaluate the boundary. An internal library is often preferable; if a network service is required, enforce authenticated/encrypted inter-service channels, prevent payload logging, restrict permissions and telemetry, and verify failure protections.

### Scenario H — Compromised Password Gets Rehashed

The system detects an active password in a breached database. A worker rehashes it to a higher cost and clears the forced-change flag.

**Remediation:** rehashing the same password does not change the known secret. A **new** password and properly authorized recovery/step-up are required rather than clearing the forced-change state automatically.

### Scenario I — Adding Pepper Without a Rotation Plan

The application puts a pepper string in a secret manager without storing a key version. When rotating keys, old accounts can no longer be verified.

**Remediation:** apply pepper only with a versioned design, controlled legacy verification support, and a recovery plan if the secret is lost; never fall back to plaintext or fast hashing on key failure.

### Scenario J — Multi-Tenant Sharing an IP Behind NAT

Overly strict IP-only rate limiting blocks thousands of employees on a shared network, while a distributed botnet still probes many accounts.

**Remediation:** combine multiple rate-limit keys, monitor false positives and KDF concurrency, and extract client IPs from trusted proxies. The password hashing service should not make IP risk decisions itself, but orchestration must enforce limits before calling it.

## 21. Production Readiness Checklist

| Question | Passing condition |
| --- | --- |
| Do all verifier-creation flows use a shared policy API? | Register/change/reset/enrollment do not hash ad hoc |
| Is the password hashing library maintained and version-pinned? | No custom KDF implementation; upgrade tests exist |
| Are unique salts generated with a CSPRNG? | New hashes generate new salts stored with the verifier |
| Is algorithm/version/cost/input-policy metadata complete? | Every verifier can be read and verified accurately |
| Is Argon2id cost benchmarked under realistic load? | Data covers p95/p99, peak RAM, and KDF concurrency |
| Are raw input and Unicode policies enforced? | No silent trimming, lowercasing, or truncation |
| Is cost/format preflighted before KDF execution? | Corrupted verifiers or extreme costs cannot cause OOM |
| Are mismatch, invalid, unsupported, and dependency errors separated? | Fail closed, accurate telemetry, responses do not leak accounts |
| Are legacy bcrypt/scrypt/PBKDF2 supported safely? | Allowlist dispatcher, resource limits, and migration plan |
| Does rehashing run only after valid verification and use CAS? | No metadata editing, no overwriting newer passwords |
| Are rate limits and KDF workers/queues bounded? | Brute force/DoS cannot exhaust capacity |
| Are MFA/session/recovery policies separate from hashing? | `MATCH` alone never creates a full session |
| Are logs, queues, and caches free of plaintext? | No passwords persisted in auxiliary systems |
| Are both verifiers and backups protected? | DB ACLs, auditing, retention, never returned to clients |
| If using pepper, are secret management and rotation in place? | No hard-coding, no sudden loss of verification capability |
| Do schemas/transactions prevent races on change/reset? | Verifier, version, grant, and audit/outbox remain consistent |
| Are Unicode, malformed PHC, legacy, and race cases tested? | Unit/integration/security tests with test vectors |
| Are library errors, KDF memory, and rehashes monitored? | Metrics exclude passwords, hashes, and OTPs |
| Is deployment rollback compatible with new hashes? | Older nodes do not corrupt or reject approved formats |
| Is account recovery documented for corrupted verifiers? | No bypassing password verification to "auto-repair" |

## 22. Key Takeaways

- **A password hashing service is a shared boundary** for creating and verifying password verifiers; it does not replace rate limiting, MFA, sessions, or password-change authorization.
- **Argon2id** is generally preferred for new systems when appropriate; bcrypt, scrypt, and PBKDF2 require **legacy adapters** with exact format/cost handling—never downgrade to standalone SHA-256.
- **Per-record random salts, work factors, and input policies** are part of verification data. PHC captures algorithm/cost/salt/hash, while Unicode normalization may require separate application metadata.
- **Never store plaintext or log full verifiers.** Clear passwords should exist only inside the minimal trusted processing scope, never in caches, queues, or analytics.
- **Validate structure and cost budgets before the KDF; bound concurrent executions** to prevent CPU/RAM exhaustion from online requests or corrupted verifiers.
- **`MATCH` is one step of login, not full authentication.** Account state, MFA/step-up, and session controls must still apply.
- **Rehash after successful verification and update via CAS**; never alter old hash metadata, clear forced-change flags, or overwrite recently reset passwords.
- **Design for testability and operations:** typed-result APIs, versioned policies, benchmarks, unit/integration tests, minimal telemetry, and migration procedures.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): algorithms, salt, pepper, work factors, rehashing, and verifier storage.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login protection, reauthentication, anti-enumeration, and MFA.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): recovery tokens, password changes, and preventing reset abuse.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifiers, Unicode, guessing resistance, and authenticator lifecycle.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id, memory hardness, and parameters.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): configuration and memory-hard KDF properties of scrypt.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, salt, PRF, and iterations.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `PasswordHasher.hash()`, `verify()`, `check_needs_rehash()`, and exceptions.
- [Python — hashlib](https://docs.python.org/3/library/hashlib.html): `pbkdf2_hmac` and `scrypt` APIs for policy-compliant adapter implementations.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): Unicode normalization forms and canonical equivalence.
