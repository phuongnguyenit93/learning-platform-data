# Column Type and Length: Designing Database Columns to Store Password Verifiers Safely

When designing an account table, a seemingly minor choice—`password_hash VARCHAR(60)` or `password_hash TEXT`—can determine whether the system **can verify passwords after an algorithm upgrade**. A column created in the bcrypt era might only have room for a 60-character hash string, whereas after migrating to Argon2id, new records are typically longer. If the driver, ORM, migration, or database truncates the string, users may be unable to log in; if the application silently retries with a weak algorithm, a data bug can become a security vulnerability.

In a password hashing system, what belongs in the database is a **password verifier**: the output of a dedicated algorithm such as **Argon2id, bcrypt, scrypt, or PBKDF2**, along with its salt, computational cost, and required metadata. This is **not a plaintext password**, nor is it ciphertext that can be decrypted to recover the password. Layers of **rate limiting, MFA, reset flow protection, and session control** remain necessary even after the column design is right.

The article **"Column Type and Length"** in the **Database** chapter focuses on choosing data types, size limits, collations, encodings, constraints, indexes, and schema migrations to store verifiers reliably over the long term. The goal is both **not corrupting hashes** and **preventing malformed data or malicious parameters from consuming unbounded CPU/RAM**, while preserving the ability to upgrade work factors and algorithms.

## 1. What Exactly Must the Column Store?

Before picking `VARCHAR` or `TEXT`, define the **data contract** between the hashing library and the database layer.

| Data | Should It Be Stored in the Verifier Column? | Why |
| --- | --- | --- |
| Plaintext user password | **No** | Can be read directly if the DB/backup is exposed |
| Direct SHA-256 of password | **No for new designs** | Too fast for offline guessing, not an appropriate password KDF |
| Argon2id digest only without salt/cost | **Not recommended** | Difficult or impossible to verify/upgrade if metadata is missing |
| PHC-style encoded Argon2id verifier | **Yes, usually preferred** | Self-describes algorithm, salt, cost, and digest |
| Encoded bcrypt verifier | **Yes if supporting bcrypt** | Format typically contains variant, cost, salt, and result |
| Versioned scrypt/PBKDF2 record with salt, cost, and digest | **Yes** | Needs an explicit format since low-level APIs do not provide a universal string format |
| Pepper or secret HMAC key | **Do not store next to verifier** | Pepper must be separated from the DB and managed in a secret manager/HSM |
| MFA codes, reset tokens, refresh tokens | **Do not cram into verifier column** | These secrets have independent purposes and lifecycles |

An **encoded verifier** is a string readable by an approved library or wrapper; the application passes that string into `verify(stored, candidate)`. **Do not compare candidate passwords against the column via SQL**, and do not recompute a hash with a new salt and compare with `=`.

### One Self-Describing Column or Multiple Metadata Columns?

There are two valid approaches:

- **One encoded verifier column**: stores the entire PHC string or library-standardized format; usually easiest with high-level APIs and convenient during rehash.
- **Multiple explicitly versioned columns**: store `algorithm`, `salt`, `cost`, `digest`, `encoding_version` separately if the system uses low-level primitives or integration constraints. Atomic updates must be guaranteed so metadata from two different hashes are never mixed.

For new systems using Argon2id, **prefer a single self-describing encoded verifier**, paired with a `credential_version` field to manage concurrent updates. With mixed legacy data, an additional `scheme` or dedicated version field may be needed to route the verification function.

## 2. Lengths of Different Password Verifier Types

There is no single fixed length across all algorithms.

| Algorithm/Format | Common Size | Why Can It Vary? |
| --- | --- | --- |
| **bcrypt encoded hash** | Typically **60 ASCII characters** for many standard variants | Library format/version; wrappers or extra metadata may differ |
| **Argon2id PHC string** | E.g., **97 ASCII characters** with 16-byte salt, 32-byte digest, `m=65536,t=3,p=1` | Salt/digest length, digit count of cost/version, encoding style |
| **scrypt** | **No single universal encoded length** across libraries | Some implementations return raw bytes, others use custom/PHC-like wrappers |
| **PBKDF2** | **No single universal encoded length** | PRF, iterations, salt length, dkLen, base64/hex, and framework format |
| **Legacy/wrapper data** | Can be significantly larger | Scheme prefix, key ID, pepper version, JSON/envelope, or other metadata |

Example structure of an Argon2id PHC string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

This is only a **format template**; strings inside angle brackets are placeholders, not valid hash records.

If a **16-byte** salt is represented in **unpadded** Base64, it takes **22 characters**. A **32-byte** digest takes **43 characters**. With the prefix and cost digits above, the illustrative total length is **97 characters**. However, changing salt/digest lengths or increasing parameter digit counts alters the total length.

**A 60-character bcrypt string is not a reason to choose `VARCHAR(60)` for the entire password hashing system.** Doing so hard-couples the schema to one current format and creates risk during migration.

### Why Store Cost, Salt, and Algorithm Together?

During registration, for example:

\[
V=\operatorname{Argon2id}(P,\mathrm{salt},m,t,p).
\]

At login, the library must compute using the **salt and parameters that produced `V`**, not new default `m/t/p` values. If the database keeps only the digest and loses salt/cost, future parameter changes can make older accounts unverifiable.

Salt **does not need to be hidden**; it must be random, independent per verifier, and stored consistently. Pepper (if used) is a separate secret, not stored in the same row as a value readable by database users.

## 3. Character Length Differs from Byte Length

The notion of "length" can refer to:

- **Character count** as defined by the database or language.
- **Byte count** stored in the actual encoding.
- **Maximum capacity of a column type**, which may be measured in bytes, code units, or characters depending on the DBMS.
- **Total row size**, including metadata and storage overhead.

| Example | Character Length | UTF-8 Byte Length |
| --- | ---: | ---: |
| `argon2id` | 8 | 8 |
| `$2b$12$...` with all ASCII | Equal to character count | Equal to character count |
| `mật khẩu` | 8 Unicode characters by codepoint count | More than 8 bytes |
| Emoji or non-ASCII characters | Depends on string/grapheme | Can be 4 bytes per UTF-8 Unicode codepoint |

