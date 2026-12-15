# Password Verification APIs: Using Libraries Properly and Designing Secure Login Flows

## 1. What problem does a verification API solve?

A **password verification API** is the interface that checks whether a user-supplied candidate password matches a **stored password verifier**. At the library level, it typically takes the form of `verify(stored_hash, candidate)`, `checkpw(candidate_bytes, stored_hash)`, or a key derivation function combined with a safe comparison. At the application level, this verification is **one step** inside login, password change, password reset, and hash upgrade flows—not the entire authentication process.

In the **Libraries and APIs** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to understand how to securely store and verify passwords against offline guessing threats, distinguish password hashing from general encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, apply salts, tune computational costs, upgrade hashes, and protect login flows.

For example, the database stores:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

This is an **illustrative format**, not a valid verifier, since the bracketed parts are placeholders. At login, the application **does not create a new hash with a random salt and compare the two strings**. It calls the `verify` API with the **old verifier**, allowing the library to read the exact algorithm, salt, and cost encoded in the record; only afterward does it decide whether a new verifier must be created.

> **Rule:** *Verify using stored parameters; create new verifiers using current policy.* Do not replace password hashing with direct SHA-256/MD5, do not trust an algorithm chosen by the client, and do not treat `verify=True` as sufficient to issue a session.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **password hashing**, **password verification**, **rehashing/migration**, and the **login endpoint**.
2. Properly use Argon2id `PasswordHasher.verify`, bcrypt `checkpw`, and metadata-controlled scrypt/PBKDF2 verification.
3. Correctly interpret **MATCH, MISMATCH, ERROR**; never treat a corrupt verifier or provider failure as a wrong password.
4. Control algorithms, cost parameters, formats, lengths, and memory to prevent **KDF DoS** from corrupt metadata or automated requests.
5. Design HTTP APIs resistant to **account enumeration**, brute force, credential stuffing, and log data leaks.
6. Perform **rehashing after successful verification**, manage database conflicts, and migrate legacy algorithms.
7. Test password APIs across multiple algorithms, versions, Unicode, concurrency, corrupt data, and timing risks.

## 2. Two API layers that must remain separate

The term "verification API" can refer to either the **password KDF library API** or the **application authentication HTTP API**. Confusing the two layers often turns a KDF result directly into granted access.

| Layer | Example interface | Inputs | Outputs | What it does **not** handle automatically |
| --- | --- | --- | --- | --- |
| **Password KDF library** | `PasswordHasher.verify(stored, candidate)` | Stored verifier and candidate password | Match, mismatch, or format error | MFA, rate limits, account policy, sessions |
| **Internal verifier adapter** | `verify_password(record, candidate)` | Verifier + trusted metadata + bounded input | `MATCH/MISMATCH/ERROR`, `needs_rehash` | Final login authorization decision |
| **Auth service** | `authenticate(identifier, password, context)` | Request and risk signals | Authentication step outcomes / step-up | Self-proving challenges/MFA via password alone |
| **HTTP endpoint** | `POST /v1/auth/login` | HTTPS payload + required cookies/headers | Public response, session after policy | Exposing internal verifier, salt, cost, account existence |

A **password verifier** is data such as an Argon2id PHC string, bcrypt modular-crypt string, or a record containing salt/iterations/digest for PBKDF2/scrypt; it is **not an encrypted password that can be decrypted**. The library matches candidates through parameterized computation, not by "decrypting the hash."

### 2.1. Data flow within a request

```mermaid
flowchart TD
    A["Client sends identifier and password over HTTPS"] --> B["Validate input and apply early rate limits"]
    B --> C["Look up account or dummy verifier per policy"]
    C --> D["Read algorithm, salt, and cost from stored verifier"]
    D --> E["Verifier adapter: MATCH / MISMATCH / ERROR"]
    E --> F{"Password matches and account valid?"}
    F -- "No" --> G["Generic login error; filtered audit"]
    F -- "Yes" --> H["MFA/step-up if required"]
    H --> I{"All factors and policies pass?"}
    I -- "No" --> J["Deny or await additional auth step"]
    I -- "Yes" --> K["Create and commit session safely"]
    E -. "If MATCH + old cost" .-> L["Rehash safely per policy, DB CAS"]
    K --> M["Return status-appropriate response"]
```

Rehashing may run in a separate transaction or within an appropriately structured flow. The essential requirement is to **only rehash a password that has already verified as correct**, never turn a rehash failure into a reason to bypass MFA, and never overwrite a verifier changed concurrently by another request.

## 3. Differences between `hash`, `verify`, and `check_needs_rehash`

### 3.1. Creating a verifier when setting a new password

When a user registers, changes, or successfully resets a password, the application uses the library's hash creation API:

```text
candidate_password  +  fresh random salt  +  approved KDF params
                                |
                                v
                      self-describing verifier
                                |
                                v
                       store in database
```

For example, Argon2id commonly stores a **PHC string** containing the algorithm name, version, memory `m`, passes `t`, parallelism `p`, salt, and digest. These fields do not need to be hidden like a plaintext password, yet **the full verifier is sensitive data**, because anyone who obtains it can run offline password guessing.

**Do not generate salts manually if the library provides a safe generator**, unless there is a specific reason and an audited contract. Salts must be random and unique per verifier, never shared or derived from user IDs or timestamps.

### 3.2. Verifying against an existing verifier

At login:

```text
stored_hash = database.password_hash
candidate   = input password over HTTPS

MATCH? = KDF_LIBRARY.verify(stored_hash, candidate)
```

Do not do:

