# Parameter encoding in password hash storage formats

## 1. What is parameter encoding and what problem does it solve?

**Parameter encoding** is how the **parameters** used to create a password hash are **represented, named, packaged, and stored**. Beyond the hash result itself, the system also needs to know the **algorithm/variant, version, salt, computational cost**, and sometimes input encoding rules in order to verify passwords on subsequent logins.

Within the **Hash Storage Format** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the overarching goal is to store and verify passwords safely against **offline guessing**, distinguish password hashing from general encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2; practice salting, tuning computational cost, upgrading hashes, and protecting the login flow. Parameter encoding serves as the “data contract layer” that keeps all of these mechanisms working over the long term, even when the application changes algorithms or increases costs.

Imagine an account created last year using Argon2id configured with `m=32768,t=3,p=1`, while the application now hashes new passwords with `m=65536,t=3,p=1`. If the database holds only the 32 output bytes without **retaining the salt and old parameter set**, the server has no way to know how to recompute the hash to check that account's password.

Conversely, if the record self-describes its parameters, the server can:

1. Read and verify using the **exact configuration in effect when the hash was created**.
2. Identify outdated records needing an upgrade, without forcing every account onto the new configuration immediately.
3. Migrate from bcrypt/PBKDF2/scrypt to Argon2id **after verifying a valid original password**.
4. Avoid mismatched units, wrong variants, or incompatible libraries.
5. Mitigate DoS risks from malformed, corrupted, or tampered metadata strings.

> **Core point:** Parameter encoding **is not encryption to keep parameters secret**. Parameters can typically be read publicly from a password hash. It is a way to store metadata **accurately, with versioning, and in a form that can be reinterpreted** during verification.

### Learning outcomes

After this lesson, you will be able to read the structure of Argon2id PHC strings and bcrypt strings, describe the fields required for PBKDF2/scrypt, recognize Base64 byte representations, distinguish algorithm metadata from secret data, and build a safe verify/rehash flow when formats change.

## 2. Data that must be represented inside a verifier

A *password verifier* is server-stored data used to verify a user-supplied password. With modern KDFs, it requires several fields:

| Field | Illustrative example | Why store it? | Must it be secret? |
| --- | --- | --- | --- |
| **Algorithm/variant** | `argon2id`, `bcrypt`, `pbkdf2_sha256` | Selects the right algorithm/verifier | No, but must be allowlist-checked |
| **Algorithm version** | `v=19` in Argon2 | Prevents interpreting hashes under an incompatible version | No |
| **Work parameters** | `m=65536,t=3,p=1`; bcrypt cost `12`; PBKDF2 iterations `600000` | Reproduces the exact work performed | No |
| **Salt** | 16 random bytes, encoded for text storage | Produces distinct hashes per invocation; verification uses stored salt | No |
| **Derived hash / verifier** | Encoded KDF output bytes | Compares entered password against record | Not a standalone secret, yet **sensitive data requiring protection** |
| **Encoding / format version** | Application convention `fmt=2` when needed | Distinguishes changing representations/normalizations over time | No |
| **Pepper key ID, if used** | `auth-pepper-v2` | Looks up external secret version outside DB | The ID is not the key; **pepper bytes must be secret** |

Storing only the **hash length** or algorithm name is insufficient. For PBKDF2-HMAC-SHA-256, a 32-byte result does not reveal the salt or iteration count. For Argon2id, the same password and salt with different `m/t/p` yield different outputs; for bcrypt, the cost is embedded in the hash string and directly affects verification.

### 2.1. Encoding vs. encryption vs. hashing

Three easily confused terms:

- **Encoding (representational encoding):** transforms bytes into characters for storage/transmission, such as Base64 or hex; anyone with the data can decode the representation back to bytes.
- **Encryption (keyed encryption):** transforms plaintext into ciphertext so only a party with the key can decrypt it; not the way to store login passwords for verification.
- **Password hashing / KDF:** computes a verifier that is hard to reverse back to the password, intentionally configured to be time- and/or memory-intensive to hinder offline guessing.

For example, a Base64 salt string in the DB **does not mean the salt is secretly encrypted**. Salts are designed to be public; it is the **password** itself that must never be stored in plaintext.

## 3. Argon2id: parameter encoding in PHC strings

Argon2id is commonly stored in the **PHC string** format, an ASCII string containing the algorithm, version, cost, salt, and output:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

