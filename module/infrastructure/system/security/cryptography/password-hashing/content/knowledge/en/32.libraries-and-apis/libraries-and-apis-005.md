# Password KDF Parameter-Reading APIs: Understanding Stored Hashes Before Verification and Upgrades

> **Chapter:** Libraries and APIs
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning computational cost, upgrading hashes, and protecting login flows.
>
> **Goal:** Know how to **read and interpret parameters** from encoded password hashes or credential metadata; use library APIs instead of guessing formats; distinguish *parse parameters*, *verify password*, and *check needs rehash*; enforce resource bounds before invoking the KDF; version policies; and perform conditional upgrades without accidentally locking out users.

## 1. What is a parameter-reading API?

In password hashing, **parameters** are the values controlling the algorithm: memory usage, iteration/pass count, work factor, parallelism, algorithm variant, salt, and output length. Parameters govern both **offline guessing cost** for an adversary holding the database and **CPU/RAM** the server must spend when a user logs in.

A password hash must supply enough metadata for the server to verify a password **under the configuration used when the hash was created**, not under the default configuration of today's library version.

For example, an application created an Argon2id hash last year with **m=32768 KiB, t=3, p=1**. Today, the new hash creation policy changes to **m=65536 KiB, t=3, p=1**. Existing users must still be able to log in with the old hash; the verifier reads **m=32768** from the record, verifies successfully, and only then may upgrade it.

A **parameter-reading API** extracts or interprets these settings, such as:

- Argon2id: algorithm variant, version, **m/t/p**, salt length, and digest length.
- bcrypt: version prefix and **cost**.
- scrypt: **N/r/p**, salt, and digest length from storage format metadata.
- PBKDF2: **PRF/HMAC digest**, iterations, salt, and derived-key length.

**Reading parameters is not verifying a password.** A string that looks like a PHC hash with valid format and valid parameters can still be forged. Only after **verify** succeeds with the candidate password and other authentication checks pass has the user proven knowledge of the secret.

### Three APIs you must never conflate

| API/operation | Inputs | Output | Proves the user knows the password? |
| --- | --- | --- | --- |
| **Parse / extract parameters** | Encoded hash or metadata. | Scheme, version, salt length, work factor, etc. | **No.** |
| **Verify** | Candidate password + stored hash. | Match/mismatch or format error. | **Potentially**, if current session and record policies are also met. |
| **Needs rehash / policy comparison** | Stored hash/parameters + new creation policy. | Whether the configuration differs from current policy. | **No.** |
| **Hash new password** | New or just-verified password + new policy. | New hash with a fresh salt. | Creates a credential; **does not grant login by itself**. |

Although reading parameters may happen **before verification** to enforce resource limits, the extracted values remain **unverified record data**, not a guarantee of that record's security.

## 2. How is KDF data stored?

In practice there are two design families:

1. **Encoded self-describing hash:** a single string containing scheme, version, cost, salt, and digest—such as Argon2id's **PHC string** or **Modular Crypt Format** commonly used for bcrypt.
2. **Separate metadata columns/fields:** the application stores scheme, PRF, iterations/N/r/p, salt, and digest across multiple fields (common in custom-formatted scrypt/PBKDF2 implementations).

~~~mermaid
flowchart LR
    A["Credential record from DB"] --> B{"Is format allowed?"}
    B -->|"Argon2id PHC"| C["Library extract_parameters"]
    B -->|"bcrypt MCF"| D["Controlled cost/version parser"]
    B -->|"scrypt / PBKDF2"| E["Read schema version + metadata"]
    B -->|"Unsupported"| F["Fail closed"]
    C --> G["Check resource bounds"]
    D --> G
    E --> G
    G --> H["Select matching scheme verifier"]
    H --> I["Verify password"]
    I --> J{"Matches and state valid?"}
    J -->|"No"| K["Do not issue session"]
    J -->|"Yes"| L["Compare policy / needs rehash"]
    L --> M["Optionally create new hash + CAS, then complete MFA/session"]
~~~

Using a self-describing string reduces the risk of losing parameters, yet does not eliminate the need to **validate scheme, size, format, and resource limits**. If the app also has a separate `scheme` column, define how **column scheme** and **hash prefix** are reconciled; never blindly trust one source when both conflict.

### Common metadata fields

| Field | Example | Purpose |
| --- | --- | --- |
| **scheme** | argon2id | Select the appropriate verifier library. |
| **format_version** | phc_v1 or schema_v2 | Decode using the exact storage rules. |
| **algorithm_version** | v=19 in Argon2 PHC | Identify the algorithm version. |
| **work parameters** | m/t/p, cost, N/r/p, iterations | Verify and compare against new creation policy. |
| **salt** | Base64 string or raw bytes | Prevent precomputation reuse across hashes. |
| **derived digest/hash** | Output from the KDF | Compare against candidate password derivation. |
| **password_input_profile** | raw_utf8_v0, utf8_nfc_v1 | Define Unicode handling before invoking KDF. |
| **pepper_version** | key-2026-01 | Select pepper key from secret manager if pepper is used. |
| **credential_revision** | 31 | CAS guard against overwriting concurrent password changes/resets. |