PHC and bcrypt encoded hashes use the **ASCII character set**, so in standard formats **one character equals one byte**. Password **inputs**, however, can contain Unicode and span many bytes; **do not apply the same byte limit to password input and verifier output**.

### Comparison of How Databases Interpret Column Types

| Database | Common Types | Key Points to Remember |
| --- | --- | --- |
| **PostgreSQL** | `VARCHAR(n)`, `TEXT`, `BYTEA` | `VARCHAR(n)` limits character count; `TEXT` has no fixed `n`; `octet_length()` measures bytes |
| **MySQL/MariaDB** | `VARCHAR(n)`, `TEXT`, `VARBINARY(n)` | `VARCHAR(n)` counts characters per charset while row byte limits still exist; `VARBINARY(n)` counts bytes |
| **SQLite** | `TEXT`, `BLOB`, declared `VARCHAR(n)` | In regular tables, `VARCHAR(n)` **does not enforce** the `n` limit; requires `CHECK` or validation |
| **SQL Server** | `VARCHAR(n)`, `NVARCHAR(n)`, `VARBINARY(n)` | Limit units vary by type/encoding; `NVARCHAR(n)` relates to UTF-16 code units |

**Schema design must be based on the rules of the actual database**, rather than assuming `VARCHAR(255)` has the same byte limit and collation everywhere.

## 4. Choosing TEXT, VARCHAR, or VARBINARY?

No single type is optimal for every environment. Ask: is the verifier stored as a **formatted ASCII string** or **raw binary bytes**?

| Option | Suitable When | Advantages | Notes |
| --- | --- | --- | --- |
| **TEXT + CHECK byte length** | PostgreSQL, storing encoded PHC/bcrypt/PBKDF2 | Flexible for algorithm upgrades; not locked to 60/255 chars | Needs validation/size cap and data controls |
| **Checked VARCHAR(512/1024)** | System uses defined, size-bounded formats | Schema communicates limit; easy ORM integration | `n` may be characters; must check collation and migrations |
| **VARBINARY(512/1024)** | Wanting to store **ASCII-encoded bytes** or binary records with byte-exact comparison | Unaffected by collation; byte-measured limit | Driver/ORM must encode/decode consistently, avoiding invalid binary data |
| **Fixed BINARY(n)** | Truly fixed-length binary records | Fixed-width column | Can pad, incompatible with variable-length PHC; **usually unsuitable** |
| **Raw digest only in fixed column** | System designed with separate metadata and format tests | Saves minor storage | Must not lose salt/cost/version; increases complexity |

**Design recommendation:** store the **intact encoded verifier** from the library; on PostgreSQL, `TEXT` with `CHECK octet_length` can be used, and on MySQL, `VARBINARY` for byte-exact comparisons or `VARCHAR` with an evaluated collation. Example sizes like **512 or 1024 bytes** are **operational limits to consider**, not mandatory standards or guarantees for all future formats.

### Why Not Just Choose Unbounded TEXT?

`TEXT` prevents truncating valid hashes, but it does not mean the application should accept a multi-megabyte record and pass it straight into a KDF library. An abnormal verifier can cause the parser to consume excessive resources or carry parameters tampered to huge costs.

Therefore, **column length**, **application data size limits**, and **pre-KDF cost/format allowlists** are three distinct layers:

1. The column stores every approved format accurately.
2. The read/write layer rejects wrong types, invalid encodings, and oversized records.
3. The verify layer only executes algorithms, versions, salt/digest lengths, and work factors within policy.

Do not pick an unbounded column and treat it as a substitute for security checks.

## 5. PostgreSQL Example: TEXT with Byte-Length Constraint

Example of a dedicated credential table for accounts with **local passwords**. SSO/passwordless accounts can **have no row** in this table; there is no need to synthesize an empty hash to fill the column.

```sql
-- PostgreSQL: illustrative schema, assuming accounts(id) uses UUID.
CREATE TABLE local_password_credentials (
    account_id UUID PRIMARY KEY REFERENCES accounts(id),
    password_verifier TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1
        CHECK (credential_version >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT password_verifier_octets CHECK (
        octet_length(password_verifier) BETWEEN 1 AND 1024
    )
);
```

**Meaning:**

- `TEXT` allows formats to evolve without relying on `VARCHAR(60)`.
- `octet_length()` enforces an **actual byte limit**, not just character count.
- `NOT NULL` and the lower bound prevent blank records in a password-credential-only table.
- `credential_version` supports CAS during password change/reset or post-login rehash.
- `account_id` is the lookup key; **do not index the password verifier itself just for login**.

When changing cost or algorithm, the application generates a new encoded verifier from a **verified password or a new password during reset**, then updates the column and version together inside an appropriate transaction.

### Does TEXT Force the DB to Store Every Hash Out-of-Line?

Do not jump to conclusions from the type name `TEXT` alone. PostgreSQL uses storage, compression, and TOAST mechanisms based on row size and column attributes; for short verifiers, using `TEXT` does not mean every value is pushed out-of-line. **Measure schema performance on real workloads**, rather than picking `CHAR(60)` to optimize on an unverified assumption.

### Should `password_verifier` Be Indexed?

Usually **no**. Login looks up the account by a **stable normalized identifier** (e.g., username/email key in the account table), fetches the verifier, and runs the KDF at the application tier. An index over the entire hash string increases footprint and does not help check password correctness.

If legacy verifiers need to be counted for reporting, use metadata like `scheme`/`policy_version` or run authorized aggregate scans; do not pull raw hashes into an analytics system just for statistics.

## 6. MySQL Example: Trade-Offs Between VARCHAR and VARBINARY

MySQL often defaults to **case-insensitive or accent-insensitive** collations for text strings. Meanwhile, characters in Base64/PHC/bcrypt digests are **strictly byte- and case-sensitive**.

If a verifier is used in a SQL string comparison condition (such as a CAS operation) and the column has a case-insensitive collation, two **byte-different** strings can be treated as equal. This can cause verifier comparison constraints to behave unexpectedly.

