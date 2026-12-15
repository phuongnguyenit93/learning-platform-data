# Avoiding Obsolete APIs

A system may have implemented password storage correctly according to guidance at launch, yet years later its **libraries, APIs, default settings, and algorithms** are no longer appropriate. Code such as `MD5(password)`, `SHA256(password + salt)`, an OS-dependent `crypt` call, or calling a long-unmaintained library all warrant inspection. The danger is not merely whether software emits a *deprecated* warning: an API that still runs cleanly can silently use **dangerously weak parameters**, truncate passwords, or report errors in ways that permit invalid logins.

The lesson **"Avoiding Obsolete APIs"** belongs to the **Libraries and APIs** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its goal is to teach how to select supported password hashing APIs, recognize obsolete patterns, distinguish **creating new hashes** from **verifying historical hashes**, and gradually migrate to stronger settings without introducing security downgrades. Examples use **Argon2id, bcrypt, scrypt, PBKDF2**, salts, work factors, and registration, login, password-change, and reset flows.

> **Core principle:** Never treat "the function still runs" as proof it is secure, nor "an old library" as automatic proof it is obsolete. Evaluate the **algorithm, configuration, API contract, maintenance status, stored records, and operational behavior**. For new passwords, create hashes only with approved algorithms and parameters; for old hashes, if support is required, run legacy verifiers strictly within a controlled migration path.

## 1. "Obsolete API" has several meanings

In practice, distinguish at least five problem categories:

| Category | Symptoms | Risk | Remediation |
| --- | --- | --- | --- |
| **Deprecated/removed API** | Library authors warn against use or removed it in newer releases | Breaks on runtime upgrades; loses security patches | Migrate to a verified, tested replacement API |
| **Unmaintained library** | No bug fixes, releases, or modern environment support for a long period | Unpatched bugs, abandoned dependency | Evaluate replacements, ownership, and migration roadmap |
| **Algorithm unsuitable for password storage** | Direct MD5/SHA-1/SHA-256, or reversible encryption | Fast offline guessing or secret exposure via decryption key | Use a dedicated password KDF |
| **Valid algorithm with outdated parameters** | Low Argon2id memory/time cost; too few PBKDF2 iterations; low bcrypt cost | Each guess is too cheap under current threat models | Benchmark, raise configuration, and rehash safely |
| **Misused API** | Rehashing with a new salt to compare; swallowing all exceptions; unbounded memory cost; truncating passwords | False verification, downgrades, DoS, or account takeover | Fix application contracts and test error cases |

For instance, **PBKDF2-HMAC** does not automatically become "deprecated" solely because Argon2id exists. It still serves valid roles in certain environments and compliance regimes; issues lie in **the PRF, iteration count, salt, configuration workflow, and deployment context**. Similarly, **bcrypt** is not universally banned, yet requires handling byte limits and cost parameters; **Argon2d** should not replace Argon2id for standard password storage when side-channel resistance is required by policy.

**Do not guess support status from a package name.** For any concrete library, inspect documentation and security advisories for the **exact deployed version**, checking supported APIs and update plans. Support status changes over time and must never be frozen into a versionless generalization.

### 1.1. "Can hash" does not mean "hashes passwords securely"

```python
# INSECURE PATTERNS: illustrated solely to recognize them in legacy code.
import hashlib


def obsolete_password_hash(password: str) -> str:
    return hashlib.md5(password.encode("utf-8")).hexdigest()


def still_not_a_password_kdf(password: str, salt: bytes) -> str:
    return hashlib.sha256(
        password.encode("utf-8") + salt
    ).hexdigest()
```

Adding a salt to SHA-256 reduces precomputation reuse across accounts, **yet does not make SHA-256 a password KDF with an adequate work factor**. The primary concern in password storage is not only MD5/SHA-1 collisions; it is also the **extreme speed of general-purpose hash functions when an adversary guesses passwords offline**.

### 1.2. "Supporting legacy verification" is not "allowing new legacy hashes"

An application may still hold thousands of accounts using low-cost bcrypt or legacy MD5 formats. Disabling every legacy verifier immediately can lock out users. On the other hand, letting registration keep writing MD5 "for compatibility" perpetuates new risk.

Separate clearly:

```text
NEW CREDENTIAL:
  -> only current approved algorithm/cost allowed

LEGACY VERIFY:
  -> only verifier for exact historical records, allowlisted and monitored
  -> if MATCH and remaining conditions pass: conditional migration/rehash
  -> never try all algorithms when verification fails

UNSUPPORTED/CORRUPT RECORD:
  -> fail closed + policy-driven recovery/reset
  -> never guess data or overwrite hashes blindly
```

## 2. Why are obsolete APIs especially dangerous for passwords?

User-chosen passwords rarely carry the high entropy of 256-bit random tokens. Adversaries can start from common passwords, breached passwords, and predictable variations. Once they obtain a copy of the hash table, they can run **offline guessing**, completely free of login API rate limits.

```mermaid
flowchart TD
    A[System stores password hashes] --> B{Which storage mechanism?}
    B -->|Plain MD5/SHA-256| C[Offline candidate checks are very cheap]
    B -->|Proper KDF with too-low cost| D[Candidate checks remain relatively cheap]
    B -->|Properly configured Argon2id/scrypt/bcrypt/PBKDF2| E[Each candidate costs substantially more resources]
    C --> F[High risk of recovering weak passwords]
    D --> F
    E --> G[Still requires unguessable, unbreached passwords]
    F --> H[Requires incident response and password change/reset where appropriate]
```

An adversary holding the hash, salt, and metadata tests candidates using the **record's exact algorithm and parameters**. Older library APIs often use low costs or omit metadata, making upgrades difficult.

### 2.1. Two attack surfaces must be addressed separately

- **Offline:** adversary holds a DB hash dump; defend with an appropriate password KDF, unique salts, benchmarked costs, unique passwords, and breached-password rejection. They never hit your server, so **backoff does not affect them**.
- **Online:** adversary calls `POST /login` or current-password verification endpoints; defend with rate limiting, non-blocking backoff, MFA/passkeys, anti-enumeration, session controls, and KDF concurrency caps.