**This is a positional layout, not a valid hash**: `<...>` segments are only placeholders.

| PHC component | Interpretation | Common pitfalls |
| --- | --- | --- |
| `$argon2id$` | Argon2id variant | Do not manually change to `argon2i` or `argon2d` |
| `v=19` | Argon2 algorithm version encoded per PHC convention | Not an API or application release version |
| `m=65536` | **Memory cost**, in **KiB** | `65536 KiB = 64 MiB`, not 65536 MiB |
| `t=3` | Number of *passes* | Does not mean the same as PBKDF2 iterations or bcrypt cost |
| `p=1` | Parallel lanes at the algorithm level | Not the number of concurrent login requests |
| `<salt-encoded>` | Salt, typically 16 random bytes | Reuse this exact salt on verify; generate a new salt for new hashes |
| `<hash-encoded>` | Argon2id output | Do not Base64-decode it expecting the password back |

### 3.1. Parameter units and consistency

Example parameters for a new hash:

```text
algorithm      = argon2id
argon2_version = 19
memory_cost    = 65536 KiB  (= 64 MiB)
time_cost      = 3
parallelism    = 1
salt_length    = 16 bytes
hash_length    = 32 bytes
```

This is an **illustrative configuration** to explain storing/reading parameters, not a universal immutable standard. Production settings must be benchmarked on the target infrastructure, checked against relevant guidance, and bounded for concurrent KDF tasks.

With 40 concurrent verifications and `m=65536 KiB`, KDF working memory alone can be roughly:

```text
40 × 64 MiB = 2560 MiB = 2.5 GiB
```

This excludes memory for the runtime, operating system, or other requests. Mistakenly interpreting `m` as MiB instead of KiB would severely miscalculate system capacity and DoS protection.

### 3.2. A single PHC string supports verifying legacy records too

Suppose current policy requires `m=65536,t=3,p=1`, while an older account has `m=32768,t=2,p=1`. The library must **verify using the parameters inside the stored string**, not enforce the new hash-creation parameters during verification. After a successful verification, the application can call an API to determine if a *rehash* is needed and then compute a new string with a fresh salt.

Do not edit `m=32768` directly to `m=65536` in the DB: the old hash was not computed under the new configuration. Similarly, do not turn `$argon2i$` into `$argon2id$` via character substitution.

### 3.3. Why does a PHC string contain both salt and hash?

The random salt must travel alongside the verifier so it can be verified years later, while ensuring two identical passwords generally yield different hashes. Because the salt is public, placing it in the PHC string **does not weaken the design**. Still, the entire PHC string remains **sensitive data**: anyone possessing it can test candidate passwords offline.

The salt and hash segments are typically encoded in Base64 **without `=` padding**, following the format/library convention. Do not manually assemble these segments using arbitrary Base64 calls when the library already provides hash/verify APIs.

## 4. bcrypt: cost lives inside the modular crypt prefix

bcrypt uses a different format from Argon2id PHC. The `$2b$` form is typically **60 ASCII characters**:

```text
$2b$12$<22-char encoded salt><31-char encoded digest>
```

In an actual string, the salt and digest are **adjacent** with no separate delimiter. Fields have fixed lengths:

| Segment | Length | Meaning |
| --- | ---: | --- |
| `$2b$` | 4 chars | bcrypt version prefix |
| `12` | 2 chars | Exponential cost |
| `$` | 1 char | Separates cost from data payload |
| Encoded salt | 22 chars | 16-byte salt |
| Encoded digest | 31 chars | bcrypt output encoded in standard format |
| **Total** | **60** | Common bcrypt string |

**bcrypt cost is interpreted exponentially as `2^cost`**, not PBKDF2 PRF iteration count or Argon2id pass count `t`. Increasing from 11 to 12 roughly doubles the primary work; always benchmark to observe real latency.

### 4.1. The bcrypt prefix carries semantic meaning

Historical labels include `$2a$`, `$2b$`, `$2x$`, and `$2y$`. They relate to historical evolution and compatibility differences across bcrypt implementations, especially in input byte handling. **Do not** manually swap labels to “upgrade”. For legacy hashes, verify which version the actual verifier supports and test data compatibility before migrating.

### 4.2. bcrypt's Base64 is not standard Base64

The salt and digest segments in bcrypt use a **custom Base64 alphabet and packing rule**, typically with the character table:

```text
./ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789
```