```python
# LOGICALLY WRONG: hash() creates a new salt, so hash_new normally differs from stored_hash
if password_hasher.hash(candidate) == stored_hash:
    authenticated = True

# INSECURE for user-chosen passwords:
if hashlib.sha256(candidate.encode()).hexdigest() == stored_hash:
    authenticated = True
```

The first snippet compares two hashes with different salts; the second bypasses a slow/memory-hard password KDF if `stored_hash` is a fast hash. If the system has legacy records using PBKDF2/scrypt, it must **derive using the exact salt, cost, and algorithm of that record** and compare with an appropriate comparison function; never substitute the new policy during verification.

### 3.3. Rehashing is not verifying

After a password proves valid against an old verifier, the application may detect that the current parameters are outdated:

- Argon2id used `m/t/p` lower than current policy.
- Legacy bcrypt has too low a cost or needs migration to Argon2id.
- Older PBKDF2/scrypt needs migration to a format with complete metadata.
- Storage policies such as versioning or pepper have changed.

**Rehashing** means creating *a new verifier from the newly verified plaintext password* using a fresh salt and the new policy, then **conditionally writing** it to the DB. You cannot "raise the cost" by editing `m=...`, `t=...`, or iteration numbers inside the old hash string.

## 4. Recommended contract for a verifier adapter

Do not let every endpoint catch raw exceptions and improvise response messages. A centralized **verifier adapter** can standardize outcomes:

```text
VerifyResult {
    status: MATCH | MISMATCH | ERROR
    needs_rehash: boolean    # meaningful only after MATCH
    error_class?: enum       # for audit/operators only, NEVER sent to client
}
```

| Status | Meaning | Internal action | Public response |
| --- | --- | --- | --- |
| `MATCH` | Candidate password matches a supported verifier | Check account policy, MFA, and sessions; may rehash | Do not return "success" before remaining steps complete |
| `MISMATCH` | Valid verifier, password does not match | Increment counters/risk signals, audit | **Generic** login failure |
| `ERROR` | Corrupt format, unsupported algorithm, excessive parameters, DB/KMS error, or library error | Alert, classify error, recover; never ignore | Policy-appropriate safe error; never reveal hash/algorithm/account |

**Never treat `ERROR` as `MISMATCH` operationally.** Both may require **the same public message** to prevent enumeration, yet telemetry must distinguish them to surface broken deployments or faulty migrations. Conversely, **never treat `ERROR` as a match** to preserve "availability."

### 4.1. What to validate before calling the KDF?

- **Input password:** data type, **byte** size limit, reject objects or oversized lists; UTF-8/Unicode rules must match verifier creation.
- **Stored verifier:** allowed format and version; length, encoding characters, required fields, and structural checks if supported.
- **Resource bounds:** memory, iterations, parallelism, cost, scrypt `N/r/p`; never execute unreasonable parameters simply because the stored string says so.
- **Data source:** the verifier must come from **server-managed storage**, never a `hash` value submitted alongside the client form.
- **Concurrency:** rate limiters, per-account/source/flow quotas, and semaphores/queues bounding concurrent KDF calls.
- **Errors:** invalid formats must never trigger fallback to SHA-1/MD5 or another weak algorithm to "try your luck."

Policies for **legacy verifiers** and cost bounds must be decided in advance and tested against authorized realistic data. Do not reject all old hashes simply because they differ from new policy: establish a controlled migration strategy.

## 5. Argon2id: Python's `PasswordHasher.verify` API

A common default when there are no special constraints is **Argon2id** via a reputable library. In Python using `argon2-cffi`, `PasswordHasher.hash` generates the salt, `verify` reads parameters from the encoded verifier, and `check_needs_rehash` compares against the active configuration.

### 5.1. Standalone example illustrating hash, verify, rehash

```bash
pip install argon2-cffi
```

```python
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# ILLUSTRATIVE parameters; production must benchmark and follow policy.
CURRENT_HASHER = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB per operation as configured by library.
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


class Status(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    ERROR = "error"


@dataclass(frozen=True)
class VerifyResult:
    status: Status
    needs_rehash: bool = False
    error_class: str | None = None


def verify_argon2id(candidate: str, stored: str) -> VerifyResult:
    # This function only illustrates an adapter. Production must prevalidate
    # format/version/m,t,p and resource bounds BEFORE running the KDF.
    if not isinstance(candidate, str) or not isinstance(stored, str):
        return VerifyResult(Status.ERROR, error_class="bad_input_type")
    if len(candidate.encode("utf-8")) > 4096:
        return VerifyResult(Status.ERROR, error_class="input_too_large")
    if len(stored) > 512 or not stored.startswith("$argon2id$"):
        return VerifyResult(Status.ERROR, error_class="bad_or_unsupported_hash")

    try:
        matched = CURRENT_HASHER.verify(stored, candidate)
    except VerifyMismatchError:
        return VerifyResult(Status.MISMATCH)
    except (InvalidHashError, VerificationError):
        # Could be due to invalid encoded hash or verification error.
        # Never log candidate or stored.
        return VerifyResult(Status.ERROR, error_class="verifier_failure")

    if not matched:
        return VerifyResult(Status.MISMATCH)

    try:
        rehash = CURRENT_HASHER.check_needs_rehash(stored)
    except (InvalidHashError, VerificationError, ValueError):
        # Hash verified, but metadata could not be evaluated; handle
        # transparently in internal policy, do not return "wrong password."
        return VerifyResult(Status.ERROR, error_class="rehash_check_failed")
    return VerifyResult(Status.MATCH, needs_rehash=rehash)


def create_new_argon2id_hash(new_password: str) -> str:
    # Call only after change/reset authority and password policy pass.
    return CURRENT_HASHER.hash(new_password)
```

