# Password hash storage format version

> **Chapter:** Hash Storage Format
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — safely storing and verifying passwords against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, tuning costs, upgrading hashes, and protecting the login flow.
>
> **Objective:** Understand why password hashes require version information, distinguish versioning layers, read Argon2id PHC format metadata, and build a verification/upgrade flow across multiple hash generations without breaking user logins.

## 1. What is a storage format version?

A service operating for many years may store passwords created during different eras: legacy accounts using PBKDF2, another cohort using bcrypt, and newer accounts using Argon2id. Even Argon2id hashes may have been generated with varying `m/t/p` parameters. If only a raw digest string is saved without interpretation metadata, the system cannot tell how to verify each record.

The **storage format version** specifies how the application **reads and interprets the structure** of a password hash record: which fields are stored, which byte/Base64/PHC encoding is used, which algorithms are valid, and how the verifier must be selected.

Illustrative model example:

~~~text
Early-generation system:
  format_version = 1
  scheme = pbkdf2_sha256
  iterations = 200000
  salt = <Base64>
  digest = <Base64>

Newer system:
  format_version = 2
  scheme = argon2id
  encoded_hash = $argon2id$v=19$m=65536,t=3,p=1$...$...

When increasing Argon2id cost:
  still format_version = 2, scheme = argon2id
  encoded_hash carries new m/t/p values and a new salt
~~~

The values above illustrate structure only and are **not valid hashes**. Versioning selects the right reading logic, yet **a higher version does not automatically mean stronger security**: security still depends on the algorithm, cost, salt, password entropy, and login defenses.

## 2. Distinguishing format version, algorithm version, and policy

The phrase “hash version” can refer to several distinct concepts:

| Information type | Function | Example | When it changes |
| --- | --- | --- | --- |
| **Format/schema version** | How the application packages and reads the record. | format 1 stores multi-column PBKDF2; format 2 stores Argon2id PHC. | When data layout or reading rules change. |
| **Algorithm identifier** | Name of the verification algorithm. | argon2id, bcrypt, scrypt, pbkdf2_sha256. | When switching algorithms. |
| **Algorithm version** | Version of the algorithm itself. | Argon2 v=19, corresponding to 0x13. | When the algorithm specification changes. |
| **Cost/work factor** | Resources required to hash and verify. | Argon2id m=65536, t=3, p=1; bcrypt cost=12. | When raising guessing difficulty and capacity allows. |
| **Policy revision** | Current policy deciding whether a hash needs upgrading. | password-policy-2026-11. | When cost thresholds or rules change. |
| **Pepper key version** | Selects the external pepper secret outside the database. | pepper_version=3. | When rotating the pepper. |
| **Record revision** | Detects concurrent updates on the same record. | password_revision=17. | After every password change or rehash. |

Do not overload a single `version` field for multiple purposes:

- **format_version = 2** means the application uses schema number 2.
- **Argon2id v=19** denotes the algorithm version, not schema 19 or the year 2019.
- **Argon2id t=3** is the memory pass count, not the third version.
- **pepper_version = 3** is a secret key identifier, not a hash iteration count.
- **password_revision** helps with conditional updates and does not reflect hash strength.

An application does not have to create all of these fields. Store only necessary metadata; avoid duplicating the same parameter in two places if they could fall out of sync.

## 3. Version inside Argon2id's PHC format

Argon2id is commonly stored in the **PHC string format**, a self-describing string containing the algorithm, version, cost, salt, and output:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
~~~

| Component | Meaning |
| --- | --- |
| **argon2id** | Argon2 variant used for password hashing. |
| **v=19** | Argon2 version, decimal representation of 0x13. |
| **m=65536** | Memory cost in KiB: 65,536 KiB = 64 MiB. |
| **t=3** | Time cost: number of passes, not seconds. |
| **p=1** | Parallelism/lanes of the hash computation. |
| **salt** | Random data unique to that hash creation. |
| **digest** | Cryptographic output used to check candidate passwords. |

Some older Argon2 data may use **v=16** (0x10). Never simply replace the string `v=16` with `v=19` and treat it as upgraded: the two versions compute differently, so you must **verify with the exact legacy version** if supported by the library/policy, then rehash the **newly entered password** under the current version.

Changing `m`, `t`, or `p` may **not require incrementing the application's `format_version`**. For instance, these two hashes:

~~~text
$argon2id$v=19$m=19456,t=2,p=1$...$...
$argon2id$v=19$m=65536,t=3,p=1$...$...
~~~