**Salt does not need to be secret**, yet password hashes and metadata remain sensitive authentication data: never expose them wholesale via public APIs or log full PHC/MCF strings or hash collections for debugging convenience. Pepper is secret and **must never be stored in the DB**; if used, store only the **key version** required for the verifier to fetch the right key from the secret store.

## 3. Reading parameters from an Argon2id PHC string

An Argon2id PHC string typically follows this structure:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

Components:

| Component | Meaning | Why read it? |
| --- | --- | --- |
| **argon2id** | Argon2 variant, distinct from Argon2i/Argon2d. | Select verifier and check scheme allowlist. |
| **v=19** | Argon2 algorithm version expressed in decimal. | Ensure implementation supports the record's version. |
| **m=65536** | Memory cost, typically expressed by libraries in **KiB**. | Bound RAM usage and compare against new policy. |
| **t=3** | Time cost: number of passes/iterations; **not three seconds**. | Compare policy and benchmark real runtime. |
| **p=1** | Parallelism/lanes per algorithm specification. | Plan resources and configuration. |
| **salt-base64** | Per-hash random salt, encoded for storage. | Verifier reuses stored salt; never generate a new salt to verify. |
| **hash-base64** | Stored password hash/digest output. | Verifier compares against derived candidate output. |

**Reading m/t/p is a parsing operation**; it does not measure password entropy or tell whether a password has been leaked. **More expensive** parameters are not automatically better in every case: raising cost can cause bottlenecks, timeouts, or OOM without concurrency caps.

Example:

~~~text
Stored:
    $argon2id$v=19$m=32768,t=3,p=1$...$...

Creation policy:
    Argon2id, m=65536,t=3,p=1

Correct flow:
    parse m=32768, t=3, p=1
    verify(password_input, stored_hash) using old parameters
    if successful and permitted: hash(password_input, new_policy)
    CAS update encoded hash + revision

Incorrect flow:
    edit m=32768 to m=65536 directly in the PHC string
    or rehash stored_hash pretending it is the new password
~~~

Editing PHC metadata does not recompute the digest; storing a string whose parameters differ from how it was hashed can break the verifier or lock users out.

## 4. argon2-cffi APIs: extract_parameters and check_needs_rehash

In Python, **argon2-cffi** provides **extract_parameters()** to read metadata from an encoded Argon2 hash and **PasswordHasher.check_needs_rehash()** to compare a hash's settings against the current hasher configuration.

~~~bash
pip install argon2-cffi
~~~

In real applications, **pin dependencies and test APIs against the deployed version** rather than running unvetted package updates directly in production.

### Reading parameters without the password

~~~python
from dataclasses import dataclass
from argon2 import PasswordHasher, Type, extract_parameters
from argon2.exceptions import InvalidHashError


@dataclass(frozen=True)
class Argon2HashInfo:
    scheme: str
    version: int
    memory_kib: int
    time_cost: int
    parallelism: int
    salt_bytes: int
    digest_bytes: int


class UnsupportedPasswordHash(Exception):
    """Record does not match format/scheme accepted by the service."""


def inspect_argon2id_hash(encoded_hash: str) -> Argon2HashInfo:
    # Enforce size limit before parsing; illustrative value.
    if (
        not isinstance(encoded_hash, str)
        or len(encoded_hash) > 1024
        or not encoded_hash.startswith("$argon2id$")
    ):
        raise UnsupportedPasswordHash("Unsupported encoded hash")

    try:
        parameters = extract_parameters(encoded_hash)
    except (InvalidHashError, ValueError) as exc:
        raise UnsupportedPasswordHash("Invalid Argon2 format") from exc

    if parameters.type != Type.ID:
        raise UnsupportedPasswordHash("Only Argon2id is supported")

    return Argon2HashInfo(
        scheme="argon2id",
        version=parameters.version,
        memory_kib=parameters.memory_cost,
        time_cost=parameters.time_cost,
        parallelism=parameters.parallelism,
        salt_bytes=parameters.salt_len,
        digest_bytes=parameters.hash_len,
    )
~~~

This code **reads metadata**; it does not verify. Even a string with valid `m/t/p` but tampered salt/digest can pass certain parsing steps. Calling `extract_parameters` **does not replace PasswordHasher.verify()**.

**Never log `encoded_hash`** to debug errors; log only the scheme, version, safely aggregated metrics, error codes, and event IDs authorized for operational observability.

### Validating parameters before running the KDF

A corrupt or tampered record can declare enormous memory/time parameters. If the app passes them straight to the verifier and allocates accordingly, it can suffer abnormal resource consumption.