This example **lacks** a full `m/t/p` parameter-bounding parser, resource error handling, database persistence, rate limiting, MFA, or sessions; therefore **do not copy it directly into production login**. A stored hash with huge metadata can cause memory/CPU pressure **before** code produces a result; validate trusted cost bounds **before `verify`**, enforce quotas/concurrency, and protect trusted storage.

**API semantics:**

- `PasswordHasher.verify(stored, candidate)`: reads salt and parameters from **stored** and verifies; wrong passwords may raise `VerifyMismatchError`.
- `InvalidHashError` and `VerificationError`: format/verification issues distinct from normal mismatch; handle as `ERROR`.
- `check_needs_rehash(stored)`: call **only after verification succeeds** to assess policy differences.
- `hash(candidate)`: creates a verifier with a fresh salt; **never** use this function to directly compare two hash strings.

### 5.2. Quick test using synthetic data

```python
# Use synthetic strings only in learning environments.
encoded = create_new_argon2id_hash("DEMO_password_for_unit_test_only")

assert encoded.startswith("$argon2id$")
assert verify_argon2id(
    "DEMO_password_for_unit_test_only", encoded
).status == Status.MATCH
assert verify_argon2id(
    "another_demo_password", encoded
).status == Status.MISMATCH
assert verify_argon2id(
    "DEMO_password_for_unit_test_only", "not-a-phc-string"
).status == Status.ERROR
```

Never print `encoded`, passwords, or real account test results to console/CI logs. KDFs are resource-intensive; limit parallel test execution on small CI runners.

### 5.3. Why shouldn't a successful verify rehash with a blind `UPDATE`?

Suppose request A verifies the old password and prepares to rehash. Meanwhile, request B completes a **password change** and saves a new verifier. If A runs an unconditional `UPDATE users SET password_hash=...`, A could **restore the old password**, violating B's password change.

Therefore, write a rehash only if the record **has not changed** since verification, using versioning/CAS or an appropriate verifier condition. A CAS failure does not mean login failed; it indicates the data changed and upper layers must re-evaluate policy/session state.

## 6. bcrypt: `checkpw` and legacy 72-byte differences

bcrypt uses a format typically starting with `$2a$`, `$2b$`, or another library-supported variant, carrying **cost and salt**. In Python, a common library provides `bcrypt.hashpw` and `bcrypt.checkpw`:

```python
import bcrypt

# Learning data only; do not use real user passwords.
candidate = "example-demo-password".encode("utf-8")
stored_bcrypt = bcrypt.hashpw(candidate, bcrypt.gensalt(rounds=12))

assert bcrypt.checkpw(candidate, stored_bcrypt) is True
assert bcrypt.checkpw(b"wrong-example", stored_bcrypt) is False
```

**Checks required in real deployments:**

1. `candidate` must be encoded to **bytes using the exact rule from hash creation**; never arbitrarily `strip()`, lowercase, or change Unicode normalization.
2. Never call `gensalt()` then `hashpw(candidate, new_salt)` to compare against a stored hash; `checkpw` already reads metadata from the old verifier.
3. Historically, bcrypt has **72-byte input** behavior: many older versions examined only the first 72 bytes, whereas some newer versions **reject** overlong inputs with an exception. **Identify the version and legacy format** before upgrading libraries.
4. On overlong inputs or corrupt formats, do not infer a mismatch and do not silently truncate input in the new login layer to "maintain compatibility" without a plan.
5. Bound costs and verification rates; never trust client-supplied bcrypt strings.
6. If an old verifier's cost is outdated, migrate only after **`checkpw` matches** and relevant checks pass.

**bcrypt is not necessarily the best choice for new systems** when Argon2id fits infrastructure and policy, yet many systems must safely preserve bcrypt compatibility during upgrades. Never abandon legacy accounts just because a newer library selects a different algorithm.

## 7. scrypt and PBKDF2: verifier APIs often require storing metadata manually

Unlike Argon2id PHC strings or bcrypt modular crypt strings, some low-level **scrypt** and **PBKDF2-HMAC** APIs return **derived key bytes** without producing a complete storage string. The application must standardize and **version the record format**: algorithm name, salt, cost parameters, derived key, and encoding method.

### 7.1. Designing an encoded verifier

Lesson-specific **illustrative** formats, not universal standards:

```text
pbkdf2_sha256$<iterations>$<salt_base64>$<derived_key_base64>
scrypt$<N>$<r>$<p>$<salt_base64>$<derived_key_base64>
```

A production system may use a PHC string for scrypt or a framework-standard format. **Do not mix formats arbitrarily** and do not guess the algorithm from character count alone. If using a custom format, thoroughly test the parser, bound resources, version the schema, and define a migration path.

### 7.2. Python: verifying a PBKDF2-HMAC-SHA-256 verifier

This example demonstrates verification using **stored iterations and salt**. The iteration range below is an **illustrative parser bound**, not a recommended PBKDF2 iteration count for current production systems. Work factors must follow approved standards/policies and environment benchmarks.