both belong to Argon2id v=19; they differ only in cost parameters and salt/digest. During verification, the library extracts the **stored m/t/p** from the old hash string. When needed, the application creates a new hash with current parameters and a fresh salt after the password verifies successfully.

### High-level library example

~~~python
from argon2 import PasswordHasher, Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

password = "Mat khau minh hoa du dai 2026!"
encoded = hasher.hash(password)
assert encoded.startswith("$argon2id$v=19$")
assert hasher.verify(encoded, password)
~~~

The **argon2-cffi** library generates salts automatically, embeds parameters alongside the digest, and provides the verify API. The password in the example is a mock value. Never concatenate password and salt and run SHA-256; SHA-256 is a fast hash, not a dedicated high-cost password hashing function.

## 4. Versioning in bcrypt, scrypt, and PBKDF2

There is no single mandatory version-packaging convention across all algorithms.

| Algorithm | Common identifier | Metadata required for verification |
| --- | --- | --- |
| **Argon2id** | PHC string starting with algorithm name. | Algorithm version, m, t, p, salt, digest. |
| **bcrypt** | Prefixes such as `$2a$`, `$2b$`, `$2y$` depending on the system. | bcrypt variant, cost, salt, hash. |
| **scrypt** | May be a library self-describing string or separate columns. | N, r, p, salt, digest length, encoding. |
| **PBKDF2-HMAC** | Usually a framework/application-defined format. | PRF (e.g., HMAC-SHA256), iterations, salt, digest. |

For bcrypt, `$2b$12$...` has `$2b$` denoting the variant and **12** denoting the cost; 12 is not a version. Do not rewrite bcrypt variant prefixes via string replacement without proving compatibility. Many older bcrypt implementations process only the **first 72 bytes** of a password: this matters especially when supporting long passphrases or Unicode.

For scrypt/PBKDF2, the algorithm name and iteration count cannot be safely inferred from digest length alone. A 32-byte value can be produced by many algorithms. When a legacy system uses a custom format, inventory the exact parameters and encoding before writing a compatible verifier.

Example of a custom legacy object:

~~~json
{
  "format_version": 1,
  "scheme": "pbkdf2_sha256",
  "iterations": 200000,
  "salt_b64": "<base64-salt>",
  "digest_b64": "<base64-digest>"
}
~~~

The `200000` iterations here are **hypothetical legacy record metadata**, not a recommendation for creating new PBKDF2 hashes. Never replace an old record's iterations with the current configuration before verifying.

## 5. Designing a database with an explicit format version

When two hash generations coexist, an illustrative schema:

~~~text
users
  id
  password_format_version      # 1 = multi-column PBKDF2, 2 = Argon2id PHC
  password_scheme              # pbkdf2_sha256 | argon2id
  password_hash                # legacy digest or PHC
  legacy_salt_b64              # nullable, format 1 only
  legacy_iterations            # nullable, format 1 only
  password_revision            # manages concurrent updates
  password_changed_at
~~~

For Argon2id, **a single PHC string already contains salt and cost**, so extra salt/memory_cost columns are not strictly required for verification. If an application stores parameters outside PHC for reporting, define a **single source of truth** and reject inconsistent records.

Key constraints:

1. The combination **format_version=2 + scheme=argon2id** must pair with a valid Argon2id PHC string. If the inner value starts with a bcrypt prefix, do not try bcrypt to “rescue” the data.
2. **Format 1** must carry verified salt, iterations, and digest fields; missing metadata must never be filled in with a default salt or iteration count.
3. **Pepper version**, if present, is a separate field routing to a secret inside a secret manager/HSM. Never store the pepper itself next to the password hash.
4. If the system previously trimmed passwords, converted encodings, or normalized Unicode, the **legacy rule** must also be explicitly preserved during verification; changing formats does not authorize altering password semantics.
5. The server controls metadata and write access; **clients must never specify the algorithm/version** to dictate how verification runs.

## 6. Version-aware verification: read accurately, never auto-downgrade

A multi-version verifier must select the algorithm from the **trusted server-side record** rather than guessing from the password or trying every option until one matches.