~~~python
def guard_argon2_params(info: Argon2HashInfo) -> None:
    # Bounds below are ILLUSTRATIVE ONLY; products must define them
    # based on real legacy hashes, benchmarks, and budgets.
    if info.version != 19:
        raise UnsupportedPasswordHash("Unsupported Argon2 version")
    if not (8 * 1024 <= info.memory_kib <= 256 * 1024):
        raise UnsupportedPasswordHash("Argon2 memory outside policy")
    if not (1 <= info.time_cost <= 10):
        raise UnsupportedPasswordHash("Argon2 time outside policy")
    if not (1 <= info.parallelism <= 8):
        raise UnsupportedPasswordHash("Argon2 lanes outside policy")
    if not (8 <= info.salt_bytes <= 64):
        raise UnsupportedPasswordHash("Argon2 salt length invalid")
    if not (16 <= info.digest_bytes <= 64):
        raise UnsupportedPasswordHash("Argon2 digest length invalid")
~~~

**These upper and lower bounds are operational examples**, not a claim that any standard mandates these exact numbers. If a database contains valid legacy records outside the illustrative bounds, **inventory them and plan compatibility** rather than enabling a new check that locks users out en masse.

Library APIs may have their own parsing/validation checks. Use official APIs and test against your actual version; do not assume checking `m/t/p` alone eliminates every malformed hash case.

### check_needs_rehash after verification succeeds

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

current_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB, illustrative policy.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def verify_and_assess(
    stored_hash: str, supplied_password: str
) -> tuple[bool, bool]:
    info = inspect_argon2id_hash(stored_hash)
    guard_argon2_params(info)

    try:
        verified = current_hasher.verify(
            stored_hash, supplied_password
        )
    except VerifyMismatchError:
        return False, False
    except (InvalidHashError, VerificationError) as exc:
        raise UnsupportedPasswordHash("Verification unavailable") from exc

    if not verified:
        return False, False

    # check_needs_rehash can be called on the stored hash once
    # the password has just been verified.
    needs_rehash = current_hasher.check_needs_rehash(stored_hash)
    return True, needs_rehash
~~~

**Distinguish clearly:**

- **verify()** reads salt/cost from the stored hash; `current_hasher`'s new parameters primarily serve **new hashes**, never for "testing the password with a new salt and comparing strings."
- **check_needs_rehash()** checks whether the encoded configuration differs from the `PasswordHasher`'s policy. It **does not measure actual password strength** and **does not generate a new hash**.
- **`needs_rehash=True`** indicates the hash does not match current policy; it does not prove the old hash is **weaker in every dimension**. If an old hash used higher cost or a different `m/t/p` trade-off, blindly switching to the new policy can cause a **downgrade**. Review allowed migration profiles carefully.
- Only after verification succeeds and policy/account status permit may you create a new hash **from the exact candidate password just verified**, then conditionally update the DB.

Corrupt hashes, unsupported algorithms, or missing peppers must **fail closed**. Never fall back to plaintext comparison or `SHA-256(password)` for convenience.

## 5. Reading cost from bcrypt Modular Crypt Format

A bcrypt hash typically looks like:

~~~text
$2b$12$<53-char-salt-and-digest>
~~~

- **2b** is a bcrypt version identifier in several implementations.
- **12** is the cost factor as a two-digit decimal number.
- The remainder encodes the salt and digest using bcrypt's character alphabet.

**The bcrypt work factor** scales exponentially with cost: going from cost 12 to 13 roughly doubles the computational work in the same implementation. Do not interpret `cost=12` as **12 simple loop iterations** or 12 milliseconds.

Some legacy hashes carry prefixes **2a** or **2y**. **Support for verifying each prefix depends on the library/runtime**, so successfully parsing a prefix does not guarantee the provider implements that record's exact historical semantics.

### Illustrative parser reading only version/cost

~~~python
import re

_BCRYPT_RECORD = re.compile(
    r"^\$(2[aby])\$(\d{2})\$[./A-Za-z0-9]{53}$"
)


def read_bcrypt_parameters(stored_hash: str) -> dict:
    if not isinstance(stored_hash, str) or len(stored_hash) != 60:
        raise UnsupportedPasswordHash("Invalid bcrypt record length")

    match = _BCRYPT_RECORD.fullmatch(stored_hash)
    if match is None:
        raise UnsupportedPasswordHash("Invalid bcrypt record")

    version = match.group(1)
    cost = int(match.group(2))

    # Illustrative only; inventory legacy data costs.
    if not (4 <= cost <= 16):
        raise UnsupportedPasswordHash("bcrypt cost not approved")

    return {"scheme": "bcrypt", "version": version, "cost": cost}
~~~

**Important:** Regex only reads fields and checks surface syntax. It **does not prove a bcrypt digest is valid**, does not replace the library's verify API, and does not guarantee every variant or legacy prefix can be verified.

When handling legacy data, you may need to support exact historical prefixes. Never rewrite **2a** to **2b** or edit the cost inside the string. That is not a migration; metadata and digest would no longer reflect the algorithm that produced the hash.

**Input limit:** Many bcrypt implementations suffer from a **72-byte** input limit (some versions truncate, some reject). A cost-reading API does not tell you how Unicode passwords were handled in older releases. Preserve the exact **input profile** for legacy verification and choose an appropriate new password policy; never silently truncate long passwords.