Even a strong Argon2id library can be weaponized for **DoS** if an API accepts thousands of concurrent hash/verify calls without RAM/CPU bounds. A strong API must be paired with **strong operations**.

## 3. Code and design smells worth auditing

When inventorying a codebase, look for the following indicators; they **do not automatically prove a vulnerability** without context:

| Pattern in code | Why inspect it? | Question to answer |
| --- | --- | --- |
| `md5`, `sha1`, `sha256` in login/password modules | May be using fast hashes for passwords | Used for **password storage**, or for checksums/token digests/other protocols? |
| `encrypt(password)`, `decrypt(password)` | May store passwords reversibly | Why would the system ever need to recover plaintext passwords? |
| `base64(password)` | Encoding provides zero confidentiality | Is encoding being confused with hashing? |
| `hash(password + global_salt)` | May use a fixed/shared salt | Is the salt independent per record? |
| `bcrypt.hashpw` with manual `[:72]` wrapper | May silently truncate long passwords | How does the library handle the 72-byte boundary? |
| `pbkdf2_hmac` with old hardcoded iterations | Cost may be too low and hard to upgrade | Are iterations and PRF stored per record? |
| `hashlib.scrypt` without storing `N/r/p` | Verification or migration lacks metadata | How are format and parameter bounds managed? |
| `argon2.PasswordHasher` unconfigured/unmonitored | Defaults shift across library releases; costs may mismatch infra | Were costs set via benchmarks and version policy? |
| `except Exception: return False` around verifier | Masks infra failures as wrong passwords | Are mismatches separated from corrupt hashes/OOM/DB outages? |
| `hash(input) == stored` | Generating a fresh salt breaks string matching | Is a dedicated `verify` API used? |
| `verify_any_scheme` trying functions in sequence | Easy fallback bugs and hard to audit | Does the record have a trusted scheme identifier? |
| Unconditional `set password_hash = ...` | Can overwrite concurrent password changes/resets | Are versioning/CAS/transactions used? |
| Hash column typed `VARCHAR(60)` | Can truncate Argon2id PHC strings | Does the DB store the full encoded hash intact? |

Not every call to `hashlib.sha256` is wrong: SHA-256 can be suitable for storing a **lookup digest of a high-entropy random reset token**, which is completely different from hashing a human password with SHA-256. Check the actual purpose before changing an API.

## 4. Choosing modern algorithms and APIs for your needs

### 4.1. Decision table

| Choice | Purpose and characteristics | When reviewing legacy apps |
| --- | --- | --- |
| **Argon2id** | Password hashing with memory (`m`), time (`t`), and parallelism (`p`) costs | Usually the top choice for new hashes when infra allows; check `id` variant, PHC format, and RAM budget |
| **scrypt** | Memory-hard KDF with `N/r/p` parameters | Viable when backed by trusted APIs; store full metadata and enforce memory limits |
| **bcrypt** | Costed password hashing with widespread self-describing format | Can retain legacy verifiers; closely check ~72-byte effective limit and long-input handling |
| **PBKDF2-HMAC** | PRF- and iteration-based password KDF | Retains a role in certain environments/policies; never keep old unreviewed iteration counts |
| **Plain MD5/SHA-1/SHA-256** | Very fast general-purpose hashes | Never create new password hashes; plan migration/reset if previously used for passwords |
| **Reversible encryption/encoding** | Decryptable or mere representation change | Never replace password hashing for login verification |

There is no single immutable cost value suitable for every system and every era. Base choices on standards your organization must satisfy, hardware capacity, offline risk, and **real-world production latency and resource limits**. Parameter numbers in the snippets below are illustrative only, not production recommendations.

### 4.2. High-level vs. low-level APIs

**High-level APIs** typically provide:

```text
hash(password) -> encoded_hash (scheme + params + salt + digest)
verify(encoded_hash, password) -> MATCH/MISMATCH or exception
needs_rehash(encoded_hash) -> true/false
```

**Low-level APIs** like scrypt/PBKDF2 derivation functions typically return raw key bytes:

```text
derive(password_bytes, salt, N/r/p/iterations, dklen) -> bytes
```

With low-level APIs, the application must design a **versioned format**, generate safe salts, validate input parameters, store metadata, and compare digests safely. High-level APIs reduce implementation bugs, yet **do not automatically guarantee** user policies, Unicode handling, rate limits, migrations, or session security.

## 5. Python example: replacing a fast hash call with Argon2id

`argon2-cffi` provides `PasswordHasher`. This example uses settings **to teach the API**; test against the exact version pinned in your dependency lockfile before deploying.

```bash
python -m pip install argon2-cffi
```

### 5.1. Adapter for creating new hashes

```python
from argon2 import PasswordHasher
from argon2.low_level import Type
from argon2.exceptions import HashingError


CURRENT_HASHER = PasswordHasher(
    type=Type.ID,        # Explicitly choose Argon2id, not inferred defaults.
    memory_cost=65536,   # KiB = 64 MiB, illustrative only.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def hash_new_password(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("Password must be text")
    # Server must enforce request size, password policy,
    # breached-password lists, and KDF admission beforehand.
    try:
        return CURRENT_HASHER.hash(password)
    except (HashingError, MemoryError, OSError):
        # Never reduce cost; never fall back to SHA-256/MD5.
        raise
```

In this high-level API, **salts are generated randomly during hashing** and embedded in the encoded hash. Never fix a static salt "to make testing easier" in production code; never reuse salts across records. Also never slice passwords via `password.encode()[:72]`: the application must process **the full accepted value**.

### 5.2. Verifying stored hashes accurately