```python
import base64
import binascii
import hashlib
import hmac


class InvalidVerifier(ValueError):
    pass


def verify_legacy_pbkdf2_sha256(
    candidate: str, encoded: str
) -> bool:
    if not isinstance(candidate, str) or not isinstance(encoded, str):
        raise InvalidVerifier("invalid_input_type")
    if len(candidate.encode("utf-8")) > 4096 or len(encoded) > 512:
        raise InvalidVerifier("size_limit")

    parts = encoded.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        raise InvalidVerifier("unsupported_format")

    _, iterations_str, salt_b64, key_b64 = parts
    if not iterations_str.isascii() or not iterations_str.isdecimal():
        raise InvalidVerifier("invalid_iterations")
    if len(iterations_str) > 9:
        raise InvalidVerifier("iterations_too_large")

    iterations = int(iterations_str)
    # THIS IS an illustrative resource bound. Production iterations depend on policy.
    if not 100_000 <= iterations <= 2_000_000:
        raise InvalidVerifier("iterations_out_of_bounds")

    try:
        salt = base64.b64decode(salt_b64, validate=True)
        expected = base64.b64decode(key_b64, validate=True)
    except (ValueError, binascii.Error):
        raise InvalidVerifier("invalid_base64") from None
    if not 16 <= len(salt) <= 64 or len(expected) != 32:
        raise InvalidVerifier("invalid_salt_or_key_length")

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        candidate.encode("utf-8"),
        salt,
        iterations,
        dklen=len(expected),
    )
    return hmac.compare_digest(derived, expected)
```

`hmac.compare_digest` avoids certain **byte-wise early-exit** comparisons when comparing two byte strings of equal length. It does not make the **entire endpoint** constant-time, because parsing, DB lookups, KDF costs, account states, and networking can still vary. On invalid formats, raise an internal error rather than returning `False` and treating it as a wrong password.

**Versioning note:** older PBKDF2 records may use different PRFs/dklens, lower iteration counts, or legacy encodings. Do not rewrite `pbkdf2_sha256` on old records to a new format without verifying compatibility and having a migration plan.

### 7.3. Python: verifying scrypt using trusted metadata

```python
import hashlib
import hmac


def verify_scrypt_record(
    candidate: str,
    *,
    salt: bytes,
    expected_key: bytes,
    n: int,
    r: int,
    p: int,
) -> bool:
    # Illustrative API. Only pass metadata parsed from trusted storage
    # and validated per policy/version. Never accept from client.
    if not isinstance(candidate, str) or len(candidate.encode("utf-8")) > 4096:
        raise ValueError("invalid_candidate")
    if not isinstance(salt, bytes) or not 16 <= len(salt) <= 64:
        raise ValueError("invalid_salt")
    if not isinstance(expected_key, bytes) or len(expected_key) != 32:
        raise ValueError("invalid_derived_key")
    if type(n) is not int or n < 2 or (n & (n - 1)):
        raise ValueError("n_must_be_power_of_two")
    if type(r) is not int or type(p) is not int or r < 1 or p < 1:
        raise ValueError("invalid_r_or_p")

    # Thresholds are illustrative only; production requires exact policy/limits
    # and bounds on n*r*p cost.
    if n > (1 << 16) or r > 8 or p > 2:
        raise ValueError("unapproved_resource_cost")

    derived = hashlib.scrypt(
        candidate.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=len(expected_key),
        maxmem=128 * 1024 * 1024,
    )
    return hmac.compare_digest(derived, expected_key)
```

This example uses a low-level API to emphasize **never omitting metadata and resource bounds**; `N/r/p`, `maxmem`, and derived-key length must be chosen and evaluated according to policy and the actual crypto backend. Some OpenSSL/backends impose their own scrypt limits and may raise `ValueError` or resource errors for unsupported parameters. Do not turn all such errors into "wrong password" and never silently reduce cost to retry.

### 7.4. Never verify old hashes using new parameters

A PBKDF2 verifier storing `iterations=310000` cannot be verified by running `600000` and comparing against the old digest. Similarly, a scrypt record storing `N=16384` cannot be verified with `N=65536` and have the mismatch treated as a wrong password.

**Verification:** use the exact stored legacy parameters. **Upgrade:** after a match, create a new verifier using approved parameters and a fresh salt, then conditionally update.

## 8. Multi-algorithm registry: dispatching from server data

A long-lived application may hold accounts using Argon2id, bcrypt, PBKDF2-HMAC-SHA-256, and scrypt. Instead of blindly trying every verifier, use a **verified format/version** to select the right adapter.

```text
password_verifier_service.verify(candidate, record)
    |
    +--> parse_and_validate(record.algorithm, record.version, cost, salt)
    |
    +--> ALLOWLIST dispatcher (server-side)
          |
          +--> argon2id  -> Argon2id verify API
          +--> bcrypt    -> bcrypt checkpw
          +--> scrypt    -> scrypt(password, stored params)
          +--> pbkdf2    -> PBKDF2-HMAC(password, stored params)
          +--> unknown   -> ERROR, never "try SHA256"
    |
    +--> status MATCH / MISMATCH / ERROR
    |
    +--> if MATCH and policy differs: needs_rehash
```

**Never accept `algorithm=md5` from an HTTP request** to pick a verification branch. The algorithm is determined by the server-managed verifier via a versioned, policy-driven registry. Unsupported algorithms must enter a **controlled migration/recovery workflow**, never silently fall back to fast hashes.

### 8.1. Self-describing formats and parser bounds

A good verifier format should include:

- Algorithm/variant name (e.g., **Argon2id**, not an ambiguous "Argon2").
- Format version and algorithm version where needed.
- Unique salt, digest/derived key, and explicit encoding.
- **Work factor:** Argon2id `m/t/p`; bcrypt cost; scrypt `N/r/p`; PBKDF2 PRF and iterations.
- Application policy/version when migration management is required.
- Size constraints, charset rules, optional fields, and **cost parameter bounds before invoking the KDF**.

Do not guess whether a short Base64 string is PBKDF2 or a hex string is SHA-256 from length alone. Different formats need explicit metadata or legacy mappings verified with test data.

### 8.2. Preventing hash-format injection and resource exhaustion

If a user can overwrite the verifier column, an attacker-crafted string could set an enormous `m` or abnormal cost. A single login request could force the service to allocate massive RAM/CPU and become a DoS vector.