### Option A: VARBINARY for Encoded Verifiers

```sql
-- MySQL/InnoDB: BIGINT account_id example matching existing schemas.
-- Application converts ASCII encoded verifier to bytes before writing
-- and decodes strict ASCII on read before passing to the password KDF API.
CREATE TABLE local_password_credentials (
    account_id BIGINT UNSIGNED NOT NULL,
    password_verifier VARBINARY(1024) NOT NULL,
    credential_version BIGINT UNSIGNED NOT NULL DEFAULT 1,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (account_id)
) ENGINE=InnoDB;
```

Advantages of `VARBINARY`:

- Preserves **byte-exactness**; text collations do not apply.
- The `1024` limit is explicitly in **bytes**.
- Works cleanly for PHC/bcrypt/PBKDF2 records after validated ASCII encoding by the app.

Drawbacks: ORMs/drivers may return `bytes` instead of `str`. You must **strictly decode ASCII**; never use `decode(errors="ignore")` or alter the hash string via Unicode normalization. Also verify that SQL strict mode is enabled and overflows raise errors instead of silently truncating data.

### Option B: VARCHAR with Carefully Evaluated Charset/Collation

```sql
-- MySQL: text option if app/driver wants to store ASCII strings.
-- Choose charset/collation after checking compatibility.
CREATE TABLE local_password_credentials_text (
    account_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    password_verifier VARCHAR(1024)
        CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    credential_version BIGINT UNSIGNED NOT NULL DEFAULT 1
) ENGINE=InnoDB;
```

`ascii_bin` distinguishes letter cases under binary collation of the ASCII charset, but **not every string comparison rule can be equated with pure byte comparison**, particularly padding/trailing-space behavior depending on collation/version. If the system needs CAS based on the verifier string itself, **`VARBINARY` or `credential_version`** can avoid relying on text collations.

**Do not change the entire database's collation just to fix one verifier column** if doing so affects emails, usernames, searches, or unique indexes on other fields. Choose the type/collation for **this specific column** based on exactness and test on the actual MySQL/MariaDB version.

## 7. SQLite and Flexible Type Systems

In SQLite, declaring `VARCHAR(60)` in a standard table **does not mean values longer than 60 characters are automatically rejected**. SQLite uses type affinity, and declared lengths on `VARCHAR(n)` are not enforced like in many other systems.

One option is using `TEXT` paired with type and byte-length checks:

```sql
-- SQLite: demo schema; adapt syntax to actual version.
CREATE TABLE local_password_credentials (
    account_id INTEGER PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    credential_version INTEGER NOT NULL DEFAULT 1,
    CHECK (typeof(password_verifier) = 'text'),
    CHECK (length(CAST(password_verifier AS BLOB)) BETWEEN 1 AND 1024),
    CHECK (credential_version >= 1)
);
```

Because encoded verifiers are expected to be **ASCII**, byte length and character count should match. Even so, the application should check `encode("ascii")`; a byte-length constraint alone does not confirm a string is valid PHC/bcrypt.

If using SQLite **STRICT tables** on supported versions, stricter type enforcement is gained, though length limits and separate validation are still needed. Never assume SQLite behavior matches PostgreSQL/MySQL across options.

## 8. Collation and Case Sensitivity: A Subtle Hazard

A password verifier is **exact encoded data**, not natural-language text for fuzzy matching.

Suppose two Base64 digests differ only in letter case:

```text
...$aBcD12xy
...$AbCd12xy
```

They are **byte-different** and represent distinct cryptographic outputs. A case-insensitive collation can evaluate them as equal in a SQL comparison, depending on the DB and configuration.

### Operational Impact

1. **Never use `WHERE password_verifier = :candidate` to verify a password**; always read the verifier and invoke the password KDF verify function.
2. **When performing CAS using an old verifier**, the column/expression must use exact comparison, or prefer CAS on a consistently incremented `credential_version`.
3. **Never lowercase, normalize, trim, or "canonicalize" an encoded verifier**.
4. **Never build full-text search indexes** over password verifiers.
5. **Never pick a hash collation based on email collation**; the two data types serve completely different purposes.

PostgreSQL `TEXT` under standard comparisons behaves differently from MySQL and can be influenced by specific collation choices. **Never assert that all text comparisons across all DBs are byte-exact.** If CAS or filters depend on hash values, verify behavior under the schema's real collation.

### Why Prefer Version-Based CAS?

When a rehash runs concurrently with a password change/reset, `credential_version` detects that the record changed without relying on comparing the entire verifier string:

```sql
-- Pseudocode: all credential write paths must increment the version.
UPDATE local_password_credentials
SET password_verifier = :new_encoded_verifier,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :version_observed_during_verify;
```

If **0 rows** are updated, do not force an overwrite: the password may have been changed on another device. After verifying an old password, **do not issue a session based on a stale record** if the account was reset in the meantime.

## 9. Self-Describing Records and Additional Metadata

An Argon2id encoded verifier typically includes algorithm, version, salt, cost, and digest. Still, out-of-band metadata may be helpful to coordinate migrations:

| Field | When Useful | What to Avoid |
| --- | --- | --- |
| `password_verifier` | Always needed for local passwords | Never alter content with string/SQL tricks |
| `credential_version` | Rehash-on-login, concurrent change/reset | Never omit version increment on any write path |
| `scheme` | Database holds mixed legacy PBKDF2/bcrypt/Argon2id formats | Never let scheme label contradict actual verifier |
| `policy_version` | Tracking Unicode normalization, cost, and rollouts | Never treat the label as security proof without verifying the hash |
| `pepper_key_id` | Controlled rotation when pepper is used | **Never store pepper secret** in DB |
| `updated_at` | Tracking changes and auditing | Never use timestamp instead of CAS version when atomicity is needed |
| `needs_reset` / dedicated state | Flagging accounts requiring safe recovery | Never open an authentication bypass path |

Avoid adding extra columns merely to **duplicate salt** or cost already inside PHC, unless the system truly needs them and enforces a **single source of truth**. Duplicated metadata easily drifts after migrations or manual edits.

### One Table or Multiple Tables?

