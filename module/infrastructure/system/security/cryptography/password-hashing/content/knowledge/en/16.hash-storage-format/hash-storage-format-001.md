# Password hash record: structure and safe storage format

## 1. What is a password hash record?

A **password hash record** is a record containing sufficient data for a system to **verify** a password entered later, without having to store the password in plaintext or in a decryptable encrypted form. A good record does not contain only the raw hash output bytes, but also accurately describes the **algorithm, cost parameters, salt, and format version** needed to repeat the verification computation.

The **“Password hash record”** lesson belongs to the **Hash Storage Format** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. This module helps store and verify passwords safely against offline guessing attacks, distinguish password hashing from general encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2; practice using salts, tuning computational cost, upgrading hashes, and protecting the login flow. Designing the record properly is a prerequisite for these mechanisms to **continue working across many years and multiple algorithm upgrades**.

After this lesson, you will be able to:

- List the minimum data required in a password hash record and distinguish it from data that **must never be stored**.
- Read the **PHC string** format of Argon2id and the **Modular Crypt Format (MCF)** commonly seen in bcrypt.
- Design a versioned format for scrypt/PBKDF2 when a library returns only derived bytes.
- Verify passwords using the **salt and parameters of the stored record itself**, rather than mistakenly using the current configuration.
- Enforce limits when reading a record to prevent arbitrary KDF costs from causing overload.
- Upgrade the algorithm or work factor by rehashing after a valid login and performing a conditional database update.

## 2. Why is storing only a digest not enough?

Suppose a database stores a single value:

```text
password_hash = "arbitrary hex string"
```

From that hex string alone, it is impossible to reliably infer whether the application used SHA-256, PBKDF2-HMAC-SHA512, scrypt, or Argon2id; if a KDF was used, you also need to know the salt, iteration count, memory, and version. Two 32-byte outputs **do not mean they were produced by the same algorithm**.

For a password KDF, the general model is:

```text
          newly entered password
                 |
                 v
      [Specified Password KDF] <--- algorithm/version
                 ^             <--- cost parameters
                 |             <--- record's salt
                 |
          new derived_hash
                 |
           verify/compare
                 |
         stored derived_hash
```

During registration, the system **generates a new random salt** and uses the approved KDF configuration to create the record. During login, the system **reads the existing record**, checks its format/limits, and then verifies using the salt and parameters inside the record. Never generate a new salt when checking a password; doing so will normally produce a different digest even when the user enters the correct password.

If the database table is stolen, an attacker can use this very record to attempt **offline** password guessing. Therefore, the record must be protected from unauthorized access, but security cannot rely on hiding the algorithm name, salt, or parameters. Protective value comes from **hard-to-guess passwords** and a **password KDF with an appropriate cost**.

## 3. Fields that make up a record

| Field / component | Store? | Role and notes |
| --- | --- | --- |
| **Algorithm / variant** | **Yes** | For example `argon2id`, `bcrypt`, `scrypt`, or `pbkdf2-hmac-sha512`; do not infer from digest length. |
| **Algorithm version** | When the algorithm has versions | For example Argon2's `v=19`; indicates how the algorithm processed the data. |
| **Cost parameters** | **Yes** | Argon2id: `m,t,p`; bcrypt: `cost`; scrypt: `N,r,p`; PBKDF2: PRF and `iterations`. |
| **Salt** | **Yes** | Unique random bytes for each hash, stored alongside the record; does not need to be secret. |
| **Derived hash / tag** | **Yes** | Derived value used for verification; not the password and cannot be decrypted back to the original password. |
| **Output length** | When not fixed by the format | For example `dklen=32` for PBKDF2/scrypt; helps interpret the output bytes correctly. |
| **Record schema version** | Recommended when using a custom format | Distinguishes the application's serialization layouts and parsing rules. |
| **Pepper key ID** | Design-dependent | Only a key version identifier if a pepper is used; **do not store the pepper itself** in the record. |
| **Account ID / modification timestamp** | Separate in DB metadata | Used to link accounts, audit, and manage updates; not an input to replace the salt. |