Defenses:

1. Block **inputs with formats/algorithms outside the allowlist** before calling the library.
2. Bound lengths and cost values from storage—both minimum and maximum per migration policy.
3. Limit concurrent KDFs, total memory budget, queue depth, and request timeouts.
4. Separate `invalid_verifier` from `mismatch` in internal audits.
5. Never send raw verifiers or passwords to telemetry on parser errors.

These bounds **do not by themselves make the DB trusted**: write access controls, migration controls, backup protection, and DB compromise response procedures are still required.

## 9. Login HTTP API: public contract vs. verifier API

An illustrative design:

```http
POST /v1/auth/login HTTP/1.1
Content-Type: application/json

{
  "identifier": "demo@example.invalid",
  "password": "<value-from-secure-form>"
}
```

The `password` value is a **placeholder**, not a real password sample. Send requests over **HTTPS**, and never place passwords in GET/query strings, URL fragments, application logs, or broadly readable HTTP traces.

### 9.1. What statuses should the response return?

| Outcome | Example public handling | What internal systems may know |
| --- | --- | --- |
| Unknown identifier or wrong password | **Same generic message**, such as "Invalid login credentials" | Account existence, KDF mismatch, authorized policy reason |
| Exceeded attempt/resource limits | `429 Too Many Requests` or policy-based throttling | Rate rule, risk bucket, retry window |
| MFA required | Transition to MFA step under an authorized flow | Required factors, step-up policy |
| Valid password and MFA/policy passed | Create session; successful auth response | Session ID/claims per authorization |
| Corrupt hash, KMS/DB failure | Policy-safe temporary error message | `verifier_error`, provider/KMS category |
| Account disallowed from login per policy | Do not disclose unauthorized account states | Lock state/ban/risk, for authorized operators |

An API must never return:

```json
{
  "account_exists": true,
  "stored_hash": "$argon2id$...",
  "algorithm": "argon2id",
  "password_mismatch_at_byte": 7,
  "needs_rehash": true
}
```

This is an **anti-example**, not a recommended schema. Every detail above exposes account state, verifier data, or security internals. **`needs_rehash` output belongs strictly to the backend**, never the client.

### 9.2. Preventing account enumeration

If an endpoint returns "Email does not exist" in one case and "Wrong password" in the other, attackers can abuse login as an account-lookup oracle.

Mitigating enumeration:

- Use a consistent **generic message**, status code, and response structure.
- Avoid unnecessary differences in challenges, lockouts, MFA prompts, or password-reset hints based on **account existence** while the subject is unauthenticated.
- Do not skip KDF work entirely for nonexistent accounts if that creates an exploitable timing oracle; consider a **valid dummy verifier** with bounded parameters/cost.
- Rate-limit requests even when the identifier does not exist, preventing attackers from abusing dummy KDFs to burn CPU/RAM.
- Measure latency under realistic conditions; **never promise absolute constant-time across the entire endpoint**, because DB, OS scheduling, network, and caches vary.

### 9.3. Protecting real users' availability

If an attacker can intentionally submit repeated wrong guesses for a target account, **hard-locking accounts purely by failed-attempt count** becomes a targeted DoS against victims. Prefer balanced controls: multi-dimensional rate limiting, risk-based challenges, KDF pool protection, anomaly signals, and MFA/passkeys.

MFA must never be skipped merely because the password KDF returned `MATCH`. One verified factor does not complete the login flow if the account requires additional factors.

## 10. Constant-time: where comparison matters and where its limits lie

### 10.1. Do not write custom password comparison loops

A hand-written comparison can exit on the first mismatched byte:

```python
# DO NOT use to verify secrets:
def unsafe_equal(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    for index, value in enumerate(a):
        if value != b[index]:
            return False
    return True
```

Execution time can depend on the position of the first mismatched byte; in some threat models, adversaries can infer information about the valid prefix.

### 10.2. Use appropriate primitives

- For **Argon2id** or **bcrypt**, use the official verification API; do not extract the digest and compare bytes with a custom loop.
- For **PBKDF2/scrypt** when deriving manually from metadata, use `hmac.compare_digest` (Python) or `crypto.timingSafeEqual` (Node.js) on derived byte arrays of matching length.
- Do not assume calling `compare_digest` makes **parsing, KDF cost, DB lookup, and response latency** account-independent. It protects a **byte-level comparison**, not constant-time behavior across the entire system.
- Never expose debug endpoints returning the first differing byte offset, intermediate digests, or secret parameters.

### 10.3. Timing differences between successful and failed `verify`

On a match, the application evaluates rehash, MFA, and sessions; on a mismatch, it stops. That is a **legitimate logic difference** that can affect timing, and does not imply every success/failure flow must take identical time. The design goal is to **avoid leaking unauthorized secrets**, especially account existence and password contents. Minimize obvious differences along failure paths without claiming absolute timing guarantees.

Masking with `sleep(0.2)` or random jitter **is no substitute** for standard verification APIs and an appropriate public contract.

## 11. Rehash-on-login and conditional migration

A common strategy for upgrading password storage is **rehashing when a user logs in validly**. Because the application sees plaintext only during login, password change, or reset, login is an opportunity to generate a new verifier without storing plaintext.

### 11.1. Safe sequence of actions

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Auth Service
    participant DB as Database
    C->>S: Login identifier + candidate (HTTPS)
    S->>DB: Read verifier + credential_version
    DB-->>S: Stored verifier, version=12
    Note over S: Rate limit + parse/bound KDF params
    Note over S: Verify using stored algorithm
    alt Mismatch or error
        S-->>C: Generic error / safe error handling
    else Match
        Note over S: Check if rehash needed
        opt Needs rehash
            Note over S: Create new verifier from candidate, fresh salt
            S->>DB: CAS only if credential_version=12
            DB-->>S: Updated or conflict
        end
        Note over S: Check MFA, policy, and issue session
        S-->>C: Succeed only after all auth steps complete
    end