For applications supporting both SSO/passwordless and local passwords, separating a **local credentials table** from the accounts table clarifies `NOT NULL` policies. If using a single `users` table, `password_verifier NULL` can mean "account has no local password," which is completely different from an empty string or a corrupted hash. Login logic must distinguish clearly:

- `NULL`: no local credential, by account design.
- Empty string: usually **corrupted data** and must not be treated as a valid hash.
- Well-formed encoded string: eligible for verification against an allowlist.
- Unrecognized format: handle as `AUTH_UNAVAILABLE` or recovery, not by defaulting to wrong password.

**Do not convert SSO accounts to empty passwords** just to satisfy a schema.

## 10. Measure Length from the Real Library, Not Guesswork

A test suite should generate **sample verifiers using the exact library version and planned production parameters**, then measure actual **ASCII byte** counts.

Python example using `argon2-cffi`:

```python
from argon2 import PasswordHasher, Type


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: illustrative profile only
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

password = "Test passphrase, never used on real accounts"
encoded_verifier = hasher.hash(password)

encoded_bytes = encoded_verifier.encode("ascii", errors="strict")

assert encoded_verifier.startswith("$argon2id$")
assert hasher.verify(encoded_verifier, password)
assert len(encoded_bytes) <= 1024

# With PHC v=19, m=65536,t=3,p=1, salt=16, digest=32
# output is typically 97 ASCII bytes; measure on every build.
print({
    "format": "argon2id",
    "verifier_length_bytes": len(encoded_bytes),
    "maximum_column_bytes": 1024,
})

# Print only aggregate verifier LENGTH, never print real user
# passwords/hashes into logs or metrics.
```

**Length 97 belongs to the profile above**, not an immutable security constant. If the library changes salt length, digest length, format, or version, **tests must catch the difference** so developers review the schema before writing to production.

### Unpadded Base64 Formula

For an `n`-byte binary sequence, the number of **unpadded** Base64 characters is:

\[
\left\lceil \frac{4n}{3}\right\rceil.
\]

Thus a 16-byte salt needs 22 characters and a 32-byte digest needs 43 characters. Add the prefix, delimiters, parameter digits, and other metadata to obtain the encoded verifier length.

**Do not force this formula onto bcrypt or all scrypt/PBKDF2 formats.** Bcrypt uses its own alphabet/format; PBKDF2 may use hex, padded Base64, or framework-specific formats. Use **actual output from the approved library** as the basis for length tests.

## 11. Python: Validate Encoding, Length, and Profile Before Verify

DB constraints are only **one guardrail**. When reading credentials, the application must confirm the record has the right type and an approved profile before executing a RAM/CPU-intensive KDF.

The example below **only supports** Argon2id PHC v=19 with 16-byte salt, 32-byte digest, and three evaluated parameter sets. It is not a general-purpose PHC parser and **must not be used to arbitrarily reject valid verifiers from other formats in a real system**.

```python
import re
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


MAX_VERIFIER_BYTES = 1024
ALLOWED_ARGON2_PROFILES = {
    (32768, 2, 1),     # Legacy example
    (65536, 3, 1),     # Baseline example
    (131072, 3, 1),    # Canary example already supported for reading
}

# Only a subset of PHC layouts written by this application.
ARGON2_PATTERN = re.compile(
    r"\$argon2id\$v=19\$m=([1-9][0-9]{0,7}),"
    r"t=([1-9][0-9]{0,2}),p=([1-9][0-9]{0,2})"
    r"\$[A-Za-z0-9+/]{22}\$[A-Za-z0-9+/]{43}"
)


class CheckStatus(str, Enum):
    MATCH = "password_match_pending_other_factors"
    MISMATCH = "password_mismatch"
    UNAVAILABLE = "hash_unavailable"


@dataclass(frozen=True)
class ValidatedVerifier:
    text: str
    memory_kib: int
    passes: int
    lanes: int


def validate_argon2_record(raw: str | bytes) -> ValidatedVerifier:
    if isinstance(raw, bytes):
        if not 1 <= len(raw) <= MAX_VERIFIER_BYTES:
            raise ValueError("Invalid encoded verifier byte length")
        text = raw.decode("ascii", errors="strict")
    elif isinstance(raw, str):
        encoded = raw.encode("ascii", errors="strict")
        if not 1 <= len(encoded) <= MAX_VERIFIER_BYTES:
            raise ValueError("Invalid encoded verifier byte length")
        text = raw
    else:
        raise TypeError("Unsupported verifier type")

    match = ARGON2_PATTERN.fullmatch(text)
    if match is None:
        raise ValueError("Unsupported PHC layout")

    profile = tuple(map(int, match.groups()))
    if profile not in ALLOWED_ARGON2_PROFILES:
        raise ValueError("KDF profile is not approved")

    return ValidatedVerifier(text, *profile)


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def verify_password(candidate: str, raw: str | bytes) -> CheckStatus:
    # HTTP and admission control layers must enforce input byte bounds,
    # rate limits, and concurrent KDF slots before this function.
    if not isinstance(candidate, str):
        return CheckStatus.UNAVAILABLE

    try:
        verifier = validate_argon2_record(raw)
    except (TypeError, ValueError, UnicodeError):
        return CheckStatus.UNAVAILABLE

    try:
        matched = hasher.verify(verifier.text, candidate)
    except VerifyMismatchError:
        return CheckStatus.MISMATCH
    except (InvalidHashError, VerificationError, ValueError, MemoryError):
        return CheckStatus.UNAVAILABLE

    return CheckStatus.MATCH if matched else CheckStatus.MISMATCH


# Synthetic test record.
test_password = "Mật khẩu kiểm thử có dấu"
record = hasher.hash(test_password)

assert verify_password(test_password, record) is CheckStatus.MATCH
assert verify_password("wrong password", record) is CheckStatus.MISMATCH
assert verify_password(test_password, record.encode("ascii")) is CheckStatus.MATCH

# Tampered cost parameter => must be rejected before running KDF.
tampered = record.replace("m=65536", "m=99999999")
assert verify_password(test_password, tampered) is CheckStatus.UNAVAILABLE
```