```python
from dataclasses import dataclass
from enum import Enum, auto
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class VerifyStatus(Enum):
    MATCH = auto()
    MISMATCH = auto()
    INVALID_HASH = auto()
    UNSUPPORTED_SCHEME = auto()
    VERIFY_ERROR = auto()


@dataclass(frozen=True)
class VerifyResult:
    status: VerifyStatus
    needs_rehash: bool = False


def verify_argon2id(password: str, encoded_hash: str) -> VerifyResult:
    if not isinstance(password, str):
        return VerifyResult(VerifyStatus.VERIFY_ERROR)
    if not isinstance(encoded_hash, str) or len(encoded_hash) > 512:
        return VerifyResult(VerifyStatus.INVALID_HASH)
    if not encoded_hash.startswith("$argon2id$"):
        return VerifyResult(VerifyStatus.UNSUPPORTED_SCHEME)

    # Production: parse/allowlist bounds on version, m, t, p,
    # and field lengths before running KDF.
    try:
        CURRENT_HASHER.verify(encoded_hash, password)
    except VerifyMismatchError:
        return VerifyResult(VerifyStatus.MISMATCH)
    except InvalidHashError:
        return VerifyResult(VerifyStatus.INVALID_HASH)
    except (VerificationError, MemoryError, OSError):
        return VerifyResult(VerifyStatus.VERIFY_ERROR)

    try:
        need_upgrade = CURRENT_HASHER.check_needs_rehash(encoded_hash)
    except (InvalidHashError, ValueError, TypeError):
        return VerifyResult(VerifyStatus.VERIFY_ERROR)

    return VerifyResult(VerifyStatus.MATCH, need_upgrade)
```

In some common releases, `VerifyMismatchError` inherits from `VerificationError`. Catch **mismatch first, verification error second**. Libraries can change APIs across versions; pin versions and test exception contracts explicitly.

**Pre-checking** length, hash prefix, and DB origin is not enough to bound resources. Real apps need a **trusted parser/allowlist** ensuring `m/t/p` in PHC strings cannot force the verifier to consume RAM/CPU beyond policy. Never trust client-submitted encoded hashes as an authentication source.

### 5.3. Round-trip and salt tests

```python
demo_password = "example-long-unique-password-for-learning"
encoded_a = hash_new_password(demo_password)
encoded_b = hash_new_password(demo_password)

assert encoded_a.startswith("$argon2id$")
assert encoded_a != encoded_b  # Distinct random salts.
assert verify_argon2id(demo_password, encoded_a).status is VerifyStatus.MATCH
assert verify_argon2id(demo_password, encoded_b).status is VerifyStatus.MATCH
assert verify_argon2id("different", encoded_a).status is VerifyStatus.MISMATCH
```

**Never** determine password failure by comparing:

```python
# WRONG: every hash call generates a fresh salt.
if CURRENT_HASHER.hash(user_input) == stored_hash:
    allow_login()
```

Always call `verify(stored_hash, user_input)` so the library reads the **old hash's salt and cost**. Records created under older settings still verify accurately; only afterward do you check whether rehashing is needed.

## 6. JavaScript/Node.js: avoiding reliance on legacy contracts

In Node.js, an Argon2 package may expose a Promise-based `hash`/`verify` API. The pattern below wraps the API so errors are never turned into "wrong password":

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
    throw new TypeError("Expected password string");
  }
  // Validate request/body, policy, KDF admission beforehand.
  return argon2.hash(password, HASH_OPTIONS);
}

export async function verifyExistingPassword(password, encodedHash) {
  if (typeof password !== "string" ||
      typeof encodedHash !== "string" ||
      encodedHash.length > 512) {
    return { status: "INVALID_INPUT" };
  }
  if (!encodedHash.startsWith("$argon2id$")) {
    return { status: "UNSUPPORTED_SCHEME" };
  }

  try {
    // This package's API typically returns a boolean on successful verify.
    const matches = await argon2.verify(encodedHash, password);
    return { status: matches ? "MATCH" : "MISMATCH" };
  } catch (_err) {
    // Never log password/encodedHash or full requests.
    return { status: "VERIFY_ERROR" };
  }
}
```

**Never assume `async` means resource-free.** Argon2id operations still consume RAM and CPU regardless of whether they run on worker/libuv pools or native threads. Enforce **concurrent KDF limits** and queue bounds.

API calls in the example must be verified against **your pinned package version**, since option names, return types, and throw behavior can change across upgrades. Never upgrade a major version of a password hashing package casually like a UI library: run round-trip, legacy-verify, and error-handling tests before rollout.

## 7. bcrypt: do not confuse a still-working API with legacy behavior

bcrypt remains widespread in active systems. Beyond cost, pay close attention to **how the library converts passwords to bytes** and the historical **~72-byte** limit.

### 7.1. Python example using the bcrypt API

```python
import bcrypt


def hash_new_with_bcrypt(password: str) -> bytes:
    raw = password.encode("utf-8", errors="strict")
    # Never silently truncate if exceeding traditional limit.
    if len(raw) > 72:
        raise ValueError("Unsupported bcrypt input byte length")
    # rounds only illustrates passing cost.
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12))


def verify_bcrypt_legacy(password: str, encoded_hash: bytes) -> bool:
    # Must follow exact contract of the library and historical records.
    return bcrypt.checkpw(
        password.encode("utf-8", errors="strict"),
        encoded_hash,
    )
```

In some older bcrypt implementations, bytes beyond 72 are **ignored**; other libraries or versions **reject** overlong inputs. Never silently add `[:72]` in a wrapper "for compatibility," as two passwords differing in their suffix become identical verification inputs.

**Never migrate a system from bcrypt to Argon2id merely by renaming the algorithm inside the encoded hash.** The verification library must understand the exact historical format, salt, cost, and byte handling. For legacy accounts, establish a controlled migration path; where safe compatibility cannot be verified, use reset/recovery.

### 7.2. Why does legacy bcrypt need historical metadata?

| What you must know | Risk if unknown |
| --- | --- |
| Hash version/prefix | Picking the wrong verifier or decoding improperly |
| Unicode-to-byte conversion rule | Visually identical passwords produce different bytes |
| Truncate vs. reject over 72 bytes | Changes the meaning of the record's "current password" |
| Cost previously used | Cannot benchmark or evaluate upgrades accurately |
| Pre-hash wrapper before bcrypt (if any) | New hashes/verifies become incompatible |
| Historical data's salt/encoding | May fail to parse or invite dangerous fallbacks |

Changing how a verifier interprets passwords can **lock out older accounts** or, conversely, accept values never previously considered equivalent. Never blindly test every Unicode or truncation variant to force a MATCH.

## 8. scrypt/PBKDF2: low-level APIs are not wrong, yet easily lose metadata

Python's `hashlib.scrypt` and `hashlib.pbkdf2_hmac` are key derivation APIs suitable for password hashing when designed properly. They **do not package a complete password hash format** for the application automatically.

### 8.1. scrypt: creating derived keys with fresh salts

```python
import hashlib
import hmac
import secrets