You cannot replace a bcrypt decoder with a standard RFC 4648 Base64 function and expect equivalent results. Specifically, **do not alter a salt by replacing `+` with `.`** or inserting `=` padding without understanding the format.

### 4.3. 72 input bytes is not 72 characters

Many historical bcrypt implementations process only the **first 72 input bytes**; newer library versions may reject longer passwords instead of silently truncating. 72 bytes differs from 72 Unicode characters. For instance, 30 emojis—each typically 4 UTF-8 bytes—already total 120 bytes.

Full parameter encoding **does not automatically record a library's Unicode normalization policy or password truncation behavior**. When migrating bcrypt, check the hash format, the library used, and historical byte-handling policy. For new systems, Argon2id is generally better suited to long passphrases.

## 5. PBKDF2 and scrypt: do not assume a single universal string format

Unlike Argon2id PHC or common bcrypt strings, **PBKDF2 and scrypt have multiple storage formats defined by frameworks/libraries**. Do not assume that every value starting with `$scrypt$` or `pbkdf2_sha256$` shares the same standard, parser, or salt encoding.

### 5.1. PBKDF2: PRF and iteration count are two separate pieces of information

A record needs at least the PRF algorithm, iteration count `c`, salt, and derived key; derived key length may be inferred from the output or stored as an explicit policy field. Example of a **hypothetical application-defined format**, not a universal PHC standard:

```text
pbkdf2_sha256$600000$<salt-base64>$<derived-key-base64>
```

Where:

- `pbkdf2_sha256` specifies PBKDF2 with HMAC-SHA-256;
- `600000` is the PRF iteration count per output block;
- salt and derived key are encoded byte representations;
- when cost increases, older records must still verify under their old iteration counts.

The difference between `PBKDF2-HMAC-SHA-256` and `PBKDF2-HMAC-SHA-512` cannot be inferred from iteration counts alone. The two PRFs have different `hLen` and performance characteristics; changing the PRF is an algorithm change that must be supported via format/versioning.

### 5.2. scrypt: N, r, and p have distinct semantics

scrypt is designed to be *memory-hard*, with parameters typically called `N`, `r`, `p`:

| Parameter | Meaning | Encoding warning |
| --- | --- | --- |
| `N` | *CPU/memory cost parameter*, usually required to be a power of 2 | Some formats store **`N` directly**, others store **`ln = log2(N)`** |
| `r` | Block-size parameter | Not synonymous with `r` in other algorithms |
| `p` | scrypt's parallelization parameter | Not the same as `p` = lanes in Argon2id |
| Salt and derived key | Random bytes and library output | Must store exact encoding, length, and order |

Example of two **different conventions representing the same `N`**:

```text
N      = 32768
log2_N = 15
```

One format may record `N=32768`; another may record `ln=15`. **Never read `ln=15` as N=15**; nor should you convert between them without an explicit format contract. The exact scrypt syntax must come from the **library/framework in use**, rather than forcing one guessed template onto every tool.

## 6. Byte encoding: Base64, hex, and canonicalization

Salts and derived keys are **byte data**, while text DBs and APIs typically store strings. Common representations:

| Representation | Characteristics | Example usage | Risks |
| --- | --- | --- | --- |
| **Standard Base64** | Uses `A-Z, a-z, 0-9, +, /`, usually `=` padded | Application-defined PBKDF2 formats | Easily confused with Base64URL or no-padding |
| **Base64URL** | Replaces `+`/`/` with `-`/`_`, padding rules may vary | Certain payloads or specialized formats | Not the default PHC/bcrypt encoding |
| **PHC/unpadded Base64** | Salt/hash segments omit `=` per PHC rules | Argon2id PHC strings | Generic decoders may need custom padding handling |
| **bcrypt Base64** | Custom alphabet/packing | 22-char salt and 31-char bcrypt digest | Not interchangeable with RFC 4648 |
| **Hex** | Two hex chars per byte | Some legacy systems | Longer; requires uppercase/lowercase convention |

**Canonicalization** means a given byte sequence has **one canonical representation** under the chosen contract. For example, if the format mandates unpadded Base64, a record with unexpected `=` or whitespace must be handled per parser policy — never silently “fixed” if doing so alters signed/verified strings or introduces ambiguity.

What matters is **accurate round-tripping**: bytes produced during hashing must be recovered intact from their representation across storage, reads, backups, and migrations. Use UTF-8 when converting passwords from text to bytes if that is the system rule, and never call `trim()`, change case, apply a different Unicode normalization than at hash creation, or **silently truncate bytes**.

