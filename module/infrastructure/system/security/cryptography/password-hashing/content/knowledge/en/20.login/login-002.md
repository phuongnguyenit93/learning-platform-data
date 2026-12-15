# Algorithm-Based Verification: Secure Password Verifier Dispatch at Login

**Chapter:** Login  
**Topic:** Algorithm-Based Verification  
**Module Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from two-way encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salt, work factor, hash upgrades, and login flow protection.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why a system holding multiple password hash types must **dispatch the algorithm according to the stored verifier**, rather than parameters from the login request.
2. Distinguish **format identification**, **validity and cost-bounds checking**, **password verification**, **session issuance**, and **rehashing**.
3. Perform verification using appropriate library APIs for **Argon2id, bcrypt, scrypt, and PBKDF2-HMAC**, with per-record salt and parameters.
4. Recognize **algorithm confusion** bugs, fallbacks to weak hashes, bcrypt 72-byte truncation, oversized KDF parameters, and conflicts between external DB metadata and encoded hashes.
5. Design upgrades from bcrypt/PBKDF2/scrypt to Argon2id after successful verification, without decrypting passwords and without overwriting concurrent password changes.
6. Test the login path for correctness, timing controls, brute-force resistance, and CPU/RAM budgets.

## 1. Why is "algorithm-based verification" needed?

A greenfield application might create password hashes exclusively with **Argon2id**. However, a long-lived system's database can contain multiple generations of verifiers:

- New accounts: Argon2id with current `m/t/p` parameters.
- Legacy accounts: bcrypt with corresponding `cost` and prefix.
- Accounts imported from another platform: scrypt with `N/r/p`.
- Accounts under compatibility or compliance requirements: PBKDF2-HMAC-SHA256 with `iterations`.
- Very old accounts: single-round SHA-256/MD5 or formats without a clear scheme, requiring a dedicated migration plan.

**You cannot check every record with a single Argon2id call** merely because the current policy chose Argon2id. Each password hash must be verified using the exact algorithm, salt, parameters, and input-handling rules that created it.

Conversely, a client must never send `algorithm=md5` or `algorithm=bcrypt` in a request and have the server trust it. **The source of truth for the algorithm is the stored record and the server's allowlist**, not a choice supplied directly by a user or attacker.

### Scenario Example

```text
POST /login
{
  "username": "example-user",
  "password": "<password entered by user>"
}

Database:
  user_id = 42
  password_scheme = "bcrypt-2b-v1"
  password_verifier = "$2b$12$..."

Server:
  1. Read record for user_id=42.
  2. Confirm scheme/prefix/cost is valid under legacy policy.
  3. Run bcrypt.checkpw(...) with the candidate password.
  4. If matched, perform additional authentication checks.
  5. Optionally generate a new Argon2id hash from the just-verified password.
```

A hash is not two-way encryption: there is no step that decrypts `$2b$...` back into the original password. The verify flow computes or validates the result from the **candidate password**, then returns true/false.

## 2. Components that must accompany a password verifier

A record needs enough information to repeat verification in the future, even if the application's library or default configuration changes.

| Component | Purpose | Where stored? |
| --- | --- | --- |
| Algorithm/variant | Selects Argon2id, bcrypt, scrypt, PBKDF2-HMAC... | Inside encoded hash or verified metadata column |
| Version | Distinguishes formats and preprocessing rules per generation | Inside hash/metadata |
| Salt | Differentiates hash invocations, reduces precomputation utility | Inside encoded hash or DB column; **does not need to be secret** |
| Work factor | Argon2id `m/t/p`, bcrypt `cost`, scrypt `N/r/p`, PBKDF2 `iterations` | Inside encoded hash or metadata |
| Derived key/hash | Value used to verify candidate password | In DB, protected as sensitive data |
| `pepper_id` if any | Points to external secret version outside DB | Metadata; **never** stores the raw pepper |
| `auth_version`/credential version | Helps manage races and revoke sessions on password change | DB/account state |

If a format is self-contained like Argon2id PHC or bcrypt strings already carrying salt/cost, do not split them into separate columns and lose the ability to use the library's `verify` API. If using multiple columns for PBKDF2/scrypt, maintain a **clear, versioned schema**.

**Salt differs from pepper:** salt is a per-hash public value; pepper is an external secret outside the DB requiring dedicated key management, access controls, and lifecycle handling. Even with the right algorithm, verification fails if an applied pepper scheme is omitted.

## 3. Three distinct steps: identify, validate, verify

Algorithm dispatch should not be a block of code that "tries until something matches." Separate it into three steps before considering rehashing:

| Step | Question | On failure |
| --- | --- | --- |
| **Identify** | Which **known scheme/version** does the record belong to? | Do not guess; reject and handle legacy/corrupt records per procedure |
| **Validate** | Are syntax, salt, version, parameters, and resource bounds valid? | **Do not run KDF** if the record is abnormal |
| **Verify** | Does the candidate password match under the identified scheme? | Reject login with a non-leaking response |