~~~mermaid
flowchart TD
    A["Login request"] --> B["Rate limit + input bounds"]
    B --> C["Load format_version + scheme record"]
    C --> D{"Are version and scheme valid?"}
    D -- "format 1 PBKDF2" --> E["Read legacy salt + iterations"]
    D -- "format 2 Argon2id" --> F["Check PHC and m/t/p bounds"]
    D -- "Unsupported" --> X["Fail closed; recover/reset"]
    E --> G["Verify with PBKDF2-HMAC using exact metadata"]
    F --> H["Argon2id library verify"]
    G --> I{"Password matches?"}
    H --> I
    I -- "No" --> J["Generic error; no rehash"]
    I -- "Yes" --> K["Check MFA/policies"]
    K --> L{"Scheme/cost meets policy?"}
    L -- "No" --> M["Rehash entered password, new salt"]
    M --> N["Atomic update via CAS"]
    L -- "Yes" --> O["Establish secure session"]
    N --> O
~~~

**Fail-closed principle:** upon encountering an unknown version, missing salt, unsupported scheme, or corrupted hash, never skip the password check, never fall back to plain SHA-1 comparison, and never try all algorithms sequentially. Return a generic authentication failure externally, alert on metadata errors in operational channels, and route legitimate accounts through recovery when needed.

**Resource controls:** Self-describing formats can embed cost parameters. If `m/t/p` or iterations are huge, an unchecked verifier can consume severe CPU/RAM. Validate record length, character format, version, and **cost limits for each supported version** before expensive hashing. Never blindly trust corrupted hash metadata or values planted by an attacker with DB write access.

## 7. Python example: reading two versions and preparing upgrades

The following example illustrates a system that has **precisely verified** that format 1 stores PBKDF2-HMAC-SHA256 with UTF-8 and a specific iteration range; format 2 stores Argon2id PHC strings. The legacy range in the code is an **example compatibility range**, not a production recommendation. When applying to a real database, adjust to your vetted inventory, test vectors, and operational limits.

~~~bash
pip install argon2-cffi
~~~

~~~python
import base64
import binascii
import hashlib
import hmac
import re
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


@dataclass(frozen=True)
class PasswordRecord:
    format_version: int
    scheme: str
    hash_value: str
    legacy_salt_b64: str | None = None
    legacy_iterations: int | None = None


class UnsupportedPasswordRecord(Exception):
    """Corrupted record or outside permitted versions."""


argon = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def create_current_record(password: str) -> PasswordRecord:
    return PasswordRecord(
        format_version=2,
        scheme="argon2id",
        hash_value=argon.hash(password),
    )


def strict_b64(value: str, max_chars: int) -> bytes:
    if not isinstance(value, str) or len(value) > max_chars:
        raise UnsupportedPasswordRecord("Invalid encoded field")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise UnsupportedPasswordRecord("Invalid Base64") from exc


def verify_legacy_pbkdf2(password: str, rec: PasswordRecord) -> bool:
    rounds = rec.legacy_iterations
    # Surveyed legacy data for this example; never use to create new hashes.
    if type(rounds) is not int or not 50_000 <= rounds <= 1_000_000:
        raise UnsupportedPasswordRecord("Unsupported legacy iterations")

    salt = strict_b64(rec.legacy_salt_b64, max_chars=64)
    expected = strict_b64(rec.hash_value, max_chars=64)
    if not (16 <= len(salt) <= 32 and len(expected) == 32):
        raise UnsupportedPasswordRecord("Invalid salt/digest length")

    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, rounds, dklen=32
    )
    return hmac.compare_digest(actual, expected)


def validate_supported_argon2id_phc(encoded: str) -> None:
    if not isinstance(encoded, str) or len(encoded) > 512:
        raise UnsupportedPasswordRecord("Invalid PHC size/type")

    # Standard PHC format produced by the library in this lesson.
    # Production parsers should be provided by a trusted crypto library.
    match = re.fullmatch(
        r"[$]argon2id[$]v=19[$]m=([1-9][0-9]*),"
        r"t=([1-9][0-9]*),p=([1-9][0-9]*)"
        r"[$]([A-Za-z0-9+/]+)[$]([A-Za-z0-9+/]+)",
        encoded,
    )
    if match is None:
        raise UnsupportedPasswordRecord("Unsupported Argon2id PHC")

    m, t, p = (int(match.group(i)) for i in (1, 2, 3))
    # Bounds for DEMO environment, not a universal rule.
    if not (8192 <= m <= 131072 and 1 <= t <= 8 and 1 <= p <= 4):
        raise UnsupportedPasswordRecord("Argon2id cost outside limits")