### 6.1. Encoding parameters does not make them secret

```text
raw salt bytes -> Base64 text   (public, reversible representation)
cost=600000    -> decimal text  (public, selects the right verifier)
derived key    -> Base64 text   (sensitive, but not ciphertext)
```

**Do not store decryptable ciphertexts of passwords for login** merely because an encoding makes strings look complex. If DB encryption at rest is needed, it is an **additional** storage security layer, not a replacement for a password KDF.

## 7. Parser and verifier: a critical trust boundary

A metadata-bearing hash string is **verification input**. Even when fetched from an application-managed DB, it can be corrupted, truncated, altered by operational scripts, or tampered with during a breach. Therefore, the parser must enforce bounds.

### 7.1. Checks to perform before running the KDF

1. **Length and data type:** ASCII/byte string falls within sensible bounds; reject overly long strings or malformed structures.
2. **Algorithm allowlist:** support only policy-approved KDFs/variants. Never let the client request `md5`, `sha1`, `argon2d`, or trigger weak verification branches via request parameters.
3. **Format version:** recognize supported versions with explicit legacy paths; do not blindly try every algorithm.
4. **Bounded costs:** Argon2id `m/t/p`, PBKDF2 iterations, bcrypt cost, or scrypt N/r/p must lie within safe ranges to prevent abnormal CPU/RAM consumption.
5. **Salt and digest:** length, character alphabet, and encoding rules match the algorithm, rejecting corrupted data; never use a client-supplied salt when creating new hashes.
6. **No unguarded fallback:** on malformed/unsupported formats, fail closed rather than falling back to fast hashes or direct password comparison.
7. **Error handling:** user-facing messages avoid revealing whether an account exists; internal metrics can distinguish parser/KDF errors without **logging full hashes or passwords**.

**DoS protection:** if metadata is altered from `m=65536` to `m=999999999`, do not allow the API to allocate that memory before validation. The same applies to PBKDF2 `iterations=999999999` or bcrypt costs exceeding permitted thresholds. Some libraries enforce built-in limits, yet applications should still test rejection of abnormal formats/costs.

### 7.2. Library-managed parsers remain the priority

Do not write your own Argon2id, bcrypt, or “universal” PHC parser using a few regular expressions when an official library already provides the API. If you need to read several metadata fields to enforce **resource bounds prior to verification**, design that check conservatively, test it with valid and invalid inputs, and **still delegate to the library verifier** for the final match decision.

For formats with dozens of legacy variants, maintain an explicit **verifier registry** for approved formats instead of assuming every string containing `$` is PHC.

## 8. Versioned hash, verify, and rehash flow

```mermaid
flowchart TD
    A["Registration / password change"] --> B["Select current algorithm + cost from server config"]
    B --> C["Library generates new salt and computes hash"]
    C --> D["Store complete encoded verifier"]
    E["Login"] --> F["Read stored verifier"]
    D -. "Stored data" .-> F
    F --> G["Identify format, validate metadata bounds"]
    G --> H{"Format supported?"}
    H -- "No" --> I["Fail closed, alert on corrupted data"]
    H -- "Yes" --> J["Library verifies with stored params and salt"]
    J --> K{"Password matches?"}
    K -- "No" --> L["Reject, throttle"]
    K -- "Yes" --> M{"Algorithm or cost upgrade needed?"}
    M -- "Yes" --> N["Create new verifier with new salt"]
    N --> O["Conditional update; check conflicts"]
    M -- "No" --> P["Check MFA, account status, and issue session"]
    O --> P
```

Compatibility-preserving workflow:

- **Verify with stored parameters**, not current default parameters.
- **Create a new hash** with the current algorithm/cost only after the old password verifies successfully.
- **Fresh salt for rehash**; the old salt is only for verifying the old record.
- Use conditional updates (*compare-and-swap*) to avoid overwriting concurrent password changes.
- If a user never logs in, you cannot turn an old hash into a new-algorithm hash of the original password; retain the old verifier per policy or use a secure reset flow.

### 8.1. Concurrent update example

```sql
UPDATE users
SET password_hash = :new_encoded_verifier
WHERE id = :user_id
  AND password_hash = :old_encoded_verifier;
```

If 0 rows are updated, another login may have rehashed first or a concurrent password change occurred. Never overwrite blindly. When deciding whether to issue a session, check **current credential status** so an old password invalidated by a concurrent change is not accepted.