Values that **should not be stored in a password hash record**:

- Plaintext passwords, recoverable password hints, or symmetrically encrypted passwords just for login.
- Service secret keys, peppers, or secret HSM contents.
- Session data (session tokens, refresh tokens), OTP codes, recovery questions, or other authentication material that does not belong in the record.
- A “temporary” copy of the password kept to perform a rehash later.

**The algorithm and parameters are cryptographically public metadata**, yet the entire record remains **security-sensitive data**: anyone who can read it can launch an offline guessing attack. Therefore, enforce strict access permissions, control backups, and avoid emitting records to logs/telemetry.

## 4. Argon2id's PHC string format

Many Argon2 libraries store all verification data in a self-describing string following the **PHC string format**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_b64>$<hash_b64>
```

The `<...>` segments are placeholders, **not a valid hash string**.

| Component | Interpretation |
| --- | --- |
| `argon2id` | Argon2 variant used for password hashing. |
| `v=19` | Argon2 version `0x13`, not a DB schema version number. |
| `m=65536` | Total memory cost of 65,536 KiB, equivalent to 64 MiB. |
| `t=3` | Time cost / number of passes in Argon2. |
| `p=1` | Parallelism degree of Argon2; does not mean total memory multiplied by `p`. |
| `<salt_b64>` | Salt encoded as text according to the format's Base64 rules. |
| `<hash_b64>` | Tag / derived hash encoded as text. |

In Argon2id PHC strings, the salt and derived hash are usually encoded using **unpadded Base64**. A 16-byte salt typically yields 22 Base64 characters without `=`; a 32-byte hash typically yields 43 characters. The Base64 character count is **not** the byte length of the underlying salt or tag.

Key distinctions:

- **`m` is memory used during KDF computation**, not the number of bytes to store in the database.
- **The salt** is normally public inside the PHC string itself and does not need a separate secret column.
- **The derived hash** has a different size from the salt and does not reveal whether the password is long or short.
- **The algorithm version** (such as `v=19`) is distinct from **the application's record format version** if the application wraps the PHC string inside JSON.

With Argon2id and high-level libraries that support this format, the simplest approach is to **store the returned string verbatim** and use the library's `verify` function. Do not slice out a piece of the string to store only the digest; doing so loses the salt and parameters required for verification.

## 5. Bcrypt MCF, scrypt, and PBKDF2: not every algorithm shares the same format

### 5.1. Bcrypt: MCF structure

A bcrypt string typically looks like:

```text
$2b$12$<53-chars-encoding-salt-and-hash>
```

In a common bcrypt form, the string is **60 ASCII characters** long, starting with the algorithm identifier `2b`, followed by cost `12` and the encoded salt + hash output. Identifiers `2a`, `2b`, and `2y` appear across different systems and have specific compatibility histories; the verifier must support **the exact variant used**, without arbitrarily replacing the prefix.

Bcrypt uses its own Base64-like encoding and **cannot be assumed** equivalent to standard JSON or PHC Base64. Store the bcrypt string produced by the library and call the corresponding `verify` API. Some bcrypt implementations only process the **first 72 bytes** of a password; understand the behavior of the library you use rather than truncating data yourself and losing information.

### 5.2. scrypt: parameters must be stored explicitly

When calling a low-level scrypt API such as `hashlib.scrypt`, the application normally receives **derived bytes**, not a self-describing record automatically. If you must design a custom format, you need to store `N,r,p`, the salt, and the output length, for example:

```json
{
  "schema": 1,
  "scheme": "scrypt",
  "n": 32768,
  "r": 8,
  "p": 1,
  "dklen": 32,
  "salt_b64": "<base64-salt>",
  "digest_b64": "<base64-derived-bytes>"
}
```

This is an **illustrative application format**, not a universal scrypt serialization standard. Fields in `<...>` are placeholders. If a library provides a vetted encoding, prefer using the library's format to avoid building your own parser/serializer.

### 5.3. PBKDF2: PRF and iteration count are critical metadata

PBKDF2-HMAC-SHA256 and PBKDF2-HMAC-SHA512 can both return a 32-byte digest; they are **not equivalent**. A PBKDF2 record must explicitly state the PRF, iteration count, salt, and `dklen`:

```json
{
  "schema": 1,
  "scheme": "pbkdf2-hmac-sha512",
  "iterations": 350000,
  "dklen": 32,
  "salt_b64": "<base64-salt>",
  "digest_b64": "<base64-derived-bytes>"
}
```

The value `350000` only illustrates the metadata format, **not a fixed recommended work factor**. An appropriate iteration count must be chosen based on current guidance, environment requirements, and benchmarks.

**Do not compare parameter numbers across algorithms as if they were on the same scale**: `Argon2id t=3`, `bcrypt cost=12`, `scrypt N=32768`, and `PBKDF2 iterations=350000` control different types of cost.

### 5.4. Storage format comparison table

| Algorithm | Common format | Parts that must be read during verification |
| --- | --- | --- |
| **Argon2id** | Versioned PHC string, `m,t,p`, salt, tag. | Variant/version, parameters, salt, tag. |
| **bcrypt** | Bcrypt MCF string containing prefix, cost, salt, and hash. | Variant, cost, properly encoded salt/hash section. |
| **scrypt** | Library format or explicit application schema. | `N,r,p`, salt, `dklen`, digest, and schema version. |
| **PBKDF2-HMAC** | Library format or explicit application schema. | PRF, iterations, salt, `dklen`, digest, and schema version. |

Do not route the verifier **based solely on string length**. For example, bcrypt typically has a fixed length, yet a forged string of the same length can still be invalid. The parser must validate the full prefix, parameter bounds, and syntax before invoking the KDF.

## 6. Database column design for password hash records

A simple design with Argon2id is to store a **single PHC string** in a sufficiently wide column. Illustrative SQL example using PostgreSQL syntax:

```sql
CREATE TABLE account_credentials (
    user_id              UUID PRIMARY KEY,
    password_hash_record TEXT NOT NULL,
    record_revision      BIGINT NOT NULL DEFAULT 1,
    password_updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

- `password_hash_record` is the **primary source of verification data**. With Argon2id, it holds the complete PHC string. There is no need to split `salt` into a separate column unless there is a specific requirement.
- `record_revision` is used for concurrency control or *optimistic locking* during password changes/rehashes.
- `password_updated_at` supports administrative workflows and auditing; it is **not a salt** and must not be concatenated to the password as a salt.
- The `TEXT` type avoids truncating the PHC string when salt or digest lengths change; a size limit must still be enforced at the application layer.

If multiple algorithms must be supported, you can store records with clearly distinguishable format labels; for instance, PHC strings for Argon2id and a versioned JSON format for legacy scrypt/PBKDF2. However, you must specify **unambiguous, bounded verifier dispatch rules**; avoid unversioned JSON lacking `schema`/`scheme` or ad-hoc prefixes that can collide.

In production systems, foreign keys, data constraints, identifier types, auditing, and table access must follow existing DB design. Do not force an existing application table to use the SQL above if the platform is not PostgreSQL.

### Does the record need a separate `algorithm` column?

It is not mandatory if the format is already **fully self-describing** like PHC. An indexed `algorithm` column can be useful for metrics/migration, but if present, you must ensure it **does not contradict** the data inside `password_hash_record`. The verifier must not trust an incorrect column value set by another system and verify the record with a weaker algorithm.

## 7. Reading records safely: parse before running the KDF

A password hash record is sensitive data, yet it must still be treated as **input that requires validation**. A corrupted or tampered record may carry an unsupported algorithm, malformed salt, abnormally short hash, or an extreme work factor. Passing arbitrary parameters straight into the KDF can force the application to consume excessive CPU/RAM and fall into denial of service.

Key steps:

1. **Limit record length** before parsing. Do not accept a multi-megabyte string simply because the DB column uses `TEXT`.
2. **Identify the format and algorithm properly**, against an allowlist of algorithms still permitted for verification; do not fall back to SHA-256 or a fast hash when the format is unrecognized.
3. **Validate the version and parameter profile**: the algorithm, `m,t,p`, `cost`, `N,r,p`, iterations, and `dklen` must belong to the supported domain.
4. **Validate the salt and digest**: encoding, valid characters, decoded byte length, and library compatibility.
5. **Invoke a trusted verifier**, letting it read the salt/params from the record when the format is self-describing; or passing the validated parsed data when a low-level API is used.
6. **Fail closed** on invalid records and monitor internal errors; do not log passwords, peppers, or full records.

Note that `m,t,p` can **legitimately** change when libraries or infrastructure teams upgrade. Therefore, the allowed profile list must support **older configurations that were actually used in production**, rather than forcing every legacy record to match the current hash-creation configuration.

### Bounded implementation example with `argon2-cffi`

The following example demonstrates accepting only **Argon2id v=19** with two approved profiles, a 16-byte salt, and a 32-byte tag. The profiles are **demo values**, not production deployment recommendations. In a real application, choose them based on standards, benchmarks, configuration history, and load testing.

```python
import re
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

CURRENT = (65536, 3, 1)  # m (KiB), t, p; demo
ALLOWED_PROFILES = {
    (32768, 2, 1),  # Legacy profile example
    CURRENT,
}

# Application-specific demo format: 16 B salt -> 22 chars;
# 32 B hash -> 43 chars in unpadded Base64.
PHC_ARGON2ID = re.compile(
    r"\A\$argon2id\$v=19\$m=([0-9]{1,7}),t=([0-9]{1,3}),"
    r"p=([0-9]{1,3})\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})\Z"
)

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=CURRENT[0],
    time_cost=CURRENT[1],
    parallelism=CURRENT[2],
    salt_len=16,
    hash_len=32,
)


def approved_argon2id_record(stored_hash: str) -> bool:
    if not isinstance(stored_hash, str) or len(stored_hash) > 256:
        return False
    match = PHC_ARGON2ID.fullmatch(stored_hash)
    if match is None:
        return False
    profile = tuple(int(x) for x in match.group(1, 2, 3))
    return profile in ALLOWED_PROFILES


def create_hash(password: str) -> str:
    # The library generates a new random salt on each call.
    return hasher.hash(password)


def verify_and_prepare_upgrade(password: str, stored_hash: str):
    if not approved_argon2id_record(stored_hash):
        return False, None
    try:
        # verify reads the exact salt and profile embedded in stored_hash.
        hasher.verify(stored_hash, password)
        upgrade = hasher.check_needs_rehash(stored_hash)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    return True, hasher.hash(password) if upgrade else None
```

This is an **example of a verifier restricted to a specific set of records**, not a general-purpose PHC parser. The regex intentionally accepts only one field order, one salt/tag length, and one version supported by the demo application. Valid PHC strings generated by other libraries might be rejected; if a system needs multiple valid variants, use a trusted parser and a corresponding list of approved profiles. Regex only screens syntax, while the Argon2 library still needs to validate actual content validity.

At the application layer, rejecting a malformed hash must be recorded as a **record/security error requiring investigation**, not conflated entirely with a user entering the wrong password. The example omits rate limiting, account status checks, timing protection, and MFA; those controls must exist in a complete login system.

## 8. Record lifecycle: creation, verification, password change, and rehash

A password hash record is **newly created** upon registration, password change, password reset, or hash upgrade after successful verification. Do not reuse an old salt merely because the account ID remains the same.

| Event | How to handle the record |
| --- | --- |
| **Registration** | Use the current algorithm/cost, generate a new salt, and store the full record. |
| **Login** | Read the existing record; verify using the exact stored algorithm, salt, and cost. |
| **Valid login, outdated hash** | Create a new record with a new salt and current configuration; perform a conditional update. |
| **Password change** | After completing the authorized authentication/workflow step, hash the new password with a new salt and update the record. |
| **Password reset** | Hash the new password and store a new record; handle sessions/recovery tokens per policy. |
| **Backup restore** | Must restore the **exact matching salt + hash + parameters tuple**; never replace a single field independently. |
| **Migration from a legacy KDF** | Verify using the legacy format/algorithm; if valid, hash the **newly entered password** with the new KDF. |

```mermaid
flowchart TD
    A["Receive password over secure channel"] --> B["Read password hash record"]
    B --> C["Are format, algorithm, and cost supported?"]
    C -- "No" --> X["Fail closed and log internal error"]
    C -- "Yes" --> D["Verify with stored salt/params"]
    D --> E{"Password correct?"}
    E -- "No" --> F["Reject and apply login protections"]
    E -- "Yes" --> G{"Record needs upgrade?"}
    G -- "Yes" --> H["Create new record with new salt and new cost"]
    H --> I["Conditional update against old record"]
    I --> J["Proceed with account status and MFA"]
    G -- "No" --> J
    J --> K["Issue session only when all conditions are met"]
```

### Why does upgrading a hash require the original password just entered?

From a stored Argon2id or PBKDF2 hash alone, you cannot produce an equivalent hash of the **original password** under new parameters or a new algorithm without the password itself. Do not feed the old hash string as the password input to the new algorithm and treat that as a proper migration.

When the user enters the correct password, the system temporarily holds the secret needed to compute the new record. At that moment:

1. Verify the old hash using the stored configuration.
2. Check whether the hash needs upgrading (Argon2's `check_needs_rehash` or an equivalent policy).
3. Hash the entered password with the new algorithm/cost and a **new salt**.
4. Perform a **conditional** replacement write so you do not overwrite a concurrent password change.
5. Issue a session only once other authentication requirements such as MFA are satisfied.

### Conditional updates: avoiding overwriting a newer hash

Illustrative SQL example:

```sql
UPDATE account_credentials
SET
    password_hash_record = :new_record,
    record_revision = record_revision + 1,
    password_updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND record_revision = :old_revision
  AND password_hash_record = :old_record;
```

The application must check the number of updated rows. If it is **0**, the record has already changed or the condition no longer holds; do not force-write `new_record` over a newer password. Use **bound query parameters**, never concatenate SQL containing records or passwords. When using columns with special collations or JSON formats, ensure the record comparison enforces the intended byte/version semantics.

Saving the new record must also remain consistent with other metadata within the DB transaction. If multiple authentication factors exist, never treat a successful rehash as a signal that all authentication steps are complete.

## 9. Designing multi-algorithm migrations

A long-lived system may contain multiple generations of records:

```text
Legacy generation  PBKDF2-HMAC-SHA256 + salt + legacy iterations
Next generation    bcrypt MCF + different cost
Current            Argon2id PHC + current m/t/p
```

Do not **unconditionally** convert all old records by re-hashing the stored hash. Instead, the verifier accepts only legacy algorithms that remain permitted, using clear format differentiation:

```text
identify(record)
   |
   +-- Argon2id PHC --> validate params --> verify Argon2id
   |
   +-- bcrypt MCF  --> validate variant/cost --> verify bcrypt
   |
   +-- legacy JSON PBKDF2/scrypt --> validate schema/profile --> verify exact KDF
   |
   +-- unknown/invalid --> reject, no fallback
```

If the entered password matches the old record, create a **new Argon2id PHC** under the current configuration. Set a time limit for the legacy acceptance window, monitor the percentage of legacy records remaining, and maintain a password reset process for accounts that have not logged in for a long time.

For historical records, you must also account for non-standard data: salts encoded differently in the past, unrecorded iteration counts, bcrypt prefixes with special variants, or legacy subsystems that handled Unicode differently. **Do not guess in order to verify or silently downgrade the algorithm**; verify against documented legacy system behavior and provide an account recovery plan.

### Changing the record format vs. changing the algorithm

- **Changing the format**: moving metadata from multiple columns into a self-describing string while preserving the exact algorithm/salt/hash values. This can be done if you know the **exact** mapping and do not alter verification behavior.
- **Changing the KDF/cost**: requires generating a new derived hash; normally this requires the newly verified original password or a reset flow.

Naming application schemas `v1`, `v2` does **not** mean the cryptographic algorithm itself changes version. Manage the two concepts separately to avoid compatibility bugs.

## 10. Pepper and sensitive fields outside the record

The **salt** and work factor parameters can live inside the record. A **pepper** is an additional service-level or cluster-level secret that must be protected outside the database containing password hashes — for example, in a key management system/HSM following a reviewed design.

| Component | Stored inside the record? | Purpose |
| --- | --- | --- |
| Per-hash random salt | **Yes** | Makes hashes independent and hinders shared precomputation. |
| Algorithm/version/cost | **Yes** | Enables accurate verification and upgrades over time. |
| Derived hash | **Yes** | Checks candidate passwords against the stored record. |
| Secret pepper | **No** | Adds a barrier if the hash database is leaked while the pepper remains safe. |
| Pepper key ID | Optional, if required by design | Identifies the key version during rotation without exposing the key value. |

A pepper is not simply a “hidden salt”. A peppered design must consider HMAC/key usage, secret isolation, key rotation, and key loss scenarios. **Do not** write the pepper into the same JSON as the salt/hash, because doing so nullifies its benefit when only the database is compromised.

## 11. Storage security and operational observability

A password hash record is not a plaintext password, yet it is **not public data for every component**. Fundamental safeguards:

- Restrict read/write permissions on authentication tables by application role and isolate service accounts.
- Protect backups, exports, snapshots, crash dumps, and data sync channels; enforce access controls equivalent to production data.
- Never emit full records, salts/hashes, or passwords to logs, traces, exceptions, analytics, emails, or URLs. If statistics are needed, record the algorithm name, cost tier, and record counts without authentication material.
- Control schema/format changes with tested migrations, backups, and rollback plans; avoid metadata changes that break user logins.
- Handle malformed records **fail closed**, monitor internal alerts, and return generic user responses to avoid disclosing account existence.
- Limit concurrent KDF operations to prevent CPU/RAM exhaustion from spoofed logins; combine with rate limiting, MFA, and secure session management.

**Disk encryption / database encryption at rest** can add protection against certain device or backup theft scenarios, but it does not replace using a password KDF. If an attacker obtains decrypted records, they can still attempt offline password guessing.

## 12. Common design mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Storing only the digest without salt or cost. | Difficult or impossible to verify when parameters change. | Store a complete record with algorithm, version, parameters, salt, and tag. |
| Assuming a 64-char hex string is always SHA-256. | Can misroute the algorithm or ignore metadata. | Use a self-describing format or explicit scheme label. |
| Generating a new salt on the login endpoint and comparing the new string with the old record. | Even correct passwords will usually fail to match. | Verify using the stored salt. |
| Truncating a PHC string to fit a `VARCHAR(60)` column. | Loses the tag or metadata, rendering the record invalid. | Design a sufficiently wide column and validate valid lengths at the application layer. |
| Changing `m,t,p` or iterations by editing the record text. | The old digest no longer matches the new parameters; verification fails. | Rehash when the correct password is known, using a new salt. |
| Accepting arbitrary costs from the record without bounds. | Can cause CPU/RAM exhaustion and DoS. | Enforce an allowlist of profiles, resource limits, and concurrency controls. |
| Letting the parser fall back to MD5/SHA-1 when a record is unrecognized. | Creates a dangerous and hard-to-control downgrade path. | Reject unsupported formats; permit only approved migrations. |
| Storing the pepper together with the record. | If the DB leaks, the pepper leaks too and loses its extra value. | Manage the pepper separately in a secrets system. |
| Logging full hashes to debug login issues. | Expands the leak surface usable for offline guessing. | Log bounded event metadata/IDs, never log the record. |
| Rehashing and overwriting the record regardless of current state. | Can overwrite a newer password during a race condition. | Perform conditional updates checking revision/old hash. |
| Using the same ad-hoc format for both bcrypt and Argon2id. | Loses variant information, salt encoding, and distinct parameters. | Respect library encodings and explicit schemas. |

## 13. Practical scenarios

**Scenario A — Stored hashes suddenly look shorter.** A table was altered from a `TEXT` column to `VARCHAR(60)` because developers assumed all password hashes have bcrypt's length.

*Analysis:* Argon2id PHC strings are typically longer and can vary in size when parameters or salt/tag lengths change. Verify column types, preserve complete strings, monitor write/truncation errors, and test logins against sample records from multiple generations.

**Scenario B — Logins fail after increasing Argon2id cost.** Verification code calls `hash(password)` with the new configuration and compares strings against the stored hash.

*Analysis:* The `hash` function generates a new salt, new cost, and new string, so string comparison cannot work. Call `verify(old_record, password)` to verify under the old salt and cost, then `check_needs_rehash`, and conditionally write the new record.

**Scenario C — A team migrates from PBKDF2 to Argon2id.** They plan to iterate over all records and pass `PBKDF2_digest` as the “password” to Argon2id so they do not have to wait for users to log in.

*Analysis:* This does not produce an Argon2id hash of the original password, changes verification semantics, and can preserve other weaknesses. You must verify the real password with PBKDF2 using the old metadata before creating an Argon2id hash. For accounts that rarely log in, a password reset workflow may be required.

**Scenario D — An attack causes accounts to hang for a long time.** An Argon2id record is altered to an enormous `m` value; the application passes the string straight into the verifier.

*Analysis:* Records must be validated before allocating resources. Restrict the format, version, and approved parameter sets, and apply KDF concurrency limits, rate limits, and CPU/memory monitoring. Configuration errors should be recorded internally without exposing sensitive records or parameters in responses.

### Password hash record design checklist

- [ ] Every record contains full algorithm, version (if applicable), cost, salt, and derived hash.
- [ ] Use PHC strings for Argon2id and standard library encoding for bcrypt whenever possible.
- [ ] If wrapping scrypt/PBKDF2 manually, include schema/version, corresponding PRF or parameters, `dklen`, and explicit encoding.
- [ ] Generate salts with a CSPRNG for every new record; verify using the **stored** salt.
- [ ] Never store plaintext passwords, two-way encryption just for login, or peppers inside the record.
- [ ] Parser enforces size limits, cost bounds, and an allowlist of valid algorithms/profiles.
- [ ] Never fall back to weak hashes or infer the algorithm from digest length.
- [ ] DB columns and serializers preserve the entire string; multi-generation format tests are in place.
- [ ] Rehash only after valid password verification, generating a new salt and updating conditionally.
- [ ] Monitor record errors without logging passwords, full salts/hashes, or service secrets.
- [ ] Protect the DB/backups, and combine with rate limiting, MFA, and session management.
- [ ] Periodically review KDF configurations and the retirement roadmap for legacy formats/algorithms.

## 14. Conclusion

A **password hash record** is not simply a “column holding a string of hash characters”. It is a **versioned verification bundle** enabling the system to reproduce the exact cryptographic computation: algorithm, parameters, salt, and derived output. For Argon2id and bcrypt, libraries typically provide self-describing hash strings; for scrypt and PBKDF2, the application may need to store additional fields in an explicit format.

A properly designed record supports verifying legacy passwords, raising work factors, and migrating to new algorithms without breaking logins. It must be parsed with bounds, stored intact, protected against leaks, and updated safely. **Unique salts, an appropriate password KDF, hard-to-guess passwords, MFA, and login flow protections** remain complementary defense layers that cannot substitute for one another.

### References

- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 parameters and versions, salt requirements.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — hash formats, salts, work factors, algorithm upgrades.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher.hash`, `verify`, and `check_needs_rehash`.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt `N,r,p` parameters.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2, PRF, salt, and iteration count.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — storage and verification of memorized secrets.
