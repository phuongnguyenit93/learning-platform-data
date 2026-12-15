# Hash and Verify APIs

In an application with password-based login, the two foundational operations are **hash** (creating a hash record when setting a password) and **verify** (checking a user-submitted password against the stored record). Implementing these two operations correctly from the start prevents the system from needing plaintext passwords, allows cost parameters to change without breaking existing accounts, and separates **password mismatch** from **infrastructure or data errors**.

The lesson **"Hash and Verify APIs"** belongs to the **Application Implementation** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. We will design a secure password hashing API layer, practice with **Argon2id** in Python and Node.js, compare the APIs of **bcrypt, scrypt, and PBKDF2**, manage salts and storage formats, verify on login, upgrade hashes as users log in, and protect the system against online password guessing and offline cracking.

> **Principle:** Use a **dedicated password hashing library**. When creating a hash, store the **complete encoded hash including algorithm, salt, and parameters**; when verifying, pass **the submitted password and the stored encoded hash** into the corresponding API. **Never** re-hash the password with a new salt and compare two strings, never decrypt hashes back into passwords, and never fall back to raw MD5/SHA-256 when the system is overloaded.

## 1. Two APIs Performing Two Distinct Jobs

### 1.1. Hash: Creating a New Authentication Record

```text
New password from user
        |
        +--> Validate input and new-password policy
        |
        +--> CSPRNG generates unique salt (library may do this automatically)
        |
        +--> Argon2id(password, salt, m, t, p)
        |
        +--> Encoded hash:
             algorithm + version + cost + salt + digest
        |
        +--> Store in DB, NEVER store plaintext password
```

A `hash(password)` function is typically called when:

- Registering an account with a password.
- A user changes to a new password after verifying their current password.
- Resetting a password via a valid, time-limited, single-use recovery token.
- Completing an invitation/initial credential flow to set a personal password.
- **Rehashing after successful verification** when the algorithm or work factor is outdated.

Each new hash generation should produce a **new random salt**; hashing the same string twice should yield **two different encoded hashes**, both of which verify the same password.

### 1.2. Verify: Checking Submitted Input Against a Stored Record

```text
Submitted password at login             Encoded hash from DB
             |                                |
             +--------------+-----------------+
                            |
                   PasswordHasher.verify(...)
                            |
           +----------------+----------------+
           |                |                |
         MATCH           MISMATCH       ERROR / INVALID
    password matches   does not match    inconclusive
```

`verify(stored_hash, password)` must use the **salt and parameters embedded in the old record**, rather than applying the newest cost or testing every account with a shared salt. In high-level libraries, the API parses the format and performs the exact computation automatically.

**Successful verification only proves the password matches the stored credential**; it does not guarantee the account is active or authorized to log in. The system must still verify account state, MFA/step-up, rate limiting, session risk, and other security policies.

## 2. Do Not Confuse Password Hashing with Encryption or General Hashing

| Technique | Purpose | Suitable for storing login passwords? |
| --- | --- | --- |
| **Argon2id** | Password KDF with time/memory/parallelism parameters | **Yes**, with salt, tuned cost, and vetted library |
| **scrypt** | Memory-hard password KDF with `N/r/p` parameters | **Yes** in appropriate systems |
| **bcrypt** | Password hashing with cost and salt | **Yes**, mindful of byte limits and historical implementations |
| **PBKDF2-HMAC** | Password KDF with PRF/iterations | **Yes** in matching environments/policies |
| **SHA-256(password)** | Very fast general-purpose hash | **No** |
| **MD5(password)** | Obsolete and very fast general-purpose hash | **No** |
| **Symmetric AES encryption of password** | Reversible decryption if key is available | **Not** a normal authentication password storage model |
| **Base64(password)** | Converts byte representation to text | **No**, provides zero cryptographic protection |

Password hashing is a **one-way** operation designed to verify passwords without storing plaintext. Symmetric encryption is designed for **decryption** using a key; Base64 is merely an encoding and hides nothing.

With a stolen hash record, an adversary can still test candidate passwords **offline**. Storing salt and cost parameters alongside the hash does not mean this data is safe to expose publicly; they are required verification metadata. Argon2id/scrypt force each guess to consume memory and time, though they cannot stop weak common passwords from being guessed early.

## 3. How Should the API Contract Be Designed?

A dedicated layer such as `PasswordHashService` typically exposes operations like:

| API | Input | Output | Conditions |
| --- | --- | --- | --- |
| `hash_new(password)` | **New** password passing policy and selected input profile | Full encoded hash | Generates new salt, uses current scheme/cost |
| `verify_existing(password, stored_hash)` | Submitted password and existing hash record | `MATCH`, `MISMATCH`, or **distinct error code** | Uses scheme/salt/cost from record |
| `needs_rehash(stored_hash)` | Validated existing hash record | Whether upgrade is needed | Does not modify credentials on read alone |
| `verify_legacy(...)` | Credential marked under an allowed older scheme | Classified verification result | Supported only through a migration allowlist |
| `rehash_if_current(...)` | Newly verified password, old hash/version | Writes new hash only if state is unchanged | DB compare-and-swap; does not overwrite concurrent password changes |

**Not all libraries expose these exact function names**: this is an application-layer interface. Library methods may be named `hash`/`verify`, `hashpw`/`checkpw`, or low-level key derivation calls. The application layer must standardize invocation and error reporting without **inventing custom password hashing algorithms**.

### 3.1. Verify Results Need More Than a Boolean

A function returning `True/False` is convenient for demos, but in real systems **`False` is insufficient** to describe every situation:

```text
MATCH
  Submitted password matches a valid record.

MISMATCH
  Verifier actually ran to completion and determined the password is wrong.

INVALID_HASH
  Record is truncated/corrupted or has invalid metadata.

UNSUPPORTED_SCHEME
  Record uses a scheme not in the supported allowlist.

VERIFY_ERROR
  KDF failed to run, library error, or insufficient resources.

CREDENTIAL_UNAVAILABLE
  Database unreadable or record absent.
```

**Never catch every exception and return "wrong password."** An Argon2id out-of-memory error or a DB disconnect does not prove the user entered the wrong password and must not increment failed-attempt counters or permit unauthorized credential resets/changes.

## 4. Encoded Hashes and Fields to Store

For Argon2id, libraries typically generate PHC-formatted strings:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

This is a **format illustration**, not a usable hash record. In a real string, `salt` and `digest` are replaced with properly encoded segments. Core components:

| Component | Role |
| --- | --- |
| `argon2id` | Algorithm used |
| `v=19` | Argon2 version of the format in use |
| `m` | Memory cost, usually expressed in KiB |
| `t` | Number of computation passes |
| `p` | Parallelism level of the algorithm |
| `salt` | Per-record salt, randomly generated |
| `digest` | Derived password output checked during verification |

**Do not store only `digest`** and discard salt/cost; the verifier cannot check properly without metadata. Also avoid using an old bcrypt-sized `VARCHAR(60)` column for Argon2id PHC strings, which silently truncates them. Choose an appropriate text/byte type and verify round-trips through your ORM/DB.

### 4.1. What Must Not Be Stored

- **Plaintext passwords** or values reversible to plaintext for login.
- A `SHA256(password)` copy as a "backup hash" lacking salt/cost.
- Salts/peppers in logs; salts belong in the encoded hash, while peppers belong in a separate secret management system.
- Password inputs, recovery tokens, or password-confirmation fields in audit events.

If the application applies a **Unicode input profile** prior to hashing (e.g., raw UTF-8 or NFC), that information is **not included by default in the PHC string**. It must be determined from a versioned policy or stored in external metadata by design.

### 4.2. Separate Hashing Scheme from Password Policy

**Password policy** governs which new passwords are accepted (length, breached passwords, passphrase support, Unicode). **Hasher policy** governs how hashes are produced (algorithm, salt, memory/time cost). Never conflate the two into `if len(password) > 12: sha256(...)` or vary cost based on password length.

## 5. Python Practice: Argon2id Hash/Verify Layer

Example using the `argon2-cffi` library. Installable in a test environment:

```bash
python -m pip install argon2-cffi
```

The parameters below **only illustrate API usage**, not values to copy blindly into production. Real configurations must be benchmarked against CPU/RAM capacity, concurrent requests, and operational standards.

### 5.1. Hasher Configuration and Result Contract

```python
from dataclasses import dataclass
from enum import Enum, auto

from argon2 import PasswordHasher
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class PasswordVerifyStatus(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    UNSUPPORTED_SCHEME = auto()
    VERIFY_ERROR = auto()


@dataclass(frozen=True)
class PasswordVerifyResult:
    status: PasswordVerifyStatus
    needs_rehash: bool = False


CURRENT_HASHER = PasswordHasher(
    type=Type.ID,         # Argon2id
    memory_cost=65536,    # KiB = 64 MiB, illustrative
    time_cost=3,
    parallelism=1,
    salt_len=16,          # 16-byte random salt
    hash_len=32,          # Illustrative digest length
)
```

With `PasswordHasher`, the library generates salts automatically when calling `hash` and returns an encoded string containing the required metadata. If using low-level APIs and supplying salts manually, use a proper **CSPRNG**; never use timestamps, emails, usernames, or fixed salts.

### 5.2. Creating a New Hash

```python
def hash_new_password(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("Password must be text")
    # Assumes the service layer already validated policy, request size,
    # and encoding before invoking this expensive function.
    try:
        return CURRENT_HASHER.hash(password)
    except (HashingError, MemoryError, OSError):
        # Caller must map to a temporary/operational failure.
        # NEVER write SHA-256/MD5 as a fallback path.
        raise


demo_hash_a = hash_new_password("demo-only-long-passphrase-01")
demo_hash_b = hash_new_password("demo-only-long-passphrase-01")

assert demo_hash_a.startswith("$argon2id$")
assert demo_hash_b.startswith("$argon2id$")
assert demo_hash_a != demo_hash_b  # Unique salt each time
```

Two different strings do not indicate two different passwords. They differ primarily because each `hash` call generates a new random salt.

**Never print `demo_hash_a` or real passwords into logs** just to inspect return values. In testing, assert scheme/length/status without scattering sensitive values across logs.

### 5.3. Verification with Differentiated Error Handling