### Limitations of the Illustrative Parser

It accepts **only one format from a specific group of salt/digest/profile values**. Other PHC strings may be algorithmically valid yet outside this system's policy. For production:

- Use an evaluated library/parser that supports **existing** records in the database.
- Validate all algorithms, variants, versions, costs, and total resource bounds; do not rely solely on regex.
- Distinguish `MISMATCH` from `UNAVAILABLE`; do not count record or RAM errors as a wrong password.
- Test byte limits before parsing, and confirm canonical salt/digest encoding if required.
- Enforce a **KDF concurrency cap**: being in the allowlist does not automatically mean the server has free RAM to run it.

**Never log `raw`, `record`, or `candidate` to debug the parser.** You may log a request ID, safe error code, policy version, and aggregate cost bucket within proper access boundaries.

## 12. Truncation: Cut-Off Data Can Lock Out Users

A direct hazard is a column/schema that is too short or middleware that truncates silently:

```text
Library generates: $argon2id$v=19$m=65536,t=3,p=1$...$...
ORM accepts only:  first 60 characters
Database stores:   string missing full salt/digest or metadata
At login:          parser reports invalid/missing data
```

Once a verifier is truncated after creation:

- **The missing part cannot be "reconstructed"** from the remaining characters unless an intact protected backup copy exists.
- Retrying against a truncated hash is not valid verification.
- If legacy data is already corrupted, you may have to **restore from a valid copy** or have users **reset their passwords** through a verified flow.
- Never ignore the error, accept the password anyway, or replace it with fast SHA-256.

### Where Can Truncation Occur?

| Layer | Example Failure | How to Detect |
| --- | --- | --- |
| **Schema** | `VARCHAR(60)` while writer produces longer PHC | Pre-rollout migrations/tests |
| **ORM model** | Max length declaration differs from database | Audit models, validations, and migrations |
| **Driver/parameter binding** | Wrong charset/bytes conversion or buffer cap | Round-trip tests with real verifiers |
| **SQL mode** | Truncates or warns instead of raising an error in some configs | Enable appropriate strict mode; test oversized writes |
| **Import/ETL/CSV** | Strings with `$` or delimiters get altered | Round-trip fixtures, checksums of synthetic fixtures |
| **API serialization** | Field sliced when passed across services | Test consistent JSON/binary encoding |
| **Manual migration** | `LEFT(password_hash, 60)` to "maintain compatibility" | Forbid arbitrary string slicing of cryptographic data |

**Never allow "save succeeded but truncated."** For verifiers, the outcome must be **intact or explicit error**; never use `truncate=True` or equivalents.

## 13. Changing the Schema Without Disrupting Authentication

Suppose a system currently has:

```sql
-- PostgreSQL, legacy state in example
-- users.password_verifier VARCHAR(60)
```

To move to Argon2id, do not start by enabling the Argon2id writer and expanding the column later.

### Expand → Deploy → Write → Verify → Contract Strategy

1. **Inventory:** measure count, min/max, and length distribution of verifiers per scheme; check for invalid/truncated records.
2. **Expand schema:** widen column to `TEXT` or sufficiently large `VARCHAR`, adding byte bounds compatible with legacy records.
3. **Deploy read/verify support:** active instances and rollback builds must read both legacy bcrypt and new Argon2id.
4. **Measure round-trip:** write and read back synthetic fixtures with planned salt/cost/digest; verify **byte-exact** match.
5. **Enable new writer via canary:** registration/reset/rehash writes Argon2id; watch write errors, verify errors, and latency.
6. **Rehash-on-login:** when an old password verifies, hash it under the new profile, CAS update, and increment credential version.
7. **Evaluate rollback:** do not roll back to a binary that only reads `VARCHAR(60)`/bcrypt once new PHC records exist.
8. **Contract carefully:** remove legacy columns/formats only after planning for un-upgraded accounts and old backups.

### Example Column Expansion in PostgreSQL

```sql
-- Example column type change after evaluating locks,
-- table size, downtime, and the organization's migration process.
ALTER TABLE users
  ALTER COLUMN password_verifier TYPE TEXT;

-- CHECK constraint can be rolled out in phases if the table is large.
ALTER TABLE users
  ADD CONSTRAINT users_password_verifier_length CHECK (
    password_verifier IS NULL
    OR octet_length(password_verifier) BETWEEN 1 AND 1024
  ) NOT VALID;

-- Validate only after inspecting existing data.
ALTER TABLE users
  VALIDATE CONSTRAINT users_password_verifier_length;
```

Because `users` may include SSO accounts, the example allows `NULL`; a separate local credentials table can use `NOT NULL`. **Never run DDL migrations directly on large production tables without estimating locks, load, and rollback plans.** Even though altering `VARCHAR` to `TEXT` in PostgreSQL can often avoid rewriting the whole table in certain cases, locks and operational impact must still be verified.

### MySQL When Switching from VARCHAR to VARBINARY

Switching text to binary requires checking **actual bytes**:

- Are all existing encoded verifiers strictly ASCII?
- Will drivers consistently send and receive `bytes` under the new contract?
- Did previous charset/collation settings ever alter data?
- Does a large table require online schema change or a maintenance window?
- If older instances are running concurrently, can they read the new column type?

**Do not assume `ALTER TABLE ... VARBINARY` automatically fixes past collation bugs or already-truncated data.** Test with fixtures and read back full bytes.

## 14. Measuring Existing Data Before Schema Migration

Investigating verifier lengths can use **aggregate** queries without exporting individual hashes.

PostgreSQL:

```sql
-- Aggregate statistics only, do not SELECT full verifiers.
SELECT
    COUNT(*) AS total_local_credentials,
    MIN(octet_length(password_verifier)) AS min_bytes,
    MAX(octet_length(password_verifier)) AS max_bytes,
    AVG(octet_length(password_verifier)) AS avg_bytes
FROM local_password_credentials;
```

MySQL:

```sql
SELECT
    COUNT(*) AS total_local_credentials,
    MIN(OCTET_LENGTH(password_verifier)) AS min_bytes,
    MAX(OCTET_LENGTH(password_verifier)) AS max_bytes,
    AVG(OCTET_LENGTH(password_verifier)) AS avg_bytes
FROM local_password_credentials;
```