def verify_and_prepare_upgrade(
    password: str, rec: PasswordRecord
) -> tuple[bool, PasswordRecord | None]:
    if rec.format_version == 1 and rec.scheme == "pbkdf2_sha256":
        if not verify_legacy_pbkdf2(password, rec):
            return False, None
        return True, create_current_record(password)

    if rec.format_version == 2 and rec.scheme == "argon2id":
        if rec.legacy_salt_b64 is not None or rec.legacy_iterations is not None:
            raise UnsupportedPasswordRecord("Inconsistent Argon2id fields")
        validate_supported_argon2id_phc(rec.hash_value)

        try:
            argon.verify(rec.hash_value, password)
        except VerifyMismatchError:
            return False, None
        except (InvalidHashError, VerificationError) as exc:
            raise UnsupportedPasswordRecord("Invalid Argon2id hash") from exc

        if argon.check_needs_rehash(rec.hash_value):
            return True, create_current_record(password)
        return True, None

    raise UnsupportedPasswordRecord("Unknown format version/scheme")
~~~

Key points to note:

- **V1**: the server reads the **stored** iterations and salt to verify. When valid, it builds a **format 2** record from the newly entered password.
- **V2**: validates Argon2id v=19 PHC and `m/t/p` bounds; the library verifies using the embedded salt/cost. If current policy requires stronger parameters, it uses **check_needs_rehash** to create a new hash.
- **Argon2id v=19** and **format_version=2** have completely different meanings.
- The cost acceptance ranges here are **illustrative bounds for one system**, not a substitute for an organization's security baseline. If Argon2id v=16 data or out-of-range costs are discovered, use a tested dedicated handler or recovery workflow; **never silently rewrite the version**.
- The code does not connect to a DB or issue sessions. In practice, enforce rate limiting, concurrent hash limits, input length checks, MFA where appropriate, pepper management if applicable, and error handling that conceals user status.

### Testing versions and wrong passwords

~~~python
record_v2 = create_current_record("Passphrase minh hoa du dai 2026")
assert record_v2.format_version == 2
assert record_v2.scheme == "argon2id"
assert record_v2.hash_value.startswith("$argon2id$v=19$")

ok, next_record = verify_and_prepare_upgrade(
    "Passphrase minh hoa du dai 2026", record_v2
)
assert ok and next_record is None

bad, next_record = verify_and_prepare_upgrade(
    "Mat khau khong dung", record_v2
)
assert not bad and next_record is None

try:
    verify_and_prepare_upgrade(
        "Bat ky", PasswordRecord(99, "argon2id", record_v2.hash_value)
    )
except UnsupportedPasswordRecord:
    pass
else:
    raise AssertionError("Unsupported version was accepted")
~~~

This is a runnable learning example, **not a complete application test suite**. For format 1, add test vectors modeled after the verified legacy system to avoid mismatches in encoding, salt, PRF, or iteration counts.

## 8. Atomic version updates via compare-and-swap

While one login is rehashing a PBKDF2 password to Argon2id, the user might simultaneously change or reset their password on another device. Updating solely by user ID could overwrite the most recent change with a hash derived from the old record.

For schemas with **password_revision**, use a conditional update:

~~~sql
UPDATE users
SET password_format_version = :new_format_version,
    password_scheme = :new_scheme,
    password_hash = :new_hash,
    legacy_salt_b64 = NULL,
    legacy_iterations = NULL,
    password_revision = password_revision + 1
WHERE id = :user_id
  AND password_format_version = :old_format_version
  AND password_scheme = :old_scheme
  AND password_hash = :old_hash
  AND password_revision = :old_revision;
~~~

Increment **password_revision** on every password or hash change. If zero rows are updated, another request already upgraded or reset the password. Never overwrite unconditionally, and never issue a session based on superseded password state without re-evaluating authentication policy.

Never log original passwords, hash strings, or peppers to debug migration failures. Track progress with error codes and aggregate counts: records per format, successful rehashes, CAS conflicts, format errors, latency, and resource usage.

## 9. Rollout, rollback, and retiring old versions

In multi-instance systems, older software versions may not understand a new hash format. Therefore, rollouts must follow **read first, write later**:

| Phase | Read capability | Write format | Objective |
| --- | --- | --- | --- |
| **Prepare** | Format 1. | Format 1. | Inventory data and confirm exact legacy verifiers. |
| **Expand** | Format 1 + 2. | Temporarily format 1. | All instances/password-change APIs can read Argon2id PHC. |
| **Switch writes** | Format 1 + 2. | Format 2 only. | Stop creating legacy hashes; enable rehash upon successful verification. |
| **Gradual migration** | Both formats with a time limit. | Format 2 only. | Monitor remaining legacy hashes and Argon2id resource cost. |
| **Retire legacy** | Format 2 only; format 1 routes to reset flow. | Format 2 only. | Remove old verifiers/secrets once no legitimate dependency remains. |