```python
def verify_existing_password(
    password: str,
    encoded_hash: str,
) -> PasswordVerifyResult:
    if not isinstance(password, str):
        return PasswordVerifyResult(PasswordVerifyStatus.VERIFY_ERROR)
    if not isinstance(encoded_hash, str) or len(encoded_hash) > 512:
        return PasswordVerifyResult(PasswordVerifyStatus.INVALID_HASH)

    # Only allow Argon2id in this adapter.
    # Other schemes must be dispatched via approved verifiers.
    if not encoded_hash.startswith("$argon2id$"):
        return PasswordVerifyResult(
            PasswordVerifyStatus.UNSUPPORTED_SCHEME
        )

    # Production needs a parser/allowlist validating m/t/p, length,
    # and metadata format before executing an untrusted hash.
    try:
        CURRENT_HASHER.verify(encoded_hash, password)
    except VerifyMismatchError:
        return PasswordVerifyResult(PasswordVerifyStatus.MISMATCH)
    except InvalidHashError:
        return PasswordVerifyResult(PasswordVerifyStatus.INVALID_HASH)
    except (VerificationError, MemoryError, OSError):
        return PasswordVerifyResult(PasswordVerifyStatus.VERIFY_ERROR)

    # Check rehash need ONLY AFTER verification succeeds.
    try:
        upgrade = CURRENT_HASHER.check_needs_rehash(encoded_hash)
    except (InvalidHashError, ValueError, TypeError):
        # Hash verified, but upgrade-check metadata errored:
        # do not grant credential writes based on guesswork.
        return PasswordVerifyResult(PasswordVerifyStatus.VERIFY_ERROR)

    return PasswordVerifyResult(
        PasswordVerifyStatus.MATCH,
        needs_rehash=upgrade,
    )
```

**Catch `VerifyMismatchError` before `VerificationError`** because in common versions of `argon2-cffi`, mismatch is a subtype of verification error. Catching the broader exception first causes wrong passwords to be misreported as "library errors."

**Distinguish two protection layers:** checking the `$argon2id$` prefix and record length is only *preflight*. It **does not guarantee** safe `m/t/p` parameters. In production, DB records must be treated as **data requiring bounds validation**, especially if a bug or migration could write a PHC string with huge `m` into the DB. Use a trusted library/parser, bound schemes/costs against stored policy, and protect KDF concurrency prior to verification.

### 5.4. Using the API Properly

```python
match = verify_existing_password(
    "demo-only-long-passphrase-01", demo_hash_a
)
wrong = verify_existing_password(
    "different-demo-password", demo_hash_a
)

assert match.status is PasswordVerifyStatus.MATCH
assert wrong.status is PasswordVerifyStatus.MISMATCH
```

Do not do this:

```python
# WRONG: hash() generates a new random salt, so strings cannot be compared.
if CURRENT_HASHER.hash(user_input) == stored_hash:
    authenticate_user()

# WRONG: ignores stored hash parameters and computes a generic digest.
if sha256(user_input.encode("utf-8")).hexdigest() == stored_hash:
    authenticate_user()
```

Constant-time digest/byte comparison is only meaningful once the **right algorithm and format** have been applied. With Argon2id, use **`PasswordHasher.verify`** instead of unpacking PHC, re-hashing, and comparing strings yourself. In low-level APIs such as scrypt/PBKDF2, when comparing two byte strings derived with the exact stored parameters, use `hmac.compare_digest` or its equivalent.

### 5.5. Why Not Return `bool` for Every Branch?

The UI layer may just need to say "Unable to sign in," but operations needs to know:

| Internal result | Treat as wrong password? | Issue session? |
| --- | --- | --- |
| `MATCH` | No | Only **after** account/MFA/session policies |
| `MISMATCH` | **Yes** | No |
| `INVALID_HASH` | **No** | No; investigate or recover |
| `UNSUPPORTED_SCHEME` | **No** | No; controlled migration |
| `VERIFY_ERROR` | **No** | No; alert and fail closed |
| DB timeout before verify | **No** | No; service error |

An invalid hash record cannot be "repaired" by hashing the password the user just entered and overwriting it, because there is no proof that password is valid.

## 6. Node.js: Same Principles with Async APIs

In Node.js, Argon2 libraries expose Promise-based `hash` and `verify` APIs. A common `argon2` package example:

```javascript
import argon2 from "argon2";

const HASH_OPTIONS = Object.freeze({
  type: argon2.argon2id,
  memoryCost: 65536, // KiB, illustrative only
  timeCost: 3,
  parallelism: 1,
  saltLength: 16,
  hashLength: 32,
});

export async function hashNewPassword(password) {
  if (typeof password !== "string") {
    throw new TypeError("Password must be a string");
  }
  // Request validation, password policy, and admission control
  // must run before invoking the KDF.
  return await argon2.hash(password, HASH_OPTIONS);
}

export async function verifyExistingPassword(password, encodedHash) {
  if (typeof password !== "string" ||
      typeof encodedHash !== "string") {
    return { status: "INVALID_INPUT" };
  }
  if (encodedHash.length > 512 || !encodedHash.startsWith("$argon2id$")) {
    return { status: "UNSUPPORTED_OR_INVALID_HASH" };
  }

  try {
    // Returns Boolean match/mismatch in this API.
    // Malformed format/params or runtime failures may throw.
    const matched = await argon2.verify(encodedHash, password);
    return { status: matched ? "MATCH" : "MISMATCH" };
  } catch (_err) {
    // Do not log _err with input or full hash.
    return { status: "VERIFY_ERROR" };
  }
}
```

**This is a structural example, not a complete production endpoint.** Pin library versions, check option/exception contracts, bound cost parameters in encoded hashes, and test throwing paths. Async Node.js does not mean the KDF uses **zero RAM/CPU**: the libuv/worker pool and overall process remain resource-bound and require concurrency limits.

### 6.1. Do Not Treat Thrown Errors as Mismatch

An error thrown by `argon2.verify` due to a corrupted encoded hash or resource exhaustion **is not the same** as a Boolean `false` from a wrong password. Returning `VERIFY_ERROR` in the example highlights that no session may be issued; repository/service layers should internally differentiate structural, version, KDF, and data-source failures in greater detail.

### 6.2. Consistent Unicode Support