## 6. Reading scrypt parameters: N, r, p, and memory budgets

Unlike Argon2id PHC, many low-level scrypt APIs **return a raw derived key** without defining a unified storage string. Therefore, the application must store:

| Field | Role |
| --- | --- |
| **N** | CPU/memory cost; must be an integer greater than 1 and a **power of 2** in common scrypt APIs. |
| **r** | Block size parameter; affects memory and computation. |
| **p** | Parallelization parameter; affects total work and implementation requirements. |
| **salt** | Random bytes unique to each password hash. |
| **dklen** | Length of the derived key output in bytes. |
| **encoding/format** | How passwords convert to bytes, salt/digest encoding, and schema version. |

The commonly cited **core memory region** estimate is:

\[
\text{Memory}_{scrypt} \approx 128 \times N \times r \quad \text{bytes}.
\]

For example, **N=2^15, r=8** gives roughly **32 MiB** of core memory, **excluding overhead** from the library, background allocations, and provider limits. Increasing `p` generally increases total work; do not infer memory solely from `p` with a single universal formula across all libraries.

### Illustrative JSON schema

~~~json
{
  "scheme": "scrypt",
  "format_version": 1,
  "N": 32768,
  "r": 8,
  "p": 1,
  "dklen": 32,
  "salt_b64": "<random-salt-base64>",
  "digest_b64": "<derived-key-base64>",
  "password_input_profile": "utf8_nfc_v1"
}
~~~

This is an **illustrative application-defined format**, not a universal scrypt standard. Production systems must choose a versioned schema, standardize Base64 handling, validate types, and bound parameters before passing them into the KDF.

### Python: reading and bounding scrypt metadata

~~~python
import base64


def decode_b64_strict(value: str) -> bytes:
    if not isinstance(value, str) or len(value) > 4096:
        raise UnsupportedPasswordHash("Invalid Base64 field")

    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise UnsupportedPasswordHash("Invalid Base64") from exc


def inspect_scrypt_record(record: dict) -> dict:
    if not isinstance(record, dict):
        raise UnsupportedPasswordHash("Invalid scrypt record")
    if record.get("scheme") != "scrypt":
        raise UnsupportedPasswordHash("Wrong KDF scheme")
    if record.get("format_version") != 1:
        raise UnsupportedPasswordHash("Unsupported record version")

    n, r, p, dklen = (
        record.get("N"), record.get("r"),
        record.get("p"), record.get("dklen"),
    )

    # type(value) is int excludes bool (bool is a subclass of int).
    if any(type(x) is not int for x in (n, r, p, dklen)):
        raise UnsupportedPasswordHash("KDF parameters must be integers")

    if n <= 1 or (n & (n - 1)) != 0:
        raise UnsupportedPasswordHash("N must be a power of two")
    if not (1 <= r <= 32 and 1 <= p <= 8):
        raise UnsupportedPasswordHash("scrypt r/p outside policy")
    if not (16 <= dklen <= 64):
        raise UnsupportedPasswordHash("scrypt dklen outside policy")

    # Illustrative threshold: cap core memory region at 256 MiB.
    if 128 * n * r > 256 * 1024 * 1024:
        raise UnsupportedPasswordHash("scrypt memory outside policy")

    salt = decode_b64_strict(record.get("salt_b64"))
    digest = decode_b64_strict(record.get("digest_b64"))
    if not (16 <= len(salt) <= 64) or len(digest) != dklen:
        raise UnsupportedPasswordHash("Invalid salt or digest length")

    return {
        "scheme": "scrypt",
        "N": n, "r": r, "p": p,
        "dklen": dklen,
        "salt": salt, "digest": digest,
    }
~~~

**Note:** This validator is an **educational sample**, not a substitute for all provider checks. Also bound **CPU time, total work, and memory overhead** on your infrastructure, cap concurrent KDF calls, and set `maxmem` (if supported by the API). Do not treat 256 MiB as a mandatory universal threshold.

Once metadata is validated, the verifier calls **hashlib.scrypt** or an approved library with **the record's exact N/r/p/salt/dklen**. Never use the new-hash creation settings to verify old hashes. When comparing raw low-level digests, use **hmac.compare_digest()** on length-validated data rather than using ordinary string equality and claiming timing-safe guarantees.

## 7. Reading PBKDF2-HMAC parameters

PBKDF2 usually requires separate metadata unless the application adopts an encoded hash format containing all fields.

| Field | Example | Meaning |
| --- | --- | --- |
| **scheme** | pbkdf2-hmac | Select the proper algorithm family. |
| **prf** | sha256 | PBKDF2's HMAC/PRF function, not a single-pass password hash. |
| **iterations** | 300000 | KDF iteration count; **illustrative**, not a fixed recommendation. |
| **salt** | 16 random bytes | Unique salt per record. |
| **dklen** | 32 bytes | Length of derived output. |
| **format_version** | 1 | Schema and byte-encoding interpretation. |