def make_scrypt_record(password: str) -> dict:
    salt = secrets.token_bytes(16)
    params = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
    derived = hashlib.scrypt(
        password.encode("utf-8", errors="strict"),
        salt=salt,
        **params,
    )
    return {
        "scheme": "scrypt",
        "salt": salt,
        "digest": derived,
        **params,
    }


def verify_scrypt_record(password: str, record: dict) -> bool:
    # Production: validate scheme, salt/digest lengths, and n/r/p/dklen,
    # using server-side records to prevent parameter-based DoS.
    derived = hashlib.scrypt(
        password.encode("utf-8", errors="strict"),
        salt=record["salt"],
        n=record["n"],
        r=record["r"],
        p=record["p"],
        dklen=record["dklen"],
    )
    return hmac.compare_digest(derived, record["digest"])
```

Parameters `2**14, r=8, p=1` only illustrate the API, **not current cost standards**. Some libraries/runtimes impose default memory caps that reject certain settings; choosing `N/r/p` requires benchmarks and resource policies.

### 8.2. PBKDF2-HMAC: preserving PRF, iterations, and salt

```python
def make_pbkdf2_record(password: str) -> dict:
    salt = secrets.token_bytes(16)
    prf = "sha256"
    iterations = 200_000  # Illustrative value, not a recommendation.
    derived = hashlib.pbkdf2_hmac(
        prf, password.encode("utf-8", errors="strict"),
        salt, iterations, dklen=32
    )
    return {
        "scheme": "pbkdf2-hmac",
        "prf": prf,
        "iterations": iterations,
        "salt": salt,
        "digest": derived,
    }


def verify_pbkdf2_record(password: str, record: dict) -> bool:
    # Production must validate allowlist of PRF, iterations, length, and salt.
    derived = hashlib.pbkdf2_hmac(
        record["prf"], password.encode("utf-8", errors="strict"),
        record["salt"], record["iterations"],
        dklen=len(record["digest"]),
    )
    return hmac.compare_digest(derived, record["digest"])
```

Key takeaways:

- **New hashes:** generate a fresh salt and use the current cost policy.
- **Verify:** use the **stored salt, PRF, iterations, parameters, and output length**—never substitute new config values during verification.
- **Rehash:** generate a new record only after verify returns MATCH and an upgrade is needed; update the DB using race-safe conditions.
- **Storage:** in production, `salt`/`digest` bytes should be stored as binary or Base64 in an explicitly versioned format, never via ad-hoc `repr(bytes)`.

Never infer that `PBKDF2-HMAC-SHA256` is "plain SHA-256." PBKDF2 iterates HMAC over the password and salt; yet if the iteration count is too low, it can still be weak by current standards.

## 9. Signs of outdated configuration even when the API still runs

### 9.1. Low cost parameters

An encoded hash may have been created years ago with a low work factor. Current libraries still verify it because they use the parameters **stored in the record**. That is proper behavior for compatibility, not proof the record is strong by today's policy.

Example:

```text
Record X: Argon2id, low m, low t, salt S_X
Record Y: Argon2id, current m/t, salt S_Y

Verify(X) still succeeds for the right password.
Yet X can be flagged with needs_rehash.
```

You cannot improve security merely by **editing `m=...` or `t=...` in the PHC string**: the digest was derived with old parameters, so editing metadata breaks parsing/verification. You must have the **just-verified password** to create a new hash.

### 9.2. Fixed salts, poor randomness sources, or reused salts

```python
# WRONG: fixed salt allows accounts to share computed results.
SALT = b"same-salt-for-all-users"

# WRONG: deriving salt from username or time.
salt = user_id.encode("utf-8")
```

Salts should be generated uniquely per hash by a **CSPRNG** or automatically by a high-level library. Salts do not need to be hidden like peppers, yet must be **random and never intentionally reused** across new records.

### 9.3. Truncated storage formats

A `VARCHAR(60)` column may fit common 60-character bcrypt strings, whereas Argon2id PHC strings are usually longer. If the DB/ORM truncates the string, verifiers report invalid hashes; **never** treat that as a wrong password or overwrite hashes from unverified passwords.

Store complete schemes, versions, costs, salts, and digests; test hash round-tripping through your database and serialization layers.

### 9.4. Library changing defaults without a versioned policy

If code simply calls `PasswordHasher()` unconfigured, a library update can shift **default algorithms or costs** per the maintainers' policy. While possibly a security improvement, it alters RAM/latency and makes record auditing unpredictable.

Better to define explicitly:

```text
password_hashing_policy:
    new_scheme: argon2id
    cost_profile: approved-profile-vN
    input_profile: utf8-raw-vN (or approved Unicode profile)
    supported_legacy_schemes: bounded allowlist
```

The `vN` values here are **conceptual labels**, not a rigid syntax to copy mechanically. Explicit configuration must be paired with a **controlled periodic upgrade process**, avoiding staying on old settings forever just because they were pinned.

## 10. Avoid turning migration into a downgrade path

Historical hash formats may require verification so users keep access. Yet an adapter with arbitrary fallbacks easily opens vulnerabilities:

```python
# INSECURE PATTERN: never implement this way.
def unsafe_verify(password, stored):
    if try_argon2id(password, stored):
        return True
    if try_bcrypt(password, stored):
        return True
    if try_old_fast_hash(password, stored):
        return True
    return False
```

In this flawed snippet, code fails to separate **MISMATCH** from **format/KDF errors**, tries algorithms without trusted metadata, and can route invalid data/schemes into weak verifiers.

### 10.1. Use allowlisted scheme routing

```text
credential.scheme = argon2id
    -> verify via Argon2id adapter, accepting only valid costs

credential.scheme = bcrypt
    -> verify via legacy bcrypt adapter matching version

credential.scheme = scrypt
    -> verify via scrypt with stored N/r/p/salt/dklen

