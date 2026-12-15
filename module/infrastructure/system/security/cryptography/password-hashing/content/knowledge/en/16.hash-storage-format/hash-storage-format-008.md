# Parsing and validating records: reading password hashes safely before verification

**Chapter:** Hash Storage Format  
**Topic:** Parsing and validating records  
**Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — safely storing and verifying passwords against offline guessing, distinguishing password hashing from general encryption, using Argon2id/bcrypt/scrypt/PBKDF2, salting, work factors, upgrading hashes, and protecting the login flow.

## Learning objectives

After this lesson, learners will be able to:

1. Identify a **password verifier record** and its components: algorithm, version, cost parameters, salt, derived output, and pepper identifier.
2. Clearly distinguish **parse**, **validate**, **verify**, and **rehash**; understand why a well-formed record does not mean the password is correct.
3. Parse the syntax of common formats such as **Argon2id PHC strings**, **bcrypt Modular Crypt Format (MCF)**, and **PBKDF2 with explicit metadata**.
4. Apply an **algorithm allowlist**, size/cost bounds, encoding checks, and error-handling rules before running CPU/RAM-intensive KDFs.
5. Implement a controlled Python example for classifying records, validating metadata, and verifying via a trusted password hashing library.
6. Design migrations, test corrupted data, handle legacy records, and protect the authentication flow against abuse.

## 1. What is a password verifier record?

When a user sets a password, the system must not store plaintext or decryptable encrypted passwords. Instead, the application stores a **password verifier**, typically consisting of a password KDF's output and the information required to verify a candidate password in the future.

A record may be a library-generated standard string or a database structure holding multiple fields:

```text
account_id       = 42
scheme           = "argon2id"
scheme_version   = 1
password_hash    = "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>"
pepper_id        = null  # Present only if the system uses a pepper.
updated_at       = <update timestamp>
```

Here `<salt>` and `<digest>` are placeholders, **not real hash data**. An Argon2id PHC string can self-contain the algorithm name, version, cost parameters, salt, and output. Fields like `account_id`, `scheme_version`, or `pepper_id` are application metadata, not inherently part of PHC.

**The goal of the record** is to let the system verify a candidate without knowing or recovering the original password. Unlike two-way encryption, password hashing has no decryption operation to retrieve the password and send it to the user.

Without storing enough metadata, a library update or work factor increase can render old hashes unverifiable. Without bounding/validating metadata, a corrupted or tampered record can trigger excessive computation or steer the application into an unsupported verification path.

## 2. How do parse, validate, verify, and rehash differ?

Four operations are often lumped together as “check password hash”, yet they answer different questions:

| Operation | Question answered | Expected output |
| --- | --- | --- |
| **Parse** | Can the structure, field names, version, and parameters be read from the record? | A classified internal structure or a parse error |
| **Validate** | Do the values conform to permitted formats, versions, bounds, and policies? | Record eligible for the verifier or format/policy error |
| **Verify** | Does the candidate password match the stored verifier? | `true` / `false` or a system error to handle |
| **Needs rehash** | After successful verification, do the algorithm/parameters/format need upgrading? | Decision to generate a new hash per current policy |

A record **may be parseable yet invalid to process**. For example:

```text
$argon2id$v=19$m=999999999,t=3,p=1$<salt>$<digest>
```

A parser can read `999999999` in the `m` field, yet the application must not immediately let the library allocate an infeasible amount of memory. Enforce **policy limits and resource budgets** before verification.

A **well-formed and valid** record still does not guarantee the candidate password matches. Only the KDF library running on the actual inputs answers that question.

A record that **verifies successfully** may still use a low cost or legacy algorithm. Only then should the system consider rehashing from the **newly verified password**, rather than editing the hash string to swap algorithm names or parameters.

```mermaid
flowchart TD
    A["Read account's password verifier"] --> B["Cap size and check data type"]
    B --> C["Parse format + algorithm + metadata"]
    C --> D{"Validate allowlist and resource bounds"}
    D -->|Invalid| E["Fail closed; generic response; operational alert"]
    D -->|Valid| F["Verify password using exact-algorithm library"]
    F --> G{"Password matches?"}
    G -->|No| H["Reject login; apply brute-force controls"]
    G -->|Yes| I{"Scheme/work factor upgrade needed?"}
    I -->|Yes| J["Rehash valid password with new salt, new policy"]
    J --> K["Conditional DB update"]
    I -->|No| L["MFA / risk checks / issue session"]
    K --> L
```

## 3. Why is the record itself data that requires validation?

Password hash data comes from a database, so it is easily treated as “internal and guaranteed valid”. Yet records can be untrustworthy due to:

- **Data bugs**: incomplete migrations, truncated columns, encoding/collation changes, or legacy app bugs.
- **Legacy imports**: syncing from multiple systems where records have differing prefixes/versions or preprocessing rules.
- **Attacker tampering**: DB write access, SQL injection, compromised admin accounts, or indirect input influencing metadata.
- **Library upgrades**: old and new parsers accepting different subsets of formats.
- **Operational policy mismatches**: extreme cost metadata stalling CPU/RAM, or overly low cost weakening protection if reused to create new verifiers.
- **Backup/restore**: restoring older records that reintroduce legacy hashes while code only expects newer verification paths.