PBKDF2-HMAC-SHA256 is **different** from `SHA-256(password)`. PBKDF2 runs many HMAC iterations with a salt and explicitly stored parameters; plain SHA-256 is far too fast for password hashing against offline guessing.

~~~json
{
  "scheme": "pbkdf2-hmac",
  "format_version": 1,
  "prf": "sha256",
  "iterations": 300000,
  "dklen": 32,
  "salt_b64": "<random-salt-base64>",
  "digest_b64": "<derived-key-base64>",
  "password_input_profile": "raw_utf8_v0"
}
~~~

### Python: reading metadata then verifying via standard API

~~~python
import hashlib
import hmac


def inspect_pbkdf2_record(record: dict) -> dict:
    if not isinstance(record, dict):
        raise UnsupportedPasswordHash("Invalid PBKDF2 record")
    if (
        record.get("scheme") != "pbkdf2-hmac"
        or record.get("format_version") != 1
    ):
        raise UnsupportedPasswordHash("Unsupported PBKDF2 format")

    prf = record.get("prf")
    iterations = record.get("iterations")
    dklen = record.get("dklen")

    if prf not in ("sha256", "sha512"):
        raise UnsupportedPasswordHash("Unsupported PBKDF2 PRF")
    if type(iterations) is not int or not (
        100_000 <= iterations <= 5_000_000
    ):
        raise UnsupportedPasswordHash("Iterations outside policy")
    if type(dklen) is not int or not (16 <= dklen <= 64):
        raise UnsupportedPasswordHash("Invalid PBKDF2 dklen")

    salt = decode_b64_strict(record.get("salt_b64"))
    digest = decode_b64_strict(record.get("digest_b64"))
    if not (16 <= len(salt) <= 64) or len(digest) != dklen:
        raise UnsupportedPasswordHash("Invalid PBKDF2 salt/digest")

    return {
        "prf": prf,
        "iterations": iterations,
        "dklen": dklen,
        "salt": salt,
        "digest": digest,
    }


def verify_pbkdf2(
    password_bytes: bytes, record: dict
) -> bool:
    info = inspect_pbkdf2_record(record)

    candidate = hashlib.pbkdf2_hmac(
        info["prf"],
        password_bytes,
        info["salt"],
        info["iterations"],
        dklen=info["dklen"],
    )
    return hmac.compare_digest(candidate, info["digest"])
~~~

The **100,000 to 5,000,000 iterations** bounds in code are **illustrative bounds only**, not a claim of which count fits every compliance profile or legacy record. Real parameters must reflect current guidance, risk levels, benchmarks, and compatibility. For legacy accounts with fewer iterations, handle them through a tested migration/reset policy rather than enabling a new rule that silently locks everyone out.

Prepare **password_bytes according to the stored input profile** before calling `verify_pbkdf2`; never assume all legacy passwords used NFC or UTF-8 identically.

## 8. Which libraries have parameter-reading APIs, and which need a custom schema?

**There is no single unified API across all KDFs and all languages.**

| Algorithm | Common way to read parameters | Recommendation |
| --- | --- | --- |
| **Argon2id** | PHC string and `argon2-cffi`'s **extract_parameters()**. | Prefer library parsing; check `Type.ID`, version, cost, and lengths. |
| **bcrypt** | MCF prefix/cost parsed by library or allowlisted parser. | Read cost/version, but verify with a bcrypt provider supporting the exact variant. |
| **scrypt** | Some libraries emit metadata formats; low-level APIs return raw derived keys only. | Store N/r/p/salt/dklen in a versioned schema or use a standardized library format. |
| **PBKDF2-HMAC** | Depends on framework/adapter; core APIs may not parse encoded strings. | Explicitly define PRF/iterations/salt/dklen and format version. |
| **Custom legacy** | May require a bounded compatibility parser. | Accept only inventoried, tested formats; never guess indefinitely. |

A password adapter can expose an interface:

~~~text
read_parameters(stored_credential) -> ParameterSummary
verify(candidate_password, stored_credential) -> Result
needs_upgrade(ParameterSummary, CurrentPolicy) -> Decision
hash_new(new_password, CurrentPolicy) -> NewStoredCredential
~~~

**Never expose `read_parameters` as a public endpoint returning detailed salt/digest/cost** without a clear business requirement. While these fields are not secret in the same sense as passwords, leaking credential metadata helps attackers profile targets, enumerate existing accounts, and creates privacy risks.

## 9. Parse, validate, verify, and rehash must happen in the right order

A multi-algorithm login flow should be cleanly separated:

~~~mermaid
sequenceDiagram
    participant User as User
    participant API
    participant DB as Credential DB
    participant KDF as KDF Adapter

    User->>API: Submit credential over TLS
    API->>API: Rate limit, validate input size
    API->>DB: Read credential with scheme/revision
    DB-->>API: Stored record
    API->>KDF: read_parameters(record)
    KDF-->>API: Scheme/cost/version/length
    API->>API: Guard resources and select verifier
    API->>KDF: verify(password, stored hash)
    KDF-->>API: Match / mismatch / invalid format
    API->>API: Account state, MFA, session policy
    opt Password matches and policy permits upgrade
        API->>KDF: needs_rehash + hash_new(password)
        KDF-->>API: New hash, fresh salt
        API->>DB: CAS on old_hash/revision
        DB-->>API: Updated or conflict
    end
    API-->>User: Appropriate login response