In Node.js, `String.length` counts UTF-16 code units, whereas `Buffer.byteLength(password, "utf8")` counts UTF-8 bytes. If the system chooses Unicode normalization, the **same profile** must apply to both creation and verification; do not silently `trim`, lowercase, or byte-truncate. With bcrypt, pay special attention to the historical limit of roughly 72 **bytes**, not 72 characters.

## 7. API Differences Across bcrypt, scrypt, and PBKDF2

Argon2id syntax cannot be copied verbatim across every algorithm. The table below summarizes common API patterns:

| Algorithm | Hash/derived-key creation | Verification | Metadata to store |
| --- | --- | --- | --- |
| **Argon2id** with Python `argon2-cffi` | `PasswordHasher.hash(password)` | `PasswordHasher.verify(encoded, password)` | Encoded PHC containing algorithm/version/m/t/p/salt/digest |
| **bcrypt** with Python `bcrypt` | `bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=...))` | `bcrypt.checkpw(candidate_bytes, encoded_hash_bytes)` | Encoded bcrypt string containing prefix, cost, salt, and digest |
| **scrypt** with Python `hashlib` | `hashlib.scrypt(password_bytes, salt=s, n=N, r=r, p=p, dklen=d)` | Re-derive with **exact metadata**, compare with `hmac.compare_digest` | Scheme/version, salt, `N/r/p`, `dklen`, digest |
| **PBKDF2-HMAC** with Python `hashlib` | `hashlib.pbkdf2_hmac(prf, password_bytes, salt, iterations, dklen)` | Re-derive with old PRF/salt/iterations/dklen, compare safely | Scheme/version, PRF, iterations, salt, digest |

Specific cost values must be **benchmarked** and chosen per protection goals; never base production configurations on a single laptop run.

### 7.1. Bcrypt: API Example and the 72-Byte Trap

```python
import bcrypt


def bcrypt_hash_new(password: str) -> bytes:
    raw = password.encode("utf-8")
    # In many traditional bcrypt implementations, >72 bytes
    # may be truncated. This example chooses to REJECT instead.
    if len(raw) > 72:
        raise ValueError("Password exceeds bcrypt byte limit")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12))  # Example cost


def bcrypt_verify_legacy(password: str, encoded_hash: bytes) -> bool:
    # Behavior for passwords >72 bytes depends on library version
    # and how the record was historically created. DO NOT alter blindly in legacy.
    return bcrypt.checkpw(password.encode("utf-8"), encoded_hash)
```

Some bcrypt versions **reject** inputs over 72 bytes, while older implementations **silently truncate** them. For new passwords, prefer a solution allowing long passphrases cleanly (typically Argon2id) instead of imposing an arbitrary bcrypt-era ceiling. For legacy accounts, verify the exact **behavior used when the record was created** before migrating.

### 7.2. Scrypt/PBKDF2: Lower-Level APIs Require the App to Maintain Formats

```python
import hashlib
import hmac
import secrets


def example_scrypt_material(password: str) -> dict:
    salt = secrets.token_bytes(16)
    params = {"n": 2**15, "r": 8, "p": 1, "dklen": 32}
    key = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        **params,
    )
    return {"scheme": "scrypt", "salt": salt, "digest": key, **params}


def verify_scrypt_material(password: str, record: dict) -> bool:
    # Never accept records from client; validate bounds for
    # n/r/p/dklen before deriving to prevent DoS parameters.
    key = hashlib.scrypt(
        password.encode("utf-8"),
        salt=record["salt"],
        n=record["n"],
        r=record["r"],
        p=record["p"],
        dklen=record["dklen"],
    )
    return hmac.compare_digest(key, record["digest"])


def example_pbkdf2_material(password: str) -> dict:
    salt = secrets.token_bytes(16)
    iterations = 200_000  # Illustrative only, NOT a cost standard
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"),
        salt, iterations, dklen=32
    )
    return {
        "scheme": "pbkdf2-hmac-sha256",
        "salt": salt,
        "iterations": iterations,
        "digest": digest,
    }
```

These illustrate **in-memory derivation and metadata**, not a complete database format or production configuration. When using raw APIs, define a **versioned encoded format**, parse safely, validate algorithm/cost allowlists, store salt/digest explicitly as bytes or Base64, and avoid writing ambiguous custom parsers. For scrypt, some APIs also impose default memory caps requiring configuration/benchmarking; do not assume every illustrative parameter set runs across every runtime.

**Common mistake:** generating a new scrypt/PBKDF2 hash with a fresh salt and comparing it against the old stored digest. Both APIs must **reuse the stored salt and parameters during verification**, and only afterward create a new record with a new salt and current cost if an upgrade is needed.

## 8. Choosing Work Factors and Limiting Resources

Password KDFs are chosen to make every guess sufficiently expensive. Yet when a user logs in, **the server must also pay that cost**.

| Algorithm | Cost components | What to measure |
| --- | --- | --- |
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | Peak RAM/KDF, p95/p99 verify latency, concurrency |
| **scrypt** | `N/r/p` and library memory limit | RAM/CPU per hash and concurrent load |
| **bcrypt** | Cost, computational work scaling | CPU, server execution time, byte limit |
| **PBKDF2** | Iteration count, PRF/digest length | CPU and load capacity |

### 8.1. Memory Budget Example

Suppose Argon2id uses `memory_cost=65536 KiB`, or roughly **64 MiB** of working RAM per call. With 20 concurrent verifications:

\[
20\times64\ \text{MiB}=1280\ \text{MiB}\approx1.25\ \text{GiB}.
\]

That **excludes** buffers, runtime overhead, and other workers. Never allow concurrent KDF operations to scale unbounded with incoming HTTP requests.