Therefore, treat the record as **input crossing a trust boundary**. Still, understand the limits of parse/validate: if an adversary can **replace a database password hash outright** with a hash of a password they chose, a standard parser will consider that record valid. Preventing account takeover in that scenario requires **protecting DB write privileges, integrity/auditing, transaction controls, and incident response**, not format validation alone.

## 4. Common storage forms

### 4.1. Argon2id — PHC string format

A typical library-generated Argon2id string has the structure:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
│         │    │                   │             │
│         │    │                   │             └─ Derived output
│         │    │                   └─ Record salt
│         │    └─ Memory cost m (KiB), time cost t, parallelism p
│         └─ Algorithm version, e.g., v=19
└─ Argon2id variant
```

**Checks to perform:**

- Is `argon2id` in the application's accepted algorithm allowlist?
- Is version `v` supported by the library and policy?
- Are `m`, `t`, and `p` positive integers within **safe bounds**?
- Is `m` compatible with `p` and algorithm requirements? Argon2 requires valid memory relative to lane count; a baseline constraint is `m >= 8p`.
- Are the salt/hash validly encoded, sensibly sized, and within the record length ceiling?
- Are there duplicate parameters, unknown parameters, or ordering/encoding unsupported by the implementation library?

**Key distinction:** the library's parser is authoritative for the **full PHC syntax** accepted by that library. An application pre-check can inspect predefined parameters to enforce resource bounds, yet should never replace cryptographic verification with manual hash handling.

### 4.2. bcrypt — Modular Crypt Format (MCF)

A common bcrypt hash is roughly **60 ASCII characters** long:

```text
$2b$12$<22-char salt><31-char hash>
│   │    │            │
│   │    │            └─ Encoded bcrypt output
│   │    └─ Unique salt, encoded with bcrypt alphabet
│   └─ Cost (typically scales exponentially as 2^cost)
└─ bcrypt prefix/variant
```

You may encounter `$2a$`, `$2b$`, `$2y$`, or other historical forms. Do not assume every library supports all prefixes or shares identical behavior for long passwords and special bytes.

Pre-verify checks: allowed prefix, two-digit cost within permitted bounds, valid string length, and valid bcrypt alphabet. Even if a cost falls within what the library can execute, the application needs **operational caps** so an anomalous record cannot tie up the CPU for too long.

Bcrypt has an important issue with **inputs over 72 bytes**: some versions silently truncate, while others reject. This is a **password-handling policy**, not record syntax. Successfully parsing a bcrypt hash does not confirm the legacy system verified the entirety of long user passwords/passphrases.

### 4.3. PBKDF2 — typically a system/framework-defined format

PBKDF2-HMAC has no single mandatory storage string across all applications. One design might use an illustrative form:

```text
pbkdf2-sha256$600000$<salt-base64>$<derived-key-base64>
```

To verify, the application must know:

- **PRF**: such as HMAC-SHA256, not just the vague label `PBKDF2`.
- **Iterations**: exact round count used when generating the verifier.
- **Salt** and **derived key**: bytes properly decoded, bounded, and unaltered by collations.
- **Derived key length**, input encoding rules, schema version, and pepper policy (if any).
- **Legacy formats** from other frameworks explicitly permitted for support.

Never guess PBKDF2 from hex/base64 length alone. A 32-byte digest can belong to many different schemes.

### 4.4. scrypt and other formats

scrypt likewise requires `N/r/p`, salt, and derived output. Frameworks may store it as a self-describing string or in separate columns. Never assume any string containing `scrypt` follows a uniform PHC syntax across all libraries.

General principle: **lock down the exact formats supported by the library and application**, dispatch via controlled metadata/versioning, and avoid a “universal” regex that guesses arbitrary KDFs.

## 5. Layered validation pipeline

### Layer 1 — Data type and raw size

Before parsing numbers:

1. Does the record match the expected data type, such as an ASCII string or fixed metadata object?
2. Does it exceed the **size limit** for a password verifier record?
3. Are there NUL bytes, control characters, stray spaces, newlines, or unexpected Unicode inside format segments **restricted to ASCII**?
4. Are there missing fields, `null`s, nested out-of-schema structures, or duplicate JSON keys?
5. Were `bytes` accidentally converted to `str` using an environment-dependent encoding?

A record size ceiling—such as **512 or 1024 bytes** for defined schemes—is a bug and DoS safeguard; choose the exact ceiling from your system's actual formats, not as a universal cryptographic rule.

**Never apply ASCII restrictions to user passwords.** Passwords can contain Unicode and must follow a separate input policy. Only the **hash/metadata format string** should be ASCII-encoded if required by the design.

### Layer 2 — Algorithm classification by allowlist

Accept only approved formats:

```text
allowed_verifier_schemes = {
    "argon2id-current",
    "bcrypt-legacy-explicitly-approved",
    "pbkdf2-sha256-legacy-explicitly-approved",
}
```

Each format must have its **own parser and verifier**. Never do any of the following:

- Seeing `$argon2` at the start and automatically accepting **Argon2d** or unexpected versions.
- Falling back to direct SHA-256 “for compatibility” when Argon2id verification fails.
- Falling back to a **default password**, accepting a reset token, or skipping verification on malformed records.
- Invoking an arbitrary crypto function by name from an untrusted `algorithm` value.

**Fail closed:** records lacking a matching scheme must fail verification; return a generic login failure externally, log a minimal internal operational event, and guide users through trusted recovery if needed.

### Layer 3 — Validate parameters and resource bounds

This is crucial for password KDFs because **metadata dictates execution cost**.

| Algorithm | Fields to check | Example bug / risk |
| --- | --- | --- |
| Argon2id | `m`, `t`, `p`, version, salt/hash length | Huge `m` can trigger out-of-budget RAM allocation |
| bcrypt | prefix, cost, encoded length, alphabet | Huge cost makes each verification consume excessive CPU |
| scrypt | `N`, `r`, `p`, salt, memory bound | Anomalous `N/r/p` exceeds RAM or library limits |
| PBKDF2-HMAC | PRF, iterations, salt, dkLen | Enormous iterations cause CPU DoS, or huge `dkLen` wastes computation |

**Acceptance bounds for legacy verifiers need not equal the creation config for new hashes.** For instance, current policy may use `Argon2id m=65536`, while valid legacy records exist at `m=32768`. Requiring strictly `65536` would lock out every legacy user. Maintain a **controlled acceptance range** for known data while **new hashes** always use current settings.

Conversely, never accept arbitrary numbers unconditionally just because “the library supports them”. Extreme values can hang the server; unrealistic or negative numbers signal corrupted records.

### Layer 4 — Validate encoding and field lengths

Argon2 PHC typically uses **unpadded** base64 for salt/hash, whereas a custom PBKDF2 format might use **standard padded base64** or base64url. Do not coerce these encodings into one form unless the legacy format specifies it.

Checks to consider:

- Permit only characters in the format's alphabet.
- Strict decoding with byte limits **before and after** decoding.
- Salt has sufficient required length and is never intentionally reused on creation.
- Derived key/digest has the exact length or falls within the scheme's supported range.
- Decide whether multiple base64 representations of the same byte sequence are allowed; new formats should be **canonical** to prevent multiple equivalent strings.
- Never confuse base64-encoded salt/hash with raw bytes, and never treat base64 character count as entropy length.

**Salts are not secret**, yet the hash/verifier portion is sensitive data requiring restricted database and log access.

### Layer 5 — Check consistency between outer and inner metadata

If the DB holds `scheme="argon2id"` **and** a string starting with `$2b$`, treat that as a **data conflict**. Never silently trust one field and ignore the other.

If an application uses `pepper_id`:

- `pepper_id` is only a version ID, **not the key**.
- Allow only key IDs present in an allowlist/mapping registered per environment and scheme.
- Never interpolate an arbitrary ID into a secret manager path to fetch arbitrary secrets.
- If the required key is missing or the secret manager errors, **fail closed** and report an appropriate system error; never verify “without pepper”.

## 6. Examples of valid, malformed, and dangerous records

| Record / situation | What should the parser do? | Reason |
| --- | --- | --- |
| Argon2id with `v=19,m=65536,t=3,p=1`, valid salt/digest | Accept into verification path if within policy | Well-structured data |
| Argon2id `m=999999999` | **Reject before verifying** | Prevents RAM/DoS |
| Argon2id with `m=65536,m=1024` or unknown params | Reject or rely on library parser with clear policy; never pick “last value” | Avoids ambiguity and downgrade |
| Argon2d when system allows only Argon2id | Reject; migrate via dedicated flow if needed | Do not auto-expand allowlist |
| Bcrypt cost `99` | Reject before library call | Uncontrollable cost |
| Bcrypt prefix unsupported by current library | Reject cleanly | Do not assume all prefixes are equivalent |
| PBKDF2 `iterations=-1` or `10e9` | Reject | Not a valid decimal integer per schema |
| PBKDF2 with corrupted salt base64 | Reject | No trustworthy input bytes |
| Record truncated halfway in the DB | Reject, log operational data error | Do not try to recover by guessing format |
| Syntactically valid hash, wrong candidate password | Verify returns false | Parse/validate does not replace verify |
| Valid hash with legacy work factor | Verify true, then evaluate upgrade | Valid legacy record does not mean lock out account |

## 7. Python example: safe parsing and bounding before verify

This section illustrates a **narrow allowlist** covering:

- Argon2id PHC `v=19`.
- Bcrypt `$2b$` for confirmed legacy records.
- PBKDF2-HMAC-SHA256 in a **clearly self-defined format**: `pbkdf2-sha256$iterations$salt_base64$derived_base64`.

The example uses `argon2-cffi` and `bcrypt` (installed via your project's package manager). It does **not** support every possible PHC/MCF format in the wild and is **not** a complete production parser/password manager. Cost ranges **illustrate operational bounds** and must be set according to real data, threat model, and benchmarks.

```python
import base64
import binascii
import hashlib
import hmac
import re
from dataclasses import dataclass

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