~~~

### Requirements at each step

1. **Receive request:** HTTPS; bound request body and password length sensibly without silently truncating or trimming.
2. **Defend against online guessing/DoS:** rate-limit by IP and account, and cap concurrent memory-hard KDF operations **before verify**.
3. **Read latest credential:** backend fetches scheme/hash/format_version/pepper_version from a trusted DB, never trusting client-supplied parameters.
4. **Parse parameters:** use a high-level library/adapter to read parameters, treating them strictly as **metadata**.
5. **Validate resources and scheme:** allowlist algorithms/versions, bound m/t/p/N/r/p/iterations, input profile, and record size.
6. **Verify:** choose the **exact** KDF, salt, and cost **of the record**. Invalid hashes or missing peppers must fail closed.
7. **Apply policies:** account status, MFA, and session issuance rules; a previously valid verification may become invalid if a concurrent password reset/revision happened.
8. **Assess upgrade:** read current costs and active policy; rehash only when a verified password is present and policy permits.
9. **Atomic update:** write scheme/hash/profile/revision/pepper_version using CAS so resets or other password changes are never overwritten.

### Never let the KDF take parameters from the request body

A poorly designed API might accept:

~~~json
{
  "username": "demo@example.test",
  "password": "<candidate>",
  "memory_cost": 2097152,
  "time_cost": 999
}
~~~

**Never use user-supplied `memory_cost`/`time_cost` fields to choose verification work.** The server must read parameters from the **validated stored credential** and apply **resource bounds**. For hash creation APIs, the server determines the creation policy. Accepting arbitrary costs from clients lets a single request force gigabytes of RAM or excessively long KDF runs.

## 10. Parameters differing from current policy do not mean "weak hash"

An application may change settings for security, resource, or deployment reasons. Yet parameters do not always form a simple weak-to-strong total order.

Argon2id examples:

| Stored hash | New creation policy | Can you conclude immediately? |
| --- | --- | --- |
| m=32768, t=2, p=1 | m=65536, t=3, p=1 | Substantial change; benchmark and plan upgrade. |
| m=131072, t=2, p=1 | m=65536, t=3, p=1 | More memory `m` but fewer passes `t`: **do not judge protection level via a single comparison**. |
| m=65536, t=3, p=1 | m=65536, t=3, p=1 | Three main params match, but check algorithm version, salt/hash length, input profile, and pepper. |
| bcrypt cost=14 | bcrypt cost=12 | Automatically lowering to 12 can be a downgrade; do not do it merely because new config differs. |
| PBKDF2 PRF=sha1, high iterations | PBKDF2 PRF=sha256, different iterations | Comparing PRFs/iterations requires policy and compatibility profiling, not just counting rounds. |

**check_needs_rehash()** usually indicates a **mismatch with current configuration**, not whether the password is weak or leaked. For profiles with higher costs than current policy, enforce anti-downgrade rules.

Cost changes also cannot be applied by:

~~~text
stored_hash.parameters = current_policy.parameters
save(stored_hash)
~~~

To create a hash with a new cost, you need the **candidate password in valid input form**, recompute the KDF with a **fresh salt**, and store the result. Because password hashing is one-way, you cannot raise costs across the whole DB without knowing users' passwords.

## 11. Reading parameters for migration and rehash-on-login

Suppose a system currently holds:

- Account A: bcrypt cost=10.
- Account B: Argon2id m=32768,t=3,p=1.
- Account C: Argon2id m=65536,t=3,p=1.
- Account D: PBKDF2-HMAC-SHA256 with legacy iterations.
- Account E: corrupt record or unsupported scheme.

At login:

1. **A:** parse bcrypt cost; verify with legacy bcrypt verifier using the exact input profile; if successful, compute a **new Argon2id hash directly from the just-verified password** with a fresh salt and CAS-write scheme/hash/revision.
2. **B:** parse Argon2id, verify with old m/t/p; assess upgrade and CAS if policy allows.
3. **C:** verify normally; typically no rehash needed if the entire profile matches.
4. **D:** parse PRF/iterations/salt/dklen; verify with PBKDF2; then migrate to Argon2id per compatibility plan.
5. **E:** fail closed, log a safe operational error code, and route to recovery; **never accept a password** when parameter parsing fails.

### Illustrative CAS SQL

~~~sql
UPDATE password_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_argon2id_phc,
    password_input_profile = :new_input_profile,
    pepper_version = :new_pepper_version,
    credential_revision = credential_revision + 1,
    updated_at = now()
WHERE user_id = :user_id
  AND credential_revision = :old_revision
  AND encoded_hash = :old_encoded_hash
  AND scheme = :old_scheme;
~~~