```

**Rehashing is not proof that login succeeded**; it is a storage update performed after the password is proven valid. If CAS fails because the password changed concurrently, never overwrite the newer verifier with one derived from the old password. The auth layer must check whether the account/credential just changed and whether policy allows issuing a session.

### 11.2. Conditional update example

```text
PSEUDOCODE — transaction logic, not copy-paste SQL:

snapshot = load(user_id)
result   = verify_password(candidate, snapshot.verifier)

if result.status != MATCH:
    handle_failure_without_account_enumeration()

if result.needs_rehash:
    replacement = hash_with_current_policy(candidate, fresh_random_salt)
    updated = UPDATE users
              SET verifier=replacement,
                  credential_version=credential_version+1
              WHERE id=user_id
                AND credential_version=snapshot.credential_version
    if updated == 0:
        # Another request may have changed/reset the password.
        # Do not overwrite. Re-evaluate login/session policy.
        recheck_credential_state_if_required()

# Complete auth only after MFA/policy/session checks succeed.
```

Do not hold **long DB locks** while running Argon2id or high-iteration PBKDF2 when optimistic concurrency can be used. Also do not infinitely retry rehashing on conflict—that can exhaust the KDF pool.

### 11.3. Migration questions to answer upfront

- How many **algorithms and versions** exist among legacy verifiers? Are any formats lacking a safe verification library?
- How did legacy bcrypt handle inputs **over 72 bytes**? Did UTF-8/Unicode preprocessing change?
- Was a **pepper** or HMAC key used in the hashing flow? Do key versions and storage support migration?
- Do **rate limits and KDF cost budgets** allow running an extra hash creation during login?
- Are **CAS** rules in place to prevent overwriting concurrent password changes or resets?
- For accounts that rarely log in, is there a **controlled reset/migration process** instead of keeping weak legacy records indefinitely?

Never allow weaker legacy algorithms to become a public fallback when verification under the new system fails.

## 12. Pepper, KMS, and verification APIs

Pepper is an additional secret **distinct from salt**. Salts are normally stored inside the verifier and public by design; peppers must reside in a secret manager/KMS/HSM with an independent lifecycle and rotation schedule.

Some designs apply **HMAC after the KDF**, while others use a pre-hash step or custom construction. Therefore, the verification adapter must know **the exact order of operations** used when creating the verifier; you cannot arbitrarily insert `HMAC(pepper, password)` into historical records and expect them to verify.

| Situation | Correct API / workflow |
| --- | --- |
| System uses KDF + salt only | Verify with stored algorithm and parameters |
| System adds versioned pepper | Fetch **exact key version** per policy, process in trusted service, compare per documented scheme |
| KMS temporarily unavailable | `ERROR/UNAVAILABLE`; never treat as `MISMATCH` or bypass pepper |
| Pepper rotation needed | Plan versioning, rehash-on-verify, or reset; never change config and immediately drop old keys |
| Pepper suspected compromised | Investigate scope and rotate/recover per runbook; never claim raising KDF cost solves everything |

Never put pepper, secret key IDs, plaintext KMS requests, passwords, intermediate hashes, or raw exceptions into logs. KMS can keep keys out of application RAM if the API performs cryptographic operations inside the KMS, though **some schemes do not support that directly**; evaluate carefully rather than assuming every KMS integration is equivalent.

## 13. Logging, auditing, metrics, and privacy

Operations teams need **match/mismatch/error rates, KDF costs, and latency** to investigate issues. They do not need passwords, password hashes, or session tokens.

### 13.1. Recommended event taxonomy

| Internal event | Meaning | Recommended fields |
| --- | --- | --- |
| `auth.password.verify_completed` | KDF verification finished | Flow ID, outcome enum, algorithm family, latency bucket |
| `auth.password.verifier_error` | Corrupt/unsupported verifier or invalid cost | Error class, format version, instance; no raw hash |
| `auth.password.rehash_needed` | Match, but storage policy is outdated | Policy version, algorithm family, flow ID |
| `auth.password.rehash_completed` | CAS verifier update succeeded | New credential version, result ID |
| `auth.password.rehash_conflict` | Verifier modified concurrently by another flow | Conflict category; never log candidate |
| `auth.login.throttled` | Throttled prior to KDF | Rate rule, risk bucket, flow ID |
| `auth.mfa.verified` | Additional factor verified | MFA outcome and minimized policy ref |
| `auth.session.issued` | Session issued safely | Authorized opaque session ref; no raw token |

**Never log:** old/new plaintext passwords, Argon2id PHC strings, bcrypt hashes, PBKDF2/scrypt derived keys, individual salts when unnecessary, peppers, OTPs, reset tokens, bearer tokens, cookies, raw request bodies, exceptions containing passwords, or full KDF inputs.

### 13.2. Histograms instead of secret-bearing labels

Useful metrics:

- KDF verify **p50/p95/p99**, CPU, memory allocation, queue depth, and limit rejections.
- MATCH/MISMATCH/ERROR counts by **algorithm family**, never keyed by password or user ID in metric labels.
- Rehash needed/completed/conflict counts; migration rate off legacy formats.
- Throttle counts, brute-force/credential-stuffing signals, dummy verifications for nonexistent accounts.
- Error breakdown: malformed format, unsupported algorithm, exceeded cost bounds, DB/KMS outage.

Metric labels often have **high cardinality and broad read access**, so never put `email`, `password`, `salt`, `hash`, `session_id`, `token`, or full identifiers in labels.

### 13.3. Diagnosing issues without inspecting passwords

If login is slow, inspect KDF histograms, queues, cost distributions, instance IDs, and server-generated correlation IDs. If mismatches spike after a deploy, inspect library versions, Unicode contracts, and legacy formats **using synthetic data**. Never attach a production debugger to capture `candidate_password` while troubleshooting.

## 14. Common design mistakes

| Mistake | Fix |
| --- | --- |
| Creating a new hash with a new salt and comparing strings against stored hash | Use `verify(stored, candidate)` so the library reads old salt/cost |
| Storing SHA-1/SHA-256(password) directly for speed | Store password verifiers using Argon2id/bcrypt/scrypt/PBKDF2 with approved salt/cost |
| Returning `False` on format errors as if mismatch | Keep a distinct `ERROR` state for auditing and recovery |
| Selecting the algorithm from `algorithm` in the HTTP request | Dispatch from the server-managed **stored record** and allowlist |
| Applying new cost when verifying legacy records | Verify with legacy parameters; rehash afterward upon MATCH |
| Treating `HTTP 200` from auth endpoint as enough to issue a session | Verify all auth/MFA/policy conditions and commit the session |
| Returning `account_exists` or `needs_rehash` to the client | Return neutral public responses; keep details on the backend |
| Using an early-exit `for` loop to compare PBKDF2 derived keys | Use `hmac.compare_digest` on valid equal-length byte arrays |
| Letting clients submit hashes for the server to verify instead of passwords | KDF verifiers must come from trusted storage; never turn the API into an oracle |
| Failing to bound `m/t/p`, bcrypt cost, or PBKDF2 iterations | Validate format/limits **before** the KDF; bound resources |
| Skipping MFA because password returned `MATCH` | MATCH is only one factor; complete policy/MFA/session steps |
| Rehashing with an unconditional `UPDATE` lacking version/check | Use CAS/recheck; never restore old passwords after concurrent resets |
| Assuming bcrypt handles >72 bytes identically across versions | Test legacy and library-version behavior |
| Temporarily disabling pepper on rehash/KMS errors | Return `ERROR`; never drop protection under failure |
| Scrubbing passwords from app logs while APM still records raw bodies | Audit the entire chain: gateways, traces, crash reports, queues, and support tools |
| Benchmarking the KDF only on single requests | Measure realistic load/concurrency, RAM, and p95/p99 to avoid DoS |

## 15. Scenario exercises and solutions

### Exercise 1 — Two different hashes

**Prompt:** A user enters the exact right old password, yet `hash(candidate) == stored_hash` always evaluates to false. Why?

**Solution:** `hash()` generates a fresh salt, so the verifier differs even when the candidate is correct. Use `verify(stored_hash, candidate)` so the library uses the stored verifier's salt and cost.

### Exercise 2 — Wrong password or corrupt hash?

**Prompt:** The database contains a corrupt Argon2id record after a migration. `verify` raises `InvalidHashError`. A developer catches it with `except: return False`. What is wrong?

**Solution:** A corrupt hash **does not prove the password is wrong**. Preserve a distinct `ERROR` status, audit the safe error class, and trigger recovery. The public client response may remain neutral to prevent account enumeration.

### Exercise 3 — API forced to use MD5

**Prompt:** A login endpoint accepts JSON `{"algorithm":"md5","password":"..."}` and selects the verification function accordingly. Why is this broken?

**Solution:** Clients must never choose storage or verification algorithms. The adapter must dispatch based on the **server-stored verifier** against an allowlist; direct MD5/SHA-1 is unsuitable for password storage.

### Exercise 4 — Changing iterations in PBKDF2

**Prompt:** A legacy PBKDF2-HMAC-SHA-256 verifier stores 200,000 iterations. New policy requires more iterations. Can the new count be passed into verification right away to compare against the old digest?

**Solution:** No. Use the **old iteration count to verify**, then after MATCH generate a new verifier with current cost and a fresh salt. Changing stored metadata without rehashing will cause valid passwords to fail.

### Exercise 5 — Does `compare_digest` solve all timing issues?

**Prompt:** A developer uses `hmac.compare_digest` for PBKDF2 and claims the entire login API is constant-time. Is that sufficient?

**Solution:** No. `compare_digest` only protects the byte comparison; DB lookups, account existence, KDF costs, parsing, MFA, and networking still vary. Design responses and timing to mitigate enumeration per the threat model.

### Exercise 6 — Legacy bcrypt over 72 bytes

**Prompt:** After updating the bcrypt library, many accounts with long passphrases fail or raise errors. What should be done?

**Solution:** Check the library version, 72-byte behavior, and legacy encoding rules; never silently truncate inputs. Design a tested, monitored migration/recovery plan and classify format/length errors as `ERROR`.

### Exercise 7 — Abnormal Argon2id cost in DB

**Prompt:** A PHC record has `m` altered to an enormous value. The server calls `verify` immediately, exhausting RAM. What is the lesson?

**Solution:** Stored metadata must also enforce **resource cost and format bounds** before KDF execution, paired with rate limiters, semaphores, and memory budgets to prevent DoS.

### Exercise 8 — Concurrent rehash and password change

**Prompt:** Request A verifies the old password and prepares to rehash; Request B successfully resets to a different password; Request A overwrites the new hash. How to fix?

**Solution:** Use **`credential_version`/CAS** or a snapshot-matching condition so stale writes never overwrite changed records. The auth layer must evaluate the updated credential state before issuing a session.

### Exercise 9 — MATCH is not yet a successful login

**Prompt:** A user has MFA enabled; the system issues a session right after `PasswordHasher.verify` returns true. Where is the bug?

**Solution:** Password is only one factor. Complete MFA/step-up, account policy checks, and session-creation transactions; never log `auth.login.succeeded` prematurely.

### Exercise 10 — Unknown accounts and timing oracles

**Prompt:** Nonexistent emails return in 2 ms, while existing accounts with wrong passwords return in 100 ms. Even with identical messages, what is the risk?

**Solution:** Latency differences enable **account enumeration**. Use uniform public response contracts, consider bounded dummy KDF verification, limit request load, and test timing—without promising absolute constant-time.

### Exercise 11 — KMS outage and pepper

**Prompt:** KMS times out when fetching a pepper key; a developer skips the pepper and tries verifying against the remaining hash. Is this acceptable?

**Solution:** No. That diverges from the approved scheme and can create a downgrade. Return `ERROR/UNAVAILABLE`, apply error/rate-limit policies, alert, and run recovery procedures.

### Exercise 12 — Audit log containing verifiers

**Prompt:** To debug failed verifications, the app logs `identifier`, `candidate_password`, `$argon2id$...`, and the exception. What is the main harm?

**Solution:** Exposes both plaintext passwords and offline-cracking material to broad, long-lived log readers. Log `flow_id`, outcome enum, algorithm family, policy version, and latency bucket instead; audit APM/gateways/traces too.

### Exercise 13 — Multi-algorithm password history

**Prompt:** Accounts migrated to Argon2id still have bcrypt and PBKDF2 entries in password history. A developer runs Argon2id `verify` on every history entry and treats exceptions as non-matches. What is the risk?

**Solution:** Allows password reuse against legacy verifiers. Use a proper multi-format/algorithm verifier registry with cost bounds and explicit error policies; never turn unsupported formats into mismatches.

### Exercise 14 — High-traffic system

**Prompt:** A login request executes Argon2id with a 64 MiB memory cost; hundreds of concurrent verifications arrive. Why must the API limit load even when every hash is valid?

**Solution:** KDF executions consume real CPU and RAM, capable of exhausting node memory or spiking latency. Enforce multi-dimensional rate limits, concurrency caps, queues/backpressure, and p95/p99 monitoring—never lower work factors arbitrarily under attack.

## 16. Verification API implementation checklist

- [ ] Clearly separate KDF library `verify`, verifier adapter, auth service, and HTTP login endpoint.
- [ ] Stored verifiers explicitly contain algorithm/version, salt, cost, and digest; never store plaintext or direct fast hashes.
- [ ] Use official `verify(stored, candidate)` or `checkpw`; never generate a new salt to compare two hashes.
- [ ] Enforce byte-size limits and consistent Unicode/normalization contracts on password inputs.
- [ ] Dispatch algorithms from **server-side stored records** via an allowlist; never trust client-supplied parameters.
- [ ] Validate metadata format and cost/memory bounds **before KDF**; never run verifiers with unreasonable parameters.
- [ ] Handle MATCH, MISMATCH, and ERROR distinctly, including format, KMS, DB, library, and unsupported-legacy errors.
- [ ] Verify PBKDF2/scrypt using **stored** salt/iterations/N-r-p and compare derived bytes with a safe primitive.
- [ ] Test legacy bcrypt against 72-byte limits and version-specific behavior changes.
- [ ] Rehash only after MATCH using new policy and a fresh salt; update via concurrency-safe CAS/versioning.
- [ ] Never treat rehash failures/conflicts as wrong passwords or reasons to skip MFA.
- [ ] Ensure nonexistent accounts and wrong passwords share neutral public responses to mitigate enumeration.
- [ ] Enforce multi-dimensional rate limiting, risk signals, KDF concurrency/queue/memory limits, and credential-stuffing defenses.
- [ ] Require MFA/passkeys/step-up, account policy checks, and session commit before declaring login successful.
- [ ] Manage pepper/KMS secrets outside the DB; outages must never cause downgrades or bypasses.
- [ ] Never log plaintext passwords, verifiers, peppers, OTPs, session/reset tokens, or raw request/error contexts.
- [ ] Collect metrics on KDF latency, mismatches/errors, costs, migration/rehashes, and system load without PII/secrets.
- [ ] Test valid/invalid passwords, unknown accounts, malformed verifiers, excessive costs, Unicode, legacy bcrypt, KMS timeouts, and concurrent resets.
- [ ] Maintain rollback/migration/recovery runbooks for unsupported legacy verifiers without enabling weak algorithms.

**Completion criteria:** You can implement a **password verification API** with a clear contract: read the server's verifier, select the exact stored Argon2id/bcrypt/scrypt/PBKDF2 algorithm and parameters, distinguish MATCH/MISMATCH/ERROR, bound time/memory and failures, upgrade hashes **only after successful verification** using CAS, protect HTTP login against enumeration and brute force, and withhold sessions until MFA/policy complete—all without leaking passwords or verifiers through logs, traces, or responses.

### References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salts, peppers, parameter selection, and migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login protection, account enumeration, reauthentication, and MFA.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): mitigating login attempts with leaked credentials.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `hash`, `verify`, `check_needs_rehash`, and exceptions.
- [pyca/bcrypt](https://github.com/pyca/bcrypt): `hashpw`, `checkpw`, versions, and long-input behavior.
- [Python `hashlib`](https://docs.python.org/3/library/hashlib.html): `pbkdf2_hmac`, `scrypt`, and API parameters.
- [Python `hmac.compare_digest`](https://docs.python.org/3/library/hmac.html#hmac.compare_digest): digest comparison mitigating byte-level timing leaks.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifier requirements, blocklists, and login attack resistance.