## 9. Python practice: hashing, checking metadata bounds, and upgrading Argon2id

The example below uses **`argon2-cffi`** and keeps the **entire PHC string** in the `password_hash` column. The header check is a **narrowly scoped format acceptance policy for illustration**, not a general parser for all Argon2 variants and **not a replacement for the verification library**.

```bash
pip install argon2-cffi
```

```python
import re
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Educational configuration only; benchmark and check actual policy.
hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Example accepting PHC v=19 with the m/t/p order used by the library.
# Do not treat this regex as a complete validator for all PHC strings.
HEADER = re.compile(
    r"^\$argon2id\$v=19\$m=([0-9]{1,7}),"
    r"t=([0-9]{1,3}),p=([0-9]{1,2})"
    r"\$[A-Za-z0-9+/]+\$[A-Za-z0-9+/]+$"
)


def is_supported_phc_format(encoded: str) -> bool:
    if not isinstance(encoded, str) or len(encoded) > 512:
        return False
    m = HEADER.fullmatch(encoded)
    if m is None:
        return False
    memory_kib, passes, lanes = (int(item) for item in m.groups())

    # Illustrative range: inventory legacy records before applying to a real DB.
    return (
        8192 <= memory_kib <= 262144
        and 1 <= passes <= 10
        and 1 <= lanes <= 8
    )


def create_password_hash(password: str) -> str:
    # hash() generates a new random salt and packs params into the PHC string.
    return hasher.hash(password)


def verify_and_plan_upgrade(password: str, stored_phc: str):
    if not is_supported_phc_format(stored_phc):
        return False, None
    try:
        hasher.verify(stored_phc, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_phc):
        return True, hasher.hash(password)
    return True, None
```

Points to note:

1. **The library** generates the salt, stores `m/t/p`, and executes the entire password verification.
2. `is_supported_phc_format` only blocks out-of-policy strings or oversized parameters; by itself it **does not verify passwords or decode hashes**.
3. The example assumes Argon2id v19 hashes follow the `m,t,p` header order. If real data uses other versions/formats/parameters, adapt a **tested registry**; never treat regex as the universal PHC standard.
4. Bounds `8192..262144 KiB`, `1..10`, `1..8` are **illustrative parser suggestions**. Real policy must catalog valid legacy hashes to avoid accidentally locking out accounts.
5. A successful `verify` does not necessarily mean the whole login flow is complete: also enforce account status checks, MFA, session management, attempt limits, and password-change conflict handling.
6. When an optional pepper cannot be retrieved or the secret store fails, **fail closed** — do not fall back to verifying without the pepper if the hash was designed to use one.

### 9.1. Round-trip testing

```python
sample = "mat-khau-chi-dung-kiem-thu-khong-dung-that"
phc_a = create_password_hash(sample)
phc_b = create_password_hash(sample)

assert phc_a != phc_b                  # Independent salts; collision probability is negligible.
assert is_supported_phc_format(phc_a)
assert verify_and_plan_upgrade(sample, phc_a)[0]
assert verify_and_plan_upgrade(sample, phc_b)[0]
assert not verify_and_plan_upgrade("mat-khau-sai", phc_a)[0]
```

**Never** print real hashes or user passwords for debugging. Tests should use dummy data and cover malformed strings, out-of-range cost parameters, corrupted Base64, unsupported versions, UTF-8 inputs, and legacy records.

### 9.2. Testing corrupted data and upgrades

```python
assert not is_supported_phc_format("")
assert not is_supported_phc_format("$argon2id$v=19$m=999999999,t=3,p=1$a$b")
assert not is_supported_phc_format("$argon2i$v=19$m=65536,t=3,p=1$a$b")
assert not is_supported_phc_format("$argon2id$v=19$m=65536,t=999,p=1$a$b")
```

These cases test the **outer policy layer**, not full PHC/Base64 validity. Production testing must include the library verifier and load testing under concurrent login requests.

## 10. Storage and migration in the DB