Example string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
```

shows this is **Argon2id**, not bcrypt; `m=65536` is typically KiB, `t=3` is time cost, and `p=1` is parallelism. The server can enforce approved cost bounds before handing it to the Argon2id verify library.

Similarly, a string starting with `$2b$12$...` is typically bcrypt with cost 12, but the entire format and prefix compatibility must be checked. Never infer from `$2` alone that every historical variant is supported.

**A parseable record is not automatically safe to execute.** For instance, Argon2id `m=999999999` can request huge memory allocations; huge PBKDF2 `iterations` can tie up CPU for a very long time. Resource bounds must be checked **before** the KDF.

## 4. Login flow with algorithm dispatch

```mermaid
flowchart TD
    A["POST /login: username + password"] --> B["Bound input size, anti-abuse"]
    B --> C["Lookup account and verifier"]
    C --> D{"Record exists and auth allowed?"}
    D -->|No| E["Generic rejection branch, anti-enumeration policy"]
    D -->|Yes| F["Identify scheme/version from record"]
    F --> G{"Allowlist, format, and resource bounds valid?"}
    G -->|No| H["Fail closed; alert on record error"]
    G -->|Yes| I["Throttle concurrent KDF executions"]
    I --> J{"Accepted scheme"}
    J -->|Argon2id| K["argon2-cffi verify"]
    J -->|bcrypt legacy| L["bcrypt.checkpw"]
    J -->|scrypt legacy| M["hashlib.scrypt + compare_digest"]
    J -->|PBKDF2 legacy| N["pbkdf2_hmac + compare_digest"]
    K --> O{"Password correct?"}
    L --> O
    M --> O
    N --> O
    O -->|No| P["Generic message; record failure"]
    O -->|Yes| Q["MFA / risk check / account status"]
    Q --> R{"Fully authenticated?"}
    R -->|No| P
    R -->|Yes| S["Consider new-policy rehash and CAS"]
    S --> T["Issue session/token bound to current auth_version"]
```

**Order matters.** Apply input/rate-limit controls and record validation **before** running the KDF. KDFs can be CPU/RAM intensive, especially Argon2id/scrypt. An unthrottled system can easily be turned into an oracle executing hashes at an attacker's command.

After a password matches, the system must still check **MFA, risk, and account lock/disabled status** before issuing a session. Password verification is only one step in complete authentication.

## 5. How to identify algorithms and prevent algorithm confusion

### 5.1. Common signals

| Storage style | Illustrative example | Field used to select verifier |
| --- | --- | --- |
| Argon2id PHC | `$argon2id$v=19$m=65536,t=3,p=1$...` | Prefix, version, and parameters inside string |
| bcrypt MCF | `$2b$12$...` | Approved bcrypt prefix and cost |
| scrypt | `scrypt-v1$16384$8$1$...` | Scheme/version and N/r/p per application format |
| PBKDF2-HMAC | `pbkdf2-sha256-v1$600000$...` | Scheme/PRF/iterations per application format |
| Legacy single-round SHA-256 | Hex digest only or old scheme | **Never guess** from length; requires confirmed legacy mapping |

The scrypt/PBKDF2 strings in the table **are illustrative custom application formats only**; they are not universal standards supported by every framework. When using a specific framework, adhere to its documented format.

### 5.2. Allowlist instead of arbitrary algorithm selection

The server must define an allowed set, for example:

```text
allowed_for_verify:
  - argon2id (current)
  - bcrypt-2b (tested legacy)
  - scrypt-v1 (tested legacy)
  - pbkdf2-sha256-v1 (tested legacy)

allowed_for_new_hash:
  - argon2id