**Mitigations:** rate limiting, backoff, input-length caps, admission control/semaphores tied to RAM and CPU, bounded connection pools, timeouts, and alerts. Never handle overload by lowering new-hash costs or falling back to `SHA256(password)`.

### 8.2. Stored Cost Metadata Must Also Be Validated

A PHC string can hold cost parameters different from current policy. This is necessary to verify older hashes, but it does not mean the server should accept **arbitrary** `m/t/p` values from the DB or requests:

1. Allow only approved schemes/versions.
2. Enforce minimum and maximum bounds per migration policy and operational capacity.
3. Never accept hashes or costs from the **client** as trusted input on login endpoints.
4. Reject or flag invalid records before executing KDFs with dangerous parameters.
5. Record internal error codes without logging full encoded hashes.

If metadata is merely outdated, upgrade it after successful verification; if metadata is **unsafe to execute**, route to controlled recovery/migration rather than running unbounded KDF computations.

## 9. Hash/Verify APIs in Application Flows

### 9.1. Registration

```mermaid
flowchart TD
    A[POST register over TLS] --> B[Validate size, format, rate limit]
    B --> C[Check new-password policy and breached list]
    C -->|Failed| D[Reject, create neither hash nor account]
    C -->|Passed| E[hash_new: Argon2id + fresh salt]
    E --> F[Transaction INSERT account + event]
    F --> G{Committed?}
    G -->|Yes| H[Acknowledge receipt, await verification per policy]
    G -->|Error/unknown| I[Rollback or reconcile; do not issue session]
```

Unique constraints on login identifiers must reside in the DB to prevent races. If an email/username collides, **never overwrite the existing account's password hash**. If Argon2id runs out of RAM, never create the account with a plaintext password or weak hash just to "let the user through."

### 9.2. Login

```text
1. Receive username + password over TLS.
2. Check input/size, rate limiter, and KDF admission.
3. Look up account (avoid account enumeration in response).
4. Read encoded_hash and bounded metadata.
5. Call verifier matching the stored scheme.
6. MISMATCH -> generic credentials error, safely record mismatch.
7. INVALID_HASH/KDF_ERROR/DB_ERROR -> fail closed, internal error code.
8. MATCH -> check account state, MFA, and session risk.
9. If scheme/cost is outdated -> schedule rehash using submitted password.
10. Issue session only per policy and current credential version.
```

**Password match does not mean an immediate session.** The account could be disabled, have an unverified email, require MFA, or require a password update under a new policy.

### 9.3. Password Change

Change flows normally require **reauthentication with the current password** or an equivalent strong proof per policy. After verification, check the new-password policy and create a new hash with a new salt. Write to the DB via **compare-and-swap** on `credential_version` and/or the old hash, preventing concurrent requests from overwriting committed updates.

If the current password does not match, do not replace the hash. If the verifier encounters a KDF or DB error, do not treat it as proof of a wrong password.

### 9.4. Password Reset

Users who forgot their old password need an **independent recovery flow**, not `verify_existing` against an unknown password. Reset tokens must be unpredictable, scoped, time-bounded, and **one-time use**. After validating token and policy, create a new hash, then **consume the token and update the credential within the same transaction**. Confirm completion only after verifying commit.

### 9.5. SSO or Passwordless Accounts

Accounts using only an IdP or passkeys may have no `password_hash`. Never hash an empty string or default password to "fill the DB column." The adapter must distinguish **absent internal credential** from **wrong credential** and route to the appropriate authentication flow.

## 10. Rehash-on-Login: Safe Upgrades After Successful Verification

An Argon2id record created a year ago may have lower cost than current policy. The library verifies using the **stored** cost, then checks whether rehashing under the new config is needed.

```mermaid
flowchart TD
    A[Login password + stored hash] --> B[Verify with old scheme/salt/cost]
    B --> C{Result}
    C -->|MISMATCH| D[Reject, do not alter hash]
    C -->|ERROR| E[Fail closed, do not alter hash]
    C -->|MATCH| F{needs_rehash?}
    F -->|No| G[Proceed with account/MFA policy]
    F -->|Yes| H[hash_new with verified password + fresh salt]
    H --> I[CAS UPDATE if hash/version unchanged]
    I --> J{Update succeeded?}
    J -->|Yes| G
    J -->|Conflict| K[Evaluate current credential, do not overwrite]
    K --> G
```

### 10.1. Service + Repository Pseudocode

```text
credential = repository.load(account_id)
verdict = password_service.verify_existing(password, credential.hash)

if verdict == MISMATCH:
    return INVALID_CREDENTIALS
if verdict != MATCH:
    return AUTHENTICATION_UNAVAILABLE

if credential.account_state requires MFA or step-up:
    complete_required_checks_before_full_session()

if verdict.needs_rehash:
    new_encoded_hash = password_service.hash_new(password)
    updated = repository.compare_and_swap(
        account_id,
        expected_version=credential.version,
        expected_old_hash=credential.hash,
        replacement_hash=new_encoded_hash
    )
    if not updated:
        # Credential changed while login was in flight:
        # do not overwrite; evaluate session/version policy.
        handle_concurrent_credential_change()

return authentication_decision_under_session_policy()
```

**Never re-hash the old hash.** Rehashing must use the **plaintext password the user just entered and successfully verified**, along with a fresh salt. Wrapping `Argon2id(old_encoded_hash)` does not turn a weak historical hash into a new password; if the old hash was previously exposed, an attacker already knows the wrapped input string and the historical risk persists.

### 10.2. Compare-and-Swap SQL

```sql
-- Parameterized SQL pseudocode, inside a transaction.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    credential_version = credential_version + 1,
    password_scheme = 'argon2id',
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_hash = :expected_old_hash
RETURNING credential_version;
```