SQLite:

```sql
SELECT
    COUNT(*) AS total_local_credentials,
    MIN(length(CAST(password_verifier AS BLOB))) AS min_bytes,
    MAX(length(CAST(password_verifier AS BLOB))) AS max_bytes
FROM local_password_credentials;
```

These queries do not print per-account password verifiers to the screen, yet **statistics still need access control and suppression when cohorts are very small**. If specific malformed records must be located for remediation, use controlled investigative tooling—do not dump all hashes into tickets or spreadsheets.

### Are Scheme Counts Reliable?

If the table has a server-managed `scheme`, statistics can be grouped by algorithm for capacity/migration planning. However, a misrecorded scheme may fail to reflect the real format. Verify consistency through safe procedures rather than assuming "zero error rows" means every record can be verified.

## 15. Connecting to Rehash-on-Login and CAS

When raising work factors or moving from bcrypt/PBKDF2 to Argon2id, the column must have enough space **before** rehashing writes new records.

```mermaid
flowchart TD
    A[Login receives candidate password] --> B[Lookup account by canonical ID/email]
    B --> C[Read encoded verifier + credential_version]
    C --> D[Validate format, bytes, and KDF cost allowlist]
    D --> E{Record valid and enough capacity?}
    E -->|No| F[AUTH_UNAVAILABLE / recovery per policy]
    E -->|Yes| G[Password KDF verify using stored salt/cost]
    G --> H{Password matches?}
    H -->|No| I[Generic AUTH_FAILED]
    H -->|Yes| J{Approved for rehash?}
    J -->|No| K[Continue MFA, session policy]
    J -->|Yes| L[Create new encoded hash, fresh salt]
    L --> M[Check byte length then CAS update]
    M --> N{CAS succeeded?}
    N -->|Yes| K
    N -->|No| O[Stale credential; recheck before issuing session]
```

**Never rehash an old hash string and treat it as a hash of the original password.** Proper rehashing requires the verified candidate password; if an account is inactive and legacy formats must be retired, use a verified password reset flow.

**Do not use `check_needs_rehash()` as the sole condition** to overwrite hashes with the current cost: during a parameter rollback, "different configuration" does not mean the older verifier is weaker. Upgrade policies must be explicit to avoid self-downgrades.

### What Must a Safe UPDATE Check?

- The password verified cleanly against the read credential version.
- The new hash was generated by the library and passed format/length checks.
- DB data is written **atomically** along with `credential_version`.
- If CAS fails, do not overwrite a newer credential from a reset/password change.
- When issuing a session, do not rely on a credential version modified mid-authentication; always complete MFA.

## 16. Schema Constraints Do Not Replace Security Validation

For example, `CHECK octet_length(password_verifier) <= 1024` only stops oversized records. It **does not** verify:

- That the string is Argon2id v=19 or an allowlisted bcrypt variant.
- That the salt came from a CSPRNG and was not deliberately reused.
- That the work factor fits measured resource policies.
- That the password was properly verified prior to rehash.
- That the pepper has a valid key version and still exists in the secret manager.
- That the string is logically sound even when its length is valid.
- That the KDF library has enough RAM/CPU under load.

Avoid stuffing **an entire PHC parser and Argon2id policy** into a complex SQL CHECK regex if it is hard to maintain or causes divergence between database and library. Use **DB constraints for basic type/length**, and enforce detailed security policy with the library parser and allowlist at the service layer.

### Valid Length but Unverifiable Data

A record can be exactly 97 bytes yet have tampered cost digits or corrupted digest bytes. Exact length does not prove validity. On errors:

- **Mismatch:** candidate password does not match a valid verifier.
- **Malformed/unsupported:** record cannot be safely verified; needs investigation/recovery, do not fake a mismatch.
- **Out of resources:** insufficient memory/CPU/pepper; never treat as wrong password or allow login.

Do not increment failed-password counters simply because the DB holds a corrupted record.

## 17. Unicode and Byte Limits Differ Between Passwords and Hash Outputs

A common mistake is equating:

```text
max password bytes       = 1024
max encoded verifier     = 1024
```

Even if both numbers happen to match, **they are two independent policies**. Limiting password input prevents overly long strings from exhausting resources, whereas limiting verifier length protects the schema, parser, and KDF capacity.

### Unicode Passwords

When a user enters a passphrase with Vietnamese diacritics, UTF-8 bytes can outnumber character counts. If the application chooses NFC normalization before hashing, it must apply the exact same normalization during verification according to the **input policy version**; never switch to NFC/NFKC or trim silently after millions of records already exist.

### Legacy 72-Byte Bcrypt Limit

Many bcrypt implementations have a historical **72-byte** limit on password input. Different versions may truncate or reject overly long inputs. This is a **limit on the password fed into bcrypt**, **not** the length of the encoded bcrypt verifier (commonly 60 ASCII characters). Never conflate the two numbers.

During migration to Argon2id, test legacy data containing Unicode and passwords exceeding 72 bytes under legacy behavior, without silently truncating or normalizing new passwords to fit an old limit.

## 18. Security Posture of the Database and Backups

Even though it only stores hashes, a password verifier database remains **sensitive data**. If an adversary obtains a dump, they can guess offline using the stored salt/metadata/cost.

Required accompanying layers:

| Layer | Objective |
| --- | --- |
| **Least privilege** | Only the auth service and authorized personnel can read verifiers |
| **Role separation** | Ordinary services do not need to read password verifiers if they do not authenticate |
| **TLS between services and DB** | Protects data in transit over the network |
| **Encryption at rest / backups** | Reduces certain risks with storage media and backup copies |
| **Retention and snapshot inventory** | Tracks where legacy hashes still remain in backups |
| **Access auditing** | Detects unauthorized bulk reading of credentials |
| **No full-hash exports to analytics** | Avoids creating cryptographic copies outside the DB |
| **Secret manager/HSM for pepper** | Isolates secret keys from the verifier store |