### 10.1. Suggested schema

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    login_id VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
```

Choose a column type large enough for current formats **as well as longer future formats**. `CHAR(60)` may fit standard bcrypt, but is unsuitable as a general requirement when moving to Argon2id PHC or multiple KDFs. Avoid silent truncation from column limits, encoding coercion, or stripping `$` characters.

A self-describing verifier string can live in a single column; **splitting the salt into a separate column is unnecessary** when the library already packs it inside. If an organization chooses separate fields, ensure all fields are **updated atomically**, explicitly versioned, and round-trip tested.

### 10.2. Algorithm registry when multiple formats coexist

| Managed prefix/format | Corresponding verifier | Action after successful verification |
| --- | --- | --- |
| `$argon2id$` | Argon2id from approved library | Check whether cost needs increasing; may rehash |
| `$2b$`, vetted valid bcrypt variants | bcrypt matching exact legacy version/behavior | Typically upgrade to Argon2id or newer cost |
| `pbkdf2_sha256$` in a **known application format** | PBKDF2-HMAC-SHA-256 with stored metadata | Increase cost or migrate to a suitable KDF |
| scrypt format **explicitly defined in the system** | scrypt with exact N/r/p and encoding | Review cost/algorithm and migrate per policy |
| Any other format | **Do not guess a verifier** | Fail closed, handle legacy per migration plan |

Do not infer “same prefix implies all versions are compatible”. The routing parser only **selects the algorithm**, while the library handles verification and reporting corrupted data. If a legacy format omitted full metadata, rely on a **confirmed legacy contract** or run a reset flow; never fabricate missing parameters.

### 10.3. Risks when updating across multiple nodes

During a rolling deployment, older nodes may not yet understand the new format. Therefore:

1. Deploy the capability to **read and verify the new format** to **all serving nodes** first.
2. Only then switch the **new hash creation** configuration to the new algorithm/cost.
3. Verify old hashes using old metadata; if valid, rehash and update atomically/conditionally.
4. Monitor the proportion of legacy hashes remaining and how long legacy verifiers must be retained.
5. On rollback, ensure the rolled-back version **can still read the new format** already written to the DB.

You cannot convert a bcrypt hash into an Argon2id hash of the original password through string transformation or prefix editing. Conversion must use the **password newly provided and verified by the user**, or go through a password reset workflow.

## 11. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “A hash can store only the digest, taking cost/salt from defaults.” | Per-record cost and salt must be preserved to verify legacy records. |
| “Parameter encoding is secret encryption.” | It is metadata representation; salt and cost may be read publicly. |
| “Argon2id's `m=65536` means 65536 MiB.” | In Argon2 PHC, the unit of `m` is **KiB**. |
| “`p=1` in Argon2 and scrypt always means the same thing.” | Parameters belong to two different algorithms and cannot be equated. |
| “bcrypt cost `12` means 12 PBKDF2 rounds.” | bcrypt cost is an exponent; PBKDF2 iterations count PRF rounds per block. |
| “All Base64 variants can share one decoder.” | bcrypt uses a custom encoding; PHC and other formats differ on padding/no-padding rules. |
| “Increasing cost just means editing the number in the hash.” | You must recompute the hash from a valid password and a new salt. |
| “The PHC string contains the salt, so the salt key is leaked.” | Salt is not a secret key; protecting the password hash and choosing the right KDF/cost is what matters. |
| “Regex parser structural validation means the password is valid.” | Only the library's cryptographic verifier validates the password. |
| “Any cost value from the DB can be trusted.” | Records can be corrupted/tampered with; enforce CPU/RAM caps before verification. |
| “Migrate bcrypt to Argon2id by editing the prefix.” | No; they are different algorithms, requiring verification and rehashing from the valid password. |
| “Longer hash strings mean stronger passwords.” | Output length does not increase user password entropy. |

## 12. Guided practical exercises

### Exercise 1 — Reading Argon2id PHC

**Prompt:** Given the layout `$argon2id$v=19$m=65536,t=3,p=1$S$H` where `S` and `H` are valid encoded strings, state the algorithm, version, memory unit, pass count, and lane count.

**Solution guide:** Argon2id, algorithm version **19**, `m=65536 KiB = 64 MiB`, `t=3` passes, `p=1` lane; `S` is the encoded salt, `H` is the encoded hash.

### Exercise 2 — Can the new cost verify an old hash?

**Prompt:** The new server uses `m=65536`, while a record has `m=32768`. The user enters the right password. Which parameters should the server use to verify?

**Solution guide:** Use the **stored `m=32768` metadata**. Only after successful verification should you compute a new hash with current cost/salt and update conditionally; never edit numbers in the string manually.

### Exercise 3 — 60-character bcrypt

**Prompt:** In `$2b$12$` + 22-char salt + 31-char digest, what is the total character count and what does `12` mean?

**Solution guide:** **60 ASCII characters** total: 4 + 2 + 1 + 22 + 31. `12` is the exponential bcrypt cost, corresponding to `2^12` work at the algorithm level.

### Exercise 4 — Reading scrypt `ln=15`

**Prompt:** One library stores `ln=15`, another uses `N=32768`. Can they be considered equivalent regarding parameter N?

**Solution guide:** If the format documentation confirms `ln=log2(N)`, then **`2^15=32768`**. However, never assume every library uses the same syntax or matching remaining parameters; verify against the original format spec.

### Exercise 5 — Why not use an arbitrary Base64 parser?

**Prompt:** A developer slices bcrypt's 22-char salt and decodes it with standard Base64. When it errors, they append `=` padding. Should they do this?

**Solution guide:** No. bcrypt uses a different alphabet and packing scheme from standard Base64; appending padding does not make it an equivalent encoding. Use the bcrypt library's verifier/decoder.

### Exercise 6 — Resource-exhausting metadata

**Prompt:** An Argon2id string is altered to `m=999999999,t=100,p=99`. If the server calls verify immediately without bounds, what can happen?

**Solution guide:** Risk of abnormal RAM/CPU allocation requests causing denial of service. Validate `m/t/p` bounds and format first; fail closed and record metrics without raw hashes.

### Exercise 7 — Migrating PBKDF2 to Argon2id

**Prompt:** A legacy record `pbkdf2_sha256$200000$...$...` verifies successfully, and the server now prefers Argon2id. Can you convert the format directly without knowing the password?

**Solution guide:** No. A PBKDF2 verifier is not the original password. After verifying the password the user just entered, generate an Argon2id PHC string with a new salt and store it conditionally.

### Exercise 8 — Schema design and rolling deployment

**Prompt:** A DB uses `CHAR(60)` because it previously stored only bcrypt, and now wants to write Argon2id PHC strings. Besides altering the schema, what else is needed?

**Solution guide:** Widen the column without truncating data; deploy Argon2id verification support across **all serving nodes** before writing new hashes; include round-trip tests, parser/limit checks, controlled legacy handling, and a compatible rollback plan.

## 13. Parameter encoding implementation checklist

- [ ] Every password verifier stores or references full **algorithm, version, cost, salt, and hash output**.
- [ ] Distinguish Argon2id PHC, bcrypt modular crypt, and library-specific PBKDF2/scrypt formats.
- [ ] Never decode bcrypt Base64 with standard Base64; verify each format's padding/alphabet rules.
- [ ] Interpret Argon2id's `m` (**KiB**), `t`, `p`, bcrypt cost, and PBKDF2 iterations in their exact units.
- [ ] Let dedicated libraries handle salt generation, hashing, and verification; applications should not reassemble digests or alter labels.
- [ ] Validate type, length, algorithm allowlist, version, and cost bounds prior to potentially resource-intensive KDF calls.
- [ ] Hash metadata is **server-managed**; never let clients dictate arbitrary algorithms, iterations, or memory.
- [ ] Schema is wide enough for current/future formats, without truncating strings or stripping delimiters.
- [ ] Use exact **stored** parameters and salt when verifying; use new salt and current cost only when creating new hashes.
- [ ] Maintain a legacy registry, rehash after successful verification, update conditionally, and keep rollbacks compatible.
- [ ] Protect DB/backups, restrict access, and never log passwords, full hashes, or peppers.
- [ ] Test valid, invalid, malformed, out-of-bounds-cost, Unicode, format-change, and multi-node concurrent cases.

**Completion criteria:** You can explain why **parameter encoding** is essential for long-term verification, accurately read parameter fields of Argon2id PHC and bcrypt, avoid confusing metadata with cryptographic secrets, recognize library-specific encoding traits of PBKDF2/scrypt, and design a safe **parse → validate → verify → rehash** pipeline when algorithms or costs evolve.

### References

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 variants, memory/time/parallelism parameters, and related format details.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): guidance on salts, costs, hash formats, and migration.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): `PasswordHasher.hash`, `verify`, and `check_needs_rehash` APIs.
- [Python bcrypt — pyca/bcrypt](https://github.com/pyca/bcrypt): bcrypt hash strings, salts, cost, versions, and input handling.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRF, iteration count, and derived keys.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): meaning of `N`, `r`, `p` parameters and scrypt structure.