**Consider the update successful only if `affected_rows = 1`.** If 0 rows changed, another password change, reset, or rehash took precedence: never retry an unconditional UPDATE and never issue a session based on an invalidated credential state.

The **pepper_version** column applies only when the system uses pepper; do not invent dummy values. If multiple tables participate in credential/session epoch/outbox updates, use a **short transaction**. Compute the new Argon2id hash **outside the transaction** so DB locks are not held while the KDF consumes CPU/RAM, while rechecking the revision at write time.

### Reading parameters for telemetry without leaking secrets

Internal statistics can track:

~~~text
argon2id_m_65536_count
argon2id_t_3_count
bcrypt_cost_10_count
pbkdf2_sha256_legacy_count
unsupported_scheme_count
rehash_success_count
rehash_cas_conflict_count
~~~

Never log username + encoded hash, intact salts/digests, or password inputs. For small user populations, overly narrow group stats can still reveal individual auth configurations; restrict viewing access, retention, and aggregation granularity appropriately.

## 12. Parsing bugs, downgrades, and resource exhaustion attacks

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Trusting scheme/cost from request body. | Attacker picks weak algorithm or forces excessive KDF runtime. | Read only from DB/server policy; validate before use. |
| Checking only PHC prefix and granting login. | Valid prefix does not prove password validity. | Verify via official library and evaluate account state. |
| Editing m/t/p/cost inside the hash string. | Metadata mismatches digest; locks out legitimate users. | Rehash from verified password with fresh salt. |
| Using current default cost to verify all hashes. | Legacy credentials with different costs fail verification. | Verify using each record's own parameters. |
| Not bounding parameters before KDF. | Tampered metadata can cause OOM/CPU DoS. | Guard memory/time/cost, limit concurrency, inventory legacy records. |
| Custom parser for untested formats. | Variant confusion, overflows, ignoring trailing data, or scheme confusion. | Use library APIs, format versions, and explicit allowlists. |
| Treating `extract_parameters` as digest verification. | Risks trusting an unverified forged string. | Separate metadata parsing from password verification. |
| Rehashing on wrong password or before policy checks. | Attacker can overwrite credentials unauthorized. | Rehash only after verification and valid account checks. |
| Always downgrading to new policy when `needs_rehash=True`. | Can weaken hashes with higher costs. | Migration policy with reviewed trade-offs and anti-downgrade rules. |
| Not storing legacy input profile or pepper version. | Valid passwords rejected after library change. | Version encoding/normalization and peppers. |
| Letting clients view any account's hash/cost. | Aids enumeration and target profiling. | Never expose metadata in public APIs; keep telemetry safe. |
| Stale rehash overwriting a new reset. | Account reverts to a previously changed password. | CAS on revision/old hash; recheck before issuing session. |
| Skipping verification when library drops old format. | Severe authentication downgrade. | Fail closed; keep controlled legacy verifier or recovery flow. |
| Counting PBKDF2 iterations while ignoring PRF. | Wrong algorithm used; breaks verification or misjudges strength. | Store and read complete PRF/iterations/salt/dklen. |
| Treating scrypt `N` as an arbitrary integer. | API errors or improper allocations. | Power-of-two check and bounds on N/r/p. |

**Special risk:** A parser might misread a record into "superficially valid parameters" while the verifier library interprets it differently. Never build a custom parser and claim full compatibility across all implementations; run **fixture tests** pairing your parser against the actual verification library, especially for legacy bcrypt prefixes and uncommon PHC formats.

**Never allow algorithm downgrades:** If the system issues new Argon2id hashes, a metadata parsing failure must never cause the server to try SHA-1, MD5, or plaintext equality and accept login. The verifier router must **allowlist** against trusted stored data and follow a controlled legacy retirement plan.

## 13. Testing parameter-reading APIs

Tests must use **hash fixtures generated from test passwords**, never production hashes and real user passwords.

| Case | Expected outcome |
| --- | --- |
| Valid Argon2id PHC with m/t/p/v | `extract_parameters` reads exact fields and lengths without needing the password. |
| Argon2id PHC missing fields or invalid Base64 | Parser/verifier handles safely; never issues session. |
| PHC with Argon2i prefix when policy allows only Argon2id | Classified as unsupported or legacy per policy, never silently treated as Argon2id. |
| Argon2id memory/time exceeding bounds | Rejected or isolated within bounds; never forces server OOM. |
| Argon2id hash with old cost | Verifies using old cost, then evaluates rehash. |
| Argon2id hash with cost higher than current | Not automatically downgraded because `check_needs_rehash` reports mismatch. |
| Valid bcrypt `$2b$12$...` | Reads version=2b and cost=12; verifies with appropriate provider. |
| Legacy bcrypt `$2a$`/`$2y$` | Selects genuinely compatible verifier; never arbitrarily rewrites prefix. |
| Invalid bcrypt cost or malformed format | Fails closed; never calls hash with dangerous cost. |
| scrypt `N` not a power of 2 | Rejected before KDF. |
| scrypt `r/p/dklen` wrong type or out of bounds | Rejected in a controlled way without exhausting RAM. |
| PBKDF2 PRF/iterations/dklen differing from record | Uses record's actual metadata, not new creation policy, to verify. |
| Unsupported PBKDF2 PRF | Fails closed and routes to recovery/migration. |
| Record with scheme conflicting with prefix | Rejected; never auto-repaired or ignored. |
| Legacy Unicode input profile | Prepares bytes per stored profile before verifying; never normalizes unconditionally. |
| Missing pepper/version | Fails closed; never drops pepper during KMS outage. |
| Two logins upgrading the same hash concurrently | CAS protects revision without uncontrolled overwrites. |
| Concurrent rehash and password reset | New reset is never overwritten by stale rehash. |
| Dependency upgrade | Parsing, verification, and rehash policy stay accurate on fixtures from previous version. |
| Record with parameter altered after hash creation | Verification fails or validation blocks; never grants access. |