MAX_RECORD_CHARS = 512
MAX_PASSWORD_BYTES = 1024  # Example policy; do not silently truncate.

# Intentional allowlist, not the entire PHC specification.
ARGON2ID_RE = re.compile(
    r"\$argon2id\$v=19\$m=([1-9][0-9]*),t=([1-9][0-9]*),"
    r"p=([1-9][0-9]*)\$([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)\Z"
)
BCRYPT_2B_RE = re.compile(
    r"\$2b\$([0-9]{2})\$([./A-Za-z0-9]{53})\Z"
)
PBKDF2_RE = re.compile(
    r"pbkdf2-sha256\$([1-9][0-9]*)\$([A-Za-z0-9+/=]+)"
    r"\$([A-Za-z0-9+/=]+)\Z"
)

@dataclass(frozen=True)
class ParsedVerifier:
    scheme: str
    encoded: str
    iterations: int | None = None
    salt: bytes | None = None
    expected: bytes | None = None

def decode_phc_b64(segment: str) -> bytes:
    # Argon2 PHC uses unpadded base64.
    if len(segment) > 128:
        raise ValueError("PHC segment too long")
    padded = segment + "=" * ((-len(segment)) % 4)
    try:
        decoded = base64.b64decode(padded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid PHC base64") from exc

    # Reject multiple representations for the same byte sequence.
    if base64.b64encode(decoded).decode("ascii").rstrip("=") != segment:
        raise ValueError("Non-canonical PHC base64")
    return decoded

def decode_canonical_b64(segment: str) -> bytes:
    # PBKDF2 format in this example uses standard padded base64.
    if len(segment) > 128:
        raise ValueError("Base64 segment too long")
    try:
        decoded = base64.b64decode(segment, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid base64") from exc
    if base64.b64encode(decoded).decode("ascii") != segment:
        raise ValueError("Non-canonical base64")
    return decoded

def parse_verifier(encoded: str) -> ParsedVerifier:
    if not isinstance(encoded, str):
        raise ValueError("Verifier must be text")
    if not (1 <= len(encoded) <= MAX_RECORD_CHARS):
        raise ValueError("Invalid verifier length")
    if not encoded.isascii():
        raise ValueError("Verifier format must be ASCII")

    m = ARGON2ID_RE.fullmatch(encoded)
    if m is not None:
        memory_kib = int(m.group(1))
        time_cost = int(m.group(2))
        parallelism = int(m.group(3))

        # Illustrative ACCEPTANCE range, not a mandatory standard.
        if not (32768 <= memory_kib <= 262144):
            raise ValueError("Argon2id memory outside policy")
        if not (1 <= time_cost <= 8):
            raise ValueError("Argon2id time cost outside policy")
        if not (1 <= parallelism <= 4):
            raise ValueError("Argon2id parallelism outside policy")
        if memory_kib < 8 * parallelism:
            raise ValueError("Invalid memory/lane relationship")

        salt = decode_phc_b64(m.group(4))
        digest = decode_phc_b64(m.group(5))
        if not (16 <= len(salt) <= 32):
            raise ValueError("Unexpected Argon2id salt length")
        if not (16 <= len(digest) <= 64):
            raise ValueError("Unexpected Argon2id hash length")
        return ParsedVerifier("argon2id", encoded)

    m = BCRYPT_2B_RE.fullmatch(encoded)
    if m is not None:
        cost = int(m.group(1))
        if not (10 <= cost <= 15):
            raise ValueError("bcrypt cost outside policy")
        return ParsedVerifier("bcrypt-2b", encoded)

    m = PBKDF2_RE.fullmatch(encoded)
    if m is not None:
        iterations = int(m.group(1))
        if not (100000 <= iterations <= 2000000):
            raise ValueError("PBKDF2 iterations outside policy")
        salt = decode_canonical_b64(m.group(2))
        expected = decode_canonical_b64(m.group(3))
        if len(salt) != 16 or len(expected) != 32:
            raise ValueError("Unexpected PBKDF2 lengths")
        return ParsedVerifier(
            "pbkdf2-sha256",
            encoded,
            iterations=iterations,
            salt=salt,
            expected=expected,
        )

    # Do not sequentially try SHA-256, MD5, or unknown schemes.
    raise ValueError("Unsupported or malformed verifier")
```

**Notable parser details:**

1. `fullmatch` forces the entire record to match a permitted format, rejecting valid prefixes followed by arbitrary trailing data.
2. Each scheme performs **separate checks** for version, salt, hash length, and cost parameters.
3. `decode_phc_b64` and `decode_canonical_b64` demonstrate that **unpadded PHC** and **standard padded base64** are distinct format rules.
4. `MAX_RECORD_CHARS` and segment bounds block huge inputs before decoding and KDF execution.
5. Ranges for `m/t/p`, bcrypt cost, and PBKDF2 iterations are illustrative only. Production systems must reflect **actual legacy hash parameters** and infrastructure resource caps without arbitrarily locking out valid users.
6. This parser accepts only `$2b$` to keep scope clear. If `$2a$`/`$2y$` records exist, add them **intentionally** after testing compatibility and library behavior before allowlisting.

### 7.1. Verify using the library's API

After parsing/validation, **never reimplement Argon2 compression or simulate bcrypt manually**. Use only dedicated libraries for verification.

```python
argon_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: illustrative CREATION config.
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

def verify_parsed(password: str, record: ParsedVerifier) -> bool:
    if not isinstance(password, str):
        raise ValueError("Invalid password input")
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds input policy")

    if record.scheme == "argon2id":
        try:
            # Library reads m/t/p from the already-validated encoded hash.
            return argon_hasher.verify(record.encoded, password)
        except (InvalidHashError, VerificationError):
            return False

    if record.scheme == "bcrypt-2b":
        # This example disallows silent truncation.
        # Legacy data that truncated >72 bytes needs separate handling.
        if len(raw) > 72:
            raise ValueError("bcrypt password exceeds supported bytes")
        try:
            return bcrypt.checkpw(raw, record.encoded.encode("ascii"))
        except ValueError:
            return False

    if record.scheme == "pbkdf2-sha256":
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            raw,
            record.salt,
            record.iterations,
            dklen=32,
        )
        return hmac.compare_digest(actual, record.expected)

    raise ValueError("Unknown verifier scheme")
```

This example consumes `ParsedVerifier` from the parse function. In real systems, **do not treat every exception as a wrong password**. Distinguish three internal outcome classes:

- **Wrong password**: verification completes and reports mismatch.
- **Corrupted or disallowed record**: parse/validate fails; report a data/record incident instead of falling back to arbitrary formats.
- **System error**: out of memory, unresponsive library/KMS, or DB failure; **fail closed**, raise operational alerts, return an appropriate error, and never issue a session.

Externally, return a **generic authentication response** to limit enumeration. Observability can distinguish error classes using internal event codes while **never logging passwords, raw verifiers, peppers, or tokens**.

### 7.2. Generating a PBKDF2 record matching the example format

```python
import secrets

def create_pbkdf2_example(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds input policy")

    iterations = 600_000  # Illustrative only; benchmark.
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", raw, salt, iterations, dklen=32
    )
    return "$".join([
        "pbkdf2-sha256",
        str(iterations),
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(derived).decode("ascii"),
    ])

test_record = create_pbkdf2_example("chi-la-mat-khau-gia-lap")
parsed = parse_verifier(test_record)
assert parsed.scheme == "pbkdf2-sha256"
assert verify_parsed("chi-la-mat-khau-gia-lap", parsed)
assert not verify_parsed("mat-khau-sai", parsed)
```

These examples are **illustrative snippets**, not a complete authentication system. They lack breached-password checks, policy normalization, login rate limiting, session/MFA, upgrade race handling, peppers, timeouts, and load testing under concurrent KDFs.

## 8. Do not interpret “parse before KDF” mechanically

Architecturally, the parse/validate step should be significantly cheaper than hash/verify to prevent DoS. However, several subtleties remain:

- **Parsing itself can be abused** if regexes cause catastrophic backtracking, inputs are unbounded, or decoding allocates huge buffers. Use narrow formats, anchored regexes, length caps, and field count limits first.
- **Cost bounds** must be enforced before calling an algorithm or library that allocates RAM/CPU from metadata.
- **Never parse to replace the cryptographic library**: extract metadata only to decide whether verification is allowed, leaving hash computation to the library.
- **Never infer a version from a few leading characters**: a string with a PHC-like prefix and invalid parameters is not a valid record.
- **Never accept every legacy hash just to maximize login rates**: keeping too many verification paths open increases bug surface, downgrade risk, and audit complexity.

A sound strategy uses **two layers**: application validation enforces allowlists and resource budgets, and a maintained library then parses the format and performs the actual verification.

### Avoid expensive regexes

An overly broad expression such as `(.+)+` on long inputs can burn heavy CPU in the parser before reaching the KDF. In the example, regexes use explicit character classes bounded by `MAX_RECORD_CHARS`. For more complex structured data, use sequential parsers or trusted format libraries.

## 9. Controlling costs and DoS risks

Because costs live inside the verifier, permitting an anomalous record can have severe consequences.

### Argon2id

With `m=65536` KiB, a single verification uses roughly **64 MiB of primary working memory**. With 40 concurrent operations:

```text
Approximate KDF RAM = 40 × 64 MiB
                    = 2560 MiB
                    = 2.5 GiB

Excluding:
  - application/runtime memory
  - database clients, queues, caches
  - algorithm/library overhead
  - load from other services on the same machine/node
```

If the parser accepts a record arbitrarily specifying `m` in hundreds of GiB, a single verification can demand excessive RAM. Therefore, enforce a **hard cap on m/t/p** per policy, plus a **limit on total concurrent KDF operations** matching the resource budget.

### bcrypt

bcrypt cost grows roughly as `2^cost`; abnormally high costs can pin a CPU for a single request for too long. Even if a hash string is well-formed, check that cost lies in the permitted range before calling `checkpw`.

### PBKDF2

Huge `iterations` metadata can occupy the CPU for extended durations. Round counts must be valid integers within policy ranges, and every change must be benchmarked. If `dkLen` is configurable, enforce an explicit bound to avoid computing unnecessary blocks.

### A pitfall regarding “dummy hashes”

To reduce timing differences between existing and non-existent accounts, some systems run a KDF for non-existent usernames. Without rate limiting and concurrency caps, an attacker can submit many fake usernames to induce heavy KDF load.

Mitigating enumeration must align with your **threat model and capacity planning**. Never let the “non-existent username” branch bypass abuse controls before calling an expensive KDF.

## 10. Versioned metadata and peppers

A password verifier record sometimes includes additional metadata:

```json
{
  "scheme_version": 2,
  "scheme": "argon2id-hmac-sha256-prehash",
  "encoded_hash": "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>",
  "pepper_id": "pepper-v3"
}
```

This is an **illustrative record**; if an application uses a peppered pre-hash, it must invoke the handler matching that exact scheme. Never feed an `argon2id-hmac-sha256-prehash` hash into a plain Argon2id verifier with the raw password, because the KDF's real input was the preprocessed HMAC output.

### Rules for peppered schemes

- `scheme` must specify whether the pepper is applied **before or after the KDF**, with which algorithm and version.
- `pepper_id` gives an authorized key version ID, **not** the pepper itself.
- Pepper keys must reside in a **secret manager/KMS/HSM outside the DB**, with permissions isolated from verifier storage.
- Allow only key IDs from a pre-registered allowlist for the application; never let an arbitrary DB ID construct a path or resource name to fetch any secret.
- When a key is missing, KMS errors, or the scheme mismatches, **never fall back to verifying without the pepper**.
- During pepper rotation, old hashes still need the old key version to verify, after which a new hash is created upon successful verification or via a trusted reset flow.

**Never store an unpeppered raw password KDF output alongside a post-processed HMAC tag** if doing so lets an attacker verify passwords offline using the raw output while bypassing the pepper.

## 11. When is parsing the record not enough?

### 11.1. Password inputs and Unicode

Verifier strings are **schema-defined ASCII data**; user passwords can be Unicode. The parser cannot determine rules such as:

- Should Unicode NFC normalization be applied, or should raw code points be preserved?
- Is length measured in code points, graphemes, or UTF-8 bytes?
- Are explicit body/input caps enforced against DoS while still supporting long passphrases?
- For legacy bcrypt, was any password suffix beyond byte 72 silently dropped in the past?
- Do registration, login, password-change, and reset services share the exact same input-handling policy?

These rules must be **versioned if changed** and applied before passing the password to the corresponding verifier. A syntactically valid bcrypt record does not prove the legacy system checked the full length of long passwords.

### 11.2. Database collation and encoding

ASCII-encoded hashes must be stored and retrieved **intact**. Never apply transformations such as:

- Changing case, trimming spaces, or normalizing hash strings outside the schema.
- Truncating columns due to fixed widths too short for Argon2id/other formats.
- Converting bytes to Unicode using a default encoding and saving back.
- Coercing JSON fields into floating-point numbers, losing precision on `iterations`.
- Dropping `scheme` or `pepper_id` metadata during backup/restore.

Use appropriate columns/types, explicit encodings, verified schema migrations, and generate records only through controlled libraries/adapters.

### 11.3. Older but still valid cost values

If a record uses a lower cost, the parser should be able to **recognize and verify** it under an approved legacy policy, then upgrade it. “Below current target parameters” does not automatically mean “corrupted format”.

Conversely, if a record carries a cost **above the hard cap** risking resource exhaustion, the system must not attempt to verify it merely to rescue one account; route it through an appropriate recovery/investigation workflow.

## 12. Rehash: upgrading after valid verification

When increasing a work factor or migrating from bcrypt/PBKDF2 to Argon2id, the application **cannot simply edit metadata in the record**.

```text
WRONG:
  password_hash = "$argon2id$v=19$m=32768,t=2,p=1$..."
  edit the string "m=32768" to "m=65536"
  and assume strength increased.

RIGHT:
  1. Parse/validate the old hash.
  2. Verify the user's newly entered password against the old hash.
  3. If valid, create a new hash from that password,
     with a new salt and current policy m/t/p.
  4. Conditionally update the new hash.
```

Example conditional update flow:

```sql
UPDATE account_credentials
SET password_verifier = :new_verifier,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND password_verifier = :old_verifier;
```

If the statement updates **0 rows**, another session may have changed, reset, or upgraded the password; never overwrite the newer state just to complete a rehash. Handle it as a conflict and re-check policy/session if needed. For certain databases or multi-store systems, a dedicated credential version column may be preferable to comparing long hash strings.

**Never rehash from the old hash string as if it were a plaintext password.** An algorithm creates a new verifier from the **newly verified original password**, not from one-way data stored in the DB.

### Legacy hashes lacking an identifying format

A column holding 64 hex characters might be SHA-256, yet **you must not conclude that from length alone**. If an application previously stored unversioned formats, inventory the creation/verification code and legacy data, build an explicit mapping, and support only known verification paths. Never write “if Argon2id fails, try SHA-256/MD5” as a catch-all guess.

## 13. Safe error handling without information leakage

The system should distinguish states **internally**, while limiting what is exposed externally:

| Internal state | Operational handling | External response |
| --- | --- | --- |
| Wrong password | Record failed attempt and enforce rate limits | Generic login failure message, no details revealed |
| Non-existent account | Apply anti-enumeration and abuse controls | Generic message per policy |
| Corrupted verifier record | Alert on integrity/recovery, issue no session | Never expose hash contents, scheme, or parser error |
| Unsupported scheme/version | Route to approved migration/recovery path | Generic message or appropriate support error |
| KDF resource cap exceeded | Refuse computation; alert and investigate | Issue no session, do not disclose cost values |
| KMS/pepper unavailable | Fail closed, alert on service failure | Appropriate temporary error, never treat as valid password |
| Verification succeeded | Proceed to MFA, risk controls, session management | Issue session only when all conditions are met |

Never leak raw parser exceptions in HTTP responses, print `stored_hash` in stack traces or application logs, or let error differences reveal whether an account exists.

**Never handle all errors by silently returning `false` without alerting.** Widespread corrupted records may indicate a failed migration or an integrity incident, requiring different handling from normal mistyped passwords.

## 14. Testing, fuzzing, and compatibility verification plan

A strong test suite must cover **valid formats**, **corrupted data**, **boundary values**, and **operational behavior**.

| Case | Expected result |
| --- | --- |
| Valid Argon2id PHC, right password | Parse/validate succeeds, verify returns true |
| Valid Argon2id PHC, wrong password | Parse/validate succeeds, verify returns false |
| Argon2id with oversized `m` | Rejected **before verify**; does not allocate that RAM |
| Argon2id `t=0`, `p=0`, `m < 8p` | Rejected per policy |
| Argon2i/d appears when only Argon2id is allowlisted | Rejected cleanly |
| Unsupported PHC version | Rejected, no auto-downgrade |
| Bcrypt `$2b$` with valid length/cost | Parsed/validated and verified via bcrypt |
| Bcrypt with extreme cost `99` | Rejected before KDF burns CPU |
| Disallowed legacy `$2y$` bcrypt prefix | Rejected; separate migration if needed |
| PBKDF2 with negative iterations, letters, or `1e6` notation | Rejected before running PBKDF2 |
| PBKDF2 base64 truncated, invalid chars, or non-canonical | Rejected |
| Decoded salt or digest has wrong byte length | Rejected |
| Record containing newlines, NUL, or unexpected Unicode | Rejected in ASCII format |
| Oversized record, repeated segments, or pathological regex input | Parser bounds work, never hangs |
| Outer DB `scheme` contradicts inner prefix | Reject inconsistent record |
| Arbitrary or unauthorized `pepper_id` | Never accesses secrets outside allowlist |
| Secret manager failure | Fail closed, never verify without pepper |
| Long Unicode/byte passwords | Handled per input policy; never silently truncated |
| Supported legacy hash with lower parameters | Verifies true, flagged for upgrade |
| Two concurrent rehash requests | Conditional update only; never overwrites password change |
| Registration/change/reset creates new hash | Uses only current scheme and cost |
| Simulated database breach | Threat model still accounts for offline guessing and potential pepper exposure |
| Inspect logs and traces | No passwords, peppers, raw KDF intermediates, or unnecessary verifiers |

### Fuzzing the parser

Generate many **synthetic** records by mutating a known test record:

- Remove or duplicate `$` delimiters, insert invalid characters.
- Change parameters to huge numbers, negative numbers, empty values, leading-zero numbers, or long strings.
- Truncate the record at every position; inject newlines, NULs, and Unicode characters.
- Replace salt/hash with invalid base64, or valid base64 of the wrong length.
- Alter prefixes, versions, field orders, or inject unsupported parameters.

Expectation: the parser **fails fast, never crashes, and never invokes the KDF** on unvalidated data. Measure parse latency, CPU/memory, and actual verification invocations. Use **synthetic data and test environments**, keeping real passwords out of fuzzing fixtures.

### Library upgrade testing

When updating `argon2-cffi`, `bcrypt`, or authentication frameworks, run test fixtures covering **every historical version/format ever used**. Pay particular attention to bcrypt's 72-byte limit, historical prefixes, Unicode normalization, and whether a newer library rejects records an older version once accepted.

## 15. Common mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Assuming DB data is always valid | Migrations or tampered records can trigger uncontrolled costs | Parse/validate at the trust boundary |
| Parsing `m=999999999` and running Argon2id | Risk of extreme RAM allocation | Hard-cap `m/t/p` before verify |
| Regex checking only `^\$argon2` prefix | Can accept wrong variants or malformed strings | Allowlist + `fullmatch` + library verify |
| Computing hashes manually from parsed fields | Algorithm/encoding bugs and higher crypto risk | Delegate verification to a maintained library |
| Accepting anything that “looks like a hash” | Downgrades and legacy format bugs | Explicit scheme/version dispatch |
| Allowing fallback to SHA-256 when Argon2id fails | Creates an out-of-policy weak path | Fail closed; do not try arbitrary algorithms |
| Storing `scheme` in DB without checking against encoded hash | Metadata can contradict | Validate consistency |
| Confusing PHC base64 with base64url/standard base64 | Salt/digest decodes wrongly or becomes non-canonical | Lock rules per format |
| Rejecting all hashes with costs below new policy | Locks out valid legacy users | Separate legacy acceptance from new creation policy |
| Not capping high costs because “it hasn't happened yet” | Corrupted or tampered metadata can cause DoS | Resource caps and concurrency limits |
| Editing parameters inside the hash string to upgrade | Verification mismatches, no valid new hash | Rehash from verified password |
| Wrapping Argon2id around an old raw SHA-256 digest | Not equivalent to upgrading from original password | Migrate on verify or via secure reset |
| Treating all parser errors as “wrong password” without alerting | Masks corrupted data / integrity incidents | Separate internal errors, keep external response generic |
| Logging full hashes/peppers in debug logs | Expands credential exposure surface | Minimal logging, access control, and redaction |
| Validating only login while skipping reset/import | Weak verifier creation paths remain | Unified creation and verification policy |

## 16. Practical scenarios

A service has deployed three storage generations:

- **Cohort A:** Argon2id PHC with `m=32768,t=2,p=1`, still verified.
- **Cohort B:** bcrypt `$2b$` with legacy cost, where some accounts previously allowed long passwords.
- **Cohort C:** PBKDF2-HMAC-SHA256 with iterations stored in a separate column.

The current app creates Argon2id hashes with `m=65536,t=3,p=1` and unique salts. A data sync bug causes one record to appear with `m=999999999`.

**Question 1.** Why must `m` be checked before handing the record to Argon2id verify?

**Hint:** `m` dictates working memory. An anomalous value can cause out-of-memory allocation/DoS. The parser and policy must block it before the KDF runs.

**Question 2.** Must Cohort A's Argon2id hashes be rejected merely because they differ from the new creation config?

**Hint:** Not necessarily. Separate **legacy acceptance policy** from **current hash-creation policy**. If A is on the allowlist, verify normally and upgrade after a successful login.

**Question 3.** If the system checks only the `$argon2` prefix for acceptance, what risk arises?

**Hint:** It might inadvertently accept Argon2i/d or unvetted format versions. Use an explicit allowlist, validate versions, and enforce resource bounds.

**Question 4.** Why do legacy bcrypt records with passwords over 72 bytes require attention even when the record parses cleanly?

**Hint:** The parser knows only hash syntax. Older libraries may have truncated inputs at byte 72; a successful verify does not prove the suffix was checked. Establish a dedicated migration/reset policy.

**Question 5.** Once a legacy Argon2id hash verifies true, can you simply change `m=32768` to `m=65536`?

**Hint:** No. Use the newly verified password to compute a **fresh** Argon2id hash with a new salt and current parameters; update the DB conditionally.

**Question 6.** If a DB record has `scheme=argon2id` yet the encoded hash is bcrypt, what should happen?

**Hint:** Reject the inconsistent record and handle as a data error. Never guess which field is right or try both verification paths.

**Question 7.** If an attacker replaces a hash with a valid bcrypt hash of a password they know, will validation catch it?

**Hint:** The parser may accept it because the format is valid. Preventing unauthorized verifier tampering requires protecting DB write privileges, transactions, auditing/integrity, and incident response; validation does not guarantee legitimate data provenance.

## 17. Self-check questions

**1. Does successful parsing mean the password is correct?**  
No. Parsing only reads structure; validation checks policy, while verification runs the KDF to check the candidate.

**2. Why bound record length before parsing?**  
To prevent huge allocations, abnormal processing time, and parser DoS on malformed/untrusted data.

**3. What is `v=19` used for in Argon2id PHC?**  
It is the Argon2 algorithm version the library needs during verification, not an iteration count or application version.

**4. Why validate `m/t/p` before running Argon2id?**  
Because they determine RAM, work, and parallelism. Huge metadata values can cause DoS.

**5. Why avoid guessing an algorithm solely from a hex string's length?**  
Because multiple schemes can produce outputs of the same length/encoding. Reliable metadata/format/version and explicit legacy rules are required.

**6. What should `pepper_id` contain?**  
Only an approved key/version ID, never the pepper itself. Keys live in a secret store outside the DB; never let arbitrary IDs control secret retrieval.

**7. Why use `compare_digest` when implementing a custom PBKDF2 verifier?**  
To compare derived keys in a way that reduces timing side-channel leaks; the full login flow still needs enumeration and abuse protections.

**8. Is a valid Argon2id record with parameters lower than current policy always a corrupted record?**  
No. If it is an accepted legacy configuration, it can be verified and rehashed to the current configuration.

**9. If a KDF library throws an out-of-memory error, should you try verifying without salt or pepper?**  
No. Fail closed, handle the incident, and protect users; never downgrade security for “temporary logins”.

**10. Why fuzz the parser even when input comes only from the DB?**  
Because the DB can suffer bugs, tampering, or unexpected legacy data; the parser is a trust boundary and can be exploited to cause load or trigger wrong verification paths.

## Core takeaways

**Parsing and validating records is a mandatory defensive layer before executing a password KDF.** A valid password verifier must contain properly encoded scheme/version, salt, work factor parameters, and derived output; optionally pepper metadata depending on design. **Cap sizes, allow only approved formats, and check resource bounds and consistency** before invoking a verification library. After verifying a valid password, upgrade the hash only by computing a new verifier from the verified password with a new salt and current cost. Never fall back to fast hashes, never trust corrupted metadata, and never treat a parser as a substitute for DB access control, rate limiting, MFA, or session protection.

## References

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 parameters, versions, variants, and encoded string format.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — storing password hashes, salts, work factors, Argon2id, bcrypt, scrypt, PBKDF2, upgrades, and peppers.
- [RFC 8018 — PKCS #5 Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2 and required metadata.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — `PasswordHasher` API, encoded hashes, verification, and rehashing.
- [Python bcrypt package](https://pypi.org/project/bcrypt/) — bcrypt API, prefix/cost, and version-specific input limit behavior.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — PBKDF2-HMAC and general hash functions.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limiting, anti-enumeration, and login flow protections.