credential.scheme = pbkdf2-hmac
    -> verify via PBKDF2 with stored PRF/iterations/salt

unsupported credential.scheme
    -> UNSUPPORTED_SCHEME, NEVER try all algorithms
```

Even when records use self-describing formats, **enforce an allowlist**; never trust client-supplied scheme names or parameters. If historical records lack explicit scheme columns, perform a controlled data-layer inventory/migration rather than relying permanently on "32-char hex must be MD5."

### 10.2. Rehash-on-login after MATCH

```mermaid
flowchart TD
    A[Read credential and metadata] --> B[Select verifier via scheme allowlist]
    B --> C{Verify result?}
    C -->|MISMATCH| D[Reject login, do not alter hash]
    C -->|INVALID / ERROR| E[Fail closed, handle data or recovery]
    C -->|MATCH| F[Check account state/MFA per policy]
    F --> G{Scheme/cost still compliant?}
    G -->|Yes| H[Proceed to session decision]
    G -->|No| I[Hash entered password with Argon2id + fresh salt]
    I --> J[CAS UPDATE if old version/hash unchanged]
    J -->|Success| H
    J -->|Conflict| K[Do not overwrite; re-evaluate credential/session state]
```

Always use the **just-entered, successfully verified password**—never the old hash—to create the new Argon2id hash. You cannot "convert" an MD5 digest into an Argon2id hash of the original password merely by re-hashing the digest.

### 10.3. Migration interface pseudocode

```text
function authenticate_and_upgrade(account_id, supplied_password):
    credential = repository.load(account_id)
    if credential is unavailable:
        return AUTHENTICATION_UNAVAILABLE

    verifier = approved_verifier_for(credential.scheme)
    if verifier is absent:
        return SECURE_RECOVERY_REQUIRED

    result = verifier.verify(
        supplied_password,
        credential.encoded_hash,
        credential.input_profile
    )
    if result == MISMATCH:
        return INVALID_CREDENTIALS
    if result != MATCH:
        return AUTHENTICATION_UNAVAILABLE

    enforce_account_state_and_step_up_policy()

    if policy.requires_rehash(credential):
        replacement = current_hasher.hash_new(supplied_password)
        outcome = repository.compare_and_swap(
            account_id,
            credential.version,
            credential.encoded_hash,
            replacement,
        )
        if outcome == CONFLICT:
            return RECHECK_CREDENTIAL_AND_SESSION_POLICY
        if outcome == DB_ERROR:
            return AUTHENTICATION_UNAVAILABLE_OR_POLICY_DEFINED_RETRY

    return SESSION_DECISION_UNDER_AUTHENTICATION_POLICY
```

This is **pseudocode**, not runnable code. In a real app, handle transactions, retry bounds, unknown commit outcomes, session revocation, and whether rehash failure blocks login per **risk policy**; never return success when credential state changed unexpectedly.

### 10.4. Database compare-and-swap

```sql
-- PostgreSQL pseudocode: bind parameters, run inside transaction.
UPDATE account_credentials
SET password_hash = :new_encoded_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1,
    changed_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_hash = :expected_old_hash
RETURNING credential_version;
```

If zero rows are updated, **never** drop the version condition to force an overwrite. A password change or reset may have committed while login was rehashing. Once state is known to have changed, re-evaluate session authorization rather than issuing sessions on stale evidence.

If the database compares strings using a **case-insensitive collation**, CAS matching on `encoded_hash` must enforce **exact byte/character** equality; Base64 records are case-sensitive. `credential_version` makes conflicts explicit.

## 11. Library error handling: never turn operational failures into "wrong password"

| Result | Meaning | Action |
| --- | --- | --- |
| `MATCH` | KDF verified the record | Check account/MFA/session; may rehash |
| `MISMATCH` | Password does not match valid hash | Deny; rate limit/backoff per policy |
| `INVALID_HASH` | Stored data is corrupt/truncated/invalid metadata | Fail closed; investigate or route to recovery |
| `UNSUPPORTED_SCHEME` | Scheme not in supported allowlist | Never fall back; migrate/reset |
| `VERIFY_ERROR` | Runtime/library/KDF failure, RAM exhausted | Fail closed, alert, and shed load |
| `DB_UNAVAILABLE` | No trusted record available to verify | Do not issue session; handle availability |
| `REHASH_CONFLICT` | Record changed after verify | Do not overwrite; re-evaluate credential/session |

Never do:

```python
# WRONG: masks all errors as password mismatch.
try:
    result = verify(password, stored_hash)
except Exception:
    result = False
```

For example, an error because a hash's Argon2id parameters exceed limits or because the library failed to allocate RAM **does not prove** the user mistyped. Incrementing backoff counters on infrastructure failures can trigger mass false lockouts for legitimate users.

**Layer separation:** the adapter classifies internal outcomes; the HTTP layer can still return a generic public response to prevent account enumeration; observability logs **secret-free error codes** for operations. Never expose algorithm details, salts, hashes, stack traces, or account status to unauthenticated callers.

## 12. Unicode, byte length, and API contracts across versions

Password hashing operates on **bytes**, while many app APIs accept `string`. JavaScript `String.length` counts UTF-16 code units; Python `len(str)` counts Unicode code points; UTF-8 can use multiple bytes per code point. A legacy library might transform Unicode before hashing, whereas a newer release uses raw input bytes.

### 12.1. Two visually identical representations

```python
import unicodedata

composed = "\u00e9"    # precomposed é
decomposed = "e\u0301" # e + combining accent