```

**The allowlist for verification can be broader than the allowlist for creating new hashes.** This is the foundation of migration: keeping older accounts able to log in without generating new outdated password verifiers.

If the DB stores external metadata `algorithm="argon2id"` while the encoded hash is `$2b$...`, treat it as a **conflicting record**—do not trust one side blindly and do not "try both." If an algorithm is not on the allowlist, never fall back to `SHA256(password)`, `MD5`, or anything suggested by the client.

### 5.3. Do not treat successful parsing as proof of legitimate origin

An attacker with write access to password hashes in the DB could replace a hash with a **well-formed** hash of a password they know. A parser cannot tell whether that hash was written by a legitimate password-change flow or an unauthorized actor.

Protect **database write permissions, transaction controls, audits, backups, and incident response processes** separately. Format validation reduces bugs and DoS, not data integrity or access control failures.

## 6. Verifying Argon2id

Argon2id is typically the preferred choice for new applications' password hashing due to **memory-hardness** and tunable `m/t/p` cost parameters.

A typical PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Key details to check:

- Prefix `argon2id`; do not silently accept `argon2i`/`argon2d` unless permitted by policy.
- Version `v=19` is the algorithm version, not the rehash count.
- `m` typically represents **KiB** of working memory; `t` is time cost; `p` is parallelism.
- Salt must be uniquely random per verifier creation; the encoded hash lets the library read the salt back.
- Parameters are stored in the hash so **older hashes can be verified with old parameters**, not always the application's new defaults.

Use `PasswordHasher.verify(stored_hash, candidate)` from `argon2-cffi` or an equivalent API from a maintained library. **Do not re-hash with Argon2id and compare two newly generated encoded hashes**, because a fresh salt will differ.

### Checking resource budgets before running

If `m=65536 KiB` corresponds to roughly **64 MiB** per KDF call, 40 concurrent verifications may require **2,560 MiB (2.5 GiB)** for working memory alone, excluding overhead. An abnormal record with an extreme `m` must be blocked before reaching the library; total concurrent KDFs must also be capped independently of per-record checks.

Do not raise parameters solely on the idea that "higher is always better" without benchmarking. Work factors must slow down offline guessing while fitting within the RAM/CPU budget serving legitimate users.

## 7. Verifying legacy bcrypt

Bcrypt encoded hashes include prefix, cost, salt, and output. A common format:

```text
$2b$12$<22-char salt><31-char bcrypt output>
```

- `$2b$`, `$2a$`, `$2y$`, and historical prefixes are not automatically equivalent across all libraries.
- Cost scales roughly as `2^cost`; cost 14 takes about four times the core work of cost 12, not just two extra rounds.
- Bcrypt primarily increases CPU cost; it is not memory-hard like Argon2id or scrypt.
- Many bcrypt implementations only use the **first 72 bytes** of the password; some newer libraries reject longer passwords rather than silently truncating.

**Common dispatch pitfall:** if an account uses legacy bcrypt, the server must know whether the original record was created with a library version that truncated at byte 72 or used custom pre-hashing/Unicode rules. You cannot rely solely on the `$2b$` prefix to assume every byte of the user's entered password participated in verification.

If the old verifier **silently truncated**, a candidate sharing the first 72 bytes with a different tail would match in the old system. **Do not rehash the entire long candidate into Argon2id** as though the tail had been proven. Provide a migration/password-reset path after appropriate authorization checks.

For new systems needing long Unicode passphrases, prefer a KDF without this bcrypt limit. If keeping bcrypt, make the policy explicit and process inputs consistently across registration, change, reset, and login.

## 8. Verifying legacy scrypt

scrypt uses parameters such as:

```text
N (or n) = cost factor, typically a power of 2
r        = block-size parameter
p        = parallelization parameter
salt     = per-record random value
dkLen    = derived key length
```

The library takes `password + salt + N/r/p` and derives a byte string; the server compares it against the stored derived key using a timing-safe API. **Never compute scrypt with current default parameters while ignoring the old hash's N/r/p**.

A common estimate for primary memory is **around `128 × N × r` bytes**, excluding overhead and implementation differences. For example, `N=16384,r=8` corresponds to roughly 16 MiB for the main structure; API or OpenSSL constraints may require a larger budget. Validate `N/r/p`, output length, and an appropriate `maxmem` cap before calling the library.

If a DB column says `password_scheme=scrypt-v1` but `N/r/p` metadata is missing or corrupted, do not try different parameter sets "until one matches." That creates an ill-defined verification path and expands the failure surface.

## 9. Verifying legacy PBKDF2-HMAC

PBKDF2 uses a PRF such as **HMAC-SHA256**, a salt, and an `iterations` parameter. An application-defined format might look like:

```text
pbkdf2-sha256-v1$600000$<salt-base64>$<derived-key-base64>
```

To verify:

1. Identify the exact PRF (HMAC-SHA256 in this example), iterations, salt, and output length of the record.
2. Validate that iterations is an integer within a supported range; do not allow `eval`, floats, or arbitrary `1e9`.
3. Compute `PBKDF2-HMAC-SHA256(candidate, salt, iterations, dklen)`.
4. Compare the newly derived key against the stored value using `hmac.compare_digest`.

PBKDF2 has a CPU work factor but is **not memory-hard** like Argon2id/scrypt. A record with a low iteration count may **still be allowed for legacy verification**, then upgraded to a new algorithm/configuration once the correct password is verified. Conversely, massive iterations metadata can cause CPU DoS and must be blocked.

If a legacy system used PBKDF2-HMAC-SHA1, that must be **inventoried and evaluated as its own scheme**, never silently treated as HMAC-SHA256. Never infer the algorithm from the hex/base64 character count of the output.

## 10. Python example: dispatching four algorithms by record

The following example demonstrates an **intentional set of formats**:

- Argon2id PHC `v=19`;
- tested bcrypt `$2b$`;
- `scrypt-v1$N$r$p$salt_b64$dk_b64`;
- `pbkdf2-sha256-v1$iterations$salt_b64$dk_b64`.

This is an **educational example**, not a complete production authentication module. Numeric bounds illustrate how to cap work factors, **not fixed recommendations**. Production systems must rely on actual libraries, real legacy hashes, hardware profiles, and security policies.

```python
# Install required libraries in the project:
# python -m pip install argon2-cffi bcrypt
import base64
import binascii
import hashlib
import hmac
import re

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

MAX_RECORD_CHARS = 512
MAX_PASSWORD_BYTES = 1024