**Rollbacks must remain compatible with already-written data.** Once format 2 records exist, you cannot roll back to an application build that understands only format 1 and expect new accounts to log in. You may pause automatic rehashing during an incident, while keeping Argon2id verification active.

For dormant accounts that never log in, automatic rehashing never triggers because the server lacks the original password. Set a retirement deadline for legacy support and provide an identity-verified password reset flow. **Never** convert PBKDF2 records to Argon2id by re-hashing the PBKDF2 digest and pretending it is a hash of the original password.

### Pepper rotation is a separate version

For example, a record can simultaneously carry format 2, Argon2id v=19, and `pepper_version=1`. Rotating the pepper to v2 **does not necessarily change the format**, yet with HMAC pre-hashing, it typically still requires verifying the real password and rehashing. Editing `pepper_version` alone in the database does not create a hash matching the new pepper. The pepper value itself must be managed in a secret manager/HSM, separate from the password hash table.

## 10. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing Argon2id `v=19` with `format_version=19`. | Selects wrong schema and parser. | Separate algorithm version from application version. |
| Mistaking `t=3` or bcrypt `cost=12` for a version. | Misunderstands difficulty tuning. | Cost is an algorithm parameter, not a schema version. |
| Replacing Argon2 `v=16` prefix with `v=19`. | Hash is not recomputed and may fail verification. | Verify with the supported version, then rehash from the right password. |
| Forcing all old hashes to verify with the new cost. | Valid passwords get rejected. | Read cost/salt from the old record. |
| Letting clients choose the hash algorithm for verification. | Algorithm downgrade risk. | Server routes from controlled metadata. |
| Trying bcrypt/PBKDF2/SHA-1 sequentially until one matches. | Non-deterministic behavior, hard to audit. | Allowlist exact version + scheme pairs. |
| Reading unbounded `m/t/p` or iterations. | Can be forced to over-allocate RAM/CPU. | Enforce size and budget checks before verifying. |
| External metadata contradicts PHC. | Parser may misinterpret and mask data corruption. | Single source of truth and validate consistent pairs. |
| Rolling back to an instance supporting only legacy. | New-format accounts cannot log in. | Ship new-format reading before writing. |
| Updating hash by user ID alone. | Can overwrite concurrent password resets. | Use CAS with `password_revision` and old hash/schema. |

## 11. Self-check scenario

A system holds three accounts:

~~~text
A: format 1, PBKDF2-HMAC-SHA256 with legacy iterations
B: format 2, Argon2id v=19 but low m/t
C: format 2, Argon2id v=19 with current m/t
~~~

**A** must be verified using the stored PBKDF2 schema and iterations. If valid, generate a new Argon2id hash with a fresh salt and update to format 2 via CAS.

**B** must be verified using the `m/t` **inside the old PHC string**; if valid and current policy requires stronger parameters, generate a new PHC string with the new `m/t`. **Format version remains 2** because the packaging did not change.

**C** is verified with Argon2id and needs no rehash if it meets policy. Login count is not a reason to increment the format version.

### Design checklist

1. Define each `format_version` and supported scheme combination explicitly.
2. Separate schema version, algorithm version, cost, pepper key, and record revision.
3. New hashes use a dedicated password hashing algorithm with a unique random salt.
4. Verifier reads exact legacy metadata, applies an allowlist, and fails closed on unsupported versions.
5. Bound record size, `m/t/p` or iterations, and concurrent hash operations.
6. Test legacy formats, PHC v=19, corrupted hashes, missing salts, abnormally high costs, and wrong passwords.
7. Every instance can read the new format before enabling writes; rollbacks can still read newly created hashes.
8. Rehash only from a **verified password**, using a new salt and CAS updates.
9. Maintain TLS, rate limiting, MFA where appropriate, session protection, and secret-free logs.
10. Set a legacy deprecation deadline and a reset flow for inactive accounts.

**Key takeaway:** A format version is a **data-reading contract** enabling a system to verify hashes from every era accurately. It is not an algorithm name, cost, or strength score. Storing complete self-describing metadata, bounding resources, routing to the right verifier, and upgrading hashes after valid logins let a system strengthen offline-guessing resistance while keeping existing users able to sign in.

**References:** [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [RFC 7914 — scrypt](https://www.rfc-editor.org/rfc/rfc7914), and [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Check library versions and current security policies before production use.