assert composed != decomposed
assert composed.encode("utf-8") != decomposed.encode("utf-8")
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
```

Never silently add `strip()`, `lower()`, `NFC`, or `NFKC` across all accounts during a library upgrade. If legacy records used raw UTF-8, changing the input profile before verification can reject valid passwords or alter accepted values.

**Proper approach:** define versioned input profiles, keep historical verifiers faithful during migration, and require setting a new password or controlled rehashing. Never try endless normalization/truncation permutations searching for a MATCH.

### 12.2. bcrypt 72 bytes is not 72 characters

If an older bcrypt library used only the first 72 bytes, two passwords differing afterward could collide. With emoji or accented Vietnamese, **72 bytes** can correspond to far fewer characters. Upgrading bcrypt APIs requires testing exact byte boundaries and **truncate vs. reject** behavior; for new hashes, reject silent suffix truncation.

**Never** apply bcrypt's limit to Argon2id, scrypt, or PBKDF2; they have their own input contracts and resource bounds. Support long passwords/passphrases within sensible engineering limits to prevent oversized requests.

## 13. Library lifecycle and dependency management

Even with the right algorithm, an unmaintained package or one installed from an untrusted source introduces risk. Library lifecycle management is part of operating password hashing.

### 13.1. What to verify when selecting a library

1. **Provenance:** is the package the official/approved project? Is there a *typosquatting* risk?
2. **Maintenance status:** are there bug fixes, security advisories, active maintainers, and support for your runtime?
3. **API contract:** what do `hash`/`verify` return, what exceptions are thrown, and how are Unicode/bytes and costs handled?
4. **Data format:** is scheme/version/params/salt/digest self-describing? Are untrusted inputs checked before KDF execution?
5. **Security configuration:** does it explicitly configure Argon2id, salt length, work factors, and input bounds?
6. **Runtime environment:** does the package support your deployed Python/Node/OS/CPU architecture and RAM limits?
7. **Upgradability:** can hashes created by old versions verify in new versions? Is there a migration plan if formats change?
8. **Supply chain:** are lockfiles, dependency controls, and vulnerability/advisory monitoring in place?

No single criterion suffices alone. A package with millions of downloads can still carry bugs; conversely, a less popular library is not automatically wrong if well-maintained and thoroughly evaluated.

### 13.2. Version pinning does not mean pinning forever

A solid design pairs **lockfiles with controlled updates**:

```text
Testing:
  - pin runtime and library versions in lockfiles
  - round-trip hash/verify tests with synthetic samples
  - test legacy hash formats and Unicode inputs
  - test exceptions and memory/cost bounds

Rollout:
  - deploy small-percentage canary
  - monitor latency, RAM, VERIFY_ERROR, and unexpected mismatches
  - maintain a code rollback plan that preserves compatibility with new records

Operations:
  - review advisories/updates periodically
  - replace unsupported libraries on a planned schedule
```

Pinning without reviewing updates leaves known vulnerabilities unpatched. Auto-upgrading without testing can shift default work factors, input types, or exceptions, causing login outages. Use **testing, monitoring, canaries, and change control**.

### 13.3. Careful with rollbacks

A new release may begin **creating new Argon2id hashes**; rolling code back to an older version that **cannot verify Argon2id** leaves users who just changed passwords unable to log in. Before enabling a new hash format:

- Roll out the ability to **verify the new format** broadly first.
- Only then enable **creating new hashes** under the new scheme/cost.
- Confirm rollback code can still read newly created records.
- Measure legacy ratios, monitor rehashing, and prepare recovery paths.

This is the **expand-then-migrate** strategy: expand read capability before changing the write path, rather than changing both simultaneously in a way that blocks rollbacks.

## 14. Roadmap for replacing obsolete APIs in a live system

### Phase 1 — Inventory and classify

Before changing code, identify:

- Every **hash creation** endpoint: registration, password change, reset, initial credentials, admin tools.
- Every **verification** endpoint: login, current-password check on change, step-up/re-auth, internal APIs.
- All **schemes and encoded formats** present in the DB, cost distributions, and salt lengths.
- Active runtimes, packages, APIs, and wrappers, along with maintenance status.
- Passwordless/SSO accounts lacking internal password hashes.
- Legacy Unicode normalization, bcrypt truncation, or prehashing behavior.

Never grep files and blindly replace every `md5` with Argon2id: MD5 might serve unrelated checksums, while legacy password records still need a dedicated verifier for migration.

### Phase 2 — Finalize the new policy

Define explicitly:

```text
NEW:
  scheme: Argon2id
  cost: profile benchmarked on real infrastructure
  salt: CSPRNG-generated on every hash
  storage: untruncated encoded PHC
  input: explicit Unicode policy and byte limits

VERIFY:
  allowlist of approved historical schemes
  format/cost validation prior to KDF execution
  classify MATCH / MISMATCH / INVALID / ERROR

MIGRATION:
  rehash after successful verification when needed
  CAS/credential_version to prevent races
  recovery/reset if legacy format cannot be verified safely