### Python test example for Argon2id

~~~python
# pytest pseudocode: inspect_argon2id_hash, guard_argon2_params,
# and current_hasher are imported from the example module.

def test_extract_argon2id_parameters():
    encoded = current_hasher.hash(
        "long-passphrase-for-test-only"
    )

    info = inspect_argon2id_hash(encoded)
    assert info.scheme == "argon2id"
    assert info.version == 19
    assert info.memory_kib == 65536
    assert info.time_cost == 3
    assert info.parallelism == 1
    assert info.salt_bytes == 16
    assert info.digest_bytes == 32
    guard_argon2_params(info)


def test_reject_bad_argon2id_metadata():
    import pytest

    with pytest.raises(UnsupportedPasswordHash):
        inspect_argon2id_hash("not-a-password-hash")


def test_verify_and_rehash_are_separate():
    encoded = current_hasher.hash("example-test-password")
    valid, upgrade = verify_and_assess(
        encoded, "example-test-password"
    )
    assert valid
    assert not upgrade

    wrong, upgrade = verify_and_assess(encoded, "wrong-password")
    assert not wrong
    assert not upgrade
~~~

These are documentation test examples, **not executed CI results**. In a real test suite, add **hash fixtures from older library versions and older costs** to catch compatibility regressions; hashing and verifying solely with the current package is insufficient to prove safe migration.

## 14. Parameter-reading API implementation checklist

1. **Clearly define API responsibilities:** reading metadata, verifying passwords, and `needs_rehash` are three separate operations.
2. Maintain a **format/algorithm allowlist**; never guess formats arbitrarily or take scheme/cost from clients.
3. For **Argon2id**, prefer library APIs like `extract_parameters()`, reading `m/t/p/v` and lengths while preserving exact variant checks.
4. For **bcrypt**, read prefix/cost while verifying with a provider supporting the real variant; know legacy input limits.
5. For **scrypt**, store and validate **N/r/p/salt/dklen** alongside a schema version.
6. For **PBKDF2**, store and validate **PRF, iterations, salt, dklen**; never confuse PBKDF2-HMAC with fast SHA-256.
7. Validate **hash length, version, memory/CPU bounds, data types, and Base64** before calling the KDF.
8. Bound **request bodies, IP/account rate limits, and KDF concurrency** to mitigate online brute force and DoS.
9. Verify using the **record's stored salt and cost**; never rehash on a wrong password.
10. Compare against new policy carefully; **`needs_rehash` does not automatically imply weaker** and must never cause accidental downgrades.
11. If rehashing, hash the **just-verified password** with a fresh salt, and write scheme/hash/profile/revision via **CAS/transaction**.
12. Version **Unicode input profiles**, pepper key versions, and formats so legacy records remain readable.
13. Never log **raw passwords, encoded hashes, full salts/digests, or peppers**; aggregate metrics should record only necessary non-secret fields.
14. Include regression tests for legacy hashes, corrupt formats, excessive costs, algorithm confusion, concurrent resets, and dependency upgrades.
15. Roll out **read-old/read-new before write-new**, with rollback and recovery paths when legacy hashes are retired.

**Key takeaway:** A parameter-reading API tells the system **how a stored hash was constructed**, yet by itself **it does not prove the password is correct**. Parse using trusted libraries/formats, enforce resource bounds, verify using the **record's** scheme/salt/cost, and only then decide on policy-compliant upgrades. Generating a new hash always requires a **verified or user-supplied new password**, a fresh salt, and a conditional update. Doing so preserves compatibility, prevents DoS, and protects authentication flows across changes to Argon2id, bcrypt, scrypt, or PBKDF2.

**References:** [argon2-cffi API — PasswordHasher and extract_parameters](https://argon2-cffi.readthedocs.io/en/stable/api.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Python hashlib: scrypt and pbkdf2_hmac](https://docs.python.org/3/library/hashlib.html), [Python hmac.compare_digest](https://docs.python.org/3/library/hmac.html), [Node.js crypto.scrypt](https://nodejs.org/api/crypto.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). In real deployments, verify against your exact API versions, verification libraries, legacy data, and active security policies.