If **0 rows** are returned, do not retry by **dropping the version predicate**. A password change or reset may have just written a new record. The login layer must handle the **stale authentication state** per session policy; do not blindly issue a full session based on an old credential after detecting a conflict.

### 10.3. Rehash Differs from Reset and Change

| Operation | Who chooses the password? | Purpose of hash update |
| --- | --- | --- |
| **Rehash** | Not re-chosen; uses freshly verified password | Upgrade scheme/cost/salt after verification |
| **Change password** | User chooses a new password | Change current secret after reauthentication |
| **Password reset** | User chooses a new password via recovery token | Regain access when current password is unknown |

If the old password was breached or is too weak, rehashing alone is insufficient. Prompt or require the user to **choose a new password** via the dedicated change/reset flow.

## 11. Supporting Multiple Algorithms Without Creating Downgrade Paths

Long-lived systems may hold bcrypt, scrypt, and PBKDF2 records simultaneously. Never "try every algorithm in sequence" against a single record. Use a **trusted schema/scheme identifier** for routing:

```text
password_scheme = argon2id
    -> Argon2id verifier

password_scheme = bcrypt
    -> approved legacy bcrypt verifier

password_scheme = scrypt
    -> scrypt verifier with stored N/r/p/salt/dklen

password_scheme = pbkdf2-hmac-sha256
    -> PBKDF2 verifier with stored PRF/iterations/salt

unsupported password_scheme
    -> UNSUPPORTED_SCHEME, never fall back to MD5/plaintext
```

Even when encoded hashes self-describe the scheme, the repository still needs an **allowlist** and metadata validation rules; never guess schemes from string length or first characters when no explicit format contract exists.

### 11.1. Safe Migration Path

1. Inventory historical hash formats and the actual parameters used.
2. Retain legacy verifiers **only** for records explicitly marked with those schemes; disable weak algorithms for new hashes.
3. Upon successful legacy verification, generate a **new Argon2id hash with a fresh salt** and update via CAS.
4. Set expiration policies/sunsets for legacy verifiers and provide safe reset paths for accounts that cannot migrate.
5. Track legacy-algorithm counts, verification errors, and CAS failures via safe metrics.

If the system previously used MD5/SHA-1, treat that as **severe security debt**: allow only in reviewed migrations or require resets; **never use** for new accounts. Migrating MD5 to Argon2id in the DB does not erase MD5 hashes attackers already captured in a prior breach.

## 12. Unicode, Input Length, and Truncation

Password hashing operates on **bytes**. Visually identical characters can map to different Unicode code-point sequences: precomposed `"é"` vs. decomposed `"e\u0301"` is a classic example.

### 12.1. Standardizing Input Profiles

| Policy | Hash creation | Verification | Storage/testing needs |
| --- | --- | --- | --- |
| `utf8-raw-v1` | Encode raw string as UTF-8 | Same encoding | Never auto-trim/lowercase/normalize |
| `utf8-nfc-v1` | NFC then UTF-8 | NFC then UTF-8 | Versioned processing/profile, legacy compatibility |
| Unknown legacy input profile | Do not create new records by guessing | Approved migration paths only | May require secure reset |

An Argon2id PHC string carries cost, salt, and digest, but **does not record how the application normalized Unicode**. Switching from `raw` to `NFC` without versioning can prevent some old passwords from verifying. Never try an unbounded set of normalization variants just to increase `MATCH` rates.

### 12.2. Do Not Truncate Passwords

```python
# WRONG: silently drops the end of the secret.
password = password[:72]
raw = password.encode("utf-8")[:72]

# WRONG: mutates the password without an explicit policy.
password = password.strip().lower()
```

In many historical implementations, bcrypt has an effective limit of around **72 bytes**; with Unicode, 72 bytes can be far fewer than 72 characters. If a library or application discards bytes past that boundary, two passwords differing only in their suffix will verify identically. Never work around this by slicing at a Unicode boundary before hashing; either accept **the whole password** or **explicitly reject it**.

For legacy accounts that underwent truncation, determine exact historical behavior before changing verification. You cannot recover discarded suffix bytes from the hash; users may need to set a new password through an authenticated flow.

### 12.3. Distinguish Minimum Length from Technical Limits

Minimum-length policies for **new passwords** should not be strictly enforced before verifying legacy passwords created under lower thresholds. Still enforce **request size caps** to block giant payloads before the KDF. The goal is supporting long passphrases and password managers without opening a DoS vector.

## 13. Protecting Hash/Verify APIs Against Failures and Attacks

### 13.1. Account Enumeration and Timing

If existing accounts run Argon2id while non-existent accounts return an immediate error, **response timing** can help attackers enumerate valid accounts. A **dummy hash** with matching parameters can reduce the timing difference, but dummy verification **still consumes RAM/CPU**, so it must be paired with rate limiters and admission control.

**No single technique makes timing strictly identical across every environment.** Evaluate HTTP status, body, headers, latency, MFA prompts, and per-account/source rate limits together; do not merely change the error text to "Invalid username or password."

### 13.2. Wrong Passwords Differ from System Errors

For example:

```text
Verifier returns MISMATCH:
  -> may increment password_mismatch_count
  -> apply appropriate backoff/rate limit

Verifier throws KDF error or invalid hash:
  -> do not conclude wrong password
  -> fail closed, emit operational metric/alert

DB disconnected:
  -> hash cannot be read and no verification result exists
  -> do not issue session; follow availability policy
```