```

### Phase 3 — Implement the adapter and test

Never write custom Argon2id/bcrypt/KDF implementations. Build an **adapter** around a dedicated library, exposing a consistent business-layer API. Test successes, wrong passwords, corrupt hashes, excessive costs, KDF OOMs, Unicode, and concurrent password changes.

### Phase 4 — Switch writers and upgrade gradually

Route **all new hashes** to the current scheme while keeping approved legacy verifiers. Upgrade hashes upon successful user verification with CAS. For inactive accounts or records too weak/unsafe to verify, use a policy-driven **single-use proof-based reset** rather than waiting forever.

### Phase 5 — Monitor and retire legacy support

Track hash percentages by scheme and cost, rehash successes/failures, verification errors, and RAM/latency impact. Once most accounts have upgraded, schedule legacy verifier retirement along with user notifications and recovery support for the remainder.

**Note:** upgrading stored records **does not revoke old hashes** an attacker may have exfiltrated in a prior breach. If a breach occurred, evaluate forced password changes, session revocations, MFA, and notifications; rehashing alone does not eliminate all exposure.

## 15. Backoff, sessions, and resource management when changing APIs

An API upgrade can increase the memory and time cost of each verification. Raising cost without measuring load can **overload the system under legitimate login traffic** or enable DoS via concurrent requests.

### 15.1. Illustrative RAM math

Suppose an Argon2id profile uses `memory_cost=65536 KiB`, or roughly **64 MiB** working RAM per parameter. With 20 concurrent verifications:

\[
20\times64\ \mathrm{MiB}=1280\ \mathrm{MiB}\approx1.25\ \mathrm{GiB}.
\]

This is an **educational estimate**, excluding process overhead, request buffers, and other components. Never treat 64 MiB as a mandatory recommendation; benchmark and adjust to your threat model.

### 15.2. Accompanying controls

- **Rate limiting/backoff** by account/actor/source to resist brute force and password spraying.
- **KDF concurrency/admission control** ahead of memory-hard KDF calls.
- **Password/input and request body size limits** without silent truncation.
- **Timeouts and error classification** when DB/Redis/KDF is unavailable; never fall back to fast hashes.
- **MFA/passkeys** and session policies; never issue a full session solely because KDF verify returned MATCH.
- **Monitor RAM and p95/p99 latency** while rolling out new costs.

If a session is stolen, an adversary may try changing the password; require current-password verification or appropriate step-up. On password reset/change, enforce session/refresh-token revocation policies and never assume updating a hash automatically invalidates already-issued JWTs.

## 16. Common mistakes during "library upgrades"

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Simply replacing `md5(...)` with `argon2.hash(...)` at login | Old hashes cannot verify under new format | Separate legacy verifiers from new-hash writer |
| Creating new Argon2id hashes by hashing old MD5 digests | Fails to protect the original password properly | Rehash from just-verified password, or reset |
| Deleting bcrypt verifiers before legacy accounts upgrade | Users get locked out | Expand read support before migrating/writing |
| Changing default Unicode normalization | Previously valid passwords fail | Version input profiles; controlled migration |
| Using `SHA256(password + salt)` because it has a salt | Still a fast hash | Dedicated password KDF with proper cost |
| Passing Argon2id cost from any record unchecked | Malformed/malicious data can cause OOM | Parser/allowlist/cost bounds |
| Falling back to SHA-256 on KDF errors to stay up | Creates very weak new hashes | Fail closed and shed load |
| Catching all verifier exceptions as `False` | Hides infra outages, triggers false lockouts | Separate mismatch from operational errors |
| Rehashing without checking credential version | Overwrites concurrent password changes/resets | CAS/transactions |
| DB `VARCHAR(60)` truncating Argon2id PHC | New hashes malformed; accounts cannot log in | Schema storing full hashes and round-trip tests |
| Confusing bcrypt 72 bytes with 72 Unicode chars | Unexpected truncation or login failures | Enforce byte rules per library contract |
| Upgrading packages without pinning or testing old hashes | Breaks verify or alters default costs | Lockfiles, regression tests, and canaries |
| Rolling back code that cannot read new hash format | Recently updated accounts cannot log in | Expand-then-migrate, test backward compatibility |
| Treating verify MATCH as enough for a session | Skips MFA and account state checks | Account/session/risk checks |
| Logging encoded hashes to debug migrations | Creates offline-cracking material | Scrub logs/APM; log only safe error codes |

## 17. Cross-version compatibility testing

A good test suite proves more than **hashing and verifying within a single version**. It must confirm **data created by earlier versions** is still interpreted accurately by new code.

### 17.1. Test matrix

| Scenario | Expected outcome |
| --- | --- |
| Hash new password with Argon2id | Full encoded PHC, fresh salt, policy-compliant cost |
| Hash same password twice | Two distinct hashes, both verify MATCH |
| Verify wrong password | `MISMATCH`, no session issued |
| Verify truncated/corrupt hash | `INVALID_HASH` or data error, no overwrite |
| Record using scheme outside allowlist | `UNSUPPORTED_SCHEME`, no fallback |
| Record with `m/t/p` exceeding bounds | Blocked before resource-heavy KDF |
| KDF out of RAM | `VERIFY_ERROR`, no SHA-256 fallback |
| Old low-cost Argon2id hash | Verifies under old cost; flagged `needs_rehash` |
| Rehash on MATCH | New hash + fresh salt, CAS against overwrites |
| Password changed concurrently with rehash | CAS conflict, old password never restored |
| Historical bcrypt with password >72 bytes | Matches real library/version behavior; no new truncation |
| Older bcrypt/wrapper versions | Verifies exact format per allowlist and migration |
| Legacy scrypt record | Preserves exact salt/N/r/p/dklen, bounds cost |
| Legacy PBKDF2 record | Preserves exact PRF/iterations/salt, bounds cost |
| Raw vs. NFC Unicode | Verifies per versioned input profile |
| Nonexistent account | Anti-enumeration response; limiter guards dummy KDF if used |
| High concurrent login/signup | KDF concurrency capped, no OOM |
| DB timeout or unknown commit | Never claims credential update succeeded |
| Used/expired reset token | Never updates credential; single-use consume |
| Code deployment rollback | Still reads/verifies newly created hash format |
| Logs, APM, and metrics | No passwords, encoded hashes, peppers, or tokens |

### 17.2. Round-trip and error unit tests

```python
def test_new_hash_round_trip() -> None:
    password = "test-only-long-independent-passphrase"
    a = hash_new_password(password)
    b = hash_new_password(password)
    assert a != b
    assert verify_argon2id(password, a).status is VerifyStatus.MATCH
    assert verify_argon2id(password, b).status is VerifyStatus.MATCH
    assert verify_argon2id("wrong", a).status is VerifyStatus.MISMATCH


def test_unsupported_and_invalid() -> None:
    unsupported = verify_argon2id("demo", "$2b$12$legacy-placeholder")
    invalid = verify_argon2id("demo", "$argon2id$" + "x" * 600)
    assert unsupported.status is VerifyStatus.UNSUPPORTED_SCHEME
    assert invalid.status is VerifyStatus.INVALID_HASH
```

Other tests should simulate DB failures, KDF OOMs, and concurrent CAS updates using **test doubles** rather than deliberately exhausting RAM in production. Never use real passwords, production hashes, or real reset tokens as test fixtures.

### 17.3. Multi-step migration tests

```text
GIVEN credential.version = 7, scheme = legacy
AND password P verified MATCH by legacy verifier
WHEN creating new Argon2id hash H and running CAS
THEN replace with H only if credential/version matches verified snapshot
AND version increments by exactly one
AND new record verify(P) == MATCH
AND legacy verifier is not used to create new hashes