**Database encryption at rest does not replace password hashing.** In several compromise scenarios, adversaries access decrypted data at the application layer and still steal verifiers. Thus a dedicated KDF, per-hash salts, and proper work factors remain essential.

Never store pepper, plaintext reset tokens, or session tokens in the password verifier column just because "there is room." Each secret type has its own lifecycle and revocation mechanism.

## 19. Observing Schema Quality Without Exposing Hashes

A migration dashboard can track:

| Metric | Meaning |
| --- | --- |
| `password_verifier_length_bytes_max` | Maximum length stored within monitored permitted sets |
| `password_verifier_length_distribution` | Detects length increases when deploying Argon2id/new formats |
| `credential_scheme_count` | Account counts by algorithm/cost policy |
| `credential_write_rejected_total` | Count of verifiers rejected by schema/validator |
| `password_verify_invalid_format_total` | Catches parser/encoding/migration errors |
| `password_verify_resource_error_total` | Catches KDF CPU/RAM shortages or runtime errors |
| `password_rehash_cas_conflict_total` | Catches concurrent updates racing with password reset/change |
| `login_p95_p99` | Tracks KDF cost impact on users |
| `database_error_by_column` | Distinguishes schema errors from real mismatches |

**Never log the full encoded verifier value** to debug `VARCHAR too short`. Log the field name, policy version, expected byte count, and safe error code. Never use real passwords to build test fixtures.

When counting error records, report clearly by scope/sample. A rejected write **does not mean** the account was created successfully; registration/password-change transactions must roll back and report appropriately.

## 20. Column Type and Length Test Matrix

| Test Case | Expectation |
| --- | --- |
| 60-character bcrypt encoded hash | Stored/read intact if system supports bcrypt |
| Current Argon2id PHC profile | Stored/read byte-exact with full salt/digest |
| Argon2id with more digits in cost | Column has room or rejects cleanly before write |
| Intentional salt/hash length change | Schema test detects new length and verifies limits |
| Valid PBKDF2/scrypt wrapper | Do not assume all records are only 60/97 chars |
| 1,024-byte record if policy permits | Stored and read intact |
| 1,025-byte record | Explicitly rejected, **not truncated** to 1,024 bytes |
| Non-ASCII raw bytes in PHC parser | Rejected, not decoded ignoring errors |
| MySQL case-insensitive collation | Not used for byte-exact verifier comparison |
| MySQL VARBINARY round-trip | Returned bytes match input bytes; ORM does not auto-convert Unicode |
| SQLite `VARCHAR(60)` | Test proves declared `n` is not real validation |
| PostgreSQL `TEXT` with CHECK | Enforces `octet_length()` per policy |
| Malformed PHC record of valid length | Parser/verify classifies as unavailable, does not fail-open |
| PHC declaring huge memory cost | Rejected before KDF, does not cause OOM |
| Tampered salt or truncated digest | Login fails, valid recovery path available |
| Legacy rehash to Argon2id | Column holds new hash, CAS increments version |
| Rehash concurrent with password reset | Does not overwrite new password |
| Rollback after writing new Argon2id | Rollback version/path still verifies new records |
| SSO/passwordless with no local credential | Does not create dummy empty hash string |
| Log and backup audit | No plaintext/pepper/token/full verifier leaked via telemetry |
| KDF under concurrent load | RAM/CPU and queues stay within benchmarked budget |

### Round-Trip Tests Must Compare Bytes

When generating a **synthetic** verifier:

1. Encode to ASCII bytes if schema uses `VARBINARY`, or keep ASCII `str` if using `TEXT/VARCHAR`.
2. Write through the **exact production driver/ORM path** in a test environment.
3. Read back via the exact application stack.
4. Compare **byte-exact** with the original verifier.
5. Call `verify` with both matching and mismatching fixture passwords.
6. Repeat after schema migrations, dependency upgrades, and rollbacks.

**Do not treat a successful `INSERT` as proof that data was not truncated.** Always read back and verify.

## 21. Common Mistakes When Designing Verifier Columns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `VARCHAR(60)` because bcrypt is always 60 | Insufficient when switching to Argon2id or wrappers | Design for current and future supported formats |
| Storing raw digest only, dropping salt/cost | Cannot verify or migrate cleanly | Store self-describing encoded verifier |
| Choosing `CHAR(255)` for PHC | Adds padding and fixed-length assumptions | Use variable-length type or byte storage |
| Choosing `TEXT` with no length control | Bad/huge records exhaust resources | Byte cap in DB and app, cost allowlist |
| Assuming `VARCHAR(n)` means `n` bytes in all DBs | Schema and encoding errors | Know DB rules, measure `octet_length` |
| Using case-insensitive column for hash CAS | Can treat byte-different verifiers as equal | Version CAS, tested binary type/collation |
| Lowercasing/trimming encoded hashes | Alters cryptographic data, breaks verify | Store bytes intact |
| Truncating verifiers before insert | Users cannot log in | Reject with clear error, never truncate |
| Treating SQLite `VARCHAR(60)` as enforced | Tests differ from production, bad data slips in | Dedicated CHECK/validation |
| Writing new verifiers before expanding schema | Write failures or data corruption | Expand schema and deploy verify support first |
| Rolling back to binary that cannot read new PHC | Upgraded users locked out | Verify-before-write rollout |
| Comparing password against column in SQL | Violates password KDF model, misses salt/metadata | Lookup account then verify via library |
| Indexing full verifier to "speed up login" | Adds overhead, does not help verify | Index by account ID/canonical identifier |
| Adding pepper into verifier column | Pepper exposed alongside DB | Secret manager/HSM and key version |
| Confusing 72-byte bcrypt input with 60-char output | Wrong limits and broken migrations | Separate input byte policy from encoded hash length |
| Treating malformed hash as wrong password | Masks corruption, falsely locks accounts | Classify record errors and provide safe recovery |
| Printing full hash to logs on error | Expands offline crackable exposure | Log safe metadata only |
| Using `credential_version` but forgetting to increment on reset | CAS fails to detect changes | All write paths must atomically increment version |

## 22. Scenario Exercises

### Scenario A — 60-Character Bcrypt Column