Never let a database outage mark every user as having entered wrong passwords and lock them out. Likewise, never resolve hash format errors by accepting arbitrary passwords or auto-resetting the record's hash.

### 13.3. Rate Limiting, Backoff, and KDF Concurrency

Adversaries can flood `POST /login`, or abuse `POST /signup` and `POST /reset` to force the server to compute many password hashes. You should:

- Rate limit by account/actor/source and spray patterns.
- Enforce body and password size limits **before** KDF execution.
- Use a semaphore/admission cap for Argon2id/scrypt, sizing concurrency to the RAM budget.
- Never call `sleep()` inside HTTP workers to implement backoff; store `next_allowed_at` and reject early.
- Update rate-limit state atomically across multiple instances.
- Prevent attackers from using permanent account-level lockouts to block victims from logging in.

Backoff only slows **online** attempts. If the hash DB is exposed, attackers guess **offline**, which is why strong password KDFs and blocking common/breached passwords are essential.

### 13.4. Never Log Secrets

Data that must never enter logs, APM, or traces:

- Current password, new password, confirmation password, temporary password.
- Encoded password hashes or raw derived keys.
- Reset/activation tokens, cookies/refresh tokens, peppers, or secret keys.
- Full request bodies or SQL parameters containing password fields.
- Reset URLs carrying tokens in query/path and exceptions containing sensitive inputs.

Safe technical event (synthetic data):

```json
{
  "event": "password_verification",
  "outcome": "VERIFY_ERROR",
  "reason_code": "KDF_RESOURCE_FAILURE",
  "scheme": "argon2id",
  "component": "password_hash_service",
  "correlation_id": "example-request-314",
  "latency_bucket": "100-250ms"
}
```

When account correlation is required for investigation, use an access-restricted internal ID rather than metric labels containing email, username, or password fingerprints. Never log raw exceptions containing request payloads or SQL queries with bound values.

## 14. Testing Hash and Verify APIs

### 14.1. Unit Tests for Round-Trip and Salting

```python
def test_round_trip_and_salt():
    password = "long-demo-password-for-tests-only"
    h1 = hash_new_password(password)
    h2 = hash_new_password(password)

    assert h1.startswith("$argon2id$")
    assert h2.startswith("$argon2id$")
    assert h1 != h2
    assert (
        verify_existing_password(password, h1).status
        is PasswordVerifyStatus.MATCH
    )
    assert (
        verify_existing_password(password, h2).status
        is PasswordVerifyStatus.MATCH
    )
    assert (
        verify_existing_password("different", h1).status
        is PasswordVerifyStatus.MISMATCH
    )


def test_rejects_unsupported_scheme():
    result = verify_existing_password(
        "any-demo-password", "$2b$12$legacy-placeholder"
    )
    assert result.status is PasswordVerifyStatus.UNSUPPORTED_SCHEME


def test_rejects_oversized_hash_record():
    result = verify_existing_password("test", "$argon2id$" + "x" * 600)
    assert result.status is PasswordVerifyStatus.INVALID_HASH
```

Never place real production hashes or passwords into unit tests. These examples use synthetic data and illustrate only the contract; real API versions and hash/cost parsers must be verified during implementation.

### 14.2. Error Matrix and Expected Behavior

| Test | Correct outcome | What must not happen |
| --- | --- | --- |
| Hash same password twice | Different salts/encoded hashes; both verify `MATCH` | Static salt or expecting identical hashes |
| Verify wrong password against valid hash | `MISMATCH` | Issuing a session |
| Truncated or malformed hash | `INVALID_HASH` or dedicated data error | Overwriting hash with submitted password |
| Unsupported scheme | `UNSUPPORTED_SCHEME` | Falling back to MD5/SHA-1 |
| KDF RAM/CPU error | `VERIFY_ERROR` / hashing failure | Falling back to raw SHA-256 |
| Account DB unavailable | Service error; unverifiable | Counting as wrong password |
| Rehash needed after `MATCH` | New hash, new salt, CAS | Rehashing the old hash |
| Credential changed between verify and rehash | CAS fails, no overwrite | Widening transaction or dropping version check |
| Record with extreme `m` parameter | Blocked/bounded before KDF | Allowing metadata-driven DoS |
| Different raw/NFC Unicode | Follows stored profile consistently | Silent mutation on version upgrade |
| Legacy bcrypt exceeding 72 bytes | Follows controlled version contract | Truncating new passwords without warning |
| Extremely long password request | Blocked before KDF by technical limit | Exhausting RAM parsing/hashing |
| Rate limiter loses connection | Follows approved failure policy | Allowing unlimited verifications |
| Non-existent account | Response prevents enumeration | Returning distinguishing signals |
| Password reset with wrong token | Hash unchanged, token not consumed | Issuing session or setting usable hash |
| Hash DB exposed | Incident response procedure | Assuming backoff stops offline cracking |
| Logs/APM/metrics | Contain no passwords/hashes/tokens | Copying secrets into observability |

### 14.3. Database Integration Tests

An end-to-end test should verify that:

1. Hashes are stored **intact**; the ORM/DB does not truncate PHC strings.
2. After reading back, the verifier retrieves the right scheme/salt/cost and returns `MATCH`.
3. Two accounts with the same password yield **two distinct hashes** due to unique salts.
4. On hash upgrade, CAS updates only if `credential_version` and old hash remain unchanged.
5. Wrong login requests, DB timeouts, malformed hashes, and KDF failures produce **internally distinct classifications**.
6. Tokens/sessions are issued only after satisfying account/MFA/session policies.
7. Passwords, encoded hashes, and tokens **never appear in logs/traces**.