GIVEN password-change request already moved version to 8
WHEN stale login attempts to write H based on version 7
THEN CAS fails
AND credential version 8 is not overwritten
AND login does not issue a session if policy requires re-evaluation
```

## 18. Scenario exercises

### Scenario A: Fast hash API still runs

An application has used `hashlib.md5(password)` for years. After upgrading Python, the function still returns digests normally, so the team asserts "the API wasn't removed, so it isn't obsolete."

**Analysis:** The library providing MD5 for general purposes does not make it a secure password storage mechanism. An adversary with the hash DB tests candidates extremely fast. Stop creating new MD5 hashes, build a bounded migration verifier, upgrade to an appropriate KDF after MATCH, or require resets.

### Scenario B: Old PBKDF2 with very low iterations

The system uses the proper PBKDF2-HMAC API, yet `iterations` is a constant picked years ago and never re-benchmarked.

**Analysis:** The API itself may not be deprecated; the **parameter policy** is outdated. Inventory iteration counts across records, select target costs per current standards and infrastructure, and rehash upon password verification.

### Scenario C: Library upgrade changes Argon2 defaults

A package update alters default parameters, making new hashes consume more RAM. The registration service begins hitting OOM errors.

**Analysis:** Pin and test configuration options and benchmark under concurrency. Never drop down to SHA-256 during overload; apply admission control, design versioned policies, monitor rollouts, and choose appropriate costs.

### Scenario D: Legacy code tries fallbacks after mismatch

When Argon2id returns mismatch, the application tries bcrypt and MD5 against the same stored string until one verifier returns MATCH.

**Analysis:** This is an ambiguous fallback path enabling downgrades and oracles. Each record must select **one trusted scheme**; mismatch is never a reason to try another algorithm.

### Scenario E: Hash truncated in the database

A project replaces bcrypt with Argon2id while keeping a `VARCHAR(60)` column. New hashes write without ORM errors, yet the tail gets truncated in storage.

**Analysis:** "The `hash` call succeeded" is insufficient. Test round-trips from API to DB and back through verification; the schema must store complete encoded hashes. Never truncate hashes or shrink salts to fit 60 characters.

### Scenario F: Rehash overwrites a reset

A login request verifies the old password; while computing the new Argon2id hash, the user completes a password reset. The login finishes and writes the old password's hash without checking version.

**Analysis:** Serious race bug capable of resurrecting the old password. Update with `WHERE credential_version = expected` and/or old hash, handle conflicts, and evaluate sessions per policy.

### Scenario G: bcrypt truncation behavior on package upgrade

An older bcrypt version silently truncated after 72 bytes, while an update rejects overlong inputs. Users with emoji-heavy passwords report login failures.

**Analysis:** Understand the format and library behavior that created the record rather than blaming user memory. Build a safe migration or reset plan, and avoid maintaining truncation for new hashes.

### Scenario H: Checking library advisories while forgetting hash policy

A team updates every package monthly yet has no dashboard showing what costs stored hashes actually use. Many accounts still sit on low-cost bcrypt or low-iteration PBKDF2.

**Analysis:** Dependency maintenance is necessary yet insufficient. Manage **hash policies, data migrations, and per-scheme/cost metrics**. Old hashes do not gain higher work factors automatically when code upgrades.

### Scenario I: SHA-256 in the reset-token module

A scanner flags `hashlib.sha256` and demands replacing everything with Argon2id. In the reset module, SHA-256 only hashes 256-bit random tokens for lookup.

**Analysis:** Distinguish **human-chosen passwords** from **high-entropy CSPRNG tokens**. Using SHA-256 digests to index long random tokens can be appropriate; switching to Argon2id adds unnecessary load without addressing real risks. Evaluate intent rather than refactoring by function name.

## 19. Checklist for evaluating and replacing obsolete APIs

- [ ] Inventory all password **hash** and **verify** endpoints, including change, reset, reauthentication, and onboarding.
- [ ] Distinguish **deprecated APIs**, **unmaintained packages**, **unsuitable algorithms**, **old costs**, and **API misuse**.
- [ ] Check support status of the **actual deployed library version**, advisories, and exception/option contracts.
- [ ] For new hashes, permit only approved Argon2id/scrypt/bcrypt/PBKDF2 with **unique salts** and benchmarked costs.
- [ ] Never use plain MD5/SHA-1/SHA-256, Base64, or reversible encryption to **store passwords**.
- [ ] Store full encoded hashes, scheme/version/cost/salt/digest, and needed input profiles; never truncate in DB.
- [ ] Verify using **scheme/params/salt from the old record**, never hash fresh and compare strings.
- [ ] Validate incoming PHC/metadata for **scheme allowlist, format, and cost bounds** prior to KDF.
- [ ] Separate `MATCH`, `MISMATCH`, `INVALID_HASH`, `UNSUPPORTED_SCHEME`, and KDF/DB errors; **fail closed**.
- [ ] Legacy migration uses only approved corresponding verifiers; **never fall back trying all algorithms**.
- [ ] After MATCH, check `needs_rehash`, create new hash from the **just-verified password** with fresh salt, and CAS/version update.
- [ ] Never silently alter Unicode normalization, byte encoding, or bcrypt 72-byte behavior.
- [ ] Maintain lockfiles, patch reviews, cross-version hash compatibility tests, and rollout/rollback plans.
- [ ] Enforce rate limiting, backoff, input bounds, and **KDF concurrency/admission control** without lowering cost under load.
- [ ] Issue login sessions only after account/MFA/risk policies pass, never from `MATCH` alone.
- [ ] Password resets/changes require valid proof, transactions/CAS, single-use tokens, and policy-based session revocation.
- [ ] Never log passwords, encoded hashes, peppers, reset tokens, raw request bodies, or sensitive SQL parameters.
- [ ] Test round-trips, two-salt uniqueness, malformed hashes, wrong passwords, legacy records, cost DoS, Unicode, bcrypt truncation, races, rollbacks, and unknown commits.

**Conclusion:** **Avoiding obsolete APIs** in password hashing is an end-to-end discipline spanning **algorithms, libraries, parameters, metadata, and credential lifecycles**, not merely renaming a function. Stop creating new hashes with unsuitable mechanisms, adopt maintained libraries with approved settings, **keep scoped legacy verifiers for migration**, and upgrade via transactions/CAS only after successful password verification. Combining a proper password KDF with salts and work factors, online/offline guessing defenses, session protection, and resource monitoring ensures library updates **strengthen security without breaking user logins**.