An application previously used bcrypt with a `password_hash VARCHAR(60)` column. After enabling Argon2id, many new accounts cannot log in.

**Question:** In what order should you investigate and fix this?

**Suggested Answer:** Inspect the generated PHC string and actual byte count; check whether the ORM/driver/SQL mode or column truncated data. Expand the schema, verify a byte-exact round-trip, and only then enable the Argon2id writer; corrupted records need restoration from intact copies or valid resets.

### Scenario B — Does a TEXT Column Mean "No Limits Needed"?

A team migrates verifiers to `TEXT` and passes every record directly to the Argon2id library without checking cost.

**Question:** What risks remain?

**Suggested Answer:** A record could carry a massive memory cost or be malformed, causing DoS before verification. Enforce max byte length, an algorithm/cost parser/allowlist, and concurrency caps before KDF execution.

### Scenario C — MySQL and Collations

A MySQL system uses a case-insensitive collation on its hash column. During CAS comparing old verifiers, two strings differing only by case may be treated as equal.

**Question:** Why is this dangerous?

**Suggested Answer:** Encoded digests are byte-sensitive; text collations can break CAS. Use `credential_version` incremented on every write path, or `VARBINARY`/verified byte-exact comparisons.

### Scenario D — Is 1024 Characters Equal to 1024 Bytes?

A `VARCHAR(1024)` column and a `VARBINARY(1024)` column are treated as identical by a development team.

**Question:** What are the differences?

**Suggested Answer:** `VARCHAR` has character semantics and charset/collation rules, while `VARBINARY` is byte-counted and binary-compared. For ASCII PHC strings the lengths match, yet DB/driver behavior and CAS semantics differ. Verify against the real column type.

### Scenario E — SQLite Does Not Error on Long Writes

A test environment using SQLite `VARCHAR(60)` successfully writes a nearly 100-character Argon2id PHC string. In MySQL production, the record is rejected.

**Question:** Why did they behave differently?

**Suggested Answer:** SQLite generally does not enforce `n` on `VARCHAR(n)`. Schemas/tests need explicit CHECK/validation and integration tests on the same database engine as production.

### Scenario F — Separate Salt Column Loses Metadata

A migration keeps only the raw Argon2id digest and drops `m/t/p` fields claiming "we already have the individual salt."

**Question:** What is the impact?

**Suggested Answer:** Verification needs the exact salt, cost, and algorithm/version used at creation. Losing metadata makes verification impossible; prefer a self-describing encoded verifier or atomic metadata schema.

### Scenario G — CAS Rehash vs. Reset

Request A just verified bcrypt and is computing Argon2id. Request B sets a new password, yet A later writes its hash into the widened column without checking version.

**Question:** Is the new schema safe enough yet?

**Suggested Answer:** No. CAS on `credential_version` and verifying the record did not change are required; never let A restore the old password or issue a session from stale credentials.

### Scenario H — Logging to Debug Short VARCHAR

When the database throws `Data too long`, a developer logs the full encoded verifier and user password to debug.

**Question:** What should replace this?

**Suggested Answer:** Log the error code, verifier byte length, column name, scheme/policy version, and a safe request ID; use **synthetic** hashes in staging to reproduce. Never log plaintext passwords, pepper, or full production verifiers.

## 23. Final Password Verifier Schema Checklist

1. **Identify exact data:** the column stores an encoded password verifier, never plaintext passwords or encryption keys.
2. **Choose upgradeable algorithms:** Argon2id/scrypt/bcrypt/PBKDF2 per policy, with per-hash salts and benchmarked work factors.
3. **Prefer self-describing formats:** algorithm/version/cost/salt/digest, avoiding raw digests without metadata.
4. **Measure real output lengths:** use the approved library/version/format with synthetic fixtures.
5. **Design headroom:** `TEXT`/CHECK or `VARCHAR`/`VARBINARY` large enough for current and planned formats; 512/1024 are only examples.
6. **Distinguish bytes and characters:** PostgreSQL `octet_length`, MySQL `OCTET_LENGTH`, SQLite `length(CAST(... AS BLOB))`.
7. **Check collation/encoding:** preserve ASCII verifiers byte-exact without lower/trim/normalize.
8. **Avoid fixed CHAR:** avoid padding and length limits on variable-length formats.
9. **Database constraints:** clear NULL/empty semantics, appropriate byte bounds, and valid `credential_version`.
10. **Service validation:** allowlist algorithm/version/cost/salt/hash length before running KDF; cap inputs.
11. **Test on real DBs:** driver/ORM round-trip, strict SQL mode, case sensitivity, and oversized writes.
12. **Do not index full verifiers:** index by account ID/canonical identifier, never verify passwords via SQL equality.
13. **Separate pepper/tokens:** pepper in secret manager/HSM, reset/session tokens in dedicated tables and lifecycles.
14. **Expand-before-write:** widen schema and deploy compatible readers before enabling new formats.
15. **Rehash at the right time:** only after valid verification or authenticated reset, with fresh salt and CAS update.
16. **Compatible rollbacks:** rollback code must still read verifiers written during canary.
17. **Handle malformed cleanly:** invalid hashes/resource failures are not password mismatches; never fail-open.
18. **Protect DB/backups:** least privilege, appropriate transit/storage encryption, auditing, and legacy backup inventory.
19. **Secret-free metrics:** aggregate length distribution, scheme counts, write rejections, and KDF errors.
20. **Periodic review:** after library upgrades, salt/hash length changes, work factor adjustments, DB migrations, or adding algorithms.

**A well-designed password verifier column preserves cryptographic data accurately and remains flexible enough to survive multiple generations of algorithms.** Never lock a design into `VARCHAR(60)` merely because bcrypt is currently in use; choose a storage type suited to encoded verifiers, measure **byte length**, and verify **byte-exact round-trips** on the real database. At the same time, bound length/cost prior to KDF execution, protect collations and CAS, roll out schema changes via **expand-before-write**, and rehash only after valid verification. These database details do not replace Argon2id, salts, and rate limiting; they ensure those defenses **continue working properly as data, libraries, and infrastructure evolve**.