Use test databases and synthetic data. Do not trigger real OOMs in production; simulate KDF errors using test doubles and controlled benchmarks.

## 15. Case Studies

### Case A: Re-Hashing and Comparing Strings

An engineer creates accounts with `hasher.hash(password)`, and on login evaluates `hasher.hash(input) == stored`. Every valid password is rejected.

**Analysis:** Each `hash` call generates a new salt, so two encoded strings will normally differ. Always call `hasher.verify(stored, input)`.

### Case B: Database Hash Truncated

An old schema stored bcrypt in `VARCHAR(60)`. After switching to Argon2id, longer PHC strings were truncated; the verifier reported format errors.

**Analysis:** This is a storage bug, not a wrong password. Fix the schema and perform a safe migration; do not shrink digests or truncate salts.

### Case C: Argon2id Config Changed Without Rehashing

The system raised `memory_cost` for new hashes. A user registered a year ago still logs in successfully with an older lower-cost hash.

**Analysis:** Verification uses the **stored** cost rather than auto-"upgrading" old hashes. After `MATCH`, call `check_needs_rehash` and use CAS to create a new hash from the freshly entered password with a new salt and current cost.

### Case D: Verifier Throws, Service Treats It as Wrong Password

The library runs out of RAM during verification; the service catches all exceptions, returns `False`, and increments the account failure counter.

**Analysis:** A KDF failure does not prove a mismatch. Fail closed with an operational error code, enforce concurrency caps, and do not lock out victims due to resource outages.

### Case E: Switching to SHA-256 for Faster Logins

A team proposes replacing Argon2id with `SHA256(password)` because login p95 latency is high, while keeping the rate limiter.

**Analysis:** Rate limiters only protect online endpoints; if the DB leaks, attackers guess offline at massive speed. Fix admission/concurrency, cost tuning, and infrastructure—never downgrade the password storage algorithm.

### Case F: Hash Upgrade Overwrites a Recently Changed Password

Login request A verifies an old password and prepares to rehash. Request B changes the password to a new one and commits. Request A then writes a hash derived from the old password **without CAS**.

**Analysis:** A just inadvertently restored the old password. Require `WHERE credential_version = expected` and/or `password_hash = expected_old`, and handle conflicts and session state properly.

### Case G: Unicode Mutated at Verification

At registration, passwords were encoded as raw UTF-8. A new release begins calling NFC during login, breaking verification for passwords with combining diacritics.

**Analysis:** Input profiles must be consistent and versioned, never normalized arbitrarily; to migrate, verify under the old profile safely and then transition to the new policy or trigger a reset.

### Case H: Unbounded PHC Metadata from the DB

A record has a huge `m` due to bad data or unauthorized tampering. Login passes it straight into the Argon2id verifier, exhausting RAM.

**Analysis:** Guard hash metadata with allowlists/cost bounds before the KDF, bound work queues/concurrency, and classify out-of-bounds records as invalid or unverifiable. Never execute arbitrary metadata-driven costs without validation.

## 16. Code Review Checklist for Hash and Verify APIs

- [ ] Use **dedicated password hashing APIs**, never raw MD5/SHA-1/SHA-256 or symmetric encryption for password storage.
- [ ] `hash_new` generates fresh CSPRNG salts (directly or via library) and uses a benchmarked scheme/cost.
- [ ] Store the **entire encoded hash** plus metadata needed to verify; never truncate strings to fit old schemas.
- [ ] `verify_existing` uses the salt and parameters from the stored record; **never re-hash with a new salt and compare strings**.
- [ ] Distinguish `MATCH`, `MISMATCH`, `INVALID_HASH`, `UNSUPPORTED_SCHEME`, `VERIFY_ERROR`, and DB failures.
- [ ] Catch exceptions in the library's prescribed order; mismatches must not become system errors.
- [ ] Maintain an allowlist of schemes/versions/costs; validate input and metadata before the KDF to stop resource abuse.
- [ ] Enforce length, Unicode, breached-password, and request-size policies on **new passwords** during registration/change/reset.
- [ ] Do not block old login credentials solely over newer minimum-length rules; provide safe migration/reset paths when needed.
- [ ] Support Argon2id/scrypt/bcrypt/PBKDF2 with accurate verifiers/metadata; constrain legacy schemes by scope and timeline.
- [ ] After `MATCH`, check `needs_rehash` and upgrade using the **verified password**, fresh salt, and DB CAS/versioning.
- [ ] Never issue sessions on password `MATCH` alone; enforce account state, MFA, session, and risk policies.
- [ ] Enforce rate limits/backoff and **bound KDF concurrency**; avoid blocking `sleep` backoff inside HTTP handlers.
- [ ] Handle KDF/DB errors and unknown commit states safely; **fail closed** and never store plaintext or weak hashes.
- [ ] Never log passwords, encoded hashes, tokens, peppers, raw SQL parameters, or sensitive request bodies.
- [ ] Test round-trip, distinct salts, mismatch, malformed hashes, cost DoS, Unicode, 72-byte bcrypt, rehash races, DB failures, and KDF failures.

**Conclusion:** A well-designed **hash and verify API** lets an application store passwords without ever recovering plaintext from the database, verify accurately using per-record salts and costs, and progressively upgrade to stronger configurations as users log in. **Hash** creates a new record with a fresh salt and current policy; **verify** checks using old metadata and accurately classifies outcomes; **rehash** runs only after `MATCH` and updates via CAS to avoid overwrites. Combining Argon2id/scrypt/bcrypt/PBKDF2, online/offline guessing defenses, input/metadata validation, MFA, session policy, and safe logging protects the entire authentication flow in real applications.