# Narrow parsers: only the formats defined by this example.
ARGON2ID = re.compile(
    r"\$argon2id\$v=19\$m=([1-9][0-9]*),"
    r"t=([1-9][0-9]*),p=([1-9][0-9]*)\$"
    r"([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)"
)
BCRYPT_2B = re.compile(r"\$2b\$([0-9]{2})\$[./A-Za-z0-9]{53}")
SCRYPT_V1 = re.compile(
    r"scrypt-v1\$([1-9][0-9]*)\$([1-9][0-9]*)\$"
    r"([1-9][0-9]*)\$([A-Za-z0-9+/=]+)\$([A-Za-z0-9+/=]+)"
)
PBKDF2_V1 = re.compile(
    r"pbkdf2-sha256-v1\$([1-9][0-9]*)\$"
    r"([A-Za-z0-9+/=]+)\$([A-Za-z0-9+/=]+)"
)

argon = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # Illustrative creation parameters
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

class InvalidVerifierRecord(ValueError):
    """Verifier data error, distinct from entering a wrong password."""

def canonical_b64(value: str, *, phc: bool = False) -> bytes:
    if len(value) > 128:
        raise InvalidVerifierRecord("Encoded field too long")
    raw_value = value if not phc else value + "=" * (-len(value) % 4)
    try:
        decoded = base64.b64decode(raw_value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidVerifierRecord("Bad base64 field") from exc
    again = base64.b64encode(decoded).decode("ascii")
    if (again.rstrip("=") if phc else again) != value:
        raise InvalidVerifierRecord("Non-canonical base64 field")
    return decoded

def check_password_input(password: str) -> bytes:
    if not isinstance(password, str):
        raise ValueError("Password must be text")
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password too large")
    # Unicode/normalization and breached password policies
    # must match the scheme and be applied separately.
    return raw

def verify_by_algorithm(password: str, encoded: str,
                        declared_scheme: str) -> bool:
    raw = check_password_input(password)

    if not isinstance(encoded, str):
        raise InvalidVerifierRecord("Verifier type")
    if not (1 <= len(encoded) <= MAX_RECORD_CHARS):
        raise InvalidVerifierRecord("Verifier size")
    if not encoded.isascii():
        raise InvalidVerifierRecord("Verifier must be ASCII")

    a = ARGON2ID.fullmatch(encoded)
    if a is not None:
        if declared_scheme != "argon2id":
            raise InvalidVerifierRecord("Scheme conflict")
        m_kib, t, p = map(int, a.group(1, 2, 3))
        if not (32768 <= m_kib <= 262144 and
                1 <= t <= 8 and 1 <= p <= 4 and m_kib >= 8 * p):
            raise InvalidVerifierRecord("Argon2id parameters")
        salt = canonical_b64(a.group(4), phc=True)
        digest = canonical_b64(a.group(5), phc=True)
        if not (16 <= len(salt) <= 32 and 16 <= len(digest) <= 64):
            raise InvalidVerifierRecord("Argon2id lengths")
        try:
            return argon.verify(encoded, password)
        except VerifyMismatchError:
            return False
        except (InvalidHashError, VerificationError) as exc:
            raise InvalidVerifierRecord("Argon2 verifier error") from exc

    b = BCRYPT_2B.fullmatch(encoded)
    if b is not None:
        if declared_scheme != "bcrypt-2b-legacy":
            raise InvalidVerifierRecord("Scheme conflict")
        cost = int(b.group(1))
        if not (10 <= cost <= 15):
            raise InvalidVerifierRecord("bcrypt cost")
        if len(raw) > 72:
            # Do not handle legacy truncation by silently truncating.
            # Legacy accounts need a separate recovery policy/flow.
            raise InvalidVerifierRecord("bcrypt input policy mismatch")
        try:
            return bcrypt.checkpw(raw, encoded.encode("ascii"))
        except ValueError as exc:
            raise InvalidVerifierRecord("bcrypt verifier error") from exc

    s = SCRYPT_V1.fullmatch(encoded)
    if s is not None:
        if declared_scheme != "scrypt-v1":
            raise InvalidVerifierRecord("Scheme conflict")
        n, r, p = map(int, s.group(1, 2, 3))
        if n not in (16384, 32768) or r != 8 or p not in (1, 2):
            raise InvalidVerifierRecord("scrypt parameters")
        # 128*n*r estimates primary RAM, excluding overhead.
        if 128 * n * r > 64 * 1024 * 1024:
            raise InvalidVerifierRecord("scrypt memory cap")
        salt = canonical_b64(s.group(4))
        expected = canonical_b64(s.group(5))
        if len(salt) != 16 or len(expected) != 32:
            raise InvalidVerifierRecord("scrypt lengths")
        try:
            actual = hashlib.scrypt(
                raw, salt=salt, n=n, r=r, p=p,
                dklen=32, maxmem=128 * 1024 * 1024,
            )
        except ValueError as exc:
            raise InvalidVerifierRecord("scrypt verifier error") from exc
        return hmac.compare_digest(actual, expected)

    k = PBKDF2_V1.fullmatch(encoded)
    if k is not None:
        if declared_scheme != "pbkdf2-sha256-v1":
            raise InvalidVerifierRecord("Scheme conflict")
        iterations = int(k.group(1))
        if not (100000 <= iterations <= 2000000):
            raise InvalidVerifierRecord("PBKDF2 iterations")
        salt = canonical_b64(k.group(2))
        expected = canonical_b64(k.group(3))
        if len(salt) != 16 or len(expected) != 32:
            raise InvalidVerifierRecord("PBKDF2 lengths")
        actual = hashlib.pbkdf2_hmac(
            "sha256", raw, salt, iterations, dklen=32
        )
        return hmac.compare_digest(actual, expected)

    # Do not retry SHA-256/MD5, do not accept unknown prefixes.
    raise InvalidVerifierRecord("Unknown verifier scheme")
```

### 10.1. What the snippet demonstrates

- **Separating declared scheme and encoded hash:** both metadata sources must agree; conflicts are rejected.
- **Narrow allowlist:** does not automatically accept Argon2i/d, historical bcrypt prefixes, other PBKDF2 PRFs, or single-round SHA-256.
- **Resource bounds before KDF:** checks `m/t/p`, `cost`, `N/r/p`, `iterations`, and record length before execution.
- **Using library APIs:** `argon.verify`, `bcrypt.checkpw`, `hashlib.scrypt`, `hashlib.pbkdf2_hmac`.
- **Safe derived-key comparison:** `hmac.compare_digest` is used for fixed-length scrypt/PBKDF2 outputs.
- **Not treating malformed records as wrong passwords in internal logic:** `InvalidVerifierRecord` enables alerting on format/data corruption.

### 10.2. Limitations to keep in mind

This is **not a complete auth service**. It lacks:

- Rate limiting, KDF queues, concurrency limiters, or system-wide budgets.
- DB queries, transactions, MFA, account lockouts, session tokens, auditing/monitoring.
- Pepper, HMAC pre-hashing, legacy Unicode normalization, or breached-password lists.
- Record integrity checks, DB write protection, and cross-system import handling.
- Support for legacy formats beyond the four defined schemes.

In particular, the cost ranges in the example could **reject valid legacy accounts** if production data has parameters outside those ranges. In production, inventory real records, design a versioned allowlist, and expand deliberately—never strip all bounds just to "make login work."

**Regarding Python exceptions:** library errors from out-of-memory, environment issues, or misconfiguration must be treated as **service errors**, never issuing a session and never silently swallowed as a success. At the HTTP layer a generic message can be returned, while internal telemetry must distinguish wrong passwords, corrupted records, and system errors.

## 11. Generating synthetic test data to verify dispatch

Use **synthetic passwords**, never production passwords:

```python
import secrets

synthetic_password = "test-passphrase-khong-dung-that"

# Argon2id automatically generates a fresh salt via the library.
a = argon.hash(synthetic_password)
assert verify_by_algorithm(synthetic_password, a, "argon2id")
assert not verify_by_algorithm("wrong-password", a, "argon2id")

# Simulated legacy bcrypt (input under 72 UTF-8 bytes).
b = bcrypt.hashpw(
    synthetic_password.encode("utf-8"),
    bcrypt.gensalt(rounds=12),
).decode("ascii")
assert verify_by_algorithm(synthetic_password, b, "bcrypt-2b-legacy")

# scrypt: custom example format, 16-byte salt and 32-byte dk.
salt_s = secrets.token_bytes(16)
dk_s = hashlib.scrypt(
    synthetic_password.encode("utf-8"),
    salt=salt_s, n=16384, r=8, p=1, dklen=32,
    maxmem=128 * 1024 * 1024,
)
s = "$".join([
    "scrypt-v1", "16384", "8", "1",
    base64.b64encode(salt_s).decode("ascii"),
    base64.b64encode(dk_s).decode("ascii"),
])
assert verify_by_algorithm(synthetic_password, s, "scrypt-v1")

# PBKDF2-HMAC-SHA256: custom example format.
salt_p = secrets.token_bytes(16)
dk_p = hashlib.pbkdf2_hmac(
    "sha256", synthetic_password.encode("utf-8"),
    salt_p, 600_000, dklen=32,
)
p = "$".join([
    "pbkdf2-sha256-v1", "600000",
    base64.b64encode(salt_p).decode("ascii"),
    base64.b64encode(dk_p).decode("ascii"),
])
assert verify_by_algorithm(synthetic_password, p, "pbkdf2-sha256-v1")
assert not verify_by_algorithm("wrong-password", p, "pbkdf2-sha256-v1")
```

This dataset demonstrates **API calls and format matching**, not a security certification. Real testing must also measure behavior under load, malformed records, DB contention, timeouts, account lockouts, and peppers if applicable.

## 12. When an algorithm is outdated: verify first, rehash later

**Upgrading a hash does not mean editing the `algorithm` column or bumping the iteration count in the DB.** A new verifier must be computed from the **correct** password or a **new** password in a trusted reset flow.

A straightforward policy:

```text
current_creation_scheme = argon2id
accepted_for_verify = argon2id + tested legacy list

Valid login via legacy:
  verify with old salt/PRF/cost/version
  complete MFA/risk checks per policy
  create new Argon2id hash from just-verified password
  conditionally update DB (CAS)
  issue session if credential/account state remains consistent
```

### Why use compare-and-swap?

Two requests can execute concurrently:

1. Login request A reads an old bcrypt hash and runs verification.
2. Request B succeeds in changing the password and stores an Argon2id hash of the new password.
3. A finishes verifying the old bcrypt hash and creates an Argon2id hash from the **old** password.
4. If A overwrites blindly, password change B is reverted.

A conditional update checks that the **hash/credential version is still the originally read value**:

```sql
UPDATE account_credentials
SET password_verifier = :new_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_verifier = :observed_hash;
```

If affected rows equals 0, never force-write the old hash. Handle the changed credential situation, and **do not automatically issue a session from a stale credential snapshot** if security policy requires re-verification. For session tokens carrying `auth_version`, verify the current state before issuing.

### When legacy bcrypt truncated long passwords

Do not rehash the entire long string after an old bcrypt library only verified the first 72 bytes. Maintain a **distinct legacy handling path** and a strong password reset/step-up workflow. A match under truncation behavior does not prove the suffix was checked.

### Very weak legacy hashes and DB breaches

If single-round SHA-256 was once stored, legacy records can be routed to a dedicated migration flow after risk assessment, or the system can require resets for that group of accounts. **Never enable an automatic fallback by default** where every login does "if Argon2id fails, try SHA-256."

If the database has been compromised, subsequent rehashing **does not invalidate** passwords an adversary already guessed from the dump. Execute incident response procedures, potentially forcing resets, revoking sessions/refresh tokens, and strengthening MFA.

## 13. Pepper and preprocessing alter verification

A system might use a scheme such as:

```text
scheme = "argon2id-hmac-prehash-v2"
pepper_id = "pepper-v3"
KDF_input = HMAC-SHA256(key=pepper_v3, message=password_bytes)
verifier = Argon2id(KDF_input, salt, m, t, p)
```

This is an **illustrative scheme**, not automatically equivalent to a standard implementation in all libraries. If used, specify the exact password encoding, HMAC output, version, pepper, and verification method.

The system must not:

- Pass plaintext passwords straight into Argon2id when the record actually used HMAC pre-hashing, and conclude the password is wrong.
- Skip the pepper when the secret store fails in order to "allow temporary login."
- Read an arbitrary `pepper_id` from the DB to access any key in the secret manager.
- Store pepper keys alongside password hashes or log keys on error.
- Increment `pepper_id` without generating a corresponding verifier.

**Pepper and salt serve different functions.** Salt is typically stored in the verifier; pepper is a secret managed outside the DB. Every peppered variant must be modeled as its own **scheme/version in dispatch**, not just a boolean flag that gets skipped on error.

## 14. Timing-safe comparison: use it in the right place

When verifying Argon2id or bcrypt, use the **library's verify function** to check passwords. Do not generate two new encoded hashes and compare with `==`; random salts make outputs differ.

For schemes like PBKDF2 and scrypt where the application stores the derived key itself, use:

```python
import hmac

if len(actual) == len(expected):
    matched = hmac.compare_digest(actual, expected)
else:
    matched = False
```

`compare_digest` is designed to reduce the chance of leaking secret content via comparison timing. However, it **does not guarantee** hiding length/type differences, and **does not make the entire endpoint constant-time**.

For example, the login flow may still diverge significantly:

```text
Existing account:
  DB lookup -> Argon2id verify -> wrong

Non-existent account:
  DB lookup -> no hash -> return error
```

An attacker can try to infer **account existence** from latency, error codes, or response size. Some designs use a dummy verifier to narrow the gap, but request rates and KDF concurrency must still be bounded; **never run unbounded expensive KDFs for fake usernames** solely to equalize timing.

Generic error messages are necessary but insufficient: also check timing, rate limits, logs, side effects, and account states.

## 15. Throttling verification cost by algorithm

Each algorithm has a different resource consumption profile:

| Scheme | Cost-determining parameters | Risk if metadata is unbounded |
| --- | --- | --- |
| Argon2id | `m/t/p` | Large RAM allocation, higher CPU and contention |
| scrypt | `N/r/p` and library memory limits | RAM/CPU exhaustion, OpenSSL configuration errors |
| bcrypt | `cost` | Prolonged CPU occupation due to exponential scaling |
| PBKDF2-HMAC | `iterations`, `dkLen` | Prolonged high CPU, deriving too many output blocks |
| Single-round fast hash | No proper work factor | Vulnerable to offline guessing; **never use for new hashes** |

In operations, enforce all of the following:

1. **Per-record cost bounds** before verification.
2. **Concurrent KDF limit per instance/pool**, summed across login, register, change-password, and reset.
3. **Request rate/size limits**, automation detection, bounded queues, and timeouts.
4. **Observability on p50/p95/p99**, CPU, RSS/RAM, queue depth, active tasks, KDF errors, and verify rates by scheme.

Never choose an algorithm simply because **login appears fastest**. Password hashing is intentionally expensive to deter offline guessing; select a reasonable cost balancing security **and** availability.

## 16. Distinguishing wrong passwords, corrupted records, and system errors

To the client, multiple branches may return a generic message to avoid revealing account or scheme details. **Internally**, however, distinguish them clearly:

| Internal status | Meaning | Handling |
| --- | --- | --- |
| `BAD_PASSWORD` | Valid record, verified and did not match | Reject, record failed attempt / rate limit |
| `UNKNOWN_ACCOUNT` | No account exists | Generic response and anti-enumeration |
| `INVALID_VERIFIER` | Unknown scheme, corrupt hash, parameters over cap, or conflicting metadata | **Do not verify**; fail closed and alert on data issue |
| `KDF_UNAVAILABLE` | Out of memory, crypto backend error, or throttled | Do not issue session; service-error reporting |
| `PEPPER_UNAVAILABLE` | Missing key required for peppered scheme | Fail closed; do not downgrade |
| `MFA_REQUIRED` | Password matched but insufficient for session issuance | Require MFA/step-up, do not treat as logged in |
| `SUCCESS` | All authentication conditions satisfied | Issue session bound to current credential version |

**Do not swallow every exception as `False` and treat it as a wrong password.** If a deployment corrupts the format of 100,000 records, the system needs alerts and investigation; treating them all as wrong passwords hides the outage and can trigger mass account lockouts.

Conversely, never print raw exceptions containing verifiers/secrets or stack traces to HTTP responses. Logs should record minimal error codes, allowed scheme/version, a request correlation ID, and non-sensitive status; avoid logging plaintext passwords, raw verifiers, peppers, reset tokens, or intermediate HMAC data.

## 17. Algorithm-based verification test matrix

| Test case | Expected result |
| --- | --- |
| Valid Argon2id PHC, correct password | Verifies true, proceeds to MFA and issues session when eligible |
| Valid Argon2id PHC, wrong password | Verifies false, no session issued |
| Argon2id `m` too large | Rejected before KDF, no RAM allocated for that value |
| Argon2i/d encountered when only Argon2id allowlisted | Not auto-verified; requires approved legacy branch if needed |
| bcrypt `$2b$` correct password/cost | Verifies true with bcrypt and eligible for rehash |
| Unsupported bcrypt prefix `$2y$` | Fails closed, never silently rewrites prefix |
| Legacy bcrypt input over 72 bytes | Never silently truncated; handled via legacy/reset policy |
| Valid scrypt N/r/p | Verified using exact stored parameters |
| scrypt N/r/p too large or malformed | Blocked before calling `hashlib.scrypt` |
| PBKDF2 valid PRF/SHA-256 and iterations | Derived key matches via `compare_digest` |
| PBKDF2 negative iterations, `1e9`, corrupt salt | Fails closed before KDF |
| External metadata says Argon2id, hash has bcrypt prefix | Record conflict, does not "try both" |
| Client sends `algorithm=md5` or `algorithm=argon2id` | Client parameter does not control verifier dispatch |
| Corrupt hash, memory error, or KMS error | No session created, alerts emitted and appropriate external response |
| Correct password but MFA incomplete | No full session issued |
| Valid eligible legacy login | Rehashes to Argon2id with fresh salt, DB CAS |
| Concurrent password change/reset request | Login/rehash does not overwrite newer credential or issue session from stale snapshot |
| Two accounts sharing the same password | Distinct salts produce distinct verifiers |
| Backup restore containing legacy hashes | Approved branch verifies; migration policy not reverted |
| Many concurrent bad requests | Rate limits, queues, and KDF caps protect CPU/RAM |
| Existing vs. non-existent accounts | No obvious leak via error, status/body, or exploitable timing |
| Log/trace inspection | Contains no plaintext passwords, raw hashes, peppers, or sensitive tokens |

### Boundary and fuzz testing

Create **synthetic fixtures** and mutate them: truncate at every position, double `$` delimiters, flip a base64 character, set `m` or `iterations` to huge numbers, inject newlines/NULs, swap `$2b$` to `$2y$`, create conflicts with the `scheme` column.

Criteria: malformed records **are rejected before KDF**, do not crash, do not accidentally try another algorithm, and do not leak secret data in errors. Use an authorized test environment; avoid generating stress loads against production.

## 18. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "Just use Argon2id verify for all hashes" | bcrypt, scrypt, and PBKDF2 hashes require verifiers matching their legacy format |
| "The client knows the algorithm so the server trusts the `algorithm` parameter" | Server selects by record and allowlist; clients must never pick the verification path |
| "If bcrypt doesn't match, try SHA-256 then MD5 for convenience" | Arbitrary fallbacks create weak paths and confusion bugs; verify only intentional legacy schemes |
| "A hash with a valid prefix is safe to run right away" | Must validate full format, cost, salt/lengths, and resource bounds |
| "Editing the cost inside the hash upgrades it" | Changing metadata does not compute a new verifier; must rehash from verified password |
| "bcrypt `checkpw` returning true proves a 100-byte password matched" | Legacy may have truncated at 72 bytes; historical input rules must be known |
| "Salt must stay secret so it cannot live in the hash" | Salt is normally public and stored with the verifier; pepper is the external secret |
| "Using `compare_digest` makes the entire login constant-time" | It only protects the specific byte comparison, not DB lookup, KDF, or MFA |
| "Raising work factors infinitely is safer" | Can cause CPU/RAM DoS; must benchmark and cap concurrency |
| "Successful password verification means a session can be issued immediately" | MFA, account status, credential version, and risk checks still remain |

## 19. Case study exercises

A platform has 200,000 accounts:

- Group A: Argon2id PHC `m=65536,t=3,p=1`.
- Group B: bcrypt `$2b$` cost 12, where some records were created by a legacy library that truncated inputs over 72 bytes.
- Group C: PBKDF2-HMAC-SHA256 with per-record iterations.
- Group D: scrypt with salt and `N/r/p` in metadata.

The operations team wants new hashes created **only with Argon2id**, while still letting existing users log in and upgrade gradually.

**Question 1.** Why can't Argon2id verify be called for all four groups?

**Hint:** Each group has a different algorithm, salt, format, and work factor. You must identify the scheme from the record and invoke the right verifier; only generate new Argon2id hashes from valid passwords.

**Question 2.** A login request passes `algorithm="pbkdf2"`, but the DB record is bcrypt. Which algorithm should be used?

**Hint:** Ignore/distrust the client's algorithm parameter; verify solely using the server-identified, allowlisted scheme from the record. If metadata conflicts, fail closed.

**Question 3.** An Argon2id record is tampered to `m=999999999`. The library can parse the syntax; should the server invoke verify?

**Hint:** No. Reject via resource caps before the KDF to prevent excessive memory allocation.

**Question 4.** A user enters a 90-byte legacy bcrypt password and verifies successfully under a library that truncated suffixes. Should all 90 bytes be rehashed immediately?

**Hint:** Not automatically. If only the first 72 bytes were verified, the suffix is unproven. Use an appropriate password reset/step-up workflow.

**Question 5.** Why is CAS needed when rehashing after login?

**Hint:** To avoid overwriting a password change/reset completed by another request and avoid issuing sessions based on stale credential records.

**Question 6.** If the system has legacy 100,000-iteration PBKDF2 hashes, can we just update the iterations column to 600,000 and keep verifying?

**Hint:** No. The hash was computed with the old parameters. After valid verification, generate a new verifier with a new salt and current parameters/algorithm.

**Question 7.** If password hashes stored in the DB are leaked, will a 5 attempts/minute API rate limit stop attackers from guessing offline?

**Hint:** No. Adversaries can run KDFs on their own infrastructure. Password hashes need appropriate salts and cost; rate limits protect the online path.

## 20. Self-check questions

**1. Where does the algorithm name for verification come from?**  
From the password verifier's format and metadata classified and validated by the server against an allowlist, never from free selection in the request.

**2. Why can new hashes and legacy hashes use different algorithms?**  
Because cryptographic policies and work factors evolve over time. Systems can accept legacy verification while generating new hashes exclusively with the current algorithm.

**3. Does an Argon2id salt need to sit in a separate secret column?**  
No. Salt is a public value, normally embedded in the encoded PHC string. It does not need secrecy, though its integrity must be preserved.

**4. For PBKDF2, can we ignore stored iterations and use a new default?**  
No. You need the exact PRF, salt, iterations, and dkLen used when the old verifier was created.

**5. With scrypt, why must `N/r/p` be validated before verification?**  
Because those parameters dictate CPU and memory usage. Excessive values cause DoS or library errors.

**6. Why not rewrite `$2y$` to `$2b$` so every bcrypt library accepts it?**  
Prefixes reflect historical variants and compatibility; string replacement does not guarantee identical behavior. Use a tested legacy adapter.

**7. When should rehashing happen?**  
After valid verification and eligibility checks under policy, create a new hash from the verified password with a fresh salt, then update conditionally.

**8. If a required pepper is unreachable, can we verify without the pepper?**  
No. Fail closed; a secret-store outage must never create a downgrade path.

**9. Why doesn't `compare_digest` replace Argon2id/bcrypt?**  
It only compares bytes/digests; password KDFs are what make each candidate guess expensive in CPU/memory and defend against offline guessing.

**10. Is a successful password verification enough to issue a session?**  
Not necessarily. MFA, account status/risk checks, and ensuring the credential version was not modified concurrently are still required.

## Core Takeaways

**Algorithm-based verification is a controlled decision driven by the stored password verifier**: identify the right scheme/version, validate format and resource bounds, and delegate password checking to the corresponding library. Argon2id is the common current choice; bcrypt, scrypt, and PBKDF2 can be supported for legacy verification with their historical salts, work factors, and encodings. **Never trust algorithms from the client, never fall back to fast hashes, never skip peppers on error, and never edit parameters inside a hash to "upgrade" it.** Once the user is fully authenticated, rehash to Argon2id using the verified password, a fresh salt, and a conditional DB update. Surround the entire pipeline with rate limits, MFA, CPU/RAM controls, anti-enumeration, and secure session management.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF comparison, salts, work factors, peppers, and migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login, MFA, error responses, brute-force resistance, and enumeration.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, parameters, and hash formatting.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt, N/r/p parameters, and resource characteristics.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 and key derivation parameters.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — `PasswordHasher.verify` and `check_needs_rehash` APIs.
- [Python bcrypt package](https://pypi.org/project/bcrypt/) — `checkpw` API, prefixes, and input behavior across versions.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — `scrypt` and `pbkdf2_hmac`.
- [Python hmac documentation](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — timing-controlled derived key comparison.
